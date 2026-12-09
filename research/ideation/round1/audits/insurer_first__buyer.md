# Afterproof (insurer_first): buyer audit

*Persona: Head of Developer Platform. 600 engineers, ~200 repos, Copilot, Claude Code and Codex/Cursor agents, ~2,000 merged agent PRs a month, and an AI code reviewer and engineering-analytics tool already paid for. The proposal's §3 names a buyer like me, so I play myself. Numbers come from RESULTS.md, the E-study JSONs and my read-only rerun of the E2/E3 model on `data/cache/E/prs.parquet`, which reproduces pooled top-20% capture at 44.0%. The session's web-search cap was reached, so competitor facts come from primary pages fetched on 2026-12-09.*

## 1. Verdict
**PASS.** I would not pay for this in Q1 2027, for three reasons:
- Its "loss" is a review-comment regex, not anything I pay for after merge.
- Its 2.2x routing lift is pooled across thousands of owners and falls to 1.3–1.6x inside one org.
- Its paid differentiators (pooling, a portable mod, an insurer feed) are what my CISO and GC would block.

I'd take only the money-back study in §8.

## 2. Scores
| | Score | Why |
|---|---|---|
| Wedge | 4 | It answers my question ("which agent in which repo, how much review") at $9,500, under my $10K procurement threshold. But it delivers a one-off report in insurance language |
| Moat | 2 | My own history suffices where it matters: at owners with 1,000+ agent PRs a year, the 26% of deployments with ≥10 feedback PRs carry 71% of PRs. Records don't transfer (0.45–0.51), and I'd refuse pooling |
| Novelty | 3 | DX tracks AI code "by commit, PR, team, agent, and repo"; Faros "routes each task based on evals built from your own code"; GitHub announced Agent HQ's "control plane to govern AI access and agent behavior" in Oct 2025 |
| Evidence | 4 | Large, leakage-controlled and reproducible. But the failure label has precision 0.59 and recall 0.31, 70% of flagged PRs merge anyway, and no revert or incident is measured |
| Founder fit | 4 | Two engineers can ship the OSS Action, the one part I'd run. They can't clear vendor risk (no SOC 2, DPA or insurance certificate) or sign the ASOP 12 memo they promise |
| Fundability | 3 | No platform head will sign a subscription on this evidence, and no insurer is asking (Coalition bundles AI-error cover at no extra premium) |

## 3. Fatal flaws
1. **It rates near-misses, not losses.**
   - Every failure figure uses a PR-comment regex.
   - Of 150 blind-confirmed defects, 66 are failing tests or CI, which my required checks already block.
   - In the test period, 70.0% of flagged PRs merged anyway, against 74.1% of unflagged ones.
   - My costs come after merge: reverts, hotfixes, incidents. K1, which would test for them, hasn't run.
2. **Inside one org the value shrinks, and orgs like mine aren't in the data.** In my rerun, each owner ranks only its own PRs:
   - For the 11 owners with ≥2 agents and ≥10 scored repos, the top 20% catches 32.2% of failures (1.6x random), against 50.7% when the same owners are pooled.
   - For owners with ≥500 scored PRs it catches 26.7% (1.3x).
   - The record ranks PRs within a repo at 0.51, so the routing policy is a per-repo rule my analytics tool approximates.
   - No owner reaches 2,000 agent PRs a month. The four that combine ≥2 agents, ≥20 repos and ≥200 PRs a month (github, microsoft, dotnet, Azure) all belong to Copilot's vendor.
3. **The bureau is what I'd refuse.**
   - Portability, pooling and "100K insureds at $150 a pull" mean a third party sells a rating of my company to carriers.
   - No underwriter asks my risk manager about coding agents, so the risk manager won't co-sign.
   - Legal sees a discoverable per-vendor failure ledger.
4. **E6 breaks the "mod".**
   - A lane certified on Jan 1 and never re-checked ran at 3.37% against a 2.5% target and broke it in 2 of 3 months.
   - The live controller held its target only by fast-tracking 6.4% of the quarter's PRs, and it shut on Jan 29.
   - Risk drifts within weeks, so a mod priced at renewal is stale when it is issued.

## 4. Fixable flaws
- **Outcome:** compute 30-day reverts, SZZ fix-ups and incident-linked PRs (via the PagerDuty or incident.io API) in my CI, and report review rework separately as near-misses.
- **Proof:** quote only within-org numbers. Show that the agent-in-repo record beats the repo's all-agent record by ≥0.03 AUC; today they tie (0.730 vs 0.730 at 26–50 PRs).
- **Product:** sell E6 as a GitHub check that gives certified agent × repo cells light review (one approver, no CODEOWNER), with:
  - 10% sentinel full reviews;
  - 14-day re-certification;
  - an evidence pack for our SOC 2 change-management control, which as written requires human approval of every change.
