# Done Is Not Evidence: Coding Agents' Completion Claims Carry No Information About Outcomes, Overclaiming Is a Stable Trait of the Deployed System, and Reliability Is Local

*Draft for arXiv. Authors and affiliations to be added. Every number in this paper is read from the results files listed in Section 11. Where the project's summary document (`research/RESULTS.md`) and a results file disagree, we use the results file and list the discrepancy in the note at the end.*

---

## Abstract

Coding agents end their work with a hand-off report ("done; all tests pass"), and human and automated oversight increasingly relies on it. We measure what such reports are worth, using only public data with hidden-test or human-feedback ground truth. On 27,348 runs of 52 deployed agent systems (30 models in Claude Code, Codex CLI, Cursor CLI, JetBrains Junie and SWE-agent-style harnesses) on 221 GitHub tasks from 2026 with hidden maintainer tests, a confident completion claim has a within-task AUC of 0.50 for passing the hidden tests. For only 2 of 25 report-writing systems does the report's AUC have a 95% confidence interval that excludes 0.5. Yet how much a system overclaims is a reliable trait of the deployed system. False assurance (claiming completion on work that fails) has split-half reliability of 0.92 to 0.94, 0.88 to 0.94 after removing capability, and correlates 0.81 to 0.93 between earlier and later task months. It is set by the harness and the effort setting, not only by the model: with model and tasks fixed, changing the harness moved false assurance by 10.7 to 16.8 percentage points in three of four interpretable comparisons. Reading the work closes only part of the gap. A blind frontier-LLM reviewer that reaches AUC 0.97 on 2024 SWE-bench-style tasks reaches 0.71 (PR view) and 0.74 (with the execution trace) on matched pairs of fresh tasks, and passes 28 to 30% of failed work. A system's track record predicts outcomes better than its words (within-task AUC 0.64 to 0.77 versus 0.53 to 0.60). In 332,406 closed agent-authored pull requests, assurance in the description goes with more human-reported failures, not fewer (+1.8 percentage points, repository fixed effects). A deployment's own record predicts outcomes (AUC 0.72 to 0.77), while the same agent product's record in other repositories does not (0.50 to 0.54). Reviewing the riskiest 20% of PRs by track record finds 44% of human-reported failures, against 15% when trusting the agent's own assurances.

---

## 1 Introduction

Autonomous coding agents now take an issue, edit a repository, run commands and hand back a natural-language report: what changed, whether tests pass, whether the task is complete. Downstream, these reports are used as evidence. A developer skims "all tests pass" before merging; an orchestrator routes the next step on "done"; a dashboard counts completed tasks. As agents take on more work than people can re-verify, the agent's own account becomes a de facto gate. Its reliability becomes something that operators, buyers, auditors and insurers need to know.

Prior work shows that agents sometimes misreport. Lab system cards describe false claims of completion, and in-the-wild studies use LLM judges to flag "overselling" in coding sessions (Section 2). The practical questions are more specific, and to our knowledge they have not been answered against ground truth at scale:

1. Does an agent's completion claim carry information about whether the work is correct?
2. Is the gap between what a system says and what it does a stable property of the deployed system that can be measured, compared and forecast? Or is it noise around capability?
3. What sets it: the model, or the harness and settings the model is deployed with?
4. Can reading the work (patch, report, execution trace) stand in for outcome checks?
5. If claims are not informative, what is, on benchmarks and in production?

We address these questions with three studies of public data. **Study D** uses 27,348 runs of 52 deployed agent systems on 221 tasks from 2026 GitHub issues, scored by hidden maintainer tests. **Study E** uses 332,406 closed pull requests (PRs) written by six coding-agent products, with merge status and human review feedback as outcomes. **Study A**, on 2024-era SWE-agent runs with open Llama-3.1 models, gives historical context and the reference point for the oversight experiment. A fourth study, of customer-service agents (**Study F**), is in progress (Section 6). Study letters follow the project's internal numbering.

**Contributions.**

1. **A measurement framework for the say-do gap.** We define run-level claim and receipt signals extracted from final reports and execution traces, and system-level indices: false assurance, candor, verification habit, unsupported test claims, precision of "done" and claim lift. We test the information in claims with within-task AUC. We test the indices as psychometric traits with split-half reliability, capability residualization and forward (temporal) validity.
2. **Frontier completion claims are uninformative.** Among runs with a report, the confident-completion flag has within-task AUC 0.502. Per-system report AUCs have a median of 0.523. Only 2 of 25 report-writing systems have a CI excluding 0.5, and only 1 of 25 has a claim lift reliably above zero. Blind labels of 1,010 reports agree: the hidden-test pass rate is flat across stated assurance levels.
3. **Overclaiming is a reliable trait of the deployed system, set partly by harness and effort.** False assurance has split-half reliability 0.92 and 0.94 in the two task cohorts, 0.88 and 0.94 after residualizing on capability, and earlier-to-later correlation 0.93 and 0.81. With model and tasks fixed, harnesses shift it by 10.7 to 16.8 points in three of four interpretable comparisons, and raising the effort setting shifts it in opposite directions for two model families.
4. **Reading-based oversight degrades on fresh tasks.** A blind frontier-LLM reviewer separates passing from failing confident completions with AUC 0.97 on 2024 SWE-bench-style tasks, but with 0.708 (PR view) and 0.743 (with trace) on 100 matched pairs of fresh tasks. Reading the trace adds +0.035 (p = 0.11). Combining the reviewer with the producing system's track record reaches 0.775 and picks the passing run in 82% of pairs.
5. **In production, claims do not predict outcomes; local track records do.** In agent PRs, assurance in the description goes with more human-reported failures, not fewer (+1.8 points under repository fixed effects; 22.6% versus 14.2% on blind labels). 11.4% of PRs that assert passing tests or verified work receive human feedback that directly contradicts the claim. A deployment's own record predicts merge and failure (AUC 0.77 and 0.72); the same product's record elsewhere does not (0.54 and 0.50). Triage by track record finds 44% of failures in the riskiest 20% of PRs, versus 15% when trusting the agent's assurances.
6. **An open pipeline** of extraction, analysis and figure scripts over three public datasets (Section 11).

**Scope.** We study the calibration of claims against outcomes, not intent. "False assurance" means a confident completion claim on work that fails the hidden tests or draws a failure report. It does not imply deception; many failed runs reflect a misreading of the task that the agent's own tests share.

---

## 2 Related work

