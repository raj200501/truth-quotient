# E7b independent check: within-unit record values without the online-record bias

Checked: `within_unit_bias.py` (md5 dccd8a47…), `results/within_unit_bias.json` (md5 f4ffc65a…; it stores the
prereg md5 fe5adec1…, which equals `E7b_PREREG.md` now; runtime 188.1 s; `changes_after_test` empty; `dry_run` false).
I wrote my own split-sample code for M1 and M2(b), and its nulls, before I opened `within_unit_bias.py`.

## Verdict
E7b holds. Every number in the builder's summary matches the JSON. I wrote my own split-sample engine. It reproduces
the registered 0.5061, 1.2063x, 0.9486x and 2.1994x. On the builder's split assignment it then gives every split value
exactly, M3 included, on all three labels. On 20 other random splits, M1 averages 0.520 and M2(b) 1.32x, and no split
reaches 1.4x on the original label. The bias-free designs are calibrated. The one flagged null (seed 13, M3) is
replicate noise. So is the M2(b) null of 0.98x. The pre-declared reading stands: the environment reading holds and
the 2.2x stands. E5's within-repository claim reverses. Three corrections:
- the frozen within-repository values are ties by construction;
- M2(b) passes the rule only on its point estimate;
- the M3 reversal is not significant on fail_third.

## Recomputed vs claimed
Original label (`fail`), split mean of seeds 11/12/13 unless stated. "Mine (builder split)" uses my code with the
builder's assignment rule. "Mine (20 splits)" is my own assignment, `default_rng(seed).random() < 0.5`; it shows the
mean and range over seeds 11–13 and 100–116.

| Quantity | Builder claim | JSON | Mine (builder split) | Mine (20 splits) |
|---|---|---|---|---|
| Registered E2 within-repo AUC | 0.5061 | 0.5061 | 0.5061 | – |
| Registered equal-repo-weight AUC | 0.325 | 0.3254 | 0.3254 | – |
| Registered M2(b) / M2(c) / M2(a) | 1.21x / 0.95x / 2.20x | 1.2063 / 0.9486 / 2.1994 | same | – |
| Registered E5 FE | +0.92pp [0.23, 1.75] | 0.0092 [0.0023, 0.0175] | 0.0092 | – |
| M1 deployment record | 0.519 [0.454, 0.561] | 0.5185 | 0.5185 (0.5192/0.5231/0.5131) | 0.520 (0.508–0.547) |
| M1 equal repo weight | 0.517 [0.505, 0.529] | 0.5172 | 0.5172 | 0.513 (0.499–0.531) |
| M2(b) | 1.33x [1.21, 1.42] | 1.3303 | 1.3303 (1.2773/1.3524/1.3613) | 1.316x (1.246–1.387) |
| M2(c) | 1.10x [1.01, 1.19] | 1.0971 | 1.0971 | 1.110x (1.043–1.194) |
| M4 = M2(a) | 2.11x, move −0.09x | 2.1119, −0.0875 [−0.150, +0.017] | 2.1119 | 2.119x (2.031–2.196) |
| M3 lane FE | −1.25pp [−2.03, −0.55] | −0.0125 | −0.0125 (−0.0079/−0.0165/−0.0131) | – |
| fail_other: M1 / M2(b) / M3 | 0.469 / 1.31x / −0.92pp | 0.4692 / 1.3067 / −0.0092 | identical | M1 0.469, M2(b) 1.313x (1.26–1.43) |
| fail_third: M1 / M2(b) / M3 | 0.518 / 1.30x / −0.59pp | 0.5179 / 1.3039 / −0.0059 | identical | M1 0.514, M2(b) 1.339x (1.20–1.49) |
| Registered-design null: M1 / eq-weight / M2(b) | 0.477 / 0.279 / 0.86x | 0.4773 / 0.2794 / 0.8595 | 0.4782 / 0.2789 / 0.8708 | – |
| Registered-design null: M2(c) / M3 | 0.78x / +2.45pp | 0.7756 / 0.0245 | not rerun | – |
| Split null (my 30 reps, my splits): M1 / M2(b) | ~0.50 / ~1.0x | 0.5003 / 0.982 | 0.501, 0.499, 0.498 / 0.994, 1.011, 1.007 | – |
| Frozen M1 / M2(b) / M4 | 0.502 / 1.30x / 1.88x | 0.5021 / 1.3005 / 1.8751 | M1 0.5021 | – |
| LPO M1 / eq-weight / repo record | 0.523 / 0.528 / 0.529 | 0.5232 / 0.5277 / 0.5292 | not rerun | – |
| Half-B owners | 94–98 | 98 / 94 / 97 | 98 / 94 / 97 | 90–105 |
| Online records on half-B rows, M2(b) | 1.26x | 1.2565 | 1.243 (20-split mean, split-eligible rows) | – |
| Frozen M3 pool vs lane | 50,716 < 51,181 | same | – | – |
| LPO brute force | 1e-16 | 5.6e-17 | – | – |

