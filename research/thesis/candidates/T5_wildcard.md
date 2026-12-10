# T5 (wildcard): randomized trials of coding-agent configurations on the buyer's own work

Working name: Probata (rated CAUTION in `research/thesis/BRAND_CANDIDATES.md`; needs counsel clearance). Written
2026-12-10. Everything below is exploratory unless a row says otherwise. Ledger IDs refer to
`research/thesis/EVIDENCE_LEDGER.md` (as of 2026-12-10, with E8–E10).

**Why this one.** I weighed four wildcards.
- **A say-do index for harnesses.** D2 and D3 are our cleanest psychometrics (L-D-5, L-D-7), but they are
  benchmark-only. In production, early assurance does not forecast later failures (r=+0.12, L-D-5 caveat), and the
  ledger bars "FICO for agents". Arena (Alignment Index; HarnessTax, 16 Sep 2026) is a quarter away. No relying party
  exists (AUDIT_DIGEST F13).
- **Randomized delegation for customer service.** The gap is narrower (AUC 0.65, L-F-1), and the earlier proposal
  died on F17, F18 and F20.
- **Underwriting data.** No payer (F13), labels are review comments, not losses (F5), and AIUC, Armilla and Munich Re
  hold the channel.
- **Randomized trials of agent configurations, my pick.** It reuses the one design that held inside one organisation,
  randomization (L-E10-4). Its pre-registered evidence (D8) attacks the closest competitor's method. It is paid from
  agent spend, which moved to usage pricing in 2026. No VC-backed company here randomizes live agent work. Overclaiming
  survives as a metric reported for each arm.

## 1. One sentence
Platform-engineering leads who pay for more than one coding agent, model or effort setting buy a randomized trial on
their own dispatched work. It tells them which configuration yields more merged, un-reworked PRs per dollar. Why now:
agent pricing moved to usage in 2026, and today's answers rest on agents' claims (chance, L-D-1), records from other
repositories (chance, L-E2-2) or AI grades, which favour stronger agents' failures (L-D8-1).

## 2. The wedge product
**What ships in 90 days.** A self-hosted GitHub App and Action that sits where agent work is dispatched: issue
assignment, Agent HQ, and the Copilot coding agent, Codex and Claude Code workflow triggers. It is metadata-only, with
no code egress (R7), and advisory: it never blocks a merge (R15).

**Who installs it.** The platform or developer-productivity team, on 1–3 repositories with steady dispatched agent
work: dependency bumps, test writing, CI fixes, small issues.

**Day 1.** The buyer names two arms (current agent vs a candidate, two effort settings, or two models in one harness)
and the eligible work classes. The app assigns each task at random, stratified by repository and work class, and
logs the probability and configuration stamp. It records outcomes the agent cannot write about itself: merged within
14 days, changes requested by a non-operator, a follow-up fix or revert within 30 days (R3), reviewer minutes, and
token cost. It also reports each arm's "tests pass" assertion rate (R6). It never uses the agent's claims or an AI
grader as the outcome.

