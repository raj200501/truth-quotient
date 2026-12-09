# E8 independent verification

Verifier's check of `org_controller.py` and `results/org_controller.json` against `E8_PREREG.md`. Written on 2026-12-09.
Everything in E8 is exploratory: the test quarter (Jan–Mar 2026) was analysed before.

## Verdict

The builder's numbers reproduce exactly. I wrote my own D1, D2 and D3 from the pre-registration before reading
`org_controller.py`. I ran it on all 82 organisations over all 50 draws. It matches the JSON on 6,068 of 6,068
per-organisation values, and on every hypothesis number. The code follows the pre-registration. I found no leak. The
four verdicts (H1 met, H2 not met, H3 not met, H4 met) are correct as computed. The summary's reading of H2 needs one
correction. The 66–70% of focal organisations "at or under B" under D2 are mostly organisations where the network lane
admits nothing: 14 of 32 have no lane PRs. Of the 13 organisations where the lane covers at least 5% of PRs, only 2
(median over draws 3) stay at or under B. A random lane of the same size per organisation gives the same compliance.
H1 and H4 follow largely from the bound's arithmetic.

## Recomputed vs claimed

Focal set unless stated. "Primary" is seed 1. "Median" is over seeds 1–50. My numbers come from my own simulator
(`v8sim.py`, see Reproduction).

| Quantity | Builder (primary / median) | Verifier (primary / median) | Match |
|---|---|---|---|
| Focal set: organisations, test PRs | 32, 40,482 | 32, 40,482 | yes |
| Secondary band: organisations, test PRs | 50, 19,019 | 50, 19,019 | yes |
| D2 seed 1 = E6b primary: coverage, escapes/1k, lane PRs, periods > B | 0.112245, 1.648084, 21,181, 0 | 0.112245, 1.648084, 21,181, 0 (identical lane, audit and probation arrays) | yes |
| Global prior g (fail; fail_other) | 0.103752; 0.094782 | 0.1037517; 0.0947817 | yes |
| Unique grid thresholds (fail; fail_other) | 48; 55 | 48; 55 (values equal to 1e-6) | yes |
| H1: D1 share opening ≥ 4 of 7 | 0% / 0% | 0% / 0% | yes |
| D1 openings | 1 (github, Feb 26) | 1 (github, Feb 26); D1 identical in all 50 draws | yes |
| D1 pooled coverage | 0.0445% / 0.0445% | 0.04446% (18 PRs) / same | yes |
| H2: D2 share at or under B | 65.6% / 70.3% (5–95%: 62.5–78.1%) | 65.6% / 70.3% (62.5–78.1%) | yes |
| H2: D2 pooled escapes per 1,000 | 2.10 / 2.03 | 2.0997 / 2.0256 | yes |
| H2: draws meeting both prongs | 11 of 50 | 11 of 50 | yes |
| H3: organisations over B, D2 vs D3 K=2 | 11 vs 11 / 9.5 vs 9.0 | 11 vs 11 / 9.5 vs 9 | yes |
| H3: draws where D3 halves the count | 0 | 0 | yes |
| H3: coverage kept by D3 K=2 | 0.986 / 0.989 | 0.9858 / 0.9888 | yes |
| H4: D2 / D1 pooled coverage | 247 / 246 | 246.9 / 245.5 | yes |
| D3 K=2 pooled coverage | 10.82% / 10.78% | 10.825% / 10.775% | yes |
| D3 K=1 pooled coverage, escapes/1k | 10.70% / 10.63%, 2.05 / 1.94 | 10.701% / 10.632%, 2.050 / 1.939 | yes |
| Secondary: D2 share at or under B; pooled escapes/1k | 72% / 76%; 1.63 / 1.37 | 72% / 76%; 1.630 / 1.367 | yes |
| Secondary: over B, D2 vs D3 K=2 | 14 vs 14 / 12 vs 12 | 14 vs 14 / 12 vs 12 | yes |
| Secondary: D1 pooled coverage | 0 | 0 | yes |
| Focal over B under D2 (primary) | 11 | 11: Automattic, ClickHouse, PrefectHQ, adcontextprotocol, dotnet, getsentry, lablup, milady-ai, nodetool-ai, openai, tuist | yes |
| D3 stops among those 11 | milady-ai, openai, ClickHouse, Automattic | same 4; none brought under B; every escape of the 4 came before the first stop | yes |
| PrefectHQ (D2, primary) | 56 audits, 0 audited failures, 17 escapes | 56 audits, 0 audited failures, 17 escapes (512 lane PRs) | yes |
| D2 admitting periods ≥ 4 | 41% | 40.6% / 39.1% | yes |
| Per-organisation values, primary draw (lane PRs, escapes, audits, periods over B, admitting periods, D1 open checkpoints, probation lane PRs and audits, D3 stop dates; D1, D2, D3 K=2, D3 K=1; 82 organisations) | – | 3,362 checks, 0 mismatches (this includes the 50-draw medians of coverage, escapes and share of draws over B) | yes |
| Exploratory variants, primary draw (B 5.0, B 10.0, fail_other for D1/D2/D3 K=2; D4 pi 0.2 and 0.3; 82 organisations) | – | 2,706 checks, 0 mismatches | yes |
| D4 focal pooled coverage | 0.057% | 0.0568% (pi 0.3) | yes |
| D1 checkpoints (focal, 224): no tested candidate / first tested bound > 2.5 per 1,000 / open | "mostly fail on < 200 labelled PRs or a bound above 2.5" | 109 / 114 / 1 | yes |

