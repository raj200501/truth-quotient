# DD audit: Holdout (`contrarian.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*2026-12-09. Numbers recomputed from `data/cache/`, `data/raw/rebench/` and `data/raw/aidev/`; outside quotes checked on arXiv.*

## 1. Verdict
**PASS**: the problem is real, but no sealed test has run, the testbed leaks fix-derived specs, only 17% of public agent PRs have a prior ticket, and GitHub, Linear and Jira own the seal point.

## 2. Scores
- **Wedge 4.** Crisp, but only ticket-dispatched work qualifies: 17.4% of AIDev-pop agent PRs link an issue created before the PR.
- **Moat 2.** A GitHub Action on customer keys, and the customer keeps the tests. Whoever owns assignment, CI and required checks can ship it.
- **Novelty 3.** Holdout sets, independent V&V and issue-to-test generation (SWT-bench) are established. Withholding is a configuration.
- **Evidence 3.** Strong on the problem, nil on the solution. The 44.6% comes from maintainers' fix-aware tests, not Holdout.
- **Founder fit 5.** H1/H2 run on CPU. Executing arbitrary customer harnesses and enterprise sales are not $0 problems.
- **Fundability 2.** Nothing to underwrite before H2, which can kill it in three weeks.

## 3. Fatal flaws
1. **Ticket-only tests have a low ceiling, and the evidence points down.**
   - *The D "tickets" are fix-aware.* 135 of 221 D prompts end in a templated "## Interface" section. 61 add a substantive spec or contract block, and 36 name exact functions, paths or I/O (e.g. `InferEndpointTemplateVarsFromBaseURLs`, `internal/spec/spec.go`).
   - *Unspecified tickets drive the failures.* On Python tasks, confident green "done" runs fail 51.6% without an interface spec vs 28.3% with one (gap 23pp, task-bootstrap CI [7, 38]; correlational). Much of the 44.6% looks like API choices no ticket states.
   - *Labels pile up on hard tasks.* 21% of the 3,483 confident-green failures sit on 20 tasks no run ever solved, and 44% on tasks solved in ≤10% of runs.
   - *False failures.* Even seeing the code, 24% of TestGen-LLM tests that built (75% built, 57% passed) failed or flaked on accepted code. At 5% per test, a 10-test suite flags 40% of correct patches, so verdicts fall to LLM adjudication. D5's reviewer plateaus at 0.71–0.74 and rejects 33–36% of good work.
   - *Arithmetic.* A binary verdict has AUC = ½(1 + catch − false alarm), so H1b's pass bar (40%, 20%) equals 0.60. Matching 0.74 needs catch − false alarm ≥ 0.48. My prior on raw tickets: 15–35% catch at 10–20% false alarm, an AUC of 0.48–0.63.
2. **The seal point can't be owned.** GitHub (Issues, Agent HQ, required checks), Linear and Jira own assignment. Spec-first tooling (Spec Kit) already writes acceptance criteria before code, so hiding them is a flag. "Producers are conflicted" binds neither Linear, Jira nor a multi-vendor forge.

## 4. Fixable flaws
- **H1 leaks.** Strip interface and contract sections to the raw issue, and report the 31 of 99 D7 tasks with substantive specs separately. All D tasks date from 2026-03 to 06, inside a mid-2026 writer's training window, so add a memorization canary. "Drop tests resembling hidden tests" also deletes legitimate repro-derived tests.
- **H1b is confounded by difficulty.** A test that fails everything scores free catches on never-solved tasks. Pair patches within contested tasks. Hand-check false alarms: about 8.5% of SWE-bench patches that pass hidden tests are certainly incorrect (PatchDiff).
- **The kill criteria are underpowered and inconsistent.** 100 pairs give about ±0.07 on AUC and ±0.045 on paired deltas, so "+0.04 over 0.78" is untestable. Use ≥250 pairs, and set H1b at ≥60% catch with ≤10% false alarm.
- **H2 is a strawman.** Add an independent cross-family writer that sees the diff.
- **The TAM counts the wrong unit.** Billing is per sealed ticket. At the memo's own 19.5%, SAM is about $109M on GitHub (not $560M) and $156M across forges (not $0.8B), so a 10% share is about $16M ARR (not $80M).
- **The pilot will refund.** Twenty catches at the memo's floors (3 escapes per 100 PRs × 40% catch) need about 1,670 sealed, merged PRs in 60 days.
- **H6 labels are noisy.** The failure-report regex has precision 0.59; use blind labels.

