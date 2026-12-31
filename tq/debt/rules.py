"""Find old habits in a function and rewrite them.  Nothing here has to be right: a rewrite counts only once it is proved."""
import ast
import copy
import io
import re
import tokenize

from .model import names_in, source_lines, without_docstring

FLIP = {ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.GtE: ast.Lt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In}


def same(a, b):
    return ast.dump(a) == ast.dump(b)


def is_bool(e, value=None):
    return isinstance(e, ast.Constant) and type(e.value) is bool and (value is None or e.value is value)


def opposite(e):
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
        return e.operand
    if isinstance(e, ast.Compare) and len(e.ops) == 1 and type(e.ops[0]) in FLIP:
        return ast.Compare(e.left, [FLIP[type(e.ops[0])]()], e.comparators)
    return ast.UnaryOp(ast.Not(), e)


def reads(nodes, name):
    return sum(isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Load) for s in nodes for n in ast.walk(s))


def writes(nodes, name):
    return sum(isinstance(n, ast.Name) and n.id == name and isinstance(n.ctx, ast.Store) for s in nodes for n in ast.walk(s))


def sets(s, name=None):
    """`x = value`, as (x, value)"""
    if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name) and name in (None, s.targets[0].id):
        return s.targets[0].id, s.value
    if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name) and s.value is not None and name in (None, s.target.id):
        return s.target.id, s.value
    return None


def adds_one(s, name):
    one = lambda e: isinstance(e, ast.Constant) and type(e.value) is int and e.value == 1   # noqa: E731
    if isinstance(s, ast.AugAssign) and isinstance(s.target, ast.Name) and s.target.id == name and isinstance(s.op, ast.Add):
        return one(s.value)
    value = sets(s, name)
    return bool(value) and isinstance(value[1], ast.BinOp) and isinstance(value[1].op, ast.Add) and (
        (isinstance(value[1].left, ast.Name) and value[1].left.id == name and one(value[1].right))
        or (isinstance(value[1].right, ast.Name) and value[1].right.id == name and one(value[1].left)))


class Put(ast.NodeTransformer):
    """Put `new` wherever `old` stands."""

    def __init__(self, old, new):
        self.old, self.new = ast.dump(old), new

    def visit(self, node):
        return copy.deepcopy(self.new) if ast.dump(node) == self.old else self.generic_visit(node)


def put(nodes, old, new):
    return [Put(old, new).visit(copy.deepcopy(n)) for n in nodes]


def load(name):
    return ast.Name(name, ast.Load())


