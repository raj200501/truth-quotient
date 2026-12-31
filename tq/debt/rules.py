"""Find old habits in a function and rewrite them.  Nothing here has to be right: a rewrite counts only once it is proved."""
import ast
import copy
import difflib
import io
import re
import tokenize

from .model import names_in, source_lines, without_docstring

FLIP = {ast.Lt: ast.GtE, ast.LtE: ast.Gt, ast.Gt: ast.LtE, ast.GtE: ast.Lt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In}


def same(a, b):
    return ast.dump(a) == ast.dump(b)


def is_bool(e, value=None):
    return isinstance(e, ast.Constant) and type(e.value) is bool and (value is None or e.value is value)


def opposite(e, whole):
    """`not e`.  `whole` has the names that are ints for sure: not a < b is a >= b for those, but not for NaN or for sets."""
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
        return e.operand
    if isinstance(e, ast.Compare) and len(e.ops) == 1 and type(e.ops[0]) in FLIP and (
            not isinstance(e.ops[0], (ast.Lt, ast.LtE, ast.Gt, ast.GtE)) or all(surely_whole(x, whole) for x in (e.left, *e.comparators))):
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


def surely_bool(e, names):
    """Whether an expression gives True or False, whatever the parameters are.  `state == "absent" and role` may give the role."""
    if isinstance(e, ast.BoolOp):
        return all(surely_bool(v, names) for v in e.values)
    if isinstance(e, ast.IfExp):
        return surely_bool(e.body, names) and surely_bool(e.orelse, names)
    return (isinstance(e, ast.Compare) or (isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not)) or is_bool(e) or (isinstance(e, ast.Name) and e.id in names)
            or (isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ("any", "all", "bool", "isinstance")))


def surely_whole(e, names):
    """Whether an expression gives an int, whatever the parameters without an annotation are."""
    if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.USub):
        return surely_whole(e.operand, names)
    if isinstance(e, ast.BinOp) and isinstance(e.op, (ast.Add, ast.Sub, ast.Mult)):
        return surely_whole(e.left, names) and surely_whole(e.right, names)
    if isinstance(e, ast.Subscript) and isinstance(e.value, ast.Name):
        return f"{e.value.id}[]" in names
    return ((isinstance(e, ast.Constant) and type(e.value) in (int, bool)) or (isinstance(e, ast.Name) and e.id in names)
            or (isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == "len"))


def sure_ints(node, body, module):
    """The names that are ints by an annotation, or by every value that they get, and `xs[]` for a list of them."""
    known = {"int": "", "bool": "", "list[int]": "[]", "List[int]": "[]", "Sequence[int]": "[]"}
    params = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
    said = {a.arg + known[ast.unparse(a.annotation)] for a in params if a.annotation is not None and ast.unparse(a.annotation) in known}
    names, given = {a.arg for a in params}, {}
    for n in (n for s in body for n in ast.walk(s)):
        if isinstance(n, ast.stmt) and sets(n):
            given.setdefault(sets(n)[0], []).append(sets(n)[1])
        elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
            given.setdefault(n.target.id, []).append(ast.BinOp(n.target, n.op, n.value))
        elif isinstance(n, (ast.For, ast.comprehension)) and isinstance(n.target, ast.Name):
            counts = isinstance(n.iter, ast.Call) and isinstance(n.iter.func, ast.Name) and n.iter.func.id == "range"
            given.setdefault(n.target.id, []).append(ast.Constant(0) if counts else ast.Subscript(n.iter, ast.Constant(0)))
    local = {name for name, values in given.items() if writes(body, name) == len(values)}
    free = {name for name, value in module.constants.items() if type(value) in (int, bool) and name not in names | set(given)}
    sure = said | free | (local - names)
    while bad := {name for name in sure - free if name in given and not all(surely_whole(v, sure) for v in given[name])}:
        sure -= bad
    return {name for name in sure if name.removesuffix("[]") not in given or name in local}


