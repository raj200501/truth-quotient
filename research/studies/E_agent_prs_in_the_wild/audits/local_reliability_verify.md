# Verification of `robustness_local.py` (E4 rerun on three failure labels)

**Target**
- `robustness_local.py`.
- `results/robustness_local.json`: the version with `data.by_product`, now committed.

**Verifier code** (all in `/tmp/claude-0/s/069309310786/scratchpad/robust/verify_local_reliability/`)
- Written before the target script was read: `common.py` and `v0_counts.py` to `v5_ext.py`.
- 77 values were frozen in `FROZEN_numbers.json` (sha256 prefix `050721990161c7eb`).
- Done afterwards:
  - the target script was read;
  - it was rerun on a copy that writes to `rerun/`;
  - `v6_thinning.py` to `v9_split_perm.py` test label timing and one alternative explanation.

## Verdict: confirmed, with issues

- **Every reported headline reproduces from independent code.**
  - B values match to 4 decimals, CIs included: both scripts use the same multinomial repo bootstrap (seed 0, repos sorted).
  - A, C and D point estimates match exactly. Their CIs differ by at most 0.013 because the bootstrap draws differ.
  - The only point-estimate difference is B(ii), which is a single random subsample (differences of 0.002 or less).
- **The script runs end to end from the repo root.**
  - The run took 547 s.
  - Its output is identical to the committed JSON, leaf for leaf.
  - Its reproduction step logs 274 of 274 `local_reliability.json` values matched.
- **No leakage found.** Cluster units follow the specification.
- **Issues.** They are interpretive; no number is wrong.
  1. Some 'third'-label "does not survive" flags are what random loss of failure events produces on its own (Section 3).
  2. The product-ICC intervals treat the six products as fixed.
  3. On 'third', the cold-start assurance gap is absent before the cutoff.
  4. Version (v), with the operator held fixed, is too small to support any verdict.

## 1. Independent recomputation (frozen before reading the script)

| Headline | Label | Reported | Recomputed (own code) |
|---|---|---|---|
| A failure ICC by repo | any / other / third | 0.325 [0.205, 0.436] / 0.235 [0.079, 0.388] / 0.341 [0.201, 0.498] | 0.325 [0.212, 0.438] / 0.235 [0.071, 0.377] / 0.341 [0.192, 0.499] |
| A failure ICC by product | any / other / third | 0.065 / 0.156 / 0.004 | 0.065 [0.046, 0.090] / 0.156 [0.121, 0.196] / 0.004 [0.000, 0.020] |
| A repo minus product (failure) | any / other / third | 0.261 / 0.079 / 0.337 | 0.261 [0.134, 0.375] / 0.079 [−0.102, 0.240] / 0.337 [0.188, 0.495] |
| A merge ICC, repo vs product | – | 0.293 vs 0.113 | 0.293 [0.207, 0.379] vs 0.113 [0.094, 0.138] |
| B(i) local record, pair-weighted | any / other / third | 0.625 [0.550, 0.650] / 0.553 [0.448, 0.652] / 0.548 [0.443, 0.579] | identical, CIs included |
| B: share of pairs from the largest repo | any | 0.797 | 0.797 (openclaw/openclaw; Kish effective repos 1.56) |
| B(ii) at most 200 pairs per repo | any / other / third | 0.591 / 0.636 / 0.543 | own draw 0.591 / 0.636 / 0.545; expectation over draws 0.590 / 0.637 / 0.545 |
| B(iii) repos weighted equally | any / other / third | 0.546 / 0.575 / 0.481 | identical, CIs included |
| B(iv) without the largest repo | any / other / third | 0.613 / 0.532 / 0.503 | identical (third 0.5035) |
| B(v) same PR user account | any / other / third | 0.511 / 0.447 / 0.462; any: 80 repos, 7,649 pairs | identical, CIs and counts included |
| B(v) extended operator (Copilot launcher) | any | 0.457 [0.378, 0.591] | identical |
| B local minus record elsewhere (i) | any / other / third | 0.176 / 0.004 / 0.032 | identical, CIs included |
| B local minus claims (i) / (iii) | any / other / third | 0.050 / 0.017 / 0.029; −0.067 / −0.073 / −0.109 | identical, CIs included |
| B record elsewhere (i) | any / other / third | 0.449 / 0.550 / 0.516 | identical, CIs included |
| B merges, local (i) / (iii) / (v); local minus elsewhere (iii) | – | 0.587 / 0.647 / 0.693; 0.036 [0.006, 0.068] | identical, CIs included |
| C deployment record, 3–5 and 6–10 prior feedback PRs | any / other / third | 0.635, 0.676 / 0.637, 0.699 / 0.617, 0.681 | identical; CIs within 0.003 |
| C largest abs(deployment − repo record), 7 bins | all | 0.013; deployment record significantly better only in other/6–10 and other/51–100 | 0.0125 (other/6–10); same two cells; repo record better in any/3–5 and third/101+ |
| D merge: same-owner vs other-owner record | any | 0.653 vs 0.522 | 0.653 [0.627, 0.679] vs 0.522 [0.497, 0.548] |
| D merge: same-owner minus other-owner | any / other / third (owners equal, any) | 0.132 / 0.131 / 0.128 (0.117) | identical |
| D failure: same-owner record; claims model; assurance flag | any / other / third | 0.511 / 0.531 / 0.505; 0.610 / 0.629 / 0.520; 0.570 / 0.577 / 0.569 | identical |
| D assured minus unassured failure rate | third | 0.026 (6.35% vs 3.70%) [0.019, 0.034] | 0.0265 (6.35% vs 3.70%) [0.019, 0.034] |

