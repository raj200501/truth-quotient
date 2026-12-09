# Seed audit: "Afterproof" (outcome verification, round 1)

*Lens: who pays within 90 days. Checked against `RESULTS.md`, Study F's **interim** `summary.json`, `validation.json` and `fa_audit.csv`, and vendor pages fetched 2026-12-09 (sources at the end).*

## 1. Verdict
**MAYBE, with conditions.** "Audit the AI agent's invoice" is the most buyer-legible trust pitch I have seen this year. As written, though, nobody pays within 90 days: unheld outcomes are not recoverable under Fin's terms, the named champion owns the KPI being audited, and the only customer-service evidence (Study F, interim) weakens the transfer from coding. Fund only after two paid audits find money.

## 2. Scores
- **Wedge 5.** The offer and buyer are crisp, but only 3 of the 13 monthly volumes on Fin's customer page clear the 50k floor. Below it, a 5% excess is under $30k a year.
- **Moat 3.** Contract position needs vendor signatures, dispute labels need vendor replies, and cohort norms are untested. The memo concedes its ledgers can be rebuilt in weeks.
- **Novelty 5.** No portfolio company referees invoices. But Fin already scores every conversation (CX Score), QA vendors (Enterpret, Kaizo) market "verified resolution" checks, and Salesforce, which signed to buy Fin on 2026-06-15, will own Fin, Agentforce and Service Cloud.
- **Evidence 3.** The coding numbers are mostly cited correctly, but none tests customer-exit billing. The number the business rests on, the excess unheld rate, has no data point.
- **Founder fit 4.** The scorer is buildable at $0. Per-buyer identity and intent linking, payment data owned by Finance, and SOC 2 requests are not.
- **Fundability 4.** CX AI gets meetings (Sierra passed $400M ARR on Oct 30), but with no CX data or revenue this is a pre-seed story.

## 3. Fatal flaws (as pitched)
1. **No 90-day cash mechanism.** Fin bills when the customer "exits the conversation without requesting further assistance". It deducts only when the customer returns to "the same conversation." An outcome Afterproof calls unheld is still contractually billable, so "credits ... within the quarter" has no clause behind it. With "free if under 5%" on top, the likeliest day-90 revenue is $0.
2. **Everything after the first report needs a clause vendors won't sign.** Under IAB v3.0 §XIII, the third-party count controlled invoices only when it came from an ad server certified to the IAB/AAAA guidelines, and agencies won that term collectively through the 4A's. CX has no certifier and no buyer bloc, and its vendors are consolidating. Even the template's exit is thin: Nielsen paid about $2.15B for DoubleVerify, roughly 2.8x annualized revenue growing 3%.

## 4. Fixable flaws
- **Conflicted champion.** Support Ops usually owns and reports the resolution rate. *Fix:* sell to the FP&A or procurement owner of the renewal. Frame the result as either an attestation that vindicates the program or a negotiation file.
- **"Free if under 5%" contradicts "a referee paid per dispute isn't neutral."** *Fix:* take a fixed fee upfront, refunded only if the buyer's blind QA finds precision under 90%. Guarantee accuracy, not findings.
- **The day-10 readout needs six or more systems.** *Fix:* v0 uses only what a CX analyst can export alone: billed outcomes, helpdesk tickets on all channels, and CSAT. The buyer runs the open-source scorer, so no data leaves. Payments come in v1.
- **The held test misses the dominant CX failure.** In F, wrong writes make up 35% of failures in airline, retail and telecom, and 55% in banking. One audited agent "upgraded a basic-economy ticket to business, cancelled it for a refund." The change is in the system of record and nobody complains, so it bills as held. *Fix:* check refunds, credits and upgrades against entitlement.
- **K1 narrows the wrong way.** The agent's claim is most informative on action tasks (within-task AUC 0.71) and uninformative on information-only ones (0.43), the conversations Fin bills when a customer simply leaves. *Fix:* narrow to informational resolutions.
- **The pre-registered τ² test can't fail.** 99.8% of three-domain runs end with the simulated customer stopping, so nearly every run is "billable". "≥10% fail" then follows from benchmark difficulty alone (17.6%; banking 70.9%). *Fix:* run the reader test, then one buyer's real export.
- **The baseline is confounded.** AI takes the easy contacts and humans get the escalations. *Fix:* compare against pre-deployment same-intent recontact rates, or run a 5% randomized human holdout.
- **The TAM is inflated.** Agentforce's $2 per conversation and Decagon's per-conversation default don't depend on outcomes. Step 1 assumes $3M per buyer, which on Fin is about 250k resolutions a month; only one of Fin's 13 disclosed volumes (>560k) is that large, so the real $3M buyers are Sierra-scale enterprises with 6–12-month cycles. *Fix:* size per-resolution spend only.
- **Wrong prospect list.** Vendors' case-study customers have publicly endorsed the vendor's resolution numbers. *Fix:* target renewals and bake-offs instead.

