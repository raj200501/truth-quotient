"""Escape rates per 1,000 lane PRs from the audited holdout, with intervals. Every result carries its units.

- Per period and stratum (regular / probation): x escapes among n audited PRs out of N lane PRs. The stratum rate
  x/n is weighted by N (a Hajek / inverse-probability estimator), so periods with different shares, a cap, or a
  probation stratum combine without bias toward the over-sampled PRs.
- Intervals: Clopper-Pearson (exact binomial) when a rate rests on one equal-probability sample; Fay-Feuer gamma
  intervals for weighted combinations of strata (Fay & Feuer 1997, the method E14 uses for weighted sums).
- Anytime-valid upper bound, valid at every audit simultaneously, so the report can be re-read after every PR:
  * equal-probability holdout (one inclusion probability for every lane PR, no binding cap): the beta-binomial
    mixture confidence sequence (Robbins 1970; Howard et al. 2021) on the audited stream in lane order. The audited
    PRs are then a random sample of the lane, so, if the failure rate is constant over the stream, this bounds the
    lane's rate.
  * unequal but pre-set probabilities (period shares that differ, probation): a design-based inverse-probability-
    weighted mixture confidence sequence over all lane PRs in lane order. It treats every lane PR's outcome Y_i as
    fixed and uses only the randomness of the holdout draw (D_i ~ Bernoulli(pi_i), independent of Y_i). With
    X_i = D_i Y_i / pi_i and pi_min the smallest inclusion probability, each
        exp(pi_min (1 - e^{-g}) Y_i - g pi_min X_i)
    has conditional mean <= 1, so the mixture over g of their running products is a nonnegative supermartingale, and
    by Ville's inequality the running lane rate (1/t) sum_{i<=t} Y_i stays below the bound at every t with
    probability >= 1 - alpha. No constant-rate assumption is needed. Designated PRs without an outcome count as
    escapes in it (conservative). Coverage is checked by simulation in the tests.
  * the beta-binomial bound uses audited PRs only; designated PRs without an outcome are left out of it, and the
    result carries the worst-case bound with every one of them counted as an escape (`upper_if_pending_failed`).
  * a binding cap makes inclusion depend on the whole period, so no lane bound is given: the beta-binomial bound is
    shown for the audited stream only, labelled as such.
- Defect units (opt-in): rate x precision / recall of the label, using precision and recall measured FOR THAT LABEL,
  drawn jointly, with the rate drawn so that it keeps its own reported interval; the result is an ASSUMPTION that the
  label's validation sample carries over to this lane.
- Lane PRs with inclusion probability 0 (a period with share 0) are left out of the anytime-valid bound and counted.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np
from scipy.optimize import fsolve
from scipy.special import betaln, gammaincinv, logsumexp, xlog1py, xlogy
from scipy.stats import beta as beta_dist
from scipy.stats import norm

PER = 1000.0
ALPHA = 0.05
CS_PRIOR = (1.0, 19.0)   # mixture prior for the confidence sequence: mean 5%, worth 20 pseudo-PRs (as in E14)
CS_IPW_GRID = np.geomspace(0.005, 8.0, 48)   # g values mixed with equal weight in the weighted CS (lambda = g pi_min)


# ------------------------------------------------------------------------------------------------ intervals
def clopper_pearson(x: int, n: int, alpha: float = ALPHA) -> tuple[float, float]:
    """Exact two-sided (1 - alpha) interval for a binomial proportion."""
    if n <= 0:
        return (0.0, 1.0)
    lo = 0.0 if x <= 0 else float(beta_dist.ppf(alpha / 2, x, n - x + 1))
    hi = 1.0 if x >= n else float(beta_dist.ppf(1 - alpha / 2, x + 1, n - x))
    return (lo, hi)


def wilson(x: int, n: int, alpha: float = ALPHA) -> tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    z = norm.ppf(1 - alpha / 2)
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def fay_feuer(w, x, alpha: float = ALPHA) -> tuple[float, float, float]:
    """Point estimate and (1 - alpha) interval for y = sum_k w_k x_k with x_k Poisson-like counts (Fay & Feuer 1997).
    Here w_k = (N_k / N) / n_k and x_k the escapes in stratum k, so y is the weighted escape proportion."""
    w = np.asarray(w, float)
    x = np.asarray(x, float)
    if w.size == 0:
        return (0.0, 0.0, 1.0)
    y = float((w * x).sum())
    v = float((w * w * x).sum())
    wm = float(w.max())
    lo = 0.0 if y <= 0 else float(gammaincinv(y * y / v, alpha / 2) * v / y)
    yy, vv = y + wm, v + wm * wm
    hi = float(gammaincinv(yy * yy / vv, 1 - alpha / 2) * vv / yy)
    return (y, lo, min(hi, 1.0))


def bbm_upper(x, n, prior=CS_PRIOR, alpha: float = ALPHA):
    """Upper end of the beta-binomial mixture confidence sequence after x failures in n Bernoulli outcomes:
    sup{p : x log p + (n - x) log(1 - p) >= log(alpha) + log B(a + x, b + n - x) - log B(a, b)}.
    Time-uniform: P(exists n: p > bound_n) <= alpha for an i.i.d. Bernoulli(p) stream. Vectorised over x, n."""
    a, b = prior
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    x, n = np.broadcast_arrays(x, n)
    thr = math.log(alpha) + betaln(a + x, b + n - x) - betaln(a, b)
    lo = np.divide(x, n, out=np.zeros(x.shape), where=n > 0)
    hi = np.ones(x.shape)
    for _ in range(64):
        mid = (lo + hi) / 2
        ins = xlogy(x, mid) + xlog1py(n - x, -mid) >= thr
        lo = np.where(ins, mid, lo)
        hi = np.where(ins, hi, mid)
    return np.where(x >= n, 1.0, hi)


def cs_violated(p: float, x, n, prior=CS_PRIOR, alpha: float = ALPHA):
    """Exact check of p > bbm_upper(x, n) without bisection (the in-set region is an interval around x/n)."""
    a, b = prior
    x = np.asarray(x, float)
    n = np.asarray(n, float)
    thr = math.log(alpha) + betaln(a + x, b + n - x) - betaln(a, b)
    ll = xlogy(x, p) + xlog1py(n - x, -p)
    return (p * n > x) & (ll < thr)


def ipw_log_mixture(cum_y, cum_x, pi_min: float, grid=CS_IPW_GRID):
    """log mean_g exp(pi_min (1 - e^{-g}) cum_y - g pi_min cum_x), elementwise over arrays cum_y, cum_x.
    cum_y: candidate (or true) number of lane failures among the first t lane PRs; cum_x: sum_{i<=t} D_i Y_i / pi_i.
    At the true cum_y this is the log of a nonnegative supermartingale with initial value 1 (see the module notes)."""
    g = np.asarray(grid, float)
    c = pi_min * (1.0 - np.exp(-g))
    lam = pi_min * g
    cy = np.asarray(cum_y, float)[..., None]
    cx = np.asarray(cum_x, float)[..., None]
    return logsumexp(c * cy - lam * cx, axis=-1) - math.log(len(g))


def ipw_upper(pis, dy, alpha: float = ALPHA, at=None, pi_min: float | None = None, grid=CS_IPW_GRID) -> np.ndarray:
    """Upper end of the weighted confidence sequence on the running lane rate after the lane PRs at indices `at`
    (default: the last): inf{m in [0, 1] : mixture(t m) >= 1/alpha}. The mixture increases with m, so bisection is
    exact. pis: inclusion probabilities in lane order; dy: 1 if the PR was designated and is an escape (or has no
    outcome yet), else 0; pi_min: a lower bound on every inclusion probability (default: the smallest in `pis`)."""
    pis = np.asarray(pis, float)
    dy = np.asarray(dy, float)
    pm = float(pis.min()) if pi_min is None else float(pi_min)
    cx = np.cumsum(dy / pis)
    if at is None:
        at = [len(pis) - 1]
    thr = math.log(1 / alpha)
    out = []
    for i in at:
        t = i + 1
        if ipw_log_mixture(t * 1.0, cx[i], pm, grid) < thr:
            out.append(1.0)
            continue
        lo, hi = 0.0, 1.0
        for _ in range(50):
            mid = (lo + hi) / 2
            if ipw_log_mixture(t * mid, cx[i], pm, grid) >= thr:
                hi = mid
            else:
                lo = mid
        out.append(hi)
    return np.array(out)


def ipw_violated(y, pis, dy, alpha: float = ALPHA, pi_min: float | None = None, grid=CS_IPW_GRID) -> bool:
    """True iff the weighted confidence sequence ever excludes the realised running lane rate: y holds every lane
    PR's true outcome (0/1) in lane order, audited or not."""
    pis = np.asarray(pis, float)
    pm = float(pis.min()) if pi_min is None else float(pi_min)
    lm = ipw_log_mixture(np.cumsum(np.asarray(y, float)), np.cumsum(np.asarray(dy, float) / pis), pm, grid)
    return bool(np.max(lm) >= math.log(1 / alpha))


