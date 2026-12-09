# Seed audit: "Afterproof" (outcome verification, round 1)

*Checked against `RESULTS.md`, Study F's **interim** results files and vendor pages fetched 2026-12-09.*

## 1. Verdict
**MAYBE, with conditions.** "Audit the AI agent's invoice" is the most buyer-legible trust pitch I've seen this year, but as written nobody pays in 90 days. Unheld outcomes aren't recoverable under Fin's terms, the champion owns the KPI being audited, and Study F (interim) weakens the transfer from coding. Fund after two paid audits find money.

## 2. Scores
- **Wedge 5.** Crisp offer, but only 3 of the 13 volumes on Fin's customer page clear the 50k-a-month floor. Below it, a 5% excess is under $30k a year.
- **Moat 3.** Contract position needs vendor signatures, dispute labels need vendor replies, and norms are untested. The memo admits its ledgers can be rebuilt in weeks.
- **Novelty 5.** No portfolio company referees invoices. But Fin already scores every conversation (CX Score), and Salesforce, which signed to buy Fin on 2026-06-15, will own Fin, Agentforce and Service Cloud.
- **Evidence 3.** Coding numbers are mostly cited correctly. Nothing tests customer-exit billing, and the excess unheld rate has no data point.
- **Founder fit 4.** The scorer is buildable at $0. Per-buyer identity and intent linking, Finance-owned payment data and SOC 2 requests are not.
- **Fundability 4.** CX AI gets meetings (Sierra passed $400M ARR on Oct 30). With no CX data or revenue, this is pre-seed.

## 3. Fatal flaws (as pitched)
1. **No 90-day cash mechanism.** Fin bills when the customer "exits the conversation without requesting further assistance" and removes the charge only if they return to "the same conversation." Unheld outcomes stay billable, so "credits ... within the quarter" has no clause behind it. Add "free if under 5%", and day-90 revenue is likely $0.
2. **Everything after the first report needs a clause vendors won't sign.** IAB v3.0 §XIII made the third-party count controlling only for ad servers certified to IAB/AAAA guidelines, and agencies won that term together through the 4A's. CX has no certifier and no buyer bloc, and its vendors are consolidating. And the template's exit is thin: DoubleVerify sold for ~2.8x revenue ($2.15B) while growing 3%.

## 4. Fixable flaws
- **Conflicted champion, wrong prospects.** Support Ops reports the resolution rate, and the vendors' case-study customers endorse it publicly. *Fix:* sell to the FP&A or procurement owner of a renewal or bake-off.
- **"Free if under 5%" contradicts "a referee paid per dispute isn't neutral."** *Fix:* charge upfront, and refund only if the buyer's blind QA finds precision under 90%.
- **Day 10 needs six or more systems.** *Fix:* v0 uses only exports a CX analyst controls (billed outcomes, tickets on every channel, CSAT), run by the buyer on the open-source scorer.
- **The held test misses CX's dominant failure.** In F, wrong writes are 35% of three-domain failures and 55% of banking ones. One agent "upgraded a basic-economy ticket to business, cancelled it for a refund". That is on record and nobody complains, so it bills as held. *Fix:* check refunds, credits and upgrades against entitlement.
- **K1 narrows the wrong way.** Claims are most informative on action tasks (within-task AUC 0.71) and least on information-only ones (0.43). *Fix:* narrow to informational resolutions.
- **The τ² test can't fail.** 99.8% of three-domain runs end with the simulated customer stopping, so nearly every run is "billable". "≥10% fail" then follows from benchmark difficulty alone (17.6%; banking 70.9%). *Fix:* run the reader test, then one real export.
- **Confounded baseline.** AI takes the easy contacts and humans get the escalations. *Fix:* use pre-deployment same-intent recontact rates, or a 5% random human holdout.
- **Inflated TAM.** Agentforce ($2 per conversation) and Decagon (per conversation by default) don't bill on outcomes. A $3M buyer means about 250k Fin resolutions a month, and only one disclosed Fin customer (>560k) is that large. *Fix:* count per-resolution spend only.

