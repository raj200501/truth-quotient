# Incumbent audit: Lean-checked shortcut certification (`friend_shortcut_certification.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Incumbent lens, 2026-12-09.*
- *Both `Proof.lean` files regenerate byte-identically, with SHA-256s matching `report.json`.*
- *The search covers 14,685 cases.*
- *13 tests pass; the kernel test is skipped because Lean is not installed here.*
- *The AIDev counts and the CPython timings are mine.*

*Framing attacked: a check on agent `perf`/`refactor` PRs that returns PROVEN-under-guard, REFUTED or UNKNOWN.*

## 1. Verdict
**PASS.** All five of my seats can ship this within two quarters. GitHub and DeepMind already run bigger versions on real code. Neutral certifier, the one role we cannot hold, belongs to better-funded verifiers (Harmonic, Theorem).

## 2. Scores
- **Wedge 2.** No buyer, no price. `perf:` titles are 0.63% of 361,296 AIDev agent PRs, and 44 perf-titled PRs (0.012%) mention sorting or top-k.
- **Moat 2.** A 192-line lemma file and four predicates, which my agents regenerate. No customer-code certificates exist to compound.
- **Novelty 2.** Lean Squad, AlphaProof Code, Qodo's verification stack, Harmonic Aristotle (C/Verilog from October 27, Rust from November 16) and Theorem ($6M, Khosla) already ship. Only guard-plus-fallback is new.
- **Evidence 3.** The proofs are real. But there is no agent or customer code, the workload is built to pass, and the baseline is a non-adaptive `List.mergeSort`.
- **Founder fit 3.** Real Lean skill, but $0 and no code front-end, against a five-person DeepMind team that produced 6M+ lines of Lean in four weeks.
- **Fundability 2.** A sorting lemma beside GitHub's and DeepMind's demos; fundable only inside the outcome-record thesis.

## 3. Fatal flaws
1. **My seats already ship the pipeline, with distribution.**
   - Lean Squad (`githubnext/agentics`: "Progressively apply Lean 4 formal verification to your codebase") picks targets, writes specs and translates code (Rust via Aeneas). It proves, files counterexample bugs and rates model-code correspondence.
   - AlphaProof Code verified libsignal in Lean (November 10, 2026).
   - Qodo's verification stack (November 16, 2026) pairs formal checks with review: "Runtime guards restricted inputs to bounded integers, matching the proof's mathematical-number assumptions."
2. **It certifies a re-implementation, and an uncertified one-liner beats it.**
   - The theorems concern `TruthQuotient.Post`, and application code is "not automatically translated or certified."
   - I timed the same n=4096 cases in CPython 3.13:
     - The guarded shortcut runs 1.23x.
     - `heapq.nsmallest` runs 2.18x and wins all five groups.
     - On random inputs, the guard costs 14%.
   - My reviewer would just suggest `heapq`.
3. **It misses the failures the founders measured.**
   - Perf-titled agent PRs fail at 12.1% given feedback, vs 10.9% overall.
   - D1's 44.6% green-but-failing runs (n=7,809) are issue fixes that must change behaviour, so there is no reference to prove against.

## 4. Fixable flaws
- **The checker would fail my RL team's first reward-hacking audit.**
  - The blacklist misses `debug.skipKernelTC`, `addDecl (.axiomDecl …)`, `implemented_by` and `extern`.
  - The axiom audit takes the first regex match in the checked file's own stdout, so a printed fake "depends on axioms: [propext]" line wins.
  - The `declaration uses 'sorry'` pattern never matches Lean's warning line.
  - The Lean binary hash is never compared.
  - *Fix:* `comparator --paranoid` with a trusted challenge file.
- **Baseline.** *Fix:* benchmark against `heapq` in the buyer's language, by guard acceptance rate, with CIs.
- **Workload.** *Fix:* replay a real request log; drop the 21 empty lists.
- **Planner.** `plan_proof` branches on the shortcut's name. *Fix:* freeze it; report yield on unanticipated families.
- **Customer code.** *Fix:* Rust via Aeneas, with the pre-PR function as reference.

## 5. Overclaims
- **README ladder, proof row "Exact".** It sits under "fresh 2026 tasks with hidden tests; production PRs". 0 tasks or PRs were certified, and RESULTS.md has no entry.
- **"Where a change is narrow enough, a proof settles it."** No repository change was settled.
- **"B … 60/105 satisfy the condition", labelled "Held-out".**
  - 21 cases are empty lists.
  - Non-empty: B 39/84, A 22/84. Random with n≥8: 0/16.
  - Nothing was fit, so "held-out" tests nothing.
- **"n=4096: … B 1.641x" (top-k) and "D 2.123x" (sort-prefix).** Accepted cases run 15.9x (8/20) and 13.8x (12/20); rejected cases run 0.99x.
- **"n=3: … D 4.555x".** One case.
- **"…random, tied, and edge cases".** No tied group; ties are incidental, plus one edge case.
- **"There is no dedicated second-shortcut proof."** `dominates` and `dominates_facts` serve only it: for top-k, D equals B (60/105 each).
- **"maps code to testable flows".** `FLOWS` is hard-coded.

## 6. What would change my mind
Run the frozen pipeline and Lean Squad on 100 random merged AIDev agent PRs titled `perf:` or `refactor:` (Rust or Python). Threshold:
- at least 25 PROVEN or REFUTED, hash-bound to the merged bytes;
- at least 10 PROVEN under a guard where Lean Squad stays UNKNOWN or REFUTED;
- 0 false PROVEN on 200 seeded mutants;
- median 10 minutes or less per PR.

## 7. Steal
- **Three-valued verdicts as agent-PR policy.** An uncertified "faster" or "equivalent" is UNKNOWN.
- **Guard plus fallback** as the deployable form of a partial proof.
- **Small-input falsification** that emits kernel-checked counterexamples as failing tests.

