# Counterfoil (open_standard): GP audit

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Numbers come from the results JSONs and from `data/cache/E/e4_features.parquet`, re-run with `triage_value.py`'s own model but ranked inside each owner. No repo file was changed. Competitor facts were checked on primary pages on 2026-12-09.*

## 1. Verdict

**PASS.** Each paid part already ships, or is in draft, at GitHub, Swarmia, Jellyfish, LinearB, Greptile, CodeRabbit, Asqav or Cursor's Agent Trace. The number that sells the Fleet Report, 2.2x review routing, comes from ranking unrelated owners against each other; inside one org it is 1.2–1.5x. No relying party pays for receipts, so I see a tuck-in, not a $1B outcome.

## 2. Scores

| | Score | Why |
|---|---|---|
| Wedge | 4 | Clear buyer and a $6–12k entry, but the report is dashboards that GitHub, Swarmia and Jellyfish ship, plus routing worth 1.2–1.5x within an org |
| Moat | 2 | No data moat (conceded). The spec would join Agent Trace, three IETF receipt drafts, Asqav and Occasio; no relying party has adopted any |
| Novelty | 3 | "Reliability is local" is real research. The product is GitHub's next changelog entry |
| Evidence | 5 | Leakage-safe and well powered, but the product claims rest on cross-owner pooling, a regex outcome and an unmeasured CI layer |
| Founder fit | 5 | Spec, Action and ledger fit two engineers at $0. Standard-setting and enterprise security review need credibility they lack |
| Fundability | 3 | Engineering intelligence has consolidated (Atlassian bought DX for ~$1B); there are no customers and no adopters |

## 3. Fatal flaws

1. **Feature, not company.**
   - GitHub's metrics API reports Copilot coding-agent PRs created and merged per repository (GA July 17, 2026). It has counted Claude and Codex sessions since August 7 (`totals_by_3rd_party_agent`). Adding their outcomes is one release.
   - Swarmia's cloud-agents view gives merge rates for Copilot, Claude Code, Codex and Devin.
   - Greptile publishes revert rates by agent every month.
   - LinearB's Agentic Studio (November 2026) routes agent work and plans merge governance.
   - §4 leaves all of these out, lists Jellyfish, LinearB and Faros as "not reviewed", and names Arena as the biggest threat.
2. **Receipts sign the uninformative layer.**
   - CI evidence is what the founders' own data calls weak. Execution receipts score 0.58 (D1) and 0.53 (D7), and 77.0% of confidently reported failures had green tests.
   - Agents' own logs contradict only 2.4% of "tests pass" claims.
   - The informative layer, outcomes, is already stored in GitHub.
   - MSCI's SOX precedent was an attestation from AIUC, the incumbent certifier. It argues for AIUC's channel, not for a new spec.
3. **No $1B path.**
   - The $1B comparable for measuring AI in engineering is DX, and Atlassian owns it.
   - Spec stewards such as AICPA and FIRST earn little. Compliance tooling earns only under a mandate, and no insurer has asked for one (f00).
   - The likely exit is an acqui-hire by AIUC, Jellyfish or GitHub.

## 4. Fixable flaws

- **Routing is measured across orgs.** Fix: make K1 a within-owner test scored on blind labels, requiring at least 1.5x at the top 20% of each partner's backfill.
- **The outcome is a regex** (precision 0.59, recall 0.31). Fix: blind-label 300 PRs per partner, and add 30-day reverts from commit history.
- **Workflow confound.** 75.8% of Copilot's failure-flagged PRs contain a failure comment addressed to @copilot, against 4.2% for Claude Code, so failure counts partly reflect where each agent's iteration loop runs. The fleet result survives without Copilot (0.62, 312 repos). Fix: count only feedback that arrives after "ready for review".
- **The CI layer is unmeasured.** AIDev has no check-run data. Fix: fetch check runs for 5,000 assured PRs and report how often CI was red at the claimed commit.
- **The ledger misses the buyer.** Only 6 AIDev owners run two or more agent products across 50 or more repos. Fix: use the paper for reach.

## 5. Overclaims

- **"11.4% of such PRs draw feedback that directly contradicts the claim."** 11.4% is the share among assured PRs that drew feedback. Across all assured PRs the floor is 5.5%.
- **"+1.8pp, or 22.6% vs 14.2%".** These are two different measures. +1.8pp is the repo fixed-effects effect (n=145,323, regex outcome on a 10.3% base). 22.6% vs 14.2% is a raw gap of +8.4pp between 150 and 179 blind-labeled PRs.
- **"review routing by track record (2.2x random)" and "catches 44% of failures".** The ranking pools 3,071 owners, and the 44% counts regex-flagged comments. Re-running the same model with ranking inside each owner gives:

| Ranking scope | Top-20% capture | Lift |
|---|---|---|
| Pooled (the claim) | 44.0% | 2.2x |
| Within owner, 514 owners with ≥2 deployments | 23.7% [20.9, 25.9] | 1.19x |
| Within owner, 36 owners with ≥2 agent products and ≥5 repos | 30.4% [27.9, 33.0] | 1.52x |
| Within repo | 18–22% | about 1x |

  42% of those 36 owners fall below the 1.5x kill line on their own. The pooled figure is driven by concentration: the top 1% of deployments hold 33% of test failures.
- **"A deployment's own record predicts its next PRs at 0.72–0.77".** This separates deployments from each other. Within a repo the AUC is 0.50 for merges and 0.51 for failures.
- **"Claims add nothing to records".** This holds only for the pooled numbers. Within a repo, the record alone scores 0.506 and the record plus claims 0.577.
- **"(22% of 84)".** A weighted count, subject to the Copilot workflow confound above.

## 6. What would change my mind

A relying party with a budget. By day 90, AIUC, a carrier (Armilla, Munich Re or Coalition) or a SOX auditor signs a paid pilot of at least $25k that requires OAR receipts and does not accept GitHub's native metrics in their place. Without that, a good K1 result only proves the feature for GitHub.

## 7. What I'd steal

- **For my eval company:**
  - "Local beats global" as the pitch against leaderboards.
  - The time-to-trust curve: 0.64 after 3–5 PRs, 0.75 after more than 50.
  - The cold-start rule: review the most-assured PRs first (0.61).
- **For my RL-environment company:** merge, contradiction and revert labels per agent × repo as reward signals, and receipts as a consented way to collect traces.

## 8. Portfolio-overlap map

| Part | Doing it now | Within 12 months |
|---|---|---|
| Records per agent × repo | GitHub (Copilot only), Swarmia, Jellyfish Metrics Explorer | GitHub for Agent HQ agents; Atlassian/DX |
| Failure and revert outcomes | Greptile leaderboard (reverts per 1,000 merged PRs: Codex 1.19, Claude 1.80, Devin 3.50) | Jellyfish, LinearB, Faros |
| Review routing | LinearB Agentic Studio, Graphite (Cursor), CodeRabbit | GitHub Copilot code review |
| Claim vs evidence | Judgment Labs ("Fixes Without Evidence"), CodeRabbit pre-merge checks, ThruLine | **My eval company**: online scoring plus a GitHub connector, in one quarter |
| Signed receipts | Asqav (one in-toto receipt per merged PR), Occasio, IETF drafts | Agent Trace (Cursor, Cognition, Jules, Vercel) extended to outcomes |
| Public ledger | Greptile, PRarena, Arena (model level) | n/a |
| Relying parties | AIUC-1 (E015.4 logs) | AIUC |
| Outcome-labeled traces | **My RL-environment company**, AuraOne | n/a |

```json
{"path": "research/ideation/round1/audits/open_standard__gp.md", "verdict": "PASS", "scores": {"wedge": 4, "moat": 2, "novelty": 3, "evidence": 5, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["Feature, not company: GitHub reports per-repo Copilot agent PRs created and merged (GA Jul 2026) and has counted Claude/Codex sessions since Aug 2026; Swarmia, Jellyfish, Greptile and LinearB ship the rest", "Receipts sign the uninformative layer: execution receipts score 0.58/0.53, 77.0% of confident failures had green tests, and outcomes already live in GitHub", "No $1B path: DX (~$1B) is owned by Atlassian, spec stewards earn little, and no relying party has asked for receipts"], "top_fix": "Before building the spec, sell one paid relying-party pilot and re-run K1 within one owner on blind labels", "mind_changer": "By day 90, AIUC, a carrier or a SOX auditor signs a paid pilot of at least $25k that requires OAR receipts and rejects GitHub-native metrics as a substitute", "steal": "Local-beats-global pitch, time-to-trust curve and cold-start rule for my eval company; per agent x repo outcome labels as reward signals for my RL-environment company", "overclaims": ["11.4% is among assured PRs that drew feedback; the floor across all assured PRs is 5.5%", "+1.8pp (repo fixed effects, regex) and 22.6% vs 14.2% (raw, blind labels) are different measures", "2.2x routing pools 3,071 owners; within one owner it is 1.19x (multi-deployment owners) to 1.52x (fleet-like owners)", "Record AUC 0.72-0.77 separates deployments; within a repo it is 0.50/0.51", "Claims add nothing only pooled; within a repo, record 0.506 vs record plus claims 0.577", "Copilot 22% of 84 is confounded: 75.8% of its failure-flagged PRs address @copilot, against 4.2% for Claude Code"], "summary": "Rigorous research, but every product part is shipped or drafted by GitHub, Swarmia, Greptile, LinearB, Asqav or Agent Trace, routing within one org is 1.2-1.5x rather than 2.2x, and no relying party pays for receipts."}
```
