# Independent verification: `robustness_claims_routing.py`

**Scope:** E1 claim effects and E3 record routing on three failure labels (any / other / third). The analyst's files are
`robustness_claims_routing.py` → `results/robustness_claims_routing.json`.

**Verdict: confirmed, with issues.** Every one of the 20 headline entries reproduces. There is no leakage, and the
clusters and the specification are right. The issues concern interpretation:

- The third-label E1 null depends on which feedback-volume control is used.
- The within-owner "description beats record" result holds for top-20% capture, not for AUC.
- The description baseline's within-owner edge is explained by review volume, an explanation the analysis does not
  test (section 5).

## 1. Method
I wrote my own code before opening the analyst's script, then froze my numbers. Scratch files are in
`/tmp/claude-0/s/069309310786/scratchpad/robust/verify_claims_routing/`; the frozen file is `FROZEN_numbers.json`
(sha256 `0e6dc110…`). The implementations are separate from the analyst's:

| Component | How I built it |
|---|---|
| Within-repo LPM | numpy with demeaning, CR1 repository-clustered variance (statsmodels small-sample factor) and normal CIs |
| Leakage-safe prior counts | Vectorized searchsorted over group-offset keys; equals the stored `dep_*` on 332,406/332,406 PRs (`any`) |
| Within-group statistics | Tie-aware expected capture and concordance from one tie table; unit-tested against brute force |
| Uncertainty | Own cluster bootstraps, B = 2000, different seeds |

The inputs are the analyst's: `prs.parquet`, `clean_labels.parquet`, and checkbox counts recounted from `bodies.parquet`.

## 2. Headline numbers: analyst vs replication
All 20 headline entries were recomputed, including every third-label primary. pp = percentage points; WO = within
owner (primary set: at least 2 deployments and at least 5 test failures on the label); WR = within repository (at least
5 failures).

| Headline | Analyst | Replication | Match |
|---|---|---|---|
| E1 assure, feedback, any (= summary.json) | +1.83 [+1.31, +2.35] | +1.827 [+1.307, +2.347] | yes |
| E1 assure, feedback, other | +2.11 [+1.57, +2.66], base 8.4% | +2.114 [+1.572, +2.655], base 8.44% | yes |
| **E1 assure, feedback, third** | +0.21 [−0.17, +0.59], base 5.3% | +0.211 [−0.172, +0.593], base 5.33% | yes |
| E1 assure, all closed, any / other / third | +1.02 / +1.03 / +0.02 | +1.020 / +1.032 / +0.021, same CIs | yes |
| **E1 assure, third, volume counted on third** | +0.43 [+0.07, +0.80] | +0.435 [+0.073, +0.797] | yes¹ |
| **Copilot assure, any vs third** | +3.48 vs −0.03 [−0.61, +0.56] | +3.479 vs −0.029 [−0.613, +0.555] | yes¹ |
| E1 disclose, any / other / **third** | +2.07 [+1.35, …] / +2.25 / +0.29 | +2.067 [+1.355, +2.780] / +2.245 / +0.291 | yes¹ |
| Disclose → merged, any / **third** | −3.53 / −3.45 | −3.530 [−4.718, −2.341] / −3.449 [−4.637, −2.261] | yes |
| E3 pooled record top 20%, any (= triage_value 0.44) | 44.0% [39.5, 47.6] | 43.99% [39.47, 47.66] | yes |
| E3 pooled, other / **third** | 46.2 / 45.8 [40.6, 50.8] | 46.21 / 45.80 [40.62, 50.40] | yes² |
| WO capture, any (219 owners): record / description / both | 24.1 / 28.7 / 30.8 | 24.13 / 28.70 / 30.80 | yes |
| WO capture, other (147 owners) | 24.1 / 31.5 / 31.8 | 24.12 / 31.53 / 31.83 | yes |
| **WO capture, third (97 owners)** | 24.9 / 23.4 / 26.1 | 24.90 / 23.45 / 26.06, CIs within 0.3 | yes |
| WO AUC, any / other / **third** (record) | 0.578 / 0.574 / 0.587 | 0.5776 / 0.5738 / 0.5871 | yes |
| WO AUC, description; both (all labels) | 0.599/0.620/0.538; 0.636/0.645/0.596 | 0.5994/0.6197/0.5375; 0.6357/0.6453/0.5959 | yes |
| WO median per-owner record capture | 18.6 / 18.0 / 18.0 | 18.57 / 18.00 / 18.00 | yes² |
| WO record minus description, capture | −4.6 / −7.4 / **+1.5** [−3.6, +5.7] | −4.57 / −7.41 / +1.46 [−3.4, +5.9] | yes |
| WR record: capture (AUC) | 19.0 / 17.9 / **18.4** (0.508/0.452/0.501) | 18.97 / 17.95 / 18.37 (0.5076/0.4520/0.5008) | yes |
| WR description | 27.2 / 30.1 / **23.1** | 27.17 / 30.07 / 23.11 | yes |