**Day 30.** An interim report for each arm, with confidence intervals, a power line ("about N more tasks to detect a
4-point merge difference") and a stopping rule fixed in advance.

**Day 90.** A pre-registered decision: keep, switch, split by work class, or "no detectable difference: choose the
cheaper arm" (non-inferiority), with cost per merged, un-reworked PR for each arm. It proves whether teams accept
random dispatch, whether their volume powers a decision, and whether the randomized ranking differs from the AI-graded
replay ranking the buyer could have bought.

## 3. Buyer and budget line
- **Title.** Head of Developer Platform or Developer Productivity; the VP of Engineering signs.
- **Budget.** AI developer tools (seats plus tokens), the line the trial optimizes (note 11 §11).
- **What they pay for today instead:** AI-impact dashboards (Jellyfish, median about $35K a year, unverified;
  LinearB $29–59 and Swarmia $45–55 a seat a month; ECONOMICS §5), Faros's AI-graded replay, vendor proofs of concept,
  developer surveys and free leaderboards.

## 4. Why now (dated events only)
- **4 Feb 2026:** GitHub Agent HQ adds Claude and Codex beside Copilot, so one issue can go to several agents.
  Randomizing at dispatch becomes a setting, not an integration project.
- **Feb–Mar 2026:** one product's failure-report rate roughly doubled across 700+ repositories (L-E4-5). A one-off
  bake-off goes stale.
- **Apr–Jun 2026:** Copilot moved to usage-based billing (ECONOMICS §5). Jellyfish reports price rises in Q2 2026
  (vendor claim).
- **13 Aug 2026:** a16z backs Vals as an "independent scorekeeper".
- **16 Sep 2026:** Arena's HarnessTax: the same model costs up to 5x as much depending on the harness (note 02).
- **15 Oct and 24 Nov 2026:** Faros ships replay-based routing, scored by an execution-free AI evaluator. Buyers
  already pay to choose configurations, by a method D8 questions.
- **28 Oct 2026:** agents started over 40% of GitHub PRs, 110M in September (Octoverse).

## 5. Evidence
| # | Claim (pitch-safe) | Source | Caveat |
|---|---|---|---|
| 1 | On 221 fresh 2026 tasks, 52 systems' confident "done" predicted hidden tests at chance (AUC 0.50). Agents' reports cannot rank agents. | L-D-1 | Benchmark, not production. |
| 2 | Pre-registered, 138 tasks: a blind AI reviewer rated a strong agent's failure 7 points more likely to pass than a weak agent's (p<0.001), and was fooled 40% vs 29% (exact p=0.008). AI-graded bake-offs flatter the stronger agent's failures. [Superseded: D8 used one reviewer model family on benchmark tasks and tested no vendor's product; D9 did not find this pattern at the system level (RESULTS.md D9).] | L-D8-1, L-D8-2 | One reviewer family. Strong agents' failures may be nearer misses. The fooled gap is p=0.055 without the reviewer's own family. Faros's evaluator is untested by us. |
| 3 | The same reviewer scores 0.97 on 2024 SWE-bench and 0.71–0.74 on fresh tasks. | L-D5-3, L-D5-1 | Memorization is inferred. |
| 4 | At a fixed model, the harness moved false assurance by 11–17 points in three of four contrasts, two of them at equal resolve. Effort moved it +14.8 in one model and −11.6 in another. Configuration must be measured on the deployed system. | L-D-7, L-D-12, L-IMP-11 | Benchmark, conditional on a report. One contrast reverses over all failed runs. |
| 5 | A product's cumulative record elsewhere predicted failures in a given repository at chance (0.50). | L-E2-2, L-IMP-12 | A recent record carries drift (L-E4-5). |
| 6 | About a third of failure-report variance belongs to the repository, about 6% to the product. Comparing agents across teams mostly compares teams, so randomize within repositories. | L-E4-1 | Six products. Product differences may also be small (risk 2). |
| 7 | In replay, randomly assigned PRs failed at 0.98–0.99 times the rate of the same organisation's reviewed PRs: the groups were balanced. | L-E10-5; `E10_verify.md` may-claim 6 | Exploratory. Per organisation 0.72–1.21. |
| 8 | Inside one organisation, only a random lane sized by the reviewed PRs held its budget in expectation (30 of 32 organisations). Record and network lanes did no better than random. | L-E10-4, L-E8-5, L-IMP-13 | Exploratory replay on a reused quarter. In one realized draw about 6 organisations went over. |
| 9 | No public organisation had more than 4,090 PRs in a 56-day window. Nothing holds under about 800 PRs a quarter. | L-E8-2; `E10_verify.md` may-not-claim 8 | Public repositories only. |
| 10 | "Tests pass" assurances came with 1.8 points more human-reported failures (2.1 on the precise label). An arm's overclaim rate is a cost signal. | L-E1-1, L-E1-2 | Observational. +0.2 to +0.5 on third-party reports. |

## 6. The frontier asset
1. **A result against the incumbent method.** D8 (pre-registered) shows reading-based grading favours stronger agents'
   failures, which is exactly the comparison a bake-off makes (row 2). Faros's evaluator reads code rather than running
   it. No one else holds a pre-registered result on this.
2. **The design lesson from E2–E10.** Inside one buyer, records, network thresholds and AI silence fall to chance or
   near it (L-E8-5, L-E9-3). Randomization held (row 8).
3. **A randomized outcome panel.** Configuration-stamped head-to-heads on real repositories. It cannot be backfilled:
   replay is not randomized, and dashboards are confounded by where each agent works (row 6). Vendors randomize only
   their own harness; Cursor A/B-tests its harness on its own traffic (note 07).

