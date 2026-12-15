"""Engine validation on Python's standard library (trusted code, nothing downloaded).

Two measurements on the same functions:
  recall          planted single-point bugs (mutants); a mutant is caught when the checker
                  returns a counterexample that a fresh process reproduces;
  false positives behavior-preserving rewrites (renamed locals, reformatting, return
                  through a variable, a dead branch, if/else as a conditional expression);
                  any counterexample here is a checker bug.
An ablation runs the same search with every parameter typed "anything" and no seed
constants, to show what input inference contributes.

Usage: python validate_stdlib.py OUT.json [--functions N] [--mutants K] [--workers W] [--sample RESULTS.json]

--sample takes the functions from an earlier results file instead of choosing them by the
probes, in the same order, so the planted changes and rewrites are the same ones and two
engine versions are compared on identical cases (the probes still run, for the identity check).
"""
import argparse
import ast
import copy
import json
import os
import random
import subprocess
import sys
import sysconfig
import time
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)

from tq.claimcheck import engine, functions  # noqa: E402
from tq.claimcheck.slicer import DirTree, OverlayTree  # noqa: E402

STDLIB = sysconfig.get_paths()["stdlib"]
MODULES = ["textwrap.py", "shlex.py", "html/__init__.py", "posixpath.py", "ntpath.py", "fnmatch.py", "colorsys.py",
           "statistics.py", "bisect.py", "heapq.py", "calendar.py", "urllib/parse.py", "difflib.py", "operator.py",
           "base64.py", "quopri.py", "reprlib.py", "glob.py", "keyword.py", "json/decoder.py", "json/encoder.py",
           "email/utils.py", "email/quoprimime.py", "email/_parseaddr.py", "gettext.py", "nturl2path.py",
           "string/__init__.py", "_pydatetime.py", "_strptime.py", "fractions.py", "ipaddress.py", "graphlib.py",
           "tomllib/_parser.py", "csv.py", "locale.py", "pprint.py", "copy.py", "functools.py", "stringprep.py"]
BANNED = {"open", "exec", "eval", "compile", "input", "print", "system", "popen", "remove", "unlink", "rmdir", "mkdir",
          "makedirs", "chdir", "getcwd", "listdir", "scandir", "walk", "stat", "lstat", "exists", "isdir", "isfile",
          "islink", "getmtime", "getsize", "time", "sleep", "random", "urandom", "environ", "getenv", "expanduser",
          "realpath", "abspath", "readlink", "getlocale", "setlocale", "localeconv", "warn", "monotonic", "now", "today"}


# -- picking functions -----------------------------------------------------------------

def overridden(tree):
    """Names that a later import rebinds, usually to a C accelerator (`from _heapq import *`).

    The Python definition of such a function never runs in the real module, so a
    planted change in it cannot change behavior; the checker (faithfully) runs the
    accelerated version and reports the change as not exercised.  They are left out.
    """
    import importlib
    out = set()
    for node in tree.body:
        if isinstance(node, ast.Try):
            body = node.body
        else:
            body = [node]
        for statement in body:
            if not isinstance(statement, ast.ImportFrom) or not statement.module or statement.level:
                continue
            for alias in statement.names:
                if alias.name == "*":
                    try:
                        module = importlib.import_module(statement.module)
                    except ImportError:
                        continue
                    out |= set(getattr(module, "__all__", None) or [n for n in dir(module) if not n.startswith("__")])
                else:
                    out.add(alias.asname or alias.name)
    return out


def candidates(tree, path):
    out = []
    shadowed = overridden(tree)
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef) or node.decorator_list or node.name in shadowed:
            continue
        args = node.args
        if not (args.posonlyargs + args.args) or len(args.posonlyargs + args.args + args.kwonlyargs) > 5:
            continue
        names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)} | {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}
        if names & BANNED:
            continue
        if any(isinstance(n, (ast.Yield, ast.YieldFrom, ast.Await, ast.Global, ast.Nonlocal)) for n in ast.walk(node)):
            continue
        if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)) for n in ast.walk(node) if n is not node):
            continue  # factories return new functions, which the checker compares by name only
        lines = node.end_lineno - node.lineno + 1
        if lines < 3 or lines > 80:
            continue
        out.append((path, node.name))
    return out


# -- editing one node in place ----------------------------------------------------------

def offsets(source):
    starts = [0]
    for line in source.splitlines(keepends=True):
        starts.append(starts[-1] + len(line.encode("utf-8")))
    return starts


def replace(source, node, text):
    data = source.encode("utf-8")
    starts = offsets(source)
    a = starts[node.lineno - 1] + node.col_offset
    b = starts[node.end_lineno - 1] + node.end_col_offset
    return (data[:a] + text.encode("utf-8") + data[b:]).decode("utf-8")


