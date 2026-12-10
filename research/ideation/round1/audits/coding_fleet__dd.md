# Coding fleet ("Afterdone"): technical due-diligence audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*DD lens, 2026-12-09. All recomputations are read-only and first reproduce the founders' E3 (24.6/44.0/58.6/78.1%) and E5 (4.18%; 9.44% of failures) exactly. Scripts were run read-only from a scratch folder and are not retained.*

## 1. Verdict
**PASS.** The pooled numbers are real and survive a cleaner label. A single buyer gets about two-thirds of the pitched value. The fleet view and earned-autonomy features are unsupported or already on sale, and nothing compounds that holders of GitHub data can't backfill.

## 2. Scores
- **Wedge 4.** Buyer, install and $15K pilot are crisp, but inside one org the riskiest 20% hold 31% of failures (1.5× random), not 44% (2.2×).
- **Moat 2.** The ledger is a group-by over PR events that GitHub keeps indefinitely. Only config stamps and 90-day CI logs perish; E2/E4 rule out a bureau.
- **Novelty 2.** Dash0 AutoMerge weighs "past merges, reverts" and shows "when a repository is ready for more autonomy". MergeShield gives "each agent … a trust score based on their PR history" and gates auto-merge on it ($149/month for 1,500 analyses). LinearB (Nov 2026): "Next … merge and govern AI generated code safely."
- **Evidence 4.** Pooled E2/E3/E5 reproduce and hold on independent-reviewer labels, and the new pre-registered D8 confirms that stronger agents fool reviewers more. Buyer-level, fleet and live-lane claims don't.
- **Founder fit 5.** They can build this for $0; their analysis is careful. Selling an org-wide GitHub App against Atlassian's DX, LinearB and Dash0 is a go-to-market fight they haven't started.
- **Fundability 3.** A category with its own Gartner Magic Quadrant, where funded companies ship these features, is the opposite of the frontier wedge the VCs asked for.

## 3. Fatal flaws
1. **The headline doesn't survive the buyer's unit.** Ranking test PRs within each owner, as one customer sees them:
   - AUC falls to 0.565 (0.717 pooled).
   - Riskiest-20% capture is 30.9% across the 15 owners with ≥200 test PRs and ≥10 deployments (median 31.1%; 7 of 15 below 30%), and 28.7% across 54 mid-size owners. K1's 30% kill line sits on the expected outcome.
   - Inside one owner, E5's 20% lane holds 16.4% of that owner's failures (median 13%). At Microsoft (22.0%), GitHub (20.5%) and OpenClaw (22.3%) it is no safer than a random lane, which would hold 20%.
2. **It is a feature, not a company.** Dash0 and MergeShield already sell auto-merge gated on track record, at about $0.10–0.15 per analysis against the proposal's $1.50 per PR. An agent × repo record is a configuration change for them.
3. **The differentiators fail their own tests.**
   - The fleet view's 0.63 comes 79.7% from one repo, openclaw/openclaw (Claude Code vs Codex). Without the top 10 repos it is 0.578, and the median repo scores 0.579.
   - Holding the human operator fixed (same person, same repo, different agent; 260 groups), the local record scores 0.46 [0.38, 0.59]. "Which agent" is mostly "which person".
   - In E6, the live controller certified 6.4% of PRs at a 2.5% target and stayed shut through February and March. The set-and-forget lane drifted to 3.37%.

