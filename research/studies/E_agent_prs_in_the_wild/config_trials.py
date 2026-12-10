"""E13 Part A. Are agent-configuration differences inside one organisation large enough to detect at a buyer's volume?
(pre-registered: research/thesis/E13_PREREG.md; T5 kill criterion, T5 section 11.2)

Data: data/cache/E/e4_features.parquet (332,406 closed AIDev agent PRs) + clean_labels.parquet (fail_other).
Organisation = owner; product = agent. Primary period: PRs opened 2026-01-01..2026-03-31.
For each eligible owner (>= 1,000 PRs in the quarter, >= 2 products with >= 50 PRs each) and each pair of its
products, the within-repository difference in outcome rate is combined over repositories where both products have
>= 10 PRs, with inverse-variance weights. Owners are combined in a DerSimonian-Laird random-effects model (tau) and
shrunk by empirical Bayes. MDE of a 50/50 randomized two-arm trial at each owner's quarterly volume.
Observational: products are not randomly assigned; these are the sizes a trial would have to detect, not causal effects.

Run from the repo root: nice -n 10 python research/studies/E_agent_prs_in_the_wild/config_trials.py
Output: results/config_trials.json
"""
import sys
sys.dont_write_bytecode = True
import hashlib, itertools, json, os, time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import norm, chi2  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUTF = os.path.join(HERE, "results", "config_trials.json")
PREREG = "research/thesis/E13_PREREG.md"
DATA = ("data/cache/E/e4_features.parquet", "data/cache/E/clean_labels.parquet")
T0 = time.time(); C0 = time.process_time()

THR_POINTS = 0.04          # 4 points
OWNER_MIN, PROD_MIN, CELL_MIN = 1000, 50, 10
ALPHA, POWER = 0.05, 0.80
Z = norm.ppf(1 - ALPHA / 2) + norm.ppf(POWER)
VOL_BANDS = [("1000-1999", 1000, 2000), ("2000-4999", 2000, 5000), (">=5000", 5000, 10 ** 12)]


def TS(s):
    return int(pd.Timestamp(s, tz="UTC").timestamp())


PERIODS = {
    "test_q1_2026": {"start": "2026-01-01", "end": "2026-04-01", "months": 3, "role": "primary"},
    "dev_aug_dec_2025": {"start": "2025-08-01", "end": "2026-01-01", "months": 5, "role": "secondary (pre-registered), per quarter-equivalent"},
    "q4_2025": {"start": "2025-10-01", "end": "2026-01-01", "months": 3, "role": "exploratory extra (not pre-registered): the calendar quarter Oct-Dec 2025"},
}

