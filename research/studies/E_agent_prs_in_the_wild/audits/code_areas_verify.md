# E7 (code areas) independent verification

I wrote my own implementation from `E7_PREREG.md`, `track_record.py`, `clean_label.py` and `autonomy_limits.py`
before opening `code_areas.py`. The file lists, areas, event sweep, records, H1 pairs, conditional logit and lanes are
all my own code. I froze my numbers (scratch result files hashed at 00:53:57 UTC on 2026-12-10), then read the
script and the JSON. Labels are given as third / other / any. Uncertainty comes from repository-cluster bootstraps,
B = 2000, with fixed seeds.

## Verdict

**The numbers reproduce, and the verdicts follow the pre-registration by the letter.** My independent code gives the
same samples, pair counts, lanes, failure counts and H2 coefficients. H1 point estimates differ by at most 0.003, and
that difference is fully explained by the order in which the capped pairs are drawn. I found no leakage. Every
record is rebuilt on the outcome's label, and every interval is clustered by repository.

**Two readings in the write-up do not survive.**

1. **The one registered hypothesis that "holds" (H3, third label) is produced by the shape of the score, not by area
   history.**
   - The registered area score is a maximum over the areas a PR touches, so it rises with the number of areas.
     PRs that touch more areas also fail more often, which makes the score act as a size filter.
   - Placebo area sets carry no area information. They reproduce the whole third-label H3 gain: −0.121 pp observed
     against a placebo mean of −0.121 pp. Of 100 placebo lanes, 48 also pass H3's decision rule.
   - Most of the exploratory "E5 risk plus area excess" gain is reproduced the same way: 86% / 100% / 79%.
   - The analyst calibrated H1 against placebos but not the lanes.
2. **The registered H1 and H2 statistics are biased against the hypothesis by construction.**
   - The analyst documented this with placebos and frozen records. But the analyst's reported claims still cite
     negative H2 coefficients as findings, for example "with the deployment record in the H2 model, the area
     coefficient stays negative".
   - In bias-free designs, area records rank failures within a repository at about 0.53 when pairs are pooled, and
     at 0.50 for the typical repository.
   - The size-adjusted H2 coefficient is about 0 on the third-party label. It is small and positive on the original
     label.

The pre-registered decisions ("code areas carry within-repository signal": FALSE on every label) stand. "Area
records make a better lane" should be reported as **not supported on any label**. The letter-of-the-rule pass on
third is mechanical and fragile.

## Recomputed vs claimed