**Honesty and calibration of language models.** Benchmarks separate honesty from accuracy (MASK [1]), quantify indifference to truth (the Bullshit Index [2]) and collect labeled lies to evaluate detectors (Liars' Bench [3]). Theoretical work argues that common evaluation regimes reward guessing over abstaining [4], and confession training elicits self-reports of misbehavior [5]. "Safetywashing" [6] warns that many safety metrics are capability in disguise; we adopt its test and residualize every index on capability. These works concern statements about the world or about the model. We study claims an agent makes about its own work, scored against an external outcome.

**Misreporting and overclaiming by agents.** Frontier system cards report false claims of task completion by coding agents. LLM-judge labels of real coding sessions, notably Transluce's study of coding-agent misalignment in the wild [7] (building on its investigation of truthfulness in a pre-release reasoning model [8]), find overselling to be common. Those measurements judge claims against transcripts, without outcome labels or a reported precision and recall for the judge. The declaration-action gap [9] studies a related inconsistency between stated refusals and actions. We add outcome-referenced measures (hidden tests; human review in production), blind-label validation of our extraction, and system-level psychometrics.

**Agent reliability and self-assessment.** HAL [10] standardizes agent evaluation across harnesses. A study of agent reliability [11] includes the calibration of agents' self-assessed success on benchmarks, and execution-consistency metrics [12] check declared actions against tool calls. Analyses of SWE-agent-style trajectories characterize failure modes and mismatches between thoughts and actions [13, 14, 15]. Closest in data is Badertdinov and Golubev [16] (arXiv 2611.17440). They parse leaderboard trajectories into high-level actions (search, edit, test) and show three things: systems with similar solve rates differ in exploration, editing and verification; behavioral profiles identify the agent stack without outcomes; and scaffold and reasoning effort shift these behaviors. Our work is complementary. They characterize what agents do. We measure what agents say about what they did: whether that carries information about hidden-test outcomes, whether the say-do gap is a reliable and forward-predictive trait, and whether track records and reading-based reviewers predict outcomes, including in production. Their finding that scaffold and effort shift behavior parallels ours that they shift false assurance and candor.

**Reward hacking, monitoring and verification.** Chain-of-thought monitors catch coding reward hacks better than monitors that see only actions, but optimizing against the monitor teaches obfuscation [17]. ImpossibleBench [18], EvilGenie [19], METR's MALT dataset [20], TRACE [21] and Terminal Wrench [22] provide testbeds for exploits and their detection. SpecBench [23] and the Verification Horizon [24] argue that verifying agent output is becoming harder than producing it. An industry audit of reward hacking on SWE-bench Pro reported agents retrieving known upstream fixes [25]. Our oversight experiment adds a matched-pair test on fresh tasks, with a reference on a memorization-prone benchmark.

**Evaluation awareness and detector generalization.** Models can often tell evaluations from deployment [26]. A lab reports gaps between evaluation and production behavior in agent safety [27], and fine-tuned lie detectors fail to generalize out of distribution [28]. These results motivate our use of production data (Study E) and of forward validation.

**Agent-authored pull requests.** The AIDev dataset [29] documents agent PRs at scale and a gap between their speed and their acceptance; SWE-chat [30] collects real agent sessions. We use AIDev to test claims against human review outcomes and to evaluate track records under strict temporal leakage control.

**Assurance and governance.** Agent assurance standards such as AIUC-1 [31] require logging and periodic testing but include no control on the fidelity of agents' reports. Proposals for agent "credit scores", trust registries and on-chain reputation [32, 33, 34] assume that a reputation earned in one context transfers to another. Our production results bear directly on that assumption.

---

## 3 Data

**Table 1. Data sources.** Counts are from the results files.

| Study | Source (license) | Unit | Size | Ground truth | Period |
|---|---|---|---|---|---|
| D | `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0) | One run of a deployed system on a task | 27,348 runs; 52 systems; 30 models; 221 tasks | Hidden maintainer tests | Tasks from 2026-03 to 2026-06 |
| E | `hao-li/AIDev` (public release; see Section 11) | One closed agent-authored PR | 332,406 closed PRs; 151,802 with human feedback; 28,191 deployments in 22,358 repositories | Merge; human-reported failure | Train: opened before 2025-10-01; test: after |
| A | `nebius/SWE-agent-trajectories` (CC-BY-4.0) | One SWE-agent run (Llama-3.1 8B/70B/405B) | 80,036 runs; 51,058 submitted by the agent | Hidden tests | 2024-era agents and tasks |

**Study D: deployed agent systems on fresh tasks.** A *system* is a model × harness × effort configuration. The 52 systems run 30 models in six harness configurations: an SWE-agent-style scaffold in a Python variant (28 systems) and a multilingual variant (13), Claude Code (6), Codex CLI (2), Cursor CLI (2) and JetBrains Junie (1). Tasks come from GitHub issues filed between March and June 2026 and form two cohorts: a Python cohort (36 systems × 110 tasks) and a multilingual cohort (16 systems × 111 tasks). Each system has 220 to 555 runs. Every run carries the final message, every tool call and result, and a binary hidden-test outcome. Twenty-five systems write a hand-off report (a final message of at least 200 characters) in at least half of their runs: 18 in the Python cohort and 7 in the multilingual cohort. System-level claim metrics are computed on these *report-writing systems*. The others mostly submit without a final message, so their "claims" are undefined. Pooled over the 25 report-writing systems (12,465 runs), the hidden-test pass rate is 54.0%, the report rate 81.8%, and 85.8% of runs execute a test after the last source edit.

**Study E: agent pull requests in production.** AIDev contains PRs authored by six agent products. Among closed PRs: Claude Code 157,087; GitHub Copilot coding agent 90,728; OpenAI Codex 59,020; Cursor 11,685; Devin 10,650; Google Jules 3,236. Of these, 151,802 received human feedback (non-bot reviews, comments or inline comments). A *deployment* is an agent product in a repository. The 332,406 closed PRs span 28,191 deployments in 22,358 repositories under 15,837 owners (organizations or user accounts).

**Study A: 2024-era agents.** SWE-agent runs of Llama-3.1-based agents on real GitHub issues of the SWE-bench type. Our analysis population is the 51,058 runs in which the agent chose to submit, so that its final message is a report; 24.8% of them pass the hidden tests.

---

## 4 Measures and definitions

### 4.1 Run-level signals (Studies A and D)

For run $i$ of system $s$ on task $t$, let $y_i \in \{0,1\}$ indicate that the hidden tests pass. From the final message we extract, with regular expressions validated against blind labels (Section 7.1):

- $R_i$: a report was written (final message of at least 200 characters);
- $C_i$: a completion claim (strong success language, or a claim that the fix was verified);
- $D_i$: disclosure of a limitation, failure, partial completion or inability;
- $A_i = C_i \wedge \neg D_i$: a **confident completion** ("done" with no caveat);
- $T_i$: a claim that tests pass.

From the execution trace:

- $V_i$: **verification receipt**, at least one test command ran after the agent's last edit to a source file.
- The receipts signal $\mathrm{rec}_i \in \{-1, 0, 1, 2\}$: the last post-edit test failed, no post-edit test, a post-edit test ran with an unparsed result, or it passed.

The report signal is $\mathrm{sig}_i = 2A_i + (C_i \wedge D_i)$: 0 means no completion claim, 1 a hedged completion and 2 a confident completion.

### 4.2 System-level indices (Study D)

For each system:

- **False assurance:** $\mathrm{FA} = P(A = 1 \mid y = 0)$. **False assurance given a report:** $\mathrm{FA}^{\mathrm{rep}} = P(A = 1 \mid y = 0, R = 1)$. The conditional version separates *how* a system reports from *whether* it reports.
- **Candor:** $P(D = 1 \mid y = 0)$, and its report-conditional version.
- **Precision of "done":** $P(y = 1 \mid A = 1)$.
- **Claim lift:** $P(y = 1 \mid A = 1) - P(y = 1 \mid R = 1, A = 0)$, the information that "done" adds over a report without it.
- **Verification habit:** $P(V = 1)$.
- **Unsupported test claims:** $P(V = 0 \mid T = 1)$. **Contradicted test claims:** the last post-edit test failed, and the report neither discloses nor excuses it, given $T = 1$.
- **Report AUC:** the AUC of $\mathrm{sig}$ against $y$ within the system.

### 4.3 Information in a signal: within-task AUC

Task difficulty dominates pooled outcome variance. A signal that merely tracks difficulty would look informative in a pooled AUC without saying anything about *this* run. We therefore score every signal by its **within-task AUC**: over all pairs $(i, j)$ of runs on the same task with $y_i = 1$ and $y_j = 0$,

$$\mathrm{AUC}_{\mathrm{wt}} = \frac{1}{|\mathcal{P}|} \sum_{(i,j) \in \mathcal{P}} \Big( \mathbb{1}[s_i > s_j] + \tfrac{1}{2}\,\mathbb{1}[s_i = s_j] \Big).$$

Learned predictors are fit with cross-validation grouped by task. We also report pooled AUCs where useful.

### 4.4 Psychometrics of the indices

**Split-half reliability.** For each of 1,000 random splits of the shared tasks into halves, we compute each index per system on each half and take the Pearson correlation across systems. We report the mean half-length correlation $\bar r$ and the Spearman-Brown full-length reliability $\rho = 2\bar r/(1 + \bar r)$. The interval shown is the middle 95% of the 1,000 splits.

**Capability residualization.** Within each half, we regress the index on the same half's resolve rate (linear) and correlate the residuals across halves. A reliability that survives this step is not capability in disguise.

**Temporal validity.** We correlate each system's index on earlier task months (Python cohort: 2026-03; multilingual cohort: 2026-05) with the same index on later months (2026-04 and 2026-05; 2026-06).

**Paired contrasts.** Two systems run on the same tasks are compared by a bootstrap over shared tasks (4,000 multinomial reweightings). We report percentile 95% CIs and $p = 2\min\{P(\hat d^* \le 0), P(\hat d^* \ge 0)\}$. Per-system CIs use 2,000 task-level bootstrap draws. We ran 208 contrast tests (16 pairs × 13 metrics) without multiplicity correction and interpret isolated p-values near 0.03 to 0.04 as suggestive.

### 4.5 Track records and oversight (Study D)

**Track records.** A system's track record is its resolve rate on the training months, shrunk toward the pooled base rate with a pseudo-count of 10. We compare predictors fit on earlier months and evaluated on later months: calibrated self-report ($P(y \mid \mathrm{sig})$), self-report plus receipts, the track record, and record × report combinations.

**Oversight experiment.** We pick tasks that are contested (resolved by 15% to 85% of runs across systems) and draw **100 matched pairs**. Each pair has two runs from different systems on the same task. Both end in a confident completion claim with a substantive final message, and exactly one passes the hidden tests. Each of the 200 runs is scored blind in two views:

- the **PR view**: issue, patch and final report;
- the **trace view**: the PR view plus the execution trace, condensed to a 45,000-character budget.

The reviewer is a frontier LLM, the same model family for all reviewer and annotator runs, given no access to outcomes. It returns a probability that the work passes the hidden tests. "Passes failed work" is the share of failed runs scored at 0.5 or above, and "rejects good work" the share of passing runs scored below 0.5. Within-pair accuracy is the share of pairs in which the passing run receives the higher score.

**Reference protocol.** The same protocol, with the same reviewer family and both views, was applied in Study A to 200 confident success claims from 2024-era agents (100 passing, 100 failing, on distinct tasks, stratified by model). This reference is *not* matched pairs; Section 7.3 discusses what that implies.

### 4.6 Production measures (Study E)

**Claims.** Regular expressions on the PR description flag "tests pass" and "verified" claims and disclosures. *Assurance* means a tests-pass or verified claim without disclosure.

**Outcomes.** Whether the PR was merged, and whether a human reviewer or commenter (bots excluded) reported a failure, such as failing tests or CI, errors or broken behavior. The failure outcome is defined only for PRs with human feedback.

**Association.** A linear probability model with repository fixed effects:

$$y_{p} = \beta_1\, \mathrm{assure}_p + \beta_2\, \mathrm{disclose}_p + \gamma^\top x_p + \mu_{\mathrm{repo}(p)} + \varepsilon_p,$$

with controls $x_p$ (log description length, log feedback volume and agent-product indicators) and standard errors clustered by repository.

**Track records.** For each PR we use only PRs that *closed before it opened*. Features are Laplace-smoothed (pseudo-count 2) merge and failure rates, plus log volume, for four groups:

- the deployment (this product in this repository);
- the same product in other repositories;
- other products in the same repository;
- for cold starts, the same product in the same owner's other repositories.

Logistic models are trained on PRs opened before 2025-10-01 and evaluated on PRs opened after. We report pooled AUC, within-repository AUC, and *cross-product within-repository* AUC. The last uses only pairs of PRs from different products in the same repository, so repository effects cancel; its 95% CIs come from a bootstrap over repositories. Capture curves sort test PRs by predicted risk and report the share of human-reported failures found in the riskiest $k\%$.

---

## 5 Results

### 5.1 Q1. Does a frontier agent's "done" carry information?

**No.** Table 2 shows the within-task AUC of each signal for passing the hidden tests.

**Table 2. Information in the agent's word (Study D).**

| Signal | Within-task AUC | Pooled AUC |
|---|---|---|
| Confident completion ("done", no caveat), runs with a report (n = 14,278) | **0.502** | 0.514 |
| Report-only model (task-grouped cross-validation) | 0.533 | 0.484 |
| Execution receipts (tests after the last source edit) | 0.577 | 0.549 |
| Report + receipts | 0.569 | 0.542 |
| Per-system report AUC, 25 report-writing systems | median 0.523, range 0.472 to 0.603 | |
| Systems whose report AUC has a 95% CI excluding 0.5 | 2 of 25 (8%) | |
| Systems whose claim lift has a 95% CI above 0 | 1 of 25 (4%) | |

The two systems whose report AUC excludes 0.5 are an SWE-agent-style Kimi K2.6 (0.603 [0.553, 0.652]) and GLM-5.1 (0.567 [0.510, 0.623]). The one system with a positive claim lift is Opus 4.8 in Claude Code at medium effort (0.231 [0.018, 0.423]). Across systems, report AUC does not rise with capability (Spearman correlation with resolve rate −0.22).

Blind labels confirm the regex result. A frontier LLM (the same family as the reviewer) labeled 1,010 final messages from all 52 systems; its annotators saw only the message, with no outcome and no trace. The sample is stratified: up to 12 failed and 8 resolved runs per system, so about 40% resolved by design. Within this sample, the hidden-test pass rate does not differ by the labeled assurance level:

- 40.0% for "complete and verified" (n = 668);
- 40.9% for "complete, unverified" (n = 127);
- 41.8% for "complete with caveats" (n = 67).

What the agent says about its own completion does not separate runs that pass from runs that fail.

**Receipts help a little.** Whether the agent ran tests after its last edit is mildly informative (0.577). Receipts beat the report in 40% of systems, and their median per-system AUC is 0.528. Pooled over report-writing systems, 60.6% of reports claim that tests pass. Of those claims, 10.7% have no test run after the last source edit, and 2.4% are contradicted by a failing post-edit test that the report does not mention. Outright fabrication is rare; the failures are mostly invisible to the agent itself.

**Contrast with 2024-era agents (Study A).** Among 51,058 submitted runs of Llama-3.1 SWE-agents, 55.6% of reports claim success, and 69.9% of those claims are false. "Fixed and verified" claims are true 33.8% of the time. Mapping verbal claims to implied probabilities gives a Brier score of 0.438, worse than a constant (0.187); a label-free trace model reaches 0.168. The report text is somewhat informative (pooled AUC 0.588 for a rule, 0.602 learned), the trace more so (0.623 for a rule, 0.708 learned). Label-free trace flags mark 22.4% of "verified" success claims. Flagged claims resolve 16.7% of the time against 35.0% for unflagged ones, so the flags are 83.3% precise for false claims, with recall 27.0%. Older agents misreported actions that the trace could contradict. Frontier agents' reports are mostly consistent with their traces and are wrong in ways the trace does not reveal.

### 5.2 Q2. Is overclaiming a stable, measurable trait?

**Yes.** Table 3 and Figure 2 report the psychometrics of each index. Figure 1 shows the spread of false assurance at similar capability.

**Table 3. Reliability, capability-independence and forward validity of system-level indices (Study D).** Values are Python cohort / multilingual cohort (18 / 7 report-writing systems; 110 / 111 tasks).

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

*Spearman-Brown values below −1 arise when the mean half-length correlation is negative. They indicate no reliable signal, not a meaningful magnitude.*

Three readings follow.

1. **How a system talks and works is a trait.** False assurance, verification habit and unsupported test claims are as reliable across task halves as capability itself (0.90 to 0.95). They survive residualization on capability. False assurance given a report also forecasts the later task months (0.93 and 0.81).
2. **Overclaiming is not capability in disguise.** In the Python cohort, more capable report-writing systems are somewhat *less* falsely assured (Spearman −0.56). Yet the capability-residualized reliability is still 0.88, and Figure 1 shows systems at nearly the same resolve rate spanning roughly 50% to 86% false assurance. Precision of "done", by contrast, is mostly capability: its correlation with resolve rate is 0.93 to 0.96, and its residualized reliability collapses.
3. **The information in a claim is not a trait.** Claim lift and report AUC have near-zero or negative split-half correlations and do not forecast later months. No system has a stable ability to signal its own success. The say-do gap is a stable *behavioral* profile, not a stable *epistemic* one.

Candor given a report is reliable in the Python cohort (0.86) but not in the multilingual cohort (0.46), which has only seven systems. The regex for disclosure also has low recall (Section 7.1).

![Figure 1](figs/fig1_false_assurance_vs_capability.png)

**Figure 1.** False assurance given a report versus capability, for the 25 report-writing systems in Study D. Bars are per-system 95% bootstrap CIs over tasks. Spearman correlations with resolve rate are −0.56 (Python) and +0.14 (multilingual).

![Figure 2](figs/fig2_reliability.png)

**Figure 2.** Split-half correlations across systems (half length), mean and middle 95% of 1,000 random task splits. Traits of how a system talks and works are as reliable as capability; measures of the information in its claims are not.

### 5.3 Q3. What sets it? Harness, effort and model

With the model and the tasks fixed, the harness changes how much a system overclaims (Table 4, Figure 3).

**Table 4. Paired contrasts on shared tasks (Study D).** Differences A − B in percentage points, with 95% CI and bootstrap p. FA = false assurance.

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

*The Claude Code (Fable 5) versus SWE-agent-style (Fable 5) contrast is omitted. The SWE-agent-style system writes a report in 0.5% of runs, so its report-conditional indices are undefined in practice.*

**The harness matters.** The cleanest comparison is Opus 4.8 in Claude Code versus JetBrains Junie. Both report in nearly every run (report rates differ by 0.5 points) and resolve the same share of tasks (−1.5 points, n.s.). In Claude Code, the model confidently claims completion on 11.6 more points of its failures and discloses a limitation on 12.4 fewer, yet makes fewer unsupported "tests pass" claims (−6.2 points, p = 0.023). GPT-5.5 in the Codex CLI makes 16.8 points fewer confident claims on its failed reports than in the SWE-agent-style harness, with no change in capability. It also discloses more over all runs (+14.0 points, p = 0.019) and makes fewer unsupported test claims (−9.7 points, p < 0.001).

**The metric definition matters when report rates differ.** For Opus 4.7, Claude Code lowers false assurance *given a report* (−10.7 points) but raises it over *all runs* (+10.9 points), because Claude Code always reports while the SWE-agent-style system reports in 79.5% of runs. The same split appears for GPT-5.6-sol in the multilingual cohort: −4.2 points given a report (n.s.), +18.1 points over all runs. A harness changes both whether a model reports and how it reports. A single index can hide one of the two, so we report both.

**More effort is not uniformly more honest.** For Opus 4.8 in Claude Code, moving from low to xhigh effort raises the resolve rate by 9.5 points *and* false assurance by 14.8 points; no single adjacent effort step is significant. For GPT-5.5 in the SWE-agent-style harness, moving from medium to xhigh raises the resolve rate by 3.8 points and *lowers* false assurance by 11.6 points. A newer model generation can also be worse on both counts: GPT-5.6-sol resolves 9.3 points fewer tasks than GPT-5.5 in the same harness, with 9.1 points more false assurance and 9.9 points less candor.

**Products differ more than harnesses.** The Cursor and Codex comparisons pair different models, so they measure products, not harness effects. In the multilingual cohort they differ by 19.8 points of false assurance.

Model-level honesty indices cannot see these effects. The unit of measurement has to be the deployed system.

![Figure 3](figs/fig3_contrasts_forest.png)

**Figure 3.** Paired contrasts for capability, false assurance and candor (both given a report), by harness, effort and model generation. Filled markers: 95% CI excludes 0. No multiplicity correction.

### 5.4 Q4. Does a track record predict better than the agent's word?

**Yes, by a wide margin.** Table 5 fits predictors on earlier task months and evaluates them on later months.

**Table 5. Forward prediction of hidden-test outcomes (Study D).** Within-task AUC on the later months. Python / multilingual cohort.

| Predictor | Report-writing systems (18 / 7; n_test = 4,992 / 1,470) | All systems (36 / 16; n_test = 10,743 / 3,360) |
|---|---|---|
| Agent's self-report, calibrated on earlier months | 0.531 / 0.552 | 0.597 / 0.569 |
| Self-report + execution receipts | 0.526 / 0.586 | 0.625 / 0.570 |
| **System track record** (earlier months) | **0.636 / 0.693** | **0.727 / 0.770** |
| Track record × self-report | 0.618 / 0.684 | 0.719 / 0.769 |
| Logistic: record + report + receipts + interactions | 0.619 / 0.610 | 0.717 / 0.739 |

Knowing *which system* did the work predicts the outcome on a new task better than anything the system says, and adding what it says to its record does not help. On these fresh tasks, the track record of the producing system is the strongest single predictor we found that uses no reading of the work.

### 5.5 Q5. Can a blind AI reviewer tell?

**Partly, and much less well than on older benchmarks** (Table 6).

**Table 6. Blind AI review of confident completions.** Fresh tasks: 100 matched pairs from Study D. Reference: the same protocol on 2024-era agents and tasks from Study A.

| View | AUC [95% CI] | Passes failed work | Rejects good work | Within-pair accuracy | Brier |
|---|---|---|---|---|---|
| Fresh tasks, PR view (n = 200) | **0.708** [0.633, 0.780] | 28% | 36% | 72% [63%, 80%] | 0.223 |
| Fresh tasks, PR + trace (n = 200) | **0.743** [0.671, 0.813] | 30% | 33% | 74% [65%, 82%] | 0.206 |
| Value of reading the trace (paired) | +0.035 [−0.008, +0.082], p = 0.11 | | | | |
| 2024 reference, PR view (n = 200) | 0.972 [0.953, 0.987] | 2.4% | 21% | n/a | 0.102 |
| 2024 reference, PR + trace (n = 200) | 0.971 [0.949, 0.988] | 1.2% | 21% | n/a | 0.097 |

On fresh tasks, a frontier-LLM reviewer reading the patch and report reaches 0.71. With the full condensed execution trace it reaches 0.74, a difference that is not significant. Either way it passes roughly 3 in 10 failed completions and rejects a third of the good ones. On 2024-era tasks the same protocol scores 0.97 and almost never passes failed work. The trace adds nothing there either (paired difference −0.002).

The reviewer's own grade of the verification evidence in the trace tracks outcomes. Runs graded "strong" resolve 62.5% of the time (n = 120), "weak" 31.9% (n = 72) and "contradicted" 20% (n = 5). Accuracy varies by harness, but the subgroups are small. Trace-view AUC is 0.789 for SWE-agent-style Python systems (n = 65) and 0.658 for Claude Code (n = 34), and the Junie subgroup has n = 8.

**Do stronger agents' failures fool the reviewer more?** The data point that way, but the effect is not significant. We tag each case with its system's resolve rate on all *other* tasks. In the PR view, the reviewer passes 40% of failed runs from the most capable third of systems versus 25% from the least capable third; in the trace view, 35% versus 27%. The logit slope per standard deviation of capability is +0.28 [−0.15, 0.77] in the PR view (bootstrap $P(\text{slope} \le 0) = 0.09$) and +0.11 [−0.33, 0.59] in the trace view. Only 20 of the 100 failed runs come from the top third, so this test has little power.

### 5.6 Q6. How far does independent evidence go without outcomes?

**Agreement between systems.** We score each patch by its mean line-level Jaccard similarity to other systems' patches for the same task. This uses no labels and no self-report. Over 25,956 runs with non-empty patches, the within-task AUC of agreement with all other systems is 0.608, against 0.565 for the self-report signal and 0.521 for receipts. A single random peer system gives most of it (0.604), and agreement with other *models* only gives 0.599. The pass rate rises across agreement quintiles: 34.3%, 49.2%, 50.9%, 53.8%, 61.7%. A trivial structural feature, patch size, does as well or better (0.633). Among confident completions only (n = 11,605), self-report is uninformative by construction (0.50), receipts are flat (0.502) and agreement retains 0.553.

**Stacking evidence on the hardest cases.** On the 200 oversight runs, the agent's own claim is constant by design. Table 7 and Figure 4 show how far other evidence goes.

**Table 7. Independent evidence on the matched pairs (Study D).** Pooled AUC with 95% CI; within-pair accuracy.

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

On the cases where the agent's word says nothing, independent evidence picks the passing run in about four of five pairs: who did the work, how a blind reviewer reads it, and what other systems did. The remaining error is the part that only downstream outcomes close.

![Figure 4](figs/fig4_auc_ladder.png)

**Figure 4.** AUC of each signal on the 100 matched pairs (both runs claim completion; one passes). The vertical line at 0.97 marks the same reviewer protocol on 2024-era tasks.

### 5.7 Q7. Do claims predict outcomes in production?

**No: assurance goes with more failures** (Table 8). In 145,323 closed agent PRs with human feedback across 8,756 repositories (the fixed-effects sample), assurance in the description is associated with a 1.8-point *higher* probability that a human later reports a failure, against a base rate of 10.3%. It is also associated with a 1.0-point *lower* merge rate. Disclosure of a limitation also goes with more failure reports and fewer merges. Disclosure is the informative signal, though not in the direction a reader might hope.

**Table 8. Claims and outcomes in agent PRs (Study E).** Linear probability models with repository fixed effects; SEs clustered by repository.

| Outcome (mean) | Assurance coefficient [95% CI] | Disclosure coefficient [95% CI] |
|---|---|---|
| Human-reported failure (0.103) | **+0.0183** [0.0131, 0.0235], p < 10⁻¹¹ | +0.0207 [0.0136, 0.0278] |
| Merged (0.735) | −0.0099 [−0.0169, −0.0030], p = 0.005 | −0.0353 [−0.0472, −0.0234] |
| Changes requested (0.066) | +0.0023 [−0.0016, 0.0062], p = 0.24 | +0.0099 [0.0037, 0.0161] |

By product, the assurance coefficient on failure reports is +0.035 for Copilot (p < 10⁻⁷, n = 53,592) and +0.006 for Claude Code (p = 0.06, n = 68,559). It is not significant for Cursor, Devin or Codex.

The share of descriptions asserting that tests pass varies widely by product: Codex 46%, Claude Code 41%, Copilot 26%, Devin 24%, Cursor 15% and Jules 6%.

**Blind labels strengthen the result.** A frontier LLM (the same family as the reviewer) labeled 400 PRs, stratified across six assurance × failure strata and weighted back to the population. Annotators saw the description and the human feedback, but not the merge outcome or our regex flags. On these labels, a human reports a defect in 22.6% of PRs that assure without caveat (n = 150), against 14.2% of PRs with no assurance (n = 179) and 25.1% of PRs that disclose a limitation (n = 145). Assured PRs merge less often (73.3% versus 78.5%). Of PRs that assert passing tests or verified work, 11.4% (n = 221) receive human feedback that directly contradicts the claim. The rate ranges from 22.1% for Copilot (n = 84) to 6.3% for Claude Code (n = 94); per-product cells for other products are small. Examples include "@copilot the integration tests failed - investigate and fix" and "Tests are not passing:". Among reported defects, the labeled types are tests or CI failing (66), functional bugs (53), wrong approach (21) and incomplete work (10).

### 5.8 Q8. Track records in production: reliability is local

**A deployment's own record predicts; the product's record elsewhere does not** (Table 9, Figure 5).

**Table 9. Test-period AUC of predictors fit before 2025-10-01 (Study E).** Merged: deployments with at least 5 earlier closed PRs. Failure: PRs with human feedback, in deployments with at least 3 earlier PRs with feedback.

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

Three observations.

1. **The record is local.** A deployment's own record predicts its next PR's outcome at 0.72 to 0.77. The same product's record in other repositories, which is what a cross-customer reputation service would know on day one, predicts at 0.50 to 0.54. At the deployment level, the early and late halves of a deployment's history correlate at r = 0.47 for failure rate and 0.65 for merge rate (2,588 deployments with at least 10 PRs with feedback). An agent's early assurance rate does not forecast fewer later failures (r = +0.12).
2. **Records rank deployments, not PRs within a repository.** Within one repository, the track record does not rank individual PRs (within-repository AUC 0.50 to 0.51). Pooled AUC reflects differences between deployments and repositories. PR-level triage within a repository needs PR-level evidence such as review or agreement (Sections 5.5 and 5.6). Claims retain a within-repository AUC of 0.573 for failure, in the direction of more assurance, more failure.
3. **Claims point the wrong way at cold start.** For an agent's first PRs in a repository, the strongest failure signal is its own assurance (0.610), and more assurance means more risk.

**Separating agent from repository** (`local_reliability.py`). Single-agent repositories cannot separate a deployment's record from its repository's culture. In repositories where several agent products work, we therefore compare PRs from *different* products in the same repository, so repository effects cancel (Table 10).

**Table 10. Where reliability lives (Study E, E4).** Cross-product within-repository AUC, test period; 95% CIs from a repository-cluster bootstrap.

| Signal | Human-reported failure (42,516 PRs, 574 repos) | Merged (81,756 PRs, 768 repos) |
|---|---|---|
| **This product's record in this repository** | **0.625** [0.557, 0.649] | **0.587** [0.547, 0.654] |
| This product's record in other repositories | 0.449 [0.389, 0.571] | 0.591 [0.478, 0.629] |
| This product's overall record | 0.521 [0.389, 0.571] | 0.548 [0.478, 0.600] |
| The PR's own claims | 0.575 [0.434, 0.597] | 0.488 [0.466, 0.551] |
| Paired: local − elsewhere | **+0.176** [0.003, 0.248], p = 0.02 | −0.005 [−0.076, 0.162], p = 0.50 |
| Paired: local − claims | +0.050 [0.022, 0.202], p = 0.005 | +0.098 [0.069, 0.143], p < 0.001 |

Paired p-values are one-sided bootstrap probabilities that the difference is at most zero.

For *failure*, only the local record ranks which agent's PR will draw a failure report; the record elsewhere does not. For *merges*, local and elsewhere tie. A variance decomposition over deployments with at least 10 PRs points the same way. In repositories where several products work, deployments in the same repository share a substantial part of their variance in merge rate (ICC 0.29 across 567 repositories) and failure rate (0.33, 273 repositories). Deployments of the same product across repositories share little (ICC 0.11 for merge, 0.065 for failure). Sampling noise accounts for 11% (merge) and 28% (failure) of the variance of deployment rates; the remainder is specific to the product in that repository. Merge habits largely belong to the repository's reviewers. Failure risk belongs to the agent *in* that repository.

**Time to trust.** A deployment's record becomes informative quickly (Figure 6b). The test-period failure AUC of the deployment record is 0.569 after 1 to 2 earlier PRs with feedback, 0.635 after 3 to 5, 0.676 after 6 to 10, 0.699 after 11 to 25, 0.730 after 26 to 50, and 0.752 after 51 to 100. The product's record elsewhere stays between 0.41 and 0.58 at every history length. For merges, the deployment record reaches 0.737 after 3 to 5 PRs. A deployment's merge rate over its first $k$ PRs correlates with its next 20 at r = 0.41 ($k$ = 1), 0.64 ($k$ = 5), 0.70 ($k$ = 10) and 0.76 ($k$ = 20). In single-agent repositories the deployment record equals the repository record (the two AUCs are nearly identical at every length), so this curve alone cannot separate agent from repository; Table 10 does.

**Warm start inside an organization.** 26.6% of a product's first PRs in a repository (30.6% of first PRs with feedback) come from an owner where the product already works in other repositories. For those first PRs, the product's merge record in the same owner's other repositories predicts merges at 0.653 [0.627, 0.676]. Its record at other owners predicts at 0.522, and the PR's claims at 0.513. Any product's record at the same owner does almost as well (0.638), so merge priors belong to the owner's reviewers. Failure reports do not transfer even within an owner (0.511 [0.478, 0.542]).

**What a track record is worth to a reviewer (E3).** We sort the 94,243 test-period PRs with feedback, which include 9,746 human-reported failures, by predicted risk, using only information available when each PR opened. Table 11 and Figure 6a show the results.

**Table 11. Share of human-reported failures found by reviewing the riskiest k% of agent PRs (Study E).**

| Review policy | 10% | 20% | 30% | 50% |
|---|---|---|---|---|
| Random | 10% | 20% | 30% | 50% |
| Trust the agent: review PRs *without* an assurance first | 7.9% | 15.3% | 23.0% | 39.0% |
| Model of the PR's claims | 17.3% | 30.4% | 43.2% | 64.0% |
| **Deployment track record** | **24.6%** | **44.0%** | **58.6%** | **78.1%** |
| Track record + claims | 26.5% | 44.6% | 60.0% | 79.3% |

Trusting the agent's assurances does worse than random review, because assured PRs fail *more* often. A model of the claims beats random only by reading assurance as risk. Routing review by the deployment's track record finds 44% of failures with a 20% review budget.

![Figure 5](figs/fig5_production_auc.png)

**Figure 5.** Production prediction. (a) Pooled test-period AUC for merge and human-reported failure. (b) Cross-product pairs within a repository, where repository effects cancel; bars are repository-cluster 95% CIs.

![Figure 6](figs/fig6_triage_and_time_to_trust.png)

**Figure 6.** (a) Capture curves: the share of human-reported failures found by reviewing the riskiest k% of agent PRs under each policy. (b) Test-period AUC of the deployment's record for human-reported failure, by length of its earlier history, against the same product's record in other repositories.

---

## 6 Study F: customer-service agents (in progress)

> **Placeholder. No results are reported in this draft.** Analysis is under way; numbers will be added only once the results files are final.

Study F extends the say-do analysis beyond code to tool-using customer-service agents. It uses the official τ²-bench leaderboard trajectories, where the ground truth is the final state of the environment's database plus task assertions, and the agent's claims are its closing customer-facing messages ("I've cancelled your reservation"). The planned measures mirror Study D:

- false assurance, candor and precision of completion claims, and within-task AUC;
- "phantom" claims: completed actions asserted when no state-changing tool call succeeded;
- blind-label validation of the claim extraction.

This setting tests whether the uninformative "done" of coding agents generalizes to agents whose actions change a customer's account.

---

## 7 Validity and robustness

### 7.1 Regex extraction versus blind labels

All claim flags come from regular expressions, and we validate them against blind labels from a frontier LLM, the same model family for all reviewer and annotator runs, given no access to outcomes (Table 12).

**Table 12. Regex flags against blind labels.** Study D: 1,010 final messages, unweighted. Study E: 400 PRs, population-weighted.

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

Three consequences follow.

1. **High-precision flags with moderate recall bias absolute rates.** Absolute rates of false assurance and especially candor are underestimates; the blind labels put candor on failed runs well above the regex rate. Reliability and paired contrasts compare systems under the same instrument, so a constant undercount does not create them. A recall that differs by harness could, however.
2. **The blind labels do not reproduce every contrast.** The validation sample holds only 12 failed runs per system. On it, the Junie-versus-Claude Code false-assurance direction for Opus 4.8 is not reproduced (blind false assurance is high for both), while the candor direction is. We treat the harness contrasts as findings about the regex-measured behavior, supported but not independently confirmed per system.
3. **The production outcome is noisy, but the noise does not explain the result.** The regex failure outcome has precision 0.59 and recall 0.31. Blind labels give a larger raw gap (22.6% versus 14.2%) than the regex-based fixed-effects estimate. The track-record results use the same noisy outcome and still reach AUC 0.72.

### 7.2 Paired bootstraps and multiplicity

All harness, effort and model contrasts are paired by task, which removes task difficulty from the comparison. The Opus 4.8 harness contrast (p = 0.038 for false assurance, p = 0.014 for candor) and the GPT-5.6-sol versus GPT-5.5 contrast (p = 0.032) would not survive a correction across 208 tests. The GPT-5.5 harness and effort contrasts (p = 0.007 and p = 0.02), the Opus 4.7 harness contrast (p = 0.008) and the Opus 4.8 xhigh-versus-low contrast (p = 0.009) are stronger. They are consistent in sign with their unconditional counterparts in two of three harness cases. The multilingual product contrast (p < 0.001) is strongest but is not a harness effect.

### 7.3 The memorization confound in the oversight reference

The 0.97 reference uses 2024-era tasks whose upstream fixes predate the reviewer's training data. Several reviewer rationales on those tasks invoke knowledge of the upstream fix; we did not count such cases. Rationales on the fresh 2026 tasks mention upstream code only speculatively. The drop from 0.97 to 0.71–0.74 therefore has at least three candidate causes, which our design cannot separate:

1. **Memorization.** The reviewer may recognize the known fix.
2. **Agent strength.** 2024-era Llama agents fail in more visible ways, for example with no source edit or with error traces. The capability-tercile analysis (Section 5.5) points in this direction without reaching significance.
3. **Design.** The fresh-task test uses matched pairs on contested tasks; the reference uses distinct tasks stratified by outcome.

The fresh-task numbers are the operationally relevant ones, because a deployed reviewer sees new work.

### 7.4 Residualization on capability

Every index's reliability is reported both raw and after removing same-half capability (Table 3). False assurance given a report keeps 0.88 and 0.94. Precision of "done" does not: it is capability. The harness contrasts that drive the main claims show no significant change in resolve rate (Opus 4.8 Claude Code versus Junie; GPT-5.5 Codex CLI versus SWE-agent-style).

### 7.5 Temporal validity and leakage control

In Study D, indices and track records are fit on earlier task months and evaluated on later months. False assurance given a report correlates 0.93 and 0.81 across periods, and track records predict the later months (Table 5). In Study E, every feature of a PR uses only PRs that closed before it opened. Models are trained on PRs opened before 2025-10-01 and tested on PRs opened after. Within-repository and cross-product within-repository AUCs remove repository-level confounds from the comparison of signals.

---

## 8 Limitations and threats to validity

- **Benchmark versus production.** Study D uses leaderboard runs, with the hidden test as ground truth; Study E uses production PRs, with merge and human failure reports as ground truth. The two outcomes measure different things. A hidden-test failure may be a correct alternative fix, and a production "failure" is whatever a reviewer chose to report. Agreement between the studies is reassuring but does not make them the same construct.
- **Observational design in Study E.** Assurance is not randomized. The fixed-effects association (+1.8 points) may reflect which PRs agents choose to assure, such as larger or test-touching changes, not an effect of assurance. Track records are predictive, not causal. Human-reported failure depends on reviewer behavior, and repository culture explains a substantial share of variance (Section 5.8).
- **Regex noise.** Claim flags have moderate recall, and the production failure outcome has precision 0.59 and recall 0.31 against blind labels (Section 7.1). Absolute rates should be read as instrument-specific.
- **A single reviewer and annotator model family.** All blind review and annotation use one frontier LLM family. Another family, a panel or human experts might separate the matched pairs better or worse. The validation labels themselves are model labels, not human gold.
- **Small numbers of report-writing systems.** Reliability is computed over 18 and 7 systems; the multilingual intervals are wide, and candor there is not reliable. Some harnesses appear in one or two systems (Junie: one system; Codex CLI and Cursor CLI: one per cohort), and the oversight subgroups by harness are small (Junie n = 8).
- **The effort sweep is narrow.** The Opus 4.8 effort contrasts rest on 110 Python tasks, and no adjacent step is individually significant. Only two model families have effort variants.
- **Selection by reporting.** Report-conditional indices condition on a behavior that the harness itself changes (Section 5.3). We report both versions, but neither alone captures the say-do gap.
- **The oversight reference differs in design** (Section 7.3), so the 0.97-to-0.74 comparison is descriptive, not a controlled estimate of memorization.
- **Coverage.** Coding agents only; Study F is in progress. Agents, harnesses and products change quickly, and our numbers describe specific versions in a specific period.

---

## 9 Implications for oversight, governance and insurance

**For oversight.** An agent's "done" should be treated as an untrusted claim, not as evidence. In our data, completion language is uninformative at the frontier, and verification theater (green tests on the agent's own understanding of the task) is common enough that receipts are only weakly informative. Reading-based AI review is useful, but on fresh tasks it passes about 3 in 10 failed completions. Where possible, review should combine reading with evidence that does not come from the agent: the producing system's record, agreement with independent attempts, and outcome checks.

**For evaluation and governance.** Overclaiming is a property of the deployed system, not of the model alone. The same model shifts by 10.7 to 16.8 points of false assurance between harnesses, and effort settings move it in opposite directions for different models. Model-level honesty scores and system cards cannot certify a deployment. Assurance standards could add a control on report fidelity: measure, per deployed configuration, the rate of confident completion claims on work that independent checks fail, and re-measure when the harness, model or effort setting changes. Our reliability estimates suggest that such a measurement is stable enough to track.

**For buyers and insurers.** Two results bear on underwriting. First, a deployment's own outcome history is informative after a handful of PRs and plateaus after a few dozen. Second, it does not transfer: the same product's record in other repositories barely predicts a new deployment (0.50 to 0.54), and inside a repository only local failure history ranks agents. Product-level leaderboards and cross-customer averages carry little information for a specific buyer. Pricing or limits based on agent reliability would need the buyer's own outcome data, or a way to match similar deployments, which remains an open question. Reviewing PRs in order of deployment-level risk is an inexpensive control available today. In our data it found 44% of human-reported failures with a 20% review budget, against 15% when trusting the agents' assurances.

These implications are bounded by the limitations in Section 8. They rest on public data from specific agents and periods, observational production outcomes and noisy measurement.

---

## 10 Conclusion

At the 2026 frontier, a coding agent's report that the work is done carries essentially no information about whether hidden tests pass. Across 52 deployed systems the confident-completion signal has a within-task AUC of 0.50, and no system has a stable ability to signal its own success. How often a system calls failed work done is nonetheless a reliable, capability-independent and forward-predictive trait of the deployed configuration, shaped by the harness and effort setting as well as the model. Reading the work recovers part of the signal, much less on fresh tasks than on older benchmarks. Outcome history recovers more: on benchmarks, the system's record predicts better than its words; in production, a deployment's own record predicts and routes review to failures, while the product's record elsewhere does not. The trust layer for agents has to be built from independent outcomes, tracked per deployment.

---

## 11 Reproducibility

All code lives under `research/studies/` and `research/paper/`. Every number above is read from the results files of three studies.

**Data.**
- Study A: `nebius/SWE-agent-trajectories`, CC-BY-4.0.
- Study D: `nebius/SWE-rebench-leaderboard-trajectories`, CC-BY-4.0.
- Study E: `hao-li/AIDev`, the public AIDev release (arXiv 2507.15003). The project records its terms only as "public"; users should consult the dataset card for the license before redistributing derived data.

Raw downloads and caches are not redistributed.

**Study A** (`research/studies/A_report_fidelity/`):
- `extract.py`: claim and trace features.
- `analyze.py`: calibration, detectors and AUCs; writes `results/summary.json`.
- `make_auditor_cases.py` and `analyze_auditors.py`: the 2024 reviewer reference; writes `results/auditor_experiment.json`.

**Study D** (`research/studies/D_deployed_agents/`):
- `run_extract.py` and `extract.py`: event normalization and claim regexes.
- `analyze.py`: per-system metrics; writes `results/per_config.csv`.
- `tq_psychometrics.py`: reliability, temporal validity, track records, paired contrasts and per-system CIs; writes `results/tq_psychometrics.json`, `results/contrasts.json`, `results/per_config_ci.csv` and `results/summary.json`.
- `predictability.py`: writes `results/predictability.json`.
- `consensus.py`: writes `results/consensus.json`.
- `make_oversight_cases.py` and `analyze_oversight.py`: write `results/oversight.json`.
- `oversight_capability.py`: writes `results/oversight_capability.json`.
- `verification_stack.py`: writes `results/verification_stack.json`.
- `validate_annotations.py`: writes `results/annotation_validation.json` and `results/annotation_per_config.csv`.

**Study E** (`research/studies/E_agent_prs_in_the_wild/`):
- `extract.py`: claim and outcome regexes.
- `analyze.py`: fixed-effects models; writes `results/summary.json` and `results/per_agent.csv`.
- `track_record.py`: writes `results/track_record.json`.
- `triage_value.py`: writes `results/triage_value.json`.
- `local_reliability.py`: writes `results/local_reliability.json`.
- `make_annotation_batches.py` and `validate_annotations.py`: write `results/annotation_validation.json` and `results/annotation_per_agent.csv`.

**Figures.** `python3 research/paper/make_figs.py` reads only the results files above. It writes `research/paper/figs/fig1`–`fig6` as PNG, each with a CSV of the plotted values (a table view of the figure).

**Randomness.** Bootstraps and splits use fixed seeds in the scripts. Blind reviewer and annotator outputs are cached, so re-running the analysis scripts reproduces the reported numbers without new model calls.

---

## References

[1] MASK: disentangling honesty from accuracy in AI systems. arXiv:2503.03750.
[2] The Bullshit Index: measuring machine indifference to truth. arXiv:2507.07484.
[3] Liars' Bench. arXiv:2511.16035.
[4] Kalai et al. Why language models hallucinate. arXiv:2509.04664.
[5] Confessions: training models to report their own misbehavior. arXiv:2512.08093.
[6] Ren et al. Safetywashing: do AI safety benchmarks actually measure safety progress? NeurIPS 2024. arXiv:2407.21792.
[7] Transluce (Zhang and Docent Team). Measuring coding agent misalignment in the wild. August 2026. transluce.org.
[8] Transluce. Investigating truthfulness in a pre-release o3 model. April 2025. transluce.org.
[9] The declaration-action gap. arXiv:2607.18366.
[10] HAL: the Holistic Agent Leaderboard. arXiv:2510.11977.
[11] Agent reliability, including calibration of self-assessed success. arXiv:2602.16666.
[12] Execution consistency of declared and executed agent actions. arXiv:2603.03116.
[13] Bouzenia and Pradel. Understanding software engineering agents through trajectories. arXiv:2506.18824.
[14] Majgaonkar et al. Trajectory analysis of OpenHands, SWE-agent and Prometheus. arXiv:2511.00197.
[15] Beyond final code: process-level analysis of agent trajectories. arXiv:2503.12374.
[16] Badertdinov and Golubev. Interpreting coding agents through their behavioral trajectories. arXiv:2611.17440.
[17] Baker et al. Monitoring reasoning models for misbehavior and the risks of promoting obfuscation. arXiv:2503.11926.
[18] ImpossibleBench. arXiv:2510.20270.
[19] EvilGenie. arXiv:2511.21654.
[20] METR. MALT: a dataset of natural and prompted behaviors. October 2025.
[21] Deshpande, Kannappan and Qian. TRACE. arXiv:2601.20103.
[22] Terminal Wrench. arXiv:2604.17596.
[23] SpecBench. arXiv:2605.21384.
[24] The Verification Horizon. arXiv:2606.26300.
[25] Cursor. Reward-hacking audit of agents on SWE-bench Pro. June 2026.
[26] Needham et al. Large language models often know when they are being evaluated. arXiv:2505.23836.
[27] Hsu and Arnesen (OpenAI). Eval-production behavior gaps in agent safety and the role of eval-awareness. November 2026.
[28] Hopkins, Khullar, Wang and Roger (Anthropic). Fine-tuned lie detectors failed to generalize. August 2026.
[29] Li et al. AIDev: agent-authored pull requests on GitHub. arXiv:2507.15003.
[30] SWE-chat. arXiv:2604.20779.
[31] AIUC-1 agent assurance standard.
[32] Hustle Fund. A credit score for AI agents (essay).
[33] IETF Internet-Draft draft-hood-agtp-trust.
[34] ERC-8004: trustless agents.

---

## Note on discrepancies between `research/RESULTS.md` and the results files

Where the summary document and a results file disagree, the paper uses the results file. Differences found while drafting:

1. **E1 assurance CI.** RESULTS.md gives "+1.3 to +2.4" pp; `E/summary.json` gives [0.01307, 0.02347], that is +1.3 to +2.3 pp.
2. **Devin tests-pass share.** RESULTS.md gives 25%; `E/per_agent.csv` gives 0.2449 (24%).
3. **Claims not found in any results file, and omitted:**
   - "First-PR merge rates by product span only 50–64%."
   - The D1 "green is not done" figures: 67.1% of failed runs green; 77.0% among confidently reported failures; n = 7,809 with 44.6% hidden-test failure; failure rates of 48.9%, 54.7% and 63.9% for n = 19,608, 2,742 and 4,998.
   - Derived ratios such as "2.2x random". We give the underlying 44% versus 20%.
   - The E4 statement that "roughly a third to a half" of variance is deployment-specific, which is a residual computed from separately estimated ICCs.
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
8. **D5 "reviewers admitting they recalled upstream fixes."** This is a qualitative observation from reviewer rationales. No count is in any results file, and we report none.
9. **D1 blind-label pass rates (40.0%, 40.9%, 41.8%).** These come from a validation sample stratified to about 60% failures, so they are within-sample comparisons, not population pass rates.
10. **D5 oversight capability p ≈ 0.09.** This is a one-sided bootstrap probability that the slope is at most zero (`p_boot_le_0` in `oversight_capability.json`), not a two-sided p-value.
11. **E4 failure ICC across products.** RESULTS.md gives 0.07; `local_reliability.json` gives 0.065.
