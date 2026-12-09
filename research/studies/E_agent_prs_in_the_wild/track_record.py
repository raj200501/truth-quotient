"""Production replication of "track record beats the agent's word" (Study D, D4) on 361k real agent PRs.

Deployment = (agent product, repository). For every closed PR we use only information available when it was OPENED:
  claims        : what the agent's PR description asserts (tests pass / verified / discloses a limitation, length)
  track record  : outcomes of this deployment's earlier PRs that had CLOSED before this PR was opened
                  (merge rate, rate of human-reported failures)  -- Laplace-smoothed
  bureau norm   : the same agent product's outcomes in OTHER repositories, closed before this PR was opened
                  (what a cross-customer bureau would know on day one in a new repo)
  repo culture  : other agents' outcomes in the same repository (a control, not a bureau signal)
Outcomes: merged; a human reported a failure (among PRs that received human feedback).
Evaluation: train on PRs opened before a cutoff, test on PRs opened after; AUC pooled and within-repository.
Outputs: research/studies/E_agent_prs_in_the_wild/results/track_record.json
"""
import json, os
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "results")
A = 2.0  # Laplace pseudo-count


def prior_counts(df, group_cols, prefix):
    """for each PR: counts over PRs in the same group that CLOSED strictly before this PR was OPENED"""
    out = np.zeros((len(df), 4))
    for _, g in df.groupby(group_cols, sort=False):
        idx = g.index.values
        closed = g.closed_t.values
        order = np.argsort(closed)
        ct = closed[order]
        cum = np.cumsum(np.c_[np.ones(len(g)), g.merged.values, g.has_human_feedback.values, (g.human_fail_report & g.has_human_feedback).values][order], axis=0)
        cum = np.vstack([np.zeros(4), cum])
        k = np.searchsorted(ct, g.created_t.values, side="left")
        out[idx] = cum[k]
    return pd.DataFrame(out, columns=[f"{prefix}_n", f"{prefix}_merged", f"{prefix}_fb", f"{prefix}_fail"], index=df.index)


def within_group_auc(y, s, grp):
    num = den = 0.0
    for _, idx in pd.Series(np.arange(len(y))).groupby(np.asarray(grp)):
        yi, si = y[idx.values], s[idx.values]
        pos, neg = si[yi == 1], si[yi == 0]
        if len(pos) and len(neg):
            d = pos[:, None] - neg[None, :]
            num += (d > 0).sum() + 0.5 * (d == 0).sum()
            den += d.size
    return float(num / den) if den else np.nan


