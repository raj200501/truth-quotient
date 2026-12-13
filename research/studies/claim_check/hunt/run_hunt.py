"""Run the adversarial hunt's old/new pairs through Claim Check and record each verdict.

  python research/studies/claim_check/hunt/run_hunt.py research/studies/claim_check/hunt/pairs/values.json \
      --json OUT.json

A pairs file is a list of objects:
  {"name": "short-id", "old": "<module source>", "new": "<module source>",
   "function": "f" or "Class.method" (optional: default every changed function),
   "expect": "same" | "differ",            # what a careful reviewer would say
   "path": "m.py" (optional), "extra": {"other.py": "<source>"} (optional, the same in both versions)}

A verdict disagrees with the label when a "same" pair gets a tier-A counterexample, or when a "differ"
pair gets no counterexample from any of its changed functions, including when the checker reports
nothing at all for it.  Only code written for the hunt and the standard library run, each function in
its own sandboxed process.
"""
import argparse
import json
import os
import sys
import textwrap
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, ROOT)

from tq.claimcheck import engine  # noqa: E402
from tq.claimcheck.slicer import DictTree  # noqa: E402


def run(pair, budget, real_packages=engine.REAL_PACKAGES):
    path = pair.get("path", "m.py")
    extra = pair.get("extra") or {}
    old = {path: textwrap.dedent(pair["old"]), **extra}
    new = {path: textwrap.dedent(pair["new"]), **extra}
    out = []
    for r in engine.check_file(DictTree(old), DictTree(new), path, budget=budget, real_packages=real_packages,
                               extra_paths=engine.import_paths() if real_packages == engine.INSTALLED else ()):
        if pair.get("function") and r.get("qualname") != pair["function"]:
            continue
        ce = r.get("counterexample") or {}
        out.append({"status": r.get("status"), "change": r.get("change"), "qualname": r.get("qualname"),
                    "reason": r.get("reason"), "tier": r.get("tier"), "caveats": r.get("caveats"),
                    "class": ce.get("class"), "call": ce.get("call"), "old": ce.get("old"), "new": ce.get("new"),
                    "counts": r.get("counts"), "coverage": r.get("coverage"),
                    "reproduced": (r.get("repro") or {}).get("reproduced")})
    return out


def judge(pair, verdicts):
    """Whether the pair's verdicts agree with its label, judged for the pair as a whole."""
    if pair.get("expect") == "same":
        return not any(v["status"] == "counterexample" and v.get("tier") == "A" for v in verdicts)
    if pair.get("expect") == "differ":
        return any(v["status"] == "counterexample" for v in verdicts)
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("pairs")
    parser.add_argument("--json", default=None)
    parser.add_argument("--examples", type=int, default=150)
    parser.add_argument("--seconds", type=float, default=5.0)
    parser.add_argument("--packages", choices=("stand-ins", "installed"), default="stand-ins",
                        help="stand-ins (the published run) or installed: import the packages installed here for real")
    args = parser.parse_args()
    real = engine.INSTALLED if args.packages == "installed" else engine.REAL_PACKAGES
    pairs = json.load(open(args.pairs))
    budget = {"max_examples": args.examples, "seconds": args.seconds, "call_timeout": 1.0}
    report, agree = [], 0
    for pair in pairs:
        started = time.monotonic()
        try:
            verdicts = run(pair, budget, real)
        except Exception as error:  # the harness or the checker crashed
            verdicts = [{"status": "harness-error", "reason": f"{type(error).__name__}: {error}"}]
        ok = judge(pair, verdicts)
        agree += ok
        print(f"[{'ok' if ok else 'WRONG':5}] {pair['name']:<34} expect={pair.get('expect')} -> "
              + ("; ".join(f"{v.get('qualname')}: {v['status']}{' tier ' + v['tier'] if v.get('tier') else ''}" for v in verdicts)
                 or "nothing reported"))
        for v in verdicts:
            if v["status"] == "counterexample":
                print(f"         {v.get('class')}\n         call {v['call']}\n         old  {v['old']}\n         new  {v['new']}")
        report.append({"pair": pair["name"], "expect": pair.get("expect"), "agrees_with_label": ok, "verdicts": verdicts,
                       "seconds": round(time.monotonic() - started, 2)})
    print(f"\n{agree} of {len(pairs)} pairs agree with their label")
    if args.json:
        json.dump(report, open(args.json, "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
