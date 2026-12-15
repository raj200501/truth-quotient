"""Write the reviewers' input: every refactor that parses and changes its function, as a pull request.

Each pull request carries only what a review bot sees: the description and the old and new
definitions. Nothing from Claim Check is included. Reviewer batches are formed per group of
refactor batches: the pull requests of a group are shuffled with a fixed seed and dealt into that
group's number of reviewer batches. The trial used two groups, in the order the refactors came back:
refactor batches 0, 1, 2 and 4 went to reviewers 0 and 1, and refactor batches 3 and 5 to reviewer 2.

Usage: python review_inputs.py data/tasks.json data/refactors.json data/reviews_input.json [--groups 0,1,2,4:2 3,5:1]
"""
import argparse
import json
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import validate_stdlib as vs  # noqa: E402
from run_trial import splice  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("tasks")
    parser.add_argument("refactors")
    parser.add_argument("out")
    parser.add_argument("--groups", nargs="+", default=["0,1,2,4:2", "3,5:1"])
    args = parser.parse_args()
    tasks = {t["id"]: t for t in json.load(open(args.tasks))["tasks"]}
    refactors = json.load(open(args.refactors))["refactors"]
    base = vs.DirTree(vs.STDLIB)
    prs = []
    for refactor in refactors:
        task = tasks[refactor["id"]]
        new_source, why = splice(base.read(task["path"]), task["function"], refactor["new_source"], refactor.get("imports") or [])
        if new_source is None:
            continue
        new = "".join(line.strip() + "\n" for line in refactor.get("imports") or [] if line.strip())
        new += refactor["new_source"].strip("\n") + "\n"
        prs.append({"id": refactor["id"], "batch": refactor["batch"], "description": refactor["description"],
                    "path": task["path"], "function": task["function"], "old": task["source"], "new": new})
    batches = []
    for group in args.groups:
        members, count = group.split(":")
        members = {int(b) for b in members.split(",")}
        chosen = sorted((p for p in prs if p["batch"] in members), key=lambda p: p["id"])
        if not chosen:
            continue
        random.Random(20261213).shuffle(chosen)
        for i in range(int(count)):
            batches.append(sorted(({k: v for k, v in p.items() if k != "batch"} for p in chosen[i::int(count)]),
                                  key=lambda p: p["id"]))
    with open(args.out, "w") as handle:
        json.dump({"seed": 20261213, "groups": args.groups, "batches": batches}, handle, indent=1)
    print(f"{len(prs)} pull requests; reviewer batches of {[len(b) for b in batches]}")
    return batches


if __name__ == "__main__":
    main()
