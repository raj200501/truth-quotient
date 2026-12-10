# 03 — Human/Expert Data Labs: Landscape, Jan 2025 → Dec 2026

**Status (2026-12-10): historical.** Written for the old say-do-gap score thesis under the working name Truth Quotient;
its conclusions and recommendations are superseded by [`research/thesis/FINAL_THESIS.md`](../thesis/FINAL_THESIS.md).

*Prepared 2026-12-09 for the Truth Quotient (TQ) effort. Scope: Mercor, Surge AI, Scale AI (incl. Outlier and the Meta aftermath), Handshake AI, micro1, Snorkel, Labelbox/Alignerr, Turing, Invisible, Toloka, Prolific, Deccan AI, Datacurve, Sepal AI, and 2025–26 newcomers and M&A.*

**Method and confidence.**
- I did live web research on 2026-12-09. The session-wide web-search budget ran out after about 40 searches. After that I could only fetch specific primary or already-surfaced pages, so some items rest on secondary aggregators and are marked as such.
- Every factual claim has a link. **UNVERIFIED** means I could only see the claim in a search-result summary, an aggregator, or my own recollection, and could not confirm it on a primary or reputable secondary page.
- **Read revenue carefully.** Most figures in this sector are *gross* run-rates that include contractor pass-through, and 60–70% of gross is typically paid out to experts ([Dealroom, Jul 2026](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/)). Never compare them 1:1 with software ARR.

---

## 0. TL;DR: what matters for Truth Quotient

