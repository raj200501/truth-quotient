"""Attack the guesses of `tq debt`: small functions without annotations, called with other things than the types that it guesses.

It makes functions as check_values.py does, takes their annotations away, and cleans each as the tool would, but with the check of the
guesses alone and without the proofs.  Then Python calls the function before and after with None, NaN, texts, objects, tuples, sets and
so on.  Where the old one gave an answer, the new one has to give the same.  A dict in place of a list is counted apart: a loop over it
gives its keys, and the report says so in `assumes`.

    python docs/debt/check_types.py [--many 4000] [--seed 1]
"""
import argparse
import collections
import os
import pathlib
import random
import signal
import sys
import tempfile

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent), str(pathlib.Path(__file__).resolve().parents[2])]
import check_whole   # noqa: E402
from check_values import Maker, late, outcome   # noqa: E402
from tq.debt import cli, rules   # noqa: E402
from tq.debt.model import read   # noqa: E402

ANNOTATED, PLAIN = "(xs: list[int], k: int, b: bool)", "(xs, k, b)"
NAN, THING = float("nan"), object()
LISTS = {"a tuple": (1, 2), "a dict": {0: 5, 1: 0}, "a set": {1, 2}, "a text": "ab", "floats": [1.5, NAN], "a mixed list": [None, 1, "a", THING],
         "a list of lists": [[1], []], "None": None, "an empty tuple": (), "a list of bools": [True, False]}
VALUES = {"None": None, "NaN": NAN, "a float": 1.5, "a text": "a", "an empty text": "", "an object": THING, "a list": [1], "an empty list": [], "a set": {1}, "0": 0, "2": 2}


class Guarded(check_whole.Trusting):
    def check(self, old, new, name):
        guessed = [c.split()[0] for m in (old, new) for c in read(m, name).assumed if c.endswith(" is a bool (it has no annotation)")]
        leans = rules.rests_on_a_guess(old.functions[name], new.functions[name], guessed, (old, new))
        return {**super().check(old, new, name), "verdict": "not covered" if leans else "proved"}


def answer(text, args):
    try:
        found = outcome(text, args)
    except Exception as error:   # whatever the function does with such a value
        return None, type(error).__name__
    return type(found), repr(found)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--many", type=int, default=4000)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    signal.signal(signal.SIGALRM, late)
    pick, count, shown, bad = random.Random(args.seed), collections.Counter(), {}, 0
    with tempfile.TemporaryDirectory() as folder:
        os.mkdir(os.path.join(folder, ".git"))   # so that the search for other users of a name ends here
        path = pathlib.Path(folder, "m.py")
        for _ in range(args.many):
            text = Maker(pick).function()
            assert ANNOTATED in text
            text = text.replace(ANNOTATED, PLAIN)
            path.write_text(text)
            now, _ = cli.clean(str(path), text, None, Guarded(), lambda _: None, 100, ())
            if now == text:
                continue
            count["functions changed"] += 1
            for at, others in enumerate((LISTS, VALUES, VALUES)):
                for what, value in others.items():
                    given = [[1, 0, 2], 1, True]
                    given[at] = value
                    before = answer(text, given)
                    if before[0] in (None, type):   # it raises, or never ends
                        continue
                    count["calls compared"] += 1
                    after = answer(now, given)
                    if before != after:
                        count[f"other answers for {what} as {('xs', 'k', 'b')[at]}"] += 1
                        if what != "a dict":
                            bad += 1
                            shown.setdefault((at, what), f"{text}=>\n{now}{what}: {before[1]} and {after[1]}")
    for what, n in count.most_common():
        print(f"{n:,} {what}")
    for text in list(shown.values())[:3]:
        print("BAD", text)
    print(f"{bad} not as expected")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
