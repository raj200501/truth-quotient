# Afterproof: independent verification for AI agents priced per outcome

*Round 1, outcome-verification lens. Numbers cite `research/RESULTS.md` by study. Vendor quotes are from vendor pages fetched 2026-12-09. afterproof.com is parked and for sale; no trademark search has been run yet.*

## 1. Pitch, name, tagline

**Afterproof audits the AI agent's invoice.** Customer-service agents now bill per outcome: $0.99 per Intercom Fin resolution, or a fee per Zendesk or Sierra outcome. Before the buyer pays, we check each billed outcome against the buyer's own records of repeat contacts, refunds, chargebacks and cancellations. We certify only the outcomes that held.

**Tagline: "Pay for outcomes that held."**

The model is ad verification. Publishers once billed on impressions they counted themselves. Then the 4A's/IAB terms (v3.0) made a certified third-party ad server's count the "Controlling Measurement" for invoices, with reconciliation when the counts differ by more than 10%. Agent vendors still count their own outcomes.

## 2. The insight

The seller grades its own invoice:
- **Fin** bills an "assumed resolution" when the customer "exits the conversation without requesting further assistance." It deducts the charge only if the customer returns to "the same conversation."
- **Zendesk** bills after "a verification process is performed by an LLM to evaluate the text of the conversation."
- **Sierra** ("over $400M in ARR," Nov 2026) measures outcomes against criteria agreed with each customer. It concedes: "If the outcome can't be cleanly attributed to the software, you'll get into an endless debate."

So the count rests on the agent's word and on an LLM reading the transcript. We measured both, on coding agents:

| Finding (RESULTS.md) | Number |
|---|---|
| Confident "done" vs hidden tests: 27,348 runs, 52 deployed systems, fresh 2026 tasks (D1) | within-task AUC **0.50**. Pass rate **40.0% / 40.9% / 41.8%** when the agent says verified / unverified / with caveats |
| Blind frontier AI reviewers, PR view / with trace (D5) | AUC **0.71 / 0.74**. They pass **about 3 in 10** failed completions (0.97 on SWE-bench, where models may have memorized fixes) |
| "Tests pass / verified" claims in 145k production agent PRs (E) | **+1.8pp** human-reported failures. Blind labels: **22.6% vs 14.2%**. **11.4%** directly contradicted |
| Failures caught by reviewing 20% of PRs, ranked by the agent's assurances / by deployment track record (E3) | **15% / 44%** (random review: 20%) |
| Reliability is local: the deployment's own record vs the product's record elsewhere (E2, E4) | AUC **0.72–0.77** vs **0.50–0.54**. Failure AUC **0.64** after 3–5 PRs with feedback, **0.75** after 51+ |

So the vendor's "resolved" is the weakest evidence available. A vendor average ("Fin customers average a 76% resolution rate") says little about any one deployment. A reader plus the system's track record reaches 0.78 (D7). Only downstream outcomes close the rest, and they sit in the buyer's systems.

### What transfers to customer service (CX)

| Claim | Status in CX |
|---|---|
| The seller's count is self-graded and covers one channel | **Fact** (vendor terms above) |
| The agent's "done" carries no information | **Untested.** CX transcripts are shorter and easier to read than code |
| Reading tops out near 0.71–0.74 | **Untested, possibly worse.** An assumed resolution has no confirmation from the customer |
| Reliability is local and learned fast | **Untested** |
| Hidden tests as ground truth | **Doesn't transfer.** CX truth arrives late and is censored (customers who give up never come back), and contacts must be linked to one customer. We publish coverage and audited precision |

