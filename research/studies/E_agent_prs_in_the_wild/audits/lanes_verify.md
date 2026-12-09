# Independent verification: `robustness_lanes.py` / `results/robustness_lanes.json`

**Role:** independent replicator and skeptic. **Date:** 2026-12-09.

**Verdict: confirmed, with issues.**
- Every headline number reproduces from my own code on all three labels (any / other / third). I froze my numbers
  before opening the script.
- The 'any' label reproduces `results/autonomy_limits.json` exactly.
- Leakage rules, cluster units and the specification are met.
- The script runs end-to-end and is deterministic.

Two interpretive problems affect the new within-owner results:
1. **The per-owner median ratio is not calibrated against chance.** A random lane gives medians well below 1
   (about 0.8 on 'third'), so medians below 1 are not evidence of a gain.
2. **The fleet-owner gain is the owner choosing among its own repositories.** It is not the record finding safer
   PRs. Measured against each lane PR's own repository, the lane fails 6–11% *more* often. On 'any' and 'other' the
   gain cannot be told apart from the owner's product × month mix.

## Method and independence
I wrote my own pipeline from the task text, `track_record.py`, `autonomy_limits.py`, `clean_label.py` and the two E5
audits, and ran it before opening `robustness_lanes.py`. Outputs were frozen with SHA-256 hashes at
2026-12-09T22:59Z (`FROZEN.json`).

My code differs from the analyst's in five places:
- **Prior counts.** I used a different algorithm: one event stream per group, with an open sorted before a close at
  the same timestamp, so a close counts only if strictly earlier.
- **Random comparators.** 2,000 real subset draws, instead of multivariate-hypergeometric draws.
- **Bootstrap.** My own seeds and repository order.
- **Owner bootstrap.** I resample only owners in the set. The analyst resamples all test-period owners (a domain
  estimate).
- **Text-comment flags.** Rebuilt from the raw tables with the same bot and authorship rules.

Scratch scripts are in `/tmp/claude-0/s/069309310786/scratchpad/robust/verify_lanes/`:
- `v0`–`v5`: frozen replication.
- `v6`–`v13`: checks run after reading the script.
- `e5rerun/`: autonomy_limits.py rerun.
- `rerun/`: the analyst's script rerun to a scratch path.

## 1. Replication (numbers frozen before reading the script)
Overall agreement:
- **Point estimates.** 154 compared across the three labels. 149 are identical at 4 decimals. The other 5 differ by
  at most 0.0002, and all 5 are Monte Carlo expectations of random comparators.
- **Repository-cluster CIs.** 32 compared; endpoints within 0.0014.
- **Owner-cluster ratio CIs.** 48 compared; endpoints within 0.018 (median 0.006).

Selected rows:

| Quantity (20% lane unless noted) | Label | Reported | Mine |
|---|---|---|---|
| Base failure rate given feedback / eligible pool | third | 5.04% / 5.17% | 5.04% / 5.17% |
| **Deployment-record lane: failure [95% CI], merge, share of failures** | third | **2.40% [1.99, 2.86]**, 85.77%, 13.41% [10.57, 16.62] | 2.40% [1.99, 2.85], 85.77%, 13.41% [10.54, 16.72] |
| Repository / owner / product record lane failure | third | 2.39% / 2.50% / 5.32% | 2.39% / 2.50% / 5.32% |
| Claim lane / random all / random in pool, expected failure | third | 6.29% / 5.04% / 5.17% | 6.29% / 5.05% / 5.17% |
| Deployment lane at 10% / 30% | third | 2.07% / 2.75% | 2.07% / 2.75% |
| Deployment minus repository lane | third | +0.01pp [−0.13, +0.16] | +0.01pp [−0.13, +0.15] |
| Multi-agent pool: own vs other agents' record (difference CI) | third | 2.57% vs 1.34% [−0.47, +2.31] | 2.57% vs 1.34% [−0.43, +2.23] |
| Within-repository fixed effect, lane vs non-lane | third | +0.80pp [+0.30, +1.39] | +0.80pp [+0.27, +1.41] |
| Decomposition: between-repository share of gap | third | 108.1% [103.0, 115.4] | 108.1% [102.7, 115.2] |
| Without the top-1% deployments: lane vs base | third | 2.69% vs 4.56% | 2.69% vs 4.56% |
| Equal repository weight: lane vs rest | third | 4.09% vs 4.52% | 4.09% vs 4.52% |
| 1/HHI repositories; repositories holding half the lane | third | 82.4; 65 | 82.4; 65 |
| Text-comment PRs: lane / all / random pool lane | third | 5.91% / 8.83% / 9.47% | 5.91% / 8.83% / 9.48% |
| Within-owner ratio: ≥2 deployments / fleet-like / one repo / ≥2 repos | third | 0.971 / 0.702 / 1.273 / 0.881 | 0.971 / 0.702 / 1.273 / 0.881 |
| Deployment lane failure, merge, share | other | 3.42%, 85.33%, 11.98% | 3.42%, 85.33%, 11.98% |
| Fleet-like within-owner ratio [owner CI] | other | 0.748 [0.551, 0.926] | 0.748 [0.552, 0.924] |
| **vs `autonomy_limits.json`:** deployment lane at 20%: failure / merge / share | any | 0.0418 / 0.8749 / 0.0944 | 0.0418 / 0.8749 / 0.0944 |
| **vs `autonomy_limits.json`:** lane at 10% / 30%; product lane; test failure and merge rates | any | 0.0364 / 0.0478; 0.1003; 0.0993, 0.7451 | identical |
| Rebuilt 'any' records vs cached `dep/agt/rep/ow` (+`oa`) | any | max abs diff 0 | 0, plus a brute-force recount of 300 test PRs × 5 families × 3 labels: 0 mismatches |
| E5 rerun vs `autonomy_limits.json` | any | 425 numbers, 41 strings, 0 differences | my own rerun of the script: 425 numbers, 41 non-numeric leaves, 0 differences |
| Within-owner ratio, ≥2 deployments, deployment record [owner CI] | any | 1.053 [0.956, 1.151] | 1.053 [0.950, 1.147] |

