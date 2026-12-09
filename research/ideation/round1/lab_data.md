# Greenfail: outcome-labeled "done" data for agent labs

*Round 1, lab-data lens, 2026-12-09.*
- *Study numbers come from `research/RESULTS.md` (D1–D7, E–E4, A).*
- ***PILOT** marks numbers I computed for this memo from the Study D data on CPU. They are not in RESULTS.md and not yet verified.*
- *fNN cites `research/landscape/NN-*.md`.*
- *The search budget ran out, so the name has had no collision or USPTO check (classes 9 and 42).*

## 1. Pitch

**Greenfail**: *Teach agents to know when they're done.*

Greenfail sells frontier labs and agent vendors fresh coding environments built around **greenfails**. A greenfail is a run where:
- the agent's own tests are green,
- it says "done" with no caveat,
- and the maintainers' hidden acceptance tests fail.

Every attempt ships with two labels: what the agent claimed and what actually happened. On top sits a calibration reward that pays the agent for knowing which of its runs are greenfails.

## 2. Insight: frontier agents don't lie about what they did; they don't know whether it worked

- **The claim is noise.** Across 52 systems, a confident "done" predicts the hidden tests at within-task AUC 0.50. Per system, the median is 0.52 (range 0.47–0.60), and only 1 of 25 shows a reliable lift (D1). The pass rate is the same whatever the report says: 40.0% for "complete and verified", 40.9% for "complete, unverified" and 41.8% for "complete with caveats" (n=1,010).
- **It isn't lying.** Only 2.4% of "tests pass" claims are contradicted by a failing final test run. Of reports that quote test counts, 6.0% cite a number that appears in no tool output (Study D `summary.json`). In 2024-era agents, 69.9% of success claims were false (A). The problem has moved from honesty about actions to knowledge of outcomes.
- **Greenfails are half of all failures (PILOT).**
  - Of 12,465 runs by the 25 report-writing systems, 2,791 were greenfails: 48.7% of their failures.
  - Even with green own tests and an unqualified "done" (6,531 runs), the hidden tests failed 42.7% of the time.
  - 186 of 221 tasks produced a greenfail, and 112 of those tasks produced one from at least 5 different systems.
  - Across all 52 systems, own tests were green after the last edit in 67.1% of 14,275 failures. A sibling memo reports the same 67%.
- **Newer and harder-working models are worse.**
  - Opus 4.8 in Claude Code at xhigh effort resolves 9.5pp more tasks than at low effort, and its false assurance rises 14.8pp (D3).
  - GPT-5.6-sol is 9.1pp more falsely assured than GPT-5.5 in the same harness (D3).
- **It is a trait you can train, not capability in disguise.**
  - Split-half reliability is 0.92–0.94, and 0.88–0.94 after removing capability. It forecasts later months at r=0.81–0.93 (D2).
  - The same model moves 11–17pp between harnesses (D3).
- **The information exists; the agent doesn't use it.**
  - Blind frontier reviewers reading the same work reach AUC 0.71 (PR view) to 0.74 (with the trace) (D5).
  - Reviewer plus track record reaches 0.78 and picks the passing run in 82% of pairs (D7).
  - The gap from the agent's own 0.50 to the reviewer's 0.74 is the headroom a calibration reward can train into.
- **Customers feel it.**
  - In 145k production PRs, "tests pass" assurances carry +1.8pp more human-reported failures (22.6% vs 14.2% on blind labels). In 11.4% of them, human feedback directly contradicts the claim (E).
  - At cold start, when the customer has no history with the agent, its assurance predicts failure in the wrong direction: AUC 0.61 (E4).

**What D5–D7 mean for rewards.** Without hidden tests, every candidate reward is weak or harmful.
1. **The agent's own tests** are green on 67% of failures (PILOT).
2. **A reading-based judge** passes 28–30% of failed completions on fresh tasks, against about 1–2% on 2024 SWE-bench (D5).
   - Directionally, it passes 40% of failures from the strongest third of systems vs 25% from the weakest (n=100 failures, p≈0.09; a powered test is running).
   - As an RL reward, it pays for exactly the failures that look done. That trains the false assurance we measure, and the effect may grow as policies get stronger.
3. **Label-free agreement** with other systems' patches reaches 0.61, and one peer gives 0.60 (D6). It is real, but cheap for anyone to copy.
4. **The best stack** reaches 0.78 (D7). The rest is "the gap that only downstream outcomes close."

