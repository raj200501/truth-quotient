# E6b verification audit: the escape-budget replay (`autonomy_controller.py`)

Scope: `autonomy_controller.py` (md5 209f5e98...) and `results/autonomy_controller.json` (md5 199dcee1...), checked
against `E6b_PREREG.md`. Data: `data/cache/E/e4_features.parquet` (md5 6858d228...) and `clean_labels.parquet`
(md5 9eb189f3...), unchanged during the audit. No repository file was edited except this report. No git command was
run. One Python process at a time, about 10 CPU-minutes in total. Scratch scripts are listed at the end.

## Verdict

The numbers are right. The JSON reproduces to the last digit. A second implementation, written from the
pre-registration, gives identical lanes, audits, thresholds and hypothesis outcomes. The code follows the
pre-registration. The two small deviations I found change no verdict, and no leak moves a result. H1–H4 are met as
pre-registered. For the selected design, H1, H2 and H4 also hold in 50 of 50 audit draws, and H3 in 49 of 50. But the
result is narrower than "a controller that holds its budget under drift". Probation's extra audits carry H2;
re-certification does not. Without probation, H2 fails. A lane certified once on Jan 1 that keeps its audits still
passes H2. The lane is 25% audited, not 10%. Against an oracle with the same audits, H3 is 64%, not 87%. The reported
draw is the 4th most favourable of 50 for H3, and the median is 72%. "0 of 7 periods over budget" rests on a truncated
6-day final period that was two escapes short of the budget. Corrected for PRs not yet closed at the data cut, that
period is about 2.55, which is over. Every over-budget period in the start-date sweep is that same final period.
Set-and-forget is over budget from its first period, so beating it says little about drift. The test is exploratory:
one quarter, used before, and probation and the product guard were designed after the E6 audit had studied this
quarter.

## 1. Recomputed vs claimed

Method: a copy of the module was re-run with its output redirected to scratch. Separately, `indep.py`, which shares no
code with the module, re-implements the CERT family, set-and-forget, the evaluation and the oracle (scores rebuilt with
`merge_asof`). For ACI I recomputed q, Ê, theta and admissions from their definitions. The E6 reference is
`certified_autonomy.simulate` itself, which the E6 audit verified.

| Quantity | JSON | Recomputed | Match |
|---|---|---|---|
| Every JSON value (16,505 leaves; runtime and timestamps excluded) | — | module re-run | 0 differences |
| Lanes, audits, probation flags, thetas | — | `indep.py`: 6 CERT designs on dev; selected design in all 9 pre-registered test settings; 5 other CERT designs and set-and-forget on the primary run | identical arrays |
| ACI q, Ê, theta, admissions, audits | — | recomputed on dev and test, eta 0.02 / 0.05 / 0.10 | identical |
| E6 reproduction check | match true | true | yes |
| Dev qualifiers | none/on, all/off, all/on, product/on | same; each has exactly 2 of 11 periods over B | yes |
| Dev pick | CERT/product/on, 12.08% coverage, 1.14 / 1,000 | same; runner-up all/on 11.94% | yes |
| Primary (Jan 1, B 2.5, pi 10%) | 11.22% coverage, 2.01% lane failure, 1.648 / 1,000, 0 of 7 over, open 7 of 7 | same | yes |
| Starts Jan 15 / Jan 29 / Feb 12 | 1.821 (1 of 6) / 1.668 (1 of 5) / 1.603 (0 of 4) | same | yes |
| pi 5% / pi 20% | 6.99%, 1.102, 0 of 7 / 12.93%, 1.680, 0 of 7 | same | yes |
| B 1.0 / B 5.0 | 2.78%, 0.445, 1 of 7 / 21.44%, 3.614, 0 of 7 | same | yes |
| Label `fail_third` | 18.35%, 1.738, 1 of 7 | same | yes |
| Set-and-forget, primary | 17.71%, 4.414, 7 of 7 | same | yes |
| E6 reference, primary | 6.44%, 1.399, 2 of 7 | same | yes |
| Oracle, same pi / no audit | 12.94% at 2.358 / 12.69% at 2.496 | same | yes |
| H1 / H2 / H3 / H4 | met / met (4 of 4 starts) / met (ratio 0.868) / met | same | yes |

## 2. Deviations, bugs and fragile points, ranked

I found no coding error. The list mixes deviations from the pre-registration, choices that flatter the result, and
fragile points. It is ranked by how much each changes what may be claimed.

