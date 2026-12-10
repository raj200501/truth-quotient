# E10 independent verification

Verifier's check of `randomized_lanes.py` and `results/randomized_lanes.json` against `E10_PREREG.md`. Written on
2026-12-10. Everything in E10 is exploratory: both periods (dev Aug–Dec 2025, test Jan–Mar 2026) were analysed before.

## Verdict

The builder's numbers reproduce exactly. I wrote my own R-ALL, R-NOPROB, R-FIXED and R-STRAT from the
pre-registration before reading `randomized_lanes.py`. I ran them on every organisation, both periods, four variants
and all 50 draws. They match the JSON on 28,743 of 28,743 values, and on every hypothesis number. I found no leak.
The verdicts are correct as computed: H1, H2 and H4 met on both periods; H3 met on test (0 vs 5) and not on dev
(0 vs 0). Three readings need care. "0 significantly over B" comes from a test that needs about 3 times B to fire. In
realized terms 6 of 32 focal organisations are over B (11 on the primary draw, as many as under D2). Two are over in
expectation. Dev's 19.8% coverage is one organisation with no failures.

## Recomputed vs claimed

Focal set, label `fail`, B = 2.5 unless stated. "Primary" is seed 1. "Median" is over seeds 1–50. My numbers come from
my own code (see Reproduction). D2 comes from the E8 verifier's independent E6b simulator (`v8sim.py`), not from
`org_controller.py`.

| Quantity | Builder (primary / median) | Verifier (primary / median) | Match |
|---|---|---|---|
| `module_md5` of `randomized_lanes.py` | 92238a81… | 92238a81… (file on disk) | yes |
| Focal organisations, PRs: dev; test | 4, 13,881; 32, 40,482 | 4, 13,881; 32, 40,482 | yes |
| D2 dev seed 1 = E6b dev CERT/product/on | 0.120848 coverage, 1.143031 per 1,000 | 0.120848, 1.143031 | yes |
| H1 test: R-ALL pooled coverage | 6.351% / 6.352% (5–95%: 6.11–6.61%) | same | yes |
| H1 dev | 19.94% / 19.84% | same | yes |
| H2 test: share significantly over B; pooled escapes per 1,000 | 3.1% / 0%; 1.902 / 1.704 (50 of 50 draws meet) | same | yes |
| H2 dev | 0% / 0%; 1.297 / 1.153 (47 of 50) | same | yes |
| H3 test: number significantly over B, R-ALL vs D2 | 1 vs 6 / 0 vs 5 (R fewer in 50 of 50) | same | yes |
| H3 dev | 0 vs 1 / 0 vs 0 (R fewer in 9, equal in 38) | same | yes |
| H4 test: median per-draw ratio R-ALL / D2 coverage | 0.578 / 0.581 | same | yes |
| H4 dev | 0.405 / 0.631 | same | yes |
| Exploratory B 5, B 10, fail_other: every H1–H4 number, both periods | as in JSON | same | yes |
| Aggregates: 5 designs × 4 variants × 2 periods × 8 groups × 13 measures × (primary, median, p05, p95) | – | 0 mismatches | yes |
| Per-organisation primary rows (lane, audits, escapes, Poisson p, compliance, lane failure rate), 97 organisations, 5 designs | – | 0 mismatches | yes |
| Per-organisation 50-draw summaries (coverage and escape median, p05, p95; share of draws over B; share significant) | – | 0 mismatches | yes |
| Exploratory primary rows (B 5, B 10, fail_other) | – | 0 mismatches | yes |
| Significance lists by design (focal names; count over all organisations) | e.g. test R-ALL: nodetool-ai; 2 overall | same | yes |
| nodetool-ai drift case: bound in force vs reviewed failure rate | 1.51% vs 2.67% (Mar 12); 0.73% vs 10.9% (Mar 26) | same | yes |

Whole-design test medians (focal):