**Hard to copy?** The math takes a quarter. Neutrality is harder: GitHub owns Copilot, Atlassian owns DX and ships
Rovo Dev, OpenAI owns Statsig and Codex, and Datadog owns Eppo. Neutrality is a position, not a moat.

## 7. Competitive map (offerings checked 2026-12-10)
| Company | What it does | What T5 adds | Copy speed |
|---|---|---|---|
| Faros AI | Time Machine replays merged work across model, harness and effort, scored by an AI evaluator that reads code (24 Nov 2026). Routing uses merge, rework and incident data observationally (15 Oct 2026). | Live random assignment; outcomes, not AI grades | 1–2 quarters; it owns a routing gateway |
| GitHub Agent HQ and Copilot metrics | Several agents per issue; review-outcome metrics (17 Nov 2026) | Neutrality; logged randomization; rework and reverts | Fast, but it sells Copilot |
| Jellyfish AI Impact | Side-by-side tool comparison on adoption, cost and impact | Causal, within-repository | Medium; no dispatch hook |
| DX (Atlassian) | Throughput, quality and cost for agentic development | Neutrality; randomization | Medium; conflicted by Rovo Dev |
| LaunchDarkly AgentControl | Production experiments across models and prompts; Agent Optimization beta (29 Jul 2026) | Coding-agent dispatch with review and post-merge outcomes | Medium; closest method |
| Vals AI (a16z) | Independent and custom benchmarks | Live work in the buyer's repositories | Medium |
| DIY benches (SelfBench, ServiceNow, Databricks) | Merged PRs turned into hidden-test tasks | Review burden, rework and cost on live work | Already in-house |
| Arena | Model index on its own traffic; HarnessTax | The buyer's own configurations | Medium |

## 8. What the VCs' portfolios are not doing
From notes 06 and 12:
- **Arena** (Lightspeed, Khosla, a16z, Felicis, Kleiner) rates models on its own traffic.
- **Judgment Labs** (Lightspeed, Greenoaks), **Raindrop** (Lightspeed, CRV, YC), **Laminar** (YC), **Braintrust**
  (a16z, ICONIQ, Greylock, Elad Gil) and **LangSmith** (Benchmark, Sequoia, Amplify) judge each tenant's traces with
  LLM judges (note 17).
- **Patronus**, **HUD**, **Applied Compute** (Kleiner, Elad Gil, Lux), **Prime Intellect** (Founders Fund, Radical),
  **Proximal** and **Mercor** (General Catalyst, Felicis) and **Preference Model** (a16z) build lab environments and
  data.
- **Goodfire** (Menlo) and **Irregular** (Sequoia, Redpoint) work inside models or on attacks. **AIUC** (NFDG)
  certifies pass/fail. **Vals** (a16z) benchmarks offline.

