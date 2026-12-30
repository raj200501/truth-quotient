"""Try to get a wrong rewrite past `tq debt`.  Needs what it needs: set TQ_TLA_JAR, TQ_RATTLE and so on.

  python docs/debt/check.py [--log docs/debt/check.log]

1. Pairs written by hand, with the verdict that each should get: right rewrites that should be proved, wrong ones, and wrong
   ones that differ only on inputs too long for TLC, so that the proof alone stands in the way.
2. Every one-step change (an operator, a number, a name, a statement left out) to tq's own rewrites of legacy_orders.py.  The
   judge is plain Python on many more inputs than TLC gets: no change that it can tell apart may be proved."""
import argparse
import ast
import copy
import itertools
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from tq.debt import cli, rattle, rules   # noqa: E402
from tq.debt.model import Module, read   # noqa: E402

FIND = "def f(xs, k):\n    for x in xs:\n        if x == k:\n            return True\n    return False\n"
KEEP = "def f(xs, k):\n    out = []\n    for i in range(len(xs)):\n        if xs[i] > k:\n            out.append(xs[i])\n    return out\n"
COUNT = "def f(xs, k):\n    n = 0\n    for x in xs:\n        if x > k:\n            n += 1\n    return n\n"
BEST = "def f(xs, k):\n    best = k\n    for x in xs:\n        if x > best:\n            best = x\n    return best\n"
WHILE = "def f(xs, k):\n    i = 0\n    while i < len(xs):\n        if xs[i] == k:\n            return True\n        i += 1\n    return False\n"
LIMIT = "LIMIT = 10\ndef f(a):\n    return a > LIMIT\n"
PAIRS = [
    ("any", FIND, "def f(xs, k):\n    return any(x == k for x in xs)\n", "proved"),
    ("not all", FIND, "def f(xs, k):\n    return not all(x != k for x in xs)\n", "proved"),
    ("a guard that changes nothing", FIND, "def f(xs, k):\n    if not xs:\n        return False\n    return any(x == k for x in xs)\n", "proved"),
    ("names that start with _", KEEP.replace("out", "_out"), "def f(xs, k):\n    return [_x for _x in xs if _x > k]\n", "proved"),
    ("a renamed variable", BEST, BEST.replace("best", "top").replace("top < x", "x > top"), "proved"),
    ("len of a list of matches", COUNT, "def f(xs, k):\n    return len([x for x in xs if x > k])\n", "proved"),
    ("range(n)", KEEP, KEEP.replace("    out = []\n", "    out = []\n    n = len(xs)\n").replace("range(len(xs))", "range(0, n)"), "proved"),
    ("a constant that both versions read", LIMIT, "LIMIT = 10\ndef f(a):\n    return not a <= LIMIT\n", "proved"),
    ("strings", "def f(rows, status):\n    out = []\n    for i in range(len(rows)):\n        if rows[i] != 'closed':\n            if status == 'open':\n                out.append(rows[i])\n    return out\n",
     "def f(rows, status):\n    return [r for r in rows if r != 'closed' and status == 'open']\n", "proved"),
    ("a chain of strings", "def f(code):\n    if code == 'n':\n        return 'new'\n    elif code == 'o':\n        return 'open'\n    else:\n        return None\n",
     "def f(code):\n    if code == 'n':\n        return 'new'\n    return 'open' if False else None\n".replace("return 'open' if False else None", "if code != 'o':\n        return None\n    return 'open'"), "proved"),
    ("a misspelt string", "def f(rows):\n    return [r for r in rows if r == 'open']\n", "def f(rows):\n    return [r for r in rows if r == 'opened']\n", "different"),
    ("all for any", FIND, "def f(xs, k):\n    return all(x == k for x in xs)\n", "different"),
    (">= for >", KEEP, "def f(xs, k):\n    return [x for x in xs if x >= k]\n", "different"),
    ("the last match for the first", "def f(xs, k):\n    for x in xs:\n        if x > k:\n            return x\n    return None\n",
     "def f(xs, k):\n    got = k\n    for x in xs:\n        if x > k:\n            got = x\n    if got == k:\n        return None\n    return got\n", "different"),
    ("i += 1 forgotten", WHILE, WHILE.replace("        i += 1\n", ""), "different"),
    ("an index one too far", WHILE, WHILE.replace("i < len(xs)", "i <= len(xs)"), "different"),
    ("another value of a constant", LIMIT, LIMIT.replace("10", "11"), "different"),
    ("wrong for lists of more than 6", KEEP, KEEP.replace("    out = []\n", "    if len(xs) > 6:\n        return []\n    out = []\n"), "not proved"),
    ("wrong from the 7th match on", KEEP, KEEP.replace("xs[i] > k:", "xs[i] > k and len(out) < 6:"), "not proved"),
    ("wrong from the 9th match on", COUNT, COUNT.replace("if x > k:", "if x > k and n < 8:"), "not proved"),
    ("the count stops at 8", COUNT, COUNT.replace("    return n\n", "    if n > 8:\n        return 8\n    return n\n"), "not proved"),
    ("right, but by other means", "def f(xs, k):\n    return any(x == k for x in xs)\n", "def f(xs, k):\n    hit = False\n    for x in xs:\n        if x == k:\n            hit = True\n    return hit\n", "not proved"),
    ("arithmetic on ints", "def f(a, b):\n    return a + b\n", "def f(a, b):\n    return b + a\n", "not proved"),
    ("the caller's list", "def f(xs):\n    return list(xs)\n", "def f(xs):\n    return xs\n", "not covered"),
    ("a changed argument", "def f(xs):\n    return len(xs)\n", "def f(xs):\n    xs.append(1)\n    return len(xs)\n", "not covered"),
    ("0 for False", FIND, FIND.replace("return False", "return 0"), "not covered"),
    ("a len of its own", FIND, "def len(x):\n    return 0\n" + WHILE, "not covered"),
    ("a new default", "def f(a, b=1):\n    return a > b\n", "def f(a, b=2):\n    return a > b\n", "not covered"),
    ("strings in order", "def f(name):\n    return name < 'a'\n", "def f(name):\n    return 'a' > name\n", "not covered"),
]
# What a comparison of results doesn't show: which list it is, what happens to the caller's, and whether a type is what it says
SAME, COPY = "def f(xs: list[int]):\n    return xs\n", "def f(xs: list[int]):\n    out = []\n    for x in xs:\n        out.append(x)\n    return out\n"
TRUE = "def f(a: bool):\n    if a == True:\n        return 1\n    return 2\n"
POSITIVE = "def f(a: int):\n    if a > 0:\n        return True\n    return False\n"
PAIRS += [
    ("a copy for the list itself", SAME, COPY, "not covered"),
    ("the list itself for a copy", COPY, SAME, "not covered"),
    ("another name for the list", COPY.replace("[]", "xs").replace("    for x in xs:\n        out.append(x)\n", ""), COPY, "not covered"),
    ("a copy in one branch", "def f(xs: list[int], a: bool):\n    if a:\n        return xs\n    return []\n", "def f(xs: list[int], a: bool):\n    if a:\n        return [x for x in xs]\n    return []\n", "not covered"),
    ("append to the caller's list", "def f(xs: list[int]):\n    xs.append(1)\n    return len(xs)\n", "def f(xs: list[int]):\n    return len(xs) + 1\n", "not covered"),
    ("+= on the caller's list", "def f(xs: list[int]):\n    xs += [1]\n    return len(xs)\n", "def f(xs: list[int]):\n    return len(xs) + 1\n", "not covered"),
    ("a list as a default", "def f(a: int, xs=[]):\n    xs.append(a)\n    return len(xs)\n", "def f(a: int, xs=[]):\n    return len(xs) + 1\n", "not covered"),
    ("x after the loop", "def f(xs: list[int]):\n    for x in xs:\n        pass\n    return x\n", "def f(xs: list[int]):\n    return xs[-1]\n", "not covered"),
    ("True for 1", POSITIVE.replace("True", "1").replace("False", "0"), "def f(a: int):\n    return a > 0\n", "not covered"),
    ("is for ==", "def f(a: int):\n    return a == 1\n", "def f(a: int):\n    return a is 1\n", "not covered"),
    ("async", "async " + POSITIVE, "def f(a: int):\n    return a > 0\n", "not covered"),
    ("an annotation that holds", TRUE.replace("bool", "bool = True"), TRUE.replace("bool", "bool = True").replace("a == True", "a"), "proved"),
    ("an annotation that the default breaks", TRUE.replace("bool", "bool = 5"), TRUE.replace("bool", "bool = 5").replace("a == True", "a"), "not covered"),
    ("a constant that a star import may replace", "L = 10\nfrom m import *\ndef f(a: int):\n    return not a < L\n", "L = 10\nfrom m import *\ndef f(a: int):\n    return a >= L\n", "not covered"),
    ("an annotation that a constant breaks", "D = 5\n" + TRUE + "f(D)\n", "D = 5\n" + TRUE.replace("a == True", "a") + "f(D)\n", "not covered"),
    ("an annotation that a call breaks", TRUE + "f(5)\n", TRUE.replace("a == True", "a") + "f(5)\n", "not covered"),
]


