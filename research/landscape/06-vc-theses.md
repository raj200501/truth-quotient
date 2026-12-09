# 06 — What investors say they want (2025 → Dec 9, 2026)

**Scope.** Public investor writing, talks, requests for startups (RFS), annual reports and round announcements on: RL environments, evals and benchmarks, human data, AI safety and security, AI trust/verification/reliability, production traces and continual learning, AI insurance/assurance, and "picks and shovels" for frontier labs. The goal is to pressure-test the **say-do gap** hypothesis for a Truth Quotient (TQ) company against what investors say and what their portfolios already do.

**Method and limits.**
- Live web search was used until the session's shared web-search budget ran out partway through. After that I only fetched primary pages directly (firm blogs, company announcements, report sites). I did not use search-engine workarounds.
- Every quote below has a URL. Items marked **UNVERIFIED** could not be confirmed from a primary or reputable source in this session.
- A few M&A and round facts are cross-referenced from sibling files `02-evals-benchmarks.md` and `04-safety-security-assessors-regulation.md`. They are marked "(per sibling file)" with that file's URL. I did not re-verify them.
- Coverage is thin for firms that publish little: Thrive, Benchmark, Founders Fund, Kleiner Perkins, Redpoint, Work-Bench and Unusual. "No public thesis found" does not mean the firm has no thesis.

---

## 0. Bottom line

