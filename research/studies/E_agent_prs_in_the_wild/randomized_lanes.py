"""E10. Randomized fast lanes per organisation, certified by the PRs that are still reviewed (pre-registered: E10_PREREG.md).

E8 (`org_controller.py`) found that a risk-selected lane certified on one organisation's own audits never opens, and
that the network-certified lane (E6b CERT/product/on) breaks per-organisation budgets where it is material. E10 tests a
RANDOM lane per organisation: a uniformly random share s_t of the organisation's eligible PRs skips review, and s_t is
sized from an exact bound on the failure rate of the eligible PRs that were still reviewed (the control group).
  R-ALL     (primary) probation (a deployment's first 20 PRs since the start of history are always reviewed); 14-day
            checkpoints; window = the organisation's eligible non-lane PRs opened in [t-70d, t-14d) and closed before t;
            U_t = exact one-sided 95% Clopper-Pearson bound x E6b "all" drift guard on the organisation's own PRs;
            n < 50 admits nothing; s_t = min(0.5, (B/1000) / ((1-pi) U_t e_t)).
  R-NOPROB  R-ALL without probation (every PR eligible).
  R-STRAT   two strata per organisation: stratum 1 = eligible PRs whose deployment record is at or below the network
            threshold of the checkpoint (E6b CERT/product/on network run of the same period, draw, label and B);
            stratum 2 = the other eligible PRs. Budget goes to stratum 1 first; what is left goes to stratum 2.
  R-FIXED   a fixed random lane of 5% of eligible PRs, no bound.
Comparators: D2 (network slice) on both periods and D1 (isolated certifier) on test, with E8's code (org_controller).
Draws: lane uniforms default_rng(1000 + s), audit uniforms default_rng(s), one uniform per full-stream PR, s = 1..50.
Run from the repo root: nice python research/studies/E_agent_prs_in_the_wild/randomized_lanes.py [--profile N]
Output: results/randomized_lanes.json
"""
import sys
sys.dont_write_bytecode = True
import hashlib, json, os, time, warnings  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import poisson  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import autonomy_controller as ac  # noqa: E402  (E6b module, used read-only)
import org_controller as oc  # noqa: E402  (E8 module, used read-only)
from autonomy_controller import DAY, STEP, WINDOW, LAG, G_K, LEVELS, TS, DEV_START, DEV_END, TEST_END, cp_vec  # noqa: E402