## 2. Mismatches, explained after reading the script
- **Random-comparator expectations** (for example 9.92% vs my 9.93% for the random lane): Monte Carlo error. Both
  are within about 2 SE of the exact value (the base rate, 9.927%). Hypergeometric draws and real subset draws give
  the same distribution.
- **CI endpoints:** different seeds and repository order. The analyst reuses E5's seed and sorted repository codes,
  so E5's own share interval [7.51, 11.64] reproduces exactly; mine is [7.57, 11.58].
- **Owner CIs:** the analyst resamples all 13,655 test-period owners and computes the estimate on the owner set; I
  resample only owners in the set. Both are valid.
- **Top-1% drop:** the analyst drops deployments with volume above the 99th percentile (281). I dropped the top 282
  by rank, which adds one deployment tied at 158 PRs. Results are identical at 4 decimals.
- **The audit cross-check row marked "not agreeing" (lane text-comment rate):** the audit printed 28.9% for 28.96%.
  My value is also 28.96%. This is a rounding slip in the audit, not a discrepancy.

## 3. Leakage, cluster units, specification
**Leakage: passes.**
- `label_frame` copies the frame, sets `has_human_feedback`/`human_fail_report` to `fb_<v>`/`fail_<v>`, and calls
  `track_record.prior_counts`. Its `searchsorted(side="left")` counts only PRs closed strictly before the focal open.
- I confirmed this independently: the event-stream rebuild and the brute-force recount match exactly on all labels.
- **Label timing.** A prior PR's label could only be known once its first label-v item was posted. Counting a label
  only from max(prior close, that item's time) < focal open, the deployment lane gives 4.16% / 3.45% / 2.42% (any /
  other / third), with 99.1–99.5% overlap with the original lane. On 'third', 6.6% of failing PRs get their first
  report after closing.
- **Smoothing.** Using pre-cutoff global rates instead gives 4.16% / 3.40% / 2.39%, with ≥99.3% overlap.
- **Look-ahead on composition, not outcomes:**
  - the owner sets and each owner's lane size use test-period PR counts;
  - lane cut-offs are test-period quantiles, as in E5.

**Cluster units: correct.**
- Repository-cluster bootstrap (B=2000) for every lane, paired difference, fixed effect and decomposition.
- Owner-cluster bootstrap for the within-owner analysis.
- Clustering the main lane by owner barely widens it ('third': [1.98, 2.87] vs [1.99, 2.86]).

**Specification: met.**
- All seven lane families at 10/20/30%, with expectation-based comparators (2,000 draws).
- Every requested check, on every label.
- New files only. No annotator vendor names; the only vendor-like strings in the JSON are agent-product labels from
  the data.
- My rerun of a copy, output redirected, finished in 203 s and matched the committed JSON exactly: 7,753 numbers and
  376 strings, 0 differences.

Two notes:
- **Coverage note is inaccurate.** The notes say realized within-owner coverage is "15–20%". It is 13.5% (third) and
  13.8% (other) for owners whose deployments share one repository.
- **The per-owner median ratio needs a chance baseline** (issue 1 below).

