# E12 independent verification

Verifier's check of `network_radar.py` (md5 41df29af…) and `results/network_radar.json` against `E12_PREREG.md`.
Written on 2026-12-10. Everything in E12 is exploratory: both periods (dev Aug–Dec 2025, test Jan–Mar 2026) were
analysed in earlier studies.

## Verdict

The builder's numbers reproduce. I wrote my own signals, Part A model and G0–G7 guards from the pre-registration before
reading `network_radar.py`. They match the JSON exactly for every Part A coefficient I recomputed. They also match the
network signal of all 287,564 period PRs and every Part B hypothesis number. I found no leak. The verdicts are right:
H1–H5 fail in both periods and for both labels.

The null is solid in the place that matters. A network guard removes no more escapes than a uniform shrink of the
same size (G6): −0.16 ± 0.31 escapes out of about 60 on test, and it is worse under `fail_other`. The vm0-ai and
nodetool-ai drifts did not appear in other organisations on the same product.

Three readings need care. The placebo is not distribution-matched, so H4 is a weak test. H5's literal split is empty.
Part A's interval cannot exclude a small network effect.

## Recomputed vs claimed

My code is in the scratchpad (see Reproduction). It imports `randomized_lanes.py` only for data loading, `cp_vec` and
the reference `r_sim`. Label `fail`, B = 2.5, focal organisations, unless stated. "Median" is over seeds 1–50.

| Quantity | Builder | Verifier | Match |
|---|---|---|---|
| md5 of `network_radar.py`; runtime | 41df29af…; 317.9 s | 41df29af… (file on disk); not re-run | yes |
| G0 = E10 R-ALL lane by lane | 50 draws × 2 periods × 2 labels | my G0 = `r_sim` on all 200 runs, 0 differ | yes |
| E10 drift split, test primary draw | 11 orgs, 50 escapes: 34 drift, 13 lane draw, 3 neither | same | yes |
| E10 drift split, dev | microsoft 2 / 5 / 4 | same | yes |
| Part A units (dev; test) | 436 units, 139 orgs; 1,023, 354 | same | yes |
| H1 dev: β_N (95% CI, p); β_L (p) | −0.115 (−0.71 to 0.48, 0.70); 0.458 (0.005) | −0.115 (−0.71 to 0.48, 0.7025); 0.458 (0.0047) | yes |
| H1 test | 0.191 (−0.31 to 0.69, 0.45); 0.747 (0.0002) | 0.191 (−0.31 to 0.69, 0.453); 0.747 (0.0002) | yes |
| Secondary (i) R_G, (ii) k = 3, (iii) period FE, (iv) `fail_other`, both periods | β_N p ≥ 0.14 everywhere | identical β and p to 3–4 decimals; smallest p 0.154 (iv dev) | yes |
| Sensitivities K = 2, K = 10, end-trimmed | p ≥ 0.14 | identical; end-trimmed test β_N 0.416, p 0.143, 757 units | yes |
| Drop 6.4% | dev −0.071 (p 0.81), test 0.21 (p 0.39) | different random mask: dev −0.027 (0.92), test 0.162 (0.52) | same conclusion |
| Per-PR R_N(3), R_P(3), R_G(3), R_N(7), both periods | `net_array` | 287,564 PRs × 4 signals, 0 differ (max abs diff 0) | yes |
| Part B focal aggregates: 8 variants × 2 labels × 2 periods × 4 measures × primary/median/p05/p95; per-org rows (32 test + 4 dev focal × 8 variants) | JSON | 2,020 checks on the first pass: 138 differ, all mine (see below); after the fix, 312 re-checks of G3 and G6, 0 differ | yes |
| Test coverage / escapes per 1,000 / realized over B (medians) | G0 6.35% / 1.70 / 6; G2 6.18 / 1.59 / 6; G4 5.87 / 1.49 / 5; G5 5.92 / 1.54 / 5; G6 5.87 / 1.51 / 5 | same | yes |
| Significantly over B (median), every variant, test | 0 | 0 | yes |
| Dev | "every variant 1.15 per 1,000 at about 19.7%" | G0–G6 1.15 at 19.72–19.84%; **G7 1.08 at 19.50%** | minor misstatement |
| H2 test: TR(G4 vs G2), per-draw median; over B 6 → 5; coverage loss | 1.22; 1.11; −17%; 5.1% | 1.217; 1.114; −16.7%; 5.10% | yes |
| H2 dev | TR undefined (loss 0.24%) | same | yes |
| H3: G4 ÷ G6 escapes | 0.99 test, 1.00 dev | 0.9918, 1.0000 | yes |
| H4: G4 vs G5 | 1.494 vs 1.544 escapes; 5.87% vs 5.92% coverage | same | yes |
| H5: median volume | 2 PRs; below-median orgs have no lane | same (4,009 test orgs below, lane 0) | yes |
| Draws meeting H2 / H3 / H4 | 0 / 0 / 0 both periods | same | yes |
| `fail_other` H1–H5 | all fail | all fail; H3 ratio 1.085 (G4 worse) | yes |
| Drift escapes, test primary | G0 37; removed by G2 9, G4 10, G6 13; medians G4 5, G6 5 | same; also G5 11 (median 4.5), G7 11 (4.5) | yes (G5 omitted from summary) |
| nodetool-ai | R_N(3) median 1.04–1.13 in March; mean escapes G0 5.0, G4 3.9, G6 3.9 vs 2.62 allowed; over B in 80% (G4), 92% (G0) | same; G2 4.06, **G5 (placebo) 3.84** | yes |
| vm0-ai | R_L(3) up to 4.6 late Jan; R_N peak 1.35 mid-Jan; G0 10.4, G2 8.5, G4 8.3, G6 8.1 vs 8.6 | same (R_N max 1.44) | yes |
| Change points (all orgs; without top 10) | as summary | same, except mine adds OpenAI_Codex 2026-03-27 because I allowed 1-week segments (builder minimum 2) | yes |
| "02-06 (1.5% to 4.2%) by far the largest" | – | next step 02-27 is 4.2% → 6.5% (+2.3 points vs +2.7) | overstated |

