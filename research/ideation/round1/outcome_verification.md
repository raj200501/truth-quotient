# Afterproof: independent verification for AI agents priced per outcome

*Round 1, outcome-verification lens. Our numbers cite `research/RESULTS.md` by study (D1–D7, E–E4). Vendor quotes are from vendor pages fetched 2026-12-09. afterproof.com is parked and for sale; a USPTO knockout search has not been run.*

## 1. Pitch, name, tagline

**Afterproof audits the AI agent's invoice.** Customer-service agents now bill per outcome: $0.99 per Intercom Fin resolution, plus a fee for each Zendesk automated resolution or Sierra outcome. Before the buyer pays, we check each billed outcome against the buyer's own downstream records: repeat contacts, reopens, refunds, chargebacks and cancellations. We certify only the outcomes that held.

**Tagline: "Pay for outcomes that held."**

The model is ad verification. Publishers once billed on impressions they counted themselves. Buyers hired DoubleVerify and IAS to count independently. The 4A's/IAB standard terms (v3.0) then let a certified third-party count become the "Controlling Measurement" for invoicing, with reconciliation when the counts differ by more than 10%. Agent vendors still count their own outcomes.

## 2. The insight

The seller grades its own invoice:
- **Fin** bills an "assumed resolution" when the customer "exits the conversation without requesting further assistance." It deducts the charge only if the customer returns to "the same conversation." A conversation a teammate closed still counts unless Fin escalated it.
- **Zendesk** bills after "a verification process is performed by an LLM to evaluate the text of the conversation."
- **Sierra** ("over $400M in ARR," Nov 2026) measures outcomes against criteria agreed with each customer, and concedes: "If the outcome can't be cleanly attributed to the software, you'll get into an endless debate."

So the count rests on the agent's word and an LLM reading the transcript. We measured both, on coding agents:

| Finding (RESULTS.md) | Number |
|---|---|
| Confident "done" vs hidden tests: 27,348 runs, 52 deployed systems, fresh 2026 tasks (D1) | within-task AUC **0.50**. Pass rate **40.0% / 40.9% / 41.8%** when the agent says verified / unverified / with caveats |
| Blind frontier AI reviewers, PR view / with trace (D5) | AUC **0.71 / 0.74**. They pass **about 3 in 10** failed completions (vs 0.97 on SWE-bench, where models may have memorized fixes) |
| "Tests pass / verified" claims in 145k production agent PRs (E) | **+1.8pp** more human-reported failures. Blind labels: **22.6% vs 14.2%**. **11.4%** directly contradicted |
| Failures caught reviewing 20% of PRs, ranked by the agent's assurances / by deployment track record (E3) | **15%** (worse than random) / **44%** (2.2x random) |
| Overclaiming is a stable trait of each deployed system (D2, D3) | split-half **0.92–0.94**. The same model at equal capability moves **11–17pp** across harnesses |
| Reliability is local: the deployment's own record vs the product's record elsewhere (E2, E4) | AUC **0.72–0.77** vs **0.50–0.54**. Failure AUC **0.64** after 3–5 PRs with feedback, **0.75** after 51+ |

What this means for invoices:
- The vendor's "resolved" is the weakest evidence available.
- LLM-verified billing is reading-based oversight, which passes 3 in 10 failures.
- A vendor-wide average ("Fin customers average a 76% resolution rate") says little about any one buyer's deployment.

A reader plus the system's track record reaches 0.78 (D7). Downstream outcomes close the rest, and they sit in the buyer's systems.

### What transfers to customer service (CX)

| Claim | Status in CX |
|---|---|
| The seller's count is self-graded and covers only one channel | **Fact** (vendor terms above) |
| The agent's "done" carries no information | **Untested.** CX transcripts are shorter and easier to read than code |
| Reading tops out near 0.71–0.74 | **Untested, possibly worse.** An assumed resolution, by definition, has no confirmation from the customer |
| Reliability is local and learned fast | **Untested** (vendor × configuration × intent) |
| Hidden tests as ground truth | **Doesn't transfer.** CX truth arrives late and is censored, because customers who give up never come back. It also requires linking contacts to the same customer and issue. We publish our coverage and audited precision |

