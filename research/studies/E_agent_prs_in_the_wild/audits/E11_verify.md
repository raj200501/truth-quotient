# E11 independent verification

Verifier's check of `signal_lanes.py` and `results/signal_lanes.json` against `E11_PREREG.md` (with Amendment 1).
Written on 2026-12-10. Everything in E11 is exploratory: both periods were analysed in earlier studies.

## Verdict

The builder's numbers reproduce. Before reading `signal_lanes.py` I wrote my own human feedback time, pre-feedback
diff, S1, S2, S3, S5, S6, R-ALL and greedy allocation. On the builder's signals my simulator matches every
per-organisation value (582 of 582 primary-draw values; 3,492 of 3,492 50-draw summaries) and every headline number.
My own signals agree PR by PR on S3 for all 332,406 PRs, and on the pre-feedback diff for 99.4% of PRs. With them no
verdict moves: H1 fails, H2 holds, H3 fails, H4 fails. No lane leaks a label. Three cautions apply. The primary label
counts the PR's own account, but the feedback time does not. On test, 44% of failing focal PRs had an own-account
failure report before the "pre-feedback" cut. Stratum membership depends on when humans happened to review. And the
signals' loss against S0 is about the loss from a random split of the same shape.

## Recomputed vs claimed

Label `fail`, B = 2.5, focal organisations, medians over seeds 1–50 unless stated. "Builder signals" means my
simulator run on `data/cache/E/e11_signals.parquet`. "My signals" means my own stage 1 (`v_sig.py`).

