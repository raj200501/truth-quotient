# Harness-cue check for D5 and D8: independent verification

Date: 2026-12-10. **Post hoc and exploratory.** Nothing here was pre-registered. This file checks the builder's
`harness_cue_check.py` and `results/harness_cue_check.json`. It does not name the reviewer's model family, and the
check never set or read `$REVIEWER_FAMILY`. No git was run. No existing file was edited. Python ran with `nice -n 10`,
one process at a time.

**Inputs (md5).** D8 key `4020fc85…`, D5 key `15ba4f7e…` and D9 key `16bb1dd2…` (all kept outside the repository).
D8 reviews (24 files) `c3a2c752…`. D5 PR-view reviews (8 files) `a4ebc314…`. D8 case files (457, name+md5 list)
`696d89b7…`. D5 PR-view case files (200) `11613483…`. Builder script `6321fe62…`, builder JSON `451e3408…`,
`oversight8.json` `85e06e6c…`, `oversight.json` `9026336e…`.

**This check's files.** `harness_cue_verify.py` (`2635f555…`) and `harness_cue_verify.json` (`2c3530b1…`), kept
outside the repository with the keys. The JSON is byte-identical on a rerun.

## Verdict
- **The builder's numbers reproduce.** Every count and point estimate matches. Bootstrap intervals agree within
  Monte Carlo error. Two small method differences are settled below. Neither changes a reading.
- **H1 (primary): not explained by the cue.** It holds where both failures carry the harness text, and after removing
  any score gap up to 8.3 points.
- **H3: not explained by the cue.** It holds with comparisons limited to equal marker status, and for any score gap up
  to 20 points.
- **H2: not explained unless the gap is large.** Its direction holds in every usable subset. It loses p < 0.05 if runs
  with the text were scored 5 or more points lower for it. D8's own estimate allows that. D9's does not.
- **D5's AUC: not explained by the cue.** Removing the estimated gap leaves the within-task AUC at 0.71. But within one
  marker status it is 0.65.
- **Two statements in the builder's summary must not be used.**
  - "Almost no score penalty." D8's estimate (2.8 points lower) is larger than D9's (1.4 to 2.1). Its CI reaches
    6.9 points lower. D8 cannot tell a D9-sized gap from zero.
  - "D9's gap was on a different scale." It was not. Both are `p_resolved` points (checked with code, item 5 below).
- **The check missed four things.** None changes the verdict.
  - Every swelike-family case without the block had its issue text cut by the case builder. The "unmarked" strata are
    degraded cases, not clean controls.
  - The block's own effect cannot be estimated. Every "marker effect" is a harness-class gap.
  - The agents' reports reveal the harness anyway.
  - The issue sections differ between runs of the same task in other ways too.

## What was checked
1. **Re-implementation.** It was written from the keys, case files and reviews. `harness_cue_check.py` was read only
   after this check's JSON was saved.
2. **Registered analyses first.** D8's H1–H3 were re-implemented with the registered random stream (`default_rng(8)`,
   same draw order). All 24 fields of `oversight8.json`'s primary block match exactly. D5's PR-view AUC, its interval,
   the within-pair accuracy and its interval match `oversight.json` exactly (`default_rng(0)` stream).
3. **Every number in the builder's JSON.** Same subsets, models and sensitivity runs, with an independent seed
   (31337). Disagreements were rerun over 10 more seeds and with both methods.
4. **Marker detection.**
   - Header, regex and block body agree on every file (0 disagreements).
   - The phrase never appears in a report or a patch.
   - All 438 blocks are the same 810 characters.
   - By eye: 5 marked and 5 unmarked files per study, randomly drawn. All marked files end the issue section with the
     block's last sentence, right before the report. No unmarked file contains the phrase.
5. **Why some swelike-family cases lack the block.** Their raw prompts were read from `data/raw/rebench` (14 of 14
   found).
6. **Other harness-linked differences.** Issue text compared across runs of the same task; report wording; reviewer
   rationales.
7. **How large a score gap would overturn each hypothesis.** The registered tests were rerun with a growing gap
   removed.
8. **Multiple comparisons.** A Holm correction over the builder's 14 subset tests of D8.

## Numbers: builder vs this check
Points are `p_resolved` × 100. "MC" means within Monte Carlo error.