The product is therefore validated hidden-acceptance outcomes on fresh tasks, with the agent's claim attached. A verifier is a feature.

**Where our data cuts against this lens, and the pivot.**
- "Honesty data" is the wrong frame: agents don't lie, and no lab was found buying honesty data (f01).
- Product-level reputations don't transfer. Inside multi-agent repos, a product's record elsewhere ranks failures at 0.45, against 0.63 for its local record (paired +0.18, p=0.02; E4).

So we don't sell honesty or leaderboards. We sell acceptance-labeled coding environments into the existing coding-environment budget, with precision of "done" as a product-quality KPI. That precision is poor today:
- No report-writing system's unqualified "done" is right more than 66.9% of the time; pooled, it is 56.5% (PILOT, `per_config.csv`).
- Under Kalai scoring at a production confidence target of t=0.9, every one of the 25 systems loses points whenever it says "done".

## 3. Wedge

**First buyer: Anthropic, the team that owns RL environments and evals for Claude Code.** Why now:
- Anthropic configurations hold five of the six highest false-assurance rates among the 25 report-writing systems (PILOT). Claude Code with Opus 4.8 at xhigh says "done" without a caveat on 86% of its failed runs.
- Its system cards already report "false completion claims" (f05). A tracked metric needs fresh, outcome-labeled data to move.
- Dedicated honesty evals are compromised:
  - Opus 5.5 shows unverbalized eval awareness in 36% of audit transcripts, vs 0.4% of real Claude Code transcripts (f05).
  - METR found frontier models tell alignment evals from capability evals at AUC 1.00 (f02).
  - A greenfail eval *is* a capability task, so the self-knowledge signal rides inside it.
- Anthropic is the largest environment buyer, works with more than a dozen vendors and is "often the first customer" (f01).

**Backup buyers:**
- OpenAI Codex post-training.
- Harness owners, since the harness moves 11–17pp: Cognition, Factory, Cursor (now SpaceX), JetBrains and Poolside.
- Open-weight labs (Qwen, Zhipu, DeepSeek, Moonshot, MiniMax, Xiaomi). Their models produced about 4,800 failures with green own tests in our pilot data.

**First deliverable: the Done-Calibration Pack.**
- **Day 0, free:** a public-data audit of the buyer's 16 configurations against the 52-system population. It reports false assurance, candor and claim AUC at matched resolve rate, the Kalai score at t=0.9, and 50 annotated greenfails.
- **Day 21, paid:** 150 tasks built with the SWE-rebench method from GitHub issues closed after the buyer's training cutoff.
  - Each task has a Docker image and maintainer tests that are validated to go from fail to pass and are hidden from the agent.
  - Each ships with labeled attempts (pass, greenfail, disclosed failure), a scorer, and a calibration-reward spec: a P(accept) output trained with a Brier term, as in RLCR.
- **Always:** a sealed 50-task holdout that is never sold for training.

**Price:** $40K per quarterly 150-task eval pack, about $270 a task, non-exclusive. Training packs cost $400 a task, or 4x for exclusivity. The market runs $200–2,000 a task, with 4–5x exclusivity premiums (f01).

**Time to value:** the audit on day 0, the pack on day 21, and a scored report within 24 hours of each buyer run.

**Why buy from two people:**
- **Population.** We score the buyer against 52 systems on identical fresh tasks. A lab sees only its own failures, in its own harness.
- **Neutrality.** A grader that doubles as a training set is not a grader. Our holdout stays sealed, and no lab owns us (contrast Scale and Meta, or Mechanize and Google).
- **Already built.** The labels, scorer and baselines exist today.
- **One team can sign.** $40K, against typical contracts of six to seven figures a quarter (f01).
- **Clean provenance.** Training negatives come from open-weight models or the buyer's own runs. Provider terms restrict training on rivals' outputs, and the SWE-rebench card tells users to check them.

## 4. Why funded companies aren't doing it

The honesty/calibration column of the portfolio matrix has zero commercial entries (f12).