| Quantity | Claimed | Recomputed | Match |
|---|---|---|---|
| md5 of `signal_lanes.py`, `E11_PREREG.md`, `randomized_lanes.json` | 1b3b433b…, 46c9beee…, 6ac23884… | same (files on disk) | yes |
| Human feedback items: review / comment / inline | 200,042 / 157,337 / 87,983 | 200,042 / 157,337 / 88,334 (I also map inline comments by review id) | yes, inline +351 |
| Feedback-item presence = `clean_labels.fb_other` | 1.0 | 1.0 | yes |
| Consecutive timestamped timeline events in order | 99.996% | 99.996% | yes |
| PRs whose `reviewed` events map to reviews by count | 79.0% | 79.0% | yes |
| PRs with an earlier (conservative) feedback position | 18,438 | 18,633 (my fallback rule is cruder; see deviation 5) | close |
| Share of closed PRs with a pre-feedback commit row | 92.7% | 92.4% | close |
| Pre-feedback lines, quartiles | 20, 85, 341 | 19, 85, 341 | close |
| Pre-feedback diff differs from all-commit diff: PRs with any commit row; those with feedback | 17.7%; 45.9% | 17.8%; 46.2% | close |
| S3 (Amendment 1) shares, all closed PRs: silent / flagged / not reviewed | 11.30 / 4.68 / 84.03% | identical for every PR (332,406 of 332,406); E9-plain S3 also identical | yes |
| Pre-feedback lines and file kind, PR by PR | – | identical for 330,292 of 332,406 PRs (99.36%) | – |
| Hand check of 30 random PRs (20 with feedback, 10 without) against raw timeline, review, comment, file and commit rows | – | builder = mine on all 30; 28 summed by hand line by line, 2 large PRs checked for the commit set only | yes |
| Per-organisation primary draw (n_lane, escapes, N), S0 S1 S2 S3 S5 S6, 97 organisations | – | builder signals 582 / 582; my signals 552 / 582 (the 30 differences are all S1, S2 or S6) | yes |
| Per-organisation 50-draw summaries (coverage median, p05, p95; escapes median, p95; share significant) | – | 3,492 / 3,492 with the builder's stratum order (3,490 with mine; two S6 percentiles differ by tie order) | yes |
| My S0, seed 1, vs `randomized_lanes.json` R-ALL, 97 organisations | 968 checks, 0 mismatches | 97 / 97 organisations, 0 mismatches | yes |
| Best signal on dev (S1, S2, S3, S4, S5) | S3: 19.84% (S5 19.73%, S2 19.54%, S1 19.18%, S4 18.76%) | same; my signals also pick S3 | yes |
| H1 gain of S3 over S0 (median per-draw ratio): dev; test | +0.1%; −6.9% | +0.13%; −6.93% | yes |
| H2: focal orgs significantly over B; pooled escapes, S1–S6 | ≤ 3.1% (1 of 32, S5 test); 0.90–1.56 | same | yes |
| H3: S6 vs max(S1, S3): dev; test | −2.3%; −20.3% | −2.27%; −20.26% | yes |
| H4 (test): organisations; S3 vs S0 | 7; 5.03% vs 6.43% | same 7 with my signals; 5.03% vs 6.43% | yes |
| Coverage / escapes table (S0, S1, S2, S3, S5, S6; both periods) | as in summary | every cell equal on builder signals; with my signals within 0.15pp coverage and 0.07 escapes per 1,000 | yes |
| Seed-1 count over all organisations (11,097 simulated on test) | S0 2, S1 1, S2 0, S3 2, S5 2, S6 1 (dev: S0 1, rest 0) | same | yes |
| S4 coverage / escapes (builder's `s4_sim`, not independent) | 18.76% / 0.94 dev; 3.56% / 1.09 test | same | yes |
| Budget dial, S0 and S3, B 5 / 10 / 25 | e.g. test S0 12.0% / 19.0% / 28.6% | all 24 cells equal | yes |
| fail_other, test: S0, S3, S6 coverage | 10.8%, 10.2%, 7.7% | 10.78%, 10.21%, 7.70% | yes |
| Stratum anatomy: test docs-only, config-only, Devin; dev Codex, tests-only | 1.5% (8% of PRs), 2.8%, 1.6%; 0.02% (31%), 1.3% | same | yes |

Organisations run and inspected one by one: test github, openclaw, microsoft (largest), vm0-ai, gastownhall (high base
rates), nodetool-ai and lobehub (seed-1 cases), nearai and Yeachan-Heo; dev all 4 focal (mochilang, github,
microsoft, dotnet) plus Azure, oven-sh, SciML and mlflow. Dev has only 4 focal organisations, so 8 focal per period is
impossible there. I also ran every tabulated organisation on 50 draws and every active organisation on seed 1.

## Deviations, ranked

Ranked by how much each changes what may be claimed. None changes a verdict.

1. **The primary label and the feedback time disagree on the PR's own account (pre-registration, not the builder).**
   The label `fail` counts failure reports by the PR's own account. The feedback time excludes that account.
   - On test, 1,286 of 2,946 failing focal PRs (43.7%) have an own-account failure report before the cut T.
     35.6% have no other human item at all, so their "pre-feedback" diff and AI-review window run to close.
   - On dev it is 0.1%.
   - For these PRs the signals see commits and AI reviews made after the failure was reported.
   - `fail_other` has no such overlap. It gives the same pattern: S3 −5.3%, S6 −28.6% against S0 on test.
     So the null does not depend on this.
2. **Stratum membership depends on when humans reviewed (pre-registration).** S1, S2 and S3 are cut at each PR's
   historical feedback time. A PR that drew a comment in minute 5 is "not AI-reviewed". The same PR unreviewed would
   be "AI-silent". A deployment must decide at a fixed moment, so these strata cannot be computed as defined.
   - Dev's two "low-risk" strata are label artefacts. Tests-only (18% of dev focal PRs, 1.3% failing) has feedback on
     only 7.9% of its PRs. Codex (31%, 0.02% failing) is all mochilang, whose 4,190 PRs had no human feedback at all.
     They take 41% and 77% of their signals' dev lanes, but add nothing, because mochilang is at the 0.5 cap under S0.
   - On test the AI-reviewed strata are not enriched with unreviewed PRs: silent 48.7%, flagged 44.2% and not
     reviewed 40.9% have feedback. S1's "no commit row" has 63% (fail 11.2%). It gets almost no lane.
3. **Signals' "loss" equals the cost of splitting.** Not a deviation, but it changes the reading of H1 and H3 (see
   Simpler explanations). A random 3-way split loses 24.6% of S0's coverage on test. A random split with S3's shares
   loses 5.2%, against 6.9% for S3.
