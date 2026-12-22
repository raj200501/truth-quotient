"""Recognize the generic loop shapes proved in tq/lean/LoopShapes.lean.

Each shape is a fixed statement pattern inside one function body: an
accumulator set before a `for` loop (with no statement between that mentions
it) and changed by one statement in the loop, or a `for` loop that leaves at
the first match, by `return` or by setting a variable and `break`. Before
matching, the loop body is normalized to one statement: local assignments
(`y = e`) are inlined into the expressions that use them, and `if c: continue`
guards join the filter condition as `not c`.

The body expressions are kept as source text: the Lean theorems hold for
every body, so they need no translation, but a theorem applies only if the
body behaves as a function of the loop variable, and it describes only the
loop's result. A loop that fits a shape is still refused when:

- a local, a `continue` guard or a part reads a name that the loop body sets,
  or the accumulator: state carried from one item to the next, such as `prev`
  in a "skip repeats" loop, which inlining would read as its value from before
  the loop. The fold step `a = g(a, x)` may read its own accumulator, and
  locals set earlier in the same iteration are inlined first, so reading them
  is allowed;
- a search's default (`return d` after the loop, or in its `else`) reads the
  loop variable or a name the body sets: it is then not a constant, and on
  empty input it may be unbound;
- the loop variable or a name the body sets (other than the accumulator or the
  search result) may be read after the loop: by later code up to a `return`,
  by the handlers, `else` or `finally` of an enclosing `try`, by an enclosing
  loop's next pass, or at any time by a nested function, lambda or generator
  expression. A later `for`, `with` or comprehension that binds the name first
  does not count as reading it.

Each match lists what the theorem still takes as assumptions. Anything else is
not matched; find() can report why a loop that fits a shape was refused.
Matching is syntactic and trusted, like the rest of the lowerer.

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


class _Refused(Exception):
    """The loop fits a shape, but its theorem cannot be applied; the message says why."""


def _uses(node, name):
    return any(isinstance(n, ast.Name) and n.id == name for n in ast.walk(node))


def _short(node):
    text = ast.unparse(node)
    return text if len(text) <= 60 else text[:57] + "..."


_COMPREHENSIONS = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
_DEFERRED = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.GeneratorExp)   # may run later
_FRAME_READERS = {"locals", "vars", "dir", "eval", "exec"}   # can read every local name
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_TRIES = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def _bound(targets):
    return {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


def _reads(node, names, skip=frozenset()):
    """The names among `names` that running `node` may read.

    Counts loads, deletes and `name op= ...`, also inside nested functions, lambdas and comprehensions,
    and every name if `node` calls locals(), vars(), dir(), eval() or exec(). Inside a comprehension,
    a lambda or function, a `for` body, a `with` body or an `except` body, the names they bind first
    are not counted. Nodes whose id is in `skip` are left out.
    """
    names, found = set(names), set()

    def visit(n, hidden):
        if id(n) in skip:
            return
        if isinstance(n, ast.Name):
            if n.id in names and n.id not in hidden and not isinstance(n.ctx, ast.Store):
                found.add(n.id)
            return
        if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id not in hidden:
            found.update(names & {n.target.id})
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FRAME_READERS:
            found.update(names - hidden)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            found.update(names.intersection(n.names) - hidden)
        if isinstance(n, _COMPREHENSIONS):
            inner = hidden | _bound(g.target for g in n.generators)
            for k, generator in enumerate(n.generators):
                visit(generator.iter, hidden if k == 0 else inner)   # the first iterable runs outside
                visit(generator.target, inner)
                for condition in generator.ifs:
                    visit(condition, inner)
            for part in ((n.key, n.value) if isinstance(n, ast.DictComp) else (n.elt,)):
                visit(part, inner)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            a = n.args
            params = {p.arg for p in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if p}
            body = {id(s) for s in (n.body if isinstance(n.body, list) else [n.body])}
            for child in ast.iter_child_nodes(n):
                visit(child, hidden | params if id(child) in body else hidden)
        elif isinstance(n, (ast.For, ast.AsyncFor)):
            for child in [n.target, n.iter] + n.orelse:
                visit(child, hidden)
            for statement in n.body:
                visit(statement, hidden | _bound([n.target]))
        elif isinstance(n, (ast.With, ast.AsyncWith)):
            for item in n.items:
                visit(item, hidden)
            for statement in n.body:
                visit(statement, hidden | _bound(i.optional_vars for i in n.items if i.optional_vars is not None))
        elif isinstance(n, ast.ExceptHandler):
            if n.type is not None:
                visit(n.type, hidden)
            for statement in n.body:
                visit(statement, hidden | ({n.name} if n.name else set()))
        else:
            for child in ast.iter_child_nodes(n):
                visit(child, hidden)

    visit(node, frozenset())
    return found


def _sub_blocks(statement):
    """The statement lists directly inside a compound statement."""
    blocks = [getattr(statement, field, None) for field in ("body", "orelse", "finalbody")]
    blocks += [h.body for h in getattr(statement, "handlers", ())] + [c.body for c in getattr(statement, "cases", ())]
    return [b for b in blocks if isinstance(b, list) and b and isinstance(b[0], ast.stmt)]


def _path(block, target):
    """[(block, index), ...] from `block` down to the statement `target`, outside nested scopes; or None."""
    for index, statement in enumerate(block):
        if statement is target:
            return [(block, index)]
        if not isinstance(statement, _SCOPES):
            for inner in _sub_blocks(statement):
                found = _path(inner, target)
                if found:
                    return [(block, index)] + found
    return None


def _read_after(function, loop, names):
    """The names among `names` that code running after `loop` may read while they hold the loop's values.

    This over-approximates and never under-counts: it takes every nested function, lambda and generator
    expression in the function (they may run later); the loop's `else`; the rest of each enclosing block
    up to a `return`; the handlers, `else` and `finally` of each enclosing `try`; and the whole of each
    enclosing loop, whose next iteration runs again. A later `for`, `with` or comprehension that binds a
    name first does not count as reading it.
    """
    found = set()
    for n in ast.walk(function):
        if n is not function and isinstance(n, _DEFERRED):
            found |= _reads(n, names)
    path = _path(function.body, loop)
    if path is None:
        raise _Refused("the loop is inside a nested function: what runs after it was not checked")
    for statement in loop.orelse:
        found |= _reads(statement, names)
    ended = bool(loop.orelse) and isinstance(loop.orelse[-1], ast.Return)
    for depth in range(len(path) - 1, -1, -1):
        block, index = path[depth]
        statement = block[index]
        if statement is not loop:
            if isinstance(statement, _TRIES):
                for part in statement.handlers + statement.orelse + statement.finalbody:
                    found |= _reads(part, names)
            elif isinstance(statement, _LOOPS) and path[depth + 1][0] is statement.body and not ended:
                found |= _reads(statement, names, skip=frozenset(id(s) for s in loop.body))
        if not ended:
            for later in block[index + 1:]:
                found |= _reads(later, names)
                if isinstance(later, ast.Return):
                    ended = True
                    break
    return found


def _pure(node, bound):
    """A body expression the theorems can treat as a function of the loop variables.

    Returns the set of assumption keys it needs; raises _Refused if it is not pure enough.
    """
    needs = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr, ast.Lambda, ast.ListComp,
                          ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Starred)):
            raise _Refused(f"`{_short(n)}` is outside what the theorems model")
        if isinstance(n, ast.Call):
            if n.keywords or any(isinstance(a, ast.Starred) for a in n.args):
                raise _Refused(f"`{_short(n)}` passes keyword or starred arguments")
            if isinstance(n.func, ast.Name) and n.func.id in PURE_CALLS and n.func.id not in bound:
                continue
            if isinstance(n.func, ast.Attribute) and n.func.attr in PURE_METHODS:
                needs.add("methods")
                continue
            raise _Refused(f"`{_short(n.func)}` is not one of the builtins or methods the recognizer models")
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
    (joined to the last statement's guard as `not c`). Returns (loop, locals, conditions): the
    reduced loop, each local as (name, value after inlining), and each `continue` condition `c`
    after inlining.
    """
    variables = set(_target_names(loop.target))
    lets, locals_, conditions = {}, [], []
    *prefix, last = loop.body
    for statement in prefix:
        assigned = _name_assign(statement)
        if assigned and assigned[0] not in variables:
            value = _Inline(lets).visit(copy.deepcopy(assigned[1]))
            lets[assigned[0]] = value
            locals_.append((assigned[0], value))
        elif (isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1
              and isinstance(statement.body[0], ast.Continue)):
            conditions.append(_Inline(lets).visit(copy.deepcopy(statement.test)))
        else:
            return None
    if set(lets) & _stored(last):
        return None
    last = _Inline(lets).visit(copy.deepcopy(last))
    guards = [ast.UnaryOp(op=ast.Not(), operand=c) for c in conditions]
    if guards:
        if isinstance(last, ast.If) and not last.orelse:
            last = ast.If(test=ast.BoolOp(op=ast.And(), values=guards + [last.test]), body=last.body, orelse=[])
        else:
            last = ast.If(test=guards[0] if len(guards) == 1 else ast.BoolOp(op=ast.And(), values=guards),
                          body=[last], orelse=[])
    reduced = ast.For(target=loop.target, iter=loop.iter, body=[last], orelse=loop.orelse, lineno=loop.lineno)
    return reduced, locals_, conditions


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


