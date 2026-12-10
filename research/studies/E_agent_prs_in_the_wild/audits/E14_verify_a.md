# E14 part A: independent check (X1, X2, X6, X9)

Checked on 2026-12-10. Everything here is exploratory: the data were used in earlier studies.
I wrote my own code for X1, X2, X6 and X9 before reading `redteam_checks.py`. Then I read the script and
`results/redteam_checks.json`. I spent no money, used no network and ran no git.

## Verdict

Every headline number reproduces. Precision and recall match to 4 decimals. X6's break-even matches to the dollar.
X1's certification count (0 of 32) and X9's counts match. The code follows the pre-registration. It calls E10's
simulator unchanged.

Three readings are less firm than the summary says:
- X6's "the lane survives" ($1,809) depends on 13 organisations with zero median escapes. Among organisations with
  escapes, the median is $536. A smoothed estimate gives $990, where no reading applies.
- X2's factor of 1.94 counts "wrong approach" and "incomplete" reports as defects. Counting only bugs and failing
  tests gives 1.34. Corrected escapes are then 2.28, under 2.5, and the deletion would not fire.
- X9(a) reaches 5 only if a product reviewing its own PRs counts. Without that, it is 3. The drop then fires.

X1 is robust.

## Recomputed vs claimed

All numbers are for the test quarter (Jan–Mar 2026), label `fail`, 32 focal organisations, unless stated.

### X2 (recall correction)

| Quantity | Claimed | Mine | Note |
|---|---|---|---|
| fail precision | 0.593 (0.518–0.666) | 0.5932 (0.517–0.669) | My CI uses a stratified bootstrap with a different seed |
| fail recall | 0.305 (0.238–0.401) | 0.3053 (0.240–0.403) | |
| fail_other precision | 0.688 (0.598–0.768) | 0.6879 (0.596–0.769) | |
| fail_other recall | 0.225 (0.169–0.300) | 0.2251 (0.170–0.308) | |
| precision ÷ recall, fail | 1.94 | 1.943 (1.49–2.44) | |
| E10 pooled escapes, corrected | 3.31 (2.53–4.20) | 3.31 (2.54–4.14) | 1.704 × 1.943 |
| Organisations over 2.5, label → corrected | 3 → 17 | 3 → 17 | This uses each organisation's median over draws. Counted per draw, the median is 6 → 16. Seed 1 gives 11 → 20. |
| fail_other corrected pooled | 4.42, 16 of 32 | 4.42, 16 of 32 | |
| B_label | 1.29 (fail), 0.82 (fail_other) | 1.287, 0.818 | |
| R-ALL at B_label: pooled coverage | 3.29% | 3.29% | |
| R-ALL at B_label: median organisation | 1.73% | 1.73% | |
| R-ALL at B_label: corrected escapes | 1.73 | 1.73 | |
| fail_other at B_label: pooled coverage | 3.68% | 3.68% | |

The R-ALL re-run reproduces E10's stored aggregates: 6.35% pooled coverage, 1.70 escapes, 3.49% median coverage.
The same holds at B = 5 and 10 and for `fail_other`.

Checks the builder did not run:
- **The truth definition.** If truth is a functional bug or a failing test (119 of 150 positives), precision ÷ recall
  for `fail` is 1.34 (0.95–1.75). Corrected pooled escapes are then 2.28. If truth is a functional bug only, the ratio
  is 0.86 (0.53–1.25) and corrected escapes are 1.47.
- **By agent, in the sample.** The ratio is 1.30 for Claude_Code (n = 173), 2.15 for Copilot (146), 2.16 for
  OpenAI_Codex (50) and 3.45 for Devin (24). These sub-samples are small.

### X1 (stand-in approver lanes)

These are median escapes per 1,000 over the 32 organisations at pi = 10%. f_L is counted per lane PR with feedback,
the pre-registered unit.

| Lane | L = 20% claimed | L = 20% mine | L = 40% mine | L = 60% mine |
|---|---|---|---|---|
| (a) silence, then size | 12.7 | 12.65 (same S3 order); 14.0 with flagged before not-reviewed | 25.6 | 45.6 |
| (b) size | 12.1 | 12.06 | 24.3 | 47.0 |
| (c) file kind, then size | 9.6 | 9.65 | 22.3 | 44.4 |
| (d) random | 16.0 | 15.7–16.0 | 31.6 | 48.1 |