After reading the code, every point estimate in the analyst's JSON agrees with mine to 4 decimals.

¹ The three 0.01pp display differences (1.35 vs 1.36, 0.56 vs 0.55, 0.43 vs 0.44) come from double rounding: the JSON
stores 5 decimals (0.013551 → 0.01355), and the summary rounds again in pp. The stored values are identical to mine.

² The CI bounds that differ (third pooled upper 50.8 vs 50.4; median CIs) differ only by seed. The pooled bootstrap is
dominated by a few large repositories, and medians of per-owner capture are discrete.

**Analyst's deviations, checked**
- **Checkbox recount:** confirmed. On pandas 3, `str.count` with a compiled pattern drops MULTILINE and IGNORECASE (toy
  test: 1 vs 3 matches). `str.contains` keeps the flags, so the claim flags are unaffected. The stored counts are used
  by no other E script.
- **Description model trained on E3 rows:** immaterial for `any` and `other`. Training on all pre-cutoff PRs with
  feedback gives WO 28.7 / 32.0 / 25.6, against 28.7 / 31.5 / 23.4.

## 3. Leakage, cluster units, specification
**Leakage:** none material.
- Records use only PRs closed strictly before the focal PR opened. Two independent rebuilds confirm this.
- Records are rebuilt on the outcome's label (code: `Xv[has_human_feedback, human_fail_report] = fb_v, fail_v` before
  `prior_counts`), and my per-label rebuilds reproduce every per-label number.
- Models and scalers are fit on pre-cutoff rows only.
- Two residual channels, both inherited from triage_value.py, are immaterial:
  - The smoothing target uses all closed PRs, including the test period. A pre-cutoff target moves pooled and WO
    capture by at most 0.13pp.
  - A prior PR's failure flag can be posted after it closed (first flagged item more than a minute after close for
    3.2 / 3.7 / 5.4% of failed PRs). Counting a failure only once its first flagged item predates the focal PR's opening
    moves every routing number by at most 0.22pp.

**Cluster units:** correct throughout.

| Numbers | Cluster | Method |
|---|---|---|
| E1 | Repository | Analytic, as analyze.py, plus a bootstrap in which each drawn copy keeps its own fixed effect |
| Pooled routing | Repository | Bootstrap. An owner-cluster bootstrap gives almost the same interval (any: [39.4, 47.9]) |
| Within owner | Owner | Bootstrap |
| Within repository | Repository | Bootstrap |

Bootstraps hold the fitted models fixed. This is documented, but it omits training uncertainty.

**Specification:** matched.
- E1 is reproduced exactly (max abs diff 0.0). It is rerun per label among PRs with feedback, among all closed PRs, and
  per agent product.
- triage_value.json and the track_record.json failure task are reproduced exactly.
- Pooled, WO and WR results are given for each label, with median per-owner capture, the description baseline with the
  specified features, WO AUC and top-20% capture for record, description and both, and owner-clustered CIs.
- **End-to-end run:** a copy of the script that wrote to scratch ran from the repo root in 331 s (exit 0). Its JSON is
  identical to the committed `results/robustness_claims_routing.json` in every field except `runtime_seconds`.
- No existing script or result was modified, and no annotator model or vendor names appear in the analyst's files.

