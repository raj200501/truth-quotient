# Afterproof: independent verification for AI agents priced per outcome

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. The product name is a discarded candidate; the brand is Mainprise. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

*Round 1, outcome-verification lens. Numbers cite `research/RESULTS.md` by study; vendor quotes are from pages fetched 2026-12-09. afterproof.com is parked and for sale; no trademark search yet.*

## 1. Pitch, name, tagline

**Afterproof audits the AI agent's invoice.** Customer-service agents now bill per outcome: $0.99 per Intercom Fin resolution, or a fee per Zendesk or Sierra outcome. Before the buyer pays, we check each billed outcome against the buyer's own records of repeat contacts, refunds, chargebacks and cancellations. We certify only the outcomes that held.

**Tagline: "Pay for outcomes that held."**

The model is ad verification. Publishers once billed on impressions they counted themselves, until the 4A's/IAB terms (v3.0) made a certified third-party ad server's count the "Controlling Measurement" for invoices, reconciled above a 10% gap. Agent vendors still count their own outcomes.

## 2. The insight

The seller grades its own invoice:
- **Fin** bills an "assumed resolution" when the customer "exits the conversation without requesting further assistance." It drops the charge only if the customer returns to "the same conversation."
- **Zendesk** bills after "a verification process is performed by an LLM to evaluate the text of the conversation."
- **Sierra** ("over $400M in ARR," Nov 2026) measures outcomes against criteria agreed with each customer. It concedes: "If the outcome can't be cleanly attributed to the software, you'll get into an endless debate."

So the count rests on the agent's word and on an LLM reading the transcript. We measured both, on coding agents:

| Finding (RESULTS.md) | Number |
|---|---|
| Confident "done" vs hidden tests: 27,348 runs, 52 deployed systems, fresh 2026 tasks (D1) | within-task AUC **0.50**. Pass rate **40.0% / 40.9% / 41.8%** when the agent says verified / unverified / with caveats |
| Blind frontier AI reviewers, PR view / with trace (D5) | AUC **0.71 / 0.74**. They pass **about 3 in 10** failed completions (0.97 on memorization-prone SWE-bench) |
| "Tests pass / verified" claims in 145k production agent PRs (E) | **+1.8pp** more human-reported failures. Blind labels: **22.6% vs 14.2%**. **11.4%** directly contradicted |
| Failures caught reviewing 20% of PRs, ranked by agent assurances / deployment track record (E3) | **15% / 44%** (random review: 20%) |
| Reliability is local: the deployment's own record vs the product's record elsewhere (E2, E4) | AUC **0.72–0.77** vs **0.50–0.54**. Failure AUC **0.64** after 3–5 PRs with feedback, **0.75** after 51+ |

So the vendor's "resolved" is the weakest evidence available, and a vendor average ("Fin customers average a 76% resolution rate") says little about one deployment. A reader plus track record reaches 0.78 (D7); only downstream outcomes, held in the buyer's systems, close the rest.

### What transfers to customer service (CX)

| Claim | Status in CX |
|---|---|
| The seller's count is self-graded and covers one channel | **Fact** (vendor terms above) |
| The agent's "done" carries no information | **Untested.** CX transcripts are shorter and easier to read than code |
| Reading tops out near 0.71–0.74 | **Untested, possibly worse.** An assumed resolution has no customer confirmation |
| Reliability is local and learned fast | **Untested** |
| Hidden tests as ground truth | **Doesn't transfer.** CX truth is late, censored (customers who give up never return) and needs contact linking; we publish coverage and audited precision |

**Cheapest test.** Study F, a customer-service replication on public τ-bench trajectories, is running; results pending. *[Study F has since finished: closing messages reach within-task AUC 0.65 in established domains and 0.55 in banking. See RESULTS.md Study F.]* Our pre-registered test, run within F or as a $0 follow-up:
- **Data:** `AgentSuite/tau2-bench-trajectories` (30 models × 278 tasks) and the τ² slice of `Exgentic/agent-llm-traces-v2` (4,649 conversations); CPU only, $0.
- **Method:** score Fin's assumed-resolution rule and a Zendesk-style reader (D5 protocol) against final database state (`db_match`).
- **Pass:** closing-claim within-task AUC ≤ 0.65; ≥ 10% of billable conversations fail the check; the reader calls ≥ 20% of those resolved. τ² covers only outcomes that change a database.

## 3. Wedge

**First buyer:** a Director or VP of Support Operations, with FP&A co-signing, at a consumer-subscription, fintech or D2C company billed for 50k–600k AI resolutions a month ($0.6–7.1M a year; one Fin customer reports about 560,000 a month).

**First targets:**
- Fin running on a non-Intercom helpdesk, where the vendor bills from one channel while repeat contacts land in another.
- Buyers using several vendors, or running a bake-off. In code, when several agents work in one repo, only local failure history ranks them: 0.63, vs 0.45 for their records elsewhere (paired +0.18, p=0.02; E4).

**Why now:**
- Sierra, which leads with outcome pricing, grew from over $150M ARR (Feb 2026) to over $400M (Nov 2026).
- Per-resolution contracts signed in 2024–25 are up for renewal.
- 63% of large US firms now require a human to validate agent output, up from 22% a year earlier (KPMG).

