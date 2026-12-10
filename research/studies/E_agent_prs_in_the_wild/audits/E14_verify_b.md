# E14 part B: independent verification (X5, X8)

Verifier's check, 2026-12-10. Everything here is exploratory: both periods were used before. $0 spent, no network.
Python was run from the repository root with `nice -n 10`, one process at a time. No existing file was changed.
Label `fail`, B = 2.5 per 1,000, pi = 10%, E10's uniforms. "Test" is Jan–Mar 2026; "dev" is Aug–Dec 2025.

## Verdict

The builder's numbers reproduce. Every headline in the summary matches `results/live_bounds.json`. My own code for
X5(a), the concurrent lane and X8's S1 gives the same picture within draw noise. The readings stand: no X5 design meets
the success rule, the exceedance reading fires, K6 does not fire, and E11's null stands under one joint bound.

Three findings change how the results should be read:
- The concurrent lane (X5(b)) is no better overall than a uniform shrink of E10. Its one gain is nodetool-ai.
- Its bound covers expected escapes, not realized ones. Realized escapes beat the controller's own bound in about 11% of
  organisation-draws, with or without drift.
- The X8 placebo gain shows that the joint bound with data-chosen weights is loose. Net of it, no signal is near +25%.

## Recomputed vs claimed

Test, focal organisations, medians over draws unless stated. "Mine" is my own code; "JSON" is the builder's file.

| Item | Claimed | JSON | Mine |
|---|---|---|---|
| E10 baseline: pooled / median-org coverage / escapes per 1,000 | 6.35% / 3.49% / 1.70 | 6.35% / 3.49% / 1.70 | 6.35% / 3.49% / 1.70 (own E10, 50 draws) |
| E10 drift cases, mean escapes (nodetool-ai, vm0-ai) | 5.0, 10.4 | 5.0, 10.44 | 5.0, 10.44 |
| E10 reproduction checks | 1,071, 0 mismatches | same | not rerun; my own E10 matches the headline |
| X5(a) exceedances, U_t × R | 59 of 303 (19.5%) | same | 59 of 298 (19.8%), 32 test-focal orgs |
| X5(a) the 5 extra org-periods | – | focal = test ∪ dev focal (33 orgs) | mochilang (dev focal only) |
| X5(a) unguarded CP bound | – | 76 of 303 | 76 of 298 |
| X5(a) significant (binomial p < 0.05) | 2.6% | 8 of 303 | 8 of 298 |
| X5(a) no-drift share | 7.4% | 7.4% | 10.5% (my null: both window and period resampled at the pooled rate) |
| X5(a) dev-anchored grid | – | – | 54 of 301 (17.9%) |
| X5(b) median-org / pooled / per 1,000 | 2.58% / 3.61% / 1.25 | same | 2.42% / 3.36% / 1.14 (conservative variant, 50 draws) |
| X5(b) over in expectation | 1 (SciML 1.68 vs 1.65) | same | 0 (SciML 0.74) |
| X5(b) realized over | 4 | 4 | 3 |
| X5(b) nodetool-ai / vm0-ai mean escapes | 0.18 / 6.0 | 0.18 / 6.0 | 1.10 / 6.02 |
| X5(b) point estimate vs realized escapes | 49.3 vs 49.7 | same | 49.0 vs 46.0 |
| X5(b) realized ≤ own end bound | 89% | 89.2% (dev 98%) | 91.6% real labels; 87.5% permuted labels (10 draws) |
| X5(b) sensitivities: uniform prior / open as non-failure, pooled | 3.09% / 3.85% | same | not rerun |
| X5(c) CUSUM | 2.39% / 3.57% / 0.45; 0 over; 2 realized | same | parameters and rule checked; not rerun |
| X5(c) org-days closed; vm0-ai alarms | 31%; 56 | 31.2%; 55.8 | – |
| X5(c) chosen on dev | rho 3, h 2 | rho 3, h 2 keeps 91.4% of dev coverage; lowest escapes among those ≥ 90% | rule applied correctly to the logged grid |
| X5(d) G2 | 3.46% / 6.18% / 1.59; nodetool-ai over | same; 104 of 104 E12 checks | – |
| X8 S0-FF loss vs S0 | 0.7% | 0.66% | 0.7% (12 draws) |
| X8 placebo vs S0, test / dev | +5.9% / +0.7% | same | +6.0% / −0.2% (12 draws) |
| X8 S1 vs S0, test / dev | +18.2% / +3.5% | same | +17.6% / +1.2% (12 draws) |
| X8 S1 net of placebo, test / dev | +11.6% / – | +11.6% / +2.8% | +11.1% / +1.3% |
| X8 S2, S6 vs S0, test / dev | +24.7%, +26.9% / +5.5%, +5.6% | same | not rerun |
| X8 orgs over in expectation | 3–4 vs 2 for S0 | S1 3, S2 3, S6 4 | – |
| Optimizer vs SLSQP | p95 gap 0.2%, max 5.2% | same (150 instances, S6, seed 1) | on the same S1 instances the builder's optimizer beats my direction search by 1.5% (test) and 2.6% (dev) |
| Runtime | 437 s | 436.6 s | – |