SWAP_CMP = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
            ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}
SWAP_BIN = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult, ast.Div: ast.Mult,
            ast.Mod: ast.FloorDiv, ast.BitAnd: ast.BitOr, ast.BitOr: ast.BitAnd, ast.LShift: ast.RShift, ast.RShift: ast.LShift}


def mutation_sites(function):
    """(operator, node, replacement text) for every single-point mutation in a function body."""
    sites = []
    for node in ast.walk(function):
        if node is function:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in SWAP_CMP:
            new = copy.deepcopy(node)
            new.ops = [SWAP_CMP[type(node.ops[0])]()]
            sites.append(("comparison", node, ast.unparse(new)))
        elif isinstance(node, ast.BinOp) and type(node.op) in SWAP_BIN:
            new = copy.deepcopy(node)
            new.op = SWAP_BIN[type(node.op)]()
            sites.append(("arithmetic", node, f"({ast.unparse(new)})"))
        elif isinstance(node, ast.BoolOp):
            new = copy.deepcopy(node)
            new.op = ast.Or() if isinstance(node.op, ast.And) else ast.And()
            sites.append(("boolean", node, f"({ast.unparse(new)})"))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            sites.append(("constant", node, repr(not node.value)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, int) and abs(node.value) < 10 ** 6:
            sites.append(("constant", node, repr(node.value + 1)))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            sites.append(("negation", node, f"({ast.unparse(node.operand)})"))
        elif isinstance(node, (ast.If, ast.While)) and not isinstance(node.test, ast.Constant):
            sites.append(("condition", node.test, f"(not ({ast.unparse(node.test)}))"))
    for parent in ast.walk(function):
        for field in ("body", "orelse"):
            body = getattr(parent, field, None)
            if not isinstance(body, list) or len(body) < 2:
                continue
            for statement in body[:-1]:
                if isinstance(statement, (ast.Assign, ast.AugAssign, ast.Expr)) and not (
                        isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)):
                    sites.append(("deletion", statement, "pass"))
    return sites


# -- behavior-preserving rewrites ------------------------------------------------------------

def function_text(function):
    return ast.unparse(function)


def rename_locals(function):
    params = {a.arg for a in ast.walk(function.args) if isinstance(a, ast.arg)}
    declared = {n for s in ast.walk(function) if isinstance(s, (ast.Global, ast.Nonlocal)) for n in s.names}
    nested = {id(n) for d in ast.walk(function) if d is not function and isinstance(d, (ast.FunctionDef, ast.Lambda, ast.ClassDef))
              for n in ast.walk(d)}
    stored = {n.id for n in ast.walk(function) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and id(n) not in nested}
    rename = {name: f"{name}_v2" for name in stored - params - declared}
    if not rename:
        return None
    new = copy.deepcopy(function)
    for node in ast.walk(new):
        if isinstance(node, ast.Name) and node.id in rename:
            node.id = rename[node.id]
    return new


def return_through_variable(function):
    new = copy.deepcopy(function)
    for parent in ast.walk(new):
        for field in ("body", "orelse", "finalbody"):
            body = getattr(parent, field, None)
            if not isinstance(body, list):
                continue
            for i, statement in enumerate(body):
                if isinstance(statement, ast.Return) and statement.value is not None:
                    body[i:i + 1] = [ast.Assign(targets=[ast.Name(id="_result_v2", ctx=ast.Store())], value=statement.value, lineno=0),
                                     ast.Return(value=ast.Name(id="_result_v2", ctx=ast.Load()))]
                    return ast.fix_missing_locations(new)
    return None


def dead_branch(function):
    new = copy.deepcopy(function)
    position = 1 if (new.body and isinstance(new.body[0], ast.Expr) and isinstance(new.body[0].value, ast.Constant)) else 0
    new.body.insert(position, ast.If(test=ast.Constant(value=False), body=[ast.Return(value=ast.Constant(value=None))], orelse=[]))
    return ast.fix_missing_locations(new)


def conditional_expression(function):
    new = copy.deepcopy(function)
    for parent in ast.walk(new):
        for field in ("body", "orelse"):
            body = getattr(parent, field, None)
            if not isinstance(body, list):
                continue
            for i, statement in enumerate(body):
                if (isinstance(statement, ast.If) and len(statement.body) == 1 and len(statement.orelse) == 1
                        and isinstance(statement.body[0], ast.Return) and isinstance(statement.orelse[0], ast.Return)
                        and statement.body[0].value is not None and statement.orelse[0].value is not None):
                    body[i] = ast.Return(value=ast.IfExp(test=statement.test, body=statement.body[0].value, orelse=statement.orelse[0].value))
                    return ast.fix_missing_locations(new)
    return None


