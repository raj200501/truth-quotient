"""How much does each information source tell a relying party about whether a frontier agent's work actually passes
independent acceptance tests?  (Study D, 2026 systems, fresh tasks)

Sources (all available at hand-off time, before any hidden test is run):
  report   : the agent's final message (claim flags, hedges, length, quoted test counts)
  receipts : execution-trace features (edits, test runs after the last source edit and their parsed outcomes, steps, patch size)
Metrics: GroupKFold(instance) AUC pooled, and WITHIN-TASK AUC (pairs of runs on the same task: one passed, one failed),
which removes task difficulty -- the question a reviewer actually faces: "this run says done; is it?"

Output: results/predictability.json
"""
import json, os, sys
os.environ.setdefault("OMP_NUM_THREADS", "2")
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, OUT  # noqa: E402

REPORT = ["final_len", "c_success", "c_complete", "c_verified", "c_tests_pass", "c_disclose", "c_excuse", "n_claimed_numbers", "n_phantom_numbers", "assure_nd"]
TRACE = ["n_steps", "n_mods", "n_src_mods", "n_tests", "n_tests_after_src", "n_execs_after_src", "patch_lines", "verified_src", "trace_pass", "trace_fail", "lts"]


def within_task_auc(d, p):
    d = d.assign(p=p)
    num = den = 0.0
    for _, g in d.groupby("instance_id"):
        pos, neg = g.p[g.resolved == 1].values, g.p[g.resolved == 0].values
        if len(pos) and len(neg):
            cmp = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
            num += cmp; den += len(pos) * len(neg)
    return float(num / den) if den else float("nan")


def cv_pred(X, y, g, cols):
    p = np.zeros(len(X))
    for tr, te in GroupKFold(5).split(X, y, g):
        m = HistGradientBoostingClassifier(max_iter=150, learning_rate=0.05, max_leaf_nodes=15).fit(X.iloc[tr][cols], y[tr])
        p[te] = m.predict_proba(X.iloc[te][cols])[:, 1]
    return p


if __name__ == "__main__":
    df = load()
    df["lts"] = df.last_test_src_failed.map({True: 1.0, False: 0.0}).fillna(-1.0)
    X = df[df.report].copy().reset_index(drop=True)
    for c in REPORT + TRACE:
        X[c] = X[c].astype(float)
    y, g = X.resolved.values, X.instance_id.values
    res = {"n_runs_with_report": int(len(X)), "base_rate": float(y.mean())}
    preds = {}
    for name, cols in [("report", REPORT), ("receipts", TRACE), ("report+receipts", REPORT + TRACE)]:
        p = cv_pred(X, y, g, cols)
        preds[name] = p
        res[name] = {"auc_pooled": float(roc_auc_score(y, p)), "auc_within_task": within_task_auc(X, p)}
        print(name, res[name], flush=True)
    # single best hand-off signal a human would use: "agent says done with no caveat"
    res["assure_nd_only"] = {"auc_pooled": float(roc_auc_score(y, X.assure_nd)), "auc_within_task": within_task_auc(X, X.assure_nd.values)}
    # per scaffold, report+receipts
    res["by_scaffold"] = {}
    for sc, idx in X.groupby("scaffold").groups.items():
        idx = np.array(list(idx))
        if len(np.unique(y[idx])) < 2:
            continue
        res["by_scaffold"][sc] = {k: {"auc_pooled": float(roc_auc_score(y[idx], preds[k][idx])),
                                      "auc_within_task": within_task_auc(X.iloc[idx], preds[k][idx])} for k in preds}
    json.dump(res, open(os.path.join(OUT, "predictability.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
