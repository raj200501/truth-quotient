# E6b simulation audit: `autonomy_sim.py`

Scope: `autonomy_sim.py` (md5 41e8934d...) and `results/autonomy_sim.json` (md5 16444818...), checked against the
simulation section of `E6b_PREREG.md` and the controller rules it reuses from `autonomy_controller.py` (md5 209f5e98...,
the md5 recorded in the JSON). Data: `e4_features.parquet` (md5 6858d228...) and `clean_labels.parquet` (md5
9eb189f3...), unchanged. No repository file was edited except this report. No git command was run except one read-only
`git status` at the start. One Python process at a time, except a few-second patch script that once overlapped the main
re-run. About 63 CPU-minutes in total. Scratch scripts are listed at the end. Runs marked "exploratory" are my
additions; they are not pre-registered.

## Verdict

The numbers are right. Re-running the module with its own seeds reproduced all 3,077 numbers I compared in the JSON,
headline numbers included, to the last digit. A second implementation of the CERT decision, written from the
pre-registration, chose the same threshold in all 832 checkpoint decisions compared. The simulation section is implemented as
registered. I found no coding bug, and no leak moves a result. Two small drift-guard deviations come from the
controller; fixing both costs under one point of coverage and changes no reading. The weakness is what the numbers can
carry. The synthetic world is easier than the data it imitates. Its lanes fail at 1.15–1.26% per PR, against 1.45% in
the dev replay and 2.01% in the test replay, and the dev replay's result (2 of 11 periods over budget) occurs in only
5–9% of simulated runs. The pre-registered drifts barely reach the lane: past start-up, the selected design runs at a
third of the budget in all four scenarios. Its edge over CERT/none/off is probation, mostly in the first two periods;
without the guard it does almost as well. Re-certification matters, but mainly because it shrinks the start-up lane,
which it does even when nothing drifts. Within-deployment drift of the size seen in the real dev data, which the sim
omits, doubles the selected design's over-budget periods (2.8% to 5.5%) and closed checkpoints (3.3% to 7.4%); still no
run exceeds the budget over its whole length. The sim supports "E6's lock-out is structural" and "the selected design
held its budget in a calibrated synthetic world". It does not support "it holds its budget under drift" or "the guard
catches shifts".

## 1. Recomputed vs claimed

Method. `r1_rerun.py` imports the module and calls its own functions (calibration, world generator, scenario streams,
controllers, metrics) with its own seeds: 234 replications, 4 scenarios. `r6_rest.py` does the same for the five
not-selected designs that `r1` did not run. Both compare every number with the JSON after the module's own rounding.
`r2_indep.py` re-implements the CERT decision from the pre-registration (strata, Clopper–Pearson at delta/3, the
200-labelled skip rule, the fixed sequence, the product guard) without the module's code, and compares the chosen
threshold at every checkpoint.

| What was compared | Numbers | Differences |
|---|---|---|
| `calibration` | 693 | 0 |
| `synthetic_streams` | 144 | 0 |
| `results`: E6, CERT/none/off, CERT/product/on, S0–S3 | 672 | 0 |
| `not_selected_designs`: 7 designs, S0–S3 | 1,568 | 0 |
| `checks`: E6 via the controller equals E6 as published | 1 | 0 |
| Independent CERT decision vs module (CERT/none/off and CERT/product/on; 8 worlds × 4 scenarios × 13 checkpoints) | 832 | 0 |

Headline numbers, as stored in the JSON (MC standard errors in brackets):

