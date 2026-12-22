# Mainprise: the venture thesis

*10 December 2026. Each number carries its unit and source: a section of [`research/RESULTS.md`](../RESULTS.md), an ID
in [`EVIDENCE_LEDGER.md`](EVIDENCE_LEDGER.md) (such as L-E10-2), a [landscape note](../landscape/) or
[`ECONOMICS.md`](ECONOMICS.md). RESULTS.md and the audits it cites govern. Public data only; no customer pilots, no
revenue. Study E's lane results are exploratory replays (RESULTS.md marks E7, E7b and E9 pre-registered); in all of
Study E a "failure" is one a human reported in review. No post-merge outcome has been measured (E15 is pre-registered,
not run). The red-team seats and judging memos cited here are internal role-play exercises, not interviews with buyers
or investors. Claim Check, the free check that README.md and PITCH_MEMO.md (13 Dec 2026) call the
wedge, came after this thesis and is not covered here.*

## 1. The thesis in three sentences

1. Companies now let AI approve agent-written pull requests (PRs); at least six that published figures (one post now
   offline) let AI approve 19% to over 60% of their PRs or merges without a human. In searches of 9–10 Dec 2026 we
   found no approver vendor that publishes a post-merge escape rate for its own approvals, and no product that measures
   these lanes with a random holdout run by someone other than the lane owner (note 15 §1, §4, §5).
2. Mainprise sends a verifiable random share of a buyer's existing lane to human audit and reports escapes per 1,000
   lane PRs as estimates with intervals in stated units, never certificates. In an exploratory replay of a random lane
   with live accounting (E14 X5(b)), escapes estimated from the still-reviewed PRs matched realized escapes, pooled
   over 32 organisations (49.3 vs 49.7, label units; L-E14-10), a check of the implementation, since randomization
   makes the estimate unbiased by design; but none of the 32 organisations with 500+ agent PRs in the quarter could show, with a holdout of
   10% or less, that a stand-in approver lane of 20% of its PRs stays under 5 escapes per 1,000 of its agent PRs in
   label units (0 of 32; L-E14-2).
3. The same randomizer could then run neutral, outcome-graded trials of agent products for the owner of agent spend.
   That case rests on production, where no hidden tests exist (on benchmark tasks, agents' own receipts and claims
   mis-ranked them; L-E13-5, L-E13-6), and on independence as a design property, not on AI judges failing, which D9
   did not show (L-D9-1). Wedge B is unsized (§8).

## 2. The problem buyers have now

AI approval is now a product: since 28 Oct 2026 Copilot's approval counts toward required reviews once an admin turns
it on (it is off by default), and Dash0 and Qodo released approval products on 18 Nov 2026 (note 15 §1–2). Intercom
auto-approves 19.2% of its PRs (over 93% are agent-driven), PostHog's approver about 20% and Rewind's about 40%; 46%
of Dash0's merges skip human review; Vercel reported 58% in its largest monorepo, in a post that now returns 404; and
Customer.io reports "over 60% of all PRs" on an undated page (note 15 §4). At the median Jellyfish customer AI was the
only reviewer on 0.9% of merged PRs; at its "leading" ones, 12.8% (November 2026; ECONOMICS §1).

What gets measured stops at merge: GitHub's "no later human change request" and Dash0's "agreement with humans", where
"a decision nobody responds to counts as agreement" (note 15 §1). We found no vendor publishing a post-merge escape
rate for its own approvals (searches of 9–10 Dec 2026; absence from public pages is not proof). In a LeadDev survey
(n=377), 22% track escaped defects (note 15). Auditors test that an approval exists, not that the code was right. At
one fintech, 71 of 263 gated merges (27%) rested on an approval an agent cast through a human's account (note 15 §6).

