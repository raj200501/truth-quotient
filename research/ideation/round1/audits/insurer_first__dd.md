# DD audit: Afterproof (`insurer_first.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*2026-12-09. Numbers recomputed read-only from `data/cache/E/` and `data/raw/aidev/`. Armilla, DX and Faros quotes checked on their own sites.*

## 1. Verdict
**PASS.** The data support experience rating *between* insureds, which no risk-bearer is buying. The first payer gets about 1.25x within its own org, not 2.2x, on a label that measures review rework, not loss.

## 2. Scores
- **Wedge 3.** Within one org the record ranks failures at AUC 0.53, and its riskiest 20% catches 25% of failures (89 owners), not 44%. Faros already "Route[s] AI sessions to models based on private evals tested on your own work".
- **Moat 2.** Policy wordings and warranty loss data need insurers who haven't asked. The curve is built on public data. A $0 run of the memo's K3 (language, stars, forks, product) scores 0.52, under its own 0.57 bar.
- **Novelty 4.** Nobody sells agent experience mods. But DX (Atlassian agreed to buy it, Sep 2025) tracks AI code "by commit, PR, team, agent, and repo" and could ship these counts within a quarter.
- **Evidence 4.** Every number traces to JSON. The load-bearing ones are pooled across orgs, rest on one repo, or use a rework proxy.
- **Founder fit 5.** Two technical founders can build the Action and the replications at $0. MGA letters and warranty term sheets need insurance credibility they don't have.
- **Fundability 3.** No customer, a proxy loss, and Armilla's year-one review lists five underwritten lines, none of them coding.

## 3. Fatal flaws
1. **The loss variable is not a loss.**
   - It is a regex over reviewer comments: precision 0.59 and recall 0.31 against blind labels.
   - 81% of flagged PRs are flagged in conversation comments ("@copilot tests are failing"), and 44% of blind-labelled defects are CI or test failures.
   - 68% of flagged PRs merge anyway, against 73% of unflagged PRs with feedback. So it prices rework caught before merge.
   - Nothing links it to reverts or incidents: AIDev has 547 agent PRs titled "Revert", and 2 carry a machine-readable reference.
2. **The strong signal goes to a payer who doesn't exist.**
   - The pooled 0.72 AUC, 2.2x routing and 4.2% fast lane mostly separate orgs from one another.
   - Within an org the AUC is 0.53 and top-20% capture is 25% (median 22%). An org's own fast lane runs at 9.1% failures against 11.3% for the org (36 owners).
   - Insurers would want the between-org signal, but none has asked. The self-insurer who pays first gets 1.25x, which Faros and DX already sell into.

## 4. Fixable flaws
- **Insured-computed by design.** The Action runs in the customer's CI and exports counts, the self-report §9.2 says underwriters should reject. *Fix:* a read-only GitHub App run by Afterproof, with an org-wide repo manifest so repos can't be cherry-picked. Accept data custody and SOC 2.
- **Wrong rating unit.** The repo's all-agent record matches the deployment record in every history bin (0.58/0.65/0.67/0.70/0.73/0.75/0.75 vs 0.57/0.64/0.68/0.70/0.73/0.75/0.75). *Fix:* rate the repo or org, and add agent relativities only where agents share a repo.
- **Drift.** A mod frozen on 2025-10-01 falls from AUC 0.70 (month 1) to 0.63 (month 6). The worst-to-best quintile ratio falls from 12x in months 1–3 to 4.7x in months 4–6, and E6's never-rechecked lane ran 3.37% against a 2.5% target. *Fix:* monthly mods with a published decay factor; warranties only with E6-style audited re-certification.
- **Break factors measure talk.** D3's 9–20pp shifts are in false assurance; resolve rates don't move in 3 of 4 harness swaps. *Fix:* base them on effort (+9.5pp resolve) and model-version (−9.3pp) changes, measured in partners' production data.
- **Manipulable surcharge.** The cold-start "assurance surcharge" taxes text the vendor writes. *Fix:* drop it.

