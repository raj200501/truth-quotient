"""Try to get a wrong change of control flow past `tq debt`, on real code: the standard library.

  python docs/debt/check_flow.py [--log docs/debt/check_flow.log] [--share 6] [--steps 1] [--without-provers]

For functions that `tq debt` tidies, and for others, it makes one-step changes: and/or swapped, a `not` more or less, branches
swapped, a statement dropped, doubled, moved in or out of an if, `break` for `continue`.  The judge is an interpreter of its own,
which runs whole functions, loops and exceptions included, where every unknown thing does something at random that depends on all
that happened before.  No change that the judge can tell apart may be proved.  The provers get each form of change that is left."""
import argparse
import ast
import copy
import functools
import glob
import multiprocessing
import os
import random
import sys
import warnings
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", ".."))
from tq.debt import cli, flow, rattle, tidy   # noqa: E402
from tq.debt.model import Module, Unsupported   # noqa: E402


class Stop(Exception):
    pass


class World:
    """One run of a function.  What happens next is a function of the seed and of everything that happened so far."""

    def __init__(self, seed):
        self.so_far, self.trace = zlib.crc32(str(seed).encode()), []

    def draw(self, text):
        self.trace.append(text)
        if len(self.trace) > 150:
            raise Stop
        self.so_far = zlib.crc32(text.encode(), self.so_far)
        return random.Random(self.so_far).random()

    def does(self, text):
        return "raise" if self.draw(text) < 0.12 else None

    def true(self, e):
        """The truth of an expression, or "raise"."""
        if isinstance(e, ast.Constant):
            return bool(e.value)
        if isinstance(e, ast.UnaryOp) and isinstance(e.op, ast.Not):
            inner = self.true(e.operand)
            return inner if inner == "raise" else not inner
        if isinstance(e, ast.BoolOp):
            for v in e.values:
                got = self.true(v)
                if got == "raise" or got == isinstance(e.op, ast.Or):
                    return got
            return got
        opposite = isinstance(e, ast.Compare) and len(e.ops) == 1 and isinstance(e.ops[0], (ast.IsNot, ast.NotIn))
        if opposite:
            e = ast.Compare(e.left, [ast.Is() if isinstance(e.ops[0], ast.IsNot) else ast.In()], e.comparators)
        got = self.draw(ast.dump(e))
        return "raise" if got < 0.08 else (got < 0.54) != opposite

    def block(self, body):
        for s in body:
            way = self.statement(s)
            if way:
                return way
        return None

    def statement(self, s):
        if isinstance(s, ast.Pass) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant)):
            return None
        if isinstance(s, (ast.Break, ast.Continue)):
            return type(s).__name__
        if isinstance(s, ast.Return):
            if s.value is None or isinstance(s.value, ast.Constant):
                return f"return {s.value.value if s.value else None!r}"
            if flow.gives_bool(s.value, frozenset()):
                got = self.true(s.value)
                return got if got == "raise" else f"return {got}"
            return self.does(ast.dump(s)) or "return a value"
        if isinstance(s, ast.If):
            got = self.true(s.test)
            return got if got == "raise" else self.block(s.body if got else s.orelse)
        if isinstance(s, (ast.For, ast.AsyncFor, ast.While)):
            if not isinstance(s, ast.While) and self.does("iter " + ast.dump(s.iter)):
                return "raise"
            while True:
                got = self.true(s.test) if isinstance(s, ast.While) else self.draw("next " + ast.dump(s.target)) > 0.4
                if got == "raise":
                    return got
                if not got:
                    return self.block(s.orelse)
                way = self.block(s.body)
                if way == "Break":
                    return None
                if way not in (None, "Continue"):
                    return way
        if isinstance(s, (ast.With, ast.AsyncWith)):
            if self.does("enter " + " ".join(ast.dump(i) for i in s.items)):
                return "raise"
            way = self.block(s.body)
            return None if self.draw(f"leave {way == 'raise'}") < 0.3 and way == "raise" else way
        if isinstance(s, (ast.Try, ast.TryStar)):
            way = self.block(s.body)
            if way == "raise":
                for h in s.handlers:
                    if h.type is None or self.draw("fits " + ast.dump(h.type)) < 0.6:
                        way = self.block(h.body)
                        break
            elif way is None:
                way = self.block(s.orelse)
            return self.block(s.finalbody) or way
        return self.does(ast.dump(s)) or ("raise" if isinstance(s, ast.Raise) else None)

    def run(self, function):
        try:
            way = self.block(function.body)
        except Stop:
            way = "still running"
        return self.trace, way or "return None"


