# Red team: the statistician's seat

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of any real person, investor, buyer or company.*

*Statistician's seat, 2026-12-10. $0 spent. Numbers recomputed from `results/randomized_lanes.json` and
`data/cache/E/e4_features.parquet` with `nice -n 10 python3`. E12 and E13 have no results; I assume none.*

## 1. Verdict in five lines

1. **Partner meeting, not term sheet.** The randomized control group is sound and classical. "Certified" is not yet
   earned: the guarantee holds only in label units, only in expectation, and only if 14–84-day-old rates still hold.
2. A referee would accept: lane–control balance (L-E10-5), E8's arithmetic (L-E8-2), "coverage ≈ budget ÷ failure
   rate", and the Poisson test's weakness (I reproduce median power 0.255).
3. A referee would reject: "holds the budget" as a general property, "certified" for any single organisation-quarter,
   the 5–95% bands as uncertainty about the future, and E11's null as evidence that signals cannot buy coverage.
4. The biggest design gain: account for escapes as they happen, from the concurrent reviewed PRs, with an anytime-valid
   confidence sequence and carry-forward of unspent budget, instead of predicting from a lagged window.
5. The cheapest decisive moves cost $0: a label-recall correction, a fresh held-out period from public GitHub data
   after March 2026, and a joint-bound rerun of E11.

## 2. Attacks, ranked by severity

### A1 (serious). The budget is in label units, and the label misses about 7 in 10 reported defects
- **Argument.** E10's escapes are lane PRs carrying the regex failure label. Randomization keeps lane and control on
  the same label, so the controller holds B *in label units*. True reviewer-catchable escapes ≈ label escapes ×
  precision ÷ recall. On the original label, precision is 0.59 and recall 0.31 (ledger §4 item 2; RESULTS.md blind
  validation, n=400). So 1.70 label escapes per 1,000 become about **3.2 per 1,000**, over the 2.5 budget. Silent
  defects (§4 item 3) push it higher.
- **Why it changes a decision.** K5 kills only on *precision*. Low precision makes the lane conservative; low recall
  makes it anti-conservative, so K5 tests the harmless direction. The label sets the result: on `other` the lane covers
  10.8% at 1.45 (L-E10-8). The $900–1,100 break-even halves if escapes are 1.9 times higher.
- **What would answer it.** Add recall to K5: blindly review about 400 random *non-flagged* PRs per pilot, and write
  the budget as B_label = B_true × recall ÷ precision.
- **$0 test.** Recompute precision and recall for the `other` label from the existing 400-PR blind sample
  (`results/annotation_validation.json`), with bootstrap intervals. Then restate E10's escapes per 1,000 in
  blind-label units. If the corrected pooled figure exceeds 2.5, the headline loses "within budget".

### A2 (serious). Randomization guarantees no selection bias, not a level under drift
- **Argument.** E10's pre-registration states the condition: escapes ≤ B "if the window's rate still holds"
  (`E10_PREREG.md` line 56). U_t bounds PRs opened 14–70 days before the lane period. A bound on the past is not a
  bound on the future. Randomization makes the lane fail like the reviewed PRs *at the same time* (O/E 0.98), not like
  the window. The lag discards the main benefit of a concurrent control.
- **Evidence.** E6 dev: certified lanes broke target in 72 of 94 design-periods, against about 11 expected (L-E6-7).
  E10: 2 of 32 organisations were over budget in expectation; the one-sided 95% Clopper–Pearson upper bound on that
  rate is **18%** per quarter (my computation). The 34 of 50 overrun escapes fell in periods where the reviewed rate
  exceeded the bound in force (L-E10-6).
- **The guarantee is also an expectation, not a realized count.** Six of 32 organisations were over in realized
  escapes (median draw; Poisson noise predicts about 6). At 6 in 32 per quarter, a customer has about a **56%** chance of at
  least one over-budget quarter in its first year, with the system working as designed.
- **What would answer it.** A reframe of the contract: "expected escapes ≤ B, reported with an interval". Or size the
  lane for a high-probability promise. P(realized > B·N/1000) ≤ 5% costs coverage: the lane falls to 41% of an
  expectation-sized lane at 800 PRs a quarter, 62% at 5,000, 73% at 10,000 and 85% at 40,000. At E10's realized spend
  (0.68 of allowed) the over-budget probability is already 3% at 10,000 PRs but 16% at 800 (my Poisson computation).
- **$0 test.** Walk forward over every 14-day checkpoint, spring 2025 to March 2026, for every organisation with 50+
  window PRs. Count how often the reviewed failure rate in [t, t+14d) exceeds U_t. A valid 95% bound does so under 5%
  of the time. This measures drift directly and selects nothing.

### A3 (serious). The evaluation statistic is unobservable live, and the test on it is weak
- **Argument.** E10 counts realized escapes in unaudited lane PRs. Live, nobody reviews those PRs, so the Poisson test
  cannot be run on a customer.
