# Buyer audit: Afterproof (`outcome_verification.md`), as its named first buyer

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*The memo's first buyer is a VP of Support Operations, so I play one at a US consumer-subscription company:*
- *~150k Fin outcomes a month (~$1.78M a year);*
- *Fin on Salesforce Service Cloud, with phone on a separate platform;*
- *Fin renewal due in Q3 2027.*

*Vendor pages fetched 2026-12-09; web search was unavailable, so unfetched claims are marked unverified. As the default developer-platform head I'd pass: no coding agent I run bills per merged PR.*

## 1. Verdict
**PASS.** I'd run the free guaranteed audit but not sign continuous verification in Q1 2027: Intercom's standard terms make fees non-refundable with no billing audit right, Salesforce (my helpdesk vendor) is buying Fin, and the leakage my CFO asks about on executed actions isn't what "held" measures.

## 2. Scores
- **Wedge 5.** It targets a real gap: Fin bills from chat while re-contacts land on phone. But my sponsor is the VP who chose Fin, recovery needs vendor goodwill, and only 3 of 14 customers that disclose monthly Fin resolutions clear 50k (Anthropic >560k, Kalshi 80k+, Omie up to 67k).
- **Moat 2.**
  - The proposal's own data says records rebuild in weeks.
  - A controlling count needs the seller's signature.
  - Vendor norms collide with Intercom §2.7(f), which bars customers from publicly disseminating "information regarding the performance of the Services".
- **Novelty 3.** Zendesk already bills only after an LLM check and a window of up to 72 hours. Intercom's CX Score LLM-grades conversations, and Salesforce will own both Fin and Service Cloud.
- **Evidence 3.**
  - Coding numbers are mostly cited correctly.
  - Study F (interim) cuts against the transfer to customer service: closing claims carry signal (0.647), and phantom actions are 0 of 4,197 in the established domains.
  - Nothing in the evidence measures a billed outcome.
- **Founder fit 4.** They can build the scorer, but not afford the security packet, insurance or CX credibility.
- **Fundability 3.** CX AI gets meetings (Sierra "$400M+" ARR; Fin selling for ~$3.6B), but with no CX data or customer this is pre-seed.

## 3. Fatal flaws
1. **The count can't change my invoice, and the seller is consolidating.**
   - Fin deducts a charge only when the same conversation is reopened, and procedure handoffs are billable.
   - Intercom's standard terms say "all fees are non-refundable" and grant no audit right. §14 makes "performance information relating to any Service" Intercom-confidential. Evidence packs therefore win only goodwill, and K3 will likely fire.
   - IAB §XIII made a third-party count controlling only for an ad server the publisher had approved in writing and that was IAB/AAAA-certified. Otherwise the publisher's count controlled.
   - The memo omits Salesforce's June 15, 2026 agreement to buy Fin (formerly Intercom).
2. **There is no evidence on the quantity being sold, and the planned test can't produce any.**
   - My computation: applying Fin's rule (customer ends the chat, no transfer) to Study F's cache, 78.5% of three-domain conversations would bill and 15.3% of those failed (banking: 78.2%, 70.4%).
   - That "passes" criterion 2 on benchmark difficulty alone. The τ² customer ended 99.8% of three-domain chats itself and "never checks its account the next day", so the cross-channel re-contacts being sold don't exist in this data.
   - The reader arm never ran: Study F made no LLM calls.

## 4. Fixable flaws
- **"No security review beyond a DPA" is false.** Helpdesk, refund, dispute and subscription records are production data. *Fix:* an open-source dbt package my team runs (no egress, salted IDs, no transcripts) under a services SOW, plus cyber/E&O cover before the first audit.
- **"Held" certifies the costliest failure.**
  - Study F's dominant failure is a wrong action that the agent reports accurately: 35% of three-domain failures and 55% in banking. Examples include the wrong tablet returned and a $456 upgrade-cancel-rebook workaround.
  - Under the action test, a customer-favourable wrong refund counts as "held".
  - *Fix:* reconcile executed refunds, credits and cancellations against policy and the ledger, and report over-granted dollars.
