"""E14: the red team's $0 checks X1, X2, X6 and X9 (pre-registered: E14_PREREG.md). Everything here is exploratory.

X1  Can a holdout certify a realistic AI-approval lane? Stand-in lanes of L = 20/40/60% of each focal organisation's
    PRs, ranked by (a) E11 S3 AI-reviewer silence then size, (b) E11 S1 size, (c) E11 S2 file kind then size, (d) random.
    f_L on fail and fail_other; escapes per 1,000 at pi = 5/10/20%; pi* to certify at B = 2.5/5/10/25 from the
    organisation's own quarter of holdout PRs (exact one-sided 95% bound).
X2  Precision and recall of fail and fail_other against the 400-PR blind annotation sample, population-weighted, with
    bootstrap CIs, recomputed from the per-PR annotations. E10 escapes restated as label escapes x precision / recall.
    B_label = 2.5 x recall / precision, and E10's R-ALL re-run at B_label (randomized_lanes.r_sim, imported unchanged).
X6  Break-even cost per escape per focal organisation, R-ALL test, $29 x coverage x N / escapes, at B = 2.5, 5, 10,
    in label and recall-corrected units.
X9  Market structure in the test quarter: (a) organisations with >= 2 AI review products each on >= 50 of their PRs
    (E9's reviewer identification, aireview_lanes.build_signals); (b) docs-only, tests-only or tooling (config or
    dependency only) groups of >= 800 PRs within one organisation (E11's S2 file kind).
Run from the repo root: nice -n 10 python research/studies/E_agent_prs_in_the_wild/redteam_checks.py
Output: results/redteam_checks.json
"""
import sys
sys.dont_write_bytecode = True
import glob, hashlib, json, os, time, warnings  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import autonomy_controller as ac  # noqa: E402  (E6b, read-only)
import randomized_lanes as rl  # noqa: E402  (E10, read-only: r_sim, counts, aggregate, PERIODS)
import aireview_lanes as ar  # noqa: E402  (E9, read-only: reviewer list and build_signals)
import validate_annotations as va  # noqa: E402  (annotation weights: population_strata, wmean)
from autonomy_controller import cp_vec  # noqa: E402

