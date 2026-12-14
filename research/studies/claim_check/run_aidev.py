"""Claim Check on AIDev agent pull requests that claim to preserve behavior.

The frame is built by frame_aidev.py: agent PRs whose title claims a refactor,
cleanup, simplification or optimization, and that modify at least one Python
file.  For each PR this script fetches the base and head commits with git (blobs
on demand), runs the checker on every changed function of every modified Python
file, and appends one JSON line per PR.  At most MAX_FUNCTIONS per PR: modified
and renamed functions first (a fixed hash picks them when there are more), then
"affected" ones (unchanged code that reads a changed module-level name; at most
10 per file, the rest counted as uncovered) in file and name order.  A PR has
PR_SECONDS from the start of its fetch; functions not reached by then are
recorded as unknown.  Repro scripts are written to repros/<id>/ next to the output, under
the file name their Run line gives.  Re-running resumes.

Usage: python run_aidev.py IDS.txt OUT.jsonl [--workers 3] [--frame FRAME.parquet]
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)

MAX_FUNCTIONS = 25
PR_SECONDS = 900
BUDGET = {"max_examples": 300, "seconds": 10.0, "call_timeout": 1.0}
TEST_PATH = re.compile(r"(?:^|/)(?:tests?|testing)/|(?:^|/)test_[^/]*\.py$|_test\.py$|(?:^|/)conftest\.py$")
PERF = re.compile(r"(^perf(\(.+?\))?!?:)|\b(optimi[sz](e|ed|es|ation)|speed ?up|faster)\b", re.I)
REFACTOR = re.compile(r"(^(refactor|style|cleanup)(\(.+?\))?!?:)|\b(refactor(ing|ed)?|no (functional|behaviou?r(al)?) changes?|"
                      r"behaviou?r[- ]preserving|clean ?up|simplif(y|ied|ies))\b", re.I)


def claim_type(title):
    perf, refactor = bool(PERF.search(title or "")), bool(REFACTOR.search(title or ""))
    return "both" if perf and refactor else "perf" if perf else "refactor" if refactor else "other"


def pick(results_order, limit):
    ranked = sorted(results_order, key=lambda key: hashlib.sha256(key.encode()).hexdigest())
    return set(ranked[:limit])


def run_pr(row, work, repro_dir):
    from tq.claimcheck import engine, functions
    from tq.claimcheck.repro import file_name
    from tq.claimcheck.prsource import PullRequest
    started = time.monotonic()
    owner, repo = row["owner_repo"].split("/", 1)
    record = {"id": int(row["id"]), "agent": row["agent"], "merged": bool(row["merged"]), "repo": row["owner_repo"],
              "number": int(row["number"]), "url": row["html_url"], "title": row["title"], "claim": claim_type(row["title"]),
              "tier": row.get("tier"), "claim_snippet": row.get("claim_snippet")}
    pr = PullRequest(owner, repo, int(row["number"]), work, commits=int(row["n_commits"] or 1)).fetch()
    if pr.error:
        record.update(status="unavailable", reason=pr.error, seconds=round(time.monotonic() - started, 1))
        pr.remove()
        return record
    try:
        old_tree, new_tree = pr.trees()
        changed = pr.changed_files()
        expected = set(row["modified_py"] if row["modified_py"] is not None else [])
        paths = sorted(p for s, p in changed if s == "M" and p.endswith(".py") and not TEST_PATH.search(p))
        record["base"], record["head"], record["base_rule"] = pr.base, pr.head, pr.base_rule
        record["base_check"] = {"expected_modified_py": len(expected), "found_modified_py": len(paths),
                                "overlap": len(expected & set(paths))}
        sources = []
        plan = []
        for path in paths:
            old_source, new_source = old_tree.read(path), new_tree.read(path)
            sources += [old_source or "", new_source or ""]
            if old_source is None or new_source is None:
                continue
            for change in functions.changes(old_source, new_source):
                plan.append((path, change))
        comparable = [f"{p}::{c['qualname']}" for p, c in plan if c["status"] in ("modified", "renamed")]
        comparable += [f"{p}::{c['qualname']}" for p, c in plan if c["status"] == "affected"][:max(0, MAX_FUNCTIONS - len(comparable))]
        chosen = pick(comparable, MAX_FUNCTIONS)
        # affected functions (unchanged code that reads a changed module-level name) fill only the room modified ones leave
        record["changes"] = {s: sum(c["status"] == s for _, c in plan)
                             for s in ("modified", "renamed", "affected", "cosmetic", "added", "removed", "unparsable", "uncovered")}
        # definitions that read a changed name beyond the 10 per file the checker takes (functions.MAX_AFFECTED)
        record["affected_beyond_cap"] = sum(c.get("skipped", 0) for _, c in plan if c["status"] == "uncovered")
        record["functions_capped"] = max(0, len(comparable) - MAX_FUNCTIONS)
        results = []
        for path, change in plan:
            key = f"{path}::{change.get('qualname')}"
            if change["status"] not in ("modified", "renamed", "affected") or key not in chosen:
                continue
            if time.monotonic() - started > PR_SECONDS:
                results.append({"path": path, "qualname": change["qualname"], "status": "unknown", "reason": "PR time budget spent"})
                continue
            try:
                result = engine.check_change(old_tree, new_tree, path, change, budget=BUDGET, sources=sources, claim=row["title"])
            except Exception:
                result = {"path": path, "qualname": change["qualname"], "status": "error", "reason": traceback.format_exc()[-800:]}
            repro = result.pop("repro", None)
            result.pop("load", None)
            if repro:
                folder = os.path.join(repro_dir, str(record["id"]))
                os.makedirs(folder, exist_ok=True)
                name = file_name(path, change["qualname"])   # the name the script's Run line gives
                with open(os.path.join(folder, name), "w") as handle:
                    handle.write(repro["script"])
                result["repro"] = {"file": f"{record['id']}/{name}", "sha256": repro["sha256"], "runs": repro["runs"], "reproduced": repro["reproduced"]}
            results.append(result)
        record["functions"] = results
        record["status"] = "done"
    except Exception:
        record["status"] = "error"
        record["reason"] = traceback.format_exc()[-800:]
    finally:
        pr.remove()
    record["seconds"] = round(time.monotonic() - started, 1)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids")
    parser.add_argument("out")
    parser.add_argument("--frame", default=os.path.join(HERE, "data", "claim_frame.jsonl"))
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--work", default="/tmp/claimcheck-prs")
    args = parser.parse_args()
    import pandas as pd
    frame = (pd.read_json(args.frame, lines=True) if args.frame.endswith(".jsonl") else pd.read_parquet(args.frame)).set_index("id", drop=False)
    ids = [int(line) for line in open(args.ids) if line.strip()]
    done = set()
    if os.path.exists(args.out):
        for line in open(args.out):
            try:
                done.add(json.loads(line)["id"])
            except (ValueError, KeyError):
                pass
    todo = [i for i in ids if i not in done and i in frame.index]
    repro_dir = os.path.join(os.path.dirname(os.path.abspath(args.out)), "repros")
    os.makedirs(repro_dir, exist_ok=True)
    os.makedirs(args.work, exist_ok=True)
    print(f"{len(ids)} ids, {len(done)} done, {len(todo)} to run", flush=True)
    with ProcessPoolExecutor(args.workers) as executor, open(args.out, "a") as out:
        futures = {executor.submit(run_pr, frame.loc[i].to_dict(), os.path.join(args.work, f"w{n % args.workers}"), repro_dir): i
                   for n, i in enumerate(todo)}
        for count, future in enumerate(as_completed(futures), 1):
            try:
                record = future.result()
            except Exception:
                record = {"id": futures[future], "status": "error", "reason": traceback.format_exc()[-800:]}
            out.write(json.dumps(record, default=str) + "\n")
            out.flush()
            found = sum(f.get("status") == "counterexample" for f in record.get("functions", []))
            print(f"[{count}/{len(todo)}] {record['id']} {record.get('status')} functions={len(record.get('functions', []))} "
                  f"counterexamples={found} {record.get('seconds')}s", flush=True)


if __name__ == "__main__":
    main()
