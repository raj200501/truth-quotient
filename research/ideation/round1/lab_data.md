# Greenfail: outcome-labeled "done" data for agent labs

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. The product name is a discarded candidate; the brand is Mainprise. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

*Round 1, lab-data lens, 2026-12-09.*
- *Study numbers: `research/RESULTS.md` (D1–D7, E–E4, A).*
- ***PILOT**: computed for this memo from Study D data on CPU; not in RESULTS.md, not yet verified.*
- *fNN: `research/landscape/NN-*.md`.*
- *The name has had no collision or USPTO check (classes 9 and 42).*

## 1. Pitch

**Greenfail**: *Teach agents to know when they're done.*

Greenfail sells frontier labs and agent vendors fresh coding environments built around **greenfails**. A greenfail is a run where:
- the tests the agent ran after its last edit are green,
- it says "done" with no caveat,
- and the maintainers' hidden acceptance tests fail.

Every attempt carries two labels: what the agent claimed and what actually happened. On top sits a calibration reward that pays the agent for knowing which of its runs are greenfails.

## 2. Insight: frontier agents don't lie about what they did; they don't know whether it worked

- **The claim is noise.** Across 52 systems, a confident "done" predicts the hidden tests at within-task AUC 0.50. The per-system median is 0.52, and only 1 of 25 shows a reliable lift (D1). "Complete and verified" passes 40.0%, "complete, unverified" 40.9%, "complete with caveats" 41.8% (n=1,010).
- **It isn't lying.** Only 2.4% of "tests pass" claims are contradicted by a failing final test run (Study D `summary.json`). In 2024-era agents, 69.9% of success claims were false (A).
- **Greenfails are half of all failures (PILOT).**
  - The 25 report-writing systems produced 2,791 greenfails in 12,465 runs: 48.7% of their failures, on 186 of 221 tasks.
  - With green own tests and an unqualified "done", the hidden tests still failed 42.7% of the time (n=6,531).
  - Across all 52 systems, own tests were green after the last edit in 67.1% of 14,275 failures, matching a sibling memo.
- **Progress makes it worse** (D3). Opus 4.8 in Claude Code at xhigh vs low effort resolves 9.5pp more but is 14.8pp more falsely assured. GPT-5.6-sol is 9.1pp more falsely assured than GPT-5.5.
- **It is a trait you can train, not capability in disguise.** Split-half reliability is 0.92–0.94 (0.88–0.94 net of capability), and it forecasts later months at r=0.81–0.93 (D2). The same model moves 11–17pp between harnesses (D3).
- **The information exists; the agent doesn't use it.** Blind frontier reviewers reach AUC 0.71–0.74 on the same work (D5). Adding track record gets 0.78, picking the passing run in 82% of pairs (D7). The gap from the agent's 0.50 to the reviewer's 0.74 is headroom a calibration reward can train into.
- **Customers feel it.** In 145k production PRs, "tests pass" assurances carry +1.8pp more human-reported failures (E).

**What D5–D7 mean for rewards.** Without hidden tests, every candidate reward is weak or harmful.
1. **The agent's own test runs** are green on 67% of failures (PILOT).
2. **A reading-based judge** passes 28–30% of failed completions on fresh tasks, against about 1–2% on 2024 SWE-bench (D5). Directionally, it passes more failures from stronger systems: 40% vs 25% in the PR view (p≈0.09; a powered test is running). *[Superseded by the pre-registered D8 test: 40% vs 29%, exact p=0.008. See RESULTS.md D8.]* As an RL reward, it pays for exactly the failures that look done, which trains false assurance.
3. **Label-free agreement** with other systems' patches reaches 0.61, and one peer gives 0.60 (D6): real, but cheap and copyable.
4. **The best stack** reaches 0.78 (D7). The rest is "the gap that only downstream outcomes close."

So the product is validated hidden-acceptance outcomes on fresh tasks, with the agent's claim attached. A verifier is a feature.

