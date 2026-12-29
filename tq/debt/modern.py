"""Two spellings of one thing that Python 3 made common: `super(C, self)` and `super()`, `"{}".format(x)` and an f-string, ..

For --against.  Both versions of a function are brought to one spelling before they are compared.  Where that is only right
under a condition, the condition is given, and goes with the verdict.  Where it is too easy to be wrong nothing is done:
`"%s" % x` is something else if x is a tuple, so it takes a tuple written out.
"""
import ast
import copy
import re
import string

SAME_ERRORS = ("IOError", "EnvironmentError")   # in Python 3, other names of OSError
QUIET = "turning values into text doesn't fail and has no effects of its own"
ORDER = "nothing depends on the order in which a set gives its members, as set([..]) and {..} can differ there"
SPLIT = re.compile(r"%(.)", re.S)


def join(parts):
    """An f-string of texts and (expression, conversion, spec), or a constant if there is nothing in it to fill in."""
    values = []
    for part in parts:
        if not isinstance(part, str):
            value, conversion, spec = part
            values.append(ast.FormattedValue(value, conversion, ast.JoinedStr([ast.Constant(spec)]) if spec else None))
        elif part and values and isinstance(values[-1], ast.Constant):
            values[-1] = ast.Constant(values[-1].value + part)
        elif part:
            values.append(ast.Constant(part))
    if any(isinstance(v, ast.FormattedValue) for v in values):
        return ast.JoinedStr(values)
    return values[0] if values else ast.Constant("")


def from_format(e):
    """"..".format(..) as an f-string, or None"""
    if any(isinstance(a, ast.Starred) for a in e.args) or any(k.arg is None for k in e.keywords):
        return None
    given = {**{str(i): a for i, a in enumerate(e.args)}, **{k.arg: k.value for k in e.keywords}}
    parts, used, count, styles = [], [], 0, set()
    try:
        for text, field, spec, conversion in string.Formatter().parse(e.func.value.value):
            parts.append(text)
            if field is None:
                continue
            field, *attributes = field.split(".")
            if field == "" or field.isdigit():
                styles.add(field == "")
            if len(styles) > 1:
                return None   # "{} {0}" is an error, and must not become something that runs
            if field == "":
                field, count = str(count), count + 1
            if field not in given or not all(a.isidentifier() for a in attributes) or "{" in spec or "}" in spec or conversion not in (None, "r", "s", "a"):
                return None
            used.append(field)
            value = given[field]
            for a in attributes:
                value = ast.Attribute(value, a, ast.Load())
            parts.append((value, ord(conversion) if conversion else -1, spec))
    except ValueError:
        return None
    if used != list(given) and not (set(used) == set(given) and all(isinstance(a, ast.Name) for a in given.values())):
        return None   # each is worked out once, in the order they are written; for a name that doesn't matter
    return join(parts), [QUIET] if len(used) > 1 else []


def from_percent(e):
    """"%s, %r" % (a, b) as an f-string, or None"""
    if not isinstance(e.right, ast.Tuple) or any(isinstance(a, ast.Starred) for a in e.right.elts):
        return None
    text, parts, at, given = e.left.value, [], 0, list(e.right.elts)
    for m in SPLIT.finditer(text):
        parts.append(text[at:m.start()])
        at = m.end()
        if m[1] == "%":
            parts.append("%")
        elif m[1] in "sr" and given:
            parts.append((given.pop(0), ord("r") if m[1] == "r" else -1, ""))
        else:
            return None
    if given or "%" in text[at:]:
        return None
    plain = [ast.unparse(p[0]) for p in parts if isinstance(p, tuple) and p[1] == -1]
    return join([*parts, text[at:]]), [QUIET] * (len(e.right.elts) > 1) + [f"format() and str() give the same for {x}" for x in plain]