The claims were 22–32 at L = 40% and 44–48 at L = 60%. Both match.

In E10's unit (failures per lane PR), the claims were (a) 7.5, (b) 5.5, (c) 4.0 and (d) 8.3. I get 7.5, 6.0, 4.0 and
8.3. The difference in (b) comes from tie-breaking among PRs of equal size. The builder breaks ties with the draw's
uniform. I used stream order.

Certification at L = 20%, B = 5, pi ≤ 10%: 0 of 32 for every lane, in seed 1 and in the median over 50 draws. The
same holds for the best of (a)–(c) in both units. This matches the claim. At pi ≤ 50%, 1–2 of 32 certify in the
feedback unit. This also matches.

Eight organisations, per-feedback-PR unit, pi = 10%, seed 1 for pi*:

| Organisation | PRs | f_fb (60% random) | (b) 20% | (b) 40% | (d) 20% | (d) 40% | (b) 20% pi* at B = 5 |
|---|---|---|---|---|---|---|---|
| github (largest) | 5,526 | 4.1% | 4.9 | 11.7 | 7.0 | 14.6 | 0.34 |
| openclaw | 4,443 | 23.0% | 30.0 | 74.4 | 41.6 | 82.7 | never |
| microsoft | 3,756 | 9.8% | 10.5 | 24.6 | 17.4 | 35.7 | never |
| SciML (high failure) | 659 | 40.0% | 53.3 | 150.4 | 73.8 | 143.7 | never |
| vm0-ai (high failure) | 3,441 | 27.3% | 45.0 | 92.9 | 48.5 | 98.6 | never |
| fastrepl (low failure) | 903 | 0.0% | 0.0 | 0.0 | 0.0 | 0.0 | never (about 8% of lane PRs have feedback) |
| tuist (low failure) | 535 | 1.6% | 9.7 | 8.2 | 2.7 | 5.6 | never |
| nexi-lab (low failure) | 1,369 | 2.8% | 0.0 | 0.0 | 4.7 | 9.2 | never (about 4% of lane PRs have feedback) |

The selected lanes get less feedback than random ones. At L = 20%, the median share of lane PRs with feedback is 41%
for (b) and (c), and 55% for (d).

### X6 (break-even cost per escape)

| Quantity | Claimed | Mine |
|---|---|---|
| B = 2.5, label units: median, number under $1,000 | $1,809, 14 | $1,809, 14 |
| B = 2.5, corrected | $931, 16 | $931, 16 |
| B = 5, label / corrected | $1,289 / $664 | $1,289 / $663 |
| B = 10, label / corrected | $909 / $468 | $909 / $468 |
| Pooled, label / corrected | $1,081 / $556 | $1,081 (ratio of medians); $1,083 / $557 (median of per-draw ratios) |
| Organisations with zero median escapes | 13 | 13 |

