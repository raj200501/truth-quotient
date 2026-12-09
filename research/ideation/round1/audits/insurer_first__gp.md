# Afterproof (insurer_first): GP audit

*Sources: `RESULTS.md`, the E-study JSONs, and my read-only re-runs on `data/cache/E/prs.parquet` with `track_record.py`'s own features and cutoff. The re-runs reproduce E3's 44.0% and E5's 4.18% exactly. Competitors were checked on primary pages on 2026-12-09.*

## 1. Verdict

**PASS.** Between organizations the experience signal is real, but it measures each insured's review culture on pre-merge near-misses, not losses. Inside one customer, where the first payer sits, it falls to 1.2–1.5x routing and an 8.5%-vs-10.3% fast lane. Platforms already ship each paid part, and insurers are building the scoring themselves.

## 2. Scores

| | Score | Why |
|---|---|---|
| Wedge | 3 | A real buyer, but on its own PRs routing is 1.2–1.5x, not 2.2x. The $9,500 study is a dashboard that DX, Faros and Swarmia already sell |
| Moat | 2 | There is nothing to pool: records elsewhere predict at 0.45–0.54, and a product class rate has Bühlmann k≈199 (Z=0.05 at 10 PRs) |
| Novelty | 3 | Per-agent outcome metrics, risk-gated auto-approval and version-aware agent risk all shipped or were announced in 2026 |
| Evidence | 4 | Reproducible. But the label is a pre-merge comment regex (precision 0.59, recall 0.31), and only 21 owners look like fleets |
| Founder fit | 4 | Honest data scientists, but no actuary, underwriter or broker for an ASOP 12 memo and a three-party warranty |
| Fundability | 3 | The seed bar is unmet. AIUC ($55M), Harbor ($10M), Klaimee ($5.5M) and Cowbell already occupy agent insurance |

## 3. Fatal flaws

1. **The first payer can't get the headline value.**
   - E3 ranks 3,071 owners against each other. When each owner ranks only its own PRs, the riskiest 20% catch 23.7% of failures (owners with 2+ deployments) to 31% (23 owners with 10+), not 44%.
   - E5's fast lane becomes 8.5% vs 10.3% (133 owners; 17.3% of failures at 19.8% coverage).
   - Pooled ranking of those same owners gives 3.9%. The lane finds orgs that file fewer reports.
2. **There is no loss variable.**
   - The repo record across all products equals the deployment record (0.730 vs 0.730 at 26–50 PRs). The repo carries 33% of failure variance; the product carries 6.5%.
   - "Failure" means comments like "please fix the lint". The top defect type is failing tests or CI (66 of 150), and 68% of flagged PRs merge anyway.
   - A mod built on this surcharges vigilant reviewers.
3. **Feature, not company** (see §8). The unoccupied part, a neutral cross-insured pool, shows no value in the founders' own data: a product-record lane performs like a random one (10.0% vs 10.1%).

## 4. Fixable flaws

- **Neutrality vs architecture.** A GitHub Action in the customer's CI is insured-computed, which is exactly what §9.2 dismisses. Fix: an Afterproof-run, read-only GitHub App with a Sigstore-signed PR manifest, plus an insurer right to re-pull a 1% sample.
- **Loss variable.** Fix: rate 30-day reverts, SZZ fix commits and default-branch breaks; report near-misses separately.
- **Credibility.** Fix: publish a Bühlmann–Straub fit on those outcomes. On today's label k≈8.7 (EPV 0.083, VHM 0.0095), so half of a 10-PR mod is the 10.3% grand mean.
- **Agent vs repo.** Fix: an agent-in-repo relativity validated on the 574 multi-agent repos (CI [0.56, 0.65]), sold only if it beats the repo-only record by at least 0.03 AUC.
- **Break factors.** Fix: capture model, effort and harness version at design partners. AIDev has none.
- **Channel.** Fix: start with Cowbell, which wrote in August that "Performance must therefore be version-aware", then Harbor and Klaimee. Armilla names no coding line. NCCI-style portability needs a state mandate, so name the MGA wording that will cite the mod.
- **Team.** Fix: bring in an FCAS or ACAS actuary.

## 5. Overclaims

| Quote | Correct figure |
|---|---|
| "catches **44%**… 2.2× random"; "2.2× the failures per review hour, from history customers already have" | Pooled across owners. Within one owner: 23.7–31% (1.2–1.5x) |
| "experience predicts frequency (0.72–0.77)" | 0.77 is merge. Failure is 0.717 pooled and 0.506 within a repo; deployment frequency r=0.47 (R²≈0.22) |
| "an empirical credibility curve" | An AUC table that the all-products repo record matches (0.648 vs 0.635 at 3–5 PRs) |
| "after about 10 PRs with feedback (AUC 0.68)" | About one failure in 10 PRs; Z≈0.53 |
| "11.4% are directly contradicted" | 11.4% of assured PRs that drew feedback; at least 5.5% of all assured PRs |
| "break factors (D3's 9–20pp configuration shifts)" | Those are false-assurance shifts. Harness swaps left resolve flat (59% vs 60%; 60% vs 59%) |
| "self-reports here route review worse than random (15% vs 20%)" | That is a naive claim policy; a model on the same claims catches 30.4%. Insured-computed records were never measured |
| "(94,243 test PRs) that nobody in the landscape has" | AIDev is public. Greptile publishes monthly reverts per 1,000 merged PRs by agent, on about 243k agent PRs |

