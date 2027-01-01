"""tq converge: do all replicas end up the same, whatever order the updates arrive in?

  tq converge FILE.py FUNCTION
  tq converge FILE.py CLASS.METHOD --parts clock:int,host:str

FUNCTION is the Python function by which one replica takes in an update.  It has one of two forms, by what it returns:

  merge(mine, other) -> the value to keep, one int
  wins(ts, node, other_ts, other_node) -> bool, whether one of two updates beats the other: first all the parts of one update,
                                          then the same parts of the other one, in the same order

CLASS.METHOD compares two updates, like __lt__ or __gt__.  A @dataclass(order=True) has these, and needs no --parts.  --parts names what there is to one: self.clock or self[0] is the first part.

Updates may arrive late, twice, in any order, or through another replica.

1. TLC runs two replicas on every choice of three small updates and every such order.  If the replicas can have had the same
   updates and yet differ, the steps to that are shown, and the real function is run through them in Python.
2. If not, the laws that make it so are proved by Rattle for every int: merge is commutative, associative and idempotent, or wins
   is an order in which one of two different updates always wins.  From these it follows for any number of replicas and updates.

Exit status: 0 proved, 1 replicas can differ, 2 the tool could not run, 3 not proved or not covered."""
import argparse
import ast
import copy
import itertools
import keyword
import os
import random
import re
import subprocess
import sys
import tempfile

from . import rattle, tla, tried
from .model import Module, Unsupported, constants_read, read

MOST_PATHS = 40


def python(e, names):
    """An expression of the reader as Python, with other expressions for its variables."""
    kind = e[0]
    if kind in ("num", "bool"):
        return f"({e[1]})" if kind == "num" and e[1] < 0 else str(e[1])
    if kind == "var":
        return names[e[1]]
    if kind == "not":
        return f"(not {python(e[1], names)})"
    if kind in ("and", "or", "cmp", "add", "sub"):
        sign = {"add": "+", "sub": "-", "cmp": e[1]}.get(kind, kind)
        return f"({python(e[-2], names)} {sign} {python(e[-1], names)})"
    raise Unsupported(f"{kind} in a function that decides between updates")