- **Attribution:** local Claude Code and Cursor commit as the developer, often with co-author trailers off. Ingest Claude Code's OpenTelemetry export, the Copilot metrics API and Cursor's admin API, and report coverage per repo. This also captures the model and effort fingerprints AIDev lacks.
- **Data:** no egress by default. Make pooling opt-in, at product × repo-class level only, and suppress cells with fewer than 10 PRs or 3 developers.
- **Price:** charge a flat fee. $0.40 per agent PR taxes the adoption I'm paid to grow.
- **Competitors:** add DX (Atlassian agreed to buy it in Sept 2025), Jellyfish ("human, AI-assisted, and agent work side by side"), Faros and Agent HQ.

## 5. Overclaims
| Quote | Correct figure |
|---|---|
| "catches **44%**… 2.2× random"; "2.2× the failures per review hour, from history customers already have" | Pooled across 4,190 repos. Within one org: 26.7–32.2% (1.3–1.6x) |
| "predicts its next PR at **0.72–0.77**"; "experience predicts frequency (0.72–0.77)" | 0.77 is merge. Failure is 0.717 pooled and 0.506 within a repo |
| "an empirical credibility curve" | The repo's all-agent record traces the same curve: 0.580/0.648/0.672, vs 0.569/0.635/0.676 for the deployment at 1–10 PRs |
| "11.4% are directly contradicted" | 11.4% of assured PRs that drew feedback; at least 5.5% of all assured PRs |
| "self-reports here route review worse than random (15% vs 20%)" | 15% is the agent's claim used naively; a model on the same claims catches 30.4%. Insured-computed outcome records were never tested, and they are the 44% signal |
| "an outcome-linked validity record… that nobody in the landscape has" | f00's bar is predicting "incidents or losses". This predicts a regex-flagged comment, on public AIDev data |
| "break factors (D3's 9–20pp configuration shifts)" | Those are false-assurance shifts on benchmark tasks. No production configuration effect is measured |
| "Experience is strong" (r=0.47) | R²≈0.22 |

## 6. What would change my mind
K1 run within orgs on fresh public PRs. Fit agent × repo records on April–June 2026. On July–November, the top 20% of each org's agent PRs must:
- hold ≥36% (1.8x) of the PRs reverted or SZZ-fixed within 30 days;
- keep the lower bound of a repo-clustered 95% CI at ≥1.4x;
- beat the repo-only record by ≥0.03 AUC.

## 7. What I'd steal
- **E6's controller:** light review for certified cells, 5–10% random sentinels, and 14-day re-certification on lagged exact binomial bounds. It goes into our merge-queue rules either way.
- **Credibility weighting** (Z = n/(n+k)) for thin cells.
- **A rule that an agent's "tests pass" never lowers review depth:** at cold start it predicts failure at 0.61, in the wrong direction.

## 8. Buyer checklist, data and price
**Would I sign today?**
- Measures post-merge losses: **no**
- Shows value within one org: **no**
- Beats my analytics tool per repo and my AI reviewer per PR (0.71–0.74): **untested**
- Runs as pinned OSS on my runners with no egress: **yes** for the Action, **no** for the pooled mod
- Clears vendor risk (SOC 2 or OSS-only, DPA, cyber/E&O certificate): **no**. An org-wide contents:read App for SZZ also means 3–6 weeks of security review, not "5 business days"
- Writes to rulesets, CODEOWNERS and the merge queue: **no**; it's a report
- Sells no rating of my org to carriers: **no**; that's the business model
- Flat or capped price with ≥5x ROI: **no** (see Price)
- Money-back pilot with a pre-registered threshold: **not offered**

**What I'd share:** monthly counts per hashed agent × repo (opened, merged, reverted, SZZ fix-ups, CI failures, review rounds), plus product-level model and effort fingerprints. They stay in my bucket by default and go to the founders under NDA for the pilot.

**What I'd refuse:**
- source, diffs, and PR, review or issue text (secrets, customer data, vulnerabilities);
- repo names and postmortems;
- anything per developer. Local agents act under developer accounts, so a 1–3-person cell is a performance review, and works-council and GDPR rules apply;
- above all, any portable rating shared with carriers or brokers.

**Price.**
- **Their list, for me:** $9,500 plus max($1,500, $0.40 × 2,000) a month. That is $27,500 in year one and $18K a year after, rising to $48K at 10,000 agent PRs a month.
- **Value:** at an assumed 0.4 reviewer-hours per agent PR and $100 an hour, those reviews cost me ~$80K a month. E6's live lane skipped 5.8% of reviews. Under our SOC 2 control I'd lighten those reviews by half rather than skip them, saving ~$28K a year: 1–1.5x the price.
- **What I'd accept:** a $5–10K study, refunded if §6's threshold fails. Then at most $25K a year, flat, for the certified-lane controller alone; that is 5–15% of my AI-reviewer bill at CodeRabbit's $24–72 per developer per month list. Not the mod, the loss run or the bureau.

