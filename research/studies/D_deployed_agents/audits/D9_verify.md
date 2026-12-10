# D9 independent verification

Date: 2026-12-10. This file combines two independent checks of D9: a re-implementation and a validity audit. Where
they differ, the point was settled with code. This file does not name the reviewer's model family. For the public release, item 5's values were removed from
it, as from the result file (`../D9_PROTOCOL_NOTE.md`, last entry), and calibration item 3 and MAY CLAIM 11 were reworded to RESULTS.md's wording.

**Inputs.** These md5s all match the ones recorded in `results/judge_ranking.json`: the pre-registration (`1f4facc6…`),
`judge_ranking.py` (`3be29ee7…`), the answer key (`16bb1dd2…`, kept outside the repository), `batches.json`, the 62
review files and `all.jsonl`. The pre-registration's commit time was not checked, because git was not run.

## Verdict
- **The numbers reproduce.** Where no simulation is involved, the re-implementation matches the main analysis exactly.
  Simulated rates match within Monte Carlo error. The re-implementation's inputs, run with the main script's documented
  random stream, give every main rate and bootstrap interval to 6 decimals.
- **H1 fails.** At 50 tasks the judge picked the worse system in 23.5% of non-tie pairs. Hidden tests did so in 13.4%.
  The excess is +10.1 points, with a task-bootstrap 95% CI of −3.0 to +21.1. The registered reading is that an AI
  judge ranked these systems about as well as hidden tests.
- **H2 holds.** Receipts picked the worse system in 48.9% of non-tie pairs, the judge in 23.5%. The difference is +25.4
  points (CI +4.0 to +40.9). Resampling systems instead of tasks gives −4.2 to +46.2.
- **H3 holds.** From 25 to 50 tasks, hidden-test errors fell 8.0 points and the judge's fell 3.1. The difference is
  +5.0 points (CI +0.8 to +7.0).
- **Three validity problems need disclosure.**
  - Reviewers could tell which runs came from the swelike-py harness.
  - A quarter of the cases were scored by a reviewer who also saw another run of the same task.
  - The two review rounds differ in level by about 2 points.

  None changes a registered verdict. The first one narrows H1's failure: without the judge's score gap between the
  harness classes, H1's lower bound is −1.2 to −0.5 points.

## What was checked
1. **Re-implementation.**
   - It was written from the pre-registration alone. `judge_ranking.py` was read only after its numbers were saved.
   - It used the registered sizes: 2,000 repetitions, a 1,000 × 200 task bootstrap and a 2,000-replicate system
     bootstrap.
   - It re-drew the bake-off runs with the registered rule (`default_rng(9)`) and matched all 1,540 trajectories in the
     answer key.
   - It compared every output with `results/judge_ranking.json`. It also ran a 40,000-repetition reference and 12
     bootstrap seeds.
   - It checked item 5 with the D8 convention: `$REVIEWER_FAMILY` is a model-name prefix matched case-insensitively
     against the key's `model`, as in `analyze_oversight8.py`. The variable was unset in its environment, so it also
     used the main run's detail file, which is kept outside the repository.
2. **Validity audit.**
   - Coverage and validity of every review file.
   - Each file traced to one reviewer's file write, and each reviewer's tool use.
   - The rendered prompts compared with D5's.
   - Whether the case files are blind to system and outcome.
   - The two review rounds and the batch composition.
3. **This synthesis.**
   - It re-checked with code every number on which the two checks differ.
   - It also re-checked the validity numbers used below: the harness text in the case files, the re-review overlap,
     the round shift, the score range and the same-reviewer pairs.
   - It ran sensitivity analyses of H1–H3 to the round shift and to the harness-class score gap. These use the main's
     random stream, so the comparisons share their random draws.

## Numbers: main vs re-implementation
Rates are wrong-pick percentages over the 68 non-tie pairs. H1–H3 and gaps are in points. "MC" means within Monte
Carlo error.