`module_md5` in the JSON equals the md5 of the current `org_controller.py` (5238a1b6…) and `autonomy_controller.py`
(209f5e98…). So the JSON came from the code I read. `changes_after_test` is empty. I cannot check the claim that the
6-organisation profile printed only timings, because it left no record.

## Deviations, bugs and fragile points

Ranked by how much they change what may be claimed. I found no coding bug.

1. **H2's compliance share comes mostly from organisations with no lane.** This changes the reading most, and the
   summary does not say it. On the primary draw, 14 of 32 focal organisations have 0 D2 lane PRs (median 14 over
   draws). All 17 organisations with coverage under 1% are at or under B. Of the 13 organisations with coverage of at
   least 5%, 2 are at or under B (15%; median over draws 23%, from 12 such organisations). Secondary band: 20
   organisations have coverage of at least 5%, and 35% of them are at or under B (median 39%). "The network threshold
   holds inside 70% of organisations" mostly means "it admits nothing in many of them". Median per-organisation
   coverage is 0.8% (primary) / 0.7% (median). Five organisations hold 66% of the focal lane PRs.
2. **A random lane does as well per organisation.** Give each organisation a random lane of its D2 size and its D2
   audit count. The expected share at or under B is then 67.3% (primary) and 70.1% (median). D2 gives 65.6% and 70.3%.
   Expected pooled escapes are 2.22 / 2.24 per 1,000, against D2's 2.10 / 2.03. Pooled, the D2 lane fails at 2.25% per
   PR against a 7.28% focal base rate. Almost all of that gap comes from which organisations and deployments get a
   lane, not from which PRs inside an organisation get one. In 4 of the 11 over-B organisations the lane fails more
   often than the organisation as a whole: PrefectHQ 3.3% vs 2.3%, nodetool-ai 3.5% vs 2.2%, milady-ai 8.8% vs 4.7%,
   openai 10.9% vs 6.5%.
3. **H2 "not met" is a near-threshold result.** 11 of 50 draws meet both prongs. The 5th–95th range of the share
   (62.5–78.1%) spans 75%. Pooled focal escapes exceed B in some draws (95th percentile 2.99). The secondary band
   "meets" H2 on the median, but only 32 of 50 draws meet it. The focal-versus-secondary contrast is within draw
   variation.
4. **H1 follows from the bound's constants.** With 0 failures, Clopper–Pearson at delta/3 gives n·U ≈ 4.05–4.09. A
   candidate lane with no lane PRs in the window has a bound of at least about 0.9 × 4.05 / N_w. The smallest
   first-tested bound × N_w observed was 3.65, which is this floor. The bound reaches 2.5 per 1,000 only when
   N_w ≥ about 1,460 window PRs and the candidate lane has no failures. Once the organisation's own lane PRs are in the
   window, the audited stratum adds about (1−pi) × N_b × U_b ≈ 0.9 × 4.05 / 0.1 ≈ 36. The lane then needs
   N_w ≈ 14,700 to stay open. The largest focal window was 4,090 PRs (github, Mar 12). With pi = 0.3 the audited floor
   is about 9.5, so N_w ≈ 3,800 is needed, with no failures. H1 is therefore close to certain for any organisation in
   this data. It says the bound needs a network-sized window. It does not show that no single-organisation certifier
   could work.
