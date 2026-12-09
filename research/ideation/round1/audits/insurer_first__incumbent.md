# Incumbent audit: Afterproof (`insurer_first.md`)

*Incumbent lens, 2026-12-09. "Re-run" marks my read-only recomputation on `data/cache/E/e4_features.parquet`. The web-search budget ran out, so competitor facts come from vendor pages fetched directly that day.*

## 1. Verdict
**PASS.** The first payer buys a repo-level signal that GitHub, Jellyfish and CodeRabbit already hold and can give away. The one thing I can't copy, a neutral portable mod, decays within months, and no risk-bearer is buying it.

## 2. Scores
- **Wedge 3.** The buyer is clear. Within one org, though, the record catches 23.8–31.2% of failures in a 20% review budget (1.2–1.55x, re-run), and naming the agent adds 1–3pp over the repo record I already show.
- **Moat 2.** Product class rates are worthless (0.45–0.54). Public repo features fail K3 (re-run: AUC 0.53 vs the 0.57 bar). Fingerprints live in vendor telemetry. There is no loss data.
- **Novelty 3.** GitHub shipped per-agent Claude and Codex session counts (Aug 7, 2026), opt-in peer benchmarks (Oct 22), Copilot approvals (Oct 28) and per-repo Copilot-reviewed PRs with "no later change request from a human reviewer" (Nov 17). The join is one feature.
- **Evidence 4.** Numbers trace to JSON, but an owner-level failure rate with no agent or repo attribution reproduces the headline (re-run: AUC 0.712 vs 0.717; capture 43.8% vs 44.0%).
- **Founder fit 4.** Rare rigor, and a $0 Action. No actuarial credibility, MGA ties, SOC 2 or distribution.
- **Fundability 3.** "That's a GitHub feature" plus "no insurer has asked" fails both tests: a 90-day payer and a compounding moat.

## 3. Fatal flaws
1. **What gets paid for is an org signal I already hold.** Pooled lift mostly separates orgs by how often their reviewers file failure comments.
   - Within one owner, the deployment record catches 23.8% of failures (579 owners with 2+ deployments), 28.6% (77 with 5+) and 31.2% (20 with 10+).
   - The repo record, without agent attribution, catches 21.7%, 25.8% and 30.0% (re-run). E5's replication finds a repo-record lane as safe as the deployment lane (4.20% vs 4.18%).
   - A $9,500 study sells those 1–3pp against my free bundle.
2. **The bureau's product doesn't last a policy year.**
   - A mod frozen on 2025-10-01 falls from AUC 0.70 (October) to 0.63 (March); the live record holds 0.71–0.75 (re-run).
   - E6's never-re-checked lane ran 3.37% against a 2.5% target; the re-certified lane held only by fast-tracking 6.4% of PRs, against 29.9% in hindsight.
   - Continuous monitoring in the merge path works, and that is my turf. The portable annual mod, the only thing a bureau sells, decays.

## 4. Fixable flaws
- **Computed by the insured.** A customer-run Action produces the self-report that §9.2 rejects. *Fix:* a read-only GitHub App that Afterproof operates, with an org-wide repo manifest and signed exports.
- **The rated party writes the loss record.** 34.5% of failure-flagged test PRs have reports only from the PR author's own account (E5 replication). *Fix:* score feedback from other accounts, plus 30-day reverts.
- **The mod is static.** *Fix:* sell E6's loop as a certified autonomy limit: 14-day re-certification and 5–10% random sentinels.
- **Wrong unit.** *Fix:* rate the repo. Sell agent relativities only where they beat the repo record by ≥0.03 AUC out of sample, excluding openclaw/openclaw.
- **Break factors.** *Fix:* measure failure shifts after model, effort or harness changes at design partners. AIDev has no configuration fields.

## 5. Overclaims
- **"drawn from records the agent can't write to"**
  - In 4,296 of 12,442 failure-flagged test PRs (34.5%), the only reports come from the PR author's account.
  - Up to 49.9% of those comments match an agent-signature regex.
- **"catches 44%… 2.2× random" and "2.2× the failures per review hour"**
  - The figure is pooled across 3,071 owners and counted per PR, not per hour.
  - An owner-only record gets 43.8%. Within one owner the lift is 1.17–1.55x.
- **"experience predicts frequency (0.72–0.77)":** failure AUC is 0.717, and 0.506 within a repo. The 0.77 is for merges.
- **"an empirical credibility curve":** the repo's all-agent record traces the same curve: 0.58 vs 0.57 at 1–2 PRs, 0.65 vs 0.64 at 3–5, and 0.730 vs 0.730 at 26–50.
- **"Only their own history answers it (0.63 vs 0.45)"**
  - 79.7% of the 889,610 pairs come from openclaw/openclaw, and 93.6% from ten repos.
  - The 0.45 has a CI of [0.39, 0.57], which includes chance.
- **"11.4% are directly contradicted":** this is 11.4% of assured PRs that drew feedback, and at least 5.5% of all assured PRs.
- **"break factors (D3's 9–20pp configuration shifts)":** the 9.1–19.8pp shifts are in false assurance on benchmark tasks. In three of four harness swaps the resolve rate did not change significantly.
- **"an outcome-linked validity record (94,243 test PRs) that nobody in the landscape has":** AIDev is public, and I hold the underlying events.

## 6. Mind-changer
A risk-bearer contract I can't be party to. By day 90, one MGA or carrier pays at least $25K for a pricing pilot. The pilot quotes at least 3 insureds on an agent-in-repo figure that Afterproof computes from post-merge outcomes (30-day reverts or incidents).