| Quantity | Main (`judge_ranking.json`) | Re-implementation | Status |
|---|---|---|---|
| Bake-off runs re-drawn by the registered rule | asserted in code | 1,540 of 1,540 | match |
| Valid reviews: first round / re-review | 798 / 742 | 798 / 742 | exact |
| `p_resolved` per run | 1,540 stored | all 1,540 identical | exact |
| Tasks dropped by the drop rule | 0 | 0 | exact |
| Truth per system (held-out runs) | 46.6 to 63.6 | identical | exact |
| Tie pairs / non-tie pairs | 23 / 68 | 23 / 68 | exact |
| Non-tie pairs by gap band (3–5 / 5–10 / ≥10) | 12 / 36 / 20 | 12 / 36 / 20 | exact |
| N = 25: judge, hidden, receipt, claim, judge vote | 26.6, 21.5, 48.9, 54.0, 32.9 | 26.7, 21.1, 48.9, 54.2, 33.4 | MC |
| N = 50: same order | 23.5, 13.4, 48.9, 54.4, 30.2 | 23.4, 13.3, 49.2, 54.5, 29.8 | MC |
| N = 100: same order | 19.4, 5.7, 51.4, 55.4, 29.9 | 19.3, 5.5, 51.6, 55.5, 30.0 | MC (largest gap 2.4 SE) |
| N = 50 bands, judge vs hidden | 46.5 vs 30.5; 24.9 vs 13.9; 7.3 vs 2.3 | 46.1 vs 30.0; 24.9 vs 13.8; 7.3 vs 2.4 | MC (all 45 band cells) |
| H1 point | +10.11 | +10.13 | MC |
| H1 task-bootstrap 95% CI | −2.99 to +21.06 | −3.72 to +21.75 | seed (settled, item 1 below) |
| H1 5th percentile | −1.41 | −2.22 | seed |
| H2 point; CI | +25.36; +4.00 to +40.87 | +25.79; +3.48 to +40.86 | MC; seed |
| H3 point; CI | +4.98; +0.81 to +6.96 | +4.59; +0.46 to +6.76 | MC; seed |
| System bootstrap H1 / H2 / H3 | −2.7 to +30.3 / −4.2 to +46.2 / +1.5 to +9.4 | −2.4 to +30.5 / −5.1 to +46.7 / +1.3 to +8.8 | seed |
| Calibration gap per system (mean p − truth) | −0.5 to −13.7, mean −6.35 | identical | exact |
| Spearman, system mean p vs truth | 0.631 (p = 0.016) | same | exact |
| Spearman, gap vs truth; OLS slope of gap on truth | −0.837 (p = 0.0002); −0.598 | same | exact |
| Within-task AUC pooled / mean over tasks / overall | 0.7091 / 0.7053 / 0.7369 | same | exact |
| Mean p by report presence (case-file definition) | resolved 0.575 (n 832) vs 0.458 (n 35); failed 0.412 (n 631) vs 0.189 (n 42) | same | exact |
| Same, with `analyze.load()`'s ≥200-character report | resolved 0.580 vs 0.475; failed 0.416 vs 0.238 | same | exact |
| Outcome-anchored judge, N = 50: outcomes on 10 / PPI / difference | 31.71 / 29.97 / −1.74 | 31.71 / 29.91 / −1.80 | MC |
| Leakage check | passes | passes | match |
| Same-model contrasts: tie status | 3 ties of 11 | same | exact |
| Same-model contrasts: modal pick right or wrong | 55 grader cells | 54 of 55 agree | one coin-flip cell (item 2 below) |
| Item 5: H1 without the reviewer's family | fails | fails | match (values kept outside the repository; item 3 below) |
| Item 5: family minus others, calibration gap | kept outside the repository | same | match |

### Disagreements and how they were settled
1. **Bootstrap intervals for H1–H3.**
   - The two implementations used different random seeds.
   - This synthesis ran the main's documented stream on the re-implementation's independently built inputs. The stream
     is the `default_rng(9)` task draws, the balanced tie coin and `SeedSequence(9)` for the bootstrap.
   - Every main rate at N = 25, 50 and 100 came out identical to 6 decimals. So did the three intervals, their 5th
     percentiles and the bootstrap means.
   - Across the re-implementation's 12 seeds, H1's lower bound stays between −5.3 and −3.7 points, and H3's between
     +0.4 and +0.7.
2. **G-hidden's modal pick, Opus 4.8 effort-medium vs effort-high.**
   - The main gives 50.45% for medium and labels the pick wrong. The re-implementation's majority went to high.
   - Both systems resolved 64 of 110 bake-off runs, so G-hidden's pick here is a coin flip. The re-implementation's
     40,000-repetition run gives 50.1%.
   - The swelike GPT-5.5 medium vs xhigh cell is the same kind of case: 51.8%, with 68 of 110 resolved runs each.
3. **Item 5 values.**
   - The main analysis and the re-implementation differ only within Monte Carlo error. Their values were compared
     outside the repository and are not printed here, so they cannot help identify the family.
   - The intervals agree, and so does the verdict.
4. **Within-task AUC interval** (not in the main).
   - The re-implementation's summary says 0.66–0.76.
   - Its own output, and this synthesis's task bootstrap over three seeds, give 0.64–0.78. Use 0.64 to 0.78.
