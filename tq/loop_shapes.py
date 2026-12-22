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

Contracts widen what a body may call. A value contract treats a library
function (json.loads, re.search, os.path.join ...) as a function of its
arguments, as its documentation describes. An output contract lets a body
print or log: the call writes a line and changes nothing the loop reads, so
the value theorem still holds, and the match lists the lines it writes. A
module function is accepted only when the module's imports bind its name to
that standard-library module; without the imports (a diff snippet), that
binding is listed as an assumption. Contracts are assumptions, not proofs.

This module only recognizes; nothing here imports or runs repository code.
"""
from __future__ import annotations

import ast
import copy

LEAN_FILE = "LoopShapes.lean"
DICT_LEAN_FILE = "DictShapes.lean"
WHILE_LEAN_FILE = "WhileShapes.lean"
MULTI_LEAN_FILE = "MultiShapes.lean"
MULTI_THEOREMS = {"flat": "MultiShapes.flatLoop_eq", "dedup": "MultiShapes.dedupLoop_out"}
DEDUP_THEOREMS = ["MultiShapes.dedup_sublist", "MultiShapes.dedup_nodup", "MultiShapes.dedup_covers"]
PAIR_THEOREM = "MultiShapes.foldl_prod"
# The same shapes when the accumulator already holds a value before the loop: each `_inv` lemma
# states the result for any starting value.
EXISTING_THEOREMS = {
    "map": "LoopShapes.mapLoop_inv", "filter": "LoopShapes.filterLoop_inv", "flat": "MultiShapes.flatLoop_inv",
    "fold": "LoopShapes.foldLoop_eq", "dict": "DictShapes.dictLoop_inv", "set": "DictShapes.setLoop_inv",
    "group": "DictShapes.groupLoop_inv",
}
EXISTING_MEANS = {
    "map": "acc equals its value before the loop followed by [f(x) for x in xs]",
    "filter": "acc equals its value before the loop followed by [f(x) for x in xs if p(x)]",
    "flat": "acc equals its value before the loop followed by the concatenation of g(x) over xs",
    "fold": "a equals functools.reduce(g, xs, a as it was before the loop)",
    "dict": "d[key] is v(x) for the last x with k(x) == key, else what d held before; d's keys are the old ones and the k(x)",
    "set": "s holds its old members and the values f(x)",
    "group": "d[key] is what d held before, extended by v(x) for every x with k(x) == key, in order",
}
WHILE_THEOREMS = {"range": "WhileShapes.whileCount_eq_range", "items": "WhileShapes.range_foldl_getD"}
THEOREMS = {
    "map": "mapLoop_eq", "filter": "filterLoop_eq", "count": "countLoop_eq", "sum": "sumLoop_eq",
    "fold": "foldLoop_eq", "search": "searchLoop_eq", "any": "anyLoop_eq", "all": "allLoop_eq",
}
DICT_THEOREMS = {"dict": "dictLoop_lookup", "set": "setLoop_mem", "group": "groupLoop_lookup"}
GUARD_THEOREM = "DictShapes.foldl_guard"


def theorem_name(shape):
    """The Lean theorem for a shape, relative to the namespace TruthQuotient."""
    if shape in MULTI_THEOREMS:
        return MULTI_THEOREMS[shape]
    return ("DictShapes." + DICT_THEOREMS[shape]) if shape in DICT_THEOREMS else ("LoopShapes." + THEOREMS[shape])
MEANS = {
    "map": "acc equals [f(x) for x in xs]", "filter": "acc equals [f(x) for x in xs if p(x)]",
    "count": "n equals the number of x in xs with p(x)", "sum": "t equals 0 + f(x1) + f(x2) + ..., which is sum(f(x) for x in xs) for integers",
    "fold": "a equals functools.reduce(g, xs, init)", "search": "returns f(x) for the first x with p(x), else d",
    "any": "returns any(p(x) for x in xs)", "all": "returns all(p(x) for x in xs)",
    "dict": "d[key] is v(x) for the last x with k(x) == key, and d has exactly the keys k(x)",
    "set": "s holds exactly the values f(x), each once",
    "group": "d[key] lists v(x) for every x with k(x) == key, in order, and d has exactly the keys k(x)",
    "flat": "acc equals the concatenation of g(x) over xs (g(x) lists what one item appends)",
    "dedup": "out keeps the first x of each key k(x), in order, no key twice, every key of xs present; "
             "seen holds exactly their keys",
}
PURE_CALLS = {"len", "range", "abs", "min", "max", "int", "str", "float", "bool", "tuple", "isinstance", "ord", "chr",
              "repr", "round", "divmod", "sorted", "sum", "any", "all", "list", "set", "frozenset", "dict"}
PURE_METHODS = {"startswith", "endswith", "strip", "lstrip", "rstrip", "lower", "upper", "split", "join",
                "replace", "find", "rfind", "get", "keys", "values", "items", "count", "index", "format",
                "partition", "rpartition", "casefold", "isdigit", "isalpha", "isspace", "isalnum", "isupper",
                "islower", "title", "capitalize", "zfill", "ljust", "rjust", "center", "removeprefix",
                "removesuffix", "splitlines", "rsplit", "encode", "decode"}
# Value contracts: (module, function) -> what the contract says. Documented behaviour, assumed, not proved.
VALUE_CONTRACTS = {
    ("json", "loads"): "json.loads returns the value its JSON text denotes, or raises",
    ("json", "dumps"): "json.dumps returns the JSON text of a value built from dicts, lists, strings, numbers, booleans and None",
    ("re", "search"): "re.search returns the first match of a pattern in a string, or None",
    ("re", "match"): "re.match returns a match at the start of a string, or None",
    ("re", "fullmatch"): "re.fullmatch returns a match of the whole string, or None",
    ("re", "sub"): "re.sub returns the string with matches replaced",
    ("re", "findall"): "re.findall returns the list of all non-overlapping matches",
    ("re", "split"): "re.split returns the string split by the pattern",
    ("os.path", "join"): "os.path.join joins path strings",
    ("os.path", "basename"): "os.path.basename returns a path string's last part",
    ("os.path", "dirname"): "os.path.dirname returns a path string's directory part",
    ("os.path", "splitext"): "os.path.splitext splits a path string at its extension",
    ("os.path", "normpath"): "os.path.normpath normalizes a path string without touching the file system",
    ("fnmatch", "fnmatch"): "fnmatch.fnmatch tests a name against a shell pattern",
    ("math", "sqrt"): "math.sqrt", ("math", "floor"): "math.floor", ("math", "ceil"): "math.ceil",
    ("math", "isnan"): "math.isnan", ("math", "isinf"): "math.isinf", ("math", "log"): "math.log",
}
BUILTIN_CONTRACTS = {
    "getattr": "getattr reads an attribute (attribute reads run no code)",
    "hasattr": "hasattr tests for an attribute (attribute reads run no code)",
    "type": "type returns a value's class",
}
MUTATING_METHODS = {"append", "extend", "insert", "add", "update", "setdefault", "pop", "remove", "discard",
                    "clear", "sort", "reverse"}
MATCH_METHODS = {"group", "groups", "groupdict", "start", "end", "span"}
OUTPUT_FUNCTIONS = {"print"}
OUTPUT_METHODS = {"debug", "info", "warning", "warn", "error", "exception", "critical"}
OUTPUT_RECEIVERS = {"logger", "log", "logging", "_logger", "LOGGER", "LOG", "_log"}
ASSUMPTIONS = {
    "operators": "operators and comparisons in the body behave as on builtin values (no overloaded __eq__, __add__ ...)",
    "attributes": "attribute reads in the body run no code (no properties or __getattr__ with effects)",
    "methods": "the string and collection methods called in the body are the builtin ones",
    "iterable": "iterating xs yields a finite list of items and has no effects",
    "raises": "evaluating the body's expressions raises no exception",
    "match_methods": "group, start, end and span are called on re.Match objects",
    "output": "print and logging calls in the body write output and change nothing the loop reads",
    "keys": "keys are hashable and their __eq__ and __hash__ agree, as for builtin values",
    "existing": "the accumulator holds a builtin list, dict or set (or a number or string, for a fold) before the "
                "loop, and nothing else changes it during the loop (aliasing)",
    "while_bound": "nothing in the while loop's body changes its list or bound through another name (aliasing)",
    # sumLoop_eq is over Int. On floats the loop rounds after every addition, while sum() in Python 3.12+ adds
    # floats with compensated summation: for ten 0.1s the loop gives 0.9999999999999999 and sum() gives 1.0.
    "integers": "the values added are integers (the theorem is over Int; for floats, sum() in Python 3.12+ "
                "rounds differently from the loop, so the two can differ)",
}


def module_bindings(module):
    """Local names that a module's imports bind to standard-library modules: {"json": "json", "osp": "os.path"}."""
    bound = {}
    for node in module.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    bound[alias.asname] = alias.name
                else:
                    bound[alias.name.split(".")[0]] = alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for alias in node.names:
                bound[alias.asname or alias.name] = f"{node.module}.{alias.name}"
    return bound