def newcombe_diff(x1, n1, x2, n2, alpha: float = ALPHA) -> tuple[float, float, float]:
    """p1 - p2 with Newcombe's hybrid score interval (method 10)."""
    p1 = x1 / n1 if n1 else 0.0
    p2 = x2 / n2 if n2 else 0.0
    l1, u1 = wilson(x1, n1, alpha)
    l2, u2 = wilson(x2, n2, alpha)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return (d, lo, hi)


def per1000(p):
    return None if p is None else round(PER * p, 2)


# ------------------------------------------------------------------------------------------------ the estimator
def _audited(r: dict, outcome: str):
    """(designated with a known outcome, escape). Audit outcomes need an audit record; label outcomes exist for every
    designated PR whose label has been computed."""
    if not r.get("designated"):
        return (False, False)
    if outcome.startswith("audit") and r.get("audited") is False:
        return (False, False)
    v = r.get(outcome)
    if v is None:
        return (False, False)
    return (True, bool(v))


def escape_rate(rows: list[dict], outcome: str = "fail", units: str = "", alpha: float = ALPHA,
                cs_prior=CS_PRIOR) -> dict:
    """rows: one per lane PR (designation rows from holdout.designate, merged with the outcome column and optionally
    `audited`). Returns overall and per-period estimates in escapes per 1,000 lane PRs."""
    strata = defaultdict(lambda: {"N": 0, "designated": 0, "n": 0, "x": 0, "missing": 0, "share": None})
    for r in rows:
        s = strata[(r["period"], r.get("stratum", "regular"))]
        s["N"] += 1
        s["share"] = r.get("inclusion_prob", r.get("share"))
        if r.get("designated"):
            s["designated"] += 1
            ok, esc = _audited(r, outcome)
            if ok:
                s["n"] += 1
                s["x"] += int(esc)
            else:
                s["missing"] += 1
    periods = sorted({k[0] for k in strata}, key=lambda p: min((r["lane_at"] for r in rows if r["period"] == p)))
    N_all = sum(s["N"] for s in strata.values())

    def combine(keys):
        N = sum(strata[k]["N"] for k in keys)
        use = [k for k in keys if strata[k]["n"] > 0]
        uncovered = sum(strata[k]["N"] for k in keys if strata[k]["n"] == 0)
        n = sum(strata[k]["n"] for k in keys)
        x = sum(strata[k]["x"] for k in keys)
        miss = sum(strata[k]["missing"] for k in keys)
        des = sum(strata[k]["designated"] for k in keys)
        Ncov = sum(strata[k]["N"] for k in use)
        res = {"lane_prs": N, "designated": des, "audited": n, "escapes": x, "unaudited_designated": miss,
               "lane_prs_without_audits": uncovered}
        if n == 0:
            res.update({"rate": None, "lo": 0.0, "hi": 1.0, "method": "no audited PRs"})
            return res
        shares = {round(float(strata[k]["share"]), 9) for k in use}
        if len(shares) == 1 and len(use) == len(keys):   # one equal-probability design: pooled x/n is exact
            lo, hi = clopper_pearson(x, n, alpha)
            res.update({"rate": x / n, "lo": lo, "hi": hi, "method": "Clopper-Pearson"})
        else:
            w = [strata[k]["N"] / Ncov / strata[k]["n"] for k in use]
            xs = [strata[k]["x"] for k in use]
            y, lo, hi = fay_feuer(w, xs, alpha)
            res.update({"rate": y, "lo": lo, "hi": hi, "method": "Fay-Feuer (weighted strata)",
                        "ff_weights": w, "ff_counts": xs})
        # worst case for unaudited designated PRs: all escapes (weighted the same way as the rate)
        if miss:
            if res["method"].startswith("Clopper"):
                res["hi_if_unaudited_failed"] = clopper_pearson(x + miss, n + miss, alpha)[1]
            else:
                use2 = [k for k in keys if strata[k]["n"] + strata[k]["missing"] > 0]
                N2 = sum(strata[k]["N"] for k in use2)
                w2 = [strata[k]["N"] / N2 / (strata[k]["n"] + strata[k]["missing"]) for k in use2]
                x2 = [strata[k]["x"] + strata[k]["missing"] for k in use2]
                res["hi_if_unaudited_failed"] = fay_feuer(w2, x2, alpha)[2]
        return res

    per_period = []
    for p in periods:
        keys = [k for k in strata if k[0] == p]
        res = combine(keys)
        res["period"] = p
        res["share"] = {k[1]: strata[k]["share"] for k in keys}
        res["strata"] = {k[1]: {kk: strata[k][kk] for kk in ("N", "designated", "n", "x")} for k in keys}
        per_period.append(res)
    overall = combine(list(strata))

    # anytime-valid upper bound, in lane-entry order. PRs with inclusion probability 0 (a period whose share is 0, an
    # audit pause) can never be audited, so no bound covers them: they are left out and counted.
    def _pi(r):
        return float(r.get("inclusion_prob", r.get("share")) or 0.0)
    lane_all = sorted(rows, key=lambda r: (r["lane_at"], r["key"]))
    lane = [r for r in lane_all if _pi(r) > 0]
    zero_share = len(lane_all) - len(lane)
    probs = {round(_pi(r), 12) for r in lane}
    capped = any(r.get("capped") for r in lane)
    equal = len(probs) == 1 and not capped
    pending = sum(1 for r in lane if r.get("designated") and not _audited(r, outcome)[0])
    path = []
    if not lane:
        av = {"method": "none: no lane PR had a positive holdout share", "prior_beta": None, "scope": "lane",
              "assumes_constant_rate": False, "note": "no lane PR could be designated, so no bound is given"}
        cs_final = cs_min = None
    elif equal or capped:
        aud = [r for r in lane if _audited(r, outcome)[0]]
        xs = np.cumsum([int(_audited(r, outcome)[1]) for r in aud]) if aud else np.array([], int)
        ns = np.arange(1, len(aud) + 1)
        ub = bbm_upper(xs, ns, cs_prior, alpha) if aud else np.array([])
        last_idx = {r["period"]: i for i, r in enumerate(aud)}
        for p in periods:
            if p in last_idx:
                i = last_idx[p]
                path.append({"period": p, "audited_so_far": int(ns[i]), "escapes_so_far": int(xs[i]),
                             "upper": float(ub[i])})
        cs_final = float(ub[-1]) if aud else 1.0
        cs_min = float(np.min(ub)) if aud else 1.0
        av = {"method": "beta-binomial mixture confidence sequence (Robbins 1970; Howard et al. 2021)",
              "prior_beta": list(cs_prior)}
        if pending:                     # worst case: every designated PR without an outcome is an escape
            des = [r for r in lane if r.get("designated")]
            xw = sum(1 for r in des if (not _audited(r, outcome)[0]) or _audited(r, outcome)[1])
            av["upper_if_pending_failed"] = float(bbm_upper(xw, len(des), cs_prior, alpha))
            av["pending_counted_as_escapes"] = False
        if equal:
            av.update(scope="lane", assumes_constant_rate=True, note=(
                "every lane PR had the same inclusion probability, so the audited PRs are a random sample of the lane "
                "and the bound applies to the lane's rate, assuming the failure rate is constant over the stream"))
        else:
            av.update(scope="audited_stream", assumes_constant_rate=True, note=(
                "a cap was binding, so inclusion depended on the whole period: this bound describes the audited PRs "
                "only (not reweighted to the lane) and is not a bound on the lane's rate"))
    else:
        pis = np.array([_pi(r) for r in lane])
        dy = np.array([1.0 if (r.get("designated") and (not _audited(r, outcome)[0] or _audited(r, outcome)[1]))
                       else 0.0 for r in lane])
        last_idx = {r["period"]: i for i, r in enumerate(lane)}
        at = [last_idx[p] for p in periods if p in last_idx]
        ub = ipw_upper(pis, dy, alpha, at=at)
        for p, i, u in zip([p for p in periods if p in last_idx], at, ub):
            n_aud = sum(1 for r in lane[: i + 1] if _audited(r, outcome)[0])
            x_aud = sum(1 for r in lane[: i + 1] if _audited(r, outcome)[0] and _audited(r, outcome)[1])
            path.append({"period": p, "audited_so_far": n_aud, "escapes_so_far": x_aud, "upper": float(u)})
        cs_final = float(ub[-1]) if len(ub) else 1.0
        cs_min = float(np.min(ub)) if len(ub) else 1.0
        av = {"method": ("design-based inverse-probability-weighted mixture confidence sequence over all lane PRs "
                         "(Ville's inequality; conservative, it uses the smallest inclusion probability)"),
              "prior_beta": None, "scope": "lane", "assumes_constant_rate": False,
              "pending_counted_as_escapes": True,
              "note": ("inclusion probabilities differ across PRs (" + ", ".join(f"{100 * v:g}%" for v in sorted(probs))
                       + "), so the bound weights each audited PR by 1 / its inclusion probability and bounds the "
                       "lane's running rate using only the randomness of the holdout draw (no constant-rate "
                       "assumption); designated PRs without an outcome count as escapes in it")}
    if zero_share:
        av["note"] += (f"; it covers the {len(lane):,} lane PRs with a positive share and leaves out {zero_share:,} "
                       "lane PRs in periods whose share was 0")
    av.update({"upper": cs_final, "running_min_upper": cs_min, "path": path, "pending": pending,
               "zero_share_prs": zero_share, "covered_prs": len(lane)})
    return {
        "outcome": outcome, "units": units or outcome, "alpha": alpha, "confidence": 1 - alpha,
        "lane_prs": N_all, "overall": overall, "per_period": per_period, "anytime_valid": av,
        "inclusion_probs": sorted(probs | ({0.0} if zero_share else set())), "cap_binding": capped,
    }


