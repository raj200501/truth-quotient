"""Adapt three real top-k sites into the supported subset, inside the real repos, and run tq optimize --apply."""
import json, random, subprocess, sys
from pathlib import Path
S = Path(__import__("os").environ.get("TQ_SCRATCH", "data/cache/optimize-in-the-wild")).resolve()
LEAN = __import__("os").environ.get("TQ_LEAN", "lean")
TQ = str(Path(__file__).resolve().parents[3])

CASES = {
 "sentry": {
  "file": "src/sentry/anomaly_detection/inputs/busiest_ranked.py",
  "function": "busiest_environments",
  "files": {"src/sentry/anomaly_detection/inputs/busiest_ranked.py": '''"""Adapted from measurements.py: rank environments by span count.

Rows arrive from a Snuba query already ordered by ["-count()", "environment"]
(environment interned to a nonnegative integer id), then are re-sorted here.
"""


def busiest_environments(rows, limit):
    ranked = sorted(rows, key=lambda row: (-row["score"], row["id"]))
    return ranked[:limit]
'''},
  "k": 8, "data": "db_ordered"},
 "posthog": {
  "file": "posthog/models/top_extensions.py",
  "function": "top_extensions",
  "files": {"posthog/models/top_extensions.py": '''"""Adapted from integration_repository_cache.summarize_tree: most common
extensions as (count, extension_id) pairs, ties broken by extension id."""


def top_extensions(counts, limit):
    return sorted(counts, key=lambda item: (-item[0], item[1]))[:limit]
'''},
  "k": 3, "data": "counter_items"},
 "reddit": {
  "file": "r2/r2/lib/srsuggest/suggest.py",
  "function": "top_subreddits",
  "files": {"r2/r2/lib/srsuggest/__init__.py": "",
            "r2/r2/lib/srsuggest/ranking.py": "def by_ups(sr):\n    return (-sr['score'], sr['id'])\n",
            "r2/r2/lib/srsuggest/suggest.py": '''"""Adapted from pages.py: the 20 subreddits with most upvotes
(score = _ups, ties broken by subreddit id, which the original left unspecified)."""
from .ranking import by_ups


def top_subreddits(user_srs, n):
    return sorted(user_srs, key=by_ups)[:n]
'''},
  "k": 20, "data": "db_ordered_some_ties"},
}


def workload(kind, k, seed=7):
    rnd = random.Random(seed); cases = []
    for n in (10, 100, 1000, 10000):
        for rep in range(3):
            scores = [rnd.randint(0, n * 5) for _ in range(n)]
            ids = rnd.sample(range(n * 10), n)
            posts = [{"score": s, "id": i} for s, i in zip(scores, ids)]
            if kind.startswith("db_ordered"):
                posts.sort(key=lambda p: (-p["score"], p["id"]))      # ORDER BY -count, id
                if rep == 2 and n > k:                                 # a merge made one row out of place
                    posts.append(posts.pop(0))
            cases.append({"posts": posts, "k": k, "group": f"{kind}-n{n}-r{rep}"})
    return {"cases": cases}


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout


# v1 (12 Dec): strict mode, prefix rule only. v2 (15 Dec): pass --sliced; every rule is checked and the
# measured-fastest is applied only if it beats the original.
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    sliced = "--sliced" in argv
    tag = "v2" if sliced else "v1"
    results = {}
    for name, case in CASES.items():
        repo = S/"repos"/name
        for rel, text in case["files"].items():
            (repo/rel).parent.mkdir(parents=True, exist_ok=True); (repo/rel).write_text(text)
        git(repo, "add", *case["files"])
        if git(repo, "diff", "--cached", "--name-only").strip():
            git(repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "tq experiment: adapted top-k")
        wl = S/"exp"/f"{name}-workload.json"; wl.write_text(json.dumps(workload(case["data"], case["k"])))
        out = S/"exp"/f"{name}-{tag}-out"; into = S/"exp"/f"{name}-{tag}-applied"
        proc = subprocess.run([sys.executable, "-m", "tq", "optimize", "--worktree", str(repo), "--file", case["file"],
                               "--function", case["function"], "--output", str(out), "--lean", LEAN, "--workload", str(wl),
                               "--rounds", "3", "--apply", "--into", str(into), *(["--sliced"] if sliced else []),
                               "--branch", f"tq/optimize-{name}-{tag}"],
                              cwd=TQ, capture_output=True, text=True)
        report = json.loads((out/"report.json").read_text()) if (out/"report.json").exists() else {}
        again = subprocess.run([sys.executable, "-m", "tq", "optimize", "--worktree", str(into), "--file", case["file"],
                                "--function", case["function"], "--output", str(out)+"-again", "--lean", LEAN,
                                *(["--sliced"] if sliced else [])],
                               cwd=TQ, capture_output=True, text=True) if into.exists() else None
        results[name] = {"exit": proc.returncode, "status": report.get("status"), "reason": report.get("reason"),
                         "stderr": proc.stderr[-300:], "proof": report.get("optimality", {}).get("proof", {}).get("status"),
                         "coverage": report.get("optimality", {}).get("coverage"), "validation": report.get("validation"),
                         "speed": report.get("speed"), "commit": report.get("applied", {}).get("commit"),
                         "rule": report.get("rule"), "candidates": report.get("candidates_summary"),
                         "assumptions": [(a.get("kind"), a.get("path"), a.get("line"), a.get("effect"))
                                         for a in report.get("assumptions") or []],
                         "second_pass": json.loads(again.stdout)["status"] if again and again.stdout else None,
                         "files_in_repo": len(git(repo, "ls-files").splitlines())}
        print(name, json.dumps(results[name], indent=1), flush=True)
    (S/"exp"/f"results-{tag}.json").write_text(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
