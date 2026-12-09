# E5 skeptic audit: does a deployment's record set an *agent's* autonomy limit?

Target: `research/RESULTS.md` (short-version item 8 and section E5), `autonomy_limits.py`, `results/autonomy_limits.json`.
Data: `data/cache/E/e4_features.parquet` (332,406 closed PRs), plus the raw AIDev tables for label timing, reviewer
identity and titles. All computations are read-only. Scripts: `/tmp/claude-0/s/069309310786/scratchpad/verify_e/e5_skeptic/s0_*.py` to `s22_*.py`.
Confidence intervals come from 2,000-draw bootstraps clustered by repository, or from repo-clustered (CR1) standard
errors for fixed-effect regressions.

## Bottom line

**The numbers hold, but the attribution does not.**
- The headline reproduces exactly: 4.18% vs 9.93%, with 9.44% of failures in the lane. It is leakage-safe.
- Time trends, agent mix, PR type and PR size do not explain it.
- A lane built on the *repository's* record does the same job with agent identity discarded entirely: 4.20% vs 4.18%,
  paired difference −0.02pp [−0.23, +0.16].
- Within a repository, lane PRs fail slightly **more** often than the same repository's other PRs: +0.9pp [+0.1, +1.7].
- Between-repository differences account for 105% of the lane's failure gap. The agent-specific part, choosing between
  agents inside multi-agent repos, accounts for 5%.

So E5 shows that a record can find **low-failure repositories**. It does not show that a record finds safer agents or
safer PRs. The phrases "an agent's autonomy limit" and "a credit limit for an agent" are not supported. Neither is
"It is not a few safe repos": half the lane comes from 78 repositories.

The data cannot settle whether those repositories are safe because their humans complain less (reviewer culture) or
because their work is easier. In multi-agent repositories, though, a lane chosen from **other agents'** records alone
is as safe as one chosen from the agent's own record. Either way, the effect belongs to the repository, not the agent.

## 0. Reproduction (`s0_reproduce.py`)
| Quantity | RESULTS.md / JSON | Recomputed |
|---|---|---|
| Test PRs / with feedback | 255,907 / 125,338 | 255,907 / 125,338 |
| Failure rate given feedback, overall | 9.9% | 9.93% |
| Lane failure rate (k=5, 20% coverage) | 4.2% | 4.18% (rest 11.59%) |
| Lane merge rate | 87.5% | 87.49% |
| Lane's share of all failures | 9.4% | 9.44% |
| Random lane inside the eligible pool | 10.1% | 10.2–10.5% (3 seeds; `s22`) |
| Same policy on feedback PRs only | 4.2% vs 11.4% | 4.16% vs 11.37% |
| k = 10 / 20 at 20% coverage | 4.2–4.5% | 4.15% / 4.49% |

Ties at the cut are negligible: 5 PRs share the boundary score, and 4 of them are in the lane.

## (a) Reviewer culture: the lane selects repositories, not agents

### A1. Competing records with no agent-specific information (`s2`, `s13`, `s22`)
| 20% lane ranked by… | Failure in lane | Merge in lane | Share of failures |
|---|---|---|---|
| Deployment record (E5) | 4.18% | 87.5% | 9.44% |
| **Repository record, all agents pooled** (`rep_*`, rep_fb ≥ 5) | **4.20%** | 87.1% | 8.94% |
| Repository record, same eligible pool as E5 (dep_fb ≥ 5) | 4.17% | 87.1% | 9.01% |
| Owner record, any agent in any of the owner's repos (`ow_*`) | 4.43% | 87.1% | 8.89% |
| Repository record, feedback-PR universe | 4.11% | 88.7% | 8.28% |

- Paired, repo-clustered differences in lane failure rate:
  - deployment minus repository: **−0.02pp [−0.23, +0.16]**;
  - deployment minus owner: −0.25pp [−0.59, +0.07].
- Merge rate, deployment minus repository: +0.38pp [−0.01, +0.77].
- At 10% and 30% coverage the repository lane gives 3.68% and 4.82%, against 3.64% and 4.78% for the deployment lane.
- Why they match: inside the eligible pool, corr(dep_risk, rep_risk) = 0.965.
  - For 41.4% of eligible PRs the two scores are identical, because no other agent has history in the repo.
  - The median lane PR's deployment accounts for 97% of its repository's prior PRs.
  - The two lanes overlap 88.6%.
- PRs in one lane but not the other:
  - deployment-only PRs fail 5.26% (n_fb=4,088);
  - repository-only PRs fail 6.19% (n_fb=2,471);
  - difference −0.93pp [−2.86, +0.76].