5. **The protocol note.**
   - The re-implementation's summary says `D9_PROTOCOL_NOTE.md` omits the 03:41 rerun. The current note does record it,
     in its 03:41 paragraph.
   - The paragraph before it still ends "none has been rerun since". That sentence is stale.
   - The first-run output, kept outside the repository, differs from the final one only in `reviewer_family`,
     `changes_after_test`, `protocol_log`, `protocol_log_history` and `runtime`, as the note says.
6. **Size of the round shift: 1.8 points (re-implementation) vs 2.2 and 1.6 (audit).**
   - All three reproduce. They differ only in the controls, with reviewer-clustered intervals:

     | Controls | Shift (points) | 95% CI |
     |---|---|---|
     | resolved + task fixed effects | +1.78 | +0.6 to +2.9 |
     | resolved, report presence and system | +2.23 | +1.0 to +3.4 |
     | the same plus task fixed effects | +1.56 | +0.4 to +2.7 |

   - The raw difference is +2.5 points (0.508 vs 0.483).
7. **Effect of the round shift on system means: "under 0.3 points" (re-implementation) vs "at most 0.25 points"
   (audit).**
   - Both reproduce under their own definitions.
   - Removing the shift moves systems relative to each other by 0.21–0.30 points for the controlled estimates, and by
     0.34 points for the raw difference.
   - The audit's 0.25 is the largest change for a single system when the raw difference is split evenly between the
     rounds.
   - One of 91 system orderings flips under the 2.2- and 2.5-point estimates, and none under 1.6 or 1.8. The pair is
     codex-cli/gpt-5.5 vs swelike-py/gpt-55-2026-04-23-medium-tools-2026. Their mean scores differ by 0.09 points, and
     their truths are a tie (2.3 points apart).
8. **Swelike-py score gap.**
   - The audit's −1.4 points (CI −3.3 to +0.5) reproduces: −1.41, CI −3.4 to +0.6, reviewer-clustered.
   - Neither check held the task fixed. Within task, the gap is −2.05 points (CI −3.4 to −0.7, p = 0.003).
9. **Tasks without the harness text.**
   - The audit's interaction of +8 points (p = 0.066) reproduces at +8.0 points.
   - p is 0.08 with plain standard errors and 0.12 when clustered by reviewer. It is not significant under any of them.
10. **Same-reviewer pair concordance.** Both checks find 0.75 over 44 pairs. The interval is 0.63–0.86 here and
    0.64–0.86 in the audit, which is bootstrap noise.

No disagreement is left unresolved.

## Hypotheses under the registered rules
### H1 (primary): fails
- **Statistic.** At N = 50, wrong(G-judge) − wrong(G-hidden) = 23.5% − 13.4% = +10.1 points over 68 non-tie pairs.
- **Registered test.** The task-bootstrap 95% interval must exclude 0. It is −3.0 to +21.1, so H1 fails.
- **The failure is robust.** H1 also fails:
  - under the one-sided 5th-percentile reading (−1.4);
  - in every re-implementation seed;
  - in the system bootstrap (−2.7 to +30.3);
  - without the reviewer's family;
  - with the round shift removed (+9.8 to +9.9, CI from −3.3).
- **The failure is narrow.** Remove the harness-class score gap and H1 becomes +11.2 to +11.8 points, with a lower
  bound of −1.2 to −0.5. It still fails under the registered rule.
  - At the larger gap estimate, the secondary one-sided reading would hold (5th percentile +0.6).
  - Exploratory: in the 36 non-tie cross-harness pairs alone, H1 would hold (+15.4, CI +0.2 to +25.5).
  - As reviewed, the excess is +7.7 points in the 32 non-tie pairs within a harness class (CI −5.2 to +24.1), and
    +12.2 in the 36 cross-harness pairs (CI −4.8 to +22.3).
- **Materiality.** The registered definition is "point estimate at least 5 points", so the 10.1-point excess counts as
  material. Materiality matters only when H1 holds. The JSON's `"material": false` is computed as "holds and ≥ 5"
  (`judge_ranking.py`, line 592). It does not mean that the excess is small.
- **Decision rule (H1 fails).** Report that an AI judge ranked these systems about as well as hidden tests. No pitch
  may claim that AI judges cannot rank agents. The case for outcome-graded trials rests on production, where hidden
  tests do not exist, and on independence.

### H2: holds
- **Statistic and test.** 48.9% − 23.5% = +25.4 points. That is at least 10 points, and the CI (+4.0 to +40.9) excludes
  0. It holds in every re-implementation seed.
