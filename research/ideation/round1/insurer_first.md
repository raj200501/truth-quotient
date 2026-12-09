# Afterproof: experience rating for AI agent deployments

*Round 1, risk-bearer lens. Numbers come from RESULTS.md unless a landscape file is cited ("fNN" = `research/landscape/NN-*.md`). Rewritten after E2–E4 showed that reliability is local.*

## 1. Pitch, name, tagline

**One line:** Afterproof is the experience-rating bureau for AI agents. It turns each deployment's outcome history (agent × repository × configuration), drawn from records the agent can't write to, into a credibility-weighted, portable mod. Self-insured engineering orgs use the mod to route review, and underwriters use it to price.

**Name:** *Afterproof*: proof that arrives after the claim, echoing "proof of loss". afterproof.com was parked and for sale on 2026-12-09. A USPTO knockout search (classes 9, 36, 42) is pending.

**Tagline:** *Underwrite the record, not the report.*

## 2. Insight: experience rating, not manual rating

Insurers price a risk with a **manual rate** for its class, then adjust it by an **experience mod** from the insured's own losses, weighted by credibility. Every signal AI underwriters use today is a class rate, a test or the applicant's own report (f08 §0, §1.4): model error rates, product certificates, technical reviews, client metrics, litigation data. Our data says experience should carry the weight.

1. **The applicant's word is noise, or worse.**
   - On 221 fresh 2026 tasks (52 systems, 27,348 runs), a confident "done" predicts the hidden tests at within-task AUC **0.50**.
   - In 145k production PRs, "tests pass" assurances come with **+1.8pp** more human-reported failures (base 10.3%; on blind labels, 22.6% vs 14.2%). 11.4% are directly contradicted.
   - For a new deployment, the agent's assurance is the strongest failure signal, and it points the wrong way (AUC 0.61).
2. **The class rate is thin.**
   - The product explains about 10% of the variance in deployment outcomes (ICC 0.07 for failures). The repository explains about 30%, and noise 11–28%. The rest belongs to that product in that repo.
   - A product's record elsewhere predicts a deployment's next PR at 0.50–0.54. Failure risk doesn't carry over even between one owner's repos (0.51).
3. **Experience is strong, and it becomes credible fast.**
   - A deployment's own record predicts its next PR at **0.72–0.77** (trained before October 2025, tested after).
   - Failure AUC is 0.57 after 1–2 PRs with feedback, 0.64 after 3–5, 0.68 after 6–10 and 0.73–0.75 after a few dozen. That is an empirical credibility curve.
   - Early and late failure rates correlate at r=0.47 across 2,588 deployments.
4. **Experience pays now.**
   - Reviewing the riskiest 20% of agent PRs by deployment record catches **44%** of human-reported failures, 2.2× random (n=94,243). Ranking by the agent's word catches 15%, worse than random.
   - Between agents sharing a repo, local records rank whose PR will draw a failure report at **0.63**. Records elsewhere give 0.45 (paired +0.18, p=0.02).
5. **Configuration changes break experience.**
   - False assurance is a stable trait of the configured system: split-half reliability 0.92/0.94, 0.88/0.94 net of capability, and r=0.93/0.81 into later months.
   - Configuration sets the trait. Opus 4.8 in Claude Code vs Junie adds 11.6pp of false assurance at 59% vs 60% resolve. Going from low to xhigh effort adds 9.5pp of resolve *and* 14.8pp of false assurance.
   - One vendor upgrade shifts thousands of deployments at once, a small case of Aon's "10,000 losses at once" (f08 §1.2).

**What this ruled out.** My first draft rated agent *products* for vendors, and E2 and E4 rule that out. Staying within the lens, we rate the **deployment**, as workers' comp rates the employer. We pool data only for cold-start class plans, credibility factors and break factors. The loss variable is failures, not merges, because merge habits belong to reviewers: any product's record with the same owner predicts merges at 0.64.

## 3. Wedge: experience studies for self-insured coding-agent fleets

