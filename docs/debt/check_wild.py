"""Random functions that nobody would write, to find where `tq debt` reads Python wrongly.

    python docs/debt/check_wild.py [--many 220] [--seed 1]

TLC runs a model of each function, and CPython and rustc run the same inputs.  Where they differ, the model is wrong: the tool
notices and says so, but it is a bug.  Rattle isn't needed, only TQ_TLA_JAR and rustc."""
import argparse
import collections
import os
import pathlib
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from tq.debt import cli   # noqa: E402
from tq.debt.model import Module, Unsupported, read   # noqa: E402

PARAMS = {"xs": "list[int]", "ws": "list[str]", "k": "int", "w": "str", "b": "bool"}
START = ["n = 0", "i = 0", "x = 0", "ok = False", "v = ''", "out = []"]


def indented(lines):
    return ["    " + line for line in lines]


class Maker:
    def __init__(self, pick):
        self.pick, self.kind = pick, None

    def value(self, kind, depth=2):
        one, more = self.pick.choice, lambda k: self.value(k, depth - 1)
        if kind == "int":
            return one(["x", "k", "n", "i", "0", "1", "-1", "2", "len(xs)", "len(out)", "xs[i]", "xs[0]", "xs[-1]"]
                       + ([f"{more('int')} + {more('int')}", f"{more('int')} - {more('int')}"] if depth else []))
        if kind == "str":
            return one(["w", "'a'", "''", "'b c'", "v", "ws[i]", "ws[0]"])
        if kind == "list":
            return one(["[]", "xs", "out", "list(xs)", f"[y for y in xs if {self.value('bool', 1).replace('x ', 'y ')}]", "[y + 1 for y in xs]", "[k for i in range(len(xs))]"])
        number, text = lambda: self.value("int", 0), lambda: self.value("str")
        return one(["b", "ok", "True", "False", "xs", "out", "not xs", f"{text()} {one(['==', '!='])} {text()}", f"{text()} in ({text()}, 'z')",
                    f"{self.value('int', 1)} {one(['<', '<=', '==', '!=', '>', '>='])} {self.value('int', 1)}",
                    f"{number()} in ({number()}, {number()})", f"{number()} < {number()} <= {number()}"]
                   + ([f"({more('bool')} {one(['and', 'or'])} {more('bool')})", f"not {more('bool')}", f"({more('bool')}) == {one(['True', 'False'])}",
                       f"({more('bool')}) == ({more('bool')})"] if depth else []))

    def result(self):
        return self.value(self.kind) if self.kind else self.pick.choice(["None", *map(self.value, ("int", "bool", "list", "str"))])

    def block(self, depth, loop):
        return [line for _ in range(self.pick.choice([1, 1, 2, 3])) for line in self.statement(depth, loop)]

    def statement(self, depth, loop):
        one, k = self.pick.choice, self.pick.random()
        if k < .3:
            kind, name = one([("int", "n"), ("int", "n"), ("bool", "ok"), ("str", "v"), ("list", "out"), ("int", "i"), ("int", "x")])
            return [f"{name} = {self.value(kind)}"]
        if k < .4:
            return [f"{one(['n', 'i'])} {one(['+=', '-='])} {one(['1', '2', self.value('int', 0)])}"]
        if k < .5:
            return [f"out.append({one([self.value('int', 1), self.value('int', 0), self.value('str')])})"]
        if k < .72 and depth:
            other = ["else:", *indented(self.block(depth - 1, loop))] if one([True, False]) else []
            return [f"if {self.value('bool')}:", *indented(self.block(depth - 1, loop)), *other]
        if k < .88 and depth and (not loop or self.pick.random() < .3):
            if self.pick.random() < .2:
                return ["i = 0", "while i < len(xs):", *indented([*self.block(depth - 1, False), "i += 1"])]
            return [f"for {one(['x in xs', 'i in range(len(xs))', 'v in ws', 'i in range(len(ws))'])}:", *indented(self.block(depth - 1, True))]
        if k < .94:
            return [f"return {self.result()}"]
        return [one(["break", "continue"])] if loop else ["pass"]

    def function(self):
        self.kind = self.pick.choice(["int", "bool", "list", "str", None, "int", "bool", "list"])
        body = [*START, *self.block(3, False), *self.block(2, False), f"return {self.result()}"]
        used = lambda name, times=1: len(re.findall(rf"\b{name}\b", "\n".join(body))) >= times   # noqa: E731
        body = [line for line in body if line not in START or used(line.split()[0], 2)]
        hints = self.pick.random() < .6
        params = ", ".join(f"{p}: {t}" if hints else p for p, t in PARAMS.items() if used(p))
        return f"def f({params}):\n" + "\n".join(indented(body)) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--many", type=int, default=220)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    maker, taken = Maker(random.Random(args.seed)), []
    while len(taken) < args.many:
        text = maker.function()
        try:
            if len(read(Module(text), "f").params) < 4:   # more take TLC long
                taken.append(text)
        except (Unsupported, RecursionError):
            continue
    checker, count, bad = cli.Checker(os.environ["TQ_TLA_JAR"], None), collections.Counter(), 0

    def judge(text):
        try:
            got = checker.check(Module(text), Module(text), "f")
            return got["verdict"] + ": " + got["why"]
        except Exception as error:   # whatever it is, it is a bug
            return f"a mistake: {type(error).__name__} {error}"
    with ThreadPoolExecutor(4) as pool:
        for text, got in zip(taken, pool.map(judge, taken)):
            count[re.sub(r"\d+", "N", got)[:80].splitlines()[0]] += 1
            if "a mistake" in got or got.startswith("different"):   # from itself
                bad += 1
                print(f"BAD {got[:600]}\n{text}")
    for what, n in count.most_common():
        print(f"{n:,} {what}")
    print(f"{bad} not as expected")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
