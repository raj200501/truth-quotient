# Lean-checked shortcut certification (co-founder track): GP audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Lean is not installed here, so I did not re-run the checker. Artifact hashes match report.json, the 14,685-case search recomputes, and extending it to length 5 (216,677 cases) finds no guard violation. The AIDev counts are my own title regex. Web facts checked 2026-12-09.*

## 1. Verdict

**PASS.** This is two sort/take shortcuts, proved over a hand-written Lean model with no agent in the loop. It enters the best-funded corner of AI trust:
- Harmonic sells self-serve proofs that a fast implementation equals its reference, on real C and Verilog.
- Theorem sells equivalence harnesses for AI rewrites.
- Axiom raised $200M at $1.6B to verify AI code in Lean.

## 2. Scores

| | Score | Why |
|---|---|---|
| Wedge | 2 | No buyer, price or job is named. The nearest real job, certifying agent performance PRs, covers 2.1% of AIDev's 361k agent PRs |
| Moat | 2 | The asset is 34 hand-written Lean declarations for one record type. Lean core ships the trusted checker (`lake check`, v4.35); Axiom's AXLE checks proofs free |
| Novelty | 2 | Condition search is Alive-Infer (PLDI 2017: LLVM preconditions from enumerated predicates). Equivalence certification already ships (§8) |
| Evidence | 3 | Every number reproduces, but none involves an agent, real code or a real workload. RESULTS.md never mentions the study |
| Founder fit | 4 | Real Lean skill and strict trust hygiene at $0. Rivals are led by Clark Barrett (cvc5) and Ramana Kumar (CakeML), and real code needs prover compute |
| Fundability | 2 | The category is hot but captured. Sequent's $2.2M pre-seed came with DeepMind verification pedigree and a paying customer (Curve) |

## 3. Fatal flaws

1. **Feature, not company: it already ships.**
   - Harmonic Aristotle has been self-serve with consumption pricing since October 27, 2026. It proved an AI-written C routine and its Verilog FPGA version "logically equivalent bit for bit" in four hours. Same product, real languages.
   - Theorem (Khosla-led $6M seed, January 2026) shipped an equivalence-checked, AI-generated parser (10 Mbps to 1 Gbps), deployed without manual review.
   - Axiom, &Truth ($70M seed, October 2026), Sequent and GitHub Next's Lean Squad (1,200+ theorems over three real codebases) cover the rest.
2. **It certifies a re-implementation, not the customer's code.**
   - The theorems concern `TruthQuotient.Post` and `List.mergeSort`. The README concedes that "arbitrary application code is not automatically translated or certified."
   - The speedups are for compiled Lean, which no customer runs. Translating real Rust, Python or CUDA into Lean is the whole product, and it is absent.
3. **The founders' own data points elsewhere.**
   - A proof needs a reference, which only behavior-preserving changes have. Perf-titled PRs are 6,892 of AIDev's 332,406 closed agent PRs (2.1%), and they merge at 68.3% vs 74.4%.
   - Real examples ("fast-path cookie header parsing", "release preserved trie lock") involve locks, caches and mutation.
   - Study D's failures are failures of intent: 51.6% of green, said-done runs fail hidden tests when the task has no interface spec. A proof cannot close that.

## 4. Fixable flaws

- **Hand-written model.** Fix: certify real Rust PRs through Aeneas (Rust to Lean), using the pre-PR function as the reference.
- **The "planner" is three hand-coded cases in `plan_proof`.** Fix: use `grind` plus an open prover, and report the share proven with zero human Lean edits.
- **The axiom audit is a regex over `#print axioms` output, on Lean 4.19.**
  - A model-written proof could print a fake "depends on axioms" line.
  - The forbidden-word list misses `debug.skipKernelTC` and `implemented_by`.
  - Fix: adopt `lake check` or Comparator (statement matching, kernel replay, sandbox) before any model writes proofs.
- **Toy baseline.** The reference is a full mergesort, while Python, Java and Rust sorts already exploit presorted input and real top-k uses a heap. Fix: benchmark against `heapq.nlargest` on a real request log.
- **No buyer.** Fix: sell 50 verified-optimization RL tasks to a post-training team at f01's $200–$2,000 per task, or verified gas optimizations to one DeFi protocol.

## 5. Overclaims

- **README ladder: "A machine-checked proof (narrow transformations) | Exact".** The column header cites "fresh 2026 tasks with hidden tests; production PRs". Humans wrote both shortcuts; no agent change, task or PR was certified (n=0).
- **"n=4096: … B 1.641x" (top-k) and "D 2.123x" (sort-prefix).** These reflect the workload mix.
  - B accepts 8 of 20 cases (ceiling about 1.67x) and D accepts 12 of 20 (ceiling 2.5x).
  - Accepted cases run 7.8–21.1x faster.
  - On the random group, every guard rejects all 16 non-empty cases, at 0.85–1.01x.
- **"n=3: … D 4.555x"** is a single case ([1,1,1], k=0). The n=2 bucket is also one case.
- **"B … 60/105 satisfy the condition"** counts 21 empty lists that pass every guard. Of the 80 non-trivial cases, B covers 36 (45%) and A 20 (25%), all from groups built to pass.
- **"The same rewrite planner derives this second certificate."** It is the first template minus its last step.
- **"maps code to testable flows".** `review_context.py` hard-codes five flows and four regressions for this repository.