**Why coding:** exposure is countable as merged agent PRs. Agents can be identified from bot authors and co-author trailers, as in AIDev, Study E's dataset. Outcomes sit in git, CI and trackers the agent can't edit. And coding was $4.0B of 2025 enterprise GenAI spend (f11 §6).

**Insurers are the channel, not the first cheque.** No insurer has asked for this metric (f00 §6). Coalition now adds AI output-error cover at no extra premium, in a market whose rates fell for a ninth straight quarter (f08 §0, §1.3). Yet underwriters want measured rates:
- Armilla calls its job "pricing a known error rate the insured can evidence and control… A measured rate is an underwritable one."
- f08 calls the client-supplied metrics in use today "self-reported and non-standard, so not comparable across insureds" (§1.4).
- AIUC's catastrophe model runs on AI forecasters and lists "Ground the model in data from past losses" as future work.

| Underwriting input | Two people, 90 days? |
|---|---|
| Exposure: merged agent PRs per deployment | Yes, from git |
| Frequency per 1,000 PRs: reverts, SZZ fix-ups, broken main, failure reports | Yes, 12-month backfill |
| Experience vs class, with credibility | Yes: 0.72–0.77 vs 0.50–0.54 |
| Severity in dollars | Proxies only: time to revert, blast radius, incidents |
| Claims | No. Needs a partner insurer |

**First payer: the self-insurer.** The deployer carries coding-agent risk today, mostly uninsured. It pays in review hours, rework, reverts and incidents.
- **Buyer:** the Head of Platform Engineering, who owns agent rollout and review policy, at a software company with 200–2,000 engineers. The company runs two or more coding-agent products, and agents write over 20% of its merged PRs. The VP Engineering signs, and the risk manager who buys tech E&O co-signs.
- **Their question:** "Which agent do we trust in which repo, and how much review does each need?" Only their own history answers it (0.63 vs 0.45).
- **Why now:** 63% of large US firms require human validation of agent output, up from 22% a year earlier (f11 §0).

**Product: the Experience Study.** An open-source GitHub Action backfills 12 months of agent PRs inside the customer's CI and exports only derived counts. For each deployment it reports:
- exposure and failure frequency;
- a credibility-weighted **mod** (1.00 is the class rate; Z = n/(n+k), with k fit on the pool), rolled up to an org-level mod;
- a review-routing policy and a broker-ready loss run;
- break alerts when the model, harness or effort changes.

It reuses `tq`'s claim extractor and verifier, adds a GitHub/CI adapter, and swaps the IQ-style `tq_normalize` (100 + 15z) for absolute frequencies (f08 §4.3).

- **Price:** $9,500 per retrospective study, then $0.40 per merged agent PR monitored, with a $1,500 monthly minimum. The fee scales with exposure, like a premium. Willingness to pay is unproven.
- **Time to value:** 5 business days, since the history already exists. The routing lift is measurable by day 30, and a new deployment earns a usable mod within 5–10 PRs with feedback.
- **Why two people can win:** we hold the only published evidence (94,243 test PRs). The calculator is open source, and the data stays in the customer's CI. And we are neutral, since a vendor can't rate its own agent.

**Second payer: per-deployment warranties.** Armilla's warranties are "contractual liability insurance sitting behind the guarantee an insured gives its own customer", paying "when an agreed KPI is missed". Munich Re's aiSure prices guarantees on error rates with a "parametric-like trigger" (f08 §1.1).
- With the payout fixed, breach frequency is the only unknown.
- A vendor's warranty is mostly a bet on the customer's repo, which carries about 30% of the variance against 10% for the product.
- So guarantees should attach per deployment after about 10 PRs with feedback (AUC 0.68), priced on the mod, with Afterproof as the neutral calculation agent.

## 4. Why VC-backed companies aren't doing it

Insurance-grade agent risk scoring is the landscape's thinnest column: no company scores Yes and two score Partial (f12 §5). Everyone below sells a class rate, a detector or lab data. None keeps portable deployment experience.

