"""tq claim-check: test a change's "no behavior change" claim by running both versions.

  python -m tq claim-check                         # HEAD~1 -> HEAD in the current git repository
  python -m tq claim-check --base main --head HEAD --claim "refactor: no behavior change"
  python -m tq claim-check --worktree              # HEAD -> uncommitted working copy
  python -m tq claim-check --pr https://github.com/OWNER/REPO/pull/123 --commits 2

The code under test runs in a sandboxed subprocess (see tq/claimcheck/sandbox.py).
Exit status: 1 if any changed function has a reproduced counterexample, else 0.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

from . import engine
from .slicer import DirTree, GitTree, OverlayTree


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def changed_python_files(repo, base, head):
    if head is None:
        out = git(repo, "diff", "--name-status", "--no-renames", base).stdout
    else:
        out = git(repo, "diff", "--name-status", "--no-renames", base, head).stdout
    return [path for status, _, path in (line.partition("\t") for line in out.splitlines()) if status == "M" and path.endswith(".py")]


def fmt_outcome(outcome):
    if not outcome:
        return "?"
    if outcome.get("kind") == "return":
        return f"returns {outcome.get('value')}"
    if outcome.get("kind") == "raise":
        return f"raises {outcome.get('error')}: {outcome.get('message', '')[:120]}"
    return outcome.get("kind", "?")


def coverage_text(result):
    cov = result.get("coverage") or {}
    parts = []
    for name, data in cov.items():
        side = "old" if name.startswith("<old>") else "new"
        parts.append(f"{side} {data['reached']}/{data['changed']}")
    return ", ".join(parts) if parts else "no changed lines to reach"


def report(results, claim, out=sys.stdout):
    checked = [r for r in results if r.get("status") in ("counterexample", "no_difference", "unknown")]
    differ = [r for r in checked if r["status"] == "counterexample"]
    print(f"Claim Check{(' - ' + claim) if claim else ''}", file=out)
    print(f"{len(checked)} changed function(s); {len(differ)} with a counterexample", file=out)
    for r in results:
        name = f"{r.get('path')}::{r.get('qualname')}"
        if r.get("via"):
            name += f"  (code unchanged; reads changed module-level name(s): {', '.join(r['via'][:4])})"
        status = r.get("status")
        if status == "counterexample":
            ce = r["counterexample"]
            print(f"\nDIFFERS   {name}  ({ce['class']}; evidence tier {r.get('tier', '?')})", file=out)
            print(f"  call:  {ce['call']}", file=out)
            print(f"  old:   {fmt_outcome(ce['old'])}", file=out)
            print(f"  new:   {fmt_outcome(ce['new'])}", file=out)
            for caveat in r.get("caveats") or []:
                print(f"  caveat: {caveat}", file=out)
            if r.get("repro_path"):
                print(f"  repro: {r['repro_path']}  (reproduced in a fresh process: {r['repro']['reproduced']})", file=out)
        elif status == "no_difference":
            counts = r.get("counts", {})
            print(f"\nSAME ON {counts.get('examples', 0)} INPUTS  {name}", file=out)
            print(f"  the old version returned normally on {counts.get('old_returned', 0)} of them; changed lines reached: {coverage_text(r)}", file=out)
            print(f"  inputs typed from: {', '.join(r.get('inputs_from') or []) or '-'}. Not a proof.", file=out)
            if r.get("weak"):
                w = r["weak"][0]
                print(f"  note: on an input the old version rejected, they differ: {w['call']} (old {fmt_outcome(w['old'])}; new {fmt_outcome(w['new'])})", file=out)
        elif status == "unknown":
            print(f"\nUNKNOWN   {name}", file=out)
            print(f"  {r.get('reason')}", file=out)
        elif status == "not_compared" and r.get("change") in ("added", "removed"):
            print(f"\n{r['change'].upper():9} {name}", file=out)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq claim-check", description=__doc__.split("\n\n")[0])
    parser.add_argument("--repo", default=".")
    parser.add_argument("--base", default=None, help="old revision (default HEAD~1, or HEAD with --worktree)")
    parser.add_argument("--head", default="HEAD", help="new revision (default HEAD)")
    parser.add_argument("--worktree", action="store_true", help="compare HEAD with the uncommitted working copy")
    parser.add_argument("--pr", default=None, help="GitHub pull request URL (fetched with git)")
    parser.add_argument("--commits", type=int, default=None, help="number of commits in the pull request")
    parser.add_argument("--path", action="append", default=[], help="only these files")
    parser.add_argument("--claim", default="")
    parser.add_argument("--examples", type=int, default=300)
    parser.add_argument("--seconds", type=float, default=10.0)
    parser.add_argument("--json", default=None, help="write all results as JSON")
    parser.add_argument("--repro-dir", default="claimcheck-repro")
    parser.add_argument("--no-sandbox", action="store_true", help="run without the OS sandbox (trusted code only)")
    args = parser.parse_args(argv)
    budget = {"max_examples": args.examples, "seconds": args.seconds}

    cleanup = None
    if args.pr:
        from .prsource import PullRequest, parse_pr
        owner, repo, number = parse_pr(args.pr)
        cleanup = tempfile.mkdtemp(prefix="claimcheck-")
        pr = PullRequest(owner, repo, number, cleanup, commits=args.commits).fetch()
        if pr.error:
            print(f"could not fetch {args.pr}: {pr.error}", file=sys.stderr)
            return 2
        old_tree, new_tree = pr.trees()
        paths = [p for s, p in pr.changed_files() if s == "M" and p.endswith(".py")]
        claim = args.claim
    else:
        repo = os.path.abspath(args.repo)
        if args.worktree:
            base = args.base or "HEAD"
            old_tree = GitTree(repo, base)
            disk = DirTree(repo)
            paths = changed_python_files(repo, base, None)
            new_tree = OverlayTree(old_tree, {p: disk.read(p) for p in paths})
        else:
            base = args.base or f"{args.head}~1"
            old_tree, new_tree = GitTree(repo, base), GitTree(repo, args.head)
            paths = changed_python_files(repo, base, args.head)
        claim = args.claim or (git(repo, "log", "-1", "--format=%s", args.head).stdout.strip() if not args.worktree else "")
    if args.path:
        paths = [p for p in paths if p in set(args.path)]
    sources = []
    for path in paths:
        sources += [old_tree.read(path) or "", new_tree.read(path) or ""]
    results = []
    for path in paths:
        results += engine.check_file(old_tree, new_tree, path, budget=budget, sources=sources, claim=claim,
                                     sandboxed=not args.no_sandbox)
    for r in results:
        repro = r.get("repro")
        if repro and r.get("status") == "counterexample":
            os.makedirs(args.repro_dir, exist_ok=True)
            name = f"{r['path'].replace('/', '_').removesuffix('.py')}__{r['qualname'].replace('.', '_')}.py"
            r["repro_path"] = os.path.join(args.repro_dir, name)
            with open(r["repro_path"], "w") as handle:
                handle.write(repro["script"])
    report(results, claim)
    if args.json:
        slim = []
        for r in results:
            r = dict(r)
            if r.get("repro"):
                r["repro"] = {k: v for k, v in r["repro"].items() if k != "script"}
            slim.append(r)
        with open(args.json, "w") as handle:
            json.dump({"claim": claim, "results": slim}, handle, indent=1, default=repr)
    if cleanup:
        import shutil
        shutil.rmtree(cleanup, ignore_errors=True)
    return 1 if any(r.get("status") == "counterexample" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
