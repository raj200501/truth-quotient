"""Optional read-only fetcher: PR metadata from GitHub's REST API through the `gh` CLI, written as JSONL.

Only GET requests are made (`gh api <endpoint>?per_page=100&page=N`). Bodies of PRs and commits are scanned for
references (PR numbers, URLs, SHAs) and then dropped; review bodies and comment bodies are never requested beyond the
review list, whose `body` field is discarded on arrival. Tests never call this module.

Permissions (fine-grained token, read only): Pull requests: read; Contents: read for --commits (and possibly for PR
commits on private repositories); Commit statuses: read and Checks: read for --statuses. Nothing is written to
GitHub. See mainprise/README.md, Permissions.

Usage:
    python -m mainprise.github --repo owner/name --since 2026-01-01 --out prs.jsonl [--commits commits.jsonl]
                               [--statuses statuses.jsonl] [--branch main]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys

from ._util import extract_refs, to_ts, write_jsonl

AGENT_BRANCH_PREFIX = {"copilot/": "Copilot", "codex/": "OpenAI_Codex", "claude/": "Claude_Code", "cursor/": "Cursor",
                       "devin/": "Devin", "jules/": "Jules"}
AGENT_LOGIN = {"copilot": "Copilot", "copilot-swe-agent[bot]": "Copilot", "devin-ai-integration[bot]": "Devin",
               "google-labs-jules[bot]": "Jules", "chatgpt-codex-connector[bot]": "OpenAI_Codex"}


def gh_get(endpoint: str, page: int | None = None, per_page: int = 100):
    """One read-only GET through `gh api`. Returns parsed JSON."""
    sep = "&" if "?" in endpoint else "?"
    url = endpoint if page is None else f"{endpoint}{sep}per_page={per_page}&page={page}"
    res = subprocess.run(["gh", "api", "-X", "GET", "-H", "Accept: application/vnd.github+json", url],
                         capture_output=True, text=True, check=False)
    if res.returncode != 0:
        raise RuntimeError(f"gh api {url} failed: {res.stderr.strip()[:300]}")
    return json.loads(res.stdout or "null")


def gh_pages(endpoint: str, max_pages: int = 1000, stop=None):
    """Iterate items across pages until an empty or short page (or `stop(item)` returns True)."""
    for page in range(1, max_pages + 1):
        items = gh_get(endpoint, page)
        if isinstance(items, dict):            # e.g. check-runs: {"total_count", "check_runs": [...]}
            items = next((v for v in items.values() if isinstance(v, list)), [])
        if not items:
            return
        for it in items:
            if stop is not None and stop(it):
                return
            yield it
        if len(items) < 100:
            return


def agent_of(pr: dict) -> str | None:
    login = ((pr.get("user") or {}).get("login") or "").lower()
    if login in AGENT_LOGIN:
        return AGENT_LOGIN[login]
    ref = ((pr.get("head") or {}).get("ref") or "").lower()
    for p, a in AGENT_BRANCH_PREFIX.items():
        if ref.startswith(p):
            return a
    return None


def fetch_prs(repo: str, since=None, with_reviews: bool = True, with_commits: bool = True) -> list[dict]:
    """Closed PRs of `repo` updated since `since` (newest first), as metadata-only records."""
    since_ts = to_ts(since) if since else None
    stop = (lambda it: to_ts(it.get("updated_at")) < since_ts) if since_ts else None
    out = []
    for pr in gh_pages(f"repos/{repo}/pulls?state=closed&sort=updated&direction=desc", stop=stop):
        n = pr["number"]
        rec = {"repo": repo, "number": n, "title": pr.get("title") or "",
               "author": (pr.get("user") or {}).get("login"), "agent": agent_of(pr),
               "created_at": pr.get("created_at"), "merged_at": pr.get("merged_at"),
               "merge_commit_sha": pr.get("merge_commit_sha") if pr.get("merged_at") else None,
               "repo_id": ((pr.get("base") or {}).get("repo") or {}).get("id"),   # survives renames and transfers
               "refs": extract_refs(pr.get("body"), repo)}       # body scanned for references, then dropped
        if with_reviews:
            rec["reviews"] = [{"user": (r.get("user") or {}).get("login"), "user_type": (r.get("user") or {}).get("type"),
                               "state": r.get("state"), "submitted_at": r.get("submitted_at")}
                              for r in gh_pages(f"repos/{repo}/pulls/{n}/reviews")]
        if with_commits:
            shas, refs = [], []
            for c in gh_pages(f"repos/{repo}/pulls/{n}/commits"):
                shas.append(c["sha"])
                refs += extract_refs((c.get("commit") or {}).get("message"), repo)
            rec["commit_shas"] = shas
            rec["refs"] = sorted(set(rec["refs"]) | set(refs))
        out.append(rec)
    return out


def fetch_main_commits(repo: str, branch: str = "main", since=None) -> list[dict]:
    q = f"repos/{repo}/commits?sha={branch}" + (f"&since={since}" if since else "")
    out = []
    for c in gh_pages(q):
        msg = (c.get("commit") or {}).get("message") or ""
        out.append({"repo": repo, "sha": c["sha"], "title": msg.split("\n", 1)[0],
                    "author": (c.get("author") or {}).get("login"),
                    "date": ((c.get("commit") or {}).get("committer") or {}).get("date"),
                    "refs": extract_refs(msg, repo)})                  # message scanned for references, then dropped
    return out


def fetch_statuses(repo: str, shas: list[str]) -> list[dict]:
    """Commit statuses and check-run conclusions for the given SHAs (typically merge commits)."""
    out = []
    for sha in shas:
        for s in gh_pages(f"repos/{repo}/commits/{sha}/statuses"):
            out.append({"repo": repo, "sha": sha, "context": s.get("context"), "state": s.get("state"),
                        "created_at": s.get("created_at")})
        for cr in gh_pages(f"repos/{repo}/commits/{sha}/check-runs"):
            if cr.get("status") != "completed":
                continue
            concl = cr.get("conclusion")
            out.append({"repo": repo, "sha": sha, "context": "check:" + (cr.get("name") or ""),
                        "state": "failure" if concl in ("failure", "timed_out") else ("success" if concl == "success" else "neutral"),
                        "created_at": cr.get("completed_at")})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m mainprise.github", description=__doc__.split("\n\n")[0])
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--since", help="ISO date; PRs updated since then")
    ap.add_argument("--out", required=True, help="PR JSONL")
    ap.add_argument("--commits", help="also write main-branch commits JSONL here")
    ap.add_argument("--statuses", help="also write CI statuses of merge commits JSONL here")
    ap.add_argument("--branch", default="main")
    a = ap.parse_args(argv)
    prs = fetch_prs(a.repo, a.since)
    write_jsonl(a.out, prs)
    print(f"wrote {len(prs)} PRs to {a.out}", file=sys.stderr)
    if a.commits:
        cs = fetch_main_commits(a.repo, a.branch, a.since)
        write_jsonl(a.commits, cs)
        print(f"wrote {len(cs)} commits to {a.commits}", file=sys.stderr)
    if a.statuses:
        st = fetch_statuses(a.repo, [p["merge_commit_sha"] for p in prs if p.get("merge_commit_sha")])
        write_jsonl(a.statuses, st)
        print(f"wrote {len(st)} statuses to {a.statuses}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
