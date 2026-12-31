"""Read a Python function from a small subset into one tree, which tla.py and rattle.py translate separately.

Statements: ("set", x, e), ("append", x, e), ("if", c, then, else), ("return", e or None), ("each", item, xs, body),
("range", i, xs, body), ("while", c, body), ("break",), ("continue",).
Expressions: ("num", n), ("bool", b), ("var", x), ("len", xs), ("at", xs, i), ("add", a, b), ("sub", a, b),
("cmp", op, a, b), ("and", a, b), ("or", a, b), ("not", a), ("empty",), ("none",).
Types: int, bool, list (of int), count (an int that is only ever 0 or more), opt (int or None).
Strings and lists of strings are read too, if the code only asks whether two are equal.  Then nothing depends on what they are,
so each stands for a number of its own: the literals get 0, 1, 2 .., and every other number is some other string.
Anything else is refused: nothing is guessed about code that the subset doesn't cover."""
import ast
import copy
import re
from dataclasses import dataclass, field

BUILTINS = {"len", "range", "any", "all", "sum", "list", "next", "True", "False", "None"}
OPS = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==", ast.NotEq: "!="}
MIRROR = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "==": "==", "!=": "!="}


LISTS = ("list", "strs")


class Unsupported(ValueError):
    pass


class Mistranslated(RuntimeError):
    """A mistake of tq's own, which CPython or rustc found: it says nothing about the function."""


def no(node, why):
    raise Unsupported(f"line {getattr(node, 'lineno', '?')}: {why}")


@dataclass
class Function:
    name: str
    params: list            # [(name, type)], then the module constants that both versions read
    body: list
    result: str
    types: dict            # of every variable
    assumed: list = field(default_factory=list)
    strings: set = field(default_factory=set)    # the parameters, and "" for the result, that hold numbered strings
    only_equal: bool = False                     # nothing but == and != is asked of the items and numbers


def source_lines(text):
    """The lines of a file as Python counts them, with their ends.  splitlines() also stops at characters such as U+2028."""
    return re.findall(r"[^\r\n]*(?:\r\n|\r|\n)|[^\r\n]+", text)


READS = ("dict", "list", "sorted", "set", "len", "dir")
WRITES = ("update", "setdefault", "pop", "popitem", "clear", "__setitem__", "__delitem__", "__ior__")


def replaced(tree):
    """The names that a file sets in itself, or among the builtins, without `name = ..`: through globals(), sys.modules[..],
    builtins, setattr() of these or exec().  "*" is any name: it doesn't say which, or hands globals() to something else."""
    out, parents, everything = set(), {}, list(ast.walk(tree))
    modules, spaces = {"builtins", "__builtin__", "__builtins__"}, {"__builtins__"}   # variables that are a module, or the dict of one

    def called(e):
        return getattr(e.func, "attr", getattr(e.func, "id", None)) if isinstance(e, ast.Call) else None

    def is_module(e):
        return isinstance(e, ast.Name) and e.id in modules or called(e) in ("import_module", "__import__") or (
            isinstance(e, ast.Subscript) and getattr(e.value, "attr", getattr(e.value, "id", None)) == "modules")

    def is_space(e):
        if isinstance(e, ast.Call) and called(e) in ("globals", "locals", "vars"):
            return is_module(e.args[0]) if e.args else called(e) == "globals" or at_top(e)
        return isinstance(e, ast.Attribute) and (e.attr == "__dict__" and is_module(e.value) or e.attr in ("__globals__", "func_globals", "f_globals")) or (
            isinstance(e, ast.Name) and isinstance(e.ctx, ast.Load) and e.id in spaces)

    def at_top(n):
        while n in parents:
            n = parents[n]
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                return False
        return True

    def only_read(n):
        up = parents.get(n)
        return (isinstance(up, ast.Subscript) and up.value is n or isinstance(up, ast.Attribute) and up.attr not in WRITES
                or isinstance(up, (ast.Compare, ast.Expr)) or isinstance(up, ast.BinOp) and isinstance(up.op, ast.Mod)
                or isinstance(up, ast.keyword) and up.arg is None or isinstance(up, ast.Assign) and all(isinstance(t, ast.Name) for t in up.targets)
                or isinstance(up, ast.Call) and isinstance(up.func, ast.Name) and up.func.id in READS)

    def said(e):
        return {e.value} if isinstance(e, ast.Constant) and isinstance(e.value, str) else {"*"}

    for n in everything:
        for child in ast.iter_child_nodes(n):
            parents[child] = n
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            modules.update(a.asname for a in n.names if a.asname and a.name in ("builtins", "__builtin__"))
    for kind, names in ((is_module, modules), (is_space, spaces)):
        for _ in range(3):   # a = globals(); b = a
            names.update(t.id for n in everything if isinstance(n, ast.Assign) and kind(n.value) for t in n.targets if isinstance(t, ast.Name))
    for n in everything:
        args = n.args if isinstance(n, ast.Call) else ()
        if called(n) in ("exec", "eval", "execfile") and isinstance(n.func, ast.Name) and (len(args) < 2 or isinstance(args[1], (ast.Constant, ast.Starred))):
            out.add("*")
        elif called(n) in ("setattr", "delattr", "__setattr__") and args and is_module(args[0]):
            out |= said(args[1]) if len(args) > 1 else {"*"}
        elif isinstance(n, ast.Attribute) and not isinstance(n.ctx, ast.Load) and is_module(n.value):
            out.add(n.attr)
        elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id in spaces:   # g |= {..}
            out.add("*")
        elif isinstance(n, ast.expr) and is_space(n):
            if not only_read(n):
                out.add("*")
            elif isinstance(parents[n], ast.Subscript) and not isinstance(parents[n].ctx, ast.Load):
                out |= said(parents[n].slice)
    return out


