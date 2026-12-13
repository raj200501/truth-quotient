"""Pick held-out standard-library functions for the agent refactor trial and write its tasks.

The pool and its order are those of ../validate_stdlib.py: the same modules, the same filters and the
same seeded shuffle.  The validation probed the first 160 candidates; this trial probes the rest, so
none of its functions were used to measure or tune the checker.  A function is kept when the checker,
comparing it with itself, finds no difference and the original returns (rather than raises) on at
least a fifth of the generated inputs.

Each kept function gets two of the three requests, rotating, so every request type covers the same
number of functions.

Usage: python sample.py data/tasks.json [--count 60] [--workers 3]
"""
import argparse
import ast
import json
import os
import random
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import validate_stdlib as vs  # noqa: E402

REQUESTS = ("readability", "performance", "modernize")
VALIDATION_PROBED = 160          # validate_stdlib.py probes 2 x 80 functions from the front of the pool


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--count", type=int, default=60)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--seed", type=int, default=20261213)
    args = parser.parse_args()
    budget = {"max_examples": 150, "seconds": 5.0, "call_timeout": 1.0}
    rng = random.Random(args.seed)
    base = vs.DirTree(vs.STDLIB)
    pool = []
    for module in vs.MODULES:
        source = base.read(module)
        if source is not None:
            pool += vs.candidates(ast.parse(source), module)
    rng.shuffle(pool)                     # the same order as validate_stdlib.py
    held_out = pool[VALIDATION_PROBED:]
    print(f"{len(pool)} candidates; {len(held_out)} held out from the validation", flush=True)
    probes = [(path, name, "identity", "identity", base.read(path), budget, False) for path, name in held_out]
    with ProcessPoolExecutor(args.workers) as executor:
        probed = list(executor.map(vs.run_case, probes))
    kept = []
    for probe in probed:
        counts = probe.get("counts") or {}
        if probe["status"] == "no_difference" and counts.get("examples") and counts.get("old_returned", 0) >= 0.2 * counts["examples"]:
            kept.append((probe["path"], probe["function"]))
    print(f"probed {len(probed)}; identity counterexamples {sum(p['status'] == 'counterexample' for p in probed)};"
          f" kept {len(kept)}", flush=True)
    kept = kept[:args.count]
    tasks = []
    for i, (path, name) in enumerate(kept):
        source = base.read(path)
        node = vs.find(ast.parse(source), name)
        text = "".join(source.splitlines(keepends=True)[node.lineno - 1:node.end_lineno])
        for request in (REQUESTS[i % 3], REQUESTS[(i + 1) % 3]):
            tasks.append({"id": f"T{i:02d}-{request[0]}", "path": path, "function": name, "request": request,
                          "module_file": os.path.join(vs.STDLIB, path), "source": text})
    with open(args.out, "w") as handle:
        json.dump({"seed": args.seed, "held_out_from": VALIDATION_PROBED, "probes": probed, "tasks": tasks},
                  handle, indent=1, default=repr)
    print(f"{len(tasks)} tasks for {len(kept)} functions -> {args.out}")


if __name__ == "__main__":
    main()
