"""Attacks `tq debt OLD --against NEW`: plants one mistake in the old or the new version of each function that changed, and sees
whether it passes.

    python check_against.py OLD NEW ..      # pairs of folders, such as a package and what a tool made of it
    python check_against.py --self-test     # break the comparison in a dozen ways, and see that the attack notices each

check_flow.py does this for the control flow alone.  Here the comparison of spellings (tq/debt/modern.py) is in it too, and most
mistakes are in expressions.  A mistake that passes is shown, unless it is a change of statements that makes no difference in 400
runs, where everything unknown happens at random.  The provers are not needed: Rattle proves that two sides with the same traces
do the same, and this is about which sides have the same traces.
"""
import ast
import collections
import copy
import difflib
import functools
import multiprocessing
import os
import random
import re
import sys
import tempfile
import warnings
import zlib

sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."), os.path.dirname(os.path.abspath(__file__))]

import check_flow  # noqa: E402

from tq.debt import cli, flow, modern, tidy  # noqa: E402
from tq.debt.model import Unsupported  # noqa: E402

OTHER = {ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt,
         ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is, ast.Add: ast.Sub, ast.Sub: ast.Add, ast.And: ast.Or, ast.Or: ast.And}


def mistakes_at(n, names):
    """(what is wrong, does it) for one node; each is given a copy of the node to spoil."""
    def of_list(field, least=0):
        size = len(getattr(n, field))
        for i in range(size):
            if size > least:
                yield f"one of {field} left out", lambda m, i=i: getattr(m, field).pop(i)
            one, two = (ast.dump(x).replace(", kind='u'", "") for x in (getattr(n, field)[i], getattr(n, field)[min(i + 1, size - 1)]))
            if one != two:
                yield f"two of {field} swapped", lambda m, i=i: getattr(m, field).__setitem__(slice(i, i + 2), getattr(m, field)[i:i + 2][::-1])

    if isinstance(n, ast.Name):
        for other in [x for x in names if x != n.id] + ["another"]:
            yield "another name", lambda m, other=other: setattr(m, "id", other)
        if n.id in ("any", "all"):
            yield "any for all", lambda m: setattr(m, "id", "all" if n.id == "any" else "any")
    elif isinstance(n, ast.Constant):
        v = n.value
        if isinstance(v, bool) or v is None:
            yield "another constant", lambda m: setattr(m, "value", {True: False, False: None, None: False}[v])
        elif isinstance(v, (int, float, complex)):
            yield "another number", lambda m: setattr(m, "value", v + 1)
        elif isinstance(v, (str, bytes)):
            yield "another text", lambda m: setattr(m, "value", v + v[:1] if v else v + type(v)(b"_" if isinstance(v, bytes) else "_"))
    elif isinstance(n, ast.Attribute):
        yield "another attribute", lambda m: setattr(m, "attr", m.attr + "_")
    elif isinstance(n, ast.Call):
        yield from of_list("args")
        yield from of_list("keywords")
    elif isinstance(n, (ast.List, ast.Tuple, ast.Set)):
        yield from of_list("elts", 1)
    elif isinstance(n, ast.keyword) and n.arg:
        yield "another keyword", lambda m: setattr(m, "arg", m.arg + "_")
    elif isinstance(n, ast.Compare):
        yield "another comparison", lambda m: m.ops.__setitem__(0, OTHER[type(m.ops[0])]())
        yield "sides swapped", lambda m: (m.comparators.append(m.left), setattr(m, "left", m.comparators.pop(0)))
    elif isinstance(n, (ast.BinOp, ast.BoolOp)) and type(n.op) in OTHER:
        yield "another operator", lambda m: setattr(m, "op", OTHER[type(m.op)]())
        if isinstance(n, ast.BinOp):
            yield "sides swapped", lambda m: m.__dict__.update(left=m.right, right=m.left)
    elif isinstance(n, ast.comprehension):
        yield from of_list("ifs")
    elif isinstance(n, ast.FormattedValue):
        yield "another conversion", lambda m: setattr(m, "conversion", -1 if m.conversion == ord("r") else ord("r"))
        if n.format_spec and ast.unparse(n.format_spec) not in ("f'd'", 'f"d"'):   # {x:d} is {x} for an int, which `assumes` has
            yield "its format left out", lambda m: setattr(m, "format_spec", None)
    elif isinstance(n, ast.ExceptHandler):
        yield "another exception", lambda m: setattr(m, "type", ast.Name("Another", ast.Load()))
        if isinstance(n.type, ast.Tuple):
            yield "only one of the exceptions", lambda m: setattr(m, "type", m.type.elts[0])
    elif isinstance(n, ast.YieldFrom):
        yield "yield for yield from", lambda m: setattr(m, "__class__", ast.Yield)
    elif isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
        yield "not left out", lambda m: setattr(m, "operand", ast.UnaryOp(ast.Not(), m.operand))
    elif isinstance(n, ast.If):
        if not re.search(r"version_info|\bpy[23]\b|is_py[23]", ast.unparse(n.test), re.I):   # to drop these is what new versions do
            yield "its test left out", lambda m: setattr(m, "test", ast.Constant(True))
    elif isinstance(n, ast.Return) and n.value and not (isinstance(n.value, ast.Constant) and n.value.value is None):
        yield "nothing returned", lambda m: setattr(m, "value", ast.Constant(None))


