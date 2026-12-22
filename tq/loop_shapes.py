"""Recognize the generic loop shapes proved in tq/lean/LoopShapes.lean, DictShapes.lean, MultiShapes.lean
and WhileShapes.lean.

Each shape is a fixed statement pattern inside one function body: an
accumulator set before a `for` loop (with no statement between that mentions
it) and changed by one statement in the loop, or a `for` loop that leaves at
the first match, by `return` or by setting a variable and `break`. The
accumulator may be a list, a number, a dict, a set or a group-by dict, and it
may already hold a value before the loop (a parameter, a prefilled list); a
loop may also update two accumulators that do not read each other, or keep the
first item of each key with a `seen` set. A counting `while` loop
(`i = 0; while i < len(xs): ...; i += 1`) is first rewritten as the `for` loop
it equals. Before matching, output statements (`print(...)`,
`logger.info(...)`) are set aside, and the loop body is normalized to one
statement: an if/elif whose branches each write the accumulator becomes one
write, several appends to one list one flat map and several updates of one
name one fold step, local assignments (`y = e`) are inlined into the
expressions and output statements that use them, and `if c: continue` guards
join the filter condition as `not c`. A loop with an output statement after the
`return` or `break` that leaves it (code that never runs) is not matched. Only
the function's own loops are examined: loops inside nested functions, lambdas
and classes are left out (pass the nested function to find() to check its
loops).

The body expressions are kept as source text: the Lean theorems hold for
every body, so they need no translation, but a theorem applies only if the
body behaves as a function of the loop variable, and it describes only the
loop's result. In the parts, as in the effects, the loop variable stands for
the item and every other name for its value from before the loop. A loop that
fits a shape is still refused when:

- a local, a `continue` guard, a part or an output statement reads a name that
  the loop body sets, or the accumulator: state carried from one item to the
  next, such as `prev` in a "skip repeats" loop, which inlining would read as
  its value from before the loop. The fold step `a = g(a, x)` may read its own
  accumulator, and locals set earlier in the same iteration are inlined first,
  so reading them is allowed. An output statement that reads such a name would
  be listed as an effect that writes something else, so it is refused too, as
  is one whose receiver (`logger` ...) is the loop variable or a name the body
  sets, which may not be a logger at all;
- a search's default (`return d` after the loop, or in its `else`) reads the
  loop variable or a name the body sets: it is then not a constant, and on
  empty input it may be unbound;
- the loop variable or a name the body sets (other than the accumulator or the
  search result) may be read after the loop: by later code up to a `return`,
  by the handlers, `else` or `finally` of an enclosing `try`, by an enclosing
  loop's next pass, or at any time by a nested function, lambda or generator
  expression. A later `for`, `with` or comprehension that binds the name first
  does not count as reading it;
- inlining would copy a local's value into more than one place, output
  statements included, and the value is not a plain name or constant: the
  loop evaluates it once per item;
- a fold `a op= e` starts from anything but an immutable literal (a constant,
  an f-string, or a tuple or arithmetic of those): on a list, set or dict the
  operator changes the start in place, which the caller or the iterated list
  may share, and `list += iterable` accepts what `list + iterable` rejects;
- a bare name it reads as a builtin is bound in the function: a call to `len`,
  `str`, `getattr` ..., a `key=len` passed to `sorted`, `min` or `max`, or an
  output `print(...)`. Bound means as a parameter, local, import, loop
  variable or the function's own name; or, when find() is given the module,
  at module level or possibly by `import *`;
- a contract call `m.f(...)` goes through a module name `m` that is bound in
  the function (an import inside the function included), or, when find() is
  given the module, that the module binds by anything but the import
  module_bindings() records (an assignment, `def`, `class`, a nested import,
  a `global` rebinding in another function) or may bind by `import *`;
- an expression calls anything but the builtins, string and collection
  methods and library functions below, passes `*` or `**` arguments, or
  contains a lambda, comprehension, `:=`, `await` or `yield`. Keyword
  arguments are accepted only by `sorted`, `min`, `max`, `round`, `int` and
  `str`, where a `key=` must be None or one of the builtins below, and by the
  library functions whose contracts list them (`indent=` for json.dumps,
  `flags=` for re ...), which take plain values, never a hook, a class or a
  default function. re.sub's replacement must be a string literal, since a
  function there runs code the contract does not describe. getattr, hasattr
  and type are accepted only with the arguments their contracts describe:
  two or three, two, and one (with three, type creates a new class on every
  call).

Contracts widen what a body may call. A value contract treats a library
function (json.loads, re.search, os.path.join ...) or a builtin (getattr,
hasattr, type) as a function of its arguments, as its documentation describes.
An output contract lets a body print or log: the call writes a line and
changes nothing the loop reads, so the value theorem still holds, and the
match lists the calls as its effects. A module function is accepted only when
the module's imports bind its name to that standard-library module; without
the imports (a diff snippet), that binding is listed as an assumption.
Contracts are assumptions, not proofs.

Each match lists what the theorem still takes as assumptions, the contracts it
relies on and its effects: the output calls after inlining, as functions of
the item. They say what each line written is, not when or how often it is
written. Anything else is not matched; find() can report why a loop that fits
a shape was refused. Matching is syntactic and trusted, like the rest of the
lowerer.

This module only recognizes; nothing here imports or runs repository code.
"""
from __future__ import annotations

