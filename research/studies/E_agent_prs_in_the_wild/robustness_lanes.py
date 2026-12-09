"""E5 robustness: which outcome records make a safe fast lane on author-aware labels, and where the effect lives.

Reruns E5 (autonomy_limits.py) for each label variant from clean_label.py and adds the checks raised by the two E5
audits (audits/E5_replication.md, audits/E5_skeptic.md).

Labels (clean_label.py). any: every non-bot human review, comment and inline comment (reproduces extract.py, the label
E5 used). other: excludes items written by the PR's own user account. third: also excludes items that address a coding
agent. For each label the outcome AND every record are rebuilt on that label: the frame is copied, has_human_feedback and
human_fail_report are set to fb_<label> and fail_<label>, and track_record.prior_counts recounts each record from PRs that
CLOSED strictly before the focal PR OPENED. Smoothed rates use pseudo-count A=2 toward the global rate (all closed PRs,
as E5); risk = smoothed failure rate - 0.5 x smoothed merge rate (as E5). Test period: PRs created on/after 2025-10-01 UTC.

Lanes, at 10%, 20% and 30% of test PRs (lowest risk first; ties keep file order, as E5):
  (1) deployment record   agent x repository, at least 5 prior PRs with feedback (E5's lane)
  (2) repository record   all agents in the repository, rep_fb >= 5
  (3) owner record        all agents in all of the owner's repositories, ow_fb >= 5
  (4) other agents' record in the same repository, inside the multi-agent pool (the PR's own deployment and the other
      agents in its repository each have >= 5 prior PRs with feedback); these lanes are 10/20/30% of that pool. Also the
      new-agent pool (own deployment < 5, other agents >= 5).
  (5) product record      the agent product across all repositories (no eligibility floor, as E5)
  (6) agent's claim       a random subset of the PRs whose description assures tests pass / verified (c_assure)
  (7) random              over all test PRs, and inside the eligible pool (dep_fb >= 5)
Random lanes (6, 7) are expectations over 2,000 draws with 95% ranges. Each draw is a uniformly random lane, sampled
exactly through the multivariate hypergeometric distribution of its (feedback, failure, merged) counts.
Metrics: failure rate among lane PRs with feedback (on that label), merge rate, share of all failures in the lane.

Checks (20% deployment lane unless noted): paired deployment-minus-repository and deployment-minus-owner lanes (all
coverages); lane vs non-lane PRs within repositories (repository fixed effects, plus deployment fixed effects); the
decomposition of the lane's failure gap into between repositories / across agents within a repository / within a
deployment; the lane without the 1% highest-volume deployments; equal-repository-weighted lane vs rest; concentration
(1/HHI, repositories holding half the lane); censoring among PRs with a human text comment (issue or inline comment,
not approval-only feedback), rebuilt per label from the raw tables with clean_label.tag; and the within-owner lane a
single customer would build from its own PRs (owners with >= 2 deployments; fleet-like owners with >= 2 products and
>= 5 repositories), ranked by the deployment record and by the repository record.
Uncertainty: cluster bootstrap over repositories (over owners for the within-owner analysis), B=2000, fixed seeds;
CR1 cluster-robust intervals are also given for the fixed-effect coefficients, for comparison with the audits.
Reproduction: for the 'any' label the rebuilt prior counts equal the cached ones, the rerun of autonomy_limits.py's
procedure equals results/autonomy_limits.json, and the audit numbers are recomputed (reproduction block).
Usage (from the repository root): python3 research/studies/E_agent_prs_in_the_wild/robustness_lanes.py
Output: results/robustness_lanes.json
"""
import gc, json, os, sys, time, warnings
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from track_record import prior_counts, A, OUT  # noqa: E402
from autonomy_limits import lane_stats, CUTOFF  # noqa: E402
from clean_label import tag  # noqa: E402
from extract import RAW  # noqa: E402

warnings.filterwarnings("ignore", message="This pattern is interpreted as a regular expression")
LABELS = ["any", "other", "third"]
COVS = [0.1, 0.2, 0.3]
HEAD = 0.2                     # headline coverage
KMIN = 5                       # minimum prior PRs with feedback for a record-based lane (as E5)
B = 2000                       # bootstrap replicates and random-lane draws
SEED_REPO, SEED_OWNER = 0, 1   # repo-cluster weights use E5's seed, so E5's own interval is reproduced exactly
CACHE = "data/cache/E"
RECORDS = {"dep": ["agent", "repo_url"], "agt": ["agent"], "rep": ["repo_url"], "ow": ["owner"]}
KEEP = ["id", "agent", "repo_url", "owner", "created_t", "closed_t", "merged", "c_assure", "n_hcomments", "n_hinline", "n_hreviews", "n_approved"]
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def r4(x):
    if x is None:
        return None
    x = float(x)
    return round(x, 4) if np.isfinite(x) else None


def ci(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return [r4(np.percentile(a, 2.5)), r4(np.percentile(a, 97.5))] if len(a) else None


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


# ------------------------------------------------------------------ data ----------------------------------------------
def load():
    X = pd.read_parquet(f"{CACHE}/e4_features.parquet")
    ids = X.id.values.copy()
    lab = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id"] + [f"{p}_{v}" for v in LABELS for p in ("fb", "fail")])
    X = X.merge(lab, on="id", how="left", validate="one_to_one")
    assert (X.id.values == ids).all() and X.index.equals(pd.RangeIndex(len(X))), "row order must match e4_features (E5 ties and draws)"
    for v in LABELS:
        X[f"fb_{v}"] = X[f"fb_{v}"].astype(bool)
        X[f"fail_{v}"] = X[f"fail_{v}"].astype(bool) & X[f"fb_{v}"]
    return X


def label_frame(X, v, checks):
    """copy of the closed-PR frame whose outcome and records are all rebuilt on label v"""
    D = X[KEEP].copy()
    D["has_human_feedback"] = X[f"fb_{v}"].values
    D["human_fail_report"] = X[f"fail_{v}"].values
    D["fail"] = D.human_fail_report & D.has_human_feedback
    for pre, cols in RECORDS.items():
        P = prior_counts(D, cols, pre)
        for c in P.columns:
            D[c] = P[c].values
        if v == "any":
            checks[f"{pre}_max_abs_diff"] = float(max(np.abs(P[c].values - X[c].values).max() for c in P.columns))
    for k in ["n", "merged", "fb", "fail"]:
        D[f"cul_{k}"] = D[f"rep_{k}"] - D[f"dep_{k}"]          # other agent products, same repository
    g_merge = D.merged.mean()
    g_fail = D.fail.sum() / D.has_human_feedback.sum()
    for pre in ["dep", "agt", "rep", "ow", "cul"]:
        D[f"{pre}_merge_rate"] = (D[f"{pre}_merged"] + A * g_merge) / (D[f"{pre}_n"] + A)
        D[f"{pre}_fail_rate"] = (D[f"{pre}_fail"] + A * g_fail) / (D[f"{pre}_fb"] + A)
        D[f"{pre}_risk"] = D[f"{pre}_fail_rate"] - 0.5 * D[f"{pre}_merge_rate"]
    D["dep_id"] = D.agent + "|" + D.repo_url
    return D, float(g_merge), float(g_fail)


def text_flags(ids):
    """per test PR and label: fb/fail rebuilt from items (consistency check), a human TEXT comment (issue comment or
    inline review comment), any non-empty human item (review bodies included), approval-only feedback. Same bot filter
    and authorship rules as clean_label.py (its tag function)."""
    pr = pd.read_parquet(f"{RAW}/pull_request.parquet", columns=["id", "number", "user", "repo_url"])
    pr["pull_request_url"] = pr.repo_url.str.rstrip("/") + "/pulls/" + pr.number.astype(str)
    pr_user = pr.set_index("id").user
    idl = [int(i) for i in ids]
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "state", "body"], filters=[("pr_id", "in", idl)])
    cm = pd.read_parquet(f"{RAW}/pr_comments.parquet", columns=["pr_id", "user", "user_type", "body"], filters=[("pr_id", "in", idl)])
    url = pr[pr.id.isin(ids)][["id", "pull_request_url"]]
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["user", "user_type", "body", "pull_request_url"],
                         filters=[("pull_request_url", "in", url.pull_request_url.tolist())])
    rc = rc.merge(url.rename(columns={"id": "pr_id"}), on="pull_request_url", how="inner").drop(columns="pull_request_url")
    it = pd.concat([tag(rv, pr_user).assign(source="review"), tag(cm, pr_user).assign(source="comment"),
                    tag(rc, pr_user).assign(source="inline")], ignore_index=True)
    del rv, cm, rc
    it["third"] = ~it.self & ~it.addressed
    it["text"] = it.source != "review"
    it["nonempty"] = it.body.fillna("").str.strip().str.len() > 0
    it = it[["pr_id", "self", "third", "text", "nonempty", "failflag", "state"]]
    idx = pd.Index(ids)
    out = {}
    for v, sel in [("any", np.ones(len(it), bool)), ("other", ~it.self.values), ("third", it.third.values)]:
        S = it[sel]
        fb = idx.isin(S.pr_id.values)
        tx = idx.isin(S[S.text].pr_id.values)
        nrev = S[~S.text].groupby("pr_id").size().reindex(idx, fill_value=0).values
        napp = S[~S.text & (S.state == "APPROVED")].groupby("pr_id").size().reindex(idx, fill_value=0).values
        out[v] = {"fb": fb, "fail": idx.isin(S[S.failflag].pr_id.values) & fb, "text": tx,
                  "nonempty": idx.isin(S[S.nonempty].pr_id.values), "approval_only": fb & ~tx & (nrev == napp)}
    return out