## 6. What would change my mind

K1, run within each owner on public data:
- April–June 2026 agent-in-repo records rank July–September 30-day reverts plus SZZ fix-ups so that the riskiest 20% catch at least 1.8x their share (owners with 10+ deployments; today's label gives 1.5x);
- with Spearman ≥0.3 after owner fixed effects.

That would establish a loss variable and value inside a single customer at the same time.

## 7. What I'd steal

- **For my eval company:** E5's design (fixed thresholds, a random lane drawn from the eligible pool, a censoring check) as the bar for autonomy limits.
- **For the portfolio:** "Underwrite the record, not the report," and capturing configuration at run time, because git doesn't.
- **For my RL-data company:** merge and revert labels per agent × repo as reward signals.

## 8. Portfolio-overlap map

| Part | Doing it now | Within 12 months |
|---|---|---|
| Attribution, exposure | GitHub (agent PRs per repo, Jul 2026; activity per agent, Aug 2026); Swarmia; DX/Atlassian ("by commit, PR, team, agent, and repo") | GitHub, for Agent HQ's Claude and Codex |
| Frequency per 1,000 PRs | Greptile (reverts by agent, monthly) | Faros; Datadog DORA |
| Which agent where | Faros ("determine which models work best on your codebase") | DX |
| Routing, autonomy limits | Grok Build (ex-Cursor) PR Routing & Approval (risk threshold, no track record); LinearB gitStream | Grok Build adds the author's record; GitHub rulesets |
| Severity linkage | Datadog; Dynatrace + **Arize (my eval/obs class)** | **My eval/obs company**, via a GitHub connector |
| Break alerts | Harbor ("reassesses risk whenever the underlying models, tools, or data change"); Cowbell | **My eval/obs company** (version-keyed experiments) |
| Risk score plus insurance | AIUC, Klaimee, Harbor, Cowbell AI Factors | AIUC, on production logs |
| Warranty calculation | Armilla, Munich Re aiSure | In-house |
| Outcome-labeled PRs | **My RL-data company**, AuraOne | Same |
| Records for their own agent | Anthropic, OpenAI, SpaceXAI, Google, Cognition | Each, for its own agent |

**The $1B outcome** would be Verisk or CLUE for agent operations: a licensed cross-insured loss file and mod, plus warranty-calculation fees. That needs roughly $70–100M ARR, and the plan sources half of it from 2,000 enterprises at $25K each, which is the dashboard line GitHub, DX and Faros own. Today the realistic exit is a tuck-in to Atlassian/DX, Datadog, Cowbell or AIUC.

```json
{"path": "research/ideation/round1/audits/insurer_first__gp.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 4, "fundability": 3}, "fatal_flaws": ["Within one owner, top-20% routing capture is 23.7-31% (1.2-1.5x), not 44%, and E5's fast lane is 8.5% vs 10.3%, not 4.2% vs 9.9%", "No loss variable: the repo record equals the deployment record (0.730 vs 0.730), the label is a pre-merge comment regex (precision 0.59, recall 0.31), and 68% of flagged PRs merge anyway", "Feature, not company: GitHub, Greptile, Grok Build, DX, Faros and Swarmia cover the parts, Cowbell, Harbor, Klaimee and AIUC are building insurer scoring, and the cross-insured pool shows no value (product lane 10.0% vs random 10.1%)"], "top_fix": "Replace the pre-merge failure-comment label with post-merge outcomes, score everything within owner, and re-pitch only what survives, as an attested, insurer-paid agent-in-repo relativity", "mind_changer": "K1 within owner on public data: April-June 2026 agent-in-repo records rank July-September reverts plus SZZ fix-ups at >=1.8x top-20% capture (owners with 10+ deployments) and Spearman >=0.3 after owner fixed effects", "steal": "E5's evaluation design for my eval company's autonomy limits; run-time configuration capture; agent x repo merge and revert labels as reward for my RL-data company", "overclaims": ["44% / 2.2x is pooled; within one owner it is 23.7-31%", "'frequency (0.72-0.77)': 0.77 is merge; failure 0.717 pooled, 0.506 within repo; r=0.47", "The 'credibility curve' is an AUC table that the repo record matches (0.648 vs 0.635)", "'10 PRs (AUC 0.68)': about one failure; Z=0.53", "'11.4% contradicted' is among assured PRs with feedback; floor 5.5%", "'break factors 9-20pp' are false-assurance shifts; resolve flat across harnesses", "'15% worse than random' is a naive claim policy; a claims model catches 30.4%", "'94,243 PRs nobody has': AIDev is public; Greptile has about 243k agent PRs"], "summary": "Careful research, but the experience signal mostly separates organizations by how often their reviewers file pre-merge failure reports. Inside one customer it is worth 1.2-1.5x, every product part is a platform feature, and insurers are building the scoring themselves."}
```
