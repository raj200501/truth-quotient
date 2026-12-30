"""Compare two versions of any function by its control flow, whatever its calls, attributes and exceptions do.

Every piece of code that both versions share is an event: a statement, or a test that is asked and answered true or false.
Two versions that give the same events in the same order for every combination of answers behave the same, since each event then
starts from the state that the same events left.  An event may raise or never return: both versions are then at the same point.

Only what differs is compared.  Equal statements before and after it are left out, and a loop, `with` or `try` whose header is the
same is one event if its blocks are the same or are themselves proved.  Each such piece becomes a function of its answers,
which returns the list of its events, in the form of model.py: so TLC, rustc and Rattle check it like any other function."""
import ast
import copy
import itertools

from .model import Function, Unsupported, always_leaves

JUMPS = (ast.Return, ast.Raise, ast.Break, ast.Continue)
FIELDS = {ast.For: ("body", "orelse"), ast.AsyncFor: ("body", "orelse"), ast.While: ("body", "orelse"), ast.With: ("body",),
          ast.AsyncWith: ("body",), ast.Try: ("body", "handlers", "orelse", "finalbody"), ast.TryStar: ("body", "handlers", "orelse", "finalbody")}
ALWAYS_BOOL = {"isinstance", "issubclass", "callable", "hasattr"}
MOST = 10     # answers in one piece


def dump(nodes):
    return ast.dump(nodes) if isinstance(nodes, ast.AST) else " ".join(ast.dump(n) for n in nodes)


def gives_bool(e, rebound):
    """Whether an expression can only give True or False.  A comparison with == or < can give anything."""
    if isinstance(e, ast.Constant):
        return type(e.value) is bool
    if isinstance(e, ast.UnaryOp):
        return isinstance(e.op, ast.Not)
    if isinstance(e, ast.BoolOp):
        return all(gives_bool(v, rebound) for v in e.values)
    if isinstance(e, ast.Compare):   # a chain gives the first part that is false, or the last
        return all(isinstance(op, (ast.In, ast.NotIn, ast.Is, ast.IsNot)) for op in e.ops)
    return isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id in ALWAYS_BOOL - rebound and not e.keywords


def joined(a, b):
    """How often each test was asked where two ways meet: None if that depends on the way."""
    return {k: a.get(k, 0) if a.get(k, 0) == b.get(k, 0) else None for k in {**a, **b}}


def plain(e):
    """`x not in y` and `x is not y`, which Python defines as the opposite of `x in y` and `x is y`, written so."""
    if isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], (ast.NotIn, ast.IsNot)):
        op = ast.In() if isinstance(e.ops[0], ast.NotIn) else ast.Is()
        return ast.UnaryOp(ast.Not(), ast.Compare(e.left, [op], e.comparators))
    return e


class Plain(ast.NodeTransformer):
    def visit_Compare(self, e):
        return plain(self.generic_visit(e))


def leaves(block):
    """Whether nothing gets past the end of a block."""
    return bool(block) and (isinstance(block[-1], JUMPS) or (isinstance(block[-1], ast.If) and leaves(block[-1].body) and leaves(block[-1].orelse)))


def scope(function):
    """What makes a function what it is, apart from the order of its statements."""
    names, kinds = set(), set()
    todo = list(function.body)
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(n.name)
        if isinstance(n, (ast.Global, ast.Nonlocal, ast.Yield, ast.YieldFrom, ast.Await)):
            kinds.add(type(n).__name__ + " ".join(getattr(n, "names", ())))
        if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            names.add(n.id)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            names |= {a.asname or a.name for a in n.names}
        if isinstance(n, (ast.ExceptHandler, ast.MatchAs, ast.MatchStar)) and n.name:
            names.add(n.name)
        if isinstance(n, ast.MatchMapping) and n.rest:
            names.add(n.rest)
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
            todo += ast.iter_child_nodes(n)
    return names, kinds


def apart(one, two, most):
    """Two texts, or if one is longer than `most`, the part of each around where they first differ."""
    if max(len(one), len(two)) <= most:
        return [one, two]
    at = next((i for i, (x, y) in enumerate(zip(one, two)) if x != y), min(len(one), len(two)))
    start = 0 if at < most * 3 // 4 else at - most // 2
    return ["..." * (start > 0) + t[start:start + most] + "..." * (len(t) > start + most) for t in (one, two)]


