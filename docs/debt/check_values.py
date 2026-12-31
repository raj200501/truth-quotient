"""Random small functions of numbers, lists and texts, for the part of `tq debt` that proves what a function returns.

    python docs/debt/check_values.py [--many 20000] [--pairs 150] [--seed 1]

1. The rewrites: the tool rewrites each function, and plain Python compares both on short lists and long ones.  TLC and Rattle
   stand behind these rules, so a wrong one would be refused, but it is a bug all the same.
2. The verdicts: the real tools judge pairs of a function and a changed one, half of them made to differ on long lists alone.
   None that plain Python tells apart may be proved, and none that `tq debt` tells apart by trying it.  Needs what `tq debt` needs."""
import argparse
import ast
import collections
import copy
import os
import pathlib
import random
import re
import signal
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2]), str(pathlib.Path(__file__).resolve().parent)]
from check import changes, tell_apart   # noqa: E402
from tq.debt import cli, rattle, rules, tried   # noqa: E402
from tq.debt.model import Module, Unsupported, read   # noqa: E402

HEAD = "def f(xs: list[int], k: int, b: bool):\n"


def indented(lines):
    return ["    " + line for line in lines]


class Maker:
    """One random function: a loop in one of its spellings, with what people do around it."""

    conditional = False   # whether to say some things as `a if c else b`

    def __init__(self, pick):
        self.pick = pick

    def said(self, line):
        """`r = v` as `r = v if test else r`, and `return v` alike"""
        found = re.fullmatch(r"(\s*)(r = |return )(.+)", line)
        if not self.conditional or not found or found[3].startswith("[") or self.pick.random() < .6:
            return line
        test, other = self.pick.choice(["b", "k > 1", "not b", "k == K", "len(xs) > 1"]), self.pick.choice([found[3], found[3], "k == 1" if "True" in line or "False" in line else found[3]])
        a, b = (found[3], other) if self.pick.random() < .5 else (other, found[3])
        return f"{found[1]}{found[2]}{a} if {test} else {b}"

    def test(self, x, depth=2):
        one = self.pick.choice
        if depth and self.pick.random() < .35:
            a, b = self.test(x, depth - 1), self.test(x, depth - 1)
            return one([f"({a} and {b})", f"({a} or {b})", f"(not {a})", f"(({a}) == True)", f"(({a}) == False)", f"(({a}) != True)"])
        n = one(["k", "0", "1", "2", "-1", "K"])
        return one([f"{x} {one(['<', '<=', '>', '>=', '==', '!='])} {n}", f"{x} == {n}", f"{x} in ({n}, 1)", f"{x} not in (0, {n})", "b", f"{n} < {x} <= 2", "len(xs) > 2"])

    def around(self, lines, test):
        """`lines` if the test holds, in one of the ways to say that"""
        way = self.pick.randrange(6)
        if way == 0:
            return [f"if not {test}:", "    continue", *lines]
        if way == 1:
            return [f"if {test}:", "    pass", "else:", "    continue", *lines]
        if way == 2:
            return [f"if not {test}:", "    pass", "else:", *indented(lines)]
        if way == 3:
            return [f"if {test}:", *indented(self.around(lines, self.test("x", 0)))]
        return [f"if {test}:", *indented(lines)]

    def short(self):
        """A function of one line, with a check beside any(..) or all(..), or with next(.., default)"""
        one = self.pick.choice
        if self.pick.random() < .3:
            line = f"next(({one(['x', 'x', 'x + 1'])} for x in xs if {self.test('x')}), {one(['k', '0', '-1', 'K', 'None'])})"
        else:
            checks = [one(["b", "not b", "k > 1", "k == K", "len(xs) > 1", "(k < 0 or b)"]) for _ in range(one([1, 1, 2]))]
            word = one([" and ", " or "])
            line = word.join([*checks, f"{one(['', 'not '])}{one(['any', 'all'])}({self.test('x')} for x in xs)"])
        return f"K = 2\nFLAG = False\n\n\n{HEAD}    return {line}\n"

    def function(self):
        one = self.pick.choice
        if self.conditional and self.pick.random() < .3:
            return self.short()
        kind = one(["list", "count", "bool", "bool", "last", "first"])
        start = {"list": "[]", "count": one(["0", "1"]), "bool": one(["False", "True"]), "last": one(["k", "0"]), "first": "0"}[kind]
        does = {"list": [f"r.append({one(['x', 'x', 'x + 1', 'k'])})"], "count": [one(["r += 1", "r = r + 1", "r += 2"])],
                "bool": [f"r = {one(['True', 'False', self.test('x', 0)])}"], "last": [f"r = {one(['x', 'x + 1', 'k'])}"],
                "first": [f"return {one(['x', 'k', '1'])}"]}[kind]
        if kind == "bool" and self.pick.random() < .5:
            does = [f"return {one(['True', 'False'])}"]
        elif kind != "list" and self.pick.random() < .25:
            does.append("break")
        inner = self.around(does, self.test("x")) if self.pick.random() < .95 else does
        if self.pick.random() < .2:
            inner = [*inner, one(["seen = x", "seen = seen + 1", "r = r"])]
        loop = one(["for", "for", "range", "range", "n", "while"])
        before = [f"r = {start}", "seen = 0"]
        if loop != "for":
            if self.pick.random() < .5:
                inner = [re.sub(r"\bx\b", "xs[i]", line) if "seen" not in line else line for line in inner]
            if any(re.search(r"\bx\b", line) for line in inner) or self.pick.random() < .3:
                inner = ["x = xs[i]", *inner]
        if loop == "while":
            step, at = one(["i += 1", "i = i + 1"]), one([0, 1, 1, 1])
            if at:
                inner = [line if line.strip() != "continue" else line.replace("continue", "i += 1; continue") for line in inner]
            before += ["i = 0"]
            text = [f"while {one(['i < len(xs)', 'len(xs) > i', 'i != len(xs)'])}:", *indented([*inner, step] if at else [line for line in ("x = xs[i]", "i += 1", *inner[inner[0] == "x = xs[i]":])])]
        else:
            over = {"for": "x in xs", "range": f"i in range({one(['', '0, '])}len(xs))", "n": "i in range(n)"}[loop]
            before += ["n = len(xs)"] * (loop == "n")
            text = [f"for {over}:", *indented(inner)]
        self.pick.shuffle(before)
        ends = {"bool": ["return r", "return not r", "return r == True"], "list": ["return r", "return r", "return len(r)"]}.get(kind, ["return r"])
        after = [one(ends)]
        if kind == "bool" and self.pick.random() < .3:
            after = one([["if r:", "    return True", "else:", "    return False"], ["if r == False:", "    return False", "return True"]])
        guard = one([[]] * 5 + [["if FLAG:", "    k = k"], ["if len(xs) == 0:", "    " + {"list": "return []"}.get(kind, "return r").replace("return r", {"bool": "return False"}.get(kind, "return 0"))]])
        guard = [] if "k = k" in "".join(guard) else guard
        if self.pick.random() < .15:
            guard = [*guard, f"if FLAG {one(['', '== True'])}:".replace(" :", ":"), "    " + {"list": "r = []", "bool": "r = False"}.get(kind, "r = 0")]
        return "K = 2\nFLAG = False\n\n\n" + HEAD + "\n".join(map(self.said, indented([*guard, *before, *text, *after]))) + "\n"