My dev S1 gain is lower than the builder's. On identical instances the builder's optimizer finds slightly more
coverage than mine, so the gap is my optimizer, not theirs. Neither is near +25% on dev.

My X5(b) is my own reading of the pre-registration, written before I read `live_bounds.py`. It differs in details: a
rolling 14-day projection control and no lane when that control has under 50 PRs. It lands close to the builder's
numbers.

## Deviations

From the pre-registration's text. Each is logged by the builder unless marked.
1. **X5(b) counts pending lane PRs (not logged as a deviation).** The pre-registration says estimated escapes are the
   lane PRs "whose 7-day outcome is due". The builder also charges not-yet-due lane PRs at the latest bound. This is
   conservative and sensible. It is listed as an implementation choice, not as a deviation. Under the literal reading
   (my "due-only" variant, 50 draws):
   - median-org coverage is 4.35%, pooled 4.95% and escapes 1.72 per 1,000;
   - 4 organisations are over in expectation (nodetool-ai 4.24 vs 2.62 allowed, ClickHouse 3.72 vs 1.48), and 8 are
     realized over.

   It still fails the success rule.
2. **X5(b) "n < 50 control PRs means no lane" is read loosely.** The builder closes the lane only when no cohort has a
   bound and E10's opening bound is missing. A cohort with fewer than 50 due control PRs is charged at another cohort's
   bound, or at E10's lagged bound. Even with no lane at all, 67 of 210 test focal organisation-cohorts (32%) never reach
   50 due eligible PRs. For small organisations the accounting is therefore partly lagged, not concurrent.
3. **X5(a)** uses test ∪ dev focal (33 organisations). It extends the grid back to the first valid checkpoint (2025-03-27).
   The 32-organisation figure is 59 of 298 (19.8%). Same reading.
4. **X5 success rule.** "Median pooled focal coverage" is read as median-organisation coverage. This matches the
   statistician's 4.4% = 3.5% × 1.25. The literal reading also fails for (b) and (c). G2 passes it, but G2 is a
   comparator, not a candidate.
5. **X8** replaces the per-stratum n ≥ 50 rule with an organisation-level n ≥ 50. The placebo stop rule tests only
   losses, so a 5.9% placebo gain passes it. The builder flags this.
6. **Three reporting-only fields were added after the first run.** The code's mtime (02:14:07 UTC) sits between the
   first run (02:06–02:13) and the final one (02:14–02:21), which fits the log. The first run's JSON was overwritten,
   so "matched every number" cannot be checked.

## Validity of the bound

- **The confidence sequence is correctly coded.** The builder's `bbm_upper` equals my independent implementation to
  5 decimals on 7 test points.
- **It is time-uniformly valid on stationary streams.** I ran 20,000 Bernoulli streams per rate, checking every n up to
  2,000. The share whose bound ever fell below the true rate was:

  | Rate | Miss share |
  |---|---|
  | 1% | 0.4% |
  | 2% | 1.1% |
  | 4.6% | 2.5% |
  | 10% | 3.8% |
  | 20% | 4.3% |

  All are under 5%. With looks only from n = 50, about daily, the share is at most 1.8%. The builder's log reports
  0.0–0.6%; that was at different n.
- **It holds on real cohorts.** I took test focal cohorts with no lane and applied the controller's visibility rules
  (due at 7 days, still-open PRs counted as failures). The daily bound fell below the cohort's final failure rate in 1
  of 143 organisation-cohorts with a usable bound. On dev it did so in 0 of 82.
- **It bounds expected escapes, not realized ones.** Realized escapes stayed within the controller's own end-of-period
  bound in:
  - 89.2% of organisation-draws in the builder's run;
  - 91.6% in mine;
  - 87.5% with failure labels permuted within each organisation, which removes drift.

  The shortfall is Poisson noise in small counts, not drift. A per-organisation "95% bound on escapes" is therefore not
  earned for realized escapes.
- **Gaps in concurrency.**
  - Lane PRs from the last 7 days of a period are never due. They are charged at an older cohort's bound.
  - Cohorts with fewer than 50 due controls borrow another cohort's bound (deviation 2).
  - Validity rests on exchangeability within a 14-day cohort.
  - There is one sequence per cohort at alpha 0.05, with no correction across cohorts.