CONTROLS = {"reformat": lambda f: copy.deepcopy(f), "rename_locals": rename_locals, "return_variable": return_through_variable,
            "dead_branch": dead_branch, "conditional_expression": conditional_expression}


def replace_function(source, function, new_function):
    lines = source.splitlines(keepends=True)
    first = min([function.lineno] + [d.lineno for d in function.decorator_list])
    text = ast.unparse(new_function) + "\n"
    return "".join(lines[:first - 1]) + text + "".join(lines[function.end_lineno:])


# -- running ------------------------------------------------------------------------------------

def find(tree, name):
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    return None


def run_case(case):
    path, name, kind, label, new_source, budget, ablate = case
    base = DirTree(STDLIB)
    old_source = base.read(path)
    old_fn = find(ast.parse(old_source), name)
    new_fn = find(ast.parse(new_source), name)
    old_lines, new_lines = old_source.splitlines(), new_source.splitlines()
    lines_old, lines_new = functions.changed_lines(old_lines, new_lines, old_fn, new_fn)
    change = {"qualname": name, "status": "modified", "old": old_fn, "new": new_fn, "changed_old": lines_old, "changed_new": lines_new}
    new_tree = OverlayTree(base, {path: new_source})
    started = time.monotonic()
    if ablate:
        job, reason = engine.build_job(base, new_tree, path, change, budget)
        if job is None:
            return {"path": path, "function": name, "kind": kind, "label": label, "ablate": True, "status": "unknown", "reason": reason}
        for p in job["params"]:
            p["spec"] = {"t": "any"}
        job["seeds"] = {}
        job["explicit"] = []
        from tq.claimcheck import sandbox
        result = sandbox.run_job(job, seconds=budget["seconds"] * 3 + 40)
        result["repro"] = {"reproduced": result.get("status") == "counterexample"}
    else:
        result = engine.check_change(base, new_tree, path, change, budget=budget)
    counterexample = result.get("counterexample") or {}
    coverage = result.get("coverage") or {}
    line_ran = any(v.get("reached", 0) > 0 for v in coverage.values()) if coverage else None
    return {"path": path, "function": name, "kind": kind, "label": label, "ablate": ablate,
            "status": result.get("status"), "reason": result.get("reason"),
            "tier": result.get("tier"), "caveats": result.get("caveats"), "line_ran": line_ran,
            "reproduced": bool((result.get("repro") or {}).get("reproduced")),
            "class": counterexample.get("class"), "call": (counterexample.get("call") or "")[:300],
            "old": counterexample.get("old"), "new": counterexample.get("new"),
            "counts": result.get("counts"), "coverage": result.get("coverage"), "inputs_from": result.get("inputs_from"),
            "seconds": round(time.monotonic() - started, 2)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--functions", type=int, default=80)
    parser.add_argument("--mutants", type=int, default=6)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--examples", type=int, default=150)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--seed", type=int, default=20261213)
    parser.add_argument("--sample", help="results file whose functions to re-use (same planted changes)")
    args = parser.parse_args()
    budget = {"max_examples": args.examples, "seconds": args.seconds, "call_timeout": 1.0}
    rng = random.Random(args.seed)
    base = DirTree(STDLIB)
    pool = []
    for module in MODULES:
        source = base.read(module)
        if source is None:
            continue
        pool += candidates(ast.parse(source), module)
    rng.shuffle(pool)
    print(f"{len(pool)} candidate functions in {len(MODULES)} modules", flush=True)

    # Probe: compare each function with itself; keep those whose original returns on most inputs.
    probes = [(path, name, "identity", "identity", base.read(path), budget, False) for path, name in pool[:args.functions * 2]]
    with ProcessPoolExecutor(args.workers) as executor:
        probed = list(executor.map(run_case, probes))
    chosen = []
    for probe in probed:
        counts = probe.get("counts") or {}
        if probe["status"] == "no_difference" and counts.get("examples") and counts.get("old_returned", 0) >= 0.2 * counts["examples"]:
            chosen.append((probe["path"], probe["function"]))
    chosen = chosen[:args.functions]
    print(f"probed {len(probed)}; identity false positives: {sum(p['status'] == 'counterexample' for p in probed)}; usable: {len(chosen)}", flush=True)
    if args.sample:
        with open(args.sample) as handle:
            listed = json.load(handle)["functions"]
        known = set(pool)
        chosen = [tuple(entry.split("::", 1)) for entry in listed]
        missing = [f"{p}::{n}" for p, n in chosen if (p, n) not in known]
        if missing:
            sys.exit(f"--sample names functions this Python's standard library does not have: {missing[:5]}")
        print(f"using the {len(chosen)} functions of {os.path.basename(args.sample)}", flush=True)

    cases = []
    for path, name in chosen:
        source = base.read(path)
        tree = ast.parse(source)
        function = find(tree, name)
        sites = mutation_sites(function)
        rng.shuffle(sites)
        made = 0
        for operator, node, text in sites:
            mutant = replace(source, node, text)
            try:
                mutant_fn = find(ast.parse(mutant), name)
            except SyntaxError:
                continue
            if mutant_fn is None or ast.dump(mutant_fn, include_attributes=False) == ast.dump(function, include_attributes=False):
                continue
            cases.append((path, name, "mutant", operator, mutant, budget, False))
            cases.append((path, name, "mutant", operator, mutant, budget, True))
            made += 1
            if made >= args.mutants:
                break
        for label, rewrite in CONTROLS.items():
            new_function = rewrite(function)
            if new_function is None:
                continue
            cases.append((path, name, "control", label, replace_function(source, function, new_function), budget, False))
    print(f"{len(chosen)} functions, {sum(c[2] == 'mutant' and not c[6] for c in cases)} mutants, {sum(c[2] == 'control' for c in cases)} controls", flush=True)
    started = time.monotonic()
    with ProcessPoolExecutor(args.workers) as executor:
        results = list(executor.map(run_case, cases))
    commit = subprocess.run(["git", "-C", HERE, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = bool(subprocess.run(["git", "-C", HERE, "status", "--porcelain", "--", "../../../tq/claimcheck"],
                                capture_output=True, text=True).stdout.strip())
    report = {"date": time.strftime("%Y-%m-%d", time.gmtime()), "engine_commit": commit, "engine_dirty": dirty,
              "python": sys.version.split()[0], "budget": budget, "seed": args.seed, "sample": os.path.basename(args.sample) if args.sample else None,
              "functions": [f"{p}::{n}" for p, n in chosen], "probes": probed, "results": results,
              "seconds": round(time.monotonic() - started, 1)}
    with open(args.out, "w") as handle:
        json.dump(report, handle, indent=1, default=repr)
    summarize(report)


def summarize(report):
    results = report["results"]
    for ablate in (False, True):
        mutants = [r for r in results if r["kind"] == "mutant" and r["ablate"] == ablate]
        caught = [r for r in mutants if r["status"] == "counterexample" and r["reproduced"]]
        unknown = [r for r in mutants if r["status"] == "unknown"]
        print(f"{'ablation (no inference)' if ablate else 'full checker'}: mutants {len(mutants)}, caught {len(caught)}"
              f" ({100 * len(caught) / max(1, len(mutants)):.1f}%), unknown {len(unknown)}")
        by = {}
        for r in mutants:
            by.setdefault(r["label"], [0, 0])
            by[r["label"]][1] += 1
            by[r["label"]][0] += r["status"] == "counterexample" and r["reproduced"]
        print("   by operator:", {k: f"{a}/{b}" for k, (a, b) in sorted(by.items())})
        ran = [r for r in mutants if r.get("line_ran")]
        ran_caught = [r for r in ran if r["status"] == "counterexample" and r["reproduced"]]
        aside_only = sum(not r.get("line_ran") and any(c.get("reached_only_by_inputs_set_aside") for c in (r.get("coverage") or {}).values())
                         for r in mutants)
        print(f"   mutants whose changed line ran in a compared input: {len(ran)}, caught {len(ran_caught)}"
              f" ({100 * len(ran_caught) / max(1, len(ran)):.1f}%); changed line ran in no compared input: "
              f"{sum(r.get('line_ran') is False for r in mutants)} (only in inputs set aside: {aside_only})")
        if not ablate:
            tiers = {}
            for r in caught:
                tiers[r.get("tier") or "?"] = tiers.get(r.get("tier") or "?", 0) + 1
            print("   caught by evidence tier:", tiers)
    controls = [r for r in results if r["kind"] == "control"]
    false = [r for r in controls if r["status"] == "counterexample"]
    print(f"controls {len(controls)}, counterexamples (false positives) {len(false)}, unknown {sum(r['status'] == 'unknown' for r in controls)}")
    probes = report.get("probes") or []
    print(f"identity probes {len(probes)}, counterexamples (false positives) {sum(p['status'] == 'counterexample' for p in probes)}")
    for r in false[:10]:
        print("   FP:", r["path"], r["function"], r["label"], r["call"][:120], r["old"], r["new"])


if __name__ == "__main__":
    main()
