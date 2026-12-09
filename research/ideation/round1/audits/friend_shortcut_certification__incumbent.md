# Incumbent audit: Lean-checked shortcut certification (`friend_shortcut_certification.md`)

*Incumbent lens, 2026-12-09.*
- *I ran read-only checks. Both `Proof.lean` files regenerate byte-identically, and their SHA-256s match `report.json`. The search covers 14,685 cases.*
- *13 tests pass. The kernel test skips because Lean is not installed here, so the proofs rest on the shipped logs and the DD and buyer reruns.*
- *The AIDev counts and the CPython 3.13 timings are my own.*
- *The search budget was spent, so vendor facts come from pages I fetched directly.*

*The framing I attack is the strongest one available: a check on agent `perf` and `refactor` PRs. It returns one of three verdicts: PROVEN under a guard (shipping the guard and a fallback), REFUTED with a counterexample, or UNKNOWN. It is sold to platform teams or OEM'd by review vendors.*

## 1. Verdict
**PASS.** My five seats can each ship this within two quarters, and GitHub and DeepMind already run bigger versions on real code. The one role we cannot credibly hold is the neutral certifier, and better-funded verifiers already hold it (Harmonic, Theorem).

## 2. Scores
- **Wedge 2.** There is no buyer or price.
  - `perf:` titles are 2,269 of 361,296 AIDev agent PRs (0.63%). Only 44 perf PRs (0.012%) touch sorting or top-k.
  - The shipped shortcut loses to `heapq`.
- **Moat 2.** The asset is a 192-line lemma file and four predicates, which my agents can regenerate. Only certificates bound to customer code could compound, and none exist.
- **Novelty 2.** Others already ship this:
  - GitHub Next's Lean Squad;
  - DeepMind's AlphaProof Code;
  - Qodo's verification stack;
  - Harmonic Aristotle (C and Verilog on October 27, Rust on November 16);
  - Theorem ($6M, Khosla).

  Guard plus fallback is the only new idea.
- **Evidence 3.** The proofs are real. But no agent was involved and no customer code went in. The workload was built to pass, and the baseline is a non-adaptive `List.mergeSort`.
- **Founder fit 3.** Real Lean skill and trust discipline. But they have $0 and no code front-end, against DeepMind's five-person team that wrote 6M+ lines of Lean in four weeks.
- **Fundability 2.** A sorting lemma next to GitHub's and DeepMind's demos. It is fundable only as a feature of the outcome-record thesis.

## 3. Fatal flaws
1. **My seats already ship the pipeline, with distribution.**
   - Lean Squad (`githubnext/agentics`: "Progressively apply Lean 4 formal verification to your codebase") picks targets, writes specs and translates code. It attempts proofs, files counterexample bugs and rates model-to-code correspondence. Rust gets real translation through Aeneas.
   - AlphaProof Code verified libsignal in Lean (November 10, 2026).
   - Qodo's verification stack (November 16, 2026) pairs formal checks with review. Its write-up says: "Runtime guards restricted inputs to bounded integers, matching the proof's mathematical-number assumptions."
2. **It certifies a re-implementation, and an uncertified one-liner beats it.**
   - The theorems concern `TruthQuotient.Post`. Application code is "not automatically translated or certified."
   - I timed the same n=4096 cases in CPython 3.13:
     - The guarded shortcut runs 1.23x, while `heapq.nsmallest` runs 2.18x and wins all five groups.
     - On random inputs the guard costs 14% (0.86x).
   - My AI reviewer would suggest `heapq`, and no proof is needed.
3. **It misses the founders' failure mass.**
   - Perf-titled agent PRs fail at 12.1% given feedback, against 10.9% overall.
   - D1's 44.6% green-but-failing runs (n=7,809) are behaviour-changing fixes. They have no reference to prove equivalence against.

## 4. Fixable flaws
- **The checker would fail my RL team's first reward-hacking audit.**
  - The blacklist misses `debug.skipKernelTC`, `addDecl (.axiomDecl …)`, `implemented_by` and `sorryAx`.
  - The axiom audit takes the first regex match in the checked file's own stdout, so a printed fake "depends on axioms: [propext]" line shadows the real one.
  - The `declaration uses 'sorry'` pattern can never match.
  - The Lean binary hash is recorded but never compared.
  - *Fix:* use `comparator --paranoid` with a trusted challenge file.