Measuring a lane without bias needs randomization. The approver picks its lane, so lane and reviewed PRs differ, and
nobody reviews lane PRs, so pre-merge proxies miss their escapes. In replay (exploratory), stand-in approval lanes of
20% of PRs let through 10–16 escapes per 1,000 of the organisation's agent PRs in label units when the lane's failure
rate is taken among its PRs with human feedback, the registered unit, or 4–8 when it is taken over all lane PRs (one
stand-in, at 4.0, is then under 5), against strict budgets of 2.5–5 per 1,000 agent PRs (L-E14-3). Per lane PR, the
unit Mainprise reports, they failed at about 22–46 per 1,000, or 54–89 per 1,000 lane PRs with feedback (median over
organisations; E14 X1's [`redteam_checks.json`](../studies/E_agent_prs_in_the_wild/results/redteam_checks.json)). The
top of each range is a random lane kept for reference; the others are stand-ins ranked by signals known before review,
not any vendor's approver, and the label is a review comment.

## 3. What we found: the evidence ladder

**1. Self-reports** (Study D: 52 publicly available coding-agent configurations, 30 models in 6 harnesses, run on one
public benchmark of 221 fresh 2026 tasks with hidden tests; 27,348 runs. Rungs 1 (except its 145k-PR figure, from
Study E), 2 and 6 and the D5 and D8 parts of rung 3 rest on this one dataset; D9 uses its Python cohort. None of it
is a buyer's production.)
- A confident "done" predicted hidden tests at chance: within-task AUC 0.50 (L-D-1). With "done", a tests-pass claim
  and green own tests, hidden tests still failed in 44.6% of 7,809 runs (L-D-3); 28.5% where the task spelled out
  the interface (L-D-4).
- A system's record predicts later outcomes (AUC 0.64–0.77) better than its words (0.53–0.60; L-D-8). In 145k agent
  PRs that drew human feedback, "tests pass" claims came with 1.8 points more human-reported failures on the original
  regex label (base 10.3%; +2.1 on the most precise label, +0.2 to +0.5 on third-party reports; L-E1-1).

**2. Receipts.** In bake-offs of 25–100 fresh tasks, picking the better of two systems by their own test receipts was
wrong in 49–50% of comparisons (49% at 50 tasks even when the two were at least 10 points apart, against 11% for hidden
tests); hidden tests were wrong in 15–19% (L-E13-5; E13 was pre-registered on data used before, so it is
exploratory). Picking by completion claims was wrong about 4 times in 10, against 2–3 in 10 for hidden tests on the
same pairs (L-E13-6). Limit: benchmark tasks, not a buyer's
repositories.

**3. AI review.**
- A frontier AI reviewer, blind to outcomes, reached AUC 0.71–0.74 on fresh tasks and passed 28–30% of failed
  completions (200 cases per view; L-D5-1).
- Pre-registered (D8; 138 tasks, 457 cases): it rated a strong agent's failed PR 7 points more likely to pass than a
  weak agent's failure on the same task (0.41 vs 0.34, p<0.001; L-D8-1). It was also fooled by 40% vs 29% of those
  failures (exact p=0.008; L-D8-2), a fragile result (see limits).
- In public PRs, an AI reviewer's silence before any human spoke lowered the failure-report rate only from 6.89% to
  6.40% (−0.49 points [−0.84, −0.12]; observational, computed by E9's independent check; L-E9-3).
- Limits: one reviewer model family, one prompt; without that family's systems, H1 held but the fooled gap was not
  significant. Stronger agents' failures may be nearer misses. The reviewer could tell the harness: its text sat
  in 119 of 200 D5 and 319 of 457 D8 case files, and in D8 it tracks tier (all weak-tier systems are swelike-family)
  ([`harness_cue_verify.md`](../studies/D_deployed_agents/audits/harness_cue_verify.md)). Post hoc, exploratory: H1
  would lose p<0.05 only if runs with the harness text were scored at least 8.3 points lower for it, and H2 at 5
  points; D9 measured 1.4 to 2.1 points. H2 is fragile: D8's own interval for that gap reaches 6.9 points, and at 5
  points or more H2 falls to 23 vs 14 discordant tasks (p = 0.094; L-D8-6). Post hoc, exploratory: in D5 the reviewer
  picked the passing run in 65% of pairs whose two runs share harness-text status (0.52 to 0.77), and in 79% of pairs
  that differ (0.67 to 0.89), whichever run carried the text (L-D5-6). The trace view's 0.74 was not checked.

**4. Outcome records** (Study E). Pooled across deployments, a deployment's record predicted human-reported failures
at AUC 0.72, against 0.61 for the PR's claims, but 0.52 within one repository (L-E2-1); inside one organisation the
riskiest 20% by record held 1.33x random [1.21, 1.42], about 1.25x for the typical large owner (owners with at least 2
deployments and 5 failures in the evaluation half of a random split; pre-registered; L-E7b-3). Records route a little;
they do not measure a lane.

**5. Randomized lanes** (E10, E14; replay of one public quarter).
- A random fast lane sized by each organisation's still-reviewed PRs opened in all 32 large organisations: 6.35% of
  PRs pooled, 3.5% for the median organisation (L-E10-2). Lane PRs failed at 0.98 times the reviewed PRs' rate, so
  the reviewed PRs work as the lane's control group (L-E10-5).
- Averaged over 50 audit draws, it kept escapes within budget, in label units, in 30 of 32 organisations, against 22
  for a network lane; in the median draw 6 of 32 went over (11 on the primary draw) (L-E10-4). If the precision and
  recall measured against one AI annotator's blind labels of 400 PRs apply to lane PRs, its pooled 1.70 escapes per
  1,000 agent PRs in label units are about 2.3 (bugs and failing tests) to 3.3 (any reported defect) per 1,000 in
  defect units, against a budget of 2.5 (L-E14-5).
- In a live-accounting version of the lane (E14 X5(b)), escapes estimated from the still-reviewed PRs matched realized
  escapes, pooled over 32 organisations (49.3 vs 49.7, label units; L-E14-10). Randomization makes such an estimate
  unbiased by design; the replay checks the implementation, not any one organisation. The lagged bound was beaten by
  the next two weeks in 59 of 303 organisation-periods (19.5%; L-E14-9).
- Limit: this lane ignored any approver (L-E10-5); real approver lanes are selected. A holdout of an approver's lane
  has not been run on any organisation's outcomes; the prototype's demo (§4) is a replay.

**6. Judges ranking agents** (D9, pre-registered: 14 Study D systems, 110 tasks).
- Under the pre-registered rule, an AI judge ranked these 14 coding-agent systems about as well as hidden tests: at 50
  tasks per bake-off it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests on the same
  runs. The 10.1-point excess is not distinguishable from zero (task-bootstrap 95% CI −3.0 to +21.1 points). The test
  could not separate the two; it did not show them equal. By the registered definition the excess is material, which
  is moot because H1 failed.
- The judge ranked systems better than the agents' own test receipts: at 50 tasks receipts picked the worse system in
  48.9% of non-tie pairs and the judge in 23.5% (difference +25.4 points, 95% CI +4.0 to +40.9). Resampling systems
  instead of tasks gives −4.2 to +46.2, so this depends on the systems compared.
- Hidden-test errors fell faster with bake-off size than the judge's. From 25 to 50 tasks, hidden-test wrong picks
  fell from 21.5% to 13.4% and the judge's from 26.6% to 23.5% (difference +5.0 points, 95% CI +0.8 to +7.0). This is
  consistent with a systematic part in the judge's errors. At 100 tasks the judge still picked the worse system in
  19.4% of non-tie pairs, against 5.7% for hidden tests (descriptive).
- Limits ([`D9_verify.md`](../studies/D_deployed_agents/audits/D9_verify.md)): reviews were blind to system, model and
  outcome, not to harness class (630 of 660 swelike-py cases marked). The judge scored those runs 1.4–2.1 points lower
  at equal outcome; without that gap H1's lower bound is −1.2 to −0.5 points, so H1 still fails, narrowly. 742 of
  1,540 cases (48%) came from a registered re-review round by 15 fresh reviewers after a usage limit, about 2 points
  higher, with unchanged discrimination and no effect on H1–H3. 388 cases (25%) were scored by a reviewer who had seen
  another run of the same task, against the registered batch rule; no effect was detectable. Scope: 14 python-cohort
  systems, 110 tasks with hidden tests, one reviewer model family, one prompt.

**Across the ladder.** Study E's label is a non-author review comment: precision 0.59 (0.52–0.67) and recall 0.31
(0.24–0.40) against blind annotation of 400 PRs by one AI annotator, without human adjudication (L-E14-4). No label in this program has a human
reference yet; the pilot's 200-PR check (K5) would be the first. E15 will test the comment label against reverts and
fix-forwards. Lane results replay one public quarter reused across 40+ designs (red team attack 11). Private
repositories are absent.

**What is new and what is known.** Known before this program: agents overclaim (Transluce found overselling in 34.7%
of real coding sessions, August 2026; METR's May 2026 report says models "overclaim often"; note 05). LLM judges are
fallible and biased (CALM, JudgeBench, CodeJudgeBench), and a judge no more accurate than the model it grades cannot
cut the ground-truth labels needed by more than half (Dorner et al.; note 17). Evaluators are fooled more by optimised
work: after RLHF, time-limited human evaluators' false-positive rate on wrong APPS programs rose from 29.6% to 47.9%
(Wen et al., 2024; note 17). The sampling and sequential statistics are classical (§7). New as far as our searches
found (notes 05 and 17; searches cannot prove absence): a ground-truthed census of completion claims across 52 systems
(D1), and a capability-stratified test of an outcome-blind AI reviewer on natural coding-agent failures (D8; we found no
prior test). We did not search for prior work on ranking agents by receipts, claims and an AI judge (E13, D9), or on the
track-record bias E7b corrects (the ranking analogue of Nickell bias, a known econometric bias), so we claim no novelty
for them.

## 4. The wedge

**A, the first paid product: a verifiable randomized holdout on the lane the buyer already runs.** The measurement product sits
beside any approver, holds no write scope, and never approves, blocks or merges.
- Day 1: an approval ledger and backfill from review metadata: each approval and the account that cast it, with
  listed AI reviewer bots identified. Detecting an agent that approves through a human's account, the fintech case in
  §2, is untested: the prototype counts such an approval as human, and X11, a $0 count of how often this happens in
  public data, has not run (NEXT_EXPERIMENTS §1.2).
- Day 30: a shadow estimate. From a committed seed, a random share of AI-approved PRs goes to human audit by the
  buyer's engineers. Designations are commit-reveal HMAC-SHA256 under a configuration hash published to the control
  owner and the auditor. The buyer does not hold the seed unless the period names a public beacon round; otherwise
  Mainprise or the auditor holds it, because whoever holds it knows every designation in advance. After the period,
  anyone with read access to the lane's PRs and the revealed seeds can re-derive every designation; for a private
  organisation, independent verification needs the auditor's own read access.
- Each quarter: the Running Fix, for the owner of the change-management control and the auditor: escapes per 1,000
  lane PRs with exact and always-valid intervals, in stated units. Lane-against-control and per-approver figures are
  descriptive. Estimates, never certificates.
- Optional, and a separate install: a randomized fast lane sized to an expected escape budget, with a live estimate and
  an always-valid interval (L-E14-11), and a CUSUM drift alarm (L-E14-13; its replay test was circular). It would gate
  merges through a required check (`checks:write`) and need an approval mechanism the buyer owns, since GitHub has no
  approval API (red team attack 10). It needs its own security review, and its feasibility is untested until the
  required-check spike runs (NEXT_EXPERIMENTS §1.3). Realized escapes cannot be promised for any one organisation.

**At a buyer's volume** (plan arithmetic; NEXT_EXPERIMENTS §2.4–2.5).
- At 5,000 agent PRs a quarter (K3's threshold), a 20% lane and a 10% holdout give about 100 audits a quarter; at
  10,000, about 200. One quarter at 10,000 tells a lane at 5 escapes per 1,000 lane PRs from one at 50, not from one
  at 10, in any unit. At 5,000, a quarter with no escape still leaves an upper bound of 36 per 1,000 lane PRs.
- Lane against control: at 200 audits in each arm, a lane failing at 20 per 1,000 audited PRs against a control at 10
  is detected with power about 0.13. Per-approver counts are smaller still.
- Budgets in this research are escapes per 1,000 of the organisation's agent PRs; the Running Fix reports per 1,000
  lane PRs. For a lane of 20% of PRs, 5 per 1,000 agent PRs is about 25–28 per 1,000 lane PRs (5 ÷ 0.2, or ÷ 0.18 with
  a 10% holdout). The stand-ins of §2 failed at about 22–89 per 1,000 lane PRs in label units, depending on whether all
  lane PRs or only those with human feedback are counted.
- So one quarter can flag a lane running several times over a strict budget, which serves the decision to narrow or
  roll it back. Showing that a lane meets a budget needs high volume and a lane far below it: for a budget of 2.5 per
  1,000 agent PRs, only at about 40,000 agent PRs a quarter (NEXT_EXPERIMENTS §2.4). In public data no organisation
  could show it (L-E14-2).
- The audits are the buyer's engineers' time: at $50 (a normal review) to $210 (a deep audit) each (ECONOMICS §3–4,
  assumptions), 100–200 audits cost about $5–42k a quarter, on top of the fee.

**Units.** The target is post-merge outcomes: 30-day reverts, fix-forwards, linked Sev2+ incidents. Research numbers
are in comment-label units; until E15 and a pilot check the labels, reports give both.

**Security and data.** The measurement runs as a self-hosted command-line tool or container inside the buyer's
perimeter, under the buyer's own fine-grained, read-only GitHub token; Mainprise staff hold no token. It needs Pull
requests: read, plus Commit statuses: read and Checks: read for the red-main check. Contents: read is optional where
GitHub allows (on private repositories it may be needed to list a PR's commits); it is a code-read permission, and
without it reverts pushed straight to main are missed. The fetcher downloads PR bodies and commit messages, extracts PR
references and SHAs, and drops the rest. It keeps PR titles, the first line of each main-branch commit message, PR
references and commit SHAs, review states, account logins, repository ids, timestamps and CI check names and states,
never code or comment bodies (prototype README). Only the lane's PR keys and merge times (for designation and
verification), the designation file and aggregate reports leave the perimeter. Reports and the default ledger export pool
human approvers (done 22 Dec); per-account exports need an explicit flag, and raw inputs still hold logins, so they
stay inside ([pilot security notes](../../docs/PILOT_SECURITY.md)). The token's scopes can reach more
than the fetcher reads, so token handling stays with the buyer. Today the fetcher reads one repository per call, makes
at least two extra API calls per closed PR and has no rate-limit handling, so an organisation-wide 90-day backfill
needs a loop and is untested at that scale.

**The prototype in [`mainprise/`](../../mainprise/) today** implements the measurement layer: the commit-reveal
holdout and verifier; a 30-day revert, fix-forward and red-main label from PR metadata; exact and anytime-valid
intervals; the approval ledger; and the Running Fix. It makes read-only GitHub calls, keeps no code or comment text,
refuses any word starting "certif" and prints no rate without units. Its 48 tests pass. The demo replays public data
(the microsoft organisation's merged agent PRs, AIDev Oct–Dec 2025, treated as if an AI-approval lane had admitted
them; 10% simulated holdout): 131 of 1,368 lane PRs designated, 9 escapes on a stand-in audit label, 68.7 per 1,000
lane PRs in audit units (95% interval 31.9–126.4). 85.7% of those PRs had a human approval, and Copilot's reviewer
approved none of the 679 it reviewed, so this is not an approver's escape rate. No organisation has run it.

**B, the venture story: neutral randomized outcome trials for agent spend.** The same randomizer assigns work between
agent products, models or effort settings, graded by outcomes such as cost per merged PR with no revert or follow-up
fix. The budget would be agent spend. The only figure for one buyer's agent spend, about $1–1.5M a year, is a guess by a
role-played buyer in our internal red team ([`vp_eng_buyer.md`](redteam/vp_eng_buyer.md)), not a real buyer's number; it is the buyer's spend,
not Mainprise revenue. Wedge B has no price beyond a candidate assumption ($15k for an advisory trial, $40–60k a year
for continuous trials; [`candidates/T5_wildcard.md`](candidates/T5_wildcard.md) §10) and no market model (§8).
- On benchmark tasks with hidden tests, ranking agents by their own receipts was wrong about half the time, and by
  their completion claims about 4 times in 10 (L-E13-5, L-E13-6). Production has no hidden tests to fall back on.
  Self-reports have not been tested as graders there.
- In all six public organisations with 1,000+ agent PRs in Q1 2026 and 50+ from a second product, merge rates
  differed by at least 4 points inside the same repositories. In three of them the second product had only 54–159
  PRs. In every one the main product merged 6–33 points less, whichever product was main, which fits how teams use
  each agent as well as a quality gap. Assignment was not random, so this is not a causal agent effect (L-E13-2).
  Wedge B's primary outcome stays unvalidated until E15 and an outcome-unit re-ranking separate workflow from quality
  (NEXT_EXPERIMENTS §1.8).
- Independence: a buyer choosing between vendors should not have one vendor's model grade them. In the D9 audit's
  words: "The case for outcome-graded trials therefore rests on production settings, where hidden tests do not exist,
  and on independence. It does not rest on this bake-off showing that AI judges fail." Public data cannot show that
  vendors' reviewers are softer on their own agents: PRs that only the vendor's own reviewer passed drew failure
  reports 2.6 points less often than PRs that only another reviewer passed (95% CI −11.8 to +6.0), and the test cannot
  detect differences under about 10 points (L-E9-7). Independence is a design property buyers and auditors may
  require, not a measured defect of vendor judges.
- Limits: a quarter-long 50/50 trial at those organisations' volumes detects about a 5-point merge-rate difference
  (L-E13-4). Failure-report gaps vanished without operators' own comments (L-E13-3). The product explains about 6% of
  failure-report variance, the repository about a third (L-E4-1). E13 passed narrowly, mostly on merge rate (L-E13-1).
  No trial has run at a buyer.

**From A to B.** Same randomizer, seeds, label, ledger and organisation, but usually a different budget owner: agent
spend sits with the platform lead or the VP of Engineering, not with the owner of the change-management control.
Assigning tasks instead of holding out approvals needs a dispatch hook and that owner's consent. The first trial would
run inside a wedge-A pilot. The test: if fewer than 2 of the first 3 wedge-A pilots have a dispatch hook and an
agent-spend owner willing to randomize dispatch, wedge B stays a story (NEXT_EXPERIMENTS §3.8).

## 5. Why this is not what the funded field does

| Space | Companies (backers; notes 12 and 15) | What they do | What they leave open |
|---|---|---|---|
| RL environments, data labs | Mercor (Felicis), Scale, Applied Compute (Kleiner), Prime Intellect (Founders Fund), SF Data | Training data and environments for labs, $200–2,000 a task (note 01) | Train agents; do not measure what one ships at a buyer |
| Evals, benchmarks, judges | Arena (a16z), Braintrust (a16z, Greylock), Judgment Labs, Raindrop, Patronus (Lightspeed), LangChain (Sequoia), HUD | Grade outputs, mostly by reading. LangSmith can already send a sampled share of traces (10% in its docs' example) to human review (note 17) | None of 13 vendor pages publishes judge recall on production coding-agent failures (note 17); the sampling covers traces, not code approvals |
| Safety, assurance | AIUC (NFDG), Goodfire (Menlo) | Audit vendors on synthetic scenarios; model internals | Not a buyer's merged code |
| AI code review, gating | GitHub Copilot, Dash0 (Balderton), CodeRabbit (Atomico), Greptile (Menlo), Qodo (Qumra), MergeShield | Sell the approval; report pre-merge proxies | Each grades its own approvals. In one dataset, mostly from 2024–25, 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote them, which its authors say may be an integrated workflow (note 15). Our own test found no evidence that same-vendor review is softer and cannot see gaps under about 10 points (L-E9-7) |
| Engineering analytics | Jellyfish, Swarmia, Faros, LinearB, DX (Atlassian) | Mostly buyer-paid; measure AI-only review, reverts, rework and incidents, mostly at company level (note 15 §2–3) | Do not randomize or hold out approvals. A holdout would be a feature for them, paid by the same buyer. DX belongs to Atlassian, which sells a coding agent |
| In-house designs | PagerDuty (planned), Rootly (proposed), Rewind | PagerDuty and Rootly design sampled audits of their own AI-approved changes; Rewind reviews revert rates quarterly and reads a sample of bot comments for drift (note 15 §4–5) | A demand signal and a build-it-ourselves risk; run by the lane owner |
| Experiments and agent routing (wedge B) | Faros Time Machine, LaunchDarkly AgentControl, Statsig (OpenAI), GitHub Agent HQ | AI-graded replay of merged work (Faros); runtime configuration and evaluation of agents' prompts and models in production (LaunchDarkly); experimentation (Statsig); one task sent to several agents to compare (Agent HQ) (Faros, LaunchDarkly and Agent HQ: note 15 §3; Statsig: note 02) | Randomized dispatch of coding-agent tasks, graded by post-merge outcomes, by a party that sells no agent. Agent HQ could randomize, but GitHub sells Copilot |

**The gap.** In searches of 9–10 Dec 2026 we found no product that runs a randomized holdout of AI-approved PRs graded
by post-merge outcomes, run by a party other than the lane owner. PagerDuty and Rootly have designed sampled audits
in-house, and Rewind reads a sample of bot comments each quarter (note 15 §4–5). Searches cannot prove absence (note
13). Mainprise measures approvers from beside the gate.

**SF Data's traces-to-environments thesis.** SF Data calls itself "a Glencore for production traces": it refines
companies' traces into RL environments and verifiers sold to labs, and claims "$100M+ in annualized revenue run rate"
(a company claim; note 07). Its essay names the hard part: "naïve user approval is not always evidence of
correctness." An outcome label on a randomized sample of approved, merged changes measures exactly that, how often they
later needed a revert or fix: the error rate a verifier built on approvals needs. Mainprise stays a processor (no
training on customer data, no resale); the yield, about $0.13M a year, would not justify a data line (ECONOMICS §7). It
feeds that thesis as a method, and as data only when a customer shares its own labels.

## 6. Why now

- AI approval shipped this autumn (Copilot 28 Oct 2026; Dash0 and Qodo 18 Nov 2026). Agents started over 40% of GitHub
  PRs in September 2026 (note 15).
- The AICPA's draft SOC 2 criteria add AI points of focus; comments are due 15 Jan 2027 (note 14).

Against that: Copilot approvals are off by default and not available through the API (GitHub's docs, quoted by the
[red team incumbent seat](redteam/incumbent_pm.md), a role-play). If adopted, the AICPA draft applies to engagements
beginning on or after 31 Dec 2027 (early adoption permitted), and by our reading none of its AI points of focus covers
AI-approved code (note 14). Dash0's compliance guidance (3 Dec 2026) recommends Auto-approve, "not Auto-merge, for
repositories in scope of an audit", and calls Auto-merge, where no person acts, "the hardest point to defend in an
audit" (note 14; note 15 §5). So the buyers who most need audit evidence are advised to keep a person in the loop.
GitHub or Dash0 could ship a holdout first (K7).

## 7. Moat, honestly

**Copyable.** The methods are classical: continuous sampling (Dodge, 1943), exact binomial intervals, confidence
sequences (Robbins, 1970; Howard et al., 2021) and CUSUM. GitHub could build this in 20–28 engineer-weeks, Dash0 in
weeks, a buyer for about $16k (estimates of role-played seats in our internal red team, attack 7). We publish the rule.

**No network effect.** Inside one organisation a network-selected lane did no better than a random lane of the same
size (2.10 vs 2.22 escapes per 1,000 PRs, label units, exploratory replay; L-E8-5), a network drift guard no better
than shrinking every lane (1.49 vs 1.51 escapes per 1,000 PRs, label units; L-E12-3), and budget-breaking drifts were
local (L-E12-4).

**What compounds, and who owns it.**
- The buyer's own randomized record. A quarter not held out cannot be backfilled: the random designations and the
  audits on them exist only if the holdout ran. The record belongs to the buyer: it is exportable, anyone with the lane
  PR list and the seeds can re-derive it, and Mainprise is a processor. It gives switching cost and continuity, not a
  data asset Mainprise owns. The metadata label itself (30-day reverts and fix-forwards) can be recomputed later by
  anyone with PR metadata, GitHub included.
- Attestation relationships, if auditors want independent evidence (K4). Inside one buyer's holdout its own reviewers
  grade, so independence matters mainly here and across customers (red team attack 8).
- Comparison across customers, only with explicit opt-in data rights, which the processor-only terms do not grant
  today; limited anyway, because the repository dominates failure-report variance (L-E4-1) and no large public
  organisation ran two independent AI reviewers on 50 or more PRs each (L-E14-7).

At seed there is no proprietary data moat. What there is: neutrality (no approver or agent to sell), the method in
public, and speed to the first paid pilots, which rests on the team (§10).

## 8. Business model and numbers

Figures are assumptions unless marked measured: prices from SYNTHESIS.md §8, everything else from `ECONOMICS.md`
unless another source is named.
- **Pricing (an assumption set; SYNTHESIS §8).** Paid 60-day shadow pilot, $10–15k; then $25k a year up to 10,000 agent
  PRs a quarter, $60k up to 40,000. A full independent audit programme, with 300 deep audits a year done for the
  buyer, would cost about $95k with margin (ECONOMICS §8 item 5); ECONOMICS §6's central price for it, $200 an audit
  or $60k a year, sits below the $210 audit cost. $95k exceeds a typical SOC 2 audit plus GRC budget of $24–49k, so it
  must be funded by engineering or prompted by an auditor (K4).
- **All-in cost to the buyer.** Fees exclude the buyer's own audit time: about 100 audits a quarter at 5,000 agent PRs
  and 200 at 10,000, or $5–42k a quarter at $50 (a normal review) to $210 (a deep audit) each (NEXT_EXPERIMENTS §2.4;
  ECONOMICS §3–4). At deep-audit cost that is several times the fee.
- **Value of a new skip lane (the optional fast lane, not the measurement).** A skipped review is worth about $50; after
  $210 deep audits, net value is about $29 × coverage per agent PR (ECONOMICS §3–4). Measuring an existing lane saves
  no review time.
- **Break-even, a coin flip (L-E14-6).** The strict lane breaks even only if an escaped defect costs less than about
  $29 ÷ (0.9 × the lane's failure rate): about $500–1,000 per escape for a typical organisation. The median over the
  19 organisations with escapes is $536, $990 smoothed; the registered median, $1,809, rests on 13 organisations with
  no escapes, whose break-even is infinite. A role-played buyer in our internal red team (not a customer interview) put a shipped
  defect at about $870, excluding CI-catchable ones. So the fee must be paid by the measurement, the ledger and the
  evidence pack, not by saved review hours.
- **Market.** Measured: in public data for Jan–Mar 2026, 32 of 11,097 owners had 500+ agent PRs in the quarter
  (ECONOMICS §1); private organisations are invisible. Not modelled: wedge A at its own prices. ECONOMICS §6 sizes two
  other products: P1, the fast lane priced from saved review hours (central $26M in 2027 to $98M in 2029), which the
  break-even above says cannot carry the fee; and P2, independent audits priced per audit (central $32M to $140M),
  whose central price sits below audit cost. A rough check for wedge A: ECONOMICS §6's central counts of organisations
  at 5,000+ agent PRs a quarter that run a review-skipping lane (625 in 2027, 2,500 in 2029) at $25–60k a year give
  about $16–38M (2027) to $63–150M (2029) serviceable. That is our arithmetic on assumptions none of which is sourced;
  ECONOMICS's low and high cases differ about 1,000-fold.
- **$100M ARR** needs about 1,000 customers at $100k. ECONOMICS §8 item 8 finds the central case does not get there:
  it would need budgets of 5–10 per 1,000 agent PRs in label units, customers at 15,000+ agent PRs a quarter, a $50k+
  independent tier on top, and escapes that cost under about $500–1,000 each. Our rough check for wedge A reaches
  $63–150M serviceable in 2029 before any share is won, so a venture outcome also needs wedge B. Wedge B is unsized:
  ECONOMICS has no model for it. The only figure is an unsourced candidate assumption, 1,000–3,000 organisations
  dispatching 1,250+ agent PRs a month at $50k a year ($50–150M; candidates/T5 §10), beside the 6 public owners E13
  found with 1,000+ agent PRs in Q1 2026 and 50+ from a second product (L-E13-2). Without B, an internal judging memo
  puts the likely outcome at a $20–60M acquisition ([GP memo](judging/GP_memo.md) §6; role-play, not an investor's
  view). B is tested early: under a proposed kill rule, B stays a story if fewer than 2 of the first 3 wedge-A
  pilots have a dispatch hook and an agent-spend owner willing to randomize (§9).

## 9. Risks and kill criteria

The red team's top attacks ([`REDTEAM_SUMMARY.md`](redteam/REDTEAM_SUMMARY.md) §2): the evidence is a random lane
while buyers' lanes are approver-selected, so we sell measurement (K9); a strict budget would shrink lanes of 19% to
over 60% of PRs to about 3.5% of PRs at the median organisation at 2.5 per 1,000, or 12% pooled at 5 (label units,
random lanes; L-E10-2, L-E10-8), so the lane is optional; then label units, the coin flip,
expected-only escapes (about a 56% chance a year of an over-budget quarter), compliance, copying, platform permissions,
market size and replay (X7).

Kill criteria (status 10 Dec 2026):
- K1 (23 Feb 2027, open): under 3 of 20 qualified leaders sign a $10k+ paid pilot.
- K2 (29 Jan 2027, open): under 3 of 20 write a budget in a stated unit, co-signed by CISO and counsel.
- K3 (29 Jan 2027, open): under 5 of 20 run an AI approver on 5,000+ agent PRs a quarter.
- K4 (12 Feb 2027, open): under 2 of 5 SOC 2 firms value independent re-review, or 3 of 5 accept a vendor holdout:
  drop the independent tier.
- K5 (8 Mar 2027, open): on 200 pilot PRs judged blind by the buyer's engineers, the metadata (revert and
  fix-forward) label's precision is under 70% or its recall under 0.31: reports use audit units only
  (NEXT_EXPERIMENTS §2.7). This would be the program's first human reference for any label; the 0.31 threshold is the
  comment label's recall against one AI annotator (L-E14-4). E15 informs the unit before pilots start.
- K6 (did not fire, L-E14-8; X7 rechecks): drift cannot be caught: no live lanes.
- K7 (weekly, open): GitHub or Dash0 ships a holdout with post-merge reporting before our third paying customer,
  refuses an assignment API, and 2 of 3 partners call it sufficient.
- K8: E13 (wedge B) did not fire; E12 fired, so network claims are dropped.
- K9 (fired: 0 of 32; L-E14-2): under 8 of 32 can show, with a holdout of 10% or less, that a 20% stand-in approver
  lane stays under 5 escapes per 1,000 of the organisation's agent PRs in label units.

Customer questions add kills (red team §5): buyers would change nothing on a measured gap; defects cost more than
break-even and nothing is tracked; most would build it; all 5 auditors reject this evidence for change management;
under 5 of 20 run two or more approvers or platforms; GitHub and Dash0 refuse an assignment API and ship their own
report; for wedge B, nobody owns agent spend or it is under $250k a year, or fewer than 2 of the first 3 wedge-A
pilots have a dispatch hook and an agent-spend owner willing to randomize (NEXT_EXPERIMENTS §3.8, proposed).

## 10. Team, the 90-day plan and the ask

**Team.** Two technical founders (GitHub: raj200501 and anirudhs1010) ran this research program and built the
prototype. Backgrounds are available on request. What the team lacks: enterprise selling to
change-management and platform owners; relationships with SOC 2 audit firms (K4); and a vendor security posture (no
SOC 2 report, pen test or insurance yet, which a role-played buyer in our red team expects to mean a 6–10 week
security review). Proposed first hires from a seed, to be fixed in the 8 March decision memo: an enterprise seller from
developer tooling or GRC, and a security and platform engineer to package the self-hosted tool and take the company
through its own SOC 2. Incumbents could copy the method quickly (§7), so the team's test is speed to three paid
pilots.

Compute and data stay at $0.

- 14 Dec – 4 Jan: run E15 (planned 14–21 Dec; not run by 22 Dec); pre-register X7 (it runs once April–November 2026 public data are
  reachable); set the budget unit. X11 count and `checks:write` spike (28 Dec – 4 Jan). A security packet for pilots
  (first version done 22 Dec: [`docs/PILOT_SECURITY.md`](../../docs/PILOT_SECURITY.md); human logins are now pooled in
  the ledger export). An organisation-wide fetcher loop with rate-limit handling. List 40 targets
  at 5,000+ agent PRs a quarter. Draft an AICPA comment letter.
- 4–25 Jan: 20 buyer conversations by 18 Jan (K2, K3). Auditor questions. Wedge B trial design. AICPA letter by 15 Jan. Pilot
  proposals. Publish a D8 note with the harness check.
- 1–23 Feb: pilots 1 and 2 installed. This assumes a security review of a self-hosted, read-only tool in 3 weeks or
  less (the buyer seat's limit), not of a vendor SaaS. 200-PR label check with recall on backfilled PRs (K5). Five
  auditors' answers (K4). Signing deadline 23 Feb (K1).
- 1–8 Mar: pilot 1's day-30 report, the first Running Fix, and its label check result (K5). Decision memo against
  every kill criterion.

**The ask.**
- Introductions to engineering leaders who run an AI approver on 5,000+ agent PRs a quarter, and to whoever owns agent
  spend there: 20 conversations by 18 Jan 2027.
- Introductions to SOC 2 audit firms: five answers by 12 Feb 2027.
- Three paid 60-day shadow pilots at $10–15k (K1 fires if fewer than three sign by 23 Feb 2027).
- A seed conversation after the 8 Mar 2027 decision memo, sized to run a quarter of live measurement at three or more
  pilots, only if none of the kill criteria now open in §9 has fired by then. K9 has fired, so we sell estimates, not
certificates; K8's network test (E12) has fired, so we make no network claims. No amount before pilot data.
