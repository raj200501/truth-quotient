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
`logger.info(...)`) are set aside and the body is read in one pass: local
assignments (`y = e`) are inlined into the expressions and output statements
that use them, `if c: continue` guards join the filter condition as `not c`,
an if/elif whose branches each write the accumulator becomes one write, and
several appends to one list become one flat map, several updates of one name
one fold step. A loop with an output statement after the `return` or `break`
that leaves it (code that never runs) is not matched. Only the function's own
loops are examined: loops inside nested functions, lambdas and classes are
left out (pass the nested function to find() to check its loops).

The body expressions are kept as source text: the Lean theorems hold for
every body, so they need no translation, but a theorem applies only if the
body behaves as a function of the loop variable, and it describes only the
loop's result. In the parts, as in the effects, the name the match gives as
"item" (the loop variable, or the name a lowered `while` loop's `xs[i]`
becomes) stands for the item and every other name for its value from before
the loop. So a start such as `a = len(t)` is the fold's `init` only when
nothing between it and the loop may change what it reads: no statement there
binds a name it reads or uses one other than by calling it, and when it reads
an object other than by calling it (`t`), each statement there only binds
plain names to literals. Otherwise the match describes the accumulator from
its value before the loop.

Whatever shape a loop fits and however it was rewritten, every match passes
one gate (_gate), which checks the loop as written and the parts as claimed;
no match is made anywhere else. A loop is refused when:

- a part (p, f, g, k, v), a local, a `continue` guard or an output statement
  reads the item's predecessors: a name the loop body sets, or an accumulator.
  Such state is carried from one item to the next, like `prev` in a "skip
  repeats" loop, which inlining would read as its value from before the loop.
  The fold step `a = g(a, x)` may read its own accumulator and nothing reads
  another; a local counts as what it reads once inlined, so a part reading
  `y` where `y = a + x` reads `a`. Locals set earlier in the same iteration
  are inlined first, so reading them is allowed, and a local of a fold may
  read the fold's accumulator (`y = a * 10` before `a = y + x`): the step
  reads the accumulator as the item starts, as the inlined `g` does. An
  output statement whose receiver (`logger` ...) the loop sets may not be a
  logger at all;
- a value the claim names that runs outside the loop reads what the loop
  sets: a search's default (`return d` after the loop, or in its `else`), a
  fold's start, a break search's default. Such a value is not a constant, and
  on empty input it may be unbound;
- the loop iterates an accumulator, or a name the loop sets;
- the loop variable, a local or a lowered `while` counter, or any other name
  the loop sets but no match claims, may be read after the loop: by later
  code up to a `return`, by what of an enclosing `try` may run after the part
  that holds the loop (after its body, the handlers, `else` and `finally`;
  after a handler or the `else`, the `finally`), by an enclosing loop's next
  pass (its target or test, its body and its `else`), or at any time by a
  nested function, lambda or generator expression; or it is declared
  `global` or `nonlocal`, so code outside the function may read it. A
  `return` ends what may read only where nothing goes on past it: not after
  a `break` or `continue` that leaves for an enclosing loop, nor inside a
  `try` whose handlers may catch what the code after the loop raises or whose
  `finally` may return, raise, break or continue, nor inside a `with`, whose
  exit may suppress an exception. Code that may reach the function's frame
  (sys._getframe(), inspect.currentframe(), a traceback's tb_frame, a tracer
  or a debugger, `capture_locals=`) reads every name, as locals() does; that
  no code outside the function does so is the "frames" assumption. A later
  `for`, `with`, comprehension or plain assignment that binds the name before
  any read does not count as reading it, nor does a nested function that
  binds the name itself;
- the claim would evaluate an expression more often than the loop does: a
  local read in more than one place (output statements and both halves of a
  split loop included), or an update merged into a later one that reads the
  accumulator twice, unless the value is a plain name or constant, or its
  copies agree: nothing the loop evaluates may change state (below), every
  copy but one is only tested (by `not`, a comparison, the test of `a if c
  else b`, a condition, a format field), and no two copies meet in one
  operation, where two copies of a list holding NaN would compare unequal;
- an expression may change state though every listed assumption holds, and
  the claim does not evaluate it where and as often as the loop does. A
  subscript read, `%` formatting by key or a format field with an index
  inserts a missing key into a collections.defaultdict; `in`, list(),
  sorted(), sum(), any(), all(), min() or max() of one argument and str.join
  (also called unbound, `str.join(sep, it)` or `bytes.join(b'', it)`) use up
  an iterator as far as they read. (Reads of the loop's own accumulators,
  and of the list a lowered `while` loop indexes when it is not visibly a
  defaultdict, are left out: the theorem describes the former, and the
  `while_bound` assumption covers the latter.) Where such a change is
  possible anywhere in the loop, the loop is refused when the claim leaves
  out an output statement (an output's arguments run in the loop, not in the
  claim), never evaluates a local, or evaluates one where it is read instead
  of where the loop sets it; when a dedup key or a group-by guard's key is
  evaluated twice; when a split loop's two writes would be read as two passes;
  when two parts of a dict, set, group-by, flat map or existing-accumulator
  fold may change state, since the claim does not fix their order within an
  item; when an update merged into the next one (`t = t + e1; t = e2 + t`
  read as `t = e2 + (t + e1)`) would run after what the next one evaluates
  before it reads the name; when a returning search's default runs after a
  loop whose test may change state; and when a lowered `while` loop keeps
  its counter, since range(len(xs)) takes the length once;
- a search, any or all returns from a generator function (its `return` ends
  the iteration, and calling the function does not return the value), from
  inside a `with` (its exit runs after the `return` and may raise), or from
  inside a `try` whose `finally` may return, raise, break or continue, or runs
  anything but `pass` and output statements of constants (`print('done')`,
  which the "output" assumption says raises nothing): either would replace
  what the loop returns;
- a fold `a op= e` starts from anything but an immutable literal (a constant,
  an f-string, or a tuple or arithmetic of those): on a list, set or dict the
  operator changes the start in place, which the caller or the iterated list
  may share, and `list += iterable` accepts what `list + iterable` rejects. A
  fold on a parameter or another value the loop does not show is refused for
  the same reason, and so is one that the loop also binds to what may not be
  immutable (after `a = a or x`, `a += e` may change the item x in place);
- an accumulator that already holds a value may visibly be the iterated
  object or an object the body reads: its start, or a name a plain `a = b`
  in the function joins to it, is the iterable, a name the body reads or the
  other accumulator; or it is a local that nothing sets before the loop.
  Otherwise, unless its start is a new object (a display, a constant, or the
  builtin list(), set(), dict() ...), the match lists the assumption that it
  is a different object from the iterable and from every object the body
  reads (and, for two such accumulators, from each other; in a loop split in
  two, from every object the other part reads). A group-by dict
  that already holds lists may hold one list under two keys, or a list the
  body reads: refused where visible, else listed as an assumption;
- the binding of an accumulator that already holds a value, the last one
  before the loop in the function (else at module level, given the module),
  names another class or a builtin of the wrong kind (`d: dict` appended
  to). The other matches say whether the code confirms the builtin
  (`accumulator_evidence`): only when that binding is the only one in view
  and an annotation, a display or a call to a builtin of the right kind;
- the two writes of a split loop read each other's accumulator, counting what
  inlined locals read;
