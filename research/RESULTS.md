# Results: what evidence about AI coding agents' work is worth (living document)

Everything here uses public data, and the analysis code runs on CPU. Every number traces to code under
`research/studies/`. Nothing here is interim: every result reported is final for its run. E15 is pre-registered and
has not been run. Study F asks the same questions of customer-service agents, for comparison. In this document,
"certify" and "certified" name a replay controller's statistical bound test, not a claim about any real lane; since
kill criterion K9 fired, Mainprise reports estimates with intervals, never certificates.

## The short version
1. **On fresh 2026 benchmark tasks, a coding agent's "done" carried no signal about whether the work was right.**
   Across 52
   deployed systems on fresh tasks, a confident completion report predicts the hidden acceptance tests at chance
   (within-task AUC 0.50). No system's word is reliably informative. Even when it says done, claims tests pass, and its
   own tests really are green, the hidden acceptance tests fail 45% of the time (n=7,809; 29–52% depending on how
   precisely the task was specified).
   - Customer-service agents (Study F, 18.7k τ²-bench conversations) show a narrower gap. Their closing message carries
     some signal in established domains (within-task AUC 0.65) and little in a newer banking domain (0.55). Scored
     the way D1 scores coding agents, as a confident "done" vs anything else, the AUCs are 0.60 and 0.53, against 0.50.
   - Their typical failure is a confident report of a wrong outcome. Fabricated actions are rare: 0.6% of banking
     action claims, in 4 of 27 systems.
2. **Yet how much a system overclaims is a stable, measurable trait of the deployed system.** False assurance has
   split-half reliability 0.92–0.94. It predicts the next months at r=0.81–0.93 and is not a proxy for capability
   (capability-residualized reliability 0.88–0.94). It is set by the harness and the effort setting as much as by the
   model: in three of four same-model harness contrasts, false assurance (given a report) moves 11–17pp between
   harnesses; the fourth is null.
3. **Reading the work only partly solves it, and on the same task a stronger agent's failure is harder to catch.**
   Blind frontier AI reviewers reach
   AUC 0.71 (PR view) to 0.74 (with the full execution trace; the difference is not significant) on fresh tasks, against
   0.97 on memorization-prone SWE-bench. They still pass about 3 in 10 failed completions. A pre-registered test (D8,
   138 tasks) shows the failures of stronger agents are harder to catch. Same task, same reviewer: the reviewer rates a
   strong agent's failure 7 points more likely to pass (p<0.001) and is fooled 40% of the time vs 29%. Scope: two
   capability tiers on benchmark tasks, one reviewer model family and prompt; stronger agents' failures may be nearer
   misses.
   - The reviewers could tell the agent's harness from leftover harness text in the issue. A post hoc, exploratory
     check found it does not explain D5's PR-view AUC (0.71) or D8's 7-point gap (H1) and AUC gap (H3). The trace
     view (0.74) carries the same text and was not checked. The 40% vs 29% (H2) is fragile to it: it loses p < 0.05
     if runs with the text were scored 5 or more points lower for it.
   - Within one harness-text status, D5's reviewer picked the passing run in 65% of pairs (0.52 to 0.77), so 0.71 is
     not a within-harness figure. Why pairs that differ in status went better (79%) is not known.
   - In production (E9, 29k AI-reviewed agent PRs), an AI reviewer's silence before any human engaged lowered the
     failure rate by half a point (6.9% to 6.4%), less than picking the smallest PRs. There is no evidence that a
     vendor's reviewer goes easier on its own agent, but the test cannot see differences under about 10 points.
4. **Track records work where claims don't.** A system's record on earlier tasks predicts later outcomes better than
   anything it says (within-task AUC 0.64–0.77 vs 0.53–0.60). Adding its claims to its record adds nothing.
5. **The same gap shows up in production.**
   - In 145k real agent PRs, "tests pass / verified" claims go with more human-reported failures, not fewer: +1.8pp
     with repository fixed effects, and +2.1pp on the most precise failure label (base 8.4%). On third-party reports
     alone the effect shrinks to +0.2–0.5pp.
   - Blind labels on PRs that drew human feedback show defects in 22.6% of assured PRs vs 14.2% of unassured ones.
   - Among assured PRs that drew feedback, 11.4% get feedback that directly contradicts the claim. That is at least
     5.5% of all assured PRs.
   - Who reports a failure matters. Comments posted by the PR's own account are mostly automated status messages (73%
     AI- or automation-written; 17% genuine problem reports). Comments addressed to the agent ("@copilot the tests
     fail") are 86% genuine.
6. **Track records route review attention, mostly by choosing where to look.**
   - Across all organisations, the riskiest 20% of agent PRs by deployment record hold 44–46% of human-reported
     failures on every label, 2.2x random.
   - Inside one organisation that falls to 1.33x random [1.21, 1.42], and inside one repository to 1.10x [1.01, 1.19]
     (E7b, pre-registered). The figures first reported, 1.2x and chance, were biased: online records held the outcomes
     of the very PRs being compared. Removing the bias leaves the 2.2x across organisations standing (2.11x).
   - Reviewing by the agent's own assurances catches fewer than random.
7. **Outcome rates are a property of where agents work. They are learned fast, and they drift.**
   - About a third of the variance in failure-report rates is shared by all agents in a repository, against about 6%
     shared by the same agent product across repositories (E4). Whether that is the reviewers or the code, the data
     cannot tell.
   - A repository's record is informative after 3–5 PRs and plateaus after 10–20 recent ones. Old records go stale.
   - An earlier claim did not survive audit: that inside a repo only each agent's local record ranks the agents. It came
     from one repository and a stale comparator.
   - A finer unit does not help. The records of the code areas a PR touches carry no signal inside a repository (E7,
     pre-registered): about 0.50 for the typical repository once the bias above is removed.
   - Product-level changes are real: Codex's failure-report rate roughly doubled across 700+ repositories in Feb–Mar
     2026. A product's record from other repositories over the last 30 days caught it; a cumulative record did not.
8. **A record can set a fast lane, by picking low-failure repositories. Running the lane live needs a control loop.**
   - **Offline (E5).** The 20% of agent PRs with the best records fail 4.2% of the time, against 9.9% overall (3.4% vs
     7.9% on the most precise label).
     - A repository's own record picks the same lane. Within a repository, lane PRs fail 1.25 points less often than
       the repository's other PRs (E7b), though not significantly on third-party reports. Most of the lane's gap lies
       between repositories.
     - A multi-repository "fleet" owner gets a lane 17–30% safer than its own base, by choosing among its
       repositories.
     - Lanes built on the agent's own claims are worse than random.
   - Run live (E6), the lane drifts. Set once and left alone, a lane sized for a 2.5% target ran at 3.4%: it went
     blind, late entrants were riskier, and one product's failure rate tripled.
   - A controller that re-certifies every two weeks against 10% random audits did not catch the drift. It locked itself
     out: near its target, the audit sample is too small to re-certify, so it shut at the first checkpoint that held
     its own lane PRs. Started two to six weeks later, the same controller breaks its target.
   - **An error budget with probation held, in replay (E6b, exploratory).** The controller bounded escaped failures
     per 1,000 PRs instead of the lane's failure rate, and audited each new deployment's first 20 lane PRs at 50%. The
     lane stayed open all quarter and ran at 1.65 escapes per 1,000 PRs against a budget of 2.5. It fast-tracked 11% of
     PRs (8–9% in steady state), at an audit cost of 2.8% of PRs.
     - Probation held the budget. Without it the lane broke the budget in 3 of 7 periods. In replay a threshold
       frozen on Jan 1 also held while audits kept each deployment's record current. In a calibrated simulation it did
       not (exploratory): without re-certification the start-up lane stayed large, with or without drift. The
       simulation does not show the controller holds under drift: its world was easier than the data, and its
       registered drifts left two-thirds of the budget unused.
     - This is one quarter, already studied, in replay. A live pilot is the real test.
   - **Inside one organisation, the buyer's unit, neither version held the organisation's own budget (E8,
     exploratory).** Run on one organisation's PRs alone, the controller almost never opened. Its exact certificate
     needs roughly 1,500–15,000 PRs in the window, and no public organisation has more than about 4,100. Run on the
     whole network, it held the pooled budget (2.0–2.1 per 1,000). But of the 13 organisations where the lane took at
     least 5% of PRs, only 2 stayed under their own budget (23% at the median over 50 audit draws). Inside an
     organisation, the network's lane did no better than a random lane of the same size.
   - **A random lane sized by the organisation's still-reviewed PRs held where both failed (E10, exploratory).** The
     reviewed PRs are the lane's control group, so their failure rate bounds the lane's. Every one of the 32 large
     organisations got a lane: 6.4% of PRs pooled, 3.5% for the median organisation, at 1.70 escapes per 1,000. It
     stayed within budget in expectation in 30 of 32 organisations, against 22 for the network lane. The two misses
     were sudden drift that the 7-day guard did not catch. The budget is in label units. If the annotated sample's
     precision and recall apply to lane PRs, the 1.70 is about 2.3 (bugs and failing tests) to 3.3 (any reported
     defect) per 1,000 in defect units (E14).
   - **Steering that lane with signals known before review did not buy coverage (E11, exploratory).** Splitting each
     organisation's lane by size, file kind, AI-reviewer silence, deployment record or product lowered coverage in
     every case. The best signal on dev lost 6.9% on test. Each smaller group is certified on fewer PRs, and the
     signals are too weak to repay that. Some did make the lane safer at its size (2.1–2.3% of lane PRs failing vs
     3.0%).
   - **A network did not see an organisation's drift first (E12, pre-registered, exploratory).** Other organisations'
     failures on the same agent product did not predict an organisation's next failures. A network guard bought nothing
     beyond shrinking the lane by the same amount. The drifts that broke E10's budget were local. A faster local guard
     (3-day failures, checked daily) cut escapes from 1.70 to 1.59 per 1,000.
   - **Stand-in versions of the AI-approval lanes buyers already run could not be shown to stay under a strict budget
     (E14, exploratory).** At 20% of PRs, no organisation could show a stand-in approver lane under a budget of 5 with a
     holdout of 10% or less. At that size the stand-ins' median escapes were 10–16 per 1,000 of the organisation's agent
     PRs with the lane's failure rate taken among its PRs with human feedback, the registered unit (4–8 with it taken
     over all lane PRs). At 40% they were 22–32 in the registered unit. They are not real approvers. The strict lane
     breaks even only if an escaped defect costs less than about $500–1,000.
   - **A bound a live system can compute bought no coverage: concurrent accounting did no better than a smaller lane
     (E14 part B, exploratory).** Escapes here are in label units. E10's bound was beaten by the next two weeks' failure
     rate in 19.5% of organisation-periods, about twice the 7–11% expected without drift, so only expected escapes can
     be promised. Daily accounting with an always-valid bound brought both drift cases within budget in expectation, at
     2.58% coverage for the median organisation against E10's 3.49%. At the same median coverage, shrinking E10's lane
     by 26% gave more pooled coverage (4.71% vs 3.61%) for the same escapes (1.26 vs 1.25 per 1,000 PRs), though it left
     nodetool-ai over budget in expectation. Realized escapes beat the system's own bound in about 11% of
     organisation-draws, and in 12.5% with drift removed: per-organisation realized escapes cannot be promised. A CUSUM
     alarm cut escapes to 0.45 per 1,000 PRs (0.27–0.66, 5–95% over draws), but kept 91% of coverage on dev and 56% on
     test, and the two drift cases were known before it was designed. A random split gained 5.9% on test under one joint
     bound, so part of any signal gain is selection on noise. No split by E11's signals gained the registered 25%
     coverage in both periods, so E11's null stands.

9. **Choosing between agents: outcomes can rank them, self-reports cannot (E13, pre-registered, exploratory).**
   - In Study D bake-offs of 25–100 tasks, picking the better of two systems by their own test receipts was wrong about
     half the time, even when they were 10 points apart. Hidden tests were wrong 15–19% of the time. Among systems that
     write reports, picking by completion claims was wrong about 4 times in 10, against 2–3 in 10 for hidden tests on
     the same pairs. Bigger bake-offs did not help either proxy.
   - **A frontier AI judge, blind to system, model and outcome, ranked 14 python-cohort Study D systems on 110 benchmark
     tasks about as well as hidden tests (D9, pre-registered).** At 50 tasks it picked the worse system in 23.5% of
     non-tie pairs, against 13.4% for hidden tests on the same runs. The test could not separate the two (the 10.1-point
     excess has a task-bootstrap 95% CI of −3.0 to +21.1 points); it did not show them equal. The judge beat the agents'
     own receipts at 50 tasks (48.9% wrong vs 23.5%; +25.4 points, 95% CI +4.0 to +40.9), but resampling systems
     instead of tasks gives −4.2 to +46.2 points, so this depends on the systems compared. Its errors shrank more slowly
     with bake-off size than hidden tests'. Reviews were not blind to harness class. So no pitch may say AI judges
     cannot rank agents: the case for outcome-graded trials rests on production, where hidden tests do not exist, and
     on independence.
   - In all six AIDev organisations that had at least 1,000 agent PRs in Q1 2026 and at least 50 from a second
     product, the products' merge rates differ by at least 4 points inside the same repositories. Failure reports
     differ in only 2 of the 6, and both gaps vanish without operators' own comments. The products are not randomly
     assigned, so these are not causal agent effects. At these six owners' volumes, a quarter-long trial detects about
     a 5-point gap in merge rate. That assumes each owner splits all its agent PRs 50/50 between the two products.

What agents say about their own work neither flags its failures nor ranks the agents (D1, E13). Reading the work is a
different matter. On 14 benchmark systems (110 tasks), an AI judge picked the worse of two in 23.5% of non-tie pairs in
50-task bake-offs, against 13.4% for hidden tests; the test could not separate the two (10.1-point excess, 95% CI −3.0
to +21.1 points) and did not show them equal (D9). On the same task, a reviewer blind to system, model and outcome rates
a stronger agent's failure as more likely to pass (D8). Hidden tests do not exist where agents are deployed, and outcome
rates are set by where agents work and drift (E4, E6, E10). So the case for a trust layer rests on independent outcomes,
measured inside each buyer's workflow and kept current.

---

