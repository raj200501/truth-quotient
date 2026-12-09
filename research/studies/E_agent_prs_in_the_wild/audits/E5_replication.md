# E5 independent replication audit (fast lane / autonomy limits)

**Role:** independent replicator. **Date:** 2026-12-09. **Verdict:** the headline **holds, with caveats**. Every
number in claims (1)–(4) reproduces from `data/cache/E/e4_features.parquet`. The three comparator lanes (random,
random-in-pool, claim) are single random draws, and two of them sit at the ~2nd percentile of their own sampling
distributions. Both of those deviations make the comparators look *safer*, so they understate the headline gap. The
more important caveat is interpretive: a record built from *other agents'* PRs in the same repository makes an equally
safe lane. So E5 shows that an outcome record can find safe repositories. It does not show an agent-specific credit
limit.

## Method and independence
- I wrote my own pipeline (`e5_replicate.py`) from the RESULTS.md E5 text and the definitions in `track_record.py` /
  `local_reliability.py`, and froze its numbers **before** opening `autonomy_limits.py` or `results/autonomy_limits.json`.
  I did not read `certified_autonomy.py`, which might reuse E5 code.
- **Input check.** I recomputed the leakage-safe prior counts `dep_*`, `agt_*` and `rep_*` with a different algorithm:
  one merged event stream per group, with "open" queries sorted before "close" events at equal timestamps, so a close
  counts only if strictly before the open. Max absolute difference from the cached columns: **0** for all 12 columns.
- **Definitions used:**
  - Test set: `created_t >= 2025-10-01 00:00 UTC`.
  - `g_merge`, `g_fail`: computed over all 332,406 closed PRs.
  - Smoothed rate: (count + 2·g) / (n + 2).
  - `risk = fail_rate − 0.5·merge_rate`.
  - Eligibility: `dep_fb >= 5`.
  - Lane: the k = round(0.2·N) = 51,181 lowest-risk eligible PRs.
  - Metrics: failure rate among lane PRs with feedback; merge rate; lane failures / all 12,442 test failures.
- Random comparators: mean and 95% range over 2,000 draws (5,000 for the percentile check), instead of one draw.
- Scratch scripts (not in the repo): `/tmp/claude-0/s/069309310786/scratchpad/verify_e/`
  - `e5_replicate.py`: headline.
  - `e5_timing.py`: label-timing leakage.
  - `e5_adversarial.py`, `e5_rng_and_repo.py`, `e5_last.py`, `e5_other_authored.py`, `e5_selfauthored.py`: probes.
  - Each writes a `*_out.json` next to it.

## Replication table

| Claim (RESULTS.md E5) | Claimed | My replication | Original JSON (exact) | Match |
|---|---|---|---|---|
| (1) Test PRs / with feedback | 255,907 / 125,338 | 255,907 / 125,338 | 255,907 / 125,338 | yes |
| (1) Failure rate among feedback PRs; merge rate | 9.9%; 74.5% | 9.93% (12,442 fails); 74.51% | 0.0993; 0.7451 | yes |
| (2) Deployment lane: failure / merge / share of failures | 4.2% / 87.5% / 9.4% | 4.18% (1,174/28,090) / 87.49% / 9.44% | 0.0418 / 0.8749 / 0.0944 | yes |
| (2) 95% CI of the share (repo-cluster bootstrap) | [7.5%, 11.6%] | [7.56%, 11.62%] (lane fixed); [8.09%, 11.07%] (lane re-selected per replicate) | [0.0751, 0.1164] | yes |
| (2) Random 20% lane: failure / merge / share | 10.1% / 74.7% / 20% | **expected 9.92%** [9.61, 10.24] / 74.51% / 20.0% | 0.1011 / 0.7466 / 0.2034 (one draw, 86th pct) | yes (single draw) |
| (3) Random lane inside the eligible pool | 10.1% / 75.7% / 23.7% | **expected 10.44%** [10.16, 10.73] / 75.5% / **24.4%** [23.75, 25.12] | 0.1012 / 0.7574 / 0.2373 (one draw, **1.7th pct**) | holds; number is a low draw |
| (4) Product-record lane | ~10.0% / 77.1% / 16.7% | 10.03% / 77.11% / 16.68% (deterministic) | 0.1003 / 0.7711 / 0.1668 | yes |
| (4) Claim lane (random 20% of `c_assure` PRs) | 12.5% / 76.2% / 27.5% | **expected 12.79%** [12.51, 13.08] / 76.2% / **28.2%** [27.5, 28.8] | 0.1251 / 0.7622 / 0.2751 (one draw, **2.5th pct**) | holds; number is a low draw |

The other E5 statements I checked all reproduce:
- Coverage sweep: 3.64% / 4.18% / 4.78% / 6.34% at 10 / 20 / 30 / 40% coverage.
- Minimum history 5 / 10 / 20 prior PRs with feedback:
  - at 10% coverage: 3.64 / 3.59 / 3.82%;
  - at 20% coverage: 4.18 / 4.15 / 4.49%.