import ast
import copy
import functools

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
KEYWORD_CALLS = {"sorted", "min", "max", "round", "int", "str"}   # the builtins that may take keyword arguments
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
VALUE_BUILTINS = PURE_CALLS | set(BUILTIN_CONTRACTS)   # the builtins a body expression may call
# Every bare name the recognizer reads as a builtin; each goes through the check for names the code rebinds.
BUILTIN_NAMES = VALUE_BUILTINS | OUTPUT_FUNCTIONS
KEY_CALLS = {"sorted", "min", "max"}   # builtins that call the function passed as `key=`
# The positional arguments each builtin contract describes: (fewest, most).
CONTRACT_ARITY = {"getattr": (2, 3), "hasattr": (2, 2), "type": (1, 1)}
# The keyword arguments a value contract covers. All take plain values: no hook, class or default function.
CONTRACT_KEYWORDS = {
    ("json", "dumps"): {"indent", "sort_keys", "ensure_ascii", "separators", "skipkeys", "allow_nan",
                        "check_circular"},
    ("re", "search"): {"flags"}, ("re", "match"): {"flags"}, ("re", "fullmatch"): {"flags"},
    ("re", "findall"): {"flags"}, ("re", "split"): {"maxsplit", "flags"}, ("re", "sub"): {"count", "flags"},
}
ASSUMPTIONS = {
    "operators": "operators and comparisons in the body behave as on builtin values (no overloaded __eq__, __add__ ...)",
    "attributes": "attribute reads in the body run no code (no properties or __getattr__ with effects)",
    "methods": "the string and collection methods called in the body are the builtin ones",
    "iterable": "iterating xs yields a finite list of items and has no effects",
    "raises": "evaluating the body's expressions raises no exception",
    "match_methods": "group, start, end and span are called on re.Match objects",
    "output": "print and logging calls in the body write output and change nothing the loop reads (receivers "
              "named logger, log ... are loggers)",
    "keys": "keys are hashable and their __eq__ and __hash__ agree, as for builtin values",
    "existing": "the accumulator holds a builtin list, dict or set (or a number or string, for a fold) before the "
                "loop, and nothing else changes it during the loop (aliasing)",
    "while_bound": "nothing in the while loop's body changes its list or bound through another name (aliasing)",
    # sumLoop_eq is over Int. On floats the loop rounds after every addition, while sum() in Python 3.12+ adds
    # floats with compensated summation: for ten 0.1s the loop gives 0.9999999999999999 and sum() gives 1.0.
    "integers": "the values added are integers (the theorem is over Int; for floats, sum() in Python 3.12+ "
                "rounds differently from the loop, so the two can differ)",
    # find() refuses builtins rebound in the function, and in the module when it is given the module.
    "builtins": "the builtins called in the body (len, str, list ...) are the real ones: not rebound in an "
                "enclosing function, in the builtins module, or in the module when find() was not given it; "
                "and they run no user-defined __len__, __str__, __iter__ ... with effects (list() of an "
                "iterator consumes it)",
    # find() refuses module names bound in the function, and those the module rebinds when it is given the module.
    "modules": "the module names in contract calls (json, re, os.path ...) are the standard-library modules their "
               "imports bind: not rebound in an enclosing function, or in the module when find() was not given "
               "it, and not replaced, nor their functions, while the program runs",
}


