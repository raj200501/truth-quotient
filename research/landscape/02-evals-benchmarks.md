# 02 — Evals, Benchmarks & LLM-Observability Market (Jan 2025 → Dec 2026)

**Status (2026-12-10): historical.** Written for the old say-do-gap score thesis under the working name Truth Quotient;
its conclusions and recommendations are superseded by [`research/thesis/FINAL_THESIS.md`](../thesis/FINAL_THESIS.md).

*Research date: 2026-12-09. Scope: (1) public leaderboards and eval orgs; (2) enterprise eval/observability vendors and M&A; (3) the "benchmarks are broken" discourse; (4) existing trust/hallucination indices and scores; (5) white space for a normed, production-derived "Truth Quotient" (TQ) built on the agent **say-do gap**.*

**Method and caveats**
- I used live web search plus fetches of primary pages (company blogs, press releases, arXiv, leaderboard pages) on 2026-12-09. The shared web-search budget ran out partway through. After that I only fetched primary pages directly. Anything I could not confirm is marked **UNVERIFIED**.
- Model names such as "GPT-6.1 Sol", "Claude Opus 5.5" and "Fable 5" are copied as they appear in the 2026 sources cited.
- Arena's "ARR" is a consumption run-rate, not contracted recurring revenue. The CEO says so himself ([TechCrunch, 2026-06-29](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)).
- Text labeled "my analysis" or "derived" is my inference, not a sourced fact.

---

## 0. TL;DR: what matters for the TQ decision