1. **High (interpretation). Probation carries H2, not re-certification.**
   - Without probation (CERT/product/off): 2.24 / 1,000 and 3 of 7 periods over B. H2 holds at only 2 of 4 starts, so
     H2 fails.
   - Theta frozen after the Jan 1 certification, with audits, probation and HT records kept: 14.37% coverage,
     2.19 / 1,000, 1 of 7 periods over (the last, 2.90). One period over at each start. H2 is met at 4 of 4.
   - Without the drift guard (CERT/none/on): 12.01%, 1.78 / 1,000, 1 of 7. H2 is met at 4 of 4.
   - Re-certification lowers escapes (2.19 to 1.65 per 1,000) at a cost in coverage (14.4% to 11.2%), and it removes
     the one overrun. It is not needed for H2. Neither is the guard.
2. **Medium. H3 compares unequal audit policies.** The selected lane is 24.9% audited (5,270 of 21,181 lane PRs). The
   oracle is audited at 10%.
   - Oracle with the same probation rule: 17.63% coverage, ratio 0.637.
   - Oracle at pi = 24.9%: 15.59% coverage, ratio 0.720.
   - On reviews actually skipped: 8.43% against 11.66% (ratio 0.723), or 13.06% for the probation oracle (0.645).
   - H3 (at least 50%) still holds. "87% of hindsight" does not.
3. **Medium. One audit draw.** Every run uses draw 1, E6's seed. I re-ran draws 1–50.
   - The fixed selected design met H1, H2, H3 and H4 in 50, 50, 49 and 50 of 50 draws. Its H3 ratio has median 0.72
     (range 0.46–0.93). Its coverage has median 9.97% (range 6.5–12.4%), against 11.22% as reported.
   - Draw 1 ranks 4th of 50 for H3. It gives the oracle its lowest coverage of all 50 draws (12.94%; median 14.06%).
   - The dev rule depends on the draw. It picks CERT/product/on in 11 of 50 draws, CERT/none/on in 22 and
     CERT/none/off in 9. Re-running the whole pipeline per draw, H2 is met in 47 of 50 and H3 in 48.
4. **Medium. A truncated final period decides "0 of 7".**
   - The data end on Apr 7 at 12:26 UTC, so PRs opened Mar 26–31 had only 6.5–12.5 days to close. Failing PRs close
     later. In Jan–Feb, 80.4% of escapes closed within 7 days, against 89.9% of all PRs.
   - The primary's final period has 36 escapes, and the budget allows 37.1. Two more escapes would put it over.
   - I re-weighted each final-period PR by its chance of having closed in time, estimated from Jan–Feb PRs. This gives
     about 2.55 / 1,000 (41.4 escapes on 16,210 PRs), which is over budget.
   - Every over-budget period in the start sweep is this final period (2.70 and 2.56). After adjustment, each of the
     four starts has exactly one period over (2.55, 2.93, 2.76, 2.70). H2 still holds.
5. **Medium-low. Set-and-forget cannot show drift tracking.**
   - It is over budget from its first period (2.82 / 1,000), against a certification bound of 2.38.
   - Its lane's share of PRs grew from 12.7% in the certification window to 17.1% in the first period, while its
     failure rate went from 1.47% to 1.65%.
   - A lane certified once that keeps its audits also beats it (1 of 7 periods over, against 7 of 7).
   - So H4's first prong shows that audits help. It does not show that the controller tracks drift.
6. **Low. A cold start flatters coverage.**
   - On the start date every deployment is on probation, and the window holds fully observed history.
   - Over the quarter, probation's share of lane PRs falls from 60% to 22%, and the audited share from 34% to 19%.
   - I also started the controller earlier (Jul 31, Oct 23 and Nov 20 2025) and scored it on the same Jan–Mar PRs. It
     still held the budget: 1.39–1.48 / 1,000 with 0, 0 and 1 periods over. But it covered only 8.4–8.9%, which is
     0.65–0.69 of the same-pi oracle.
   - Dev also starts cold, so the selection rule saw the same start-up phase.
7. **Low (deviation). The drift guard's denominators do not match.**
   - p_win is taken over window PRs closed before t, while n_rec counts every PR opened in [t−21d, t−7d), closed or
     not.
   - 1.1–5.8% of the window's reviewed PRs are not yet closed, so R comes out 1–6% lower than with matched
     denominators. This contradicts the pre-registration's "censoring does not bias the ratio".
   - Re-run with matched denominators: 11.03%, 1.60 / 1,000, 0 of 7. No verdict changes.