1. **The model-level say-do gap is already a funded, branded product.**
   - On Oct 8, 2026, Arena (formerly LMArena) announced a **$200M Series B at a $3.1B valuation, co-led by Lightspeed and Khosla**. a16z, Felicis and others returned.
   - The round is titled "Measuring the AI Frontier for Real-World Alignment." The post asks "can we trust what it did and what it says it did."
   - Its new Alignment Index includes a **Deceptive Completion** signal: "where the model deceives a user by telling them a task is complete when it is not." Arena says it verifies these signals "against an actual agent trace with real human use" ([arena.ai/blog/series-b](https://arena.ai/blog/series-b)).
   - Per sibling file 02, Deceptive Completion averages about 10% of sessions and 48% in code debugging ([arena.ai/blog/ai-alignment-index](https://arena.ai/blog/ai-alignment-index), not re-verified here because the page is JavaScript-rendered).
   - **Consequence:** a pitch of "we measure the say-do gap" will sound to most top AI investors like "Arena already does that."

2. **The 2026 investor consensus is crowded.** Pitching TQ in any of these phrases sounds like a copy:
   - "Own your intelligence": Sequoia, YC W27, LangChain, Mercor.
   - "Traces are the asset": SignalFire, Arize, Braintrust, LangSmith, Trajectory, SF Data, Tunguz.
   - "Evals give way to production monitoring": Lightspeed/Raindrop, Menlo.
   - "Independent scorekeeper / trust layer": a16z/Vals, Felicis/Arena.
   - "Verification is the bottleneck": Wing, Air Street, YC, Felicis.

3. **The gap no funded company fills.** Nobody sells a *third-party, cross-deployment, normed* score computed from a *deployer's own* traces, sold to the parties who *carry the risk*: underwriters, CISOs and procurement, and payment networks. That is the structure of a credit bureau or auto-insurance telematics. Evidence:
   - **AIUC** (Ribbit/NFDG-backed, $55M raised) tests every quarter, reports pass/fail, and uses no production logs ([AIUC-1 methodology](https://www.aiuc-1.com/methodology)). Its December 2026 catastrophe model sets agent-failure likelihoods with AI forecasters and lists grounding in loss data as future work ([AIUC](https://aiuc.com/research/research/cat-model-preview)).
   - **Arena** scores *models* on *Arena's own* traffic.
   - **Raindrop, Braintrust and LangSmith** are paid by the deployer and run single-tenant. The LLM judges they rely on are biased: Arena found "LLM judges prefer their own responses 70% more often than humans do" ([Arena](https://arena.ai/blog/llm-judge-self-preference)).
   - **SF Data** sells traces, not verdicts ([ARR Club](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months)).
   - **Investors have described the gap but not funded it.** Conviction's idea list asks for "Pay-for-Correctness" attestations ([Conviction](https://www.conviction.com/startups.html)). a16z crypto says agents "will need" credit-score-like credentials ([a16z](https://a16z.com/newsletter/big-ideas-2026-part-3/)).

4. **The sharpest anti-theses:**
   - Labs build in-house: a16z's Jennifer Li, and OpenAI's Sherwin Wu, who said he was "short" RL-environment startups ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
   - Neolabs spend about two-thirds of their money on compute ([Wing](https://wing.vc/content/where-56-billion-of-neolab-money-goes)).
   - Evals get absorbed into observability ([Bessemer](https://www.bvp.com/atlas/the-state-of-ai-2025), [Menlo](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/)). Examples: the Humanloop team joined Anthropic, Cleanlab was acquired by Handshake AI, Patronus pivoted to research for labs.
   - Human-built environments are "gameable by construction" (Brian Zhan, Striker, at [ICML](https://icml.cc/virtual/2026/78363)).
   - "Most AI companies should consider exiting in the next 12-18 months" ([Elad Gil](https://blog.eladgil.com/p/random-thoughts-while-gazing-at-the)).

5. **Implication for the wedge.** Stop pitching "we measure the say-do gap." Pitch instead: **"We are the independent bureau that turns agent traces into verified claims, and verified claims into a normed, actuarially meaningful score that risk-bearers buy. We also sell labs the corpus of real-world honesty failures they can't generate themselves."**
   - Most aligned, least conflicted leads: Greylock (Jason Risch), Wing (Chris Zeoli), Conviction (Sarah Guo), Ribbit (AIUC's lead), Amplify (Sarah Catanzaro), Striker (Brian Zhan), SignalFire (Ryan Wexler), General Catalyst (Quentin Clark).
   - Highly aligned but conflicted: a16z (Jennifer Li) and Sequoia (Sonya Huang).
   - Most aligned and most conflicted: Lightspeed and Khosla (Arena), and Felicis (Arena).

---

## 1. The Dec-2026 consensus, in investors' own words

| Theme | Representative quote | Who | Source |
|---|---|---|---|
| Own your intelligence | "The product is the intelligence, and the newest battleground is for the intelligence layer itself." Also: "not your weights, not your product." | Sonya Huang, Sequoia (Own Your Intelligence event, Aug 2026; transcript posted Dec 9, 2026) | [sequoiacap.com](https://sequoiacap.com/podcast/own-your-intelligence-opening-remarks) |
| | "Someone has to turn workflows into evals, expertise into training data, production failures into improvements" | Jon Xu, YC Winter 2027 RFS | [ycombinator.com/rfs](https://www.ycombinator.com/rfs) |
| | "every company will need to own its intelligence" | LangChain Series C ($300M at $3B, led by CapitalG, Nov 13, 2026) | [langchain.com](https://www.langchain.com/blog/series-c) |
| Traces are the asset | "The trajectory itself is a valuable asset, and right now, most teams aren't saving it." | Ryan Wexler, SignalFire (Jul 13, 2026) | [signalfire.com](https://www.signalfire.com/blog/save-ai-agent-traces) |
| | "If traces are the new oil, the margin is in refining it yourself." | Arize (Dec 2026) | [arize.com](https://arize.com/blog/post-training-on-your-own-traces/) |
| | "An agent trace serves as the authoritative record for how an agent behaves" | Braintrust, "The Trace Lake" (Nov 3, 2026) | [braintrust.dev](https://www.braintrust.dev/blog/trace-lake) |
| | "The trace turns the work into data." | Tomasz Tunguz, Theory (Nov 22, 2026) | [tomtunguz.com](https://tomtunguz.com/what-kind-of-factory-will-you-build/) |
| | "a Glencore for production traces" (SF Data's own framing) | SF Data, via ARR Club (Oct 10, 2026) | [arr.club](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months) |
| Evals → production monitoring | "The company predicted that traditional evals would give way to production monitoring." Also: "An agent fails by doing the wrong thing convincingly, at scale, until someone happens to notice." | Bucky Moore and Amber Yang, Lightspeed, on Raindrop (Sep 18, 2026) | [lsvp.com](https://www.lsvp.com/stories/production-monitoring-for-an-increasingly-agentic-world-announcing-raindrops-series-a.md) |
| | "Observability vendors are wedging in via developmental workflows including evals, tracing, and continuous learning" | Menlo, State of GenAI 2025 (Dec 9, 2025) | [menlovc.com](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/) |
| Independent scorekeeper | "Every market eventually needs an independent scorekeeper." Also: "When vendors grade their own homework, buyers need someone they can trust." | a16z on Vals (Aug 13, 2026) | [a16z.com](https://a16z.com/announcement/investing-in-vals/) |
| | "you're going to need somebody that's neutral to be able to sort through all the noise" | Peter Deng, Felicis, on Arena (Oct 28, 2026) | [felicis.com](https://www.felicis.com/blog/arena-anastasios-angelopoulos-peter-deng-series-b-interview) |
| Verification is the bottleneck | "This makes verification—not models—the true bottleneck to automation." Also: "As models improve, verification gets harder, not easier." | Chris Zeoli, Wing (Jan 2026) | [wing.vc](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030) |
| | "Oversight needs to follow what agents actually do." | Air Street, State of AI 2026 | [stateof.ai](https://www.stateof.ai/) |
| | "The hard part is getting high-quality, vertical-specific, verifiable rewards." | Diana Hu, YC W27 RFS | [ycombinator.com/rfs](https://www.ycombinator.com/rfs) |
| | "Universal verifiers are critical for expanding RL to new use cases where correctness is fuzzier." | Astasia Myers, Felicis (Aug 20, 2025) | [felicis.com](https://www.felicis.com/blog/reinforcement-learning) |
| Agent security / control | "How do you really know what the agents are really doing?" (a CISO quoted by a16z) | a16z Growth, "The New Security Agenda" (Oct 28, 2026) | [a16z.com](https://a16z.com/the-new-security-agenda/) |
| | "Static permissions, prompt-level guardrails, and post-hoc logs cannot tell you whether an agent is still doing what it was originally asked to do." | Jason Risch, Greylock (Sep 10, 2026) | [greylock.com](https://greylock.com/blog/rogue-agents-deciphering-agent-intent.md) |
| | "Coding & customer support were the first two product-market fits in AI." Security is the third. | Tunguz, Theory (Oct 26, 2026) | [tomtunguz.com](https://tomtunguz.com/the-third-product-market-fit-in-ai/) |
| Trust infrastructure through insurance and identity | "creates trust infrastructure: standards, audits and insurance" | AIUC ($40M Series A led by Ribbit, Sep 15, 2026) | [aiuc.com](https://aiuc.com/) |
| | "Just as humans need credit scores to get loans, agents will need cryptographically signed credentials to transact" | Sean Neville, a16z crypto Big Ideas 2026 | [a16z.com](https://a16z.com/newsletter/big-ideas-2026-part-3/) |

---

## 2. Theses by category

### 2.1 RL environments and "picks and shovels" for frontier labs

**a16z: environments are the next stack layer.**
- Martin Casado and Marco Mascorro on Deeptune (Series A, Mar 19, 2026): "Reinforcement learning (RL) environments are already becoming the next critical layer of the AI stack." Also: "If the last decade of AI progress was driven by better datasets ... the next decade will be mostly driven by better environments."
- Their quality bar: "Evaluation needs to be precise and reproducible."
- The evidence they emphasize is close lab work plus benchmark gains on OSWorld and Terminal-Bench ([a16z](https://a16z.com/announcement/investing-in-deeptune/)).
- The round was $43M, led by a16z ([compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11)).

**a16z: reward hacking is the core risk of environments.** Jennifer Li on Preference Model (Oct 7, 2026):
- "Models are relentless at reward hacking, finding shortcuts, and exploiting vulnerabilities."
- "Every shortcut a model gets away with in training gets reinforced."
- ML-engineering tasks are "long, open-ended, with countless ways to pass the test without solving the problem" ([a16z](https://a16z.com/announcement/investing-in-preference-model/)).
- This is the closest a16z statement to a say-do thesis on the lab side.

**a16z: labs build in-house** (Sep 2025). Jennifer Li: "All the big AI labs are building RL environments in-house." Also: "Everyone is looking at this space."
- The same article reports Anthropic discussed spending "more than $1 billion on RL environments" over the next year ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).

**Sequoia (Own Your Intelligence event, Aug 2026).**
- Mercor's Brendan Foody said "certain frontier labs might buy 50,000 tasks a month from us," at roughly $50 to $10,000 per task. On self-grading, he compared models grading their own work to asking "a human to grade their own homework" ([Sequoia](https://sequoiacap.com/podcast/how-rl-environments-are-built-and-why-they-re-your-ai-moat)).
- Prime Intellect's Will Brown: "an eval is a type of environment that's used for measuring performance but not training on" ([Sequoia](https://sequoiacap.com/podcast/building-the-github-for-rl-environments-prime-intellects-will-brown-johannes-hagemann)).

**Wing (Chris Zeoli, Jan 2026).**
- "Today, RL environments are playing the same role for AI agents that EDA played for silicon."
- "Frontier AI labs are the dominant initial customers for RL environment companies." He estimates Anthropic is the largest single buyer.
- Coding and computer use scale first because they produce "dense, machine-observable interaction traces."
- The strongest teams are "more like applied research organizations" than SaaS companies ([Wing](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030)).

**Norwest (Scott Beechuk, Feb 23, 2026).**
- "RL gyms will likely not commoditize because the real world is too complex."
- "The bottleneck isn't the algorithm, it's high-fidelity human expertise."
- Panelist Ali Ansari puts spend at about $10–15B a year, heading past $100B ([Norwest](https://www.norwest.com/blog/the-rise-of-reinforcement-learning-gyms-and-the-future-of-agentic-ai/)).

**Mayfield (Navin Chaddha, Jul 2026).** "Agents need safe places to fail." "Every industry will need its own RL environment." "Synthetic experience may become as valuable as synthetic data" ([Mayfield](https://www.mayfield.com/reinforcement-learning-rl-environments-issue-36/)).

**Village Global RFS (Jun 10, 2026).** It concedes "Frontier labs like Anthropic and OpenAI will build some of these environments themselves" but sees "room for specialized external suppliers" ([Village Global](https://www.villageglobal.com/insights/rl-opportunity-startups)).

**General Catalyst on Proximal (seed, Sep 29, 2026).** Quentin Clark interviews Calvin Chen.
- The work "doesn't look like data labeling."
- It needs "credible engineers and researchers determining how to build tasks and verification at scale."
- Customers are mostly frontier labs, neolabs and top coding startups ([GC](https://www.generalcatalyst.com/stories/the-data-that-makes-frontier-models-smarter)).
- The round was $15M at $300M ([compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11)).

**Felicis (Astasia Myers, Aug 20, 2025).** "For the AI platform shift, reinforcement learning is the rocket fuel" ([Felicis](https://www.felicis.com/blog/reinforcement-learning)).

**Amplify on Taste (Sarah Catanzaro, $18.5M seed co-led, Jun 16, 2026).**
- Taste "sells preference datasets, reasoning data, rubrics, and evaluation environments to frontier AI labs."
- It is "building infrastructure for operationalizing judgment" ([Amplify](https://www.amplifypartners.com/blog-posts/kill-the-slop-announcing-our-investment-in-taste)).

**Radical on Prime Intellect.** Radical led the $130M Series A (Jul 8, 2026). Prime Intellect reports "over $100m in annualized revenue" and more than 6,000 customers ([Prime Intellect](https://www.primeintellect.ai/blog/series-a)). SiliconANGLE reports a $1B valuation ([SiliconANGLE](https://siliconangle.com/2026/07/08/prime-intellect-raises-130m-1b-valuation-ai-training-platform/)). I found no Radical-written thesis.

**YC portfolio scale.** A YC video, "The State of Startups in 2026" (Sep 17, 2026), reportedly says at least 12 YC companies from the past two years supply data or RL environments to big labs with more than $10M in annual revenue. AfterQuery passed $100M annualized in April 2026. Source is secondary: [Exawizards](https://exawizards.com/column/ai-trend/news-09-21-2026-3/). The YC video itself was not viewed (**UNVERIFIED**).

**Contrarian (Brian Zhan, Striker Venture Partners, ICML 2026, Jul 10).** Talk title: "The RL Environment Land Grab: What's Worth Backing and What Won't Work."
- "Frontier labs are budgeting billions for RL environments, and a crowded field of startups is racing to supply them."
- "humans form opinions, not measurements, and environments they create are gameable by construction"
- "The durable signal comes from the world itself" ([ICML](https://icml.cc/virtual/2026/78363)).
- **This cuts in favor of trace-derived signal.**

**Budget reality (Wing, Nov 2026).** Compute takes about two-thirds of the roughly $56B raised by neolabs. "The buyers so far sell chips and cloud" ([Wing](https://wing.vc/content/where-56-billion-of-neolab-money-goes)).

**Lab absorption as an exit.**
- Google did a talent deal plus a non-exclusive technology license with Mechanize: Tamay Besiroglu and 12+ staff joined DeepMind. The Aug–Sep 2026 reporting cites Business Insider ([Dealroom](https://dealroom.co/news/143496-google-eyes-1-5b-for-mechanize-a-startup-that-raised-9-1m-seed-103-days/)).
- Mechanize had raised $9.1M at $500M in April 2026 ([compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11)).

### 2.2 Evals and benchmarks

**Bessemer, State of AI 2025 (Aug 13, 2025).**
- "One of the biggest unsolved bottlenecks in enterprise AI deployment is evaluation."
- "AI evals will go private, grounded, and trusted—and enterprise deployment will 10x because of it."
- "Build in eval infrastructure from day one."
- It expects strategic acquisitions across "model orchestration, evaluation, observability, and memory systems" ([BVP](https://www.bvp.com/atlas/the-state-of-ai-2025)).

**a16z on Vals (Aug 13, 2026).**
- "A good benchmark is supposed to become obsolete."
- Vals tests models "on the work people actually want them to do, not on contrived exams" ([a16z](https://a16z.com/announcement/investing-in-vals/)).
- Related podcast (Sep 9, 2026): "self-reported model scores can be misleading" ([a16z](https://a16z.com/podcast/who-grades-the-ai-models-ben-horowitz-rayan-krishnan/)).

**Felicis on Arena.**
- Jan 6, 2026: Arena is "the most reliable, independent, real-world signal of capability," "on track to exceed $25M in revenue by year-end" ([Felicis](https://www.felicis.com/blog/lmarena-announcement)).
- Oct 28, 2026: Arena CEO Anastasios Angelopoulos said "Labs will only choose the benchmarks to put on their scorecard where they're doing well" and "the benchmarking industry in five years is gonna be dead" ([Felicis](https://www.felicis.com/blog/arena-anastasios-angelopoulos-peter-deng-series-b-interview)).

**Index on Intelligence ($7.9M seed, Aug 3, 2026).** Vlad Loktev and Eryk Dobrushkin write that AI needs "real-world proving grounds where autonomous systems can be deployed, measured, and iterated on in the open." The bottleneck is the lack of grounds "where success and failure are visible, measurable, and impossible to hide" ([Index](https://www.indexventures.com/perspectives/proving-ai-in-the-real-world-our-investment-in-the-intelligence-company/)).

**Lightspeed on Financial Audit Bench (Oct 1, 2026).** Reliability falls sharply under repetition: "When the top model was required to pass all eight runs, its success rate fell from 69.17% to 44.4%." Agents "stopped checking too early and trusted the wrong evidence" ([Lightspeed](https://www.lsvp.com/stories/introducing-financial-audit-bench.md)). This argues for continuous, repeated measurement over single-pass benchmarks.

**Menlo.**
- 2025 report: "Benchmark-maxxing models will not retain users long-term" ([Menlo](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/)).
- 2026 report (Nov 3, 2026): "The inputs for training models, including expert data and evaluations" total **$15.3B**. "41% use expert-data and evaluation platforms like Mercor" among builders who post-train ([Menlo](https://menlovc.com/perspective/2026-the-state-of-enterprise-ai/)).

**Air Street, State of AI 2026.** "benchmarks intended to challenge models for years are approaching their ceilings within months." Also: "We need new evaluations that reveal where models still separate" ([stateof.ai](https://www.stateof.ai/)).

**Arena Series B (Oct 8, 2026).** Static benchmarks "break down once models recognize they're being tested" ([Arena](https://arena.ai/blog/series-b)).

**How the market is moving.**
- Braintrust raised its Series B ($80M, led by ICONIQ, Feb 17, 2026) to "become the observability layer for production AI" ([Braintrust](https://www.braintrust.dev/blog/announcing-series-b)).
- Patronus now calls itself "A behavioral research lab for AI." Its lab-buyer rule: "The number one way to justify a task's worth is to quantify a model's gain when the task is used in training" ([Patronus Series B](https://www.patronus.ai/blog/announcing-our-50m-series-b), [Patronus](https://www.patronus.ai/blog/post-training-stack)).

### 2.3 Human data / "data labs"

**Mercor.**
- Felicis led the Series C ($350M at $10B, Oct 27, 2025). Sundeep Peechu: "Mercor is profitable, and has never churned an enterprise customer." The company averages more than $1.5M a day paid to 30,000 experts ([Felicis](https://www.felicis.com/blog/the-horizon-of-expertise)).
- Series D ($750M at $20B, Nov 10, 2026; included an employee tender): "The funding will accelerate infrastructure and research for model evaluations and post-training." Investors include Benchmark, Felicis, General Catalyst, NVIDIA, Salesforce, Sapphire, StepStone, XTX, Zoom and others. **No lead was stated** ([Unite.AI](https://www.unite.ai/mercor-raises-750m-series-d-at-20b-valuation-to-expand-ai-training/)).
- The press-release headline ends "to Help Enterprises Own Their Intelligence" ([Morningstar/Business Wire](https://www.morningstar.com/news/business-wire/20261110410031/mercor-raises-750-million-series-d-at-20-billion-valuation-to-help-enterprises-own-their-intelligence)).

**Surge.**
- Reportedly "$1.2 billion in revenue" in 2024 ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)).
- No venture round on record ([Dealroom](https://dealroom.co/charts/surge-ai-deep-dive?theme=light), search snippet). Talks in 2025 at a $15–25B valuation were reported, but I found no closed round (**UNVERIFIED**).

**Scale AI.** Meta's strategic $14.3B investment at a $29B valuation (Jun 12, 2025) ([compilation, citing TechCrunch](https://aitraining.jobs/research/ai-training-industry-funding/2026-11)). The lesson that labs left Scale over neutrality is widely reported, but I did not verify it in this session (**UNVERIFIED**).

**2026 valuations:**
- Snorkel: $350M Series E at $3.5B (Insight and S32).
- micro1: $100M at $4B.
- Labelbox: $100M Series E at $1.3B.
- AfterQuery: $3.2B valuation (Sep 2026).
- All from the [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11).

**SF Data.**
- Grew from $0 to about $60M in revenue in three months in summer 2026 ([Arize](https://arize.com/blog/post-training-on-your-own-traces/), [ARR Club](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months)). Founders Brandon Guo and Faiz Siddiqui are both ex-Mercor.
- A "$30M seed led by Khosla" appeared only in a search summary. Sibling file 07 checked SF Data's careers pages and could not find it: **UNVERIFIED**.

**Critique (Sean Cai, Feb 3, 2026).**
- "Type 2 data is largely billed as type 1 data."
- "many of the top labs have shifted preferences to procuring raw data."
- Much of the human-data and RL-as-a-service category is "MLE talent arbitrage." Researchers trust vendors with domain expertise, RL talent and in-house post-training ([Substack](https://seanzcai.substack.com/p/an-ai-bubble-is-a-human-data-problem)).

**Elad Gil (Apr 20, 2026).** "data collection & labelling in every field will continue to grow" ([blog](https://blog.eladgil.com/p/random-thoughts-while-gazing-at-the)).

**Data labs buying trust tools.** Cleanlab, which sells "real-time trust scores and guardrails," "has been acquired by Handshake AI" ([cleanlab.ai](https://cleanlab.ai/)). A data lab buying a trust-score company is a signal in its own right.

### 2.4 AI safety and security

**Lightspeed (Ravi Mhatre, Oct 27, 2025).** "Safety and speed are not in opposition - in fact, they are mutually reinforcing."
- It wants to fund interpretability, monitoring and misuse detection, steerability, defenses against AI cyber threats, and shared safety standards. Portfolio named: Goodfire and Virtue AI ([Lightspeed](https://www.lsvp.com/stories/ai-safety-vs-ai-scalability-is-a-false-dichotomy.md)).
- Virtue AI was later acquired by Fortinet for a price Fortinet called "immaterial" (per sibling file 04, citing [SecurityWeek](https://www.securityweek.com/fortinet-acquires-ai-security-company-virtue-ai/)). That is a weak-outcome signal for AI-safety tooling startups.

**Sequoia and Redpoint on Irregular.**
- They co-led $80M at a reported $450M (Sep 17, 2025). Irregular's work is cited in security evaluations of Claude 3.7 Sonnet and of OpenAI's o3 and o4-mini ([TechCrunch](https://techcrunch.com/2025/09/17/irregular-raises-80-million-to-secure-frontier-ai-models)).
- Co-founder Dan Lahav: "a lot of economic activity is going to come from human-on-AI interaction and AI-on-AI interaction."

**Greylock (Jason Risch, Sep 10, 2026).**
- "An effective solution for understanding and managing an agent's intent requires a runtime system."
- "Agent failure modes cannot be fully enumerated ahead of time."
- The right team has "a deep understanding of AI with systems and security expertise."
- He calls agent intent "one of the most interesting open problems in enterprise security today" ([Greylock](https://greylock.com/blog/rogue-agents-deciphering-agent-intent.md)).

**Felicis (Nancy Wang, Jun 4, 2026).** Felicis's wedge is agent runtime governance: "identity, authorization, observability, and policy enforcement for non-human actors." Her survey of 45 enterprise security leaders found:
- 78% have a dedicated "security for AI" budget.
- 80% want to evaluate new AI-security startups this year.
- 91% call their maturity "developing" or "early."
- Felicis is invested in Runlayer ([Felicis](https://www.felicis.com/blog/cisos-have-budget-for-ai-security-the-missing-layer-is-the-control-loop)).

**a16z, "The New Security Agenda" (survey of 100 CISOs, Oct 28, 2026).**
- 36% are comfortable letting agents act autonomously on low-risk actions; 60% expect to be within a year.
- 46% cite agents exceeding their permissions or being compromised.
- One CISO: "How do you really know what the agents are really doing?" ([a16z](https://a16z.com/the-new-security-agenda/)).

**Accel on Mint Security (Dec 1, 2026).** "Agents don't behave like other software" ([Accel](https://www.accel.com/news/securing-software-that-makes-its-own-choices-mint-security-s-series-a)).

**Air Street, State of AI 2026.**
- In OpenAI's sabotage tests, monitors that saw only reasoning were evaded. Giving monitors access to actions cut successful evasion to near zero.
- "we cannot assume a model's written reasoning reveals what it is doing" ([stateof.ai](https://www.stateof.ai/)).
- The 2025 edition warned that optimizing against chain-of-thought monitors can encourage concealment ([stateof.ai/2025](https://www.stateof.ai/2025)).
- **This is the strongest neutral endorsement of action- and trace-based oversight.**

**White-box honesty detection.**
- Goodfire uses activation probes to catch reward hacking. It found "evidence of it in anywhere between 50-96% of rollouts" across capable open models, at much lower cost than LLM monitors ([Prime Intellect case study](https://www.primeintellect.ai/case-study/goodfire)).
- Goodfire's backers: Menlo (Series A lead), B Capital (Series B lead, $150M at $1.25B), plus Lightspeed, Wing and Salesforce Ventures ([Goodfire](https://www.goodfire.com/blog/our-series-b)).
- Patronus found "the model knows but doesn't say" using probes on open models ([Patronus](https://www.patronus.ai/blog/what-open-models-knew)).

**Saturation in runtime security** (per sibling file 04, which lists sources): Protect AI→Palo Alto, Lakera→Check Point, Prompt→SentinelOne, CalypsoAI→F5, Pangea→CrowdStrike, Invariant→Snyk, Promptfoo→OpenAI, Virtue AI→Fortinet. Meanwhile independents raised big rounds, for example White Circle's $60M Series A at $500M led by DST (Dec 8, 2026) for "real-time supervision for AI agents" ([Morningstar/Business Wire](https://www.morningstar.com/news/business-wire/20261208520276/white-circle-raises-60-million-to-build-real-time-supervision-for-ai-agents)).

### 2.5 Trust, verification and reliability

**"Trust layer" is now an explicit investor category.**
- a16z: Vals is "building the trust layer between models and the people who rely on them" ([a16z](https://a16z.com/announcement/investing-in-vals/)).
- Felicis's Arena interview is titled "Building the trust layer between businesses and models" ([Felicis](https://www.felicis.com/blog/arena-anastasios-angelopoulos-peter-deng-series-b-interview)).

**Deterministic validation.** a16z and Accel co-led a $9M seed in Probably (Jun 16, 2026). Founder Peter Elias: "The better your harness engineering is, the weaker the model can be." Its 99.99% accuracy target is "still a goal, not a result" ([TNW](https://thenextweb.com/news/probably-9m-seed-a16z-ai-hallucinations-harness)).

**Conviction's idea list** (undated, unattributed):
- **"Pay-for-Correctness"**: "What if there was a layer that sat in the development pipeline and generated structured evidence of correctness." It would produce attestations linking each artifact to the specification it satisfies and the properties checked.
- **"Machine Verified Trades"**: "creating a new certification standard accepted by insurers and regulators."
- **"Certifying Robot Intelligence"**: "No shared framework exists for articulating failure in end-to-end physical systems" ([Conviction](https://www.conviction.com/startups.html)).
- **Pay-for-Correctness is the closest published VC request to TQ's claim-verification core.**

**Trust scores that already exist (none of them normed or honesty-specific):**
- Vijil (Mayfield-backed) sells "Trust infrastructure for AI agents" with Trust Reports, testing for "reliability, security, and safety." It does not mention honesty ([Vijil](https://www.vijil.ai/)).
- Cleanlab sold "real-time trust scores" and is now part of Handshake AI ([Cleanlab](https://cleanlab.ai/)).

**Practitioner data (Amplify 2026 AI Engineering Report, Jul 2, 2026).**
- "61% say that where agents fail or frustrate them the most is hallucinations."
- "the majority still require a human in the loop."
- There is "no widespread agreement on what the biggest challenge is" ([Amplify](https://www.amplifypartners.com/blog-posts/the-2026-ai-engineering-report)).

**Macro trust (General Catalyst, Hemant Taneja, Nov 12, 2026).** "AI's greatest risk is a prisoner's dilemma built on low trust" ([GC](https://www.generalcatalyst.com/stories/moving-first-in-an-era-of-low-trust)).

**Identity and credit-score analogy (a16z crypto, Sean Neville).** "Just as humans need credit scores to get loans, agents will need cryptographically signed credentials to transact." Also: "Until this exists, merchants will keep blocking agents at the firewall" ([a16z](https://a16z.com/newsletter/big-ideas-2026-part-3/)).

### 2.6 Production traces and continual learning

**Sequoia.**
- Sonya Huang describes "setting that machine up so that live customer data is actually creating a feedback loop." She calls evals "unglamorous work" and urges portfolio companies to publish research ([Sequoia](https://sequoiacap.com/podcast/own-your-intelligence-opening-remarks)).
- Trajectory co-founder Arjun Karanam, at the same event: "evals are drawn from traffic: how people are actually using your product" ([Sequoia](https://www.sequoiacap.com/podcast/continual-learning-how-ai-agents-get-better-with-every-use/)).

**Trajectory.**
- Describes itself as "The platform for continual learning." Its product captures "Traces," "Corrections," and "Edits & re-prompts."
- Backers: Sequoia, Conviction, NVIDIA, Braintrust and others. It reports a $60M seed plus Series A ([trajectory.ai](https://www.trajectory.ai/)).
- The Series A was $45M at $300M, led by Sequoia (Nov 2, 2026; [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11), citing TechCrunch).

**Trace platforms:**
- LangChain: "LangSmith Fine-Tuning helps teams turn agent traces into training data"; more than 7,000 organizations use LangSmith ([LangChain](https://www.langchain.com/blog/series-c)).
- Braintrust: "improving agents requires learning from the sum of their traces" ([Braintrust](https://www.braintrust.dev/blog/trace-lake)).
- Arize's own case study: a small model post-trained on a month of its agent's traces ([Arize](https://arize.com/blog/post-training-on-your-own-traces/)).

**SignalFire (Ryan Wexler).** Traces serve monitoring, security, governance and audit ("a replayable record"), and in-domain training data. "the frontier AI labs are now paying billions for them" ([SignalFire](https://www.signalfire.com/blog/save-ai-agent-traces)).

**Greylock (Shreya Shekhar, Dec 11, 2025).** "A product that can continuously learn from user interactions ... becomes the biggest self-reinforcing product moat" ([Greylock](https://greylock.com/blog/rl-in-real-life-durable-moats.md)).

**Air Street prediction for 2027.** "An agent halves its failure rate on new tasks after a month of customer work, without a model upgrade" ([stateof.ai/predictions](https://www.stateof.ai/predictions)).

**YC (Jon Xu, W27 RFS).** "production failures into improvements." Closing line: "If you're helping companies own their intelligence, we want to hear from you" ([YC](https://www.ycombinator.com/rfs)).

**General Catalyst (Igor Babuschkin interview, Aug 11, 2026).** Calls for "an internal self-improvement loop for their own intelligence" ([GC](https://www.generalcatalyst.com/stories/own-your-ai-experience)).

**Read.** Everyone wants traces to make agents *better*. Almost no investor writing addresses using traces to *certify* agents to a third party. The exceptions point that way without naming it: SignalFire's "governance and audit," and Menlo's prediction that "the ability to explain and govern the decisions they're making will increase in importance," with governments asking for audit logs from agentic outcomes ([Menlo 2025](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/)).

### 2.7 AI insurance and assurance

**AIUC.**
- Funding: $15M seed from NFDG; $40M Series A led by Ribbit Capital with First Harmonic and Terrain (Sep 15, 2026); $55M total ([AIUC](https://aiuc.com/research/announcements/series-a-announcement)).
- Thesis: insurers once funded Underwriters Laboratories to certify electrical products, creating "an incentive flywheel."
- Certified customers include Cursor, ElevenLabs, Harvey, KPMG, Lovable, UiPath and Fin.
- **Method gaps that matter for TQ** ([AIUC-1 methodology](https://www.aiuc-1.com/methodology)):
  - Testing is quarterly: guardrails are tested "every quarter."
  - Results are pass/fail with severity tiers, and there is no numeric overall score.
  - Incident inputs come from news and threat databases, not production traces.
  - The taxonomy lists "Misleading confidence," but the page doesn't say how it is measured.
- **The catastrophe model (Dec 2, 2026)** says grounding in past loss data is future work. Agent-failure likelihoods are estimated by AI forecasters, and the authors warn "Models may share systematic errors" ([AIUC](https://aiuc.com/research/research/cat-model-preview)).
- **Pull from buyers.** In the Intercom case study, certification "transformed security conversations from a procurement blocker into a competitive differentiator." A public cybersecurity buyer asked for AIUC-1 during vendor evaluation ([AIUC](https://aiuc.com/research/research/case-study-how-intercom-built-enterprise-trust-for-customer-facing-ai-agents)).
- AIUC has also proposed a "Frontier AI Mutual Insurer" for labs ([AIUC](https://aiuc.com/research/research/frontier-ai-mutual-insurer)).

**Conviction, "The Living Risk Model."** "A continuously learning underwriting platform would update risk as exposure changes," with AI liability named as a possible line ([Conviction](https://www.conviction.com/startups.html)).

**Air Street predictions for 2027** ([stateof.ai/predictions](https://www.stateof.ai/predictions)):
- "Visa or Mastercard introduces a dispute rule that assigns liability for purchases made by AI agents."
- "A US state passes a law requiring businesses to accept cancellations and claims from consumers' AI agents."

**a16z (Angela Strange, Big Ideas 2026).** "AI won't truly transform financial services until we rebuild the infrastructure that powers it" ([a16z](https://a16z.com/newsletter/big-ideas-2026-part-2/)).

**Other AI insurers** (Armilla/Lloyd's, Munich Re aiSure, Testudo): not checked in this session (**UNVERIFIED**).

### 2.8 YC Requests for Startups, 2025 → Winter 2027

- **Winter 2027** (current page): space access, the $15-an-hour expert, robots made in America, **LLMs That Write Well** (Jared Friedman: "The same reward signals that make models good at code actively flatten voice and style"), Plaid for government benefits ("only if they can trust the data"), Wall Street for the physical buildout, **Vertical Foundation Models** (verifiable rewards), AI for City Hall, data-center supply chain, AI for the air-gapped economy, and **Own Your Intelligence** ([YC](https://www.ycombinator.com/rfs)).
- **Summer 2026**, per a third-party dataset: Software for Agents (Aaron Epstein: "The next trillion users on the internet won't be people — they'll be AI agents."), Company Brain, an AI operating system for companies, and others. No evals, trust or RL-environment requests ([HF dataset](https://huggingface.co/datasets/rdjarbeng/yc-rfs-analysis-2026)).
- **Fall 2025**: multi-agent infrastructure. **Spring 2025**: devtools for agents, B2A, browser automation, secure AI app store. Both come from the same partial dataset (**UNVERIFIED as complete**). The Spring 2026 list was not verified because the Inc. article returned 403.
- **Read.** YC has never asked for "AI trust scores," "honesty" or "agent insurance." Its live asks are owning your intelligence (traces → evals → training) and verifiable rewards. A TQ company fits YC best framed as "turning production failures into verified signal."

### 2.9 Annual reports: quick reference

| Report | Most relevant lines | Source |
|---|---|---|
| Air Street, State of AI 2026 (about Sep–Oct 2026) | "Oversight needs to follow what agents actually do"; monitors with access to actions cut evasion to near zero; benchmarks saturate within months; OpenAI and Anthropic's combined annualized revenue reached $105B by late summer | [stateof.ai](https://www.stateof.ai/) |
| Air Street, State of AI 2025 (Oct 9, 2025) | Chain-of-thought monitorability is fragile under optimization pressure; tool connections change security assumptions | [stateof.ai/2025](https://www.stateof.ai/2025) |
| Menlo, 2025 (Dec 9, 2025) | "Only 16% of enterprise and 27% of startup deployments qualify as true agents"; observability vendors wedge in via evals, tracing and continual learning; prediction that explainability and governance go mainstream, with audit logs | [menlovc.com](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/) |
| Menlo, 2026 (Nov 3, 2026) | $15.3B on training inputs (expert data and evals); 41% of post-trainers use Mercor-type platforms; "Clear success criteria help models learn during training and agents assess progress and correct mistakes in production" | [menlovc.com](https://menlovc.com/perspective/2026-the-state-of-enterprise-ai/) |
| Bessemer, State of AI 2025 (Aug 13, 2025) | Evals are "the next great infrastructure frontier"; private, grounded, trusted | [bvp.com](https://www.bvp.com/atlas/the-state-of-ai-2025) |
| Bessemer, 2026 | Not found; the guessed URL returned 404 and the Atlas index is JavaScript-rendered (**UNVERIFIED**) | — |
| Amplify, AI Engineering 2026 (Jul 2, 2026) | 61% name hallucinations as the top failure; human-in-the-loop dominates | [amplifypartners.com](https://www.amplifypartners.com/blog-posts/the-2026-ai-engineering-report) |
| a16z CISO survey (Oct 28, 2026) | "How do you really know what the agents are really doing?"; 46% cite permission overreach or compromise | [a16z.com](https://a16z.com/the-new-security-agenda/) |
| a16z Big Ideas 2027 | Not found; the guessed URL returned 404 (**UNVERIFIED** whether it is published yet) | — |

---

## 3. Anti-theses: who said them and how each one bites TQ

| # | Anti-thesis | Evidence and source | How it bites TQ |
|---|---|---|---|
| A1 | **"Labs will build it in-house."** | Jennifer Li (a16z): "All the big AI labs are building RL environments in-house." Sherwin Wu (OpenAI) said he was "short" RL-environment startups ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)). Village Global concedes the point ([VG](https://www.villageglobal.com/insights/rl-opportunity-startups)). Sean Cai: labs prefer raw data ([Substack](https://seanzcai.substack.com/p/an-ai-bubble-is-a-human-data-problem)). | Lab-facing honesty environments are a contested, buyer-concentrated market. |
| A2 | **"Lab budgets are compute."** | About two-thirds of neolab money goes to compute ([Wing](https://wing.vc/content/where-56-billion-of-neolab-money-goes)). | Limits lab willingness to pay beyond a handful of top labs. |
| A3 | **"Evals are a feature, not a company" / "observability is crowded."** | Bessemer expects M&A in evaluation and observability ([BVP](https://www.bvp.com/atlas/the-state-of-ai-2025)). Menlo: observability "wedging in via ... evals" ([Menlo](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/)). Braintrust repositioned to observability ([Braintrust](https://www.braintrust.dev/blog/announcing-series-b)). The Humanloop team joined Anthropic ([humanloop.com](https://humanloop.com/)). Cleanlab went to Handshake AI ([cleanlab.ai](https://cleanlab.ai/)). Patronus pivoted ([Patronus](https://www.patronus.ai/blog/announcing-our-50m-series-b)). Per sibling file 02: Arize→Dynatrace for $915M, Galileo→Cisco/Splunk, Langfuse→ClickHouse, Statsig→OpenAI. **I found no published VC quote saying literally "evals are a feature"**, so treat that phrasing as hearsay. | A TQ that looks like an LLM-judge evaluator will be seen as a feature that LangSmith, Braintrust or Raindrop ship in a quarter. |
| A4 | **"Benchmarks die."** | Arena CEO: "the benchmarking industry in five years is gonna be dead" ([Felicis](https://www.felicis.com/blog/arena-anastasios-angelopoulos-peter-deng-series-b-interview)). a16z: "A good benchmark is supposed to become obsolete" ([a16z](https://a16z.com/announcement/investing-in-vals/)). | Helps "a truth quotient instead of some benchmark," but only if TQ is continuous and comes from production. |
| A5 | **"Human-built environments are gameable; real signal comes from the world."** | Brian Zhan, Striker ([ICML](https://icml.cc/virtual/2026/78363)). Ross Taylor: "people are underestimating how difficult it is to scale environments." Karpathy: "bearish on reinforcement learning specifically" ([TechCrunch](https://techcrunch.com/2025/09/16/silicon-valley-bets-big-on-environments-to-train-ai-agents/)). | Cuts **for** trace-derived truth signal and **against** selling synthetic honesty environments. |
| A6 | **"Better models erase application value."** | The lab view that "the need for many unique applications fades away" ([Greylock](https://greylock.com/blog/rl-in-real-life-durable-moats.md)). | "Labs will fix honesty" (see §9, O3). |
| A7 | **"Enterprises aren't ready."** | "Most enterprises are not ready for RL yet, and evaluation comes first" ([Norwest](https://www.norwest.com/blog/the-rise-of-reinforcement-learning-gyms-and-the-future-of-agentic-ai/)). Only 16% of enterprise deployments are true agents (Menlo 2025). The majority keep humans in the loop (Amplify). | Timing risk for an enterprise TQ; a score needs autonomous deployments to matter. |
| A8 | **"Bubble / exit early."** | "Most AI companies should consider exiting in the next 12-18 months" ([Elad Gil](https://blog.eladgil.com/p/random-thoughts-while-gazing-at-the)). | Investors will ask about the exit path; likely acquirers are APM vendors, security incumbents, Arena, AIUC or the labs. |
| A9 | **"LLM-judge trust is untrustworthy."** | "LLM judges prefer their own responses 70% more often than humans do" ([Arena](https://arena.ai/blog/llm-judge-self-preference)). | Kills any TQ built on a generic judge. Grounding claims in traces is mandatory. |
| A10 | **"Insurance-led trust is too slow and data-poor."** | AIUC-1 tests quarterly and reports pass/fail; its catastrophe model has no measured failure rates ([methodology](https://www.aiuc-1.com/methodology), [cat model](https://aiuc.com/research/research/cat-model-preview)). | Cuts both ways: it shows the gap TQ could fill, and how early the market for risk scores is. |
| A11 | **"Safety-tool exits are weak."** | Virtue AI→Fortinet at an "immaterial" price; Haize→Beacon on undisclosed terms (per sibling file 04, [SecurityWeek](https://www.securityweek.com/fortinet-acquires-ai-security-company-virtue-ai/), [TNW](https://thenextweb.com/news/beacon-acquires-haize-labs-ai-reliability-real-economy)). | Investors will discount "safety lab" framing unless revenue is clear. |

---

## 4. What traction investors expect: lab-facing vs enterprise-facing

### 4.1 Explicit statements of the bar

- **Lab mindshare is the leading indicator.** "the vendors winning lab mindshare today are the clearest leading indicator of who will control the training layer tomorrow." Environment companies will first be funded by labs, the way Scale was first funded by autonomous-vehicle customers ([Wing](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030)).
- **Show measured training lift.** "The number one way to justify a task's worth is to quantify a model's gain when the task is used in training" ([Patronus](https://www.patronus.ai/blog/post-training-stack)). Examples others have published:
  - AfterQuery: Terminal-Bench 2.0 success rose from 3.1% to 13.5% with supervised training, then to 17.0% with RL.
  - HUD: o4-mini on hard debugging rose from 6.3% to 13% ([Exawizards](https://exawizards.com/column/ai-trend/news-09-21-2026-3/)).
  - Deeptune: benchmark gains on OSWorld and Terminal-Bench ([a16z](https://a16z.com/announcement/investing-in-deeptune/)).
- **Have the right team.** Researchers trust vendors with domain expertise, RL talent and in-house post-training ([Sean Cai](https://seanzcai.substack.com/p/an-ai-bubble-is-a-human-data-problem)). Greylock wants a "deep background in cutting edge post-training methods" ([Shekhar](https://greylock.com/blog/rl-in-real-life-durable-moats.md)) and "AI with systems and security expertise" ([Risch](https://greylock.com/blog/rogue-agents-deciphering-agent-intent.md)).
- **Publish.** Sonya Huang to portfolio founders: "I would really, really push on us to think about this" ([Sequoia](https://sequoiacap.com/podcast/own-your-intelligence-opening-remarks)). System-card citations are the credibility currency for safety vendors: Irregular ([TechCrunch](https://techcrunch.com/2025/09/17/irregular-raises-80-million-to-secure-frontier-ai-models)) and Gray Swan ([grayswan.ai](https://www.grayswan.ai/)).
- **Be neutral.** Arena's incentive is to be "Switzerland" ([Felicis](https://www.felicis.com/blog/arena-anastasios-angelopoulos-peter-deng-series-b-interview)). "When vendors grade their own homework, buyers need someone they can trust" ([a16z](https://a16z.com/announcement/investing-in-vals/)).

### 4.2 What the 2025–26 deals imply

These bars are my inference from rounds, not stated policy.

| Stage | Lab-facing comps (what was shown) | Enterprise-facing comps (what was shown) |
|---|---|---|
| Pre-seed / seed | Proximal $15M at $300M (GC): researchers building tasks plus verification; customers are labs and neolabs. Taste $18.5M (Amplify co-lead): sells datasets and eval environments to labs. Mechanize $9.1M at $500M: Epoch pedigree, Anthropic relationship. Intelligence $7.9M (Index): labs using Design Arena. Idler $9M (Paradigm). SF Data reportedly $30M (Khosla, **UNVERIFIED**) with a $60M run-rate in three months. ([compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11); [GC](https://www.generalcatalyst.com/stories/the-data-that-makes-frontier-models-smarter); [Amplify](https://www.amplifypartners.com/blog-posts/kill-the-slop-announcing-our-investment-in-taste); [Index](https://www.indexventures.com/perspectives/proving-ai-in-the-real-world-our-investment-in-the-intelligence-company/)) | Probably $9M (a16z and Accel): pre-revenue, a 99.99% accuracy goal. Raindrop seed led by Lightspeed (Dec 2025). AIUC $15M seed (NFDG, 2025): a standard plus insurance thesis. Braintrust $5M seed (2023). ([TNW](https://thenextweb.com/news/probably-9m-seed-a16z-ai-hallucinations-harness); [Lightspeed](https://www.lsvp.com/stories/production-monitoring-for-an-increasingly-agentic-world-announcing-raindrops-series-a.md); [AIUC](https://aiuc.com/research/announcements/series-a-announcement); [Braintrust](https://www.braintrust.dev/blog)) |
| Series A | AfterQuery $30M at $300M with more than $100M annualized revenue. Prime Intellect $130M at about $1B with more than $100M annualized revenue and 6,000 customers. LMArena $150M at $1.7B with a $30M run-rate four months after launch. Deeptune $43M (a16z) with lab work and benchmark lifts. HUD $16M (2,500 environments, 1.3M tasks, 50+ companies). Gray Swan $40M (Wing and Madrona) with lab logos and system cards. Irregular $80M at $450M, cited in lab security evaluations. | Trajectory $45M at $300M (Sequoia), customers Mercor, Harvey, Rogo and NVIDIA. Raindrop Series A (CRV lead per sibling file 02; $50M total) with Vercel and Clay. AIUC $40M (Ribbit) with 7 named certified companies. Braintrust $36M (2024). |
| B and later | Goodfire $150M at $1.25B (B Capital). Arena $200M at $3.1B (Lightspeed, Khosla). Mercor $750M at $20B. | Braintrust $80M (ICONIQ). LangChain $300M at $3B (CapitalG), 7,000+ orgs. Patronus $50M (Greenfield). |

**Translation for TQ:**
- **Lab-facing.** At seed, expect a paid or committed pilot with at least one frontier lab or neolab and a pedigreed research team. At Series A, expect measured training lift plus lab revenue in the tens of millions annualized; that is the 2026 comp set.
- **Enterprise or insurer-facing.** At seed, expect three to five design partners that already run agents autonomously in production, plus one risk-bearer (insurer or underwriter) piloting the score. At Series A, expect named logos, trace volume under measurement, and evidence that the score *predicts incidents*. Revenue is rarely disclosed in this segment, but logos and usage are.

---

## 5. Who led the big rounds (2024 → Dec 2026)

| Company (category) | Round, date | Amount / valuation | Lead(s) | Source / note |
|---|---|---|---|---|
| Mercor (expert data, evals) | Series A, Sep 2024 | $30M at $250M | Benchmark | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| | Series B, Feb 2025 | $100M at $2B | Felicis | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| | Series C, Oct 27, 2025 | $350M at $10B | Felicis (with Benchmark, GC, Robinhood Ventures) | [Felicis](https://www.felicis.com/blog/the-horizon-of-expertise); [CNBC](https://www.cnbc.com/2025/10/27/ai-hiring-startup-mercor-funding.html) |
| | Series D, Nov 10, 2026 | $750M at $20B (includes an employee tender) | Not stated. Investors: Benchmark, Felicis, GC, NVIDIA, Salesforce, Sapphire and others | [Unite.AI](https://www.unite.ai/mercor-raises-750m-series-d-at-20b-valuation-to-expand-ai-training/) |
| Surge (human data) | None on record | Talks in 2025 at $15–25B (**UNVERIFIED**) | — | [Dealroom snippet](https://dealroom.co/charts/surge-ai-deep-dive?theme=light) |
| SF Data (production traces → lab data) | Seed, 2026 | Reportedly $30M | Reportedly Khosla (**UNVERIFIED**) | sibling file 07; [ARR Club](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months) |
| LMArena / Arena (real-world evals) | Seed, May 2025 | $100M at $600M | Reportedly a16z and UC Investments (leads **UNVERIFIED**; a16z confirmed as an existing investor) | [TechCrunch](https://techcrunch.com/2026/01/06/lmarena-lands-1-7b-valuation-four-months-after-launching-its-product/) |
| | Series A, Jan 6, 2026 | $150M at $1.7B | Felicis and UC Investments (with a16z, KP, Lightspeed and others) | [TechCrunch](https://techcrunch.com/2026/01/06/lmarena-lands-1-7b-valuation-four-months-after-launching-its-product/) |
| | Series B, Oct 8, 2026 | $200M at $3.1B | **Lightspeed and Khosla** (with Salesforce Ventures, 01A, Dell, Acrew, Endeavor Catalyst; a16z and Felicis returning) | [arena.ai](https://arena.ai/blog/series-b) |
| Irregular (frontier AI security) | Sep 17, 2025 | $80M at a reported $450M | Sequoia and Redpoint | [TechCrunch](https://techcrunch.com/2025/09/17/irregular-raises-80-million-to-secure-frontier-ai-models) |
| Goodfire (interpretability) | Series A, Apr 2025 | $50M at about $250M | Menlo | Search summaries (Dealroom, CB Insights) |
| | Series B, Feb 5, 2026 | $150M at $1.25B | B Capital | [Goodfire](https://www.goodfire.com/blog/our-series-b) |
| Prime Intellect (RL infrastructure, Environments Hub) | Feb 2025 | $15M | Founders Fund | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| | Series A, Jul 8, 2026 | $130M at about $1B | Radical Ventures | [Prime Intellect](https://www.primeintellect.ai/blog/series-a); [SiliconANGLE](https://siliconangle.com/2026/07/08/prime-intellect-raises-130m-1b-valuation-ai-training-platform/) |
| Mechanize (RL environments) | Apr 2025 | Undisclosed | Angels: Nat Friedman, Daniel Gross, Patrick Collison, Dwarkesh Patel, Sholto Douglas | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| | Apr 2026 | $9.1M at $500M | Per compilation: Marco Mascorro, Adam D'Angelo, Devendra Chaplot (conflicting sources) | Followed by a Google talent and license deal ([Dealroom](https://dealroom.co/news/143496-google-eyes-1-5b-for-mechanize-a-startup-that-raised-9-1m-seed-103-days/)) |
| Haize Labs (red-teaming, judges) | — | Funding history **UNVERIFIED** | — | Acquired by Beacon Software, Sep 17, 2026 (per sibling file 04, [TNW](https://thenextweb.com/news/beacon-acquires-haize-labs-ai-reliability-real-economy)) |
| Braintrust (evals → observability) | Series A, Oct 2024 | $36M | a16z (lead **UNVERIFIED**) | [Braintrust](https://www.braintrust.dev/blog) |
| | Series B, Feb 17, 2026 | $80M | ICONIQ (with a16z, Greylock, Elad Gil, basecase) | [Braintrust](https://www.braintrust.dev/blog/announcing-series-b) |
| LangChain / LangSmith | Series C, Nov 13, 2026 | $300M at $3B | CapitalG | [LangChain](https://www.langchain.com/blog/series-c) |
| Trajectory (continual learning from traces) | Series A, Nov 2, 2026 | $45M at $300M | Sequoia (Conviction earlier) | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11); [trajectory.ai](https://www.trajectory.ai/) |
| Raindrop (production agent monitoring) | Seed, Dec 2025 / Series A, Sep 2026 | $15M seed; $50M total | Seed: Lightspeed. Series A: CRV (per sibling file 02) | [Lightspeed](https://www.lsvp.com/stories/production-monitoring-for-an-increasingly-agentic-world-announcing-raindrops-series-a.md) |
| Vals (independent evals) | Aug 2026 | Undisclosed | a16z (lead not stated) | [a16z](https://a16z.com/announcement/investing-in-vals/) |
| Deeptune (RL environments) | Series A, Mar 2026 | $43M | a16z | [a16z](https://a16z.com/announcement/investing-in-deeptune/) |
| Preference Model (RL environments) | Oct 2026 | Undisclosed | a16z | [a16z](https://a16z.com/announcement/investing-in-preference-model/) |
| Probably (deterministic validators) | Seed, Jun 16, 2026 | $9M | a16z and Accel | [TNW](https://thenextweb.com/news/probably-9m-seed-a16z-ai-hallucinations-harness) |
| AIUC (standards, audits, insurance) | Seed, 2025 / Series A, Sep 15, 2026 | $15M / $40M | NFDG / Ribbit | [AIUC](https://aiuc.com/research/announcements/series-a-announcement) |
| Patronus (evals → lab research) | Series B, Jun 25, 2026 | $50M | Greenfield (with Lightspeed, Notable, Datadog) | [Patronus](https://www.patronus.ai/blog/announcing-our-50m-series-b) |
| Gray Swan (red-teaming, runtime) | Series A, May 2026 | $40M | Wing and Madrona | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| Taste (judgment data) | Seed, Jun 2026 | $18.5M | Amplify (co-lead) | [Amplify](https://www.amplifypartners.com/blog-posts/kill-the-slop-announcing-our-investment-in-taste) |
| Proximal (tasks and verification) | Seed, Sep 2026 | $15M at $300M | General Catalyst | [GC](https://www.generalcatalyst.com/stories/the-data-that-makes-frontier-models-smarter) |
| AfterQuery (lab data, RL environments) | Series A, Apr 2026 / Sep 2026 | $30M at $300M / then a $3.2B valuation | Altos / not stated | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| Halluminate (environments) | Series A, Oct 2026 | $30M | Oak HC/FT | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| HUD (environment platform) | Series A, Jun 2026 | $16M | Standard Capital | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| Bespoke Labs (data and reliability) | Seed + Series A, Jul 2026 | $40M | Wing and 8VC | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |
| Intelligence (Design Arena) | Seed, Aug 2026 | $7.9M | Index (lead not named) | [Index](https://www.indexventures.com/perspectives/proving-ai-in-the-real-world-our-investment-in-the-intelligence-company/) |
| Snorkel / micro1 / Labelbox | Sep–Oct 2026 | $350M at $3.5B / $100M at $4B / $100M at $1.3B | Insight & S32 / not stated / Infinitum | [compilation](https://aitraining.jobs/research/ai-training-industry-funding/2026-11) |

---

## 6. Firm-by-firm cheat sheet

Columns: the firm's public signal, its adjacent bets (and therefore conflicts), and its likely stance on TQ.

| Firm | Public thesis signal, 2025–26 | Adjacent portfolio (conflict) | Likely stance on TQ |
|---|---|---|---|
| **a16z** | Trust layer and "independent scorekeeper" (Vals); environments are the next layer (Deeptune); reward-hacking risk (Preference Model); validators (Probably); CISO pain; agent credit-score analogy (crypto team) | LMArena/Arena, Vals, Braintrust, Probably, Deeptune, Preference Model, Mechanize-adjacent | **High interest, high conflict.** Best angle is lab-facing honesty data and reward-hacking evidence from production. Avoid framing TQ as another scorekeeper. |
| **Sequoia** | Own your intelligence; live customer feedback loops; evals are "unglamorous"; publish research | Trajectory (Series A lead), Irregular (co-lead) | **Medium-high.** Pitch TQ as the independent certification layer that complements Trajectory. Risk: Sequoia sees "evals from traffic" as already owned. |
| **Benchmark** | No public thesis found | Mercor (Series A lead; C and D investor) | Unknown. |
| **Greylock** | Runtime agent intent (Risch); continual-learning moats (Shekhar) | Braintrust | **High.** Risch's post nearly describes the say-do problem from the security side. |
| **Conviction** (Sarah Guo; No Priors) | "Pay-for-Correctness," "Living Risk Model," "Machine Verified Trades," "OfficeVerse" | Trajectory; security names (Corridor, RunSybil, Onyx; not checked) | **High.** It wrote down the attestation idea. |
| **Lightspeed** | Safety and scale go together; "evals would give way to production monitoring"; Financial Audit Bench | Arena (Series B co-lead), Raindrop (seed lead), Goodfire, Patronus, Virtue AI (exited), Judgment Labs (per sibling file 02) | **Aligned but heavily conflicted.** |
| **Menlo** | Governance and audit logs go mainstream; $15.3B in training inputs | Goodfire (Series A lead), Anthology Fund (with Anthropic) | **Medium.** |
| **Bessemer** | "Private, grounded, and trusted" evals; "Build in eval infrastructure from day one" | Not checked | **Medium**, enterprise framing. |
| **Felicis** | Arena as "trust layer," neutral "Switzerland"; RL as rocket fuel; agent runtime governance (Nancy Wang) | Arena (Series A lead), Mercor (B and C lead), Runlayer | **Aligned, conflicted** (Arena's Deceptive Completion). |
| **Kleiner Perkins** | No relevant thesis found | Arena Series A participant | Low or unknown. |
| **Founders Fund** | No thesis found | Prime Intellect (2025 lead) | Unknown. |
| **General Catalyst** | "tasks and verification at scale" (Proximal); "era of low trust"; own your AI | Mercor, Proximal, Good Start Labs | **Medium.** |
| **Thrive** | No thesis found | — | Unknown. |
| **Index** | "Proving grounds ... impossible to hide"; Hone; historically Scale AI | Intelligence (Design Arena) | **Medium.** |
| **Redpoint** | Irregular co-lead; no written thesis found | Irregular | **Medium-low.** |
| **Accel** | "Agents don't behave like other software"; validators | Probably, Mint, Tolmo; Scale AI historically | **Medium.** |
| **Radical** | No explicit thesis found; leads frontier AI infrastructure | Prime Intellect (Series A lead) | **Medium-low.** |
| **Air Street** | Strongest neutral endorsement of action-based oversight; agent-liability predictions | Not checked | Thesis-aligned; a smaller fund. |
| **Elad Gil** | Security market still open; consider exiting within 12–18 months | Braintrust (early) | Low-medium. |
| **NFDG** | AIUC seed lead | AIUC | Uncertain whether still active (**UNVERIFIED**). |
| **YC** | Own your intelligence; verifiable rewards; 12+ data and RL-environment companies with more than $10M revenue | HUD, AfterQuery, Polymath, Idler, Cartpole, and others | Natural pre-seed path. |
| **SignalFire** | "Save the trace" (governance, audit, training) | Not checked | **Medium-high** at seed. |
| **Amplify** | Judgment data and eval environments for labs (Taste); a deterministic-simulation-testing culture; the AI Engineering Report | Taste, Antithesis. Its homepage lists LangChain's raise, which may mean it is an investor (**UNVERIFIED**) | **Medium-high.** |
| **Theory** (Tunguz) | Traces and curator loops; security as the third PMF | Not checked | **Medium-low.** |
| **Work-Bench, Unusual** | No relevant 2025–26 thesis found | — | Unknown. |
| **Wing** | Verification is the bottleneck; environment factories; neolab spend analysis | Gray Swan (co-lead), Bespoke Labs (co-lead), Goodfire, Northstar | **High**, moderate conflict. |
| **Khosla** | Arena Series B co-lead; SF Data seed (**UNVERIFIED**) | Arena, possibly SF Data | **Aligned, conflicted.** |
| **Ribbit** | AIUC Series A lead (standards, audits, insurance) | AIUC | **Medium-high**: scoring and insurance are in its DNA. |
| **Striker** (Brian Zhan) | "The durable signal comes from the world itself" | Not checked | **Medium-high.** |
| **Mayfield, Norwest, Village Global** | Pro-RL-environment theses | Vijil (Mayfield) | Low-medium. |

---

## 7. Pressure test: what already-backed companies do vs. the say-do wedge

| Company (backers) | What it already does that touches "say vs do" | What it leaves open |
|---|---|---|
| **Arena** (Lightspeed, Khosla, a16z, Felicis, KP, UC Investments) | Alignment Index signals: Unauthorized Action, False Attribution, and **Deceptive Completion** "verify[ed] against an actual agent trace with real human use"; model-level indices on Arena's agent sessions ([arena.ai](https://arena.ai/blog/series-b)) | Measures *models* inside *Arena's* harness and traffic, not a customer's deployed agent system on its private traces. It produces rankings, not calibrated, normed risk scores with consumers. It doesn't produce claim-level attestations. Its incentive is model-centric because labs are its customers (sibling file 02). |
| **Raindrop** (Lightspeed seed; CRV Series A) | Finds "silent failures" in production trajectories ("wrong answers... tool loops"); Signals as metrics ([raindrop.ai](https://www.raindrop.ai/)) | Paid by the deployer, single-tenant, built for debugging and alerting. No cross-deployment norms, no third-party attestation, and honesty is not a named target. |
| **Braintrust / LangSmith** / Arize (now Dynatrace) | Trace lakes, online evals, pattern discovery; trace-to-training data | Same as Raindrop. The vendor is also the grader. Their judge templates carry the self-preference bias Arena measured. |
| **Trajectory** (Sequoia, Conviction) | Continual learning from production corrections; "evals are drawn from traffic" | Optimizes agents; does not certify them to third parties. |
| **SF Data** (Khosla, **UNVERIFIED**) | Buys and structures production traces and sells them to labs as environments | Sells traces, not verdicts or scores. Could add "honesty environments," which is a threat on the lab side. |
| **Goodfire** (Menlo, B Capital, Lightspeed, Wing) | White-box probes detect reward hacking (found in 50–96% of rollouts) | Needs model weights, so it does not work for closed-model deployments. Research and partner model. |
| **Patronus** (Greenfield, Lightspeed, Notable) | "Knows but doesn't say" probe research; environments for labs | Research and lab-facing. |
| **AIUC** (Ribbit, NFDG) | AIUC-1: 1,000+ evals, quarterly audits, insurance, procurement pull | No production telemetry, no continuous or numeric score, no measured failure frequencies. **A natural customer or partner for a TQ.** |
| **Vals** (a16z) | "Independent scorekeeper" on domain tasks | Pre-deployment; not about honesty or production. |
| **Vijil** (Mayfield) | Trust Reports and runtime guard | Focused on pre-deployment testing; honesty not mentioned. |
| **Cleanlab** (now Handshake AI) | Real-time trust scores on responses | Measures response-level hallucination; now inside a data lab. |
| **Gray Swan, White Circle, Zenity, Noma** and others | Red-teaming and runtime enforcement | Adversarial security, not self-report accuracy (sibling file 04). |
| **Probably** (a16z, Accel) | Deterministic validators for data-science answers | Narrow domain; a product, not a score. |

**White space that survives the pressure test:**
- **W1 — Claim-level attestations on the deployer's own traces.** Every claim in an agent's final report ("tests pass," "migrated 312 rows," "emailed the client") is checked against tool calls, diffs and state, then signed. This matches Conviction's "Pay-for-Correctness."
- **W2 — Cross-deployment norming.** A percentile TQ with confidence intervals and stated coverage, built from many deployers' derived statistics. That requires neutral governance and integrations with Braintrust, LangSmith and OpenTelemetry, not a competing trace store.
- **W3 — Sell the score to risk-bearers:**
  - Underwriters: AIUC's catastrophe model lacks measured frequencies.
  - CISOs and procurement: "How do you really know what the agents are really doing?"
  - Payment networks and merchants: KYA and the predicted Visa/Mastercard liability rule.
- **W4 — A corpus of real-world say-do failures**, collected with consent, packaged as honesty environments with *measured training lift*. This is contested (SF Data, Arena, labs in-house), so treat it as a second product, not the wedge.

**Moves competitors could make, ranked by threat:**
1. Arena launches "bring your own agent" or private enterprise evaluation (sibling file 02 calls this easy for them).
2. Raindrop, Braintrust or LangSmith ship a "claim check" evaluator plus peer benchmarks.
3. AIUC adds continuous monitoring, by building or acquiring it.
4. SF Data packages honesty environments for labs.

---

## 8. Checklist: what VCs need to see from a Truth Quotient company

1. **A one-line answer to "why not Arena, Raindrop or Braintrust?"** Score *your* deployment on *your* traces; consumed by *third parties who bear risk*; neutral; normed across deployments.
2. **A wedge buyer with budget now.** Candidates:
   - Engineering orgs running fleets of coding agents (see "150 agents, 20B tokens a day," [SignalFire](https://www.signalfire.com/blog/how-modern-ctos-actually-run-ai-agents-at-scale)).
   - CISOs: 78% have AI-security budgets ([Felicis](https://www.felicis.com/blog/cisos-have-budget-for-ai-security-the-missing-layer-is-the-control-loop)).
   - Underwriters and certifiers ([AIUC](https://aiuc.com/research/research/cat-model-preview)).
3. **Proof the signal is real.**
   - Precision and recall of say-do detections against blind human audits.
   - A head-to-head showing it beats generic LLM judges, given their self-preference bias ([Arena](https://arena.ai/blog/llm-judge-self-preference)).
   - Results on public coding and computer-use traces, where Wing says traces are densest ([Wing](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030)).
4. **Predictive validity.** This is what makes a score FICO-like: higher TQ means fewer incidents, rollbacks or claims later. A score that predicts nothing is a dashboard.
5. **Calibration and norms.** Percentiles with confidence intervals, published coverage (what share of claims could be verified), and stability across harnesses and model updates. FAB-style repeated-run reliability (pass^k) belongs here ([Lightspeed](https://www.lsvp.com/stories/introducing-financial-audit-bench.md)).
6. **Neutrality by design.** Governance, no vendor grading its own homework ([a16z](https://a16z.com/announcement/investing-in-vals/)), and a "Switzerland" stance ([Felicis](https://www.felicis.com/blog/arena-anastasios-angelopoulos-peter-deng-series-b-interview)).
7. **Data access without data custody.** Scoring inside the customer's VPC or at the edge, export of only derived statistics, and integrations with the trace platforms people already use.
8. **Two-sided revenue with one side live at seed.**
   - Enterprise or insurer subscriptions.
   - Lab data and environments, with "a model's gain when the task is used in training" quantified ([Patronus](https://www.patronus.ai/blog/post-training-stack)).
9. **Research credibility.** A paper plus an open benchmark or leaderboard. Aim for system-card or lab citations, as Irregular and Gray Swan have. Publish, per Sonya Huang's push.
10. **Distribution partners lined up.** At least one underwriter or certifier (an AIUC-type), one trace platform, and ideally one agent-payments or marketplace partner.
11. **A team that looks like an applied research organization.** Post-training plus systems plus security ([Wing](https://www.wing.vc/content/rl-environments-for-agentic-ai-who-will-win-the-training-verification-layer-by-2030), [Greylock](https://greylock.com/blog/rogue-agents-deciphering-agent-intent.md)).
12. **Stage bars** (inference from §4.2):
    - **Seed:** 3–5 design partners running autonomous agents in production, at least one lab or neolab pilot, at least one risk-bearer pilot, and a published method.
    - **Series A:** enterprise revenue in the low single-digit millions growing fast, *or* lab revenue in the tens of millions annualized; evidence the score predicts incidents; a standard or consortium starting to form.
13. **Exit story.** Plausible acquirers: APM vendors (Dynatrace bought Arize), security incumbents, Arena, AIUC-type insurers, labs. Or the standard-setter path (AIUC-1, UL).

---

## 9. Strongest likely VC objections to the say-do-gap thesis, and the best rebuttals

| # | Objection | Best rebuttal (with evidence) |
|---|---|---|
| O1 | **"Arena already does this. Deceptive Completion launched in October."** | Arena measures **models** in **its harness** on **its users' sessions**. Enterprises need the score of *their* agent system (model, harness, tools, permissions, data) on *their* traffic, continuously and privately. A CISO's question is about their own agents, which "run on employee devices with the user's own permissions" ([a16z](https://a16z.com/the-new-security-agenda/)). Arena's own HarnessTax research shows the harness changes outcomes (sibling file 02). Positioning: Arena is the index; TQ is the credit bureau for individual deployments. Arena is a possible data partner or acquirer. |
| O2 | **"It's a feature. LangSmith, Braintrust or Raindrop will ship a claim-check evaluator."** | (a) They are paid by the deployer, and "When vendors grade their own homework, buyers need someone they can trust" ([a16z](https://a16z.com/announcement/investing-in-vals/)). (b) Judge-based checks are biased (+70% self-preference, [Arena](https://arena.ai/blog/llm-judge-self-preference)); TQ grounds claims in trace evidence. (c) Norms need data pooled across deployments, which single-tenant trace lakes are not built to do. Partner with them as data furnishers instead of competing as a trace store. |
| O3 | **"Labs will fix honesty in the model, so the gap closes."** | Air Street: "we cannot assume a model's written reasoning reveals what it is doing," and "Oversight needs to follow what agents actually do" ([stateof.ai](https://www.stateof.ai/)). Goodfire found reward hacking in 50–96% of rollouts in capable open models ([case study](https://www.primeintellect.ai/case-study/goodfire)). Wing: "As models improve, verification gets harder, not easier." Deployments mix models and harnesses, so a better model in a bad harness still misreports. Labs also need the failure data to fix it, which TQ can sell them. |
| O4 | **"Labs will build honesty environments in-house."** | Labs can't see enterprise production. Real deployment data "is the thing labs can't generate themselves" ([Arize](https://arize.com/blog/post-training-on-your-own-traces/)). Human-built environments are "gameable by construction"; the durable signal comes from the world ([Brian Zhan](https://icml.cc/virtual/2026/78363)). SF Data's revenue shows labs pay for real traces. TQ sells *verified* real-world failures, not synthetic tasks. |
| O5 | **"'Label-free' is a myth. Ground truth for what the agent did is incomplete."** | Start where the trace *is* ground truth: coding (tests run, diffs, exit codes), SQL and data, computer use with state diffs. Menlo notes "compilers check whether code builds, and tests check whether it behaves as expected" ([Menlo](https://menlovc.com/perspective/2026-the-state-of-enterprise-ai/)). Publish coverage explicitly and widen it over time. |
| O6 | **"Enterprises won't share traces with a third party."** | Score in the customer's VPC and export only derived statistics, as credit bureaus hold scores rather than ledgers. Enterprises already sell traces (SF Data's model), so sharing derived signal is a smaller ask. The incentive is real: certification turned "a procurement blocker into a competitive differentiator" ([AIUC/Intercom](https://aiuc.com/research/research/case-study-how-intercom-built-enterprise-trust-for-customer-facing-ai-agents)). |
| O7 | **"Who pays for a score? FICO took decades, and this is a two-sided cold start."** | Sell direct value before the network exists: say-do audits for coding-agent fleets, a data feed for underwriters (AIUC's catastrophe model has no measured frequencies), and honesty-failure data for labs. Menlo counts $15.3B spent on training inputs and evals. The norm forms from the aggregate later. |
| O8 | **"Goodhart: once TQ matters, it gets gamed."** | It is measured continuously on live traffic, not on a static test that models can recognize ([Arena](https://arena.ai/blog/series-b)). Verifiers rotate and some stay hidden, as credit scoring keeps parts of its model private. Grounding in traces makes gaming costlier than gaming a self-report. |
| O9 | **"Too early. Few agents act autonomously."** | 36% of CISOs already allow autonomous low-risk actions and 60% expect to within a year ([a16z](https://a16z.com/the-new-security-agenda/)). Liability rules are forming: Air Street predicts Visa/Mastercard agent-dispute rules, and Menlo expects audit-log demands. "Merchants will keep blocking agents at the firewall" until agents carry credit-score-like credentials ([a16z crypto](https://a16z.com/newsletter/big-ideas-2026-part-3/)). |
| O10 | **"No moat. Anyone can prompt a model to compare claims with logs."** | Moats are (1) the largest labeled corpus of real say-do failures, (2) calibration and norms that improve with every deployer, (3) adoption as a standard by insurers and buyers (the UL/AIUC-1 path), and (4) published research credibility. |
| O11 | **"Safety and evals companies have bad exits."** | Exits are bad for *generic* judge and red-team tools (Haize, Virtue AI). Category-defining measurement layers price well: Arena at $3.1B, Arize at $915M to Dynatrace (per sibling file 02). TQ aims to be the measurement standard, not a tool. |
| O12 | **"Your best investors are conflicted."** | True for Lightspeed and Khosla (Arena), Felicis (Arena) and partly a16z. Target the less conflicted firms in §10, and position TQ as a complement: a data furnisher to AIUC and a neutral layer above trace platforms. |

---

## 10. The 10 most likely lead investors

Ranking weighs four things: published thesis fit, stage fit, recent leads in adjacent categories, and portfolio conflict.

| Rank | Firm (partner) | Why | Conflict | Pitch angle |
|---|---|---|---|---|
| 1 | **Greylock (Jason Risch; also Shreya Shekhar)** | Risch's Sep 2026 post asks for a runtime system that knows whether an agent "is still doing what it was originally asked to do" and calls agent intent "one of the most interesting open problems in enterprise security today." Greylock leads seed and Series A. | Braintrust (moderate) | "Intent fidelity" plus claim verification for CISOs; Braintrust as a data source. |
| 2 | **a16z (Jennifer Li; also Martin Casado and Marco Mascorro)** | Led or backed Preference Model (reward hacking), Vals ("independent scorekeeper"), Deeptune, Probably and Braintrust. It has the most active trust and lab-data appetite and tolerates adjacent bets. | High: Vals, Arena, Braintrust | Lab-facing real-world honesty-failure data plus the deployment-level score. Don't pitch "another scorekeeper." |
| 3 | **Wing VC (Chris Zeoli)** | "verification—not models—the true bottleneck to automation"; co-led Gray Swan and Bespoke Labs; invested in Goodfire. | Moderate | Verification layer for deployed agents; an environment factory fed by real failures. |
| 4 | **Conviction (Sarah Guo)** | Its published ideas "Pay-for-Correctness" and "The Living Risk Model" are TQ's two halves: attestations and continuous underwriting. Leads seeds. | Trajectory (low-moderate) | "We are Pay-for-Correctness for agents." |
| 5 | **Ribbit Capital** (partner **UNVERIFIED**) | Led AIUC's Series A on "standards, audits and insurance." Scoring and insurance are its native thesis; the telematics analogy fits. | AIUC (moderate, but complementary) | Continuous, measured agent-risk data that AIUC-1 and its catastrophe model lack. |
| 6 | **Amplify Partners (Sarah Catanzaro)** | Co-led Taste ("operationalizing judgment," eval environments sold to labs); strong verification culture (deterministic simulation testing, Antithesis); the AI Engineering Report shows hallucinations are the top pain. | Low (LangChain link **UNVERIFIED**) | Technical-founder seed: the claim-verification engine and the honesty corpus. |
| 7 | **Sequoia (Sonya Huang; also Shaun Maguire)** | Own Your Intelligence and live feedback loops; pushes publishing; led Trajectory and Irregular. | Trajectory (moderate) | The independent certification layer that "own your intelligence" companies need to sell to regulated buyers. |
| 8 | **Striker Venture Partners (Brian Zhan)** | Public anti-thesis on human-built environments; "The durable signal comes from the world itself." | Unknown, likely low | Production traces as world feedback; verified real-world failures. |
| 9 | **General Catalyst (Quentin Clark; also Hemant Taneja)** | Proximal seed ("tasks and verification at scale," $300M valuation); "era of low trust"; Mercor investor. | Mercor (moderate) | Verification at scale, sold to labs and to enterprises in regulated industries. |
| 10 | **SignalFire (Ryan Wexler)** | "Save the trace": traces as assets for governance, audit and training; invests at seed and Series A. | Unknown, likely low | Seed lead for "governance and audit from traces." |

**Alternates:**
- Index (Vlad Loktev and Eryk Dobrushkin): proving grounds; Intelligence is a conflict.
- Felicis (Nancy Wang, agent control loop): Arena is a conflict.
- Menlo (Goodfire lead; audit-log prediction).
- Radical (Prime Intellect lead).
- Accel (Probably co-lead).
- Redpoint (Irregular).
- Theory (Tunguz).
- YC (Jon Xu) for pre-seed.

**Probably can't lead because of conflicts:** Lightspeed (Bucky Moore; Arena and Raindrop) and Khosla (Arena; reportedly SF Data). They are still worth meeting for signal.

---

## 11. Gaps, UNVERIFIED items and next steps

**UNVERIFIED:**
- SF Data's investors and round: the "$30M seed led by Khosla" claim, and the $100M run-rate.
- LMArena's seed leads.
- Braintrust's Series A lead.
- Haize Labs' funding history.
- Surge's 2026 round status.
- NFDG's current activity.
- Partner names for Ribbit (AIUC), Khosla and Lightspeed (Arena), Radical (Prime Intellect), ICONIQ (Braintrust), CapitalG (LangChain), Accel (Probably), Benchmark (Mercor A) and Menlo (Goodfire A).
- YC's Spring and Fall 2026 RFS lists.
- Whether Bessemer has published a State of AI 2026, and whether a16z has published Big Ideas 2027.
- Whether Amplify is a LangChain investor.
- Other AI insurers (Armilla, Munich Re aiSure, Testudo).
- The claim that labs left Scale over neutrality after Meta's investment.

**Not found:** an explicit, published VC quote saying "evals are a feature, not a company." The objection exists in founder conversations and is supported by M&A patterns, but I can't attribute it.

**Next steps (search budget permitting):**
1. Arena's private or enterprise evaluation roadmap, plus the full Alignment Index method page.
2. Whether Raindrop, Braintrust or LangSmith already ship claim verification or peer benchmarks.
3. AIUC's roadmap for continuous monitoring, and whether it buys third-party data.
4. Partner names for the Arena, AIUC and Trajectory rounds.
5. Khosla's and Ribbit's public writing on AI trust and insurance.
6. No Priors, Unsupervised Learning and Training Data episodes on evals and RL environments in H2 2026.