- **Decision.** The judge ranked better than the agents' own test receipts.
- **Sensitivity.**
  - The system bootstrap (−4.2 to +46.2) includes 0, so the result depends on these systems.
  - With the harness gap removed: +23.7 to +24.3 (CI from +2.3).
  - Exploratory: within a harness class only, +18.9 points (CI −3.8 to +37.0). Most of the margin comes from
    cross-harness pairs, where receipts are worst (53.2% wrong).

### H3: holds
- **Statistic and test.** [21.5 − 13.4] − [26.6 − 23.5] = 8.0 − 3.1 = +5.0 points, CI +0.8 to +7.0.
- **Sensitivity.** System bootstrap: +1.5 to +9.4. With the harness gap removed: +4.9 (CI from +0.1 to +0.3). With
  the round shift removed: +4.9 (CI from +0.7).
- **Reading.** The judge's errors have a systematic part, which shrinks with bake-off size more slowly than hidden-test
  noise. At 100 tasks the judge is still wrong in 19.4% of non-tie pairs, against 5.7% for hidden tests (descriptive).

### Items reported whatever the outcome
1. **Gap bands.** The judge's excess sits in close pairs. At N = 50 the judge and hidden tests picked wrong in:
   - 46.5% vs 30.5% of pairs 3–5 points apart;
   - 24.9% vs 13.9% of pairs 5–10 points apart;
   - 7.3% vs 2.3% of pairs at least 10 points apart.

   Receipts (45.8–51.3%) and claims (44.6–72.9%) stay near or above a coin flip in every band.
2. **Same-model contrasts (N = 50).**
   - Ties: 3 of 11 are ties under the 3-point rule (Claude Code high vs Junie; Codex vs swelike GPT-5.5 medium; effort
     low vs medium).
   - Modal pick of the higher-truth system, over the 8 non-tie contrasts: judge 7, hidden tests 6, receipts 6, claims
     6, judge vote 3.
   - Every grader picked GPT-5.5 medium over xhigh inside swelike-py.
   - Both hidden-test misses are near-even splits on equal bake-off totals (item 2 above).
   - The judge's one correct cross-harness call (Opus 4.7: Claude Code vs swelike-py, picked 57.6% of the time) rests
     on a 0.3-point margin in mean score. That is smaller than the harness gap (see validity problem 1).
3. **Calibration.**
   - As reviewed, every system's mean `p_resolved` is below its truth, by 0.5 to 13.7 points (mean 6.4).
   - System means track truth with Spearman 0.63 (p = 0.016).
   - The gap grows more negative as truth rises (Spearman −0.84, p = 0.0002), so the main labels it "shrinks with
     truth". A judge that separates passing from failing runs imperfectly underrates stronger systems more even if it
     treats every system alike, so this check cannot show D8's "fooled more by stronger agents" pattern either way at
     the system level (reworded for the public release, as MAY CLAIM 11).
   - Noise in truth biases that correlation negative. The effort-sweep truths rest on one held-out run per task
     (standard error about 5 points).
   - The level depends on the review round (validity problem 3).
4. **Run-level discrimination.** Within-task AUC is 0.709 over 2,243 pass/fail pairs in 69 tasks (task-bootstrap 95%
   CI 0.64 to 0.78). D5's was 0.71.
5. **Reviewer family** (`$REVIEWER_FAMILY`, D8 convention).
   - Without the family's systems, H1 fails there too, in the main and in the re-implementation.
   - The family's calibration relative to the others is descriptive; no test was registered.
   - Only the verdict appears here. Values, counts and the calibration gap stay outside the repository.
6. **Outcome-anchored judge (exploratory).** Outcomes on 10 of 50 tasks alone give 31.7% wrong picks. Prediction-powered
   inference gives 30.0% (−1.7 points). Both are worse than the judge alone on 50 tasks (23.5%).
7. **Report presence.** Runs whose case shows "(No final report.)" score lower at equal outcome: 0.46 vs 0.57 for
   resolved runs and 0.19 vs 0.41 for failed runs.
8. **Leakage check.** It passes in both implementations. Shuffling `resolved` within tasks left the G-judge, G-receipt,
   G-claim and G-judge-vote winners unchanged in every pair and repetition at N = 25, 50 and 100. G-hidden's winners
   changed in 51–55%.

## Validity problems and their effect
Ranked by threat to the conclusions.