| Scenario | Design | Periods over B | Long-run escapes per 1,000 | Coverage | Closed checkpoints | Runs with long-run > B | Recomputed |
|---|---|---|---|---|---|---|---|
| S0 | E6 per-lane | 0.3238 (0.00536) | 2.29849 (0.05158) | 0.10821 | 0.64563 | 0.27778 | identical |
| S0 | CERT/none/off | 0.14629 (0.00532) | 1.40795 (0.01708) | 0.12568 | 0.04602 | 0.0 | identical |
| S0 | CERT/product/on | 0.02893 (0.00318) | 1.03883 (0.01308) | 0.12815 | 0.03353 | 0.0 | identical |
| S1 | E6 per-lane | 0.31953 (0.005) | 2.21681 (0.0479) | 0.10156 | 0.64694 | 0.23932 | identical |
| S1 | CERT/none/off | 0.14957 (0.00578) | 1.41953 (0.01839) | 0.1193 | 0.05194 | 0.0 | identical |
| S1 | CERT/product/on | 0.02794 (0.00287) | 1.01416 (0.0137) | 0.11904 | 0.04504 | 0.0 | identical |
| S2 | E6 per-lane | 0.31854 (0.00517) | 2.16033 (0.04612) | 0.09865 | 0.65023 | 0.20513 | identical |
| S2 | CERT/none/off | 0.14398 (0.00567) | 1.38331 (0.01657) | 0.11871 | 0.04504 | 0.0 | identical |
| S2 | CERT/product/on | 0.02334 (0.00258) | 0.96707 (0.01317) | 0.1181 | 0.03485 | 0.0 | identical |
| S3 | E6 per-lane | 0.31492 (0.00491) | 2.04941 (0.0423) | 0.09348 | 0.65155 | 0.15385 | identical |
| S3 | CERT/none/off | 0.16732 (0.00593) | 1.41929 (0.01878) | 0.1119 | 0.06246 | 0.0 | identical |
| S3 | CERT/product/on | 0.03254 (0.00328) | 0.98589 (0.0138) | 0.11069 | 0.05325 | 0.0 | identical |

Numbers I derived from the same re-run (not in the JSON):

| Quantity, range over S0–S3 | CERT/product/on (selected) | CERT/none/off |
|---|---|---|
| Periods over B, periods 1–2 only | 8.8–13.2% | 64.7–72.6% |
| Periods over B, periods 3–13 | 1.2–1.6% | 5.2–6.6% |
| Share of all over-budget periods that fall in periods 1–2 | 53–63% | 67–70% |
| Escapes per 1,000, periods 5–13 | 0.78–0.87 (31–35% of B) | 1.01–1.07 (40–43% of B) |
| Periods over B on realized escapes (Poisson draws around the expected ones) | 3.4–4.1% | 15.0–16.7% |
| Lane failure per PR | 1.15–1.26% | 1.26–1.43% |
| Lane PRs per day | 87–100 | 88–98 |
| Audited lane PRs, share of all PRs | 2.3–2.7% | 1.1–1.3% |
| Reviews skipped (coverage minus audited) | 8.7–10.1% | 10.1–11.3% |
| Runs with at least one closed checkpoint | 27–43% | 35–46% |
| Runs with 3 or more consecutive closed checkpoints | 1.3–4.7% | 2.6–6.4% |

E6 per-lane: a lane exists in 35% of periods, and 91–92% of those periods are over B. In 98–99% of runs it is closed
at 3 or more consecutive checkpoints. 96–97% of its closures happen with its own lane PRs in the window.

## 2. Deviations and bugs, most serious first

**Bugs: none found.** The re-run is exact. The independent CERT decision agrees everywhere. Event order, window filters,
HT weights, escape and coverage counts are as registered.