class Cleaner:
    def __init__(self, module, node, flags):
        self.module, self.flags, self.did = module, flags, []
        self.node = copy.deepcopy(node)
        self.docstring = self.node.body[:len(self.node.body) - len(without_docstring(self.node.body))]
        self.body = without_docstring(self.node.body)
        self.params = {a.arg for a in node.args.args}

    def note(self, what):
        if what not in self.did:
            self.did.append(what)

    def run(self):
        for name, value in self.flags.items():
            if name not in self.params and not writes(self.body, name) and reads(self.body, name):
                self.body = put(self.body, load(name), ast.Constant(value))
                self.note(f"the flag {name} is always {value}")
        for _ in range(50):
            before = [ast.dump(s) for s in self.body]
            self.body = self.block(self.body) or [ast.Pass()]
            self.names_for_nothing()
            self.whole_loops()
            if before == [ast.dump(s) for s in self.body]:
                break
        return self.did

    # ---- one block at a time

    def block(self, body, loop=False):
        out = []
        for i, s in enumerate(body):
            for part in ("test", "value"):
                e = getattr(s, part, None)
                if isinstance(e, ast.expr):
                    setattr(s, part, self.simpler(e))
            if isinstance(s, (ast.For, ast.While)):
                s.body = self.block(s.body, True) or [ast.Pass()]
            if isinstance(s, ast.If):
                s.body, s.orelse = self.block(s.body), self.block(s.orelse)
                if is_bool(s.test):
                    self.note("a branch that never runs")
                    out += s.body if s.test.value else s.orelse
                    continue
                if not [t for t in s.body if not isinstance(t, ast.Pass)]:
                    if not s.orelse:
                        continue
                    s.test, s.body, s.orelse = opposite(s.test), s.orelse, []
                    self.note("an empty branch")
                if loop and not s.orelse and len(s.body) == 1 and isinstance(s.body[0], ast.Continue):
                    rest = self.block(body[i + 1:], True)
                    self.note("`continue` around the rest of a loop")
                    return out + ([ast.If(opposite(s.test), rest, [])] if rest else [])
                if not s.orelse and len(s.body) == 1 and isinstance(s.body[0], ast.If) and not s.body[0].orelse:
                    inner = s.body[0]
                    tests = [t for e in (s.test, inner.test) for t in (e.values if isinstance(e, ast.BoolOp) and isinstance(e.op, ast.And) else [e])]
                    s.test, s.body = ast.BoolOp(ast.And(), tests), inner.body
                    self.note("nested ifs")
                after = s.orelse[0] if len(s.orelse) == 1 else body[i + 1] if not s.orelse and i + 1 < len(body) else None
                if (len(s.body) == 1 and isinstance(s.body[0], ast.Return) and isinstance(after, ast.Return)
                        and is_bool(s.body[0].value) and is_bool(after.value) and s.body[0].value.value != after.value.value
                        and isinstance(s.test, (ast.Compare, ast.BoolOp, ast.UnaryOp))):
                    self.note("an if that returns True or False")
                    out.append(ast.Return(s.test if s.body[0].value.value else opposite(s.test)))
                    return out
            if isinstance(s, ast.Pass):
                continue
            out.append(s)
            if isinstance(s, (ast.Return, ast.Break, ast.Continue)):
                if body[i + 1:]:
                    self.note("statements after a return")
                break
        return out

    def simpler(self, e):
        for child, value in ast.iter_fields(e):
            if isinstance(value, ast.expr):
                setattr(e, child, self.simpler(value))
            elif isinstance(value, list) and value and isinstance(value[0], ast.expr):
                setattr(e, child, [self.simpler(v) for v in value])
        if isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], (ast.Eq, ast.NotEq)) and is_bool(e.comparators[0]):
            self.note("a comparison with True or False")
            return e.left if e.comparators[0].value == isinstance(e.ops[0], ast.Eq) else opposite(e.left)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            if is_bool(e.operand):
                return ast.Constant(not e.operand.value)
            return opposite(e.operand) if isinstance(e.operand, ast.Compare) and len(e.operand.ops) == 1 else e
        if isinstance(e, ast.BoolOp):
            ends = isinstance(e.op, ast.Or)   # the value that settles it
            values = []
            for v in e.values:
                if is_bool(v, not ends):
                    continue
                values.append(v)
                if is_bool(v, ends):
                    break
            if len(values) == len(e.values):
                return e
            return values[0] if len(values) == 1 else ast.BoolOp(e.op, values) if values else ast.Constant(not ends)
        return e

    # ---- the function as a whole

    def names_for_nothing(self):
        """Locals that nothing reads, but for keeping themselves up to date."""
        for name in sorted({n.id for s in self.body for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}):
            if any(isinstance(n, (ast.For, ast.comprehension)) and isinstance(n.target, ast.Name) and n.target.id == name
                   for s in self.body for n in ast.walk(s)):
                continue
            own = [n for s in self.body for n in ast.walk(s) if (isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name) or sets(n, name)]
            if own and reads(self.body, name) == reads(own, name) and len(own) == writes(self.body, name):
                gone = {id(n) for n in own}
                self.body = self.without(self.body, gone)
                self.note(f"{name}, which nothing uses")

    def without(self, body, gone):
        out = []
        for s in body:
            if id(s) in gone:
                continue
            for part in ("body", "orelse"):
                if isinstance(getattr(s, part, None), list):
                    setattr(s, part, self.without(getattr(s, part), gone) or ([ast.Pass()] if part == "body" else []))
            out.append(s)
        return out

    def list_length(self, e):
        """xs, if e is len(xs) or a name for it"""
        if isinstance(e, ast.Name) and writes(self.body, e.id) == 1:
            value = next((sets(s, e.id) for s in self.body if sets(s, e.id)), None)
            e = value[1] if value else e
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "len" and len(e.args) == 1 and isinstance(e.args[0], ast.Name):
            return e.args[0].id if e.args[0].id in self.params else None
        return None

    def whole_loops(self):
        for at, s in enumerate(self.body):
            index = xs = None
            if isinstance(s, ast.For) and isinstance(s.target, ast.Name) and not s.orelse:
                call = s.iter
                if isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "range" and (
                        len(call.args) == 1 or (len(call.args) == 2 and isinstance(call.args[0], ast.Constant) and call.args[0].value == 0)):
                    index, xs, inner = s.target.id, self.list_length(call.args[-1]), s.body
            elif isinstance(s, ast.While) and not s.orelse and isinstance(s.test, ast.Compare) and len(s.test.ops) == 1:
                low, high = s.test.left, s.test.comparators[0]
                if isinstance(s.test.ops[0], ast.Gt):
                    low, high = high, low
                if isinstance(s.test.ops[0], (ast.Lt, ast.Gt)) and isinstance(low, ast.Name) and adds_one(s.body[-1], low.id):
                    index, xs, inner = low.id, self.list_length(high), s.body[:-1]
                    if writes(self.body, index) != 2 or any(isinstance(n, ast.Continue) for t in inner for n in ast.walk(t)):
                        xs = None
            if xs and inner:
                item = ast.Subscript(load(xs), load(index), ast.Load())
                uses = sum(same(n, item) for t in inner for n in ast.walk(t))
                if uses and uses == reads(inner, index) and not writes(self.body, xs) and reads(self.body[at + 1:], index) == 0:
                    name = sets(inner[0])
                    if name and same(name[1], item) and writes(self.body, name[0]) == 1 and not reads(self.body[at + 1:], name[0]):
                        name, inner = name[0], inner[1:]
                    else:
                        taken = set(self.module.bound) | set().union(*(names_in(t) for t in self.body)) | self.params
                        name = next(n for n in ("item", "value", "element", *(f"item_{i}" for i in range(99))) if n not in taken)
                    self.body[at] = ast.For(ast.Name(name, ast.Store()), load(xs), put(inner, item, load(name)) or [ast.Pass()], [])
                    self.note("a loop over indexes")
                    return
            if isinstance(s, ast.For) and not s.orelse and at == len(self.body) - 2 and isinstance(self.body[-1], ast.Return):
                if self.comprehension(at, s, self.body[-1].value):
                    return

    def comprehension(self, at, loop, result):
        body, tests = loop.body, []
        if not isinstance(loop.target, ast.Name) or result is None or loop.target.id in names_in(result):
            return False
        if len(body) == 1 and isinstance(body[0], ast.If) and not body[0].orelse:
            tests, body = [body[0].test], body[0].body
        if len(body) != 1:
            return False
        s = body[0]

        def walks(element, ifs):
            return dict(elt=element, generators=[ast.comprehension(loop.target, loop.iter, ifs, 0)])
        whole, begin = None, at
        if isinstance(result, ast.Name) and at and sets(self.body[at - 1], result.id) and not any(result.id in names_in(t) for t in tests):
            first, begin, name = self.body[at - 1], at - 1, result.id
            first = sets(first)[1]
            if (isinstance(first, ast.List) and not first.elts and isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                    and isinstance(s.value.func, ast.Attribute) and s.value.func.attr == "append" and isinstance(s.value.func.value, ast.Name)
                    and s.value.func.value.id == name and len(s.value.args) == 1 and name not in names_in(s.value.args[0])):
                element = s.value.args[0]
                plain = not tests and same(element, load(loop.target.id))
                whole = ast.Call(load("list"), [loop.iter], []) if plain else ast.ListComp(**walks(element, tests))
            elif isinstance(first, ast.Constant) and type(first.value) is int and first.value == 0 and tests and adds_one(s, name):
                whole = ast.Call(load("sum"), [ast.GeneratorExp(**walks(ast.Constant(1), tests))], [])
            elif is_bool(first) and tests and sets(s, name) and is_bool(sets(s, name)[1], not first.value):
                whole = self.any_or_all(first.value, tests[0], walks)
        elif is_bool(result) and tests and isinstance(s, ast.Return) and is_bool(s.value, not result.value):
            whole = self.any_or_all(result.value, tests[0], walks)
        if whole is None:
            return False
        self.body[begin:] = [ast.Return(whole)]
        self.note("a loop that builds what a comprehension says")
        return True

    @staticmethod
    def any_or_all(otherwise, test, walks):
        return ast.Call(load("all" if otherwise else "any"), [ast.GeneratorExp(**walks(opposite(test) if otherwise else test, []))], [])


