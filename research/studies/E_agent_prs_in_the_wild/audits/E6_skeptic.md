# E6 skeptic audit: the live fast-lane controller replay (`certified_autonomy.py`)

Scope: `certified_autonomy.py`, `results/certified_autonomy.json`, and the E6 section of `research/RESULTS.md`
(plus the short-version and thesis lines that cite E6). The RESULTS.md text is as of 2026-12-09 22:15 UTC; another
agent was editing the file concurrently, and every E6 sentence judged here was still present at that time. Data:
`data/cache/E/e4_features.parquet` (md5 6858d228..., unchanged during the audit). Read-only. No repository file was
edited except this one. Scratch scripts are listed at the end.

## Verdict

- **The numbers are right.** Every entry of `certified_autonomy.json` reproduces exactly from the current module: v0,
  all 18 dev candidates and all 33 test entries. I found no information leak that matters.
- **The set-and-forget result holds.** A lane certified once and left blind drifts over target in Feb/Mar 2026. It
  survives the end-of-data truncation, an independent-reviewer relabelling and dropping the agent product that drifted
  most.
- **The headline about the live controller does not hold.** "Re-certified every two weeks with 10% audits, it held
  2.35%" and "closed when its audited evidence weakened, in the months the static lane broke" do not describe what the
  controller did.
  - Under this design the controller never re-certifies a lane with audit data, in dev or in test.
  - It certifies once from fully labelled pre-start history. It shuts at the first checkpoint whose window contains its
    own (90% unaudited) lane PRs, and stays shut while those PRs remain in the 70-day lookback.
  - At the closing checkpoint (Jan 29) the audited evidence showed **0 failures**. The window ended on Jan 15, so it
    could not see the deterioration that started on Jan 29.
  - Started 2, 4 or 6 weeks later, the same frozen controller breaks its target: lanes run at 2.67%, 2.82% and 2.58%
    against 2.5%.
  - "Drift, not sampling noise, is the binding constraint" is half right. Drift explains why certified lanes miss in
    dev. But the coverage of the controller as deployed was limited by the sampling width of the audit stratum.

## 1. Recomputed numbers (c)

All values come from running the module's own `simulate` / `evaluate` / `oracle` (scripts c1, c6).

| Quantity | RESULTS.md / JSON | Recomputed | Match |
|---|---|---|---|
| Live controller, deployment record, tau 2.5%, pi 10%: coverage | 6.4% | 6.44% | yes |
| same: realized lane failure per PR | 2.35% | 2.35% (12,148 lane PRs, all in January) | yes |
| same: months over target | 0 of 3 | 0. The lane was open only in January (Feb and Mar coverage 0) | yes, but "0 of 1 open month" |
| same: escapes per 1,000 PRs / reviews skipped | 1.4 / 5.8% | 1.40 / 5.79% | yes |
| "fast-tracked 30% of January's PRs at 2.35%" | 30% | 29.68% at 2.35% | yes |
| Set-and-forget: coverage / realized | 36.3% / 3.37% | 36.28% / 3.37% | yes |
| Set-and-forget: Feb / Mar | 3.4% / 3.7% | 3.42% / 3.74% | yes |
| Set-and-forget: periods over target / escapes per 1,000 | 5 of 7 / 12.2 | 5 of 7 / 12.23 | yes |
| Product record, tau 2.5%: coverage / realized | 0.2% / 3.12% | 0.20% / 3.12% (385 PRs, 12 failures) | yes |
| Oracle (hindsight) | 29.9% at 2.50% | 29.85% at 2.50% | yes |
| Controller at tau 2% / 3% | 1.9% / 2.5% | 1.92% / 2.54% | yes |
| Set-and-forget at tau 2% / 3% | 2.5% / 3.5% | 2.46% / 3.47% | yes |
| Dev periods over target | 72 of 94 | 72 of 94, summed over **all 18** dev designs | yes, but see §5 |
| Dev pick | f_fb, lag 14, nmin 500 | the only one of 18 designs at or below 2.5%: 2.42% | yes |
| v0 | 3.35% | 3.35% | yes |
| Close delay, failing vs clean-with-feedback | 1.2 vs 0.4 days | 1.24 vs 0.36 days | yes |
| Test PRs / base failure rate | 188,704 / 4.8% | 188,704 / 4.83% | yes |
| "5% audit keeps 95% of the savings" | 95% | 6.09 / 6.42 = 94.9% | yes |

