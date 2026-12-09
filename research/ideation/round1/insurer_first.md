# Afterproof: experience rating for AI agent deployments

*Round 1, risk-bearer lens. Numbers come from RESULTS.md unless marked; "fNN" cites `research/landscape/NN-*.md`. Revised after E2/E3 showed that reliability is local.*

## 1. Pitch, name, tagline

**One line:** Afterproof turns the outcome history of each deployed coding agent (agent × repository) into a portable experience mod, which self-insured engineering teams use to route review and underwriters and warranty providers use to price. The history comes from systems the agent cannot write to.

**Brand:** **Afterproof.** The name says the proof arrives after the claim, and underwriters will hear "proof of loss" in it. afterproof.com was parked and for sale on 2026-12-09. We still owe a USPTO knockout search in classes 9, 36 and 42.

**Tagline:** *Underwrite the record, not the report.*

## 2. The insight

Insurance prices a risk in two ways: a **manual rate** for its class, and an **experience mod** built from the insured's own loss history. Every signal AI underwriters use today is either a manual rate or the applicant's own statement: a model error rate (Munich Re aiSure), a product certificate (AIUC-1), a technical review (Armilla), or the agent's own "done". Our data says the applicant's statement is noise, the manual rate is weak, and the insured's own experience is the signal.

1. **The applicant's statement is noise.** We ran 52 deployed systems on 221 fresh 2026 tasks, 27,348 runs in all. A confident "done" predicts the hidden tests at within-task AUC **0.50**. Pass rates are flat across stated assurance: 40.0% "complete and verified", 40.9% unverified, 41.8% with caveats.
   - In 145k production PRs, "tests pass / verified" comes with *more* human-reported failures: +1.8pp on a 10.3% base, and 22.6% vs 14.2% on blind labels.
   - **11.4%** of those PRs get feedback that directly contradicts the claim.
2. **Reading the work is a weak instrument.** Blind frontier AI reviewers reach AUC 0.71–0.74 on fresh tasks, against 0.97 on memorization-prone SWE-bench. They still pass about 3 in 10 failed completions.
3. **The manual rate barely transfers.** In production we trained on PRs before October 2025 and tested after. A deployment's own track record predicts its next PR at AUC **0.72–0.77**. The same agent product's record in other repositories reaches only **0.50–0.54**, and **0.52–0.53** at cold start. First-PR merge rates by product span just 50–64%. Which agent you buy matters far less than how it behaves in your codebase.
4. **Experience persists and pays.** Across 2,588 deployments, early and late failure rates correlate at r=0.47 (merge rates at r=0.65).
   - Reviewing the riskiest 20% of agent PRs, ranked by deployment record, catches **44%** of human-reported failures, 2.2× random.
   - Ranking by the agent's own assurances catches 15%, worse than random.
   - On benchmark tasks, false assurance is a stable trait: split-half reliability 0.92/0.94, 0.88/0.94 net of capability, and r=0.93/0.81 into later months.
5. **Configuration changes break experience.** On identical tasks:
   - Opus 4.8 in Claude Code vs Junie: +11.6pp false assurance at 59% vs 60% resolve.
   - Opus 4.8 at xhigh vs low effort: +9.5pp resolve *and* +14.8pp false assurance.
   - GPT-5.6-sol vs GPT-5.5 in the same harness: +9.1pp false assurance and −9.3pp resolve.

   A deployment that switches model, harness or effort is partly a new risk. Every deployment that auto-upgrades shifts on the same day, a small version of Aon's "10,000 losses at once" (f08 §1.2).

**What this rules out, and the pivot.** My first draft rated agent *systems* and sold vendors a product-level record. E2 kills that, because a product's record carries almost no information for a specific buyer. The pivot stays inside the lens:
- Rate each **deployment** from its own outcomes, as workers' comp experience rating does.
- Pool data across customers only for the jobs pooling can do: cold-start class rates, credibility weights, persistence and change factors.

Records also rank deployments, not PRs: inside one repository they don't order individual PRs (AUC ≈ 0.50). That makes the record a pricing signal for risk units, which is what risk-bearers buy.

## 3. Wedge: experience ratings for self-insured coding-agent fleets

**Why coding.**
- Exposure is countable as merged agent PRs.
- Agents can be identified from bot authors and co-author trailers, as in the AIDev data behind Study E.
- Outcomes sit in systems of record the agent cannot edit.
- Coding was $4.0B of 2025 enterprise GenAI spend (f11 §6).