## 6. What would change my mind

Run 200 closed AIDev agent perf PRs head-to-head. The pipeline must:
- certify **at least 30%** with kernel-checked conditional equivalence tied to real source;
- issue **zero** certificates on PRs later reverted for a behavior change;
- cost **at most $10 per PR**;
- cover **at least 10 points more** than Harmonic's self-serve Aristotle on the same set.

Below that, this is a Harmonic feature.

## 7. What I'd steal

- **For my eval company:**
  - Three-valued verdicts (proven, disproved with a kernel-checked counterexample, or unknown) and artifact pinning.
  - Coverage reported apart from speed, as a deterministic optimization scorer.
- **For my RL-environment company:** guarded-shortcut tasks. The reward is kernel-checked equivalence under a runtime guard, plus speed net of the guard and fallback cost, so timer and harness exploits stop paying.

## 8. Portfolio-overlap map

| Part | Ships now | Within 12 months |
|---|---|---|
| Condition search | Alive-Infer; Aristotle counterexamples | Any prover vendor |
| Fast version = reference | Harmonic (C, Verilog, Rust); Theorem | Axiom, &Truth, Sequent |
| Real code to Lean | GitHub Next Lean Squad; Aeneas | GitHub Agentic Workflows |
| Trusted checking | `lake check`; Axiom AXLE (free, 500M+ requests) | n/a |
| Agent-proposed optimizations | AlphaEvolve (GA July 2026); Codeflash (tests only) | Google adds Lean checks |
| Spec checking | AWS Kiro Requirements Analysis (SMT); Greenlight preview for Claude Code and Codex | AWS |
| Coverage/speed scorer | **My eval company**, in one quarter | n/a |
| Verified-optimization RL tasks | **My RL-environment company** (test-graded today); labs' in-house Lean data | Prime Intellect hub; Harmonic and Axiom data deals |

**$1B outcome: none here.**
- The category's $1B companies already exist: Axiom ($1.6B) and Harmonic ($1.45B).
- Their investors are taken: Ribbit led Harmonic's Series C (the founders' synthesis lists Ribbit as a possible lead), Menlo led Axiom's Series A, and Khosla led Theorem's seed.
- Best case is an acqui-hire by Theorem, &Truth or an RL-environment vendor.

```json
{"path": "research/ideation/round1/audits/friend_shortcut_certification__gp.md", "verdict": "PASS", "scores": {"wedge": 2, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 4, "fundability": 2}, "fatal_flaws": ["Feature, not company: Harmonic Aristotle (self-serve since Oct 27, 2026) proved an AI-written C routine and its Verilog version equivalent bit for bit; Theorem (Khosla $6M) ships equivalence-checked AI rewrites (parser 10 Mbps to 1 Gbps); Axiom ($200M at $1.6B), &Truth ($70M seed), Sequent and GitHub Next Lean Squad cover the rest", "Certifies a hand-written Lean re-implementation, not customer code: the README concedes application code is not translated, and the speedups are for compiled Lean that no customer runs", "Wrong failure mode for the founders' own data: perf-titled PRs are 2.1% of AIDev closed agent PRs (6,892 of 332,406; merged 68.3% vs 74.4%) and involve locks, caches and mutation, while Study D failures are intent failures (51.6% of green said-done runs fail without an interface spec) that no equivalence proof closes"], "top_fix": "Make the conditional guard the product: on real Rust agent perf PRs (via Aeneas, pre-PR function as reference, checked with lake check), emit 'equivalent when guard G holds' plus the guard code, for the fast paths that Harmonic's and Theorem's all-inputs proofs reject", "mind_changer": "On 200 closed AIDev agent perf PRs: kernel-checked conditional-equivalence certificates tied to real source for at least 30%, zero certificates on PRs later reverted for behavior, at most $10 per PR, and at least 10 points more coverage than Harmonic's self-serve Aristotle on the same set", "steal": "For my eval company: three-valued verdicts (proven / kernel-checked counterexample / unknown), artifact pinning and coverage reported apart from speed as a deterministic optimization scorer. For my RL-environment company: guarded-shortcut tasks whose reward is checked conditional equivalence plus speed net of guard and fallback cost, closing timer and harness exploits", "overclaims": ["README ladder lists a machine-checked proof as 'Exact' under a header citing fresh 2026 tasks and production PRs; zero agent-proposed changes were certified (n=0) and RESULTS.md never mentions the study", "n=4096 speedups of 1.641x (top-k B) and 2.123x (sort-prefix D) are workload-mix ceilings (8 and 12 of 20 cases accepted); accepted cases run 7.8-21.1x, while on the random group all 16 non-empty cases are rejected at 0.85-1.01x", "'n=3: D 4.555x' is a single case ([1,1,1], k=0); the n=2 bucket is also a single case", "'B 60/105 satisfy the condition' counts 21 empty lists; on the 80 non-trivial cases B covers 36 (45%) and A 20 (25%), all from groups built to pass", "'The same rewrite planner derives this second certificate': it is the first template minus its last step", "'maps code to testable flows': review_context.py hard-codes five flows and four regressions for this repository"], "summary": "A careful Lean demo of two sort/take shortcuts over a hand-written model, with no agent, real code or buyer. It enters a category where Harmonic, Theorem, Axiom, &Truth and GitHub Next already prove fast code equals reference on real languages, so it is a feature, not a company."}
```
