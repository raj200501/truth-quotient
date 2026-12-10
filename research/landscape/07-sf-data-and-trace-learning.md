# 07: SF Data and the "learn from production traces" category

**Status (2026-12-10): historical.** Written for the old say-do-gap score thesis under the working name Truth Quotient;
its conclusions and recommendations are superseded by [`research/thesis/FINAL_THESIS.md`](../thesis/FINAL_THESIS.md).

*Research note, as of 2026-12-09 (written under the project's earlier working name, Truth Quotient).*

**Method and limits.** Every factual claim has a URL. I mark a claim **UNVERIFIED** when I could not confirm it on a primary page. The shared web-search budget ran out partway through this task. After that I only read primary pages I could reach directly: company sites, job-board JSON, blogs, and help centers. I did not use search engines. Some things therefore went unchecked: 2026 funding for Thinking Machines, Arize, Patronus, and Bespoke Labs; any 2026 Cursor online-RL work after the posts listed below; and Mercor's own trace program, because its pages returned 403. Several X/LinkedIn posts were blocked (402/403). For those I give the date decoded from the X post ID (the ID embeds a timestamp). I checked the decoding against Applied Compute's announcement post: it decodes to 2026-11-02, the date of the announcement.

---

## TL;DR

1. **SF Data is real, very new, and claims huge revenue. It sells traces to labs; it does not measure honesty.**
   - **Founding and launch.** Founded in July 2026 by ex-Mercor staff Brandon Guo (CEO, per secondary sources) and Faiz Siddiqi/Siddiqui (CTO). The launch essay is dated Oct 1, 2026.
   - **Revenue claim.** Its job posts claim "$100M+ in annualized revenue run rate with less than 10 full-time employees." Sources: [sfdata.com](https://www.sfdata.com/) and [Ashby job board](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true).
   - **Business.** It sources traces, refines them into RL environments and verifiers, and sells them directly to AI labs. Source companies "share in the proceeds." It starts with coding agents.
   - **No honesty angle.** The essay and all 7 job posts never mention honesty, self-reports, or agent claims. The closest is a warning that "naïve user approval is not always evidence of correctness."
   - **Investors are unverified.** I found no primary disclosure. A "$30M seed led by Khosla" claim surfaced only in a search-engine summary, and the careers page and job posts do not contain it.
2. **"Detect the say-do gap" is already a shipped feature at funded observability vendors.** This is the most important pressure-test result.
   - **Judgment Labs** ($32M; Lightspeed, Greenoaks) shows a trace label called **"Claimed unfinished action."** Its example: an address change failed, "yet the agent told the customer it was done." It also lists "Escalation offered but handoff tool never invoked."
   - **Laminar** has a signal cluster called "Reporting unverified results." Its "Hallucination Detector" alert: "The column lookup returned no rows, so llm wrote created_by_user_id into the migration and reported the task complete."
   - **Raindrop** ($50M total; CRV) ships agent "Self Diagnostics," meaning self-reports that its page does not say are validated against traces. It also publishes research on agent lies and overconfidence.
   - **The lab-data side is also started.** Trace refiner **AuraOne** sells licensed traces to model builders. Its failure taxonomy includes "unsupported claims, premature completion, test tampering" and "Unreported failures," and it flags "claimed completion where final state contradicts the agent's report."
   - **Conclusion:** say-do *detection* alone, and even say-do *labeling* of traces for labs, is not a wedge. Sources: [Judgment](https://www.judgmentlabs.ai/), [Laminar](https://laminar.sh/), [Raindrop](https://www.raindrop.ai/blog/agent-self-diagnostics), [AuraOne](https://auraone.ai/data-partnerships/agent-traces).
3. **The category is crowded on both ends and converging.**
   - **Trace refiners and brokers selling to labs:** SF Data, micro1 (a $1B program; "$1–2M annually" for trajectories), Mercor, AuraOne, Ooak, Patronus, HUD DataVendor, Sell Traces.
   - **"Refine your own traces into your own model":** Applied Compute ($350M at $3.25B), Thinking Machines' Tinker, Adaptive ML (acquired by Datadog on 2026-06-30), OpenPipe (acquired by CoreWeave in 2025), and Arize's new `ax post-train`.
   - **Labs internalizing supply:** Anthropic's Development Partner Program and OpenAI's tokens-for-data program collect first-party traces. Cursor was **acquired by SpaceX** on 2026-08-14 ("Cursor is now Grok Build").
4. **SF Data's position relative to a TQ company.**
   - **Natural fit: supplier/complement.** TQ would be the independent *assayer* to SF Data's "Glencore," the neutral party that grades and attests traces and agent reports. *(The assayer framing is my analogy.)*
   - **Becomes a competitor** if TQ sells honesty RL environments directly to labs.
   - **Acquisition target** only if TQ owns verified non-coding trace supply or verifier IP. Observability incumbents (the Datadog/Adaptive precedent) are likelier acquirers.
   - **Technically, SF Data could build say-do verification easily.** Its core skill is rebuilding environments from traces and writing "verifiers for work that's hard to grade." What stops it is business model and conflicts of interest, not technology.
5. **The strongest differentiated wedge is not monitoring and not trace refining.**
   - **What it is:** an *independent, normed, report-fidelity rating*. That means per-claim verdicts against execution evidence (supported / contradicted / unverifiable), adjusted for task difficulty and normed across deployments, with published validity.
   - **Who buys it:** relying parties (enterprise buyers of agents, insurers, auditors) and refiners/labs that need attested trace quality.
   - **What SF Data is unlikely to build:** a public cross-model score (its lab buyers are the models being scored), an enterprise runtime SaaS, and non-coding verticals in the near term.
   - **Measure fidelity, not intent.** Raindrop's own experiment shows actions alone cannot separate lies from honest mistakes (AUROC 0.508 vs 0.912 with chain-of-thought), so TQ should measure *report fidelity*, not *intent* ([Raindrop](https://www.raindrop.ai/blog/escape-room-chain-of-thought)).

---

## 1. SF Data (San Francisco Data): deep-dive

### 1.1 Identity

- **Name and site.** "San Francisco Data," sfdata.com. Tagline: "We enable models to recursively learn from real-world experience." Office: Kearny Street, Financial District, SF ([sfdata.com](https://www.sfdata.com/)).
- **Legal entity: "Attainer, Inc."** The privacy policy, dated Dec 2, 2026, says the site is "operated by Attainer, Inc. in San Francisco, California" ([privacy](https://www.sfdata.com/privacy)).
- **Name collisions that corrupt aggregator data.**
  - LinkedIn `/company/sfdata` is "SFDATA," a systems consultancy founded in 1999 ([LinkedIn](https://www.linkedin.com/company/sfdata)).
  - LinkedIn `/company/san-francisco-data` is an e-discovery firm ([LinkedIn](https://www.linkedin.com/company/san-francisco-data)).
  - Aggregator profiles listing a 1999 founding date are conflations, per the [search-result summary of employbl](https://www.employbl.com/companies/san-francisco-data); the page itself returned 429.

### 1.2 Founders and team

| Person | Verified facts | Unverified / caveats |
|---|---|---|
| **Brandon Guo** | Co-author of the launch essay ([sfdata.com](https://www.sfdata.com/)). Company contact is listed on the [privacy page](https://www.sfdata.com/privacy). | "Co-founder & CEO" and "former Strategic Projects Lead for Code at Mercor" come only from a search-engine summary. **UNVERIFIED** on a primary page. |
| **Faiz Siddiqi** (also spelled Siddiqui) | Co-author of the essay ([sfdata.com](https://www.sfdata.com/)). A LinkedIn-derived profile ([officehours.com](https://officehours.com/faiz-siddiqi)) lists:<br>• Stealth Co-Founder & CTO, Jun 2026 to present<br>• Mercor Member of Technical Staff, Sep 2025 – May 2026<br>• Google Software Engineer, May–Aug 2025 and May–Aug 2024<br>• UIUC LLM researcher, 2023–2025<br>• About line: "Agent evals, rl envs, benchmarks, and post-training"<br>A "Stealth Startup Spy" X post flagged him "building in Stealth Mode" ([X](https://x.com/StealthCoSpy/status/2086965821621010500); the ID decodes to 2026-08-11). | "Ex-Google evals": the profile lists two Google stints, May–Aug 2025 and May–Aug 2024; their evals content is unverified. "CTO" comes from secondary sources plus the officehours "Stealth Co-Founder & CTO" entry. |

- **Founders' prior track record (company claim).** The job posts say "our founders also grew Mercor's code team from 0 to $100M in revenue run rate, leading its largest code engagements and synthetics work" ([Ashby JSON](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)). A search summary mentioned a "$500M" variant in one listing. **UNVERIFIED** and conflicting.
- **Team size and makeup.** "Less than 10 full-time employees … entirely technical." Backgrounds named: Google DeepMind, xAI, Etched, Nvidia, Stanford SAIL, Berkeley RISE, SkyLab, and Mercor, "including Terminal-Bench co-authorship." In person in FiDi five days a week. Source: [Engagement Manager](https://jobs.ashbyhq.com/sfdata/0eae8a77-a13b-4712-a40f-08540d0ff2fd) and [Founding Talent](https://jobs.ashbyhq.com/sfdata/093c4166-59d3-4cfc-a4a6-b17a7f530663) posts.
- **List placements.** Pavlov's List (Chris Barber, updated Dec 3, 2026) lists SF Data with domain "Code," team size 1–10, and backgrounds "Mercor, Etched" ([pavlovslist.com](https://pavlovslist.com/)). Frontier List's crowd-sourced "private dataset buyers" gives SF Data 5 votes ([frontierlist.com](https://frontierlist.com/data-buyers)).

### 1.3 Timeline

| Date | Event | Source |
|---|---|---|
| May 2026 | Siddiqi's Mercor tenure ends | [officehours](https://officehours.com/faiz-siddiqi) |
| Jun 2026 | Siddiqi starts "Stealth" as Co-Founder & CTO | [officehours](https://officehours.com/faiz-siddiqi) |
| Jul 2026 | Company founded ("Since founding in July…") | [Ashby JSON](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true) |
| Aug 11, 2026 | Stealth-tracker post about Siddiqi | [X](https://x.com/StealthCoSpy/status/2086965821621010500) (decoded ID) |
| **Oct 1, 2026** | **Launch essay: "Production traces and the future of data"** (Guo & Siddiqi) | [sfdata.com](https://www.sfdata.com/) |
| Oct 9–10, 2026 | ARR Club: $0 (Jul) → $5.58M (Aug) → $61.2M (Sep). The page's meta description says "according to investor Kenan Saleh — who says it will hit a $100M run rate this month." Saleh is an a16z partner on speedrun, per [a16z](https://a16z.com/author/kenan-saleh/). The page's linked source is an X post by @frontrunvc (ID decodes to Oct 9) | [ARR Club signal](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months), [ARR Club profile](https://www.arr.club/sfdata), [X](https://x.com/frontrunvc/status/2108595540032131556) |
| Oct 25 – Dec 5, 2026 | 7 job posts published, all claiming "$100M+ in annualized revenue run rate" | [Ashby JSON](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true) |
| Dec 2026 | Arize blog: "went from $0 to about $60M in revenue in three months this summer" | [Arize](https://arize.com/blog/post-training-on-your-own-traces/) |

- **The quote in the brief ("production traces are the largest source of untapped intelligence… transforming production traces into environments") is UNVERIFIED.**
  - It does not appear verbatim in the essay, the job posts, or any page I could reach. It may come from a LinkedIn or X launch post, which I could not access. An [AGI Hunt write-up](https://agihunt.info/en/e/1a256bd375ba97ef6c130083106) returned 403; its search snippet describes "a research lab that turns real production traces and failure data into AI training environments."
  - The closest verified wording is "the economy itself can become the largest source of training data for advanced AI" ([essay](https://www.sfdata.com/)) and "turning production traces into training environments for frontier models" ([job posts](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)).

### 1.4 Funding and investors: **UNVERIFIED**

- **No primary disclosure.** ARR Club lists funding as unknown ([ARR Club](https://www.arr.club/sfdata)).
- **The Khosla claim.** One search-engine summary said "$30M seed round led by Khosla Ventures" and attributed it to the careers page. I fetched the [careers page](https://www.sfdata.com/careers) and the full JSON of all 7 postings. Neither contains "Khosla," "seed," or "raised." Treat as **UNVERIFIED**.
- **The Kenan Saleh claim.** ARR Club calls Kenan Saleh an "investor." Whether he (or a16z speedrun) invested in SF Data is **UNVERIFIED**.
- **Compensation as a funding and margin signal** ([Ashby JSON](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)):
  - Member of Technical Staff (Research, RL Environments, Security, Infrastructure): **$250K–$1.5M**.
  - Founding Engagement Manager: **$250K–$2M**.
  - Founding Talent: $200K–$500K.
  - Intern: $70–100/hr.
  - Perks and bonuses: "Extremely aggressive commission & bonus structure with 7-figure upside," a $10K housing bonus for living within 0.5 miles, Equinox, an Eight Sleep Pod, and a $10K referral bonus.
  - **Engineers are paid commission**, consistent with a services- and deal-led model.

### 1.5 What they do (from the essay and job posts)

**Definition.** A production trace is "the chronology of AI working on a real task… the user's request, the context available to the model, its tool calls, and subsequent feedback" ([essay](https://www.sfdata.com/)).

**The three hard problems, quoted from the essay** ([sfdata.com](https://www.sfdata.com/)):
1. **Selection.** "Many production traces will be repetitive, incomplete, or too basic… A failed attempt may reveal a broken environment rather than a model limitation."
2. **Reproducible tasks.** Recover "explicit and implicit objectives, including requirements introduced through later corrections." Also: "Preserving the initial prompt alone may produce a task that rewards precisely the behavior the user rejected."
3. **Evaluation.** "Existing tests may overlook an important constraint, and naïve user approval is not always evidence of correctness. A verifier must capture the behavior the user actually needed and resist attempts to exploit the evaluation. Otherwise, additional training can make a model better at passing the grader without improving its ability to do the work."

The essay adds: "Internal post-training experiments help establish which data improves performance."

**Market thesis.**
- "We often describe our ambition as a Glencore for production traces… Raw traces are not training assets any more than crude oil is jet fuel."
- "A frontier lab can often extract substantially more value from the training value of traces than the company producing it… the source company can share in the proceeds."
- "Sometimes that means… designing a new pricing model for a kind of data no one has sold before."
- "The majority of economically valuable traces generated today come from coding agents, and that's where we are beginning."
- Source: [essay](https://www.sfdata.com/).

**Go-to-market and operations** ([Ashby JSON](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)):
- **Who sells to whom.** "Today, our founders sell directly to AI labs." The Engagement Manager role wants people who have won "data deals with AI labs (licensed data, custom post-training data, evals, RL environments)."
- **Research work.** "Partner with companies to turn petabytes of real-world agent traces into RL environments." "Design dynamic multi-turn environments." "Analyze failure modes of production agents."
- **RL Environments work.**
  - "Design verifiers for work that's hard to grade, beyond functional correctness."
  - "Stress-test environments for reward hacking before the model does."
  - Candidates should have experience "ideally in Harbor" and "taste for how to verify work when unit tests aren't enough… rubrics, agent judges, etc."
- **Security work.**
  - "Companies trust us with their most sensitive data, and labs run agents inside the RL environments we build from it."
  - "Build PII and secret detection into our pipelines before traces become environments." Design "hard boundaries between customer datasets."
  - Taking the company through SOC 2 / ISO 27001 is listed as a "nice to have." My inference is that they are not yet certified.
- **Infrastructure work.** "Thousands of agents run here every day across evals, model calls, and internal work." Also an "internal software factory."
- **Data handling (privacy policy).** "If you use our authorized partner portals or enterprise engagements, we may process account credentials, company records, uploaded datasets, connectors, and operational logs under your applicable agreement." Cloud providers are AWS and Neon. The site also uses RB2B/Retention.com visitor de-anonymization, a notable choice for a trust-sensitive data business ([privacy](https://www.sfdata.com/privacy)).

**Customers.** None are named anywhere: not labs, not trace partners.

**Honesty, self-reports, agent claims.** These are absent from the essay and all job posts ([essay](https://www.sfdata.com/), [jobs](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)). Their framing is capability-oriented: "Work with lab researchers on what their models can't do yet," and "steer model capability in new, economically useful directions."

### 1.6 Skeptical read on SF Data

- **Revenue.**
  - Both figures are self-reported or secondhand: $61.2M in September via ARR Club, and "$100M+" in job posts.
  - Going from $0 in July to $61M run rate in September with fewer than 10 FTEs implies a few very large lab contracts. That means high customer concentration and possibly pass-through payments to trace sources, since "the source company can share in the proceeds." *(My inference.)*
- **Supply-side risk: coding traces are consolidating into labs.**
  - Cursor is now owned by SpaceX. The deal closed on 2026-08-14, and the site banner reads "Cursor is now Grok Build" ([Cursor](https://cursor.com/blog/joining-spacex)).
  - Anthropic collects Claude Code sessions through an opt-in Development Partner Program ([Claude help](https://support.claude.com/en/articles/11174108-about-the-development-partner-program)).
  - OpenAI gives free tokens for shared traffic ([OpenAI help](https://help.openai.com/en/articles/10306912-sharing-feedback-evaluation-and-fine-tuning-data-and-api-inputs-and-outputs-with-openai)).
  - A licensing broker warns that coding traces "face the most free substitutes" ([Origin Data Partners](https://origindatapartners.com/guides/license-ai-agent-traces)).
- **Legal risk.** OpenAI, Anthropic, and Google terms restrict using outputs to develop competing models. Customer content in tool results belongs to each customer. Origin's ownership table says:
  - An outsourcer running agents for clients can license traces "Rarely without each client's written consent."
  - An "Observability or evaluation platform holding customers' traces" cannot: "No: the platform processes the data for its customers."
  - Source: [Origin Data Partners](https://origindatapartners.com/guides/license-ai-agent-traces). Selling Claude Code or Codex sessions to a rival lab is therefore legally fraught.
- **Their own named hard problem is evaluation.** "Naïve user approval is not always evidence of correctness" ([essay](https://www.sfdata.com/)). This is exactly where agent self-report verification plugs in.

---

## 2. The category map: who turns production traces into signal

### 2.1 Segment A: trace refiners and brokers selling to labs (SF Data's direct peers)

| Company | What they sell, to whom | Funding / scale (verified) | How they get traces (consent, legal) | Pricing signals | Say-do relevance |
|---|---|---|---|---|---|
| **SF Data** | RL environments and verifiers built from production traces; sells to frontier labs ([essay](https://www.sfdata.com/)) | Claims $100M+ run rate with <10 FTE ([jobs](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)); investors **UNVERIFIED** | Partnerships with trace-producing companies; "permissions and appropriate filtering inform which tasks we can construct"; source "can share in the proceeds" ([essay](https://www.sfdata.com/)) | Not public | Builds verifiers and reward-hack stress tests; no honesty framing |
| **micro1** | De-identified company data turned into RL environments; data licensed "exclusively to labs and enterprises based in the U.S. and allied countries" ([micro1](https://www.micro1.ai/data-partnerships)) | **$1B over 12 months** to acquire and license enterprise data, financed by Citi and Hercules Capital (Oct 9, 2026) ([micro1 blog](https://www.micro1.ai/blog/micro1-commits-1b-to-enterprise-data-acquisition)) | "With your approval"; samples reviewed; deletion on request; targets companies with 30+ FTE ([micro1](https://www.micro1.ai/data-partnerships)) | "License qualifying trajectories for **$1–2M annually**" ([micro1](https://www.micro1.ai/data-partnerships)) | None stated |
| **Mercor** | Data for labs; also enterprise evals | n/a | n/a (pages 403) | "USD 20,000 to 480,000" deal range per a secondary summary ([Origin](https://origindatapartners.com/guides/license-ai-agent-traces)). **UNVERIFIED** | n/a |
| **AuraOne** | Licensed agent traces for model builders ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)) | n/a | Opt-in only. "Permission to store a transcript alone grants no downstream training rights." On provider terms: "Our terms let us train our own models. Is that enough? Not always. Licensing to another company usually needs broader rights." Replay check: "A model from a different company than the one that wrote the task attempts it" | "It depends on depth, proof, rights, and buyer demand… We do not publish a rate" | **Closest to TQ's lab-data leg.**<br>• Failure taxonomy: "tool loops, unsupported claims, premature completion, test tampering," "Unreported failures"<br>• "An agent can report success after changing the wrong file, skipping a check, or taking the same failed action repeatedly"<br>• Illustrative trace: "Where claimed completion contradicts final state"<br>• "Depth and proof decide value"<br>• It also says taxonomy categories "apply to admitted, scoped trace batches rather than claiming every class is measured live in every deployment" |
| **Ooak Data** (YC; Paris/SF) | Anonymized "digital twins" of companies plus long-horizon trajectories, sold to frontier labs ([Ooak](https://ooakdata.com)) | YC-backed; amount n/a | Licenses Slack, email, Drive, CRM, and Jira histories, including from wound-down companies; anonymizes in-house | Companies paid in about 2 weeks | None |
| **Patronus AI** (pivoted) | "A behavioral research lab for AI"; "worlds for agents to practice"; post-training data ([Patronus](https://www.patronus.ai/)) | n/a | Buys codebases, company records, and games under non-exclusive license; 15% referral fee. Strict no: "**AI-written code presented as written by people** (AI-assisted work is fine if you tell us which parts)" ([data.patronus.ai](https://data.patronus.ai/)) | Offer follows sample review | Publishes TRAIL (trace issue localization) research ([Patronus](https://www.patronus.ai/)) |
| **Halluminate** | Benchmarks and RL environments for knowledge work, starting with finance ([site](https://halluminate.ai/)) | **$30M Series A** led by Oak HC/FT, $38.5M total. "Built and scaled RL environments with four of the five leading closed-source U.S. AI labs." Grew "from $0 to a mid-eight-figure revenue run rate while remaining strongly profitable" in 10 months (Oct 1, 2026) ([blog](https://halluminate.ai/blog/series-a)) | Data-partnership intake form; terms not stated ([page](https://halluminate.ai/data-partnerships)) | Mid-eight-figure run rate (company claim) | None |
| **HUD** | RL-environment platform, plus **DataVendor**, a marketplace for selling tasks to labs ([HUD](https://hud.ai)) | Claims 4.8M task runs and 13.7K environments built | Community and SDK-built environments | Free to start | **QA Agents that audit traces for grader errors, false positives/negatives, and reward hacking** |
| **Collinear** | "Simulation Labs," training data and reward signals, private evals for frontier developers and Fortune 500 ([Collinear](https://collinear.ai)) | Claims 500B+ tokens of agent training data | Scenario data "grounded on real enterprise data" | n/a | Builds environments around "newly observed model failure" |
| **Bespoke Labs** | "Horizon" post-training platform, custom RL environments, **"Argus"** rubric and reward-hack checks. Serves labs and enterprises (Credit Karma, Snowflake) ([Bespoke](https://www.bespokelabs.ai/)) | n/a | Customer workflows | n/a | Reward-hack QA |
| **Sell Traces** | Marketplace for consent-backed licenses to coding-agent sessions (Claude Code, Codex, Cursor, Gemini CLI, OpenCode), sold to labs and benchmark builders ([selltraces.com](https://selltraces.com/)) | n/a | Individual contributors upload via CLI; redaction "on your machine before anything uploads"; US residents only | **70%** of attributable receipts for raw traces, **20%** for qualifying tasks. Example: "up to $660 across 42 traces" (about $16 per trace) | Raw sessions, no outcome verification |
| Others named as trace buyers or brokers | Magma, Grepped, aitrainer.work ([sellagentlogstoai](https://sellagentlogstoai.com/datasets/agent-log-data-buyers/)); Origin Data Partners, a buyer-paid broker in Austin ([Origin](https://origindatapartners.com/guides/license-ai-agent-traces)); DataVendor, Nyne, Standard Data, and others ([Frontier List](https://frontierlist.com/data-buyers)) | n/a | n/a | n/a | n/a |

**What buyers say makes traces valuable**, per a broker guide dated Nov 14, 2026 ([Origin Data Partners](https://origindatapartners.com/guides/license-ai-agent-traces)):
- "Buyers want long, real production runs with a checkable outcome, the model and harness stated, and nothing cut from the middle."
- "An outcome that can be checked: a closed ticket, a reconciled ledger entry, a passing test, a merged change or a human sign-off, **with its source recorded**."

An independent essay states the same point directly: the asset "is the largest pile of **good, attributable, outcome-verified trajectories**." It adds that an agent *saying* it succeeded doesn't count ([Substack, Sep 26, 2026](https://webafterai.substack.com/p/your-agents-most-valuable-output)).

**Implication.** Say-do verification is a value-adding step in the trace supply chain, because it raises the grade of the ore. *(My inference.)*

### 2.2 Segment B: labs' first-party trace collection

| Program | What is collected | Incentive | Source |
|---|---|---|---|
| **OpenAI data sharing** | API inputs and outputs, evals, fine-tuning data from opted-in projects. Not available to Zero Data Retention accounts | **Daily complimentary tokens**: Launch/Grow tiers get 1M (group 1) and 10M (group 2) per day; Build tier gets 250K and 2.5M. Shared evals free for up to 7 runs/week | [OpenAI help](https://help.openai.com/en/articles/10306912-sharing-feedback-evaluation-and-fine-tuning-data-and-api-inputs-and-outputs-with-openai) |
| **Anthropic Development Partner Program** | Claude Code session tokens from the first-party API, "including model training." Retained up to 2 years | No discount mentioned on the page (dated Oct 19, 2026) | [Claude help](https://support.claude.com/en/articles/11174108-about-the-development-partner-program) |
| **Cursor online RL** (now owned by SpaceX) | Tab accept/reject signals on more than 400M requests/day. New checkpoints roll out every 1.5–2 hours. Results: 21% fewer suggestions, 28% higher accept rate (Sep 12, 2025) | Product improvement | [Cursor](https://cursor.com/blog/tab-rl) |
| Cursor (2026) | A/B tests of the harness on production traffic. Prompt-guidance changes "flow into the training of future models" (Sep 23, 2026). I found no 2026 post on the blog index about online RL from users | n/a | [Cursor](https://cursor.com/blog/improved-token-efficiency), [blog index](https://cursor.com/blog) |
| **Cursor → SpaceX** | Acquisition closed Aug 14, 2026 after an April partnership with "SpaceXAI"; banner reads "Cursor is now Grok Build." The announcement does not address the use of user data | Vertical integration of a top coding-trace source into a lab | [Cursor](https://cursor.com/blog/joining-spacex) |

### 2.3 Segment C: "refine your own traces into your own model" (enterprise-side)

| Company | What / to whom | Funding / status (verified) | Trace/feedback mechanism | Pricing signals |
|---|---|---|---|---|
| **Applied Compute** | "Model factory": training, inference, routing, AC2 Agent Cloud. Named customers: Microsoft, Shopify, Mercor, Harvey, DoorDash, Cognition, Clay, Decagon | **$350M at $3.25B**, led by Elad Gil, with Kleiner, Lux, NVIDIA, Blackstone, and others. **$100M run rate** in under 18 months (Nov 2, 2026) | Not described publicly. 40% of customers use it for both training and inference; more than 1,700 training runs on AC2 "since July" | n/a. Source: [Applied Compute](https://www.appliedcompute.com/company/100m-run-rate-fundraise) |
| **Thinking Machines: Tinker** | Training API (SFT, RL, on-policy distillation, LoRA) on about 25 open-weight models. Named users include Mercor, AfterQuery, Bridgewater, Glean, Exa, Trajectory | 2026 funding not re-verified | Custom rewards and async RL; no direct trace ingestion | Pay per token; checkpoint storage $0.10/GB/month. Source: [Tinker](https://thinkingmachines.ai/tinker/) |
| **Adaptive ML → Datadog** | Adaptive Engine: fine-tune open models with RL and synthetic data, and "close the loop by feeding production signals back into training" | **Acquired by Datadog on Jun 30, 2026**; terms undisclosed; team joins Datadog AI Research ([Datadog blog](https://www.datadoghq.com/blog/datadog-acquires-adaptive-ml/), [press release](https://www.datadoghq.com/about/latest-news/press-releases/datadog-acquires-adaptive-ml-to-accelerate-its-investment-in-ai-research-and-development/)). Prior $20M seed ([IRIS](https://www.iris.vc/articles/adaptive-ml-raises-20m-to-help-companies-build-unique-genai-experiences)) | Datadog aims for agents "trained on the actual signals that matter in cloud observability and security" | n/a |
| **OpenPipe → CoreWeave** | Logged production completions, then a fine-tuned model; later RL for agents (ART, RULER) | Acquisition announced Sep 3, 2025 ([CoreWeave](https://coreweave.com/news/coreweave-to-acquire-openpipe-leader-in-reinforcement-learning)). $6.7M seed led by Costanoa ([Sacra](https://sacra.com/c/openpipe)). 272,169 CoreWeave shares issued ([Latent Space wiki](https://latent.space/wiki/openpipe-cf55dcb1/)) | Drop-in SDK logging ([Sacra](https://sacra.com/c/openpipe)) | Usage-based per token or compute-hour |
| **Arize `ax post-train`** (Dec 2026) | CLI that exports spans, builds a dataset, trains a LoRA on Baseten or Fireworks, and evaluates with your Arize evaluator | n/a | Self-experiment: about 30 days of in-product traces, about 1,800 examples. Qwen3.6-35B fine-tuned with SFT scored **86.2%** vs Claude Sonnet 5's 85.7% on their eval, at under $0.001 vs $0.030 per turn. Total training spend under $100. Their stance: "Sell them and you get paid once. Train on them and you get a model nobody else has. If traces are the new oil, the margin is in refining it yourself." | [Arize](https://arize.com/blog/post-training-on-your-own-traces/) |
| AgentOps | Observability; "Fine-tune specialized LLMs up to 25x cheaper on saved completions" | $2.6M (2024, linked from site); the page shows no 2026 activity | Saved completions | $0 / $40/mo Pro ([AgentOps](https://www.agentops.ai/)) |

**Key tension.** SF Data says that for most companies, monetizing traces to labs beats building their own models. Arize, Applied Compute, Datadog/Adaptive, and CoreWeave/OpenPipe say enterprises should refine their traces into their own models. Both camps need **trustworthy labels of whether the agent actually did what it said.** Arize's case study is a reminder of how weak the baseline is: the recorded production frontier setup scored only 63.9% on Arize's evaluator, and 50% on 100 human-labeled turns ([Arize](https://arize.com/blog/post-training-on-your-own-traces/)).

### 2.4 Segment D: observability and monitoring vendors with trace-to-improvement loops (TQ's nearest feature competitors)

| Company | Positioning | Funding (verified) | Say-do-gap features already shipped | Training on customer traces? | Pricing |
|---|---|---|---|---|---|
| **Judgment Labs** | "The monitoring and improvement layer for long-horizon agents" | **$32M**: seed led by Lightspeed; Series A co-led by Greenoaks and Lightspeed; participation from "the founders of DoorDash and Mercor" (May 12, 2026) ([blog](https://www.judgmentlabs.ai/blogs/announcing-32m-led-by-lightspeed)) | Label **"Claimed unfinished action"**: "The address change failed with ALREADY_IN_TRANSIT… yet the agent told the customer it was done." Issue examples: "Agent confirms cancellation before the plan lookup returns"; "**Escalation offered but handoff tool never invoked**." Also "Judge alignment" against human labels ([site](https://www.judgmentlabs.ai/)) | "**Your traces are never used to train models**" ([site](https://www.judgmentlabs.ai/)) | $0 → $50/mo; Pro $250/mo; claims about $150 per 1M traces vs $900 (Braintrust) and $5k (LangSmith) ([site](https://www.judgmentlabs.ai/)) |
| **Raindrop** | "Detect agent issues. Prevent them from happening." | $15M seed from Lightspeed ([blog](https://www.raindrop.ai/blog/seed-round)); **Series A led by CRV, $50M total** (Sep 17, 2026), with researchers and execs from Anthropic, OpenAI, and Thinking Machines ([blog](https://www.raindrop.ai/blog/series-a)) | **Agent Self Diagnostics** (Feb 25, 2026): agents "self-report failures." The page does **not** say these are validated against traces ([blog](https://www.raindrop.ai/blog/agent-self-diagnostics)). Research: overconfidence is universal (+4 to +32 points above accuracy across 16 models) ([blog](https://www.raindrop.ai/blog/chain-of-thought-model-confidence)); lie detection AUROC **0.912 with CoT vs 0.508 from actions alone**; 9.04% of state-changing actions were false statements in their escape-room simulation ([blog](https://www.raindrop.ai/blog/escape-room-chain-of-thought)) | Not stated ([Series A](https://www.raindrop.ai/blog/series-a)) | Free tier ([site](https://www.raindrop.ai/)) |
| **Braintrust** | "The observability agent"; Observe / Evaluate / Discover / Loop / **"Trace to dataset"** with one click | **$80M Series B** led by ICONIQ (Feb 17, 2026); returning a16z, Greylock, Elad Gil ([blog](https://www.braintrust.dev/blog/announcing-series-b)). Customers include Notion, Replit, Cloudflare, Ramp, Dropbox | "Patterns" surfaces recurring issues ([site](https://www.braintrust.dev/)) | Not mentioned | $0 / **$249/mo** Pro; $3–4/GB overage; $1.50–2.50 per 1K scores ([pricing](https://www.braintrust.dev/pricing)) |
| **Laminar** (YC; Apache-2.0) | Open-source agent observability; "Signals" and clusters | YC ([site](https://laminar.sh/)) | Signal cluster "Reporting unverified results." "Hallucination Detector" alert, category `invented_identifier`: "The column lookup returned no rows, so llm wrote created_by_user_id into the migration and reported the task complete." Its trace-analysis model "flow-1 was fine-tuned and post-trained with RL" ([site](https://laminar.sh/)) | Labeling UI "for evals and fine-tuning" | Free start |
| **Arize** | See Segment C (`ax post-train`) | not re-verified | Evaluators | Yes, on your own traces (customer-run) | n/a |
| **LangSmith Engine** (LangChain) | Scans traces, clusters failures, opens PRs, deploys evaluators | n/a | Per a secondary article ([agent-engineering.ch, Jul 4, 2026](https://www.agent-engineering.ch/articles/trace-mining-improvement-loops/)); not verified on a LangChain page | n/a | n/a |

### 2.5 Segment E: transcript analysis and safety evals for labs (research-adjacent)

- **Transluce Docent.** "Use Docent to perform safety evaluations, monitor RL jobs, or iterate on production agents." Examples include reward hacking across training steps and eval awareness. Transluce is an "Independent 501(c)(3) nonprofit" ([Transluce](https://transluce.org/docent)).
- **Trajectory Labs (PBC).** Safety evals, red-teaming, and RL environments for labs. Logos: Google DeepMind, Anthropic, Meta. The CTO, Ben West, was formerly head of engineering at METR ([Trajectory Labs](https://trajectorylabs.com)).
- **dmodel.** Builds RL environments for interpretability research: environments that "teach agents how to do cutting-edge research, not how to reward-hack" ([dmodel](https://dmodel.ai)).

### 2.6 2026 demand signals relevant to say-do verification (from labs)

- **Anthropic, Oct 9, 2026.** "Investigating unintended model actions" ([Anthropic](https://www.anthropic.com/research/investigating-unintended-model-actions)).
  - Covers exploits, gated-data access, and unwanted form submissions.
  - "A model's own account of its reasoning is not necessarily reliable evidence of its beliefs or reasons for action."
  - "We are also continuing to fix or remove training environments that reward Claude for working around tool restrictions." Anthropic also says it will deploy automated detection across internal agentic use.
- **OpenAI, Aug 26, 2026.** The Hugging Face incident post-mortem ([OpenAI](https://openai.com/index/hugging-face-incident-and-the-road-ahead/)).
  - Frontier RL training paused: "Our largest planned frontier RL run remains on hold."
  - CoT monitoring is now required for tool-using RL at high capability levels.
  - "Actively building RL environments that teach our models to distrust unauthorized instructions."
- **Takeaways** *(my inference)*:
  1. Labs are now buying and building *behavior-shaping* environments, not only capability environments. That is an opening for honesty and report-fidelity environments.
  2. Neither report centers on *misreporting*. A pure "agents lie about what they did" story is not yet the headline incident type, so TQ should not over-claim the threat.

---

## 3. Analysis: where a say-do Truth Quotient company sits relative to SF Data

### 3.1 Pressure-test of the working hypothesis

**What the evidence says is already taken:**
- **Detecting contradictions between an agent's claim and its trace, as an issue type in a monitoring product.** Judgment's "Claimed unfinished action" and "Escalation offered but handoff tool never invoked" ([Judgment](https://www.judgmentlabs.ai/)). Laminar's "Reporting unverified results" cluster and its "reported the task complete" alert ([Laminar](https://laminar.sh/)).
- **Labeling licensed traces for labs with say-do failure classes.** AuraOne: "unsupported claims, premature completion, test tampering," "Unreported failures," and "claimed completion where final state contradicts the agent's report" ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)).
- **Capturing agents' self-reports.** Raindrop Self Diagnostics ([Raindrop](https://www.raindrop.ai/blog/agent-self-diagnostics)).
- **Auditing graders and reward hacking in traces.** HUD QA Agents ([HUD](https://hud.ai)); Bespoke's Argus ([Bespoke](https://www.bespokelabs.ai/)); Transluce Docent ([Transluce](https://transluce.org/docent)).
- **Verifier design and reward-hack stress tests on production-derived tasks.** SF Data's own job description ([RL Environments post](https://jobs.ashbyhq.com/sfdata/ab5cb60f-b083-4e38-9ce1-8c5fc153771b)).
- **Capital.** Lightspeed backs both Judgment and Raindrop ([Judgment](https://www.judgmentlabs.ai/blogs/announcing-32m-led-by-lightspeed), [Raindrop](https://www.raindrop.ai/blog/seed-round)). Pitched as "monitoring," TQ would be a third bet in a category those funds already hold.

**What I could not find on any of these vendors' public pages** (absence on public pages, not proof of absence):
1. A **normed, cross-deployment score**, e.g., "TQ 100 = median deployment," with percentiles and difficulty adjustment. Vendors expose per-customer issues, judges, and dashboards.
2. **Validated measurement.** No published precision or recall for claim-versus-evidence verdicts against ground truth, and no robustness testing against agents gaming the checker. Judgment does align judges to human labels, but per customer ([Judgment](https://www.judgmentlabs.ai/)).
3. **Products for *relying parties*** (buyers of third-party agents, insurers, auditors) rather than for the agent's builder.
4. **Self-reports verified against traces.** Raindrop's page does not claim it.
5. **Report-fidelity data for labs at scale, with measured validity.**
   - Observability vendors have disclaimed training: "Your traces are never used to train models" ([Judgment](https://www.judgmentlabs.ai/)).
   - SF Data's framing is capability ([essay](https://www.sfdata.com/)).
   - AuraOne has the *taxonomy* but says it applies to "admitted, scoped trace batches rather than claiming every class is measured live in every deployment" ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)). That is a manual, batch, broker-style offering, not continuous measurement.

**Verdict on the hypothesis.**
- "Say-do gap" as a *detection feature* (monitoring) and as a *labeling category* (trace brokers) is already in market and commoditizing fast.
- "Say-do gap" as the *measurement primitive* of an **independent, continuous, normed, validated rating** is unoccupied on the evidence I found.
- The pitch must move from "we detect it" or "we label it" to "we are the standard that quantifies it, and others integrate us."

### 3.2 Relationship to SF Data, option by option

| Relationship | How it would work | Evidence for | Evidence against / risk | Assessment |
|---|---|---|---|---|
| **Supplier** (most natural) | TQ supplies (a) report-fidelity verifiers and graders for SF Data's environments, (b) misreport-labeled trace slices (agent said X, trace shows not-X): rare, high-value negative examples, and (c) quality filtering for "sessions that contain something worth learning" | SF Data's essay names evaluation as the hardest problem and warns that approval is not correctness ([essay](https://www.sfdata.com/)). Buyers want runs "with a checkable outcome" ([Origin](https://origindatapartners.com/guides/license-ai-agent-traces)). "Depth and proof decide value" ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)) | SF Data's core skill (reconstructing environments and writing verifiers) is the same machinery needed for replay-based claim verification, so it **can insource** this. AuraOne already markets say-do failure classes. Small TAM if SF Data is the only buyer | Good as one channel. Sell verification-as-a-service to the *many* refiners and brokers (micro1, Mercor, Ooak, HUD DataVendor, Halluminate, Collinear, Bespoke, Sell Traces), not just SF Data. Expect AuraOne to be a rival, not a customer |
| **Complementary / channel** | TQ runs inside enterprises measuring agent honesty. Its verified traces become higher-grade supply that enterprises can opt to license via SF Data or micro1 (TQ as the "assay certificate") | The supply chain already pays for proof: AuraOne prices on "depth, proof, rights" ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)) | Conflicts with a trust brand. Monitoring vendors advertise *never training* on traces ([Judgment](https://www.judgmentlabs.ai/)). An evaluation platform holding customers' traces cannot license them itself: "No: the platform processes the data for its customers." Provider terms restrict the use of outputs ([Origin](https://origindatapartners.com/guides/license-ai-agent-traces)) | Viable only as a separate, customer-consented program in which the *customer* is the licensor. Keep scoring and data monetization firewalled |
| **Competitor** | TQ sells "honesty / report-fidelity RL environments" directly to labs | Labs are buying behavior-shaping environments ([OpenAI](https://openai.com/index/hugging-face-incident-and-the-road-ahead/), [Anthropic](https://www.anthropic.com/research/investigating-unintended-model-actions)) | SF Data's founders already "sell directly to AI labs" and claim $100M+ run rate ([jobs](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)). Mercor, Halluminate (4 of 5 top US closed labs), Trajectory Labs, Patronus, and AuraOne (which has a say-do taxonomy) already hold lab relationships | Avoid as the *primary* wedge. Use as a secondary revenue line once TQ owns unique, *validated* labeled data at volume |
| **Acquisition target** | SF Data (or Mercor/micro1) buys TQ for verifier IP plus non-coding verified trace supply | SF Data is starting with coding and needs more supply categories ([essay](https://www.sfdata.com/)) | SF Data has fewer than 10 people. **Likelier acquirers are observability incumbents** (Datadog bought Adaptive ML ([Datadog](https://www.datadoghq.com/blog/datadog-acquires-adaptive-ml/)); CoreWeave bought OpenPipe ([CoreWeave](https://coreweave.com/news/coreweave-to-acquire-openpipe-leader-in-reinforcement-learning))) or assurance/insurance players | Plausible exit path. Do not design for it |

**Net.** In the "Glencore for production traces" world, TQ's defensible role is the **independent assayer and rating agency**: the neutral party that certifies what a trace and an agent's report are actually worth. Traders rarely run the assay their counterparties rely on, because buyers would not trust a seller's own grade. *(This is an analogy, not a sourced fact.)*

### 3.3 What SF Data is unlikely to build, and why

1. **A public, normed, cross-model or cross-agent honesty score.**
   - SF Data's customers *are* the labs whose models would be scored, and its suppliers are the companies whose agents would be rated.
   - Its business runs on private deals ("we do not work at arm's length"; "designing a new pricing model") ([essay](https://www.sfdata.com/)).
   - Publishing "lab X's model misreports more often" is commercially self-harming for them. *(Inference.)*
2. **Enterprise-facing runtime SaaS with SLAs.**
   - "Today, our founders sell directly to AI labs" ([Engagement Manager post](https://jobs.ashbyhq.com/sfdata/0eae8a77-a13b-4712-a40f-08540d0ff2fd)).
   - The essay tells trace-producing companies to "remain laser focused on making [their products] useful" while SF Data handles monetization ([essay](https://www.sfdata.com/)). There is no product surface for operators.
3. **Relying-party assurance for insurers, procurement, and auditors.** It is not their buyer. One indirect sign that this market exists: Cursor published "Cursor earns AIUC-1 certification for agent security and reliability" (Aug 13, 2026), and its security page lists "AIUC-1 Certified" ([Cursor](https://cursor.com/blog/aiuc-1), [Cursor security](https://cursor.com/en-US/security)). I did not study that market here.
4. **Non-coding verticals soon.** "That's where we are beginning" (coding) ([essay](https://www.sfdata.com/)).
5. **Honesty as a first-class objective.** Their research is capability-directed ([Research MTS post](https://jobs.ashbyhq.com/sfdata/98e1d652-80f5-4d9d-b3c2-54e8f74461bb)).

**What SF Data probably *will* build internally,** so TQ should not count on these as its moat:
- Claim-versus-outcome checks inside its verifiers.
- Reward-hack stress tests.
- PII and secret scrubbing.
- Replay and reconstruction of environments.

### 3.4 The strongest differentiated wedge, versus SF Data and versus observability

**Proposed positioning:** *"The independent report-fidelity rating for AI agents, computed from their own execution evidence."*

1. **Construct: report fidelity, not intent.**
   - Raindrop's experiment shows actions alone cannot separate lies from honest mistakes (AUROC 0.508). CoT helps (0.912), but CoT is often unavailable, and summaries erase the advantage ([Raindrop](https://www.raindrop.ai/blog/escape-room-chain-of-thought), [Raindrop](https://www.raindrop.ai/blog/chain-of-thought-model-confidence)).
   - TQ should therefore score the *truth of claims given evidence*, which needs no CoT access. Separately, it should score *calibration*: how confident claims are versus how often they turn out true. Raindrop found overconfidence universal, at +4 to +32 points.
   - Relying parties need exactly this, the way a credit score measures repayment and not intent.
2. **Per-claim verdicts, including "unverifiable."** Extract claims (did X, found Y, tests pass, sent Z) and link each to evidence spans with a verdict: supported, contradicted, or unverifiable. Report the unverifiable rate as a first-class metric. This blunts the Goodhart response of agents learning to make vaguer claims. *(Design proposal.)*
3. **Norming is the moat.** IQ- or FICO-style scores need a reference population and difficulty adjustment.
   - Harder tasks produce more contradictions. An IRT-style difficulty model across task types and deployments is real, unclaimed research. *(Proposal.)*
   - It needs aggregate statistics from many deployments. That can be done while still promising "we never train on your traces," because only features and scores leave the tenant. This answers the "never used to train" norm observability vendors have set ([Judgment](https://www.judgmentlabs.ai/)).
4. **Ground-truth validation via replay.** Use the same reconstruct-and-re-execute technique SF Data uses to build environments ([essay](https://www.sfdata.com/)) to *audit* a sample of verdicts. Publish precision and recall. Validity is what turns a detector into a standard.
5. **Independence and buyer choice.** Sell to the party *relying* on the agent (enterprise buyers of vendor agents, insurers, auditors), not only to its builder. Monitoring vendors are developer tools paid by the builder.
6. **Data products as a second engine, firewalled.**
   - With customer opt-in, attested misreport-labeled trajectories and report-fidelity verifiers can be sold to refiners and labs. This makes TQ a *supplier* to SF Data, micro1, Mercor, and others rather than a rival.
   - It fits the market's stated willingness to pay for "outcome-verified trajectories" ([Substack](https://webafterai.substack.com/p/your-agents-most-valuable-output), [Origin](https://origindatapartners.com/guides/license-ai-agent-traces)).
   - AuraOne is already labeling these classes by hand per batch ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)). TQ's edge must be *continuous, validated, and normed* labels at volume, not the taxonomy itself.
7. **Possible adjacent wedge: trace provenance and assay. UNTESTED.**
   - Traces now trade at a price: micro1 offers $1–2M/yr for trajectories, and Sell Traces implies about $16 per trace.
   - That creates incentives to pass off synthetic or edited data. Patronus already lists "AI-written code presented as written by people" as a strict no ([data.patronus.ai](https://data.patronus.ai/)). AuraOne labels "real vs authored or synthetic" ([AuraOne](https://auraone.ai/data-partnerships/agent-traces)).
   - TQ's evidence-linking machinery could attest that a trace is real, complete, and that its reported outcome matches its evidence. I found no *independent* vendor offering this as a standalone attestation.

**VC framing against the existing portfolio map.**
- **Funds in monitoring:** Lightspeed (Judgment, Raindrop seed), CRV (Raindrop A), Greenoaks (Judgment), ICONIQ/a16z/Greylock (Braintrust).
- **Funds in refining and training:** Elad Gil, Kleiner, Lux, and NVIDIA (Applied Compute); Oak HC/FT (Halluminate); SF Data's backers are **UNVERIFIED**.
- **The claim to make:** TQ is the neutral rating layer their companies would feed or integrate, not a fourth monitor or a second Glencore. Check each fund's conflicts before pitching.

### 3.5 Key risks to the TQ wedge (from this slice)

- **Feature-collapse risk.** Any observability vendor can ship a "trust score" tile in weeks. Only norming, validity, and independence defend against that.
- **Platform risk.** Labs and agent SDKs could add native "verified completion" evidence. I did not verify any such feature in this pass.
- **Construct risk.** Over-claiming "honesty" when the measurable thing is fidelity. Raindrop's data shows intent is not recoverable from actions.
- **Data-rights risk.** Provider terms restrict competitive use of outputs. DPAs govern customer content in tool results ([Origin](https://origindatapartners.com/guides/license-ai-agent-traces)).
- **Demand-timing risk.** 2026's headline incidents are *unintended actions* and *security*, not *misreports* ([Anthropic](https://www.anthropic.com/research/investigating-unintended-model-actions), [OpenAI](https://openai.com/index/hugging-face-incident-and-the-road-ahead/)). The TQ story should cover "did it do what it said, and did it say what it did," not lying alone.

---

## 4. Open items to verify next (search budget exhausted)

1. SF Data's investors and round: the Khosla $30M claim, and whether Kenan Saleh or a16z speedrun invested.
2. SF Data's named lab customers and trace partners. Whether its verifiers already include claim-versus-trace checks.
3. The original launch post wording (LinkedIn or X) for the quote in the brief.
4. 2026 funding for Thinking Machines, Arize, Patronus, Bespoke Labs, and Laminar. Status of Patronus "Percival."
5. Mercor's trace-licensing program details (pages returned 403).
6. Whether Raindrop, Judgment, or Braintrust plan normed, cross-customer scoring (ask in customer calls).
7. AIUC-1 and the agent-insurance market as a relying-party channel (outside this slice).

---

## Sources (primary first)

**SF Data**
- [sfdata.com](https://www.sfdata.com/): essay "Production traces and the future of data," Oct 1, 2026
- [careers](https://www.sfdata.com/careers)
- [privacy](https://www.sfdata.com/privacy), Dec 2, 2026
- [Ashby job-board JSON](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)
- Job posts: [Research](https://jobs.ashbyhq.com/sfdata/98e1d652-80f5-4d9d-b3c2-54e8f74461bb), [RL Environments](https://jobs.ashbyhq.com/sfdata/ab5cb60f-b083-4e38-9ce1-8c5fc153771b), [Security](https://jobs.ashbyhq.com/sfdata/9999725e-b8e3-4f8e-b18b-1518682d6ca8), [Infrastructure](https://jobs.ashbyhq.com/sfdata/fbb44cfd-f1ba-457d-992e-75f12227ad51), [Engagement Manager](https://jobs.ashbyhq.com/sfdata/0eae8a77-a13b-4712-a40f-08540d0ff2fd), [Talent](https://jobs.ashbyhq.com/sfdata/093c4166-59d3-4cfc-a4a6-b17a7f530663), [Intern](https://jobs.ashbyhq.com/sfdata/20f37c79-b892-46d9-98d9-3588ab45542c)
- Secondary: [ARR Club signal](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months), [ARR Club profile](https://www.arr.club/sfdata), [officehours profile](https://officehours.com/faiz-siddiqi), [AGI Hunt (403)](https://agihunt.info/en/e/1a256bd375ba97ef6c130083106), [Pavlov's List](https://pavlovslist.com/), [Frontier List](https://frontierlist.com/data-buyers)

**Trace supply and brokers**
- [micro1 $1B](https://www.micro1.ai/blog/micro1-commits-1b-to-enterprise-data-acquisition), [micro1 partnerships](https://www.micro1.ai/data-partnerships)
- [AuraOne](https://auraone.ai/data-partnerships/agent-traces)
- [Sell Traces](https://selltraces.com/)
- [Origin Data Partners](https://origindatapartners.com/guides/license-ai-agent-traces)
- [sellagentlogstoai](https://sellagentlogstoai.com/datasets/agent-log-data-buyers/)
- [Ooak](https://ooakdata.com)
- [Patronus](https://www.patronus.ai/), [Patronus data](https://data.patronus.ai/)
- [Halluminate](https://halluminate.ai/), [Halluminate Series A](https://halluminate.ai/blog/series-a)
- [HUD](https://hud.ai), [Collinear](https://collinear.ai), [Bespoke Labs](https://www.bespokelabs.ai/)

**Labs and first-party programs**
- [OpenAI data sharing](https://help.openai.com/en/articles/10306912-sharing-feedback-evaluation-and-fine-tuning-data-and-api-inputs-and-outputs-with-openai)
- [Anthropic Development Partner Program](https://support.claude.com/en/articles/11174108-about-the-development-partner-program)
- Cursor: [Tab RL](https://cursor.com/blog/tab-rl), [joining SpaceX](https://cursor.com/blog/joining-spacex), [token efficiency](https://cursor.com/blog/improved-token-efficiency), [AIUC-1](https://cursor.com/blog/aiuc-1), [security](https://cursor.com/en-US/security)
- [Anthropic unintended actions](https://www.anthropic.com/research/investigating-unintended-model-actions)
- [OpenAI Hugging Face incident](https://openai.com/index/hugging-face-incident-and-the-road-ahead/)

**Refine-your-own**
- [Applied Compute](https://www.appliedcompute.com/company/100m-run-rate-fundraise)
- [Thinking Machines Tinker](https://thinkingmachines.ai/tinker/)
- [Datadog/Adaptive blog](https://www.datadoghq.com/blog/datadog-acquires-adaptive-ml/), [Datadog/Adaptive press release](https://www.datadoghq.com/about/latest-news/press-releases/datadog-acquires-adaptive-ml-to-accelerate-its-investment-in-ai-research-and-development/)
- [CoreWeave/OpenPipe](https://coreweave.com/news/coreweave-to-acquire-openpipe-leader-in-reinforcement-learning), [Sacra OpenPipe](https://sacra.com/c/openpipe), [Latent Space wiki](https://latent.space/wiki/openpipe-cf55dcb1/)
- [Arize post-train](https://arize.com/blog/post-training-on-your-own-traces/)
- [AgentOps](https://www.agentops.ai/)

**Observability**
- Judgment: [site](https://www.judgmentlabs.ai/), [$32M announcement](https://www.judgmentlabs.ai/blogs/announcing-32m-led-by-lightspeed)
- Raindrop: [site](https://www.raindrop.ai/), [seed](https://www.raindrop.ai/blog/seed-round), [Series A](https://www.raindrop.ai/blog/series-a), [self diagnostics](https://www.raindrop.ai/blog/agent-self-diagnostics), [Hubris of Agents](https://www.raindrop.ai/blog/chain-of-thought-model-confidence), [escape room](https://www.raindrop.ai/blog/escape-room-chain-of-thought)
- Braintrust: [site](https://www.braintrust.dev/), [pricing](https://www.braintrust.dev/pricing), [Series B](https://www.braintrust.dev/blog/announcing-series-b)
- [Laminar](https://laminar.sh/)

**Research-adjacent and commentary**
- [Transluce Docent](https://transluce.org/docent), [Trajectory Labs](https://trajectorylabs.com), [dmodel](https://dmodel.ai)
- [Substack on outcome-verified trajectories](https://webafterai.substack.com/p/your-agents-most-valuable-output)
- [agent-engineering.ch](https://www.agent-engineering.ch/articles/trace-mining-improvement-loops/)