```json
{
 "path": "/home/user/truth-quotient/research/ideation/round1/audits/insurer_first__buyer.md",
 "verdict": "PASS",
 "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 4, "fundability": 3},
 "fatal_flaws": [
  "It rates near-misses, not losses: every failure figure is a PR-comment regex (precision 0.59, recall 0.31); 66 of 150 confirmed defects are failing tests/CI that required checks already block; 70.0% of flagged test-period PRs merged anyway (74.1% of unflagged). Post-merge reverts, hotfixes and incidents are unmeasured; K1 hasn't run.",
  "Inside one org the value shrinks: ranking only its own PRs, the top 20% catches 32.2% of failures (1.6x) for 11 owners with >=2 agents and >=10 repos (50.7% when pooled) and 26.7% (1.3x) for owners with >=500 scored PRs. Within-repo AUC is 0.51. No owner reaches 2,000 agent PRs a month; the only four fleet-shaped owners (github, microsoft, dotnet, Azure) belong to Copilot's vendor.",
  "The bureau is what the buyer refuses: portability, pooling and '100K insureds at $150 a pull' mean a third party sells a rating of my company to carriers. No underwriter asks my risk manager about coding agents, and legal sees a discoverable per-vendor failure ledger.",
  "E6 breaks the 'mod': a Jan-1 lane that was never re-checked ran at 3.37% against a 2.5% target and broke it in 2 of 3 months. The live controller held its target only by fast-tracking 6.4% of PRs and shut on Jan 29. A mod priced at renewal is stale when issued."
 ],
 "top_fix": "Replace the review-comment label with post-merge outcomes (30-day reverts, SZZ fix-ups, incident-linked PRs) computed in the customer's CI. Report every number within one org. Sell E6's sentinel-certified light-review lane as a GitHub check with a SOC 2 change-management evidence pack, at a flat price, instead of a portable mod.",
 "mind_changer": "K1 within orgs on fresh public PRs: fit agent x repo records on Apr-Jun 2026. On Jul-Nov, the top 20% of each org's agent PRs must hold >=36% (1.8x) of PRs reverted or SZZ-fixed within 30 days, with the repo-clustered 95% CI lower bound >=1.4x, and beat the repo-only record by >=0.03 AUC. Pass that and I run a paid study.",
 "steal": "E6's controller in my own merge-queue rules (light review for certified agent x repo cells, 5-10% random sentinels, 14-day re-certification on lagged exact binomial bounds); credibility weighting Z=n/(n+k) for thin cells; and a rule that an agent's 'tests pass' never lowers review depth (it predicts failure at 0.61, backwards, at cold start).",
 "overclaims": [
  "'catches 44%... 2.2x random' and '2.2x the failures per review hour, from history customers already have': pooled across 4,190 repos; within one org 26.7-32.2% (1.3-1.6x)",
  "'predicts its next PR at 0.72-0.77' / 'experience predicts frequency (0.72-0.77)': 0.77 is merge; failure is 0.717 pooled and 0.506 within a repo",
  "'an empirical credibility curve': the repo's all-agent record traces it (0.580/0.648/0.672 vs 0.569/0.635/0.676 at 1-10 PRs)",
  "'11.4% are directly contradicted': 11.4% of assured PRs that drew feedback; at least 5.5% of all assured PRs",
  "'self-reports here route review worse than random (15% vs 20%)': 15% is the agent's claim used naively; a claims model catches 30.4%; insured-computed outcome records were never tested and are the 44% signal",
  "'an outcome-linked validity record... that nobody in the landscape has': f00's bar is predicting incidents or losses; this predicts a regex comment on public AIDev data",
  "'break factors (D3's 9-20pp configuration shifts)': false-assurance shifts on benchmark tasks; no production configuration effect measured",
  "'Experience is strong' at r=0.47: R2 is about 0.22"
 ],
 "summary": "As the named first buyer (Head of Developer Platform, 600 engineers, ~2,000 agent PRs a month): PASS. The pooled numbers reproduce (44.0%), but the loss is a pre-merge comment regex, 70% of whose PRs merge anyway. Inside one org routing is worth 1.3-1.6x, not 2.2x, and the only fleet-shaped owners in the data are Microsoft's. The paid differentiators (pooling, a portable mod, an insurer feed) are what my CISO and GC would block. DX, Faros, Jellyfish and GitHub Agent HQ already cover attribution and agent comparison. I'd accept a $5-10K zero-egress study, refunded unless post-merge within-org lift reaches 1.8x, then at most $25K a year flat for an E6-style certified-lane controller."
}
```