- a counting `while` loop's bound is a constant other than an int (`while
  i < 2.5` runs three times where range(2.5) raises); for a name bound the
  match assumes an int, and when `xs[i]` becomes the item it assumes that xs
  is a list, tuple or str. Where xs is visibly a dict or set, `xs[i]` looks
  up a key, so the loop keeps its counter (`for i in range(len(xs))`);
- a bare name it reads as a builtin is bound in the function: a call to `len`,
  `str`, `getattr` ..., the `set()`, `dict()` or `list` that starts an
  accumulator, the factory `list` of a `defaultdict(list)`, the `len` in a
  `while` bound, the `range` the claim of a counting `while` loop iterates, a
  `key=len` passed to `sorted`, `min` or `max`, or an output `print(...)`.
  Bound means as a parameter, local, import, loop variable or the function's
  own name (not a method's: a class body's names are not visible in its
  methods); or, when find() is given the module, in an enclosing function, at
  module level, possibly by `import *`, or by code that may bind any name
  while the program runs: exec or eval (a module's too, `builtins.exec`);
  globals(), vars(), locals() at module level, a function's `__globals__`, a
  frame's f_globals, f_locals or f_builtins, or a module's `__dict__`, other
  than read; setattr, delattr, a writing method (`update`, `__setitem__` ...)
  or an assignment on the module object or the builtins module (which
  `print.__self__` is). A `defaultdict` start must be collections.defaultdict
  by the imports (assumed, and listed, when the imports are not given), and
  bound nowhere else as above;
- a part is a slice: `d[a:b] = v` replaces a slice, it sets no key;
- a contract call `m.f(...)` goes through a module name `m` that the function
  binds other than by importing that module, or whose attributes code in the
  function (or, given the module, in the module) sets or deletes (`json.dumps
  = repr`), or, when find() is given the module, that the module binds by
  anything but the import module_bindings() records (an assignment, `def`,
  `class`, a nested or relative import, a `global` rebinding in another
  function) or may bind at run time as above. A module the function imports
  itself (`import json` inside it) is that module, as a module-level import
  would be;
- an expression calls anything but the builtins, string and collection
  methods and library functions below, passes `*` or `**` arguments, or
  contains a lambda, comprehension, `:=`, `await` or `yield`. A call through
  a name the imports bind to a module is a module function, never a string
  or collection method: os.replace or requests.get, which no contract
  covers, is refused. Keyword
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
match lists the calls as its effects. It covers print's `sep=`, `end=` and
`flush=`, `file=` only when the imports make it sys.stdout or sys.stderr
(another file's write() may change what the loop reads), and a logger's
`exc_info=`, `stack_info=`, `stacklevel=` and `extra=`; any other keyword,
and `**`, is refused. A module function is accepted only when
the module's imports bind its name to that standard-library module; without
the imports (a diff snippet), that binding is listed as an assumption.
Contracts are assumptions, not proofs.

Each match lists what the theorem still takes as assumptions, the contracts it
relies on and its effects: the output calls after inlining, as functions of
the item. They say what each line written is, not when or how often it is
written. A break search returns nothing: its meaning says what it leaves in
its variable, which the match names as its result. Anything else is not
matched; find() can report why a loop that fits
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
# A break search (`v = d; for x in xs: if p(x): v = f(x); break`) returns nothing: it leaves its result in v.
BREAK_SEARCH_MEANS = "v equals f(x) for the first x with p(x), else d (v's value before the loop)"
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
CONTRACT_MODULES = {module.split(".")[0] for module, _function in VALUE_CONTRACTS}   # json, re, os, fnmatch, math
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
    "operators": "operators, comparisons, truth tests and hashing in the body behave as on builtin values (no "
                 "overloaded __eq__, __add__, __bool__, __hash__ ... with effects)",
    "attributes": "attribute reads in the body run no code (no properties or __getattr__ with effects)",
    "methods": "the string and collection methods called in the body are the builtin ones",
    "iterable": "iterating xs yields a finite list of items and has no effects",
    "raises": "evaluating the body's expressions raises no exception",
    # The function's own code is checked for reads of what the loop leaves behind (and refused when it reaches a
    # frame: sys._getframe(), a traceback's tb_frame ...); other code that reaches the frame cannot be seen.
    "frames": "no code outside the function reads or changes its local variables through its frame (a tracer, a "
              "debugger, a library that looks up its caller's names): what the loop leaves in its variable and "
              "locals is read only by the function's own code",
    "match_methods": "group, start, end and span are called on re.Match objects",
    "output": "print and logging calls in the body (and in a `finally` that runs after a search returns) write "
              "output, raise nothing and change nothing the loop reads (receivers named logger, log ... are loggers)",
    "keys": "keys are hashable and their __eq__ and __hash__ agree, as for builtin values",
    "existing": "the accumulator holds a builtin list, dict or set (or a number or string, for a fold) before the "
                "loop, and nothing else changes it during the loop (aliasing)",
    "while_bound": "nothing in the while loop's body changes its list or bound: not through another name "
                   "(aliasing), nor by reading a key a defaultdict lacks",
    "alias": "the accumulator is a different object from the iterable and from every object the body reads",
    "group_lists": "the lists the group-by dict holds before the loop are different objects from one another, "
                   "from the iterable and from every object the body reads",
    "pair_alias": "the loop's two accumulators are different objects, and one that held a value before the loop "
                  "is a different object from every object the other's part reads",
    "int_bound": "the while loop's bound is an int (for a float n, `while i < n` counts on where range(n) raises)",
    "sequence": "xs is a list, tuple or str: xs[i] is the i-th item that iterating xs gives",
    "defaultdict": "defaultdict is collections.defaultdict (the imports were not given)",
    # sumLoop_eq is over Int. On floats the loop rounds after every addition, while sum() in Python 3.12+ adds
    # floats with compensated summation: for ten 0.1s the loop gives 0.9999999999999999 and sum() gives 1.0.
    "integers": "the values added are integers (the theorem is over Int; for floats, sum() in Python 3.12+ "
                "rounds differently from the loop, so the two can differ)",
    # find() refuses builtins rebound in the function, and in the module when it is given the module.
    "builtins": "the builtins called in the body (len, str, list ...), and the list a defaultdict makes for a "
                "missing key, are the real ones: not rebound in an enclosing function or in the module, when "
                "find() was not given the module, nor in the builtins module or by other code while the program "
                "runs; and they run no user-defined __len__, __str__, __iter__ ... with effects (the items they "
                "use up of an iterator are checked, not assumed)",
    # find() refuses module names bound in the function, and those the module rebinds when it is given the module.
    "modules": "the module names in contract calls (json, re, os.path ...), and the defaultdict an accumulator "
               "starts from, are the standard-library ones their imports bind: not rebound in an enclosing "
               "function or in the module, when find() was not given the module, and not replaced, nor their "
               "functions, while the program runs",
}


class _Refused(Exception):
    """The loop fits a shape, but its theorem cannot be applied; the message says why."""


def module_bindings(module):
    """Local names that a module's imports bind to modules: {"json": "json", "osp": "os.path"}. The imports are
    those of the module's own scope, also inside `if`, `try`, `with` ... (`try: import os`), not inside functions
    or classes. The last import of a name in the source wins, as when the module runs its top level. A relative
    import (`from . import json`) binds a module of the package, never a standard-library one: it is recorded with
    its dots (".json", ".compat.path")."""
    bound = {}
    for node in _scope_imports(module.body):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.asname:
                    bound[alias.asname] = alias.name
                else:
                    bound[alias.name.split(".")[0]] = alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom):
            prefix = "." * node.level + (f"{node.module}." if node.module else "")
            for alias in node.names:
                if alias.name != "*":
                    bound[alias.asname or alias.name] = prefix + alias.name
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
# Calls and attributes that reach a frame, and so every local of the function it runs: sys._getframe(),
# inspect.currentframe(), a traceback's tb_frame, a tracer or debugger, `capture_locals=` ... (inspect.stack and
# inspect.trace count only through `inspect`, since `stack` and `trace` are common names).
_FRAME_CALLS = {"_getframe", "currentframe", "getouterframes", "getinnerframes", "getargvalues", "_current_frames",
                "settrace", "setprofile", "set_trace", "breakpoint", "post_mortem", "pm"}
_FRAME_ATTRIBUTES = {"f_locals", "f_back", "tb_frame", "gi_frame", "cr_frame", "ag_frame"}
_LOOPS = (ast.For, ast.AsyncFor, ast.While)
_TRIES = (ast.Try, ast.TryStar) if hasattr(ast, "TryStar") else (ast.Try,)
_SCOPES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)


def _bound(targets):
    return {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}


def _frame_access(n):
    """Whether the node reaches a frame, through which code can read every local: a call of sys._getframe,
    inspect.currentframe, inspect.stack ..., a tracer or a debugger, `capture_locals=`, or an attribute such as
    f_locals or tb_frame."""
    if isinstance(n, ast.Attribute):
        return n.attr in _FRAME_ATTRIBUTES
    if not isinstance(n, ast.Call):
        return False
    f = n.func
    name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
    through_inspect = isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and f.value.id == "inspect"
    return (name in _FRAME_CALLS or (through_inspect and name in {"stack", "trace"})
            or any(k.arg == "capture_locals" for k in n.keywords))


def _reads(node, names, skip=frozenset()):
    """The names among `names` that running `node` may read.

    Counts loads, deletes and `name op= ...`, also inside nested functions, lambdas and comprehensions,
    and every name if `node` calls locals(), vars(), dir(), eval() or exec() or reaches a frame
    (_frame_access: sys._getframe(), a tracer ...). Inside a comprehension,
    a lambda, a `for` body, a `with` body or an `except` body, the names they bind first are not counted,
    nor, inside a nested function, its parameters and the names it binds without declaring them `global`
    or `nonlocal` (they are its own). Nodes whose id is in `skip` are left out.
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
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FRAME_READERS) \
                or _frame_access(n):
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
            own = {p.arg for p in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if p}
            if not isinstance(n, ast.Lambda):
                own = _scope_names(n.body, own)[0] - _declared(n.body)
            body = {id(s) for s in (n.body if isinstance(n.body, list) else [n.body])}
            for child in ast.iter_child_nodes(n):
                visit(child, hidden | own if id(child) in body else hidden)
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


def _declared(statements):
    """The names one scope declares `global` or `nonlocal` (not those of the scopes nested in it)."""
    found, stack = set(), list(statements)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.Global, ast.Nonlocal)):
            found.update(n.names)
        elif not isinstance(n, _SCOPES):
            stack.extend(ast.iter_child_nodes(n))
    return found


def _assigned(statement):
    """The names a plain assignment binds, whatever its value gives: `a = ...`, `a, b = ...`, `a: T = ...`."""
    if isinstance(statement, ast.Assign):
        return _bound(statement.targets)
    if isinstance(statement, ast.AnnAssign) and statement.value is not None:
        return _bound([statement.target])
    return set()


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


def _leaves(statements):
    """Whether running `statements` may break or continue a loop around them (not one inside them)."""
    def visit(node):
        if isinstance(node, (ast.Break, ast.Continue)):
            return True
        if isinstance(node, _SCOPES):
            return False
        if isinstance(node, _LOOPS):   # a `break` or `continue` in its body is its own
            return any(visit(s) for s in node.orelse)
        return any(visit(child) for child in ast.iter_child_nodes(node))
    return any(visit(statement) for statement in statements)


def _read_after(function, loop, names):
    """The names among `names` that code running after `loop` may read while they hold the loop's values.

    This over-approximates and never under-counts: it takes every nested function, lambda and generator
    expression in the function (they may run later); the loop's `else`; the rest of each enclosing block
    up to a `return`; what of each enclosing `try` may run after the part that holds the loop (from its
    body, the handlers, `else` and `finally`; from a handler or the `else`, the `finally`); and the whole
    of each enclosing loop, whose next iteration runs again. A later `for`, `with` or comprehension that
    binds a name first does not count as reading it, nor does a later statement of the same block once a
    plain assignment there has bound the name again.

    A `return` after the loop ends the search only where nothing can go on past it: a `break` or `continue`
    before it goes on in or after the enclosing loop; an enclosing `try` with handlers may catch what the code
    after the loop raises, and one whose `finally` may return, raise, break or continue replaces the `return`;
    an enclosing `with` may suppress an exception. In each case the code after that statement may run, and the
    search goes on there.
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
    ended = bool(loop.orelse) and isinstance(loop.orelse[-1], ast.Return) and not any(
        isinstance(n, ast.Break) for n in _own(loop.body))
    leaves = False   # whether the code after the loop, up to the `return` that ended it, may break or continue
    for depth in range(len(path) - 1, -1, -1):
        block, index = path[depth]
        statement = block[index]
        if statement is not loop:
            inner = path[depth + 1][0]   # the part of `statement` that holds the loop
            if isinstance(statement, _TRIES):
                after = (statement.handlers + statement.orelse + statement.finalbody if inner is statement.body
                         else [] if inner is statement.finalbody else statement.finalbody)
                for part in after:
                    found |= _reads(part, names)
                if (inner is statement.body and statement.handlers) or _jumps(statement.finalbody):
                    ended = False
            elif isinstance(statement, (ast.With, ast.AsyncWith)):
                ended = False
            elif isinstance(statement, _LOOPS) and inner is statement.body:
                ended = ended and not leaves
                if not ended:
                    # The loop itself runs again too: a `while` loop's test, or a `for` loop's target, then its body
                    # (not a `for` loop's iterable, evaluated once before the loop), and its `else`. A lowered
                    # `while` loop's test reads its counter only after the `i = 0` right before it has set it again.
                    skip = frozenset([id(s) for s in loop.body]
                                     + ([id(loop.test)] if isinstance(loop, ast.While) else []))
                    head = statement.test if isinstance(statement, ast.While) else statement.target
                    for part in [head] + statement.body + statement.orelse:
                        found |= _reads(part, names, skip=skip)
                leaves = False   # what broke or continued so far broke or continued this loop
        if not ended:
            unbound = set(names)   # in this block, a plain assignment ends the loop's value
            for later in block[index + 1:]:
                found |= _reads(later, unbound)
                leaves = leaves or _leaves([later])
                if isinstance(later, ast.Return):
                    ended = True
                    break
                unbound -= _assigned(later)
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
        # Operators, comparisons, truth tests (`a if c else b`) and hashing (a set display, a dict display's keys).
        if isinstance(n, (ast.BinOp, ast.Compare, ast.UnaryOp, ast.BoolOp, ast.Subscript, ast.JoinedStr, ast.IfExp)) \
                or (isinstance(n, ast.Set) and n.elts) or (isinstance(n, ast.Dict) and n.keys):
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
        module, assumed, problem = names.module_of(f.value)
        if module and (module, f.attr) in VALUE_CONTRACTS:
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
        # A receiver the imports bind to a module (or, without the imports, named like a module a contract covers,
        # as contracts take it to be) makes this a module function: never a string or collection method. So does
        # a name the function binds to a module (`o = os`). A name the function binds otherwise is its own value.
        head = f.value
        while isinstance(head, ast.Attribute):
            head = head.value
        if isinstance(head, ast.Name) and head.id in names.aliases:
            raise _Refused(f"`{_short(f)}` may be a module function: {names.aliases[head.id]} binds `{head.id}` to a "
                           "module, and no library function the recognizer models is called through it")
        own = isinstance(head, ast.Name) and head.id in names.local and head.id not in names.function_imports
        if module and not own and (not assumed or module.split(".")[0] in CONTRACT_MODULES):
            raise _Refused(f"`{_short(f)}` is the module function {module}.{f.attr}, which is not one of the library "
                           "functions the recognizer models")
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


def _scope_names(statements, params=(), imports=True):
    """The names one scope binds, and whether it has `from ... import *`.

    Counts assignments, deletions, `for`/`with`/`except`/`match` targets, imports (unless `imports` is
    False), `def` and `class` names, `global` and `nonlocal` names, and `:=` inside comprehensions; not
    names that only nested functions, lambdas, classes or comprehensions bind for themselves.
    """
    names, star, stack = set(params), False, list(statements)
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            names.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)) and imports:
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


NAMESPACE_READS = {"get", "keys", "values", "items", "copy"}   # methods of globals() that only read it


MODULE_OBJECTS = {"__name__", "__builtins__", "builtins", "__import__", "import_module"}
# Attributes that hold a namespace dict: a function's globals, a frame's globals, locals (the module's, in a frame
# that runs the module) or builtins.
NAMESPACE_ATTRIBUTES = {"__globals__", "f_globals", "f_locals", "f_builtins"}
# Methods through which code may write a namespace dict or a module object (a module's exec and eval run code).
NAMESPACE_WRITES = {"update", "setdefault", "pop", "popitem", "clear", "__setitem__", "__delitem__", "__setattr__",
                    "__delattr__", "__ior__", "exec", "eval"}


def _module_object(node, aliases=frozenset(), sys_names=frozenset({"sys"})):
    """Whether an expression may be a module object: it mentions `sys.modules` (`sys` being any name in
    `sys_names`), `__name__`, the builtins module, `__import__` or import_module, the text "builtins", a
    `__self__` (a builtin function's is the builtins module: `print.__self__`), or a name in `aliases` (what an
    import binds to the builtins module, sys.modules or import_module)."""
    return any((isinstance(m, ast.Attribute) and (m.attr in {"import_module", "__self__"} or m.attr == "modules"
                                                  and isinstance(m.value, ast.Name) and m.value.id in sys_names))
               or (isinstance(m, ast.Name) and m.id in MODULE_OBJECTS | aliases)
               or (isinstance(m, ast.Constant) and m.value == "builtins") for m in ast.walk(node))


def _module_level(module):
    """The ids of the nodes that run in the module's own namespace: not in the body of a function, lambda or class."""
    found, stack = set(), list(module.body)
    while stack:
        n = stack.pop()
        found.add(id(n))
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            body = {id(s) for s in n.body}   # decorators, defaults and bases run in the module; the body does not
            stack.extend(c for c in ast.iter_child_nodes(n) if id(c) not in body)
        elif isinstance(n, ast.Lambda):
            stack.append(n.args)
        else:
            stack.extend(ast.iter_child_nodes(n))
    return found


def _namespace_writer(module):
    """Code in the module that may bind any name of its namespace, or a builtin, at run time, as text; or None:
    `exec(...)` and `eval(...)`, also as a module's (`builtins.exec(...)`); a namespace dict unless only read
    (`globals()[k]`, `k in globals()`, `globals().get(k)` ...): globals(), vars(), locals() at module level, a
    function's `__globals__`, a frame's f_globals, f_locals or f_builtins, a module object's `__dict__`; setattr,
    delattr, vars, `__setattr__` or `__delattr__` on what may be a module object (`sys.modules[...]`, the builtins
    module under any name an import gives it, `print.__self__`), a method of one that writes (`update`, `pop`,
    `__setitem__` ...), and an assignment to one of its attributes or items. A name `from builtins import exec as
    run` binds counts as that builtin."""
    parents = {child: n for n in ast.walk(module) for child in ast.iter_child_nodes(n)}
    imports = [(n, a) for n in ast.walk(module) if isinstance(n, (ast.Import, ast.ImportFrom)) for a in n.names]
    aliases = frozenset(a.asname or a.name for n, a in imports
                        if (isinstance(n, ast.Import) and a.name == "builtins")
                        or (isinstance(n, ast.ImportFrom) and (n.module, a.name) in {("sys", "modules"),
                                                                                    ("importlib", "import_module")}))
    sys_names = frozenset({"sys"} | {a.asname for n, a in imports if isinstance(n, ast.Import) and a.name == "sys" and a.asname})
    renamed = {a.asname or a.name: a.name for n, a in imports
               if isinstance(n, ast.ImportFrom) and n.module == "builtins"}
    level = _module_level(module)

    def only_read(node):
        parent = parents.get(node)
        if isinstance(parent, ast.Subscript) and parent.value is node:
            return isinstance(parent.ctx, ast.Load)
        if isinstance(parent, ast.Compare) and node in parent.comparators:
            return all(isinstance(op, (ast.In, ast.NotIn)) for op in parent.ops)
        return (isinstance(parent, ast.Attribute) and parent.attr in NAMESPACE_READS
                and isinstance(parents.get(parent), ast.Call) and parents[parent].func is parent)

    def called(n):   # the name a call calls: the builtin a `from builtins import` alias stands for, or a method's
        f = n.func
        return renamed.get(f.id, f.id) if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None

    for n in ast.walk(module):
        if isinstance(n, (ast.Attribute, ast.Subscript)) and not isinstance(n.ctx, ast.Load) and _module_object(
                n.value, aliases, sys_names):
            return f"`{_short(n)}`"
        if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Load) and (n.attr in NAMESPACE_ATTRIBUTES or (
                n.attr == "__dict__" and _module_object(n.value, aliases, sys_names))) and not only_read(n):
            return f"`{_short(n)}`"
        if not isinstance(n, ast.Call):
            continue
        name, by_name = called(n), isinstance(n.func, ast.Name)
        if by_name and name in {"exec", "eval"}:
            return f"`{name}(...)`"
        if by_name and (name == "globals" or (name == "vars" and not n.args) or (name == "locals" and id(n) in level)) \
                and not only_read(n):
            return f"`{name}()`"
        if name in {"setattr", "delattr", "vars", "__setattr__", "__delattr__"} and n.args and _module_object(
                n.args[0], aliases, sys_names):
            return f"`{_short(n)}`"
        if not by_name and name in NAMESPACE_WRITES and _module_object(n.func.value, aliases, sys_names):
            return f"`{_short(n)}`"
    return None


def _patched(node):
    """{name: the code} for each name whose attributes code in `node` sets or deletes (`json.dumps = repr`,
    `setattr(os.path, 'join', f)`, `del re.match`): through a module name, that replaces a module function."""
    found = {}
    for n in ast.walk(node):
        target = None
        if isinstance(n, ast.Attribute) and not isinstance(n.ctx, ast.Load):
            target = n.value
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in {"setattr", "delattr"} and n.args:
            target = n.args[0]
        while isinstance(target, ast.Attribute):
            target = target.value
        if isinstance(target, ast.Name):
            text = _short(n) if isinstance(n, ast.Call) else f"{_short(n)} = ..." if isinstance(n.ctx, ast.Store) \
                else f"del {_short(n)}"
            found.setdefault(target.id, text)
    return found


_module_patched = functools.lru_cache(maxsize=4)(_patched)


@functools.lru_cache(maxsize=4)
def _module_scope(module):
    """What a module binds: (every name, whether it has `import *`, the names bound other than by the top-level
    imports module_bindings() records, a call that may bind any name at run time or None). A `global`
    declaration anywhere counts as binding its names."""
    names, star = _scope_names(module.body)
    rebinders = {name for n in ast.walk(module) if isinstance(n, ast.Global) for name in n.names}
    others = [s for s in module.body if not isinstance(s, (ast.Import, ast.ImportFrom))]
    return (frozenset(names | rebinders), star, frozenset(_scope_names(others)[0] | rebinders),
            _namespace_writer(module))


def _scope_imports(statements):
    """The import statements of one scope, in order (not those of the scopes nested in it)."""
    found = []
    for statement in statements:
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            found.append(statement)
        elif not isinstance(statement, _SCOPES):
            for inner in _sub_blocks(statement):
                found += _scope_imports(inner)
    return found


@functools.lru_cache(maxsize=4)
def _enclosing_functions(module):
    """{key: (the function or lambda, the functions around it, outermost first)} for each function and lambda in
    `module`, keyed both by the node's id and by its kind and position (_position: the same node of the same
    source parsed again). The functions around one are the scopes whose names its body sees besides its own and
    the module's (a class body's names are not visible in the functions inside it)."""
    found, stack = {}, [(module, ())]
    while stack:
        node, around = stack.pop()
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                found[id(child)] = found[_position(child)] = (child, around)
                stack.append((child, around + (child,)))
            else:
                stack.append((child, around))
    return found


def _position(node):
    """A function's or lambda's kind, name and span in its source."""
    return (type(node).__name__, getattr(node, "name", None), getattr(node, "lineno", None),
            getattr(node, "col_offset", None), getattr(node, "end_lineno", None), getattr(node, "end_col_offset", None))


class _Names:
    """What the bare names a loop body calls may mean inside one function; find() makes one per function.

    `rebound` maps each name in BUILTIN_NAMES that may not be the builtin to the reason; `bindings` maps
    names to the modules the module's imports bind them to (None: imports unknown); `imported` maps each
    name the function binds only by imports, all of one module, to that module; `enclosing` holds the names
    an enclosing function binds (known only given the module); module_of() says which module a call's
    receiver names, and why it may not be that module.
    """

    def __init__(self, function, bindings, module):
        a = function.args
        params = [p.arg for p in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if p]
        names, _star = _scope_names(function.body, params)
        # The function's own name: bound where the function is defined, which its body sees for a top-level or
        # nested function, but not for a method: a class body's names are not visible in its methods. Without
        # the module there is no telling which this is.
        # Given the module, the function is found in it (the node itself, or the same function of the same source
        # parsed again): the functions around it are then in view, and whether it is a method.
        held = function, ()
        if module is not None:
            functions = _enclosing_functions(module)
            held = functions.get(id(function)) or functions.get(_position(function))
            if held is None:
                raise ValueError(f"the module given to find() does not hold the function `{function.name}` "
                                 f"(line {getattr(function, 'lineno', '?')})")
        method = module is not None and any(isinstance(c, ast.ClassDef) and any(s is held[0] for s in c.body)
                                            for c in ast.walk(module))
        self.local = names | (set() if method else {function.name})
        self.bindings = module_bindings(module) if bindings is None and module is not None else bindings
        self.rebound = {n: f"`{n}` is bound in this function" for n in sorted(self.local & BUILTIN_NAMES)}
        # Given the module, the functions around this one are in view: a name one of them binds (a parameter, a
        # local, an import ...) is what this function sees under that name, not the module's or the builtin.
        outers = held[1]
        self.enclosing = set()
        for outer in outers:
            b = outer.args
            own = {p.arg for p in b.posonlyargs + b.args + b.kwonlyargs + [b.vararg, b.kwarg] if p}
            self.enclosing |= own if isinstance(outer, ast.Lambda) else _scope_names(outer.body, own)[0]
        self.enclosing -= self.local
        for n in sorted(self.enclosing & BUILTIN_NAMES):
            self.rebound[n] = f"`{n}` is bound in an enclosing function"
        modules = {}
        for statement in _scope_imports(function.body):
            for name, bound in module_bindings(ast.Module(body=[statement], type_ignores=[])).items():
                modules.setdefault(name, set()).add(bound)
        others = _scope_names(function.body, params, imports=False)[0] | (self.local - names)
        self.imported = {name: bound.pop() for name, bound in modules.items() if len(bound) == 1 and name not in others}
        self.function_imports = set(modules)
        # Names the function binds to a module by an assignment or a parameter's default (`o = os`, `p = os.path`,
        # `m = sys.modules[k]`, `m = importlib.import_module(k)`): a call through one is a module function.
        self.aliases = {}
        defaults = list(zip(reversed(a.posonlyargs + a.args), reversed(a.defaults)))
        defaults += [(p, d) for p, d in zip(a.kwonlyargs, a.kw_defaults) if d is not None]
        # So do the names an enclosing function binds by importing or assigning a module (given the module).
        for outer in outers:
            for statement in _scope_imports([] if isinstance(outer, ast.Lambda) else outer.body):
                for name in module_bindings(ast.Module(body=[statement], type_ignores=[])):
                    if name in self.enclosing:
                        self.aliases.setdefault(name, f"`{_short(statement)}` in an enclosing function")
        assignments = [n for scope in (function,) + tuple(outers) for n in ast.walk(scope)
                       if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None]
        while True:
            known = len(self.aliases)
            for parameter, default in defaults:
                if self._names_module(default):
                    self.aliases.setdefault(parameter.arg, f"the default `{parameter.arg}={_short(default)}`")
            for n in assignments:
                if self._names_module(n.value):
                    for name in _bound(n.targets if isinstance(n, ast.Assign) else [n.target]):
                        self.aliases.setdefault(name, f"`{_short(n)}`")
            if len(self.aliases) == known:
                break
        self.star, self.module_names, self.writer, self.module = False, frozenset(), None, module
        self.patched = _module_patched(module) if module is not None else _patched(function)
        if module is not None:
            names, self.star, self.module_names, self.writer = _module_scope(module)
            for n in sorted(names & BUILTIN_NAMES):
                self.rebound.setdefault(n, f"`{n}` is bound in the module")
            for n in sorted(BUILTIN_NAMES if self.star else ()):
                self.rebound.setdefault(n, f"the module's `from ... import *` may bind `{n}`")
            for n in sorted(BUILTIN_NAMES if self.writer else ()):
                self.rebound.setdefault(n, f"the module's {self.writer} may bind `{n}`")

    def _names_module(self, value):
        """Whether the value `value` may be a module object: a name or attribute chain the imports bind to a module
        (by the function's own imports, the module's, or, without those, a name a contract's module has), the
        builtins module, sys.modules[...], a call of __import__ or import_module, or a name already found to be
        one."""
        if isinstance(value, ast.Call):
            f = value.func
            return (isinstance(f, ast.Name) and f.id in {"__import__", "import_module"}) or (
                isinstance(f, ast.Attribute) and f.attr == "import_module")
        if isinstance(value, ast.Subscript):
            return _module_object(value.value)
        head = value
        while isinstance(head, ast.Attribute):
            head = head.value
        if not isinstance(head, ast.Name):
            return False
        if head.id in self.function_imports or head.id in self.aliases or head.id in {"builtins", "__builtins__"}:
            return True
        module, assumed = _module_of(value, self.bindings)
        return bool(module) and head.id not in self.local and (not assumed or head.id in CONTRACT_MODULES)

    def _patch(self, name):
        """Why code that sets or deletes an attribute of `name` may have replaced a module function, or None."""
        if name in self.patched:
            return f"`{self.patched[name]}` sets or deletes an attribute of `{name}`: it may replace the function a contract describes"
        return None

    def module_name(self, name):
        """Why the module name `name` may not be the module its import binds here, or None."""
        if name in self.local:
            return f"`{name}` is bound in this function"
        if name in self.enclosing:
            return f"`{name}` is bound in an enclosing function"
        if self.star:
            return f"the module's `from ... import *` may bind `{name}`"
        if self.writer:
            return f"the module's {self.writer} may bind `{name}`"
        if name in self.module_names:
            return f"the module binds `{name}` by more than its import"
        return self._patch(name)

    def module_of(self, node):
        """(the dotted module the receiver `node` names, whether that was assumed, why it may not be that module
        or None). A name the function imports itself names what it imports there."""
        head = node
        while isinstance(head, ast.Attribute):
            head = head.value
        if isinstance(head, ast.Name) and head.id in self.imported:
            return _module_of(node, {head.id: self.imported[head.id]})[0], False, self._patch(head.id)
        module, assumed = _module_of(node, self.bindings)
        return module, assumed, (self.module_name(head.id) if module else None)


def _plain(node):
    """A name, or a constant (a negative number included): copying it does not repeat any work."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)) and isinstance(node.operand, ast.Constant):
        node = node.operand
    return isinstance(node, (ast.Name, ast.Constant))


def _inert(node):
    """Evaluating `node` reads no object's state: a name, a constant, or a list or tuple display of these."""
    return _plain(node) or (isinstance(node, (ast.List, ast.Tuple)) and all(_inert(e) for e in node.elts))


# Under the listed assumptions evaluating a body expression changes no state, with two exceptions they leave open:
# a subscript read inserts the missing key into a collections.defaultdict (so do `%` formatting by key and
# str.format with an index in a field), and an `in` test or a builtin that iterates its argument uses up an
# iterator (list(), sorted(), sum() ...; min() and max() with one argument; str.join).
_ITERATING = {"list", "tuple", "set", "frozenset", "dict", "sorted", "sum", "any", "all"}
_NEW_VALUES = {"range", "sorted", "list", "tuple", "set", "frozenset", "dict", "str", "repr", "len", "abs", "int",
               "float", "bool", "ord", "chr", "round", "isinstance", "hasattr"}


def _new_value(node):
    """A display, a constant or a call that returns a new value, never an iterator or a defaultdict: `in`, a
    subscript and iterating it change nothing."""
    if isinstance(node, (ast.Constant, ast.JoinedStr, ast.List, ast.Tuple, ast.Set, ast.Dict)):
        return True
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _new_value(node.left) and _new_value(node.right)
    if isinstance(node, ast.IfExp):
        return _new_value(node.body) and _new_value(node.orelse)
    return isinstance(node, ast.Call) and (
        (isinstance(node.func, ast.Name) and node.func.id in _NEW_VALUES)
        or (isinstance(node.func, ast.Attribute) and node.func.attr in PURE_METHODS - {"get"}))


def _formats_by_key(node):
    """Whether `node`, the format of a `%` operation, may name a mapping key: `"%(name)s"`, or a format not
    written out."""
    if not isinstance(node, ast.Constant):
        return True
    return isinstance(node.value, str) and "%(" in node.value or isinstance(node.value, bytes) and b"%(" in node.value


def _changes(node, plain=frozenset(), names=None):
    """[(node, why)] for each place in `node` that may change state though the listed assumptions hold. The names
    in `plain` hold values whose items a read does not insert and that iterating does not use up: the loop's
    accumulators (their writes are what the theorem describes) and a list the match assumes is a sequence.
    `names` (_Names), when given, tells a module's `join` (os.path.join, whose arguments are paths) from the
    string method called unbound (`str.join(sep, it)`)."""
    known = lambda n: _new_value(n) or (isinstance(n, ast.Name) and n.id in plain)   # noqa: E731
    found = []
    for n in ast.walk(node):
        if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Load) and not known(n.value):
            found.append((n, "a subscript read inserts a missing key into a defaultdict"))
        elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mod) and _formats_by_key(n.left) and not known(n.right):
            found.append((n, "`%` formatting by key reads a mapping, which inserts a missing key into a defaultdict"))
        elif isinstance(n, ast.Compare) and any(isinstance(op, (ast.In, ast.NotIn)) and not known(right)
                                                for op, right in zip(n.ops, n.comparators)):
            found.append((n, "`in` uses up an iterator as far as the value it finds"))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.args and not known(n.args[0]) and (
                n.func.id in _ITERATING or (n.func.id in {"min", "max"} and len(n.args) == 1)):
            found.append((n, f"{n.func.id}() uses up an iterator"))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "join" \
                and not all(known(a) for a in n.args) and not _path_join(n, names):   # `str.join(sep, it)` too
            found.append((n, "join() uses up an iterator"))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "format" and not (
                isinstance(n.func.value, ast.Constant) and isinstance(n.func.value.value, str)
                and "[" not in n.func.value.value) and not all(known(a) for a in n.args + [k.value for k in n.keywords]):
            found.append((n, "a format field `{0[key]}` reads a mapping, which inserts a missing key into a defaultdict"))
    return found


def _path_join(call, names):
    """Whether `call` is os.path.join(a, b, ...), whose arguments are path strings, not str.join called unbound
    (`str.join(sep, it)`, which uses up `it`): it takes two arguments or more and its receiver names a module
    whose join has a contract."""
    return len(call.args) > 1 and names is not None and (names.module_of(call.func.value)[0], "join") in VALUE_CONTRACTS


_OPERATORS = (ast.expr_context, ast.operator, ast.unaryop, ast.cmpop, ast.boolop)


def _evaluation(node, conditional=False):
    """(node, conditional) for each expression node of a statement or expression, in the order Python evaluates
    them, each after its operands; an `if` statement comes as itself, its truth test, after its test.
    `conditional` marks what may not run: an `if` statement's branches, the later operands of `and` and `or`, the
    branches of `a if c else b` and the later links of a comparison chain."""
    if isinstance(node, ast.If):
        yield from _evaluation(node.test, conditional)
        yield node, conditional
        for statement in node.body + node.orelse:
            yield from _evaluation(statement, True)
        return
    if isinstance(node, (ast.Assign, ast.AnnAssign)):   # the value first, then the targets
        if node.value is not None:
            yield from _evaluation(node.value, conditional)
        for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
            yield from _evaluation(target, conditional)
        return
    if isinstance(node, ast.AugAssign):   # the target is read first
        yield from _evaluation(node.target, conditional)
        yield from _evaluation(node.value, conditional)
        yield node, conditional
        return
    if isinstance(node, ast.stmt):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.expr):
                yield from _evaluation(child, conditional)
        for statement in [s for field in ("body", "orelse", "finalbody") for s in getattr(node, field, None) or []]:
            yield from _evaluation(statement, True)
        return
    if isinstance(node, ast.BoolOp):
        for k, value in enumerate(node.values):
            yield from _evaluation(value, conditional or k > 0)
    elif isinstance(node, ast.IfExp):
        yield from _evaluation(node.test, conditional)
        yield from _evaluation(node.body, True)
        yield from _evaluation(node.orelse, True)
    elif isinstance(node, ast.Compare):
        yield from _evaluation(node.left, conditional)
        for k, right in enumerate(node.comparators):
            yield from _evaluation(right, conditional or k > 0)
    elif isinstance(node, ast.Dict):
        for key, value in zip(node.keys, node.values):
            if key is not None:
                yield from _evaluation(key, conditional)
            yield from _evaluation(value, conditional)
    elif not isinstance(node, (ast.Lambda,) + _COMPREHENSIONS):   # the gate refuses these in a body
        for child in ast.iter_child_nodes(node):
            if not isinstance(child, _OPERATORS):
                yield from _evaluation(child, conditional)
    yield node, conditional


def _inert_step(node, accumulators):
    """Whether one evaluation step reads no object's state: a name, a constant, building a display, or a step of
    the write itself (looking up an accumulator's method, item or setdefault)."""
    if isinstance(node, (ast.Name, ast.Constant, ast.List, ast.Tuple, ast.Set, ast.Dict, ast.keyword, ast.Slice)):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)) and isinstance(node.operand, ast.Constant):
        return True
    return isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)) and _root(node) in accumulators


def _read_in_place(statements, index, name, accumulators):
    """Whether the loop, after statements[index] sets the local `name`, takes only inert steps (_inert_step)
    before it first reads `name`, and reads it there whatever the tests before it give: the value inlined there
    is evaluated where the loop evaluates it."""
    for statement in statements[index + 1:]:
        for node, conditional in _evaluation(statement):
            if isinstance(node, ast.Name) and node.id == name and isinstance(node.ctx, ast.Load):
                return not conditional
            if not _inert_step(node, accumulators):
                return False
    return True


def _jumps(statements):
    """Whether running `statements` may return, raise, or break or continue a loop around them."""
    def visit(node, in_loop):
        if isinstance(node, (ast.Return, ast.Raise)) or (isinstance(node, (ast.Break, ast.Continue)) and not in_loop):
            return True
        if isinstance(node, _SCOPES):
            return False
        if isinstance(node, _LOOPS):
            return any(visit(s, True) for s in node.body) or any(visit(s, in_loop) for s in node.orelse)
        return any(visit(child, in_loop) for child in ast.iter_child_nodes(node))
    return any(visit(statement, False) for statement in statements)


def _tagged(node, tag):
    """The copies of one local that inlining put into `node` (each carries the local's tag)."""
    return [n for n in ast.walk(node) if tag in getattr(n, "_tq_locals", ())]


def _tested_path(node, parents):
    """(the nodes from `node` up to where its value is only tested, True), when it flows only into a truth test
    (`not`, the test of `a if c else b`), a comparison or formatted text; else (the nodes up to the root, False)."""
    path = [node]
    while True:
        parent = parents.get(id(node))
        if parent is None:
            return path, False
        path.append(parent)
        if isinstance(parent, (ast.Compare, ast.FormattedValue)) or (
                isinstance(parent, ast.UnaryOp) and isinstance(parent.op, ast.Not)) or (
                isinstance(parent, ast.IfExp) and parent.test is node):
            return path, True
        node = parent


def _copies_harmless(tag, parts, outputs):
    """Whether evaluating a local's value once for each of its copies gives what the loop's one evaluation gives,
    when nothing the loop evaluates changes state: every copy but one is only tested, and no two copies meet in
    one operation (where two copies of a list holding NaN, say, would compare unequal). `parts` holds (expression,
    whether its value is only tested); copies in output statements count as kept."""
    kept, met = 0, set()
    for root, tested_root in parts:
        parents = {id(child): n for n in ast.walk(root) for child in ast.iter_child_nodes(n)}
        for copied in _tagged(root, tag):
            path, tested = _tested_path(copied, parents)
            kept += not (tested or tested_root)
            ids = {id(n) for n in path}
            if ids & met:
                return False
            met |= ids
    return kept + sum(len(_tagged(call, tag)) for call in outputs) <= 1


def _immutable(node):
    """A literal whose value cannot be changed in place: a constant, an f-string, or a tuple or arithmetic of those."""
    if isinstance(node, (ast.Constant, ast.JoinedStr)):
        return True
    if isinstance(node, ast.UnaryOp):
        return _immutable(node.operand)
    if isinstance(node, ast.BinOp):
        return _immutable(node.left) and _immutable(node.right)
    return isinstance(node, ast.Tuple) and all(_immutable(e) for e in node.elts)


# Builtins that return a number, string, bool, tuple or frozenset (not abs() or round(): __abs__ may return anything).
_IMMUTABLE_CALLS = {"str", "repr", "int", "float", "bool", "len", "ord", "chr", "isinstance", "hasattr", "tuple",
                    "frozenset"}


def _stays_immutable(value, acc):
    """Whether `value` is a new value with no in-place operators (a number, string, bytes, tuple or frozenset)
    whenever `acc` holds one, under builtin operators: never an object another name may hold (`acc or x` may be
    x), and never a list (`2 * x` is one when x is a list)."""
    if isinstance(value, ast.Name):
        return value.id == acc
    if isinstance(value, (ast.Constant, ast.JoinedStr, ast.Compare, ast.Tuple)):
        return True
    if isinstance(value, ast.UnaryOp):
        return isinstance(value.op, ast.Not) or _stays_immutable(value.operand, acc)
    if isinstance(value, ast.BinOp):   # an immutable left side gives an immutable value or raises, except for `*`
        return _stays_immutable(value.left, acc) and (not isinstance(value.op, ast.Mult)
                                                      or _stays_immutable(value.right, acc))
    if isinstance(value, ast.BoolOp):
        return all(_stays_immutable(v, acc) for v in value.values)
    if isinstance(value, ast.IfExp):
        return _stays_immutable(value.body, acc) and _stays_immutable(value.orelse, acc)
    return isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in _IMMUTABLE_CALLS


def _unsafe_binding(statements, acc):
    """The first binding of `acc` in `statements` after which it may hold a value with in-place operators, or an
    object another name may hold, though it held an immutable value before (_stays_immutable); None if there is
    none. `acc *= e` counts unless e is a new immutable value (`acc * [x]` is a list), and any binding but a plain
    or augmented assignment to `acc` alone counts."""
    plain = set()
    for n in (n for s in statements for n in ast.walk(s)):
        if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == acc:
            plain.add(id(n.target))
            if isinstance(n.op, ast.Mult) and not _stays_immutable(n.value, None):
                return n
        elif isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if acc not in _bound(targets):
                continue
            if not (len(targets) == 1 and isinstance(targets[0], ast.Name) and _stays_immutable(n.value, acc)):
                return n
            plain.add(id(targets[0]))
    for n in (n for s in statements for n in ast.walk(s)):
        if _binds(n, acc) and id(n) not in plain:   # `for acc in`, `with ... as acc`, `del acc`, `except E as acc` ...
            return n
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
    """Replace each name in `lets` with a copy of its value; with `tags`, mark each copy with its local's tag
    (_tagged finds them)."""
    def __init__(self, lets, tags=None):
        self.lets, self.tags = lets, tags

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load) and node.id in self.lets:
            copied = copy.deepcopy(self.lets[node.id])
            if self.tags is not None:
                copied._tq_locals = getattr(copied, "_tq_locals", frozenset()) | {self.tags[node.id]}
            return copied
        return node


def _stored(statement):
    return {n.id for n in ast.walk(statement) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {
        n.func.value.id for n in ast.walk(statement) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
        and isinstance(n.func.value, ast.Name) and n.func.attr in MUTATING_METHODS}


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


def _fold_branches(statement, last):
    """An if/elif/else whose branches each write the same accumulator once becomes one write.

    Appends become `acc.append(a if p else b)`, or a flat `acc.extend([a] if p else [])` when some
    branch writes nothing; updates become `acc = (g1 if p else g2)` with `acc` for a silent branch;
    stores to the same `d[k]` become `d[k] = (v1 if p else v2)`. A branch of only `pass` writes
    nothing, and so does one of only `continue` when the statement is the `last` of the body (before
    anything else, `continue` would skip what follows). Anything else is returned unchanged.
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
        if not body or all(isinstance(b, ast.Pass) or (last and isinstance(b, ast.Continue)) for b in body):
            writes.append((test, None))
        elif len(body) == 1 and _write_kind(body[0]) is not None:
            writes.append((test, _write_kind(body[0])))
        else:
            return statement
    kinds = {(w[0], w[1]) for _, w in writes if w is not None}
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


def _merge_updates(writes, repeated, merged=None):
    """Two or more updates of one name (`s += a; s = s * 2`) as one `s = (s + a) * 2`, or None.

    The merged expression evaluates each step where the next one reads the name, not before it: the order
    of Python's operations is kept only when that read comes first (the gate checks it where the order can
    matter). Each later step goes in `merged` as (its value, the name, what the steps before it computed). A
    step that reads the name more than once would evaluate the steps before it as often: each such step is
    noted in `repeated` as (step, expression, times).
    """
    kinds = [_write_kind(w) for w in writes]
    if len(writes) < 2 or any(k is None or k[0] != "update" for k in kinds) or len({k[1] for k in kinds}) != 1:
        return None
    acc, expression = kinds[0][1], kinds[0][2]
    for write, kind in zip(writes[1:], kinds[1:]):
        times = sum(isinstance(n, ast.Name) and n.id == acc and isinstance(n.ctx, ast.Load) for n in ast.walk(kind[2]))
        if times > 1 and not _plain(expression):
            repeated.append((f"`{_short(write)}` reads `{acc}` {times} times: merged with the update before it, it",
                             expression, times))
        if merged is not None:
            merged.append((kind[2], acc, expression))
        expression = _Inline({acc: expression}).visit(copy.deepcopy(kind[2]))
    return ast.Assign(targets=[ast.Name(id=acc, ctx=ast.Store())], value=expression, lineno=writes[0].lineno)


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


def _merge_appends(writes):
    """Two or more appends or extends to one list (each perhaps under an `if`) as one `acc.extend(...)`, or None."""
    pieces = [_append_piece(w) for w in writes]
    if len(writes) < 2 or None in pieces or len({acc for acc, _piece in pieces}) != 1:
        return None
    expression = pieces[0][1]
    for _acc, piece in pieces[1:]:
        expression = ast.BinOp(left=expression, op=ast.Add(), right=piece)
    return ast.Expr(value=ast.Call(func=ast.Attribute(value=ast.Name(id=pieces[0][0], ctx=ast.Load()), attr="extend",
                                                      ctx=ast.Load()), args=[expression], keywords=[]))


def _folded_group(guard, append):
    """`if k not in d: d[k] = []` then `d[k].append(v)` as one `d.setdefault(k, []).append(v)`, or None."""
    if not (isinstance(guard, ast.If) and not guard.orelse and len(guard.body) == 1
            and isinstance(guard.test, ast.Compare) and len(guard.test.ops) == 1
            and isinstance(guard.test.ops[0], ast.NotIn) and isinstance(guard.test.comparators[0], ast.Name)):
        return None
    d, key = guard.test.comparators[0].id, guard.test.left
    init = guard.body[0]
    if not (isinstance(init, ast.Assign) and len(init.targets) == 1 and isinstance(init.targets[0], ast.Subscript)
            and isinstance(init.targets[0].value, ast.Name) and init.targets[0].value.id == d
            and ast.dump(init.targets[0].slice) == ast.dump(key) and isinstance(init.value, ast.List)
            and not init.value.elts):
        return None
    call = append.value if isinstance(append, ast.Expr) else None
    if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and call.func.attr == "append"
            and isinstance(call.func.value, ast.Subscript) and isinstance(call.func.value.value, ast.Name)
            and call.func.value.value.id == d and ast.dump(call.func.value.slice) == ast.dump(key)
            and len(call.args) == 1 and not call.keywords):
        return None
    setdefault = ast.Call(func=ast.Attribute(value=ast.Name(id=d, ctx=ast.Load()), attr="setdefault", ctx=ast.Load()),
                          args=[key, ast.List(elts=[], ctx=ast.Load())], keywords=[])
    return ast.Expr(value=ast.Call(func=ast.Attribute(value=setdefault, attr="append", ctx=ast.Load()),
                                   args=call.args, keywords=[]))


def _fold_group_guards(statements, keys=None):
    """Each group-by guard and the append after it (output statements between aside) as one statement (_folded_group).
    The key of each, which the loop evaluates up to three times and the folded statement once, goes in `keys`."""
    result = list(statements)
    for index, guard in enumerate(statements):
        later = next((j for j in range(index + 1, len(statements)) if _output_call(statements[j]) is None), None)
        folded = _folded_group(guard, statements[later]) if later is not None and result[index] is guard else None
        if folded is not None:
            result[index], result[later] = None, folded
            if keys is not None:
                keys.append(guard.test.left)
    return [statement for statement in result if statement is not None]


def _dedup(block, index, loop):
    """`seen = set(); out = []` before the loop; `if k(x) not in seen: seen.add(k(x)); out.append(x)`.

    Also with `if k(x) in seen: continue` followed by the two statements, and with `if k(x) not in seen:
    out.append(x)` followed by `seen.add(k(x))` for every item (adding a key already seen changes nothing).
    Returns (parts, out, seen) or None.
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
    elif len(body) == 2 and isinstance(body[0], ast.If) and not body[0].orelse and len(body[0].body) == 1:
        test, pair = body[0].test, [body[0].body[0], body[1]]
        op = ast.NotIn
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
    if add is None or append is None or (len(body) == 2 and append is not pair[0].value):
        return None   # (the third form adds after the test that appends, never before it)
    out_name = append.func.value.id
    if out_name == seen_name or _uses(key, out_name) or _uses(key, seen_name) or _uses(loop.iter, out_name) \
            or _uses(loop.iter, seen_name):
        return None
    seen_init, out_init = _earlier(block, index, seen_name), _earlier(block, index, out_name)
    if seen_init is None or out_init is None or _empty_mapping(seen_init[1]) != "set" \
            or not (isinstance(out_init[1], ast.List) and not out_init[1].elts):
        return None
    return {"k": key}, out_name, seen_name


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


class _Lowered:
    """How a counting `while` loop became a `for` loop: its counter and bound, the list `xs` when the bound is
    `len(xs)`, the name that stands for the item, the WhileShapes theorems the rewrite rests on, and `made_by`:
    "display" when xs is visibly a dict or set display, "defaultdict" when it is visibly a defaultdict."""

    def __init__(self, counter, bound, xs, item, by, made_by=None):
        self.counter, self.bound, self.xs, self.item, self.by, self.made_by = counter, bound, xs, item, by, made_by


def _lower_while(block, index):
    """`i = 0; while i < len(xs): ...; i += 1` as an equivalent `for` loop: (the loop, _Lowered), or None.

    The body must end with `i += 1`, write neither `i` nor the bound elsewhere, and have no `continue`;
    that `i` is not read after the loop, and that the bound is an int, the gate checks. If the body reads
    `i` only as `xs[i]`, the loop becomes `for xs_item in xs` (which the gate lists as the assumption that
    xs is a list, tuple or str), unless xs is visibly a dict or set: there `xs[i]` looks up the key i.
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
            and isinstance(step.op, ast.Add) and isinstance(step.value, ast.Constant)
            and type(step.value.value) is int and step.value.value == 1):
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
    known = None
    for statement in reversed(block[:index] if xs else []):   # the value xs was last bound to in this block
        assigned = _name_assign(statement)
        if assigned and assigned[0] == xs:
            known = assigned[1]
        if xs in _stored(statement) or (assigned and assigned[0] == xs):
            break
    keyed = isinstance(known, (ast.Dict, ast.Set, ast.DictComp, ast.SetComp)) or (
        isinstance(known, ast.Call) and _root(known.func) in {"dict", "set", "frozenset", "defaultdict", "collections"})
    made_by = "display" if isinstance(known, (ast.Dict, ast.Set, ast.DictComp, ast.SetComp)) else (
        "defaultdict" if isinstance(known, ast.Call) and _root(known.func) in {"defaultdict", "collections"} else None)
    if xs and not keyed:   # on a visible dict or set, xs[i] looks up a key: the loop keeps its counter
        fresh = f"{xs}_item"
        rewritten = [_ItemOf(xs, i, fresh).visit(copy.deepcopy(s)) for s in body]
        if not any(_uses(s, i) for s in rewritten) and not any(_uses(s, fresh) for s in body):
            lowered = ast.For(target=ast.Name(id=fresh, ctx=ast.Store()), iter=ast.Name(id=xs, ctx=ast.Load()),
                              body=rewritten, orelse=[], lineno=loop.lineno, type_comment=None)
            return lowered, _Lowered(i, bound, xs, fresh, ["range", "items"])
    lowered = ast.For(target=ast.Name(id=i, ctx=ast.Store()),
                      iter=ast.Call(func=ast.Name(id="range", ctx=ast.Load()), args=[copy.deepcopy(bound)], keywords=[]),
                      body=[copy.deepcopy(s) for s in body], orelse=[], lineno=loop.lineno, type_comment=None)
    return lowered, _Lowered(i, bound, xs, i, ["range"], made_by)


def _empty_mapping(value):
    """`{}`, `dict()`, `set()`, `defaultdict(list)` or `collections.defaultdict(list)`: which kind, else None.

    The gate checks that the names are the builtins and collections.defaultdict.
    """
    if isinstance(value, ast.Dict) and not value.keys:
        return "dict"
    if isinstance(value, ast.Call) and not value.keywords:
        f = value.func
        name = f.id if isinstance(f, ast.Name) else (
            "defaultdict" if isinstance(f, ast.Attribute) and f.attr == "defaultdict" else None)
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
                and not _uses(target.slice, name) and not _uses(statement.value, name) and not _slice_key(target.slice):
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
            and receiver.value.id == name and not _uses(receiver.slice, name) and not _slice_key(receiver.slice):
        return "group", {"k": receiver.slice, "v": call.args[0], "p": guard}
    return None


def _earlier(block, index, name):
    """`name = value` before block[index], with no statement in between that mentions `name`.

    A claim evaluates `value` where the loop starts, so the start is in view only if nothing in between may
    change what `value` reads: no statement there binds a name it reads or uses one other than by calling it
    (`t = ...`, `t.append(9)`, `f(t)`), and when `value` reads an object other than by calling it (`len(t)` reads
    `t`), each statement in between only binds plain names to literals, so no code runs that could change that
    object through another name (`u.append(9)` with `u` the same list as `t`, or a call that reaches it).
    """
    for j in range(index - 1, -1, -1):
        assigned = _name_assign(block[j])
        if assigned and assigned[0] == name:
            between = block[j + 1:index]
            callees = {id(c.func) for c in ast.walk(assigned[1]) if isinstance(c, ast.Call)}
            read = {n.id for n in ast.walk(assigned[1]) if isinstance(n, ast.Name)}
            objects = {n.id for n in ast.walk(assigned[1]) if isinstance(n, ast.Name) and id(n) not in callees}
            if _may_change(between, read) or (objects and not all(_binds_literals(s) for s in between)):
                return None
            return assigned
        if _uses(block[j], name):
            return None
    return None


def _may_change(statements, names):
    """Whether one of `statements` binds one of `names`, or uses one other than as the function it calls."""
    for statement in statements:
        callees = {id(c.func) for c in ast.walk(statement) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)}
        for node in ast.walk(statement):
            if isinstance(node, ast.Name) and node.id in names and not (
                    isinstance(node.ctx, ast.Load) and id(node) in callees):
                return True
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler)) \
                    and node.name in names:
                return True
            if isinstance(node, (ast.Import, ast.ImportFrom)) and any(
                    (a.asname or a.name.split(".")[0]) in names for a in node.names):
                return True
            if isinstance(node, (ast.Global, ast.Nonlocal)) and names & set(node.names):
                return True
    return False


def _binds_literals(statement):
    """`out = []`, `n = 0`, `pass` ...: a statement that runs no code but binding plain names to literals."""
    if isinstance(statement, ast.Pass) or (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)):
        return True
    if isinstance(statement, ast.AnnAssign):   # a local's annotation is not evaluated
        targets, value = [statement.target], statement.value
    elif isinstance(statement, ast.Assign):
        targets, value = statement.targets, statement.value
    else:
        return False
    return value is not None and all(isinstance(t, ast.Name) for t in targets) and _literal(value)


def _literal(node):
    """A constant, or a list, tuple, set or dict display of literals: evaluating it runs no code."""
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return isinstance(node.operand, ast.Constant) and type(node.operand.value) in (int, float, complex)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return all(_literal(e) for e in node.elts)
    return isinstance(node, ast.Dict) and all(k is not None and _literal(k) and _literal(v)
                                              for k, v in zip(node.keys, node.values))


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


def _slice_key(node):
    """Whether a subscript's index is a slice (`d[a:b]`, `d[a:b, c]`): no expression, so it can be no key."""
    return isinstance(node, ast.Slice) or (isinstance(node, ast.Tuple)
                                           and any(isinstance(e, ast.Slice) for e in node.elts))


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


def _scope_nodes(statements):
    """The nodes of one scope: not inside nested functions, lambdas, classes or comprehensions, except the
    `def` and `class` statements themselves and `:=` targets in comprehensions, which bind in this scope."""
    stack = list(statements)
    while stack:
        node = stack.pop()
        yield node
        if isinstance(node, _COMPREHENSIONS):
            yield from (w.target for w in ast.walk(node) if isinstance(w, ast.NamedExpr))
        elif not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            stack.extend(ast.iter_child_nodes(node))


def _binds(node, name):
    """Whether this one node binds `name` in its scope (or declares it global or nonlocal)."""
    if isinstance(node, ast.Name):
        return node.id == name and not isinstance(node.ctx, ast.Load)
    if isinstance(node, (ast.Import, ast.ImportFrom)):
        return any((a.asname or a.name.split(".")[0]) == name for a in node.names)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.ExceptHandler, ast.MatchAs,
                         ast.MatchStar)):
        return node.name == name
    return isinstance(node, (ast.Global, ast.Nonlocal)) and name in node.names


def _one_binding(function, module, name, loop):
    """Whether the evidence for `name` is the only binding in view: one in the function outside the loop
    (a parameter counts), or, with none there, one at module level, no `import *` and no `global name`."""
    inside = {id(n) for n in ast.walk(loop)}
    a = function.args
    sites = sum(1 for n in _scope_nodes(function.body) if id(n) not in inside and _binds(n, name)) + sum(
        1 for p in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if p and p.arg == name)
    if sites or module is None:
        return sites == 1
    return (sum(1 for n in _scope_nodes(module.body) if _binds(n, name)) == 1 and not _module_scope(module)[1]
            and not any(isinstance(n, ast.Global) and name in n.names for n in ast.walk(module)))


def binding(function, module, name, line):
    """(how, evidence) for the last binding of `name` before `line`, in the function's own scope."""
    best = None
    for node in _scope_nodes(function.body):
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


class _Body:
    """A loop body read in one pass.

    `locals` holds each local as [name, value after inlining, number of places inlining copies it to];
    `conditions` each `if c: continue` condition after inlining; `outputs` each output call as (the call as
    written, after inlining); `writes` the other statements after inlining, in order; and `repeated` each
    expression a merged update would evaluate more often than the loop does, as (what, expression, times).
    `statements` is the body as read (group-by guards folded), `places` the index there of each local's
    statement, `tags` the tag that marks each local's copies (_tagged), `folded` the key of each group-by
    guard folded into its append, and `merged` each update merged into the one before it (_merge_updates).
    """

    def __init__(self, statements=()):
        self.locals, self.conditions, self.outputs, self.writes, self.repeated = [], [], [], [], []
        self.statements, self.places, self.tags, self.folded, self.merged = list(statements), [], [], [], []


def _is_continue_guard(statement):
    return (isinstance(statement, ast.If) and not statement.orelse and len(statement.body) == 1
            and isinstance(statement.body[0], ast.Continue))


def _normalize(loop, classic=False):
    """The loop's body read in one pass (_Body), or None.

    Output statements are set aside, both those directly in the body and those inside the body of an `if`
    that writes, unless they follow its `return` or `break`; each is inlined with the locals set before it.
    The group-by guard and the append after it become one statement (_fold_group_guards) and an if/elif
    whose branches write one accumulator one write (_fold_branches). Then `y = e` is a local, inlined into
    what follows, `if c: continue` before the first write a condition, and every other statement a write.
    A statement `a = g(a, x)` is a write (an update of `a`), except with `classic`: then every statement
    but the last must be a local or a condition, and such a statement is a local, which the gate refuses
    because it reads what the loop sets. Locals that rebind what a write changes, or the loop variable, and
    a `continue` after a write (it would skip only the writes after it) are not matched.
    """
    variables = set(_target_names(loop.target))
    folded = []
    statements = _fold_group_guards(loop.body, folded)
    body, lets, tags = _Body(statements), {}, {}   # lets: name -> its current entry in body.locals

    def inline(node):
        for n in ast.walk(node):
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in lets:
                lets[n.id][2] += 1
        return _Inline({name: entry[1] for name, entry in lets.items()}, tags).visit(copy.deepcopy(node))

    def reads(value, name):   # whether `value` reads `name`, counting what the locals it reads read
        return _uses(value, name) or any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in lets
                                         and _uses(lets[n.id][1], name) for n in ast.walk(value))

    body.folded = folded
    kept = [index for index, statement in enumerate(statements) if _output_call(statement) is None]
    if not kept:
        return None
    for index, statement in enumerate(statements):
        call = _output_call(statement)
        if call is not None:
            body.outputs.append((call, inline(call)))
            continue
        statement = _fold_branches(statement, last=index == kept[-1])
        assigned = _name_assign(statement)
        if assigned and (not reads(assigned[1], assigned[0]) or (classic and index != kept[-1])):
            if assigned[0] in variables:
                return None
            entry = [assigned[0], inline(assigned[1]), 0]
            lets[assigned[0]] = entry
            tags[assigned[0]] = len(body.tags)
            body.locals.append(entry)
            body.places.append(index)
            body.tags.append(len(body.tags))
        elif _is_continue_guard(statement) and not body.writes and index != kept[-1]:
            body.conditions.append(inline(statement.test))
        elif classic and index != kept[-1]:
            return None
        else:
            if isinstance(statement, ast.If) and not statement.orelse:
                inner, left = [], False
                for written in statement.body:
                    output = _output_call(written)
                    if output is None:
                        inner.append(written)
                        left = left or isinstance(written, (ast.Return, ast.Break, ast.Continue))
                    elif left:   # after the `return` or `break`: it never runs
                        return None
                    else:
                        body.outputs.append((output, inline(output)))
                if not inner:
                    return None
                statement = ast.If(test=statement.test, body=inner, orelse=[])
            body.writes.append(inline(statement))
    changed = set().union(*(_stored(write) for write in body.writes))
    if not body.writes or set(lets) & changed:
        return None
    return body


def _guarded(statement, conditions):
    """`statement` under the `continue` conditions, joined to its own guard as `not c and ...`."""
    guards = [ast.UnaryOp(op=ast.Not(), operand=c) for c in conditions]
    if not guards:
        return statement
    if isinstance(statement, ast.If) and not statement.orelse:
        return ast.If(test=ast.BoolOp(op=ast.And(), values=guards + [statement.test]), body=statement.body, orelse=[])
    return ast.If(test=guards[0] if len(guards) == 1 else ast.BoolOp(op=ast.And(), values=guards),
                  body=[statement], orelse=[])


def _claim(block, i, loop, statement, single_only=False):
    """What `loop` with its body reduced to `statement` claims, or None.

    A claim is a dict: the shape, its parts, `own` (the accumulator or the variable a break search sets;
    None for a search that returns), `starts` (each name the claim describes, with its value before the loop
    when that is visible), whether the accumulator already holds a value (`existing`) and the reduced loop.
    With `single_only`, only the accumulator shapes are tried (one write of a loop that updates two).
    """
    reduced = ast.For(target=loop.target, iter=loop.iter, body=[statement], orelse=loop.orelse, lineno=loop.lineno)
    found, existing, own, start = None, False, None, None
    if not reduced.orelse:
        name = _accumulator_name(reduced)
        init = _earlier(block, i, name) if name else None
        if init is not None:
            found = _accumulator(init, reduced) or _mapping(init, reduced)
        if found is None and name:
            found = _existing(name, reduced, init)
            existing = found is not None
        if found is not None:
            own, start = name, (init[1] if init is not None else None)
        elif not single_only:
            found = _break_search(reduced, block, i)
            if found is not None:
                own, start = _name_assign(reduced.body[0].body[0])[0], found[1]["d"]
    if found is None and not single_only and (reduced.orelse or i + 1 < len(block)):
        found = _search(reduced, block[i + 1] if i + 1 < len(block) else None)
    if found is None:
        return None
    shape, parts = found
    return {"shape": shape, "parts": parts, "own": own, "starts": {own: start} if own else {},
            "existing": existing, "loop": reduced}


def _ways(block, i, loop):
    """Each way the loop may fit the shapes, as (claims, body), in the order find() tries them: one shape (the
    writes merged into one) or two accumulators (two writes); a dedup; and last, if none of these fits, the
    classic reading of every statement before the last as a local (_normalize)."""
    body, read = _normalize(loop), False
    if body is not None:
        writes = body.writes
        merged = writes[0] if len(writes) == 1 else (_merge_appends(writes)
                                                     or _merge_updates(writes, body.repeated, body.merged))
        claims = None
        if merged is not None:
            claim = _claim(block, i, loop, _guarded(merged, body.conditions))
            claims = [claim] if claim else None
        elif len(writes) == 2:
            halves = [_claim(block, i, loop, _guarded(write, body.conditions), single_only=True) for write in writes]
            if all(halves) and halves[0]["own"] != halves[1]["own"]:
                claims = halves
        if claims:
            yield claims, body
            read = True
    dedup = _dedup(block, i, loop)
    if dedup is not None:
        parts, out, seen = dedup
        body = _Body()
        body.outputs = [(call, call) for call in map(_output_call, loop.body) if call is not None]
        starts = {out: _earlier(block, i, out)[1], seen: _earlier(block, i, seen)[1]}
        reduced = ast.For(target=loop.target, iter=loop.iter, body=loop.body, orelse=[], lineno=loop.lineno)
        yield [{"shape": "dedup", "parts": parts, "own": out, "starts": starts, "existing": False, "loop": reduced}], body
        return
    if read:
        return
    body = _normalize(loop, classic=True)
    if body is not None and len(body.writes) == 1:
        claim = _claim(block, i, loop, _guarded(body.writes[0], body.conditions))
        if claim:
            yield [claim], body


MUTATING_SHAPES = {"map", "filter", "flat", "set", "dict", "group", "dedup"}   # the write changes the accumulator in place
_CONSTRUCTORS = {"list", "set", "dict", "frozenset", "tuple"}


def _root(node):
    """The name a chain of attributes, subscripts and calls starts from (`d` for `d[k].append`), or None."""
    while isinstance(node, (ast.Attribute, ast.Subscript, ast.Call)):
        node = node.func if isinstance(node, ast.Call) else node.value
    return node.id if isinstance(node, ast.Name) else None


def _changed(statements):
    """(the names the statements bind or delete, the names whose objects they change in place), nested
    scopes included."""
    bound, changed = set(), set()
    for statement in statements:
        for n in ast.walk(statement):
            if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
                bound.add(n.id)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in MUTATING_METHODS:
                changed.add(_root(n.func.value))
            elif isinstance(n, (ast.Subscript, ast.Attribute)) and not isinstance(n.ctx, ast.Load):
                changed.add(_root(n.value))
    return bound, changed - {None}


def _fresh(start, names, needs):
    """Whether `start`, an accumulator's value before the loop, is a new object that nothing else holds: a
    constant, a display or comprehension, or a call to the builtin list, set, dict, frozenset or tuple or to
    collections.defaultdict. Raises _Refused if such a call may not reach the builtin or collections."""
    if isinstance(start, (ast.Constant, ast.JoinedStr, ast.List, ast.Set, ast.Dict, ast.Tuple, ast.ListComp,
                          ast.SetComp, ast.DictComp)):
        return True
    if not isinstance(start, ast.Call):
        return False
    f = start.func
    if isinstance(f, ast.Name) and f.id in _CONSTRUCTORS:
        if f.id in names.rebound:
            raise _Refused(f"`{_short(start)}` may not call the builtin: {names.rebound[f.id]}")
        needs.add("builtins")
        return True
    if not ((isinstance(f, ast.Name) and f.id == "defaultdict") or (isinstance(f, ast.Attribute) and f.attr == "defaultdict")):
        return False
    if isinstance(f, ast.Name):
        module, assumed, problem = names.module_of(f)
        if not problem and not assumed and module != "collections.defaultdict":
            problem = "the imports do not bind it to collections.defaultdict"
    elif isinstance(f.value, ast.Name):
        module, assumed, problem = names.module_of(f.value)
        if not problem and module != "collections":
            problem = "the imports do not bind it to collections.defaultdict"
    else:
        problem, assumed = "it is not reached through a module name", False
    if problem:
        raise _Refused(f"`{_short(start)}` may not be collections.defaultdict: {problem}")
    for argument in start.args:
        if isinstance(argument, ast.Name) and argument.id in names.rebound:
            raise _Refused(f"`{_short(start)}` may not pass the builtin `{argument.id}`: {names.rebound[argument.id]}")
        if isinstance(argument, ast.Name) and argument.id in BUILTIN_NAMES:
            needs.add("builtins")   # the factory `list` makes each missing key's value: it must be the builtin
    needs.add("defaultdict" if assumed else "modules")
    return True


def _aliases(function, names):
    """`names` and every name that a plain `a = b` anywhere in the function may make another name for the same
    object as one of them."""
    pairs = [(t.id, n.value.id) for n in ast.walk(function) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Name)
             for t in n.targets if isinstance(t, ast.Name)]
    found, grown = set(names) - {None}, True
    while grown:
        grown = False
        for a, b in pairs:
            if (a in found) != (b in found):
                found |= {a, b}
                grown = True
    return found


def _set_before(function, loop, name):
    """Whether a statement before `loop`, in its block or an enclosing one, may set `name`."""
    for block, index in _path(function.body, loop) or []:
        if any(name in _stored(statement) for statement in block[:index]):
            return True
    return False


_NO_MODULE = ast.Module(body=[], type_ignores=[])


def _evidence(function, names, own, original, shape):
    """(verdict, evidence) for an accumulator that already holds a value: "contradicted" when the binding
    that reaches the loop names another class or the wrong builtin; "confirmed" when it is the only binding
    in view and an annotation, a display or a call to the builtin list, set, dict, frozenset, tuple or
    sorted (or to collections.defaultdict, by the imports) of the kind the write needs; "unknown" otherwise."""
    if shape not in NEEDS:
        return "unknown", "no evidence"
    how, node = binding(function, names.module or _NO_MODULE, own, original.lineno)
    verdict, evidence = classify(how, node, shape)
    if verdict != "confirmed":
        return verdict, evidence
    value = node if how in {"assign", "module assign"} else (
        node.value if how in {"annotated", "module annotated"} and annotation_kind(node.annotation) in {None, "abstract"}
        else None)
    doubt = None
    if not _one_binding(function, names.module, own, original):
        doubt = f"`{own}` has more than one binding in view"
    elif isinstance(value, ast.Call):
        # A method or another callable named like a builtin (`m.dict()`, `deque()`, a rebound `list`) may
        # return anything.
        needs = set()
        try:
            builtin = ("sorted" not in names.rebound if isinstance(value.func, ast.Name) and value.func.id == "sorted"
                       else _fresh(value, names, needs) and "defaultdict" not in needs)
        except _Refused:
            builtin = False
        if not builtin:
            doubt = f"`{_short(value.func)}(...)` may not build a builtin {evidence}"
    return ("unknown", f"{evidence}, but {doubt}") if doubt else (verdict, evidence)


PRINT_KEYWORDS = {"sep", "end", "flush"}   # what print() may be passed besides the values it writes
LOG_KEYWORDS = {"exc_info", "stack_info", "stacklevel", "extra"}   # and a logging call besides its message and args


def _output_keyword(call, keyword, names):
    """Raises _Refused unless the output contract covers the keyword argument: print's sep=, end= and flush=, and
    file= when it is sys.stdout or sys.stderr (another file's write() may change what the loop reads); a logging
    call's exc_info=, stack_info=, stacklevel= and extra=. Never `**`."""
    if keyword.arg is None:
        raise _Refused(f"the output `{_short(call)}` passes `**` arguments")
    printing = isinstance(call.func, ast.Name)
    if keyword.arg in (PRINT_KEYWORDS if printing else LOG_KEYWORDS):
        return
    if printing and keyword.arg == "file":
        target = keyword.value
        if isinstance(target, ast.Attribute) and target.attr in {"stdout", "stderr"} and isinstance(target.value, ast.Name):
            module, _assumed, problem = names.module_of(target.value)
            if module == "sys" and not problem:
                return
        raise _Refused(f"the output `{_short(call)}` writes to `{_short(target)}`, which may not be sys.stdout or "
                       "sys.stderr: its write() may change what the loop reads")
    raise _Refused(f"the output `{_short(call)}` passes `{keyword.arg}=`, which the output contract does not cover")


def _iterated(node):
    """`list(node)`: what `acc.extend(node)` evaluates."""
    return ast.Call(func=ast.Name(id="list", ctx=ast.Load()), args=[node], keywords=[])


def _stateful(key, part, shape):
    """Whether evaluating one part may read an object's state: any guard but a constant (its truth is read), a flat
    map's g unless it is a list or tuple display of names and constants (extend iterates it), any other part
    unless it is a name, a constant or a list or tuple display of them."""
    if key == "p":
        return not isinstance(part, ast.Constant)
    if shape == "flat" and key == "g":
        return not (isinstance(part, (ast.List, ast.Tuple)) and _inert(part))
    return not _inert(part)


def _same_order(body, claims, lowered, changes, parts, plain, names=None):
    """Raises _Refused unless the claims evaluate, for each item, what the loop evaluates there in the loop's
    order, as far as that can matter: `changes` (_changes) says what may change state. With no change, the order
    and the number of evaluations of what the body evaluates cannot change a value. With one, the claims must
    leave out no output and no local that may change state; take each local's value where the loop sets it; read
    one pass over the items, not two; evaluate each key as often as the loop; and their meaning must fix the
    order of the parts that may read state: a filter, search, map, count, sum or fold does, a dict, set,
    group-by or flat build with more than one such part, or under a guard (read as a filter first), does not.
    A while loop that keeps its counter must not see the change either, nor a returning search's default the
    change of an item that does not pass."""
    if not changes:
        return
    site, why = changes[0]
    cause = f"`{_short(site)}` may change state ({why})"
    accumulators = {name for claim in claims for name in claim["starts"]}
    if body.outputs:
        raise _Refused(f"the claim leaves out the output `{_short(body.outputs[0][0])}`, while {cause}: what the "
                       "output evaluates may change what the loop computes, and what it writes may not be the effect "
                       "listed")
    outputs = [call for _written, call in body.outputs]
    for (name, value, copies), tag, place in zip(body.locals, body.tags, body.places):
        if _inert(value):
            continue
        count = sum(len(_tagged(root, tag)) for root, _tested in parts) + sum(len(_tagged(c, tag)) for c in outputs)
        raw = _name_assign(body.statements[place])[1]
        if count == 0:
            dropped = _changes(raw, plain, names)
            if dropped:
                raise _Refused(f"the claim never evaluates the local `{name}`, so it leaves out `{_short(raw)}`, "
                               f"where `{_short(dropped[0][0])}` may change state ({dropped[0][1]})")
        elif copies != 1 or count != 1 or not _read_in_place(body.statements, place, name, accumulators):
            raise _Refused(f"the claim evaluates the local `{name}` = `{_short(raw)}` where it is read, not where the "
                           f"loop sets it, while {cause}")
    # Likewise an update merged into the next one (_merge_updates): the merged step evaluates it where the next
    # update reads the name, which must come first and whatever the tests before it give.
    for step, acc, earlier in body.merged:
        if not _inert(earlier) and not _read_in_place([ast.Expr(value=step)], -1, acc, accumulators):
            raise _Refused(f"merged into `{acc} = {_short(step)}`, the update before it, `{_short(earlier)}`, would be "
                           f"evaluated where that update reads `{acc}`, not before it, while {cause}")
    if len(claims) > 1:
        raise _Refused(f"the claim reads the loop's two writes as two passes over the items, while {cause}: that "
                       "changes the order of evaluation")
    claim = claims[0]
    shape, own_parts = claim["shape"], claim["parts"]
    keys = [own_parts["k"]] if shape == "dedup" else body.folded
    for key in keys:
        found = _changes(key, plain, names)
        if found:
            raise _Refused(f"the loop evaluates the key `{_short(key)}` more than once for an item and the claim once, "
                           f"and `{_short(found[0][0])}` may change state ({found[0][1]})")
    if shape in {"dict", "set", "group", "flat"} or (shape == "fold" and claim["existing"]):
        stateful = [key for key in ("p", "k", "v", "f", "g") if own_parts.get(key) is not None
                    and _stateful(key, own_parts[key], shape)]
        if len(stateful) > 1:
            first, second = stateful[:2]
            raise _Refused(f"the claim does not fix the order in which {first} = `{_short(own_parts[first])}` and "
                           f"{second} = `{_short(own_parts[second])}` are evaluated for an item, while {cause}")
    if lowered is not None and lowered.xs and lowered.item == lowered.counter:
        raise _Refused(f"the loop keeps its counter: range(len({lowered.xs})) takes the length once, where the while "
                       f"loop reads it on every pass, while {cause}")
    # A search that returns evaluates its default after the loop, when no item passed: past what the loop
    # evaluates for an item that does not pass (not f, which runs only before returning).
    default = own_parts.get("d")
    if claim["own"] is None and default is not None and not _inert(default):
        passed = [value for _name, value, _copies in body.locals] + body.conditions + [own_parts.get("p")]
        found = [change for node in passed if node is not None for change in _changes(node, plain, names)]
        if found:
            raise _Refused(f"the default `{_short(default)}` runs after the loop, while `{_short(found[0][0])}` may "
                           f"change state ({found[0][1]}): the claim would read it as before the loop")


def _returned(function, loop, names):
    """The assumption keys the claim about what calling the function returns needs, once a `return` in `loop`
    has run. Raises _Refused if that may not be what the `return` gives: in a generator; inside a `with`, whose
    exit runs after the `return` and may raise; under a `finally` that may return, raise, break or continue, or
    that runs anything but `pass` and output statements of constants (`print('done')`), whose calls may raise
    (the "output" assumption says they do not)."""
    stack = list(function.body)
    while stack:
        n = stack.pop()
        if isinstance(n, (ast.Yield, ast.YieldFrom)):
            raise _Refused("the function is a generator: its `return` ends the iteration, and calling the function "
                           "does not return the value")
        if not isinstance(n, _SCOPES + _COMPREHENSIONS):
            stack.extend(ast.iter_child_nodes(n))
    needs = set()
    path = _path(function.body, loop) or []
    for (block, index), (inner, _index) in zip(path, path[1:]):
        statement = block[index]
        if isinstance(statement, (ast.With, ast.AsyncWith)):
            raise _Refused("the loop is inside a `with`: its context manager's exit runs after the `return` and may "
                           "raise, which would replace what the loop returns")
        if not isinstance(statement, _TRIES) or inner is statement.finalbody:
            continue
        if _jumps(statement.finalbody):
            raise _Refused("the `finally` of a `try` around the loop may return, raise, break or continue: it would "
                           "replace what the loop returns")
        for later in statement.finalbody:
            call = _output_call(later)
            if isinstance(later, ast.Pass):
                continue
            if call is None or call.keywords or not all(isinstance(a, ast.Constant) for a in call.args):
                raise _Refused(f"the `finally` of a `try` around the loop runs `{_short(later)}` after the `return`: "
                               "it may raise, which would replace what the loop returns")
            if isinstance(call.func, ast.Name):
                if call.func.id in names.rebound:
                    raise _Refused(f"`{call.func.id}(...)` in the `finally` may not call the builtin: "
                                   f"{names.rebound[call.func.id]}")
                needs.add("builtins")
            needs.add("output")
    return needs


def _gate(function, original, lowered, body, claims, names, check_evidence=True):
    """The matches for one loop's claims if every check passes; raises _Refused with the reason otherwise.

    Every match is made here and nowhere else: each shape, both writes of a split loop, a dedup, a loop
    lowered from `while`, merged writes and folded branches alike. `original` is the loop as written,
    `lowered` how a `while` loop was rewritten (None for a `for` loop), `body` what _normalize read in
    its body, and `claims` what _claim says each accumulator holds. The checks read the loop as written
    and the parts as claimed, so they hold whatever produced the claim. With `check_evidence` False, an
    accumulator whose binding contradicts the builtin it must be is kept and marked "contradicted".
    """
    loop = claims[0]["loop"]
    for claim in claims:
        for key, part in claim["parts"].items():
            if part is not None and _slice_key(part):
                raise _Refused(f"the part {key} `{ast.unparse(part)}` is a slice, not a value the claim can name")
    items = set(_target_names(loop.target))   # what the parts read as the item
    bound, changed = _changed(original.body)
    if isinstance(original, ast.For):
        bound |= set(_target_names(original.target))
    claimed = [name for claim in claims for name in claim["starts"]]
    # What the loop sets, and the accumulators: inlining reads each as it was before the loop, so a part,
    # local or guard that reads one is not a function of the item.
    state = (bound | changed | set(claimed)) - items

    def carried(node, what, owner=None, allowed=frozenset()):
        read = sorted(_reads(node, state - allowed))
        if read:
            note = ("," if read[0] not in claimed else ", the accumulator it builds," if read[0] == owner
                    else ", the loop's other accumulator," if owner is not None and len(claims) > 1
                    else ", an accumulator,")
            raise _Refused(f"{what} reads `{read[0]}`{note} which the loop body sets: state carried from one item "
                           "to the next")

    # A fold's one write `a = g(a, x)` reads `a` as it was when the item came, and so does a local set before it:
    # inlined into g, such a local reads the same `a`. Wherever else it is inlined, that check refuses it.
    fold = claims[0]["own"] if len(claims) == 1 and claims[0]["shape"] == "fold" and len(body.writes) == 1 else None
    for name, value, _copies in body.locals:
        carried(value, f"the local `{name}`", fold, {fold} if fold else frozenset())
    for condition in body.conditions:
        carried(condition, "an `if ...: continue` guard")
    for written, call in body.outputs:
        # An effect is listed like a part, as a function of the item, so it may read only what a part may read.
        # Its receiver must not be anything the loop sets, the accumulator included: that may not be a logger.
        receiver = written.func.value.id if isinstance(written.func, ast.Attribute) else None
        if receiver in items | state:
            raise _Refused(f"the output `{_short(written)}` is called on `{receiver}`, which the loop sets: it may "
                           "not be a logger")
        for keyword in written.keywords:
            _output_keyword(written, keyword, names)
        read = sorted(_reads(call, state))
        if read:
            raise _Refused(f"the output `{_short(written)}` reads `{read[0]}`, which the loop body sets: listed as an "
                           f"effect, it would read `{read[0]}` as it was before the loop")
    for claim in claims:
        own, parts = claim["own"], claim["parts"]
        for key in ("p", "f", "g", "k", "v"):
            if parts.get(key) is not None:
                # Only the fold step reads an accumulator, its own: a = g(a, x).
                carried(parts[key], f"the part {key}" + (f" of `{own}`" if len(claims) > 1 else ""), own,
                        {own} if key == "g" and claim["shape"] == "fold" else frozenset())
        if own is None and parts.get("d") is not None:
            # `return d` runs after the loop, so d is a constant only if it reads nothing the loop sets.
            read = sorted(_reads(parts["d"], items | state))
            if read:
                raise _Refused(f"the default `{_short(parts['d'])}` runs after the loop and reads `{read[0]}`, which "
                               "the loop sets: it is not a constant, and on empty input it may be unbound")
        for name, start in claim["starts"].items():
            # A fold's start and a break search's default run before the loop; the claim names their values.
            read = sorted(_reads(start, items | state)) if start is not None else []
            if read:
                raise _Refused(f"the start `{name} = {_short(start)}` reads `{read[0]}`, which the loop sets: the "
                               f"claim would take `{read[0]}` for a value the loop leaves unchanged")
    read = sorted(_reads(loop.iter, set(claimed)))
    if read:
        raise _Refused(f"the loop iterates `{_short(loop.iter)}`, which reads `{read[0]}`, an accumulator it changes")
    read = sorted(_reads(loop.iter, state))
    if read:
        raise _Refused(f"the loop iterates `{_short(loop.iter)}`, which reads `{read[0]}`, a name the loop sets: the "
                       f"claim would not say which `{read[0]}` it means")
    needs = {"iterable", "raises", "frames"}
    if lowered is not None:
        constant = isinstance(lowered.bound, ast.Constant)
        if constant and type(lowered.bound.value) is not int:
            raise _Refused(f"the bound `{_short(lowered.bound)}` is not an int: `while {lowered.counter} < "
                           f"{_short(lowered.bound)}` counts on to the first int at or past it, where "
                           f"range({_short(lowered.bound)}) raises TypeError")
        if isinstance(lowered.bound, ast.Call):   # len(xs)
            if "len" in names.rebound:
                raise _Refused(f"`len(...)` in the bound may not call the builtin: {names.rebound['len']}")
            needs.add("builtins")
        if lowered.item == lowered.counter and "range" in names.rebound:
            # The claim names the builtin range, which the while loop never called.
            raise _Refused(f"the claim iterates `{ast.unparse(loop.iter)}`, and `range` here may not be the builtin: "
                           f"{names.rebound['range']}")
        needs |= {"while_bound"} | (set() if constant or lowered.xs else {"int_bound"}) | (
            {"sequence"} if lowered.item != lowered.counter else set())
    # What may change state for each item, though the assumptions hold (_changes). The names whose items a read
    # does not insert: the accumulators, and the list of a lowered `while` loop's bound, which the match assumes
    # nothing changes during the loop (unless it is visibly a defaultdict).
    plain = set(claimed) | ({lowered.xs} if lowered is not None and lowered.xs and lowered.made_by != "defaultdict"
                            else set())
    per_item = [(part, key == "p") for claim in claims for key, part in claim["parts"].items()
                if part is not None and key not in {"init", "d"}]   # (expression, whether its value is only tested)
    evaluated = [value for _name, value, _copies in body.locals] + body.conditions + [c for _w, c in body.outputs] + [
        _iterated(part) if claim["shape"] == "flat" and key == "g" else part
        for claim in claims for key, part in claim["parts"].items() if part is not None and key not in {"init", "d"}]
    changes = [change for node in evaluated for change in _changes(node, plain, names)]
    # Duplicated evaluation: the loop evaluates each local and each update once per item. Inlining copies a
    # local's value to each place that reads it, inside other locals' values too; every copy is evaluated again.
    outputs = [call for _written, call in body.outputs]
    for (name, value, _copies), tag in reversed(list(zip(body.locals, body.tags))):
        count = sum(len(_tagged(root, tag)) for root, _tested in per_item) + sum(len(_tagged(c, tag)) for c in outputs)
        if count > 1 and not _plain(value) and (changes or not _copies_harmless(tag, per_item, outputs)):
            raise _Refused(f"the local `{name}` is read in {count} places: inlining would evaluate "
                           f"`{_short(value)}` {count} times where the loop evaluates it once")
    for what, expression, times in body.repeated:
        raise _Refused(f"{what} would evaluate `{_short(expression)}` {times} times where the loop evaluates it once")
    reads_of_body = set()   # the names the body's expressions read, for the aliasing check
    for node in [value for _name, value, _copies in body.locals] + body.conditions + [c for _w, c in body.outputs] \
            + [part for claim in claims for key, part in claim["parts"].items() if part is not None and key != "init"]:
        reads_of_body |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    iterated = {n.id for n in ast.walk(loop.iter) if isinstance(n, ast.Name)} | (
        {lowered.xs} if lowered is not None and lowered.xs else set())
    a = function.args
    parameters = {p.arg for p in a.posonlyargs + a.args + a.kwonlyargs + [a.vararg, a.kwarg] if p}
    declared = {name for n in ast.walk(function) if isinstance(n, (ast.Global, ast.Nonlocal)) for name in n.names}
    matches, shared, not_fresh = [], set(), []
    for claim in claims:
        shape, own, start = claim["shape"], claim["own"], claim["starts"].get(claim["own"])
        claim_needs = set()
        if claim["existing"] and own in names.local - parameters - declared and not _set_before(function, original, own):
            raise _Refused(f"`{own}` is a local that nothing sets before the loop: it holds no value for the loop to "
                           "start from")
        if claim["existing"]:
            # The theorems are about builtin containers (and numbers and strings, for a fold).
            claim["evidence"] = verdict, evidence = _evidence(function, names, own, original, shape)
            if verdict == "contradicted" and check_evidence:
                need = " or ".join(sorted(NEEDS[shape])).replace("scalar", "number or string")
                what = (f"a {evidence[len('class '):]}" if evidence.startswith("class ") else f"a {evidence}")
                raise _Refused(f"`{own}` holds {what} before the loop, by its binding there, where the theorem needs "
                               f"a builtin {need}")
        for name, value in claim["starts"].items() if shape in MUTATING_SHAPES else ():
            # A write that changes the accumulator in place changes every name for the same object. Only an
            # accumulator that already holds a value (a parameter, a prefilled list ...) can be such an object.
            if value is not None and _fresh(value, names, claim_needs):
                continue
            # The start's name, and every name a plain `a = b` may make another name for the same object.
            head = _root(value) if value is not None else None
            for other in sorted(_aliases(function, {name, head}) - {name}):
                what = (f"`{name}` is `{_short(value)}` before the loop" if other == head
                        else f"`{name}` may be the same object as `{other}` (a plain `a = b` in the function joins them)")
                if other in iterated:
                    raise _Refused(f"{what}, which the loop iterates: its writes may change what the loop iterates")
                if other in reads_of_body:
                    raise _Refused(f"{what}, which the body reads: its writes may change what the body reads")
                if other in claimed:
                    raise _Refused(f"{what}, the loop's other accumulator: the two may be one object")
            claim_needs.add("alias")
            not_fresh.append(name)
        if shape == "group" and claim["existing"]:
            # d[k].append(v) changes the list d holds under k: one list under two keys, or a list the loop
            # iterates or the body reads, changes with it. A list display is a new list.
            values = start.values if isinstance(start, ast.Dict) else None
            if values is None or not all(isinstance(v, ast.List) for v in values):
                heads = [_root(v) for v in values or [] if not isinstance(v, ast.List)]
                for head in heads:
                    if head in iterated or head in reads_of_body or head in claimed:
                        raise _Refused(f"`{own}` holds `{head}` before the loop, which the loop iterates or reads: "
                                       f"appending to the lists `{own}` holds may change it")
                    if head is not None and heads.count(head) > 1:
                        raise _Refused(f"`{own}` holds `{head}` under two keys before the loop: appending under one "
                                       "key would change the other")
                claim_needs.add("group_lists")
        in_place = [n for s in original.body for n in ast.walk(s)
                    if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == own]
        if shape == "fold" and in_place and not (start is not None and _immutable(start)):
            # On a list, set or dict, `a += e` changes the object in place (an object the caller or the loop's
            # own iterable may share), and list += accepts any iterable where list + does not.
            raise _Refused(f"`{_short(in_place[0])}` may change its starting value "
                           f"`{_short(start) if start is not None else own}` in place: an in-place fold is accepted "
                           "only from an immutable literal")
        unsafe = _unsafe_binding(original.body, own) if shape == "fold" and in_place else None
        if unsafe is not None:
            # The immutable start holds only until another binding in the loop: after `a = a or x`, `a` may be
            # the item x itself, which `a += e` would then change in place.
            raise _Refused(f"`{_short(unsafe)}` may leave `{own}` holding an object with in-place operators, or one "
                           f"another name holds, which `{_short(in_place[0])}` would then change in place: an "
                           "in-place fold is accepted only while every value it holds is immutable")
        claim["needs"] = claim_needs
    if len(not_fresh) > 1 or (len(claims) > 1 and not_fresh):
        # Two accumulators that may be one object; or, in a loop split in two, an accumulator that held a value
        # before the loop, which the other part's claim takes to be a different object from what it reads.
        shared.add("pair_alias")
    for claim in claims:
        contracts = set()
        claim_needs = claim["needs"] | needs | shared | ({"integers"} if claim["shape"] == "sum" else set()) | (
            {"keys"} if claim["shape"] in DICT_THEOREMS or claim["shape"] == "dedup" else set()) | (
            {"existing"} if claim["existing"] else set())
        for _name, value, _copies in body.locals:
            claim_needs |= _pure(value, names, contracts)
        for key, expr in claim["parts"].items():
            # `init` is evaluated once, before the loop, so the theorem takes its value as given.
            if expr is not None and key != "init":
                claim_needs |= _pure(expr, names, contracts)
        for _written, call in body.outputs:
            # An output call writes a line and changes nothing the loop reads; what it writes must be pure.
            if isinstance(call.func, ast.Name):
                if call.func.id in names.rebound:
                    raise _Refused(f"`{call.func.id}(...)` may not call the builtin: {names.rebound[call.func.id]}")
                claim_needs.add("builtins")
            for argument in call.args + [k.value for k in call.keywords]:
                claim_needs |= _pure(argument, names, contracts)
            claim_needs.add("output")
        claim["needs"], claim["contracts"] = claim_needs, contracts
    # The theorems describe the claimed accumulators only. The loop variable, the locals and a while loop's
    # counter keep their last values after the loop, which no theorem describes: nothing may read them.
    escaping = sorted((bound - set(claimed)) & declared)
    if escaping:
        raise _Refused(f"`{escaping[0]}` is set by the loop and declared global or nonlocal: code outside the function "
                       "may read the value it is left with, which the theorem does not describe")
    live = sorted(_read_after(function, original, bound - set(claimed)))
    if live:
        raise _Refused(f"`{live[0]}` is set by the loop and may be read after it, where it holds a value "
                       "the theorem does not describe")
    _same_order(body, claims, lowered, changes, per_item, plain, names)
    if any(claim["own"] is None for claim in claims):
        returning = _returned(function, original, names)
        for claim in claims:
            claim["needs"] = claim["needs"] | returning
    for claim in claims:
        shape, parts, existing = claim["shape"], claim["parts"], claim["existing"]
        guarded = parts.get("p") is not None and (shape in DICT_THEOREMS or shape == "flat" or (existing and shape == "fold"))
        match = {
            "line": original.lineno, "shape": shape, "result": claim["own"], "accumulators": list(claim["starts"]),
            "item": ast.unparse(loop.target),
            "theorem": "TruthQuotient." + (EXISTING_THEOREMS[shape] if existing else theorem_name(shape)),
            "guard_theorem": ("TruthQuotient." + GUARD_THEOREM) if guarded else None,
            "existing_accumulator": existing,
            "accumulator": claim["own"] if shape not in {"search", "any", "all"} else None,
            # foldl_guard: a guarded step over xs is the unguarded step over the items that pass the guard.
            "means": (EXISTING_MEANS[shape] if existing else BREAK_SEARCH_MEANS if shape == "search" and claim["own"]
                      else MEANS[shape]) + (", counting only the x in xs with p(x)" if guarded else ""),
            "iterates": ast.unparse(loop.iter),
            "parts": {k: ast.unparse(v) for k, v in parts.items() if v is not None},
            "assumptions": [ASSUMPTIONS[k] for k in sorted(claim["needs"])],
            "contracts": sorted(claim["contracts"]), "effects": [ast.unparse(call) for _written, call in body.outputs],
            "lowered_from_while": ["TruthQuotient." + WHILE_THEOREMS[k] for k in (lowered.by if lowered else [])],
        }
        if existing:
            verdict, evidence = claim["evidence"]
            match["accumulator_evidence"] = verdict if verdict in {"confirmed", "contradicted"} else "assumed"
            match["accumulator_evidence_detail"] = str(evidence)
        if len(claims) > 1:
            match["pair_theorem"] = "TruthQuotient." + PAIR_THEOREM
        if shape == "dedup":
            match["also_proves"] = ["TruthQuotient." + t for t in DEDUP_THEOREMS]
        matches.append(match)
    return matches