def pieces_of(e):
    """a + [b] + c as [a, [b], c]: what is added up, down to the lists or tuples written out.  Without any of those, e as it is."""
    if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
        both = pieces_of(e.left) + pieces_of(e.right)
        if any(isinstance(x, (ast.List, ast.Tuple)) for x in both):
            return both
    return [e]


def does_nothing(e):
    """To work it out changes no list."""
    return all(isinstance(n, (ast.Constant, ast.Name, ast.List, ast.Tuple, ast.Starred, ast.expr_context)) for n in ast.walk(e))


def from_sum(e, rebound):
    """a + [b] as [*a, b], a + (b,) as (*a, b), or None"""
    parts = pieces_of(e)
    kinds = {type(x) for x in parts if isinstance(x, (ast.List, ast.Tuple))}
    if len(parts) < 2 or len(kinds) != 1:
        return None
    [kind] = kinds
    word, makers = ("list", {"list", "sorted"}) if kind is ast.List else ("tuple", {"tuple"})
    values, assumed = [], []
    for i, x in enumerate(parts):
        if isinstance(x, kind):
            values += x.elts
            continue
        values.append(ast.Starred(x, ast.Load()))
        if (kind is ast.List and isinstance(x, ast.ListComp)) or (
                isinstance(x, ast.Call) and isinstance(x.func, ast.Name) and x.func.id in makers and not rebound & {x.func.id, "*"}):
            continue   # surely a new one
        assumed.append(f"{ast.unparse(x)} is a plain {word}")
        later = [p for p in parts[i + 1:] if not does_nothing(p)]
        if later and kind is ast.List:   # stack + [stack.pop()]: here pop comes before the copy, in [*stack, stack.pop()] after it
            assumed.append(f"working out {', '.join(map(ast.unparse, later))} doesn't change {ast.unparse(x)}")
    return kind(values, ast.Load()), assumed


