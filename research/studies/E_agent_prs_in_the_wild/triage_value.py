"""What is an outcome-linked track record worth to a reviewer? Capture curves on real agent PRs.

Same setup as track_record.py (deployment = agent x repo; features use only information available when the PR was
opened; train before 2025-10-01, test after). Outcome: a human later reports a failure (among PRs with human feedback).
For each risk model we sort test PRs by predicted risk and report the share of all human-reported failures found by
reviewing only the riskiest k% of PRs.
Output: results/triage_value.json
"""
import json, os, sys
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from track_record import prior_counts, A, OUT  # noqa: E402


def capture(y, s, ks=(0.1, 0.2, 0.3, 0.5)):
    o = np.argsort(-s, kind="stable")
    yc = np.cumsum(y[o]) / y.sum()
    return {f"top_{int(k * 100)}pct": round(float(yc[int(np.ceil(k * len(y))) - 1]), 3) for k in ks}


if __name__ == "__main__":
    p = pd.read_parquet("data/cache/E/prs.parquet")
    p = p[(p.state == "closed") & p.closed_at.notna()].copy().reset_index(drop=True)
    epoch = pd.Timestamp("1970-01-01", tz="UTC")
    p["created_t"] = (pd.to_datetime(p.created_at, utc=True) - epoch).dt.total_seconds().astype("int64")
    p["closed_t"] = (pd.to_datetime(p.closed_at, utc=True) - epoch).dt.total_seconds().astype("int64")
    for c in ["merged", "has_human_feedback", "human_fail_report", "c_assure", "c_disclose", "c_tests_pass", "c_verified"]:
        p[c] = p[c].fillna(False).astype(bool)
    X = pd.concat([p, prior_counts(p, ["agent", "repo_url"], "dep")], axis=1)
    g_fail = (X.human_fail_report & X.has_human_feedback).sum() / X.has_human_feedback.sum()
    g_merge = X.merged.mean()
    X["dep_fail_rate"] = (X.dep_fail + A * g_fail) / (X.dep_fb + A)
    X["dep_merge_rate"] = (X.dep_merged + A * g_merge) / (X.dep_n + A)
    X["dep_log_n"] = np.log1p(X.dep_n)
    X["log_body"] = np.log1p(X.body_len.fillna(0))
    cutoff = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())
    D = X[X.has_human_feedback & (X.dep_fb >= 3)]
    tr, te = D[D.created_t < cutoff], D[D.created_t >= cutoff]
    ytr, yte = tr.human_fail_report.astype(int).values, te.human_fail_report.astype(int).values
    models = {
        "claims_only": ["c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"],
        "agent_says_tests_pass_first": None,   # naive policy: review PRs WITHOUT a tests-pass claim first
        "track_record": ["dep_merge_rate", "dep_fail_rate", "dep_log_n"],
        "track_record_plus_claims": ["dep_merge_rate", "dep_fail_rate", "dep_log_n", "c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"],
    }
    res = {"n_test": int(len(te)), "n_test_failures": int(yte.sum()), "base_rate": round(float(yte.mean()), 4),
           "random": {f"top_{k}pct": k / 100 for k in (10, 20, 30, 50)}}
    for name, cols in models.items():
        if cols is None:
            s = (~te.c_assure).astype(float).values + 1e-9 * np.random.default_rng(0).random(len(te))
        else:
            m = LogisticRegression(max_iter=2000).fit(tr[cols].astype(float).values, ytr)
            s = m.predict_proba(te[cols].astype(float).values)[:, 1]
        res[name] = capture(yte, s)
    json.dump(res, open(os.path.join(OUT, "triage_value.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