- **Recomputed.** The smallest significant count is 2.99 times the allowed escapes at the median organisation; power at
  twice the budget is 0.255 (range 0.16–0.92). 22 of 32 organisations have under 1,000 PRs. Audits do not rescue it:
  a 3.5% lane at 10,000 PRs gets 35 audits, holding about one failure.
- **What would answer it.** Estimate spent escapes as concurrent control failure rate × unaudited lane count
  (unbiased by randomization) and report it with a confidence sequence, never "not significantly over".
- **$0 test.** In E10's replay, compare the control-based estimate of each organisation's escapes with the realized
  count across 50 draws. Report its bias and the coverage of its interval.

### A4 (serious). Replay cannot see interference, behaviour change or gaming
- **Argument.** Every PR in the data was reviewed. A live lane breaks the stable-unit assumption: operators can
  re-roll the draw by reopening a PR; authors who know review is skipped may ship looser work; lane defects can
  surface as failure reports on later *reviewed* PRs (red main), inflating the control rate; reviewer attention
  shifts. The label presumes review happened; the real harm is post-merge and unmeasured (ledger §4 item 1).
- **What would answer it.** Pilot measurements: the reopen and re-roll rate by arm; an interrupted time series of the
  control failure rate before and after the lane goes live; and the intention-to-treat difference in 30-day reverts
  and fix-forwards, lane against control. Make assignment a committed hash of a key the author cannot reset.
- **Power of the last one.** At 10,000 PRs a quarter, 350 lane PRs and a 1% control post-merge rate, a 2.7-point lane
  excess is detected with power about 0.8. A 1.35-point excess has power about 0.5. Pool three customers over two
  quarters.
- **$0 test.** None settles behaviour. The planned AIDev revert labels give the base rates this power needs.