IMPLEMENTATION_CHOICES = [
    "Data: e4_features.parquet (every row is a closed PR) joined one-to-one on id to clean_labels.parquet for fail_other "
    "and fb_other, as autonomy_controller.prepare() does. owner = the e4_features 'owner' column (= repo_url.split('/')[-2] "
    "lower-cased, as local_reliability.py builds it; asserted). product = 'agent' (6 products).",
    "Period membership is by PR opening time (created_t), as E10: test = [2026-01-01, 2026-04-01), dev = [2025-08-01, "
    "2026-01-01). Only closed PRs exist in the cache, so late-quarter PRs are those already closed by the data cut.",
    "Outcome rate denominator (primary): every closed PR. fail, merged and fail_other are 0/1 on every closed PR (fail = "
    "human failure report with human feedback; fail_other = clean_labels.fail_other). The pre-registration counts volume "
    "in PRs, so rates, cell minimums and MDE volumes are per closed PR. Sensitivity: failure rate among PRs with human "
    "feedback (fail / has_human_feedback; fail_other / fb_other), as E4 (local_reliability.py) and T5's power "
    "arithmetic use it; there the >= 10 cell minimum and the MDE volume count feedback PRs, while owner and product "
    "eligibility still count all PRs.",
    "Eligible owners: >= 1,000 PRs opened in the quarter and >= 2 products with >= 50 PRs each. Only those qualifying "
    "products (>= 50 PRs) form pairs.",
    "Secondary period Aug-Dec 2025 'per quarter-equivalent': owner and product volume thresholds are scaled by 5/3 and "
    "floored (1,666 PRs; 83 PRs per product); the >= 10 PRs per repository cell is a minimum for estimation and is not "
    "scaled; the MDE uses quarterly volume = 5-month volume x 3/5.",
    "Pair orientation: D_ab = rate(a) - rate(b) with a = the product with more PRs at the owner in the period (ties: "
    "alphabetical). The orientation is outcome-blind; the random-effects mean depends on it, so a sensitivity with the "
    "mean fixed at 0 is reported.",
    "Within-cell variance: p(1-p)/n per product with p replaced by (x + 0.5) / (n + 1) in the variance only (the "
    "difference uses raw rates), so cells where both products have 0% or 100% get finite weight. Cell weights w = 1/var; "
    "D = sum(w d)/sum(w); SE = 1/sqrt(sum w).",
    "Owner estimate: among the owner's pairs WITH a within-repository estimate, the pair with the largest combined "
    "number of PRs of the two products at the owner in the period (ties: more PRs in qualifying cells). Owners with no "
    "estimable pair have no D. Owner-level shares use all eligible owners as the denominator (an owner without an "
    "estimate does not show a difference); shares over estimable owners only are also reported.",
    "Random effects: DerSimonian-Laird tau^2 = max(0, (Q - (k-1)) / (S1 - S2/S1)); mu = sum(y/(v+tau^2)) / "
    "sum(1/(v+tau^2)). Empirical Bayes: B = tau^2/(tau^2+v), shrunk D = mu + B (D - mu), posterior variance B v (mu "
    "treated as known). P(|D| >= 4 points) = Phi((-0.04-m)/s) + 1 - Phi((0.04-m)/s); if tau = 0 every owner's posterior "
    "is the point mu.",
    "H1 counts an owner if |shrunk D| >= 4 points in fail OR in merged (union over the two outcomes; each outcome's "
    "own random-effects fit). Per-outcome shares are also reported. H1 holds if the union share >= 25%.",
    "MDE: two-arm 50/50 trial with n = V/2 per arm, V = the owner's quarterly volume (all its PRs in the quarter; "
    "feedback PRs in the feedback-denominator sensitivity), two-sided 5%, 80% power, at the owner's own base rate p: "
    "MDE = (z_0.975 + z_0.8) sqrt(2 p (1-p) / n). Sensitivity: T5's pooled formula, solving z_a sqrt(2 pbar qbar / n) + "
    "z_b sqrt((p1 q1 + p2 q2)/n) = delta for a decrease p2 = p - delta (bisection). Volume bands (quarterly PRs): "
    "1000-1999, 2000-4999, >= 5000. H2 uses the primary MDE for fail: median over eligible owners <= 4 points.",
    "Confounding check: identical computation with cells = repository x calendar month of opening (UTC).",
    "All-pairs sensitivity: every estimable pair of every eligible owner enters one DerSimonian-Laird fit as if "
    "independent (pairs of one owner share data; this is descriptive).",
    "An extra exploratory period (calendar Q4 2025, Oct-Dec, primary thresholds) is reported; it was not pre-registered "
    "and tests nothing.",
]


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def r6(x):
    if x is None:
        return None
    x = float(x)
    return None if not np.isfinite(x) else round(x, 6)