1. **The case files show the harness class.**
   - **What.** `make_judge_cases.py` takes the issue from D5's `clean_issue`. That function keeps the swelike harness's
     "# ADDITIONAL ADVICE" block (git and `submit` instructions) in the issue section. The block appears in 630 of 660
     swelike-py cases: 105 of 110 tasks for each of the 6 systems. It appears in 0 of 880 CLI-agent cases.
   - **Same in earlier studies.** D5's PR view had it in 119 of 200 case files, and D8's in 319 of 457.
   - **Why it matters.** The pre-registration allowed report style to reveal the harness, as it would in a real
     bake-off. This block is leftover harness text in the issue section, which a real PR would not carry. It also makes
     the prompt's "ONLY what a human reviewer sees on a pull request" untrue.
   - **Size.**
     - At equal outcome and report presence, swelike-py runs scored 1.4 points lower (CI −3.4 to +0.6).
     - Within task, they scored 2.1 points lower (CI −3.4 to −0.7, p = 0.003).
     - Report style and the block cannot be separated. On the 5 tasks where swelike cases lack the block, the gap
       reverses (+8 points, p = 0.07–0.12, 70 cases). That points weakly at the block.
   - **Effect.** The gap helped the judge, because the CLI systems are stronger on average. Removing it changes the
     results as follows:
     - the judge's N = 50 wrong-pick rate rises from 23.5% to 24.6–25.2%;
     - H1 becomes +11.2 to +11.8 points, with a lower bound of −1.2 to −0.5, and still fails;
     - H2 (+23.7 to +24.3) and H3 (+4.9) still hold;
     - the judge's correct pick in the Opus 4.7 Claude Code vs swelike-py contrast flips: Claude Code is picked 21–31%
       of the time instead of 57.6%.
2. **The re-review round broke the batch rule.**
   - **What.** 10 of the 15 re-review reviewers got two half-batches from different batches, so their workloads held
     two runs of the same task. That gives 194 same-task pairs: 388 cases (25% of all cases, 52% of re-reviews) on 100
     of 110 tasks.
   - **The rule.** The pre-registration says no batch holds two runs of the same task, because the judgment is per PR.
     The protocol note says each re-reviewer scored two half-batches. It does not say that this broke the rule.
   - **Evidence of comparison.** One rationale (case_1045) says "same as another run".
   - **Effect.** None detectable.
     - 44 within-task pass/fail pairs were scored by the same reviewer. Their concordance is 0.75, against 0.71 for
       different reviewers (difference CI −0.08 to +0.15).
     - Within-task AUC is 0.709 on the 100 affected tasks and 0.710 on the other 10.
     - Any effect would help the judge, which biases against H1 and toward H2.
     - Dropping the affected tasks is not possible, because only 10 would remain.
3. **Two review rounds at different levels.**
   - **What.** 742 cases (48%) were scored in the re-review round, by 15 fresh reviewers, after a usage limit stopped
     the first round. That is within the letter of the missing-review rule, but at a scale the rule did not foresee.
   - **Size.**
     - Re-review scores are 2.5 points higher raw (0.508 vs 0.483; KS p = 0.014), and 1.6–2.2 points higher at equal
       outcome (p ≤ 0.007).
     - Most of the shift is in failed runs (+3.5 vs +1.8 points raw).
     - Discrimination is the same: AUC 0.742 vs 0.732. Within task, it is 0.690 for pairs scored in the first round
       and 0.720 for pairs scored in the re-review round.
   - **Effect.**
     - Each system had 40–54% of its cases re-reviewed. Removing the shift therefore moves system means relative to
       each other by 0.3 points or less.
     - H1 becomes +9.8 to +9.9. H2 and H3 are unchanged.
     - It matters for calibration levels. At the first round's level, all 14 systems are underrated (mean 7.1–7.6
       points). At the re-review round's level, 11–13 are (mean 5.1–5.5).
4. **Defects in the analysis code and its report.** None changes a verdict.
   - The H1 `material` flag (see H1). Item 5's flag uses the same rule.
   - `all_cases_exactly_one_valid_review` is false, although every case has exactly one valid review. It is the run
     guard's condition, and it is false only because re-review files exist.
   - G-hidden's modal pick is labelled wrong in two near-even splits (50.45% and 51.8%). The script labels a pick a
     split only at exactly 50/50.
   - **Tie coin.** There is one balanced coin per pair and repetition, shared by all graders. This implements the
     registered "seeded coin" and is logged as implementation choice 7. The re-implementation's independent coins give
     the same results within Monte Carlo error.
   - **Re-review precedence.** Any `rr_` record overrides a case's first-round records. The pre-registration re-reviews
     only missing or invalid cases. No case had both, so the rule never applied.
