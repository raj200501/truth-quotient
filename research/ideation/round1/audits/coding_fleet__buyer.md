# Afterdone (coding_fleet): buyer audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Buyer lens, 2026-12-09: Head of Developer Platform; 600 engineers, ~200 repos, three agent products, ~2,000 agent PRs a month; I already pay for an AI reviewer and an analytics tool. Read-only replays on `data/cache/E/` use the founders' features (read-only scratch scripts, not published). Vendor pages were fetched directly (web search exhausted).*

## 1. Verdict
**PASS on a paid Q1 2027 pilot; I'd take only the free self-hosted backfill.** Inside one org the signal is 1.5× random, comes from the repo's history rather than the agent's, and tools I already pay for make the same decision.

## 2. Scores
- **Wedge 4.** Crisp buyer and install, but my reviewer already sells the decision: CodeRabbit Essentials includes "Triage (prioritized PR queue, auto-merge low-risk PRs)".
- **Moat 2.** The ledger is a group-by over GitHub events I own. DX already tracks "AI-generated code by commit, PR, team, agent, and repo".
- **Novelty 2.** MergeShield ships it: "Each agent earns a trust score based on their PR history, risk outcomes", gating auto-merge ($149/month; overage $0.12–0.15 per analysis).
- **Evidence 4.** Pooled numbers reproduce and D8 strengthens the reading ceiling; at my unit they shrink to 31% capture and an uncertifiable lane.
- **Founder fit 5.** Rigorous; can ship the OSS CLI for $0; nothing yet passes my vendor-risk review.
- **Fundability 3.** No buyer pull; crowded dev-tools budget line.

## 3. Fatal flaws
1. **Inside my org the record adds ~1pp over what I have.** Ranked within 15 org-like owners (≥10 repos, ≥100 test PRs, e.g. Microsoft, dotnet):
   - The riskiest 20% hold **31.4%** [28.3, 34.2] of failures, not 44% (Microsoft 33.6%).
   - The repo's all-agent record gets 30.7%; description length alone, 29.7%.
   - A PR-text model (length plus "tests pass") gets 34.4%.
2. **The reviewer-hour saver can't be certified at my volume.**
   - I replayed the founders' frozen E6 controller (10% sentinels) on the six largest single-owner streams (Jan–Mar 2026; 556–1,842 agent PRs/month).
   - At τ=2.5% it opened at **0 of 7** checkpoints in all six. At τ=5% it opened in two, and one of those lanes ran at 12.9%.
   - With τ at half each org's prior-quarter rate (minimum window cut to 200), 6 of 8 stayed shut.
   - Uncertified, a within-owner 20% lane fails 7.0% vs 9.8% and holds 15% of failures, too many to skip review.
   - The pitched required check ("where the record has earned `fast-lane`") is set-and-forget; E6 shows that drifting to 3.37% against 2.5%.
   - Certification needs pooled volume; locality forbids pooling.
3. **No net-new budget.**
   - $1.50 per scored PR exceeds CodeRabbit's $1 per full review (pay-per-review).
   - gitStream already can "label pull requests from GitHub Copilot, Cursor, Claude Code" and "Approve docs, tests, formatting and one-line fixes automatically".

## 4. Fixable flaws
- **Label.** The failure flag has precision 0.59, recall 0.31; 66 of 150 blind-labelled defects are failing tests/CI, which my required checks already block. *Fix:* 30-day reverts, fix-forwards, incident links and non-operator change requests, validated on 200 of my PRs.
- **Data path.** An org-wide App reading PRs and logs fails security review. *Fix:* make the in-CI CLI primary: no egress, comments classified on my LLM endpoint, hashed output, fail-open checks.
- **Baselines.** *Fix:* report lift over repo history, PR size and my reviewer's risk label, not over random.
- **Fleet view.** In org-like owners agents rank at 0.63 [0.50, 0.68] (123 repos), too weak to move seat spend. *Fix:* compare agents per task type with the operator held fixed.
- **People.** The "agent in this repo" share includes the engineer who launched it. *Fix:* never score operators or reviewers; ship a DPIA and works-council pack.
- **Lane.** *Fix:* certify per change class (docs, tests, dependency bumps), pooled across my repos, and keep one human approval for SOC 2 change control.
- **D1 (new).** Green-and-done runs fail hidden tests 51.6% without a spec, 28.5% with one. *Fix:* record spec quality; keep unspecified agent tickets out of any fast lane.

