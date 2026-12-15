"""Run Claim Check on the agents' refactors of held-out standard-library functions.

Each refactor replaces its function's lines in a copy of the module (import lines the agent asked
for go just above the function).  A refactor that does not parse, drops the function or leaves its
code unchanged is recorded and not checked.  The rest go through the same check as
../validate_stdlib.py: old and new versions side by side in sandboxed processes, and a
counterexample counts only when a fresh process reproduces it.

Usage: python run_trial.py data/tasks.json data/refactors.json data/results.json [--workers 3]
"""
import argparse
import ast
import json
import os
import subprocess
import sys
import textwrap
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validate_stdlib as vs  # noqa: E402

BUDGET = {"max_examples": 150, "seconds": 5.0, "call_timeout": 1.0}


def splice(module_source, name, new_function, imports):
    """The module with `name` replaced by new_function, or (None, why)."""
    node = vs.find(ast.parse(module_source), name)
    lines = module_source.splitlines(keepends=True)
    text = textwrap.dedent(new_function).strip("\n") + "\n"
    header = "".join(line.strip() + "\n" for line in imports if line.strip())
    new_source = "".join(lines[:node.lineno - 1]) + header + text + "".join(lines[node.end_lineno:])
    try:
        tree = ast.parse(new_source)
    except SyntaxError as error:
        return None, f"does not parse: {error.msg} (line {error.lineno})"
    new_node = vs.find(tree, name)
    if new_node is None:
        return None, "the module no longer defines the function at top level"
    def bare(fn):   # the function without its docstring, positions or formatting
        fn = ast.parse(ast.unparse(fn)).body[0]
        if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(getattr(fn.body[0], "value", None), ast.Constant) \
                and isinstance(fn.body[0].value.value, str):
            fn.body = fn.body[1:]
        return ast.dump(fn)
    if bare(new_node) == bare(node) and not header:
        return None, "unchanged"
    return new_source, None


def signature(fn):
    args = fn.args
    return ([a.arg for a in args.posonlyargs], [a.arg for a in args.args], args.vararg and args.vararg.arg,
            [a.arg for a in args.kwonlyargs], args.kwarg and args.kwarg.arg,
            [ast.unparse(d) for d in args.defaults], [d and ast.unparse(d) for d in args.kw_defaults])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tasks")
    parser.add_argument("refactors")
    parser.add_argument("out")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    tasks = {t["id"]: t for t in json.load(open(args.tasks))["tasks"]}
    refactors = {r["id"]: r for r in json.load(open(args.refactors))["refactors"]}
    base = vs.DirTree(vs.STDLIB)
    rows, cases = [], []
    for task_id, task in tasks.items():
        row = {"id": task_id, "path": task["path"], "function": task["function"], "request": task["request"]}
        refactor = refactors.get(task_id)
        if refactor is None:
            rows.append({**row, "outcome": "missing"})
            continue
        row.update(description=refactor["description"], claims_no_behavior_change=refactor["claims_no_behavior_change"])
        module_source = base.read(task["path"])
        new_source, why = splice(module_source, task["function"], refactor["new_source"], refactor.get("imports") or [])
        if new_source is None:
            rows.append({**row, "outcome": "unchanged" if why == "unchanged" else "invalid", "why": why})
            continue
        old_fn = vs.find(ast.parse(module_source), task["function"])
        new_fn = vs.find(ast.parse(new_source), task["function"])
        row["signature_changed"] = signature(old_fn) != signature(new_fn)
        rows.append({**row, "outcome": "checked"})
        cases.append((task["path"], task["function"], "refactor", task_id, new_source, BUDGET, False))
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as executor:
        results = {case[3]: result for case, result in zip(cases, executor.map(vs.run_case, cases))}
    for row in rows:
        if row["id"] in results:
            result = results[row["id"]]
            row["check"] = {k: result.get(k) for k in ("status", "reason", "tier", "caveats", "reproduced", "class", "call",
                                                       "old", "new", "counts", "coverage", "line_ran", "seconds")}
    commit = subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", HERE, "status", "--porcelain", "--", "../../../../tq/claimcheck"],
                                capture_output=True, text=True).stdout.strip())
    report = {"engine_commit": commit, "engine_dirty": dirty, "python": sys.version.split()[0], "budget": BUDGET,
              "seconds": round(time.monotonic() - started, 1), "rows": rows}
    with open(args.out, "w") as handle:
        json.dump(report, handle, indent=1, default=repr)
    by = {}
    for row in rows:
        key = row["outcome"] if row["outcome"] != "checked" else (
            row["check"]["status"] + ("/" + row["check"]["tier"] if row["check"].get("tier") else ""))
        by[key] = by.get(key, 0) + 1
    print(json.dumps(by, sort_keys=True), f"engine {commit[:7]}{' (dirty)' if dirty else ''}", f"{report['seconds']} s")


if __name__ == "__main__":
    main()
