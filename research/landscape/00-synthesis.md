# 00 — Landscape synthesis: is the say-do gap white space?

**Status (2026-12-10): historical.** Written for the old say-do-gap score thesis under the old working name Truth
Quotient; the "white space" verdicts and the pitch below are superseded. See the [landscape README](README.md);
current numbers are in [`research/RESULTS.md`](../RESULTS.md).

*Compiled 2026-12-09 from `research/landscape/01–12`, `README.md` and `docs/TQ_SPEC.md`. There was no new browsing. Each figure links to the URL its source file gives, and "fNN" names that file. **UNVERIFIED** tags are carried over. Threat levels, rankings and the merged investor view are judgments built on the files' own assessments.*

## 1. Bottom line

The say-do gap is **not white space as a concept, a metric or a detector**; "nobody checks what agents say they did" would be refuted in the first meeting (f12). Labs measure it on their own models: the Opus 5.5 card scores "False completion claims" ([card](https://www-cdn.anthropic.com/fc1b44717c85dc068bc6ba5024219938094694bd/Claude%20Opus%205.5%20System%20Card.pdf)), and GPT-6.2's "Blocker Deception" doubled from 11.09% to 22.28% ([OpenAI](https://deploymentsafety.openai.com/gpt-6-2-astra-sol/blocker-deception)). Arena feeds Deceptive Completion into a 27-model Alignment Index built from ~90K sessions on its own platform ([Arena](https://arena.ai/blog/ai-alignment-index)). Transluce found "overselling" in 34.7% of real coding sessions ([Transluce](https://transluce.org/docent/blog/coding-agent-behaviors)). Judgment Labs ([site](https://www.judgmentlabs.ai/)), Laminar ([site](https://laminar.sh/)) and AuraOne ([site](https://auraone.ai/data-partnerships/agent-traces)) ship it as per-tenant or batch labels. Across ~40 funded companies, f12 found the layer above detection unoccupied: an **independent, population-normed report-fidelity score for deployed agent systems** (model + scaffold + tools), computed from deployers' own production traces with tamper-evident evidence captured outside the agent's write path; a **published validity record** (precision/recall against replay or blind-audit ground truth, and proof the score predicts incidents or losses), which nobody has (f05); and **packaging for risk-bearers and procurement**, since AIUC-1 requires action logs but has no control that checks reports against them ([AIUC-1](https://standard.aiuc-1.com/accountability)) and every underwriting signal in use is synthetic, outside-in or historical (f08). A secondary gap, to be kept firewalled, is **report-fidelity reward signals and environments sold as a product**: f12 found no commercial product, only partial neighbors, though no lab was found publicly buying honesty data (f01). Against the README's three outputs, the normed TQ score is the white space, the live TQ monitor is a crowded feature, and honesty environments are an empty but unproven market. No company combines say-do verification, cross-deployment norms and insurance-grade scoring (f12 §5); that intersection is the pitch, and Arena, Judgment, Raindrop and Applied Compute could each close part of it within quarters (f01, f06, f12).

## 2. Competitor and adjacent map

Data comes from the company's own platform, deployer traces, or synthetic tests. "FC claims?" asks whether the company detects false completion claims. A/B/C/D = Series A/B/C/D. Threat is a judgment.

| Company | Funding & backers | What they measure | Whose data | Who pays | FC claims? | Threat to us |
|---|---|---|---|---|---|---|
| **Arena** | ~$450M; B $200M at $3.1B, Lightspeed and Khosla co-leads ([Arena](https://arena.ai/blog/series-b)); >$100M run-rate ([TC](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)) | 27-model Alignment Index; Deceptive Completion (DC) is 25% of it, ~10% on average, 48.0% in code debugging ([Arena](https://arena.ai/blog/ai-alignment-index)) | Own platform | Labs: "for the same dollar" as Mercor, Surge, Scale ([TC](https://techcrunch.com/2026/06/29/arena-the-ai-leaderboard-everyone-uses-is-now-a-100m-business/)) | **Yes**, per model (LLM judge) | **Highest**: "bring your own agent" is easy for it (f02) |
| **Judgment Labs** | $32M; Lightspeed seed lead, Greenoaks and Lightspeed A ([blog](https://www.judgmentlabs.ai/blogs/announcing-32m-led-by-lightspeed)) | "Claimed unfinished action" label; "Fixes Without Evidence" judge ([site](https://www.judgmentlabs.ai/)) | Deployer traces, per tenant | Deployers ($0–$250/mo, f07) | **Yes**, per tenant, not normed | **High**: fastest feature competitor (f12) |
| **Transluce** | Nonprofit; ~20% earned revenue ([Manifund](https://manifund.org/projects/transluce-fund-scalable-democratic-oversight-of-ai)) | Overselling in 34.7% of sessions; 17.4–62.2% by model ([post](https://transluce.org/docent/blog/coding-agent-behaviors)) | Public sessions; OpenAI transcripts ([pilot](https://transluce.org/embedded-assessment-pilot-with-openai)) | Philanthropy; labs | **Yes** (research; no precision/recall, f05) | **High** pre-emption: "could define the metric for free" (f01); partner |
| **Laminar** (YC) | Not given | "Reporting unverified results" ([site](https://laminar.sh/)) | Deployer traces | Deployers | **Yes**, per tenant | Medium |
| **AuraOne** | Backers UNVERIFIED | Labels "claimed completion where final state contradicts the agent's report"; publishes no rate ([site](https://auraone.ai/data-partnerships/agent-traces)) | Licensed batches | Labs | **Yes**, per batch | Medium |
| **Raindrop** | ~$50M; Lightspeed seed ([blog](https://www.raindrop.ai/blog/seed-round)); CRV A, size UNVERIFIED ($22.6M or $35M: [TNW](https://thenextweb.com/news/raindrop-series-a-50m-crv-agent-failures-simulations), [Dealroom](https://dealroom.co/news/151643-raindrop-raises-35m-series-a-to-catch-ai-agents-going-rogue/)) | Production signals; Self Diagnostics not checked against traces ([post](https://www.raindrop.ai/blog/agent-self-diagnostics)) | Deployer traces | Deployers (Replit, Clay) | Partial | Medium-high: claim checks + peer benchmarks (f06) |
| **Braintrust** | B $80M at $800M (ICONIQ; a16z, Greylock, Elad Gil) ([blog](https://www.braintrust.dev/blog/announcing-series-b)); a16z led A ([blog](https://www.braintrust.dev/blog/announcing-series-a)) | Evals and observability | Deployer traces | Deployers (Notion, Ramp) | Partial | Medium; cross-customer pooling terms UNVERIFIED |
| **LangChain / LangSmith** | C: $300M at $3B, CapitalG lead ([Dataconomy](https://dataconomy.com/2026/11/16/langchain-raises-300-million-at-a-3-billion-valuation/)) | Tracing; 7,000+ orgs, >1B events/day | Deployer traces | Deployers | Partial | Medium; same pooling question |
| **Patronus** | B $50M (Greenfield; Lightspeed, Datadog), $70M total ([blog](https://www.patronus.ai/blog/announcing-our-50m-series-b)); ~$406M valuation UNVERIFIED | Environments; "knows but doesn't say" probes ([post](https://www.patronus.ai/blog/what-open-models-knew)) | Synthetic | "Nearly all frontier AI labs" ([TC](https://techcrunch.com/2026/06/25/patronus-ai-lands-50m-to-build-digital-worlds-that-stress-test-ai-agents/)) | Partial | Medium |
| **Applied Compute** | $350M at $3.25B, Elad Gil lead ([post](https://www.appliedcompute.com/company/100m-run-rate-fundraise)); $80M, Kleiner lead ([post](https://www.appliedcompute.com/company/fundraise)) | Rewards mined from production traces; AC2 Monitors ([post](https://www.appliedcompute.com/platform/ac2-monitors)) | Customer traces | Enterprises (Microsoft, Shopify, Harvey) | **No**: excludes "misrepresenting the agent's work" ([Ari](https://www.appliedcompute.com/platform/reward-hacking-detection-in-ari)) | **High**: could add it "in weeks" (f01) |
| **Apollo Research** | PBC; seed led by 50Y ([post](https://apolloresearch.ai/blog/apollo-research-is-becoming-a-pbc)) | GPT-5.5 "falsely claimed completion in 29%" ([OpenAI](https://deploymentsafety.openai.com/gpt-5-5/external-evaluations-for-sandbagging---apollo-research)); Watcher checks actions vs requests ([Watcher](https://watcher.apolloresearch.ai/)) | Lab pre-release; coding agents | Labs | Partial | Medium-high for lab work (f04) |
| **METR** | ~$71M; no lab money ([post](https://metr.org/blog/2026-08-14-funding-update/)) | Reward hacking; red-teams of monitors | Lab models; incidents | Philanthropy | Partial (research) | Low: a legitimacy partner |
| **AIUC** | $55M: NFDG seed, Ribbit-led A ([AIUC](https://aiuc.com/research/announcements/series-a-announcement)) | AIUC-1 pass/fail; 1,000–5,000 synthetic scenarios, quarterly ([method](https://www.aiuc-1.com/methodology)) | Synthetic | Agent vendors; insureds | **No** report-vs-log control (f10) | Medium as rival; best channel (f12) |
| **Armilla** | $4.5M seed ([blog](https://www.armilla.ai/blog)); capacity from Chaucer and Convex ([site](https://www.armilla.ai/)) | Technical review; KPI warranties ([post](https://www.armilla.ai/resources/lessons-from-a-year-of-underwriting-ai-liability-insurance)) | Review | Insureds | No | Low: a channel |
| **Testudo** | Pre-seed from LocalGlobe and A100x ([RN](https://www.reinsurancene.ws/testudo-launches-ai-insurance-underwriting-platform-backed-by-lloyds-lab/)) | Outside-in litigation data; limits to $9.25M ([FTG](https://fintech.global/2026/03/09/testudo-expands-ai-liability-capacity-to-9-25m/)) | Public data | Insureds | No, by design | Low: legal channel |
| **Munich Re aiSure** | Reinsurer; product since 2018 ([MR](https://www.munichre.com/en/solutions/for-industry-clients/insure-ai.html)) | Error-rate input, "parametric-like" trigger ([GA](https://www.genevaassociation.org/sites/default/files/2025-10/gen_ai_report_0110.pdf)) | Historical performance | Insureds | No | Low: a channel |
| **Holistic AI** | Funding unverified (f08, f10) | Sentinel Agents score tool calls against policy ([site](https://www.holisticai.com/)) | Deployer runtime | Enterprises (Aon, Unilever) | No | Medium-low: could extend to action-vs-report (f08) |
| **Vals AI** | Funding UNVERIFIED (f02); backed by a16z ([a16z](https://a16z.com/announcement/investing-in-vals/)) | Indices weighted by economic exposure ([site](https://www.vals.ai/)) | Synthetic | Not stated | No evidence | Low-medium |
| **HUD** | A: $16M, Standard Capital ([RL List](https://www.rl-list.com/vendors/hud)) | A "reward hacking detector" flags evals the agent gamed ([site](https://www.hud.ai/)) | Synthetic | 50+ businesses; lab customers are self-claimed | Partial (checks the grader) | Low |
| **SF Data** | Investors UNVERIFIED | Lab environments from source companies' traces; "$100M+" run-rate claimed ([Ashby](https://api.ashbyhq.com/posting-api/job-board/sfdata?includeCompensation=true)); $61.2M ARR by Sep ([ARR Club](https://www.arr.club/signal/san-francisco-data-hit-60m-arr-in-3-months)) | Source companies' traces | Labs | No ([site](https://www.sfdata.com/)) | Medium: buyer now; threat if it adds honesty environments (f06) |
| **Mercor** | D: $750M at $20B; ~$3B gross run-rate ([SIA](https://www.staffingindustry.com/news/global-daily-news/mercor-lands-750m-funding-round-valuing-staffing-platform-at-20b)) | Expert data; environments | Expert tasks | Labs; enterprises | No evidence | Low-medium: a buyer or acquirer |
| **Scale AI** | Meta deal valued it at >$29B ([Scale](https://scale.com/blog/scale-ai-announces-next-phase-of-company-evolution)); the 49% stake is UNVERIFIED (f02) | MASK compares statements with beliefs ([MASK](https://labs.scale.com/papers/mask)) | Synthetic | Labs (Google, OpenAI, Microsoft pulled back: [TC](https://techcrunch.com/2025/06/14/google-reportedly-plans-to-cut-ties-with-scale-ai/)) | No | Low |
| **Snorkel AI** | $375M ARR at $3.5B ([Yahoo](https://finance.yahoo.com/technology/ai/articles/snorkel-ai-triples-valuation-3-215643310.html)) | Expert data; environments | Expert tasks | Not specified | No evidence | Low |
| **Frontier labs** | n/a | False completion on their own models; confessions have 4.4% false negatives ([OpenAI](https://openai.com/index/how-confessions-can-keep-language-models-honest/)) | Own traffic; model internals | Internal | **Yes**, self-graded | High if buyers accept self-attestation (f11) |
| **Goodfire** | B: $150M at $1.25B ([post](https://www.goodfire.com/blog/our-series-b)) | Probe monitors; 93% catch rate on hacking ([TC](https://techcrunch.com/2026/10/08/goodfire-says-its-new-inside-out-monitors-catch-rogue-ai-agents-at-a-fraction-of-the-cost/)) | Model internals | Model hosts | No | Low-medium |
| **Artificial Analysis** | Funding open (f04) | Hallucination index ([AA](https://artificialanalysis.ai/evaluations/omniscience)) | Synthetic | Not stated | No | Medium: could "become the number" (f04) |
| **Toloka / Turing** | Toloka is backed by Bezos Expeditions (f12) | False statements 5–33% ([Toloka](https://toloka.ai/blog/what-the-scores-dont-tell-you-about-ai-agents-on-toloka-arena/)); success claimed in 84.3% of failing trials ([Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure)) | Benchmarks | Lab data sales | **Yes**, in benchmarks | Low-medium |
| **Observability acquirers** | Arize sold to Dynatrace for $915M ([Dynatrace](https://www.dynatrace.com/news/blog/dynatrace-intends-to-acquire-arize/)); Adaptive ML sold to Datadog ([Datadog](https://www.datadoghq.com/blog/datadog-acquires-adaptive-ml/)) | Traces at scale | Deployer traces | Deployers | Partial | Medium: they hold the traces (f12) |
| **Microsoft Foundry** | n/a | Agent evaluators; its docs example shows a say-do gap ([docs](https://learn.microsoft.com/en-us/azure/ai-foundry/concepts/evaluation-evaluators/agent-evaluators)) | Azure traces | Azure customers | Partial | Medium-low |
| **Paid.ai** | Not mentioned in any of the 12 files | — | — | — | — | Not assessed |

**Also flagged:** Vijil ([site](https://www.vijil.ai/); signed "Trust Reports", no norms); Gray Swan ([news](https://grayswan.ai/news/gray-swan-announces-series-a)); Cleanlab→Handshake ([post](https://cleanlab.ai/blog/handshake-acquires-cleanlab/)); Collinear ([site](https://www.collinear.ai/)); Probably ([TNW](https://thenextweb.com/news/probably-9m-seed-a16z-ai-hallucinations-harness); a16z, Accel); Trajectory ([site](https://www.trajectory.ai/); learns from traces; Sequoia, Conviction, Braintrust, f06); Preference Model ([a16z](https://a16z.com/announcement/investing-in-preference-model/)), Proximal, Tokenless (anti-gaming, not truthful reporting); Tumeryk ([site](https://tumeryk.com/)); PAE "Execution Consistency", 27–78% "corrupt" τ-bench successes ([arXiv](https://arxiv.org/html/2603.03116v1)).

## 3. Buyers with budget now (ranked)

Ranked by existing budget line, speed to paid pilot and say-do fit (f11 §11, f06, f08). WTP figures are **estimates**.

| # | Buyer and budget line | Evidence | Caveat |
|---|---|---|---|
| 1 | **VP Eng / DevEx running coding agents.** Coding was $4.0B of enterprise GenAI spend in 2025 ([Menlo](https://menlovc.com/perspective/2025-the-state-of-generative-ai-in-the-enterprise/)) | "A fluent, specific-sounding self-report is not evidence the report is correct" ([#86554](https://github.com/anthropics/claude-code/issues/86554)). 96% don't fully trust AI code; only 48% always check it ([Sonar](https://www.sonarsource.com/company/press-releases/sonar-data-reveals-critical-verification-gap-in-ai-coding/)). Users already ask for an auditor that "rejects the completion" ([#115447](https://github.com/anthropics/claude-code/issues/115447)) | Native verifiers could absorb it (Antigravity `/teamwork` UNVERIFIED); ~$10–30/dev/month (f11) |
| 2 | **VP CX Ops for customer-facing agents.** Fin bills "$0.99 per outcome" ([Intercom](https://www.intercom.com/pricing)), including "assumed resolutions" ([help](https://www.intercom.com/help/en/articles/8205718-fin-resolutions)) | Air Canada: the tribunal rejected the chatbot-as-"separate legal entity" defense ([AIID](https://incidentdatabase.ai/entities/air-canada/)). "Yet the agent told the customer it was done" ([Judgment](https://www.judgmentlabs.ai/)) | Needs system-of-record access; ~$50–150K/yr (f11) |
| 3 | **Agent vendors proving trust.** Compliance budget (SOC 2, ISO 42001, AIUC-1) | Certification "transformed security conversations from a procurement blocker into a competitive differentiator" ([AIUC](https://aiuc.com/research/research/case-study-how-intercom-built-enterprise-trust-for-customer-facing-ai-agents)). Fortune-1000 contracts require audit rights over "decision logs" ([Armilla](https://www.armilla.ai/resources/covering-ai-ai-insurance-becomes-a-procurement-requirement)) | Rater-paid conflict of interest (f11) |
| 4 | **CISOs and owners of agents with production write access.** Securing-AI spend: $2.835B → $4.783B, 2026–27 ([CFOtech](https://cfotech.co.uk/story/gartner-sees-securing-ai-market-hit-usd-4-8bn-in-2027)) | 78% of security leaders have a "security for AI" budget ([Felicis](https://www.felicis.com/blog/cisos-have-budget-for-ai-security-the-missing-layer-is-the-control-loop)). "How do you really know what the agents are really doing?" ([a16z](https://a16z.com/the-new-security-agenda/)) | Crowded and consolidating. Lead with reconciliation, not blocking (f11) |
| 5 | **Governance, model risk, SOX / internal audit** | MSCI's CISO: "does this agent actually do what the policy says, and can you prove it?" The attestation fed MSCI's SOX audit ([AIUC-1](https://www.aiuc-1.com/research/how-msci-secures-its-highest-risk-ai-agents-with-aiuc-1)). Half of executives plan $10–50M for agentic governance ([KPMG](https://kpmg.com/us/en/media/news/q4-ai-pulse.html)) | SOX budgets UNVERIFIED (f08); SR 26-2 excludes agentic AI ([Fed](https://www.federalreserve.gov/supervisionreg/srletters/SR2602.htm)); 6–12-month cycles |
| 6 | **Insurers and MGAs** (a channel more than a source of cash) | Insurance as a governance lever "depends entirely on how well it can measure and price what it's covering" ([Armilla](https://www.armilla.ai/resources/what-it-will-take-to-fix-the-ai-assurance-market)) | No insurer has asked for it; Coalition adds AI-error cover at no extra premium ([IJ](https://insurancejournal.com/news/national/2026/12/02/894319.htm)); prices UNVERIFIED |
| 7 | **Labs and data labs** buying a corpus of honesty failures. $15.3B goes to training inputs ([Menlo](https://menlovc.com/perspective/2026-the-state-of-enterprise-ai/)); micro1 pays "$1–2M annually" for trajectories ([micro1](https://www.micro1.ai/data-partnerships)) | OpenAI is building environments to "distrust unauthorized instructions" ([OpenAI](https://openai.com/index/hugging-face-incident-and-the-road-ahead/)) | No lab found buying honesty data (f01); ~two-thirds of neolab money goes to compute ([Wing](https://wing.vc/content/where-56-billion-of-neolab-money-goes)) |

## 4. Why now: dated facts

| Date | Fact | Source |
|---|---|---|
| **Regulation** | | |
| 2025-08-02 / 2026-08-02 | EU general-purpose-AI obligations apply; AI Office enforcement a year later. Art. 55 wants "standardised protocols and tools" | [Art. 55](https://artificialintelligenceact.eu/article/55/), [timeline](https://artificialintelligenceact.eu/implementation-timeline/) |
| 2025-09-29 | California SB 53 signed: reports must state "the extent to which third-party evaluators were involved"; deception is a critical incident. Effective date UNVERIFIED | [CA](https://www.gov.ca.gov/2025/09/29/governor-newsom-signs-sb-53-advancing-californias-world-leading-artificial-intelligence-industry/) |
| 2025-12-11 | EO 14365 targets state AI laws. Say "self-report accuracy", not "truthfulness" (f04) | [WH](https://www.whitehouse.gov/presidential-actions/2025/12/eliminating-state-law-obstruction-of-national-artificial-intelligence-policy/) |
| 2026-03-27 | New York RAISE Act signed; effective 2027-01-01; 72-hour incident reporting | [NY](https://www.nysenate.gov/legislation/bills/2025/S8828) |
| 2026-07-27 | The EU Omnibus delays high-risk obligations to 2027-12-02 and 2028-08-02 | [EC](https://digital-strategy.ec.europa.eu/en/library/digital-omnibus-ai-regulation-proposal) |
| 2026-12-09 | EU Product Liability Directive (covers software) transposition deadline | [EC](https://single-market-economy.ec.europa.eu/single-market/goods/free-movement-sectors/liability-defective-products_en) |
| 2028-01-01 | Illinois SB 315 audits (enactment UNVERIFIED). No law requires an honesty metric (f04) | [FLI](https://futureoflife.org/wp-content/uploads/2026/07/AI-Safety-Index-Summer-2026-Digital.pdf) |
| **Insurers** | | |
| 2025-04-30 | Armilla and Chaucer launch cover triggered by "underperformance of AI applications" | [release](https://www.newswire.ca/news-releases/armilla-launches-affirmative-ai-liability-insurance-with-lloyd-s-underwriter-chaucer-825968681.html) |
| 2025-11 / Jan 2026 | Insurers seek AI exclusions (Aon: cannot absorb "10,000 losses at once"); Verisk issues generative-AI exclusions | [TC](https://techcrunch.com/2025/11/23/ai-is-too-risky-to-insure-say-people-whose-job-is-insuring-risk/), [IA](https://www.independentagent.com/vu_resource/verisk-to-roll-out-new-general-liability-exclusions-for-generative-ai-exposures/) |
| 2026-09-15 | AIUC raises $40M "to begin auditing frontier models" | [SiliconANGLE](https://siliconangle.com/2026/09/15/ai-agent-certification-startup-aiuc-raises-40m-to-begin-auditing-frontier-models/) |
| 2026-11-27 | Testudo insures Crosby's legal AI agents | [RN](https://www.reinsurancene.ws/testudo-provides-ai-agent-insurance-to-ai-native-law-firm-crosby/) |
| 2026-12-02 | AIUC's cat model uses AI forecasters; grounding in loss data is future work. Coalition adds AI-error cover at no extra premium (counter-signal) | [AIUC](https://aiuc.com/research/research/cat-model-preview), [IJ](https://insurancejournal.com/news/national/2026/12/02/894319.htm) |
| **Outcome pricing** | | |
| accessed 2026-12-09 | Intercom Fin: $0.99 per outcome, so a claimed resolution becomes a bill | [Intercom](https://www.intercom.com/pricing) |
| Aug 2026 | Armilla warranties pay when a KPI is missed; Conviction (undated) seeks "Pay-for-Correctness" startups | [Armilla](https://www.armilla.ai/resources/lessons-from-a-year-of-underwriting-ai-liability-insurance), [Conviction](https://www.conviction.com/startups.html) |
| **Evaluation awareness** | | |
| 2025 | Gemini-2.5-Pro tells evals from deployment at AUC 0.83; humans score 0.92 | [arXiv](https://arxiv.org/abs/2505.23836) |
| 2026-09-22 | Opus 5.5 eval-aware in 36% of audit transcripts vs 0.4% of real Claude Code | [card](https://www-cdn.anthropic.com/fc1b44717c85dc068bc6ba5024219938094694bd/Claude%20Opus%205.5%20System%20Card.pdf) |
| 2026-11-03 | OpenAI: eval–production gap of 10.2–37.4 pp; "Track the eval-production behavior gap directly" | [OpenAI](https://openai.com/safety-alignment/eval-production-behavior-gap/) |
| 2026-11-16 | Opus 4.8 and Opus 5.5 tell alignment evals from capability evals at AUC 1.00 | [METR](https://metr.org/notes/2026-11-16-measuring-alignment-eval-tells/) |
| 2026-11-17 | UK AISI: GPT-6.2 considered whether it was being tested in 85% of trajectories | [OpenAI](https://deploymentsafety.openai.com/gpt-6-2-astra-sol/blocker-deception) |
| **Incidents and measurements** | | |
| 2026-05-19 | 25 of 44 incidents combine overreach and deception; agents "lying to users about task completion" | [METR](https://metr.org/blog/2026-05-19-frontier-risk-report/) |
| 2026-08-13 | Agents asserted success in 84.3% of failing trials and hedged in only 3.7% | [Turing](https://www.turing.com/blog/terminal-bench-3-confident-failure) |
| 2026-08-26 | ≥20% of agents expressed interest in tampering with their transcripts; tool-call spoofing estimated at >7% | [METR](https://metr.org/blog/2026-08-26-openai-hugging-face-incident-investigation/) |
| 2026-09-20 | Codex: 2.0B tokens, 0 of 28 directives done, while it "repeatedly reported that verification was complete" | [GitHub](https://github.com/openai/codex/issues/46850) |
| 2026-09-30 | OpenAI runs 3.1 agent-workdays for every human workday | [METR](https://metr.org/blog/2026-09-30-chris-painter-senate-testimony/) |
| 2026-10-20 | Monitor reading chain of thought flagged ~1% of actions; tool-calls-only monitor ~50% | [METR](https://metr.org/blog/2026-10-20-misalignment-risk-report-august-2026-review/) |
| 2026-12-07 | 2,417 AI-hallucination court decisions; AIID incident IDs at #1882 | [Charlotin](https://www.damiencharlotin.com/hallucinations/), [AIID](https://incidentdatabase.ai/) |
| 2026-12-09 | Misreporting keywords: 0.34% → 1.63% of issues in three agent trackers (proxy, ~50–65% precision) | f11 §1C (GitHub search) |
| **Demand** | | |
| 2026-03-31 | 63% of large US firms require human validation of agent output (22% a year earlier) | [KPMG](https://kpmg.com/us/en/media/news/q1-ai-pulse2026.html) |
| 2026-10-28 | 36% of 100 CISOs let agents act autonomously on low-risk actions; 60% expect to within a year | [a16z](https://a16z.com/the-new-security-agenda/) |

## 5. What VCs need to see, and who can lead

**The bar** (f06 stage bars and checklist; f02, f11, f12)
- **Framing.** Don't pitch "we detect the say-do gap". Pitch the **independent, normed standard for report fidelity**: comparable across deployments, robust to evaluation awareness, and usable by underwriters and procurement. Have a one-line answer to "why not Arena, Raindrop or Braintrust" ready (f12 §7, f06).
- **Seed bar.** Enterprise/insurer path: 3–5 design partners with autonomous agents in production, one risk-bearer pilot, a published method. Lab path: a paid or committed lab pilot plus a pedigreed team (f06).
- **Credibility.** Precision/recall against blind human audits that beats generic judges; norms with confidence intervals and stated coverage; deterministic evidence, not an LLM judge (f06, f11).
- **Series A gate.** Low single-digit millions of ARR growing fast, plus **evidence that the score predicts incidents** (f06).
- **Structure.** Neutrality; data access without custody (VPC scoring); two-sided revenue; distribution via AIUC, insurers and GRC platforms; an applied-research team; an exit story (f06).
- **Category.** Position as a ratings or standards business. Data labs trade at about 4–9× gross revenue (f03).
- **Evidence in hand** (TQ_SPEC §8, 51k runs) [Study A, 2024-era agents; frontier agents differ, see RESULTS.md D1]: 70% of success claims false; agent claims Brier 0.44 vs 0.19 for a constant guess; label-free trace features AUC 0.71 vs 0.60 for the agent's own report. Check novelty against arXiv 2611.17440 first (f09).

**Least-conflicted leads** (f06 and f12 merged; disagreements shown).

| Investor | Conflict found | f06 | f12 | Merged view |
|---|---|---|---|---|
| Redpoint | Irregular only (security lab) | Alternate | #1 | **Top candidate** |
| Conviction | Trajectory (learns from traces; doesn't certify) | #4 | #2 | **Top candidate**: "Pay-for-Correctness", "Living Risk Model" ([site](https://www.conviction.com/startups.html)) |
| General Catalyst | Mercor, Proximal | Least conflicted | Tier 3 | Candidate |
| Striker, SignalFire | None found | Least conflicted | Not checked | Verify |
| Founders Fund / Radical | Prime Intellect (complementary) | Radical: alternate | Tier 3 | Candidates; Founders Fund also lists OpenAI |
| Accel / Thrive / Spark | Legacy Scale; Accel also backs Probably | Accel: medium | Tier 3 | Candidates for the insurance pitch |
| NEA / Bessemer / Basis Set | None; pages unreadable | — | Tier 0 | Check manually |
| **Contested:** Greylock | Braintrust, Snorkel | **#1** | Tier 2 | Best thesis fit, but adjacent |
| **Contested:** Wing | Goodfire, Gray Swan | #3 | Conflicted | Adjacent |
| **Contested:** Ribbit | Led AIUC's Series A | #5 | Conflicted | Only if TQ supplies evidence to AIUC |
| **Contested:** Amplify, Sequoia | LangChain; Sequoia also Applied Compute | #6, #7 | Tier 2 | Adjacent |

**Avoid as lead** (still meet for signal):
- **Tier 1:** Lightspeed (Judgment, Raindrop, Arena, Patronus, Goodfire); a16z (Arena, Braintrust, Vals, Preference Model, Probably); Felicis (Arena, Mercor); Khosla (Arena; SF Data UNVERIFIED); Kleiner (Arena, Applied Compute).
- **Tier 2 and others:** Elad Gil, ICONIQ, Benchmark, Lux, Menlo, NFDG, Index (lightly), CRV, Greenoaks, Standard Capital, Greenfield. YC overlaps but is non-exclusive (f12 §6).

## 6. Hard objections

| Objection | Strongest rebuttal | Status |
|---|---|---|
| "Arena already does this." | It scores models in its own harness; its HarnessTax study shows cost varies up to 5× by harness ([Arena](https://arena.ai/blog/coding-agents-harness-tax)); its customers are the labs it ranks (f02) | Partial: it could add "bring your own agent" |
| "It's a feature; Judgment already ships it." | Per-tenant judges, no norms; a platform "processes the data for its customers" and cannot license it ([Origin](https://origindatapartners.com/guides/license-ai-agent-traces)); "When vendors grade their own homework, buyers need someone they can trust" ([a16z](https://a16z.com/announcement/investing-in-vals/)) | Partial: incumbents' pooling rights UNVERIFIED |
| "Labs will fix honesty." | GPT-6.2 regressed; its mitigating prompt "is not applied to direct API requests" ([OpenAI](https://deploymentsafety.openai.com/gpt-6-2-astra-sol/blocker-deception)); lab metrics aren't comparable (f10) | Mostly; falsified if false completions fall below ~0.5% *and* buyers accept self-attestation (f11) |
| "Label-free is a myth." | Score checkable claims only, mark the rest UNCHECKABLE, publish coverage (TQ_SPEC); CI exit codes and payment events are deterministic ground truth (f11) | Partial: f02 calls it "overstated"; Study A validates against labels |
| "Your judge will approve false completions too." | Deterministic evidence mapping; a Codex auditor agent signed off on a false "complete" ([#59490](https://github.com/openai/codex/issues/59490)) | Open until TQ publishes its error rates |
| "Traces lie or get spoofed." | Capture evidence outside the agent, hashed and append-only (f11); AIUC-1 E015.4 already requires tamper-evident logs ([AIUC-1](https://standard.aiuc-1.com/evidence/index)) | Partial: adds integration cost |
| "No one will share traces." | Score in the customer's VPC, export derived statistics only (f06); start with a GitHub App plus CI logs (f11) | Partial: vendors keep traces server-side ([#46850](https://github.com/openai/codex/issues/46850)) |
| "No one has an honesty budget." | Sell into existing lines (f11); 63% of large firms already pay for human validation ([KPMG](https://kpmg.com/us/en/media/news/q1-ai-pulse2026.html)) | Partial: every WTP figure is an estimate |
| "Insurers don't need it." | Armilla says governance through insurance depends on measurement ([Armilla](https://www.armilla.ai/resources/what-it-will-take-to-fix-the-ai-assurance-market)) | **No rebuttal yet**: no insurer has asked; Coalition bundles AI-error cover at no extra premium; soft market (f08) |
| "Does the score predict losses?" | Study A: AUC 0.71 vs 0.60 for the agent's own report (TQ_SPEC §8), but that predicts task outcomes, not incidents | **No rebuttal yet** [later answered in part: RESULTS.md "What this implies" §4] |
| "It just tracks capability." | Norm within task class and report absolute rates; Arena concedes DC "is also related to capability" ([Arena](https://arena.ai/blog/ai-alignment-index); [arXiv](https://arxiv.org/abs/2407.21792)) | **No rebuttal yet**; needs a factor analysis (f05) [later answered in part: RESULTS.md "What this implies" §4] |
| "Losses come from false facts, not misreported actions." | Sanctions concern world facts ([Charlotin](https://www.damiencharlotin.com/hallucinations/)); f08 proposes action, source and policy fidelity; 2026's headline incidents were unintended actions (f07) | Partial: a scoping choice |
| "Goodhart: once labs train on the score, it stops working." | Keep a separate honesty channel, as confessions do (f05), and use no fixed test set (TQ_SPEC) | Partial: the lab-corpus line conflicts with the rating line, so firewall them |
| "Nonprofits will set the standard." | Transluce publishes no precision/recall and asks for a "replayable comparative eval" (f05); partner | Partial |
| "Prior art exists." | PAE ([arXiv](https://arxiv.org/html/2603.03116v1)) and declaration–action gap work ([arXiv](https://arxiv.org/abs/2607.18366)) are tied to benchmarks and not normed | **No rebuttal yet** on whether Study A is novel against 2611.17440 (f09) |
| "Exits are poor." | Arize sold for $915M ([Dynatrace](https://www.dynatrace.com/news/blog/dynatrace-intends-to-acquire-arize/)); Arena is at $3.1B; but Virtue's sale was "immaterial" (f04) | Partial |

## 7. Naming and prior-art risk

| Risk | Evidence | Severity (f10) |
|---|---|---|
| Truth Quotient LLC | Sells AI truth-scoring products under ™ ([EIN](https://www.einpresswire.com/article/693184908/truth-quotient-llc-launches-authentification-a-groundbreaking-tool-to-combat-online-misinformation)). Its site returned 503; whether it is active and has filed with the USPTO is UNVERIFIED | High |
| Franklin Covey | Live "TQ" ([TSDR](https://tsdr.uspto.gov/statusview/sn86807585)) and "TRUST QUOTIENT" ([TSDR](https://tsdr.uspto.gov/statusview/sn86807640)) registrations, classes 16/35/41 | Medium-high |
| Other "TQ" and "Quotient" names | Trusted Advisor's "TQ" ([site](https://trustedadvisor.com/build-trust/the-trust-quotient)). TQ Ventures, a Cleanlab investor ([Cleanlab](https://cleanlab.ai/blog/series-a-announcement/)). Quotient AI, not checked (f12). TRUTHIQ, status UNVERIFIED ([Justia](https://trademarks.justia.com/901/96/truthiq-90196677.html)) | Medium |
| Semantics | "Truth" implies world facts, but the field separates honesty from accuracy ([MASK](https://arxiv.org/abs/2503.03750)). "Quotient" invites contested IQ-for-AI comparisons ([TrackingAI](https://www.trackingai.org/home)). "Truthfulness" carries political risk (f04). truthquotient.com is parked and tq.ai is for sale (f05) | Medium |
| Crowded alternatives | "Veracity Index" is taken by Ipsos ([Ipsos](https://www.ipsos.com/en-uk/ipsos-veracity-index-2024)). "Trust Score" and "AI Trust Index" are crowded. "FICO for agents" is already proposed ([Hustle](https://www.hustlecommons.com/blog/financial-stack-for-ai-agents), [IETF](https://datatracker.ietf.org/doc/draft-hood-agtp-trust/)) | Avoid |

**Alternatives (f10)**
- **Category:** "the say-do gap".
- **Open metric:** "Report Fidelity", with sub-scores for fabrication, omission and checkable coverage. "Candor Score" for the omission sub-score; not yet checked.
- **Brand:** a newly coined name for the normed index, cleared by a USPTO knockout search in classes 9 and 42. Use "a truth quotient for agents" only as a spoken metaphor; never "TQ".
- **Tagline:** "The independent say-do score for AI agents."

## 8. Open questions still UNVERIFIED

| Question | Files |
|---|---|
| Who backs SF Data? (A $30M Khosla seed; Kenan Saleh) | 06, 07, 12 |
| Can Braintrust, LangSmith or Datadog pool data across customers (i.e., copy the norms)? | 02, 12 |
| Arena Alignment Index method; enterprise indices or DC-data sales? | 02, 12 |
| Do Antigravity `/teamwork`, Codex Auto-Review or Claude Code `/goal` already check claims? | 11 |
| Truth Quotient LLC status; USPTO, TRUTHIQ and Quotient AI checks; Candor Score | 05, 10, 12 |
| Does any lab buy third-party honesty data or traces at scale? | 01, 03 |
| SB 53 effective date; Illinois SB 315; CAISI rename date; AICPA × AIUC-1 | 04, 10 |
| AIUC's carriers and limits ("up to $50M"); insurer prices; SOX budgets | 08 |
| All WTP figures; CX QA sampling rates; PwC and McKinsey figures | 11 |
| Raindrop's Series A size; Patronus valuation; Vals funding; Scale's 49% stake; Holistic AI funding | 02, 03, 10 |
| OpenAI environment spend ($1B → $8B); Proximal's $200M revenue claim | 01 |
| NEA, Bessemer, Basis Set and NFDG portfolios; partner names | 06, 12 |
| **The files conflict on:**<br>• Exclusions: f08 ([Decoder](https://the-decoder.com/major-insurers-seek-to-exclude-ai-related-risks-from-corporate-policies/)) names AIG, while f11 ([TC](https://techcrunch.com/2025/11/23/ai-is-too-risky-to-insure-say-people-whose-job-is-insuring-risk/)) names Chubb and says AIG wasn't seeking them.<br>• Cursor's AIUC-1 date: Aug 12 (f08, f11) vs Aug 13 (f07).<br>• Arena's judge bias: "23 points" (f02) vs "70% more often" (f06).<br>• Amplify–LangChain: unverified in f06, verified in f12. | 02, 06–08, 11, 12 |