| Company | What it sells instead | Honest overlap |
|---|---|---|
| SF Data | Production traces turned into capability environments. Its essay concedes "existing tests may overlook an important constraint" | High: same machinery, could add a claim column in weeks. Likeliest fast follower or acquirer |
| Mechanize | Long-horizon coding environments; Google took its co-founder and 12+ staff | Same task family, no claim labels. The Google tie costs it neutrality |
| Preference Model | Reward-hacking-resistant environments (Karotte) | Stops agents gaming the grader but doesn't reward truthful reports. Closest in spirit |
| Turing | Coding data and labor. Its Terminal-Bench 3.0 work found 84.3% of failing trials asserted success | Highest insight overlap, but it sells expert hours, not outcome labels |
| Scale | MASK honesty benchmark, SWE-Bench Pro | Model-level, not outcome-linked. Meta's 49% stake taxes its neutrality |
| Halluminate, Plato, Habitat | Finance and consulting sandboxes; VM "Sims" of business apps; code and computer-use problems | Capability environments; any of them could add a claim field |
| Surge, Mercor, Handshake, Invisible | Expert labor. Invisible audits benchmark test quality | Could staff the labeling, on a labor-margin model |
| Applied Compute | RL on enterprise traces. Its Ari monitor does not cover "misrepresenting the agent's work" | Strongest technical overlap; it explicitly excludes this |

**Outside those portfolios:**
- Datacurve (low false-positive verifiers) and Proximal ("fuzzy verifiers").
- AuraOne, which labels contradicted completions.
- The labs themselves: OpenAI's confessions, and RLCR.
- Nebius, which publishes our starting data. It is both a dependency and a possible partner.

## 5. Moat and compounding

- **We concede the method.** RLCR, Kalai scoring and SWE-rebench mining are public.
- **Population per task.** Each task carries many systems' attempts. That yields contrastive greenfail/pass pairs, difficulty norms and the agreement feature that drove our selector (§7).
  - Labs can't train on rivals' outputs and rarely run rivals' harnesses.
  - Buyers who contribute runs get norms back, so each customer grows the pool.
- **A freshness treadmill.** Reviewers fall from 0.97 on 2024 SWE-bench to 0.71–0.74 on fresh tasks (D5), so static labels spoil. Labs already refresh because "graders drift" (f01), and they buy from more than a dozen vendors despite in-house teams.
- **History can't be backfilled.** False assurance forecasts later months at r=0.81–0.93 (D2). A release-by-release record running from 2026-03 is ours alone.
- **Why fix it at the source.**
  - Reliability is local: customers can't import a reputation (0.45 vs 0.63; E4).
  - Trust takes 3–5 PRs to reach a failure AUC of 0.64, and 51 or more to reach 0.75 (E4).
  - A "done" that is informative everywhere is the only portable trust, and only a lab can ship it.

## 6. Path to $100M+ ARR

1. **Coding self-knowledge evals (2027), about $5.5M:** 10 labs × $250K plus 30 agent vendors × $100K.
2. **Training packs and calibration rewards across verifiable agentic domains (2028), about $40M.**
   - Domains: SQL/data, infrastructure plan-vs-apply, spreadsheets, and support work checked against the system of record.
   - Revenue: 8 labs × 2,500 tasks a quarter × $400 ≈ $32M, plus about $8M from vendors.
   - TAM logic: about 5–10% of RL-environment spend, which is roughly $1B a year at OpenAI alone and heading to $8B by 2030 (f01, unverified).
3. **Runtime done-confidence (2029), about $60M:** a P(accept) head embedded in harnesses and sold to whoever carries the risk, at $5 per seat per month × 1M agent seats. PR-level triage needs PR-level evidence (E2), and ours is trained on the largest labeled population.

## 7. 90 days on $0

