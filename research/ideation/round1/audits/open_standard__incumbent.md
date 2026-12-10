# Incumbent audit: Counterfoil (`open_standard.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Incumbent lens, 2026-12-09. Study E recomputed read-only from `data/cache/E/e4_features.parquet` with the repo's models. Web search was exhausted, so competitor facts come from direct fetches of vendor pages.*

## 1. Verdict
**PASS.** In the founders' own data, the record being sold is repo history that GitHub, Jellyfish, Faros and LinearB already hold. The only parts incumbents can't credibly ship, independent random audits and liability, have no paying relying party.

## 2. Scores
- **Wedge 3.** Clear buyer, but inside one org the record routes at 1.16x (742 owners), while the PR text alone gives 1.55x.
- **Moat 2.** No data moat (conceded). The spec competes with GitHub attestations, SLSA's source track and Cursor's Agent Trace (ten partners).
- **Novelty 3.** The research is new. Most of the product has already shipped.
- **Evidence 4.** The analysis is leakage-safe, but buyer numbers pool 3,071 owners, labels come from a regex (precision 0.59, recall 0.31), and the CI layer is unmeasured.
- **Founder fit 5.** The build costs $0. A standard needs standing.
- **Fundability 2.** No customers, and the collapse below takes an afternoon to reproduce.

## 3. Fatal flaws
1. **The agent dimension adds nothing.** I reran E3 and E5 with records that ignore which agent wrote the PR:

| Record | E3 top-20% capture | E5 20% lane failure rate |
|---|---|---|
| Agent × repo (pitched) | 44.0% | 4.18% |
| Repo, any agent | 44.1% | 4.20% |
| Owner, any agent or repo | 43.8% | 4.43% |

   Time-to-trust is the repo's too: 0.648 for the repo's record at 3–5 PRs vs 0.635 for the agent's. Only E4B is agent-specific, and 80% of its 889,610 pairs come from one repo, openclaw/openclaw.
2. **GitHub owns every layer receipts need.**
   - **Data:** daily per-repo PR reports with coding-agent breakdowns; Claude and Codex sessions since Aug 7, 2026.
   - **Trust root:** `actions/attest` takes custom predicates, and private repos sign on GitHub's own Sigstore instance.
   - **Venue:** under SLSA v1.2, the source-control system "MUST generate" verification summaries.
   - **Distribution:** Repository insights are visible to anyone with read access. GitHub's usage policy bars using its data for "sending unsolicited emails to users", which rules out cold-emailing K2's 200 maintainers.
3. **Neutrality isn't scarce, and receipts sign the weak layer.**
   - Jellyfish sells a "vendor-neutral measurement model" across agents.
   - 32 of the 37 Copilot contradictions in the blind sample come from threads where humans address @copilot.
   - Execution receipts score 0.58 (D1). 44.6% of done, tests-pass, green runs fail the hidden tests: 28.5% even with a fix-derived spec.
   - MSCI's precedent was an AIUC attestation, not a receipt.

## 4. Fixable flaws
- **Baseline.** Make the repo record the baseline in E3, E5 and E4C. Keep "which agent in which repo" only if the agent record adds ≥0.03 within-org AUC on repo-weighted pairs (today 0.546; 0.613 [0.537, 0.661] without openclaw).
- **Label.** Drop comments addressed to the agent.
- **Price.** The live lane (E6, τ=2.5%) skips 5.8 reviews per 100 PRs, so at $2 per PR each skipped review must be worth $34. Charge per certified period.
- **Targets.** Only 26 owners run ≥2 agents across ≥20 repos. Four of the six with ≥50 repos are Microsoft orgs. Use opt-in issues, not email.
- **Format.** Ship OAR as an `actions/attest` predicate and an Agent Trace extension. Fetch check runs before claiming a CI layer.

## 5. Overclaims
- "11.4% of such PRs draw feedback that directly contradicts the claim" → 11.4% of assured PRs that drew feedback; at least 5.5% of all assured PRs.
- "+1.8pp, or 22.6% vs 14.2%" → two measures: a fixed-effects regex estimate, and a raw +8.4pp gap (n=150/179).
- "44% of failures, 2.2x random" → pooled. 1.16x within one owner; a repo-only record gets 44.1%.
- "picks the riskier one at 0.63" → pair-weighted, with 80% of pairs from one repo; 0.546 repo-weighted.
- "reaches 0.64 after 3–5 PRs" → the repo's record: 0.648.
- "Overclaiming is a stable trait of the deployment" → D2 measured 25 benchmark systems; in production, early assurance tracks later failure at only r=+0.12.
- "Claims add nothing to records" → within a repo they lift the AUC from 0.506 to 0.577.
- "CI contradicted ... (E2)" → E2 has no CI data; D's logs contradict 2.4%.
- "(22% of 84)" → mostly @copilot iteration (32 of 37).