## 5. Overclaims
- "So the vendor's "resolved" is the weakest evidence available." Customer-exit billing was never tested. In F (interim), the closing claim scores within-task AUC 0.65 [0.62, 0.68] in three domains and 0.71 on action tasks; banking is 0.55.
- "The agent's word is at chance (0.50)." That 0.50 is from coding (D1). Fin bills on customer exit and Zendesk on an LLM read; neither was tested.
- "A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures." D5 read code patches (28–30% of failures passed). No CX reader was run, as the memo's own table admits.
- "11.4% directly contradicted." That holds only among assured PRs that drew feedback; across all assured PRs it is at least 5.5%. The 22.6% vs 14.2% comparison is also conditional on feedback.
- "Study F … results pending." Interim results are in:
  - The three-domain AUC (0.647) sits on the ≤0.65 pass line, and action tasks (0.71) fail it.
  - Confirmed phantom actions: 0 of 26 flags in three domains; 0.18% of banking conversations, all from Gemini 2.5 Pro and Grok models.
  - In 9 of 10 audited false "done"s, the claim describes what the agent did. Half of those failures are simulator or gold-label errors.
- "Each new brand, region or queue is a new deployment to meter, because failure risk is learned locally (E4)." E4 studied agents in code repositories; locality in CX is untested.

## 6. What would change my mind
By day 120, two audits paid and not refunded, at buyers spending at least $300k a year per resolution. Each must find at least 5% of billed resolutions unheld, net of a pre-deployment baseline, at 90% or better blind precision. On top of that, one vendor must issue a credit or a written definition change within 60 days.

## 7. What I'd steal
- **The IAB v3.0 §XIII clause** (checked): a certified count controls invoices, and a gap over 10% triggers reconciliation, then a make-good or a 10% upward adjustment. It is a template for any outcome-priced agent contract, coding included.
- **The held table**, as a ledger schema.
- **The 100-flag blind check.**

## 8. First offer and first 10 accounts
- **Budget:** CX tooling or QA, justified by the renewal.
- **Sales cycle:** 4–8 weeks, plus 2–6 weeks for exports. A security review adds a quarter.
- **Data:** possible at $0 only if the buyer runs the scorer on exports the CX team owns. Refund and chargeback data owned by Finance won't arrive within 90 days.

**Offer:** "Renewal Resolution Audit: $15,000 upfront, refunded if your QA team's blind check of 100 flags finds precision under 90%. One vendor, the last 90 days, from exports your CX analyst pulls. You run our open-source scorer, and only the report leaves. On day 10 you get held rate by intent, excess dollars net of your pre-AI baseline, five intents to fix, and a renewal redline from 4A's/IAB §XIII. Re-audits are $7,500 a quarter."

**First 10, by type:**
- 3 logged-in subscription apps paying ≥$300k a year in Fin or Zendesk resolution fees, renewing within two quarters, and not vendor case studies
- 2 Sierra or Decagon per-outcome customers (travel, retail), via procurement at renewal
- 1 buyer in the middle of a bake-off
- 1 multi-channel Zendesk AI customer paying overages (Zendesk counts each channel separately)
- 1 outsourcing (BPO) client with an outcome-priced contract, via its vendor-management office
- 1 high-volume fintech, started now as a Q2 logo (expect a SOC 2 request)
- 1 sourcing advisor on outcome-based CX deals, as a reseller