**Cheapest test.** Study F, a customer-service replication on public τ-bench trajectories, is running; results pending. Our pre-registered design:
- **Data:** `AgentSuite/tau2-bench-trajectories` (30 models × 278 tasks) and the τ² slice of `Exgentic/agent-llm-traces-v2` (4,649 conversations).
- **Method:** emulate Fin's assumed-resolution rule and a Zendesk-style reader (the D5 protocol), then score both against the final database state (`db_match`). CPU only, $0.
- **Pass:** the closing claim's within-task AUC is ≤ 0.65, ≥ 10% of billable conversations fail the database check, and the reader calls ≥ 20% of those resolved.
- **Limit:** τ² covers only outcomes that change a database.

## 3. Wedge

**First buyer:** a Director or VP of Support Operations, with FP&A co-signing. The company is consumer-subscription, fintech or D2C, billed for 50k–600k AI resolutions a month ($0.6–7.1M a year). One Fin customer reports about 560,000 a month.

**First targets:**
- Fin running on a non-Intercom helpdesk, where the vendor bills from one channel while repeat contacts land in another.
- Buyers using several vendors, or running a bake-off. In code, when several agents work in one repo, only local failure history ranks them: 0.63, vs 0.45 for their records elsewhere (paired +0.18, p=0.02; E4).

**Why now:**
- Sierra, which leads with outcome pricing, grew from over $150M ARR (Feb 2026) to over $400M (Nov 2026).
- Per-resolution contracts signed in 2024–25 are up for renewal.
- 63% of large US firms now require a human to validate agent output, up from 22% a year earlier (KPMG).

**Product: the Resolution Audit.** It is a read-only reconciliation of 90 days of billed outcomes. It runs in the buyer's cloud, and only aggregates leave. Its inputs are exports the buyer owns: the vendor's billable outcomes, every helpdesk channel and telephony, and refund, dispute, order and subscription records. An outcome **held** if:

| Billed outcome | Evidence that it held |
|---|---|
| Informational resolution | No contact about the same intent on any channel within 7 days. No reopen, escalation or human touch. No CSAT of 2 or lower |
| Action ("refund issued") | The change is in the system of record. No chargeback or reversal within 60 days |
| Retention save | Still subscribed and not downgraded at 30 and 60 days |
| Procedure handoff, or closed by a teammate | Flagged: a human finished the work |
| Coding PR (step 3) | Required CI passed on the merged commit. No revert, follow-up fix on the same lines, or linked incident within 30 days |

The audit produces four outputs:
- the held rate by vendor, intent and outcome type;
- the dollars billed for unheld outcomes, net of a baseline of human-resolved tickets with the same intent;
- an evidence pack for each flag;
- a contract clause, adapted from the 4A's/IAB terms, that makes the independent count controlling.

**Price and unit:**
- **Audit:** $15,000, fixed. It is free if excess unheld outcomes are under 5%. The buyer's QA team blind-checks 100 of our flags, so over-flagging can't earn the fee.
- **Continuous verification:** 2% of verified outcome spend (about $0.02 per $0.99 outcome; $2k monthly floor). There is no contingency fee on disputes, because a referee paid per dispute is no longer neutral.
- **Payback:** at 100k Fin outcomes a month, each point of unheld outcomes costs about $11.9k a year, so the audit pays for itself at 1.3 points.

**Time to value:** a readout on day 10, built from exports; evidence packs by day 30; credits or leverage at renewal within the quarter. If E4's learning curve transfers, ledgers per vendor and intent become informative within weeks.

**Why buy from two people:**
- We need no production access and no security review beyond a DPA.
- The scorer is open (`tq`), and every flag comes with its evidence.
- We are neutral. The vendor, the helpdesk, the QA tool and the outsourcer each sell something whose value depends on the count.

## 4. Why VC-backed companies aren't doing this

Every funded company near the count is paid by the seller or reads transcripts. None reconciles invoices against the buyer's outcomes. Even the new billing tools serve sellers: Paid ("Your agents sell work. Get paid for it.") meters outcome-based invoicing.

