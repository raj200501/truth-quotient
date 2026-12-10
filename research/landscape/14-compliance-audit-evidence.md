# 14. Compliance and audit evidence for AI-authored and AI-approved code changes

Researched 9 December 2026 with web search and page fetches only. No money spent, no sign-ups. Some primary texts were
behind a registration wall or blocked our fetcher: the AICPA Technical Q&A text, the ISO standards, two PwC pages and the full
AICPA exposure draft. For those we rely on secondary summaries and say so. "Fact" means the cited source says it, and
every fact carries a URL and date. "Inference" means it is our reading. Facts dated before 2026 are marked *(older)*.
Terminology: NIST pages attribute their switch to the term "super intelligence (SI)" to a 29 September 2026 US executive
order; we found no independent corroboration. The PCAOB's November 2026 enforcement restructuring also names a "Super
Intelligence Unit" (per Debevoise). We keep "AI".
Fact-checked on 9 December 2026 against primary pages; see the "Fact check" section at the end. Inline markers:
[verified], [corrected: ...], [unverified] and [added in fact check].

## Summary
1. **Nothing mandates it.** No framework, auditor body or regulator we found requires random, independent re-verification of AI-written or AI-approved code changes. The rules are technology-neutral, and a documented approval plus testing satisfies them: a human's approval, or for SOC 2, per one audit firm (secondhand), an AI's approval with controls around the AI (§2, §4).
2. **Guidance is drifting toward the wedge's design without mandating it.** COSO's GenAI guidance (Feb 2026) asks for a "clear sampling rationale" when management relies on AI outputs as evidence for an ICFR control. It also lists risk-based sampling, drift monitoring and third-party validation. AICPA's SOC 2 exposure draft (announced 28 Oct 2026) adds AI points of focus. If adopted, it applies to engagements beginning on or after 31 Dec 2027, and early adoption is permitted. By our reading of A-LIGN's summary, none of the draft's AI points of focus covers AI-approved code (§2). [corrected: "effective no earlier than 31 Dec 2027" was wrong, because the draft permits early adoption. "None on AI-approved code" is our reading, not A-LIGN's statement.]
3. **AI approval became a standard platform feature in H2 2026.** Since 1 Sep 2026 (public preview, off by default), a Copilot approval can count toward a repository's required approvals once an admin enables it [verified]. Anthropic's Claude Ship (with Claude Approvals in beta, Nov 2026), Qodo, CodeRabbit, Cursor and Dash0 also approve. None of these products documents a random holdout of live approvals (§3). Inside Anthropic, though, humans review "a risk-weighted sample" of Claude's automated approvals (Jul 2026). Sampled re-review is therefore already an in-house practice at one approver vendor. [corrected: the heading said "platform default", but GitHub's setting is off by default. The Anthropic practice was added in the fact check.]
4. **Auditors test AI-approved changes like any other change.** A common SOC 2 starting point for daily or event-driven controls (populations of 250 or more) is 25 items, expanding to 40 and then 60 on deviations. It comes from one CPA firm's published table, and no standard fixes the number. [corrected: the source calls the table "a sense check, not a rule"; it is not guidance.] With zero deviations, 25 items bound the deviation rate only at about 11% and 60 items at about 5% (95% confidence). Bounding a 2.5% escape rate needs 119 clean items (§4).
5. **Auditor engagement is real but thin.** Intercom engaged Schellman before letting AI approve 19% of PRs (Apr 2026) [verified]. A-LIGN reportedly accepts AI review for SOC 2 only with controls around the tool, plus evidence of "drift/hallucination monitoring" (secondhand, posted 16 Jul 2026). [corrected: the date was Jun 2026, which is when the thread opened.] We found no public exception, qualified opinion, or auditor re-performing AI reviews (§4).
6. **Regulated finance keeps humans as approvers.** DORA's 2024 RTS requires independent change approval and source-code review. APRA (Apr 2026) says AI-assisted development is straining change-management controls. MAS (Oct 2026) and FINRA (Dec 2026) say nothing about code. The OCC and Fed put GenAI and agentic AI outside their revised model-risk guidance (Apr 2026). Deutsche Bank says it never lets developers deploy AI-generated code without review (§2, §4).
7. **The evidence layer is crowded.** Kosli, JFrog AppTrust, Entire ($60M seed) and Agent Trace cover provenance and attestation; Microsoft's internal agent, Petual ($25M Series A) and Fieldguide automate auditors' attribute testing; AICPA+AIUC sell a CPA-only SOC 2 + AIUC-1 engagement. We found no AI-approval-specific control from Vanta, Drata or Secureframe (§5).
8. **Compliance budgets are small; the auto-approval money is engineering's.** A SOC 2 change-control owner pays roughly $10–30k for the Type 2 audit and about $20k (median) for a GRC platform. AI review costs about $15–25 per PR. Inference: a compliance-only sale caps at tens of thousands of dollars a year. A larger contract has to be justified by reviewer time saved (§6).
9. **Strongest evidence the need is real.** Mainstream tools now let a non-deterministic AI satisfy required approvals. COSO, A-LIGN (secondhand), Gartner and KPMG each say AI outputs or AI approvers need added monitoring, sampling or validation. KPMG adds that vendor SOC reports may not cover agent-specific risks. No approver product documents a random holdout that would measure its false-approval rate on live changes. The closest practice is Anthropic's in-house human review of a risk-weighted sample of its own automated approvals; the sample is not random and its rate is not disclosed (Jul 2026) (§7).
10. **Strongest evidence it is not.** The control is satisfied by an approval record; Ona treats a human's merge click as "the traceable approval event for SOC 2". Auditors do not test whether approvals were correct. Adopters report revert or incident rates of 0–0.53% for AI-authored or AI-approved changes and monitor them in-house; Anthropic even samples its own approvals in-house. A SOC 2 attestation opinion needs a licensed CPA (§8). [corrected: "an attestation opinion" was too broad. The CPA requirement is stated for SOC 2 engagements under AICPA standards.]

---

