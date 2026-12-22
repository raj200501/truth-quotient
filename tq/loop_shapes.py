"""Recognize the generic loop shapes proved in tq/lean/LoopShapes.lean.

Each shape is a fixed statement pattern inside one function body: an
accumulator set before a `for` loop (with no statement between that mentions
it) and changed by one statement in the loop, or a `for` loop that leaves at
the first match, by `return` or by setting a variable and `break`. Before
matching, the loop body is normalized to one statement: local assignments
(`y = e`) are inlined into the expressions that use them, and `if c: continue`
guards join the filter condition as `not c`.
The body expressions are kept as source text: the Lean theorems hold for
every body, so they need no translation, but the theorem applies only if the
body behaves as a function of the loop variable. Each match lists what that
takes as assumptions. Anything else is not matched. Matching is syntactic and
trusted, like the rest of the lowerer.

This module only recognizes; nothing here imports or runs repository code.
"""
from __future__ import annotations

import ast
import copy

LEAN_FILE = "LoopShapes.lean"
THEOREMS = {
    "map": "mapLoop_eq", "filter": "filterLoop_eq", "count": "countLoop_eq", "sum": "sumLoop_eq",
    "fold": "foldLoop_eq", "search": "searchLoop_eq", "any": "anyLoop_eq", "all": "allLoop_eq",
}
MEANS = {
    "map": "acc equals [f(x) for x in xs]", "filter": "acc equals [f(x) for x in xs if p(x)]",
    "count": "n equals the number of x in xs with p(x)", "sum": "t equals 0 + f(x1) + f(x2) + ..., which is sum(f(x) for x in xs) for integers",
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
    "raises": "evaluating the body's expressions raises no exception",
    # sumLoop_eq is over Int. On floats the loop rounds after every addition, while sum() in Python 3.12+ adds
    # floats with compensated summation: for ten 0.1s the loop gives 0.9999999999999999 and sum() gives 1.0.
    "integers": "the values added are integers (the theorem is over Int; for floats, sum() in Python 3.12+ "
                "rounds differently from the loop, so the two can differ)",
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
    return (isinstance(node, ast.For) and _target_names(node.target) is not None and node.body
            and (not node.orelse or (len(node.orelse) == 1 and isinstance(node.orelse[0], ast.Return))))


class _Inline(ast.NodeTransformer):
    def __init__(self, lets):
        self.lets = lets

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load) and node.id in self.lets:
            return copy.deepcopy(self.lets[node.id])
        return node


def _stored(statement):
    return {n.id for n in ast.walk(statement) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {
        n.func.value.id for n in ast.walk(statement) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name)}


def _normalize(loop):
    """The loop with its body reduced to one statement, or None.

    Allowed before the last statement: `y = e` (inlined below it) and `if c: continue`
    (joined to the last statement's guard as `not c`). Returns (loop, let values, guards).
    """
    variables = set(_target_names(loop.target))
    lets, guards, values = {}, [], []
    *prefix, last = loop.body
    for statement in prefix:
        assigned = _name_assign(statement)
        if assigned and assigned[0] not in variables:
            value = _Inline(lets).visit(copy.deepcopy(assigned[1]))
            lets[assigned[0]] = value
            values.append(value)
        elif (isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1
              and isinstance(statement.body[0], ast.Continue)):
            guards.append(ast.UnaryOp(op=ast.Not(), operand=_Inline(lets).visit(copy.deepcopy(statement.test))))
        else:
            return None
    if set(lets) & _stored(last):
        return None
    last = _Inline(lets).visit(copy.deepcopy(last))
    if guards:
        if isinstance(last, ast.If) and not last.orelse:
            last = ast.If(test=ast.BoolOp(op=ast.And(), values=guards + [last.test]), body=last.body, orelse=[])
        else:
            last = ast.If(test=guards[0] if len(guards) == 1 else ast.BoolOp(op=ast.And(), values=guards),
                          body=[last], orelse=[])
    reduced = ast.For(target=loop.target, iter=loop.iter, body=[last], orelse=loop.orelse, lineno=loop.lineno)
    return reduced, values, guards


def _earlier(block, index, name):
    """`name = value` before block[index], with no statement in between that mentions `name`."""
    for j in range(index - 1, -1, -1):
        assigned = _name_assign(block[j])
        if assigned and assigned[0] == name:
            return assigned
        if _uses(block[j], name):
            return None
    return None


def _accumulator_name(loop):
    statement = loop.body[0]
    if isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1:
        statement = statement.body[0]
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) \
            and isinstance(statement.value.func, ast.Attribute) and isinstance(statement.value.func.value, ast.Name):
        return statement.value.func.value.id
    if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
        return statement.target.id
    assigned = _name_assign(statement)
    return assigned[0] if assigned else None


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
    if loop.orelse:
        after = loop.orelse[0]
    if not (isinstance(after, ast.Return) and after.value is not None):
        return None
    test, found, default = body.test, body.body[0].value, after.value
    const = lambda n, v: isinstance(n, ast.Constant) and n.value is v
    if const(found, True) and const(default, False):
        return "any", {"p": test}
    if const(found, False) and const(default, True) and isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return "all", {"p": test.operand}
    return "search", {"p": test, "f": found, "d": default}


def _break_search(loop, block, index):
    """`v = d` before the loop; `for x in xs: if p(x): v = f(x); break`."""
    body = loop.body[0]
    if loop.orelse or not (isinstance(body, ast.If) and not body.orelse and len(body.body) == 2
                           and isinstance(body.body[1], ast.Break) and _name_assign(body.body[0])):
        return None
    name, found = _name_assign(body.body[0])
    if name in _target_names(loop.target) or _uses(found, name) or _uses(body.test, name) or _uses(loop.iter, name):
        return None
    init = _earlier(block, index, name)
    if init is None:
        return None
    return "search", {"p": body.test, "f": found, "d": init[1]}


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
        for i, original in enumerate(block):
            if not _simple_for(original) or id(original) in seen:
                continue
            normalized = _normalize(original)
            if normalized is None:
                continue
            statement, let_values, _guards = normalized
            found = None
            if not statement.orelse:
                name = _accumulator_name(statement)
                init = _earlier(block, i, name) if name else None
                if init is not None:
                    found = _accumulator(init, statement)
                if found is None:
                    found = _break_search(statement, block, i)
            if found is None and (statement.orelse or i + 1 < len(block)):
                found = _search(statement, block[i + 1] if i + 1 < len(block) else None)
            if found is None:
                continue
            shape, parts = found
            variables = set(_target_names(statement.target))
            needs, ok = {"iterable", "raises"} | ({"integers"} if shape == "sum" else set()), True
            for value in let_values:
                if _pure(value, variables) is None:
                    ok = False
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
            seen.add(id(original))
            matches.append({
                "line": statement.lineno, "shape": shape, "theorem": "TruthQuotient.LoopShapes." + THEOREMS[shape],
                "means": MEANS[shape], "iterates": ast.unparse(statement.iter),
                "parts": {k: ast.unparse(v) for k, v in parts.items() if v is not None},
                "assumptions": [ASSUMPTIONS[k] for k in sorted(needs)],
            })
    return matches
