# Seed audit: "Counterfoil" (open_standard lens, round 1)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*E3 and E5 re-run on `data/cache/E/e4_features.parquet` with the repo's own models, ranked inside each owner (what one buyer sees). Scratch scripts only; no repo file changed. Vendor facts checked 2026-12-09.*

## 1. Verdict

**PASS.** The 90-day payer is a VP Eng buying a $6–12k report sold on pooled numbers.
- Inside one org, routing lift falls from 2.2x to about 1.4x.
- The E5 fast lane fails at 0.85x the org's base rate (CI 0.65–1.01).
- GitHub, Swarmia and LinearB already bundle the view for $0 to about $1.50 per PR.
- The standard earns $0 and has no relying party.

## 2. Scores

| | Score | Why |
|---|---|---|
| Wedge | 3 | Clear buyer and price, but the view ships natively and is weak inside one org |
| Moat | 2 | No data moat (conceded). The spec joins AIIR, Occasio, Chainloop, an IETF draft and Agent Trace; none has a relying party |
| Novelty | 3 | "Reliability is local" is new. GitHub, Swarmia, LinearB and Greptile already ship most of the product |
| Evidence | 4 | Rigorous, but sales numbers pool 3,071 owners, outcomes come from a regex (precision 0.59, recall 0.31), and the CI layer is unmeasured |
| Founder fit | 5 | Spec, CLI and paper fit two engineers. Auditor sales and security review without SOC 2 don't |
| Fundability | 3 | No design partner or risk-bearer pilot (f06's seed bar), in a category consolidated by Atlassian's ~$1B DX deal |

## 3. Fatal flaws

1. **One buyer's data can't carry the product.**

| Policy | Pooled (as pitched) | Inside one owner |
|---|---|---|
| Review riskiest 20% (E3) | 2.2x | 1.19x across 742 multi-deployment owners. 1.41x across the 237 with ≥2 agent products and ≥5 repos; 64% of the 42 with ≥10 failures fall below K1's 1.5x |
| 20% fast lane (E5) | 4.2% vs 9.9% | 7.8% vs 9.2% (0.85x, owner-clustered CI 0.65–1.01, 300 owners); no safer than random for 37% of owners |
| Record ranking PRs | 0.72–0.77 | 0.506 (failure) and 0.4995 (merge) within a repo |

   The cells are also empty. The ten best-matching commercial orgs (Sentry, Automattic, Elastic, Grafana and others) show 8–73 labeled failures in six months. Each has only 0–2 repos where two agents both have ≥10 PRs with feedback.

2. **The category is already bundled and priced.**
   - GitHub reports coding-agent PRs created and merged per repo (GA 2026-07-17), third-party agent activity (2026-08-07), and Copilot-reviewed PRs merged without later change requests (2026-11-05).
   - Swarmia ships agent merge rates (about $45 per developer per month).
   - LinearB meters about $1.35–1.50 per PR, AI review included.
   - Greptile publishes reverts by agent.
   - At $2 per PR with a $1,500 monthly floor, Counterfoil costs more and does less.

3. **Receipts sign the weak layer.**
   - In D1, tests were green in 67.1% of failed runs.
   - Runs that said done, claimed tests pass and were green still failed the hidden tests 44.6% of the time (n=7,809; 28.5% with a precise spec).
   - Agents' logs contradict only 2.4% of "tests pass" claims, so a countersigned CI receipt is a tamper-proof coin flip.
   - The MSCI precedent was an AIUC-1 attestation, not a receipt.

## 4. Fixable flaws

- **K1 uses the pooled baseline.** Kill on each partner's blind-labeled backtest of ≥300 PRs, and expect about 1.4x.
- **Regex outcomes.** Add blind labels, 30-day reverts and incident links.
- **The distribution test reaches non-buyers.** Four of the six public ICP owners are github, microsoft, azure and dotnet, each 92–99% Copilot. Send files to engineering leaders at the 39 genuinely multi-agent owners.
- **An org-wide GitHub Action triggers security review.** Ship an open-source CLI the customer runs instead.
- **§6 counts "400 vendors at $50k"**, which is issuer-paid, the pattern §3 rejects. Drop it.
- **A public "deployment" mixes people** (27–85% of top orgs' agent PRs have three or more authors per deployment). Add the driving engineer to the unit.

## 5. Overclaims

- **"+1.8pp, or 22.6% vs 14.2% on blind labels."** These are two measures: a repo fixed-effects effect on a regex outcome (n=145,323), and a raw gap between 150 and 179 blind-labeled PRs.
- **"11.4% of such PRs draw feedback that directly contradicts the claim."** That is 11.4% of assured PRs *with feedback* (n=221), and at least 5.5% of all assured PRs.
- **"review routing by track record (2.2x random)."** Pooled; 1.19–1.59x within one owner.
- **"A deployment's own record predicts its next PRs at 0.72–0.77."** This separates deployments. Within a repo it is 0.506 for failures and 0.4995 for merges.
- **"Claims add nothing to records."** Only when pooled. Within a repo: record 0.506, record plus claims 0.577.
- **"every 'tests pass' claim CI contradicted at the claimed commit, which is the PR-level layer track records lack (E2)."** E2 has no CI data. D measures 2.4% contradicted.
- **"The local record reaches 0.64 after 3–5 PRs … 0.75 after 51 or more."** The repo's all-agent record matches it (0.648, 0.749), so the curve tracks the repo, not the agent.
- **"Overclaiming is a stable trait of the deployment."** D2's 0.92–0.94 covers benchmark configurations. In production, early assurance vs later failures gives r=+0.12.

## 6. What would change my mind

Three paid partners (≥300 engineers, ≥2 agent products) backtest on private repos with blind labels.
- In at least two, the record-ranked 20% fast lane must fail at ≤0.6x the org's base rate, with a CI excluding 1.0.
- At least two must convert to ≥$1,500 a month within 30 days.

Public data predicts 0.85x.

## 7. What I'd steal

- **Pre-computed public files** as outbound.
- **The inverted claim.** Within a repo, the claim is the only working PR-level signal, and it is inverted (0.573; 0.61 at cold start). Review the most assured PRs first.
- **D1's spec effect.** Green "done" work fails 51.6% without an interface section and 28.5% with one; this is an upper bound, since the section is fix-derived.
- **E5's autonomy limit as a credit limit.**

## 8. First offer and first 10 accounts

**Offer: an "Agent Fast-Lane Backtest", $7,500 fixed, 10 business days.**
- **Budget:** the AI coding-tools line, under card limits, so no procurement.
- **How it runs:** an open-source CLI that the customer runs over PR metadata, reviews, check runs and reverts. It reads no source code, and only the PDF leaves.
- **Deliverables:**
  - merge, failure and revert rates per agent × repo, flagged where the data is thin;
  - a held-out fast-lane policy;
  - every "tests pass" claim made on a red commit.
- **Guarantee:** no fee below 1.3x held-out lift. About half of public orgs would trigger it, so price for that.
- **Conversion:** $1,500 a month as a required GitHub check.

**First 10 accounts:**
1–5. Commercial open-source companies already in AIDev with ≥4 agent products, ≥25 repos and ≥14 labeled failures in six months: Sentry, Automattic, Elastic, Grafana Labs, Hugging Face. Their files can be computed before the first call.
6–8. AI-native scale-ups (300–1,000 engineers) running background agents on ≥50 private repos, reached via angel introductions.
9. A SOX-regulated mid-cap whose IT audit has flagged agent-authored changes. This is the receipts pilot, a 6–12-month cycle, not revenue.
10. An IT-services firm proving agent PR quality to clients (delivery-QA budget).

Excluded: GitHub/Microsoft, OpenAI, Anthropic, Google, JetBrains, Datadog and Sonar.

```json
{"path": "research/ideation/round1/audits/open_standard__seed.md", "verdict": "PASS", "scores": {"wedge": 3, "moat": 2, "novelty": 3, "evidence": 4, "founder_fit": 5, "fundability": 3}, "fatal_flaws": ["One buyer's data can't carry the product: ranked inside each owner, E3 routing is 1.19x (742 owners) to 1.41x (237 fleet-like owners), not 2.2x; the E5 20% fast lane fails at 7.8% vs 9.2% (0.85x, owner-clustered CI 0.65-1.01), not 4.2% vs 9.9%; within a repo the record scores 0.506/0.4995; the ten best-matching commercial orgs have 8-73 labeled failures in six months and 0-2 repos where two agents can be compared", "Bundled, priced category: GitHub reports per-repo coding-agent PRs created and merged (GA 2026-07-17), third-party agent activity (2026-08-07) and Copilot-reviewed PRs merged without later change requests (2026-11-05); Swarmia ships agent merge rates (~$45/dev/month); LinearB meters about $1.35-1.50 per PR including AI review; Greptile publishes reverts by agent. $2/agent PR plus a $1,500 floor is priced above the bundle", "Receipts sign the weak layer for nonexistent relying parties: tests were green in 67.1% of failed runs, 44.6% of done + tests-pass + green runs failed hidden tests (n=7,809), agents' logs contradict only 2.4% of tests-pass claims, and the spec competes with AIIR, Occasio, Chainloop, Patchwork, an IETF draft and Agent Trace, none adopted by a relying party"], "top_fix": "Drop the pooled 2.2x/4.2% pitch and the standard; sell a $7.5k fixed-fee, customer-run within-org fast-lane backtest on blind labels, and set K1 on that within-org result", "mind_changer": "Three paid design partners (>=300 engineers, >=2 agent products) backtest on private repos with blind labels: in at least 2 of 3 the record-ranked 20% fast lane fails at <=0.6x the org's own base rate with a CI excluding 1.0, and at least 2 of 3 convert to >=$1,500/month within 30 days of the readout", "steal": "Pre-computed public files as outbound to commercial-OSS engineering leaders; within a repo the agent's claim is the only working PR-level signal and it is inverted (0.573; 0.61 at cold start); D1's spec effect (51.6% vs 28.5% green-but-wrong); E5's autonomy-limit-as-credit-limit framing priced on within-org numbers", "overclaims": ["'+1.8pp, or 22.6% vs 14.2%' conflates the repo fixed-effects effect on a regex outcome (n=145,323) with a raw 8.4pp gap between 150 and 179 blind-labeled PRs", "'11.4% of such PRs' is 11.4% of assured PRs that drew feedback (n=221); at least 5.5% of all assured PRs", "'2.2x random' routing pools 3,071 owners; within one owner it is 1.19-1.59x (per-owner median 1.39x)", "'predicts its next PRs at 0.72-0.77' separates deployments; within a repo 0.506 (failure) / 0.4995 (merge)", "'Claims add nothing to records' holds only pooled; within a repo record 0.506, record + claims 0.577, claims alone 0.573", "'every tests pass claim CI contradicted ... (E2)': E2 has no CI data; D finds 2.4% contradicted", "'0.64 after 3-5 PRs ... 0.75 after 51': the repo's all-agent record matches it (0.648, 0.749), so the curve tracks the repo", "'Overclaiming is a stable trait of the deployment': D2's 0.92-0.94 is benchmark configurations; in production early assurance vs later failure r=+0.12"], "summary": "Strong research, wrong unit of sale: the Fleet Report's numbers are pooled across 3,071 owners and shrink inside one org to about 1.4x routing and a fast lane at 0.85x the base rate, GitHub, Swarmia and LinearB already bundle per-agent outcome views at $0-1.50 per PR, and the receipts standard earns nothing and certifies CI evidence that D1 shows is green in 67% of failures."}
```
