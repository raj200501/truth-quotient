# Mainprise: next experiments, pilot protocols and papers

*10 December 2026. A plan, not a result. Nothing in this file has been run unless it says so. Every number from the
research carries its source: a section of [`research/RESULTS.md`](../RESULTS.md) or an ID in
[`EVIDENCE_LEDGER.md`](EVIDENCE_LEDGER.md) (such as L-E14-2). RESULTS.md and the audits it cites govern. Numbers
marked "plan arithmetic" were computed for this plan with exact binomial (Clopper–Pearson) intervals or the
two-proportion normal formula; anyone can recompute them. There are no customer pilots and no revenue. Red-team
"seats" and judging memos cited here are internal role-play by AI agents in this program, not interviews with buyers
or investors.*

The thesis is in [`FINAL_THESIS.md`](FINAL_THESIS.md). In short: wedge A measures the AI-approval lane a buyer already
runs with a verifiable random holdout and reports estimates in stated units, never certificates. Wedge B runs neutral,
outcome-graded randomized trials of agent configurations for the owner of agent spend. This file says what to test
next, in what order, and what each answer would change.

## 0. Priority order

| Rank | Item | Cost | When | What it decides |
|---|---|---|---|---|
| 1 | **E15** (red team X3): comment labels against 30-day reverts and fix-forwards | $0, runnable now | 14–21 Dec | The unit of every budget and report; base rates for pilot power |
| 2 | **Ten customer questions** (section 4), 20 buyers, 5 auditors, 2 platforms | Time only | By 18 Jan (buyers), 12 Feb (auditors) | Kill criteria K1–K4, K7 and wedge B's gate |
| 3 | **X11 provenance count** and the **required-check spike** | $0 | 28 Dec – 4 Jan | Whether the pilot offers provenance cases at all, and whether the optional live lane is feasible |
| 4 | **Wedge A pilot protocol**, pre-registered (section 2) | $10–15k paid by the buyer | Proposals in January, installs 1–23 Feb | The first estimate on a real approver lane |
| 5 | **X7**, a frozen held-out quarter | $0 once data exist | Pre-register in December; run when April–November 2026 public data are reachable | The first confirmatory replay claim, and an unseen test of the CUSUM |
| 6 | **J1**: a harness-clean, multi-family replication of D8 and D9 | $0 in reviewer usage | January | Whether rung 3 of the evidence ladder (on the same task, AI review misses more of a stronger agent's failures) stays in the pitch |
| 7 | **J2**: an AI judge against post-merge outcomes in public production PRs | $0, after E15's Gate 1 | February | Whether production adds to the case for outcome grading beyond independence |
| 8 | Smaller checks: near-miss regression, release-close rule, E13 and E14 in outcome units, moat counts | $0 | January–February | Single sentences in the pitch |
| 9 | **Wedge B trial** (section 3) inside a wedge-A pilot | Inside a pilot | After a pilot's day-30 report | Whether randomized dispatch ranks agents in a buyer's production |
| 10 | **Papers** (section 5) | $0 | From January | Public, checkable versions of the evidence |

The 90-day dates match [`FINAL_THESIS.md`](FINAL_THESIS.md) §10: pilot signing deadline 23 Feb 2027, decision memo
8 Mar 2027.

## 1. $0 experiments still open

Each item has a hypothesis, data, design, a reading rule fixed before any number is seen, and what the answer changes
in the pitch. Thresholds marked "proposed" are this plan's; each must be fixed in a pre-registration before code runs.

### 1.1 E15: do comment labels track post-merge reverts and fix-forwards? (X3; top priority)
- **Status.** Pre-registered and revised after a statistical review
  ([`E15_PREREG.md`](../studies/E_agent_prs_in_the_wild/E15_PREREG.md)); not run. No E15 number exists (RESULTS.md
  "E15").
- **Hypotheses (as registered).** H1: among PRs with feedback, comment failures are more likely to have a visible
  post-merge outcome. H2: the overlap rule reads "proxy". H3: E10's coverage moves by at most 30% when CI-only reports
  are removed. H4: it moves by at most 30% under the outcome label. H5: file-based fix-forwards are specific.
- **Data.** AIDev merged agent PRs (about 179k merged by 2 March 2026) and their later agent PRs. Only follow-ups made
  by later agent PRs are visible, so every outcome rate is a lower bound (E15_PREREG, "The central limit").
- **Design.** As registered: a blind audit of the outcome labels first (Gate 1: precision of the explicit-link labels
  at least 0.70), then overlap on a precision-corrected estimate, then E10's lane re-run with only the label swapped.
- **Reading rule (as registered).** Switch the budget's unit to post-merge outcomes if corrected overlap is under 30%
  with its upper bound under 50%, or a coverage rule fires. Keep comments as a proxy only if pre-merge comment
  overlap is 50% or more with its lower bound above 30%, H1 holds and no coverage rule fires. Otherwise "partial":
  budgets in both units, and pilots measure outcomes. The registration predicts that the proxy reading fails.
- **What it changes.**
  - Switch or partial: the Running Fix leads with outcome units; FINAL_THESIS §4 "Units" and K5 are restated; X2 and
    X6 are recomputed in outcome units (1.8 below).
  - Proxy: comment-unit research numbers may be quoted as a proxy, still with units.
  - Gate 1 fails: outcome labels are not measurable at $0 in AIDev, and the unit question moves to pilots.
  - Either way it gives intention-to-treat base rates for pilot power. The registration's illustrative figures, from
    feasibility counts and not results: pooled over the 32 focal organisations, a 10% lane share would detect about
    3.5 extra outcomes per 1,000 closed PRs in a quarter; at the median organisation (609 merged PRs a quarter), even a
    50% split detects only about 20.5 per 1,000 merged PRs.

### 1.2 X11: how often is an approval's actor ambiguous? (provenance)
- **Hypothesis (proposed).** In public agent PRs, a measurable share of approvals comes from a human account acting
  on the agent's own PR, so who approved is ambiguous without a ledger.
- **Data.** AIDev review events, PR authorship and commit authorship. Note 15 §6's fintech case (71 of 263 gated
  merges, 27%, rested on an approval an agent cast through a human's account) is the only private figure.
- **Design.** Count approvals where (a) the approving account is the operator who launched the agent PR, (b) the
  approval lands within 60 seconds of the last agent commit, or (c) the review body matches an agent's template.
  Report each rule's count and an overlap, per organisation.
- **Reading rule (proposed).** X11 measures how common candidate cases are, not how well any rule detects them.
  Under 1% of approvals in every rule: provenance stays out of the pilot. 5% or more in rule (a) or (c): the Day 7
  deliverable (2.2) lists the flagged candidates for the buyer to check by hand, and the pitch quotes the public
  share. Between 1% and 5%: report the counts and offer nothing. In every case no detection rate is claimed until a
  pilot's hand check measures one.
- **What it changes.** FINAL_THESIS §4, Day 1, the Day 7 deliverable, and the moat line about provenance (red team
  attack 18). The prototype's ledger counts any approval from a non-bot account as human, so the candidate rules need
  code, written only if X11 reads 5% or more.

### 1.3 The required-check spike (red team attack 10)
- **Hypothesis.** A holdout can run as a required status check without Mainprise casting approvals.
- **Data.** A free GitHub organisation with an AI approver scoped by path.
- **Design.** Confirm three things (incumbent PM seat): a held-out PR cannot merge on the AI approval alone; a lane PR
  can; new commits do not break the assignment.
- **Reading rule.** All three hold: the optional live fast lane is feasible with `checks:write`. Any fails: the live
  lane is dropped and Mainprise stays post-merge and read-only, as the prototype is today.
- **What it changes.** Whether FINAL_THESIS §4's "Optional" line stays. Wedge A itself does not need it.

### 1.4 X7: a frozen held-out quarter
- **Status.** Cannot run yet. The newest public AIDev snapshot ends on 31 March 2026, and this research's GitHub access
  reached one repository ([`E14_PREREG.md`](../studies/E_agent_prs_in_the_wild/E14_PREREG.md)). It needs public agent
  PRs for April–November 2026, from a refreshed snapshot or the free GitHub API run from an environment with general
  access.
- **Hypothesis.** E10's frozen random lane (R-ALL, B = 2.5 per 1,000 PRs in label units) behaves on unseen data as in
  replay.
- **Design.** Freeze R-ALL, B, the frozen regex label and the CUSUM chosen on dev (L-E14-13). Pre-register now; run
  once.
- **Reading rule (red team).** Within budget in expectation, in label units, in 28 or more of 32 organisations: the
  first confirmatory replay claim. Under 24: drop the randomized-lane rung from the pitch. Also report the CUSUM's
  escapes and coverage; L-E14-13 is circular because the drift cases were known when it was chosen.
- **What it changes.** Whether "kept expected escapes within budget, in label units" can be called confirmed rather
  than exploratory, and whether the CUSUM survives as the drift alarm. K6 is rechecked here.

### 1.5 J1: a harness-clean replication of D8 and D9 with more reviewer families (X12 and the D9 follow-up)
- **Why.** D8 rests on one reviewer family: without that family's systems the fooled gap was not significant (L-D8-2, L-D8-4).
  The reviewer could tell the harness: harness text sat in 119 of 200 D5 and 319 of 457 D8 case files
  ([`harness_cue_verify.md`](../studies/D_deployed_agents/audits/harness_cue_verify.md)). Post hoc, exploratory: H1
  would lose p < 0.05 only if runs with the harness text were scored at least 8.3 points lower for it, and H2 at 5
  points; D9 measured 1.4 to 2.1 points. H2 is fragile: D8's own interval for that gap reaches 6.9 points, and at 5
  points or more H2 falls to 23 vs 14 discordant tasks (p = 0.094; L-D8-6). In D8 the harness text tracks tier: all
  weak-tier systems are swelike-family. D9's reviews were blind to system, model and outcome, not to harness class
  (630 of 660 swelike-py cases marked).
- **Hypotheses.** (a) D8's H1 replicates: an outcome-blind reviewer rates the strong tier's failed run more likely to
  pass than the weak tier's on the same task. (b) For D9, a registered margin: the judge's wrong-pick rate exceeds hidden
  tests' by at most 5 points (proposed), which needs a non-inferiority test that D9 did not register.
- **Data.** Study D's 52 systems and 221 tasks; D8's 457 cases and D9's 1,540 cases rebuilt with the issue cleaner
  fixed so that no harness instructions remain.
- **Design.** At least two more reviewer model families, one of them open-weights and runnable on CPU (data-lab seat),
  plus the original family; same prompt; one review round; the batch rule enforced in code. For (b), extend the
  bake-off beyond the 110 python tasks if systems allow, and size it by simulation before registering.
- **Reading rule (proposed).** (a) H1 holds in at least 2 of 3 families: keep rung 3 with its caveats. Fails in 2 or
  more: drop "fooled more by stronger agents" from the pitch. The pitch leads with H1 either way; H2 (the fooled
  rate) is quoted only with its fragility line unless it holds on the harness-clean cases. (b) Non-inferiority shown:
  the pitch says a judge ranked as well as hidden tests on benchmarks. An excess with an interval above 0: the pitch
  may say a judge ranked worse than hidden tests on these tasks, never that judges cannot rank agents.
- **What it changes.** Rung 3 and rung 6 of the evidence ladder. Wedge B's argument does not change either way: it
  rests on production and independence (D9 audit, MAY CLAIM item 2).

### 1.6 J2: an AI judge against post-merge outcomes in production
- **Why.** D9's registered rule moved the case for outcome-graded trials to production, where hidden tests do not
  exist. No experiment yet tests a judge there.
- **Hypothesis (proposed).** On public agent PRs, a blind AI judge's score separates PRs that later needed a visible
  revert or fix-forward from those that did not only weakly, within the same repository.
- **Data.** E15's outcome labels (only if Gate 1 passes) on AIDev PRs of the 6 organisations with 1,000 or more agent
  PRs in Q1 2026 and 50 or more from a second product (L-E13-2). In three of them the second product has only 54–159
  PRs, so this test may be small.
- **Design.** Case-control sampling inside repository × product × month: every outcome-positive merged PR and matched
  negatives. The judge sees the PR view (issue, description, diff) and no outcome. Report within-repository AUC, and
  whether the judge orders the two products the way the outcome rate does.
- **Reading rule (proposed).** Within-repository AUC at most 0.60: production supports outcome grading beyond
  independence. 0.70 or more: the pitch says a judge may screen, and outcomes add calibration and independence.
  Visible outcomes are a lower bound, so this reading is printed with E15's visibility caveat.
- **What it changes.** One sentence in wedge B's argument.

### 1.7 X12a: are stronger agents' failures nearer misses?
- **Hypothesis.** D8's tier effect is not explained by stronger agents' failed runs passing more of the hidden tests.
- **Data.** Study D run records, if they hold per-test results (check this first).
- **Design.** Regress the reviewer's p(pass) on failed runs against the share of hidden tests passed and tier, with
  task fixed effects (data-lab seat).
- **Reading rule.** Tier coefficient with an interval above 0: the near-miss reading weakens. Tier effect vanishes:
  the pitch says stronger agents' failures are nearer misses, which still merge failing code.
- **What it changes.** D8's caveat line.

### 1.8 Follow-ups that E13, E14 and E15 raise
- **Release-close rule (buyer seat A6).** Replay E10's lane closed for 14 days after each agent or model release,
  from public changelogs. Reading: if it holds both drift cases in expectation at more coverage than the CUSUM, offer
  it as the buyer-legible default; otherwise drop it. It shares the CUSUM's circularity; X7 scores both.
- **E13 in outcome units.** E13's H1 rests on merge rate, and in every owner the main product merged 6–33 points less
  (L-E13-2). Re-rank the two products in each of the 6 owners on E15's outcome label, and add draft status at open
  and time to first human action, to separate workflow from quality. Descriptive; it sets wedge B's primary outcome.
- **X2 and X6 in outcome units** if E15 reads switch or partial. X6's registered thresholds: a median break-even under
  $870 per escape means the strict lane loses money for the median buyer; over $1,500 it survives as an option. Today
  it is a coin flip at about $500–1,000 (L-E14-6).
- **Approver-product variance split (data-lab seat A5).** Repeat L-E4-1's variance split for AI-reviewer products on
  the AI-silent failure rate. Under 10% of variance: drop "comparison across customers" from the moat.
- **Free-proxy check (data-lab seat A3).** Rank E9's AI-reviewer products by how often developers act on their
  comments and by the failure label among PRs they left silent. Spearman 0.8 or more: the free proxy already ranks
  reviewers.
- **Data-line yield (data-lab seat A2).** Share of AI-silent failing PRs followed within 30 days by a merged commit that
  adds or changes a test. Low priority: Mainprise is processor only (ECONOMICS §7, about $0.13M a year).

### 1.9 Closed: do not rerun without new data
- Network lead time for drift: none (E12; L-E12-2, L-E12-4).
- Stratifying the random lane by pre-review signals: the null stands under one joint bound (X8; L-E14-14).
- Showing, with a holdout of 10% or less, that a 20% stand-in approver lane stays under 5 escapes per 1,000 of the
  organisation's agent PRs in label units: 0 of 32 (X1; L-E14-2).
- A live bound that buys coverage beyond a smaller lane: none met the success rule (X5; L-E14-8).
- Two independent AI reviewers in public organisations: 0 of 32 (X9; L-E14-7).

## 2. Wedge A: design-partner pilot protocol

**Question.** In this buyer's existing AI-approval lane, how many merged PRs per 1,000 later prove defective, in
stated units, with exact and anytime-valid intervals? The pilot measures; it never approves, blocks or merges.

### 2.1 Who qualifies
- An AI approver already merges agent PRs without a human approval (the lane exists).
- 5,000 or more agent PRs a quarter (K3's threshold), so that a 10% holdout of a 20% lane yields about 100 audits.
- A named owner of the change-management control, and an engineer who can run a self-hosted container.
- A signed "processor only, no training, no resale" clause (red team attack 15).
- A security review the buyer can finish in 3 weeks or less (buyer seat's limit), run on a security packet written in
  December: the self-hosted container, the token's scopes (FINAL_THESIS §4, "Security and data"), the fields stored,
  what leaves the perimeter, and seed custody (2.3). A role-played buyer expects 6–10 weeks for a vendor with no SOC 2
  report, pen test or insurance; if a buyer's process cannot treat a self-hosted, read-only tool differently, the
  February install dates slip.

### 2.2 Timeline and deliverables (60-day paid shadow pilot, $10–15k; SYNTHESIS §8, an assumption)
- **Before Day 0.** The prototype's fetcher reads one repository per call, makes at least two extra API calls per
  closed PR and has no rate-limit handling. An organisation-wide loop with rate-limit handling is built and tested on
  public organisations before the first install.
- **Day 0.** Install read-only, after the buyer's security review. Publish the configuration hash and seed commitment
  for period 1 to the buyer's control owner and, if one is engaged, the auditor.
- **Day 7.** A 90-day approval ledger: each AI approver's approvals, sole-approver merges and AI-only share by
  repository group, with human approvers pooled in anything that leaves the buyer's perimeter. If X11 reads 5% or more
  (1.2), up to 20 candidate approvals that may have been cast by an agent through a human's account, flagged by X11's
  rules for the buyer to check by hand (buyer seat's ask); otherwise none is promised. No detection rate is claimed.
  The 200-PR label check (2.7) starts on backfilled PRs.
- **Day 30.** Shadow estimate for period 1, the first Running Fix: designated, audited, escapes per 1,000 lane PRs in
  audit units, with intervals, and labels for PRs merged in the last 30 days marked incomplete. The label check's
  result (K5).
- **Day 60.** The Running Fix for period 1 with complete labels, the verifier's output after the seed is revealed, and
  a written answer to "what would you change?" (customer question 2).

### 2.3 Assignment: committed, verifiable, not re-rollable
- Designation is the prototype's rule ([`mainprise/README.md`](../../mainprise/README.md)): PR `owner/repo#N` is
  designated if `HMAC-SHA256(seed, key) / 2^256 < share`. Before each period, `sha256(seed)` and the configuration hash
  are published. The hash covers the dates, share, cap, seed commitment, optional beacon round, probation rule and
  the lane definition (lane rule and AI reviewer list).
- **Seed custody.** The buyer must not hold the seed without a beacon. Either Mainprise or the auditor holds it, or the
  schedule names a public beacon round published after the period ends. Commit-reveal stops choosing after the fact,
  not advance knowledge (prototype README). With a beacon, designations exist only once the period has ended, so
  beacon periods must be short (a week) for audits to start within 14 days of merge (2.5).
- **Analysis plan hash.** The pilot's analysis plan (this section, filled in) is hashed and published with the
  configuration hash. Changes start a new period.
- **Verification.** After the period the seed is revealed. Anyone with the lane PR list enumerated from the platform
  re-derives every designation and diffs it.
- **Probation.** 50% share for the first 50 PRs of a new agent product or repository (the prototype's example
  setting), then the period share.

### 2.4 Holdout share and power at realistic volumes
Default share 10%; 20% where the lane has fewer than 2,000 PRs a quarter. Plan arithmetic, exact 95% intervals at the
expected count; rates are escapes per 1,000 lane PRs in audit units:

| Agent PRs a quarter | Lane share | Holdout | Audits a quarter | If the true rate is 5 | If 20 | If 50 | Upper bound with zero escapes |
|---|---|---|---|---|---|---|---|
| 5,000 | 20% | 10% | 100 | 0 seen: 0–36.2 | 2 seen: 2.4–70.4 | 5 seen: 16.4–112.8 | 36.2 |
| 10,000 | 20% | 10% | 200 | 1 seen: 0.1–27.5 | 4 seen: 5.5–50.4 | 10 seen: 24.2–90.0 | 18.3 |
| 10,000 | 20% | 20% | 400 | 2 seen: 0.6–17.9 | 8 seen: 8.7–39.0 | 20 seen: 30.8–76.2 | 9.2 |
| 10,000 | 46% | 10% | 460 | 2 seen: 0.5–15.6 | 9 seen: 9.0–36.8 | 23 seen: 32.0–74.1 | 8.0 |
| 40,000 | 20% | 10% | 800 | 4 seen: 1.4–12.8 | 16 seen: 11.5–32.3 | 40 seen: 36.0–67.5 | 4.6 |

- Units. This table is per 1,000 lane PRs, the Running Fix's unit. The budgets of E10 and X1 are escapes per 1,000 of
  the organisation's agent PRs, counting only unaudited lane PRs. For a 20% lane with a 10% holdout, a budget of 5 per
  1,000 agent PRs is 5 ÷ (0.2 × 0.9) ≈ 28 per 1,000 lane PRs, and 2.5 is about 14.
- Why these rates: X1's stand-in lanes of 20% let through 4–8 label-unit escapes per 1,000 of the organisation's agent
  PRs counted per lane PR, and 10–16 in the registered unit, which takes the failure rate among lane PRs with human
  feedback (L-E14-3). As failure rates per 1,000 lane PRs, that is about 22–46, or 54–89 among lane PRs with feedback
  (median over organisations; E14 X1's
  [`redteam_checks.json`](../studies/E_agent_prs_in_the_wild/results/redteam_checks.json)). The label's recall of 0.31
  (L-E14-4) means real defects are likely more. The prototype's demo, on a stand-in audit label, found 68.7 per 1,000
  lane PRs in audit units (95% 31.9–126.4) in a replayed lane (an organisation's merged agent PRs treated as if
  AI-approved) where 85.7% of PRs had a human approval and Copilot's reviewer approved none. No real approver's rate is known.
- What this means: one quarter at 10,000 agent PRs tells a lane at 5 from a lane at 50, not 5 from 10. An interval
  wholly below a budget needs high volume and a lane far below it: an interval below a strict budget of 2.5 per 1,000
  agent PRs (about 14 per 1,000 lane PRs here) is reached in one quarter only in the 40,000 row, if the lane's true
  rate is about 5. The report then states the interval, never that the budget is met (§2.11). In public
  data no organisation could show a 20% lane under 5 per 1,000 agent PRs in label units with a holdout of 10% or less (X1, L-E14-2),
  which is why the pilot reports estimates.
- **Audit cost is the dial.** At $210 a deep audit (ECONOMICS §4.1, an assumption), 200 audits a quarter cost about
  $42k of engineer time; a normal post-merge review at about $50 (ECONOMICS §3) costs about $10k. At 5,000 agent PRs
  (100 audits) the same figures are about $21k and $5k. These costs fall on the buyer, on top of the fee. The buyer
  picks the audit depth before the period, and it goes into the analysis plan hash.

### 2.5 The audit
- Designated lane PRs are audited within 14 days of merge by the buyer's engineers, against a defect list written
  before the period (functional bug, failing test, security issue, other), so that "bugs and failing tests" and "any
  defect" units can both be reported (E14 X2 showed the unit decides the reading).
- **Blind to arm.** The audit queue mixes designated lane PRs with a random 5% of human-reviewed control PRs, drawn by
  the same HMAC rule under a second seed. Auditors see an exported issue-and-diff view without the approval history.
- Lane against control on the audit label is descriptive: at 200 audits in each arm, a lane at 20 per 1,000 against a
  control at 10 is detected with power about 0.13 (plan arithmetic). The pilot does not claim a lane-control difference
  from audits.

### 2.6 The outcome label, inside the buyer's perimeter
- The prototype's metadata label runs in the buyer's container on all lane and control PRs: a revert or fix-forward
  that names the PR within 30 days, or main red on its merge commit. Linked Sev2+ incidents are added if the buyer
  links incidents to PRs.
- Only PR metadata is read; no code or comment text is kept. Only the lane's PR keys and merge times (for designation
  and verification), the designation file and aggregate reports leave the perimeter.
- The approval ledger file lists approvals per account, human logins included, so it stays inside the perimeter, and
  reports pool human approvers. The prototype writes those per-person rows to `ledger.json` today, sorted by approvals
  (its README says so); pooling or hashing human logins when the file is written is a code change to make before the
  first install.
- Labels for PRs merged in the last 30 days are marked incomplete, as the Running Fix does today.

### 2.7 The 200-PR blind label check (K5)
- 200 PRs from the backfill, merged 30–120 days before install, so their 30-day outcome windows are complete on day
  0 and the result can meet K5's date: 100 that the metadata label flags and 100 it does not, drawn at random and
  weighted back to the population. Two staff engineers judge each one blind to the label and the arm, against the same defect
  list. Disagreements go to a third.
- Report precision and recall with exact intervals. K5 fires if precision is under 0.70 or recall under 0.31: the
  metadata label is not used as a unit, and reports use audit units only.
- This is the program's first human reference for any label. Every label figure so far, including the 0.31 recall
  used as K5's threshold, rests on one AI annotator's blind labels of 400 PRs, without human adjudication, and on a
  different label: the comment label (L-E14-4).
- Limit: if defects are rare among unflagged PRs, 100 negatives find few of them and recall stays wide. Say so in the
  report rather than enlarging the claim.

### 2.8 Analysis: intention to treat
- Every designated PR stays in the denominator whether or not it was audited. Unaudited designated PRs are reported
  with the worst case (all counted as escapes), as the prototype does.
- Estimator: escapes per 1,000 lane PRs, Hajek-weighted when shares differ. Intervals: Clopper–Pearson for equal
  shares, Fay–Feuer for weighted strata, and the prototype's anytime-valid bound (L-E14-10, L-E14-11). Units always
  printed.
- Per approver: escapes per 1,000 audited PRs within the holdout, not reweighted to the lane. Human approvers pooled.
- The vocabulary guard stays on: no "certif" words and no "within budget" wording.

### 2.9 Gaming and interference
- **Re-roll rate.** Designated PRs that are closed and replaced by a new PR with the same branch or title, or whose
  merge moves across a period boundary. Under 2% (statistician seat) in each arm.
- **Control drift.** An interrupted time series of the control group's label rate before and after the pilot starts.
  The shadow pilot changes nothing for authors, so a shift points to a measurement problem.
- **Optional live fast lane.** Only if the spike (1.3) passes and the buyer asks. Then the estimand changes: compare
  30-day outcomes of PRs randomized to skip review against PRs randomized to review, all assigned PRs counted, with
  rejected PRs scored 0. The statistician seat's arithmetic: at 10,000 PRs a quarter, 350 lane PRs and a 1% control
  post-merge rate, a 2.7-point excess has power about 0.8; pool three customers over two quarters. The CUSUM runs as
  a drift alarm, not as a promise.

### 2.10 Stop and kill rules
Per pilot (proposed, fixed in the analysis plan):
- Any designation discrepancy the verifier finds that is not a documented error: estimates are withdrawn for that
  period and the cause is published to the buyer.
- Under 90% of designated PRs audited within 21 days: worst-case bound only. Under 70%: the period yields no estimate.
- Re-roll rate of 2% or more: seed custody moves to the auditor or a beacon, and the period restarts.
- Security review longer than 3 weeks (buyer seat's limit): record as a sales failure.

Across pilots (FINAL_THESIS §9):
- K1: under 3 of 20 qualified leaders sign a $10k+ pilot by 23 Feb 2027.
- K5: the metadata (revert and fix-forward) label's precision under 70% on the 200 PRs, or its recall under 0.31, by
  8 Mar 2027: reports use audit units only.
- K4: under 2 of 5 SOC 2 firms value an independent holdout, or 3 of 5 accept a vendor-run one, by 12 Feb 2027.
- At day 60, a buyer names no decision the estimate would change (customer question 2). Two of the first three
  pilots saying so ends wedge A as a paid product (proposed).

### 2.11 What a pilot may claim
- May: "In period P, a verifiable random X% of this lane's N merged PRs was audited; Y escapes per 1,000 lane PRs in
  [unit], 95% interval [a, b]; anytime-valid upper bound c." Per approver, inside the holdout.
- May not: that the lane is safe or meets a budget, or that any other buyer's lane runs at this rate.

## 3. Wedge B: randomized outcome trial protocol

**Question.** For this buyer's own work, which of two agent configurations (product, model or effort setting)
produces more merged changes that need no revert or fix within 30 days, at what cost per such change?

### 3.1 Why it is argued this way
- Production has no hidden tests. On benchmark tasks that have them, agents' own evidence mis-ranked the agents:
  bake-offs graded by the agents' own test receipts picked the worse system in 49–50% of comparisons, and completion
  claims were wrong about 4 times in 10 (L-E13-5, L-E13-6). Self-reports have not been tested as graders in
  production.
- From D9's audit (MAY CLAIM items 1–3, used whole): Under the pre-registered rule, an AI judge ranked these 14
  coding-agent systems about as well as hidden tests: at 50 tasks per bake-off it picked the worse system in 23.5% of
  non-tie pairs, against 13.4% for hidden tests on the same runs. The 10.1-point excess is not distinguishable from
  zero (task-bootstrap 95% CI −3.0 to +21.1 points). The case for outcome-graded trials therefore rests on production
  settings, where hidden tests do not exist, and on independence. It does not rest on this bake-off showing that AI
  judges fail. The judge ranked systems better than the agents' own test receipts: at 50 tasks receipts picked the
  worse system in 48.9% of non-tie pairs and the judge in 23.5% (difference +25.4 points, 95% CI +4.0 to +40.9).
  Resampling systems instead of tasks gives −4.2 to +46.2, so this depends on the systems compared.
- D9's caveats: the test could not separate the two rates; it did not show them equal. Reviews were blind to system,
  model and outcome, but not to harness class (630 of 660 swelike-py cases marked; the judge scored those runs 1.4–2.1
  points lower at equal outcome; without that gap H1's lower bound is −1.2 to −0.5 points, so it still fails,
  narrowly). 742 of 1,540 cases (48%) came from a registered re-review round about 2 points higher, with no effect on
  H1–H3; 388 cases (25%) broke the batch rule, with no detectable effect. H2 depends on the systems. Most systems
  were underrated, by 5 to 7.5 points on average, depending on the review round. Truth is noisy for the effort sweep.
  D9's prompts arrived inside a short preamble, unlike D5's. The reviewer-family item is descriptive, verdict
  only. Two flags in the result file are misleading as printed. Scope: 14 python-cohort systems, 110 benchmark tasks
  with hidden tests, one reviewer model family, one prompt
  ([`D9_verify.md`](../studies/D_deployed_agents/audits/D9_verify.md), required caveats).
- Independence: a buyer choosing between vendors should not have one vendor's model grade them. This is a design
  property, not a measured defect: public data show no evidence that a vendor's reviewer goes easier on its own agent
  (−2.6 points, 95% CI −11.8 to +6.0), and the test cannot see gaps under about 10 points (L-E9-7).

### 3.2 Prerequisites
- One owner of agent spend, at $250k a year or more (customer question 10).
- A dispatch hook: tasks are assigned to an agent by a system the buyer controls (issue router, orchestration queue).
- A wedge-A pilot already running, so that the randomizer, seeds, outcome label and ledger are installed.
- At least two configurations each fit for the same task pool.

### 3.3 Randomization
- **Unit:** a task (issue or ticket) at dispatch, before any agent sees it.
- **Rule:** the prototype's HMAC rule keyed on the canonical task ID, under a committed seed. Assignments are known at
  dispatch (they must be); the seed is revealed after the trial so anyone can check that every assignment followed
  the rule.
- **Blocking:** within repository and week, because the repository carries about a third of failure-report variance
  and the product about 6% (L-E4-1).
- **Overrides:** a re-dispatch to the other arm is logged and counts against the assigned arm (intention to treat).
  Re-filing a task to re-roll it is the trial's re-roll rate; under 2%, as in 2.9.

### 3.4 Outcomes
- **Primary:** success per assigned task: a PR merged within 14 days and no revert or fix-forward naming it within 30
  days. Unfinished tasks score 0.
- **Secondary:** agent cost per success; reviewer minutes; time to merge; audit-confirmed defects on a random 10% audit
  of merged PRs per arm.
- **Not outcomes:** agents' receipts and completion claims (L-E13-5, L-E13-6). An AI judge's score may be reported as a
  labelled secondary, never as the decision outcome.
- **Merge rate is not enough on its own.** In every public owner the main product merged 6–33 points less than the
  second, which fits a workflow pattern as well as a quality gap (L-E13-2). Randomizing tasks removes task mix, not how
  operators treat each agent; the trial measures each configuration as the team uses it, and says so.

### 3.5 Power
- From E13: at the six public owners' volumes, a quarter-long 50/50 split detects about a 5-point merge-rate
  difference (L-E13-4).
- Plan arithmetic, fixed-sample, two-sided 5%, power 0.8, tasks per arm:

| Base rate (illustrative) | Difference to detect | Tasks per arm |
|---|---|---|
| Success 60% | 10 points | 385 |
| Success 60% | 5 points | 1,531 |
| Success 60% | 3 points | 4,231 |
| Post-merge failure 2% | 1 point | 2,316 |
| Post-merge failure 2% | 0.5 point | 10,793 |

- An anytime-valid design needs more tasks than these fixed-sample figures. The trial's pre-registration sizes it by
  simulation with the buyer's own base rates (from the wedge-A pilot) and E15's.

### 3.6 Sequential monitoring
- Weekly looks on the primary outcome with an anytime-valid confidence sequence for the difference between arms
  (betting or mixture-martingale methods; Howard et al., 2021), so that looking does not inflate error.
- The primary outcome matures 30 days after merge. Monitor merge-stage success weekly; decide on 30-day success.
- **Stop for a decision** when the sequence excludes 0 and its near end passes the buyer's pre-stated margin.
- **Stop for no difference that matters** when the whole sequence sits inside ± that margin.
- **Guardrail:** stop an arm if its 30-day failure rate exceeds the other's with the sequence excluding 0.
- **Maximum:** one quarter, then report the interval as it stands.

### 3.7 Analysis and report
- Intention to treat on assigned tasks; per-arm success, difference with its confidence sequence, cost per success,
  override and re-roll rates, and units on every number.
- Results hold for this buyer, these repositories and this period. No ranking of agent products in general.

### 3.8 Kill rules
- No single owner of agent spend, or spend under $250k a year (customer question 10): wedge B is not offered there.
- Fewer than 2 of the first 3 wedge-A pilots have a dispatch hook and an agent-spend owner willing to randomize
  (proposed): wedge B stays a story, and the venture case falls back to the $20–60M outcome a role-played judging memo
  puts on wedge A alone (FINAL_THESIS §8). Agent spend usually has a different budget owner from the
  change-management control, so a wedge-A pilot does not bring that owner with it.
- Override rate over 10% of assigned tasks (proposed): the trial measures operator choice, not configurations; stop.

## 4. The ten customer questions and their kills (red team §5)

| # | Ask | Question | Kill criterion | Ties to | By |
|---|---|---|---|---|---|
| 1 | Engineering leaders | What share of your agent PRs merge on an AI approval alone? | Fewer than 5 of 20 run an AI-only lane at 5,000+ agent PRs a quarter | K3 | 29 Jan 2027 |
| 2 | Engineering leaders | If AI-approved PRs failed after merge at X% against Y% for reviewed PRs, what would you change? | Most say nothing | Wedge A's value | 18 Jan 2027 |
| 3 | Leader, CISO, counsel | Will you co-sign a tolerance in any unit? | None at 5+ per 1,000, and none accepts a dollars-for-hours trade | K2 | 29 Jan 2027 |
| 4 | Engineering leaders, SRE | Which outcomes do you track, and what does a shipped defect cost? | The cost is above X6's break-even (about $500–1,000 per escape; L-E14-6) and no outcome is tracked | Lane option; units | 18 Jan 2027 |
| 5 | Platform teams | Would you build the holdout yourself? | Most would, and none values provenance, comparison across approvers or attestation | K7; moat | 18 Jan 2027 |
| 6 | SOC 2 auditors | Would a vendor-run holdout with an exportable log and seed suffice? | 3 of 5 say yes | K4 | 12 Feb 2027 |
| 7 | SOC 2 auditors | Can AI-approved changes with this evidence pass change-management testing? | All 5 say no | K4 | 12 Feb 2027 |
| 8 | Engineering leaders | How many AI approvers and source-control platforms do you run? | Fewer than 5 of 20 run two or more | Moat | 18 Jan 2027 |
| 9 | GitHub, Dash0 | Would you expose holdout assignments through an API? | Both refuse and ship their own post-merge report | K7 | 23 Feb 2027 |
| 10 | Owner of agent spend | Who owns agent spend, and would they randomize dispatch? | No single owner, or under $250k a year | Wedge B | 18 Jan 2027 |

Rules for the conversations: ask before showing any number; write answers down the same day; count a kill only on
the stated threshold; report every answer in the 8 March decision memo, including the ones that do not fit.

## 5. Research papers to write

Each paper uses only RESULTS.md wording and its audits' MAY CLAIM lists, names no reviewer model family, and states
its limits in the abstract.

1. **"Completion claims and receipts do not rank coding agents: Study D, E13 and a pre-registered AI-judge test."**
   - Evidence: a confident "done" at within-task AUC 0.50 (L-D-1); hidden tests failed in 44.6% of 7,809 runs with
     "done", a tests-pass claim and green own tests (L-D-3); receipts and claims mis-rank (L-E13-5, L-E13-6); D9 with
     MAY CLAIM items 1–3 whole and all eleven required caveats.
   - Replaces the dated draft [`say_do_gap.md`](../paper/say_do_gap.md), whose framing and three findings were
     superseded.
   - Ready now. Preprint target: 31 Jan 2027.
2. **"An outcome-blind AI reviewer rates stronger agents' failures as likelier to pass" (D8, with the replication).**
   - Evidence: D8's pre-registered H1–H3 (L-D8-1 to L-D8-3); the post hoc harness check with its MAY CLAIM lists;
     J1's replication across families.
   - Waits for J1. Without J1 it can only be a short note with the one-family and harness caveats.
3. **"Measuring AI-approved code changes with a verifiable random holdout."**
   - Method: commit-reveal HMAC designation, anytime-valid bounds, the prototype. Evidence, all for a random lane in
     replay and in label units: the randomization worked (lane PRs failed at 0.98 times the reviewed rate; L-E10-5);
     in a live-accounting version (E14 X5(b)), escapes estimated from the reviewed PRs matched realized escapes, pooled
     (49.3 vs 49.7; L-E14-10), as randomization makes them unbiased by design; realized escapes beat the bound about one
     time in nine (L-E14-11).
     For stand-in approver lanes: 0 of 32 organisations could show, with a holdout of 10% or less, that a 20% lane
     stays under 5 escapes per 1,000 agent PRs (L-E14-2). Negative results: no network lead time (L-E12-2), no
     stratification gain (L-E14-14).
   - Preprint as exploratory now; a confirmatory version after X7.
4. **"What comment-based failure labels measure."**
   - Evidence: precision 0.59 (0.52–0.67) and recall 0.31 (0.24–0.40) against 400 PRs blind-annotated by one AI
     annotator, without human adjudication (L-E14-4); E15; the pilots' 200-PR human checks, if any.
   - After E15.
5. **"Online-record bias in within-unit evaluations of agent track records" (E7b).**
   - Evidence: within-repository AUC moved from 0.506 as first computed to 0.519 once the bias was removed (L-E7b-1,
     L-E7b-2); 1.33x inside an organisation (about 1.25x for the typical large owner), 1.10x inside a repository,
     2.11x across organisations (L-E7b-3 to L-E7b-5).
   - A short methods note. Ready now.

A sixth paper, on pilot results, waits for pilots.

## 6. The five items to start first
1. **Run E15** as registered, 14–21 Dec. It sets the unit of every report and gives the base rates for pilot power.
2. **Hold the 20 buyer conversations and 5 auditor conversations** with the ten questions, by 18 Jan and 12 Feb.
   They test K1–K4 and wedge B's gate.
3. **Run X11 and the required-check spike**, 28 Dec – 4 Jan, before the buyer calls, so Day 1 and the optional live
   lane are described as they are.
4. **Pre-register the wedge-A pilot protocol** (section 2) and send proposals in January: auditor-held or beacon seed,
   10% default holdout, blind audit with a 5% control mix, the 200-PR label check, intention-to-treat analysis and
   the kill rules. Write the security packet (2.1) in December, and before the first install build the
   organisation-wide fetcher loop and pool human logins in the ledger file (2.2, 2.6).
5. **Pre-register X7 now** and run it once when April–November 2026 public data are reachable; it is the only route to
   a confirmatory replay claim and to an unseen test of the CUSUM.