class Module:
    def __init__(self, text):
        self.text, self.tree = text, ast.parse(text)
        self.functions, self.constants, bound = {}, {}, []
        for node in self.tree.body:
            if isinstance(node, ast.FunctionDef):
                self.functions[node.name] = node
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.append(node.name)
            elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                bound.append(node.id)
            elif isinstance(node, ast.arg):
                bound.append(node.arg)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                bound += [(a.asname or a.name).split(".")[0] for a in node.names]
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                bound += node.names * 2
            elif isinstance(node, ast.ExceptHandler) and node.name:
                bound.append(node.name)
            elif isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
                bound.append(node.name)
            elif isinstance(node, ast.MatchMapping) and node.rest:
                bound.append(node.rest)
        changed = replaced(self.tree)
        bound += list(changed) * 2   # so that none of them is a constant, or a function that is defined once
        self.bound = bound
        # Bound where every function sees it: at the top of the file, whatever it is nested in there, or by `global`.
        self.top, todo = set(), list(self.tree.body)
        while todo:
            node = todo.pop()
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                self.top.add(node.name)
                continue
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                self.top |= {(a.asname or a.name).split(".")[0] for a in node.names}
            elif isinstance(node, ast.Name) and not isinstance(node.ctx, ast.Load):
                self.top.add(node.id)
            elif isinstance(node, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and node.name:
                self.top.add(node.name)
            elif isinstance(node, ast.MatchMapping) and node.rest:
                self.top.add(node.rest)
            todo += ast.iter_child_nodes(node)
        self.top |= {n for node in ast.walk(self.tree) if isinstance(node, ast.Global) for n in node.names} | changed
        everything = [any(isinstance(n, ast.ImportFrom) and n.names[0].name == "*" for n in ast.walk(node)) for node in self.tree.body]
        for i, node in enumerate(self.tree.body) if "*" not in changed else ():
            if any(everything[i + 1:]):
                continue   # LIMIT = 10, and then from m import *, which may bring another LIMIT
            if (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
                    and bound.count(node.targets[0].id) == 1):
                value = node.value
                if isinstance(value, ast.UnaryOp) and isinstance(value.op, ast.USub) and isinstance(value.operand, ast.Constant):
                    value = ast.Constant(-value.operand.value) if type(value.operand.value) is int else value
                if isinstance(value, ast.Constant) and type(value.value) in (int, bool, str):
                    self.constants[node.targets[0].id] = value.value

    def function(self, name):
        node = self.functions.get(name)
        if node is None:
            raise Unsupported(f"no function {name} at the top of the file")
        if self.bound.count(name) != 1:
            no(node, f"{name} is bound more than once in the file")
        own = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {n.arg for n in ast.walk(node) if isinstance(n, ast.arg)}
        shadowed = names_in(node) & BUILTINS & (self.top | own | (BUILTINS if "*" in self.top else set()))
        if shadowed:
            no(node, "the file may rebind " + ", ".join(sorted(shadowed)))
        a = node.args
        if node.decorator_list or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs:
            no(node, "decorators, *args, **kwargs, keyword-only and positional-only parameters")
        return node


def kinds(e):
    """The type of a value as it is seen in the code, and of what is in it, as {"list", "list of int"}; empty if it isn't seen."""
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, (ast.USub, ast.UAdd)):
        return kinds(e.operand)
    if isinstance(e, ast.Constant):
        return {type(e.value).__name__}
    if isinstance(e, (ast.List, ast.ListComp)):
        inside = [k for x in getattr(e, "elts", ()) for k in kinds(x)]
        return {"list"} | {f"list of {k}" for k in inside}
    if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "float":
        return {"float"}
    return {k for t, k in ((ast.JoinedStr, "str"), (ast.Tuple, "tuple"), (ast.Dict, "dict"), (ast.DictComp, "dict"), (ast.Set, "set"), (ast.SetComp, "set")) if isinstance(e, t)}


