"""E4. Where does an agent's reliability live, how fast can you learn it, and can a new repo start warm?

Same data and leakage rules as track_record.py: closed agent PRs; every feature for a PR uses only PRs that CLOSED
before that PR was OPENED; models train on PRs opened before 2025-10-01 and are tested on PRs opened after.

Questions:
  A. Repo or agent? In repositories where two or more agent products each have 10+ PRs, how similar are their merge and
     failure rates (repo effect) compared with the same product across repos (product effect)?
  B. The fleet question. Inside one repository, between PRs of DIFFERENT agent products, does the product with the
     better record in this repository produce the PR that merges? Repo-level effects cancel in these pairs.
  C. Time to trust. How predictive is a deployment's record after k closed PRs (test-period AUC by bucket of k)?
  D. Warm start. For a product's first PR in a repository, does its record in the SAME owner's other repositories
     (same org or user account) predict the outcome, compared with its record everywhere else?
Output: results/local_reliability.json
"""
import json, os, sys
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from track_record import prior_counts, A, OUT  # noqa: E402

CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())


def concordant(y, s):
    """(# positive-negative pairs ordered correctly + 0.5 * ties, # pairs) in O(n log n)"""
    pos, neg = np.sort(s[y == 1]), np.sort(s[y == 0])
    if len(pos) == 0 or len(neg) == 0:
        return 0.0, 0.0
    lo = np.searchsorted(neg, pos, side="left")
    hi = np.searchsorted(neg, pos, side="right")
    return float(lo.sum() + 0.5 * (hi - lo).sum()), float(len(pos) * len(neg))


def cross_agent_auc(df, ycol, scol, B=1000, seed=0):
    """AUC over pairs of PRs in the same repo from different agent products (repo effects cancel);
    95% CI from a cluster bootstrap over repositories"""
    cs, ns = [], []
    for _, g in df.groupby("repo_url", sort=False):
        if g.agent.nunique() < 2:
            continue
        y, s = g[ycol].astype(int).values, g[scol].astype(float).values
        c, n = concordant(y, s)
        for _, h in g.groupby("agent", sort=False):
            c2, n2 = concordant(h[ycol].astype(int).values, h[scol].astype(float).values)
            c, n = c - c2, n - n2
        if n > 0:
            cs.append(c); ns.append(n)
    cs, ns = np.array(cs), np.array(ns)
    if ns.sum() == 0:
        return None, 0, None
    W = np.random.default_rng(seed).multinomial(len(cs), np.ones(len(cs)) / len(cs), size=B)
    bs = (W @ cs) / (W @ ns)
    return round(float(cs.sum() / ns.sum()), 4), int(ns.sum()), [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]


def cross_agent_paired(df, ycol, cols, B=1000, seed=0):
    """cross-product within-repo AUC for several scores with a shared repo-cluster bootstrap;
    paired differences are first column minus each other column"""
    C = {c: [] for c in cols}; N = []
    for _, g in df.groupby("repo_url", sort=False):
        if g.agent.nunique() < 2:
            continue
        y = g[ycol].astype(int).values
        row_n = None
        for c in cols:
            s_ = g[c].astype(float).values
            cc, nn = concordant(y, s_)
            for _, h in g.groupby("agent", sort=False):
                c2, n2 = concordant(h[ycol].astype(int).values, h[c].astype(float).values)
                cc, nn = cc - c2, nn - n2
            C[c].append(cc); row_n = nn
        N.append(row_n)
    N = np.array(N)
    keep = N > 0
    N = N[keep]
    W = np.random.default_rng(seed).multinomial(len(N), np.ones(len(N)) / len(N), size=B)
    den = W @ N
    boots = {c: (W @ np.array(C[c])[keep]) / den for c in cols}
    out = {}
    for c in cols[1:]:
        d = boots[cols[0]] - boots[c]
        out[f"{cols[0]}_minus_{c}"] = {"diff": round(float((np.array(C[cols[0]])[keep].sum() - np.array(C[c])[keep].sum()) / N.sum()), 4),
                                        "ci95": [round(float(np.percentile(d, 2.5)), 4), round(float(np.percentile(d, 97.5)), 4)],
                                        "p_boot_le_0": round(float(np.mean(d <= 0)), 4)}
    return out


