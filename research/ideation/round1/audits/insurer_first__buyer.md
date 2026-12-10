# Afterproof (insurer_first): buyer audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Persona: the buyer that §3 names, a Head of Developer Platform. 600 engineers, ~200 repos, Copilot, Claude Code and Codex/Cursor, ~2,000 agent PRs merged a month, and an AI reviewer and analytics tool already paid for. Sources: RESULTS.md, the E JSONs and my read-only rerun of E2/E3, which reproduces pooled capture at 44.0%. Web search was capped, so I fetched competitor pages directly on 2026-12-09.*

## 1. Verdict
**PASS.** I would not buy it:
- the "loss" is a review-comment regex, not a post-merge cost;
- the 2.2x routing lift is pooled across owners and falls to 1.3–1.6x inside one org;
- the paid parts (pooling, a portable mod, an insurer feed) are what my CISO and GC would block.

I'd take only the money-back study in §8.

## 2. Scores
| | Score | Why |
|---|---|---|
| Wedge | 4 | My real question (which agent, in which repo, needs how much review), at $9,500, which is under my procurement limit. But the answer is a one-off report |
| Moat | 2 | My own history suffices. In big owners, the 26% of deployments with ≥10 feedback PRs carry 71% of PRs, and records don't transfer (0.45–0.51) |
| Novelty | 3 | DX tracks AI code "by commit, PR, team, agent, and repo"; Faros "routes each task based on evals built from your own code"; GitHub's Agent HQ has an agent control plane |
| Evidence | 4 | Reproducible, but the label has precision 0.59 and recall 0.31, 70% of flagged PRs merge, and no revert or incident is measured |
| Founder fit | 4 | They can ship the OSS Action, but can't clear vendor risk (no SOC 2, DPA or insurance certificate) |
| Fundability | 3 | No platform head subscribes, and no insurer asks (Coalition bundles AI-error cover free) |

## 3. Fatal flaws
1. **It rates near-misses, not losses.** Every failure figure is a PR-comment regex.
   - 66 of 150 confirmed defects are failing tests or CI, which my required checks already block.
   - 70.0% of flagged test-period PRs merged, against 74.1% of unflagged ones.
   - Reverts, hotfixes and incidents are unmeasured, because K1 hasn't run.
2. **Inside one org the value shrinks.** When each owner ranks only its own PRs, the top 20% catches 32.2% of failures (1.6x). That is for the 11 owners with ≥2 agents and ≥10 repos; the same owners pooled give 50.7%. Owners with ≥500 scored PRs get 26.7% (1.3x).
   - Within a repo the record ranks PRs at 0.51, so routing is a per-repo rule.
   - No owner reaches 2,000 agent PRs a month.
   - The four owners with ≥2 agents, ≥20 repos and ≥200 PRs a month (github, microsoft, dotnet, Azure) all belong to Copilot's vendor.
3. **The bureau is what I'd refuse.** "100K insureds at $150 a pull" means a third party sells my company's rating to carriers. No underwriter asks my risk manager about coding agents, so the risk manager won't co-sign, and legal sees a discoverable failure ledger.
4. **E6 breaks the "mod".** A lane certified on Jan 1 and never re-checked ran at 3.37% against a 2.5% target. The live controller held only by fast-tracking 6.4% of PRs, and it shut on Jan 29. A mod priced at renewal is already stale.

## 4. Fixable flaws
- **Outcome:** compute 30-day reverts, SZZ fix-ups and incident-linked PRs in my CI, and report review rework separately.
- **Proof:** quote only within-org numbers. Show the agent-in-repo record beats the repo's all-agent record by ≥0.03 AUC; today they tie (0.730 vs 0.730).
- **Product:** sell E6 as a GitHub check. Certified agent × repo cells get one-approver review, 10% sentinels and an evidence pack for our SOC 2 change control.
- **Attribution:** local agents commit as the developer. Ingest Claude Code's OpenTelemetry, the Copilot metrics API and Cursor's admin API; together they also carry model and effort fingerprints.
- **Data and price:** no egress by default and opt-in pooling. Charge a flat fee; $0.40 per agent PR taxes adoption.
- **Competitors:** add DX (Atlassian deal, Sept 2025), Jellyfish, Faros and Agent HQ.

