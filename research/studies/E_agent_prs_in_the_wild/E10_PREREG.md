# E10 pre-registration: randomized fast lanes, certified by the PRs that are still reviewed

Written on 2026-12-09, after E8's independent check (`audits/E8_verify.md`) and before any E10 code or result exists.
No E10 number has been computed.

## Why
E8 found three things (exploratory):
1. **A risk-selected lane certified on one organisation's own audits never opens.** The exact bound needs about 1,460
   failure-free PRs in its 56-day window to open, and about 14,700 once its own lane PRs are in the window. The
   largest organisation's window held 4,090.
2. **A lane certified across the whole network breaks the per-organisation budget wherever it is material.** Only 2
   of the 13 organisations with at least 5% coverage stayed within budget.
3. **Inside an organisation, the network lane is no safer than a random lane of the same size and audit share.**

Point 3 suggests a different way to certify. If the lane is a uniformly random share s of an organisation's eligible
PRs, its failure rate equals that of the eligible PRs that were still reviewed. Those are the large majority and their
outcomes are observed. The lane's escape rate can then be bounded from the reviewed majority, not from sparse audits
of the lane. Randomization does the work that sparse audits cannot.

This is the logic of a randomized rollout (a canary release) applied to review: the reviewed PRs are the control group.
It is also the logic of skip-lot and continuous sampling plans in acceptance sampling.

## Units, data, budget
These are as in E8 unless stated.
- Data: `e4_features.parquet` and `clean_labels.parquet`, closed PRs, label `fail`; `fail_other` as a secondary.
- Owner: as in E8.
- Budget: B = 2.5 escapes per 1,000 of the organisation's PRs (primary); 5.0 and 10.0 exploratory. An escape is an
  unaudited lane PR with a failure.
- Audits: pi = 10% of lane PRs, with the same seed-s uniforms as E8.
- Lane assignment uses an independent uniform per PR, from `default_rng(1000 + s)` over the full sorted stream.
- **Two evaluation periods, both reported:**
  - dev: start 2025-08-01, evaluate Aug 1 – Dec 31 2025;
  - test: start 2026-01-01, evaluate Jan 1 – Mar 31 2026.

  The design has no tuned parameters, so both periods are tests. Both were used in earlier studies, so both are
  exploratory.
- **Focal organisations:** at least 500 PRs per quarter-equivalent in the period (≥ 500 in test; ≥ 833 in the 5-month
  dev period). Every organisation is also reported by volume band.

## Design R-ALL (primary)
For each organisation separately, using only that organisation's PRs:
- **Probation.** A deployment's first 20 PRs, counted from the start of history, are always reviewed. Its later PRs
  are eligible.
- **Checkpoints.** Every 14 days from the start.
- **Window.** At checkpoint t, the window holds the organisation's eligible PRs that are not in the lane, opened in
  [t − 70d, t − 14d) and closed before t: the reviewed control group.
- **Bound.** U_t is the exact Clopper–Pearson one-sided 95% upper bound on the window's failure rate (x failures in n
  PRs). It is inflated by the E6b "all" drift guard, computed on this organisation's own PRs: R = (x_rec + 5) /
  (n_rec × p_win + 5), with 7-day failures, never below 1. If n is under 50, the lane admits nothing.
- **Lane share.** Let e_t be the eligible share of the organisation's PRs in the window (eligible ÷ all its PRs opened
  in the window). Then:
  - s_t = min(0.5, (B / 1000) / ((1 − pi) × U_t × e_t));
  - each eligible PR opened in [t, t + 14d) enters the lane with probability s_t;
  - lane PRs are audited with probability pi.
- **Why this bounds escapes.** Escapes per organisation PR ≈ e × s × (1 − pi) × f_lane. With f_lane = f_reviewed by
  randomization and f_reviewed ≤ U_t, escapes ≤ B per 1,000 if the window's rate still holds. Drift is the only gap,
  and the guard addresses it.

## Variants (exploratory)
- **R-NOPROB:** R-ALL without probation; every PR is eligible.
- **R-STRAT:** inside each organisation there are two strata.
  - Stratum 1: PRs of deployments whose record is at or below the network threshold of that checkpoint, taken from
    the E6b CERT/product/on network run on the same period. Stratum 2: the other eligible PRs.
  - The budget goes to stratum 1 first: s_1 = min(0.5, budget / ((1 − pi) U_1 e_1)). Any budget left goes to
    stratum 2 by the same formula.
  - This tests whether network records add anything to randomization inside an organisation.
- **R-FIXED:** a naive fixed lane, s = 5% of eligible PRs at random, with no bound.

## Comparators
- **D1 and D2 from E8,** on the test period: E8's JSON per organisation.
- **D2 on dev:** E6b's CERT/product/on dev run, sliced per organisation exactly as E8 did. Recompute it with
  E8's code.

## Measures
Per organisation:
- coverage (share of its PRs in the lane);
- review skipped;
- escapes per 1,000;
- realized compliance (escapes ≤ B × N / 1000);
- **significantly over B:** a one-sided Poisson test of escapes against mean B × N / 1000, p < 0.05.

Aggregates over focal organisations:
- the share significantly over B;
- the share with realized compliance;
- pooled coverage and pooled escapes;
- median coverage;
- coverage by volume band.

Each aggregate is reported for the primary draw (s = 1) and as the median and 5th–95th percentiles over 50 draws.

## Hypotheses (exploratory; each evaluated on dev and on test, median over draws)
- **H1 (certifiable inside one organisation).** R-ALL's pooled focal coverage is at least 3%. E8's isolated certifier
  reached 0.04%.
- **H2 (holds the budget per organisation).**
  - At most 10% of focal organisations are significantly over B under R-ALL.
  - Pooled focal escapes are at or under B.
- **H3 (better than the network lane per organisation).** Fewer focal organisations are significantly over B under
  R-ALL than under D2.
- **H4 (the cost of randomization).** R-ALL's pooled focal coverage is at least 40% of D2's.

Pre-declared reading:
- **H1–H3 hold:** randomization makes per-organisation certification possible at these volumes, where risk
  selection plus sparse audits cannot. Inside one organisation, a certified autonomy level is a randomized rollout
  sized by the organisation's own failure rate.
- **H4 fails:** the price is coverage. The network's extra coverage comes from breaking per-organisation budgets.
- **H2 fails:** drift between the lagged window and the period defeats the bound. Report which organisations, and
  when.

## Integrity
- `randomized_lanes.py` imports E8's and E6b's modules without modifying them, and writes
  `results/randomized_lanes.json` with a protocol log, implementation choices and `changes_after_test`.
- An independent check, `audits/E10_verify.md`, re-implements R-ALL for a subset of organisations and lists what may
  and may not be claimed.