**My own errors, found by the comparison.** (1) My first G3 used R_L(3) instead of R_L(7). That caused 129 of the 138
differences. After the fix, G3 matches exactly. (2) My own bisection for G6 found c = 1.05299 on test, against the
builder's 1.05306. That moved coverage in the 5th decimal (9 differences) and changed no escape count. With the
builder's c, G6 matches exactly. Neither is a builder error.

Organisations inspected one by one (test, primary draw and 50 draws): github, openclaw and microsoft (the three
largest); nodetool-ai and vm0-ai; and the over-B organisations Yeachan-Heo, getsentry, apache, Yeraze, mlflow,
airbytehq, max-sixty and Automattic. Dev: all 4 focal organisations. Every per-organisation lane count, escape count,
mean escapes and share of draws over B matches for all 32 test focal organisations and all 8 variants.

## Deviations, ranked

I found no coding bug. Ranked by how much each changes what may be claimed.

1. **The placebo does not have R_N's distribution, so H4 is a weak test.** The pre-registration says R_P "has the same
   distribution as R_N". It does not. R_P reads the network eight weeks earlier, so for test it reads Nov–Jan, with the
   holidays.
   - Test focal PRs: R_N > 1 for 65% of PRs and R_P > 1 for 33%. The mean of max(1, ·) is 1.17 for R_N and 1.08 for
     R_P.
   - Dev: the 90th percentile is 2.15 for R_N and 1.11 for R_P.

   So G5 shrinks less than G4, and H4's "no more coverage loss" clause fails almost by construction. G4's lower
   escape count against G5 (−1.80 ± 0.33 escapes, 35 of 50 draws) is mostly lane size. Per lane PR removed relative to
   G2, G4 removes 0.029 escapes, G6 (uniform) 0.028 and G5 0.018. The fair control is G6, and against G6 the network
   adds nothing.
2. **H5 is degenerate, and the secondary splits point the other way.** The median organisation has 2 PRs, so
   below-median organisations have no lane (builder reports this). In both secondary splits, the only reductions are
   in the larger group:
   - PR-weighted split, test: below 0%, above 6.8%;
   - split among organisations with ≥ 300 PRs per quarter-equivalent: below 0%, above 5.9%.

   The summary does not say so. Nothing supports "small organisations gain most from the network".
3. **Summary omissions and wording (no number is wrong in the JSON).**
   - Placebo G5 removes as many G0 drift escapes as G4: 11 vs 10 on the primary draw, median 4.5 vs 5.
   - G5 gives nodetool-ai the fewest escapes (3.84).
   - "Every variant gives 1.15 on dev" excludes G7 (1.08).
   - "By far the largest" change point is a margin of 2.7 vs 2.3 points.