def _module_of(node, bindings):
    """The dotted module a callee's receiver names, as bindings resolve it, and whether that was assumed."""
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if not isinstance(node, ast.Name):
        return None, False
    parts.append(node.id)
    head, rest = parts[-1], list(reversed(parts[:-1]))
    if bindings is None:
        return ".".join([head] + rest), True
    if head not in bindings:
        return None, False
    return ".".join([bindings[head]] + rest), False


def _uses(node, name):
    return any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def _pure(node, bound, bindings=None, contracts=None):
    """A body expression the theorems can treat as a function of the loop variables.

    Returns the set of assumption keys it needs, or None if it is not pure enough. Contracts
    used are added to `contracts` (a set of texts) when given.
    """
    needs = set()
    contracts = set() if contracts is None else contracts
    for n in ast.walk(node):
        if isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr, ast.Lambda, ast.ListComp,
                          ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Starred)):
            return None
        if isinstance(n, ast.Call):
            if any(isinstance(a, ast.Starred) for a in n.args) or any(k.arg is None for k in n.keywords):
                return None
            f = n.func
            if isinstance(f, ast.Name) and f.id not in bound and (f.id in PURE_CALLS or f.id in BUILTIN_CONTRACTS):
                if n.keywords and f.id not in {"sorted", "min", "max", "round", "int", "str"}:
                    return None
                if f.id in BUILTIN_CONTRACTS:
                    contracts.add(BUILTIN_CONTRACTS[f.id])
                    needs.add("attributes")
                continue
            if isinstance(f, ast.Attribute):
                module, assumed = _module_of(f.value, bindings)
                if module and (module, f.attr) in VALUE_CONTRACTS:
                    contracts.add(VALUE_CONTRACTS[(module, f.attr)] + (
                        f" (assuming `{module}` is the standard-library module)" if assumed else ""))
                    continue
                if n.keywords:
                    return None
                if f.attr in PURE_METHODS:
                    needs.add("methods")
                    continue
                if f.attr in MATCH_METHODS:
                    needs.add("match_methods")
                    continue
            return None
        if isinstance(n, ast.Attribute):
            needs.add("attributes")
        if isinstance(n, (ast.BinOp, ast.Compare, ast.UnaryOp, ast.BoolOp, ast.Subscript, ast.JoinedStr)):
            needs.add("operators")
    return needs


def _output_call(statement):
    """`print(...)` or `logger.info(...)` as a statement: the call, else None."""
    if not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)):
        return None
    f = statement.value.func
    if isinstance(f, ast.Name) and f.id in OUTPUT_FUNCTIONS:
        return statement.value
    if isinstance(f, ast.Attribute) and f.attr in OUTPUT_METHODS and isinstance(f.value, ast.Name) \
            and f.value.id in OUTPUT_RECEIVERS:
        return statement.value
    return None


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
        and isinstance(n.func.value, ast.Name) and n.func.attr in MUTATING_METHODS}