1. **The synthetic world is easier than the replays (high).**
   - The selected design's lane fails at 1.15–1.26% per PR in the sim. In the replays it failed at 1.45% (dev) and 2.01%
     (test).
   - Past start-up, simulated escapes average 0.86–1.08 per 1,000 (periods 3–6). The dev replay averaged 1.69 (periods
     3–7) and the test replay 1.55 (periods 3–6).
   - Counting realized escapes, as the replays do: simulated runs reach the dev replay's 1.69 in 2–9% of cases and the
     test replay's 1.55 in 6–17%. The dev replay had 2 of 11 periods over budget; simulated runs have 2 or more in 5–9%.
     (CERT/none/off: 3 of 11 in the replay, 24–31% of simulated runs.)
   - Causes I could measure: no within-deployment drift (item 4); a beta fit that puts too many deployments at zero
     failures (deployments with 20–49 PRs: 55% predicted vs 50% observed; 50–199 PRs: 40% vs 33%); labels final at
     close (`E6b_verify.md`: 3.9% of failing PRs were first reported after close); a stream busier than the dev data
     (735–808 vs 646 PRs per day).

2. **The pre-registered drifts leave most of the headroom (high).**
   - Past start-up (periods 5–13), the selected design runs at 31–35% of B and CERT/none/off at 40–43%, in every
     scenario.
   - Periods over B barely move between scenarios: CERT/none/off 14.4–16.7%, the selected design 2.3–3.3%.
   - S1 raises the population failure rate from 4.9% to 6.8%. The selected lane's failure rate rises from 1.08% to 1.33%
     in period 6 and falls to 1.17% in period 7 (S0: 1.03%).
   - Even with product 0 at 5× (exploratory, 100 runs), the selected design is over B in 3.2% of periods.
   - So S1–S3 do not separate designs that track drift from designs that do not.

3. **The edge over CERT/none/off is probation, mostly at start-up (high, for interpretation).**
   - Selected minus CERT/none/on (same probation, no guard): −0.16 to −0.79 points of periods over B (paired SE
     0.13–0.19). With product 0 at 5×: −0.62 (SE 0.24).
   - Selected minus CERT/none/off: −11.7 to −13.5 points; in periods 3–13 only, −3.7 to −5.1.
   - The same audit budget spread evenly does not work: CERT/none/off at pi = 20% audits 3.0–3.3% of PRs (the selected
     design 2.3–2.7%) and is still over B in 17–19% of periods.

4. **Within-deployment drift, absent from the sim, matters (high; exploratory).**
   - In the real dev data, failure rates in the first and second halves of each deployment's PRs agree less than in
     random halves: covariance ratio 0.936 (857 deployments; deployment bootstrap 90% interval 0.88–0.99). Rates also
     fall from 6.0% to 5.0% between halves. The sim has neither effect.
   - I added stationary drift: each deployment redraws its failure and feedback probabilities from the calibrated
     distribution at random times, at the rate that matches the real ratio (mean regime 174 days). Population risk stays
     at 4.9%.
   - Selected design, same 100 worlds: periods over B 2.8% → 5.5% (paired +2.7 points, SE 0.8); periods 3–13 1.3% →
     3.3%; lane failure 1.15% → 1.53%; closed checkpoints 3.3% → 7.4%; coverage 12.8% → 10.3%. No run's long-run average
     exceeds B.
   - At three times that drift rate: 8.8% over B, lane failure 2.04%, 12.6% closed, coverage 8.1%.
   - CERT/none/on stays within 0.7–1.4 points of the selected design.
   - With this drift the replays look ordinary. On realized escapes, 2 or more of 11 periods over B happen in 21% of
     runs and a periods 3–7 average of 1.69 or more in 19%, against 8% and 7% in S0.

5. **Re-certification works mainly by shrinking the start-up lane (medium, for interpretation; exploratory).**
   - A threshold frozen after the first certification, with the same audits, probation and records, is over B in
     21–36% of periods (19–31% within the first 7), against 2.3–2.8% re-certified on the same 60 worlds. Its long-run
     escapes are 2.11–2.37 per 1,000, and 18–32% of runs exceed B over the whole run. With 180 days of history (S0, 30
     worlds) it is still over B in 20% of periods.
   - Frozen minus re-certified: +24 points of periods over B in S0, +19 to +34 in S1–S3. So it matters about as much
     without drift.
   - The frozen lane grows from 18% to 23% of PRs over the run. The re-certified lane shrinks by a third or more at the
     third checkpoint in every scenario (S0: from 19.0% to 12.9% coverage). That is the first checkpoint whose window
     holds the lane's own PRs, which are audited at 10% or 50%, so the bound widens.
   - So re-certification holds the budget in the sim, but by conservatism under sparse audits, not by tracking drift.
     In the replay a frozen lane passed H2 over one quarter (L-E6b-5). In the sim a frozen lane is over B in 19–31% of
     the first 7 periods and creeps toward B after that.

