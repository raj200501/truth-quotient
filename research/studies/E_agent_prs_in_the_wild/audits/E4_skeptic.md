# E4 skeptic audit: is reliability really local?

Target: `research/RESULTS.md` (short-version item 7, section E4, "What this implies" item 3), `local_reliability.py`,
`results/local_reliability.json`.
Data: `data/cache/E/e4_features.parquet` (332,406 closed PRs). All computations are read-only and use the study's own
feature construction (Laplace A=2, leakage-safe prior counts, test = PRs opened on or after 2025-10-01).
Scripts: `/tmp/claude-0/s/069309310786/scratchpad/verify_e/e4common.py` and `s0_*.py` to `s20_*.py` in the same folder.
Unless stated otherwise, intervals are 95% percentile bootstraps clustered by repository (2,000–4,000 draws) and p-values
are two-sided.

## Bottom line

| Claim | Verdict | Corrected statement |
|---|---|---|
| **B. Inside multi-agent repos, local failure record 0.63 vs record elsewhere 0.45, diff +0.18 [0.00, 0.25], p=0.02** | **Fails** | 80% of the pairs come from one repository, and the "elsewhere" record is stale. When no single repo carries more than 13% of the weight, the local edge for failure reports is +0.01 to +0.05 and never significant. Against the product's last-30-days record elsewhere, the published pooled edge is **+0.001**. |
| B. For merges, local and elsewhere tie (−0.005) | **Fails, in the other direction** | The tie is the same one-repo artifact. Under every other weighting, the local record ranks merges better: +0.03 to +0.08, mostly significant. |
| A. ~30% repo vs ~10% product (ICC 0.29/0.33 vs 0.11/0.07) | **Holds for failure; fragile for merge** | Failure: repo 0.31–0.33, product 0.06 (0.055–0.065 including product × quarter terms) in crossed models, with or without time effects. Merge: once product × quarter effects are allowed, repo 0.23–0.26 vs product 0.23–0.32. The product share rests on 6 groups (merge 95% CI 0.04–0.60). |
| C. Informative after 3–5 PRs, plateau after a few dozen | **Holds, with caveats** | Exact reproduction, tight CIs. The plateau holds once recency is held fixed (around 10–20 items). But the curve tracks the repo's record (it is identical in every bucket), and early records go stale. |
| D. Failure risk does not transfer within an owner (0.51); merge habits do (0.65) | **Merge holds; failure fails** | 0.51 comes from the logistic-regression scoring and from thin evidence. The raw same-owner failure rate gives 0.548 [0.512, 0.584]: 0.59 [0.52, 0.66] with ≥10 same-owner feedback PRs and 0.64 [0.57, 0.70] with ≥30. Any product's same-owner record does as well. |

"Reliability is local" in the sense the text uses, **an agent's reliability is specific to the repo and product records
don't transfer**, is not supported by E4. What survives is narrower:
- outcome rates are largely a property of the repository or owner (its reviewers or its codebase; the data cannot
  tell which);
- they are learned within a handful of PRs;
- records must be recent.

The one large "local" effect (openclaw/openclaw, Claude Code vs Codex, Feb–Mar 2026) tracks a **product-wide** change.
Outside openclaw, Codex's failure-report rate rose from 0.04–0.07 to 0.13–0.15 across 700–1,200 repositories. A recent
record from elsewhere sees that change; the cumulative record the study used does not.

## 0. Reproduction (`s0_reproduce_B.py`, `s7_icc.py`, `s9_time_to_trust.py`, `s10_plateau_and_D.py`, `s19_repro_misc.py`)
Every published number reproduces exactly.

| Quantity | Published (JSON) | Recomputed |
|---|---|---|
| B fail: local / overall / elsewhere / claims | 0.625 / 0.521 / 0.449 / 0.575 | 0.6250 / 0.5214 / 0.4491 / 0.5752 |
| B fail: local CI; elsewhere CI | [0.557, 0.649]; [0.389, 0.571] | identical (seed 0, B=1000) |
| B fail: local − elsewhere | +0.176 [0.003, 0.248], p_boot_le_0 = 0.022 | identical |
| B merge: local / elsewhere / diff | 0.587 / 0.591 / −0.005 | identical |
| B fail sample | 42,516 PRs, 574 repos, 889,610 pairs | same; **only 403 repos contribute any pair** |
| A ICC repo (merge / fail) | 0.293 (567) / 0.325 (273) | identical |
| A ICC product (merge / fail) | 0.113 / 0.065, 6 groups | identical |
| A noise share (merge / fail) | 0.107 / 0.275 | identical |
| C AUCs, all 14 cells; first-k r (k = 1, 5, 10, 20) | e.g. 0.737 / 0.635 at 3–5; 0.407, 0.638, 0.704, 0.762 | identical |
| D same-owner record (merge / fail) | 0.653 / 0.511 | 0.6534 / 0.5113 |

