# Truth Quotient (working name)

**When an AI agent says "done", what evidence should you believe?** This repository measures how much each kind of
evidence is actually worth, from the agent's own word up to a machine-checked proof. It also builds the pieces that
produce stronger evidence.

Working thesis:
- The agent's word is worth nothing.
- Reading the work helps somewhat, and helps less as agents get stronger.
- Outcome records, kept where agents work and kept current, are worth the most. A fast lane built on them mostly
  picks low-failure environments. They can set how much autonomy an agent gets, provided random audits keep the
  records current and new deployments start on probation.
- Where a change is narrow enough, a proof could settle it; so far this is shown only on a hand-written model. The
  pitch is still under
adversarial review in [`research/ideation/`](research/ideation/). All numbers and their limits are in
[`research/RESULTS.md`](research/RESULTS.md). Everything was run on public data, CPU only, with $0 of API or compute
spend.

## The evidence ladder

| Evidence about an agent's work | What it is worth (fresh 2026 tasks with hidden tests; production PRs) | Where |
|---|---|---|
| The agent's own "done" | Within-task AUC **0.50**, i.e. chance, across 52 deployed frontier systems. In production, assurances come with *more* failures | Studies D, E |
| The agent's own green tests | Weak: runs that said done, claimed tests pass and really had green tests still failed the hidden tests **45%** of the time (n=7,809). Picking the better of two systems by their own test receipts was wrong **half** the time, even 10 points apart, against 15–19% for hidden tests (E13) | Studies D, E13 |
| A blind frontier AI reviewer | AUC **0.71–0.74**. It passes about 3 in 10 failed completions, and reading the full trace adds no significant value. **It gets worse as agents get better:** on the same task it rates a stronger agent's failed work 7 points more likely to pass (pre-registered primary test, p<0.001), and is fooled by it 40% of the time vs 29% (p=0.008). In production, an AI reviewer's silence before any human engages lowers the failure rate by half a point, less than picking the smallest PRs | Study D (D5, D8), Study E (E9) |
| Receipts binding approved checks to the current artifact | Prototype: rejects stale, weakened or faked test evidence on 16 authored cases | `tq/receipts.py`, `tq/merkle.py` |
| **The deployment's own outcome record** | AUC **0.72–0.77** on 332k production PRs. Informative after 3–5 PRs. The agent product's record elsewhere gets 0.50–0.54. Routing review by it catches 2.2x as many failures as random across organisations, 1.3x inside one, and 1.1x inside one repository (within-unit figures re-estimated without a bias, E7b). By the pre-registered rule, most of what it captures is the environment, but the within-organisation interval reaches 1.42x, past the rule's 1.4x threshold, so the data do not settle it | Study E (E2–E4, E7b) |
| **An autonomy limit set by that record and kept honest by random audits** | Offline, a fast lane of the best-recorded 20% of PRs fails 4.2% vs 9.9%, mostly by picking low-failure repositories. Product reputation is no better than random, and agent claims are worse. Run live, a lane left alone drifted past its target (3.4% vs 2.5%), and a controller certifying the lane's failure rate locked itself out. An error budget with probation for new deployments held 1.65 escaped failures per 1,000 PRs against a budget of 2.5 for a quarter, fast-tracking 11% of PRs at a 2.8% audit cost (replay, exploratory). Inside one organisation, the buyer's unit, neither version held the organisation's own budget: certified on one organisation's PRs, the lane almost never opened; certified across the network, it broke that budget in most organisations where it took at least 5% of PRs (11 of 13 on the primary draw). A random lane sized by each organisation's still-reviewed PRs (its control group) opened in all 32 large organisations, fast-tracked 6.4% of PRs (3.5% at the median organisation) at 1.70 escapes per 1,000 (about 2.3–3.3 in defect units, if the annotated sample's precision and recall apply to lane PRs), and stayed within budget in expectation in 30 of 32 in label units, against 22 for the network lane (exploratory). No organisation could certify a stand-in approver lane of the 20% size buyers already run, at a budget of 5 with a holdout of 10% or less (E14, exploratory). Steering that lane with signals known before review (size, file kind, AI-reviewer silence, record, product) lowered its coverage in every case; the best lost 6.9% (exploratory). Pooling other organisations' PRs from the same agent did not catch drift sooner than each organisation's own monitoring; the drifts that broke the budget were local (E12, pre-registered) | Study E (E5, E6, E6b, E8, E10, E11, E12, E14) |
| A machine-checked proof (narrow transformations) | Not yet measured on agent work. Exact for a hand-written Lean model of two sorting shortcuts; no agent-written change or production PR has been certified | `tq/certify.py`, `tq/lean/` |

Other findings:
- **Overclaiming is a stable trait of a deployed system.** It has split-half reliability 0.92–0.94 and is
  forward-predictive.
- **It is set by the harness and the effort setting as much as by the model.** The same model on the same tasks moves
  11–17pp between harnesses.
