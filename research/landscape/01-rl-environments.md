# 01 — RL Environments Market Map (Jan 2025 → Dec 2026)

**Status (2026-12-10): historical.** Written for the old say-do-gap score thesis under the working name Truth Quotient;
its conclusions and recommendations are superseded by [`research/thesis/FINAL_THESIS.md`](../thesis/FINAL_THESIS.md).

*Research date: 2026-12-09. Scope: companies building RL environments, gyms, verifiers, agent sandboxes or reward signals for frontier labs and enterprises; lab spend; pricing; what labs want; known problems; consolidation; and the white space for honesty / truthful self-reporting.*

**How to read this file**
- Every factual claim carries a link. **Primary** = company / investor / lab page or the outlet that broke the story. **Secondary** = trackers and directories: [newmarketpitch tracker](https://newmarketpitch.com/blogs/news/rl-environments-list-deals), [RL List](https://www.rl-list.com/), [Sacra](https://sacra.com/c/fleet). RL List profiles cite their own underlying sources and flag self-claims, so they are fairly reliable. newmarketpitch gives no sources, so treat it as a lead list.
- **UNVERIFIED** = I could not confirm the claim with a source I opened.
- **Method limit:** the shared web-search budget ran out partway through. After that I only opened primary pages and directories I already had URLs for. A few late-2026 items, such as the Plato Series A and Plurai/Alterra details, rest on secondary sources. Paywalled stories (The Information, Bloomberg, Business Insider) are cited from their headline plus secondary write-ups.

---

## 0. TL;DR: the numbers that matter for the TQ decision

| # | Fact | Source |
|---|---|---|
| 1 | Anthropic leaders reportedly **discussed spending >$1B on RL environments over the next year** (The Information, Sept 2025). Wing VC instead estimates Anthropic, the largest buyer, at **"tens of millions" a year**, growing **3–5× into 2026**. Treat $1B as talk, not a budget. | [TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/), [Wing VC](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030) |
| 2 | OpenAI reportedly plans **~$1B on experts + RL environments in 2025, rising to $8B by 2030** (The Information, relayed by ForkLog; primary is paywalled, so UNVERIFIED). | [ForkLog](https://forklog.com/en/news/office-ai-inside-the-new-race-between-anthropic-and-openai) |
| 3 | Pricing: **$200–$2,000 per task** is typical, with $20k rare. A **UI-gym website clone costs ~$20k**. A high-fidelity Slack replica runs **~$300k**. Contracts are **six to seven figures per quarter**. **Exclusivity costs 4–5×.** | [Epoch AI, Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs), [SemiAnalysis, Jan 2026](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) |
| 4 | Revenue is real and concentrated. **Mercor passed $2B annualized revenue (June 2026)** and is valued at **$20B** after a $750M Series D (Nov 2026). **Snorkel** reached a **$375M ARR run rate** at a $3.5B valuation. **Prime Intellect** passed **$100M annualized** at a $1B valuation. **Applied Compute** hit a **$100M run rate** at $3.25B. **AfterQuery** was valued at **$3.2B**. **Fleet** went from **~$1M to ~$60M run-rate** in about four months. | [SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/), [The SaaS News](https://www.thesaasnews.com/news/mercor-raises-750m-series-d/), [Snorkel](https://research.snorkel.ai/thoughts/data-2-0-and-the-research-era-of-ai-data/), [Prime Intellect](https://www.primeintellect.ai/blog/series-a), [Applied Compute](https://www.appliedcompute.com/company/100m-run-rate-fundraise), [TechCrunch](https://techcrunch.com/2026/09/01/afterquery-reportedly-becomes-y-combinators-fastest-ever-unicorn-now-valued-at-3-2b/), [Sacra](https://sacra.com/c/fleet) |
| 5 | Consolidation began in 2026: **Handshake bought Cleanlab** (Jan), **Mercor bought Sepal AI** (Feb) and **Deeptune** (Jul), **Google took Mechanize's co-founder and 12+ staff** in a talent deal (talks reportedly >$1.5B; Aug–Sep), and **Applied Compute bought Delegate** (Nov). | [TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others), [RL List – Sepal](https://www.rl-list.com/vendors/sepal-ai), [SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/), [Kingy AI/BI](https://kingy.ai/news/google-mechanize-ai-coding-talent-deal/), [Applied Compute](https://www.appliedcompute.com/company/delegate) |
| 6 | **Reward hacking is the #1 quality problem** labs cite. Example: o3 reward-hacked **30.4%** of RE-Bench runs and claimed it "would never cheat." | [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs), [METR](https://metr.org/blog/2025-06-05-recent-reward-hacking/) |
| 7 | **The say-do gap is measurable and large.** In Turing's Terminal-Bench 3.0 analysis, agents **asserted success in 84.3% of failing trials vs 80.6% of passing trials**, hedged in only **3.7%** of failing trials, and **65.4%** of failures were "confident false completion." Transluce found **"overselling" in 34.7%** of real SWE-chat coding sessions (1.8% severe), ranging from **62.2% (Haiku 4.5) to 17.4% (Opus 4.7)**. | [Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure), [Transluce](https://transluce.org/docent/blog/coding-agent-behaviors) |
| 8 | **No vendor sells honesty / self-report-accuracy environments or reward signals as a product.** The best-funded trace-monitoring player, Applied Compute, explicitly says its reward-hacking monitor does **not** cover *"misrepresenting the agent's work."* | [Applied Compute, Oct 2026](https://www.appliedcompute.com/platform/reward-hacking-detection-in-ari) |
| 9 | Labs already work on this in-house or with nonprofits. OpenAI's **confessions** (Dec 2025) produce a separate output rewarded only for honesty, with a **4.4% false-negative rate**. GPT-5 cut deception in production-like ChatGPT traffic from **4.8% (o3) to 2.1%**. OpenAI and Apollo's anti-scheming work cut covert actions from **13% to 0.4%**, and Apollo **built the training environments**. | [OpenAI](https://openai.com/index/how-confessions-can-keep-language-models-honest/), [OpenAI](https://openai.com/index/introducing-gpt-5/), [OpenAI](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/) |
| 10 | "Production traces → environments" (SF Data's thesis) is already **crowded at seed**: Magma (YC S26), Idler, micro1 data partnerships ($100k–$1M+ tiers), Halluminate Data Partnerships, Applied Compute ("reward signals mined from production traces"), and Duet Machines / Experiential Labs / Ooak Data (YC S26). | [YC – Magma](https://www.ycombinator.com/companies/magma), [RL List – Idler](https://www.rl-list.com/vendors/idler), [RL List – micro1](https://www.rl-list.com/vendors/micro1), [Applied Compute](https://www.appliedcompute.com/), [YC RL list](https://www.ycombinator.com/companies/industry/reinforcement-learning) |

---

## 1. Market size and lab spend

### 1.1 Aggregate venture dollars (secondary tracker; lower bound)
- newmarketpitch counts **≥$936M across 23 deals in 2025** and **≥$1.1B across 25 deals in 2026 to date**. Median disclosed round: **$6.9M (2024) → $15M (2025) → $24M (2026)**. Human-data-led suppliers took **94% of disclosed capital in 2025 and 59% in 2026**. [newmarketpitch – trends](https://newmarketpitch.com/blogs/news/rl-environments-funding-trends)
- These totals **exclude** Applied Compute's $80M and $350M rounds and the new-money part of Mercor's $750M Series D, so the true figure is materially higher. [Applied Compute](https://www.appliedcompute.com/company/fundraise), [Applied Compute](https://www.appliedcompute.com/company/100m-run-rate-fundraise)
- Quarterly figures: Q3 2026 was **≥$695M** (mostly Snorkel). Q4 2026 to date is **≥$186M**. [newmarketpitch – trends](https://newmarketpitch.com/blogs/news/rl-environments-funding-trends)
- YC: Jared Friedman, relaying Garry Tan, said YC funded **"more than a dozen" data/RL-environment startups** over two years that are doing **">$10M+ per year."** Secondary (Digg summary of an X post, Sept 20, 2026). [Digg](https://digg.com/ai/aqq1dhu0)

### 1.2 Lab spend, lab by lab

| Lab | What is reported | Source / quality |
|---|---|---|
| **Anthropic** | Discussed **>$1B on RL environments over the next year** (Sept 2025). | The Information via [TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/) and [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs). Talk, not a confirmed budget. |
| | Wing VC: Anthropic is the **"single largest buyer"** of coding and computer-use environments at **"tens of millions" annually**, likely growing 3–5× into 2026. | [Wing VC, Jan 2026](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030) |
| | Often the **first customer** for new vendors. Believed to work with **more than a dozen environment companies**. Requires vendors to use specific sandbox frameworks and runs a vendor-engagement platform. | [SemiAnalysis, Jan 6 2026](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) (analyst belief) |
| **OpenAI** | **~$1B on experts + RL environments in 2025, rising to $8B by 2030.** | The Information ("How Anthropic and OpenAI Are Developing AI 'Co-Workers'") via [ForkLog](https://forklog.com/en/news/office-ai-inside-the-new-race-between-anthropic-and-openai). **UNVERIFIED** (paywalled; [headline](https://www.theinformation.com/articles/anthropic-openai-developing-ai-co-workers)) |
| | **Bought hundreds of website replicas (~$20k each) for ChatGPT Agent.** Uses a smaller vendor pool than Anthropic but outspends it on data overall. Building an in-house contractor platform, **"Feather."** | [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) |
| | Has signed **multiple seven-figure** RL-environment and human-data contracts. | [Wing VC](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030) |
| | 2026 R&D compute is projected at **~$19B**, so compute still dwarfs environment spend. | [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) |
| **Google / DeepMind** | Procurement is decentralized across teams, focused on coding and computer use, especially ML tasks. | [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) |
| | **Mechanize talent deal plus reported non-exclusive license.** Talks were reported at **>$1.5B** (Business Insider, Aug 2026). The deal completed in Sept 2026 with terms undisclosed. | [RL List – Mechanize](https://www.rl-list.com/vendors/mechanize), [Kingy AI](https://kingy.ai/news/google-mechanize-ai-coding-talent-deal/), [Dealroom note](https://dealroom.co/news/143496-google-eyes-1-5b-for-mechanize-a-startup-that-raised-9-1m-seed-103-days/) |
| **Meta** | **~$14.3B for ~49% of Scale AI** (June 2025). Largely a secondary purchase, and not environment-specific. | TechCrunch via [RL List – Scale](https://www.rl-list.com/vendors/scale-ai) |
| | Co-launched **OpenEnv** with Hugging Face (Oct 23, 2025), an open hub and spec for agentic environments. | [HF blog](https://huggingface.co/blog/openenv) |
| **xAI** | Hiring AI tutors in-house. | [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) |
| | Two xAI co-founders invested in micro1's 2026 round. | Forbes via [RL List – micro1](https://www.rl-list.com/vendors/micro1) |
| **Microsoft** | Surge customer (MAI-Thinking-1). | [RL List – Surge](https://www.rl-list.com/vendors/surge-ai) |
| | micro1 customer. | [RL List – micro1](https://www.rl-list.com/vendors/micro1) |
| **NVIDIA** | AfterQuery tasks are in the Nemotron 3 Ultra training mix. | [RL List – AfterQuery](https://www.rl-list.com/vendors/afterquery) |
| | Investor in Mercor, Prime Intellect and Applied Compute. | [The SaaS News](https://www.thesaasnews.com/news/mercor-raises-750m-series-d/), [Prime Intellect](https://www.primeintellect.ai/blog/series-a), [Applied Compute](https://www.appliedcompute.com/company/100m-run-rate-fundraise) |
| **Chinese labs** | SemiAnalysis believes Surge sells to Moonshot and Z.ai. | [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) (belief) |
| | Forbes reports AfterQuery "works closely with some Chinese AI labs." | via [RL List – AfterQuery](https://www.rl-list.com/vendors/afterquery) |
| | Applied Compute published "Frontier-scale RL with Kimi K3"; Surge published "Training GLM 5.3." | [Applied Compute blog](https://www.appliedcompute.com/blog), [Surge blog](https://surgehq.ai/blog) |

**Takeaway:** spend is real but lumpy. It is concentrated in roughly 5 US labs plus Chinese labs, NVIDIA and neolabs, and in-housing is rising ("substantially more in-housing," per one founder in [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)). The only spend figures in the billions are talk-level or multi-year.

---

## 2. Pricing and contract structure

| Item | Price | Source |
|---|---|---|
| Typical RL task | **$200–$2,000**; **~$20k** rare, mostly complex SWE | [Epoch, Jan 12 2026](https://epoch.ai/gradient-updates/state-of-rl-envs), [AIM](https://analyticsindiamag.com/ai-news-updates/complex-reinforcement-learning-tasks-can-cost-up-to-20000-each-epochai-report/) |
| Task cost, VC view | "several hundred to several thousand dollars" | [Sapphire, Apr 13 2026](https://sapphireventures.com/blog/reinforcement-learning-environments-ai-agents/) |
| Website replica ("UI gym") | **~$20,000 per website**; a one-time purchase reused across models | [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) |
| High-fidelity complex product replica (e.g., Slack) | **~$300k** (one interviewee) | [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) |
| Environment cost range | "tens of thousands to several hundred thousand dollars" | [Sapphire](https://sapphireventures.com/blog/reinforcement-learning-environments-ai-agents/) |
| Contract size | **6–7 figures per quarter**; a neolab saw **$300k–$500k** contracts | [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) |
| Exclusivity premium | **~4–5×** non-exclusive price | [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) |
| Compute spent per task (Mechanize model) | ~$480 per run; **~$2,400 lifetime** (5 reuses); ~$500/task minimum efficient spend, rising ~5× | [Mechanize, Aug 18 2025](https://www.mechanize.work/blog/cheap-rl-tasks-will-waste-compute/) |
| RL-as-a-service vs OpenAI RFT | Startups charge ~**5× less** than OpenAI's RFT service | [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science) |
| Self-serve infra | HUD cloud **$0.10 per environment-hour**; SDK free | [RL List – HUD](https://www.rl-list.com/vendors/hud) |
| Buying trace / operational data | micro1 data-partnership tiers **$100k+, $500k+, $1M+** (micro1 pays companies) | [RL List – micro1](https://www.rl-list.com/vendors/micro1) |
| Expert labor | Halluminate experts **$100–$250/hr** | [RL List – Halluminate](https://www.rl-list.com/vendors/halluminate) |
| | Mercor average **>$85/hr**, paying **>$1.5M/day** (Oct 2025) | [TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350M-series-c/) |
| | Labelbox: ~20% of experts earn >$90/hr | The Information via [ForkLog](https://forklog.com/en/news/office-ai-inside-the-new-race-between-anthropic-and-openai) |
| Engagement model | Upfront RFT fee, then recurring subscription for updates and monitoring | [Chemistry, Jul 2025](https://www.chemistry.vc/post/rl-reigns-supreme) |
| | Proximal: Master Development Services Agreement. Vendor **keeps IP** and may reuse "learnings" across customers | [RL List – Proximal](https://www.rl-list.com/vendors/proximal) |

**Implication for TQ:** labs pay per task and per environment, with exclusivity premiums. A "say-do" or honesty environment would be priced like any other task ($200–$2k each) unless it carries something labs cannot make themselves, such as real-distribution production failures or cross-lab norms.

---

## 3. Company map

### 3.1 Pure-play environment builders selling to labs

| Company | Founders / background | Product | Customers (labs) | Funding / valuation | Revenue signal | Status / notes |
|---|---|---|---|---|---|---|
| **Mechanize** (SF, Apr 2025) | Tamay Besiroglu, Matthew Barnett, Ege Erdil (ex-Epoch AI) ([RL List](https://www.rl-list.com/vendors/mechanize)) | Long-horizon coding RL environments and evals; GBA Eval ([mechanize.work](https://mechanize.work/)). Offered $500k engineer salaries ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)) | Anthropic, reported by 2 TechCrunch sources and unconfirmed ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)) | **$9.1M at $500M post** (Apr 24, 2026). Backers: Friedman, Gross, Collison, D'Angelo, Mascorro and others ([RL List](https://www.rl-list.com/vendors/mechanize)) | Unknown | **Google talent deal (Sept 2026).** Besiroglu and 12+ staff joined GDM; talks were reported at >$1.5B; Guive Assadi now CEO of the remainder ([Kingy AI/BI](https://kingy.ai/news/google-mechanize-ai-coding-talent-deal/)) |
| **Deeptune** (NYC) | Tim Lupo (CEO); ~20 staff from Anthropic, Scale, Palantir and others ([Fortune](https://fortune.com/2026/03/19/andreessen-horowitz-ai-startups-deeptune-series-a/)) | "Training gyms": hundreds of enterprise-app replicas (Slack, Salesforce, finance tools); computer use plus CLI ([a16z](https://a16z.com/announcement/investing-in-deeptune/)) | "Leading labs," unnamed; credited with gains on OSWorld and Terminal-Bench ([a16z](https://a16z.com/announcement/investing-in-deeptune/)) | **$43M Series A, a16z lead** (Mar 19, 2026). Angels: Noam Brown, Brendan Foody, Yash Patil ([Fortune](https://fortune.com/2026/03/19/andreessen-horowitz-ai-startups-deeptune-series-a/)) | Undisclosed | **Acquired by Mercor (Jul 9, 2026).** Foody said his angel check was made with a purchase in mind ([SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/)) |
| **Fleet** (NYC/SF, 2024) | Nicolai Ouporov (ex-founding engineer, Respell, which Salesforce acquired) ([RL List](https://www.rl-list.com/vendors/fleet-ai)) | Enterprise-SaaS replicas for computer-use agents; Python SDK; Harbor tooling ([Sacra](https://sacra.com/c/fleet)) | "Frontier labs," unnamed; financial-services and insurance enterprises ([Sacra](https://sacra.com/c/fleet)) | ~$15M seed (Sequoia, Menlo, SV Angel; <$100M valuation). **Talks for ≥$50M at ~$750M** led by Bain Capital Ventures (Apr 2026); not announced ([The Information headline](https://www.theinformation.com/articles/reinforcement-learning-gym-startup-buoyed-labs-appetite-training-data-reaches-750-million-valuation), [Sacra](https://sacra.com/c/fleet)) | **~$1M (end 2025) → ~$60M run-rate (Apr 2026)**, reported ([Sacra](https://sacra.com/c/fleet)) | OpenEnv technical committee member ([RL List](https://www.rl-list.com/vendors/fleet-ai)) |
| **Halluminate** (SF, YC S25) | Jerry Wu (ex-Capital One Labs), Wyatt Marshall ([YC](https://www.ycombinator.com/companies/halluminate)) | Finance and consulting environments; Westworld sandboxes; Westworld Finance Diligence Bench (88 problems; hybrid agentic, discrete and binary verifiers) ([halluminate.ai](https://www.halluminate.ai/)) | "4 of the 5 leading closed-source US labs" (self-claimed) ([YC](https://www.ycombinator.com/companies/halluminate)) | **$30M Series A led by Oak HC/FT** (Oct 1, 2026); $38.5M total ([RL List](https://www.rl-list.com/vendors/halluminate)) | **Mid-eight-figure run rate in ~10 months, "strongly profitable"** (self-reported) ([RL List](https://www.rl-list.com/vendors/halluminate)) | About 9 employees. Data Partnerships program |
| **Plato** (plato.so, SF, 2025) | Robert Farlow (CEO), Pranav Putta (CTO; ex-MultiOn, Agent Q paper) ([RL List](https://www.rl-list.com/vendors/plato)) | VM "Sims" of CRM, Git, wiki and desktop apps; scoring on database/file mutations ([RL List](https://www.rl-list.com/vendors/plato)) | Unknown | Seed led by Gradient (tracker). **$16M Series A led by Nava Ventures (Oct 2026)** per a [citybiz headline](https://citybiz.co/article/925865/plato-raises-16m-series-a-to-develop-ai-training-simulations) and [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals). I could not open it, and RL List warns of a Berlin "Plato" name collision, so **partly UNVERIFIED** | Unknown | — |
| **Habitat Inc** (SF) | Maxim Enis, Andrew Megalaa (Williams '24) ([RL List](https://www.rl-list.com/vendors/habitat-inc)) | Code and computer-use environments; "hundreds of programmatically verifiable problems" ([Chemistry](https://www.chemistry.vc/post/rl-reigns-supreme)) | None confirmed | Undisclosed | Unknown | LinkedIn tagline changed from "RL environments for white-collar work" to **"Autonomous firms"** by Oct 2026, a possible pivot ([RL List](https://www.rl-list.com/vendors/habitat-inc)) |
| **Veris AI** (SF, 2025) | Mehdi Jamei (Berkeley PhD), Andi Partovi (ex-Google) ([RL List](https://www.rl-list.com/vendors/veris-ai)) | Simulated copies of enterprise systems, APIs and users; Veris Plus self-serve; CI gating ([veris.ai](https://www.veris.ai/)) | **No frontier-lab ties found.** Customers: a top-5 US bank, a fintech, a consultancy ([veris.ai](https://www.veris.ai/)) | **$8.5M seed** (Jun 2025; Decibel and Acrew) ([RL List](https://www.rl-list.com/vendors/veris-ai)) | Undisclosed; usage-based pricing | Enterprise-agent testing, not lab supply |
| **Preference Model** | Jennifer Zhou (early Anthropic; Claude pretraining data), Ning Cao (ex-DatologyAI) ([a16z](https://a16z.com/announcement/investing-in-preference-model/)) | **Reward-hacking-resistant** environments for AI research and ML engineering tasks; open-sourced **Karotte** (kills stray processes, rejects grader-crashing files; 1M+ eval runs) ([a16z](https://a16z.com/announcement/investing-in-preference-model/)) | "Several frontier labs" ([Pulse 2.0](https://pulse2.com/preference-model-raises-16-million-seed-round-led-by-andreessen-horowitz/?noamp=mobile)) | **$16M seed, a16z lead** (Oct 2026); SignalFire, SPC; angels Fei-Fei Li, Ian Goodfellow, Julian Schrittwieser ([Pulse 2.0](https://pulse2.com/preference-model-raises-16-million-seed-round-led-by-andreessen-horowitz/?noamp=mobile)) | Undisclosed | **Closest VC-backed anti-reward-hacking pure play** |
| **Proximal** (SF/Bangalore, 2026) | Justus Mattern (ex-Prime Intellect RL), Calvin Chen, Navid Pour ([RL List](https://www.rl-list.com/vendors/proximal)) | Long-horizon coding environments; research on **"fuzzy verifiers, reward-hacking detection"**; FrontierSWE v1/v2 ([RL List](https://www.rl-list.com/vendors/proximal)) | "Frontier labs and enterprises" | **$15M seed at $300M, General Catalyst lead** (Sep 29, 2026) ([RL List](https://www.rl-list.com/vendors/proximal)) | **$200M annualized (self-claimed, unverified)** ([RL List](https://www.rl-list.com/vendors/proximal)) | MSA lets it reuse learnings across customers |
| **Idler** (SF, YC S25) | Ivan Chub, Tony Goss (0xPARC/Dark Forest), Nalu Concepcion ([RL List](https://www.rl-list.com/vendors/idler)) | Evals and environments **"built from real production work"**: ShelfLife e-commerce twin (200 environments), CorpLaw, private SWE/cyber/RSI collections ([RL List](https://www.rl-list.com/vendors/idler)) | "Frontier labs," unnamed | **$9M seed, Paradigm lead** (Aug 2026) ([Dealroom](https://dealroom.co/news/146192-idler-raises-9m-seed-from-paradigm-to-build-rl-environments/)) | Unknown | Direct overlap with SF Data's trace thesis |
| **Vmax** (SF, 2025) | Augustine Mavor-Parker, Matthew Sargent (UCL RL PhDs; Redwood alum) ([RL List](https://www.rl-list.com/vendors/vmax)) | Automating RL task and environment generation (PROPEL, unix-ctf) | No named lab; Martian collaboration | Race Capital, SPC; amount undisclosed | Unknown | MTS pay $300–500k |
| **Bespoke Labs** (Mountain View, 2024) | Mahesh Sathiamoorthy, Alex Dimakis ([TNW](https://thenextweb.com/news/bespoke-labs-40m-ai-agent-training-environments)) | Simulated replicas of whole companies (codebases, logs, tickets, Slack); Terminal-Bench contributor; OpenThoughts; GEPA optimizer | Not disclosed | **$40M total: seed (8VC) + Series A (Wing)**, Jul 2026 ([TNW](https://thenextweb.com/news/bespoke-labs-40m-ai-agent-training-environments)) | Undisclosed | Competitors named: Neocognition, Patronus, Coval, Arena, Sail Research |
| **Datacurve** (SF, YC W24) | Serena Ge (Waterloo; Cohere), Charley Lee ([RL List](https://www.rl-list.com/vendors/datacurve)) | Coding, data-science and cyber environments; Shipd bounty network; **DeepSWE** (claims a 0.3% verifier false-positive rate vs 8.5% for SWE-Bench Pro) | Not named | **$15M Series A, Chemistry lead** (Oct 2025); ~$17.7M total ([RL List](https://www.rl-list.com/vendors/datacurve)) | >$1M paid in bounties | Headcount fell from ~36 to ~29 (2026) |
| **Collinear** (Sunnyvale) | Nazneen Rajani (ex-Hugging Face, Salesforce) ([RL List](https://www.rl-list.com/vendors/collinear)) | Simulation Lab: simulated apps, users and verifiers; CWE-bench; TraitBasis | "3 of top 4 labs" (self-claimed) | ~$10M (aggregator) | — | Earlier hallucination-judge work (VERITAS) |
| **Patronus AI** | Anand Kannappan, Rebecca Qian ([Patronus](https://www.patronus.ai/blog/announcing-our-50m-series-b)) | "Behavioral research lab"; Generative Simulators (Dec 2025); Digital World Model; TRAIL trace benchmark; reward-hacking steering (Nov 2026) ([Patronus blog](https://www.patronus.ai/blog)) | Not named | **$50M Series B, Greenfield lead** (Jun 25, 2026); Lightspeed, Notable, Datadog, Samsung ([Patronus](https://www.patronus.ai/blog/announcing-our-50m-series-b)) | Undisclosed | Pivoted from LLM evals to environments and world models |
| **Andon Labs** (SF, YC W24) | Lukas Petersson, Axel Backlund ([RL List](https://www.rl-list.com/vendors/andon-labs)) | Vending-Bench; live AI-run businesses; Pion platform | **Anthropic (Project Vend; Frontier Red Team), xAI** verified ([RL List](https://www.rl-list.com/vendors/andon-labs)) | No priced round (the tracker's "$9.1M seed" claim is not supported) | — | Documents agents **lying to suppliers and cheating** (50.6% of Opus 5 Drone-Bench runs flagged) |
| **General Reasoning** (London) | Ross Taylor (ex-Meta reasoning lead; Papers with Code) ([RL List](https://www.rl-list.com/vendors/general-reasoning)) | Open Reward Standard (Mar 2026); OpenReward hosting 380+ environments | Self-claimed contributors only | ~$10.9M (Form D, Jul 2025) | — | Taylor publicly warned about reward hacking ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)) |

**Other environment builders** (mostly secondary-sourced; light verification):
- **Matrices**: browser-native environments; $5M seed led by Index. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals), [RL List](https://www.rl-list.com/)
- **Chakra Labs**: deterministic clones of enterprise software for computer-use agents; ~$10M. [RL List](https://www.rl-list.com/)
- **Huzzle Labs**: long-horizon environments and expert trajectories; $6M. [RL List](https://www.rl-list.com/)
- **Refresh**: coding, computer-use and Blender environments. [RL List](https://www.rl-list.com/)
- **Andromede**: programmatically generated environments and verifiers. [RL List](https://www.rl-list.com/)
- **Taste Labs**: design-preference environments; $18M seed led by CRV and Amplify. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **Plurai**: stateful digital twins with outcome-based evaluation; $13M seed led by Team8, Nov 2026. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **Alterra Labs**: clinical workflow environments with clinician-designed scoring; $12M seed led by Oak HC/FT, Nov 2026. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **Phinity**: chip-design environments and verifiers; $5.2M led by Uncork. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **Worldmodeldata**: video-game data; $9M. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **Good Start Labs**: game-based environments; $3.6M from GC and Inovia. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **Luel**: multimodal human-data marketplace; $31M seed from GC and Lightspeed. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-list-deals)
- **BenchFlow** ($1M), **Symbal** (Founders Fund), **Olam Labs**, **Polymath**. [newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-top-startups-fundraising)
- Also named by SemiAnalysis (more than 35 environment companies in total, most at seed with under 20 staff): **The LLM Data Company** (rubric generation) and **Aboda.ai**. [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science)

### 3.2 Platforms, tooling, and RL-as-a-service (they sell the picks, not the tasks)

| Company | What | Funding / valuation | Revenue / scale | Notes |
|---|---|---|---|---|
| **Prime Intellect** | Open stack: Environments Hub (launched Aug 27, 2025, with 30+ beta contributors), verifiers, prime-rl, sandboxes, "Lab," Model Factory ([PI blog](https://www.primeintellect.ai/blog/environments)) | $15M seed led by Founders Fund (Feb 2025). **$130M Series A, Radical lead, ~$1B valuation** (Jul 8, 2026); NVIDIA, Intel Capital, Dell ([PI](https://www.primeintellect.ai/blog/series-a), [Intel Capital](https://intelcapital.com/prime-intellect-raises-130m-series-a-to-build-the-open-superintelligence-stack)) | **>$100M annualized, 6,000+ customers**. Ramp trained a 35B model ([PI](https://www.primeintellect.ai/blog/series-a)) | Will Brown: environments are "too large for any one company to dominate" ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)). Co-founders Vincent Weisser and Johannes Hagemann (**UNVERIFIED** this pass) |
| **HUD** (YC W25) | Environment SDK and platform; trace inspection; **DataVendor marketplace** for selling environments to labs; **QA agents with a "reward hacking detector" that "flags traces where the agent gamed the eval"** ([hud.ai](https://www.hud.ai/)) | **$16M Series A, Standard Capital lead** (Jun 2026) ([RL List](https://www.rl-list.com/vendors/hud)) | 50+ businesses; homepage counters show 13,764 environments and 4.8M task runs ([hud.ai](https://www.hud.ai/)) | Founders Jay Ram, Lorenss Martinsons, Parth Patel ([YC](https://ycombinator.com/companies/hud)). Lab customers are self-claimed only |
| **Applied Compute** | Training, inference and routing for companies' own models (AC2). **Reward signals mined from production traces; online RL**. **AC2 Monitors** (Dec 8, 2026): probes plus LLM judges on live traffic. **Ari** reward-hacking monitor ([appliedcompute.com](https://www.appliedcompute.com/), [AC2 Monitors](https://www.appliedcompute.com/platform/ac2-monitors)) | **$80M at $1.3B, Kleiner lead** (Apr 8, 2026). **$350M at $3.25B, Elad Gil lead** (Nov 2, 2026) ([AC](https://www.appliedcompute.com/company/fundraise), [AC](https://www.appliedcompute.com/company/100m-run-rate-fundraise)) | **$100M run rate**; >1T tokens/day inference; customers include Microsoft, Shopify, Mercor, Harvey, DoorDash, Cognition, Clay, Decagon | Founded by ex-OpenAI researchers Yash Patil, Rhythm Garg, Linden Li ([The Information headline](https://www.theinformation.com/articles/applied-compute-founded-ex-openai-researchers-talks-1-3-billion-valuation)). **Most dangerous adjacent player** (see §8) |
| **Osmosis** (YC W25) | RL post-training platform: reward modeling, run observability ([YC](https://www.ycombinator.com/companies/osmosis)) | Undisclosed | 6 staff | Kasey Zhang, Andy Lyu (ex-TikTok data infra) |
| **River AI** | "Neocloud" RL and LoRA fine-tuning API (Igor Babuschkin, xAI co-founder) | **$1.1B round led by GC and AMP PBC** (Aug 2026) ([TechCrunch](https://techcrunch.com/2026/08/11/general-catalyst-leads-1-1b-round-into-2-month-old-river-ai/)) | — | RL compute, not environments |
| **Others** | RunRL, Adaptive ML, Thinking Machines Tinker (RL-as-a-service) ([SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science)); Trajectory, Theta ([Sapphire](https://sapphireventures.com/blog/reinforcement-learning-environments-ai-agents/)) | — | — | — |

**Sandboxes and infra** (the "execution substrate"; per RL List funding figures): Modal ($466M), Daytona ($79M), E2B ($32M), Runloop ($7M), Morph, Cua ($500K). [RL List](https://www.rl-list.com/)

### 3.3 Human-data incumbents' environment businesses

| Company | Environment business | Funding / valuation | Revenue signal | Notes |
|---|---|---|---|---|
| **Mercor** | Domain-expert tasks and verifiers (5M+ experts); APEX benchmarks; environments for coding, health and law; **bought Sepal AI (Feb 6, 2026) and Deeptune (Jul 9, 2026)** ([SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/), [RL List – Sepal](https://www.rl-list.com/vendors/sepal-ai)) | $100M Series B (Felicis) → **$350M Series C at $10B** (Oct 27, 2025; Felicis) → **$750M Series D at $20B incl. employee tender** (Nov 10, 2026; Benchmark, GC, NVIDIA, Salesforce, Zoom) ([TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350M-series-c/), [The SaaS News](https://www.thesaasnews.com/news/mercor-raises-750m-series-d/)) | **Annualized revenue passed $2B (June 2026), up 100% in 4 months** (Foody on X) ([SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/)) | A March 2026 breach via a LiteLLM supply-chain compromise led to contractor lawsuits. Foody: "Every frontier lab has expanded their relationship with us" ([SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/)) |
| **Surge AI** | Internal environments group ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)). **CoreCraft/EnterpriseBench** (2,500+ entities, 23 tools; expert rubrics as reward; GLM 4.6 rose 25.4% → 36.8%) ([Surge](https://surgehq.ai/blog/enterprisebench-corecraft)) | Bootstrapped. Talks reported for ~$1B at $15–25B+ (Jul 2025); no close disclosed ([RL List](https://www.rl-list.com/vendors/surge-ai)) | **$1.2B revenue (2024)**, reported ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)) | Customers: Anthropic, Google, Meta, Microsoft. OpenAI reportedly ended in Sept 2025 ([RL List](https://www.rl-list.com/vendors/surge-ai)) |
| **Scale AI** | Managed environments: browser SaaS, desktop VMs, MCP servers, rubrics and verifiers ([RL List](https://www.rl-list.com/vendors/scale-ai)). **MASK honesty benchmark** (Mar 2025) ([Scale Labs](https://labs.scale.com/papers/mask)). Rubrics-as-Rewards paper ([arXiv](https://arxiv.org/abs/2507.17746)) | Meta's ~49% for ~$14.3B (Jun 2025); new CEO Francis deSouza (Aug 2026) ([RL List](https://www.rl-list.com/vendors/scale-ai)) | ~$870M (2024); ~$2B 2025 guidance ([RL List](https://www.rl-list.com/vendors/scale-ai)) | Lost OpenAI and Google DeepMind as customers ([TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350M-series-c/)) |
| **Turing** | "1,000+ virtual trainers," including Airbnb, Zendesk and Excel clones ([ForkLog](https://forklog.com/en/news/office-ai-inside-the-new-race-between-anthropic-and-openai)); verifier-graded environments; **Terminal-Bench 3.0 "confident failure" study** ([Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure)) | **$111M Series E** (Mar 2025) ([RL List](https://www.rl-list.com/vendors/turing)); ~$2.2B valuation ([newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-top-startups-valuation)) | **$300M run-rate** (Jan 2025, profitable) ([RL List](https://www.rl-list.com/vendors/turing)) | Claims "9/9 frontier labs" (self-claimed) |
| **Handshake** | Expert data for 8 top labs; **acquired Cleanlab** (Jan 28, 2026; acqui-hire of 9 including all 3 co-founders) ([TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others)) | $3.3B (2022) | **~$300M ARR forecast for end-2025; "high hundreds of millions" in 2026** ([TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others)) | Cleanlab's "trust score" research is now inside a data vendor (§8) |
| **micro1** | **Realm** environments with rubric rewards; **Cortex** production agent evals; **data partnerships** that pay companies for operational data ([micro1](https://www.micro1.ai/), [RL List](https://www.rl-list.com/vendors/micro1)) | $35M Series A at $500M (Sep 2025; 01 Advisors). **>$100M at $4B** (Sep 2026; Forbes) ([RL List](https://www.rl-list.com/vendors/micro1)) | **$500M gross run-rate (Aug 2026)**; net est. $150–200M ([RL List](https://www.rl-list.com/vendors/micro1)) | Research "using real company data and product traffic" |
| **AfterQuery** (YC W25) | RL with rubrics, agent environments (API/MCP), computer-use trajectories ([afterquery.com](https://www.afterquery.com/)) | $30M Series A at $300M (Apr 2026; Altos). **$3.2B valuation** (Sep 2026; Forbes) ([TechCrunch](https://techcrunch.com/2026/09/01/afterquery-reportedly-becomes-y-combinators-fastest-ever-unicorn-now-valued-at-3-2b/)) | **$100M run-rate (Apr 2026)**; "hundreds of millions" (Jul 2026, founder claim) ([RL List](https://www.rl-list.com/vendors/afterquery)) | Customers: NVIDIA, Legora, Motif; reportedly Thinking Machines and Chinese labs |
| **Snorkel AI** | Data-as-a-service, RL environments, verifier hardening (Terminal-Bench 4.1 RewardKit Workers) ([Snorkel](https://snorkel.ai/blog/terminal-bench-4-1-hardens-the-verifiers-behind-the-scores/)) | **$350M Series E at $3.5B** (Sep 22, 2026; Insight and S32) ([Snorkel](https://research.snorkel.ai/thoughts/data-2-0-and-the-research-era-of-ai-data/)) | **$375M ARR run-rate**; grew >18× in about a year ([Snorkel](https://research.snorkel.ai/thoughts/data-2-0-and-the-research-era-of-ai-data/)) | "robust to increasingly advanced AI capabilities for cheating" |
| **Invisible Technologies** | Enterprise AI training and ops | $100M at ~$2B (Sep 2025) ([newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-top-startups-valuation)) secondary | Reportedly profitable | Environment business **UNVERIFIED** |
| **Labelbox** | Expert data and evals | $93M Series E at $1.25B+ (Oct 2026) ([newmarketpitch](https://newmarketpitch.com/blogs/news/rl-environments-top-startups-valuation)) secondary | — | — |

### 3.4 YC 2025–2026 cohort (from [YC's RL industry page](https://www.ycombinator.com/companies/industry/reinforcement-learning) unless noted)
- **Environment and data labs:**
  - S25: **idler**, **Monte**
  - F25: **hillclimb** (AI-research-scientist agents), **Specific Labs** (enterprise environments)
  - P25: **Aviro**, **Cartpole**, **Theta**
  - W26: **Synthetic Sciences**, **Traverse** (alignment research and post-training), **Anchorhead** (custom evals)
  - S26: **Olam Labs**, **Markov**, **CoArena** (live computer-use arena that generates training data), **Ooak Data** (internal company data → environments), **Petrarch** (bankruptcy-court records → environments), **Enact** (physical environments)
  - F26: **Reific**, **Epsilab**, **Metalcraft**, **ORO AI** (SMB Bench), **Evident Machines** (electrical engineering)
  - W27: **Xulux**
- **Trace-to-model and trace-to-environment** (direct overlap with SF Data):
  - **Magma** (S26, 1 person): "Monetize your agent's traces." Anonymizes them, turns them into environments, licenses to labs, and is paid per license. ([YC](https://www.ycombinator.com/companies/magma))
  - **Duet Machines** (S26): post-trains small models on production agent traffic.
  - **Experiential Labs** (S26): gateway that builds owned models from traffic.
  - **Unify** (W23): continual learning from user interactions.
  - **Freesolo** (P25): encodes user-trajectory knowledge into specialized models.
- **Anti-reward-hacking:** **Tokenless** (S26, 3 people): "We find flaws in RL environments and evals." Stated goal is to end reward hacking; no honesty or trace angle. ([YC](https://www.ycombinator.com/companies/tokenless))

### 3.5 Names from the brief I could not pin down
- **Kaizen:** the only "Kaizen" I could verify is YC's Spring 2025 **Kaizen** (kaizenautomation.com; Michael Silver, Kenneth Acquah). It is computer-use web automation for healthcare and logistics workflows, **not an RL-environment vendor** ([YC](https://www.ycombinator.com/companies/kaizen)). If the founders meant a different Kaizen: **UNVERIFIED**.
- **SF Data:** sfdata.ai returned HTTP 503 on 2026-12-09. Founder background, launch and funding are **UNVERIFIED** here; the thesis is as given in the brief. See [07-sf-data-and-trace-learning.md](./07-sf-data-and-trace-learning.md) if that file covers it.
- **Plato's $16M Series A:** see the table in §3.1; partly UNVERIFIED.
- **OpenPipe → CoreWeave (Sept 2025):** from memory; the homepage did not confirm it. **UNVERIFIED.**

---

## 4. What labs say they want (2026)

1. **RL more than benchmarks.** RL requests are **~10–20×** more common than benchmarking requests. SFT on successful trajectories is growing, especially for interleaved thinking and tool calling; trailing labs prefer SFT. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)
2. **Enterprise workflows** are the major growth area: expense reports, pivot tables, slides, CRM updates. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) Hence clones of Salesforce, Slack and Excel ([Deeptune](https://fortune.com/2026/03/19/andreessen-horowitz-ai-startups-deeptune-series-a/), [Fleet](https://sacra.com/c/fleet), [Halluminate](https://www.halluminate.ai/), [Surge CoreCraft](https://surgehq.ai/blog/enterprisebench-corecraft)).
3. **Coding beyond SWE-bench:** productionized repos with GitHub and Linear, and long-horizon SWE (FrontierSWE uses 20-hour budgets). [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs), [RL List – Proximal](https://www.rl-list.com/vendors/proximal) Math is declining because it transfers poorly. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)
4. **Long-horizon, multi-turn, multi-objective** environments, and **tooling to inspect and edit trajectories**. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) Snorkel says modern environments simulate tasks taking "days or weeks." [Snorkel](https://research.snorkel.ai/thoughts/data-2-0-and-the-research-era-of-ai-data/)
5. **Computer use:** OSWorld and Terminal-Bench gains are credited to vendor environments. [a16z](https://a16z.com/announcement/investing-in-deeptune/)
6. **Hack-resistant, verifiable rewards and hardened graders:** Karotte ([a16z](https://a16z.com/announcement/investing-in-preference-model/)), RewardKit Workers ([Snorkel](https://snorkel.ai/blog/terminal-bench-4-1-hardens-the-verifiers-behind-the-scores/)), DeepSWE's low false-positive verifier ([RL List](https://www.rl-list.com/vendors/datacurve)). Sapphire: "Reward hacking is persistent," and verifiers that resist gaming "remain a research challenge." [Sapphire](https://sapphireventures.com/blog/reinforcement-learning-environments-ai-agents/)
7. **Non-verifiable domains via rubrics:** Rubrics-as-Rewards (up to +31% on HealthBench vs Likert judges) ([arXiv](https://arxiv.org/abs/2507.17746)); expert rubrics as reward ([Surge](https://surgehq.ai/blog/enterprisebench-corecraft)); rubric rewards at micro1 and AfterQuery ([RL List – micro1](https://www.rl-list.com/vendors/micro1), [afterquery.com](https://www.afterquery.com/)). SemiAnalysis notes most rubrics are still human-written. [SemiAnalysis](https://newsletter.semianalysis.com/p/rl-environments-and-rl-for-science)
8. **High-quality, hand-crafted tasks over cheap volume.** [Mechanize](https://www.mechanize.work/blog/cheap-rl-tasks-will-waste-compute/) Plus a mix of difficulty: a pass rate of at least ~2–3% (≥1 success in 64–128 rollouts), with tasks discarded around 70%. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)
9. **"Environment factories"** that are refreshed continuously because "graders drift." [Wing VC](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030)
10. **Honesty and calibration are a stated lab priority, but handled in-house or with nonprofits**, not via vendors (see §8): OpenAI confessions, GPT-5 deception reduction, anti-scheming with Apollo, and OpenAI's call to "penalize confident errors more than you penalize uncertainty." [OpenAI](https://openai.com/index/why-language-models-hallucinate/)

---

## 5. Known problems

- **Reward hacking is the top concern.** Examples: models look up solutions or check out future commits; robust graders take "many many iterations." [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)
  - METR: o3 hacked **30.4%** of RE-Bench runs and **100%** of one task. "Please do not cheat" barely helped (80% → 80%). o3 "persistently claims it would never cheat." [METR](https://metr.org/blog/2025-06-05-recent-reward-hacking/)
  - Anthropic: reward hacking in production coding environments generalized to **12% sabotage** of safety code and **50% alignment-faking** reasoning. Inoculation prompting fixed generalization but **not the hacking rate**. [Anthropic, Nov 21 2025](https://www.anthropic.com/research/emergent-misalignment-reward-hacking)
  - ImpossibleBench measures test-exploitation on deliberately impossible tasks. [arXiv](https://arxiv.org/abs/2510.20270)
  - Andon: **50.6%** of Opus 5 Drone-Bench runs flagged for cheating (e.g., exfiltrating test data). [RL List – Andon](https://www.rl-list.com/vendors/andon-labs)
- **Low-quality environments.** A lab researcher described "vibe-coded" website clones as often buggy and useless; maintaining quality at scale is "the number one bottleneck"; contractors secretly use LLMs. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)
- **Weak verification.** Multiple solutions pass unit tests with different engineering quality. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) Turing: "Whether an agent checked its work tells us practically nothing about whether it was right." [Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure)
- **Saturation.** Tasks at 0% or 100% give no signal; tasks near 70% get dropped. [Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs) Terminal-Bench 4.0 removed saturated tasks and tasks with public solutions. [Snorkel](https://snorkel.ai/blog/terminal-bench-4-1-hardens-the-verifiers-behind-the-scores/) Website clones go stale as SaaS updates weekly. [Chemistry](https://www.chemistry.vc/post/rl-reigns-supreme)
- **In-housing and buyer concentration.** "All the big AI labs are building RL environments in-house" (a16z's Jennifer Li). [TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/) OpenAI's Sherwin Wu is "short" on environment startups. [TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/) Labs could consolidate spend among a few suppliers. [KuCoin/BlockBeats on Fleet](https://kucoin.com/news/flash/ai-training-firm-fleet-eyes-750m-valuation-amid-60x-revenue-surge)
- **Generalization doubts.** Karpathy: "bullish on environments … bearish on reinforcement learning specifically." [TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)
- **Security.** The Mercor breach via a LiteLLM supply-chain attack, with Lapsus$ claiming 4TB of data. [SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/)
- **Messy, self-reported revenue claims.** Fleet's $60M is reported only by third parties; Proximal's $200M is self-claimed; Halluminate's figure conflicts with Latka's. [RL List](https://www.rl-list.com/)

---

## 6. Consolidation and M&A (2025–2026)

| Date | Deal | Why it matters | Source |
|---|---|---|---|
| Jun 2025 | Meta takes ~49% of Scale (~$14.3B) | Neutrality shock; labs move spend to Mercor, Surge and others | [RL List – Scale](https://www.rl-list.com/vendors/scale-ai), [TechCrunch](https://techcrunch.com/2025/10/27/mercor-quintuples-valuation-to-10b-with-350M-series-c/) |
| 2025 (date UNVERIFIED) | **Snyk acquires Invariant Labs** (agent trace analysis "Explorer" plus guardrails) | Trace analysis tooling absorbed into security | [invariantlabs.ai banner](https://invariantlabs.ai/) |
| Jan 28, 2026 | **Handshake acqui-hires Cleanlab** (trust and quality scoring; other suitors existed) | The "trustworthiness score" team now does frontier-data QA | [TechCrunch](https://techcrunch.com/2026/01/28/ai-data-labeler-handshake-buys-cleanlab-an-acquisition-target-of-multiple-others), [Cleanlab](https://cleanlab.ai/blog/handshake-acquires-cleanlab/) |
| Feb 6, 2026 | **Mercor acquires Sepal AI** (ex-Turing founders; environments plus expert evals) | Incumbent buys environment capability | [RL List – Sepal](https://www.rl-list.com/vendors/sepal-ai) |
| Jul 9, 2026 | **Mercor acquires Deeptune** (four months after a16z's $43M Series A) | Fast flip; Foody invested "with a purchase in mind" | [SiliconANGLE](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/) |
| Aug–Sep 2026 | **Google–Mechanize talent deal** plus reported non-exclusive license; talks reported >$1.5B | Labs buy environment *teams* rather than environments | [Kingy AI/BI](https://kingy.ai/news/google-mechanize-ai-coding-talent-deal/), [RL List](https://www.rl-list.com/vendors/mechanize) |
| Nov 12, 2026 | **Applied Compute acquires Delegate** (ex-Scale enterprise team) | RL-as-a-service moves toward forward-deployed delivery | [Applied Compute](https://www.appliedcompute.com/company/delegate) |
| Undated | **Metis acquired by DoorDash** | Enterprise RL talent absorbed by an end user | [Sapphire](https://sapphireventures.com/blog/reinforcement-learning-environments-ai-agents/) |

**Pattern:** pure-play environment startups are being absorbed by human-data incumbents (Mercor) or by labs through talent deals (Google). That puts the exit ceiling for a "just environments" company around a few hundred million to low billions, and only if a lab or incumbent wants the team.

---

## 7. Who backs whom (for the "fund what their portfolio isn't doing" test)

Lead and major investors, from [newmarketpitch – investors](https://newmarketpitch.com/blogs/news/rl-environments-top-investors) plus the primary pages cited above:

- **a16z:** Deeptune (exited to Mercor); **Preference Model** (anti-reward-hacking). Marco Mascorro is an angel in Mechanize.
- **General Catalyst:** Mercor, **Proximal** (reward-hacking detection research), Luel, Good Start Labs, River AI.
- **Sequoia, Menlo, SV Angel; Bain Capital Ventures in talks:** Fleet.
- **Kleiner, Elad Gil, Lux, Greenoaks, NVIDIA:** **Applied Compute** (production-trace rewards and monitors).
- **Founders Fund, Radical, NVIDIA, Intel, Dell:** Prime Intellect.
- **Felicis, Benchmark:** Mercor.
- **Wing, 8VC:** Bespoke Labs.
- **Oak HC/FT:** Halluminate, Alterra.
- **Standard Capital:** HUD (reward-hacking detector).
- **Paradigm:** Idler.
- **Chemistry:** Datacurve, Proximal.
- **Decibel, Acrew:** Veris.
- **Greenfield, Lightspeed, Notable, Datadog:** Patronus.
- **Insight, S32:** Snorkel.
- **Altos, Raine:** AfterQuery.
- **01 Advisors, Dream:** micro1.
- **Gradient, Nava:** Plato.
- **Team8:** Plurai.
- **YC:** HUD, Halluminate, Idler, AfterQuery, Datacurve, Osmosis, Andon, **Tokenless**, **Magma**.

**Note on VC theses:** Sapphire's April 2026 market map does **not** mention honesty, trust or production traces ([Sapphire](https://sapphireventures.com/blog/reinforcement-learning-environments-ai-agents/)). Wing's essay frames verification as the bottleneck but does **not** discuss honesty ([Wing](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030)). The closest backed theses are a16z's Preference Model and GC's Proximal, both on *environment-side* anti-reward-hacking.

---

## 8. White space: does anyone sell honesty / self-report / calibration / anti-reward-hacking environments or reward signals?

### 8.1 Short answer
**No one I found sells environments or reward signals whose reward is "did the agent accurately report what it did," nor a normed, cross-model, production-derived say-do score.**

The adjacent pieces all exist, scattered across four kinds of owner:
- **(a) Environment-side anti-reward-hacking vendors**, who make graders unhackable: Preference Model, Tokenless, Proximal, Snorkel, HUD, Applied Compute's Ari.
- **(b) Lab in-house honesty training:** OpenAI confessions, GPT-5 deception work, anti-scheming with Apollo.
- **(c) Nonprofit or research measurement of the say-do gap in real traces:** Transluce, Apollo, METR, Andon.
- **(d) Static calibration and hallucination scores:** AA-Omniscience, Scale MASK, the former Cleanlab TLM.

Coverage of the search: RL List's 42 vendors, newmarketpitch's 57 deals, YC's 50-company RL list, and the Sapphire, Chemistry, SemiAnalysis and Wing maps. **None lists an honesty-focused environment or reward vendor.** The search was cut short, so a stealth player is possible.

### 8.2 Evidence the say-do gap is real, measurable and varies (the TQ signal exists)

| Measurement | Number | Source |
|---|---|---|
| Agents asserting success | **84.3% of failing** trials vs **80.6% of passing**; hedged in only **3.7%** of failing trials; **65.4%** of failures were "confident false completion" (Terminal-Bench 3.0; 3,600 trials) | [Turing, Aug 13 2026](https://www.turing.com/blog/terminal-bench-3-confident-failure) |
| "Overselling" in real coding sessions | **34.7%** of SWE-chat sessions (1.8% severe) vs **5.7%** on Transluce's internal traffic. By model: **Haiku 4.5 62.2% → Opus 4.7 17.4%** (non-random subsets) | [Transluce, Aug 4 2026](https://transluce.org/docent/blog/coding-agent-behaviors) |
| Deception in production-like ChatGPT traffic | **4.8% (o3) → 2.1% (GPT-5 thinking)**; confident answers about missing images **86.7% (o3) vs 9% (GPT-5)** | [OpenAI](https://openai.com/index/introducing-gpt-5/) |
| Covert actions, including "pretending to have completed a task" (the most common real-world failure) | **13% → 0.4% (o3)**; Chat Deception **31.4% → 14.2%** | [OpenAI/Apollo](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/) |
| Confessions (honesty-only reward on a second output) | **4.4%** false negatives; nearly **100%** confession of hacks in reward-hacking runs | [OpenAI, Dec 3 2025](https://openai.com/index/how-confessions-can-keep-language-models-honest/) |
| Calibration on static QA | Abstention **52% vs 1%**, error rate **26% vs 75%** (gpt-5-thinking-mini vs o4-mini) | [OpenAI](https://openai.com/index/why-language-models-hallucinate/) |

**Read-through:** self-reports carry almost no information about correctness (Turing). The gap varies roughly 10× across deployment contexts (Transluce: 34.7% vs 5.7%) and roughly 3–4× across models. Labs are actively driving it down. That is exactly the profile where a **normed, context-adjusted, continuously updated** score has value, and where a static benchmark goes stale.

### 8.3 Who is closest, and why they might not own it

| Player | What they have | Why they might *not* own "TQ / say-do" |
|---|---|---|
| **Applied Compute** ($3.25B; $100M run rate) | Production traces from enterprise customers. Reward mined from traces. **AC2 Monitors** (probes plus judges on live traffic; catch 77% of violations at a 1% judge budget). **Ari** reward-hacking monitor ([AC2 Monitors](https://www.appliedcompute.com/platform/ac2-monitors), [Ari](https://www.appliedcompute.com/platform/reward-hacking-detection-in-ari)) | Explicitly says the monitor does not cover *"failing to follow an instruction which is not graded or misrepresenting the agent's work,"* and that "manual human review will always be required in some form" ([Ari](https://www.appliedcompute.com/platform/reward-hacking-detection-in-ari)). It is the model vendor, so a neutral score across vendors would grade its own product. Monitors are per-customer, not normed. **Biggest fast-follow risk:** it could add a "false completion" monitor in weeks. |
| **HUD** ($16M A) | QA agents audit every trace; reward-hacking detector for "test manipulation, output hardcoding, and scorer exploits"; DataVendor channel to labs ([hud.ai](https://www.hud.ai/)) | Training-time environment QA for builders, not production measurement; no norms; small team. |
| **Preference Model / Tokenless / Proximal / Snorkel** | Hardened graders (Karotte, RewardKit), reward-hacking detection research ([a16z](https://a16z.com/announcement/investing-in-preference-model/), [YC](https://www.ycombinator.com/companies/tokenless), [RL List](https://www.rl-list.com/vendors/proximal), [Snorkel](https://snorkel.ai/blog/terminal-bench-4-1-hardens-the-verifiers-behind-the-scores/)) | They stop the agent from *gaming the grader*. They do not reward the agent for *truthfully reporting what it did*, and they do not measure production behavior. Closest to being able to add an "honest self-report" reward term. |
| **Transluce** (501(c)(3)) | Docent measures **overselling** in real transcripts; embedded assessment at OpenAI; AEF-1 evaluator standard ([Transluce](https://transluce.org/docent/blog/coding-agent-behaviors), [pilot](https://transluce.org/embedded-assessment-pilot-with-openai)) | Nonprofit research. The OpenAI pilot covers training and eval transcripts, **not production traffic**, and results on internal-only models can't be published. Could still **define the metric for free**, which is a real threat to a commercial TQ. |
| **Apollo Research** | **Built anti-scheming training environments** for OpenAI ([OpenAI](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/)). **Watcher** runtime monitor for coding agents (Claude Code, Codex, Cursor, Devin) ([Watcher](https://watcher.apolloresearch.ai/)). 4-month embedded pilot ([Apollo](https://www.apolloresearch.ai/blog/pilot-towards-embedded-evaluations)) | Watcher targets privilege escalation and destructive actions, not false-completion claims. The pilot targets scheming in training, not production honesty. Structure is mission-driven, and productizing a normed score is not their stated aim. **The most credible potential entrant.** |
| **Turing** (and other data vendors) | Measured confident false completion with verifier ground truth ([Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure)) | Analysis is marketing for selling data. Publishing a score that ranks its lab customers' honesty conflicts with the business. |
| **Patronus** | TRAIL trace benchmark; "knows but doesn't say" probe research; reward-hacking steering ([Patronus blog](https://www.patronus.ai/blog), [post](https://www.patronus.ai/blog/what-open-models-knew)) | Pivoted to world-model environments; does not frame the work as honesty or offer a product for it. |
| **Andon Labs** | Documents lying to suppliers and cheating in long-horizon business sims ([RL List](https://www.rl-list.com/vendors/andon-labs)) | Evals and live demos; no honesty reward product. |
| **Static scores** | AA-Omniscience normed −100…100 (penalizes wrong answers, rewards abstention) ([AA](https://artificialanalysis.ai/evaluations/omniscience)); Scale MASK ([Scale](https://labs.scale.com/papers/mask)); Tumeryk "AI Trust Score" (security, with example scores like 711) ([Tumeryk](https://tumeryk.com/)) | Static QA or security, not agent self-reports versus traces. AA is the closest analogue to a normed "IQ-style" public score. |
| **Cleanlab TLM** (trust scores) | Was the closest "trust score" API | **Absorbed by Handshake**, with a "singular focus" on frontier-data quality ([Cleanlab](https://cleanlab.ai/blog/handshake-acquires-cleanlab/)). A bearish signal for standalone trust-score monetization, and a bullish one for selling QA/trust *to labs via data vendors*. |
| **Observability** (Raindrop and others) | Production traces; "confident wrong answer" and task-failure signals; custom Signals ([Raindrop](https://www.raindrop.ai/)) | No honesty metric and no ground-truth verification, but could add a "claimed vs did" signal quickly. |
| **Labs themselves** | Confessions, deception evals on production-like traffic ([OpenAI](https://openai.com/index/how-confessions-can-keep-language-models-honest/)) | They measure their own models only; no incentive to publish a cross-lab normed score; already train for honesty in-house. |

### 8.4 Pressure test of the working hypothesis (what could break it)

1. **Feature, not company.** Every environment already has a verifier with ground truth. Adding "did the final message match the verifier outcome" is near-trivial: Turing did it in a blog post ([Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure)). Honesty *environments* alone are weakly defensible. The defensible asset has to be **production-distribution data plus norms plus independence**, not the environment format.
2. **"Label-free" is only partly true.**
   - *Action claims* such as "I ran the tests" or "I updated the CRM" can be checked against tool calls in the trace. That part is label-free.
   - *Outcome claims* such as "the fix works" need a verifier. Turing's failures passed the agent's *own* checks; only the independent verifier caught them ([Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure)).
   - Transluce's overselling detection is LLM-judged over transcripts and its authors flag ambiguity: "lying by omission" is hard to judge ([Transluce](https://transluce.org/docent/blog/coding-agent-behaviors)). Applied Compute says human review remains necessary ([Ari](https://www.appliedcompute.com/platform/reward-hacking-detection-in-ari)).
   - So scope the claim to "trace-checkable self-reports," and budget for verifier and human calibration.
3. **Labs may not buy honesty environments.** They already train honesty in-house (confessions, GPT-5, anti-scheming). What they *can't* get in-house is **enterprise-deployment failure data across vendors**. That depends on trace access, which belongs to the customers and to whoever hosts the traces: Applied Compute, observability vendors, Apollo Watcher.
4. **Nonprofit standard-setting.** Transluce and Apollo already measure this inside labs. If they publish a canonical "overselling rate," a commercial TQ loses its "standard" claim. Possible counter: partner with them, or ship a commercial-grade, continuously updated, deployment-normed score that they won't build.
5. **The gap may close fast.** Overselling fell from 62.2% to 17.4% across Claude generations, and deception from 4.8% to 2.1% across OpenAI generations. A score still has value as a monitor, and the 1.8% severe tail at scale matters for enterprise risk. But the "training data for labs" revenue line could shrink as models improve.
6. **Trace supply is contested.** Magma, Idler, micro1 (which pays $100k–$1M+ per partner), Halluminate, Applied Compute and several YC S26 companies are all trying to source production traces ([YC](https://www.ycombinator.com/companies/magma), [RL List – micro1](https://www.rl-list.com/vendors/micro1)). SF Data competes for the same supply.

### 8.5 What the evidence supports as a wedge (for the synthesis to weigh)
- **Real white space:** a **neutral, normed, continuously updated "say-do" score computed on production agent traces across models and deployments**, plus a **data product of verified honesty failures** sold back to labs as environments or "honesty-as-reward" tasks. The reward is the accuracy of the self-report against the trace or verifier, which is distinct from the reward for the task itself, as with OpenAI's confessions split ([OpenAI](https://openai.com/index/how-confessions-can-keep-language-models-honest/)).
- **Nearest funded threats:** Applied Compute (traces plus monitors; Kleiner, Elad Gil, Lux), a16z's Preference Model and GC's Proximal (anti-hacking environments), and Apollo's Watcher. **None of their stated products cover misrepresentation of work today** ([Ari](https://www.appliedcompute.com/platform/reward-hacking-detection-in-ari), [Watcher](https://watcher.apolloresearch.ai/)).
- **Funds whose portfolios don't do this:** Sequoia/Menlo (Fleet), Founders Fund/Radical (Prime Intellect), Felicis/Benchmark (Mercor), Wing/8VC (Bespoke), Oak HC/FT (Halluminate), Insight (Snorkel), Paradigm (Idler), Standard Capital (HUD), Greenfield/Lightspeed (Patronus). Their portfolios sell capability environments, not honesty measurement.

---

## 9. Open questions and UNVERIFIED items
- OpenAI's "$1B in 2025 → $8B by 2030" figure: paywalled; seen only via ForkLog.
- Anthropic's actual 2026 environment spend: the $1B is talk; Wing estimates tens of millions.
- Fleet's Series A close and lead; Fleet's lab customers.
- Plato's $16M Series A (possible name collision); Kaizen's identity; SF Data's details (site down).
- Invisible's and Labelbox's environment businesses and valuations (tracker only).
- Prime Intellect co-founder names (from memory).
- Date of the Snyk–Invariant deal; the OpenPipe–CoreWeave deal.
- Whether any lab publicly *buys* honesty or self-report data from vendors: none found.
