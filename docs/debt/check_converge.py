"""Is TLC's answer in `tq converge` right?  Random rules, right and wrong, are also judged by a search in Python that shares no code with it.

  python docs/debt/check_converge.py [--rules N] [--seed N]      needs $TQ_TLA_JAR; no Rattle"""
import argparse
import collections
import itertools
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from tq.debt import converge   # noqa: E402
from tq.debt.model import Module, Unsupported   # noqa: E402


def rule(rng):
    """(text, whether it decides by a bool)"""
    if rng.random() < .3:
        e = rng.choice(["max(a, b)", "min(a, b)", "a", "b", "a + b", "a - b", "max(a, b) + 1", "max(a, 1)", "a if a > b else b", "a if a >= 1 else b", "a if b < 1 else b"])
        return f"def rule(a: int, b: int) -> int:\n    return {e}\n", False

    def test(depth):
        if depth and rng.random() < .55:
            return f"({test(depth - 1)} {rng.choice(['and', 'or'])} {test(depth - 1)})"
        x, y = rng.choice([("t", "u"), ("n", "m"), ("u", "t"), ("t", "1"), ("t", "u + 1")])
        return f"{x} {rng.choice(['>', '>=', '==', '<', '!='])} {y}"
    shapes = ["    return (t, n) > (u, m)\n", "    return (n, t) < (m, u)\n", "    if t != u:\n        return t > u\n    return n > m\n"]
    body = rng.choice(shapes) if rng.random() < .4 else f"    if {test(1)}:\n        return {test(1)}\n    return {test(1)}\n"
    return f"def rule(t: int, n: int, u: int, m: int) -> bool:\n{body}", True


def differ(function, wins, ints):
    """Whether two replicas can differ after the same updates: all states they can get to, for every three updates."""
    for updates in itertools.product(itertools.product(ints, repeat=2 if wins else 1), repeat=3):
        def keep(mine, other):
            if mine is None:
                return other
            return (other if function(*other, *mine) else mine) if wins else (function(*mine, *other),)
        start = (None, frozenset())
        seen, todo = {(start, start)}, collections.deque([(start, start)])
        while todo:
            both = todo.popleft()
            if both[0][1] == both[1][1] and both[0][0] != both[1][0]:
                return True
            if any(abs(v) > 12 for s, _ in both if s for v in s):
                continue   # such a merge grows forever
            for r in (0, 1):
                arrivals = [(u, {i}) for i, u in enumerate(updates)] + ([both[1 - r]] if both[1 - r][0] is not None else [])
                for value, ids in arrivals:
                    new = list(both)
                    new[r] = (keep(both[r][0], value), both[r][1] | ids)
                    if tuple(new) not in seen:
                        seen.add(tuple(new))
                        todo.append(tuple(new))
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--rules", type=int, default=100)
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()
    rng, texts = random.Random(args.seed), {}
    while len(texts) < args.rules:
        text, wins = rule(rng)
        texts[text] = wins

    def judge(item):
        text, wins = item
        try:
            r = converge.Rule(Module(text), "rule")
        except Unsupported:
            return text, None, None
        converge.agrees(r)
        found = converge.explore(os.environ["TQ_TLA_JAR"], r)
        if found["steps"] and not converge.replay(r, found["updates"], found["steps"])[1]:
            return text, "the steps don't lead to a difference in Python", None
        space = {}
        exec(text, space)
        return text, bool(found["steps"]), differ(space["rule"], wins, found["ints"])
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(judge, texts.items()))
    bad = [r for r in results if r[1] != r[2]]
    for text, tlc, python in bad:
        print(f"{text}TLC: {tlc}, Python: {python}\n")
    print(f"{len(results)} rules: {sum(r[2] is None for r in results)} not covered, {sum(r[2] is True for r in results)} can differ, {sum(r[2] is False for r in results)} can't; TLC and Python disagree on {len(bad)}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
