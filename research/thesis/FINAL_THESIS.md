# Mainprise: the venture thesis

*10 December 2026. Each number carries its unit and source: a section of [`research/RESULTS.md`](../RESULTS.md), an
ID in [`EVIDENCE_LEDGER.md`](EVIDENCE_LEDGER.md) (such as L-E10-2), a [landscape note](../landscape/) or
[`ECONOMICS.md`](ECONOMICS.md). Where this file differs from RESULTS.md or the audits it cites, they govern. Public
data only; no customer pilots, no revenue. Study E results are exploratory replays in which a "failure" is one a
human reported in review. No post-merge outcome has been measured (E15 is pre-registered, not run).*

## 1. The thesis in three sentences

1. Companies now let AI approve agent-written pull requests (PRs); three that published figures skip human review on
   19–58% of their PRs, yet no approver vendor publishes a post-merge escape rate, and we found no product that
   measures these lanes with a random holdout (note 15 §1, §4, §5).
2. Mainprise sends a verifiable random share of a buyer's existing lane to human audit and reports escapes per 1,000
   lane PRs as estimates with intervals in stated units, never certificates: in replay a random holdout's estimate
   was unbiased (49.3 escapes estimated, 49.7 realized; L-E14-10), while no large organisation could hold a stand-in
   approver lane of 20% of PRs under 5 escapes per 1,000 with a holdout of 10% or less (0 of 32; L-E14-2).
3. The same randomizer then runs neutral, outcome-graded trials of agent products for agent spend, argued on
   production, where no hidden tests exist and agents' receipts and claims mis-rank them (L-E13-5, L-E13-6), and on
   independence from any vendor's judge, not on AI judges failing, which D9 did not show (L-D9-1).

## 2. The problem buyers have now

AI approval now counts toward required reviews: GitHub Copilot's since 28 Oct 2026 (off by default), Dash0's and
Qodo's since 18 Nov 2026 (note 15 §1–2). Intercom auto-approves 19.2% of its PRs (over 93% are agent-driven), 46% of
Dash0's merges skip human review, and Vercel reported 58% in its largest monorepo, in a post that now returns 404
(note 15 §4). The median company is far behind: AI was the only reviewer on 0.9% of merged PRs at the median Jellyfish
customer, 12.8% at its "leading" ones (November 2026; ECONOMICS §1).

What gets measured stops at merge: GitHub's "no later human change request" and Dash0's "agreement with humans",
where "a decision nobody responds to counts as agreement" (note 15 §1). We found no vendor publishing a post-merge
escape rate for its own approvals (searches of 9–10 Dec 2026; absence from public pages is not proof). 22% of 377
LeadDev survey respondents track escaped defects. Auditors test that an approval exists, not that the code was right.
At one fintech, 71 of 263 gated merges (27%) rested on an approval an agent cast through a human's account (note 15
§6).

Measuring a lane without bias needs randomization. The approver picks its lane, so lane and reviewed PRs differ, and
nobody reviews lane PRs, so pre-merge proxies miss their escapes. In replay, stand-in approval lanes of 20% of PRs ran
at 10–16 escapes per 1,000 lane PRs with feedback, far over a strict budget (L-E14-3); these are stand-ins, not any
vendor's approver.

## 3. What we found: the evidence ladder

Six rungs, from what agents say to what happens.

**1. Self-reports** (Study D: 52 deployed coding-agent systems, 221 fresh 2026 tasks, 27,348 runs).
- A confident "done" predicted hidden tests at chance: within-task AUC 0.50 (L-D-1). With "done", a tests-pass claim
  and green own tests, hidden tests still failed in 44.6% of 7,809 runs (L-D-3).
- A system's record predicts later outcomes (AUC 0.64–0.77) better than its words (0.53–0.60; L-D-8). In 145k public
  agent PRs, "tests pass" claims came with 1.8 points more human-reported failures (base 10.3%; L-E1-1).

**2. Receipts.** In bake-offs of 25–100 fresh tasks, picking the better of two systems by their own test receipts was
wrong in 49–50% of comparisons, even 10 points apart; hidden tests were wrong in 15–19% (L-E13-5). Completion claims
were wrong about 4 times in 10 (L-E13-6). Neither improved with more tasks (L-D9-4). Limit: benchmark tasks, not a
buyer's repositories.