- **Baseline.** Fix: measure the speedup against `heapq` in the buyer's language as a function of the guard's acceptance rate, with CIs.
- **Workload.** Fix: replay a real request log, and drop the 21 empty lists.
- **Planner.** `plan_proof` branches on the shortcut's name. Fix: freeze it, and report the yield on families nobody anticipated.
- **No code path.** Fix: Rust via Aeneas, with the pre-PR function as the reference.

## 5. Overclaims
- **README ladder, proof row: "Exact".** It sits under "fresh 2026 tasks with hidden tests; production PRs", but 0 tasks or PRs were certified. RESULTS.md has no entry for this work.
- **"Where a change is narrow enough, a proof settles it."** No repository change has been settled.
- **"B … 60/105 satisfy the condition", reported as "Held-out" coverage.**
  - 21 of the 105 cases are empty lists. On non-empty cases B passes 39/84 and A 22/84, and random cases with n≥8 pass 0/16.
  - Nothing was fit, so "held-out" tests nothing.
- **"n=4096: … B 1.641x" (top-k) and "D 2.123x" (sort-prefix).** These are workload mixes. Accepted cases run 15.9x (8/20) and 13.8x (12/20); rejected cases run 0.99x.
- **"n=3: … D 4.555x".** This is one case.
- **"…random, tied, and edge cases".** No tied group exists.
- **"There is no dedicated second-shortcut proof."** `dominates` and `dominates_facts` were added for it.
- **"maps code to testable flows".** `FLOWS` is a hard-coded dict.

## 6. What would change my mind
Freeze the pipeline. Run it, and Lean Squad beside it, on 100 random merged AIDev agent PRs titled `perf:` or `refactor:` (Rust or Python). I change my mind if all of these hold:
- at least 25 end PROVEN or REFUTED, hash-bound to the merged bytes;
- at least 10 are PROVEN under a guard where Lean Squad stays UNKNOWN or REFUTED;
- 0 false PROVEN on 200 seeded mutants;
- the median run takes no more than 10 minutes per PR.

## 7. Steal
- **Three-valued verdicts as agent-PR policy.** An agent's "faster" or "equivalent" claim without a checkable artifact counts as UNKNOWN.
- **Guard plus fallback** as the deployable form of a partial proof.
- **Small-input falsification** that emits kernel-checked counterexamples as failing tests.

All three go into Lean Squad within a quarter.

## 8. Copy plans

| Incumbent | Copy or blunt (6–12 months) | Trivial | Hard | Startup must |
|---|---|---|---|---|
| **GitHub / Microsoft** | Lean Squad becomes an Agent HQ check on agent `perf` PRs, with the pre-PR function as the reference. PROVEN satisfies a ruleset, and Copilot review proposes the guard | Every PR, Actions compute, the agents, CodeQL targeting, Z3 and Lean staff | Copilot is the producer, so it grades its own work. Liability for a false PROVEN. No GitLab. UNKNOWN slows merges | Cover every forge and agent; publish false-PROVEN rates |
| **Frontier lab** | Add a kernel-checked evaluator to AlphaEvolve, which is GA as of July 2026 and already scores candidates against user-defined evaluators. Ship a Codex or Claude Code skill. RL turns the template into millions of guard tasks | Lean at scale, compute, task generation | Self-grading. Customer code stays with the customer. I would not buy this grader: it is gameable | Never sell tasks or graders to labs |
| **CodeRabbit / Greptile / Graphite / Qodo** | Add "formal check PROVEN" to auto-approval. Qodo's workflows are in beta since November 18 and re-check every commit. OEM Aristotle or Theorem, or blunt it by suggesting `heapq` | Apps on every forge, approval UX, OEM deals | No prover. Reviews must land in minutes. They are the approver. Graphite is Cursor's (December 2025), a producer | Be the OEM prover: ≤10 min, 0 false PROVEN |
| **Faros / LinearB / Jellyfish / DX** | Ingest any prover's check runs and chart reverts of certified vs uncertified PRs. Add a gitStream rule: "approve if PROVEN". DX is Atlassian's | Revert history, VP Eng budget | No execution. Their charts expose a ~1% slice | Emit standard check runs |
| **Braintrust / Arize (Dynatrace) / Judgment** | A three-valued proof-scorer template. Judgment flags uncertified "equivalent" claims. Dynatrace (Arize deal, August 2026) monitors guard acceptance | Scorers, runtime telemetry | No Lean. No position in the merge path. Their buyers build LLM apps | Never pitch as evals |

