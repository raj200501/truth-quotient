# Holdout (contrarian): GP audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Numbers recomputed from `data/cache/D/all.jsonl`, the AIDev parquet files and the results JSONs. Competitors checked on primary pages on 2026-12-09. The search budget ran out, so Greptile TREX's description is unverified.*

## 1. Verdict

**PASS.** The data shows agents' own tests are weak, not that sealed tests work. Withholding tests is a toggle that GitHub, CodeRabbit or my RL-environment company could ship within a quarter. The proposal's own 19.5% issue-link rate shrinks its GitHub market to about $110M.

## 2. Scores

| | Score | Justification |
|---|---|---|
| Wedge | 6 | Crisp and falsifiable, but it covers only work that starts from a ticket. The fallback, tests written at PR time, is the incumbents' product |
| Moat | 2 | Suites are per customer, and the proposal's "reliability is local" argument applies here too. Only an adjudication corpus might compound |
| Novelty | 3 | Tests from issues are a 2024 patch filter (SWT-bench). Kiro turns specs into tests (Nov 2025). TestSprite and RL-environment companies already write tests from tickets |
| Evidence | 4 | The verified numbers describe the problem, not the product. H1 and H2 have not been run |
| Founder fit | 6 | H1–H3 cost $0 and fit their skills. Sandboxing enterprise repos and selling to DevEx teams are untested |
| Fundability | 3 | Crowded, well-funded category, with no product data and no customers |

## 3. Fatal flaws

1. **Sealing is a setting, not a company.**
   - GitHub's Agent HQ assigns issues to Claude, Codex and Jules. It added "a code review step" to Copilot's agent and "branch controls" over CI for agent code.
   - A test ref the agent cannot read, run as a required check, is a quarter's work for GitHub, which is no conflicted producer.
   - CodeRabbit connects "Jira and Linear for issue tracking and planning" and generates "test scenarios from PR changes", and charges $1–3 per review.
   - TestSprite ($6.7M seed): "point it at your PRDs and tickets."
   - My RL-environment company already sells labs hidden tests written from issues.
   - §6 never treats GitHub as a rival to Holdout and omits Kiro, TestSprite and the RL-environment companies.
2. **There is no venture-scale market on the proposal's own numbers.**
   - 19.5% of public agent PRs link an issue (I reproduced this), under half the proposal's own 40% kill line.
   - Background agents link least: Codex 9%, Devin 9%, Jules 8%, Cursor 7%. Jira and Linear tickets are invisible in this data, so these are floors.
   - Applying the rate gives $567M × 19.5% ≈ $110M, or about $160M across all code hosts. A 10% share is about $16M ARR.
   - The $1B case rests on expansion into SQL, infrastructure and settlement, with no evidence. The likely exit is a tuck-in.
3. **An information ceiling, fatal unless H1b passes.**
   - Maintainers write hidden tests knowing the fix. Holdout's writer sees only what the agent saw.
   - SWE-bench Verified annotators flagged 38.3% of issues as underspecified and 61.1% of tests as possibly unfair. SWE-rebench is mined automatically, so part of the 44.6% figure is a gap between ticket and test that no ticket-only writer can close.
   - Those cases go to adjudication, whose inputs score 0.61 (consensus) and ≈0.50 (record within a repo).

## 4. Fixable flaws

- **H1 is underpowered.** 200 cases can't resolve +0.04; D5's paired difference of +0.035 had a CI of [−0.008, +0.082]. **Fix:** make H1b the pre-registered primary test.
- **Contamination.** The tasks date from 2026-03 to 2026-06, which may fall inside the test writer's training window. **Fix:** use only tasks created after the writer's cutoff.
- **H2 is a strawman.** "The same writer, shown the patch first" is not CodeRabbit Verify. **Fix:** run Verify (free in beta) and an independent, cross-family writer that sees the diff.
- **A hash proves the tests were not changed, not that they stayed secret.** A check that runs on every push becomes an in-loop oracle. **Fix:** store test bodies off-repo, run them on an isolated runner only at "ready for review", and release only the failing assertions.
- **Price.** $4 per ticket costs more than a full CodeRabbit review ($1–3), which includes unit tests. **Fix:** charge per confirmed catch.

## 5. Overclaims

- **"Green tests add 1.2pp to the pass rate of a bare confident 'done'."** This compares the subset (55.4%) with the 11,768-run set that contains it (54.2%). Against the other 3,959 confident completions, the lift is +3.6pp. Across all runs, green passes 51.1% vs 39.3% for not green, +11.8pp.
- **"That is the agent's own position, and our data says it catches almost nothing."** That data covers only the agent's own tests. D5's independent diff reader scores 0.71–0.74, against 0.52–0.58 for the agent's test results. No independent tester that sees the diff has been measured.
- **"A withheld gate failing 44.6% of their green, confident 'done' claims".** 44.6% is the hidden tests' failure rate. At the 40% catch kill line, Holdout fails about 18%.
- **"Only 2.4% of 'tests pass' claims contradict the agent's own logs."** Another 10.7% are unsupported, and 44% of labeled production defects (66/150) are failing tests or CI.
- **"56% of blind-labeled defects… is what spec-derived tests target".** These are unweighted counts from a sample weighted toward failures, and "wrong approach" is design feedback. Tests can address 42% (63/150).
- **"whether they were the right tests is the signal".** The reviewers' verification grade scores 0.65, below their verdict (0.74).
- **"$560M on GitHub".** This omits the proposal's own 19.5% issue-link rate: ≈$110M.

## 6. What would change my mind

Run H2 on ≥1,000 patches from tasks created after the writer's cutoff. Sealed suites must catch **≥40% of confident failures whose own tests were green**, while flagging **≤10% of passing patches**. They must also beat the best independent tester that sees the diff by **≥10pp at the same false-alarm rate**, with a CI that excludes zero. Above that, I'd take a second meeting at MAYBE.

## 7. What I'd steal

- **For my RL-environment company:** sealed tests, agent patches and merge verdicts add up to SWE environments grounded in enterprise work. Offering sealed suites would be a way to acquire those traces.
- **For my eval company:** the holdout rule (the system being optimized never sees the grader), applied to CI, plus the 67% / 44.6% statistics for its marketing.
- **For any pitch anchored on tickets:** check the issue-link rate before sizing the market.

```json
{"proposal": "contrarian", "persona": "gp", "verdict": "PASS", "scores": {"wedge": 6, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 6, "fundability": 3}, "fatal_flaws": ["Withholding tests is a toggle GitHub or CodeRabbit can ship within a quarter, and per-customer suites do not compound", "With 19.5% of agent PRs linking an issue, GitHub TAM is about $110M and a 10% share is about $16M ARR", "A writer that sees only the ticket lacks the maintainer knowledge behind hidden tests"], "top_fix": "Benchmark against real testers that see the diff, on tasks created after the writer's cutoff", "mind_changer": "Sealed suites catch >=40% of confident failures with green own tests, flag <=10% of passing patches, and beat independent diff-aware testers by >=10pp"}
```
