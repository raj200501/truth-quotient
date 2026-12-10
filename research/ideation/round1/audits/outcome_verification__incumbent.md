# Incumbent audit: Afterproof (`outcome_verification.md`)

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Incumbent lens, 2026-12-09. Repo numbers checked against the JSONs; Study F is interim. Vendor facts come from directly fetched pages; Fin-rule figures are my recount of the F cache.*

## 1. Verdict
**PASS.** None of the five incumbents needs to copy a CX invoice audit. Sellers can blunt it with a pricing-page edit, and the repo's own CX data puts agent-caused billed failures near the 5% kill line. Every coding extension already belongs to an incumbent.

## 2. Scores
- **Wedge 5.** The buyer, renewal trigger and guaranteed $15k audit are crisp. A day-10 readout needing billing, every channel, refunds and chargebacks from a fintech is not.
- **Moat 3.** Only contract position compounds; the proposal admits rivals rebuild records "in weeks".
- **Novelty 6.** No listed incumbent will build buyer-side CX invoice audits within 12 months; vendors will tighten "billable" instead.
- **Evidence 3.** Strong in coding; CX is interim τ² simulation. Nothing measures production held rates or whether buyers act.
- **Founder fit 4.** They can build the joins, but can't yet win PII/PCI exports or a referee's credibility.
- **Fundability 4.** "DoubleVerify for agent invoices" can raise a pre-seed, not a seed without a paid audit.

## 3. Fatal flaws
1. **Sellers can neutralize it for free.** Fin already deducts returns "even across billing periods". Zendesk ($1.50–$2.00 per automated resolution) owns the omnichannel helpdesk and QA. A tier that bills only outcomes held 7 days on any channel makes the audit a one-time arbitrage.
2. **The action rule certifies the dominant CX failure.** In F, wrong-but-executed writes are 35% (3-domain) and 55% (banking) of failures, with 44% / 41% false assurance. Confirmed phantoms are 0 of 4,197 and 18 of 3,002 action claims. "The change is in the system of record; no chargeback or reversal within 60 days" passes a wrong refund. Unlike informational outcomes, actions get no recontact test.
3. **The money may not exist.** A Fin-style rule (customer ends, no transfer) applied to the F cache:
   - bills 67–71% of 3-domain conversations, of which 9.0–13.4% fail the DB check (strict: telecom 1.1%, retail 13.2%, airline 21.3%);
   - banking reaches 68.5%, but at a 29% success rate no buyer would deploy;
   - F's audit found only 3–5 of 10 sampled false-assurance failures were agent errors (5 were simulator deviations or ambiguous gold);
   - so agent-caused billed failures are ~3–7%, straddling K2's 5% line before netting the human baseline.

   And τ²-bench is Sierra's own benchmark.

## 4. Fixable flaws
- **K1's fallback points the wrong way.** The 3-domain claim AUC sits on K1's 0.65 line (0.71 on write tasks), so K1 says "narrow to action outcomes": exactly where the claim is most informative and the vendor holds receipts. Fix: narrow to intent-mismatch outcomes; add a recontact test to actions.
- **Untested reader.** Fix: hand-strip artifacts from 50 billed τ² failures, then run the D5 reader on them.
- **Data scope.** Fix: v0 takes the vendor's billable export plus helpdesk tickets with customer IDs; recontact only.
- **TAM.** The $4B leans on a 2035 Gartner projection; 200 buyers at $3M means ~$600M audited by year 2. Fix: count buyers at ≥50k outcomes a month from vendor case studies.

## 5. Overclaims
- "So the count rests on the agent's word and on an LLM reading the transcript." Fin's count rests on the customer confirming or exiting; 9.0–13.4% of such billable τ² conversations failed.
- "The agent's word is at chance (0.50)" (§9, a CX argument). CX within-task AUC is 0.65 [0.62, 0.68], 0.71 on write tasks, 0.55 in banking; 0.50 is coding (D1).
- "A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures." Coding PRs only (28% / 30%, D5); no CX reader has run.
- "11.4% directly contradicted." That is of 221 blind-labelled assured PRs that drew feedback; at least 5.5% of all assured PRs.
- "over $400M in ARR" (Sierra). Sierra's blog says "over $150M" (Feb 2026); $400M is unverified.

