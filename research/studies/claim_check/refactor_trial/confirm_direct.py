"""Re-run each counterexample outside Claim Check: plain Python, the real module against the refactored one.

For every reported counterexample whose call is plain Python, a fresh interpreter (python -I) imports
the installed module (old) and executes the refactored module's text as a module of the same name
(new), runs the call in each, and prints what each returned or raised. Nothing of the checker's
harness is involved, so this is a second, independent reproduction.  Given the reviews, it does the
same for every call a reviewer gave when requesting changes, which settles whether the reviewer's
difference is real.

Usage: python confirm_direct.py data/tasks.json data/refactors.json data/results.json data/direct.json [data/reviews.json]
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import validate_stdlib as vs  # noqa: E402
from run_trial import splice  # noqa: E402

CHILD = r'''
import ast, importlib, json, sys, types
name, new_source, call = json.loads(sys.stdin.read())
def run(module):
    tree = ast.parse(call, mode="exec")
    space = dict(vars(module))
    # The call names standard-library modules for its values (types.SimpleNamespace, decimal.Decimal, ...).
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id not in space and node.id in sys.stdlib_module_names:
            space[node.id] = importlib.import_module(node.id)
    try:
        for statement in tree.body[:-1]:
            exec(compile(ast.Module([statement], []), "<call>", "exec"), space)
        last = tree.body[-1]
        if isinstance(last, ast.Expr):
            value = eval(compile(ast.Expression(last.value), "<call>", "eval"), space)
        else:
            exec(compile(ast.Module([last], []), "<call>", "exec"), space)
            value = None
        return {"kind": "return", "value": repr(value)}
    except BaseException as error:
        return {"kind": "raise", "value": f"{type(error).__module__}.{type(error).__qualname__}: {error}"[:300]}
old = importlib.import_module(name)
old_result = run(old)
new = types.ModuleType(name)
new.__file__ = old.__file__
exec(compile(new_source, old.__file__, "exec"), new.__dict__)
new_result = run(new)
print(json.dumps({"old": old_result, "new": new_result}))
'''


def module_name(path):
    path = path[:-3]
    if path.endswith("/__init__"):
        path = path[:-9]
    return path.replace("/", ".")


def direct(task, refactor, base, call):
    """Run one call against the installed module and the refactored one, in a fresh interpreter."""
    new_source, _ = splice(base.read(task["path"]), task["function"], refactor["new_source"], refactor.get("imports") or [])
    if "<probe>" in call or "<" in call and " at 0x" in call:
        return {"direct": "not plain Python"}
    try:
        done = subprocess.run([sys.executable, "-I", "-c", CHILD], input=json.dumps([module_name(task["path"]), new_source, call]),
                              capture_output=True, text=True, timeout=30)
        result = json.loads(done.stdout.strip().splitlines()[-1]) if done.stdout.strip() else {"error": done.stderr[-300:]}
    except subprocess.TimeoutExpired:
        result = {"error": "timeout"}
    if "old" in result:
        result["direct"] = "differs" if result["old"] != result["new"] else "same"
    else:
        result["direct"] = "error"
    return result


def main():
    tasks = {t["id"]: t for t in json.load(open(sys.argv[1]))["tasks"]}
    refactors = {r["id"]: r for r in json.load(open(sys.argv[2]))["refactors"]}
    rows = json.load(open(sys.argv[3]))["rows"]
    base = vs.DirTree(vs.STDLIB)
    out = []
    for row in rows:
        check = row.get("check") or {}
        if check.get("status") != "counterexample":
            continue
        call = (check.get("call") or "").split("  # ")[0]
        record = {"source": "claim_check", "id": row["id"], "tier": check.get("tier"), "call": call}
        record.update(direct(tasks[row["id"]], refactors[row["id"]], base, call))
        out.append(record)
        print(record["source"], record["id"], record["tier"], record["direct"], record.get("old", ""), "|", record.get("new", ""))
    if len(sys.argv) > 5:
        for review in json.load(open(sys.argv[5]))["reviews"]:
            if review["verdict"] == "approve":
                continue
            record = {"source": "reviewer", "id": review["id"], "reviewer": review["reviewer"], "call": review["call"].strip()}
            if record["call"]:
                record.update(direct(tasks[review["id"]], refactors[review["id"]], base, record["call"]))
            else:
                record["direct"] = "no call given"
            out.append(record)
            print(record["source"], record["id"], record["direct"], record.get("old", ""), "|", record.get("new", ""))
    with open(sys.argv[4], "w") as handle:
        json.dump(out, handle, indent=1)


if __name__ == "__main__":
    main()
