"""E4 robustness: which "reliability is local" statements survive author-aware failure labels and repository weighting?

Reruns local_reliability.py (E4) under the three failure labels built by clean_label.py. For each label, every record
(deployment = product x repo, product, repo, product x owner, owner) is rebuilt on that same label with
track_record.prior_counts, so a PR's record counts only PRs that CLOSED strictly before the PR OPENED. Test period: PRs
opened on/after 2025-10-01 UTC. Rates are smoothed toward the label's global rate with pseudo-count A = 2, as in E4.

  any    every human (non-bot) review, comment or inline comment: the original label (reproduces local_reliability.json)
  other  excludes items written by the PR's own user account
  third  also excludes items that address a coding agent (e.g. "@copilot"): failure reports from a third party

Merge outcomes do not depend on the failure label. They are computed once, except in D, where a failure rate is one of
the model features.

  A. Variance of deployment failure and merge rates: share within a repo vs within a product (ICC(1)), binomial noise
     share and the deployment-specific remainder; repository-cluster bootstrap.
  B. The fleet test. Test-period PRs of different agent products in the same repository: does the product's record in
     this repo rank which PR draws a failure report (or merges)? Five versions of the cross-product pair set:
       i   pair-weighted, as in E4
       ii  at most 200 pairs per repository (uniform random subsample without replacement, seed 0)
       iii each repository weighted equally (mean of per-repository AUCs)
       iv  excluding the single repository that contributes the most pairs
       v   operator held fixed: only pairs of PRs opened by the same PR user account. Also reported: an extended
           operator that maps each Copilot PR to the account that started its first Copilot session (Copilot PRs are
           opened by a bot account), and the complement (pairs opened by different accounts)
     Repository-cluster bootstrap; every score shares the same draws, so differences are paired.
  C. Time to trust: test-period AUC of the deployment record by prior-history bins, next to the repository's all-agent
     record in the same bins, also among PRs whose two records differ; repository-cluster bootstrap.
  D. Warm start: a product's first PRs in a repository. Its record in the same owner's other repos vs its record at other
     owners vs the PR's own claims; owner-cluster bootstrap. Plus the failure rate of assured vs unassured first PRs.
  Verdicts: each E4 statement is checked under the three labels and the repository (owner) weightings, against
  criteria written into this file before it was first run.
Bootstrap: B = 2000 multinomial cluster draws, seed 0, percentile 95% intervals.
Output: results/robustness_local.json
"""
import json, os, sys, time
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse
from sklearn.linear_model import LogisticRegression

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from track_record import prior_counts, A, OUT  # noqa: E402
from local_reliability import CUTOFF, concordant, cross_agent_auc, cross_agent_paired, cluster_auc_ci, auc, lr_scores  # noqa: E402

VARIANTS = ("any", "other", "third")
NBOOT, SEED, CAP = 2000, 0, 200
RAW = "data/raw/aidev"
CLAIMS = ["c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"]
PRE = ["dep", "agt", "rep", "bur", "cul", "org", "out", "owr"]
GROUPS = [(["agent", "repo_url"], "dep"), (["agent"], "agt"), (["repo_url"], "rep"), (["agent", "owner"], "oa"), (["owner"], "ow")]
BINS = [(1, 2), (3, 5), (6, 10), (11, 25), (26, 50), (51, 100), (101, 10 ** 9)]
KEEP = ["id", "agent", "user", "repo_url", "owner", "created_t", "closed_t", "merged", "c_assure", "c_disclose", "c_tests_pass",
        "c_verified", "log_body"]
SC = ["s_dep", "s_bur", "s_agt", "s_claims"]
SNAME = {"s_dep": "this_products_record_in_this_repo", "s_bur": "this_products_record_in_other_repos",
         "s_agt": "this_products_record_everywhere", "s_claims": "the_PRs_own_claims"}
DNAME = {"s_bur": "local_minus_record_in_other_repos", "s_agt": "local_minus_record_everywhere", "s_claims": "local_minus_claims"}
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, file=sys.stderr, flush=True)


def r4(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 4)


def ci95(b):
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [r4(np.percentile(b, 2.5)), r4(np.percentile(b, 97.5))] if len(b) else [None, None]


def diff_block(est_a, est_b, boot_a, boot_b):
    d = np.asarray(boot_a) - np.asarray(boot_b)
    ok = np.isfinite(d)
    return {"diff": r4(est_a - est_b), "ci95": ci95(d[ok]), "p_boot_le_0": r4(np.mean(d[ok] <= 0))}


# ----------------------------------------------------------------------------------------------------------------------
# records
# ----------------------------------------------------------------------------------------------------------------------
def load():
    X = pd.read_parquet("data/cache/E/e4_features.parquet")
    L = pd.read_parquet("data/cache/E/clean_labels.parquet", columns=["id"] + [f"{k}_{v}" for v in VARIANTS for k in ("fb", "fail")])
    X = X.merge(L, on="id", how="left", validate="one_to_one")
    assert X[[f"fb_{v}" for v in VARIANTS]].notna().all().all() and X.index.equals(pd.RangeIndex(len(X)))
    return X


def records(X, v):
    """copy of the frame with the outcome AND every prior record rebuilt on label variant v (E4 feature definitions)"""
    Y = X[KEEP].copy()
    Y["has_human_feedback"] = X[f"fb_{v}"].astype(bool).values
    Y["human_fail_report"] = X[f"fail_{v}"].astype(bool).values
    Y["fail"] = Y.human_fail_report & Y.has_human_feedback
    for cols, pre in GROUPS:
        pc = prior_counts(Y, cols, pre)
        for c in pc.columns:
            Y[c] = pc[c].values
    for k in ["n", "merged", "fb", "fail"]:
        Y[f"bur_{k}"] = Y[f"agt_{k}"] - Y[f"dep_{k}"]   # same product, other repos
        Y[f"cul_{k}"] = Y[f"rep_{k}"] - Y[f"dep_{k}"]   # other products, same repo
        Y[f"org_{k}"] = Y[f"oa_{k}"] - Y[f"dep_{k}"]    # same product, other repos of the same owner
        Y[f"out_{k}"] = Y[f"agt_{k}"] - Y[f"oa_{k}"]    # same product, repos of other owners
        Y[f"owr_{k}"] = Y[f"ow_{k}"] - Y[f"rep_{k}"]    # any product, other repos of the same owner
    g_merge = Y.merged.mean()
    g_fail = Y.fail.sum() / Y.has_human_feedback.sum()
    for pre in PRE:
        Y[f"{pre}_merge_rate"] = (Y[f"{pre}_merged"] + A * g_merge) / (Y[f"{pre}_n"] + A)
        Y[f"{pre}_fail_rate"] = (Y[f"{pre}_fail"] + A * g_fail) / (Y[f"{pre}_fb"] + A)
        Y[f"{pre}_log_n"] = np.log1p(Y[f"{pre}_n"])
    Y.attrs["global_fail_rate"] = float(g_fail)
    return Y


def split(Y):
    return Y[Y.created_t < CUTOFF], Y[Y.created_t >= CUTOFF]


# ----------------------------------------------------------------------------------------------------------------------
# A. repo effect vs product effect
# ----------------------------------------------------------------------------------------------------------------------
def icc1(x, g):
    """one-way random-effects ICC(1) for unbalanced groups, identical to local_reliability.py's icc1 (groups of size 1
    dropped); returns (icc, number of groups)"""
    x = np.asarray(x, float)
    g = np.asarray(g)
    ok = np.isfinite(x)
    x, g = x[ok], g[ok]
    gi = np.unique(g, return_inverse=True)[1]
    keep = np.bincount(gi)[gi] >= 2
    x, gi = x[keep], np.unique(gi[keep], return_inverse=True)[1]
    ni = np.bincount(gi).astype(float)
    k, N = len(ni), len(x)
    if k < 3:
        return np.nan, int(k)
    m, mi = x.mean(), np.bincount(gi, weights=x) / ni
    msb = (ni * (mi - m) ** 2).sum() / (k - 1)
    msw = ((x - mi[gi]) ** 2).sum() / (N - k)
    n0 = (N - (ni ** 2).sum() / N) / (k - 1)
    return float((msb - msw) / (msb + (n0 - 1) * msw)), int(k)


def noise_share(rate, n):
    """expected binomial sampling variance / observed variance of deployment rates (as in local_reliability.py)"""
    rate, n = np.asarray(rate, float), np.asarray(n, float)
    return float((rate * (1 - rate) / n).mean() / rate.var(ddof=1))


def deployment_table(Y):
    d = Y.groupby(["agent", "repo_url"]).agg(n=("merged", "size"), mrate=("merged", "mean"), nfb=("has_human_feedback", "sum"),
                                              nfail=("fail", "sum")).reset_index()
    d["fail_rate"] = d.nfail / d.nfb.where(d.nfb > 0)
    big = d[d.n >= 10].reset_index(drop=True)
    big["multi"] = big.groupby("repo_url").agent.transform("nunique") >= 2
    big["fb10"] = big.nfb >= 10
    big["multi_fb"] = big.fb10 & (big.agent.where(big.fb10).groupby(big.repo_url).transform("nunique") >= 2)
    return big


def a_stats(a, grp):
    """the E4 A-block statistics on arrays of deployments (grp = repo id, distinct per bootstrap draw)"""
    m, fb, mf = a["multi"], a["fb10"], a["multi_fb"]
    s = {"merge_icc_repo_multi_agent_repos": icc1(a["mrate"][m], grp[m])[0],
         "merge_icc_product_all_deployments": icc1(a["mrate"], a["agent"])[0],
         "merge_icc_product_multi_agent_repos": icc1(a["mrate"][m], a["agent"][m])[0],
         "merge_noise_share_multi_agent_repos": noise_share(a["mrate"][m], a["n"][m]),
         "fail_icc_repo_multi_agent_repos": icc1(a["fail_rate"][mf], grp[mf])[0],
         "fail_icc_product_all_deployments": icc1(a["fail_rate"][fb], a["agent"][fb])[0],
         "fail_icc_product_multi_agent_repos": icc1(a["fail_rate"][mf], a["agent"][mf])[0],
         "fail_noise_share_multi_agent_repos": noise_share(a["fail_rate"][mf], a["nfb"][mf])}
    for o in ["merge", "fail"]:
        s[f"{o}_repo_minus_product"] = s[f"{o}_icc_repo_multi_agent_repos"] - s[f"{o}_icc_product_all_deployments"]
        s[f"{o}_deployment_specific_remainder"] = (1 - s[f"{o}_icc_repo_multi_agent_repos"] - s[f"{o}_icc_product_all_deployments"]
                                                   - s[f"{o}_noise_share_multi_agent_repos"])
    return s