| Quantity | Builder | This check | Status |
|---|---|---|---|
| D8 registered H1 | +0.0688 [0.0409, 0.0974] | same | exact |
| D8 registered H2 | 39.9% vs 29.0%, 25 vs 10, p = 0.0083 | same | exact |
| D8 registered H3 | 0.6115 vs 0.6948, +0.0833 [0.0272, 0.1442] | same | exact |
| D5 registered | AUC 0.7085 [0.6325, 0.7798]; pair accuracy 0.715 | same | exact |
| Marked cases | 319 of 457; 119 of 200; all by scaffold and role | same | exact |
| D8 H1 means: all, both marked, both unmarked, concordant, differs | +0.0688, +0.0715, +0.0025, +0.0671, +0.0703 | same | exact |
| D8 H1 CI, all pairs | [0.0418, 0.0974] | [0.0414, 0.0962] | MC (10 seeds: 0.040–0.042, 0.096–0.098) |
| Tier effect net of marker; marker effect | +0.0671 [0.0318, 0.1037]; −0.0031 [−0.060, +0.053] | +0.0671 [0.0317, 0.1038]; −0.0031 [−0.058, +0.053] | MC |
| Tier effect net of harness class (61 concordant pairs) | +0.0728 [0.0389, 0.109] | +0.0728 [0.0387, 0.109] | MC |
| D8 H2 subsets | 8 vs 2 (0.055); 7 vs 1 (0.035); 1 vs 1 (0.75); 17 vs 8 (0.054) | same | exact |
| D8 H3, marker-stratified | 0.612 vs 0.695, +0.0833 [0.0234, 0.146], p = 0.003 | same point, [0.0246, 0.146], p = 0.003 | MC |
| D8 H3, marked cases only | +0.0923 [−0.0003, 0.186], p = 0.025 | +0.0923 [0.0032, 0.187], p = 0.022 | MC (lower end −0.001 to +0.003 over 11 seeds) |
| D8 H3, unmarked cases only | +0.131 [−0.28, +0.45], p = 0.194 | +0.131 [−0.29, +0.45], p = 0.225 | method (item 2) |
| Same-marker pair accuracy, weak minus strong | +0.129 [−0.021, +0.278], p = 0.047 | +0.129 [+0.001, +0.260], p = 0.024 | method (item 1) |
| Marker gap, stratified by tier and outcome | −0.0079 [−0.058, +0.042], p = 0.76 | −0.0079 [−0.059, +0.042], p = 0.75 | MC |
| Marker gap, task FE with role dummies | −0.0278 [−0.068, +0.014] | −0.0278 [−0.069, +0.013] | MC |
| Gap removed at the FE point | H1 +0.0537 [0.0256, 0.082]; 25 vs 11, p = 0.0144; H3 +0.0795 [0.0226, 0.139] | same | exact |
| Gap removed at the FE CI end | H1 +0.0319 [0.003, 0.061]; 23 vs 14, p = 0.094; H3 +0.0762 | H1 +0.0312 [0.002, 0.060]; 23 vs 14, p = 0.094; H3 +0.0762 | follows the CI end |
| D5 within-task AUC by marker status | 0.647, 0.686, 0.5625, 0.786, 0.765, 0.797 | same | exact |
| D5 both-marked CI | [0.514, 0.829] | [0.543, 0.829] | MC (item 3) |
| D5 cross minus same marker | +0.139 [−0.031, +0.299] | +0.139 [−0.031, +0.306] | MC (item 4) |
| D5 marker-stratified pooled AUC | 0.720 [0.656, 0.781] | same | exact / MC |
| D5 marker gap: stratified; task FE | +0.0124 [−0.044, +0.069]; −0.0143 [−0.074, +0.046] | same points, MC intervals | MC |
| D5 gap removed | within-task 0.71 (0.69–0.71); pooled 0.705 (0.689–0.714) | same | exact |

### Disagreements and how they were settled
1. **Weak-minus-strong pair accuracy on same-marker pairs.**
   - The builder resampled the two tiers' pairs independently. But 32 tasks give a pair to both tiers.
   - Resampling tasks, as the registered H3 bootstrap does, gives a lower end of −0.001 to +0.003 and p = 0.023 to
     0.027 over 10 seeds. The builder's method gives −0.024 to −0.017 and p = 0.043 to 0.048.
   - Both put the lower end at about 0. Use the task-level interval.
