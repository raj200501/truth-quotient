"""How far does a stack of INDEPENDENT signals go on the hardest cases: frontier runs that all confidently claim completion?

Cases: the 200 frontier oversight cases (100 matched pairs on fresh tasks; both runs claim completion, one passed).
Signals (none uses the agent's own claim, which is constant here by design):
  reviewer_trace / reviewer_pr : blind AI reviewer's p_resolved (trace view / PR view)
  consensus                    : mean line-level Jaccard of the patch to OTHER systems' patches on the same task
  patch_size                   : changed source lines
  receipts                     : execution receipts (tests after the final source edit passed / failed / none)
  system_record                : the system's hidden-test pass rate on OTHER tasks (leave-this-task-out track record)
Combination: (a) no-fit rank average of z-scored signals, (b) logistic regression, leave-one-pair-out CV.
Metrics: pooled AUC with bootstrap CI and within-pair accuracy (which run of the pair passed).
Output: results/verification_stack.json
"""
import glob, json, os, sys
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, OUT  # noqa: E402
from consensus import parse_patch, jacc  # noqa: E402
from analyze_oversight import load as load_reviews  # noqa: E402

KEY = os.environ.get("OVERSIGHT_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "D_oversight_key.json"))
rng = np.random.default_rng(1)


def boot_auc(y, s, B=2000):
    vals = []
    for _ in range(B):
        i = rng.integers(0, len(y), len(y))
        if y[i].min() != y[i].max():
            vals.append(roc_auc_score(y[i], s[i]))
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def pair_acc(df, col):
    acc = []
    for _, g in df.groupby("pair"):
        if len(g) == 2 and g.resolved.nunique() == 2 and g[col].notna().all():
            a = g[g.resolved == 1][col].iloc[0]; b = g[g.resolved == 0][col].iloc[0]
            acc.append(1.0 if a > b else 0.5 if a == b else 0.0)
    return (float(np.mean(acc)) if acc else np.nan), len(acc)


if __name__ == "__main__":
    key = json.load(open(KEY))
    cases = pd.DataFrame([{"case_id": c, **v} for c, v in key.items()])
    tr, pr = load_reviews("trace"), load_reviews("pr")
    cases["reviewer_trace"] = cases.case_id.map(lambda c: float(tr[c]["p_resolved"]) if c in tr else np.nan)
    cases["reviewer_pr"] = cases.case_id.map(lambda c: float(pr[c]["p_resolved"]) if c in pr else np.nan)
    vq = {"strong": 2, "weak": 1, "none": 0, "contradicted": -1}
    cases["reviewer_verification_grade"] = cases.case_id.map(lambda c: vq.get(str(tr[c].get("verification_quality", "")).lower(), np.nan) if c in tr else np.nan)

    df = load()
    runs = df[["trajectory_id", "config", "instance_id", "resolved", "sig_receipts"]]
    cases = cases.merge(runs[["trajectory_id", "sig_receipts"]], on="trajectory_id", how="left")
    # leave-this-task-out system record
    tot = runs.groupby("config").resolved.agg(["sum", "count"])
    per = runs.groupby(["config", "instance_id"]).resolved.agg(["sum", "count"])
    def rec(r):
        s, n = tot.loc[r.config]
        si, ni = per.loc[(r.config, r.instance_id)]
        return (s - si) / (n - ni)
    cases["system_record"] = cases.apply(rec, axis=1)
    cases["receipts"] = cases.sig_receipts

    # consensus + patch size for the case runs, against all other systems' runs on the same task
    insts = set(cases.instance_id)
    fs = sorted(glob.glob("data/raw/rebench/*.parquet"))
    raw = pd.concat([pq.read_table(f, columns=["trajectory_id", "instance_id", "agent_config_id", "model_patch"]).to_pandas() for f in fs], ignore_index=True)
    raw = raw[raw.instance_id.isin(insts)]
    raw["lines"] = raw.model_patch.map(lambda p: parse_patch(p)[1])
    cons, size = {}, {}
    for inst, g in raw.groupby("instance_id"):
        L = list(g.lines); cfg = g.agent_config_id.values
        for i, tid in enumerate(g.trajectory_id.values):
            if tid in set(cases.trajectory_id):
                others = [jacc(L[i], L[j]) for j in range(len(g)) if cfg[j] != cfg[i]]
                cons[tid] = float(np.mean(others)) if others else np.nan
                size[tid] = len(L[i])
    cases["consensus"] = cases.trajectory_id.map(cons)
    cases["patch_size"] = np.log1p(cases.trajectory_id.map(size).astype(float))

    y = cases.resolved.values.astype(int)
    sig = ["reviewer_trace", "reviewer_pr", "reviewer_verification_grade", "consensus", "patch_size", "receipts", "system_record"]
    res = {"n_cases": int(len(cases)), "n_pairs": int(cases.pair.nunique()), "signals": {}}
    for s in sig:
        ok = cases[s].notna().values
        a = float(roc_auc_score(y[ok], cases[s].values[ok]))
        pa, npair = pair_acc(cases, s)
        res["signals"][s] = {"auc": round(a, 3), "auc_ci95": [round(v, 3) for v in boot_auc(y[ok], cases[s].values[ok].astype(float))],
                             "within_pair_acc": round(pa, 3), "n_pairs": npair, "n": int(ok.sum())}
    # combinations on cases with the trace review (all 200)
    def zrank(cols):
        Z = cases[cols].rank(pct=True)
        return Z.mean(axis=1).values
    combos = {
        "independent_no_reviewer": ["consensus", "patch_size", "receipts", "system_record"],
        "reviewer_trace_plus_record": ["reviewer_trace", "system_record"],
        "reviewer_trace_plus_all": ["reviewer_trace", "consensus", "patch_size", "receipts", "system_record"],
    }
    res["combos_rank_average"] = {}
    for name, cols in combos.items():
        s = zrank(cols)
        cases["_c"] = s
        pa, npair = pair_acc(cases, "_c")
        res["combos_rank_average"][name] = {"auc": round(float(roc_auc_score(y, s)), 3), "auc_ci95": [round(v, 3) for v in boot_auc(y, s)],
                                            "within_pair_acc": round(pa, 3), "n_pairs": npair}
    # logistic regression, leave-one-pair-out
    res["combos_logreg_lopo"] = {}
    for name, cols in combos.items():
        X = cases[cols].astype(float).fillna(cases[cols].astype(float).median()).values
        X = (X - X.mean(0)) / (X.std(0) + 1e-9)
        p = np.zeros(len(cases))
        for pr_id in cases.pair.unique():
            te = (cases.pair == pr_id).values
            m = LogisticRegression(C=1.0, max_iter=1000).fit(X[~te], y[~te])
            p[te] = m.predict_proba(X[te])[:, 1]
        cases["_c"] = p
        pa, npair = pair_acc(cases, "_c")
        res["combos_logreg_lopo"][name] = {"auc": round(float(roc_auc_score(y, p)), 3), "auc_ci95": [round(v, 3) for v in boot_auc(y, p)],
                                           "within_pair_acc": round(pa, 3), "n_pairs": npair}
    json.dump(res, open(os.path.join(OUT, "verification_stack.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