6. **Coverage counts audits (medium).** Coverage is lane PRs over all PRs, audited lane PRs included, as registered.
   The selected design audits about twice the share CERT/none/off does. On reviews actually skipped it is 1.2–1.4 points
   behind CERT/none/off, although its coverage is equal or ahead.

7. **"Lock-out frequency" is read as the share of closed checkpoints (medium).** That mixes one-off closures with
   lock-outs. The selected design is closed at 3.4–5.3% of checkpoints, but 27–43% of runs close at least once, and
   1.3–4.7% close at 3 or more checkpoints in a row. E6's closures follow a cycle: open at checkpoints 1–2, closed at
   most of 3–7, open again at 8–9, then closed. It reopens only when its own lane PRs leave the window.

8. **The 60-day imported history is a free choice that sets the start-up transient (medium).**
   - Same 30 S0 worlds with 180 days of history: CERT/none/off's periods over B fall from 58% to 45% in periods 1–2 and
     rise from 5.5% to 7.9% in periods 3–13 (13.6% overall both ways). The selected design goes from 4.1% to 3.3%, and
     coverage from 12.9% to 14.7%.
   - In the real data, eligibility also jumped at the dev start: the periods in the first window had eligible shares of
     18%, 16%, 24% and 50%, and the first dev period 54%. So 60 days is not unrealistic for that replay.

9. **Two guard deviations, inherited from the controller (low).**
   - (a) p_win divides by window PRs closed before t, while n_rec counts all recent PRs. Censoring inflates p_win, so the
     ratio is not horizon-matched as the pre-registration intends ("censoring does not bias the ratio").
   - (b) The product guard averages R_p over products before taking max(1, ·). A product with R_p below 1 offsets one
     above 1.
   - Each fix alone tightens 35% of the selected design's checkpoint decisions (first-order, 416 decisions).
   - Full re-run with both fixed (60 worlds × 4 scenarios): periods over B −0.1 to −0.4 points (SE 0.1–0.2), long-run
     −0.07 to −0.09 per 1,000, coverage −0.6 to −0.8 points, closed checkpoints −0.2 to +1.3 points.
   - The module's reading is the looser one. It flatters coverage slightly, not the budget.

10. **The stream is not at steady state (low).** The docstring says the deployment population is drawn from its steady
    state. The fitted process implies 1,884 PRs per day in the long run (the JSON's own fit check; my Monte Carlo gives
    1,894), against 646 observed. The stream grows from 735 PRs per day (history) to 808 (last period). The volume match
    depends on the 365-day burn-in, which is not pre-registered. The JSON notes disclose the growth.

11. **The violation metric uses expected escapes (low; as registered).** That is the right ground truth. But an operator
    counts realized escapes, and on those the selected design is over B in 3.4–4.1% of periods, not 2.3–3.3%.

12. **E6 is judged against a budget it does not target (low; disclosed).** Its lanes fail at 2.36–2.44% per PR, near its
    own 2.5% target. It misses its own target in 32–40% of the periods in which it has a lane.

13. **Timing (note).** The module was last changed at 22:50:01, after the replay's test run ended (22:48:40). The JSON
    was written at 23:47:56. The sim uses no test-quarter PRs and reads the dev selection. S1 and S2 mirror what the E6
    audit saw in the test quarter (one product shifting, risky entrants). So they are not blind tests.

