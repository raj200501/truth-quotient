"""E7b: what outcome records are worth inside a unit, without the online-record (Nickell-type) bias.

Contract: E7b_PREREG.md (its md5 is stored in the output). Background: audits/code_areas_verify.md.

An online record at the time a PR opens counts every PR of the same unit that closed before. In a within-unit pair of one
failure and one non-failure, the partner's own outcome is often inside the other's record, which pushes within-unit
rankings toward chance or below. This script
  1. reproduces the registered values with the E2-E5 code, imported unchanged: E2's within-repository AUC (0.506),
     E3's within-owner and within-repository riskiest-20% capture (1.2x, about chance), E5's within-repository
     fixed-effects lane difference (+0.92pp); it stops if any does not reproduce;
  2. checks that its own vectorized engine gives the registered values on all three labels;
  3. computes M1-M4 in three bias-free designs (split sample, seeds 11 / 12 / 13 and their mean; frozen records;
     leave-partner-out for AUC) on fail (any), fail_other and fail_third, with cluster-bootstrap CIs;
  4. calibrates every design against a permutation null (labels permuted inside units, 30 replicates);
  5. applies the pre-declared reading mechanically.

Metrics (as in E2/E3/E5; records and outcomes on the same label; smoothing A = 2 toward the label's global rate):
  M1  within-repository AUC (pairs pooled over all test repositories, as E2) of the deployment-record model (E2/E3's
      logistic model on dep_merge_rate, dep_fail_rate, dep_log_n, fit on PRs opened before 2025-10-01), and of the
      repository record over time (smoothed failure rate of all earlier PRs in the repository). Also the
      equal-repository-weight mean AUC.
  M2  share of failures in the riskiest 20% by the deployment-record model: (a) pooled across all organisations;
      (b) inside each owner (owners with >= 2 deployments and >= 5 failures in the evaluated sample, failure-weighted);
      (c) inside each repository (repositories with >= 5 failures). Ratio to 20%.
  M3  E5's lane: 20% of evaluated test PRs with the lowest deployment risk (smoothed failure rate - 0.5 x smoothed merge
      rate) among PRs whose deployment has >= 5 prior PRs with feedback; repository fixed-effects difference in the
      failure rate (feedback PRs) between lane PRs and the rest.
  M4  M2(a), the across-organisation headline (2.2x).
Population for M1/M2: evaluated test PRs with feedback whose deployment has >= 3 prior PRs with feedback (E2/E3).

Usage (from the repository root): nice -n 10 python3 research/studies/E_agent_prs_in_the_wild/within_unit_bias.py
Output: results/within_unit_bias.json. E7B_DRYRUN=1 permutes every failure label inside repositories first and writes
to the scratch path given by E7B_OUT (used only to debug the code without seeing a real E7b number).
"""
import datetime, hashlib, json, os, sys, time
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from track_record import prior_counts, A, within_group_auc  # noqa: E402  E2, unchanged
from robustness_claims_routing import (fit_score, capture_frac, group_stats, group_eval, cap_from_levels,  # noqa: E402  E3
                                       FRAC, MIN_FAIL, MIN_DEP)
from robustness_lanes import label_frame, make_base, Ctx, rank_lane, within_repo, KMIN, HEAD  # noqa: E402  E5 rerun

T0 = time.time()
CACHE = "data/cache/E"
RES = os.path.join(HERE, "results")
DRY = os.environ.get("E7B_DRYRUN") == "1"
OUTPATH = os.environ.get("E7B_OUT") if DRY else os.path.join(RES, "within_unit_bias.json")
CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())
LABELS = ("any", "other", "third")
LABEL_NAME = {"any": "fail (original)", "other": "fail_other", "third": "fail_third"}
SPLIT_SEEDS = (11, 12, 13)
NNULL = int(os.environ.get("E7B_NNULL", 30)) if DRY else 30
NBOOT = int(os.environ.get("E7B_NBOOT", 2000)) if DRY else 2000
SEED_W_REPO, SEED_W_OWNER, SEED_NULL = 7101, 7102, 7200
REC = ["dep_merge_rate", "dep_fail_rate", "dep_log_n"]
MIN_DEP_FB_M1 = 3                    # E2/E3 failure task: deployment has >= 3 prior PRs with feedback
TOL = {"auc": 0.01, "ratio": 0.05, "fe": 0.002}   # material deviation from the null target (see implementation_choices)
TARGET = {"auc": 0.5, "ratio": 1.0, "fe": 0.0}

PROTOCOL = [
    {"utc": "2026-12-10T01:20:00Z", "event": "Read E7b_PREREG.md, audits/code_areas_verify.md, track_record.py, robustness_claims_routing.py, "
                                             "robustness_lanes.py, local_reliability.py and their result JSONs (registered values only)."},
    {"utc": "2026-12-10T01:36:03Z", "event": "Started writing within_unit_bias.py; results/within_unit_bias.json did not exist; no E7b number computed. "
                                             "Null-calibration tolerances (TOL) fixed in the code at this point."},
    {"utc": "2026-12-10T01:40:05Z", "event": "Dry run finished (E7B_DRYRUN=1: every failure label permuted inside repositories before any "
                                             "computation; 2 null replicates, 50 bootstrap replicates; output in scratch). It showed that the "
                                             "imported E2/E3/E5 code and the vectorized engine agree on the permuted labels, that the "
                                             "leave-partner-out recount matches a brute-force recount, and that the frozen M3 pool (frozen "
                                             "dep_fb >= 5) is smaller than the lane (a property of feedback counts, not outcomes). No real-label "
                                             "E7b number was computed. Only change afterwards: a redundant branch in group_capture removed."},
]