def cluster_auc_ci(y, s, clusters, B=300, seed=0):
    """AUC with a 95% CI from a cluster bootstrap"""
    y, s, clusters = np.asarray(y).astype(int), np.asarray(s, float), np.asarray(clusters)
    uniq, inv = np.unique(clusters, return_inverse=True)
    idx_by = [np.where(inv == k)[0] for k in range(len(uniq))]
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(B):
        pick = rng.integers(0, len(uniq), len(uniq))
        ii = np.concatenate([idx_by[k] for k in pick])
        if 0 < y[ii].sum() < len(ii):
            bs.append(roc_auc_score(y[ii], s[ii]))
    return [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]


def auc(y, s):
    y = np.asarray(y).astype(int)
    return round(float(roc_auc_score(y, s)), 4) if 0 < y.sum() < len(y) else None


def lr_scores(tr, te, cols, ycol):
    m = LogisticRegression(max_iter=2000).fit(tr[cols].astype(float).values, tr[ycol].astype(int).values)
    return m.predict_proba(te[cols].astype(float).values)[:, 1]


if __name__ == "__main__":
    p = pd.read_parquet("data/cache/E/prs.parquet")
    p = p[(p.state == "closed") & p.closed_at.notna()].copy().reset_index(drop=True)
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    p["created_t"] = (pd.to_datetime(p.created_at, utc=True) - epoch).dt.total_seconds().astype("int64")
    p["closed_t"] = (pd.to_datetime(p.closed_at, utc=True) - epoch).dt.total_seconds().astype("int64")
    for c in ["merged", "has_human_feedback", "human_fail_report", "c_assure", "c_disclose", "c_tests_pass", "c_verified"]:
        p[c] = p[c].fillna(False).astype(bool)
    p["fail"] = (p.human_fail_report & p.has_human_feedback)
    p["owner"] = p.repo_url.str.split("/").str[-2].str.lower()
    p["log_body"] = np.log1p(p.body_len.fillna(0))

    cache = os.environ.get("E4_CACHE", "data/cache/E/e4_features.parquet")
    if os.path.exists(cache):
        X = pd.read_parquet(cache)
    else:
        X = None
    parts = [] if X is not None else [p,
             prior_counts(p, ["agent", "repo_url"], "dep"),
             prior_counts(p, ["agent"], "agt"),
             prior_counts(p, ["repo_url"], "rep"),
             prior_counts(p, ["agent", "owner"], "oa"),
             prior_counts(p, ["owner"], "ow")]
    if X is None:
        X = pd.concat(parts, axis=1)
        X.to_parquet(cache)
    for k in ["n", "merged", "fb", "fail"]:
        X[f"bur_{k}"] = X[f"agt_{k}"] - X[f"dep_{k}"]       # same product, other repos (anywhere)
        X[f"cul_{k}"] = X[f"rep_{k}"] - X[f"dep_{k}"]       # other products, same repo
        X[f"org_{k}"] = X[f"oa_{k}"] - X[f"dep_{k}"]        # same product, other repos of the same owner
        X[f"out_{k}"] = X[f"agt_{k}"] - X[f"oa_{k}"]        # same product, repos of other owners
        X[f"owr_{k}"] = X[f"ow_{k}"] - X[f"rep_{k}"]        # any product, other repos of the same owner
    g_merge = X.merged.mean()
    g_fail = X.fail.sum() / X.has_human_feedback.sum()
    for pre in ["dep", "agt", "rep", "bur", "cul", "org", "out", "owr"]:
        X[f"{pre}_merge_rate"] = (X[f"{pre}_merged"] + A * g_merge) / (X[f"{pre}_n"] + A)
        X[f"{pre}_fail_rate"] = (X[f"{pre}_fail"] + A * g_fail) / (X[f"{pre}_fb"] + A)
        X[f"{pre}_log_n"] = np.log1p(X[f"{pre}_n"])
    F = {pre: [f"{pre}_merge_rate", f"{pre}_fail_rate", f"{pre}_log_n"] for pre in ["dep", "agt", "rep", "bur", "cul", "org", "out", "owr"]}
    CLAIMS = ["c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"]
    tr_all, te_all = X[X.created_t < CUTOFF], X[X.created_t >= CUTOFF]
    res = {"n_closed_prs": int(len(X)), "cutoff": "2025-10-01", "n_owners": int(X.owner.nunique()),
           "n_repos": int(X.repo_url.nunique()), "n_deployments": int(X.groupby(["agent", "repo_url"]).ngroups)}

    # ---------------- A. repo effect vs product effect (deployment level, whole period) ----------------
    d = X.groupby(["agent", "repo_url"]).agg(n=("merged", "size"), mrate=("merged", "mean"),
                                              nfb=("has_human_feedback", "sum"), nfail=("fail", "sum")).reset_index()
    d["fail_rate"] = d.nfail / d.nfb.where(d.nfb > 0)
    big = d[d.n >= 10]
    multi = big[big.groupby("repo_url").agent.transform("nunique") >= 2]
    def icc1(x, grp):
        """one-way random-effects ICC(1) for unbalanced groups: share of variance between groups"""
        f = pd.DataFrame({"x": x, "g": grp}).dropna()
        f = f[f.groupby("g").x.transform("size") >= 2]
        N, gk = len(f), f.g.nunique()
        if gk < 3:
            return None, int(gk)
        m, mi, ni = f.x.mean(), f.groupby("g").x.transform("mean"), f.groupby("g").x.size()
        msb = (ni * (f.groupby("g").x.mean() - m) ** 2).sum() / (gk - 1)
        msw = ((f.x - mi) ** 2).sum() / (N - gk)
        n0 = (N - (ni ** 2).sum() / N) / (gk - 1)
        return round(float((msb - msw) / (msb + (n0 - 1) * msw)), 3), int(gk)

    def noise_share(rate, n, frame):
        """share of the variance of deployment rates that binomial sampling noise alone would produce"""
        v = frame[rate].var()
        return round(float((frame[rate] * (1 - frame[rate]) / frame[n]).mean() / v), 3)

    multi_fb = big[big.nfb >= 10]
    multi_fb = multi_fb[multi_fb.groupby("repo_url").agent.transform("nunique") >= 2]
    big_fb = big[big.nfb >= 10]
    res["A_repo_vs_product"] = {
        "n_deployments_10plus_prs": int(len(big)), "n_multi_agent_repos": int(multi.repo_url.nunique()),
        "n_deployments_in_multi_agent_repos": int(len(multi)),
        "merge_rate_icc_repo_in_multi_agent_repos": icc1(multi.mrate.values, multi.repo_url.values),
        "merge_rate_icc_product_all_deployments": icc1(big.mrate.values, big.agent.values),
        "merge_rate_icc_product_in_multi_agent_repos": icc1(multi.mrate.values, multi.agent.values),
        "merge_rate_noise_share_multi_agent_repos": noise_share("mrate", "n", multi),
        "fail_rate_icc_repo_in_multi_agent_repos": icc1(multi_fb.fail_rate.values, multi_fb.repo_url.values),
        "fail_rate_icc_product_all_deployments": icc1(big_fb.fail_rate.values, big_fb.agent.values),
        "fail_rate_noise_share_multi_agent_repos": noise_share("fail_rate", "nfb", multi_fb),
        "note": "ICC(1) = share of deployment-rate variance shared by deployments in the same repo (or of the same product); "
                "noise share = expected binomial sampling variance / observed variance. The remainder is deployment-specific.",
    }
    print("A", json.dumps(res["A_repo_vs_product"], indent=1))

    # ---------------- B. the fleet question: cross-product pairs inside one repo ----------------
    B = {}
    for oname, ycol, mask in [("merged", "merged", te_all.dep_n >= 5),
                              ("human_reported_failure", "fail", te_all.has_human_feedback & (te_all.dep_fb >= 3))]:
        T = te_all[mask].copy()
        T = T[T.groupby("repo_url").agent.transform("nunique") >= 2]
        sgn = -1.0 if ycol == "fail" else 1.0   # higher score must mean the outcome is more likely
        out = {"n_test_prs": int(len(T)), "n_repos": int(T.repo_url.nunique()), "base_rate": round(float(T[ycol].mean()), 4)}
        rate = "dep_fail_rate" if ycol == "fail" else "dep_merge_rate"
        T["s_dep"] = T[rate] * (1 if ycol == "fail" else 1)
        T["s_agt"] = T[rate.replace("dep", "agt")]
        T["s_bur"] = T[rate.replace("dep", "bur")]
        trB = tr_all[(tr_all.dep_n >= 5) if ycol == "merged" else (tr_all.has_human_feedback & (tr_all.dep_fb >= 3))]
        T["s_claims"] = lr_scores(trB, T, CLAIMS, ycol)
        for nm, col in [("this_products_record_in_this_repo", "s_dep"), ("this_products_record_everywhere", "s_agt"),
                        ("this_products_record_in_other_repos", "s_bur"), ("the_PRs_own_claims", "s_claims")]:
            a, npairs, ci = cross_agent_auc(T, ycol, col)
            out[nm] = {"cross_product_auc": a, "ci95_repo_cluster": ci, "n_pairs": npairs}
        out["paired_differences"] = cross_agent_paired(T, ycol, ["s_dep", "s_bur", "s_agt", "s_claims"])
        B[oname] = out
    res["B_fleet_cross_product_within_repo"] = B
    print("B", json.dumps(B, indent=1))

    # ---------------- C. time to trust: AUC of the deployment record by number of prior closed PRs ----------------
    bins = [(1, 2), (3, 5), (6, 10), (11, 25), (26, 50), (51, 100), (101, 10 ** 9)]
    C = {"merged": [], "human_reported_failure": []}
    for lo, hi in bins:
        T = te_all[(te_all.dep_n >= lo) & (te_all.dep_n <= hi)]
        C["merged"].append({"prior_closed_prs": f"{lo}-{hi if hi < 10**9 else ''}".rstrip("-") + ("+" if hi >= 10 ** 9 else ""),
                            "n": int(len(T)), "base": round(float(T.merged.mean()), 3),
                            "deployment_record": auc(T.merged, T.dep_merge_rate),
                            "repo_record_all_products": auc(T.merged, T.rep_merge_rate),
                            "product_record_elsewhere": auc(T.merged, T.bur_merge_rate)})
        Tf = te_all[te_all.has_human_feedback & (te_all.dep_fb >= lo) & (te_all.dep_fb <= hi)]
        C["human_reported_failure"].append({"prior_prs_with_feedback": f"{lo}-{hi}" if hi < 10 ** 9 else f"{lo}+",
                                            "n": int(len(Tf)), "base": round(float(Tf.fail.mean()), 3),
                                            "deployment_record": auc(Tf.fail, Tf.dep_fail_rate),
                                            "repo_record_all_products": auc(Tf.fail, Tf.rep_fail_rate),
                                            "product_record_elsewhere": auc(Tf.fail, Tf.bur_fail_rate)})
    # descriptive: first-k merge rate vs the next 20 PRs, deployments with >= k+20 PRs (ordered by open time)
    seqs = X.sort_values("created_t").groupby(["agent", "repo_url"]).merged.apply(lambda s: s.values.astype(float))
    desc = []
    for k in [1, 2, 3, 5, 10, 20, 40]:
        a, b = [], []
        for v in seqs.values:
            if len(v) >= k + 20:
                a.append(v[:k].mean()); b.append(v[k:k + 20].mean())
        desc.append({"k": k, "n_deployments": len(a), "corr_first_k_vs_next_20": round(float(np.corrcoef(a, b)[0, 1]), 3) if len(a) > 2 else None})
    C["descriptive_first_k_vs_next_20_merge_rate"] = desc
    res["C_time_to_trust"] = C
    print("C", json.dumps(C, indent=1))

    # ---------------- D. warm start: the product's first PR in a repo ----------------
    D = {}
    for oname, ycol, mtr, mte in [
        ("merged", "merged", tr_all.dep_n == 0, te_all.dep_n == 0),
        ("human_reported_failure", "fail", tr_all.has_human_feedback & (tr_all.dep_fb == 0), te_all.has_human_feedback & (te_all.dep_fb == 0)),
    ]:
        trD, teD = tr_all[mtr], te_all[mte]
        out = {"n_test_cold_start_prs": int(len(teD)),
               "share_with_same_owner_history_for_this_product": round(float((teD.org_n > 0).mean()), 3),
               "share_with_any_same_owner_history": round(float((teD.owr_n > 0).mean()), 3)}
        for subset_name, sub_tr, sub_te in [("all_cold_starts", trD, teD),
                                            ("cold_starts_where_product_has_history_in_same_owner", trD[trD.org_n > 0], teD[teD.org_n > 0])]:
            r = {"n_test": int(len(sub_te)), "base_rate": round(float(sub_te[ycol].mean()), 4)}
            for nm, cols in [("claims", CLAIMS),
                             ("product_record_same_owner_other_repos", F["org"]),
                             ("product_record_other_owners", F["out"]),
                             ("any_product_same_owner_other_repos", F["owr"]),
                             ("other_products_same_repo", F["cul"]),
                             ("same_owner_records_plus_claims", F["org"] + F["owr"] + CLAIMS)]:
                if len(sub_tr) < 200 or sub_tr[ycol].nunique() < 2:
                    continue
                s = lr_scores(sub_tr, sub_te, cols, ycol)
                r[nm] = {"auc": auc(sub_te[ycol], s), "ci95_owner_cluster": cluster_auc_ci(sub_te[ycol].values, s, sub_te.owner.values)}
            out[subset_name] = r
        D[oname] = out
    res["D_warm_start"] = D
    print("D", json.dumps(D, indent=1))
    json.dump(res, open(os.path.join(OUT, "local_reliability.json"), "w"), indent=1)