## 6. Mind-changer
By day 90, an insurer, AIUC or a Big Four IT-audit practice pays at least $25k for a pilot. The pilot must require an independently randomized fast-lane certificate as a condition of cover or as a SOX change control, and must refuse native GitHub or Jellyfish metrics in its place.

## 7. Steal
E6's fast lane: it re-certifies every 14 days against random sentinel audits and closes itself when the evidence weakens. I'd ship it as an Agent Merge ruleset. Also at cold start, review the most-assured PRs first (0.61).

## 8. Copy plans

| Incumbent | Copy in 6–12 months | Trivial for them | Hard for them | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Per-agent outcomes in repo reports; Agent Merge gated on the repo record; an attestation predicate | Data, identity, signing, default-on | Agent HQ bills all agents through Copilot, so autonomy pays GitHub; won't warrant outcomes; no GitLab | Consume GitHub data; sell liability |
| Lab coding-agent / RL team | Claude Code already counts merged "PRs with Claude Code"; add reverts; tune harness and effort, which move false assurance 11–17pp (D3) | Harness, telemetry | Views across agent vendors; buyers distrust self-grading | Own multi-agent comparisons; sell no labels |
| CodeRabbit / Greptile / Graphite / Qodo | Review depth by record; a "tests pass" vs red-check rule in pre-merge checks, which already block merges | They read PR text, the signal that works in-org | "Review less" cuts usage; can't certify their own escapes; Graphite is joining Cursor | Audit their AI-approved PRs |
| Faros / LinearB / Jellyfish / DX | The Fleet Report as a tab; gitStream already labels agent PRs and auto-approves trivial ones | Buyer, connectors, backfill | Certification under drift; DX belongs to Atlassian, which sells an agent | OEM the controller |
| Braintrust / Arize / Judgment | "Fixes Without Evidence" judges; Arize, which Dynatrace agreed to buy (Aug 2026), linking traces to incidents | Judges, trace ingest | No SDLC seat; the trace adds +0.035, n.s. (D5) | Never pitch evals |

**Best defense: own the randomization and the liability, not the record.** Draw the sentinel audits so that no vendor or platform picks what gets checked. Compute the bound on GitHub's own data. Sign a per-repo autonomy certificate that one insurer accepts. Incumbents can copy the math in a quarter. They can't copy the independence.

```json
{"path": "research/ideation/round1/audits/open_standard__incumbent.md", "verdict": "PASS",
 "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 5, "fundability": 2},
 "fatal_flaws": ["Repo-only records match the pitched agent x repo record (E3 44.1% vs 44.0%; E5 lane 4.20% vs 4.18%); 80% of fleet pairs come from one repo", "GitHub owns the data, the signing root, the SLSA venue and distribution, and its usage policy bars K2's email outreach", "Neutrality isn't scarce (Jellyfish); the Copilot claim is @copilot iteration; receipts sign weak CI evidence (0.58; 44.6% green-but-wrong)"],
 "top_fix": "Use the repo-only record as the baseline; keep the agent unit only if it adds >=0.03 within-org AUC",
 "mind_changer": "A paid pilot of >=$25k by day 90 from an insurer, AIUC or a Big Four IT-audit practice that requires a randomized fast-lane certificate and refuses native metrics",
 "steal": "E6's self-closing, sentinel-certified fast lane as an Agent Merge ruleset; review the most-assured PRs first at cold start",
 "overclaims": ["11.4% is among assured PRs with feedback; 5.5% overall", "+1.8pp and 22.6% vs 14.2% are different measures", "2.2x is pooled; 1.16x within owner", "0.63 is pair-weighted; 0.546 repo-weighted", "0.64 is the repo's record", "D2 measured benchmark systems", "Claims add signal within a repo", "E2 has no CI data", "Copilot 22% is @copilot iteration"],
 "summary": "The sold record is repo history incumbents already hold; only randomized audits with liability resist copying, and nobody pays for them yet."}
```