**Product: the Resolution Audit**, a read-only reconciliation of 90 days of billed outcomes, run in the buyer's cloud so only aggregates leave. Inputs are exports the buyer owns: the vendor's billable outcomes, every helpdesk channel and telephony, and refund, dispute, order and subscription records. An outcome **held** if:

| Billed outcome | Evidence that it held |
|---|---|
| Informational resolution | No same-intent contact on any channel within 7 days; no reopen, escalation or human touch; no CSAT ≤ 2 |
| Action ("refund issued") | The change is in the system of record; no chargeback or reversal within 60 days |
| Retention save | Still subscribed and not downgraded at 30 and 60 days |
| Procedure handoff, or closed by a teammate | Flagged: a human finished the work |
| Coding PR (step 3) | Required CI passed on the merged commit; no revert, same-lines follow-up fix or linked incident within 30 days |

Outputs: held rate by vendor, intent and outcome type; dollars billed for unheld outcomes, net of a same-intent baseline of human-resolved tickets; an evidence pack per flag; and a contract clause, adapted from the 4A's/IAB terms, that makes the independent count controlling.

**Price and unit:**
- **Audit:** $15,000 fixed, free if excess unheld outcomes are under 5%. The buyer's QA team blind-checks 100 flags, so over-flagging can't earn the fee.
- **Continuous verification:** 2% of verified outcome spend (about $0.02 per $0.99 outcome; $2k monthly floor). No contingency fee on disputes: a referee paid per dispute isn't neutral.
- **Payback:** at 100k Fin outcomes a month, each point of unheld outcomes costs about $11.9k a year, so the audit pays for itself at 1.3 points.

**Time to value:** readout on day 10 from exports; evidence packs by day 30; credits or renewal leverage within the quarter. If E4's learning curve transfers, ledgers per vendor and intent are informative within weeks.

**Why buy from two people:** no production access or security review beyond a DPA; an open scorer (`tq`) with evidence on every flag; and neutrality, since the vendor, helpdesk, QA tool and outsourcer each sell something whose value depends on the count.

## 4. Why VC-backed companies aren't doing this

Every funded company near the count is paid by the seller or reads transcripts; none reconciles invoices against buyer outcomes. Even new billing tools serve sellers: Paid ("Your agents sell work. Get paid for it.") meters outcome-based invoicing.

| Company (backers) | Why it won't referee | Honest overlap |
|---|---|---|
| Intercom Fin | Grades its own revenue line | Tighter definitions shrink what we find |
| Sierra (Sequoia, Benchmark, Greenoaks) | Measures its own outcomes | Could co-sign a neutral count to speed up sales |
| Decagon (a16z, Accel, Coatue, Index) | Markets its own "70% chat and voice resolution" | Same as Sierra |
| Zendesk AI agents and QA | Bills for resolutions that its own LLM verifies | **Highest:** owns the helpdesk data and sells to our buyer |
| Judgment Labs (Lightspeed, Greenoaks); Raindrop (Lightspeed, CRV) | Read builders' traces (Judgment's "Claimed unfinished action" label, Raindrop's production signals); never see refunds or payments | Similar detection technology |
| Braintrust (a16z, ICONIQ, Greylock); LangSmith (Sequoia, Benchmark) | Evals for agent builders, so the vendor is the customer | Could add outcome joins |
| MaestroQA, Observe.AI (customer-service QA) | Score transcripts, not invoices | Sell to our buyer: **likeliest copiers** |
| DoubleVerify, IAS | The template, but no CX data. IAS went private for $1.9B (Nov 2025); Nielsen agreed to buy DV for about $2.15B (Aug 2026) | Likely acquirers |
| AIUC (NFDG, Ribbit) | Vendor-paid certification on quarterly synthetic scenarios (Fin certified; Sierra a customer) | A sales channel |

*Sierra's and Decagon's backers come from press reports we did not re-check.*

## 5. Moat and compounding

Our data limits what compounds. A product's record elsewhere predicts a new deployment at only 0.50–0.54, and failure risk didn't carry even across one owner's repos (0.51; E4) *[Later revised: 0.59–0.64 once the owner has 10–30+ feedback PRs. See RESULTS.md E4.]*, so a vendor-neutral leaderboard is no moat. Per-deployment records are the product, not the moat: they are informative after 3–5 outcomes and level off after a few dozen (E4), so a rival could rebuild them in weeks. Three things compound:
1. **Contract position.** Once our count controls invoicing in a master agreement, replacing us means renegotiating with the vendor, as with FICO once Freddie Mac adopted it (1995) and ad servers under the 4A's/IAB terms.
2. **Dispute data.** Each contested outcome becomes an adjudicated label (claim, evidence, vendor response, credit). Pooled across buyers and vendors, these labels settle definitions (windows, intents, tolerances) and measure our precision. They can't be rushed: each needs a closed outcome window and a vendor reply.
3. **Matched-cohort norms** (intent × vertical × channel × vendor configuration) tell buyers what held rate to contract for. In code the environment explains about three times the outcome variance the product does (ICC 0.29–0.33 vs 0.07–0.11; E4), so norms must match the buyer's environment, not the vendor. Whether they predict, not just benchmark, is untested.