class Inline:
    """What a method calls of its own class, written out where it is called: `self._key()` and `self.min`, if that is a property, as long as they only return something; and `return self._cmp(other) < 0`
    as the body of _cmp, each of whose answers is then compared"""
    SIGNS = {ast.Lt: "__lt__", ast.LtE: "__le__", ast.Gt: "__gt__", ast.GtE: "__ge__", ast.Eq: "__eq__", ast.NotEq: "__ne__"}

    def __init__(self, owner):
        self.defs, self.used, self.deep, self.count = {f.name: f for f in owner.body if isinstance(f, ast.FunctionDef)}, [], 0, 0

    def helper(self, name, arguments):
        f = self.defs.get(name)
        if not f:
            return None
        a, kind = f.args, [ast.unparse(d) for d in f.decorator_list]
        if kind != (["property"] if arguments == 0 else []) or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg or a.defaults or len(a.args) != max(arguments, 1):
            return None
        return f, [x.arg for x in a.args], [x for x in f.body if not (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant))]

    def rename(self, node, names):
        class Other(ast.NodeTransformer):
            def visit_Name(self, n):
                return ast.copy_location(ast.Name(names.get(n.id, n.id), n.ctx), n)
        return Other().visit(copy.deepcopy(node))

    def enter(self, f):
        if f.name not in [u.name for u in self.used]:
            self.used.append(f)
        self.deep += 1
        if self.deep > 8:
            raise Unsupported(f"{f.name} calls itself, or others too deeply")

    def value(self, e, both):
        """An expression, with what it asks of one of the two updates written out"""
        outer = self

        class Value(ast.NodeTransformer):
            def one(self, node, who, name, arguments):
                found = outer.helper(name, arguments) if who in both else None
                if not found or len(found[2]) != 1 or not isinstance(found[2][0], ast.Return) or not found[2][0].value:
                    return None
                f, (me,), (only,) = found
                outer.enter(f)
                out = outer.value(outer.rename(only.value, {me: who}), both)
                outer.deep -= 1
                return ast.copy_location(out, node)

            def visit_Attribute(self, node):
                name = node.value.id if isinstance(node.value, ast.Name) else None
                return name and self.one(node, name, node.attr, 0) or self.generic_visit(node)

            def visit_Call(self, node):
                f = node.func
                if isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name) and not node.args and not node.keywords and (out := self.one(node, f.value.id, f.attr, 1)):
                    return out
                return self.generic_visit(node)
        return Value().visit(e)

    def compared(self, name, e, both):
        """(the body of the helper that `e` calls with the two updates)"""
        if not (isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and isinstance(e.func.value, ast.Name) and e.func.value.id in both and len(e.args) == 1 and not e.keywords
                and isinstance(e.args[0], ast.Name) and e.args[0].id in both):
            return None
        found = self.helper(e.func.attr, 2)
        if not found:
            return None
        f, (me, other), body = found
        self.count += 1
        own = {n.id for n in ast.walk(f) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
        names = {n: f"{n}_{self.count}" for n in own} | {me: e.func.value.id, other: e.args[0].id}
        if {me, other} & own:
            raise Unsupported(f"{f.name} sets one of its parameters")
        return f, [self.rename(x, names) for x in body]

    def answer(self, e, both, test):
        """The statements that return `e`, or what comes of comparing it, by `test`, a sign and a number"""
        if isinstance(e, ast.Compare) and len(e.ops) == 1 and not test and isinstance(e.comparators[0], ast.Constant) and type(e.comparators[0].value) is int and type(e.ops[0]) in self.SIGNS \
                and isinstance(e.left, (ast.Call, ast.IfExp)):
            if any(self.compared(None, x, both) for x in ast.walk(e.left)):
                return self.answer(e.left, both, (e.ops[0], e.comparators[0]))
        if isinstance(e, ast.IfExp) and (test or any(self.compared(None, x, both) for x in ast.walk(e))):
            return [ast.If(self.value(e.test, both), self.answer(e.body, both, test), self.answer(e.orelse, both, test))]
        found = self.compared(None, e, both)
        if found:
            self.enter(found[0])
            out = self.body(found[1], both, test)
            self.deep -= 1
            return out
        e = self.value(e, both)
        if test:
            try:
                known = ast.literal_eval(e)
            except (ValueError, TypeError):
                known = None
            if isinstance(e, ast.Name) and e.id == "NotImplemented" or known is None and isinstance(e, ast.Constant):
                raise Unsupported("a helper that compares gives something other than a number")
            sign, limit = test
            e = ast.Constant(getattr(known, self.SIGNS[type(sign)])(limit.value)) if type(known) is int else ast.Compare(e, [sign], [limit])
        return [ast.Return(e)]

    def body(self, statements, both, test=None):
        out = []
        for x in statements:
            if isinstance(x, ast.Return) and x.value:
                out += self.answer(x.value, both, test)
            elif isinstance(x, ast.If):
                out.append(ast.copy_location(ast.If(self.value(x.test, both), self.body(x.body, both, test), self.body(x.orelse, both, test)), x))
            elif test and any(isinstance(n, ast.Return) for n in ast.walk(x)):
                raise Unsupported("a helper that compares has a loop or a try")
            else:
                out.append(self.value(x, both))
        return out


class Alike(ast.NodeTransformer):
    """`isinstance(other, Timestamp)` in a method of Timestamp, as both updates are one: True, and what is left of the code then"""
    def __init__(self, me, other, owner):
        self.me, self.other, self.owner, self.used = me, other, owner, False

    def own(self, e):
        return ast.unparse(e) in (self.owner, f"{self.me}.__class__", f"type({self.me})") or isinstance(e, ast.Tuple) and any(self.own(x) for x in e.elts)

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id == "isinstance" and len(node.args) == 2 and not node.keywords and ast.unparse(node.args[0]) == self.other and self.own(node.args[1]):
            self.used = True
            return ast.copy_location(ast.Constant(True), node)
        return node

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        known = isinstance(node.op, ast.Not) and isinstance(node.operand, ast.Constant) and isinstance(node.operand.value, bool)
        return ast.copy_location(ast.Constant(not node.operand.value), node) if known else node

    def block(self, body):
        out = []
        for s in body:
            s = self.visit(s)
            if isinstance(s, ast.If) and isinstance(s.test, ast.Constant) and isinstance(s.test.value, bool):
                out += s.body if s.test.value else s.orelse
            else:
                out.append(s)
            if out and isinstance(out[-1], ast.Return):
                break
        return out

    def visit_If(self, node):
        node.test, node.body, node.orelse = self.visit(node.test), self.block(node.body) or [ast.Pass()], self.block(node.orelse)
        return node


class Parts(ast.NodeTransformer):
    """self.clock, self[0] and the same of the other update as parameters"""
    def __init__(self, owners, parts):
        self.owners, self.parts = owners, parts

    def part(self, node, owner, at):
        return ast.copy_location(ast.Name(f"{self.owners[owner]}{self.parts[at]}", ast.Load()), node)

    def visit_Attribute(self, node):
        if isinstance(node.value, ast.Name) and node.value.id in self.owners and isinstance(node.ctx, ast.Load):
            if node.attr not in self.parts:
                raise Unsupported(f"it uses {ast.unparse(node)}, which --parts doesn't name")
            return self.part(node, node.value.id, self.parts.index(node.attr))
        return self.generic_visit(node)

    def visit_Subscript(self, node):
        if isinstance(node.value, ast.Name) and node.value.id in self.owners and isinstance(node.ctx, ast.Load):
            at = node.slice.value if isinstance(node.slice, ast.Constant) else None
            if type(at) is not int or not 0 <= at < len(self.parts):
                raise Unsupported(f"it uses {ast.unparse(node)}, which --parts doesn't name")
            return self.part(node, node.value.id, at)
        return self.generic_visit(node)

    def visit_Call(self, node):
        """self.name.__lt__(other.name) is self.name < other.name, as the two are of one type"""
        self.generic_visit(node)
        f, signs = node.func, {"__lt__": ast.Lt, "__le__": ast.LtE, "__gt__": ast.Gt, "__ge__": ast.GtE, "__eq__": ast.Eq, "__ne__": ast.NotEq}
        if isinstance(f, ast.Attribute) and f.attr in signs and isinstance(f.value, ast.Name) and len(node.args) == 1 and not node.keywords and isinstance(node.args[0], ast.Name):
            a, b = f.value.id, node.args[0].id
            if any({a, b} == {o + p for o in self.owners.values()} for p in self.parts):
                return ast.copy_location(ast.Compare(f.value, [signs[f.attr]()], [node.args[0]]), node)
        return node

    def visit_Name(self, node):
        if node.id in self.owners:
            raise Unsupported(f"it uses {node.id} as a whole")
        return node


class Maybe(ast.NodeTransformer):
    """Parts that can be None, as two: whether it is None, and what it is, which is 0 if it is None.  Any use but these has to come after a look whether it is None, or the method raises, which `agrees` sees"""
    def __init__(self, flags):
        self.flags = flags   # {my_number: my_number_none}

    def flag(self, e):
        return ast.Name(self.flags[e.id], ast.Load()) if isinstance(e, ast.Name) and e.id in self.flags else None

    def visit_Compare(self, node):
        if any(isinstance(x, ast.Tuple) and any(self.flag(e) for e in x.elts) for x in (node.left, *node.comparators)):
            raise Unsupported("it compares a tuple with a part that can be None")
        if len(node.ops) != 1 or not isinstance(op := node.ops[0], (ast.Is, ast.IsNot, ast.Eq, ast.NotEq)):
            return node
        a, b = node.left, node.comparators[0]
        none = lambda e: isinstance(e, ast.Constant) and e.value is None   # noqa: E731
        if none(a):
            a, b = b, a
        x, y = self.flag(a), self.flag(b)
        if none(b) and x:
            same = x
        elif isinstance(op, (ast.Eq, ast.NotEq)) and (x or y):
            same = ast.Compare(a, [ast.Eq()], [b])
            if x and y:
                same = ast.BoolOp(ast.Or(), [ast.BoolOp(ast.And(), [x, y]), ast.BoolOp(ast.And(), [ast.UnaryOp(ast.Not(), x), ast.UnaryOp(ast.Not(), y), same])])
            else:
                same = ast.BoolOp(ast.And(), [ast.UnaryOp(ast.Not(), x or y), same])
        else:
            return node
        return ast.copy_location(same if isinstance(op, (ast.Is, ast.Eq)) else ast.UnaryOp(ast.Not(), same), node)


def split(body, parts):
    """The statements with `a, b = x, y` as one assignment each, and `try` without its handlers: what may stand in there when the
    reader is done, comparisons of ints and of texts, raises nothing."""
    out = []
    for s in body:
        if isinstance(s, ast.Try) and not s.orelse and not s.finalbody:
            out += split(s.body, parts)
        elif isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Tuple) and isinstance(s.value, ast.Tuple) \
                and len(s.targets[0].elts) == len(s.value.elts) and all(isinstance(t, ast.Name) for t in s.targets[0].elts):
            names = {t.id for t in s.targets[0].elts}
            if names & {n.id for n in ast.walk(s.value) if isinstance(n, ast.Name)}:
                raise Unsupported("an assignment that swaps variables")
            out += [ast.copy_location(ast.Assign([t], v), s) for t, v in zip(s.targets[0].elts, s.value.elts)]
        else:
            if isinstance(s, ast.If):
                s.body, s.orelse = split(s.body, parts), split(s.orelse, parts)
            out.append(s)
    return out