- **The still-open rule dominates the shares.** Counting open PRs as failures pushes the bound to 0.35–0.80 for weeks.
  In nodetool-ai's primary trace the bound stays at 0.65–0.80 from Feb 24 to Mar 14, and the lane is shut. The share
  then jumps to the 0.5 cap on Mar 17–20 when those PRs close.

## Leaks

- **None found in the X5(b) code.**
  - A PR enters its cohort's sequence at the first midnight more than 7 days after it opened.
  - Its label is used only if it closed before that midnight. Otherwise it counts as a failure until it closes.
  - Lane PRs, audited lane PRs included, never enter the control.
  - The volume and eligible-share forecasts use the previous 14 days only. The allowance counts PRs already opened.
  - The final point estimate uses end labels, but only for reporting.
- **None found in the X5(c) code.** The CUSUM reads control PRs 3–4 days after they open, using 3-day failures. Its p0
  comes from the E10 window, closed before t.
- **Inherited label-timing look-ahead (small).** The `fail` label uses every human comment, including those posted
  after close.
  - Of 2,946 failing test PRs in focal organisations, 120 (4.1%) got their first failure report after closing, and
    1.0% more than a day after.
  - Among 2,022 3-day failures, 20 (1.0%) were first reported more than 3 days after opening. The CUSUM therefore saw
    them before they existed.
  - In X5(b) this look-ahead only raises the count, so it is conservative. In X5(c) it can only help, by about 1%.
- **CUSUM parameters came from dev only.**
  - The grid and the selection rule are in the code and log before any run.
  - In the code, dev selection runs before any test-period design, and an interim JSON is written first.
  - The chosen (rho 3, h 2) is the rule's correct pick from the logged dev grid.
  - I cannot verify the overwritten first run.
  - Design-level knowledge of test was present, as the red team said (A8). The CUSUM family, 3-day failures and the K6
    cases were written after E10's test drift was known, so K6 is scored on the 2 known cases.
  - The Beta(1, 19) prior used the known pooled base rate, about 5%.
- **The dev selection did not transfer.** CUSUM kept 91.4% of R-ALL's pooled coverage on dev and 56% on test
  (3.57% vs 6.35%).

## Simpler explanations

**A smaller lane?** I ran E10 with every share multiplied by k (my own E10, 50 draws, test focal):

| E10 × k | Pooled | Median org | Per 1,000 | Over in expectation | Realized over |
|---|---|---|---|---|---|
| 1.00 | 6.35% | 3.49% | 1.70 | nodetool-ai, vm0-ai | 6 |
| 0.74 | 4.71% | 2.57% | 1.26 | nodetool-ai (4.10) | 4 |
| 0.56 | 3.58% | 1.89% | 0.95 | nodetool-ai (3.30) | 2 |
| 1.183 | 7.49% | 4.12% | 1.99 | 5 | 8 |
| 1.27 | 8.02% | 4.51% | 2.15 | 8 | 9 |

- **X5(b)** (2.58% median, 3.61% pooled, 1.25):
  - At equal median coverage (k = 0.74), the shrink gives more pooled coverage (4.71%) for the same escapes (1.26) and
    the same realized-over count (4).
  - At equal pooled coverage (k = 0.56), the shrink has fewer escapes (0.95 vs 1.25).
  - X5(b)'s lane fails more per lane PR: 34.6 per 1,000 lane PRs vs E10's 26.8.
  - Its only clear gain is nodetool-ai (0.18 vs 3.3–4.1). It leaves SciML marginally over instead.
- **X5(c)** CUSUM beats the shrink at equal pooled coverage (k = 0.56): 0.45 vs 0.95 per 1,000, 0 vs 1 over, and a
  higher median (2.39% vs 1.89%). It fails 12.5 per 1,000 lane PRs. This is the one design that removes lane exposure
  in bad periods, not just lane size. It holds vm0-ai mostly by keeping its lane shut (0.44% coverage).
- **G2** is slightly better than a 3% shrink, as in E12.

**Carry-forward?** I ran my X5(b) variant with and without carry-forward over 20 draws:

| | Pooled | Median org | Per 1,000 |
|---|---|---|---|
| With carry-forward | 3.37% | 2.45% | 1.20 |
| Without | 2.25% | 1.47% | 0.74 |

- The lane does not move late: 37.1% vs 37.2% of lane PRs fall in the third month.
- Escapes per lane PR are about the same (35.8 vs 35.0 per 1,000).
- Carry-forward recovers part of the coverage that bounding costs. It is not a hidden late-quarter spend, and it gives
  no gain over E10.

**X8 gains: noise or selection?**
- The placebo's extra coverage is a bigger lane at the same failure rate per lane PR: 26.6 vs E10's 26.8 per 1,000
  lane PRs. Its escapes rise (1.79 per 1,000; 3 organisations over). The fixed-weight bound is loose when the weights
  are chosen from the same window counts.
