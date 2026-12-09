# E8 pre-registration: can one organisation hold an error budget on its own agent PRs?

Written on 2026-12-09, after E6b's independent verification (`audits/E6b_verify.md`) and before any E8 code exists or
any per-organisation E6b number has been computed or looked at. The only per-owner numbers seen before writing this are
volumes (PR counts per owner in the test quarter) and the base failure rates of the 12 largest owners, printed while
counting volumes.

## Why this matters
A buyer is one organisation. E6b held a budget of 2.5 escaped failures per 1,000 PRs on the full public stream, which
pools 188,704 test-quarter PRs from 11,097 owners. Two round-1 audits (cf.buyer, feb.buyer) ran E6's per-lane
controller on single-organisation streams and found it almost never opened. A rough calculation says exact
certification of a 2.5-per-1,000 budget needs thousands of audited lane PRs. The largest public owner has 5,526
test-quarter PRs. If one organisation cannot certify its own lane but a threshold certified across many organisations
holds inside most of them, the product only works as a network. If one organisation can self-certify, the moat is
weaker. If neither holds, the per-organisation budget is out of reach at these volumes.

## What was already known
- E6b, full stream, selected design CERT/product/on: 11.2% fast-tracked, 1.65 escapes per 1,000 PRs, open 7 of 7.
- The E6b check found that the audits and probation, not re-certification, held the budget. A threshold frozen on
  Jan 1, with live records, audits and probation, ran at 2.19.
- E4: about a third of failure-report variance is between repositories, about 6% between products.
- Owners with at least 500 test-quarter PRs: 32 (21.5% of test PRs). Owners with 300–499: 50.

## Units and data
- Data: `data/cache/E/e4_features.parquet` and `clean_labels.parquet`, as in E6b. Closed PRs only, as in E6b.
- Owner: the GitHub account in the repository URL (`repo_url.split('/')[-2]`).
- Focal set: owners with at least 500 PRs opened 2026-01-01 to 2026-03-31. This is selected on volume only.
  Secondary band: owners with 300–499.
- Each organisation's budget is escapes per 1,000 of that organisation's PRs opened in the period. An escape is an
  unaudited lane PR with a human-reported failure (label `fail`, as in E6b).
- Budgets: B = 2.5 primary; 5.0 and 10.0 exploratory.

## Fixed, not tuned (from E6b's selected design)
- Score f_fb with A = 2; K_MIN 5.
- 14-day checkpoints from 2026-01-01; 56-day window with a 14-day lag; delta 0.05 split delta/3 across three strata.
- pi = 10% audits; probation for each deployment's first 20 lane PRs at 50%, weight 2.
- The product drift guard as in E6b.
- **Grid:** E6b's 60-level grid of thresholds, computed once from the full stream's pre-start eligible scores. Every
  organisation uses the same thresholds, which are in failure-rate units. An organisation with little history would
  otherwise have no grid.
- **Prior g:** the full stream's pre-start value, for every organisation, for the same reason.
- **Audit draws:** E6's seed-1 uniforms per PR as the primary draw, plus seeds 1–50 for stability (each seed draws one
  uniform per PR of the full stream, so a PR has the same draw in every design).
- Nothing is tuned per organisation or on test.

## Designs
- **D1 ISOLATED.** E6b's CERT/product/on run on the organisation's PRs alone. Its records, window, bound, product
  guard and probation all use only that organisation's PRs. History is the organisation's own PRs opened before Jan 1.
- **D2 NETWORK SLICE.**
  - E6b's CERT/product/on runs once on the full stream: the network controller.
  - Each organisation's PRs keep the lane decisions the network controller made for them. The network certifies one
    threshold, and each deployment is admitted on its own record, which is built from its own outcomes and audits.
  - Escapes, coverage and audits are then counted per organisation.