- **AIUC** ($55M; NFDG, Ribbit) certifies *products* against 1,000–5,000 synthetic scenarios, quarterly and pass/fail. Its methodology never mentions production logs, and its coding controls don't test false success claims (f08 §0, §5).
  - The overlap is real: the same buyers, an insurance arm and logging mandates (E015.2/E015.4). f08 calls it "one product decision away".
  - We would rather feed its catastrophe model than fight its certificate.
- **Armilla** ($4.5M seed; Chaucer, Convex) already sells KPI warranties, underwritten on technical review, litigation data and client metrics (f08 §1.1, §1.4). Its year-one review names no coding-agent line.
  - It is the partner we most need and the one best placed to copy us.
  - Our defense is neutrality across competing MGAs.
- **Arena** (~$450M raised, $3.1B valuation) ranks 27 *models* from ~90K sessions on its own platform, for lab customers (f00 §2, f06 §7). E2 and E4 show that product rankings tell a buyer little.
- **Judgment Labs** ($32M) ships per-tenant detectors ("Claimed unfinished action", "Fixes Without Evidence") with no cross-customer norms (f12 §2).
- **Braintrust** ($80M Series B) sells evals and trace lakes paid for by the deployer. Its right to pool data across customers is UNVERIFIED (f00 §8).
- **Patronus** ($50M Series B) now calls itself "A behavioral research lab for AI" and builds environments (f12 §4).
- **Mechanize, SF Data and Scale** sell environments and data to labs. SF Data "sells traces, not verdicts" (f06 §0), and Scale's MASK is synthetic (f00 §2).
- **Transluce** (nonprofit) found overselling in 34.7% of real coding sessions but calls cross-model comparison "not reliable" (f12 §2).

**Not in our files: DX and Faros AI.** DX tracks AI code "by commit, PR, team, agent, and repo". Faros lets teams "evaluate coding tools and models on their own engineering work" (homepages, 2026-12-09).
- Either could compute deployment records tomorrow.
- But the deployer pays them, so to an underwriter their numbers are the insured's own report.
- They are likely data furnishers or acquirers. They become the main threat if K2 finds that underwriters accept insured-computed metrics.

## 5. Moat and compounding