def outcome(text, args):
    space = {}
    exec(text, space)
    signal.setitimer(signal.ITIMER_REAL, 1)
    try:
        return space["f"](*args)
    except (IndexError, TimeoutError) as error:
        return type(error)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def late(*_):
    raise TimeoutError


def named(why, old, new):
    """Whether the input that the tool names tells the two apart in plain Python too: ours may not have tried it."""
    call = why.split(": before ")[0]
    if not call.startswith("f(") or ", with K = " in why:
        return False
    signal.signal(signal.SIGALRM, late)
    args = ast.literal_eval(f"({call[2:-1]},)")
    a, b = (outcome(m.text, copy.deepcopy(args)) for m in (old, new))
    return a != b or type(a) is not type(b)


def judge(old, new):
    """An input that tells them apart in plain Python, or None.  Only for the main thread, which gets the signal."""
    signal.signal(signal.SIGALRM, late)
    free = tuple(sorted(cli.constants_read(old, "f") & cli.constants_read(new, "f")))
    signal.setitimer(signal.ITIMER_REAL, 30)
    try:
        return tell_apart(old, new, "f", read(old, "f", free), free)
    except TimeoutError:
        return "one that takes forever"
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def rewrite(module):
    cleaner = rules.Cleaner(module, module.functions["f"], {"FLAG": False})
    did = cleaner.run()
    return did, rules.rewritten(module.text, module.functions["f"], cleaner.body) if did else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--many", type=int, default=20000)
    parser.add_argument("--pairs", type=int, default=150)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--conditional", action="store_true", help="say some things as `a if c else b`, or in one line with any, all or next")
    args = parser.parse_args()
    Maker.conditional = args.conditional
    signal.signal(signal.SIGALRM, late)
    pick, count, bad, taken, seen = random.Random(args.seed), collections.Counter(), [], [], set()
    for _ in range(args.many):
        text = Maker(pick).function()
        if text in seen:
            continue
        seen.add(text)
        module = Module(text)
        try:
            read(module, "f")
        except Unsupported as error:
            count["functions that the reader does not take"] += 1
            count["  " + str(error).split(": ", 1)[-1][:60]] += 1
            continue
        count["functions"] += 1
        taken.append(text)
        did, new = rewrite(module)
        if not did:
            continue
        count["functions rewritten"] += 1
        if new is None:
            count["functions whose layout is not taken"] += 1
            continue
        for _ in range(60):
            xs = [pick.choice([-1, 0, 1, 2, 3]) for _ in range(pick.choice([0, 1, 1, 2, 3, 5, 9]))]
            given = (xs, pick.choice([-1, 0, 1, 2, 3]), pick.random() < .5)
            a, b = (outcome(t, (list(xs), *given[1:])) for t in (text, new))
            if a != b or type(a) is not type(b):
                bad.append(f"rewritten wrongly, {given}: {a} and {b}\n{text}\n{new}")
                break
    for what, n in sorted(count.items(), key=lambda x: (x[0][0] == " ", -x[1])):
        print(f"{n:,} {what}", flush=True)
    if args.pairs:
        env, verdicts, tries = os.environ, collections.Counter(), collections.Counter()
        prover = rattle.Prover(env["TQ_RATTLE"], env.get("TQ_BAZEL", "bazelisk"), env.get("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), env.get("TQ_BAZEL_ROOT"))
        checker, jobs = cli.Checker(env["TQ_TLA_JAR"], prover), []
        while len(jobs) < args.pairs:
            old = Module(pick.choice(taken))
            base = Module(rewrite(old)[1] or old.text) if pick.random() < .6 else old
            ways = list(changes(base.functions["f"]))
            node = pick.choice(ways[-5:] if pick.random() < .5 else ways) if pick.random() < .85 else base.functions["f"]
            new = Module("K = 2\nFLAG = False\n\n\n" + ast.unparse(ast.fix_missing_locations(node)) + "\n")
            try:
                read(new, "f")
            except (Unsupported, RecursionError):
                continue
            jobs.append((old, new))

        judged = [judge(*job) for job in jobs]
        with ThreadPoolExecutor(3) as pool:
            for (old, new), got, given in zip(jobs, pool.map(lambda job: checker.check(*job, "f"), jobs), judged):
                if got["verdict"] == "different" and given is None and named(got["why"], old, new):
                    given = got["why"]
                found = tried.tried(old, new, "f")
                if found and "input" in found and got["verdict"] == "proved":
                    bad.append(f"proved, but {found['why']}\n{old.text}\n{new.text}")
                if got["verdict"] in ("not proved", "not covered"):
                    tries["of the pairs without a verdict, " + ("could not be tried" if not found else "tried, and a difference found" if "input" in found else "tried, and none found")
                          + (", told apart by Python" if given is not None else "")] += 1
                verdicts[got["verdict"], "told apart by Python" if given is not None else "the same to Python"] += 1
                if (got["verdict"] == "proved" and given is not None) or (got["verdict"] == "different" and given is None and "still running" not in got["why"]
                        and ", with K = " not in got["why"]):   # it says so: only once somebody changes the constant
                    bad.append(f"{got['verdict']}, {got['why']}, but Python: {given}\n{old.text}\n{new.text}")
        for (verdict, judged), n in sorted(verdicts.items()):
            print(f"{n:,} pairs {verdict}, {judged}")
        for what, n in sorted(tries.items()):
            print(f"{n:,} {what}")
    for text in bad[:20]:
        print("BAD", text)
    print(f"{len(bad)} not as expected")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