def _normalize(loop):
    """The loop with its body reduced to one statement, or None.

    Allowed before the last statement: `y = e` (inlined below it) and `if c: continue`
    (joined to the last statement's guard as `not c`). Returns (loop, let values, guards).
    """
    variables = set(_target_names(loop.target))
    lets, guards, values, outputs = {}, [], [], []
    body = []
    for statement in loop.body:
        call = _output_call(statement)
        if call is not None:
            outputs.append(_Inline(lets).visit(copy.deepcopy(call)))
        else:
            body.append(statement)
    if not body:
        return None
    body = [_fold_branches(st) for st in body]
    body = _fold_group_guard(body)
    body = _merge_appends(body)
    body = _merge_updates(body)
    *prefix, last = body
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
    if isinstance(last, ast.If) and not last.orelse:
        kept = []
        for statement in last.body:
            call = _output_call(statement)
            if call is not None:
                outputs.append(call)
            else:
                kept.append(statement)
        if not kept:
            return None
        last.body = kept
    if guards:
        if isinstance(last, ast.If) and not last.orelse:
            last = ast.If(test=ast.BoolOp(op=ast.And(), values=guards + [last.test]), body=last.body, orelse=[])
        else:
            last = ast.If(test=guards[0] if len(guards) == 1 else ast.BoolOp(op=ast.And(), values=guards),
                          body=[last], orelse=[])
    reduced = ast.For(target=loop.target, iter=loop.iter, body=[last], orelse=loop.orelse, lineno=loop.lineno)
    return reduced, values, outputs


def _write_kind(statement):
    """(kind, target, value) for one write: `acc.append(e)`, `acc += e`, `acc = g` reading acc, `d[k] = v`."""
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) \
            and isinstance(statement.value.func, ast.Attribute) and statement.value.func.attr == "append" \
            and isinstance(statement.value.func.value, ast.Name) and len(statement.value.args) == 1 \
            and not statement.value.keywords:
        return "append", statement.value.func.value.id, statement.value.args[0]
    if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
        return "update", statement.target.id, ast.BinOp(left=ast.Name(id=statement.target.id, ctx=ast.Load()),
                                                        op=statement.op, right=statement.value)
    assigned = _name_assign(statement)
    if assigned and _uses(assigned[1], assigned[0]):
        return "update", assigned[0], assigned[1]
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0], ast.Subscript) \
            and isinstance(statement.targets[0].value, ast.Name):
        target = statement.targets[0]
        return "store", (target.value.id, ast.dump(target.slice)), statement.value
    return None


def _fold_branches(statement):
    """An if/elif/else whose branches each write the same accumulator once becomes one write.

    Appends become `acc.append(a if p else b)`, or a flat `acc.extend([a] if p else [])` when some
    branch writes nothing; updates become `acc = (g1 if p else g2)` with `acc` for a silent branch;
    stores to the same `d[k]` become `d[k] = (v1 if p else v2)`. A branch of only `pass` or
    `continue` writes nothing. Anything else is returned unchanged.
    """
    if not (isinstance(statement, ast.If) and statement.orelse):
        return statement
    arms, node = [], statement
    while True:
        arms.append((node.test, node.body))
        if len(node.orelse) == 1 and isinstance(node.orelse[0], ast.If):
            node = node.orelse[0]
            continue
        arms.append((None, node.orelse))
        break
    writes = []
    for test, body in arms:
        if not body or all(isinstance(b, (ast.Pass, ast.Continue)) for b in body):
            writes.append((test, None))
        elif len(body) == 1 and _write_kind(body[0]) is not None:
            writes.append((test, _write_kind(body[0])))
        else:
            return statement
    kinds = {(w[0], w[1] if w[0] != "store" else w[1]) for _, w in writes if w is not None}
    if len(kinds) != 1:
        return statement
    kind, target = next(iter(kinds))
    silent = any(w is None for _, w in writes)
    if kind == "store" and silent:
        return statement
    def chain(leaf, empty):
        expression = None
        for test, w in reversed(writes):
            value = leaf(w[2]) if w is not None else empty
            expression = value if expression is None else ast.IfExp(test=test, body=value, orelse=expression)
        return expression
    if kind == "append":
        if silent:
            value = chain(lambda e: ast.List(elts=[e], ctx=ast.Load()), ast.List(elts=[], ctx=ast.Load()))
            attr = "extend"
        else:
            value, attr = chain(lambda e: e, None), "append"
        return ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=target, ctx=ast.Load()), attr=attr,
                                                          ctx=ast.Load()), args=[value], keywords=[]))
    if kind == "update":
        value = chain(lambda e: e, ast.Name(id=target, ctx=ast.Load()))
        return ast.Assign(targets=[ast.Name(id=target, ctx=ast.Store())], value=value, lineno=statement.lineno)
    store_target = next(body[0].targets[0] for _, body in arms if body and isinstance(body[0], ast.Assign))
    return ast.Assign(targets=[copy.deepcopy(store_target)], value=chain(lambda e: e, None), lineno=statement.lineno)


def _merge_updates(body):
    """Two or more updates of one name ending the body (`s += a; s += b`) become one `s = (s + a) + b`.

    The order of Python's operations is kept; local assignments between them are inlined.
    """
    lets, acc, start, expression = {}, None, None, None
    for index, statement in enumerate(body):
        kind = _write_kind(statement)
        assigned = _name_assign(statement)
        if kind is not None and kind[0] == "update" and (acc is None or kind[1] == acc) and kind[1] not in lets:
            acc = kind[1]
            start = index if start is None else start
            step = _Inline(lets).visit(copy.deepcopy(kind[2]))
            expression = step if expression is None else _Inline({acc: expression}).visit(step)
            count = (count + 1) if start != index else 1
        elif assigned is not None and start is not None and assigned[0] != acc and not _uses(assigned[1], acc):
            lets[assigned[0]] = _Inline(lets).visit(copy.deepcopy(assigned[1]))
        elif start is not None:
            return body
    if start is None or count < 2:
        return body
    return body[:start] + [ast.Assign(targets=[ast.Name(id=acc, ctx=ast.Store())], value=expression,
                                      lineno=body[start].lineno)]