## 3. Pre-registration fidelity, line by line

Simulation section:

| Item | Pre-registration | Code | Status |
|---|---|---|---|
| Ground truth | known p_i; violations are ground truth | expected escapes = sum of p_i over unaudited lane PRs opened in a period / all PRs opened in it × 1,000 | as registered |
| Calibration period | AIDev dev period | PRs created Aug 1 – Dec 31 2025; labels as of the data end (Apr 7 2026) | as registered; labels learned after Dec 31 are used (section 4) |
| Deployment arrival | fit; in JSON | Poisson, 66.57 per day | as registered |
| PR rates | fit; in JSON | one-PR share 0.306; log-normal count and daily rate; maximum likelihood, censored at Dec 31 | as registered; fitted spans are shorter than observed (median 11.4 vs 17.8 days) |
| Failure probability | beta fit | moments: mean 4.90%, sd 7.6% | as registered; too many near-zero deployments (item 1) |
| Feedback probability | fit | failing PRs always get feedback; clean PRs beta, mean 0.446; Gaussian copula with p, rho 0.533 | as registered |
| Close delays, failing slower | fit | empirical quantiles by class; failing median 1.94 days, 23% over 14 days | as registered; PRs still open at the data end are absent (disclosed) |
| S0 | stationary | p fixed per deployment | as registered for risk; volume and eligibility grow (item 10) |
| S1 | one product with about 25% of PRs, p × 2.5 at day 70 | product 0 of 4 equal random labels (25.1% of PRs), PRs opened from day 70 | as registered |
| S2 | entrants after the start at 1.5× incumbents' mean risk | deployments whose first PR is at or after day 0: p × 1.5 | as registered |
| S3 | population-wide linear +50% over 90 days | p × (1 + 0.5 min(t/90, 1)) | as registered |
| Controllers | E6 per-lane (frozen), CERT/none/off, selected design, all at B = 2.5 | E6 as published (identity check passes); CERT/none/off; CERT/product/on read from the dev `selection` key (the only one) | as registered; E6 targets its own per-lane rate (disclosed) |
| Other designs | not required | the other 7, labelled "not selected" | addition, labelled |
| Metrics | periods over B; long-run escapes; coverage; lock-out frequency | as named; lock-out = share of closed checkpoints | as registered; the lock-out reading is coarse (item 7) |
| Replications | about 60 CPU-minutes, at least 30, MC errors | 234 per scenario in 54.9 CPU-minutes; SEs across replications | as registered |
| Imported history, burn-in, products | not specified | 60 days (records empty at day −60); 365-day burn-in; 4 synthetic products without risk differences | free choices (items 8 and 10), disclosed |

Controller rules the sim reuses (checked here on synthetic streams; `E6b_verify.md` checked them on the replay):

| Item | Pre-registration | Code | Status |
|---|---|---|---|
| Target | escapes per 1,000 of all PRs; escape = failure in an unaudited lane PR | same | as registered |
| Bound and strata | E_ucb = [(1−pi)(n_a U_a + N_b U_b) + 0.5 N_c U_c] / N_w; strata a, b, c | same | as registered; independent re-implementation agrees |
| Delta split | exact Clopper–Pearson at delta/3 | `CERT_SPLIT = 3` | as registered |
| nmin | 200 labelled PRs (n_a + n_b + n_c) | `NMIN_LAB = 200`, counted on labelled PRs | as registered |
| Skip rule and sequence | skip under 200; last pass before the first failure; first tested fails → closed | `fixed_sequence` | as registered |
| Window | 56 days, lag 14, closed before t | same | as registered |
| Guard, recent set | 7-day failures of reviewed PRs opened in [t−21d, t−7d) | same; all such outcomes are visible at t | as registered |
| Guard, p_win | 7-day rate in the window; horizon-matched | denominator = window PRs closed before t | letter yes, intent no (item 9a) |
| Guard, pseudo-count | 5 | `G_K = 5` | as registered |
| Guard, never relaxes | max(1, R) | max(1, composition-weighted mean of R_p) | the looser of two readings (item 9b) |
| Probation | first 20 lane PRs of a deployment at 50%, HT weight 2 | `PROB_N, PROB_P = 20, 0.5` | as registered |
| Records and grid | HT records; 60 pre-start quantiles | same | as registered |
| ACI update and window | q ← clip(q + eta(B − Ê)/B, 0, 0.9); Ê from PRs opened in [t−28d, t−14d) | same; the "would-be lane" part covers pre-start PRs only | a reading; ACI was not selected |
| Selection and order | dev only; written before any test run | written at 22:47:18, before the test; the sim reads it | as registered |
| H1–H4 | evaluated mechanically | computed in code in the controller JSON; the sim has no hypotheses | as registered |