Other checks:
- The `reproduction` block shows `all_reproduced` true and `engine_check.all_ok` true.
- Rebuilding the records gives the stored `dep_*` columns with a difference of 0.

## Deviations
From the pre-registration. All are disclosed in `implementation_choices` unless marked.
1. **Null tolerance.**
   - The prereg gives none. The code fixes 0.01 AUC, 0.05x and 0.2pp, plus |z| > 1.96.
   - The protocol log says this was set before any number was computed. I cannot verify the log; it is self-reported.
2. **Eligibility is rebuilt in each design** (dep_fb ≥ 3 or ≥ 5 from the design's own records).
   - The sensitivity design that keeps the registered population changes little: M1 0.519, M2(b) 1.32x, M3 −1.31pp.
3. **Group thresholds (≥ 5 failures) are applied to half B.**
   - This halves the owner set, from 219 to 94–98 owners, and keeps larger owners.
   - Of the +0.12x rise in M2(b), about +0.05x is this sample change: online records on half-B rows give 1.26x.
4. **Frozen within-repository values are degenerate. Not disclosed as such.**
   - All test PRs query at the cutoff, so every PR in a deployment has the same frozen record.
   - 97.4% of frozen within-repository failure/non-failure pairs share a deployment and tie by construction.
   - The repository record is exactly 0.5000 [0.5000, 0.5000].
   - So frozen M1 (0.502) and M2(c) (1.01x) say nothing about within-repository signal. "Lower bound" understates this.
   - Frozen M2(b) and M4 rank across deployments, so they are informative, but on 36 owners.
5. **Null replicates are shared across designs and seeds**, so their z-scores are correlated.
   - I re-ran 100 fresh replicates on the builder's exact splits:
     - M2(b) null means: 1.006, 0.993, 0.994 (SE 0.004).
     - M3 null means: −0.04pp, +0.10pp, 0.00pp (SE 0.04pp).
   - So the seed-13 M3 flag (−0.21pp, z −3.3) and the split-mean M2(b) null of 0.982x (z −3.4) are replicate noise.
     No material bias remains.
6. **The split-mean CI does not include split-assignment variance.**
   - Across my 20 splits the SD is 0.012 (M1) and 0.036x (M2(b)). On a 3-seed mean that adds about 0.007 and 0.02x.
     This is small next to the CI widths.
7. **The M1 repository record (registered 0.510) has no registered E2–E5 value.** It is computed here, and this is
   disclosed.
8. **Everything else matches the prereg**:
   - split assignment, with records from pre-period plus half-A PRs;
   - evaluation on half B only;
   - frozen query time min(open, 2025-10-01);
   - leave-partner-out removing the partner's whole contribution;
   - A = 2 smoothing toward the label's global rate (a disclosed constant look-ahead);
   - repository and owner cluster bootstraps, B = 2000;
   - the reading applied to the original label and the split mean;
   - reproduction before computing; the code stops if reproduction fails.

## Leaks
- **No half-B outcome enters any half-B record.**
  - The builder's Sweep includes `~test | A` and counts closings strictly before the open time.
  - In my engine, flipping every half-B label changes no half-B record (max difference 0.0) on all three labels.
  - My engine reproduces the builder's split values exactly, so the builder's records are the same.
- **No other path.** The model is fit on pre-period PRs only, and their records contain only pre-period outcomes.
  Eligibility uses feedback counts, not labels.
- **Nulls.** Bias-free designs average 0.50 and 1.0x: my split nulls give M1 0.498–0.501 and M2(b) 0.99–1.01x. The
  builder's split, frozen and LPO nulls are within tolerance everywhere except the noise flag above.
- **The registered design is biased on every within-unit metric.** Its nulls are 0.477, 0.279 (equal weight), 0.86x,
  0.78x and +2.45pp.
- **Remaining look-ahead.** The global smoothing rate uses all closed PRs. It is a constant per label and the
  permutations preserve it.

## Simpler explanations
- **A few huge repositories (M1).**
  - The top 10 repositories hold 84% of within-repository pairs.
  - Dropping them gives 0.520. Equal repository weight gives 0.517.
  - Only 48% of repositories with pairs rank above 0.5.
  - The small signal is not a big-repository artefact. It is also barely there.
- **A few huge organisations (M2(b)).**
  - The top 5 owners hold 45% of half-B failures.
  - Without them: 1.27x. Equal owner weight: 1.25x. Median owner: 1.18x. 56% of owners are above 1.0x.
  - The 1.33x is helped by large owners. The typical owner gets about 1.2x.
- **The PR's own account.**
  - M2(b) is 1.33x / 1.31x / 1.30x and M1 equal-weight is 0.517 / 0.513 / 0.504 (fail / fail_other / fail_third).
    The within-owner gain does not come from the author's own comments.
  - fail_other's pair-weighted M1 of 0.469 is a few-repository effect: without its top 10 repositories (76% of
    pairs) it is 0.525.