## 6. Mind-changer
One real 90-day audit at ≥100k billed outcomes a month showing agent-caused excess unheld outcomes ≥8% (net of the human baseline), with the buyer's QA confirming ≥90% of 100 flags and a vendor credit or definition change within 60 days.

## 7. Steal
The held-outcome definitions plus the 4A's/IAB "controlling measurement" clause. As Zendesk or Sierra I'd bill on held resolutions and run the τ² Fin-rule replication against Fin in every bake-off.

## 8. Copy plans

| Incumbent | Copy or blunt (6–12 months) | Trivial | Hard | Startup must |
|---|---|---|---|---|
| GitHub / Microsoft | Per-agent, per-repo held rate in Copilot metrics; Agent HQ auto-merges agents whose record clears a bar, with random audits (E3/E5/E6 as a setting). Dynamics 365 reports held resolutions for its own agents | PRs, Actions, reverts native; Agent HQ hosts Anthropic, OpenAI, Google, Cognition, xAI agents | Grading Copilot (22% contradicted vs Claude Code's 6%, E); no view of Fin or Sierra invoices | Drop coding (step 3 and the "outcome bureau") |
| Frontier lab | Outcome guarantees in its own CX deals; RL team buys held labels as long-horizon reward | Own-agent telemetry; simulators | Buyer systems of record; neutrality; no incentive to expose customers' invoices | Never sell dispute data as RL data |
| CodeRabbit / Greptile / Graphite / Qodo | Held rate from their own review threads (Study E's failure label) plus a risk-ranked queue; Graphite (Cursor deal, Dec 2025) gates its merge queue | Already on every PR | Readers top out at 0.71–0.74, worse on stronger agents (D8); no CX | Ignore |
| Faros / LinearB / Jellyfish / DX | Add a 30-day revert/incident window per agent; gitStream already "merges low-risk changes and routes risky ones"; Jellyfish sells "vendor-neutral" multi-tool comparison | Buyer-paid neutrality; git, CI, incident joins | No invoices, CX data or CX distribution | Concede coding |
| Braintrust / Arize (Dynatrace) / Judgment | Log refunds and recontacts against trace IDs; Judgment already sells refund-flow monitoring at $50–$250/month | The join, dashboards | Paid by the builder: still the seller's count | Stay buyer-paid; publish flag precision |

**Single best defense:** be named as the controlling count before vendors define "held". Start with a Fin renewal bake-off in which Sierra or Decagon agrees to bill only on outcomes the startup certifies as held: the buyer pays, the challenger co-signs, and the clause outlives the deal.

```json
{"path": "research/ideation/round1/audits/outcome_verification__incumbent.md", "verdict": "PASS",
 "scores": {"wedge": 5, "moat": 3, "novelty": 6, "evidence": 3, "founder_fit": 4, "fundability": 4},
 "fatal_flaws": ["Vendors neutralize it with a pricing edit; Zendesk owns omnichannel data and QA", "Action rule passes wrong-but-executed writes (35-55% of F failures)", "Fin-rule proxy: 9.0-13.4% of billed tau2 3-domain fail; ~3-7% agent-caused, at K2's 5% line"],
 "top_fix": "Add recontact and intent-match tests to the action held rule; validate on tau2 write tasks",
 "mind_changer": "90-day audit at >=100k outcomes/month: agent-caused excess unheld >=8%, >=90% of 100 flags QA-confirmed, vendor credit within 60 days",
 "steal": "Held-outcome definitions plus the 4A's/IAB controlling-measurement clause",
 "overclaims": ["Fin bills on customer exit, not the agent's word", "CX claim AUC 0.65 (0.71 on writes), not 0.50", "Reader 3-in-10 is coding-only", "11.4% is of 221 assured PRs with feedback; >=5.5% overall", "Sierra $400M ARR unverified; blog says $150M+"],
 "summary": "Clever ad-verification framing that no listed incumbent needs to copy: sellers redefine billable, and interim CX data puts agent-caused billed failures near the 5% kill line."}
```