Checks the builder did not report:
- **Organisations with escapes only.** The median over the 19 organisations with escapes is $536.
- **Seed 1.** The median is $765, under $870.
- **Per draw.** The median across organisations falls under $870 in 6 of 50 draws and exceeds $1,500 in 36.
- **Smoothed per organisation.** Using $29 ÷ (0.9 × the lane's failure rate pooled over 50 draws), the median is
  $990: no reading applies. In corrected units it is $510: the lane loses money.
- **A simple model.** For a random lane, break-even ≈ $29 ÷ ((1 − pi) × f_lane). Coverage and B cancel out. With
  each organisation's test failure rate among eligible PRs (median 4.4%), the median is $736.

### X9 (market structure)

- **(a)** 5 of 32 in both windows: openclaw, fastrepl, PrefectHQ, jdx and BasedHardware. This matches. It stays 5 at
  thresholds of 40, 60 and 100 PRs.
  - Without the kept Devin same-account rows it is 3. fastrepl and PrefectHQ drop out.
  - Without every same-vendor review it is also 3.
  - With independent reviewers only, it is 0.
- **(b)** One group has 800 or more PRs: github config/tooling, with 835. This matches. The largest docs group is
  github's 596. The largest tests group is 197.

## Deviations

1. **X9(a) window.** The script's primary window is "preclose". E9's own primary is 24 hours. Both give 5, so it
   does not matter here.
2. **X1 ordering choices.** The S3 order puts not-reviewed before flagged. Ties are broken by the draw's uniform.
   PRs with no commit row rank last. All three are logged. The S3 order moves lane (a) by 1.4 per 1,000 at L = 20%
   and does not change any count.
3. **X6 "median draw".** The script takes each organisation's median coverage and median escapes over draws. The
   pre-registration does not define "median draw" more exactly. The reading changes with this choice (see Traps 4).
4. **"3 to 17".** This uses per-organisation medians. E10's per-draw count of organisations over B is 6 (median),
   so the per-draw comparison is 6 → 16.
5. **The annotation key** is read from a scratchpad file outside the repository. Its md5
   (7236b55e17230377e51b8c9e37197d52) matches the md5 recorded in the JSON.
6. **The run record.** The protocol log, module md5s and file times (script saved 01:43:56, run 01:44:12–01:44:46
   UTC) are consistent with one run. I cannot verify that there were no unlogged earlier runs.

**Fidelity checks that passed:**
- Population weights are N_stratum ÷ n_stratum over 151,802 closed PRs with feedback, in 6 strata.
- pi* uses the exact one-sided 95% Clopper–Pearson bound on the lane's own holdout. The holdout is u < pi, nested in
  pi, with a 0.5% grid.
- B_label calls `randomized_lanes.r_sim` unchanged. The md5 is 92238a81…, the same as E10's.
- $29 is ECONOMICS.md §4.2's central net value per lane PR: 0.9 × $50 − 0.1 × $160.

## Traps

1. **Recall is measured against a wider construct than the budget counts.** The budget counts human-reported
   failures. The annotation's truth is "feedback reports a defect". That includes wrong approach (21 of 150) and
   incomplete (10 of 150). The ratio of 1.94 converts label escapes into "any reported defect" escapes, not into
   bugs. With bugs or failing tests only, the ratio is 1.34. Recall also rests on 34 annotated false negatives in the
   no-failure strata, which carry weights of 180–1,004 each. One AI annotator labelled them, with no human
   adjudication.
2. **One ratio is applied to every lane and organisation.** Randomization makes a random lane share the label's
   precision and recall with its own organisation's control. It does not make the organisation's ratio equal the
   population's. By agent, the ratio runs from 1.3 to 3.5, so per-organisation corrected counts (the "17 of 32")
   are model-based. For the selected X1 lanes (small, docs, silent), the ratio has no support from randomization at
   all.
3. **f_L among PRs with feedback in X1.** This unit treats lane PRs without feedback as failing at the feedback rate.
   Selected lanes have less feedback (41% against 55%), so the unit inflates their escapes more. It also shrinks the
   holdout n, which widens the bound.
   - In the per-PR unit, lane (c) is at 4.0 per 1,000, under 5. So "roll approver lanes back" is unit-dependent for
     (c).
   - Certification at pi ≤ 10% is 0 of 32 in both units, so the certification reading does not depend on the unit.
   - Lane (d) is certified from its own holdout only. E10 would instead bound a random lane with the reviewed
     majority. Under that method a 20% random lane certifies at B = 5 in 6 of 32 organisations. That is an optimistic
     check: same quarter, no lag, no drift guard. It is still under 8.
4. **X6's median is mostly a count of zeros.** 13 of 32 organisations have zero median escapes. Their break-even is
   infinite, and the median falls on the 16th and 17th values. Zero escapes is expected for small lanes: E10's
   budget allows about 1.3–1.5 escapes a quarter for a 500–600-PR organisation. Break-even is in substance
   $29 ÷ (0.9 × f_lane), so B does not change it. The "survives" reading ($1,809) holds in 36 of 50 draws. The
   smoothed estimate is $990 and the model-based one is $736.
5. **X9(a)'s 5 includes the authoring agent's own account.** fastrepl and PrefectHQ reach two products only through
   devin-ai-integration[bot] on Devin-authored PRs. Same-vendor self-review is not a second product a buyer chose.

## What may and may not be claimed

May be claimed (exploratory):
1. In this test quarter, no organisation can certify a 20% stand-in approver lane at B = 5 with a holdout of 10% or
   less. The count is 0 of 32 for every stand-in, in both units.
2. 20% stand-in lanes have median escapes of 10–16 per 1,000 in the feedback unit, or 4–8 per PR. At 40% they are
   22–32 and at 60% 44–48, all well over a strict budget.
3. Against blind annotation of 400 PRs, the label `fail` has precision 0.59 (0.52–0.67) and recall 0.31 (0.24–0.40).
4. E10's 1.70 escapes per 1,000 equals about 3.3 "reported defects of any kind" per 1,000 (2.5–4.2). This holds if
   the sample's precision and recall apply to lane PRs.
5. At a label budget of 1.29, R-ALL's pooled coverage is 3.29% (median organisation 1.73%).
6. Break-even cost per escape is about $29 ÷ (0.9 × the lane's failure rate). It is not lowered by loosening B.
7. Only one docs/tests/tooling group in one organisation reached 800 PRs in the quarter.

May not be claimed:
1. That "within budget" fails in units of bugs. With bugs or failing tests only, corrected escapes are 2.28, under 2.5.
2. That 17 of 32 organisations exceed a true budget of 2.5. That rests on one population ratio. Per draw, the median
   is 16 of 32.
3. That the strict lane "survives as an option" for the median buyer. That holds only when 13 zero-escape
   organisations are counted as infinitely profitable. The finite-only median is $536 and the smoothed median $990.
4. That it "loses money" either, in label units. Only the corrected and smoothed figures fall under $870.
5. That 5 focal organisations run two or more AI review products by choice. Without same-account and same-vendor
   review, the count is 3. With independent reviewers only, it is 0.
6. That stand-in lanes are real approvers, or that X1's escapes are approver escape rates.
7. That the 400-PR sample's annotations are ground truth. One AI annotator labelled them.

## What this means for the pitch

Do not use "certified" for the lanes buyers already run. At 20% of PRs, no organisation could certify one with a
holdout of 10% or less. Sell measured escape rates with intervals instead. Say that strict budgets would shrink these
lanes, often to under 5%.

Do not print "within budget" without its unit. Write "within budget in label units". The defect-unit figure ranges
from about 2.3 (bugs and failing tests) to 3.3 (any reported defect) per 1,000.

The economics slide should give break-even as $29 ÷ (0.9 × the lane's failure rate). That is about $500–1,000 for a
typical organisation, near the buyer's $870. It is a coin flip, not a margin, and a looser budget does not change it.

Drop "cross-vendor" until pilots show buyers using two independent reviewers.

## Reproduction

My code is in the session scratchpad. It is not in the repository, because this task allowed creating this file only.
Run each from the repository root with `nice -n 10 python3 <script>`:
- `/tmp/claude-0/s/069309310786/scratchpad/e14v/x2.py`: precision and recall, the bootstraps, the narrow-truth
  versions and the by-agent ratios. It takes seconds.
- `/tmp/claude-0/s/069309310786/scratchpad/e14v/x1.py`: the stand-in lanes. It writes `x1.pkl` in about 6 minutes.
  - `x1a.py` gives the summaries.
  - `x1b.py` gives the eight-organisation table.
- `/tmp/claude-0/s/069309310786/scratchpad/e14v/x6.py`: R-ALL, 50 draws, B = 2.5, 5, 10, B_label, and `fail_other`.
  It imports E10's `r_sim` and `counts` and takes about 7 seconds.
  - `x6a.py` gives the X2 and X6 summaries.
  - `x6b.py` gives the robustness checks.
- `/tmp/claude-0/s/069309310786/scratchpad/e14v/x9.py`: the E9 reviewer signals and E11 kinds, with the
  same-account, same-vendor and independent-only sensitivities.

Inputs:
- `data/cache/E/{e4_features,clean_labels,e11_signals,prs}.parquet`;
- `data/cache/E/annot/out/batch_*.json`;
- the annotation key `/tmp/claude-0/s/069309310786/scratchpad/E_annot_key.jsonl` (md5 7236b55e…).

The builder's script (md5 f8c38799…) was not re-run.