5. **H4 is trivial given H1.** D1's focal lane is 18 PRs in one organisation, so the ratio is 247. In the secondary
   band D1's lane is empty and the ratio is infinite.
6. **D3 is a one-strike rule, and it cannot see failures that are not audited.** Over 50 draws there were 562 focal
   K=2 stops. 457 (81%) were triggered by exactly one audited failing lane PR, 91 by two, and 14 by three or four. A
   base-rate audited failure has HT weight 9. One such failure exceeds K = 2 whenever the 28-day set has fewer than
   1,800 PRs, which is every focal organisation except the largest. A probation failure (weight 1) does the same
   whenever the set has fewer than 200 PRs. On the primary draw, 6 of the 11 over-B organisations had 0 audited
   failures (PrefectHQ, nodetool-ai, getsentry, lablup, tuist, adcontextprotocol), so the rule could not fire for
   them. For the 4 it did stop, every escape came before the first stop. H3's failure is robust: 0 of 50 draws.
7. **Small numbers.** At B = 2.5, an organisation with fewer than 800 PRs may have at most 1 escape. 22 of 32 focal
   organisations have 500–999 PRs. Three of the 11 over-B organisations had 3 escapes (adcontextprotocol, getsentry,
   openai). They are still over B in 70%, 98% and 76% of draws, so they are not one-draw accidents. Over-B is
   systematic wherever 0.9 × coverage × lane failure rate > 0.0025. For example, a 1% lane failure rate needs coverage
   above about 28%.
8. **The reported "org-periods over B among open periods" is diluted.** Under D2, "open" means the network lane was
   open. So all 224 focal organisation-periods count, including the 14 organisations with no lane PRs. The builder's
   figure is 12.5% / 11.8%. Among periods in which the organisation had at least one lane PR, it is 30.4% (median
   30.6%). In the secondary band it is 20.7% (median 18.3%). The builder flags "open ≥ 4 of 7 = 100%" under D2 but not
   this.
9. **Probation is a large part of many D2 lanes.** Pooled, 16.8% of focal D2 lane PRs (20.5% secondary) are probation
   PRs, audited at 50%. Among the 18 focal organisations with a lane, the median probation share is 35%, and 8 have at
   least 50% (openai 98%, dotnet 90%). For these organisations the "lane" is mostly half-audited probation.
10. **The base-rate breakdown runs the other way to the obvious guess.** Focal, primary draw: the low-base-rate
    tercile has 64% at or under B with mean coverage 30%. The high tercile has 80% with mean coverage 4.6%. Low-rate
    organisations get large lanes and break the budget. High-rate organisations get little lane and comply.

## Pre-registration fidelity, line by line