# ------------------------------------------------------------------------------------------------ comparisons
def lane_vs_control(lane_rows: list[dict], control_rows: list[dict], outcome: str = "fail", alpha: float = ALPHA,
                    units: str = "") -> dict:
    """Failure rates of lane PRs vs reviewed-control PRs on a label both have (e.g. the metadata label on every PR).
    Both are label rates over all PRs in each group, not the audited holdout."""
    def xn(rows):
        v = [bool(r.get(outcome)) for r in rows if r.get(outcome) is not None]
        return sum(v), len(v)
    x1, n1 = xn(lane_rows)
    x2, n2 = xn(control_rows)
    d, lo, hi = newcombe_diff(x1, n1, x2, n2, alpha) if n1 and n2 else (None, None, None)
    return {"outcome": outcome, "units": units or outcome,
            "lane": {"n": n1, "x": x1, "rate": x1 / n1 if n1 else None, "ci": clopper_pearson(x1, n1, alpha)},
            "control": {"n": n2, "x": x2, "rate": x2 / n2 if n2 else None, "ci": clopper_pearson(x2, n2, alpha)},
            "difference": {"rate": d, "lo": lo, "hi": hi, "method": "Newcombe hybrid score"}}


def beta_from_quantiles(lo: float, hi: float, q: float = 0.025) -> tuple[float, float]:
    """Beta(a, b) whose q and 1 - q quantiles are lo and hi (keeps any skew in the source interval)."""
    m = (lo + hi) / 2
    sd = (hi - lo) / (2 * norm.ppf(1 - q))
    k = max(m * (1 - m) / (sd * sd) - 1, 2.0)
    x0 = np.log([m * k, (1 - m) * k])

    def f(z):
        a, b = np.exp(z)
        return [beta_dist.ppf(q, a, b) - lo, beta_dist.ppf(1 - q, a, b) - hi]
    z, _, ok, msg = fsolve(f, x0, full_output=True)
    a, b = np.exp(z)
    if ok != 1 or abs(beta_dist.ppf(q, a, b) - lo) > 1e-6 or abs(beta_dist.ppf(1 - q, a, b) - hi) > 1e-6:
        raise ValueError(f"cannot fit a Beta to the interval ({lo}, {hi}): {msg}")
    return float(a), float(b)