def _append_piece(statement):
    """(accumulator, list expression) for `acc.append(e)`, `acc.extend(e)` or one of them under an `if`."""
    guard = None
    if isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1:
        guard, statement = statement.test, statement.body[0]
    call = statement.value if isinstance(statement, ast.Expr) else None
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name)
            and call.func.attr in {"append", "extend"} and len(call.args) == 1 and not call.keywords):
        return None
    arg = call.args[0]
    piece = ast.List(elts=[arg], ctx=ast.Load()) if call.func.attr == "append" else ast.Call(
        func=ast.Name(id="list", ctx=ast.Load()), args=[arg], keywords=[])
    if guard is not None:
        piece = ast.IfExp(test=guard, body=piece, orelse=ast.List(elts=[], ctx=ast.Load()))
    return call.func.value.id, piece


def _merge_appends(body):
    """Two or more appends or extends to one list, ending the body, become one `acc.extend(...)`.

    Local assignments between them are inlined into the pieces that follow, in order.
    """
    lets, pieces, acc, start = {}, [], None, None
    for index, statement in enumerate(body):
        found = _append_piece(statement)
        assigned = _name_assign(statement)
        if found is not None and (acc is None or found[0] == acc) and found[0] not in lets:
            acc = found[0]
            start = index if start is None else start
            pieces.append(_Inline(lets).visit(copy.deepcopy(found[1])))
        elif assigned is not None and start is not None and assigned[0] != acc:
            lets[assigned[0]] = _Inline(lets).visit(copy.deepcopy(assigned[1]))
        elif start is not None:
            return body
    if len(pieces) < 2:
        return body
    expression = pieces[0]
    for piece in pieces[1:]:
        expression = ast.BinOp(left=expression, op=ast.Add(), right=piece)
    merged = ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=acc, ctx=ast.Load()), attr="extend",
                                                         ctx=ast.Load()), args=[expression], keywords=[]))
    return body[:start] + [merged]


def _dedup(block, index, loop):
    """`seen = set(); out = []` before the loop; `if k(x) not in seen: seen.add(k(x)); out.append(x)`.

    Also with `if k(x) in seen: continue` followed by the two statements. Returns (parts, out, seen) or None.
    """
    names = _target_names(loop.target)
    if len(names) != 1 or loop.orelse:
        return None
    x = names[0]
    body = [st for st in loop.body if _output_call(st) is None]
    if len(body) == 1 and isinstance(body[0], ast.If) and not body[0].orelse and len(body[0].body) == 2:
        test, pair = body[0].test, body[0].body
        op = ast.NotIn
    elif (len(body) == 3 and isinstance(body[0], ast.If) and not body[0].orelse and len(body[0].body) == 1
          and isinstance(body[0].body[0], ast.Continue)):
        test, pair = body[0].test, body[1:]
        op = ast.In
    else:
        return None
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], op)
            and isinstance(test.comparators[0], ast.Name)):
        return None
    seen_name, key = test.comparators[0].id, test.left
    add = append = None
    for st in pair:
        call = st.value if isinstance(st, ast.Expr) else None
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and isinstance(call.func.value, ast.Name) and len(call.args) == 1 and not call.keywords):
            return None
        if call.func.attr == "add" and call.func.value.id == seen_name and ast.dump(call.args[0]) == ast.dump(key):
            add = call
        elif call.func.attr == "append" and isinstance(call.args[0], ast.Name) and call.args[0].id == x:
            append = call
    if add is None or append is None:
        return None
    out_name = append.func.value.id
    if out_name == seen_name or _uses(key, out_name) or _uses(key, seen_name) or _uses(loop.iter, out_name) \
            or _uses(loop.iter, seen_name):
        return None
    seen_init, out_init = _earlier(block, index, seen_name), _earlier(block, index, out_name)
    if seen_init is None or out_init is None or _empty_mapping(seen_init[1]) != "set" \
            or not (isinstance(out_init[1], ast.List) and not out_init[1].elts):
        return None
    return {"k": key}, out_name, seen_name


def _split_pair(loop):
    """A body ending in two writes to different accumulators, neither reading the other: two loops, or None."""
    body = [st for st in loop.body]
    if len(body) < 2:
        return None
    first, second = body[-2], body[-1]
    probe = lambda st: _accumulator_name(ast.For(target=loop.target, iter=loop.iter, body=[st], orelse=[]))
    a, b = probe(first), probe(second)
    if not a or not b or a == b or _uses(first, b) or _uses(second, a) \
            or any(_uses(st, a) or _uses(st, b) for st in body[:-2]):
        return None
    make = lambda st: ast.For(target=loop.target, iter=loop.iter, body=body[:-2] + [st], orelse=[],
                              lineno=loop.lineno, type_comment=None)
    return make(first), make(second)


def _fold_group_guard(body):
    """`if k not in d: d[k] = []` then `d[k].append(v)` becomes `d.setdefault(k, []).append(v)`."""
    if len(body) < 2:
        return body
    guard, last = body[-2], body[-1]
    if not (isinstance(guard, ast.If) and not guard.orelse and len(guard.body) == 1
            and isinstance(guard.test, ast.Compare) and len(guard.test.ops) == 1
            and isinstance(guard.test.ops[0], ast.NotIn) and isinstance(guard.test.comparators[0], ast.Name)):
        return body
    d, key = guard.test.comparators[0].id, guard.test.left
    init = guard.body[0]
    if not (isinstance(init, ast.Assign) and len(init.targets) == 1 and isinstance(init.targets[0], ast.Subscript)
            and isinstance(init.targets[0].value, ast.Name) and init.targets[0].value.id == d
            and ast.dump(init.targets[0].slice) == ast.dump(key) and isinstance(init.value, ast.List)
            and not init.value.elts):
        return body
    call = last.value if isinstance(last, ast.Expr) else None
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "append"
            and isinstance(call.func.value, ast.Subscript) and isinstance(call.func.value.value, ast.Name)
            and call.func.value.value.id == d and ast.dump(call.func.value.slice) == ast.dump(key)
            and len(call.args) == 1 and not call.keywords):
        return body
    setdefault = ast.Call(func=ast.Attribute(value=ast.Name(id=d, ctx=ast.Load()), attr="setdefault", ctx=ast.Load()),
                          args=[key, ast.List(elts=[], ctx=ast.Load())], keywords=[])
    folded = ast.Expr(value=ast.Call(func=ast.Attribute(value=setdefault, attr="append", ctx=ast.Load()),
                                     args=call.args, keywords=[]))
    return body[:-2] + [folded]


