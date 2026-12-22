"""Recognize the generic loop shapes proved in tq/lean/LoopShapes.lean.

Each shape is a fixed statement pattern inside one function body: an
accumulator set just before a `for` loop and changed by a single statement in
it, or a `for` loop that returns from inside and is followed by a `return`.
The body expressions are kept as source text: the Lean theorems hold for
every body, so they need no translation, but the theorem applies only if the
body behaves as a function of the loop variable. Each match lists what that
takes as assumptions. Anything else is not matched. Matching is syntactic and
trusted, like the rest of the lowerer.

This module only recognizes; nothing here imports or runs repository code.
"""
from __future__ import annotations

import ast

LEAN_FILE = "LoopShapes.lean"
THEOREMS = {
    "map": "mapLoop_eq", "filter": "filterLoop_eq", "count": "countLoop_eq", "sum": "sumLoop_eq",
    "fold": "foldLoop_eq", "search": "searchLoop_eq", "any": "anyLoop_eq", "all": "allLoop_eq",
}
MEANS = {
    "map": "acc equals [f(x) for x in xs]", "filter": "acc equals [f(x) for x in xs if p(x)]",
    "count": "n equals the number of x in xs with p(x)", "sum": "t equals sum(f(x) for x in xs)",
    "fold": "a equals functools.reduce(g, xs, init)", "search": "returns f(x) for the first x with p(x), else d",
    "any": "returns any(p(x) for x in xs)", "all": "returns all(p(x) for x in xs)",
}
PURE_CALLS = {"len", "abs", "min", "max", "int", "str", "float", "bool", "tuple", "isinstance", "ord", "chr",
              "repr", "round", "divmod", "sorted", "sum", "any", "all", "list", "set", "frozenset", "dict"}
PURE_METHODS = {"startswith", "endswith", "strip", "lstrip", "rstrip", "lower", "upper", "split", "join",
                "replace", "find", "rfind", "get", "keys", "values", "items", "count", "index", "format",
                "partition", "rpartition", "casefold", "isdigit", "isalpha", "isspace"}
ASSUMPTIONS = {
    "operators": "operators and comparisons in the body behave as on builtin values (no overloaded __eq__, __add__ ...)",
    "attributes": "attribute reads in the body run no code (no properties or __getattr__ with effects)",
    "methods": "the string and collection methods called in the body are the builtin ones",
    "iterable": "iterating xs yields a finite list of items and has no effects",
}


def _uses(node, name):
    return any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def _pure(node, bound):
    """A body expression the theorems can treat as a function of the loop variables.

    Returns the set of assumption keys it needs, or None if it is not pure enough.
    """
    needs = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr, ast.Lambda, ast.ListComp,
                          ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Starred)):
            return None
        if isinstance(n, ast.Call):
            if n.keywords or any(isinstance(a, ast.Starred) for a in n.args):
                return None
            if isinstance(n.func, ast.Name) and n.func.id in PURE_CALLS and n.func.id not in bound:
                continue
            if isinstance(n.func, ast.Attribute) and n.func.attr in PURE_METHODS:
                needs.add("methods")
                continue
            return None
        if isinstance(n, ast.Attribute):
            needs.add("attributes")
        if isinstance(n, (ast.BinOp, ast.Compare, ast.UnaryOp, ast.BoolOp, ast.Subscript)):
            needs.add("operators")
    return needs


def _target_names(target):
    if isinstance(target, ast.Name):
        return [target.id]
    if isinstance(target, ast.Tuple) and all(isinstance(e, ast.Name) for e in target.elts):
        return [e.id for e in target.elts]
    return None


def _simple_for(node):
    return (isinstance(node, ast.For) and not node.orelse and _target_names(node.target) is not None
            and node.iter is not None and len(node.body) == 1)


def _name_assign(statement):
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Name):
        return statement.targets[0].id, statement.value
    if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name) and statement.value is not None:
        return statement.target.id, statement.value
    return None


def _is_zero(node):
    return isinstance(node, ast.Constant) and type(node.value) is int and node.value == 0


