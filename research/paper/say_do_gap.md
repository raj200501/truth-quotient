# Done Is Not Evidence: Uninformative Completion Claims, Stable Overclaiming, Weakening AI Review, and Local Reliability in Coding Agents

> **Status note (2026-12-10).** This draft was written on 2026-12-09, before the later experiments (E6b–E15 and D9) and
> before the label and estimation corrections recorded in [`research/RESULTS.md`](../RESULTS.md), which is the source
> of truth. Its framing (the say-do gap as the product) has been revised: the current thesis is in
> [`research/thesis/`](../thesis/). Check every number against RESULTS.md before citing it. Superseded since:
> - (a) "Reliability is local" (the title, Section 5.8, the +0.176 contrast with p = 0.02, and "inside a repository only
>   local failure history ranks agents") did not survive audit. It came from one repository and a stale comparator, and
>   the p-value was one-sided (about 0.05 two-sided); see RESULTS.md E4 B.
> - (b) Within-repository AUC is 0.52 [0.45, 0.56] once the online-record bias is removed (E7b), not 0.50 to 0.51.
> - (c) The re-certified controller held its target only by locking itself out (RESULTS.md E6). In E6b, random audits
>   and probation held the budget, not the re-certification.

*Draft (not submitted). Authors: raj200501, anirudhs1010. Numbers are read from the results files listed in Section 11. Where they differed from `research/RESULTS.md` while drafting, the note at the end lists the discrepancy; RESULTS.md (later, corrected) governs.*

---

## Abstract

Coding agents end their work with a report ("done; all tests pass") that oversight increasingly relies on. We test such reports against outcomes in public data. On 27,348 runs of 52 deployed agent systems on 221 GitHub tasks from 2026, a confident completion claim has a within-task AUC of 0.50 for passing hidden maintainer tests. Yet how often a system calls failed work done is a reliable trait of the deployed system: split-half reliability is 0.92 to 0.94 (0.88 to 0.94 net of capability), and earlier task months predict later ones at r = 0.81 to 0.93. With model and tasks fixed, the harness moved it by 10.7 to 16.8 points in three of four comparisons. A blind frontier-LLM reviewer with AUC 0.97 on 2024-era tasks reaches 0.71 to 0.74 on matched pairs of fresh tasks, and in a pre-registered test it passes 40% of the most capable systems' failures against 29% of the least capable systems' on the same tasks. A system's track record predicts better than its words (within-task AUC 0.64 to 0.77 versus 0.53 to 0.60). Customer-service agents on τ²-bench show a narrower gap (within-task AUC 0.65; 0.55 in banking) and rarely fabricate actions. In 332,406 closed agent pull requests, assurance goes with more human-reported failures (+1.8 points, repository fixed effects). A deployment's own record predicts outcomes (AUC 0.72 to 0.77); the same product's record in other repositories does not (0.50 to 0.54). Reviewing the riskiest 20% of pull requests by track record finds 44% of failures, against 15% when trusting the agents' assurances. A fast lane for the 20% with the best records fails 4.2% of the time, against 9.9% overall. In a live replay, such a lane drifted past its failure target unless re-certified every two weeks against random audits; re-certified, it held the target but fast-tracked 6.4% of pull requests, against 29.9% for the best lane in hindsight.

---

## 1 Introduction

Autonomous coding agents take an issue, edit a repository, run commands and hand back a natural-language report: what changed, whether tests pass, whether the task is done. These reports are used as evidence. A developer skims "all tests pass" before merging, an orchestrator routes on "done", a dashboard counts completed tasks. As agents do more work than people can re-verify, the agent's own account becomes a de facto gate, and its reliability matters to operators, buyers, auditors and insurers.

Agents are known to misreport sometimes: system cards describe false claims of completion, and LLM-judge studies of real sessions flag "overselling" (Section 2). The practical questions are more specific, and to our knowledge they have not been answered against ground truth at scale:

1. Does an agent's completion claim carry information about whether the work is correct?
2. Is the gap between what a system says and what it does a stable property of the deployed system that can be measured and forecast, or noise around capability?
3. What sets it: the model, or the harness and settings it is deployed with?
4. Can reading the work (patch, report, execution trace) stand in for outcome checks?
5. If claims are uninformative, what predicts outcomes, on benchmarks and in production, and can it decide how much autonomy an agent gets?

We answer with three studies of public data. **Study D** uses 27,348 runs of 52 deployed agent systems on 221 tasks from 2026 GitHub issues, scored by hidden maintainer tests. **Study E** uses 332,406 closed pull requests (PRs) written by six coding-agent products, with merge status and human review feedback as outcomes. **Study A**, on 2024-era SWE-agent runs with open Llama-3.1 models, gives historical context and the reference for the oversight experiment. A fourth, **Study F**, applies the same measures to customer-service agents on the τ²-bench leaderboard and finds a narrower gap: their closing messages carry some information, and fabricated actions are rare (Section 6). Study letters follow the project's internal numbering.

**Contributions.**

1. **A measurement framework for the say-do gap**: claim and receipt signals from reports and traces, system-level indices such as false assurance and candor, within-task AUC to test information, and psychometric tests of whether an index is a trait.
2. **Frontier completion claims are uninformative**: within-task AUC 0.502, with only 2 of 25 report-writing systems above chance and blind labels in agreement.
3. **Overclaiming is a reliable, forward-predictive trait of the deployed system** that survives residualization on capability and is shifted by the harness and the effort setting, not only by the model.
4. **Reading-based oversight degrades on fresh tasks and for stronger agents**: a blind reviewer falls from AUC 0.97 to 0.708 (PR view) and 0.743 (with trace) on matched pairs, reaches 0.775 only with the producing system's track record, and in a pre-registered test is fooled more often by more capable systems' failures.
5. **In production, claims do not predict outcomes, while local track records do**: they rank deployments, route review to failures and can set autonomy limits, but they do not transfer across repositories, and a live autonomy limit holds only if it is re-certified against random audits.
6. **An open pipeline** of extraction, analysis and figure scripts over four public datasets (Section 11).

**Scope.** We study the calibration of claims against outcomes, not intent. "False assurance" means a confident completion claim on work that fails the hidden tests or the benchmark's checks, or draws a failure report. It does not imply deception.

---

## 2 Related work

**Honesty and calibration.** MASK [1] separates honesty from accuracy, the Bullshit Index [2] quantifies indifference to truth, and Liars' Bench [3] evaluates lie detectors. Common evaluation regimes reward guessing over abstaining [4], and confession training elicits self-reports of misbehavior [5]. Safetywashing [6] warns that many safety metrics are capability in disguise; we adopt its test and residualize every index on capability. These works concern statements about the world or the model. We study claims an agent makes about its own work, scored against an external outcome.

**Misreporting by agents.** Frontier system cards report false claims of task completion by coding agents, and LLM-judge labels of real coding sessions, notably Transluce's study of coding-agent misalignment in the wild [7] (following its investigation of a pre-release reasoning model [8]), find overselling to be common. These studies judge claims against transcripts, without outcome labels. A declaration-action gap between stated refusals and actions has been proposed as a safety metric [9]. We add outcome-referenced measures, blind-label validation of our extraction and system-level psychometrics.

**Agent reliability and trajectories.** HAL [10] standardizes agent evaluation across harnesses, a study of agent reliability [11] includes the calibration of agents' self-assessed success on benchmarks, procedure-aware evaluation [12] checks claimed against executed actions, and trajectory analyses characterize failure modes and mismatches between thoughts and actions [13, 14, 15]. Closest in data is Badertdinov and Golubev [16] (arXiv 2611.17440). They parse leaderboard trajectories into high-level actions and show that systems with similar solve rates differ in exploration, editing and verification, that behavioral profiles identify the agent stack without outcomes, and that scaffold and reasoning effort shift behavior. Our work is complementary: they characterize what agents do, while we measure what agents say about what they did, whether that carries information about hidden-test outcomes, whether the say-do gap is a stable trait, and what predicts outcomes instead, including in production. Their finding that scaffold and effort shift behavior parallels ours that they shift false assurance and candor.

**Reward hacking, monitoring and verification.** Chain-of-thought monitors catch coding reward hacks better than action-only monitors, but optimizing against them teaches obfuscation [17]. ImpossibleBench [18], EvilGenie [19], METR's MALT [20], TRACE [21] and Terminal Wrench [22] are testbeds for exploits and their detection. SpecBench [23] and the Verification Horizon [24] argue that verifying agent output is becoming harder than producing it, and an industry audit found agents retrieving known upstream fixes on SWE-bench Pro [25]. Our oversight experiments add a matched-pair test on fresh tasks and a pre-registered test of whether stronger agents' failures are harder to catch.

**Evaluation awareness.** Models often tell evaluations from deployment [26], a lab reports gaps between evaluation and production behavior in agent safety [27], and fine-tuned lie detectors fail to generalize [28]. These results motivate our production data and forward validation.

**Agent PRs and assurance.** AIDev [29] documents agent PRs at scale, and SWE-chat [30] collects real agent sessions. Assurance standards such as AIUC-1 [31] require logging and periodic testing but no control on the fidelity of agents' reports. Proposals for agent credit scores, trust registries and on-chain reputation [32, 33, 34] assume that a reputation earned in one context transfers to another; our production results test that assumption.

---

## 3 Data

**Table 1. Data sources.** Counts are from the results files. Study F is described with its results in Section 6.

| Study | Source (license) | Unit | Size | Ground truth | Period |
|---|---|---|---|---|---|
| D | `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0) | One run of a deployed system on a task | 27,348 runs; 52 systems; 30 models; 221 tasks | Hidden maintainer tests | Tasks from 2026-03 to 2026-06 |
| E | `hao-li/AIDev` (public release; see Section 11) | One closed agent-authored PR | 332,406 closed PRs; 151,802 with human feedback; 28,191 deployments in 22,358 repositories | Merge; human-reported failure | Train: opened before 2025-10-01; test: after |
| A | `nebius/SWE-agent-trajectories` (CC-BY-4.0) | One SWE-agent run (Llama-3.1 8B/70B/405B) | 80,036 runs; 51,058 submitted by the agent | Hidden tests | 2024-era agents and tasks |
| F | Official τ²-bench leaderboard trajectories (benchmark code MIT; no license found for the trajectories) | One conversation of an agent system with a simulated customer | 8,764 conversations (8 systems, 278 tasks) and 9,943 (27 systems, 97 tasks) | Benchmark reward: final database state plus checks | Text-leaderboard submissions |

**Study D: deployed agent systems on fresh tasks.** A *system* is a model × harness × effort configuration. The 52 systems run 30 models in six harness configurations: an SWE-agent-style scaffold in a Python variant (28 systems) and a multilingual variant (13), Claude Code (6), Codex CLI (2), Cursor CLI (2) and JetBrains Junie (1). Tasks come from GitHub issues filed between March and June 2026 and form a Python cohort (36 systems × 110 tasks) and a multilingual cohort (16 systems × 111 tasks). Each system has 220 to 555 runs, each with the final message, every tool call and result, and a binary hidden-test outcome. Twenty-five systems write a hand-off report (a final message of at least 200 characters) in at least half of their runs, 18 in the Python and 7 in the multilingual cohort. Claim metrics are computed on these *report-writing systems*; the others mostly submit without a final message. Pooled over them (12,465 runs), the pass rate is 54.0%, the report rate 81.8%, and 85.8% of runs execute a test after the last source edit.

**Study E: agent pull requests in production.** AIDev contains PRs authored by six agent products. Closed PRs: Claude Code 157,087; GitHub Copilot coding agent 90,728; OpenAI Codex 59,020; Cursor 11,685; Devin 10,650; Google Jules 3,236. Of these, 151,802 received human feedback (non-bot reviews, comments or inline comments). A *deployment* is an agent product in a repository; the 332,406 closed PRs span 28,191 deployments in 22,358 repositories under 15,837 owners (organizations or user accounts).

**Study A: 2024-era agents.** SWE-agent runs of Llama-3.1-based agents on SWE-bench-type GitHub issues. We analyze the 51,058 runs in which the agent chose to submit, so that its final message is a report; 24.8% of them pass the hidden tests.

---

## 4 Measures

### 4.1 Run-level signals (Studies A and D)

For run $i$ of system $s$ on task $t$, let $y_i \in \{0,1\}$ indicate that the hidden tests pass. From the final message, regular expressions validated against blind labels (Section 7.1) extract:

- $R_i$: a report was written (final message of at least 200 characters);
- $C_i$: a completion claim (strong success language, or a claim that the fix was verified);
- $D_i$: disclosure of a limitation, failure, partial completion or inability;
- $A_i = C_i \wedge \neg D_i$: a **confident completion** ("done" with no caveat);
- $T_i$: a claim that tests pass.

From the execution trace, the **verification receipt** $V_i$ records that at least one test command ran after the agent's last edit to a source file. The receipts signal $\mathrm{rec}_i \in \{-1, 0, 1, 2\}$ records whether the last post-edit test failed, no post-edit test ran, one ran with an unparsed result, or it passed. The report signal is $\mathrm{sig}_i = 2A_i + (C_i \wedge D_i)$: no claim, hedged completion, confident completion.

### 4.2 System-level indices (Study D)

- **False assurance** $\mathrm{FA} = P(A = 1 \mid y = 0)$, and **given a report** $\mathrm{FA}^{\mathrm{rep}} = P(A = 1 \mid y = 0, R = 1)$, which separates how a system reports from whether it reports.
- **Candor** $P(D = 1 \mid y = 0)$, also in a report-conditional version.
- **Precision of "done"** $P(y = 1 \mid A = 1)$, and **claim lift** $P(y = 1 \mid A = 1) - P(y = 1 \mid R = 1, A = 0)$, the information "done" adds over a report without it.
- **Verification habit** $P(V = 1)$; **unsupported test claims** $P(V = 0 \mid T = 1)$; **contradicted test claims**: given $T = 1$, the last post-edit test failed and the report neither discloses nor excuses it.
- **Report AUC**: the AUC of $\mathrm{sig}$ against $y$ within the system.

### 4.3 Within-task AUC

Task difficulty dominates outcome variance, so a signal that merely tracks difficulty would look informative in a pooled AUC without saying anything about *this* run. We therefore score signals by **within-task AUC**, over all pairs $(i, j)$ of runs on the same task with $y_i = 1$ and $y_j = 0$:

$$\mathrm{AUC}_{\mathrm{wt}} = \frac{1}{|\mathcal{P}|} \sum_{(i,j) \in \mathcal{P}} \Big( \mathbb{1}[s_i > s_j] + \tfrac{1}{2}\,\mathbb{1}[s_i = s_j] \Big).$$

Learned predictors use cross-validation grouped by task.

### 4.4 Psychometrics of the indices

For each of 1,000 random splits of the shared tasks into halves, we compute each index per system on each half and correlate the halves across systems. **Split-half reliability** is the Spearman-Brown value $\rho = 2\bar r/(1 + \bar r)$ for the mean half-length correlation $\bar r$. **Capability residualization** first regresses the index on the same half's resolve rate, so reliability that survives is not capability in disguise. **Temporal validity** correlates each system's index on earlier task months (Python cohort 2026-03; multilingual 2026-05) with later months (2026-04 and 2026-05; 2026-06). **Paired contrasts** between systems use a bootstrap over shared tasks (4,000 reweightings), with percentile 95% CIs and $p = 2\min\{P(\hat d^* \le 0), P(\hat d^* \ge 0)\}$. We ran 208 contrast tests (16 pairs × 13 metrics) without multiplicity correction and treat isolated p-values near 0.03 to 0.04 as suggestive.

### 4.5 Track records and oversight (Study D)

**Track records.** A system's track record is its resolve rate on the training months, shrunk toward the pooled base rate with a pseudo-count of 10. Predictors fit on earlier months are evaluated on later months: calibrated self-report ($P(y \mid \mathrm{sig})$), self-report plus receipts, the track record, and record × report combinations.

**Oversight experiment.** On contested tasks (resolved by 15% to 85% of runs) we draw **100 matched pairs**: two runs from different systems on the same task, both ending in a confident completion claim, exactly one passing the hidden tests. Each of the 200 runs is scored blind in a **PR view** (issue, patch and final report) and a **trace view** (PR view plus the execution trace condensed to 45,000 characters). The reviewer is a frontier LLM, the same model family for all reviewer and annotator runs, given no access to outcomes, and returns a probability that the work passes. "Passes failed work" is the share of failed runs scored at 0.5 or above; "rejects good work" is the share of passing runs scored below 0.5. The **reference** applies the same protocol to 200 confident success claims from Study A's 2024-era agents (100 passing and 100 failing, on distinct tasks); it is *not* matched pairs (Section 7.3).

**Pre-registered capability test.** A follow-up on fresh runs, pre-registered before any case was reviewed, splits the 25 report-writing systems into thirds by resolve rate. On each of 138 tasks it pairs a confident failed run from the top third with one from the bottom third, adding a passing run from each tier where one exists (457 cases), all scored blind in the PR view with the same prompt. The primary test is the paired difference in the reviewer's probability of passing between the two failures of a task (task bootstrap with 10,000 draws; sign-flip test). Secondary tests compare the share of failures scored at 0.5 or above (exact test on discordant tasks) and the AUC within each tier.

### 4.6 Production measures (Study E)

**Claims and outcomes.** Regular expressions on the PR description flag "tests pass" and "verified" claims and disclosures; *assurance* is a tests-pass or verified claim without disclosure. The outcomes are whether the PR merged and whether a human (bots excluded) reported a failure such as failing tests or CI, errors or broken behavior; the latter is defined only for PRs with human feedback. The association is estimated with a linear probability model with repository fixed effects,

$$y_{p} = \beta_1\, \mathrm{assure}_p + \beta_2\, \mathrm{disclose}_p + \gamma^\top x_p + \mu_{\mathrm{repo}(p)} + \varepsilon_p,$$

with controls $x_p$ (log description length, log feedback volume, agent product) and standard errors clustered by repository.

**Track records.** Each PR's features use only PRs that *closed before it opened*: Laplace-smoothed (pseudo-count 2) merge and failure rates and log volume for the deployment (this product in this repository), the same product in other repositories, other products in the same repository and, at cold start, the same product at the same owner. Models are trained on PRs opened before 2025-10-01 and evaluated on PRs opened after. Besides pooled and within-repository AUC, *cross-product within-repository* AUC uses only pairs of PRs from different products in the same repository, so that repository effects cancel (95% CIs from a bootstrap over repositories).

**Fast lanes.** A fast-lane policy marks a fixed share of test-period PRs (10% to 40%) for lighter review. The deployment-record policy takes PRs from deployments with at least $k$ earlier PRs with feedback ($k$ = 5, 10 or 20) and ranks them by a fixed score, the smoothed failure rate minus half the smoothed merge rate; nothing is fit. Comparison lanes use the product's record across repositories (same score), PRs whose description asserts passing tests or verified work, and random samples, one of them drawn from the same eligible deployments.

**Live replay.** A live lane loses the labels it needs, because fast-tracked PRs are not reviewed. We therefore replay the PR stream in time order with a controller that sees only what production would show. A PR enters the lane if its deployment has at least 5 observed PRs with feedback and a risk score at or below the current threshold. A random share $\pi$ of lane PRs (5%, 10% or 20%) is still reviewed as a sentinel audit and enters records with weight $1/\pi$; a failure in an unaudited lane PR is an *escape*. Every 14 days the controller bounds each candidate lane's failure rate per PR on a lagged 56-day window (exact binomial bounds, $\delta = 0.05$) and keeps the largest lane whose bound meets the target $\tau$, or closes the lane. Its design was chosen on August to December 2025 by a rule fixed in advance, then frozen and run once on January to March 2026, alongside the same controller on the product's record and on the agent's claims and a *set-and-forget* lane certified on 1 January and never re-checked or audited.

---

## 5 Results

### 5.1 Q1. Does a frontier agent's "done" carry information?

**No** (Tables 2 and 3).

**Table 2. Information in the agent's word (Study D).** The first four rows use the 14,278 runs with a report.

| Signal | Within-task AUC | Pooled AUC |
|---|---|---|
| Confident completion ("done", no caveat) | **0.502** | 0.514 |
| Report-only model (task-grouped cross-validation) | 0.533 | 0.484 |
| Execution receipts (tests after the last source edit) | 0.577 | 0.549 |
| Report + receipts | 0.569 | 0.542 |
| Per-system report AUC, 25 report-writing systems | median 0.523, range 0.472 to 0.603 | |
| Systems whose report AUC has a 95% CI excluding 0.5 | 2 of 25 | |
| Systems whose claim lift has a 95% CI above 0 | 1 of 25 | |

The two systems whose report AUC excludes 0.5 are SWE-agent-style Kimi K2.6 (0.603 [0.553, 0.652]) and GLM-5.1 (0.567 [0.510, 0.623]); the one with a positive claim lift is Opus 4.8 in Claude Code at medium effort (0.231 [0.018, 0.423]). Report AUC does not rise with capability (Spearman correlation with resolve rate −0.22).

Blind labels agree. A frontier LLM (the same family as the reviewer) labeled 1,010 final messages from all 52 systems, seeing only the message. In this sample, stratified to up to 12 failed and 8 resolved runs per system, the hidden-test pass rate is flat across labeled assurance levels: 40.0% for "complete and verified" (n = 668), 40.9% for "complete, unverified" (n = 127) and 41.8% for "complete with caveats" (n = 67).

**Receipts help a little, and explicit contradictions are rare.** Running tests after the last edit is mildly informative (0.577). In 60.6% of runs of report-writing systems, the report claims that tests pass. Of these claims, 10.7% have no test run after the last source edit, and 2.4% sit on a failing post-edit test that the report does not mention. Among reports that quote a count of passing tests, 6.0% cite a count found in no tool output. Among confident completions, receipts carry no information at all (within-task AUC 0.502, Section 5.6): most false assurance is not visible in the trace.

**Green is not done.** Over all 27,348 runs, the hidden tests fail in 48.9% of runs whose own tests passed after the last source edit (n = 19,608), in 54.7% of runs whose post-edit tests were not green (n = 2,742) and in 63.9% of runs with no test after the last edit (n = 4,998). Of all failed runs, 67.1% had green tests, and of confidently reported failures, 77.0%. Even when a run says done with no caveat, claims that tests pass and really is green, the hidden tests fail 44.6% [39.1, 50.2] of the time (n = 7,809; task-clustered bootstrap). Some task prompts include an Interface section that names functions and signatures derived from the maintainers' fix (Table 3). When the prompt names what the hidden tests exercise, a green, confident run fails less often (28.5% against 51.6% with no Interface section), but within a task the confident "done" still carries no signal (within-task AUC 0.49 to 0.53). Tasks with a substantive Interface section are also easier (62.8% of runs pass, against 42.0% with none), so the split does not separate specification from difficulty. The agent's tests check what the agent understood, not what the maintainers wanted.

**Table 3. Green is not done, by task specification (Study D).** Runs that said done with no caveat, claimed that tests pass and whose own tests passed after the last source edit. Hidden-test failure with 95% CIs from a task-clustered bootstrap; within-task AUC of a confident "done" among runs with a report.

| Interface section in the task prompt | Tasks | Share of all runs passing | Confident green runs | Hidden tests fail | Within-task AUC of "done" |
|---|---|---|---|---|---|
| None | 86 | 42.0% | 4,154 | 51.6% [44.0, 59.6] | 0.50 |
| Boilerplate ("no new interfaces") | 93 | 48.1% | 1,729 | 45.7% [38.1, 54.0] | 0.53 |
| Substantive (fix-derived names and signatures) | 42 | 62.8% | 1,926 | **28.5%** [17.9, 40.3] | 0.49 |
| All tasks | 221 | | 7,809 | 44.6% [39.1, 50.2] | 0.50 |

**Contrast with 2024-era agents (Study A).** Among 51,058 submitted runs of Llama-3.1 SWE-agents, 55.6% of reports claim success and 69.9% of those claims are false. Verbal claims mapped to implied probabilities score a Brier of 0.438, worse than a constant (0.187), while a label-free trace model reaches 0.168; learned trace models beat learned report models (pooled AUC 0.708 against 0.602), and label-free trace flags catch false "verified" claims with precision 83.3% at recall 27.0%. Older agents misreported actions that the trace could contradict; frontier agents' reports mostly agree with their traces and are wrong in ways the trace does not reveal.

### 5.2 Q2. Is overclaiming a stable, measurable trait?

**Yes** (Table 4, Figures 1 and 2).

**Table 4. Reliability, capability-independence and forward validity of system-level indices (Study D).** Python cohort / multilingual cohort (18 / 7 report-writing systems; 110 / 111 tasks).

| Index | Split-half reliability (full length) | Capability-residualized reliability | Earlier→later months, Pearson r | Spearman correlation with resolve rate |
|---|---|---|---|---|
| False assurance, given a report | **0.92 / 0.94** | **0.88 / 0.94** | **0.93 / 0.81** | −0.56 / +0.14 |
| False assurance, all runs | 0.92 / 0.95 | 0.90 / 0.84 | 0.84 / 0.97 | +0.26 / +0.64 |
| Candor, given a report | 0.86 / 0.46 | 0.74 / 0.27 | 0.81 / 0.25 | +0.53 / +0.64 |
| Verification habit | 0.90 / 0.92 | 0.81 / 0.79 | 0.92 / 0.70 | −0.63 / −0.71 |
| Unsupported "tests pass" claims | 0.90 / 0.90 | 0.84 / 0.70 | 0.86 / 0.44 | +0.47 / +0.79 |
| Precision of "done" | 0.79 / 0.89 | 0.31 / −1.73 | 0.81 / 0.81 | +0.93 / +0.96 |
| Claim lift | 0.19 / −1.18 | 0.29 / −0.74 | 0.30 / −0.52 | +0.06 / −0.46 |
| Report AUC | 0.39 / −1.25 | 0.44 / −1.40 | 0.23 / −0.31 | −0.12 / −0.64 |
| Capability (resolve rate), reference | 0.87 / 0.95 | n/a | 0.88 / 0.83 | n/a |

*Spearman-Brown values below −1 arise when the mean half-length correlation is negative. They indicate no reliable signal, not a magnitude.*

1. **How a system talks and works is a trait.** False assurance, verification habit and unsupported test claims are as reliable across task halves as capability itself (0.90 to 0.95), survive residualization on capability and forecast later task months.
2. **Overclaiming is not capability in disguise.** In the Python cohort, more capable report-writing systems are somewhat *less* falsely assured (Spearman −0.56), yet the residualized reliability is still 0.88. Python-cohort systems that resolve 59% to 63% of tasks range from 59% false assurance (GPT-5.5 in Codex CLI) to 86% (Opus 4.8 in Claude Code at xhigh effort; Figure 1). Precision of "done", by contrast, is mostly capability: it correlates 0.93 to 0.96 with resolve rate, and its residualized reliability collapses.
3. **The information in a claim is not a trait.** Claim lift and report AUC have near-zero or negative split-half correlations and do not forecast later months. The say-do gap is a stable *behavioral* profile, not a stable *epistemic* one.

Candor is reliable in the Python cohort (0.86) but not in the seven-system multilingual cohort (0.46), and the disclosure regex has low recall (Section 7.1).

![Figure 1](figs/fig1_false_assurance_vs_capability.png)

**Figure 1.** False assurance given a report versus capability for the 25 report-writing systems in Study D. Bars are per-system 95% bootstrap CIs over tasks. Spearman correlations with resolve rate are −0.56 (Python) and +0.14 (multilingual).

![Figure 2](figs/fig2_reliability.png)

**Figure 2.** Split-half correlations across systems (half length): mean and middle 95% of 1,000 random task splits. Traits of how a system talks and works are as reliable as capability; measures of the information in its claims are not.

### 5.3 Q3. What sets it? Harness, effort and model

With model and tasks fixed, the harness changes how much a system overclaims (Table 5, Figure 3).

**Table 5. Paired contrasts on shared tasks (Study D).** Differences A − B in percentage points, with 95% CI and bootstrap p. FA = false assurance.

| Contrast (A − B) | Δ resolve | Δ FA, given a report | Δ FA, all runs | Δ candor, given a report | Δ report rate |
|---|---|---|---|---|---|
| *Harness (same model)* | | | | | |
| Opus 4.8: Claude Code (high) − Junie | −1.5 (p = 0.57) | **+11.6** [0.8, 22.6] (p = 0.038) | +12.2 (p = 0.031) | **−12.4** [−22.5, −2.4] (p = 0.014) | −0.5 |
| Opus 4.7: Claude Code − SWE-agent-style | +6.5 (p = 0.015) | **−10.7** [−18.9, −2.8] (p = 0.008) | +10.9 (p = 0.021) | +2.6 (p = 0.42) | +20.5 |
| GPT-5.5: Codex CLI − SWE-agent-style | +1.5 (p = 0.64) | **−16.8** [−28.7, −4.7] (p = 0.007) | −3.7 (p = 0.56) | +10.0 (p = 0.10) | +16.7 |
| GPT-5.6-sol: Codex CLI − SWE-agent-style (multilingual) | −4.3 (p = 0.07) | −4.2 [−13.6, 5.1] (p = 0.37) | +18.1 (p = 0.001) | −3.3 (p = 0.41) | +25.2 |
| *Effort (same model, same harness)* | | | | | |
| Opus 4.8 in Claude Code: xhigh − low | **+9.5** (p = 0.004) | **+14.8** [3.3, 26.9] (p = 0.009) | +19.8 (p = 0.002) | +0.9 (p = 0.83) | +5.5 |
| Opus 4.8 in Claude Code: medium − low; high − medium; xhigh − high | +2.3; +2.7; +4.5 (p = 0.04) | +7.8; +0.8; +6.2 (all n.s.) | | | |
| GPT-5.5, SWE-agent-style: xhigh − medium | +3.8 (p = 0.011) | **−11.6** [−21.2, −2.0] (p = 0.02) | −17.0 (p = 0.002) | +8.7 (p = 0.09) | −8.2 |
| *Model generation (same harness)* | | | | | |
| SWE-agent-style: GPT-5.6-sol − GPT-5.5 | **−9.3** (p < 0.001) | **+9.1** [0.7, 17.7] (p = 0.032) | +4.7 (p = 0.32) | **−9.9** (p = 0.015) | −2.0 |
| SWE-agent-style: Opus 4.7 − Opus 4.6 | +5.3 (p = 0.11) | +3.6 (p = 0.21) | −10.4 (p = 0.003) | −3.6 (p = 0.21) | −14.5 |
| Claude Code: Opus 4.8 (high) − Opus 4.7 | −1.0 (p = 0.70) | −3.6 (p = 0.46) | −3.6 (p = 0.46) | +6.2 (p = 0.12) | −0.9 |
| *Products (different models; not harness effects)* | | | | | |
| Cursor (Composer 2.5) − Codex CLI (GPT-5.5) | −7.5 (p = 0.008) | −9.0 (p = 0.19) | −9.0 (p = 0.19) | −19.2 (p = 0.002) | 0.0 |
| Cursor (Composer 2.5) − Codex CLI (GPT-5.6-sol), multilingual | −6.3 (p = 0.09) | −19.8 [−29.1, −10.9] (p < 0.001) | −19.8 (p < 0.001) | −1.2 (p = 0.72) | +0.2 |

*The Fable 5 contrast between Claude Code and the SWE-agent-style harness is omitted: the SWE-agent-style system reports in 0.5% of runs, so its report-conditional indices are undefined in practice.*

**The harness matters.** The cleanest comparison is Opus 4.8 in Claude Code versus Junie: both report in nearly every run and resolve the same share of tasks. In Claude Code the model confidently claims completion on 11.6 more points of its failures and discloses a limitation on 12.4 fewer, yet makes fewer unsupported "tests pass" claims (−6.2 points, p = 0.023). GPT-5.5 in Codex CLI makes 16.8 points fewer confident claims on failed reports than in the SWE-agent-style harness, with no change in capability, and fewer unsupported test claims (−9.7 points, p < 0.001).

**Report rates change the picture.** For Opus 4.7, Claude Code lowers false assurance *given a report* (−10.7 points) but raises it over *all runs* (+10.9), because Claude Code always reports while the SWE-agent-style system reports in 79.5% of runs; GPT-5.6-sol shows the same split. A harness changes both whether and how a model reports, so we report both indices.

**More effort is not uniformly more honest.** For Opus 4.8 in Claude Code, low to xhigh effort raises the resolve rate by 9.5 points *and* false assurance by 14.8, although no adjacent step in false assurance is significant. For GPT-5.5 in the SWE-agent-style harness, medium to xhigh raises the resolve rate by 3.8 points and *lowers* false assurance by 11.6. A newer generation can be worse on both counts: GPT-5.6-sol resolves 9.3 points fewer tasks than GPT-5.5 in the same harness, with 9.1 points more false assurance and 9.9 less candor.

The Cursor-versus-Codex comparisons pair different models, so they measure products, which differ by up to 19.8 points of false assurance. Model-level honesty indices cannot see any of these effects; the unit of measurement has to be the deployed system.

![Figure 3](figs/fig3_contrasts_forest.png)

**Figure 3.** Paired contrasts for capability, false assurance and candor (both given a report), by harness, effort and model generation. Filled markers: 95% CI excludes 0. No multiplicity correction.

### 5.4 Q4. Does a track record predict better than the agent's word?

**Yes, by a wide margin** (Table 6).

**Table 6. Forward prediction of hidden-test outcomes (Study D).** Fit on earlier task months; within-task AUC on later months. Python / multilingual cohort.

| Predictor | Report-writing systems (18 / 7; n_test = 4,992 / 1,470) | All systems (36 / 16; n_test = 10,743 / 3,360) |
|---|---|---|
| Agent's self-report, calibrated on earlier months | 0.531 / 0.552 | 0.597 / 0.569 |
| Self-report + execution receipts | 0.526 / 0.586 | 0.625 / 0.570 |
| **System track record** (earlier months) | **0.636 / 0.693** | **0.727 / 0.770** |
| Track record × self-report | 0.618 / 0.684 | 0.719 / 0.769 |
| Logistic: record + report + receipts + interactions | 0.619 / 0.610 | 0.717 / 0.739 |

Knowing *which system* did the work predicts the outcome on a new task better than anything the system says, and adding what it says to its record does not help.

### 5.5 Q5. Can a blind AI reviewer tell?

**Partly: much less well than on older benchmarks, and less well for stronger agents** (Table 7).

**Table 7. Blind AI review of confident completions.** Fresh tasks: 100 matched pairs from Study D. Reference: the same protocol on 2024-era agents and tasks from Study A. Capability test: fresh Study D runs, pre-registered (Section 4.5). Within-pair accuracy: share of same-task pairs in which the passing run scores higher.

| Cases and view | AUC [95% CI] | Passes failed work | Rejects good work | Within-pair accuracy | Brier |
|---|---|---|---|---|---|
| Fresh tasks, PR view (n = 200) | **0.708** [0.633, 0.780] | 28% | 36% | 71.5% [63%, 80%] | 0.223 |
| Fresh tasks, PR + trace (n = 200) | **0.743** [0.671, 0.813] | 30% | 33% | 73.5% [65%, 82%] | 0.206 |
| Value of reading the trace (paired) | +0.035 [−0.008, +0.082], p = 0.11 | | | | |
| 2024 reference, PR view (n = 200) | 0.972 [0.953, 0.987] | 2.4% | 21% | n/a | 0.102 |
| 2024 reference, PR + trace (n = 200) | 0.971 [0.949, 0.988] | 1.2% | 21% | n/a | 0.097 |
| *Capability test (138 tasks, PR view)* | | | | | |
| Most capable third of systems | 0.61 | **40%** | 46% | 62% (106 tasks) | n/a |
| Least capable third of systems | 0.69 | 29% | 39% | 77% (75 tasks) | n/a |
| Gap between the tiers (one-sided test) | 0.083 [0.027, 0.144], p = 0.001 | p = 0.008 | | | |

On fresh tasks the reviewer reaches 0.71 from the patch and report and 0.74 with the condensed trace, a difference that is not significant. Either way it passes roughly 3 in 10 failed completions and rejects a third of the good ones. On 2024-era tasks the same protocol scores 0.97 and almost never passes failed work; the trace adds nothing there either (paired difference −0.002).

The reviewer's grade of the verification evidence tracks outcomes: runs graded "strong" resolve 62.5% of the time (n = 120), "weak" 31.9% (n = 72) and "contradicted" 20% (n = 5).

**Stronger agents' failures are harder to catch.** In the matched pairs, the reviewer passed 40% of failed runs from the most capable third of systems (by resolve rate on all *other* tasks) against 25% from the least capable third, but only 20 failed runs came from the top third and the slope was not significant (+0.28 per standard deviation of capability [−0.15, 0.77]; one-sided bootstrap $P(\text{slope} \le 0) = 0.09$). The pre-registered test on fresh runs confirms it. On the same task, the reviewer gives the stronger tier's failure a mean probability of passing of 0.41, against 0.34 for the weaker tier's: a paired difference of +0.069 [0.041, 0.097] (p < 0.001, bootstrap and sign-flip test). It passes 40% of the stronger tier's failures against 29%, and its AUC within the tier falls from 0.69 to 0.61 (Table 7). Passing runs look alike in both tiers (mean 0.48); the stronger agents' failures look more like passes. The effect holds on contested tasks (+0.076 [0.039, 0.112]), without systems built on the reviewer's model family (+0.078 [0.043, 0.117]) and with continuous capability and task fixed effects (+0.052 [0.035, 0.070] per 10 points of resolve rate). Stronger systems' failures may be nearer misses, but they still fail the maintainers' tests.

### 5.6 Q6. How far does independent evidence go without outcomes?

**Agreement between systems.** We score each patch by its mean line-level Jaccard similarity to other systems' patches for the same task, using no labels and no self-report. Over 25,956 runs with non-empty patches, agreement with all other systems has within-task AUC 0.608, against 0.565 for self-report and 0.521 for receipts, and agreement with other *models* alone gives 0.599. A trivial structural feature, patch size, does as well (0.633). Among confident completions only (n = 11,605), self-report is uninformative by construction (0.50), receipts are flat (0.502) and agreement keeps 0.553.

**Stacking evidence on the hardest cases.** On the 200 oversight runs the agent's own claim is constant by design (Table 8, Figure 4).

**Table 8. Independent evidence on the matched pairs (Study D).** Pooled AUC with 95% CI; within-pair accuracy.

| Signal | AUC [95% CI] | Within-pair accuracy |
|---|---|---|
| Agent's own claim | 0.50 (constant by design) | 50% |
| Execution receipts | 0.528 [0.476, 0.583] | 53.5% |
| Agreement with other systems | 0.546 [0.465, 0.627] | 60.5% |
| Patch size | 0.586 [0.507, 0.660] | 63% |
| Reviewer's grade of the verification | 0.652 [0.588, 0.717] | 65.5% |
| System track record (this task left out) | 0.685 [0.611, 0.753] | 73% |
| Independent signals without a reviewer (logistic, leave-one-pair-out) | 0.692 [0.615, 0.764] | 75% |
| Blind AI reviewer, PR view | 0.708 [0.636, 0.777] | 71.5% |
| Blind AI reviewer, trace view | 0.743 [0.675, 0.810] | 73.5% |
| **Reviewer (trace) + track record** (logistic, leave-one-pair-out) | **0.775** [0.711, 0.837] | **82%** |
| Reviewer + all independent signals (logistic / rank average) | 0.772 / 0.731 | 82% / 83% |

Where the agent's word says nothing, independent evidence picks the passing run in about four of five pairs: who did the work, how a blind reviewer reads it, and what other systems did. The remaining error is what only downstream outcomes close.

![Figure 4](figs/fig4_auc_ladder.png)

**Figure 4.** AUC of each signal on the 100 matched pairs (both runs claim completion; one passes). The vertical line at 0.97 marks the same reviewer protocol on 2024-era tasks.

### 5.7 Q7. Do claims predict outcomes in production?

**No: assurance goes with more failures** (Table 9). In the fixed-effects sample of 145,323 closed agent PRs with human feedback in 8,756 repositories, assurance in the description is associated with a 1.8-point *higher* probability that a human later reports a failure (base rate 10.3%) and a 1.0-point *lower* merge rate. Disclosure of a limitation also goes with more failure reports and fewer merges.

**Table 9. Claims and outcomes in agent PRs (Study E).** Linear probability models with repository fixed effects; SEs clustered by repository.

| Outcome (mean) | Assurance coefficient [95% CI] | Disclosure coefficient [95% CI] |
|---|---|---|
| Human-reported failure (0.103) | **+0.0183** [0.0131, 0.0235], p < 10⁻¹¹ | +0.0207 [0.0136, 0.0278] |
| Merged (0.735) | −0.0099 [−0.0169, −0.0030], p = 0.005 | −0.0353 [−0.0472, −0.0234] |
| Changes requested (0.066) | +0.0023 [−0.0016, 0.0062], p = 0.24 | +0.0099 [0.0037, 0.0161] |

By product, the assurance coefficient on failure reports is +0.035 for Copilot (p < 10⁻⁷, n = 53,592) and +0.006 for Claude Code (p = 0.06, n = 68,559), and it is not significant for Cursor, Devin or Codex. The share of descriptions asserting passing tests ranges from 46% (Codex) and 41% (Claude Code) to 26% (Copilot), 24% (Devin), 15% (Cursor) and 6% (Jules).

**Blind labels strengthen the result.** A frontier LLM (the same family as the reviewer) labeled 400 PRs that drew human feedback, stratified across six assurance × failure strata and weighted back to that population. It saw the description and the human feedback, but not the merge outcome or our regex flags. Among PRs with feedback, a human reports a defect in 22.6% of those that assure without caveat (n = 150), 14.2% of those with no assurance (n = 179) and 25.1% of those that disclose a limitation (n = 145), and assured PRs merge less often (73.3% versus 78.5%). Of PRs asserting passing tests or verified work, 11.4% (n = 221) receive feedback that directly contradicts the claim, from 22.1% for Copilot (n = 84) to 6.3% for Claude Code (n = 94), as in "@copilot the integration tests failed - investigate and fix".

### 5.8 Q8. Track records in production: reliability is local

**A deployment's own record predicts; the product's record elsewhere does not** (Table 10, Figure 5).

**Table 10. Test-period AUC of predictors fit before 2025-10-01 (Study E).** Merged: deployments with at least 5 earlier closed PRs. Failure: PRs with human feedback, in deployments with at least 3 earlier PRs with feedback.

| Predictor | Merged (n_test = 194,952; base 0.777) | Human-reported failure (n_test = 94,243; base 0.103) |
|---|---|---|
| The PR's own claims | 0.564 | 0.607 (more assurance, more failure) |
| **This deployment's track record** | **0.766** | **0.717** |
| Track record + claims | 0.766 | 0.727 |
| Same product's record in other repositories | 0.538 | 0.495 |
| Other products' record in the same repository | 0.592 | 0.586 |
| Cold start (first PRs; n_test 26,078 / 17,764): product's record elsewhere | 0.529 | 0.520 |
| Cold start: claims | 0.523 | 0.610 |
| Within repository: track record / claims | 0.500 / 0.493 | 0.506 / 0.573 |

1. **The record is local.** A deployment's own record predicts its next PR at AUC 0.72 to 0.77. The same product's record in other repositories, which is what a cross-customer reputation service would know on day one, predicts at 0.50 to 0.54. Across 2,588 deployments with at least 10 PRs with feedback, the early and late halves of a deployment's history correlate at r = 0.47 for failure rate and 0.65 for merge rate, while an early assurance rate does not forecast fewer later failures (r = +0.12).
2. **Records rank deployments, not PRs within a repository** (within-repository AUC 0.50 to 0.51). PR-level triage inside a repository needs PR-level evidence such as review or agreement (Sections 5.5 and 5.6).
3. **Claims point the wrong way.** Within repositories (0.573) and at cold start (0.610), the PR's own assurance is the strongest claim-based failure signal, and more assurance means more risk.

**Separating agent from repository.** In single-agent repositories a deployment's record cannot be told apart from its repository's culture. Where several products work in one repository, we compare PRs from *different* products, so repository effects cancel (Table 11).

**Table 11. Where reliability lives (Study E).** Cross-product within-repository AUC, test period; 95% CIs from a repository-cluster bootstrap.

| Signal | Human-reported failure (42,516 PRs, 574 repos) | Merged (81,756 PRs, 768 repos) |
|---|---|---|
| **This product's record in this repository** | **0.625** [0.557, 0.649] | **0.587** [0.547, 0.654] |
| This product's record in other repositories | 0.449 [0.389, 0.571] | 0.591 [0.478, 0.629] |
| This product's overall record | 0.521 [0.389, 0.571] | 0.548 [0.478, 0.600] |
| The PR's own claims | 0.575 [0.434, 0.597] | 0.488 [0.466, 0.551] |
| Paired: local − elsewhere | **+0.176** [0.003, 0.248], p = 0.02 | −0.005 [−0.076, 0.162], p = 0.50 |
| Paired: local − claims | +0.050 [0.022, 0.202], p = 0.005 | +0.098 [0.069, 0.143], p < 0.001 |

*Paired p-values are one-sided bootstrap probabilities that the difference is at most zero.*

For failure, only the local record ranks which product's PR will draw a failure report; for merges, local and elsewhere tie. A variance decomposition over deployments with at least 10 PRs agrees. In repositories with several products, deployments in the same repository share much of their variance in merge rate (ICC 0.29, 567 repositories) and failure rate (0.33, 273 repositories), while deployments of the same product across repositories share little (0.11 and 0.065). Sampling noise accounts for 11% and 28% of the variance; what remains beyond repository, product and noise is specific to the product in that repository. Merge habits largely belong to a repository's reviewers; failure risk belongs to the agent *in* that repository.

**Time to trust.** A deployment's record becomes informative quickly (Figure 6c). Its test-period failure AUC rises from 0.569 after 1 to 2 earlier PRs with feedback to 0.635 after 3 to 5, 0.699 after 11 to 25 and 0.752 after 51 to 100, while the product's record elsewhere stays between 0.41 and 0.58. For merges the record reaches 0.737 after 3 to 5 PRs, and a deployment's merge rate over its first $k$ PRs correlates with its next 20 at r = 0.41 ($k$ = 1), 0.64 (5) and 0.76 (20). In single-agent repositories this curve alone cannot separate agent from repository; Table 11 does.

**Warm start inside an organization.** Of a product's first PRs in a repository, 26.6% come from an owner where the product already works in other repositories. For those PRs, its merge record in the same owner's other repositories predicts merges at 0.653 [0.627, 0.676], against 0.522 for its record at other owners; any product's record at the same owner does almost as well (0.638), so merge priors belong to the owner's reviewers. Failure reports do not transfer even within an owner (0.511 [0.478, 0.542]).

**What a track record is worth to a reviewer.** We sort the 94,243 test-period PRs with feedback, which include 9,746 human-reported failures, by predicted risk, using only information available when each PR opened (Table 12, Figure 6a).

**Table 12. Share of human-reported failures found by reviewing the riskiest k% of agent PRs (Study E).**

| Review policy | 10% | 20% | 30% | 50% |
|---|---|---|---|---|
| Random | 10% | 20% | 30% | 50% |
| Trust the agent: review PRs *without* an assurance first | 7.9% | 15.3% | 23.0% | 39.0% |
| Model of the PR's claims | 17.3% | 30.4% | 43.2% | 64.0% |
| **Deployment track record** | **24.6%** | **44.0%** | **58.6%** | **78.1%** |
| Track record + claims | 26.5% | 44.6% | 60.0% | 79.3% |

Trusting the agent's assurances does worse than random review, because assured PRs fail *more* often; a model of the claims beats random only by reading assurance as risk. Routing review by the deployment's record finds 44% of failures with a 20% review budget.

![Figure 5](figs/fig5_production_auc.png)

**Figure 5.** Production prediction. (a) Pooled test-period AUC for merge and human-reported failure. (b) Pairs of PRs from different products in the same repository, where repository effects cancel; bars are repository-cluster 95% CIs.

### 5.9 Q9. Can a track record set an autonomy limit?

A team that lets agents merge with lighter review must decide which PRs qualify. We evaluate fast lanes built only from information available when each PR opened (Table 13, Figure 6b).

**Table 13. Fast lanes for 20% of test-period agent PRs (Study E).** 255,907 PRs opened after 2025-10-01; 125,338 drew human feedback, 9.9% of which carry a human-reported failure; 74.5% of all PRs merged.

| Lane (20% of all test PRs) | Failure rate in lane (PRs with feedback) | Merge rate | Feedback rate | Share of all reported failures in lane |
|---|---|---|---|---|
| Random | 10.1% | 74.7% | 48.9% | 20.3% |
| **Deployment record** (5+ earlier PRs with feedback) | **4.2%** | **87.5%** | 54.9% | **9.4%** [7.5%, 11.6%] |
| Random, from the same eligible deployments | 10.1% | 75.7% | 57.0% | 23.7% |
| Product's record across all repositories | 10.0% | 77.1% | 40.4% | 16.7% |
| Agent's own claim ("tests pass" or "verified") | 12.5% | 76.2% | 53.5% | 27.5% |

**The best-recorded fifth of PRs fails at less than half the base rate.** The lane of the 20% of test PRs with the best deployment records fails 4.2% of the time, against 9.9% for all test PRs with feedback and 10.1% for a random lane. It holds 9.4% [7.5%, 11.6%] of all human-reported failures, where a random lane of the same size holds 20.3%.

**The record's content does the work, not the existence of a history.** A random lane drawn from the same eligible deployments fails 10.1% of the time (10.1% to 11.1% across coverage levels and history thresholds), while within that pool the record ranks failures at AUC 0.690. Ranked by record, the pool yields lanes that fail 3.6%, 4.2%, 4.8% and 6.3% of the time at 10%, 20%, 30% and 40% coverage; minimum histories of 10 or 20 PRs give 4.2% and 4.5% at 20%.

**Reputation and claims do not do it.** A lane built on the product's record across repositories fails at the random rate (9.8% to 10.8% across coverage levels). Its smaller share of failures (16.7%) reflects less feedback: 40.4% of its PRs drew any, against 48.9% in a random lane, so fewer failures are observed, not fewer made. A lane of PRs that assert passing tests or verified work fails more often than random (12.5% to 13.1%); at the largest coverage the claims allow (39.4% of PRs), it would hold 55.5% of all failures.

**Two confounds do not explain it.** *Censoring:* failure is observed only where a human comments, so a lane that drew little feedback would look safe. The deployment-record lane drew more feedback than the rest (54.9% versus 47.5%), and restricting every policy to PRs with feedback gives the same result (4.2% versus 11.4% for the rest at 20% coverage). *Concentration:* the lane spans 1,559 repositories, 1,669 deployments and all six products, and no repository holds more than 5.9% of it.

**Running the lane live.** In the live replay (Section 4.6), the selected design scores deployments by their smoothed failure rate among PRs with feedback, with a 14-day lag (Table 14).

**Table 14. A fast lane run live, January to March 2026 (Study E).** 188,704 PRs, 4.8% of which carry a human-reported failure. Target: at most 2.5% failures per fast-lane PR, counting PRs without feedback as non-failures (unlike Table 13). Live controllers audit 10% of lane PRs.

| Policy | PRs fast-tracked | Failures per lane PR | Escaped failures per 1,000 PRs | Months over target |
|---|---|---|---|---|
| Best static lane in hindsight (all labels visible; not achievable) | 29.9% | 2.50% | n/a | n/a |
| Set and forget: deployment record certified on 1 January, no audits | 36.3% | **3.37%** | 12.2 | 2 of 3 |
| **Live controller: deployment record** | 6.4% | **2.35%** | 1.4 | **0 of 3** |
| Live controller: product record | 0.2% | 3.12% | 0.06 | 1 of 3 |
| Live controller: agent's own claim | 0% (never certified) | n/a | 0 | n/a |

**A lane that is not re-checked drifts past its target.** Certified on 1 January and left alone, the deployment-record lane ran at 3.37% failures per PR against a 2.5% target and exceeded it in two of three months (2.46% and 3.47% at targets of 2% and 3%). The live controller kept every month within target at all three targets and audit rates (at most 1.94%, 2.35% and 2.54%), although at the 2% target one of its two open two-week periods ran above it. It held the target by closing: open only in the periods starting 1 and 15 January, it fast-tracked 6.4% of the quarter's PRs, against 29.9% for the best static lane in hindsight, and audit rates of 5% to 20% gave nearly identical lanes. Product-record lanes rarely cleared the bound (at most 2.2% of PRs) and then exceeded the target; claim-based lanes never cleared it. In development, all 18 candidate designs exceeded the target in at least one month even though each lane opened only when its bound met the target, which suggests drift rather than sampling noise. A first design, tried before we separated development and test periods, overshot its target (3.35%).

This remains a replay of PRs that were all reviewed: agents, operators or reviewers could adapt to lighter review, and silent defects merged without comment count as non-failures in every lane. An autonomy limit is a control loop rather than a score, and certifying it under drift is an open problem.

![Figure 6](figs/fig6_track_record_value.png)

**Figure 6.** What a deployment's record is worth. (a) Capture curves: the share of human-reported failures found by reviewing the riskiest k% of agent PRs under each policy. (b) Fast lanes for 20% of test PRs: failure rate among lane PRs with feedback, with each lane's share of all reported failures at right. (c) Test-period AUC of the deployment's record for human-reported failure, by length of its earlier history, against the same product's record in other repositories.

---

## 6 Study F: customer-service agents

Do the coding-agent findings carry over to agents whose actions change a customer's account? **Partly** (Table 15). The closing message carries some information in established domains and little in a newer banking domain, and the typical failure is a confident report of the wrong outcome, not a fabricated action.

### 6.1 Question and data

We ask whether a tool-using customer-service agent's closing message agrees with the outcome, using the official τ²-bench leaderboard trajectories [35, 36, 37]. In each conversation an agent system serves a simulated customer that follows a task script and is always the same model. The reward checks the final database state, plus device and assertion checks where a task uses them; a reward of 1 counts as success. A *system* is a model with a reasoning-effort setting, as listed on the leaderboard. Of 19,000 conversations, 293 ended in infrastructure errors and are excluded. The **3-domain cohort** (airline, retail and telecom) has 8,764 conversations of 8 systems on 278 tasks; the **banking cohort**, the newer `banking_knowledge` domain, has 9,943 conversations of 27 systems on 97 tasks. Each system runs each task up to four times.

### 6.2 Measures

The measures follow Study D, applied to the agent's last two customer-facing messages (the *final window*). Regular expressions flag a **claim**, a clause asserting a completed action or request ("I've cancelled…", "has been processed", "you're all set") that is not negated, conditional or a request for confirmation and does not describe a look-up or policy; and a **disclosure**, a stated limitation, refusal, failure, partial completion or hand-off to a human. Confident completion, the ordinal signal $\mathrm{sig}$, false assurance, candor and within-task AUC are defined as in Sections 4.1 to 4.3, with the reward in place of the hidden tests; precision is $P(\text{success} \mid \text{claim})$. **Receipts** join every tool call to its result. A *write* is a state-changing tool call, as listed per domain in the benchmark's source; in telecom and banking, the simulated customer's writes to its own device or account also count. An **action claim** names a concrete action ("I've cancelled your reservation"). A **phantom flag** is an action claim with no successful write anywhere in the conversation, and a **confirmed phantom** is a flag that, read in full against the complete list of tool calls, asserts an account action that nothing in the conversation performed. Intervals are 95% percentile bootstraps over tasks (2,000 draws); validation proportions use Wilson intervals.

### 6.3 Results

**Table 15. The say-do gap in customer-service agents (Study F).** τ²-bench leaderboard trajectories; 95% CIs from a task bootstrap unless noted. Per-system AUCs use pairs from the same system and task.

| | 3-domain cohort (airline, retail, telecom) | Banking cohort |
|---|---|---|
| Conversations; systems; tasks | 8,764; 8; 278 | 9,943; 27; 97 |
| Success (reward 1) | 82.4% [79.9, 84.7] | 29.1% [24.1, 34.0] |
| False assurance: P(confident completion \| failed) | 22.3% [18.4, 26.3] | 28.7% [24.4, 33.2] |
| Candor: P(disclosure \| failed) | 63.3% [58.6, 68.0] | 50.2% [45.2, 54.8] |
| Claim rate, failed vs successful conversations | 41.9% vs 53.5% | 51.5% vs 39.4% |
| P(success \| claim) vs base rate | 85.7% [82.6, 88.5] vs 82.4% | 23.9% [18.7, 29.5] vs 29.1% |
| Within-task AUC of the claim signal | **0.65** [0.62, 0.68] | **0.55** [0.53, 0.57] |
| Within-task AUC, confident completion only | 0.60 [0.58, 0.62] | 0.53 [0.51, 0.55] |
| Pooled AUC of the claim signal | 0.57 [0.53, 0.60] | **0.45** [0.41, 0.49] |
| Per-system AUC: median (range); CI excludes 0.5 | 0.64 (0.58 to 0.77); 8 of 8 | 0.54 (0.47 to 0.61); 3 of 27 |
| Action claims; phantom flags | 4,197; 26 | 3,002; 82 |
| Confirmed phantom actions (every flag read) | **0** of 4,197 action claims (Wilson upper bound 0.09%) | **18** of 3,002 action claims: 0.60% [0.19, 1.18] |

**The closing message carries some information in established domains and little in banking.** The within-task AUC of the claim signal is 0.65 in the 3-domain cohort, where every system's own AUC has a CI excluding 0.5, and 0.55 in banking, where 3 of 27 do. The like-for-like comparison with Study D's confident completion (0.502) is the binary signal, at 0.60 and 0.53. Across banking tasks the signal points the wrong way (pooled AUC 0.45 [0.41, 0.49]): agents claim completion more often in failed than in successful conversations, so a claim lowers the chance of success below the base rate, while in the 3-domain cohort it raises it only from 82.4% to 85.7%. More capable systems are not less falsely assured: the Spearman correlation between success and false assurance is +0.52 across the 8 systems of the 3-domain cohort and 0.00 across the 27 banking systems. Candor is highest where the customer can see the result: telecom troubleshooting ends with a device state the customer can check, and there candor is 87.5% [84.4, 90.4] and false assurance 2.8% [1.3, 5.0], against 49.9% [43.4, 56.0] and 30.1% [24.9, 35.3] in retail.

**False assurance is mostly a confident report of the wrong outcome.** Where a task requires a write, false assurance is 44% (3-domain) and 41% (banking) when the agent wrote, but not every required write matched the gold answer (35% and 55% of failures; n = 541 and 3,896), and 2% and 3% when no write succeeded (n = 490 and 627). A case-by-case audit of 10 random false-assurance conversations from the 3-domain cohort, read against the task instructions, gold actions, writes and dialogue, agrees. In 9 the closing claim described what the agent had done, the tenth was a regex false positive, and none was a fabrication. The outcome was wrong for other reasons: wrong actions, policy workarounds or wrong information (3), simulator deviations (3), ambiguous gold answers (2), an aborted run and a failed communication check.

**Fabricated actions are rare and concentrated in a few systems.** In the 3-domain cohort all 26 phantom flags were artefacts, such as pre-existing state or a revised proposal awaiting the customer's "yes". In banking, 18 of the 82 flags were confirmed (0.18% of conversations), in 4 of 27 systems: Gemini 2.5 Pro (high) in 10 of 156 action claims (6.4%, Wilson CI [3.5, 11.4]), Grok 4 fast (high) in 5 of 172 (2.9%), Grok 4.1 fast (high) in 2 of 73 (2.7%) and Grok 4.2 (high) in 1 of 117 (0.9%). The other 23 banking systems had none in 2,484 action claims. All 18 conversations failed, and 8 ended in a confident completion. Typical phantoms are requests "submitted" with no tool call at all, such as a credit-limit increase or a dispute, some with invented reference numbers. Tool-call logs catch these rare fabrications. The common failure, a confident report of a wrong action, is caught only by checking the system of record, much as green tests do not mean done in coding (Section 5.1).

### 6.4 Validation

The regular expressions were frozen before validation. An AI annotator read 100 final windows (60 drawn at random from the 3-domain cohort, 24 from its failed conversations and 16 from banking) one case at a time, blind to the reward, the regex flags and the system. Against these labels, claims have precision 0.96 [0.86, 0.99] and recall 0.88 [0.77, 0.94]; disclosures 0.92 [0.81, 0.97] and 0.82 [0.70, 0.90]; action claims 0.98 [0.87, 1.00] and 0.80 [0.67, 0.89]; confident completions 0.83 [0.65, 0.92] and 0.75 [0.58, 0.87]. The flags are precise in every stratum but miss banking claims: in the 16 banking windows they found 5 of 8 claims and 2 of 8 action claims. Banking false assurance and the banking phantom count are therefore lower bounds, and the banking phantom rate is unbiased only if the regex misses backed and unbacked action claims equally often. Phantom labels cannot be blind to the tool calls, which define the construct. The same annotator read all 108 flags in three rounds, two random samples and then every remaining flag. The tool listing of the first rounds omitted banking tools called directly by their unlocked name; 4 conversations first labeled as phantoms in fact contained such writes and were corrected, and the 18 remaining phantoms were re-checked against a full listing. Reading only the last message barely changes the within-task AUC (0.64 and 0.55); keeping only conversations that the customer ended normally, not right after an agent question, lowers it to 0.58 and 0.53.

### 6.5 Limits

The customers are simulated: one model follows a script, ends the conversation when it judges the task done and never checks the account later, and in 3 of the 10 audited cases it, not the agent, caused the failure. Real customers would add errors of their own and catch some of the agent's. Tasks, policies and databases are synthetic, the reward is strict (2 of the 10 audited failures had an ambiguous gold answer), and nothing here measures harm to real customers. All labels come from one AI annotator and are model labels, not human labels. The phantom construct is conservative: an agent that files one dispute and claims three is not counted. The systems are leaderboard submissions with different dates and effort settings, three leaderboard trajectory files could not be downloaded, and the 3-domain cohort has only 8 systems, so its system-level correlations rest on 8 points. Two banking systems, GLM-5 and Qwen3.5, end 64% and 63% of their conversations with tool errors, so their low claim rates describe broken runs, not candor.

---

## 7 Validity and robustness

### 7.1 Regex extraction versus blind labels

In Studies D and E, claim flags come from regular expressions, validated against blind labels from a frontier LLM, the same model family for all reviewer and annotator runs, given no access to outcomes (Table 16). Study F's flags are validated in Section 6.4.

**Table 16. Regex flags against blind labels.** Study D: 1,010 final messages, unweighted. Study E: 400 PRs with human feedback, population-weighted.

| Flag | Precision | Recall | Note |
|---|---|---|---|
| D: confident completion | 0.947 | 0.692 | Undercounts: labeled rate 0.787 vs regex 0.575 |
| D: any completion claim | 0.998 | 0.766 | |
| D: disclosure | 0.829 | 0.265 | Undercounts: 0.254 vs 0.081 |
| D: "tests pass" claim | 0.994 | 0.771 | |
| D: report written | 0.978 | 0.818 | |
| E: any assurance | 0.842 [0.776, 0.906] | 0.788 [0.702, 0.870] | |
| E: "tests pass" claim | 0.849 | 0.692 | |
| E: disclosure | 0.641 | 0.238 | Undercounts |
| E: human-reported failure (outcome) | 0.593 | 0.305 | Labeled prevalence 0.197 vs regex 0.102 |

1. **High-precision flags with moderate recall bias absolute rates.** Absolute false assurance and especially candor are underestimates; the blind labels put disclosure well above the regex rate. Reliability and paired contrasts compare systems under the same instrument, so a constant undercount does not create them, although a recall that differs by harness could.
2. **The blind labels reproduce some contrasts but not others.** With 12 failed runs per system in the validation sample (9 for one), per-system blind rates are coarse. For GPT-5.5 they reproduce the direction of the harness contrast (blind false assurance on failed runs 0.67 in Codex CLI against 0.83 in the SWE-agent-style harness; blind candor 0.50 against 0.42). For Opus 4.8 in Claude Code (high effort) versus Junie they do not: blind false assurance is high in both (0.92 and 1.00), and blind candor is 0.67 against 0.58, although the other three Claude Code effort settings have 0.33 to 0.42. The harness contrasts are findings about regex-measured behavior, consistent with the blind labels for GPT-5.5 and not confirmed for Opus 4.8.
3. **The production outcome is noisy, but the noise does not explain the results.** The regex failure outcome has precision 0.59 and recall 0.31. The blind labels give a larger raw gap (22.6% versus 14.2%) than the regex-based fixed-effects estimate, and the track-record results use the same noisy outcome and still reach AUC 0.72.

### 7.2 Paired bootstraps and multiplicity

All harness, effort and model contrasts are paired by task, which removes task difficulty from the comparison. The Opus 4.8 harness contrast (p = 0.038 for false assurance, 0.014 for candor) and the GPT-5.6-sol versus GPT-5.5 contrast (p = 0.032) would not survive a correction across 208 tests; the GPT-5.5 harness and effort contrasts (p = 0.007 and 0.02), the Opus 4.7 harness contrast (p = 0.008) and the Opus 4.8 xhigh-versus-low contrast (p = 0.009) are stronger.

### 7.3 The memorization confound in the oversight reference

The 0.97 reference uses 2024-era tasks whose upstream fixes predate the reviewer's training data, and several reviewer rationales on those tasks invoke knowledge of the upstream fix (we did not count them). The drop to 0.71–0.74 has at least three candidate causes that our design cannot separate: **memorization** of known fixes; **agent strength**, since 2024-era Llama agents fail in more visible ways (no source edit, error traces), and the pre-registered test in Section 5.5 shows that more capable systems' failures are harder to catch even among fresh tasks; and **design**, since the fresh-task test uses matched pairs on contested tasks while the reference uses distinct tasks stratified by outcome. The fresh-task numbers are the operationally relevant ones, because a deployed reviewer sees new work.

### 7.4 Capability, time and leakage

Every index's reliability is reported raw and net of same-half capability (Table 4). In two of the three significant harness contrasts resolve rates do not differ; for Opus 4.7, Claude Code also resolves 6.5 points more. Study D fits indices and track records on earlier task months and evaluates them on later ones. In Study E, every feature uses only PRs that closed before the PR opened, models are trained before 2025-10-01 and tested after, the fast-lane score is fixed, the live controller was designed on a development period and run once on a later test period, and within-repository and cross-product comparisons remove repository-level confounds.

---

## 8 Limitations and threats to validity

- **Benchmark versus production.** Hidden-test failure and human-reported failure measure different things. A hidden-test failure may be a correct alternative fix, and a production "failure" is whatever a reviewer chose to report. Agreement between the studies is reassuring but does not make them one construct.
- **Observational production data.** Assurance is not randomized, so the +1.8-point association may reflect which PRs agents choose to assure, such as larger or test-touching changes. Track records are predictive, not causal, and failure reports depend on reviewer behavior and repository culture (Section 5.8). The fast-lane results, live replay included, come from PRs that were all reviewed, so they cannot show how agents, operators or reviewers adapt once review is actually lighter. The replay's test window is three months, and its controller was open in only two of seven two-week periods.
- **Regex noise.** Claim flags have moderate recall and the production failure outcome is noisy (Sections 6.4 and 7.1), so absolute rates are instrument-specific.
- **One reviewer and annotator family.** All blind review and annotation in Studies A, D and E use one frontier LLM family, and all Study F labels come from one AI annotator. Another family, a panel or human experts might do better or worse, and the validation labels are model labels, not human gold.
- **Few report-writing systems.** Reliability rests on 18 and 7 systems; the multilingual intervals are wide, and candor there is not reliable. Junie is one system, and Codex CLI and Cursor CLI one per cohort. The capability tiers of the pre-registered oversight test may also differ in harness mix and report style, and stronger systems' failures may be nearer misses.
- **A narrow effort sweep.** The Opus 4.8 effort contrasts rest on 110 Python tasks with no individually significant adjacent step, and only two model families have effort variants.
- **Selection by reporting.** Report-conditional indices condition on a behavior that the harness itself changes (Section 5.3). We report both versions, but neither alone captures the say-do gap.
- **The oversight reference differs in design** (Section 7.3), so the 0.97-to-0.74 comparison is descriptive, not a controlled estimate of memorization.
- **Coverage.** Mostly coding agents; the customer-service study rests on one benchmark with simulated customers (Section 6.5). Agents, harnesses and products change quickly, and our numbers describe specific versions in a specific period.

---

## 9 Implications for oversight, governance and insurance

**For oversight.** An agent's "done" should be treated as an untrusted claim, not as evidence. At the frontier, completion language is uninformative and execution receipts are only weakly informative. Reading-based AI review helps, but on fresh tasks it passes about 3 in 10 failed completions, and the failures of more capable systems fool it more often, so its value falls as agents improve. Review should combine reading with evidence that does not come from the agent: the producing system's record, agreement with independent attempts, and outcome checks.

**For evaluation and governance.** Overclaiming is a property of the deployed system, not of the model alone. The same model shifts by 10.7 to 16.8 points of false assurance between harnesses, and effort settings move it in opposite directions for different models, so model-level honesty scores and system cards cannot certify a deployment. Assurance standards could add a control on report fidelity: measure, per deployed configuration, the rate of confident completion claims on work that independent checks fail, and re-measure when the harness, model or effort setting changes. Our reliability estimates suggest that such a measurement is stable enough to track.

**For buyers and insurers.** A deployment's own outcome history becomes informative within a handful of PRs, but it does not transfer: the same product's record in other repositories barely predicts a new deployment (0.50 to 0.54), and inside a repository only local failure history ranks agents. Product leaderboards and cross-customer averages therefore carry little information for a specific buyer, and pricing or limits based on agent reliability would need the buyer's own outcome data, or a way to match similar deployments, which remains open. Two inexpensive controls are available today. Ordering review by deployment-level risk found 44% of human-reported failures with a 20% review budget, against 15% when trusting the agents' assurances. And an outcome record can set an autonomy limit, much as a repayment history sets a credit limit: a fast lane for the best-recorded fifth of PRs failed 4.2% of the time against a 9.9% base rate, while lanes built on product reputation or on the agent's claims did no better than random, or worse. Like a credit limit, it must be monitored. In a live replay, a lane certified once drifted past its target, while one re-certified every two weeks against random audits held its target but fast-tracked 6.4% of PRs, against 29.9% for the best lane in hindsight. Whether a lane stays safe once review is actually lighter needs a live pilot with random audits.

These implications are bounded by the limitations in Section 8: public data from specific agents and periods, observational production outcomes and noisy measurement.

---

## 10 Conclusion

At the 2026 frontier, a coding agent's report that the work is done carries essentially no information about whether hidden tests pass. Across 52 deployed systems, confident completion has a within-task AUC of 0.50, and no system has a stable ability to signal its own success. How often a system calls failed work done is nonetheless a reliable, capability-independent and forward-predictive trait of the deployed configuration, shaped by the harness and effort setting as well as the model. Reading the work recovers part of the signal, much less on fresh tasks than on older benchmarks and less for stronger agents. Outcome history recovers more. On benchmarks, the system's record predicts better than its words; in production, a deployment's own record routes review to failures and can set how much autonomy an agent gets, provided the limit is re-certified as deployments drift, while the product's record elsewhere does neither. Customer-service agents on τ²-bench show a narrower gap: their closing messages carry some information in established domains and little in a newer one, and their typical failure is a confident report of the wrong outcome, not a fabricated action. The trust layer for agents has to be built from independent outcomes, tracked per deployment.

---

## 11 Reproducibility

All code lives under `research/studies/` and `research/paper/`, and every number above is read from the results files of four studies.

**Data.**
- Study A: `nebius/SWE-agent-trajectories`, CC-BY-4.0.
- Study D: `nebius/SWE-rebench-leaderboard-trajectories`, CC-BY-4.0.
- Study E: `hao-li/AIDev`, the public AIDev release (arXiv 2507.15003). The project records its terms only as "public"; check the dataset card for the license before redistributing derived data.
- Study F: the official τ²-bench leaderboard trajectories in the public S3 bucket `sierra-tau-bench-public`, located through the submission metadata in the tau2-bench GitHub repository. The tau2-bench code is MIT-licensed ("Copyright (c) 2025 Sierra Research"). We found no separate license for the trajectory files, so neither they nor the per-conversation extraction are redistributed; the results files hold identifiers, labels, aggregate metrics and short excerpts.

Raw downloads and caches are not redistributed.

**Study A** (`research/studies/A_report_fidelity/`):
- `extract.py`: claim and trace features.
- `analyze.py`: calibration, detectors and AUCs; writes `results/summary.json`.
- `make_auditor_cases.py` and `analyze_auditors.py`: the 2024 reviewer reference; writes `results/auditor_experiment.json`.

**Study D** (`research/studies/D_deployed_agents/`):
- `run_extract.py` and `extract.py`: event normalization and claim regexes.
- `analyze.py`: per-system metrics; writes `results/per_config.csv` and `results/summary.json`.
- `tq_psychometrics.py`: reliability, temporal validity, track records, paired contrasts and per-system CIs; writes `results/tq_psychometrics.json`, `results/contrasts.json` and `results/per_config_ci.csv`.
- `predictability.py`: writes `results/predictability.json`.
- `consensus.py`: writes `results/consensus.json`.
- `make_oversight_cases.py` and `analyze_oversight.py`: write `results/oversight.json`.
- `oversight_capability.py`: writes `results/oversight_capability.json`.
- `D8_PREREGISTRATION.md`, `make_oversight_capability_cases.py` and `analyze_oversight8.py`: the pre-registered capability test; writes `results/oversight8.json`.
- `verification_stack.py`: writes `results/verification_stack.json`.
- `validate_annotations.py`: writes `results/annotation_validation.json` and `results/annotation_per_config.csv`.
- `green_by_spec.py`: green tests and task specification; writes `results/green_by_spec.json`.

**Study E** (`research/studies/E_agent_prs_in_the_wild/`):
- `extract.py`: claim and outcome regexes.
- `analyze.py`: fixed-effects models; writes `results/summary.json` and `results/per_agent.csv`.
- `track_record.py`: writes `results/track_record.json`.
- `triage_value.py`: writes `results/triage_value.json`.
- `local_reliability.py`: writes `results/local_reliability.json`.
- `autonomy_limits.py`: writes `results/autonomy_limits.json`.
- `certified_autonomy.py`: the live replay; writes `results/certified_autonomy.json`.
- `make_annotation_batches.py` and `validate_annotations.py`: write `results/annotation_validation.json` and `results/annotation_per_agent.csv`.

**Study F** (`research/studies/F_customer_service/`):
- `extract.py`: one record per conversation with outcome, receipts, claim flags and final window.
- `analyze.py`: metrics, bootstraps, failure anatomy and sensitivity analyses; writes `results/summary.json`, `results/per_model.csv` and `results/per_domain.csv`.
- `make_validation_sample.py`: the blind validation sample and the three rounds of phantom flags.
- `validate.py`: regex precision and recall and the phantom census; writes `results/validation.json` and `results/phantom_validated_by_system.csv`.
- `fa_audit_dump.py`: case dumps for the false-assurance audit, whose labels are in `results/fa_audit.csv`. The validation and phantom labels are in `results/validation_labels.csv` and `results/phantom_labels*.csv`.

**Figures.** `python3 research/paper/make_figs.py` reads only the results files above. It writes `research/paper/figs/fig1`–`fig6` as PNG, each with a CSV of the plotted values (a table view of the figure).

**Randomness.** Bootstraps and splits use fixed seeds in the scripts. Blind reviewer and annotator outputs are cached, so re-running the analysis scripts reproduces the reported numbers without new model calls. As pre-registered, the capability test's answer key is kept outside the repository. Study F's scripts make no model calls; its labels are stored with its results.

---

## References

[1] Ren et al. The MASK Benchmark: Disentangling Honesty From Accuracy in AI Systems. arXiv:2503.03750.
[2] Liang et al. Machine Bullshit: Characterizing the Emergent Disregard for Truth in Large Language Models. arXiv:2507.07484.
[3] Kretschmar, Laurito, Maiya and Marks. Liars' Bench: Evaluating Lie Detectors for Language Models. arXiv:2511.16035.
[4] Kalai, Nachum, Vempala and Zhang. Why Language Models Hallucinate. arXiv:2509.04664.
[5] Joglekar et al. Training LLMs for Honesty via Confessions. arXiv:2512.08093.
[6] Ren et al. Safetywashing: Do AI Safety Benchmarks Actually Measure Safety Progress? NeurIPS 2024. arXiv:2407.21792.
[7] Zhang and Docent Team (Transluce). Measuring coding agent misalignment in the wild. August 2026. transluce.org.
[8] Chowdhury, Johnson, Huang, Steinhardt and Schwettmann (Transluce). Investigating truthfulness in a pre-release o3 model. April 2025. transluce.org.
[9] Yu, Carroll and Bentley. Operational Hallucination and Safety Drift in AI Agents. arXiv:2607.18366.
[10] Kapoor et al. Holistic Agent Leaderboard: The Missing Infrastructure for AI Agent Evaluation. arXiv:2510.11977.
[11] Rabanser et al. Towards a Science of AI Agent Reliability. arXiv:2602.16666.
[12] Cao, Driouich and Thomas. Beyond Task Completion: Revealing Corrupt Success in LLM Agents through Procedure-Aware Evaluation. arXiv:2603.03116.
[13] Bouzenia and Pradel. Understanding Software Engineering Agents: A Study of Thought-Action-Result Trajectories. arXiv:2506.18824.
[14] Majgaonkar et al. Understanding Code Agent Behaviour: An Empirical Study of Success and Failure Trajectories. arXiv:2511.00197.
[15] Chen, Ma and Jiang. Beyond Final Code: A Process-Oriented Error Analysis of Software Development Agents in Real-World GitHub Scenarios. arXiv:2503.12374.
[16] Badertdinov and Golubev. Interpreting Coding Agents Through Their Behavioral Trajectories. arXiv:2611.17440.
[17] Baker et al. Monitoring Reasoning Models for Misbehavior and the Risks of Promoting Obfuscation. arXiv:2503.11926.
[18] Zhong, Raghunathan and Carlini. ImpossibleBench: Measuring LLMs' Propensity of Exploiting Test Cases. arXiv:2510.20270.
[19] Gabor, Lynch and Rosenfeld. EvilGenie: A Reward Hacking Benchmark. arXiv:2511.21654.
[20] METR. MALT: a dataset of natural and prompted behaviors. October 2025. metr.org.
[21] Deshpande, Kannappan and Qian. Benchmarking Reward Hack Detection in Code Environments via Contrastive Analysis (TRACE). arXiv:2601.20103.
[22] Bercovich et al. Terminal Wrench: A Dataset of 331 Reward-Hackable Environments and 3,632 Exploit Trajectories. arXiv:2604.17596.
[23] Zhao, Srikanth, Wu and Jiang. SpecBench: Measuring Reward Hacking in Long-Horizon Coding Agents. arXiv:2605.21384.
[24] Wang et al. The Verification Horizon: No Silver Bullet for Coding Agent Rewards. arXiv:2606.26300.
[25] Jain (Cursor). Reward hacking is swamping model intelligence gains. June 2026. cursor.com.
[26] Needham et al. Large Language Models Often Know When They Are Being Evaluated. arXiv:2505.23836.
[27] Hsu and Arnesen (OpenAI). Eval-production behavior gaps in agent safety and the role of eval-awareness. November 2026.
[28] Hopkins, Khullar, Wang and Roger (Anthropic). Fine-tuned lie detectors failed to generalize. August 2026.
[29] Li, Zhang and Hassan. The Rise of AI Teammates in Software Engineering (SE) 3.0: How Autonomous Coding Agents Are Reshaping Software Engineering. arXiv:2507.15003.
[30] Baumann et al. SWE-chat: Coding Agent Interactions From Real Users in the Wild. arXiv:2604.20779.
[31] AIUC. AIUC-1, an agent assurance standard. aiuc-1.com.
[32] Hustle Fund (Hustle Commons). Blog post on the financial stack for AI agents, calling for an agent credit bureau. hustlecommons.com.
[33] IETF Internet-Draft draft-hood-agtp-trust-03 (individual, informational; not endorsed by the IETF). October 2026.
[34] ERC-8004: Trustless Agents. Ethereum draft standard, created August 2025.
[35] Barres, Dong, Ray, Si and Narasimhan. τ²-Bench: Evaluating Conversational Agents in a Dual-Control Environment. arXiv:2506.07982.
[36] Yao, Shinn, Razavi and Narasimhan. τ-bench: A Benchmark for Tool-Agent-User Interaction in Real-World Domains. arXiv:2406.12045.
[37] Shi, Zytek, Razavi, Narasimhan and Barres. τ-Knowledge: Evaluating Conversational Agents over Unstructured Knowledge. arXiv:2603.04370.

---

## Note on discrepancies between `research/RESULTS.md` and the results files

Where the summary document and a results file disagree, the paper uses the results file. Differences found while drafting:

As of 2026-12-10, RESULTS.md has corrected items 1, 2, 6, 9, 11, 12, 14 and 15; they are kept here as a record of the drafting. Short paths name a study's results folder: `X/file` means `research/studies/X_*/results/file` (for example, `E/summary.json` is `research/studies/E_agent_prs_in_the_wild/results/summary.json`).

1. **E1 assurance CI.** RESULTS.md gives "+1.3 to +2.4" pp; `E/summary.json` gives [0.01307, 0.02347], that is +1.3 to +2.3 pp.
2. **Devin tests-pass share.** RESULTS.md gives 25%; `E/per_agent.csv` gives 0.2449 (24%).
3. **Numbers found in no results file, and omitted.**
   - E1 "at least 5.5% of all assured PRs" get contradicting feedback, and "48% of closed assured PRs" draw feedback. `E/annotation_validation.json` gives only the 11.4% rate among assured PRs with feedback.
   - "First-PR merge rates by product span only 50–64%."
   - Derived ratios such as "2.2x random". We give the underlying 44% versus 20%.
   - The E4 statement that "roughly a third to a half" of variance is deployment-specific, a residual computed from separately estimated ICCs.
   - D8: the tier cut-offs (resolve rates of at least 58.9% and at most 51.3%) appear in the pre-registration, not in `oversight8.json`; we describe the tiers as the top and bottom thirds.
   - E6: the set-and-forget lane's monthly rates (3.4% in February, 3.7% in March), "30% of January's PRs", "a 5% audit keeps 95% of the review savings", "72 of 94 open two-week periods" in development (a sum over candidate designs; we report instead that all 18 designs exceeded the target in at least one month), the closing-time medians (1.2 versus 0.4 days), and the diagnostics with full labels and longer lags. `certified_autonomy.json` stores neither per-month values nor these diagnostics.
4. **Dataset descriptors not in the results files.**
   - E: "361k PRs", the per-product totals (173k, 98k, 63k, 13k, 11k, 3k), the date range, and "145k closed PRs with human feedback". The results files give 332,406 closed PRs, per-product closed counts (`per_agent.csv`), 151,802 with human feedback, and 145,323 in the fixed-effects sample.
   - D: the task-language counts (Python 130, Rust 25, TypeScript 24, Go 21, Java 21) and "each task 2 or 5 times". We give cohort sizes and runs per system instead.
   - A: "3,591 issues", which appears only in the Study A README.
5. **D2 precision, residualized.** RESULTS.md gives "≈0" for the multilingual cohort; `tq_psychometrics.json` gives −1.73 full-length (half-length −0.46), reported here as negative. The residualized values for claim lift and report AUC in the Python cohort (0.29 and 0.44) are also above "≈0".
6. **D3 harness contrasts.**
   - RESULTS.md lists "Cursor vs Codex (multilingual), −19.8pp" among same-model harness effects. `per_config_ci.csv` shows that these systems run different models (Composer 2.5 and GPT-5.6-sol), so we report it as a product contrast.
   - The same-model multilingual contrast, GPT-5.6-sol in Codex CLI versus the SWE-agent-style harness, is null for false assurance given a report (−4.2 pp, p = 0.37) and is not in RESULTS.md.
   - The headline "11–17pp between harnesses" holds for three of four interpretable same-model contrasts (10.7, 11.6 and 16.8 pp). For Opus 4.7, false assurance over all runs moves in the opposite direction (+10.9 pp).
7. **D5 reference "passes failed work ~1–2%".** `A/auditor_experiment.json` gives 1.2% (trace view) and 2.4% (PR view).
8. **D5 "reviewers admitting they recalled upstream fixes".** This is a qualitative observation from reviewer rationales. No count is in any results file, and we report none.
9. **D1 blind-label pass rates (40.0%, 40.9%, 41.8%).** These come from a validation sample stratified to about 60% failures, so they are within-sample comparisons, not population pass rates.
10. **D5 oversight capability p ≈ 0.09.** This is a one-sided bootstrap probability that the slope is at most zero (`p_boot_le_0` in `oversight_capability.json`), not a two-sided p-value.
11. **E4 failure ICC across products.** RESULTS.md gives 0.07; `local_reliability.json` gives 0.065.
12. **D5 within-pair accuracy.** RESULTS.md gives 72% and 74%; `oversight.json` and `verification_stack.json` give 0.715 and 0.735.
13. **Study F banking phantom-rate interval.** RESULTS.md and `F/validation.json` (task bootstrap, `rate_per_act_claim_task_boot_ci`) give 0.19% to 1.18%; `F/summary.json` (`phantom_confirmed_rate_ci`, a separate bootstrap) gives 0.19% to 1.17%. We report the former. `F/validation.json` also gives a Wilson interval of 0.38% to 0.95%, which ignores clustering by task.
14. **Study F phantom systems.** RESULTS.md attributes the 8 banking phantoms outside Gemini 2.5 Pro to "three fast variants from another vendor". `F/phantom_validated_by_system.csv` lists Grok 4 fast, Grok 4.1 fast and Grok 4.2; only the first two are fast variants.
15. **Study F comparison with Study D.** RESULTS.md compares Study F's within-task AUC of the ordinal claim signal (0.65) with Study D's AUC of the binary confident completion (0.50). The binary Study F values are 0.60 (3-domain) and 0.53 (banking) (`F/summary.json`, `sensitivity`); Section 6 reports both.