def no_matter(function):
    """The nodes in which a mistake makes no difference: a text that stands alone, a variable's type hint, and what comes after a raise, return, break or continue."""
    out = set()
    for n in ast.walk(function):
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant):
            out.add(id(n.value))
        if isinstance(n, ast.AnnAssign):   # no hint of a function's own variables is worked out
            out |= {id(x) for x in ast.walk(n.annotation)}
        for field in ("body", "orelse", "finalbody"):
            block = getattr(n, field, None)
            if isinstance(block, list):
                left = next((i for i, s in enumerate(block) if isinstance(s, (ast.Raise, ast.Return, ast.Break, ast.Continue))), len(block))
                out |= {id(x) for s in block[left + 1:] for x in ast.walk(s)}
    return out


class Plain(ast.NodeTransformer):
    """What Python itself defines to be the same, in one spelling: a default written out, and the two old names of OSError."""

    def visit_Call(self, e):
        self.generic_visit(e)
        given = [ast.unparse(a).lower() for a in e.args]
        method = isinstance(e.func, ast.Attribute) and e.func.attr
        if (method == "get" and given[1:] == ["none"]) or (isinstance(e.func, ast.Name) and e.func.id == "open" and given[1:] in (["'r'"], ["'rt'"])) \
                or (method == "encode" and isinstance(e.func.value, ast.Constant) and given in (["'utf-8'"], ["'utf8'"])):
            e.args.pop()
        if method == "format" and isinstance(e.func.value, ast.Constant) and not set("{}") & set(str(e.func.value.value)) and all(isinstance(a, ast.Name) for a in e.args):
            e.args = []   # there is nothing to fill in
        if ast.unparse(e.func) in ("contextlib.suppress", "suppress"):
            e.args = [self.kinds(e.args)]
        return e

    def kinds(self, each):
        return ast.Name(", ".join(sorted({"OSError" if isinstance(x, ast.Name) and x.id in modern.SAME_ERRORS else ast.unparse(x) for x in each})), ast.Load())

    def visit_ExceptHandler(self, h):
        self.generic_visit(h)
        if h.type:
            h.type = self.kinds(h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])
        return h


def plain(function):
    return ast.dump(Plain().visit(copy.deepcopy(function)))


def mistakes(function, pick, most):
    nodes, skip, as_it_is = list(ast.walk(function)), no_matter(function), plain(function)
    names = sorted({n.id for n in nodes if isinstance(n, ast.Name)})
    pick.shuffle(names)
    every = [(at, i) for at, n in enumerate(nodes) if id(n) not in skip for i, _ in enumerate(mistakes_at(n, names))]
    for at, i in pick.sample(every, min(most, len(every))):
        new = copy.deepcopy(function)
        what, spoil = list(mistakes_at(nodes[at], names))[i]
        m = list(ast.walk(new))[at]
        spoil(m)
        if plain(new) != as_it_is:
            yield what, new


def judge(old, new, taken, methods, rebound):
    """What cli.changed and the comparison say of two versions: do they pass?"""
    try:
        versions, _ = modern.alike(old, new, taken, methods)
        return all(p.traces(0) == p.traces(1) for p in flow.pieces(*map(flow.own, versions), rebound))
    except Unsupported:
        return False