8. **Low (ambiguity). The product guard's reading.**
   - The code applies max(1, ·) after weighting products. The pre-registration also allows max(1, R_p) per product,
     which is stricter.
   - Re-run with the stricter reading: 10.83%, 1.56 / 1,000, 0 of 7.
   - On the primary run, the product guard and the all-PR guard give identical lanes. Dev chose product/on over
     all/on by 0.14 points of coverage.
9. **Low (shared with E6). The denominator counts closed PRs only.**
   - The cache holds 188,704 of the 210,483 AIDev PRs opened in the test quarter.
   - The other 21,779 (10.3%) were still open: 7.0% in Jan, 7.9% in Feb and 13.5% in Mar. They are absent from both
     the numerator and the denominator.
10. **Info. Two protocol flags are typed, not checked.** `"written_before_any_test_run": true` and
    `"changes_after_test": []` are literals in the code.
    - They agree with the run log, in which the same process wrote the dev table at 22:47:18 before the test stage.
    - They agree with the builder's scratch files, which ran the test-stage code on dev dates only.
    - They cannot be verified further without git.
11. **Info. Disclosed choices with no effect.**
    - H2's "at most 2 periods" is applied to later starts with 6, 5 and 4 periods. The most seen is 1.
    - The extra `fail_other` run is not pre-registered. It is labelled "(extra)".
    - ACI's start level has no ties in the grid (q_1 = 0.191 on test, 0.644 on dev), so the tie rule never mattered.

## 3. Pre-registration fidelity, line by line

| Item | Pre-registration | Code | Status |
|---|---|---|---|
| Risk score | f_fb, A = 2 | (obs_f + 2g) / (obs_fb + 2) on HT records | as registered |
| K_MIN | 5 observed PRs with feedback | obs_fb ≥ 5, HT-weighted as in E6 | as registered |
| Checkpoints | every 14 days | 14-day steps from the start | as registered |
| Window | 56 days, lag 14, closed before t | opened in [t−70d, t−14d), closed < t | as registered |
| Error rate | delta 0.05, delta/3 per stratum | delta/3 for a, b, c (also when c is empty) | as registered |
| Grid | 60 quantiles, 1%–90%, pre-start eligible scores | same; 48 unique values at Jan 1, 35 at Aug 1 | as registered |
| Records | HT: 1/pi for audits, 0 for unaudited lane PRs | same; weight 2 on probation | as registered |
| Strata and bound | E_ucb = [(1−pi)(n_a U_a + N_b U_b) + 0.5 N_c U_c] / N_w | identical; N_w = all window PRs | as registered |
| nmin | skip candidates with < 200 labelled PRs (n_a + n_b + n_c) | same; never binding in the primary run (all 48 tested at every checkpoint) | as registered |
| Sequence | conservative first; last pass before first failure; close if the first fails | same | as registered |
| Guard "all" | R = (x_rec + 5) / (n_rec p_win + 5), inflate by max(1, R) | same, but p_win drops unclosed window PRs | deviation, item 7 |
| 7-day failure | failed and closed within 7 days of opening | yes; recent PRs opened before t−7d, so all 7-day outcomes are visible at t | as registered |
| Guard "product" | per-product R, weighted by the candidate lane's window composition | weights over all strata; max after weighting | reading, item 8 |
| Never relaxes | yes | max(1, ·) | as registered |
| Probation | first 20 lane PRs per deployment at 50%, stratum c, weight 2; cost reported | counted from the start, never reset; extra cost = probation audits with u ≥ pi | as registered |
| ACI lane | eligible PRs at or below the grid's q-quantile | largest grid level ≤ q | as registered |
| ACI start | CERT/none/off on imported history | same; no ties | as registered |
| ACI update | q ← clip(q + eta(B − Ê)/B, 0, 0.9) | at every checkpoint after the first | as registered |
| ACI estimate | HT escapes per 1,000 among PRs opened in [t−28d, t−14d); audited lane PRs closed before t; would-be lane failures × (1−pi) | same; the would-be term covers pre-start PRs only | as registered |
| Selection | dev Aug–Dec 2025, B 2.5, pi 10%; ≤ B and ≤ 2 of 11 periods over; largest coverage; fallback | same | as registered |
| Order | selection run and written before any test run | dev JSON written, then test, in one process | as registered; flag typed, item 10 |
| Test runs | primary; starts Jan 15, Jan 29, Feb 12; pi 5% and 20%; B 1.0 and 5.0; `fail_third` | all present, plus `fail_other` (extra) | as registered |
| References | set-and-forget; E6 as published; best static lane in hindsight | all present; oracle at the run's pi without probation | see item 2 |
| Other designs | all 9 run on test, marked not selected | yes | as registered |
| H1–H4 | evaluated mechanically | computed in code | as registered |
| Cause analysis | only if H2 fails | not run (H2 met) | as registered |
| Changes after test | logged | empty list, typed | item 10 |