## 1. Question and scope
The proposed wedge is an independent service with five parts:
- It randomly samples AI-written, AI-approved and auto-merged code changes for deep verification.
- It bounds the escape (defect) rate statistically.
- It sets how much autonomy each agent gets under an escaped-failure budget kept current by random audits (see RESULTS.md E6, E6b and E10; E6's first controller locked itself out).
- It packages the result as audit-ready evidence.
- Its labels accumulate into a proprietary dataset of verified production failures.

This file asks four questions:
- What do compliance regimes and auditors require or recommend for AI-written and AI-approved changes?
- Are auditors testing them already, and how?
- Who already sells evidence or compensating controls?
- Who pays, and how much?

We looked hardest for evidence that the need is already served or unwanted.

## 2. What the rules say (December 2026)

### 2.1 SOC 2 (AICPA)
| Item | Status and date | What it says that bears on AI-written or AI-approved changes |
|---|---|---|
| Trust Services Criteria (2017, points of focus 2022), CC8.1 change management | In force | Technology-neutral. A practitioner analysis quotes CC8.1's point of focus "A process is in place to approve system changes prior to implementation" and notes it names no approver ([YSecurity, 23 Sep 2026](https://ysecurity.io/blog/agentic-sdlc-code-review-soc-2/)). The author leads GRC at Augment Code, which sells an AI reviewer. |
| AICPA Technical Questions and Answers (Q&A) section 9561, effect of a service organization's use of AI on SOC 1 and SOC 2 | Issued 11 Sep 2026 (nonauthoritative Q&A) | It creates no new SOC model or criteria. AI matters where it affects in-scope services, risks and controls. Third-party AI is handled through the subservice-organization concept. A CPA firm's summary does not mention AI performing controls such as code review or approval ([Schneider Downs, 30 Sep 2026](https://schneiderdowns.com/our-thoughts-on/ai-in-soc-examinations-what-the-aicpas-new-tqa-section-9561-means-for-service-organizations/)). We could not read the Q&A itself; it sits behind registration. |
| Exposure draft of revised TSC | Dated 27 Oct and announced 28 Oct 2026. Comments close 15 Jan 2027. If adopted, effective for engagements beginning on or after 31 Dec 2027, "with early adoption permitted" ([Journal of Accountancy, 28 Oct 2026](https://www.journalofaccountancy.com/news/2026/oct/aicpa-proposes-improvements-to-soc-2-trust-services-criteria/)) | AI-specific points of focus appear in 17 criteria ([A-LIGN summary, 5 Nov 2026](https://www.a-lign.com/articles/proposed-soc-2-trust-services-criteria-updates-what-you-need-to-know)). Examples: model drift in risk assessment (CC3.3), access structures that "consider AI agents" (CC5.1), and output monitoring, drift detection and "human review or override" (PI1.4). Old CC8 change management becomes new CC7.1–7.3. Its AI points of focus cover changes to data affecting AI components and adversarial inputs. A-LIGN lists every AI point of focus with a page reference. None is on AI-generated code or AI approval of changes. That is our reading of the list; A-LIGN does not say it. A-LIGN also notes that points of focus "are not controls and they are not requirements". It adds that the AICPA's guidance for systems with AI components is still under development. [corrected: the "none addresses" conclusion was attributed to A-LIGN, and the article's date is 5 Nov 2026. The 17 criteria and the effective date are verified.] |
| AICPA + AIUC joint offering (SOC 2 + AIUC-1) | Announced 19 Oct 2026; the AICPA page also shows 18 Oct. The AICPA release expects a full launch in early 2027. On the JofA podcast, the AICPA's Amy Pawlicki said "this joint engagement is reserved for licensed CPAs only", because SOC 2 engagements "can only be performed by licensed CPAs" ([AICPA, 19 Oct 2026](https://www.aicpa-cima.com/news/article/auditors-meet-urgent-demand-for-ai-assurance-with-new-offering-from-aicpa-and-aiuc); [JofA podcast, 24 Nov 2026](https://www.journalofaccountancy.com/news/2026/nov/what-soc-2-plus-aiuc-1-adds-to-ai-assurance.html)). [verified. The launch timing comes from the AICPA release; the podcast gives no launch date.] | Certifies "specified agents and their platforms", with quarterly technical testing. It covers the vendor's agent, not a customer's stream of changes. |

Context (fact): a Cloud Security Alliance note says auditors are "filling that vacuum on their own." It adds that "two AI companies can each hold a clean SOC 2 Type II report while having tested entirely different control sets" ([CSA, 30 Aug 2026](https://labs.cloudsecurityalliance.org/research/csa-research-note-soc2-ai-controls-gap-20260830-csa-styled/)).

### 2.2 SOX / ICFR (PCAOB, COSO, audit firms)
- **PCAOB (fact).** We found no PCAOB standard or staff guidance on issuers' AI-performed controls or AI-written code.
  - Audit firms (PwC, Baker Tilly) and investor groups asked the PCAOB to prioritize staff guidance on AI ([Bloomberg Tax, 12 Aug 2026](https://news.bgov.com/financial-accounting/auditors-investors-press-us-watchdog-to-fast-track-ai-guidance)).
  - In November 2026 the PCAOB restructured enforcement, adding a unit for misconduct involving "Super Intelligence" in audits. It adopted no new AI standards ([Debevoise, 12 Nov 2026](https://www.debevoise.com/insights/publications/2026/11/pcaob-unveils-new-specialized-enforcement-units)).
- **COSO, *Achieving Effective Internal Control Over Generative AI* (Feb 2026; fact, from the PDF).** It is a COSO-commissioned paper, not an amendment to the 2013 Framework. Its authors are from Arizona State, Duisburg-Essen, Brigham Young, EY and Meta ([PDF copy](https://auditoresinternos.es/wp-content/uploads/2026/02/Achieving-Effective-Internal-Control-Over-Generative-AI_COSO_compressed.pdf); [IIA coverage, 11 Mar 2026](https://internalauditor.theiia.org/en/articles/2026/march/coso-issues-genai-guidance/)). Its relevant passages:
  - It defines AI *reliance* as management depending on AI outputs "as part of the evidence supporting an ICFR control's design or operating effectiveness".
  - When reliance exists, evidence should include "Clear sampling rationale and exception resolution". [verified]
  - Human-in-the-loop review "ranges from full re-performance of AI outputs to risk-based sampling of exceptions". Other approaches it lists are performance testing, multi-model validation, "continuous monitoring of AI outputs for anomalies or drift", and "Third-party validation: independent review or certification of AI models and outputs". [verified. COSO presents these five as "leading approaches" drawn from "emerging-industry practice", not as requirements.]
  - "CI/CD practices should include independent validation steps (human or automated) for AI-related changes." [verified. Context: the sentence sits under Principle 11, general controls over technology. It refers to changes to GenAI models and their configurations, prompts and retrieval indexes, which COSO treats as configuration items. It is not about code that AI writes.]
  - Its worked example is a GenAI agent that auto-posts only above a "validated threshold". Changing the threshold requires "multi-party approval, logged evidence, post-change sampling to confirm accuracy, and regular monitoring for changes in model behavior."
  - Its only coding example is "Human programmer uses GenAI to write code, which they then review."
  - It explicitly does not restate "non-AI change management" ITGC guidance.
- **Audit-firm commentary.**
  - Protiviti *(older)*: external auditors have been "extremely cautious" about relying on work performed by generative AI. Teams should be ready to explain human review of AI-generated work or face substantive testing ([Protiviti, 29 Oct 2025](https://blog.protiviti.com/2025/10/29/calmer-audits-higher-bar-2025-sox-compliance-trends-and-update/)).
  - KPMG warns that agentic workflows can collapse segregation of duties. It says entities "may have limited ability to rely on vendor-provided controls to address reliability of AI generated outcomes", and that SOC 1 control objectives may not cover agent-specific risks ([KPMG, 2026](https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/agentic-ai-workflows-in-financial-reporting.pdf)).
  - PwC's *Earning autonomy* framework covers "the evidence and monitoring required to enable greater autonomy" in financial reporting. It observes that most live deployments still have "human oversight remaining in place for each instance" ([PwC, 24 Nov 2026, per search excerpt; page blocked to our fetcher](https://www.pwc.com/us/en/services/consulting/risk-regulatory/enterprise-risk-management-controls/internal-audit-services/earning-autonomy.html)).
  - None of the Big Four publications we found addresses agent-authored pull requests specifically.
- **Inference.** COSO's language is the closest thing to an authoritative description of the wedge's control pattern: a validated threshold, sampling, drift monitoring and third-party validation. It is guidance, though, and it is written for finance processes, not code. A SOX auditor would read it for AI used *in* ICFR, and would apply it to code only where AI approves changes to in-scope financial systems. Public examples of that are rare (§4.2).

### 2.3 ISO/IEC 42001 and ISO/IEC 27001
- **ISO/IEC 42001 (fact).**
  - It is a management-system standard, and each organization sets its own certification scope.
  - We found no requirement specific to AI-written code or AI approval.
  - A-LIGN reportedly described human oversight tiered by risk. A no-human case could be made for low-risk changes if the process fits the organization's change controls ([Vanta community, comment posted 16 Jul 2026 in a thread opened 3 Jun 2026](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e), secondhand).
  - Rewind mapped its AI approver to 42001 Annex A.9.3 and Clause 9.1 ([Rewind, 1 Jun 2026](https://rewind.com/blog/ai-approve-pull-requests-safely/)).
  - "700+ companies have publicly announced a certificate, as of 7 December 2026". The tracker dates 379 of them to 2026 so far, against 169 in all of 2025 ([XTrace tracker, updated 7 Dec 2026](https://xtrace.ai/iso-42001)). [corrected: the file said about 328 companies, 186 of them in 2026, as of 24 Nov 2026. The tracker now shows the figures above, and we could not re-check the older ones.] BSI reached its 50th certificate on 21 Oct 2026 and announced it in November ([BSI, Nov 2026](https://www.bsigroup.com/en-US/insights-and-media/media-center/press-releases/2026/november/bsi-awards-its-50th-iso-iec-42001-certificate/)). [corrected: the milestone was 21 Oct, not November.]
- **ISO/IEC 27001:2022 Annex A 8.32 (fact, from a vendor summary seen in search results; we could not read the standard).** Changes must go through change-management procedures and be assessed, authorized, tested and recorded ([HighTable](https://hightable.io/iso27001-annex-a-8-32-change-management)). Rewind maps its AI approver to A.8.32.2–.3 (link above).
- **Inference.** 42001 is where risk-tiered human oversight of AI is most naturally argued. Its certification bodies audit whether an AI management system exists, not whether a given approver's error rate is bounded.

### 2.4 EU AI Act
- **Timing (fact).** The Digital Omnibus moves stand-alone (Annex III) high-risk obligations to 2 December 2027 and product-embedded (Annex I) obligations to 2 August 2028. The Council gave its final approval by 9 July 2026. [unverified: neither cited source gives the earlier date of 29 June 2026. Lewis Silkin reports the Council's "final green light" without a date, and Gibson Dunn predates it.] ([Lewis Silkin, 9 Jul 2026](https://lewissilkin.com/insights/2026/07/09/council-of-the-eu-gives-ai-omnibus-final-green-light-102nbb1); [Gibson Dunn, 27 May 2026](https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/)).
- **Providers' quality management (fact).** Article 17 requires providers of high-risk systems to document "techniques, procedures and systematic actions to be used for the design, design control and design verification" and "examination, test and validation procedures" ([AI Act Service Desk, Art. 17](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-17)).
- **Coding assistants (inference).** A general-purpose coding assistant is probably not a high-risk system, because classification follows the use case. Only secondary guides found in our searches say so; we found no official position. If one were high-risk, the Article 14 human-oversight duties would apply ([AI Act Service Desk, Art. 14](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14)).
- **Inference.** The Act creates no duty about AI-written code as such before December 2027. After that it matters only to teams building high-risk AI systems, through their QMS.

### 2.5 NIST (voluntary)
- **AI RMF (fact).** AI RMF 1.0 dates from January 2023 *(older)*. NIST's AI RMF page says that on 9 December 2026 NIST released a draft update, styled "Super Intelligence Risk Management Framework (SI RMF 2.0)", with comments due 8 February 2027 ([NIST AI RMF page, fetched 9 Dec 2026](https://www.nist.gov/itl/ai-risk-management-framework)). We have not read the draft. Search indexes had not yet picked it up.
- **SSDF (fact).**
  - The SP 800-218 Rev. 1 draft (SSDF 1.2) came out on 17 Dec 2025 *(older)* and is not final ([NIST SSDF news](https://csrc.nist.gov/projects/ssdf/news)).
  - NIST's May 2026 plan adds "AI as Code Producers" ("AI-generated code executed as the final product") and "AI as Process Participants" ("autonomous agents for build orchestration, testing, and deployment") ([NIST slides, 20 May 2026](https://csrc.nist.gov/csrc/media/presentations/2026/ssdf-update-and-devsecops-project/20260520-ogata-ssdf-devsecops.pdf)).
- **Agent standards (fact).** NIST's AI Agent Standards Initiative, launched in February 2026, focuses on agent security, identity and authorization ([NIST, Feb 2026](https://nist.gov/news-events/news/2026/02/announcing-ai-agent-standards-initiative-interoperable-and-secure)).
- **Inference.** SSDF 1.2 is the most likely future US text to name AI-generated code explicitly. It is a secure-development practice framework, so it would ask for review and testing practices, not escape-rate certification.

### 2.6 Financial-sector regulators
| Regulator / text | Date | What it says (fact) | Bearing on the wedge (inference) |
|---|---|---|---|
| EU DORA RTS on ICT risk management, Reg. (EU) 2024/1774 *(older)* | OJ 25 Jun 2024 | Art. 16(2)–(3): a procedure for "testing and approval of all ICT systems prior to their use and after maintenance", including "source code reviews covering both static and dynamic testing". Art. 17(1)(b): "mechanisms to ensure the independence of the functions that approve changes and the functions responsible for requesting and implementing those changes" ([Springlex text of Art. 16](https://www.springlex.eu/en/packages/dora/rts-rmf-regulation/article-16/), [Art. 17](https://www.springlex.eu/en/packages/dora/rts-rmf-regulation/article-17/)) | The strongest hard-law hook. An AI agent approving another AI agent from the same vendor raises an independence question for EU banks. Independent human approval satisfies the text, however. |
| OCC Bulletin 2026-13 / Fed SR 26-2, revised model risk guidance | 17 Apr 2026 | It replaces the 2011 guidance. "Generative AI and agentic AI models" are "not within the scope of this guidance". A request for information on banks' use of AI is planned. The guidance is non-prescriptive ([OCC, 17 Apr 2026](https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-13.html)) | US bank regulators have explicitly deferred agentic AI. There is no near-term US banking mandate. |
| APRA letter to industry on AI | 30 Apr 2026 | "The volume and speed of AI assisted software development is placing strain on the effectiveness of change and release management controls". It expects "robust security testing across AI‑generated code, software components and libraries" and "change control for AI implementations". [verified] It also observed that internal audit and risk functions are challenged: "Many lack the specialist skills and tools required to engage in AI assessment or audit. This is particularly true where agentic behaviour, automated decision making or AI assisted code generation were involved. As a result, assurance activities often lagged AI deployment." [added in fact check] Separately, it criticised entities "relying primarily on policy direction or detective, after-the-fact measures, rather than enforceable technical restrictions or robust preventative controls". That passage is about staff use of enterprise AI tools outside approved control frameworks, not about code or change control ([APRA, 30 Apr 2026](https://www.apra.gov.au/apra-letter-to-industry-on-artificial-intelligence-ai)). [corrected: the file implied the criticism of detective measures was about change control.] | The clearest regulator statement that AI-written code strains change control and that assurance over AI-assisted coding lags. APRA states its preference for preventive controls about staff AI-tool use. It does not say whether a detective control, such as a random post-merge audit, would satisfy it for code changes. |
| MAS Guidelines on AI Risk Management | Issued 7 Oct 2026; effective 7 Oct 2027 (§§5–6 by 7 Oct 2028) | They apply to "all FIs and all forms of AI technologies". Listed controls include "testing, human oversight, cybersecurity, monitoring and change management". Agentic AI consultation is planned for 2027 ([MAS, 7 Oct 2026](https://www.mas.gov.sg/news/media-releases/2026/mas-sets-out-supervisory-expectations-on-responsible-ai-adoption-by-financial-institutions)). Some consultation respondents worried the scope would capture firms whose AI use is limited to "low-risk productivity tools (e.g. Microsoft Copilot)", and asked for category-level inventory entries for such tools ([MAS response to feedback, 7 Oct 2026](https://www.mas.gov.sg/-/media/mas-media-library/publications/consultations/bd/2025/response-to-feedback-received-on-guidelines-on-artificial-intelligence-risk-management.pdf)) | No mention of coding. Coding agents fall under the generic inventory, materiality and oversight duties. |
| FINRA 2027 Annual Regulatory Oversight Report | Dec 2026 | AI agents that act with "minimal or no human validation introduce risks", "compounded by limited auditability". It recommends detailed activity logs and clear shutdown authority. 25% of member firms use GenAI ([InvestmentNews, 7 Dec 2026](https://www.investmentnews.com/independent-broker-dealers/finra-oversight-report-puts-ai-agents-private-credit-under-scrutiny/269350)) | No code-specific content. |
| Bank of England / PRA | 2026 | At BoE roundtables, participants said "the concept of having a 'human-in-the-loop' was also challenged by the rise of agentic AI"; the summary does not mention change management ([BoE, 16 Feb 2026](https://www.bankofengland.co.uk/minutes/2026/february/summary-of-ai-roundtables-feb-2026)). Our searches found no 2026 PRA statement aimed at AI agents or software development | Supervisory interest, no requirement. |

## 3. What the platforms enforce, and what they leave open
| Product | Date | Can an AI approval satisfy required review? | Random holdout, re-review or measured false-approval rate? |
|---|---|---|---|
| GitHub Copilot coding agent | Docs, current | When a developer asks Copilot to write a PR, that developer's "approval of a Copilot pull request won't count toward the required number. Another reviewer must approve" ([GitHub Docs](https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/review-copilot-prs)) | Not applicable (a human approves) |
| GitHub Copilot code review approvals | 1 Sep 2026, public preview | Yes, if enabled: the approval "counts toward the repository's required-approvals rule". It is off by default. Admins control it at enterprise, org and repo level, and repository admins choose which file paths Copilot may approve. A new push dismisses the approval. Copilot's per-review "approval assessment" alone does not count ([GitHub changelog, 1 Sep 2026](https://blog.github.com/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests/)). [verified] | None in the changelog, which mentions no sampling, audit or approval-quality metrics [verified]. Since 5 Nov 2026 the metrics API reports a review-feedback "addressed rate" ([changelog](https://github.blog/changelog/2026-11-05-usage-metrics-api-adds-code-review-details-and-addressed-rate)). Since 17 Nov 2026 Copilot audit data can flow to Microsoft Agent 365 ([changelog](https://github.blog/changelog/2026-11-17-monitor-github-copilot-activity-through-microsoft-agent-365)) |
| Anthropic Claude Ship (Claude Approvals, beta) | 24 Nov 2026 | Approves under a repo policy file. Anthropic recommends starting in observation-only mode. Branch protection still governs merges ([InfoWorld, 24 Nov 2026](https://www.infoworld.com/article/4252505/anthropic-launches-claude-ship-extending-ai-assisted-development-to-pull-request-approvals.html)) | Not mentioned for the product. Inside Anthropic, its Deputy CISO wrote: "Every approval is logged with the signals and reasoning behind it, and a risk-weighted sample is reviewed by humans". He lists "Sampling a percentage of all automated approvals" as a governance practice but gives no rate ([Anthropic, 21 Jul 2026](https://claude.com/blog/how-anthropic-secures-its-ai-native-software-development-lifecycle)). [added in fact check] Gartner's Nitish Tyagi: "AI models are inherently non-deterministic, which makes them unsuitable as the sole quality gate" (InfoWorld, cited in the previous column) |
| Qodo Auto Approval Workflows (beta) | 18 Nov 2026 | Counts "as one approval while required reviewers and code owners still apply". It has guards by repo, path and author, and re-checks every commit ([Qodo, 18 Nov 2026](https://qodo.ai/blog/introducing-auto-approval-workflows-and-agent-session-review)) | Not mentioned |
| CodeRabbit "merge low-risk changes" | Docs, undated | Merges via its GitHub App when risk is Minimal or Low; a human approval is optional ([CodeRabbit docs](https://docs.coderabbit.ai/triage/guides/merge-low-risk-pull-requests)) | Not mentioned |
| Cursor PR Routing & Approval | Docs, undated (served under Grok Build) | "can approve low-risk changes" ([docs](https://docs.grok.com/build/agents-window/approval-agents)) | Not mentioned |
| Dash0 AutoMerge | Compliance guidance, last updated 3 Dec 2026 | It recommends Auto-approve "not Auto-merge, for repositories in scope of an audit". "Talk to your auditor before you change how pull requests are approved." Auditors "usually test a sample of changes" ([Dash0 docs, 3 Dec 2026](https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance)) | A dry run compares its decisions with human reviewers. Its monitoring shows agreement with humans and "Incorrect approval" grades. It gives no sampling rate and does not recommend sampling auto-approved PRs |

Inference: the AI-approver products have converged on the same set of controls: policy, guards, per-commit re-check and audit logs. They omit, or only partly cover, three of the five approaches COSO lists:
- random or risk-based sampling with re-performance (no product documents it, but Anthropic describes an in-house, risk-weighted human sample of its own automated approvals);
- measured accuracy over time (only Dash0 shows agreement with human reviewers, and only on changes humans also reviewed, which are not a random sample);
- third-party validation (none).

These are also the three an approver cannot credibly certify for itself. That gap is real. It is also, as the round-1 incumbent audit noted, a sprint for any of these vendors to add a self-reported version. Anthropic's internal practice shows that at least one approver vendor already runs one.

## 4. Are auditors testing AI-approved changes, and how?

### 4.1 Standard attribute sampling (facts)
- **Linford & Co** (a CPA firm; *older*). Its Table 1 covers populations of 250 or more at a "minimum 90% confidence level"; the table itself is an image we could not read. Its worked example (a population of 389) runs:
  - The auditor tests 25 items.
  - One deviation expands the sample to 40, and a second to 60.
  - A third deviation means the control is not operating effectively ([Linford & Co, 23 Apr 2025](https://linfordco.com/blog/audit-sampling/)).
- **A 2026 SOC 2 guide's frequency table:**
  - Daily or event-driven controls: 25 items, rising to 40 and 60 after deviations.
  - Monthly controls: 2–4. Quarterly: 2. Weekly: 5–9.
  - "No number is required". AT-C 205 asks for a sample large enough to keep sampling risk "acceptably low".
  - Its large-population figures rest on 90% confidence and tolerable deviation rates of 5–10% ([soc2auditors.org, updated 20 Oct 2026](https://soc2auditors.org/insights/soc-2-sample-size/)). The guide takes them from Linford's table: 25/40/60 at an 8–10% tolerable rate, 40/60/90 at 5–7%. It calls its table "a sense check, not a rule". [verified]
- **What gets tested.** The guide's worked change-management example has about 1,100 deployments a year. For each sampled deployment, the evidence is:
  - the merged pull request with its reviewer and approval time;
  - the branch-protection settings in force throughout the period, and the log of anyone who bypassed them;
  - a deployment record tying the release to a commit and an approved change.

  A separate control covers the emergency path. The guide's example deviations are an approval by the change's own author and an approval given after merge (same source). [corrected: the earlier three-item list was a loose paraphrase.] Every attribute concerns whether and when an independent approval happened, not whether the change was correct.
- **Statistical ceiling (our computation, exact binomial, zero deviations):**

| Items tested, all clean | Deviation rate ruled out at 90% | at 95% |
|---|---|---|
| 25 | above 8.8% | above 11.3% |
| 40 | above 5.6% | above 7.2% |
| 60 | above 3.8% | above 4.9% |

Clean items needed to rule out a rate above 5%, 2.5% and 1% at 95% confidence: 59, 119 and 299. Suppose the true rate of wrongly approved changes is 2%. Then a 25-item sample contains no bad item 60% of the time, and a 60-item sample 30% of the time.

**Inference.** Audit sampling tests whether a control *operated*: an approval exists, came before deployment, and CI passed. It is not built to test whether approvals were *correct*, and its precision of 4–11% is far coarser than the 1–3% escape rates a fast lane would be run against. Our studies suggest a correctness test would catch failures in practice:
- Blind AI reviewers still pass about 3 in 10 failed completions.
- In a pre-registered test they were fooled by stronger agents' failures 40% of the time, against 29% for weaker agents (`research/RESULTS.md`, D5/D8).

The bounded escape rate is therefore an engineering metric that auditors do not currently demand. The audit-shaped version of the wedge would be *management's monitoring control* over an AI-performed review control (COSO Principle 16 plus its GenAI approaches). Auditors would test that control at monitoring-control frequency, e.g. 2–4 instances for a monthly review.

### 4.2 What is publicly known about real engagements
| Organization | AI approval or auto-merge | Compliance and auditor statement (fact) | Random re-review of AI approvals? | Outcome metric used |
|---|---|---|---|---|
| Intercom ([21 Apr 2026](https://intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe)) | 19.2% of PRs "fully auto-approved by AI" (chart caption; the text says "over 19%") [verified] | "We engaged our auditors, Schellman, early, before we scaled" and worked with them to confirm that its automated review processes and evidence meet SOC 2, HIPAA, ISO 27001, ISO 42001 and AIUC-1, "among others". "The evidence an auditor expects to see is the same whether a human or an AI approved the change." No audit opinion is disclosed [verified] | None described [verified]. Engineers can request human review on demand | Reverts: AI-authored 0.53% vs human 5.39% (backend), 0.22% vs 2.00% (frontend). A pilot of over 100 PRs had zero reverts of AI-approved PRs |
| Rewind ([1 Jun 2026](https://rewind.com/blog/ai-approve-pull-requests-safely/)) | About 40% auto-approve | Mapped to SOC 2 CC8.1, ISO 27001 A.8.32 and ISO 42001. The GRC lead was involved from the start. "Change management is an audited control." A human must click merge on any PR authored by an agent or bot; other PRs may use GitHub auto-merge | No. A quarterly "sampled read of the bot's comments for drift" samples comments, not PRs | Reverts and incidents linked to AI approvals: zero so far |
| Ona ([9 Apr 2026](https://ona.com/stories/auto-approving-low-risk-prs)) | Agent approves low-risk PRs; "a person always clicks the merge button" | "That merge is the traceable approval event for SOC 2" | Not mentioned | Not mentioned |
| Vercel ([6 Apr 2026](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review)) | 58% of PRs in its largest monorepo merge without a human reviewer; Vercel Agent approves to satisfy branch protection | No compliance statement found | Not described | Zero reverts of auto-merged PRs during the experiment. [unverified: the page returned 404 on 9 Dec 2026. One round-1 audit instead cites 0.2% reverts for Vercel's low-risk PRs, and another gives 0.2% for PostHog.] |
| PagerDuty ([8 Jul 2026](https://www.pagerduty.com/eng/before-ai-ships-code-show-me-the-receipts/); [27 Aug 2026](https://www.pagerduty.com/eng/ai-coded-it-ai-shipped-it-who-owns-it/)) | "we are not letting agents ship code yet" | Not mentioned | "We also plan to sample a portion of automatically merged changes for human review" | Reverts, follow-up fixes, rollbacks, incidents |
| Salesforce ([29 Jan; year 2026 per page footer](https://engineering.salesforce.com/?p=8068)) | Not described. "Comments and approvals remain bidirectional, preserving established processes"; "The response was not to automate judgment" | Not mentioned | Not described | Production defects and incidents |
| Deutsche Bank ([14 Jul 2026](https://www.db.com/news/detail/20260714-how-ai-is-reshaping-the-software-behind-everyday-banking)) | No; "never allow developers to deploy AI-generated code without review" | Not mentioned | Not applicable | Not stated |

Further facts:
- **A-LIGN, secondhand.** A community member relayed his auditor A-LIGN's view: "They're not seeing fully AI-only code review (no human) accepted as standard. Most clients keep a human at the approval/push-to-prod step, especially for higher-risk changes." Under its SOC 2 line: "AI in review is accepted, provided control activities exist around the AI tool/agent". A general "Evidence" paragraph says existing artifacts are unchanged and that AI review "adds four things": logical access, "drift/hallucination monitoring and response", CI/CD integration configuration, and CI/CD security thresholds. No one in the thread reported clearing a SOC 2 audit with AI-only review ([Vanta community, relay posted 16 Jul 2026 in a thread opened 3 Jun 2026](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e)). [corrected: the relay is dated 16 Jul 2026 in the page's metadata, not 3 Jun 2026. The quote omitted "(no human)". The four evidence items sit in a paragraph that is not specific to SOC 2. The substance is verified.]
- **Practitioner guidance.** A practitioner guide recommends "a risk-weighted sample of its approvals re-read by humans", reviewer back-testing, and change control over the reviewer's prompts ([YSecurity, 23 Sep 2026](https://ysecurity.io/blog/agentic-sdlc-code-review-soc-2/)).
- **Auditor requests, as reported by a vendor.** A provenance vendor reports auditors asking which AI tools are used and whether AI code is tracked. It gives "Sample of 20 recent agent-generated commits showing review records" as an example request ([Crash Override, 8 May 2026](https://crashoverride.com/resources/knowledge-base/compliance/soc-2-ai-coding-tools)).
- **No public findings.** We found no published SOC 2 exception, qualified opinion or PCAOB finding about an AI approver. We also found no description of an auditor re-performing AI reviews.

**Inference.**
- Auditors are testing AI-approved changes already, inside ordinary SOC 2 Type II change samples, at SaaS companies that auto-approve.
- They look at the approval record, the configuration around the approver, and possibly a monitoring control.
- Public companies and banks have kept humans as the approver of record, so SOX samples rarely contain AI approvals yet.
- Round-1 audits said "Intercom had Schellman validate exactly this evidence". That overstates the source: Intercom's post describes no random sampling or sentinel stream, and discloses no opinion.

## 5. Who sells audit evidence or compensating controls
| Category | Vendor (date) | What it sells (fact) | Overlap with the wedge (inference) |
|---|---|---|---|
| GRC automation | Vanta, Drata, Secureframe | Collect GitHub PR approvals and other change evidence for SOC 2 ([Drata SOC 2](https://drata.com/soc-2); [Vanta community thread, Jun–Jul 2026](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e)). We found no AI-approval-specific control or test from any of the three as of Dec 2026 | They own the evidence channel to the auditor and would consume a sampling feed rather than build deep verification. Likely partners or acquirers |
| GRC automation (new) | Comp AI, $34M Series A ([TechCrunch, 17 Sep 2026](https://techcrunch.com/2026/09/17/comp-ai-sets-eyes-on-a-continiously-agentic-future-for-security-and-complaince/)); ZeroTB ([25 Nov 2026](https://www.zerotb.ai/soc-2-change-management-coding-agents/)) | Agentic evidence collection. ZeroTB's "Verified Control Record" checks daily that branch protection, required reviews and CI gates are in force | Control-existence evidence, not correctness |
| PR compliance review | heygrc ([blog, 14 Jul 2026](https://heygrc.com/blog/soc-2-never-said-a-human-approves-your-prs); [pricing, fetched 9 Dec 2026](https://heygrc.com/pricing)) | A GitHub App that reviews PRs against chosen frameworks. Plans run $39 per 100 to $1,490 per 5,500 PR reviews a month; Enterprise "from $25,000 a year" | A price anchor for a compliance-flavoured PR product |
| Delivery evidence and attestation | Kosli ($10M Series A led by Deutsche Bank, [20 Mar 2025](https://www.kosli.com/press/kosli_secures_10_million_series_a_funding_to_transform_software_delivery_governance/) *(older)*; agent experiment [27 Feb 2026](https://www.kosli.com/blog/governing_ai-generated_code_a_hands-on_experiment_with_entire_and_kosli/)) | Policy-evaluated attestations for software delivery. Kosli says it governs "14,383,047 compliance events across the world's largest banks and regulated enterprises". It now ingests AI-agent session checkpoints as evidence | The incumbent for "audit-ready change evidence" in banks. No sampling or verification of correctness |
| Delivery evidence and attestation | JFrog AppTrust ([12 Oct 2026](https://jfrog.com/blog/governing-the-agentic-sdlc/)) | A signed attestation per agentic process: models, tools, owner, and whether a human reviewed. "Route human review only to sessions that actually carry risk" | Risk-routed review, not random audit |
| Agent provenance | Entire ($60M seed led by Felicis, M12; [Futurum, 14 Jul 2026](https://futurumgroup.com/insights/selling-agent-provenance-to-the-cio-entire-changes-who-signs/)); Agent Trace spec ([Cursor, RFC Jan 2026](https://github.com/cursor/agent-trace); [Thoughtworks Radar, Apr 2026](https://www.thoughtworks.com/radar/platforms/agent-trace)) | Commit-level records of which agent session produced which code | Supplies population tags ("AI-written") a sampler needs. Not a competitor for verification |
| AI-code quality gates | Sonar AI Code Assurance ([docs, last updated 12 May 2026](https://docs.sonarsource.com/sonarqube-cloud/ai-capabilities/ai-code-assurance/)) | Stricter quality gates for projects tagged as containing AI code. Its marketing claims "auditable evidence" for governance teams. Autodetection of AI code is deprecated in SonarQube Cloud. [corrected: the URL cited before returned 404 on 9 Dec 2026, and the docs now live at the link given here. The "auditable evidence" wording was not re-checked.] | Deterministic static checks. Different evidence, same budget line |
| Audit-side automation | Microsoft internal "SOX Change Management Testing Agent" (FY26 story) ([PDF](https://cdn-dynmedia-1.microsoft.com/is/content/microsoftcorp/microsoft/mcaps/documents/fy26/SOX-Change-Management-Testing-Agent.pdf)); Petual, $25M Series A, ICONIQ ([1 Dec 2026](https://techstartups.com/2026/12/01/petual-raises-25m-series-a-led-to-automate-internal-audits-and-sox-compliance-with-ai-agents/)); Fieldguide Field Orchestrator ([8 Jun 2026](https://www.cpapracticeadvisor.com/2026/06/08/fieldguide-rolls-out-long-horizon-agent-for-audit-testing/184778/)) | Microsoft's two agents extract change-ticket attributes (tester, approver, dates) and tick-and-tie workpapers, claiming 850 hours and $185K saved a year. Petual automates SOX control testing for more than 50 companies | Attribute testing is becoming nearly free and full-population, which leaves "was the approval correct?" as the remaining open question |
| AI-agent certification | AIUC ($40M Series A, [SiliconANGLE, 15 Sep 2026](https://siliconangle.com/2026/09/15/ai-agent-certification-startup-aiuc-raises-40m-to-begin-auditing-frontier-models/)); AIUC-1 Q3-2026 coding-agent controls such as secrets and secure patterns in generated code ([NYU Shanghai RITS, 11 Aug 2026](https://rits.shanghai.nyu.edu/ai/aiuc-1-the-ai-agent-certification-turns-to-coding-agents/)); Cursor certified with Schellman as auditor, tested at least quarterly ([Cursor, 13 Aug 2026](https://cursor.com/blog/aiuc-1)) | Certifies the agent vendor and is sold with SOC 2 by CPA firms | Occupies the "independent assurance of AI agents" brand at the vendor level. A customer-side change-stream audit is not covered |

The search found no startup whose public offering is random independent re-verification of AI-approved changes with a statistical escape-rate bound. Absence from public pages does not prove absence of capability; see landscape file 13.

## 6. Budget holder and price anchors
| Buyer | Budget line | Price anchors (fact) |
|---|---|---|
| SOC 2 change-management control owner (CISO, head of GRC) | Security compliance | Vanta's median annual contract is $20,000 across 320 Vendr deals; Drata's median is $12,000 across 17 deals ([CostBench, checked ~Oct–Nov 2026](https://costbench.com/compare/drata-vs-vanta/)). Pre-scoping SOC 2 Type 2 audit quotes (Jul–Sep 2026) have median $12K at 51–200 employees, $23.5K at 201–500 and $29K at 500+ ([soc2auditors.org, 5 Oct 2026](https://soc2auditors.org/insights/soc-2-type-2-audit-cost/)) |
| SOX: controller/CAO and chief audit executive | Internal audit, compliance; external audit fees overseen by the audit committee | Microsoft's change-testing agent claims $185K a year saved. Petual has raised $45M in total to sell SOX testing automation to internal audit |
| Engineering platform (VP Eng), owner of auto-approval | Developer tooling | AI review costs about $15–25 per PR, token-based ([TechRadar, Mar 2026](https://techradar.com/pro/anthropic-launches-a-new-code-review-tool-to-check-ai-generated-content-but-it-might-cost-you-more-than-youd-hope)). Our round-1 buyer audit offered $15k for a pilot and $40k a year (`ideation/round1/audits/friend_evidence_budget__buyer.md`) |
| CIO, for agent provenance | Cross-functional | Futurum says the purchase "lands on the CIO's desk", with CISO, legal and data governance pulled in ([Futurum, 14 Jul 2026](https://futurumgroup.com/insights/selling-agent-provenance-to-the-cio-entire-changes-who-signs/)) |

**Inference.**
- The party that must *show* the control works is the SOC 2 or SOX control owner. Their whole annual spend on the SOC 2 audit plus platform is often $30–50k.
- The party whose *savings* depend on the control is engineering.
- Deep verification of a 5% sample of 3,000 PRs a month is 150 deep checks a month. At even $50–100 each, that is $90–180k a year, more than most SOC 2 programs spend in total.
- The service therefore has to be paid for out of reviewer time saved, and sold to engineering, with the compliance evidence as the permission slip. Alternatively it rides on a GRC platform as a cheap feed and does no human-expert verification.

## 7. Strongest evidence that the need is real today
Facts:
1. **AI approval is now a standard platform feature.** Once an admin enables it (it is off by default), a Copilot approval counts toward required reviews in the dominant forge (GitHub, 1 Sep 2026). Anthropic, Qodo, CodeRabbit, Cursor and Dash0 ship the same capability. None of these products documents a random holdout of live approvals. Only Dash0 reports agreement with human reviewers (§3). [corrected: the heading said "a default".]
2. **Authorities say non-deterministic approvers need more than a log.**
   - COSO wants a sampling rationale when AI is relied on, and names re-performance, drift monitoring and third-party validation (Feb 2026).
   - A-LIGN reportedly wants drift and hallucination monitoring evidence for AI review (Jul 2026; secondhand).
   - Gartner's analyst calls AI "unsuitable as the sole quality gate" (Nov 2026).
   - KPMG says entities may not be able to rely on vendor controls for "reliability of AI generated outcomes" (2026).
3. **A prudential regulator has named the problem.** APRA says the volume and speed of AI-assisted development strain change management (Apr 2026). DORA already requires independent change approval and source-code review for EU financial entities (2024).
4. **Practitioners are designing for auditors and reaching for sampling.**
   - Intercom engaged Schellman before scaling AI approvals.
   - Rewind brought its GRC lead in "at the start, not the end" and advises making compliance "a co-author". [corrected: the file said Rewind made its GRC lead a co-author.]
   - Dash0's docs tell customers to talk to their auditor first.
   - PagerDuty plans to sample auto-merged changes.
   - YSecurity recommends humans re-read a risk-weighted sample of approvals.
   - Anthropic has humans review a risk-weighted sample of its own automated approvals (Jul 2026, §3).

Inference: the need is a *monitoring* need created by H2-2026 platform features. Starting in 2027, SOC 2 Type II periods will contain large populations of AI-approved changes. The 2027 TSC draft adds drift-detection and human-review points of focus for AI outputs, although it is not yet in force.

## 8. Strongest evidence that the need is not real, or already served
Facts:
1. **No rule requires it.**
   - CC8.1 names no approver.
   - The 2027 TSC draft adds nothing specific on AI approvals.
   - Technical Q&A 9561 adds no criteria.
   - OCC and Fed placed GenAI and agentic AI outside model-risk guidance.
   - MAS and FINRA say nothing about code.
   - The EU AI Act's high-risk duties start December 2027 and probably do not reach coding tools. That second point is our inference from secondary guides (§2.4). [corrected: it was listed as a fact.]
2. **The compliance need is met by an approval record.** Ona's human merge click is "the traceable approval event for SOC 2". Banks and public companies keep human approvers (Deutsche Bank, PagerDuty, Salesforce). Auditors sample 25–60 items for approval attributes, not correctness (§4).
3. **Adopters believe the residual risk is tiny and measure it themselves.** Intercom reports 0.22–0.53% reverts for AI-authored code. Rewind and Customer.io report zero reverts or incidents from AI-approved PRs; Customer.io's figure covers 500 AI-approved PRs and Rewind's about two weeks of data. Vercel's zero is unverified (§4.2; [Customer.io, undated](https://customer.io/learn/how-we-work/how-we-taught-ai-to-approve-pull-requests)). None reports buying external verification. Anthropic, an approver vendor itself, samples its own automated approvals in-house (Jul 2026, §3).
4. **The evidence and assurance layers are taken.**
   - Kosli, JFrog, Entire, Sonar and GRC platforms own evidence collection.
   - Microsoft, Petual and Fieldguide automate attribute testing.
   - The joint AICPA+AIUC engagement is reserved for licensed CPAs, because only licensed CPAs may perform its SOC 2 part (§2.1). [corrected: the file said AICPA+AIUC had reserved AI-agent attestation in general for CPAs.]
5. **Budgets are small.** SOC 2 audits run about $10–30k and platforms about $20k (§6).

Inference:
- The weakest link in the wedge's compliance story is that auditors do not ask whether approvals were *correct*. A service that answers that question sells to a curiosity the regulations do not yet create.
- The DIY substitute is cheap. A 5% random human re-review is a ruleset change that the round-1 buyer said they could make "in a sprint". Anthropic already runs an in-house, risk-weighted version on its own approvals (§3).
- Approver vendors can add a self-reported holdout quickly. An independent bound is worth more than a self-reported one only if an auditor or insurer prefers it, and none has said so publicly.

## 9. Implications for the wedge (all inference)
1. **Reframe the deliverable as a control auditors already know.** Sell it as *management's monitoring control over an AI-performed review control*: random holdout, logged inclusion probabilities, periodic re-performance, drift alarms and documented response. That maps one-to-one to COSO's GenAI approaches and to A-LIGN's reported "drift/hallucination monitoring and response" evidence. Do not lead with "escape-rate bounds"; we found no auditor asking for them.
2. **Target SaaS companies that auto-approve under SOC 2 or ISO 42001, not banks or SOX issuers.** They have AI-approved populations now and an auditor conversation pending. Banks and public companies are 2027+ prospects, with DORA Art. 17 and APRA the hooks.
3. **Partner for the opinion.** A licensed CPA must sign any SOC 2 (AICPA attestation) opinion, which is why the AICPA+AIUC engagement is CPA-only. [corrected: the file said a CPA must sign "any attestation".] The service would supply the evidence and the CPA the opinion. Schellman and A-LIGN are the named firms already engaged on AI review.
4. **Ride the evidence channel.** Deliver the sample results into Vanta, Drata, Kosli or JFrog evidence objects rather than a separate portal.
5. **Price against engineering savings, with compliance as a gate.** Compliance budgets alone support about $15–40k a year. Deep verification at a 5% sampling rate costs more than that at mid-size volumes.
6. **Corrections to carry forward.**
   - The Intercom/Schellman precedent did not include sampling.
   - The A-LIGN remark is secondhand.
   - The round-1 "MSCI SOX precedent via an AIUC attestation" could not be found in any source we searched; treat it as unverified.
7. **Falsification test before building.** Ask five SOC 2 auditors (start with Schellman and A-LIGN) and two approver vendors one question. The wedge's compliance angle fails if fewer than two auditors say they would request, or give weight to, a sampled re-performance of AI approvals in 2027 Type II periods. The question is: "For a client whose AI approves X% of changes, would you request or rely on an independent random re-review stream, and would a self-reported holdout from the approver suffice?"

## 10. Open questions we could not close from public sources
- The text of Technical Q&A 9561 and of the TSC exposure draft. Do either discuss AI performing a control and how to test its precision?
- What Schellman actually tested at Intercom, and whether any SOC 2 report has a carve-out or exception for AI approvals.
- Whether any public company has AI approvals inside SOX scope, and what its external auditor required.
- The content of NIST's draft AI RMF update released 9 Dec 2026, and whether SSDF 1.2 will be finalized with AI-specific tasks.

## Sources
Ordered by section. Each source is listed once, under the section where it is first cited. Dates are publication or last-update dates as shown; "fetched" means the page showed no date.

**Context and SOC 2**
1. Intercom, "AI is approving our pull requests: Here's how we made it safe", 21 Apr 2026. https://intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe
2. Vanta Community, "AI-Only Code Reviews and SOC 2 Change Management", thread opened 3 Jun 2026; A-LIGN relay posted 16 Jul 2026. https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e
3. Journal of Accountancy, "AICPA proposes improvements to SOC 2 trust services criteria", 28 Oct 2026. https://www.journalofaccountancy.com/news/2026/oct/aicpa-proposes-improvements-to-soc-2-trust-services-criteria/
4. A-LIGN, "Proposed SOC 2 Trust Services Criteria Updates: What You Need to Know", 5 Nov 2026. https://www.a-lign.com/articles/proposed-soc-2-trust-services-criteria-updates-what-you-need-to-know
5. Schneider Downs, "AI in SOC examinations" (on AICPA Technical Q&A section 9561), 30 Sep 2026. https://schneiderdowns.com/our-thoughts-on/ai-in-soc-examinations-what-the-aicpas-new-tqa-section-9561-means-for-service-organizations/
6. AICPA, "Auditors meet urgent demand for AI assurance with new offering from AICPA and AIUC", 19 Oct 2026 (dateline; the page header shows 18 Oct). https://www.aicpa-cima.com/news/article/auditors-meet-urgent-demand-for-ai-assurance-with-new-offering-from-aicpa-and-aiuc
7. Journal of Accountancy podcast, "What SOC 2 plus AIUC-1 adds to AI assurance", 24 Nov 2026. https://www.journalofaccountancy.com/news/2026/nov/what-soc-2-plus-aiuc-1-adds-to-ai-assurance.html
8. Cloud Security Alliance, "The SOC 2 AI Gap: Auditors Improvise Where AICPA Has Not Acted", 30 Aug 2026. https://labs.cloudsecurityalliance.org/research/csa-research-note-soc2-ai-controls-gap-20260830-csa-styled/
9. YSecurity, "AI Code Review and SOC 2 Type 2: Can an Agent Approve?", 23 Sep 2026. https://ysecurity.io/blog/agentic-sdlc-code-review-soc-2/

**SOX, COSO and audit firms**
10. Bloomberg Tax, "Auditors, Investors Press US Watchdog to Fast-Track AI Guidance", 12 Aug 2026. https://news.bgov.com/financial-accounting/auditors-investors-press-us-watchdog-to-fast-track-ai-guidance
11. Debevoise, "PCAOB Unveils New Specialized Enforcement Units", 12 Nov 2026. https://www.debevoise.com/insights/publications/2026/11/pcaob-unveils-new-specialized-enforcement-units
12. COSO, *Achieving Effective Internal Control Over Generative AI*, Feb 2026 (copy). https://auditoresinternos.es/wp-content/uploads/2026/02/Achieving-Effective-Internal-Control-Over-Generative-AI_COSO_compressed.pdf
13. IIA Internal Auditor, "COSO issues GenAI guidance", Mar 2026. https://internalauditor.theiia.org/en/articles/2026/march/coso-issues-genai-guidance/
14. Protiviti, "Calmer audits, higher bar: 2025 SOX compliance trends", 29 Oct 2025 *(older)*. https://blog.protiviti.com/2025/10/29/calmer-audits-higher-bar-2025-sox-compliance-trends-and-update/
15. KPMG, "Agentic AI workflows in financial reporting", 2026. https://kpmg.com/kpmg-us/content/dam/kpmg/frv/pdf/2026/agentic-ai-workflows-in-financial-reporting.pdf
16. PwC, "Earning autonomy: A control framework for agentic AI in financial reporting", 24 Nov 2026 (search excerpt; page blocked). https://www.pwc.com/us/en/services/consulting/risk-regulatory/enterprise-risk-management-controls/internal-audit-services/earning-autonomy.html

**ISO**
17. Rewind, "Review is the bottleneck now: How we let AI approve pull requests (safely)", 1 Jun 2026. https://rewind.com/blog/ai-approve-pull-requests-safely/
18. XTrace, ISO 42001 tracker, updated 7 Dec 2026 (first consulted 24 Nov 2026). https://xtrace.ai/iso-42001
19. BSI, "BSI awards its 50th ISO/IEC 42001 certificate", Nov 2026 (milestone reached 21 Oct 2026). https://www.bsigroup.com/en-US/insights-and-media/media-center/press-releases/2026/november/bsi-awards-its-50th-iso-iec-42001-certificate/
20. HighTable, "ISO 27001:2022 Annex A 8.32 Change Management", undated vendor guide; content via search excerpt, not fetched. https://hightable.io/iso27001-annex-a-8-32-change-management

**EU AI Act**
21. Lewis Silkin, "Council of the EU gives AI Omnibus final green light", 9 Jul 2026. https://lewissilkin.com/insights/2026/07/09/council-of-the-eu-gives-ai-omnibus-final-green-light-102nbb1
22. Gibson Dunn, "EU AI Act Omnibus Agreement — Postponed High-Risk Deadlines", 27 May 2026. https://www.gibsondunn.com/eu-ai-act-omnibus-agreement-postponed-high-risk-deadlines-and-other-key-changes/
23. EU AI Act Service Desk, Article 17. https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-17
24. EU AI Act Service Desk, Article 14. https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-14

**NIST**
25. NIST, AI Risk Management Framework page (draft update announced 9 Dec 2026), fetched 9 Dec 2026. https://www.nist.gov/itl/ai-risk-management-framework
26. NIST CSRC, SSDF news (SP 800-218r1 draft, 17 Dec 2025 *(older)*). https://csrc.nist.gov/projects/ssdf/news
27. NIST, "SSDF Update and DevSecOps Project" slides, 20 May 2026. https://csrc.nist.gov/csrc/media/presentations/2026/ssdf-update-and-devsecops-project/20260520-ogata-ssdf-devsecops.pdf
28. NIST, "Announcing the AI Agent Standards Initiative", Feb 2026. https://nist.gov/news-events/news/2026/02/announcing-ai-agent-standards-initiative-interoperable-and-secure

**Financial-sector regulators**
29. Commission Delegated Regulation (EU) 2024/1774 (DORA RTS), Art. 16 (Springlex), OJ 25 Jun 2024 *(older)*. https://www.springlex.eu/en/packages/dora/rts-rmf-regulation/article-16/
30. Same, Art. 17. https://www.springlex.eu/en/packages/dora/rts-rmf-regulation/article-17/
31. OCC Bulletin 2026-13, "Model Risk Management: Revised Guidance", 17 Apr 2026. https://www.occ.gov/news-issuances/bulletins/2026/bulletin-2026-13.html
32. APRA, "Letter to industry on artificial intelligence (AI)", 30 Apr 2026. https://www.apra.gov.au/apra-letter-to-industry-on-artificial-intelligence-ai
33. MAS, media release on Guidelines on AI Risk Management, 7 Oct 2026. https://www.mas.gov.sg/news/media-releases/2026/mas-sets-out-supervisory-expectations-on-responsible-ai-adoption-by-financial-institutions
34. MAS, "Response to Feedback Received on Guidelines on AI Risk Management", 7 Oct 2026. https://www.mas.gov.sg/-/media/mas-media-library/publications/consultations/bd/2025/response-to-feedback-received-on-guidelines-on-artificial-intelligence-risk-management.pdf
35. InvestmentNews, "FINRA oversight report puts AI agents, private credit under scrutiny", 7 Dec 2026. https://www.investmentnews.com/independent-broker-dealers/finra-oversight-report-puts-ai-agents-private-credit-under-scrutiny/269350
36. Bank of England, "Summary of AI roundtables", 16 Feb 2026. https://www.bankofengland.co.uk/minutes/2026/february/summary-of-ai-roundtables-feb-2026

**Platforms and AI approvers**
37. GitHub Docs, "Review Copilot PRs", fetched 9 Dec 2026. https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/review-copilot-prs
38. GitHub changelog, "Copilot code review can now approve pull requests", 1 Sep 2026. https://blog.github.com/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests/
39. GitHub changelog, "Usage metrics API adds code review details and addressed rate", 5 Nov 2026. https://github.blog/changelog/2026-11-05-usage-metrics-api-adds-code-review-details-and-addressed-rate
40. GitHub changelog, "Monitor GitHub Copilot activity through Microsoft Agent 365", 17 Nov 2026. https://github.blog/changelog/2026-11-17-monitor-github-copilot-activity-through-microsoft-agent-365
41. InfoWorld, "Anthropic launches Claude Ship…", 24 Nov 2026. https://www.infoworld.com/article/4252505/anthropic-launches-claude-ship-extending-ai-assisted-development-to-pull-request-approvals.html
42. Qodo, "New: Auto Approval Workflows and Agent Session Review", 18 Nov 2026. https://qodo.ai/blog/introducing-auto-approval-workflows-and-agent-session-review
43. CodeRabbit docs, "Merge low-risk pull requests", fetched 9 Dec 2026. https://docs.coderabbit.ai/triage/guides/merge-low-risk-pull-requests
44. Cursor / Grok Build docs, "PR Routing & Approval", fetched 9 Dec 2026. https://docs.grok.com/build/agents-window/approval-agents
45. Dash0, "AutoMerge compliance guidance", 3 Dec 2026. https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance

**Auditor sampling**
46. Linford & Co, "Audit Sampling in SOC Examinations", 23 Apr 2025 *(older)*. https://linfordco.com/blog/audit-sampling/
47. soc2auditors.org, "SOC 2 Sample Size: How Auditors Actually Decide (2026)", published 3 Aug 2026, updated 20 Oct 2026. https://soc2auditors.org/insights/soc-2-sample-size/

**Adopter engagements**
48. Ona, "Auto-approving low-risk PRs", 9 Apr 2026. https://ona.com/stories/auto-approving-low-risk-prs
49. Vercel, "58% of PRs in our largest monorepo merge without human review", 6 Apr 2026 (page later returned 404; content per search excerpt and round-1 audits). https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review
50. PagerDuty Engineering, "Before AI Ships Code, Show Me the Receipts", 8 Jul 2026. https://www.pagerduty.com/eng/before-ai-ships-code-show-me-the-receipts/
51. PagerDuty Engineering, "AI Coded It, AI Shipped It, Who Owns It?", 27 Aug 2026. https://www.pagerduty.com/eng/ai-coded-it-ai-shipped-it-who-owns-it/
52. Salesforce Engineering, "Scaling Code Reviews: Adapting to a Surge in AI-Generated Code", 29 Jan (year 2026 per page footer). https://engineering.salesforce.com/?p=8068
53. Deutsche Bank, "How AI is reshaping the software behind everyday banking", 14 Jul 2026. https://www.db.com/news/detail/20260714-how-ai-is-reshaping-the-software-behind-everyday-banking
54. Crash Override, "SOC 2 Compliance and AI Coding Tools: What Auditors Are Asking", 8 May 2026. https://crashoverride.com/resources/knowledge-base/compliance/soc-2-ai-coding-tools
55. Customer.io, "How we taught AI to approve pull requests", undated, fetched 9 Dec 2026. https://customer.io/learn/how-we-work/how-we-taught-ai-to-approve-pull-requests

**Vendors and funding**
56. Drata, SOC 2 product page, fetched 9 Dec 2026. https://drata.com/soc-2
57. TechCrunch, "Comp AI sets eyes on a continuously agentic future…", 17 Sep 2026. https://techcrunch.com/2026/09/17/comp-ai-sets-eyes-on-a-continiously-agentic-future-for-security-and-complaince/
58. ZeroTB, "SOC 2 change management when coding agents write the code", 25 Nov 2026. https://www.zerotb.ai/soc-2-change-management-coding-agents/
59. heygrc, "SOC 2 never said a human has to approve your pull requests", 14 Jul 2026, https://heygrc.com/blog/soc-2-never-said-a-human-approves-your-prs ; pricing page, fetched 9 Dec 2026, https://heygrc.com/pricing
60. Kosli, Series A press release, 20 Mar 2025 *(older)*. https://www.kosli.com/press/kosli_secures_10_million_series_a_funding_to_transform_software_delivery_governance/
61. Kosli, "Governing AI-generated code: a hands-on experiment with Entire and Kosli", 27 Feb 2026. https://www.kosli.com/blog/governing_ai-generated_code_a_hands-on_experiment_with_entire_and_kosli/
62. JFrog, "Governing the Agentic SDLC", 12 Oct 2026. https://jfrog.com/blog/governing-the-agentic-sdlc/
63. Futurum, "Selling Agent Provenance to the CIO: Entire Changes Who Signs", 14 Jul 2026. https://futurumgroup.com/insights/selling-agent-provenance-to-the-cio-entire-changes-who-signs/
64. Cursor, Agent Trace specification (RFC v0.1.0), Jan 2026. https://github.com/cursor/agent-trace
65. Thoughtworks Technology Radar, "Agent Trace", Apr 2026. https://www.thoughtworks.com/radar/platforms/agent-trace
66. Sonar, AI Code Assurance docs, last updated 12 May 2026, fetched 9 Dec 2026. https://docs.sonarsource.com/sonarqube-cloud/ai-capabilities/ai-code-assurance/ (the URL cited earlier, .../ai-capabilities/ai-standards/, returned 404 on 9 Dec 2026)
67. Microsoft, "SOX Change Management Testing Agent" (Frontier Finance story, FY26). https://cdn-dynmedia-1.microsoft.com/is/content/microsoftcorp/microsoft/mcaps/documents/fy26/SOX-Change-Management-Testing-Agent.pdf
68. Tech Startups, "Petual raises $25M Series A…", 1 Dec 2026. https://techstartups.com/2026/12/01/petual-raises-25m-series-a-led-to-automate-internal-audits-and-sox-compliance-with-ai-agents/
69. CPA Practice Advisor, "Fieldguide Rolls Out Long-Horizon Agent for Audit Testing", 8 Jun 2026. https://www.cpapracticeadvisor.com/2026/06/08/fieldguide-rolls-out-long-horizon-agent-for-audit-testing/184778/
70. SiliconANGLE, "AI agent certification startup AIUC raises $40M", 15 Sep 2026. https://siliconangle.com/2026/09/15/ai-agent-certification-startup-aiuc-raises-40m-to-begin-auditing-frontier-models/
71. NYU Shanghai RITS, "AIUC-1: the AI agent certification turns to coding agents", 11 Aug 2026. https://rits.shanghai.nyu.edu/ai/aiuc-1-the-ai-agent-certification-turns-to-coding-agents/
72. Cursor, "Cursor earns AIUC-1 certification for agent security and reliability", 13 Aug 2026 (via search excerpt). https://cursor.com/blog/aiuc-1

**Pricing**
73. CostBench, "Drata vs Vanta Pricing (2026)", checked ~Oct–Nov 2026. https://costbench.com/compare/drata-vs-vanta/
74. soc2auditors.org, "SOC 2 Type 2 audit cost", 5 Oct 2026. https://soc2auditors.org/insights/soc-2-type-2-audit-cost/
75. TechRadar, "Anthropic launches a new code review tool…", Mar 2026. https://techradar.com/pro/anthropic-launches-a-new-code-review-tool-to-check-ai-generated-content-but-it-might-cost-you-more-than-youd-hope

**Added in the fact check**
76. Anthropic (Jason Clinton, Deputy CISO), "How Anthropic secures its AI-native software development lifecycle", 21 Jul 2026. https://claude.com/blog/how-anthropic-secures-its-ai-native-software-development-lifecycle

**Internal references (this repository)**
- `research/RESULTS.md`, short version and studies D1, D5 and D8.
- `research/ideation/round1/audits/friend_evidence_budget__buyer.md`, `friend_evidence_budget__incumbent.md` and `friend_evidence_budget__dd.md`.

## Fact check
Checked on 9 Dec 2026 against the primary pages, fetched that day. Quotes were matched against the page text or PDF, and dates against page metadata. Web search ran out partway through, so a better source could not be searched for in a few cases; these are noted below. Markers in the text: [verified], [corrected: ...], [unverified], and [added in fact check] for new facts.

**The eight claims assigned**
| # | Claim (section) | Source checked | Result |
|---|---|---|---|
| 1 | Copilot code review approval counts toward required approvals when an admin enables it. Public preview from 1 Sep 2026, off by default, path restrictions. The changelog has no sampling, audit or quality metrics (§3, summary 3) | [GitHub changelog, 1 Sep 2026](https://blog.github.com/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests/) | Verified. Added: the per-review "approval assessment" alone does not count. The summary heading "platform default" became "standard platform feature", because the setting is off by default |
| 2 | COSO GenAI guidance: "Clear sampling rationale and exception resolution"; HITL "ranges from full re-performance… to risk-based sampling of exceptions"; "Third-party validation"; the CI/CD sentence (§2.2, summary 2) | [COSO PDF, created 19 Feb 2026](https://auditoresinternos.es/wp-content/uploads/2026/02/Achieving-Effective-Internal-Control-Over-Generative-AI_COSO_compressed.pdf) | All quotes verified. Context added: the five approaches are "leading approaches", not requirements. The CI/CD sentence is about changes to AI systems and their configurations, not code written by AI |
| 3 | TSC exposure draft: AI points of focus under 17 criteria, none on AI-generated code or AI approval; engagements beginning on or after 31 Dec 2027 (§2.1, summary 2) | [A-LIGN, 5 Nov 2026](https://www.a-lign.com/articles/proposed-soc-2-trust-services-criteria-updates-what-you-need-to-know); [JofA, 28 Oct 2026](https://www.journalofaccountancy.com/news/2026/oct/aicpa-proposes-improvements-to-soc-2-trust-services-criteria/) | Corrected. The 17 criteria and the date are right, but early adoption is permitted, so "no earlier than" was wrong. "None addresses AI code" is our reading of A-LIGN's list, not A-LIGN's words. The article is dated 5 Nov 2026. The draft itself (AICPA download page) could not be opened |
| 4 | A-LIGN, relayed secondhand on 3 Jun 2026: not seeing AI-only review accepted as standard; for SOC 2, AI review accepted with controls; drift/hallucination evidence (§2.3, §4.2, summary 5, §7) | [Vanta community thread](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e) | Corrected. The substance is right. The relay is dated 16 Jul 2026 in the page's metadata; the thread opened 3 Jun. The quote omitted "(no human)". The drift item sits in a general evidence paragraph, not under SOC 2 |
| 5 | Intercom engaged Schellman early for SOC 2, HIPAA, ISO 27001, ISO 42001 and AIUC-1. 19.2% fully auto-approved. No random re-review; no audit opinion (§4.2) | [Intercom, 21 Apr 2026](https://intercom.com/blog/ai-is-approving-our-pull-requests-heres-how-we-made-it-safe) | Verified. 19.2% is the chart caption; the text says "over 19%". Frontend reverts and the pilot result added |
| 6 | SOC 2 sampling of 25, then 40, then 60 for populations of 250 or more; 90% confidence, 5–10% tolerable rates; no fixed number (§4.1, summary 4) | [soc2auditors.org, updated 20 Oct 2026](https://soc2auditors.org/insights/soc-2-sample-size/); [Linford & Co, 23 Apr 2025](https://linfordco.com/blog/audit-sampling/) *(older)* | Verified. The guide calls the table "a sense check, not a rule", so summary 4's "published guidance" became "common starting point". The worked-example attributes were restated. The binomial table was recomputed and matches |
| 7 | AICPA+AIUC engagement "reserved for licensed CPAs only"; announced Oct 2026; full launch early 2027 (§2.1) | [JofA podcast, 24 Nov 2026](https://www.journalofaccountancy.com/news/2026/nov/what-soc-2-plus-aiuc-1-adds-to-ai-assurance.html); [AICPA, 18/19 Oct 2026](https://www.aicpa-cima.com/news/article/auditors-meet-urgent-demand-for-ai-assurance-with-new-offering-from-aicpa-and-aiuc) | Verified. The early-2027 launch is in the AICPA release, not the podcast. The CPA-only reservation follows from the SOC 2 component, so §8 and §9 were narrowed accordingly |
| 8 | APRA: AI-assisted development strains change and release management; robust security testing of AI-generated code; criticises "detective, after-the-fact measures" (§2.6, summary 6) | [APRA, 30 Apr 2026](https://www.apra.gov.au/apra-letter-to-industry-on-artificial-intelligence-ai) | Corrected. The first two quotes are verified. The "detective" criticism concerns staff use of enterprise AI tools, not code or change control. Added APRA's finding that assurance lags where "AI assisted code generation" is involved |

**Other changes from skimming the file**
- Added (§3, §7, §8, summaries 3, 9 and 10): Anthropic's Deputy CISO says humans review "a risk-weighted sample" of Claude's automated approvals, with the rate undisclosed ([21 Jul 2026](https://claude.com/blog/how-anthropic-secures-its-ai-native-software-development-lifecycle)). It cuts both ways. Sampled re-review is a recognised practice, which supports the need, but the leading approver vendor runs it in-house, which supports the view that it is a cheap do-it-yourself step.
- Corrected:
  - The XTrace 42001 count is now "700+" (7 Dec 2026).
  - BSI reached its 50th 42001 certificate on 21 Oct 2026.
  - Rewind brought its GRC lead in early, rather than making the lead a co-author.
  - Rewind's merge rule applies to agent-authored PRs.
  - The claim that the EU AI Act does not reach coding tools is our inference, not a fact.
  - "An attestation opinion needs a CPA" now reads "a SOC 2 opinion".
  - Updated the Sonar URL (old page 404) and the heygrc pricing source.
  - The Schneider Downs wording now says the summary is silent on AI-performed controls.
- Unverified:
  - The 29 June 2026 Council date for the AI Omnibus.
  - Vercel's zero-revert figure: the page returned 404, and the round-1 audits disagree.
- Verified with no change: Ona, PagerDuty (both posts), Qodo, CodeRabbit, the Cursor (Grok Build) docs, Dash0, InfoWorld/Gartner, YSecurity, CSA, Crash Override, Customer.io, the GitHub Docs and two later changelogs, Schneider Downs (9561 date), OCC 2026-13, MAS (release and feedback PDF), FINRA via InvestmentNews, BoE, DORA RTS Arts 16–17, the NIST AI RMF page and SSDF items, Debevoise, Bloomberg Tax, IIA, KPMG, the Microsoft SOX agent, Petual ($25M Series A plus a $20M seed), AIUC ($40M), Cursor AIUC-1, the NYU AIUC-1 summary, Futurum/Entire, JFrog, ZeroTB, Comp AI, Fieldguide, CostBench, the soc2auditors cost page, TechRadar, and the round-1 audit quotes.
- Not re-checked: the PwC page (blocked), the AICPA exposure-draft text and Q&A 9561 (registration), the "29 September 2026 executive order" terminology note, the Protiviti page (rate-limited), and the Thoughtworks and Agent Trace details beyond their dates.