## 5. Overclaims
- "Hidden tests work because they are hidden." → No analysis isolates hiddenness or shows that iteration "uses up" checks. The tests were written with the fix.
- "A withheld gate failing 44.6% of their green, confident 'done' claims indicts their product" → That 44.6% is the maintainers' tests. Holdout's catch rate is unmeasured.
- "That is the agent's own position, and our data says it catches almost nothing" → The data covers only producers' in-loop checks (within-task AUC 0.505 among confident completions). The repo's one independent diff reader scores 0.71–0.74 (D5).
- "whether they were the right tests is the signal" → The grade's AUC is 0.65 [0.59, 0.72], itself a post-hoc read of the diff.
- "56% of blind-labeled defects are… what spec-derived tests target" → That is 84 of 150 unweighted stratified counts; 44% are CI failures. Of the 11.4% contradicted claims, 33 of 53 are CI failures.
- "Only 19.5%… link an issue…; 84%… at least 50 words" (marked "done") → 17% of links point to issues created after the PR. Pre-existing issues cover 17.4% of PRs; human-written ones of ≥50 words cover 13.4%. The 84% holds only PR-weighted on title plus body (79% of unique issue bodies). The 361k are >100-star repos only.
- "29.6% of plausible SWE-bench patches behave differently" → Only 28.6% of those were certainly incorrect (about 8.5% of plausible patches).

## 6. Mind-changer
**A leak-free H2 at matched false alarm.**
- **Setup.** About 80 contested Python tasks, curator sections stripped, with a recall canary. Per task, 10 confident patches with green own tests (5 pass, 5 fail, ≥3 systems).
- **Arms.** Each writes 10 tests: (A) sealed, from ticket and base only; (B) a cross-family writer that sees this patch; (C) the ticket plus another agent's patch.
- **Scoring.** Run in the SWE-rebench images, adjudicate blind, and use a task-clustered bootstrap.
- **Fund if** A's within-task AUC ≥0.75, A−B ≥0.05 with a lower bound above 0, and ≥50% catch at ≤10% false alarm. **Kill if** A−B ≤0 or A <0.70.
- **Cost.** $0 cash, but not on the repo's data alone: the tickets, labels and patches are here; the task images are not.

## 7. Steal
- The verified headline: "two of three failures pass the agent's own tests" (67.1%, 77.0%, 44.6%, +1.2pp).
- H2 as the falsifier for any "independent verification" pitch.
- Hash-committed acceptance criteria at assignment, to settle outcome-priced work and feed per-deployment track records.

```json
{"proposal": "contrarian", "persona": "dd", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["Low ceiling for ticket-only tests: hidden tests and 61/221 D tickets carry fix-derived specs (Python confident-green failure 51.6% vs 28.3%); false failures push verdicts onto LLM adjudication capped near 0.74", "Seal point owned by GitHub/Linear/Jira; only 17.4% of public agent PRs link a pre-existing issue, under the memo's 40% kill line"], "top_fix": "Leak-free H1/H2: strip curator spec sections, memorization canary, within-task pairing, independent cross-family diff-aware arm at matched false alarm", "mind_changer": "Leak-free H2 on ~80 contested Python tasks: sealed AUC >=0.75, beats diff-aware by >=0.05 (lower bound >0), >=50% catch at <=10% false alarm; $0 cash but needs SWE-rebench images"}
```
