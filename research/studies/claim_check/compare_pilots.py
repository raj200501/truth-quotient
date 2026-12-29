"""Compare two pilot runs (run_aidev.py's records), pull request by pull request and function by function.

Functions are matched by their file and qualified name (two files of one pull request can each have a `main`); a
name that comes twice in the same file is matched by its order there.  For each function the comparison is of its
status, its tier and its verdict as summarize.py counts it for KC1 (a counterexample, or "no difference" on enough
compared inputs and lines), so a counterexample that went from tier A to tier B shows, and so does a function whose
status stayed "no difference" while its verdict was lost for want of inputs.  A pull request reaches a verdict when
one of its functions does, as in summarize.py.

The two runs should cover the same pull requests: one missing from a run would show as a verdict lost or gained.
The script refuses when they do not, unless given --only-common, which then compares only the pull requests both
have and says how many it left out.

The output holds ids and counts only, no code or names of functions from the projects (the records embed them),
unless --names is given for a reading on this machine.

Usage: python compare_pilots.py A.jsonl B.jsonl [--only-common] [--names] [--out COMPARISON.json]
"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import summarize  # noqa: E402


def load(path):
    """{id: record}; a pull request recorded twice (a resumed run) keeps its last record."""
    records = {}
    with open(path) as handle:
        for line in handle:
            if line.strip():
                record = json.loads(line)
                records[record["id"]] = record
    return records


def functions(record):
    """{(path, qualname, n): function}, where n counts earlier functions with the same path and name."""
    keyed, seen = {}, collections.Counter()
    for function in record.get("functions") or []:
        name = (function.get("path"), function.get("qualname"))
        keyed[(*name, seen[name])] = function
        seen[name] += 1
    return keyed


def state(function):
    """What is compared for one function: (status, tier, verdict); "absent" when the run does not have it."""
    if function is None:
        return ("absent", None, None)
    return (function.get("status"), function.get("tier"), summarize.verdict(function))


def reaches(record):
    return any(summarize.verdict(function) for function in record.get("functions") or [])


def compare(a, b, only_common=False, names=False):
    """The comparison of two runs ({id: record} each) as a dict.  Raises ValueError when they cover different pull
    requests and `only_common` is false."""
    only_a, only_b = sorted(set(a) - set(b)), sorted(set(b) - set(a))
    if (only_a or only_b) and not only_common:
        raise ValueError(f"the runs cover different pull requests ({len(only_a)} only in A, {len(only_b)} only in B, "
                         f"e.g. {(only_a + only_b)[:5]}); pass --only-common to compare the ones both have")
    common = sorted(set(a) & set(b))
    pull_requests = collections.Counter()
    gained, lost = [], []
    transitions = collections.Counter()
    changed = []
    for pr in common:
        ra, rb = reaches(a[pr]), reaches(b[pr])
        pull_requests["verdict in both" if ra and rb else "verdict in neither" if not ra and not rb else
                      "gained" if rb else "lost"] += 1
        if ra != rb:
            (gained if rb else lost).append(pr)
        fa, fb = functions(a[pr]), functions(b[pr])
        for key in sorted(set(fa) | set(fb), key=lambda k: tuple(str(part) for part in k)):
            sa, sb = state(fa.get(key)), state(fb.get(key))
            if sa != sb:
                transitions[(sa, sb)] += 1
                entry = {"id": pr, "a": list(sa), "b": list(sb)}
                if names:
                    entry.update(path=key[0], qualname=key[1])
                changed.append(entry)
    return {"pull_requests": len(common), "left_out": {"only_in_a": len(only_a), "only_in_b": len(only_b)},
            "reach": dict(pull_requests), "gained": gained, "lost": lost,
            "reach_a": sum(reaches(a[pr]) for pr in common), "reach_b": sum(reaches(b[pr]) for pr in common),
            "function_transitions": [{"a": list(sa), "b": list(sb), "functions": n}
                                     for (sa, sb), n in sorted(transitions.items(), key=lambda item: (-item[1], str(item[0])))],
            "functions_changed": changed}


def text(result):
    reach = result["reach"]
    lines = [f"{result['pull_requests']} pull requests compared (left out: {result['left_out']['only_in_a']} only in A, "
             f"{result['left_out']['only_in_b']} only in B)",
             f"verdict in both: {reach.get('verdict in both', 0)}; in neither: {reach.get('verdict in neither', 0)}; "
             f"gained: {reach.get('gained', 0)}; lost: {reach.get('lost', 0)} (A {result['reach_a']}, B {result['reach_b']})"]
    lines += [f"  gained {pr}" for pr in result["gained"]] + [f"  LOST {pr}" for pr in result["lost"]]
    lines.append("function changes, (status, tier, verdict) in A -> in B:")
    lines += [f"  {t['functions']:4d}  {tuple(t['a'])} -> {tuple(t['b'])}" for t in result["function_transitions"]]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("a")
    parser.add_argument("b")
    parser.add_argument("--only-common", action="store_true")
    parser.add_argument("--names", action="store_true", help="name each changed function (not for committing)")
    parser.add_argument("--out")
    args = parser.parse_args(argv)
    try:
        result = compare(load(args.a), load(args.b), only_common=args.only_common, names=args.names)
    except ValueError as error:
        sys.exit(f"refusing to compare: {error}")
    print(text(result))
    if args.out:
        with open(args.out, "w") as handle:
            json.dump(result, handle, indent=1)
            handle.write("\n")
    return result


if __name__ == "__main__":
    main()