Note: RESULTS.md says "ICC 0.29 merge, 0.33 failure; 567 multi-agent repos". The failure ICC uses only 273 repos
(585 deployments).

## B. The fleet question

### B1. The pairs are weighted by repo size squared, and one repo is the result (`s1_concentration.py`)
`cross_agent_auc` pools concordant pairs over all repos. Each repo therefore counts in proportion to
n_pos × n_neg across agents, which is quadratic in its size.

| Failure outcome | Share of the 889,610 cross-agent pairs | Local | Elsewhere |
|---|---|---|---|
| openclaw/openclaw (Claude Code 1,884 vs Codex 969 test PRs, 668 failures) | **79.7%** | 0.628 | 0.446 |
| github/gh-aw (Copilot 4,437, Claude Code 122, Codex 10) | 6.0% | 0.674 | 0.258 |
| gastownhall/gastown | 1.5% | 0.731 | 0.403 |
| mlflow/mlflow | 1.4% | 0.461 | 0.565 |
| PrefectHQ/prefect | 1.4% | 0.478 | 0.555 |

- Top 5 repos: 89.9% of pairs. The Kish effective number of repos is **1.6** (merge: 3.8; openclaw holds 43.8%).
- Pooled local vs elsewhere as the largest repos are dropped:
  - all repos: 0.625 vs 0.449;
  - without the top 1: 0.613 vs 0.463;
  - without the top 3: 0.571 vs 0.565;
  - without the top 5: 0.598 vs 0.567;
  - without the top 10: 0.578 vs 0.538.
- Repo by repo, local beats elsewhere in 142 repos and loses in 150 (111 ties). Sign test p=0.68; Wilcoxon p=0.25.
  Restricting to repos with ≥100 pairs gives 48 vs 50.
- openclaw's "deployments" are populations, not deployed systems: 926 distinct Claude Code authors and 282 Codex
  authors. gh-aw's Claude Code "deployment" is mostly `github-actions[bot]` (163 of 255 PRs).

"Inside multi-agent repos, a product's record ranks…" reads as a statement about repos. Under the published weighting,
it is a statement about openclaw/openclaw.

### B2. Every score under every weighting (`s17_weights.py`, `s18_master_B.py`)
In the table, "Recent elsewhere" means the product's PRs in other repos that closed in the 30 days before this PR
opened. "Adjusted elsewhere" means product effects from a repo-fixed-effects model, fit on other repos with data that
closed before the test month. Cells give local minus the comparator, with CI and two-sided p.

**Failure reports** (published: local 0.625)

