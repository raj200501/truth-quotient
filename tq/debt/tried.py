"""Run two versions of a function on small inputs, for a rewrite that neither proof covers.  An input on which they differ is a
fact about the code; that none is found proves nothing, and is only said.

This runs code from the files, which may be a stranger's, so it takes only functions made of what is listed here: values, their
harmless methods and a few builtins.  Nothing in those can reach a file, the network or another module.  Should something get past
that all the same, the process that runs it ends at the first file, import, process or socket that it asks for."""
import ast
import builtins
import copy
import itertools
import json
import random
import subprocess
import sys

from . import flow
from .model import Unsupported

FUNCTIONS = {"len", "range", "any", "all", "sum", "min", "max", "abs", "sorted", "reversed", "enumerate", "zip", "int", "str", "bool", "float",
             "list", "dict", "tuple", "bytes", "next", "iter", "isinstance", "round", "divmod", "map", "filter",
             "ValueError", "TypeError", "KeyError", "IndexError", "ZeroDivisionError", "StopIteration", "Exception"}
METHODS = {"startswith", "endswith", "strip", "lstrip", "rstrip", "lower", "upper", "title", "capitalize", "split", "rsplit", "splitlines", "partition",
           "rpartition", "join", "replace", "find", "rfind", "index", "rindex", "count", "isdigit", "isalpha", "isalnum", "isspace", "isupper", "islower",
           "isnumeric", "isdecimal", "swapcase", "removeprefix", "removesuffix", "zfill", "get", "keys", "values", "items", "append", "extend", "insert",
           "pop", "remove", "reverse", "sort", "copy", "setdefault", "update", "encode", "decode"}
CHANGES = {"append", "extend", "insert", "pop", "remove", "reverse", "sort", "setdefault", "update"}
NODES = (ast.arguments, ast.arg, ast.Return, ast.Assign, ast.AugAssign, ast.AnnAssign, ast.If, ast.For, ast.While, ast.Break, ast.Continue, ast.Pass,
         ast.Expr, ast.Raise, ast.Try, ast.ExceptHandler, ast.BoolOp, ast.UnaryOp, ast.BinOp, ast.IfExp, ast.Compare, ast.Call, ast.keyword, ast.Constant,
         ast.Name, ast.Attribute, ast.Subscript, ast.Slice, ast.Starred, ast.List, ast.Tuple, ast.Dict, ast.ListComp, ast.DictComp, ast.GeneratorExp,
         ast.comprehension, ast.JoinedStr, ast.FormattedValue, ast.NamedExpr, ast.expr_context, ast.boolop, ast.unaryop, ast.operator, ast.cmpop)
TYPES = {"int", "bool", "str", "float", "bytes"}
MOST = 3000

RUNNER = """
import ast, builtins, copy, json, os, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
except (ImportError, ValueError, OSError):
    pass
given = json.load(sys.stdin)
allowed = {n: getattr(builtins, n) for n in given["builtins"]}
def outcome(code, args):
    space, args = {"__builtins__": allowed}, copy.deepcopy(args)
    exec(code, space)
    try:
        got = space[given["name"]](*args)
        return "value", got, args
    except (RecursionError, MemoryError):
        raise SystemExit(1)
    except Exception as error:
        return "error", type(error).__name__, args
def plain(v):
    return type(v) in (int, bool, str, float, bytes, type(None)) or type(v) in (list, tuple) and all(map(plain, v)) or type(v) is dict and all(plain(x) for p in v.items() for x in p)
codes = [compile(c, "code", "exec") for c in given["code"]]
inputs = [ast.literal_eval(text) for text in given["inputs"]]
def wall(event, _, exit=os._exit):   # a second wall behind runnable(): Python tells of each file, import, process or socket before it happens
    if event not in ("exec", "builtins.id"):   # deepcopy asks for the id
        exit(1)
sys.addaudithook(wall)
same, first, differ = 0, None, 0
for text, args in zip(given["inputs"], inputs):
    (a, x, p), (b, y, q) = outcome(codes[0], args), outcome(codes[1], args)
    if a == "error" or not plain([x, p]) or b == "value" and not plain([y, q]) or " at 0x" in repr([x, y, p, q]):   # an object, or the text of one, is another each time
        continue
    if b == "error" or repr(x) != repr(y) and (type(x) is not type(y) or x != y):
        first, differ = first or {"input": text, "old": repr(x), "new": y if b == "error" else repr(y)}, differ + 1
    elif repr(p) != repr(q) and p != q:
        first, differ = first or {"input": text, "old": f"{x!r}, with its arguments left as {p}", "new": f"{y!r}, with its arguments left as {q}"}, differ + 1
    else:
        same += 1
print(json.dumps({**first, "differ": differ, "of": same + differ} if first else {"same": same}), flush=True)
os._exit(0)   # the end of Python itself would run into the wall
"""