OUTF = os.path.join(ac.OUT, "randomized_lanes.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E10_PREREG.md"
B0, PI0 = 2.5, 0.1
B_EXPL = (5.0, 10.0)
S_MAX = 0.5                 # cap on the lane share
NMIN_WIN = 50               # window PRs needed before the lane admits anything
PROB_FIRST = 20             # probation: a deployment's first 20 PRs since the start of history
CP_D = 0.05                 # one-sided 95% Clopper-Pearson
S_FIXED = 0.05              # R-FIXED lane share
ALPHA = 0.05                # one-sided Poisson test
LANE_OFFSET = 1000          # lane uniforms: default_rng(1000 + s)
SEEDS = list(range(1, 51))
TEST_START = TS("2026-01-01")
PERIODS = {"dev": {"start": DEV_START, "end": DEV_END, "label": "2025-08-01 to 2025-12-31", "qe_factor": 5.0 / 3.0, "focal_min": 833},
           "test": {"start": TEST_START, "end": TEST_END, "label": "2026-01-01 to 2026-03-31", "qe_factor": 1.0, "focal_min": 500}}
QE_EDGES = [("1-99", 1, 100), ("100-299", 100, 300), ("300-499", 300, 500), ("500-999", 500, 1000), ("1000-1999", 1000, 2000),
            (">=2000", 2000, 10 ** 9)]
R_DESIGNS = ["R-ALL", "R-NOPROB", "R-STRAT", "R-FIXED"]
VARIANTS = {"primary": ("fail", B0), "B5.0": ("fail", 5.0), "B10.0": ("fail", 10.0), "fail_other": ("fail_other", B0)}
E8_VARIANT = {"primary": "D2", "B5.0": "D2_B5.0", "B10.0": "D2_B10.0", "fail_other": "D2_fail_other"}
T0 = time.time(); C0 = time.process_time()
warnings.filterwarnings("ignore", category=RuntimeWarning)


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


def band_edges(qe_factor):
    """Raw PR-count band edges for a period: quarter-equivalent edges x months/3, floored (500 -> 833 on dev)."""
    return [(nm, int(lo * qe_factor) if lo > 1 else 1, int(hi * qe_factor) if hi < 10 ** 9 else 10 ** 9) for nm, lo, hi in QE_EDGES]


# --------------------------------------------------------------------------------------------- randomized lanes
def r_sim(D, lab, start, end, B, pi, design, v, net=None, keep_tl=False):
    """One randomized-lane run over every organisation at once (vectorized by organisation id).
    D: full-stream arrays (created, closed, og, no, elig_prob). lab: label dict (fail, f7). v: lane uniforms.
    net: for R-STRAT, the network run of the same period, draw, label and B (risk, elig, theta per checkpoint).
    Returns the lane mask (full stream) and, if keep_tl, per-checkpoint per-organisation quantities."""
    cr, cl, og, no = D["created"], D["closed"], D["og"], D["no"]
    fail, f7 = lab["fail"], lab["f7"]
    n = len(cr)
    elig = np.ones(n, bool) if design == "R-NOPROB" else D["elig_prob"]
    inlane = np.zeros(n, bool)
    b = B / 1000.0
    ss = lambda x: int(np.searchsorted(cr, x, side="left"))  # noqa: E731  (created is sorted)
    tl = []
    for t in range(int(start), int(end), STEP):
        p0, p1 = ss(t), ss(min(t + STEP, end))
        pe = elig[p0:p1]; po = og[p0:p1]; pv = v[p0:p1]
        if design == "R-FIXED":
            inlane[p0:p1] = pe & (pv < S_FIXED)
            if keep_tl:
                tl.append({"t": t, "groups": [{"s": np.full(no, S_FIXED)}]})
            continue
        w0, w1 = ss(t - LAG - WINDOW), ss(t - LAG)
        Wc = cl[w0:w1] < t; ogw = og[w0:w1]; el = elig[w0:w1]; L = inlane[w0:w1]; F = fail[w0:w1]; F7 = f7[w0:w1]
        allw = np.bincount(ogw[Wc], minlength=no).astype(float)
        ctrl = Wc & el & ~L
        # E6b "all" drift guard on the organisation's own PRs
        r0, r1 = ss(t - 21 * DAY), ss(t - 7 * DAY)
        rec = ~inlane[r0:r1]
        n_rec = np.bincount(og[r0:r1][rec], minlength=no).astype(float)
        x_rec = np.bincount(og[r0:r1][rec & f7[r0:r1]], minlength=no).astype(float)
        win = Wc & ~L
        n_win = np.bincount(ogw[win], minlength=no).astype(float)
        x_win = np.bincount(ogw[win & F7], minlength=no).astype(float)
        p_win = np.divide(x_win, n_win, out=np.zeros(no), where=n_win > 0)
        R = np.maximum(1.0, (x_rec + G_K) / (n_rec * p_win + G_K))
        if design == "R-STRAT":
            th = net["theta"].get(t)
            if th is None:
                s1w = np.zeros(w1 - w0, bool); s1p = np.zeros(p1 - p0, bool)
            else:
                s1w = net["elig"][w0:w1] & (net["risk"][w0:w1] <= th)
                s1p = net["elig"][p0:p1] & (net["risk"][p0:p1] <= th)
            groups = [(s1w, s1p), (~s1w, ~s1p)]
        else:
            groups = [(np.ones(w1 - w0, bool), np.ones(p1 - p0, bool))]
        left = np.full(no, b)
        rec_tl = {"t": t, "R": R, "x_rec": x_rec, "n_rec": n_rec, "p_win": p_win, "groups": []}
        for gw, gp in groups:
            cg = ctrl & gw
            n_g = np.bincount(ogw[cg], minlength=no).astype(float)
            x_g = np.bincount(ogw[cg & F], minlength=no).astype(float)
            e_g = np.divide(np.bincount(ogw[Wc & el & gw], minlength=no).astype(float), allw, out=np.zeros(no), where=allw > 0)
            ok = n_g >= NMIN_WIN
            U = np.full(no, np.nan)
            if ok.any():
                U[ok] = cp_vec(x_g[ok], n_g[ok], CP_D)
            den = (1 - pi) * U * R * e_g
            okd = ok & (den > 0)
            s_g = np.zeros(no)
            s_g[okd] = np.minimum(S_MAX, left[okd] / den[okd])
            left = np.where(okd, np.maximum(0.0, left - s_g * np.where(okd, den, 0.0)), left)
            inlane[p0:p1] |= pe & gp & (pv < s_g[po])
            if keep_tl:
                rec_tl["groups"].append({"n": n_g, "x": x_g, "U": U, "e": e_g, "s": s_g})
        if keep_tl:
            tl.append(rec_tl)
    return inlane, tl


def counts(D, lab, start, end, lane, aud, ev_slice):
    """Per-organisation counts over PRs opened in [start, end): lane, audits, escapes, lane failures."""
    a, b_ = ev_slice
    og = D["og"][a:b_]; no = D["no"]
    L = lane[a:b_]; Au = aud[a:b_] & L; F = lab["fail"][a:b_]
    return {"lane": np.bincount(og[L], minlength=no), "aud": np.bincount(og[Au], minlength=no),
            "esc": np.bincount(og[L & ~Au & F], minlength=no), "lfail": np.bincount(og[L & F], minlength=no)}


# ---------------------------------------------------------------------------------------------------- measures
def measures(c, N, B):
    """Per-organisation measures from counts (organisations with N > 0)."""
    Nf = N.astype(float)
    mu = B * Nf / 1000.0
    p = np.where(c["esc"] > 0, poisson.sf(c["esc"] - 1, mu), 1.0)
    return {"coverage": c["lane"] / Nf, "skipped": (c["lane"] - c["aud"]) / Nf, "epk": 1000.0 * c["esc"] / Nf,
            "compliant": 1000.0 * c["esc"] <= B * Nf, "p_pois": p, "sig": p < ALPHA}


def aggregate(c, N, B, idx):
    if c is None or len(idx) == 0:
        return None
    lane, aud, esc, lf = (c[k][idx].astype(float) for k in ("lane", "aud", "esc", "lfail"))
    Nn = N[idx].astype(float)
    m = measures({k: c[k][idx] for k in c}, N[idx], B)
    return {"n_orgs": int(len(idx)), "n_prs": int(Nn.sum()), "pooled_coverage": float(lane.sum() / Nn.sum()),
            "pooled_escapes_per_1000": float(1000.0 * esc.sum() / Nn.sum()), "median_coverage": float(np.median(m["coverage"])),
            "share_significantly_over_B": float(np.mean(m["sig"])), "n_significantly_over_B": int(m["sig"].sum()),
            "share_compliant": float(np.mean(m["compliant"])), "n_over_B": int((~m["compliant"]).sum()),
            "pooled_reviews_skipped_share": float((lane - aud).sum() / Nn.sum()), "pooled_audit_share": float(aud.sum() / Nn.sum()),
            "pooled_lane_fail_per_pr": float(lf.sum() / lane.sum()) if lane.sum() else None,
            "share_orgs_with_lane": float(np.mean(lane > 0))}


def summarize(vals):
    v = np.array([np.nan if x is None else x for x in vals], float)
    ok = v[np.isfinite(v)]
    if not len(ok):
        return {"primary": None, "median": None, "p05": None, "p95": None, "n_draws": 0}
    return {"primary": None if not np.isfinite(v[0]) else float(v[0]), "median": float(np.median(ok)),
            "p05": float(np.percentile(ok, 5)), "p95": float(np.percentile(ok, 95)), "n_draws": int(len(ok))}


IMPLEMENTATION_CHOICES = [
    "Data and owners: autonomy_controller.prepare() (the E6b/E8 sorted stream of 332,406 closed PRs) and owner = "
    "repo_url.split('/')[-2], as in E8. All organisations with at least one PR opened in the period are simulated; "
    "every one of them is in a volume band.",
    "Focal sets: test = owners with >= 500 PRs opened 2026-01-01..2026-03-31 (E8's 32 focal organisations); dev = "
    "owners with >= 833 PRs opened 2025-08-01..2025-12-31, as the pre-registration states. Dev therefore has only 4 "
    "focal organisations; this is reported, not changed.",
    "Volume bands are in PRs per quarter-equivalent: 1-99, 100-299, 300-499 (E8's secondary band), 500-999, "
    "1000-1999, >= 2000. On dev the raw-count edges are the quarter edges x 5/3, floored (166, 500, 833, 1666, 3333), "
    "so the 500 edge maps to the pre-registered 833. Per-organisation tables are written for organisations with "
    ">= 300 PRs per quarter-equivalent (82 on test, 15 on dev); smaller organisations enter only the band aggregates "
    "and the significance counts.",
    "Probation: a deployment (agent x repo, E6b's dep) is eligible from its 21st PR in the full sorted stream (rank "
    "by created_t, closed_t, stable), counting every PR the cache holds since the start of history. Probation PRs are "
    "never in the lane. R-NOPROB makes every PR eligible.",
    "Checkpoints: t = start + 14k days, t < end (dev 11, test 7). Each eligible PR opened in [t, min(t+14d, end)) "
    "enters the lane if its lane uniform v < s_t of its organisation (and, for R-STRAT, of its stratum).",
    "Window (control group): the organisation's eligible PRs not in the lane (audited lane PRs excluded), opened in "
    "[t-70d, t-14d) and closed before t. x = failures (label of the run), n = count. History before the start is "
    "imported: early windows are pre-start PRs, none in the lane.",
    "Bound: U_t = beta.ppf(0.95, x+1, n-x) (autonomy_controller.cp_vec with d = 0.05; 1.0 if x = n). If n < 50 the "
    "organisation's lane (or stratum) admits nothing at that checkpoint.",
    "Drift guard: E6b's 'all' guard computed on the organisation's own PRs, exactly as E6b's code: rec = all of the "
    "organisation's PRs opened in [t-21d, t-7d) that are not in the lane (closed or not, eligible or not); x_rec = "
    "their 7-day failures (fail and closed within 7 days of opening); p_win = 7-day failure rate of the "
    "organisation's non-lane PRs in the window (opened [t-70d, t-14d), closed before t, eligible or not; 0 if none); "
    "R = max(1, (x_rec + 5) / (n_rec x p_win + 5)). The inflated bound is U_t x R.",
    "Eligible share e_t: eligible PRs (lane or not) / all PRs of the organisation, both counted over PRs opened in "
    "[t-70d, t-14d) and closed before t (the window's population). For R-NOPROB e_t = 1.",
    "Lane share: s_t = min(0.5, (B/1000) / ((1 - pi) x U_t x R x e_t)), computed with unrounded values.",
    "Audits: a lane PR is audited if its audit uniform u < pi = 0.10, u = default_rng(s).random(332406) over the full "
    "stream (seed 1 = E6's draw, the same uniforms as E8). Lane uniforms: v = default_rng(1000 + s).random(332406). "
    "The same v and u are used by R-ALL, R-NOPROB, R-STRAT and R-FIXED (common random numbers).",
    "R-STRAT strata: at checkpoint t, theta_t is the network threshold of the E6b CERT/product/on run (E8's "
    "simulate_inj) of the same period, draw, label and budget. Stratum 1 = R-ALL-eligible PRs that are network-eligible "
    "(>= K_MIN feedback) with network record score (f_fb at open, from the network run's records) <= theta_t; stratum "
    "2 = the other R-ALL-eligible PRs. The same theta_t defines stratum 1 both in the window and for the PRs opened in "
    "[t, t+14d). If the network lane is closed at t, stratum 1 is empty. Each stratum has its own window, n >= 50 "
    "rule, U and e (stratum's eligible PRs / all the organisation's window PRs); R is shared. s_1 = min(0.5, b / "
    "((1-pi) U_1 R e_1)); the budget left, b - s_1 (1-pi) U_1 R e_1 (0 if s_1 is not capped; b if stratum 1 admits "
    "nothing), goes to stratum 2 by the same formula.",
    "R-FIXED: each R-ALL-eligible PR opened in the period enters the lane if v < 0.05, from the first checkpoint, with "
    "no bound and no n rule; lane PRs are audited at pi as in the other designs.",
    "Measures per organisation over PRs opened in the period: coverage = lane / N; review skipped = (lane - audited "
    "lane) / N; escapes = unaudited lane PRs with a failure; escapes per 1,000 = 1000 x escapes / N; realized "
    "compliance = escapes <= B x N / 1000; significantly over B = P(X >= escapes | Poisson(B x N / 1000)) < 0.05 "
    "(scipy poisson.sf(escapes - 1, mu)); 0 escapes gives p = 1.",
    "Aggregates over a set of organisations, per draw: pooled coverage and escapes (sums over the set), median "
    "coverage, share and number significantly over B, share compliant. Over draws: 'primary' = seed 1; median, p05, "
    "p95 = np.median / np.percentile (linear) of the per-draw aggregate over seeds 1-50.",
    "D2 (both periods): oc.simulate_inj on the full stream, CERT/product/on, pi 0.1, per draw, label and B; each "
    "organisation keeps the run's lane and audit flags (probation audits at 50% included), exactly E8's slicing. "
    "Per-organisation counts are taken with bincount over the full arrays instead of ac.evaluate per sub-stream; they "
    "are checked against E8's JSON on test. On test the grid and prior g are injected as E8 did (full stream, start "
    "2026-01-01); on dev they are computed by simulate_inj from the stream at start 2025-08-01 (as ac.simulate does). "
    "Asserted: the dev seed-1 run at B 2.5 reproduces E6b's dev CERT/product/on row.",
    "D1 (test only, as pre-registered): E8's isolated certifier (oc.substream + oc.simulate_inj, label fail, B 2.5, "
    "pi 0.1, injected global grid and g) re-run per draw for E8's 82 organisations (>= 300 test PRs), so that "
    "per-draw significance counts exist. Asserted equal to E8's JSON (primary-draw rows and 50-draw medians). D1 is "
    "not run for smaller organisations or exploratory variants (E8's JSON holds D1 at B 5/10 and fail_other on the "
    "primary draw).",
    "Reuse of E8: E8's JSON stores per-organisation values for the primary draw and 50-draw summaries, not per-draw "
    "values. Per-draw D1/D2 values are therefore recomputed with E8's own functions and asserted equal to every "
    "per-organisation value E8 stored for D1, D2, D2_B5.0, D2_B10.0 and D2_fail_other (rounded to 6 decimals).",
    "Hypotheses use the focal set, label fail, B 2.5, and the median over draws, as pre-registered. H1: median "
    "pooled R-ALL coverage >= 3%. H2: median share significantly over B <= 10% AND median pooled escapes per 1,000 "
    "<= 2.5. H3: median number significantly over B under R-ALL < the median under D2 (strict). H4: median over draws "
    "of the per-draw ratio R-ALL pooled coverage / D2 pooled coverage >= 0.40 (the ratio of medians is also "
    "reported). Primary-draw verdicts and per-draw pass counts are reported beside them. The same numbers are "
    "computed for the exploratory variants (B 5, B 10, fail_other) with their own B, labelled exploratory.",
    "fail_other: the label replaces fail everywhere in R designs (window failures, 7-day failures in the guard, "
    "escapes) and in the network run behind D2 and R-STRAT; eligibility (probation) does not depend on the label. B "
    "is not rescaled.",
    "Drift cases: organisations significantly over B under R-ALL on the primary draw (any volume band; detailed for "
    "those with >= 300 PRs per quarter-equivalent, counted by band otherwise). 'When': the 14-day periods with "
    "escapes. 'Why' is classified mechanically from the period's numbers: drift = the failure rate of the "
    "organisation's eligible reviewed (non-lane) PRs opened in the evaluation period exceeds the lane-weighted mean "
    "of the guarded bound U_t x R used for its lane PRs; lane draw = it does not, but the lane's own failure rate "
    "does; neither = both are within the bound (then the eligible share or small numbers carry the excess). The same "
    "rule is also applied to each 14-day period that carried escapes, with that period's own rates and bound "
    "(added after the first full run, see changes_after_test).",
    "Periods for 'when': 14-day intervals from the start, the last cut at the period end (dev Dec 19-31, test Mar "
    "26-31).",
]


# ---------------------------------------------------------------------------------------------------------- main
def main():
    prof = None
    if "--profile" in sys.argv:
        prof = int(sys.argv[sys.argv.index("--profile") + 1])
    plog = {"before_this_run": [
        "~2026-12-09 23:58 UTC: profile run (--profile 2: seeds 1-2) printed timings and the E6b/E8 reproduction checks only "
        "(dev D2 = E6b dev row; 0 per-organisation mismatches with E8); no E10 aggregate was computed or printed.",
        "~2026-12-10 00:01 UTC: scratch check (scratchpad e10_naive_check.py): a naive per-organisation loop gave lanes "
        "identical to r_sim for R-ALL, R-NOPROB and R-STRAT on github, Automattic, PrefectHQ and openai in both periods, "
        "on seed 999 (not one of the 50 E10 draws). Only lane sizes were printed. No code changed after it."],
        "started_at": now_utc()}
    seeds = SEEDS[:prof] if prof else SEEDS
    res = {"study": "E10", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "randomized_lanes.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("randomized_lanes.py", "org_controller.py", "autonomy_controller.py", "certified_autonomy.py")},
           "data_md5": {p: md5(p) for p in ("data/cache/E/e4_features.parquet", "data/cache/E/clean_labels.parquet")},
           "status": "exploratory: both periods were analysed in earlier studies (E5, E6, E6b, E8)",
           "design_fixed": {"B_primary": B0, "B_exploratory": list(B_EXPL), "pi": PI0, "s_max": S_MAX, "n_min_window": NMIN_WIN,
                            "probation_first_prs": PROB_FIRST, "bound": "exact one-sided 95% Clopper-Pearson x E6b 'all' drift guard (pseudo-count 5, 7-day failures)",
                            "window": "eligible non-lane PRs opened in [t-70d, t-14d), closed before t", "checkpoint_days": 14,
                            "r_fixed_share": S_FIXED, "poisson_alpha": ALPHA, "seeds": [seeds[0], seeds[-1]],
                            "lane_uniforms": "default_rng(1000 + s).random(n)", "audit_uniforms": "default_rng(s).random(n)",
                            "periods": {k: {"evaluate": v["label"], "start": ac.day(v["start"]), "focal_min_prs": v["focal_min"]} for k, v in PERIODS.items()}},
           "implementation_choices": IMPLEMENTATION_CHOICES, "changes_after_test": [
               "2026-12-10 00:06 UTC, after the first full run (00:02-00:05 UTC) had written every number: the drift-case "
               "reason was only computed over the whole evaluation period ('why', now 'why_whole_period'). For the one "
               "detailed test case (nodetool-ai) it said 'lane draw', although in both 14-day periods that carried its "
               "escapes the organisation's reviewed eligible PRs failed above the bound in force (2.7% vs 1.5% from "
               "Mar 12; 10.9% vs 0.73% from Mar 26). A per-period reason for each period with escapes "
               "('why_escape_periods', 'escapes_by_why', same rule applied to the period's own numbers) was added. "
               "Reporting only: no lane, draw, measure, aggregate or hypothesis changed. The first rerun stopped at a log "
               "line that still named the old key (fixed); the second rerun (00:08 UTC) gave aggregates, hypotheses, "
               "organisation tables and significance lists identical to the first run (checked by comparing the JSONs). "
               "This file is the third, final run of the same code with this note."]}

    # ---- data ----
    S, labs = ac.prepare()
    X = pd.read_parquet("data/cache/E/e4_features.parquet", columns=["id", "repo_url", "created_t", "closed_t"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    cr, cl = S["created"], S["closed"]
    assert np.array_equal(X.created_t.values.astype(np.int64), cr) and np.array_equal(X.closed_t.values.astype(np.int64), cl)
    assert np.all(np.diff(cr) >= 0)
    owner = X.repo_url.str.split("/").str[-2].values
    og, onames = pd.factorize(owner)
    og = og.astype(np.int64); no = len(onames)
    rank = pd.Series(S["dep"]).groupby(S["dep"]).cumcount().values
    D = {"created": cr, "closed": cl, "og": og, "no": no, "elig_prob": rank >= PROB_FIRST}
    n = S["n"]
    log(f"data: {n} PRs, {no} owners")
    plog["data_loaded_at"] = now_utc()

    # ---- E8 references and injected grid (test) ----
    E8 = json.load(open(os.path.join(ac.OUT, "org_controller.json")))
    E6B = json.load(open(os.path.join(ac.OUT, "autonomy_controller.json")))
    pre_t = cr < TEST_START
    inj = {}
    for lb in ("fail", "fail_other"):
        L = labs[lb]
        sim = ac.simulate(S, L, TEST_START, TEST_END, "cert", PI0, B=B0, guard="product", prob=True)
        inj[lb] = {"gvals": np.quantile(sim["risk"][pre_t & sim["elig"]], LEVELS), "g": L["failf"][pre_t].sum() / L["fbf"][pre_t].sum()}
        e8g = E8["global_grid_and_prior"][lb]
        assert np.allclose(np.unique(inj[lb]["gvals"]), e8g["grid_values"], atol=1e-6) and abs(inj[lb]["g"] - e8g["g"]) < 1e-6

    # ---- period set-up ----
    P = {}
    for pn, pp in PERIODS.items():
        st, en = pp["start"], pp["end"]
        a, b_ = int(np.searchsorted(cr, st)), int(np.searchsorted(cr, en))
        N = np.bincount(og[a:b_], minlength=no)
        active = np.flatnonzero(N > 0)
        edges = band_edges(pp["qe_factor"])
        bands = {nm: active[(N[active] >= lo) & (N[active] < hi)] for nm, lo, hi in edges}
        focal = active[N[active] >= pp["focal_min"]]
        focal = focal[np.lexsort((onames[focal], -N[focal]))]
        tab = active[N[active] >= edges[2][1]]          # >= 300 per quarter-equivalent
        tab = tab[np.lexsort((onames[tab], -N[tab]))]
        groups = {"focal": focal, "all": active, **{f"volume {nm}": ix for nm, ix in bands.items()}}
        P[pn] = {"start": st, "end": en, "ev": (a, b_), "N": N, "active": active, "focal": focal, "tab": tab, "groups": groups,
                 "edges": edges, "band_of": {int(o): nm for nm, ix in bands.items() for o in ix}}
        log(f"{pn}: {b_ - a} PRs, {len(active)} owners, focal {len(focal)}, tables {len(tab)}, bands " +
            ", ".join(f"{nm}:{len(ix)}" for nm, ix in bands.items()))
    res["sets"] = {pn: {"n_prs": int(p["ev"][1] - p["ev"][0]), "n_owners": int(len(p["active"])),
                        "focal": {"n_orgs": int(len(p["focal"])), "owners": [str(onames[o]) for o in p["focal"]],
                                  "n_prs": int(p["N"][p["focal"]].sum())},
                        "band_raw_edges": {nm: [lo, hi] for nm, lo, hi in p["edges"]},
                        "bands": {gn: {"n_orgs": int(len(ix)), "n_prs": int(p["N"][ix].sum())} for gn, ix in p["groups"].items()}}
                 for pn, p in P.items()}
    test_focal_e8 = list(E8["organisations"]["focal"]); test_tab_e8 = test_focal_e8 + list(E8["organisations"]["secondary"])
    assert [str(onames[o]) for o in P["test"]["focal"]] == test_focal_e8, "focal set differs from E8"
    assert sorted(str(onames[o]) for o in P["test"]["tab"]) == sorted(test_tab_e8)

    # ---- D1 sub-streams (test, E8's 82 organisations) ----
    d1_orgs = [int(o) for o in P["test"]["tab"]]
    upto = cr < TEST_END
    sub = {}
    for o in d1_orgs:
        idx = np.flatnonzero((og == o) & upto)
        So, lo = oc.substream(S, labs, idx)
        sub[o] = (So, lo, (So["created"] >= TEST_START) & (So["created"] < TEST_END))

    # ---- draws ----
    plog["first_run_at"] = now_utc()
    store = {pn: {vn: {d: [] for d in R_DESIGNS + ["D2"]} for vn in VARIANTS} for pn in P}
    store["test"]["primary"]["D1"] = []
    TL = {}                # primary-draw R-ALL timelines per period
    PRIM = {}              # primary-draw arrays for drift analysis
    tprof = {}

    def tick(k, t1):
        tprof[k] = tprof.get(k, 0.0) + time.time() - t1

    for s in seeds:
        ts = time.time()
        u = np.random.default_rng(s).random(n)
        v = np.random.default_rng(LANE_OFFSET + s).random(n)
        Sd = dict(S); Sd["u"] = u; Sd["u_l"] = u.tolist()
        for pn, p in P.items():
            st, en = p["start"], p["end"]
            for vn, (lb, B) in VARIANTS.items():
                lab = labs[lb]
                t1 = time.time()
                if pn == "test":
                    net = oc.simulate_inj(Sd, lab, st, en, PI0, B, "product", True, gvals=inj[lb]["gvals"], g_ffb=inj[lb]["g"])
                else:
                    net = oc.simulate_inj(Sd, lab, st, en, PI0, B, "product", True)
                tick("network", t1)
                if s == 1 and pn == "dev" and vn == "primary":
                    e = ac.evaluate(Sd, lab, net, st, en, B, PI0)
                    row = [r for r in E6B["dev"]["table"] if r["design"] == "CERT/product/on"][0]
                    je = ac.js(e)
                    ok = all(je[k] == row[k] for k in ("coverage", "lane_fail_per_pr", "escapes_per_1000_prs", "periods_over_B", "open_checkpoints", "pattern",
                                                       "reviews_skipped_share", "sentinel_reviews_share"))
                    res["reproduction_dev_D2_seed1_equals_E6b_dev_CERT_product_on"] = {"match": bool(ok), "this_module": {k: je[k] for k in ("coverage", "escapes_per_1000_prs", "periods_over_B", "pattern")},
                                                                                        "E6b": {k: row[k] for k in ("coverage", "escapes_per_1000_prs", "periods_over_B", "pattern")}}
                    assert ok, "dev D2 reproduction failed"
                aud_net = net["aud"] & net["inlane"]
                store[pn][vn]["D2"].append(counts(D, lab, st, en, net["inlane"], aud_net, p["ev"]))
                netinfo = {"risk": net["risk"], "elig": net["elig"], "theta": {c["t"]: c["theta"] for c in net["timeline"]}}
                aud_u = u < PI0
                t1 = time.time()
                for dsg in R_DESIGNS:
                    keep = s == 1 and vn == "primary" and dsg == "R-ALL"
                    lane, tl = r_sim(D, lab, st, en, B, PI0, dsg, v, net=netinfo if dsg == "R-STRAT" else None, keep_tl=keep)
                    store[pn][vn][dsg].append(counts(D, lab, st, en, lane, aud_u & lane, p["ev"]))
                    if keep:
                        TL[pn] = tl
                        PRIM[pn] = {"lane": lane, "aud": aud_u & lane}
                tick("randomized", t1)
            if pn == "test":
                t1 = time.time()
                lab = labs["fail"]
                c = {k: np.zeros(no, np.int64) for k in ("lane", "aud", "esc", "lfail")}
                for o in d1_orgs:
                    So, lo, tm = sub[o]
                    oc.set_draw(So, u)
                    sim = oc.simulate_inj(So, lo["fail"], TEST_START, TEST_END, PI0, B0, "product", True, gvals=inj["fail"]["gvals"], g_ffb=inj["fail"]["g"])
                    L = sim["inlane"] & tm; Au = sim["aud"] & L; F = lo["fail"]["fail"]
                    c["lane"][o] = L.sum(); c["aud"][o] = Au.sum(); c["esc"][o] = (L & ~Au & F).sum(); c["lfail"][o] = (L & F).sum()
                store["test"]["primary"]["D1"].append(c)
                tick("isolated_D1", t1)
        log(f"seed {s}: {time.time() - ts:.1f}s (cumulative " + ", ".join(f"{k} {v_:.0f}s" for k, v_ in tprof.items()) + ")")
        if s == 1:
            # E8 per-organisation primary-draw check (test)
            mism = 0
            for o in d1_orgs:
                nm = str(onames[o]); st_ = "focal" if nm in test_focal_e8 else "secondary"
                e8 = E8["organisations"][st_][nm]
                for dsg, vn in (("D1", "primary"), ("D2", "primary")):
                    c = store["test"][vn][dsg][0]
                    r8 = e8["primary_draw"][dsg]
                    mism += int(c["lane"][o] != r8["n_lane"]) + int(c["esc"][o] != r8["escapes"]) + int(c["aud"][o] != r8["n_audits"]) + int(P["test"]["N"][o] != r8["n_prs"])
                for vn in ("B5.0", "B10.0", "fail_other"):
                    c = store["test"][vn]["D2"][0]; r8 = e8["primary_draw_exploratory"][E8_VARIANT[vn]]
                    mism += int(c["lane"][o] != r8["n_lane"]) + int(c["esc"][o] != r8["escapes"])
            res["reproduction_E8_primary_draw"] = {"organisations": len(d1_orgs), "mismatches": mism}
            log("E8 primary-draw per-organisation check: mismatches", mism)
            assert mism == 0, "E8 primary draw not reproduced"
    plog["draws_finished_at"] = now_utc()
    if prof:
        log("profile only; per seed:", {k: round(v_ / len(seeds), 2) for k, v_ in tprof.items()}, "nothing written")
        return

    # ---- E8 50-draw per-organisation check (test) ----
    mism, nchk = 0, 0
    for o in d1_orgs:
        nm = str(onames[o]); st_ = "focal" if nm in test_focal_e8 else "secondary"
        od = E8["organisations"][st_][nm]["over_draws"]
        Nf = float(P["test"]["N"][o])
        for dsg, vn, key8, B in [("D1", "primary", "D1", B0), ("D2", "primary", "D2", B0), ("D2", "B5.0", "D2_B5.0", 5.0),
                                 ("D2", "B10.0", "D2_B10.0", 10.0), ("D2", "fail_other", "D2_fail_other", B0)]:
            cv = [c["lane"][o] / Nf for c in store["test"][vn][dsg]]; ep = [1000.0 * c["esc"][o] / Nf for c in store["test"][vn][dsg]]
            mine = {"coverage_median": np.median(cv), "coverage_p05": np.percentile(cv, 5), "coverage_p95": np.percentile(cv, 95),
                    "escapes_per_1000_median": np.median(ep), "escapes_per_1000_p95": np.percentile(ep, 95),
                    "share_draws_over_B": np.mean(np.array(ep) > B)}
            for k, val in mine.items():
                nchk += 1; mism += int(round(float(val), 6) != od[key8][k])
    res["reproduction_E8_over_draws"] = {"checks": nchk, "mismatches": mism}
    log("E8 50-draw per-organisation check:", nchk, "checks,", mism, "mismatches")
    assert mism == 0, "E8 over-draw values not reproduced"

    # ---- aggregates ----
    AGG, PER = {}, {}
    for pn, p in P.items():
        AGG[pn], PER[pn] = {}, {}
        for vn, (lb, B) in VARIANTS.items():
            AGG[pn][vn], PER[pn][vn] = {}, {}
            for dsg, lst in store[pn][vn].items():
                AGG[pn][vn][dsg], PER[pn][vn][dsg] = {}, {}
                for gn, ix in p["groups"].items():
                    if dsg == "D1" and not np.all(np.isin(ix, d1_orgs)):
                        continue
                    per = [aggregate(c, p["N"], B, ix) for c in lst]
                    if per[0] is None:
                        continue
                    PER[pn][vn][dsg][gn] = per
                    AGG[pn][vn][dsg][gn] = {k: summarize([q[k] for q in per]) for k in per[0]}
    res["aggregates"] = {"note": "per period, variant, design and group: primary draw (seed 1), median and 5th-95th percentiles over 50 draws. "
                                 "D1 is test-only and defined only for groups of E8's 82 organisations.",
                         "by_period": AGG}
    res["coverage_by_volume_band"] = {
        pn: {gn: {dsg: {k: AGG[pn]["primary"][dsg][gn][k]["median"] if gn in AGG[pn]["primary"][dsg] else None
                        for k in ("pooled_coverage", "median_coverage", "pooled_escapes_per_1000", "share_significantly_over_B")}
                  for dsg in AGG[pn]["primary"]}
             for gn in P[pn]["groups"]} for pn in P}

    # ---- hypotheses ----
    def hyp(pn, vn):
        B = VARIANTS[vn][1]
        g = PER[pn][vn]
        f = lambda dsg, k: [q[k] for q in g[dsg]["focal"]]  # noqa: E731
        md = lambda x: float(np.median(x))  # noqa: E731
        cov_r, cov_d2 = f("R-ALL", "pooled_coverage"), f("D2", "pooled_coverage")
        sh_r, esc_r = f("R-ALL", "share_significantly_over_B"), f("R-ALL", "pooled_escapes_per_1000")
        n_r, n_d2 = f("R-ALL", "n_significantly_over_B"), f("D2", "n_significantly_over_B")
        ratio = [a / b if b else (np.inf if a else np.nan) for a, b in zip(cov_r, cov_d2)]
        H = {}
        H["H1"] = {"claim": "R-ALL pooled focal coverage >= 3% (median over draws)",
                   "numbers": {"pooled_coverage_median": md(cov_r), "primary": cov_r[0], "p05": float(np.percentile(cov_r, 5)), "p95": float(np.percentile(cov_r, 95)),
                               "draws_meeting": int(sum(x >= 0.03 for x in cov_r)),
                               "E8_D1_pooled_focal_coverage_test": E8["hypotheses"]["focal"]["H4"]["numbers"]["D1_pooled_coverage_median"]},
                   "met": bool(md(cov_r) >= 0.03), "met_primary": bool(cov_r[0] >= 0.03)}
        H["H2"] = {"claim": "at most 10% of focal organisations significantly over B under R-ALL, and pooled focal escapes <= B (medians over draws)", "B": B,
                   "numbers": {"share_significantly_over_B_median": md(sh_r), "share_primary": sh_r[0], "share_p05": float(np.percentile(sh_r, 5)),
                               "share_p95": float(np.percentile(sh_r, 95)), "n_focal": int(len(P[pn]["focal"])),
                               "pooled_escapes_per_1000_median": md(esc_r), "pooled_primary": esc_r[0], "pooled_p05": float(np.percentile(esc_r, 5)),
                               "pooled_p95": float(np.percentile(esc_r, 95)),
                               "draws_meeting_both": int(sum(a <= 0.10 and b <= B for a, b in zip(sh_r, esc_r)))},
                   "met": bool(md(sh_r) <= 0.10 and md(esc_r) <= B), "met_primary": bool(sh_r[0] <= 0.10 and esc_r[0] <= B)}
        H["H3"] = {"claim": "fewer focal organisations significantly over B under R-ALL than under D2 (medians over draws)",
                   "numbers": {"n_sig_R_ALL_median": md(n_r), "n_sig_D2_median": md(n_d2), "n_sig_R_ALL_primary": n_r[0], "n_sig_D2_primary": n_d2[0],
                               "draws_R_fewer": int(sum(a < b for a, b in zip(n_r, n_d2))), "draws_equal": int(sum(a == b for a, b in zip(n_r, n_d2)))},
                   "met": bool(md(n_r) < md(n_d2)), "met_primary": bool(n_r[0] < n_d2[0])}
        H["H4"] = {"claim": "R-ALL pooled focal coverage >= 40% of D2's (median over draws of the per-draw ratio)",
                   "numbers": {"ratio_median": md(ratio), "ratio_primary": ratio[0], "ratio_p05": float(np.percentile(ratio, 5)), "ratio_p95": float(np.percentile(ratio, 95)),
                               "ratio_of_medians": md(cov_r) / md(cov_d2) if md(cov_d2) else None, "R_ALL_pooled_coverage_median": md(cov_r),
                               "D2_pooled_coverage_median": md(cov_d2), "draws_meeting": int(sum(x >= 0.40 for x in ratio))},
                   "met": bool(md(ratio) >= 0.40), "met_primary": bool(ratio[0] >= 0.40)}
        h = {k: x["met"] for k, x in H.items()}
        if h["H1"] and h["H2"] and h["H3"]:
            rd = "H1-H3 hold: randomization makes per-organisation certification possible at these volumes."
        else:
            rd = "Not all of H1-H3 hold: " + ", ".join(k for k in ("H1", "H2", "H3") if not h[k]) + " fail."
        if not h["H2"]:
            rd += " H2 fails: drift between the lagged window and the period defeats the bound (see drift_cases)."
        rd += " H4 holds: R-ALL keeps >= 40% of D2's coverage." if h["H4"] else " H4 fails: the price is coverage."
        H["pre_declared_reading"] = rd
        return H

    res["hypotheses"] = {"status": "exploratory: both periods were used in earlier studies; H1-H4 evaluated mechanically per period",
                         **{pn: {"primary": hyp(pn, "primary"), "exploratory_variants": {vn: hyp(pn, vn) for vn in VARIANTS if vn != "primary"}} for pn in P}}
    for pn in P:
        log(pn, {k: v_["met"] for k, v_ in res["hypotheses"][pn]["primary"].items() if k.startswith("H")})

    # ---- per-organisation tables ----
    tables = {}
    for pn, p in P.items():
        tables[pn] = {}
        st, en = p["start"], p["end"]
        a, b_ = p["ev"]
        F = labs["fail"]["fail"]
        elig_n = np.bincount(og[a:b_][D["elig_prob"][a:b_]], minlength=no)
        base_f = np.bincount(og[a:b_][F[a:b_]], minlength=no)
        for o in p["tab"]:
            o = int(o); nm = str(onames[o]); Nf = float(p["N"][o])
            t = {"info": {"n_prs": int(p["N"][o]), "focal": bool(o in set(p["focal"].tolist())), "volume_band": p["band_of"][o],
                          "base_fail_per_pr": base_f[o] / Nf, "eligible_share_in_period": elig_n[o] / Nf,
                          "n_prs_before_start": int(((og == o) & (cr < st)).sum())},
                 "primary_draw": {}, "over_draws": {}, "exploratory_primary_draw": {}}
            for vn, (lb, B) in VARIANTS.items():
                for dsg, lst in store[pn][vn].items():
                    if dsg == "D1" and o not in sub:
                        continue
                    c0 = {k: lst[0][k][o:o + 1] for k in lst[0]}
                    m0 = measures(c0, p["N"][o:o + 1], B)
                    row = {"n_lane": int(c0["lane"][0]), "coverage": float(m0["coverage"][0]), "n_audits": int(c0["aud"][0]), "escapes": int(c0["esc"][0]),
                           "escapes_per_1000_prs": float(m0["epk"][0]), "compliant": bool(m0["compliant"][0]), "poisson_p": float(m0["p_pois"][0]),
                           "significantly_over_B": bool(m0["sig"][0])}
                    if vn == "primary":
                        row.update({"reviews_skipped_share": float(m0["skipped"][0]),
                                    "lane_fail_per_pr": float(c0["lfail"][0] / c0["lane"][0]) if c0["lane"][0] else None})
                        t["primary_draw"][dsg] = row
                    else:
                        t["exploratory_primary_draw"][f"{dsg} {vn}"] = row
                    cv = np.array([c["lane"][o] for c in lst]) / Nf; es = np.array([c["esc"][o] for c in lst])
                    ep = 1000.0 * es / Nf
                    pv = np.where(es > 0, poisson.sf(es - 1, B * Nf / 1000.0), 1.0)
                    key = dsg if vn == "primary" else f"{dsg} {vn}"
                    t["over_draws"][key] = {"coverage_median": float(np.median(cv)), "coverage_p05": float(np.percentile(cv, 5)), "coverage_p95": float(np.percentile(cv, 95)),
                                            "escapes_per_1000_median": float(np.median(ep)), "escapes_per_1000_p05": float(np.percentile(ep, 5)),
                                            "escapes_per_1000_p95": float(np.percentile(ep, 95)), "share_draws_over_B": float(np.mean(ep > B)),
                                            "share_draws_significantly_over_B": float(np.mean(pv < ALPHA))}
            if t["info"]["focal"]:
                t["R_ALL_primary_timeline"] = [{"date": ac.day(c["t"]), "n": int(c["groups"][0]["n"][o]), "x": int(c["groups"][0]["x"][o]),
                                                "U": None if not np.isfinite(c["groups"][0]["U"][o]) else float(c["groups"][0]["U"][o]),
                                                "R": float(c["R"][o]), "e": float(c["groups"][0]["e"][o]), "s": float(c["groups"][0]["s"][o])} for c in TL[pn]]
            tables[pn][nm] = t
    res["organisations"] = tables

    # ---- drift cases (R-ALL, primary draw) ----
    drift = {}
    F = labs["fail"]["fail"]
    for pn, p in P.items():
        st, en = p["start"], p["end"]
        a, b_ = p["ev"]
        c0 = store[pn]["primary"]["R-ALL"][0]
        m0 = measures(c0, p["N"], B0)
        sig = [int(o) for o in p["active"] if m0["sig"][o]]
        lane, aud = PRIM[pn]["lane"], PRIM[pn]["aud"]
        elig = D["elig_prob"]
        cases = []
        by_band = {}
        for o in sig:
            by_band[p["band_of"][o]] = by_band.get(p["band_of"][o], 0) + 1
        for o in sorted(sig, key=lambda o: -p["N"][o]):
            if p["N"][o] < p["edges"][2][1]:
                continue
            rows, bw_num, bw_den = [], 0.0, 0.0
            for k, c in enumerate(TL[pn]):
                t = c["t"]
                i0, i1 = int(np.searchsorted(cr, t)), int(np.searchsorted(cr, min(t + STEP, en)))
                mo = og[i0:i1] == o
                Lm = lane[i0:i1] & mo; Em = elig[i0:i1] & mo; Rv = Em & ~lane[i0:i1]
                esc = Lm & ~aud[i0:i1] & F[i0:i1]
                g0 = c["groups"][0]
                U = g0["U"][o]; bound = U * c["R"][o] if np.isfinite(U) else None
                if bound is not None and Lm.sum():
                    bw_num += bound * Lm.sum(); bw_den += Lm.sum()
                rows.append({"period_start": ac.day(t), "window_n": int(g0["n"][o]), "window_x": int(g0["x"][o]),
                             "U": None if not np.isfinite(U) else float(U), "R": float(c["R"][o]), "bound_U_x_R": bound,
                             "e_window": float(g0["e"][o]), "s": float(g0["s"][o]), "n_prs": int(mo.sum()),
                             "e_period": float(Em.sum() / mo.sum()) if mo.sum() else None, "n_lane": int(Lm.sum()),
                             "lane_failures": int((Lm & F[i0:i1]).sum()), "escapes": int(esc.sum()),
                             "reviewed_eligible_fail_per_pr": float(F[i0:i1][Rv].mean()) if Rv.any() else None,
                             "lane_fail_per_pr": float(F[i0:i1][Lm].mean()) if Lm.any() else None})
                r_ = rows[-1]
                if r_["escapes"] > 0:     # per-period reason (added after the first full run; see changes_after_test)
                    r_["why"] = ("no bound in force" if bound is None else
                                 "drift" if r_["reviewed_eligible_fail_per_pr"] is not None and r_["reviewed_eligible_fail_per_pr"] > bound else
                                 "lane draw" if r_["lane_fail_per_pr"] > bound else "neither")
            m = og[a:b_] == o
            Lm = lane[a:b_] & m; Rv = elig[a:b_] & m & ~lane[a:b_]
            f_lane = float(F[a:b_][Lm].mean()) if Lm.any() else None
            f_rev = float(F[a:b_][Rv].mean()) if Rv.any() else None
            bw = bw_num / bw_den if bw_den else None
            if bw is None:
                why = "no bound in force"
            elif f_rev is not None and f_rev > bw:
                why = "drift"
            elif f_lane is not None and f_lane > bw:
                why = "lane draw"
            else:
                why = "neither"
            nm = str(onames[o])
            cases.append({"owner": nm, "n_prs": int(p["N"][o]), "volume_band": p["band_of"][o], "focal": bool(o in set(p["focal"].tolist())),
                          "escapes": int(c0["esc"][o]), "escapes_per_1000_prs": float(m0["epk"][o]), "poisson_p": float(m0["p_pois"][o]),
                          "coverage": float(m0["coverage"][o]), "lane_fail_per_pr": f_lane, "reviewed_eligible_fail_per_pr_period": f_rev,
                          "lane_weighted_bound": bw, "why_whole_period": why,
                          "why_escape_periods": {r["period_start"]: r["why"] for r in rows if r["escapes"] > 0},
                          "escapes_by_why": {w_: int(sum(r["escapes"] for r in rows if r.get("why") == w_)) for w_ in ("drift", "lane draw", "neither", "no bound in force")},
                          "when": [r["period_start"] for r in rows if r["escapes"] > 0],
                          "share_draws_significantly_over_B": tables[pn][nm]["over_draws"]["R-ALL"]["share_draws_significantly_over_B"],
                          "periods": rows})
        names_by_design = {}
        for dsg in R_DESIGNS + ["D2"] + (["D1"] if pn == "test" else []):
            cc = store[pn]["primary"][dsg][0]
            mm = measures(cc, p["N"], B0)
            pool = p["active"] if dsg != "D1" else np.array(d1_orgs)
            names_by_design[dsg] = {"focal": [str(onames[o]) for o in p["focal"] if mm["sig"][o]],
                                    ">=300_per_quarter": [str(onames[o]) for o in p["tab"] if mm["sig"][o] and (dsg != "D1" or o in sub)],
                                    "n_all_orgs": int(mm["sig"][pool].sum()) if dsg != "D1" else int(mm["sig"][pool].sum())}
        drift[pn] = {"design": "R-ALL", "draw": "primary (seed 1)", "n_significantly_over_B": len(sig), "by_band": by_band,
                     "detailed_cases_ge_300_per_quarter": cases, "significantly_over_B_by_design_primary_draw": names_by_design}
        log(pn, "R-ALL significantly over B (primary):", len(sig), by_band, [(c_["owner"], c_["why_escape_periods"]) for c_ in cases])
    res["drift_cases"] = drift

    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1),
                      "per_seed_seconds": {k: round(v_ / len(seeds), 2) for k, v_ in tprof.items()}}
    with open(OUTF, "w") as fh:
        fh.write(ac.dumps(ac.js(res)) + "\n")
    log("wrote", OUTF)


if __name__ == "__main__":
    main()
