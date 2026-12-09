# Incumbent audit: Afterproof (`outcome_verification.md`)

*Incumbent lens, 2026-12-09. Repo numbers checked against the JSONs; Study F is interim. The web-search budget ran out, so vendor facts come from pages fetched directly (Intercom, Zendesk, Sierra, GitHub, Cursor, Jellyfish, LinearB, Judgment Labs). Fin-rule figures are my recount of the F cache.*

## 1. Verdict
**PASS.** None of the five incumbents needs to copy a CX invoice audit. Sellers can blunt it by editing their pricing page, and the repo's own CX data puts agent-caused billed failures near the proposal's 5% kill line. Every coding extension already belongs to an incumbent.

## 2. Scores
- **Wedge 5.** The buyer, the renewal trigger and the guaranteed $15k audit are crisp. A day-10 readout that needs billing, every channel, telephony, refunds and chargebacks from a fintech is not.
- **Moat 3.** Only contract position compounds; the proposal concedes rivals rebuild records "in weeks".
- **Novelty 6.** No listed incumbent will build a buyer-side CX invoice audit within 12 months. Vendors will tighten "billable" instead.
- **Evidence 3.** The strong evidence is from coding. The CX evidence is interim τ² simulation, and nothing measures production held rates or whether buyers act.
- **Founder fit 4.** They can build the joins. They can't yet get PII/PCI exports or a referee's credibility.
- **Fundability 4.** "DoubleVerify for agent invoices" can raise a pre-seed, but not a seed without one paid audit.

## 3. Fatal flaws
1. **The seller can neutralize it for free.** Fin already deducts a resolution when the customer returns, "even across billing periods". Zendesk ($1.50–$2.00 per automated resolution) owns the omnichannel helpdesk and QA. A tier billed only on outcomes held for 7 days on any channel turns the audit into a one-time arbitrage.
2. **The action rule certifies the dominant CX failure.** In F, wrong-but-executed writes are 35% (3-domain) and 55% (banking) of failures, with 44% / 41% false assurance. Confirmed phantom actions are 0 of 4,197 and 18 of 3,002 (0.6%). "The change is in the system of record; no chargeback or reversal within 60 days" passes a wrong refund or a wrongly cancelled order. Unlike informational outcomes, actions get no recontact test.
3. **The money may not exist.** I applied a Fin-style rule (customer ends the conversation, no transfer) to the F cache. It bills 67–71% of 3-domain conversations, and 9.0–13.4% of those fail the DB check (strict variant: telecom 1.1%, retail 13.2%, airline 21.3%). Banking reaches 68.5%, but at a 29% success rate no buyer would deploy. F's audit found only 3–5 of 10 sampled false-assurance failures were agent errors; 5 were simulator deviations or ambiguous gold. If that mix holds, agent-caused billed failures are ~3–7%, which straddles K2's 5% line before netting the human baseline. τ²-bench is also Sierra's own benchmark.

## 4. Fixable flaws
- **The K1 fallback points the wrong way.** The 3-domain claim AUC sits on K1's 0.65 line, and write tasks reach 0.71, which triggers "narrow to action outcomes". But that is where the claim is most informative and the vendor holds tool receipts. Fix: narrow to intent-mismatch outcomes, and add a recontact test to the action rule.
- **The reader claim is untested.** Fix: hand-strip artifacts from 50 billed τ² failures, then run the D5 reader on them.
- **Data scope.** Fix: limit v0 to the vendor's billable export plus helpdesk tickets with customer IDs, and measure recontact only.
- **Coding step 3 and the "outcome bureau".** Fix: drop both (see §8).
- **TAM.** The $4B under verification leans on a 2035 Gartner projection. 200 buyers at $3M each means ~$600M audited by year 2. Fix: count buyers with ≥50k outcomes a month from vendor case studies.

## 5. Overclaims
- "So the count rests on the agent's word and on an LLM reading the transcript." Fin's count rests on the customer confirming or exiting. My proxy finds 9.0–13.4% of such billable conversations failed.
- "The agent's word is at chance (0.50)" (§9, a CX argument). In CX the within-task figure is 0.65 [0.62, 0.68], 0.71 on write tasks and 0.55 in banking. 0.50 is the coding figure (D1).
- "A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures." This was measured only on coding PRs (28% / 30%, D5). No CX reader has been run.
- "11.4% directly contradicted." That is 11.4% of 221 blind-labelled assured PRs that drew feedback, and at least 5.5% of all assured PRs.
- "(40% vs 25%; p≈0.09, powered test running)". Stale: D8 is done (40% vs 29%, exact p=0.008).
- "over $400M in ARR" (Sierra). Sierra's blog says "over $150M" (Feb 2026); I could not verify $400M.