### A2. The cleanest test: other agents' record only (`s3`, `s18`)
Pool: PRs whose own deployment has ≥5 prior PRs with feedback **and** whose repo has ≥5 prior feedback PRs from *other*
agent products. That is 51,768 PRs in 540 repos, with a base failure rate of 9.18%. The score `cul_risk` uses only other
agents' outcomes, so it carries no information about this agent.

| 20% of this pool, ranked by… | Failure | Merge |
|---|---|---|
| The agent's own deployment record | 4.18% | 90.1% |
| **Only the other agents' record in this repo** | **3.76%** | 79.2% |
| Random | 9.25% | 70.7% |

- Own record minus other agents' record:
  - failure: **+0.41pp [−1.69, +1.54]**;
  - merge: +11.0pp [+2.6, +15.3].
- Failure-report propensity is shared by every agent in a repo. Merge behaviour is more agent-specific.

### A3. Within-repository comparisons (repository fixed effects; `s4`, `s5`, `s13`)
- **Repositories that hold both lane and non-lane feedback PRs:** 1,386 repos, holding 91.4% of the lane's feedback PRs.
  - Raw: 4.29% vs 9.60%.
  - With repository fixed effects: lane **+0.92pp [+0.13, +1.71]**.
- **Same-repo benchmark:** non-lane PRs in the same repositories, weighted like the lane, fail **3.89%**, against
  4.29% for the lane. With ≥10 non-lane feedback PRs per repo: 5.13% vs 5.29%.
- **Inside the eligible pool,** comparing the lane with eligible PRs left out of it (this is the "content, not history"
  test, run within repositories): +0.70pp [−0.42, +1.82].
- **Within a deployment** (deployment fixed effects): +2.20pp [+1.06, +3.33].
- **Within a deployment and month** (eligible pool): +4.51pp [+2.67, +6.34].
- **Within a repository and month:** +2.39pp [+1.44, +3.35].
- **Ranking power:** within-repository AUC of `dep_risk` for failure is **0.510**; within deployment it is 0.495. E2
  already says this ("within one repository they don't rank individual PRs, within-repo AUC ≈ 0.50"), but E5 does not
  carry the point through.
- **Merges:**
  - raw: 87.5% vs 71.3%;
  - repository fixed effects: +2.62pp [+1.67, +3.58];
  - deployment fixed effects: −0.96pp [−2.17, +0.25].

### A4. Where the gap comes from (`s19`, `s20`)
The lane indicator is split into three parts: between repositories, across agents within a repository, and within a
deployment. Each part is regressed on the outcome; contributions add up exactly to the raw gap.

| Component | Share of lane variance | Coefficient | Failure gap (−7.41pp) | Merge gap (+16.2pp) |
|---|---|---|---|---|
| Between repositories | 61.7% | −12.6pp | **−7.76pp (105%)** | +15.1pp (93%) |
| Across agents in the same repo | 4.6% | −8.4pp [−10.8, −6.1] | −0.39pp (5%) | +1.4pp (9%) |
| Within deployment (record moves over time) | 33.7% | +2.2pp [+1.1, +3.3] | +0.74pp (−10%) | −0.35pp (−2%) |

Notes on the table:
- The variance shares and coefficients shown are from the failure model (feedback PRs). The merge model uses all test
  PRs: variance shares 59.0% / 4.4% / 36.6%, coefficients +25.7pp / +32.3pp / −1.0pp.
- In repos with ≥2 *eligible* agents, the cross-agent coefficient is −7.4pp [−9.9, −4.9] for failure (379 repos) and
  +25.9pp [+19.8, +32.1] for merges (418 repos). This is a real agent-specific signal, consistent with E4-B.
- It explains about 5% of the lane's failure advantage.
- The time-varying part of the record carries no signal, or a slightly perverse one.
- Right-censoring of the record (failing PRs still pending at open time) does not explain the perverse sign: adding
  pending-PR controls leaves +2.07pp (`s17`).

### A5. Does the deployment record add anything beyond the repository record? (`s7`, `s18`)
- **Within strata of repository record** (20 quantiles of `rep_risk` inside the eligible pool), the dep-best half fails
  10.04% and the dep-worst half 10.87%: −0.83pp [−2.03, +0.28].
  - The reverse test, repository record within deployment-record strata, gives −0.81pp [−1.97, +0.47]. The two signals
    are interchangeable.
  - In the subset where the two records differ (other agents have history), the deployment record adds −1.05pp
    [−2.88, +0.84].
- **Within-bin AUC:** the deployment record within repository-record bins scores 0.546 / 0.532 / 0.519 (10 / 20 / 50
  bins). The repository record within deployment-record bins scores 0.537 / 0.527 / 0.524.
