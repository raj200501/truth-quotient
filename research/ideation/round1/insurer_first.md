# Afterproof: experience rating for AI agent deployments

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. The product name is a discarded candidate; the brand is Mainprise. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

*Risk-bearer lens. Numbers are from RESULTS.md unless "fNN" (`research/landscape/NN-*.md`) is cited.*

## 1. Pitch, name, tagline

**One line:** Afterproof is the experience-rating bureau for AI agents. It turns each deployment's outcome history (agent × repository × configuration), drawn from records the agent can't write to, into a credibility-weighted, portable mod. Self-insured engineering orgs use the mod to route review; underwriters use it to price.

**Name:** *Afterproof*: proof that arrives after the claim, echoing "proof of loss". afterproof.com was parked for sale on 2026-12-09; a USPTO knockout search is pending.

**Tagline:** *Underwrite the record, not the report.*

## 2. Insight: experience rating, not manual rating

Insurers price a risk with a **manual rate** for its class, then adjust it by an **experience mod** from the insured's own losses, weighted by credibility. Every signal AI underwriters use today is a class rate, a test or the applicant's own report (f08 §0, §1.4).

1. **The applicant's word is noise, or worse.**
   - On 221 fresh 2026 tasks (52 systems, 27,348 runs), a confident "done" predicts the hidden tests at within-task AUC **0.50**.
   - In 145k production PRs, "tests pass" assurances come with **+1.8pp** more human-reported failures (base 10.3%), and 11.4% are directly contradicted.
   - For a new deployment, assurance is the strongest failure signal, read backwards: more assurance, more failures (AUC 0.61).
2. **The class rate is thin.**
   - The product explains about 10% of deployment outcome variance (ICC 0.07 for failures), the repository about 30% and noise 11–28%. The rest is that product in that repo.
   - A product's record elsewhere predicts a deployment's next PR at 0.50–0.54. Failure risk doesn't even carry across one owner's repos (0.51).
3. **Experience is strong and becomes credible fast.**
   - A deployment's own record predicts its next PR at **0.72–0.77** (tested on PRs after October 2025).
   - Failure AUC is 0.57 after 1–2 PRs with feedback, 0.64 after 3–5, 0.68 after 6–10 and 0.73–0.75 after a few dozen: an empirical credibility curve.
   - Early and late failure rates correlate at r=0.47 across 2,588 deployments.
4. **Experience pays now.**
   - Reviewing the riskiest 20% of agent PRs by deployment record catches **44%** of human-reported failures, 2.2× random (n=94,243). Ranking by the agent's word catches 15%, worse than random.
   - Between agents sharing a repo, local records rank whose PR draws a failure report at **0.63**, against 0.45 for records elsewhere (p=0.02). *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]*
5. **Configuration breaks experience.**
   - False assurance is a stable trait of the configured system: split-half reliability 0.92/0.94, 0.88/0.94 net of capability, r=0.93/0.81 into later months.
   - Configuration sets it. Opus 4.8 in Claude Code vs Junie: +11.6pp false assurance at 59% vs 60% resolve. Low to xhigh effort: +9.5pp resolve *and* +14.8pp false assurance.

**What this ruled out.** My first draft rated agent *products* for vendors; E2 and E4 rule that out. Within the lens, we rate the **deployment**, as workers' comp rates the employer, pooling only for cold-start class plans, credibility and break factors. The loss variable is failures, not merges: merge priors carry across an owner's repos (0.65), but any product's record there does almost as well (0.64), so they mostly reflect reviewers.

## 3. Wedge: experience studies for self-insured coding-agent fleets

**Why coding:** exposure (merged agent PRs) is countable, agents are identifiable from bot authors and co-author trailers (as in AIDev), and outcomes sit in systems the agent can't edit.

**Insurers are the channel, not the first cheque.** No insurer has asked for this metric (f00 §6). Coalition even adds AI output-error cover at no extra premium, in a market softening for a ninth straight quarter (f08 §0, §1.3). Yet underwriters want measured rates:
- Armilla writes that underwriting AI is "pricing a known error rate the insured can evidence and control… A measured rate is an underwritable one" (Armilla, Aug 2026).
- f08 calls today's client-supplied metrics "self-reported and non-standard, so not comparable across insureds" (§1.4).
- AIUC's catastrophe model runs on AI forecasters and lists "Ground the model in data from past losses" as future work (f00 §4).

| Underwriting input | Two people, 90 days? |
|---|---|
| Exposure: merged agent PRs per deployment | Yes, from git |
| Frequency per 1,000 PRs: reverts, SZZ fix-ups, broken main, failure reports | Yes, 12-month backfill |
| Experience vs class, with credibility | Yes: 0.72–0.77 vs 0.50–0.54 |
| Severity in dollars | Proxies only: time to revert, blast radius, incidents |
| Claims | No. Needs a partner insurer |