def body_text(body):
    module = ast.Module([ast.fix_missing_locations(copy.deepcopy(s)) for s in body], [])
    text = ast.unparse(module)
    for n in ast.walk(module):
        if isinstance(n, ast.GeneratorExp):   # any((x for ..)) reads better as any(x for ..)
            text = text.replace(f"({ast.unparse(n)})", ast.unparse(n))
    return ["    " + line if line else line for line in text.split("\n")]


# Comments that a linter, type checker, formatter or coverage tool reads, for the line that they are on.
FOR_TOOLS = re.compile(r"#[:!]?\s*(noqa|nopep8|type:|pyright:|mypy:|ty:|pyre-|pytype:|pragma|pylint:|ruff:|flake8[:=]|nosec|nosem|NOSONAR|noinspection|fmt:|yapf:|isort:|autopep8:|lint-|skipcq|codespell:|doctest:|cython:)", re.I)


def rewritten(text, node, body):
    """The file with the function's statements replaced.  Its header, docstring and comments stay.
    None if that can't be done: the comments end up above the statements, where one for a tool means something else or nothing."""
    lines = source_lines(text)
    first = without_docstring(node.body)[0]
    if first.lineno == node.lineno or (node.body[0] is not first and node.body[0].end_lineno == first.lineno) or first.col_offset != 4:
        return None
    replaced = lines[first.lineno - 1:node.end_lineno]
    comments = [t.string for t in tokenize.generate_tokens(io.StringIO("if 1:\n" + "".join(replaced)).readline) if t.type == tokenize.COMMENT]
    if any(FOR_TOOLS.search(c) for c in comments):
        return None
    new = ["    " + c for c in comments] + body_text(body)
    return "".join(lines[:first.lineno - 1]) + "\n".join(new) + "\n" + "".join(lines[node.end_lineno:])


def alike(node, body):
    """A text that two functions share if they differ only in the names of their parameters and variables."""
    names = {a.arg: f"p{i}" for i, a in enumerate(node.args.args)}
    module = ast.Module(copy.deepcopy(body), [])
    for n in ast.walk(module):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
            names.setdefault(n.id, f"v{len(names)}")
    for n in ast.walk(module):
        if isinstance(n, ast.Name) and n.id in names:
            n.id = names[n.id]
    return f"{len(node.args.args)} {ast.dump(module)}"