def ordered(text, name):
    """(the file with the __lt__ or the like that a @dataclass(order=True) gets from Python written out, its parts), or None"""
    owner, called = name.split(".", 1)
    sign = {"__lt__": "<", "__le__": "<=", "__gt__": ">", "__ge__": ">="}.get(called)
    tree = ast.parse(text)
    found = [c for c in tree.body if isinstance(c, ast.ClassDef) and c.name == owner]
    if len(found) != 1 or not sign or any(isinstance(f, ast.FunctionDef) and f.name == called for f in found[0].body):
        return None
    c = found[0]
    if len(c.decorator_list) != 1 or c.bases or c.keywords or not isinstance(d := c.decorator_list[0], ast.Call) or ast.unparse(d.func) not in ("dataclass", "dataclasses.dataclass") \
            or not any(k.arg == "order" and isinstance(k.value, ast.Constant) and k.value.value is True for k in d.keywords):
        return None
    fields = [f for f in c.body if isinstance(f, ast.AnnAssign)]
    parts = [(ast.unparse(f.target), ast.unparse(f.annotation).strip("'\"")) for f in fields]
    if not parts or any(t not in ("int", "bool", "str", "float") for _, t in parts) or any(f.value is not None and not isinstance(f.value, ast.Constant) for f in fields):
        raise Unsupported(f"{owner} has fields that are not plain ints, bools, strs or floats")
    both = ["(" + ", ".join(f"{x}.{p}" for p, _ in parts) + ",)" for x in ("self", "other")]
    c.body.append(ast.parse(f"def {called}(self, other):\n    return {both[0]} {sign} {both[1]}").body[0])
    return ast.unparse(ast.fix_missing_locations(tree)), parts


