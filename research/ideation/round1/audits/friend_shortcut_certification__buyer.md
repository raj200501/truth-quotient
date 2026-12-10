# Buyer audit: Lean-checked shortcut certification (`friend_shortcut_certification.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Persona: Head of Developer Platform, 600 engineers, ~2,000 agent PRs a month, already paying for an AI reviewer and engineering analytics. Checks (read-only, scratch folder): both shipped `Proof.lean` files re-check under Lean 4.19.0 on x86_64 Linux (exit 0, SHA-256s match `report.json`, allowlisted axioms only); the search reproduces (14,685 cases); I recomputed coverage, counted AIDev titles and timed Python baselines. Web facts fetched 2026-12-09; PIE and Alive-Infer are cited from memory (search budget exhausted).*

## 0. Buyer and offer
No framing exists, so I take the index's suggestion: a GitHub check on agent PRs labelled `perf` or `refactor` returns PROVEN (with guard and fallback), REFUTED (with a failing test) or UNKNOWN, and PROVEN PRs get a lighter review lane. My real problem is reviewer load: a blind frontier reviewer passes about 3 in 10 failed completions (D5). Today CI tests, property tests, benchmark CI, canaries and my AI reviewer cover refactors.

## 1. Verdict
**PASS for Q1 2027.** It certifies a hand-written Lean model of one sort/take pattern, cannot read my code, and targets about half a PR a month.

## 2. Scores
- **Wedge 2.** No buyer and no integration; none of my 2,000 monthly PRs can go in.
- **Moat 2.** A 192-line Lean file and a template. The hard asset, code-to-Lean translation, is being built by Harmonic, Axiom and &Truth.
- **Novelty 2.** Falsify-then-verify precondition search is PIE (PLDI 2016) and Alive-Infer (PLDI 2017). Harmonic shipped C/Verilog verification on 2026-10-27.
- **Evidence 3.** The narrow claims reproduce, but coverage is built into the generator and the speedup is against a full sort.
- **Founder fit 3.** Real Lean and trust-boundary discipline, but no TS/Java/Go/Python front-end, no enterprise packaging, and $0 against $70–200M rounds.
- **Fundability 2.** A sorting lemma, set beside Axiom's $200M Series A.

## 3. Fatal flaws
1. **Nothing I own goes in.** The theorems concern `List Post` with an `Int` score and a `Nat` ID. The README concedes "arbitrary application code is not automatically translated or certified." Nothing binds a certificate to the bytes I would merge.
2. **The slice is about zero.** By my title regexes on the founders' AIDev copy (361,296 agent PRs), 2,269 (0.63%) start `perf:`. Only 82 (0.023%) pair a performance word with sort, rank, top-k or pagination. At my volume: ~13 perf PRs a month, about 0.5 sorting-related. Fixes and features (`fix:` 16.1%, `feat:` 13.9%) change behaviour on purpose, so there is no reference to prove equivalent.
3. **The speedup vanishes on my stack.** Guard B accepts only inputs whose top k already sit, in order, at the front: 0 of 12 random cases at n≥64. My scratch run in CPython 3.13 (n=4096, k=32):
   - On sorted input, `sorted()[:k]` takes 519 µs against 722 µs for the guarded shortcut (0.72x); Timsort is adaptive.
   - `heapq.nsmallest` beats the guarded path in all five workload groups.
4. **The category is funded.** Axiom raised $200M at $1.6B (March 2026) to make verification affordable "for every company using AI"; &Truth a $70M Lean seed (October 2026) for "any programming language". Harmonic sells Aristotle code verification by usage; Theorem ($6M, Khosla) uses equivalence-checking harnesses; Imandra's CodeLogician works with Claude Code (free tier, $25/month plan).

## 4. Fixable flaws
- **No license file.** Legal cannot approve even a free pilot. *Fix:* Apache-2.0 or a pilot contract.
- **No toolchain trust anchor.** `check_proof` regex-checks the version string; it records the Lean binary hash (a macOS arm64 build) but never compares it. *Fix:* pin per-platform digests and ship an SBOM.
- **Constructed workload.** 21 of 105 cases are empty lists that pass every guard. *Fix:* replay a real service's logged requests and report acceptance on non-trivial inputs.
- **Strawman baseline.** *Fix:* benchmark against heap top-k and the language's own sort.
- **Template "planner".** It branches on the shortcut's name four times (`certify.py` lines 137, 140, 149 and 162). *Fix:* derive an unanticipated third shortcut without editing `plan_proof`.
- **No workflow.** *Fix:* a read-only, no-egress GitHub Action, under 3 minutes and never blocking on UNKNOWN, that emits refutations as failing tests in the repo's language and hash-binds PROVEN verdicts via `tq/receipts.py`.