## 5. Overclaims
- "Reviewing the riskiest 20% of PRs catches 44% of human-reported failures, 2.2× random (E3)." Pooled over 4,190 repos; within one org, **31.4% (1.5×)**.
- "catching 44% of failures takes reviewing 20% of agent PRs instead of 44%, so under half the deep-review hours." I review 100%, not a random 44%; skipping the other 80% forfeits 56–69% of caught failures.
- "22.6% of cases, against 14.2% without the claim (E; blind labels, n=400)." Only among PRs that drew feedback (n=150 and 179).
- "stacked with the record (0.78 in the lab, D7)" and "Adding the record lifts it to 0.78". D7's record is each system's pass rate on other benchmark tasks, constant within a deployment; the reviewer alone gets 0.71 (0.61 on strong agents, D8).
- "failure AUC 0.64 after 3–5 PRs with feedback and 0.68 after 6–10". The repo's all-agent record gets 0.648 and 0.672.
- "The PR description that buyers triage on today is worse than random (E3)." Only claim-free-first is (15%); a claims model catches 30.4% pooled, 34.4% within an org.
- "a powered test is running". Stale: D8 confirmed it (fooled 40% vs 29%, p=0.008).

## 6. Mind-changer
A self-hosted backfill on my last two quarters (~12k agent PRs; train Q3, test Q4) with post-merge labels. **Threshold:** riskiest-20% capture ≥40% and ≥8pp above the best of repo history, PR size and my reviewer's risk label, on the repo-bootstrap lower bound.

## 7. Steal
- E6's sentinel audits and 14-day re-certification, wrapped around my existing auto-merge rules.
- "Agent assurance never lowers review depth."
- Config stamps.
- Auditing my AI reviewer's approvals against 30-day outcomes, for renewal leverage.

## 8. Buyer lens
**My problem:** ~10k reviewer-hours a year on agent PRs, escaped defects, and an auto-merge policy my SOC 2 auditors accept. **Today:** a reviewer with Triage on every PR, analytics by agent × repo, rulesets, required CI.

| Would I sign? | Status |
|---|---|
| Self-hosted; no code, log or comment-text egress | Partial (CLI offered, App primary) |
| Advisory and fail-open in the pilot | Fail (required check) |
| ≥40% within-org capture on post-merge labels | Fail (public proxy 31%) |
| Lane certifiable at 2k PRs/month, human approval kept | Fail |
| No per-person scoring; DPIA | Unaddressed |
| SOC 2 Type I within 6 months, pen test, cyber/E&O, DPA, SSO | Fail |
| Priced below my reviewer's per-review fee | Fail |
| Apache-2.0 core, data export | Pass |

**Would share** (hashed, inside my VPC): PR and repo IDs, agent and config stamp, timestamps, size, review states, CI conclusions, and revert, fix-forward and incident links.

**Would not share:** code or diffs, PR and comment text, Actions logs, agent transcripts and prompts, author, operator or reviewer identities, and postmortems.

**Price I'd accept:**
- The backfill, free.
- A $10K fixed pilot, advisory only, credited, converting only on the §6 threshold.
- Year one at $20–25K flat (≈$0.83–1.04 per PR).
- At most $40K, once a certified lane skips ≥10% of reviews at or below my escaped-defect rate.

Anchor: agent-PR review costs me ≈$1.1M a year (25 minutes at $110/hour). E6's internet-scale 6% skip is worth ≈$45–65K gross; at my volume, ≈$0.