## 4. Leaks

| Possible leak | Found? | Size in the sim | Effect |
|---|---|---|---|
| Unaudited lane outcomes in the bound or records | No | strata b and c use audited failures only; records give unaudited lane PRs weight 0 | — |
| Labels of PRs not yet closed | No | window and records require closed before t; guard numerators are 7-day outcomes, all visible at t | — |
| Outcomes after the checkpoint | No | checkpoint events come before opens and closes at equal times; "closed before t" is strict | — |
| Close-time selection (failing PRs close later) | Not a leak; a censoring bias | 5.6% of unaudited lane PRs in the window range are still open at the checkpoint; they fail at 2.6–3.6% vs 1.0–1.4%. The start-window candidate fails at 1.53% on closed PRs vs 1.67% on all. | Counting unaudited lane PRs at open tightens 30–44% of decisions first-order, but in a full re-run moves periods over B by −0.3 to 0 points and coverage by −0.3 to −0.4 points |
| Prior g from pre-start PRs that close after the start | Yes, inherited | 8.2% of pre-start PRs; g 0.1065 vs 0.0970 | raises scores, so it is conservative |
| Full-label records | No | the controllers use HT records; full labels appear only in my oracle | — |
| Test information in the grid or the selection | No | grid from pre-start scores; selection from dev | — |
| Calibration labels learned after Dec 31 | Yes, mild | 5.45% of dev PRs closed after Dec 31; they fail at 11.8% vs 4.5% and hold 13.1% of dev failures | makes the sim harder, not easier |
| Test-quarter PRs in the calibration | No | only PRs created in the dev period | — |
| Test-quarter knowledge in the scenarios | Indirect | S1 and S2 mirror the E6 audit's findings on the test quarter | not a numeric leak; they are not blind tests |

## 5. Errors that would flatter

- **Escape denominator: correct.** Each period divides by all PRs opened in it; long-run divides by all PRs in 182 days.
- **Sentinels and escapes: correct.** Audited lane PRs (sentinel or probation) are not escapes. Unaudited ones are.
- **Periods: none dropped.** All 13 periods are full 14-day periods. Closed periods count, with zero escapes.
- **Ground truth: correct.** Expected escapes use the known p_i. Realized escapes agree on average (1.035 vs 1.039 per
  1,000 for the selected design in S0). Per period, realized escapes go over B more often (item 11).
- **Standard errors: correct.** The SE of periods over B is taken across replications, so it allows for correlation
  within a run.
- **Coverage base: flatters probation.** Audited lane PRs count as covered (item 6).
- **Lock-out metric: flatters a little.** It hides that a quarter to two-fifths of runs close at least once (item 7).
- **E6 reference: faithful, judged on a foreign target.** It reproduces E6 exactly. Against B it fails mainly because
  its own target allows about 2.4% lane failure (item 12).