if __name__ == "__main__":
    p = pd.read_parquet("data/cache/E/prs.parquet")
    p = p[(p.state == "closed") & p.closed_at.notna()].copy().reset_index(drop=True)
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    p["created_t"] = (pd.to_datetime(p.created_at, utc=True) - epoch).dt.total_seconds().astype("int64")
    p["closed_t"] = (pd.to_datetime(p.closed_at, utc=True) - epoch).dt.total_seconds().astype("int64")
    for c in ["merged", "has_human_feedback", "human_fail_report", "c_assure", "c_disclose", "c_tests_pass", "c_verified"]:
        p[c] = p[c].fillna(False).astype(bool)
    dep = prior_counts(p, ["agent", "repo_url"], "dep")
    agt = prior_counts(p, ["agent"], "agt")       # same agent, all repos
    rep = prior_counts(p, ["repo_url"], "rep")    # all agents, this repo
    X = pd.concat([p, dep, agt, rep], axis=1)
    # bureau norm = same agent in OTHER repos; repo culture = OTHER agents in this repo
    for k in ["n", "merged", "fb", "fail"]:
        X[f"bur_{k}"] = X[f"agt_{k}"] - X[f"dep_{k}"]
        X[f"cul_{k}"] = X[f"rep_{k}"] - X[f"dep_{k}"]
    g_merge = X.merged.mean()
    g_fail = (X.human_fail_report & X.has_human_feedback).sum() / X.has_human_feedback.sum()
    for pre in ["dep", "bur", "cul"]:
        X[f"{pre}_merge_rate"] = (X[f"{pre}_merged"] + A * g_merge) / (X[f"{pre}_n"] + A)
        X[f"{pre}_fail_rate"] = (X[f"{pre}_fail"] + A * g_fail) / (X[f"{pre}_fb"] + A)
        X[f"{pre}_log_n"] = np.log1p(X[f"{pre}_n"])
    X["log_body"] = np.log1p(X.body_len.fillna(0))

    FEATS = {
        "claims_only": ["c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"],
        "track_record_only": ["dep_merge_rate", "dep_fail_rate", "dep_log_n"],
        "bureau_norm_only": ["bur_merge_rate", "bur_fail_rate", "bur_log_n"],
        "repo_culture_only": ["cul_merge_rate", "cul_fail_rate", "cul_log_n"],
        "track_record_plus_claims": ["dep_merge_rate", "dep_fail_rate", "dep_log_n", "c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"],
        "track_plus_bureau": ["dep_merge_rate", "dep_fail_rate", "dep_log_n", "bur_merge_rate", "bur_fail_rate", "bur_log_n"],
        "all": ["dep_merge_rate", "dep_fail_rate", "dep_log_n", "bur_merge_rate", "bur_fail_rate", "bur_log_n", "cul_merge_rate", "cul_fail_rate", "cul_log_n",
                "c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"],
    }
    cutoff = int(pd.Timestamp("2025-10-01").timestamp())
    res = {"n_closed_prs": int(len(X)), "cutoff": "2025-10-01", "laplace": A}
    tasks = {
        # merge: PRs whose deployment already has >= 5 closed PRs (a track record exists)
        "merged | deployment has >=5 prior PRs": (X.dep_n >= 5, "merged"),
        # human-reported failure, among PRs with human feedback, deployment has >= 3 prior PRs with feedback
        "human-reported failure | feedback, deployment has >=3 prior PRs with feedback": (X.has_human_feedback & (X.dep_fb >= 3), "human_fail_report"),
        # cold start: the agent's first PRs in a new repo -> only the bureau norm (other repos) is available
        "merged | cold start (deployment has 0 prior PRs)": (X.dep_n == 0, "merged"),
        "human-reported failure | feedback, cold start": (X.has_human_feedback & (X.dep_fb == 0), "human_fail_report"),
    }
    for name, (mask, ycol) in tasks.items():
        D = X[mask]
        tr, te = D[D.created_t < cutoff], D[D.created_t >= cutoff]
        ytr, yte = tr[ycol].astype(int).values, te[ycol].astype(int).values
        r = {"n_train": int(len(tr)), "n_test": int(len(te)), "test_base_rate": float(yte.mean()), "n_test_repos": int(te.repo_url.nunique())}
        multi = te.groupby("repo_url").agent.transform("nunique") > 1
        for fname, cols in FEATS.items():
            if "cold" in name and fname in ("track_record_only", "track_record_plus_claims", "track_plus_bureau"):
                continue
            m = LogisticRegression(max_iter=2000, C=1.0).fit(tr[cols].astype(float).values, ytr)
            s = m.predict_proba(te[cols].astype(float).values)[:, 1]
            r[fname] = {"auc": round(float(roc_auc_score(yte, s)), 4),
                        "auc_within_repo": round(within_group_auc(yte, s, te.repo_url.values), 4),
                        "auc_within_repo_multi_agent_repos": round(within_group_auc(yte[multi.values], s[multi.values], te.repo_url.values[multi.values]), 4)}
        res[name] = r
        print(f"\n== {name}: train={r['n_train']} test={r['n_test']} base={r['test_base_rate']:.3f} repos={r['n_test_repos']}")
        for fname in FEATS:
            if fname in r:
                v = r[fname]
                print(f"   {fname:28s} AUC={v['auc']:.3f}  within-repo={v['auc_within_repo']:.3f}  within-repo(multi-agent)={v['auc_within_repo_multi_agent_repos']:.3f}")
    # descriptive: does the deployment's early failure rate forecast its later failure rate? (deployment-level validity)
    d2 = X[X.has_human_feedback].sort_values("created_t")
    rows = []
    for (a, rpo), g in d2.groupby(["agent", "repo_url"]):
        if len(g) >= 10:
            h = len(g) // 2
            rows.append({"agent": a, "early_fail": g.human_fail_report.iloc[:h].mean(), "late_fail": g.human_fail_report.iloc[h:].mean(),
                         "early_merge": g.merged.iloc[:h].mean(), "late_merge": g.merged.iloc[h:].mean(),
                         "early_assure": g.c_assure.iloc[:h].mean(), "n": len(g)})
    dd = pd.DataFrame(rows)
    res["deployment_level"] = {
        "n_deployments_with_10plus_feedback_prs": int(len(dd)),
        "corr_early_late_fail_rate": float(dd[["early_fail", "late_fail"]].corr().iloc[0, 1]),
        "corr_early_late_merge_rate": float(dd[["early_merge", "late_merge"]].corr().iloc[0, 1]),
        "corr_early_assure_rate_vs_late_fail_rate": float(dd[["early_assure", "late_fail"]].corr().iloc[0, 1]),
    }
    print(json.dumps(res["deployment_level"], indent=1))
    json.dump(res, open(os.path.join(OUT, "track_record.json"), "w"), indent=1)