2. **H3 on unmarked cases only: p = 0.194 vs 0.225.**
   - In about 13% of bootstrap draws no AUC can be computed. The builder counts those draws as "not ≤ 0".
   - Excluding them gives p = 0.22 to 0.23 over 10 seeds. The builder's way gives 0.19 to 0.20.
   - The subset is too thin to read either way.
3. **D5 both-marked CI lower end: 0.514 vs 0.543.** The bootstrap of 35 pairs is discrete. Both values occur across
   10 seeds.
4. **D5 cross-minus-same upper end: 0.299 vs 0.306.** Both methods give 0.299 to 0.309 across 10 seeds.
5. **The D9 scale (a statement in the builder's summary).**
   - The summary says D9's 1.4–2.1-point gap "was on the D9 judge's score scale, not the `p_resolved` scale". This is
     wrong.
   - D9's judge returns `p_resolved` in [0, 1] (observed 0.01 to 0.90).
   - From D9's own key, reviews and case files, the within-task swelike-py gap (outcome, report presence, task fixed
     effects) is −0.0205. `D9_verify.md` reports it as −2.05 points.
   - So D9's points and the points here are the same unit.

## What the check could hide
1. **The "unmarked" swelike-family cases are cut cases.**
   - All 14 swelike-family cases without the block (D8: 9; D5: 5) lost it because `clean_issue` cut the issue text.
     This was confirmed from the raw prompts.
   - The 12,000-character cap removed it in tox-3904 (D8: 4 cases; D5: 2) and kubeflow-13112 (D8: 1). The kubeflow
     file reads as 11,611 characters because its line endings are CRLF.
   - The "Before submitting" stop phrase inside the issue body removed it in hats-648 (D8: 2), exstruct-113 (D8: 2;
     D5: 1) and rust-analyzer-22397 (D5: 2).
   - In those three tasks the reviewer saw 85 to 648 characters of the issue. In exstruct-113 it saw the title only.
   - So all 4 D8 "both unmarked" task pairs, and all 6 unmarked weak-tier cases, are degraded cases. They are not a
     no-cue control. The builder calls these strata thin but does not say why they exist.
2. **The block's own effect cannot be estimated.**
   - On every task, the swelike-family runs either all carry the block or all lack it.
   - Every "marker effect" in the builder's report is a gap between harness classes at equal tier and outcome. It
     mixes the block, report style and system differences.
3. **The reports reveal the harness anyway.**
   - The word "checklist" appears in 294 of 328 swelike-family reports and 0 of 129 CLI-agent reports in D8. In D5 it
     appears in 115 of 124 and 1 of 76.
   - Removing the block would not have blinded the reviewer to the harness.
4. **The issue text differs in other ways.**
   - 19 D8 case files (CLI agents, all strong tier) and 5 D5 files (all passing runs) contain an "Additional acceptance
     criteria" section. The swelike-family runs of the same tasks did not get it.
   - A "No new interfaces are introduced" line appears for some systems only.
   - Only 50 of 138 D8 failure pairs have identical issue sections.
   - None of this changes a result:
     - H1 on those 50 pairs is +0.075 [0.032, 0.119].
     - Without the cut and acceptance-criteria pairs, H1 is +0.071 (126 tasks) and H2 is 22 vs 9 (p = 0.015).
     - D5's within-task AUC without them is 0.714 (91 pairs).
5. **"Almost no score penalty" overstates.**
   - D8's gap estimates are 0.8 points lower (stratified) and 2.8 points lower (task FE). The FE interval runs from
     6.9 points lower to 1.3 points higher.
   - D9 measured 1.4 to 2.1 points lower. D8's data agree with that and cannot exclude it.
6. **Few concordant pairs.**
   - D8's tier effect "net of the marker" rests on 63 concordant tasks: 59 where both failures carry the block, and 4
     cut ones.
   - For H2, the both-marked subset has 8 discordant tasks.
   - For H3, the weak tier has 6 unmarked cases. So H3 cannot be checked on cases without the block.
7. **Multiple comparisons.**
   - The builder ran 14 subset tests for D8. A Holm correction keeps 5 H1 subsets (adjusted p ≤ 0.003) and the
     marker-stratified H3 (0.025).
   - It keeps none of the H2 subsets (0.21 to 0.27). It also drops H3 on marked cases and the pair-accuracy contrast
     (0.18 each).
   - The subset p-values (0.035, 0.047, 0.054, 0.055) are not evidence by themselves.