# ----------------------------------------------------------------------------------------------- estimation
def pair_estimates(Q, ycol, dcol, cells, owners, prods_of):
    """Within-cell differences for every pair of qualifying products of every eligible owner.
    Q: the period's PRs. ycol: 0/1 outcome. dcol: 0/1 denominator mask (None = every PR)."""
    d = Q if dcol is None else Q[Q[dcol]]
    g = d.groupby(["owner", "agent"] + cells, sort=False)[ycol].agg(["sum", "size"]).reset_index()
    vol = Q.groupby(["owner", "agent"]).size()
    rows = []
    for o in owners:
        P = prods_of[o]
        go = g[g.owner == o]
        for a, b in itertools.combinations(P, 2):
            # orientation: a = more PRs at the owner in the period (ties alphabetical)
            if (vol[(o, b)], a) > (vol[(o, a)], b):
                a, b = b, a
            A_ = go[go.agent == a].set_index(cells)
            B_ = go[go.agent == b].set_index(cells)
            j = A_[["sum", "size"]].join(B_[["sum", "size"]], how="inner", lsuffix="_a", rsuffix="_b")
            j = j[(j.size_a >= CELL_MIN) & (j.size_b >= CELL_MIN)]
            r = {"owner": o, "a": a, "b": b, "vol_a": int(vol[(o, a)]), "vol_b": int(vol[(o, b)]),
                 "pair_volume": int(vol[(o, a)] + vol[(o, b)]), "n_cells": int(len(j))}
            if len(j):
                pa, pb = j.sum_a / j.size_a, j.sum_b / j.size_b
                ta, tb = (j.sum_a + 0.5) / (j.size_a + 1), (j.sum_b + 0.5) / (j.size_b + 1)
                w = 1.0 / (ta * (1 - ta) / j.size_a + tb * (1 - tb) / j.size_b)
                r.update({"D": float((w * (pa - pb)).sum() / w.sum()), "se": float(1 / np.sqrt(w.sum())),
                          "n_a_in_cells": int(j.size_a.sum()), "n_b_in_cells": int(j.size_b.sum()),
                          "raw_rate_a_in_cells": float(j.sum_a.sum() / j.size_a.sum()),
                          "raw_rate_b_in_cells": float(j.sum_b.sum() / j.size_b.sum())})
            else:
                r.update({"D": None, "se": None, "n_a_in_cells": 0, "n_b_in_cells": 0})
            rows.append(r)
    return rows


def dersimonian_laird(y, v, mu_fixed=None):
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    w = 1 / v
    mu_fe = (w * y).sum() / w.sum()
    Qs = float((w * (y - mu_fe) ** 2).sum())
    S1, S2 = w.sum(), (w ** 2).sum()
    tau2 = max(0.0, (Qs - (k - 1)) / (S1 - S2 / S1)) if k >= 2 else 0.0
    ws = 1 / (v + tau2)
    mu = (ws * y).sum() / ws.sum() if mu_fixed is None else mu_fixed
    se_mu = float(np.sqrt(1 / ws.sum()))
    Bk = tau2 / (tau2 + v)
    m = mu + Bk * (y - mu)
    s = np.sqrt(Bk * v)
    with np.errstate(divide="ignore", invalid="ignore"):
        pgt = np.where(s > 0, norm.cdf((-THR_POINTS - m) / np.where(s > 0, s, 1)) + norm.sf((THR_POINTS - m) / np.where(s > 0, s, 1)),
                       (np.abs(m) >= THR_POINTS).astype(float))
    return {"k": k, "Q": Qs, "tau2": tau2, "tau": float(np.sqrt(tau2)), "mu": float(mu), "se_mu": se_mu,
            "I2": float(max(0.0, (Qs - (k - 1)) / Qs)) if Qs > 0 else 0.0,
            "shrunk": m, "post_sd": s, "p_abs_ge_4": pgt, "B": Bk}


def q_profile_tau_ci(y, v, level=0.95):
    """Q-profile 95% CI for tau (Viechtbauer 2007); added after the first run, see changes_after_test."""
    y, v = np.asarray(y, float), np.asarray(v, float)
    k = len(y)
    if k < 2:
        return [None, None]
    def qgen(t2):
        w = 1 / (v + t2)
        mu = (w * y).sum() / w.sum()
        return float((w * (y - mu) ** 2).sum())
    def solve(target):
        if qgen(0.0) < target:
            return 0.0
        lo, hi = 0.0, 1.0
        while qgen(hi) > target:
            hi *= 2
        for _ in range(100):
            mid = (lo + hi) / 2
            if qgen(mid) > target:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2
    a = (1 - level) / 2
    return [float(np.sqrt(solve(chi2.ppf(1 - a, k - 1)))), float(np.sqrt(solve(chi2.ppf(a, k - 1))))]