Sources: [CodeRabbit](https://www.coderabbit.ai/pricing), [gitStream](https://linearb.io/platform/gitstream), [DX](https://getdx.com/), [MergeShield](https://mergeshield.dev/).

```json
{"path": "research/ideation/round1/audits/coding_fleet__buyer.md", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 2, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["Inside one org the record adds about 1pp over what the buyer already has. Ranked within 15 org-like owners (>=10 repos, >=100 test PRs), the riskiest 20% hold 31.4% [28.3, 34.2] of failures, not 44%. The repo's all-agent record gets 30.7%, description length alone 29.7% and a PR-text model 34.4%", "The reviewer-hour saver can't be certified at buyer volume. The founders' frozen E6 controller, replayed on the six largest single-owner streams (556-1,842 agent PRs/month, Jan-Mar 2026), opened at 0 of 7 checkpoints at tau=2.5% in all six. At tau=5% it opened in two orgs, and one of those lanes ran at 12.9%. With tau at half each org's own prior-quarter rate it stayed shut in 6 of 8 orgs. An uncertified within-owner lane runs 7.0% vs 9.8% and holds 15% of failures. The pitched required-check lane is set-and-forget, which E6 shows drifting to 3.37% against a 2.5% target", "No net-new budget. $1.50 per scored PR costs more than CodeRabbit's $1 per full review, and CodeRabbit Essentials already includes Triage with auto-merge of low-risk PRs. gitStream labels Copilot/Cursor/Claude Code PRs and auto-approves docs and tests. DX tracks AI code by agent and repo. MergeShield gates auto-merge on per-agent PR-history trust at $149/month"], "top_fix": "Stop selling a ranking; sell the control. Ship a self-hosted, fail-open layer of sentinel audits and re-certification around the auto-merge rules buyers already run (CodeRabbit Triage, gitStream, GitHub rulesets), certified per change class at single-org volume. Re-base every claim on within-org lift over existing signals, using post-merge labels", "mind_changer": "Self-hosted backfill on my last two quarters (~12k agent PRs; train Q3, test Q4) with post-merge labels: 30-day revert, fix-forward, incident link, and changes requested by non-operators. Threshold: riskiest-20% capture >=40% and >=8pp above the best of repo history, PR size and my AI reviewer's risk label, with the repo-bootstrap lower bound above that baseline", "steal": "E6's sentinel audits and 14-day re-certification wrapped around my existing auto-merge rules; 'agent assurance never lowers review depth'; config stamps; a quarterly audit of my AI reviewer's approvals against 30-day outcomes, as leverage at renewal", "overclaims": ["'Reviewing the riskiest 20% of PRs catches 44% of human-reported failures, 2.2x random (E3)': pooled over 4,190 repos; within one org it is 31.4% (1.5x)", "'catching 44% of failures takes reviewing 20% of agent PRs instead of 44%, so under half the deep-review hours': the buyer reviews 100%, not a random 44%; skipping the other 80% forfeits 56-69% of the failures caught now", "'22.6% of cases, against 14.2% without the claim (E; blind labels, n=400)': only among PRs that drew feedback, n=150 and 179", "'stacked with the record (0.78 in the lab, D7)' / 'Adding the record lifts it to 0.78': D7's record is each system's pass rate on other benchmark tasks, constant within a deployment; the reviewer alone gets 0.71, and 0.61 on strong agents (D8)", "'failure AUC 0.64 after 3-5 PRs with feedback and 0.68 after 6-10': the repo's all-agent record gets 0.648 and 0.672", "'The PR description that buyers triage on today is worse than random (E3)': only claim-free-first is (15%); a claims model catches 30.4% pooled and 34.4% within an org", "'a powered test is running': stale; D8 confirmed it (fooled 40% vs 29%, p=0.008)"], "summary": "PASS on a paid pilot; I'd take only the free self-hosted backfill. Inside one org the deployment record puts 31% of failures in the riskiest 20% of PRs (1.5x random). A per-repo record or PR description length matches it, and a PR-text model beats it. The frozen E6 controller never certifies a 2.5% fast lane on single-org streams of 556-1,842 agent PRs/month. CodeRabbit Triage, gitStream, DX and MergeShield already sell the decisions, MergeShield at about a tenth of the per-PR price. I'd pay a $10K pilot and $20-25K/yr only if my own backfill reaches >=40% capture, 8pp above my existing signals. Steal: the sentinel re-certification loop and the AI-reviewer audit. (Scratch note: my first runs overwrote same-named shared scratch files within_owner.py, within_owner_lane.py and within_owner_ci.py, one of them cited by the DD audit; my own scripts were kept in a separate scratch folder outside the repository.)"}
```