- Within-pool AUC: 0.690 (failure) and 0.692 (merge).
- Product lane failure rate: 9.8–10.8% across coverages.
- All assured PRs (39.4% coverage) fail 12.79% and carry 55.5% of failures.
- Feedback rate: 54.9% in the lane vs 47.5% outside it.
- Feedback-only rerun: 4.16% vs 11.37%.
- Lane breadth: 1,559 repos, 1,669 deployments, 6 agents; largest repo 5.90% (`github/gh-aw`).

## Definitional differences found after reading `autonomy_limits.py`
The pipelines are otherwise identical. Same cutoff, same global rates over all PRs (lines 58–62), same risk (line 70),
same `dep_fb >= k` eligibility (line 73), same `int(round(cov*len(T)))` lane size, and same `c_assure` claim pool.

1. **Random comparators are single draws.** I reproduced all of the original values exactly with the original seeds.
   - Lines 64 and 89–97: `rng = np.random.default_rng(5)` is shared between the claim lane and the random lane,
     interleaved across coverages.
   - Line 125: `rng2 = np.random.default_rng(11)` draws the random lane inside the eligible pool.
   - My version averages 2,000 draws.
2. **Tie-breaking.** The original uses `sort_values(kind="stable")`, i.e. file row order; mine uses a fixed random key.
   Only 5 eligible PRs share the boundary score. Across 5 tie-break seeds the lane failure rate stays within
   4.1793–4.1794% and the share does not change.
3. **Bootstrap.** Same design (repository clusters, lane held fixed, B=2000, lines 118–122), different seed. I also ran
   a version that re-selects the lane in every replicate; it is narrower ([8.09%, 11.07%]).
4. **Claim-lane label.** The lane is `c_assure` = (tests pass OR verified) AND NOT disclosure (`extract.py`), not
   "tests pass / verified" as labelled. With `c_tests_pass | c_verified` (disclosures included) the expected rate is
   12.96% and all such PRs carry 63.5% of failures at 44.1% coverage.

## Adversarial checks the headline survived
| Probe | Result |
|---|---|
| **Label-timing leakage.** Prior PRs' fb/fail labels include comments posted after the PR closed, possibly after the current PR opened. I rebuilt first-feedback and first-failure timestamps from the raw review, comment and inline tables with `extract.py`'s exact regexes and filters (100% flag agreement), and counted a prior label only if it was posted before the current PR opened. | 3.9% of failure-flagged PRs got their first report after closing (1.0% more than a day after). Time-honest lane: **4.16%**, share 9.38%, 99.5% overlap with the original lane. |
| Global smoothing targets include test-period PRs | Using training-period targets (0.733 / 0.112 instead of 0.742 / 0.102): 4.16%, share 9.39%, 99.4% overlap. |
| Fixed weight 0.5 and A=2 | Over A ∈ {1, 2, 5, 10} × w ∈ {0, 0.25, 0.5, 1, 2} the lane fails 3.45–7.93% (pool 10.4%). Ranking by merge rate alone gives 10.0% (no gain); failure rate alone gives 3.73%. Not knife-edge. |
| Agent composition | Lane vs eligible pool, within each agent:<br>- Claude Code 4.07% vs 10.28%<br>- Copilot 4.48% vs 10.55%<br>- Codex 6.61% vs 17.64%<br>- Jules 2.05% vs 6.79% (244 feedback PRs)<br>- Cursor 4.61% vs 5.32% (304)<br>- Devin 2.00% vs 2.62% (1,198) |
| Time stability | 2025-Q4: 3.44% vs pool 9.82%. 2026-Q1: 4.43% vs 10.65%. |
| A few large deployments | Dropping the 10 largest repos: 4.61%. Deployment-cluster bootstrap CI for the lane failure rate: [3.72%, 4.73%]. |
| Outcome restricted to feedback from accounts other than the PR's user (see issue 4) | Record and outcome rebuilt this way: lane **3.42% vs pool 8.14%**, share 12.0%. Original lane scored on this outcome: 3.21% vs 8.13%. |

## Issues

