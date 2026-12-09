# DD audit: Holdout (`contrarian.md`)

*Technical due diligence, 2026-12-09. I recomputed every internal number from `data/cache/D/all.jsonl`, the D task prompts in `data/raw/rebench/`, `data/raw/aidev/` and `data/cache/E/annot/`. I checked the outside quotes against the arXiv abstracts.*

## 1. Verdict
**PASS.** The problem is real, and the memo's NEW numbers reproduce. But no sealed test has ever run, and the only testbed leaks fix-derived specs into the "ticket". Only 17% of public agent PRs have a ticket that predates them, under half the memo's own 40% kill line. And the seal point belongs to GitHub, Linear and Jira.

## 2. Scores
- **Wedge 4.** "Seal at assignment" is crisp, but only ticket-dispatched work qualifies: 17.4% of AIDev-pop agent PRs link an issue created before the PR.
- **Moat 2.** The product is a GitHub Action on the customer's keys, and the customer keeps the tests. Whoever owns assignment, CI and required checks can ship it.
- **Novelty 3.** Holdout sets, independent V&V and issue-to-test generation (SWT-bench) are established. Withholding the tests is a configuration choice.
- **Evidence 3.** Strong on the problem, zero on the solution. The 44.6% comes from maintainers' fix-aware tests, not from Holdout.
- **Founder fit 5.** Two engineers can run H1/H2 on CPU. Running arbitrary customer test harnesses and selling to VPs of Engineering are not $0 problems.
- **Fundability 2.** There is nothing to underwrite before H2, and the memo says H2 can kill it in three weeks.

## 3. Fatal flaws
1. **Ticket-only tests have a low discrimination ceiling, and the evidence points down.**
   - *The D "tickets" are fix-aware.* 135 of 221 D task prompts end with a templated "## Interface" section. In 61 of them, that section or a contract block names exact functions, paths and I/O (e.g. `InferEndpointTemplateVarsFromBaseURLs`, `internal/spec/spec.go`).
   - *Unspecified tickets drive the failures.* On Python tasks, confident green "done" runs fail 51.6% when the prompt has no interface section, against 28.3% when it names the interface (gap 23pp, task-bootstrap CI [7, 38]; correlational). Much of the 44.6% looks like API choices no ticket states.
   - *Labels are concentrated in hard tasks.* 21% of the 3,483 failures sit on 20 tasks that no run ever solved, and 44% on tasks solved in ≤10% of runs.
   - *False failures push the verdict back onto reading.* Even with the code visible, 24% of TestGen-LLM tests that built (75% built, 57% passed reliably) failed or flaked on accepted code. At just 5% per test, a 10-test suite flags 40% of correct patches. Adjudication then falls to an LLM reading code: the D5 reviewer tops out at 0.71–0.74 and rejects 33–36% of good work.
   - *The arithmetic.* A binary verdict has AUC = ½(1 + catch − false alarm), so H1b's pass bar (40% catch, 20% false alarm) equals 0.60. Matching the 0.74 reviewer needs catch minus false alarm ≥ 0.48. My prior on raw tickets is 15–35% catch at 10–20% false alarm, an AUC of 0.53–0.62.
2. **The seal point can't be owned.** GitHub (Issues, Agent HQ, required checks), Linear and Jira own the assignment event. Spec-first tooling (Spec Kit) already writes acceptance criteria before code, so hiding them from the agent is a flag. The "producers are conflicted" argument doesn't bind Linear, Jira or a multi-vendor forge.

## 4. Fixable flaws
- **H1 leaks.** Strip the Interface and contract sections back to the raw issue, and report the 31 of 99 D7 tasks with substantive specs separately. Every D task falls between 2026-03 and 2026-06, inside a mid-2026 writer's training window, so add a memorization canary. "Drop tests resembling hidden tests" also deletes legitimate tests built from the issue's repro.
- **H1b is confounded by difficulty.** A test that fails everything gets free "catches" on never-solved tasks. Pair passing and failing patches within contested tasks. Hand-check the false alarms, because hidden tests miss about 8.5% of incorrect plausible patches (PatchDiff).
- **The kill criteria are underpowered and inconsistent.** At 100 pairs, AUC carries about ±0.07 and paired deltas ±0.045, so "+0.04 over 0.78" cannot be tested. Use ≥250 pairs and raise H1b to ≥60% catch at ≤10% false alarm.
- **H2 is a strawman.** Add an independent, cross-family writer that sees the diff (the Verify analogue).
- **The TAM counts the wrong unit.** The billable unit is a sealed ticket. At the memo's own 19.5% link rate, GitHub SAM is about $109M (not $560M), and a 10% share is about $16M ARR (not $80M).
- **The pilot refund will trigger.** Twenty catches at the memo's own floors (3 escapes per 100 PRs × 40% catch) need about 1,670 sealed, merged PRs in 60 days.
- **H6 uses noisy labels.** The failure-report regex has precision 0.59. Use blind labels.