## 5. Overclaims
- "So the vendor's "resolved" is the weakest evidence available." No study tested customer-exit billing. In F (interim) the closing claim reaches within-task AUC 0.65 [0.62, 0.68] in three domains and 0.71 on action tasks. Only banking is near chance (0.55).
- "Vendors grade themselves with signals that failed in our data. The agent's word is at chance (0.50)." That 0.50 comes from coding (D1). Fin bills on customer exit and Zendesk on an LLM read; neither was tested.
- "A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71–0.74)." D5 reviewed code patches (28% and 30% of failed work passed). No CX reader was run, and the memo's own table says "Untested."
- "11.4% directly contradicted." That is 11.4% of assured PRs that drew feedback, and at least 5.5% of all assured PRs. The 22.6% vs 14.2% comparison is also among PRs with feedback.
- "Study F ... is running; results pending." Interim results exist:
  - The three-domain claim AUC (0.647) sits on the ≤0.65 pass line, and action tasks (0.71) fail it.
  - Validated phantom actions: 0 of 26 flags in three domains, and 0.2% of banking conversations.
  - In 9 of 10 audited false "done"s the agent's claim accurately describes what it did, and 5 of those 10 failures are simulator or gold-label errors.
- "Each new brand, region or queue is a new deployment to meter, because failure risk is learned locally (E4)." E4 measured agents in code repositories; locality in CX is untested.

## 6. What would change my mind
By day 120, two audits paid and not refunded, at buyers with at least $300k a year of per-resolution spend. Each must find at least 5% of billed resolutions unheld, net of a pre-deployment baseline, at 90% or better blind precision. On top of that, one vendor must issue a credit or a written definition change within 60 days.

## 7. What I'd steal
- **The IAB v3.0 §XIII clause**, which I checked: a certified count controls invoices, and a gap over 10% triggers reconciliation, then a make-good or a 10% upward adjustment. It is a template for any outcome-priced agent contract, coding included.
- **The "held" table**, as a ledger schema.
- **The buyer's 100-flag blind check**, as the precision gate.

## 8. First offer and first 10 accounts
**Budget, cycle, data.**
- **Budget:** the CX tooling or QA budget, justified by the renewal.
- **Sales cycle:** 4–8 weeks under discretionary limits, plus 2–6 weeks for exports. Any security review adds a quarter.
- **Data access:** two founders with $0 can get it if the buyer runs the scorer on exports the CX team owns. Refund and chargeback data owned by Finance will not arrive within 90 days.

**Offer:** "Renewal Resolution Audit: $15,000 upfront by card or PO. Refunded if your QA team's blind check of 100 flags finds precision under 90%. One vendor and the last 90 days, from exports your CX analyst pulls. You run our open-source scorer; only the report leaves. Day 10: held rate by intent, excess dollars net of your pre-AI baseline, the five intents to fix, and a renewal redline adapting 4A's/IAB §XIII. Re-audits $7,500 a quarter."

**First 10, by type:**
- 3 logged-in consumer-subscription apps spending ≥$300k a year per resolution on Fin or Zendesk, renewing within two quarters, and not vendor case studies
- 2 Sierra or Decagon per-outcome customers (travel, retail), via procurement at renewal
- 1 buyer mid-bake-off between vendors
- 1 multi-channel Zendesk AI customer paying overages (Zendesk counts each channel visit separately)
- 1 client of an outcome-priced outsourcing (BPO) contract, via its vendor-management office
- 1 high-volume fintech, started now as a Q2 logo (expect a SOC 2 request)
- 1 sourcing advisor that negotiates outcome-based CX deals, as a reseller