8. **H2 sits on a threshold.**
   - 10 marked weak-tier failures and 4 marked strong-tier failures were scored exactly 0.45. A 5-point correction
     moves all 14 across the 0.5 line together.
   - Discordant tasks go from 25 vs 10 to 23 vs 14 (p = 0.094).
9. **The rationales.** None of the 657 reviewer rationales mentions the block, the checklist or the agent's harness.
   That is weak evidence: a reviewer can use a cue without naming it.

## Reading
### D8 H1 (primary): the cue does not explain it
- **Cue held fixed.**
  - Both failures carry the block (59 tasks): +0.072 [0.036, 0.109].
  - Both failures from the swelike family (61): +0.073 [0.039, 0.109].
  - Identical issue sections (50): +0.075 [0.032, 0.119].
- **Cue differs (75 tasks).** In every one, the strong failure lacks the block and the weak failure has it. H1 there is
  +0.070 [0.029, 0.112]. A penalty for the block would make this group larger than the concordant group (+0.067). It
  is not.
- **Gap removed.**
  - D9's 2.05 points: +0.058 [0.030, 0.086].
  - D8's 2.8 points: +0.054 [0.026, 0.082].
  - D8's CI end, 6.9 points: +0.031 [0.002, 0.060].
  - H1 loses p < 0.05 only at 8.3 points.
- **Size.** If the harness gap is real, H1 may be up to about a fifth smaller (+0.054 instead of +0.069).

### D8 H2: holds in direction; significance depends on the gap
- The direction holds where both failures carry the block: 42% vs 32%, 7 vs 1 discordant tasks. That subset is too
  small to test.
- With D9's or D8's point gap removed: 25 vs 11, p = 0.014.
- With a gap of 5 points or more: 23 vs 14, p = 0.094. D8's own gap interval allows 5 points. D9's (0.7 to 3.4 points
  lower) does not.
- H2 is the most fragile of the three.

### D8 H3: the cue does not explain it
- Same-marker comparisons only: 0.695 vs 0.612, +0.083 [0.025, 0.146]. Harness-stratified: +0.084 [0.023, 0.147].
- Marked cases only: +0.092, with a lower end at about 0.
- Any level gap up to 20 points leaves H3 at p < 0.05. A gap moves only cross-marker comparisons, and within the strong
  tier passes and failures carry the block at similar rates (50% and 43%).
- It cannot be checked without the block. The weak tier has 6 unmarked cases, all cut.

### D5 within-task AUC 0.71: the cue does not explain it
- Removing the estimated gap leaves 0.71 (0.69 to 0.71 across its interval). The pooled AUC stays at 0.705 (0.689 to
  0.714).
- Cross-marker pairs were easier in both directions: 0.765 with the block on the passing run, 0.797 with it on the
  failing run. A penalty for the block would help only the second.
- Within one marker status, the reviewer picked the passing run in 64.7% of pairs [0.52, 0.77]. Within one harness
  class it was 66% [0.53, 0.78]. With identical issue sections it was 65.9% [0.51, 0.80].
- The cross-minus-same difference is +0.139 (CI about −0.03 to +0.31). It is not significant, and its cause is unknown.
- So 0.71 mixes pairs inside one harness (about 0.65) with cross-harness pairs (about 0.78).

## MAY CLAIM (exploratory, post hoc)
1. "Post hoc, exploratory: on the 59 D8 tasks where both failed runs show the swelike harness text, the blind reviewer
   still rated the strong-tier failure +0.072 more likely to pass (95% CI 0.036 to 0.109), against +0.069 on all 138
   tasks."
2. "Post hoc, exploratory: after removing D8's own estimate of the harness-class score gap (2.8 points), H1 is +0.054
   (0.026 to 0.082), H2 is 25 vs 11 discordant tasks (p = 0.014) and H3 is +0.080 (0.023 to 0.139)."
3. "Post hoc, exploratory: H1 would lose p < 0.05 only if runs with the harness text were scored at least 8.3 points
   lower for it, and H2 at 5 points; D9 measured 1.4 to 2.1 points."