## 4. Fixable flaws
- **Label.** 76.8% of failure-flagged comments are written by the PR author, the repo owner or the person who launched Copilot, or are `@agent` instructions. 72.4% of "failure" PRs (Copilot: 90%) have no independent report. *Fix:* exclude them. Tested, the ranking survives: E3 capture is 49.3% (AUC 0.712), and the E5 lane holds 11.6% of independent failures vs 24.8% for a random lane from the same pool. Make this the primary label, and add reverts and 30-day fix-forwards.
- **D7 misapplied.** D7's "track record" is the system's pass rate on other tasks, the cross-repo prior E2/E4 show fails (0.45–0.54). Within a deployment the record is constant, so the stack is the reviewer alone (0.71; 0.61 on strong agents, D8). *Fix:* quote 0.71, and test PR-level signals on AIDev's linked issues: patch size (0.63, D6) and task specification. D1's new split puts green-but-wrong runs at 51.6% without a spec vs 28.5% with one. It also implies the human-report label misses silent spec failures, exactly what a fast lane would wave through.
- **ROI.** *Fix:* rebuild on E6 (5.8% of reviews skipped, 10% sentinels), not offline 20% lanes.
- **Detection.** Private orgs often strip "Generated with Claude Code" trailers. *Fix:* measure detection recall against vendor admin logs before promising a 48-hour backfill.
- **K1.** *Fix:* require ≥40% within-org capture on independent labels; public within-owner baselines are 31% (original label) and 36% (independent).

## 5. Overclaims
- "Reviewing the riskiest 20% of PRs catches **44%** … 2.2× random" and "under half the deep-review hours": pooled across 3,071 owners; 31% (1.5×) within one.
- "574 repos, so repo effects cancel … **0.63** [0.56, 0.65]": only 403 repos contribute pairs, and one repo supplies 79.7% of them; 0.46 with the operator held fixed.
- "Reviewers contradict Copilot's assurances in 22% … against 6% for Claude Code … GitHub is conflicted about publishing that": 45 of 46 matched Copilot contradictions were written by the person who launched Copilot (72% `@copilot`), against 10 of 20 for Claude Code. That is in-thread steering, not review (n=84 vs 94).
- "Reviewer plus track record reaches **0.78**", applied "within a deployment": D7's record is a cross-task capability prior, constant within a deployment. The reviewer alone scores 0.71.
- "draw human defect reports in **22.6%** … against **14.2%**": those rates hold only among PRs that drew feedback (48% of closed assured PRs).
- "The PR description that buyers triage on today is worse than random": only "review unclaimed PRs first" is (15%). A claims model catches 30.4%.
- "a third to a half belongs to that agent in that repo": that is a residual (one-third for failures: 1 − 0.325 − 0.065 − 0.275), and it includes the operator.
- "failure AUC 0.64 after 3–5 PRs … 0.68 after 6–10": the repo's all-agent record gives 0.65 and 0.67, so this is repo signal.

## 6. Mind-changer
Backfill three private orgs, each with ≥100 agent × repo deployments, ≥2 agents and ≥2,000 agent PRs, using independent-reviewer, revert and 30-day fix-forward labels. **Threshold:** riskiest-20% capture ≥40% within at least two of the three orgs, with the owner-clustered lower bound above 31%. Plus one org paying ≥$15K after a 30-day dry run.

## 7. Steal
- The independent-outcome label.
- E6's sentinel-audited, re-certifying lane as the product core.
- The 48-hour counterfactual backfill as the sales motion.
- The cold-start "assurance surcharge": claims predict failure, the wrong way, at 0.61.
- Per-PR config stamps.

## 8. Lens: the three weakest numbers
1. **44% (E3), pooled across owners.** *Fix:* report within-owner capture with owner-clustered CIs and set K1 on it ($0 from `e4_features.parquet`; done above: 31%).
2. **0.63 fleet ranking (E4-B).** It rests on one repo and is confounded by operator. *Fix:* run leave-one-repo-out and same-operator pairs with a group bootstrap, and add an operator × repo record as a competing predictor ($0: PR authors and `copilot_work_started` actors in `pr_timeline`).
3. **The failure label** (precision 0.59, recall 0.31; 72% of flagged PRs have only operator reports). *Fix:* rebuild it without operator and `@agent` comments (the ranking survives). Add reverts and fix-forwards from `pr_commits.parquet` and GH Archive ($0), and validate on 200 hand-labeled PRs.