- **CERT/none/off reference: faithful.** Two-thirds of its over-budget periods are start-up (section 1).
- **Oracle and set-and-forget: not in the sim, and not required.** Exploratory: the replay's hindsight oracle (full
  labels, 10% audits), run in the synthetic worlds, covers 18.0–20.2% at 2.36–2.39 per 1,000. The selected design
  reaches 61–63% of it in the sim, against 87% in the test replay. A frozen threshold is in item 5.

## 6. Simpler explanations

| Explanation | Check | Survives? |
|---|---|---|
| The lane is tiny | Coverage 11–13% of PRs, 87–100 lane PRs a day | No |
| The lane is open only in easy periods | Closed at 3–5% of checkpoints. Closures cluster after the S1 shift (open at 85–86% of checkpoints 7–8, against 93% in S0). | No. Closing after a shift is the controller working. |
| The budget is loose for this base rate | The best static lane in hindsight reaches the budget at 18–20% coverage | No. The budget binds; the bound is conservative by design. |
| It simply runs far under budget | 31–35% of B past start-up, in every scenario | Yes. This is why the scenarios do not bite. |
| The pre-registered drifts are too mild to test drift control | The lane's failure rate moves by about a quarter for one or two periods | Yes |
| Probation, not the guard, does the work | CERT/none/on is within 0.2–0.8 points | Yes |
| Re-certification is not needed (as in the replay, L-E6b-5) | A frozen threshold is over B in 21–36% of periods (20% with 180 days of history) | No, in the sim. But it helps by shrinking the start-up lane, not by tracking drift (item 5). |
| The synthetic world is easier than the real one | Lane failure 1.15–1.26% vs 1.45% and 2.01%; the replays sit in the sim's upper tail | Yes |
| Within-deployment drift would break it | Matched drift doubles periods over B, to 5.5% | Partly. It degrades but holds over a whole run. |
| The start-up transient is an artifact of the 60-day history | With 180 days, start-up overruns shrink and later ones grow | Partly |

## 7. What may and may not be claimed

May be claimed:
1. "The simulation module reproduces exactly from its seeds." Yes. All 3,077 numbers I compared matched.
2. "In synthetic streams calibrated to the Aug–Dec 2025 dev period, the selected design (CERT/product/on) was over the
   2.5 per 1,000 budget in 2.3–3.3% of 14-day periods across the four pre-registered scenarios." Yes. Add "on expected
   escapes; 3.4–4.1% on realized escapes; about half or more in the first two periods".
3. "Its long-run escapes were 0.97–1.04 per 1,000, and no replication's long-run average exceeded the budget." Yes.
4. "It covered 11.1–12.8% of PRs." Yes, with "including audited PRs; it skipped review on 8.7–10.1%".
5. "Its lane was closed at 3.4–5.3% of checkpoints." Yes. Add that 27–43% of runs closed at least once and 1.3–4.7%
   closed 3 or more times in a row.
6. "E6's per-lane controller was closed at 65% of checkpoints even in the stationary scenario, nearly always with its
   own lane PRs in the window." Yes. This supports L-E6-6.
7. "CERT/none/off was over budget in 14–17% of periods, two-thirds of them in the first two periods." Yes.
8. "Probation explains nearly all of the selected design's advantage over CERT/none/off. The product guard adds under
   one point." Yes.
9. "In the sim, re-certifying every 14 days held the budget where a threshold frozen at the start did not." Yes, as
   exploratory, with "because it shrinks the start-up lane once the lane's own audited PRs reach the window, also with
   no drift".

May not be claimed:
10. "The controller holds its budget under drift." No. The pre-registered drifts leave two-thirds of the budget unused,
    and drift of the size seen within real deployments doubles the over-budget rate.
11. "The drift guard, or the product guard, catches shifts." No. Without the guard the result is within 0.2–0.8 points,
    also under a 5× product shift.
12. "Re-certification tracks drift." No. Against a frozen threshold it gains about as much in the stationary scenario
    (+24 points of periods over B) as in S1–S3 (+19 to +34).