**3. AI review.**
- A frontier AI reviewer, blind to outcomes, reached AUC 0.71–0.74 on fresh tasks and passed 28–30% of failed
  completions (200 cases per view; L-D5-1).
- Pre-registered (D8; 138 tasks, 457 cases): it rated a strong agent's failed PR 7 points more likely to pass than a
  weak agent's failure on the same task (0.41 vs 0.34, p<0.001; L-D8-1), and was fooled by 40% vs 29% of those
  failures (exact p=0.008; L-D8-2).
- In public PRs, an AI reviewer's silence before any human spoke lowered the failure-report rate only from 6.89% to
  6.40% (L-E9-3).
- Limits: one reviewer model family, one prompt; without that family's systems, H1 held but the fooled gap (43% vs
  33%) had p=0.055. Stronger agents' failures may be nearer misses. The reviewer could tell the harness: its text sat
  in 119 of 200 D5 and 319 of 457 D8 case files (`harness_cue_verify.md`). Post hoc, exploratory: H1 would lose
  p < 0.05 only if runs with the harness text were scored at least 8.3 points lower for it, and H2 at 5 points; D9
  measured 1.4 to 2.1 points. Post hoc, exploratory: in D5 the reviewer picked the passing run in 65% of pairs whose
  two runs share harness-text status (0.52 to 0.77), and in 79% of pairs that differ (0.67 to 0.89), whichever run
  carried the text.

**4. Outcome records** (Study E). A deployment's record predicted human-reported failures at AUC 0.72, against 0.61
for the PR's claims, but 0.52 within one repository (L-E2-1); inside one organisation the riskiest 20% by record held
1.33x random [1.21, 1.42] (L-E7b-3). Records route a little; they do not measure a lane.

**5. Randomized lanes** (E10, E14; replay of one public quarter).
- A random lane sized by each organisation's still-reviewed PRs opened in all 32 large organisations: 6.35% of PRs
  pooled, 3.5% for the median organisation (L-E10-2). Lane PRs failed at 0.98 times the reviewed PRs' rate, so
  reviewed PRs serve as a control group (L-E10-5).
- Averaged over 50 audit draws, it kept escapes within budget, in label units, in 30 of 32 organisations, against 22
  for a network lane; in the median draw 6 of 32 went over (11 on the primary draw) (L-E10-4). Its pooled 1.70
  escapes per 1,000 PRs in label units are about 2.3 (bugs and failing tests) to 3.3 (any reported defect) per 1,000
  in defect units, against a budget of 2.5 (L-E14-5).
- The running estimate was unbiased (L-E14-10), but the lagged bound was beaten by the next two weeks in 59 of 303
  organisation-periods (19.5%; L-E14-9).
- Limit: this lane ignored any approver (L-E10-5); real approver lanes are selected.

**6. Judges ranking agents** (D9, pre-registered).
- Under the pre-registered rule, an AI judge ranked these 14 coding-agent systems about as well as hidden tests: at
  50 tasks per bake-off it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests on the
  same runs. The 10.1-point excess is not distinguishable from zero (task-bootstrap 95% CI −3.0 to +21.1 points). The
  test could not separate the two; it did not show them equal.
- The judge ranked systems better than the agents' own test receipts: at 50 tasks receipts picked the worse system in
  48.9% of non-tie pairs and the judge in 23.5% (difference +25.4 points, 95% CI +4.0 to +40.9). Resampling systems
  instead of tasks gives −4.2 to +46.2, so this depends on the systems compared.
- Limits (`D9_verify.md`): reviews were blind to system, model and outcome, not to harness class (630 of 660
  swelike-py cases marked). The judge scored those runs 1.4–2.1 points lower at equal outcome; without that gap H1's
  lower bound is −1.2 to −0.5 points, so H1 still fails, narrowly. 742 of 1,540 cases (48%) came from a registered
  re-review round by 15 fresh reviewers after a usage limit, about 2 points higher, with unchanged discrimination and
  no effect on H1–H3. 388 cases (25%) were scored by a reviewer who had seen another run of the same task, against
  the registered batch rule; no effect was detectable. Scope: 14 python-cohort systems, 110 tasks with hidden tests,
  one reviewer model family, one prompt.