class _Refused(Exception):
    """The loop fits a shape, but its theorem cannot be applied; the message says why."""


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


def _pure(node, names, contracts):
    """A body expression the theorems can treat as a function of the loop variables.

    `names` says what the names the expression calls may mean here (_Names). Returns the set of assumption
    keys the expression needs; raises _Refused, with the reason, if it is not pure enough. Contracts used are
    added to `contracts` (a set of texts).
    """
    needs = set()
    for n in ast.walk(node):
        if isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr, ast.Lambda, ast.ListComp,
                          ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Starred)):
            raise _Refused(f"`{_short(n)}` is outside what the theorems model")
        if isinstance(n, ast.Call):
            needs |= _call(n, names, contracts)
        if isinstance(n, ast.Attribute):
            needs.add("attributes")
        if isinstance(n, (ast.BinOp, ast.Compare, ast.UnaryOp, ast.BoolOp, ast.Subscript, ast.JoinedStr)):
            needs.add("operators")
    return needs


def _call(call, names, contracts):
    """The assumption keys one call needs; raises _Refused if the recognizer does not model it.

    Only the call itself is checked: its arguments, keyword values included, are expressions that _pure
    walks like any other.
    """
    if any(isinstance(a, ast.Starred) for a in call.args) or any(k.arg is None for k in call.keywords):
        raise _Refused(f"`{_short(call)}` passes `*` or `**` arguments")
    f = call.func
    if isinstance(f, ast.Name) and f.id in VALUE_BUILTINS:
        if f.id in names.rebound:
            raise _Refused(f"`{f.id}(...)` may not call the builtin: {names.rebound[f.id]}")
        if call.keywords and f.id not in KEYWORD_CALLS:
            raise _Refused(f"`{_short(call)}` passes keyword arguments")
        for keyword in call.keywords:
            if keyword.arg == "key" and f.id in KEY_CALLS:
                _key_function(keyword.value, names)
        if f.id not in BUILTIN_CONTRACTS:
            return {"builtins"}
        fewest, most = CONTRACT_ARITY[f.id]
        if not fewest <= len(call.args) <= most:
            raise _Refused(f"`{_short(call)}` passes {len(call.args)} argument{'' if len(call.args) == 1 else 's'}: "
                           f"the contract for {f.id} covers "
                           + (f"{fewest} or {most}" if fewest < most else f"{fewest}")
                           + (" (with three, type creates a new class on every call)" if f.id == "type" else ""))
        contracts.add(BUILTIN_CONTRACTS[f.id])
        return {"builtins", "attributes"}
    if isinstance(f, ast.Attribute):
        module, assumed = _module_of(f.value, names.bindings)
        if module and (module, f.attr) in VALUE_CONTRACTS:
            problem = names.module_name(_head(f.value))
            if problem:
                raise _Refused(f"`{_short(f)}` may not be the standard-library {module}.{f.attr}: {problem}")
            covered = CONTRACT_KEYWORDS.get((module, f.attr), set())
            for keyword in call.keywords:
                if keyword.arg not in covered:
                    raise _Refused(f"`{_short(call)}` passes `{keyword.arg}=`, which the contract for "
                                   f"{module}.{f.attr} does not cover")
            if (module, f.attr) == ("re", "sub") and len(call.args) > 1 \
                    and not isinstance(call.args[1], ast.JoinedStr) \
                    and not (isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str)):
                raise _Refused(f"`{_short(call)}`: the replacement `{_short(call.args[1])}` may be a function, "
                               "which runs code the contract for re.sub does not describe")
            contracts.add(VALUE_CONTRACTS[(module, f.attr)] + (
                f" (assuming `{module}` is the standard-library module)" if assumed else ""))
            return {"modules"}
        if call.keywords:
            raise _Refused(f"`{_short(call)}` passes keyword arguments")
        if f.attr in PURE_METHODS:
            return {"methods"}
        if f.attr in MATCH_METHODS:
            return {"match_methods"}
    raise _Refused(f"`{_short(f)}` is not one of the builtins, methods or library functions the recognizer models")