## 5. Overclaims
- "2.2× the failures per review hour, from history customers already have" → it is per PR, not per hour, and pooled over 4,190 repos. Within one org it is about 1.25x.
- "Only their own history answers it (0.63 vs 0.45)" → 79.7% of the 889,610 pairs come from openclaw/openclaw (926 distinct Claude Code authors), and 93.6% from ten repos. Weighting repos equally gives 0.546 vs 0.516; dropping the top ten, 0.578 vs 0.538. The 0.45 is not significant (CI 0.39–0.57).
- "experience predicts frequency (0.72–0.77)" → for failures it is 0.72 (0.77 is merges), and 0.51 within a repo.
- "self-reports here route review worse than random (15% vs 20%)" → that is agent PR text, not an insured's outcome record. A fitted claims model catches 30.4%.
- "assurance is the strongest failure signal… (AUC 0.61)" → the 0.61 includes description length. The assurance flag alone scores 0.57.
- "11.4% are directly contradicted" → that is 11.4% of assured PRs that drew feedback (n=221), at least 5.5% of all assured PRs.

## 6. Mind-changer
A within-owner K1 at $0.
- **Method:** take the commit SHAs on AIDev's 248,524 `merged` events, clone the ~1,000 busiest repos, and grep for `This reverts commit <sha>` and fix-ups within 30 days.
- **Continue if** Oct–Dec 2025 deployment failure-report rates rank Jan–Mar 2026 revert rates at within-owner Spearman ≥0.30 (lower bound ≥0.15), across ≥150 deployments in ≥30 owners.
- **Kill the insurer story if** it is ≤0.10.

## 7. Steal
- **Credibility works on this data.** The Bühlmann constant k is about 9.6 PRs with feedback, so a record gets half its weight (Z=0.51) after 10. A mod frozen at quote stayed within 1.4pp of observed rates by quintile for three months.
- **The reporting habits:** absolute frequencies per 1,000 PRs, loss runs, and kill criteria published either way.

## 8. Three weakest numbers
1. **The 0.63 vs 0.45 fleet result.** Report repo-equal-weighted and leave-top-10-out AUCs. Pre-register an April–November 2026 rerun that excludes repos with more than 50 authors per agent.
2. **44% / 2.2x and the 4.2% lane.** Rerun E3 and E5 within each owner and headline the median org (22%).
3. **"Failure" as loss.** LLM-relabel 2,000 PRs stratified by product, correct the mods for misclassification (Rogan–Gladen), then run K1.

```json
{"path": "research/ideation/round1/audits/insurer_first__dd.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 4, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["Loss variable is review rework: regex precision 0.59/recall 0.31; 68% of flagged PRs merge; no revert or incident link", "Lift is between orgs: within-org AUC 0.53, top-20% capture 25% not 44%, lane 9.1% vs 11.3%"], "top_fix": "Run K1 within owner on reverts and re-headline every lift at the median org", "mind_changer": "Within-owner Spearman >=0.30 (LB >=0.15), Oct-Dec 2025 failure rate vs Jan-Mar 2026 revert rate, >=150 deployments in >=30 owners; kill if <=0.10", "steal": "Buhlmann credibility (k~9.6, Z=0.51 at 10 PRs), absolute frequencies, loss runs", "overclaims": ["2.2x per review hour: per PR, pooled; ~1.25x within org", "0.63 vs 0.45: 79.7% of pairs from one repo; equal-weighted 0.546 vs 0.516", "0.72-0.77 frequency: 0.72 for failures, 0.51 within repo", "self-reports 15%: agent text; fitted claims 30.4%", "assurance AUC 0.61: flag alone 0.57", "11.4% contradicted: of assured PRs with feedback"], "summary": "Lifts separate orgs, the fleet result is one repo, and the loss is rework; experience rating suits insurers who aren't buying."}
```
