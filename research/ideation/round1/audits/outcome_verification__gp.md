# Audit: Afterproof (`outcome_verification.md`), GP lens

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*GP lens; portfolio holds an eval/observability company and an RL-environment/data company. Checked 2026-12-09 against `RESULTS.md`, the Study F JSONs (INTERIM) and public pages.*

## 1. Verdict

**PASS.** The $15k guaranteed audit is a sharp buyer motion, but the check is already shipping inside the companies that hold the buyer's data. The repo's own customer-service (CX) data shows agents' closing claims carry information, unlike in code. And the ad-verification template sold for about 3x revenue.

## 2. Scores

| Dimension | Score | Why |
|---|---|---|
| Wedge sharpness | 5 | Named buyer, fixed price, day-10 readout. But the lead segment, Fin on a non-Intercom helpdesk, shrank when Salesforce bought Fin, and an ops analyst can query 7-day recontact in the helpdesk |
| Moat | 2 | A controlling count needs consent from Salesforce, Zendesk or Sierra; pooled dispute data contradicts "only aggregates leave"; the founders concede records rebuild in weeks |
| Frontier novelty | 3 | Zendesk bills only LLM-verified resolutions and QA-scores every AI conversation. Only the buyer-side join to refunds and churn is new, and the buyer's BI team already holds those tables |
| Evidence strength | 3 | Coding numbers are copied correctly, but Study F undercuts the transfer and nothing validates "held" |
| Founder fit | 4 | Contact linking suits two data founders. Refund and chargeback exports from fintechs, plus vendor disputes, need security credentials and CX relationships they lack |
| Fundability now | 3 | No customer, interim data against the thesis, and TestMu AI already markets "independent verification" of outcome pricing |

## 3. Fatal flaws