def far(f, g):
    """How many lines two functions differ in."""
    one, two = (ast.unparse(x).splitlines() for x in (f, g))
    return sum(d[0] in "+-" for d in difflib.ndiff(one, two))


def read_names(function):
    """The names that are read, set for others to see, or among the variables of a function that lists them"""
    names = [n for n in ast.walk(function) if isinstance(n, ast.Name)]
    read = {n.id for n in names if not isinstance(n.ctx, ast.Store)} | {n for x in ast.walk(function) if isinstance(x, (ast.Global, ast.Nonlocal)) for n in x.names}
    read |= flow.mentioned_inside(function)
    read |= {x.target.id for x in ast.walk(function) if isinstance(x, ast.AugAssign) and isinstance(x.target, ast.Name)}
    listed = read & {"locals", "vars", "eval", "exec", "dir"} or any(isinstance(n, ast.ClassDef) for n in ast.walk(function))
    return sorted(n.id for n in names if listed or n.id in read)


def endless(function):
    """The text of a function, with `while 1` and the like in one spelling"""
    function = copy.deepcopy(function)
    for n in ast.walk(function):
        if isinstance(n, ast.While) and isinstance(n.test, ast.Constant):
            n.test = ast.Constant(bool(n.test.value))
    return ast.unparse(function)


def without_unread(function):
    """The function without setting what nothing reads: to do that at another time, or not, makes no difference."""
    function = copy.deepcopy(function)
    read = set(read_names(function)) | {a.arg for a in ast.walk(function) if isinstance(a, ast.arg)}

    class Without(ast.NodeTransformer):
        def visit_Assign(self, s):
            unread = len(s.targets) == 1 and isinstance(s.targets[0], ast.Name) and s.targets[0].id not in read
            return s if not unread else ast.Pass() if isinstance(s.value, ast.Constant) else ast.Expr(s.value)
    return ast.fix_missing_locations(Without().visit(function))


def tests_of(function):
    """Every test in a function, those in any(.. for .. if ..) too"""
    return {ast.unparse(t) for n in ast.walk(function) for t in [*([n.test] if hasattr(n, "test") else []), *getattr(n, "ifs", [])]}


def own_test(good, bad):
    """The test that a mistake has left out"""
    return next(ast.unparse(x.test) for x, y in zip(ast.walk(good), ast.walk(bad)) if isinstance(x, ast.If) and ast.dump(x.test) != ast.dump(y.test))


def attack(pair, most=12, statements=True):
    warnings.simplefilter("ignore")
    count, passed = collections.Counter(), []
    pick = random.Random(zlib.crc32(pair[2].encode()))
    try:
        old, new = cli.both_read(*pair[:2])[1]
    except (SyntaxError, UnicodeDecodeError, ValueError, RecursionError):
        return count, passed
    taken = {n for m in (old, new) for n in [*m.bound, *m.top, *(x.arg for x in ast.walk(m.tree) if isinstance(x, ast.arg))]}
    rebound, a, b = cli.rebound_in(old, new), tidy.functions(old.tree), tidy.functions(new.tree)
    for name in a:
        if name not in b or ast.dump(flow.own(a[name])) == ast.dump(flow.own(b[name])):
            continue
        one, two = (flow.own(flow.without_notes(f[name])) for f in (a, b))
        methods = [modern.method_of(m.tree, f[name]) for m, f in ((old, a), (new, b))]
        # Refused ones too: a rule that is wrong refuses the right version, and it is a mistake in it that passes.
        fine = judge(one, two, taken, methods, rebound)
        count["functions that pass" if fine else "functions that are refused"] += 1
        for side, good in enumerate((one, two)):
            runs = check_flow.runs(good) if statements else None
            for what, bad in [*mistakes(good, pick, most), *(("statements", x) for x in check_flow.changes(good, pick) if statements)]:
                ast.fix_missing_locations(bad)
                if what == "another name" and read_names(bad) == read_names(good):
                    continue   # that of a variable that nothing reads
                if what == "another number" and endless(bad) == endless(good):
                    continue   # while 2
                count["mistakes planted"] += 1
                if judge(*((one, bad) if side else (bad, two)), taken, methods, rebound):
                    if ast.dump(without_unread(bad)) == ast.dump(without_unread(good)):   # what a variable is set to that nothing reads
                        count["changes that make no difference"] += 1
                        continue
                    runs = runs or check_flow.runs(good)
                    if what in ("statements", "not left out", "another comparison") and (check_flow.apart(runs, bad) is None or check_flow.apart(check_flow.runs(without_unread(good)), without_unread(bad)) is None):
                        count["changes that make no difference"] += 1
                    elif not fine and (far(bad, one if side else two) < far(one, two) or (
                            what == "its test left out" and own_test(good, bad) not in tests_of(one if side else two))):
                        count["mistakes that take back what was refused"] += 1
                    else:
                        count["passed", what] += 1
                        passed.append((pair[2], name, f"{what}, in the {'new' if side else 'old'} one", ast.unparse(good), ast.unparse(bad)))
    return count, passed