def sure_bools(node, body, module):
    """The names that are bools by an annotation, or by every value that they get.  That a name is tested says nothing: anything can be."""
    params = [*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs]
    sure = {a.arg for a in params if isinstance(a.annotation, ast.Name) and a.annotation.id == "bool"}
    given = {}
    for n in (n for s in body for n in ast.walk(s)):
        if isinstance(n, ast.stmt) and sets(n):
            given.setdefault(sets(n)[0], []).append(sets(n)[1])
    local = {name for name, values in given.items() if writes(body, name) == len(values)} - {a.arg for a in params}
    written = {n.id for s in body for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)} | {a.arg for a in params}
    sure |= {name for name, value in module.constants.items() if type(value) is bool and name not in written}
    sure |= local
    while bad := {name for name in local & sure if not all(surely_bool(v, sure) for v in given[name])}:
        sure -= bad
    return {name for name in sure if name in local or all(surely_bool(v, sure) for v in given.get(name, ()))}


def rests_on_a_guess(old, new, guessed, modules):
    """A name whose type is guessed as a bool only because it is tested, if the two versions are the same just for a bool; or None.
    That is so if the new one uses its value where the old one doesn't, or one of them alone compares it with True or False."""
    uses = []
    for node, module in zip((old, new), modules):
        body = without_docstring(node.body)
        sure, found = sure_bools(node, body, module), {}
        names = set(guessed)
        while True:
            for s in body:
                values(s, False, None, names - sure, found)
            more = {sets(n)[0] for s in body for n in ast.walk(s) if isinstance(n, ast.stmt) and sets(n) and ast.dump(sets(n)[1]) in found} - sure - names
            if not more:
                break
            names |= more
        uses.append(found)
    before, after = uses
    for key, (name, compared) in [*after.items(), *before.items()]:
        if key not in before or (compared and key not in after):
            return name
    return None


def dangers(old, new, lists, modules):
    """What else has to hold for the guessed types, said in so many words, as it is easy to miss."""
    out, by_index, orders = [], [], []
    for node, module in zip((old, new), modules):
        body = without_docstring(node.body)
        nodes, whole = [n for s in body for n in ast.walk(s)], sure_ints(node, body, module)
        by_index.append({n.value.id for n in nodes if isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name)})
        orders.append({(isinstance(op, (ast.Lt, ast.Gt)), frozenset((ast.dump(a), ast.dump(b)))) for n in nodes if isinstance(n, ast.Compare) for a, op, b in zip([n.left, *n.comparators], n.ops, n.comparators)
                       if isinstance(op, (ast.Lt, ast.Gt, ast.LtE, ast.GtE)) and not (surely_whole(a, whole) and surely_whole(b, whole))})
    out += [f"{p} is no dict or pandas Series, where {p}[0] needn't be the first that a loop gives" for p in lists if (p in by_index[0]) != (p in by_index[1])]
    before, after = orders
    if {strict for strict, _ in after} - {strict for strict, _ in before} or any((not strict, of) in before and (strict, of) not in before for strict, of in after):
        out.append("nothing that is compared with < or > is NaN or a set, as not a < b isn't a >= b for those")
    return out


def values(n, truth, root, names, found):
    """Put into `found` each expression that may give the value of one of the names: {its text: (the name, whether it compares it with True or False)}"""
    if isinstance(n, ast.Name):
        if n.id in names and isinstance(n.ctx, ast.Load) and not truth:
            found[ast.dump(root if root is not None else n)] = n.id, isinstance(root, ast.Compare) and any(is_bool(e) for e in (root.left, *root.comparators))
        return
    if isinstance(n, ast.BoolOp):
        for v in n.values:
            values(v, truth, root if root is not None else n, names, found)
        return
    for part, value in ast.iter_fields(n):
        for child in value if isinstance(value, list) else [value]:
            if isinstance(child, ast.AST):
                tested = (part == "test" and isinstance(n, (ast.If, ast.While, ast.IfExp))) or part == "ifs" or (isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not))
                values(child, tested, n if isinstance(n, ast.expr) else None, names, found)