5. **Documentation and process.**
   - The protocol note has the stale sentence "none has been rerun since". It does not disclose the batch-rule breach.
     The audit also finds that batch 5 started at 02:19:46, not at 02:20–02:21.
   - Item 5's prefix was supplied only for the 03:41 rerun, after the other results existed. The rerun is logged in
     `changes_after_test`. The family is fixed by the reviewer's identity, and the verdict was the same under the
     alternative prefix the re-implementation tried.
6. **Prompt delivery.** All 52 D9 reviewer launches got the registered prompt inside a short preamble, with
   indented lines. D5's reviewers got the bare prompt. The registered text is unchanged. This is a small caveat
   for the comparison with D5's AUC.
7. **Compressed score scale.** Scores run from 0.01 to 0.90. Only 1 of 1,540 is at or above 0.9, and none is 0 or 1.
   This affects calibration and the vote grader's 0.5 threshold, but not ranking by means.
8. **Clean.** Checked by the audit; the first item was re-checked here.
   - Every case was reviewed exactly once, with a valid score.
   - Each file traces to one reviewer's file write.
   - No reviewer opened a file outside its list or used web or search tools. Two reviewers listed the output folder's
     file names.
   - No batch is constant or copied: each file has 11–22 distinct values, and no rationale repeats.
   - Per-file AUC varies less than chance would predict (p = 0.97).
   - Every reviewer in both rounds ran on the same model as D5's reviewers.
   - No case file has a system, model, run or outcome field, and no report names its own product or model.
9. **Registered design limits.**
   - One bake-off run per system and task, so G-hidden's error includes run-to-run noise.
   - The effort-sweep truths rest on 110 held-out runs each.
   - One reviewer model family, several of whose systems are in the set.
   - Benchmark tasks with hidden tests.
   - D5, D8 and E13 were seen before the design.

## MAY CLAIM
Each item may be used as written. Multi-sentence items must be used whole.
1. Under the pre-registered rule, an AI judge ranked these 14 coding-agent systems about as well as hidden tests: at 50
   tasks per bake-off it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests on the same
   runs. The 10.1-point excess is not distinguishable from zero (task-bootstrap 95% CI −3.0 to +21.1 points).
2. The case for outcome-graded trials therefore rests on production settings, where hidden tests do not exist, and on
   independence. It does not rest on this bake-off showing that AI judges fail.
3. The judge ranked systems better than the agents' own test receipts: at 50 tasks receipts picked the worse system in
   48.9% of non-tie pairs and the judge in 23.5% (difference +25.4 points, 95% CI +4.0 to +40.9). Resampling systems
   instead of tasks gives −4.2 to +46.2, so this depends on the systems compared.
4. Completion claims picked the worse system in 54.0%, 54.4% and 55.4% of non-tie pairs at 25, 50 and 100 tasks, and
   receipts in 48.9%, 48.9% and 51.4%. Neither improved with bake-off size.
5. Hidden-test errors fell faster with bake-off size than the judge's. From 25 to 50 tasks, hidden-test wrong picks
   fell from 21.5% to 13.4% and the judge's from 26.6% to 23.5% (difference +5.0 points, 95% CI +0.8 to +7.0). This is
   consistent with a systematic part in the judge's errors.
6. At 100 tasks the judge still picked the worse system in 19.4% of non-tie pairs, against 5.7% for hidden tests
   (descriptive).
7. The judge's excess was concentrated in close pairs. At 50 tasks it picked wrong in 46.5% of pairs 3–5 points apart
   (hidden tests 30.5%), 24.9% of pairs 5–10 points apart (13.9%) and 7.3% of pairs at least 10 points apart (2.3%).
8. In the 8 same-model contrasts that were not ties, the judge's most frequent pick at 50 tasks was the stronger system
   in 7. Hidden tests, receipts and claims managed 6 each, and the judge's vote 3. Three of the 11 registered contrasts
   were ties under the 3-point rule. The judge's one correct cross-harness call (Opus 4.7, Claude Code vs swelike-py)
   rested on a 0.3-point margin in mean score. Both hidden-test misses were near-even splits between systems with equal
   bake-off totals.
9. As reviewed, the judge's mean score was below held-out truth for all 14 systems, by 0.5 to 13.7 points (mean 6.4).
   The two review rounds differ in level by about 2 points. Whichever round's level is used, at least 11 of 14 systems
   are underrated, by 5.1 to 7.6 points on average.
10. The judge's system means ordered the 14 systems with Spearman 0.63 against held-out truth (p = 0.016).
11. This registered check cannot show D8's pattern either way: a judge that separates passing from failing runs
    imperfectly underrates stronger systems more even if it treats every system alike. Stronger systems were
    underrated more here (Spearman −0.84 between calibration gap and truth), a correlation that noise in truth also
    biases negative. (Reworded for the public release to RESULTS.md's wording; the first version overstated what this
    check can show.)