1. **It is a feature of the data owners.** Salesforce closed its ~$3.6B purchase of Fin on 2026-09-10 ([Salesforce](https://investor.salesforce.com/news/news-details/2026/Salesforce-Completes-Acquisition-of-Fin/default.aspx)). Fin and Service Cloud now share an owner, so the cross-channel blind spot is an integration ticket. On Zendesk, the helpdesk is a rival that bills only LLM-"Verified resolutions" after a 72-hour window ([Zendesk](https://support.zendesk.com/hc/en-us/articles/10677925692698-Announcing-changes-to-AI-agent-reporting)) and sells AutoQA that scores 100% of AI-agent conversations. The proposal says "Intercom Fin" throughout and never mentions the sale.
2. **The repo's CX data cuts against the insight (F, INTERIM).** In τ² airline/retail/telecom the closing claim is informative: within-task AUC 0.647 [0.617, 0.677], with all 8 systems above chance (coding: 2 of 25). Phantom actions, the deterministic check, are 0 of 26 flags there and about 0.2% of banking conversations. The largest failure class is a wrong action actually executed (35% of failures; 55% in banking). When it favors the customer it passes every "held" test: case A03 upgraded a basic-economy ticket to business, refunded it and rebooked. Afterproof would certify it. K1's remedy for the 0.65–0.80 band, "narrow to action outcomes", keeps the tasks where the agent's word is most informative (0.708) and drops informational ones (0.431), the only place the thesis holds.
3. **No $1B outcome on its own numbers.** DoubleVerify sold to Nielsen for $2.15B on $748M of 2025 revenue (2.9x); IAS went private for $1.9B on ~$590M guidance. At ~3x, $1B needs ~$330M of revenue: $16.5B of verified spend at 2%, more than the proposal's 2035 estimate for all outcome-priced agent software ($13.5B). Outcome pricing is shrinking as a share (3.8% of 80 agent companies, down from 4.5%; [Orb](https://www.withorb.com/2026-state-of-ai-agent-pricing-report)) and getting cheaper (HubSpot cut $1.00 to $0.50).

## 4. Fixable flaws

- **Top fix: measure leakage, not "held".** Reconcile every executed refund, credit, upgrade and cancellation against the buyer's policy and ledger, and report over-granted dollars. Vendors won't bill against generosity that lifts their resolution rate.
- **The human baseline is confounded by routing.** AI keeps the easy cases within each intent. *Fix:* a randomized 5% human holdout per intent for two weeks.
- **Agentforce isn't outcome-priced** ($2 per conversation or $0.10 per action). *Fix:* drop it from the TAM.
- **The τ² test is degenerate and noisy.** Simulated users end 99.8% of three-domain conversations (8,744/8,764), so Fin's exit rule bills almost everything not transferred. Half of the 10 audited false-assurance failures are simulator or gold artifacts. *Fix:* audit 100 claimed failures before quoting the raw 14.3% failure rate among claims, and validate "held" on one partner's real 90-day export.
- **"No security review beyond a DPA"** won't survive a fintech. *Fix:* ship `tq` for the buyer's analyst to run; charge for the readout and dispute pack.

## 5. Overclaims

- "The agent's word is at chance (0.50)" (§9, offered for CX). That is coding (D1). F interim: 0.647 (τ² three-domain), 0.548 (banking).
- "A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71–0.74)". D5 is 200 coding cases; F has no reader arm, and the proposal's own table says "Untested."
- "A reader plus track record reaches 0.78 (D7)". Coding again, and D7's record is a system's pass rate on other benchmark tasks: a product-level record, which E2 shows doesn't transfer (0.50–0.54).
- "higher effort raised capability 9.5pp and false assurance 14.8pp at once (D3)". One of two effort contrasts. For GPT-5.5, xhigh vs medium cut false assurance 11.6pp while raising resolve 3.8pp.
- "11.4% directly contradicted". That is 11.4% of assured PRs that drew feedback (blind n=400); at least 5.5% of all assured PRs.

## 6. What would change my mind

Two of the first three guaranteed audits get paid. Each must be at a buyer with ≥100k outcome-priced resolutions a month, find ≥5% excess unheld or leaked outcomes net of a randomized human holdout, and hold ≥90% precision on the buyer's 100-flag blind check. At least one vendor must also grant a credit or change a definition within 60 days. That moves me to MAYBE.

## 7. What I'd steal

- **Eval company:** per-outcome "held" scorers (7-day cross-channel recontact, 60-day reversal, 30/60-day retention) sold to the buyer, and the guaranteed audit with a customer blind-check as a self-enforcing precision SLA.
- **RL/data company:** held and leaked labels as delayed rewards; F's anatomy says CX environments should test policy compliance, not phantom actions.
- The 4A's/IAB "controlling count" clause as a sales tool for any outcome-priced product.

## 8. Portfolio-overlap map

| Afterproof part | Who does it now or will within 12 months |
|---|---|
| Billing-grade check of each resolution | Zendesk Verified resolutions; HubSpot (no human handoff for 72h); Fin's return deduction; Lorikeet's "Quality Guarantee" |
| Reader over 100% of conversations | Zendesk AutoQA; Decagon Watchtower; Lorikeet Coach ($0.27–0.30 per ticket "so buyers can check the resolutions they pay for"); **my eval company** for in-house agents |
| Recontact, refund and churn joins | Salesforce (Fin, Service Cloud, Data Cloud); Zendesk; the buyer's BI team |
| "Independent verifier" story | TestMu AI (Nov 25, 2026); AIUC (vendor-paid; Fin certified) |
| Outcome metering | Paid (Sequoia, Lightspeed) and Orb: seller-side, one feature from buyer-side reconciliation |
| Dispute labels | **My RL/data company** would buy them; reselling them breaks neutrality |
| Coding step 3 | GitHub, which owns CI, reverts and incidents |
| Frontier labs | Unlikely: they sell tokens to every side |

**The $1B outcome** is a vendor-neutral settlement layer for agent outcomes. Salesforce and Zendesk will build it as a renewal weapon. Afterproof's realistic exit is a $10–40M tuck-in by a QA or helpdesk vendor.

```json
{"path": "research/ideation/round1/audits/outcome_verification__gp.md", "verdict": "PASS", "scores": {"wedge": 5, "moat": 2, "novelty": 3, "evidence": 3, "founder_fit": 4, "fundability": 3}, "fatal_flaws": ["Feature of the data owners: Salesforce closed its ~$3.6B Fin acquisition on 2026-09-10, so Fin and Service Cloud share an owner; Zendesk bills only LLM-'Verified resolutions' after a 72-hour window and sells AutoQA over 100% of AI-agent conversations. The proposal never mentions the sale.", "Study F (INTERIM) cuts against the insight: tau2 closing-claim within-task AUC 0.647 [0.617, 0.677] with 8/8 systems above chance (coding: 2/25); phantom actions 0 of 26 flags real (~0.2% of banking conversations); the largest failure class, wrong executed actions (35% of failures; 55% banking), passes every 'held' test when it favors the customer (case A03), and K1's 'narrow to action outcomes' keeps the most informative tasks (0.708) and drops the only ones where the thesis holds (0.431).", "No $1B outcome on its own numbers: DoubleVerify sold for $2.15B on $748M of 2025 revenue (2.9x), IAS for $1.9B on ~$590M; at ~3x, $1B needs ~$330M revenue = $16.5B of verified spend at 2%, above the proposal's own 2035 outcome-priced total ($13.5B); outcome pricing is 3.8% of 80 agent companies (Orb, down from 4.5%) and unit prices are falling (HubSpot $1.00 to $0.50)."], "top_fix": "Measure leakage, not 'held': reconcile every executed refund, credit, upgrade and cancellation against the buyer's policy and ledger and report over-granted dollars; validate on one partner's real 90-day export against a randomized 5% human holdout per intent before any more tau2 work.", "mind_changer": "2 of the first 3 guaranteed audits get paid: each at a buyer with >=100k outcome-priced resolutions a month, finding >=5% excess unheld or leaked outcomes net of a randomized human holdout, at >=90% precision on the buyer's 100-flag blind check, plus >=1 vendor credit or definition change within 60 days. That moves me to MAYBE.", "steal": "Eval co: per-outcome 'held' scorers (7-day cross-channel recontact, 60-day reversal, 30/60-day retention) sold to the buyer, and the guaranteed audit with a customer blind-check as a self-enforcing precision SLA. RL/data co: held and leaked labels as delayed rewards, and CX environments aimed at policy compliance rather than phantom actions. Everyone: the 4A's/IAB controlling-count clause as a sales tool.", "overclaims": ["'The agent's word is at chance (0.50)' (offered for CX): that is coding D1; Study F interim gives 0.647 (tau2 three-domain) and 0.548 (banking)", "'A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71-0.74)': D5 is 200 coding cases; F has no reader arm; the proposal's own table says 'Untested'", "'A reader plus track record reaches 0.78 (D7)': coding, and the record is a system's pass rate on other benchmark tasks, a product-level record that E2 shows doesn't transfer (0.50-0.54)", "'higher effort raised capability 9.5pp and false assurance 14.8pp at once (D3)': one of two effort contrasts; for GPT-5.5, xhigh vs medium cut false assurance 11.6pp while raising resolve 3.8pp", "'11.4% directly contradicted': 11.4% of assured PRs that drew human feedback (blind n=400); at least 5.5% of all assured PRs"], "summary": "PASS. A sharp $15k guaranteed audit of outcome-priced CX invoices, but the check ships inside the data owners (Salesforce now owns Fin and Service Cloud; Zendesk bills only LLM-verified resolutions and sells AutoQA over every AI conversation). Study F's interim tau2 data shows CX closing claims are informative (0.647) and phantom actions near zero, while the 'held' metric would certify over-generous wrong actions. The ad-verification template exited at ~3x revenue, which puts $1B beyond the proposal's own market math. Realistic exit: a $10-40M tuck-in."}
```