**Across the ladder.** Study E's label is a non-author review comment: precision 0.59 and recall 0.31 against blind
annotation of 400 PRs by one AI annotator, without human adjudication (L-E14-4). E15 will test it against reverts and
fix-forwards; under its registered rules, weak overlap moves budgets to post-merge units. Lane results replay one
public quarter reused across 40+ designs (red team attack 11). Private repositories are absent.

## 4. The wedge

**A, the entry: a verifiable randomized holdout on the lane the buyer already runs.** Mainprise sits beside any
approver and never approves, blocks or merges.
- Day 1: an approval ledger and backfill: each approval, the product that cast it, the account it came through.
- Day 30: a shadow estimate. From a committed seed, a random share of AI-approved PRs goes to human audit.
  Designations are commit-reveal HMAC-SHA256 under a published configuration hash; anyone with the lane PR list and
  the revealed seeds can re-derive them.
- Each quarter: the Running Fix, for the owner of the change-management control and the auditor: escapes per 1,000
  lane PRs with exact and always-valid intervals, lane against control, per approver. Estimates, never certificates.
- Optional: a randomized fast lane sized to an expected escape budget, with a live estimate and an always-valid
  interval (L-E14-11), and a CUSUM drift alarm (L-E14-13; its replay test was circular). Realized escapes cannot be
  promised for any one organisation.

**Units.** The target is post-merge outcomes: 30-day reverts, fix-forwards, linked Sev2+ incidents. Research numbers
are in comment-label units; until E15 and a pilot check the labels, reports give both. Measurement is read-only; a
live lane needs `checks:write` and an approval that counts, and GitHub has no approval API (red team attack 10).

**The prototype in [`mainprise/`](../../mainprise/) today** implements the measurement layer: the commit-reveal
holdout and verifier; a 30-day revert, fix-forward and red-main label from PR metadata; exact and anytime-valid
intervals; the approval ledger; and the Running Fix. It makes read-only GitHub calls, keeps no code or comment text,
refuses any word starting "certif" and prints no rate without units. Its 36 tests pass. The demo replays public data (microsoft organisation, AIDev Oct–Dec 2025, 10% simulated
holdout): 131 of 1,368 lane PRs designated, 9 escapes on a stand-in audit label, 68.7 per 1,000 lane PRs (95%
interval 31.9–126.4). 85.7% of those PRs had a human approval, so this is not an approver's escape rate. No
organisation has run it.

**B, the venture story: neutral randomized outcome trials for agent spend.** The same randomizer assigns work between
agent products, models or effort settings, graded by outcomes such as cost per merged PR with no revert or follow-up
fix. The budget is agent spend: about $1–1.5M a year at one buyer, by a red-team seat's estimate.
- Production has no hidden tests, and agents' receipts and claims mis-rank them (L-E13-5, L-E13-6).
- In all six public organisations running two agent products at scale, merge rates differed by at least 4 points
  inside the same repositories. Assignment was not random, so this is not a causal agent effect (L-E13-2).
- Independence: a buyer choosing between vendors should not have one vendor's model grade them. In the D9 audit's
  words: "The case for outcome-graded trials therefore rests on production settings, where hidden tests do not exist,
  and on independence. It does not rest on this bake-off showing that AI judges fail."
- Limits: a quarter-long 50/50 trial at those organisations' volumes detects about a 5-point merge-rate difference
  (L-E13-4). Failure-report gaps vanished without operators' own comments (L-E13-3). The product explains about 6% of
  failure-report variance, the repository about a third (L-E4-1). E13 passed narrowly, mostly on merge rate
  (L-E13-1). No trial has run at a buyer.

**From A to B.** Same randomizer, seeds, label, ledger and buyer. Assigning tasks instead of holding out approvals
needs a dispatch hook and the owner of agent spend. The first trial would run inside a wedge-A pilot, designed on
E13's power figures.

## 5. Why this is not what the funded field does

