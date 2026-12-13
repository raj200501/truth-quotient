"""Compact verdict files for repeat runs, and a comparison of two runs.

The published validation files (results/stdlib_validation.json, hunt/results.json) hold every detail of
one run.  A second run at the same commit, or a hunt run with installed packages instead of stand-ins,
is kept as a compact file: one row per case with its verdict, tier, class, the call that differed and
how many inputs ran.  This script writes those files and compares any two runs, full or compact.

  python compare_runs.py compact stdlib RUN.json OUT.json
  python compare_runs.py compact hunt OUT.json RUN_values.json RUN_collections.json RUN_objects_environment.json
  python compare_runs.py compare stdlib A.json B.json
  python compare_runs.py compare hunt A.json B.json
"""
import json
import re
import sys

STDLIB_KEYS = ("path", "function", "kind", "label", "ablate", "status", "tier", "class", "call", "caveats")
HUNT_FILES = ("values", "collections", "objects_environment")


def compact_stdlib(run):
    rows = [dict({k: r.get(k) for k in STDLIB_KEYS}, examples=(r.get("counts") or {}).get("examples"))
            for r in run["results"]]
    return {k: run.get(k) for k in ("date", "engine_commit", "engine_dirty", "python", "budget", "seed", "sample")} | \
        {"compact": True, "results": rows}


def compact_verdict(v):
    return {"qualname": v.get("qualname"), "status": v.get("status"), "tier": v.get("tier"), "class": v.get("class"),
            "call": v.get("call"), "caveats": v.get("caveats"), "examples": (v.get("counts") or {}).get("examples")}


def compact_hunt(paths):
    rows = []
    for path in paths:
        name = re.search("|".join(HUNT_FILES), path).group(0)
        for r in json.load(open(path)):
            rows.append({"file": f"pairs/{name}.json", "pair": r["pair"], "expect": r["expect"],
                         "verdicts": [compact_verdict(v) for v in r["verdicts"]]})
    return {"compact": True, "pairs": rows}


def stdlib_rows(data):
    return data["results"]


def hunt_rows(data):
    return data["pairs"] if isinstance(data, dict) else data


def compare_stdlib(a, b):
    ra, rb = stdlib_rows(a), stdlib_rows(b)
    assert [(r["path"], r["function"], r["kind"], r["label"], r["ablate"]) for r in ra] == \
           [(r["path"], r["function"], r["kind"], r["label"], r["ablate"]) for r in rb], "the two runs hold different cases"
    verdicts = inputs = 0
    for i, (x, y) in enumerate(zip(ra, rb)):
        if (x["status"], x.get("tier")) != (y["status"], y.get("tier")):
            verdicts += 1
            print(f"verdict  {i:4} {x['path']}::{x['function']} {x['kind']}/{x['label']}"
                  f"{' (ablation)' if x['ablate'] else ''}: {x['status']} {x.get('tier')} -> {y['status']} {y.get('tier')}")
        else:
            ex = x.get("examples", (x.get("counts") or {}).get("examples"))
            ey = y.get("examples", (y.get("counts") or {}).get("examples"))
            if ex != ey or x.get("call") != y.get("call"):
                inputs += 1
                print(f"inputs   {i:4} {x['path']}::{x['function']} {x['kind']}/{x['label']}: same verdict, "
                      f"{ex} -> {ey} inputs" + (", another call" if x.get("call") != y.get("call") else ""))
    print(f"{len(ra)} cases: {verdicts} verdicts differ; {inputs} more differ only in the inputs run or the call shown")


def outcome(verdicts):
    if any(v["status"] == "counterexample" and v.get("tier") == "A" for v in verdicts):
        return "A"
    if any(v["status"] == "counterexample" for v in verdicts):
        return "B"
    if any(v["status"] == "no_difference" for v in verdicts):
        return "none"
    return "unknown"


def compare_hunt(a, b):
    ra = {(r["pair"], r["file"]): r for r in hunt_rows(a)}
    rb = {(r["pair"], r["file"]): r for r in hunt_rows(b)}
    assert set(ra) == set(rb), "the two runs hold different pairs"
    changed = 0
    for key, x in ra.items():
        y = rb[key]
        vx = sorted((v.get("qualname") or "", v["status"], v.get("tier") or "") for v in x["verdicts"])
        vy = sorted((v.get("qualname") or "", v["status"], v.get("tier") or "") for v in y["verdicts"])
        if vx != vy:
            changed += 1
            print(f"changed  {key[0]} ({key[1]}): {outcome(x['verdicts'])} -> {outcome(y['verdicts'])}")
    print(f"{len(ra)} pairs: {changed} with a different verdict")


def main(argv):
    mode, kind, *paths = argv
    if mode == "compact" and kind == "stdlib":
        run, out = paths
        data = compact_stdlib(json.load(open(run)))
    elif mode == "compact" and kind == "hunt":
        out, *runs = paths
        data = compact_hunt(runs)
    elif mode == "compare":
        a, b = (json.load(open(p)) for p in paths)
        (compare_stdlib if kind == "stdlib" else compare_hunt)(a, b)
        return 0
    else:
        print(__doc__)
        return 2
    with open(out, "w") as handle:
        json.dump(data, handle, indent=0)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