def mde_sym(p, V):
    n = V / 2.0
    return Z * np.sqrt(2 * p * (1 - p) / n)


def mde_pooled_decrease(p, V):
    """T5's formula: z_a sqrt(2 pbar qbar/n) + z_b sqrt((p1q1 + p2q2)/n) = delta with p2 = p - delta."""
    n = V / 2.0
    za, zb = norm.ppf(1 - ALPHA / 2), norm.ppf(POWER)
    f = lambda dl: za * np.sqrt(2 * (p - dl / 2) * (1 - p + dl / 2) / n) + zb * np.sqrt((p * (1 - p) + (p - dl) * (1 - p + dl)) / n) - dl  # noqa: E731
    lo, hi = 1e-9, p - 1e-9
    if f(hi) > 0:
        return None          # not detectable even when the arm falls to 0
    for _ in range(80):
        mid = (lo + hi) / 2
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def band_of(v):
    for nm, lo, hi in VOL_BANDS:
        if lo <= v < hi:
            return nm
    return "<1000"


# ------------------------------------------------------------------------------------------------- analysis
def analyse_outcome(Q, owners, prods_of, ycol, dcol, cells, vq_factor):
    rows = pair_estimates(Q, ycol, dcol, cells, owners, prods_of)
    est = [r for r in rows if r["D"] is not None]
    out = {"n_pairs": len(rows), "n_pairs_with_estimate": len(est), "n_pairs_removed_no_cell": len(rows) - len(est)}
    # owner estimate = largest-volume estimable pair
    own = {}
    for r in sorted(est, key=lambda r: (-r["pair_volume"], -(r["n_a_in_cells"] + r["n_b_in_cells"]), r["a"], r["b"])):
        own.setdefault(r["owner"], r)
    largest_any = {}
    for r in sorted(rows, key=lambda r: (-r["pair_volume"], r["a"], r["b"])):
        largest_any.setdefault(r["owner"], r)
    out["n_owners_eligible"] = len(owners)
    out["n_owners_with_estimate"] = len(own)
    out["n_owners_whose_largest_pair_has_no_estimate"] = int(sum(largest_any[o]["D"] is None for o in owners))
    ol = [own[o] for o in owners if o in own]
    res_owner = {}
    if len(ol) >= 1:
        y = np.array([r["D"] for r in ol]); v = np.array([r["se"] for r in ol]) ** 2
        for tag, mf in [("primary", None), ("sensitivity_mu_fixed_0", 0.0)]:
            dl = dersimonian_laird(y, v, mf)
            big = np.abs(dl["shrunk"]) >= THR_POINTS
            pp = dl["p_abs_ge_4"] >= 0.5
            res_owner[tag] = {
                "k": dl["k"], "tau": r6(dl["tau"]), "tau_ci95_q_profile": [r6(t) for t in q_profile_tau_ci(y, v)], "tau2": r6(dl["tau2"]), "mu": r6(dl["mu"]), "se_mu": r6(dl["se_mu"]),
                "Q": r6(dl["Q"]), "I2": r6(dl["I2"]),
                "n_abs_shrunk_ge_4": int(big.sum()), "n_post_p_ge_0.5": int(pp.sum()),
                "share_abs_shrunk_ge_4_of_eligible": r6(big.sum() / len(owners)),
                "share_abs_shrunk_ge_4_of_estimable": r6(big.mean()),
                "share_post_p_ge_0.5_of_eligible": r6(pp.sum() / len(owners)),
                "share_post_p_ge_0.5_of_estimable": r6(pp.mean()),
                "n_abs_raw_D_ge_4": int((np.abs(y) >= THR_POINTS).sum()),
                "owners": [{"owner": r["owner"], "a": r["a"], "b": r["b"], "vol_a": r["vol_a"], "vol_b": r["vol_b"],
                            "n_cells": r["n_cells"], "n_a_in_cells": r["n_a_in_cells"], "n_b_in_cells": r["n_b_in_cells"],
                            "D": r6(r["D"]), "se": r6(r["se"]), "shrunk_D": r6(dl["shrunk"][i]), "post_sd": r6(dl["post_sd"][i]),
                            "shrink_factor": r6(dl["B"][i]), "post_p_abs_ge_4": r6(dl["p_abs_ge_4"][i]),
                            "abs_shrunk_ge_4": bool(big[i])}
                           for i, r in enumerate(ol)]}
    out["owner_level"] = res_owner
    out["_big_owners"] = {r["owner"] for i, r in enumerate(ol) if res_owner and abs(res_owner["primary"]["owners"][i]["shrunk_D"]) >= THR_POINTS}
    out["_big_owners_mu0"] = {r["owner"] for i, r in enumerate(ol) if res_owner and abs(res_owner["sensitivity_mu_fixed_0"]["owners"][i]["shrunk_D"]) >= THR_POINTS}
    out["_post_owners"] = {r["owner"] for i, r in enumerate(ol) if res_owner and res_owner["primary"]["owners"][i]["post_p_abs_ge_4"] >= 0.5}
    # all pairs sensitivity
    if len(est) >= 1:
        y = np.array([r["D"] for r in est]); v = np.array([r["se"] for r in est]) ** 2
        dl = dersimonian_laird(y, v)
        big = np.abs(dl["shrunk"]) >= THR_POINTS
        out["all_pairs"] = {"k": dl["k"], "tau": r6(dl["tau"]), "mu": r6(dl["mu"]), "I2": r6(dl["I2"]),
                            "share_pairs_abs_shrunk_ge_4": r6(big.mean()),
                            "share_pairs_post_p_ge_0.5": r6((dl["p_abs_ge_4"] >= 0.5).mean()),
                            "n_owners_with_any_pair_abs_shrunk_ge_4": int(len({est[i]["owner"] for i in np.where(big)[0]})),
                            "pairs": [{"owner": r["owner"], "a": r["a"], "b": r["b"], "n_cells": r["n_cells"], "D": r6(r["D"]),
                                       "se": r6(r["se"]), "shrunk_D": r6(dl["shrunk"][i]), "post_p_abs_ge_4": r6(dl["p_abs_ge_4"][i])}
                                      for i, r in enumerate(est)]}
    out["pairs_without_estimate"] = [{"owner": r["owner"], "a": r["a"], "b": r["b"], "vol_a": r["vol_a"], "vol_b": r["vol_b"]}
                                     for r in rows if r["D"] is None]
    return out