## 4. Leaks

None matters. I measured each one and re-ran the design without it.

| Possible leak | Size | Re-run without it (primary) |
|---|---|---|
| Unaudited lane PRs enter the window at their historical close time, and failing PRs close later | From Jan 29, 28–178 per checkpoint are dropped as not yet closed. They fail at 3.0–7.1%, against 1.6–2.1% for those kept. | Counted as closed at open: identical decisions (Jan 15 start: 1.81 vs 1.82) |
| Labels treated as final at close | 3.9% of failing PRs got their first failure report after close (1.0% more than a day after, 0.45% more than 14 days after). In the chosen candidates' strata, 0 were reported after the checkpoint. In the guard's recent set, 2–8 of 370–1,733. | Failures visible only from their first report: 10.72%, 1.56 / 1,000, 0 of 7 |
| The prior uses pre-start PRs that closed after the start | 5,716 of 143,702 PRs; g = 0.1038 vs 0.0989; score shift ≤ 0.0014 | Prior from PRs closed before the start: 11.14%, 1.63 / 1,000, 0 of 7 |
| Unaudited lane outcomes in the bound or the records | None. Strata b and c count audited failures only, and records give unaudited lane PRs weight 0. | — |
| PRs not yet closed | Excluded from the window and the records. The guard's numerators use 7-day outcomes, all visible by t. | — |
| Test-period information in the grid, prior or selection | None. The grid uses pre-start scores, and dev runs stop on Jan 1. | — |
| Full-label records | Used only in set-and-forget's pre-start certification and in the oracle, both by design. | — |

Probation and the product guard answer the E6 audit's findings on this quarter ("late entrants", "one product
shifted"). The test is therefore not out of sample for those two ideas. The pre-registration calls the test
exploratory, which covers this, but a write-up should say it.

## 5. Errors that would flatter

- **Escape denominators: correct.** Each period divides by all PRs opened in it. Only closed PRs are in the data
  (item 9).
- **Sentinels and escapes: correct.** An escape is a lane PR that was not audited and failed. Probation audits count as
  audits.
- **Periods: none dropped.** Empty or tiny lanes still count. The 6-day final period counts as a full period
  (item 4).
- **Coverage base: the same for all.** It is all PRs for the controller, the oracle and E6. But coverage includes
  audited lane PRs. On reviews actually skipped, the selected design is at 8.43%, not 11.22%.
- **Oracle: unequal audits.** It is generous on the budget, which it meets only overall (3 of 7 periods over). But it
  is audited at 10% (item 2).
- **Set-and-forget: as pre-registered.** It was not weakened. It fails from the first period (item 5).
- **E6 reference: as published.** It covers 6.44% at 1.40 / 1,000. At matched escapes the selected design still covers
  more: B = 2.0 gives 9.00% at 1.30, and B = 2.2 gives 9.88% at 1.47.

## 6. Simpler explanations

| Explanation | Check | Survives? |
|---|---|---|
| The lane is tiny | 11.2% coverage: 21,181 PRs, 1,990–5,095 per period | No |
| The lane is open only in easy periods | Open at 7 of 7; period base rates 4.3–5.2% | No |
| The budget is loose for this base rate | A random lane of the same size and audit share would run at 4.07 / 1,000, or 4.88 at 10% audits. The lane fails at 2.01% against 4.83%. | No |
| It simply runs well under budget | 1.65 of 2.5 overall. Periods 1–6 have 24–44% headroom. Only the truncated final period is close. | Partly |
| Extra audits, not adaptation, hold the budget | Removing probation fails H2. A frozen-theta lane with audits passes. | Yes |
| Start-up effects | Cold start covers 11.2%; warm starts cover 8.4–8.9%. The budget holds either way. | Yes for coverage, no for the budget |
| Truncation hides the final period | Adjusted, the final period is at 2.55 | Yes for "0 of 7", no for H2 |
| A lucky audit draw | H1, H2 and H4 hold in 50 of 50 draws; H3 in 49 of 50, median ratio 0.72 | Yes for the size of H3, no for the verdicts |
| The drifting product was screened out | product_3's base rate rose from 0.9% to 8.1% over the periods. Its lane grew from 61–90 to 201–290 PRs per period and failed at 3.5–8.5% mid-quarter. It is 5.1% of lane PRs and 10.6% of escapes. | No. The guard did not remove it; its small share limited the damage. |

