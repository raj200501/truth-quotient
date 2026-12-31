"""Attack all of `tq debt` at once on small functions: the rewrite, the tidying after it and the layout.

It makes functions as check_layout.py does and cleans each as the tool would, but with every rewrite by values taken as right, so that
a wrong one shows here and isn't stopped by a proof.  Then Python runs the function before and after on random inputs.  Each comment has
to be there once and in the same order, and one for a tool, such as # noqa, at a line with the same names and numbers.

    python docs/debt/check_whole.py [--many 8000] [--seed 1]
    python docs/debt/check_whole.py --self-test      # with mistakes put into the results: each kind has to be noticed
"""
import argparse
import collections
import os
import pathlib
import random
import re
import signal
import sys
import tempfile

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[2])]
from check_layout import TOOL, messy   # noqa: E402
from check_values import Maker, late, outcome   # noqa: E402
from tq.debt import cli, flow   # noqa: E402
from tq.debt.model import Unsupported   # noqa: E402

COMMENT = re.compile(r"# .*?(c\d+)$", re.M)
MISTAKES = {"a comparison": (r" == ", " != "), "a number": (r"\b1\b", "2"), "an answer": (r"return (?!not)(.+)", r"return not (\1)"),
            "a lost comment": (r"# c\d+", ""), "a lost comment for a tool": (r"  # noqa: c\d+", ""),
            "a comment for a tool at another line": (r"(.*)(  # noqa: c\d+)\n(.*\w.*)(?=\n)", r"\1\n\3\2")}


class Trusting:
    prover = evidence = None

    def prepare(self, *_):
        pass

    def check(self, old, new, name):
        return {"function": name, "verdict": "proved", "why": "", "bounded": "values"}

    def check_flow(self, old, new, name, rebound):
        try:
            same = all(p.traces(0) == p.traces(1) for p in flow.pieces(flow.own(old), flow.own(new), rebound))
        except Unsupported:
            return {"function": name, "verdict": "not covered", "why": ""}
        return {"function": name, "verdict": "proved" if same else "not proved", "why": "", "bounded": "flow"}


def words(line):
    return sorted(set(re.findall(r"\w+", line.split("#")[0])) - {"if", "elif"})


def wrong(text, now, pick):
    """What is wrong with the new version, or None."""
    if COMMENT.findall(now) != COMMENT.findall(text):
        return "other comments"
    for line in text.splitlines():
        if TOOL.search(line):
            there = [x for x in now.splitlines() if x.endswith(TOOL.search(line)[0])]
            if len(there) != 1 or words(there[0]) != words(line):
                return f"a comment for a tool at another line: {line.strip()}"
    for _ in range(40):
        xs = [pick.choice([-3, -2, -1, 0, 1, 2, 3]) for _ in range(pick.choice([0, 1, 1, 2, 3, 5, 9]))]
        k, b = pick.choice([-2, -1, 0, 1, 2, 3]), pick.random() < .5
        before, after = (outcome(t, (list(xs), k, b)) for t in (text, now))
        if before != after or type(before) is not type(after):
            return f"f({xs}, {k}, {b}): {before} and {after}"
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--many", type=int, default=8000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--self-test", action="store_true")
    parser.add_argument("--conditional", action="store_true", help="say some things as `a if c else b`, or in one line with any, all or next")
    args = parser.parse_args()
    Maker.conditional = args.conditional
    signal.signal(signal.SIGALRM, late)
    pick, count, bad = random.Random(args.seed), collections.Counter(), []
    put, noticed = collections.Counter(), collections.Counter()
    with tempfile.TemporaryDirectory() as folder:
        os.mkdir(os.path.join(folder, ".git"))   # so that the search for other users of a name ends here
        path = os.path.join(folder, "m.py")
        for _ in range(args.many):
            text = messy(Maker(pick).function(), pick)
            pathlib.Path(path).write_text(text)
            now, records = cli.clean(path, text, None, Trusting(), lambda _: None, 100, ())
            if now == text:
                count["left as they are"] += 1
                continue
            how = next((r["bounded"] for r in records if r["function"] == "f" and r["verdict"] == "proved"), None)
            count[f"changed by {how}"] += 1
            problem = wrong(text, now, pick) if how else "changed without a proof"
            if problem:
                bad.append(f"{problem}\n{text}=>\n{now}")
            if args.self_test:
                head, body = now.split("def f(", 1)
                for what, (old, new) in MISTAKES.items():
                    broken = re.sub(old, new, body, count=1)
                    if broken != body:
                        put[what] += 1
                        noticed[what] += wrong(text, f"{head}def f({broken}", pick) is not None
            elif cli.clean(path, now, None, Trusting(), lambda _: None, 100, ())[0] != now:
                count["with more to do in a second run"] += 1
    for what, n in sorted(count.items()):
        print(f"{n:,} {what}")
    for what in put:
        print(f"{noticed[what]:,} of {put[what]:,} noticed: {what}")
    for text in bad[:3]:
        print("BAD", text)
    print(f"{len(bad)} not as expected")
    sys.exit(bool(bad) or any(not noticed[what] for what in put))


if __name__ == "__main__":
    main()