## 4. Issues of interpretation
1. **The third-label E1 null depends on the feedback-volume control.**

   | Specification (third label) | Assurance effect | Significant? |
   |---|---|---|
   | Specified one: volume counted on any | +0.21 [−0.17, +0.59] | no |
   | Volume counted on third, among PRs with feedback | +0.43 [+0.07, +0.80] | yes |
   | All closed PRs, no volume control (analyst's JSON) | +0.50 [+0.36, +0.64] | yes |

   In pp the effect shrinks by 76–88% from the any label. Relative to each label's base rate it falls from +18% (any)
   to +4–8% (third). Read "the assurance penalty is much smaller on independent reports", not "it is zero".
2. **"Description beats record within owners" holds for top-20% capture only.**
   - On pair-weighted WO AUC the paired difference is n.s. for any (−0.022 [−0.093, +0.035]) and other (−0.046
     [−0.123, +0.025]).
   - On third the record leads (+0.050 [+0.006, +0.079]).
   - For any, the capture difference only just excludes zero (upper bound −0.1).
3. **The third-label description model is fragile.** Its WO capture runs from 22.6% to 25.6% across reasonable
   specifications (stored counts, no agent dummies, all pre-cutoff training rows). Because the model is fit on pooled
   data, it gives description length a negative weight (−0.048).

## 5. Alternative explanation the analysis missed: review volume
The label is "at least one regex-flagged item among the PR's feedback items". PRs that draw more items get more chances
to be flagged:
- On the primary WO sample, the failure rate rises from 4.3% (1 item) to 33.2% (10+ items) on `any`, and from 3.6% to
  23.5% on `third`.
- Description length predicts how much feedback a PR draws. Within owners, the description model ranks "PR draws ≥3
  items" at AUC 0.65 / 0.67 / 0.59 and the record at 0.54 for every label.

Tests on the primary owner set, owner-cluster bootstrap, B = 2000. Item counts are used to evaluate, never as features.

| Label | Score | Failure capture | Feedback-item capture | Failures per item, top 20% vs owner average | WO AUC inside item-count strata |
|---|---|---|---|---|---|
| any | record | 24.1% | 22.8% | 1.06 [0.93, 1.17] | 0.567 [0.510, 0.613] |
| any | description | 28.7% | 28.9% | **0.99** [0.90, 1.09] | 0.536 [0.500, 0.578] |
| any | description length alone | 28.7% | 29.6% | 0.97 [0.91, 1.02] | 0.544 [0.520, 0.569] |
| other | record | 24.1% | 23.0% | 1.05 [0.86, 1.21] | 0.556 [0.471, 0.612] |
| other | description | 31.5% | 30.6% | **1.03** [0.94, 1.12] | 0.537 [0.490, 0.570] |
| third | record | 24.9% | 22.1% | 1.13 [0.94, 1.31] | 0.557 [0.498, 0.598] |
| third | description | 23.4% | 24.6% | **0.95** [0.86, 1.09] | 0.498 [0.473, 0.535] |
| third | description length alone | 27.8% | 27.6% | 1.01 [0.93, 1.09] | 0.524 [0.504, 0.563] |

- **The description's top 20% catches failures in proportion to the feedback it draws** (per-item ratio about 1.0 on
  every label). An unfitted score, raw description length, matches the fitted model on any (28.7% vs 28.7%). On third
  it beats both the description model and the record (27.8% vs 23.4% and 24.9%). Within owners, length beats the
  record by +4.6pp [+2.3, +7.8] on any and +4.9pp [+1.8, +9.0] on other. Within repositories, length alone catches
  27.6 / 28.2 / 27.9%.
- **Inside item-count strata the comparison reverses.** The description's WO AUC falls to 0.50–0.54, and the record
  leads on all three labels: +0.031 [−0.031, +0.058], +0.020 [−0.075, +0.065], +0.059 [+0.003, +0.080]. The CI
  excludes zero only on third.
- **Agent identity is not the source.** Agent dummies alone rank at chance or worse within owners (AUC 0.48 / 0.51 /
  0.50). Dropping them leaves the description model's capture about the same (29.3 / 31.2 / 25.6% vs 28.7 / 31.5 /
  23.4%).
- **Caveat:** failures also generate discussion, so stratifying on volume removes some genuine signal from every score.
  The asymmetry is the evidence:
  - The description loses 63–100% of its AUC edge over 0.5.
  - The record keeps 65–87% of its own.

Implication: within an owner, the description baseline finds PRs that will draw more review comments, and therefore
more chances of a flagged one. It does not show that description content identifies riskier PRs per unit of review.
Neither score shows a per-item failure enrichment whose CI excludes 1.

**Also tested and rejected: PR size as an explanation of E1.** Size comes from `pr_files`, covering 99.6% of closed PRs.
Assured PRs are larger (median 6 vs 4 files; 308 vs 151 lines), but adding log files and log lines changed leaves the
assurance effect almost unchanged:

| Label | Without size controls | With size controls |
|---|---|---|
| any | +1.83 | +1.78 [+1.26, +2.29] |
| other | +2.12 | +2.04 |
| third | +0.22 | +0.21 |
| third, volume counted on third | — | +0.41 [+0.05, +0.77] |

Size is the union over all commits. It may include fix commits pushed after feedback, which would bias toward zero; the
coefficient barely moves anyway.
