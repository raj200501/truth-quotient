# E7b pre-registration: what records are worth inside a unit, without the online-record bias

Written on 2026-12-10, after E7's independent check (`audits/code_areas_verify.md`) and before any E7b code or result.
No E7b number has been computed.

## Why
E7's check found a construction bias in within-unit comparisons of online records. A record at the time a PR opens
counts every PR in the unit that closed before. In a within-unit pair of one failure and one non-failure, the
partner's outcome is often inside the other's record (88% of E7's pairs), and that pushes the failure's score below
the non-failure's. With labels shuffled inside repositories, the registered statistic averages 0.39–0.41, not 0.5.
This is the ranking analogue of the fixed-effects bias with lagged outcomes (Nickell bias). On E7's sample, the
repository record's within-repository AUC was 0.40 as registered and 0.52 with the partner left out.

These earlier claims were computed the registered way:
- E2: within-repository AUC of the deployment record 0.506;
- E3: the riskiest 20% inside one organisation holds 24% of failures (1.2x), and inside one repository about chance;
- E5: within a repository, lane PRs are no safer (fixed-effects +0.92pp).

The thesis cites them as "what a record captures is mostly the environment". E7b re-estimates them without the bias.

## Data and labels
As in E2–E5:
- closed PRs; test period from 2025-10-01;
- records count only PRs that closed before the focal PR opened, smoothed as in E2–E5.

Labels:
- `fail` (original), which matches the cited numbers;
- `fail_other` and `fail_third`, as robustness checks.

## Three bias-free designs (all reported)
1. **Split sample.** Assign each test PR to half A or B with a fixed seed. Rebuild every record from pre-period PRs plus
   half-A test PRs only, and evaluate on half-B PRs only. Use seeds 11, 12 and 13, and report each seed and their
   mean. No evaluated PR's outcome is then in any evaluated PR's record.
2. **Frozen records.** Records are queried at min(open time, 2025-10-01), so no test outcome is in any record. These
   records are staler by design, so this is a lower bound on value.
3. **Leave-partner-out (AUC only).** For each within-unit pair, recompute both scores with the partner's own outcome
   removed.

Each design also gets a **null calibration**: labels permuted inside units (30 replicates). The bias-free designs must
average 0.50 (AUC) or 1.0x (capture) under it. Any that does not is reported as biased.

## Metrics, each as registered and in the three designs
- **M1 (E2):** within-repository AUC of the deployment record, and of the repository record over time, with
  repository-cluster bootstrap CIs.
- **M2 (E3):** the share of failures in the riskiest 20% by deployment record, ranked:
  - (a) across all organisations;
  - (b) inside each organisation;
  - (c) inside each repository.

  Report the ratio to 20%, with owner- or repository-cluster CIs.
- **M3 (E5):** the within-repository fixed-effects difference in failure rate between 20% lane PRs and the rest.
- **M4:** the across-organisation figures from M2(a), to show whether the 2.2x headline moves.

## Pre-declared reading
- **The environment reading holds** if, in the split-sample design (mean of the three seeds), the inside-repository
  AUC is below 0.55 and the inside-organisation capture is below 1.4x.
- **"Mostly the environment" is revised to "the environment, plus a modest within-unit signal"** if the inside-
  repository AUC is 0.55 or more, or the inside-organisation capture is 1.4x or more. Every place the thesis cites the
  old numbers is then updated.
- The across-organisation 2.2x stands only if M4 moves by less than 0.2x.

## Integrity
- `within_unit_bias.py` writes `results/within_unit_bias.json`. It imports E2–E5 code without modifying it. It must
  reproduce the registered values (0.506, 1.2x, +0.92pp) before computing the new ones.
- An independent check, `audits/within_unit_bias_verify.md`, re-implements the split-sample design for M1 and M2(b),
  and lists what may and may not be claimed.
