"""Blind check of the failure label: who wrote each failure-flagged comment, and does it report a problem with the PR?

`clean_label.py` splits every failure-flagged human comment (FAILREPORT regex, bot accounts excluded) into three classes:
  self       posted by the PR's own account (the account the agent opened the PR under)
  addressed  not self, and addressed to an agent (@copilot, @claude, @codex, ...)
  third      neither
Labels built from them: any = all three classes (the original E1-E6 label), other = addressed + third (drops the PR's
own account), third = third only.

Sample (rebuilt here exactly): one random flagged item per (PR, class), then 90 PRs per class, closed PRs only
(seeds 7 / 11 / 3, as when the annotation batches were made). 270 items were labelled blind to their class, in six
batches of 45, by an AI annotator that saw only the PR title, the comment's type and its text (truncated at 1,800
characters). Labels are in results/label_blind_check_labels.jsonl. The annotator family is not named here, as for every
annotation in this repository.

Output: results/label_blind_check.json
"""
import json, math, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None, None]
    p = k / n; d = 1 + z * z / n; c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(p, 4), round(c - h, 4), round(c + h, 4)]


def rebuild_sample():
    fi = pd.read_parquet("data/cache/E/fail_items.parquet")
    pr = pd.read_parquet("data/raw/aidev/pull_request.parquet", columns=["id", "title", "agent"])
    X = pd.read_parquet("data/cache/E/e4_features.parquet", columns=["id"])
    fi = fi[fi.pr_id.isin(X.id)].merge(pr.rename(columns={"id": "pr_id"}), on="pr_id")
    fi["cls"] = np.where(fi.self, "self", np.where(fi.addressed, "addressed", "third"))
    parts = []
    for c in ["self", "addressed", "third"]:
        d = fi[fi.cls == c].sample(frac=1, random_state=7).drop_duplicates("pr_id")
        parts.append(d.sample(90, random_state=11))
    S = pd.concat(parts).sample(frac=1, random_state=3).reset_index(drop=True)
    S["mid"] = [f"c{i:03d}" for i in range(len(S))]
    # population sizes: distinct PRs with at least one flagged item of each class (closed PRs)
    pairs = fi.drop_duplicates(["pr_id", "cls"]).cls.value_counts().to_dict()
    return S[["mid", "pr_id", "cls", "agent", "source"]], pairs


if __name__ == "__main__":
    key, pairs = rebuild_sample()
    lab = pd.read_json(os.path.join(OUT, "label_blind_check_labels.jsonl"), lines=True)
    D = key.merge(lab, on="mid", how="left")
    assert D.written_by.notna().all() and len(D) == 270
    D["ai"] = D.written_by.eq("ai_agent_or_automation")
    D["human"] = D.written_by.eq("human")
    D["problem"] = D.reports_problem_with_pr.eq("yes")
    D["human_problem"] = D.human & D.problem
    res = {"n_items": int(len(D)), "population_prs_with_flagged_item_by_class": {k: int(v) for k, v in pairs.items()},
           "by_class": {}, "by_label_approx": {}}
    for c in ["self", "addressed", "third"]:
        d = D[D.cls == c]
        res["by_class"][c] = {"n": int(len(d)),
                              "ai_or_automation_written": wilson(int(d.ai.sum()), len(d)),
                              "human_written": wilson(int(d.human.sum()), len(d)),
                              "reports_problem_with_pr": wilson(int(d.problem.sum()), len(d)),
                              "human_reports_problem": wilson(int(d.human_problem.sum()), len(d)),
                              "kinds": d.kind.value_counts().to_dict(),
                              "by_agent_reports_problem": {a: [int(g.problem.sum()), int(len(g))] for a, g in d.groupby("agent")}}
    # approximate share of flagged (PR, class) pairs that are genuine problem reports, weighting each class by its
    # population count. A PR flagged in two classes is counted twice, so this is an approximation of PR-level precision.
    for name, classes in {"any": ["self", "addressed", "third"], "other": ["addressed", "third"], "third": ["third"]}.items():
        w = np.array([pairs[c] for c in classes], float)
        for m in ["problem", "human_problem"]:
            p = np.array([D[D.cls == c][m].mean() for c in classes])
            res["by_label_approx"].setdefault(name, {})[m] = round(float((w * p).sum() / w.sum()), 4)
    json.dump(res, open(os.path.join(OUT, "label_blind_check.json"), "w"), indent=1)
    for c, r in res["by_class"].items():
        print(c, "AI-written", r["ai_or_automation_written"], "problem", r["reports_problem_with_pr"], "human&problem", r["human_reports_problem"])
    print("label precision (approx.)", res["by_label_approx"])
    print("pairs", res["population_prs_with_flagged_item_by_class"])