| Design | Pooled coverage | Median org coverage | Pooled escapes per 1,000 | Significantly over B | Realized over B |
|---|---|---|---|---|---|
| R-ALL | 6.35% | 3.49% | 1.70 | 0 | 6 |
| R-NOPROB | 6.24% | 3.37% | 1.73 | 0 | 6 |
| R-STRAT | 5.06% | 2.79% | 1.57 | 0.5 | 6 |
| R-FIXED | 4.53% | 4.56% | 3.03 | 4 | 11.5 |
| D2 | 10.92% | 0.70% | 2.03 | 5 | 9.5 |

Organisations I ran and inspected one by one (I also ran every other organisation):
- Test: the 3 largest (github, openclaw, microsoft), the 2 highest base rates (vm0-ai 16.5%, gastownhall 15.3%), the
  one the builder reports significantly over B (nodetool-ai), and 4 more that are over B on the primary draw
  (Yeachan-Heo, getsentry, apache, Yeraze).
- Dev: all 4 focal organisations (mochilang, github, microsoft, dotnet) and 6 organisations with 500–832 dev PRs
  (Azure, oven-sh, mlflow, PrefectHQ, jdx, liam-hq). Dev has only 4 focal organisations, so 8 focal organisations
  per period is not possible there.

## Deviations, ranked

I found no coding bug. Ranked by how much each changes what may be claimed.

1. **The significance test is weak, and realized compliance is not much better than D2's.** Not a deviation from the
   pre-registration, but it changes the reading of H2 and H3. For the 32 test focal organisations the smallest
   significant escape count is 3.0 times B × N / 1000 at the median (range 1.5–3.5). The test detects an organisation
   running at 2 × B with probability 0.26 at the median (range 0.16–0.92). In realized terms (escapes > B × N / 1000):
   - R-ALL: 11 of 32 on the primary draw, 6 at the median;
   - D2: 11 and 9.5; R-FIXED: 13 and 11.5.

   The realized count under R-ALL is what Poisson noise predicts. If each organisation's escapes were Poisson with
   its own 50-draw mean, 6.4 would be over. The difference from D2 shows in expectation: 2 of 32 focal organisations
   have mean escapes above B × N / 1000 under R-ALL (nodetool-ai, vm0-ai), against 10 under D2 and 10 under R-FIXED.
2. **The window's "closed before t" filter understates the control group's failure rate.** This is pre-registered
   and inherited from E6b, so it is not the builder's deviation. It is an optimistic bias in the bound, not a leak.
   PRs that are still open at t leave the window. They are 2.8% of focal window PRs, and they fail at 14.0% (test)
   and 20.1% (dev), because failing PRs close later. The window failure rate is 5.56% instead of 5.79% on test
   (−4% relative) and 2.59% instead of 3.09% on dev (−16%). The pooled budget still held. The Clopper–Pearson slack
   absorbed it.
3. **e_t is counted over window PRs closed before t.** The pre-registration says "all its PRs opened in the window".
   The builder logged this (implementation choice 8). With the pre-registered wording, lanes differ by 1–2 PRs in 6
   of 82 test organisations. Test medians: coverage 6.353% vs 6.352%, pooled escapes 1.70 vs 1.70, significant 0 vs
   0, realized over 6.5 vs 6. Negligible.
4. **The drift reason was changed after the first full run.** This was reporting only. My independent run matches
   the final JSON, so no number moved. The per-period reason it added is the right one. The whole-period label for
   nodetool-ai ("lane draw": lane 8.1% vs reviewed 1.5%) was an artefact of timing. Its lane was largest (s = 0.39)
   in the last period, when its failure rate jumped. Within the same 14-day periods, its lane failed at 0.91 times
   the reviewed rate over 50 draws.
5. **Dev is thin.** The ≥ 833 rule leaves 4 focal organisations. The builder reports this and does not change it. H3
   on dev cannot be met when D2 has 0. Dev H4 is 0.40 on the primary draw (D2 primary coverage 49%) and 0.63 at the
   median.
