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
     this repo rank which PR draws a failure report (or merges)? Five weightings of the cross-product pairs:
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
    """rate(y | a) - rate(y | not a) with a cluster bootstrap"""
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
    return {"rate_assured": r4(r1), "rate_not_assured": r4(r0), "n_assured": int(a.sum()), "n_not_assured": int((~a).sum()),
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


def verdicts(res):
    V = []
    A_ = res["A_repo_vs_product"]
    for key, o, txt, e4 in [("A_fail_repo_over_product", "fail", "Different products in the same repo share about a third of the variance "
                             "of deployment failure rates; the same product across repos shares much less", "ICC repo 0.33 vs product 0.07"),
                            ("A_merge_repo_over_product", "merge", "Same for merge rates", "ICC repo 0.29 vs product 0.11")]:
        vals, holds = {}, {}
        for v in VARIANTS:
            a = A_["fail_rate"][v] if o == "fail" else A_["merge_rate_label_invariant"]
            vals[v] = {"icc_repo": a[f"{o}_icc_repo_multi_agent_repos"], "icc_product": a[f"{o}_icc_product_all_deployments"],
                       "repo_minus_product": a[f"{o}_repo_minus_product"]}
            holds[v] = bool(_lo(a[f"{o}_repo_minus_product"]["ci95_repo_cluster"]) > 0)
        V.append({"id": key, "statement": txt, "e4": e4, "criterion": CRITERIA[key], "values": vals, "holds": holds,
                  "repo_weighting": "not applicable (deployment-level variance components)"})
    vals, holds = {}, {}
    for v in VARIANTS:
        a = A_["fail_rate"][v]["fail_deployment_specific_remainder"]
        vals[v] = {"remainder": a, "noise_share": A_["fail_rate"][v]["fail_noise_share_multi_agent_repos"]}
        holds[v] = bool(a["ci95_repo_cluster"][0] <= 0.5 and a["ci95_repo_cluster"][1] >= 1 / 3)
    V.append({"id": "A_fail_remainder_third_to_half", "statement": "The rest of the failure-rate variance, roughly a third to a half, "
              "belongs to that product in that repo", "e4": "1 - 0.325 - 0.065 - 0.275 = 0.34", "criterion": CRITERIA["A_fail_remainder_third_to_half"],
              "values": vals, "holds": holds, "repo_weighting": "not applicable",
              "caveat": "the remainder is 1 minus three shares estimated on different deployment sets; it also contains operator effects"})

    Bf, Bm = res["B_fleet"]["human_reported_failure"], res["B_fleet"]["merged_label_invariant"]
    W = ["i_pair_weighted", "ii_cap_200_pairs_per_repo", "iii_repos_weighted_equally", "iv_excluding_largest_repo",
         "v_same_pr_user_account", "v_same_operator_extended_copilot_launcher", "v_complement_different_pr_user_accounts"]

    def bcheck(key, txt, e4, get, test):
        vals = {v: {w: get(Bf[v][w]) for w in W if "n_pairs" in Bf[v][w] and Bf[v][w]["n_pairs"] > 0} for v in VARIANTS}
        holds = {v: {w: bool(test(x)) for w, x in vals[v].items()} for v in VARIANTS}
        V.append({"id": key, "statement": txt, "e4": e4, "criterion": CRITERIA[key], "values": vals, "holds": holds,
                  "survives_third_party_label": holds["third"]["i_pair_weighted"],
                  "survives_repo_weighting": {v: {w: holds[v][w] for w in W[1:4]} for v in VARIANTS},
                  "survives_operator_held_fixed": {v: holds[v].get("v_same_pr_user_account") for v in VARIANTS}})

    bcheck("B_local_ranks", "Inside multi-product repos, the product's record in this repo ranks which product's PR draws a failure report",
           "0.63 [0.56, 0.65]", lambda b: b["this_products_record_in_this_repo"], lambda x: _lo(x["ci95_repo_cluster"]) > 0.5)
    bcheck("B_local_beats_elsewhere", "...better than the product's record in other repos", "+0.18 [0.00, 0.25]",
           lambda b: b["paired_differences"]["local_minus_record_in_other_repos"], lambda x: _lo(x["ci95"]) > 0)
    bcheck("B_local_beats_claims", "...better than the PR's own claims", "+0.05 [0.02, 0.20]",
           lambda b: b["paired_differences"]["local_minus_claims"], lambda x: _lo(x["ci95"]) > 0)
    bcheck("B_elsewhere_no_transfer", "Reputations from elsewhere don't carry over (record in other repos ranks at chance or worse)",
           "0.45 [0.39, 0.57]", lambda b: b["this_products_record_in_other_repos"], lambda x: _lo(x["ci95_repo_cluster"]) <= 0.5)
    vals = {w: Bm[w]["paired_differences"]["local_minus_record_in_other_repos"] for w in W if Bm[w].get("n_pairs", 0) > 0}
    hold = {w: bool(x["ci95"][0] <= 0 <= x["ci95"][1]) for w, x in vals.items()}
    V.append({"id": "B_merge_local_elsewhere_tie", "statement": "For merges, local and elsewhere tie", "e4": "-0.005 n.s.",
              "criterion": CRITERIA["B_merge_local_elsewhere_tie"], "values": {"label_invariant": vals}, "holds": {"label_invariant": hold}})
    vals = {w: Bm[w]["this_products_record_in_this_repo"] for w in W if Bm[w].get("n_pairs", 0) > 0}
    V.append({"id": "B_merge_local_ranks", "statement": "The product's record in this repo ranks which product's PR merges", "e4": "0.59 [0.55, 0.65]",
              "criterion": CRITERIA["B_local_ranks"], "values": {"label_invariant": vals},
              "holds": {"label_invariant": {w: bool(_lo(x["ci95_repo_cluster"]) > 0.5) for w, x in vals.items()}}})

    C = res["C_time_to_trust"]["human_reported_failure"]
    vals, holds, holds_w = {}, {}, {}
    for v in VARIANTS:
        rows = {r["prior_history_bin"]: r for r in C[v]}
        vals[v] = {b: {"pooled": rows[b]["pooled"]["deployment_record"], "repos_weighted_equally": rows[b]["repos_weighted_equally"]["deployment_record"]}
                   for b in ["3-5", "6-10"]}
        holds[v] = bool(all(_lo(rows[b]["pooled"]["deployment_record"]["ci95"]) > 0.5 for b in ["3-5", "6-10"]))
        holds_w[v] = bool(all(_lo(rows[b]["repos_weighted_equally"]["deployment_record"]["ci95"]) > 0.5 for b in ["3-5", "6-10"]))
    V.append({"id": "C_useful_within_handful", "statement": "A deployment's failure record is useful within a handful of PRs",
              "e4": "0.64 (3-5), 0.68 (6-10)", "criterion": CRITERIA["C_useful_within_handful"], "values": vals, "holds": holds,
              "survives_third_party_label": holds["third"], "survives_repo_weighting": holds_w})
    vals, holds, holds_w = {}, {}, {}
    for v in VARIANTS:
        d = {r["prior_history_bin"]: r["pooled"]["paired_differences"]["deployment_record_minus_repo_record_all_products"] for r in C[v]}
        dw = {r["prior_history_bin"]: r["repos_weighted_equally"]["paired_differences"]["deployment_record_minus_repo_record_all_products"] for r in C[v]}
        vals[v] = {"pooled": d, "repos_weighted_equally": dw}
        holds[v] = bool(all(x["ci95"][0] <= 0 <= x["ci95"][1] for x in d.values()))
        holds_w[v] = bool(all(x["ci95"][0] <= 0 <= x["ci95"][1] for x in dw.values()))
    V.append({"id": "C_not_separable_from_repo", "statement": "E4's caveat: the time-to-trust curve alone cannot separate the agent from "
              "the repo (the deployment record does no better than the repo's all-agent record)", "e4": "stated as a caveat; repo record "
              "0.65 (3-5), 0.67 (6-10)", "criterion": CRITERIA["C_not_separable_from_repo"], "values": vals, "holds": holds,
              "survives_third_party_label": holds["third"], "survives_repo_weighting": holds_w})

    D_ = res["D_warm_start"]
    sub, sub_all = "cold_starts_where_product_has_history_in_same_owner", "all_cold_starts"
    vals, holds, holds_w = {}, {}, {}
    for v in VARIANTS:
        p, w = D_[v]["merged"][sub]["pooled"], D_[v]["merged"][sub]["owners_weighted_equally"]
        k = "product_record_same_owner_other_repos_minus_product_record_other_owners"
        vals[v] = {"same_owner": p["product_record_same_owner_other_repos"], "other_owners": p["product_record_other_owners"],
                   "claims": p["claims"], "difference": p["paired_differences"][k], "difference_owners_weighted_equally": w["paired_differences"][k]}
        holds[v], holds_w[v] = bool(_lo(p["paired_differences"][k]["ci95"]) > 0), bool(_lo(w["paired_differences"][k]["ci95"]) > 0)
    V.append({"id": "D_merge_same_owner_over_other_owners", "statement": "Merges: a product's record in the same owner's other repos predicts "
              "its first PRs in a new repo; its record at other owners does not", "e4": "0.65 [0.63, 0.68] vs 0.52 [0.50, 0.55]; claims 0.51",
              "criterion": CRITERIA["D_merge_same_owner_over_other_owners"], "values": vals, "holds": holds,
              "survives_third_party_label": holds["third"], "survives_owner_weighting": holds_w})
    vals, holds, holds_w = {}, {}, {}
    for v in VARIANTS:
        p, w = D_[v]["human_reported_failure"][sub]["pooled"], D_[v]["human_reported_failure"][sub]["owners_weighted_equally"]
        vals[v] = {"pooled": p["product_record_same_owner_other_repos"], "owners_weighted_equally": w["product_record_same_owner_other_repos"]}
        holds[v] = bool(_lo(p["product_record_same_owner_other_repos"]["ci95"]) <= 0.5)
        holds_w[v] = bool(_lo(w["product_record_same_owner_other_repos"]["ci95"]) <= 0.5)
    V.append({"id": "D_fail_no_transfer", "statement": "Failure reports don't transfer across an owner's repos", "e4": "0.51 [0.48, 0.54]",
              "criterion": CRITERIA["D_fail_no_transfer"], "values": vals, "holds": holds,
              "survives_third_party_label": holds["third"], "survives_owner_weighting": holds_w})
    vals, holds, holds_w = {}, {}, {}
    recs = ["product_record_same_owner_other_repos", "product_record_other_owners", "any_product_same_owner_other_repos", "other_products_same_repo"]
    for v in VARIANTS:
        r = D_[v]["human_reported_failure"][sub_all]
        p, w = r["pooled"], r["owners_weighted_equally"]
        ok = lambda q: (_lo(q["claims"]["ci95"]) > 0.5 and all(_lo(q["paired_differences"][f"claims_minus_{x}"]["ci95"]) > 0 for x in recs))  # noqa: E731
        vals[v] = {"claims": p["claims"], "claims_owners_weighted_equally": w["claims"], "assured_vs_not": r["assured_vs_not"],
                   "claims_minus_records": {x: p["paired_differences"][f"claims_minus_{x}"] for x in recs},
                   "claims_model_coefficients": r["claims_model_coefficients"]}
        wrong_way = _lo(r["assured_vs_not"]["ci95_owner_cluster"]) > 0
        holds[v], holds_w[v] = bool(ok(p) and wrong_way), bool(ok(w) and wrong_way)
    V.append({"id": "D_fail_claims_strongest_wrong_way", "statement": "At cold start the strongest failure signal is the agent's own assurance, "
              "and it points the wrong way (more assurance, more failures)", "e4": "claims 0.61 [0.59, 0.63]",
              "criterion": CRITERIA["D_fail_claims_strongest_wrong_way"], "values": vals, "holds": holds,
              "survives_third_party_label": holds["third"], "survives_owner_weighting": holds_w})
    return V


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
    res["data"]["by_label"] = {v: {"global_failure_rate_given_feedback": r4(Ys[v].attrs["global_fail_rate"]),
                                   "test_period_failure_rate_given_feedback": r4(split(Ys[v])[1].fail.sum() / split(Ys[v])[1].has_human_feedback.sum()),
                                   "test_period_prs_with_feedback": int(split(Ys[v])[1].has_human_feedback.sum())} for v in VARIANTS}

    # ---- reproduction of local_reliability.json on the 'any' label ----
    ref = json.load(open(os.path.join(OUT, "local_reliability.json")))
    mirror = e4_mirror(Ys["any"])
    nleaf, bad = compare(mirror, ref)
    res["reproduction"] = {"records_rebuilt_on_any_equal_cached_e4_features": rec_any_equal,
                           "local_reliability_json_leaves_compared": nleaf, "mismatches": bad, "reproduces_exactly": not bad,
                           "method": "local_reliability.py's computations with its own helpers and bootstrap sizes (B=1000 fleet, "
                                     "B=300 warm start) on records rebuilt here; the robustness blocks below use B=2000 and repo-sorted "
                                     "cluster order, so their 'any' intervals differ slightly from the E4 intervals while point "
                                     "estimates are identical (checked below)"}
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
    ok = []
    for oname, blk in [("human_reported_failure", res["B_fleet"]["human_reported_failure"]["any"]), ("merged", res["B_fleet"]["merged_label_invariant"])]:
        for s in SC:
            ok.append(blk["i_pair_weighted"][SNAME[s]]["auc"] == mB[oname][SNAME[s]]["cross_product_auc"])
            ok.append(blk["i_pair_weighted"]["n_pairs"] == mB[oname][SNAME[s]]["n_pairs"])
    for r_new, r_old in zip(res["C_time_to_trust"]["human_reported_failure"]["any"], mirror["C_time_to_trust"]["human_reported_failure"]):
        for k in ["deployment_record", "repo_record_all_products", "product_record_elsewhere"]:
            ok.append(r_new["pooled"][k]["auc"] == r_old[k])
    for r_new, r_old in zip(res["C_time_to_trust"]["merged_label_invariant"], mirror["C_time_to_trust"]["merged"]):
        for k in ["deployment_record", "repo_record_all_products", "product_record_elsewhere"]:
            ok.append(r_new["pooled"][k]["auc"] == r_old[k])
    for oname in ["merged", "human_reported_failure"]:
        for sub in ["all_cold_starts", "cold_starts_where_product_has_history_in_same_owner"]:
            for nm, _ in feature_sets():
                ok.append(res["D_warm_start"]["any"][oname][sub]["pooled"][nm]["auc"] == mirror["D_warm_start"][oname][sub][nm]["auc"])
    res["reproduction"]["robustness_blocks_any_point_estimates_equal_e4"] = {"n_checked": len(ok), "all_equal": bool(all(ok))}
    assert all(ok)

    # ---- verdicts ----
    res["criteria"] = CRITERIA
    res["verdicts"] = verdicts(res)
    json.dump(res, open(os.path.join(OUT, "robustness_local.json"), "w"), indent=1)
    log("wrote", os.path.join(OUT, "robustness_local.json"))