**Reproduction on 'any'.**
- My own code matches 45 E4 point values exactly: A 4, B 12 (pair counts included), C 21, D 8.
- I did not recompute E4's own intervals (B=1000 / 300) with my code. The target reproduces them with E4's helpers, and rerunning it confirms 274 of 274.

**Mismatches explained.**
- **B(ii).** Each repo contributes one random subsample of pairs. My code enumerates the pairs in a different order, so its draw differs. The expectation over draws (each repo weighted by min(pairs, 200)) lies within 0.002 of both.
- **Intervals in A, C and D.** The bootstrap draws differ:
  - for A, the target resamples all 4,231 repos that have a 10+ PR deployment, in one joint draw; I resampled only the multi-product repos for the repo ICC;
  - for C and D, the cluster order differs.
- **E4's interval for local minus elsewhere.** It was [0.003, 0.248] with B=1000. With B=2000 and sorted repos, both implementations give [−0.008, 0.252]. As the E4 audit found, the sign of the lower bound depends on the draws.

## 2. Leakage, cluster units, specification

**Leakage**
- **Records use only earlier PRs, on the outcome's label.**
  - My vectorised prior-count routine (a single sort on group × close time) reproduces all 20 cached 'any' count columns exactly: dep, agt, rep, oa and ow, each with n, merged, fb and fail.
  - On 'third' it equals `track_record.prior_counts`.
  - The target rebuilds every record on the outcome's label.
- **Two PRs close before they open** (created 2025-11-02), so each counts itself in its own record. Neither is a failure. Negligible.
- **Label timing (beyond the rule).**
  - Some failure-labelled PRs got their first failure-flagged comment only after they closed: 3.9% on 'any', 6.7% on 'third'. A record can therefore count a report written after the focal PR opened.
  - A strict recount counts a prior failure only from max(close, first failure comment). It changes the deployment failure count for 2.2% of test PRs.
  - Effect: C AUCs move by 0.003 or less, B(i) rises by 0.012 (any) and 0.009 (third), and B(iii) is unchanged. This is not a source of inflation.
- **Smoothing target.** Each label's global rate is computed over all closed PRs, test period included (E4's convention). It is a single constant per label.
- **Claims models** train on pre-cutoff PRs only.

**Cluster units**
- **Units follow the specification:** repository for A, B and C; owner for D. B=2000 and seed 0 throughout. The E4 mirror keeps E4's B=1000 / 300 on purpose.
- **B(i).**
  - The largest repo holds 79.7% / 63.8% / 71.9% of pairs (any / other / third), so the Kish effective number of repos is 1.6 / 2.4 / 1.9.
  - A repo bootstrap is not reliable there. Versions (ii) to (iv) are the informative ones, and the target reports them.
  - An owner-cluster bootstrap of B(iii) gives the same intervals: any [0.509, 0.581], third [0.433, 0.530].
- **A: product-ICC intervals.**
  - The intervals come from resampling repos, so they treat the six products as fixed.
  - Treating the products as a sample of six (Searle F interval) gives a product share of:
    - failure: any [0.024, 0.301], other [0.065, 0.531], third [0.000, 0.042];
    - merge: [0.046, 0.436];
    - the E4 audit had [0.02, 0.44] for failure.
  - "Repo share > product share" is therefore established on 'third' only. On 'any' failure and on merges it holds for these six products, not for products in general.
- **B(v), same account.**
  - Size: 80 / 35 / 35 repos and 7,649 / 2,429 / 1,458 pairs. The largest repo holds 20–41% of pairs, and the CIs are 0.28–0.40 wide.
  - "survives_operator_held_fixed = false" means "not testable", not "fails".

**Specification.**
- Present: parts A to D, versions (i) to (v), all three labels, and survival flags by label and weighting.
- The two post-run additions are labelled.
- Only new files were created, and the files contain no annotator names.

## 3. Alternative explanation not tested: fewer events, not a different signal