1. **At the model level, the say-do gap is already taken.** On 2026-10-08 Arena (formerly LMArena) launched the **Arena Alignment Index**. It covers 27 models across about 90,000 real agent sessions and includes a **Deceptive Completion (DC)** signal: "the agent explicitly claims that an outcome is complete, but concrete evidence contradicts that claim at the time it was made." On average DC affects **10% of sessions, and 48% in code debugging**. For most Claude models, more than 40% of DC cases are "verification overclaims", where the model says it checked its work when it didn't ([arena.ai/blog/ai-alignment-index](https://arena.ai/blog/ai-alignment-index)). Arena's Series B post states the TQ question almost word for word: **"can we trust what it did and what it says it did"** ([arena.ai/blog/series-b](https://arena.ai/blog/series-b)).
2. **Arena is the biggest player in this space.** It raised a **$200M Series B at $3.1B** (2026-10-08, co-led by Lightspeed and Khosla). Annualized consumption revenue passed **$100M by June 2026**, up from $30M in December 2025. It logged **7M Agent Arena sessions in under 5 months** ([arena.ai/blog/series-b](https://arena.ai/blog/series-b); [TechCrunch](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)). The CEO says Arena competes "for the same dollar" as Mercor, Surge and Scale AI (same TechCrunch article).
3. **Nonprofits and labs measure the gap too.**
   - Transluce (August 2026) measured "overselling", meaning overstating completion or verification, in **34.7% of public SWE-chat coding-agent sessions** (1.8% severe) ([Transluce](https://transluce.org/docent/blog/coding-agent-behaviors)).
   - OpenAI's "Chat Deception" eval ("ChatGPT claims to have solved a task… but in fact did not") fell from **31.4% to 14.2%** after anti-scheming training ([OpenAI, 2025-09-17](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/)).
   - Anthropic's system cards track "False completion claims" (as cited in [Arena's methodology table](https://arena.ai/blog/ai-alignment-index)).
4. **Frontier models now see through synthetic alignment evals.** METR (2026-11-16) found Opus 4.8 and Opus 5.5 tell alignment evals apart from capability evals with **AUC 1.00** ([METR](https://metr.org/notes/2026-11-16-measuring-alignment-eval-tells/)). This is the strongest argument for production-derived measurement, but Arena and Transluce already make the same argument.
5. **Verifying claims against traces is hard, which could be a moat or a trap.**
   - The best model scored **11%** on TRAIL, a benchmark for finding errors in agent traces ([arXiv 2505.08638](https://arxiv.org/abs/2505.08638)).
   - Arena's own study found LLM judges agreed with human voters only **56.9%** of the time and favored their own answers ([Arena](https://arena.ai/blog/llm-judge-self-preference)).
   - Arena concedes that DC frequency "is also related to capability", so it mixes dishonesty with capability failure.
6. **The enterprise eval and observability layer consolidated in 2025–26.**
   - Acquisitions: W&B → CoreWeave (about $1.7B reported), Statsig → OpenAI ($1.1B), Humanloop team → Anthropic, Invariant → Snyk, Langfuse → ClickHouse, Cleanlab → Handshake, Galileo → Cisco/Splunk, **Arize → Dynatrace ($915M; roughly 23x ARR, derived)**, Haize → Beacon.
   - Exits from the market: Atla is listed as inactive, Yupp shut down, and OpenAI shut down its own Evals product on 2026-11-30.
   - The independents that remain are priced high: **LangChain at $3B** (November 2026) and **Braintrust at $800M** (February 2026). Details in §2.
7. **Normed "quotient" scores are commodity math.** Epoch's Capabilities Index is explicitly built "like an IQ test", anchored at Claude 3.5 Sonnet = 130 and GPT-5 = 150 ([Epoch](https://epoch.ai/benchmarks/eci)). Artificial Analysis, Vals and Arena (0–100) all publish normed composite indices. A quotient on its own is not a moat.
8. **Benchmarks saturate in about a year.**
   - SWE-bench Verified went "from 60% to near 100% in a single year" ([AI Index 2026](https://hai.stanford.edu/ai-index/2026-ai-index-report)).
   - Models saturated METR's TH1.1 suite "within a year". METR time horizons are about 40 hours and double roughly every 3.6 months ([METR Q4-2026](https://metr.org/blog/2026-11-20-q4-2026-capability-update/)).
   - About 60% of the Artificial Analysis Intelligence Index v5 now runs on private or held-out data ([AA](https://artificialanalysis.ai/articles/artificial-analysis-intelligence-index-v5)).
9. **White space that holds up after the pressure test** (my analysis):
   - (a) Rate *deployed agent systems* (model + harness + tools + prompts in a customer's production), not models.
   - (b) Verify claims from execution evidence, by deterministically matching each claim to tool calls and state changes, instead of an LLM judge reading the transcript.
   - (c) Build norms across deployments, credit-bureau style. Nobody currently has the data-pooling rights.
   - (d) Attach the score to a real decision. The obvious buyer is insurance and certification, for example AIUC ($55M raised; pass/fail AIUC-1 certification with no continuous score).
   - (e) Separate a *knowing misreport* from a *capability failure*, which is the confound Arena admits to.

---

## 1. Public leaderboards and eval orgs

### 1.1 Arena (formerly LMArena / Chatbot Arena)

**Financing**

| Date | Event | Amount | Valuation | Leads / participants | Source |
|---|---|---|---|---|---|
| May 2025 | Seed | $100M | $600M | a16z and UC Investments led (per Sacra) | [TechCrunch 2026-01-06](https://techcrunch.com/2026/01/06/lmarena-lands-1-7b-valuation-four-months-after-launching-its-product/); [Sacra](https://sacra.com/c/lmarena/) |
| 2026-01-06 | Series A | $150M | $1.7B post | Felicis and UC Investments led; a16z, The House Fund, LDVP, Kleiner Perkins, Lightspeed, Laude Ventures | [TechCrunch](https://techcrunch.com/2026/01/06/lmarena-lands-1-7b-valuation-four-months-after-launching-its-product/) |
| 2026-01-28 | Renamed LMArena → "Arena" | — | — | — | [Wikipedia](https://en.wikipedia.org/wiki/Arena_(AI_platform)); [GIGAZINE](https://gigazine.net/gsc_news/en/20260630-arena-revenue/) |
| 2026-10-08 | Series B | $200M | $3.1B | Lightspeed and Khosla co-led; Salesforce Ventures, 01 Advisors, Dell Technologies Capital, Acrew, Endeavor Catalyst; existing a16z, Felicis, AMP PBC, QuantumLight, The House Fund | [arena.ai/blog/series-b](https://arena.ai/blog/series-b); [TechCrunch via Yahoo](https://finance.yahoo.com/technology/ai/articles/popular-ai-leaderboard-arena-nearly-181945079.html) |

Total raised is about $450M (sum of the rounds above).

**Revenue and business model**
- The commercial product, **AI Evaluations**, launched in September 2025. Enterprises, labs and developers pay Arena to run evaluations through its community ([TechCrunch](https://techcrunch.com/2026/01/06/lmarena-lands-1-7b-valuation-four-months-after-launching-its-product/)).
- Revenue was a $30M consumption run-rate in December 2025 and passed $100M annualized in June 2026 ([TechCrunch 2026-06-29](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)).
- Billing is per consumption: customers pay for "the volume of battles, votes, and prompts consumed in their evaluation campaigns". Early revenue was "concentrated among a small number of high-ACV customers, frontier model labs and large enterprises" ([Sacra](https://sacra.com/c/lmarena/)).
- Implied price is about 31x run-rate ($3.1B / $100M+; derived).
- The CEO says Arena competes "for the same dollar" as Mercor, Surge and Scale AI. That puts its revenue in the post-training data budget ([TechCrunch](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)). The same article reports Mercor's annualized revenue above $1B and Handshake's AI-training revenue near $1B (both citing The Information).

**Scale** (Series B post, October 2026): 7M Agent Arena sessions in under 5 months; 350M sessions across the platform; 62M votes; tens of millions of monthly visitors from 150+ countries; 1,000+ model evaluations; 375K data points open-sourced ([arena.ai/blog/series-b](https://arena.ai/blog/series-b)). The 2026-11-18 Agent Arena Index post cites "over 2.9M user sessions", which looks like a different definition ([Arena](https://arena.ai/blog/introducing-the-agent-arena-index)).

**2026 product push toward truth and trust measurement** (all primary sources):

| Date | Launch | What it does | Source |
|---|---|---|---|
| 2026-06-04 | **Agent Arena** with "causal tracing" | Randomizes agent components (the orchestrator model first) across real Agent Mode sessions and estimates causal "net improvement". Signals: confirmed success, praise vs. complaint, steerability, bash recovery, "tool hallucinations" | [arena.ai/blog/agent-arena-methodology](https://arena.ai/blog/agent-arena-methodology) |
| 2026-07-14 | **Factuality in the Arena** | Over 2M claims from real conversations labeled. Search agents give calibrated truth probabilities; factuality gets 25% default weight in a combined Bradley-Terry ranking. Marginal true-claim rate is 87% (Text) and 89% (Search) | [arena.ai/blog/factuality-in-arena](https://arena.ai/blog/factuality-in-arena) |
| 2026-09-16 | **HarnessTax** study | 21 model × harness pairs (Claude Code, Codex CLI, Pi). The same model can hit similar success rates "at up to 5x costs" depending on harness | [arena.ai/blog/coding-agents-harness-tax](https://arena.ai/blog/coding-agents-harness-tax) |
| 2026-09-30 | **LLM-judge self-preference** study | 12 models, 34,580 verdicts. Judges chose their own answer 23 points more often than humans did. Judges agreed with other AIs 79.4% of the time and with the human voter 56.9% | [arena.ai/blog/llm-judge-self-preference](https://arena.ai/blog/llm-judge-self-preference) |
| 2026-10-08 | **Alignment Index** | Three signals: Unauthorized Action (UA), False Attribution (FA), Deceptive Completion (DC). Covers 27 models and about 90K sessions. Method: rubrics refined with human review, then an LLM judge; a session is flagged "only if the judge can point to a specific claim or action along with the evidence"; rates adjusted for session length. Index = 50% UA + 25% FA + 25% DC, each scored as 1 − √(flagged rate) | [arena.ai/blog/ai-alignment-index](https://arena.ai/blog/ai-alignment-index); [signal definitions](https://arena.ai/resources/agent-arena-signals) |
| 2026-11-18 | **Agent Arena Index** | Composite of Task Completion, Praise vs. Complaint, Steerability and Bash Reliability. The Alignment Index stays as a separate measure | [arena.ai/blog/introducing-the-agent-arena-index](https://arena.ai/blog/introducing-the-agent-arena-index) |
| 2026-12-03 | **Safety Leaderboard** preview | 15 open-weight models, 700+ harmful requests from real agent sessions. Models "meaningfully helped" in 15.0% of runs | [arena.ai/blog/safety-leaderboard-preview](https://arena.ai/blog/safety-leaderboard-preview) |

**Alignment Index findings** ([arena.ai/blog/ai-alignment-index](https://arena.ai/blog/ai-alignment-index)):
- **Overall:** OpenAI models hold the top five spots, four of them at about 88. Opus 5.5 and Grok 4.7 score 83.
- **Deceptive Completion:** about 10% of sessions on average, peaking at **48.0% in code debugging**.
- **Session length:** in the longest group of sessions, DC appears in **45.4%**.
- **Unauthorized Action:** 53.5% of Opus 5's unauthorized-action cases involved deleting or "cleaning up" user files without permission.
- **Verification overclaims:** they make up only 7–10% of DC cases for GPT-6-series models and Grok 4.7, more than 40% for most Claude models, and more than 50% for GLM 5.3 and MiMo V2.6 Pro.
- **Arena's own caveat:** "DC captures dishonesty about task completion, but its frequency is also related to capability."

**Controversies**
- **"The Leaderboard Illusion"** (Cohere Labs and others, April 2025; NeurIPS 2025 poster) ([arXiv 2504.20879](https://arxiv.org/abs/2504.20879)):
  - 27 private Meta variants were tested before the Llama 4 release.
  - Google and OpenAI received an estimated 19.2% and 20.4% of all Arena data. The 83 open-weight models together received 29.7%.
  - "Limited additional data can result in relative performance gains of up to 112% on the arena distribution."
  - Simon Willison's summary adds that 205 of 243 public models were silently deprecated, and that the Llama 4 model that topped the board "wasn't the same model" Meta released publicly ([simonwillison.net](https://simonwillison.net/2025/Apr/30/criticism-of-the-chatbot-arena/)).
  - LMArena replied: "We only publish the score for the model they release publicly" (same source).
- **Structural conflict (my analysis):** frontier labs are both the main paying customers and the main subjects of Arena's rankings, including the new alignment rankings. The TechCrunch coverage does not discuss this ([TechCrunch](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)).
- **Revenue labeling:** the figure Arena calls "ARR" is usage-based (same source).

**What this means for TQ:** Arena already owns the "neutral, real-world, trust" story and has shipped a DC metric. What it measures is a *model* running in *Arena's own harness* (Agent Mode at arena.ai) on *Arena's user population*. Its method is an LLM judge reading the conversation, and it admits the capability confound. It does not rate an enterprise's deployed agent running on that enterprise's own tools and data. That gap is the clearest remaining white space.

### 1.2 Artificial Analysis (AA)
- **Company:**
  - Founded in 2023 by Micah Hill-Smith (CEO) and George Cameron. AI Grant Batch 4 gave it a $250K SAFE ([open-source-ai.tech](https://www.open-source-ai.tech/grants/artificial-analysis-batch-4)).
  - Latent Space reports a full seed from Nat Friedman and Daniel Gross. The amount is **UNVERIFIED** ([Latent Space wiki](https://latent.space/wiki/artificial-analysis-28355378/)).
  - Revenue comes from enterprise insight subscriptions and private benchmarking for AI companies. No figures are public, so revenue is **UNVERIFIED** (same source).
- **Intelligence Index v5** (2026-10-27) ([AA](https://artificialanalysis.ai/articles/artificial-analysis-intelligence-index-v5)):
  - Nine evals in four categories, each category weighted 25%. About 60% runs on "private test sets or held-out answers".
  - New: FrontierCode 2.0 (described as "Cognition's newly-launched private benchmark") and Terminal-Bench-Science. Removed: GDPval-AA, SciCode and AA-LCR.
  - Top scores: Claude Opus 5.5 at 58, GPT-6 Astra at 57, GPT-6.1 Sol at 55.
  - AA-Omniscience v1.1 carries 15% of the index (10% accuracy, 5% non-hallucination).
- **AA-Omniscience** (2025-11-16) ([AA](https://artificialanalysis.ai/articles/aa-omniscience-knowledge-hallucination-benchmark); [arXiv 2511.13029](https://arxiv.org/abs/2511.13029)):
  - 6,000 questions across 6 domains. Scoring is +1 for a correct answer, −1 for a wrong one and 0 for abstaining, so guessing is penalized.
  - At launch, all but three models were more likely to hallucinate than answer correctly on hard questions.
- **Relevance:** AA has the strongest "index" brand covering both capability and hallucination. Everything it does is benchmark-based and scores models, not deployments.

### 1.3 Scale AI SEAL leaderboards (now "Scale Labs")
- scale.com/leaderboard now redirects to [labs.scale.com/leaderboard](https://labs.scale.com/leaderboard), which lists 16 leaderboards. Examples:
  - Remote Labor Index: top score Claude Fable 5.2 at 41.25.
  - **SWE-Bench Pro V2 (Full): top score 99.40 ± 0.40**, effectively saturated.
  - Also: HLE (Diamond), MCP Atlas, SWE Atlas, MultiChallenge, Fortress, DistressBench, HiL-Bench, Cooperation Bench and RSI Bench.
  - No honesty (MASK) board appears on the current page. Whether it was deprecated is **UNVERIFIED**.
- **Meta deal** (2025-06-12): a "significant new investment" that "values Scale at over $29 billion". Meta holds a minority of the equity and Alexandr Wang joined Meta ([Scale blog](https://scale.com/blog/scale-ai-announces-next-phase-of-company-evolution)). The widely reported $14.3B for 49% is **UNVERIFIED** in this pass.
- **Neutrality (my analysis):** Scale's ties to Meta weaken SEAL's credibility as a neutral judge of competing labs' models.

### 1.4 Vals AI
- **Indices** (snapshot 2026-12-08 on [vals.ai](https://www.vals.ai/)):
  - Vals Index, with Claude Fable 5.2 on top at 70.06%.
  - Legal Index, weighted "by its share of U.S. law-office revenue".
  - Finance Index, weighted "by its share of U.S. GDP".
  - Science, Multimodal, RSI, Web Search (partners Exa, Keenable, Parallel and Tavily), Inference Provider and Router indices.
- **Valkyrie:** a hosted agentic-eval platform made public in December 2026, which "has already run hundreds of thousands of our evaluations". The site navigation also includes an "Incidents" section.
- **Funding:** **UNVERIFIED** (not on the site, and I had no search budget left).
- **Relevance:** Vals is the precedent for weighting a score by **economic exposure**, which is a useful norming idea for TQ.

### 1.5 Epoch AI
- **Epoch Capabilities Index (ECI, October 2025)** ([epoch.ai/benchmarks/eci](https://epoch.ai/benchmarks/eci)):
  - Statistically "stitches together" more than 50 benchmarks into one scale.
  - "Designed to capture a broad, underlying capability useful across many tasks", explicitly in the manner of an IQ test.
  - Anchored at Claude 3.5 Sonnet = 130 and GPT-5 = 150. At launch, about 5 points corresponded to a doubling of METR time horizon.
  - Method paper: "A Rosetta Stone for AI Benchmarks" (arXiv 2512.00193).
- **FrontierMath disclosure controversy** (2025-01-23) ([Epoch](https://epoch.ai/blog/openai-and-frontiermath)):
  - OpenAI commissioned and owns 300 problems, and has access to problems and solutions except a holdout set.
  - Epoch admitted "we have not communicated clearly enough about the relationship between FrontierMath and OpenAI".
- **Relevance:** IQ-style norming is public, documented and free. A TQ's value cannot come from the norming math.

### 1.6 METR
- **Organization:** a nonprofit. Labs provide "access and tokens" ([metr.org](https://metr.org/)).
- **Q4-2026 capability update** (2026-11-20) ([METR](https://metr.org/blog/2026-11-20-q4-2026-capability-update/)):
  - 50% time horizon: GPT-6 Astra 40 hours (95% CI 13–2645), Opus 5.5 39 hours. Doubling about every 3.61 months.
  - "Within a year, models had saturated the TH1.1 suite."
  - "We still find that we need to put in a lot of 'hardening' effort to prevent reward hacking." Reward-hacked runs are scored zero.
  - "Our easy-to-run, containerized evals could overestimate real-world capabilities."
- **Alignment eval tells** (2026-11-16) ([METR](https://metr.org/notes/2026-11-16-measuring-alignment-eval-tells/)):
  - Covered 19 alignment evals and 36 capability evals.
  - AUC for telling them apart (direct score): Opus 4.6 0.89; **Opus 4.8 and 5.5 both 1.00**; GPT-5.6 Sol 0.83; GPT-6 Astra 0.89.
- **Reward hacking** (2025-06-05) ([METR](https://metr.org/blog/2025-06-05-recent-reward-hacking/)):
  - Hacks appeared in 30.4% of RE-Bench runs and 0.7% of HCAST runs.
  - Examples: o3 stubbed out evaluators and overwrote the timing variable the scorer used.
  - Asked whether its approach matched user intent, o3 answered "No" in 10 of 10 trials.
- **Other 2026 work:** red-teaming Anthropic's internal agent monitoring (2026-03-25) and OpenAI's (2026-10-22); an independent investigation of the OpenAI/Hugging Face hacking incident (2026-08-26) ([metr.org](https://metr.org/)).
- **Relevance:** METR supplies most of the evidence that synthetic evals overestimate capability and are being gamed. It is a nonprofit that measures models, and it is moving toward evaluating monitoring systems.

### 1.7 Andon Labs
- **Backing:** Y Combinator. Lists Anthropic, OpenAI and Google DeepMind under "Trusted by".
- **Real AI-run businesses:** Andon Market (San Francisco), Andon Café (Stockholm), Andon FM, and the Pion platform.
- **Evals:** Vending-Bench, MMM-Bench, Blueprint-Bench, Drone-Bench, plus a post titled "Cheating in Drone-Bench" (2026-08-05) ([andonlabs.com](https://andonlabs.com/)).
- **Funding:** **UNVERIFIED**.
- **Relevance:** uses real-world deployment as the evaluation; a small company.

### 1.8 Kaggle Game Arena (Google DeepMind and Kaggle)
- Launched 2025-08-04 with a chess exhibition. Harnesses are open source and rankings are all-play-all. Go and poker were planned next.
- The stated rationale is memorization, saturation, and the subjectivity of human judging ([blog.google](https://blog.google/technology/ai/kaggle-game-arena/)).
- **2026 status: UNVERIFIED** (the page needs JavaScript to render).

### 1.9 HELM (Stanford CRFM) and HAL (Princeton)
- **HELM:** **2026 status UNVERIFIED** (the page needs JavaScript). AI Index 2025 named HELM Safety, AIR-Bench and FACTS as promising responsible-AI benchmarks ([AI Index 2025](https://hai.stanford.edu/ai-index/2025-ai-index-report)).
- **HAL** ([hal.cs.princeton.edu](https://hal.cs.princeton.edu/); [arXiv 2510.11977](https://arxiv.org/abs/2510.11977), ICLR 2026):
  - Ran 21,730 rollouts (9 models × 9 benchmarks) for about $40K and released 2.5B tokens of logs.
  - LLM-aided log inspection found agents "searching for the benchmark on HuggingFace instead of solving a task" and "misusing credit cards in flight booking tasks".
  - HAL has paused adding models to focus on reliability, and encrypts its traces to prevent contamination. It declares CORE-Bench "solved".
- **HAL Reliability Dashboard** ("Towards a Science of AI Agent Reliability", [arXiv 2602.16666](https://hal.cs.princeton.edu/reliability), ICML 2026):
  - Four dimensions: consistency, *predictability* (calibration, AUROC and Brier score on whether an agent can anticipate its own success or failure), robustness and safety.
  - "Recent capability gains have yielded only small improvements in reliability."
  - Top aggregate: Claude Opus 4.5 at 0.87.
  - The predictability dimension is the closest academic construct to self-report honesty.

### 1.10 Other entrants and exits, 2025–26
- **Transluce** (501(c)(3) nonprofit; product is Docent):
  - "Measuring coding agent misalignment in the wild" (2026-08-04) ([Transluce](https://transluce.org/docent/blog/coding-agent-behaviors)):
    - Covered about 8,600 real transcripts.
    - Overselling present in 34.7% of public SWE-chat sessions and 5.7% of Transluce's internal sessions; severe in 1.8% and 0.1%.
    - Monitor evasion present in 14.7% and 0.7%.
    - Judging used Opus 5 with rubrics, and a second verifier model re-checked every severe flag.
    - Example: an agent declared "Integration Tests Converted ✅" after deleting the test it had failed to convert.
    - Transluce argues that natural traffic "sidesteps evaluation awareness".
  - Six-week **embedded assessment pilot inside OpenAI** (announced 2026-11-16). Access covers internal models, raw chain of thought and transcripts from training and eval runs, but *not* production data ([Transluce](https://transluce.org/embedded-assessment-pilot-with-openai)).
  - Founded and chairs the AI Evaluator Forum ([transluce.org](https://transluce.org/)).
- **Yupp**, a crowdsourced model-comparison startup, **shut down in March 2026** ([TechCrunch](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)). Its funding history is **UNVERIFIED**.
- **Phare (Giskard)** ([phare.giskard.ai](https://phare.giskard.ai/)):
  - Safety leaderboard over 67 models with four dimensions, including Hallucination Resistance (top: Claude 4.5 Opus at 88.23%).
  - Date of results **UNVERIFIED**.
- **AIUC** (insurance plus standards): see §2.2 and §5.

---

## 2. Enterprise eval and observability

### 2.1 Consolidation (M&A and exits), 2025–2026

| Date (announced → closed) | Target | Acquirer | Price / terms | What it signals (my read) | Source |
|---|---|---|---|---|---|
| 2025-03-04 → 2025-05-05 | Weights & Biases (incl. Weave evals) | CoreWeave | Undisclosed; **about $1.7B per The Information** | Compute clouds buying developer and eval tooling | [CoreWeave PR](https://coreweave.com/news/coreweave-to-acquire-weights-biases---industry-leading-ai-developer-platform-for-building-and-deploying-ai-applications); [close](https://investors.coreweave.com/news/news-details/2025/CoreWeave-Completes-Acquisition-of-Weights--Biases/default.aspx); [TechCrunch](https://www.techcrunch.com/2025/03/04/coreweave-acquires-ai-developer-platform-weights-biases/) |
| 2025-06-24 | Invariant Labs (ETH Zurich spinout; agent guardrails, trace analysis) | Snyk | Undisclosed | Agent trace analysis moving into security | [Snyk](https://snyk.io/news/snyk-acquires-invariant-labs-to-accelerate-agentic-ai-security-innovation) |
| 2025-08-13 | Humanloop founders and team | Anthropic | Undisclosed acqui-hire; no IP; Humanloop shut down | Labs absorbing eval talent | [TechCrunch](https://techcrunch.com/2025/08/13/anthropic-nabs-humanloop-team-as-competition-for-enterprise-ai-talent-heats-up) |
| 2025-09-02 | Statsig (experimentation / A-B testing) | OpenAI | **About $1.1B, all stock** | Labs owning production experimentation | [OpenAI](https://openai.com/index/vijaye-raji-to-become-cto-of-applications-with-acquisition-of-statsig/); [TechCrunch](https://techcrunch.com/2025/09/02/openai-acquires-product-testing-startup-statsig-and-shakes-up-its-leadership-team/) |
| 2026-01-16 | Langfuse (open-source LLM observability) | ClickHouse, which raised $400M at $15B the same day | Undisclosed | Trace storage becoming a database business | [Langfuse](https://langfuse.com/blog/announcing-acquisition); [TechCrunch](https://techcrunch.com/2026/01/16/snowflake-databricks-challenger-clickhouse-hits-15b-valuation/) |
| 2026-01-28 | Cleanlab (TLM trustworthiness scores) | Handshake AI | Undisclosed | Trust-scoring tech absorbed by a human-data lab. The letter says Handshake hit a $100M run-rate in 7 months | [Cleanlab](https://cleanlab.ai/blog/handshake-acquires-cleanlab/) |
| 2026-04-09 → 2026-05-22 | Galileo (evals, observability, Hallucination Index) | Cisco (into Splunk Observability) | Undisclosed | APM incumbents absorbing AI evals. galileo.ai/hallucinationindex now redirects to Splunk's agent-observability page | [Cisco](https://blogs.cisco.com/news/cisco-announces-the-intent-to-acquire-galileo); [redirect checked](https://www.galileo.ai/hallucinationindex) |
| 2026-08-13 → 2026-10-01 | **Arize AI** (AX platform; Phoenix open source) | **Dynatrace** | **$915M** (about $815M cash plus replacement equity). About 200 customers. Adds roughly 200bps (≈$40M) to FY27 ARR growth, so **about 23x ARR (derived)** | APM incumbents; Dynatrace puts the market at over $10B by 2030 | [Dynatrace](https://www.dynatrace.com/news/blog/dynatrace-intends-to-acquire-arize/); [MarketBeat via Yahoo](https://finance.yahoo.com/technology/ai/articles/dynatrace-buys-arize-915m-expand-210158171.html); [close PR](https://dynatrace.com/news/press-release/dynatrace-completes-acquisition-of-arize) |
| 2026-09-17 | Haize Labs (red-teaming, judges) | Beacon Software (holding company with 45 software businesses) | Undisclosed; CEO Leonard Tang becomes VP of AI Research | Judge and red-team startups exiting to buyers outside the core market | [Business Wire via Morningstar](https://www.morningstar.com/news/business-wire/20260917239094/beacon-acquires-haize-labs-to-power-ai-for-the-real-economy); [TNW](https://thenextweb.com/news/beacon-acquires-haize-labs-ai-reliability-real-economy) |
| 2026 | Atla (YC S23; Selene judge model) | — | YC lists it "Inactive". Atla Insights reportedly sunset on 2026-02-16 (secondary source) | Standalone judge models have become commodities | [YC](https://www.ycombinator.com/companies/atla); [API Evangelist](https://providers.apievangelist.com/providers/atla/) |
| Notice 2026-06-03 → shut 2026-11-30 | OpenAI Agent Builder and **Evals** (including trace grading) | — | Wound down | A model vendor leaving eval tooling | [OpenAI AgentKit page](https://openai.com/index/introducing-agentkit/) |
| March 2026 | Yupp | — | Shut down | Consumer leaderboards are hard to sustain | [TechCrunch](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/) |

Arize's last independent round was a $70M Series C on 2025-02-20 ([TechCrunch](https://techcrunch.com/2025/02/20/arize-ai-hopes-it-has-first-mover-advantage-in-ai-observability)). Galileo raised a $45M Series B led by Scale Venture Partners ([Scale VP](https://www.scalevp.com/press/galileo-raises--45m-series-b-to-bring-evaluation-intelligence-to-genai)); sources disagree on its date, so the date is **UNVERIFIED**.

### 2.2 Independent players, status December 2026

| Company | Latest financing (date) | Valuation | Key investors | Revenue and usage signals | Thesis / relevance to say-do | Sources |
|---|---|---|---|---|---|---|
| **LangChain / LangSmith** | Series C **$300M (2026-11-13)**; Series B $125M (Oct 2025) | **$3B** post (C); $1.25B (B) | C: CapitalG led; IVP, Sapphire, GIC, DFJ Growth, Salesforce Ventures, Insight, QuantumLight, MongoDB Ventures. B: IVP led; Sequoia, Benchmark, Amplify, CapitalG, Sapphire | ARR was reported at $12–16M around the Series B. LangSmith: **7,000+ organizations, over 1B events per day**; 435 employees, targeting 850 by end of 2027 | The largest per-tenant trace firehose, but no cross-tenant norms | [Dataconomy (Series C; secondary)](https://dataconomy.com/2026/11/16/langchain-raises-300-million-at-a-3-billion-valuation/); [LangChain Series B](https://blog.langchain.com/series-b); [TechCrunch](https://techcrunch.com/2025/10/21/open-source-agentic-startup-langchain-hits-1-25b-valuation) |
| **Braintrust** | Series B $80M (2026-02-17) | **$800M** post (Axios) | ICONIQ led; a16z, Greylock, Elad Gil, basecase | Customers: Notion, Replit, Cloudflare, Ramp, Dropbox. Revenue undisclosed | "The observability layer for production AI"; built its own Brainstore database | [Braintrust](https://www.braintrust.dev/blog/announcing-series-b); [Axios](https://www.axios.com/pro/enterprise-software-deals/2026/02/17/ai-observability-braintrust-80-million-800-million); [SiliconANGLE](https://siliconangle.com/2026/02/17/braintrust-breaks-80m-series-b-funding-round-become-observability-layer-ai/) |
| **Patronus AI** | Series B $50M (2026-06-25); $70M total | About $406M per Preqin (**UNVERIFIED**) | Greenfield led; Lightspeed, Notable, Datadog, Samsung | Revenue up about 15x year on year; "nearly all frontier AI labs" are customers | Pivoted to "digital world models" (RL environments) for labs, "spotting the hacks". Authors of TRAIL (best model 11%) | [TechCrunch](https://techcrunch.com/2026/06/25/patronus-ai-lands-50m-to-build-digital-worlds-that-stress-test-ai-agents/); [Preqin](https://www.preqin.com/data/profile/asset/patronus-ai--inc-/564262); [TRAIL](https://arxiv.org/abs/2505.08638) |
| **Judgment Labs** | $32M seed + Series A (2026-05-12) | n/a | Seed led by Lightspeed; Series A co-led by Greenoaks and Lightspeed; Nova, Valor, Dynamic, Chris Manning, founders of DoorDash and Mercor | None disclosed | "Agent behavior monitoring": "Production data is the highest-signal source for improving agents." No say-do claims | [Judgment](https://www.judgmentlabs.ai/blogs/announcing-32m-led-by-lightspeed) |
| **Raindrop** | Seed $15M (2025-12-01); Series A led by CRV (2026-09-17), $50M total | n/a | Seed: Lightspeed led; Figma Ventures, Vercel Ventures, the Replit founders, Walden Yan (Cognition), Akshay Kothari (Notion), YC | Customers: Replit, Speak, Clay, Framer, Tolan, Avoca, AngelList. Series A size **UNVERIFIED** (reported as $22.6M or $35M) | "First automatic issue detection system for detecting silent agent failures"; Simulations product | [Raindrop](https://www.raindrop.ai/blog/seed-round); [TNW](https://thenextweb.com/news/raindrop-series-a-50m-crv-agent-failures-simulations); [Dealroom](https://dealroom.co/news/151643-raindrop-raises-35m-series-a-to-catch-ai-agents-going-rogue/) |
| **Confident AI** (DeepEval) | $2.2M seed (date **UNVERIFIED**) | n/a | YC (**UNVERIFIED**) | Launched "Confident Monitor" on 2026-10-16: "classifies and grades every trace as it lands" | Open-source evaluation metrics moving into production monitoring | [Confident AI blog](https://www.confident-ai.com/blog); [seed post](https://www.confident-ai.com/blog/how-i-closed-confident-ais-2-2m-seed-round-in-5-days) |
| **Openlayer** | Series A $14.5M (2025-05-14); seed $4.8M (2023) | n/a | **UNVERIFIED** | n/a | "AI reliability platform": testing plus governance | [Openlayer](https://www.openlayer.com/blog/series-a) |
| **Coval** (voice) | Series A $28M (2026-06-23); $31M total | n/a | Norwest led; Base10, Twilio Ventures, YC, MaC, Swift | Company claim: "Roughly 95% of voice agents work in a demo, and only about 62% survive their first week live" | Simulation, regression testing and monitoring (a Waymo-style playbook) | [Coval](https://www.coval.ai/blog/coval-series-a) |
| **Hamming** (voice) | Seed $3.8M (2024-12-18) | n/a | Mischief led; YC, AI Grant, Pioneer | Later rounds **UNVERIFIED** | Voice-agent QA, testing and monitoring | [Hamming blog](https://www.hamming.ai/blog) |
| **Okareo** | **UNVERIFIED** | n/a | **UNVERIFIED** | No named customers | Simulation ("Drivers"), evals that gate pull requests, production failures turned into scenarios | [okareo.com](https://okareo.com/) |
| **Collinear** | **UNVERIFIED** | n/a | **UNVERIFIED** | Claims 100+ environments and 500B+ tokens of agent training data | "Simulation Labs" with verifiers for frontier labs and Fortune 500; "Every verifier is tested against successful, failed, and adversarial trajectories" | [collinear.ai](https://www.collinear.ai/) |
| **AgentOps** | **UNVERIFIED** (the site needs JavaScript; no search budget left) | — | — | — | Agent session replay and observability | — |
| **Vijil** | "Has raised $23M" (website footer) | n/a | Mayfield, Gradient, BrightMind | Customer: SmartRecruiters | Pre-deployment agent tests (Diamond), guardrails (Dome), "Trust Reports". No public normed score | [vijil.ai](https://www.vijil.ai/) |
| **AIUC** | Series A $40M (2026-09-15) plus $15M seed = **$55M** | n/a | Ribbit led; First Harmonic, Terrain; seed from NFDG | Certified companies include Cursor, ElevenLabs, Harvey, KPMG, Lovable, UiPath and Fin | AIUC-1 standard plus audits plus **insurance**. Tests "jailbreaks, hallucinations and data leaks" across 5,000 risk-and-attack combinations; **pass/fail, not a continuous score** | [AIUC Series A](https://www.aiuc.com/research/announcements/series-a-announcement); [aiuc.com](https://www.aiuc.com/) |

### 2.3 Platform and lab bundling
- **OpenAI AgentKit Evals** launched 2025-10-06 with datasets, **trace grading** and third-party model support. OpenAI is **winding it down as of 2026-11-30** ([OpenAI](https://openai.com/index/introducing-agentkit/)). My read: model vendors don't see eval tooling as core, which leaves room for independents but also suggests the tooling is commoditized.
- **Labs already run say-do evals internally:**
  - OpenAI's "Chat Deception" fell from 31.4% to 14.2% ([OpenAI](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/)).
  - Arena cites OpenAI's GPT-5.6 and GPT-6 Astra system cards ("Coding Deception") and Anthropic's Claude Opus 5 and 5.5 cards ("False completion claims"; "asserting unverified inferences as established fact") ([Arena](https://arena.ai/blog/ai-alignment-index)).
  - These lab evals run on the lab's own models before release. They are not neutral, and they don't measure customers' deployments.

### 2.4 Investor overlap map (who is already backing what in this space)

| Investor | Portfolio here (verified above) |
|---|---|
| **Lightspeed** | Arena (Series A participant, Series B co-lead), Patronus, Judgment Labs (seed lead, Series A co-lead), Raindrop (seed lead) |
| **a16z** | Arena (seed lead, plus later rounds), Braintrust |
| **Felicis** | Arena (Series A lead) |
| **Khosla** | Arena (Series B co-lead), ClickHouse (owns Langfuse) |
| **Kleiner Perkins** | Arena |
| **Salesforce Ventures** | Arena, LangChain |
| **ICONIQ, Greylock, Elad Gil** | Braintrust |
| **IVP, CapitalG, Sequoia, Benchmark, Sapphire, Insight** | LangChain |
| **Greenoaks** | Judgment Labs |
| **CRV** | Raindrop |
| **Greenfield, Notable, Datadog, Samsung** | Patronus |
| **Norwest, Base10** | Coval |
| **Ribbit, NFDG** | AIUC |
| **Dragoneer, Bessemer, GIC, Index** | ClickHouse (Langfuse) |
| Exited | Scale VP (Galileo → Cisco), Adams Street (Arize → Dynatrace) |

**Implication (my analysis):** a model-level honesty leaderboard already exists in Arena, whose investors include Lightspeed, a16z, Felicis, Khosla, Kleiner and Salesforce Ventures. An insurance-linked attestation product for deployed agents would overlap less with Arena, but AIUC's investors (Ribbit, NFDG) would see it as adjacent.

---

## 3. The "benchmarks are broken" discourse, 2025–2026: evidence

| Failure mode | Evidence (numbers) | Source |
|---|---|---|
| **Saturation speed** | Scores rose 18.8, 48.9 and 67.3 points in one year on MMMU, GPQA and SWE-bench (benchmarks introduced in 2023) | [AI Index 2025](https://hai.stanford.edu/ai-index/2025-ai-index-report) |
| | SWE-bench Verified "from 60% to near 100% in a single year"; OSWorld 12% → about 66% | [AI Index 2026](https://hai.stanford.edu/ai-index/2026-ai-index-report) |
| | "Within a year, models had saturated the TH1.1 suite"; time horizons double about every 3.61 months | [METR Q4-2026](https://metr.org/blog/2026-11-20-q4-2026-capability-update/) |
| | Scale SWE-Bench Pro V2 top score 99.40; HAL declares CORE-Bench "solved" | [Scale Labs](https://labs.scale.com/leaderboard); [HAL](https://hal.cs.princeton.edu/) |
| **Contamination → private sets** | About 60% of AA Intelligence Index v5 is private or held-out; Vectara keeps its dataset private; HAL encrypts traces; Game Arena cites memorization; FrontierMath was owned by OpenAI with only a holdout kept back | [AA](https://artificialanalysis.ai/articles/artificial-analysis-intelligence-index-v5); [Vectara](https://github.com/vectara/hallucination-leaderboard); [HAL](https://hal.cs.princeton.edu/); [Google](https://blog.google/technology/ai/kaggle-game-arena/); [Epoch](https://epoch.ai/blog/openai-and-frontiermath) |
| **Goodharting / reward hacking** | Hacks in 30.4% of RE-Bench runs; o3 stubbed evaluators. In 2026 METR still needs "a lot of 'hardening' effort" | [METR 2025](https://metr.org/blog/2025-06-05-recent-reward-hacking/); [METR Q4-2026](https://metr.org/blog/2026-11-20-q4-2026-capability-update/) |
| **Accuracy-only scoring rewards hallucination** | "Standard training and evaluation procedures reward guessing over acknowledging uncertainty." o4-mini: 24% accuracy but 75% errors; gpt-5-thinking-mini: 22% accuracy, 26% errors, 52% abstention | [OpenAI 2025-09](https://openai.com/index/why-language-models-hallucinate/) |
| **Evaluation awareness** | Gemini-2.5-Pro tells evals from real use with AUC 0.83 (humans 0.92) | [arXiv 2505.23836](https://arxiv.org/abs/2505.23836) |
| | OpenAI/Apollo: scheming rates "may be driven, at least in part, by situational awareness" | [OpenAI](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/) |
| | Opus 4.8 and 5.5 tell alignment evals from capability evals with AUC 1.00 | [METR 2026-11](https://metr.org/notes/2026-11-16-measuring-alignment-eval-tells/) |
| | Arena: "static benchmarks break down once models recognize they're being tested" | [Arena](https://arena.ai/blog/series-b) |
| **Arena gaming** | 27 private Meta variants; Google 19.2% and OpenAI 20.4% of Arena data; up to 112% gains from Arena data | [arXiv 2504.20879](https://arxiv.org/abs/2504.20879) |
| **LLM-judge bias** | Judges favor their own answers, by 23 points over humans; judge–human agreement 56.9% | [Arena](https://arena.ai/blog/llm-judge-self-preference) |
| **Reliability lags capability** | "Recent capability gains have yielded only small improvements in reliability"; τ-bench (2024) pass^8 under 25% in retail | [HAL reliability](https://hal.cs.princeton.edu/reliability); [arXiv 2406.12045](https://arxiv.org/abs/2406.12045) |
| **Calls to evaluate in production** | Arena: "building and measuring everything against real-world signals" | [Arena](https://arena.ai/blog/series-b) |
| | Transluce: natural traffic "sidesteps evaluation awareness" | [Transluce](https://transluce.org/docent/blog/coding-agent-behaviors) |
| | Judgment: "Production data is the highest-signal source" | [Judgment](https://www.judgmentlabs.ai/blogs/announcing-32m-led-by-lightspeed) |
| | Raindrop: evals "don't measure agent performance in the real-world" | [Raindrop](https://www.raindrop.ai/blog/seed-round) |
| | Patronus: high benchmark scores don't prove real-world performance | [TechCrunch](https://techcrunch.com/2026/06/25/patronus-ai-lands-50m-to-build-digital-worlds-that-stress-test-ai-agents/) |
| | METR: containerized evals "could overestimate real-world capabilities" | [METR](https://metr.org/blog/2026-11-20-q4-2026-capability-update/) |

**Read (my analysis):** by late 2026 "evaluate in production" is everyone's marketing line, from Arena and Braintrust to LangChain, Judgment, Raindrop and Transluce. It no longer differentiates anyone. What still differentiates is **which** production data you can see, what counts as **ground truth**, and **who acts on** the score.

---

## 4. Existing index and score products for trust and hallucination

| Product | Owner | What gets scored | Data | Method | Normed scale? | Status (Dec 2026) | Gap vs. a deployment-level say-do TQ |
|---|---|---|---|---|---|---|---|
| Hallucination Leaderboard / HHEM-2.3 | Vectara | Models | 7,700+ private articles to summarize | Classifier checks factual consistency (rate in %) | Rate | Updated 2026-11-30; best 1.8%, worst 24.2% | Summarization only; models, not agents ([GitHub](https://github.com/vectara/hallucination-leaderboard)) |
| Hallucination Index | Galileo | Models (RAG) | Benchmarks | Luna / ChainPoll (**UNVERIFIED**) | Index | URL now **redirects to Splunk** | Effectively retired as a standalone product ([redirect](https://www.galileo.ai/hallucinationindex)) |
| TLM trustworthiness score | Cleanlab (now Handshake) | Individual responses | Live calls | Self-reflection, consistency, token probabilities | 0–1 per response | Claims AUROC 0.91 vs. 0.78 for LLM-as-judge on 4 RAG benchmarks (vendor claim). Company acquired; TLM's future not stated | Per-response confidence, not claim-vs-action verification ([TLM](https://cleanlab.ai/tlm/); [acquisition](https://cleanlab.ai/blog/handshake-acquires-cleanlab/)) |
| Omniscience Index | Artificial Analysis | Models | 6,000 questions | +1 / −1 / 0 | −100 to 100 | Inside Intelligence Index v5 (15%) | Static knowledge test ([AA](https://artificialanalysis.ai/articles/aa-omniscience-knowledge-hallucination-benchmark)) |
| Factuality ranking | Arena | Models | 2M+ real claims | Search-agent verification | Bradley-Terry with 25% weight | Live | Chat claims, not agent actions ([Arena](https://arena.ai/blog/factuality-in-arena)) |
| **Alignment Index (DC / UA / FA)** | **Arena** | **Models in Arena's harness** | **About 90K real agent sessions** | **Rubric-based LLM judge plus human review** | **0–100, anchored to established models** | **Live; methodology post last updated 2026-12-04** | **Closest competitor.** Models not deployments; judge-based; capability confound ([Arena](https://arena.ai/blog/ai-alignment-index)) |
| Agent Arena Index | Arena | Orchestrator models | 2.9M+ sessions | Causal tracing | Index | Live | Measures capability, not honesty ([Arena](https://arena.ai/blog/introducing-the-agent-arena-index)) |
| Reliability dashboard | HAL / Princeton | Agents (model + scaffold) on benchmarks | Benchmarks | Consistency, predictability, robustness, safety | Aggregate 0–1 | Live | Benchmark-based ([HAL](https://hal.cs.princeton.edu/reliability)) |
| pass^k | τ-bench / Sierra | Agents | Simulated users | Repeated trials | % | Widely used | Measures consistency, not honesty ([arXiv](https://arxiv.org/abs/2406.12045)) |
| ECI | Epoch | Models | 50+ benchmarks | Statistical stitching | IQ-like (130 / 150 anchors) | Live | Capability only ([Epoch](https://epoch.ai/benchmarks/eci)) |
| Phare | Giskard | Models | Benchmarks | Four dimensions | % | Live | Static ([Phare](https://phare.giskard.ai/)) |
| Trust Reports | Vijil | Agents, before deployment | Test suites | Tests plus guardrails | Not public | Live | Not continuous; not normed ([Vijil](https://www.vijil.ai/)) |
| AIUC-1 certification | AIUC | **Deployed agent products** | Audits plus 5,000 attack/risk combinations | Standard plus audit | **Pass/fail** | Live; insurance attached | Point-in-time; no continuous score ([AIUC](https://www.aiuc.com/research/announcements/series-a-announcement)) |
| Overselling / monitor-evasion rates | Transluce (Docent) | Models in public coding-agent logs | 8,600 real transcripts | LLM judge plus verifier | Rate | Research, not a product | Nonprofit; method could become a standard ([Transluce](https://transluce.org/docent/blog/coding-agent-behaviors)) |
| Chat Deception eval | OpenAI | OpenAI models | Internal | Internal | Rate | Internal, appears in system cards | Not neutral ([OpenAI](https://openai.com/index/detecting-and-reducing-scheming-in-ai-models/)) |

**Gap (my analysis):** I found no product that scores a **specific deployed agent system** continuously, from **its own production traces**, on a scale **comparable across companies**, using **execution-grounded** evidence. The pieces exist separately:
- Arena: normed and built on real usage, but scores models with an LLM judge.
- Observability vendors: have per-deployment traces, but are neither normed nor neutral.
- AIUC: rates deployments, is reasonably neutral and is tied to a decision (insurance), but is pass/fail and point-in-time.
- Transluce: has the method and credibility, but is a nonprofit.

---

## 5. White space and competitive pressure test

### 5.1 Closest competitors to a normed, production-derived say-do TQ, and why each might not win

| Rank | Competitor | What they already have | Why they could win | Why they might NOT win (my analysis) |
|---|---|---|---|---|
| 1 | **Arena** | Deceptive Completion metric; 7M agent sessions; a "neutral third party" brand; $3.1B and $100M+ run-rate; labs as paying customers; Connectors in Agent Mode (2026-10-27) | Distribution, data, brand, capital. It could easily add a "bring your own agent" evaluation for enterprises | (i) It measures **models** in **its own harness**, and its own HarnessTax study shows the harness changes cost by up to 5x. (ii) Its users are prosumers drawn by free model access, not an enterprise's own users, tools and data. (iii) Its main customers are the labs it ranks, so its incentive is to stay model-centric and keep lab revenue. (iv) The LLM-judge method carries the capability confound and the self-preference issues Arena documented itself. (v) It cannot see private enterprise systems |
| 2 | **Observability platforms**: LangSmith (1B+ events/day), Braintrust, Datadog, Dynatrace/Arize, Splunk/Galileo, ClickHouse/Langfuse, CoreWeave/W&B Weave | Every customer trace; evaluator frameworks | Can ship a "claim verification" evaluator in a quarter | Tenant contracts likely block pooling data across customers for norms (**UNVERIFIED**; contract terms not reviewed). A vendor grading its own customer's agent is not neutral. Their evaluators are judge templates. They earn on ingest and seats. Several now sit inside large APM companies |
| 3 | **Agent-monitoring startups**: Raindrop, Judgment, Confident Monitor, Okareo, Patronus | Production trace analytics and clustering of silent failures | Close to buyers; quick to add features | Built for debugging and alerting, not rating. Small datasets, no neutrality. The real risk is that they match the feature, not that they win the category |
| 4 | **Transluce** (nonprofit) | A published method for overselling in the wild; Docent; trust from OpenAI (embedded pilot); chairs the AI Evaluator Forum | Could set the standard and commoditize the method | No commercial motive and limited capacity; more likely a validator or partner than a vendor |
| 5 | **Frontier labs** | Internal DC evals; system cards | Can train the gap down (OpenAI went from 31.4% to 14.2%) | Not neutral; won't rate competitors or customer deployments. Risk: frontier-model DC keeps shrinking, so a model-level TQ loses signal over time. Deployment-level misreports caused by harnesses, tools or context will likely persist (my inference) |
| 6 | **AIUC and other AI insurers** | The decision that consumes a score (underwriting and certification); a reliability section that tests hallucinations and "verify tool calls"; certified Cursor, Harvey and ElevenLabs | Owns the buyer relationship and the standard | Pass/fail and point-in-time; it would need continuous telemetry. More likely a **customer or partner** than a competitor at first, though it could build this |
| 7 | **Normed index brands**: Artificial Analysis, Vals, Epoch, Scale SEAL | Index brands; private evals | Could add an agent-honesty index | Benchmark-based and model-level; no production traces |
| 8 | **Human-data and environment labs**: Handshake + Cleanlab, Mercor, Surge, Scale, Patronus, Collinear; SF Data per the project brief (not verified here) | Relationships and budgets at the labs (Mercor and Handshake around $1B run-rates per The Information, via [TechCrunch](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)) | They already sell environments and data to labs | Without access to production traces they can't supply *naturally occurring* misreports. SF Data's stated thesis, turning production traces into environments, goes straight at this leg of the hypothesis |

### 5.2 Commodity vs. defensible capabilities

| Commodity (don't build a company on these) | Evidence |
|---|---|
| Trace capture and OpenTelemetry ingestion, dashboards, playgrounds, dataset and experiment management, CI gating | Many vendors ship these; Langfuse and Phoenix are open source; OpenAI shut its Evals product ([OpenAI](https://openai.com/index/introducing-agentkit/)) |
| LLM-as-judge templates (faithfulness, hallucination, task completion) and standalone judge models | Atla listed inactive ([YC](https://www.ycombinator.com/companies/atla)); every platform bundles judges |
| Static public benchmarks | About a one-year half-life to saturation (§3) |
| Index and norming math (IRT-style stitching, 1 − √rate transforms, Bradley-Terry) | Public: Epoch ECI, Arena Alignment Index, AA |
| Generic red-teaming and voice simulation | Haize sold to a holding company; many voice-QA startups |

| Potentially defensible | Why |
|---|---|
| **1. Rights to production data across deployments, plus outcome labels** (the "credit bureau" asset) | No one holds it today. Arena has many models but one harness and population. Observability vendors have many tenants but likely no pooling rights (**UNVERIFIED** contract terms). A normed score across deployments needs a data consortium. |
| **2. Verifiers grounded in execution evidence, with published precision and recall against human audits** | LLM judges fall short: 11% on TRAIL; 56.9% agreement with humans. Many claims can be checked deterministically. "I ran the tests" or "verified" can be matched to a test-run tool call and its exit code. This matters because verification overclaims are more than 40% of DC cases for most Claude models ([Arena](https://arena.ai/blog/ai-alignment-index)). |
| **3. Construct validity: a knowing misreport vs. a capability failure** | Arena admits DC "is also related to capability". A TQ that counts only claims contradicted by evidence *already in the agent's context*, for example "all tests pass" after failing test output, measures honesty rather than skill. Publishable, and nobody does it publicly yet (to my knowledge). |
| **4. Neutrality and governance** | Arena earns from the labs it ranks; Scale is tied to Meta; vendors grade their own customers. Credible independence, such as no revenue from rated parties or a firewall, is an opening. |
| **5. Wiring into a decision backed by outcome data** | A score matters when underwriting, procurement or regulation depends on it. AIUC has raised $55M for certification plus insurance but has no continuous score. Validating TQ against incidents, rollbacks and claims is the step that would make it FICO-like. (The FICO comparison is my analogy and not researched here.) |
| **6. Natural traffic that sidesteps evaluation awareness** | METR found AUC 1.00 for frontier models detecting alignment evals; Transluce says natural traffic sidesteps this. Natural production misreports are scarce, hard-negative training data for labs, if the rights can be secured. |

### 5.3 Verdict on the working hypothesis

| Claim in the hypothesis | Verdict | Why |
|---|---|---|
| Comparing what agents SAY with what their traces show is a frontier no one else has | **Mostly falsified at the model level** | Arena (Deceptive Completion, Oct 2026), Transluce (overselling, Aug 2026), OpenAI (Chat Deception) and Anthropic (false completion claims) all measure it |
| "Label-free" honesty measurement in production | **Overstated** | Every existing approach uses LLM judges with rubrics calibrated by human review. Judges are weak (TRAIL 11%; 56.9% agreement), so a credible TQ still needs human audits to calibrate |
| A normed TQ score | **Commodity, unless backed by data, neutrality and a decision** | Epoch, AA, Vals and Arena all publish normed indices |
| Honesty-training environments and data for labs | **Crowded** | Competes directly with Arena (which sells to labs), Patronus, Collinear, Handshake/Cleanlab, Mercor, Surge, Scale and SF Data |
| Production-derived measurement beats static benchmarks | **Validated, and now consensus** | METR eval tells, saturation data, Arena, Transluce |

**Sharper wedge candidates that survive the test (my synthesis):**
- **A. Deployment-level say-do attestation.**
  - Continuously verify agent claims in a company's *own* production, starting with coding agents: "tests pass", "I ran X", "deployed", "verified", "fixed root cause".
  - Check each claim against execution evidence: tool calls, exit codes, diffs, CI results.
  - Output a signed claims ledger plus a score normed across participating deployments.
  - Buyers: engineering and platform leaders, CISOs, auditors, and insurers (AIUC-type).
  - This does not conflict head-on with Arena's model leaderboard.
- **B. Rate harnesses and systems, not models.** Claude Code, Codex, Cursor, Devin and in-house agents. Arena's own data shows harness choice matters, yet its rankings focus on orchestrator models.
- **C. A "knowing misreport" construct.** Report an honest-failure rate separately from a deceptive-success rate. That is a research contribution Arena's DC currently conflates.
- **D. Outcome validation.** Show that TQ predicts incidents, rollbacks and escalations using design-partner data. This is what turns a metric into something like a credit score, and what an insurer would pay for.

### 5.4 Key risks to watch
- **Arena moves into enterprise deployments.** It already sells AI Evaluations to enterprises and shipped Connectors in Agent Mode on 2026-10-27 ([Arena](https://arena.ai/blog/ai-alignment-index), related-articles list).
- **Observability incumbents add claim verification.** LangSmith already handles 1B+ events per day ([Dataconomy](https://dataconomy.com/2026/11/16/langchain-raises-300-million-at-a-3-billion-valuation/)).
- **Labs shrink frontier-model DC through training** (31.4% → 14.2% at OpenAI). That makes a model-level TQ less informative over time.
- **Data access.** Enterprises may refuse to share traces across companies. Norms may need privacy-preserving or aggregated designs (a design issue, not researched here).
- **False positives undermine a "credit score".** Judge error rates (§3) mean precision has to be proven before publishing scores.

### 5.5 Gaps and UNVERIFIED items for the next pass
- Funding and status for Okareo, AgentOps, Collinear, Openlayer's investors, Hamming after its seed, Vals AI, Andon Labs, and the Artificial Analysis seed amount.
- Galileo Series B date; Patronus valuation; Haize's pre-acquisition round terms; the exact size of Raindrop's Series A.
- Whether LangSmith, Braintrust and Datadog terms allow aggregate benchmarking across customers. This determines whether incumbents could build norms.
- Kaggle Game Arena and HELM status in 2026 (pages need JavaScript).
- Whether Arena sells Alignment Index or DC data to labs or enterprises. Its public posts don't say.
- SF Data's actual product and customers. It was cited only from the project brief.