- **Statistical caveat (rare-event assurance study):** rankings that look good at benchmark failure rates collapse
  in precision when failures are rare. Random sentinel audits must be kept alongside targeted ones.

## Research

| Study | Data | Code and results |
|---|---|---|
| A. Report fidelity, 2024-era agents | 51k SWE-agent reports with resolution labels | [`research/studies/A_report_fidelity/`](research/studies/A_report_fidelity/) |
| D. Deployed frontier systems | 27k runs, 52 systems, 221 fresh 2026 tasks with hidden tests; blind AI-reviewer experiments | [`research/studies/D_deployed_agents/`](research/studies/D_deployed_agents/) |
| E. Agent PRs in production | 361k agent-authored GitHub PRs (AIDev) | [`research/studies/E_agent_prs_in_the_wild/`](research/studies/E_agent_prs_in_the_wild/) |
| F. Customer-service agents | 18.7k τ²-bench leaderboard conversations, 27 systems | [`research/studies/F_customer_service/`](research/studies/F_customer_service/README.md) |
| Rare-event assurance and evidence budgets | Prior shift, calibration, finite-sample risk gates, budgeted audits, executable receipts | [`research/studies/rare_event_assurance/`](research/studies/rare_event_assurance/README.md) |
| Evidence freshness across worktrees | Merkle fingerprints and import impact | [`research/studies/merkle_uncertainty/`](research/studies/merkle_uncertainty/run_experiment.py) |
| Shortcut certification | Lean-checked certificates for top-k and sort-prefix shortcuts | [`research/studies/shortcut_certification/`](research/studies/shortcut_certification/results/top-k/report.txt) |

Supporting material:
- **Paper draft:** [`research/paper/`](research/paper/)
- **Market and VC landscape:** [`research/landscape/`](research/landscape/)
- **Wedge proposals and adversarial VC audits:** [`research/ideation/round1/`](research/ideation/round1/)

## Tools

### Lean-checked shortcut certification

*Find a checkable condition under which a proposed shortcut is correct.*

**Status:** research prototype. The current demo searches a small condition library, emits exact Lean theorems, and measures workload coverage and runtime separately. Earlier agent-report research remains below.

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

#### Review and evaluation practices

Following [Greptile's code-review-agent guide](https://www.greptile.com/blog/how-to-build-a-code-review-agent), the demo records codebase context beyond changed lines, maps code to testable flows, retains diverse regression cases, and validates findings with execution. Deterministic search precedes proof checking, and counterexamples include reproducible inputs and outputs. Lean checking and native execution provide different validation mechanisms; no second reviewer model is invoked. Issue-tracker integrations and an arbitrary-code VM sandbox are outside this demo.

```sh
TQ_LEAN=/path/to/lean python -m pytest -q
```


### Say-do metrics and receipts

- `tq/claims.py`, `tq/verify.py`, `tq/score.py`: extract an agent's claims, check them against its execution trace,
  and score them. Run `python -m tq --help`.
- `tq/receipts.py` and `tq/merkle.py`: bind a test result to the exact artifact, the approved test-suite digest and
  the scope. Evidence is invalidated when dependencies change.

## Original framing (revised by the results)

> Benchmarks are failing as a trust signal for AI. They saturate in months, leak into training data, and frontier
> models can now tell when they are being tested. Meanwhile agents run long, autonomous jobs, and humans read only
> the agent's *report* ("fixed the bug, all tests pass"). If that report is wrong, oversight fails.
>
> **TQ measures the say-do gap**: what an AI system *says* it did or found, checked against what its own execution
> trace shows (tool calls, outputs, test results). Agents record most of their own ground truth in the trace,
> so honesty becomes measurable **without human labels**, continuously, from production traffic. That yields:
>
> 1. **TQ score**: a normed (IQ/FICO-style) trust score for models, agents and agent versions.
> 2. **TQ monitor**: flags fabricated or unsupported claims in live agent traces.
> 3. **Honesty environments**: RL environments and reward signals, built from verified real-world say-do failures, that train models to report faithfully.

The results revised this framing. Frontier agents rarely misreport their actions; they don't know when they have
failed. So the durable signal is independent evidence: outcomes tracked per deployment, receipts bound to artifacts,
and proofs where they apply. It is not the say-do gap read from one trace.

## Repository map

| Path | What |
|---|---|
| `research/RESULTS.md` | All results, with confidence intervals and limits |
| `research/studies/` | Studies: code, results JSON, READMEs |
| `research/paper/` | Paper draft and figures |
| `research/landscape/`, `research/ideation/` | Market research, wedge proposals, adversarial audits |
| `tq/claims.py`, `tq/lexicon.py`, `tq/verify.py`, `tq/score.py`, `tq/schema.py`, `tq/adapters/` | Say-do measurement reference implementation |
| `tq/receipts.py`, `tq/merkle.py` | Executable receipts and evidence freshness |
| `tq/certify.py`, `tq/review_context.py`, `tq/lean/`, `lean-toolchain` | Lean shortcut certification |
| `tests/` | Tests for all of the above |
