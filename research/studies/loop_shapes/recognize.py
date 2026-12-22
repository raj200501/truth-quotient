"""How many real loops does tq/loop_shapes.py recognize, by shape?

Usage: python3 recognize.py REPO_ROOT [REPO_ROOT ...] > results/recognized.json

Same population as shapes.py: top-level `def`s of tracked .py files. Counts recognized loops in
production files and in test files, with up to five production examples per shape, and says why the
plain production loops of the target shapes (search, list build, fold; see shapes.py) were missed. Files are
parsed, never imported or run.
"""
from __future__ import annotations

import ast
import collections
import json
import subprocess
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq import loop_shapes  # noqa: E402


def is_test(path):
    return any(part.startswith("test") or part in {"tests", "testing", "conftest.py"} for part in Path(path).parts)


def scan(root):
    files = subprocess.run(["git", "-C", str(root), "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
    production, tests, assumptions = collections.Counter(), collections.Counter(), collections.Counter()
    examples = collections.defaultdict(list)
    functions = 0
    for path in sorted(files):
        try:
            module = ast.parse((root / path).read_bytes())
        except (SyntaxError, ValueError, OSError):
            continue
        for node in module.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            matches = loop_shapes.find(node, loop_shapes.module_bindings(module), module=module)
            functions += bool(matches)
            by_line = {}
            for m in matches:
                by_line.setdefault(m["line"], []).append(m)
            matches = [dict(ms[0], shape="pair") if len(ms) > 1 else ms[0] for ms in by_line.values()]
            for m in matches:
                (tests if is_test(path) else production)[m["shape"]] += 1
                if not is_test(path):
                    production["with_contracts"] += bool(m["contracts"])
                    production["with_effects"] += bool(m["effects"])
                    production["lowered_from_while"] += bool(m["lowered_from_while"])
                    if m.get("existing_accumulator"):
                        production["existing_" + m["accumulator_evidence"]] += 1
                if not is_test(path):
                    for a in m["assumptions"]:
                        assumptions[a] += 1
                    if len(examples[m["shape"]]) < 5:
                        examples[m["shape"]].append(f"{root.name}/{path}:{m['line']} {m['parts']}")
    return {"repo": root.name, "functions_with_a_match": functions, "production": dict(production),
            "tests": dict(tests), "production_assumptions": dict(assumptions), "examples": dict(examples)}


def misses(root):
    """Why plain production loops of the three target shapes were not recognized."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("shapes", Path(__file__).with_name("shapes.py"))
    shapes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(shapes)
    files = subprocess.run(["git", "-C", str(root), "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
    reasons = collections.Counter()
    for path in sorted(files):
        if is_test(path):
            continue
        try:
            module = ast.parse((root / path).read_bytes())
        except (SyntaxError, ValueError, OSError):
            continue
        for node in module.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            found = {m["line"] for m in loop_shapes.find(node, loop_shapes.module_bindings(module), module=module)}
            local = shapes.local_names(node)
            parents = {id(c): p for p in ast.walk(node) for c in ast.iter_child_nodes(p)}
            for loop in ast.walk(node):
                if not isinstance(loop, shapes.LOOPS):
                    continue
                kind = shapes.shape(loop)[0]
                if kind not in {"early_exit", "build_list", "fold"} or not shapes.plain(loop, local):
                    continue
                if loop.lineno in found:
                    reasons["recognized"] += 1
                elif not isinstance(loop, ast.For):
                    reasons["while loop"] += 1
                elif loop.orelse:
                    reasons["for-else"] += 1
                elif len(loop.body) > 1:
                    reasons["body has more than one statement"] += 1
                elif any(isinstance(n, ast.Break) for n in ast.walk(loop)):
                    reasons["break instead of return"] += 1
                elif isinstance(loop.body[0], (ast.For, ast.While)):
                    reasons["nested loop"] += 1
                elif kind == "early_exit":
                    reasons["search without a plain return after it"] += 1
                else:
                    reasons["accumulator not set just before, or other"] += 1
    return dict(reasons)


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    repos = [dict(scan(Path(p).resolve()), unrecognized_plain_targets=misses(Path(p).resolve())) for p in sys.argv[1:]]
    totals = collections.defaultdict(collections.Counter)
    for r in repos:
        for key in ("production", "tests", "production_assumptions", "unrecognized_plain_targets"):
            totals[key].update(r[key])
        totals["functions"]["with_a_match"] += r["functions_with_a_match"]
    json.dump({"repos": repos, "totals": {k: dict(v) for k, v in totals.items()}}, sys.stdout, indent=1, sort_keys=True)
    print()