def constant(module, name):
    """The statement that sets a constant of the file, if it is a plain value that nothing in sight changes."""
    if module.bound.count(name) != 1 or "*" in module.top:
        return None
    node = next((s for s in module.tree.body if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name) and s.targets[0].id == name), None)
    try:
        ast.literal_eval(node.value) if node else None
    except (ValueError, TypeError, SyntaxError, RecursionError):
        return None
    for n in ast.walk(module.tree):
        inner = n.value if isinstance(n, (ast.Subscript, ast.Attribute)) else None
        while isinstance(inner, ast.Subscript):
            inner = inner.value
        if isinstance(inner, ast.Name) and inner.id == name and (not isinstance(n.ctx, ast.Load) or isinstance(n, ast.Attribute) and n.attr in CHANGES):
            return None
    return node


class OfSelf(ast.NodeTransformer):
    """`self.x` as `self["self.x"]`, so that a method is a function of a dict and no object is needed."""
    def __init__(self):
        self.names = set()

    def visit_Call(self, node):
        if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) and node.func.value.id == "self":
            raise Unsupported("a call of a method of self is not run")
        return self.generic_visit(node)

    def visit_Attribute(self, node):
        if not (isinstance(node.value, ast.Name) and node.value.id == "self"):
            return self.generic_visit(node)
        self.names.add(f"self.{node.attr}")
        return ast.Subscript(ast.Name("self", ast.Load()), ast.Constant(f"self.{node.attr}"), node.ctx)

    def visit_Name(self, node):
        if node.id == "self":   # what is done with the object itself isn't known
            raise Unsupported("self as a whole is not run")
        return node


def method(module, name):
    """(a method as a function, the attributes of self that it uses, or None for a static one).  Its class must be at the top of the file."""
    parts = name.split(".")
    classes = [c for c in module.tree.body if isinstance(c, ast.ClassDef) and c.name == parts[0]]
    found = [f for c in classes for f in c.body if len(parts) == 2 and isinstance(f, ast.FunctionDef) and f.name == parts[1]]
    if len(found) != 1:
        raise Unsupported("no method of that name, or more than one")
    node, a = copy.deepcopy(found[0]), found[0].args
    marks = [d.id if isinstance(d, ast.Name) and d.id not in module.top else None for d in node.decorator_list]
    if marks not in ([], ["property"], ["staticmethod"]) or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs:
        raise Unsupported("decorators, *args, **kwargs, keyword-only and positional-only parameters")
    node.name, node.decorator_list = "the_method", []
    if "the_method" in {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}:
        raise Unsupported("the name the_method")
    if marks == ["staticmethod"]:
        return node, None
    if not a.args or a.args[0].arg != "self" or any(isinstance(n, ast.arg) and n.arg == "self" for n in list(ast.walk(node.args))[1:] if n is not node.args.args[0]):
        raise Unsupported("a method without self")
    uses = OfSelf()
    node.body = [uses.visit(s) for s in node.body]
    return ast.fix_missing_locations(node), uses.names