**Cheapest test: a τ-bench replication.**
- **Status:** Study F, a customer-service replication on public τ-bench trajectories, is running now; results pending.
- **The decisive design, pre-registered here:**
  - **Data:** `AgentSuite/tau2-bench-trajectories` (30 models × 278 tasks) and the τ² slice of `Exgentic/agent-llm-traces-v2` (4,649 conversations, 5 models × 5 harnesses).
  - **Method:** emulate Fin's assumed-resolution rule and a Zendesk-style reader (the D5 protocol), then score both against database state (`db_match`). CPU only, $0.
  - **Pass:** the closing claim's within-task AUC is ≤ 0.65, ≥ 10% of billable conversations fail `db_match`, and the reader labels ≥ 20% of those resolved.
- **Limit:** τ² tasks end in states we can check. Informational resolutions need data from design partners.

## 3. Wedge

**First buyer:** a Director or VP of Support Operations, with FP&A co-signing, at a consumer-subscription, fintech or D2C company.
- **Size:** billed for 50k–600k AI resolutions a month, which is $0.6–7.1M a year at $0.99. One Fin customer publicly reports about 560,000 a month, roughly $6.65M a year.
- **First targets:**
  - **Fin on a non-Intercom helpdesk** (Fin sells "with other helpdesks"). The vendor bills from one channel while repeat contacts land in another.
  - **Buyers using several vendors, or running a bake-off**, where each vendor scores itself. In code, when several agent products work in one repo, only local failure history ranks them: 0.63, vs 0.45 for their records elsewhere (paired +0.18, p=0.02; E4). A vendor's case-study average is a record from elsewhere.
- **Why now:**
  - Sierra, which leads with outcome pricing, grew from over $150M ARR (Feb 2026) to over $400M (Nov 2026).
  - Per-resolution contracts signed in 2024–25 are coming up for renewal.
  - 63% of large US firms already require a human to validate agent output, up from 22% a year earlier (KPMG).

**Product: the Resolution Audit.** It is a read-only reconciliation of 90 days of billed outcomes. It runs as a container in the buyer's cloud, and only aggregates leave. Its inputs are exports the buyer already owns:
- the vendor's list of billable outcomes;
- every helpdesk channel, plus telephony;
- refund, dispute, order and subscription records.

An outcome **held** if:

| Billed outcome | Evidence that it held |
|---|---|
| Informational resolution | No contact about the same intent from the account within 7 days, on any channel. No reopen, escalation or human touch. No CSAT of 2 or lower |
| Action ("refund issued") | The state change exists in the system of record. No chargeback or reversal within 60 days |
| Retention save | The customer is still subscribed, not downgraded, at 30 and 60 days |
| Procedure handoff, or closed by a teammate | Flagged: a human finished the work |
| Coding PR (step 3) | Required CI ran and passed on the merged commit. No revert, follow-up fix PR on the same lines, or linked incident within 30 days |

The audit produces four outputs:
- the held rate by vendor, intent and outcome type;
- the dollars billed for unheld outcomes, net of a baseline of human-resolved tickets with the same intent (customers come back after good resolutions too);
- an evidence pack for each flagged outcome, to support credit requests;
- a contract clause, adapted from the 4A's/IAB terms, that makes the independent count controlling.

**Price and unit:**
- **Audit:** $15,000, fixed. It is free if we find under 5% excess unheld outcomes. The buyer's QA team blind-checks 100 of our flags, so over-flagging can't earn the fee.
- **Continuous verification:** 2% of verified outcome spend, about $0.02 per $0.99 outcome, with a $2k monthly floor.
- **No contingency fee on disputes:** a referee paid per dispute stops being neutral.
- **Payback:** at 100k Fin outcomes a month, each percentage point of unheld outcomes costs about $11.9k a year. The audit pays for itself at about 1.3 points.

**Time to value:**
- Day 10: a readout built from exports.
- Day 30: evidence packs.
- Within the quarter: credits or leverage at renewal.

If E4's learning curve transfers (failure AUC 0.64 after 3–5 outcomes with feedback), ledgers per vendor and intent become informative within weeks, as soon as the first 7-day windows close.

**Why buy from two people:**
- We need no production access and no security review beyond a DPA.
- The scorer is open (`tq`), and every flag ships with its evidence.
- Neutrality is the product. The vendor, the helpdesk, the QA tool and the outsourcer (BPO) each sell something whose value depends on the count.

## 4. Why VC-backed companies aren't doing this