| Pre-registration item | Implementation | Verdict |
|---|---|---|
| Data: e4_features + clean_labels, closed PRs only | `ac.prepare()`; same sorted stream as E6b | faithful |
| Owner = `repo_url.split('/')[-2]` | Same. I found no case-only duplicates among test-quarter owners. | faithful |
| Focal ≥ 500 test-quarter PRs; secondary 300–499; volume only | Counts on PRs opened Jan 1–Mar 31 | faithful (the test-quarter volume picks the set, as pre-registered) |
| Escape = unaudited lane PR with label `fail`; budget per 1,000 of the organisation's PRs | `ac.evaluate` on the sub-stream; denominator = all of the organisation's test PRs | faithful |
| B 2.5 primary; 5.0, 10.0 exploratory | All run over 50 draws | faithful |
| f_fb, A = 2, K_MIN 5; 14-day checkpoints; 56-day window, 14-day lag; delta/3 per stratum | Imported constants; copied simulator | faithful (identical arrays and timeline to `ac.simulate`) |
| pi 10%; probation of the first 20 lane PRs at 50%, weight 2 | Same; probation counted per deployment within the run's own stream, never reset | faithful |
| Product drift guard | Copied; in D1 it uses only the organisation's PRs | faithful |
| Grid: E6b's 60 levels from the full stream's pre-start eligible scores | Quantiles of `ac.simulate`'s pre-start risk; injected for each label | faithful (my independent closed-form computation gives the same 48 and 55 values) |
| Prior g from the full stream pre-start | Injected | faithful |
| Draws: seed s, one uniform per PR over the full stream; seeds 1–50; seed 1 primary | `default_rng(s).random(332406)`, indexed by full-stream row | faithful; all 50 reported, none dropped |
| D1: organisation's PRs only; history = its own pre-start PRs | Sub-stream of the organisation's rows opened before Apr 1; own event order (separate cache, so `ac._EV` is not reused across streams) | faithful |
| D2: one full-stream run; organisations keep its lane decisions | Slices of the network arrays per draw | faithful |
| D3: checkpoints from Jan 29; set = PRs opened in [t−28d, t) and closed before t; HT sum of (1−p)/p over audited failing lane PRs × 1,000 / set size; stop if burn > K; re-open when ≤ K; overlay only | Same. D3's own lane membership is used for later sets, and an empty set gives burn 0 (a logged choice) | faithful |
| D4: D1 at pi 0.2, 0.3 | Same; probation stays at 50% | faithful |
| Measures: coverage, review skipped, escapes per 1,000, audit share, open checkpoints, periods over B (last 6 days) | All reported; 7 periods, the last Mar 26–31 | faithful; D2's "open checkpoints" is the network's state (flagged) |
| Aggregates: share opening ≥ 1 and ≥ 4; median and pooled coverage; share at or under B; org-periods over B among open; pooled escapes; primary, median, 5–95%; by volume band and base-rate tercile | All present | faithful; the org-periods measure is diluted under D2 (point 8) |
| H1: < 25%, primary and median | Both required | faithful |
| H2: ≥ 75% (median) and pooled ≤ B | Median of share and median of pooled escapes | faithful (one reasonable reading; the per-draw pass count is also given) |
| H3: halving (median) and ≥ 70% coverage | Median counts; median of per-draw ratios | faithful |
| H4: D2 ≥ 2 × D1 | Primary and median both required; infinite if D1 = 0 | faithful (the pre-registration names no draw statistic; both readings give "met") |
| Secondary band, B 5/10, fail_other, over-B organisations, volume analysis | All present | faithful |
| Integrity: copied simulator reproduces E6b; D2 reproduces E6b; changes logged | Asserted in code; md5 recorded; `changes_after_test` empty | faithful; the profiling run is not in `protocol_log` (minor) |

## Leaks

None found.

- **Test-period information.** The grid and g use only PRs opened before Jan 1. Lane decisions use records of PRs
  closed before the decision time. D3 uses only PRs closed before t. The focal set is chosen on test-quarter volume,
  as pre-registered. That uses only volume and never enters a lane decision.
- **Other organisations' outcomes.** In D2, unaudited lane PRs enter the network's records with weight 0, so no
  organisation's unaudited outcomes enter anyone's decisions. Other organisations' reviewed and audited PRs enter the
  network bound. That is what the network controller legitimately sees. Deployment records (agent × repo) never cross
  organisations. In D1 the only outside inputs are the pre-start global grid and g, as pre-registered. If anything,
  that helps D1.
- **Denominators and periods.** Every organisation's test-quarter PRs are in its denominator. All 7 periods are kept,
  including the 6-day last period. A period with no PRs is not over B.
- **Draw selection.** All 50 draws are used. The primary draw is fixed at seed 1. On H2 the primary draw (65.6%) is
  less favourable than the median (70.3%).
- **Carried over from E6b.** The failure label is treated as known at close, and only closed PRs are used.

## Simpler explanations

- **"D2's compliance comes from low-base-rate organisations whose lanes would be safe anyway."** No. It comes from
  organisations with no lane or a tiny one (points 1 and 10). Low-base-rate organisations get large lanes and exceed B,
  because a 1–3% failure rate is 4–12 times the 0.25% per-PR budget. The network thresholds (0.012–0.019) are set
  against a denominator that includes all the PRs that never enter the lane.
- **"The network's lane is better than a random lane of the same size."** Inside an organisation, hardly at all: 2.10
  vs 2.22 escapes per 1,000 pooled, and the same share at or under B (point 2). Its value lies in deciding which
  organisations and deployments get a lane, and how big.
- **"D3 fires on noise."** It fires on a single audited failure 81% of the time (point 6). That failure is real, but
  the rule cannot tell a 0.3% lane from a 3% one. It never fires where no failure was audited. With 10% audits and
  lanes of a few hundred PRs per 28 days, that is common.
- **"Probation does the work."** Partly. It is 17–21% of lane PRs pooled and most of the lane in 8 of the 18 focal
  organisations with a lane (point 9).
- **"H1 reflects organisational data."** Mostly it reflects the bound's floor (point 4).

## What may and may not be claimed