| Weighting (largest repo's weight) | Local | Elsewhere, as published | Recent elsewhere (30 d) | Adjusted elsewhere | Local − published elsewhere | Local − recent elsewhere |
|---|---|---|---|---|---|---|
| Pairs, as published (79.7%) | 0.625 | 0.449 | **0.624** | 0.567 | +0.176 [0.002, 0.249] p=0.048 | **+0.001 [−0.028, 0.161] p=0.94** |
| √pairs (17.0%) | 0.594 | 0.508 | 0.569 | 0.538 | +0.086 [0.023, 0.135] p=0.008 | +0.025 [−0.015, 0.072] p=0.22 |
| Approx. inverse variance (16.3%) | 0.599 | 0.480 | 0.557 | 0.512 | +0.119 [0.056, 0.169] p<0.001 | +0.042 [0.001, 0.095] p=0.048 |
| Pairs capped at 95th pct (2.1%) | 0.592 | 0.538 | 0.562 | 0.548 | +0.054 [−0.002, 0.110] p=0.06 | +0.030 [−0.024, 0.083] p=0.27 |
| Pairs, top-5 repos removed (12.7%) | 0.598 | 0.567 | 0.578 | 0.575 | +0.032 [−0.034, 0.101] p=0.35 | +0.021 [−0.047, 0.088] p=0.50 |
| Repo-equal (0.2%) | **0.546** | 0.516 | 0.522 | 0.523 | +0.031 [−0.017, 0.078] p=0.21 | +0.024 [−0.020, 0.071] p=0.30 |

- Some weightings favor the local record: √pairs and inverse variance, both of which still give openclaw 16–17%.
  Against the stale published comparator they show a significant edge (+0.09, +0.12). Against the recent comparator
  only one of the six weightings is significant, and only barely (lower bound 0.001).
- The other three weightings keep every repo at or below 13%. There, none of the 15 comparisons (5 comparators × 3
  weightings) is significant, and the local edge is +0.01 to +0.05.
- In a typical multi-agent repo (repo-equal), the local record ranks failure reports at **0.546 [0.511, 0.582]**.
- Recomputed CIs for the targets asked about:
  - top-5 repos excluded: local 0.598 [0.529, 0.665], elsewhere 0.567 [0.500, 0.631], diff +0.032 [−0.033, +0.102],
    p=0.32;
  - repo-equal: local 0.546 [0.511, 0.582], elsewhere 0.516 [0.476, 0.556], diff +0.031 [−0.018, +0.078], p=0.20.

**Merges**: the published "tie" is the artifact. The local record wins everywhere else.

| Weighting | Local | Elsewhere | Local − elsewhere | Local − recent elsewhere |
|---|---|---|---|---|
| Pairs, as published (43.8%) | 0.587 | 0.591 | −0.005 [−0.074, 0.159] p=0.97 | +0.112 [0.029, 0.167] p=0.004 |
| √pairs | 0.655 | 0.602 | +0.053 [0.017, 0.093] p=0.003 | +0.066 [0.033, 0.097] p<0.001 |
| Pairs capped at 95th pct | 0.673 | 0.618 | +0.056 [0.019, 0.095] p=0.002 | +0.049 [0.015, 0.085] p=0.005 |
| Top-5 repos removed | 0.659 | 0.583 | +0.076 [0.007, 0.162] p=0.023 | +0.059 [−0.012, 0.149] p=0.14 |
| Repo-equal | 0.647 | 0.611 | +0.036 [0.005, 0.068] p=0.027 | +0.034 [0.004, 0.063] p=0.02 |

The robust reading of B is the **reverse of the published one**:
- a product's local record ranks merges across agents modestly better than its record elsewhere;
- for failure reports there is no robust local edge.

So "To decide which agent to trust in a given repo, you need that repo's failure history" is not supported. Neither is
implication 4 ("Choosing among several agents in one repo needs local failure history").

### B3. The bootstrap and the p-value (`s4_bootstrap.py`)
- **One-sided, reported as if two-sided.** `p_boot_le_0` is the one-sided tail P(d ≤ 0) = 0.022. The matching
  two-sided p is 0.044–0.049:
  - 50 seeds at the published B=1000: median two-sided p 0.048, and one-sided p ranges 0.014–0.037;
  - B=20,000: one-sided p 0.0246, two-sided 0.049, CI [0.0007, 0.251].
- **Seed-fragile.** 34% of the 50 seeds give a 95% CI that includes 0. "p=0.02" with a CI touching 0.00 is overstated.
- **Not a valid cluster bootstrap.** The bootstrap needs many clusters with none dominant, and here the Kish effective
  number is 1.6.
  - The distribution is a mixture driven by how often openclaw is drawn: 11,531 of 20,000 draws lie between 0.158 and
    0.193, near openclaw's own value.
  - **Every** draw with d ≤ 0 lacks openclaw. P(d ≤ 0 | openclaw drawn) = 0; P(d ≤ 0 | not drawn, 36.7% of draws) =
    6.7%.
  - So the "p" measures how often resampling leaves out one repo.
- **Clustering by repo is necessary but not sufficient.**
  - Resampling owners instead of repos (340 owners) gives CI [−0.008, 0.254], p=0.064.
  - The comparator is a product-level score, so repos that share a product pair share its shocks. 86% of failure pairs
    are one product pair (Claude Code vs Codex), and 98% of month-matched pairs fall in Feb–Mar 2026.
  - The number of independent units behind "records elsewhere don't transfer" is closer to a handful of product-pair ×
    period cells than to 403 repos.
- **Multiplicity.** Six paired tests were run (3 per outcome). The highlighted p would not survive any correction.

### B4. Time: the local record wins because it is recent, not because it is local (`s5`, `s6`, `s13`, `s14`)
- **The comparator is stale.** `bur_*` counts the product's PRs in all other repos since 2024-12. Products drift. The
  table gives failure-report rates among feedback PRs, **excluding openclaw**:

| Month | Codex | Claude Code | Copilot |
|---|---|---|---|
| 2025-10 | 0.044 (181 repos) | 0.096 | 0.135 |
| 2025-12 | 0.038 (82 repos) | 0.080 | 0.105 |
| 2026-01 | 0.066 (119 repos) | 0.095 | 0.098 |
| 2026-02 | **0.128 (710 repos)** | 0.091 | 0.095 |
| 2026-03 | **0.146 (1,244 repos)** | 0.095 | 0.094 |

  In Feb–Mar 2026, Codex's cumulative record elsewhere still said "safer than Claude Code" (openclaw test PRs: mean
  elsewhere score 0.066–0.087 vs 0.087–0.090). Its current record elsewhere said the opposite.