## 5. Overclaims
- README: "AUC **0.72–0.77** on 332k production PRs". The 0.77 (merge) is on 194,952 test PRs; the 0.72 (failure) on 94,243 (`track_record.json`). 332,406 is all closed PRs, training included.
- README: "fool it 40% of the time vs 29% (pre-registered, p<0.001 on the primary test)". 40% vs 29% is H2 (exact p=0.008). The p<0.001 belongs to H1 (+0.069 in p(pass)).
- `report.txt`: "B (prefixSorted_and_prefixOutranksTail): 60/105 satisfy the condition". It is 37/82 on non-trivial cases. At n≥64 it is 24/60, exactly the two groups built to pass, and 0/12 on random inputs.
- `report.txt`: "n=3: A 2.120x; B 3.036x; D 4.555x". That bucket is one case (n=2: one; n=4: two).
- README: "fixed-seed synthetic set with sorted, partially sorted, adversarial, random, tied, and edge cases". No tied group exists (ties are incidental), and 20% of cases are empty lists.
- README: "Where a change is narrow enough, a proof settles it." No repository change has been certified; RESULTS.md has no entry for this work.

## 6. What would change my mind
With no hand-written models, run it on 200 random merged AIDev agent PRs titled `perf:` or `refactor:` in Python, TypeScript, JavaScript, Java or Go repos (972 and 4,947 exist). Continue only if all hold:
- ≥30% end PROVEN or REFUTED;
- 0 false PROVEN on 100 seeded semantic mutants;
- median CI time ≤5 minutes;
- ≥3 REFUTED verdicts are merged behaviour changes that review missed.

## 7. What I would steal
- **The three-valued verdict, as policy.** "Survived testing" and "proof failed" never count as a pass; an agent's "faster" or "verified" without a hash-bound artifact is UNKNOWN and gets full review.
- **Guarded fast paths** (precondition check, shortcut, fallback) for hand-picked hot paths, run Scientist-style against the old path.
- **Coverage and speed reported separately,** against the realistic baseline.