def mde_table(Q, owners, ycol, dcol, vq_factor):
    rows = []
    for o in owners:
        q = Q[Q.owner == o]
        if dcol is not None:
            q = q[q[dcol]]
        V = len(q) * vq_factor
        p = float(q[ycol].mean())
        rows.append({"owner": o, "quarterly_volume": r6(V), "volume_band": band_of(len(Q[Q.owner == o]) * vq_factor), "base_rate": r6(p),
                     "mde_points": r6(100 * mde_sym(p, V)),
                     "mde_points_t5_pooled_decrease": r6(100 * mde_pooled_decrease(p, V)) if mde_pooled_decrease(p, V) is not None else None})
    m = np.array([r["mde_points"] for r in rows])
    by = {}
    for nm, _, _ in VOL_BANDS:
        mm = [r["mde_points"] for r in rows if r["volume_band"] == nm]
        by[nm] = {"n_owners": len(mm), "median_mde_points": r6(np.median(mm)) if mm else None,
                  "min": r6(min(mm)) if mm else None, "max": r6(max(mm)) if mm else None}
    return {"median_mde_points": r6(np.median(m)) if len(m) else None,
            "median_mde_points_t5_pooled_decrease": r6(np.median([r["mde_points_t5_pooled_decrease"] for r in rows if r["mde_points_t5_pooled_decrease"] is not None])) if rows else None,
            "share_owners_mde_le_4": r6((m <= 4).mean()) if len(m) else None, "by_volume_band": by, "owners": rows}