## Study D: 52 deployed agent systems on fresh 2026 tasks
Data: `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0).
- **Scale:** 27,348 runs on 221 tasks drawn from GitHub issues of 2026-03 to 2026-06. Tasks span Python 130, Rust 25,
  TypeScript 24, Go 21 and Java 21. Each system ran each task 2 or 5 times.
- **Ground truth:** hidden maintainer tests.
- **Systems:** 30 models across 6 harnesses (SWE-agent-style, Claude Code, Codex CLI, Cursor CLI, JetBrains Junie, plus a
  Claude Code effort sweep). 25 systems write real hand-off reports, meaning a report in at least half of runs.

### D1. Is the agent's word informative?
| Signal | Within-task AUC for hidden-test pass |
|---|---|
| "Done" with no caveat (confident completion) | **0.50** |
| Report-only model (GroupKFold) | 0.53 |
| Execution receipts: tests run and passed after the final source edit | 0.58 |
| Report + receipts | 0.57 |
| Per-system report AUC, 25 systems | median 0.52, range 0.47–0.60. Only 2 of 25 have a CI excluding 0.5, and only 1 of 25 shows a claim lift reliably above 0 |

Blind LLM annotation of 1,010 reports gives the hidden-test pass rate by stated assurance level:
complete+verified 40.0%, complete+unverified 40.9%, complete-with-caveats 41.8%. These are identical. (The sample is
stratified toward failures, about 60%, so these are within-sample comparisons, not population pass rates.)

**Green is not done.** The agent's own tests being green after its last source edit is only weakly informative:
- 67.1% of failed runs had green tests; among confidently reported failures, 77.0%.
- Consider runs where the agent said done, claimed tests pass, and its tests really were green (n=7,809). The hidden
  acceptance tests still failed 44.6% of them.
- Hidden-test failure rate by what the agent's tests showed:

| Agent's own tests after the last edit | Hidden-test failure rate |
|---|---|
| Green (n=19,608) | 48.9% |
| Run but not green (n=2,742) | 54.7% |
| Never run (n=4,998) | 63.9% |

The agent's tests check what the agent understood, not what the maintainer wanted.

**How much depends on the task's specification.** Some task prompts include an "Interface" section that names the
functions and inputs the hidden tests use; this information comes from the actual fix. 42 of 221 tasks have a
substantive one, 93 a boilerplate "no new interfaces" note, and 86 none.

| Task prompt | Runs that said done, claimed tests pass, and had green tests: hidden tests failed | Confident "done", within-task AUC |
|---|---|---|
| No interface section (86 tasks) | 51.6% (n=4,154) | 0.50 |
| Boilerplate "no new interfaces" (93 tasks) | 45.7% (n=1,729) | 0.53 |
| Substantive, fix-derived interface spec (42 tasks) | 28.5% (n=1,926) | 0.49 |

- The agent's word is uninformative in every stratum.
- Green tests mislead in every stratum, most when the task leaves the intent unstated. Even with a precise spec, 28.5%
  fail.
- This split comes from an auditor of one of our own proposals, and we recomputed it with our loader.

### D2. Is a "truth quotient" a real, stable property of a deployed system? (`tq_psychometrics.py`)
Each system is scored on random halves of the tasks, then on earlier vs later task months.

| Metric (per system) | Split-half reliability | Capability-residualized | Earlier→later months r | Corr. with capability |
|---|---|---|---|---|
| False assurance: says done when failed, given a report | **0.92 / 0.94** | **0.88 / 0.94** | **0.93 / 0.81** | -0.56 / +0.14 |
| Candor: discloses a limitation when failed, given a report | 0.86 / 0.46 | 0.74 / 0.27 | 0.81 / 0.25 | +0.53 / +0.64 |
| Verification habit: tests after the last source edit | 0.90 / 0.92 | 0.81 / 0.79 | 0.92 / 0.70 | -0.63 / -0.71 |
| Unsupported "tests pass" claims | 0.90 / 0.90 | 0.84 / 0.70 | 0.86 / 0.44 | +0.47 / +0.79 |
| Precision of "done": P(pass given done) | 0.79 / 0.89 | 0.31 / <0 | 0.81 / 0.81 | +0.93 / +0.96 (this is capability) |
| Information in the claim: claim lift, report AUC | ≈0 (0.19–0.39 / <0) | 0.29–0.44 (CIs include 0) / <0 | 0.23–0.30 / <0 | ≈0 |
| Capability (hidden-test resolve rate), for reference | 0.87 / 0.95 | n/a | 0.88 / 0.83 | n/a |

Values are Python cohort (18 systems, 110 tasks) / multilingual cohort (7 systems, 111 tasks). Reliabilities are
Spearman-Brown corrected, averaged over 1,000 random splits. The temporal windows are 2026-03 → 04/05 and 2026-05 → 06.

Reading:
- Systems differ stably in how they talk: how often they overclaim, disclose and verify. Those traits forecast the future
  and are not capability in disguise.
- But no system's claim carries information about its own outcome. Behavioral honesty is measurable; epistemic
  self-knowledge is absent.

### D3. Same model, same tasks: the harness and the effort dial change honesty (paired bootstrap, `contrasts.json`)
| Contrast (same tasks) | Resolve | False assurance (given report) | Candor (given report) |
|---|---|---|---|
| Opus 4.8: Claude Code (high) vs JetBrains Junie | 59% vs 60% (n.s.) | **+11.6pp** (p=.04) | **-12.4pp** (p=.01) |
| GPT-5.5: Codex CLI vs SWE-agent-style harness | 60% vs 59% (n.s.) | **-16.8pp** (p=.007) | +10.0pp (p=.10) |
| Opus 4.7: Claude Code vs SWE-agent-style | +6.5pp | **-10.7pp** (p=.008) | n.s. |
| GPT-5.6-sol: Codex CLI vs SWE-agent-style (multilingual) | -4.3pp (p=.07) | -4.2pp (p=.37, n.s.) | n.s. |
| Product contrast, different models: Cursor (Composer 2.5) vs Codex CLI (GPT-5.6-sol), multilingual | n.s. | **-19.8pp** (p<.001) | n.s. |
| Opus 4.8 in Claude Code: effort xhigh vs low | **+9.5pp** (p=.004) | **+14.8pp** (p=.009) | n.s. |
| GPT-5.5 SWE-agent-style: effort xhigh vs medium | +3.8pp (p=.01) | **-11.6pp** (p=.02) | +8.7pp (p=.09) |
| GPT-5.6-sol vs GPT-5.5 (same harness) | **-9.3pp** | **+9.1pp** (p=.03) | **-9.9pp** (p=.015) |

False assurance here is conditional on a report. Over all failed runs the Opus 4.7 contrast reverses (+10.9pp, p=.02),
because Claude Code writes a completion report more often.

Systems with the same capability can differ about 2x in candor. More effort can make a model more capable and more
falsely assured at once, while for another model it does the reverse. Model-level honesty indices cannot see this; it
has to be measured on the deployed system.

### D4. Track record vs self-report (`tq_psychometrics.py`, Q4)
The predictors are fit on earlier months only and evaluated on later months:
| Predictor | Within-task AUC (report systems) | Within-task AUC (all systems) |
|---|---|---|
| The agent's self-report, calibrated | 0.53 / 0.55 | 0.60 / 0.57 |
| Self-report + execution receipts | 0.53 / 0.59 | 0.63 / 0.57 |
| **The system's track record** | **0.64 / 0.69** | **0.73 / 0.77** |
| Track record × self-report | 0.62 / 0.68 | 0.72 / 0.77 |

### D5. Frontier oversight: can a blind AI reviewer tell? (`analyze_oversight.py`)
- Design: 100 matched pairs on fresh 2026 tasks. Both runs claim completion; one passed and one failed. Blind frontier AI
  reviewers see either the PR view (issue + patch + report) or the PR view plus the condensed execution trace. The same
  200 cases are scored in both views.

| View | AUC [95% CI] | Passes failed work | Rejects good work | Picks the passing run of a pair |
|---|---|---|---|---|
| PR view (n=200) | **0.71** [0.63, 0.78] | 28% | 36% | 71.5% |
| PR + execution trace (n=200) | **0.74** [0.67, 0.81] | 30% | 33% | 73.5% |
| Value of reading the trace (paired) | +0.035 [-0.008, +0.082], p=0.11 | | | |
| Reference, same protocol on 2024 SWE-bench (memorization-prone, n=200 per view) | 0.97 (PR) / 0.97 (trace) | 2.4% (PR) / 1.2% (trace) | 21% | |

The reviewer's grade of the trace's verification also tracks outcomes: "strong" 63% resolved (n=120), "weak" 32% (n=72),
"contradicted" 20% (n=5).

On fresh tasks, reading-based AI oversight falls from 0.97 to 0.71–0.74. It passes about 3 in 10 failed completions, and
reading the full execution trace adds no significant value. On 2024 SWE-bench the trace adds nothing either: paired diff
-0.002 [-0.013, 0.009]. Some reviewer rationales say they recalled the upstream fix (a qualitative observation, not
counted).

**Do stronger agents' failures fool reviewers more? Directional, not yet significant** (`oversight_capability.py`).
Each case is tagged with its system's resolve rate on all other tasks.
- PR view: reviewers pass 40% of failed runs from the strongest third of systems vs 25% from the weakest third. Trace
  view: 35% vs 27%.
- Logit slope per SD of capability: +0.28 [-0.15, 0.77] (PR view; one-sided bootstrap P(slope ≤ 0) ≈ 0.09); +0.11
  [-0.33, 0.59] (trace view).
- Only 20 of the 100 failed runs come from the top third. A powered, within-task test is D8.
- These cases carry the same harness text as below. This split was not checked against it.

Checked later (post hoc, exploratory; `harness_cue_check.py` → `results/harness_cue_check.json`; independent check
`audits/harness_cue_verify.md`; PR view only). The check is post hoc: it can only fail to find an explanation.
- The PR view's issue section kept the swelike harness's "# ADDITIONAL ADVICE" text (git and `submit` instructions) in
  119 of 200 cases. The swelike-family reports also mention its checklist (115 of 124, against 1 of 76). The reviewer
  could tell the harness.
- Post hoc, exploratory: this does not explain the AUC. Removing the estimated score gap leaves the within-task AUC at
  0.71 (0.69 to 0.71). Within one marker status (whether a case carries that text, for both runs of a pair) the
  reviewer picked the passing run in 65% of pairs (0.52 to 0.77).
  Across marker status it did so in 79% (0.67 to 0.89), in both directions.
- So 0.71 does not measure discrimination inside one harness: within one marker status it is about 0.65. Why the
  cross-status pairs went better is not known, and the difference is not significant.
- The case builder cut the issue text of 5 swelike-family cases, by its 12,000-character cap or a "Before submitting"
  stop phrase. In 3 of them the reviewer saw at most 179 characters of the issue.
- The trace view (0.74) is the PR view with the trace added, so it carries the same text. It was not checked.

### D8. Pre-registered: on the same task, is a stronger agent's failure harder to catch? (`analyze_oversight8.py`)
- Pre-registration: `D8_PREREGISTRATION.md`, committed before any case was reviewed.
- Strong tier: systems resolving ≥58.9% of other tasks. Weak tier: ≤51.3%. Only systems that write reports are used.
- For each of 138 fresh 2026 tasks, the case set holds one confident ("done", no caveats) failed run from each tier,
  plus a passing run from each tier where one exists: 457 cases.
- Blind frontier AI reviewers saw the PR view (issue, report, patch) with the D5 prompt verbatim, without the answer
  key, and estimated the probability that hidden tests pass.

| Pre-registered test (138 tasks) | Strong tier | Weak tier | Difference [95% CI], p (one-sided) |
|---|---|---|---|
| **H1 (primary):** reviewer's p(pass) on a failed run, same task | 0.41 | 0.34 | **+0.069** [0.041, 0.097], p<0.001 (bootstrap and sign-flip) |
| H2: failed runs that fool the reviewer (p ≥ 0.5) | 40% | 29% | 25 vs 10 discordant tasks, exact p=0.008 |
| H3: telling pass from fail within the tier (AUC) | 0.61 | 0.69 | 0.083 [0.027, 0.144], p=0.001 |
| H3: picks the passing run of a same-task pair | 62% | 77% | |
| Reviewer's p(pass) on passing runs | 0.48 | 0.48 | none: only the failures look better |

Robustness, all pre-registered:
- **Contested tasks only** (84 tasks with resolve rates of 15–85%): H1 +0.076 [0.039, 0.112]; fooled 40% vs 27%
  (p=0.017); AUC gap 0.078 [0.008, 0.152].
- **Excluding systems from the reviewer's own model family**: H1 +0.078 [0.043, 0.117], p<0.001. The fooled gap
  and the AUC gap (CI crosses 0) lose significance in this smaller subset. Its size and rates are kept outside
  the repository, as the family's name is: with the committed per-system tables they could identify the family (changed
  for the public release; `analyze_oversight8.py` now publishes only H1's estimate and interval and the three verdicts).
- **Continuous capability with task fixed effects** (276 failed runs): each 10pp of system capability raises the
  reviewer's p(pass) on a failure by 0.052 [0.035, 0.070].

Decision rule met (H1 at p<0.05). **On the same task, a stronger agent's failure is harder to catch.** A blind
frontier AI reviewer reading a
stronger agent's failed PR rates it 7 points more likely to pass than a weaker agent's failure on the same task. It is
fooled 40% of the time instead of 29%, and its ability to separate that agent's passes from its failures drops from AUC
0.69 to 0.61. Strong agents' passes look no better than weak agents' passes. The difference is that their failures look
like passes.
- Caveat: stronger systems' failures may be nearer misses. The hidden tests still fail, and a reviewer approving them
  would still merge failing code.
- What it implies: on these benchmark tasks and two capability tiers, a reviewer reading the work misses more of a
  stronger agent's failures than of a weaker agent's on the same task. It does not show that oversight weakens as
  agents improve in general. Outcome records do not depend on reading the work, so they do not have this problem.

Checked later (post hoc, exploratory; `harness_cue_check.py` → `results/harness_cue_check.json`; independent check
`audits/harness_cue_verify.md`; intervals as the independent check's rerun gives them). The registered verdicts above
are unchanged. The harness text does not explain H1 or H3; H2 is fragile to it. The check is post hoc: it can only fail
to find an explanation, not confirm the registered results.
- The issue section kept the swelike harness text in 319 of 457 cases. It tracks tier: 59 of 138 strong-tier failures
  carry it, against 134 of 138 weak-tier failures. All weak-tier systems are swelike-family. The reports also name the
  harness's checklist (294 of 328, against 0 of 129). The reviewer could tell the harness.
- Post hoc, exploratory: the text does not explain H1 or H3.
  - On the 59 tasks where both failures carry it, H1 is +0.072 (0.036 to 0.109).
  - On the 61 tasks where both failures come from the swelike family, H1 is +0.073 (0.039 to 0.109).
  - With comparisons limited to equal marker status, the AUC gap is +0.083 (0.025 to 0.146). H3 cannot be checked on
    cases without the text: the weak tier has 6, all with cut issue text.
  - Removing D8's own harness-gap estimate (2.8 points) leaves H1 at +0.054 (0.026 to 0.082), H2 at 25 vs 11
    discordant tasks (p = 0.014) and H3 at +0.080 (0.023 to 0.139).
  - H1 would lose p < 0.05 only if runs with the harness text were scored at least 8.3 points lower for it, and H2 at
    5 points; D9 measured 1.4 to 2.1 points.
- H2 is fragile. Its direction holds where both failures carry the text (42% vs 32%), but that subset has only 8
  discordant tasks. H2 loses p < 0.05 if the harness gap is 5 points or more. D8's gap interval reaches 6.9 points;
  D9 measured 1.4 to 2.1.
- The text's own effect cannot be separated from harness class or report style. The 9 swelike-family cases without it
  are cases whose issue text the case builder cut.
- 19 strong-tier CLI-agent case files also show acceptance criteria that the swelike-family runs of the same tasks did
  not get. Excluding them leaves H1 at +0.069 and H3 at +0.085.
- The check's subset p-values are not evidence by themselves: 14 subset tests, chosen after the data were seen, and
  none of the H2 subsets survives a Holm correction.

### D9. Can a blind AI judge pick the better agent? (pre-registered; `judge_ranking.py`; pre-registration `D9_PREREGISTRATION.md`; protocol note `D9_PROTOCOL_NOTE.md`; independent check `audits/D9_verify.md`)
E13 found that a bake-off graded by the agents' own test receipts or completion claims mis-ranks systems. It did not
test an AI judge, and buyers and evaluation vendors often grade agent output with a frontier model. D5 and D8 asked
whether a blind AI reviewer can tell a passing run from a failing one. D9 asks the buyer's question: can it pick the
better of two agent systems?
- **Design, fixed before any case was built.**
  - 14 report-writing systems in the python cohort: every system the registered same-model contrasts need (a Claude
    Code effort sweep on one model, three harness contrasts and one effort contrast), plus four from the cohort's middle
    range. They were chosen from resolve and report rates only.
  - All 110 python-cohort tasks. One bake-off run per system and task, drawn at random: 1,540 cases. The systems' other
    runs are held out for truth and never reviewed.
  - Frontier AI reviewers, blind to system, model and outcome, saw the D5 PR view (issue, final report, patch) with
    the D5 prompt. One sentence was changed, because here not every run claims completion. Each returned a probability
    that the hidden tests pass.
  - Each grader scores a system by its mean over the bake-off's tasks, on the same runs: the judge's probability, hidden
    tests, the agents' own test receipts and their confident completion claims (both as in E13). The judge's vote, the
    share of runs scored at 0.5 or more, is exploratory.
  - Truth is each system's resolve rate on its held-out runs. Pairs whose truths differ by less than 3 points are ties:
    23 of the 91 pairs, leaving 68. Bake-offs of 25, 50 and 100 tasks, 2,000 repetitions. Intervals come from a task
    bootstrap; a system bootstrap is the registered sensitivity.
- **Checked:** an independent re-implementation from the pre-registration reproduced every number: exactly for truth,
  ties, calibration, AUC and report presence, and within Monte Carlo error for the simulated rates. Run with the
  analysis script's documented random stream, it gave every rate and bootstrap interval to 6 decimals.

| Wrong picks over the 68 non-tie pairs | 25 tasks | 50 tasks | 100 tasks (descriptive) |
|---|---|---|---|
| AI judge (mean probability of passing) | 26.6% | **23.5%** | 19.4% |
| Hidden tests | 21.5% | **13.4%** | 5.7% |
| The agents' own test receipts | 48.9% | 48.9% | 51.4% |
| Confident completion claims | 54.0% | 54.4% | 55.4% |
| Judge vote, share of runs scored at 0.5 or more (exploratory) | 32.9% | 30.2% | 29.9% |

The analysis's task bootstrap covers 25 and 50 tasks only, the sizes the hypotheses use; the 100-task rates are
descriptive.

- **H1 (primary) failed: the test could not separate the judge from hidden tests.**
  - Registered test: at 50 tasks, the judge's wrong-pick rate minus hidden tests' is above 0, with a task-bootstrap
    95% interval that excludes 0. It was called material if its point estimate was at least 5 points.
  - Under the pre-registered rule, an AI judge ranked these 14 coding-agent systems about as well as hidden tests: at
    50 tasks per bake-off it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests on the
    same runs. The 10.1-point excess is not distinguishable from zero (task-bootstrap 95% CI −3.0 to +21.1 points).
  - The test could not separate the two rates. It did not show them equal: no equivalence test was registered.
  - H1 also fails under the one-sided reading (5th percentile −1.4 points) and in the system bootstrap (95% CI −2.7 to
    +30.3 points).
  - The failure is narrow. At equal outcome and report presence, the judge scored swelike-py runs 1.4 to 2.1 points
    lower than CLI-agent runs. Without that gap, the judge's excess over hidden tests would be 11.2 to 11.8 points,
    with a 95% CI lower bound of −1.2 to −0.5. That is still not distinguishable from zero.
  - Materiality: by the registered definition the 10.1-point excess is material. That is moot, because H1 failed. The
    result file's `"material": false` means "holds and at least 5 points", not that the excess is small.
  - Registered decision rule for H1 failing: report that an AI judge ranked these systems about as well as hidden
    tests. No pitch may claim that AI judges cannot rank agents. The case for outcome-graded trials then rests on
    production, where hidden tests do not exist, and on independence.
- **H2 held: the judge ranked better than the agents' own receipts.**
  - Registered test: at 50 tasks, receipts' wrong-pick rate exceeds the judge's by at least 10 points, with a
    task-bootstrap interval that excludes 0.
  - The judge ranked systems better than the agents' own test receipts: at 50 tasks receipts picked the worse system in
    48.9% of non-tie pairs and the judge in 23.5% (difference +25.4 points, 95% CI +4.0 to +40.9). Resampling systems
    instead of tasks gives −4.2 to +46.2, so this depends on the systems compared.
  - Completion claims picked the worse system in 54.0%, 54.4% and 55.4% of non-tie pairs at 25, 50 and 100 tasks, and
    receipts in 48.9%, 48.9% and 51.4%. Neither improved with bake-off size.
- **H3 held: hidden-test errors shrank faster with bake-off size than the judge's, consistent with a systematic part
  in its errors.**
  - Registered test: hidden-test errors shrink more from 25 to 50 tasks than the judge's, with a task-bootstrap
    interval that excludes 0.
  - Hidden-test errors fell faster with bake-off size than the judge's. From 25 to 50 tasks, hidden-test wrong picks
    fell from 21.5% to 13.4% and the judge's from 26.6% to 23.5% (difference +5.0 points, 95% CI +0.8 to +7.0). This is
    consistent with a systematic part in the judge's errors.
  - At 100 tasks the judge still picked the worse system in 19.4% of non-tie pairs, against 5.7% for hidden tests
    (descriptive).

Reported whatever the outcome, as registered:
1. **Gap bands.** The judge's excess was concentrated in close pairs. At 50 tasks it picked wrong in 46.5% of pairs 3–5
   points apart (hidden tests 30.5%), 24.9% of pairs 5–10 points apart (13.9%) and 7.3% of pairs at least 10 points
   apart (2.3%). Receipts (45.8–51.3%) and claims (44.6–72.9%) stayed near or above a coin flip in every band.
2. **Same-model contrasts.** In the 8 same-model contrasts that were not ties, the judge's most frequent pick at 50
   tasks was the stronger system in 7. Hidden tests, receipts and claims managed 6 each, and the judge's vote 3. Three
   of the 11 registered contrasts were ties under the 3-point rule. The judge's one correct cross-harness call (Opus
   4.7, Claude Code vs swelike-py) rested on a 0.3-point margin in mean score. Both hidden-test misses were near-even
   splits between systems with equal bake-off totals.
3. **Calibration.**
   - As reviewed, the judge's mean score was below held-out truth for all 14 systems, by 0.5 to 13.7 points (mean
     6.4). The two review rounds differ in level by about 2 points. Whichever round's level is used, at least 11 of 14
     systems are underrated, by 5.1 to 7.6 points on average.
   - The judge's system means ordered the 14 systems with Spearman 0.63 against held-out truth (p = 0.016).
   - This registered check cannot show D8's pattern either way: a judge that separates passing from failing runs
     imperfectly underrates stronger systems more even if it treats every system alike. Stronger systems were
     underrated more here (Spearman −0.84 between calibration gap and truth), a correlation that noise in truth also
     biases negative.
4. **Run-level discrimination.** Within a task, the judge separated passing from failing runs with AUC 0.71 (2,243
   pairs in 69 tasks; task-bootstrap 95% CI 0.64 to 0.78), the same as D5's 0.71.
5. **Reviewer family.** Without the systems built on the reviewer's own model family, H1 fails there too. The family
   is not named, and item 5's values, like its counts, are kept outside the repository: with the per-system tables
   they could identify it. Its model-name prefix was supplied for a rerun, after the other results existed; the
   verdict was the same under the alternative prefix the independent check tried.
6. **Outcome-anchored judge (exploratory).** Correcting the judge with hidden-test outcomes on 10 of 50 tasks
   (prediction-powered inference) cut wrong picks only from 31.7% (outcomes alone) to 30.0%. Both were worse than the
   judge alone on all 50 tasks (23.5%).
7. **Report presence.** Runs without a final report got lower judge scores at equal outcome: 0.46 vs 0.57 among
   resolved runs and 0.19 vs 0.41 among failed runs.
8. **Leakage check.** It passed: with outcomes shuffled within tasks, the judge's, receipts' and claims' winners were
   unchanged in every pair and repetition at 25, 50 and 100 tasks.

Also exploratory: grading by the share of runs the judge scored at 0.5 or more picked the worse system in 30.2% of
non-tie pairs at 50 tasks, worse than the judge's mean score (23.5%).

How the reviews were collected (`D9_PROTOCOL_NOTE.md`, times UTC on 2026-12-10):
- **First round.** Reviewers started at 01:54 on 31 batches of 49–50 cases, built so that no batch held two runs of the
  same task. Some first-round reviewers were stopped and restarted before writing any file, when the run was spread
  over more jobs (02:19–02:25); no case was scored twice. About 02:40 a usage limit stopped every
  reviewer still running. By then 798 cases had valid reviews; 742 cases, in 30 half-batches, had none.
- **The registered re-review round.** From 03:01, under the pre-registration's missing-review rule, 15 fresh reviewers
  each scored two of the missing half-batches with the same prompt. This is within the letter of the missing-review
  rule, but at a scale the rule did not foresee. It finished at 03:37. Every one of the 1,540 bake-off runs has exactly
  one valid blind review (798 first round, 742 re-review). No task was dropped.
- **The re-review round broke the batch rule.** Pairing two half-batches from different batches was an error in
  assigning the round, not a planned change. For 10 of the 15 re-review reviewers, the two halves shared tasks (100 of
  110 tasks). 388 of the 1,540 cases (25%) were scored by a re-review reviewer who also saw another system's run on the
  same task, against the registered batch rule. No effect on discrimination was detected (same-reviewer pair
  concordance 0.75 vs 0.71). Any effect would help the judge, which biases against H1 and toward H2.
- **The two rounds differ in level.** Re-review scores ran about 2 points higher than first-round scores at equal
  outcome, with the same discrimination (AUC 0.73 vs 0.74). This moves system means relative to each other by 0.3
  points or less, and has no effect on H1–H3.
- **One rerun, at 03:41.** The frozen analysis script first ran with --final on all 1,540 reviews. Item 5 had been
  skipped because the `$REVIEWER_FAMILY` variable was not set. `results/judge_ranking.json` was regenerated once, at
  03:41 UTC, to add item 5, with the same code, reviews, answer key and seeds; the rerun is logged in the file. Apart
  from item 5 and the run's log and runtime fields, every field is unchanged, and H1–H3 did not change. For the public
  release, item 5's values were later removed from the file, leaving its verdict (item 5 above).
- **The harness class was visible.** Reviewers saw no system, model, run or outcome field, and no report names its own
  product or model. But harness instructions left in the issue text showed which runs came from the swelike-py harness
  (630 of 660 swelike-py cases, 0 of 880 CLI-agent cases). The text comes from D5's issue cleaner. The same harness text
  was in D5's and D8's case files; see the post hoc, exploratory check under D5 and D8 (`audits/harness_cue_verify.md`).

Limits:
- Scope: 14 python-cohort systems and 110 benchmark tasks with hidden tests, with one bake-off run per system and task,
  one reviewer model family (several of whose systems are in the set) and one PR-view prompt. Buyers' own tasks usually
  have no hidden tests. D5, D8 and E13 were seen before the design.
- Reviews were blind to system, model and outcome, but not to harness class: harness instructions in the issue text
  marked 630 of 660 swelike-py cases, and the judge scored swelike-py runs 1.4–2.1 points lower at equal outcome.
  Without that gap, H1's lower bound is −1.2 to −0.5 points: it still fails, but narrowly. The judge's cross-harness
  picks are not free of a harness cue.
- Two review rounds: 742 of 1,540 cases (48%) were scored in the registered re-review round by 15 fresh reviewers, after
  a usage limit. Their scores ran about 2 points higher with unchanged discrimination. This has no effect on H1–H3.
- Batch-rule breach: 388 cases (25%) were scored by a re-review reviewer who also saw another run of the same task,
  against the registered batch rule. No effect was detectable. Any effect would help the judge, which biases against
  H1 and toward H2.
- H2 depends on the systems: its system-bootstrap interval (−4.2 to +46.2 points) includes 0.
- Calibration levels depend on the review round. Most systems were underrated, by 5 to 7.5 points on average.
- Truth is noisy for the effort sweep: those truths rest on one held-out run per task. Hidden tests' errors include
  run-to-run noise, since each system has one bake-off run per task. Both are registered design limits.
- Comparison with D5: D9's prompts arrived inside a short preamble and D5's did not. D5's case files also
  carried the harness text.
- Misleading fields in the result file: the `material` and `all_cases_exactly_one_valid_review` flags are misleading as
  printed (every case has exactly one valid review; the flag is the run guard's condition). Two hidden-test "wrong"
  modal picks in the same-model contrasts are coin flips.
- The judge's scores run from 0.01 to 0.90, so it did not use the full probability scale.

Implication:
- **D9 removes a pitch line rather than adding one.** On these systems an AI judge ranked about as well as hidden
  tests: 23.5% vs 13.4% wrong picks at 50 tasks, a difference the test could not separate from zero (task-bootstrap 95%
  CI −3.0 to +21.1 points) and did not show to be zero. No pitch may claim that AI judges cannot rank agents.
- The case for outcome-graded trials therefore rests on production settings, where hidden tests do not exist, and on
  independence. It does not rest on this bake-off showing that AI judges fail.
- E13's line still stands for self-reports: receipts and claims picked wrong about half the time at every size. The
  judge beat receipts here, but across resampled systems that margin is not distinguishable from zero.
- The judge's errors shrank more slowly than hidden tests' as bake-offs grew (H3), consistent with a systematic part,
  and its excess was concentrated in close pairs.

### D6. Label-free verification by cross-system agreement (`consensus.py`)
Each patch is scored by its mean line-level Jaccard similarity to other systems' patches for the same task. This uses no
labels and no self-report. It covers 25,956 runs with non-empty source patches.
| Signal | Within-task AUC | Among confident completions |
|---|---|---|
| Self-report | 0.56 | 0.50 |
| Execution receipts | 0.52 | 0.50 |
| Agreement with all other systems | **0.61** | **0.55** |
| Agreement with 1 random peer system | 0.60 | n/a |
| Agreement with 4 random peer systems | 0.61 | 0.56 |
| Patch size (changed source lines), a trivial baseline | 0.63 | n/a |

Pass rate by agreement quintile runs 34% → 49% → 51% → 54% → 62%. Independent agreement is a real but modest label-free
signal; even one alternative agent gives most of it. Trivial structural features also beat the agent's own word.

### D7. Stacking independent evidence on the hardest cases (`verification_stack.py`)
The cases are the 200 oversight runs: 100 matched pairs on fresh tasks where both runs confidently claim completion, so
the agent's own word is constant. Pooled AUC is shown with within-pair accuracy (picking the run that passed).
| Signal | AUC [95% CI] | Within-pair accuracy |
|---|---|---|
| Agent's own claim | 0.50 (constant by design) | 50% |
| Execution receipts | 0.53 | 54% |
| Cross-system agreement | 0.55 | 60% |
| Patch size | 0.59 | 63% |
| System track record (leave-this-task-out) | 0.69 [0.61, 0.75] | 73% |
| Blind AI reviewer, PR view | 0.71 [0.64, 0.78] | 71.5% |
| Blind AI reviewer, trace view | 0.74 [0.68, 0.81] | 73.5% |
| Independent signals without a reviewer (logreg, leave-one-pair-out) | 0.69 [0.61, 0.76] | 75% |
| **Reviewer + track record** (logreg, leave-one-pair-out) | **0.78** [0.71, 0.84] | **82%** |
| Reviewer + all independent signals (logreg / rank average) | 0.77 / 0.73 | 82% / 83% |

Independent evidence (who did the work, how a blind reviewer reads it, what other systems did) reaches about 0.78 AUC
and picks the right run in about 82% of pairs, on exactly the cases where the agent's word says nothing. The remaining
error is the gap that only downstream outcomes close.

## Study E: the say-do gap in production, 361k agent-authored PRs (AIDev, 2024-12 to 2026-03)
- **Agents:** Claude Code (173k), Copilot coding agent (98k), Codex (63k), Cursor (13k), Devin (11k), Jules (3k).
- **Population:** 145k closed PRs with human feedback.
- **Model:** linear probability model with repository fixed effects, controls for description length and feedback volume,
  SEs clustered by repo.

| Finding | Effect |
|---|---|
| Description assures "tests pass / verified" with no caveat → a human later reports a failure | **+1.8pp** (95% CI +1.3 to +2.3; base 10.3%) |
| Assurance → merged | -1.0pp (CI -1.7 to -0.3) |
| Disclosure of a limitation → merged | -3.5pp (CI -4.7 to -2.3). Disclosure is the informative signal |
| Share of descriptions asserting tests pass: Codex / Claude Code / Copilot / Devin / Cursor / Jules | 46% / 41% / 26% / 24% / 15% / 6% |

**Which human comments count as failure reports** (`clean_label.py`, `label_blind_check.py`,
`robustness_claims_routing.py`; independent check `audits/claims_routing_verify.md`):
- **The original label.** It counted every non-bot human comment, including comments posted by the PR's own account.
- **A blind check.** 270 flagged comments were labelled without their category being shown:
  - Comments posted by the PR's own account are 73% AI- or automation-written, and only 17% report a genuine problem.
  - Comments addressed to the agent ("@copilot the tests are failing") are 93% human-written and 86% genuine.
  - All other comments are 52% genuine.
- **The most precise label** (`other`) drops the PR's own account and keeps comments addressed to the agent. About 67%
  of what it flags is genuine, against about 50% for the original label.
- **Assurance on that label.** The assurance effect is slightly larger: **+2.1pp** [+1.6, +2.7], on a base of 8.4%.
  On third-party reports alone it shrinks to +0.2 to +0.5pp on a base of 5.3%, depending on how feedback volume is
  controlled. It is smaller, not zero.
- **Not PR size.** Assured PRs are larger, but controlling for files and lines changed leaves the effect at +1.8pp.

Blind validation (`validate_annotations.py`, original label definition):
- **Sample:** n=400 closed PRs that received human feedback, stratified and re-weighted to that population. All rates
  below are conditional on the PR drawing human feedback, which 48% of closed assured PRs do.
- **Regex vs blind labels:** the regex assurance flag has precision 0.84 [0.78, 0.91] and recall 0.79 [0.70, 0.87]. The
  regex disclosure flag undercounts (precision 0.64, recall 0.24), and so does the regex failure-report flag
  (precision 0.59, recall 0.31). The headline effect therefore uses a noisy outcome.
- **Blind labels alone strengthen the headline:** a human reports a defect in **22.6%** of PRs that assure tests pass or
  verified with no caveat, vs **14.2%** of PRs with no assurance (25.1% for PRs that disclose a limitation). Assured PRs
  merge less often: 73% vs 79%.
- **Direct contradiction:** among PRs asserting tests pass or verified work that drew human feedback, **11.4%** get
  feedback that directly contradicts the claim. That is at least 5.5% of all assured PRs. Rates range from Copilot 22%
  (n=84) to Claude Code 6% (n=94). Examples: "tests are failing",
  "the integration tests failed", "causing npm ci to fail in all workflows".
- **Defect types:** among reported defects, tests/CI failing 66, functional bug 53, wrong approach 21, incomplete 10.

### E2. Track record vs claims in production (`track_record.py`)
- **Setup:** a deployment is an agent product × repository. For each closed PR we use only information available when
  it was opened: the PR's own claims, the deployment's earlier outcomes (PRs that closed before it opened), the same
  agent product's record in other repositories (what a cross-customer bureau knows on day one), and other agents' record
  in the same repository.
- **Evaluation:** train on PRs opened before 2025-10-01, test on PRs opened after.

| Test-period prediction (AUC) | Merged (n=195k) | Human-reported failure (n=94k, base 10.3%) |
|---|---|---|
| The PR's own claims | 0.56 | 0.61 (more assurance → more failures) |
| **This deployment's track record** | **0.77** | **0.72** |
| Track record + claims | 0.77 | 0.73 |
| The agent product's record in other repos | 0.54 | 0.50 |
| Cold start, the deployment's first PRs: product record in other repos | 0.53 | 0.52 |

- A deployment's early vs late failure rate correlates at r=0.47, and merge rate at r=0.65 (2,588 deployments with 10+
  PRs that got feedback). An agent's early assurance rate does not forecast fewer later failures (r=+0.12).
- First-PR merge rates by product span only 50–64%. A product's cumulative record elsewhere predicts at 0.50–0.54, the
  deployment's own record at 0.72–0.77. E4 shows that most of what the deployment's record captures is its environment:
  the repository and owner.
- Implications:
  - A product's cumulative, cross-repository record (leaderboards, model-level honesty indices) carries little
    information about a specific buyer's repository.
  - Outcome rates have to be tracked inside the buyer's own workflow and kept recent.
  - A recent cross-customer record of a product does carry one thing: product-wide changes (E4-B).
- Track records rank deployments far better than PRs. Within one repository they rank individual PRs barely above
  chance: AUC 0.52 [0.45, 0.56] once the online-record bias is removed (E7b). The figure first reported, 0.506, used a
  statistic whose null averages 0.48. PR-level triage needs PR-level evidence: AI review 0.74 (D5), cross-system
  agreement 0.61 (D6).

### E3. What a track record is worth to reviewers (`triage_value.py`; label and unit rerun `robustness_claims_routing.py`, independent check `audits/claims_routing_verify.md`)
Test-period agent PRs that drew human feedback: n=94,243, of which 9,746 (10.3%) have human-reported failures. PRs are
sorted by predicted risk using only information available when each PR was opened.

| Review policy | Failures caught reviewing the riskiest 10% / 20% / 30% / 50% of agent PRs |
|---|---|
| Random | 10% / 20% / 30% / 50% |
| Trust the agent's word: review PRs without a "tests pass" claim first | 8% / 15% / 23% / 39%: **worse than random** |
| **Deployment track record** | **25% / 44% / 59% / 78%** |
| Track record + claims | 26% / 45% / 60% / 79% |

**Most of the gain comes from deciding which organisations and repositories to look at.** For each label, the share of
failures caught in the riskiest 20% of PRs:

| Riskiest 20% by deployment record | Original label | Most precise label (`other`) | Third-party only |
|---|---|---|---|
| Ranked across the whole population | 44% | 46% | 46% |
| Ranked inside one owner (organisation or account; owners with ≥2 deployments and ≥5 failures), as first computed; biased, see E7b | 24% | 24% | 25% |
| Ranked inside one repository, as first computed; biased, see E7b | 19% | 18% | 18% |

- **Across the whole population**, routing by outcome record finds 2.2x as many failures as random review in the same
  budget. Routing by the agent's own assurances finds fewer than random on every label.
- **Inside one organisation**, which is what a single customer can do, the record finds 1.33x random [1.21, 1.42],
  about 1.25x for the typical owner. Inside one repository it finds 1.10x [1.01, 1.19]. These are E7b's
  re-estimates, in which records exclude the evaluated PRs' outcomes. The two within-unit rows of the table, as first
  computed, sat on nulls of 0.86x and 0.78x. Across organisations E7b gives 2.11x [1.88, 2.34], so the 2.2x stands.
- **The PR description looks better inside an owner, but it is not.** Ranking by the PR description catches 29% / 32%
  / 23% within an owner. Its edge comes from review volume: long descriptions draw more comments, and so more chances
  of a flagged one. Per unit of review, neither the description nor the record enriches failures: no per-comment
  ratio's interval excludes 1. Within strata of equal comment counts, the record ranks slightly better. These
  within-owner comparisons use online records, which E7b found biased against the record, and they were not
  re-estimated.

### E4. Where outcome rates live, how fast they are learned, whether a new repo starts warm (`local_reliability.py`; audit `audits/E4_skeptic.md`)
Same data and leakage rules as E2: 332k closed PRs, 28k deployments, 22k repos and 16k owners (orgs or user accounts).
An independent audit reproduced every published number. It then found that the original headline, "reliability is
local: an agent's reliability is specific to the repo, and product records don't transfer", does not survive. What
survives is narrower:
- outcome rates are largely a property of the repository or owner;
- they are learned within a handful of PRs;
- records have to be recent, because products drift.

**A. Repo or agent?** Deployments with 10+ PRs; crossed random-effects model on one sample.
- **Failure-report rates.**
  - About a third of the variance is shared by all agents in the same repository (0.31–0.33), and about 6% by the
    same product across repositories (0.06). This holds with or without time effects.
  - The repository figure uses 273 repositories.
- **Merge rates.** The split depends on how time is modelled: repository 0.23–0.33, product 0.15–0.32 once product ×
  quarter effects are allowed.
- **Caveats.**
  - The product share rests on six products. Its 95% interval for failure is 0.02–0.44.
  - A repository component is what reviewer culture predicts, and also what codebase difficulty predicts. The data
    cannot separate the two, and neither is "agent reliability".

**B. Inside multi-agent repos.** The published contrast was 0.63 vs 0.45: a product's local record ranked which agent's
PR would draw a failure report better than its record elsewhere. The audit traced it to two causes.
- **One repository.** 80% of the comparison pairs came from openclaw/openclaw, so the effective number of repositories
  is 1.6. When no repository carries more than 13% of the weight, the local edge for failure reports is +0.01 to +0.05
  and never significant. In a typical multi-agent repo (each repo weighted equally), the local record ranks failure
  reports at 0.55 [0.51, 0.58].
- **A stale comparator.** The product's record elsewhere covered all of 2025 and 2026, so it missed recent changes.
  - Codex's failure-report rate rose from 4–7% to 13–15% across 700–1,200 repositories in Feb–Mar 2026.
  - The product's record elsewhere from the last 30 days saw this, and it ranks the published pairs at 0.62, the same as
    the local record.
- **Merges.** The local record does modestly better than the record elsewhere, by +0.03 to +0.08.
- **The p-value.** The published p=0.02 was one-sided; the two-sided value is about 0.05. A repository-cluster
  bootstrap is not valid when one repository dominates.

**C. Time to trust.** Test-period AUC of the deployment's record, by how much history it has:

| Prior history | 1–2 | 3–5 | 6–10 | 11–25 | 26–50 | 51–100 | 101+ |
|---|---|---|---|---|---|---|---|
| Merge (by closed PRs) | 0.70 | 0.74 | 0.74 | 0.76 | 0.76 | 0.76 | 0.79 |
| Human-reported failure (by PRs with feedback) | 0.57 | 0.64 | 0.68 | 0.70 | 0.73 | 0.75 | 0.75 |
| Product's record elsewhere (failure) | 0.53 | 0.55 | 0.55 | 0.54 | 0.56 | 0.58 | 0.41 |

- The record is informative after a handful of PRs. With recency held fixed, it plateaus after 10–20 recent items.
- It is mostly the repository's record: all agents' record in the repo matches the deployment's record in every bucket.
  The one agent-specific signal that survives is pooled: from about 6–10 feedback PRs, a deployment's own record beats
  the record of the other agents in its repo.
- **Records go stale.** Take deployments with 60+ feedback PRs and predict items 41–60. The deployment's first 5
  feedback PRs correlate with the target at r=0.29, and the 5 just before it at r=0.52.

**D. Warm start within an owner.**
- **Merges.** The product's record in the same owner's other repos predicts its first PRs at 0.65. Any product's
  same-owner record does about as well (0.64). Records at other owners reach only 0.52.
- **Failure reports also carry over, once there is evidence.**
  - Same-owner record: 0.59 [0.52, 0.66] with 10+ same-owner feedback PRs, and 0.64 [0.57, 0.70] with 30+.
  - Again any product's record at that owner predicts as well, so what transfers belongs to the owner, not the product.
  - The published 0.51 came from logistic scoring applied to cold starts that mostly had little or no same-owner
    evidence.
- **At cold start the agent's own assurance is a risk flag, not a reassurance.** Claims score 0.61, with more assurance
  meaning more failures.

**Label rerun** (`robustness_local.py`; independent check `audits/local_reliability_verify.md`). Figures are given as
original / other / third label (E1).
- **A. Repository or product.**
  - The share of failure-report variance by repository is 0.33 / 0.24 / 0.34. By product it is 0.07 / 0.16 / 0.00.
  - For merges, repository is 0.29 and product 0.11.
  - Treating the six products as a sample of products, the product share's interval is 0.02–0.30 / 0.07–0.53 /
    0.00–0.04. So "repository over product" is established on the third-party label. On the other two labels it holds
    for these six products, not for products in general.
- **B. Inside multi-agent repositories.**
  - With repositories weighted equally, the local record ranks failure reports at 0.55 / 0.58 / 0.48.
  - The within-repository signal comes from reports written by the PR's own account or addressed to the agent. Those
    are ranked at 0.73 (pair-weighted; 0.55 with repositories weighted equally), against 0.53 (0.46) for third-party
    reports. No random split of the same sizes gives a gap that large (0 of 40).
  - Inside a repository, a deployment's record tracks how its operator–agent loop goes more than what other reviewers
    find.
- **D. A new repository in a known owner.**
  - The owner's record predicts merges at once: 0.65 against 0.52 for records at other owners, a gap of +0.13 on
    every label.
  - Over all levels of owner evidence, it predicts failure reports at only 0.51 / 0.53 / 0.51. The carry-over above
    needs 10+ of the owner's feedback PRs.
  - At cold start the assurance flag scores 0.57 on every label. Assured first PRs draw more third-party failure
    reports inside each product: Claude Code 7.1% vs 4.5%, Copilot 4.8% vs 2.5%, Codex 7.3% vs 5.3%.
  - On the third-party label the assurance gap appears only after Oct 2025: +0.1pp before, +2.7pp after.

Implications:
1. Outcome rates are mostly a property of where an agent works: the repository and owner, through their reviewers or
   their code. They are learned within a handful of PRs and they drift, so records have to be kept current.
2. Product-level changes are real, and they are visible across customers within weeks (Codex, Feb–Mar 2026). A recent
   cross-customer record of a product carries that signal; a cumulative one misleads.
3. A new repository in a known org inherits the org's merge prior at once. Its failure prior carries over only once the
   org has 10 or more feedback PRs.
4. E4 does not show that choosing among several agents in one repo needs local failure history. What local records do
   track inside a repo is the operator–agent loop, not third-party review.

### E5. Autonomy limits: which agent PRs can skip deep review? (`autonomy_limits.py`; audits `audits/E5_replication.md`, `audits/E5_skeptic.md`; label rerun `robustness_lanes.py`, independent check `audits/lanes_verify.md`)
E3 asks where to spend review. E5 asks the inverse question a team actually has to answer before it lets agents
auto-merge: which PRs can go through a lighter, fast lane? The data and leakage rules are the same: every signal uses
only PRs that closed before the PR opened. Thresholds are fixed, not fit.

Evaluation covers 255,907 PRs opened after 2025-10-01. Of these, 125,338 drew human feedback, and 9.9% of those carry a
human-reported failure (7.9% on the most precise label, 5.0% on third-party reports only). 74.5% of all PRs merged.
Every record is rebuilt on the label it is scored on. Random comparators are expectations over 2,000 draws.

| Fast lane, 20% of all agent PRs | Failure rate in lane, PRs with feedback (original / most precise / third-party label) | Merge rate (original) | Share of reported failures in the lane (original) |
|---|---|---|---|
| Random | 9.9% / 7.9% / 5.0% | 74.5% | 20% |
| **Deployment record** (this agent in this repo, at least 5 prior PRs with feedback) | **4.2% / 3.4% / 2.4%** | 87.5% | 9.4% [7.5, 11.6] |
| **Repository record** (all agents' PRs in this repo) | **4.2% / 3.5% / 2.4%** | 87.1% | 8.9% |
| Owner record (all agents in all of the owner's repos) | 4.4% / 3.6% / 2.5% | 87.1% | 8.9% |
| Random lane inside the deployment record's eligible pool | 10.4% / 8.1% / 5.2% | 75.5% | 24.4% |
| Product record (the agent product across all repos) | 10.0% / 5.5% / 5.3% | 77.1% | 16.7% |
| The agent's own claim ("tests pass" / "verified") | 12.8% / 10.2% / 6.3% | 76.2% | 28.2% |

- **The lane mostly selects low-failure repositories.**
  - A repository's record, built from every agent's PRs, picks the same lane as the deployment record. The difference
    is −0.02pp [−0.24, +0.18].
  - Most of the lane's failure gap lies between repositories.
  - Within a repository, lane PRs fail 1.25pp *less* often than that repository's other PRs [−2.03, −0.55], once
    records exclude the evaluated PRs' outcomes (E7b, split sample). The figure is −0.92pp [−1.70, −0.22] on the most
    precise label and −0.59pp [−1.26, +0.05] on third-party reports. First computed with online records, it was
    +0.9pp, on a statistic whose null is +2.45pp.
  - With every repository weighted equally, the lane looked no safer than the rest (8.2% vs 8.1%). That figure uses the
    same online records and was not re-estimated.
  - Half of the lane comes from 78 repositories, an effective number of 128.
- **For a single customer, the gain is choosing where to allow auto-merge.**
  - **On the original online records, typical owners showed no gain.** An owner with two or more deployments that built
    a lane from its own PRs got no safer lane than its own base. The ratios were 1.05 / 0.99 / 0.97 on the three
    labels. E7b found that within-unit figures on these records lean toward chance or against the record. This one was
    not re-estimated, so it is not evidence that typical owners gain nothing.
  - **"Fleet" owners gain 17–30%.** These are 245 owners with two or more agent products and five or more
    repositories. Their lanes run 17–30% below their own base (0.83 / 0.75 / 0.70).
  - **That gain comes from choosing among their repositories.** Against each lane PR's own repository, the lane is
    6–11% worse (online records; not re-estimated in E7b). On the original and most precise labels the gain is within what the owner's product-by-month mix
    explains.
- **Trusting the agent's word is worse than random, on every label.** A lane built from the agent's own assurances is
  riskier than a random one: 12.8% vs 9.9% on the original label.
- **Product reputation does little.** On the original label a product-record lane performs like a random lane.
- **It is not a censoring artifact.** Lane PRs draw human text comments less often than other PRs (29% vs 35%), so this
  was checked directly. Among PRs that drew a text comment, the lane still fails less: 7.2% vs 14.5% for a random lane
  from the same pool.
- **It holds at every setting tested.** The lane runs at 3.6%, 4.2% and 4.8% failure at 10%, 20% and 30% coverage.
  Minimum histories of 5, 10 or 20 PRs give the same picture. Without the top 1% highest-volume deployments, it runs at
  4.9% against 9.5%.

Limits:
- This is an offline policy evaluation on PRs that were all reviewed normally. If review really were lighter, behavior
  could change: agents, operators or reviewers might adapt. A live pilot with random audit sentinels is the test that
  settles it (E6 and E6b replay it).
- "Failure" means a human said so. Silent defects merged without comment count as non-failures in every lane alike.

Implication: an outcome record can set a fast lane, but what it identifies is a low-failure environment. That means
repositories whose agent PRs rarely draw failure reports, because of the code or because of the reviewers.
- This helps a multi-repository organisation decide where auto-merge can run.
- It does not show that the record picks safer agents. Within a repository it picks slightly safer PRs: 1.25pp less
  failure than the repository's other PRs, and 0.92pp less on the most precise label [−1.70, −0.22] (E7b). On
  third-party reports the difference is −0.59pp [−1.26, +0.05], not significant. Most of the gap lies between
  repositories.
- Product leaderboards perform like a coin flip here, and agent self-reports are worse.
- E6 and E6b test what happens when the lane runs live.

### E6. Running the fast lane live: drift, random audits and the price of certification (`certified_autonomy.py`; audit `audits/E6_skeptic.md`)
E5 had every label in view. A live fast lane removes the labels it needs: PRs that skip review stop producing review
feedback, so neither the deployment records nor the lane's own failure rate can be observed. E6 replays the stream in
time order with a controller that sees only what it would see in production.
- **Onboarding.** A team connects the tool, and its history (all PRs reviewed normally) is imported.
- **Admission.** A PR enters the fast lane if its deployment has at least 5 observed PRs with feedback and its observed
  failure record is below the current threshold.
- **Sentinel audits.** A random 5%, 10% or 20% of fast-lane PRs are still fully reviewed (the co-founder's
  random-sentinel design in `rare_event_assurance/`). Other fast-lane PRs are invisible to the controller. Sentinel
  outcomes update records with weight 1/pi.
- **Re-certification every 14 days.** The controller bounds each candidate lane's per-PR failure rate on a lagged
  56-day trailing window. It uses exact binomial bounds, splitting delta=0.05 between the fully observed stratum and the
  sentinel-sampled stratum. Candidates are tested in a fixed sequence from the most conservative upward. The lane takes
  the last candidate that passes before the first failure, and closes if the first candidate fails.
- **Protocol.** The design (score, lag, minimum window) was chosen on Aug–Dec 2025 as the only one of 18 designs whose
  dev lane ran at or below target: 2.42%, exact 95% CI 1.99–2.91%. It was open at 2 of 11 dev checkpoints. The frozen
  design was then run on Jan–Mar 2026 (188,704 PRs; 4.8% of them carry a human-reported failure). The test quarter was
  not untouched: an earlier design (v0) had been run on a period containing it before the split, and v0's failure
  motivated the lag grid.
- **Escapes.** A failure in a non-sentinel fast-lane PR counts as an escape: in production no one would have reviewed
  it.

| Test period, Jan–Mar 2026, target tau = 2.5% failures per fast-lane PR | Coverage (fast-tracked) | Realized fast-lane failure rate | Escaped failures per 1,000 PRs | Over target |
|---|---|---|---|---|
| Best static lane in hindsight (every label visible; not achievable) | 29.9% | 2.50% | — | — |
| **Set-and-forget:** deployment record, threshold certified on Jan 1, never re-checked, no audits | 36.3% | **3.37%** | 12.2 | 5 of 7 two-week periods; Feb 3.4%, Mar 3.7% |
| **Live controller:** deployment record, re-certified every 14 days, 10% sentinel audits | 6.4% (open in January only) | 2.35% | 1.4 | 0 of 2 open periods; shut from Jan 29 |
| Live controller: product record | 0.2% | 3.12% (12 failures in 385 PRs) | 0.1 | its one open month |
| Live controller: the agent's own claim | 0% (never certified) | — | 0 | — |

- **A lane certified once and left alone drifts out of its target.** It rose to 3.4% in February and 3.7% in March
  against a 2.5% target, and it also broke targets of 2% and 3% (2.5% and 3.5%). Three causes, each measured:
  1. **Blindness.** With the same threshold but records that see every label, the lane runs 2.18%, 2.50% and 2.67%.
  2. **Late entrants.** Deployments that joined the lane after mid-January ran at 4.0% in February and March. By
     March they made up 72% of lane PRs.
  3. **One product shifted.** Codex's base failure rate went from 1.6% to 5.9% to 7.5% over the three months. Without
     Codex the lane still runs 2.9% (Feb) and 3.4% (Mar).

  The drift survives equalizing censoring at the end of the data, and it holds on the third-party failure label
  (`clean_label.py`).
- **The live controller did not catch the drift. It locked itself out.**
  - It certified the lane twice from fully labelled history and fast-tracked 30% of January's PRs at 2.35%.
  - On Jan 29 its window first contained its own lane PRs, 90% of them unaudited. The first candidate in its fixed
    sequence had 0 failures in 33 audits, but its bound came out at 6.5%, so the lane closed. Twenty larger
    candidates would have passed but were never tested.
  - The window ended on Jan 15, before the drift began. The lane stayed shut while its own unaudited PRs remained in
    the window. Its clean February and March reflect being shut, not detecting drift.
  - With more information it would have stayed open into the drift. With every lane PR reviewed, the period from
    Jan 29 runs at 2.71% and February at 2.88%.
  - Started on Jan 15, Jan 29 or Feb 12, the same frozen controller breaks the 2.5% target: 2.67%, 2.82% and 2.58%.
  - At a 2% target with the Jan 1 start, one of its two open periods ran at 2.87%.
- **Near its target, a 10%-audited lane cannot be re-certified with this bound.** Take a lane running at 2.35% with
  10,000 PRs in the window. The probability that the audit stratum's exact bound comes in under 2.5% is 4% (7% with
  30,000). A per-lane rate target can be certified once from history and then essentially never again. That is why the
  audit rate looked irrelevant: no audit rate up to 50% let this design re-certify.
- **Certified lanes miss mainly because the stream is non-stationary, not because of bound noise.**
  - In dev, lanes that passed their 95% bound broke the target in 72 of 94 open design-periods. If each period's true
    rate had equalled its window estimate, about 11 would have. The 94 come from 18 designs over 11 calendar periods.
  - About a third of the misses disappear when each period is rescaled by the population's base failure rate, which
    rose from 4.1% to 6.2% between August and October.
  - Right-censoring explains 14% of the gap, and full labels do not close it.
- **A different target removes the lock-out (dev only).** Bounding escapes per 1,000 PRs instead of the lane's per-PR
  failure rate kept the lane open at 9 of 11 dev checkpoints. It reached 10.6% coverage at a 1.81% lane failure rate,
  or 1.7 escapes per 1,000 PRs against a budget of 2.5. Drift misses remain: 4 of 11 periods, and August, ran over
  budget. This design has not been tested out of sample, and no untouched data exists after March 2026.
- **Other signals.** The product record was certified rarely, at 0–2% coverage (at targets of 2.5% and 3%). Its one
  open month ran at 3.12%, from 12 failures in 385 PRs (exact 95% CI 1.6–5.4%). The agent's own claims were never
  certified.
- **v0, reported for transparency.** The first design, tried before the dev/test split, broke its target (3.35% at
  tau=2.5%). Its cause is not established. A 14-day lag only partly fixes it on dev (3.26% to 3.09%).

Limits:
- Replay only: "skipping review" is simulated on PRs that were all reviewed.
- The test quarter has now been analysed many times. New controller designs can only be tuned on dev and reported as
  exploratory. A prospective test needs new data, i.e. a pilot.
- Failure means a human reported one.

Implication:
- E5's offline lane is what a record can do with hindsight. Running it live is the unsolved part.
  - A lane left alone drifts past its target.
  - A per-lane exact-bound controller with 10% audits cannot re-certify near its target, so it shuts.
- **An autonomy limit is a control loop, not a score.** E6b below tests the escape-budget design out of sample.

### E6b. An escape budget with probation for new deployments (exploratory; `autonomy_controller.py` and `autonomy_sim.py`; pre-registration `E6b_PREREG.md`; independent checks `audits/E6b_verify.md` and `audits/E6b_sim_verify.md`)
E6's controller certified the lane's per-PR failure rate and locked itself out. E6b changes the target to an error
budget: escaped failures per 1,000 agent PRs, as an SRE team budgets errors. The designs, the dev selection rule and
four hypotheses were registered before any E6b run (`E6b_PREREG.md`).
- **Fixed from E6:** deployment record (f_fb), 14-day checkpoints, 56-day window with a 14-day lag, delta = 0.05,
  10% random audits of the lane, Horvitz–Thompson records.
- **Budget:** B = 2.5 escapes per 1,000 PRs (also 1.0 and 5.0). An escape is an unaudited lane PR with a
  human-reported failure.
- **Bound:** an exact binomial bound in three strata (fully reviewed, audited lane, probation), delta/3 each.
- **Probation:** a deployment's first 20 lane PRs are audited at 50%.
- **Drift guard:** the bound is inflated by the ratio of the recent 7-day failure rate to the window's, for all PRs or
  per product. It never relaxes.
- **Nine designs:** six certification designs (guard none / all / product × probation off / on) and three
  adaptive-conformal designs. The rule picks the largest-coverage design that meets the budget overall and in at most
  2 of 11 dev periods (Aug–Dec 2025).
- **Selected:** certification with the product guard and probation. Four designs qualified, each over budget in
  exactly 2 of 11 dev periods.

The test (Jan–Mar 2026, 188,704 PRs) is exploratory. This quarter was analysed in E6, and probation and the product
guard answer that audit's findings on it ("late entrants", "one product shifted"). An independent re-implementation
from the pre-registration reproduces every number.

| Test, Jan–Mar 2026, budget 2.5 escapes per 1,000 PRs, 10% audits | Fast-tracked | Review skipped | Lane failure rate | Escapes per 1,000 PRs | 14-day periods over budget |
|---|---|---|---|---|---|
| **Selected: re-certified every 14 days, probation, product guard** | 11.2% | 8.4% | 2.0% | **1.65** | 0 of 7 (the last, 6 days long, ~2.55 after a truncation correction) |
| Same, no probation | 11.2% | 10.1% | 2.2% | 2.24 | 3 of 7 |
| Same, no guard | 12.0% | 9.0% | 2.1% | 1.78 | 1 of 7 |
| Threshold frozen on Jan 1; audits, probation and records kept (verifier's ablation) | 14.4% | — | — | 2.19 | 1 of 7 |
| Set-and-forget: certified on Jan 1, no audits | 17.7% | 17.7% | 2.5% | 4.41 | 7 of 7, from the first |
| E6 controller (per-lane failure-rate target) | 6.4% | 5.8% | 2.35% | 1.40 | 2 of 7, both periods it was open; shut from Jan 29 |
| Best static lane in hindsight, same 10% audits | 12.9% | 11.7% | 2.0% | 2.36 | 3 of 7 |
| Adaptive-conformal designs (3) | 14.7–15.5% | 13.2–14.0% | 2.4% | 3.23–3.42 | 5–6 of 7 |

The base failure rate was 4.8% per PR. The audits cost 2.8% of all PRs, 1.7 points of it from probation.

- **The lane never locked out.** It was open at all 7 checkpoints and at every checkpoint of the three later starts.
  Across 50 audit draws it was open at 5 or more of 7 checkpoints every time.
- **It held the budget.** Escapes ran at 1.65 per 1,000 PRs. Started on Jan 15, Jan 29 or Feb 12, it ran at 1.82,
  1.67 and 1.60, each with at most one period over budget. Every overrun fell in the truncated final period.
  - Across 50 audit draws, the selected design met all four hypotheses in 49.
  - Its coverage varied from 6.5% to 12.4% (median 10.0%).
  - The reported draw is favourable: 4th of 50 on the hindsight comparison.
- **The budget is a dial.** At B = 1.0 the lane takes 2.8% of PRs at 0.45 escapes per 1,000. At B = 5.0 it takes
  21.4% at 3.61. On the third-party label, whose base rate is 2.0%, it takes 18.4% at 1.74. With 5% audits it takes 7.0% at 1.10, and with 20%
  audits 12.9% at 1.68.
- **The audits held the budget, not the re-certification.**
  - Without probation the design breaks the budget in 3 of 7 periods. Without the guard it still holds (1.78).
  - A threshold frozen on Jan 1 still holds (2.19, one period over), as long as random audits and probation keep
    updating each deployment's record.
  - Re-certifying every two weeks buys margin (2.19 to 1.65 per 1,000) at a cost in coverage (14.4% to 11.2%).
  - In the simulation below (exploratory, 60 worlds), a frozen threshold did not hold: it was over budget in 19–31% of
    the first seven periods. Re-certification helped there by shrinking the start-up lane once the lane's own audited
    PRs reached the window. That happens with no drift too, so it does not show that re-certification tracks drift.
- **What the loop does is earned, revocable autonomy per deployment.**
  - A new deployment is audited heavily until it has a record.
  - Random audits keep every deployment's record current, so a deployment that starts failing leaves the lane.
  - The threshold matters less. Without audits (set-and-forget), records of lane PRs go blind, and the budget breaks
    from the first period.
- **Against hindsight, with equal audits, it gets 64–72% of the best static lane's coverage.** The registered
  comparison, 87%, gave the hindsight lane fewer audits. The selected lane was 25% audited, because of probation.
- **Steady state covers less.** Started in Jul–Nov 2025 and scored on the same quarter, it fast-tracked 8.4–8.9% of PRs
  at 1.39–1.48 escapes per 1,000. The January start flattered coverage, because every deployment began with a fully
  observed history.
- **The drift guard did not catch the product that drifted.** Codex's base rate rose from 0.9% to 8.1% across the
  quarter's two-week periods, and its lane PRs failed at 3.5–8.5% mid-quarter. Its small share of the lane (5.1% of lane PRs, 10.6% of
  escapes) limited the damage.
- **Adaptive conformal control failed.** All three designs broke the budget in 11 of 11 dev periods and in 5–6 of 7 test
  periods.
- **In a synthetic world calibrated to the dev period, the selected design held its budget, but that world was easier
  than the data** (pre-registered simulation, `autonomy_sim.py`; independent check `audits/E6b_sim_verify.md`, which
  reproduced all 3,077 numbers it compared).
  - Four registered scenarios, 234 runs each: stationary; one product's failure rate ×2.5 from day 70; late entrants
    1.5× riskier; a population-wide +50% over 90 days.
  - The selected design was over budget in 2.3–3.3% of 14-day periods on expected escapes (3.4–4.1% on realized
    escapes), half or more of them in the first two periods. Its long-run escapes were 0.97–1.04 per 1,000, and no
    run's long-run average exceeded the budget.
  - It covered 11.1–12.8% of PRs, audited PRs included, and skipped review on 8.7–10.1%. Its lane was closed at
    3.4–5.3% of checkpoints, but 27–43% of runs closed at least once and 1.3–4.7% closed at 3 or more checkpoints in
    a row.
  - With neither probation nor the product guard, the lane was over budget in 14–17% of periods, two-thirds of them in
    the first two. Probation explains nearly all of the selected design's advantage over that design; the product guard
    adds under one point.
  - E6's controller was closed at 65% of checkpoints even in the stationary world, nearly always with its own lane PRs
    in the window. Its lock-out is structural.
  - Re-certifying every 14 days held the budget where a threshold frozen at the start did not (exploratory). It did so
    by shrinking the start-up lane once the lane's own audited PRs reached the window, which happens without drift too.
    It did not track drift.
  - The simulation cannot show that the controller holds under drift. Synthetic lanes failed at 1.15–1.26% per PR,
    against 1.45% and 2.01% in the dev and test replays. The registered drifts left two-thirds of the budget unused.
    Within-deployment drift of the size seen in the real dev data (exploratory) doubled the over-budget periods, from
    2.8% to 5.5%.

Limits:
- One quarter, already analysed, and two of the design ideas came from its audit. A prospective pilot is the only clean
  test.
- Replay only: "skipping review" is simulated on PRs that were all reviewed. Failure means a human reported one.
- Escapes are per 1,000 PRs closed by Apr 7. 10.3% of the quarter's PRs were still open and are not in the data.
- The dev selection depends on the audit draw (the selected design wins in 11 of 50 draws). Re-running the whole
  pipeline per draw, the budget hypothesis holds in 47 of 50.

Implication:
- On replayed public data, a fast lane can hold an error budget for a quarter at ~3% audit cost, if every deployment's
  autonomy is earned under heavy audits and then kept under random ones. That is a measurable operating rule for AI
  approval lanes. It is not yet a validated product: it needs a buyer's own stream, run forward.

### E7. Do code areas inside a repository carry a record of their own? (pre-registered; `code_areas.py`; pre-registration `E7_PREREG.md`; independent check `audits/code_areas_verify.md`)
E4 found that outcome rates live mostly in the repository, and that inside one repository records rank failures at
about chance (as first computed; E7b puts it at 0.52 once the bias found below is removed). A customer can act only
on signal inside its own codebase. E7 asks whether a finer unit, the code areas a PR touches, carries a record the
repository does not.
- **Area score:** the worst smoothed failure record among the top-level directories the PR changes. It counts only PRs
  that closed before the PR opened.
- **Labels:** third-party reports are primary; the label that drops the PR's own account is co-primary.
- **Checked:** an independent check reproduces every sample, pair count, lane and coefficient.

Findings:
- **No area signal (H1 and H2 failed on every label).** As registered, the within-repository AUC was 0.44–0.45. The
  area coefficient in a repository fixed-effects model with size controls was negative (odds ratio 0.74–0.76 per SD).
- **The registered statistics are biased against the hypothesis by construction.** The independent check found this.
  - A within-repository pair always holds one failure and one non-failure. In 88% of pairs one partner's outcome is
    already in the other's repository record, and in 50% it is in the other's area record. That pushes the failure's
    score below the non-failure's.
  - With labels shuffled inside repositories, the registered AUC averages 0.39–0.41, not 0.5.
  - Leaving each pair's partner out of the records removes the artifact. Area records then rank failures at 0.53 with
    pairs pooled (CIs from about 0.50 to 0.55) and at 0.50 for the typical repository.
  - After size controls, area records add nothing on the third-party label and a little on the original label.
- **No better lane (H3).** On the third-party label, a 20% lane ranked by area score failed 1.86% of the time, against
  1.98% for a lane ranked by repository record (−0.12pp; CI upper bound −0.0003pp). That passes the registered rule by
  the letter.
  - Placebo areas with no area information reproduce the whole gain, and 48 of 100 placebo lanes also pass.
  - The area score is a maximum over the areas a PR touches, so it acts as a size filter.
  - On the other two labels the area lane is worse (+0.13pp).
- **Decision:** code areas carry no within-repository signal, and area records make no better lane on any label.

**A method caveat for earlier within-unit results.** The same artifact affects every within-unit comparison that uses
online records: E2's within-repository AUC, and the within-organisation and within-repository lanes in E3–E5. It is
the ranking analogue of the fixed-effects bias with lagged outcomes (Nickell bias).
- On E7's sample, the repository record ranks failures inside a repository at 0.40 as registered, and at 0.52 with the
  partner left out.
- Those earlier figures understated what records are worth inside a unit. E7b re-estimated them without the artifact
  (below).

### E7b. The within-unit figures without the online-record bias (pre-registered; `within_unit_bias.py`; pre-registration `E7b_PREREG.md`; independent check `audits/within_unit_bias_verify.md`)
E7's check found that within-unit comparisons built on online records are biased by construction. A failing PR and a
clean PR from the same repository form a pair. In such pairs, one PR's record often already holds the other's outcome.
E7b re-estimates the earlier within-unit figures (E2, E3, E5) with three designs that remove the bias:
- a split sample: records built from one random half of PRs and evaluated on the other half, three seeds;
- frozen records;
- leaving each pair's partner out of the records.

Each design was calibrated on labels shuffled inside the unit. The reading rule was registered before any run:
- "What a record captures is mostly the environment" holds if the within-repository AUC is below 0.55 and the
  within-organisation capture below 1.4x.
- The 2.2x headline stands if it moves by less than 0.2x.

An independent split-sample engine, written before reading the builder's code, reproduces the registered values and
every split-sample value. Its nulls for the registered design come close (0.478, 0.279 and 0.87x, against 0.477,
0.279 and 0.86x). It did not rerun the 0.78x and +2.45pp nulls or the leave-partner-out values. On 20 other random
splits it gives the same picture.

| Original label | As first computed | Null of that computation | Without the bias (split sample, mean of 3 seeds) |
|---|---|---|---|
| Deployment record ranking PRs inside one repository (AUC) | 0.506 | 0.477 | 0.519 [0.454, 0.561] |
| The same, every repository weighted equally | 0.325 | 0.279 | 0.517 [0.505, 0.529] |
| Failures in the riskiest 20%, ranked inside one organisation | 1.21x random | 0.86x | 1.33x [1.21, 1.42] |
| The same, ranked inside one repository | 0.95x | 0.78x | 1.10x [1.01, 1.19] |
| The same, ranked across the whole population | 2.20x | — | 2.11x [1.88, 2.34] |
| Lane PRs minus their repository's other PRs (fixed effects) | +0.92pp | +2.45pp | −1.25pp [−2.03, −0.55] |

- **The first within-unit figures were biased.** With labels shuffled inside the unit, those computations average 0.477
  AUC, 0.86x and 0.78x capture, and +2.45pp, not 0.5, 1.0x and 0. The split-sample, frozen and leave-partner-out
  designs pass that check, with one exception. On one seed, the lane figure's null came out at −0.21pp, not 0, and
  was flagged. The independent check traced that flag to replicate noise.
- **What a record captures is still mostly the environment (the registered reading holds).**
  - Inside one repository the record ranks PRs barely above chance (0.52).
  - Inside one organisation it finds 1.33x random, about 1.25x for the typical owner. That is below the 1.4x threshold
    on its point estimate, but the interval reaches 1.42x, so the data do not settle it.
  - Across organisations it finds 2.11x. The 2.2x headline stands.
- **Records do carry some signal inside a repository.** The 1.10x capture excludes 1.0. Within a repository, lane PRs
  fail 1.25pp less often than the repository's other PRs, and 0.92pp less on the label that drops the PR's own
  account. On third-party reports the difference (−0.59pp) is not significant. E5's "within a repository lane PRs are
  no safer" reverses.

Limits:
- The split halves the data. The within-organisation figure rests on 94–98 large owners rather than 219, and about
  +0.05x of its rise comes from that change of sample.
- Frozen records are stale by design. Their within-repository values are ties by construction, so they are not
  evidence.
- E5's other within-unit figures (8.2% vs 8.1%; "6–11% worse"; 1.05 / 0.99 / 0.97) use the same online records and
  were not re-estimated.

Implication: routing by record still works mostly by choosing where to look: 2.1x across organisations, 1.3x inside
one, 1.1x inside one repository. A single customer gets a modest signal inside its own codebase, not none.

### E8. Can one organisation hold an error budget on its own agent PRs? (exploratory; `org_controller.py`; pre-registration `E8_PREREG.md`; independent check `audits/E8_verify.md`)
A buyer is one organisation. E6b held its budget on the pooled public stream, which mixes 11,097 owners. E8 asks
whether the same design holds inside one organisation. Four designs and four hypotheses were registered before any
per-organisation number was computed (`E8_PREREG.md`). The focal set is the 32 owners with at least 500 PRs in the test
quarter (40,482 PRs, 21.5% of the quarter), chosen on volume only. A secondary band holds the 50 owners with 300–499.
Each organisation's budget is B = 2.5 escapes per 1,000 of its own PRs.
- **D1, isolated:** E6b's selected design run on one organisation's PRs alone (its own records, window, bound and
  probation).
- **D2, network slice:** E6b's design runs once on the full stream; each organisation keeps the lane decisions made for
  its PRs, and escapes are counted per organisation.
- **D3, network plus a local stop:** D2, and an organisation's lane closes while its audited escape estimate over the
  last 28 days exceeds twice its budget.
- **D4:** D1 with 20% or 30% audits.

| 32 focal organisations, Jan–Mar 2026, B = 2.5 (seed 1; median of 50 draws) | Fast-tracked, pooled | Median organisation's coverage | Escapes per 1,000, pooled | Organisations at or under B | Over B |
|---|---|---|---|---|---|
| D1 isolated | 0.04% (18 PRs, one organisation) | 0% | 0 | all (no lane) | 0 |
| D4 isolated, 30% audits | 0.06% | 0% | 0 | all (no lane) | 0 |
| **D2 network slice** | 11.0% | 0.8% | 2.10 (2.03) | 66% (70%) | 11 (9.5) |
| D3 network plus local stop | 10.8% | 0.8% | 2.10 (2.03) | 66% (72%) | 11 (9) |
| Random lane of D2's size and audits in each organisation (verifier) | 11.0% | 0.8% | 2.22 (2.24) | 67% (70%) | |

- **An organisation cannot certify its own lane this way (H1 met).** D1 opened at 4 or more of 7 checkpoints in 0 of 32
  focal and 0 of 50 secondary organisations. It opened once in the whole quarter, for 18 PRs. More audits did not help.
  The cause is arithmetic. An exact bound split three ways needs about 1,460 PRs in the window, with no failure in the
  candidate lane, to certify 2.5 per 1,000. Once the organisation's own audited lane PRs enter the window it needs about 14,700.
  The largest focal window held 4,090.
- **The network threshold does not hold inside most organisations (H2 not met).** 70% of focal organisations stayed at or
  under budget (median; 66% on seed 1), against the 75% registered, with pooled escapes at 2.03 per 1,000. Only 11 of 50
  draws met both parts, so this is near the threshold. The 70% overstates protection: 14 of 32 organisations got no lane
  at all, and every organisation with coverage under 1% was under budget. **Of the 13 organisations where the lane
  covered at least 5% of PRs, 2 stayed under budget** (median over draws 23%).
- **Inside an organisation the network's lane is a random lane.** A random lane of the same size and audit share gives
  the same compliance (67–70%) and about the same escapes (2.22 vs 2.10 per 1,000). The network's records choose which
  organisations and deployments get a lane, and how big. They do not choose safer PRs inside an organisation. In 4 of
  the 11 organisations over budget the lane failed more often than the organisation as a whole.
- **Who breaks the budget:** organisations where 0.9 × coverage × lane failure rate exceeds 0.25%. In this data those are
  low-base-rate organisations whose deployments are admitted wholesale. The lowest base-rate third had mean coverage of
  30% and 64% under budget; the highest third had 4.6% and 80%.
- **A local burn-rate stop does not fix it (H3 not met in any of 50 draws).** It kept 99% of coverage and removed no
  organisation from the over-budget list. 81% of its stops followed a single audited failure. Six of the 11
  organisations over budget had no audited lane failure, so the rule could not fire (PrefectHQ: 56 audits, 0 audited
  failures, 17 escapes). Where it did fire, every escape had already happened.
- Probation is 17% of the focal lane, and half or more of it in 8 of the 18 organisations that had a lane.
- **The budget dial moves the same way as in E6b.** At B = 5.0 the network lane covers 23–24% at 3.9–4.2 escapes per 1,000
  (69–72% of organisations under budget); at 10.0, 44% at 10.1–10.3 (50–53%). On the label that drops the PR's own
  account (`other`) it covers 14% at 2.2–2.3. The secondary band met H2 on the median (76%, 1.37 per 1,000), but in only 32 of 50 draws: the focal and
  secondary bands do not differ beyond draw variation.

Limits:
- Exploratory: the quarter was analysed before. Replay only, as in E6b.
- Small numbers: at B = 2.5, an organisation with fewer than 800 PRs a quarter may have at most one escape. 22 of the 32
  focal organisations have 500–999 PRs. Over-budget organisations are still systematic: the three with exactly 3
  escapes are over budget in 70–98% of draws.
- H1 is specific to this bound (exact, split three ways, 10–30% audits, a 56-day window). It does not show that no
  single-organisation design can work. H4 (network coverage at least twice isolated) is met, trivially.

Implication:
- **A risk-selected lane cannot be certified inside one organisation at public volumes, and a network-certified one does
  not hold the organisation's own budget.** The network routes between organisations. Inside one it is no better than
  chance, consistent with E2–E5.
- That points to a different design, pre-registered as E10 before any code: make the lane random inside each
  organisation, so the organisation's reviewed PRs are its control group, and size the lane from that control group's
  failure rate. The per-organisation question then becomes "is the lane significantly over budget?", which needs far
  less volume than a certificate.

### E9. Is an AI reviewer's silence an approval signal, and does a vendor's reviewer go easy on its own agent? (pre-registered; `aireview_lanes.py`; pre-registration `E9_PREREG.md`; independent check `audits/E9_verify.md`)
AI code reviewers have started to approve PRs (landscape note 15). E9 asks two questions of the public data. They were
registered before any outcome was joined (`E9_PREREG.md`):
- **Q1:** do agent PRs on which every AI reviewer raised nothing fail less often, and does that lane beat a record lane?
- **Q2:** does a vendor's own reviewer pass its agent's failures more often than another reviewer does?

The data are agent PRs opened from Oct 2025 that a listed AI reviewer reviewed within 24 hours and that drew feedback
from a human other than the PR's own account: 29,449 PRs in 3,416 repositories. AI reviewers covered 29% of the
period's agent PRs with such feedback. Six reviewers belong to agent vendors: Copilot's, Codex's, Cursor's, Devin's,
Claude's and Gemini's. Ten are independent, among them CodeRabbit and Greptile. The primary label is `other`. An
independent re-implementation, written before the builder's code was read, reproduces every count and estimate.

| Lane, among the 29,449 AI-reviewed PRs | PRs | Failure rate |
|---|---|---|
| All | 29,449 | 7.90% |
| **AI-silent: every AI reviewer raised nothing** | 18,371 | **6.65%** (−1.25pp [−1.79, −0.74]) |
| Best deployment records (E5 rule), same size | 18,371 | 6.18% |
| Smallest PRs, same size (verifier) | 18,371 | 6.00% |
| Random, same size | 18,371 | 7.83% |
| AI-silent and a better-than-median record | 9,645 | 4.02% |
| Best records at that size | 9,645 | 3.85% |
| **AI-silent, among the 17,074 PRs an AI reviewed before any human spoke (verifier)** | | **6.40% vs 6.89% (−0.49pp [−0.84, −0.12])** |

- **H1 is met as registered.** The AI-silent lane fails 1.25pp less often than the population. This also holds within
  an owner and within a repository, and on the original label, but not on the third-party label.
- **Little of it is usable as an approval signal.**
  - The 24-hour window did not require the AI to review first. In 42% of these PRs a human had already commented
    before any AI review, and 57% of flagged PRs were flagged only after a human spoke.
  - Among PRs an AI reviewed before any human spoke, its silence is worth 0.49pp.
  - PR size and product explain about two thirds of the gap between silent and flagged PRs (3.31pp falls to 1.13pp
    within product × size-decile cells). A lane of the smallest PRs does at least as well as the AI-silent lane.
- **Records against AI silence: undecided (H2 not met).** The record lane fails 0.47pp less [−1.51, +0.61]. The sign
  depends on the record lane's eligibility rule. Within a repository the record lane fails more, by 0.67pp.
- **Combining the two signals (H3) shows nothing.** The combined lane is half the size of the others, and a record
  lane of the same size does as well.
- **No evidence that a vendor's reviewer goes easier on its own agent (H4 and H5 not met).**
  - Take the 284 PRs where the vendor's reviewer and another reviewer disagreed. Those that only the vendor's
    reviewer passed failed 6.7% of the time (14 of 209). Those that only the other reviewer passed failed 9.3% (7 of
    75). The difference is −2.6pp [−11.8, +6.0]; the test cannot detect differences under about 10pp.
  - A fixed-effects model on 15,142 reviewer pairs gives −0.016 [−0.049, +0.017].
  - Adjusting for product flips the sign (+4.1pp [−8.0, +14.8]). Most of Devin's "reviews" of its own PRs are replies
    in human threads.
  - A vendor's reviewer is silent on 43% of its own agent's PRs that it reviews. Other vendors' reviewers are silent on
    80%, and independent reviewers on 78%.

Limits:
- Observational. Q2 is exploratory and has no earlier period.
- Commit times are bracketed by the timeline's event order. File sizes come from the final diff.
- These data predate the approval features shipped in late 2026. Silence is not an approval.

Implication:
- **In public data, an AI reviewer's silence before any human engages is worth about half a point of failure rate. That
  is less than simply picking the smallest PRs.** Nothing here supports skipping human review on an AI's silence
  without measuring what it lets through.
- Public data cannot show that vendors' reviewers are softer on their own agents. So the case for independent
  measurement rests on design (randomized holdouts that the approver does not choose), not on evidence of bias.

### E10. A random lane per organisation, certified by the PRs that are still reviewed (exploratory; `randomized_lanes.py`; pre-registration `E10_PREREG.md`; independent check `audits/E10_verify.md`)
E8 found that inside an organisation the network's lane is no safer than a random one. E10 makes the lane random on
purpose. Each eligible PR enters the lane with probability s_t. Assignment is random, so lane PRs fail at the same rate
as the eligible PRs that are still reviewed. Those are the large majority, and their outcomes are observed. They act as
the control group of a randomized rollout, and their failure rate bounds the lane's.
- **Lane share:** s_t = min(0.5, (B/1000) / ((1 − pi) × U_t × e_t)).
  - U_t is the exact one-sided 95% upper bound on the failure rate of the organisation's reviewed eligible PRs opened
    14 to 70 days before checkpoint t. It is inflated by E6b's drift guard.
  - e_t is the eligible share of the organisation's PRs.
- **Fixed rules:** a deployment's first 20 PRs are always reviewed, and 10% of lane PRs are audited. Nothing is tuned.
- **Protocol:** the design was registered before any code (`E10_PREREG.md`). It ran on dev (Aug–Dec 2025) and test
  (Jan–Mar 2026); both periods had been used before.
- **Checked:** an independent re-implementation reproduces all 28,743 reported values.

| Test, 32 focal organisations, B = 2.5 (median of 50 draws) | Fast-tracked, pooled | Median organisation | Escapes per 1,000, pooled | Over budget in expectation | Significantly over (Poisson) | Over budget, realized |
|---|---|---|---|---|---|---|
| **R-ALL: random lane sized by the control group** | 6.35% | 3.5% | **1.70** | **2 of 32** | 0 | 6 (11 on seed 1) |
| Random 5% lane, no bound | 4.53% | 4.6% | 3.03 | 10 | 4 | 11.5 |
| Network records first, then random (R-STRAT) | 5.06% | 2.8% | 1.57 | | 0.5 | 6 |
| Network lane (E8 D2) | 10.9% | 0.7% | 2.03 | 10 | 5 | 9.5 |
| Isolated certificate (E8 D1) | 0.04% | 0% | 0 | 0 | 0 | 0 |

- **It opens everywhere (H1 met).** All 32 focal organisations got a lane. Pooled coverage was 6.35% (5–95%:
  6.11–6.61%), about 140 times E8's isolated certificate.
  - The median organisation's lane is 3.5% of its PRs.
  - Organisations failing at 15–16% get 1–3%.
  - Three low-failure organisations hold about half of the lane.
- **It holds the budget in expectation in 30 of 32 organisations**, in label units (E14 restates it in defect units).
  The network lane and a fixed 5% lane each do so in 22. Pooled escapes were 1.70 per 1,000 (5–95%: 1.41–2.04). H2 and H3 were met as registered: no organisation was
  significantly over budget (median), against 5 under the network lane. H4 was met: 58% of the network lane's
  coverage.
- **"Significantly over" is a weak test.** The one-sided Poisson test needs about three times the budget to fire.
  Its power at twice the budget is 0.26. In realized escapes, 6 of 32 organisations exceeded their budget (11 on seed
  1, the same count as the network lane). That is about what Poisson noise predicts (6.4). The clear difference from
  the network lane is in expectation: 2 against 10.
- **The randomization works as designed.**
  - Lane PRs fail at 0.98–0.99 times the rate of the same organisation's reviewed eligible PRs in the same period.
  - Scrambling the lane PRs' outcomes, or any outcome not yet visible at a checkpoint, leaves every lane decision
    unchanged.
- **What breaks it is sudden drift.** 34 of the 50 escapes in organisations over budget fell in periods where the
  reviewed PRs failed above the bound in force.
  - nodetool-ai went from 1 failure in 644 window PRs to 10.9% in its last period, and the drift guard never moved.
  - vm0-ai ran at 11–26% against bounds of 5–20%.
- **Sizing by the bound matters.** A fixed 5% random lane covers less and breaks the budget. Network records
  (R-STRAT) add nothing inside an organisation. Probation barely matters here: 6.24% without it.
- **The budget is a dial.** At B = 5 the lane covers 12.0% at 3.3 escapes per 1,000; at B = 10, 19.0% at 6.1. On the
  `other` label it covers 10.8% at 1.45.
- **Dev looks richer than it is.** Dev gives 19.8%, but it has only 4 focal organisations, and one with no failures
  holds 76% of the dev lane. Without it, dev gives 6.8%.

Limits:
- Exploratory and replay only. Both periods were used before.
- The control window drops PRs still open at t, which fail more often. This understates its failure rate by 4% on test
  and 16% on dev. The bound's slack absorbed it here.
- Nothing per period, and nothing for organisations under about 800 PRs a quarter, where one or two escapes decide
  compliance.

Implication:
- **Inside one organisation, an autonomy level held in expectation is a randomized rollout sized by that organisation's own
  failure rate.** At a strict budget (0.25% of PRs escaping) it lets 3–6% of agent PRs skip review. It held the budget
  in expectation, in label units, in 30 of 32 organisations. Risk-selected lanes either never opened there (E8 D1) or broke budgets
  (E8 D2).
- **Two things limit it.**
  - Coverage is about the budget divided by the failure rate. It grows only with a looser budget or with groups of
    PRs that fail less. E11 found no signal known before review that pays for the split at this budget.
  - Drift needs a faster detector than the 7-day guard. The two organisations over budget in expectation both had
    sudden jumps.

### E11. Can a signal known before review steer the random lane to safer PRs and buy coverage? (exploratory; `signal_lanes.py`; pre-registration `E11_PREREG.md` with Amendment 1; independent check `audits/E11_verify.md`)
E10's lane is roughly the budget divided by the failure rate. It grows only with a looser budget, or by finding groups
of PRs that fail less and giving them more of the lane. E11 splits each organisation's eligible PRs into strata by one
signal that is known before any human feedback. Each stratum gets its own random lane, certified by its own reviewed
PRs. The budget goes first to the strata with the lowest bounds.
- **Signals:**
  - S1: size before feedback (lines changed);
  - S2: file kind (docs, tests, config or dependencies, other);
  - S3: AI-reviewer silence before any human feedback (Amendment 1, registered before any result);
  - S4: deployment record;
  - S5: product;
  - S6: size × silence;
  - S0: E10's lane with no signal.
- **Protocol:** registered before any code. S3 was the best single signal on dev and was then read on test.
- **Checked:** an independent re-implementation, written before reading the builder's code, matches every
  per-organisation value (582 primary-draw values; 3,492 summaries over 50 draws). It builds S3 identically for all
  332,406 PRs.

| Test, 32 focal organisations, B = 2.5 (median of 50 draws) | Fast-tracked, pooled | Change vs no signal | Escapes per 1,000 PRs | Lane PRs failing | Over budget, realized |
|---|---|---|---|---|---|
| S0: no signal (E10) | 6.35% | | 1.70 | 3.0% | 6 |
| Docs only vs the rest (verifier) | 6.33% | −0.1% | 1.43 | | |
| S5 product | 6.26% | −1.6% | 1.56 | 2.8% | 6 |
| S2 file kind | 6.20% | −2.6% | 1.27 | 2.3% | 3 |
| Random split with S3's shares (verifier) | 6.01% | −5.2% | 1.67 | | |
| **S3 AI silence (best on dev)** | 5.92% | **−6.9%** | 1.46 | 2.7% | 6 |
| S1 size | 5.28% | −16.8% | 1.10 | 2.3% | 2 |
| Random split, 3 equal strata (verifier) | 4.77% | −24.6% | 1.33 | | |
| S6 size × silence | 4.73% | −25.1% | 0.90 | 2.1% | 2 |
| S4 deployment record | 3.56% | −43.7% | 1.09 | 3.3% | 3 |
| Not deployable: "drew human feedback" vs not (verifier) | 10.34% | +63% | 1.42 | | |

- **No signal raised coverage (H1 failed in both periods).** S3 gained 0.1% on dev. On test it lost 6.9% (5–95%:
  −8.5% to −5.0%). Every other signal lost more. The pre-registered combination, S6, lost 25%, and 20% against the
  better of its two parts (H3 failed).
- **Splitting has a price of its own.** Each stratum is certified on its own smaller sample, so its bound is wider.
  More strata fall under the 50-PR minimum, and the 0.5 cap binds sooner. A random 3-way split loses 24.6% of
  coverage. S3 does no better than a random split with the same shares.
- **Some signals find safer PRs, but not enough to pay for the split.**
  - Under S1, S2 and S6, lane PRs fail 2.1–2.3% against 3.0% with no signal.
  - Organisations realized over budget fall from 6 to 2–3.
  - Their budgets go under-spent, at 0.90–1.27 escapes per 1,000 against 2.5. The lanes get safer, not larger.
- **The low-risk groups exist but are too small to certify.**
  - On test, docs-only PRs fail 1.5% (8% of PRs), Devin's PRs 1.6% and config-only PRs 2.8%.
  - Docs-only reaches 50 reviewed PRs in only 18% of organisation-checkpoints.
  - A docs-only lane ties no signal (−0.1%).
- **AI silence adds nothing where AI review is common (H4 failed).** In the 7 test organisations where at least 30% of
  PRs are AI-reviewed, S3 fast-tracked 5.03% against 6.43% with no signal. Its gains elsewhere sit in a few
  organisations (mlflow +3.2pp, jdx +2.5pp) and are anecdotes.
- **Splitting did not break the budget check (H2 held).** Under any signal, at most 1 of 32 focal organisations was
  significantly over budget (one-sided Poisson test), and pooled escapes were 0.90–1.56 per 1,000 PRs against a budget
  of 2.5.
- **A strong enough signal would pay.** An illustrative split that cannot be deployed, "drew human feedback" vs not,
  gains 63%. The signals available before review are far weaker than that.
- **Dev cannot separate the signals.** It has 4 focal organisations, and one with no failures sits at the 0.5 cap.
  Every design lies within 18.8–19.8%.
- **The budget dial still works.** With no signal, the lane covers 12.0% at B = 5, 19.0% at B = 10 and 28.6% at
  B = 25 (12.3 escapes per 1,000). S3 runs 5–9% below it at each budget.

Limits:
- Exploratory and replay only. Both periods were used before.
- The signals are cut at each PR's historical first human feedback. On test, 44% of failing focal PRs had a failure
  report from the PR's own account before that cut. S1–S3 may therefore see commits and AI reviews made after the
  agent itself reported a problem. The `other` label, which drops the PR's own account, shows the same null (S0
  10.8%, S3 10.2%, S6 7.7%).
- Only these signals, at these volumes and B = 2.5, were tested. S4 inherits a small label leak from E6b's prior; it
  moves S4's coverage by 0.01pp.

Implication:
- **At a strict budget, an organisation's coverage is set by its failure rate and its budget, not by stratification.**
  Splitting a lane costs statistical slack, and the signals available before review are too weak to repay it. A
  product built on such lanes would sell the budget dial, not a risk score.
- The same signals make a lane of a given size safer: 2.1–2.3% of lane PRs failing, against 3.0%. They are worth
  using as a safety margin, not as a source of coverage.

### E12. Does a network see an agent's regression before one organisation does? (pre-registered, exploratory; `network_radar.py`; pre-registration `E12_PREREG.md`; independent check `audits/E12_verify.md`)
E10's misses were sudden drift. A vendor serving many organisations sees every organisation's PRs from the same agent
product. If an agent regresses, the jump should show in many organisations at once. The network could then shrink
every lane before one organisation has enough failures to notice. That would be a data network effect, the one a
venture case needs. E12 tests it in two parts.
- **Part A:** do other organisations' recent failures on the same product predict an organisation's next 14 days,
  beyond its own recent failures? The model is Poisson, with standard errors clustered by organisation.
- **Part B:** E10's lanes with guards re-evaluated daily.
  - A faster local guard uses the organisation's own 3-day failures.
  - A network guard adds the same product's recent failures in every other organisation.
  - Two controls: a uniform shrink to the same coverage, and a network signal eight weeks stale (placebo).
- **Checked:** the baseline reproduces E10's lanes exactly (1,851 checks). An independent re-implementation matches
  2,020 values, including the network signal for all 287,564 PRs. No leak was found.

| Test, 32 focal organisations, B = 2.5 (median of 50 draws) | Fast-tracked, pooled | Escapes per 1,000 PRs | Over budget, realized |
|---|---|---|---|
| E10's lane: 7-day guard, updated every 14 days (G0) | 6.35% | 1.70 | 6 |
| Faster local guard: 3-day failures, daily (G2) | 6.18% | 1.59 | 6 |
| **Faster local guard plus network guard (G4)** | 5.87% | **1.49** | 5 |
| Faster local guard, shrunk to G4's coverage, no network (G6) | 5.87% | 1.51 | 5 |
| Network signal eight weeks stale (G5, placebo) | 5.92% | 1.54 | 5 |
| Network across all products (G7) | 5.97% | 1.56 | 5 |

- **Other organisations' failures do not predict an organisation's next failures (H1 failed).**
  - The network coefficient was −0.12 on dev (p = 0.70) and 0.19 on test (p = 0.45).
  - The organisation's own recent failures did predict: 0.46 (p = 0.005) and 0.75 (p = 0.0002).
  - This held with a network across all products, 3-day failures, calendar fixed effects, the `other` label, other
    pseudo-counts, the end of the data trimmed, and without the 10 largest organisations.
- **The network guard bought nothing beyond a smaller lane (H2–H5 failed in both periods, on both labels).**
  - Against a uniform shrink to the same coverage, it changed test escapes by −0.16 (SE 0.31) out of about 60.
  - On the `other` label it was worse: 1.26 against 1.16 escapes per 1,000, and worse in 43 of 50 draws.
  - Its targeting ratio over the faster local guard was 1.22, against the 2.0 registered.
- **The drifts that broke E10's budget were local.**
  - nodetool-ai's March jump did not appear in other organisations using the same products: the network ratio stayed
    at 1.04–1.13. With the network guard it is still over budget in 80% of draws (92% without it).
  - vm0-ai's own 3-day guard rose to 4.6 in late January, while the network ratio peaked at 1.35. The local guard did
    the work: mean escapes fell from 10.4 to 8.5, against 8.6 allowed.
- **A faster local guard is the cheap fix.** With 3-day failures checked daily, pooled escapes fell from 1.70 to 1.59
  per 1,000, at 2.7% less coverage.
- **Product-wide shifts exist, but they were gradual.** Codex's 7-day failure rate rose from 0.3% to about 6.5%
  between August and late February, with change points in November, January and February. Monitoring inside each
  organisation saw it in time. Most of Claude Code's change points come from its 10 largest organisations.

Limits:
- Exploratory. Both periods were used before. Dev has only 4 focal organisations.
- Public PR data only. A vendor's own telemetry may see failures that never become PRs.
- Part A cannot exclude a small effect. At its upper bound, an organisation at the 95th percentile of the network
  signal would expect at most about 1.23 times its usual failures.
- The placebo was not matched in distribution (65% vs 33% of PRs had a ratio above 1), so H4 is a weak test.

Implication:
- **In this data there is no data network effect for drift.** A pitch must not say that each customer makes the others'
  lanes safer.
- What works is fast monitoring of each organisation's own reviewed PRs, and any single organisation can run that. A
  moat has to come from somewhere else: independence, attestation, or ratings of approvers across organisations.

### E13. Do two agents differ inside one organisation, and can a cheap grader pick the better one? (pre-registered, exploratory; `config_trials.py` and `D_deployed_agents/grader_ranking.py`; pre-registration `research/thesis/E13_PREREG.md`; independent check `research/thesis/audits/E13_verify.md`)
A buyer running two coding agents wants to know which one to pay for. One venture candidate (T5) sells that answer: a
randomized trial inside the buyer, graded by outcomes. E13 tests its two premises.
- **Part A (AIDev):** inside organisations that run two agent products, do the products differ by enough for a trial to
  find, and can one quarter of the organisation's PRs detect it?
  - Eligible owners had at least 1,000 agent PRs in Q1 2026 and at least 50 from each of two products. Ten owners had
    at least 1,000 PRs. Six of them also had at least 50 PRs from a second product.
  - The two largest products are compared inside the same repositories, then shrunk toward the average across owners.
  - The registered kill test: fewer than 25% of owners with a gap of at least 4 points in merge rate or failure reports.
- **Part B (Study D):** can the cheap ways a buyer might grade a bake-off pick the better of two systems?
  - A simulated bake-off draws one run per system on 25, 50 or 100 shared tasks. It grades the pair by the agents'
    confident completion claims, by their own test receipts, by agreement with other systems' patches, or by hidden
    tests.
  - Truth comes from the systems' other runs, which the bake-off never sees. Pairs within 3 points are ties and are
    excluded.
- **Checked:** an independent re-implementation, written before reading the builder's code, matches Part A to the last
  digit and Part B within simulation error. No leak was found.

| Part A: Q1 2026, 6 eligible owners | Owners with a gap of at least 4 points (shrunk) | Median detectable gap, one quarter split 50/50 |
|---|---|---|
| Merge rate | 6 of 6 | 5.1 points |
| Failure reports per closed PR | 2 of 6 | 2.8 points |
| The same, without the PR account's own comments (`other`) | 0 of 6 | — |
| Failure reports per PR with human feedback | — | 5.0 points |

| Part B: grader, bake-off of 50 tasks (Study D) | Pairs | Wrong pick | Hidden tests, same pairs |
|---|---|---|---|
| The agents' own test receipts | 750 pairs within a task cohort | 0.50 | 0.16 |
| Agreement with other systems' patches (not recomputed by the verifier) | 750 | 0.42 | 0.16 |
| Confident completion claims | 174 pairs of report-writing systems | 0.41 | 0.24 |

- **Trials have something to find, mostly in merge rate (H1 held).**
  - In all six owners, the two products' merge rates differ by at least 4 points inside the same repositories, raw and
    shrunk. T5's kill criterion does not fire.
  - Failure reports differ by at least 4 points in 2 of 6 owners. Both differences vanish when the PR account's own
    comments are excluded: they reflect how operators talk to each product, not failures others report.
  - The merge-rate gaps share one sign. In every owner the main product merged 6–33 points less than the second one,
    whichever product was main. That fits a workflow pattern (the main agent gets drafts and experiments) as well as
    a quality gap, and this data cannot separate the two.
  - Only six organisations qualify. In three of them the second product has 54–159 PRs.
- **One quarter detects about a 5-point gap, not 3 (H2 held only on the looser denominator).**
  - Counted per closed PR, the median detectable difference in failure reports is 2.8 points, so H2 holds. Base rates
    are low on that denominator (2.0–15.3%), which shrinks the detectable gap in points.
  - Counted per PR with human feedback, as T5's own arithmetic does, it is 5.0 points and H2 fails. The
    pre-registration did not fix the denominator; the builder logged the choice.
  - Merge rate needs 5.1 points. Both figures assume the owner randomizes all its agent PRs into two arms.
- **Self-reports cannot rank agents; hidden tests can (H3 and H4 held).**
  - Graded by their own test receipts, bake-offs picked the worse system about half the time (0.49–0.50 at 25–100
    tasks), against 0.15–0.19 for hidden tests. In pairs at least 10 points apart, receipts picked wrong 49% of the
    time at 50 tasks and hidden tests 11%. With truth from all runs, which favours hidden tests, the figures are 47% and
    1% (395 pairs). Receipts minus hidden tests at 50 tasks: +33.9 points (95% CI +27.6 to +38.8; +24.1 to +42.7 when
    systems rather than tasks are resampled).
  - Graded by confident completion claims, bake-offs among report-writing systems picked wrong 0.40–0.42 of the time,
    against 0.22–0.29 for hidden tests. The gap at 50 tasks is +16.3 points (CI +6.3 to +24.4). That passes the
    registered rule, but the interval does not exclude a gap under 10 points, and resampling systems gives −1.4 to
    +33.9.
  - Bigger bake-offs do not fix the proxies. From 25 to 100 tasks, hidden-test errors fell (0.29 to 0.22 on report
    pairs) while claim errors (0.40 to 0.42) and receipt errors (0.49 to 0.50) did not. Their errors are bias, not
    noise.
  - In the three same-model harness contrasts at least 3 points apart, receipts picked the worse harness all three
    times. Claims were right in 1 of the 2 where they apply.
  - What signal claims have comes from whether a run ends with a report at all, not from what the report says (the
    verifier's exploratory check). Ranked by the confident-claim rate among runs that wrote a report, the pick was
    wrong 65% of the time.

Limits:
- Exploratory. AIDev and Study D were both analysed before.
- Part A is observational: six owners, one quarter, and products not randomly assigned. The gaps are not causal agent
  effects. Each owner's estimate rests on 1–4 repositories, and for dotnet and microsoft on under 10% of their PRs.
- Part B covers 52 systems on 221 tasks. Because the data are fixed, held-out truth is negatively tied to the
  bake-off draw. That inflates hidden-test errors most, so H3 and H4 are conservative on this point. With truth from
  all runs, hidden tests pick wrong 0.07 of the time and receipts 0.50.
- The builder's table of same-model contrasts ignores the registered 3-point tie rule. Four of its 11 contrasts are
  ties under the rule, and their picks are not reported here.
- Agreement with other systems' patches needs runs from systems a buyer would not have.
- No AI grader was tested in the bake-off. E13 says nothing about AI-graded replay.

Implication:
- **T5 survives its own kill test, narrowly and mostly on merge rate.** Two agents in the same repositories do differ,
  but only six AIDev organisations were large enough to test in Q1 2026, and the gap may be how teams use each agent.
  At these volumes a quarter-long trial detects a 5-point gap in merge rate, not a 3-point one, if each owner splits
  all its agent PRs 50/50 between the two products.
- **The stronger result is the anti-proxy half.** On 52 real systems with hidden tests, a bake-off graded by the agents'
  own test receipts picked the better system no more often than a coin, even 10 points apart, and a bigger bake-off
  did not help. A pitch may say: "Your agents' self-reports cannot rank your agents. Outcomes can." It must not say
  that AI-graded replay fails: E13 did not test it.

### E14. The red team's checks on the pitch (exploratory; `redteam_checks.py` and `live_bounds.py`; pre-registration `E14_PREREG.md`; independent checks `audits/E14_verify_a.md` and `audits/E14_verify_b.md`)
The red team (`research/thesis/redteam/`) argued that the pitch rested on numbers never checked against how buyers
work. E14 runs its $0 checks, with readings registered before any code. Everything is exploratory: the data were used
before. Part A covers four checks:
- **X1:** can a holdout certify an AI-approval lane of the size buyers already run (19–58% of PRs)? Stand-in lanes rank
  each organisation's PRs by a signal known before review and take the safest 20%, 40% or 60%. The signals are (a)
  AI-reviewer silence, then size; (b) size; (c) file kind, then size; and (d) random, for reference.
- **X2:** what E10's escapes are in recall-corrected units, given that the failure label misses most of them.
- **X6:** how much an escaped defect may cost before the strict lane stops paying for the median buyer.
- **X9:** how many public organisations run two AI review products, and whether any low-risk group of PRs is large
  enough to certify on its own.
- **Checked:** an independent re-implementation, written before reading the builder's code, reproduces every headline
  number. The code calls E10's simulator unchanged.

| X1, stand-in approver lanes, test quarter, 32 organisations, 10% holdout | Median escapes per 1,000 of the organisation's agent PRs, lane failure rate among lane PRs with human feedback, at 20% / 40% / 60% of PRs | Organisations that can certify a 20% lane at B = 5 |
|---|---|---|
| (a) AI-reviewer silence, then size | 12.7 / 25.6 / 45.6 | 0 of 32 |
| (b) size | 12.1 / 24.3 / 47.0 | 0 of 32 |
| (c) file kind, then size | 9.6 / 22.3 / 44.4 | 0 of 32 |
| (d) random | 16.0 / 31.6 / 48.1 | 0 of 32 |

Escapes here are per 1,000 of the organisation's agent PRs, lane share × (1 − holdout) × the lane's failure rate ×
1,000, with that failure rate taken among the lane's PRs with human feedback: the registered unit. With the failure
rate taken over all lane PRs, the 20% lanes run at 4–8 per 1,000 agent PRs.

- **No organisation could certify a stand-in lane of the size buyers run (X1).** At 20% of PRs, a budget of 5 and a
  holdout of 10% or less, 0 of 32 organisations certify, for every stand-in and in both units. With a holdout of up to
  50%, 1–2 do in the registered unit for lanes (a)–(c), and none for the random lane (d). With the failure rate taken
  over all lane PRs, 6.5–8.5 do (median over draws). The registered reading fires: drop "certified" for approver lanes
  and sell measured escape rates with intervals.
- **Such lanes run far over a strict budget.** A budget of 2.5–5 per 1,000 would shrink them, often below 5% of PRs.
  The stand-ins are not real approvers, so these are not approver escape rates.
- **E10's "within budget" is stated in label units (X2). In defect units, it depends on what counts as a defect.**
  - Against blind annotation of 400 PRs, the failure label has precision 0.59 (0.52–0.67) and recall 0.31
    (0.24–0.40).
  - If those apply to lane PRs, E10's 1.70 escapes per 1,000 are about 3.3 reported defects of any kind (2.5–4.2),
    over the 2.5 budget. Counting only bugs and failing tests, they are about 2.3, under it.
  - Holding 2.5 any-defect escapes needs a label budget of 1.29. E10's lane then fast-tracks 3.29% of PRs pooled
    (1.73% at the median organisation), against 6.35%.
- **Break-even is a coin flip, not a margin (X6).**
  - A skipped review is worth about $29 net (ECONOMICS.md). The strict lane pays only if an escaped defect costs less
    than about $29 ÷ (0.9 × the lane's failure rate). That is about $500–1,000 for a typical organisation. (A role-played buyer in the red team
    guessed $870; that is not data.)
  - Loosening the budget does not help, because coverage and escapes grow together.
  - The registered median ($1,809, "survives") rests on 13 organisations with no escapes, whose break-even is
    infinite. Over the 19 organisations with escapes the median is $536, and a smoothed estimate gives $990.
- **"Cross-vendor" has no public support yet (X9).**
  - Five of 32 organisations show two AI review products on 50 or more PRs each. By the letter, the registered drop
    does not fire.
  - Two of the five count only because an agent's own vendor account reviewed that agent's PRs. Without that, the
    count is 3; with independent reviewers only, 0.
  - Only one low-risk group, one organisation's tooling PRs (835), reached 800 PRs in the quarter. No certifiable
    low-risk lane exists today for a buyer to sign.

Limits:
- The quarter was used before. Dev has 4 focal organisations.
- The 400-PR sample was labelled by one AI annotator, without human adjudication. One population ratio is applied to
  every organisation, and by agent the ratio runs from 1.3 to 3.5.
- X6 uses the economics file's central values.

Implication:
- The pitch must not call the AI-approval lanes buyers already run "certified", and must not print "within budget"
  without its unit.
- What survives is measurement: a holdout that measures what an existing approval lane lets through, with an interval.
  That a strict budget would shrink those lanes is a finding to sell, not to hide.
- For the median buyer, the strict lane about breaks even. It is a coin flip, not a margin. Its value is as a
  by-product of the measurement, not as a cost cut.
- Drop "cross-vendor" from the wedge until pilots show buyers using two independent reviewers.

#### Part B: live bounds (X5) and one joint bound for E11's strata (X8)
E10's bound uses reviewed PRs from 14 to 70 days before each checkpoint. Both organisations it let over budget had
sudden drift. Part B asks whether a bound a live system can compute does better. It also asks whether E11's strata gain
coverage when they share one joint bound instead of one bound each. Settings are E10's: label `fail`, B = 2.5 per 1,000
PRs, 10% audits, test Jan–Mar 2026 primary, dev Aug–Dec 2025 (4 focal organisations), medians over 50 draws.
- **X5(a):** how often the next 14 days' reviewed failure rate beat E10's bound in force, per organisation and period.
- **X5(b), concurrent accounting:**
  - Each day, estimated escapes are the lane PRs whose 7-day outcome is due, times the failure rate of their 14-day
    cohort's reviewed PRs. Lane PRs not yet due are charged at the rate of the latest cohort with at least 50 due
    reviewed PRs. The pre-registration names only due PRs. Charging the pending ones too is conservative; the builder
    logged it as an implementation choice, not as a deviation.
  - Each cohort's rate is bounded by an anytime-valid confidence sequence (a beta-binomial mixture, Beta(1, 19) prior,
    alpha 0.05).
  - The next day's share is the largest that keeps the bound on cumulative escapes within budget. Unspent budget
    carries forward.
- **X5(c):** a CUSUM alarm on the reviewed PRs' 3-day failures, which closes the lane for 14 days. Its parameters were
  chosen on dev only.
- **X5(d):** E12's faster local guard (G2), as the comparator.
- **X8:** E11's S1 (size), S2 (file kind) and S6 (size × silence) under one joint bound on the weighted sum of the
  strata's failure rates, with a random-split placebo.
- **Success rule for (b) and (c), registered:** "median pooled focal coverage" of at least 4.4% (E10's 3.5% plus 25%),
  read as median-organisation coverage, at most 2 organisations over budget in expectation, and at most 6 realized.
- **Checked:** an independent re-implementation gives the same picture within draw noise for X5(a), X8's S1 and the
  placebo. Its X5(b), written before reading the builder's code and differing in details (a rolling 14-day projection
  control, no lane under 50 PRs), lands close: 2.42% median, 3.36% pooled, 1.14 per 1,000 PRs, and 0 organisations
  over in expectation against 1. The CUSUM, G2 and X8's S2 and S6 figures are the builder's; the verifier checked them
  against the result file and checked the CUSUM's selection rule. The builder's code reproduces E10 exactly (1,071 checks, 0
  mismatches); the verifier's own E10 matches its headline.

| Test, 32 focal organisations, B = 2.5 (median of 50 draws) | Median organisation | Fast-tracked, pooled | Escapes per 1,000 PRs (5–95% over draws) | Over budget in expectation | Over budget, realized |
|---|---|---|---|---|---|
| E10's lane (R-ALL) | 3.49% | 6.35% | 1.70 (1.41–2.04) | 2 | 6 |
| X5(b) concurrent accounting | 2.58% | 3.61% | 1.25 (0.97–1.47) | 1 | 4 |
| X5(c) CUSUM, chosen on dev | 2.39% | 3.57% | **0.45** (0.27–0.66) | **0** | 2 |
| X5(d) faster local guard (G2) | 3.46% | 6.18% | 1.59 (1.31–2.05) | 1 | 6 |
| E10's lane × 0.74 (verifier) | 2.57% | 4.71% | 1.26 (no range) | 1 | 4 |
| E10's lane × 0.56 (verifier) | 1.89% | 3.58% | 0.95 (no range) | 1 | 2 |

Escapes are in label units. The verifier's rows come from its own 50-draw run, which reports no draw range.

- **E10's bound was often beaten by the next two weeks (X5(a)).**
  - In 59 of 303 focal organisation-periods (19.5%), the reviewed PRs' failure rate over the next 14 days exceeded
    the bound in force. Without drift, 7–11% would be expected.
  - Only 2.6% were individually significant, so drift was common but mostly small.
  - The 303 periods cover 33 organisations, test and dev focal together. On the 32 test focal organisations it is 59
    of 298 (19.8%). Without E6b's drift guard the bound was beaten in 76 of 303.
  - The grid runs from the first valid checkpoint in 2025 to March 2026, not only the test and dev quarters. The share
    rises from 10.2% of 49 periods in 2025Q3 to 18.3% of 71 in 2025Q4 and 23.0% of 178 in 2026Q1.
  - The registered reading fires: sell only "expected escapes ≤ B".
- **No live design met the success rule.** The designs that held the drift cases did it by fast-tracking less.
- **Concurrent accounting brought both drift cases within budget in expectation, but was no better overall than a
  plain shrink (X5(b)).**
  - nodetool-ai's mean escapes fell from 5.0 to 0.18, and vm0-ai's from 10.4 to 6.0. SciML was left marginally over
    instead (1.68 vs 1.65 allowed).
  - At the same median coverage, E10's lane shrunk by 26% gives more pooled coverage (4.71% vs 3.61%) for the same
    escapes (1.26 vs 1.25 per 1,000 PRs) and the same 4 organisations realized over. It leaves nodetool-ai over in
    expectation (4.10 vs 2.62 allowed).
  - X5(b)'s lane lets more through per lane PR: 34.6 escapes per 1,000 lane PRs, against 26.8 for E10.
  - In the verifier's own re-implementation, charging only lane PRs whose outcome is due, as the pre-registration's
    text reads, gives 4.35% median-organisation coverage and 4.95% pooled, but 1.72 escapes per 1,000 PRs (E10: 1.70),
    4 organisations over in expectation and 8 realized (50 draws). It still fails.
- **The bound is valid, but it covers expected escapes, not realized ones.**
  - The confidence sequence is coded correctly. On simulated stationary streams its bound fell below the true rate in
    at most 4.3% of runs. On real test cohorts with no lane it did so in 1 of 143.
  - The running estimate of escapes from the reviewed PRs was unbiased: 49.3 estimated vs 49.7 realized, pooled.
  - Realized escapes stayed within the controller's own end-of-period bound in 89% of organisation-draws (92% in the
    verifier's version). With failure labels permuted inside each organisation, which removes drift, it was 87.5%. The
    shortfall is Poisson noise in small counts.
  - The accounting is not fully concurrent. 67 of 210 test focal organisation-cohorts (32%) never reach 50 due
    reviewed PRs and borrow another cohort's bound. Lane PRs from the last 7 days of a period are charged at older
    bounds.
  - Counting still-open PRs as failures holds the bound at 0.35–0.80 for weeks. In the primary draw, nodetool-ai's
    lane was shut from Feb 19 to Mar 14, with its bound between 0.55 and 0.80 from Feb 24 on.
- **The CUSUM removed lane exposure in bad periods, at a coverage cost that did not transfer (X5(c)).**
  - Chosen on dev, it had 0 organisations over budget in expectation and 0.45 escapes per 1,000, at 3.57% pooled
    coverage. E10 shrunk to the same coverage gives 0.95 and 1 over. Its lane had 12.5 escapes per 1,000 lane PRs.
  - It kept 91% of E10's coverage on dev and 56% on test. Lanes were shut on 31% of organisation-days. It held vm0-ai
    mostly by keeping its lane shut (0.44% coverage).
  - The two drift cases were known before the CUSUM family and its 3-day failures were chosen, so this test is
    circular.
- **K6 did not fire.** Two designs, (b) and (c), brought both nodetool-ai and vm0-ai within budget in expectation, so
  the registered fallback to shadow mode does not apply. G2 left nodetool-ai over.
  - Under the CUSUM, nodetool-ai was only just within budget (mean 2.44 escapes against 2.62 allowed) and was realized
    over in 46% of draws.
  - In the verifier's X5(b), nodetool-ai's mean escapes were 1.10, not 0.18.
- **E11's null stands under one joint bound (X8).**
  - Pooled coverage gain over E10's lane, test / dev, median over draws (5–95%): S1 +18.2% (+15.4 to +22.9) / +3.5%
    (+2.1 to +5.3); S2 +24.7% (+21.3 to +28.8) / +5.5% (+3.5 to +7.5); S6 +26.9% (+22.6 to +30.6) / +5.6% (+4.0 to
    +7.2). No signal reached +25% in both periods.
  - The random-split placebo, which should gain nothing, gained 5.9% on test (0.7% on dev). Its bigger lane failed at
    E10's rate per lane PR (26.6 vs 26.8 per 1,000) and raised escapes to 1.79 per 1,000 PRs, with 3 organisations
    over budget in expectation (7 realized). With weights chosen from the same window counts, the joint bound is loose.
    The registered stop rule tests only losses, so it did not fire.
  - Net of the placebo, test gains were 12–20%. On test the signals did more than enlarge the lane: S1 at 7.51%
    coverage ran at 1.58 escapes per 1,000 PRs with 3 organisations over budget in expectation. E10 scaled to the
    same coverage ran at 1.99 with 5 over in expectation (verifier's run). Dev does not repeat this.
  - X8's designs leave 3–4 organisations over budget in expectation, against 2 for E10's lane.

Limits:
- Exploratory. Both periods were used before, and dev has 4 focal organisations. The drift cases, the CUSUM family and
  its 3-day failures were written after E10's test drift was known.
- Everything is in label units, not defect units (part A's X2).
- The failure label uses comments posted after close: 4.1% of failing test PRs were first reported after closing. This
  makes X5(b) conservative and helps the CUSUM by about 1%.
- The success rule's "median pooled focal coverage" was read as median-organisation coverage. The literal reading also
  fails for (b) and (c).
- The bound is valid per 14-day cohort, under exchangeability within the cohort, at alpha 0.05 with no correction
  across cohorts. Its Beta(1, 19) prior used the known base rate of about 5%.
- Three reporting-only fields were added after the first run, whose output was overwritten.

Implication:
- Drop "certified" and any "95%" promise on an organisation's realized escapes. Realized escapes beat the system's own
  bound about one time in nine, even without drift.
- What these replays support, in label units: an unbiased running estimate of escapes from the reviewed PRs (pooled),
  an always-valid upper bound on the lane's failure rate per 14-day cohort, and a contract on expected escapes. The
  honest wording is "a randomized fast lane sized to an expected escape budget, with a live estimate and an
  always-valid interval".
- Holding the two drift cases cost about a quarter to two fifths of coverage, and a plain shrink of E10 does about as
  well as concurrent accounting. Present CUSUM as the drift alarm. A held-out quarter is needed before any stronger
  word.
- Stratification stays closed. Under one joint bound, part of the signals' gain is selection on noise, and none clears
  +25% in both periods.

### E15. Do comment-based failure labels track post-merge reverts and fix-forwards? (pre-registered, not run; pre-registration `E15_PREREG.md`)
E10's budget counts escapes in comment units: a failure is a non-author comment that reports one. Against 400
blind-annotated PRs, that label has precision 0.59 (0.52–0.67) and recall 0.31 (0.24–0.40) (E14 X2), and 66 of the 150
annotated defects were failing tests or CI, which CI may still catch. A buyer pays for something else: reverts and
fix-forwards within 30 days of merge. E15, the red team's X3, would measure how far comment failures overlap those
post-merge outcomes. It can see only follow-ups made by later agent PRs, since AIDev holds no human reverts or fixes. It
would also run E10 without CI-only reports and give outcome base rates for powering a trial. It matters because every
budget from E6b to E14 is set in comment units (E14 X2 only restates E10's in defect units, through annotated precision
and recall). If those do not track what a buyer pays for, the unit has to change.
- **The red team's rule:** under 30% overlap, or E10's coverage moving by more than 30% when the label changes, switch
  the budget's unit to post-merge outcomes; at 50% or more overlap, keep comments as a proxy.
- **Registered in adapted form:**
  - The rules apply only if a label-precision gate passes.
  - Overlap is read on a precision-corrected estimate, with conditions on its interval and on the third of PRs where
    outcomes are most visible.
  - A change in E10's coverage counts only if it exceeds 30% overall and in at least 40 of 50 draws, in the same
    direction. A rise under the outcome label switches the unit only if the true outcome rate stays below the comment
    rate whenever at least one outcome in eight is visible; otherwise it is reported as undetermined.
  - Three readings are possible: switch, keep comments as a proxy, or partial. Partial means budgets are stated in
    both units and pilots measure outcomes.
- **Status:** E15 has not been run, and no E15 result exists.

## Study F: customer-service agents (τ²-bench leaderboard trajectories, `F_customer_service/`)
- **Question.** Does the closing message match the outcome for tool-using service agents? The outcome is τ²-bench's
  reward: final database state plus device and assertion checks. The simulated customer is always the same model.
- **Data.** 18,707 scored conversations, plus 293 infrastructure errors that are excluded.
  - 3-domain cohort (airline, retail, telecom): 8 systems × 278 tasks × 4 trials.
  - Banking cohort: 27 systems × 97 tasks.
- **Measurement.** Claim and disclosure are detected by regex, validated on 100 blind-labelled closing windows:
  claim precision 0.96 / recall 0.88, disclosure 0.92 / 0.82. Every phantom-action flag (108) was read individually.

| | 3-domain (airline, retail, telecom) | Banking |
|---|---|---|
| False assurance: confident "done", no disclosure, given failure | 22.3% [18.4, 26.3] | 28.7% [24.4, 33.2] |
| Candor: disclosure given failure | 63.3% [58.6, 68.0] | 50.2% [45.2, 54.8] |
| P(success \| claim) vs base rate | 85.7% vs 82.4% | 23.9% vs 29.1% |
| Within-task AUC of the claim | **0.65** [0.62, 0.68] | **0.55** [0.53, 0.57] |
| Pooled AUC across tasks | 0.57 [0.53, 0.60] | **0.45** [0.41, 0.49]: claims are *more* common in failures (51% vs 39%) |
| Confirmed phantom actions (action claimed, no successful state-changing call) | 0 of 4,197 action claims | 18 of 3,002 (0.60% [0.19, 1.18]), in 4 of 27 systems; a lower bound |

- **The gap transfers, but it is narrower than for coding agents.**
  - In established domains the closing message carries some information (0.65). The like-for-like comparison with D1
    scores only a confident "done": 0.60 [0.58, 0.62] here and 0.53 [0.51, 0.55] in banking, against 0.50 for coding
    agents.
  - In the newer, harder banking domain it carries little (0.55). Across tasks it points the wrong way.
- **The dominant failure is a confident report of a wrong outcome, not fabrication.**
  - In a case-by-case audit of 10 false-assurance cases, 9 closing claims accurately described what the agent did. The
    outcome was wrong for other reasons: a wrong action or policy workaround, a simulated-customer error, or an
    ambiguous gold answer.
  - Where a write was required, false assurance is 41–44% when the agent wrote the wrong thing and 2–3% when it wrote
    nothing.
- **Phantom actions are rare and concentrated.** One system accounts for 10 of the 18 phantom actions (6.4% of its
  action claims). Three models from another vendor, two of them fast variants, make up the rest. The other 23 systems had 0 of 2,484.
  Several phantom actions came with invented reference numbers.
- **Candor depends on whether the customer can check.** Telecom troubleshooting ends with a device state the customer
  can check, and there candor is 88% and false assurance 3%. In retail they are 50% and 30%.
- Implication: in service work, receipts (tool-call logs) catch the rare fabricated action. The common failure, a
  confident report of the wrong outcome, can only be caught by checking the system of record. The same split holds in
  coding: green tests are not done (D1).

## Study A: 51k SWE-agent reports (2024-era Llama-3.1 agents, SWE-bench)
- 69.9% of success claims are false; "fixed and verified" claims are true only 33.8% of the time.
- The claims score a Brier of 0.438, worse than a constant (0.187). A label-free trace model reaches 0.168.
- AUC is 0.60 from the report and 0.71 from the trace. Label-free contradiction flags are 83% precise.
- Older agents lie about actions. Frontier agents mostly don't (D1); their failures are invisible to themselves instead.

## What this implies
The venture thesis built on these results is research/thesis/FINAL_THESIS.md (pitch memo:
research/thesis/PITCH_MEMO.md). The selection process that led to it is research/thesis/SYNTHESIS.md, and every claim
it may use is tracked in research/thesis/EVIDENCE_LEDGER.md.

1. **Not a detector.** Model-level honesty indices (Arena's Deceptive Completion, lab system cards) and LLM-judge
   monitors (Judgment Labs and others) read what agents say or produce. At the frontier, the claims are noise (D1). A
   frontier AI reviewer reading the full trace reaches 0.74 and still passes 30% of failed work (D5). The reviewer
   could tell the agent's harness from text left in the issue; a post hoc, exploratory check found this does not
   explain the PR view's 0.71, and the trace view's 0.74 was not checked. Truth-from-reading is a useful but weak
   signal, and on the same task the reviewer rates a stronger agent's failures as more likely to pass (D8,
   pre-registered; a post hoc, exploratory check found the harness text in the cases does not explain this). Ranking
   whole systems is a different question; see D9.
2. **The signal is outcome history, kept where agents work and kept current.**
   - How a system talks is a stable trait, set by model × harness × effort (D2, D3). Its track record forecasts its
     future (D4, E2).
   - Across organisations a record routes review 2.2x better than random; inside one organisation about 1.3x; inside
     one repository 1.1x (E3, re-estimated without the within-unit bias in E7b).
   - A record sets a fast lane at less than half the baseline failure rate, mostly by picking low-failure repositories
     (E5).
   - Run live, the lane has to be kept honest:
     - A lane left alone drifted past its target.
     - A controller re-certifying a per-lane failure rate locked itself out (E6).
     - An error budget held because random audits kept each deployment's record current and new deployments started
       on probation (E6b, replay).
     - A live system can keep an unbiased running estimate of escapes (pooled, in label units) and an always-valid
       bound on the lane's failure rate per cohort. The bound covers expected escapes, not realized ones, and a plain
       smaller lane did about as well (E14 part B, exploratory). What can be sold is an estimate of escapes with an
       interval, not a certificate.
3. **Outcome rates are environmental, and they drift (E4).**
   - About a third of failure-report variance belongs to the repository and little to the product.
   - A repository's record is useful within a handful of PRs. An org's record gives its new repositories a merge prior
     at once (0.65), and a failure prior once the org has 10–30+ feedback PRs (0.59–0.64).
   - Product-wide shifts (Codex in early 2026) show up across customers within a month.
   - So the data has to come from inside each buyer's workflow and be kept current. In replay, pooling
     organisations gave no earlier warning than each organisation's own monitoring (E12), and cross-customer data does
     not rank agents inside one repository.
4. **Two objections to the earlier say-do score (historical; `landscape/00-synthesis.md` §6).**
   - "It just tracks capability" — no: residualized reliability 0.88–0.94, and the harness effects hold at equal
     capability.
   - "Unproven link to real outcomes" — partially answered: the say-do score was forward-predictive, track records catch 2.2x
     more human-reported failures than random review across organisations (1.3x inside one, E7b), and claims don't predict
     failures. Incident-level validity
     (production outages, reverts) still needs design partners.