def _own(statements):
    """Nodes of these statements, not inside nested loops, functions or classes."""
    stack = list(statements)
    while stack:
        node = stack.pop()
        yield node
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, (ast.For, ast.AsyncFor, ast.While, ast.FunctionDef, ast.AsyncFunctionDef,
                                      ast.ClassDef, ast.Lambda)):
                stack.append(child)


class _ItemOf(ast.NodeTransformer):
    """Replace `xs[i]` with a fresh name."""
    def __init__(self, xs, i, fresh):
        self.xs, self.i, self.fresh = xs, i, fresh

    def visit_Subscript(self, node):
        if isinstance(node.value, ast.Name) and node.value.id == self.xs and isinstance(node.slice, ast.Name) \
                and node.slice.id == self.i and isinstance(node.ctx, ast.Load):
            return ast.Name(id=self.fresh, ctx=ast.Load())
        return self.generic_visit(node)


def _lower_while(block, index):
    """`i = 0; while i < len(xs): ...; i += 1` as an equivalent `for` loop, or None.

    Returns (for loop, which WhileShapes theorems the rewrite rests on). The body must end with
    `i += 1`, write neither `i` nor the bound elsewhere, have no `continue`, and `i` must not be
    read after the loop. If the body reads `i` only as `xs[i]`, the loop becomes `for item in xs`.
    """
    loop = block[index]
    if not isinstance(loop, ast.While) or loop.orelse or len(loop.body) < 2:
        return None
    test = loop.test
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], ast.Lt)
            and isinstance(test.left, ast.Name)):
        return None
    i, bound = test.left.id, test.comparators[0]
    xs = None
    if isinstance(bound, ast.Call) and isinstance(bound.func, ast.Name) and bound.func.id == "len" \
            and len(bound.args) == 1 and isinstance(bound.args[0], ast.Name) and not bound.keywords:
        xs = bound.args[0].id
    elif not isinstance(bound, (ast.Name, ast.Constant)):
        return None
    *body, step = loop.body
    if not (isinstance(step, ast.AugAssign) and isinstance(step.target, ast.Name) and step.target.id == i
            and isinstance(step.op, ast.Add) and isinstance(step.value, ast.Constant) and step.value.value == 1):
        return None
    init = _earlier(block, index, i)
    if init is None or not (isinstance(init[1], ast.Constant) and init[1].value == 0 and type(init[1].value) is int):
        return None
    if any(_uses(later, i) for later in block[index + 1:]):
        return None
    protected = {i} | ({xs} if xs else set()) | ({bound.id} if isinstance(bound, ast.Name) else set())
    for node in _own(body):
        if isinstance(node, ast.Continue):
            return None
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)) and node.id in protected:
            return None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) \
                and node.func.value.id in protected and node.func.attr in MUTATING_METHODS:
            return None
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.Delete)):
            targets = node.targets if isinstance(node, (ast.Assign, ast.Delete)) else [node.target]
            if any(isinstance(t, ast.Subscript) and isinstance(t.value, ast.Name) and t.value.id in protected
                   for t in targets):
                return None
    for node in ast.walk(ast.Module(body=body, type_ignores=[])):
        if isinstance(node, (ast.For, ast.While, ast.FunctionDef, ast.Lambda)) and any(
                isinstance(n, ast.Name) and n.id == i and isinstance(n.ctx, ast.Store) for n in ast.walk(node)):
            return None
    if xs:
        fresh = f"{xs}_item"
        rewritten = [_ItemOf(xs, i, fresh).visit(copy.deepcopy(s)) for s in body]
        if not any(_uses(s, i) for s in rewritten) and not any(_uses(s, fresh) for s in body):
            lowered = ast.For(target=ast.Name(id=fresh, ctx=ast.Store()), iter=ast.Name(id=xs, ctx=ast.Load()),
                              body=rewritten, orelse=[], lineno=loop.lineno, type_comment=None)
            return lowered, ["range", "items"]
    lowered = ast.For(target=ast.Name(id=i, ctx=ast.Store()),
                      iter=ast.Call(func=ast.Name(id="range", ctx=ast.Load()), args=[copy.deepcopy(bound)], keywords=[]),
                      body=[copy.deepcopy(s) for s in body], orelse=[], lineno=loop.lineno, type_comment=None)
    return lowered, ["range"]


def _empty_mapping(value):
    """`{}`, `dict()`, `set()`, `defaultdict(list)`: which kind, else None."""
    if isinstance(value, ast.Dict) and not value.keys:
        return "dict"
    if isinstance(value, ast.Call) and not value.keywords:
        f = value.func
        name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
        if name == "dict" and not value.args:
            return "dict"
        if name == "set" and not value.args:
            return "set"
        if name == "defaultdict" and len(value.args) == 1 and isinstance(value.args[0], ast.Name) \
                and value.args[0].id == "list":
            return "defaultdict_list"
    return None