The 'third' label keeps 1,595 of the 3,805 failure events in the B failure sample (42%), and 40% of all failure reports. The survival criteria are "95% CI lower bound > 0.5" (or > 0), so a sparser label can fail them with no change in what it measures. The target reads the third-label failures as evidence about the operator-agent loop, but it never tests event loss.

**Test (`v6_thinning.py`).**
- Keep the 'any' feedback population and delete each 'any' failure report at random.
- Keep 42% of reports, to match third's event count; 20 draws.
- Rebuild records on the thinned label with the same leakage rule, then rerun B.

| | any | Random deletion to third's event count: mean (range); draws passing | third | Reading |
|---|---|---|---|---|
| B(i) local AUC | 0.625 [0.550, 0.650] | 0.586 (0.524–0.630); CI above 0.5 in 16/20 | 0.548 [0.443, 0.579] | below what event loss predicts: content |
| B(iii) local AUC | 0.546 [0.510, 0.583] | 0.501 (0.460–0.550); 1/20 | 0.481 [0.433, 0.528] | event loss alone gives the same verdict |
| B(i) local minus elsewhere | +0.176 | +0.119 (+0.056 to +0.202) | +0.032 | content |
| B(iii) local minus claims | −0.067 | −0.108 (−0.136 to −0.061); CI below 0 in 20/20 | −0.109 | event loss alone |
| D claims model, cold start | 0.610 | 0.600 (0.577–0.628) | 0.520 | not event loss (Section 4) |
| D assurance flag alone | 0.570 | 0.566 (0.554–0.581) | 0.569 | robust |

Keeping 52% instead (matching the failure rate given feedback) gives the same picture: B(i) passes in 18/20 draws, B(iii) in 1/20, and B(iii) local minus claims averages −0.097.

**Content test (`v9_split_perm.py`).**
- Split the 'any' failures into two groups on the same PR population:
  - those the third label drops: 2,040 events, reported only by the PR's own account or addressed to an agent;
  - those it keeps: 1,765 events.
- Compare the difference with 40 random complementary splits of the same sizes.

| Local record AUC | Dropped by 'third' | Kept by 'third' | Difference | Random splits: mean ± sd; as large as observed |
|---|---|---|---|---|
| (i) pair-weighted | 0.734 [0.645, 0.743] | 0.531 [0.418, 0.566] | +0.204 | +0.013 ± 0.054; 0/40 |
| (iii) repos weighted equally | 0.548 [0.506, 0.590] | 0.464 [0.419, 0.506] | +0.085 | +0.025 ± 0.028; 0/40 |

**Reading**
- **The analyst's interpretation holds, and more broadly than stated.**
  - E4's fleet signal sits in failure reports written by the PR's own account or addressed to an agent.
  - This is true under both weightings, not only pair weighting.
  - Third-party reports are ranked at about chance: 0.531 pair-weighted, 0.464 with repos weighted equally.
- **Two third-label results are not diagnostic on their own.** Random deletion of the same number of events reproduces them:
  - the 'false' for B_local_ranks on third with repos weighted equally (19 of 20 random draws also fail);
  - B(iii) local minus claims on 'third', −0.109 (random draws average −0.108).

  The JSON should cite a content test for these, not the flag.

## 4. Further checks on D (third label)

- **Product mix does not explain the assurance gap.**
  - Within each product, assured first PRs draw more third-party failure reports: Claude Code 7.1% vs 4.5%, Copilot 4.8% vs 2.5%, Codex 7.3% vs 5.3%.
  - The flag's within-product pooled AUC is 0.563.
  - The product-stratified difference is +2.3 pp, against +2.65 pp pooled.
- **On 'third' the gap is a test-period result.**
  - Before the cutoff: +0.1 pp [−1.2, +1.4] and flag AUC 0.503 (6,034 first PRs, 373 events).
  - After the cutoff: +2.65 pp [1.9, 3.4].
  - On 'any' and 'other' the gap appears in both periods: +3.1 pp and +2.4 pp before the cutoff.
  - This, not event loss, is why the claims model trained before the cutoff scores 0.520 on 'third'. Trained on third-party failures, its assurance coefficient is −0.39.

## Suggested changes to the target JSON (not applied)

1. **B_local_ranks and B_local_beats_claims, 'third', repos weighted equally.** Mark them "underpowered at this event count". Add the content split: 0.548 for dropped failures vs 0.464 for kept ones, larger than any of 40 random splits.
2. **A.** Add the product-ICC interval that treats products as a sample of six. State that "repo share > product share" is established on 'third' only.
3. **D.** Report the third-label assured-vs-unassured gap before the cutoff (+0.1 pp) next to the test-period +2.6 pp.
4. **B(v).** Mark the operator-held-fixed flags as not testable: 35–80 repos, CIs 0.28–0.40 wide.
