# 16. Demand for verified production failures as training and evaluation data

*Compiled 2026-12-09. Method: web search and page fetches only. No sign-ups, no spend. Each fact links to its source and gives the source's date. Undated pages are marked "accessed 2026-12-09". Facts dated before 2026 are marked "(older)". Revenue, customer and headcount figures are the company's own claims unless stated otherwise. Text marked **Inference** is our reasoning, not sourced fact. Study codes (D1, E2, E4, E5, E6, K1) refer to `research/RESULTS.md`; "round-1 audits" means `research/ideation/round1/audits/lab_data__*.md`.*

*Limits. The shared web-search budget ran out partway through this work. After that we only fetched pages whose URLs we already had. Several pages returned HTTP 403 to our fetcher: ServiceNow, Snowflake, Mercor's blog, Quartz, NewsBytes and FourWeekMBA. Facts from those, and from other pages we saw only as search-engine summaries, are marked "(snippet)". We could not confirm them against the page itself.*

## Summary (10 lines)

1. **The thesis is funded and crowded.** [SF Data](https://www.sfdata.com/) (essay, 1 Oct 2026) turns production traces into RL environments. It starts with coding agents and studies "where the system fails". Its job posts claim "Since founding in July we've reached $100M+ in annualized revenue run rate", and one adds "with less than 10 full-time employees" ([Ashby postings, 25 Oct–5 Dec 2026](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)) [verified: all seven listed posts carry the revenue line and describe the business as "turning production traces into training environments for frontier models". The 4 Dec "Founding Engagement Manager" post adds the headcount line; the 5 Dec "Founding Talent" post says "Our team is <10 people". The essay says coding agents are "where we are beginning". All are the company's own claims]. micro1, Handshake, Turing, Mercor, Halluminate and Idler also build training or evaluation assets from real company work.
2. **Prices.** Labs pay $200–$2,000 per RL task, with $20K "rare but possible". Contracts run six to seven figures a quarter, and exclusive deals cost 4–5× more ([Epoch, 12 Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs)) [verified: "multiple interviewees" gave the $200–$2,000 ballpark; the 4–5× figure is two RL-environment founders' estimate]. micro1 says "We license qualifying trajectories for $1–2M annually, with your approval" ([page, accessed 2026-12-09](https://www.micro1.ai/data-partnerships)) [verified: the line sits under "Agent trajectory purchases" in an offer addressed to one partner company, so "per company" is our reading; it is an advertised figure, not a confirmed payment. The page also says data is "Licensed exclusively to labs and enterprises based in the U.S. and allied countries"]. Company-data programmes advertise payouts of $100K–$4M+ ([Handshake, accessed 2026-12-09](https://joinhandshake.com/ai/data-partnerships/license/)).
3. **Nobody publishes a price for verified failure data.** Two sources found none: a 1,779-observation rate sheet ([aidata.broker, 5 Dec 2026](https://aidata.broker/rates)) [verified: no row mentions failures, verified outcomes, bugs or defects; made-to-order coding tasks show $5,000 from 3 figures] and a survey of buyer programmes ([DataVendor, 14 Nov 2026](https://datavendor.ai/blog/which-ai-labs-buy-company-data)) [verified, by absence: the page does not mention traces, trajectories or failures at all]. No programme we found prices failures, but at least one is built around them. AuraOne's trace-licensing programme, built "for AI apps, coding tools, and gateways", says "The value is not the final answer. It is the failure, the recovery, and the proof"; it shares licence proceeds and publishes no rate ([accessed 2026-12-09](https://auraone.ai/data-partnerships/agent-traces)) [corrected: the draft said no programme buys "failures" as a category].
4. **The parties that own the signal already use it.**
   - Cursor's real-time RL turns production user responses into reward and ships an improved Composer "as often as every five hours". In an A/B test the trained model raised "Agent edit persists in codebase" by 2.28% and cut "User sends dissatisfied follow-up" by 3.13% ([26 Mar 2026](https://cursor.com/blog/real-time-rl-for-composer)) [corrected: the draft called these two metrics the reward and penalty. The post reports them as A/B results. It says only that it aggregates user responses "as reward signals" and that "part of our reward is derived from the edits the model makes"].
   - GitHub trains on Copilot Free, Pro and Pro+ interaction data from 24 Apr 2026, unless the user opts out ([25 Mar 2026](https://github.blog/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/)) [verified].
   - OpenAI evaluates models on de-identified Codex production logs ([3 Nov 2026](https://openai.com/safety-alignment/eval-production-behavior-gap/)) [verified].
5. **An independent auditor is the weakest seller of this asset.** It processes its customers' data but does not own it.
   - A trace-licensing guide answers "No" to whether an evaluation platform can license its customers' traces ([Origin, 14 Nov 2026](https://origindatapartners.com/guides/license-ai-agent-traces)) [verified: the row "Observability or evaluation platform holding customers' traces" reads "No: the platform processes the data for its customers". Origin is a data broker; this is its guidance, not law].
   - An article from the AICPA's ethics division says "Redaction does not, by itself, turn confidential client information into nonconfidential information" ([Journal of Accountancy, 2 Nov 2026](https://www.journalofaccountancy.com/issues/2026/nov/asked-to-sell-firm-data-for-ai-training-be-very-cautious/)) [verified: the author is the communications manager of the AICPA Professional Ethics Division. The article also says a sale for AI training "does not eliminate that specific-consent requirement" (ET sec. 1.700.001). The rule binds AICPA members in public practice, so for a code auditor it is an analogy, not an obligation].
6. **The nearest analogs chose not to sell.**
   - In February 2026 HackerOne's researchers asked on X whether their reports had trained its new agents. CEO Kara Sprague replied on LinkedIn that HackerOne does not train generative AI models on researcher submissions or customer confidential data ([The Register, 18 Feb 2026](https://www.theregister.com/2026/02/18/hackerone_ai_policy/)). Its April policy update restates: "We do not train, fine-tune, or otherwise improve GenAI or large language models on confidential customer or researcher data" ([9 Apr 2026](https://hackerone.com/blog/responsible-ai)) [corrected: the quote and date are right, but the April post does not mention the episode. The commitment was first made in February, within days of the concerns].
   - Bugcrowd's RL environments for LLM providers are "derived exclusively from open-source software" ([21 May 2026](https://www.bugcrowd.com/press-release/bugcrowd-launches-reinforcement-learning-environments-to-help-ai-models-learn-real-world-security-skills/)) [verified]. Its terms say "We do not allow third parties to train AI, LLM, or generative AI models on customer or researcher data" (The Register, as above).
7. **Free substitutes for coding tasks are large and growing.**
   - SWE-rebench V2 has 32,079 tasks plus 120,000+ more, under CC BY 4.0 ([arXiv, Feb/Jun 2026](https://arxiv.org/abs/2602.23866)) [verified].
   - Hugging Face publishes Repo2RLEnv as open tooling [verified].
   - Prime Intellect's hub holds 365k+ tasks ([RL List, 5 Oct 2026](https://www.rl-list.com/rl-environments-for-coding)) [verified].
   - Origin says "Coding traces are the most common and face the most free substitutes" (as above) [verified].
8. **Our own data argues against the dataset.**
   - Outcome labels beat label-free agreement by only +1.4pp (CI −2.5 to +4.9) [verified against `lab_data__buyer.md`; the other audits give CIs of −2.5 to +5.0 and −2.2 to +5.1].
   - 46% of greenfails sit on tasks that ≤10% of runs pass [verified].
   - A role-played lab buyer priced tasks at $150–250, with at most 1.5× for a 90-day first look [verified].
   - Outcome rates are largely a property of the repository or owner: a product's record in other repos predicts at AUC 0.50–0.54, so labels travel poorly (round-1 audits; RESULTS.md E2/E4) [corrected: the draft said "Reliability is local". RESULTS.md records that this headline did not survive the E4 audit; only the narrower repository-or-owner statement holds. The AUC figures are right].
9. **Inference: the volume is small.** Random audits yield few failures by design, because E6 fast lanes run near a 2.5% failure rate. Under stated assumptions, 30 audit customers would produce about 10–2,400 licensable tasks a year, worth roughly $2K–$5M non-exclusive. The central case is about 280 tasks and $0.3M a year, less than micro1 offers one company for its trajectories.
10. **Inference: do not pitch the dataset as the moat.**
    - Keep verified-failure labels inside the audit and publish aggregate escape statistics.
    - At most, test a sealed evaluation where only scores leave the sandbox.
    - Selling training data to the labs whose agents the service certifies would trade away independence, the wedge's core asset, for a small revenue line.

## 1. The question, and four forms the asset could take

Each audited change would produce a record. It holds the change and its context (issue, repo state), the AI reviewer's verdict and the deep-verification result. For failures it adds a root cause and usually a reproduction (a failing test). The table lists what could be sold from that record. **The framing is ours (Inference); the reference points in the right-hand column are sourced in §3–§4.**

| Form | What leaves the auditor | Plausible buyers | Nearest market reference |
|---|---|---|---|
| **A. RL training tasks** | Issue, repo snapshot, and the reproduction test as verifier. The agent's failed patch need not be included. | Frontier labs, neolabs, agent vendors | Per-task prices in §3; Real-SWE also offers labs its task set for training; Turing, Idler |
| **B. Sealed evaluation** | Private tasks run in a sandbox; only scores leave | Labs, agent vendors, AI-review vendors, enterprises choosing agents | Real-SWE; Scale's private SWE-Bench Pro commercial subset (older); eval contracts in §3 |
| **C. Failure trajectories** | The agent's run, the verdict and the root cause | Builders of reward models, judges and AI reviewers | micro1 trajectory licences; AuraOne; Sell Traces |
| **D. Aggregate statistics and taxonomy** | Escape rates by agent product, change class and repo type; no customer content | Audit buyers, insurers, standards bodies, press | No priced reference found |

## 2. The 2025–2026 funding wave, updated to December 2026

| Company | Latest money or deal (date) | Scale claim (date; self-reported unless noted) | What it does with real work or failures |
|---|---|---|---|
| **SF Data** (San Francisco Data) | No round disclosed. Chris Barber says he is a small investor ([Data Licensors, checked 14 Nov 2026](https://datalicensors.com/buyers/sf-data)) | Three claims, rising: $0 (Jul), $5.58M (Aug), $61.2M (Sep) on [ARR Club (9–10 Oct 2026)](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months); "$100M+" with "less than 10 full-time employees" in [job posts (25 Oct–5 Dec 2026)](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true); "$0 to about $60M in revenue in three months" per [Arize (Dec 2026)](https://arize.com/blog/post-training-on-your-own-traces/) | "Production traces and the future of data" ([1 Oct 2026](https://www.sfdata.com/)): deployments let it "observe where the system fails"; "naïve user approval is not always evidence of correctness"; "A failed attempt may reveal a broken environment rather than a model limitation"; source companies "can share in the proceeds"; "The majority of economically valuable traces generated today come from coding agents". Job posts: "Analyze agent behavior and failure cases"; "Build PII and secret detection into our pipelines before traces become environments" (Ashby, as above) |
| **Mechanize** | Business Insider reported in Sept 2026 that Google completed a deal hiring co-founder Tamay Besiroglu and more than a dozen staff into Google DeepMind. A $1.5B figure is reported, not confirmed (snippet; relayed by [Business Chief](https://businesschief.com/news/google-completes-us-1-5bn-deal-for-ai-startup-mechanize) and [Kingy AI](https://kingy.ai/news/google-mechanize-ai-coding-talent-deal/), accessed 2026-12-09) | $9.1M raised at $500M post-money ([RL List, 5 Oct 2026](https://www.rl-list.com/rl-environments-for-coding)) | Long-horizon coding environments built by its own staff; no source-code buying programme found ([Origin, 21 Oct 2026](https://origindatapartners.com/guides/sell-source-code-ai-training)) |
| **Prime Intellect** | $130M Series A led by Radical Ventures ([8 Jul 2026](https://www.primeintellect.ai/blog/series-a)). Valuation $1B per [SiliconANGLE (8 Jul 2026, snippet)](https://siliconangle.com/2026/07/08/prime-intellect-raises-130m-1b-valuation-ai-training-platform/), $520M per [Dealroom (snippet)](https://dealroom.co/companies/prime-intellect/); unsettled | "over $100m in annualized revenue", "over 6k customers" (blog, as above) | Environments Hub with 365k+ SWE, terminal and search tasks ([RL List, 5 Oct 2026](https://www.rl-list.com/rl-environments-for-coding)); open, not production-derived |
| **Habitat** | None disclosed; "placeholder website" ([RL List, 5 Oct 2026](https://www.rl-list.com/rl-environments-for-coding)) | None | Programmatically verifiable code and computer-use problems (same source) |
| **Halluminate** | $30M Series A led by Oak HC/FT; $38.5M total ([Fortune, 1 Oct 2026](https://fortune.com/2026/10/01/halluminate-raises-30-million-series-a-oakhc-ft/)) | "mid–eight figures" run-rate, profitable, nine people; four of the top five closed US labs pay (same source) | Benchmarks models on finance tasks, then turns "those failure modes into reinforcement-learning environments" (same source). The closest working example of failures as product, but in finance, not code |
| **Plato** | $16M Series A led by Nava Ventures; $19M total ([Unite.AI, 28 Oct 2026, snippet](https://unite.ai/plato-raises-16-million-series-a-simulated-workplaces-ai-agents)) | Not disclosed | Simulated workplaces (support, finance, healthcare administration) for labs (same source) |
| **Veris AI** | $8.5M seed, June 2025 (older); no 2026 round found ([Gunderson, snippet](https://www.gunder.com/en/news-insights/client-news/veris-ai-emerges-from-stealth-with-a-dollar85m-series-seed-financing)) | Not disclosed | Simulated tools and personas for enterprise agents (snippet) |
| **Bespoke Labs** | $40M total: a Series A led by Wing ($31.3–31.75M by source) plus an earlier 8VC seed ([SiliconANGLE, 6 Jul 2026, snippet](https://siliconangle.com/2026/07/06/ai-post-training-startup-bespoke-labs-raises-40m-funding/)) | Not disclosed | RL environments and infrastructure for frontier labs, newer labs and enterprises (same source). Pays $120 per accepted RL task to contributors ([aidata.broker, reviewed 5 Dec 2026](https://aidata.broker/data/datasets-environments)) |
| **Surge AI** | No outside round on record ([Dealroom chart, snippet](https://dealroom.co/charts/surge-ai-deep-dive?theme=light)) | Passed $1B revenue in 2024 (older); customers include Google, Anthropic, OpenAI (same source) | Buys archives from dead startups for RL gyms ([MIT Technology Review, 13 Oct 2026](https://www.technologyreview.com/2026/10/13/1145755/ai-labs-buying-data-from-dead-startups-to-train-models/)) |
| **Mercor** | $750M Series D at $20B ([Dealroom, 10 Nov 2026, snippet](https://dealroom.co/news/171271-mercor-raises-750m-series-d-at-20b-valuation-to-push-into-enterprise-ai)). Bought Deeptune, a maker of "training gyms" ([SiliconANGLE, 9 Jul 2026](https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/)) | Run-rate passed $2B in June 2026 per CEO Brendan Foody (same SiliconANGLE source); this is gross billings | Pays on delivery for de-identified workplace data ([DataVendor, 14 Nov 2026](https://datavendor.ai/blog/which-ai-labs-buy-company-data)). Earlier, Foody said labs hire experts because "Their customers don't want to give them data to automate" ([TechCrunch, 29 Oct 2025, older](https://techcrunch.com/2025/10/29/how-ai-labs-use-mercor-to-get-the-data-companies-wont-share/)) |
| **Turing** | $111M at $2.2B, Mar 2025 (older) ([TechCrunch](https://techcrunch.com/2025/03/06/turing-a-key-coding-provider-for-openai-and-other-llm-producers-raises-111m-at-a-2-2b-valuation/)); Project Lazarus announced Mar 2026 ([aitrainer.work, figures as of 11 Oct 2026](https://aitrainer.work/enterprise/turing-project-lazarus)) | CEO told Fortune (14 Sep 2026) that Turing bought five to ten failed startups' codebases for tens of thousands of dollars each (same aitrainer.work page) | Builds an RL environment, realistic tasks and automated verifiers from company datasets including codebases, and places data "with frontier AI labs" ([11 Nov 2026](https://www.turing.com/blog/company-data-ai-benchmarks)). Its confident-failure study found agents asserted success in 84.3% of failing trials vs 80.6% of passing ones; the failure modes "continue to shape how we design that data" ([13 Aug 2026](https://www.turing.com/blog/terminal-bench-3-confident-failure)) |
| **Scale AI** | Meta invested $14.3B in Jun 2025 (older), taking nearly half the company ([TechRepublic, 2025, snippet](https://www.techrepublic.com/article/news-scale-ai-layoffs/)). Google had planned to pay Scale $200M in 2025 and moved to cut ties; Microsoft was also reported to be pulling back ([TechCrunch, 14 Jun 2025, older](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)) | Revenue just under $1B in 2025, projected above $1B in 2026 (Forbes via Business Insider). "Dozens" cut from the frontier data team on 4 Dec 2026, "to better serve the evolving needs of our AI lab and enterprise customers" ([US Layoff Radar, 5 Dec 2026](https://uslayoffradar.com/news/2026-12-05-scale-ai)) | Private SWE-Bench Pro commercial subset: 276 tasks from 18 startup repos ([Scale, 19 Sep 2025, older](https://scale.com/blog/swe-bench-pro)) |
| **Invisible** | $100M at about $2B, Sep 2025 (older) ([SiliconANGLE, snippet](https://siliconangle.com/2025/09/16/ai-data-provider-invisible-raises-100m-2b-valuation/)); a reported Apr 2026 round is uncorroborated | Not disclosed | Sells RL environments and expert data |
| **Handshake AI** | No 2026 priced round found | AI-training gross run-rate "nearly $1B", up from $550M in Jan 2026; net "approaches $300M"; Anthropic and OpenAI are "primary customers" ([Dealroom citing The Information, 14 Apr 2026](https://dealroom.co/news/127345-handshake-s-arr-crosses-1b-as-ai-training-revenue-surges/)) | Licenses company operational data: "$100K to $4M+ payouts", "$250M, Paid out to partners", "All data is scoped, de-identified, and confidential" ([accessed 2026-12-09](https://joinhandshake.com/ai/data-partnerships/license/)) |
| **micro1** | Series B at $4B ([Dealroom, 13 Oct 2026](https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl)); "$1 billion over the next 12 months acquiring and licensing enterprise operational data", financed by Citi and Hercules Capital ([9 Oct 2026](https://www.micro1.ai/blog/micro1-commits-1b-to-enterprise-data-acquisition)) | "$1 billion annual run rate", about 180 staff (Dealroom, as above) | Licenses "qualifying trajectories for $1–2M annually, with your approval"; sells "exclusively to labs and enterprises based in the U.S. and allied countries" ([accessed 2026-12-09](https://www.micro1.ai/data-partnerships)) |
| Others | Proximal: $15M seed at $300M, led by General Catalyst ([Dealroom, Sep–Oct 2026, snippet](https://dealroom.co/news/157682-proximal-exits-stealth-with-15m-seed-as-revenue-tops-200m/)). AfterQuery: valued at $3.2B ([TechCrunch, 1 Sep 2026](https://techcrunch.com/2026/09/01/afterquery-reportedly-becomes-y-combinators-fastest-ever-unicorn-now-valued-at-3-2b/)). Applied Compute: $350M at $3.25B ([2 Nov 2026](https://www.appliedcompute.com/company/100m-run-rate-fundraise)). Idler: $9M seed, reported, not confirmed ([RL List, 5 Oct 2026](https://www.rl-list.com/vendors/idler)). HUD: $16M Series A ([RL List, 5 Oct 2026](https://www.rl-list.com/vendors/hud)) | Proximal ">$200M" annualized (quarter-to-date ×4); AfterQuery $100M in April; Applied Compute $100M; Snorkel ARR above $375M ([RL List](https://www.rl-list.com/rl-environments-for-coding)) | Idler builds "Reinforcement learning environments built from real production work": SWE tasks of 100+ steps with frontier pass rates below 50% (RL List, as above). HUD runs DataVendor, a marketplace between environment builders and labs |

**What changed in 2026 (fact).**
- **Data vendors now buy company data, not only hire experts.** Mercor, Handshake, micro1, Turing, Patronus and others run buying programmes. A register counted 43 programmes from 32 companies and 187 vendors on 4 Nov 2026 ([Frontier Desk, accessed 2026-12-09](https://www.frontierdesk.ai/outlook/company-data-market-2027)).
- **Acquisitions and talent deals:** Mechanize (Google talent deal) and Deeptune (bought by Mercor). See the sources above.
- **Demand is shifting, not only growing.**
  - Scale cut part of its frontier data team in December.
  - Epoch reports "substantially more in-housing" by labs, to avoid vendor margins and keep training priorities confidential ([12 Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs)).

**Reading (Inference).** Capital and revenue are concentrated in companies that sit next to whoever owns the data or the labour: expert networks, company-data buyers and trace refiners. Several of them make failures a product: SF Data, Halluminate, and Turing in its data design. None is an independent auditor. The wedge would be entering a market where the best-funded buyers already source failures from the parties that own them.

## 3. What labs and data buyers pay

| Item | Price or size | Source (date) | Note |
|---|---|---|---|
| RL task with grader | $200–$2,000; $20K "rare but possible" | [Epoch, 12 Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs) | 18 interviewees |
| Coding task, made to order | Median $5,000 (3 figures) | [aidata.broker, 5 Dec 2026](https://aidata.broker/rates) | Thin sample |
| Any task, made to order | Median $2,000; middle half $707–$5,000 (9 figures) | Same | |
| Coding task, paid to its maker | Median $130; middle half $99–$730 (7 figures) | Same | What vendors pay contributors |
| RL environment, made to order | Median $35.4K; middle half $20K–$50K (5 figures) | Same | |
| Website replica / Slack-grade replica | About $20K / about $300K | Epoch (as above) | |
| Contract size | "often six to seven figures per quarter"; a neolab researcher cited $300K–$500K | Epoch (as above) | |
| Exclusivity premium | About 4–5× non-exclusive | Epoch (as above) | Two founders' estimates |
| Lab pilot | "a few million dollars" before a larger engagement; "If you make them too hard, they become evals" | [G2i founder via Complete AI Training, 28 Nov 2026](https://completeaitraining.com/news/frontier-labs-pay-a-premium-to-keep-training-data-exclusive/) | Talk at AI Engineer CODE |
| Evaluation contracts | Eval tasks $251K–$3.05M; cyber evals $612K–$6.67M (2 figures each) | [aidata.broker, 5 Dec 2026](https://aidata.broker/rates) | The only eval prices we found |
| Agent trajectories, licence | "$1–2M annually, with your approval" | [micro1, accessed 2026-12-09](https://www.micro1.ai/data-partnerships) | Per company. All trajectories, not failures |
| Agent trajectories, off the shelf | Median $125 per dataset (4 figures) | [aidata.broker, 5 Dec 2026](https://aidata.broker/rates) | Asking prices |
| Individual coding-agent sessions | Contributor gets 70% of receipts for raw traces, 20% for tasks; "up to $660 across 42 traces" as an illustration; US residents only | [Sell Traces, accessed 2026-12-09](https://selltraces.com/) | "Estimates aren't payouts" |
| Codebase | Turing: $10K–$100K+ per repo (≥50,000 lines, human-written PRs, "No LLM-written code"); one closed startup got about $25,000 | [aitrainer.work, 11 Oct 2026](https://aitrainer.work/enterprise/turing-project-lazarus); [MIT Technology Review, 13 Oct 2026](https://www.technologyreview.com/2026/10/13/1145755/ai-labs-buying-data-from-dead-startups-to-train-models/) | |
| Codebase, by volume | Pangea.ai: about $100 per million source tokens and $40 per million git-history tokens | [Origin, 21 Oct 2026](https://origindatapartners.com/guides/sell-source-code-ai-training) | Self-reported totals |
| Codebase, market medians | Offered to holders: median $2,121. Actual sales: median $1,000, middle half $771–$63K (3 figures) | [aidata.broker, 5 Dec 2026](https://aidata.broker/rates) | |
| Company-data programmes | Handshake $100K–$4M+; micro1 $100K–$3M+; median published floor $100K, ceiling $1M; one seller-confirmed payment among 24 programmes taking company records | [Handshake](https://joinhandshake.com/ai/data-partnerships/license/); [micro1](https://www.micro1.ai/data-partnerships); [Frontier Desk](https://www.frontierdesk.ai/outlook/company-data-market-2027) (all accessed 2026-12-09) | Ceilings, not prices paid |
| Referral fees | micro1: $50,000 or 7.5% of deal value above $700,000. Patronus: 15% of the licence fee | [Frontier Desk, read 4 Nov 2026](https://www.frontierdesk.ai/outlook/company-data-market-2027); [Patronus, accessed 2026-12-09](https://data.patronus.ai/) | A way to earn from data without holding it |
| Lab budgets | Anthropic "discussed spending more than $1 billion" over a year (older; [TechCrunch citing The Information, Sep 2025](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)); Wing estimates "tens of millions annually" ([Jan 2026, snippet](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030)) | | The two estimates differ by one to two orders of magnitude |
| Public bounties (older) | UK AISI: £3,000–£15,000 per successful evaluation task ([Nov 2024, snippet](https://www.aisi.gov.uk/blog/evals-bounty)) | | Programme from 2024 |
| **Verified failure data** | **No published price found** | [aidata.broker, 5 Dec 2026](https://aidata.broker/data/datasets-environments); [DataVendor, 14 Nov 2026](https://datavendor.ai/blog/which-ai-labs-buy-company-data) | DataVendor: no programme is described as buying traces or failure data |
| Our role-played buyer (internal) | $150–250 per accepted task; first order ≤$25K; at most 1.5× for a 90-day first look; tasks and runs stay in the buyer's sandbox | `research/ideation/round1/audits/lab_data__buyer.md` (read 2026-12-09) | A simulated buyer, not a real offer |

**What labs say they want (fact).**
- **Soundness first.** One researcher told Epoch: "Soundness matters most: high reward must mean the task was actually solved, not hacked."
- **A usable pass-rate window.** Tasks should pass at least about 2–3% of the time, or at least once in 64–128 rollouts. Tasks near 70% may be retired. Realism matters.
- **Less outsourcing.** Labs are doing "substantially more in-housing", and neolabs like Cursor can use their own user data. All from [Epoch, 12 Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs).
- **Valid private evaluations are scarce.**
  - OpenAI found that "at least 59.4% of the audited problems have flawed test cases that reject functionally correct submissions" in SWE-bench Verified, which "is increasingly contaminated" ([23 Feb 2026](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)).
  - Later it estimated "~30% of SWE-bench Pro tasks are broken", retracted its recommendation of that benchmark, and called for "new benchmarks built by experienced software developers" ([8 Jul 2026](https://openai.com/index/separating-signal-from-noise-coding-evaluations/)).
  - In METR's study, maintainers merged about 24 percentage points fewer of 296 test-passing AI PRs than the SWE-bench grader scored as passing ([10 Mar 2026, snippet](https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/)).
- **Buyers screen out AI-written and public code.**
  - Turing requires "No LLM-written code" (aitrainer.work, as above).
  - Patronus refuses "AI-written code presented as written by people" (AI-assisted work is accepted if disclosed). Its other strict no's include code that was ever public and task sets or RL environments built for sale ([accessed 2026-12-09](https://data.patronus.ai/)).

**Reading (Inference).** Labs pay well for one thing this wedge could make: hard, valid, uncontaminated coding tasks with sound verifiers. They pay most for exclusivity. The strongest demand signal is the scarcity of valid private evaluations, more than demand for training data. Two buyer screens work directly against audit output: no LLM-written code, and no tasks built for sale.

## 4. Who already turns production traces or real work into coding environments

| Who | Type | What they do | Coding? | Source (date) |
|---|---|---|---|---|
| **SF Data** | Trace refiner | Buys production traces and turns them into RL environments; selects "sessions that contain something worth learning"; builds verifiers that resist gaming; revenue share with source companies | Yes, starts there | [1 Oct 2026](https://www.sfdata.com/); [job posts, Oct–Dec 2026](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true) |
| **AuraOne** | Trace licensing | Licenses scored agent traces. Its failure categories are "Unsupported claims", "Premature completion", "Test tampering" and "Unreported failures". Its check: a model from a different company attempts each task blind, without "the answer or the hidden tests". "Depth and proof decide value"; "A short, verified trace can be worth more than a long conversation nobody checked"; "We do not publish a rate" | Targets coding tools among others | [accessed 2026-12-09](https://auraone.ai/data-partnerships/agent-traces) |
| **micro1** | Company-data buyer | Trajectory licences; de-identified company data turned into RL environments | Software listed | [page](https://www.micro1.ai/data-partnerships); [9 Oct 2026](https://www.micro1.ai/blog/micro1-commits-1b-to-enterprise-data-acquisition) |
| **Turing** | Company-data buyer | Project Lazarus; benchmarks and RL environments with verifiers built from company data | Yes | [11 Nov 2026](https://www.turing.com/blog/company-data-ai-benchmarks) |
| **Handshake AI** | Company-data buyer | Licenses de-identified operational data | Not specific | [accessed 2026-12-09](https://joinhandshake.com/ai/data-partnerships/license/) |
| **Idler** | Environment builder | Environments "built from real production work" with partner businesses | Yes (SWE, terminal) | [RL List, 5 Oct 2026](https://www.rl-list.com/vendors/idler) |
| **Halluminate** | Environment builder | Failure modes from its benchmarks turned into RL environments | No (finance) | [Fortune, 1 Oct 2026](https://fortune.com/2026/10/01/halluminate-raises-30-million-series-a-oakhc-ft/) |
| **Real-SWE** (Specific Labs, YC F25) | Private evaluation | "acquired and licensed operational data and codebases from real companies"; "tasks stay private". Labs can have models evaluated or buy the full task set for training. The top agent fails more than 60% of the time; the set has 10 tasks (snippet) | Yes | [YC launch, ~Sep 2026](https://www.ycombinator.com/launches/TpS-real-swe-a-coding-benchmark-built-from-private-company-codebases); [The New Stack, headline](https://thenewstack.io/real-swe-coding-benchmark/) |
| **Magma** (YC S26, one founder) | Trace broker | "Monetize your agent's traces"; read-only encrypted access; anonymizes; converts traces into training environments; paid each time data is licensed | Not mentioned | [accessed 2026-12-09](https://www.ycombinator.com/companies/magma) |
| **Sell Traces** | Individual marketplace | Scrubs and licenses Claude Code, Codex, Cursor, Gemini CLI and OpenCode sessions | Yes | [accessed 2026-12-09](https://selltraces.com/) |
| **Baseten Environment Network** | Channel | "highly vetted RL environment companies" (12 per Frontier Desk) "take their real-world data, and build the specific environments the customer needs" | Not mentioned | [23 Oct 2026](https://www.baseten.co/blog/introducing-the-baseten-environment-network/) |
| **Cursor** | Agent vendor, in house | Real-time RL on production signals; ships "as often as every five hours"; A/B: edits persisting +2.28%, dissatisfied follow-ups −3.13% | Yes | [26 Mar 2026](https://cursor.com/blog/real-time-rl-for-composer) |
| **GitHub** | Agent vendor, in house | Trains on Copilot Free, Pro and Pro+ interaction data, including accepted or edited suggestions and thumbs feedback; Business and Enterprise excluded; may share with affiliates including Microsoft, not with third-party model providers | Yes | [25 Mar 2026](https://github.blog/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/) |
| **Anthropic** | Lab, in house | No training on commercial Claude Code data unless the customer opts in, e.g. through the Development Partner Program; `/feedback` transcripts kept 5 years | Yes | [docs, accessed 2026-12-09](https://code.claude.com/docs/en/data-usage) |
| **OpenAI** | Lab, in house | De-identified Codex production logs used to measure eval-versus-production gaps of 10.2–37.4pp. Earlier work: production evaluations on de-identified traffic ([18 Dec 2025, older, snippet](https://openai.com/safety-alignment/prod-evals/)) | Yes | [3 Nov 2026](https://openai.com/safety-alignment/eval-production-behavior-gap/) |
| **ServiceNow Touchstone** | Enterprise, in house | Mines tasks from merged PRs in a 6-million-line Java codebase and grades with the original engineers' tests | Yes | [2026, snippet](https://www.servicenow.com/community/developer-blog/benchmarking-coding-agents-on-the-now-platform-codebase/ba-p/3617861) |
| **Snowflake SnowPR** | Enterprise, in house | 65 tasks on a 43-million-line monorepo | Yes | [2026, snippet](https://www.snowflake.com/en/blog/engineering/Benchmarking-coding-agents/) |
| **DoorDash DashBench** | Enterprise, in house | "human acceptance is a useful signal but not ground truth"; 105 adjudicated cases drawn from about 1,000 PRs; production AI reviewer at 53.6% weighted recall, $3.91 per PR | Yes (review) | [ZenML LLMOps database, 2026](https://www.zenml.io/llmops-database/building-trust-in-ai-code-review-through-comprehensive-benchmarking) |
| **Bugcrowd** | Security platform | Sells RL environments to LLM providers, "derived exclusively from open-source software"; "no customer data or security researchers are used at any stage" | Yes (security) | [21 May 2026](https://www.bugcrowd.com/press-release/bugcrowd-launches-reinforcement-learning-environments-to-help-ai-models-learn-real-world-security-skills/) |
| **SWE-rebench V2** | Free | 32,079 tasks plus 120,000+ more, 20 languages, prebuilt images, CC BY 4.0, for "constructing RL training environments at scale" | Yes | [arXiv 2602.23866, 27 Feb 2026 (v2 1 Jun 2026)](https://arxiv.org/abs/2602.23866) |
| **Repo2RLEnv** (Hugging Face) | Free | "turns repositories, pull requests, agent trajectories and task seeds into Harbor tasks"; Apache-2.0 and MIT | Yes | [accessed 2026-12-09](https://github.com/huggingface/Repo2RLEnv) |
| **Hugging Face agent traces** | Free | Native viewer for Claude Code, Codex, Pi, Hermes Agent and Factory Droid sessions. Warns traces can contain "secrets, private code, and personal data". The open Trace Commons dataset (CC BY 4.0) has under 1K sessions (snippet) | Yes | [docs, accessed 2026-12-09](https://huggingface.co/docs/hub/en/agent-traces); [Trace Commons](https://huggingface.co/datasets/trace-commons/agent-traces) |
| **Other free data** | Free | 143,209 trajectories from 125 configurations ([arXiv 2611.17440, 12 Nov 2026](https://arxiv.org/abs/2611.17440)); 932,791 agent PRs in AIDev ([arXiv 2602.09185, Feb 2026, snippet](https://arxiv.org/abs/2602.09185)); 50k synthetic SWE-smith tasks ([arXiv 2504.21798, 2025, older](https://arxiv.org/abs/2504.21798)) | Yes | as linked |

**Closest matches to the wedge's dataset (fact, then Inference).**
- SF Data and AuraOne describe almost the same asset: failures from production, verified, rebuilt into tasks.
- AuraOne's failure categories match the say-do gap categories one for one: unsupported claims, premature completion, test tampering, unreported failures.
- Turing has published that agents assert success about as often when they fail (84.3%) as when they pass (80.6%), and uses this in its data design.
- **Inference.** The concept is not novel. The only distinctive ingredient the wedge would add is *independent verification of changes that passed AI approval*. That is a narrow slice, not a category.

## 5. Would audit labels be a sellable asset? (by form)

**This section is Inference throughout. The evidence cited in it is sourced in §2–§4 and §6.**

| Form | For a sale | Against a sale | Verdict |
|---|---|---|---|
| **A. RL tasks from verified failures** | Labs pay $200–$2,000 per sound task and 4–5× for exclusivity (Epoch). A reproduction test is a ready-made verifier, the expensive part of a task | The customer owns the code and must consent. Buyers who pay customers directly for whole codebases (Turing, micro1, Handshake) are richer alternatives for that customer. Volume is tiny (§8). Many failures are spec or environment problems: 46% of greenfails sit on tasks ≤10% of runs pass, and SF Data warns a failure "may reveal a broken environment". Every audited change is AI-written: Turing's screen rejects LLM-written code outright, and Patronus refuses task sets built for sale. Our role-played buyer priced tasks at $150–250 | Weak. A side channel at best |
| **B. Sealed evaluation (only scores leave)** | Valid private coding evaluations are scarce: OpenAI dropped two public benchmarks. Real-SWE and Scale keep private sets. Eval contracts reach $251K–$3.05M (2 data points). No customer code leaves the sandbox. AI-review vendors lack verified escapes past AI approval | Customer consent is still needed to run outside agents on customer code. Results from a few repos are small-n and local (E2/E4). Selling to the vendors being certified is a conflict. Training sales of the same tasks would contaminate it | The only plausible form. Test it with consent and scores-only delivery |
| **C. Failure trajectories** | Builders of reward models, judges and AI reviewers want hard negatives. micro1 pays $1–2M a year per company for trajectories | Provider terms restrict using outputs to build competing models. In our corpus, 69% of greenfails are Anthropic, OpenAI or Cursor outputs. Labs generate on-policy failures themselves. Outcome labels add only +1.4pp over label-free agreement (CI −2.5 to +4.9) | Weak, and legally the riskiest |
| **D. Aggregate statistics and taxonomy** | The auditor owns aggregates. They support credibility, sales and standards work. Buyers of audits and insurers need base rates | No price found. Value comes through the audit business, not as separate revenue | Keep, but as marketing and audit infrastructure, not a revenue line |

## 6. What blocks a sale

| Blocker | Evidence (dated) | Severity for an independent auditor (Inference) |
|---|---|---|
| **Processor, not owner** | An observability or evaluation platform cannot license its customers' traces: the guide answers "No" ([Origin, 14 Nov 2026](https://origindatapartners.com/guides/license-ai-agent-traces)). "A company that holds data does not necessarily have the right to sell it" ([Frankfurt Kurnit, 1 Oct 2026](https://fkks.com/?passle-post=102o455)) | High. Contract default is no |
| **Enterprise defaults exclude training** | Anthropic does not train on commercial Claude Code data without opt-in ([docs, accessed 2026-12-09](https://code.claude.com/docs/en/data-usage)). GitHub excludes Copilot Business and Enterprise ([25 Mar 2026](https://github.blog/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/)) | High. Audit buyers are business customers who expect the same |
| **Auditor-style confidentiality** | Disclosing client information needs the client's specific consent. A sale for AI training does not remove that. "Redaction does not, by itself, turn confidential client information into nonconfidential information" ([Journal of Accountancy, 2 Nov 2026](https://www.journalofaccountancy.com/issues/2026/nov/asked-to-sell-firm-data-for-ai-training-be-very-cautious/)). Workpapers are "the member's property", yet client confidentiality still applies ([Origin, 12–14 Nov 2026](https://origindatapartners.com/guides/license-audit-workpapers-ai)) | High if the service sells "audit-ready evidence". Buyers will hold it to auditor norms (Inference) |
| **Security exposure and supply-side backlash** | HackerOne's researchers objected to their reports possibly training its agents ("You are not inputs to our models", CEO, [The Register, 18 Feb 2026](https://www.theregister.com/2026/02/18/hackerone_ai_policy/)). Bugcrowd built its environments from open source only ([21 May 2026](https://www.bugcrowd.com/press-release/bugcrowd-launches-reinforcement-learning-environments-to-help-ai-models-learn-real-world-security-skills/)) | High. A verified escape is a defect report on live production code (Inference) |
| **Privacy and secrets** | Under GDPR, pseudonymised data is still personal data ([Origin, 14 Nov 2026](https://origindatapartners.com/guides/license-ai-agent-traces)). Old commits hold keys and customer data; GitHub says "automatic redaction is not guaranteed" ([Origin, 21 Oct 2026](https://origindatapartners.com/guides/sell-source-code-ai-training)). SF Data is hiring to "Build PII and secret detection into our pipelines" ([Dec 2026](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)) | Medium. Solvable at cost |
| **Code licences** | Copyleft, commercial SDK terms and contractor IP limit what can be passed on ([Origin, 21 Oct 2026](https://origindatapartners.com/guides/sell-source-code-ai-training)) | Medium |
| **Model provider terms** | OpenAI Services Agreement 3.3(e), Anthropic Commercial Terms D.4 and the Gemini API terms restrict using outputs to build competing models ([Origin, 14 Nov 2026](https://origindatapartners.com/guides/license-ai-agent-traces)). Anthropic reported "over 16 million exchanges" through about 24,000 fraudulent accounts. MiniMax alone made over 13 million, focused on agentic coding ([23 Feb 2026, snippet](https://www.anthropic.com/news/detecting-and-preventing-distillation-attacks)) | High for trajectories (form C). Lower for tasks that drop the agent's output (form A) |
| **Irreversibility** | "Once data is used to train a model, it cannot practically be pulled back out" ([Frankfurt Kurnit, 1 Oct 2026](https://fkks.com/?passle-post=102o455)). Only 2 of 16 organisations publish a deletion clause ([Frontier Desk, accessed 2026-12-09](https://www.frontierdesk.ai/outlook/company-data-market-2027)) | High. Customers cannot revoke consent later |
| **Buyer screens** | Turing: "No LLM-written code", human-written PRs ([aitrainer.work, 11 Oct 2026](https://aitrainer.work/enterprise/turing-project-lazarus)). Patronus refuses AI-written code presented as human-written, code that was ever public, and task sets or RL environments built for sale ([accessed 2026-12-09](https://data.patronus.ai/)) | Medium. Excludes some buyers outright |
| **Contamination** | SWE-bench Verified "is increasingly contaminated" ([OpenAI, 23 Feb 2026](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/)). Real-SWE: "tasks stay private". Scale keeps its commercial subset private because "We use code that models haven't been trained on" ([19 Sep 2025, older](https://scale.com/blog/swe-bench-pro)) | High. A task sold for training can no longer be a sealed eval |
| **Solvability** | Labs want pass rates above about 2–3% ([Epoch](https://epoch.ai/gradient-updates/state-of-rl-envs)). Greenfail density correlates −0.89 (Spearman) with resolve rate, and 22.4% of greenfails sit on 20 never-solved tasks (round-1 audits). Hidden tests fail in 51.6% of green runs with no interface section vs 28.5% with a substantive spec (RESULTS.md D1) | High. Many verified failures are ill-posed tasks |
| **Locality** | A deployment's own record predicts its PR outcomes at AUC 0.72–0.77; the product's record in other repos at 0.50–0.54 (RESULTS.md E2). The gap is mostly the environment (E4: 332k PRs, 28k deployments, 22k repos, 16k owners) | Medium. Labels encode one organisation's acceptance norms (Inference) |
| **Low yield by design** | A live fast lane runs near its 2.5% target. In replay, the first candidate lane's window had "0 failures in 33 audits" (RESULTS.md E6) | High for volume. See §8 |
| **Unproven training value** | MIT Technology Review reports that no company has published tests comparing training on real company data with alternatives ([13 Oct 2026](https://www.technologyreview.com/2026/10/13/1145755/ai-labs-buying-data-from-dead-startups-to-train-models/)). Our outcome labels add +1.4pp (n.s.) over label-free agreement (round-1 audits) | High |
| **Independence and neutrality** | After Meta's large investment in Scale, Google planned to cut ties and Microsoft was reported to be pulling back ([TechCrunch, 14 Jun 2025, older](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)) | High. An auditor that sells training data to the labs it certifies becomes their supplier. A buyer of its data could score better on its own audits (Inference) |

## 7. Adversarial read: already served, unwanted, or both?

**Already served (fact).**
- Trace refiners and company-data buyers source production work directly from its owners and pay them: SF Data, micro1, Handshake, Turing, Mercor, Magma, AuraOne and Sell Traces (§2, §4).
- Agent vendors harvest their own production signal: Cursor, GitHub, Anthropic (opt-in) and OpenAI.
- Enterprises build private benchmarks from merged PRs: ServiceNow, Snowflake and DoorDash.
- Private coding evaluations already exist: Real-SWE and Scale's commercial subset.
- Free task pools exceed 150,000 tasks: SWE-rebench V2 alone (§4).

**Signals of weak or falling demand (fact).**
- Labs are "in-housing" ([Epoch, 12 Jan 2026](https://epoch.ai/gradient-updates/state-of-rl-envs)).
- Scale cut part of its frontier data team "to better serve the evolving needs" of customers ([5 Dec 2026](https://uslayoffradar.com/news/2026-12-05-scale-ai)).
- Lab spend estimates differ by one to two orders of magnitude: "more than $1 billion" discussed (older) vs "tens of millions annually" (§3).
- Only one seller-confirmed payment exists among 24 company-record programmes ([Frontier Desk](https://www.frontierdesk.ai/outlook/company-data-market-2027)).
- No failure-data price exists anywhere we looked (§3).
- Data owners are told training beats selling: "Sell them and you get paid once. Train on them and you get a model nobody else has" ([Arize, Dec 2026](https://arize.com/blog/post-training-on-your-own-traces/)).

**Evidence that cuts the other way (fact).**
- Halluminate sells failure modes turned into environments to four of the top five closed US labs and claims a mid-eight-figure run-rate ([1 Oct 2026](https://fortune.com/2026/10/01/halluminate-raises-30-million-series-a-oakhc-ft/)).
- SF Data's revenue claims, if true, show labs paying heavily for production-derived tasks.
- OpenAI is publicly asking for new benchmarks built by experienced developers ([8 Jul 2026](https://openai.com/index/separating-signal-from-noise-coding-evaluations/)).
- METR's 24-point merge gap shows that human-quality failure judgments carry information that test grading misses.
- G2i's remark "If you make them too hard, they become evals" suggests verified hard failures have a natural home as evaluation material.

**Reading (Inference).**
- Demand for production-derived failures is real and growing.
- It is being met by parties with ownership, volume or both.
- An independent auditor has neither, and it carries confidentiality duties the others do not.
- "Unwanted" is too strong. "Served, and badly placed for this seller" is accurate.

## 8. Sizing the data line (Inference)

All parameters are our assumptions unless a source is named. Revenue per task covers all buyers of a non-exclusive task.

| Parameter | Low | Central | High | Basis |
|---|---|---|---|---|
| Paying audit customers | 30 | 30 | 30 | Assumption (year 2–3) |
| Deep audits per customer per year | 500 | 1,500 | 4,000 | Assumption. E6 audits 10% of fast-lane PRs |
| Share of audits that find a verified failure | 2.5% | 5% | 10% | E6 lane target 2.5%; E6 test-period base rate 4.8%; E5: 9.9% of PRs with feedback |
| Verified failures per year | 375 | 2,250 | 12,000 | Product of the above |
| Customer consents to licensing | 10% | 25% | 40% | Assumption. HackerOne, Bugcrowd and AICPA norms point low |
| Usable as a task (solvable, well posed, passes screens) | 30% | 50% | 50% | K1 and D1 (§6); Epoch's pass-rate window |
| Licensable tasks per year | ~11 | ~280 | 2,400 | Product |
| Revenue per task | $200 | $1,000 | $2,000 | Epoch's range; our role-played buyer offered $150–250 |
| **Data revenue per year** | **~$2K** | **~$0.28M** | **~$4.8M** | Product |

- **Exclusive sale.** At Epoch's 4–5× premium the high case would reach about $19–24M a year, but only by selling to one lab. That is the sharpest independence conflict, and our role-played buyer offered at most 1.5×.
- **Comparisons.**
  - micro1 offers one company $1–2M a year for its trajectories.
  - Halluminate claims mid-eight figures with nine people.
  - SF Data claims $100M+ with fewer than ten.
- **Conclusion.** The central case is below a single company's trajectory licence. The high case needs every assumption to break favourably at once.

## 9. What would change this conclusion

Tests to run with the first customers and buyers (Inference). Each has a threshold.
1. **Consent.** At least 3 of the first 10 audit customers sign a data-rights addendum, without a price concession, letting de-identified failure tasks be licensed. Kill the data line if fewer than 2 sign, or if procurement flags resale as a blocker.
2. **Price.** A lab or AI-review vendor pays at least $1,000 per verified-failure task in a paid, non-exclusive pilot, after a K1-style screen removes unknowable and never-solved tasks.
3. **Value.** A blind comparison shows audit-derived tasks improve a model more than equal-cost free tasks (SWE-rebench V2, SWE-smith). Nobody has published such a test for real company data ([MIT Technology Review, 13 Oct 2026](https://www.technologyreview.com/2026/10/13/1145755/ai-labs-buying-data-from-dead-startups-to-train-models/)).
4. **Channel.** A trace refiner (SF Data, micro1, Turing, AuraOne) offers a referral fee or a purchase for audit-derived sets, and customers accept it.
5. **Sealed evaluation.** At least one buyer pays for scores-only results on consented private tasks. Our seed audit proposed $20K a quarter (`lab_data__seed.md`). The buyer should not be a vendor whose agents the service certifies for that customer.

## 10. Implications for the wedge (Inference)

- **The defensible data asset is not a training set.** It has three parts:
  - the labelled audit history, which calibrates sampling and escape-rate bounds for each customer;
  - cross-customer aggregate escape statistics, which the auditor owns;
  - the method itself.
- **Make the default "processor only, no training, no resale".** HackerOne's pledge is the model, and trust is what the service sells. Any data programme should be separate, opt-in and, ideally, a referral: the customer contracts directly with a refiner, and the auditor never holds the licence. The referral fees exist (micro1, Patronus).
- **Do not sell training data to vendors whose agents the service certifies.** If evaluation is ever sold to vendors, sell scores only, with published methods and rotating private tasks.
- **Pitch.** Present the verified-failure corpus as evidence that the audit works, not as a second business. All five round-1 audits passed on (declined) the lab-data idea. This search adds market evidence for the same conclusion.

## Sources

Internal (read 2026-12-09): `research/RESULTS.md` (D1, E2, E4, E5, E6); `research/ideation/round1/audits/lab_data__buyer.md`, `lab_data__dd.md`, `lab_data__gp.md`, `lab_data__incumbent.md`, `lab_data__seed.md`; `research/landscape/07-sf-data-and-trace-learning.md`; `research/landscape/15-agent-gating-automerge.md`.

1. San Francisco Data (Guo, Siddiqi), "Production traces and the future of data", 2026-10-01. https://www.sfdata.com/
2. San Francisco Data job board (Ashby posting API), seven posts dated 2026-10-25 to 2026-12-05, accessed 2026-12-09. https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true
3. ARR Club, "San Francisco Data hit $60M ARR in 3 months", 2026-10-09/10. https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months
4. Arize, "Post-training on your own traces", December 2026. https://arize.com/blog/post-training-on-your-own-traces/
5. Data Licensors, "SF Data: company data prices, terms and alternatives", checked 2026-11-14. https://datalicensors.com/buyers/sf-data
6. Epoch AI (Denain, Barber), "An FAQ on reinforcement learning environments", 2026-01-12. https://epoch.ai/gradient-updates/state-of-rl-envs
7. aidata.broker, "AI training data market rates", computed 2026-12-05. https://aidata.broker/rates
8. aidata.broker, "Sell datasets and training environments to AI labs", reviewed 2026-12-05. https://aidata.broker/data/datasets-environments
9. micro1, "Data partnerships", undated (© 2026), accessed 2026-12-09. https://www.micro1.ai/data-partnerships
10. micro1, "micro1 commits $1B to enterprise data acquisition", 2026-10-09. https://www.micro1.ai/blog/micro1-commits-1b-to-enterprise-data-acquisition
11. Dealroom, "micro1 passes a $1B run rate with about 180 staff", 2026-10-13. https://dealroom.co/news/161913-micro1-passes-a-1b-run-rate-with-about-180-staff-three-years-after-nearl
12. Handshake AI, "License your data", accessed 2026-12-09. https://joinhandshake.com/ai/data-partnerships/license/
13. Dealroom, "Handshake's ARR crosses $1B as AI training revenue surges" (citing The Information), 2026-04-14. https://dealroom.co/news/127345-handshake-s-arr-crosses-1b-as-ai-training-revenue-surges/
14. Frontier Desk, "The company-data and RL-environment landscape to 2028", register dated 2026-11-04, accessed 2026-12-09. https://www.frontierdesk.ai/outlook/company-data-market-2027
15. MIT Technology Review, "AI labs are buying data from dead startups to train their models", 2026-10-13. https://www.technologyreview.com/2026/10/13/1145755/ai-labs-buying-data-from-dead-startups-to-train-models/
16. aitrainer.work, "Turing Project Lazarus" (independent intermediary; figures as of 2026-10-11; cites Fortune, 2026-09-14). https://aitrainer.work/enterprise/turing-project-lazarus
17. Turing, "Turn real company data into complete AI benchmarks", 2026-11-11. https://www.turing.com/blog/company-data-ai-benchmarks
18. Turing, Terminal-Bench 3 confident-failure analysis, 2026-08-13. https://www.turing.com/blog/terminal-bench-3-confident-failure
19. TechCrunch, "Turing, a key coding provider for OpenAI and other LLM producers, raises $111M at a $2.2B valuation", 2025-03-06 (older). https://techcrunch.com/2025/03/06/turing-a-key-coding-provider-for-openai-and-other-llm-producers-raises-111m-at-a-2-2b-valuation/
20. Patronus AI, data programme page, undated (© 2026), accessed 2026-12-09. https://data.patronus.ai/
21. AuraOne, "Agent traces" data partnerships, undated (© 2026), accessed 2026-12-09. https://auraone.ai/data-partnerships/agent-traces
22. Y Combinator, Magma (S26), accessed 2026-12-09. https://www.ycombinator.com/companies/magma
23. Sell Traces, homepage, undated (© 2026), accessed 2026-12-09. https://selltraces.com/
24. Origin Data Partners, "Agent Traces: Licensing Production AI Agent Runs (2026)", 2026-11-14. https://origindatapartners.com/guides/license-ai-agent-traces
25. Origin Data Partners, "License Audit Workpapers for AI: What Firms Can Share", 2026-11-12 (updated 2026-11-14). https://origindatapartners.com/guides/license-audit-workpapers-ai
26. Origin Data Partners, "Sell Source Code for AI Training: Rights & Buyer Checklist", 2026-10-21 (updated 2026-11-28). https://origindatapartners.com/guides/sell-source-code-ai-training
27. Journal of Accountancy (K. D. Mullins, AICPA Professional Ethics Division), "Asked to sell firm data for AI training? Be very cautious", 2026-11-02. https://www.journalofaccountancy.com/issues/2026/nov/asked-to-sell-firm-data-for-ai-training-be-very-cautious/
28. Frankfurt Kurnit Klein & Selz, "Selling company data for AI training: what to know before you say yes", 2026-10-01. https://fkks.com/?passle-post=102o455
29. Anthropic, "Detecting and preventing distillation attacks", 2026-02-23 (snippet). https://www.anthropic.com/news/detecting-and-preventing-distillation-attacks
30. Anthropic, Claude Code "Data usage" documentation, accessed 2026-12-09. https://code.claude.com/docs/en/data-usage
31. GitHub, "Updates to GitHub Copilot interaction data usage policy", 2026-03-25. https://github.blog/news-insights/company-news/updates-to-github-copilot-interaction-data-usage-policy/
32. Cursor, "Improving Composer through real-time RL", 2026-03-26. https://cursor.com/blog/real-time-rl-for-composer
33. OpenAI, "Eval-production behavior gap", 2026-11-03. https://openai.com/safety-alignment/eval-production-behavior-gap/
34. OpenAI, "Sidestepping evaluation awareness and anticipating misalignment with production evaluations", 2025-12-18 (older; snippet). https://openai.com/safety-alignment/prod-evals/
35. OpenAI, "Why we no longer evaluate SWE-bench Verified", 2026-02-23. https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/
36. OpenAI, "Separating signal from noise in coding evaluations", 2026-07-08. https://openai.com/index/separating-signal-from-noise-coding-evaluations/
37. METR, "Many SWE-bench-passing PRs would not be merged into main", 2026-03-10 (snippet). https://metr.org/notes/2026-03-10-many-swe-bench-passing-prs-would-not-be-merged-into-main/
38. Scale AI, "SWE-Bench Pro: Raising the bar for agentic coding", 2025-09-19 (older). https://scale.com/blog/swe-bench-pro
39. Y Combinator Launches, "Real-SWE: a coding benchmark built from private company codebases", about 2026-09 (page shows "3 months ago" on 2026-12-09). https://www.ycombinator.com/launches/TpS-real-swe-a-coding-benchmark-built-from-private-company-codebases
40. The New Stack, "AI's best coding agent fails 60% of the time — and the data backs it up", undated (headline only), accessed 2026-12-09. https://thenewstack.io/real-swe-coding-benchmark/
41. ServiceNow Developer Blog, "Benchmarking coding agents on the Now Platform codebase", 2026 (HTTP 403; snippet). https://www.servicenow.com/community/developer-blog/benchmarking-coding-agents-on-the-now-platform-codebase/ba-p/3617861
42. Snowflake Engineering Blog, "SnowPR: Benchmarking coding agents on Snowflake's 43-million-line monorepo", 2026 (HTTP 403; snippet). https://www.snowflake.com/en/blog/engineering/Benchmarking-coding-agents/
43. ZenML LLMOps Database, DoorDash, "Building trust in AI code review through comprehensive benchmarking", 2026. https://www.zenml.io/llmops-database/building-trust-in-ai-code-review-through-comprehensive-benchmarking
44. Badertdinov et al., "SWE-rebench V2: Language-Agnostic SWE Task Collection at Scale", arXiv 2602.23866, 2026-02-27 (v2 2026-06-01). https://arxiv.org/abs/2602.23866
45. Badertdinov and Golubev, "Interpreting Coding Agents Through Their Behavioral Trajectories", arXiv 2611.17440, 2026-11-12. https://arxiv.org/abs/2611.17440
46. "AIDev: Studying AI Coding Agents on GitHub", arXiv 2602.09185, 2026-02 (snippet). https://arxiv.org/abs/2602.09185
47. "SWE-smith: Scaling Data for Software Engineering Agents", arXiv 2504.21798, 2025 (older; snippet). https://arxiv.org/abs/2504.21798
48. Hugging Face, Repo2RLEnv repository, accessed 2026-12-09. https://github.com/huggingface/Repo2RLEnv
49. Hugging Face Hub documentation, "Agent Traces", accessed 2026-12-09. https://huggingface.co/docs/hub/en/agent-traces
50. Trace Commons, "agent-traces" dataset card, accessed 2026-12-09 (snippet). https://huggingface.co/datasets/trace-commons/agent-traces
51. RL List, "RL Environments for Coding Agents: 2026 Vendor List", 2026-10-05. https://www.rl-list.com/rl-environments-for-coding
52. RL List, Idler profile, 2026-10-05. https://www.rl-list.com/vendors/idler
53. RL List, HUD profile, 2026-10-05. https://www.rl-list.com/vendors/hud
54. Bugcrowd, "Bugcrowd launches Reinforcement Learning Environments to help AI models learn real-world security skills", 2026-05-21. https://www.bugcrowd.com/press-release/bugcrowd-launches-reinforcement-learning-environments-to-help-ai-models-learn-real-world-security-skills/
55. The Register, HackerOne AI policy, 2026-02-18. https://www.theregister.com/2026/02/18/hackerone_ai_policy/
56. HackerOne, "Responsible AI at HackerOne: 2026 Update", 2026-04-09. https://hackerone.com/blog/responsible-ai
57. Baseten, "Introducing the Baseten Environment Network", 2026-10-23 (updated 2026-11-02). https://www.baseten.co/blog/introducing-the-baseten-environment-network/
58. Fortune, "Halluminate raises $30 million Series A", 2026-10-01. https://fortune.com/2026/10/01/halluminate-raises-30-million-series-a-oakhc-ft/
59. Prime Intellect, "Series A", 2026-07-08. https://www.primeintellect.ai/blog/series-a
60. SiliconANGLE, Prime Intellect raises $130M at a $1B valuation, 2026-07-08 (snippet). https://siliconangle.com/2026/07/08/prime-intellect-raises-130m-1b-valuation-ai-training-platform/
61. Dealroom, Prime Intellect company profile, accessed 2026-12-09 (snippet). https://dealroom.co/companies/prime-intellect/
62. Unite.AI, "Plato raises $16 million Series A", 2026-10-28 (snippet). https://unite.ai/plato-raises-16-million-series-a-simulated-workplaces-ai-agents
63. Gunderson Dettmer, "Veris AI emerges from stealth with a $8.5M series seed financing", 2025-06 (older; snippet). https://www.gunder.com/en/news-insights/client-news/veris-ai-emerges-from-stealth-with-a-dollar85m-series-seed-financing
64. SiliconANGLE, "AI post-training startup Bespoke Labs raises $40M", 2026-07-06 (snippet). https://siliconangle.com/2026/07/06/ai-post-training-startup-bespoke-labs-raises-40m-funding/
65. Dealroom, "Mercor raises $750M Series D at $20B valuation", 2026-11-10 (snippet). https://dealroom.co/news/171271-mercor-raises-750m-series-d-at-20b-valuation-to-push-into-enterprise-ai
66. SiliconANGLE, "Mercor buys Deeptune to build training environments for AI agents", 2026-07-09. https://siliconangle.com/2026/07/09/mercor-buys-deeptune-build-training-environments-ai-agents/
67. TechCrunch, "How AI labs use Mercor to get the data companies won't share", 2025-10-29 (older). https://techcrunch.com/2025/10/29/how-ai-labs-use-mercor-to-get-the-data-companies-wont-share/
68. Dealroom, "Surge AI passed $1B in revenue without raising venture capital" (chart), accessed 2026-12-09 (snippet). https://dealroom.co/charts/surge-ai-deep-dive?theme=light
69. TechRepublic, "Scale AI lays off hundreds after $14.3B Meta investment", 2025 (older; snippet). https://www.techrepublic.com/article/news-scale-ai-layoffs/
70. TechCrunch, "Google reportedly plans to cut ties with Scale AI", 2025-06-14 (older). https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/
71. US Layoff Radar, "Scale AI" (relaying Business Insider, 2026-12-04, and Forbes), 2026-12-05. https://uslayoffradar.com/news/2026-12-05-scale-ai
72. SiliconANGLE, "AI data provider Invisible raises $100M at $2B valuation", 2025-09-16 (older; snippet). https://siliconangle.com/2025/09/16/ai-data-provider-invisible-raises-100m-2b-valuation/
73. Business Chief, "Google completes US$1.5bn deal for AI startup Mechanize", accessed 2026-12-09 (snippet; relays Business Insider, Sep 2026). https://businesschief.com/news/google-completes-us-1-5bn-deal-for-ai-startup-mechanize
74. Kingy AI, "Google brings Mechanize's AI coding talent to DeepMind", accessed 2026-12-09 (snippet). https://kingy.ai/news/google-mechanize-ai-coding-talent-deal/
75. Dealroom, "Proximal exits stealth with $15M seed as revenue tops $200M", Sep–Oct 2026 (snippet). https://dealroom.co/news/157682-proximal-exits-stealth-with-15m-seed-as-revenue-tops-200m/
76. TechCrunch, "AfterQuery reportedly becomes Y Combinator's fastest-ever unicorn, now valued at $3.2B", 2026-09-01. https://techcrunch.com/2026/09/01/afterquery-reportedly-becomes-y-combinators-fastest-ever-unicorn-now-valued-at-3-2b/
77. Applied Compute, "$100M run-rate and fundraise", 2026-11-02. https://www.appliedcompute.com/company/100m-run-rate-fundraise
78. Complete AI Training (J. Erne), "Frontier labs pay a premium to keep training data exclusive, G2i founder says", 2026-11-28. https://completeaitraining.com/news/frontier-labs-pay-a-premium-to-keep-training-data-exclusive/
79. DataVendor, "Which AI labs buy company data? Buyer programs and how to apply", 2026-11-14 (vendor marketing). https://datavendor.ai/blog/which-ai-labs-buy-company-data
80. Wing VC, "RL environments for agentic AI: who will win the training & verification layer by 2030", January 2026 (snippet). https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030
81. TechCrunch, "Silicon Valley bets big on 'environments' to train AI agents" (citing The Information), 2025-09-16 (older; snippet). https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/
82. UK AI Security Institute, "Evals bounty", 2024-11 (older; snippet). https://www.aisi.gov.uk/blog/evals-bounty