## 7. What may and may not be claimed

May be claimed:
1. "On Aug–Dec 2025 the pre-registered rule selected CERT/product/on, and on Jan–Mar 2026 it met all four exploratory
   hypotheses." Yes. Say "exploratory" and "one audit draw".
2. "Unlike E6, the lane never locked out: it was open at all 7 checkpoints." Yes. In the reported runs the smallest
   candidates bound at 0.20–1.23 per 1,000 against 2.5, so the sequence did not stall. H1 held in 50 of 50 draws.
3. "Escapes ran at 1.65 per 1,000 PRs against a budget of 2.5." Yes.
4. "No 14-day period was over budget." Only with the caveat: the 6-day final period was at 2.43, two escapes short,
   and about 2.55 after correcting for truncation.
5. "At all four start dates, escapes were 1.60–1.82 per 1,000, with at most one period over budget." Yes. Add that
   every overrun was in the truncated final period.
6. "It fast-tracked 11.2% of PRs and skipped review on 8.4%." Yes. Add that 25% of lane PRs were audited: 2.8% of all
   PRs, 1.7 points of it from probation.
7. "The lane failed at 2.0% against a 4.8% base rate." Yes.
8. "Set-and-forget at the same budget broke it in all 7 periods (4.41 per 1,000)." Yes. Add that it broke it from the
   first period.
9. "The E6 per-lane controller covered 6.4% and shut after two periods." Yes.
10. "None of the leak checks changes the result." Yes, with the list in section 4.

May not be claimed:
11. "It holds its budget under drift because it re-certifies." No. Probation carries H2, and a lane certified once
    with the same audits also passes H2.
12. "It holds the budget with 10% audits." No. 25% of lane PRs were audited, and without probation H2 fails.
13. "It reaches 87% of the best lane in hindsight." Not on its own. Against an oracle with the same audits it is
    64–72%. Across audit draws the median is 72%, and the reported draw is the 4th best of 50.
14. "It never exceeded the budget in any period." No. Later starts exceed it in the final period. The primary's final
    period is over after correcting for truncation.
15. "The drift guard, or the product guard, keeps it within budget." No. H2 holds without the guard. The product and
    all-PR guards gave identical lanes on test.
16. "Beating set-and-forget shows that the controller tracks drift." No. Set-and-forget is over budget from its first
    period, and any audited lane beats it.
17. "CERT/product/on is the best design." No. The dev pick depends on the draw (11 of 50). Four designs qualified, each
    with exactly 2 of 11 periods over B.
18. "Escape budgets are validated." No. This is one quarter, used before, and the design ideas came from this
    quarter's audit. A prospective pilot is needed.
19. "Escapes per 1,000 of all agent PRs." Say "of PRs closed by Apr 7". 10.3% of test-quarter PRs were still open and
    are not in the data.
20. "ACI tracks the budget." No. All three ACI designs were over B in 11 of 11 dev periods and in 5–6 of 7 test
    periods.
21. "Its coverage carries over to steady state." No. With the controller already running before January, coverage was
    8.4–8.9%, not 11.2%. The budget still held.

## Reproduction (scratch, read-only)

The session scratchpad folder `.../scratchpad/e6b_verify/` (the same scratchpad as the E6 audit's `verify_e/`)
contains:

| Script | What it does |
|---|---|
| `ac_copy.py` | the module with its output redirected to `repro.json` (log: `repro.log`) |
| `indep.py` | independent implementation written from the pre-registration |
| `v1_indep_check.py` | array and JSON identity checks against the module |
| `v2_diag.py`, `v2b_label_timing.py` | probation decay, truncation, close-time filter, label timing, prior, guard denominators |
| `v3_variants.py` | ablations, leak re-runs, warm starts, budget sweep, audit-matched oracles |
| `v4_seeds.py` | 50 audit draws: full pipeline, and the fixed selected design |
| `v5_more.py` | data universe, set-and-forget mechanics, products, escape counts, ACI ties |
| `v6_aci_check.py` | independent ACI recomputation |