4. **The Poisson test is weak (carried over from E10).** Realized over-B focal organisations on test (median over
   draws; seed 1; over in expectation): S0 6; 11; 2. S3 6; 10; 2. S5 6; 10; 3. S2 3; 2; 1. S1 2; 2; 0. S6 2; 1; 0.
   "At most 3.1% significantly over B" is true. "Within B" is not.
5. **The feedback position is ambiguous in about 0.6% of PRs.** My independent rule treated every untimed event after
   the last timestamp before T as post-feedback when reviews could not be mapped. It also mapped inline comments by
   review id. The builder moves only to the first unmapped `reviewed` event in that gap.
   - The results differ on 2,114 PRs. In the example I traced (PR 4090179977), the builder's rule is the more exact
     one: the first `reviewed` event bounds the human review.
   - Aggregates move by at most 0.15pp of coverage.
6. **"Pre-feedback lines" is not diff size (pre-registered literally).** Each file counts the churn of its last
   pre-feedback commit, not its cumulative change. PR 3959146654 changed 221 lines in its first commit and registers
   as 34.
   - For 34.7% of PRs with pre-feedback rows, the sum of churn over pre-feedback commits differs from this.
   - Using summed churn moves 8.9% of PRs to another S1 stratum. S1 coverage becomes 5.49% vs 5.28% (test) and
     19.1% vs 19.3% (dev). H1 still fails.
7. **S4's prior uses labels not yet visible (inherited from E6b's code).** The prior g uses every pre-start PR,
   including 5,716 (test) that close after the start. Scrambling their labels changes 881–1,581 of about 1,850
   test S4 lane assignments, because new deployments tie at g.
   - With g from PRs closed before the start, S4 coverage is 3.55% vs 3.56% (test) and 18.97% vs 18.76% (dev).
     Negligible.
8. **Reporting slips.**
   - Caveat 3 says 63–72% of PRs are in S4 tercile 1. The JSON's anatomy gives 65% of dev focal PRs but 35% of test
     focal PRs.
   - On test, tercile 3 holds 47% of focal PRs and fails most (9.2%), yet takes 66% of the S4 lane. This is disclosed
     but not explained.
   - "Almost all" seed-1 escapes come from drift. That holds for S0 (13 of 13), S3 (13 of 13) and S5 (11 of 12). It
     does not hold for S1 (3 of 5) or S6 (1 of 3; 2 are lane draws).
   - The diagnostic key `same_among_prs_with_a_human_feedback_item` holds the share that differs (45.9%).
9. **Logged changes.** The H4 both-period rule was changed after the first full run (null → fails). This is reporting
   only, and my numbers match the final JSON. The protocol log says no coverage was printed before the best-signal
   choice. I cannot verify that beyond the log.

## Pre-registration fidelity