All three go into Lean Squad within a quarter.

## 8. Copy plans

| Incumbent | Copy or blunt (6–12 months) | Trivial | Hard | Startup must |
|---|---|---|---|---|
| **GitHub / Microsoft** | Lean Squad becomes an Agent HQ check on agent `perf` PRs, with the pre-PR function as reference; PROVEN satisfies a ruleset | Every PR, Actions, agents, CodeQL | Copilot grades its own work; false-PROVEN liability; no GitLab | Cover every forge and agent; publish false-PROVEN rates |
| **Frontier lab** | A kernel-checked evaluator in AlphaEvolve (GA July 2026), which already scores candidates against user-written evaluators; RL mass-produces guard tasks | Lean at scale, compute | Self-grading; no customer code; this grader is gameable | Never sell tasks or graders to labs |
| **CodeRabbit / Greptile / Graphite / Qodo** | PROVEN as an auto-approval criterion, OEM'ing Aristotle or Theorem. Qodo's auto-approval (beta since November 18) re-checks each commit. Or just suggest `heapq` | Apps on every forge | No prover; minute-level latency; they approve; Graphite joined Cursor, a producer | Be the OEM prover: 10 minutes or less, 0 false PROVEN |
| **Faros / LinearB / Jellyfish / DX** | Ingest any prover's check runs; chart certified vs uncertified reverts; gitStream "approve if PROVEN"; DX is Atlassian's | Revert history, budget | No execution; their charts expose a ~1% slice | Emit standard check runs |
| **Braintrust / Arize (Dynatrace) / Judgment** | Three-valued proof scorer; Judgment flags uncertified "equivalent" claims; Dynatrace monitors guard acceptance | Scorers, telemetry | No Lean or merge path | Never pitch as evals |

**Single best defense: become the independent certificate authority for behaviour-preserving agent changes.**
- Issue conditional certificates (guard plus fallback) that anyone can re-check with `comparator`.
- Bind them to the merged bytes via `tq/receipts.py`, across every forge and agent.
- Sell them as the zero-audit tier of the outcome-record lane. E6's lane held 2.35% only at 6.4% coverage, and a certificate does not drift.

Every seat above produces or approves what it would certify. Harmonic and Theorem do neither, so the defense fails against them. Hence PASS.

```json
{"path": "research/ideation/round1/audits/friend_shortcut_certification__incumbent.md", "verdict": "PASS", "scores": {"wedge": 2, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 3, "fundability": 2}, "fatal_flaws": ["Incumbents already ship the pipeline with distribution: GitHub Next's Lean Squad (targets, specs, code translation, proofs, counterexample bug issues, correspondence ratings, Aeneas for Rust), DeepMind's AlphaProof Code (libsignal in Lean, Nov 10 2026) and Qodo's verification stack (Nov 16 2026: formal checks plus runtime guards matching proof assumptions)", "It certifies a hand-written Lean re-implementation, not customer code, and an uncertified one-liner beats it: on the same n=4096 cases in CPython 3.13 the guarded shortcut runs 1.23x and heapq.nsmallest 2.18x, winning all five groups; the guard costs 14% on random inputs", "It misses the founders' failure mass: perf: titles are 0.63% of 361,296 AIDev agent PRs and 44 perf-titled PRs (0.012%) mention sorting or top-k; perf-titled PRs fail at 12.1% vs 10.9% given feedback; D1's 44.6% green-but-failing runs are behaviour-changing fixes with no reference"], "top_fix": "Drop the sort demo and issue conditional certificates on real agent perf/refactor PRs (Rust via Aeneas, pre-PR function as reference), checked with comparator --paranoid, hash-bound to merged bytes, benchmarked against heapq/partial sort, and reported head-to-head against Lean Squad", "mind_changer": "Frozen pipeline and Lean Squad on 100 random merged AIDev agent perf:/refactor: PRs (Rust or Python): at least 25 PROVEN or REFUTED and hash-bound, at least 10 PROVEN-under-guard where Lean Squad stays UNKNOWN or REFUTED, 0 false PROVEN on 200 seeded mutants, median 10 minutes or less per PR", "steal": "Three-valued verdicts as agent-PR policy (an uncertified 'faster' or 'equivalent' claim is UNKNOWN), guard plus fallback as the deployable form of a partial proof, and small-input falsification emitting kernel-checked counterexamples as failing tests, all added to Lean Squad", "overclaims": ["README ladder proof row 'Exact' sits under 'fresh 2026 tasks with hidden tests; production PRs': 0 certified; RESULTS.md has no entry", "'Where a change is narrow enough, a proof settles it': no repository change settled", "'B 60/105 satisfy the condition' as held-out coverage: 21 empty lists; non-empty B 39/84, A 22/84; random n>=8 0/16; nothing fit", "'n=4096: B 1.641x' and 'D 2.123x': accepted cases 15.9x (8/20) and 13.8x (12/20), rejected 0.99x", "'n=3: D 4.555x' is one case", "'tied' cases: no tied group; ties are incidental plus one edge case", "'no dedicated second-shortcut proof': dominates and dominates_facts serve only it (for top-k, D equals B, 60/105 each)", "'maps code to testable flows': FLOWS is a hard-coded dict"], "summary": "PASS. A rigorous Lean demo of two founder-written sort/take shortcuts over a hand-written model. GitHub (Lean Squad), DeepMind (AlphaProof Code, AlphaEvolve) and Qodo already ship larger versions with distribution; heapq beats the certified shortcut in CPython; the slice is under 1% of agent PRs. The only defensible role, an independent re-checkable certificate authority tied to the outcome-record lane, is contested by Harmonic and Theorem."}
```
