"""The funnel and the pilot's reach rule (PLAN.md, KC1) from run_aidev.py's records.

The output holds counts only: no code, names of functions or inputs from the projects, so it can be committed;
the records and repro scripts cannot (they embed the projects' code).

KC1 as computed here (PLAN.md, revision 21):
- the denominator is every drawn pull request, those that could not be fetched included;
- a pull request reaches a verdict when at least one of its functions does;
- a function reaches one with a counterexample of either tier, or with "no difference" on at least 200 compared
  inputs (set-aside ones do not count) that ran at least 60% of the changed lines of each version that has any.
"Sensitivity" recounts under other readings, so a result near the line shows as one.

Usage: python summarize.py IDS.txt RECORDS.jsonl [--frame FRAME.jsonl] [--out SUMMARY.json]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
from tq.claimcheck.cli import compared   # noqa: E402

INPUTS, LINES, REACH = 200, 0.6, 0.4
REASONS = [("compared only through modules that load whole", "moved definition's modules do not load whole"),
           ("so it cannot be loaded whole", "moved definition's modules do not load whole"),
           ("which changes with where its module is", "moved definition reads where its module is"),
           ("whose module name the checker cannot tell", "moved definition's module name unknown"),
           ("the checker cannot tell the module name of", "moved definition's module name unknown"),
           ("through which callers reach the moved definition", "moved definition's module name unknown"),
           ("the moved definition:", "moved definition not found at run time"),
           ("the change was not exercised", "changed lines ran only in inputs set aside"),
           ("no input ran any changed line", "no input ran a changed line"),
           ("the old version raised on every input", "the old version raised on every input"),
           ("no input ran to completion", "no input completed in both versions"),
           ("PR time budget spent", "time budget spent"),
           ("ran out of time", "sandbox process ran out of time"),
           ("signature changed", "signature changed"), ("async function", "async"),
           ("changed between method kinds", "signature changed"), ("moved to another class", "moved to another class"),
           ("construct", "constructor not buildable"), ("did not repeat", "difference did not repeat")]


def lines_run(function):
    """{version: (changed lines that compared inputs ran, changed lines)}, over the files of the slice."""
    totals = {"old": [0, 0], "new": [0, 0]}
    for name, data in (function.get("coverage") or {}).items():
        side = totals["old" if name.startswith("<cc:old>") else "new"]
        side[0] += data["reached"]
        side[1] += data["changed"]
    return totals


def verdict(function, inputs=INPUTS, lines=LINES):
    """"counterexample", "no_difference" (with enough inputs and lines) or None."""
    if function.get("status") == "counterexample":
        return "counterexample"
    if function.get("status") != "no_difference" or function.get("monitored") is False or compared(function) < inputs:
        return None
    return "no_difference" if all(ran >= lines * changed for ran, changed in lines_run(function).values()) else None


def reason(function):
    text = function.get("reason") or ""
    return next((label for key, label in REASONS if key in text), "other")


def share(count, total):
    return {"count": count, "of": total, "share": round(count / total, 4) if total else None}


def summarize(ids, frame, records):
    by_id = {}
    for record in records:
        if record["id"] in by_id:
            raise ValueError(f"two records for pull request {record['id']}")
        by_id[record["id"]] = record
    extra = set(by_id) - set(ids)
    if extra:
        raise ValueError(f"records of pull requests that were not drawn: {sorted(extra)[:5]}")
    done = [by_id[i] for i in ids if i in by_id]
    functions = lambda record: record.get("functions") or []   # noqa: E731
    reaching = lambda test, group: sum(any(test(f) for f in functions(r)) for r in group)   # noqa: E731
    checkable = lambda f: f.get("status") in ("counterexample", "no_difference")   # noqa: E731

    def funnel(group):
        return {"pull_requests": len(group),
                "fetched": sum(r.get("status") not in ("unavailable", "error") for r in group),
                "with_a_function_to_check": sum(bool(functions(r)) for r in group),
                "checkable": reaching(checkable, group),
                "reach_a_verdict": reaching(verdict, group),
                "with_a_counterexample": reaching(lambda f: f.get("status") == "counterexample", group),
                "with_a_tier_A_counterexample": reaching(lambda f: f.get("tier") == "A" and f.get("status") == "counterexample", group)}

    reached, total = reaching(verdict, done), len(ids)
    missing = total - len(done)
    every = [f for r in done for f in functions(r)]
    unknown = [f for f in every if not checkable(f)]
    with_function = [r for r in done if functions(r)]
    installs = lambda r: (r.get("install") or {}).get("status", "none")   # noqa: E731
    made = {json.dumps(r.get("made_with"), sort_keys=True) for r in done}
    return {
        "made_with": [json.loads(m) for m in sorted(made)],
        "complete": missing == 0, "not_run": missing,
        "kc1": {**share(reached, total), "threshold": REACH,
                "result": "incomplete" if missing else "passes" if reached >= REACH * total else "fires: publish the funnel only"},
        "kc1_sensitivity": {
            "of pull requests with a function to check": share(reached, len(with_function)),
            "every function must reach a verdict": share(sum(all(verdict(f) for f in functions(r)) for r in with_function), total),
            "any number of inputs, any lines": share(reaching(checkable, done), total),
            "50 inputs instead of 200": share(reaching(lambda f: verdict(f, inputs=50), done), total)},
        "funnel": funnel(done),
        "funnel_by_claim_tier": {t: funnel([r for r in done if frame[r["id"]].get("tier") == t]) for t in ("A", "B")},
        "funnel_by_install": {s: funnel([r for r in done if installs(r) == s]) for s in sorted({installs(r) for r in done})},
        "functions": dict(collections.Counter(f.get("status") for f in every)),
        "functions_not_checkable": dict(collections.Counter(reason(f) for f in unknown).most_common()),
        "functions_not_checkable_with_a_stand_in": sum(bool(f.get("stand_ins")) for f in unknown),
        "functions_over_the_cap": sum(r.get("functions_capped") or 0 for r in done),
        "changed_file_list_differs_from_aidev": sum(
            len({(r.get("base_check") or {}).get(k) for k in ("expected_modified_py", "found_modified_py", "overlap")}) > 1 for r in done),
        "seconds": {"total": round(sum(r.get("seconds") or 0 for r in done)), "longest": max((r.get("seconds") or 0 for r in done), default=0)}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids")
    parser.add_argument("records")
    parser.add_argument("--frame", default=os.path.join(HERE, "data", "claim_frame.jsonl"))
    parser.add_argument("--out")
    args = parser.parse_args()
    read = lambda path: [json.loads(line) for line in open(path) if line.strip()]   # noqa: E731
    summary = summarize([int(line) for line in open(args.ids) if line.strip()],
                        {int(row["id"]): row for row in read(args.frame)}, read(args.records))
    text = json.dumps(summary, indent=1)
    print(text)
    if args.out:
        with open(args.out, "w") as handle:
            handle.write(text + "\n")


if __name__ == "__main__":
    main()
