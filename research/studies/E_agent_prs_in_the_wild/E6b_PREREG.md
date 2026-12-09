# E6b pre-registration: autonomy error budgets, a fast-lane controller that keeps working under drift

Written 2026-12-09, before any E6b design was run on any data. Module to be written: `autonomy_controller.py` (new;
`certified_autonomy.py` stays as published). Output: `results/autonomy_controller.json`.

## What was already known when this was written
- E6 (`certified_autonomy.py`), and its audit `audits/E6_skeptic.md`:
  - **Set-and-forget drifts.** A lane certified once and left blind drifted over its per-lane target in Feb–Mar 2026.
  - **The live controller locked itself out.** It certified from labelled history, then shut at the first checkpoint
    whose window held its own 90%-unaudited lane PRs. Near target, a 10% audit sample cannot pass the exact bound.
  - **Started later, it breaks its target.** Started on Jan 15, Jan 29 or Feb 12, it ran over target.
- From the audit's dev-only runs (Aug–Dec 2025) of an escapes-per-1,000 target, no drift guard, no probation:
  - budget 2.5/1,000: 10.6% coverage at a 1.81% lane failure rate; open 9 of 11 checkpoints; 4 of 11 periods over budget;
  - budget 1.0/1,000: 2.0% coverage; 3 of 11 periods over budget.
- **No E6b design has been run on Jan–Mar 2026.** The test quarter has been used before, for E5, E6, v0 and the E6
  audit. Every test result below is therefore **exploratory**, and a prospective test needs new data (a pilot).

## Fixed, not tuned (carried over from E6's frozen design)
| Setting | Value |
|---|---|
| Risk score | `f_fb` (smoothed failure-given-feedback of the deployment, A=2) |
| Minimum record (K_MIN) | 5 observed PRs with feedback |
| Checkpoints | every 14 days |
| Certification window | 56 days, ending 14 days before the checkpoint (lag 14); only PRs closed before the checkpoint |
| Error rate | delta = 0.05 |
| Threshold grid | 60 quantiles (1%–90%) of the pre-start score among eligible PRs |
| Sentinel rate | pi = 10% (also run at 5% and 20%) |
| Records | Horvitz–Thompson: a sentinel's outcome enters with weight 1/pi; an unaudited lane PR enters with weight 0 |

Primary outcome label: `fail` (any human-reported failure), as in E6, for comparability. Secondary:
`fail_third` from `clean_label.py` (a failure reported by a human who is neither the PR's own account nor addressing the agent).

## The target: an escape budget
- **Definition.** An escape is a failure in a fast-lane PR that was not audited. The budget B caps escapes per 1,000
  agent PRs, counting every PR in the stream as the denominator. This is the error budget of SRE practice, applied to
  agent autonomy.
- **Values.** Primary B = 2.5 per 1,000. Also reported: B = 1.0 and 5.0.

## Design families (9 designs, all selected on dev only)
**CERT: certify against the budget at each checkpoint (6 designs).**
- **The bound.** For a candidate threshold theta, the window splits into three strata:
  - a: fully observed PRs that the candidate lane would contain;
  - b: lane PRs audited at the base rate pi;
  - c: probation lane PRs audited at 50% (when probation is on).

  Each stratum gets an exact Clopper–Pearson upper bound at delta/3: U_a, U_b, U_c. The bound is
  E_ucb(theta) = [(1−pi)·(n_a·U_a + N_b·U_b) + 0.5·N_c·U_c] / N_w, where N_w counts all window PRs (same filter).
- **The test sequence.** Candidates are tested in fixed sequence from the most conservative theta upward. Candidates
  with fewer than 200 **labelled** PRs (n_a + n_b + n_c) are skipped, not tested. The lane takes the last candidate
  that passes before the first failure. If the first tested candidate fails, the lane closes until the next checkpoint.
- **Drift guard G**, one of three:
  - none;
  - all: inflate E_ucb by max(1, R), with R = (x_rec + 5) / (n_rec·p_win + 5).
    - x_rec and n_rec are the 7-day failures and the count of fully reviewed (non-lane) PRs opened in
      [t−21d, t−7d).
    - p_win is the 7-day failure rate of fully reviewed PRs in the certification window.
    - "7-day failure" means the PR failed and closed within 7 days of opening. This matches the horizon for both
      sets, so censoring does not bias the ratio.
    - The guard never relaxes the bound.
  - product: the same ratio per agent product, weighted by the candidate lane's window composition (share of its PRs
    from each product).
- **Probation P**, one of two:
  - off;
  - on: a deployment's first 20 fast-lane PRs are audited at 50% (stratum c, HT weight 2). The extra audit cost is
    reported.