- **The M3 reversal is record content, not history.**
  - In the split design, the eligible pool against the rest is +0.17pp, and a random lane inside the pool +0.03pp.
  - The record-ranked lane against the rest of the pool is −1.59pp.
  - The reversal shrinks across labels: −1.25pp, −0.92pp, then −0.59pp [−1.26, +0.05] on fail_third. Part of it may
    come from comments by the author or addressed to the agent.
- **Within-repository time trend.** Later PRs fail more often (creation-time AUC 0.54). This works against the lane,
  not for it.

## What may and may not be claimed
May:
1. The registered within-unit figures (E2 0.506; E3 1.2x and "chance"; E5 +0.92pp) were biased toward chance or
   against the record. Their exchangeable nulls are 0.477, 0.86x, 0.78x and +2.45pp.
2. Inside one repository, the deployment record ranks PRs at AUC 0.519 [0.454, 0.561]. With equal repository weight it
   is 0.517 [0.505, 0.529]: barely above chance.
3. Inside one organisation, the riskiest 20% hold 1.33x random [1.21, 1.42]; the typical owner gets about 1.25x.
4. Inside one repository, the riskiest 20% hold 1.10x [1.01, 1.19], a small signal and not chance.
5. By the pre-declared rule, the environment reading holds, and the across-organisation 2.2x stands: 2.11x
   [1.88, 2.34], a move of −0.09x.
6. Within a repository, record-selected lane PRs fail 1.25pp less than the repository's other PRs [−2.03, −0.55] on
   the original label, and 0.92pp less on fail_other [−1.70, −0.22].

May not:
1. Do not cite 0.506, "1.2x inside one organisation", "about chance inside one repository" or "+0.92pp / no safer"
   as within-unit evidence.
2. Do not say records carry no signal inside a repository. Capture is 1.10x, and its CI excludes 1.0.
3. Do not present the environment reading as settled by the data. M2(b)'s CI reaches 1.42x, past the 1.4x threshold.
   The rule passed on the point estimate.
