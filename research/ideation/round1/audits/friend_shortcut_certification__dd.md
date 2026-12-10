# DD audit: Lean-checked shortcut certification (co-founder track, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Lens: technical due diligence. Recomputed in scratch, nothing in the repo changed:*
- *Both `Proof.lean` files regenerate byte-identically from `tq/certify.py`, and their SHAs match `report.json`.*
- *With the pinned Lean 4.19.0 (same commit, x86_64 Linux) both files check, exit 0. The axiom transcript equals the committed `lean-check.log`.*
- *The bounded search reproduces: 14,685 cases, and all 16 statuses and counts match.*
- *13 tests pass. The only real-kernel test skips without Lean, and no test runs `tq certify` end to end.*

*Buyer assumed: a performance team with a trusted reference implementation that lets agents optimise hot paths (GPU kernels, matching or query engines). It pays about $25k per pilot for "certificate or counterexample per optimisation PR".*

## 1. Verdict
**PASS.** The proofs are real and reproduce, but they certify a hand-written Lean model of two sort/take variants.
- No customer code goes in.
- The measured speed gain comes from a weak baseline.
- This is the best-funded corner of AI trust.

## 2. Scores
- **Wedge 2.** No buyer, price or job is named. The CLI accepts exactly two hard-coded shortcuts (`choices=["top-k","sort-prefix"]`), and no agent appears anywhere.
- **Moat 2.** The asset is a 192-line lemma file for one record type. General provers make such lemmas cheap, and no data accrues.
- **Novelty 2.** Example-driven precondition search is [Alive-Infer](https://arxiv.org/abs/1611.05980) (2016–17). [Theorem](https://venturebeat.com/security/theorem-wants-to-stop-ai-written-bugs-before-they-ship-and-just-raised-usd6m) already sells equivalence-checked AI rewrites.
- **Evidence 3.** The narrow technical claims are verified (above). There is zero commercial evidence, coverage is designed in, and the speed gain depends on the baseline.
- **Founder fit 4.** Real Lean skill and honest scoping. But this is formal methods at $0 against &Truth's Barrett, Sergey and Ullrich, and it ignores the founders' unique outcome data.
- **Fundability 2.** The demo is top-k, beside 2026 rounds of $6M–$200M. Khosla, Menlo and Ribbit already back rivals, which fails the "not in our portfolio" brief.

## 3. Fatal flaws
1. **Nothing a customer owns can go in.**
   - Lean checks `TruthQuotient.Post` and `List.mergeSort`. The README concedes that "arbitrary application code is not automatically translated or certified."
   - The four guards, three fact lemmas and the planner (a three-branch `if`) were written for this problem.
   - Code-to-Lean semantics, automatic proof discovery and adversarial checking are unbuilt.
2. **It covers at most 0.5% of the failures the founders measured.**
   - Of 361,296 AIDev agent PRs (`data/cache/E`), 9,171 (2.5%) put performance language in the first 400 characters. 1,464 (0.41%) also use algorithmic language.
   - Those 1,464 carry 90 of 18,092 human-reported failures (0.50%).
   - In a 25-PR sample, about half were pure-function rewrites. Others were Docker, config, concurrency, or approximate by design (LSH).
   - D1's 44.6% of green-but-failing runs (n=7,809) are behaviour-changing fixes with no trusted reference. Proving equivalence to the old code would certify the bug.
3. **The category is captured.** The founders' landscape names none of these:
   - Theorem: $6M seed led by Khosla, Jan 2026.
   - [Axiom](https://dealroom.co/news/126771-axiom-math-raises-200m-to-verify-ai-generated-code-with-mathematics/): $200M at $1.6B.
   - [&Truth](https://unite.ai/and-truth-raises-70m-seed-to-build-universal-verification-machine-for-code): $70M seed, Lean.
   - [Pramaana](https://siliconangle.com/2026/06/17/pramaana-labs-raises-27m-make-ai-prove-answers/): $27M seed.
   - Harmonic: $1.45B.

## 4. Fixable flaws
- **Strawman baseline.** Lean's `List.mergeSort` barely adapts to sorted input: 510 µs on sorted vs 936 µs on random 4,096-element lists.
  - The same workload in CPython: the certified guard runs 1.27–1.35x at n=4096 and 0.63–0.98x at n=8–64.
  - The uncertified `heapq.nsmallest` runs 2.14–2.29x.
  - Fix: add heap or partial-sort baselines, in Lean and in the buyer's language.
- **The checker trusts the file it checks.**
  - It runs a regex over `#print axioms` stdout and a keyword blacklist.
  - Statement and proof sit in one file, and nothing bans `implemented_by` or `debug.skipKernelTC`.
  - That is unsafe once agents write the proofs. Fix: Lean FRO's comparator with a trusted challenge file ([reference](https://lean-lang.org/doc/reference/4.36.0/ValidatingProofs/)).
- **Timing precision.** One Mac, 5 rounds of 2 repetitions at n=4096, no intervals. My three reruns of sort-prefix D at n=4096 gave 1.58x, 2.13x and 2.31x. Fix: at least 20 rounds, bootstrap CIs, and an end-to-end CI run on pinned Lean.

## 5. Overclaims
1. "Where a change is narrow enough, a proof settles it." No real change has been certified, and RESULTS.md has no entry for this study.
2. "B (prefixSorted_and_prefixOutranksTail): 60/105 satisfy the condition", labelled held-out.
   - 21 of the 105 cases are empty lists, which pass every guard. Without them: B 39/84, A 22/84, D 51/84.
   - Random inputs with n≥8 pass 0/16 times.
   - Nothing was fit, so "held-out" tests nothing.
3. "n=4096: … B 1.641x" and "D 2.123x".
   - B runs 16.2x on accepted cases and 0.98x on rejected ones.
   - The headline encodes the generator's 40% and 60% acceptance rates. At 5% acceptance it is 1.03x and 1.02x.
4. "n=3: … D 4.555x" is a single case, timed at 31 vs 140 ns.
5. "There is no dedicated second-shortcut proof."
   - The second shortcut needed a hand-added primitive, `dominates`, and lemma, `dominates_facts`.
   - Top-k's D is logically identical to B (both 60/105), so the timing gaps between them are noise.
6. The demo "maps code to testable flows." In fact `FLOWS` and `REGRESSIONS` are hard-coded dicts.

## 6. What would change my mind
Freeze the lemma library and planner. Then draw 50 random agent-written optimisation PRs, from the 1,464 above or from a design partner.

Threshold:
- At least 15 end in a Lean-checked equivalence certificate or counterexample about the code that ships.
- Each takes no more than 2 engineer-hours.
- At least 3 are semantic bugs that the PR's own tests missed.

## 7. What I would steal
- Three-valued verdicts (proven, disproved, or unknown) that never credit bounded tests.
- Artifacts pinned by hash, and an axiom allowlist.
- A guard with fallback to the reference is an autonomy limit: the fast path is taken only when a checkable condition holds. That makes it E6's twin and a receipt type.

## 8. Three weakest numbers, and how to fix each
1. **Speedups of 1.64x and 2.12x.** A non-adaptive baseline and the workload mix set them. $0 fix: write a 20-line heap top-k in Lean, and plot speedup against acceptance rate p with CIs.
2. **Coverage of 43, 60 and 72 out of 105.** This is designed in: three of the five groups are built to pass. $0 fix: measure p on successive public Hacker News front-page snapshots.
3. **"Same planner" read as generality.** $0 fix:
   - Pre-register 10 shortcut families outside sort/take.
   - Freeze `TopK.lean`.
   - Report proven, disproved and unknown counts, with a current toolchain's built-in `grind` as the null planner.

```json
{"path":"research/ideation/round1/audits/friend_shortcut_certification__dd.md","verdict":"PASS","scores":{"wedge":2,"moat":2,"novelty":2,"evidence":3,"founder_fit":4,"fundability":2},"fatal_flaws":["Nothing a customer owns goes in: Lean checks a hand-written Post/mergeSort model; code translation is unbuilt","Covers at most 0.5% of measured failures: 1,464 of 361,296 AIDev agent PRs (0.41%) carry 90 of 18,092 human-reported failures","Captured category: Theorem, Axiom ($1.6B), &Truth ($70M seed), Pramaana, Harmonic"],"top_fix":"Run the frozen pipeline on 50 real agent optimisation PRs against the shipped code, with heap baselines; report yield and hours per certificate","mind_changer":"At least 15 of 50 certified or counterexampled at no more than 2 hours each, including at least 3 bugs the tests missed","steal":"Three-valued verdicts, hash pinning, axiom allowlist; guard-plus-fallback as an autonomy limit","overclaims":["'a proof settles it': 0 real changes certified","'60/105' includes 21 empty lists; 39/84 without them; random 0/16","'1.641x' and '2.123x' encode 40% and 60% acceptance; about 1.03x at 5%","'n=3: 4.555x' is one case","'no dedicated second-shortcut proof': dominates was hand-added","'maps code to flows': hard-coded"],"summary":"The proofs reproduce exactly. But the model is hand-built, the speed gain comes from a weak baseline, the slice is about 0.4% of PRs, and rivals are funded."}
```