| Company (backers) | Why it won't referee | Honest overlap |
|---|---|---|
| Intercom Fin | Grades its own revenue line | Tighter definitions shrink what we find |
| Sierra (Sequoia, Benchmark, Greenoaks) | Measures its own outcomes | Could co-sign a neutral count to speed up sales |
| Decagon (a16z, Accel, Coatue, Index) | Markets its own "70% chat and voice resolution" | Same as Sierra |
| Zendesk AI agents and QA | Bills for resolutions that its own LLM verifies | **Highest:** owns the helpdesk data and sells to our buyer |
| Judgment Labs (Lightspeed, Greenoaks); Raindrop (Lightspeed, CRV) | Read agent builders' traces: Judgment's "Claimed unfinished action" label, Raindrop's production signals. Neither sees refunds or payments | Similar detection technology |
| Braintrust (a16z, ICONIQ, Greylock); LangSmith (Sequoia, Benchmark) | Evals for agent builders, so the vendor is the customer | Could add outcome joins |
| MaestroQA, Observe.AI (customer-service QA) | Score transcripts, not invoices | Sell to our buyer, so **the likeliest copiers** |
| DoubleVerify, IAS | The template, but no CX data. Both are consolidating: IAS went private for $1.9B (Nov 2025); Nielsen agreed to buy DV for about $2.15B (Aug 2026) | Likely acquirers |
| AIUC (NFDG, Ribbit) | Certification paid for by vendors, using quarterly synthetic scenarios. Fin is certified; Sierra is a customer | A sales channel |

*Sierra's and Decagon's backers come from press reports we did not re-check.*

## 5. Moat and compounding

Our data limits what can compound:
- A product's record elsewhere predicts a new deployment at only 0.50–0.54.
- Failure risk did not carry over even between repos with the same owner (0.51; E4).

So a cross-vendor leaderboard is no moat. Per-deployment records are the product, not the moat. They become informative after 3–5 outcomes and level off after a few dozen (E4), so a rival at the same buyer could rebuild them in weeks. Three things do compound:
1. **Contract position.** Once our count controls invoicing in a master agreement, replacing us means renegotiating with the vendor. FICO won that position when Freddie Mac adopted it (1995), and ad servers won it through the 4A's/IAB terms.
2. **Dispute data.** Each contested outcome becomes an adjudicated label: the claim, the evidence, the vendor's response and the credit. Pooled across buyers and vendors, these labels settle the definitions (windows, intents, tolerances) and measure our precision. They can't be rushed, because each needs an outcome window to close and a vendor to reply.
3. **Matched-cohort norms** (intent × vertical × channel × vendor configuration) tell buyers what held rate to contract for. In code, the environment explains about three times as much outcome variance as the product does (ICC 0.29–0.33 vs 0.07–0.11; E4). So norms must match the buyer's environment, not the vendor. Whether they predict outcomes, not just benchmark them, is untested.

The loop: more buyers produce more adjudicated disputes. Those tighten the definitions and cut the cost of verification. Vendors then accept our count to end the "endless debate," contracts name it, and more buyers follow.

## 6. Path to $100M+ ARR

At 2%, $100M ARR needs about $4B a year of outcome spend under verification, plus about $20M from data products. Three anchors:
- Sierra reports over $400M ARR.
- Fin sells per outcome to 12,000+ businesses.
- Gartner projects agentic AI at over $450B of enterprise application software revenue by 2035.

If 3% of that is priced per outcome (about $13.5B), we need about 30% of it. Steps 1 and 2 must show that share is reachable.
1. **Customer-service resolutions, years 0–2: about $12M.** That is 200 buyers at about $60k each, or about $3M of outcome spend per buyer, on Fin, Zendesk, Agentforce ($2 per conversation), Sierra, Decagon or Ada. Each new brand, region or queue is a new deployment to meter, because failure risk is learned locally (E4).
2. **High-value outcomes and outsourcing replacement, years 2–4: +$40M.** Sierra's own examples ("complete the mortgage application, retain the subscriber, process the insurance claim") are worth far more than $0.99 and take 30–90 days to verify. Clients of AI-native outsourcers buy the same audit.
3. **Outcome bureau and settlement, years 4–6: +$50M.**
   - Coding agents, as they move to outcome contracts.
   - Verified KPI feeds for procurement teams and warranty carriers. Armilla's warranties pay when a KPI is missed.
   - Clearing: verified outcomes become the invoice of record, and we earn basis points on settled volume.