class Piece:
    """Two blocks that differ, as two functions of the same answers."""

    def __init__(self, old, new, end, rebound, flags):
        self.end, self.rebound, self.flags = end, rebound, flags
        self.events, self.answers, self.labels = {}, {}, {}
        self.blocks = (old, new)
        self.functions = [self.function(b, w) for b, w in zip(self.blocks, ("before", "after"))]
        params = [(f"o{i}", "bool") for i in range(len(self.answers))]
        if len(params) > MOST:
            raise Unsupported(f"{len(params)} tests in one piece")
        for f in self.functions:
            f.params[:] = params
            f.types.update(params)

    def event(self, text, node=None):
        self.labels.setdefault(text, ast.unparse(node) if node else text)
        return self.events.setdefault(text, len(self.events))

    def function(self, block, name):
        self.types, self.fresh = {"out": "list"}, 0
        body, _ = self.block(block, {})
        if not always_leaves(body):
            body = body + self.leave(self.end)
        return Function(name, [], [("set", "out", ("empty",)), *body], "list", dict(self.types))

    def leave(self, text, node=None):
        return [("append", "out", ("num", self.event(text, node))), ("return", ("var", "out"))]

    def block(self, nodes, asked):
        """(statements of model.py, how often each test was asked by then, or None if nothing gets there)"""
        out = []
        for i, s in enumerate(nodes):
            if isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)):
                continue
            if isinstance(s, ast.If):
                before, test, asked = self.test(s.test, asked)
                yes, a = self.block(s.body, asked)
                no, b = self.block(s.orelse, asked)
                out += [*before, ("if", test, yes, no)]
                asked = b if a is None else a if b is None else joined(a, b)
            elif isinstance(s, JUMPS):
                out += self.jump(s, asked)
                asked = None
            else:
                out.append(("append", "out", ("num", self.event(dump(s), s))))
            if asked is None:
                return out, None
        return out, asked

    def jump(self, s, asked):
        if isinstance(s, ast.Continue) and self.end == "next round":
            return self.leave(self.end)
        if isinstance(s, ast.Return):
            if s.value is None or (isinstance(s.value, ast.Constant) and s.value.value is None):
                return self.leave("return None")
            if not isinstance(s.value, ast.Constant) and gives_bool(s.value, self.rebound):
                before, test, _ = self.test(s.value, asked)
                return [*before, ("if", test, self.leave("return True"), self.leave("return False"))]
            if isinstance(s.value, ast.Constant) and type(s.value.value) is bool:
                return self.leave(f"return {s.value.value}")
        return self.leave(dump(s), s)

    def test(self, e, asked):
        """(statements that ask, an expression for the answer, how often each test was asked by then)"""
        e = plain(e)
        if isinstance(e, ast.Constant) and type(e.value) is bool:
            return [], ("bool", e.value), asked
        if isinstance(e, ast.Name) and e.id in self.flags:
            return [], ("bool", self.flags[e.id]), asked
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            before, inner, asked = self.test(e.operand, asked)
            return before, ("not", inner), asked
        if isinstance(e, ast.BoolOp):
            stops = isinstance(e.op, ast.Or)    # the answer that settles it
            out, last, asked = self.test(e.values[0], asked)
            for value in e.values[1:]:
                self.fresh += 1
                c = f"c{self.fresh}"
                self.types[c] = "bool"
                more, answer, later = self.test(value, asked)
                out = [*out, ("set", c, last), ("if", ("not", ("var", c)) if stops else ("var", c), [*more, ("set", c, answer)], [])]
                asked = joined(asked, later)
                last = ("var", c)
            return out, last, asked
        text = dump(e)
        times = asked.get(text, 0)
        if times is None:
            raise Unsupported("a test that is asked again on some ways only")
        answer = self.answers.setdefault((text, times), f"o{len(self.answers)}")
        return [("append", "out", ("num", self.event("ask " + text, e)))], ("var", answer), {**asked, text: times + 1}

    def spelled(self, one, two):
        """Two lists of events as source, for a person.  Long ones are cut, but so that the first pair can be told apart."""
        names = {n: ("asks " if text.startswith("ask ") else "") + self.labels[text] for text, n in self.events.items()}
        first = apart(names[one[0]], names[two[0]], 80) if one and two else [names[t[0]].splitlines()[0][:80] if t else "nothing more" for t in (one, two)]
        return ["; ".join([f, *(names[n].splitlines()[0][:80] for n in t[1:])]) for f, t in zip(first, (one, two))]

    # ---- the same, by running the source itself

    def traces(self, which):
        """{answers: events}, from Python: the block as it is written, with each event replaced by a call that notes it."""
        piece = self

        class Noting(ast.NodeTransformer):
            def call(self, name, text):
                return ast.Call(ast.Name(name, ast.Load()), [ast.Constant(text)], [])

            def tests(self, e):
                e = plain(e)
                if isinstance(e, ast.Name) and e.id in piece.flags:
                    return ast.Constant(piece.flags[e.id])
                if isinstance(e, ast.BoolOp):
                    return ast.BoolOp(e.op, [self.tests(v) for v in e.values])
                if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
                    return ast.UnaryOp(e.op, self.tests(e.operand))
                return e if isinstance(e, ast.Constant) and type(e.value) is bool else self.call("ask", dump(e))

            def visit(self, s):
                if isinstance(s, ast.If):
                    return ast.If(self.tests(s.test), [self.visit(t) for t in s.body], [self.visit(t) for t in s.orelse])
                if isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)):
                    return s
                if isinstance(s, JUMPS):
                    if isinstance(s, ast.Return) and s.value is not None and gives_bool(s.value, piece.rebound):
                        return ast.Return(ast.Call(ast.Name("over", ast.Load()), [self.tests(s.value)], []))
                    text = (piece.end if isinstance(s, ast.Continue) and piece.end == "next round" else
                            "return None" if isinstance(s, ast.Return) and (s.value is None or dump(s.value) == dump(ast.Constant(None))) else dump(s))
                    return ast.Return(self.call("done", text))
                return ast.Expr(self.call("note", dump(s)))
        body = [Noting().visit(copy.deepcopy(s)) for s in self.blocks[which]]
        body.append(ast.Return(ast.Call(ast.Name("done", ast.Load()), [ast.Constant(self.end)], [])))
        function = ast.parse("def piece(note, ask, done, over):\n    pass").body[0]
        function.body = body
        space = {}
        exec(compile(ast.fix_missing_locations(ast.Module([function], [])), "<piece>", "exec"), space)
        out = {}
        for answers in itertools.product((False, True), repeat=len(self.answers)):
            trace, asked = [], {}

            def note(text):
                trace.append(self.events[text])

            def ask(text):
                note("ask " + text)
                asked[text] = asked.get(text, 0) + 1
                return answers[int(self.answers[text, asked[text] - 1][1:])]
            space["piece"](note, ask, note, lambda value: note(f"return {value}"))
            out[answers] = trace
        return out


