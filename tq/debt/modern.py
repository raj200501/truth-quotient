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


class Modern(ast.NodeTransformer):
    """`leave`: dumps of expressions to leave as they are, as both versions have them.  `method`: (class, first parameter) or None."""

    def __init__(self, leave, rebound, method):
        self.leave, self.rebound, self.method, self.assumed, self.inner = leave, rebound, method, [], 0

    def found(self, e):
        """(the common spelling, what that assumes) of an expression, or None"""
        if isinstance(e, ast.BinOp) and isinstance(e.op, ast.Mod) and isinstance(e.left, ast.Constant) and isinstance(e.left.value, str):
            return from_percent(e)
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
        if isinstance(e, ast.ClassDef) and [ast.dump(b) for b in e.bases] == ["Name(id='object', ctx=Load())"] and not self.rebound & {"object", "*"}:
            e.bases = []
        if isinstance(e, ast.ExceptHandler) and isinstance(e.type, ast.Tuple):
            names = {ast.dump(x): x for x in e.type.elts}
            if len(names) < len(e.type.elts) and "Name(id='OSError', ctx=Load())" in names:
                e.type = list(names.values())[0] if len(names) == 1 else ast.Tuple(list(names.values()), ast.Load())
        return e

    def run(self, function):
        self.top = function
        return self.visit(function)


class Unhinted(ast.NodeTransformer):
    """`x: T = v` as `x = v`.  Python doesn't work out the hints of a function's own variables; in a class it does."""

    def visit_ClassDef(self, node):
        return node

    def visit_AnnAssign(self, node):
        return ast.Assign([node.target], node.value) if node.value else ast.AnnAssign(node.target, ast.Constant(None), None, node.simple)


def returned_directly(f):
    """`x = v; return x` as `return v`, where nothing else can see x between the two: no function inside, no `finally` that has it,
    and nothing that lists the variables.  And x must be as local as before to the rest: either nothing else reads it, or it is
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
                    and isinstance(last, ast.Return) and isinstance(last.value, ast.Name) and last.value.id == first.targets[0].id not in kept):
                continue
            others = [n for n in ast.walk(f) if isinstance(n, ast.Name) and n.id == last.value.id and n not in (first.targets[0], last.value)]
            if not others or any(isinstance(n.ctx, ast.Store) for n in others) or last.value.id in {a.arg for a in ast.walk(f) if isinstance(a, ast.arg)}:
                block[-2:] = [ast.Return(first.value)]
    return f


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
    old, new = (returned_directly(Unhinted().visit(f)) for f in (old, new))
    has = [{ast.dump(n) for n in ast.walk(f) if isinstance(n, ast.expr)} for f in (old, new)]
    out, assumed = [], []
    for f, other, method in zip((old, new), reversed(has), methods):
        modern = Modern(other, set(rebound), method)
        out.append(ast.fix_missing_locations(modern.run(f)))
        assumed += [a for a in modern.assumed if a not in assumed]
    return out, assumed