1. **Minor: comparator rows report single random draws, two from the tail.**
   - The random-in-pool row's 10.12% / 23.73% is at the 1.7th / 2.5th percentile of 5,000 draws (expected
     10.43% ± 0.15pp and 24.4%).
   - The claim row's 12.51% / 27.51% is at the 2.5th / 2.6th percentile (expected 12.79% and 28.2%).
   - The random row's 10.1% is a draw. Its expected value is the base rate, 9.93%.
   - The direction is conservative for the headline. The eligible pool is in fact *riskier* than the population
     (10.44% vs 9.93%), so "history alone does not help" is understated.
   - Fix: report expectations (or the pool's own rate) with a 95% range.

2. **Major (interpretation): the lane identifies safe repositories, not safe agents.**
   - A 20% lane ranked by the **repository's** record (all agents, `rep_fb >= 5`) fails **4.20%**, with 87.1% merged
     and 8.94% of failures. That is indistinguishable from the deployment record's 4.18% / 87.5% / 9.44%.
   - In multi-agent repos (`dep_fb >= 5` and other agents ≥ 5 feedback PRs; 51,768 PRs; 20% lane = 10,354):
     - the record of **other agents in the same repo**, which carries no information about this agent, fails
       **3.76%**;
     - the agent's own deployment record fails 4.18%;
     - the product record fails 10.83%;
     - the pool rate is 9.18%;
     - own minus other: 95% repo-cluster CI [−1.8, +1.6] pp.
   - Agents new to a known repo (`dep_fb < 5`, other agents ≥ 5): the other agents' record gives 6.65% vs a pool rate
     of 8.42%.
   - So "the record's content does the work" holds. But E5 cannot support the framing "a credit limit for an agent",
     or the claim that the lane needs per-agent tracking. Fix: add the repo-record and other-agents lanes to the E5
     table and reword the implication.

3. **Minor: the censoring defense uses the wrong statistic.**
   - "The deployment-record lane drew more feedback than the rest (55% vs 48%)" is true. But more of that feedback is
     approval-only: 35.7% of the lane's feedback PRs, vs 24.3% for a random pool lane and 23.4% overall.
   - Approval-only feedback almost never carries a failure report: 0.26% in the lane and 0.61% outside it.
   - Lane PRs actually draw a human **text** comment less often: 28.9% vs 35.4% for the rest.
   - The conclusion survives the right test:
     - among PRs with text comments, the lane fails 7.21%, vs 14.39% for a random pool lane and 13.60% overall;
     - re-weighting the lane to the pool's approval-only mix gives 4.89% vs 10.44%.
   - Fix: replace the 55%/48% sentence with the text-comment comparison.

4. **Minor for E5, Study-E-wide: "human" feedback includes the PR author's own account.**
   - `extract.py` says `# human PR comments (exclude the PR author and bots)`, but the filter is
     `cm[(cm.user_type == "User") & ~cm.user.fillna("").str.contains(BOT_USER)]`, with no author exclusion. The same
     applies to reviews and inline comments.
   - In the test period:
     - 17.7% of feedback PRs have feedback only from the PR's own user account (Codex 39.8%, Claude Code 27.5%,
       Cursor 26.9%);
     - **34.5% of failure-flagged PRs (4,296 of 12,442)** have failure reports only from that account.
   - Of 5,449 such self-authored failure-flagged PR comments, 49.9% match a crude agent-signature regex, vs 21.2% of
     9,077 other-authored ones (Claude Code 56.6%). That regex also matches human "@claude" mentions, so 49.9% is an
     upper bound.
   - Many are automated AI reviews posted under the operator's account, e.g.
     "## Summary … ## Critical Issues None found ✅".
   - E5 is not differentially affected:
     - self-only feedback is 15.6% in the lane vs 18.4% outside it;
     - self-only failure reports are 35.2% vs 34.5%;
     - the lane survives the cleaned outcome (3.42% vs 8.14%, see above).
   - Fix: fix the docstring or the filter, and report the other-authored outcome as a robustness row.

5. **Minor: comparator framing in two places.**
   - "4.2% vs 11.4%" (feedback-only rerun) sets the lane against its own complement (`fail_rate_rest`), which is
     inflated by removing the lane. The base rate is 9.93% and the eligible pool's rate is 10.44%.
   - The product lane's "16.7% of failures" is below 20% only because it draws less feedback (40.4% vs 49.0%); its
     failure rate equals the base (10.03%). It is also only 2 of 6 products (Claude Code 68%, Codex 32%). This is the
     censoring artifact the text warns about, appearing in a comparator row.

6. **Minor: breadth overstated.** "Spans 1,559 repos, 1,669 deployments" is accurate, but **87 deployments make up half
   the lane**. The top 10 repos hold 19.2% (in the JSON, not in RESULTS.md). The result is robust to this (4.61% without
   the top 10 repos).

## Core recomputation (minimal, for re-running if the scratch folder is gone)
```python
import numpy as np, pandas as pd
X = pd.read_parquet("data/cache/E/e4_features.parquet"); A = 2.0
gm, gf = X.merged.mean(), X.fail.sum() / X.has_human_feedback.sum()
X["risk"] = (X.dep_fail + A*gf)/(X.dep_fb + A) - 0.5*(X.dep_merged + A*gm)/(X.dep_n + A)
T = X[X.created_t >= int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())]
k = int(round(0.2*len(T))); L = T[T.dep_fb >= 5].sort_values("risk", kind="stable").iloc[:k]
print(L.fail.sum()/L.has_human_feedback.sum(), L.merged.mean(), L.fail.sum()/T.fail.sum())  # 0.0418 0.8749 0.0944
```
