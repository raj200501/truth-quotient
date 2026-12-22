"""Sort the loops of real functions by shape, to decide which loop idioms a proof library needs.

Usage: python3 shapes.py REPO_ROOT [REPO_ROOT ...] > results/shapes.json

Population: the same as research/studies/sliced_extraction/scan.py, top-level `def`s of tracked
.py files that contain a `for`, `async for` or `while` anywhere in their body (1,159 functions in
the ten repositories there). Files are parsed, never imported or run.

Each loop gets one shape, by the first rule that matches (nested functions and classes are skipped;
an inner loop is a loop of its own):

  generator      the body yields
  early_exit     the body returns or breaks: a search (find, any, all, first match)
  build_list     appends, extends or inserts into a name: map, or filter if under an `if`
  build_mapping  assigns a subscript of a name, calls add/update/setdefault/pop on one, or groups by key
                 (d[k].append(x))
  fold           augmented assignment, or reassigns a name it also reads: sum, count, max, string building
  check          asserts, or raises outside an except clause: "every item passes", mostly in tests
  effects_only   calls whose results it drops, attribute writes or deletes: writing, logging, mutating objects
  other          anything else

Further tags per loop: what it iterates (range, enumerate, zip, items/keys/values, a parameter, an
attribute, a call, other), whether it nests, has try/except, awaits, has an `else` clause, and is
"plain": every call in it is a builtin from a short pure list or a list/dict/set method on a local
name, so no unknown code runs inside it.
"""
from __future__ import annotations

import ast
import collections
import json
import subprocess
import sys
import warnings
from pathlib import Path

LOOPS = (ast.For, ast.AsyncFor, ast.While)
SKIP = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)
PURE_BUILTINS = {"len", "range", "enumerate", "zip", "reversed", "sorted", "min", "max", "sum", "abs",
                 "int", "str", "float", "bool", "tuple", "list", "dict", "set", "frozenset", "isinstance",
                 "any", "all", "map", "filter", "ord", "chr", "repr", "hash", "divmod", "round", "iter", "next"}
COLLECTION_METHODS = {"append", "extend", "insert", "add", "update", "setdefault", "pop", "get", "items",
                      "keys", "values", "remove", "discard", "index", "count", "copy", "startswith",
                      "endswith", "strip", "lstrip", "rstrip", "split", "join", "lower", "upper", "format",
                      "replace", "find", "rfind", "encode", "decode", "partition", "rpartition", "splitlines"}
SHAPES = ("generator", "early_exit", "build_list", "build_mapping", "fold", "check", "effects_only", "other")


def own_nodes(statements):
    """Nodes of these statements, not descending into nested functions, classes or loops."""
    stack = list(statements)
    while stack:
        node = stack.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, SKIP + LOOPS):
                stack.append(child)


def names_read(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def under_if(loop, target):
    """True if `target` sits inside an `if` within the loop body."""
    stack = [(s, False) for s in loop.body]
    while stack:
        node, inside = stack.pop()
        if node is target:
            return inside
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, SKIP + LOOPS):
                stack.append((child, inside or isinstance(node, ast.If)))
    return False


def shape(loop):
    nodes = list(own_nodes(loop.body))
    if any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in nodes):
        return "generator", None
    if any(isinstance(n, (ast.Return, ast.Break)) for n in nodes):
        return "early_exit", None
    for n in nodes:
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) \
                and n.func.attr in {"append", "extend", "insert"}:
            return "build_list", ("filter" if under_if(loop, n) else "map")
    for n in nodes:
        # Group by key: d[k].append(x) or d[k].add(x).
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Subscript) \
                and n.func.attr in {"append", "extend", "add"}:
            return "build_mapping", "group_by"
        if isinstance(n, (ast.Assign, ast.AugAssign)):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) for t in targets):
                return "build_mapping", None
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name) \
                and n.func.attr in {"add", "update", "setdefault", "pop", "discard", "remove"}:
            return "build_mapping", None
    for n in nodes:
        if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
            return "fold", None
        if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names_read(n.value)
                                             for t in n.targets):
            return "fold", None
    handled = {id(m) for n in nodes if isinstance(n, ast.ExceptHandler) for m in ast.walk(n)}
    if any(isinstance(n, ast.Assert) or (isinstance(n, ast.Raise) and id(n) not in handled) for n in nodes):
        return "check", None
    if any((isinstance(n, ast.Expr) and isinstance(n.value, (ast.Call, ast.Await))) or isinstance(n, ast.Delete)
           or (isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign)) and any(
               isinstance(t, (ast.Attribute, ast.Subscript))
               for t in (n.targets if isinstance(n, ast.Assign) else [n.target]))) for n in nodes):
        return "effects_only", None
    return "other", None