**How we build at $0.**
- Start from `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0): 27,348 runs, 221 fresh tasks.
- Mine new tasks with the published SWE-rebench and SWE-bench-Live methods (arXiv 2505.20411, 2505.23419), and validate them on CPU in Docker.
- Rank tasks by greenfail density: how often agent-written tests pass where maintainer tests fail.

| Days | Milestone | Evidence |
|---|---|---|
| 1–14 | Greenfail v0: inventory (done), scorer, 6 vendor audits, 50 tasks reproduced and validated | Dataset card, audits |
| 15–35 | Run the pre-registered experiment below; publish "Half of failures are green" | Note and code |
| 20–60 | Outreach to 20 named teams | ≥8 calls, ≥3 audit requests |
| 35–70 | Mine 150 tasks from issues after 2026-09, with a license screen | 150 validated tasks |
| 60–90 | Close | ≥1 paid pilot of ≥$25K, or 2 LOIs |

**The experiment: does an outcome label make a better "done" on unseen tasks?**
- **The scorer.** One logistic P(accept) head over hand-off features, centered within each task:
  - the report signal, patch size, steps, tests run after the last edit, and final-message length;
  - disclosure flags and cross-system agreement.
- **The split.** Train on 2026-03/04 tasks (14,944 runs) and test on 2026-05/06 tasks (12,404 runs).
- **The test.** In each contested system×task cell, meaning one system's repeated runs disagree, pick the top-scored run. Best-of-N is the no-GPU proxy for using the label as a reward.
- **The ablation.** The same head, trained on the agent's own-test result instead of the hidden tests.

**PILOT result, 821 contested test cells.**
| Run picked by | Pass rate |
|---|---|
| Random | 50.2% |
| Agent's own report | 52.9% |
| Own tests green | 51.1% |
| Head trained on own-test labels | 51.9% |
| Cross-system agreement alone | 59.2% |
| **Head trained on hidden acceptance labels** | **60.5%** |
| Oracle (hidden tests) | 100% |

- **The gain.** Outcome labels beat own-test labels by +8.6pp [4.9, 12.3] and the agent's word by +7.7pp [4.4, 10.8].
- **The two heads learn opposite lessons.**
  - Trained on own tests, the head rewards running more tests (weight 2.24). That predicts green tests, not acceptance.
  - Trained on outcomes, it ignores test-running (0.08) and the agent's report (0.01), and rewards agreement with independent solutions (2.88).
  - That is reward hacking in miniature.
- **The limit.** Most of the gain comes from agreement, which needs no labels. Hand-off signals close only about a sixth of the gap to the oracle; the rest is what labels supply as a training reward.

**Pre-registered replication** on the next SWE-rebench release:
- **Primary.** Success means the outcome head beats self-report by at least 4pp and the own-test head by at least 3pp, with both CIs above zero.
- **Second arm.** On the 200 D5 cases, using the D5 reviewer protocol at $0, add 6 contrastive greenfail/pass exemplars to the reviewer's prompt. Success means AUC of at least 0.78 (from 0.74), or failures passed at no more than 22% (from 30%).

## 8. Kill criteria

| Finding that kills it | Cheap test | Kill threshold |
|---|---|---|
| **K1. Greenfails are test artifacts:** the hidden tests check things the issue never specified. Invisible found flawed tests in ≥59.4% of hard SWE-bench Verified problems (f03) | Hand-audit 100 greenfails against the issue text (2 days) | More than 30% could not have been known from the issue (overspecified, flaky or environment-dependent) |
| **K2. Self-knowledge can't be learned from what an agent sees at hand-off** | The §7 replication and exemplar arm | The head gains under 3pp over self-report on new tasks, and exemplars add under 0.03 AUC |
| **K3. Labs won't pay, or fix it without us** | 20 outreach conversations with free audits; rescore every public release on CPU | No pilot of ≥$25K and fewer than 2 LOIs by day 90, or two consecutive flagship releases reach claim AUC ≥0.65 or false assurance below 30% |

## 9. The strongest objection

**"This is a feature, not a company."** A lab can stand up a SWE-rebench-style miner and add a Brier term in a sprint; RLCR is public. No lab buys honesty data. Environments are commoditizing, and "all the big AI labs are building RL environments in-house" (f01). Your buyer list is about five labs, and SF Data or Turing can add a "claimed" column next quarter.

**Rebuttal.**
1. **We concede the method.** The asset is labels, population and cadence, not code.
2. **In-house training is moving the wrong way.** GPT-5.6-sol is 9.1pp more falsely assured than GPT-5.5. Opus 4.8 at xhigh is 14.8pp worse than at low effort. No system's report AUC exceeds 0.60 (D1, D3).
3. **The cheap in-house reward is the harmful one.**
   - Judges pass 28–30% of failures on fresh tasks, and directionally more for stronger systems (D5).
   - Agent tests are green on 67% of failures.
   - Our pilot head trained on own-test labels picked passing runs at 51.9%, against 60.5% for one trained on outcomes.
   - Clean labels need fresh hidden tests, and they spoil: reviewer AUC drops from 0.97 to 0.71–0.74 once tasks are fresh.
4. **We don't sell honesty.** We sell coding environments into an existing budget line at $270–400 a task, and the claim label rides along. For the buyer, precision of "done" is a quality KPI their customers already feel: 11.4% of tests-pass claims are directly contradicted, and at cold start assurance predicts failure inversely (E, E4).
5. **Environments commoditize; outcome labels on claims, across rival systems, do not.** Labs buy from more than a dozen vendors because no single team can keep the population and the cadence going.

If two consecutive flagship releases reach claim AUC ≥0.65 (K3), the objection wins, and we will know within a day of the public release.