## 8. Would I sign? Data and price
**Checklist (today):**
- Reads my code without hand modelling: **no**.
- Self-hosted, read-only, no egress: **mostly**. No inference API, but a ~0.5 GB toolchain, native compilation of generated code, and `git log` calls.
- License or contract: **no**. SOC 2 or insurance: **no** (I'd waive both only if self-hosted).
- False-PROVEN rate measured on mutants: **no**. Realistic baseline: **no**. Revert rate on certified PRs: **no**.

**Data.** I would share, inside my runners only, diffs of `perf`/`refactor` agent PRs from three non-core repos, benchmark output, verdict logs and monthly aggregates. I would not share core-repo source outside CI, production payloads as workloads (customer PII), agent transcripts (secrets, hostnames), per-engineer data, postmortems or merge rights.

**Price.** As shipped: $0, at most an unpaid design-partner pilot. After §6 the slice caps the value: perf plus refactor is ~58 PRs a month for me, and certifying 30% at 45 minutes of senior review saved ($120/hour) is ~$19K a year. I'd accept $15–25K/yr as a seatless platform fee within my discretionary limit; my AI reviewer is $173–346K/yr at list. First signature: a free six-week self-hosted pilot on three repos with the §6 exit criteria, then $15K for six months.

```json
{
 "path": "research/ideation/round1/audits/friend_shortcut_certification__buyer.md",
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
  "Nothing a platform team owns goes in: the theorems concern a hand-written Lean model (List Post with an Int score and a Nat ID). The README concedes 'arbitrary application code is not automatically translated or certified', and nothing binds a certificate to the bytes that would be merged.",
  "The slice is about zero: of 361,296 AIDev agent PRs, 2,269 (0.63%) start 'perf:' and 82 (0.023%) pair a performance word with sort, rank, top-k or pagination. At 2,000 agent PRs a month that is ~13 perf PRs and ~0.5 sorting PRs. Fixes and features (fix: 16.1%, feat: 13.9%) change behaviour on purpose, so there is no reference to prove equivalent.",
  "The speedup vanishes on a real stack: guard B accepts only inputs whose top k already sit, in order, at the front (0 of 12 random cases at n>=64). In CPython 3.13 (n=4096, k=32) on sorted input, sorted()[:k] takes 519 us vs 722 us for the guarded shortcut (0.72x; Timsort is adaptive), and heapq.nsmallest beats the guarded path in all five workload groups.",
  "The category is funded: Axiom ($200M at $1.6B, March 2026), &Truth ($70M Lean seed, October 2026, 'any programming language'), Harmonic (Aristotle code verification, usage-priced), Theorem ($6M, Khosla; equivalence-checking harnesses) and Imandra CodeLogician (works with Claude Code; free tier and $25/month plan)."
 ],
 "top_fix": "Stop certifying founder-written shortcuts on a synthetic workload. Ship a read-only, no-egress GitHub Action for real agent PRs labelled perf or refactor in a mainstream language. It returns PROVEN (hash-bound via tq/receipts.py), REFUTED (as a failing test in the repo's language) or UNKNOWN (never blocking). Benchmark it against heap top-k and the language's own sort, and add an Apache-2.0 license so a pilot can be approved.",
 "mind_changer": "With no hand-written models, run it on 200 random merged AIDev agent PRs titled 'perf:' or 'refactor:' from Python, TypeScript, JavaScript, Java or Go repos (972 and 4,947 such PRs exist). Continue only if all four hold: at least 30% end PROVEN or REFUTED; 0 false PROVEN on 100 seeded semantic mutants; median CI time of 5 minutes or less; and at least 3 REFUTED verdicts are merged behaviour changes that review missed.",
 "steal": "The three-valued verdict as agent-PR policy: 'survived testing' and 'proof failed' never count as a pass, and an agent's 'faster' or 'verified' without a hash-bound artifact is UNKNOWN and gets full review. Guarded fast paths (a precondition check guarding the shortcut, with a fallback) for hand-picked hot paths, run Scientist-style against the old path. Coverage and speed reported separately, against the realistic baseline.",
 "overclaims": [
  "README 'AUC 0.72-0.77 on 332k production PRs': the 0.77 (merge) is on 194,952 test PRs and the 0.72 (failure) on 94,243 (track_record.json); 332,406 is all closed PRs, training included.",
  "README 'fool it 40% of the time vs 29% (pre-registered, p<0.001 on the primary test)': 40% vs 29% is H2 with exact p=0.008; the p<0.001 belongs to H1 (+0.069 in p(pass)).",
  "report.txt 'B (prefixSorted_and_prefixOutranksTail): 60/105 satisfy the condition': 37/82 on non-trivial cases; 24/60 at n>=64, exactly the two groups built to pass; 0/12 on random inputs.",
  "report.txt 'n=3: A 2.120x; B 3.036x; D 4.555x': the n=3 bucket is one case (n=2 is one case, n=4 two).",
  "README 'fixed-seed synthetic set with sorted, partially sorted, adversarial, random, tied, and edge cases': no tied group exists (ties are incidental), and 21 of 105 cases (20%) are empty lists that pass every guard.",
  "README 'Where a change is narrow enough, a proof settles it.': no repository change has been certified, and RESULTS.md has no entry for this work."
 ],
 "summary": "As Head of Developer Platform (600 engineers, ~2,000 agent PRs a month): PASS for Q1 2027. The proofs are real: both Proof.lean files re-check under Lean 4.19.0 on Linux, with matching hashes and allowlisted axioms. But they certify a hand-written Lean model of one sort/take pattern. Nothing reads TS, Java, Go or Python, and the slice is ~0.5 sorting-related perf PRs a month. In Python, heapq beats the guarded shortcut in every workload group and Timsort beats it on sorted input, and Axiom, &Truth, Harmonic, Theorem and Imandra already fund or sell code verification. As shipped it is worth $0, at most an unpaid self-hosted pilot. After the bar it is worth $15-25K/yr with no seats, against $173-346K/yr for an AI reviewer. Keep the three-valued verdict and the guarded fast path as policy."
}
```
