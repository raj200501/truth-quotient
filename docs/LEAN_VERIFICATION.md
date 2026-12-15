# Lean-checked verification track

*Full guide, moved verbatim from the repository README on 10 Dec 2026; only relative link paths were adjusted for this
folder. "Earlier agent-report research remains below" referred to that README; that research is now summarised in
[the README](../README.md) and [research/RESULTS.md](../research/RESULTS.md).*

**Update (12 Dec 2026):** `tq verify-change --sliced` models only each function's dependency slice, lists unmodeled import-time code as located assumptions instead of refusing the module, and lowers Lean-proved loop and recursion idioms. See [SLICED_VERIFICATION.md](SLICED_VERIFICATION.md).

### Lean-checked verification of code changes

*Find a checkable condition under which Python operations are correct and provably minimal in an explicit cost model.*

**Status:** research prototype. The connected pipeline turns Merkle worktree changes into source-derived Lean obligations for a restricted Python sort/take subset. It now synthesizes a fresh-list shortcut and proves its minimum operation count under a condition. Correctness, optimality, workload coverage, measured runtime, and unknowns are separate results. Earlier agent-report research remains below.

#### Prove an operation minimum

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

Run the [reproducible operation-optimality experiment](../research/studies/operation_optimality/run_demo.py):

```sh
python research/studies/operation_optimality/run_demo.py
```

#### Apply a proved minimum to a worktree (`tq optimize`)

`tq optimize` closes the loop: snapshot → proved minimum → rewrite → new worktree. It takes one function in the current checkout (uncommitted state included) as its own reference. If the function lowers to `take(sort(posts), k)`, it runs the same synthesis and Lean optimality proof as above. It then rewrites the function with a generated guard and keeps the original body as the fallback:

```python
def top_posts(posts, k):
    if _tq_top_posts_guard(posts, k):   # certificate domain and condition B
        return posts[:k]
    ranked = sorted(posts, key=rank_key)  # original body, unchanged
    return ranked[:k]
```

```sh
tq optimize --file feed/posts.py --function top_posts             # dry run: proof, checks, optimize.patch
tq optimize --file feed/posts.py --function top_posts --apply     # commit on a new branch in a new git worktree
tq optimize --file feed/posts.py --function top_posts --in-place  # write this checkout, uncommitted
```

- **Behaviour.** Outside the certificate domain (wrong types, duplicate IDs, negative `k`, and so on), the guard returns False and the original body runs. The rewrite therefore never raises where the original did not. Inside the domain, Lean's `optimized_guarded_equivalent` gives `(if guardB then optimized else reference) = reference` in the extracted model.
- **Checks before anything is written.**
  - The rewritten text must match its own template, recognised by AST:
    - the guard helper equals the generated one;
    - the fast branch lowers to the synthesized expression;
    - the remaining body lowers to the proved reference.
  - The generated guard must agree with condition B on every small input and workload case.
  - The rewritten function must match the original's values and exceptions on those inputs and on inputs outside the domain.
  - Nothing is applied without a Lean-checked proof.
- **`--apply`.**
  - Runs `git worktree add -b tq/optimize-<function>-<root>` next to the checkout (or at `--into`), at `HEAD`.
  - Copies any uncommitted changes into the new worktree and commits them as `tq: carry over uncommitted worktree state`. It checks that the new tree's Merkle root equals the observed one, so the parent commit is exactly the proved reference.
  - Commits the single-file rewrite with `TQ-Baseline-Root`, `TQ-Candidate-Root` and `TQ-Proof-Artifacts-SHA256` trailers.
  - The user's checkout is not touched.
- **Fixed point.** A second pass over the applied tree must recognise the template and report `already_optimized`. Otherwise the run is `unknown`.
- **Speed is reported, not assumed.** On the generated workload the guarded Python function was measured at about 0.43× the original's speed (slower), because full domain validation and the condition check in Python cost more than the builtin sort. `--require-speedup` refuses to apply unless the rewrite is measured faster. The proof concerns the operation-count model only.
- **Exit codes.** 0 for `proved` (dry run), `applied` or `already_optimized`; 2 for everything else (`no_rule`, `unknown`, `proved_not_applied`).
- **Not yet covered.** `verify-change` does not lower the guarded template, so running it on the applied commit reports `unknown` for that function. Extending the Lean IR with a guarded node would let it re-prove the applied commit independently.
- **On real code.** In [an exploratory scan of 22 public repositories](../research/studies/optimize_in_the_wild/README.md), the extractor accepted none of 191,468 top-level functions. Hand-adapted versions of real Sentry and PostHog code passed end to end inside those repositories, and both rewrites were slower than the originals.