My instrumented copy of `simulate` (`sim2.py`) reproduces `inlane`, `sentinel` and `timeline` exactly on four
configurations (c2). The diagnostics below are therefore diagnostics of the module itself.

## 2. Code audit (a)

**Leaks: none that matter.**
- Non-sentinel fast-lane labels are never used.
  - The bound uses `x_b = fail[s]` with `s = b & sentinel` (L113–114).
  - Records give lane PRs weight 0 unless they are sentinels (L154–157).
- Not-yet-closed PRs are excluded from the window by `closed < t` (L106).
- The threshold grid uses only the risk scores of pre-start eligible PRs (L132–134; 60 quantiles collapse to 48 unique
  values). It contains no evaluation-period information.
- Four small look-aheads, all immaterial:
  1. **Global priors (L88).** `g_m`, `g_ffb` and `g_fpr` average over PRs *created* before start. That includes the
     labels of 5,716 of 143,702 pre-start PRs (4.0%) that closed after start. `g_ffb` is 0.1038 with them and 0.0989
     without. Through the A=2 pseudo-counts this shifts the risk score of any eligible PR (`obs_fb` >= 5) by at most
     0.0014.
  2. **Close times of unaudited lane PRs (L106).** `closed < t` uses the historical, review-driven close time of
     unaudited lane PRs, and those times enter `N_b`. At the five test checkpoints, 35–339 unaudited lane PRs are
     dropped as "not yet closed". They fail at 6.5–20%, against 2.2–2.3% for the ones kept. This only changes the
     stratum weight, and slightly in the permissive direction. The bound failed anyway.
  3. **Labels treated as final at close.** In the concurrent `fail_items.parquet`, 3.9% of failure-flagged PRs got their
     first failure item after close: 1.0% more than a day after, 0.4% more than 14 days after.
  4. **Two rows with `closed_t < created_t`** (rows 96416 and 96423, Nov 2 2025). Neither is in any test lane.

**Event ordering is correct.**
- `lexsort((ev_i, ev_k, ev_t))` with k = -1 (checkpoint), 0 (open), 1 (close) puts a checkpoint first, then opens,
  then closes at equal timestamps (L93–97).
- A PR opened at the checkpoint second gets the new theta.
- A PR closed at that second is neither in the window (`closed < t`) nor yet in the records.
- Open-before-close matches `prior_counts` in track_record.py ("closed strictly before opened", `side="left"`).

**The Horvitz-Thompson weighting is correct as HT** (L157: weight 1/pi on audited outcomes). Because the risk score
is a ratio of HT counts, one audited failure with feedback adds 10 failures and 10 feedback PRs, so records are jumpy.
This is by design, not a bug.

**The stratified Clopper-Pearson bound is valid** (L120–122).
- Each stratum gets an exact upper bound at delta/2, and the bounds are combined by stratum size. The union bound gives
  95% coverage for the size-weighted rate.
- `N_b > 0` with `n_b = 0` gives `U_b = 1` (conservative).
- Bernoulli(pi) sentinels form a simple random sample of the stratum given `n_b`, so the binomial CP is conservative
  against the hypergeometric.

**The fixed-sequence test is implemented as described** (L110–126). Two details matter:
1. `nmin` is checked on `tot = n_a + N_b` (L115–116), which counts unaudited lane PRs. The first candidate can therefore
   be mostly unlabelled. At Jan 29: tot 602, 349 labelled PRs, of which 33 are audits.
2. The sequence starts at the smallest, least-informed candidate and stops at the first failure. The rule therefore
   picks "the last pass before the first failure", not "the largest theta whose bound is at or below tau", which is
   what the docstring (L20–21) and RESULTS say. At Jan 29 these differ: the first candidate failed and 20 larger ones
   passed (§3).