| Item | Implementation | Verdict |
|---|---|---|
| Feedback time: `user_type == User`, not `BOT_USER`, not the PR's own account (case-insensitive); close time if none | as stated; reviews of every state; inline mapped by URL only | faithful (351 inline items unmapped; negligible) |
| Pre-feedback commits by timeline event order (Amendment 1); chronology logged | first event with own or mapped time ≥ T; conservative move to an unmapped `reviewed` event; first occurrence of each sha | faithful; a reasonable reading of an under-specified rule |
| Files from `pr_files` on sha; each file once with its last pre-feedback commit's lines; merge commits excluded (E7 regex) | as stated; rows of shas not in the timeline (0.28%) dropped | faithful (deviation 6 is the prereg's own definition) |
| File-kind patterns, "only" = every file, order docs, tests, config | lower-cased regexes; `docs/`, `doc/`, `.github/` as any path component; requirements.txt → docs | faithful (matches my independent coding on every PR) |
| S1 cut points ≤ 20, 21–200, > 200, no commit row | as stated | faithful |
| S3: E9 list and definitions, 24h, only before T (Amendment 1); S3r sensitivity | as stated; without the T cut reproduces E9 for all PRs | faithful (I reproduce S3 for every PR) |
| S4: deployment f_fb record, organisation terciles of PRs opened in the previous 56 days | E6b form, records observed under the lane, linear quantiles, ties to the lower tercile | faithful; prior leak inherited (deviation 7) |
| S5 six products; S6 = S1 × S3 | as stated | faithful |
| Window, probation, checkpoints, uniforms as R-ALL; S0 = R-ALL | `randomized_lanes.r_sim` called unchanged; K = 1 allocation asserted equal | faithful |
| U_k exact one-sided 95% CP × the organisation's "all" guard; n_k < 50 → no lane | as stated (guard shared by strata, as pre-registered) | faithful |
| e_k = stratum's share of the organisation's window PRs | eligible stratum-k window PRs ÷ all window PRs, both closed before t (E10's choice) | minor deviation, inherited from E10 (negligible there) |
| Greedy from lowest U_k, s_k = min(0.5, b_left / ((1−pi) U_k e_k)) | as stated; ties by stratum index | faithful |
| Measures, Poisson test, aggregates, 50 draws, seed 1 primary | `randomized_lanes.measures / aggregate / summarize` | faithful |
| H1: best of S1–S5 chosen on dev, ≥ 25% in both periods | median of per-draw ratio; ratio of medians also reported | faithful |
| H2, H3, H4 | as stated; H3 against the per-draw better of S1 and S3; H4 on the Amendment-1 reviewed share | faithful |
| Budget dial, anatomy, per-reviewer value, `fail_other` | present | faithful (deviation 8 for wording) |
| S0 matched against E10's JSON | 968 checks, 0 mismatches; I confirm on 97 organisations | faithful |

## Leaks

- **Lane PRs' outcomes.** I scrambled the labels of all lane PRs and reran the builder's own `strat_sim`. S1, S2, S3
  and S6 lanes stayed identical in both periods on seeds 1–3. For S4 I scrambled unaudited lane PRs only, since
  audited ones are observed by design. Its lanes also stayed identical.
- **Outcomes not visible at t.** For every checkpoint t, I scrambled the labels of all PRs closed at or after t. Every
  S1, S2, S3 and S6 lane decision made at or before t stayed identical (both periods, seeds 1–3).
  - S4 failed this test only through its prior g (deviation 7). Scrambling only PRs opened after the start, all S4
    decisions stayed identical.
- **Post-feedback information in signals.** AI reviews after human feedback are cut correctly: 6.0% of PRs are
  AI-reviewed under E9's rule but not before T. Post-feedback fix-up commits are excluded for non-self feedback.
  - They are not excluded after own-account failure reports (deviation 1): 43.7% of test focal failures.
- **Label artefacts.** Under `fail_other`, PRs without non-self feedback cannot fail. Under `fail` they fail only by
  self-report.
  - Strata made mostly of unreviewed PRs exist only on dev: tests-only, and Codex (mochilang). They look safe because
    nobody reviewed them.
  - They do not flatter coverage, because mochilang is already at the cap.
  - On test no stratum is dominated by unreviewed PRs: feedback shares are 35–63% by stratum.
- **Window and lane PRs.** The window failure rate of stratum k is computed on eligible, non-lane PRs of stratum k.
  The lane draws from eligible PRs of stratum k. Same definition, same organisation.
- **Denominators.** N counts all of the organisation's period PRs, probation included. It matches E10 for all 97
  tabulated organisations. Focal pooled coverage is Σ lane ÷ Σ N. All 50 draws are used.

## Simpler explanations

Test focal, medians over 50 draws, relative to S0's 6.35% coverage. The last column (escapes per 1,000 lane PRs) is
pooled escapes divided by pooled coverage, both medians.

| Stratification | Coverage | Change vs S0 | Pooled escapes per 1,000 PRs | Escapes per 1,000 lane PRs |
|---|---|---|---|---|
| S0 (R-ALL) | 6.35% | – | 1.70 | 27 |
| docs-only vs rest | 6.33% | −0.1% | 1.43 | 23 |
| S5 product | 6.26% | −1.6% | 1.56 | 25 |
| S2 file kind | 6.20% | −2.6% | 1.27 | 21 |
| placebo: random, S3's shares | 6.01% | −5.2% | 1.67 | 28 |
| S3 AI silence | 5.92% | −6.9% | 1.46 | 25 |
| "small (≤ 20 lines) or docs" vs rest | 5.95% | −6.2% | 1.31 | 22 |
| S1 size | 5.28% | −16.8% | 1.10 | 21 |
| placebo: random, 3 equal strata | 4.77% | −24.6% | 1.33 | 28 |
| S6 size × silence | 4.73% | −25.1% | 0.90 | 19 |
| not deployable, illustrative: "drew human feedback" vs not | 10.34% | +63% | 1.42 | 14 |

- **Is a coverage gain just tiny lanes or one giant low-risk stratum?** There is no gain to explain. On dev, 0.5-cap
  mochilang holds 76–79% of focal lane PRs in every design. Its unreviewed tests-only and Codex strata take 41% of S2's and 77% of S5's dev lanes without moving pooled coverage.
- **Splitting costs coverage by itself.** Smaller strata get wider bounds, more strata fall under 50 window PRs, and
  the cap binds. A random 3-way split loses a quarter of S0's coverage. S3 does no better than a random split with
  the same shares. S1 and S6 do better than random splits and do select safer PRs (about 20 escapes per 1,000 lane
  PRs vs 27). But their contrasts are too small to pay for the split. They leave the budget under-spent: 1.10 and
  0.90 per 1,000 against B = 2.5.
- **Is compliance just small lanes?** Partly.
  - Realized over-B organisations fall from 6 (S0) to 2 (S1, S6), with 17–25% less coverage.
  - Among organisation-draws with ≥ 10% coverage, 26.9% are realized over B under S0, 25.5% under S3, 5.3% under S1
    and 5.8% under S6.
  - So S1 and S6 are safer per lane PR, not only smaller.
- **Would a single "small or docs" rule do as well?** As well as S3 (−6.2% vs −6.9%), not better than S0. Docs-only
  is the best single rule on test, and it ties S0 (−0.1%). Docs PRs fail 1.5%, but the stratum reaches 50 window PRs
  in only 18% of organisation-checkpoints.
- **Is AI silence driven by one reviewer or a few organisations?** There is no pooled gain. On test, S3 beats S0 by
  more than 0.1pp in 7 of 32 focal organisations: mlflow +3.2pp, jdx +2.5pp, BasedHardware +1.7pp, zeroclaw-labs
  +0.9pp, getsentry +0.4pp, openai +0.3pp, Provenance-Emu +0.1pp. It loses most in fastrepl (−10.9pp: a 0%-failure
  organisation of Devin PRs, whose AI review rows are mostly Devin's own account) and lablup (−7.4pp). The per-reviewer gains rest on 1–6
  organisations each: cursor[bot] +1.5pp, gemini-code-assist +2.1pp, Devin −10.9pp, Copilot reviewer −0.4pp. They
  are anecdotes.
- **Dev.** With 4 focal organisations and mochilang capped, dev cannot separate signals: every design lies within
  18.8–19.8%. An E9-plain S3 (which uses AI flags after human feedback) gains 5% on dev and loses 10% on test.

## What may and may not be claimed

May be claimed (exploratory):

1. An independent re-implementation reproduces E11.
   - On the builder's signals: every per-organisation value (582 primary-draw, 3,492 50-draw) and every headline,
     budget-dial and `fail_other` number.
   - On my own signals: S3 for every PR, and the pre-feedback diff for 99.4% of PRs.
   - No verdict changes.
2. Stratifying the randomized lane by pre-feedback size, file kind, AI-reviewer silence, deployment record or product
   does not raise certified coverage inside an organisation. The best signal chosen on dev (S3) gives +0.1% on dev and
   −6.9% on test. Nothing tried beats S0, including "docs only" and "small or docs".
3. Stratified lanes stay certified on these data. At most 1 of 32 focal organisations is significantly over B under
   any signal. Pooled escapes are 0.90–1.56 per 1,000 against B = 2.5.
4. Size-based strata (S1, S6) put the lane into somewhat safer PRs (about 20 vs 27 escapes per 1,000 lane PRs). They
   cut realized over-B organisations from 6 to 2, at 17–25% less coverage.
5. The obstacle is the cost of certifying smaller groups. A random split of the same shape loses as much or more.
   Known low-risk strata (docs-only at 1.5%) are too small to open in most organisation-checkpoints.
6. AI-reviewer silence, counted only before human feedback, adds no certified coverage pooled over the 7 test
   organisations where AI review is common (5.03% vs 6.43%). Its gains elsewhere sit in a few organisations.

May not be claimed:

1. That signals "cannot" buy coverage. Only these signals, at these volumes and B = 2.5, were tested. An illustrative
   strong split (not deployable) gains 63%.
2. That any stratum, including docs-only or AI-silent, is a safe approval lane. Dev's lowest-risk strata are
   unreviewed PRs of one organisation.
3. That the strata are deployable as defined. They are cut at each PR's historical human-feedback time. On test,
   44% of failing focal PRs had an own-account failure report before that cut.
4. That stratified lanes hold B in every organisation. "Significantly over B" needs about 3 × B. In realized terms
   2–6 of 32 test focal organisations are over B.
5. Any per-reviewer or per-organisation value of AI silence. The sets hold 1–7 organisations.
6. That dev tests the signals. It has 4 focal organisations and is dominated by one capped, zero-failure organisation.
7. That S1 measures PR size. It sums each file's last pre-feedback commit's churn.
8. Anything confirmatory. Both periods were used before.

## Reproduction

The verifier's scripts listed below were not retained and are not in the repository. Each was run from the repository
root with `nice python <script>`, one at a time. None takes over 3 minutes. The builder's scratch files
(`scratchpad/e11/`, `e11_naive_check.py`, `e11_s4_check.py`) were not used.

- `v_sig.py`: my stage 1, written before reading `signal_lanes.py`. It builds the feedback time, timeline positions,
  pre-feedback diff, S1, S2, S3 (Amendment 1 and E9-plain) and S6. Output: `v_sig.parquet`, `v_sig_diag.json`.
  `v_sig2.py` adds summed pre-feedback churn.
- `v_sim.py`: my R-ALL and stratified greedy simulator, one organisation at a time.
  `v_run.py SRC NSEED ORGSET [B] [label] [signals]` runs it on `mine` or `builder` signals for tabulated (`tab`) or
  all (`all`) organisations.
- `cmp1.py`, `cmp50.py`, `agg.py`: value-by-value comparisons with `signal_lanes.json` (primary draw, 50-draw
  summaries, focal aggregates, H1/H3 ratios).
- `hand.py`, `hand30.csv`, `inspect_pr.py`: the 30-PR hand check and single-PR inspection from raw rows.
- `leak.py`, `leak2.py`: label-scrambling tests on the builder's `strat_sim` and `s4_sim`.
- `anal.py`: stratum composition (label artefacts), coverage against compliance, placebo and alternative
  stratifications, per-organisation S3 − S0, and the H4 set.
- `extra.py`: S4 with a visible-only prior, own-account failure reports before T, S1 on summed churn, my S0 against
  `randomized_lanes.json`.