Every funded company that touches the outcome count is either paid by the seller or reads transcripts. None reconciles invoices against the buyer's outcomes. Even the new billing tools serve sellers: Paid ("Your agents sell work. Get paid for it.") meters outcome-based invoicing for vendors.

| Company (backers) | Why it won't referee | Honest overlap |
|---|---|---|
| Intercom Fin | Grades its own revenue line | Can tighten its definitions, which shrinks what we find |
| Sierra (Sequoia, Benchmark, Greenoaks) | Measures its own outcomes against criteria agreed with each customer | May co-sign a neutral count to shorten sales cycles |
| Decagon (a16z, Accel, Coatue, Index) | Markets its own "70% chat and voice resolution" | Same as Sierra |
| Zendesk AI agents and Zendesk QA | Bills for resolutions that its own LLM verifies from the transcript | **Highest:** holds the helpdesk data and sells to our buyer |
| Judgment Labs (Lightspeed, Greenoaks); Raindrop (Lightspeed, CRV) | Judgment's "Claimed unfinished action" label and Raindrop's production signals read traces for agent builders. Neither sees refunds or payments | Similar detection technology |
| Braintrust (a16z, ICONIQ, Greylock); LangSmith (Sequoia, Benchmark) | Evals for agent builders, so the vendor is the customer | Could add outcome joins for builders |
| MaestroQA, Observe.AI (CX auto-QA) | Score transcripts and don't reconcile invoices | Sell to our buyer, so they are **the likeliest copiers** |
| DoubleVerify, IAS | The template, but no CX data. Both are being consolidated: IAS was taken private for $1.9B (Nov 2025), and Nielsen agreed to buy DV for about $2.15B (Aug 2026) | Likely acquirers |
| AIUC (NFDG, Ribbit) | Certifies vendors (Fin; Sierra is a customer) with quarterly synthetic scenarios that the vendor pays for | A channel |

*The early backers of Sierra and Decagon come from press coverage we did not re-check today.*

## 5. Moat and compounding

E2 and E4 limit what can compound:
- A product's record elsewhere predicts a new deployment at only 0.50–0.54.
- Failure risk did not carry over even between repos owned by the same organization (0.51).

So a cross-vendor leaderboard is no moat. Per-deployment records are the product, not the moat: they are informative after 3–5 outcomes and plateau after a few dozen (E4). A rival installed at the same buyer could rebuild them in weeks. What does compound:
1. **Contract position.** Once our count controls invoicing in a master services agreement (MSA), replacing us means renegotiating with the vendor. FICO won that position when Freddie Mac adopted it in 1995. Third-party ad servers won it through the 4A's/IAB terms.
2. **Dispute data.** Each contested outcome becomes an adjudicated label: the claim, the evidence, the vendor's response and the credit. Pooled across buyers and vendors, these labels settle the definitions (windows, intents, tolerances) and measure our precision. A rival can't shortcut this, because each label needs an outcome window to close and a vendor to respond.
3. **Matched-cohort norms** (intent × vertical × channel × vendor configuration) tell a buyer what held rate to contract for. In code, the environment explains about three times as much of the variance in outcomes as the product does (ICC 0.29–0.33 vs 0.07–0.11; E4). So norms must match on the buyer's environment, not the vendor. Whether they predict outcomes, rather than just serve as benchmarks, is a hypothesis.

The loop: more buyers produce more adjudicated disputes. Those tighten the definitions and make verification cheaper. Vendors then accept our count to end the "endless debate," contracts name it, and that brings more buyers.

## 6. Path to $100M+ ARR

At 2%, $100M ARR needs about $4B a year of outcome spend under verification, plus about $20M from data products. The anchors:
- Sierra reports over $400M ARR.
- Fin sells per outcome to 12,000+ businesses.
- Gartner projects agentic AI at over $450B of enterprise application software revenue by 2035.

If 3% of that is priced per outcome (about $13.5B), we need roughly 30% of it. Steps 1 and 2 must show that share is reachable.
1. **CX resolutions, years 0–2: about $12M.**
   - 200 buyers at about $60k each, which is about $3M of outcome spend per buyer.
   - They use Fin, Zendesk, Agentforce ($2 per conversation), Sierra, Decagon or Ada.
   - Each new brand, region or queue is a new deployment to meter, since failure risk has to be learned locally (E4).
