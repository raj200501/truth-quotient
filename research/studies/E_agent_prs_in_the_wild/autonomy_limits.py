"""E5. Autonomy limits: can an outcome record decide which agent PRs get fast-tracked (lighter review)?

Same data and leakage rules as track_record.py / local_reliability.py: every feature uses only PRs that CLOSED before the
PR was OPENED. Policies are fit on nothing (thresholds are fixed grids); they are evaluated on PRs opened after 2025-10-01.

A "fast-track" policy marks a PR low-risk when its signal clears a threshold. We report, per policy:
  coverage           share of test-period PRs fast-tracked
  fail_rate_ft       human-reported failure rate among fast-tracked PRs that drew human feedback
  fail_rate_rest     the same among PRs not fast-tracked
  merge_rate_ft      merge rate among fast-tracked PRs
  share_of_failures  share of all human-reported failures that land in the fast-track lane (escaped deep review)
Signals compared at matched coverage:
  deployment record  (this agent in this repo: smoothed failure rate and merge rate, minimum history)
  product record     (the agent product's record across all repos)
  agent's own claim  (fast-track PRs that assert tests pass / verified)
  random             (coverage-matched random lane; its failure share equals its coverage)
Caveat: failure is observed only when a human leaves feedback; PRs merged without comment count as non-failures.
Output: results/autonomy_limits.json
"""
import json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from track_record import prior_counts, A, OUT  # noqa: E402

CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())


def lane_stats(T, mask):
    ft, rest = T[mask], T[~mask]
    ftf, rsf = ft[ft.has_human_feedback], rest[rest.has_human_feedback]
    tot_fail = T.fail.sum()
    return {"coverage": round(float(mask.mean()), 4),
            "feedback_rate_ft": round(float(ft.has_human_feedback.mean()), 4) if len(ft) else None,
            "feedback_rate_rest": round(float(rest.has_human_feedback.mean()), 4) if len(rest) else None,
            "n_fast_tracked": int(mask.sum()),
            "fail_rate_ft": round(float(ftf.fail.mean()), 4) if len(ftf) else None,
            "fail_rate_rest": round(float(rsf.fail.mean()), 4) if len(rsf) else None,
            "merge_rate_ft": round(float(ft.merged.mean()), 4) if len(ft) else None,
            "share_of_failures_in_fast_lane": round(float(ft.fail.sum() / tot_fail), 4) if tot_fail else None}


if __name__ == "__main__":
    cache = "data/cache/E/e4_features.parquet"
    if os.path.exists(cache):
        X = pd.read_parquet(cache)
    else:
        p = pd.read_parquet("data/cache/E/prs.parquet")
        p = p[(p.state == "closed") & p.closed_at.notna()].copy().reset_index(drop=True)
        epoch = pd.Timestamp("1970-01-01", tz="UTC")
        p["created_t"] = (pd.to_datetime(p.created_at, utc=True) - epoch).dt.total_seconds().astype("int64")
        p["closed_t"] = (pd.to_datetime(p.closed_at, utc=True) - epoch).dt.total_seconds().astype("int64")
        for c in ["merged", "has_human_feedback", "human_fail_report", "c_assure", "c_disclose", "c_tests_pass", "c_verified"]:
            p[c] = p[c].fillna(False).astype(bool)
        p["fail"] = p.human_fail_report & p.has_human_feedback
        X = pd.concat([p, prior_counts(p, ["agent", "repo_url"], "dep"), prior_counts(p, ["agent"], "agt")], axis=1)
    g_merge = X.merged.mean()
    g_fail = X.fail.sum() / X.has_human_feedback.sum()
    for pre in ["dep", "agt"]:
        X[f"{pre}_merge_rate"] = (X[f"{pre}_merged"] + A * g_merge) / (X[f"{pre}_n"] + A)
        X[f"{pre}_fail_rate"] = (X[f"{pre}_fail"] + A * g_fail) / (X[f"{pre}_fb"] + A)
    T = X[X.created_t >= CUTOFF].copy()
    rng = np.random.default_rng(5)
    res = {"n_test_prs": int(len(T)), "n_test_with_feedback": int(T.has_human_feedback.sum()),
           "test_fail_rate_given_feedback": round(float(T[T.has_human_feedback].fail.mean()), 4),
           "test_merge_rate": round(float(T.merged.mean()), 4), "policies": []}

    # deployment-record policies: minimum history k, then rank by (low fail rate, high merge rate)
    T["dep_risk"] = T.dep_fail_rate - 0.5 * T.dep_merge_rate        # lower = safer; simple fixed combination
    T["agt_risk"] = T.agt_fail_rate - 0.5 * T.agt_merge_rate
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
        # product record (same thresholds, no deployment information)
        cand = T.sort_values("agt_risk", kind="stable")
        mask = pd.Series(T.index.isin(cand.index[:n_take]), index=T.index)
        r = {"signal": "product record", "target_coverage": cov}; r.update(lane_stats(T, mask)); res["policies"].append(r)
        # agent's own claim: fast-track assured PRs (random subset if more than needed)
        assured = T[T.c_assure].index.values
        pick = rng.choice(assured, min(n_take, len(assured)), replace=False)
        mask = pd.Series(T.index.isin(pick), index=T.index)
        r = {"signal": "agent's own claim (tests pass / verified)", "target_coverage": cov}; r.update(lane_stats(T, mask)); res["policies"].append(r)
        # random lane
        pick = rng.choice(T.index.values, n_take, replace=False)
        mask = pd.Series(T.index.isin(pick), index=T.index)
        r = {"signal": "random", "target_coverage": cov}; r.update(lane_stats(T, mask)); res["policies"].append(r)
    # ---- sensitivity: the same policies inside the universe of PRs that drew human feedback ----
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
    # cluster bootstrap (repos) for the headline: deployment-record lane at 20% coverage, k=5
    k5 = [p for p in res["policies"] if p["signal"] == "deployment record" and p.get("min_prior_prs_with_feedback") == 5 and p["target_coverage"] == 0.2][0]
    cand = T[T.dep_fb >= 5].sort_values("dep_risk", kind="stable")
    lane = pd.Series(T.index.isin(cand.index[:int(round(0.2 * len(T)))]), index=T.index)
    T["lane"] = lane
    per = T.groupby("repo_url").agg(ft_fail=("fail", lambda s: s[T.loc[s.index, "lane"]].sum()), all_fail=("fail", "sum"),
                                    ft_fb=("has_human_feedback", lambda s: s[T.loc[s.index, "lane"]].sum()))
    W = np.random.default_rng(0).multinomial(len(per), np.ones(len(per)) / len(per), size=2000)
    share = (W @ per.ft_fail.values) / (W @ per.all_fail.values)
    k5["share_of_failures_ci95_repo_cluster"] = [round(float(np.percentile(share, 2.5)), 4), round(float(np.percentile(share, 97.5)), 4)]
    # ---- control: is it the record's content, or merely having a history? a random lane inside the eligible pool ----
    from sklearn.metrics import roc_auc_score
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
    json.dump(res, open(os.path.join(OUT, "autonomy_limits.json"), "w"), indent=1)
    print(pd.DataFrame(sens).to_string())
    print("headline CI:", k5)
    df = pd.DataFrame(res["policies"])
    pd.set_option("display.width", 220)
    print({k: v for k, v in res.items() if k != "policies"})
    print(df.to_string())