def method(text, name, parts):
    """(a module with the method as a function of the parts of both updates, its name there, the method as it is but for a look whether the other one is of its class)"""
    owner, called = name.split(".", 1)
    found = [(c, f) for c in ast.walk(ast.parse(text)) if isinstance(c, ast.ClassDef) and c.name == owner
             for f in c.body if isinstance(f, ast.FunctionDef) and f.name == called]
    if len(found) != 1:
        raise Unsupported(f"the file has {len(found) or 'no'} {name}")
    (home, node), = found
    a = node.args
    if node.decorator_list or len(a.args) != 2 or a.posonlyargs or a.kwonlyargs or a.vararg or a.kwarg or a.defaults:
        raise Unsupported("a method has to take self and the other update, and have no decorator")
    for x in a.args:
        x.annotation = None
    node.returns = None
    names = [p for p, _ in parts]
    if not any(isinstance(n, ast.Name) and n.id == "isinstance" and not isinstance(n.ctx, ast.Load) or getattr(n, "name", None) == "isinstance" for n in ast.walk(ast.parse(text))):
        for f in home.body:
            if isinstance(f, ast.FunctionDef) and len(f.args.args) == 2:
                alike = Alike(f.args.args[0].arg, f.args.args[1].arg, owner)
                f.body, f.alike = alike.block(f.body), alike.used
    inline = Inline(home)
    written = inline.body(copy.deepcopy(node.body), [x.arg for x in a.args])
    original = ast.unparse(node)
    if inline.used:
        for f in inline.used:
            f.returns = None
            for x in f.args.args:
                x.annotation = None
        original = "class Helpers:\n" + "\n".join("    " + line for f in inline.used for line in ast.unparse(f).splitlines()) + "\n" + original
        node.body = written
    if any(getattr(f, "alike", False) for f in (node, *inline.used)) or inline.used:
        original += f"\n# both updates are a {owner}\n"
    owners = {a.args[0].arg: "my_", a.args[1].arg: "other_"}
    used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    if used & {o + p for o in owners.values() for p in names}:
        raise Unsupported("it has a variable with the name of a part")
    body = [Parts(owners, names).visit(s) for s in node.body]
    a.args = [ast.arg(o + p, ast.Name(t, ast.Load())) for o in owners.values() for p, t in spread(parts)]
    node.body, node.returns, node.name = split(body, names), ast.Name("bool", ast.Load()), called.strip("_") + "_"
    aliases = [n for s in ast.walk(node) for n in [s] if isinstance(s, ast.Assign) and isinstance(s.value, ast.Name)]
    stored = [n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
    same = {s.targets[0].id: s.value.id for s in aliases if len(s.targets) == 1 and isinstance(s.targets[0], ast.Name)
            and stored.count(s.targets[0].id) == 1 and s.value.id not in stored and s in node.body}
    if same:   # A for self[0]: `if A:` needs its type

        class Same(ast.NodeTransformer):
            def visit_Name(self, n):
                return ast.copy_location(ast.Name(same.get(n.id, n.id), n.ctx), n) if isinstance(n.ctx, ast.Load) else n
        node.body = [Same().visit(s) for s in node.body if not (isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id in same)]
    flags = {o + p: o + p + "_none" for o in owners.values() for p, t in parts if t.endswith("?")}
    if flags:
        if used & set(flags.values()) or set(flags.values()) & {o + p for o in owners.values() for p in names}:
            raise Unsupported("it has a variable with the name of a part")
        node.body = [Maybe(flags).visit(s) for s in node.body]
    return ast.unparse(ast.fix_missing_locations(node)) + "\n", node.name, original


def spread(parts):
    """number:int? as number_none:bool,number:int"""
    return [x for p, t in parts for x in ([(p + "_none", "bool"), (p, t[:-1])] if t.endswith("?") else [(p, t)])]


def texts_stay(e, texts):
    """Whether texts are only compared with texts, and floats with floats.  Gives which of them `e` itself is, or None."""
    if e[0] == "var":
        return texts.get(e[1])
    inside = [texts_stay(p, texts) for p in e if isinstance(p, tuple)]
    if any(inside) and (e[0] != "cmp" or len(set(inside)) != 1):
        raise Unsupported(f"it does more with a {'text' if 'str' in inside else 'float'} than compare one with another")
    return None


class Plain(ast.NodeTransformer):
    """What the reader doesn't take as what it does: max(a, b) and min(a, b), tuples that are compared, `if clock:` for an
    int, and texts and floats as ints, as whatever only compares them with each other can't tell any few of them from ints.  Every law is
    tried against the function as it was."""
    def __init__(self, module, ints, bools=()):
        self.taken, self.ints, self.bools = module.top, ints, bools

    def truth(self, e):
        if isinstance(e, ast.Name) and e.id in self.ints:
            return ast.copy_location(ast.Compare(e, [ast.NotEq()], [ast.Constant(0)]), e)
        if isinstance(e, ast.BoolOp):
            e.values = [self.truth(v) for v in e.values]
        elif isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            e.operand = self.truth(e.operand)
        return e

    def visit_If(self, node):
        self.generic_visit(node)
        node.test = self.truth(node.test)
        return node

    visit_IfExp = visit_If

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in {"max", "min"} - self.taken and len(node.args) == 2 and not node.keywords and not any(isinstance(a, ast.Starred) for a in node.args):
            a, b = node.args
            first = ast.Compare(copy.deepcopy(a), [ast.GtE() if node.func.id == "max" else ast.LtE()], [copy.deepcopy(b)])
            return ast.copy_location(ast.IfExp(first, a, b), node)
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        x, y = node.left, node.comparators[0]
        if len(node.ops) == 1 and isinstance(node.ops[0], (ast.Eq, ast.NotEq)) and all(isinstance(e, ast.Name) and e.id in self.bools for e in (x, y)):
            same = ast.BoolOp(ast.Or(), [ast.BoolOp(ast.And(), [x, y]), ast.BoolOp(ast.And(), [ast.UnaryOp(ast.Not(), copy.deepcopy(x)), ast.UnaryOp(ast.Not(), copy.deepcopy(y))])])
            return ast.copy_location(same if isinstance(node.ops[0], ast.Eq) else ast.UnaryOp(ast.Not(), same), node)
        if len(node.ops) != 1 or not all(isinstance(x, ast.Tuple) and x.elts for x in (node.left, node.comparators[0])):
            return node
        pairs, op = list(zip(node.left.elts, node.comparators[0].elts)), node.ops[0]
        if len(node.left.elts) != len(node.comparators[0].elts) or type(op) not in (ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.Eq, ast.NotEq):
            return node
        cmp = lambda x, sign, y: ast.Compare(copy.deepcopy(x), [sign], [copy.deepcopy(y)])   # noqa: E731
        if isinstance(op, (ast.Eq, ast.NotEq)):
            out = ast.BoolOp(ast.And() if isinstance(op, ast.Eq) else ast.Or(), [cmp(x, type(op)(), y) for x, y in pairs])
        else:   # the first parts that differ decide, and the last ones if none does
            strict = ast.Lt if isinstance(op, (ast.Lt, ast.LtE)) else ast.Gt
            out = cmp(pairs[-1][0], op, pairs[-1][1])
            for x, y in reversed(pairs[:-1]):
                out = ast.BoolOp(ast.Or(), [cmp(x, strict(), y), ast.BoolOp(ast.And(), [cmp(x, ast.Eq(), y), out])])
        return ast.copy_location(out.values[0] if isinstance(out, ast.BoolOp) and len(out.values) == 1 else out, node)


def plain(module, name):
    """(the module with the function in plain terms, {its parameters that are texts or floats: which})"""
    kind = lambda a: ast.unparse(a).strip("'\"") if a else ""   # noqa: E731
    module.function(name)
    tree = copy.deepcopy(module.tree)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    texts = [p for p in node.args.args if kind(p.annotation) in ("str", "float")]
    kinds = {p.arg: kind(p.annotation) for p in texts}
    for p in texts:
        p.annotation = ast.Name("int", ast.Load())
    if kind(node.returns) in kinds.values():
        node.returns = ast.Name("int", ast.Load())
    stored = {n.id for n in ast.walk(node) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)}
    ints = {p.arg for p in node.args.args if p not in texts and p.annotation and ast.unparse(p.annotation).strip("'\"") == "int"} - stored
    bools = {p.arg for p in node.args.args if kind(p.annotation) == "bool"} - stored
    node.body = [Plain(module, ints, bools).visit(s) for s in node.body]
    return Module(ast.unparse(ast.fix_missing_locations(tree))), kinds


def equal(x, y, kind):
    """x == y, for two bools in the words that the provers take"""
    return f"(({x} and {y}) or (not {x} and not {y}))" if kind == "bool" else f"{x} == {y}"


def put(e, env):
    """The expression with the variables that are set so far replaced by what they hold."""
    if e[0] == "var":
        return env.get(e[1], e)
    return tuple(put(p, env) if isinstance(p, tuple) else p for p in e)


def paths(body, env, rest=()):
    """[(the tests that lead there, what is returned)] for a function without loops."""
    if not body:
        if not rest:
            raise Unsupported("it can end without a return")
        return paths(rest[0], env, rest[1:])
    s, more = body[0], body[1:]
    if s[0] == "return":
        if s[1][0] in ("none", "empty"):
            raise Unsupported("it returns None or a list")
        return [((), put(s[1], env))]
    if s[0] == "set":
        return paths(more, {**env, s[1]: put(s[2], env)}, rest)
    if s[0] == "if":
        test, following = put(s[1], env), (more, *rest)
        out = [((t, *c), v) for t, side in ((test, s[2]), (("not", test), s[3])) for c, v in paths(side, env, following)]
        if len(out) > MOST_PATHS:
            raise Unsupported("too many ways through it")
        return out
    raise Unsupported("a loop or a list in a function that decides between updates")