**What accumulates:**
1. **Experience files** for each deployment, with configuration fingerprints (model, effort, harness version) captured at run time. Git doesn't store these, so no later entrant can reconstruct which setup produced which outcome.
2. **The rating plan:** repo-level class factors, the credibility curve, persistence (r=0.47), break factors (D3's 9–20pp configuration shifts) and a cold-start assurance surcharge (PR claims predict failure at 0.61, read backwards). Our first curve came from public data, so it isn't the moat. Versions fit on private reverts, incidents and fingerprints are.
3. **Loss data:** breaches and claims from the warranties we calculate, the category's first.
4. **Adoption:** once a mod sits in policy wordings and warranties, switching means re-pricing. FICO after Freddie Mac's 1995 mandate is the precedent (f08 §4.1).

**Why it's hard to copy:**
- Insurers quoting new business and vendors warranting new customers need history from before the relationship, held by someone neutral. That is why NCCI computes workers' comp mods that follow the employer across carriers, and why ISO and CLUE exist.
- Per-tenant vendors are paid to keep customers apart, and insurers won't pool their books with rivals.

Norms come from the class plan and credibility tables, never from product leaderboards.

## 6. Path to $100M+ ARR

1. **Self-insured coding fleets plus warranty calculation: about $5M ARR (2028).** 1% of coding-agent spend ($4.0B in 2025 and rising) would be a $40M+ line from coding alone.
2. **Insurer feed: about $30M (2030).** Tech E&O and cyber applications will ask about agents the way they now ask about MFA.
   - Carriers, MGAs, reinsurers and Lloyd's syndicates buy portable mods at quote and renewal, class rates, and an accumulation register of exposure by model, harness and version across a book.
   - 50 licensees at $300K plus 100K insureds at $150 a pull comes to about $30M.
   - Anchors: BitSight subscribers pay from a few thousand dollars to over $1M a year (f08 §4.1). Verisk, which grew from ISO's 1971 consolidation of property/casualty insurance bureaus, reported $3.07B of revenue in 2025 (Wikipedia).
3. **Every agent with a system of record: $100M+ (about 2032).** We extend to customer-service agents (refunds, recontacts) and to data and infrastructure agents (cloud audit logs), and earn fees on parametric covers:
   - 2,000 enterprises at $25K: $50M;
   - 50 risk-bearers at $500K: $25M;
   - 5% of a $500M agent-performance premium pool: $25M. That pool is a tenth of Deloitte's $4.7B forecast for AI insurance in 2032 (f08 §1.3).

## 7. 90-day plan ($0)

| Weeks | Milestone | Seed evidence |
|---|---|---|
| 1–3 | Build a GitHub/CI adapter for `tq`; ship the open-source Action (attribution, exposure, outcomes, mod, routing) | Passes security review with no SOC 2 and no data custody |
| 2–6 | Replicate E2–E4 on public PRs from April–November 2026; publish *Deployment Experience Rating v0* (credibility curve, dispute channel, ASOP 12 rating-variable memo); run K3 | Out-of-sample replication; the first public credibility table for agents |
| 3–8 | Interview 25 underwriters (Armilla, Munich Re aiSure, Testudo, AIUC, Coalition, five Lloyd's syndicates, three broker cyber practices); co-write a mod spec and a warranty KPI | An MGA letter of intent naming the mod, or a documented no |
| 4–10 | Sign 5 design partners (2+ agent products, over 20% agent PRs); 2 buy the study | $19K of revenue; routing lift on private data |
| 6–12 | Set up one warranty pilot: a vendor, an MGA and one deployment past probation | A three-party term sheet |
| 8–13 | Link incidents to PRs at 2 partners; back-test K1 | First severity proxies |

## 8. Kill criteria

One has already fired: product records don't transfer (0.50–0.54), so we stopped rating products. Three remain.

- **K1. Experience doesn't predict severe outcomes.** Human failure reports partly measure how vigilant reviewers are, since the repo carries about 30% of the variance.
  - *Test (free):* use SZZ to trace later reverts, hotfixes and bug-labelled issues back to public agent PRs.
  - *Kill if* April–June deployment failure rates don't rank July–September severe outcomes at Spearman ≥0.3, or if the link disappears under repo controls.
- **K2. No risk-bearer acts on it.**
  - *Test:* send the mod spec to 10 underwriters and the study offer to 15 qualified platform heads.
  - *Kill the bureau* if, within 60 days, no underwriter signs a letter of intent or pricing pilot, or if underwriters call insured-computed metrics good enough (f08 §6, H1). *Kill the wedge* if fewer than 2 platform heads pay.
- **K3. No class plan, so no compounding.**
  - *Test (free, on AIDev):* do cold-start repo features (test coverage, CI strictness, language, size, harness config) predict a new deployment's failures at AUC ≥0.57, what its first 1–2 PRs are worth? Owner and product records score 0.51–0.52.
  - *If not,* pooling adds only credibility factors, and we are a calculation-agent service, not a bureau.

## 9. The strongest objection

*"Your own data says reliability is local and learned within 5–10 PRs. Any team can compute that itself. Product averages don't transfer, so there's no network effect, and you have no loss data. It's a dashboard, not a bureau."*

1. **The ranking is easy; the rate isn't.** An org with 200 repos and three agents has 600 deployments, most with thin history and each partly reset by every upgrade. Noise is 28% of failure variance, and predictive power climbs from AUC 0.57 after 1–2 PRs to 0.75 after a few dozen. A defensible mod needs class, credibility and break factors fit across many deployments. That is NCCI's job, not a dashboard's.
2. **Portability is the product.** Insurers and warranty providers need history from before the relationship. An insured-computed record is a self-report, and in our data self-reports route review worse than random (15% vs 20%).
3. **Severity can be made contractual.** KPI warranties fix the payout, and experience predicts the frequency (0.72–0.77). Measured frequencies beat AI-forecast probabilities.
4. **Value doesn't wait for insurers.** Customers catch 2.2× the failures per review hour, using history they already have.
5. **The network effect is falsifiable.** K3 tests it, and we will publish the result either way.
