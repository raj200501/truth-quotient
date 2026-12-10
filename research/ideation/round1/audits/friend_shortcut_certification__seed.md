# Seed audit: Lean-checked shortcut certification (co-founder track, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Sources: README top, `tq/certify.py`, `tq/lean/`, tests, results folders, RESULTS.md, landscape 00/06/11/12. "Recomputed" marks my read-only checks: the search reproduces (14,685 cases) and 12 tests pass. Lean isn't installed here, so the proofs rest on the shipped logs. Web facts fetched 2026-12-09.*

## 0. The buyer I am judging
No framing exists, so I supply the strongest. The Lean model ranks by descending integer score, then ascending unique ID: price-time priority. The natural buyer is therefore an order-book venue's matching-engine team (on-chain CLOB, prediction market, crypto exchange). It would pay from its audit budget for "this agent-written optimization is equivalent under this guard", or "here is the order sequence that breaks it". Whether agents touch matching code there is unverified.

## 1. Verdict
**PASS.** Careful verification of a toy with two shortcuts. No customer code can go in, the method dates from 2017, and verified AI code is this market's best-funded corner.

## 2. Scores
- **Wedge 2.** Only sorting and prefixes of integer lists. In AIDev (recomputed from title keywords), 7,707 of 361,296 agent PRs (2.1%) mention performance; only 53 also mention sorting, ranking, top-k or feeds.
- **Moat 2.** The compounding asset would be a lemma library, a public good. &Truth will open-source its foundations; Axiom's and Harmonic's provers make such lemmas cheap.
- **Novelty 2.** Precondition search by counterexample, then verification, is [Alive-Infer](https://arxiv.org/abs/1611.05980) (PLDI 2017). Equivalence checking for LLM-optimized kernels is [Volta](https://arxiv.org/abs/2511.12638). The funded competitors:
  - [Axiom](https://siliconangle.com/2026/03/12/verifiable-ai-startup-axiom-raises-200m-prove-ai-generated-code-safe-use/): $64M seed, then $200M at $1.6B.
  - [&Truth](https://unite.ai/and-truth-raises-70m-seed-to-build-universal-verification-machine-for-code): $70M seed in October 2026, built on Lean.
  - [Theorem](https://venturebeat.com/security/theorem-wants-to-stop-ai-written-bugs-before-they-ship-and-just-raised-usd6m): $6M from Khosla and YC. Its case study is a 100x performance rewrite checked by an equivalence harness.

  Shipping now, not in 12 months.
- **Evidence 3.** The narrow claims hold: counterexamples are kernel-checked, and "unknown" is never promoted. What a buyer needs is absent: no agent-written change, no production code, a workload built to pass.
- **Founder fit 3.** Real Lean skill and honest scoping. But formal-methods services sell on reputation, against &Truth's Barrett and Sergey and Theorem's Gross. At $0, each certificate costs hand-modelling hours.
- **Fundability 2.** Q1 2027 partners will set this beside Axiom's and &Truth's rounds and see a sorting lemma. Khosla (Theorem) and Menlo (Axiom) already back this.

## 3. Fatal flaws
1. **Nothing a customer owns goes in.** Lean checks a hand-written `List Post` model. The README concedes that "arbitrary application code is not automatically translated or certified." The four guard predicates were written for this problem, and the "planner" is a three-branch `if` on their names. Every engagement is bespoke modelling, at consulting margins.
2. **It misses the failure the founders measured.** D1's 44.6% green-but-failing runs (n=7,809) are issue fixes graded by tests the old code fails. A correct fix is therefore not equivalent to the old code. Equivalence fits only behaviour-preserving changes: performance or refactor titles are 5.7% of AIDev agent PRs (recomputed).
3. **Out-funded in general, out-credentialed in the niche.** Axiom, &Truth, Theorem and Harmonic cover verified AI code. Certora, Runtime Verification, Veridise and [Sequent](https://thenextweb.com/news/sequent-2-2m-formal-verification-ai) (Curve pays) own the DeFi auditor brand.

## 4. Fixable flaws
- **The workload is constructed.** 21 of 105 cases are empty lists, and two of five generated groups are built to pass guard B. B fires on 0 of 16 non-empty random inputs (recomputed). Fix: replay recorded order flow; report acceptance excluding n=0 and k≥n.
- **The baseline is wrong.** It is a full `List.mergeSort`. Fix: beat a heap or partial sort, which runs in O(n log k) and needs no certificate.
- **Lean is not production.** Fix: differential-test the partner's Rust or C++ against the compiled Lean reference via `semantics_crosscheck`, and route proof obligations to an off-the-shelf prover.
- **Timing.** One Mac, five rounds, single-case buckets (n=2, n=3) shown as speedups. Fix: drop them; add confidence intervals.
- **Top fix.** Certify or break one real agent-written optimization of a public order-book hot path, on recorded flow, against a partial-sort baseline.

## 5. Overclaims
1. Under the README ladder's column "What it is worth (fresh 2026 tasks with hidden tests; production PRs)", the proof row says "Exact, for the stated Lean model". No agent task or production PR was certified, and RESULTS.md has no entry for this work: the evidence is two founder-written shortcuts.
2. "Where a change is narrow enough, a proof settles it." No repository change has been settled, only the Lean model.
3. "B (prefixSorted_and_prefixOutranksTail): 60/105 satisfy the condition", reported as held-out coverage. Excluding trivial cases it is 37/82, all from built-to-pass groups or k=1. On non-empty random inputs it is 0/16.
4. "n=4096: A 1.150x; B 1.641x; D 1.591x" mixes input types (recomputed). B runs about 21x on built-to-pass sorted-prefix inputs and 0.97–1.00x on random, bad-tail and unsorted-prefix inputs. "n=3: … D 4.555x" is a single case.
5. "Find a checkable condition…" and "The same rewrite planner derives this second certificate". The search picks among 16 candidates built from 4 founder-written predicates. The second plan is the first minus its last step, as the unit test asserts.

## 6. What would change my mind
Certify or refute 50 random merged AIDev agent PRs titled "perf:" (1,476 exist; recomputed) with an off-the-shelf prover. Continue only if both hold:
- **at least 15 of 50** end proven, or refuted by a kernel-checked counterexample, at 4 engineer-hours or less each;
- **at least 3 of 50** are refuted: merged agent optimizations that changed behaviour yet passed their own tests.

## 7. What I would steal
- **The three-valued verdict:** proven, refuted with a reproducible counterexample, or unknown, under an axiom allowlist and a hash-pinned artifact. The right semantics for every receipt in the main thesis.
- **The guarded fast path:** a certificate, a runtime guard and a fallback, as the deterministic top tier of Afterdone's fast lane. It cannot drift. E6's re-certified track-record lane held 2.35% only by shrinking to 6.4% coverage.

## 8. First offer and first 10 accounts
**Offer** (my price estimate): "Optimization Equivalence Audit, $15,000 fixed, 15 business days, covering one order-book hot path (300 lines or fewer, integer ticks) and its agent-written faster version.
- You get a Lean-checked certificate, with the guard as a drop-in patch that falls back to the original, or an order sequence that breaks equivalence.
- You also get a benchmark on your recorded flow against your code and a partial-sort baseline.
- An 'unknown' result is free."

**Budget and cycle.** The security-audit budget buys in weeks; regulated venues take 6–12 months (estimate). Tool prices anchor low (Sequent early access $99/month; [Codeflash](https://www.codeflash.ai/pricing) Pro $20/user/month), so $15K is services pricing, credible only after one public result. At $0: DEX code is public, so certify or break a live repo's optimization before the first email.

**Accounts:**
- 3 on-chain CLOB or perp-DEX teams with open-source matching engines
- 2 prediction-market venues with self-built matching engines
- 1 mid-tier centralized exchange's matching-engine team
- 1 smart-contract audit firm, as subcontractor
- 1 RL-environment vendor needing an ungameable optimization grader
- 1 Codeflash-type optimizer, for resale
- 1 ad-auction team that ranks bids with ID tie-breaks

Best case: two audits, $30K in 90 days: a services business, not a seed company.

```json
{
 "path": "research/ideation/round1/audits/friend_shortcut_certification__seed.md",
 "verdict": "PASS",
 "scores": {
  "wedge": 2,
  "moat": 2,
  "novelty": 2,
  "evidence": 3,
  "founder_fit": 3,
  "fundability": 2
 },
 "fatal_flaws": [
  "Nothing a customer owns goes in: Lean checks a hand-written List Post model with four founder-written guard predicates and a three-branch if 'planner'; the README concedes arbitrary application code is not translated or certified, so every engagement is bespoke Lean modelling at consulting margins.",
  "It misses the failure the founders measured: D1's 44.6% (n=7,809) green-but-failing runs are issue fixes graded by tests the old code fails, so there is no reference to prove equivalence against; perf or refactor titles are 5.7% of AIDev agent PRs, and only 53 of 361,296 mention performance plus sorting, ranking, top-k or feeds.",
  "Out-funded and out-credentialed: Axiom ($64M seed, then $200M at $1.6B), &Truth ($70M seed, built on Lean), Theorem ($6M, Khosla/YC; a 100x performance rewrite checked by an equivalence harness) and Harmonic cover verified AI code; Certora, Runtime Verification, Veridise and Sequent own the DeFi auditor brand; the method itself is Alive-Infer (PLDI 2017)."
 ],
 "top_fix": "Stop certifying founder-written shortcuts on a synthetic workload: certify or break one real agent-written optimization of a public order-book hot path, on recorded order flow, against a heap/partial-sort baseline.",
 "mind_changer": "Certify or refute 50 random merged AIDev agent PRs titled 'perf:' (1,476 exist) with an off-the-shelf prover. Continue only if >=15/50 end proven or refuted by a kernel-checked counterexample at <=4 engineer-hours each AND >=3/50 are refuted (merged agent optimizations that changed behaviour yet passed their own tests).",
 "steal": "The three-valued verdict (proven / refuted with a reproducible counterexample / unknown) under an axiom allowlist and a hash-pinned artifact, and the guarded fast path (certificate + runtime guard + fallback) as a drift-proof deterministic top tier of Afterdone's fast lane; E6's re-certified track-record lane held 2.35% only at 6.4% coverage.",
 "overclaims": [
  "README ladder, column 'What it is worth (fresh 2026 tasks with hidden tests; production PRs)', proof row 'Exact, for the stated Lean model': 0 agent tasks or production PRs were certified and RESULTS.md has no entry; the evidence is 2 founder-written shortcuts.",
  "'Where a change is narrow enough, a proof settles it.': no repository change has been settled, only the Lean model.",
  "'B (prefixSorted_and_prefixOutranksTail): 60/105 satisfy the condition' as held-out coverage: 21/105 cases are empty lists; non-trivial coverage is 37/82, all from built-to-pass groups or k=1; 0/16 on non-empty random inputs.",
  "'n=4096: A 1.150x; B 1.641x; D 1.591x': B is ~21x on built-to-pass sorted-prefix inputs and 0.97-1.00x on random, bad-tail and unsorted-prefix inputs; 'n=3: ... D 4.555x' is a single case; the baseline is a full mergeSort, not a partial sort.",
  "'Find a checkable condition...' and 'The same rewrite planner derives this second certificate': the search picks among 16 candidates built from 4 founder-written predicates; the second plan is the first minus its last step, as the unit test asserts."
 ],
 "summary": "PASS. A carefully checked Lean toy (two founder-written sort/take shortcuts on integer lists, a built-to-pass synthetic workload, a full-mergeSort baseline) with no buyer, no path for customer code and a 2017 method, in the best-funded corner of the market (Axiom, &Truth, Theorem). The most plausible buyer, an order-book matching-engine team paying about $15K per equivalence audit from its security budget, makes this a services business; keep the three-valued verdict and the guarded fast path as features of the outcome-record product."
}
```