```json
{"path": "research/ideation/round1/audits/coding_fleet__dd.md", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 2, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["Buyer's unit breaks the headline: ranked within one owner, AUC is 0.565 (pooled 0.717) and riskiest-20% capture is 30.9% across 15 large owners (7 of 15 below 30%) and 28.7% across 54 mid-size owners, on K1's own 30% kill line. E5's 20% lane holds 16.4% of an owner's failures (median 13%), no better than random at Microsoft 22.0%, GitHub 20.5% and OpenClaw 22.3%", "Feature, not company: track-record-gated auto-merge already sells (Dash0 AutoMerge weighs past merges and reverts and shows per-repo autonomy readiness; MergeShield gives each agent a PR-history trust score that gates auto-merge, $149/month for 1,500 analyses) and is on LinearB's Nov 2026 roadmap, at about $0.10-0.15 per analysis vs the proposal's $1.50 per PR", "Differentiators fail their own tests: the fleet 0.63 is 79.7% one repo (openclaw/openclaw), 0.578 without the top 10 repos, and 0.46 [0.38, 0.59] with the operator held fixed; E6's live lane certified 6.4% of PRs at a 2.5% target and was shut through February and March"], "top_fix": "Re-base every claim and kill line on the buyer's unit: within-owner metrics with owner-clustered CIs, an independent-reviewer label plus reverts and fix-forwards, and operator-controlled fleet tests. Then re-pitch as E6's sentinel-audited lane controller plugged into existing auto-merge tools, not a standalone review allocator", "mind_changer": "Backfill 3 private orgs (>=100 agent x repo deployments, >=2 agents, >=2,000 agent PRs each) on independent-reviewer, revert and 30-day fix-forward labels: riskiest-20% capture >=40% within at least 2 of 3 orgs, owner-clustered lower bound above 31%, plus one org paying >=$15K after a 30-day dry run", "steal": "The independent-outcome label (excluding the PR author, repo owner, Copilot launcher and @agent instructions keeps the ranking: E3 49.3%, E5 lane 11.6% vs 24.8% for a random in-pool lane); E6's sentinel-audited re-certifying lane as the product core; the 48-hour counterfactual backfill as the sales motion; the cold-start assurance surcharge (claims predict failure backwards, 0.61); per-PR config stamps", "overclaims": ["'Reviewing the riskiest 20% of PRs catches 44% ... 2.2x random' and 'under half the deep-review hours': pooled across 3,071 owners; 31% (1.5x) within one owner", "'574 repos, so repo effects cancel ... 0.63 [0.56, 0.65]': only 403 repos contribute pairs, 79.7% of pairs from one repo; 0.46 [0.38, 0.59] with the operator held fixed", "'Reviewers contradict Copilot's assurances in 22% ... against 6% for Claude Code': 45 of 46 matched Copilot contradictions were written by the person who launched Copilot (72% @copilot), against 10 of 20 for Claude Code; in-thread steering, n=84 vs 94", "'Reviewer plus track record reaches 0.78' applied within a deployment: D7's record is the system's pass rate on other tasks (a cross-repo prior), constant within a deployment; reviewer alone 0.71", "'draw human defect reports in 22.6% ... against 14.2%': only among PRs that drew human feedback (48% of closed assured PRs)", "'The PR description that buyers triage on today is worse than random': only the review-unclaimed-first policy is (15%); a claims model catches 30.4%", "'a third to a half belongs to that agent in that repo': a residual (one-third for failures: 1 - 0.325 - 0.065 - 0.275) that includes the operator", "'failure AUC 0.64 after 3-5 PRs ... 0.68 after 6-10': the repo's all-agent record gives 0.65 and 0.67, so this is repo signal"], "summary": "PASS. The founders' pooled numbers reproduce exactly and even survive an independent-reviewer label (77% of 'failure' comments are operators steering their own agents). But inside one customer, riskiest-20% capture is 31% and the fast lane holds 16% of failures. The fleet signal is one repo plus operator confounding (0.46 with the operator held fixed), and E6 cuts live autonomy to 6.4% of PRs. Dash0 and MergeShield already sell track-record-gated auto-merge at a tenth of the price. Rigorous research and a good open-source/paper play, but not a fundable wedge."}
```
