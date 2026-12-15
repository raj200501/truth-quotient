"""Loop, recursion and library idioms lowered to the sort/take IR (sliced mode only).

A loop or a recursive function is accepted only in one of a few fixed shapes.
Each shape has a Lean transliteration in tq/lean/LoopIdioms.lean, written as a
state machine (a fold over an explicit state) or as structural recursion, and
proved equal to List.take for every input list. Matching a Python shape to its
Lean model is trusted, like the rest of the AST lowerer. Every lowering is also
run against the original Python function on exhaustive small inputs before it
is accepted, so a recognizer bug shows up as "unknown", not as a proof.

A library call that is implemented in C (heapq.nsmallest) is accepted through
its documented contract. The contract is recorded as an assumption, never as
a proof. Anything else stays unknown, with the reason.
"""
from __future__ import annotations

import ast
import copy
import itertools

LEAN_FILE = "LoopIdioms.lean"
LEMMAS = {
    "break-take": "breakTake_eq_take",
    "break-take-eq": "breakTakeEq_eq_take",
    "enumerate-break-take": "enumBreakTake_eq_take",
    "enumerate-filter-take": "enumFilterTake_eq_take",
    "recursive-take": "recTake_eq_take",
}
SHAPES = {
    "break-take": "acc = []; for x in xs: if len(acc) >= k: break; acc.append(x)",
    "break-take-eq": "acc = []; for x in xs: if len(acc) == k: break; acc.append(x)",
    "enumerate-break-take": "acc = []; for i, x in enumerate(xs): if i >= k: break; acc.append(x)",
    "enumerate-filter-take": "acc = []; for i, x in enumerate(xs): if i < k: acc.append(x)",
    "recursive-take": "def f(xs, k): if k <= 0 or not xs: return []; return [xs[0]] + f(xs[1:], k - 1)",
}
NSMALLEST_CONTRACT = ("heapq.nsmallest(n, iterable, key=key) returns sorted(iterable, key=key)[:n] for n >= 0, "
                      "as the Python documentation states; the C implementation (_heapq) is not modeled")
RECURSION_LIMIT = ("CPython raises RecursionError when recursion is deeper than sys.getrecursionlimit() "
                   "(1000 by default); the proof covers calls with min(k, len(xs)) below that limit")
IDIOM_BUILTINS = {"sorted": sorted, "len": len, "enumerate": enumerate}

_MIRROR = {ast.GtE: ast.LtE, ast.LtE: ast.GtE, ast.Eq: ast.Eq, ast.Lt: ast.Gt, ast.Gt: ast.Lt}


def _name(node, value=None):
    return isinstance(node, ast.Name) and (value is None or node.id == value)


def _const(node, value):
    return isinstance(node, ast.Constant) and type(node.value) is int and node.value == value


def _call(node, func, count):
    return (isinstance(node, ast.Call) and _name(node.func, func) and len(node.args) == count
            and not node.keywords and not any(isinstance(a, ast.Starred) for a in node.args))


def _compare(node, left, kinds, right):
    """`left OP right` for OP in kinds, or the mirrored `right OP' left`."""
    if not isinstance(node, ast.Compare) or len(node.ops) != 1:
        return False
    a, op, b = node.left, node.ops[0], node.comparators[0]
    return any((type(op) is kind and left(a) and right(b)) or (type(op) is _MIRROR[kind] and left(b) and right(a))
               for kind in kinds)


def _append(statement, acc, value):
    call = statement.value if isinstance(statement, ast.Expr) else None
    return (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and _name(call.func.value, acc)
            and call.func.attr == "append" and len(call.args) == 1 and not call.keywords
            and _name(call.args[0], value))


def _break_if(statement):
    return (isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1
            and isinstance(statement.body[0], ast.Break))


def _uses(node, names):
    return any(isinstance(n, ast.Name) and n.id in names for n in ast.walk(node))


def _empty_list_target(statement):
    if (isinstance(statement, ast.Assign) and len(statement.targets) == 1 and _name(statement.targets[0])
            and isinstance(statement.value, ast.List) and not statement.value.elts):
        return statement.targets[0].id
    return None


def match_loop(statement, acc, k):
    """Return (idiom, iterable) if statement is a recognized loop filling the fresh list `acc`."""
    if not isinstance(statement, ast.For) or statement.orelse:
        return None
    body, target = statement.body, statement.target
    kname = lambda n: _name(n, k)
    if _name(target):
        x = target.id
        if x in {acc, k} or _uses(statement.iter, {acc, x}):
            return None
        if len(body) == 2 and _break_if(body[0]) and _append(body[1], acc, x):
            length = lambda n: _call(n, "len", 1) and _name(n.args[0], acc)
            if _compare(body[0].test, length, (ast.GtE,), kname):
                return "break-take", statement.iter
            if _compare(body[0].test, length, (ast.Eq,), kname):
                return "break-take-eq", statement.iter
        return None
    if (isinstance(target, ast.Tuple) and len(target.elts) == 2 and all(_name(e) for e in target.elts)
            and _call(statement.iter, "enumerate", 1)):
        i, x = target.elts[0].id, target.elts[1].id
        iterable = statement.iter.args[0]
        if len({i, x, acc, k}) != 4 or _uses(iterable, {acc, i, x}):
            return None
        index = lambda n: _name(n, i)
        if (len(body) == 2 and _break_if(body[0]) and _append(body[1], acc, x)
                and _compare(body[0].test, index, (ast.GtE,), kname)):
            return "enumerate-break-take", iterable
        if (len(body) == 1 and isinstance(body[0], ast.If) and not body[0].orelse and len(body[0].body) == 1
                and _append(body[0].body[0], acc, x) and _compare(body[0].test, index, (ast.Lt,), kname)):
            return "enumerate-filter-take", iterable
    return None