def pieces(old, new, rebound=frozenset(), flags=None):
    """The pieces to prove, for two functions (as ast nodes) with the same header."""
    if type(old) is not type(new) or dump(header(old)) != dump(header(new)):
        raise Unsupported("the function's header changed")
    if ast.get_docstring(old, False) != ast.get_docstring(new, False):
        raise Unsupported("the docstring changed")
    if scope(old) != scope(new):
        raise Unsupported("the function's variables, or whether it is a generator, changed")
    out = []
    old, new = (Plain().visit(copy.deepcopy(f)) for f in (old, new))
    compare(old.body, new.body, "return None", rebound, flags or {}, out)
    return out


def own(node):
    """A function without the bodies of the functions in it, which are compared on their own.  What those bodies mention is kept
    in `mentions`, as they can read and set the variables of this one."""
    node = copy.deepcopy(node)
    for n in ast.walk(node):
        if n is not node and isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            inside = [x for s in n.body for x in ast.walk(s)]
            n.mentions = getattr(n, "mentions", frozenset()) | {x.id for x in inside if isinstance(x, ast.Name)} \
                | {name for x in inside if isinstance(x, (ast.Global, ast.Nonlocal)) for name in x.names}
            n.body = []
    return node


def mentioned_inside(node):
    """The names in the bodies that own() took out of a function."""
    return {name for n in ast.walk(node) for name in getattr(n, "mentions", ())}


def notes(node):
    """(the docstring, the type hints in the header) of a function: calling it does not run them"""
    a = node.args
    every = [*a.posonlyargs, *a.args, *a.kwonlyargs, *(x for x in (a.vararg, a.kwarg) if x)]
    return ast.get_docstring(node, False), [node.returns and dump(node.returns)] + [(x.arg, x.annotation and dump(x.annotation)) for x in every]


def without_notes(node):
    """A copy of a function without what `notes` gives.  Hints in functions inside it stay, as those are evaluated when it runs."""
    node = copy.deepcopy(node)
    if ast.get_docstring(node, False) is not None:
        node.body = node.body[1:] or [ast.Pass()]
    a, node.returns = node.args, None
    for x in [*a.posonlyargs, *a.args, *a.kwonlyargs, *(x for x in (a.vararg, a.kwarg) if x)]:
        x.annotation = None
    return node


def header(node):
    node = copy.copy(node)
    for part in FIELDS.get(type(node), ("body",)):
        setattr(node, part, [])
    return node


def after_the_same(old, new):
    """Two blocks without the statements that both start with, but for one that leaves the block: that has to be seen, since
    nothing after it runs."""
    while old and new and dump(old[0]) == dump(new[0]) and not leaves(old[:1]):
        old, new = old[1:], new[1:]
    return old, new