## 4. Alternative explanation the analyst did not test: the within-owner fleet gain is composition, not PR selection
The new positive result: inside fleet-like owners (245 owners with ≥2 products and ≥5 repositories), each owner's own
20% lane fails less than the owner's base (0.83 / 0.75 / 0.70).

Test: compare each lane PR with a base matched on its repository, product or month inside the same owner. The owner
base is re-weighted to the lane's mix in owner × cell. Owner-cluster bootstrap, B=2000 (`v6`, `v12`).

| Fleet-like owners, ratio lane / matched base [owner CI] | any | other | third |
|---|---|---|---|
| Owner base (reported ratio; CI from my bootstrap) | 0.833 [0.635, 0.985] | 0.748 [0.555, 0.927] | 0.702 [0.564, 0.863] |
| Base matched on product | 0.869 [0.677, 1.021] | 0.794 [0.583, 0.996] | 0.731 [0.585, 0.916] |
| Base matched on product × month | 0.902 [0.695, 1.060] | 0.835 [0.601, 1.042] | 0.763 [0.587, 0.951] |
| **Base matched on repository** | **1.113 [1.055, 1.189]** | **1.061 [0.943, 1.175]** | **1.063 [0.933, 1.295]** |
| PRs with a human text comment only | 0.881 [0.708, 1.012] | 0.815 [0.630, 0.988] | 0.766 [0.635, 0.925] |

For all owners with ≥2 deployments, the repository-matched ratio is 1.20 / 1.17 / 1.19, and all three CIs exclude 1.

Reading:
- **Within its own repositories, an owner's lane is no safer and usually worse.** The whole fleet gain comes from
  which of the owner's repositories fill the lane. This is the repository effect again, at customer level.
- **Product × month mix explains 41% / 35% / 20% of the gain.** After matching on it, only the 'third' gain
  stays below 1.
- **The gain is concentrated.** Lane feedback PRs come from about 20 effective owners, and the largest holds
  13–14%. Dropping the largest owner leaves 0.81 / 0.69 / 0.71.
- **Product record within the owner.** For owners with ≥2 deployments, ranking the same eligible PRs by the
  product's record beats the deployment record (0.94 / 0.89 / 0.94 vs 1.05 / 0.99 / 0.97). That edge also
  disappears after matching on product × month (0.98–0.99).

Two other explanations were tested and rejected for the main lane (`v7`, `v9`):
- **Small PRs.** Lane PRs are not smaller. Median first-commit churn is 44 lines in the lane vs 25 in the pool
  ('any'). Re-weighting the pool to the lane's size deciles explains −6% to +17% of the gap.
- **Failure reports routed through channels the label does not count** (the PR's own account, or comments addressed
  to the agent). The 'third'-built lane is also safer when scored on the 'any' label: 5.93% vs 10.21% for the pool.
  It also carries fewer agent-addressed failure reports (2.3% vs 3.1% of feedback PRs). Its advantage on 'any' is
  smaller than on 'third' (ratio 0.58 vs 0.46).

## Issues
1. **Major (interpretation): the per-owner median ratio is biased below 1 under chance.**
   - Most owners have few lane feedback PRs and a low base rate. Many lanes therefore have zero failures by luck
     (24–39% of owners with ≥10 lane feedback PRs).
   - Random lanes drawn inside each owner's eligible pool, 200 draws (`v13`), give mean medians of:
     - 0.92 for 'any' (≥2 deployments);
     - 0.82–0.90 for 'other';
     - **0.66–0.81 for 'third'**.
   - The reported 'third' medians fall inside that chance range: 0.81 (chance 0.78 [0.65, 0.92]), 0.67 for fleet-like
     owners (0.79 [0.60, 0.97]), and 0.74 for owners across ≥2 repositories (0.81 [0.66, 0.96]). The JSON's
     bootstrap CI that excludes 1 (third, ≥2 deployments: [0.66, 0.99]) is therefore not evidence of a gain.
   - Fix: report medians against the random-lane median, or drop them in favour of the pooled ratio and its
     random-lane expectation.
2. **Major (interpretation): the fleet-owner gain does not come from PR-level or agent-level selection** (section 4).
   - It holds as an owner-level choice of repositories: on 'third' it survives matching on product × month and on
     text comments.
   - Write it that way, not as the record finding safer PRs. On 'any' and 'other' it is not distinguishable from
     product × month mix.
3. **Minor.**
   - The realized-coverage note is inaccurate (section 3).
   - The owner sets and owner lane sizes use test-period counts. This is composition look-ahead, not outcome leakage,
     but it should be stated.
4. **No issue found** with:
   - the lanes, comparators, paired differences, fixed effects, decomposition, concentration and censoring check on
     any label;
   - E5 reproduction;
   - leakage or determinism.