**First payer: the self-insurer.** The deployer carries coding-agent risk today, mostly uninsured, and pays in review hours, rework, reverts and incidents.
- **Buyer:** the Head of Platform Engineering at a software company with 200–2,000 engineers, two or more coding-agent products, and agents writing over 20% of merged PRs. The VP Engineering signs; the risk manager co-signs.
- **Their question:** "Which agent do we trust in which repo, and how much review does each need?" Only their own history answers it (0.63 vs 0.45). *[Withdrawn after audit: the contrast came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure reports at 0.55 [0.51, 0.58]. See RESULTS.md E4 B.]*
- **Why now:** 63% of large US firms require human validation of agent output, up from 22% a year earlier (f11 §0).

**Product: the Experience Study.** An open-source GitHub Action backfills 12 months of agent PRs inside the customer's CI and exports only derived counts. For each deployment it reports:
- exposure and failure frequency;
- a credibility-weighted **mod** (1.00 = class rate; Z = n/(n+k), with k fit on the pool);
- a review-routing policy and a broker-ready loss run;
- break alerts on model, harness or effort changes.

It extends `tq` with a GitHub/CI adapter and reports absolute frequencies, not the IQ-style 100 + 15z (f08 §4.3).

- **Price:** $9,500 per retrospective study, then $0.40 per merged agent PR monitored ($1,500 monthly minimum), so the fee scales with exposure like a premium. Willingness to pay is unproven.
- **Time to value:** 5 business days, since the history exists. Routing lift shows by day 30, and a new deployment earns a usable mod within 5–10 PRs with feedback.
- **Why two people can win:** an outcome-linked validity record (94,243 test PRs) that nobody in the landscape has (f00 §1), an open-source calculator whose data never leaves the customer's CI, and neutrality, since a vendor can't rate its own agent.

**Second payer: per-deployment warranties.** Armilla's warranties are "contractual liability insurance sitting behind the guarantee an insured gives its own customer", paying "when an agreed KPI is missed" (Armilla, Aug 2026). Munich Re's aiSure uses a "parametric-like trigger" priced on error rates (f08 §1.1).
- With the payout fixed, breach frequency is the unknown. It depends far more on the customer's repo (about 30% of variance) and on that agent in that repo (a third to a half) than on the product (about 10%).
- So guarantees should attach per deployment after about 10 PRs with feedback (AUC 0.68), priced on the mod, with Afterproof as the neutral calculation agent.

## 4. Why VC-backed companies aren't doing it

Insurance-grade agent risk scoring is the landscape's thinnest column: no Yes, two Partials (f12 §5). Everyone below sells a class rate, a detector or lab data. None keeps portable deployment experience.

- **AIUC** ($55M; NFDG, Ribbit) certifies *products* on 1,000–5,000 synthetic scenarios, quarterly and pass/fail, and its methodology never mentions production logs (f08 §0, §5). The overlap is real: the same buyers, an insurance arm and logging mandates (E015.2/E015.4). f08 calls it "one product decision away". We'd rather feed its catastrophe model than fight its certificate.
- **Armilla** ($4.5M seed; Chaucer, Convex) already sells KPI warranties, underwritten on technical review, litigation data and client metrics (f08 §1.1, §1.4). Its year-one review names no coding-agent line. It is our most-needed partner and the best placed to copy us; our defense is neutrality across competing MGAs.
- **Arena** (~$450M raised, $3.1B) ranks 27 *models* from ~90K sessions on its own platform, for lab customers (f00 §2, f06 §7).
- **Judgment Labs** ($32M) ships per-tenant detectors ("Claimed unfinished action", "Fixes Without Evidence") with no cross-customer norms (f12 §2).
- **Braintrust** ($80M Series B): deployer-paid evals and trace lakes; pooling rights UNVERIFIED (f00 §8).
- **Patronus** ($50M Series B) is now "A behavioral research lab for AI" building environments (f12 §4).
- **Mechanize, SF Data and Scale** sell environments and data to labs. SF Data "sells traces, not verdicts" (f06 §0); Scale's MASK is synthetic (f00 §2).

**Not in our files: DX and Faros AI.** DX tracks AI code "by commit, PR, team, agent, and repo"; Faros lets teams "evaluate coding tools and models on their own engineering work" (homepages, 2026-12-09). Either could compute deployment records tomorrow, but the deployer pays them, so underwriters would see the insured's own report. They are likely furnishers or acquirers, and the main threat if K2 finds underwriters accept insured-computed metrics.

## 5. Moat and compounding

