# E14 pre-registration: the red team's $0 checks

Written on 2026-12-10, after the red team's consolidation (`research/thesis/redteam/REDTEAM_SUMMARY.md`) and before any
E14 code or result exists. No E14 number has been computed. The designs and readings below adopt the summary's
experiments X1, X2, X5, X6, X8 and X9, and make them exact.

Two of the summary's experiments are not run here:
- **X7, a held-out quarter of April–November 2026, cannot be run at $0 in this session.** The newest public AIDev
  snapshot (modified 2026-10-21) still ends on 2026-03-31. This session's GitHub access reaches one repository only.
  X7 stays in the 90-day plan.
- **X3, post-merge labels,** needs repository histories that AIDev does not hold. It is left to pilots.

Shared settings, unless stated: data and units as in E10 (`E10_PREREG.md`); budget B in escapes per 1,000 PRs;
audits or holdout pi = 10%; the test period Jan–Mar 2026 is primary and dev Aug–Dec 2025 secondary; 50 draws.

## X1. Can a holdout certify a realistic AI-approval lane?
**Why.** Buyers already run AI-only lanes of 19–58% of PRs. E10's lane is 3.5% at the median organisation.

**Stand-in lanes.** For each of the 32 focal organisations and each lane size L ∈ {20%, 40%, 60%} of its PRs, rank
its PRs by four pre-review signals and take the lowest-risk L as the stand-in approver lane:
- (a) AI-reviewer silence before human feedback (E11's S3), then size;
- (b) size before feedback (E11's S1);
- (c) file kind, then size (S2);
- (d) random, as a reference.

Silence is not approval (`E9_verify.md`). These lanes only stand in for what an approver might pass.

**Measures.**
- The lane's failure rate f_L among its PRs with human feedback, on `fail` and `fail_other`.
- Escapes per 1,000 of all PRs, L × (1 − pi) × f_L × 1,000. Report it at pi = 5%, 10% and 20%.
- The holdout share pi* needed for the exact one-sided 95% bound, computed from the organisation's own quarter of
  holdout PRs, to certify the lane at B = 2.5, 5, 10 and 25. Report "never" when even pi = 50% cannot.

**Reading.**
- Fewer than 8 of 32 organisations can certify a 20% lane at B = 5 with pi ≤ 10%: drop "certified" for approver
  lanes, and sell estimates with intervals.
- 16 or more: keep certification as a tier.
- If the stand-in lanes' escapes exceed 5 per 1,000 at the median, strict budgets mean rolling approver lanes back.
  State that plainly.

## X2. Escapes in recall-corrected units
**Why.** The comment label has precision about 0.59 and recall about 0.31 against blind annotation. E10's budget is in
label units.

**Design.**
- Recompute precision and recall, with bootstrap intervals, for `fail` and for `fail_other`. Use the 400-PR blind
  sample (`results/annotation_validation.json` and its source annotations), weighted to the population.
- Restate E10's pooled and per-organisation escapes as label escapes × precision ÷ recall.
- Then solve for the label budget that holds a true budget of 2.5: B_label = 2.5 × recall ÷ precision. Re-run E10's
  R-ALL at that label budget, and report coverage.

**Reading.**
- Corrected pooled escapes above 2.5: "within budget" is deleted everywhere, and restated as "within budget in
  label units; about X in annotation units".
- 2.5 or below: it is kept, with its interval.

The recall-matched coverage is the honest coverage at a true budget of 2.5.

## X5. A bound a live system can compute, under drift
**Why.** E10's bound uses a window 14–70 days old. Its misses were drift, and the walk-forward failure rate of the
bound was never measured.

**Design.**
- **(a) Walk-forward exceedance.** For each focal organisation and 14-day period, from the earliest period with a
  valid window up to March 2026, test whether the reviewed eligible PRs' realized failure rate in [t, t + 14d)
  exceeds U_t. Report the share of organisation-periods, with the binomial expectation at a 95% bound (5%) for
  comparison.
- **(b) Concurrent accounting with an anytime-valid bound** (the statistician's design). The lane share is updated
  daily:
  - Estimated escapes are the unaudited lane PRs whose 7-day outcome is due, times the failure rate of the
    concurrent control: eligible non-lane PRs opened in the same 14-day period.
  - The bound on that rate is an anytime-valid upper confidence sequence (a beta-binomial mixture, or a betting
    confidence sequence; one is fixed in the code before running and logged).
  - The share for the next day is the largest share that keeps the upper bound on cumulative estimated escapes at or
    under B × cumulative PRs ÷ 1,000. Unspent budget carries forward within the quarter.
  - The cap is 0.5, probation is as in E10, and n < 50 control PRs means no lane.
- **(c) CUSUM** on the control group's 3-day failures, parameters set on dev only. The alarm closes the lane for 14
  days.
- **(d) E12's faster local guard (G2)** as the comparator.

**Reading.**
- Exceedance over 10% of organisation-periods: sell only "expected ≤ B".
- Success for (b) or (c): median pooled focal coverage at least 4.4%, at most 2 organisations over budget in
  expectation, and at most 6 realized.
- If no design brings nodetool-ai and vm0-ai within budget in expectation, K6 fires: shadow mode and approver rates
  only, no live lanes.

## X6. Does the strict lane pay for the median buyer?
**Design.** For each focal organisation in E10's R-ALL (test, median draw):
- the break-even cost per escape = $29 × coverage × its PRs ÷ its realized escapes. $29 is ECONOMICS.md's net value
  of a skipped review.
- Report the median and the share under $1,000.
- Repeat at B = 5 and 10, and in X2's recall-corrected units.

**Reading.** A median under $870 means the strict lane loses money for the median buyer (the VP's estimate of a
shipped defect, excluding failures CI would catch). A median over $1,500 means it survives as an option.

## X8. Do strata gain coverage under one joint bound?
**Why.** E11 certified each stratum separately, and smaller samples widened each bound.

**Design.**
- Re-run S1, S2 and S6 on E11's draws with one joint bound: a Fay–Feuer-type upper bound on the weighted sum Σ_k w_k
  f_k, with weights equal to the strata's lane shares.
- Choose shares to maximize coverage subject to the joint bound × (1 − pi) ≤ B / 1,000.
- A random-split placebo with S3's shares must lose about 0% against S0. If it loses more than 2%, the joint bound
  is mis-specified; report that and stop.

**Reading.** +25% coverage over S0 in both periods reopens stratification. Otherwise E11's null stands.

## X9. Market structure in public data
**Design.** In the test quarter, count:
- (a) organisations with two or more AI review products, each on 50 or more of their PRs (E9's reviewer
  identification);
- (b) groups of docs-only, tests-only or tooling PRs within one organisation with 800 or more agent PRs in the
  quarter.

**Reading.**
- (a) under 5 of the 32 focal organisations: drop "cross-vendor" from the wedge until pilots show it.
- (b) under 5: there is no certifiable low-risk lane a buyer could sign today.

## Integrity
- `redteam_checks.py` (X1, X2, X6, X9) and `live_bounds.py` (X5, X8) write `results/redteam_checks.json` and
  `results/live_bounds.json`. Each has a protocol log, implementation choices and changes_after_test.
- They import E10 and E11 code without modifying it. X5's E10 baseline must reproduce E10's R-ALL exactly.
- Independent checks, `audits/E14_verify_a.md` and `audits/E14_verify_b.md`, re-implement the headline numbers and
  list what may and may not be claimed.
- Everything is exploratory: the data were used before.