#### Verify actual code changes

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
The [saved integrated report](../research/studies/change_verification/results/verified/report.txt) and [helper-change experiment](../research/studies/change_verification/results/summary.json) include exact source snapshots and checked proof artifacts. In this fixture, full Python input validation and guarding cost more than sorting; correctness coverage is not a speed claim.

An [independent reproduction of cf7e1c4](../research/studies/change_verification/results/retest-cf7e1c4/test-summary.json) records 49 passing tests and 16 additional checks, including 1,000 randomized guard/fallback cases. Its archived artifacts, like the saved results above, retain their original hashes, except that the original checkout folder is shown as `<checkout>` and each certificate's `report.json` hash was recomputed after that edit. After running the demo with a fresh output directory, run `python research/studies/change_verification/run_additional_checks.py --output <same-output-directory> --lean /path/to/lean` to repeat the additional checks.

#### Run the shortcut-certification demo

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

#### Exact conditions: sufficient and necessary

A sufficient condition says "if it holds, the shortcut is correct". It can be far stronger than needed: whole-list
sortedness (A) is sufficient for `top-k` but fails on many inputs where the shortcut is still correct, for example
any input with `k = 0`. Since 12 Dec 2026 each report also says whether a proven condition is **exact**, meaning
it holds exactly when the shortcut equals the reference:

- `top-k`: B (`prefixSorted && prefixOutranksTail`) is exact. Lean checks `exact_condition`, built from the
  generated sufficiency theorem and the library lemma `guardB_necessary` in `tq/lean/TopK.lean`.
- `sort-prefix`: `dominates` is exact, via `dominates_necessary`.

Each proven condition in `report.json` carries `exactness`:

| Value | Meaning |
|---|---|
| `proven_exact` | Lean checked both directions. |
| `not_exact` | Sufficient, but the bounded search found an input where the shortcut is correct and the condition fails (`not_necessary_example`). |
| `sufficient_only_not_shown_exact` | Sufficient; no counterexample to necessity was found, but none was proved either. For example, `prefixSorted && dominates` is logically equivalent to B but is not claimed exact. |
| `unknown` | The proof file was not accepted. |

The necessity lemmas need no assumption about unique IDs. As with every theorem here, they concern the Lean model,
not arbitrary application code. The saved example artifacts under `research/studies/shortcut_certification/results/`
predate this change and were not regenerated.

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

Checked example artifacts are saved for [top-k](../research/studies/shortcut_certification/results/top-k/report.txt) and [sort-prefix](../research/studies/shortcut_certification/results/sort-prefix/report.txt), including the exact proof files, workloads, axiom audits, and native measurements.

Workload format:

```json
{"cases":[{"posts":[{"score":10,"id":0},{"score":8,"id":1},{"score":1,"id":2},{"score":5,"id":3}],"k":2,"group":"example"}]}
```

The default workload is a fixed-seed synthetic set with sorted, partially sorted, adversarial, random, tied, and edge cases. Its coverage is a fraction of **that workload**, not a production prevalence estimate. Native measurements include the condition check, the shortcut or reference fallback, and a common output checksum. Compilation and JSON parsing are excluded. Repetitions are warmed up, policy order rotates, and all timing rounds are retained. On macOS the matching Lean compiler uses system Clang to avoid the old bundled linker's incompatibility with newer dyld.

Proof acceptance requires the exact artifact to remain unchanged during checking and every theorem's dependency audit to use only the explicit standard allowlist: `propext`, `Quot.sound`, and `Classical.choice`. Custom axioms, `sorry`/`admit`, and trusted native decision procedures are rejected. Lean checks the stated **Lean model**; arbitrary application code is not automatically translated or certified. Benchmarking compiles those same definitions, with the compiler and runtime remaining trusted execution components.

#### Review and evaluation practices

Following [Greptile's code-review-agent guide](https://www.greptile.com/blog/how-to-build-a-code-review-agent), the demo records codebase context beyond changed lines, maps code to testable flows, retains diverse regression cases, and validates findings with execution. Deterministic search precedes proof checking, and counterexamples include reproducible inputs and outputs. Lean checking and native execution provide different validation mechanisms; no second reviewer model is invoked. Issue-tracker integrations and an arbitrary-code VM sandbox are outside this demo.

```sh
TQ_LEAN=/path/to/lean python -m pytest -q
```