6. **Choices the pre-registration leaves open, all logged.** They have small or no effect:
   - The guard uses all non-lane PRs, probation included, as E6b's code does. With only eligible non-lane PRs,
     lanes differ by a few PRs in 14 of 82 test organisations.
   - H4 uses the median of per-draw ratios. The ratio of medians is the same (0.582).
   - R-STRAT compares each PR's network record at its own opening with theta_t, and includes R in s_1.

## Pre-registration fidelity

| Item | Implementation | Verdict |
|---|---|---|
| Data, closed PRs, owner = `repo_url.split('/')[-2]` | `ac.prepare()` stream; owner as E8 | faithful |
| Probation: a deployment's first 20 PRs from the start of history | rank ≥ 20 within agent × repo over the whole cache | faithful (the cache holds only closed PRs; inherited) |
| Checkpoints every 14 days; lane for PRs opened in [t, t+14d) | same; last interval cut at the period end | faithful |
| Window: eligible non-lane, opened [t−70d, t−14d), closed before t | same; audited lane PRs are also excluded | faithful |
| Exact one-sided 95% Clopper–Pearson | `beta.ppf(0.95, x+1, n−x)` | faithful |
| Drift guard "all" on the organisation's own PRs, 7-day failures | E6b's code applied per organisation | faithful; did not fire for nodetool-ai (R = 1.0) |
| n < 50 admits nothing | `n_g >= 50` | faithful |
| e_t | eligible ÷ all, over window PRs closed before t | minor deviation (point 3) |
| s_t = min(0.5, (B/1000) / ((1−pi) U_t e_t)), U_t inflated by R | same, unrounded | faithful |
| Lane uniforms `default_rng(1000+s)`, audits `default_rng(s)` at pi = 10% | same; seeds 1–50 do not overlap 1001–1050 | faithful |
| R-NOPROB, R-FIXED | as written | faithful |
| R-STRAT: stratum 1 from the E6b network run's threshold; budget to stratum 1 first, rest to stratum 2 | network run of the same period, draw, label and B; leftover = b − s_1 (1−pi) U_1 R e_1 | faithful (point 6) |
| D2 on dev: E6b dev run sliced per organisation, E8's code | `oc.simulate_inj`; seed 1 asserted equal to E6b's dev row | faithful; my independent simulator agrees |
| D1, D2 on test from E8 | recomputed per draw with E8's code; asserted equal to E8's JSON | faithful |
| Measures: coverage, review skipped, escapes per 1,000, realized compliance, one-sided Poisson p < 0.05 | `poisson.sf(esc−1, B N/1000)` | faithful |
| Aggregates: share significant, share compliant, pooled coverage and escapes, median coverage, volume bands; primary, median, 5–95% | all present; volume bands in quarter-equivalents | faithful |
| H1 ≥ 3%; H2 ≤ 10% and pooled ≤ B; H3 strict fewer; H4 ≥ 40%; medians over draws | as written | faithful |
| Integrity: imports E8 and E6b read-only; protocol log; `changes_after_test` | md5 of the module matches; one change logged (reporting only) | faithful |

## Leaks

None found. I tested the builder's own `r_sim` directly.

- **Lane PRs' outcomes.** I scrambled the failure labels of all lane PRs. The lanes stayed identical (R-ALL and
  R-NOPROB, both periods, seeds 1–3). Neither the window nor the guard sees a lane PR.
- **Outcomes not yet visible at t.** For each checkpoint t, I scrambled the labels of every PR closed at or after t.
  Every lane decision made at or before t stayed identical (all checkpoints, both designs, both periods, seeds 1–3).
  The guard's recent set counts open PRs but only uses failures that closed within 7 days of opening, which are
  visible by t.
- **Probation PRs counted as eligible.** No. Probation PRs are never in the lane or the control window. They enter e_t
  only as non-eligible, and the guard as reviewed PRs, as E6b does.
- **Denominators.** Every organisation's PRs opened in the period are in N, including probation PRs. My N matches
  `n_prs` for all 97 tabulated organisations and the period totals (98,860 dev; 188,704 test). All 50 draws are
  used.