# ------------------------------------------------------------------ E5, verbatim ---------------------------------------
def e5_rerun(D):
    """autonomy_limits.py's main block (same thresholds, seeds, draws and bootstrap) on a label frame; returns its JSON"""
    T = D[D.created_t >= CUTOFF].copy()
    rng = np.random.default_rng(5)
    res = {"n_test_prs": int(len(T)), "n_test_with_feedback": int(T.has_human_feedback.sum()),
           "test_fail_rate_given_feedback": round(float(T[T.has_human_feedback].fail.mean()), 4),
           "test_merge_rate": round(float(T.merged.mean()), 4), "policies": []}
    for k in [5, 10, 20]:
        elig = (T.dep_fb >= k)
        for cov in [0.1, 0.2, 0.3, 0.4]:
            n_take = int(round(cov * len(T)))
            cand = T[elig].sort_values("dep_risk", kind="stable")
            if len(cand) < n_take:
                continue
            mask = T.index.isin(cand.index[:n_take])
            r = {"signal": "deployment record", "min_prior_prs_with_feedback": k, "target_coverage": cov}
            r.update(lane_stats(T, pd.Series(mask, index=T.index)))
            res["policies"].append(r)
    for cov in [0.1, 0.2, 0.3, 0.4]:
        n_take = int(round(cov * len(T)))
        cand = T.sort_values("agt_risk", kind="stable")
        mask = pd.Series(T.index.isin(cand.index[:n_take]), index=T.index)
        r = {"signal": "product record", "target_coverage": cov}; r.update(lane_stats(T, mask)); res["policies"].append(r)
        assured = T[T.c_assure].index.values
        pick = rng.choice(assured, min(n_take, len(assured)), replace=False)
        mask = pd.Series(T.index.isin(pick), index=T.index)
        r = {"signal": "agent's own claim (tests pass / verified)", "target_coverage": cov}; r.update(lane_stats(T, mask)); res["policies"].append(r)
        pick = rng.choice(T.index.values, n_take, replace=False)
        mask = pd.Series(T.index.isin(pick), index=T.index)
        r = {"signal": "random", "target_coverage": cov}; r.update(lane_stats(T, mask)); res["policies"].append(r)
    TF = T[T.has_human_feedback].copy()
    sens = []
    for cov in [0.1, 0.2, 0.3]:
        n_take = int(round(cov * len(TF)))
        for name, cand in [("deployment record (>=5 prior with feedback)", TF[TF.dep_fb >= 5].sort_values("dep_risk", kind="stable")),
                           ("product record", TF.sort_values("agt_risk", kind="stable"))]:
            if len(cand) < n_take:
                continue
            mask = pd.Series(TF.index.isin(cand.index[:n_take]), index=TF.index)
            r = {"signal": name, "target_coverage": cov}; r.update(lane_stats(TF, mask)); sens.append(r)
        assured = TF[TF.c_assure].index.values
        mask = pd.Series(TF.index.isin(rng.choice(assured, min(n_take, len(assured)), replace=False)), index=TF.index)
        r = {"signal": "agent's own claim", "target_coverage": cov}; r.update(lane_stats(TF, mask)); sens.append(r)
    res["sensitivity_feedback_prs_only"] = sens
    k5 = [p for p in res["policies"] if p["signal"] == "deployment record" and p.get("min_prior_prs_with_feedback") == 5 and p["target_coverage"] == 0.2]
    cand = T[T.dep_fb >= 5].sort_values("dep_risk", kind="stable")
    T["lane"] = T.index.isin(cand.index[:int(round(0.2 * len(T)))])
    if k5:     # same per-repository sums (repositories in sorted order) and the same weights as the original
        code, _ = pd.factorize(T.repo_url, sort=True)
        G = int(code.max()) + 1
        ft_fail = np.bincount(code, weights=(T.fail.values & T.lane.values).astype(float), minlength=G)
        all_fail = np.bincount(code, weights=T.fail.values.astype(float), minlength=G)
        W = np.random.default_rng(0).multinomial(G, np.ones(G) / G, size=2000)
        share = (W @ ft_fail) / (W @ all_fail)
        k5[0]["share_of_failures_ci95_repo_cluster"] = [round(float(np.percentile(share, 2.5)), 4), round(float(np.percentile(share, 97.5)), 4)]
        del W
    ctrl, rng2 = [], np.random.default_rng(11)
    for k in [5, 10, 20]:
        pool = T[T.dep_fb >= k]
        for cov in [0.1, 0.2, 0.3]:
            n_take = int(round(cov * len(T)))
            if n_take > len(pool):
                continue
            mask = pd.Series(T.index.isin(rng2.choice(pool.index.values, n_take, replace=False)), index=T.index)
            r = {"signal": "random lane inside the eligible pool (history, no record content)", "min_prior_prs_with_feedback": k,
                 "target_coverage": cov, "pool_share_of_test": round(len(pool) / len(T), 4)}
            r.update(lane_stats(T, mask)); ctrl.append(r)
    res["control_history_without_record"] = ctrl
    poolf, poolm = T[(T.dep_fb >= 5) & T.has_human_feedback], T[T.dep_fb >= 5]
    res["within_pool_auc"] = {"fail_by_dep_risk": round(float(roc_auc_score(poolf.fail, poolf.dep_risk)), 4), "n_fail_eval": int(len(poolf)),
                              "merge_by_neg_dep_risk": round(float(roc_auc_score(poolm.merged, -poolm.dep_risk)), 4), "n_merge_eval": int(len(poolm))}
    L = T[T.lane]
    top = L.groupby("repo_url").size().sort_values(ascending=False)
    res["lane_composition_k5_20pct"] = {"repos": int(L.repo_url.nunique()), "deployments": int(L.groupby(["agent", "repo_url"]).ngroups),
                                        "agents": int(L.agent.nunique()), "top1_repo_share": round(float(top.iloc[0] / len(L)), 4),
                                        "top10_repo_share": round(float(top.iloc[:10].sum() / len(L)), 4),
                                        "agent_mix_lane": L.agent.value_counts(normalize=True).round(3).to_dict(),
                                        "agent_mix_all": T.agent.value_counts(normalize=True).round(3).to_dict()}
    return res