def section_A(Y):
    big = deployment_table(Y)
    rid = pd.factorize(big.repo_url)[0]
    a = {"mrate": big.mrate.values.astype(float), "n": big.n.values.astype(float), "fail_rate": big.fail_rate.values.astype(float),
         "nfb": big.nfb.values.astype(float), "agent": pd.factorize(big.agent)[0], "multi": big.multi.values.astype(bool),
         "fb10": big.fb10.values.astype(bool), "multi_fb": big.multi_fb.values.astype(bool)}
    est = a_stats(a, rid)
    K = rid.max() + 1
    order = np.argsort(rid, kind="stable")
    size = np.bincount(rid)
    start = np.r_[0, np.cumsum(size)]
    rows_of = [order[start[k]:start[k + 1]] for k in range(K)]
    rng = np.random.default_rng(SEED)
    boots = {k: np.empty(NBOOT) for k in est}
    for b in range(NBOOT):
        pick = rng.integers(0, K, K)
        idx = np.concatenate([rows_of[k] for k in pick])
        s = a_stats({k: v[idx] for k, v in a.items()}, np.repeat(np.arange(K), size[pick]))
        for k in est:
            boots[k][b] = s[k]
    out = {"n_deployments_10plus_prs": int(len(big)), "n_repos": int(K),
           "n_multi_agent_repos_merge": int(big[big.multi].repo_url.nunique()),
           "n_deployments_in_multi_agent_repos_merge": int(big.multi.sum()),
           "n_deployments_10plus_feedback_prs": int(big.fb10.sum()),
           "n_multi_agent_repos_fail": int(big[big.multi_fb].repo_url.nunique()),
           "n_deployments_in_multi_agent_repos_fail": int(big.multi_fb.sum())}
    for k in est:
        out[k] = {"est": r4(est[k]), "ci95_repo_cluster": ci95(boots[k])}
    return out


# ----------------------------------------------------------------------------------------------------------------------
# B. the fleet test
# ----------------------------------------------------------------------------------------------------------------------
def fleet_sample(Y, outcome):
    """E4 B sample: test-period PRs with a record (failure: feedback and >= 3 prior PRs with feedback; merge: >= 5 prior
    closed PRs) in repos where 2+ agent products have such PRs; scores as in E4"""
    tr, te = split(Y)
    if outcome == "fail":
        T, trB, rate = te[te.has_human_feedback & (te.dep_fb >= 3)].copy(), tr[tr.has_human_feedback & (tr.dep_fb >= 3)], "fail_rate"
    else:
        T, trB, rate = te[te.dep_n >= 5].copy(), tr[tr.dep_n >= 5], "merge_rate"
    T = T[T.groupby("repo_url").agent.transform("nunique") >= 2].copy()
    T["s_dep"], T["s_agt"], T["s_bur"] = T[f"dep_{rate}"], T[f"agt_{rate}"], T[f"bur_{rate}"]
    T["s_claims"] = lr_scores(trB, T, CLAIMS, outcome if outcome == "fail" else "merged")
    T["y"] = T[outcome if outcome == "fail" else "merged"].astype(int)
    T["acode"] = pd.factorize(T.agent)[0]
    return T


def unit_stats(T, unit_cols):
    """per unit (repo, or repo x operator): concordance sums c_<score> and pair count n over (positive, negative) pairs
    of PRs from DIFFERENT agent products inside the unit; returned per repository (units summed)"""
    T = T[T.groupby(unit_cols).acode.transform("nunique") >= 2]
    rows = []
    for _, g in T.groupby(unit_cols, sort=True):
        y = g.y.values
        if y.min() == y.max():
            continue
        rec, ac = {"repo_url": g.repo_url.iat[0]}, g.acode.values
        for s in SC:
            sv = g[s].values.astype(float)
            c, n = concordant(y, sv)
            for k in np.unique(ac):
                c2, n2 = concordant(y[ac == k], sv[ac == k])
                c, n = c - c2, n - n2
            rec[f"c_{s}"] = c
        rec["n"] = n
        if n > 0:
            rows.append(rec)
    cols = ["n"] + [f"c_{s}" for s in SC]
    if not rows:
        return pd.DataFrame(columns=cols)
    return pd.DataFrame(rows).groupby("repo_url", sort=True)[cols].sum()