- On test the signals do more than scale up. S1 at 7.51% coverage has 1.58 per 1,000; E10 scaled to the same coverage
  has 1.99 and 5 over. S2 and S6 have 1.54–1.70, against 2.15 for E10 scaled to 8.0%.
- Dev does not repeat this. S1 has 6.7 vs E10's 5.8 per 1,000 lane PRs, and S6 has 7.6. Dev has 4 focal organisations.

## What may and may not be claimed

May be claimed (exploratory; one reused quarter; label units):
1. E10's lagged bound U_t × R was beaten by the next 14 days' reviewed failure rate in 59 of 303 focal
   organisation-periods (19.5%). That is about twice the 7–11% expected without drift. Only 2.6% were individually
   significant, so drift was common but mostly small. The pre-registered reading fires: sell only "expected ≤ B".
2. The beta-binomial mixture confidence sequence (Beta(1, 19), alpha 0.05) was coded correctly. It was valid in
   simulation (miss ≤ 4.3%) and on real cohorts (1 of 143).
3. The control-based point estimate of spent escapes was unbiased: 49.3 estimated vs 49.7 realized, pooled.
4. Concurrent accounting brought nodetool-ai and vm0-ai within budget in expectation, at 2.58% median-org coverage
   against E10's 3.49%. It did not meet the success rule.
5. A dev-chosen CUSUM had 0 organisations over in expectation and 0.45 escapes per 1,000, at 3.57% pooled coverage.
   That is fewer escapes than a uniform shrink of E10 to the same coverage. It did not meet the success rule.
6. K6 did not fire as pre-registered.
7. Under one joint bound, no signal gained +25% over S0 in both periods, so E11's null stands. Net of the placebo, test
   gains were +12–20%, and dev gains +3–5%.

May not be claimed:
1. "Certified" or "95%" for an organisation's realized escapes. Realized escapes beat the controller's own bound in
   about 11% of organisation-draws, and in 12.5% with drift removed.
2. That concurrent accounting beats E10 or a simple shrink. At the same median coverage, a 26% shrink of E10 gives
   more pooled coverage for the same escapes.
3. That the accounting is fully concurrent. About a third of focal organisation-cohorts never reach 50 due control
   PRs, and the last 7 days are charged at older bounds.
4. That CUSUM's coverage cost is known. It kept 91% of coverage on dev and 56% on test.
5. That any design "solves drift". The two drift cases were known in advance (K6 is circular), and both periods were
   used before.
6. That the joint bound is valid at the chosen weights. The placebo gained 5.9%, and X8 designs leave 3–4
   organisations over in expectation, against 2 for S0.
7. That stratification reopens, or that a signal gain holds on dev.
8. Anything in true-defect units: all of this is in label units.

## What this means for "certified" in the pitch

The pitch should drop "certified", or define it narrowly. These replays support three things, all in label units:
- an unbiased running estimate of escapes from the reviewed PRs;
- an anytime-valid upper bound on the lane's failure rate;
- a contract on expected escapes.

They do not support a per-organisation, per-quarter promise on realized escapes. Realized escapes exceed the system's
own bound about one time in nine, even without drift. Holding the two drift cases cost about a quarter to two fifths
of coverage. A plain shrink of E10 does about as well as concurrent accounting. Honest wording: "a randomized fast lane
sized to an expected escape budget, with a live estimate and an always-valid interval". Present CUSUM as the drift
alarm. A held-out quarter is still needed before any stronger word.

## Reproduction

The verifier's scripts listed below were run from a local scratch folder and are not in the repository. Each was run
from the repository root with `nice -n 10 python -W ignore <script>`.

| Script | What it does | Time |
|---|---|---|
| `load.py` | arrays: E10 order, probation, owners, E11's S1 | 2 s |
| `x5a.py` | X5(a), both grids, stationary null | 1 s |
| `x5b.py test due,committed 1,...,50` | my concurrent lane, two accounting variants | 5.5 min |
| `x5b2.py test committed,committed_nocf 1,...,20` | carry-forward check, monthly lane split, end-of-period bound | 2 min |
| `shrink.py 1.0,0.75,0.68,0.56` and `shrink.py 1.183,1.27,0.74` | E10 × k | 5 s each |
| `x8.py test 1,...,12` and `x8.py dev 1,...,12` | S0 (CP), S0-FF, S1 and the placebo under the joint bound | about 1 min each |
| `optcheck.py` | my optimizer vs `live_bounds.alloc_joint` on identical instances | under 1 min |
| `validity.py synthetic`, `validity.py cohorts`, `validity.py permute` | the bound's validity checks | 14 s, 6 s, 73 s |
| `labeltime.py` | label timing from the raw comment tables, read in batches | 30 s |

The builder's files are `live_bounds.py` (md5 f642965a…, per the JSON) and `results/live_bounds.json`.