*Sources:* [Fin resolutions](https://www.intercom.com/help/en/articles/8205718-fin-resolutions) · [Zendesk resolutions](https://support.zendesk.com/hc/en-us/articles/5352026794010-About-automated-resolutions-for-AI-agents) · [Fin customers](https://fin.ai/_md/customers.md) · [CX Score](https://www.intercom.com/help/en/articles/10495092) · [Salesforce–Fin](https://investor.salesforce.com/news/news-details/2026/Salesforce-Signs-Definitive-Agreement-to-Acquire-Fin/) · [Sierra](https://sierra.ai/blog/our-customers-ambition-is-accelerating-our-growth) · [IAB v3.0](https://www.iab.com/wp-content/uploads/2015/06/IAB_4As-tsandcs-FINAL.pdf) · [Nielsen–DV](https://www.sec.gov/Archives/edgar/data/0001819928/000110465926092121/tm2621904d1_ex99-1.htm)

```json
{
  "path": "/home/user/truth-quotient/research/ideation/round1/audits/outcome_verification__seed.md",
  "verdict": "MAYBE",
  "scores": {"wedge": 5, "moat": 3, "novelty": 5, "evidence": 3, "founder_fit": 4, "fundability": 4},
  "fatal_flaws": [
    "No 90-day cash mechanism. Fin bills an assumed resolution when the customer leaves and deducts only returns to the same conversation, so unheld outcomes remain contractually billable. Combined with 'free if under 5%' and a champion who owns the resolution KPI, the likeliest day-90 revenue is $0.",
    "Continuous verification and the moat need a controlling-count clause vendors won't sign. The IAB v3.0 precedent rested on IAB/AAAA-certified ad servers and agencies bargaining through the 4A's. CX has no certifier and no buyer bloc, vendors are consolidating (Salesforce is buying Fin), and the template's exit was about 2.8x revenue (DoubleVerify, $2.15B)."
  ],
  "top_fix": "Sell a renewal-timed audit to the FP&A or procurement owner: $15k upfront, refunded only if the buyer's blind QA finds under 90% precision (guarantee accuracy, not findings). Build it from exports the CX analyst controls, have the buyer run the open-source scorer, and add entitlement checks on refunds, credits and upgrades.",
  "mind_changer": "By day 120, two audits paid and not refunded at buyers with at least $300k a year of per-resolution spend, each finding at least 5% of billed resolutions unheld net of a pre-deployment baseline at 90% or better blind precision, plus one vendor credit or written definition change within 60 days.",
  "steal": "The IAB v3.0 section XIII Controlling Measurement clause (a certified count controls invoices; a gap over 10% triggers reconciliation, then a make-good or a 10% upward adjustment) as a template for any outcome-priced agent contract, coding included. Also the per-outcome 'held' table as a ledger schema, and the buyer's 100-flag blind check as the precision gate.",
  "overclaims": [
    "'So the vendor's \"resolved\" is the weakest evidence available': no study tested customer-exit billing. In Study F (interim) the closing claim reaches within-task AUC 0.65 [0.62, 0.68] in airline/retail/telecom and 0.71 on action tasks; only banking is near chance (0.55).",
    "'The agent's word is at chance (0.50)': that is coding (D1). Fin bills on customer exit and Zendesk on an LLM read; neither was tested.",
    "'A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71-0.74)': D5 reviewed code patches (28% and 30% of failed work passed). No CX reader was run.",
    "'11.4% directly contradicted': that is 11.4% of assured PRs that drew feedback, and at least 5.5% of all assured PRs. The 22.6% vs 14.2% comparison is also conditional on feedback.",
    "'Study F ... results pending': the interim three-domain claim AUC of 0.647 sits on the 0.65 pass line, and action tasks (0.71) fail it. Validated phantom actions are 0 of 26 flags in three domains and 0.2% of banking conversations, and 9 of 10 audited false 'done's describe what the agent actually did.",
    "'Each new brand, region or queue is a new deployment to meter, because failure risk is learned locally (E4)': E4 measured agents in code repositories; locality in CX is untested."
  ],
  "summary": "Afterproof would sell buyer-side audits of per-outcome AI customer-service invoices (Fin, Zendesk, Sierra), modeled on ad verification. The budget is real and the pitch is legible, but as written nobody pays in 90 days. Unheld outcomes stay billable under Fin's terms, the named champion owns the audited KPI, and 'free if under 5%' makes zero revenue likely. The evidence is coding-only. Study F (interim) shows customer-service claims carry more information than coding claims (AUC 0.65, 0.71 on action tasks) and phantom actions near zero, and its failures are mostly wrong writes that the 'held' test would bill as held. The customer base is thin: 3 of 13 disclosed Fin volumes clear 50k a month, and Salesforce is consolidating Fin and Agentforce. MAYBE: fund after two paid audits find at least 5% net unheld at 90% blind precision and one vendor concedes a credit."
}
```