The loop: more buyers yield more adjudicated disputes, which tighten definitions and cut verification cost; vendors accept our count to end the "endless debate," contracts name it, and more buyers follow.

## 6. Path to $100M+ ARR

At 2%, $100M ARR needs about $4B a year of outcome spend under verification, plus about $20M from data products. Anchors: Sierra reports over $400M ARR; Fin sells per outcome to 12,000+ businesses; Gartner projects agentic AI at over $450B of enterprise application software revenue by 2035. If 3% of that is outcome-priced (about $13.5B), we need about 30% of it, and steps 1 and 2 must show that share is reachable.
1. **Customer-service resolutions, years 0–2: about $12M.** 200 buyers at about $60k (about $3M of outcome spend each) on Fin, Zendesk, Agentforce ($2 per conversation), Sierra, Decagon or Ada. Each new brand, region or queue is a new deployment to meter, because failure risk is learned locally (E4).
2. **High-value outcomes and outsourcing replacement, years 2–4: +$40M.** Sierra's own examples ("complete the mortgage application, retain the subscriber, process the insurance claim") are worth far more than $0.99 and take 30–90 days to verify. Clients of AI-native outsourcers buy the same audit.
3. **Outcome bureau and settlement, years 4–6: +$50M.** Coding agents as they move to outcome contracts; verified KPI feeds for procurement and warranty carriers (Armilla's warranties pay when a KPI is missed); and clearing, where verified outcomes become the invoice of record and we earn basis points on settled volume.

## 7. 90-day plan ($0)

| Days | Milestone | Evidence it produces |
|---|---|---|
| 1–14 | Study F readout; publish a 2-page note | A verdict on transfer against the K1 thresholds |
| 1–30 | Audit v0 on `tq`: Fin, Zendesk and Agentforce export adapters, cross-channel contact linking, refund and dispute joins, evidence packs | An end-to-end run on τ² and a synthetic helpdesk |
| 7–45 | 40 calls with support-ops leaders found on vendors' public customer pages; offer the guaranteed audit | How many have exportable data and a renewal within two quarters; price objections |
| 30–60 | 3 audits; buyer QA blind-checks 100 flags in each | Held rate by vendor and intent; excess unheld dollars; precision (gate ≥ 90%); CX learning curve |
| 45–80 | Buyers file evidence packs with their vendors | Credits or definition changes: our first dispute data |
| 60–90 | Collect $15k; sign 1 continuous contract; publish v0 norms; send a KPI spec to one warranty carrier | Revenue, repeat purchase, a test of the channel |

$0 throughout: laptops, public data and open-weight models on CPU; audits run in the buyer's cloud, and its QA team does the blind checks.

## 8. Kill criteria

| # | It's dead if | Cheap test |
|---|---|---|
| K1 | In CX the closing claim or a transcript reader is already reliable: AUC ≥ 0.80, or the reader calls under 10% of failed billable conversations resolved (0.65–0.80: narrow to action outcomes) | Study F on τ² ($0, running) [since finished; see RESULTS.md Study F] |
| K2 | Invoices are honest: excess unheld outcomes under 5% of billed or under $25k a year per buyer, or our flags miss 90% precision | The first 3 guaranteed audits |
| K3 | Nobody acts: 3 evidence packs win no credit or definition change, no buyer converts to continuous verification, or contracts forbid third-party audits | Dispute round (days 45–80); outcome clauses in 20 prospects' contracts |

## 9. The strongest objection

**"It's a feature. Zendesk already LLM-verifies resolutions, Fin deducts returning customers, and vendors will tighten definitions when buyers complain. Why would a vendor let a two-person startup control its revenue count?"**

1. **Vendors grade themselves with signals that failed in our data.** The agent's word is at chance (0.50); on a new deployment, more assurance means more failures (AUC 0.61; E4); ranking review by it catches fewer failures than random (15% vs 20%). A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71–0.74), and directionally more of the strongest systems' failures (40% vs 25%; p≈0.09, powered test running). *[Superseded by the pre-registered D8 test: 40% vs 29%, exact p=0.008. See RESULTS.md D8.]* Reader plus track record stops at 0.78.
2. **The vendor can't see outcomes.** Repeat contacts on other channels, refunds, chargebacks and churn sit in the buyer's systems. Fin's documented deduction covers only returns to "the same conversation."
3. **A vendor-wide fix can't close an error that varies by deployment.** At equal capability, the same model's false assurance moves 11–17pp across harnesses; higher effort raised capability 9.5pp and false assurance 14.8pp at once (D3); a product's record elsewhere predicts a deployment at only 0.50–0.54 (E2). The error must be measured per deployment, by whoever sees outcomes.
4. **Advertising settled this.** Publishers counted their own impressions too, yet buyers made a third-party count controlling, and DoubleVerify and IAS were each valued near $2B in 2025–26 deals. A vendor confident in its outcomes gains from ending the "endless debate," and will co-sign our count as a sales asset.