4. **Right-censoring at the data end is inherited and small.** The cache holds only PRs closed by 2026-04-07. The share
   of PRs closed more than 7 days after opening falls from about 10% (early February) to 3.9% (week of Mar 20) and 1%
   (Mar 27). Recent windows near the end therefore miss long-open PRs.
   - Restricting earlier weeks to PRs closed within 11 days raises their 7-day failure rate by about 9% relative.
   - The same restriction lowers their final failure rate by 10–15% relative.

   The March rise in 7-day failure rates (all products: 3.4% → 4.5%) survives the restriction (3.6% → 4.7%). The
   censoring affects local and network signals alike. Part A's end-trimmed and last-checkpoint-dropped fits stay null
   (p 0.14 and 0.27).
5. **The closed-loop reading of "U_t is E10's unguarded bound" is reasonable and logged.** Each variant's window comes
   from its own lane history. I implemented it the same way independently, without coordination, and got identical
   lanes. An open-loop reading (E10's U_t numbers) would change lanes by a few PRs. I did not run it.
6. **Debug runs before the final run (3 and 2 seeds).** The protocol log says no verdict or coefficient was printed. I
   cannot verify that. There is no tuned parameter that could have moved: `changes_after_test` is empty, and every
   design choice in the code is the pre-registration's.

## Pre-registration fidelity

| Item | Implementation | Verdict |
|---|---|---|
| Recent window [d − 14d − k, d − k) | `signal()` and in-run R_L use exactly this; counts every PR opened, closed or not | faithful |
| Baseline: k-day rate, PRs opened [t − 70d, t − 14d), closed before t, t = latest checkpoint | same; Part B local = non-lane PRs (all, eligible or not, as E10's guard) | faithful |
| k-day failure = fail and closed − created ≤ k days | `F & ((cl − cr) <= k·DAY)`; asserted equal to E6b's f7 | faithful |
| R = (x + K) / (n p + K), K = 5 | same; p = 0 if baseline empty | faithful |
| Leave-one-org-out | product (or pooled) totals minus the organisation's own counts, all products | faithful; my delete-the-org test agrees on 10 orgs |
| Network uses other orgs' lane and non-lane PRs | yes; network signals do not depend on the draw | faithful |
| Placebo lag 56 days | d − 56 and t − 56 (a grid checkpoint) | faithful in code; the distribution claim is false in data (Deviation 1) |
| Per-PR product factor | R_N of the PR's own product | faithful |
| Daily re-evaluation | midnight UTC of the opening day; R_L recomputed daily from the variant's own lane flags | faithful |
| G0 = E10 at t, held 14 days | reproduces `r_sim` on all draws | faithful |
| G6 coverage matching | bisection on c using lane sizes only, closest evaluated c; asserted equal in the full run | faithful |
| TR arithmetic | (relative escape reduction) ÷ (relative coverage loss), medians, undefined if loss < 0.5% | faithful |
| Drift escapes | E10's per-period rule; "removed" = G0's escapes in G0's drift cells minus the variant's | faithful (a choice; "own drift" is also reported) |
| Part A: units, inclusion (≥ 50 baseline, ≥ 10 next), exposure (x + 0.5)/(n + 1), R_N* PR-weighted over baseline products | same; last interval cut at the period end | faithful |
| Poisson GLM, offset, cluster-robust by organisation | statsmodels, `cov_type='cluster'`; two-sided p | faithful; a one-sided p would also fail (0.23 on test) |
| H1–H5 | as written; H4 = fewer escapes and coverage ≥ G5's; H5 literal split | faithful |
| Sensitivities: end-trim, K = 2/10, weekly, drop 6.4% | all run; drop masks all PRs (equivalent) | faithful |
| Descriptive: weekly 7-day rates, binary segmentation with BIC, with and without top 10 | same; minimum segment 2 weeks; web search not run (optional) | faithful |

## Leaks

None found.

- **Truncation test, 10 new pairs per period** (my seed 777, not the builder's). I deleted every PR opened at or after
  d − k and every label and closing time of PRs closed after d. For each pair I recomputed R_N(3), R_N(7), R_L(3) and
  R_L(7) under G4's draw-1 lanes, and R_P(3) truncated at d − 56. I used both my functions and the builder's
  `signal()`. All 20 pairs were identical in every signal.
- **Focal organisation inside R_N.** I deleted an organisation entirely and recomputed R_N(3) and R_G(3) for its test
  PRs. The values were identical for github, openclaw, microsoft, nodetool-ai, vm0-ai, gastownhall, Yeachan-Heo,
  getsentry, apache and Yeraze (19,000+ PRs).
- **Independent signal values.** My per-PR R_N(3), R_N(7), R_P(3) and R_G(3) equal the builder's for all 287,564
  period PRs. The two implementations are different: mine uses day loops with searchsorted, the builder's sorted
  cumulative sums.
- **Right-censoring** (Deviation 4). Which PRs exist in the cache depends on whether they closed by Apr 7. This is a
  selection on the future, but it carries no label. It is inherited from E6b/E10 and affects local and network signals
  alike.
- **Holiday period.** Test baselines at Jan 1 and Jan 15 include late December, when weekly volume drops (5,449 PRs in
  the week of Dec 19 against 6,000–8,000 around it). Period fixed effects absorb it in Part A: β_N is 0.455 (p 0.26) on
  test and −0.565 (p 0.19) on dev. No product-specific effect survives.
- **Dominant organisations.** Excluding the 10 largest organisations of each period from the network:
  - test β_N −0.014 (p 0.95); with period FE 0.227 (p 0.54);
  - excluding them from the units as well: −0.261 (p 0.46);
  - dev: 0.056 (p 0.84); excluding them from the units: −0.373 (p 0.55).

  A few huge organisations are not hiding a network effect.
- **Unfair placebo:** yes, see Deviation 1.

## Simpler explanations

- **"The network guard's reduction is just a smaller lane."** Yes. Paired over 50 draws (G4 minus G6, coverage
  matched):
  - test: −0.16 escapes (SE 0.31) out of about 60; G4 fewer in 21 draws, more in 18;
  - dev: −0.02 (SE 0.07);
  - `fail_other` test: **+3.04 (SE 0.33), G4 worse in 43 of 50 draws**.

  Per lane PR removed (vs G2), G4 and G6 remove the same escapes (0.029 vs 0.028).
- **"The network signal is the global calendar."** Partly, and neither helps consistently.
  - Test: G4 has 1.74 fewer escapes than G7 (SE 0.25), with 41 fewer lane PRs. Lane size alone would explain about 1.0.
  - Dev: G7 (global) beats G4 by 1.52 escapes (SE 0.18), with 30 fewer lane PRs.
  - In Part A, adding R_G or period fixed effects leaves β_N null in both periods.
- **"The drifts were shared."** No. By opening week, against other organisations' PRs on the same product (Claude_Code
  for both):

  | Organisation | Its own failure rate | Other orgs' Claude_Code (same weeks) | Other orgs (≥ 200 PRs) at twice their own rate |
  |---|---|---|---|
  | vm0-ai | 2–3% until Jan 9; 10.6% from Jan 16; 11–30% to the end of March | 3.8–5.1%, flat | 4 of 42–56, as in quieter weeks |
  | nodetool-ai | 0% for 9 weeks; 8.8% (Mar 20), 14.3% (Mar 27) | 4.5%, then 3.6% (falling) | 11 of 77, 8 of 57 (fewer than the 17 of 80 on Mar 6) |

  For vm0-ai, R_N(3) rose to a median of 1.37 in the week of its jump. That was about two weeks before its own R_L(3)
  passed 2, so the timing was right. But the magnitude was 1.37× against a five- to tenfold local shift. Lanes barely
  moved: G4 8.34 vs G2 8.48 mean escapes.

  Product-level shifts do exist. OpenAI_Codex's 7-day rate rose from 0.3% to 1.5% (Jan 9), 4.2% (Feb 6) and 6.5–6.8%
  (Feb 27). This survives removing the 10 largest organisations. It was gradual, and local guards track it too.
- **"Part A is underpowered."** Partly. The test CI for β_N is −0.31 to 0.69. R_N itself varies little: 5–95% of test
  units lie between 0.83 and 1.35. At the CI's upper bound, an organisation at the 95th percentile of R_N would expect
  1.35^0.69 = 1.23 times its failures. That is small next to the local shifts that broke budgets. In those same units
  β_L is 0.75 (p 0.0002).

## What may and may not be claimed

May be claimed (exploratory):

1. An independent re-implementation reproduces E12: every Part A coefficient recomputed and every Part B hypothesis
   number. That covers 2,020 Part B values (after correcting two verifier errors) and all 287,564 per-PR network
   signals. G0 reproduces E10 on all 200 period × label × draw runs.
2. H1 fails in both periods. Other organisations' recent failures on the same agent product do not predict an
   organisation's next-period failures: β_N −0.12 (dev, p 0.70) and 0.19 (test, p 0.45). The organisation's own recent
   failures do: β_L 0.46 (p 0.005) and 0.75 (p 0.0002). This holds with R_G, k = 3, period fixed effects, `fail_other`,
   K = 2/10, end-trimming, a 6.4% drop and without the 10 largest organisations.
3. H2–H5 fail in both periods and for both labels, at the median and in every single draw.
4. A network guard (G4) cuts test escapes from 1.59 to 1.49 per 1,000 against the faster local guard (G2). A uniform
   shrink to the same coverage (G6) does the same: 1.51. Under `fail_other` the uniform shrink is better (1.16 vs 1.26).
5. The faster local guard does most of the work available. G0 → G2 cuts test escapes from 1.70 to 1.59 per 1,000 and
   vm0-ai's mean escapes from 10.4 to 8.5 (allowed 8.6).
6. The drifts that broke E10's budget (vm0-ai from January, nodetool-ai in late March) were local. Other organisations
   on the same product did not move.
7. Product-level shifts in 7-day failure rates exist and are visible across organisations: OpenAI_Codex from 0.3% to
   about 6.5% over Jan–Mar 2026. They were gradual enough that local guards also see them.

May not be claimed:

1. Any data network effect for drift detection in this data. That includes "each customer makes the others' lanes
   safer".
2. That the network signal is useless in general. The CI allows a small effect (at most about 1.23× expected failures
   at the 95th percentile of R_N). This is public PR data from about 15,800 owners, not a vendor's telemetry.
3. That G4 beats the placebo because its signal is timely. The placebo is not distribution-matched. Against a
   coverage-matched shrink, G4 adds nothing.
4. That small organisations benefit more (H5). The literal test is empty, and the secondary splits point the other way.
5. That G4 fixes nodetool-ai or vm0-ai. nodetool-ai stays over B in 80% of draws (placebo: 76%). vm0-ai's gain comes
   from its own guard.
6. That the change points are caused by releases. No release dates were collected, and late-March points sit in the
   censoring zone.
7. Anything confirmatory. Both periods were used before, and dev has 4 focal organisations.

## What this means for a "network effect" claim in a pitch

In this data, seeing many organisations' PRs from the same agent product does not help one organisation keep its fast
lane safe. Lanes went over budget when one organisation's own failure rate jumped: a new project, a new contributor,
a new workflow. Other customers on the same product did not show the jump. A vendor that watched everyone would have
seen at most a 1.4-fold blip where the organisation saw five- to tenfold. A network guard cut escapes only as much as
shrinking every lane by the same amount. Under a second failure label it did worse.

So a pitch should not say that each new customer makes every other customer safer. What the data supports is
narrower: fast local monitoring of each organisation's own reviewed PRs is what works. Shared product-wide
regressions do happen (one product's early-failure rate rose about twentyfold over three months), but slowly enough
for local monitoring to see them. Any moat has to come from somewhere else: independence, attestation, or ratings of
approvers across organisations. This is exploratory, on public PR data only.

## Reproduction

Scratch scripts are in `/tmp/claude-0/s/069309310786/scratchpad/e12v/`. They may be cleared later. Run them from the
repository root with `nice -n 10 python <script>`, one at a time.

- `v12.py`: my signals (`net_ratio`, `local_ratio`, `precompute_net`), the closed-loop simulator `sim` for G0–G7, and
  the drift rule. Written before reading `network_radar.py`. The G3 fix (R_L(7)) was applied after the comparison.
- `partA.py`: Part A units and GLMs (primary, i–iii, `fail_other`, plus FE combinations). About 10 s.
- `extraA.py`: K = 2/10, drop 6.4%, end-trim, last checkpoint dropped, and the 10 largest organisations excluded.
- `partB.py 50` → `partB_50.pkl` (about 7 min on a shared machine); `anaB.py`: hypotheses, per-draw counts, cases;
  `cmp.py`: the value-by-value comparison; `fixG3.py`: G3 (fixed) and G6 at the builder's c, 312 checks.
- `drift2.py`: drift anatomy (G0 drift cells), weekly signals for nodetool-ai and vm0-ai.
- `misc.py`: paired variant differences, placebo distribution, censoring check. `desc.py`: change points,
  co-occurrence, censoring by week.
- `leak.py`: builder's vs my per-PR network signals, the 10-pair truncation test (both implementations) and the
  delete-the-organisation test. `g0all.py`: G0 = `r_sim` on 200 runs.
- Logs: `anaB_50.log`, `cmp.log`, `drift2.log`, `extraA.log`, `desc.log`, `misc.log`, `leak.log`.