class Modern(ast.NodeTransformer):
    """`leave`: dumps of expressions to leave as they are, as both versions have them.  `method`: (class, first parameter) or None."""

    def __init__(self, leave, rebound, method):
        self.leave, self.rebound, self.method, self.assumed, self.inner = leave, rebound, method, [], 0

    def found(self, e):
        """(the common spelling, what that assumes) of an expression, or None"""
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mod) and isinstance(e.left, ast.Constant) and isinstance(e.left.value, str):
            return from_percent(e)
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Add):
            return from_sum(e, self.rebound)
        if isinstance(e, ast.Name) and e.id in SAME_ERRORS and isinstance(e.ctx, ast.Load) and not self.rebound & {e.id, "OSError", "*"}:
            return ast.Name("OSError", ast.Load()), []
        if not isinstance(e, ast.Call):
            return None
        if isinstance(e.func, ast.Attribute) and e.func.attr == "format" and isinstance(e.func.value, ast.Constant) and isinstance(e.func.value.value, str):
            return from_format(e)
        if isinstance(e.func, ast.Attribute) and not e.keywords:
            on, a = e.func.value, e.args
            if e.func.attr == "get" and len(a) == 2 and isinstance(a[1], ast.Constant) and a[1].value is None:
                return ast.Call(e.func, a[:1], []), [f"{ast.unparse(e.func)}() gives None if it finds nothing, as that of a dict does"]
            if e.func.attr == "split" and isinstance(on, ast.Constant) and isinstance(on.value, str) and all(
                    isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value for x in a) and len(a) < 2:
                return ast.List([ast.Constant(x) for x in on.value.split(*(x.value for x in a))], ast.Load()), []
            if e.func.attr == "encode" and isinstance(on, ast.Constant) and isinstance(on.value, str) and len(a) == 1 \
                    and isinstance(a[0], ast.Constant) and str(a[0].value).lower() in ("utf-8", "utf8"):
                return ast.Call(e.func, [], []), []
        if not isinstance(e.func, ast.Name) or self.rebound & {e.func.id, "*"}:
            return None
        if e.func.id == "super" and self.method and not self.inner and not e.keywords and len(e.args) == 2 \
                and [a.id if isinstance(a, ast.Name) else None for a in e.args] == list(self.method):
            return ast.Call(e.func, [], []), [f"{self.method[0]} is the name of the class that this method is in"]
        if e.func.id == "set" and not e.keywords and len(e.args) == 1 and isinstance(e.args[0], (ast.List, ast.Tuple)) and e.args[0].elts \
                and not any(isinstance(x, ast.Starred) for x in e.args[0].elts):
            return ast.Set(e.args[0].elts), [ORDER]
        if e.func.id == "dict" and not e.args and all(k.arg for k in e.keywords):
            return ast.Dict([ast.Constant(k.arg) for k in e.keywords], [k.value for k in e.keywords]), []
        if e.func.id == "open" and len(e.args) == 2 and isinstance(e.args[1], ast.Constant) and e.args[1].value in ("r", "rt"):
            return ast.Call(e.func, e.args[:1], e.keywords), []
        if e.func.id == "list" and not e.args and not e.keywords:
            return ast.List([], ast.Load()), []
        return None

    def visit(self, e):
        same = self.found(e) if isinstance(e, ast.expr) and ast.dump(e) not in self.leave else None
        if same:
            e, assumed = same
            self.assumed += [a for a in assumed if a not in self.assumed]
        inner = isinstance(e, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and self.top is not e
        self.inner += inner
        e = self.generic_visit(e)
        self.inner -= inner
        if isinstance(e, ast.With):
            return self.suppressed(e)
        if isinstance(e, ast.ClassDef) and [ast.dump(b) for b in e.bases] == ["Name(id='object', ctx=Load())"] and not self.rebound & {"object", "*"}:
            e.bases = []
        if isinstance(e, ast.ExceptHandler) and e.type is None and not self.rebound & {"BaseException", "*"}:
            e.type = ast.Name("BaseException", ast.Load())
        if isinstance(e, ast.ExceptHandler) and isinstance(e.type, ast.Tuple):
            names = {ast.dump(x): x for x in e.type.elts}
            if len(names) < len(e.type.elts) and "Name(id='OSError', ctx=Load())" in names:
                e.type = list(names.values())[0] if len(names) == 1 else ast.Tuple(list(names.values()), ast.Load())
        return e

    def suppressed(self, w):
        """`with contextlib.suppress(E): ..` as `try: .. except E: pass`"""
        call = w.items[0].context_expr
        if len(w.items) > 1 or w.items[0].optional_vars or not isinstance(call, ast.Call) or call.keywords or not call.args \
                or any(isinstance(a, ast.Starred) for a in call.args) or ast.unparse(call.func) not in ("contextlib.suppress", "suppress"):
            return w
        given = call.args[0] if len(call.args) == 1 else ast.Tuple(call.args, ast.Load())
        for a in (f"{ast.unparse(call.func)} is that of Python's library",
                  f"{ast.unparse(given)}: these are exceptions, and what is raised is no ExceptionGroup, of which suppress() takes out a part"):
            if a not in self.assumed:
                self.assumed.append(a)
        return ast.Try(w.body, [ast.ExceptHandler(given, None, [ast.Pass()])], [], [])

    def run(self, function):
        self.top = function
        return self.visit(function)


class Unhinted(ast.NodeTransformer):
    """`x: T = v` as `x = v`.  Python doesn't work out the hints of a function's own variables; in a class it does."""

    def visit_ClassDef(self, node):
        return node

    def visit_AnnAssign(self, node):
        return ast.Assign([node.target], node.value) if node.value else ast.AnnAssign(node.target, ast.Constant(None), None, node.simple)


def returned_directly(f, leave=()):
    """`x = v; return x` as `return v`, where nothing else can see x between the two: no function inside, no `finally` that has it,
    and nothing that lists the variables.  `leave`: dumps of statements `x = v` that the other version has too.  And x must be as local as before to the rest: either nothing else reads it, or it is
    still set elsewhere."""
    inside = [n for n in ast.walk(f) if n is not f]
    if any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
           or (isinstance(n, ast.Name) and n.id in ("locals", "vars", "eval", "exec", "dir")) for n in inside):
        return f
    kept = {n for x in inside if isinstance(x, (ast.Global, ast.Nonlocal)) for n in x.names}
    for x in inside:
        if isinstance(x, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            kept |= {n.id for n in ast.walk(x) if isinstance(n, ast.Name)}
        if isinstance(x, (ast.Try, ast.TryStar)):
            kept |= {n.id for s in x.finalbody for n in ast.walk(s) if isinstance(n, ast.Name)}
    for part in [f, *inside]:
        for field in ("body", "orelse", "finalbody"):
            block = getattr(part, field, None)
            if not isinstance(block, list) or len(block) < 2:
                continue
            first, last = block[-2:]
            if not (isinstance(first, ast.Assign) and len(first.targets) == 1 and isinstance(first.targets[0], ast.Name)
                    and isinstance(last, ast.Return) and isinstance(last.value, ast.Name) and last.value.id == first.targets[0].id not in kept) \
                    or ast.dump(first) in leave:
                continue
            others = [n for n in ast.walk(f) if isinstance(n, ast.Name) and n.id == last.value.id and n not in (first.targets[0], last.value)]
            if not others or any(isinstance(n.ctx, ast.Store) for n in others) or last.value.id in {a.arg for a in ast.walk(f) if isinstance(a, ast.arg)}:
                block[-2:] = [ast.Return(first.value)]
    return f


SCOPE = ("locals", "vars", "eval", "exec", "dir", "super", "__class__")


def names_in(nodes):
    return {n.id for x in nodes for n in ast.walk(x) if isinstance(n, ast.Name)}


def written_out(f, rebound, leave):
    """`return any(..)`, `return all(..)` and `return bool(..)` as the loops and ifs that they stand for, `for x in y: yield x` as
    `yield from y`, and what that assumes.  `leave`: dumps of statements that the other version has too."""
    assumed = []
    outside = {n for x in ast.walk(f) if isinstance(x, (ast.Global, ast.Nonlocal)) for n in x.names}
    everything = [n.id for n in ast.walk(f) if isinstance(n, ast.Name)] + [a.arg for a in ast.walk(f) if isinstance(a, ast.arg)]
    said = lambda value: ast.Return(ast.Constant(value))   # noqa: E731

    def only_here(names, part):
        """No other place in the function has these names, so whether they are its variables makes no difference there."""
        here = [n.id for n in ast.walk(part) if isinstance(n, ast.Name)] + [a.arg for a in ast.walk(part) if isinstance(a, ast.arg)]
        return not names & outside and all(everything.count(n) == here.count(n) for n in names)

    def loop(s):
        call = s.value if isinstance(s, ast.Return) else None
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and len(call.args) == 1 and not call.keywords) \
                or call.func.id not in ("any", "all", "bool") or rebound & {call.func.id, "*"} or isinstance(call.args[0], ast.Starred):
            return None
        e, kind = call.args[0], call.func.id
        if kind == "bool":
            return [ast.If(e, [said(True)], []), said(False)]
        if not isinstance(e, ast.GeneratorExp) or names_in([e]) & set(SCOPE) \
                or any(isinstance(n, (ast.Await, ast.Yield, ast.YieldFrom, ast.NamedExpr, ast.Lambda, ast.comprehension)) and getattr(n, "is_async", 1)
                       for n in ast.walk(e)):
            return None
        targets = names_in(g.target for g in e.generators)
        # a name that is both given by the loop and read by what it goes over is two variables here, and one in a loop
        if not only_here(targets, s) or targets & names_in(g.iter for g in e.generators[:1]):
            return None
        body = [ast.If(e.elt, [said(True)], []) if kind == "any" else ast.If(ast.UnaryOp(ast.Not(), e.elt), [said(False)], [])]
        for g in reversed(e.generators):
            for test in reversed(g.ifs):
                body = [ast.If(test, body, [])]
            body = [ast.For(g.target, g.iter, body, [])]
        if any(isinstance(n, (ast.Call, ast.Attribute, ast.Subscript, ast.BinOp, ast.Compare)) for n in ast.walk(e.elt)) or len(e.generators) > 1 or e.generators[0].ifs:
            assumed.append(f"no StopIteration comes out of {ast.unparse(e)}, as that is a RuntimeError in it")
        return [*body, said(kind == "all")]

    def passed_on(s):
        if not (isinstance(s, ast.For) and not s.orelse and len(s.body) == 1 and isinstance(s.body[0], ast.Expr) and isinstance(s.body[0].value, ast.Yield)
                and isinstance(s.target, ast.Name) and isinstance(s.body[0].value.value, ast.Name) and s.body[0].value.value.id == s.target.id):
            return None
        if not only_here({s.target.id}, s) or s.target.id in names_in([s.iter]):
            return None
        assumed.append(f"{f.name}() is only gone over: nobody uses send(), throw() or close() on what it gives, as `yield from {ast.unparse(s.iter)}` passes them on")
        return [ast.Expr(ast.YieldFrom(s.iter))]

    def go(part):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(part, field, None)
            if isinstance(block, list):
                out = []
                for s in block:
                    out += (ast.dump(s) not in leave and (loop(s) or passed_on(s))) or [s]
                    if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        go(s)
                setattr(part, field, out)
        for h in getattr(part, "handlers", []) + getattr(part, "cases", []):
            go(h)

    if not isinstance(f, ast.AsyncFunctionDef):
        go(f)
    return assumed


