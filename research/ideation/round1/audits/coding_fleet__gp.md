# Afterdone (coding fleet): GP audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Numbers come from RESULTS.md, the results JSONs and my re-cut of the founders' cached E4 features (`data/cache/E/e4_features.parquet`): same features, same 2025-10-01 split, owner-clustered bootstrap. The scripts are not committed. Competitor pages were checked on 2026-12-09.*

## 1. Verdict

**PASS.** Inside one buyer, the agent-in-repo ledger catches 28–30% of failures in a 20% review budget. That is about 2pp more than a repo-level record GitHub, LinearB and Jellyfish already hold, and less than a model of the PR text. CodeRabbit (valued at $1.5B) already sells the review-allocation decision. This is a feature.

## 2. Scores

| | Score | Why |
|---|---|---|
| Wedge | 4 | The pain and budget are real: agents touch ~28% of PRs at Jellyfish's median company, and Intercom auto-approves 19.2%. But the 48-hour backfill will show buyers ~28%, not 44% |
| Moat | 2 | A per-tenant GROUP BY over GitHub data that customers and incumbents already hold. Reviews, merges, reverts and check conclusions never expire. K2 is unproven |
| Novelty | 2 | GitHub's per-repo Copilot-agent metrics, CodeRabbit Triage, gitStream risk tiers and Faros config routing already ship. Outcome-weighted tiers are one feature away for each |
| Evidence | 4 | The research is rigorous and candid, but the headline is pooled across 3,071 owners. Its label is a regex (recall 0.31) that vanishes on fast-laned PRs |
| Founder fit | 6 | They can ship the CLI and backfill for $0 this month. They have no go-to-market answer to CodeRabbit's and LinearB's sales teams |
| Fundability | 3 | Seed investors will ask "why not CodeRabbit Triage plus GitHub metrics?" Today the honest answer is two points of capture |

## 3. Fatal flaws

1. **The 44% reflects which org a PR comes from, not triage skill.** Pooled, a record of all agents in all of an owner's repos catches 43.8% (AUC 0.712), matching the deployment ledger's 44.0% (0.717). Within owners with ≥3 repos (129 owners, 35,250 test PRs), the ledger catches **27.9% [24.9, 30.2]** at AUC 0.584. With ≥5 repos it catches 29.7%, and with ≥10 repos 31.3%. That sits at or under the proposal's own K1 kill line (30%) before any design partner.
2. **The unique asset adds about two points.** Within those owners, the agent-in-repo ledger beats an all-agents repo record by **+2.5pp [0.9, 4.0]** (≥3 repos) and +2.2pp [0.4, 4.1] (≥5 repos). A model of the PR text alone catches **31.7%** and beats the ledger by +3.9pp [1.0, 7.2]. Inside a buyer, the "noise" outranks the record, and the record's margin over data incumbents hold is a feature's worth.
3. **The label disappears wherever the product acts.** The record learns from human failure comments (regex precision 0.59, recall 0.31). Fast-laned PRs draw no comments, so earned trust confirms itself. Buyers gate on reverts, and Intercom reports reverts on 0.22–0.53% of AI-authored PRs. At that rate a deployment needs hundreds of PRs to see one revert, so "useful after 3–5 PRs" fails for any label that should unlock auto-merge.

## 4. Fixable flaws

- **A "deployment" is mostly one developer.** 67.2% of closed PRs come from human accounts (Claude Code 97.8%, Codex 100%), and 61% of deployments with 10+ PRs have a single author. Tiers would rank engineers. *Fix:* limit v1 to bot-authored agents (a third of PRs) and track interactive tools at repo level only.
- **Wrong label.** *Fix:* relabel AIDev by reverts, 30-day fix-forwards and red base-branch CI after merge, and publish base rates per deployment-month.
- **Stacking.** *Fix:* drop 0.78 and stack a PR-view reviewer within deployments on AIDev.
- **Missing rivals.** The table omits CodeRabbit Triage, GitHub's repo-level metrics, Jellyfish, Sonar's agentic-AI gate and Intercom's in-house build. *Fix:* sell the outcome feed into them, priced per repo, since a tier is constant within a deployment.
- **Locality Index.** Publishing "Copilot 22%" contradicts the thesis that product rankings carry no information. *Fix:* publish locality statistics only.

## 5. Overclaims

- "a deployment's earlier outcomes predict whether its next PR draws a failure report at AUC 0.72". That is pooled across 4,190 repos. It is 0.506 within a repo and 0.584 within an owner with ≥3 repos.
- "catching 44% of failures takes reviewing 20% of agent PRs instead of 44%". For one org it is 27.9–29.7% (1.4–1.5× random), and buyers review about 100% today, not a random 44%.
- "The agent's word is noise". The 15% comes from a naive policy. A claims model catches 30.4% (E3 JSON), and 31.7% within owners.
- "Adding the record lifts it to 0.78, with 82% pair accuracy (D7)." D7's 0.775 pairs the trace-view reviewer with each system's pass rate on other tasks, the kind of record E2 shows doesn't transfer (0.50–0.54). A GitHub App sees only the PR view (0.71). Within a deployment the record is constant and adds nothing.
- "Reviewers contradict Copilot's assurances in 22% of blind-checked cases, against 6% for Claude Code". The samples are n=84 and n=94 with LLM labels. Copilot is steered through PR comments by design ("@copilot tests are failing").
- "a third to a half belongs to that agent in that repo". That share is a residual (1 − 0.325 − 0.065 − 0.275 = 0.335 for failures) and includes operator effects. The repo record matches the deployment record (0.648 vs 0.635 at 3–5 PRs).
- "harness and effort settings that move a model's false assurance by 11–17pp (D3); our stamp does". Those settings move claims, which Afterdone never uses. Resolve rates were 59% vs 60%.