def _match(statement, block, index):
    """(shape, parts, the name the loop leaves its result in or None) for a reduced loop, or None."""
    if not statement.orelse:
        name = _accumulator_name(statement)
        init = _earlier(block, index, name) if name else None
        found = _accumulator(init, statement) if init is not None else None
        if found is not None:
            return (*found, name)
        found = _break_search(statement, block, index)
        if found is not None:
            return (*found, _name_assign(statement.body[0].body[0])[0])
    if statement.orelse or index + 1 < len(block):
        found = _search(statement, block[index + 1] if index + 1 < len(block) else None)
        if found is not None:
            return (*found, None)
    return None


def _no_carried_state(node, state, what):
    read = sorted(_reads(node, state))
    if read:
        raise _Refused(f"{what} reads `{read[0]}`, which the loop body sets: state carried from one item "
                       "to the next")


def _check(function, loop, locals_, conditions, shape, parts, result):
    """The assumption keys a loop that fits `shape` needs; raises _Refused if its theorem does not apply.

    `loop` is the original loop, `parts` the reduced loop's parts, and `result` the accumulator or the
    variable a break search sets (None for a search that returns).
    """
    variables = set(_target_names(loop.target))
    assigned = {n.id for s in loop.body for n in ast.walk(s) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
    # What the body sets: names it assigns, and the accumulator it appends to. Inlining reads each of them
    # as it was before the loop, so a local, guard or part that reads one is not a function of the item.
    state = assigned | ({result} if result else set())
    for name, value in locals_:
        _no_carried_state(value, state, f"the local `{name}`")
    for condition in conditions:
        _no_carried_state(condition, state, "an `if ...: continue` guard")
    for key in ("p", "f", "g"):
        if parts.get(key) is not None:
            # The fold step reads its own accumulator by definition: a = g(a, x).
            _no_carried_state(parts[key], state - ({result} if key == "g" else set()), f"the part {key}")
    if result is None and parts.get("d") is not None:
        # `return d` runs after the loop, so d is a constant only if it reads nothing the loop sets.
        read = sorted(_reads(parts["d"], variables | state))
        if read:
            raise _Refused(f"the default `{_short(parts['d'])}` runs after the loop and reads `{read[0]}`, which "
                           "the loop sets: it is not a constant, and on empty input it may be unbound")
    needs = {"iterable", "raises"} | ({"integers"} if shape == "sum" else set())
    for _name, value in locals_:
        _pure(value, variables)
    for key, expr in parts.items():
        # `init` is evaluated once, before the loop, so the theorem takes its value as given.
        if expr is not None and key != "init":
            needs |= _pure(expr, variables)
    # The theorem describes the result only. The loop variables and the locals keep their last values after
    # the loop, which no theorem describes, so the loop is refused if anything may read them.
    live = sorted(_read_after(function, loop, (variables | assigned) - {result}))
    if live:
        raise _Refused(f"`{live[0]}` is set by the loop and may be read after it, where it holds a value "
                       "the theorem does not describe")
    return needs


def find(function, refusals=None):
    """All recognized loops in one function, outermost statement lists first.

    If `refusals` is a list, each loop that fits a shape but is refused gets an entry
    {"line", "shape", "reason"} in it.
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
            if not _simple_for(original) or id(original) in seen:
                continue
            normalized = _normalize(original)
            if normalized is None:
                continue
            statement, locals_, conditions = normalized
            found = _match(statement, block, i)
            if found is None:
                continue
            shape, parts, result = found
            seen.add(id(original))
            try:
                needs = _check(function, original, locals_, conditions, shape, parts, result)
            except _Refused as refused:
                if refusals is not None:
                    refusals.append({"line": statement.lineno, "shape": shape, "reason": str(refused)})
                continue
            matches.append({
                "line": statement.lineno, "shape": shape, "theorem": "TruthQuotient.LoopShapes." + THEOREMS[shape],
                "means": MEANS[shape], "iterates": ast.unparse(statement.iter),
                "parts": {k: ast.unparse(v) for k, v in parts.items() if v is not None},
                "assumptions": [ASSUMPTIONS[k] for k in sorted(needs)],
            })
    return matches