class Cleaner:
    def __init__(self, module, node, flags):
        self.module, self.flags, self.did = module, flags, []
        self.node = copy.deepcopy(node)
        self.docstring = self.node.body[:len(self.node.body) - len(without_docstring(self.node.body))]
        self.body = without_docstring(self.node.body)
        self.params = {a.arg for a in node.args.args}

    def opposite(self, e):
        return opposite(e, sure_ints(self.node, self.body, self.module))

    def bools(self):
        return sure_bools(self.node, self.body, self.module)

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
                    s.test, s.body, s.orelse = self.opposite(s.test), s.orelse, []
                    self.note("an empty branch")
                if loop and not s.orelse and len(s.body) == 1 and isinstance(s.body[0], ast.Continue):
                    rest = self.block(body[i + 1:], True)
                    self.note("`continue` around the rest of a loop")
                    return out + ([ast.If(self.opposite(s.test), rest, [])] if rest else [])
                if not s.orelse and len(s.body) == 1 and isinstance(s.body[0], ast.If) and not s.body[0].orelse:
                    inner = s.body[0]
                    tests = [t for e in (s.test, inner.test) for t in (e.values if isinstance(e, ast.BoolOp) and isinstance(e.op, ast.And) else [e])]
                    s.test, s.body = ast.BoolOp(ast.And(), tests), inner.body
                    self.note("nested ifs")
                after = s.orelse[0] if len(s.orelse) == 1 else body[i + 1] if not s.orelse and i + 1 < len(body) else None
                if (len(s.body) == 1 and isinstance(s.body[0], ast.Return) and isinstance(after, ast.Return)
                        and is_bool(s.body[0].value) and is_bool(after.value) and s.body[0].value.value != after.value.value
                        and isinstance(s.test, (ast.Compare, ast.BoolOp, ast.UnaryOp))
                        and surely_bool(answer := s.test if s.body[0].value.value else self.opposite(s.test), self.bools())):
                    self.note("an if that returns True or False")
                    out.append(ast.Return(answer))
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
        if isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], (ast.Eq, ast.NotEq)) and is_bool(e.comparators[0]) \
                and surely_bool(e.left, self.bools()):
            self.note("a comparison with True or False")
            return e.left if e.comparators[0].value == isinstance(e.ops[0], ast.Eq) else self.opposite(e.left)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            if is_bool(e.operand):
                return ast.Constant(not e.operand.value)
            return self.opposite(e.operand) if isinstance(e.operand, ast.Compare) and len(e.operand.ops) == 1 else e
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

    def any_or_all(self, otherwise, test, walks):
        return ast.Call(load("all" if otherwise else "any"), [ast.GeneratorExp(**walks(self.opposite(test) if otherwise else test, []))], [])


def is_elif(s):
    """Whether an if has another as its elif, and not in an else of its own."""
    return isinstance(s, ast.If) and len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If) and s.orelse[0].col_offset <= s.col_offset


def body_text(body):
    module = ast.Module([ast.fix_missing_locations(copy.deepcopy(s)) for s in body], [])
    for n in list(ast.walk(module)):
        if isinstance(n, ast.If) and len(n.orelse) == 1 and isinstance(n.orelse[0], ast.If) and not is_elif(n):
            n.orelse.append(ast.Expr(ast.Name(NESTED)))   # else ast.unparse makes it an elif
    text = "\n".join(line for line in ast.unparse(module).split("\n") if line.strip() != NESTED)
    for n in ast.walk(module):
        if isinstance(n, ast.GeneratorExp):   # any((x for ..)) reads better as any(x for ..)
            text = text.replace(f"({ast.unparse(n)})", ast.unparse(n))
    return ["    " + line if line else line for line in text.split("\n")]


NESTED = "__nested__"   # stands in for a second statement in an else, for a moment

# Comments that a linter, type checker, formatter or coverage tool reads, for the line that they are on.
FOR_TOOLS = re.compile(r"#[:!]?\s*(noqa|nopep8|type:|pyright:|mypy:|ty:|pyre-|pytype:|pragma|pylint:|ruff:|flake8[:=]|nosec|nosem|NOSONAR|noinspection|fmt:|yapf:|isort:|autopep8:|lint-|skipcq|codespell:|doctest:|cython:)", re.I)