**Evaluation (L187).** `months_over_target` counts only months with an open lane, so the controller's "0 of 3" is
"0 of 1". Periods with fewer than 50 lane PRs are dropped (L196).

**The oracle (L204–222) is not blind.** It uses full-label `dep_*` records and test labels. As a hindsight bound it is
labelled correctly. But "a fifth of the hindsight coverage" folds together blindness, certification cost and drift.

## 3. The live controller's test result is a lock-out, not a detection

**Jan 29 checkpoint**, tau 2.5%, pi 10% (c16). The window holds PRs opened Nov 20 – Jan 15 and closed before Jan 29.
Stratum a is fully observed. Stratum b holds lane PRs, of which only the audited ones are labelled.

| Candidate theta | tot | n_a / failures | N_b / audited / audited failures | ucb | Outcome |
|---|---|---|---|---|---|
| 0.0040 (first) | 602 | 316 / 3 | 286 / 33 / **0** | 6.47% | fail: lane closes |
| 0.0059 | 1,400 | 821 / 9 | 579 / 66 / 0 | 3.46% | (not reached) fail |
| 0.0077 | 2,395 | 1,344 / 16 | 1,051 / 111 / 0 | 2.52% | (not reached) fail |
| 0.0094 … 0.0464 (20 candidates) | 2,901 – 14,086 | | 116–426 audits / 0–4 failures | 2.15–2.44% | (not reached) **pass** |
| 0.0649 (the January theta) | 15,552 | 10,557 / 245 | 4,995 / 485 / 6 | 2.64% | (not reached) fail |

- The lane closed because three tiny candidates had zero audited failures but too few audits to bound below 2.5%. The
  fixed-sequence test never reached the 20 larger candidates that passed.
- With the 14-day lag, the window ended on Jan 15. The set-and-forget lane ran at 2.30% and 2.47% in the two periods
  before Jan 29 and at 3.31% from Jan 29. **Nothing in the evidence available on Jan 29 reflected the drift.**
- At every later checkpoint the first candidate fails the same way: 556–847 lane PRs, 63–97 audits, 2 audited failures,
  `U_b` 7.3–11.0%, ucb 4.5–6.2%. The lane PRs from Jan 1–29 stay in the 70-day lookback until April, so the lane was
  locked out for the rest of the test.

**Counterfactuals on the test period** (diagnostics of the mechanism, not new designs; c3, c11).

| Variant | Lane state by checkpoint | Next-period realized | Feb lane |
|---|---|---|---|
| As run (pi 10%) | OO..... | — | closed |
| pi = 100% (every lane PR reviewed) | OOO.... (theta 0.0464 at Jan 29) | Jan 29 period **2.71%** (n=6,319) | **2.88%** |
| Window lane stratum fully labelled | OOO.... (theta 0.0649) | Jan 29 period **3.15%** (n=8,075) | **3.34%** |
| Records see every label (window unchanged) | OO..... | — | closed |
| pi = 30% or 50% | OO..... | — | closed |

With better information the controller stays open into the drift and breaks its target in February. It "held" its
target only because its bound was too wide to re-certify.

**Start-date sweep:** the same frozen design, history imported before each start (c5, c11).

| Start | Pattern | Coverage | Lane failure per PR | Periods over 2.5% | Months over |
|---|---|---|---|---|---|
| Jan 1 (reported) | OO..... | 6.4% | 2.35% | 0/2 | 0 |
| Jan 15 | OO.... | 8.2% | **2.67%** | 1/2 (3.07%) | 1 |
| Jan 29 | OO... | 12.2% | **2.82%** | 2/2 (2.99%, 2.70%) | 1 |
| Feb 12 | O... | 8.4% | **2.58%** | 1/1 | 1 |

- At tau 2%, starting Jan 1, the controller already broke its target in 1 of 2 open periods: Jan 15–29 ran at 2.87%
  (2.94% and 2.71% at pi 5% and 20%). The month-level summary hides this.