**The gap.** None randomizes a buyer's live agent work between configurations and measures what happened afterwards.
Most rely on LLM judging, which D8 shows tilts toward stronger agents. [Superseded: D8 used one reviewer model family on benchmark
tasks and tested no vendor's product; D9 did not find this pattern at the system level (RESULTS.md D9).]
Least-conflicted leads: Redpoint, Conviction
(check Trajectory first), NEA, Bessemer and Basis Set (note 12 §6).

## 9. Moat and network effects, honestly
- **Do-it-yourself is the main threat.** E10 shows one large organisation can run its own random lane; a two-arm trial
  is simpler still, and ServiceNow and Databricks already built private benches.
- **Inside one buyer, a network adds little.** Product records from other repositories predict at chance (L-E2-2), and
  repository dominates product (L-E4-1). Pooled results will not rank agents inside your repositories.
- **Where it may add something:** recent cross-customer results flag product-wide shifts (L-E4-5; T4's ground);
  shrinkage priors may shorten trials for 800–2,000-PR organisations (unproven); a neutral published panel of "which
  configuration pays on which work class" may sell (unproven).
- **Instead of a moat:** neutrality, the dispatch integration, and a randomized panel that accrues from the first
  trial. If DX, Jellyfish or Faros add live randomization with outcome labels, this is a feature (F1).

## 10. Business model and numbers
ECONOMICS.md models T1 and T2, not this product. Every number here is an **Assumption** unless cited.
- **Pricing.** Flat, never per PR (R9). An advisory two-arm trial costs $15K for 60–90 days, inside the audits'
  $10–15K pilot band (R1). Continuous trials (a rolling challenger, re-run on each vendor model change) cost $40–60K a
  year per organisation; anchors are Jellyfish's unverified median of about $35K and the simulated buyer's $40K
  (ECONOMICS §5).
- **Volume a customer needs** (my arithmetic, 80% power, two-sided 5%):
  - A 4-point merge-rate difference at a 74.5% base needs about 1,860 tasks per arm (3,700 in total).
  - A 2.5-point failure-report difference at an 8% base needs about 1,580 feedback PRs per arm; at 48% feedback,
    about 6,600 tasks.
  - So a one-quarter decision needs about 1,250–2,200 dispatched agent PRs a month: the same large organisations as
    T1 (row 9).
- **Value.** Cost spreads between configurations are large: up to 5x by harness (Arena) and about 10x across models
  (Faros page). If a configuration 30% cheaper proves non-inferior on $300K a year of agent spend (Assumption), the
  buyer saves $90K against a $50K fee. Jellyfish's figure of about $18 of AI spend per merged PR (ECONOMICS §2.1) means
  only large customers spend $300K. Avoided rework is worth about $50 a review (ECONOMICS item 4, Assumption).
- **Market (Assumption, unsourced).** 1,000–3,000 organisations dispatching 1,250+ agent PRs a month, at $50K each:
  $50–150M serviceable.

## 11. Top 5 risks, each with a kill criterion
1. **Teams refuse random dispatch.** Kill if fewer than 3 of the first 15 qualified platform leads agree to randomize
   at least 30% of eligible dispatched work.
2. **Differences are too small to detect at a buyer's volume.** E4's product share is about 6%.
   - Kill if, in the $0 power study (§12), fewer than 25% of AIDev owners with 2+ products and 1,000+ PRs a quarter
     show a within-repository product difference of at least 4 points in merge or rework.
   - Kill also if both first pilots end with a 90-day CI half-width above 4 points.
3. **AI-graded replay is good enough.** Kill if, on D data and in pilots, replay rankings of configurations match
   randomized or hidden-test rankings in at least 80% of pairs.
4. **Incumbent copy.** GitHub or Faros could ship live randomized assignment with post-merge outcomes. Kill as a
   standalone company if either does so before we have 3 paying customers. The machinery then folds into T1.
5. **No willingness to pay.** Kill if less than $25K is collected in cash by day 90 (AUDIT_DIGEST R13 M3).

## 12. 90-day plan
- **Weeks 1–3 ($0, pre-registered, existing data).** An AIDev power study: within-organisation and within-repository
  product differences in merge, rework and failure report, and the minimum detectable effect by organisation size. A D
  re-analysis: how often the existing blind-review scores rank two systems differently from hidden tests on the same
  tasks.
- **Weeks 2–8.** 20 conversations with platform leads paying for 2+ agents (Agent HQ users, Jellyfish multitool
  customers). Ask for consent to randomize, a $15K advisory trial, and which decision it would change: a renewal, a
  default model or an effort setting.
- **Weeks 6–13.** Run 1–2 advisory trials, with a day-30 interim, reviewer minutes and 30-day follow-up fixes.
- **What changes the plan:**
  - Small differences: sell non-inferiority on cost, not "find the best agent".
  - Buyers refuse to randomize across vendors but accept it within one: narrow to a canary for model and effort
    changes.
  - D shows replay rarely mis-ranks: drop the anti-replay pitch.
  - Nobody randomizes: merge into T1, whose random lane is the same machinery.

## 13. Needs proof
| Claim we would like to make | Experiment that would settle it |
|---|---|
| Configurations differ detectably inside one organisation | The $0 AIDev power study, then two pilots |
| AI-graded replay mis-ranks configurations | D ranking-flip re-analysis; replay vs randomized outcomes on one work class in a pilot |
| Cheaper configurations are often non-inferior | Five or more trials with pre-registered margins |
| Reverts and follow-up fixes differ by configuration | Pilot with 30-day post-merge labels and 200 hand labels (R3) |
| An arm's overclaim rate predicts reviewer time | Pilot regression of reviewer minutes on assurance rate |
| Developers do not resist or game random dispatch | Pilot override and reassignment rates for each arm |
| Cross-customer priors shorten trials for 800–2,000-PR organisations | Empirical-Bayes backtest after 10+ customers |
| The design transfers to customer service | A random human holdout per intent in one support pilot (R14); the gap there is narrower (L-F-1) |