class Rule:
    """The function, read: how many parts an update has, and its ways."""

    def __init__(self, module, name, original=None, called=None, part_names=(), maybe=()):
        self.original, self.called, self.part_names, self.maybe = original, called, part_names, maybe   # maybe: where the parts are that say whether the next one is None
        now, self.texts = plain(module, name)
        f = self.f = read(now, name)
        self.name, self.module, self.names = name, module, [p for p, _ in f.params]
        if f.strings or any(t not in ("int", "bool") for _, t in f.params):
            raise Unsupported("an update has to be made of ints and bools")
        if len(f.params) < 2 or len(f.params) % 2:
            raise Unsupported("it needs the parts of one update and then those of the other, so an even number of parameters")
        self.parts = len(f.params) // 2
        self.types = [t for _, t in f.params[:self.parts]]
        if self.types != [t for _, t in f.params[self.parts:]]:
            raise Unsupported("the two updates have parts of different types")
        self.wins = f.result == "bool" and not (self.parts == 1 and self.types == ["bool"])
        if not self.wins and (self.parts != 1 or f.result not in ("int", "count", "bool")):
            raise Unsupported(f"it returns {f.result}: a merge gives one int for two, and any other function has to return a bool")
        self.paths = paths(f.body, {})
        for tests, v in self.paths:
            for e in (*tests, v):
                if texts_stay(e, self.texts) and (self.wins or e is not v):
                    raise Unsupported("it does more with a text or a float than compare one with another")
        self.hints = [self.texts.get(p, t) for p, t in zip(self.names, self.types)]
        if self.hints != [self.texts.get(p, t) for p, t in zip(self.names[self.parts:], self.types)]:
            raise Unsupported("the two updates have parts of different types")
        self.assumes = [re.sub(r"is an int( or a string)?", "is a text" if self.texts[a.split()[0]] == "str" else "is a float and not nan", a) if a.split()[0] in self.texts else a for a in f.assumed] + [f"nothing changes {c} from {module.constants[c]!r} while the program runs" for c in sorted(constants_read(module, name))]
        if self.wins:
            self.assumes.append(f"{', '.join(self.names[:self.parts])} are all there is to an update: two that are equal in "
                                f"{'it' if self.parts == 1 else 'those'} carry the same value")

    given, given_paths, known = "", (), None

    def only(self, given):
        """What holds for every update there is, in Python with the names of its parts, such as `version is not None or not inclusive`"""
        names = self.names[:self.parts]
        bare = [n.removeprefix("my_") for n in names]
        flags = {bare[i + 1]: bare[i] for i in self.maybe}
        try:
            e = ast.parse(given, mode="eval").body
        except SyntaxError as error:
            raise Unsupported(f"--given is not an expression: {error}") from None
        e = Maybe(flags).visit(e)
        if {n.id for n in ast.walk(e) if isinstance(n, ast.Name)} - set(bare):
            raise Unsupported(f"--given uses more than {', '.join(self.part_names)}")
        text = f"def given({', '.join(f'{n}: {h}' for n, h in zip(bare, self.hints))}) -> bool:\n    return {ast.unparse(ast.fix_missing_locations(e))}\n"
        now, texts = plain(Module(text), "given")
        f = read(now, "given")
        if [t for _, t in f.params] != self.types or f.result != "bool":
            raise Unsupported("--given has to say yes or no about one update")
        self.given, self.given_paths, self.known = given, [(bare, tests, v) for tests, v in paths(f.body, {})], f
        for _, tests, v in self.given_paths:
            for x in (*tests, v):
                if texts_stay(x, texts) and x is v:
                    raise Unsupported("--given has to say yes or no about one update")

    def is_given(self, u):
        """In Python, for an update given in Python"""
        return "(" + " or ".join("(" + " and ".join(python(c, dict(zip(bare, u))) for c in (*tests, v)) + ")" for bare, tests, v in self.given_paths) + ")" if self.given else "True"

    def fits(self, u):
        return all(not u[i] or u[i + 1] == 0 for i in self.maybe) and eval(self.is_given([repr(x) for x in u]), {"__builtins__": {}})

    def outside(self, u):
        """The parts as the method sees them"""
        return tuple(None if i - 1 in self.maybe and u[i - 1] else x for i, x in enumerate(u) if i not in self.maybe)

    def update(self, letter):
        return [f"{letter}{i + 1}" for i in range(self.parts)]

    def bind(self, a, b):
        return dict(zip(self.names, [*a, *b]))

    def cases(self, a, b):
        """[(test in Python, value in Python)] of the function for two updates given in Python"""
        names = self.bind(a, b)
        return [(" and ".join(python(c, names) for c in tests) or "True", python(value, names)) for tests, value in self.paths]

    def holds(self, a, b):
        return "(" + " or ".join(f"({test} and {value})" for test, value in self.cases(a, b)) + ")"

    def laws(self):
        """[(name, in words, its parameters, in Python without the function, in Python with calls of it)]"""
        a, b, c = map(self.update, "abc")
        call = lambda x, y: f"{self.name}({', '.join([*x, *y])})"   # noqa: E731
        if self.wins:
            same = " and ".join(equal(x, y, t) for x, y, t in zip(a, b, self.types))
            w = self.holds
            laws = [("never_both", "two different updates never beat each other", [*a, *b], f"({same}) or not {w(a, b)} or not {w(b, a)}", f"({same}) or not {call(a, b)} or not {call(b, a)}"),
                    ("one_wins", "of two different updates one always wins", [*a, *b], f"({same}) or {w(a, b)} or {w(b, a)}", f"({same}) or {call(a, b)} or {call(b, a)}"),
                    ("no_circle", "no three updates beat each other in a circle", [*a, *b, *c], f"not {w(a, b)} or not {w(b, c)} or {w(a, c)}",
                     f"not {call(a, b)} or not {call(b, c)} or {call(a, c)}")]
            odd = lambda us: "".join(f"({u[i]} and {u[i + 1]} != 0) or " for u in us for i in self.maybe) + "".join(f"not {self.is_given(u)} or " for u in us if self.given)   # noqa: E731
            return [(law, words, params, odd(us) + f"({inlined})", odd(us) + f"({called})") if self.maybe or self.given else (law, words, params, inlined, called)
                    for (law, words, params, inlined, called), us in zip(laws, ([a, b], [a, b], [a, b, c]))]
        (x,), (y,), (z,), (kind,) = a, b, c, self.types
        any_of = lambda found: "(" + " or ".join(found) + ")"   # noqa: E731
        commutes = any_of(f"({s} and {t} and {equal(v, w, kind)})" for s, v in self.cases(a, b) for t, w in self.cases(b, a))
        left = [(f"{s} and {t}", w) for s, v in self.cases(a, b) for t, w in self.cases([v], c)]
        right = [(f"{s} and {t}", w) for s, v in self.cases(b, c) for t, w in self.cases(a, [v])]
        groups = any_of(f"({s} and {t} and {equal(v, w, kind)})" for s, v in left for t, w in right)
        twice = any_of(f"({s} and {equal(v, x, kind)})" for s, v in self.cases(a, a))
        m = self.name
        return [("any_order", "the order of two updates makes no difference", [x, y], commutes, f"{m}({x}, {y}) == {m}({y}, {x})"),
                ("any_groups", "nor does which two are merged first", [x, y, z], groups, f"{m}({m}({x}, {y}), {z}) == {m}({x}, {m}({y}, {z}))"),
                ("any_repeats", "an update that arrives twice changes nothing", [x], twice, f"{m}({x}, {x}) == {x}")]