- **D3 NETWORK + LOCAL BURN-RATE STOP.** D2, plus a stop rule on each organisation's own audits. It is an overlay on
  the D2 run.
  - At each checkpoint t from Jan 29 onward, take the organisation's PRs opened in [t−28d, t) and closed before t.
  - The burn rate is Ê / B. Ê is the Horvitz–Thompson escape estimate: the sum of (1−p_i)/p_i over audited failing
    lane PRs, times 1,000, over that set's PR count.
  - If the burn rate exceeds K, the organisation's lane admits no new PRs until the next checkpoint. It re-opens when
    the burn rate is K or less.
  - K = 2 is primary; K = 1 is secondary.
  - The overlay changes lane membership, escapes and audits for the organisation's PRs, not the network's records. A
    real system would also learn from the extra reviews, so the overlay slightly under-uses information.
- **D4 ISOLATED, MORE AUDITS (exploratory).** D1 with pi = 20% and pi = 30%.
- **Reference:** no lane (0% coverage, 0 escapes).

## Measures
Per organisation, over 2026-01-01 to 2026-03-31:
- coverage (share of its PRs in the lane);
- review skipped;
- escapes per 1,000 of its PRs;
- audit share;
- open checkpoints (of 7);
- 14-day periods over B (of 7; the last is 6 days long, as in E6b).

Aggregates over the focal set:
- the share of organisations whose lane opens at ≥ 1 and at ≥ 4 of 7 checkpoints;
- median coverage and pooled coverage (all focal PRs);
- the share of organisations at or under B for the quarter;
- the share of organisation-periods over B among periods with an open lane;
- pooled escapes per 1,000 focal PRs.

Every aggregate is reported for the primary draw and as the median and the 5th–95th percentiles over 50 draws. It is
broken down by volume band (500–999, 1,000–1,999, ≥ 2,000) and by tercile of the organisation's base failure rate.

Small numbers: at B = 2.5, an organisation with 500 PRs a quarter may have one escape (two put it over). Per-period
compliance is therefore secondary; quarter compliance is primary.

## Hypotheses (exploratory; the test quarter has been analysed before)
- **H1 (isolation fails).** D1 opens at ≥ 4 of 7 checkpoints in fewer than 25% of focal organisations (primary draw;
  also the median over draws).
- **H2 (the network threshold holds inside most organisations).** Under D2, at least 75% of focal organisations are at
  or under B for the quarter (median over draws), and pooled focal escapes are at or under B.
- **H3 (local monitoring fixes the outliers).**
  - D3 with K = 2 at least halves the number of focal organisations over B, compared with D2 (median over draws).
  - It keeps at least 70% of D2's pooled focal coverage.
- **H4 (the network covers more).** D2's pooled focal coverage is at least twice D1's.

Pre-declared reading:
- **H1 and H2 hold:** an organisation cannot certify its own lane at these volumes, but a network-certified threshold,
  with each deployment's own audited record, holds inside most organisations. That is a network effect.
- **H1 fails:** organisations of this size can self-certify, and independence is the remaining argument for a
  third party.
- **H2 fails:** environments differ too much for a shared threshold (as E4 suggests). Local monitoring (H3) or larger
  audit rates (D4) are needed, and the volume a buyer needs is reported from D4.

## Analyses fixed in advance
- The same four hypotheses on the secondary band (300–499).
- Exploratory budgets B = 5.0 and 10.0 for D1, D2 and D3.
- The label `fail_other` for D1, D2 and D3 at B = 2.5.
- The organisations over B under D2: their base rates, volumes and products, and whether D3 caught them, and when.
- How coverage under D1 changes with volume (descriptive), and the smallest volume at which D1 or D4 opens at ≥ 4 of 7
  checkpoints in at least half the organisations of a band.

## Integrity
- `org_controller.py` may import from `autonomy_controller.py` but must not modify it. A copied simulator that accepts
  an injected grid and prior must reproduce E6b's primary full-stream numbers exactly when given the values E6b
  computes.
- D2's network run must reproduce E6b's primary run exactly.
- Any change after the first test run is logged with its reason in `changes_after_test` in `results/org_controller.json`.
- An independent check (`audits/E8_verify.md`) re-implements D1, D2 and D3 for a subset of organisations and lists
  what may and may not be claimed.
