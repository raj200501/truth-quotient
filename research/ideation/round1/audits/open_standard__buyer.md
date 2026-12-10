# Buyer audit: Counterfoil (open_standard), round 1

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Lens: Head of Developer Platform (600 engineers, ~200 repos, three agent products, ~2,000 agent PRs a month). Within-org numbers are my re-run of E3/E5 on `data/cache/E/e4_features.parquet`, ranked inside each owner. Vendor facts checked 2026-12-09; Swarmia, LinearB and DX unchecked.*

## 1. Verdict
**PASS.** I would run a $7.5k self-hosted backtest, not buy the product. Inside one org, routing lift falls to about 1.5x and the fast lane to 0.84x. Receipts certify what my required checks already enforce, and no one I answer to asks for them in 2027.

## 2. Scores
| | Score | Why |
|---|---|---|
| Wedge | 3 | Right buyer, wrong deliverable: a pooled risk list maps to no monthly decision of mine |
| Moat | 2 | No data moat (conceded). The open spec and arXiv method let my team rebuild it in about 3 engineer-weeks (my estimate) |
| Novelty | 4 | "Reliability is local" is new, but GitHub (repo-level agent PR metrics, GA 2026-07-17) and Jellyfish already ship dashboards |
| Evidence | 4 | Rigorous, but sales numbers pool thousands of small OSS owners, and the outcome is a regex (precision 0.59, recall 0.31) |
| Founder fit | 5 | Two engineers can ship the spec, Action and paper, but not SOC 2, auditor sales or a standards body |
| Fundability | 3 | No design partner and no relying party. Pre-seed on the paper at best |

## 3. Fatal flaws
1. **The numbers don't survive the move into my org.**
   - E3's 2.2x and E5's 4.2% vs 9.9% rank PRs across 4,190 repos.
   - Ranked inside each owner, top-20% routing catches 22.9% of failures (1.14x) across 284 owners. The median owner gets 0.87x.
   - For the 27 fleet-like owners (≥2 agents, ≥5 repos) it is 1.52x, and 48% fall below the proposal's own K1 line of 1.5x.
   - The 20% fast lane fails at 8.5% vs 10.2% (0.84x) in 64 fleet-like owners. Within a repo, the record scores 0.506.
   - The pooled signal mostly separates lenient-review orgs from strict ones, which I don't need.
   - No AIDev owner reaches 2,000 agent PRs a month. The four above 500 are github, microsoft, openclaw and vm0-ai.
2. **The receipt signs the uninformative layer.**
   - In D, only 2.4% of "tests pass" claims are contradicted by the agent's last run.
   - Work that was green and claimed done still failed hidden tests 44.6% of the time (n=7,809).
   - Required status checks already block red PRs. The green-but-wrong merges I fear get a clean receipt.
3. **Payer and moat diverge.**
   - I pay for an internal report the proposal concedes is crowded and self-computable. The moat needs auditors and insurers, who pay no one.
   - The plan uses Sigstore's public instance. For private repos, that writes our org, repo and workflow identity to a public log, and security refuses.
   - GitHub's private Sigstore instance "does not have a transparency log" and is run by the Copilot vendor, so neutrality breaks either way.

## 4. Fixable flaws
- **Pooled pitch.** Publish per-org E3 and E5 distributions, and set K1 on held-out within-org lift.
- **Regex outcome.** Validate an in-org classifier on 300 blind-labeled threads per customer. Add 30-day reverts and incident links.
- **Egress.** Ship an open-source CLI on the customer's runners: pinned SHA, no `contents:read`, output to the customer's bucket.
- **People inside the unit.** Local agents run as an engineer. Aggregate to team or repo, or HR and works councils block it.
- **Forgeable CI.** Agents can edit `.github/workflows` in their own PR. Bind receipts to required workflows on the protected base ref.
- **Wrong lead.** Sell the E5/E6 controller (10% random sentinels, re-certification every 14 days). Disclose that, run live, it fast-tracked only 6.4% of PRs.
- **The Copilot jab (22% of 84).** Drop it. It is the product ranking E2/E4 reject, and the "@copilot tests are failing" workflow inflates contradicting feedback.
- **Public ledger.** Add an org opt-out.

## 5. Overclaims
- **"11.4% of such PRs draw feedback that directly contradicts the claim."** It is 11.4% of assured PRs *that drew feedback* (n=221), and at least 5.5% of all assured PRs.
- **"+1.8pp, or 22.6% vs 14.2% on blind labels."** These are two measures: a repo fixed-effects effect on a regex outcome (n≈145k), and a raw gap between 150 and 179 blind-labeled PRs.
- **"Catches 44% of failures, 2.2x random."** This is pooled. Within one owner it is 1.14x to 1.52x.
- **"Predicts its next PRs at 0.72–0.77."** This separates deployments. Within a repo it is 0.506 for failures and 0.4995 for merges.
- **"Every 'tests pass' claim CI contradicted … the PR-level layer track records lack (E2)."** E2 has no CI data. D measures 2.4% contradicted.
- **"Claim detection (0.84, 0.79)."** The label the product sells, the failure flag, is 0.59/0.31.
- **"Overclaiming is a stable trait of the deployment" (0.92–0.94).** D2 measures 25 benchmark configurations, not agent × repo deployments.