4. Do not use frozen M1 (0.502) or M2(c) (1.01x) as evidence. They are ties by construction.
5. Do not claim lane PRs are safer within a repository on third-party reports: −0.59pp [−1.26, +0.05].
6. Do not read fail_other's M1 of 0.469 as backward ranking. It comes from a few large repositories.
7. Do not carry the 1.33x over to all owners. It is estimated on 94–98 owners with ≥ 5 failures in half B.
8. Do not cite E5's other within-unit figures as unbiased. E7b did not re-estimate them, and they use the same online
   records:
   - equal-repository-weight lane 8.2% vs 8.1%;
   - same-repository benchmark "6–11% worse";
   - typical-owner lanes 1.05 / 0.99 / 0.97.

## The exact sentences RESULTS.md should now use
- **E2** (replacing "within one repository they don't rank individual PRs (within-repo AUC ≈ 0.50)"): "Within one
  repository, once the online-record bias is removed, the deployment record ranks individual PRs barely above chance:
  AUC 0.52 [0.45, 0.56], 0.52 [0.51, 0.53] with every repository weighted equally (E7b, split sample). The registered
  0.506 was computed on a statistic whose null averages 0.48."
- **E3** (replacing "Inside one organisation … the record finds 1.2x random. Inside one repository it finds no more
  than random"): "Inside one organisation the record finds 1.33x random [1.21, 1.42], about 1.25x for the typical
  owner. Inside one repository it finds 1.10x [1.01, 1.19]. Both come from E7b's split sample, in which records exclude
  the evaluated PRs' outcomes. The registered 1.2x and 0.95x sat on nulls of 0.86x and 0.78x. Across organisations the
  record finds 2.11x [1.88, 2.34], so the 2.2x headline stands. By the pre-declared rule (inside-organisation below
  1.4x), what a record captures is still mostly the environment. The interval reaches 1.42x."
- **E5** (replacing "Within a repository, lane PRs fail slightly more often … +0.9pp [+0.2, +1.8]" and "within a
  repository lane PRs are no safer"): "Within a repository, PRs that the deployment record puts in the 20% lane fail
  1.25pp less often than the repository's other PRs [−2.03, −0.55], once records exclude the evaluated PRs' outcomes
  (E7b, split sample). The figure is −0.92pp [−1.70, −0.22] on fail_other and −0.59pp [−1.26, +0.05] on third-party
  reports. Most of the lane's gap still lies between repositories. The registered +0.92pp sat on a null of +2.45pp."
- **Summary lines (items 6 and 2, and the "1.2x inside one" mentions)**: "2.2x across organisations, 1.3x inside one
  organisation, 1.1x inside one repository (E3, re-estimated in E7b)."

## Reproduction
I wrote the scripts below in scratch. They may be cleared. Run them from the repository root with `nice -n 10`, one at
a time. Each takes under 2 minutes.
- `my_split.py OUT 30` is my own engine, written before I read the builder's code:
  - sorted-sweep records over pre-period plus half-A PRs;
  - the E3 record model fit on pre-period PRs;
  - M1 by within-repository ranks;
  - M2(b) with tie-aware capture per owner (≥ 2 deployments, ≥ 5 failures);
  - nulls permute failures among test PRs with feedback inside the repository (M1) or the owner (M2(b));
  - 20 splits with my own assignment;
  - a leak test that flips half-B labels.
- `check2.py` runs my engine on the builder's assignment (`default_rng(seed).permutation`; first floor(N/2) form A). It
  adds M3 and the history-only controls.
- `null3.py` runs 100 fresh null replicates for split M2(b) and M3.
- `simple.py` computes the unit-weight and concentration checks and the frozen tie share.
- Builder: `nice -n 10 python3 research/studies/E_agent_prs_in_the_wild/within_unit_bias.py`. I did not re-run it; my
  engine matched its JSON exactly.
- Data: `data/cache/E/e4_features.parquet` and `data/cache/E/clean_labels.parquet`.
