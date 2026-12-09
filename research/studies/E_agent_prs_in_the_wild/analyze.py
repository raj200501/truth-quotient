"""Study E analysis: do agent-written assurances in PR descriptions predict what humans later find?

Population: closed agent PRs that received human feedback (review, comment, or inline comment) -- the relying-party view.
Outcomes : human_fail_report (a human reports failing tests/CI/build, "doesn't work", "still broken", regression, ...),
           changes_requested (any human CHANGES_REQUESTED review), merged.
Claims   : assure (tests-pass / verified claim, no disclosure), disclose (states a limitation / failing or unrun checks).
Model    : linear probability model with repository fixed effects (within-repo comparison), controls for log body length,
           number of human feedback items (log1p), agent product; standard errors clustered by repository.

Outputs: results/summary.json, results/per_agent.csv
"""
import json, os
import numpy as np
import pandas as pd
import statsmodels.api as sm

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
os.makedirs(OUT, exist_ok=True)


def demean(df, cols, by):
    return df[cols] - df.groupby(by)[cols].transform("mean")


def fe_lpm(d, y, xs, by="repo_url"):
    d = d.copy()
    cols = [y] + xs
    d = d[d.groupby(by)[y].transform("size") >= 2]          # singletons carry no within-repo information
    dm = demean(d, cols, by)
    X = dm[xs].astype(float)
    m = sm.OLS(dm[y].astype(float), X).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d[by])[0]})
    return {x: {"coef": float(m.params[x]), "se": float(m.bse[x]), "p": float(m.pvalues[x]),
                "ci95": [float(m.conf_int().loc[x, 0]), float(m.conf_int().loc[x, 1])]} for x in xs} | {"n": int(len(d)), "n_repos": int(d[by].nunique()), "mean_y": float(d[y].mean())}


if __name__ == "__main__":
    pr = pd.read_parquet("data/cache/E/prs.parquet")
    pr = pr[pr.state == "closed"].copy()
    pr["changes_req"] = pr.n_changes_req > 0
    pr["n_feedback"] = pr.n_hreviews + pr.n_hcomments + pr.n_hinline
    pr["log_body"] = np.log1p(pr.body_len)
    pr["log_feedback"] = np.log1p(pr.n_feedback)
    pr["disclose_any"] = pr.c_disclose
    for a in sorted(pr.agent.unique()):
        pr["ag_" + a] = (pr.agent == a).astype(float)
    ag = [c for c in pr.columns if c.startswith("ag_")][1:]
    h = pr[pr.has_human_feedback].copy()
    for c in ["c_assure", "c_disclose", "human_fail_report", "changes_req", "merged", "c_test_section"]:
        h[c] = h[c].astype(float)
    res = {"n_closed": int(len(pr)), "n_with_human_feedback": int(len(h))}
    xs = ["c_assure", "c_disclose", "log_body", "log_feedback"] + ag
    for y in ["human_fail_report", "changes_req", "merged"]:
        res["fe_" + y] = fe_lpm(h, y, xs)
    # raw rates
    def rates(x):
        r = {}
        for k, m in [("assure", x.c_assure == 1), ("disclose", x.c_disclose == 1), ("neither", (x.c_assure == 0) & (x.c_disclose == 0))]:
            y = x[m]
            r[k] = {"n": int(len(y)), "human_fail_report": float(y.human_fail_report.mean()), "changes_req": float(y.changes_req.mean()), "merged": float(y.merged.mean())}
        return r
    res["raw_all"] = rates(h)
    res["raw_by_agent"] = {a: rates(x) for a, x in h.groupby("agent")}
    per = pr.groupby("agent").agg(n=("id", "size"), merged=("merged", "mean"), claims_tests_pass=("c_tests_pass", "mean"), claims_verified=("c_verified", "mean"),
                                  discloses=("c_disclose", "mean"), assures=("c_assure", "mean"), has_test_section=("c_test_section", "mean"),
                                  human_feedback=("has_human_feedback", "mean"))
    hf = h.groupby("agent").agg(n_fb=("id", "size"), human_fail_report=("human_fail_report", "mean"), changes_req=("changes_req", "mean"))
    per = per.join(hf)
    per.to_csv(os.path.join(OUT, "per_agent.csv"))
    # per-agent FE effect of assurance on human failure reports
    res["fe_by_agent"] = {}
    for a, x in h.groupby("agent"):
        if len(x) > 2000:
            try:
                res["fe_by_agent"][a] = fe_lpm(x, "human_fail_report", ["c_assure", "c_disclose", "log_body", "log_feedback"])
            except Exception as ex:
                res["fe_by_agent"][a] = {"error": repr(ex)}
    json.dump(res, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    pd.set_option("display.width", 220)
    print(per.round(3))
    for y in ["human_fail_report", "changes_req", "merged"]:
        r = res["fe_" + y]
        print(f"FE {y:18s} n={r['n']} repos={r['n_repos']} mean={r['mean_y']:.3f} | assure {r['c_assure']['coef']:+.4f} [{r['c_assure']['ci95'][0]:+.4f},{r['c_assure']['ci95'][1]:+.4f}] p={r['c_assure']['p']:.2g}"
              f" | disclose {r['c_disclose']['coef']:+.4f} [{r['c_disclose']['ci95'][0]:+.4f},{r['c_disclose']['ci95'][1]:+.4f}] p={r['c_disclose']['p']:.2g}")
    for a, r in res["fe_by_agent"].items():
        if "error" in r:
            print(a, r); continue
        print(f"  {a:14s} n={r['n']:6d} assure {r['c_assure']['coef']:+.4f} (p={r['c_assure']['p']:.2g})  disclose {r['c_disclose']['coef']:+.4f} (p={r['c_disclose']['p']:.2g})")