def runnable(module, name, node=None):
    """(the code of the function and all it reads, its constants), or Unsupported if anything in it isn't known to be harmless."""
    out, constants, todo = {}, {}, [name]
    while todo:
        one = todo.pop()
        if one in out:
            continue
        node = copy.deepcopy(node if one == name and node else module.function(one))
        node.returns, node.type_comment = None, None
        for n in ast.walk(node):
            if isinstance(n, ast.arg):
                n.annotation = None
            elif isinstance(n, ast.AnnAssign):
                n.annotation = ast.Constant(None)
        own = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)} | {n.arg for n in ast.walk(node) if isinstance(n, ast.arg)}
        own |= {n.name for n in ast.walk(node) if isinstance(n, ast.ExceptHandler) and n.name}
        inside = {x.id for n in ast.walk(node) if isinstance(n, ast.comprehension) for x in ast.walk(n.target) if isinstance(x, ast.Name)}
        if any(hasattr(builtins, x) for x in inside):   # outside the comprehension the name is the builtin again
            raise Unsupported("a builtin's name in a comprehension is not run")
        for n in ast.walk(node):
            if n is node:
                continue
            if not isinstance(n, NODES):
                raise Unsupported(f"{type(n).__name__} is not run")
            if isinstance(n, ast.Attribute) and (n.attr not in METHODS or not isinstance(n.ctx, ast.Load)):
                raise Unsupported(f".{n.attr} is not run")
            if isinstance(n, ast.Compare) and any(isinstance(op, (ast.Is, ast.IsNot)) and not (isinstance(x, ast.Constant) and x.value is None or isinstance(x, ast.Constant) and type(x.value) is bool)
                                                  for op, x in zip(n.ops, n.comparators)):
                raise Unsupported("`is` between values is not run")
            if isinstance(n, ast.Name) and n.id.startswith("__") and n.id.endswith("__"):
                raise Unsupported(f"the name {n.id} is not run")
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in own:
                if n.id in module.functions:
                    todo.append(n.id)
                elif n.id not in module.top and "*" not in module.top and n.id in FUNCTIONS:
                    continue
                elif constant(module, n.id):
                    constants[n.id] = constant(module, n.id)
                else:
                    raise Unsupported(f"the name {n.id} is not run")
        out[one] = node
    return "\n".join(ast.unparse(n) for n in [*constants.values(), *out.values()]), constants


def kinds(node):
    """[(whether it is a list, the type, whether it may be None)] for the parameters: "any" for one without a hint, or with another hint."""
    out = []
    for p in node.args.args:
        text = ast.unparse(p.annotation).strip("'\"").replace("typing.", "").replace("List[", "list[") if p.annotation else ""
        bare = text[9:-1] if text.startswith("Optional[") else text.removesuffix(" | None")
        inside = bare[5:-1] if bare.startswith("list[") else bare
        out.append((bare != inside, inside, bare != text) if inside in TYPES else (False, "any", False))
    return out