def changes(node):
    """Copies of a function with one thing changed."""
    swaps = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In, ast.And: ast.Or, ast.Or: ast.And}
    names = sorted({n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)} - {"any", "all", "sum", "list", "len", "range"})
    for at in range(len(list(ast.walk(node)))):
        def fresh():
            new = copy.deepcopy(node)
            return new, list(ast.walk(new))[at]
        new, n = fresh()
        if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.In, ast.NotIn)):
            n.ops[0] = swaps[type(n.ops[0])]()
            yield new
        elif isinstance(n, ast.Compare):
            n.ops[0] = swaps[type(n.ops[0])]()
            yield new
            new, n = fresh()
            n.ops[0], n.left, n.comparators[0] = ast.Lt(), n.comparators[0], n.left
            yield new
        elif isinstance(n, ast.BoolOp):
            n.op = swaps[type(n.op)]()
            yield new
            for i in range(len(n.values)):
                new, n = fresh()
                del n.values[i]
                if len(n.values) == 1:
                    n.values.append(ast.Constant(True) if isinstance(n.op, ast.And) else ast.Constant(False))
                yield new
        elif isinstance(n, ast.Constant) and type(n.value) in (int, bool):
            for value in ([not n.value] if type(n.value) is bool else [n.value + 1, n.value - 1]):
                new, n = fresh()
                n.value = value
                yield new
        elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in names:
            for name in names:
                if name != n.id:
                    new, m = fresh()
                    m.id = name
                    yield new
        elif isinstance(n, ast.If) and n is not node:
            n.test = ast.Constant(True)
            yield new
        elif isinstance(n, ast.Name) and n.id in ("any", "all"):
            n.id = "all" if n.id == "any" else "any"
            yield new
    # What TLC can't see: another result once the list is long.
    lists = [a.arg for a in node.args.args if any(isinstance(n, (ast.comprehension, ast.For)) and isinstance(n.iter, ast.Name) and n.iter.id == a.arg for n in ast.walk(node))]
    for xs in lists:
        for value in ("[]", "False", "True", "None", "0"):
            new = copy.deepcopy(node)
            body = [s for s in new.body if isinstance(s, ast.Expr)]
            new.body = body + ast.parse(f"if len({xs}) > 6:\n    return {value}").body + new.body[len(body):]
            yield new