def method_of(tree, node):
    """(class, first parameter) if a function is a method, right in a class at the top of the file, that keeps its first parameter."""
    first = [*node.args.posonlyargs, *node.args.args][:1]
    home = next((c.name for c in tree.body if isinstance(c, ast.ClassDef) and node in c.body), None)
    kept = first and not any((isinstance(n, ast.Name) and n.id == first[0].arg and not isinstance(n.ctx, ast.Load))
                             or (isinstance(n, ast.Nonlocal) and first[0].arg in n.names)
                             or (isinstance(n, ast.ExceptHandler) and n.name == first[0].arg)
                             or (isinstance(n, (ast.MatchAs, ast.MatchStar)) and n.name == first[0].arg)
                             or (isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n is not node and n.name == first[0].arg)
                             or (isinstance(n, (ast.Import, ast.ImportFrom)) and any((a.asname or a.name.split(".")[0]) == first[0].arg for a in n.names))
                             for n in ast.walk(node))
    return (home, first[0].arg) if home and kept else None


def alike(old, new, rebound, methods):
    """The two versions with what both spell differently in one spelling, and what that assumes."""
    old, new = copy.deepcopy(old), copy.deepcopy(new)
    for f in (old, new):
        for n in ast.walk(f):
            if isinstance(n, ast.Constant):
                n.kind = None   # u"x" is "x"
    old, new = (Unhinted().visit(f) for f in (old, new))
    sets = [{ast.dump(n) for n in ast.walk(f) if isinstance(n, ast.Assign)} for f in (old, new)]
    old, new = (returned_directly(f, other) for f, other in zip((old, new), reversed(sets)))
    sets = [{ast.dump(n) for n in ast.walk(f) if isinstance(n, (ast.Return, ast.For))} for f in (old, new)]
    first = [a for f, other in zip((old, new), reversed(sets)) for a in written_out(f, set(rebound), other)]
    has = [{ast.dump(n) for n in ast.walk(f) if isinstance(n, ast.expr)} for f in (old, new)]
    out, assumed = [], list(dict.fromkeys(first))
    for f, other, method in zip((old, new), reversed(has), methods):
        modern = Modern(other, set(rebound), method)
        out.append(ast.fix_missing_locations(modern.run(f)))
        assumed += [a for a in modern.assumed if a not in assumed]
    return out, assumed