- **The human baseline is selection-biased:** Fin gets the easy intents. *Fix:* hold out a random 5% of each top intent for humans, for 30 days.
- **The day-10 readout isn't realistic.** Cross-channel identity linking takes 3–6 weeks. *Fix:* qualify prospects on having a unified customer ID, and promise day 30.
- **The TAM is inflated.** Agentforce ($2 per conversation) isn't outcome-billed. *Fix:* count per-resolution spend only.
- **A citation is stale.** D8 has finished: 40% vs 29%, exact p=0.008.

## 5. Overclaims
- **"The agent's word is at chance (0.50)", said of CX vendors.** That figure is from coding (D1). Study F (interim) gives 0.647 [0.617, 0.677]; 0.708 on write tasks; 0.548 in banking.
- **"A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures".** That comes from 200 coding cases (D5). No CX reader number exists.
- **"Blind labels: 22.6% vs 14.2%. 11.4% directly contradicted".** Both cover only PRs that drew feedback (n=400); 11.4% is at least 5.5% of all assured PRs.
- **"higher effort raised capability 9.5pp and false assurance 14.8pp at once".** One of two contrasts: for GPT-5.5, medium to xhigh gave +3.8pp resolve and −11.6pp false assurance.
- **"Sierra ('over $400M in ARR,' Nov 2026)".** The post is dated Oct 30, and the "endless debate" quote isn't in it (unverified).

## 6. What would change my mind
My 90-day audit, against a randomized 5% holdout, finds unheld plus over-granted outcomes ≥5% of billed (~$89k a year at my volume), at ≥90% precision on my QA team's 100-flag blind check, and within 60 days Fin/Salesforce grants a credit or accepts a clause voiding any resolution followed by a re-contact on any channel within 7 days.

## 7. What I'd steal
- **The any-channel 7-day void clause.** It goes into my Q3 redline regardless.
- **The "held" table**, as my true-resolution KPI.
- **The blind-check guarantee.**
- **IAB §XIII(d)-style reconciliation:** a gap over 10% triggers a make-good.

## 8. Would I sign?

| Requirement | Met? |
|---|---|
| Runs in my warehouse, no egress | Yes |
| Security packet (SOC 2 or bridge letter, pen test, insurance) | No |
| Legal clears §2.7/§14, and my data stays out of published norms | No: the plan publishes v0 norms |
| Randomized counterfactual | No |
| Action-leakage check | No |
| Renewal due within two quarters | Yes |
| Success-gated fee under my $25k authority | Yes |

**I'd share, inside my warehouse only:**
- salted customer hashes;
- channels and timestamps;
- Fin resolution type and topic;
- escalation, CSAT and re-contact events;
- refund, credit and cancellation events, with amount bands and reversal or chargeback flags;
- subscription status at 30 and 60 days.

**I'd refuse:**
- transcripts or recordings leaving my environment;
- names, emails and phones;
- card data and dispute narratives;
- my Fin order form and pricing;
- any feed into cross-customer norms.

**Price I'd accept:**
- $0 for a one-queue pilot.
- $15k for the full audit, payable only if it clears 5% at ≥90% precision.
- A flat $2k a month (~$24k a year) for continuous verification, capped and cancellable at renewal.
- Up to ~$45k a year only if it adds action-leakage reconciliation across all my AI vendors.
- Never 2% of spend, uncapped.