- In every run, it shuts at the first checkpoint whose window contains its own lane PRs.
- The Feb 12 start is the exception. It shut on Feb 26 on fully observed evidence (ucb 3.71% with `N_b`=0), which is a
  genuine data-driven closure.

**Steady state cannot be certified at pi = 10% under this bound.** Suppose the window holds `N_b` lane PRs at a true
rate p and 10% are audited. The probability that the stratum's 97.5% CP bound comes in at or below 2.5% is (c10):

| p | N_b = 3,000 | N_b = 10,000 | N_b = 30,000 |
|---|---|---|---|
| 1.5% | 0.17 | 0.57 | 0.98 |
| 2.0% | 0.06 | 0.15 | 0.43 |
| 2.35% (January's realized) | 0.03 | 0.04 | 0.07 |

A lane running near target can be certified once from history and then essentially never again.

**The same holds in dev.**
- For the six nmin-500 designs with the `mix` or `f_fb` score, the lane opened at **0 of the 28** checkpoints whose
  window contained its own lane PRs. The selected design opened at 2 of 11 dev checkpoints, both times with no audited
  lane PR in the window.
- Re-certification on audit data did happen in other families: 52 of the 94 dev open decisions, all with nmin 2000 or
  the `f_pr` score. So the lock-out is a property of the design the dev rule chose.

## 4. Dev/test protocol (b)

- **As coded, the protocol was followed.** Dev runs Aug 1 – Dec 31 2025 (L243–246) and the rule is at L252–253. The
  frozen design is passed unchanged to every test run (L267, L273). The current code reproduces the JSON exactly. The
  module's mtime (21:28:37) is later than the JSON's (21:27:58), but nothing differs.
- **The selection is noise-level and rewards abstention.**
  - Only 1 of 18 designs passed: 108/4,464 = 2.42%, exact 95% CI 1.99–2.91%. The runners-up (2.59%, 2.67%, 2.87%) sit
    inside that interval.
  - Its dev pass averages an over-target Aug 1–15 period (2.66%, n=3,954) with a 510-PR holiday period, Dec 19–31, at
    0.59%. It broke the target in 1 of its 2 open dev periods.
  - The rule has no coverage floor and no per-period criterion. It picked the design that opens least.
- **The test quarter was not untouched when the design space was set.** v0 (L235–239) was evaluated on Oct 2025 – Mar
  2026, which contains all of Jan–Mar 2026, before the split. Its failure motivated the lag grid. WINDOW, STEP, K_MIN,
  DELTA and the grid were never varied on dev.
- "Frozen and run once" cannot be confirmed from the artifacts. Per instructions I did not run git.

## 5. "Drift, not sampling noise, is the binding constraint" and the 72 of 94

- **72/94 is summed over all 18 dev designs.** That includes the selected one (1/2), not only "the more permissive
  designs".
- **It is pseudo-replicated.** There are only 11 calendar periods; each counts up to 15 times.
  - 66 of the 72 fall in Aug 1 – Oct 24 (78 design-periods). Over those weeks the population base failure rate rose
    from 4.10% to 6.20% per PR.
  - Nov 7 – Dec 19 has 6 of 16.
- **The misses are not sampling noise in the bound.**
  - If every period's true rate equalled its window point estimate (all labels), about 10.5 of 94 periods would exceed
    tau. If it equalled its ucb, about 32.8 would. Observed: 72.
  - 56 of 94 periods exceed ucb + 1.96 se. Median realized/ucb is 1.33.
- **Right-censoring is a small part.** The mean gap between realized and the censored window estimate is 1.36pp.
  Censoring accounts for 0.19pp of it (14%).
- **Full labels do not fix it** (I reproduced this; it is not in the committed code or JSON). Records that see every
  label give 68/96 periods over. Records and window both fully labelled give 99/149.
- **About a third is a population-wide swing, not "deployments drift".** Rescaling each period's realized rate by the
  base-rate change between window and period cuts 72 to 46.
- **"Binding constraint" is wrong for the test controller.** What limited its coverage was the width of the audit
  stratum's bound (§3). The supported statement is narrower: certified lanes miss their target mainly because the
  stream is non-stationary.
- **"A longer lag makes it worse" is weak.**
  - On lane failure rate, lag 28 vs 14 is worse in 5 of 6 score × nmin pairs; for `mix`/500 it is better (2.59% vs
    3.03%).
  - On the share of periods over target, 3 pairs are worse, 2 better and 1 the same.

## 6. Simpler explanations, checked

- **"The bound is too wide early on": yes.** This is what produced the test result (§3).
- **March truncation at the dataset end: no.**
  - The last PR opened on Mar 31 23:58 and the last close is Apr 7. Within 7 days, 89.9% of January PRs, 90.0% of
    February's and 94.7% of March's closed, because slow March PRs are missing from the data.
  - Failing PRs close later: P(close > 14 days) is 15.7% for failing PRs and 8.8% for clean PRs with feedback. So
    truncation biases March failure rates *down*.
  - With censoring equalized (PRs closed within 7 days only), the set-and-forget lane still goes 2.07% → 2.75% → 3.48%.
- **Bias in the window: small.** Censoring is 14% of the dev gap (§5).
- **What actually broke set-and-forget.** Three things, each measured:
  1. **Blindness.** With the same fixed theta but records that see every label, the lane runs 2.18% / 2.50% / 2.67%
     (vs 2.41% / 3.42% / 3.74%).
  2. **Late entrants.** Deployments that joined the lane after Jan 14 run at 4.03% (Feb) and 4.02% (Mar), against
     2.61% and 3.02% for incumbents. By March they are 72% of lane PRs.
  3. **One product shifted.** OpenAI_Codex's base rate went 1.57% → 5.93% → 7.47%. Its lane PRs went 2.57% → 8.28% →
     6.77%, which is 24% (Feb) and 17.5% (Mar) of lane failures. Without Codex the lane still runs 2.89% (Feb) and
     3.41% (Mar).
- **Label authorship.** This check uses the concurrent, unreviewed `clean_label.py` output, with `fail_third` meaning a
  failure reported by a human who is neither the PR's own account nor addressing the agent.
  - The set-and-forget lane still drifts: 1.51 / 1.85 / 2.22% at tau 1.5%, and 1.82 / 2.42 / 2.46% at tau 2%.
  - The controller shows the same open-then-shut pattern (OO..... at tau 2%).
  - Codex's base rate still triples (0.82% → 2.44%).
  - The drift is not a labelling artifact.

## 7. Alternative designs, DEV only (Aug–Dec 2025, tau 2.5%, pi 10%; c8, c12)

**A. Shorter trailing window** (full 18-design grid, same selection rule).

| Window | Periods over tau | Designs passing | Frozen design (f_fb/14/500) |
|---|---|---|---|
| 56 d (as run) | 72/94 (77%) | 1 | 4.5% coverage, 2.42%, 1/2 periods over |
| 28 d | 68/87 (78%) | 1 (f_fb/28/500: 1.7%, 2.07%) | 0.65% coverage, 2.98%, 2/2 over |
| 14 d | 63/85 (74%) | 0 | 13.7% coverage, 2.76%, 3/5 over |

Faster adaptation does not fix calibration. This supports "drift binds" for target misses.

**B. Control escapes per 1,000 PRs instead of the per-lane rate.** Bound = (1 - pi) × size-weighted stratum UCB of lane
failures / all window PRs. Same score, lag and nmin.

| Budget | Coverage | Lane failure per PR | Escapes / 1,000 | Open checkpoints | Periods over budget | Months over budget |
|---|---|---|---|---|---|---|
| 1.0 / 1,000 | 2.0% | 2.61% | 0.49 | 4 of 11 | 3/11 | 1/5 (Aug 1.54) |
| 2.5 / 1,000 | 10.6% | 1.81% | 1.73 | 9 of 11 | 4/11 | 1/5 (Aug 4.77) |
| Frozen per-lane design, for reference | 4.5% | 2.42% | 0.96 | 2 of 11 | Aug 1–15 at 10.6 / 1,000 | Aug 5.04 |

- **No lock-out.** Small candidates have small absolute risk, so the fixed sequence no longer stalls on its first
  candidate.
- **The lane runs continuously.** At budget 2.5/1,000 it was open 9 of 11 checkpoints, with 2.3× the coverage at a
  lower per-PR failure rate.
- **Drift misses remain.** 4 of 11 periods and August are over budget.
- **No coverage gain at matched escapes.** Against the frozen design's realized 0.96/1,000, budget 1.0 gives less
  coverage (2.0% vs 4.5%), though its worst month is much better (1.54 vs 5.04 per 1,000).
- **"A fifth of hindsight" depends on the design.** It belongs to the per-lane target plus this ordering. It is not a
  general price of certification.

## 8. Sentence-by-sentence: RESULTS.md E6

| Sentence | Judgement |
|---|---|
| Onboarding / admission / sentinel audits / HT weighting | Supported (code matches). |
| "Re-certification every 14 days … keeps the largest lane whose bound is at most tau" | Partly. The code keeps the last pass before the first failure (§2). At Jan 29 this closed the lane while 20 larger candidates passed. |
| Protocol: chosen on Aug–Dec by a rule fixed in advance, frozen, run once on Jan–Mar (188,704 PRs; 4.8%) | Numbers and code are supported. "Fixed in advance" and "run once" cannot be verified. v0 had already been run on a period containing the test quarter. The pick is 1 of 18 at 2.42% (CI 1.99–2.91%). |
| Table rows | Numbers reproduce. The controller's "0 of 3" months should be "0 of 1 open month". At tau 2% it broke 1 of 2 open periods. |
| "A lane that is not re-checked drifts out of its target … as the eligible pool changed" | **Supported** on the facts. Mechanism: mostly the blind lane plus late entrants, with one product shifting. A fixed theta with full-label records stays at 2.50% in Feb. |
| "At targets of 2% and 3% it also broke (2.5% and 3.5%)" | Supported (2.46%, 3.47%). |
| "The live controller held its target in every test month, at every target and audit rate" | True at month level for the Jan 1 start only. At tau 2% the Jan 15–29 period ran at 2.87%. With start dates of Jan 15, Jan 29 or Feb 12 it breaks the 2.5% target. **Not supported as a property of the controller.** |
| "fast-tracked 30% of January's PRs at 2.35%" | Supported (29.7%). |
| "Then its audited evidence weakened, and it closed on Jan 29 … Those are the two months in which the set-and-forget lane broke its target" | **Not supported.** Audited evidence at closure: 0 failures in 33, 66 and 111 audits. The window ended Jan 15, before the drift. Closure happens at the third checkpoint whatever the start date, and with full information it would have stayed open and broken the target. The timing match is a coincidence of the Jan 1 start. |
| "6.4% … 5.8% of reviews skipped … against 30% for the best lane in hindsight" | Numbers supported. The comparison mixes in blindness (the oracle has full records). |
| "Audit rate barely matters here … A 5% audit keeps 95% of the savings" | True numerically. But the reason is that no audit rate up to 50% lets this design re-certify, not that cheap audits suffice. |
| "Only the deployment record can be certified at all … product-record lanes almost never cleared … broke the target in the month they opened" | "Almost never" is supported (0–2.2% coverage). "Broke" rests on 12 failures in 385 PRs (exact 95% CI 1.62–5.38%). The short version's "only the deployment record could be certified at all" is wrong: the product record was certified at tau 2.5% (Mar 26) and 3% (Feb 26, Mar 12). The deployment record itself was certified only from pre-lane history. |
| "Drift, not sampling noise, is the binding constraint … 72 of 94" | Partly. Lane misses are not bound noise (expected ~10.5, observed 72). But the count is all 18 designs, pseudo-replicated over 11 calendar periods, and a third is the population base-rate swing. For the deployed controller, sampling width is what bound coverage. |
| "giving the records every label does not fix it" | Supported (68/96), but not produced by the committed code or JSON. |
| "a longer lag makes it worse" | Weak and mixed (§5). |
| "Failing PRs do close later, which is why the selected design uses a 14-day lag" | First clause supported (1.24 vs 0.36 days). Second is post hoc: lag 14 won because f_fb/14/500 was the only design at or below 2.5% (2.42%). |
| v0 "broke its target (3.35%) … The cause was right-censoring" | 3.35% is supported. **The cause is not shown.** Censoring is 14% of the dev gap. Adding a 14-day lag to the v0 design leaves dev at 3.09% (from 3.26%). On v0's own period, lag 14 gives 2.55% and lag 28 gives 3.23%. It also contradicts the previous bullet. |
| Limits: "evidence … rests on those two periods and on the months it correctly stayed shut" | "Correctly" is unsupported: it stayed shut for a structural reason. The two open periods used no audit data. |
| Implication: "re-certified continuously against random audits … cut safe autonomy to about a fifth" | Not supported. There was no re-certification against audits, and the fifth depends on the design (§7B). |

## 9. Suggested corrections (for the RESULTS integrity pass)

1. Replace "re-certified every two weeks with 10% audits, it held 2.35%" and the "audited evidence weakened … closed" sentence with the mechanism:
   - The controller certified the lane twice from fully labelled history.
   - It shut the first time its own mostly-unaudited lane PRs entered the window (0 audited failures in that
     candidate).
   - It could not re-certify, because a 10%-audited lane near 2.5% cannot pass a 97.5% CP bound.
   - Its clean record in Feb/Mar reflects being shut, not detecting drift.
   - Report the start-date sweep.
2. State target compliance at the controller's own decision unit (two-week periods), and report "months with a lane open".
3. Reword "drift, not sampling noise": say that lane misses in dev come from non-stationarity (state the count as 11
   calendar periods, in 8 of which most open designs were over target), and that the deployed controller's coverage is
   limited by audit-stratum sampling width.
4. Drop or qualify "the cause was right-censoring" for v0.
5. Disclose that v0 touched the test quarter. Disclose the dev pick's margin (2.42%, CI 1.99–2.91%) and that it was
   open 2 of 11 dev checkpoints.
6. Fix the short-version claim "only the deployment record could be certified at all".
7. Design fixes, to be selected on dev only:
   - count nmin on labelled PRs (n_a + n_b), not on tot;
   - order or Bonferroni-split the candidates so that an under-powered first candidate cannot close the lane;
   - consider an escapes-per-1,000 target, which removes the lock-out on dev (§7B);
   - use the contemporaneous base rate of reviewed PRs as a drift covariate.

## Reproduction (scratch, read-only)

The verifier's scratch folder (not retained in the repository) contained:

| Script | What it does |
|---|---|
| `common.py` | imports the module; no repo writes |
| `sim2.py` | faithful instrumented copy of `simulate` |
| `c1_recompute.py` | key test numbers |
| `c2_faithful.py` | checks the copy against the module |
| `c3_closure.py` | bound decomposition and counterfactuals |
| `c4_dev.py` | 18-design dev grid and the 72/94 |
| `c5_lockout.py` | start-date sweep |
| `c6_full_replication.py` | every JSON entry |
| `c7_dev_diag.py` | audits used, censoring decomposition, full-label variants |
| `c8_alt_dev.py`, `c12_per1000.py` | alternative designs on dev |
| `c9_static.py` | set-and-forget mechanism and truncation |
| `c10_misc.py` | Jan 29 grid, certifiability, leaks |
| `c11_more.py` | v0 lag, start dates at tau 2%, base-rate scaling |
| `c13_labels.py`, `c14_labels_tau.py` | independent-reviewer labels |
| `c15_label_timing.py` | label timing |
| `c16_jan29_all.py` | every Jan 29 candidate |
| `c17_codex.py` | Codex share |
