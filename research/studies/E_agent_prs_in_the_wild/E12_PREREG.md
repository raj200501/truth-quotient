# E12 pre-registration: does a network see an agent's regression before one organisation does?

Written on 2026-12-10, after E10's independent check (`audits/E10_verify.md`) and before any E12 code or result
exists. No E12 number has been computed. Before writing this, the author looked only at column names, the data's
date range (PRs opened through 2026-03-31, closed through 2026-04-07) and PR counts by agent product and period. No
failure rate was examined.

## Why
E10 found that a random lane per organisation, sized by the organisation's own still-reviewed PRs, holds a strict
budget in expectation in 30 of 32 large organisations. Its realized misses were mostly drift:
- 34 of the 50 escapes in organisations realized over budget fell in 14-day periods where the reviewed PRs failed
  above the bound in force;
- nodetool-ai went from 1 failure in 644 window PRs to 10.9% in its last period, and its own drift guard stayed at
  1.0.

An organisation sees only its own PRs. A vendor that serves many organisations sees every organisation's PRs from the
same agent product. If an agent regresses (a model update, a harness change, a template change), the regression
should appear in many organisations at once. The network could then shrink every organisation's lane before any one
organisation has enough failures to notice.

This is the data network effect a venture case would need: each customer on the same agent makes every other
customer's lane safer. If drift is mostly local (a new project, a new contributor, a new code area), the network adds
nothing here and the moat must come from somewhere else. Both answers matter. E12 measures which holds.

## Data, units, periods
These are as in E10 unless stated.
- Data: `e4_features.parquet` (`agent`, `owner`, `created_t`, `closed_t`, `fail`) and `clean_labels.parquet`
  (`fail_other`, secondary label). Closed PRs only, as in E10.
- Organisation = `owner`. Product = `agent`. There are six products.
- **k-day failure:** `fail` and `closed_t − created_t ≤ k` days. The guard uses k = 7 (as E6b and E10) or k = 3.
- Periods as in E10: dev evaluates Aug 1 – Dec 31 2025; test evaluates Jan 1 – Mar 31 2026. Both periods were used in
  earlier studies, so every E12 result is exploratory.
- **Focal organisations:** as in E10 (32 in test, 4 in dev). The prediction analysis (Part A) uses every organisation
  that meets its data rule.

## Signals
Every signal is computed at a time d. It uses only PRs that were opened at least k days before d, so their k-day
outcome is known at d.
- **Local ratio, R_L(k).** The same as E6b's "all" guard, applied to the organisation's own non-lane PRs. It uses
  pseudo-count K = 5. The recent window is [d − 14d − k, d − k). The baseline is the k-day failure rate of the
  organisation's non-lane PRs opened in [t − 70d, t − 14d) and closed before t, where t is the latest checkpoint.
  - R = (x_rec + K) / (n_rec × p_base + K).
  - For k = 7 this is E10's guard exactly. For k = 3 the recent window is [d − 10d, d − 3d), one week.
- **Network ratio, R_N(k, a).** The same formula, computed for product a from every other organisation's PRs. All of
  the focal organisation's PRs are left out.
  - The network uses all of the other organisations' PRs, lane or not. Their lanes are small, and in a deployment the
    network also observes post-merge failures; this choice is logged. A sensitivity drops a random 6.4% of each other
    organisation's PRs to mimic their lanes.
  - The recent and baseline windows are the same as the local ratio's.
- **Global network ratio, R_G(k).** As R_N, but pooling all products (secondary). It separates product-specific shocks
  from calendar-wide ones.
- **Placebo network ratio, R_P(k, a).** R_N computed for product a at d − 56 days, i.e. eight weeks stale. It has the
  same distribution as R_N but no timely information, so it controls for the mechanical effect of shrinking lanes on
  noise.

## Part A: do other organisations' failures predict this organisation's next failures?
- **Units:** (organisation, 14-day period) pairs on E10's checkpoint grid, in each period.
- **Inclusion:** the organisation has ≥ 50 PRs in its baseline window and ≥ 10 PRs opened in [t, t + 14d).
- **Outcome:** x_next, failures (`fail`) among the organisation's PRs opened in [t, t + 14d).
- **Exposure:** n_next × p̂_base, where p̂_base = (x_base + 0.5) / (n_base + 1) uses final labels in the baseline
  window.
- **Model:** a Poisson GLM, with log link and offset log(exposure):
  - log E[x_next] = offset + β0 + β_L log R_L(7) + β_N log R_N*(7).
  - R_N* is the organisation's PR-weighted mean of R_N(7, a) over its products in the baseline window.
  - Standard errors are cluster-robust by organisation.
- **Secondary models:**
  - (i) adds log R_G(7);
  - (ii) uses k = 3 throughout;
  - (iii) adds 14-day calendar-period fixed effects, so the network effect comes only from product-specific
    deviations;
  - (iv) uses the `fail_other` label.

## Part B: does a network guard keep E10's lanes inside the budget during drift?
E10's R-ALL is re-run on the same 50 draws, with the same uniforms:
- lane assignment from `default_rng(1000 + s)`;
- audits from `default_rng(s)`.