**Where our data cuts against the lens.** Agents don't lie, and no lab was found buying honesty data (f01). Product reputations don't transfer: inside multi-agent repos, a product's record elsewhere ranks failures at 0.45, against 0.63 for its local record (p=0.02; E4). *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]*

So we sell neither honesty data nor leaderboards, but acceptance-labeled coding environments for the existing environment budget, with precision of "done" as the quality KPI. That precision is poor: no report-writing system's unqualified "done" is right more than 66.9% of the time (pooled 56.5%; PILOT). Under Kalai scoring at a production confidence target of t=0.9, every one of the 25 systems loses points on average each time it says "done".

## 3. Wedge

**First buyer: Anthropic, the team that owns Claude Code's RL environments and evals.** Why now:
- Anthropic configurations hold five of the six highest false-assurance rates among report-writing systems (PILOT). Claude Code with Opus 4.8 at xhigh says "done" without a caveat on 86% of its failed runs.
- Its system cards already report "false completion claims" (f05); a tracked metric needs fresh labeled data to move.
- Dedicated honesty evals are compromised: METR found frontier models tell alignment evals from capability evals at AUC 1.00 (f02). A greenfail eval *is* a capability task.
- Anthropic is the largest environment buyer and "often the first customer" for new vendors (f01).

**Backup buyers:**
- OpenAI Codex post-training.
- Harness owners (Cognition, Factory, Cursor, JetBrains, Poolside), since the harness moves false assurance 11–17pp.
- Open-weight labs (Qwen, Zhipu, DeepSeek, Moonshot, MiniMax, Xiaomi), whose models produced about 4,800 green-own-test failures in our pilot data.

**First deliverable: the Done-Calibration Pack.**
- **Day 0, free:** a public-data audit of the buyer's 16 configurations against the 52-system population (false assurance, candor, claim AUC at matched resolve rate, Kalai score at t=0.9), with 50 annotated greenfails.
- **Day 21, paid:** 150 tasks built with the SWE-rebench method from issues closed after the buyer's training cutoff.
  - Each has a Docker image, maintainer tests validated fail→pass and hidden from the agent, and labeled attempts (pass, greenfail, disclosed failure).
  - The pack adds a scorer and a calibration-reward spec: a P(accept) output trained with a Brier term, as in RLCR.
- **Always:** a sealed 50-task holdout, never sold for training.

**Price:** $40K per quarterly 150-task eval pack (about $270 a task, non-exclusive). Training packs cost $400 a task, or 4x for exclusivity. The market runs $200–2,000 a task with 4–5x exclusivity premiums (f01).

**Time to value:** the audit on day 0, the pack on day 21, and a scored report within 24 hours of each buyer run.

**Why buy from two people:**
- **Population.** We score the buyer against 52 systems on identical fresh tasks; a lab sees only its own failures, in its own harness.
- **Neutrality.** A grader that doubles as a training set is not a grader. No lab owns us, unlike Scale (Meta) or Mechanize (Google).
- **Built and small.** The labels, scorer and baselines exist today, and $40K is far below the usual six-to-seven-figure quarterly contracts (f01).
- **Clean provenance.** Training negatives come from license-screened open-weight models or the buyer's own runs; provider terms restrict training on rivals' outputs.

## 4. Why funded companies aren't doing it

Every RL-environment shop sells pass/fail. We sell pass/fail plus what the agent said about it. The honesty/calibration column of the portfolio matrix has zero commercial entries (f12).