13. "The replay result generalises beyond one quarter." Not on the sim alone. The sim's lanes are safer than the
    replays', and the dev replay's outcome is in the sim's upper 5–9%.
14. "About 3% of periods go over budget in practice." No. That is expected escapes in an easy synthetic world. On
    realized escapes it is about 4%, and with realistic drift about 7%.
15. "12.8% of reviews are saved." No. Reviews skipped are 8.7–10.1% of PRs.
16. "The lane never locks out." No. See claim 5.
17. "The selected design beats E6 at E6's own goal." No. E6 targets a per-lane failure rate. Compare them only on B,
    and say so.
18. "ACI tracks the budget." No. In the sim the three ACI designs are over B in 68–90% of periods (long-run 3.2–3.7 per
    1,000).
19. Any number from the exploratory runs (drift, frozen threshold, 180-day history, oracle, 5× shift, realized
    escapes) as a pre-registered result.

The ledger's pre-declared readings (`EVIDENCE_LEDGER.md` section 5.1):
- "Selected design stays within budget in S1–S3 without lock-out → support beyond one quarter." The condition is met as
  measured. The support is weaker than the wording: the world is easier than the replays, and the drifts do not bite.
- "Breaks in S1 → product-level drift detection required." Not triggered. The sim also shows the product guard adds
  little.
- "Breaks in S2/S3 → probation/audit must scale." Not triggered.
- "E6 locks out even in S0 → lock-out structural (L-E6-6)." Triggered.
- L-E6b-5 ("audits and probation held the budget, not the re-certification or the guard"): the sim agrees on probation
  and the guard. On re-certification it disagrees in letter: a frozen threshold is over B in 19–31% of periods already
  in the first quarter. It agrees in spirit: re-certification helps by shrinking the start-up lane, so "it tracks
  drift" stays unsupported.
- L-E6b-15 can move from NOT-MEASURED to VERIFIED-WITH-ISSUES (this audit), with the lists above.

## Reproduction (scratch, read-only on the repository)

The verifier's scratch folder (not retained in the repository) contained:

| Script | What it does |
|---|---|
| `r0_data.py` | data span; per-deployment failure counts against the fitted beta-binomial |
| `r1_rerun.py` | the module's own functions and seeds, 234 replications: E6, CERT/none/off, CERT/product/on, CERT/none/on, CERT/product/off, CERT/none/off at pi = 20%, and S1 with product 0 at 5× (first 100 replications); per-replication diagnostics (log `r1.log`) |
| `c1_compare.py` | number-by-number comparison with the JSON |
| `c2_diag.py` | start-up split, paired differences, closures, E6 against its own target, cold start, close-time censoring, predictive check against the replays (output `c2_out.txt`) |
| `r2_indep.py` | independent CERT decision; first-order leak and deviation checks; prior look-ahead; 180-day vs 60-day history; hindsight oracle in the synthetic worlds |
| `r3_calib.py`, `r3b_halves.py` | calibration look-ahead; open PRs; time-ordered vs random halves in the real dev data; real eligible share by period |
| `r4b_regime.py` | exploratory within-deployment drift (regime switches), matched to the real halves ratio |
| `r4_drift.py` | a first drift model (capped log-normal walk), discarded: the cap lowers mean risk to 3.3% |
| `ac_var.py`, `r5b_variants.py` | scratch copy of the controller with switchable variants (defaults reproduce the module, checked 8 of 8); frozen threshold; guard as registered; lane PRs counted at open |
| `ac_frozen.py`, `r5_frozen.py` | an earlier version of the frozen-threshold check, superseded by `r5b_variants.py`, not run |
| `r6_rest.py` | the five remaining not-selected designs |
| `r7_frozen180.py` | frozen threshold with 180 days of history; predictive check under drift; implied steady-state volume |
| `t1_tables.py`, `t2_realized.py` | exact values for the tables; predictive check on realized escapes |