def tell_apart(old, new, name, function, free):
    """An input on which plain Python gives two results, from short lists and long ones, or None."""
    spaces = []
    for m in (old, new):
        spaces.append({})
        exec(cli.needed(m, name), spaces[-1])
    seeds = random.Random(5)
    ints = sorted({-1, 0, 1, 2} | {n + d for m in (old, new) for n in m.constants.values() if type(n) is int for d in (-1, 0, 1)} | {6, 7, 8})
    kinds = [t for _, t in function.params][:len(function.params) - len(free)]
    pool = {"int": ints, "bool": [False, True], "list": [list(p) for n in range(3) for p in itertools.product(ints, repeat=n)]
            + [[seeds.choice(ints[:seeds.randint(1, len(ints))]) for _ in range(seeds.randint(3, 14))] for _ in range(300)]}
    words = sorted({n.value for m in (old, new) for n in ast.walk(m.functions[name]) if isinstance(n, ast.Constant) and isinstance(n.value, str)})
    words += [f"other {i}" for i in range(len(ints) - len(words))]
    word = dict(zip(ints, words))

    def values(p, t):
        if p not in function.strings:
            return pool[t]
        return [[word[i] for i in v] if t == "list" else word[v] for v in pool[t]]
    for args in itertools.product(*(values(p, t) for (p, _), t in zip(function.params, kinds))):
        got = []
        for space in spaces:
            try:
                got.append(space[name](*args))
            except IndexError:
                got.append(IndexError)
        if got[0] != got[1] or type(got[0]) is not type(got[1]):
            return args
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log")
    args = parser.parse_args()
    env, lines, bad = os.environ, [], 0
    prover = rattle.Prover(env["TQ_RATTLE"], env.get("TQ_BAZEL", "bazelisk"), env.get("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), env.get("TQ_BAZEL_ROOT"))
    checker = cli.Checker(env["TQ_TLA_JAR"], prover)

    def say(ok, text):
        nonlocal bad
        bad += not ok
        lines.append(("ok   " if ok else "BAD  ") + text)
        print(lines[-1], flush=True)

    with ThreadPoolExecutor(3) as pool:
        for (what, old, new, wanted), got in zip(PAIRS, pool.map(lambda p: checker.check(Module(p[1]), Module(p[2]), "f"), PAIRS)):
            say(got["verdict"] == wanted, f"{what}: {got['verdict']}" + (f": {got['why']}" if got["why"] else "") + ("" if got["verdict"] == wanted else f" (expected {wanted})"))

        with open(os.path.join(HERE, "legacy_orders.py"), encoding="utf-8") as handle:
            text = handle.read()
        old, jobs, seen = Module(text), [], set()
        for name, node in old.functions.items():
            cleaner = rules.Cleaner(old, node, {n: v for n, v in old.constants.items() if type(v) is bool})
            cleaner.run()
            cleaner.node.body = cleaner.docstring + cleaner.body
            for changed in changes(cleaner.node):
                new = Module("\n".join(f"{k} = {v!r}" for k, v in old.constants.items()) + "\n" + ast.unparse(ast.fix_missing_locations(changed)))
                key = ast.unparse(changed)
                if key not in seen:
                    seen.add(key)
                    jobs.append((name, new))

        def judge(job):
            name, new = job
            got = checker.check(old, new, name)
            if got["verdict"] == "not covered":
                return got["verdict"], None
            free = tuple(sorted(cli.constants_read(old, name) & cli.constants_read(new, name)))
            return got["verdict"], tell_apart(old, new, name, read(old, name, free), free)
        counts = {}
        for (name, new), (verdict, args_) in zip(jobs, pool.map(judge, jobs)):
            counts[verdict, args_ is not None] = counts.get((verdict, args_ is not None), 0) + 1
            if (verdict == "proved" and args_ is not None) or (verdict == "different" and args_ is None):
                say(False, f"{name}: {verdict}, but plain Python says otherwise ({args_}):\n{new.text}")
    n = lambda v, d: counts.get((v, d), 0)   # noqa: E731
    say(not n("proved", True), f"{len(jobs)} one-step changes: plain Python tells {sum(v for (_, d), v in counts.items() if d)} apart from the old version. "
        f"Of those TLC finds {n('different', True)}, Rattle refuses {n('not proved', True)} more, and {n('proved', True)} are proved")
    say(True, f"of the rest, {n('proved', False)} are proved, {n('not proved', False)} are not, and {n('not covered', False)} are outside the subset")
    lines.append(f"{bad} not as expected")
    print(lines[-1])
    if args.log:
        with open(args.log, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