**Insurers: channel or buyer?** In 2026 insurers are a channel and the eventual standard-setter, not the first cheque:
- No insurer has asked for this metric (f00 §6).
- Coalition attaches AI output-error cover at no extra premium (2 Dec 2026).
- Commercial rates fell in Q3 2026 for a ninth straight quarter (f08 §1.3).

Underwriters do ask for measured rates. Armilla prices "a known error rate the insured can evidence and control… A measured rate is an underwritable one." AIUC's catastrophe model gets its probabilities from AI forecasters and lists "Ground the model in data from past losses" as future work.

| Underwriting input | Can two people supply it in 90 days? |
|---|---|
| Exposure: merged agent PRs per deployment | Yes, free from git history |
| Frequency per 1,000 PRs: reverts within 30 days, SZZ-attributed fix-ups within 14 days, main broken after merge, human-reported failures | Yes, backfilled 12 months |
| Individual experience vs class | Yes: own record 0.72–0.77 vs class 0.50–0.54 |
| Severity in dollars | No. Proxies only: time to revert, blast radius, linked incidents |
| Claims | No. Needs an insurer partner |

**Who pays first: the self-insurer.** In coding, the risk-bearer today is the deployer. Agent failures land on its P&L as review hours, rework, reverts and incidents, mostly uninsured. It pays its premium in review time.

The buyer is the **Head of Platform Engineering**, who owns agent rollout and review policy, at a software company with 200–2,000 engineers. Target companies run two or more coding-agent products, and agents write over 20% of their merged PRs. The VP Engineering holds the budget, and the risk manager who buys tech E&O and cyber co-signs.

Why now:
- Review is now the mandatory premium. 63% of large US firms require human validation of agent output, up from 22% a year earlier (f11 §5).
- Teams that fast-track "tests pass" PRs select against themselves: routing by the agent's word is worse than random (E3).
- Agents with write access now cause SEV-level losses. A Cursor agent deleted PocketOS's production database and its backups in about 9 seconds (April 2026, f11 §1B).
- Free AI cover like Coalition's gets repriced at renewal, and an insured with a portable record negotiates from strength.

**First product: the Experience Study.** An open-source GitHub Action runs in the customer's CI. It backfills 12 months of agent PRs from git and CI history and exports only derived counts. For each deployment it reports:
- exposure and failure frequency, with confidence intervals;
- a credibility-weighted **mod**, where 1.00 is the class average and Z = n/(n+k), with k estimated from the pool;
- a review-routing list that ranks deployments by risk;
- change alerts when the deployment switches model, harness or effort;
- a broker-ready annual loss run.

On the code side:
- We keep `tq`'s claim extractor and verifier.
- We add a GitHub/CI adapter; `tq` ships only a SWE-agent adapter today.
- We replace its IQ-style `tq_normalize` (100 + 15z) with absolute frequencies, because absolute rates are what underwriters price (f08 §4.3).

**Price and unit** (list prices; willingness to pay is unproven):
- **$9,500** for the retrospective study.
- Then **$0.40 per merged agent PR** monitored, with a $1,500 monthly minimum, so the fee scales with exposure like a premium.

**Time to value:** the history already exists, so the study ships in 5 business days. The routing gain is measurable by day 30, as failures caught per reviewed PR against last quarter.

**Why two people can win it:**
- We hold the only published evidence: on 94,243 test PRs, record-based routing catches 2.2× random, and the agent's word does worse than random.
- "Don't trust us, recompute us." The calculator is open source and the data never leaves their CI.
- Dev-tool vendors are paid by the deployer, so they won't issue a record meant for the deployer's insurer.

**Second payer: the warranty channel.**
- Armilla's warranties are "contractual liability insurance sitting behind the guarantee an insured gives its own customer". They respond "when an agreed KPI is missed".
- Munich Re aiSure prices performance guarantees on error rates with a "parametric-like trigger" (f08 §1.1).

A fixed payout leaves one unknown, breach frequency, and a deployment's own record predicts it. Because cold start is near chance (0.52–0.53), a vendor's guarantee can attach only after a probation period of own history, priced per deployment. We act as the neutral calculation agent, since an insured that computes its own trigger is a moral hazard.

## 4. Why VC-backed companies aren't doing this

Insurance-grade agent risk scoring is the landscape's thinnest column, with no company at Yes and two at Partial (f12 §5). Every company below sells a manual rate, a detector or lab data. None keeps portable deployment experience.