- **Balance of the randomization.** I compared lane PRs with the reviewed eligible PRs of the same organisation and the
  same 14-day period, over 50 draws. Observed lane failures over expected from the reviewed rate:
  - test focal: 3,864 vs 3,950 (O/E 0.98; per-draw 5–95%: 0.81–1.15);
  - dev focal: 925 vs 937 (0.99).

  Per organisation, the 50-draw O/E ranges from 0.72 to 1.21 among those inspected, on a few failures per draw.
  The assignment is balanced.
- **Carried over from E6b.** The label is treated as known at close. Only closed PRs are in the cache. The window
  filter biases the bound optimistically (deviation 2).

## Simpler explanations

- **"Compliance is just tiny lanes."** Mostly no. All 32 test focal organisations get a lane. Among test focal
  organisation-draws under R-ALL, realized compliance is:

  | R-ALL coverage | Organisation-draws | Realized compliant | Significantly over |
  |---|---|---|---|
  | 0% | 9 | 100% | 0% |
  | under 1% | 219 | 98% | 0% |
  | 1–5% | 744 | 78% | 1.2% |
  | 5–10% | 293 | 77% | 1.0% |
  | 10% or more | 335 | 73% | 3.0% |

  Under D2, organisations with at least 10% coverage are realized-compliant in 16% of draws and significantly over
  in 52%. Lanes are small by design where failure rates are high, though. The median organisation's R-ALL coverage
  is 3.5%. vm0-ai, openclaw and gastownhall (base rates 15–16%) get 1–3%.
- **"Drift explains the over-B cases."** Mostly, on test.
  - Of the 50 escapes in the 11 realized-over focal organisations on the primary draw, 34 fell in 14-day periods
    where the reviewed eligible PRs failed above the bound in force. 13 were lane-draw periods and 3 neither.
  - nodetool-ai's window failure rate was 1 in 644. Its last-period reviewed rate was 10.9%, and the guard did not
    fire.
  - vm0-ai's reviewed rate ran at 11–26% against bounds of 5–20% through Jan–Feb.
  - On dev the one realized-over focal organisation (microsoft, 11 escapes vs 9.4 allowed) is noise: 2 drift, 5 lane
    draw, 4 neither.
- **"The Poisson test is too lenient."** Yes, for small organisations (deviation 1). For an organisation with 500–800
  PRs, B × N / 1000 is 1.3–2.0 allowed escapes, and 4–6 escapes are needed to be significant. Per organisation,
  escapes against B × N / 1000 are in the JSON (`compliant`) and summarised above: realized over B is 6 (median) /
  11 (primary) under R-ALL.
- **"R-FIXED would do as well."** No.
  - Test: a fixed 5% lane gives less coverage (4.53%) and breaks the budget: 3.03 per 1,000 pooled, 4 organisations
    significantly over, 10 over in expectation.
  - Dev: 4.46% coverage, 1.73 per 1,000, 1 significant (dotnet).
  - The bound's value is to shrink the lane where failure rates are high.
- **"R-STRAT adds network information."** It does not help inside an organisation. It gives less coverage than R-ALL
  (5.06% vs 6.35% test) at similar escapes.
- **"R-NOPROB shows probation matters."** Barely: 6.24% vs 6.35% coverage, 1.73 vs 1.70 escapes.
- **"Dev coverage is higher because of the 4 focal organisations' base rates."** Yes, and mostly one organisation.
  - mochilang has 4,190 dev PRs and no failures. Its lane sits at the 50% cap and holds 76% of dev focal lane PRs.
  - Without it, dev R-ALL coverage is 6.8%, close to test's 6.35%.
  - A naive prediction from period base rates (s = 0.0025 / (0.9 × base × e), capped) gives 22.9% for dev and 10.6%
    for test. The ratio is about the same as observed.
  - On test, three low-failure organisations (github 2.0%, fastrepl 0%, adcontextprotocol 0.3%) hold about half of
    the focal lane PRs.

## What may and may not be claimed

May be claimed (exploratory):

1. An independent re-implementation reproduces every E10 number. That is 28,743 values with 0 mismatches, across all
   designs, variants, periods and 50 draws. D2 on dev with seed 1 reproduces E6b's dev run.