EXAMPLES = [   # each rule of modern.py, before and after
    ("return g('{} {x!r:>5}'.format(a, x=b))", "return g(f'{a} {b!r:>5}')"),
    ("return '%s: %r%%' % (a, b)", "return f'{a}: {b!r}%'"),
    ("return g('%02x of %.2f' % (a, b))", "return g(f'{a:02x} of {b:.2f}')"),
    ("return g('x' + a + ':' + b)", "return g(f'x{a}:{b}')"),
    ("return g('p' + 'q%s' % a + b)", "return g('p' + f'q{a}' + b)"),
    ("return g(', '.join([a, 'x', b]))", "return g(f'{a}, x, {b}')"),
    ("return g(f'{repr(a)}: {str(b)}')", "return g(f'{a!r}: {b!s}')"),
    ("x = g(a, b)\n        h(b)", "y = g(a, b)\n        h(b)"),
    ("x = 'c'\n        def i(): return x\n        return g(i, dict(a=a))", "x = 'c'\n        def i(): return x\n        return g(i, {'a': a})"),
    ("return super(C, self).f(a, b)", "return super().f(a, b)"),
    ("return g(set([a, b, 1]))", "return g({a, b, 1})"),
    ("self.assertEquals(a, b)", "self.assertEqual(a, b)"),
    ("return g(set([h(x) for x in a if b]))", "return g({h(x) for x in a if b})"),
    ("return g(list(h(x) for x in a))", "return g([h(x) for x in a])"),
    ("return g(sorted(list(a), key=b))", "return g(sorted(a, key=b))"),
    ("while 1: g(a)", "while True: g(a)"),
    ("return g(dict(a=a, b=b))", "return g({'a': a, 'b': b})"),
    ("return a.get(b, None)", "return a.get(b)"),
    ("return g('x y z'.split())", "return g(['x', 'y', 'z'])"),
    ("with open(a, 'r') as h: g(h)", "with open(a) as h: g(h)"),
    ("try: g(a)\n        except (IOError, OSError): h(b)", "try: g(a)\n        except OSError: h(b)"),
    ("try: g(a)\n        except (KeyError, OSError): pass", "with contextlib.suppress(KeyError, OSError): g(a)"),
    ("return a + [b, 1] + [2]", "return [*a, b, 1, 2]"),
    ("return (1, b) + a", "return (1, b, *a)"),
    ("x = g(a, b)\n        return x", "return g(a, b)"),
    ("if g(a): return True\n        return False", "return bool(g(a))"),
    ("for x in a:\n            if x:\n                if g(x): return True\n        return False", "return any(g(x) for x in a if x)"),
    ("for x in a:\n            if not g(x, b): return False\n        return True", "return all(g(x, b) for x in a)"),
    ("for x in g(a): yield x\n        h(b)", "yield from g(a)\n        h(b)"),
]
BREAKAGES = [   # (what modern.py says, what it says when broken)
    ("ast.FormattedValue(value, conversion,", "ast.FormattedValue(value, -1,"),
    ("ast.JoinedStr([ast.Constant(spec)]) if spec else None", "None"),
    ('ord("r") if kind == "r" else -1', "-1"),
    ("values[-1] = ast.Constant(values[-1].value + x.value)", "pass"),
    ('ord("r") if x.func.id == "repr" else ord("s")', "-1"),
    ("block[i] = ast.Pass() if isinstance(s.value, ast.Constant) else ast.Expr(s.value)", "block[i] = ast.Pass()"),
    ("ast.SetComp(one.elt, one.generators)", "ast.SetComp(one.elt, one.generators[:0] or [ast.comprehension(one.generators[0].target, one.generators[0].iter, [], 0)])"),
    ("    kept |= mentioned_inside(f)\n", ""),
    ("for x in e.type.elts}", "for x in e.type.elts[:1]}"),
    ('said(kind == "all")', "said(False)"),
    ("else ast.If(ast.UnaryOp(ast.Not(), e.elt)", "else ast.If(e.elt"),
    ("for test in reversed(g.ifs):", "for test in []:"),
    ("ast.If(e, [said(True)], []), said(False)", "ast.If(e, [said(True)], []), said(None)"),
    ("values += x.elts", "values += x.elts[:1]"),
    ("return ast.Set(e.args[0].elts)", "return ast.Set(e.args[0].elts[:2])"),
    ("on.value.split(*(x.value for x in a))", "on.value.split()[:2]"),
    ("[k.value for k in e.keywords]), []", "[e.keywords[0].value for k in e.keywords]), []"),
    ("ast.Tuple(call.args, ast.Load())", "call.args[0]"),
    ("ast.Call(e.func, a[:1], []), [f", "ast.Call(e.func, [], []), [f"),
    ("ast.Call(e.func, e.args[:1], e.keywords), []", "ast.Call(e.func, [], e.keywords), []"),
    ("block[-2:] = [ast.Return(first.value)]", "block[-2:] = [ast.Return(ast.Constant(None))]"),
    ("[ast.Expr(ast.YieldFrom(s.iter))]", "[ast.Expr(ast.Yield(s.iter))]"),
]