## 5. Overclaims
| Quote | Correct figure |
|---|---|
| "catches **44%**… 2.2× random"; "2.2× the failures per review hour" | Pooled across 4,190 repos. Within one org: 26.7–32.2% (1.3–1.6x) |
| "experience predicts frequency (0.72–0.77)" | 0.77 is merge. Failure is 0.717 pooled and 0.506 within a repo |
| "an empirical credibility curve" | The repo's all-agent record traces the same curve: 0.580/0.648/0.672, vs 0.569/0.635/0.676 for the deployment |
| "11.4% are directly contradicted" | 11.4% of assured PRs that drew feedback; at least 5.5% of all assured PRs |
| "self-reports here route review worse than random (15% vs 20%)" | 15% is the agent's claim used naively; a claims model catches 30.4%. Insured-computed outcome records were never tested |
| "outcome-linked validity record… that nobody in the landscape has" | f00's bar is predicting incidents or losses; this predicts a regex-flagged comment |
| "break factors (D3's 9–20pp configuration shifts)" | False-assurance shifts on benchmark tasks. No production effect is measured |

## 6. What would change my mind
K1 run within orgs on fresh public PRs. Fit on April–June 2026. On July–November, the top 20% of each org's agent PRs must:
- hold ≥36% (1.8x) of PRs reverted or SZZ-fixed within 30 days;
- have a repo-clustered CI whose lower bound is ≥1.4x;
- beat the repo-only record by ≥0.03 AUC.

## 7. What I'd steal
- E6's sentinel-certified lane, for our merge queue.
- Z = n/(n+k) for thin cells.
- A rule that the agent saying "tests pass" never lowers review depth: at cold start it predicts more failure, not less (AUC 0.61).

## 8. Buyer checklist, data and price
**Would I sign today?**
- Measures post-merge losses: **no**
- Shows value within one org: **no**
- Beats my existing tools: **untested**
- Runs with no data leaving my network: **yes** for the Action, **no** for the mod
- Clears vendor risk: **no**. Org-wide contents:read for SZZ also means 3–6 weeks of security review, not "5 business days"
- Writes to rulesets or CODEOWNERS: **no**
- Sells no rating of my org: **no**
- Returns ≥5x its price: **no**
- Money-back pilot: **not offered**

**What I'd share:** monthly counts per hashed agent × repo (opened, merged, reverted, SZZ fix-ups, CI failures), plus model and effort, under NDA and for the pilot only.

**What I'd refuse:** source, diffs, PR text, repo names and postmortems; anything per developer, because local agents act under developer accounts and works-council and GDPR rules apply; and any portable rating for carriers.

**Price.**
- **Their list, for me:** $27,500 in year one, and $48K a year at 10,000 agent PRs a month.
- **Value:** at an assumed 0.4 reviewer-hours per agent PR and $100 an hour, those reviews cost ~$80K a month. E6's live lane skipped 5.8% of reviews, so halving those reviews saves ~$28K a year, about 1x the price.
- **What I'd accept:** a $5–10K study, refunded if §6's threshold fails, then at most $25K a year, flat, for the controller alone.

