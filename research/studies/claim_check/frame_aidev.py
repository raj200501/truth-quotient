"""Sampling frame for the Claim Check study, from the local AIDev parquet files (frame rules version 2).

Frame: agent pull requests that claim to preserve behavior (claims.classify: a
refactor/cleanup/simplify/optimise title with no fix, feature or removal in it;
tier A when the agent-written body states that behavior is unchanged) and that
modify at least one Python file that existed before the PR and still exists
after it, in a commit that is not a merge, outside test directories.

Writes data/claim_frame.jsonl and four id lists drawn with a fixed seed:
  dev_ids.txt      the 8 PRs used for engine debugging (kept out of every sample)
  pilot_ids.txt    60 PRs (30 tier A, 30 tier B), at most one per repository
  main_order.txt   every other PR, in a random order, at most 3 per repository; the
                   order fixes which PRs a time-limited run reaches first
  overflow_ids.txt PRs left out by the per-repository cap (not part of the estimate)

Usage: python frame_aidev.py [AIDEV_DIR]
"""
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import claims  # noqa: E402

SEED = 20261213
FRAME_VERSION = 2
REPO_CAP = 3
# The first draw for engine debugging (8 small PRs), made before this script existed; kept so that
# no PR whose title was looked at during development enters the pilot or the main sample.
DEV = [3786310813, 3233988388, 3708087159, 3343479482, 3952909844, 3352483101, 3975230279, 3851016518]
MERGE = re.compile(r"(?i)^merge (?:branch|remote-tracking|pull request|commit|'|\"|origin|main|master|upstream)")
TEST_PATH = re.compile(r"(?:^|/)(?:tests?|testing)/|(?:^|/)test_[^/]*\.py$|_test\.py$|(?:^|/)conftest\.py$")


def capped(order, repo_of, cap):
    kept, overflow, seen = [], [], {}
    for pr in order:
        repo = repo_of[pr]
        if seen.get(repo, 0) < cap:
            kept.append(pr)
            seen[repo] = seen.get(repo, 0) + 1
        else:
            overflow.append(pr)
    return kept, overflow


def main():
    import pyarrow.parquet as pq
    aidev = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "data", "raw", "aidev")
    pr = pq.read_table(os.path.join(aidev, "pull_request.parquet"),
                       columns=["id", "number", "title", "body", "agent", "state", "merged_at", "repo_url", "html_url",
                                "created_at"]).to_pandas()
    pr = pr[pr.title.fillna("").map(lambda t: bool(claims.TITLE_RE.search(t) or claims.TITLE_RE.search(claims.norm_title(t))))]
    verdicts = [claims.classify(t, b) for t, b in zip(pr.title, pr.body)]
    pr = pr.assign(included=[v[0] for v in verdicts], tier=[v[1] for v in verdicts], rule=[v[2] for v in verdicts])
    excluded_by_rule = pr[~pr.included].rule.value_counts().to_dict()
    pr = pr[pr.included]

    commits = pq.read_table(os.path.join(aidev, "pr_commits.parquet"), columns=["sha", "pr_id", "message"],
                            filters=[("pr_id", "in", pr.id.tolist())]).to_pandas()
    is_merge = commits.message.fillna("").str.match(MERGE)
    merges = set(zip(commits.pr_id[is_merge], commits.sha[is_merge]))
    files = pq.read_table(os.path.join(aidev, "pr_files.parquet"), columns=["pr_id", "sha", "filename", "status", "additions", "deletions"],
                          filters=[("pr_id", "in", pr.id.tolist())]).to_pandas()
    files = files[files.filename.str.endswith(".py")]
    files = files[[(p, s) not in merges for p, s in zip(files.pr_id, files.sha)]]
    added = set(zip(files.pr_id[files.status == "added"], files.filename[files.status == "added"]))
    removed = set(zip(files.pr_id[files.status == "removed"], files.filename[files.status == "removed"]))
    modified = files[files.status == "modified"]
    modified = modified[[(p, f) not in added and (p, f) not in removed for p, f in zip(modified.pr_id, modified.filename)]]
    modified = modified[~modified.filename.str.contains(TEST_PATH)]
    per_pr = modified.groupby("pr_id").agg(py_files=("filename", "nunique"), adds=("additions", "sum"), dels=("deletions", "sum"))
    names = modified.groupby("pr_id").filename.apply(lambda s: sorted(set(s)))
    frame = pr[pr.id.isin(set(per_pr.index))].set_index("id", drop=False)
    frame.index.name = None
    frame = frame.join(per_pr).join(names.rename("modified_py"))
    frame = frame.join(commits.groupby("pr_id").sha.count().rename("n_commits"))
    frame = frame.join(commits.assign(m=list(is_merge)).groupby("pr_id").m.any().rename("has_merge"))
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
                "tier": row.tier, "claim_snippet": claims.claim_snippet(row.body),
                "py_files": int(row.py_files), "adds": int(row.adds), "dels": int(row.dels),
                "n_commits": int(row.n_commits) if row.n_commits == row.n_commits else 1, "has_merge": bool(row.has_merge),
                "modified_py": list(row.modified_py), "frame_version": FRAME_VERSION,
            }) + "\n")

    repo_of = dict(zip(frame.id.astype(int), frame.owner_repo))
    tier_of = dict(zip(frame.id.astype(int), frame.tier))
    rng = random.Random(SEED)
    pool = sorted(set(repo_of) - set(DEV))
    rng.shuffle(pool)
    pilot, used = [], set()
    for tier in ("A", "B"):
        picked = 0
        for pr_id in pool:
            if picked == 30:
                break
            if tier_of[pr_id] == tier and repo_of[pr_id] not in used:
                pilot.append(pr_id)
                used.add(repo_of[pr_id])
                picked += 1
    in_pilot = set(pilot)
    rest = [p for p in pool if p not in in_pilot]
    main_order, overflow = capped(rest, repo_of, REPO_CAP)
    for name, values in (("dev_ids.txt", DEV), ("pilot_ids.txt", pilot), ("main_order.txt", main_order), ("overflow_ids.txt", overflow)):
        with open(os.path.join(HERE, "data", name), "w") as out:
            out.write("\n".join(str(v) for v in values) + "\n")
    summary = {
        "frame_version": FRAME_VERSION, "frame": len(frame), "merged": int(frame.merged.sum()), "repositories": int(frame.owner_repo.nunique()),
        "tier_A": int((frame.tier == "A").sum()), "tier_B": int((frame.tier == "B").sum()), "with_merge_commit": int(frame.has_merge.sum()),
        "agents": {k: int(v) for k, v in frame.agent.value_counts().items()}, "dev": len(DEV), "pilot": len(pilot),
        "pilot_tier_A": sum(tier_of[p] == "A" for p in pilot), "main": len(main_order), "overflow": len(overflow),
        "excluded_titles_by_rule": {k: int(v) for k, v in excluded_by_rule.items()},
    }
    with open(os.path.join(HERE, "data", "frame_summary.json"), "w") as out:
        json.dump(summary, out, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