May be claimed (exploratory):

1. An independent re-implementation reproduces every E8 per-organisation and aggregate number, and D2 on seed 1
   reproduces E6b's primary run exactly.
2. H1 is met. E6b's certifier, run on one organisation's PRs, opens at 4 or more of 7 checkpoints in 0 of 32 focal and
   0 of 50 secondary organisations. It opened once in total, for 18 PRs. More audits (pi 0.2 or 0.3) do not change
   this. The cause is arithmetic: this bound needs about 1,460 failure-free window PRs to open, and about 14,700
   window PRs once its own lane PRs are in the window. No organisation has more than 4,090.
3. H4 is met: D2's pooled focal coverage is 11.0% against D1's 0.04%.
4. H2 is not met for the focal set on the pre-registered median: 70.3% at or under B, below 75%. Pooled escapes are
   2.03 per 1,000. Only 11 of 50 draws meet H2, so the result is near the threshold.
5. Where the network lane is material, it does not hold the budget inside the organisation. Of the 13 focal
   organisations with coverage of at least 5%, 2 are at or under B (median over draws 23%). All 17 with coverage
   under 1% are at or under B, and 14 of those have no lane at all.
6. Inside an organisation, D2 does no better than a random lane of the same size and audit share.
7. H3 is not met in any of 50 draws. The burn-rate stop keeps about 99% of coverage but removes no over-B
   organisation. It fires mostly on one audited failure, it cannot see failures that were not audited, and in the
   caught organisations every escape came before the first stop.
8. Organisations go over B when 0.9 × coverage × lane failure rate exceeds 0.25%. In this data that means
   low-base-rate organisations whose deployments are admitted wholesale.

May not be claimed:

1. That a network-certified threshold "holds inside most" or "about 70%" of organisations as a protective property.
   Most of that compliance is organisations that received no lane.
2. That E8 shows a network effect in the pre-declared sense. The pre-declared reading is "H2 fails".
3. That one organisation cannot certify its own lane under any method. The result is specific to this bound's
   constants (CP at delta/3, pi 10–30%, B 2.5, a 56-day window).
4. That the secondary band behaves differently from the focal set (H2 met vs not met). The difference is within draw
   variation (32 vs 11 of 50 draws).
5. That local monitoring cannot work in general. Only this one-strike, 28-day HT rule at 10% audits was tested.
6. That 11% coverage is typical for a buyer. The median organisation's coverage is 0.7–0.8%, and five organisations
   hold two-thirds of the focal lane.
7. Any per-period compliance claim. In organisations with fewer than 800 PRs, a single escape decides it.
8. Any confirmatory claim. The test quarter was used before, and everything here is exploratory.

## Reproduction (scratch scripts)

These are in the verifier's scratchpad `/tmp/claude-0/s/069309310786/scratchpad/` and may be cleared later. Run them
from the repository root with `nice python <script>`.

- `v8sim.py`: my own CERT/product/on simulator with injected grid and prior. It takes any row subset of the full
  stream and builds its own event order. It also holds the D3 overlay and the per-organisation evaluation. It imports
  only `prepare` and constants from `autonomy_controller.py`. I wrote it from `E8_PREREG.md` before reading
  `org_controller.py`. The grid and g come from a closed-form full-label record computation, not from `ac.simulate`.
- `v8_repro.py`: shows that, on the full stream with seed 1, `v8sim.sim` gives lane, audit and probation arrays and
  thresholds identical to `autonomy_controller.simulate` (CERT/product/on). Result: coverage 0.112245, 1.648084
  escapes per 1,000, 21,181 lane PRs, 0 periods over B.
- `v8_run.py 50`: D1, D2, D3 K=2 and D3 K=1 for all 82 organisations over seeds 1–50. It takes 53 s.
- `v8_agg.py <pkl>`: aggregates and H1–H4.
- `v8_cmp.py`: the value-by-value comparison with `org_controller.json` (3,362 checks, 0 mismatches).
- `v8_expl.py`: primary-draw checks of B 5.0, B 10.0, fail_other and D4 (2,706 checks, 0 mismatches). It also gives the
  D1 floor diagnostics.
- `v8_simple.py`: lane size vs compliance, the random-lane baseline, the over-B anatomy, probation shares, and the D3
  trigger anatomy over 50 draws.
- `v8_timing.py`: the zero-lane diagnostics. Its first loop, now disabled, gave the stop-timing check reported in
  point 6.