def sample_cross_pairs(y, a, cap, rng):
    """(pos, neg) row indices of positive-negative pairs from different agent products: all of them if there are at most
    `cap`, else `cap` pairs drawn uniformly without replacement"""
    pos, neg = np.where(y == 1)[0], np.where(y == 0)[0]
    ks = np.unique(a)
    P = {k: pos[a[pos] == k] for k in ks}
    N = {k: neg[a[neg] == k] for k in ks}
    blocks = [(P[k], N[j]) for k in ks for j in ks if k != j and len(P[k]) and len(N[j])]
    if not blocks:
        return np.array([], int), np.array([], int)
    size = np.array([len(p) * len(q) for p, q in blocks], dtype=np.int64)
    total = int(size.sum())
    flat = np.sort(rng.choice(total, size=cap, replace=False)) if total > cap else np.arange(total)
    end = np.cumsum(size)
    blk = np.searchsorted(end, flat, side="right")
    off = flat - (end - size)[blk]
    pi, ni = np.empty(len(flat), int), np.empty(len(flat), int)
    for k in np.unique(blk):
        m = blk == k
        p, q = blocks[k]
        pi[m], ni[m] = p[off[m] // len(q)], q[off[m] % len(q)]
    return pi, ni


def capped_stats(T, cap=CAP, seed=SEED):
    rng = np.random.default_rng(seed)
    rows = []
    for repo, g in T.groupby("repo_url", sort=True):
        pi, ni = sample_cross_pairs(g.y.values, g.acode.values, cap, rng)
        if len(pi) == 0:
            continue
        rec = {"repo_url": repo, "n": float(len(pi))}
        for s in SC:
            sv = g[s].values.astype(float)
            d = sv[pi] - sv[ni]
            rec[f"c_{s}"] = float((d > 0).sum() + 0.5 * (d == 0).sum())
        rows.append(rec)
    return pd.DataFrame(rows).set_index("repo_url")


def boot_pairs(R, equal=False, B=NBOOT, seed=SEED):
    """cross-product AUC per score from per-repo pair sums R (index repo; columns n, c_<score>). Pair-weighted
    (sum c / sum n) or equal repo weights (mean of per-repo c / n). Repository-cluster bootstrap; shared draws"""
    R = R[R.n > 0]
    K, n = len(R), R.n.values.astype(float)
    if K == 0:
        return {"n_repos_with_pairs": 0, "n_pairs": 0}
    W = np.random.default_rng(seed).multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    est, bt = {}, {}
    for s in SC:
        c = R[f"c_{s}"].values.astype(float)
        if equal:
            est[s], bt[s] = (c / n).mean(), W @ (c / n) / K
        else:
            est[s], bt[s] = c.sum() / n.sum(), (W @ c) / (W @ n)
    out = {"n_repos_with_pairs": int(K), "n_pairs": int(round(n.sum())),
           "largest_repo_share_of_pairs": r4(n.max() / n.sum())}
    for s in SC:
        out[SNAME[s]] = {"auc": r4(est[s]), "ci95_repo_cluster": ci95(bt[s])}
    out["paired_differences"] = {DNAME[s]: diff_block(est["s_dep"], est[s], bt["s_dep"], bt[s]) for s in SC[1:]}
    return out


def operator_map(X):
    """PR -> operator account: the PR user account (lower case); for Copilot PRs (opened by the 'Copilot' bot account) the
    account that started the PR's first Copilot session, from the timeline"""
    t = pq.read_table(f"{RAW}/pr_timeline.parquet", columns=["pr_id", "created_at", "actor"],
                      filters=[("event", "==", "copilot_work_started")]).to_pandas()
    t = t.dropna(subset=["actor"]).sort_values(["pr_id", "created_at"], kind="stable")
    launcher = t.groupby("pr_id").actor.first().str.lower()
    user = X.user.str.lower()
    ext = user.where(X.agent != "Copilot", X.id.map(launcher))
    return user, ext, float(X[X.agent == "Copilot"].id.isin(launcher.index).mean())


def section_B(Y, outcome, ops):
    T = fleet_sample(Y, outcome)
    T["op_user"] = ops[0].reindex(T.index).values
    T["op_ext"] = ops[1].reindex(T.index).values
    out = {"n_test_prs": int(len(T)), "n_repos_in_sample": int(T.repo_url.nunique()), "base_rate": r4(T.y.mean()),
           "n_outcome_events": int(T.y.sum())}
    R = unit_stats(T, ["repo_url"])
    srt = R.sort_values("n", ascending=False)
    top = srt.index[0]
    tg = T[T.repo_url == top]
    per_repo_auc = (R["c_s_dep"] / R["n"]).values
    out["pair_concentration"] = {
        "largest_repo": top.replace("https://api.github.com/repos/", ""),
        "largest_repo_share_of_pairs": r4(srt.n.iloc[0] / R.n.sum()), "top5_share": r4(srt.n.iloc[:5].sum() / R.n.sum()),
        "top10_share": r4(srt.n.iloc[:10].sum() / R.n.sum()),
        "largest_repo_test_prs_by_product": {k: int(v) for k, v in tg.agent.value_counts().items()},
        "largest_repo_outcome_events": int(tg.y.sum()),
        "largest_repo_local_record_auc": r4(srt.c_s_dep.iloc[0] / srt.n.iloc[0]),
        "per_repo_local_record_auc": {"median": r4(np.median(per_repo_auc)), "share_above_0.5": r4(np.mean(per_repo_auc > 0.5)),
                                      "share_equal_0.5": r4(np.mean(per_repo_auc == 0.5)), "share_below_0.5": r4(np.mean(per_repo_auc < 0.5))}}
    out["i_pair_weighted"] = boot_pairs(R)
    out["ii_cap_200_pairs_per_repo"] = boot_pairs(capped_stats(T))
    out["iii_repos_weighted_equally"] = boot_pairs(R, equal=True)
    out["iv_excluding_largest_repo"] = boot_pairs(R.drop(index=top))
    out["iv_excluding_largest_repo"]["excluded_repo"] = out["pair_concentration"]["largest_repo"]
    Ru = unit_stats(T, ["repo_url", "op_user"])
    out["v_same_pr_user_account"] = boot_pairs(Ru)
    out["v_same_pr_user_account"]["n_repo_user_units_with_pairs"] = int(
        sum(1 for _, g in T[T.groupby(["repo_url", "op_user"]).acode.transform("nunique") >= 2].groupby(["repo_url", "op_user"])
            if g.y.min() < g.y.max()))
    Rd = R.sub(Ru.reindex(R.index).fillna(0.0))
    out["v_complement_different_pr_user_accounts"] = boot_pairs(Rd)
    Te = T.dropna(subset=["op_ext"])
    out["v_same_operator_extended_copilot_launcher"] = boot_pairs(unit_stats(Te, ["repo_url", "op_ext"]))
    return out, T, R


# ----------------------------------------------------------------------------------------------------------------------
# fast cluster-bootstrap AUC (C, D)
# ----------------------------------------------------------------------------------------------------------------------
def _auc_levels(P, N):
    """P, N: (draws x score levels) summed weights of positives / negatives at each score level, levels ascending"""
    below = np.cumsum(N, axis=1) - N
    with np.errstate(invalid="ignore", divide="ignore"):
        return (P * (below + 0.5 * N)).sum(1) / (P.sum(1) * N.sum(1))


def boot_auc(y, scores, clusters, row_w=None, diffs=(), B=NBOOT, seed=SEED, chunk=250):
    """AUC (ties count 1/2) of each score, optionally with row weights, and a cluster-bootstrap 95% CI (multinomial
    cluster weights; the same draws for every score, so `diffs` are paired)"""
    y = np.asarray(y).astype(bool)
    w = np.ones(len(y)) if row_w is None else np.asarray(row_w, float)
    cid = pd.factorize(np.asarray(clusters, dtype=object))[0]
    K = cid.max() + 1
    W = np.random.default_rng(seed).multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    est, bt, out = {}, {}, {}
    for name, s in scores.items():
        lid = np.unique(np.asarray(s, float), return_inverse=True)[1]
        L = lid.max() + 1
        Pm = sparse.csr_matrix((w[y], (lid[y], cid[y])), shape=(L, K))
        Nm = sparse.csr_matrix((w[~y], (lid[~y], cid[~y])), shape=(L, K))
        est[name] = float(_auc_levels(np.asarray(Pm.sum(1)).T, np.asarray(Nm.sum(1)).T)[0])
        bt[name] = np.concatenate([_auc_levels((Pm @ W[i:i + chunk].T).T, (Nm @ W[i:i + chunk].T).T) for i in range(0, B, chunk)])
        out[name] = {"auc": r4(est[name]), "ci95": ci95(bt[name])}
    if diffs:
        out["paired_differences"] = {f"{a}_minus_{b}": diff_block(est[a], est[b], bt[a], bt[b]) for a, b in diffs if a in est and b in est}
    out["_est"], out["_boot"] = est, bt
    return out


def strip(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ----------------------------------------------------------------------------------------------------------------------
# C. time to trust
# ----------------------------------------------------------------------------------------------------------------------
def section_C(Y, outcome):
    _, te = split(Y)
    rows = []
    for lo, hi in BINS:
        lab = f"{lo}-{hi}" if hi < 10 ** 9 else f"{lo}+"
        if outcome == "fail":
            T = te[te.has_human_feedback & (te.dep_fb >= lo) & (te.dep_fb <= hi)]
            y, r = T.fail.values, "fail_rate"
            differ = (T.rep_fb > T.dep_fb).values
        else:
            T = te[(te.dep_n >= lo) & (te.dep_n <= hi)]
            y, r = T.merged.values, "merge_rate"
            differ = (T.rep_n > T.dep_n).values
        sc = {"deployment_record": T[f"dep_{r}"].values, "repo_record_all_products": T[f"rep_{r}"].values,
              "product_record_elsewhere": T[f"bur_{r}"].values}
        dd = [("deployment_record", "repo_record_all_products"), ("deployment_record", "product_record_elsewhere")]
        repo = T.repo_url.values
        row = {"prior_history_bin": lab, "n": int(len(T)), "n_repos": int(T.repo_url.nunique()), "base": r4(y.mean())}
        row["pooled"] = strip(boot_auc(y, sc, repo, diffs=dd))
        wrep = 1.0 / T.groupby("repo_url").repo_url.transform("size").values
        row["repos_weighted_equally"] = strip(boot_auc(y, sc, repo, row_w=wrep, diffs=dd))
        row["share_where_deployment_record_equals_repo_record"] = r4(1 - differ.mean())
        if differ.sum() > 50 and 0 < y[differ].sum() < differ.sum():
            row["only_prs_where_other_products_have_history_in_repo"] = {
                "n": int(differ.sum()), "n_repos": int(len(np.unique(repo[differ]))), "base": r4(y[differ].mean()),
                **strip(boot_auc(y[differ], {k: v[differ] for k, v in sc.items()}, repo[differ], diffs=dd[:1]))}
        rows.append(row)
    return rows


# ----------------------------------------------------------------------------------------------------------------------
# D. warm start
# ----------------------------------------------------------------------------------------------------------------------
def feature_sets():
    F = {pre: [f"{pre}_merge_rate", f"{pre}_fail_rate", f"{pre}_log_n"] for pre in PRE}
    return [("claims", CLAIMS), ("product_record_same_owner_other_repos", F["org"]), ("product_record_other_owners", F["out"]),
            ("any_product_same_owner_other_repos", F["owr"]), ("other_products_same_repo", F["cul"]),
            ("same_owner_records_plus_claims", F["org"] + F["owr"] + CLAIMS)]


D_DIFFS = [("product_record_same_owner_other_repos", "product_record_other_owners"),
           ("any_product_same_owner_other_repos", "product_record_other_owners"),
           ("product_record_same_owner_other_repos", "claims"),
           ("claims", "product_record_same_owner_other_repos"), ("claims", "product_record_other_owners"),
           ("claims", "any_product_same_owner_other_repos"), ("claims", "other_products_same_repo")]


def boot_rate_diff(y, a, clusters, B=NBOOT, seed=SEED):
    """outcome rate among assured PRs minus among unassured PRs, with a cluster bootstrap"""
    y, a = np.asarray(y, float), np.asarray(a, bool)
    cid = pd.factorize(np.asarray(clusters, dtype=object))[0]
    K = cid.max() + 1
    s = np.vstack([np.bincount(cid, weights=a * y, minlength=K), np.bincount(cid, weights=a * 1.0, minlength=K),
                   np.bincount(cid, weights=(~a) * y, minlength=K), np.bincount(cid, weights=(~a) * 1.0, minlength=K)])
    W = np.random.default_rng(seed).multinomial(K, np.full(K, 1.0 / K), size=B).astype(float)
    S = W @ s.T
    with np.errstate(invalid="ignore", divide="ignore"):
        bd = S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3]
    r1, r0 = y[a].mean(), y[~a].mean()
    return {"outcome_rate_assured": r4(r1), "outcome_rate_not_assured": r4(r0), "n_assured": int(a.sum()), "n_not_assured": int((~a).sum()),
            "diff": r4(r1 - r0), "ci95_owner_cluster": ci95(bd), "p_boot_le_0": r4(np.mean(bd[np.isfinite(bd)] <= 0))}


def section_D(Y):
    tr, te = split(Y)
    D = {}
    for oname, ycol, mtr, mte in [("merged", "merged", tr.dep_n == 0, te.dep_n == 0),
                                  ("human_reported_failure", "fail", tr.has_human_feedback & (tr.dep_fb == 0),
                                   te.has_human_feedback & (te.dep_fb == 0))]:
        trD, teD = tr[mtr], te[mte]
        out = {"n_test_cold_start_prs": int(len(teD)),
               "share_with_same_owner_history_for_this_product": r4((teD.org_n > 0).mean()),
               "share_with_any_same_owner_history": r4((teD.owr_n > 0).mean())}
        for sub, s_tr, s_te in [("all_cold_starts", trD, teD),
                                ("cold_starts_where_product_has_history_in_same_owner", trD[trD.org_n > 0], teD[teD.org_n > 0])]:
            r = {"n_test": int(len(s_te)), "n_owners": int(s_te.owner.nunique()), "base_rate": r4(s_te[ycol].mean())}
            if len(s_tr) < 200 or s_tr[ycol].nunique() < 2:
                out[sub] = r
                continue
            sc = {nm: lr_scores(s_tr, s_te, cols, ycol) for nm, cols in feature_sets()}
            sc["assurance_flag_alone"] = s_te.c_assure.astype(float).values   # post-run addition: no training, assured = riskier
            y, own = s_te[ycol].values, s_te.owner.values
            r["pooled"] = strip(boot_auc(y, sc, own, diffs=D_DIFFS))
            wown = 1.0 / s_te.groupby("owner").owner.transform("size").values
            r["owners_weighted_equally"] = strip(boot_auc(y, sc, own, row_w=wown, diffs=D_DIFFS))
            m = LogisticRegression(max_iter=2000).fit(s_tr[CLAIMS].astype(float).values, s_tr[ycol].astype(int).values)
            r["claims_model_coefficients"] = {c: r4(v) for c, v in zip(CLAIMS, m.coef_[0])}
            r["assured_vs_not"] = boot_rate_diff(y, s_te.c_assure.values, own)
            out[sub] = r
        D[oname] = out
    return D


# ----------------------------------------------------------------------------------------------------------------------
# reproduction of local_reliability.json (original helpers and bootstrap sizes, records rebuilt here on the 'any' label)
# ----------------------------------------------------------------------------------------------------------------------
def e4_mirror(Y):
    tr_all, te_all = split(Y)
    res = {"n_closed_prs": int(len(Y)), "cutoff": "2025-10-01", "n_owners": int(Y.owner.nunique()), "n_repos": int(Y.repo_url.nunique()),
           "n_deployments": int(Y.groupby(["agent", "repo_url"]).ngroups)}
    big = deployment_table(Y)
    multi, big_fb, multi_fb = big[big.multi], big[big.fb10], big[big.multi_fb]
    ic = lambda x, g: [round(icc1(x, g)[0], 3), icc1(x, g)[1]]  # noqa: E731
    res["A_repo_vs_product"] = {
        "n_deployments_10plus_prs": int(len(big)), "n_multi_agent_repos": int(multi.repo_url.nunique()),
        "n_deployments_in_multi_agent_repos": int(len(multi)),
        "merge_rate_icc_repo_in_multi_agent_repos": ic(multi.mrate.values, multi.repo_url.to_numpy()),
        "merge_rate_icc_product_all_deployments": ic(big.mrate.values, big.agent.to_numpy()),
        "merge_rate_icc_product_in_multi_agent_repos": ic(multi.mrate.values, multi.agent.to_numpy()),
        "merge_rate_noise_share_multi_agent_repos": round(noise_share(multi.mrate, multi.n), 3),
        "fail_rate_icc_repo_in_multi_agent_repos": ic(multi_fb.fail_rate.values, multi_fb.repo_url.to_numpy()),
        "fail_rate_icc_product_all_deployments": ic(big_fb.fail_rate.values, big_fb.agent.to_numpy()),
        "fail_rate_noise_share_multi_agent_repos": round(noise_share(multi_fb.fail_rate, multi_fb.nfb), 3),
        "note": "ICC(1) = share of deployment-rate variance shared by deployments in the same repo (or of the same product); "
                "noise share = expected binomial sampling variance / observed variance. The remainder is deployment-specific."}
    B = {}
    for oname, ycol in [("merged", "merged"), ("human_reported_failure", "fail")]:
        T = fleet_sample(Y, ycol)
        out = {"n_test_prs": int(len(T)), "n_repos": int(T.repo_url.nunique()), "base_rate": round(float(T[ycol].mean()), 4)}
        for s in SC:
            a, npairs, ci = cross_agent_auc(T, ycol, s)
            out[SNAME[s]] = {"cross_product_auc": a, "ci95_repo_cluster": ci, "n_pairs": npairs}
        out["paired_differences"] = cross_agent_paired(T, ycol, ["s_dep", "s_bur", "s_agt", "s_claims"])
        B[oname] = out
    res["B_fleet_cross_product_within_repo"] = B
    C = {"merged": [], "human_reported_failure": []}
    for lo, hi in BINS:
        T = te_all[(te_all.dep_n >= lo) & (te_all.dep_n <= hi)]
        C["merged"].append({"prior_closed_prs": f"{lo}-{hi if hi < 10**9 else ''}".rstrip("-") + ("+" if hi >= 10 ** 9 else ""),
                            "n": int(len(T)), "base": round(float(T.merged.mean()), 3), "deployment_record": auc(T.merged, T.dep_merge_rate),
                            "repo_record_all_products": auc(T.merged, T.rep_merge_rate), "product_record_elsewhere": auc(T.merged, T.bur_merge_rate)})
        Tf = te_all[te_all.has_human_feedback & (te_all.dep_fb >= lo) & (te_all.dep_fb <= hi)]
        C["human_reported_failure"].append({"prior_prs_with_feedback": f"{lo}-{hi}" if hi < 10 ** 9 else f"{lo}+",
                                            "n": int(len(Tf)), "base": round(float(Tf.fail.mean()), 3),
                                            "deployment_record": auc(Tf.fail, Tf.dep_fail_rate),
                                            "repo_record_all_products": auc(Tf.fail, Tf.rep_fail_rate),
                                            "product_record_elsewhere": auc(Tf.fail, Tf.bur_fail_rate)})
    seqs = Y.sort_values("created_t").groupby(["agent", "repo_url"]).merged.apply(lambda s: s.values.astype(float))
    desc = []
    for k in [1, 2, 3, 5, 10, 20, 40]:
        a_, b_ = [], []
        for v in seqs.values:
            if len(v) >= k + 20:
                a_.append(v[:k].mean())
                b_.append(v[k:k + 20].mean())
        desc.append({"k": k, "n_deployments": len(a_), "corr_first_k_vs_next_20": round(float(np.corrcoef(a_, b_)[0, 1]), 3) if len(a_) > 2 else None})
    C["descriptive_first_k_vs_next_20_merge_rate"] = desc
    res["C_time_to_trust"] = C
    D = {}
    for oname, ycol, mtr, mte in [("merged", "merged", tr_all.dep_n == 0, te_all.dep_n == 0),
                                  ("human_reported_failure", "fail", tr_all.has_human_feedback & (tr_all.dep_fb == 0),
                                   te_all.has_human_feedback & (te_all.dep_fb == 0))]:
        trD, teD = tr_all[mtr], te_all[mte]
        out = {"n_test_cold_start_prs": int(len(teD)),
               "share_with_same_owner_history_for_this_product": round(float((teD.org_n > 0).mean()), 3),
               "share_with_any_same_owner_history": round(float((teD.owr_n > 0).mean()), 3)}
        for sub, s_tr, s_te in [("all_cold_starts", trD, teD),
                                ("cold_starts_where_product_has_history_in_same_owner", trD[trD.org_n > 0], teD[teD.org_n > 0])]:
            r = {"n_test": int(len(s_te)), "base_rate": round(float(s_te[ycol].mean()), 4)}
            for nm, cols in feature_sets():
                if len(s_tr) < 200 or s_tr[ycol].nunique() < 2:
                    continue
                s = lr_scores(s_tr, s_te, cols, ycol)
                r[nm] = {"auc": auc(s_te[ycol], s), "ci95_owner_cluster": cluster_auc_ci(s_te[ycol].values, s, s_te.owner.values)}
            out[sub] = r
        D[oname] = out
    res["D_warm_start"] = D
    return res


def compare(mine, ref, path=""):
    """leaf-by-leaf comparison; returns (n_leaves, list of mismatches)"""
    if isinstance(ref, dict):
        n, bad = 0, []
        for k in ref:
            if k not in mine:
                bad.append({"path": f"{path}/{k}", "missing": True})
                continue
            a, b = compare(mine[k], ref[k], f"{path}/{k}")
            n, bad = n + a, bad + b
        return n, bad
    if isinstance(ref, list):
        n, bad = 0, []
        if not isinstance(mine, list) or len(mine) != len(ref):
            return 1, [{"path": path, "mine": str(mine), "ref": str(ref)}]
        for i, (x, y) in enumerate(zip(mine, ref)):
            a, b = compare(x, y, f"{path}[{i}]")
            n, bad = n + a, bad + b
        return n, bad
    ok = (mine == ref) if not isinstance(ref, float) else (mine is not None and abs(float(mine) - ref) < 1e-12)
    return 1, ([] if ok else [{"path": path, "mine": mine, "ref": ref}])


# ----------------------------------------------------------------------------------------------------------------------
# verdicts: criteria fixed before the first run
# ----------------------------------------------------------------------------------------------------------------------
CRITERIA = {
    "A_fail_repo_over_product": "fail-rate ICC by repo minus ICC by product: 95% CI lower bound > 0",
    "A_merge_repo_over_product": "merge-rate ICC by repo minus ICC by product: 95% CI lower bound > 0",
    "A_fail_remainder_third_to_half": "fail-rate deployment-specific remainder: 95% CI overlaps [1/3, 1/2]",
    "B_local_ranks": "cross-product AUC of the product's record in this repo: 95% CI lower bound > 0.5",
    "B_local_beats_elsewhere": "local minus record in other repos: 95% CI lower bound > 0",
    "B_local_beats_claims": "local minus the PR's claims: 95% CI lower bound > 0",
    "B_elsewhere_no_transfer": "record in other repos: 95% CI lower bound <= 0.5 (no evidence it ranks above chance)",
    "B_merge_local_elsewhere_tie": "merge, local minus record in other repos: 95% CI contains 0",
    "C_useful_within_handful": "deployment-record failure AUC: 95% CI lower bound > 0.5 in both the 3-5 and 6-10 bins",
    "C_not_separable_from_repo": "deployment minus repo all-agent record: 95% CI contains 0 in every bin (E4's own caveat)",
    "D_merge_same_owner_over_other_owners": "merge, product's same-owner record minus its other-owner record (first PRs where "
                                            "same-owner history exists): 95% CI lower bound > 0",
    "D_fail_no_transfer": "failure, product's same-owner record (same subset): 95% CI lower bound <= 0.5",
    "D_fail_claims_strongest_wrong_way": "failure, all first PRs: claims AUC CI lower bound > 0.5, claims minus every record "
                                         "AUC CI lower bound > 0, and assured minus unassured failure rate CI lower bound > 0",
}


def _lo(ci):
    return ci[0] if ci and ci[0] is not None else np.nan


def fmt(x, key="ci95"):
    """'est [lo, hi]' for a block with auc/est/diff and a CI"""
    est = next(x[k] for k in ("auc", "est", "diff") if k in x)
    ci = x.get(key) or x.get("ci95_repo_cluster") or x.get("ci95_owner_cluster")
    return f"{est:.3f} [{ci[0]:.3f}, {ci[1]:.3f}]"


BW = ["i_pair_weighted", "ii_cap_200_pairs_per_repo", "iii_repos_weighted_equally", "iv_excluding_largest_repo",
      "v_same_pr_user_account", "v_same_operator_extended_copilot_launcher", "v_complement_different_pr_user_accounts"]


def verdicts(res):
    """Each E4 statement under the three labels and the repository (owner) weightings. Standard fields:
    holds[label] (E4's weighting), survives_third_party_label = holds['third'], survives_repo_weighting = holds under each
    repository weighted equally (owner for D) with the original label, survives_third_party_label_and_repo_weighting."""
    V = []

    def add(key, txt, e4, vals, holds, holds_rw=None, crit=None, **extra):
        e = {"id": key, "statement": txt, "e4": e4, "criterion": CRITERIA[crit or key], "values": vals, "holds": holds,
             "survives_third_party_label": holds["third"], "survives_other_label": holds["other"],
             "survives_repo_weighting": None if holds_rw is None else holds_rw["any"],
             "survives_third_party_label_and_repo_weighting": None if holds_rw is None else holds_rw["third"]}
        if holds_rw is not None:
            e["holds_repo_weighted"] = holds_rw
        e.update(extra)
        V.append(e)

    A_ = res["A_repo_vs_product"]
    for key, o, txt, e4 in [("A_fail_repo_over_product", "fail", "Different products in the same repo share about a third of the variance "
                             "of deployment failure rates; the same product across repos shares much less", "ICC repo 0.33 vs product 0.07"),
                            ("A_merge_repo_over_product", "merge", "Same for merge rates", "ICC repo 0.29 vs product 0.11")]:
        vals, holds = {}, {}
        for v in VARIANTS:
            a = A_["fail_rate"][v] if o == "fail" else A_["merge_rate_label_invariant"]
            vals[v] = {"icc_repo": fmt(a[f"{o}_icc_repo_multi_agent_repos"]), "icc_product": fmt(a[f"{o}_icc_product_all_deployments"]),
                       "repo_minus_product": fmt(a[f"{o}_repo_minus_product"])}
            holds[v] = bool(_lo(a[f"{o}_repo_minus_product"]["ci95_repo_cluster"]) > 0)
        add(key, txt, e4, vals, holds, note="repository weighting not applicable (deployment-level variance components)"
            + ("; merge rates do not depend on the failure label" if o == "merge" else ""))
    vals, holds = {}, {}
    for v in VARIANTS:
        a = A_["fail_rate"][v]["fail_deployment_specific_remainder"]
        vals[v] = {"remainder": fmt(a), "noise_share": fmt(A_["fail_rate"][v]["fail_noise_share_multi_agent_repos"])}
        holds[v] = bool(a["ci95_repo_cluster"][0] <= 0.5 and a["ci95_repo_cluster"][1] >= 1 / 3)
    add("A_fail_remainder_third_to_half", "The rest of the failure-rate variance, roughly a third to a half, belongs to that product in that "
        "repo", "1 - 0.325 - 0.065 - 0.275 = 0.34", vals, holds,
        note="the remainder is 1 minus three shares estimated on different deployment sets; it also contains operator effects")

    Bf, Bm = res["B_fleet"]["human_reported_failure"], res["B_fleet"]["merged_label_invariant"]

    def bcheck(key, txt, e4, get, test):
        raw = {v: {w: get(Bf[v][w]) for w in BW if Bf[v][w].get("n_pairs", 0) > 0} for v in VARIANTS}
        h = {v: {w: bool(test(x)) for w, x in raw[v].items()} for v in VARIANTS}
        add(key, txt, e4, {v: {w: fmt(x) for w, x in raw[v].items()} for v in VARIANTS},
            {v: h[v]["i_pair_weighted"] for v in VARIANTS}, {v: h[v]["iii_repos_weighted_equally"] for v in VARIANTS},
            holds_by_weighting=h,
            survives_cap_200_pairs_per_repo=h["any"]["ii_cap_200_pairs_per_repo"],
            survives_excluding_largest_repo=h["any"]["iv_excluding_largest_repo"],
            survives_operator_held_fixed=h["any"].get("v_same_pr_user_account"),
            survives_operator_held_fixed_extended=h["any"].get("v_same_operator_extended_copilot_launcher"))

    bcheck("B_local_ranks", "Inside multi-product repos, the product's record in this repo ranks which product's PR draws a failure report",
           "0.63 [0.56, 0.65]", lambda b: b["this_products_record_in_this_repo"], lambda x: _lo(x["ci95_repo_cluster"]) > 0.5)
    bcheck("B_local_beats_elsewhere", "...better than the product's record in other repos", "+0.18 [0.00, 0.25], p=0.02",
           lambda b: b["paired_differences"]["local_minus_record_in_other_repos"], lambda x: _lo(x["ci95"]) > 0)
    bcheck("B_local_beats_claims", "...better than the PR's own claims", "+0.05 [0.02, 0.20], p=0.005",
           lambda b: b["paired_differences"]["local_minus_claims"], lambda x: _lo(x["ci95"]) > 0)
    bcheck("B_elsewhere_no_transfer", "Reputations from elsewhere don't carry over (record in other repos ranks at chance or worse)",
           "0.45 [0.39, 0.57]", lambda b: b["this_products_record_in_other_repos"], lambda x: _lo(x["ci95_repo_cluster"]) <= 0.5)
    for key, crit, txt, e4, get, test in [
            ("B_merge_local_ranks", "B_local_ranks", "The product's record in this repo ranks which product's PR merges", "0.59 [0.55, 0.65]",
             lambda b: b["this_products_record_in_this_repo"], lambda x: _lo(x["ci95_repo_cluster"]) > 0.5),
            ("B_merge_local_elsewhere_tie", None, "For merges, local and elsewhere tie", "-0.005 n.s.",
             lambda b: b["paired_differences"]["local_minus_record_in_other_repos"], lambda x: x["ci95"][0] <= 0 <= x["ci95"][1])]:
        raw = {w: get(Bm[w]) for w in BW if Bm[w].get("n_pairs", 0) > 0}
        h = {w: bool(test(x)) for w, x in raw.items()}
        add(key, txt, e4, {"label_invariant": {w: fmt(x) for w, x in raw.items()}}, {v: h["i_pair_weighted"] for v in VARIANTS},
            {v: h["iii_repos_weighted_equally"] for v in VARIANTS}, crit=crit, holds_by_weighting={"label_invariant": h},
            survives_cap_200_pairs_per_repo=h["ii_cap_200_pairs_per_repo"], survives_excluding_largest_repo=h["iv_excluding_largest_repo"],
            survives_operator_held_fixed=h.get("v_same_pr_user_account"),
            survives_operator_held_fixed_extended=h.get("v_same_operator_extended_copilot_launcher"),
            note="merges do not depend on the failure label")

    C = res["C_time_to_trust"]["human_reported_failure"]
    vals, holds, holds_w = {}, {}, {}
    for v in VARIANTS:
        rows = {r["prior_history_bin"]: r for r in C[v]}
        vals[v] = {b: {"pooled": fmt(rows[b]["pooled"]["deployment_record"]),
                       "repos_weighted_equally": fmt(rows[b]["repos_weighted_equally"]["deployment_record"])} for b in ["3-5", "6-10"]}
        holds[v] = bool(all(_lo(rows[b]["pooled"]["deployment_record"]["ci95"]) > 0.5 for b in ["3-5", "6-10"]))
        holds_w[v] = bool(all(_lo(rows[b]["repos_weighted_equally"]["deployment_record"]["ci95"]) > 0.5 for b in ["3-5", "6-10"]))
    add("C_useful_within_handful", "A deployment's failure record is useful within a handful of PRs", "0.64 (3-5), 0.68 (6-10)",
        vals, holds, holds_w)
    vals, holds, holds_w, clar, clar_w = {}, {}, {}, {}, {}
    k = "deployment_record_minus_repo_record_all_products"
    for v in VARIANTS:
        d = {r["prior_history_bin"]: r["pooled"]["paired_differences"][k] for r in C[v]}
        dw = {r["prior_history_bin"]: r["repos_weighted_equally"]["paired_differences"][k] for r in C[v]}
        vals[v] = {"pooled": {b: fmt(x) for b, x in d.items()}, "repos_weighted_equally": {b: fmt(x) for b, x in dw.items()},
                   "largest_abs_difference_pooled": r4(max(abs(x["diff"]) for x in d.values()))}
        holds[v] = bool(all(x["ci95"][0] <= 0 <= x["ci95"][1] for x in d.values()))
        holds_w[v] = bool(all(x["ci95"][0] <= 0 <= x["ci95"][1] for x in dw.values()))
        clar[v] = bool(all(x["ci95"][0] <= 0 for x in d.values()))
        clar_w[v] = bool(all(x["ci95"][0] <= 0 for x in dw.values()))
    add("C_not_separable_from_repo", "E4's caveat: the time-to-trust curve alone cannot separate the agent from the repo (the deployment "
        "record does no better than the repo's all-agent record)", "stated as a caveat; the repo record scores 0.65 (3-5), 0.67 (6-10)",
        vals, holds, holds_w,
        note="the criterion as written is two-sided; where it fails, check post_run_clarification and values.largest_abs_difference_pooled",
        post_run_clarification={"criterion": "no bin where the deployment record is significantly better than the repo record "
                                             "(95% CI lower bound of the difference <= 0 in every bin)",
                                "why": "the criterion as written also fails when the repo record is significantly BETTER, which "
                                       "supports the caveat rather than contradicting it",
                                "holds": clar, "holds_repo_weighted": clar_w})

    D_ = res["D_warm_start"]
    sub, sub_all = "cold_starts_where_product_has_history_in_same_owner", "all_cold_starts"
    vals, holds, holds_w = {}, {}, {}
    k = "product_record_same_owner_other_repos_minus_product_record_other_owners"
    for v in VARIANTS:
        p, w = D_[v]["merged"][sub]["pooled"], D_[v]["merged"][sub]["owners_weighted_equally"]
        vals[v] = {"same_owner": fmt(p["product_record_same_owner_other_repos"]), "other_owners": fmt(p["product_record_other_owners"]),
                   "claims": fmt(p["claims"]), "difference": fmt(p["paired_differences"][k]),
                   "difference_owners_weighted_equally": fmt(w["paired_differences"][k])}
        holds[v], holds_w[v] = bool(_lo(p["paired_differences"][k]["ci95"]) > 0), bool(_lo(w["paired_differences"][k]["ci95"]) > 0)
    add("D_merge_same_owner_over_other_owners", "Merges: a product's record in the same owner's other repos predicts its first PRs in a new "
        "repo; its record at other owners does not", "0.65 [0.63, 0.68] vs 0.52 [0.50, 0.55]; claims 0.51", vals, holds, holds_w,
        note="unit of analysis is the owner: 'repo weighting' here means each owner weighted equally")
    vals, holds, holds_w = {}, {}, {}
    for v in VARIANTS:
        p, w = D_[v]["human_reported_failure"][sub]["pooled"], D_[v]["human_reported_failure"][sub]["owners_weighted_equally"]
        vals[v] = {"pooled": fmt(p["product_record_same_owner_other_repos"]), "owners_weighted_equally": fmt(w["product_record_same_owner_other_repos"])}
        holds[v] = bool(_lo(p["product_record_same_owner_other_repos"]["ci95"]) <= 0.5)
        holds_w[v] = bool(_lo(w["product_record_same_owner_other_repos"]["ci95"]) <= 0.5)
    add("D_fail_no_transfer", "Failure reports don't transfer across an owner's repos", "0.51 [0.48, 0.54]", vals, holds, holds_w,
        note="unit of analysis is the owner: 'repo weighting' here means each owner weighted equally")
    vals, holds, holds_w = {}, {}, {}
    recs = ["product_record_same_owner_other_repos", "product_record_other_owners", "any_product_same_owner_other_repos", "other_products_same_repo"]
    for v in VARIANTS:
        r = D_[v]["human_reported_failure"][sub_all]
        p, w = r["pooled"], r["owners_weighted_equally"]
        ok = lambda q: (_lo(q["claims"]["ci95"]) > 0.5 and all(_lo(q["paired_differences"][f"claims_minus_{x}"]["ci95"]) > 0 for x in recs))  # noqa: E731
        av = r["assured_vs_not"]
        vals[v] = {"claims_model": fmt(p["claims"]), "claims_model_owners_weighted_equally": fmt(w["claims"]),
                   "claims_minus_records": {x: fmt(p["paired_differences"][f"claims_minus_{x}"]) for x in recs},
                   "failure_rate_assured_vs_not": f"{av['outcome_rate_assured']:.4f} vs {av['outcome_rate_not_assured']:.4f}, diff {fmt(av, 'ci95_owner_cluster')}",
                   "claims_model_coefficients": r["claims_model_coefficients"],
                   "post_run_addition_assurance_flag_alone_auc": fmt(p["assurance_flag_alone"])}
        wrong_way = _lo(av["ci95_owner_cluster"]) > 0
        holds[v], holds_w[v] = bool(ok(p) and wrong_way), bool(ok(w) and wrong_way)
    add("D_fail_claims_strongest_wrong_way", "At cold start the strongest failure signal is the agent's own assurance, and it points the wrong "
        "way (more assurance, more failures)", "claims 0.61 [0.59, 0.63]", vals, holds, holds_w,
        note="the claims model is a logistic regression trained on pre-cutoff first PRs (as in E4); the assurance flag alone is a "
             "training-free check added after the first run")
    return V


def findings(res, V):
    """plain-language findings composed from the computed values and verdict flags"""
    A_, Bf, Bm = res["A_repo_vs_product"]["fail_rate"], res["B_fleet"]["human_reported_failure"], res["B_fleet"]["merged_label_invariant"]
    C, D_ = res["C_time_to_trust"]["human_reported_failure"], res["D_warm_start"]
    E = {e["id"]: e for e in V}
    rep, loc, oth = "fail_icc_repo_multi_agent_repos", "this_products_record_in_this_repo", "this_products_record_in_other_repos"
    by = lambda f: "; ".join(f"{v} {f(v)}" for v in VARIANTS)  # noqa: E731
    five = BW[:5]
    count = lambda key, v: sum(E[key]["holds_by_weighting"][v].get(w, False) for w in five)  # noqa: E731
    pc = Bf["any"]["pair_concentration"]
    bins = lambda v, b: next(r for r in C[v] if r["prior_history_bin"] == b)  # noqa: E731
    cs, ss = "all_cold_starts", "cold_starts_where_product_has_history_in_same_owner"
    gaps = {v: max(abs(r["pooled"]["paired_differences"]["deployment_record_minus_repo_record_all_products"]["diff"]) for r in C[v]) for v in VARIANTS}
    av = D_["third"]["human_reported_failure"][cs]["assured_vs_not"]
    a_yes = [v for v in VARIANTS if E["A_fail_repo_over_product"]["holds"][v]]
    a_no = [v for v in VARIANTS if not E["A_fail_repo_over_product"]["holds"][v]]
    sig_pos = [f"{v}/{w}" for v in VARIANTS for w in BW[:6] if E["B_local_beats_elsewhere"]["holds_by_weighting"][v].get(w)]
    sig_neg = [f"{v}/{w}" for v in VARIANTS for w in BW[:6]
               if Bf[v][w].get("n_pairs", 0) > 0 and Bf[v][w]["paired_differences"]["local_minus_record_in_other_repos"]["ci95"][1] < 0]
    merge_n = sum(E["B_merge_local_ranks"]["holds_by_weighting"]["label_invariant"].get(w, False) for w in five)
    uo = Bf["any"]["v_same_pr_user_account"]
    bp = res["data"]["by_product"]
    botp = [a for a in bp if bp[a]["share_opened_by_a_bot_account"] >= 0.99]
    usrp = [a for a in bp if bp[a]["share_opened_by_a_bot_account"] <= 0.1]
    chg = lambda ps: ", ".join(f"{a} {bp[a]['failure_rate_given_feedback_any']:.3f} to {bp[a]['failure_rate_given_feedback_other']:.3f}" for a in ps)  # noqa: E731
    span = lambda v: f"{min(e[f'failure_rate_given_feedback_{v}'] for e in bp.values()):.3f}-{max(e[f'failure_rate_given_feedback_{v}'] for e in bp.values()):.3f}"  # noqa: E731
    el_above = [v for v in VARIANTS if _lo(Bf[v]["i_pair_weighted"][oth]["ci95_repo_cluster"]) > 0.5]
    kd, ko = "deployment_record_minus_repo_record_all_products", "only_prs_where_other_products_have_history_in_repo"
    cd_ = [(v, r["prior_history_bin"], r["pooled"]["paired_differences"][kd]) for v in VARIANTS for r in C[v]]
    co_ = [(v, r["prior_history_bin"], r[ko]["paired_differences"][kd]) for v in VARIANTS for r in C[v] if ko in r]
    up = lambda x: _lo(x["ci95"]) > 0  # noqa: E731
    dn = lambda x: (x["ci95"][1] if x["ci95"][1] is not None else np.nan) < 0  # noqa: E731
    sig = lambda lst, t: ", ".join(f"{v}/{b} ({x['diff']:+.3f})" for v, b, x in lst if t(x)) or "none"  # noqa: E731
    dep_pos, dep_pos_o = [x["diff"] for _, _, x in cd_ if up(x)], [x["diff"] for _, _, x in co_ if up(x)]
    lp = res["label_variants"].get("blind_check_share_of_flagged_items_reporting_a_problem_with_the_PR")
    prec = ([f"Labels: on the blind check, the share of failure-flagged items that report a problem with the PR is about "
             f"{lp['any']:.0%} (any), {lp['other']:.0%} (other) and {lp['third']:.0%} (third); comments addressed to an agent report one "
             f"{lp['by_class']['addressed'][0]:.0%} of the time. So 'other' is the most precise label, and 'third' mainly tests "
             f"independence from the operator-agent loop."] if lp else [])
    return prec + [
        (f"Reproduction: on the original label, the records rebuilt here reproduce all {res['reproduction']['local_reliability_json_leaves_compared']} "
         f"values in local_reliability.json exactly." if res["reproduction"]["reproduces_exactly"] else
         f"Reproduction: {len(res['reproduction']['mismatches'])} of {res['reproduction']['local_reliability_json_leaves_compared']} values in "
         f"local_reliability.json differ; see reproduction.mismatches."),
        f"A. Share of deployment failure-rate variance shared by products in the same repo (ICC): {by(lambda v: fmt(A_[v][rep]))}. "
        f"Shared by the same product across repos: {by(lambda v: fmt(A_[v]['fail_icc_product_all_deployments']))}. The repo share exceeds "
        f"the product share (95% CI of the difference above 0) on: {', '.join(a_yes) or 'none'}; not on: {', '.join(a_no) or 'none'}.",
        f"Labels by product: from 'any' to 'other' the failure rate given feedback moves {chg(usrp)} for products whose PRs are mostly "
        f"opened under a non-bot account, and {chg(botp)} for products whose PRs are opened by a bot account (there the operator's "
        f"comments are not the PR author's and stay in). Product rates span {span('any')} on 'any', {span('other')} on 'other' and "
        f"{span('third')} on 'third'. Cross-product comparisons on 'other' therefore apply different label rules to different products.",
        f"B. Fleet test, failure reports, product's record in this repo, pair-weighted as in E4: {by(lambda v: fmt(Bf[v]['i_pair_weighted'][loc]))}. "
        f"{pc['largest_repo_share_of_pairs']:.0%} of the original pairs come from one repository ({pc['largest_repo']}). Across the five "
        f"versions (i-v), the 95% CI lower bound is above 0.5 in {count('B_local_ranks', 'any')} of 5 on the original label, "
        f"{count('B_local_ranks', 'other')} of 5 on 'other' and {count('B_local_ranks', 'third')} of 5 on 'third'.",
        f"B. Same test with each repository weighted equally: {by(lambda v: fmt(Bf[v]['iii_repos_weighted_equally'][loc]))}; capped at "
        f"{CAP} pairs per repo: {by(lambda v: fmt(Bf[v]['ii_cap_200_pairs_per_repo'][loc]))}; without the largest repo: "
        f"{by(lambda v: fmt(Bf[v]['iv_excluding_largest_repo'][loc]))}.",
        f"B. With the operator held fixed (both PRs opened by the same account; {uo['n_repos_with_pairs']} repos and {uo['n_pairs']:,} pairs on "
        f"the original label): {by(lambda v: fmt(Bf[v]['v_same_pr_user_account'][loc]))}. With Copilot PRs mapped to the account that "
        f"started the session: {by(lambda v: fmt(Bf[v]['v_same_operator_extended_copilot_launcher'][loc]))}.",
        f"B. The local record's margin over the product's record in other repos is "
        f"{fmt(Bf['any']['i_pair_weighted']['paired_differences']['local_minus_record_in_other_repos'])} on the original label with {NBOOT} "
        f"draws (E4 reported [0.003, 0.248] with 1000 draws). It is significantly positive only in: {', '.join(sig_pos) or 'none'}; "
        f"significantly negative in: {', '.join(sig_neg) or 'none'}. The record in other repos ranks failures at "
        f"{by(lambda v: fmt(Bf[v]['i_pair_weighted'][oth]))}; its 95% CI is above 0.5 on: {', '.join(el_above) or 'none'}.",
        f"B. Merges (label-invariant): the local record is above chance in {merge_n} of 5 weightings, including the same operator "
        f"({fmt(Bm['v_same_pr_user_account'][loc])}). With repos weighted equally it beats the product's record in other repos by "
        f"{fmt(Bm['iii_repos_weighted_equally']['paired_differences']['local_minus_record_in_other_repos'])}; E4's merge tie holds "
        f"{'only under pair weighting' if not E['B_merge_local_elsewhere_tie']['survives_repo_weighting'] else 'under repo weighting too'}.",
        f"C. The deployment record's failure AUC after 3-5 and 6-10 prior PRs with feedback: "
        f"{by(lambda v: fmt(bins(v, '3-5')['pooled']['deployment_record']) + ' and ' + fmt(bins(v, '6-10')['pooled']['deployment_record']))}. "
        f"In every bin and on every label the repository's all-agent record scores within {max(gaps.values()):.3f} AUC of the deployment "
        f"record. The deployment record is significantly better (95% CI of the difference above 0) in: {sig(cd_, up)}; the repository "
        f"record in: {sig(cd_, dn)}. Among PRs whose repo has history from other products, so that the two records differ: deployment "
        f"record better in {sig(co_, up)}; repository record better in {sig(co_, dn)}. "
        + ("So the curve shows how fast a repository's failure rate is learned, not an agent product's." if not dep_pos and not dep_pos_o else
           f"So the curve mostly shows how fast a repository's failure rate is learned; where a product-specific part shows, it is at most "
           f"{max(dep_pos + [0]):.3f} AUC over all PRs in the bin and {max(dep_pos_o + [0]):.3f} among PRs whose two records differ."),
        f"D. Merge warm start, first PRs where the product has history at the same owner: same-owner record "
        f"{by(lambda v: fmt(D_[v]['merged'][ss]['pooled']['product_record_same_owner_other_repos']))}; other-owner record "
        f"{fmt(D_['any']['merged'][ss]['pooled']['product_record_other_owners'])} (any). Failure, same subset, product's record at the "
        f"same owner: {by(lambda v: fmt(D_[v]['human_reported_failure'][ss]['pooled']['product_record_same_owner_other_repos']))}; at other "
        f"owners: {by(lambda v: fmt(D_[v]['human_reported_failure'][ss]['pooled']['product_record_other_owners']))}.",
        f"D. Cold-start claims model for failure reports: {by(lambda v: fmt(D_[v]['human_reported_failure'][cs]['pooled']['claims']))}. "
        f"The assurance flag alone (no training): {by(lambda v: fmt(D_[v]['human_reported_failure'][cs]['pooled']['assurance_flag_alone']))}; "
        f"on the third-party label assured first PRs draw a failure report in {av['outcome_rate_assured']:.1%} of cases vs "
        f"{av['outcome_rate_not_assured']:.1%} for unassured ones.",
    ]


def summary_table(V):
    keep = ["survives_third_party_label", "survives_other_label", "survives_repo_weighting", "survives_third_party_label_and_repo_weighting",
            "survives_cap_200_pairs_per_repo", "survives_excluding_largest_repo", "survives_operator_held_fixed"]
    rows = []
    for e in V:
        r = {"id": e["id"], "statement": e["statement"], "e4": e["e4"], "holds": e["holds"], **{k: e[k] for k in keep if k in e}}
        if "post_run_clarification" in e:
            r["post_run_clarification_holds"] = e["post_run_clarification"]["holds"]
            r["post_run_clarification_holds_repo_weighted"] = e["post_run_clarification"]["holds_repo_weighted"]
        if "note" in e:
            r["note"] = e["note"]
        rows.append(r)
    return rows


# ----------------------------------------------------------------------------------------------------------------------
if __name__ == "__main__":
    X = load()
    log("loaded", X.shape)
    Ys = {}
    for v in VARIANTS:
        Ys[v] = records(X, v)
        log("records rebuilt on label", v)
    cached = [f"{p}_{k}" for p in ["dep", "agt", "rep", "oa", "ow"] for k in ["n", "merged", "fb", "fail"]]
    rec_any_equal = bool(all(np.array_equal(Ys["any"][c].values, X[c].values) for c in cached))
    assert rec_any_equal, "records rebuilt on the 'any' label differ from data/cache/E/e4_features.parquet"

    res = {"script": "robustness_local.py", "reruns": "local_reliability.py (E4), results/local_reliability.json",
           "description": __doc__.split("\n\n")[0], "label_variants": {
               "any": "every human (non-bot) review, comment or inline comment (original label)",
               "other": "excludes items written by the PR's own user account",
               "third": "also excludes items that address a coding agent (e.g. '@copilot'): third-party reports"},
           "settings": {"laplace_pseudo_count": A, "smoothing_target": "the label's global failure rate over all closed PRs (as in E4)",
                        "test_period": "PRs opened on/after 2025-10-01 UTC", "bootstrap_draws": NBOOT, "seed": SEED,
                        "cap_pairs_per_repo": CAP, "ci": "percentile 95%",
                        "leakage": "every record counts only PRs that closed strictly before the focal PR opened; records rebuilt on the outcome's label"},
           "data": {"n_closed_prs": int(len(X)), "n_repos": int(X.repo_url.nunique()), "n_owners": int(X.owner.nunique()),
                    "n_deployments": int(X.groupby(["agent", "repo_url"]).ngroups)}}
    lbc = os.path.join(OUT, "label_blind_check.json")
    if os.path.exists(lbc):
        bl = json.load(open(lbc))
        res["label_variants"]["blind_check_share_of_flagged_items_reporting_a_problem_with_the_PR"] = {
            "source": "results/label_blind_check.json: 270 failure-flagged comments labelled blind to their class; class shares "
                      "weighted by population counts (an approximation of PR-level precision)",
            **{v: bl["by_label_approx"][v]["problem"] for v in VARIANTS},
            "by_class": {c: bl["by_class"][c]["reports_problem_with_pr"] for c in ["self", "addressed", "third"]}}
        res["label_variants"]["reading"] = (
            "On the blind check 'other' is the most precise label. 'third' also removes comments addressed to an agent, which "
            "mostly report a real problem, so 'third' tests independence from the operator-agent loop, not precision.")
    res["data"]["by_label"] = {v: {"global_failure_rate_given_feedback": r4(Ys[v].attrs["global_fail_rate"]),
                                   "test_period_failure_rate_given_feedback": r4(split(Ys[v])[1].fail.sum() / split(Ys[v])[1].has_human_feedback.sum()),
                                   "test_period_prs_with_feedback": int(split(Ys[v])[1].has_human_feedback.sum())} for v in VARIANTS}
    bot = (X.user.str.contains(r"\[bot\]", regex=True) | (X.user == "Copilot")).values
    res["data"]["by_product"] = {}
    for a in sorted(X.agent.unique()):
        m = (X.agent == a).values
        e = {"n_prs": int(m.sum()), "share_opened_by_a_bot_account": r4(bot[m].mean())}
        for v in VARIANTS:
            fbv = X[f"fb_{v}"].values[m].astype(bool)
            e[f"failure_rate_given_feedback_{v}"] = r4((X[f"fail_{v}"].values[m].astype(bool) & fbv).sum() / fbv.sum())
        res["data"]["by_product"][a] = e
    bp = res["data"]["by_product"]
    res["data"]["by_product_note"] = (
        f"'other' drops comments written by the PR's own user account. PRs of {', '.join(a for a in bp if bp[a]['share_opened_by_a_bot_account'] >= 0.99)} "
        f"are opened by bot accounts, so their operators' comments on the PR stay in; most PRs of "
        f"{', '.join(a for a in bp if bp[a]['share_opened_by_a_bot_account'] <= 0.1)} are opened under a non-bot account, whose own comments "
        f"drop out. 'third' also drops comments addressed to a coding agent.")

    # ---- reproduction of local_reliability.json on the 'any' label ----
    ref = json.load(open(os.path.join(OUT, "local_reliability.json")))
    mirror = e4_mirror(Ys["any"])
    nleaf, bad = compare(mirror, ref)
    res["reproduction"] = {"records_rebuilt_on_any_equal_cached_e4_features": rec_any_equal,
                           "local_reliability_json_leaves_compared": nleaf, "mismatches": bad, "reproduces_exactly": not bad,
                           "method": "local_reliability.py's computations with its own helpers and bootstrap sizes (B=1000 fleet, "
                                     "B=300 warm start) on records rebuilt here; the robustness blocks below use B=2000 and repo-sorted "
                                     "cluster order, so their 'any' intervals differ slightly from the E4 intervals while point "
                                     "estimates agree to 4 decimals (checked below)"}
    log("reproduction", nleaf, "leaves,", len(bad), "mismatches")

    # ---- A ----
    res["A_repo_vs_product"] = {"note": "ICC(1) as in E4; remainder = 1 - ICC repo - ICC product (all deployments) - noise share. "
                                        "Repository-cluster bootstrap over repos with a 10+ PR deployment.", "fail_rate": {}}
    for v in VARIANTS:
        a = section_A(Ys[v])
        if v == "any":
            res["A_repo_vs_product"]["merge_rate_label_invariant"] = {k: x for k, x in a.items() if k.startswith(("merge", "n_deployments_10plus_prs",
                                                                     "n_repos", "n_multi_agent_repos_merge", "n_deployments_in_multi_agent_repos_merge"))}
        res["A_repo_vs_product"]["fail_rate"][v] = {k: x for k, x in a.items() if not k.startswith("merge") and not k.endswith("_merge")}
        log("A", v)

    # ---- B ----
    ops = operator_map(X)
    res["B_fleet"] = {"note": "Cross-product pairs: one PR with the outcome and one without, from different agent products in the "
                              "same repository. AUC = share of pairs ordered correctly by the score (ties 1/2). Copilot, Devin and Jules "
                              "PRs are opened by bot accounts, so same-account pairs (v) come from Claude Code, Codex and Cursor PRs "
                              "opened under the same login; the extended operator adds Copilot PRs via the account that started the "
                              "Copilot session.", "copilot_prs_with_session_starter": r4(ops[2]), "human_reported_failure": {}}
    for v in VARIANTS:
        b, T, R = section_B(Ys[v], "fail", ops)
        res["B_fleet"]["human_reported_failure"][v] = b
        if v == "any":
            chk = {s: cross_agent_auc(T, "fail", s, B=10) for s in SC}
            assert all(abs(chk[s][0] - b["i_pair_weighted"][SNAME[s]]["auc"]) < 1e-9 and chk[s][1] == b["i_pair_weighted"]["n_pairs"] for s in SC)
        log("B fail", v, b["i_pair_weighted"]["this_products_record_in_this_repo"])
    b, T, R = section_B(Ys["any"], "merged", ops)
    res["B_fleet"]["merged_label_invariant"] = b
    log("B merged", b["i_pair_weighted"]["this_products_record_in_this_repo"])

    # ---- C ----
    res["C_time_to_trust"] = {"note": "Test-period AUC by prior-history bin (failure: prior PRs with feedback on the label; merge: prior "
                                      "closed PRs). 'repos_weighted_equally' weights each PR by 1/(its repo's PRs in the bin). The last "
                                      "block keeps PRs whose repo has history from other products, where the two records differ.",
                              "human_reported_failure": {v: section_C(Ys[v], "fail") for v in VARIANTS},
                              "merged_label_invariant": section_C(Ys["any"], "merged")}
    log("C")

    # ---- D ----
    res["D_warm_start"] = {v: section_D(Ys[v]) for v in VARIANTS}
    res["D_warm_start"]["note"] = ("First PRs of a product in a repo (merge: no prior closed PR of the deployment; failure: no prior PR "
                                   "with feedback). Models trained on pre-cutoff first PRs, tested after. Owner-cluster bootstrap; "
                                   "'owners_weighted_equally' weights each PR by 1/(its owner's PRs in the subset). Merge models use "
                                   "failure-rate features too, so merge AUCs move slightly with the label.")
    log("D")

    # ---- consistency of the robustness blocks with the mirror on 'any' (point estimates) ----
    mB = mirror["B_fleet_cross_product_within_repo"]
    pairs = []   # (robustness block, E4 computation), both rounded to 4 decimals
    for oname, blk in [("human_reported_failure", res["B_fleet"]["human_reported_failure"]["any"]), ("merged", res["B_fleet"]["merged_label_invariant"])]:
        for s in SC:
            pairs.append((blk["i_pair_weighted"][SNAME[s]]["auc"], mB[oname][SNAME[s]]["cross_product_auc"]))
            pairs.append((blk["i_pair_weighted"]["n_pairs"], mB[oname][SNAME[s]]["n_pairs"]))
    for r_new, r_old in zip(res["C_time_to_trust"]["human_reported_failure"]["any"], mirror["C_time_to_trust"]["human_reported_failure"]):
        for k in ["deployment_record", "repo_record_all_products", "product_record_elsewhere"]:
            pairs.append((r_new["pooled"][k]["auc"], r_old[k]))
    for r_new, r_old in zip(res["C_time_to_trust"]["merged_label_invariant"], mirror["C_time_to_trust"]["merged"]):
        for k in ["deployment_record", "repo_record_all_products", "product_record_elsewhere"]:
            pairs.append((r_new["pooled"][k]["auc"], r_old[k]))
    for oname in ["merged", "human_reported_failure"]:
        for sub in ["all_cold_starts", "cold_starts_where_product_has_history_in_same_owner"]:
            for nm, _ in feature_sets():
                pairs.append((res["D_warm_start"]["any"][oname][sub]["pooled"][nm]["auc"], mirror["D_warm_start"][oname][sub][nm]["auc"]))
    gap = max(abs(a - b) for a, b in pairs)
    res["reproduction"]["robustness_blocks_any_point_estimates_vs_e4"] = {
        "n_checked": len(pairs), "n_identical": int(sum(a == b for a, b in pairs)), "max_abs_diff": r4(gap),
        "note": "fleet AUCs and pair counts are exact sums; C and D AUCs here come from a weighted-level computation rather than "
                "sklearn, so a value may differ by one unit in the 4th decimal through floating-point rounding"}
    assert gap <= 1e-4 + 1e-12
    rB, rD = ref["B_fleet_cross_product_within_repo"], ref["D_warm_start"]
    hB, hD = res["B_fleet"]["human_reported_failure"]["any"]["i_pair_weighted"], res["D_warm_start"]["any"]
    res["reproduction"]["headline_check"] = [
        {"value": "A failure-rate ICC repo / product / noise", "e4_json": [ref["A_repo_vs_product"]["fail_rate_icc_repo_in_multi_agent_repos"][0],
                                                                         ref["A_repo_vs_product"]["fail_rate_icc_product_all_deployments"][0],
                                                                         ref["A_repo_vs_product"]["fail_rate_noise_share_multi_agent_repos"]],
         "rerun_any": [res["A_repo_vs_product"]["fail_rate"]["any"][k]["est"] for k in ["fail_icc_repo_multi_agent_repos",
                                                                                        "fail_icc_product_all_deployments", "fail_noise_share_multi_agent_repos"]]},
        {"value": "B fleet failure AUC: local record / record in other repos / claims",
         "e4_json": [rB["human_reported_failure"][SNAME[s]]["cross_product_auc"] for s in ["s_dep", "s_bur", "s_claims"]],
         "rerun_any": [hB[SNAME[s]]["auc"] for s in ["s_dep", "s_bur", "s_claims"]]},
        {"value": "B fleet failure pairs", "e4_json": rB["human_reported_failure"]["this_products_record_in_this_repo"]["n_pairs"], "rerun_any": hB["n_pairs"]},
        {"value": "C failure AUC of the deployment record by bin", "e4_json": [r["deployment_record"] for r in ref["C_time_to_trust"]["human_reported_failure"]],
         "rerun_any": [r["pooled"]["deployment_record"]["auc"] for r in res["C_time_to_trust"]["human_reported_failure"]["any"]]},
        {"value": "D merge, same-owner history: same-owner / other-owner record / claims",
         "e4_json": [rD["merged"]["cold_starts_where_product_has_history_in_same_owner"][k]["auc"] for k in
                     ["product_record_same_owner_other_repos", "product_record_other_owners", "claims"]],
         "rerun_any": [hD["merged"]["cold_starts_where_product_has_history_in_same_owner"]["pooled"][k]["auc"] for k in
                       ["product_record_same_owner_other_repos", "product_record_other_owners", "claims"]]},
        {"value": "D failure, all first PRs: claims", "e4_json": rD["human_reported_failure"]["all_cold_starts"]["claims"]["auc"],
         "rerun_any": hD["human_reported_failure"]["all_cold_starts"]["pooled"]["claims"]["auc"]}]

    # ---- verdicts ----
    res["criteria"] = CRITERIA
    res["criteria_note"] = ("criteria were written into this file before any section was first run; two additions were made after the "
                            "first run and are labelled where they appear: a clarified criterion for C_not_separable_from_repo, and the "
                            "training-free assurance-flag AUC in D. Neither changes a primary verdict.")
    V = verdicts(res)
    res["summary"] = summary_table(V)
    res["summary_flag_definitions"] = {
        "holds": "criterion met with E4's weighting, per label",
        "survives_third_party_label": "holds on the 'third' label with E4's weighting",
        "survives_other_label": "holds on the 'other' label with E4's weighting",
        "survives_repo_weighting": "holds on the original label with each repository weighted equally (B: version iii; C: each repo's "
                                   "PRs in a bin weighted to sum to 1; D: each owner weighted equally); null where not applicable",
        "survives_third_party_label_and_repo_weighting": "holds on the 'third' label with that same weighting",
        "survives_cap_200_pairs_per_repo, survives_excluding_largest_repo, survives_operator_held_fixed":
            "B only, original label: versions ii, iv and v (same PR user account); every label is in verdicts[].holds_by_weighting",
        "post_run_clarification_holds": "C caveat only: the one-sided criterion in that verdict's post_run_clarification"}
    res["verdicts"] = V
    res["findings"] = findings(res, V)
    order = ["script", "reruns", "description", "label_variants", "settings", "data", "reproduction", "findings", "criteria", "criteria_note",
             "summary", "summary_flag_definitions", "verdicts", "A_repo_vs_product", "B_fleet", "C_time_to_trust", "D_warm_start"]
    res = {k: res[k] for k in order}
    json.dump(res, open(os.path.join(OUT, "robustness_local.json"), "w"), indent=1)
    log("wrote", os.path.join(OUT, "robustness_local.json"))