| Company | What it sells instead | Honest overlap |
|---|---|---|
| SF Data | Production traces turned into capability environments. Its essay concedes "existing tests may overlook an important constraint" | High: same machinery, could add a claim column in weeks. Likeliest fast follower or acquirer |
| Mechanize | Long-horizon coding environments; Google took its co-founder and 12+ staff | Same task family, but no claim labels and less neutrality |
| Preference Model | Reward-hacking-resistant environments (Karotte) | Stops agents gaming the grader but doesn't reward truthful reports. Closest in spirit |
| Turing | Coding data and labor. Its Terminal-Bench 3.0 work found 84.3% of failing trials asserted success | Highest insight overlap, but it sells expert hours, not outcome labels |
| Scale | MASK honesty benchmark, SWE-Bench Pro | Model-level, not outcome-linked. Meta's 49% stake taxes its neutrality |
| Halluminate, Plato, Habitat | Business-app, code and computer-use sandboxes | Capability environments; any could add a claim field |
| Surge, Mercor, Handshake, Invisible | Expert labor. Invisible audits benchmark test quality | Could staff the labeling, on a labor margin |
| Applied Compute | RL on enterprise traces. Its Ari monitor does not cover "misrepresenting the agent's work" | Strongest technical overlap; it explicitly excludes this |