class NotIn(ast.NodeTransformer):
    """`not x in y` as `x not in y`, and `not x is y` as `x is not y`, which Python defines to be the same."""

    def visit_UnaryOp(self, e):
        self.generic_visit(e)
        t = e.operand
        if isinstance(e.op, ast.Not) and isinstance(t, ast.Compare) and len(t.ops) == 1 and isinstance(t.ops[0], (ast.In, ast.Is)):
            return ast.Compare(t.left, [ast.NotIn() if isinstance(t.ops[0], ast.In) else ast.IsNot()], t.comparators)
        return e


def runs(function, n=400):
    function = NotIn().visit(copy.deepcopy(flow.own(function)))
    return [World(seed).run(function) for seed in range(n)]


def apart(old, new):
    """The first seed that tells a function apart from another, whose runs() are given."""
    new = NotIn().visit(copy.deepcopy(flow.own(new)))
    return next((seed for seed, run in enumerate(old) if run != World(seed).run(new)), None)


def changes(function, pick):
    """One-step changes to a function, a few of each kind."""
    blocks = [(n, part, i) for n in ast.walk(function) for part in ("body", "orelse", "finalbody")
              if isinstance(getattr(n, part, None), list) for i in range(len(getattr(n, part)))]
    tests = [i for i, n in enumerate(ast.walk(function)) if isinstance(n, (ast.If, ast.While, ast.BoolOp))]
    for at in pick.sample(tests, min(4, len(tests))):
        for how in range(3):
            new = copy.deepcopy(function)
            n = list(ast.walk(new))[at]
            if isinstance(n, ast.BoolOp):
                if how == 0:
                    n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
                elif how == 1:
                    n.values.reverse()
                else:
                    n.values[0] = ast.UnaryOp(ast.Not(), n.values[0])
            elif how == 0:
                n.test = ast.UnaryOp(ast.Not(), n.test)
            elif isinstance(n, ast.If) and how == 1:
                n.body, n.orelse = n.orelse or [ast.Pass()], n.body
            elif isinstance(n, ast.If) and how == 2:   # right: the opposite test and the other branch
                n.test, n.body, n.orelse = ast.UnaryOp(ast.Not(), n.test), n.orelse or [ast.Pass()], n.body
            else:
                continue
            yield new
    order = {id(n): i for i, n in enumerate(ast.walk(function))}
    for n, part, i in pick.sample(blocks, min(5, len(blocks))):
        for how in range(4):
            new = copy.deepcopy(function)
            block = getattr(list(ast.walk(new))[order[id(n)]], part)
            s = block[i]
            if how == 0 and (len(block) > 1 or part != "body"):
                del block[i]
            elif how == 1:
                block.insert(i, copy.deepcopy(s))
            elif how == 2 and isinstance(s, ast.If):
                block.insert(i + 1, s.body.pop())
                s.body = s.body or [ast.Pass()]
            elif how == 3 and isinstance(s, (ast.Break, ast.Continue)):
                block[i] = ast.Continue() if isinstance(s, ast.Break) else ast.Break()
            else:
                continue
            yield new


def several(function, pick, steps, times=12):
    """Changes of so many steps, one on top of the other: together they could hide what each alone would show."""
    for _ in range(times):
        new = function
        for _ in range(steps):
            ways = list(changes(new, pick))
            if not ways:
                return
            new = pick.choice(ways)
        yield new


COUNTS = ("files", "tidied", "tidied, judged the same", "tidied, but refused", "outside", "changes", "changes told apart", "passed", "told apart yet passed")