def _accumulator(init, loop):
    """Patterns with `acc = init` right before `for x in xs:` and one statement in the body."""
    name, value = init
    xs, body = loop.iter, loop.body[0]
    variables = _target_names(loop.target)
    if name in variables or _uses(xs, name):
        return None
    guard, statement = None, body
    if isinstance(body, ast.If) and not body.orelse and len(body.body) == 1:
        guard, statement = body.test, body.body[0]
        if _uses(guard, name):
            return None
    # acc = [] ; acc.append(f(x))
    if isinstance(value, ast.List) and not value.elts and isinstance(statement, ast.Expr):
        call = statement.value
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "append"
                and isinstance(call.func.value, ast.Name) and call.func.value.id == name and len(call.args) == 1
                and not call.keywords and not _uses(call.args[0], name)):
            return ("filter" if guard is not None else "map"), {"f": call.args[0], "p": guard}
    if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name) and statement.target.id == name \
            and isinstance(statement.op, ast.Add) and not _uses(statement.value, name):
        # n = 0 ; if p(x): n += 1
        if _is_zero(value) and guard is not None and isinstance(statement.value, ast.Constant) \
                and type(statement.value.value) is int and statement.value.value == 1:
            return "count", {"p": guard}
        # t = 0 ; t += f(x)
        if _is_zero(value) and guard is None:
            return "sum", {"f": statement.value}
    # a = init ; a = g(a, x)   (also a += e from a non-zero start)
    if guard is None:
        if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name) and statement.target.id == name:
            step = ast.BinOp(left=ast.Name(id=name, ctx=ast.Load()), op=statement.op, right=statement.value)
            return "fold", {"g": step, "init": value}
        assigned = _name_assign(statement)
        if assigned and assigned[0] == name and _uses(assigned[1], name):
            return "fold", {"g": assigned[1], "init": value}
    return None


def _search(loop, after):
    """`for x in xs: if p(x): return f(x)` followed by `return d`."""
    body = loop.body[0]
    if not (isinstance(body, ast.If) and not body.orelse and len(body.body) == 1
            and isinstance(body.body[0], ast.Return) and body.body[0].value is not None):
        return None
    if not (isinstance(after, ast.Return) and after.value is not None):
        return None
    test, found, default = body.test, body.body[0].value, after.value
    const = lambda n, v: isinstance(n, ast.Constant) and n.value is v
    if const(found, True) and const(default, False):
        return "any", {"p": test}
    if const(found, False) and const(default, True) and isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return "all", {"p": test.operand}
    return "search", {"p": test, "f": found, "d": default}


def find(function):
    """All recognized loops in one function, outermost statement lists first."""
    matches = []
    blocks = [function.body]
    for n in ast.walk(function):
        if n is not function and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            continue
        for field in ("body", "orelse", "finalbody"):
            block = getattr(n, field, None)
            if n is not function and isinstance(block, list) and block and isinstance(block[0], ast.stmt):
                blocks.append(block)
        if isinstance(n, ast.Try):
            blocks.extend(h.body for h in n.handlers)
    seen = set()
    for block in blocks:
        for i, statement in enumerate(block):
            if not _simple_for(statement) or id(statement) in seen:
                continue
            found = None
            if i > 0 and _name_assign(block[i - 1]):
                found = _accumulator(_name_assign(block[i - 1]), statement)
            if found is None and i + 1 < len(block):
                found = _search(statement, block[i + 1])
            if found is None:
                continue
            shape, parts = found
            variables = set(_target_names(statement.target))
            needs, ok = {"iterable"}, True
            for key, expr in parts.items():
                # `init` is evaluated once, before the loop, so the theorem takes its value as given.
                if expr is None or key == "init":
                    continue
                pure = _pure(expr, variables)
                if pure is None:
                    ok = False
                    break
                needs |= pure
            if not ok:
                continue
            seen.add(id(statement))
            matches.append({
                "line": statement.lineno, "shape": shape, "theorem": "TruthQuotient.LoopShapes." + THEOREMS[shape],
                "means": MEANS[shape], "iterates": ast.unparse(statement.iter),
                "parts": {k: ast.unparse(v) for k, v in parts.items() if v is not None},
                "assumptions": [ASSUMPTIONS[k] for k in sorted(needs)],
            })
    return matches