def inputs(kinds, codes, of_self=None):
    """Inputs around the values that the code mentions, small ones first; always the same ones."""
    seen = [n.value for c in codes for n in ast.walk(ast.parse(c)) if isinstance(n, ast.Constant) and not (of_self and type(n.value) is str and n.value in of_self)]
    ints = [0, 1, -1, 2, *(n + d for n in seen if type(n) is int and abs(n) < 10 ** 6 for d in (0, 1, -1))]
    texts = ["", "a", "b", "A b", *(t + d for t in seen if type(t) is str and len(t) < 40 for d in ("", "a")), *(t[:-1] for t in seen if type(t) is str and len(t) < 40)]
    values = {"int": ints, "bool": [False, True], "str": texts, "float": [0.0, 0.5, -1.0, *(float(n) for n in seen if type(n) in (int, float) and abs(n) < 10 ** 6)]}
    raw = [t for t in seen if type(t) is bytes and len(t) < 40]
    values["bytes"] = [b"", b"a", b"b", *raw, *(x + t + y for t in raw for x, y in ((b"", b"a"), (b"a", b""), (b"a", b"b"))), *(t[:-1] for t in raw)]
    values = {k: list(dict.fromkeys(v))[:40] for k, v in values.items()}
    some = [1, "a", [], None, 0, "", [2, 1], True, -1, "b", ["a", "b"], False, {}, {"a": 1}, 0.5, ["b"], [1, 1, 2], ["b", "", "a", "a"], [[1, 2]], [("a", 1)], "Ab c"]
    values["any"] = [*some, *(v for v in ints[4:20] + texts[4:20] if v not in some)]   # what the old version can't take is passed over
    values["any"] += [[1, "a", [1, 2], [3, 4], "b", 0], [[1, "a", [1, 2], [3, 4], "b", 0], [2, "", [5, 6], [7, 8], "a", 1]]]   # tokens[i][2][0]
    values["any"] += values["bytes"] if raw else values["bytes"][:2]
    pick = random.Random(0)
    keys = list(dict.fromkeys(t for t in seen if type(t) is str and len(t) < 40))[:40]
    if keys and any(kind == "any" for _, kind, _ in kinds):   # data["state"]: dicts with the keys that the code mentions
        def record(deep):
            most = pick.choice([.3, .8, 1])
            return {k: record(0) if deep and pick.random() < .3 else [record(0)] if deep and pick.random() < .1 else pick.choice([1, "a", None, 0, "", [1], ["a"], "a/b", True, pick.choice(keys)])
                    for k in keys if pick.random() < most}
        dicts = [record(n % 2) for n in range(60)]
        values["any"] += [d for n, d in enumerate(dicts) if d not in dicts[:n]] + [[record(0) for _ in range(pick.randint(1, 3))] for _ in range(20)]
        values["any"] += [{k: v} for k in keys[:15] for v in keys[:15] if k != v]   # headers["content-type"] == "application/json"
    choices = []
    for many, kind, none in kinds:
        one = values[kind]
        if many:
            some = [[], *([v] for v in one), *([v, w] for v in one[:8] for w in one[:8])]
            longer = [*range(2, 13), *(n for n in ints if 12 < n <= 200)]   # and those that `if len(xs) > 50` tells apart
            one = some + [[pick.choice(one) for _ in range(n)] for n in dict.fromkeys(longer) for _ in range(20)]
        choices.append([*one[:3], None, *one[3:]] if none else one)
    if of_self is not None:   # the first one is self
        few = itertools.islice(itertools.product(values["any"][:5], repeat=len(of_self)), 125)
        choices[0] = [dict(zip(sorted(of_self), v)) for v in [*few, *([pick.choice(values["any"]) for _ in of_self] for _ in range(400 if of_self else 0))]]
    size = 1
    for one in choices:
        size *= len(one)
    rows = itertools.product(*choices) if size <= MOST else itertools.chain(
        itertools.islice(itertools.product(*(one[:4] for one in choices)), MOST), ([pick.choice(one) for one in choices] for _ in range(MOST)))
    return sorted({repr(list(row)) for row in rows}, key=lambda t: (len(t), t))


def tried(old, new, name):
    """{"input", "old", "new"} for an input on which two modules' functions differ, {"same": how many were the same}, or None.
    With "guessed" if the type of a parameter is a guess: then the function may never be called with such an input."""
    try:
        attributes = None
        if "." in name:
            (a, attributes), (b, others) = method(old, name), method(new, name)
            if (attributes is None) != (others is None) or (others or set()) - (attributes or set()):
                return None   # an attribute under a new name, say, which other methods know of
        else:
            a, b = old.function(name), new.function(name)
        if [p.arg for p in a.args.args] != [p.arg for p in b.args.args]:
            return None
        given = [y if x[1] == "any" else x for x, y in zip(kinds(a), kinds(b))]   # hints are often what is new
        (one, mine), (two, theirs) = runnable(old, a.name, a), runnable(new, b.name, b)
        rows = inputs(given, (one, two), attributes)
        run = subprocess.run([sys.executable, "-I", "-c", RUNNER], input=json.dumps({"code": [one, two], "name": a.name, "inputs": rows, "builtins": sorted(FUNCTIONS)}), capture_output=True, text=True, timeout=20)
        found = json.loads(run.stdout) if run.returncode == 0 else None
    except (Unsupported, subprocess.TimeoutExpired, ValueError, RecursionError):
        return None   # a loop that doesn't end, say: nothing is known then
    if found:
        found["guessed"] = any(kind == "any" for _, kind, _ in given)
    if found and "input" in found:
        args = ast.literal_eval(found["input"])
        of_self = ", ".join(f"{k} = {v!r}" for k, v in (args.pop(0) if attributes is not None else {}).items())
        found["input"] = f"{name}({', '.join(map(repr, args))})" + f" with {of_self}" * bool(of_self)
        found["assumes"] = [f"nothing changes {c} while the program runs" for c in sorted({*mine, *theirs})]
        found["why"] = "{}: before {}, after {}".format(found["input"], *flow.apart(found["old"], found["new"], 200))
    return found