```json
{
 "path": "research/ideation/round1/audits/insurer_first__buyer.md",
 "verdict": "PASS",
 "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 4, "fundability": 3},
 "fatal_flaws": [
  "It rates near-misses, not losses. Every failure figure is a PR-comment regex (precision 0.59, recall 0.31). 66 of 150 confirmed defects are failing tests or CI, which required checks already block, and 70.0% of flagged test-period PRs merged anyway (74.1% of unflagged ones). Reverts, hotfixes and incidents are unmeasured because K1 hasn't run.",
  "Inside one org the value shrinks. When each owner ranks only its own PRs, the top 20% catches 32.2% of failures (1.6x) for the 11 owners with >=2 agents and >=10 repos; the same owners pooled give 50.7%. Owners with >=500 scored PRs get 26.7% (1.3x). Within-repo AUC is 0.51. No owner reaches 2,000 agent PRs a month, and the four fleet-shaped owners (github, microsoft, dotnet, Azure) all belong to Copilot's vendor.",
  "The bureau is what the buyer would refuse. '100K insureds at $150 a pull' means a third party sells my company's rating to carriers. No underwriter asks my risk manager about coding agents, and legal sees a discoverable per-vendor failure ledger.",
  "E6 breaks the 'mod'. A lane certified on Jan 1 and never re-checked ran at 3.37% against a 2.5% target and broke it in 2 of 3 months. The live controller held its target only by fast-tracking 6.4% of PRs, and it shut on Jan 29. A mod priced at renewal is stale when issued."
 ],
 "top_fix": "Replace the review-comment label with post-merge outcomes (30-day reverts, SZZ fix-ups, incident-linked PRs) computed in the customer's CI, and report every number within one org. Then sell E6's sentinel-certified light-review lane as a GitHub check with an evidence pack for SOC 2 change control, at a flat price, instead of a portable mod.",
 "mind_changer": "Run K1 within orgs on fresh public PRs. Fit agent x repo records on Apr-Jun 2026. On Jul-Nov, the top 20% of each org's agent PRs must hold >=36% (1.8x) of PRs reverted or SZZ-fixed within 30 days, the lower bound of the repo-clustered 95% CI must be >=1.4x, and the record must beat the repo-only record by >=0.03 AUC.",
 "steal": "E6's sentinel-certified light-review lane in my own merge queue (5-10% random sentinels, re-certified every 14 days on lagged exact binomial bounds); credibility weighting Z=n/(n+k) for thin agent x repo cells; and a rule that an agent's 'tests pass' never lowers review depth (at cold start it predicts more failure, not less: AUC 0.61).",
 "overclaims": [
  "'catches 44%... 2.2x random' and '2.2x the failures per review hour': pooled across 4,190 repos; within one org it is 26.7-32.2% (1.3-1.6x)",
  "'experience predicts frequency (0.72-0.77)': 0.77 is merge; failure is 0.717 pooled and 0.506 within a repo",
  "'an empirical credibility curve': the repo's all-agent record traces the same curve (0.580/0.648/0.672, vs 0.569/0.635/0.676 for the deployment at 1-10 PRs)",
  "'11.4% are directly contradicted': 11.4% of assured PRs that drew feedback; at least 5.5% of all assured PRs",
  "'self-reports here route review worse than random (15% vs 20%)': 15% is the agent's claim used naively, and a claims model catches 30.4%; insured-computed outcome records were never tested",
  "'outcome-linked validity record... that nobody in the landscape has': f00's bar is predicting incidents or losses; this predicts a regex-flagged comment",
  "'break factors (D3's 9-20pp configuration shifts)': these are false-assurance shifts on benchmark tasks; no production configuration effect is measured"
 ],
 "summary": "As the proposal's named first buyer (Head of Developer Platform, 600 engineers, ~2,000 agent PRs a month): PASS. The pooled numbers reproduce (44.0%), but the 'loss' is a pre-merge comment regex, and 70% of flagged PRs merge anyway. Inside one org, routing is worth 1.3-1.6x, not 2.2x, and the only fleet-shaped owners in the data are Microsoft's. The paid parts (pooling, a portable mod, an insurer feed) are what my CISO and GC would block, and DX, Faros, Jellyfish and GitHub Agent HQ already cover attribution and agent comparison. I'd accept a $5-10K study with no data egress, refunded unless within-org post-merge lift reaches 1.8x, then at most $25K a year flat for an E6-style certified-lane controller."
}
```