def _split_draws(rng, draws: int, q_lower, q_upper) -> np.ndarray:
    """Draws from the distribution whose quantile function is q_lower(u) for u < 1/2 and q_upper(u) for u >= 1/2.
    With q_lower / q_upper the lower / upper ends of an exact interval procedure (Clopper-Pearson's two Betas,
    Fay-Feuer's two gammas), its alpha/2 and 1 - alpha/2 quantiles are exactly that interval's ends."""
    u = rng.random(draws)
    lo = u < 0.5
    out = np.empty(draws)
    out[lo] = q_lower(u[lo])
    out[~lo] = q_upper(u[~lo])
    return out


def rate_draws(rng, draws: int, x: int = 0, n: int = 0, ff_weights=None, ff_counts=None) -> np.ndarray:
    """Draws of a label-unit rate that keep its reported interval: for one equal-probability sample, Clopper-Pearson's
    Beta(x, n - x + 1) below the median and Beta(x + 1, n - x) above it; for weighted strata, Fay-Feuer's gamma with
    shape y^2/v and scale v/y below and its upper gamma (y + w_max, v + w_max^2) above. With no escape the lower part
    is 0, and the upper part still uses w_max, so over-sampled strata do not narrow it."""
    from scipy.stats import gamma as gamma_dist
    if ff_weights is not None:
        w = np.asarray(ff_weights, float)
        xx = np.asarray(ff_counts, float)
        y, v, wm = float((w * xx).sum()), float((w * w * xx).sum()), float(w.max())
        yy, vv = y + wm, v + wm * wm
        ql = (lambda q: gamma_dist.ppf(q, y * y / v, scale=v / y)) if y > 0 else (lambda q: np.zeros_like(q))
        return np.minimum(_split_draws(rng, draws, ql, lambda q: gamma_dist.ppf(q, yy * yy / vv, scale=vv / yy)), 1.0)
    ql = (lambda q: beta_dist.ppf(q, x, n - x + 1)) if x > 0 else (lambda q: np.zeros_like(q))
    qh = (lambda q: beta_dist.ppf(q, x + 1, n - x)) if x < n else (lambda q: np.ones_like(q))
    return _split_draws(rng, draws, ql, qh)