*Sources:* [Fin resolutions](https://www.intercom.com/help/en/articles/8205718-fin-resolutions) · [Zendesk resolutions](https://support.zendesk.com/hc/en-us/articles/5352026794010-About-automated-resolutions-for-AI-agents) · [Fin customers](https://fin.ai/_md/customers.md) · [CX Score](https://www.intercom.com/help/en/articles/10495092) · [Salesforce–Fin](https://investor.salesforce.com/news/news-details/2026/Salesforce-Signs-Definitive-Agreement-to-Acquire-Fin/) · [Sierra](https://sierra.ai/blog/our-customers-ambition-is-accelerating-our-growth) · [IAB v3.0](https://www.iab.com/wp-content/uploads/2015/06/IAB_4As-tsandcs-FINAL.pdf) · [Nielsen–DV](https://www.sec.gov/Archives/edgar/data/0001819928/000110465926092121/tm2621904d1_ex99-1.htm)

```json
{
  "path": "/home/user/truth-quotient/research/ideation/round1/audits/outcome_verification__seed.md",
  "verdict": "MAYBE",
  "scores": {"wedge": 5, "moat": 3, "novelty": 5, "evidence": 3, "founder_fit": 4, "fundability": 4},
  "fatal_flaws": [
    "No 90-day cash mechanism: Fin deducts an assumed resolution only when the customer returns to the same conversation, so 'unheld' outcomes stay billable. With 'free if under 5%' and a champion who owns the resolution KPI, day-90 revenue is likely $0.",
    "Continuous verification and the moat need a controlling-count clause vendors won't sign. The IAB v3.0 precedent rested on certified ad servers and agencies bargaining through the 4A's. CX has neither, its vendors are consolidating (Salesforce is buying Fin), and DoubleVerify's exit was about 2.8x revenue."
  ],
  "top_fix": "Sell a renewal-timed audit to the FP&A or procurement owner: $15k upfront, refunded only if the buyer's blind QA finds under 90% precision. Build it from exports the CX analyst controls, have the buyer run the open-source scorer, and add entitlement checks on refunds, credits and upgrades.",
  "mind_changer": "By day 120, two audits paid and not refunded at buyers with at least $300k a year of per-resolution spend. Each must find at least 5% of billed resolutions unheld, net of a pre-deployment baseline, at 90% or better blind precision. One vendor must also issue a credit or written definition change within 60 days.",
  "steal": "The IAB v3.0 section XIII Controlling Measurement clause (a certified count controls invoices; a gap over 10% triggers reconciliation, then a make-good or a 10% upward adjustment) as a template for any outcome-priced agent contract. Also the 'held' table as a ledger schema, and the buyer's 100-flag blind check as the precision gate.",
  "overclaims": [
    "'So the vendor's \"resolved\" is the weakest evidence available': customer-exit billing was never tested. Study F (interim) gives the closing claim a within-task AUC of 0.65 [0.62, 0.68] in airline/retail/telecom and 0.71 on action tasks; banking is 0.55.",
    "'The agent's word is at chance (0.50)': that is coding (D1). Fin bills on customer exit and Zendesk on an LLM read; neither was tested.",
    "'A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures': D5 read code patches (28-30% of failures passed). No CX reader was run.",
    "'11.4% directly contradicted': that holds only among assured PRs that drew feedback; across all assured PRs it is at least 5.5%. 22.6% vs 14.2% is also conditional on feedback.",
    "'Study F ... results pending': the interim three-domain claim AUC (0.647) sits on the 0.65 pass line, and action tasks (0.71) fail it. Confirmed phantom actions are 0 of 26 flags in three domains and 0.18% of banking conversations. 9 of 10 audited false 'done's describe what the agent actually did.",
    "'Each new brand, region or queue is a new deployment to meter, because failure risk is learned locally (E4)': E4 measured agents in code repositories; locality in CX is untested."
  ],
  "summary": "Afterproof is a buyer-side audit of per-outcome AI customer-service invoices, modeled on ad verification. The budget is real and the pitch legible, but as written nobody pays in 90 days. Unheld outcomes stay billable under Fin's terms, the champion owns the audited KPI, and 'free if under 5%' makes zero revenue likely. The evidence is coding-only. Study F (interim) shows customer-service claims carry more information than coding claims (AUC 0.65; 0.71 on action tasks) and phantom actions near zero; most failures are wrong writes the 'held' test would bill as held. Only 3 of 13 disclosed Fin volumes clear 50k a month. MAYBE: fund after two paid audits find at least 5% net unheld at 90% blind precision and one vendor concedes a credit."
}
```