- **A recent product record from elsewhere matches the local record.** On the published pairs, the product's
  last-30-days record in other repos scores 0.624 against the local record's 0.625. In openclaw it scores 0.647 vs 0.628.
- **Where the gap lives in time** (month-matched pairs, local vs elsewhere):

| Test month | Share of pairs | Local | Elsewhere | Excluding openclaw |
|---|---|---|---|---|
| 2025-10 / 2025-11 | 0.4% / 0.2% | 0.38 / 0.42 | 0.68 / 0.71 | same |
| 2025-12 / 2026-01 | 0.6% / 0.9% | 0.71 / 0.55 | 0.63 / 0.51 | same |
| 2026-02 | 41.9% | 0.547 | 0.346 | 0.595 vs 0.250 |
| 2026-03 | 56.1% | 0.660 | 0.457 | 0.578 vs **0.577** |

  The local edge is a Feb–Mar 2026 event. In late 2025, the few cross-agent comparisons went the other way.
- **The local signal is short-lived.** A local record that ignores the last 30 days ranks failures at:
  - 0.387 pooled (openclaw 0.356);
  - 0.506 with the top-5 repos excluded;
  - 0.502 repo-equal.

  On PRs whose 30-day-lagged local record already has ≥3 feedback PRs (26,122 PRs), the full record beats the lagged
  one by +0.034 [0.009, 0.069] with the top 5 excluded. It is a recent-burst signal, not a stable trait of "this agent
  in this repo".
- **Time matching does not rescue the claim outside openclaw.** Restricting pairs to the same repo and the same week
  gives:
  - top 5 excluded: local 0.529 vs elsewhere 0.511;
  - repo-equal: 0.568 vs 0.501, diff +0.066 [0.001, 0.136].

  Restricting to the same month gives repo-equal 0.532 vs 0.513, diff +0.019 [−0.039, 0.076]. Inside openclaw, the
  edge persists within weeks (0.632 vs 0.351). It is a contemporaneous product difference, and the recent record from
  elsewhere sees it.

### B5. Reviewer culture and people (`s2_openclaw.py`, `s15_misc.py`)
- Cross-agent pairs cancel any reviewer culture that is constant within a repo, and time-matched pairs also cancel
  culture that drifts. Neither design leaves a robust failure edge outside openclaw (B2, B4).
- openclaw is not explained by a few people. Codex PRs fail more for prolific authors (0.272; authors with ≥30 test
  PRs) and for everyone else (0.348). The Claude Code figures are 0.178 and 0.195. An author's own prior record in
  openclaw ranks cross-agent pairs at 0.565, below the deployment record's 0.628.
- That is a product-level difference, and it is visible elsewhere (B4). It is evidence **against** "reputations from
  elsewhere don't carry over", not for it.

### B6. Claims vs local record
"Local beats the PR's claims by +0.05 (p=0.005)" also holds only under pair weighting.
- Repo-equal reverses it: claims (an inverted-assurance model trained on pre-cutoff data from all repos) score 0.613 vs
  local 0.546, local − claims = −0.067 [−0.112, −0.021], p=0.004.
- With the top 5 excluded: +0.044 [−0.025, +0.107], p=0.22.

## A. Repo or agent? (`s7_icc.py`, `s8_icc_time.py`)
- **The estimator is not the problem.**
  - `icc1` is the standard ANOVA ICC(1) for unbalanced groups, with n0 = (N − Σnᵢ²/N)/(k−1).
  - A crossed REML model (rate ~ 1 + (1|repo) + (1|product), deployments in multi-agent repos) gives:
    - merge: repo 0.326, product 0.153, residual 0.521 (binomial noise 0.099, deployment-specific 0.422);
    - failure: repo 0.322, product 0.061, residual 0.618 (noise 0.272, deployment-specific 0.346).