1. **Experience files** per deployment, with configuration fingerprints (model, effort, harness version) captured at run time. Git doesn't store them, so later entrants can't reconstruct which setup produced which outcome.
2. **The rating plan:** repo class factors, the credibility curve, persistence (r=0.47), break factors (D3's 9–20pp configuration shifts) and a cold-start assurance surcharge (PR claims predict failure at 0.61, read backwards). Our first curve used public data, so it isn't the moat. Versions fit on private reverts, incidents and fingerprints are.
3. **Loss data:** breaches and claims from the warranties we calculate, the category's first.
4. **Adoption:** once a mod sits in policy wordings, switching means re-pricing, as with FICO after Freddie Mac's 1995 mandate (f08 §4.1).

It is hard to copy because insurers and warranty providers need history from before the relationship, kept by someone neutral. That is why NCCI computes workers' comp mods that follow the employer across carriers, and why ISO and CLUE exist. Per-tenant vendors are paid to keep customers apart, and insurers won't pool books with rivals. Norms come from the class plan and credibility tables, not product leaderboards.

## 6. Path to $100M+ ARR

1. **Self-insured coding fleets plus warranty calculation: ~$5M ARR (2028).** 1% of enterprise AI coding spend ($4.0B in 2025 and rising, f11 §6) is a $40M+ line from coding alone.
2. **Insurer feed: ~$30M (2030),** once tech E&O and cyber applications ask about agents as they now ask about MFA.
   - Carriers, MGAs, reinsurers and Lloyd's syndicates buy portable mods at quote and renewal, class rates, and an accumulation register for Aon's "10,000 losses at once" problem (f08 §1.2).
   - 50 licensees at $300K plus 100K insureds at $150 a pull ≈ $30M.
   - Anchors: BitSight subscribers pay from a few thousand dollars to over $1M a year (f08 §4.1). Verisk, ISO's parent, reported $3.07B of 2025 revenue (Wikipedia).
3. **Every agent with a system of record: $100M+ (~2032).** Add customer-service, data and infrastructure agents (refunds, recontacts, cloud audit logs) and parametric-cover fees: 2,000 enterprises at $25K ($50M), 50 risk-bearers at $500K ($25M), and 5% of a $500M agent-performance premium pool ($25M). That pool is a tenth of Deloitte's $4.7B 2032 AI-insurance forecast (f08 §1.3).

## 7. 90-day plan ($0)

| Weeks | Milestone | Seed evidence |
|---|---|---|
| 1–3 | GitHub/CI adapter for `tq`; open-source Action (attribution, exposure, outcomes, mod, routing) | Clears security review without SOC 2 or data custody |
| 2–6 | Replicate E2–E4 on April–November 2026 public PRs; publish *Deployment Experience Rating v0* (credibility curve, dispute channel, ASOP 12 rating-variable memo); run K3 | Out-of-sample replication; first public credibility table for agents |
| 3–8 | Interview 25 underwriters (Armilla, Munich Re, Testudo, AIUC, Coalition, Lloyd's syndicates, broker cyber practices); co-write a mod spec and warranty KPI | An MGA letter of intent naming the mod, or a documented no |
| 4–10 | Sign 5 design partners (2+ agent products, >20% agent PRs); 2 buy the study | $19K revenue; routing lift on private data |
| 6–12 | One warranty pilot: a vendor, an MGA, one deployment past probation | Three-party term sheet |
| 8–13 | Link incidents to PRs at 2 partners; back-test K1 | First severity proxies |

## 8. Kill criteria

One already fired: product records don't transfer (0.50–0.54), so we stopped rating products.

- **K1. Experience doesn't predict severe outcomes.** Failure reports partly measure reviewer vigilance, since the repo carries ~30% of the variance.
  - *Test (free):* trace later reverts, hotfixes and bug-labelled issues to public agent PRs with SZZ.
  - *Kill if* April–June deployment failure rates don't rank July–September severe outcomes at Spearman ≥0.3, or the link vanishes under repo controls.
- **K2. No risk-bearer acts on it.**
  - *Test:* the mod spec to 10 underwriters; the study offer to 15 qualified platform heads.
  - *Kill the bureau* if, within 60 days, no underwriter signs a letter of intent or pricing pilot, or underwriters call insured-computed metrics good enough (f08 §6, H1). *Kill the wedge* if fewer than 2 platform heads pay.
- **K3. No class plan, so no compounding.**
  - *Test (free, on AIDev):* do cold-start repo features (test coverage, CI strictness, language, size, harness config) predict a new deployment's failures at AUC ≥0.57, the worth of its first 1–2 PRs? Owner and product records score 0.51–0.52.
  - *If not,* pooling adds only credibility factors, and we are a calculation-agent service, not a bureau.

## 9. The strongest objection

*"Your data says reliability is local and learned within 5–10 PRs, so any team can compute it. Product averages don't transfer, so there's no network effect, and you have no loss data. It's a dashboard, not a bureau."*

1. **The ranking is easy; the rate isn't.** An org with 200 repos and three agents has 600 deployments, mostly thin, each partly reset by upgrades. Noise is 28% of failure variance, and predictive power climbs from 0.57 after 1–2 PRs to 0.75 after 50+. A defensible mod needs class, credibility and break factors fit across many deployments. That is NCCI's job, not a dashboard's.
2. **Portability is the product (§5).** An insured-computed record is a self-report, and self-reports here route review worse than random (15% vs 20%).
3. **Severity can be made contractual.** KPI warranties fix the payout, and experience predicts frequency (0.72–0.77). AIUC's model still runs on forecasts.
4. **Value doesn't wait for insurers:** 2.2× the failures per review hour, from history customers already have.
5. **The network effect is falsifiable:** K3, published either way.