## 6. What would change my mind

Backfill 3 partners, each with ≥5 repos and ≥2,000 agent PRs, labeled by reverts and fix-forwards. The ledger must beat a repo-only record plus a PR-text model by **≥8pp of capture at a 20% budget**, with an owner-clustered CI that excludes zero. On public data, adding the ledger to a PR-text model adds +0.8pp (≥3 repos) to +2.0pp (≥5). If it clears 8pp, I move to MAYBE.

## 7. What I'd steal

- **For my eval company:** the 48-hour "your policy would have caught X% last quarter" backfill on the customer's own history, and "reliability is local" as the case for per-customer evals.
- **For my RL-environment company:** post-merge outcomes keyed to agent and config as reward labels, PR pairs from different agents in the same repo (repo effects cancel), and inverse assurance as a cheap overclaiming penalty.
- **For everyone:** the config stamp (model, harness and effort per PR).

## 8. Portfolio-overlap map

| Afterdone part | Who does it or will within 12 months |
|---|---|
| Finding agent PRs | GitHub AI Controls audit logs with `actor_is_agent` (GA Feb 2026); Anthropic's `claude-code-assisted` label; Jellyfish |
| Record per agent per repo | GitHub's per-repo Copilot-agent created/merged counts (GA Jul 2026); LinearB per-tool acceptance trends; Jellyfish's agentic-merged PRs |
| Tiers, routing, auto-approve | CodeRabbit Triage ($143M at $1.5B, Aug 2026); gitStream; LinearB, whose next skills "focus on code review and merging"; Cursor (now SpaceXAI's Grok Build); Intercom in-house |
| Config routing | Faros Time Machine; LinearB's effort skill |
| PR-level evidence | CodeRabbit, Greptile, Copilot and Codex review |
| The ledger as training data | My RL-environment company and the labs' telemetry: buyers, and a trust conflict if it is ever resold |
| My eval company | Low overlap, since it serves agent builders. Dynatrace (owner of Arize) and Datadog (a CodeRabbit investor) are the likely acquirers |

**The $1B outcome** is the neutral system that grants agents write access based on outcomes, across code, infrastructure and data. CodeRabbit already claims "the control layer for software change," and GitHub owns the substrate. Afterdone's realistic exit is a $20–60M tuck-in.

```json
{"path": "research/ideation/round1/audits/coding_fleet__gp.md", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 2, "evidence": 4, "founder_fit": 6, "fundability": 3}, "fatal_flaws": ["The 44%-in-20% headline reflects which org a PR comes from: an owner-only record gets 43.8% pooled; within owners with >=3 repos the ledger catches 27.9% [24.9, 30.2], at or under the proposal's own 30% K1 kill line", "Within owners the agent-in-repo ledger beats a repo-only record (what GitHub/LinearB/Jellyfish hold) by only +2.2 to +2.5pp, and a PR-text claims model beats the ledger by +3.9pp [1.0, 7.2]", "The training label (human failure comments, recall 0.31) vanishes on fast-laned PRs; reverts run at 0.22-0.53% at Intercom, too rare to learn per deployment in 3-5 PRs"], "top_fix": "Rebuild the evidence on the buyer's unit: within-owner capture on revert/fix-forward labels against repo-only plus PR-text baselines; if the margin stays near 2pp, sell the outcome feed to CodeRabbit/LinearB instead of competing", "mind_changer": "In 3 partners (>=5 repos, >=2,000 agent PRs each, revert/fix-forward labels) the ledger beats repo-only record plus PR-text model by >=8pp capture at 20% budget, owner-clustered CI excluding zero; public data shows +0.8 to +2.0pp", "steal": "The 48-hour counterfactual backfill as a sales motion (eval co); post-merge outcomes keyed to agent x config and cross-agent same-repo pairs as reward data (RL co); the per-PR config stamp", "overclaims": ["'next PR ... failure report at AUC 0.72': pooled across 4,190 repos; 0.506 within repo, 0.584 within a >=3-repo owner", "'catching 44% ... reviewing 20%': 27.9-29.7% within one org, against ~100% review today", "'The agent's word is noise': a claims model catches 30.4% pooled and 31.7% within owners", "'lifts it to 0.78': trace-view reviewer plus a system-level benchmark record; a constant within a deployment", "'Copilot 22% vs Claude Code 6%': n=84/94, LLM labels, confounded by in-PR steering", "'a third to a half belongs to that agent in that repo': a residual including operator effects; repo record matches the deployment record", "'harness and effort ... 11-17pp; our stamp does': moves claims, not resolve (59% vs 60%)"], "summary": "PASS. Re-cut of the founders' features: the pooled 44% reflects which org a PR comes from; inside one org the ledger catches 28-30%, ~2pp above a repo-only record incumbents hold and below a PR-text model. CodeRabbit Triage, GitHub's per-repo agent metrics, gitStream and Jellyfish cover the parts; the best exit is a tuck-in."}
```