- **The product share rests on 6 groups.** Group sizes are 2,294 / 1,491 / 741 / 214 / 107 / 55 deployments (n0=650).
  - The estimator's sampling SD at the estimate is 0.077 (merge) and 0.053 (failure).
  - Inverting a parametric test gives 95% intervals for the true product share of **[0.04, 0.60] (merge)** and
    **[0.02, 0.44] (failure)**.
  - The repo shares are tighter: merge 0.293 [0.197, 0.382], failure 0.325 [0.204, 0.439].
  - "~30% vs ~10%" holds for these six products in this window, but as a statement about agent products in general the
    two intervals overlap.
- **The one-way ICCs were added up as if they were a decomposition, on different samples.** The repo ICC uses
  multi-agent repos; the product ICC uses all deployments. The crossed model on a single sample puts the merge product
  share at 0.15, not 0.11.
- **Time.**
  - Deployments in the same repo are contemporaneous, while the same product spans 2024-12 to 2026-03 and drifts (B4).
  - Merge, adding product × quarter effects (quarter of each deployment's median PR): repo 0.228, product 0.221,
    product × quarter 0.099.
  - Merge, also adding a quarter effect: repo 0.256, product 0.186, product × quarter 0.046, quarter 0.141.
  - **For merges, the repo > product ordering disappears.** For failure it survives: repo 0.314–0.315, product +
    product × quarter 0.055–0.065.
- **Interpretation.** A shows that failure-**report** rates are about one-third a property of the repo. A repo
  component is what reviewer culture predicts, and also what codebase difficulty predicts. Nothing in E4 separates the
  two, and neither is "agent reliability".

## C. Time to trust (`s9_time_to_trust.py`, `s10_plateau_and_D.py`, `s15_misc.py`)
- **The numbers hold.** Repo-clustered CIs are tight, for example 3–5 PRs: merge 0.737 [0.723, 0.752], failure 0.635
  [0.610, 0.656]. The 101+ bucket is thin:
  - failure: 21 effective repos, top deployment 15.8% of PRs, CI [0.691, 0.773];
  - merge: 48 effective repos, CI [0.726, 0.850].
- **It is the repo's record.** The all-agents repo record matches the deployment record in every bucket, for example
  failure 3–5: 0.648 vs 0.635. In multi-agent repos at 1–5 feedback PRs, the repo record beats the deployment record
  (0.575 vs 0.551; 0.651 vs 0.624).

  The deployment's own record beats other agents' records in the same repo at every depth (for example 0.665 vs 0.559
  at 6–10 feedback PRs), and it overtakes the pooled repo record from 6–10 on. This is the only E4 evidence of
  agent-specific signal that survived this audit, and it is a pooled, between-deployment comparison, not the
  cross-agent design.

  So "time to trust" is mostly time to learn a repository's reviewers.
- **Plateau, with recency held fixed.** The design uses deployments with ≥80 items; the target is items 61–80 and the
  predictor is the last k items before them. Correlations:
  - failure, 284 deployments: k=5 0.60, k=10 0.73, k=20–40 0.75, k=60 0.72 (ceiling 0.88);
  - merge, 689 deployments: k=5 0.64, k=10 0.71, k=20–40 0.75–0.77, k=60 0.76 (ceiling 0.90).

  The plateau claim survives; if anything it arrives earlier, at 10–20 items.
- **But early records go stale.** Same panel (396 deployments with ≥60 feedback PRs), same target (items 41–60):
  - a deployment's **first** 5 feedback PRs correlate at r=0.29; the 5 just before the target at 0.52;
  - merge (929 deployments): 0.51 vs 0.68 (`s20_stale.py`).

  "Informative after 3–5 PRs" is true only if the record is kept current. The published first-k plateau (0.762 at k=20,
  0.759 at k=40) compares different panels with different targets. On a fixed panel and target it is 0.657 → 0.759.
- **The product record elsewhere stays weak in pooled prediction even when recent** (failure 0.52–0.58, both
  versions). That part of "local" survives, but it is "outcomes are repo-level", already shown by A.

## D. Warm start (`s10_plateau_and_D.py`, `s11_D_rawrates.py`, `s16_D_strata.py`)
- **Merge holds.** Same-owner product record, raw rate: 0.654 [0.630, 0.676]. Any product's same-owner record: 0.640.
  Product at other owners: 0.521.
- **Failure: "don't transfer at all (0.51)" does not hold.**
  - **Method.** B and C score with the raw smoothed rate; D uses a logistic regression on (merge rate, fail rate,
    log n). Scored like B and C, the same-owner failure rate gives **0.548 [0.512, 0.584]**, versus 0.511 for the LR.
    The LR adds +0.14 on log n and −0.23 on merge rate.
  - **Evidence.** At these cold starts:
    - 10.5% have no same-owner feedback PRs, and 27% have 1–2;
    - 57% have no prior same-owner failure.

    Thin evidence pushes any record-based AUC toward 0.5.

| Same-owner feedback PRs for this product | n (failures) | Same product, same owner | Same product, other owners | Any product, same owner |
|---|---|---|---|---|
| any (published subset) | 5,431 (471) | 0.548 [0.512, 0.584] | 0.548 [0.512, 0.587] | 0.564 [0.532, 0.601] |
| ≥10 | 2,114 (173) | **0.592 [0.521, 0.655]** | 0.524 [0.457, 0.591] | 0.597 [0.542, 0.658] |
| ≥30 | 1,272 (112) | **0.637 [0.574, 0.704]** | 0.546 [0.460, 0.626] | 0.637 [0.575, 0.713] |

- Failure-report rates carry over within an owner once there is evidence. They do so the same way merge habits do: any
  product's record at that owner predicts as well as this product's. What transfers belongs to the owner (reviewers or
  codebase), not to the product.
- The transfer is weaker than a local record at similar depth (0.70–0.73 at 11–50 feedback PRs), but it is not zero.
- Implication 3 ("failure risk has to be learned in each repo") and "a new repo inherits merge priors (0.65) but not
  failure risk (0.51)" should be withdrawn.

## Suggested corrections to RESULTS.md (not applied)
- **Short version, item 7, bullet 2.** Replace with: "Inside repos running several agents, a product's local record
  ranks which agent's PR merges somewhat better than its record elsewhere (+0.03 to +0.08 AUC). For failure reports
  there is no robust local edge (+0.01 to +0.05, n.s.). The earlier 0.63 vs 0.45 came 80% from one repository and from a
  stale product record: the product's last-30-days record elsewhere ranks the same pairs at 0.62."
- **Item 7, bullet 4; E4 implications 3–4; "What this implies" item 3.** Drop "product-level rankings don't transfer",
  "only local failure history ranks the agents", and "not failure risk (0.51)". Replace with:
  - records must be recent;
  - Codex's 2026 failure-report jump was visible in its record elsewhere within a month;
  - within an owner, both merge and failure-report rates carry over (0.65; 0.59–0.64 with ≥10–30 feedback PRs), and they
    belong to the owner, not the product.
- **E4-A.** Report the crossed-model split: failure repo 0.31–0.33 vs product 0.06 (robust); merge repo 0.23–0.33 vs
  product 0.15–0.32 (depends on modeling time). Give the product-share interval (6 groups) and the 273-repo base for failure.
- **E4-B.** Report n_pairs concentration, the Kish effective n, repo-equal and top-5-excluded estimates, and two-sided
  p-values.
- **E4-C.** Add that the curve is the repo's record and that early records go stale.

## Scripts (all in `/tmp/claude-0/s/069309310786/scratchpad/verify_e/`)
- `s0_reproduce_B.py` reproduces B.
- `s1_concentration.py` covers pair concentration, exclusions and repo-equal weighting.
- `s2_openclaw.py` describes the dominant repos.
- `s3_time_matched.py` runs repo × month and repo × week pairs.
- `s4_bootstrap.py` covers seeds, the two-sided p, the openclaw mixture, owner clustering and sign tests.
- `s5_recency.py` and `s6_recency_paired.py` compute recent and lagged records and the Codex/product drift by month.
- `s7_icc.py` gives the ICC CIs and the crossed REML; `s8_icc_time.py` adds the time-aware REML.
- `s9_time_to_trust.py` gives C's CIs, the multi-agent split and the fixed panel.
- `s10_plateau_and_D.py`, `s11_D_rawrates.py` and `s16_D_strata.py` cover the recency-fixed plateau and D.
- `s12_adjusted_elsewhere.py` fits the repo-FE product effects.
- `s13_pairs_months.py` breaks B down by product pair and month; `s14_codex_shift.py` tracks product drift outside
  openclaw.
- `s15_misc.py` covers threshold sensitivity, openclaw authors and C with a recent comparator.
- `s17_weights.py` and `s18_master_B.py` build the weighting × comparator tables.
- `s19_repro_misc.py` reproduces the remaining published numbers.
- `s20_stale.py` compares the first and the most recent k records on one panel.