def compare_json(a, b, path="", out=None):
    """numeric and string leaves of two JSON trees: count, max absolute difference, mismatches"""
    if out is None:
        out = {"n_numbers_compared": 0, "n_strings_compared": 0, "max_abs_diff": 0.0, "mismatches": []}
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out["mismatches"].append({"path": f"{path}/{k}", "issue": "key missing on one side"})
            else:
                compare_json(a[k], b[k], f"{path}/{k}", out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out["mismatches"].append({"path": path, "issue": f"length {len(a)} vs {len(b)}"})
        for i, (x, y) in enumerate(zip(a, b)):
            compare_json(x, y, f"{path}[{i}]", out)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
        out["n_numbers_compared"] += 1
        d = abs(float(a) - float(b))
        out["max_abs_diff"] = max(out["max_abs_diff"], d)
        if d > 1e-12:
            out["mismatches"].append({"path": path, "rerun": a, "json": b})
    else:
        out["n_strings_compared"] += 1
        if a != b:
            out["mismatches"].append({"path": path, "rerun": a, "json": b})
    return out


# ------------------------------------------------------------------ test-period context --------------------------------
def make_base(T):
    """cluster codes and bootstrap weights for the test period (identical rows for every label)"""
    rcode, _ = pd.factorize(T.repo_url, sort=True)
    G = int(rcode.max()) + 1
    dcode, du = pd.factorize(T.agent + "|" + T.repo_url, sort=True)
    d2r = np.zeros(len(du), int)
    d2r[dcode] = rcode
    ocode, _ = pd.factorize(T.owner, sort=True)
    Go = int(ocode.max()) + 1
    o = pd.DataFrame({"o": ocode, "d": dcode, "r": rcode, "a": T.agent.values})
    g = o.groupby("o")
    W = np.random.default_rng(SEED_REPO).multinomial(G, np.ones(G) / G, size=B).astype(float)
    Wo = np.random.default_rng(SEED_OWNER).multinomial(Go, np.ones(Go) / Go, size=B).astype(float)
    return {"rcode": rcode, "G": G, "dcode": dcode, "Gd": len(du), "d2r": d2r, "ocode": ocode, "Go": Go, "W": W, "Wo": Wo,
            "owner_n_dep": g.d.nunique().reindex(range(Go)).values, "owner_n_repo": g.r.nunique().reindex(range(Go)).values,
            "owner_n_agent": g.a.nunique().reindex(range(Go)).values}


class Ctx:
    """test-period arrays for one label, with repository / deployment / owner codes and bootstrap weights"""

    def __init__(self, D, base):
        T = D[D.created_t >= CUTOFF]
        self.T, self.N = T, len(T)
        self.fb = T.has_human_feedback.values.astype(bool)
        self.fail = T.fail.values.astype(bool)
        self.merged = T.merged.values.astype(bool)
        self.all = np.ones(self.N, bool)
        self.tot_fail = int(self.fail.sum())
        for k, v in base.items():
            setattr(self, k, v)

    def col(self, name):
        return self.T[name].values

    def _sum(self, codes, n, m, w):
        m = np.asarray(m, bool)
        return np.bincount(codes[m], weights=None if w is None else np.asarray(w, float)[m], minlength=n).astype(float)

    def rs(self, m, w=None):      # per repository
        return self._sum(self.rcode, self.G, m, w)

    def ds(self, m, w=None):      # per deployment
        return self._sum(self.dcode, self.Gd, m, w)

    def os(self, m, w=None):      # per owner
        return self._sum(self.ocode, self.Go, m, w)


def rank_lane(c, score, elig, n_take):
    """the n_take lowest-score PRs among elig (stable: file order breaks ties, as autonomy_limits.py); None if too few"""
    idx = np.flatnonzero(elig)
    if len(idx) < n_take:
        return None
    m = np.zeros(c.N, bool)
    m[idx[np.argsort(c.col(score)[idx], kind="stable")[:n_take]]] = True
    return m


def lane_metrics(c, m, sub=None, boot=True):
    """lane m inside universe sub (default: all test PRs); repo-cluster bootstrap intervals with the lane held fixed"""
    sub = c.all if sub is None else sub
    rest = sub & ~m
    n, nfb, nf = int(m.sum()), int((m & c.fb).sum()), int((m & c.fail).sum())
    out = {"n": n, "coverage": r4(n / sub.sum()), "n_feedback": nfb, "n_fail": nf, "feedback_rate": r4(nfb / n),
           "fail_rate": r4(div(nf, nfb)), "fail_rate_rest": r4(div((rest & c.fail).sum(), (rest & c.fb).sum())),
           "merge_rate": r4(c.merged[m].mean()), "share_of_failures": r4(div(nf, (sub & c.fail).sum()))}
    if boot:
        WB = c.W @ np.column_stack([c.rs(m & c.fb), c.rs(m & c.fail), c.rs(m), c.rs(m & c.merged), c.rs(sub & c.fail)])
        out["fail_rate_ci95"] = ci(div(WB[:, 1], WB[:, 0]))
        out["merge_rate_ci95"] = ci(div(WB[:, 3], WB[:, 2]))
        out["share_of_failures_ci95"] = ci(div(WB[:, 1], WB[:, 4]))
    return out


def ranked(c, score, elig, n_take, sub=None, boot=True):
    m = rank_lane(c, score, elig, n_take)
    if m is None:
        return None, {"note": "eligible pool smaller than the lane", "pool_size": int(elig.sum()), "lane_size": int(n_take)}
    return m, {"pool_size": int(elig.sum()), "pool_share": r4(elig.sum() / (c.N if sub is None else sub.sum())), **lane_metrics(c, m, sub, boot)}


def random_lane(c, pool, n_take, seed, sub=None, text=None):
    """B uniformly random lanes of n_take PRs from pool, sampled exactly via the multivariate hypergeometric distribution
    of (feedback, failure, merged[, text comment]) counts: expectation and 95% range over the draws"""
    sub = c.all if sub is None else sub
    code = c.fb.astype(int) + 2 * c.fail.astype(int) + 4 * c.merged.astype(int)
    ncat = 8
    if text is not None:
        code, ncat = code + 8 * text.astype(int), 16
    colors = np.bincount(code[pool], minlength=ncat).astype(np.int64)
    n_take = int(min(n_take, pool.sum()))
    Dr = np.random.default_rng(seed).multivariate_hypergeometric(colors, n_take, size=B)
    cat = np.arange(ncat)
    nfb, nf, nm = Dr[:, (cat & 1) > 0].sum(1), Dr[:, (cat & 2) > 0].sum(1), Dr[:, (cat & 4) > 0].sum(1)
    fr, mr, sh = div(nf, nfb), nm / n_take, nf / (sub & c.fail).sum()
    out = {"n": n_take, "coverage": r4(n_take / sub.sum()), "pool_size": int(pool.sum()), "pool_share": r4(pool.sum() / sub.sum()),
           "pool_fail_rate": r4(div((pool & c.fail).sum(), (pool & c.fb).sum())), "pool_merge_rate": r4(c.merged[pool].mean()),
           "fail_rate_expected": r4(np.nanmean(fr)), "fail_rate_range95": ci(fr), "merge_rate_expected": r4(mr.mean()),
           "merge_rate_range95": ci(mr), "share_of_failures_expected": r4(sh.mean()), "share_of_failures_range95": ci(sh),
           "feedback_rate_expected": r4((nfb / n_take).mean()), "n_draws": B}
    if text is not None:
        ntx, ntf = Dr[:, (cat & 8) > 0].sum(1), Dr[:, ((cat & 8) > 0) & ((cat & 2) > 0)].sum(1)
        tf = div(ntf, ntx)
        out["text_comment_fail_rate_expected"], out["text_comment_fail_rate_range95"] = r4(np.nanmean(tf)), ci(tf)
        out["text_comment_rate_expected"] = r4((ntx / n_take).mean())
    return out


def paired(c, ma, mb, kind="fail"):
    """lane a minus lane b with a paired repo-cluster bootstrap: failure rate among feedback PRs, merge rate, or share of
    all failures"""
    if kind == "fail":
        M = np.column_stack([c.rs(ma & c.fb), c.rs(ma & c.fail), c.rs(mb & c.fb), c.rs(mb & c.fail)])
    elif kind == "merge":
        M = np.column_stack([c.rs(ma), c.rs(ma & c.merged), c.rs(mb), c.rs(mb & c.merged)])
    else:
        tf = c.rs(c.fail)
        M = np.column_stack([tf, c.rs(ma & c.fail), tf, c.rs(mb & c.fail)])
    WB = c.W @ M
    d = div(WB[:, 1], WB[:, 0]) - div(WB[:, 3], WB[:, 2])
    s = M.sum(0)
    return {"diff": r4(s[1] / s[0] - s[3] / s[2]), "ci95": ci(d), "p_boot_diff_le_0": r4(np.mean(d <= 0))}


# ------------------------------------------------------------------ within-repository checks ---------------------------
def within_repo(c, m, rows, y):
    """lane vs non-lane rows within repositories: raw rates, repository fixed-effect coefficient (CR1 and repo-cluster
    bootstrap), the same-repository benchmark (non-lane rows of the same repositories, weighted like the lane), and the
    deployment fixed-effect coefficient (lane status varying within a deployment over time)"""
    yv = np.asarray(y, bool).astype(float)
    n_r, L_r, Y_r, LY_r = c.rs(rows), c.rs(rows & m), c.rs(rows, yv), c.rs(rows & m, yv)
    sr = np.where(n_r > 0, n_r, 1)
    Sxx, Sxy = L_r - L_r ** 2 / sr, LY_r - L_r * Y_r / sr
    b = Sxy.sum() / Sxx.sum()
    both = (L_r > 0) & (n_r > L_r)
    G, n = int(both.sum()), float(n_r[both].sum())
    u = (Sxy - b * Sxx)[both]
    se = np.sqrt(G / (G - 1) * (n - 1) / (n - 1 - G) * (u ** 2).sum()) / Sxx.sum()
    WB = c.W @ np.column_stack([Sxy, Sxx])
    q = np.where(both, (Y_r - LY_r) / np.where(both, n_r - L_r, 1), 0.0)
    Lb, LYb = np.where(both, L_r, 0.0), np.where(both, LY_r, 0.0)
    WB2 = c.W @ np.column_stack([Lb, LYb, Lb * q])
    nd, Ld, Yd, LYd = c.ds(rows), c.ds(rows & m), c.ds(rows, yv), c.ds(rows & m, yv)
    sd = np.where(nd > 0, nd, 1)
    Sxx_d, Sxy_d = Ld - Ld ** 2 / sd, LYd - Ld * Yd / sd
    Sxx_dr, Sxy_dr = np.bincount(c.d2r, weights=Sxx_d, minlength=c.G), np.bincount(c.d2r, weights=Sxy_d, minlength=c.G)
    bd = Sxy_d.sum() / Sxx_d.sum()
    Gr, nall, nfe = int((n_r > 0).sum()), float(rows.sum()), int((nd > 0).sum())
    se_d = np.sqrt(Gr / (Gr - 1) * (nall - 1) / (nall - 1 - nfe) * ((Sxy_dr - bd * Sxx_dr) ** 2).sum()) / Sxx_d.sum()
    WB3 = c.W @ np.column_stack([Sxy_dr, Sxx_dr])
    rest_n, rest_y = (rows & ~m).sum(), (rows & ~m & np.asarray(y, bool)).sum()
    return {"raw": {"lane": r4(LY_r.sum() / L_r.sum()), "rest": r4(rest_y / rest_n), "diff": r4(LY_r.sum() / L_r.sum() - rest_y / rest_n)},
            "repos_with_lane_and_nonlane_rows": G, "share_of_lane_rows_in_those_repos": r4(Lb.sum() / L_r.sum()),
            "raw_inside_those_repos": {"lane": r4(LYb.sum() / Lb.sum()),
                                       "rest": r4(np.where(both, Y_r - LY_r, 0).sum() / np.where(both, n_r - L_r, 0).sum())},
            "repo_fixed_effects": {"coef": r4(b), "ci95_repo_bootstrap": ci(div(WB[:, 0], WB[:, 1])),
                                   "ci95_cr1": [r4(b - 1.96 * se), r4(b + 1.96 * se)], "n_rows_identifying": int(n)},
            "same_repo_benchmark": {"lane": r4(LYb.sum() / Lb.sum()), "nonlane_same_repos_weighted_like_lane": r4((Lb * q).sum() / Lb.sum()),
                                    "diff": r4(LYb.sum() / Lb.sum() - (Lb * q).sum() / Lb.sum()),
                                    "diff_ci95": ci(div(WB2[:, 1], WB2[:, 0]) - div(WB2[:, 2], WB2[:, 0]))},
            "deployment_fixed_effects": {"coef": r4(bd), "ci95_repo_bootstrap": ci(div(WB3[:, 0], WB3[:, 1])),
                                         "ci95_cr1": [r4(bd - 1.96 * se_d), r4(bd + 1.96 * se_d)]}}


def decompose(c, m, rows, y):
    """E5_skeptic A4: lane - mean = between repositories + across agents within a repository + within a deployment.
    The three parts are orthogonal, so their contributions (sum of part x outcome / total lane variance) add up exactly to
    the raw lane-minus-rest gap. Coefficients are part-specific slopes; repo-cluster bootstrap for all of them."""
    yv = np.asarray(y, bool).astype(float)
    nd, Ld, Yd, LYd = c.ds(rows), c.ds(rows & m), c.ds(rows, yv), c.ds(rows & m, yv)
    nr, Lr, Yr, LYr = c.rs(rows), c.rs(rows & m), c.rs(rows, yv), c.rs(rows & m, yv)
    sd, sr = np.where(nd > 0, nd, 1), np.where(nr > 0, nr, 1)
    ld, lr = Ld / sd, (Lr / sr)[c.d2r]

    def to_r(a):
        return np.bincount(c.d2r, weights=a, minlength=c.G)
    S_wy, S_ww, S_cy, S_cc = to_r(LYd - ld * Yd), to_r(Ld - ld * Ld), to_r((ld - lr) * Yd), to_r(nd * (ld - lr) ** 2)
    M = np.column_stack([nr, Lr, Yr, LYr, Lr * Yr / sr, Lr ** 2 / sr, S_cy, S_cc, S_wy, S_ww])

    def f(S):
        n, L, Y, LY, LYn, LLn, cy, cc, wy, ww = [S[..., i] for i in range(10)]
        tot = L - L ** 2 / n
        by, bb = LYn - (L / n) * Y, LLn - L ** 2 / n
        return {"gap": LY / L - (Y - LY) / (n - L), "contrib": [by / tot, cy / tot, wy / tot], "var": [bb / tot, cc / tot, ww / tot],
                "coef": [by / bb, cy / cc, wy / ww]}
    p, bs = f(M.sum(0)), f(c.W @ M)
    assert abs(sum(p["var"]) - 1) < 1e-9 and abs(sum(p["contrib"]) - p["gap"]) < 1e-9
    # CR1 (repository clusters) for the two within-repository slopes, as the audit's fixed-effect regression
    has = nr > 0
    Gr, n = int(has.sum()), float(rows.sum())
    bc, bw = S_cy.sum() / S_cc.sum(), S_wy.sum() / S_ww.sum()
    U = np.column_stack([S_cy - bc * S_cc, S_wy - bw * S_ww])[has]
    Dinv = np.diag([1 / S_cc.sum(), 1 / S_ww.sum()])
    se = np.sqrt(np.diag(Gr / (Gr - 1) * (n - 1) / (n - 2 - Gr) * Dinv @ (U.T @ U) @ Dinv))
    out = {"raw_gap": r4(p["gap"]), "raw_gap_ci95": ci(bs["gap"])}
    for i, part in enumerate(["between_repositories", "across_agents_within_repository", "within_deployment"]):
        out[part] = {"share_of_lane_variance": r4(p["var"][i]), "coef": r4(p["coef"][i]), "coef_ci95": ci(bs["coef"][i]),
                     "contribution": r4(p["contrib"][i]), "contribution_ci95": ci(bs["contrib"][i]),
                     "share_of_gap": r4(p["contrib"][i] / p["gap"]), "share_of_gap_ci95": ci(bs["contrib"][i] / bs["gap"])}
    out["across_agents_within_repository"]["coef_ci95_cr1"] = [r4(bc - 1.96 * se[0]), r4(bc + 1.96 * se[0])]
    out["within_deployment"]["coef_ci95_cr1"] = [r4(bw - 1.96 * se[1]), r4(bw + 1.96 * se[1])]
    return out


def drop_top(c, D, lane20, dep_fb, rep_fb, seed):
    """E5_skeptic (b): drop the 1% highest-volume deployments (volume = closed PRs in the whole data) and rebuild"""
    vol = D.groupby("dep_id").size()
    thr = float(vol.quantile(0.99))
    top = vol.index[vol > thr]
    keep = ~c.T.dep_id.isin(list(top)).values
    out = {"volume_threshold_closed_prs": thr, "n_deployments_dropped": int(len(top)), "share_of_test_prs_dropped": r4(1 - keep.mean()),
           "share_of_test_failures_dropped": r4((~keep & c.fail).sum() / c.tot_fail), "share_of_e5_lane_dropped": r4((~keep & lane20).sum() / lane20.sum()),
           "base_fail_rate_after_drop": r4((keep & c.fail).sum() / (keep & c.fb).sum()), "base_merge_rate_after_drop": r4(c.merged[keep].mean()),
           "n_test_prs_after_drop": int(keep.sum())}
    for cov in COVS:
        n_take = int(round(cov * keep.sum()))
        blk = {}
        for k in [5, 10, 20]:
            blk[f"deployment_record_k{k}"] = ranked(c, "dep_risk", keep & (dep_fb >= k), n_take, sub=keep)[1]
        blk["repository_record"] = ranked(c, "rep_risk", keep & (rep_fb >= KMIN), n_take, sub=keep)[1]
        blk["random_eligible_pool"] = random_lane(c, keep & (dep_fb >= KMIN), n_take, seed + int(cov * 100), sub=keep)
        out[f"{cov:.1f}"] = blk
    return out


def equal_weight(c, m):
    """lane vs rest failure rates with each repository weighted equally (and with capped weights)"""
    L, LY, R, RY = c.rs(m & c.fb), c.rs(m & c.fail), c.rs(~m & c.fb), c.rs(~m & c.fail)
    hl, hr = L > 0, R > 0
    lrate, rrate = np.where(hl, LY / np.where(hl, L, 1), 0.0), np.where(hr, RY / np.where(hr, R, 1), 0.0)
    out = {}
    for name, cap in [("equal_weight_per_repository", None), ("weight_capped_at_5_feedback_prs", 5), ("weight_capped_at_20_feedback_prs", 20)]:
        wl = hl.astype(float) if cap is None else np.minimum(L, cap)
        wr = hr.astype(float) if cap is None else np.minimum(R, cap)
        M = np.column_stack([wl * lrate, wl, wr * rrate, wr])
        WB, s = c.W @ M, M.sum(0)
        out[name] = {"lane": r4(s[0] / s[1]), "rest": r4(s[2] / s[3]), "diff": r4(s[0] / s[1] - s[2] / s[3]),
                     "lane_ci95": ci(div(WB[:, 0], WB[:, 1])), "rest_ci95": ci(div(WB[:, 2], WB[:, 3])),
                     "diff_ci95": ci(div(WB[:, 0], WB[:, 1]) - div(WB[:, 2], WB[:, 3]))}
    out["repos_with_lane_feedback_prs"], out["repos_with_rest_feedback_prs"] = int(hl.sum()), int(hr.sum())
    both = hl & hr
    M = np.column_stack([both * (lrate - rrate), both.astype(float)])
    WB = c.W @ M
    out["within_repository_equal_weight"] = {"repos": int(both.sum()), "mean_lane_minus_rest": r4(M[:, 0].sum() / M[:, 1].sum()),
                                             "ci95": ci(div(WB[:, 0], WB[:, 1]))}
    rows = []
    for lo, hi, lab in [(1, 1, "1"), (2, 4, "2-4"), (5, 19, "5-19"), (20, 99, "20-99"), (100, 10 ** 9, "100+")]:
        sl, srr = (L >= lo) & (L <= hi), (R >= lo) & (R <= hi)
        rows.append({"repo_feedback_prs_in_group": lab, "lane_repos": int(sl.sum()), "lane_feedback_prs": int(L[sl].sum()), "lane_fail_rate": r4(div(LY[sl].sum(), L[sl].sum())),
                     "rest_repos": int(srr.sum()), "rest_feedback_prs": int(R[srr].sum()), "rest_fail_rate": r4(div(RY[srr].sum(), R[srr].sum()))})
    out["by_repository_size"] = rows
    return out


def concentration(c, m):
    def conc(codes):
        cnt = np.bincount(codes)
        cnt = np.sort(cnt[cnt > 0])[::-1].astype(float)
        sh = cnt / cnt.sum()
        cum = np.cumsum(sh)
        k1, k5 = int(np.ceil(0.01 * len(cnt))), int(np.ceil(0.05 * len(cnt)))
        return {"units": int(len(cnt)), "effective_number_1_over_hhi": round(float(1 / np.sum(sh ** 2)), 1),
                "units_holding_half": int(np.searchsorted(cum, 0.5) + 1), "top1_share": r4(sh[0]), "top10_share": r4(sh[:10].sum()),
                "top_1pct_units": k1, "top_1pct_share": r4(sh[:k1].sum()), "top_5pct_units": k5, "top_5pct_share": r4(sh[:k5].sum())}
    return {"repositories": conc(c.rcode[m]), "deployments": conc(c.dcode[m]), "owners": conc(c.ocode[m]),
            "repositories_lane_feedback_prs": conc(c.rcode[m & c.fb])}


def censoring(c, m, elig, tf, seed):
    """failure is seen only where humans comment. Approval-only feedback almost never carries a failure report, so compare
    lanes among PRs with a human TEXT comment (issue or inline comment) on this label; also re-weight the lane to the
    eligible pool's approval-only mix"""
    tx, txb, app = tf["text"], tf["nonempty"], tf["approval_only"]
    fb, fail = c.fb, c.fail

    def rate(num, den):
        return r4(div(num.sum(), den.sum()))
    out = {"text_comment_rate_all_prs": {"lane": r4(tx[m].mean()), "rest": r4(tx[~m].mean()), "all": r4(tx.mean())},
           "feedback_rate": {"lane": r4(fb[m].mean()), "rest": r4(fb[~m].mean()), "all": r4(fb.mean())},
           "approval_only_share_of_feedback_prs": {"lane": rate(app & m, fb & m), "rest": rate(app & ~m, fb & ~m), "all": rate(app, fb),
                                                   "eligible_pool": rate(app & elig, fb & elig)},
           "fail_rate_among_approval_only_prs": {"lane": rate(fail & app & m, app & m), "rest": rate(fail & app & ~m, app & ~m)},
           "fail_rate_among_text_comment_prs": {"lane": rate(fail & tx & m, tx & m), "rest": rate(fail & tx & ~m, tx & ~m),
                                                "all": rate(fail & tx, tx), "eligible_pool": rate(fail & tx & elig, tx & elig),
                                                "n_lane_text_comment_prs": int((tx & m).sum())}}
    WB = c.W @ np.column_stack([c.rs(m & tx), c.rs(m & tx & fail), c.rs(tx), c.rs(tx & fail)])
    out["fail_rate_among_text_comment_prs"]["lane_ci95"] = ci(div(WB[:, 1], WB[:, 0]))
    out["fail_rate_among_text_comment_prs"]["lane_minus_all_ci95"] = ci(div(WB[:, 1], WB[:, 0]) - div(WB[:, 3], WB[:, 2]))
    rl = random_lane(c, elig, int(m.sum()), seed, text=tx)
    out["random_lane_in_eligible_pool"] = {k: rl[k] for k in ["text_comment_fail_rate_expected", "text_comment_fail_rate_range95", "text_comment_rate_expected"]}
    s = app[elig & fb].mean()
    lane_app, lane_non = div((fail & app & m).sum(), (app & m).sum()), div((fail & fb & ~app & m).sum(), (fb & ~app & m).sum())
    out["lane_reweighted_to_eligible_pool_approval_only_mix"] = {"lane": r4(s * lane_app + (1 - s) * lane_non),
                                                                 "eligible_pool": rate(fail & elig, fb & elig), "pool_approval_only_share": r4(s)}
    out["fail_rate_among_prs_with_any_nonempty_human_item"] = {"lane": rate(fail & txb & m, txb & m), "rest": rate(fail & txb & ~m, txb & ~m),
                                                               "all": rate(fail & txb, txb), "eligible_pool": rate(fail & txb & elig, txb & elig)}
    return out


# ------------------------------------------------------------------ within-owner lanes ---------------------------------
def owner_lane(c, score, elig, rows, cov=HEAD):
    """each owner's own lane: the round(cov x owner's test PRs) lowest-score eligible PRs of that owner (fewer if its
    eligible pool is smaller)"""
    n_o = np.bincount(c.ocode[rows], minlength=c.Go)
    k_o = np.array([int(round(cov * n)) for n in n_o])
    cand = np.flatnonzero(rows & elig)
    order = cand[np.argsort(c.col(score)[cand], kind="stable")]
    oc = c.ocode[order]
    rk = pd.Series(oc).groupby(oc).cumcount().values
    m = np.zeros(c.N, bool)
    m[order[rk < k_o[oc]]] = True
    return m, k_o


def wmedian_boot(vals, Wsub):
    o = np.argsort(vals)
    cw = np.cumsum(Wsub[:, o], axis=1)
    return vals[o][(cw >= cw[:, -1:] / 2).argmax(axis=1)]


def within_owner(c, rows, dep_fb, rep_fb, seed):
    """the lane one customer (owner) builds from its own PRs; owner-cluster bootstrap"""
    fb_o, fail_o, n_o, mg_o = c.os(rows & c.fb), c.os(rows & c.fail), c.os(rows), c.os(rows & c.merged)
    base_o, mbase_o = div(fail_o, fb_o), div(mg_o, n_o)
    owners = np.flatnonzero(n_o > 0)
    Wo = c.Wo
    WBb = Wo @ np.column_stack([fail_o, fb_o])
    out = {"owners": int(len(owners)), "prs": int(rows.sum()), "feedback_prs": int((rows & c.fb).sum()),
           "base_fail_rate": r4(fail_o.sum() / fb_o.sum()), "base_fail_rate_ci95": ci(div(WBb[:, 0], WBb[:, 1])),
           "base_merge_rate": r4(mg_o.sum() / n_o.sum()), "share_of_all_test_prs": r4(rows.sum() / c.N)}
    code = c.fb.astype(int) + 2 * c.fail.astype(int) + 4 * c.merged.astype(int)
    lanes = {}
    for name, score, el in [("deployment_record", "dep_risk", dep_fb >= KMIN), ("repository_record", "rep_risk", rep_fb >= KMIN)]:
        m, k_o = owner_lane(c, score, el, rows)
        lanes[name] = m
        lfb, lf, ln, lmg = c.os(m & c.fb), c.os(m & c.fail), c.os(m), c.os(m & c.merged)
        bfb = np.where(lfb > 0, lfb * np.nan_to_num(base_o), 0.0)
        bmg = np.where(ln > 0, ln * np.nan_to_num(mbase_o), 0.0)
        M = np.column_stack([lf, lfb, bfb, ln, lmg, bmg, fail_o])
        s, WB = M.sum(0), Wo @ M
        lane, lw = s[0] / s[1], s[2] / s[1]
        lane_b, lw_b = div(WB[:, 0], WB[:, 1]), div(WB[:, 2], WB[:, 1])
        blk = {"target_lane_prs": int(k_o[owners].sum()), "lane_prs": int(m.sum()), "coverage_of_owner_prs": r4(m.sum() / rows.sum()),
               "owners_with_lane_prs": int((ln > 0).sum()), "owners_with_lane_feedback_prs": int((lfb > 0).sum()),
               "lane_fail_rate": r4(lane), "lane_fail_rate_ci95": ci(lane_b),
               "owner_base_fail_rate_weighted_like_lane": r4(lw), "owner_base_ci95": ci(lw_b),
               "ratio_lane_to_owner_base": r4(lane / lw), "ratio_ci95": ci(lane_b / lw_b),
               "diff_lane_minus_owner_base": r4(lane - lw), "diff_ci95": ci(lane_b - lw_b),
               "owner_base_fail_rate_unweighted_same_owners": r4(fail_o[lfb > 0].sum() / fb_o[lfb > 0].sum()),
               "lane_merge_rate": r4(s[4] / s[3]), "owner_base_merge_rate_weighted_like_lane": r4(s[5] / s[3]),
               "share_of_owner_failures_in_lanes": r4(s[0] / s[6]), "share_ci95": ci(div(WB[:, 0], WB[:, 6]))}
        ratio_o = div(div(lf, lfb), base_o)
        for mn in [1, 10, 30]:
            sel = (lfb >= mn) & (fail_o > 0)
            r = ratio_o[sel]
            d = {"owners": int(sel.sum())}
            if sel.sum():
                d.update({"median": r4(np.median(r)), "p25": r4(np.percentile(r, 25)), "p75": r4(np.percentile(r, 75)),
                          "share_below_1": r4(np.mean(r < 1)), "share_zero_lane_failures": r4(np.mean(r == 0))})
                if mn == 10 and sel.sum() >= 5:
                    d["median_ci95_owner_bootstrap"] = ci(wmedian_boot(r, Wo[:, sel]))
            blk[f"per_owner_ratio_min_{mn}_lane_feedback_prs"] = d
        # history without content: a random lane of the same size drawn inside each owner's own eligible pool
        pool = rows & el
        cnt = np.zeros((c.Go, 8), np.int64)
        np.add.at(cnt, (c.ocode[pool], code[pool]), 1)
        rng = np.random.default_rng(seed + (0 if name == "deployment_record" else 1))
        nfb, nf, nb = np.zeros(B), np.zeros(B), np.zeros(B)
        base0 = np.nan_to_num(base_o)     # owners without feedback PRs never contribute feedback PRs to a lane
        for o in np.flatnonzero((k_o > 0) & (cnt.sum(1) > 0)):
            dr = rng.multivariate_hypergeometric(cnt[o], int(min(k_o[o], cnt[o].sum())), size=B)
            a_fb, a_f = dr[:, [1, 3, 5, 7]].sum(1), dr[:, [3, 7]].sum(1)
            nfb += a_fb; nf += a_f; nb += a_fb * base0[o]
        rr = div(nf, nfb)
        blk["random_lane_in_owner_eligible_pool"] = {"fail_rate_expected": r4(np.nanmean(rr)), "fail_rate_range95": ci(rr),
                                                     "ratio_to_owner_base_expected": r4(np.nanmean(rr / div(nb, nfb))),
                                                     "ratio_to_owner_base_range95": ci(rr / div(nb, nfb)),
                                                     "owner_pool_fail_rate": r4(div((pool & c.fail).sum(), (pool & c.fb).sum()))}
        out[name] = blk
    md, mr = lanes["deployment_record"], lanes["repository_record"]
    M = np.column_stack([c.os(md & c.fb), c.os(md & c.fail), c.os(mr & c.fb), c.os(mr & c.fail)])
    WB, s = Wo @ M, M.sum(0)
    out["deployment_minus_repository_lane_fail"] = {"diff": r4(s[1] / s[0] - s[3] / s[2]), "ci95": ci(div(WB[:, 1], WB[:, 0]) - div(WB[:, 3], WB[:, 2])),
                                                    "lane_overlap": r4((md & mr).sum() / md.sum())}
    return out


# ------------------------------------------------------------------ one label ------------------------------------------
def analyze_label(v, D, base, tf, any_masks):
    c = Ctx(D, base)
    dep_fb, rep_fb, ow_fb, cul_fb = c.col("dep_fb"), c.col("rep_fb"), c.col("ow_fb"), c.col("cul_fb")
    elig = dep_fb >= KMIN
    res = {"base": {"n_test_prs": c.N, "n_feedback": int(c.fb.sum()), "feedback_rate": r4(c.fb.mean()), "n_fail": c.tot_fail,
                    "fail_rate_given_feedback": r4(c.tot_fail / c.fb.sum()), "merge_rate": r4(c.merged.mean()),
                    "eligible_pool_dep_fb_ge_5": {"n": int(elig.sum()), "share": r4(elig.mean()),
                                                  "fail_rate": r4((elig & c.fail).sum() / (elig & c.fb).sum()), "merge_rate": r4(c.merged[elig].mean())}}}
    # ---- lanes (1)-(3), (5)-(7)
    lanes, masks = {}, {}
    for cov in COVS:
        n_take = int(round(cov * c.N))
        blk = {}
        for name, score, el in [("deployment_record", "dep_risk", elig), ("repository_record", "rep_risk", rep_fb >= KMIN),
                                ("owner_record", "ow_risk", ow_fb >= KMIN), ("product_record", "agt_risk", c.all)]:
            masks[(cov, name)], blk[name] = ranked(c, score, el, n_take)
        blk["agent_claim_c_assure"] = random_lane(c, c.col("c_assure").astype(bool), n_take, 300 + int(cov * 100))
        blk["random_all_prs"] = random_lane(c, c.all, n_take, 100 + int(cov * 100))
        blk["random_eligible_pool"] = random_lane(c, elig, n_take, 200 + int(cov * 100))
        lanes[f"{cov:.1f}"] = blk
    res["lanes"] = lanes
    md = masks[(HEAD, "deployment_record")]
    # ---- (4) other agents' record in the same repository: multi-agent pool, and new agents in a repository
    P = elig & (cul_fb >= KMIN)
    mp = {"definition": "own deployment and the other agents in the repository each have >= 5 prior PRs with feedback",
          "pool_size": int(P.sum()), "repos": int(len(np.unique(c.rcode[P]))), "pool_fail_rate": r4((P & c.fail).sum() / (P & c.fb).sum()),
          "pool_merge_rate": r4(c.merged[P].mean())}
    for cov in COVS:
        n = int(round(cov * P.sum()))
        blk, pm = {}, {}
        for name, score in [("own_deployment_record", "dep_risk"), ("other_agents_record", "cul_risk"),
                            ("repository_record", "rep_risk"), ("product_record", "agt_risk")]:
            pm[name] = rank_lane(c, score, P, n)
            blk[name] = lane_metrics(c, pm[name], sub=P)
            blk[name]["share_of_all_test_failures"] = r4((pm[name] & c.fail).sum() / c.tot_fail)
        blk["random_in_pool"] = random_lane(c, P, n, 400 + int(cov * 100), sub=P)
        blk["own_minus_other_fail"] = paired(c, pm["own_deployment_record"], pm["other_agents_record"], "fail")
        blk["own_minus_other_merge"] = paired(c, pm["own_deployment_record"], pm["other_agents_record"], "merge")
        blk["other_minus_pool_fail"] = paired(c, pm["other_agents_record"], P, "fail")
        mp[f"{cov:.1f}"] = blk
    res["multi_agent_pool"] = mp
    P2 = (dep_fb < KMIN) & (cul_fb >= KMIN)
    na = {"definition": "own deployment has < 5 prior PRs with feedback; the other agents in the repository have >= 5",
          "pool_size": int(P2.sum()), "repos": int(len(np.unique(c.rcode[P2]))), "pool_fail_rate": r4((P2 & c.fail).sum() / (P2 & c.fb).sum())}
    for cov in COVS:
        n = int(round(cov * P2.sum()))
        m2 = rank_lane(c, "cul_risk", P2, n)
        na[f"{cov:.1f}"] = {"other_agents_record": lane_metrics(c, m2, sub=P2), "random_in_pool": random_lane(c, P2, n, 500 + int(cov * 100), sub=P2),
                            "other_minus_pool_fail": paired(c, m2, P2, "fail")}
    res["new_agent_pool"] = na
    # ---- paired: deployment lane minus repository lane, minus owner lane
    pr = {}
    for cov in COVS:
        a, b, o = masks[(cov, "deployment_record")], masks[(cov, "repository_record")], masks[(cov, "owner_record")]
        if a is None or b is None:
            continue
        blk = {"deployment_minus_repository_fail": paired(c, a, b, "fail"), "deployment_minus_repository_merge": paired(c, a, b, "merge"),
               "deployment_minus_repository_share_of_failures": paired(c, a, b, "share"), "lane_overlap": r4((a & b).sum() / a.sum())}
        if o is not None:
            blk["deployment_minus_owner_fail"] = paired(c, a, o, "fail")
        if cov == HEAD:
            blk["deployment_only_prs"] = lane_metrics(c, a & ~b, boot=False)
            blk["repository_only_prs"] = lane_metrics(c, b & ~a, boot=False)
            blk["deployment_only_minus_repository_only_fail"] = paired(c, a & ~b, b & ~a, "fail")
            blk["corr_dep_risk_rep_risk_in_eligible_pool"] = r4(np.corrcoef(c.col("dep_risk")[elig], c.col("rep_risk")[elig])[0, 1])
            blk["share_of_eligible_prs_with_identical_scores"] = r4(np.mean(c.col("dep_risk")[elig] == c.col("rep_risk")[elig]))
        pr[f"{cov:.1f}"] = blk
    res["paired_record_comparisons"] = pr
    # ---- within repositories (repository and deployment fixed effects)
    wr = {"deployment_lane_failure_feedback_prs": within_repo(c, md, c.fb, c.fail),
          "deployment_lane_failure_eligible_pool_feedback_prs": within_repo(c, md, c.fb & elig, c.fail),
          "deployment_lane_merge_all_prs": within_repo(c, md, c.all, c.merged)}
    if masks[(HEAD, "repository_record")] is not None:
        wr["repository_lane_failure_feedback_prs"] = within_repo(c, masks[(HEAD, "repository_record")], c.fb, c.fail)
    wr["deployment_lane_repo_fe_coef_by_coverage"] = {f"{cov:.1f}": within_repo(c, masks[(cov, "deployment_record")], c.fb, c.fail)["repo_fixed_effects"]
                                                     for cov in COVS if masks[(cov, "deployment_record")] is not None}
    res["within_repository"] = wr
    res["decomposition_of_lane_gap"] = {"failure_feedback_prs": decompose(c, md, c.fb, c.fail), "merge_all_prs": decompose(c, md, c.all, c.merged)}
    res["drop_top1pct_volume_deployments"] = drop_top(c, D, md, dep_fb, rep_fb, 600)
    res["equal_repository_weight"] = equal_weight(c, md)
    res["concentration"] = {"deployment_lane": concentration(c, md)}
    if masks[(HEAD, "repository_record")] is not None:
        res["concentration"]["repository_lane"] = concentration(c, masks[(HEAD, "repository_record")])
    res["censoring_text_comments"] = censoring(c, md, elig, tf, 700)
    # ---- within-owner lanes (what a single customer sees)
    sets = {"owners_with_2plus_deployments": c.owner_n_dep >= 2,
            "fleet_like_owners_2plus_products_5plus_repos": (c.owner_n_agent >= 2) & (c.owner_n_repo >= 5),
            "owners_with_2plus_deployments_in_1_repo": (c.owner_n_dep >= 2) & (c.owner_n_repo == 1),
            "owners_with_2plus_deployments_in_2plus_repos": (c.owner_n_dep >= 2) & (c.owner_n_repo >= 2)}
    res["within_owner"] = {"definition": "owner sets use test-period PRs; each owner's lane = round(20% x its test PRs) of its own PRs "
                                         "with the lowest risk among its eligible PRs (record >= 5 prior PRs with feedback)",
                           **{k: within_owner(c, s[c.ocode], dep_fb, rep_fb, 800 + 10 * i) for i, (k, s) in enumerate(sets.items())}}
    # ---- the E5 lane built on the 'any' records, scored on this label (separates outcome change from record rebuild)
    if v == "any":
        any_masks.update({k: masks[(k, "deployment_record")] for k in COVS})
    else:
        res["e5_lane_from_any_records_scored_on_this_label"] = {f"{k:.1f}": lane_metrics(c, any_masks[k]) for k in COVS}
    return res


# ------------------------------------------------------------------ reporting ------------------------------------------
def get(d, path):
    for k in path.split("/"):
        d = d[int(k)] if isinstance(d, list) else d[k]
    return d


AUDIT = [  # (quantity, value reported in the audit, path in this label's results, source); 'any' label
    ("random 20% lane, expected failure rate", 0.0992, "lanes/0.2/random_all_prs/fail_rate_expected", "E5_replication"),
    ("random lane in eligible pool, expected failure rate", 0.1044, "lanes/0.2/random_eligible_pool/fail_rate_expected", "E5_replication"),
    ("random lane in eligible pool, expected share of failures", 0.244, "lanes/0.2/random_eligible_pool/share_of_failures_expected", "E5_replication"),
    ("claim lane, expected failure rate", 0.1279, "lanes/0.2/agent_claim_c_assure/fail_rate_expected", "E5_replication"),
    ("claim lane, expected share of failures", 0.282, "lanes/0.2/agent_claim_c_assure/share_of_failures_expected", "E5_replication"),
    ("repository lane failure rate", 0.0420, "lanes/0.2/repository_record/fail_rate", "E5_skeptic A1"),
    ("repository lane merge rate", 0.871, "lanes/0.2/repository_record/merge_rate", "E5_skeptic A1"),
    ("repository lane share of failures", 0.0894, "lanes/0.2/repository_record/share_of_failures", "E5_skeptic A1"),
    ("owner lane failure rate", 0.0443, "lanes/0.2/owner_record/fail_rate", "E5_skeptic A1"),
    ("owner lane share of failures", 0.0889, "lanes/0.2/owner_record/share_of_failures", "E5_skeptic A1"),
    ("deployment minus repository lane failure", -0.0002, "paired_record_comparisons/0.2/deployment_minus_repository_fail/diff", "E5_skeptic A1"),
    ("deployment minus owner lane failure", -0.0025, "paired_record_comparisons/0.2/deployment_minus_owner_fail/diff", "E5_skeptic A1"),
    ("deployment minus repository lane merge", 0.0038, "paired_record_comparisons/0.2/deployment_minus_repository_merge/diff", "E5_skeptic A1"),
    ("lane overlap, deployment vs repository", 0.886, "paired_record_comparisons/0.2/lane_overlap", "E5_skeptic A1"),
    ("multi-agent pool size", 51768, "multi_agent_pool/pool_size", "E5_skeptic A2"),
    ("multi-agent pool repositories", 540, "multi_agent_pool/repos", "E5_skeptic A2"),
    ("multi-agent pool failure rate", 0.0918, "multi_agent_pool/pool_fail_rate", "E5_skeptic A2"),
    ("multi-agent pool, own record lane failure", 0.0418, "multi_agent_pool/0.2/own_deployment_record/fail_rate", "E5_skeptic A2"),
    ("multi-agent pool, other agents' record lane failure", 0.0376, "multi_agent_pool/0.2/other_agents_record/fail_rate", "E5_skeptic A2"),
    ("multi-agent pool, own record lane merge", 0.901, "multi_agent_pool/0.2/own_deployment_record/merge_rate", "E5_skeptic A2"),
    ("multi-agent pool, other agents' record lane merge", 0.792, "multi_agent_pool/0.2/other_agents_record/merge_rate", "E5_skeptic A2"),
    ("multi-agent pool, product record lane failure", 0.1083, "multi_agent_pool/0.2/product_record/fail_rate", "E5_replication"),
    ("new agents: other agents' record lane failure", 0.0665, "new_agent_pool/0.2/other_agents_record/fail_rate", "E5_skeptic A6"),
    ("new agents: pool failure rate", 0.0842, "new_agent_pool/pool_fail_rate", "E5_skeptic A6"),
    ("within repo: repositories with lane and non-lane feedback PRs", 1386, "within_repository/deployment_lane_failure_feedback_prs/repos_with_lane_and_nonlane_rows", "E5_skeptic A3"),
    ("within repo: share of lane feedback PRs in those repositories", 0.914, "within_repository/deployment_lane_failure_feedback_prs/share_of_lane_rows_in_those_repos", "E5_skeptic A3"),
    ("within repo: raw lane failure inside those repositories", 0.0429, "within_repository/deployment_lane_failure_feedback_prs/raw_inside_those_repos/lane", "E5_skeptic A3"),
    ("within repo: raw rest failure inside those repositories", 0.0960, "within_repository/deployment_lane_failure_feedback_prs/raw_inside_those_repos/rest", "E5_skeptic A3"),
    ("within repo: repository fixed-effect coefficient", 0.0092, "within_repository/deployment_lane_failure_feedback_prs/repo_fixed_effects/coef", "E5_skeptic A3"),
    ("within repo: same-repository benchmark", 0.0389, "within_repository/deployment_lane_failure_feedback_prs/same_repo_benchmark/nonlane_same_repos_weighted_like_lane", "E5_skeptic A3"),
    ("within repo: eligible pool, repository fixed effects", 0.0070, "within_repository/deployment_lane_failure_eligible_pool_feedback_prs/repo_fixed_effects/coef", "E5_skeptic A3"),
    ("within repo: deployment fixed effects", 0.0220, "within_repository/deployment_lane_failure_feedback_prs/deployment_fixed_effects/coef", "E5_skeptic A3"),
    ("within repo: merge, repository fixed effects", 0.0262, "within_repository/deployment_lane_merge_all_prs/repo_fixed_effects/coef", "E5_skeptic A3"),
    ("within repo: merge, deployment fixed effects", -0.0096, "within_repository/deployment_lane_merge_all_prs/deployment_fixed_effects/coef", "E5_skeptic A3"),
    ("decomposition: raw failure gap", -0.0741, "decomposition_of_lane_gap/failure_feedback_prs/raw_gap", "E5_skeptic A4"),
    ("decomposition: between-repository share of gap", 1.05, "decomposition_of_lane_gap/failure_feedback_prs/between_repositories/share_of_gap", "E5_skeptic A4"),
    ("decomposition: across-agents share of gap", 0.05, "decomposition_of_lane_gap/failure_feedback_prs/across_agents_within_repository/share_of_gap", "E5_skeptic A4"),
    ("decomposition: within-deployment share of gap", -0.10, "decomposition_of_lane_gap/failure_feedback_prs/within_deployment/share_of_gap", "E5_skeptic A4"),
    ("decomposition: across-agents coefficient", -0.084, "decomposition_of_lane_gap/failure_feedback_prs/across_agents_within_repository/coef", "E5_skeptic A4"),
    ("decomposition: within-deployment coefficient", 0.022, "decomposition_of_lane_gap/failure_feedback_prs/within_deployment/coef", "E5_skeptic A4"),
    ("decomposition: merge gap", 0.162, "decomposition_of_lane_gap/merge_all_prs/raw_gap", "E5_skeptic A4"),
    ("decomposition: merge between-repository share", 0.93, "decomposition_of_lane_gap/merge_all_prs/between_repositories/share_of_gap", "E5_skeptic A4"),
    ("top-1% drop: deployments dropped", 281, "drop_top1pct_volume_deployments/n_deployments_dropped", "E5_skeptic b"),
    ("top-1% drop: share of the E5 lane dropped", 0.542, "drop_top1pct_volume_deployments/share_of_e5_lane_dropped", "E5_skeptic b"),
    ("top-1% drop: base failure rate", 0.0916, "drop_top1pct_volume_deployments/base_fail_rate_after_drop", "E5_skeptic b"),
    ("top-1% drop: lane failure, 10%", 0.0380, "drop_top1pct_volume_deployments/0.1/deployment_record_k5/fail_rate", "E5_skeptic b"),
    ("top-1% drop: lane failure, 20%", 0.0491, "drop_top1pct_volume_deployments/0.2/deployment_record_k5/fail_rate", "E5_skeptic b"),
    ("top-1% drop: lane failure, 30%", 0.0656, "drop_top1pct_volume_deployments/0.3/deployment_record_k5/fail_rate", "E5_skeptic b"),
    ("top-1% drop: lane share of failures, 20%", 0.141, "drop_top1pct_volume_deployments/0.2/deployment_record_k5/share_of_failures", "E5_skeptic b"),
    ("top-1% drop: repository lane failure, 20%", 0.0490, "drop_top1pct_volume_deployments/0.2/repository_record/fail_rate", "E5_skeptic b"),
    ("equal repository weight: lane", 0.0818, "equal_repository_weight/equal_weight_per_repository/lane", "E5_skeptic b"),
    ("equal repository weight: rest", 0.0813, "equal_repository_weight/equal_weight_per_repository/rest", "E5_skeptic b"),
    ("weight capped at 20: lane", 0.0498, "equal_repository_weight/weight_capped_at_20_feedback_prs/lane", "E5_skeptic b"),
    ("weight capped at 20: rest", 0.0974, "equal_repository_weight/weight_capped_at_20_feedback_prs/rest", "E5_skeptic b"),
    ("concentration: lane repositories", 1559, "concentration/deployment_lane/repositories/units", "E5_skeptic b"),
    ("concentration: effective number of repositories", 128, "concentration/deployment_lane/repositories/effective_number_1_over_hhi", "E5_skeptic b"),
    ("concentration: top 5% of repositories, share", 0.501, "concentration/deployment_lane/repositories/top_5pct_share", "E5_skeptic b"),
    ("concentration: deployments holding half the lane", 87, "concentration/deployment_lane/deployments/units_holding_half", "E5_replication"),
    ("concentration: effective number of deployments", 145, "concentration/deployment_lane/deployments/effective_number_1_over_hhi", "E5_skeptic b"),
    ("concentration: top 10 repositories, share", 0.1919, "concentration/deployment_lane/repositories/top10_share", "autonomy_limits.json"),
    ("censoring: lane failure among text-comment PRs", 0.0721, "censoring_text_comments/fail_rate_among_text_comment_prs/lane", "E5_replication"),
    ("censoring: all PRs, failure among text-comment PRs", 0.1360, "censoring_text_comments/fail_rate_among_text_comment_prs/all", "E5_replication"),
    ("censoring: lane text-comment rate", 0.289, "censoring_text_comments/text_comment_rate_all_prs/lane", "E5_replication"),
    ("censoring: rest text-comment rate", 0.354, "censoring_text_comments/text_comment_rate_all_prs/rest", "E5_replication"),
    ("censoring: lane approval-only share of feedback PRs", 0.357, "censoring_text_comments/approval_only_share_of_feedback_prs/lane", "E5_replication"),
    ("censoring: all approval-only share of feedback PRs", 0.234, "censoring_text_comments/approval_only_share_of_feedback_prs/all", "E5_replication"),
    ("censoring: lane re-weighted to pool approval-only mix", 0.0489, "censoring_text_comments/lane_reweighted_to_eligible_pool_approval_only_mix/lane", "E5_replication"),
]
AUDIT_OTHER = [  # 'other' label: the replication audit rebuilt record and outcome on non-self feedback (e5_other_authored)
    ("deployment lane failure, record and outcome on 'other'", 0.0342, "lanes/0.2/deployment_record/fail_rate", "E5_replication"),
    ("eligible pool failure, 'other'", 0.0814, "base/eligible_pool_dep_fb_ge_5/fail_rate", "E5_replication"),
    ("deployment lane share of failures, 'other'", 0.120, "lanes/0.2/deployment_record/share_of_failures", "E5_replication"),
    ("E5 lane ('any' records) scored on 'other'", 0.0321, "e5_lane_from_any_records_scored_on_this_label/0.2/fail_rate", "E5_replication / E5_skeptic d"),
]


def crosscheck(L, table):
    """recomputed value vs the figure an audit reported. 'agrees' = equal at the audit's reported precision: within half a
    unit of the audit figure's last digit, plus 0.00005 for the 4-decimal rounding of the recomputed value"""
    rows = []
    for q, a, path, src in table:
        try:
            x = get(L, path)
        except (KeyError, IndexError, TypeError):
            x = None
        s = repr(a)
        tol = 0.5 * 10.0 ** -(len(s.split(".")[1]) if "." in s else 0) + 5e-5 + 1e-12
        num = isinstance(x, (int, float))
        rows.append({"quantity": q, "audit_value": a, "recomputed": x, "abs_diff": r4(abs(x - a)) if num else None,
                     "agrees_at_audit_precision": bool(num and abs(x - a) <= tol), "source": src})
    return {"n_rows": len(rows), "n_agree_at_audit_precision": sum(r["agrees_at_audit_precision"] for r in rows),
            "not_agreeing": [r["quantity"] for r in rows if not r["agrees_at_audit_precision"]], "rows": rows}


def headline(L):
    g = lambda p: get(L, p)  # noqa: E731
    l20 = "lanes/0.2/"
    h = {"base_fail_rate_given_feedback": g("base/fail_rate_given_feedback"), "base_merge_rate": g("base/merge_rate"),
         "eligible_pool_fail_rate": g("base/eligible_pool_dep_fb_ge_5/fail_rate")}
    for k in ["deployment_record", "repository_record", "owner_record", "product_record"]:
        d = g(l20 + k)
        h[k] = {"fail_rate": d.get("fail_rate"), "fail_rate_ci95": d.get("fail_rate_ci95"), "merge_rate": d.get("merge_rate"),
                "share_of_failures": d.get("share_of_failures"), "share_of_failures_ci95": d.get("share_of_failures_ci95")}
    for k in ["agent_claim_c_assure", "random_all_prs", "random_eligible_pool"]:
        d = g(l20 + k)
        h[k] = {"fail_rate_expected": d["fail_rate_expected"], "fail_rate_range95": d["fail_rate_range95"], "merge_rate_expected": d["merge_rate_expected"],
                "share_of_failures_expected": d["share_of_failures_expected"], "share_of_failures_range95": d["share_of_failures_range95"]}
    h["deployment_record_fail_rate_by_coverage"] = {k: g(f"lanes/{k}/deployment_record").get("fail_rate") for k in ["0.1", "0.2", "0.3"]}
    h["repository_record_fail_rate_by_coverage"] = {k: g(f"lanes/{k}/repository_record").get("fail_rate") for k in ["0.1", "0.2", "0.3"]}
    h["multi_agent_pool_20pct"] = {"pool_fail_rate": g("multi_agent_pool/pool_fail_rate"),
                                   "own_record": g("multi_agent_pool/0.2/own_deployment_record/fail_rate"),
                                   "other_agents_record": g("multi_agent_pool/0.2/other_agents_record/fail_rate"),
                                   "random_expected": g("multi_agent_pool/0.2/random_in_pool/fail_rate_expected"),
                                   "own_minus_other_fail": g("multi_agent_pool/0.2/own_minus_other_fail"),
                                   "own_minus_other_merge": g("multi_agent_pool/0.2/own_minus_other_merge")}
    h["new_agent_pool_20pct"] = {"pool_fail_rate": g("new_agent_pool/pool_fail_rate"), "other_agents_record": g("new_agent_pool/0.2/other_agents_record/fail_rate"),
                                 "other_minus_pool": g("new_agent_pool/0.2/other_minus_pool_fail")}
    h["deployment_minus_repository_fail_20pct"] = g("paired_record_comparisons/0.2/deployment_minus_repository_fail")
    h["within_repository_fe_coef"] = g("within_repository/deployment_lane_failure_feedback_prs/repo_fixed_effects")
    h["same_repo_benchmark"] = g("within_repository/deployment_lane_failure_feedback_prs/same_repo_benchmark")
    dec = g("decomposition_of_lane_gap/failure_feedback_prs")
    h["decomposition_failure_gap"] = {"raw_gap": dec["raw_gap"], **{k: {"share_of_gap": dec[k]["share_of_gap"], "share_of_gap_ci95": dec[k]["share_of_gap_ci95"]}
                                                                    for k in ["between_repositories", "across_agents_within_repository", "within_deployment"]}}
    dt = g("drop_top1pct_volume_deployments")
    h["drop_top1pct"] = {"base_fail_rate": dt["base_fail_rate_after_drop"], "lane_fail_rate_20pct": dt["0.2"]["deployment_record_k5"].get("fail_rate"),
                         "lane_fail_rate_ci95": dt["0.2"]["deployment_record_k5"].get("fail_rate_ci95"),
                         "random_pool_expected": dt["0.2"]["random_eligible_pool"]["fail_rate_expected"]}
    h["equal_repository_weight"] = g("equal_repository_weight/equal_weight_per_repository")
    h["concentration"] = {"repos": g("concentration/deployment_lane/repositories/units"),
                          "effective_repos": g("concentration/deployment_lane/repositories/effective_number_1_over_hhi"),
                          "repos_holding_half": g("concentration/deployment_lane/repositories/units_holding_half")}
    cz = g("censoring_text_comments")
    h["censoring_text_comment_prs"] = {"lane": cz["fail_rate_among_text_comment_prs"]["lane"], "lane_ci95": cz["fail_rate_among_text_comment_prs"]["lane_ci95"],
                                       "all": cz["fail_rate_among_text_comment_prs"]["all"],
                                       "random_pool_expected": cz["random_lane_in_eligible_pool"]["text_comment_fail_rate_expected"]}
    for s in ["owners_with_2plus_deployments", "fleet_like_owners_2plus_products_5plus_repos",
              "owners_with_2plus_deployments_in_1_repo", "owners_with_2plus_deployments_in_2plus_repos"]:
        w = g(f"within_owner/{s}")
        h[f"within_owner_{s}"] = {"owners": w["owners"]}
        for k in ["deployment_record", "repository_record"]:
            b = w[k]
            h[f"within_owner_{s}"][k] = {"lane": b["lane_fail_rate"], "owner_base": b["owner_base_fail_rate_weighted_like_lane"],
                                         "ratio": b["ratio_lane_to_owner_base"], "ratio_ci95": b["ratio_ci95"],
                                         "median_owner_ratio_min10": b["per_owner_ratio_min_10_lane_feedback_prs"].get("median"),
                                         "owners_min10": b["per_owner_ratio_min_10_lane_feedback_prs"]["owners"],
                                         "random_in_owner_pool_ratio_expected": b["random_lane_in_owner_eligible_pool"]["ratio_to_owner_base_expected"]}
    return h


# ------------------------------------------------------------------ main -----------------------------------------------
if __name__ == "__main__":
    X = load()
    log("loaded", X.shape)
    Tany = X[X.created_t >= CUTOFF]
    base = make_base(Tany)
    log("bootstrap weights ready: repos", base["G"], "owners", base["Go"], "deployments", base["Gd"])
    tflags = text_flags(Tany.id.values)
    consistency = {}
    for v in LABELS:
        consistency[f"fb_{v}_rebuilt_equals_clean_labels"] = float((tflags[v]["fb"] == Tany[f"fb_{v}"].values).mean())
        consistency[f"fail_{v}_rebuilt_equals_clean_labels"] = float((tflags[v]["fail"] == Tany[f"fail_{v}"].values).mean())
    consistency["text_any_equals_e4_comment_counts"] = float((tflags["any"]["text"] == ((Tany.n_hcomments + Tany.n_hinline) > 0).values).mean())
    app_e4 = (Tany.has_human_feedback & (Tany.n_hcomments == 0) & (Tany.n_hinline == 0) & (Tany.n_approved == Tany.n_hreviews)).values
    consistency["approval_only_any_equals_e4_counts"] = float((tflags["any"]["approval_only"] == app_e4).mean())
    log("text flags ready", consistency)
    gc.collect()
    e5_json = json.load(open(os.path.join(OUT, "autonomy_limits.json")))
    res = {"description": __doc__.strip(),
           "config": {"labels": LABELS, "coverages": COVS, "headline_coverage": HEAD, "min_prior_feedback_prs": KMIN, "pseudo_count_A": A,
                      "risk": "smoothed failure rate - 0.5 x smoothed merge rate", "test_period": "created on/after 2025-10-01 UTC",
                      "bootstrap_replicates": B, "seed_repo_clusters": SEED_REPO, "seed_owner_clusters": SEED_OWNER,
                      "random_lane_draws": B, "random_lane_seeds": "fixed per comparator and coverage (100-800 + 100 x coverage)"},
           "reproduction": {"item_rebuild_consistency_test_period": consistency}, "labels": {}}
    checks, any_masks = {}, {}
    for v in LABELS:
        D, gm, gf = label_frame(X, v, checks)
        log(f"[{v}] records rebuilt; global merge {gm:.4f} fail {gf:.4f}")
        rerun = jsonable(e5_rerun(D))
        if v == "any":
            res["reproduction"]["e5_rerun_vs_autonomy_limits_json"] = compare_json(rerun, e5_json)
            log("[any] E5 rerun vs autonomy_limits.json:", {k: res["reproduction"]["e5_rerun_vs_autonomy_limits_json"][k]
                                                             for k in ["n_numbers_compared", "max_abs_diff"]})
        lab = {"smoothing_global_rates_all_closed_prs": {"merge": r4(gm), "fail_given_feedback": r4(gf)}, "e5_rerun": rerun}
        lab.update(analyze_label(v, D, base, tflags[v], any_masks))
        res["labels"][v] = jsonable(lab)
        log(f"[{v}] done: lane 20% fail {lab['lanes']['0.2']['deployment_record'].get('fail_rate')} vs base {lab['base']['fail_rate_given_feedback']}")
        del D
        gc.collect()
    res["reproduction"]["prior_counts_rebuilt_on_any_label_vs_cached_columns"] = checks
    res["reproduction"]["audit_crosscheck_any_label"] = crosscheck(res["labels"]["any"], AUDIT)
    res["reproduction"]["audit_crosscheck_other_label"] = crosscheck(res["labels"]["other"], AUDIT_OTHER)
    cl = json.load(open(os.path.join(OUT, "clean_label.json")))
    res["reproduction"]["clean_label_json_vs_recomputed"] = {
        v: {"test_period_n_fail": {"clean_label_json": cl["test_period"][v]["n_fail"], "recomputed": res["labels"][v]["base"]["n_fail"]},
            "test_period_fail_rate_given_feedback": {"clean_label_json": cl["test_period"][v]["fail_rate_given_feedback"],
                                                     "recomputed": res["labels"][v]["base"]["fail_rate_given_feedback"]},
            "all_closed_fail_rate_given_feedback": {"clean_label_json": cl["all_closed"][v]["fail_rate_given_feedback"],
                                                    "recomputed": res["labels"][v]["smoothing_global_rates_all_closed_prs"]["fail_given_feedback"]}}
        for v in LABELS}
    res["headline_by_label"] = {v: headline(res["labels"][v]) for v in LABELS}
    json.dump(jsonable(res), open(os.path.join(OUT, "robustness_lanes.json"), "w"), indent=1)
    log("wrote", os.path.join(OUT, "robustness_lanes.json"))
    print(json.dumps(res["headline_by_label"], indent=1))