Lanes are nested as a result: a smaller share removes PRs from E10's lane and never swaps them.

The guard is applied per PR and re-evaluated daily. For a PR of product a opened on day d, in an organisation whose
latest checkpoint is t:

- s = min(0.5, (B / 1000) / ((1 − pi) × U_t × e_t × G)).
- U_t is E10's unguarded bound at checkpoint t, and G is the guard factor below.

| Variant | Guard factor G | Purpose |
|---|---|---|
| G0 | E10's R_L(7) at t, held for 14 days | Baseline; must reproduce E10's lanes exactly |
| G1 | max(1, R_L(7)) at d | Local guard, daily |
| G2 | max(1, R_L(3)) at d | Faster local guard |
| G3 | max(1, R_L(7), R_N(7, a)) at d | Network guard |
| G4 | max(1, R_L(3), R_N(3, a)) at d | Faster network guard |
| G5 | max(1, R_L(3), R_P(3, a)) at d | Placebo: stale network signal |
| G6 | G2's factor, times one constant c | Coverage-matched shrink: c is set so pooled focal coverage equals G4's median, with no outcome used |
| G7 | max(1, R_L(3), R_G(3)) at d | Global network (secondary) |

Budget B = 2.5 per 1,000 (primary), with pi = 10% and probation as in E10. The secondary label is `fail_other`.

**Measures** are E10's, per organisation and pooled over focal organisations, as the median over 50 draws and on the
primary draw:
- coverage;
- escapes per 1,000;
- realized over B;
- significantly over B (one-sided Poisson).

**Targeting ratio.** TR(X vs Y) = (relative escape reduction of X vs Y) ÷ (relative coverage loss of X vs Y).
- A uniform shrink has TR = 1 in expectation; a guard that removes only bad periods has TR well above 1.
- Report TR as undefined if the relative coverage loss is under 0.5%.

**Drift escapes.** Escapes in 14-day periods where the reviewed eligible PRs failed above the bound in force, as E10's
check defined them. Report how many of them each variant removes.

## Hypotheses
All hypotheses are exploratory. Each is evaluated on dev and on test, using the median over draws where draws apply.
- **H1 (shared shocks).** In Part A's primary model, β_N > 0 with cluster-robust p < 0.05.
- **H2 (the network guard targets drift).** G4 vs G2:
  - TR ≥ 2;
  - realized-over focal organisations fall by ≥ 30%;
  - pooled focal coverage falls by ≤ 15% relative.
- **H3 (network beats local at matched cost).** At equal coverage, G4 removes more escapes than G6. G4's escapes ÷
  G6's escapes ≤ 0.85.
- **H4 (it is the timely signal).** G4 removes more escapes than the placebo G5 at no more coverage loss.
- **H5 (who benefits).** Among all organisations, G4's escape reduction vs G2 is larger in relative terms for
  organisations below the median volume than above it.

**Pre-declared reading.**
- **H1–H4 hold:** a data network effect for drift. Each organisation on the same agent product makes the others'
  lanes safer, and one organisation cannot reproduce it alone.
- **H1 holds and H2–H4 fail:** shared shocks exist but are too small or too slow, relative to local ones, to matter
  for lanes.
- **H1 fails:** drift is local. A vendor's network adds nothing to drift detection, and E10's drift risk has to be met
  by faster local guards or larger audit shares. Any moat must then come from somewhere else: independence,
  attestation, or ratings of approvers across organisations.

## Descriptive part (no hypothesis)
- For each product, plot weekly 7-day failure rates over Aug 2025 – Mar 2026, pooled over organisations, with and
  without the 10 largest organisations.
- Run a change-point search on each product series: binary segmentation on a Poisson rate, with a BIC penalty. List
  the change points.
- The analyst may set the change points beside public release dates found by free web search. Each date is marked
  with its source and labelled "coincident, not causal". No hypothesis uses them.

## Sensitivities
- **End-trimmed:** evaluation ends 2026-03-17 in test. PRs opened in the last two weeks are only included if they
  closed by April 7, which may bias their labels.
- **K = 2 and K = 10** pseudo-counts.
- **Weekly instead of daily** guard updates.

## Integrity
- `network_radar.py` imports E10's `randomized_lanes.py` (and, through it, E8 and E6b) without modifying any of them.
  It writes `results/network_radar.json` with a protocol log, implementation choices and `changes_after_test`.
- **Mandatory reproduction:** G0 must reproduce E10's R-ALL lane membership and escapes exactly, on every draw, in
  both periods. If it does not, stop and report.
- **Leakage tests:**
  - (a) no signal at day d reads a PR opened after d − k, or closed after d;
  - (b) R_N never reads the focal organisation's PRs;
  - (c) a truncation test: for 20 random (organisation, day) pairs, recompute R_L and R_N from a copy of the data
    that deletes every PR opened after d − k and every label of a PR closed after d. The values must be identical.
- An independent check, `audits/E12_verify.md`, re-implements Part A and G2/G4 for a subset of organisations. It lists
  what may and may not be claimed.