def rewritten(text, node, body):
    """The file with the function's statements replaced: only the lines that change, and no comment is lost.
    None if that can't be done, as when a comment for a tool is on a line that goes."""
    lines = source_lines(text)
    first = without_docstring(node.body)[0]
    if first.lineno == node.lineno or (node.body[0] is not first and node.body[0].end_lineno == first.lineno) or first.col_offset != 4:
        return None
    replaced = lines[first.lineno - 1:node.end_lineno]
    tokens = list(tokenize.generate_tokens(io.StringIO("if 1:\n" + "".join(replaced)).readline))
    comments = {}
    for t in tokens:
        if t.type == tokenize.COMMENT:
            comments.setdefault(t.start[0] - 2, []).append(t.string)
    new = line_by_line(replaced, without_docstring(node.body), body, comments, tokens, first.lineno)
    if new is None:   # its layout is unusual: all of it anew, with the comments above
        if any(FOR_TOOLS.search(c) for many in comments.values() for c in many):
            return None
        new = ["    " + c for many in comments.values() for c in many] + body_text(body)
    elif not new:
        return None
    return "".join(lines[:first.lineno - 1]) + "\n".join(new) + "\n" + "".join(lines[node.end_lineno:])


def spelled(line, spelling):
    """A line that ast.unparse wrote, with numbers and texts as the author did: 0xFF and not 255."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(line.strip()).readline))
    except (tokenize.TokenError, SyntaxError):
        return line
    indent = len(line) - len(line.lstrip())
    for t in reversed(tokens):
        if t.type in (tokenize.NUMBER, tokenize.STRING) and t.string in spelling:
            line = line[:indent + t.start[1]] + spelling[t.string] + line[indent + t.end[1]:]
    return line


def line_by_line(source, old, new, comments, tokens, top):
    """The lines for `new`, with those of `source` wherever a statement, or the first line of an if or a loop, stays as it is.
    None if the source isn't one statement after the other in the usual layout, and [] if a comment for a tool would go."""
    code = sorted({n - 2 for t in tokens if t.type not in (tokenize.COMMENT, tokenize.NL, tokenize.NEWLINE, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER)
                   for n in range(t.start[0], t.end[0] + 1)})
    spans = []   # (first line, last line) in the source, for each line that ast.unparse gives for the old version

    def last_before(line):
        return max((n for n in code if n < line), default=-1)

    def add(statements):
        for s in statements:
            start = s.lineno - top
            if isinstance(s, (ast.If, ast.For, ast.While)):
                spans.append((start, last_before(s.body[0].lineno - top)))
                add(s.body)
                if s.orelse:
                    if not is_elif(s):
                        spans.append((last_before(s.orelse[0].lineno - top),) * 2)
                    add(s.orelse)
            else:
                spans.append((start, s.end_lineno - top))
    add(old)
    before, after = body_text(old), body_text(new)
    spelling = {}
    for t in tokens:
        if t.type in (tokenize.NUMBER, tokenize.STRING) and t.start[0] == t.end[0]:
            spelling.setdefault(ast.unparse(ast.parse(t.string, mode="eval")), t.string)
    if len(before) != len(spans) or any(a > b for a, b in spans) or any(a[1] >= b[0] for a, b in zip(spans, spans[1:])):
        return None
    for line, (start, _) in zip(before, spans):   # four spaces for each block, and an elif where unparse has one
        if re.match(r"\s*(?:elif\b|else\b)?", line)[0] != re.match(r"\s*(?:elif\b|else\b)?", source[start])[0]:
            return None
    out, waiting, gap, end = [], [], [], -1

    def put(those):
        indent = re.match(r"\s*", next(line for line in those if line.strip()))[0]
        out.extend([""] * bool(gap and out and out[-1].strip() and those[0].strip()) + [indent + c for c in waiting])
        waiting.clear()
        gap.clear()
        out.extend(those)
    for kind, a, b, c, d in difflib.SequenceMatcher(None, before, after, False).get_opcodes():
        for k in range(a, b):
            start, last = spans[k]
            if kind == "equal":
                put([line.rstrip("\r\n") for line in source[end + 1:last + 1]])
            else:
                gone = [x for n in range(end + 1, last + 1) for x in comments.get(n, ())]
                if any(FOR_TOOLS.search(x) for x in gone):
                    return []
                waiting.extend(gone)
                gap += [n for n in range(end + 1, start) if not source[n].strip()]
            end = last
        if kind != "equal" and c < d:
            put([spelled(line, spelling) for line in after[c:d]])
    out.extend("    " + c for c in waiting)
    while out and not out[0].strip():   # what was above these is gone
        del out[0]
    tree = ast.parse("if 1:\n" + "\n".join(out))
    return out if [ast.dump(s) for s in tree.body[0].body] == [ast.dump(s) for s in ast.parse("\n".join(["if 1:", *after])).body[0].body] else None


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
