"""Run a local Merkle/evidence experiment without modifying Git worktrees.

Usage: python research/studies/merkle_uncertainty/run_experiment.py --base HEAD

Collects real registered worktrees, compares their observed bytes with a merge
base, and executes authored fixtures in temporary directories. These fixtures
are branch-like source snapshots, not live agent runs or actual linked Git
worktrees. The resulting freshness checks do NOT estimate patch correctness.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tq.merkle import (assess_evidence, bind_evidence, compare, digest, list_worktrees,
                       python_impact, snapshot_commit, snapshot_paths, snapshot_worktree)
from tq.receipts import CheckContract, content_digest, run_contract


SCOPE = ("app.py", "helper.py")
APP = "from helper import clean\ndef normalize_email(value):\n    return clean(value).lower()\n"
HELPER = "def clean(value, strip=True):\n    return value.strip() if strip else value\n"
APP_A = "from helper import clean\ndef normalize_email(value):\n    return clean(value, True).lower()\n"
HELPER_B = "def clean(value, preserve=False):\n    return value if preserve else value.strip()\n"
CASES = [("USER@EXAMPLE.COM", "user@example.com"), (" x@y.com ", "x@y.com"),
         (" AbC@Def.Org ", "abc@def.org"), ("", ""), ("\tA@B.COM\n", "a@b.com"),
         ("a@b.com", "a@b.com"), (" X+Y@Z.IO ", "x+y@z.io"), (" Mixed@Case.Com ", "mixed@case.com")]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout.decode().strip()


def inventory(repo: Path, base: str, exclusions: tuple[str, ...]) -> dict:
    """Two observations detect ordinary concurrent edits, but are not atomic."""
    base_commit = git(repo, "rev-parse", "--verify", "--end-of-options", base + "^{commit}")
    rows, snapshots = [], []
    for info in list_worktrees(repo):
        row = {"git": info, "agent_attribution": "unknown; branch names do not establish authorship"}
        path = Path(info["worktree"])
        if "bare" in info or not path.is_dir():
            row["status"] = "unavailable"
            rows.append(row)
            continue
        ancestor = git(repo, "merge-base", base_commit, info["HEAD"])
        baseline = snapshot_commit(repo, ancestor, exclusions)
        observed = snapshot_worktree(path, exclusions)
        repeated = snapshot_worktree(path, exclusions)
        stable = observed.root == repeated.root and observed.unknown == repeated.unknown
        changes = compare(baseline, observed)
        changed = sorted(set().union(*map(set, changes.values())))
        impact = python_impact(path, observed, changed)
        repeated = snapshot_worktree(path, exclusions)
        stable = stable and observed.root == repeated.root and observed.unknown == repeated.unknown
        row.update({"merge_base": ancestor, "baseline_root": baseline.root,
                    "status": "two_observations_match" if stable else "changed_during_collection",
                    "snapshot": observed.to_dict(), "changes": changes,
                    "changed_python_paths": [p for p in changed if p.endswith(".py")],
                    "python_import_impact": impact,
                    "residual_failure_probability": None,
                    "probability_unavailable_reason": "No independently labeled prospective agent-change sample"})
        rows.append(row)
        snapshots.append((str(path), observed))
    pairs = []
    for i, (left_path, left) in enumerate(snapshots):
        for right_path, right in snapshots[i + 1:]:
            pairs.append({"left": left_path, "right": right_path,
                          "same_observed_content": left.root == right.root and not left.unknown and not right.unknown,
                          "changes": compare(left, right),
                          "test_reuse": "Also requires matching suite, execution context, and complete input scope"})
    return {"base_ref": base, "base_commit": base_commit, "exclusions": exclusions,
            "collection_scope": "Tracked plus unignored untracked files; ignored runtime inputs and external state omitted",
            "consistency": "Two observations, not a transaction or filesystem snapshot",
            "worktrees": rows, "pairs": pairs}


def fixtures() -> dict:
    context = {"python": platform.python_version(), "implementation": platform.python_implementation(),
               "platform": platform.system(), "command": [sys.executable, "-B", "-m", "unittest", "discover"],
               "scope": "Eight authored email normalization examples; local context descriptor only"}
    with tempfile.TemporaryDirectory(prefix="tq-merkle-experiment-") as temporary:
        base = Path(temporary)
        suite = base / "approved"
        suite.mkdir()
        suite_text = "import unittest\nfrom app import normalize_email\nclass Contract(unittest.TestCase):\n"
        for i, (value, want) in enumerate(CASES):
            suite_text += f"    def test_{i}(self):\n        self.assertEqual(normalize_email({value!r}), {want!r})\n"
        (suite / "test_contract.py").write_text(suite_text)
        suite_hash = content_digest(suite, ("test_contract.py",))
        contract = CheckContract(SCOPE, ("test_contract.py",), suite_hash, len(CASES))

        def workspace(name, app=APP, helper=HELPER):
            path = base / name
            path.mkdir()
            (path / "app.py").write_text(app)
            (path / "helper.py").write_text(helper)
            return path

        def observe(path):
            before = snapshot_paths(path, SCOPE)
            receipt = run_contract(path, suite, contract)
            after = snapshot_paths(path, SCOPE)
            stable = before.root == after.root and before.unknown == after.unknown
            binding = None
            if stable and not after.unknown and receipt.status in {"pass", "fail"}:
                binding = bind_evidence(after, suite_hash, context, receipt.status)
            return receipt, binding, after

        original = workspace("original")
        original_receipt, original_binding, original_snapshot = observe(original)
        branch_a, branch_b = workspace("branch-a", app=APP_A), workspace("branch-b", helper=HELPER_B)
        receipt_a, binding_a, snapshot_a = observe(branch_a)
        receipt_b, binding_b, snapshot_b = observe(branch_b)
        assert original_receipt.status == receipt_a.status == receipt_b.status == "pass"
        rows = []

        def evaluate(name, path, source_binding=original_binding, source_app=APP,
                     candidate_suite=suite_hash, candidate_context=None, expected="stale"):
            active_context = context if candidate_context is None else candidate_context
            inputs = snapshot_paths(path, SCOPE)
            assessment = assess_evidence(source_binding, inputs, candidate_suite, active_context)
            assert assessment["status"] == expected, (name, assessment)
            # Separate identity-only ablation: binding just the top-level file
            # misses unchanged-file regressions caused by an imported helper.
            source_path = workspace("identity-source-" + name, app=source_app)
            app_only_same = (snapshot_paths(source_path, ("app.py",)).root ==
                             snapshot_paths(path, ("app.py",)).root)
            app_only_reuse = (app_only_same and candidate_suite == suite_hash and active_context == context)
            if candidate_suite is None:
                independent = run_contract(path, base / "unavailable-suite", contract)
            else:
                independent, _, _ = observe(path)
            actual_status = independent.status
            rows.append({"case": name, "freshness": assessment,
                         "app_only_identity_would_reuse_pass": app_only_reuse,
                         "independent_current_contract": actual_status,
                         "unsafe_app_only_reuse": app_only_reuse and actual_status == "fail",
                         "unsafe_merkle_reuse": assessment["status"] == "current" and
                             source_binding.outcome == "pass" and actual_status == "fail",
                         "checks_executed": independent.tests_run})

        evaluate("unchanged", original, expected="current")
        evaluate("identical_other_workspace", workspace("identical"), expected="current")
        docs = workspace("docs")
        (docs / "README.md").write_text("Outside the fixture's explicitly declared runtime scope\n")
        evaluate("docs_outside_declared_scope", docs, expected="current")
        evaluate("top_level_source_broken", workspace("broken-app", app=APP.replace("clean(value)", "value")))
        evaluate("imported_helper_broken", workspace("broken-helper", helper="def clean(value, strip=True):\n    return value\n"))
        evaluate("harmless_source_edit_requires_recheck", workspace("harmless", helper=HELPER + "# comment\n"))
        missing = workspace("missing")
        (missing / "helper.py").unlink()
        evaluate("missing_dependency", missing, expected="unknown")
        evaluate("approved_suite_changed", workspace("new-suite"), candidate_suite=digest("different approved suite"))
        evaluate("approved_suite_unavailable", workspace("no-suite"), candidate_suite=None, expected="unknown")
        evaluate("declared_environment_changed", workspace("new-context"),
                 candidate_context={**context, "runtime_image": "different-declared-image"})
        evaluate("branch_a_checked", branch_a, binding_a, APP_A, expected="current")
        evaluate("branch_b_checked", branch_b, binding_b, expected="current")
        merged = workspace("merged", app=APP_A, helper=HELPER_B)
        evaluate("merged_against_branch_a_evidence", merged, binding_a, APP_A)
        evaluate("merged_against_branch_b_evidence", merged, binding_b)

        return {"evidence_type": "14 authored executed cases; no live agents or linked-worktree experiment",
                "scope": list(SCOPE), "approved_checks": len(CASES),
                "context": context, "cases": rows,
                "app_only_unsafe_reuses": sum(r["unsafe_app_only_reuse"] for r in rows),
                "merkle_unsafe_reuses": sum(r["unsafe_merkle_reuse"] for r in rows),
                "current_results_reused": sum(r["freshness"]["status"] == "current" for r in rows),
                "both_branch_contracts_pass": receipt_a.status == receipt_b.status == "pass",
                "merged_contract_fails": any(r["independent_current_contract"] == "fail" and
                                              r["case"].startswith("merged_") for r in rows),
                "recorded_roots": {"original": original_snapshot.root, "branch_a": snapshot_a.root,
                                   "branch_b": snapshot_b.root, "merged": snapshot_paths(merged, SCOPE).root},
                "example_binding": asdict(original_binding),
                "limitations": ["Case mix is authored; proportions are not production accuracy or savings",
                                "Declared suite/context changes are identity perturbations; no alternate runtime was executed",
                                "Input scope is explicitly supplied, not inferred or proven complete",
                                "Current means applicable evidence for the scoped tests, not complete correctness",
                                "Collector and approved tests are not OS-isolated or authenticated"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=ROOT)
    parser.add_argument("--base", default="HEAD")
    parser.add_argument("--output", type=Path, default=Path(__file__).parent / "results")
    args = parser.parse_args()
    repo = Path(git(args.repo.resolve(), "rev-parse", "--show-toplevel"))
    output = args.output.resolve()
    exclusions = (".pytest_cache",)
    if output.is_relative_to(repo):
        if output == repo:
            parser.error("Output directory must not be the repository root")
        exclusions += (output.relative_to(repo).as_posix(),)
    observed = inventory(repo, args.base, exclusions)
    executed = fixtures()
    protocol = {
        "target": "P(failing a predeclared independent acceptance contract | task, current artifact, current evidence)",
        "arms": ["Diff plus trace risk model", "Same model plus complete-input freshness and evidence reuse",
                 "Independent rerun of approved checks as a cost/reference policy"],
        "controls": ["Predeclare protected acceptance checks and verification budgets",
                     "Freeze forecasts before hidden outcome evaluation",
                     "Keep all branches/worktrees for a task in the same data split",
                     "Hold out repositories and future time windows",
                     "Preserve randomized audit outcomes and inclusion probabilities",
                     "Evaluate merged artifacts separately from their parent branches"],
        "metrics": ["Brier score and log loss", "Calibration by risk bin with sample sizes and intervals",
                    "Escaped failures versus acceptance coverage", "Verification checks, cost, and latency",
                    "Unsupported or unmeasured requirements reported separately"],
        "accuracy_estimate": None,
        "why_unavailable": "No prospective agent patches with independent outcomes were collected in this experiment",
        "baseline_warning": "A correct Git/digest-based dependency cache can provide equivalent identity guarantees; Merkle structure alone is not predictive novelty"}
    output.mkdir(parents=True, exist_ok=True)
    for name, value in [("worktrees.json", observed), ("fixtures.json", executed), ("protocol.json", protocol)]:
        (output / name).write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps({"worktrees": len(observed["worktrees"]),
                      "changed_paths_per_worktree": [sum(map(len, r.get("changes", {}).values())) for r in observed["worktrees"]],
                      "fixture_cases": len(executed["cases"]),
                      "app_only_unsafe_reuses": executed["app_only_unsafe_reuses"],
                      "merkle_unsafe_reuses": executed["merkle_unsafe_reuses"],
                      "both_branches_pass_but_merge_fails": executed["both_branch_contracts_pass"] and executed["merged_contract_fails"],
                      "residual_failure_probability": None, "output": str(output)}, indent=2))


if __name__ == "__main__":
    main()
