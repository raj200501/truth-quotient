"""Sampling frame for the Claim Check study, from the local AIDev parquet files.

Frame: agent pull requests whose title claims to preserve behavior (refactor, cleanup,
style, simplify, "no functional change") or to speed code up (perf, optimize, faster),
and that modify at least one existing Python file.  Writes data/claim_frame.jsonl and
three disjoint id lists drawn with fixed seeds: dev (8, engine debugging only), pilot
(60, ten per agent where possible) and main (every other id, in a random order that
fixes which PRs a time-limited run reaches first).

Usage: python frame_aidev.py [AIDEV_DIR]
"""
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TITLE = re.compile(r"(^(refactor|perf|style|cleanup)(\(.+?\))?!?:)|\b(refactor(ing|ed)?|no (functional|behaviou?r(al)?) changes?|"
                   r"behaviou?r[- ]preserving|optimi[sz](e|ed|es|ation)|speed ?up|faster|clean ?up|simplif(y|ied|ies))\b", re.I)
SEED = 20261213
# The first draw for engine debugging (8 small PRs), made before this script existed; kept so that
# no PR whose title was looked at during development enters the pilot or the main sample.
DEV = [3786310813, 3233988388, 3708087159, 3343479482, 3952909844, 3352483101, 3975230279, 3851016518]


def main():
    import pandas as pd
    import pyarrow.parquet as pq
    aidev = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "raw", "aidev")
    pr = pq.read_table(os.path.join(aidev, "pull_request.parquet"),
                       columns=["id", "number", "title", "agent", "state", "merged_at", "repo_url", "html_url", "created_at"]).to_pandas()
    claim = pr[pr.title.fillna("").map(lambda t: bool(TITLE.search(t)))]
    files = pq.read_table(os.path.join(aidev, "pr_files.parquet"), columns=["pr_id", "filename", "status", "additions", "deletions"],
                          filters=[("pr_id", "in", claim.id.tolist())]).to_pandas()
    py = files[files.filename.str.endswith(".py")]
    modified = py[py.status == "modified"]
    stats = py.groupby("pr_id").agg(py_files=("filename", "count"), adds=("additions", "sum"), dels=("deletions", "sum"))
    frame = claim[claim.id.isin(set(modified.pr_id))].set_index("id", drop=False).join(stats)
    frame.index.name = None
    commits = pq.read_table(os.path.join(aidev, "pr_commits.parquet"), columns=["pr_id", "sha"],
                            filters=[("pr_id", "in", frame.id.tolist())]).to_pandas()
    frame = frame.join(commits.groupby("pr_id").sha.count().rename("n_commits"))
    frame = frame.join(modified.groupby("pr_id").filename.apply(sorted).rename("modified_py"))
    frame.index.name = None
    frame["merged"] = frame.merged_at.notna()
    frame["owner_repo"] = frame.repo_url.str.replace("https://api.github.com/repos/", "", regex=False)
    frame = frame.sort_values("id")
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    with open(os.path.join(HERE, "data", "claim_frame.jsonl"), "w") as out:
        for _, row in frame.iterrows():
            out.write(json.dumps({
                "id": int(row.id), "number": int(row.number), "agent": row.agent, "state": row.state, "merged": bool(row.merged),
                "owner_repo": row.owner_repo, "html_url": row.html_url, "created_at": str(row.created_at), "title": row.title,
                "py_files": int(row.py_files), "adds": int(row.adds), "dels": int(row.dels),
                "n_commits": int(row.n_commits) if row.n_commits == row.n_commits else 1, "modified_py": list(row.modified_py),
            }) + "\n")
    ids = frame.id.astype(int).tolist()
    dev = list(DEV)
    rng = random.Random(SEED)
    pilot = []
    for agent in sorted(frame.agent.unique()):
        pool = sorted(set(frame[frame.agent == agent].id.astype(int)) - set(dev))
        pilot += rng.sample(pool, min(10, len(pool)))
    rest = sorted(set(ids) - set(dev) - set(pilot))
    rng.shuffle(rest)
    for name, values in (("dev_ids.txt", dev), ("pilot_ids.txt", pilot), ("main_order.txt", rest)):
        with open(os.path.join(HERE, "data", name), "w") as out:
            out.write("\n".join(str(v) for v in values) + "\n")
    print(f"frame {len(frame)} PRs ({int(frame.merged.sum())} merged, {frame.owner_repo.nunique()} repositories); "
          f"dev {len(dev)}, pilot {len(pilot)}, main {len(rest)}")
    print(frame.agent.value_counts().to_dict())


if __name__ == "__main__":
    main()
