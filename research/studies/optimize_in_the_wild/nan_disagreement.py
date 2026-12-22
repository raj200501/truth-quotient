"""Count small inputs on which heapq.nsmallest and sorted(...)[:k] disagree when a score can be NaN.

Enumeration: 1 to 4 posts as (score, id) tuples, every score in {NaN, 0, 1}, every order of the IDs
0..n-1, and every k with 0 <= k < n. The rank key is (-score, id), as in the tuple form that
`tq optimize` handles. Deterministic; it reads no data and needs no network. The count depends on
CPython's sort and heapq implementations, so the Python version is recorded with it.

    python research/studies/optimize_in_the_wild/nan_disagreement.py --output results/nan_disagreement.json
"""
import argparse
import heapq
import itertools
import json
import math
from pathlib import Path
import platform


def key(post):
    return (-post[0], post[1])


def count(max_n=4, scores=(math.nan, 0, 1)):
    cases = disagree = 0
    for n in range(1, max_n + 1):
        for values in itertools.product(scores, repeat=n):
            for ids in itertools.permutations(range(n)):
                posts = list(zip(values, ids))
                for k in range(n):
                    cases += 1
                    disagree += heapq.nsmallest(k, posts, key=key) != sorted(posts, key=key)[:k]
    return {"cases": cases, "disagree": disagree,
            "enumeration": "n = 1..4 (score, id) tuples, scores in {NaN, 0, 1}, every ID order, 0 <= k < n, "
                           "key (-score, id)",
            "python": platform.python_version(), "implementation": platform.python_implementation()}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--output", type=Path, help="Also write the counts to this JSON file")
    args = parser.parse_args(argv)
    result = count()
    text = json.dumps(result, indent=1) + "\n"
    if args.output:
        args.output.write_text(text)
    print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