2. H1 is met. A random lane sized from the organisation's own reviewed PRs opens in every focal organisation:
   pooled coverage is 6.35% on test (5–95%: 6.11–6.61%) and 19.8% on dev. E8's isolated certifier reached 0.04%.
3. H2 is met as pre-registered on both periods. The median number of focal organisations significantly over B is
   0. Pooled escapes are 1.70 per 1,000 on test (1.41–2.04) and 1.15 on dev.
4. H3 is met on test (0 vs 5, fewer in all 50 draws) and not on dev (0 vs 0). H4 is met: 58% of D2's coverage on
   test, 63% on dev.
5. Averaged over draws, R-ALL keeps escapes within B in 30 of 32 test focal organisations. D2 and R-FIXED each do so
   in 22.
6. The randomization is balanced. Lane PRs fail at 0.98–0.99 times the rate of reviewed eligible PRs from the same
   organisation and period.
7. Where R-ALL exceeds B on test, the main cause is drift after the lagged window, which the guard did not catch.
8. Sizing the lane by the bound matters. A fixed 5% random lane breaks the budget with less coverage. Network records
   (R-STRAT) add nothing inside an organisation.

May not be claimed:

1. That R-ALL holds the budget in every focal organisation, or that "0 significantly over B" shows this. In realized
   terms 6 of 32 are over (11 on the primary draw). Two (nodetool-ai, vm0-ai) are over in expectation.
2. That the Poisson test would catch a doubled escape rate. Its median power at 2 × B is 0.26.
3. That R-ALL is "5 organisations safer" than D2 in realized terms. The realized-over medians are 6 vs 9.5, and both
   designs have 11 on the primary draw. The clear gap is in expectation: 2 vs 10.
4. That 6.35% is a typical organisation's coverage. The median is 3.5%, and high-failure organisations get 1–3%.
5. That dev shows a richer regime (19.8%). One zero-failure organisation drives it. Without it dev gives 6.8%.
6. That the control-group bound is unbiased. Dropping still-open PRs understates the window failure rate by 4% (test)
   to 16% (dev).
7. That the drift guard protects against sudden shifts. It stayed at 1.0 while nodetool-ai went from 0.2% to 10.9%.
8. Any per-period claim, or anything for organisations under about 800 PRs a quarter, where one or two escapes decide
   compliance.
9. Anything confirmatory. Both periods were used before, and dev has 4 focal organisations.

## Reproduction

Scratch scripts are in `/tmp/claude-0/s/069309310786/scratchpad/e10v/`. They may be cleared later. Run them from the
repository root with `nice python <script>`. The builder's own scratch files (`scratchpad/e10_naive_check.py`,
`e10_run*.log`) were not used.

- `vr.py`: my R-ALL, R-NOPROB and R-FIXED, vectorized over organisations, written before reading the builder's code.
  Its options cover the guard population and the e_t filter. With guard = all non-lane PRs and e_t over closed
  window PRs, it reproduces the builder exactly. It also holds per-organisation measures (Poisson test, compliance).
- `vrun.py <nseed> <label> <B>`: runs R-ALL, R-NOPROB, R-FIXED, my R-STRAT and D2 over both periods. D2 uses the E8
  verifier's `../v8sim.py`, with the grid and prior computed at each period's start. It takes about 50 s for 50 seeds.
  I ran `50 fail 2.5`, `50 fail 5.0`, `50 fail 10.0` and `50 fail_other 2.5`.
- `cmp.py`: the value-by-value comparison with `randomized_lanes.json` (28,743 checks, 0 mismatches).
- `leak.py`: label-scrambling leak tests on the builder's `r_sim`. All pass.
- `anal.py` (output in `anal.log`): H1–H4, realized and in-expectation over-B, Poisson thresholds and power, coverage
  vs compliance, balance, drift anatomy and the dev-vs-test decomposition.
- `extra.py`: the e_t sensitivity, the Poisson-noise expectation and the 300–499 band.
- `cens.py`: the window censoring check.