def _key_function(value, names):
    """Raises _Refused unless `key=value` passes None or one of the builtins the recognizer models."""
    if isinstance(value, ast.Constant) and value.value is None:
        return
    if not (isinstance(value, ast.Name) and value.id in PURE_CALLS):
        raise _Refused(f"`key={_short(value)}` passes a function the recognizer does not model")
    if value.id in names.rebound:
        raise _Refused(f"`key={value.id}` may not pass the builtin: {names.rebound[value.id]}")


def _head(node):
    """The name an attribute chain starts from: `os` for os.path."""
    while isinstance(node, ast.Attribute):
        node = node.value
    return node.id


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


def _scope_names(statements, params=()):
    """The names one scope binds, and whether it has `from ... import *`.

    Counts assignments, deletions, `for`/`with`/`except`/`match` targets, imports, `def` and `class`
    names, `global` and `nonlocal` names, and `:=` inside comprehensions; not names that only nested
    functions, lambdas, classes or comprehensions bind for themselves.
    """
    names, star, stack = set(params), False, list(statements)
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            names.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for alias in n.names:
                if alias.name == "*":
                    star = True
                else:
                    names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            names.update(n.names)
        elif isinstance(n, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and n.name:
            names.add(n.name)
        elif isinstance(n, ast.MatchMapping) and n.rest:
            names.add(n.rest)
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
            body = {id(s) for s in n.body}   # decorators, defaults and bases run in this scope; the body does not
            stack.extend(c for c in ast.iter_child_nodes(n) if id(c) not in body)
        elif isinstance(n, ast.Lambda):
            stack.append(n.args)
        elif isinstance(n, _COMPREHENSIONS):
            names.update(w.target.id for w in ast.walk(n) if isinstance(w, ast.NamedExpr))
            stack.append(n.generators[0].iter)
        else:
            stack.extend(ast.iter_child_nodes(n))
    return names, star


@functools.lru_cache(maxsize=4)
def _module_scope(module):
    """What a module binds: (every name, whether it has `import *`, the names bound other than by the top-level
    imports module_bindings() records). A `global` declaration anywhere counts as binding its names."""
    names, star = _scope_names(module.body)
    rebinders = {name for n in ast.walk(module) if isinstance(n, ast.Global) for name in n.names}
    others = [s for s in module.body if not isinstance(s, (ast.Import, ast.ImportFrom))]
    return frozenset(names | rebinders), star, frozenset(_scope_names(others)[0] | rebinders)


class _Names:
    """What the bare names a loop body calls may mean inside one function; find() makes one per function.

    `rebound` maps each name in BUILTIN_NAMES that may not be the builtin to the reason; `bindings` maps
    names to the standard-library modules the imports bind them to (None: imports unknown); module_name()
    says why a module name in a contract call may not be the module its import binds.
    """

    def __init__(self, function, bindings, module):
        a = function.args
        params = [p.arg for p in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if p]
        names, _star = _scope_names(function.body, params)
        # The function's own name: bound in the module for a top-level function (a method's is not, but
        # without the enclosing code there is no telling which this is).
        self.local = names | {function.name}
        self.bindings = module_bindings(module) if bindings is None and module is not None else bindings
        self.rebound = {n: f"`{n}` is bound in this function" for n in sorted(self.local & BUILTIN_NAMES)}
        self.star, self.module_names = False, frozenset()
        if module is not None:
            names, self.star, self.module_names = _module_scope(module)
            for n in sorted(names & BUILTIN_NAMES):
                self.rebound.setdefault(n, f"`{n}` is bound in the module")
            for n in sorted(BUILTIN_NAMES if self.star else ()):
                self.rebound.setdefault(n, f"the module's `from ... import *` may bind `{n}`")

    def module_name(self, name):
        """Why the module name `name` may not be the module its import binds here, or None."""
        if name in self.local:
            return f"`{name}` is bound in this function"
        if self.star:
            return f"the module's `from ... import *` may bind `{name}`"
        if name in self.module_names:
            return f"the module binds `{name}` by more than its import"
        return None


def _plain(node):
    """A name, or a constant (a negative number included): copying it does not repeat any work."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        node = node.operand
    return isinstance(node, (ast.Name, ast.Constant))


def _immutable(node):
    """A literal whose value cannot be changed in place: a constant, an f-string, or a tuple or arithmetic of those."""
    if isinstance(node, (ast.Constant, ast.JoinedStr)):
        return True
    if isinstance(node, ast.UnaryOp):
        return _immutable(node.operand)
    if isinstance(node, ast.BinOp):
        return _immutable(node.left) and _immutable(node.right)
    return isinstance(node, ast.Tuple) and all(_immutable(e) for e in node.elts)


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

    Output statements are set aside, both those directly in the body and those in the body of its last
    statement when that is an `if`; each is inlined with the locals set before it in the same pass. The
    other statements are rewritten first: an if/elif whose branches write one accumulator into one write,
    the group-by guard into `setdefault`, and several appends or updates of one accumulator that end the
    body into one (_fold_branches, _fold_group_guard, _merge_appends, _merge_updates). Allowed before the
    last remaining statement: `y = e` (inlined below it) and `if c: continue` (joined to the last
    statement's guard as `not c`). Returns (loop, locals, conditions, outputs): the reduced loop, each local
    as (name, value after inlining, number of places inlining copies it to, output statements included),
    each `continue` condition `c` after inlining, and each output as (the call as written, after inlining).
    """
    variables = set(_target_names(loop.target))
    lets, locals_, conditions, outputs = {}, [], [], []   # lets: name -> its current entry in locals_

    def inline(node):
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in lets:
                lets[n.id][2] += 1
        return _Inline({name: entry[1] for name, entry in lets.items()}).visit(copy.deepcopy(node))

    kept = [statement for statement in loop.body if _output_call(statement) is None]
    if not kept:
        return None
    rewritten = _merge_updates(_merge_appends(_fold_group_guard([_fold_branches(s) for s in kept])))
    # The rewrites keep one statement for each statement but the last few, which they may merge into one.
    standing = {id(kept[j]): rewritten[j] for j in range(len(rewritten) - 1)}
    first_merged, last = kept[len(rewritten) - 1], None
    for statement in loop.body:
        call = _output_call(statement)
        if call is not None:
            outputs.append((call, inline(call)))
        elif id(statement) in standing:
            statement = standing[id(statement)]
            assigned = _name_assign(statement)
            if assigned and assigned[0] not in variables:
                entry = [assigned[0], inline(assigned[1]), 0]
                lets[assigned[0]] = entry
                locals_.append(entry)
            elif (isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1
                  and isinstance(statement.body[0], ast.Continue)):
                conditions.append(inline(statement.test))
            else:
                return None
        elif statement is first_merged:
            written = rewritten[-1]
            if set(lets) & _stored(written):
                return None
            last = inline(written)
            if isinstance(last, ast.If) and not last.orelse:
                body, left = [], False
                for original, inlined in zip(written.body, last.body):
                    if _output_call(original) is not None:
                        if left:   # after the `return` or `break`: it never runs
                            return None
                        outputs.append((original.value, inlined.value))
                    else:
                        body.append(inlined)
                        left = left or isinstance(inlined, (ast.Return, ast.Break, ast.Continue))
                if not body:
                    return None
                last.body = body
    guards = [ast.UnaryOp(op=ast.Not(), operand=c) for c in conditions]
    if guards:
        if isinstance(last, ast.If) and not last.orelse:
            last = ast.If(test=ast.BoolOp(op=ast.And(), values=guards + [last.test]), body=last.body, orelse=[])
        else:
            last = ast.If(test=guards[0] if len(guards) == 1 else ast.BoolOp(op=ast.And(), values=guards),
                          body=[last], orelse=[])
    reduced = ast.For(target=loop.target, iter=loop.iter, body=[last], orelse=loop.orelse, lineno=loop.lineno)
    return reduced, [tuple(entry) for entry in locals_], conditions, outputs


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
    """A body ending in two writes to different accumulators, neither reading the other: ((loop, name), (loop, name))
    for the two loops with one write each, or None."""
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
    return (make(first), a), (make(second), b)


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
    `i += 1`, write neither `i` nor the bound elsewhere, and have no `continue`; that `i` is not read
    after the loop is checked with every other name the loop sets. If the body reads `i` only as
    `xs[i]`, the loop becomes `for item in xs`.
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


def _no_carried_state(node, state, what):
    read = sorted(_reads(node, state))
    if read:
        raise _Refused(f"{what} reads `{read[0]}`, which the loop body sets: state carried from one item "
                       "to the next")


def _check(function, original, loop, normalized, shape, parts, own, claimed, start, names, contracts):
    """The assumption keys a loop that fits `shape` needs; raises _Refused if its theorem does not apply.

    `original` is the loop as written (a `for`, or the `while` it was lowered from), `loop` the `for` loop
    that was matched, `normalized` what _normalize returned for it, `parts` the reduced loop's parts, `own`
    the accumulator or the variable a break search sets (None for a search that returns), `claimed` every
    accumulator the loop's matches describe, `start` the accumulator's value before the loop where it is
    visible, and `names` what the names the body calls may mean here. Contracts the loop relies on are added
    to `contracts`.
    """
    _reduced, locals_, conditions, outputs = normalized
    variables = set(_target_names(loop.target))   # what the parts read as the item
    assigned = {n.id for s in original.body for n in ast.walk(s) if isinstance(n, ast.Name)
                and not isinstance(n.ctx, ast.Load)}
    if isinstance(original, ast.For):
        assigned |= set(_target_names(original.target))
    # What the body sets: names it assigns, and the accumulators it appends to. Inlining reads each of them
    # as it was before the loop, so a local, guard or part that reads one is not a function of the item.
    state = (assigned | set(claimed)) - variables
    for name, value, _copies in locals_:
        _no_carried_state(value, state, f"the local `{name}`")
    for condition in conditions:
        _no_carried_state(condition, state, "an `if ...: continue` guard")
    for written, call in outputs:
        # An effect is listed like a part, as a function of the item, so it may read only what a part may read.
        # Its receiver must not be anything the loop sets, the accumulator included: that may not be a logger.
        receiver = written.func.value.id if isinstance(written.func, ast.Attribute) else None
        if receiver in variables | state:
            raise _Refused(f"the output `{_short(written)}` is called on `{receiver}`, which the loop sets: it may "
                           "not be a logger")
        read = sorted(_reads(call, state))
        if read:
            raise _Refused(f"the output `{_short(written)}` reads `{read[0]}`, which the loop body sets: listed as an "
                           f"effect, it would read `{read[0]}` as it was before the loop")
    for key in ("p", "f", "g", "k", "v"):
        if parts.get(key) is not None:
            # The fold step reads its own accumulator by definition: a = g(a, x).
            own_read = {own} if key == "g" and shape == "fold" else set()
            _no_carried_state(parts[key], state - own_read, f"the part {key}")
    if own is None and parts.get("d") is not None:
        # `return d` runs after the loop, so d is a constant only if it reads nothing the loop sets.
        read = sorted(_reads(parts["d"], variables | state))
        if read:
            raise _Refused(f"the default `{_short(parts['d'])}` runs after the loop and reads `{read[0]}`, which "
                           "the loop sets: it is not a constant, and on empty input it may be unbound")
    for name, value, copies in locals_:
        # The loop evaluates `y = e` once per item; inlining puts e in every place that reads y.
        if copies > 1 and not _plain(value):
            raise _Refused(f"the local `{name}` is read in {copies} places: inlining would evaluate "
                           f"`{_short(value)}` {copies} times where the loop evaluates it once")
    in_place = [n for s in original.body for n in ast.walk(s)
                if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == own]
    if shape == "fold" and in_place and not (start is not None and _immutable(start)):
        # On a list, set or dict, `a += e` changes the object in place (an object the caller or the loop's
        # own iterable may share), and list += accepts any iterable where list + does not.
        raise _Refused(f"`{_short(in_place[0])}` may change its starting value "
                       f"`{_short(start) if start is not None else own}` in place: an in-place fold is accepted "
                       "only from an immutable literal")
    needs = {"iterable", "raises"} | ({"integers"} if shape == "sum" else set())
    for _name, value, _copies in locals_:
        needs |= _pure(value, names, contracts)
    for key, expr in parts.items():
        # `init` is evaluated once, before the loop, so the theorem takes its value as given.
        if expr is not None and key != "init":
            needs |= _pure(expr, names, contracts)
    for written, call in outputs:
        # An output call writes a line and changes nothing the loop reads; what it writes must be pure.
        if isinstance(call.func, ast.Name):
            if call.func.id in names.rebound:
                raise _Refused(f"`{call.func.id}(...)` may not call the builtin: {names.rebound[call.func.id]}")
            needs.add("builtins")
        for argument in call.args + [k.value for k in call.keywords]:
            needs |= _pure(argument, names, contracts)
        needs.add("output")
    # The theorem describes the result only. The loop variables and the locals keep their last values after
    # the loop, which no theorem describes, so the loop is refused if anything may read them.
    live = sorted(_read_after(function, original, assigned - set(claimed)))
    if live:
        raise _Refused(f"`{live[0]}` is set by the loop and may be read after it, where it holds a value "
                       "the theorem does not describe")
    return needs


def _blocks(function):
    """The statement lists of `function`, outermost first, leaving out nested functions, lambdas and classes."""
    blocks, queue = [], [function.body]
    while queue:
        block = queue.pop(0)
        blocks.append(block)
        for statement in block:
            if not isinstance(statement, _SCOPES):
                queue.extend(_sub_blocks(statement))
    return blocks


def _match(function, block, i, original, loop, lowered_by, names, single_only=False, claimed=None):
    """The match for one `for` loop (lowered from `while` if need be) that fits a single shape, or None.

    Raises _Refused if it fits a shape whose theorem does not apply. With `single_only`, only the
    accumulator shapes are tried (one half of a loop that updates two accumulators).
    """
    normalized = _normalize(loop)
    if normalized is None:
        return None
    statement = normalized[0]
    found, existing, own, start = None, False, None, None
    if not statement.orelse:
        name = _accumulator_name(statement)
        init = _earlier(block, i, name) if name else None
        if init is not None:
            found = _accumulator(init, statement) or _mapping(init, statement)
        if found is None and name:
            found = _existing(name, statement, init)
            existing = found is not None
        if found is not None:
            own, start = name, (init[1] if init is not None else None)
        elif not single_only:
            found = _break_search(statement, block, i)
            if found is not None:
                own, start = _name_assign(statement.body[0].body[0])[0], found[1]["d"]
    if found is None and not single_only and (statement.orelse or i + 1 < len(block)):
        found = _search(statement, block[i + 1] if i + 1 < len(block) else None)
    if found is None:
        return None
    shape, parts = found
    return _finish(function, original, loop, normalized, shape, parts, own,
                   claimed if claimed is not None else ([own] if own else []), start, lowered_by, names, existing)


def _finish(function, original, loop, normalized, shape, parts, own, claimed, start, lowered_by, names, existing=False):
    """The match for a loop that fits `shape`, once _check has passed it; raises _Refused otherwise."""
    contracts = set()
    try:
        needs = _check(function, original, loop, normalized, shape, parts, own, claimed, start, names, contracts)
    except _Refused as refused:
        raise _Refused(refused.args[0], shape) from None
    needs |= ({"keys"} if shape in DICT_THEOREMS or shape == "dedup" else set()) | (
        {"while_bound"} if lowered_by else set()) | ({"existing"} if existing else set())
    statement, _locals, _conditions, outputs = normalized
    guarded = parts.get("p") is not None and (shape in DICT_THEOREMS or shape == "flat" or (existing and shape == "fold"))
    return {
        "line": statement.lineno, "shape": shape, "result": own,
        "theorem": "TruthQuotient." + (EXISTING_THEOREMS[shape] if existing else theorem_name(shape)),
        "guard_theorem": ("TruthQuotient." + GUARD_THEOREM) if guarded else None,
        "existing_accumulator": existing,
        # foldl_guard: a guarded step over xs is the unguarded step over the items that pass the guard.
        "means": (EXISTING_MEANS[shape] if existing else MEANS[shape]) + (
            ", counting only the x in xs with p(x)" if guarded else ""), "iterates": ast.unparse(statement.iter),
        "parts": {k: ast.unparse(v) for k, v in parts.items() if v is not None},
        "assumptions": [ASSUMPTIONS[k] for k in sorted(needs)],
        "contracts": sorted(contracts), "effects": [ast.unparse(call) for _written, call in outputs],
        "lowered_from_while": ["TruthQuotient." + WHILE_THEOREMS[k] for k in lowered_by],
    }


def _loop_matches(function, block, i, original, loop, lowered_by, names):
    """The matches for one loop: one shape, a dedup, or two independent accumulators. Raises _Refused."""
    match = _match(function, block, i, original, loop, lowered_by, names)
    if match is not None:
        return [match]
    dedup = _dedup(block, i, loop)
    if dedup is not None:
        parts, out, seen = dedup
        outputs = [(call, call) for call in map(_output_call, loop.body) if call is not None]
        match = _finish(function, original, loop, (loop, [], [], outputs), "dedup", parts, None, [out, seen], None,
                        lowered_by, names)
        match["also_proves"] = ["TruthQuotient." + t for t in DEDUP_THEOREMS]
        return [match]
    split = _split_pair(loop)
    if split is not None:
        claimed = [name for _half, name in split]
        halves = [_match(function, block, i, original, half, lowered_by, names, single_only=True, claimed=claimed)
                  for half, _name in split]
        if all(halves):
            for half in halves:
                half["pair_theorem"] = "TruthQuotient." + PAIR_THEOREM
            return halves
    return []


def find(function, bindings=None, module=None, refusals=None):
    """All recognized loops in one function, outermost statement lists first.

    `bindings` maps local names to the standard-library modules they import (module_bindings);
    None means the imports are unknown, and module names are then assumed to mean those modules,
    which the contract text says. Loops inside nested functions, lambdas and classes are left out;
    pass the nested function itself to check them. `module`, if given, is the parsed module that holds
    `function`: builtins and module names it rebinds are then refused too, and `bindings`, if not given,
    are read from its imports. If `refusals` is a list, each loop that fits a shape but is refused gets
    an entry {"line", "shape", "reason"} in it. A loop that updates two independent accumulators gives
    two matches on the same line, each with `pair_theorem` set.
    """
    matches, names = [], _Names(function, bindings, module)
    for block in _blocks(function):
        for i, original in enumerate(block):
            loop, lowered_by = original, []
            if isinstance(original, ast.While):
                lowered = _lower_while(block, i)
                if lowered is None:
                    continue
                loop, lowered_by = lowered
            if not _simple_for(loop):
                continue
            try:
                matches.extend(_loop_matches(function, block, i, original, loop, lowered_by, names))
            except _Refused as refused:
                if refusals is not None:
                    refusals.append({"line": original.lineno, "shape": refused.args[1] if len(refused.args) > 1
                                     else None, "reason": refused.args[0]})
    return matches
