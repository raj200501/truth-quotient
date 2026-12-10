"""Escape rates per 1,000 lane PRs from the audited holdout, with intervals. Every result carries its units.

- Per period and stratum (regular / probation): x escapes among n audited PRs out of N lane PRs. The stratum rate
  x/n is weighted by N (a Hajek / inverse-probability estimator), so periods with different shares, a cap, or a
  probation stratum combine without bias toward the over-sampled PRs.
- Intervals: Clopper-Pearson (exact binomial) when a rate rests on one equal-probability sample; Fay-Feuer gamma
  intervals for weighted combinations of strata (Fay & Feuer 1997, the method E14 uses for weighted sums).
- Anytime-valid upper bound: the beta-binomial mixture confidence sequence (Robbins 1970; Howard et al. 2021) on the
  audited stream in time order. With probability at least 1 - alpha it holds at every audit simultaneously, so the
  report can be re-read after every PR without inflating the error. It assumes a constant failure rate among audited
  PRs; when shares differ by stratum it describes the audited stream, not the reweighted lane.
- Defect units (optional): rate x precision / recall of the label, with both measured as intervals; the result is an
  ASSUMPTION that the label's validation sample carries over to this lane.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np
from scipy.special import betaln, gammaincinv, xlog1py, xlogy
from scipy.stats import beta as beta_dist
from scipy.stats import norm

PER = 1000.0
ALPHA = 0.05
CS_PRIOR = (1.0, 19.0)   # mixture prior for the confidence sequence: mean 5%, worth 20 pseudo-PRs (as in E14)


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
            res.update({"rate": y, "lo": lo, "hi": hi, "method": "Fay-Feuer (weighted strata)"})
        # worst case for unaudited designated PRs: all escapes
        if miss:
            res["hi_if_unaudited_failed"] = clopper_pearson(x + miss, n + miss, alpha)[1]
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

    # anytime-valid upper bound on the audited stream, in lane-entry order
    aud = sorted((r for r in rows if _audited(r, outcome)[0]), key=lambda r: (r["lane_at"], r["key"]))
    xs = np.cumsum([int(_audited(r, outcome)[1]) for r in aud]) if aud else np.array([], int)
    ns = np.arange(1, len(aud) + 1)
    path = []
    if aud:
        ub = bbm_upper(xs, ns, cs_prior, alpha)
        last_idx = {}
        for i, r in enumerate(aud):
            last_idx[r["period"]] = i
        for p in periods:
            if p in last_idx:
                i = last_idx[p]
                path.append({"period": p, "audited_so_far": int(ns[i]), "escapes_so_far": int(xs[i]),
                             "upper": float(ub[i])})
        cs_final = float(ub[-1])
        cs_min = float(np.min(ub))
    else:
        cs_final = 1.0
        cs_min = 1.0
    strat_names = {k[1] for k in strata}
    return {
        "outcome": outcome, "units": units or outcome, "alpha": alpha, "confidence": 1 - alpha,
        "lane_prs": N_all, "overall": overall, "per_period": per_period,
        "anytime_valid": {"upper": cs_final, "running_min_upper": cs_min, "path": path, "prior_beta": list(cs_prior),
                          "method": "beta-binomial mixture confidence sequence (Robbins 1970; Howard et al. 2021)",
                          "note": ("audited stream; shares differ by stratum, so this describes audited PRs, not the "
                                   "reweighted lane") if len(strat_names) > 1 else "audited stream (equal-probability holdout)"},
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


def _beta_from_interval(point: float, lo: float, hi: float) -> tuple[float, float]:
    """Beta(a, b) with mean `point` and sd (hi - lo) / (2 * 1.96), by moments."""
    sd = (hi - lo) / (2 * 1.959964)
    m = point
    k = m * (1 - m) / (sd * sd) - 1
    if k <= 0:
        raise ValueError("interval too wide for a Beta fit")
    return (m * k, (1 - m) * k)


def defect_units(x: int, n: int, precision=(0.59, 0.52, 0.67), recall=(0.31, 0.24, 0.40), alpha: float = ALPHA,
                 draws: int = 200_000, seed: int = 0, rate=None, rate_ci=None) -> dict:
    """Convert a label-unit rate to defect units: rate x precision / recall, with uncertainty in all three carried by
    simulation. The label rate draws from its Jeffreys posterior Beta(x + 1/2, n - x + 1/2) (or, for a weighted rate,
    a gamma matched to `rate` and `rate_ci`); precision and recall from Betas matched to their intervals.
    ASSUMPTION: the label's precision and recall, measured on another sample, apply to this lane."""
    rng = np.random.default_rng(seed)
    if rate is not None and rate_ci is not None and rate > 0:
        sd = max((rate_ci[1] - rate_ci[0]) / (2 * 1.959964), 1e-12)
        k = (rate / sd) ** 2
        r = rng.gamma(k, rate / k, draws)
    else:
        r = rng.beta(x + 0.5, n - x + 0.5, draws)
    pa, pb = _beta_from_interval(*precision)
    ra, rb = _beta_from_interval(*recall)
    d = r * rng.beta(pa, pb, draws) / rng.beta(ra, rb, draws)
    point = (rate if rate is not None else (x / n if n else 0.0)) * precision[0] / recall[0]
    return {"rate": point, "lo": float(np.quantile(d, alpha / 2)), "hi": float(np.quantile(d, 1 - alpha / 2)),
            "precision": list(precision), "recall": list(recall),
            "assumption": ("ASSUMPTION: the label's precision and recall, measured on 400 blind-annotated PRs from "
                           "another sample, apply to this lane. Defect units = label rate x precision / recall.")}


HUMANS = "(human approvers, pooled)"


def per_approver(rows: list[dict], approvers: dict[str, list[str]], outcome: str = "fail", alpha: float = ALPHA,
                 ai_reviewers: set | None = None, pool_humans: bool = True) -> list[dict]:
    """Escape counts inside the audited holdout, split by the accounts that approved each PR. A PR approved by two
    accounts counts for both (pooled human approvers count once). `approvers`: PR key -> approving accounts (from
    ledger.approvers_by_pr). With `ai_reviewers` given and `pool_humans`, accounts not on the AI list are pooled into
    one row: the report measures approver lanes, not people."""
    acc = defaultdict(lambda: {"audited": 0, "escapes": 0})
    for r in rows:
        ok, esc = _audited(r, outcome)
        if not ok:
            continue
        names = approvers.get(r["key"]) or ["(no approval recorded)"]
        if pool_humans and ai_reviewers is not None:
            names = sorted({a if (a in ai_reviewers or a.startswith("(")) else HUMANS for a in names})
        for a in names:
            acc[a]["audited"] += 1
            acc[a]["escapes"] += int(esc)
    out = []
    for a, v in acc.items():
        lo, hi = clopper_pearson(v["escapes"], v["audited"], alpha)
        out.append({"approver": a, "ai_reviewer": (False if a == HUMANS else None) if ai_reviewers is None or a.startswith("(")
                    else a in ai_reviewers,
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