| Quantity | Claimed | Recomputed |
|---|---|---|
| Test-period feedback / failures, third; other; any | 95,344 / 4,804; 103,108 / 8,146; 125,338 / 12,442 | identical |
| `rep_*` and `dep_*` record columns on `any` (8 columns) | equal to `e4_features` | equal, from my own sweep |
| E5 lane (`any`) | 51,181 PRs; 4.18% fail; 87.49% merged; 9.44% of failures | 51,181; 4.179%; 87.486%; 9.436% |
| E2 AUC / within-repository AUC (`any`) | 0.717 / 0.5061 | 0.7170 / 0.5061 |
| PRs without changed files: closed / test / no commit row | 9,517 / 7,727 / 1,398 (98.3% "Initial plan") | 9,517 / 7,727 / 1,398 (98.3%) |
| H2 PRs without files dropped in files-only run | 1,161 / 1,424 / 1,470 | identical |
| Sweep vs brute force | 0 mismatches | 0 of 654 area units on 300 PRs (my sweep) |
| H1 third: AUC [CI] | 0.444 [0.418, 0.470] | 0.4439 [0.415, 0.471] |
| H1 third: equal-repository-weight AUC | 0.314 [0.292, 0.338] | 0.314 [0.292, 0.337] |
| H1 third: repositories / pairs | 587 / 26,810 | 587 / 26,810 |
| H1 third: repository record, same pairs | 0.401 | 0.405 (0.4013 with the analyst's pair order) |
| H1 other: AUC [CI]; repositories / pairs | 0.442 [0.420, 0.464]; 900 / 36,252 | 0.4449 [0.422, 0.466]; 900 / 36,252 |
| H1 any: AUC [CI]; repositories / pairs | 0.453 [0.436, 0.471]; 1,183 / 48,809 | 0.4541 [0.436, 0.472]; 1,183 / 48,809 |
| H2 third: area coefficient [CI]; files only | −0.271 [−0.338, −0.211]; −0.276 | −0.2713 [−0.345, −0.211]; −0.2756 [−0.349, −0.214] |
| H2 other; any | −0.302 [−0.359, −0.252]; −0.275 [−0.332, −0.217] | −0.3025 [−0.355, −0.253]; −0.2751 [−0.330, −0.219] |
| H2 one-step bootstrap vs exact refits | max \|diff\| 0.0054 (100 refits) | 0.0022 (60 refits, my code) |
| H3 third: lane failure rates; difference | 1.86% vs 1.98%; −0.12 pp | 1.863% vs 1.984%; −0.121 pp |
| H3 third: CI | [−0.2753, −0.0003] pp | seed 0 over all test repositories gives the same upper bound (−0.0003 pp); my seed 3: [−0.273, −0.001] |
| H3 third: fragility | 49 / 2,000 ≥ 0; tie-robust [−0.261, +0.006]; 13 / 20 seeds | 47 / 2,000 (seed 3); tie-robust −0.111 [−0.259, +0.006]; 15 / 20 other seeds |
| H3 other; any | +0.13 [−0.010, +0.272]; +0.13 [−0.031, +0.281] pp | +0.132 [−0.008, +0.264]; +0.129 [−0.029, +0.275] pp |
| Frozen-record H1 | 0.494 / 0.4995 / 0.505; ~76% tied | 0.4949 / 0.5002 / 0.5050; 76.2% tied |
| Depth-2 H1 | 0.462 / 0.469 / 0.473 | 0.4655 / 0.4672 / 0.4728 |
| Depth-2 lane − repository lane | −0.21 / +0.17 / +0.11 pp | −0.208 / +0.166 / +0.110 pp |
| Frozen file-level H1; file lane − repository lane | 0.506 / 0.513 / 0.509; any +0.31 pp | 0.5063 / 0.5127 / 0.5091; +0.04 / +0.15 / +0.31 pp |
| Placebo H1 (repository × area count × month), third / other | mean 0.426 / 0.431; observed above 100 / 100 | mean 0.426 / 0.433 over 200; observed above 199 / 200 and 200 / 200 |
| E5 risk + area excess − E5 risk | −0.25 / −0.29 / −0.34 pp | −0.251 / −0.287 / −0.337 pp |

The committed `code_areas.py` (md5 `5dcf863e…`) reproduces the committed `results/code_areas.json` exactly. I ran
it with only its output path redirected to scratch; every field matches except `runtime_seconds`.

## Mismatches, explained

- **H1 differs in the third decimal (largest gap: other, 0.4449 vs 0.4422).**
  - Cause: which 200 pairs are drawn in repositories that have more than 200.
  - The analyst orders PRs by id within each repository before the seed-0 draw. I used `e4_features` row order.
  - Redrawn in their order, my scores give their values to four decimals for every score:
    - H1: 0.4442 / 0.4422 / 0.4530;
    - repository record on the same pairs: 0.4013 / 0.4075 / 0.4089;
    - depth-2: 0.4617 / 0.4690 / 0.4731;
    - frozen records: 0.4943 / 0.4995 / 0.5048.
  - Areas, records and scores are therefore identical. The pair draw alone moves H1 by about ±0.003.
  - The noise-free expectation of the capped statistic is 0.4453 / 0.4457 / 0.4532.
- **Equal-repository-weight AUC.** The analyst uses all pairs of each repository; I used the capped pairs. They agree
  to three decimals.
- **CI endpoints.** These differ through the bootstrap seed. For H2 there is a second, valid difference:
  - the analyst draws over all 11,415 repositories in the sample, of which only the 1,455 informative ones carry
    weight;
  - I drew over the informative repositories only.
- **"8,119 PRs with commit rows but no file" vs my 8,121.** The analyst counts `pr_files` rows; I counted
  `pr_commits`. Two PRs have commits but no `pr_files` row.

## Leakage and clustering

- **Event sweep.** The sweep counts closings strictly before the focal opening: at equal timestamps, openings sort
  first. It reproduces `prior_counts`. The brute-force checks find 0 mismatches:
  - the analyst's: 723 top-level, 1,305 depth-2 and 8,531 file units on 300 PRs;
  - mine: independent code.
- **Same label as the outcome.** Every record is rebuilt on the outcome's label:
  - repository and deployment records come from `prior_counts` on a relabelled copy;
  - area and file records sum `fb_<v>` and `fail_<v>` and are smoothed toward `r_repo_<v>`.
- **Frozen records** query at min(opened, 2025-10-01).
- **One inherited look-ahead.** The global smoothing rate is computed over all 332,406 closed PRs, as in E2–E5. It is
  a constant per label and is disclosed.
- **Leakage-safe is not unbiased.** Online records contain the outcomes of other test PRs in the same repository.
  That is the source of the bias in H1 and H2 discussed below.
- **Clustering.** Repository clusters are used throughout:
  - H1: repositories with pairs;
  - H2: all repositories in the sample;
  - H3: all 19,221 test repositories.
  - B = 2000 and seeds are fixed. Repository is the right unit for within-repository questions.

## Deviations from the pre-registration

Disclosed by the analyst:
1. **Amendment 1 (`other` co-primary) and its timing.**
   - The analyst computed preliminary H1–H3 numbers in scratch at about 22:21–22:24 UTC. The amendment was
     committed at 22:25:33 UTC.
   - The amendment text dates itself "about 22:35", ten minutes after its own commit. It also says "before any E7
     result existed", which it defines as `results/code_areas.json` not yet written. That file did not exist, but
     preliminary numbers did.
   - The analyst discloses this and states that the numbers were not shared with the session that wrote the
     amendment. I cannot check that statement.
   - The amendment does not favour the hypotheses: it adds a label on which H3 fails.
2. **PRs without changed files.** In H2 and H3 they get the repository record as area score and size 0. A
   files-only H2 is reported alongside, with the same verdict.
3. **H2 bootstrap.** It is one-step linearized rather than fully refit. It is validated, and the verdict does not
   depend on it.
4. **Merge commits are counted in "lines changed" and in the areas.** 37% of file rows come from merge commits, which
   import base-branch files.
   - The registered "union over commits" requires keeping them.
   - Without merge commits, third-label H3 no longer holds: −0.07 pp [−0.24, +0.05]. This result is in
     `summary_exploratory`, not in the headline `summary`.
5. **Within-owner lanes** (exploratory in the pre-registration) were not run.
6. **The 39% single-area share** in the pre-registration could not be reproduced. The analyst and I both get 49.0%.

Not disclosed:

7. **The H3 rule was switched from a four-decimal to a six-decimal CI.**
   - The first committed `code_areas.py` (22:27:45 UTC, after the preliminary numbers) applied the rule to the CI
     rounded to four decimals. Under that rounding the third-label upper bound (−0.000003) becomes −0.0, and H3
     would not hold.
   - The committed JSON shows both CIs, and its seed and tie checks show that the pass is fragile. No note records
     the switch or says that the verdict depends on it.
   - The six-decimal reading is the literal rule.
8. **H1 pair order** (PR id) is an unregistered implementation choice. It moves H1 by up to 0.003, with no effect on
   the verdict.

## Alternative explanation the analyst missed: the area score is a size filter

- **How the score filters by size.** A maximum over more areas is higher even when areas carry no information. PRs
  that touch more areas also fail more often: in the repository lane, third-label failure is 1.41% for one area,
  2.09% for two and 2.79% for three or more.
- **Placebo construction.** Area sets are permuted among PRs of the same repository with the same number of areas,
  opened in the same month. Records are rebuilt, and pool and coverage are unchanged. There are 200 permutations per
  row.

| Lane comparison | Label | Observed | Placebo mean [2.5%, 97.5%] | Placebos at or below observed |
|---|---|---|---|---|
| H3: area lane − repository lane | third | −0.121 pp | −0.121 [−0.189, −0.061] | 103 / 200 |
| | other | +0.132 | +0.249 [+0.161, +0.330] | 0 / 200 |
| | any | +0.129 | +0.273 [+0.200, +0.375] | 0 / 200 |
| Exploratory: E5 risk + area excess − E5 risk | third | −0.251 | −0.217 [−0.262, −0.171] | 17 / 200 |
| | other | −0.287 | −0.286 [−0.346, −0.216] | 99 / 200 |
| | any | −0.337 | −0.266 [−0.347, −0.189] | 10 / 200 |
| Exploratory: depth-2 lane − repository lane | third | −0.208 | −0.171 [−0.240, −0.100] | 32 / 200 |
| | other | +0.166 | +0.253 [+0.153, +0.337] | 12 / 200 |
| | any | +0.110 | +0.316 [+0.212, +0.433] | 0 / 200 |

- **The placebo also passes H3's rule.** With areas stratified by repository and area count only, H3 third gives
  −0.118 pp (102 / 200). I then applied the registered rule to 100 placebo lanes (third label; paired bootstrap, seed
  0, all test repositories): **48 pass** (upper bound below 0). The observed lane passes by 0.0003 pp.
- **Direct standardization** (third, lane PRs with feedback):

| | Area lane | Repository lane |
|---|---|---|
| Share of PRs touching one area | 52.7% | 45.2% |
| Share touching three or more areas | 23.4% | 30.1% |
| Failure: 1 / 2 / 3+ areas | 1.55% / 2.03% / 2.43% | 1.41% / 2.09% / 2.79% |

  - Reweighted to the area lane's mix, the repository lane leaves an area-lane advantage of −0.027 pp
    [−0.160, +0.086] on third.
  - On the other labels the area lane is worse once the mix is netted out: +0.26 [+0.11, +0.40] on other and
    +0.33 [+0.15, +0.47] on any.
  - Three bins are coarse. The same standardization leaves part of the E5 combination's gain: −0.20 pp
    [−0.31, −0.09] on third, −0.15 [−0.31, +0.01] on other and −0.13 [−0.29, +0.02] on any.
  - The placebo is the sharper test, because it holds each PR's exact area count, repository and month fixed. Beyond
    the placebo mean, real areas add −0.03 / −0.00 / −0.07 pp to the E5 combination. The observed values sit at the
    9th, 50th and 5th placebo percentiles.

**Reading.**
- **Third label.** The whole H3 gain comes from the size filter in the score.
- **Other and any.** Real areas beat the month-matched placebo by 0.12 and 0.14 pp, and the count-only placebo by
  0.14 and 0.16 pp, so areas carry a little information. But the lane is still worse than the repository lane.
- **Why the placebo helps on third and hurts on the others.** A likely reason, not tested separately:
  - On third, the low base rate keeps placebo scores close to the repository rate, so the size filter dominates.
  - On other and any, the placebo's noise dilutes the repository ranking.
- **The E5 combination.** The "E5 risk + area excess" gains are 86% / 100% / 79% placebo. The depth-2 third gain is
  82% placebo.

## The registered H1 and H2 cannot reach their null; bias-free estimates

- **Why the registered statistics are biased.**
  - In 88% of H1 pairs one partner's outcome is inside the other's repository record, and in 50% it is inside the
    other's area record.
  - A pair always holds one failure and one non-failure. That outcome therefore always pushes the failure below the
    non-failure.
- **Exchangeable null.** I permuted failure labels within repositories (30 replicates per label). The registered H1
  statistic then averages 0.392 / 0.397 / 0.406, not 0.5.
- **Leave-partner-out (LPO).** I recomputed both scores of each pair without the partner's own outcome. Under the same
  null it averages 0.504 / 0.499 / 0.500.
- **Split sample.** Records count pre-period PRs plus a random half A of test PRs; H1 and H2 are then estimated on
  half B only.

| | third | other | any |
|---|---|---|---|
| Registered H1 (my pairs) | 0.444 | 0.445 | 0.454 |
| LPO H1, pairs pooled [CI] | 0.526 [0.500, 0.552] | 0.527 [0.506, 0.547] | 0.532 [0.516, 0.549] |
| LPO H1, equal repository weight | 0.499 [0.477, 0.522] | 0.508 [0.490, 0.527] | 0.505 [0.489, 0.520] |
| LPO, repository record alone | 0.516 [0.491, 0.543] | 0.524 [0.503, 0.544] | 0.518 [0.502, 0.535] |
| LPO, area score minus repository record | 0.538 [0.510, 0.564] | 0.529 [0.508, 0.550] | 0.529 [0.512, 0.545] |
| Split-sample H1, split seeds 11 / 12 (CIs include 0.5 except other, seed 12) | 0.527 / 0.524 | 0.520 / 0.534 | 0.511 / 0.521 |
| Split-sample H2 area coefficient, seed 11 | +0.015 [−0.054, +0.076] | +0.055 [−0.008, +0.116] | +0.075 [+0.010, +0.133] |
| Split-sample H2 area coefficient, seed 12 | −0.008 [−0.078, +0.063] | +0.030 [−0.038, +0.099] | +0.079 [+0.008, +0.148] |

**Reading.**
- **The negative registered values are artifacts.** H1 ≈ 0.44 and H2 ≈ −0.27 are produced by the statistic. They are
  not evidence that areas rank failures backwards.
- **Pooled pairs.** Without the artifact, area records rank failures within a repository at about 0.53. The excess
  over the repository record is about 0.53–0.54.
- **The typical repository.** Ranking is about 0.50.
- **After size controls.** Area records add nothing on the third-party label and a little on the original label.
  This matches the analyst's "no persistent area signal" and "small short-run signal". It also matches E4's finding
  that within-repository signal comes from operator–agent reports more than from third-party review.
- **What should not be cited as signal.** Negative H2 coefficients from online records inherit the artifact. That
  covers depth-2, file-level, and the "area coefficient stays negative with the deployment record".

## Recommended wording

1. **H3.** Third: "holds by the letter at the CI edge (upper bound −0.0003 pp). Placebo areas reproduce the gain, and
   48 of 100 placebo lanes also pass." Area records do not make a better lane on any label.
2. **E5 combination.** Do not cite "E5 risk + area excess" as area information. It is mostly the size filter.
3. **H1 and H2 nulls.** State that the registered H1 and H2 have nulls below 0.5 and below 0. Give the frozen, LPO or
   split-sample estimates as the bias-free ones.
4. **Housekeeping.**
   - Correct the amendment's timestamp.
   - Note the four- vs six-decimal H3 rule.
   - Put the no-merge-commit H3 result (it fails) in the headline.

## Reproduction (scratch, may be cleared)

`/tmp/claude-0/s/069309310786/scratchpad/robust/verify_code_areas/`, run from the repository root:
- `v01_prep.py`: file lists, areas and sizes.
- `v02_records.py`: records per label (online and frozen), with the brute-force check.
- `v03_main.py`: H1, H2, H3 and the reproductions.
- `v04_placebo.py`: H1 and H3 placebos.
- `v05_h3size.py` and `v10_std.py`: lane composition and standardization.
- `v06_lpo.py`: leave-partner-out H1.
- `v07_split.py`: split-sample H1 and H2.
- `v08_theirpairs.py`: the analyst's pair order.
- `v09_placebo2.py`: lane placebos.
- `v11_lpo_null.py`: exchangeable null.
- `v12_placebo_pass.py`: H3 rule applied to placebo lanes.
- `vcore.py` and `vclogit.py`: shared helpers, including an exact conditional logit checked against statsmodels.

The same directory also holds files from an earlier, separate run, all dated before 00:21 UTC: `core.py`, `run_h.py`,
`FROZEN_verifier_numbers.json` and others without the `v` prefix. I did not read or use them.