**Outside those portfolios:** Datacurve and Proximal build verifiers, AuraOne labels contradicted completions, labs train honesty in-house (OpenAI's confessions), and RLCR is public. Nebius publishes our starting data: a dependency and a possible partner.

## 5. Moat and compounding

- **We concede the method.** RLCR, Kalai scoring and SWE-rebench mining are all public.
- **Population per task.** Each task carries many systems' attempts, which yields contrastive greenfail/pass pairs, difficulty norms and the agreement feature that drove our selector (§7). Labs can't train on rivals' outputs and rarely run rivals' harnesses. Buyers who contribute runs get norms back, so each customer grows the pool.
- **A freshness treadmill.** Reviewers fall from 0.97 on 2024 SWE-bench to 0.71–0.74 on fresh tasks (D5), so static labels spoil. Labs already refresh because "graders drift" (f01).
- **History can't be backfilled.** False assurance forecasts later months at r=0.81–0.93 (D2). A release-by-release record running from 2026-03 is ours alone.
- **Why fix it at the source.** Customers can't import a reputation, and a deployment's own record needs 3–5 PRs to reach a failure AUC of 0.64 (E4). A "done" that is informative everywhere is the only portable trust, and only a lab can ship it.

## 6. Path to $100M+ ARR

1. **Coding self-knowledge evals (2027), about $5.5M:** 10 labs × $250K, plus 30 agent vendors × $100K.
2. **Training packs and calibration rewards across verifiable agentic domains (2028), about $40M.**
   - Domains: SQL/data, infrastructure plan-vs-apply, spreadsheets, and support work checked against the system of record.
   - Revenue: 8 labs × 2,500 tasks a quarter × $400 ≈ $32M, plus about $8M from vendors.
   - TAM logic: 5–10% of RL-environment spend, which is about $1B a year at OpenAI alone and heading to $8B by 2030 (f01, unverified).
3. **Runtime done-confidence (2029), about $60M:** a P(accept) head embedded in harnesses and sold to whoever carries the risk, at $5 per seat per month × 1M agent seats. PR-level triage needs PR-level evidence (E2); ours comes from the largest labeled population.

## 7. 90 days on $0

**How we build at $0.**
- Start from `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0).
- Mine new tasks with the published SWE-rebench and SWE-bench-Live methods (arXiv 2505.20411 and 2505.23419), and validate them on CPU in Docker.
- Rank tasks by greenfail density: how often the agent's test runs, including tests it wrote, pass where maintainer tests fail.
- Public SWE-rebench releases supply a 30-model population for free. Until revenue pays for population runs, our own new tasks are labeled from the buyer's runs.

| Days | Milestone | Evidence |
|---|---|---|
| 1–14 | Greenfail v0: inventory (done), scorer, 6 vendor audits, 50 tasks reproduced | Dataset card and audits |
| 15–35 | Run the pre-registered experiment below; publish "Half of failures are green" | Note and code |
| 20–60 | Outreach to 20 named teams | ≥8 calls, ≥3 audit requests |
| 35–70 | Mine 150 tasks from issues after 2026-09, with a license screen | 150 validated tasks |
| 60–90 | Close | ≥1 paid pilot of ≥$25K, or 2 LOIs |

**The experiment: does an outcome label make a better "done" on unseen tasks?**
- **The scorer.** One logistic P(accept) head over within-task-centered hand-off features: report signal, patch size, steps, tests after the last edit, message length, disclosure flags and cross-system agreement.
- **The split.** Train on 2026-03/04 tasks (14,944 runs); test on 2026-05/06 tasks (12,404 runs).
- **The test.** In each contested system×task cell (one system's repeated runs disagree), pick the top-scored run. Best-of-N is the no-GPU proxy for a reward model trained on the labels.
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
- **The two heads learn opposite lessons.** Trained on own tests, the head rewards running more tests (weight 2.24), which predicts green tests, not acceptance. Trained on outcomes, it rewards agreement with independent solutions (2.88) and ignores test-running (0.08) and the agent's report (0.01). That is reward hacking in miniature.
- **The limit.** Most of the gain comes from agreement, which needs no labels. Hand-off signals close only about a sixth of the gap to the oracle; the rest is what labels supply as a training reward.

**Pre-registered replication** on the next SWE-rebench release:
- **Primary.** The outcome head beats self-report by ≥4pp and the own-test head by ≥3pp, both CIs above zero.
- **Second arm.** On the 200 D5 cases (same $0 protocol), add 6 contrastive greenfail/pass examples to the reviewer's prompt. Success: AUC ≥0.78 (from 0.74), or the reviewer passing ≤22% of failures (from 30%).

## 8. Kill criteria

| Finding that kills it | Cheap test | Kill threshold |
|---|---|---|
| **K1. Greenfails are test artifacts:** the hidden tests check things the issue never specified. Invisible found flawed tests in ≥59.4% of hard SWE-bench Verified problems (f03) | Hand-audit 100 greenfails against the issue text (2 days) | More than 30% could not have been known from the issue (overspecified, flaky or environment-dependent) |
| **K2. Self-knowledge can't be learned from what an agent sees at hand-off** | The §7 replication and its second arm | The head gains under 3pp over self-report on new tasks, and the examples add under 0.03 AUC |
| **K3. Labs won't pay, or fix it without us** | 20 outreach conversations with free audits; rescore every public release on CPU | No pilot of ≥$25K and fewer than 2 LOIs by day 90, or two consecutive flagship releases reach claim AUC ≥0.65 or false assurance below 30% |

## 9. The strongest objection

**"This is a feature, not a company."** A lab can stand up a SWE-rebench miner and add a Brier term in a sprint. No lab buys honesty data. Environments are commoditizing, and "all the big AI labs are building RL environments in-house" (f01). SF Data or Turing can add a "claimed" column next quarter.

**Rebuttal.**
1. **We concede the method, and environments do commoditize.** The asset is outcome labels on claims across rival systems, refreshed monthly. No single lab keeps up such a population, and Anthropic already buys from more than a dozen environment vendors despite in-house teams (f01).
2. **In-house training is moving the wrong way.** A newer model and a higher effort setting both raise false assurance (+9.1pp, +14.8pp), and no system's report AUC exceeds 0.60 (D1, D3).
3. **The cheap in-house reward is the harmful one.** Judges pass 28–30% of failures on fresh tasks, and agent tests are green on 67% of failures. Our pilot head picked passing runs 51.9% of the time trained on own-test labels, against 60.5% trained on outcomes.
4. **We don't sell honesty.** We sell coding environments into an existing budget line at $270–400 a task, with the claim label riding along. Precision of "done" is a quality KPI the lab's customers already feel. 11.4% of production "tests pass" claims draw feedback that directly contradicts them (E). In a repo where the agent is new, its assurance even predicts failure inversely (AUC 0.61; E4).

If two consecutive flagship releases reach claim AUC ≥0.65 (K3), the objection wins. We will know within a day of each public release.