FITS = {   # a condition on a parameter, and the types that keep it
    "an int": {"int", "bool"}, "a bool": {"bool"}, "a string": {"str"}, "an int or a string": {"int", "bool", "str"},
    "a list of ints": {"list", "list of int", "list of bool"}, "a list of strings": {"list", "list of str"},
    "a list of ints and strings": {"list", "list of int", "list of bool", "list of str"},
    "a plain int": {"int"}, "a plain int or float": {"int", "float"}, "a plain list": {"list"}, "a plain tuple": {"tuple"}, "a plain str": {"str"},
}


def contradicted(module, name, conditions):
    """Where the file itself breaks one of the conditions on the parameters of a function at its top: in a default, or in a call."""
    node = module.functions.get(name)
    if node is None or module.bound.count(name) != 1:
        return None
    a = node.args
    stored = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
    asked = {}
    for condition in conditions:
        found = re.match(r"(\w+) is (.*?)(?: \((it has no annotation|as its annotation says)\))?$", condition)
        if found and (found[2] in FITS or found[2] == "no tuple") and (found[3] or found[1] not in stored):
            asked[found[1]] = found[2]
    if not asked:
        return None
    order = [p.arg for p in [*a.posonlyargs, *a.args]]
    given = [*zip(reversed(order), reversed(a.defaults)), *((p.arg, d) for p, d in zip(a.kwonlyargs, a.kw_defaults) if d)]
    for n in ast.walk(module.tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == name:
            plain = next((i for i, x in enumerate(n.args) if isinstance(x, ast.Starred)), len(n.args))
            given += [*zip(order, n.args[:plain]), *((k.arg, k.value) for k in n.keywords)]
    for p, value in given:
        if p in asked:
            seen = kinds(ast.Constant(module.constants[value.id]) if isinstance(value, ast.Name) and value.id in module.constants else value)
            if "tuple" in seen if asked[p] == "no tuple" else seen - FITS[asked[p]] - ({k for k in seen if " of " in k} if "plain" in asked[p] else set()):
                return f"{p} is taken for {asked[p]}, but in the file it is also {ast.unparse(value)[:60]}" if asked[p] != "no tuple" else \
                    f"{p} must be no tuple, but in the file it is also {ast.unparse(value)[:60]}"
    return None


def names_in(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def signature(node):
    return ast.dump(node.args) + (ast.dump(node.returns) if node.returns else "")


def without_docstring(body):
    first = body[0] if body else None
    return body[1:] if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str) else body


class Reader:
    def __init__(self, module, name, free):
        self.module, self.free, self.fresh = module, free, 0
        node = module.function(name)
        self.params = [a.arg for a in node.args.args]
        self.annotations = {a.arg: ast.unparse(a.annotation).replace("typing.", "").lower() for a in node.args.args if a.annotation}
        body, self.names = without_docstring(node.body), {}
        for _ in range(8):   # `return g(xs, k)` stands for the body of g
            called = self.delegate(body)
            if not called:
                break
            callee, args = called
            target = module.function(callee)
            own = [a.arg for a in target.args.args]
            if len(own) != len(args) or len(set(args)) != len(args) or target.args.defaults:
                no(target, f"the call of {callee} does not give each parameter once")
            old = self.names
            self.names = {p: old.get(a, a) for p, a in zip(own, args)}
            body = without_docstring(target.body)
            stored = {n.id for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
            if (names_in(target) - set(own) - stored) & set(self.params):
                no(target, f"a name in {callee} means something else in {name}")
        else:
            no(node, "functions that call each other")
        self.taken = set(module.bound) | set(self.params) | names_in(node)
        self.locals = {n.id for s in body for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        if self.names and (self.locals & (set(self.names.values()) - set(self.names))):
            no(node, "a local of the called function has the name of a parameter")
        stores = [n.id for s in body for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        self.lengths = {s.targets[0].id: s.value for s in body if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name)
                        and len(s.targets) == 1 and stores.count(s.targets[0].id) == 1 and isinstance(s.value, ast.Call)}
        self.body = self.block(body)

    def delegate(self, body):
        if len(body) == 1 and isinstance(body[0], ast.Return) and isinstance(body[0].value, ast.Call):
            call = body[0].value
            if isinstance(call.func, ast.Name) and call.func.id in self.module.functions and not call.keywords:
                if not all(isinstance(a, ast.Name) for a in call.args):
                    no(call, "a call with arguments that aren't plain names")
                return call.func.id, [a.id for a in call.args]
        return None

    def new(self, stem):
        self.fresh += 1
        name = f"{stem}{self.fresh}"
        return self.new(stem) if name in self.taken else name

    # ---- statements

    def block(self, nodes):
        out = []
        for node in nodes:
            out += self.statement(node)
        return out

    def statement(self, s):
        if isinstance(s, ast.Pass):
            return []
        if isinstance(s, (ast.Return, ast.Assign, ast.AnnAssign)) and isinstance(s.value, ast.IfExp):   # x = a if c else b
            sides = []
            for value in (s.value.body, s.value.orelse):
                one = copy.copy(s)
                one.value = value
                sides.append(self.statement(one))
            return [("if", self.test(s.value.test), *sides)]
        if isinstance(s, ast.Return):
            return self.result(s.value)
        if isinstance(s, (ast.Assign, ast.AnnAssign)):
            targets = s.targets if isinstance(s, ast.Assign) else [s.target]
            if len(targets) != 1 or not isinstance(targets[0], ast.Name) or s.value is None:
                no(s, "an assignment to anything but one name")
            return self.assign(self.local(targets[0]), s.value)
        if isinstance(s, ast.AugAssign) and isinstance(s.target, ast.Name) and isinstance(s.op, (ast.Add, ast.Sub)):
            x = self.local(s.target)
            return [("set", x, ("add" if isinstance(s.op, ast.Add) else "sub", ("var", x), self.expr(s.value)))]
        if isinstance(s, ast.If):
            return [("if", self.test(s.test), self.block(s.body), self.block(s.orelse))]
        if isinstance(s, ast.While) and not s.orelse:
            return [("while", self.test(s.test), self.block(s.body))]
        if isinstance(s, ast.For) and not s.orelse and isinstance(s.target, ast.Name):
            kind, xs = self.iterated(s.iter)
            return [(kind, self.local(s.target), xs, self.block(s.body))]
        if isinstance(s, (ast.Break, ast.Continue)):
            return [("break" if isinstance(s, ast.Break) else "continue",)]
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
            call = s.value
            if (isinstance(call.func, ast.Attribute) and call.func.attr == "append" and isinstance(call.func.value, ast.Name)
                    and len(call.args) == 1 and not call.keywords):
                return [("append", self.local(call.func.value), self.expr(call.args[0]))]
        no(s, f"{type(s).__name__} statement: {ast.unparse(s).splitlines()[0][:60]}")

    def local(self, node):
        if node.id in self.names or node.id in self.params or node.id in self.free:
            no(node, f"changes {node.id}, which the caller or the module can see")
        return node.id

    def iterated(self, node):
        """What a `for` goes through: a parameter that is a list, or range(len(..)) of one."""
        kind = "each"
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "range" and (
                len(node.args) == 1 or (len(node.args) == 2 and isinstance(node.args[0], ast.Constant) and type(node.args[0].value) is int
                                        and node.args[0].value == 0)):
            node, kind = node.args[-1], "range"
            if isinstance(node, ast.Name) and node.id in self.lengths and self.lengths[node.id].lineno < node.lineno:   # n = len(xs)
                node = self.lengths[node.id]
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "len" and len(node.args) == 1):
                no(node, "range over anything but len(..)")
            node = node.args[0]
        if not isinstance(node, ast.Name) or self.names.get(node.id, node.id) not in self.params:
            no(node, "a loop over anything but a parameter")
        return kind, self.names.get(node.id, node.id)

    def comprehension(self, node, body, tested=False):
        """The loop that a one-`for` comprehension stands for, given what to do with its element."""
        if len(node.generators) != 1 or node.generators[0].is_async or not isinstance(node.generators[0].target, ast.Name):
            no(node, "a comprehension with more than one `for`")
        clause = node.generators[0]
        kind, xs = self.iterated(clause.iter)
        item, name = self.new("item"), clause.target.id
        saved, self.names = self.names, {**self.names, name: item}
        inner = body(self.test(node.elt) if tested else self.expr(node.elt))
        for test in reversed(clause.ifs):
            inner = [("if", self.test(test), inner, [])]
        self.names = saved
        return [(kind, item, xs, inner)]

    def is_call(self, node, name, kinds, given=1):
        return (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == name and len(node.args) == given
                and not node.keywords and isinstance(node.args[0], kinds))

    def assign(self, x, value):
        if not isinstance(value, (ast.Name, ast.Constant, ast.BinOp, ast.Compare, ast.BoolOp, ast.UnaryOp)) and x in names_in(value):
            no(value, f"{x} is computed from itself")
        if isinstance(value, ast.ListComp):
            return [("set", x, ("empty",))] + self.comprehension(value, lambda e: [("append", x, e)])
        if self.is_call(value, "list", ast.Name):
            kind, xs = self.iterated(value.args[0])
            item = self.new("item")
            return [("set", x, ("empty",)), ("each", item, xs, [("append", x, ("var", item))])]
        if self.is_call(value, "sum", ast.GeneratorExp):
            if not (isinstance(value.args[0].elt, ast.Constant) and value.args[0].elt.value == 1):
                no(value, "sum(..) of anything but 1 for ..")
            return [("set", x, ("num", 0))] + self.comprehension(value.args[0], lambda e: [("set", x, ("add", ("var", x), e))])
        if self.is_call(value, "len", ast.ListComp):
            return [("set", x, ("num", 0))] + self.comprehension(value.args[0], lambda e: [("set", x, ("add", ("var", x), ("num", 1)))])
        return [("set", x, self.expr(value))]

    def result(self, value):
        if value is None:
            return [("return", ("none",))]
        negated = isinstance(value, ast.UnaryOp) and isinstance(value.op, ast.Not)
        inner = value.operand if negated else value
        for name in ("any", "all"):
            if self.is_call(inner, name, ast.GeneratorExp):
                found = (name == "any") != negated

                def leave(e):
                    return [("if", e if name == "any" else ("not", e), [("return", ("bool", found))], [])]
                return self.comprehension(inner.args[0], leave, tested=True) + [("return", ("bool", not found))]
        if self.is_call(value, "next", ast.GeneratorExp, 2) and isinstance(value.args[1], (ast.Constant, ast.Name, ast.UnaryOp)):   # what the default is made of is read first
            return self.comprehension(value.args[0], lambda e: [("return", e)]) + self.result(value.args[1])
        if isinstance(value, ast.BoolOp):   # len(xs) == 4 and all(..): the first part itself if that decides
            last = value.values[-1].operand if isinstance(value.values[-1], ast.UnaryOp) else value.values[-1]
            if self.is_call(last, "any", ast.GeneratorExp) or self.is_call(last, "all", ast.GeneratorExp):
                first = value.values[0] if len(value.values) == 2 else ast.copy_location(ast.BoolOp(value.op, value.values[:-1]), value)
                decides = self.test(first) if isinstance(value.op, ast.Or) else ("not", self.test(first))
                return [("if", decides, [("return", self.expr(first))], [])] + self.result(value.values[-1])
        if isinstance(value, ast.ListComp) or (isinstance(value, ast.Call) and not self.is_call(value, "len", ast.Name)):
            x = self.new("result")
            return self.assign(x, value) + [("return", ("var", x))]
        return [("return", self.expr(value))]

    # ---- expressions

    def expr(self, e, tested=False):
        if isinstance(e, ast.Constant):
            if e.value is None:
                return ("none",)
            if type(e.value) in (int, bool):
                return ("bool" if type(e.value) is bool else "num", e.value)
            if type(e.value) is str:
                return ("str", e.value)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub) and isinstance(e.operand, ast.Constant) and type(e.operand.value) is int:
            return ("num", -e.operand.value)
        if isinstance(e, ast.Name):
            name = self.names.get(e.id, e.id)
            if name in self.params or name in self.free or e.id in self.names or e.id in self.locals:
                return ("var", name)
            if e.id in self.module.constants:
                value = self.module.constants[e.id]
                return ("bool" if type(value) is bool else "str" if type(value) is str else "num", value)
            no(e, f"the name {e.id}")
        if isinstance(e, ast.List) and not e.elts:
            return ("empty",)
        if self.is_call(e, "len", ast.Name):
            return ("len", self.names.get(e.args[0].id, e.args[0].id))
        if isinstance(e, ast.Subscript) and isinstance(e.value, ast.Name) and not isinstance(e.slice, ast.Slice):
            return ("at", self.names.get(e.value.id, e.value.id), self.expr(e.slice))
        if isinstance(e, ast.BinOp) and isinstance(e.op, (ast.Add, ast.Sub)):
            return ("add" if isinstance(e.op, ast.Add) else "sub", self.expr(e.left), self.expr(e.right))
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            return ("not", self.test(e.operand))
        if isinstance(e, ast.BoolOp):   # as a value, `xs or b` is the list, so only a test takes the truth of its parts
            parts = [(self.test if tested else self.expr)(v) for v in e.values]
            out = parts[-1]
            for part in reversed(parts[:-1]):
                out = ("and" if isinstance(e.op, ast.And) else "or", part, out)
            return out
        if isinstance(e, ast.Compare):
            return self.compare(e)
        no(e, f"{type(e).__name__}: {ast.unparse(e)[:60]}")

    def compare(self, e):
        left, out = e.left, []
        for op, right in zip(e.ops, e.comparators):
            if isinstance(op, (ast.In, ast.NotIn)) and isinstance(right, (ast.Tuple, ast.List, ast.Set)) and right.elts:
                if any(isinstance(n, ast.Subscript) for item in right.elts[1:] for n in ast.walk(item)):
                    no(e, "xs[..] in a tuple, as Python reads it even if an earlier item is the one")
                one = None
                for item in reversed(right.elts):
                    same = ("cmp", "==", self.expr(left), self.expr(item))
                    one = same if one is None else ("or", same, one)
                out.append(one if isinstance(op, ast.In) else ("not", one))
            elif type(op) in OPS:
                out.append(("cmp", OPS[type(op)], self.expr(left), self.expr(right)))
            else:
                no(e, f"comparison {ast.unparse(e)[:60]}")
            left = right
        result = out[-1]
        for part in reversed(out[:-1]):
            result = ("and", part, result)
        return result

    def test(self, e):
        """An expression whose truth is tested; types() makes sure that it is a bool or a list."""
        return ("truth", self.expr(e, tested=True))


def walk(body):
    """Every statement, in order."""
    for s in body:
        yield s
        for part in s[1:]:
            if isinstance(part, list):
                yield from walk(part)


def parts(s):
    """The expressions of one statement."""
    return [p for p in s[1:] if isinstance(p, tuple)]


def subexpressions(e):
    yield e
    for p in e[1:]:
        if isinstance(p, tuple):
            yield from subexpressions(p)


class Types:
    """Give every variable a type, or refuse."""

    def __init__(self, reader, constants, codes):
        self.reader, self.types, self.assumed, self.codes = reader, {}, [], codes
        self.textual, self.only_equal = set(), not reader.free
        self.sources = {}    # variable -> the names that its items come from
        for s in walk(reader.body):
            if s[0] == "each":
                self.sources.setdefault(s[1], set()).add(s[2])
            elif s[0] in ("set", "append") and s[2][0] in ("var", "at"):
                self.sources.setdefault(s[1], set()).add(s[2][1])
        expressions = [e for s in walk(reader.body) for p in parts(s) for e in subexpressions(p)]
        lists = {s[2] for s in walk(reader.body) if s[0] in ("each", "range")} | {e[1] for e in expressions if e[0] in ("len", "at")}
        tests = {e[1][1] for e in expressions if e[0] == "truth" and e[1][0] == "var"}
        for e in expressions:   # x == True
            if e[0] == "cmp" and "bool" in (e[2][0], e[3][0]):
                tests |= {p[1] for p in e[2:] if p[0] == "var"}
        known = {"int": "int", "bool": "bool", "list[int]": "list", "sequence[int]": "list", "str": "str", "list[str]": "strs", "sequence[str]": "strs"}
        self.guessed = []
        for p in reader.params:
            if p in reader.annotations:
                if reader.annotations[p] not in known:
                    raise Unsupported(f"parameter {p}: {reader.annotations[p]}")
                self.types[p] = known[reader.annotations[p]]
            else:
                self.types[p] = "list" if p in lists else "bool" if p in tests else "int"
                self.guessed.append(p)
        for c in reader.free:
            self.types[c] = "bool" if type(constants[c]) is bool else "int"
        self.fixed = set(self.types)
        self.wide = set()       # locals that can't be counts
        for _ in range(100):
            before = (dict(self.types), set(self.wide), set(self.textual))
            self.types = {k: v for k, v in self.types.items() if k in self.fixed}
            for p in self.textual & set(self.guessed):
                self.types[p] = {"list": "strs", "int": "str"}.get(self.types[p], self.types[p])
            for _ in range(3):
                self.pass_over(reader.body, strict=False)
            if before == (self.types, self.wide, self.textual):
                break
        self.results = set()
        self.body = self.pass_over(reader.body, strict=True)
        words = {"list": "a list of ints", "bool": "a bool", "int": "an int", "str": "a string", "strs": "a list of strings"}
        if self.only_equal:
            words.update(list="a list of ints and strings", int="an int or a string")
        # Python doesn't hold anyone to an annotation: def f(a: bool = 5) runs
        self.assumed = [f"{p} is {words[self.types[p]]} ({'it has no annotation' if p in self.guessed else 'as its annotation says'})"
                        for p in [*self.guessed, *(p for p in reader.annotations if p in self.types and p not in self.guessed)]]

    def text(self, e):
        """The value of `e` is a string, so what it comes from holds strings."""
        todo = {e[1]} if e[0] in ("var", "at") else set()
        while todo:
            x = todo.pop()
            if x not in self.textual:
                self.textual.add(x)
                todo |= self.sources.get(x, set())

    def local(self, x, t):
        if t == "list" and x in self.textual:
            t = "strs"
        if x not in self.types:
            self.types[x] = "int" if x in self.wide and t == "count" else t
        elif {self.types[x], t} == {"list", "strs"}:
            self.textual.add(x)
        elif self.types[x] != t:
            if {self.types[x], t} != {"int", "count"}:
                raise Unsupported(f"{x} is {self.types[x]} in one place and {t} in another")
            self.wide.add(x)

    def pass_over(self, body, strict):
        out = []
        for s in body:
            if s[0] in ("set", "append", "return") and s[-1][0] == "num" and (s[0] != "set" or self.types.get(s[1]) == "int"):
                self.only_equal = False    # a number of the code's own among the caller's values
            if s[0] == "set":
                t, e = self.of(s[2], strict)
                if t in ("none", None) and strict:
                    raise Unsupported(f"{s[1]} is set to None or to something of no known type")
                if strict and t in LISTS and s[2][0] == "var" and s[2][1] != s[1]:   # what happens to one happens to both
                    raise Unsupported(f"{s[1]} is a second name for the list {s[2][1]}")
                if t:
                    self.local(s[1], t)
                out.append(("set", s[1], e))
            elif s[0] == "append":
                t, e = self.of(s[2], strict)
                if t == "str":
                    self.textual.add(s[1])
                if strict and (self.types.get(s[1]), t) not in (("list", "int"), ("list", "count"), ("strs", "str")):
                    raise Unsupported(f"append to {s[1]}")
                if strict and t == "count" and s[2][0] != "num":
                    raise Unsupported(f"{s[1]} gets a count")
                out.append(("append", s[1], e))
            elif s[0] == "if":
                out.append(("if", self.bool(s[1], strict), self.pass_over(s[2], strict), self.pass_over(s[3], strict)))
            elif s[0] == "while":
                out.append(("while", self.bool(s[1], strict), self.pass_over(s[2], strict)))
            elif s[0] in ("each", "range"):
                if strict and self.types.get(s[2]) not in LISTS:
                    raise Unsupported(f"a loop over {s[2]}, which is not a list")
                self.local(s[1], "count" if s[0] == "range" else "str" if self.types.get(s[2]) == "strs" else "int")
                out.append((s[0], s[1], s[2], self.pass_over(s[3], strict)))
            elif s[0] == "return":
                t, e = self.of(s[1], strict)
                if strict:
                    if s[1][0] == "var" and s[1][1] in self.fixed and t in LISTS:
                        raise Unsupported(f"returns {s[1][1]} itself, not a new list")
                    self.results.add("lit" if s[1][0] == "num" and s[1][1] >= 0 else "[]" if s[1][0] == "empty" else t)
                out.append(("return", e))
            else:
                out.append(s)
        return out

    def bool(self, e, strict):
        t, out = self.of(e, strict)
        if strict and t != "bool":
            raise Unsupported(f"a test on {t}")
        return out

    def of(self, e, strict):
        """(type or None, the expression without `truth`)"""
        kind = e[0]
        if kind == "num":
            return ("count" if e[1] >= 0 else "int"), e
        if kind == "bool":
            return "bool", e
        if kind == "str":
            return "str", ("num", self.codes.setdefault(e[1], len(self.codes)))
        if kind == "none":
            return "none", e
        if kind == "empty":
            return "list", e
        if kind == "var":
            return self.types.get(e[1]), e
        if kind == "len":
            if strict and self.types.get(e[1]) not in LISTS:
                raise Unsupported(f"len of {e[1]}")
            return "count", e
        if kind == "at":
            t, index = self.of(e[2], strict)
            if strict and (self.types.get(e[1]) not in LISTS or t not in ("int", "count")):
                raise Unsupported(f"{e[1]}[..]")
            return "str" if self.types.get(e[1]) == "strs" else "int", ("at", e[1], index)
        if kind == "truth":
            t, inner = self.of(e[1], strict)
            if t in LISTS:
                if inner[0] != "var":
                    raise Unsupported("a test on a list that has no name")
                return "bool", ("cmp", "!=", ("len", inner[1]), ("num", 0))
            if strict and t != "bool":
                raise Unsupported(f"the truth of a value of type {t}")
            return "bool", inner
        if kind in ("and", "or"):
            return "bool", (kind, self.bool(e[1], strict), self.bool(e[2], strict))
        if kind == "not":
            return "bool", ("not", self.bool(e[1], strict))
        (t1, a), (t2, b) = self.of(e[-2], strict), self.of(e[-1], strict)
        if kind == "cmp":
            if t1 == t2 == "bool" and "bool" in (a[0], b[0]) and e[1] in ("==", "!="):   # x == True
                value, other = (a[1], b) if a[0] == "bool" else (b[1], a)
                return "bool", other if value == (e[1] == "==") else ("not", other)
            if "str" in (t1, t2) and e[1] in ("==", "!="):
                self.text(e[2])
                self.text(e[3])
                if t1 == t2:
                    return "bool", ("cmp", e[1], a, b)
            if "int" in (t1, t2) and (e[1] not in ("==", "!=") or "num" in (a[0], b[0])):
                self.only_equal = False
            if strict and not {t1, t2} <= {"int", "count"}:
                raise Unsupported(f"{e[1]} between {t1} and {t2}")
            if {t1, t2} == {"int", "count"}:
                for t, x in ((t1, a), (t2, b)):
                    if t == "count" and x[0] == "var" and x[1] not in self.fixed:
                        self.wide.add(x[1])
            return "bool", ("cmp", e[1], a, b)
        if "int" in (t1, t2):
            self.only_equal = False
        if strict and not {t1, t2} <= {"int", "count"}:
            raise Unsupported(f"+ or - between {t1} and {t2}")
        return ("count" if t1 == t2 == "count" and kind == "add" else None if None in (t1, t2) else "int"), (kind, a, b)


def always_leaves(body):
    return any(s[0] in ("return", "break", "continue") or (s[0] == "if" and always_leaves(s[2]) and always_leaves(s[3])) for s in body)


def reachable(body):
    """The body without what comes after a statement that always leaves."""
    out = []
    for s in body:
        if s[0] == "if":
            s = ("if", s[1], reachable(s[2]), reachable(s[3]))
        elif s[0] in ("while", "each", "range"):
            s = (*s[:-1], reachable(s[-1]))
        out.append(s)
        if always_leaves([s]):
            break
    return out


def check_defined(body, known):
    """Refuse a read of a variable that may not be set.  Returns what is set after the body, or None if it never gets there."""
    known = set(known)
    for s in body:
        for p in parts(s):
            for e in subexpressions(p):
                if e[0] in ("var", "len", "at") and e[1] not in known:
                    raise Unsupported(f"{e[1]} may be read before it is set")
        if s[0] == "append" and s[1] not in known:
            raise Unsupported(f"{s[1]} may be read before it is set")
        if s[0] == "set":
            known.add(s[1])
        elif s[0] == "if":
            sides = [k for k in (check_defined(s[2], known), check_defined(s[3], known)) if k is not None]
            if not sides:
                return None
            known = set.intersection(*sides)
        elif s[0] == "while":
            check_defined(s[2], known)
        elif s[0] in ("each", "range"):
            check_defined(s[3], known | {s[1]})
        elif s[0] in ("return", "break", "continue"):
            return None
    return known


def read(module, name, free=(), codes=None):
    """The function as a tree.  `codes` numbers the strings; two versions have to share it.  `free` are module constants to treat as unknown, as the proof then holds for any value."""
    reader = Reader(module, name, tuple(free))
    reader.body = reachable(reader.body)
    if not always_leaves(reader.body):
        reader.body = reader.body + [("return", ("none",))]
    types = Types(reader, module.constants, {} if codes is None else codes)
    strings = {x for x, t in types.types.items() if t in ("str", "strs")}
    erased = {x: {"str": "int", "strs": "list"}.get(t, t) for x, t in types.types.items()}
    params = [(p, erased[p]) for p in (*reader.params, *free)]
    check_defined(types.body, dict(params))
    results = types.results - {"lit", "[]"} or ({"list"} if "[]" in types.results else {"count"})
    if results & {"str", "strs"}:
        if results - {"str", "strs", "none"} or "lit" in types.results or len(results & {"str", "strs"}) > 1:
            raise Unsupported("returns strings and other values")
        strings.add("")
        results = {{"str": "int", "strs": "list"}.get(t, t) for t in results}
    if not all(re.fullmatch(r"[A-Za-z0-9_]+", x) for x in types.types):
        raise Unsupported("names with letters outside a-z")
    if results == {"none", "int"}:
        result = "opt"
    elif len(results) == 1 and results != {"none"}:
        result = results.pop()
    else:
        raise Unsupported("returns " + " and ".join(sorted(results)))
    if ("lit" in types.results and result in ("bool", "list")) or ("[]" in types.results and result != "list"):
        raise Unsupported(f"returns {result} and a number or a list")
    return Function(name, params, types.body, result, erased, types.assumed, strings & {*reader.params, ""}, types.only_equal)


def constants_read(module, name):
    """The module constants that a function's tree depends on."""
    node = module.functions.get(name)
    used, todo, seen = set(), [node], set()
    while todo:
        node = todo.pop()
        if node is None or node.name in seen:
            continue
        seen.add(node.name)
        own = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {a.arg for a in ast.walk(node) if isinstance(a, ast.arg)}
        used |= (names_in(node) - own) & set(module.constants)
        todo += [module.functions[n] for n in names_in(node) & set(module.functions)]
    return used


def literals(body):
    return {e[1] for s in walk(body) for p in parts(s) for e in subexpressions(p) if e[0] == "num"}