1. **Human data was not displaced in 2026. It grew sharply and was repackaged.**
   - Mercor reports about **$3B gross run-rate** and raised **$750M at a $20B valuation** (Nov 10, 2026) ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)).
   - Handshake AI's training business was about **$1B gross / about $300M net** (Apr 2026) ([Dealroom/The Information](https://dealroom.co/news/127345-handshake-s-arr-crosses-1b-as-ai-training-revenue-surges/)).
   - micro1 reached a **$1B run-rate** (Oct 2026) and raised at a $4B valuation ([Dealroom](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)).
   - Snorkel reached **$375M ARR** and raised at $3.5B (Sep 2026) ([TechCrunch via Yahoo](https://finance.yahoo.com/technology/ai/articles/snorkel-ai-triples-valuation-3-215643310.html)).
   - Surge has had **>$1B revenue since 2024** with no outside capital ([Reuters via AOL](https://www.aol.com/news/exclusive-scale-ais-bigger-rival-152327362.html)).
   - What changed is the packaging. Expert labor is now sold as **RL environments, rubrics/verifiers, off-the-shelf datasets and evals** rather than labels.
2. **Every major data lab now sells RL environments and evals, and in 2026 several moved into enterprise *production* evaluation.** "Score production traces" is therefore **not** a white space on its own. Examples:
   - Surge: "production monitoring" ([surgehq.ai/enterprise](https://www.surgehq.ai/enterprise)).
   - Deccan: "Helix captures live production traces and scores them against defined rubrics in real time" ([deccan.ai](https://www.deccan.ai/)).
   - micro1: "Cortex… improving AI agent performance in production" ([micro1.ai](https://www.micro1.ai/)).
   - Labelbox: "Recursion", where a grader agent scores every run and every tool call is logged ([labelbox.com](https://labelbox.com/)).
   - Invisible: "Synapse" evals ([invisibletech.ai](https://invisibletech.ai/)).
   - Mercor: "Enterprise AI… quality guardrails" ([Sacra](https://sacra.com/c/mercor/)).
3. **The closest thing to a "say-do gap" metric already exists, inside a data-lab benchmark.** Toloka Arena (Nov 2026) measures "silent failures", where the conversation passes the judge but the records are wrong.
   - Among top-10 models, about half of failed attempts passed the conversation assessment.
   - False statements or unauthorized promises occur in **5% (typical) to 33% (worst)** of attempts ([Toloka](https://toloka.ai/blog/what-the-scores-dont-tell-you-about-ai-agents-on-toloka-arena/)).
   - It is simulated, not production, not normed, and not productized as a score. But the concept is visible to incumbents.
4. **I found no data lab offering a neutral, cross-deployment, normed (percentile) trust score built on claims-vs-execution evidence.** The structural blocker is independence: their revenue comes from about 12 frontier labs ([Sacra](https://sacra.com/c/surge-ai/)). Neutrality has proven to be a purchase criterion: Google, OpenAI and Microsoft pulled back from Scale after Meta bought 49% ([TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)).
5. **Concentration is the industry's weak point.**
   - About 12 frontier labs account for Surge's >$1B ([Sacra](https://sacra.com/c/surge-ai/)).
   - Deccan's top 5 customers are about 80% of revenue ([TechCrunch](https://techcrunch.com/2026/03/25/deccan-ai-raises-25m-as-ai-training-push-relies-on-india-based-workforce/)).
   - Over 75% of the revenue of about 50 training-data/RL-environment vendors sits with Scale, Surge, Mercor and Handshake. This comes from a Mercor-sponsored newsletter summarizing a podcast with Mercor's CEO, so treat it as directional ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
   - Single-customer shocks are real: Meta paused Mercor indefinitely after its breach ([TechCrunch](https://techcrunch.com/2026/04/09/after-data-breach-10b-valued-startup-mercor-is-having-a-month)), and Google had planned about $200M of 2025 spend with Scale before cutting ties ([TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)).
6. **Labs and apps are in-sourcing and harvesting their own traces.**
   - OpenAI is building a "significant in-house human-data team" while still using vendors. This is per Sourcery's summary of a podcast with Mercor's CEO, not an OpenAI statement ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
   - Anthropic trains on opted-in consumer chats and Claude Code sessions, with 5-year retention ([Anthropic, Aug 28 2025](https://www.anthropic.com/news/updates-to-our-consumer-terms)).
   - Cursor retrains Tab via online RL on 400M+ daily requests ([Cursor, Sep 2025](https://cursor.com/blog/tab-rl)).
   - So third-party trace access will come from **deployers**, not model labs.
7. **Prices.**
   - Expert hourly rates:
     - $10–$700/hr range: Deccan ([TechCrunch](https://techcrunch.com/2026/03/25/deccan-ai-raises-25m-as-ai-training-push-relies-on-india-based-workforce/)).
     - Average >$85/hr: Mercor ([TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350m-series-c/)).
     - $100–125/hr for specialists: Handshake ([Sacra](https://sacra.com/c/handshake/)).
     - Average $80/hr: Alignerr ([alignerr.com](https://www.alignerr.com/)).
   - **No public per-environment price.** Pricing "only surface[s] in direct engagement" ([rl-list](https://www.rl-list.com/)).
   - Anthropic leaders discussed spending **>$1B on RL environments** over a year (The Information, via [TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
8. **Data labs are acquisitive and are realistic acquirers of a TQ company.**
   - Mercor bought Sepal AI and Deeptune.
   - Handshake bought Cleanlab, a label-quality company.
   - Meta bought 49% of Scale.
   - Caveat: being acquired by a vendor to labs would destroy a neutrality moat.

**Implication.** Against data labs, the defensible wedge has three parts:
- **Independence.**
- **Ground truth from real deployments**, built by checking what agents claim against their execution traces.
- **A norming population** that makes a percentile score meaningful.

Sell the score to deployers, insurers and procurement. Keep honesty-training data as a walled-off by-product that data labs can *distribute* (Section 10).

---

## 1. Snapshot table (late 2026)

| Company | Latest priced round (date) | Valuation | Revenue / run-rate (basis) | Named investors | Concentration notes | Late-2026 offering focus |
|---|---|---|---|---|---|---|
| **Mercor** | $750M Series D incl. employee tender; announced Nov 10, 2026; no lead named ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)) | $20B | ~$3B gross run-rate (Foody, Nov 2026) ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b), [CellCog](https://cellcog.ai/blog/mercor-series-d-20-billion/)); $2B gross Jun 2026 ([Dealroom](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/)) | Nvidia, Salesforce, Benchmark, Felicis, General Catalyst, Apollo-affiliated funds, Sapphire, StepStone, XTX, Zoom, G Squared, Glade Brook, Fundomo ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)) | ~120 customers; foundation-model customer line "flat from 2025", enterprise drives growth (chart read by eye, [CellCog](https://cellcog.ai/blog/mercor-series-d-20-billion/)) | Expert data, rubrics, APEX evals, RL environments (Deeptune), Enterprise AI |
| **Surge AI** | None; bootstrapped. 2025 talks at ≥$15–25B not closed as of Oct 2026 ([rl-list citing Forbes](https://www.rl-list.com/vendors/surge-ai)) | Not priced; ~$24B implied by Forbes' $18B estimate for Chen's ~75% ([Forbes AU](https://www.forbes.com.au/news/billionaires/how-this-google-alum-became-a-low-key-ai-billionaire/)) | $1.2B revenue 2024 (Bloomberg, via [Wikipedia](https://en.wikipedia.org/wiki/Surge_AI)); ">$1B" ([Reuters](https://www.aol.com/news/exclusive-scale-ais-bigger-rival-152327362.html)) | None | ~12 frontier labs ([Sacra](https://sacra.com/c/surge-ai/)); Google contract >$100M/yr ([Forbes AU](https://www.forbes.com.au/news/billionaires/how-this-google-alum-became-a-low-key-ai-billionaire/)) | Off-the-shelf data + RL envs, post-training runs, enterprise eval + production monitoring, 15+ in-house benchmarks |
| **Scale AI** | Meta $14.3B for 49% (Jun 2025) ([TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)) | ~$29B ([Reuters](https://www.aol.com/news/exclusive-scale-ais-bigger-rival-152327362.html)) | $870M 2024 ([Reuters](https://www.aol.com/news/exclusive-scale-ais-bigger-rival-152327362.html)); "just shy of $1B" 2025, >$1B expected 2026 (Forbes via BI, as reported by [US Layoff Radar](https://uslayoffradar.com/news/2026-12-05-scale-ai)) | Meta (49%) | Lost Google (~$200M planned for 2025) and OpenAI; Microsoft pulled back ([TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)) | Data via Outlier, Scale Labs/SEAL evals, RL envs, enterprise and government apps |
| **Handshake AI** | No new priced round found; last $200M Series F, Jan 2022 ([Sacra](https://sacra.com/c/handshake/)) | ~$3.3B (2022) ([TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others)) | AI training ~$1B gross / ~$300M net (Apr 2026) ([Dealroom](https://dealroom.co/news/127345-handshake-s-arr-crosses-1b-as-ai-training-revenue-surges/)) | Coatue (2022 lead) ([Sacra](https://sacra.com/c/handshake/)) | Supplies 8 top labs incl. OpenAI ([TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others)) | Expert data; Cleanlab label-auditing; moving into evals and RL envs ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)) |
| **micro1** | Series B, Sep–Oct 2026, led by Dream Ventures ([Dealroom](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)); ">$100M" (Forbes headline, [link](https://www.forbes.com/sites/annatong/2026/09/22/this-25-year-old-raised-over-100-million-for-his-ai-data-startup-at-a-4-billion-valuation/); paywalled, not read) | $4B | $1B run-rate (Oct 12, 2026; gross/net not stated) ([Dealroom](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)) | Dream Ventures, Microsoft, LG, Javelin, Flybridge, G Squared, Up Partners | Labs incl. Microsoft, plus Fortune 100 ([TechCrunch](https://techcrunch.com/2025/12/04/micro1-a-scale-ai-competitor-touts-crossing-100m-arr)) | "Realm" RL envs, "Cortex" production agent evals, robotics data, off-the-shelf/synthetic |
| **Snorkel AI** | $350M Series E (Sep 22, 2026) | $3.5B | $375M ARR, 18× YoY; expert payments booked in COGS ([TechCrunch via Yahoo](https://finance.yahoo.com/technology/ai/articles/snorkel-ai-triples-valuation-3-215643310.html)) | Insight, S32 (leads), Addition, Lightspeed, Greylock, GV, Wells Fargo | Not disclosed | "Data-as-a-service" datasets, RL envs, hybrid synthetic + SMEs |
| **Labelbox / Alignerr** | Series E >$100M (equity + credit facility), Oct 14, 2026 ([Labelbox](https://labelbox.com/blog/labelbox-series-e/)) | $1.25B pre-money | Undisclosed; "profitable", >5× YoY | Infinitum (lead), a16z, Wipro Ventures, B Capital, Tau, Snowpoint | 250+ customers; claims 90%+ of leading US labs | Horizon RL envs / WorldSim; Recursion agents; Alignerr expert network |
| **Turing** | $111M Series E (Mar 2025) ([SIA mention](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)) | $2.2B (reported; primary not read, **UNVERIFIED**) | ~$300M run-rate claimed Jan 2025 (**UNVERIFIED**, aggregator) | Not verified | Logos shown: Anthropic, Gemini, Nvidia, Snowflake ([turing.com](https://www.turing.com/)) | RL gyms, off-the-shelf datasets, "Turing Frontier" US-expert platform (Apr 2026), enterprise AI |
| **Invisible** | $100M growth round, Sep 16, 2025; Vanara Capital lead ([Invisible](https://invisibletech.ai/fundraise)) | $2B | $134M 2024 revenue ([Sacra](https://sacra.com/research/handshake-vs-mercor/)); "profitable" | Vanara et al. | Logos: Cohere, Microsoft, AWS | RL envs, Synapse evals, Benchmark Integrity Project, enterprise ops platform |
| **Toloka** | Bezos-led investment, May 7, 2025 ([Reuters link via Toloka newsroom](https://www.reuters.com/business/amazons-bezos-leads-new-investment-ai-data-company-toloka-2025-05-07/)); amount **UNVERIFIED** (recollection: ~$72M) | **UNVERIFIED** | **UNVERIFIED** | Bezos Expeditions | Unnamed "frontier AI lab", "big tech" | RL envs, MCP replicas, computer-use testbeds, Arena (process checks) |
| **Prolific** | "$32M in Series A funding" ([prolific.com/about](https://www.prolific.com/about)); date **UNVERIFIED** | n/a | n/a | n/a | Ai2 case study | HUMAINE leaderboard, agentic evals, human-feedback API |
| **Deccan AI** | $25M Series A (Mar 25, 2026) | Undisclosed | "Double-digit million" run-rate, 10× YoY ([TechCrunch](https://techcrunch.com/2026/03/25/deccan-ai-raises-25m-as-ai-training-push-relies-on-india-based-workforce/)) | A91 (lead), Susquehanna, Prosus | **Top 5 customers ≈80% of revenue**; Google DeepMind, Snowflake | STARK RL envs, Helix live-trace evals, enterprise agents |
| **Datacurve** | $15M Series A (Oct 9, 2025), Chemistry ([TechCrunch](https://techcrunch.com/2025/10/09/datacurve-raises-15-million-to-take-on-scaleai)) | Undisclosed | Undisclosed | Chemistry, plus angels from DeepMind, Anthropic and OpenAI | n/a | Coding data via bounties (>$1M paid) |
| **Sepal AI** | Acquired by Mercor (PitchBook: Feb 6, 2026) ([PitchBook](https://pitchbook.com/profiles/company/639950-14); [Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b) lists it as Mercor's first acquisition) | n/a | n/a | YC; ~$0.5M raised ([rl-list](https://www.rl-list.com/)) | n/a | Training data and eval benchmarks |

---

## 2. Company profiles

### 2.1 Mercor: the 2026 category leader by growth
**Funding path** ([TechCrunch Feb 2025](https://techcrunch.com/2025/02/20/mercor-an-ai-recruiting-startup-founded-by-21-year-olds-raises-100m-at-2b-valuation); [TechCrunch Oct 2025](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350m-series-c/); [SIA Nov 2026](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)):

| Round | Date | Amount | Valuation | Lead |
|---|---|---|---|---|
| Series B | Feb 2025 | $100M | $2B | Felicis |
| Series C | Oct 27, 2025 | $350M | $10B | Felicis (with Benchmark, General Catalyst, Robinhood Ventures) |
| Series D | Nov 10, 2026 | $750M incl. employee tender | $20B | None named |

**Revenue trajectory (gross run-rate).**
- ~$500M in Sep 2025, then ~$1B in early 2026 ([Dealroom](https://dealroom.co/news/127345-handshake-s-arr-crosses-1b-as-ai-training-revenue-surges/)).
- **$2B in Jun 2026**; free-cash-flow profitable; 60–70% paid out to contractors, so Dealroom estimates net at about $600–800M ([Dealroom](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/)).
- **~$3B by Nov 2026**, "up from $1 million in 27 months" ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)). Sacra estimates $3B at end of Oct 2026 and $614M gross in H1 2026 ([Sacra](https://sacra.com/c/mercor/)).

**Supply side.**
- Network of 5M+ experts ([Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)), but only about 30,000 are weekly active ([Dealroom](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/)).
- About 70% of talent arrives via referral ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
- Average pay was >$85/hr in Oct 2025, when payouts were >$1.5M/day ([TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350m-series-c/)). Payouts were >$2M/day by mid-2026 ([Dealroom](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/)) and about $5M/day by Nov 2026, per an interviewer's note ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
- Mercor's business model is "an hourly finder's fee and matching rate" ([TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350m-series-c/)).

**Offering evolution.**
- It started as an AI recruiter, then supplied experts for SFT and RLHF, then rubrics and tasks ("5M+ domain experts who build tasks and scoring rubrics", [Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)).
- It publishes the public **APEX** benchmarks. On APEX-Agents, frontier agents finish under 25% of tasks on the first try ([Sacra](https://sacra.com/c/mercor/)).
- **RL environments:** it acquired Sepal AI (Feb 2026, per PitchBook) and **Deeptune** (Jul 9, 2026). Deeptune is a16z-backed, raised a $43M Series A, and builds simulated Excel, Salesforce and Slack worlds ([Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)).
- **Enterprise:** "Mercor Enterprise AI" covers workflow capture, agent spec, quality guardrails and continual learning ([Sacra](https://sacra.com/c/mercor/)). In the Series D announcement, Foody said "Every job in the economy will need its own agents" ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)).

**Customers.**
- Named customers include OpenAI, Anthropic and Meta ([Sacra](https://sacra.com/c/mercor/)). Foody says all of the "Magnificent Seven" except Tesla are customers ([Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)).
- Customer count is about 120. Growth is now coming from enterprises while the frontier-lab line is flat (chart read by eye) ([CellCog](https://cellcog.ai/blog/mercor-series-d-20-billion/)).

**March 2026 breach: the most important controversy in the sector.**
- What happened: a LiteLLM supply-chain compromise, disclosed Mar 31, 2026. Lapsus$ claimed about 4TB was taken ([TechCrunch](https://techcrunch.com/2026/04/09/after-data-breach-10b-valued-startup-mercor-is-having-a-month)).
- Claimed contents: source code, a user DB, about 3TB of interview videos and ID documents, and data on 40k+ contractors ([StrikeGraph](https://www.strikegraph.com/blog/the-mercor-breach-exposed-silicon-valleys-fragile-ai-supply-chain); secondary).
- Customer reaction: Meta paused all contracts indefinitely (per Wired). OpenAI investigated but did not pause ([TechCrunch](https://techcrunch.com/2026/04/09/after-data-breach-10b-valued-startup-mercor-is-having-a-month)).
- Litigation: five contractor suits were filed Apr 1–7, 2026, led by *Gill v. Mercor.io Corp.* in N.D. Cal. ([StrikeGraph](https://www.strikegraph.com/blog/the-mercor-breach-exposed-silicon-valleys-fragile-ai-supply-chain)).
- Mercor's later position: by July, Foody claimed "Every frontier lab has expanded their relationship with us since the data breach" ([Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)).

### 2.2 Surge AI: bootstrapped, highest quality brand, now publishing benchmarks
- **Financials.** Founded 2020. Revenue was >$1B in 2024 and it is profitable. Reuters reported in Jul 2025 that it sought up to $1B at >$15B ([Reuters via AOL](https://www.aol.com/news/exclusive-scale-ais-bigger-rival-152327362.html)). Bloomberg reported talks at ≥$25B ([Bloomberg](https://www.bloomberg.com/news/articles/2025-07-30/scale-rival-surge-ai-in-talks-for-funding-at-25-billion-value)). As of Oct 2026, Forbes reports it still had **no outside funding** ([rl-list](https://www.rl-list.com/vendors/surge-ai)).
- **Concentration.** About 12 frontier-lab customers drive revenue ([Sacra](https://sacra.com/c/surge-ai/)). Google's contract grew to more than $100M per year ([Forbes AU](https://www.forbes.com.au/news/billionaires/how-this-google-alum-became-a-low-key-ai-billionaire/)).
- **Pay and supply.**
  - Approved contractors earn 30–40¢ per working minute, about $18–24/hr ([Sacra](https://sacra.com/c/surge-ai/)).
  - Its DataAnnotation brand lists "up to" $50/hr (general), $150+/hr (coding) and $125+/hr (professional/STEM) ([dataannotation.tech](https://www.dataannotation.tech/)).
- **2026 pivot to products.** The homepage pitches "New Frontier data and RL environments, off the shelf." It also does "Post-Training Runs" on open models (Kimi, Qwen, GLM) ([rl-list](https://www.rl-list.com/vendors/surge-ai)).
- **Enterprise offer.** "Evaluate / Improve / Train", including **production monitoring**: "Outputs are evaluated over time to catch regressions, quality drift, and new failure modes" ([surgehq.ai/enterprise](https://www.surgehq.ai/enterprise)).
- **Benchmarks as marketing.** It had more than a dozen benchmarks by Nov 2026, including DAYJOB, GDP.xlsx, GDP.pdf, sudo L7, Riemann-Bench and HANDBOOK.md ([Wikipedia](https://en.wikipedia.org/wiki/Surge_AI); [rl-list](https://www.rl-list.com/vendors/surge-ai)). "DAYJOB: Accounting" is framed as "Can AI agents be trusted with the books?" ([surgehq.ai](https://www.surgehq.ai/)), which is trust-adjacent positioning.
- **Customer signals (mixed).**
  - rl-list says Anthropic's Claude Sonnet 5 system card used GDP.pdf but "could not reproduce Surge's numbers" (**UNVERIFIED**, secondary).
  - rl-list lists OpenAI as a former customer, ending Sep 2025 (**UNVERIFIED**). That conflicts with Foody's claim that OpenAI "still contracts with Surge" ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
- **Legal.** A proposed class action for worker misclassification was filed May 20, 2025 in SF Superior Court ([Bloomberg Law](https://news.bloomberglaw.com/litigation/ai-training-firm-surge-ai-hit-with-worker-misclassification-suit)). No ruling had been reported as of Nov 2026 ([Wikipedia](https://en.wikipedia.org/wiki/Surge_AI)).

### 2.3 Scale AI (and Outlier): the Meta deal and its aftermath
- **The deal.** Meta paid $14.3B for 49%, and Alexandr Wang moved to Meta. Google had planned about $200M of 2025 spend and moved to cut ties. Microsoft also pulled back. OpenAI had already decided earlier to wind down ([TechCrunch, Jun 14 2025](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)). This is the clearest market evidence that **neutrality is a buying criterion** in this industry.
- **2025 fallout.**
  - Jul 2025: 200 employees cut from the data-labeling business ([TechCrunch](https://techcrunch.com/2025/08/29/cracks-are-forming-in-metas-partnership-with-scale-ai/)). Bloomberg put this at 14% of staff, plus 500 contractors (as cited by [US Layoff Radar](https://uslayoffradar.com/news/2026-12-05-scale-ai)).
  - Meta's TBD Lab trained with Surge and Mercor, and some researchers called Scale's data "low quality". Meta disputed the quality claim ([TechCrunch](https://techcrunch.com/2025/08/29/cracks-are-forming-in-metas-partnership-with-scale-ai/)).
  - It won a $99M US Army contract (same source).
- **Scale's own 2025 results** ([Scale blog, Jan 22 2026](https://scale.com/blog/scales-next-era-building-for-2026)):
  - "well over $1B in new business"; "biggest revenue year in company history"; the data business is "now profitable".
  - SEAL launched 15 new benchmarks and ran 450+ evaluations across 50+ models.
  - Department of War contracts totalled about $200M.
  - Its stated 2026 plan is to "train models in more realistic reinforcement learning environments".
- **Revenue.** "Just shy of $1B" in 2025, with >$1B expected in 2026 (Forbes via BI, as reported by [US Layoff Radar](https://uslayoffradar.com/news/2026-12-05-scale-ai); secondary).
- **Leadership.** **Francis deSouza** (ex-Google Cloud COO, ex-Illumina CEO) became CEO effective Aug 10, 2026. The stated focus is enterprises, governments, and "provable outcomes" ([Scale](https://scale.com/blog/scale-appoints-new-ceo)).
- **Dec 4, 2026.** "Dozens" of frontier-data team roles were eliminated "to align with changing client demands". Outlier was not affected ([US Layoff Radar citing BI](https://uslayoffradar.com/news/2026-12-05-scale-ai)).
- **Evals and honesty.** Scale co-built **MASK** with CAIS, an honesty benchmark distinct from accuracy. It found frontier models "show a substantial tendency to lie when pressured" ([mask-benchmark.ai](https://www.mask-benchmark.ai/)).
- **Current leaderboards.** These include HiL-Bench (whether agents recognize information gaps), MCP Atlas, SWE Atlas and the Remote Labor Index ([labs.scale.com](https://labs.scale.com/leaderboard)). Scale Labs launched Mar 9, 2026 ([Wikipedia](https://en.wikipedia.org/wiki/Scale_AI)).
- **Outlier** (Scale's contributor platform) claims 900K+ experts in 52 countries and $600M+ paid out. Current listings show "up to" $18–35/hr ([outlier.ai](https://outlier.ai/)).
- **Legal.** Wage-theft suits were filed Dec 2024 and Jan 2025, and a psychological-harm suit in Jan 2025 ([Wikipedia](https://en.wikipedia.org/wiki/Scale_AI), citing TechCrunch and SFGATE). Scale's trade-secret suit against Mercor was "voluntarily dismissed with prejudice" ([Sacra](https://sacra.com/c/mercor/); filing and dismissal dates **UNVERIFIED**).

### 2.4 Handshake AI: a job board turned data lab
- **Growth.**
  - Launched Jan 2025 ([Sacra](https://sacra.com/c/handshake/)).
  - Gross AI-training run-rate went from $550M (Jan 2026) to about $1B (Apr 2026); net about $300M. The total company is about $1.15B including roughly $150M from recruiting ([Dealroom/The Information](https://dealroom.co/news/127345-handshake-s-arr-crosses-1b-as-ai-training-revenue-surges/)).
  - The AI segment's gross margin is about 30%, versus about 80% for the job board ([Sacra](https://sacra.com/c/handshake/)).
  - About $2B run-rate in Jun 2026 has been attributed to The Information, but I saw it only via an aggregator (**UNVERIFIED**).
- **Supply.** 188k+ fellows and $500M+ in payouts. Pay is "up to $100/hr", with roles from $17/hr to $150/hr, and the program is US-only ([joinhandshake.com/ai](https://joinhandshake.com/ai/)). Sacra puts specialists at $100–125/hr ([Sacra](https://sacra.com/c/handshake/)).
- **Quality move.** It acqui-hired **Cleanlab** (Jan 28, 2026). Cleanlab's algorithms flag incorrect labels without a second human reviewer. Handshake supplies 8 top labs including OpenAI and was last valued at $3.3B (2022) ([TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others)).
- **Risk.** Sacra attributes part of the growth to customers leaving Scale and to Mercor's breach, which raises durability questions (search summary of [Sacra](https://sacra.com/research/handshake-indeed-for-data-labelers/); **UNVERIFIED** wording).

### 2.5 micro1: fastest ramp, synthetic and off-the-shelf margins
- **Run-rate trajectory.**
  - About $7M ARR at the start of 2025, then >$100M on Dec 4, 2025 ([TechCrunch](https://techcrunch.com/2025/12/04/micro1-a-scale-ai-competitor-touts-crossing-100m-arr)).
  - $500M gross by summer 2026; TechCrunch estimated net at $150–200M ([TechCrunch](https://techcrunch.com/?p=3155270)).
  - $1B on Oct 12, 2026; company-reported, unaudited, gross/net not stated ([Dealroom](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)).
- **Funding.** Series A was $35M at $500M (Sep 2025) ([TechCrunch](https://techcrunch.com/2025/12/04/micro1-a-scale-ai-competitor-touts-crossing-100m-arr)). The Series B at $4B was led by Dream Ventures, with Microsoft, LG and others, plus a ~$25M employee tender. The company has about 180 core staff ([Dealroom](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)).
- **Margins and synthetic shift.** Off-the-shelf datasets carry "gross margins of up to 80–90%", and micro1 is "increasingly generating synthetic data without human involvement". It has been criticized for reselling the same datasets to multiple clients. Ansari says micro1 does not sell to Chinese model makers ([TechCrunch](https://techcrunch.com/?p=3155270)).
- **Products.** "Realm" RL environments; "**Cortex**: the contextual evaluation platform for improving AI agent performance in production"; robotics data ([micro1.ai](https://www.micro1.ai/)).
- **Market claims (founder).** Human data is a $10–15B market that could reach about $100B within two years. Enterprise eval and human-data budgets could move "from 0% to at least 25% of product budgets" ([TechCrunch](https://techcrunch.com/2025/12/04/micro1-a-scale-ai-competitor-touts-crossing-100m-arr)).

### 2.6 Snorkel AI: from labeling software to data-as-a-service
- **Funding.** $350M Series E at $3.5B (Sep 22, 2026), led by Insight and S32. The prior round was $100M at $1.3B ([TechCrunch via Yahoo](https://finance.yahoo.com/technology/ai/articles/snorkel-ai-triples-valuation-3-215643310.html)).
- **Revenue.** $375M ARR, up 18× YoY. Expert payments are booked in COGS (same source).
- **Model.** It moved "last year" from labeling-automation software to selling finished datasets and RL environments, generated in a hybrid way by software/models plus SMEs (same source).

### 2.7 Labelbox / Alignerr: "data → environments → agents"
- **Series E** of >$100M in equity plus a credit facility (Oct 14, 2026), at a $1.25B pre-money valuation. Led by Infinitum, with a16z, Wipro Ventures, B Capital and others ([Labelbox](https://labelbox.com/blog/labelbox-series-e/)).
- **Metrics (company-stated).** Profitable, >5× YoY growth, 250+ customers, "90%+ of leading US AI labs", 4M+ experts.
- **Products.** Horizon/WorldSim produces "thousands of worlds" and "millions of graded trajectories". Labelbox frames its history as three chapters: data, environments, agents ([Labelbox](https://labelbox.com/blog/labelbox-series-e/)).
- **Recursion** runs agents where "A grader agent scores the outcome" and "every command, diff and tool call is recorded" ([labelbox.com](https://labelbox.com/)). This is trace capture plus grading, though not claim-vs-trace auditing.
- **Alignerr** (its expert marketplace) advertises a $80/hr average, $1M paid weekly and 1K+ hires weekly ([alignerr.com](https://www.alignerr.com/)).

### 2.8 Turing
- **Funding (reported).** $111M Series E at a $2.2B valuation (Mar 2025). The $111M figure appears in [SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b); the valuation and the ~$300M run-rate claim (Jan 2025) are **UNVERIFIED**, seen only via aggregators.
- **2026 activity** ([turing.com/news](https://www.turing.com/news)):
  - Apr 9: launched **Turing Frontier**, "verified U.S.-based experts" for labs. The CEO says the expert's role is shifting toward training models and then *verifying* results ([Turing press](https://www.turing.com/press/turing-announces-turing-frontier)).
  - Hires: President/CRO Robin Bordoli (Jul 14), CTO Ece Kamar (Sep 1), CISO Patrick McKinney (Sep 9).
  - Partnership with Humain (Mar 2026).
- **Positioning.** The site sells off-the-shelf datasets, RL environments, experts and research. Logos shown include Anthropic and Gemini ([turing.com](https://www.turing.com/)).

### 2.9 Invisible Technologies
- **Funding.** $100M growth round at $2B (Sep 16, 2025), led by Vanara Capital. Profitable for about 5 years. Claims to have "trained over 80% of the world's top AI models" ([Invisible](https://invisibletech.ai/fundraise)). 2024 revenue was $134M ([Sacra](https://sacra.com/research/handshake-vs-mercor/)).
- **2026 positioning** ([invisibletech.ai](https://invisibletech.ai/); [RL envs](https://invisibletech.ai/solutions/rl-environments)):
  - Expert-built RL environments where every run is logged and replayable.
  - Synapse evals.
  - 24,000+ vetted experts in the Meridial network.
- **Benchmark Integrity Project (Nov 24, 2026).** It audits grading criteria and cites the following ([Invisible](https://invisibletech.ai/blog/llm-benchmark-integrity-project)):
  - OpenAI found ≥59.4% of the hardest SWE-bench Verified problems had flawed tests.
  - About 30% of SWE-Bench Pro tasks are broken.
  - Epoch found score-changing errors in 22 of 48 HLE questions.
  - Invisible sells the fixes as paid work, so it is not neutral.
- **Harness dependence.** Its newsletter reports that the same model scored 100.0% vs 70.3% on ARC-AGI-3 depending on setup ([Invisible, Dec 3 2026](https://invisibletech.ai/newsletters/edition-44)).

### 2.10 Toloka
- **Funding.** The Bezos-led investment was reported May 7, 2025 ([Reuters link via Toloka newsroom](https://toloka.ai/newsroom)). Amount and valuation are **UNVERIFIED**.
- **Offering** ([toloka.ai](https://toloka.ai/)):
  - RL gyms with MCP replicas and computer-use testbeds; agent trajectory demonstrations; red-teaming.
  - 6,000+ active contributors, 70%+ with advanced degrees.
  - Tendem, a combined AI-plus-human expert platform (Nov 2025).
- **Toloka Arena: the most TQ-relevant incumbent research.**
  - Agents are scored on both records and required process steps. Gemini 3.1 Pro scores 29% on records alone but **8%** when steps count ([Toloka](https://toloka.ai/blog/measuring-agentic-intelligence-in-the-real-world-inside-toloka-arena-enterprise-tool-use/)).
  - "Silent failures" (passing conversation, wrong records) account for about half of failures among the top 10 models.
  - False statements or unauthorized promises occur in 5–33% of attempts.
  - In 2 of 6 tracked model upgrades, one failure type rose 3–4× while the headline score rose ([Toloka](https://toloka.ai/blog/what-the-scores-dont-tell-you-about-ai-agents-on-toloka-arena/)).

### 2.11 Prolific
- **Funding.** "Backed by $32M in Series A funding" ([prolific.com/about](https://www.prolific.com/about)).
- **Positioning.** Representative human populations for preference tuning, safety evals and "benchmarks you can defend". Products include the HUMAINE leaderboard, agentic evals and a Human Feedback API ([prolific.com](https://www.prolific.com/)).
- **Relevance to TQ.** It is the most natural supplier of *representative* human adjudicators for calibration panels.

### 2.12 Deccan AI
All of the following is from [TechCrunch, Mar 25, 2026](https://techcrunch.com/2026/03/25/deccan-ai-raises-25m-as-ai-training-push-relies-on-india-based-workforce/) unless noted.
- **Funding.** $25M Series A, led by A91, with Susquehanna and Prosus.
- **Company.** Founded Oct 2024; about 125 staff. Revenue run-rate is in the "double-digit million" range, up 10× YoY.
- **Concentration.** Top 5 customers are about **80%** of revenue. Customers include Google DeepMind and Snowflake.
- **Supply and pay.** 1M+ contributors, 5–10k active per month, mostly in India. Pay runs **$10–$700/hr**.
- **Products** ([deccan.ai](https://www.deccan.ai/)):
  - STARK RL environments with verifiers that include "trace-level path checks".
  - **Helix**: "captures live production traces and scores them against defined rubrics in real time… Threshold breaches trigger alerts."

### 2.13 Datacurve and Sepal AI
- **Datacurve.** $15M Series A (Oct 9, 2025), led by Chemistry. It recruits engineers through a "bounty hunter" model and had paid out >$1M in bounties ([TechCrunch](https://techcrunch.com/2025/10/09/datacurve-raises-15-million-to-take-on-scaleai)). A May 2026 "DeepSWE" benchmark was seen only in a search summary (**UNVERIFIED**).
- **Sepal AI.** A YC company that built training data and eval benchmarks for frontier models; it had raised about $0.5M. It was acquired by Mercor, dated Feb 6, 2026 by PitchBook ([PitchBook](https://pitchbook.com/profiles/company/639950-14); [rl-list](https://www.rl-list.com/); [Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).

### 2.14 Newcomers and M&A, 2025–2026 (environment and eval-native challengers)
rl-list's directory, updated Oct 5, 2026, lists 42 vendors ([rl-list](https://www.rl-list.com/)). Commercial entrants include:

| Vendor | Raised | Founded / customer note |
|---|---|---|
| AfterQuery | $30.5M | 2025; names NVIDIA and Legora |
| HUD | $16M | 2025 |
| Halluminate | $38.5M | Claims "four of five" leading US labs |
| Proximal | $15M | Founded **2026** |
| Taste Labs | $18.5M | n/a |
| Idler | $9M | n/a |
| Veris AI | $8.5M | n/a |
| General Reasoning | $10.9M | n/a |
| Gray Swan | $40M | Red-teaming; names Anthropic, OpenAI, GDM |
| Vals AI | $40M | n/a |
| Collinear | $10M | Names Amazon |
| Bespoke Labs | $40M | n/a |
| Fleet AI | $15M | n/a |
| Andon Labs | Not disclosed | Names Anthropic, xAI, OpenAI, GDM |

Other entrants listed without figures: Plato, Refresh, Vmax.

**M&A in the period:**
- Mercor bought **Deeptune** ($43M Series A, a16z) and **Sepal AI**.
- Handshake bought **Cleanlab**.
- **Mechanize** (which pays environment engineers $500k salaries, per [TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)) is listed as "acqui-hired by Google" via a license-and-hire with Google DeepMind ([rl-list](https://www.rl-list.com/)). **UNVERIFIED**: Mechanize's own site does not mention it ([mechanize.work](https://www.mechanize.work/)).
- Meta acquired "Assured Robot Intelligence", which was later named in a misclassification suit ([Bloomberg Law](https://news.bgov.com/daily-labor-report/ai-data-trainers-suits-open-new-misclassification-fight-frontier)).

*(SF Data, Faiz Siddiqui's production-traces-to-environments company, comes from the project's context. I did not independently research it here.)*

---

## 3. How the offering evolved: SFT → preference → rubrics → RL environments → expert evals → agent traces/computer use

| Stage | What is sold | Who sells it in late 2026 (evidence) |
|---|---|---|
| SFT / demonstrations | Expert-written answers, reasoning chains | Everyone; Toloka "domain-specific demonstrations… reasoning chains" ([toloka.ai](https://toloka.ai/)) |
| Preference / RLHF | Pairwise judgments, chat ratings | Surge (Hemingway-bench from 5,000+ blind pairwise judgments, [Sacra](https://sacra.com/c/surge-ai/)); Prolific HUMAINE ([prolific.com](https://www.prolific.com/)) |
| Rubrics / verifiers | Rubric-based rewards, graders | Mercor's "tasks and scoring rubrics" ([Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)); Surge AdvancedIF rubric RL (~13% gains; verifier F1 0.728 vs humans, [Sacra](https://sacra.com/c/surge-ai/)); Alignerr rubrics ([labelbox.com](https://labelbox.com/)) |
| RL environments | Simulated apps and companies with reward logic | Mercor/Deeptune; Surge off-the-shelf; Labelbox Horizon/WorldSim; micro1 Realm; Snorkel; Turing gyms; Toloka MCP replicas; Invisible; Deccan STARK |
| Expert-built evals / benchmarks | Public leaderboards as marketing and as product | Scale SEAL / Scale Labs; Surge (15+); Mercor APEX; Toloka Arena; Prolific HUMAINE; micro1 (RealmPathology etc.) |
| Agent trajectories / computer-use data | Demonstrations, graded trajectories | Toloka "agent trajectory demonstrations… computer-use testbeds" ([toloka.ai](https://toloka.ai/)); Labelbox "millions of graded trajectories" ([Labelbox](https://labelbox.com/blog/labelbox-series-e/)) |
| **Production evals / monitoring (new in 2026)** | Scoring customers' live traces | Deccan Helix; micro1 Cortex; Surge Enterprise "production monitoring"; Labelbox Recursion graders; Invisible Synapse; Mercor Enterprise AI (links in §0) |
| Synthetic / off-the-shelf | Reusable datasets, synthetic generation | micro1 (80–90% margin, [TechCrunch](https://techcrunch.com/?p=3155270)); Snorkel hybrid; Surge "off the shelf" |

**Pattern.** The labor input (experts) is the same, but output has shifted toward **reusable assets** (environments, datasets, benchmarks) and **enterprise products**. This lifts margins above the 25–40% gross margins of bespoke staffing ([Sacra](https://sacra.com/research/handshake-vs-mercor/)).

---

## 4. Late-2026 state: are labs moving budget from human labels to environments, synthetic data, verifiers or production traces?

**Evidence that spend is shifting toward environments, verifiers and synthetic data:**
- Anthropic leaders discussed spending **>$1B on RL environments** over a year (The Information via [TechCrunch, Sep 2025](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
- In 2025–26 every incumbent built or bought environment capability:
  - Mercor bought Deeptune ([Fortune](https://fortune.com/2026/07/09/ai-unicorn-mercor-acquires-deeptune-brendan-foody-investor-a16z-openai-anthropic/)).
  - Scale's 2026 plan centres on "more realistic RL environments" ([Scale](https://scale.com/blog/scales-next-era-building-for-2026)).
  - Surge set up an internal RL-environment org ([TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
- Scale's Dec 2026 frontier-data cuts were explicitly "to align with changing client demands" ([US Layoff Radar/BI](https://uslayoffradar.com/news/2026-12-05-scale-ai)).
- micro1 is "increasingly generating synthetic data without human involvement" ([TechCrunch](https://techcrunch.com/?p=3155270)). Snorkel uses a hybrid of synthetic data and SMEs ([TechCrunch via Yahoo](https://finance.yahoo.com/technology/ai/articles/snorkel-ai-triples-valuation-3-215643310.html)).
- Labs are in-sourcing: OpenAI is building a "significant in-house human-data team" (Foody via [Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)), and "all the big AI labs are building environments in-house" (a16z's Jennifer Li via [TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
- Production traces are becoming first-party training signal: Anthropic's consumer opt-in ([Anthropic](https://www.anthropic.com/news/updates-to-our-consumer-terms)) and Cursor's on-policy online RL on live accept/reject data, retrained "frequently throughout the day" ([Cursor](https://cursor.com/blog/tab-rl)).

**Evidence that human-expert spend is still growing in absolute terms:**
- Run-rates roughly doubled or tripled during 2026: Mercor $1B → $3B, Handshake $550M → ~$1B in one quarter, micro1 $100M → $1B, Snorkel 18× (sources in §1).
- Environments themselves consume expert labor: Deccan's "tasks written by domain SMEs" ([deccan.ai](https://www.deccan.ai/)) and Invisible's "domain experts defining task logic, reward rubrics, and trajectory annotations" ([Invisible](https://invisibletech.ai/solutions/rl-environments)).

**Synthesis.** Budgets are shifting away from commodity labels toward expert-built environments, rubrics and verifiers, and toward off-the-shelf and synthetic data. Total human-expert spend still grew strongly in 2026.

The new front is **evaluation in production**. Mercor's growth is now enterprise-led ([CellCog](https://cellcog.ai/blog/mercor-series-d-20-billion/)), and four or more vendors launched production-eval products. **This is exactly where TQ would play, so the window is closing.**

**Where I found no evidence.** Labs paying third parties at scale for *production* traces from other companies' deployments. **UNVERIFIED either way**, because search budget was exhausted.

---

## 5. Reported prices

| Item | Figure | Source |
|---|---|---|
| Mercor average expert pay | >$85/hr (Oct 2025) | [TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350m-series-c/) |
| Mercor total payouts | >$1.5M/day (Oct 2025) → >$2M/day (mid-2026) → ~$5M/day (Nov 2026, interviewer note) | [TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350m-series-c/); [Dealroom](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/); [Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b) |
| Handshake specialists | $100–125/hr (math, physics, CS); listings "up to" $17–150/hr | [Sacra](https://sacra.com/c/handshake/); [Handshake](https://joinhandshake.com/ai/) |
| micro1 experts | "many earn close to $100 per hour" | [TechCrunch](https://techcrunch.com/2025/12/04/micro1-a-scale-ai-competitor-touts-crossing-100m-arr) |
| Deccan contributors | $10–$700/hr; top earners up to $7,000/month | [TechCrunch](https://techcrunch.com/2026/03/25/deccan-ai-raises-25m-as-ai-training-push-relies-on-india-based-workforce/) |
| Alignerr (Labelbox) | Average $80/hr; listings $15–35 and $40–120/hr | [alignerr.com](https://www.alignerr.com/) |
| Outlier (Scale) | Listings "up to" $18–35/hr | [outlier.ai](https://outlier.ai/) |
| Surge / DataAnnotation | 30–40¢/min (~$18–24/hr) for approved contractors; listings up to $50 (general), $125+ (STEM/professional), $150+ (coding) | [Sacra](https://sacra.com/c/surge-ai/); [dataannotation.tech](https://www.dataannotation.tech/) |
| RL-environment engineers (Mechanize) | $500,000 salaries | [TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/) |
| Per-task pricing | Surge uses usage-based per-task pricing, no figures disclosed; Datacurve paid >$1M in bounties in total | [Sacra](https://sacra.com/c/surge-ai/); [TechCrunch](https://techcrunch.com/2025/10/09/datacurve-raises-15-million-to-take-on-scaleai) |
| **Per-environment pricing** | **Not public.** Prices "only surface in direct engagement" | [rl-list](https://www.rl-list.com/) |
| Contract anchors | Google→Surge >$100M/yr; Google→Scale ~$200M planned for 2025; Anthropic >$1B RL-env discussion; Scale–Dept. of War ~$200M (2025); US Army $99M | [Forbes AU](https://www.forbes.com.au/news/billionaires/how-this-google-alum-became-a-low-key-ai-billionaire/); [TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/); [TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/); [Scale](https://scale.com/blog/scales-next-era-building-for-2026); [TechCrunch](https://techcrunch.com/2025/08/29/cracks-are-forming-in-metas-partnership-with-scale-ai/) |
| Enterprise eval budget heuristic | Foody: below $10M a year of inference spend, companies pay little attention to evals; between $10M and $100M, about **10% of inference budget should go to evals** | [Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b) |

---

## 6. Unit economics and valuation multiples (my arithmetic, not sourced claims)

**Mercor**
- $20B / $3B gross ≈ **6.7× gross**.
- At 30–40% net retention, net revenue is about $0.9–1.2B, so ≈ **17–22× net**.

**micro1**
- $4B / $1B ≈ **4× gross**.
- When the Series B was priced, run-rate was about $500M ([Dealroom](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)), which is ≈ 8× gross at pricing.

**Snorkel**
- $3.5B / $375M ≈ **9.3×**. Revenue is principal-basis, with experts booked in COGS.

**Scale**
- ~$29B vs "just shy of $1B" 2025 revenue ≈ **~29×**. The Meta price includes an acqui-hire premium.

**Surge**
- ~$24B implied (Forbes stake estimate, not a priced round) / $1.2B 2024 revenue ≈ **~20×**.

**Gross margins**
- Bespoke expert work: about 25–40% for Handshake AI ([Sacra](https://sacra.com/research/handshake-vs-mercor/)) and about 30% ([Sacra](https://sacra.com/c/handshake/)).
- Off-the-shelf data: up to 80–90% for micro1 ([TechCrunch](https://techcrunch.com/?p=3155270)).

**Read.** The market prices data labs like **high-growth staffing marketplaces** (about 4–9× gross). A TQ company should pitch as a **ratings or standards business** with software margins, not as another data lab.

---

## 7. What investors and operators say about defensibility

**Bull case: network effects, speed and brand**
- Mercor's founder says "most top Silicon Valley firms expected Mercor's market to disappear" at its seed, which kept competition low. He sees brand and proprietary data as the durable moats ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
- Prime Intellect's Will Brown says RL environments will be "too large for any one company to dominate" ([TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
- Futurum's analyst view (the page labels itself AI-generated) is that RL environments are "a competitive requirement" and that specialization is defensible ([Futurum](https://futurumgroup.com/insights/mercor-bets-on-real-world-ai-training-will-environments-decide-the-next-ai-leaders/)).

**Bear case: commoditization, in-sourcing, concentration**
- OpenAI's API engineering head Sherwin Wu said he is "short" RL-environment startups, citing a "very competitive" space and fast-changing research.
- Ross Taylor (ex-Meta) warns about reward hacking: "people are underestimating how difficult it is to scale environments."
- a16z's Jennifer Li notes that labs build in-house while also buying ([TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
- Sacra lists the risks as about 12 customers driving >$1B, synthetic data, and misclassification for Surge ([Sacra](https://sacra.com/c/surge-ai/)), plus gross-to-net opacity for Mercor ([Sacra](https://sacra.com/c/mercor/)).
- Sapphire's Jai Das (a Mercor investor) said frontier-lab concentration "is about to change", i.e. a bet on enterprise diversification that is not yet proven ([CellCog](https://cellcog.ai/blog/mercor-series-d-20-billion/)).
- Mechanize's "Sweatshop data is over" essay (Jul 2025) argues that value moves to software environments, full-time specialists and deep tacit expertise ([Mechanize](https://www.mechanize.work/blog/sweatshop-data-is-over/)).

**My read.** The supply-side network effect is weaker than it looks.
- Mercor has 5M+ experts in its network but only about 30k weekly active ([Dealroom](https://dealroom.co/news/137121-mercor-doubles-to-2b-gross-revenue-run-rate-as-ai-labs-buy-expert-data/)), and switching costs for labs are low. Scale lost Google, OpenAI and Microsoft within weeks, and Meta paused Mercor overnight.
- The real moats are speed, quality reputation, security posture and lab relationships. All of these are exposed to concentration and neutrality shocks.

---

## 8. Lawsuits and controversies that matter

| Issue | Who | Facts | Why it matters for TQ |
|---|---|---|---|
| Supply-chain data breach | Mercor | LiteLLM compromise (disclosed Mar 31, 2026); ~4TB claimed incl. interview videos and IDs; Meta paused indefinitely; 5 suits in a week, incl. *Gill v. Mercor.io* (N.D. Cal.) ([TechCrunch](https://techcrunch.com/2026/04/09/after-data-breach-10b-valued-startup-mercor-is-having-a-month); [StrikeGraph](https://www.strikegraph.com/blog/the-mercor-breach-exposed-silicon-valleys-fragile-ai-supply-chain)) | Labs drop vendors over data exposure. Any trace-ingesting TQ company needs VPC/on-prem compute and aggregates-only export from day one. |
| Neutrality / conflict of interest | Scale + Meta | 49% Meta stake → Google, OpenAI and Microsoft pull back ([TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)) | Shows independence has commercial value. |
| Worker misclassification | Surge (May 2025), Scale (Dec 2024–Jan 2025), Mercor and Handshake AI (by Sep 2026), Meta-acquired Assured Robot Intelligence | Class actions under California wage law; Bloomberg Law flags a "worker-friendly test" from gig-economy cases ([Bloomberg Law](https://news.bloomberglaw.com/litigation/ai-training-firm-surge-ai-hit-with-worker-misclassification-suit); [Wikipedia](https://en.wikipedia.org/wiki/Scale_AI); [Bloomberg Law](https://news.bgov.com/daily-labor-report/ai-data-trainers-suits-open-new-misclassification-fight-frontier)) | Structural cost risk for human-heavy models. A trace-derived, mostly label-free TQ avoids most of it. |
| Trade secrets | Scale v. Mercor | Alleged misappropriation of customer strategy documents; voluntarily dismissed with prejudice ([Sacra](https://sacra.com/c/mercor/)) | Talent and customer poaching is endemic. |
| Contractor fraud | Mercor | Forbes reported manipulated bonus payments and suspected North Korean contractor infiltration; Mercor says payments were recovered ([Sacra](https://sacra.com/c/mercor/); Forbes primary not read, **UNVERIFIED**) | Identity and integrity of the human workforce is a live problem, so human labels carry their own trust deficit. |
| Data resale | micro1 | Criticized for selling the same datasets to multiple clients, allegedly including Chinese developers; denies selling to Chinese model makers ([TechCrunch](https://techcrunch.com/?p=3155270)) | The resale model conflicts with holding customers' production traces. |
| Psychological harm | Scale | Jan 2025 suit over exposure to disturbing content ([Wikipedia](https://en.wikipedia.org/wiki/Scale_AI)) | Labor-practice reputational risk. |
| Monitoring and background-check allegations | Mercor | Complaints allegedly cite random screenshots during work and sharing of background-check data (search summaries only, **UNVERIFIED**) | Same. |

---

## 9. Competitive overlap scan: who is closest to a "say-do gap" product?

| Vendor | Closest capability | Production? | Claims-vs-trace? | Normed / cross-customer? | Neutral? |
|---|---|---|---|---|---|
| **Toloka Arena** | Silent failures (conversation OK, records wrong); honesty and commitment violations 5–33% ([Toloka](https://toloka.ai/blog/what-the-scores-dont-tell-you-about-ai-agents-on-toloka-arena/)) | No (simulated) | **Partly.** Judges the conversation vs. the system state, but does not explicitly check claims of completion | Leaderboard across models, not across deployments | Sells data to labs |
| **Deccan Helix** | Live production traces scored against rubrics, with alerts ([deccan.ai](https://www.deccan.ai/)) | **Yes** | Rubric scoring; no explicit self-report audit | No | Sells to labs (top 5 ≈80% of revenue) |
| **micro1 Cortex** | Contextual eval for agents in production ([micro1.ai](https://www.micro1.ai/)) | **Yes** | Not stated | No | Sells to labs |
| **Surge Enterprise** | Production monitoring for regressions, drift and failure modes ([surgehq.ai](https://www.surgehq.ai/enterprise)) | **Yes** | Not stated | No | Sells to labs |
| **Labelbox Recursion** | Grader agent plus full tool-call logs for its own agents ([labelbox.com](https://labelbox.com/)) | Yes (own agents) | Outcome graded; claims not audited | No | Sells to labs |
| **Scale** | MASK honesty benchmark; HiL-Bench; "provable outcomes" ([MASK](https://www.mask-benchmark.ai/); [labs.scale.com](https://labs.scale.com/leaderboard); [Scale](https://scale.com/blog/scale-appoints-new-ceo)) | No (benchmarks) | MASK = statements vs. beliefs, not actions | Model leaderboard | 49% Meta-owned |
| **Invisible** | Benchmark Integrity Project audits graders ([Invisible](https://invisibletech.ai/blog/llm-benchmark-integrity-project)) | No | No | No | Sells the fixes |
| **Mercor** | APEX benchmarks; Enterprise AI "quality guardrails" ([Sacra](https://sacra.com/c/mercor/)) | Emerging | Not stated | No | Sells to labs |

**Result (with the search-budget caveat).** I found **no** incumbent that productizes:
1. automatic verification of an agent's self-reports ("tests pass", "file updated", "I searched X") against its own execution trace;
2. a **cross-deployment normed** score;
3. from a **structurally independent** position.

The *concept* is visible inside Toloka's research and Scale's MASK. Incumbents could ship a version within quarters.

---

## 10. Implications for TQ

### 10.1 Scarce assets a TQ company could own that data labs cannot easily replicate (ranked)

1. **Independence, as a structural commitment, not a claim.**
   - Data labs' P&L depends on about 12 model makers ([Sacra](https://sacra.com/c/surge-ai/)).
   - Their benchmarks double as sales collateral; Invisible sells the benchmark fixes, and Anthropic reportedly could not reproduce Surge's numbers (**UNVERIFIED**, [rl-list](https://www.rl-list.com/vendors/surge-ai)).
   - Buyers punished a perceived conflict at Scale within weeks ([TechCrunch](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)).
   - A ratings-agency structure solves this: no training-data sales to scored vendors from the rating entity, published methodology, and a firewall between rating and data businesses. An incumbent cannot adopt it without cannibalizing its core.
2. **A cross-deployment corpus of verified say-do discrepancies from real production.**
   - Data labs' assets are expert-constructed or simulated: worlds, rubrics, and "graded trajectories" in sandboxes.
   - Real traces belong to deployers, and labs harvest their own first-party traces (Anthropic, Cursor).
   - A TQ company that sits on deployers' traces with consent can accumulate **automatically labeled failure cases**, with execution evidence as ground truth (test results, tool errors, file diffs) and human adjudication only on ambiguous cases.
   - That corpus is (a) the **norming population** for an IQ/FICO-style percentile and (b) raw material for honesty RL environments that reflect *real* failure distributions rather than expert-imagined ones.
   - Toloka's finding that upgrades can raise the headline score while making one failure type 3–4× more common ([Toloka](https://toloka.ai/blog/what-the-scores-dont-tell-you-about-ai-agents-on-toloka-arena/)) is the argument for *continuous*, production-derived tracking.
3. **Calibrated ground truth (grader validity) as a published, audited asset.**
   - Graders are often wrong: ≥59.4% flawed tests in hard SWE-bench Verified, about 30% broken SWE-Bench Pro tasks, 22/48 HLE errors ([Invisible](https://invisibletech.ai/blog/llm-benchmark-integrity-project)).
   - Harness changes swing scores by about 30 points ([Invisible](https://invisibletech.ai/newsletters/edition-44)).
   - A TQ whose labels come from execution evidence, with published error bars and inter-rater calibration, is more defensible than rubric scoring by vendors' own experts.
4. **Trust posture for sensitive traces.**
   - After the Mercor breach, a security-first architecture (compute in the customer's VPC, export only aggregates and statistics) becomes a selling point that resale-oriented data labs structurally lack ([TechCrunch](https://techcrunch.com/?p=3155270) on dataset resale).
5. **Demand-side standardization (a network effect different from expert supply).**
   - A score is valuable when *buyers* reference it: enterprise procurement, insurers, auditors.
   - Data labs' network effects are supply-side and, per §7, weaker than they look. A buyer-side standard compounds differently.

### 10.2 Would data labs be partners, channels, acquirers or competitors?

| Role | Likelihood | Who | Rationale |
|---|---|---|---|
| **Competitors** (production evals) | **High and rising** | Surge, Deccan, micro1, Labelbox, Invisible, Mercor, Scale | All launched or announced production-eval products in 2025–26 (§9). They will claim to "do trust" too, so TQ's distinctives must be claims-vs-trace, norms and independence. |
| **Acquirers** | **High** | Mercor (fresh $750M), Snorkel ($350M), Labelbox ($100M+), Handshake, Surge (cash-rich), plus labs (Meta, Google) | 2026 deals: Sepal, Deeptune, Cleanlab (Mercor ×2, Handshake). Caveat: being acquired by a vendor ends neutrality. It is a realistic exit for the *data* business, not the rating. |
| **Partners / suppliers to TQ** | **Medium–high** | Prolific (representative panels), Handshake/Mercor (expert adjudicators), Toloka (environment infrastructure) | TQ needs a small amount of calibrated human adjudication; buying it is cheaper than building a network. |
| **Channels for TQ's by-products** | **Medium** | Mercor, Surge, Labelbox, Snorkel, Turing | They need verifiers to fight reward hacking ([TechCrunch](https://techcrunch.com/2025/09/21/silicon-valley-bets-big-on-environments-to-train-ai-agents/)). A licensed say-do verifier or "honesty environments built from real failures" fits their RL-environment catalogs. Sell only de-identified, consented derivatives. |
| **Channels for the score itself** | **Low** | n/a | Channel conflict: they sell to the parties being scored. |

### 10.3 Pressure-test verdict on the working hypothesis (data-lab angle only)

**Supports it:**
- Process and trace checks change conclusions dramatically: Gemini 3.1 Pro scores 29% on records vs 8% when steps count ([Toloka](https://toloka.ai/blog/measuring-agentic-intelligence-in-the-real-world-inside-toloka-arena-enterprise-tool-use/)).
- Silent failures are common, and graders and harnesses are unreliable.
- Enterprises have eval budgets: about 10% of inference spend at $10–100M ([Sourcery](https://www.sourcery.vc/p/breaking-mercor-raises-750m-at-20b)).
- Futurum's survey (AI-generated page) reports that 50.4% of n=736 already monitor hallucination rates in production ([Futurum](https://futurumgroup.com/insights/mercor-bets-on-real-world-ai-training-will-environments-decide-the-next-ai-leaders/)).

**Threatens it:**
- Well-funded incumbents are moving into production evaluation now.
- Labs own their first-party traces.
- Honesty measurement as a research idea is not novel (MASK, 2025).
- The VC "saturation" objection applies if TQ is pitched as "evals". It is weaker if TQ is pitched as **an independent rating standard for agents, sold to deployers and risk-bearers**, which none of the data-lab portfolios (Felicis, Benchmark, General Catalyst, Sapphire, Insight, a16z, Dream Ventures, A91…) are funding *as a neutral entity*.

**Sharpening suggestions:**
1. Lead with **claims-vs-execution verification** (not rubric scoring).
2. Publish a **normed percentile** across deployments, with methodology and error bars.
3. Adopt a **governance firewall** from day one.
4. Treat honesty-training data and environments as a separately walled revenue line that data labs can distribute.

---

## 11. Gaps and UNVERIFIED items (to re-check with more search budget)

**Funding and revenue figures to confirm:**
- Toloka 2025 round amount and valuation; current revenue.
- Turing's $2.2B valuation and ~$300M run-rate (aggregator only).
- Prolific's Series A date.
- Handshake's ~$2B Jun 2026 run-rate and any 2026 priced round.
- micro1's exact Series B size (Forbes paywalled) and whether its $1B is gross.

**Claims seen only in secondary sources:**
- Mechanize's license-and-hire with Google DeepMind (rl-list only).
- OpenAI ending its Surge relationship in Sep 2025, which conflicts with Foody's statement.
- Anthropic being unable to reproduce Surge's GDP.pdf numbers.
- Dates of the Scale v. Mercor filing and dismissal.
- The Forbes reports on Mercor contractor fraud.
- Allegations about Mercor's monitoring screenshots and background checks.
- Datacurve's DeepSWE benchmark.

**Not found:**
- Any public per-environment or per-task price.
- Any evidence of labs buying *third-party* production traces at scale.

**Not researched here:** SF Data (from the project's context).