## 7. Steal
- Credibility-shrunk agent × repo trust levels (Z = n/(n+k)) inside Copilot approvals.
- E6's sentinel re-certification, shipped as "certified auto-merge".
- Trust resets on model or effort changes. In D3, raising effort moved resolve +9.5pp and false assurance +14.8pp.
- Never route on agent claims, whose lane fails 12.5% of the time.

## 8. Copy plans

| Incumbent | Copy in 6–12 months | Trivial | Hard | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Join agent IDs to per-repo outcomes; gate Copilot approvals and rulesets on the result; use the peer benchmarks (size × 10 industries) as the class plan; bundle it free | Every PR, review, revert and CI event; CI and Code Quality metadata (K3's features) | Copilot is a producer, and Claude and Codex are partners; paid by the insured; benchmarks are deleted after 30 days; no GitLab | Publish per-vendor relativities; cover every forge |
| Frontier lab (coding agent, RL team) | Claude Code already matches sessions to merged PRs. Add revert outcomes, per-repo autonomy (Grok Build's approver has a "Maximum Risk Threshold"), RL rewards and refunds on reverts | Model, effort and harness fingerprints: Afterproof's moat item 1 | Own agent only; grades itself (D8: reviewers fooled 40% vs 29%); ZDR orgs excluded | Rate vendors in shared repos; never sell labels to labs |
| CodeRabbit / Greptile / Graphite / Qodo | Add the agent × repo record to merge risk. CodeRabbit already merges PRs whose "Merge risk is Minimal or Low" | Multi-forge installs; PR-level review (0.71–0.74 vs record 0.506 within a repo) | Rating their own approvals; Graphite sits inside Grok Build | Audit approvers with sentinels |
| Faros / LinearB / Jellyfish / DX | Per-repo agent scorecards; incident-linked failure rates; gitStream "auto-merge… PRs from trusted teams"; Jellyfish benchmarks against 1,000+ orgs | Connectors, incidents, the VP Eng budget | Paid by the insured; Atlassian owns DX and sells Rovo Dev | Be their neutral, attested feed |
| Braintrust / Arize (Dynatrace) / Judgment | Rebrand as "outcome-linked evals"; Dynatrace ties incidents to deploys | Traces, judges | No forge position; reading the trace adds +0.035 (n.s.) | Never pitch as evals |

**Single best defense: own the audit, not the score.** Be the independent certifier named in contracts for each agent-in-repo autonomy limit: random sentinel re-reviews, 14-day re-certification, and coverage of every forge, agent and AI approver. Deliver it as warranty or SOC 2 change-control evidence. Every incumbent above builds the agent, approves the PR, or is paid by the rated party.

```json
{"path": "/home/user/truth-quotient/research/ideation/round1/audits/insurer_first__incumbent.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 4, "fundability": 3}, "fatal_flaws": ["The paid value is an org-level signal incumbents hold: an owner-only record reproduces the headline (AUC 0.712 vs 0.717; top-20% capture 43.8% vs 44.0%). Within one owner the deployment record catches 23.8-31.2% (1.17-1.55x), only 1-3pp above a repo record with no agent attribution (21.7-30.0%), and E5's repo-record lane matches the deployment lane (4.20% vs 4.18%)", "The bureau's product doesn't last a policy year: a mod frozen on 2025-10-01 falls from AUC 0.70 to 0.63 within six months while the live record holds 0.71-0.75. E6's never-re-checked lane ran 3.37% against a 2.5% target, and the re-certified lane covered 6.4% of PRs vs 29.9% in hindsight"], "top_fix": "Re-scope from a portable annual mod to an Afterproof-operated, sentinel-audited autonomy certificate per agent x repo (E6 loop), scored on feedback from other accounts plus 30-day reverts, and sold as third-party evidence to a risk-bearer or SOC 2 auditor", "mind_changer": "By day 90, one MGA or carrier pays at least $25K for a pricing pilot that quotes at least 3 insureds on an Afterproof-computed agent-in-repo figure scored on post-merge outcomes (30-day reverts or incidents)", "steal": "Credibility-weighted agent x repo trust levels inside Copilot approvals; E6 sentinel re-certification as certified auto-merge; trust resets on model or effort change; never route on agent claims or product reputation", "overclaims": ["'records the agent can't write to': in 34.5% of failure-flagged test PRs (4,296 of 12,442) the only reports come from the PR author's account", "'44%... 2.2x' and 'per review hour': pooled across 3,071 owners and per PR; an owner-only record gets 43.8%; within one owner 1.17-1.55x", "'frequency (0.72-0.77)': failure AUC 0.717 (0.77 is merges); 0.506 within a repo", "'credibility curve': the repo record traces it (0.58 vs 0.57, 0.65 vs 0.64, 0.730 vs 0.730)", "'0.63 vs 0.45': 79.7% of pairs from openclaw/openclaw, 93.6% from ten repos; the 0.45 CI [0.39, 0.57] includes chance", "'11.4% directly contradicted': of assured PRs that drew feedback; at least 5.5% of all assured PRs", "'D3's 9-20pp' break factors: false-assurance shifts on benchmarks; resolve unchanged in 3 of 4 harness swaps", "'validity record nobody has': AIDev is public; GitHub holds the underlying events"], "summary": "PASS from the incumbent seat. The routing value the self-insurer would pay for is an org- and repo-level signal GitHub, Jellyfish and CodeRabbit already hold. The one piece incumbents can't credibly sell, a neutral portable mod, decays within months and has no buyer. Survival means becoming the contractually named independent auditor of agent autonomy limits, not a score vendor."}
```