def defect_units(x: int, n: int, precision, recall, *, rho: float = 0.0, alpha: float = ALPHA, draws: int = 200_000,
                 seed: int = 0, rate=None, ff_weights=None, ff_counts=None, unit: str = "defects",
                 source: str = "") -> dict:
    """Convert a label-unit rate to defect units: rate x precision / recall, with the uncertainty in all three carried
    by simulation. `precision` and `recall` are (point, lo, hi) 95% intervals measured FOR THIS LABEL; `rho` is their
    correlation on the normal-score scale (both come from the same annotated sample and share its true positives), and
    they are drawn jointly through a Gaussian copula with Beta margins fitted to the interval quantiles. The label rate
    is drawn so that its 2.5% and 97.5% points are the reported interval (`rate_draws`): Clopper-Pearson from x of n,
    or, for a weighted rate (`rate`, `ff_weights`, `ff_counts` from escape_rate), Fay-Feuer. ASSUMPTION: the label's
    precision and recall, measured on another sample, apply to this lane. The point value is None when no escape was
    found: only the interval is meaningful then."""
    rng = np.random.default_rng(seed)
    r = rate_draws(rng, draws, x, n, ff_weights, ff_counts)
    pa, pb = beta_from_quantiles(precision[1], precision[2])
    ra, rb = beta_from_quantiles(recall[1], recall[2])
    z = rng.multivariate_normal([0.0, 0.0], [[1.0, rho], [rho, 1.0]], draws)
    u = norm.cdf(z)
    P = beta_dist.ppf(u[:, 0], pa, pb)
    R = beta_dist.ppf(u[:, 1], ra, rb)
    d = r * P / R
    base = rate if rate is not None else (x / n if n else 0.0)
    point = base * precision[0] / recall[0] if x > 0 else None
    return {"rate": point, "lo": float(np.quantile(d, alpha / 2)), "hi": float(np.quantile(d, 1 - alpha / 2)),
            "precision": list(precision), "recall": list(recall), "rho": rho, "unit": unit, "source": source,
            "assumption": ("ASSUMPTION: the label's precision and recall, measured on another sample, apply to this "
                           "lane. Defect units = label rate x precision / recall.")}