def model(rule, ints, updates=None):
    """The TLA+ module: two replicas, three updates, and a network that delivers in any order and more than once.  The updates are any of these ints, or those that are given."""
    version = tla.Version.__new__(tla.Version)   # only to spell expressions
    version.params, version.prefix = dict(rule.f.params), ""
    say = lambda e: version.expr(e, {})[0]   # noqa: E731
    cases = [(" /\\ ".join(f"({say(t)})" for t in tests) or "TRUE", say(value)) for tests, value in rule.paths]
    n = rule.parts
    limits = [f"(u[{i + 1}] => u[{i + 2}] = 0)" for i in rule.maybe]
    if rule.given:
        one = tla.Version.__new__(tla.Version)
        one.params, one.prefix = dict(rule.known.params), ""
        bare = rule.given_paths[0][0]
        limits.append("(LET " + " ".join(f"p_{b} == u[{i + 1}]" for i, b in enumerate(bare)) + " IN " + " \\/ ".join("(" + " /\\ ".join(f"({one.expr(x, {})[0]})" for x in (*tests, v)) + ")" for _, tests, v in rule.given_paths) + ")")
    several = lambda sets: "{u \\in " * bool(limits) + " \\X ".join(sets) + (" : " + " /\\ ".join(limits) + "}" if limits else "")   # noqa: E731
    given = "{" + ", ".join("<<" + ", ".join(str(x).upper() for x in u) + ">>" for u in updates or ()) + "}"
    sets = ["BOOLEAN" if t == "bool" else "Ints" for t in rule.types]
    lines = ["---- MODULE Converge ----", f"(* {rule.name}: two replicas, three updates.  Written by tq converge. *)", "EXTENDS Integers, Sequences", "",
             f"Ints == {{{', '.join(map(str, ints))}}}", "Updates == " + (given if updates else several(sets) if n > 1 else f"{{<<x>> : x \\in {sets[0]}}}"), "Replicas == 1..2", "Ids == 1..3", ""]
    args = ", ".join("p_" + p for p in rule.names)
    lines += [f"Rule({args}) ==", "  CASE " + "\n    [] ".join(f"{t} -> {v}" for t, v in cases), "",
              "Call(a, b) == Rule(" + ", ".join([f"a[{i + 1}]" for i in range(n)] + [f"b[{i + 1}]" for i in range(n)]) + ")",
              "Keep(mine, other) == " + ("IF Call(other, mine) THEN other ELSE mine" if rule.wins else "<<Call(mine, other)>>"),
              "None == <<>>", "", "VARIABLES updates, state, seen, last", "vars == <<updates, state, seen, last>>", "",
              "Init == /\\ updates \\in [Ids -> Updates]", "        /\\ state = [r \\in Replicas |-> None]", "        /\\ seen = [r \\in Replicas |-> {}]", "        /\\ last = <<>>", "",
              "TakeIn(r, value, ids) ==", "  /\\ state' = [state EXCEPT ![r] = IF state[r] = None THEN value ELSE Keep(state[r], value)]",
              "  /\\ seen' = [seen EXCEPT ![r] = @ \\union ids]", "  /\\ UNCHANGED updates", "",
              "Deliver == \\E r \\in Replicas, u \\in Ids : TakeIn(r, updates[u], {u}) /\\ last' = <<r, u>>",
              "Sync == \\E r, s \\in Replicas : r # s /\\ state[s] # None /\\ TakeIn(r, state[s], seen[s]) /\\ last' = <<r, 0>>", "",
              "Next == Deliver \\/ Sync", "Spec == Init /\\ [][Next]_vars", "View == <<updates, state, seen>>", "",
              "Converge == \\A r, s \\in Replicas : seen[r] = seen[s] => state[r] = state[s]", "===="]
    return "\n".join(lines) + "\n"