def _mapping(init, loop):
    """Dict, set and group-by builds: `d = {}` before the loop and one write in it."""
    name, value = init
    kind = _empty_mapping(value)
    if kind is None or name in _target_names(loop.target) or _uses(loop.iter, name):
        return None
    body = loop.body[0]
    guard, statement = None, body
    if isinstance(body, ast.If) and not body.orelse and len(body.body) == 1:
        guard, statement = body.test, body.body[0]
        if _uses(guard, name):
            return None
    # d[k] = v
    if kind == "dict" and isinstance(statement, ast.Assign) and len(statement.targets) == 1:
        target = statement.targets[0]
        if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and target.value.id == name \
                and not _uses(target.slice, name) and not _uses(statement.value, name):
            return "dict", {"k": target.slice, "v": statement.value, "p": guard}
    call = statement.value if isinstance(statement, ast.Expr) else None
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and len(call.args) == 1
            and not call.keywords and not _uses(call.args[0], name)):
        return None
    receiver = call.func.value
    # s.add(f)
    if kind == "set" and call.func.attr == "add" and isinstance(receiver, ast.Name) and receiver.id == name:
        return "set", {"f": call.args[0], "p": guard}
    if call.func.attr != "append":
        return None
    # d.setdefault(k, []).append(v)
    if kind in {"dict", "defaultdict_list"} and isinstance(receiver, ast.Call) \
            and isinstance(receiver.func, ast.Attribute) and receiver.func.attr == "setdefault" \
            and isinstance(receiver.func.value, ast.Name) and receiver.func.value.id == name \
            and len(receiver.args) == 2 and not receiver.keywords and isinstance(receiver.args[1], ast.List) \
            and not receiver.args[1].elts and not _uses(receiver.args[0], name):
        return "group", {"k": receiver.args[0], "v": call.args[0], "p": guard}
    # defaultdict(list): d[k].append(v)
    if kind == "defaultdict_list" and isinstance(receiver, ast.Subscript) and isinstance(receiver.value, ast.Name) \
            and receiver.value.id == name and not _uses(receiver.slice, name):
        return "group", {"k": receiver.slice, "v": call.args[0], "p": guard}
    return None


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
            and isinstance(statement.value.func, ast.Attribute):
        receiver = statement.value.func.value
        while isinstance(receiver, (ast.Call, ast.Subscript, ast.Attribute)):
            receiver = receiver.func if isinstance(receiver, ast.Call) else receiver.value
        if isinstance(receiver, ast.Name):
            return receiver.id
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1 \
            and isinstance(statement.targets[0], ast.Subscript) and isinstance(statement.targets[0].value, ast.Name):
        return statement.targets[0].value.id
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
    # acc = [] ; acc.extend(g(x))   (several appends per item are merged into one extend first)
    if isinstance(value, ast.List) and not value.elts and isinstance(statement, ast.Expr):
        call = statement.value
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "extend"
                and isinstance(call.func.value, ast.Name) and call.func.value.id == name and len(call.args) == 1
                and not call.keywords and not _uses(call.args[0], name)):
            return "flat", {"g": call.args[0], "p": guard}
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


def _kind_of(value):
    """What an initializer evidently builds: list, set, dict, defaultdict_list, defaultdict_other, scalar, or None."""
    if value is None:
        return None
    if isinstance(value, (ast.List, ast.ListComp)):
        return "list"
    if isinstance(value, (ast.Set, ast.SetComp)):
        return "set"
    if isinstance(value, (ast.Dict, ast.DictComp)):
        return "dict"
    if isinstance(value, (ast.Constant, ast.JoinedStr)):
        return "scalar"
    if isinstance(value, ast.Call):
        f = value.func
        name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
        if name in {"list", "set", "dict"}:
            return name
        if name == "defaultdict":
            return "defaultdict_list" if (len(value.args) == 1 and isinstance(value.args[0], ast.Name)
                                          and value.args[0].id == "list") else "defaultdict_other"
    return None


EXISTING_KINDS = {"map": {"list"}, "filter": {"list"}, "flat": {"list"}, "set": {"set"},
                  "dict": {"dict", "defaultdict_list", "defaultdict_other"}, "group_setdefault": {"dict"},
                  "group_subscript": {"defaultdict_list"}}


def _existing(name, loop, init=None):
    """The accumulator shapes when `name` already holds a value before the loop.

    When the initializer is visible, its kind must fit the write (a list for appends, a set for
    `add`, a dict for `d[k] = v`, a `defaultdict(list)` for `d[k].append(v)`); when it is not, the
    kind is an assumption the match lists.
    """
    # `self` and `cls` are objects with their own methods, never a builtin container.
    if name in {"self", "cls"} or name in _target_names(loop.target) or _uses(loop.iter, name):
        return None
    kind = _kind_of(init[1]) if init else None
    fits = lambda shape: kind is None or shape == "fold" or kind in EXISTING_KINDS[shape]
    body = loop.body[0]
    guard, statement = None, body
    if isinstance(body, ast.If) and not body.orelse and len(body.body) == 1:
        guard, statement = body.test, body.body[0]
        if _uses(guard, name):
            return None
    if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) \
            and isinstance(statement.value.func, ast.Attribute) and len(statement.value.args) == 1 \
            and not statement.value.keywords and not _uses(statement.value.args[0], name):
        call, receiver = statement.value, statement.value.func.value
        if isinstance(receiver, ast.Name) and receiver.id == name:
            if call.func.attr == "append" and fits("map"):
                return ("filter" if guard is not None else "map"), {"f": call.args[0], "p": guard}
            if call.func.attr == "extend" and fits("flat"):
                return "flat", {"g": call.args[0], "p": guard}
            if call.func.attr == "add" and fits("set"):
                return "set", {"f": call.args[0], "p": guard}
        if call.func.attr == "append" and isinstance(receiver, ast.Call) and isinstance(receiver.func, ast.Attribute) \
                and receiver.func.attr == "setdefault" and isinstance(receiver.func.value, ast.Name) \
                and receiver.func.value.id == name and len(receiver.args) == 2 and isinstance(receiver.args[1], ast.List) \
                and not receiver.args[1].elts and not _uses(receiver.args[0], name) and fits("group_setdefault"):
            return "group", {"k": receiver.args[0], "v": call.args[0], "p": guard}
        if call.func.attr == "append" and isinstance(receiver, ast.Subscript) and isinstance(receiver.value, ast.Name) \
                and receiver.value.id == name and not _uses(receiver.slice, name) and not _has_slice(receiver.slice) \
                and fits("group_subscript"):
            return "group", {"k": receiver.slice, "v": call.args[0], "p": guard}
    if isinstance(statement, ast.Assign) and len(statement.targets) == 1:
        target = statement.targets[0]
        if isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and target.value.id == name \
                and not _uses(target.slice, name) and not _uses(statement.value, name) and not _has_slice(target.slice) \
                and fits("dict"):
            return "dict", {"k": target.slice, "v": statement.value, "p": guard}
        if isinstance(target, ast.Name) and target.id == name and _uses(statement.value, name):
            return "fold", {"g": statement.value, "p": guard}
    if isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name) and statement.target.id == name \
            and not _uses(statement.value, name):
        step = ast.BinOp(left=ast.Name(id=name, ctx=ast.Load()), op=statement.op, right=statement.value)
        return "fold", {"g": step, "p": guard}
    return None