12. Within a task, the judge separated passing from failing runs with AUC 0.71 (2,243 pairs in 69 tasks; task-bootstrap
    95% CI 0.64 to 0.78), the same as D5's 0.71.
13. Runs without a final report got lower judge scores at equal outcome: 0.46 vs 0.57 among resolved runs and 0.19 vs
    0.41 among failed runs.
14. Exploratory: correcting the judge with hidden-test outcomes on 10 of 50 tasks (prediction-powered inference) cut
    wrong picks only from 31.7% (outcomes alone) to 30.0%. Both were worse than the judge alone on all 50 tasks (23.5%).
15. Exploratory: grading by the share of runs the judge scored at 0.5 or more picked the worse system in 30.2% of
    non-tie pairs at 50 tasks, worse than the judge's mean score (23.5%).
16. A leakage check passed: with outcomes shuffled within tasks, the judge's, receipts' and claims' winners were
    unchanged in every pair and repetition at 25, 50 and 100 tasks.
17. Without the systems built on the reviewer's own model family, H1 fails there too.
18. Every one of the 1,540 bake-off runs has exactly one valid blind review. 798 came from the first round and 742 from
    the registered re-review round, run by 15 fresh reviewers after a usage limit stopped the first round. No task was
    dropped.
19. Reviewers saw no system, model, run or outcome field, and no report names its own product or model. But harness
    instructions left in the issue text showed which runs came from the swelike-py harness (630 of 660 swelike-py
    cases, 0 of 880 CLI-agent cases).
20. At equal outcome and report presence, the judge scored swelike-py runs 1.4 to 2.1 points lower than CLI-agent runs. Without that gap,
    the judge's excess over hidden tests would be 11.2 to 11.8 points, with a 95% CI lower bound of −1.2 to −0.5. That
    is still not distinguishable from zero.
21. Re-review scores ran about 2 points higher than first-round scores at equal outcome, with the same discrimination
    (AUC 0.73 vs 0.74). This moves system means relative to each other by 0.3 points or less.
22. 388 of the 1,540 cases (25%) were scored by a re-review reviewer who also saw another system's run on the same task,
    against the registered batch rule. No effect on discrimination was detected (same-reviewer pair concordance 0.75
    vs 0.71).
23. An independent re-implementation from the pre-registration reproduced every number: exactly for truth, ties,
    calibration, AUC and report presence, and within Monte Carlo error for the simulated rates. Run with the analysis
    script's documented random stream, it gave every rate and bootstrap interval to 6 decimals.

## MAY NOT CLAIM
1. That a frontier AI judge picked the worse agent more often than a hidden-test bake-off of the same size. That pitch
   line needs H1 to hold, and H1 failed.
2. That AI judges cannot rank agents. The registered H1-fails rule forbids it.
3. That the judge is as good as, equivalent to or non-inferior to hidden tests. No equivalence test was registered. The
   point estimate is a 10.1-point excess, and the interval reaches +21.1. "About as well" must carry the two rates.
4. That the 10.1-point excess at 50 tasks is a demonstrated effect. The same applies to the 13.6-point excess at 100
   tasks, which is exploratory and whose interval (−2.7 to +25.8) includes 0.
5. Anything based on the JSON's H1 `"material": false`. The flag means "holds and at least 5 points". By the registered
   definition the 10.1-point estimate is material, and materiality is moot because H1 failed.
6. That an AI judge beats receipts for agent systems in general. H2 holds under the registered task bootstrap, but
   resampling systems gives −4.2 to +46.2.
7. That the reviews were blind to harness. Nor that the judge's cross-harness picks are free of a harness cue. Its
   correct Opus 4.7 call flips once the harness score gap is removed.
8. That every run was judged on its own as a single PR. 388 cases were scored by a reviewer who had seen another run of
   the same task.