### A5 (serious, product). The approver holdout cannot certify realistic AI-approval lanes at strict budgets
- **Argument.** An AI approver's lane is risk-selected, so only a random holdout inside it measures its escapes: E8's
  arithmetic again. At 10,000 PRs a quarter, a 40% AI lane and a 10% holdout, B = 2.5 requires the AI lane to fail at
  ≤ 0.69%. A 400-PR holdout with **zero** failures has a Clopper–Pearson upper bound of 0.75%: it cannot certify. A 58%
  lane (Vercel's size) needs 0.48% against 0.52%. Only a 25% holdout or 40,000 PRs admits a few failures. The base
  failure rate is 4.8%.
- **Decision.** Sell the Day-30 approver report as an *estimate with an interval*, not a certificate, or say strict
  budgets forbid most AI lanes. That may be the finding a buyer pays for.
- **$0 test.** For E10's 32 organisations, tabulate the holdout share needed to certify 20/40/60% AI lanes at B 2.5, 5, 10.

### A6 (moderate, decision-changing). E11's null is partly an artifact of summing per-stratum bounds
- **Argument.** E11 spends the budget against each stratum's own 95% upper bound (`E11_PREREG.md` "Allocation"). A
  sum of separate 95% bounds is far more conservative than one bound on the sum, so even an uninformative split loses:
  a random 3-way split lost 24.6% (`E11_verify.md`). Net of that cost, S1 (size, 4 strata, −16.8%) beat it by about 8
  points. Failure rises from 3.5% to 13.8% across size deciles (L-E9-4).
- **What E11 rules out:** these signals under that estimator at B 2.5, and AI silence where AI review is common
  (may-claim 6). Not stratification under a joint bound (may-not 1).
- **$0 test.** Rerun E11's S1, S2 and S6 on the same 50 draws with one bound on the weighted sum: a Fay–Feuer gamma
  interval for Σ_h c_h·x_h/n_h, maximising coverage subject to it ≤ B/(1 − π), s_h ≤ 0.5. The random-split placebo
  must then lose about 0%. Success: +25% in both halves of the quarter (exploratory). If so, §13's "not at all" branch
  reopens.

### A7 (moderate). One reused quarter, many designs, and bands that measure only the randomizer
- **Argument.** Jan–Mar 2026 hosted E5, E6, v0, E6b (9 designs), E8 (4), E10 (5 × 4 variants) and E11 (7 signals,
  5 placebos): over 40 configurations. E10 was designed after E8 failed on this quarter. R-ALL's parameters were
  inherited, which limits overfitting, but choosing "what held" is still a winner's curse. The 50 draws re-randomize
  assignment over one fixed history: the 1.41–2.04 band is randomizer noise only (resampling organisations: 1.17–1.87,
  my bootstrap). Neither covers the next quarter.
- **$0 test, the most valuable here.** Agent PRs from April to November 2026 are public. Collect them through the free
  GitHub API, rebuild the frozen label, freeze R-ALL, pre-register, run once. That earns one confirmatory claim.

### A8 (moderate). The drift guard discards information that already exists, and K6 is circular
- **Argument.** Of failing test-quarter PRs, 50% closed within 1 day, 67% within 3 and 81% within 7 (my computation;
  close time bounds label time). Yet the bound ignores the last 14 days and updates every 14. A Bernoulli CUSUM (p0 2%,
  p1 6%, threshold 3, in-control run about 1,300 PRs) flags a jump to 10.9% in a median 33 reviewed PRs: about 3 days
  at nodetool-ai's volume.
- K6 scores CUSUM on the two organisations already known to fail on test. Passing on n = 2 known cases is tuning.
- **$0 test.** Inject 2× and 5× jumps at random times into all 32 real control streams; report escapes before
  detection and coverage lost to false alarms.

### The design that most strengthens the guarantee
Replace lagged prediction with **budget accounting**. Each day, upper-bound spent escapes as Σ over opening-weeks of
(unaudited lane count × an upper confidence sequence on that week's control failure rate), using a betting sequence
(Waudby-Smith and Ramdas) or a Howard et al. boundary, labels visible that day, and a still-open correction. Size the
next share from the *remaining* budget; close when the bound reaches B·N/1000. Such sequences stay valid for averages
of drifting means, so exposure is bounded by label delay × lane share × jump size, not an 84-day stationarity bet.
Carry-forward can also raise coverage: E10 spent 58% of allowed escapes at the median organisation (63% pooled).

**Exact $0 replay (pre-register before running):**
- **Setup.** E10's data, label `fail`, B = 2.5, π = 10%, probation; the same 50 draws (`default_rng(1000+s)` lanes,
  `default_rng(s)` audits). α = 0.05, daily updates, initial share from E10's first U_t; nothing tuned on test.
- **Measures.** Median-organisation coverage; realized and in-expectation over-B counts; share of organisation-draws
  whose true running escapes ever exceeded B·N/1000.
- **Success.** Median coverage ≥ 4.4% (+25% on 3.5%), at most 2 over in expectation, at most 6 realized over.
- **Then.** Repeat once on the April–November 2026 held-out period (A7).

## 3. What the founders would have to show to change my verdict

1. Recall-corrected escapes on the `other` label at or under B, from the existing blind sample (A1).
2. Walk-forward bound exceedance under 10% of organisation-periods (A2).
3. A pre-registered run of a frozen design on April–November 2026 public data, within budget in expectation in at
   least 28 of 32 large organisations.
4. A Running Fix that reports estimated escapes with an anytime-valid interval on a calibrated label.
5. At pilots: re-roll rate under 2%, no shift in the control rate when the lane goes live, and a post-merge ITT
   estimate pooled across 3 customers.

## 4. A better wedge

**A reframe, not proven: sell the measured value of review, not the license to skip it.** The same randomizer
identifies review's causal effect on post-merge outcomes (reverts, fix-forwards) per repository, approver and agent.
No one publishes it; vendor metrics stop at merge (note 15 §1). It answers §14 directly (what a shipped defect costs,
whether review is worth $50, how large an AI lane should be) and informs the whole review budget, not a 3.5% lane. A1
and A5 stop being blockers: the product reports an effect with an interval, not a certificate.

It is better only if post-merge outcomes respond to review at pilot volumes (A4). The sequential machinery is
commodity (OpenAI bought Statsig, about $1.1B; Datadog bought Eppo, about $220M; both 2025), so the edge is position,
not method. Test it at the same pilots; it needs no separate build.

## 5. Sources

Repository: SYNTHESIS.md; EVIDENCE_LEDGER.md; RESULTS.md (E5–E11); audits `E10_verify.md`, `E11_verify.md`;
`E10_PREREG.md`, `E11_PREREG.md`; judging memos; landscape notes 14, 15; `results/randomized_lanes.json`.

Web (2026-12-10, search summaries):
- [OpenAI to buy Statsig for $1.1B (Bloomberg)](https://www.bloomberg.com/news/articles/2025-09-02/openai-to-buy-product-testing-startup-statsig-for-1-1-billion)
- [Datadog acquires Eppo](https://www.datadoghq.com/about/latest-news/press-releases/datadog-acquires-eppo-to-expand-its-ai/)
- [Statsig on the Eppo price](https://statsig.com/blog/datadog-acquires-eppo)
- [InfoWorld: plant a bug before you trust an AI code reviewer](https://www.infoworld.com/article/4255140/plant-a-bug-before-you-trust-an-ai-code-reviewer.html)
  (seeded defects are a second route to recall)

Methods (from memory): Page (1954); Fay and Feuer (1997), *Stat Med* 16:791; Howard et al., arXiv:1810.08240;
Waudby-Smith and Ramdas, arXiv:2010.09686; Ramdas et al., arXiv:2210.01948.