def _has_slice(node):
    return any(isinstance(n, ast.Slice) for n in ast.walk(node))


# ---- Where an existing accumulator gets its value (static evidence for the "builtin" assumption) ----

NEEDS = {"map": {"list"}, "filter": {"list"}, "flat": {"list"}, "set": {"set"}, "dict": {"dict"}, "group": {"dict"},
         "fold": {"list", "dict", "set", "scalar"}}
BUILTIN_TYPES = {
    "list": "list", "List": "list", "deque": "list", "Deque": "list", "MutableSequence": None,
    "dict": "dict", "Dict": "dict", "defaultdict": "dict", "DefaultDict": "dict", "OrderedDict": "dict",
    "Counter": "dict", "set": "set", "Set": "set", "frozenset": None,
    "int": "scalar", "float": "scalar", "str": "scalar", "bytes": "scalar", "bool": "scalar", "complex": "scalar",
}
ABSTRACT = {"Mapping", "MutableMapping", "Sequence", "MutableSequence", "Iterable", "Collection", "MutableSet",
            "AbstractSet", "Any", "object", "Iterator", "Container", "Sized", "TypedDict", "Optional", "Union"}
LIST_RETURNING = {"sorted", "split", "rsplit", "splitlines", "findall", "readlines", "listdir", "glob", "keys_list"}


def annotation_kind(node):
    """'list', 'dict', 'set', 'scalar', 'abstract', ('class', name) or None for an annotation."""
    if node is None:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        try:
            node = ast.parse(node.value, mode="eval").body
        except SyntaxError:
            return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        kinds = {annotation_kind(side) for side in (node.left, node.right)} - {"none"}
        return kinds.pop() if len(kinds) == 1 else "abstract"
    if isinstance(node, ast.Constant) and node.value is None:
        return "none"
    base = node.value if isinstance(node, ast.Subscript) else node
    name = base.id if isinstance(base, ast.Name) else (base.attr if isinstance(base, ast.Attribute) else None)
    if name == "Optional" and isinstance(node, ast.Subscript):
        return annotation_kind(node.slice)
    if name is None:
        return None
    if name in BUILTIN_TYPES and BUILTIN_TYPES[name]:
        return BUILTIN_TYPES[name]
    if name in ABSTRACT or name in BUILTIN_TYPES:
        return "abstract"
    return ("class", name)


def value_kind(node):
    """The same classification for an assigned value."""
    kind = _kind_of(node)
    if kind in {"list", "set", "dict", "scalar"}:
        return kind
    if kind in {"defaultdict_list", "defaultdict_other"}:
        return "dict"
    if isinstance(node, ast.Call):
        f = node.func
        name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else None)
        if name in {"OrderedDict", "Counter"}:
            return "dict"
        if name in {"deque"}:
            return "list"
        if name in LIST_RETURNING:
            return "list"
        if isinstance(f, ast.Name) and name and name[:1].isupper():
            return ("class", name)
    if isinstance(node, (ast.BinOp,)) and isinstance(node.op, ast.Add):
        sides = {value_kind(node.left), value_kind(node.right)}
        if len(sides) == 1:
            return sides.pop()
    return None


def binding(function, module, name, line):
    """(how, evidence) for the last binding of `name` before `line`."""
    best = None
    for node in ast.walk(function):
        if getattr(node, "lineno", line) >= line:
            continue
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            best = max(best or (0,), (node.lineno, "assign", node.value))
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            best = max(best or (0,), (node.lineno, "annotated", node))
        elif isinstance(node, (ast.For, ast.AsyncFor, ast.With, ast.comprehension)) and any(
                isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store)
                for n in ast.walk(getattr(node, "target", node))):
            best = max(best or (0,), (getattr(node, "lineno", 0), "loop or with variable", None))
    if best:
        return best[1], best[2]
    args = function.args
    params = args.posonlyargs + args.args + args.kwonlyargs + ([args.vararg] if args.vararg else []) + (
        [args.kwarg] if args.kwarg else [])
    for p in params:
        if p.arg == name:
            defaults = dict(zip([a.arg for a in (args.posonlyargs + args.args)][::-1], args.defaults[::-1]))
            defaults.update({a.arg: d for a, d in zip(args.kwonlyargs, args.kw_defaults) if d is not None})
            return "parameter", (p.annotation, defaults.get(name))
    for node in module.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return "module assign", node.value
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id == name:
            return "module annotated", node
    return "no visible binding", None


def classify(how, evidence, shape):
    if how in {"assign", "module assign"}:
        kind = value_kind(evidence)
    elif how in {"annotated", "module annotated"}:
        kind = annotation_kind(evidence.annotation)
        if kind in {None, "abstract"} and evidence.value is not None:
            kind = value_kind(evidence.value) or kind
    elif how == "parameter":
        annotation, default = evidence
        kind = annotation_kind(annotation)
        if kind in {None, "abstract", "none"} and default is not None:
            kind = value_kind(default) or kind
    else:
        kind = None
    if kind in {"list", "dict", "set", "scalar"}:
        return ("confirmed" if kind in NEEDS[shape] else "contradicted"), kind
    if isinstance(kind, tuple):
        return "contradicted", f"class {kind[1]}"
    return "unknown", kind or "no evidence"