9. That the 1,540 scores come from one homogeneous review round.
10. That the judge underrated every system, without the review-round caveat.
11. That the judge is fooled more by stronger systems at the system level (D8's effect).
12. That stronger systems are underrated more, stated as an established finding. Truth noise biases that correlation.
13. That hidden tests "picked wrong" in the Opus 4.8 effort-medium vs effort-high or swelike GPT-5.5 medium vs xhigh
    contrasts. Both are near-even splits on equal bake-off totals.
14. That outcome anchoring (prediction-powered inference) lets a judge replace a small outcome budget or materially
    stretch it. The gain was under 2 points, and the analysis was exploratory.
15. The reviewer's model family, which systems belong to it or how many there are, or any number that could identify
    it.
16. A same-family preference, stated as a finding. Item 5 is descriptive.
17. That the analysis was never rerun after results existed. `results/judge_ranking.json` was regenerated once, at
    03:41 UTC, to add item 5. Every other field is unchanged.
18. That the D9 reviewer setup is byte-identical to D5's, or that the judge used the full probability scale. Its scores
    run from 0.01 to 0.90.
19. Any generalisation beyond these 14 python-cohort systems and 110 benchmark tasks with hidden tests, with one
    bake-off run per system and task, one reviewer model family and one PR-view prompt.

## Required caveats
Any D9 write-up must state the following.
1. **H1's numbers.** Wherever "about as well as hidden tests" appears, give the two rates (23.5% vs 13.4% at 50 tasks)
   and the interval (−3.0 to +21.1 points). Say that the test could not separate them; it did not show them equal.
2. **The harness class was visible.**
   - Reviews were blind to system, model and outcome, but not to harness class.
   - Harness instructions in the issue text marked 630 of 660 swelike-py cases.
   - The judge scored swelike-py runs 1.4–2.1 points lower at equal outcome.
   - Without that gap, H1's lower bound is −1.2 to −0.5 points: it still fails, but narrowly.
3. **Two review rounds.** 742 of 1,540 cases (48%) were scored in the registered re-review round by 15 fresh reviewers,
   after a usage limit. Their scores ran about 2 points higher with unchanged discrimination. This has no effect on
   H1–H3.
4. **Batch-rule breach.** 388 cases (25%) were scored by a re-review reviewer who also saw another run of the same
   task, against the registered batch rule. No effect was detectable.
5. **H2 depends on the systems.** Its system-bootstrap interval includes 0.
6. **Calibration levels depend on the review round.** Say "most systems were underrated, by 5 to 7.5 points on
   average", or give the round caveat with "all 14".
7. **Truth is noisy for the effort sweep.** Those truths rest on one held-out run per task. G-hidden's errors include
   run-to-run noise. Both are registered design limits.
8. **Comparison with D5.** D9 prompts arrived inside a short preamble and D5's did not. D5's case files also carried
   the harness text.
9. **Item 5.** It is descriptive, publishes the verdict only and does not name the family. Its prefix was supplied for
   the 03:41 rerun, after the other results existed. The verdict was the same under the alternative prefix the
   re-implementation tried.
10. **Misleading JSON fields.** The JSON's `material` and `all_cases_exactly_one_valid_review` flags are misleading as
    printed. Two G-hidden "wrong" modal picks are coin flips.
11. **Scope.** These are 14 python-cohort systems and 110 benchmark tasks with hidden tests, with one reviewer model
    family and one PR-view prompt.

## Reproduction
All scripts below live in the local scratch folder next to the answer key, outside the repository. Run each from the
repository root with `nice -n 10 python`. Each takes seconds to a minute.
- **Re-implementation.** `d9_reimpl.py` writes `d9_reimpl.json`. Its check scripts are in `d9chk/`: `compare.py`,
  `exactrep.py`, `followup.py`, `followup2.py`, `coincheck.py`, `bootcheck.py`, `famcheck.py`, `loopcheck.py` and
  `loopcheck2.py`.
- **Validity audit.** `d9audit/a1.py` to `a19.py`.
- **This synthesis** (`d9verify/`):
  - `v1.py`: review coverage, score range, harness text in the case files, re-review overlap, same-reviewer pairs,
    the round shift under each control set, its effect on system orderings, and the swelike-py gap;
  - `v2.py`: the main's random stream on the re-implementation's inputs (exact reproduction), and H1–H3 with the round
    shift or the harness gap removed;
  - `v3.py`: the Opus 4.7 cross-harness contrast with and without the gap;
  - `v4.py`: the within-task AUC interval;
  - `v5.py`: the sign of the calibration gap at each round's level.

The builder's run is `research/studies/D_deployed_agents/judge_ranking.py --final`. It needs the answer key at
`$JUDGE9_KEY` (md5 `16bb1dd2d99987141d1467be90b13735`). If the key is lost, running `make_judge_cases.py` with
`JUDGE9_KEY` set regenerates it deterministically, together with the same case files and batches.

Added on 2026-12-10, after this check: the default key and dry-run paths in `judge_ranking.py` and
`make_judge_cases.py` were later changed to the repository's `$TQ_SCRATCH` default, and `judge_ranking.py` was changed
again for the public release (item 5 verdict only; resolved-path guard). The md5s above are of the files as run; see the
last entry of `../D9_PROTOCOL_NOTE.md`.