## 7. 90-day plan ($0)

| Days | Milestone | Evidence it produces |
|---|---|---|
| 1–14 | Study F readout; publish a 2-page note | A verdict on transfer against the K1 thresholds |
| 1–30 | Audit v0 on `tq`: export adapters for Fin, Zendesk and Agentforce; linking contacts across channels; refund and dispute joins; evidence packs | An end-to-end run on τ² and a synthetic helpdesk |
| 7–45 | 40 calls with support-ops leaders found on vendors' public customer pages; offer the guaranteed audit | How many have exportable data and a renewal within two quarters; price objections |
| 30–60 | 3 audits; buyer QA blind-checks 100 flags in each | Held rate by vendor and intent; excess unheld dollars; precision (gate: 90% or better); the learning curve in CX |
| 45–80 | Buyers file evidence packs with their vendors | Credits or definition changes: our first dispute data |
| 60–90 | Collect $15k; sign 1 continuous contract; publish v0 norms; send a KPI spec to one warranty carrier | Revenue, repeat purchase, a test of the channel |

The plan costs $0. We use laptops, public data and open-weight models on CPU. Audits run in the buyer's cloud, and the buyer's QA team does the blind checks.

## 8. Kill criteria

| # | It's dead if | Cheap test |
|---|---|---|
| K1 | In CX, the closing claim or a transcript reader is already reliable: AUC of 0.80 or more, or the reader calls under 10% of failed billable conversations resolved. Between 0.65 and 0.80, narrow to action outcomes | Study F on τ² ($0, running) |
| K2 | The invoices are honest: excess unheld outcomes are under 5% of billed outcomes or under $25k a year per buyer, or our flags miss 90% precision | The first 3 guaranteed audits |
| K3 | Nobody acts: 3 evidence packs win no credit or definition change, no buyer converts to continuous verification, or contracts forbid third-party audits | The dispute round (days 45–80), plus the outcome clauses in 20 prospects' contracts |

## 9. The strongest objection

**"It's a feature. Zendesk already has an LLM verify each resolution, Fin deducts customers who come back, and vendors will tighten their definitions when buyers complain. Why would a vendor let a two-person startup control its revenue count?"**

1. **Vendors grade themselves with signals that failed in our data.**
   - The agent's word is at chance (0.50).
   - On a new deployment, more assurance means more failures (AUC 0.61; E4).
   - Ranking review by the agent's word catches fewer failures than random review (15% vs 20%).
   - A frontier reader, which is how LLM-verified billing works, passes 3 in 10 failures (0.71–0.74). Directionally, it passes more of the strongest systems' failures: 40% vs 25% (p≈0.09; a powered test is running).
   - A reader plus the system's track record stops at 0.78.
2. **The vendor can't see outcomes.** Repeat contacts on other channels, refunds, chargebacks and churn sit in the buyer's systems. Fin's documented deduction covers only returns to "the same conversation."
3. **A vendor-wide fix can't close an error that varies by deployment.**
   - At equal capability, the same model's false-assurance rate moves 11–17pp across harnesses.
   - Higher effort raised capability by 9.5pp and false assurance by 14.8pp at once (D3).
   - A product's record elsewhere predicts a deployment at only 0.50–0.54 (E2).

   So the error must be measured per deployment, by whoever sees the outcomes.
4. **Advertising already settled this.** Publishers also counted their own impressions, and buyers still made a third-party count controlling. DoubleVerify and IAS were each valued near $2B in their 2025–26 sales. A vendor confident in its outcomes gains from ending the "endless debate," and will co-sign our count as a sales asset.