- **Grid.** G (3) × P (2) = 6 designs.

**ACI: online control of escapes from audit feedback (3 designs).**
- The lane admits the eligible PRs whose score is at or below the q-quantile of the threshold grid.
- **Start.** q_1 is the CERT/none/off certification on the imported history at the start date.
- **Update.** At each checkpoint, q ← clip(q + eta·(B − Ê)/B, 0, 0.9).
  - Ê is the Horvitz–Thompson estimate of escapes per 1,000 PRs among PRs opened in [t−28d, t−14d), from audited
    lane PRs closed before t.
  - The same estimate is computed from failures of fully observed PRs that would have been in the lane. Such PRs
    count as escapes with probability (1−pi).
- **Theory.** This is adaptive conformal inference (Gibbs & Candès) applied to a risk budget. Its long-run average
  error tracks B under arbitrary drift, up to a 1/(eta·T) term. It gives no per-period guarantee.
- **Grid.** eta ∈ {0.02, 0.05, 0.10}.

## Selection rule (dev only: start 2025-08-01 with history imported, evaluate Aug 1 – Dec 31 2025, B = 2.5, pi = 10%)
- **Period.** A period is a 14-day checkpoint interval. A period's escape rate counts escapes among PRs opened in it,
  divided by all PRs opened in it.
- **Qualifying.** A design qualifies if both hold:
  1. its overall dev escapes per 1,000 are at or below B;
  2. at most 2 of the 11 dev periods are over B.
- **Pick.** Among qualifying designs, pick the largest dev coverage.
- **Fallback.** If none qualifies, pick the design with the fewest periods over B, breaking ties by larger coverage.
  Report that the criterion was not met.
- **Order.** The selection is coded and executed before any test run. The chosen design and the full dev table are
  written to the JSON first.

## Test (exploratory): Jan 1 – Mar 31 2026, frozen selected design
- **Runs.**
  - Primary: start Jan 1, B = 2.5, pi = 10%.
  - Start-date sweep: Jan 15, Jan 29, Feb 12. The E6 audit showed start dates matter.
  - pi ∈ {5%, 20%}; B ∈ {1.0, 5.0}; secondary label `fail_third`.
- **References**, at the same budget:
  - set-and-forget: theta certified once on Jan 1 from full-label history, no audits, so every lane failure is an
    escape;
  - the E6 per-lane controller as published;
  - the best static lane in hindsight (full labels; not achievable).
- **Unselected designs.** All 9 designs are also run on test and reported as "not selected". Conclusions use only the
  selected design.

## Hypotheses (exploratory on test; primary run unless stated)
- **H1 (no lock-out).** The lane is open at ≥ 5 of the 7 test checkpoints.
- **H2 (budget held).** Overall test escapes per 1,000 ≤ B, and ≤ 2 of 7 periods are over B. Holds for at least 3 of
  the 4 start dates.
- **H3 (useful).** Coverage is at least 50% of the best static lane in hindsight at the same budget.
- **H4 (beats both E6 references).** Fewer periods over B than set-and-forget at the same budget, and more coverage than
  the E6 per-lane controller.

Reporting: every hypothesis is reported as met or not met, with the numbers. If H2 fails, the per-period table and the
cause analysis (late entrants, product shift, blindness), as in the E6 audit, are reported for the selected design.

## Changes after a test run
- Any code change after the first test run is logged in the JSON under `changes_after_test`, with its reason.
- Everything (dev and test) is then rerun.
- A design change after any test run voids "selected on dev": that result is reported as post hoc.

## Simulation study (secondary, descriptive): `autonomy_sim.py`, `results/autonomy_sim.json`
**Why simulate.** Synthetic streams have known per-PR failure probabilities, so violations are ground truth and the
replay's single quarter is not the only evidence.

**Calibration to the AIDev dev period.** Fit these and write them to the JSON:
- deployment arrival;
- per-deployment PR rates;
- per-deployment failure probability (beta fit);
- feedback probability;
- close-delay distributions, with failing PRs slower.

**Scenarios.**
- S0: stationary.
- S1: one product holding about 25% of PRs has its failure probabilities multiplied by 2.5 at day 70.
- S2: deployments arriving after the start have mean risk 1.5× that of incumbents.
- S3: a population-wide linear rise of 50% over 90 days.

**Controllers.** E6 per-lane (frozen design), CERT/none/off, and the selected E6b design, all at B = 2.5.

**Metrics.**
- probability that a period's expected escapes per 1,000 exceed B;
- long-run average escapes;
- coverage;
- lock-out frequency.

Replications are as many as about 60 CPU-minutes allow (≥ 30 per scenario), with Monte Carlo standard errors.