def source_kind(loop, params):
    if isinstance(loop, ast.While):
        test = loop.test
        if isinstance(test, ast.Constant) and test.value is True:
            return "while_true"
        if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE)):
            return "while_counter"
        return "while_state"
    it = loop.iter
    if isinstance(it, ast.Call) and isinstance(it.func, ast.Name) and it.func.id in {"range", "enumerate", "zip", "reversed", "sorted"}:
        return it.func.id
    if isinstance(it, ast.Call) and isinstance(it.func, ast.Attribute) and it.func.attr in {"items", "keys", "values"}:
        return "dict_view"
    if isinstance(it, ast.Name):
        return "parameter" if it.id in params else "local_name"
    if isinstance(it, ast.Attribute):
        return "attribute"
    if isinstance(it, ast.Call):
        return "call"
    return "other"


def plain(loop, locals_):
    for n in own_nodes(loop.body + ([loop.iter] if isinstance(loop, (ast.For, ast.AsyncFor)) else [loop.test])):
        if isinstance(n, ast.Await):
            return False
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name) and f.id in PURE_BUILTINS:
                continue
            if isinstance(f, ast.Attribute) and f.attr in COLLECTION_METHODS and (
                    not isinstance(f.value, ast.Name) or f.value.id in locals_ or isinstance(f.value, ast.Constant)):
                continue
            if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Constant):
                continue
            return False
    return True


def local_names(function):
    names = {a.arg for a in function.args.args + function.args.kwonlyargs + function.args.posonlyargs}
    for n in ast.walk(function):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.add(n.id)
    return names


def scan(root):
    root = root.resolve()
    files = subprocess.run(["git", "-C", str(root), "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
    stats, shapes, sources, tags = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter()
    by_function = collections.Counter()
    production = collections.Counter()
    plain_shapes = collections.Counter()
    examples = collections.defaultdict(list)
    for path in sorted(files):
        try:
            module = ast.parse((root / path).read_bytes())
        except (SyntaxError, ValueError, OSError):
            stats["unparseable_files"] += 1
            continue
        is_test = any(part.startswith("test") or part in {"tests", "testing", "conftest.py"}
                      for part in Path(path).parts)
        for node in module.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            stats["functions"] += 1
            stats["test_functions"] += is_test
            loops = [n for n in ast.walk(node) if isinstance(n, LOOPS)]
            if not loops:
                continue
            stats["with_loop"] += 1
            stats["test_with_loop"] += is_test
            params = {a.arg for a in node.args.args + node.args.kwonlyargs + node.args.posonlyargs}
            locals_ = local_names(node)
            function_shapes, all_plain = set(), True
            for loop in loops:
                kind, sub = shape(loop)
                stats["loops"] += 1
                shapes[kind] += 1
                if not is_test:
                    production[kind] += 1
                if sub:
                    shapes[f"{kind}:{sub}"] += 1
                function_shapes.add(kind)
                sources[source_kind(loop, params)] += 1
                is_plain = plain(loop, locals_)
                all_plain &= is_plain
                if is_plain:
                    plain_shapes[kind] += 1
                    if not is_test:
                        production[f"plain:{kind}"] += 1
                tags["nested"] += any(isinstance(n, LOOPS) for n in own_nodes(loop.body)) or any(
                    isinstance(n, LOOPS) for b in loop.body for n in ast.walk(b) if n is not loop)
                tags["try"] += any(isinstance(n, ast.Try) for n in own_nodes(loop.body))
                tags["async"] += isinstance(loop, ast.AsyncFor) or any(isinstance(n, ast.Await) for n in own_nodes(loop.body))
                tags["else"] += bool(loop.orelse)
                tags["plain"] += is_plain
                if len(examples[kind]) < 3 and is_plain:
                    examples[kind].append(f"{root.name}/{path}:{loop.lineno} in {node.name}")
            by_function[len(loops) if len(loops) < 4 else "4+"] += 1
            stats["functions_all_loops_plain"] += all_plain
            if len(function_shapes) == 1:
                stats["functions_one_shape"] += 1
    return {"repo": root.name, "stats": dict(stats), "shapes": dict(shapes), "plain_shapes": dict(plain_shapes), "production_shapes": dict(production),
            "iterates": dict(sources), "tags": dict(tags), "loops_per_function": {str(k): v for k, v in by_function.items()},
            "plain_examples": dict(examples)}


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    repos = [scan(Path(p)) for p in sys.argv[1:]]
    totals = collections.defaultdict(collections.Counter)
    for r in repos:
        for key in ("stats", "shapes", "production_shapes", "plain_shapes", "iterates", "tags", "loops_per_function"):
            totals[key].update(r[key])
    json.dump({"repos": repos, "totals": {k: dict(v) for k, v in totals.items()}}, sys.stdout, indent=1, sort_keys=True)
    print()