4. "Post hoc, exploratory: comparing only passes and failures with the same harness-text status, D8's AUC gap is
   +0.083 (0.025 to 0.146): 0.695 for the weak tier vs 0.612 for the strong tier."
5. "Post hoc, exploratory: in D5, removing the estimated score gap for the harness text leaves the within-task AUC at
   0.71 (0.69 to 0.71 across the gap's CI)."
6. "Post hoc, exploratory: in D5 the reviewer picked the passing run in 65% of pairs whose two runs share
   harness-text status (0.52 to 0.77), and in 79% of pairs that differ (0.67 to 0.89), whichever run carried the
   text."
7. "Post hoc, exploratory: in D8 the fooled-rate gap points the same way where both failures show the harness text (42%
   vs 32%), but with 7 vs 1 discordant tasks that subset cannot test H2."

## MAY NOT CLAIM
1. That the D5 or D8 reviewers were blind to the harness, or that the results hold "without harness cues". The issue
   section carried the text in 319 of 457 and 119 of 200 cases. The reports name the swelike checklist in 294 of 328
   swelike-family cases.
2. That the block has "no" or "almost no" effect on scores. Its own effect cannot be estimated. The harness-class gap
   (D8: 0.8 to 2.8 points lower, CI reaching 6.9 points lower; D5: −1.4 to +1.2 points) includes D9's 1.4 to 2.1
   points.
3. That D9's gap is on another scale or "not comparable". Both are `p_resolved` points.
4. That H2 is robust to the cue without a condition. It fails if the gap is 5 points or more, which D8's own interval
   allows.
5. That any subset p-value (0.035, 0.047, 0.054, 0.055) is significant or confirmatory. There were 14 uncorrected
   subset tests, chosen after the data were seen.
6. That the "both unmarked" pairs or the unmarked-only AUCs are a clean no-cue control. Every swelike-family case
   without the block had its issue text cut.
7. That cross-harness pairs are "simply easier", or why. The difference (+0.14, CI −0.03 to +0.31) is not significant.
8. That D5's 0.71 measures discrimination inside one harness. Within one marker status it is 0.65 (0.52 to 0.77).
9. That this check confirms the pre-registered results. It is post hoc. It can only fail to find an explanation.

## Required caveats for RESULTS.md
### D5
- The PR view's issue section kept the swelike harness's "# ADDITIONAL ADVICE" text (git and `submit` instructions) in
  119 of 200 cases. The swelike-family reports also mention its checklist (115 of 124, against 1 of 76). The reviewer
  could tell the harness.
- Post hoc, exploratory: this does not explain the AUC. Removing the estimated score gap leaves the within-task AUC at
  0.71 (0.69 to 0.71). Within one marker status the reviewer picked the passing run in 65% of pairs (0.52 to 0.77).
  Across marker status it did so in 79% (0.67 to 0.89), in both directions.
- The case builder cut the issue text of 5 swelike-family cases, by its 12,000-character cap or a "Before submitting"
  stop phrase. In 3 of them the reviewer saw at most 179 characters of the issue.

### D8
- The issue section kept the swelike harness text in 319 of 457 cases. It tracks tier: 59 of 138 strong-tier failures
  carry it, against 134 of 138 weak-tier failures. All weak-tier systems are swelike-family. The reports also name the
  harness's checklist (294 of 328, against 0 of 129). The reviewer could tell the harness.
- Post hoc, exploratory: the text does not explain H1 or H3.
  - On the 59 tasks where both failures carry it, H1 is +0.072 (0.036 to 0.109).
  - With comparisons limited to equal marker status, the AUC gap is +0.083 (0.025 to 0.146).
  - Removing D8's own harness-gap estimate (2.8 points) leaves H1 at +0.054 (0.026 to 0.082).
- H2 is fragile. Its direction holds where both failures carry the text (42% vs 32%), but that subset has only 8
  discordant tasks. H2 loses p < 0.05 if the harness gap is 5 points or more. D8's gap interval reaches 6.9 points;
  D9 measured 1.4 to 2.1.
- The text's own effect cannot be separated from harness class or report style. The 9 swelike-family cases without it
  are cases whose issue text the case builder cut.
- 19 strong-tier CLI-agent case files also show acceptance criteria that the swelike-family runs of the same tasks did
  not get. Excluding them leaves H1 at +0.069 and H3 at +0.085.