- **Logistic models** trained before the cutoff, tested on eligible feedback PRs:

  | Features | Test AUC |
  |---|---|
  | Deployment record | 0.7269 |
  | Repository record | 0.7256 |
  | Both | 0.7269 |
  | Owner record (any agent) | 0.7173 |

### A6. Is it "quiet reviewers" specifically? Mixed evidence (`s6`, `s12`, `s13`, `s16`)
For the reviewer-culture reading:
- **Thinner feedback.** Lane feedback is thinner: 3.10 vs 3.87 items per feedback PR. It is approval-only 35.7% of the
  time vs 19.8%, and has changes requested 4.6% vs 6.2%.
- **Failure propensity is shared across agents** in a repository (A2), which is what a reviewer-culture effect
  predicts. An easy-codebase effect would predict the same.

Against the narrow "quiet solo repos" reading:
- **The lane is mostly in team repositories.** Only 9.6% of its feedback PRs come from repositories with a single human
  voice, against 15.6% of other PRs. In repositories with 5+ voices the lane fails 4.12% vs 12.55%.
- **Feedback volume explains little.** Standardizing the lane to the other PRs' feedback-volume mix moves it only from
  4.18% to 4.68%.
- **Outcomes that need no complaint also look better in the lane.** Silent rejections (closed unmerged with no feedback):
  6.5% vs 14.2%. Reopens: 0.64% vs 0.98%. Copilot's own agent-side failure events: 4.4% vs 5.3%. These too are
  repository-level traits.

What doesn't transfer:
- **Brand-new agents.** For an agent's first PRs in a repository (dep_fb < 5 but other agents have ≥5 feedback PRs;
  10,243 PRs), the other-agents lane is only weakly safer: 6.65% vs 8.42% for the pool, −1.77pp [−3.82, +0.53].
- So the shared repository effect is strongest for established agent use and does not carry fully to a new arrival.

Verdict on (a):
- The reviewer-culture confound is **confirmed in its general form**: the lane is a repository-selection device.
- It is not settled whether the mechanism is vocality or difficulty.
- The agent attribution fails either way.

## (b) High-volume deployments, bots and auto-merge pipelines (`s8`, `s14`, `s15`, `s16`)
The top 1% of deployments by volume are 281 deployments with more than 158 PRs. They hold 36.5% of test PRs, 40.1% of
test failures and **54.2% of the lane**. With them dropped, the base failure rate is 9.16%:

| After dropping the top 1% | 10% coverage | 20% coverage | 30% coverage |
|---|---|---|---|
| k=5 | 3.80% | **4.91%** (share of failures 14.1%) | 6.56% (27.8%) |
| k=10 | 3.93% | 5.93% (17.8%) | pool too small (29%) |
| k=20 | 4.93% | pool too small (17%) | pool too small |
| Repository record, k=5 | | 4.90% | |
| Random inside pool | | 9.43% (26.6%) | |

- **Volume measured over the test period instead** (237 deployments with more than 147 PRs): 4.85% at k=5 and 20%
  coverage.
- **The lane survives the drop,** at a weaker 4.9% vs 9.2%.
- **"It holds at every setting tested" does not survive.** The k=10 and k=20 robustness depends on the high-volume
  deployments.
- **Concentration contradicts "It is not a few safe repos."**
  - The 1,559 lane repositories have an effective number (1/HHI) of **128**.
  - The top 1% of lane repos (16) hold 24.3% of the lane; the top 5% (78) hold **50.1%**.
  - The 1,669 lane deployments have an effective number of 145.
  - Dropping the 50 biggest lane repos: lane 5.46% vs base 10.79%.
- **Marginal entrants gain nothing.** The 663 repositories with only 1–4 lane feedback PRs fail 10.5% (140/1,339).
  - Weighting each repository equally: lane 8.18% vs rest 8.13%.
  - Capping a repository's weight at 20 feedback PRs: 4.98% vs 9.74%.
  - The PR-weighted 4.2% is carried by established, high-volume deployments.
- **Bots and auto-merge pipelines are not the driver.** Some exist, for example `rue-language/rue`: 0.2% feedback, 98.9%
  merged, median close 9.6 minutes. But the 234 deployments with ≥20 test PRs, under 10% feedback and over 95% merged
  make up only 8.4% of the lane. Excluding them gives 4.14%.
- **Docs and dependency PRs are not the driver either.** Excluding them entirely gives 4.41% vs base 10.48%.

## (c) Leakage: confirmed safe, with immaterial blemishes (`s0`, `s10`, `s11`, `s14`, `s21`)
- **Code.** `track_record.py:35` uses `np.searchsorted(ct, created_t, side="left")` on sorted close times, so it counts
  only PRs that closed strictly before the focal PR opened.