def attack(path, root, share, steps=1):
    """(the counts, the pieces that pass, what is wrong) for one file.  Its random numbers are its own, whatever the order."""
    warnings.simplefilter("ignore")
    n, left, bad = dict.fromkeys(COUNTS, 0), [], []
    pick = random.Random(zlib.crc32(os.path.relpath(path, root).encode()) + 11)
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
        module = Module(text)
    except (SyntaxError, UnicodeDecodeError):
        return n, left, bad
    n["files"] += 1
    rebound = set(module.bound)
    for name, node in tidy.functions(module.tree).items():
        new_text, did = tidy.tidy(text, name, rebound, 100)
        if did:
            n["tidied"] += 1
            new = tidy.functions(ast.parse(new_text))[name]
            before = runs(node)
            seed = apart(before, new)
            n["tidied, judged the same"] += seed is None
            try:
                pieces = flow.pieces(flow.own(node), flow.own(new), rebound)
            except Unsupported:
                n["outside"] += 1
                continue
            if not all(p.traces(0) == p.traces(1) for p in pieces):
                n["tidied, but refused"] += 1
            else:
                if seed is not None:
                    bad.append((path, name, "tidied"))
                left += [(p, name) for p in pieces]
        elif pick.randrange(share):
            continue
        else:
            before = runs(node)
        for new in changes(flow.own(node), pick) if steps == 1 else several(flow.own(node), pick, steps):
            ast.fix_missing_locations(new)
            try:
                pieces = flow.pieces(flow.own(node), new, rebound)
            except Unsupported:
                continue
            n["changes"] += 1
            passed = all(p.traces(0) == p.traces(1) for p in pieces)
            seed = apart(before, new)
            n["changes told apart"] += seed is not None
            n["passed"] += passed
            if passed and seed is not None:
                n["told apart yet passed"] += 1
                bad.append((path, name, ast.unparse(new)))
            elif passed:
                left += [(p, name) for p in pieces]
    return n, left, bad


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log")
    parser.add_argument("--share", type=int, default=6, help="one of so many of the functions that nothing tidies")
    parser.add_argument("--steps", type=int, default=1, help="so many changes to a function at a time")
    parser.add_argument("--without-provers", action="store_true")
    args = parser.parse_args()
    env, root = os.environ, os.path.dirname(os.__file__)
    paths = [p for p in sorted(glob.glob(os.path.join(root, "**", "*.py"), recursive=True))
             if not any(part in p for part in (os.sep + "test", "site-packages", "dist-packages"))]
    n, left, bad = dict.fromkeys(COUNTS, 0), [], []
    with multiprocessing.Pool() as pool:
        for counts, pieces, wrong in pool.imap(functools.partial(attack, root=root, share=args.share, steps=args.steps), paths, chunksize=4):
            n = {k: v + counts[k] for k, v in n.items()}
            left += pieces
            bad += wrong
    lines = [f"{v:,} {k}" for k, v in n.items()]
    print("\n".join(lines), flush=True)
    for b in bad:
        print("BAD", *b)
    if not args.without_provers:
        prover = rattle.Prover(env["TQ_RATTLE"], env.get("TQ_BAZEL", "bazelisk"), env.get("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), env.get("TQ_BAZEL_ROOT"))
        checker, refused = cli.Checker(env["TQ_TLA_JAR"], prover), 0
        checker.prepare(left)
        for piece, name in left:
            proved, why = checker.piece(piece, name)
            refused += not proved
            if not proved:
                print("not proved", name, why[:200], flush=True)
        lines.append(f"{len(left):,} pieces that pass, of {len(checker.known)} forms: Rattle proves {len(left) - refused:,}, and not {refused}")
        print(lines[-1])
    lines.append(f"{len(bad)} not as expected")
    print(lines[-1])
    if args.log:
        with open(args.log, "w", encoding="utf-8") as handle:
            handle.write(f"Python {sys.version.split()[0]}'s standard library\n" + "\n".join(lines) + "\n")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