def plog(event):
    PROTOCOL.append({"utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "event": event})
    print(f"[{time.time() - T0:6.0f}s] {event}", flush=True)


def r4(x):
    if x is None:
        return None
    x = float(x)
    return round(x, 4) if np.isfinite(x) else None


def ci(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return [r4(np.percentile(a, 2.5)), r4(np.percentile(a, 97.5))] if len(a) else None


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def div(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return np.divide(a, b, out=np.full(np.broadcast(a, b).shape, np.nan), where=b != 0)


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    return o


# ======================================================================================================================
# data
# ======================================================================================================================
def load():
    X = pd.read_parquet(f"{CACHE}/e4_features.parquet")
    ids = X.id.values.copy()
    lab = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id"] + [f"{p}_{v}" for v in LABELS for p in ("fb", "fail")])
    X = X.merge(lab, on="id", how="left", validate="one_to_one")
    assert (X.id.values == ids).all() and X.index.equals(pd.RangeIndex(len(X)))
    for v in LABELS:
        X[f"fb_{v}"] = X[f"fb_{v}"].astype(bool)
        raw = X[f"fail_{v}"].astype(bool)
        assert not (raw & ~X[f"fb_{v}"]).any(), "a failure without feedback"
        X[f"fail_{v}"] = raw & X[f"fb_{v}"]
    X["merged"] = X.merged.fillna(False).astype(bool)
    if DRY:   # debugging only: destroy every real association before any number is looked at
        rng = np.random.default_rng(999)
        rc = pd.factorize(X.repo_url)[0]
        for v in LABELS:
            idx = np.flatnonzero(X[f"fb_{v}"].values)
            s1 = idx[np.argsort(rc[idx], kind="stable")]
            s2 = idx[np.lexsort((rng.random(len(idx)), rc[idx]))]
            f = X[f"fail_{v}"].values.copy()
            f[s1] = X[f"fail_{v}"].values[s2]
            X[f"fail_{v}"] = f
    return X


# ======================================================================================================================
# 1. reproduction with the registered code
# ======================================================================================================================
def reproduce(X):
    rcr = json.load(open(os.path.join(RES, "robustness_claims_routing.json")))["E2_E3_routing"]["by_label"]["any"]
    trj = json.load(open(os.path.join(RES, "track_record.json")))["human-reported failure | feedback, deployment has >=3 prior PRs with feedback"]
    rl = json.load(open(os.path.join(RES, "robustness_lanes.json")))["labels"]["any"]["within_repository"]["deployment_lane_failure_feedback_prs"]["repo_fixed_effects"]
    out = {}
    # ---- E2 / E3, as robustness_claims_routing.part2 does for label 'any'
    base = X[["id", "agent", "repo_url", "owner", "created_t", "closed_t", "merged", "dep_n", "dep_merged", "dep_fb", "dep_fail",
              "fb_any", "fail_any"]].copy()
    g_merge = base.merged.mean()
    Xv = base.copy()
    Xv["has_human_feedback"], Xv["human_fail_report"] = Xv.fb_any, Xv.fail_any
    stored = Xv[["dep_n", "dep_merged", "dep_fb", "dep_fail"]].values.copy()
    dep = prior_counts(Xv, ["agent", "repo_url"], "dep")
    Xv[["dep_n", "dep_merged", "dep_fb", "dep_fail"]] = dep.values
    g_fail = (Xv.human_fail_report & Xv.has_human_feedback).sum() / Xv.has_human_feedback.sum()
    Xv["dep_fail_rate"] = (Xv.dep_fail + A * g_fail) / (Xv.dep_fb + A)
    Xv["dep_merge_rate"] = (Xv.dep_merged + A * g_merge) / (Xv.dep_n + A)
    Xv["dep_log_n"] = np.log1p(Xv.dep_n)
    D = Xv[Xv.has_human_feedback & (Xv.dep_fb >= 3)]
    tr, te = D[D.created_t < CUTOFF], D[D.created_t >= CUTOFF]
    y = te.human_fail_report.astype(int).values
    s, _ = fit_score(tr, te, REC, False)
    e2 = within_group_auc(y, s, te.repo_url.values)
    pooled = capture_frac(y, s)
    tot = int(y.sum())
    po = pd.DataFrame({"n": te.groupby("owner").size(), "fails": te.groupby("owner").human_fail_report.sum(),
                       "deps": (te.agent + "|" + te.repo_url).groupby(te.owner).nunique()})
    pr_ = pd.DataFrame({"n": te.groupby("repo_url").size(), "fails": te.groupby("repo_url").human_fail_report.sum()})
    st_o = {"record": group_stats(te, y, s, "owner")}
    st_r = {"record": group_stats(te, y, s, "repo_url")}
    WO = group_eval(st_o, po.index[(po.deps >= MIN_DEP) & (po.fails >= MIN_FAIL)], 200, ["record"], [], tot)
    WR = group_eval(st_r, pr_.index[pr_.fails >= MIN_FAIL], 300, ["record"], [], tot)
    regO = rcr["within_owner"]["primary_owners_ge2_deployments_ge5_failures"]["record"]
    regR = rcr["within_repo"]["primary_repos_ge5_failures"]["record"]
    rows = [
        ("E2 within-repository AUC, deployment record (track_record.json)", round(e2, 4), trj["track_record_only"]["auc_within_repo"]),
        ("E3 pooled riskiest-20% capture (robustness_claims_routing.json)", r4(pooled), rcr["pooled"]["record"]["top20_tie_aware"]),
        ("E3 within-owner riskiest-20% capture", WO["record"]["top20_capture"], regO["top20_capture"]),
        ("E3 within-owner capture CI", WO["record"]["top20_capture_ci95"], regO["top20_capture_ci95"]),
        ("E3 within-owner AUC", WO["record"]["auc"], regO["auc"]),
        ("E3 within-repository riskiest-20% capture", WR["record"]["top20_capture"], regR["top20_capture"]),
        ("E3 within-repository capture CI", WR["record"]["top20_capture_ci95"], regR["top20_capture_ci95"]),
        ("E3 within-repository AUC (primary repositories)", WR["record"]["auc"], regR["auc"]),
    ]
    del Xv, D, tr, te, base
    # ---- E5, as robustness_lanes.analyze_label does for label 'any'
    checks = {}
    D5, _, _ = label_frame(X, "any", checks)
    c = Ctx(D5, make_base(X[X.created_t >= CUTOFF]))
    md = rank_lane(c, "dep_risk", c.col("dep_fb") >= KMIN, int(round(HEAD * c.N)))
    fe = within_repo(c, md, c.fb, c.fail)["repo_fixed_effects"]
    rows += [("E5 within-repository fixed-effects lane difference (robustness_lanes.json)", fe["coef"], rl["coef"]),
             ("E5 FE repository-bootstrap CI", fe["ci95_repo_bootstrap"], rl["ci95_repo_bootstrap"]),
             ("E5 FE CR1 CI", fe["ci95_cr1"], rl["ci95_cr1"]),
             ("E5 lane size", int(md.sum()), 51181)]
    del D5, c
    out["checks"] = [{"quantity": q, "recomputed": a, "registered": b, "equal": a == b} for q, a, b in rows]
    out["e2_e3_deployment_records_rebuilt_vs_stored_max_abs_diff"] = float(np.abs(stored - dep.values).max())
    out["e5_prior_counts_rebuilt_vs_stored_max_abs_diff"] = checks
    out["all_reproduced"] = bool(all(r["equal"] for r in out["checks"]) and out["e2_e3_deployment_records_rebuilt_vs_stored_max_abs_diff"] == 0
                                 and all(v == 0 for v in checks.values()))
    out["registered_values"] = {"E2_within_repo_auc": e2, "E3_within_owner_capture": WO["record"]["top20_capture"],
                                "E3_within_owner_ratio": r4(WO["record"]["top20_capture"] / FRAC),
                                "E3_within_repo_capture": WR["record"]["top20_capture"], "E3_pooled_capture": r4(pooled),
                                "E3_pooled_ratio": r4(pooled / FRAC), "E5_fe_coef": fe["coef"]}
    return out


# ======================================================================================================================
# 2. vectorized engine
# ======================================================================================================================
class Sweep:
    """for every row, sums of contributions over included rows of the same group that CLOSED strictly before the row's
    query time (track_record.prior_counts generalized to an inclusion mask and a query time)"""

    def __init__(self, g, closed, inc, q):
        K = np.int64(1) << np.int64(32)
        rows = np.flatnonzero(inc)
        key = g[rows] * K + closed[rows]
        o = np.argsort(key, kind="stable")
        self.order = rows[o]
        ks = key[o]
        self.hi = np.searchsorted(ks, g * K + q, side="left")
        self.lo = np.searchsorted(ks, g * K, side="left")

    def __call__(self, c):
        cs = np.zeros(len(self.order) + 1)
        cs[1:] = np.cumsum(np.asarray(c, float)[self.order])
        return cs[self.hi] - cs[self.lo]


class Frame:
    def __init__(self, X):
        self.n = len(X)
        self.created = X.created_t.values.astype(np.int64)
        self.closed = X.closed_t.values.astype(np.int64)
        assert self.closed.max() < (1 << 32) and self.created.min() >= 0
        self.merged = X.merged.values.astype(bool)
        self.test = self.created >= CUTOFF
        self.dep = pd.factorize(X.agent + "|" + X.repo_url)[0].astype(np.int64)
        self.repo = pd.factorize(X.repo_url)[0].astype(np.int64)
        self.own = pd.factorize(X.owner)[0].astype(np.int64)
        t = self.test
        self.rt = np.full(self.n, -1, np.int64)
        self.rt[t] = pd.factorize(X.repo_url.values[t], sort=True)[0]
        self.ot = np.full(self.n, -1, np.int64)
        self.ot[t] = pd.factorize(X.owner.values[t], sort=True)[0]
        self.Gr, self.Go = int(self.rt.max()) + 1, int(self.ot.max()) + 1
        self.fb = {v: X[f"fb_{v}"].values.astype(bool) for v in LABELS}
        self.fail = {v: X[f"fail_{v}"].values.astype(bool) for v in LABELS}
        self.gm = X.merged.mean()
        self.gf = {v: self.fail[v].sum() / self.fb[v].sum() for v in LABELS}
        # evaluation sets and record definitions
        self.evalsets = {"test": self.test.copy()}
        q_online, q_frozen = self.created, np.minimum(self.created, CUTOFF)
        incs = {"online": (np.ones(self.n, bool), q_online), "frozen": (np.ones(self.n, bool), q_frozen)}
        tidx = np.flatnonzero(t)
        for sd in SPLIT_SEEDS:
            perm = np.random.default_rng(sd).permutation(len(tidx))
            Aset = np.zeros(self.n, bool)
            Aset[tidx[perm[: len(tidx) // 2]]] = True
            self.evalsets[f"B_{sd}"] = t & ~Aset
            incs[f"split_{sd}"] = (~t | Aset, q_online)
        self.sweeps = {k: (Sweep(self.dep, self.closed, inc, q), Sweep(self.repo, self.closed, inc, q)) for k, (inc, q) in incs.items()}
        self.base = {}
        for k, (sd_, sr_) in self.sweeps.items():
            self.base[k] = {"dep_n": sd_(np.ones(self.n)), "dep_mg": sd_(self.merged)}
            for v in LABELS:
                self.base[k][f"dep_fb_{v}"] = sd_(self.fb[v])
                self.base[k][f"rep_fb_{v}"] = sr_(self.fb[v])

    def records(self, key, v, fail):
        sd_, sr_ = self.sweeps[key]
        fl = fail & self.fb[v]
        b = self.base[key]
        return {"dep_n": b["dep_n"], "dep_mg": b["dep_mg"], "dep_fb": b[f"dep_fb_{v}"], "dep_fl": sd_(fl),
                "rep_fb": b[f"rep_fb_{v}"], "rep_fl": sr_(fl)}


def rates(F, v, n, mg, fb, fl):
    fr = (fl + A * F.gf[v]) / (fb + A)
    mr = (mg + A * F.gm) / (n + A)
    return fr, mr, np.log1p(n)


def dep_score(model, F, v, n, mg, fb, fl):
    fr, mr, ln = rates(F, v, n, mg, fb, fl)
    return model.predict_proba(np.column_stack([mr, fr, ln]))[:, 1]


def group_conc(g, s, y, G):
    """per group: (# failure / non-failure pairs ordered correctly + 0.5 x ties, # such pairs), via midranks"""
    n = len(g)
    if n == 0:
        return np.zeros(G), np.zeros(G)
    o = np.lexsort((s, g))
    gs, ss, ys = g[o], s[o], y[o].astype(float)
    newg = np.r_[True, gs[1:] != gs[:-1]]
    newb = newg | np.r_[True, ss[1:] != ss[:-1]]
    gst = np.flatnonzero(newg)
    pos = np.arange(n) - np.repeat(gst, np.diff(np.r_[gst, n])) + 1.0
    bid = np.cumsum(newb) - 1
    rank = (pos[newb] + (np.bincount(bid) - 1) / 2.0)[bid]
    P = np.bincount(gs, weights=ys, minlength=G)
    N = np.bincount(gs, minlength=G) - P
    return np.bincount(gs, weights=rank * ys, minlength=G) - P * (P + 1) / 2, P * N


def group_capture(g, s, y, G, frac=FRAC):
    """per group: expected failures caught in the riskiest `frac` of the group's PRs (tie-aware, boundary block taken
    fractionally, as robustness_claims_routing.capture_frac), failures, PRs"""
    if len(g) == 0:
        return np.zeros(G), np.zeros(G), np.zeros(G)
    o = np.lexsort((-s, g))
    gs, ss, ys = g[o], s[o], y[o].astype(float)
    newg = np.r_[True, gs[1:] != gs[:-1]]
    newb = newg | np.r_[True, ss[1:] != ss[:-1]]
    bid = np.cumsum(newb) - 1
    Pb, Wb, gb = np.bincount(bid, weights=ys), np.bincount(bid).astype(float), gs[newb]
    cw = np.cumsum(Wb)
    gfirst = np.r_[True, gb[1:] != gb[:-1]]
    cwg = cw - (cw - Wb)[gfirst][np.cumsum(gfirst) - 1]
    ng = np.bincount(gb, weights=Wb, minlength=G)
    f = np.clip((frac * ng[gb] - (cwg - Wb)) / Wb, 0.0, 1.0)
    return np.bincount(gb, weights=Pb * f, minlength=G), np.bincount(gb, weights=Pb, minlength=G), ng


def fe_arrays(F, lane, rows, y):
    """per test repository: within-repository cross-products for the repository fixed-effects lane coefficient (E5)"""
    rc = F.rt[rows]
    G = F.Gr
    n_r = np.bincount(rc, minlength=G).astype(float)
    L_r = np.bincount(rc, weights=lane[rows].astype(float), minlength=G)
    Y_r = np.bincount(rc, weights=y[rows].astype(float), minlength=G)
    LY_r = np.bincount(rc, weights=(lane[rows] & y[rows]).astype(float), minlength=G)
    sr = np.where(n_r > 0, n_r, 1)
    return LY_r - L_r * Y_r / sr, L_r - L_r ** 2 / sr


DESIGNS = {   # name: (records used for scores, evaluated rows, records used for eligibility)
    "registered": ("online", "test", "online"),
    **{f"split_{s}": (f"split_{s}", f"B_{s}", f"split_{s}") for s in SPLIT_SEEDS},
    "frozen": ("frozen", "test", "frozen"),
    **{f"sens_split_{s}_registered_population": (f"split_{s}", f"B_{s}", "online") for s in SPLIT_SEEDS},
    **{f"sens_online_records_on_split_{s}_rows": ("online", f"B_{s}", "online") for s in SPLIT_SEEDS},
    "sens_frozen_registered_population": ("frozen", "test", "online"),
}
MEANS = {"split_mean": [f"split_{s}" for s in SPLIT_SEEDS],
         "sens_split_mean_registered_population": [f"sens_split_{s}_registered_population" for s in SPLIT_SEEDS],
         "sens_online_records_on_split_rows_mean": [f"sens_online_records_on_split_{s}_rows" for s in SPLIT_SEEDS]}


def eval_design(F, v, model, recs, fail, design, which, arrays=False):
    """point values (and, with arrays=True, per-cluster arrays for the bootstrap) of the metrics in `which`
    ('repo': M1, M2c, M3; 'owner': M2b; 'global': M2a/M4) for one design"""
    rk, ek, lk = DESIGNS[design]
    R, Rl, ev = recs[rk], recs[lk], F.evalsets[ek]
    y_all = fail & F.fb[v]
    pop = ev & F.fb[v] & (Rl["dep_fb"] >= MIN_DEP_FB_M1)
    idx = np.flatnonzero(pop)
    s = dep_score(model, F, v, R["dep_n"][idx], R["dep_mg"][idx], R["dep_fb"][idx], R["dep_fl"][idx])
    y = y_all[idx]
    out, arr = {"n_pop": int(len(idx)), "n_pop_failures": int(y.sum())}, {}
    if "repo" in which:
        rr = (R["rep_fl"][idx] + A * F.gf[v]) / (R["rep_fb"][idx] + A)
        rc = F.rt[idx]
        cd, pairs = group_conc(rc, s, y, F.Gr)
        cr, _ = group_conc(rc, rr, y, F.Gr)
        has = pairs > 0
        out["M1_dep_auc"] = cd.sum() / pairs.sum()
        out["M1_rep_auc"] = cr.sum() / pairs.sum()
        out["M1_dep_auc_equal_repo_weight"] = (cd[has] / pairs[has]).mean()
        out["M1_rep_auc_equal_repo_weight"] = (cr[has] / pairs[has]).mean()
        out["M1_repos_with_pairs"], out["M1_pairs"] = int(has.sum()), float(pairs.sum())
        caught, Fr, _ = group_capture(rc, s, y, F.Gr)
        el = Fr >= MIN_FAIL
        out["M2c_capture"] = caught[el].sum() / Fr[el].sum()
        out["M2c_ratio"] = out["M2c_capture"] / FRAC
        out["M2c_auc"] = cd[el].sum() / pairs[el].sum()
        out["M2c_groups"], out["M2c_failures"] = int(el.sum()), int(Fr[el].sum())
        # M3: E5's lane inside the evaluated rows
        evi = np.flatnonzero(ev)
        n_take = int(round(HEAD * len(evi)))
        eli = evi[Rl["dep_fb"][evi] >= KMIN]
        fr, mr, _ = rates(F, v, R["dep_n"][eli], R["dep_mg"][eli], R["dep_fb"][eli], R["dep_fl"][eli])
        out["M3_pool"], out["M3_lane_target"] = int(len(eli)), n_take
        if len(eli) >= n_take:
            lane = np.zeros(F.n, bool)
            lane[eli[np.argsort(fr - 0.5 * mr, kind="stable")[:n_take]]] = True
            rows = evi[F.fb[v][evi]]
            Sxy, Sxx = fe_arrays(F, lane, rows, y_all)
            out["M3_fe"] = Sxy.sum() / Sxx.sum()
            lf = lane[rows]
            out["M3_lane_fail_rate"] = y_all[rows][lf].mean()
            out["M3_rest_fail_rate"] = y_all[rows][~lf].mean()
            out["M3_lane_feedback_prs"] = int(lf.sum())
        else:
            Sxy = Sxx = np.zeros(F.Gr)
            out["M3_fe"] = np.nan
        if arrays:
            arr["repo"] = {"cd": cd, "cr": cr, "pairs": pairs, "caught_c": caught * el, "F_c": Fr * el, "Sxy": Sxy, "Sxx": Sxx,
                           "aucg_dep": np.where(has, cd / np.where(has, pairs, 1), 0.0), "aucg_rep": np.where(has, cr / np.where(has, pairs, 1), 0.0),
                           "has": has.astype(float)}
    if "owner" in which:
        oc = F.ot[idx]
        caught, Fo, _ = group_capture(oc, s, y, F.Go)
        deps = np.bincount(np.unique(np.c_[oc, F.dep[idx]], axis=0)[:, 0], minlength=F.Go)
        el = (deps >= MIN_DEP) & (Fo >= MIN_FAIL)
        co, po_ = group_conc(oc, s, y, F.Go)
        out["M2b_capture"] = caught[el].sum() / Fo[el].sum()
        out["M2b_ratio"] = out["M2b_capture"] / FRAC
        out["M2b_auc"] = co[el].sum() / po_[el].sum()
        out["M2b_groups"], out["M2b_failures"] = int(el.sum()), int(Fo[el].sum())
        if arrays:
            arr["owner"] = {"caught_b": caught * el, "F_b": Fo * el, "co": co * el, "po": po_ * el}
    if "global" in which:
        caught, Fg, _ = group_capture(np.zeros(len(idx), np.int64), s, y, 1)
        out["M2a_capture"] = caught[0] / Fg[0]
        out["M2a_ratio"] = out["M2a_capture"] / FRAC
        if arrays:
            arr["global"] = {"lv": np.unique(-s, return_inverse=True)[1].ravel(), "rc": F.rt[idx], "y": y.astype(float)}
    if arrays:
        arr["idx"], arr["s"] = idx, s
    return out, arr


def lpo_m1(F, v, model, R, fail, sample=0):
    """leave-partner-out within-repository AUC on the registered population and online records: for each pair of a
    failure i and a non-failure j in the same repository, a score whose record contains the partner is recomputed with
    the partner's whole contribution (1 PR, its merge, its feedback, its failure) removed"""
    y_all = fail & F.fb[v]
    idx = np.flatnonzero(F.test & F.fb[v] & (R["dep_fb"] >= MIN_DEP_FB_M1))
    n_, mg, fb, fl = R["dep_n"][idx], R["dep_mg"][idx], R["dep_fb"][idx], R["dep_fl"][idx]
    s = dep_score(model, F, v, n_, mg, fb, fl)
    sm = {(m, f): dep_score(model, F, v, n_ - 1, mg - m, fb - 1, fl - f) for m in (0, 1) for f in (0, 1)}
    rr = (R["rep_fl"][idx] + A * F.gf[v]) / (R["rep_fb"][idx] + A)
    rm = {f: (R["rep_fl"][idx] - f + A * F.gf[v]) / (R["rep_fb"][idx] - 1 + A) for f in (0, 1)}
    y = y_all[idx]
    rc = F.rt[idx]
    pos, neg = np.flatnonzero(y), np.flatnonzero(~y)
    pos, neg = pos[np.argsort(rc[pos], kind="stable")], neg[np.argsort(rc[neg], kind="stable")]
    Nr = np.bincount(rc[neg], minlength=F.Gr)
    nst = np.r_[0, np.cumsum(Nr)[:-1]]
    cnt = Nr[rc[pos]]
    tot = int(cnt.sum())
    I = np.repeat(pos, cnt)
    k = np.arange(tot) - np.repeat(np.cumsum(cnt) - cnt, cnt)
    J = neg[nst[rc[I]] + k]
    gi, gj = idx[I], idx[J]
    same = F.dep[gi] == F.dep[gj]
    j_in_i = F.closed[gj] < F.created[gi]          # j closed before i opened: j is in i's repository record
    i_in_j = F.closed[gi] < F.created[gj]
    mi, mj = F.merged[gi].astype(int), F.merged[gj].astype(int)
    si = np.where(same & j_in_i, np.where(mj == 1, sm[(1, 0)][I], sm[(0, 0)][I]), s[I])
    sj = np.where(same & i_in_j, np.where(mi == 1, sm[(1, 1)][J], sm[(0, 1)][J]), s[J])
    ri = np.where(j_in_i, rm[0][I], rr[I])
    rj = np.where(i_in_j, rm[1][J], rr[J])
    G = F.Gr
    pr_r = rc[I]
    conc = lambda a, b: np.bincount(pr_r, weights=(a > b) + 0.5 * (a == b), minlength=G)  # noqa: E731
    out = {"cd": conc(si, sj), "cr": conc(ri, rj), "pairs": np.bincount(pr_r, minlength=G).astype(float),
           "cd_online": conc(s[I], s[J]), "cr_online": conc(rr[I], rr[J]),
           "share_pairs_partner_in_deployment_record": float((same & (j_in_i | i_in_j)).mean()),
           "share_pairs_partner_in_repository_record": float((j_in_i | i_in_j).mean())}
    if sample:
        rng = np.random.default_rng(0)
        pick = rng.choice(np.flatnonzero(same & (j_in_i | i_in_j)), sample, replace=False)
        out["sample"] = (gi[pick], gj[pick], si[pick], sj[pick], ri[pick], rj[pick])
    return out


def brute_lpo(F, v, model, fail, sample):
    """direct recount of the leave-partner-out scores for a sample of pairs (check of lpo_m1)"""
    gi, gj, si, sj, ri, rj = sample
    yv = (fail & F.fb[v]).astype(float)
    fbv = F.fb[v].astype(float)
    mx = 0.0
    for a, b, sa, sb, ra, rb in zip(gi, gj, si, sj, ri, rj):
        for me, partner, s_ref, r_ref in [(a, b, sa, ra), (b, a, sb, rb)]:
            d = np.flatnonzero((F.dep == F.dep[me]) & (F.closed < F.created[me]))
            d = d[d != partner]
            r = np.flatnonzero((F.repo == F.repo[me]) & (F.closed < F.created[me]))
            r = r[r != partner]
            s = dep_score(model, F, v, np.array([len(d)], float), np.array([F.merged[d].sum()], float), np.array([fbv[d].sum()]), np.array([yv[d].sum()]))[0]
            rr = (yv[r].sum() + A * F.gf[v]) / (fbv[r].sum() + A)
            mx = max(mx, abs(s - s_ref), abs(rr - r_ref))
    return mx


def permute_within(F, v, unit, rng):
    """failure labels permuted among test-period PRs with feedback (on label v) inside each unit"""
    idx = np.flatnonzero(F.test & F.fb[v])
    u = unit[idx]
    s1 = idx[np.argsort(u, kind="stable")]
    s2 = idx[np.lexsort((rng.random(len(idx)), u))]
    f = F.fail[v].copy()
    f[s1] = F.fail[v][s2]
    return f


# ======================================================================================================================
# main
# ======================================================================================================================
def main():
    plog("start" + (" (DRY RUN: labels permuted inside repositories; not a result)" if DRY else ""))
    X = load()
    plog(f"loaded {len(X)} closed PRs")
    repro = reproduce(X)
    plog(f"reproduction: all_reproduced={repro['all_reproduced']}; " + "; ".join(f"{r['quantity']}: {r['recomputed']} vs {r['registered']}" for r in repro["checks"]))
    res = {"script": "research/studies/E_agent_prs_in_the_wild/within_unit_bias.py", "dry_run": DRY,
           "prereg": {"path": "research/studies/E_agent_prs_in_the_wild/E7b_PREREG.md", "md5": md5(os.path.join(HERE, "E7b_PREREG.md"))},
           "module_md5": {m: md5(os.path.join(HERE, m)) for m in ["within_unit_bias.py", "track_record.py", "robustness_claims_routing.py",
                                                                    "robustness_lanes.py", "local_reliability.py", "triage_value.py",
                                                                    "autonomy_limits.py", "analyze.py", "clean_label.py", "extract.py"]},
           "data_md5": {p: md5(p) for p in [f"{CACHE}/e4_features.parquet", f"{CACHE}/clean_labels.parquet"]},
           "reference_json_md5": {f"results/{p}": md5(os.path.join(RES, p)) for p in ["track_record.json", "robustness_claims_routing.json", "robustness_lanes.json"]},
           "reproduction": repro}
    if not repro["all_reproduced"] and not DRY:
        res["status"] = "STOPPED: a registered value did not reproduce"
        res["protocol_log"], res["runtime_seconds"] = PROTOCOL, round(time.time() - T0, 1)
        json.dump(jsonable(res), open(OUTPATH, "w"), indent=1)
        plog("stopped: reproduction failed")
        return
    F = Frame(X)
    plog(f"frame and sweeps ready: {F.Gr} test repositories, {F.Go} test owners; split halves B: " +
         ", ".join(f"{s}: {int(F.evalsets[f'B_{s}'].sum())}" for s in SPLIT_SEEDS))
    # engine check: stored records on 'any'
    eng = {"online_records_vs_stored_e4_columns_any_max_abs_diff": {}}
    rec_any = F.records("online", "any", F.fail["any"])
    for mine, col in [("dep_n", "dep_n"), ("dep_mg", "dep_merged"), ("dep_fb", "dep_fb"), ("dep_fl", "dep_fail"),
                      ("rep_fb", "rep_fb"), ("rep_fl", "rep_fail")]:
        eng["online_records_vs_stored_e4_columns_any_max_abs_diff"][mine] = float(np.abs(rec_any[mine] - X[col].values).max())
    del X
    # models (fit once per label on PRs opened before the cutoff, online records, as E2/E3)
    models = {}
    for v in LABELS:
        R = F.records("online", v, F.fail[v])
        tr = np.flatnonzero(~F.test & F.fb[v] & (R["dep_fb"] >= MIN_DEP_FB_M1))
        fr, mr, ln = rates(F, v, R["dep_n"][tr], R["dep_mg"][tr], R["dep_fb"][tr], R["dep_fl"][tr])
        models[v] = LogisticRegression(max_iter=2000).fit(np.column_stack([mr, fr, ln]), F.fail[v][tr].astype(int))
    # engine check against the registered JSONs on all labels
    rcr = json.load(open(os.path.join(RES, "robustness_claims_routing.json")))["E2_E3_routing"]["by_label"]
    rlj = json.load(open(os.path.join(RES, "robustness_lanes.json")))["labels"]
    eng["vs_registered_json"] = []
    for v in LABELS:
        recs = {"online": F.records("online", v, F.fail[v])}
        o, _ = eval_design(F, v, models[v], recs, F.fail[v], "registered", {"repo", "owner", "global"})
        L = rcr[v]
        for q, a, b in [("pooled capture", o["M2a_capture"], L["pooled"]["record"]["top20_tie_aware"]),
                        ("within-owner capture", o["M2b_capture"], L["within_owner"]["primary_owners_ge2_deployments_ge5_failures"]["record"]["top20_capture"]),
                        ("within-owner AUC", o["M2b_auc"], L["within_owner"]["primary_owners_ge2_deployments_ge5_failures"]["record"]["auc"]),
                        ("within-repository capture", o["M2c_capture"], L["within_repo"]["primary_repos_ge5_failures"]["record"]["top20_capture"]),
                        ("within-repository AUC, all repositories", o["M1_dep_auc"], L["within_repo"]["all_repos_auc_pair_weighted"]["record"]),
                        ("E5 repository FE coefficient", o["M3_fe"], rlj[v]["within_repository"]["deployment_lane_failure_feedback_prs"]["repo_fixed_effects"]["coef"]),
                        ("test population", o["n_pop"], L["n_test"])]:
            eng["vs_registered_json"].append({"label": v, "quantity": q, "engine": r4(a) if isinstance(a, float) else a, "registered": b,
                                              "equal": (r4(a) if isinstance(a, float) else a) == b})
    # brute-force check of the leave-partner-out recomputation
    lp = lpo_m1(F, "any", models["any"], F.records("online", "any", F.fail["any"]), F.fail["any"], sample=200)
    eng["lpo_brute_force_200_pairs_max_abs_score_diff"] = brute_lpo(F, "any", models["any"], F.fail["any"], lp["sample"])
    eng["lpo_registered_pairs_equal_rank_engine"] = None
    o, _ = eval_design(F, "any", models["any"], {"online": F.records("online", "any", F.fail["any"])}, F.fail["any"], "registered", {"repo"})
    eng["lpo_registered_pairs_equal_rank_engine"] = bool(abs(lp["cd_online"].sum() / lp["pairs"].sum() - o["M1_dep_auc"]) < 1e-12
                                                         and abs(lp["cr_online"].sum() / lp["pairs"].sum() - o["M1_rep_auc"]) < 1e-12)
    eng["all_ok"] = bool(all(r["equal"] for r in eng["vs_registered_json"]) and eng["lpo_brute_force_200_pairs_max_abs_score_diff"] < 1e-12
                         and eng["lpo_registered_pairs_equal_rank_engine"]
                         and all(x == 0 for x in eng["online_records_vs_stored_e4_columns_any_max_abs_diff"].values()))
    res["engine_check"] = eng
    plog(f"engine check all_ok={eng['all_ok']}: " + "; ".join(f"{r['label']} {r['quantity']} {r['engine']} vs {r['registered']}" for r in eng["vs_registered_json"] if not r["equal"]))
    if not eng["all_ok"] and not DRY:
        res["status"] = "STOPPED: the engine does not give the registered values"
        res["protocol_log"], res["runtime_seconds"] = PROTOCOL, round(time.time() - T0, 1)
        json.dump(jsonable(res), open(OUTPATH, "w"), indent=1)
        plog("stopped: engine check failed")
        return

    # ---------------- observed values and bootstrap ----------------
    Wr = np.random.default_rng(SEED_W_REPO).multinomial(F.Gr, np.full(F.Gr, 1.0 / F.Gr), size=NBOOT).astype(float)
    Wo = np.random.default_rng(SEED_W_OWNER).multinomial(F.Go, np.full(F.Go, 1.0 / F.Go), size=NBOOT).astype(float)
    plog("bootstrap weights ready")
    tables, design_info = {}, {}
    for v in LABELS:
        recs = {k: F.records(k, v, F.fail[v]) for k in F.sweeps}
        pts, bs = {}, {}
        for d in DESIGNS:
            o, arr = eval_design(F, v, models[v], recs, F.fail[v], d, {"repo", "owner", "global"}, arrays=True)
            pts[d] = o
            ra, oa, ga = arr["repo"], arr["owner"], arr["global"]
            b = {"M1_dep_auc": div(Wr @ ra["cd"], Wr @ ra["pairs"]), "M1_rep_auc": div(Wr @ ra["cr"], Wr @ ra["pairs"]),
                 "M1_dep_auc_equal_repo_weight": div(Wr @ (ra["aucg_dep"] * ra["has"]), Wr @ ra["has"]),
                 "M1_rep_auc_equal_repo_weight": div(Wr @ (ra["aucg_rep"] * ra["has"]), Wr @ ra["has"]),
                 "M2c_ratio": div(Wr @ ra["caught_c"], Wr @ ra["F_c"]) / FRAC, "M3_fe": div(Wr @ ra["Sxy"], Wr @ ra["Sxx"]),
                 "M2b_ratio": div(Wo @ oa["caught_b"], Wo @ oa["F_b"]) / FRAC, "M2b_auc": div(Wo @ oa["co"], Wo @ oa["po"])}
            m2a = np.empty(NBOOT)
            for i in range(NBOOT):
                w = Wr[i][ga["rc"]]
                m2a[i] = cap_from_levels(np.bincount(ga["lv"], weights=w * ga["y"]), np.bincount(ga["lv"], weights=w)) / FRAC
            b["M2a_ratio"] = m2a
            bs[d] = b
        # leave-partner-out (registered population, online records)
        lp = lpo_m1(F, v, models[v], recs["online"], F.fail[v])
        has = lp["pairs"] > 0
        pts["lpo"] = {"M1_dep_auc": lp["cd"].sum() / lp["pairs"].sum(), "M1_rep_auc": lp["cr"].sum() / lp["pairs"].sum(),
                      "M1_dep_auc_equal_repo_weight": (lp["cd"][has] / lp["pairs"][has]).mean(),
                      "M1_rep_auc_equal_repo_weight": (lp["cr"][has] / lp["pairs"][has]).mean(),
                      "share_pairs_partner_in_deployment_record": lp["share_pairs_partner_in_deployment_record"],
                      "share_pairs_partner_in_repository_record": lp["share_pairs_partner_in_repository_record"]}
        hf = has.astype(float)
        bs["lpo"] = {"M1_dep_auc": div(Wr @ lp["cd"], Wr @ lp["pairs"]), "M1_rep_auc": div(Wr @ lp["cr"], Wr @ lp["pairs"]),
                     "M1_dep_auc_equal_repo_weight": div(Wr @ (np.where(has, lp["cd"] / np.where(has, lp["pairs"], 1), 0) * hf), Wr @ hf),
                     "M1_rep_auc_equal_repo_weight": div(Wr @ (np.where(has, lp["cr"] / np.where(has, lp["pairs"], 1), 0) * hf), Wr @ hf)}
        for mname, members in MEANS.items():
            pts[mname] = {k: float(np.mean([pts[m][k] for m in members])) for k in pts[members[0]]
                          if isinstance(pts[members[0]][k], (float, np.floating)) and all(np.isfinite(pts[m][k]) for m in members)}
            bs[mname] = {k: np.mean([bs[m][k] for m in members], axis=0) for k in bs[members[0]]}
        tab = {}
        for d in list(DESIGNS) + ["lpo"] + list(MEANS):
            row = {}
            for k, val in pts[d].items():
                if k in bs[d]:
                    row[k] = {"value": r4(val), "ci95": ci(bs[d][k])}
                    if d != "registered" and k in bs["registered"]:
                        row[k]["minus_registered"] = r4(val - pts["registered"][k])
                        row[k]["minus_registered_ci95"] = ci(bs[d][k] - bs["registered"][k])
                else:
                    row[k] = r4(val) if isinstance(val, (float, np.floating)) else val
            tab[d] = row
        tables[v] = tab
        plog(f"[{v}] observed values and bootstrap done")

    # ---------------- permutation null ----------------
    units = {"repo": F.repo, "owner": F.own, "global": np.zeros(F.n, np.int64)}
    unit_metrics = {"repo": ["M1_dep_auc", "M1_rep_auc", "M1_dep_auc_equal_repo_weight", "M1_rep_auc_equal_repo_weight", "M2c_ratio", "M3_fe"],
                    "owner": ["M2b_ratio", "M2b_auc"], "global": ["M2a_ratio"]}
    null = {v: {d: {m: [] for u in unit_metrics for m in unit_metrics[u]} for d in DESIGNS} for v in LABELS}
    for v in LABELS:
        null[v]["lpo"] = {m: [] for m in unit_metrics["repo"][:4]}
        for r in range(NNULL):
            for ui, (u, code) in enumerate(units.items()):
                rng = np.random.default_rng([SEED_NULL, LABELS.index(v), r, ui])
                fail = permute_within(F, v, code, rng)
                recs = {k: F.records(k, v, fail) for k in F.sweeps}
                for d in DESIGNS:
                    o, _ = eval_design(F, v, models[v], recs, fail, d, {u})
                    for m in unit_metrics[u]:
                        null[v][d][m].append(o[m])
                if u == "repo":
                    lp = lpo_m1(F, v, models[v], recs["online"], fail)
                    has = lp["pairs"] > 0
                    null[v]["lpo"]["M1_dep_auc"].append(lp["cd"].sum() / lp["pairs"].sum())
                    null[v]["lpo"]["M1_rep_auc"].append(lp["cr"].sum() / lp["pairs"].sum())
                    null[v]["lpo"]["M1_dep_auc_equal_repo_weight"].append((lp["cd"][has] / lp["pairs"][has]).mean())
                    null[v]["lpo"]["M1_rep_auc_equal_repo_weight"].append((lp["cr"][has] / lp["pairs"][has]).mean())
        for mname, members in MEANS.items():
            null[v][mname] = {m: list(np.mean([null[v][d][m] for d in members], axis=0)) for m in null[v][members[0]]}
        plog(f"[{v}] permutation null done ({NNULL} replicates per unit)")

    def kind(m):
        return "fe" if m.startswith("M3") else ("ratio" if m.endswith("ratio") else "auc")

    null_out = {}
    for v in LABELS:
        null_out[v] = {}
        for d, mm in null[v].items():
            blk = {}
            for m, vals in mm.items():
                a = np.asarray(vals, float)
                a = a[np.isfinite(a)]
                if len(a) < 2:
                    blk[m] = {"n_replicates": int(len(a)), "note": "not computable"}
                    continue
                k = kind(m)
                mean, sd = a.mean(), a.std(ddof=1)
                se = sd / np.sqrt(len(a))
                z = (mean - TARGET[k]) / se if se > 0 else (0.0 if mean == TARGET[k] else np.inf)
                biased = bool(abs(mean - TARGET[k]) > TOL[k] and abs(z) > 1.96)
                blk[m] = {"target": TARGET[k], "mean": round(float(mean), 4), "sd": round(float(sd), 4), "se": round(float(se), 4),
                          "z": round(float(z), 2), "min": r4(a.min()), "max": r4(a.max()), "n_replicates": int(len(a)), "biased": biased}
            null_out[v][d] = blk

    # ---------------- pre-declared reading (label: fail, the original) ----------------
    T = tables["any"]
    reg_m4 = T["registered"]["M2a_ratio"]["value"]
    sm = T["split_mean"]
    auc, cap, m4 = sm["M1_dep_auc"]["value"], sm["M2b_ratio"]["value"], sm["M2a_ratio"]["value"]
    nb = null_out["any"]["split_mean"]
    reading = {
        "label": "fail (original, 'any')", "design": "split sample, mean of seeds 11 / 12 / 13",
        "inside_repository_auc_deployment_record": auc, "inside_repository_auc_ci95": sm["M1_dep_auc"]["ci95"],
        "inside_organisation_capture_ratio": cap, "inside_organisation_capture_ratio_ci95": sm["M2b_ratio"]["ci95"],
        "rule_environment_reading_holds": "inside-repository AUC < 0.55 AND inside-organisation capture < 1.4x",
        "environment_reading_holds": bool(auc < 0.55 and cap < 1.4),
        "revise_to_environment_plus_modest_within_unit_signal": bool(auc >= 0.55 or cap >= 1.4),
        "M4_registered_ratio": reg_m4, "M4_split_mean_ratio": m4, "M4_move": r4(m4 - reg_m4),
        "rule_2_2x_stands": "|M4 split-mean ratio - registered ratio| < 0.2x",
        "across_organisation_2_2x_stands": bool(abs(m4 - reg_m4) < 0.2),
        "null_calibration_of_the_metrics_used": {m: nb[m].get("biased") for m in ["M1_dep_auc", "M2b_ratio", "M2a_ratio"]},
    }
    reading["design_passed_null_calibration_for_the_reading"] = not any(reading["null_calibration_of_the_metrics_used"].values())
    reading["same_rule_other_designs_and_labels_for_context"] = {
        f"{v}/{d}": {"inside_repository_auc": tables[v][d]["M1_dep_auc"]["value"],
                     "inside_organisation_ratio": tables[v][d].get("M2b_ratio", {}).get("value") if isinstance(tables[v][d].get("M2b_ratio"), dict) else None,
                     "M4_ratio": tables[v][d].get("M2a_ratio", {}).get("value") if isinstance(tables[v][d].get("M2a_ratio"), dict) else None}
        for v in LABELS for d in ["registered", "split_mean", "frozen", "lpo"]}
    plog(f"reading: environment_reading_holds={reading['environment_reading_holds']}, 2.2x stands={reading['across_organisation_2_2x_stands']}")

    headline = {}
    for v in LABELS:
        rows = {}
        for d in ["registered", "split_11", "split_12", "split_13", "split_mean", "frozen", "lpo"]:
            t = tables[v][d]
            rows[d] = {m: (t[m]["value"], t[m]["ci95"]) for m in ["M1_dep_auc", "M1_rep_auc", "M2a_ratio", "M2b_ratio", "M2c_ratio", "M3_fe"] if m in t}
            rows[d]["null_means"] = {m: null_out[v][d][m]["mean"] for m in null_out[v][d] if "mean" in null_out[v][d][m]}
        headline[v] = rows
    res.update({
        "settings": {"cutoff_utc": "2025-10-01", "smoothing_pseudo_count": A, "split_seeds": SPLIT_SEEDS, "null_replicates": NNULL,
                     "bootstrap_replicates": NBOOT, "bootstrap_seeds": {"repository": SEED_W_REPO, "owner": SEED_W_OWNER},
                     "null_seed": SEED_NULL, "review_budget": FRAC, "group_min_failures": MIN_FAIL, "owner_min_deployments": MIN_DEP,
                     "m1_m2_min_prior_feedback_prs": MIN_DEP_FB_M1, "m3_min_prior_feedback_prs": KMIN, "m3_lane_coverage": HEAD,
                     "null_tolerance": TOL, "null_targets": TARGET,
                     "designs": {d: {"score_records": a, "evaluated_rows": b, "eligibility_records": c} for d, (a, b, c) in DESIGNS.items()},
                     "labels": LABEL_NAME},
        "headline": headline, "tables": tables, "null_calibration": null_out, "reading": reading,
        "implementation_choices": IMPLEMENTATION_CHOICES,
        "changes_after_test": CHANGES_AFTER_TEST,
    })
    res["protocol_log"] = PROTOCOL
    res["runtime_seconds"] = round(time.time() - T0, 1)
    json.dump(jsonable(res), open(OUTPATH, "w"), indent=1)
    plog(f"wrote {OUTPATH}")


IMPLEMENTATION_CHOICES = [
    "Labels: 'fail' (original) is clean_labels fail_any (equal to e4_features fail), 'fail_other' is fail_other, 'fail_third' is fail_third; "
    "feedback is fb_<label>. Every record is rebuilt on the label being predicted, as in E3/E5.",
    "Data: data/cache/E/e4_features.parquet (332,406 closed PRs, the frame E3-E5 use) merged with clean_labels.parquet; row order is "
    "e4_features order, which fixes ties and the E5 lane's stable sort.",
    "Reproduction uses the imported E2/E3/E5 functions (track_record.prior_counts and within_group_auc; robustness_claims_routing.fit_score, "
    "capture_frac, group_stats, group_eval with the registered seeds 200 and 300; robustness_lanes.label_frame, make_base, Ctx, rank_lane, "
    "within_repo). A value counts as reproduced if it equals the registered JSON value at the JSON's rounding (4 decimals).",
    "The E7b numbers come from a vectorized engine (records by one sorted cumulative sweep per group; within-group AUC by midranks; "
    "tie-aware capture by tied-score blocks). Before use it must give the registered values on all three labels (engine_check).",
    "M1's deployment record is the E2/E3 'record' model (logistic regression on dep_merge_rate, dep_fail_rate, dep_log_n, unscaled, "
    "max_iter 2000) fit once per label on PRs opened before 2025-10-01 with feedback and >= 3 prior deployment PRs with feedback. Training "
    "records only contain pre-period outcomes, so the same model is used in every design and every null replicate.",
    "M1's 'repository record over time' is the smoothed failure rate of all earlier PRs in the repository (all agents; E4/E5/E7's "
    "repository record, r_repo in E7) on the same label, scored on the M1 population. It has no registered within-repository value in "
    "E2-E5; its registered-way value is computed here.",
    "M1 is pair-weighted over all test repositories (E2's within_group_auc). The equal-repository-weight mean AUC is also reported. M2(c)'s "
    "within-repository capture uses E3's primary repositories (>= 5 failures); M2(b) uses E3's primary owners (>= 2 deployments and >= 5 "
    "failures). M2 AUCs inside those groups are reported as secondary.",
    "Split sample: the test PRs (opened on or after 2025-10-01) are put in random order with numpy default_rng(seed).permutation, in "
    "e4_features order; the first floor(N/2) form half A, the rest half B. Records for every row count pre-period PRs plus half-A test "
    "PRs that closed before the row opened. Every metric is evaluated on half-B PRs only.",
    "Eligibility ('deployment has >= 3 / >= 5 prior PRs with feedback') is a record and is rebuilt in each design (primary). Sensitivity "
    "designs keep the registered population (eligibility from online records) with the design's scores (sens_*_registered_population), "
    "and 'sens_online_records_on_split_<seed>_rows' gives the registered (online) scores on exactly the half-B rows, to separate the bias "
    "from the change of sample.",
    "Group eligibility (>= 5 failures; >= 2 deployments) is applied to the evaluated sample of each design, so the split design keeps "
    "only owners / repositories with >= 5 failures in half B.",
    "M3 in the split design: the lane is 20% of half-B test PRs, filled from the lowest-risk end of half-B PRs whose split record has >= 5 "
    "prior PRs with feedback; the repository fixed-effects coefficient is estimated on half-B PRs with feedback. In the frozen design the "
    "lane is 20% of all test PRs from frozen-record risk among PRs whose frozen record has >= 5 prior PRs with feedback. If the pool is "
    "smaller than the lane, M3 is not computed for that design (reported as null).",
    "Frozen records: every count is taken at min(open time, 2025-10-01); only PRs that closed before that time count.",
    "Leave-partner-out (registered population, online records): for each pair of a failure and a non-failure in the same repository, a "
    "score whose record contains the partner (same deployment for the deployment record, same repository for the repository record, "
    "partner closed before the PR opened) is recomputed with the partner's whole contribution removed: one PR, its merge, its feedback "
    "and its failure. The model is unchanged. All pairs are used (no cap). Checked by brute-force recount on 200 pairs.",
    "Permutation null: failure labels are permuted among test-period PRs with feedback on that label, inside each unit: repositories for "
    "M1, M2(c) and M3; owners for M2(b); the whole test set for M2(a)/M4, whose ranking unit is all organisations together. Pre-period "
    "labels, feedback, merges and timing are not changed. All records are rebuilt from the permuted labels. 30 replicates per unit and "
    "label; the same permuted labels are used for every design in a replicate.",
    "Null targets: AUC 0.5, capture ratio 1.0x, fixed-effects difference 0. A design-metric is reported as biased if its null mean "
    "differs from the target by more than a material tolerance (AUC 0.01, ratio 0.05x, fixed effects 0.2pp) and by more than 1.96 "
    "standard errors of the null mean. The prereg gives no tolerance; these were fixed in the code before any E7b number was computed.",
    "Bootstrap: B = 2000 multinomial cluster resamples (repositories for M1, M2(a), M2(c), M3 and leave-partner-out; owners for M2(b)), "
    "drawn over all test-period repositories (19,221) or owners with fixed seeds, shared by every design and label so that seed means "
    "and differences from the registered design are paired. Scores and models are held fixed. The split-sample mean's interval is the "
    "percentile interval of the replicate-wise mean of the three seeds.",
    "The pre-declared reading is applied to the original label 'fail' (the label of the cited numbers), split-sample mean of the three "
    "seeds, point estimates: inside-repository AUC = M1 deployment record, pair-weighted; inside-organisation capture = M2(b) ratio. M4 "
    "'moves by less than 0.2x' compares the split-sample mean M2(a) ratio with the registered ratio (0.4399 / 0.2 = 2.20).",
    "The global smoothing rates (failure among feedback PRs, merge) are computed over all closed PRs, as in E2-E5 (a disclosed constant "
    "look-ahead); label permutations preserve them.",
]
CHANGES_AFTER_TEST = []

if __name__ == "__main__":
    main()