| Space | Companies (backers; note 12) | What they do | What they leave open |
|---|---|---|---|
| RL environments, data labs | Mercor (Felicis), Scale, Applied Compute (Kleiner), Prime Intellect (Founders Fund), SF Data | Training data and environments for labs, $200–2,000 a task (note 01) | Train agents; do not measure what one ships at a buyer |
| Evals, benchmarks, judges | Arena (a16z), Braintrust (a16z, Greylock), Judgment Labs, Raindrop, Patronus (Lightspeed), LangChain (Sequoia), HUD | Grade outputs, mostly by reading | None of 13 vendor pages publishes judge recall on production coding-agent failures (note 17) |
| Safety, assurance | AIUC (NFDG), Goodfire (Menlo) | Audit vendors on synthetic scenarios; model internals | Not a buyer's merged code |
| AI code review, gating | GitHub Copilot, Dash0 (Balderton), CodeRabbit (Atomico), Greptile (Menlo), Qodo (Qumra), MergeShield | Sell the approval; report pre-merge proxies | Self-grading: 208,145 of 248,641 AI-reviewed agent PRs in one dataset were reviewed by the product that wrote them (note 15) |
**The gap.** We found no company that runs a randomized control on live approvals or reports a per-organisation
post-merge escape rate with an interval (same searches; absence is not proof). Mainprise does not compete with
approvers; it measures them from beside the gate.

**SF Data's traces-to-environments thesis.** SF Data calls itself "a Glencore for production traces": it refines
companies' traces into RL environments and verifiers sold to labs, and claims
"$100M+ in annualized revenue run rate" (note 07). Its essay names the hard part: "naïve user approval is not always
evidence of correctness." An unbiased outcome label measures exactly that, how often approved, merged changes later
needed a revert or fix: the error rate a verifier built on approvals needs. Mainprise stays a processor (no training
on customer data, no resale); the yield, about $0.13M a year, would not justify a data line (ECONOMICS §7). It feeds that thesis as a method, and as data only when a customer shares its own labels.

## 6. Why now

- AI approval shipped this autumn (Copilot 28 Oct 2026; Dash0 and Qodo 18 Nov 2026). Agents started over 40% of
  GitHub PRs in September 2026. Vendor metrics stop at merge (note 15).
- In D8, an AI reviewer rated stronger agents' failures likelier to pass (L-D8-1).
- The AICPA's draft SOC 2 criteria add AI points of focus; comments are due 15 Jan 2027 (note 14).

Against that: Copilot approvals are off by default and not available through the API. The AICPA draft applies to
engagements beginning on or after 31 Dec 2027, and none of its AI points of focus covers AI-approved code (note 14).
Dash0's compliance guidance (3 Dec 2026) says branch protection must enforce human approval, so the buyers who most
need audit evidence can least skip review. GitHub or Dash0 could ship a holdout first (K7).

## 7. Moat, honestly

**Copyable.** The methods are classical: continuous sampling (Dodge, 1943), exact binomial intervals, confidence
sequences (Robbins, 1970; Howard et al., 2021) and CUSUM. GitHub could build this in 20–28 engineer-weeks, Dash0 in
weeks, a buyer for about $16k (red team attack 7). We publish the rule.

**No network effect.** Inside one organisation a network-selected lane did no better than a random lane of the same
size (2.10 vs 2.22 escapes per 1,000 PRs; L-E8-5), a network drift guard no better than shrinking every lane (1.49 vs
1.51; L-E12-3), and budget-breaking drifts were local (L-E12-4).

**What compounds.**
- The outcome-label ledger. Randomized labels cannot be backfilled: a quarter not held out is gone. Each quarter adds
  unbiased labels on the buyer's own lane (L-E10-5, L-E14-10).
- Attestation relationships, if auditors want independent evidence (K4). Inside one buyer's holdout its own reviewers
  grade, so independence matters mainly here and across customers (red team attack 8).
- Comparison across customers, where they allow it, limited because the repository dominates failure-report variance
  (L-E4-1) and no large public organisation ran two independent AI reviewers at scale (L-E14-7).

At seed the moat is the ledger, neutrality and speed, not technique.

## 8. Business model and numbers

Figures are `ECONOMICS.md` assumptions unless marked measured.
- **Pricing.** Paid 60-day shadow pilot, $10–15k; then $25k a year up to 10,000 agent PRs a quarter, $60k up to
  40,000; a full independent audit programme about $95k (ECONOMICS §8).
- **Lane value.** A skipped review is worth about $50. After $210 deep audits, net value is about $29 × coverage per
  agent PR: $1.74 at 6%, $0.87 at 3% (ECONOMICS §3–4).