- **AIUC** ($55M; NFDG, Ribbit) certifies *products* against 1,000–5,000 synthetic scenarios, quarterly and pass/fail. Its methodology never mentions production logs. Its coding controls cover secrets and sandboxing, not false success claims (f08 §1.1, §5).
  - The overlap is real: the same buyers, an insurance arm and logging mandates (E015.2/E015.4). f08 calls it "one product decision away".
  - We would rather feed its catastrophe model than compete with its certificate.
- **Armilla** ($4.5M seed; Chaucer and Convex capacity) already sells KPI-triggered warranties, the structure we need. It underwrites on technical review, a litigation database and client-supplied metrics (f08 §1.4). Its year-one review names no coding-agent line.
  - The overlap is highest here. Armilla is the partner we most need and the one best placed to copy us.
  - Our defense is neutral calculation across competing MGAs.
- **Arena** (~$450M raised, $3.1B) ranks 27 *models* from ~90K sessions on its own platform, for the labs it ranks (f00 §2). E2 says product-level rankings tell a specific buyer little.
- **Judgment Labs** ($32M) ships per-tenant detectors such as "Claimed unfinished action" and "Fixes Without Evidence", with no cross-customer norms (f12 §2).
- **Braintrust** ($80M Series B) sells evals and trace lakes paid for by the deployer. Whether it may pool data across customers is UNVERIFIED (f00 §8).
- **Patronus** ($50M Series B) has become a lab-facing behavioral research lab building synthetic environments (f12 §4).
- **Mechanize, SF Data and Scale** sell environments and data to labs. SF Data "sells traces, not verdicts" (f06 §0); Scale's MASK is synthetic (f00 §2).
- **Transluce** (nonprofit) found overselling in 34.7% of real coding sessions, but warns that cross-model comparison is "not reliable" (f12 §2).

Not in our files: **DX** and **Faros AI** already track AI code "by commit, PR, team, agent, and repo" for productivity and ROI (their homepages, 2026-12-09). They hold per-deployment data and could compute a track record tomorrow. Because the deployer pays them, they don't sell an independent rating that third parties can rely on. They are likely data furnishers or acquirers.

## 5. Moat and compounding

**What accumulates:**
1. **Experience files** per deployment, with the configuration (model, effort, harness version) captured at run time. Git doesn't store configuration, so a later entrant can't reconstruct which setup produced which outcome.
2. **Credibility, persistence and break factors**, estimated across thousands of deployments:
   - how many PRs it takes before a deployment's own experience outweighs its class;
   - how fast experience decays (r=0.47 for failures, 0.65 for merges);
   - how much a configuration switch resets it (the 9–20pp shifts in D3).

   These hold across customers even though product averages don't.
3. **A class plan for cold start**: which observable features predict a new deployment's rate. Candidates are language, test coverage, CI strictness, repo size and harness configuration. E2 lists "matching similar deployments" as an open question, and K3 tests it.
4. **Breaches and claims** from the warranties we calculate, which will be the category's first loss data.

**Where norms come from:** the class plan and the credibility tables, never product leaderboards. A mod only means something relative to a pooled class, and every new deployment improves the pool.

**Why it's hard to copy:**
- An insurer quoting new business, or a vendor warranting a new customer, needs history from before the relationship began. Only a neutral third party holds it. That is why NCCI computes workers' comp mods that follow the employer from carrier to carrier, and why ISO and CLUE exist.
- Per-tenant vendors are paid to keep customers apart, and a record the insured computes itself is a self-report.
- Once a mod or KPI is written into policy wordings and warranties, switching means re-pricing. FICO after Freddie Mac adopted it is the precedent (f08 §4.1).

## 6. Path to $100M+ ARR

1. **Self-insured coding fleets plus warranty calculation: about $5M ARR (2028).**
   - TAM logic: about 1% of coding-agent spend ($4.0B in 2025 and rising) is a $40M+ line from coding alone.
   - Vendor warranties add a calculation fee for each covered deployment.
2. **Insurer feed: about $30M ARR (2030).** Tech E&O and cyber applications will ask about agent use, as they now ask about MFA.
   - We sell carriers, MGAs, reinsurers and Lloyd's syndicates three things: portable mods per insured at quote and renewal, class rates, and an accumulation register showing exposure by model, harness and version across a book.
   - Estimate: 50 licensees at $300K, plus 100K agent-using insureds at $150 per pull, is about $30M.
   - Anchors: Verisk grew from ISO, formed in 1971 by consolidating property/casualty rating bureaus, to $3.07B of revenue in 2025. BitSight subscribers pay from a few thousand dollars to over $1M a year (f08 §4.1).