## 6. What would change my mind
A self-hosted, held-out backtest on my last six months: at least 5,000 agent PRs from at least 3 products, with 300 blind-labeled threads. Both must hold:
- The 20% fast lane fails at ≤0.6x my base rate, with a repo-clustered 95% CI that excludes 1.0.
- Top-20% routing catches at least 35% of failures.

Public data predicts 0.84x and about 30%.

## 7. What I'd steal
- At cold start, review the most assured PRs first: claims predict failure at AUC 0.61, inverted. A 50-line Action.
- Enable agents per repo, not by leaderboard. Failure ICC is 0.33 for the repo and 0.07 for the product.
- Give every auto-merge lane sentinel audits and re-certification every two weeks. Left alone, a lane drifted to 3.37% against a 2.5% target.
- Require an acceptance or interface section in agent tasks. Green "done" work failed 51.6% of the time without one and 28.5% with one, an upper bound.

## 8. Buyer checklist, data and price
**Would I sign?**
- Runs on my runners with no egress: **no**.
- SOC 2 Type II: **no**.
- No private-repo entries in a public log: **no**.
- No per-developer metrics: **not addressed**.
- Outcome label at ≥0.8 precision and recall: **no** (0.59/0.31).
- Held-out lift within my org: **partial** (K1 uses the pooled baseline).
- Wires into rulesets or the merge queue: **no**.
- Beats GitHub's metrics and my analytics tool: **unproven**.

**Would share:** per-PR booleans and timestamps (merged, check conclusions at the head SHA, review states, revert-PR link), the agent label, and hashed repo and team IDs.

**Would not share:** code, diffs, PR/review/commit text, repo names, engineer identities, embargoed security PRs, incident data, agent transcripts, or anything naming our vendors publicly.

**First offer I'd sign:** a $7,500 fixed "fast-lane backtest", paid on a card, self-hosted, refunded if within-org lift comes in below 1.3x.

**Price afterward:** $1,500 a month flat (about $0.75 per PR), at most $24k in 2027. That is about a seventh of a $24-per-seat AI reviewer for 600 seats ($172.8k). I won't pay $48k a year at $2 per PR, plus a $12k backfill tier that covers three months of my volume.

```json
{"path": "research/ideation/round1/audits/open_standard__buyer.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 4, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["The numbers don't survive the move into one buyer's org. Ranked inside each owner, top-20% routing is 1.14x across 284 owners (median 0.87x) and 1.52x across 27 fleet-like owners, 48% of them below K1's 1.5x. The 20% fast lane fails at 8.5% vs 10.2% (0.84x) in 64 fleet-like owners. Within a repo the record scores 0.506. No AIDev owner reaches 2,000 agent PRs a month.", "The receipt signs the uninformative layer. Only 2.4% of 'tests pass' claims are contradicted by the agent's last run, and green, claimed-done work still fails hidden tests 44.6% of the time (n=7,809). Required status checks already block red PRs.", "Payer and moat diverge. The buyer pays for a crowded, self-computable internal report, while the moat needs relying parties who don't pay. For private repos, Sigstore's public log leaks org, repo and workflow identity, and GitHub's private instance has no transparency log and is run by the Copilot vendor."], "top_fix": "Rebuild the offer as a self-hosted, open-source fast-lane backtest (the E5/E6 controller with random sentinels). Kill and price it on held-out within-org lift, with a refund below 1.3x.", "mind_changer": "A self-hosted held-out backtest on my last 6 months (>=5,000 agent PRs, >=3 products, 300 blind-labeled threads). The 20% fast lane must fail at <=0.6x my base rate with a repo-clustered 95% CI excluding 1.0, and top-20% routing must catch >=35% of failures. Public data predicts 0.84x and ~30%.", "steal": "Review the most assured PRs first at cold start (claims AUC 0.61, inverted). Enable agents per repo, not by leaderboard (failure ICC 0.33 repo vs 0.07 product). Give any auto-merge lane sentinel audits and fortnightly re-certification. Require an acceptance/interface section in agent tasks (51.6% vs 28.5% green-done failure, an upper bound).", "overclaims": ["'11.4% of such PRs draw feedback that directly contradicts the claim': it is 11.4% of assured PRs that drew feedback (n=221), and at least 5.5% of all assured PRs", "'+1.8pp, or 22.6% vs 14.2% on blind labels': two measures, a repo fixed-effects effect on a regex outcome (n~145k) and a raw gap between 150 and 179 blind-labeled PRs", "'catches 44% of failures, 2.2x random': pooled; 1.14x to 1.52x within one owner", "'predicts its next PRs at 0.72-0.77': separates deployments; within a repo 0.506 (failure) and 0.4995 (merge)", "'every tests-pass claim CI contradicted ... the PR-level layer track records lack (E2)': E2 has no CI data; D measures 2.4% contradicted", "'claim detection (0.84, 0.79)': the label the product sells, the failure flag, is 0.59/0.31", "'Overclaiming is a stable trait of the deployment' (0.92-0.94): D2 covers 25 benchmark configurations, not agent x repo deployments"], "summary": "As a 600-engineer platform buyer I pass. Pooled 2.2x routing and the 4.2% fast lane shrink to about 1.5x and 0.84x inside one org. Outcomes come from a 0.59/0.31 regex. Receipts certify CI results that branch protection already enforces and that D1 shows miss 44.6% of failures. The standard has no relying party, and GitHub and analytics vendors already show per-repo agent PR metrics. I would sign only a $7.5k self-hosted backtest with a refund below 1.3x within-org lift, then at most $1,500 a month."}
```