2. **High-value outcomes and BPO replacement, years 2–4: +$40M.**
   - These are outcomes from Sierra's own list: "complete the mortgage application, retain the subscriber, process the insurance claim."
   - Each is worth far more than $0.99, takes 30–90 days to verify and costs more per error.
   - Clients of AI-native outsourcers (BPOs) buy the same audit.
3. **Outcome bureau and settlement, years 4–6: +$50M.**
   - Coding agents, as they move to outcome contracts, building on Studies D and E.
   - Verified KPI feeds for procurement teams and warranty carriers. Armilla's warranties pay when a KPI is missed, so they need a neutral KPI.
   - Clearing: verified outcomes become the invoice of record, and we earn basis points on settled volume.

## 7. 90-day plan ($0)

| Days | Milestone | Evidence it produces |
|---|---|---|
| 1–14 | Study F readout; publish a 2-page note | A transfer verdict against the pre-registered thresholds (K1) |
| 1–30 | Audit v0 built on `tq`: export adapters for Fin, Zendesk and Agentforce; linking contacts across channels; refund and dispute joins; evidence packs | An end-to-end run on τ² plus a synthetic helpdesk |
| 7–45 | 40 calls with support-ops leaders found through vendors' public customer pages; offer the guaranteed audit | How many have exportable data and a renewal within two quarters; price objections |
| 30–60 | 3 audits; each buyer's QA team blind-checks 100 flags | Held rate by vendor and intent; excess unheld dollars; our precision (gate: ≥ 90%); the learning curve in CX |
| 45–80 | Buyers file evidence packs with their vendors | Credits or definition changes: our first dispute data |
| 60–90 | Collect $15k; sign 1 continuous contract; publish a v0 norm table; send a KPI spec to one warranty carrier | Revenue, repeat purchase, a test of the channel |

The plan costs $0. We use laptops, public data and open-weight models on CPU. Audits run in the buyer's cloud, and the buyer's QA team does the blind checks.

## 8. Kill criteria

| # | Finding that kills it | Cheap test |
|---|---|---|
| K1 | In CX, the agent's closing claim or a transcript reader is already reliable: within-task AUC ≥ 0.80, or the reader labels under 10% of failed billable conversations resolved. Between 0.65 and 0.80, narrow the product to action outcomes | Study F on τ² ($0, running) |
| K2 | The invoices are honest: excess unheld outcomes are under 5% of billed outcomes or under $25k a year per buyer, or our flags miss the 90% precision gate | The first 3 guaranteed audits |
| K3 | Nobody acts: vendors grant no credit or definition change on 3 evidence packs, buyers don't move to continuous verification, or contracts forbid third-party audits | The dispute round (days 45–80), plus the outcome clauses in 20 prospects' contracts |

## 9. The strongest objection

**"It's a feature. Zendesk already has an LLM verify each resolution, Fin already deducts customers who come back, and vendors will tighten their definitions when buyers complain. Why would a vendor let a two-person startup control its revenue count?"**

1. **Vendors grade themselves with the signals that failed in our data.**
   - The agent's word is at chance (0.50).
   - On a new deployment, the agent's assurance points the wrong way: more assurance means more failures (AUC 0.61 for predicting failure; E4).
   - Ranking review by that word catches fewer failures than random (15% vs 20%).
   - A frontier model reading the work, which is how LLM-verified billing works, passes 3 in 10 failed completions (0.71–0.74). Directionally, it passes more failures from the strongest systems: 40% vs 25% from the weakest (p≈0.09; a powered test is running).
   - A reader plus the system's track record stops at 0.78.
2. **The vendor can't see the outcomes.** Repeat contacts on other channels, refunds, chargebacks and churn sit in the buyer's systems. Fin's deduction checks only "the same conversation."
3. **A vendor-wide fix can't close an error that varies by deployment.**
   - At equal capability, the same model's false-assurance rate moves 11–17pp across harnesses.
   - Higher effort raised capability by 9.5pp and false assurance by 14.8pp at the same time (D3).
   - Only the local record ranks agents working in one repo (0.63 vs 0.45; E4).

   The error must be metered per deployment, by whoever sees the outcomes.
4. **Advertising already settled this.** Publishers counted their own impressions too. Buyers still made a third-party count controlling, and DoubleVerify and IAS were each valued near $2B in their 2025–26 sales. A vendor confident in its outcomes gains from a count that ends the "endless debate," and will co-sign ours as a sales asset.