def on_examples(statements):
    with tempfile.TemporaryDirectory() as folder:
        paths = [os.path.join(folder, name) for name in ("old.py", "new.py")]
        for path, side in zip(paths, zip(*EXAMPLES)):
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("class C(D):\n" + "".join(f"    def f{i}(self, a, b):\n        {body}\n" for i, body in enumerate(side)))
        return attack((*paths, "examples"), 10 ** 6, statements)


def self_test():
    """The breakages that the attack does not notice; and what passes if nothing is broken."""
    with open(modern.__file__, encoding="utf-8") as handle:
        source = handle.read()
    count, passed = on_examples(True)
    missed = [] if count["functions that pass"] == len(EXAMPLES) else ["the examples should all pass"]
    kept = dict(vars(modern))
    try:
        for right, wrong in BREAKAGES:
            assert source.count(right) == 1, f"modern.py has changed: {right}"
            exec(compile(source.replace(right, wrong), modern.__file__, "exec"), vars(modern))   # noqa: S102
            if not set(on_examples(False)[1]) - set(passed):   # what passes anyway shows nothing
                missed.append(right)
    finally:
        vars(modern).update(kept)
    return missed, passed


def main():
    if sys.argv[1:] == ["--self-test"]:
        missed, passed = self_test()
        print(f"{len(BREAKAGES) - len(missed)} of {len(BREAKAGES)} breakages noticed, {len(passed)} mistakes passed with nothing broken", *missed, *passed, sep="\n    ")
        return bool(missed or passed)
    tops = sys.argv[1:]
    if not tops or len(tops) % 2:
        sys.exit(__doc__)
    pairs = []
    for old, new in zip(tops[::2], tops[1::2]):
        for path in cli.python_files([old]):
            at = os.path.relpath(path, old)
            if os.path.exists(os.path.join(new, at)):
                pairs.append((path, os.path.join(new, at), at))
    count, passed = collections.Counter(), []
    with multiprocessing.Pool() as pool:
        for c, p in pool.imap(functools.partial(attack), pairs, chunksize=4):
            count += c
            passed += p
    for k, n in sorted(count.items(), key=str):
        print(f"{n:,} {k if isinstance(k, str) else ': '.join(k)}")
    if not count["mistakes planted"]:
        sys.exit("nothing checked")
    for path, name, what, good, bad in passed:
        print(f"PASSED {path} {name}: {what}")
        print("\n".join("    " + d[:170] for d in difflib.ndiff(good.splitlines(), bad.splitlines()) if d[0] in "+-"))
    print(f"{len(passed)} passed")
    return bool(passed)


if __name__ == "__main__":
    sys.exit(main())