def main():
    plog = {"started_at": now_utc(), "events": []}
    ev = lambda s: plog["events"].append({"utc": now_utc(), "event": s})  # noqa: E731
    res = {"study": "E13 Part A", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "config_trials.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("config_trials.py", "local_reliability.py", "randomized_lanes.py")},
           "data_md5": {p: md5(p) for p in DATA},
           "status": "exploratory: AIDev was analysed before (E1-E12)",
           "caveat_stated_before_results": "Products are not randomly assigned in AIDev. Observed within-repository differences mix "
                                           "the agent with the task given to it. Part A measures how large the differences are that a "
                                           "trial would have to detect, not causal agent effects.",
           "implementation_choices": IMPLEMENTATION_CHOICES,
           "changes_after_test": [
               "2026-12-10 01:12 UTC, after the first full run (about 01:05 UTC) had written every number: added (a) the union "
               "share (fail or merged) under the mu-fixed-at-0 sensitivity and for posterior P >= 0.5, and (b) a Q-profile 95% CI "
               "for tau (Viechtbauer 2007), because k is only 6 owners and the DerSimonian-Laird tau alone hides how uncertain "
               "it is. Reporting only: no estimate, threshold, hypothesis rule or hypothesis verdict changed (checked against "
               "the first run's JSON)."]}
    ev("start")
    X = pd.read_parquet(DATA[0], columns=["id", "agent", "repo_url", "owner", "created_t", "merged", "fail", "has_human_feedback"])
    C = pd.read_parquet(DATA[1], columns=["id", "fail_other", "fb_other"])
    X = X.merge(C, on="id", how="left", validate="one_to_one")
    assert X.fail_other.notna().all()
    assert (X.repo_url.str.split("/").str[-2].str.lower() == X.owner).all()
    for c in ["merged", "fail", "has_human_feedback", "fail_other", "fb_other"]:
        X[c] = X[c].fillna(False).astype(bool)
    X["month"] = pd.to_datetime(X.created_t, unit="s", utc=True).dt.strftime("%Y-%m")
    log(f"data: {len(X)} closed PRs, {X.owner.nunique()} owners")
    ev(f"data loaded: {len(X)} closed PRs")

    OUTCOMES = {"fail": ("fail", None), "merged": ("merged", None), "fail_other": ("fail_other", None),
                "fail_among_feedback": ("fail", "has_human_feedback"), "fail_other_among_feedback": ("fail_other", "fb_other")}
    res["periods"] = {}
    for pn, P in PERIODS.items():
        f = P["months"] / 3.0
        vq = 3.0 / P["months"]
        Q = X[(X.created_t >= TS(P["start"])) & (X.created_t < TS(P["end"]))]
        omin, pmin = int(OWNER_MIN * f), int(PROD_MIN * f)
        n_o = Q.groupby("owner").size()
        pa = Q.groupby(["owner", "agent"]).size()
        prods_of = {}
        for o in n_o[n_o >= omin].index:
            ps = sorted(a for a, n in pa.loc[o].items() if n >= pmin)
            if len(ps) >= 2:
                prods_of[o] = ps
        owners = sorted(prods_of)
        R = {"role": P["role"], "window": f"{P['start']} to {P['end']} (exclusive)", "n_prs": int(len(Q)),
             "thresholds": {"owner_min_prs": omin, "product_min_prs": pmin, "cell_min_prs": CELL_MIN},
             "n_owners_with_owner_min": int((n_o >= omin).sum()), "n_eligible_owners": len(owners),
             "eligible_owners": [{"owner": o, "n_prs": int(n_o[o]), "quarterly_volume": r6(n_o[o] * vq),
                                  "products": {a: int(pa[(o, a)]) for a in prods_of[o]}} for o in owners],
             "base_rates_all_prs": {"fail": r6(Q.fail.mean()), "merged": r6(Q.merged.mean()), "fail_other": r6(Q.fail_other.mean()),
                                    "feedback_share": r6(Q.has_human_feedback.mean())}}
        for cname, cells in [("within_repository", ["repo_url"]), ("within_repository_x_month", ["repo_url", "month"])]:
            R[cname] = {}
            for oname, (ycol, dcol) in OUTCOMES.items():
                R[cname][oname] = analyse_outcome(Q, owners, prods_of, ycol, dcol, cells, vq)
            # H1-style union of fail and merged
            big_union = R[cname]["fail"]["_big_owners"] | R[cname]["merged"]["_big_owners"]
            R[cname]["union_fail_or_merged"] = {"n_owners_abs_shrunk_ge_4_in_fail_or_merged": len(big_union),
                                                "share_of_eligible": r6(len(big_union) / len(owners)) if owners else None,
                                                "owners": sorted(big_union)}
            bu0 = R[cname]["fail"]["_big_owners_mu0"] | R[cname]["merged"]["_big_owners_mu0"]
            R[cname]["union_fail_or_merged"]["sensitivity_mu_fixed_0"] = {"n": len(bu0), "share_of_eligible": r6(len(bu0) / len(owners)) if owners else None}
            pu = R[cname]["fail"]["_post_owners"] | R[cname]["merged"]["_post_owners"]
            R[cname]["union_fail_or_merged"]["post_p_ge_0.5"] = {"n": len(pu), "share_of_eligible": r6(len(pu) / len(owners)) if owners else None}
            big_u2 = R[cname]["fail_among_feedback"]["_big_owners"] | R[cname]["merged"]["_big_owners"]
            R[cname]["union_fail_among_feedback_or_merged"] = {"n": len(big_u2), "share_of_eligible": r6(len(big_u2) / len(owners)) if owners else None}
            for oname in OUTCOMES:
                for k_ in ("_big_owners", "_big_owners_mu0", "_post_owners"):
                    R[cname][oname].pop(k_)
        R["mde"] = {oname: mde_table(Q, owners, ycol, dcol, vq) for oname, (ycol, dcol) in OUTCOMES.items()}
        res["periods"][pn] = R
        po = R["within_repository"]
        log(pn, "eligible", len(owners), "| fail tau", po["fail"]["owner_level"].get("primary", {}).get("tau"),
            "| merged tau", po["merged"]["owner_level"].get("primary", {}).get("tau"),
            "| union share", po["union_fail_or_merged"]["share_of_eligible"], "| median MDE fail", R["mde"]["fail"]["median_mde_points"])
        ev(f"period {pn} done")

    # ---- hypotheses (mechanical) ----
    T = res["periods"]["test_q1_2026"]
    u = T["within_repository"]["union_fail_or_merged"]["share_of_eligible"]
    m = T["mde"]["fail"]["median_mde_points"]
    res["hypotheses"] = {
        "H1": {"statement": ">= 25% of eligible owners have |shrunk D| >= 4 points in fail or merged (within repository, test quarter)",
               "share": u, "n_owners": T["within_repository"]["union_fail_or_merged"]["n_owners_abs_shrunk_ge_4_in_fail_or_merged"],
               "n_eligible": T["n_eligible_owners"],
               "share_fail": T["within_repository"]["fail"]["owner_level"].get("primary", {}).get("share_abs_shrunk_ge_4_of_eligible"),
               "share_merged": T["within_repository"]["merged"]["owner_level"].get("primary", {}).get("share_abs_shrunk_ge_4_of_eligible"),
               "holds": bool(u is not None and u >= 0.25),
               "reading": "T5's kill criterion does not fire" if (u is not None and u >= 0.25) else "T5's own kill criterion fires"},
        "H2": {"statement": "median MDE for fail among eligible owners <= 4 points (test quarter)", "median_mde_points": m,
               "holds": bool(m is not None and m <= 4.0)},
    }
    log("H1", res["hypotheses"]["H1"]); log("H2", res["hypotheses"]["H2"])
    ev("hypotheses evaluated")
    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1)}
    with open(OUTF, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    log("wrote", OUTF)


if __name__ == "__main__":
    main()