## 5. Overclaims
- "Hidden tests work because they are hidden." → Nothing in the data isolates hiddenness or shows that iterating "uses up" checks. The hidden tests were written with the fix in hand.
- "A withheld gate failing 44.6% of their green, confident 'done' claims indicts their product" → 44.6% is the maintainers' tests, not Holdout. Holdout's catch rate is unmeasured.
- "Those tools pick tests after reading the diff. That is the agent's own position, and our data says it catches almost nothing" → The data covers only producers' in-loop checks (within-task AUC 0.505 among confident completions). The repo's one independent judge that reads the diff scores 0.71–0.74 (D5).
- "whether they were the right tests is the signal" → The verification grade's AUC is 0.65 [0.59, 0.72], and it is itself a post-hoc read of the diff and trace.
- "56% of blind-labeled defects are… what spec-derived tests target" → These are 84 of 150 unweighted, stratified counts, and 44% of defects are CI failures. Of the 11.4% contradicted claims, 33 of 53 are CI failures.
- "Only 19.5% of 361k public agent PRs link an issue…; 84%… at least 50 words" (marked "done") → 17% of links point to issues created after the PR. A pre-existing issue covers 17.4% of PRs; a human-written one of ≥50 words covers 13.4% (Copilot 10.8%, Codex 7.0%). The 84% holds only PR-weighted on title plus body (79% of unique issue bodies). The 361k are repos with more than 100 stars.
- "29.6% of plausible SWE-bench patches behave differently" → Only 28.6% of those patches were certainly incorrect (about 8.5% of plausible patches).

## 6. Mind-changer
**A leak-free H2 at matched false alarm.**
- **Tasks and patches.** About 80 contested Python tasks, with curator sections stripped and a recall canary. Per task, 10 confident patches with green own tests (5 passing, 5 failing, from ≥3 systems).
- **Arms.** Each arm writes 10 tests: (A) sealed, from the ticket and base commit only; (B) a cross-family writer that sees this patch; (C) the ticket plus another agent's patch.
- **Scoring.** Run in the SWE-rebench images, adjudicate blind, and use a task-clustered bootstrap.
- **Fund threshold.** A reaches within-task AUC ≥0.75, A−B ≥0.05 with a lower bound above 0, and ≥50% catch at ≤10% false alarm.
- **Kill.** A−B ≤0, or A <0.70.
- **Cost.** $0 cash, but it can't run on the repo's data alone: the tickets, labels and patches are here; the task images are not.

## 7. Steal
- The headline, verified: "two of three failures pass the agent's own tests" (67.1%, 77.0%, 44.6%, +1.2pp).
- H2 as the falsifier for any "independent verification" pitch.
- Hash-committed acceptance criteria at assignment, to settle outcome-priced work and feed per-deployment track records.

```json
{"proposal": "contrarian", "persona": "dd", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 3, "founder_fit": 5, "fundability": 2}, "fatal_flaws": ["Ticket-only tests have a low discrimination ceiling: hidden tests and 61 of 221 D tickets carry fix-derived specs (Python confident-green failure 51.6% without vs 28.3% with), and AI-test false failures push the verdict onto LLM adjudication capped near 0.74", "The seal point belongs to GitHub/Linear/Jira, and only 17.4% of public agent PRs link a pre-existing issue (13.4% human-written, 50+ words), below the memo's 40% kill line"], "top_fix": "Make H1/H2 leak-free: strip curator Interface/contract sections, add a memorization canary, pair patches within contested tasks, add an independent cross-family diff-aware arm at matched false alarm", "mind_changer": "Leak-free H2 on ~80 contested Python tasks x 10 confident green-test patches: sealed AUC >=0.75, beats diff-aware by >=0.05 (lower bound >0), >=50% catch at <=10% false alarm; $0 cash but needs SWE-rebench images not in the repo"}
```