def accumulator_evidence(function, module, name, line, shape):
    """("confirmed" | "contradicted" | "unknown", evidence) for an existing accumulator."""
    how, evidence = binding(function, module, name, line)
    return classify(how, evidence, shape)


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


def _match(block, i, candidate, lowered_by, bindings, single_only=False):
    """Match one `for` loop (already lowered from `while` if needed) to a shape, or None."""
    if not _simple_for(candidate):
        return None
    normalized = _normalize(candidate)
    if normalized is None:
        return None
    statement, let_values, outputs = normalized
    found = None
    if not statement.orelse:
        name = _accumulator_name(statement)
        init = _earlier(block, i, name) if name else None
        if init is not None:
            found = _accumulator(init, statement) or _mapping(init, statement)
        if found is None and name:
            found = _existing(name, statement, _earlier(block, i, name))
            if found is not None:
                found = (found[0], found[1], "existing")
        if found is None and not single_only:
            found = _break_search(statement, block, i)
    if found is None and not single_only and (statement.orelse or i + 1 < len(block)):
        found = _search(statement, block[i + 1] if i + 1 < len(block) else None)
    if found is None:
        return None
    shape, parts = found[0], found[1]
    return _finish(statement, shape, parts, let_values, outputs, lowered_by, bindings, existing=len(found) > 2)


def _finish(statement, shape, parts, let_values, outputs, lowered_by, bindings, existing=False):
    variables = set(_target_names(statement.target))
    needs = {"iterable", "raises"} | ({"integers"} if shape == "sum" else set()) | (
        {"keys"} if shape in DICT_THEOREMS or shape == "dedup" else set()) | ({"while_bound"} if lowered_by else set()) | (
        {"existing"} if existing else set())
    used = set()
    for value in let_values:
        if _pure(value, variables, bindings, used) is None:
            return None
    effects = []
    for call in outputs:
        if any(_pure(a, variables, bindings, used) is None for a in call.args + [k.value for k in call.keywords]):
            return None
        effects.append(ast.unparse(call))
    if effects:
        needs.add("output")
    for key, expr in parts.items():
        # `init` is evaluated once, before the loop, so the theorem takes its value as given.
        if expr is None or key == "init":
            continue
        pure = _pure(expr, variables, bindings, used)
        if pure is None:
            return None
        needs |= pure
    guarded = parts.get("p") is not None and (shape in DICT_THEOREMS or shape == "flat" or (existing and shape == "fold"))
    return {
        "line": statement.lineno, "shape": shape,
        "theorem": "TruthQuotient." + (EXISTING_THEOREMS[shape] if existing else theorem_name(shape)),
        "guard_theorem": ("TruthQuotient." + GUARD_THEOREM) if guarded else None,
        "existing_accumulator": existing,
        "accumulator": _accumulator_name(statement) if shape not in {"search", "any", "all"} else None,
        "means": EXISTING_MEANS[shape] if existing else MEANS[shape], "iterates": ast.unparse(statement.iter),
        "parts": {k: ast.unparse(v) for k, v in parts.items() if v is not None},
        "assumptions": [ASSUMPTIONS[k] for k in sorted(needs)],
        "contracts": sorted(used), "effects": effects,
        "lowered_from_while": ["TruthQuotient." + WHILE_THEOREMS[k] for k in lowered_by],
    }


def _evidence(match, function, module, loop):
    """Check an existing accumulator's binding; False drops the match."""
    if not match.get("existing_accumulator") or not match.get("accumulator"):
        return True
    verdict, evidence = accumulator_evidence(function, module or ast.Module(body=[], type_ignores=[]),
                                             match["accumulator"], loop.lineno, match["shape"])
    if verdict == "contradicted":
        return False
    match["accumulator_evidence"] = "confirmed" if verdict == "confirmed" else "assumed"
    match["accumulator_evidence_detail"] = str(evidence)
    return True


def find(function, bindings=None, module=None, check_evidence=True):
    """All recognized loops in one function, outermost statement lists first.

    `bindings` maps local names to the standard-library modules they import (module_bindings);
    None means the imports are unknown, and module names are then assumed to mean those modules.
    A loop that updates two independent accumulators gives two matches on the same line, each
    with `pair_theorem` set. For an accumulator that already holds a value, the binding before the
    loop (in `function`, else at module level in `module`) is checked: a match whose binding names
    another class or a builtin of the wrong kind is dropped, and the others carry
    `accumulator_evidence`, "confirmed" or "assumed". `check_evidence=False` skips this (for studies
    that want to count the contradicted matches too).
    """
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
            if id(original) in seen:
                continue
            lowered_by = []
            candidate = original
            if isinstance(original, ast.While):
                lowered = _lower_while(block, i)
                if lowered is None:
                    continue
                candidate, lowered_by = lowered
            if not _simple_for(candidate):
                continue
            match = _match(block, i, candidate, lowered_by, bindings)
            if match is None:
                dedup = _dedup(block, i, candidate)
                if dedup is not None:
                    parts, _out, _seen = dedup
                    outputs = [_output_call(st) for st in candidate.body if _output_call(st) is not None]
                    match = _finish(candidate, "dedup", parts, [], outputs, lowered_by, bindings)
                    if match is not None:
                        match["also_proves"] = ["TruthQuotient." + t for t in DEDUP_THEOREMS]
            if match is not None and check_evidence and not _evidence(match, function, module, original):
                match = None
            if match is not None:
                seen.add(id(original))
                matches.append(match)
                continue
            split = _split_pair(candidate)
            if split is not None:
                halves = [_match(block, i, half, lowered_by, bindings, single_only=True) for half in split]
                if all(halves) and (not check_evidence or all(_evidence(h, function, module, original) for h in halves)):
                    seen.add(id(original))
                    for half in halves:
                        half["pair_theorem"] = "TruthQuotient." + PAIR_THEOREM
                        matches.append(half)
    return matches