def record(idiom, first, last):
    return {"idiom": idiom, "lines": [first, last], "shape": SHAPES[idiom],
            "lean_lemma": "TruthQuotient." + LEMMAS[idiom], "lean_file": "tq/lean/" + LEAN_FILE}


def normalize(body, k, idioms):
    """Replace `acc = []` followed by a recognized loop with `acc = iterable[:k]`.

    Only the value IR is built from the rewritten statements; the original
    function, loop included, is what executes in every differential check.
    """
    result, index = [], 0
    while index < len(body):
        statement = body[index]
        acc = _empty_list_target(statement)
        found = match_loop(body[index + 1], acc, k) if acc and index + 1 < len(body) else None
        if found:
            idiom, iterable = found
            rewritten = ast.Assign(targets=[ast.Name(acc, ast.Store())],
                                   value=ast.Subscript(copy.deepcopy(iterable),
                                                       ast.Slice(None, ast.Name(k, ast.Load()), None), ast.Load()))
            ast.fix_missing_locations(ast.copy_location(rewritten, statement))
            idioms.append(record(idiom, statement.lineno, body[index + 1].end_lineno))
            result.append(rewritten)
            index += 2
            continue
        result.append(statement)
        index += 1
    return result


def is_recursive_take(node):
    """def f(xs, k): if k <= 0 or not xs: return [] / return [xs[0]] + f(xs[1:], k - 1)"""
    if not isinstance(node, ast.FunctionDef) or node.decorator_list:
        return False
    args = node.args
    if args.posonlyargs or args.vararg or args.kwarg or args.kwonlyargs or args.defaults or len(args.args) != 2:
        return False
    xs, k = args.args[0].arg, args.args[1].arg
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) and isinstance(body[0].value.value, str):
        body = body[1:]
    if len(body) != 2 or not isinstance(body[0], ast.If) or body[0].orelse or not isinstance(body[1], ast.Return):
        return False
    base = body[0]
    if not (len(base.body) == 1 and isinstance(base.body[0], ast.Return) and isinstance(base.body[0].value, ast.List)
            and not base.body[0].value.elts):
        return False
    kname = lambda n: _name(n, k)
    zero = lambda n: (_compare(n, kname, (ast.LtE, ast.Eq), lambda b: _const(b, 0))
                      or _compare(n, kname, (ast.Lt,), lambda b: _const(b, 1)))
    length = lambda n: _call(n, "len", 1) and _name(n.args[0], xs)
    empty = lambda n: ((isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not) and _name(n.operand, xs))
                       or _compare(n, length, (ast.Eq,), lambda b: _const(b, 0)))
    test = base.test
    if not (isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or) and len(test.values) == 2
            and ((zero(test.values[0]) and empty(test.values[1])) or (empty(test.values[0]) and zero(test.values[1])))):
        return False
    step = body[1].value
    head = (isinstance(step, ast.BinOp) and isinstance(step.op, ast.Add) and isinstance(step.left, ast.List)
            and len(step.left.elts) == 1 and isinstance(step.left.elts[0], ast.Subscript)
            and _name(step.left.elts[0].value, xs) and _const(step.left.elts[0].slice, 0))
    if not head or not _call(step.right, node.name, 2):
        return False
    rest, smaller = step.right.args
    return (isinstance(rest, ast.Subscript) and _name(rest.value, xs) and isinstance(rest.slice, ast.Slice)
            and _const(rest.slice.lower, 1) and rest.slice.upper is None and rest.slice.step is None
            and isinstance(smaller, ast.BinOp) and isinstance(smaller.op, ast.Sub) and _name(smaller.left, k)
            and _const(smaller.right, 1))


def _evaluate(expression, posts, k, key):
    if expression.op == "input":
        return posts
    child = _evaluate(expression.child, posts, k, key)
    return child[:k] if expression.op == "take" else sorted(child, key=key)


def falsify(function, expression, representation, max_n=4):
    """Run the original function on every small input; return the first disagreement, else None.

    Inputs: n <= max_n posts, scores in {-1, 0, 1} (ties included), every ID
    order, and 0 <= k <= n + 2. The input list must also come back unchanged.
    """
    tuples = representation == "tuple"
    key = (lambda p: (-p[0], p[1])) if tuples else (lambda p: (-p["score"], p["id"]))
    checked = 0
    for n in range(max_n + 1):
        for scores in itertools.product((-1, 0, 1), repeat=n):
            for ids in itertools.permutations(range(n)):
                for k in range(n + 3):
                    rows = list(zip(scores, ids))
                    posts = rows if tuples else [{"score": s, "id": i} for s, i in rows]
                    before = list(posts) if tuples else [dict(p) for p in posts]
                    try:
                        actual = function(posts, k)
                    except Exception as exc:  # any exception is a disagreement with the IR
                        return {"posts": before, "k": k, "error": type(exc).__name__}, checked
                    checked += 1
                    if posts != before or actual != _evaluate(expression, before, k, key):
                        return {"posts": before, "k": k}, checked
    return None, checked