def hunt(rule, tries=40000):
    """Three updates, near the numbers that the function names, by which one of the laws doesn't hold, or None.  TLC tries few ints, and a rule such as "a difference of less than 5
    counts for nothing" goes wrong on none of them.  What is found here is only a hint: TLC is then given these three."""
    named = {abs(e) for tests, v in rule.paths for x in (*tests, v) for e in numbers(x)} - {0, 1}
    if not named:
        return None
    dice, near = random.Random(0), sorted({0, 1, 2, *(n + d for n in named for d in (-1, 0, 1)), *(n * 4 // 5 for n in named)})
    laws = [eval(f"lambda {', '.join(params)}: {inlined}", {"__builtins__": {}}) for _, _, params, inlined, _ in rule.laws()]

    def part(kind, hint, like):
        if kind == "bool":
            return dice.random() < .5
        if hint == "str":   # only which of them is less matters
            return dice.randrange(3)
        x = dice.choice(near) if like is None or dice.random() < .2 else like + dice.choice((-1, 1)) * dice.choice(near)
        return abs(x) if nth < tries // 2 else x   # first without negative ones, as these are easier to read
    for nth in range(tries):
        three = []
        for _ in range(3):
            u = [part(k, h, three[-1][i] if three else None) for i, (k, h) in enumerate(zip(rule.types, rule.hints))]
            for i in rule.maybe:
                u[i + 1] = 0 if u[i] else u[i + 1]
            three.append(tuple(u))
        if rule.given and not all(map(rule.fits, three)):
            continue
        for law in laws:
            if not law(*[x for u in three for x in u][:law.__code__.co_argcount]):
                return three
    return None


def explore(jar, rule, java="java", updates=None):
    """{"steps": the steps to two replicas that differ, or None, "states", "ints", "module"}"""
    named = sorted({e for tests, v in rule.paths for x in (*tests, v) for e in numbers(x)}, key=lambda n: (abs(n), n))
    room = {1: 5, 2: 3, 3: 2}.get(rule.types.count("int"), 2)
    pick = lambda room: sorted(list(dict.fromkeys([*named[:max(0, room - 2)], 0, 1, *(n + 1 for n in named), 2, -1, 3]))[:room])   # noqa: E731
    every = lambda ints: [u for u in itertools.product(*((False, True) if t == "bool" else ints for t in rule.types)) if rule.fits(u)]   # noqa: E731
    while room > 2 and len(every(pick(room))) > 40:
        room -= 1
    ints, some = pick(room), ""
    if not updates and len(all_of := every(ints)) > 64:   # too many choices of three
        updates = random.Random(0).sample(all_of, 16)
        some = f"16 of the {len(all_of)} updates with "
    text, config = model(rule, ints, updates), "SPECIFICATION Spec\nINVARIANT Converge\nVIEW View\nCHECK_DEADLOCK FALSE\n"
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Converge.tla", text), ("Converge.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run([java, "-XX:+UseParallelGC", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "1", "Converge.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=600)
    found = {"module": text, "config": config, "ints": ints, "some": some, "steps": None}
    if "Invariant Converge is violated" in run.stdout:
        last = [tuple(map(int, re.findall(r"\d+", x))) for x in re.findall(r"^/\\ last = <<(.*?)>>", run.stdout, re.M)]
        first = re.search(r"^/\\ updates = <<(.*?)>>\s*$", run.stdout, re.M | re.S)
        first = re.search(r"/\\ updates = (<<.*?>>)\s*(?=^/\\|^$)", run.stdout, re.M | re.S) or first
        values = [v == "TRUE" if v in ("TRUE", "FALSE") else int(v) for v in re.findall(r"TRUE|FALSE|-?\d+", first[1])]
        found["updates"] = [tuple(values[i:i + rule.parts]) for i in range(0, len(values), rule.parts)]
        found["steps"] = [x for x in last if x]
    elif "Model checking completed. No error has been found." not in run.stdout:
        raise RuntimeError(f"TLC did not finish:\n{run.stdout[-1500:]}{run.stderr[-500:]}")
    found["states"] = int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", ""))
    return found


def numbers(e):
    if e[0] == "num":
        return [e[1]]
    return [n for p in e if isinstance(p, tuple) for n in numbers(p)]


def real(rule):
    """The function of the file itself.  The reader took all of it, so it does nothing but compare the values that it gets."""
    space = {"__builtins__": {"max": max, "min": min, "IndexError": IndexError, "AttributeError": AttributeError, "TypeError": TypeError, "NotImplemented": NotImplemented, "property": property, "__build_class__": __build_class__}, "__name__": "read"}
    code = rule.original or tried.runnable(rule.module, rule.name)[0]
    exec(compile(code, "code", "exec"), space)
    if not rule.original:
        return space[rule.name]
    called = space[rule.called]

    class Update(*([space["Helpers"]] if "Helpers" in space else []), tuple):   # its parts are there by name, also by one like _clock, and by number
        pass

    def update(parts):
        u = Update(parts)
        u.__dict__.update(zip(rule.part_names, parts))
        return u
    return lambda *parts: called(update(rule.outside(parts[:rule.parts])), update(rule.outside(parts[rule.parts:])))


def agrees(rule):
    """Whether the function as it was read does what the one of the file does, on small updates."""
    function, pools = real(rule), {"int": (0, 1, 2), "bool": (False, True), "str": ("a", "b", "c"), "float": (-.5, 0.0, 1.5)}
    space = {"__builtins__": {}}
    exec(f"def read({', '.join(rule.names)}):\n" + "".join(f"    if {t}:\n        return {v}\n" for t, v in rule.cases(rule.names[:rule.parts], rule.names[rule.parts:])), space)
    for got in itertools.islice(itertools.product(*(pools[h] for h in rule.hints * 2)), 20000):
        if (rule.maybe or rule.given) and not (rule.fits(got[:rule.parts]) and rule.fits(got[rule.parts:])):
            continue
        try:
            said = function(*got)
        except TypeError:
            if not rule.maybe:
                raise
            raise Unsupported(f"it raises a TypeError for {rule.outside(got[:rule.parts])} and {rule.outside(got[rule.parts:])}") from None
        if said != space["read"](*got):
            raise RuntimeError(f"{rule.name} was read wrongly: it differs on {got}")


def replay(rule, updates, steps):
    """[(step in words, the two states)] by the function of the file itself."""
    function = real(rule)
    low = min([0, *(x for u in updates for x in u)])
    updates = [tuple("abcdefgh"[x - low] if h == "str" else x + .5 if h == "float" else x for h, x in zip(rule.hints, u)) for u in updates]

    def keep(mine, other):
        if mine is None:
            return other
        return (other if function(*other, *mine) else mine) if rule.wins else (function(*mine, *other),)
    states, seen, out = {1: None, 2: None}, {1: set(), 2: set()}, []
    shown = lambda v: str(v[0] if len(v) == 1 else v) if not rule.maybe else shown_outside(rule.outside(v))   # noqa: E731
    shown_outside = lambda v: str(v[0] if len(v) == 1 else v)   # noqa: E731
    for r, u in steps:
        if u:
            what, value, ids = f"replica {r} gets {shown(updates[u - 1])}", updates[u - 1], {u}
        else:
            what, value, ids = f"replica {r} syncs from replica {3 - r}", states[3 - r], seen[3 - r]
        states[r] = keep(states[r], value)
        seen[r] = seen[r] | ids
        out.append(f"{what} and has {shown(states[r])}")
    return out, seen[1] == seen[2] and states[1] != states[2]


def converge(text, name, checker, jar, parts=(), given=""):
    """The record of one function: {"verdict": "converges" | "diverges" | "not proved" | "not covered", ..}"""
    out = {"function": name, "assumes": [], "laws": []}
    try:
        if "." in name:
            written = ordered(text, name)
            if written:
                text, known = written
                if parts and list(parts) != known:
                    raise Unsupported(f"its fields are {', '.join(map(':'.join, known))}")
                parts = known
            if not parts:
                raise Unsupported("a method needs --parts, such as --parts clock:int,host:str")
            text, plain_name, original = method(text, name, parts)
            rule = Rule(Module(text), plain_name, original, name.split(".")[1], [p for p, _ in parts], tuple(i for i, (p, t) in enumerate(spread(parts)) if (p[:-5], t) in {(q, "bool") for q, u in parts if u.endswith("?")} and p.endswith("_none")))
            if given:
                rule.only(given)
            if not rule.wins:
                raise Unsupported("a method has to compare two updates")
        else:
            if given:
                raise Unsupported("--given is only for a method")
            rule = Rule(Module(text), name)
        laws = rule.laws()
    except Unsupported as error:
        return {**out, "verdict": "not covered", "why": str(error)}
    out["assumes"] = [re.sub(r"^(my|other)_(\w+) is (.*) \(as its annotation says\)", r"\1_\2 is \3 (as its class or --parts says)", a) for a in rule.assumes] if rule.original else rule.assumes
    if rule.original and "\n# both updates are a " in rule.original:
        out["assumes"] = [rule.original.rsplit("\n# ", 1)[1].strip(), *out["assumes"]]
    if rule.given:
        out["assumes"] = [*out["assumes"], f"{rule.given}, for every update"]
    for p in rule.names:   # two lines about one part that can be None
        if rule.maybe and p.endswith("_none") and p[:-5] in rule.names:
            say = re.sub(r"^(my|other)_", r"\1_", p[:-5])
            out["assumes"] = [re.sub(r" is an? (\w+)", r" is a \1 or None", a, count=1).replace("a int", "an int") if a.startswith(say + " is ") else a.replace(p + ", ", "") for a in out["assumes"] if not a.startswith(p + " is ")]
    try:
        agrees(rule)
    except Unsupported as error:
        return {**out, "verdict": "not covered", "why": str(error)}
    found = explore(jar, rule)
    hint = None if found["steps"] else hunt(rule)
    if hint and (closer := explore(jar, rule, updates=hint))["steps"]:
        found = closer
    checker.keep(name, {("Converge.tla",): found["module"], ("Converge.cfg",): found["config"]})
    if found["steps"]:
        steps, differ = replay(rule, found["updates"], found["steps"])
        if not differ:
            raise RuntimeError(f"{name}: the translation to TLA+ is wrong: Python's replicas agree after {steps}")
        return {**out, "verdict": "diverges", "why": "two replicas get the same updates and differ", "steps": steps}
    out["bounded"] = f"two replicas always agree, in all {found['states']:,} states with three updates of {found['some']}{found['ints']}"
    bad = []
    for law, words, params, inlined, called in laws:
        types = dict(zip(params, itertools.cycle(rule.types)))
        head = f"def {law}({', '.join(f'{p}: {types[p]}' for p in params)}) -> bool:\n    return "
        inline, true = Module(f"{head}{inlined}\n"), Module(f"{head}True\n")
        hints = dict(zip(params, itertools.cycle(rule.hints)))   # the function as it is may get text
        real = f"def {law}({', '.join(f'{p}: {hints[p]}' for p in params)}) -> bool:\n    return "
        code, _ = tried.runnable(rule.module, rule.name)
        same = tried.tried(Module(f"{code}\n{real}{called}\n"), Module(f"{real}{inlined}\n"), law)
        if not same or not same.get("same"):
            raise RuntimeError(f"{name}: the law {law} is written down wrongly: {same}")
        record = checker.check(inline, true, law)
        out["laws"].append({"law": words, "verdict": record["verdict"], "why": record["why"], "bounded": record.get("bounded", "")})
        if record["verdict"] != "proved":
            bad.append(f"{words}: {record['verdict']}, {record['why']}")
    out["assumes"] = [*out["assumes"], "ints fit in 64 bits"]
    return {**out, "verdict": "not proved" if bad else "converges", "why": "; ".join(bad)}


def main(argv=None):
    from . import cli
    env = os.environ.get
    parser = argparse.ArgumentParser(prog="tq converge", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("file")
    parser.add_argument("function", nargs="+")
    parser.add_argument("--parts", metavar="NAME:TYPE,..", help="for a method: what there is to one update, each an int, a bool, a str or a float; int? if it can be None")
    parser.add_argument("--given", default="", metavar="EXPR", help="for a method: what holds for every update there is, such as 'version is not None or not inclusive'")
    parser.add_argument("--evidence", metavar="DIR", help="keep the TLA+ modules and the Rattle crates here")
    parser.add_argument("--tla", default=env("TQ_TLA_JAR"), metavar="JAR", help="tla2tools.jar ($TQ_TLA_JAR)")
    parser.add_argument("--rattle", default=env("TQ_RATTLE"), metavar="DIR", help="the folder rattle/ of Rattle's repository, built ($TQ_RATTLE)")
    parser.add_argument("--bazel", default=env("TQ_BAZEL", "bazelisk"), help="bazelisk ($TQ_BAZEL)")
    parser.add_argument("--workspace", default=env("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), metavar="DIR", help="where Bazel builds ($TQ_RATTLE_WORKSPACE)")
    parser.add_argument("--root", default=env("TQ_BAZEL_ROOT"), metavar="DIR", help="Bazel's output root ($TQ_BAZEL_ROOT)")
    args = parser.parse_args(argv)
    parts = [tuple(p.strip().split(":", 1)) for p in (args.parts or "").split(",") if p.strip()]
    if any(len(p) != 2 or not p[0].isidentifier() or p[0].startswith("__") or keyword.iskeyword(p[0]) or p[1] not in ("int", "bool", "str", "float", "int?", "str?", "float?") for p in parts) \
            or len({p[0] for p in parts}) != len(parts):
        parser.error("--parts is like clock:int,host:str,deleted:bool")
    lacks = cli.missing(args)
    if lacks:
        print("tq converge needs " + ", ".join(lacks) + ".  How to set it up: docs/DEBT.md in its repository", file=sys.stderr)
        return 2
    verdicts = set()
    try:
        prover = rattle.Prover(args.rattle, args.bazel, args.workspace, args.root) if args.rattle else None
        checker = cli.Checker(args.tla, prover, args.evidence)
        with open(args.file, encoding="utf-8") as handle:
            text = handle.read()
        for name in args.function:
            r = converge(text, name, checker, args.tla, parts, args.given)
            verdicts.add(r["verdict"])
            print(f"{r['verdict']:<12} {name}" + (f": {r['why']}" if r["why"] else ""))
            for line in [*r.get("steps", []), *([f"TLC: {r['bounded']}"] if r.get("bounded") else []), *(f"Rattle: {x['law']}" for x in r["laws"] if x["verdict"] == "proved"),
                         *(f"assumes: {a}" for a in r["assumes"])]:
                print(f"{'':<13}{line}")
            sys.stdout.flush()
    except (OSError, SyntaxError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"tq converge: {error}", file=sys.stderr)
        return 2
    return 1 if "diverges" in verdicts else 3 if verdicts & {"not proved", "not covered"} else 0