**Single best defense: become the independent certificate authority for behaviour-preserving agent changes.**
- Issue conditional certificates (guard plus fallback) that anyone can re-check with `comparator`.
- Bind them to the merged bytes with `tq/receipts.py`, across every forge and agent vendor.
- Sell them as the zero-audit tier of the founders' outcome-record lane. E6's lane held 2.35% only by shrinking to 6.4% coverage, while a certificate does not drift.

Every seat above produces or approves the code it would be certifying. Harmonic and Theorem do not, so this defense fails against them, hence the PASS.

```json
{"path": "/home/user/truth-quotient/research/ideation/round1/audits/friend_shortcut_certification__incumbent.md", "verdict": "PASS", "scores": {"wedge": 2, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 3, "fundability": 2}, "fatal_flaws": ["Incumbents already ship the pipeline with distribution: GitHub Next's Lean Squad (targets, specs, code translation, proofs, counterexample bug issues, correspondence ratings, Aeneas for Rust), DeepMind's AlphaProof Code (libsignal in Lean, Nov 10 2026) and Qodo's verification stack (Nov 16 2026: formal checks plus runtime guards matching proof assumptions)", "It certifies a hand-written Lean re-implementation, not customer code, and an uncertified one-liner beats it: on the same n=4096 cases in CPython 3.13 the guarded shortcut runs 1.23x and heapq.nsmallest 2.18x, winning all five groups; the guard costs 14% on random inputs", "It misses the founders' failure mass: perf: titles are 0.63% of 361,296 AIDev agent PRs and 44 (0.012%) touch sorting or top-k; perf-titled PRs fail at 12.1% vs 10.9% given feedback; D1's 44.6% green-but-failing runs are behaviour-changing fixes with no reference"], "top_fix": "Drop the sort demo and issue conditional certificates on real agent perf/refactor PRs (Rust via Aeneas, pre-PR function as reference), checked with comparator --paranoid, hash-bound to merged bytes, benchmarked against heapq/partial sort, and reported head-to-head against Lean Squad", "mind_changer": "Frozen pipeline and Lean Squad on 100 random merged AIDev agent perf:/refactor: PRs (Rust or Python): at least 25 PROVEN or REFUTED and hash-bound, at least 10 PROVEN-under-guard where Lean Squad stays UNKNOWN or REFUTED, 0 false PROVEN on 200 seeded mutants, median 10 minutes or less per PR", "steal": "Three-valued verdicts as agent-PR policy (an uncertified 'faster' or 'equivalent' claim is UNKNOWN), guard plus fallback as the deployable form of a partial proof, and small-input falsification emitting kernel-checked counterexamples as failing tests, all added to Lean Squad", "overclaims": ["README ladder proof row 'Exact' sits under 'fresh 2026 tasks with hidden tests; production PRs': 0 certified; RESULTS.md has no entry", "'Where a change is narrow enough, a proof settles it': no repository change settled", "'B 60/105 satisfy the condition' as held-out coverage: 21 empty lists; non-empty B 39/84, A 22/84; random n>=8 0/16; nothing fit", "'n=4096: B 1.641x' and 'D 2.123x': accepted cases 15.9x (8/20) and 13.8x (12/20), rejected 0.99x", "'n=3: D 4.555x' is one case", "'tied' cases: no tied group", "'no dedicated second-shortcut proof': dominates and dominates_facts were added for it", "'maps code to testable flows': FLOWS is a hard-coded dict"], "summary": "PASS. A rigorous Lean demo of two founder-written sort/take shortcuts over a hand-written model. GitHub (Lean Squad), DeepMind (AlphaProof Code, AlphaEvolve) and Qodo already ship larger versions with distribution; heapq beats the certified shortcut in CPython; the slice is under 1% of agent PRs. The only defensible role, an independent re-checkable certificate authority tied to the outcome-record lane, is contested by Harmonic and Theorem."}
```