## 6. Mind-changer
One real 90-day audit at ≥100k billed outcomes a month that meets all three of these thresholds:
- agent-caused excess unheld outcomes ≥8% of billed outcomes, net of the human baseline;
- the buyer's QA confirms ≥90% of 100 flags;
- the vendor grants a credit or changes its definition within 60 days.

## 7. Steal
The held-outcome definitions plus the 4A's/IAB "controlling measurement" clause. As Zendesk or Sierra I'd bill on held resolutions, and I'd use the τ² Fin-rule replication against Fin's assumed resolutions in every bake-off.

## 8. Copy plans

| Incumbent | Copy or blunt (6–12 months) | Trivial | Hard | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Held rate per agent and repo in Copilot metrics. An Agent HQ policy auto-merges agents whose record clears a bar, with random audits (E3/E5/E6 as a setting). Dynamics 365 reports held resolutions for its own agents | PRs, Actions and reverts are native. Agent HQ brings in Anthropic, OpenAI, Google, Cognition and xAI agents | Neutrality: grading Copilot (22% contradiction vs Claude Code's 6%, E). Data: no view of Fin or Sierra invoices | Leave coding; deploy CX audits through cloud marketplaces |
| Frontier lab | Outcome guarantees in its own CX deals; the RL team buys held labels as long-horizon reward | Own-agent telemetry; simulators | Buyer systems of record; neutrality; no incentive to expose customers' invoices | Never sell dispute data as RL data |
| CodeRabbit / Greptile / Graphite / Qodo | Held rate from their own review threads (Study E's failure label), plus a risk-ranked queue. Graphite (Cursor agreed to buy it in Dec 2025) gates its merge queue | Installed on every PR | Readers top out at 0.71–0.74 and weaken on stronger agents (D8); no CX | Ignore |
| Faros / LinearB / Jellyfish / DX | Add a 30-day revert and incident window per agent. LinearB's gitStream already "merges low-risk changes and routes risky ones", and Jellyfish sells a "vendor-neutral" multi-tool comparison | Buyer-paid neutrality; git, CI and incident joins | Invoices and CX data; no CX distribution | Concede coding |
| Braintrust / Arize (Dynatrace) / Judgment | "Outcome joins": log refunds and recontacts against trace IDs. Judgment already sells refund-flow monitoring at $50–$250 a month | The join and the dashboards | Paid by the builder, so it is still the seller's count | Stay buyer-paid; publish flag precision |

**Single best defense:** get named as the controlling count before vendors define "held". Start with a Fin renewal bake-off in which Sierra or Decagon agrees to bill only on outcomes the startup certifies as held. The buyer pays, the challenger co-signs, and the clause outlives the deal.

```json
{"path": "/home/user/truth-quotient/research/ideation/round1/audits/outcome_verification__incumbent.md", "verdict": "PASS",
 "scores": {"wedge": 5, "moat": 3, "novelty": 6, "evidence": 3, "founder_fit": 4, "fundability": 4},
 "fatal_flaws": ["Vendors neutralize it with a pricing edit: Fin already deducts returns across billing periods; Zendesk owns the omnichannel data and QA", "The action rule passes wrong-but-executed writes (35-55% of F failures); it catches phantoms (0-0.6% of action claims)", "Fin-rule proxy on tau2: 9.0-13.4% of billed 3-domain conversations fail; ~3-7% agent-caused, at K2's 5% kill line"],
 "top_fix": "Add recontact and intent-match tests to the action held rule, validated on tau2 write tasks",
 "mind_changer": "One real 90-day audit at >=100k outcomes/month: agent-caused excess unheld >=8% net of human baseline, >=90% of 100 flags QA-confirmed, and a vendor credit or definition change within 60 days",
 "steal": "Held-outcome definitions plus the 4A's/IAB controlling-measurement clause; the tau2 Fin-rule replication as a bake-off weapon",
 "overclaims": ["Fin bills on customer exit, not the agent's word", "CX claim AUC is 0.65 (0.71 on writes), not 0.50", "Reader 3-in-10 is coding-only; no CX reader run", "11.4% is of 221 assured PRs with feedback; >=5.5% overall", "D8 is done: 40% vs 29%, p=0.008", "Sierra $400M ARR unverified; blog says $150M+ (Feb 2026)"],
 "summary": "Clever ad-verification framing that no listed incumbent needs to copy: sellers blunt it by redefining billable, and interim CX data puts agent-caused billed failures near the 5% kill line."}
```