def compare(old, new, end, rebound, flags, out):
    """Add to `out` what has to be proved for two blocks to behave the same.  `end` is what happens after the last statement."""
    if dump(old) == dump(new):
        return
    old, new = list(old), list(new)
    old, new = after_the_same(old, new)
    # Loops, `with` and `try` with the same header, in the same order: one event each, once their blocks are proved.
    a, b = compounds(old), compounds(new)
    if len(a) == len(b) and all(type(x) is type(y) and dump(header(x)) == dump(header(y)) for x, y in zip(a, b)):
        same = {}
        for x, y in zip(a, b):
            if dump(x) != dump(y):
                inside(x, y, rebound, flags, out)
                same[id(y)] = x
        if same:
            new = [Swap(same).visit(s) for s in shallow(new)]
            if dump(old) == dump(new):
                return
    found = narrow(old, new, end, rebound, flags)
    out += [Piece(old, new, end, rebound, flags)] if found is None else found


def narrow(old, new, end, rebound, flags):
    """The smallest pieces that show two blocks to be the same, or None if small ones don't."""
    old, new, following = list(old), list(new), "what follows"
    old, new = after_the_same(old, new)
    # `if t: ..return.. else: E` and then R is `if t: ..return..` and then E and R, whatever they are.  That is one small piece.
    x, y = (old or [None])[0], (new or [None])[0]
    if (isinstance(x, ast.If) and isinstance(y, ast.If) and dump(x.test) == dump(y.test) and x.orelse and not y.orelse
            and leaves(x.body) and leaves(y.body)):
        test, leave, rest = ast.Name("the_test", ast.Load()), ast.Raise(ast.Name("the_branch", ast.Load())), ast.Expr(ast.Name("the_rest", ast.Load()))
        parts = [matching([ast.If(test, [leave], [rest])], [ast.If(test, [leave], []), rest], following, rebound, {}),
                 narrow(x.body, y.body, following, rebound, flags), narrow(x.orelse + old[1:], new[1:], end, rebound, flags)]
        if None not in parts:
            return parts[0] + parts[1] + parts[2]
    while old and new and dump(old[-1]) == dump(new[-1]):
        old, new, end = old[:-1], new[:-1], following
    if not old and not new:
        return []
    if old and new:   # the first of each, and then the others
        x, y, last = old[0], new[0], end if len(old) == len(new) == 1 else following
        if isinstance(x, ast.If) and isinstance(y, ast.If) and dump(x.test) == dump(y.test):
            first = [narrow(x.body, y.body, last, rebound, flags), narrow(x.orelse, y.orelse, last, rebound, flags)]
        else:
            first = [matching([x], [y], last, rebound, flags)]
        if None not in first:
            others = [] if len(old) == len(new) == 1 else narrow(old[1:], new[1:], end, rebound, flags)
            if others is not None:
                return [p for some in first for p in some] + others
    return matching(old, new, end, rebound, flags)


def matching(old, new, end, rebound, flags):
    if dump(old) == dump(new):
        return []
    try:
        piece = Piece(old, new, end, rebound, flags)
    except Unsupported:
        return None
    return [piece] if piece.traces(0) == piece.traces(1) else None


def shallow(nodes):
    """Copies of the ifs, down to the first statements that aren't: the rest keeps its identity."""
    out = []
    for s in nodes:
        if isinstance(s, ast.If):
            s = ast.copy_location(ast.If(s.test, shallow(s.body), shallow(s.orelse)), s)
        out.append(s)
    return out


class Swap:
    def __init__(self, same):
        self.same = same

    def visit(self, s):
        if isinstance(s, ast.If):
            s.body, s.orelse = [self.visit(t) for t in s.body], [self.visit(t) for t in s.orelse]
            return s
        return self.same.get(id(s), s)


def compounds(nodes):
    out = []
    for s in nodes:
        if isinstance(s, ast.If):
            out += compounds(s.body) + compounds(s.orelse)
        elif isinstance(s, tuple(FIELDS)):
            out.append(s)
    return out


def inside(old, new, rebound, flags, out):
    for part in FIELDS[type(old)]:
        a, b = getattr(old, part), getattr(new, part)
        if part == "handlers":
            if [dump(header(h)) for h in a] != [dump(header(h)) for h in b]:
                raise Unsupported("the `except` clauses changed")
            for x, y in zip(a, b):
                compare(x.body, y.body, "the end of the block", rebound, flags, out)
        else:
            loop = part == "body" and isinstance(old, (ast.For, ast.AsyncFor, ast.While))
            compare(a, b, "next round" if loop else "the end of the block", rebound, flags, out)