CACHE = "data/cache/E"
SIGF = os.path.join(CACHE, "e11_signals.parquet")
OUTF = os.path.join(ac.OUT, "redteam_checks.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E14_PREREG.md"
ANNOT_KEY = os.environ.get("E_ANNOT_KEY", va.KEY)
ANNOT_GLOB = "data/cache/E/annot/out/batch_*.json"
SEEDS = rl.SEEDS
PI0 = rl.PI0
LSIZES = (0.20, 0.40, 0.60)
PI_REPORT = (0.05, 0.10, 0.20)
B_CERT = (2.5, 5.0, 10.0, 25.0)
PI_GRID = np.arange(1, 101) / 200.0          # 0.5% .. 50% in steps of 0.5 percentage points
CP_D = 0.05
LANES = {"a": "AI-reviewer silence before human feedback (E11 S3: silent, then not AI-reviewed, then flagged), then pre-feedback size",
         "b": "pre-feedback size (E11 S1 lines; no commit row last)",
         "c": "file kind (E11 S2: docs, tests, config/deps, other, no commit row), then pre-feedback size",
         "d": "random (reference)"}
LABELS = ("fail", "fail_other")
N_BOOT = 2000
BOOT_SEED = 14
VALUE_PER_SKIP = 29.0                        # ECONOMICS.md 4.2: net value per agent PR = $29 x coverage
X6_B = (2.5, 5.0, 10.0)
X9_MIN_PR_PER_PRODUCT = 50
X9_MIN_GROUP = 800
X9_KINDS = {0: "docs only", 1: "tests only", 2: "tooling (config/deps only)"}
T0 = time.time(); C0 = time.process_time()
warnings.filterwarnings("ignore", category=RuntimeWarning)

# Runs of this file before the one that wrote the JSON (kept honest by hand; see changes_after_test).
PRIOR_RUNS = []
CHANGES_AFTER_TEST = []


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


def pct(a, q):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return float(np.percentile(a, q)) if len(a) else None


def med_inf(a):
    """Median that keeps +inf ('never' / 'no escapes'); returns float (possibly inf)."""
    a = np.asarray(a, float)
    a = a[~np.isnan(a)]
    return float(np.median(a)) if len(a) else float("nan")


def show(x, inf_word):
    if x is None:
        return None
    x = float(x)
    if np.isnan(x):
        return None
    return inf_word if np.isinf(x) else x


IMPLEMENTATION_CHOICES = [
    "Data: autonomy_controller.prepare() (the E6b/E8/E10 sorted stream of 332,406 closed PRs); owner = "
    "repo_url.split('/')[-2]; periods, focal sets and probation exactly as randomized_lanes.main (test focal = E10's 32 "
    "organisations, asserted; dev focal = E10's 4). Test (Jan-Mar 2026) is primary, dev (Aug-Dec 2025) secondary.",
    "Draws: seeds 1-50, lane/tie-break uniforms v = default_rng(1000 + s).random(n), holdout/audit uniforms u = "
    "default_rng(s).random(n), one uniform per full-stream PR (E10's draws). Seed 1 is the primary draw.",
    # X1
    "X1 lanes: all PRs the organisation opened in the period (no probation: a buyer's approver lane applies to every "
    "PR). Each PR is ranked lowest-risk first; the lane is the first round(L x N) PRs. (a) S3 order AI-silent, then not "
    "AI-reviewed, then AI-flagged (E11 Amendment-1 S3: AI activity within 24 h and before human feedback), then "
    "pre-feedback lines ascending; (b) pre-feedback lines ascending; (c) S2 kind in E11's order docs, tests, config/deps, "
    "other, no commit row, then pre-feedback lines ascending. In (a)-(c) PRs with no pre-feedback commit row have "
    "unknown size and rank after every sized PR of their group. Remaining ties are broken by the draw's lane uniform v; "
    "(d) ranks by v alone. The S3 category order (not-reviewed before flagged) is a choice made before running: "
    "silence ranks first as the prereg says, flagged last because a flag is a risk signal.",
    "X1 f_L (primary, as pre-registered): lane failures / lane PRs with human feedback on that label (fail: "
    "has_human_feedback; fail_other: fb_other). Secondary, reported beside it: f_L per lane PR (failures / lane PRs), "
    "which is E10's unit. The primary unit treats lane PRs without feedback as if they failed at the rate of those with "
    "feedback, so it is the larger of the two.",
    "X1 escapes per 1,000 of all the organisation's PRs at holdout pi: (lane PRs / N) x (1 - pi) x f_L x 1,000, the "
    "pre-registered formula (an expectation, not a simulated count).",
    "X1 pi*: holdout = lane PRs with u < pi (nested in pi). For each pi on the grid 0.5%, 1.0%, ..., 50%: x = holdout "
    "failures, n = holdout PRs with feedback (primary unit) or all holdout PRs (per-PR unit); U = exact one-sided 95% "
    "Clopper-Pearson bound (autonomy_controller.cp_vec, 1.0 if n = 0 or x = n). The lane is certified at pi if (lane "
    "PRs / N) x (1 - pi) x U x 1,000 <= B. pi* = the smallest grid pi that certifies; 'never' if none up to 50% does. "
    "Per organisation, pi* is summarized as the median over the 50 draws (never = +inf).",
    "X1 counts and readings: 'certifies at pi <= 10%' means pi* <= 0.10 in a draw. The count of focal organisations "
    "is taken per draw; the reading uses the median over draws (seed 1 and the count of organisations whose median pi* "
    "<= 10% are reported beside it). The reading is applied per lane (a), (b), (c), (d), with label fail, primary f_L "
    "unit, test period, L = 20%, B = 5. The prereg names no single lane, so all four are reported; 'best of (a)-(c)' (an "
    "organisation counts if any of the three certifies in that draw) is reported as a secondary count, and it is a "
    "selection over three lanes. The escape reading uses the median over the 32 organisations of each organisation's "
    "median-over-draws escapes per 1,000 at pi = 10%.",
    # X2
    "X2 sample: the 400 annotated PRs (validate_annotations.py: key file $E_ANNOT_KEY, default the scratchpad path in "
    "validate_annotations.KEY; blind labels data/cache/E/annot/out/batch_*.json, deduplicated on mid). Truth = "
    "feedback_reports_defect (missing = False). Predictions: fail from e4_features.parquet and fail_other from "
    "clean_labels.parquet, merged on PR id. Weights = N_stratum / n_annotated_stratum with "
    "validate_annotations.population_strata() (closed PRs with human feedback, 6 strata). Precision = weighted share "
    "of predicted positives that are true; recall = weighted share of true positives that are predicted.",
    "X2 bootstrap: 2,000 stratified resamples (PRs resampled with replacement within each of the 6 strata, weights "
    "fixed at N_stratum / n_stratum), default_rng(14); 95% percentile intervals. The ratio precision / recall is taken "
    "per resample. Sensitivity: the unstratified PR-level bootstrap of validate_annotations.pr_stats (resample all 400 "
    "PRs, weights fixed), same seed and size. Check: fail equals the stored human_fail_report label on all 400 PRs, so "
    "the point precision and recall of fail must equal the stored human_failure_report figures to 4 decimals; the "
    "stored CIs are not reused.",
    "X2 correction: corrected escapes = label escapes x precision / recall (point ratio), with an interval from the "
    "bootstrap percentiles of the ratio. Applied to E10 R-ALL focal pooled escapes (median over draws and seed 1) and "
    "per focal organisation (median over draws), test primary and dev secondary, label fail with fail's ratio and "
    "label fail_other with fail_other's ratio. The R-ALL draws are re-run here with randomized_lanes.r_sim and "
    "asserted equal to E10's stored per-organisation medians and pooled aggregates.",
    "X2 B_label = 2.5 x recall / precision (point), for fail and for fail_other. R-ALL (rl.r_sim, design 'R-ALL', "
    "pi 0.10, both periods, 50 draws) is re-run at B_label with that label. Reported: pooled and median focal coverage, "
    "pooled escapes in label units and in corrected units (x precision / recall), and the number of focal "
    "organisations significantly over B_label (label units, E10's Poisson test). Sensitivity runs at B_label computed "
    "from the 2.5th and 97.5th bootstrap percentiles of recall / precision.",
    "X2 reading: corrected pooled focal escapes (test, label fail, median over draws, point ratio) > 2.5 deletes "
    "'within budget' (restated as label units with the annotation-unit figure); <= 2.5 keeps it.",
    # X6
    "X6: R-ALL test, label fail, at B = 2.5, 5 and 10, re-run over 50 draws (asserted equal to E10's stored "
    "per-organisation medians). Per focal organisation (primary): break-even = $29 x coverage x N / escapes = $29 x "
    "coverage x 1,000 / escapes per 1,000, using the organisation's median over draws of coverage and of escapes per "
    "1,000. Secondary: the median over draws of the per-draw break-even. Escapes 0 with coverage > 0 gives an infinite "
    "break-even (the lane pays at any cost per escape); coverage 0 (no lane) is undefined and excluded from the median, "
    "with its count reported. Recall-corrected units: escapes x precision / recall, so break-even x recall / precision "
    "(point, with the ratio's bootstrap ends as sensitivity). Share under $1,000 is reported over organisations with a "
    "lane and over all 32. The pooled break-even (29 x pooled coverage x 1,000 / pooled escapes) is reported as "
    "context.",
    "X6 reading: median break-even (B = 2.5, label units) < $870 means the strict lane loses money for the median "
    "buyer; > $1,500 means it survives as an option; in between, neither pre-declared reading applies. The same rule "
    "is printed for every B and unit.",
    # X9
    "X9 (a): aireview_lanes.build_signals(aireview_lanes.load_prs()) (E9's listed reviewer accounts, reviewer = author "
    "rows dropped except the Devin same-account rule). One listed account = one product. A product is 'on' a PR if it "
    "has a review row on it; primary window = E9's 'preclose' (any time from opening to close), sensitivity = E9's "
    "24-hour window. Test-quarter PRs (opened 2026-01-01..2026-03-31). Counted over the 32 focal organisations and over "
    "all organisations.",
    "X9 (b): E11 S2 kind on pre-feedback files: docs only, tests only, and tooling = E11's config-or-dependency-only "
    "group (json/yaml/toml/ini/cfg/lock, requirements, package.json, go.mod/sum, Cargo.toml, Dockerfile, .github/). "
    "Primary count: (organisation, kind) groups with >= 800 test-quarter PRs. Secondary: the number of organisations "
    "with >= 800 test-quarter PRs and their largest such group. Failure rates of listed groups are descriptive only.",
]


# ============================================================================================================ data
def load():
    S, labs = ac.prepare()
    X = pd.read_parquet(f"{CACHE}/e4_features.parquet", columns=["id", "repo_url", "created_t", "closed_t"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    cr, cl = S["created"], S["closed"]
    assert np.array_equal(X.created_t.values.astype(np.int64), cr) and np.array_equal(X.closed_t.values.astype(np.int64), cl)
    owner = X.repo_url.str.split("/").str[-2].values
    og, onames = pd.factorize(owner)
    og = og.astype(np.int64); no = len(onames)
    rank = pd.Series(S["dep"]).groupby(S["dep"]).cumcount().values
    D = {"created": cr, "closed": cl, "og": og, "no": no, "elig_prob": rank >= rl.PROB_FIRST}
    sig = pd.read_parquet(SIGF)
    assert np.array_equal(sig.id.values, X.id.values), "signal cache not in stream order"
    P = {}
    for pn, pp in rl.PERIODS.items():
        st, en = pp["start"], pp["end"]
        a, b_ = int(np.searchsorted(cr, st)), int(np.searchsorted(cr, en))
        N = np.bincount(og[a:b_], minlength=no)
        active = np.flatnonzero(N > 0)
        focal = active[N[active] >= pp["focal_min"]]
        focal = focal[np.lexsort((onames[focal], -N[focal]))]
        P[pn] = {"start": st, "end": en, "ev": (a, b_), "N": N, "focal": focal}
    return S, labs, X, D, og, onames, sig, P


# ============================================================================================================== X1
def x1(P, D, labs, sig, onames, n):
    og = D["og"]
    has_row = sig.pre_row.values
    size = np.where(has_row, sig.pre_lines.values, np.inf)
    s3 = sig.s3.values.astype(np.int64)
    s3_rank = np.array([0, 2, 1])[s3]           # 0 AI-silent -> 0, 2 not AI-reviewed -> 1, 1 AI-flagged -> 2
    kind = sig.kind.values.astype(np.int64)     # 0 docs, 1 tests, 2 config/deps, 3 other, 4 no commit row
    UNITS = ("per_feedback_pr", "per_lane_pr")
    out = {}
    raw = {}                                    # raw[pn][lb][unit][lane][L] -> arrays (orgs x draws)
    for pn, p in P.items():
        a, b_ = p["ev"]
        foc = p["focal"]
        no_f = len(foc)
        idxs = [np.flatnonzero(og[a:b_] == o) + a for o in foc]
        ns = len(SEEDS)
        R = {lb: {u_: {ln: {L: {"f": np.zeros((no_f, ns)), "share": np.zeros((no_f, ns)), "n_lane": np.zeros((no_f, ns)),
                                     "n_fb": np.zeros((no_f, ns)), "x": np.zeros((no_f, ns)),
                                     "pistar": {B: np.full((no_f, ns), np.inf) for B in B_CERT}}
                           for L in LSIZES} for ln in LANES} for u_ in UNITS} for lb in LABELS}
        for j, s in enumerate(SEEDS):
            v = np.random.default_rng(rl.LANE_OFFSET + s).random(n)
            u = np.random.default_rng(s).random(n)
            for i, idx in enumerate(idxs):
                Ni = len(idx)
                vi = v[idx]
                orders = {"a": np.lexsort((vi, size[idx], s3_rank[idx])), "b": np.lexsort((vi, size[idx])),
                          "c": np.lexsort((vi, size[idx], kind[idx])), "d": np.argsort(vi, kind="stable")}
                for ln, order in orders.items():
                    for L in LSIZES:
                        k = int(round(L * Ni))
                        lane = idx[order[:k]]
                        share = k / Ni
                        ul = u[lane]
                        srt = np.argsort(ul, kind="stable")
                        ul_s = ul[srt]
                        m = np.searchsorted(ul_s, PI_GRID, side="left")      # holdout = u < pi
                        for lb in LABELS:
                            F = labs[lb]["fail"][lane]; FB = labs[lb]["fb"][lane]
                            x = int(F.sum()); nfb = int(FB.sum())
                            cF = np.concatenate([[0], np.cumsum(F[srt])])[m]
                            cFB = np.concatenate([[0], np.cumsum(FB[srt])])[m]
                            for u_, nn, nh in (("per_feedback_pr", nfb, cFB), ("per_lane_pr", k, m)):
                                r = R[lb][u_][ln][L]
                                r["f"][i, j] = x / nn if nn else 0.0
                                r["share"][i, j] = share; r["n_lane"][i, j] = k; r["n_fb"][i, j] = nfb; r["x"][i, j] = x
                                U = cp_vec(cF, nh, CP_D)
                                lhs = share * (1 - PI_GRID) * U * 1000.0
                                for B in B_CERT:
                                    ok = np.flatnonzero(lhs <= B)
                                    if len(ok):
                                        r["pistar"][B][i, j] = PI_GRID[ok[0]]
            if j == 0 or (j + 1) % 10 == 0:
                log(f"X1 {pn}: draw {j + 1}/{ns}")
        raw[pn] = R
        # ---- summaries ----
        res_p = {"n_focal": int(no_f), "focal": [str(onames[o]) for o in foc]}
        for lb in LABELS:
            res_p[lb] = {}
            for u_ in UNITS:
                res_p[lb][u_] = {}
                for ln in LANES:
                    res_p[lb][u_][ln] = {}
                    for L in LSIZES:
                        r = R[lb][u_][ln][L]
                        f_med = np.median(r["f"], axis=1)
                        esc = {pi: share_f for pi, share_f in ((pi, np.median(r["share"] * (1 - pi) * r["f"] * 1000.0, axis=1)) for pi in PI_REPORT)}
                        ps_med = {B: np.array([med_inf(r["pistar"][B][i]) for i in range(no_f)]) for B in B_CERT}
                        cnt = {}
                        for B in B_CERT:
                            cnt[str(B)] = {}
                            for thr in (0.05, 0.10, 0.20, 0.50):
                                per_draw = (r["pistar"][B] <= thr + 1e-12).sum(axis=0)
                                cnt[str(B)][f"pi<={thr:.2f}"] = {"median_over_draws": float(np.median(per_draw)), "seed1": int(per_draw[0]),
                                                                  "p05": pct(per_draw, 5), "p95": pct(per_draw, 95),
                                                                  "orgs_with_median_pistar_le": int((ps_med[B] <= thr + 1e-12).sum())}
                        per_org = {}
                        for i, o in enumerate(foc):
                            per_org[str(onames[o])] = {
                                "n_prs": int(len(idxs[i])), "n_lane": int(np.median(r["n_lane"][i])), "lane_prs_with_feedback_median": float(np.median(r["n_fb"][i])),
                                "lane_failures_median": float(np.median(r["x"][i])), "f_L_median": float(f_med[i]),
                                "escapes_per_1000": {f"pi={pi:.2f}": float(esc[pi][i]) for pi in PI_REPORT},
                                "pistar_median": {str(B): show(ps_med[B][i], "never") for B in B_CERT},
                                "pistar_seed1": {str(B): show(r["pistar"][B][i, 0], "never") for B in B_CERT}}
                        res_p[lb][u_][ln][f"L={int(L * 100)}%"] = {
                            "median_over_orgs": {"f_L": float(np.median(f_med)),
                                                 **{f"escapes_per_1000_pi={pi:.2f}": float(np.median(esc[pi])) for pi in PI_REPORT},
                                                 **{f"pistar_B={B}": show(med_inf(ps_med[B]), "never") for B in B_CERT}},
                            "orgs_with_escapes_over_5_at_pi=0.10": int((esc[0.10] > 5).sum()),
                            "orgs_pistar_never_by_B": {str(B): int(np.isinf(ps_med[B]).sum()) for B in B_CERT},
                            "orgs_certifying": cnt, "per_org": per_org}
        out[pn] = res_p
    # ---- best of (a)-(c), per draw ----
    best = {}
    for pn in P:
        best[pn] = {}
        for lb in LABELS:
            best[pn][lb] = {}
            for u_ in UNITS:
                best[pn][lb][u_] = {}
                for L in LSIZES:
                    d_ = {}
                    for B in B_CERT:
                        ps = np.minimum.reduce([raw[pn][lb][u_][ln][L]["pistar"][B] for ln in ("a", "b", "c")])
                        per_draw = (ps <= 0.10 + 1e-12).sum(axis=0)
                        d_[str(B)] = {"median_over_draws": float(np.median(per_draw)), "seed1": int(per_draw[0])}
                    best[pn][lb][u_][f"L={int(L * 100)}%"] = d_
    # ---- readings (test, fail, primary unit, L = 20%, B = 5, pi <= 10%) ----
    rd = {}
    for ln in LANES:
        blk = out["test"]["fail"]["per_feedback_pr"][ln]["L=20%"]
        c = blk["orgs_certifying"]["5.0"]["pi<=0.10"]["median_over_draws"]
        txt = ("fewer than 8 of 32: drop 'certified' for approver lanes and sell estimates with intervals" if c < 8 else
               "16 or more: keep certification as a tier" if c >= 16 else
               "between 8 and 15: neither pre-declared reading applies")
        esc_rd = {}
        for L in LSIZES:
            e = out["test"]["fail"]["per_feedback_pr"][ln][f"L={int(L * 100)}%"]["median_over_orgs"]["escapes_per_1000_pi=0.10"]
            esc_rd[f"L={int(L * 100)}%"] = {"median_escapes_per_1000_pi=0.10": e,
                                            "exceeds_5": bool(e > 5),
                                            "reading": ("median above 5 per 1,000: strict budgets mean rolling approver lanes back" if e > 5 else
                                                        "median at or below 5 per 1,000")}
        rd[ln] = {"orgs_certifying_L20_B5_pi_le_10pct_median_over_draws": c,
                  "seed1": blk["orgs_certifying"]["5.0"]["pi<=0.10"]["seed1"], "reading_certification": txt, "escape_reading": esc_rd}
    bb = best["test"]["fail"]["per_feedback_pr"]["L=20%"]["5.0"]
    rd["best_of_a_to_c_secondary"] = {"orgs_certifying_median_over_draws": bb["median_over_draws"], "seed1": bb["seed1"],
                                      "note": "an organisation counts if any of (a), (b), (c) certifies in that draw; a selection over three lanes"}
    return {"lanes": LANES, "L_sizes": list(LSIZES), "pi_reported": list(PI_REPORT), "B_certify": list(B_CERT),
            "pi_grid": "0.005 to 0.50 in steps of 0.005", "by_period": out, "best_of_a_to_c_pi_le_10pct": best,
            "mechanical_readings_test_fail_primary_unit": rd}


# ============================================================================================================== X2
def x2_labels(X):
    key = pd.DataFrame([json.loads(l) for l in open(ANNOT_KEY)])
    labs_ = []
    for f in sorted(glob.glob(ANNOT_GLOB)):
        labs_ += json.load(open(f))
    lab = pd.DataFrame(labs_).drop_duplicates("mid")
    d = key.merge(lab, on="mid", how="inner")
    d["truth"] = d.feedback_reports_defect.fillna(False).astype(bool)
    E = pd.read_parquet(f"{CACHE}/e4_features.parquet", columns=["id", "fail", "has_human_feedback"])
    C = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id", "fail_other", "fb_other"])
    d = d.merge(E, on="id", how="left", validate="one_to_one").merge(C, on="id", how="left", validate="one_to_one")
    assert d.fail.notna().all() and d.fail_other.notna().all()
    d["fail"] = d.fail.astype(bool); d["fail_other"] = d.fail_other.astype(bool)
    N = va.population_strata()
    nst = d.stratum.value_counts()
    d["w"] = d.stratum.map(N / nst)
    info = {"n_annotated": int(len(d)), "key_file_md5": md5(ANNOT_KEY), "annotation_files": len(glob.glob(ANNOT_GLOB)),
            "population_strata": {k: int(v) for k, v in N.items()}, "annotated_strata": {k: int(v) for k, v in nst.items()},
            "fail_equals_stored_human_fail_report_on_sample": bool((d.fail == d.human_fail_report.astype(bool)).all()),
            "all_sample_prs_have_human_feedback": bool(d.has_human_feedback.astype(bool).all()),
            "fail_other_subset_of_fail_on_sample": bool((~d.fail_other | d.fail).all())}
    return d, info


def pr_point(p, t, w):
    prec = va.wmean(t[p], w[p]) if p.any() else np.nan
    rec = va.wmean(p[t], w[t]) if t.any() else np.nan
    return prec, rec


def x2_prec_rec(d):
    rng = np.random.default_rng(BOOT_SEED)
    t = d.truth.values; w = d.w.values
    groups = [np.flatnonzero(d.stratum.values == s) for s in sorted(d.stratum.unique())]
    idx_strat = [np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups]) for _ in range(N_BOOT)]
    rng2 = np.random.default_rng(BOOT_SEED)
    idx_plain = [rng2.integers(0, len(d), len(d)) for _ in range(N_BOOT)]
    out, ratio = {}, {}
    for lb in LABELS:
        p = d[lb].values
        prec, rec = pr_point(p, t, w)
        bs = {}
        for nm, IX in (("stratified", idx_strat), ("plain_pr_level", idx_plain)):
            vals = np.array([pr_point(p[ix], t[ix], w[ix]) for ix in IX], float)
            r = vals[:, 0] / vals[:, 1]
            bs[nm] = {"precision_ci95": [pct(vals[:, 0], 2.5), pct(vals[:, 0], 97.5)],
                      "recall_ci95": [pct(vals[:, 1], 2.5), pct(vals[:, 1], 97.5)],
                      "precision_over_recall_ci95": [pct(r, 2.5), pct(r, 97.5)],
                      "recall_over_precision_ci95": [pct(1 / r, 2.5), pct(1 / r, 97.5)]}
            if nm == "stratified":
                ratio[lb] = {"point": prec / rec, "lo": pct(r, 2.5), "hi": pct(r, 97.5)}
        out[lb] = {"precision": prec, "recall": rec, "precision_over_recall": prec / rec, "recall_over_precision": rec / prec,
                   "n_pred_pos": int(p.sum()), "n_truth_pos": int(t.sum()), "n_both": int((p & t).sum()),
                   "prevalence_label_weighted": va.wmean(p, w), "prevalence_truth_weighted": va.wmean(t, w),
                   "bootstrap": bs}
    return out, ratio


# ===================================================================================================== R-ALL runs
def rall_runs(D, labs, P, n, lb, B):
    """R-ALL over seeds 1-50 for both periods with E10's r_sim; returns per-period lists of per-draw counts."""
    out = {pn: [] for pn in P}
    for s in SEEDS:
        u = np.random.default_rng(s).random(n)
        v = np.random.default_rng(rl.LANE_OFFSET + s).random(n)
        for pn, p in P.items():
            lane, _ = rl.r_sim(D, labs[lb], p["start"], p["end"], B, PI0, "R-ALL", v)
            out[pn].append(rl.counts(D, labs[lb], p["start"], p["end"], lane, (u < PI0) & lane, p["ev"]))
    return out


def per_org_meds(cl, N, foc):
    cov = np.array([[c["lane"][o] / N[o] for c in cl] for o in foc])
    epk = np.array([[1000.0 * c["esc"][o] / N[o] for c in cl] for o in foc])
    return cov, epk


def agg_draws(cl, N, foc, B):
    per = [rl.aggregate(c, N, B, foc) for c in cl]
    return {k: {"seed1": per[0][k], "median": float(np.median([q[k] for q in per])), "p05": pct([q[k] for q in per], 5),
                "p95": pct([q[k] for q in per], 95)}
            for k in ("pooled_coverage", "median_coverage", "pooled_escapes_per_1000", "n_significantly_over_B", "share_compliant")}, per


def check_e10(E10, pn, vkey, cl, P, onames):
    """Assert the re-run equals E10's stored per-organisation medians and focal pooled aggregates."""
    p = P[pn]; N = p["N"]; foc = p["focal"]
    cov, epk = per_org_meds(cl, N, foc)
    mism, nchk = 0, 0
    okey = "R-ALL" if vkey == "primary" else f"R-ALL {vkey}"
    for i, o in enumerate(foc):
        od = E10["organisations"][pn][str(onames[o])]["over_draws"][okey]
        for k, val in (("coverage_median", np.median(cov[i])), ("escapes_per_1000_median", np.median(epk[i]))):
            nchk += 1; mism += int(round(float(val), 6) != od[k])
    ag = E10["aggregates"]["by_period"][pn][vkey]["R-ALL"]["focal"]
    B = rl.VARIANTS[vkey][1]
    mine, _ = agg_draws(cl, N, foc, B)
    for k in ("pooled_coverage", "pooled_escapes_per_1000", "median_coverage"):
        nchk += 1; mism += int(round(mine[k]["median"], 6) != ag[k]["median"])
        nchk += 1; mism += int(round(mine[k]["seed1"], 6) != ag[k]["primary"])
    return nchk, mism


# ============================================================================================================== X6
def breakeven(cov, epk):
    """$29 x coverage x 1000 / escapes per 1000; inf if escapes 0 and coverage > 0; nan if no lane."""
    cov = np.asarray(cov, float); epk = np.asarray(epk, float)
    be = np.full(cov.shape, np.nan)
    has = cov > 0
    pos = has & (epk > 0)
    be[pos] = VALUE_PER_SKIP * cov[pos] * 1000.0 / epk[pos]
    be[has & (epk == 0)] = np.inf
    return be


def be_summary(be, n_all):
    lane = ~np.isnan(be)
    b = be[lane]
    med = med_inf(b) if len(b) else float("nan")
    return {"n_orgs": int(n_all), "n_with_lane": int(lane.sum()), "n_no_lane": int((~lane).sum()), "n_infinite_no_escapes": int(np.isinf(b).sum()),
            "median_over_orgs_with_lane": show(med, "infinite (no escapes)"),
            "n_under_1000": int((b < 1000).sum()), "share_under_1000_of_orgs_with_lane": float((b < 1000).mean()) if len(b) else None,
            "share_under_1000_of_all_focal": float((b < 1000).sum() / n_all),
            "reading": (None if np.isnan(med) else
                        "median under $870: the strict lane loses money for the median buyer" if med < 870 else
                        "median over $1,500: the lane survives as an option" if med > 1500 else
                        "median between $870 and $1,500: neither pre-declared reading applies")}


# ============================================================================================================== X9
def x9(X, og, onames, P, sig, labs):
    p = P["test"]
    st, en = p["start"], p["end"]
    a, b_ = p["ev"]
    foc = set(int(o) for o in p["focal"])
    E9 = ar.load_prs()
    rv, pairs, counts = ar.build_signals(E9)
    pos = pd.Series(np.arange(len(X)), index=X.id.values)
    res_a = {"e9_signal_counts": counts}
    for w in ("preclose", "24h"):
        Q = pairs[w][["pr_id", "user"]].copy()
        Q["i"] = pos.reindex(Q.pr_id.values).values
        Q = Q[Q.i.notna()].copy(); Q["i"] = Q.i.astype(np.int64)
        Q = Q[(Q.i >= a) & (Q.i < b_)]
        Q["og"] = og[Q.i.values]
        c = Q.groupby(["og", "user"]).pr_id.nunique().rename("n").reset_index()
        big = c[c.n >= X9_MIN_PR_PER_PRODUCT]
        nprod = big.groupby("og").size()
        multi = nprod[nprod >= 2]
        rows = {}
        for o, k in multi.items():
            sub = big[big.og == o].sort_values("n", ascending=False)
            rows[str(onames[o])] = {"focal": bool(int(o) in foc), "n_test_prs": int(p["N"][o]),
                                    "products": {r.user: int(r.n) for r in sub.itertuples()}}
        anyrev = c.groupby("og").size()
        res_a[w] = {"orgs_with_2plus_products_each_ge_50_prs": {"focal_32": int(sum(int(o) in foc for o in multi.index)),
                                                                 "all_orgs": int(len(multi))},
                    "focal_orgs_with_1_product_ge_50": int(sum(int(o) in foc for o in nprod[nprod == 1].index)),
                    "focal_orgs_with_any_listed_review_in_quarter": int(sum(int(o) in foc for o in anyrev.index)),
                    "orgs": rows}
    nf = res_a["preclose"]["orgs_with_2plus_products_each_ge_50_prs"]["focal_32"]
    res_a["reading"] = ("under 5 of the 32 focal organisations: drop 'cross-vendor' from the wedge until pilots show it" if nf < 5 else
                        "5 or more of the 32 focal organisations: the pre-declared drop does not fire")
    # (b)
    kind = sig.kind.values[a:b_].astype(np.int64)
    ogp = og[a:b_]
    F = labs["fail"]["fail"][a:b_]; FB = labs["fail"]["fb"][a:b_]
    Fo = labs["fail_other"]["fail"][a:b_]
    groups = []
    for kc, kn in X9_KINDS.items():
        m = kind == kc
        cnt = np.bincount(ogp[m], minlength=len(onames))
        for o in np.flatnonzero(cnt > 0):
            mo = m & (ogp == o)
            groups.append({"owner": str(onames[o]), "kind": kn, "n_prs": int(cnt[o]), "org_test_prs": int(p["N"][o]), "focal": bool(int(o) in foc),
                           "fail_per_pr": float(F[mo].mean()), "fail_per_feedback_pr": float(F[mo].sum() / FB[mo].sum()) if FB[mo].sum() else None,
                           "fail_other_per_pr": float(Fo[mo].mean())})
    G = sorted(groups, key=lambda g: -g["n_prs"])
    big = [g for g in G if g["n_prs"] >= X9_MIN_GROUP]
    orgs800 = [int(o) for o in np.flatnonzero(p["N"] >= X9_MIN_GROUP)]
    sec = {}
    for o in sorted(orgs800, key=lambda o: -p["N"][o]):
        gs = [g for g in G if g["owner"] == str(onames[o])]
        sec[str(onames[o])] = {"n_test_prs": int(p["N"][o]), "kind_groups": {g["kind"]: g["n_prs"] for g in gs}}
    res_b = {"groups_ge_800": {"count": len(big), "groups": big},
             "largest_10_groups": G[:10],
             "secondary_orgs_with_ge_800_test_prs": {"count": len(orgs800), "orgs": sec},
             "reading": ("under 5: there is no certifiable low-risk lane a buyer could sign today" if len(big) < 5 else
                         "5 or more: the pre-declared reading does not fire")}
    return {"a": res_a, "b": res_b}


# ============================================================================================================ main
def main():
    plog = {"before_this_run": PRIOR_RUNS, "started_at": now_utc()}
    res = {"study": "E14 (X1, X2, X6, X9)", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "redteam_checks.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("redteam_checks.py", "randomized_lanes.py", "autonomy_controller.py",
                                                                    "aireview_lanes.py", "validate_annotations.py", "signal_lanes.py")},
           "data_md5": {p_: md5(p_) for p_ in (f"{CACHE}/e4_features.parquet", f"{CACHE}/clean_labels.parquet", SIGF)},
           "status": "exploratory: every period and the annotation sample were used in earlier studies",
           "implementation_choices": IMPLEMENTATION_CHOICES}
    S, labs, X, D, og, onames, sig, P = load()
    n = S["n"]
    E10 = json.load(open(os.path.join(ac.OUT, "randomized_lanes.json")))
    assert [str(onames[o]) for o in P["test"]["focal"]] == E10["sets"]["test"]["focal"]["owners"]
    assert [str(onames[o]) for o in P["dev"]["focal"]] == E10["sets"]["dev"]["focal"]["owners"]
    for lb in LABELS:
        assert not (labs[lb]["fail"] & ~labs[lb]["fb"]).any(), f"{lb}: a failure without feedback"
    plog["data_loaded_at"] = now_utc()
    log("data", n, "PRs; focal test", len(P["test"]["focal"]), "dev", len(P["dev"]["focal"]))

    # ---------------- X2 (first: B_label feeds the R-ALL runs) ----------------
    plog["X2_started_at"] = now_utc()
    d, info = x2_labels(X)
    pr, ratio = x2_prec_rec(d)
    st = json.load(open(os.path.join(ac.OUT, "annotation_validation.json")))["regex_vs_llm"]["human_failure_report"]
    chk = {"stored_precision": st["precision"], "stored_recall": st["recall"],
           "recomputed_precision_fail": round(pr["fail"]["precision"], 4), "recomputed_recall_fail": round(pr["fail"]["recall"], 4)}
    chk["match"] = bool(chk["stored_precision"] == chk["recomputed_precision_fail"] and chk["stored_recall"] == chk["recomputed_recall_fail"])
    assert chk["match"], chk
    log("X2 precision/recall", {lb: (round(pr[lb]["precision"], 4), round(pr[lb]["recall"], 4)) for lb in LABELS})
    Blab = {lb: {"point": 2.5 / ratio[lb]["point"], "lo": 2.5 / ratio[lb]["hi"], "hi": 2.5 / ratio[lb]["lo"]} for lb in LABELS}

    # ---------------- R-ALL runs: E10 reproduction (B 2.5/5/10 fail, 2.5 fail_other) and B_label ----------------
    plog["rall_runs_started_at"] = now_utc()
    RUNS = {}
    for vkey, (lb, B) in (("primary", ("fail", 2.5)), ("B5.0", ("fail", 5.0)), ("B10.0", ("fail", 10.0)), ("fail_other", ("fail_other", 2.5))):
        RUNS[vkey] = rall_runs(D, labs, P, n, lb, B)
        log("R-ALL", vkey, "done")
    repro = {}
    for vkey in RUNS:
        for pn in P:
            nchk, mism = check_e10(E10, pn, vkey, RUNS[vkey][pn], P, onames)
            repro[f"{pn} {vkey}"] = {"checks": nchk, "mismatches": mism}
            assert mism == 0, f"E10 R-ALL not reproduced: {pn} {vkey}"
    res["reproduction_E10_R_ALL"] = repro
    BL = {}
    for lb in LABELS:
        BL[lb] = {}
        for which in ("point", "lo", "hi"):
            BL[lb][which] = rall_runs(D, labs, P, n, lb, Blab[lb][which])
        log("R-ALL at B_label", lb, "done")
    plog["rall_runs_finished_at"] = now_utc()

    # ---------------- X2 report ----------------
    vk = {"fail": "primary", "fail_other": "fail_other"}
    x2c = {}
    for lb in LABELS:
        rp = ratio[lb]
        x2c[lb] = {}
        for pn, p in P.items():
            foc = p["focal"]; N = p["N"]
            ag, _ = agg_draws(RUNS[vk[lb]][pn], N, foc, 2.5)
            esc = ag["pooled_escapes_per_1000"]
            cov, epk = per_org_meds(RUNS[vk[lb]][pn], N, foc)
            em = np.median(epk, axis=1)
            corr = em * rp["point"]
            x2c[lb][pn] = {
                "pooled_label_escapes_per_1000": {"median_over_draws": esc["median"], "seed1": esc["seed1"]},
                "pooled_corrected_escapes_per_1000": {"median_over_draws": esc["median"] * rp["point"], "seed1": esc["seed1"] * rp["point"],
                                                      "ci95_from_ratio": [esc["median"] * rp["lo"], esc["median"] * rp["hi"]]},
                "per_org": {str(onames[o]): {"label_escapes_per_1000_median": float(em[i]), "corrected": float(corr[i]),
                                             "corrected_ci95_from_ratio": [float(em[i] * rp["lo"]), float(em[i] * rp["hi"])]}
                            for i, o in enumerate(foc)},
                "n_orgs_over_2.5_label_units": int((em > 2.5).sum()), "n_orgs_over_2.5_corrected": int((corr > 2.5).sum()),
                "n_orgs_over_2.5_corrected_at_ratio_lo": int((em * rp["lo"] > 2.5).sum()),
                "n_orgs_over_2.5_corrected_at_ratio_hi": int((em * rp["hi"] > 2.5).sum()), "n_focal": int(len(foc))}
    blr = {}
    for lb in LABELS:
        blr[lb] = {"B_label": Blab[lb]}
        for which in ("point", "lo", "hi"):
            blr[lb][which] = {}
            for pn, p in P.items():
                ag, _ = agg_draws(BL[lb][which][pn], p["N"], p["focal"], Blab[lb][which])
                ag["pooled_corrected_escapes_per_1000"] = {k: (None if ag["pooled_escapes_per_1000"][k] is None else ag["pooled_escapes_per_1000"][k] * ratio[lb]["point"])
                                                           for k in ("seed1", "median", "p05", "p95")}
                blr[lb][which][pn] = ag
    e = x2c["fail"]["test"]["pooled_corrected_escapes_per_1000"]["median_over_draws"]
    lab_e = x2c["fail"]["test"]["pooled_label_escapes_per_1000"]["median_over_draws"]
    res["X2"] = {"sample": info, "check_fail_equals_stored_human_failure_report": chk,
                 "precision_recall": pr, "corrected_E10_escapes": x2c, "R_ALL_at_B_label": blr,
                 "mechanical_reading": {
                     "corrected_pooled_focal_escapes_test_fail": e, "ci95_from_ratio": x2c["fail"]["test"]["pooled_corrected_escapes_per_1000"]["ci95_from_ratio"],
                     "label_pooled_focal_escapes_test_fail": lab_e,
                     "reading": (f"corrected pooled escapes above 2.5: delete 'within budget'; restate as 'within budget in label units; about {e:.1f} per 1,000 in annotation units'"
                                 if e > 2.5 else "2.5 or below: 'within budget' is kept, with its interval"),
                     "recall_matched_coverage_test_fail": blr["fail"]["point"]["test"]["pooled_coverage"]["median"],
                     "recall_matched_median_coverage_test_fail": blr["fail"]["point"]["test"]["median_coverage"]["median"]}}
    plog["X2_finished_at"] = now_utc()
    log("X2 reading:", res["X2"]["mechanical_reading"]["reading"])

    # ---------------- X6 ----------------
    plog["X6_started_at"] = now_utc()
    x6 = {}
    p = P["test"]; foc = p["focal"]; N = p["N"]
    rp = ratio["fail"]
    for B, vkey in zip(X6_B, ("primary", "B5.0", "B10.0")):
        cl = RUNS[vkey]["test"]
        cov, epk = per_org_meds(cl, N, foc)
        cm, emd = np.median(cov, axis=1), np.median(epk, axis=1)
        be = breakeven(cm, emd)
        be_draw = np.array([med_inf(breakeven(cov[i], epk[i])) for i in range(len(foc))])
        ag, _ = agg_draws(cl, N, foc, B)
        pooled = VALUE_PER_SKIP * ag["pooled_coverage"]["median"] * 1000.0 / ag["pooled_escapes_per_1000"]["median"]
        blk = {"label_units": be_summary(be, len(foc)),
               "label_units_secondary_median_over_draws_of_per_draw_break_even": be_summary(be_draw, len(foc)),
               "recall_corrected_units": be_summary(be / rp["point"], len(foc)),
               "recall_corrected_at_ratio_lo": be_summary(be / rp["lo"], len(foc)),
               "recall_corrected_at_ratio_hi": be_summary(be / rp["hi"], len(foc)),
               "pooled_break_even_label_units": pooled, "pooled_break_even_corrected": pooled / rp["point"],
               "per_org": {str(onames[o]): {"n_prs": int(N[o]), "coverage_median": float(cm[i]), "escapes_per_1000_median": float(emd[i]),
                                            "break_even_label": show(be[i], "infinite (no escapes)"),
                                            "break_even_corrected": show(be[i] / rp["point"], "infinite (no escapes)")}
                           for i, o in enumerate(foc)}}
        x6[f"B={B}"] = blk
    res["X6"] = {"value_per_skipped_review_x_coverage": VALUE_PER_SKIP, "period": "test", "label": "fail", "by_B": x6,
                 "mechanical_reading_B2.5_label_units": x6["B=2.5"]["label_units"]["reading"],
                 "mechanical_reading_B2.5_corrected": x6["B=2.5"]["recall_corrected_units"]["reading"]}
    plog["X6_finished_at"] = now_utc()
    log("X6 B2.5 median:", x6["B=2.5"]["label_units"]["median_over_orgs_with_lane"], "corrected", x6["B=2.5"]["recall_corrected_units"]["median_over_orgs_with_lane"])

    # ---------------- X1 ----------------
    plog["X1_started_at"] = now_utc()
    res["X1"] = x1(P, D, labs, sig, onames, n)
    plog["X1_finished_at"] = now_utc()
    log("X1 readings:", {k: v.get("orgs_certifying_L20_B5_pi_le_10pct_median_over_draws") for k, v in res["X1"]["mechanical_readings_test_fail_primary_unit"].items()})

    # ---------------- X9 ----------------
    plog["X9_started_at"] = now_utc()
    res["X9"] = x9(X, og, onames, P, sig, labs)
    plog["X9_finished_at"] = now_utc()
    log("X9 (a) focal:", res["X9"]["a"]["preclose"]["orgs_with_2plus_products_each_ge_50_prs"], "(b) groups >= 800:", res["X9"]["b"]["groups_ge_800"]["count"])

    res["changes_after_test"] = CHANGES_AFTER_TEST
    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1)}
    with open(OUTF, "w") as fh:
        fh.write(ac.dumps(ac.js(res)) + "\n")
    log("wrote", OUTF)


if __name__ == "__main__":
    main()
