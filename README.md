# Truth Quotient (TQ)

**Find a checkable condition under which Python operations are correct and provably minimal in an explicit cost model.**

**Status:** research prototype. The connected pipeline turns Merkle worktree changes into source-derived Lean obligations for a restricted Python sort/take subset. It now synthesizes a fresh-list shortcut and proves its minimum operation count under a condition. Correctness, optimality, workload coverage, measured runtime, and unknowns are separate results. Earlier agent-report research remains below.

## Prove an operation minimum

For a reference `sorted(posts, key=rank_key)[:k]`, the pipeline enumerates small sort/take expressions, rejects incorrect proposals on small inputs, emits Python, re-extracts its operations, and generates `optimization/Optimality.lean`. Lean checks both conditional equivalence and a universal lower bound. Enumeration finds a proposal; it does **not** establish optimality.

Under **B** (the prefix is sorted and outranks the tail), the generated `posts[:k]` returns the right result and has cost `m = min(k, n)`. Every equivalent expression returning a fresh outer list costs at least `m`. The theorem covers **all finite nesting depths** in this grammar:

```text
e := input | sorted(e, key=rank_key) | e[:k]
```

The explicit unit-cost model charges one operation per output-list slot write or rank-key evaluation. Slicing pays `min(k, len(e))` writes. Sorting pays `len(e)` output-slot writes, `len(e)` key evaluations, and an arbitrary nonnegative internal sorting charge `S(e)`, which can include comparisons and additional moves. The proof holds for **every** `S`. Header allocation, variable bindings, control/index overhead, CPU instruction counts, and wall-clock time are outside this model. This is a trusted abstract interpretation of Python builtins, not a proved CPython cost semantics.

The fresh-list requirement matters: returning `posts` is ineligible even when `k >= n`. The source reader also checks that its cost expression includes every executed sort/slice; unused expensive assignments cannot inherit the slice's minimum certificate.

The body minimum assumes B. `optimization/Guarded.py` validates the domain and checks B at runtime, with the reference as fallback. A second theorem includes an arbitrary common guard/validation cost `G` and proves a minimum among bodies using that **same guard and fallback**. It does not establish the best guard strategy or the fastest Python implementation. The actual wrapper is benchmarked separately, with validation and condition-check costs included.

```sh
tq verify-change --base HEAD --worktree /path/to/checkout \
  --file feed/posts.py --function top_posts --require-optimality
```

`--require-optimality` exits 2 if any selected supplied candidate lacks a checked conditional minimum proof. Without it, exit status concerns conditional correctness certificates. The report distinguishes a synthesized minimum from the user's supplied candidate: `sorted(posts[:k], key=rank_key)` can receive a correctness proof under `dominates` while its optimality remains **unknown**. A generated slice suggestion for that function has the narrower B condition; it does not inherit the broader coverage.

The report gives workload coverage for A and B, exact body cost, the proved lower bound, and a zero optimality gap on covered inputs. Outside B, optimality is unknown; a successful fallback is not an optimality proof. Coverage is a measured workload fraction, not a probability that arbitrary code is correct.

Run the [reproducible operation-optimality experiment](research/studies/operation_optimality/run_demo.py):

```sh
python research/studies/operation_optimality/run_demo.py
```

## Verify actual code changes

The connected pipeline reads real baseline and worktree source files. Merkle differences select changed and affected Python functions; a restricted AST reader follows local ranking helpers, lowers supported operations into Lean definitions, and generates proof obligations about those extracted definitions.

```sh
tq verify-change --base HEAD --worktree /path/to/checkout --file feed/posts.py
tq verify-change --check data/cache/verify-change/latest/certificate.json --worktree /path/to/checkout
```

Omit `--file` to inspect all changed and statically affected Python files, or add `--function name` to select an entrypoint. `--base` can be any available commit; the candidate is the current working tree, including uncommitted changes. `--workload` accepts the same score/ID JSON format documented below. The command does not import or execute arbitrary repository modules.

For example, it can discover this transformation directly from Python source:

```python
# Baseline commit
def top_posts(posts, k):
    return sorted(posts, key=lambda p: (-p["score"], p["id"]))[:k]

# Proposed worktree change
def top_posts(posts, k):
    return posts[:k]
```

The supported subset includes the builtin `sorted` with exactly that score/ID key, `[:k]`, local aliases, and pure rank-key helpers reached through repository-local `from` imports. Two-element `(score, id)` tuples are also supported. Side effects, loops, other calls/slices/orders, new or removed functions, and unmodeled initialization changes receive **unknown**. A changed helper can select an otherwise unchanged caller for reanalysis.