def find(function, bindings=None, module=None, refusals=None, check_evidence=True):
    """All recognized loops in one function, outermost statement lists first.

    `bindings` maps local names to the standard-library modules they import (module_bindings);
    None means the imports are unknown, and module names are then assumed to mean those modules,
    which the contract text says. Loops inside nested functions, lambdas and classes are left out;
    pass the nested function itself to check them. `module`, if given, is the parsed module that holds
    `function` (the node itself, or the same function of the same source parsed again; ValueError if it holds
    neither): builtins and module names it or a function around `function` rebinds are then refused too, and
    `bindings`, if not given, are read from its imports. If `refusals` is a list, each loop that fits a shape
    but is refused gets an entry {"line", "shape", "reason"} in it (the first reason, if it fits in more than
    one way). A loop that updates two independent accumulators gives two matches on the same line, each with
    `pair_theorem` set. For an accumulator that already holds a value, the binding before the loop (in
    `function`, else at module level in `module`) is checked: a loop whose binding names another class or
    a builtin of the wrong kind is refused, and the other matches carry `accumulator_evidence`,
    "confirmed" (the only binding in view is a builtin of the kind the write needs) or "assumed".
    `check_evidence=False` keeps the contradicted ones, marked "contradicted" (for studies that count
    them). Every match comes from _gate.
    """
    matches, names = [], _Names(function, bindings, module)
    for block in _blocks(function):
        for i, original in enumerate(block):
            loop, lowered = original, None
            if isinstance(original, ast.While):
                found = _lower_while(block, i)
                if found is None:
                    continue
                loop, lowered = found
            if not _simple_for(loop):
                continue
            refused = None
            for claims, body in _ways(block, i, loop):
                try:
                    matches.extend(_gate(function, original, lowered, body, claims, names, check_evidence))
                    refused = None
                    break
                except _Refused as reason:
                    refused = refused or {"line": original.lineno, "shape": "+".join(c["shape"] for c in claims),
                                          "reason": reason.args[0]}
            if refused is not None and refusals is not None:
                refusals.append(refused)
    return matches