3. **Every agent with a system of record: $100M+ (about 2032).** We extend to customer-service agents (refunds, recontacts), data agents and infrastructure agents (cloud audit logs), and take calculation fees on parametric agent covers. Rough components:
   - 2,000 enterprises at $25K: $50M.
   - 50 risk-bearers at $500K: $25M.
   - 5% of a $500M agent-performance premium pool: $25M. That pool is about a tenth of Deloitte's $4.7B forecast for AI insurance in 2032.

## 7. 90-day plan ($0)

| Weeks | Milestone | Seed evidence |
|---|---|---|
| 1–3 | Add a GitHub/CI adapter to `tq` and ship the open-source Action: attribution, exposure, outcomes (reverts, SZZ fix-ups, main breaks, human-reported failures), the credibility mod and the routing list. It runs in the customer's CI | An instrument that clears security review without SOC 2 or data custody |
| 2–6 | Replicate E2/E3 on a free-API sample of public PRs from April–November 2026. Publish *Deployment Experience Rating v0* with credibility tables, a dispute channel and a rating-variable memo written to ASOP 12 (risk classification). Run the K3 class-plan test | An out-of-sample replication; the first public credibility table for agents |
| 3–8 | Interview 25 underwriters: Armilla, Munich Re aiSure, Testudo, AIUC, Coalition, five Lloyd's syndicates and three broker cyber practices. Co-write a mod spec and a per-deployment warranty KPI | An MGA letter of intent naming the mod or index, or a documented no |
| 4–10 | Sign 5 design partners, each running two or more agent products with over 20% of PRs agent-authored. Two buy the $9.5K study | $19K of revenue and a measured routing lift on private data |
| 6–12 | Structure one warranty pilot: a vendor, an MGA and one customer deployment past probation | A three-party term sheet |
| 8–13 | Link incidents at 2 partners and back-test K1 on public repos | First severity proxies; a first answer on whether the record predicts severe outcomes |

## 8. Kill criteria

One kill criterion has already fired. My first draft assumed product-level records transfer across buyers, and E2 shows they don't (0.50–0.54). So we moved from rating systems to rating deployments. Three remain:

| Finding that would kill it | Cheap test |
|---|---|
| **K1. Experience doesn't predict severe outcomes.** | Free. Use SZZ to attribute later regressions, hotfix releases and bug-labelled issues to public agent PRs. Kill if April–June deployment failure rates don't rank July–September severe outcomes at Spearman ≥0.3, or if the link vanishes under repo-level controls. |
| **K2. Underwriters won't use an outside record.** | Send the mod spec to 10 underwriters. Kill if none signs a letter of intent or pricing pilot within 60 days, or if all insist on in-house metrics or call claims too thin for any metric (f08 §6, H1). |
| **K3. No class plan, so no compounding.** | Free, on data in hand. Across 2,588 deployments, test whether cold-start features beat product averages (0.52–0.53). Kill the bureau thesis if nothing reaches 0.60. Without a class plan, pooling adds only credibility factors, and we become a calculation-agent service rather than a venture-scale bureau. |

## 9. The strongest objection

*"Your own data says reliability is local. The signal is each deployment's own history, which the deployer already owns and any per-tenant tool can compute in an afternoon. Product averages don't transfer, so there's no network effect. And you have no loss data. This is a dashboard, not a bureau."*

**Rebuttal:**
1. **The predictor is easy; the rating is not.** Underwriters buy a rate they can defend: a credibility-weighted mod against a class, with persistence (r=0.47/0.65) and break rules for the 9–20pp configuration shifts. Those parameters can only be estimated across thousands of deployments. That is NCCI's business, not a dashboard's.
2. **Portability is the product.** An insurer quoting new business, or a vendor warranting a new customer, needs history from before the relationship began. A record the insured computes is a self-report, and our data shows self-reports are worthless: the agent's word routes review worse than random (15% vs 20%).
3. **Start where severity is contractual.** KPI warranties fix the payout, leaving frequency as the only unknown, and own experience predicts frequency at 0.72–0.77. Measured frequencies beat AIUC's AI-forecast probabilities.
4. **Value doesn't wait for insurers.** The self-insurer catches 2.2× the failures per review hour, using history it already has.
5. **The network effect is falsifiable.** K3 tests it, and we will publish the answer either way.
