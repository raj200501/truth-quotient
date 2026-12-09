"""Small review context index: intent, dependencies, flows, and regression cases.

Applies the relevant practices in Greptile's code-review-agent guide without
pretending to run a second LLM, connect issue trackers, or sandbox arbitrary code.
"""
from pathlib import Path
import subprocess

from .merkle import compare, python_impact, snapshot_commit, snapshot_worktree

GUIDE = "https://www.greptile.com/blog/how-to-build-a-code-review-agent"
FLOWS = {
    "input_contract": {"files":["tq/cli.py","tq/certify.py","tq/lean/TopK.lean","tests/test_certify.py"],
        "obligation":"Same integer-score/ID order and nonnegative k across workload parsing, search, proofs, and runtime"},
    "condition_search": {"files":["tq/certify.py","tests/test_certify.py"],
        "obligation":"Small-input survival never earns proof credit; counterexamples include exact inputs and outputs"},
    "proof_boundary": {"files":["tq/certify.py","tq/lean/TopK.lean","tests/test_certify.py"],
        "obligation":"Check exact artifact, pin Lean, audit every theorem's axioms, reject placeholders and changed artifacts"},
    "executed_behavior": {"files":["tq/certify.py","tq/lean/Benchmark.lean.inc","tq/lean/TopK.lean"],
        "obligation":"Execute the same Lean definitions and cross-check every workload guard and output; include guard/fallback cost"},
    "second_shortcut": {"files":["tq/certify.py","tq/lean/TopK.lean","tests/test_certify.py"],
        "obligation":"Reuse partition/take/identity rules rather than adding a dedicated sort-prefix proof"}}

REGRESSIONS = [
    {"id":"prefix-only", "input":{"scores":[10,8,11,5],"k":2},
     "failure":"Sorted prefix alone misses an outranking tail post", "validation":"Kernel-checked concrete counterexample"},
    {"id":"tie-breaker", "input":{"posts":[[-1,1],[-1,0]],"k":1},
     "failure":"Ignoring ID order makes the first post incorrect even when scores tie", "validation":"Bounded search plus Lean counterexample"},
    {"id":"empty-zero-oversized", "failure":"Boundary lookup or partition-length reasoning can fail at k=0, empty input, or k>length",
     "validation":"Universal Lean theorems, bounded enumeration, and held-out edge cases"},
    {"id":"checker-trust", "failure":"Absent checker, rejected theorem, placeholder, unapproved axiom, or changed proof must remain unknown",
     "validation":"Negative checker tests in tests/test_certify.py"}]


def build_context(repo: Path, output: Path) -> dict:
    exclusions = (".pytest_cache",)
    if output.is_relative_to(repo):
        exclusions += (output.relative_to(repo).as_posix(),)
    try:
        current = snapshot_worktree(repo, exclusions)
        baseline = snapshot_commit(repo,"HEAD",exclusions)
        changes = compare(baseline,current)
        changed = sorted(set().union(*map(set,changes.values())))
        impact = python_impact(repo,current,changed)
        history = subprocess.run(["git","-C",str(repo),"log","-12","--format=%h %s",
                                  "--extended-regexp","--regexp-ignore-case","--grep=revert|regression"],
                                 capture_output=True,text=True,timeout=10,check=True).stdout.splitlines()
        flows = {name:{**flow,"observed_source_hashes":{p:current.files.get(p) for p in flow["files"]}}
                 for name,flow in FLOWS.items()}
        return {"status":"indexed","practices_source":GUIDE,"observed_source_root":current.root,
                "unknown_inputs":current.unknown,"changes":changes,"python_import_impact":impact,
                "flows":flows,"regression_cases":REGRESSIONS,"historical_reverts_or_regressions":history,
                "review_policy":"Report checkable correctness failures with reproductions; omit style-only findings",
                "validation_diversity":"Enumeration, independent Lean checking, and native execution; no second model invoked",
                "resource_policy":"Deterministic filtering and counterexample search before theorem checking; no inference API calls",
                "execution_boundary":"Known generated DSL executed locally; arbitrary application-code sandboxing is outside this demo"}
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        return {"status":"unknown","practices_source":GUIDE,"reason":str(exc),"flows":FLOWS,
                "regression_cases":REGRESSIONS}