HUMANS = "(human approvers, pooled)"


def per_approver(rows: list[dict], approvers: dict[str, list[str]], outcome: str = "fail", alpha: float = ALPHA,
                 ai_reviewers: set | None = None, pool_humans: bool = True, bot_accounts: set | None = None) -> list[dict]:
    """Escape counts inside the audited holdout, split by the accounts that approved each PR. A PR approved by two
    accounts counts for both (pooled human approvers count once). `approvers`: PR key -> approving accounts (from
    ledger.approvers_by_pr). With `ai_reviewers` given and `pool_humans`, human accounts are pooled into one row: the
    report measures approver lanes, not people. Bot accounts (name ending in [bot], or listed in `bot_accounts`) are
    never pooled with humans: a bot that is not on the AI list keeps its own row, marked 'bot, not on AI list'."""
    bots = {b.lower() for b in (bot_accounts or ())}

    def kind(a):
        if a.startswith("("):
            return None
        if ai_reviewers is not None and a in ai_reviewers:
            return "ai"
        if a.endswith("[bot]") or a in bots:
            return "unlisted_bot"
        return "human"

    acc = defaultdict(lambda: {"audited": 0, "escapes": 0})
    for r in rows:
        ok, esc = _audited(r, outcome)
        if not ok:
            continue
        names = approvers.get(r["key"]) or ["(no approval recorded)"]
        if pool_humans and ai_reviewers is not None:
            names = sorted({HUMANS if kind(a) == "human" else a for a in names})
        for a in names:
            acc[a]["audited"] += 1
            acc[a]["escapes"] += int(esc)
    out = []
    for a, v in acc.items():
        lo, hi = clopper_pearson(v["escapes"], v["audited"], alpha)
        k = "human" if a == HUMANS else kind(a)
        out.append({"approver": a, "kind": k,
                    "ai_reviewer": None if (k is None or ai_reviewers is None or k == "unlisted_bot") else k == "ai",
                    "audited": v["audited"], "escapes": v["escapes"],
                    "rate": v["escapes"] / v["audited"], "lo": lo, "hi": hi})
    out.sort(key=lambda d: (-d["audited"], d["approver"]))
    return out


def drift_check(est: dict, alpha: float = ALPHA) -> dict | None:
    """Latest period vs all earlier periods (audited holdout, equal weights within each side): Newcombe interval on
    the difference. A screen, not a test with multiplicity control."""
    pp = [p for p in est["per_period"] if p["audited"] > 0]
    if len(pp) < 2:
        return None
    last = pp[-1]
    x0 = sum(p["escapes"] for p in pp[:-1])
    n0 = sum(p["audited"] for p in pp[:-1])
    d, lo, hi = newcombe_diff(last["escapes"], last["audited"], x0, n0, alpha)
    return {"latest_period": last["period"], "latest": (last["escapes"], last["audited"]), "earlier": (x0, n0),
            "difference": d, "lo": lo, "hi": hi, "flag": bool(lo > 0)}