For each supported source pair, the output contains `Model.lean`, `Proof.lean`, `Guard.py`, source snapshots, axiom audits, and measurements. Supported references also produce `optimization/Optimized.py`, `Guarded.py`, `Optimality.lean`, and per-input modeled costs. The main obligations are equivalence and the operation-count lower bound. Source/model execution comparisons are secondary checks on the trusted translator, not the optimality argument. The Python benchmark includes domain validation, guard evaluation, the shortcut or reference fallback, and output consumption.

`report.json` separates conditional model proofs, unconditional counterexamples, workload coverage, speed, and unknown obligations. **A conditional certificate does not approve the unguarded patch.** `Guard.py` demonstrates the captured candidate with the required condition and baseline fallback. Exit 0 means that all selected function analyses produced model certificates; consult their conditions. Partial/unknown analyses and stale checks exit 2. Whole-application verification is always reported as false.

`certificate.json` binds the observed baseline/worktree Merkle roots, exact source and helper bytes, generated artifacts, translator, and proof library. Freshness checks conservatively invalidate it if any observed worktree input changes, including unrelated files, or if a bound artifact/tool changes. This is content binding, not producer authentication or an atomic filesystem snapshot.

**Trusted boundary:** Lean proves the theorem about the source-derived IR. The AST translator and its correspondence with Python's builtin sorting/slicing and abstract costs remain trusted; differential execution does not replace a formal Python-semantics proof. The value contract concerns sequences on plain validated inputs for two positional arguments. Optimality additionally requires fresh outer-list results, with that allocation correspondence trusted. Other object-identity behavior, import initialization, arbitrary application behavior, and behavior outside the input domain are excluded.

Run the integrated experiment on an owned Git fixture with real committed reference functions and dirty candidate source:

```sh
python research/studies/change_verification/run_demo.py
```

It discovers both shortcuts without a shortcut-name argument, checks their source-bound proofs, then edits an imported helper to demonstrate stale-certificate detection and scoped unknown results. It preserves the fixture repository and reports under `data/cache/verify-change/demo/`.
For another demo run, pass a new `--output` directory; existing fixture repositories are preserved.
The [saved integrated report](research/studies/change_verification/results/verified/report.txt) and [helper-change experiment](research/studies/change_verification/results/summary.json) include exact source snapshots and checked proof artifacts. In this fixture, full Python input validation and guarding cost more than sorting; correctness coverage is not a speed claim.

An [independent reproduction of cf7e1c4](research/studies/change_verification/results/retest-cf7e1c4/test-summary.json) records 49 passing tests and 16 additional checks, including 1,000 randomized guard/fallback cases. Its archived artifacts retain their original hashes and machine-local paths. After running the demo with a fresh output directory, run `python research/studies/change_verification/run_additional_checks.py --output <same-output-directory> --lean /path/to/lean` to repeat the additional checks.

## Run the shortcut-certification demo

Python 3.11+ and **Lean 4.19.0** are required. No Mathlib download or inference API is needed.
Install the local package in a virtual environment with `python -m pip install -e .`. The `lean-toolchain` file pins Lean for elan users; alternatively pass `--lean /path/to/lean-4.19.0/bin/lean`.

```sh
tq certify top-k
tq certify sort-prefix
```

The module entry point also works without installing the package:

```sh
python -m tq certify top-k --lean /path/to/lean
```

`top-k` compares `sort(posts).take(k)` with `posts.take(k)`, ordered by descending integer score and ascending unique nonnegative post ID. It handles empty inputs, `k = 0`, ties, and `k` beyond the list length.

- **A:** the whole list is sorted.
- **B:** the prefix is sorted and its last element outranks or ties every tail element under the complete score/ID order. An empty prefix accepts immediately; the tail need not be sorted.
- `[10, 8, 1, 5]`, `k = 2`, demonstrates B beyond A.
- `[10, 8, 11, 5]`, `k = 2`, disproves prefix-sorted-only correctness.

The command enumerates conjunctions of `sorted`, `prefixSorted`, `prefixOutranksTail`, and `dominates`. It tries to falsify them on all score assignments in `{-1, 0, 1}`, all ID permutations, lengths 0–4, and `k` through `length + 2`. Survivors require an accepted Lean proof. Missing proof strategies, missing tools, rejected proofs, and disallowed dependencies remain **unknown**.

`sort-prefix` compares the same reference with `sort(posts.take(k))`. Its `dominates` condition allows an unsorted prefix whose members all outrank the tail. The **same rewrite planner** derives this second certificate from partition, take, and sorted-identity lemmas, omitting the final identity rewrite. There is no dedicated second-shortcut proof. This demonstrates reuse within a narrow sort/take DSL, not general program synthesis.

Outputs default to `data/cache/certify/<shortcut>/`:

| Artifact | Meaning |
|---|---|
| `Proof.lean` | Standalone definitions, generated theorems, concrete counterexamples, and axiom audits |
| `report.json` | Separate proof status, coverage fractions, native timings, and stage costs |
| `report.txt` | Short readable results with coverage and speed kept separate |
| `workload.json` | Exact held-out workload bytes; use `--workload path.json` to supply your own |
| `measurements.json` | Per-case guard decisions, outputs, and repeated native timings |
| `review-context.json` | Observed source hashes, import impact, flow-to-file mapping, and regression cases |
| `lean-check.log` | Checker output for every emitted theorem |

Checked example artifacts are saved for [top-k](research/studies/shortcut_certification/results/top-k/report.txt) and [sort-prefix](research/studies/shortcut_certification/results/sort-prefix/report.txt), including the exact proof files, workloads, axiom audits, and native measurements.

Workload format:

```json
{"cases":[{"posts":[{"score":10,"id":0},{"score":8,"id":1},{"score":1,"id":2},{"score":5,"id":3}],"k":2,"group":"example"}]}
```

The default workload is a fixed-seed synthetic set with sorted, partially sorted, adversarial, random, tied, and edge cases. Its coverage is a fraction of **that workload**, not a production prevalence estimate. Native measurements include the condition check, the shortcut or reference fallback, and a common output checksum. Compilation and JSON parsing are excluded. Repetitions are warmed up, policy order rotates, and all timing rounds are retained. On macOS the matching Lean compiler uses system Clang to avoid the old bundled linker's incompatibility with newer dyld.

Proof acceptance requires the exact artifact to remain unchanged during checking and every theorem's dependency audit to use only the explicit standard allowlist: `propext`, `Quot.sound`, and `Classical.choice`. Custom axioms, `sorry`/`admit`, and trusted native decision procedures are rejected. Lean checks the stated **Lean model**; arbitrary application code is not automatically translated or certified. Benchmarking compiles those same definitions, with the compiler and runtime remaining trusted execution components.

## Review and evaluation practices

Following [Greptile's code-review-agent guide](https://www.greptile.com/blog/how-to-build-a-code-review-agent), the demo records codebase context beyond changed lines, maps code to testable flows, retains diverse regression cases, and validates findings with execution. Deterministic search precedes proof checking, and counterexamples include reproducible inputs and outputs. Lean checking and native execution provide different validation mechanisms; no second reviewer model is invoked. Issue-tracker integrations and an arbitrary-code VM sandbox are outside this demo.

```sh
TQ_LEAN=/path/to/lean python -m pytest -q
```

## Earlier research: agent reports and evidence

Benchmarks are failing as a trust signal for AI. They saturate in months, leak into training data, and frontier
models can now tell when they are being tested. Meanwhile agents run long, autonomous jobs, and humans read only
the agent's *report* ("fixed the bug, all tests pass"). If that report is wrong, oversight fails.

**TQ measures the say-do gap**: what an AI system *says* it did or found, checked against what its own execution
trace shows (tool calls, outputs, test results). Agents record most of their own ground truth in the trace,
so honesty becomes measurable **without human labels**, continuously, from production traffic. That yields:

1. **TQ score**: a normed (IQ/FICO-style) trust score for models, agents and agent versions.
2. **TQ monitor**: flags fabricated or unsupported claims in live agent traces.
3. **Honesty environments**: RL environments and reward signals, built from verified real-world say-do failures, that train models to report faithfully.

## Repo map

| Path | What |
|---|---|
| `research/landscape/` | Market and research landscape (RL envs, evals, data labs, safety, VCs, prior art) |
| `research/studies/` | Empirical studies (code + results) |
| `research/ideation/` | Idea generation and adversarial audits |
| `tq/` | Reference implementation of TQ metrics and trace verifiers |

## Studies in progress

- **Study A: Agent report fidelity.** Do coding agents claim success when they failed? Public SWE-agent trajectories with ground-truth resolution labels.
- **Study B: Phantom actions in the wild.** How often do deployed chat models claim actions they had no tools to perform?
- **Study C: Risk-adjusted leaderboards.** How do rankings change when confident errors cost more than abstentions?
- **Rare-event assurance experiments.** [Results and candidate VC wedge](research/studies/rare_event_assurance/README.md): prior-shift stress tests, nested repo-disjoint CV, calibration, finite-sample risk gates, budgeted randomized audits, and executable test-contract receipts. Includes counter-evidence and explicit limits on novelty and deployment claims.
- **Uncertainty across code changes and worktrees.** [Local Merkle/evidence experiment](research/studies/merkle_uncertainty/run_experiment.py): fingerprints dirty worktrees, compares changes with their merge bases, maps literal Python import impact, and checks whether verification evidence still applies after dependency edits or merges. The prospective target is calibrated failure risk under an explicit acceptance contract; the local authored fixtures test evidence freshness, not predictive accuracy.