```json
{
 "path": "research/ideation/round1/audits/outcome_verification__buyer.md",
 "verdict": "PASS",
 "scores": {
  "wedge": 5,
  "moat": 2,
  "novelty": 3,
  "evidence": 3,
  "founder_fit": 4,
  "fundability": 3
 },
 "fatal_flaws": [
  "The count can't change the invoice, and the seller is consolidating. Fin deducts a charge only when the resolved conversation is reopened, and procedure handoffs are billable. Intercom's standard terms say 'all fees are non-refundable', grant no billing audit right, make 'performance information relating to any Service' confidential (§14) and bar customers from publicly disseminating it (§2.7(f)). Evidence packs therefore win only goodwill (K3 likely fires), and published vendor norms are off-limits. IAB v3.0 §XIII made a third-party count controlling only for a publisher-approved, IAB/AAAA-certified ad server. The memo omits Salesforce's June 15, 2026 agreement to buy Fin (formerly Intercom, ~$3.6B).",
  "There is no evidence on the quantity sold, and the planned tau2 test can't produce any. My computation applies Fin's rule (customer ends the chat, no transfer) to Study F's cache: 78.5% of three-domain conversations would bill and 15.3% of those failed (banking: 78.2% and 70.4%). Criterion 2 therefore 'passes' on benchmark difficulty alone. The simulated customer ends 99.8% of three-domain chats itself and never re-contacts, so cross-channel re-contacts don't exist in the data. The reader arm never ran (Study F made no LLM calls)."
 ],
 "top_fix": "Sell a reconciliation of what the AI agent did and billed against the buyer's ledger and policy. Ship it as an open-source warehouse package the buyer runs (no egress, salted IDs, no transcripts). It should report over-granted dollars on executed refunds, credits and cancellations, plus re-contacts on any channel within 7 days, measured against a randomized 5% human holdout per top intent. Sell it at a flat fee to Support Ops and FP&A. Drop published vendor norms and the controlling-count plan until a vendor signs.",
 "mind_changer": "My own 90-day export, run against a randomized 5% human holdout, has to meet two bars. First, unheld plus over-granted outcomes come to at least 5% of billed outcomes (~$89k a year at 150k Fin outcomes a month), at >=90% precision on my QA team's 100-flag blind check. Second, within 60 days Fin/Salesforce grants a credit or accepts a clause voiding any resolution followed by a re-contact on any channel within 7 days. If both hold, I sign continuous verification.",
 "steal": "A clause that voids a billed resolution when the customer re-contacts on any channel within 7 days; it goes into my Q3 renewal redline regardless. The 'held' table as my internal true-resolution KPI. A guaranteed audit gated by my own QA team's 100-flag blind check. IAB §XIII(d)-style reconciliation: a gap over 10% triggers reconciliation, then a make-good.",
 "overclaims": [
  "'The agent's word is at chance (0.50)', offered for CX vendors: that is coding (D1). Study F (interim) gives within-task AUC 0.647 [0.617, 0.677] in airline/retail/telecom, 0.708 on write tasks and 0.548 in banking. Fin and Zendesk don't bill on the agent's word anyway.",
  "'A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71-0.74)': that is 200 coding cases (D5). Study F made no LLM calls, so no CX reader number exists; Zendesk's check also runs after a window of up to 72 hours.",
  "'Blind labels: 22.6% vs 14.2%. 11.4% directly contradicted': both are conditional on PRs that drew human feedback (blind n=400). The 11.4% is at least 5.5% of all assured PRs.",
  "'higher effort raised capability 9.5pp and false assurance 14.8pp at once (D3)': that is one of two effort contrasts. For GPT-5.5, xhigh vs medium gave +3.8pp resolve and -11.6pp false assurance.",
  "'Sierra (\"over $400M in ARR,\" Nov 2026)': Sierra's post is dated Oct 30, 2026 ('$400M+'), and the 'endless debate' quote is not in it (unverified)."
 ],
 "summary": "I role-played the named first buyer, a VP of Support Ops at a consumer-subscription company billed for ~150k Fin outcomes a month. Verdict: PASS. I'd run the free guaranteed audit but not sign continuous verification in Q1 2027. Intercom's standard terms make fees non-refundable, give no billing audit right and bar publicizing the service's performance, so evidence packs win only goodwill and vendor norms are off-limits. Salesforce agreed to buy Fin on June 15, 2026, which the memo omits. Study F (interim) shows CX closing claims carry signal (0.647) and phantom actions are rare. Applying Fin's rule to tau2 shows the planned test passes on benchmark difficulty alone, because simulated customers never re-contact. The costliest CX failure, a wrong executed action, would count as 'held'. I'd pay $15k for an audit that clears the bar and a flat ~$24k a year for continuous verification, not 2% of spend uncapped."
}
```