- **Brute-force recount.** I recounted 400 random test PRs for every record family (dep, agt, rep, oa, ow): **0
  mismatches** with the cache.
- **Two test PRs closed before they opened** (2025-11-02, Claude Code). Both are in the lane, and their own outcome
  enters their own prior. That is 2 of 51,181 lane PRs: negligible.
- **The smoothing prior mean uses test-period outcomes** (`autonomy_limits.py:58-59`). Refitting it on pre-cutoff PRs
  only gives the identical 4.18%, with 99.9% lane overlap.
- **Late labels.** A prior PR's labels include comments posted after the focal PR opened: 3.9% of failing PRs get their
  first failure report after closing, 0.6% more than 7 days after. Counting only feedback timestamped before the focal
  PR opened gives 4.16% (overlap 99.5%).
- **The coverage threshold is a test-period quantile.** This is look-ahead on score distributions, not on outcomes. A
  threshold frozen on pre-cutoff data gives 4.15% at 17.6% coverage. One reset monthly from the previous month gives
  4.30% at 21.4%.

## (d) Other confounds
- **Time.** The lane share rises from 13.6% (Oct 2025) to 21.3% (Mar 2026). Standardizing the other PRs to the lane's
  month mix leaves 11.59%.
- **Agent mix.** The lane is 68% Claude Code vs 55% overall. The agent-standardized rest is 11.34%.
- **Time, agent, size and type together** (`s9`, `s16`):
  - month × agent fixed effects: −7.19pp [−8.51, −5.88];
  - month × agent × body-length decile × commit-count bin: −6.98pp;
  - PR-type mix (from titles): standardized rest 11.43%;
  - body length and commit count barely differ (median body 1,307 vs 1,348 characters).
  - **None of these explain the gap.** The only control that removes it is the repository.
- **The PR author's own comments count as "human feedback"** (`s12`, `s16`).
  - `extract.py:73` says "exclude the PR author and bots", but the code filters only bots.
  - 34.5% of test failures were reported only by the PR author (17.7% of feedback PRs have the author as the only
    human voice).
  - Re-scoring on non-author reports only: lane 3.21% vs 9.30%. With repository fixed effects: +0.49pp [−0.26, +1.24].
    The repository-record lane gives 3.31%. The same story holds.
- **The agent's-claim lane** survives as "worse than random", though partly through agent mix. Assured PRs fail more
  within Claude Code (11.4% vs 7.8%), Copilot (15.0% vs 7.6%) and Codex (19.3% vs 11.1%), but not within Devin, Jules or
  Cursor.

## What survives, and corrected statements
**Survives:**
1. A record-based 20% lane fails 4.2% vs 9.9% and carries 9.4% of failures. It is reproducible and leakage-safe.
2. History alone does not explain it: a random lane inside the eligible pool runs at 10.2–10.5%.
3. It is not explained by time trends, agent mix, PR type, PR size or auto-merge pipelines.
4. Product reputation is no better than random, and agent claims are worse.
5. The lane persists without the 1% highest-volume deployments: 4.9% vs 9.2%, with 14.1% of failures against 20% at
   random.
6. Inside multi-agent repositories the deployment record does pick the better agent: cross-agent −8.4pp for failure;
   +11pp merge over other agents' record.

**Does not survive:**
1. **"Deployment" / "agent's autonomy limit" / "credit limit for an agent."** A repository record with agent identity
   discarded gives the same lane: 4.20%, difference −0.02pp [−0.23, +0.16].
2. **"The record's content does the work"**, read as PR-level or agent-level content. Within repositories the lane is
   +0.9pp [+0.1, +1.7] *worse*, and within-repository AUC is 0.51. 105% of the gap is between repositories.
3. **"It is not a few safe repos."** Effective number 128; 78 repositories hold half the lane.
4. **"It holds at every setting tested."** Without the top-1% deployments: k=10 gives 5.9%, and k=20 cannot fill a 20%
   lane.

**Suggested rewording** (RESULTS.md item 8 / E5):
> A repository's outcome record can set a fast lane. The 20% of agent PRs from the best-recorded repositories fail 4.2%
> vs 9.9% (4.9% vs 9.2% without the 1% highest-volume deployments). The repository's pooled record (all agents) finds
> the same lane (4.2%). Inside a repository, lane PRs fail no less often than the repository's other PRs (+0.9pp). The
> record identifies low-failure repositories (reviewers or codebases, which these data cannot separate), not safer
> agents or PRs. The only agent-specific value is choosing between agents in multi-agent repositories (about 5% of the
> effect).
