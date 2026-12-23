"""The funnel and the pilot's reach rule (PLAN.md, KC1) from run_aidev.py's records.

The output holds counts only: no code, names of functions or inputs from the projects, so it can be committed;
the records and repro scripts cannot (they embed the projects' code).

KC1 as computed here (PLAN.md, revision 21):
- the denominator is every drawn pull request, those that could not be fetched included;
- a pull request reaches a verdict when at least one of its functions does;
- a function reaches one with a counterexample of either tier, or with "no difference" on at least 200 compared
  inputs (set-aside ones do not count) that ran at least 60% of the changed lines of each version that has any.
"Sensitivity" recounts under other readings, so a result near the line shows as one.

"installed_on_a_guess" shows how much of the reach comes from pull requests for which the runner installed packages
on a guess (run_aidev.install: deps.guess, record["install"]["inferred"]; not one whose install the disk guard stopped,
status "too_large", which leaves nothing installed): how many there were, how many of the pull requests that reach a
verdict they are, and how many of the counterexamples of each tier are theirs.  Then, by
function: how many function verdicts (a counterexample, or "no difference" as KC1 counts it) came from runs that
imported a package installed on a guess (the function's "guessed_imports", which the engine fills from what the
search and the repro runs had loaded), and how many have no such record although their pull request had packages
installed on a guess (records made before the runner kept it, or a run that could not list its modules: "not
known"); KC1 computed as written and again without both kinds of verdict; and the counterexamples of each tier with
and without them.  It changes no other key and no part of KC1: its decision stays the one computed as written.

"counterexamples" counts the functions with a counterexample by tier, and next to them the distinct counterexamples
(adjudicate.distinct_key): those of one pull request with the same call and the same old and new outcomes count once
(the functions of a module that fails to load give one), at the strongest tier of the functions they stand for.  One
cause counts once: it is what the blind adjudication shows the reviewers, one packet each.

Usage: python summarize.py IDS.txt RECORDS.jsonl [--frame FRAME.jsonl] [--out SUMMARY.json]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, HERE)
from tq.claimcheck.cli import compared   # noqa: E402
from adjudicate import distinct_key      # noqa: E402

INPUTS, LINES, REACH = 200, 0.6, 0.4
# First match wins.  The reason for a load failure both versions' programs share comes first: it quotes the code's own
# error message, which may hold any of the other keys.
REASONS = [("both versions fail when", "both versions fail when a module loads"),
           ("the change was not exercised", "changed lines ran only in inputs set aside"),
           ("no input ran any changed line", "no input ran a changed line"),
           ("the old version raised on every input", "the old version raised on every input"),
           ("no input ran to completion", "no input completed in both versions"),
           ("PR time budget spent", "time budget spent"),
           ("ran out of time", "sandbox process ran out of time"),
           ("signature changed", "signature changed"), ("async function", "async"), ("async generator", "async"),
           ("async property", "async"), ("async constructor", "async"),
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


def installed_on_a_guess(record):
    """The projects the runner installed on a guess for a pull request: deps.guess named them (record["install"]
    ["inferred"]["requirements"]), a pip call that ran had them ("installs"), and pip did not leave them out
    ("not_installed", which also lists those the install's time limit cut off).  Nothing when the disk guard stopped the
    install (status "too_large"): it removed the whole folder, so the pull request ran with nothing installed, although
    the record still lists the pip calls that had finished before (a first group of the guess, deps.stages)."""
    install = record.get("install") or {}
    if install.get("status") == "too_large":
        return []
    inferred = install.get("inferred") or {}
    tried = {project for step in inferred.get("installs") or () for project in step.get("requirements") or ()}
    return sorted(tried - set(inferred.get("not_installed") or ()))


def imported_a_guess(function, record):
    """Whether a function's runs (the search and the repro runs) imported a package installed on a guess: True, False,
    or None when that is not known: its pull request had packages installed on a guess (installed_on_a_guess, or the
    distributions the guess put in the folder, installed_modules) but the result has no "guessed_imports" (a record
    made before the runner kept it) or names a run that could not list its modules ("guessed_imports_error")."""
    if function.get("guessed_imports"):
        return True
    inferred = (record.get("install") or {}).get("inferred") or {}
    if not installed_on_a_guess(record) and not inferred.get("installed_modules"):
        return False
    if "guessed_imports" not in function or function.get("guessed_imports_error"):
        return None
    return False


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
    guessed = [r for r in done if installed_on_a_guess(r)]
    counterexamples = lambda group, tier: sum(f.get("status") == "counterexample" and f.get("tier") == tier   # noqa: E731
                                              for r in group for f in functions(r))
    def distinct(group):
        """{(record id, call, old, new): the strongest tier of the functions with that counterexample}."""
        found = {}
        for r in group:
            for f in functions(r):
                if f.get("status") == "counterexample":
                    key = (r["id"],) + distinct_key(f)
                    found[key] = min(found.get(key, "B"), f.get("tier") or "B")
        return found

    # Function verdicts whose runs imported a package installed on a guess (True), or of which that is not known (None).
    clean = lambda f, r: imported_a_guess(f, r) is False   # noqa: E731
    verdicts = [(f, r) for r in done for f in functions(r) if verdict(f)]
    without = sum(any(verdict(f) and clean(f, r) for f in functions(r)) for r in done)
    found = distinct(done)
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
        # Pull requests with at least one package installed on a guess; "of": every pull request that reaches a verdict
        # (KC1's count), and every counterexample of that tier.
        "installed_on_a_guess": {
            "pull_requests": len(guessed),
            "reach_a_verdict": share(reaching(verdict, guessed), reached),
            "counterexamples": {t: share(counterexamples(guessed, t), counterexamples(done, t)) for t in ("A", "B")},
            # By function: verdicts whose runs imported a package installed on a guess, and those of which that is not
            # known; KC1's share and the counterexamples of each tier with them (as written) and without both kinds.
            "function_verdicts": {"total": len(verdicts),
                                  "imported_a_guess": sum(imported_a_guess(f, r) is True for f, r in verdicts),
                                  "not_known": sum(imported_a_guess(f, r) is None for f, r in verdicts)},
            "kc1": {"as_written": share(reached, total), "without_those_verdicts": share(without, total)},
            "counterexamples_by_tier": {
                t: {"as_written": counterexamples(done, t),
                    "without_those_verdicts": sum(f.get("status") == "counterexample" and f.get("tier") == t and clean(f, r)
                                                  for r in done for f in functions(r))} for t in ("A", "B")}},
        "functions": dict(collections.Counter(f.get("status") for f in every)),
        "counterexamples": {"functions": {t: counterexamples(done, t) for t in ("A", "B")},
                            "distinct": {t: sum(v == t for v in found.values()) for t in ("A", "B")}},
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