- **Break-even, a coin flip (measured inputs).** The strict lane breaks even only if an escaped defect costs less than
  about $29 ÷ (0.9 × the lane's failure rate): about $500–1,000 per escape for a typical organisation. The median over
  the 19 organisations with escapes is $536, $990 smoothed; the registered median, $1,809, rests on 13 organisations
  with no escapes. A red-team buyer seat put a shipped defect at about $870 (L-E14-6). So the fee must be paid by the
  measurement, the ledger and the evidence pack, not by saved review hours.
- **Market.** Measured: in public data for Jan–Mar 2026, 32 of 11,097 owners had 500+ agent PRs in the quarter
  (ECONOMICS §1); private organisations are invisible. Modelled: serviceable about $26M (2027) to $98M (2029)
  central, under $4M low, over $1B high; every multiplier but coverage is an assumption (ECONOMICS §6).
- **$100M ARR** needs about 1,000 customers at $100k, which the central case does not reach: it needs budgets of 5–10
  per 1,000, customers at 15,000+ agent PRs a quarter, a $50k+ independent tier and wedge B. Without B, the likely
  outcome is a $20–60M acquisition (GP memo §6).

## 9. Risks and kill criteria

The red team's top attacks (`redteam/REDTEAM_SUMMARY.md` §2): the evidence is a random lane while buyers' lanes are
approver-selected, so we sell measurement (K9); a strict budget would shrink 19–58% lanes to 3.5–12% of PRs
(L-E10-2, L-E10-8), so the lane is optional; then label units, the coin flip, expected-only escapes (about a 56%
chance a year of an over-budget quarter), compliance, copying, platform permissions, market size and replay (X7).

Kill criteria (status 10 Dec 2026):
- K1 (23 Feb 2027, open): under 3 of 20 qualified leaders sign a $10k+ paid pilot.
- K2 (29 Jan 2027, open): under 3 of 20 write a budget in a stated unit, co-signed by CISO and counsel.
- K3 (29 Jan 2027, open): under 5 of 20 run an AI approver on 5,000+ agent PRs a quarter.
- K4 (12 Feb 2027, open): under 2 of 5 SOC 2 firms value independent re-review, or 3 of 5 accept a vendor holdout:
  drop the independent tier.
- K5 (12 Mar 2027, open; E15 pre-checks): label precision under 70% on 200 pilot PRs, or recall under 0.31:
  post-merge units only.
- K6 (did not fire, L-E14-8; X7 rechecks): drift cannot be caught: no live lanes.
- K7 (weekly, open): GitHub or Dash0 ships a holdout with post-merge reporting before our third paying customer,
  refuses an assignment API, and 2 of 3 partners call it sufficient.
- K8: E13 (wedge B) did not fire; E12 fired, so network claims are dropped.
- K9 (fired: 0 of 32; L-E14-2): under 8 of 32 hold a 20% stand-in approver lane under 5 per 1,000 with a holdout of
  10% or less.

Customer questions add kills (red team §5): buyers would change nothing on a measured gap; defects cost more than
break-even and nothing is tracked; most would build it; all 5 auditors reject this evidence for change management;
under 5 of 20 run two or more approvers or platforms; GitHub and Dash0 refuse an assignment API; for wedge B, nobody
owns agent spend or it is under $250k a year.

## 10. The 90-day plan and the ask

Weeks start Monday; compute and data stay at $0.

- 14–28 Dec: pre-register X7; run E15 and X7; set the budget unit. `checks:write` spike. List 40 targets at 5,000+
  agent PRs a quarter. Draft an AICPA comment letter.
- 4–25 Jan: 20 buyer conversations (K2, K3). Auditor questions. Wedge B trial design. AICPA letter by 15 Jan. Pilot
  proposals. Publish a D8 note with the harness check.
- 1–23 Feb: pilots 1 and 2 installed. 200-PR label check with recall (K5). Five auditors' answers (K4). Signing
  deadline 23 Feb (K1).
- 1–8 Mar: pilot 1's day-30 report; Running Fix v1. Decision memo against every kill criterion.

**The ask.**
- Introductions to engineering leaders who run an AI approver on 5,000+ agent PRs a quarter, and to whoever owns
  agent spend there: 20 conversations by 18 Jan 2027.
- Introductions to SOC 2 audit firms: five answers by 12 Feb 2027.
- Two or three paid 60-day shadow pilots at $10–15k.
- A seed conversation after the 8 Mar 2027 decision memo, sized to run a quarter of live measurement at three or more
  pilots, only if no kill criterion has fired. No amount before pilot data.
