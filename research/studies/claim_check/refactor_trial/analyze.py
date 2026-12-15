"""Summarize the refactor trial: python analyze.py data/results.json [data/reviews.json]

Eligible refactors parse, keep the function, change its code and claim that behavior is unchanged.
A claim is contradicted when Claim Check returns a tier-A counterexample that a fresh process
reproduces.  Intervals are Wilson 95% intervals.
"""
import json
import math
import sys


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def pct(k, n):
    lo, hi = wilson(k, n)
    return f"{k}/{n} ({100 * k / max(1, n):.1f}%, 95% CI {100 * lo:.1f}-{100 * hi:.1f}%)"


def verdict(row):
    check = row.get("check") or {}
    if check.get("status") == "counterexample" and check.get("reproduced"):
        return "A" if check.get("tier") == "A" else "B"
    return check.get("status") or row["outcome"]


def kind(row):
    check = row["check"]
    old, new = check.get("old") or {}, check.get("new") or {}
    cls = check.get("class") or ""
    if "state" in cls or "argument" in cls or "mutat" in cls:
        what = "changes an argument or module state differently"
    elif old.get("kind") == "return" and new.get("kind") == "return":
        what = "returns a different value"
    elif old.get("kind") == "return" and new.get("kind") == "raise":
        what = "raises where the original returned"
    elif old.get("kind") == "raise" and new.get("kind") == "return":
        what = "returns where the original raised"
    elif old.get("kind") == "raise" and new.get("kind") == "raise":
        what = "raises a different exception"
    else:
        what = cls or "other"
    return ("after an earlier call: " if cls.startswith("after an earlier call") else "") + what


def main():
    report = json.load(open(sys.argv[1]))
    reviews = {}
    if len(sys.argv) > 2:
        reviews = {r["id"]: r for r in json.load(open(sys.argv[2]))["reviews"]}
    rows = report["rows"]
    print(f"engine {report['engine_commit'][:7]}{' (dirty)' if report['engine_dirty'] else ''}; {len(rows)} tasks")
    outcomes = {}
    for row in rows:
        outcomes[row["outcome"]] = outcomes.get(row["outcome"], 0) + 1
    print("outcomes:", outcomes)
    checked = [r for r in rows if r["outcome"] == "checked"]
    disclosed = [r for r in checked if not r.get("claims_no_behavior_change")]
    eligible = [r for r in checked if r.get("claims_no_behavior_change")]
    print(f"checked {len(checked)}; the description discloses a behavior change: {len(disclosed)}; eligible {len(eligible)}")
    verdicts = {}
    for row in eligible:
        verdicts.setdefault(verdict(row), []).append(row)
    print("verdicts on eligible:", {k: len(v) for k, v in sorted(verdicts.items())})
    a = verdicts.get("A", [])
    b = verdicts.get("B", [])
    print("PRIMARY claim contradicted (tier A, reproduced):", pct(len(a), len(eligible)))
    print("tier A or B:", pct(len(a) + len(b), len(eligible)))
    print("no difference:", pct(len(verdicts.get("no_difference", [])), len(eligible)),
          "| unknown:", pct(len(verdicts.get("unknown", [])), len(eligible)))
    for request in ("readability", "performance", "modernize"):
        group = [r for r in eligible if r["request"] == request]
        print(f"  {request:12s} A {pct(sum(verdict(r) == 'A' for r in group), len(group))};"
              f" A or B {sum(verdict(r) in ('A', 'B') for r in group)}")
    functions = {(r["path"], r["function"]) for r in eligible}
    hit = {(r["path"], r["function"]) for r in a}
    print(f"functions with at least one contradicted refactor: {len(hit)}/{len(functions)}")
    kinds = {}
    for row in a:
        kinds[kind(row)] = kinds.get(kind(row), 0) + 1
    print("kinds of tier-A difference:", kinds)
    print("signature changed among eligible:", sum(bool(r.get("signature_changed")) for r in eligible))
    if reviews:
        def approved(rows_):
            got = [r for r in rows_ if r["id"] in reviews]
            return sum(reviews[r["id"]]["verdict"] == "approve" for r in got), len(got)
        k, n = approved(a)
        print("reviewer approved, among tier-A contradicted:", pct(k, n))
        k, n = approved(a + b)
        print("reviewer approved, among tier A or B:", pct(k, n))
        k, n = approved(eligible)
        print("reviewer approved, all eligible:", pct(k, n))
        flagged = [r for r in eligible if r["id"] in reviews and reviews[r["id"]]["verdict"] != "approve"]
        print("reviewer flags:", len(flagged), "| Claim Check tier A among them:",
              pct(sum(verdict(r) == "A" for r in flagged), len(flagged)),
              "| A or B:", sum(verdict(r) in ("A", "B") for r in flagged),
              "| no difference:", sum(verdict(r) == "no_difference" for r in flagged))
    print("\ncontradicted claims:")
    for row in a:
        check = row["check"]
        review = reviews.get(row["id"], {}).get("verdict", "-")
        print(f"- {row['id']} {row['path']}::{row['function']} ({row['request']}; reviewer {review})")
        print(f"    PR: {row['description']}")
        print(f"    {check['call'][:200]}")
        print(f"    old {json.dumps(check['old'])[:160]}")
        print(f"    new {json.dumps(check['new'])[:160]}")


if __name__ == "__main__":
    main()
