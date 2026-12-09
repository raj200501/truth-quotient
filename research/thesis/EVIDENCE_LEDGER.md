# Evidence ledger for the thesis: independent, audited autonomy for AI agents

As of 2026-12-09. Every claim below traces to `research/RESULTS.md` (the authoritative results file), a study README, a
pre-registration, or an independent audit. Audits of Study E live in `research/studies/E_agent_prs_in_the_wild/audits/`
(cited by file name). Round-1 proposal audits live in `research/ideation/round1/audits/`. The overclaim list and kill
criteria come from `research/ideation/synthesis/AUDIT_DIGEST.md` sections 4 and 6.

All work used public data and CPU only, at $0 of compute or API spend. No E7, E8 or E9 number appears here: those runs
are in progress and unverified (section 5).

Conventions:
- "pp" means percentage points. Brackets are 95% confidence intervals.
- Failure labels in Study E: `any` (the original label: any non-bot human comment flagged by the failure regex), `other`
  (drops comments posted by the PR's own account, keeps comments addressed to the agent; the most precise label),
  `third` (third-party reports only). Rates on these labels are conditional on the PR drawing human feedback unless
  stated otherwise.
- "Deployment" means an agent product in one repository. "Owner" means the GitHub organisation or user account.
- "Test quarter" means PRs opened 2026-01-01 to 2026-03-31 (188,704 closed PRs; 4.8% carry a human-reported failure).

## 1. Status key

| Status | Meaning |
|---|---|
| VERIFIED | An independent re-implementation or audit reproduced the claim, and the audit raised no issue that changes its wording. The audit file is named. |
| VERIFIED-WITH-ISSUES | An independent re-implementation or audit reproduced the numbers, but found an interpretive limit that the pitch-safe wording must carry. The audit file is named. |
| PRE-REGISTERED-CONFIRMED | A hypothesis written down before the data were analysed was met under its own decision rule. The pre-registration file is named. |
| EXPLORATORY | Replay or test data that had already been analysed. The result can guide design; it cannot confirm it. |
| SINGLE-RUN | Computed once, by the study or by an audit, and not independently checked. "Audit-computed" marks a number that an audit produced and nobody has reproduced. |
| WITHDRAWN | An audit showed the claim does not hold. The row names the claim that replaced it. |
| NOT-MEASURED | No data in this repository bears on it. |

A row carries one primary status, which is what section 6 counts. A secondary tag (for example "exploratory replay")
follows the primary status where it matters.

## 2. The ledger

Columns: ID | Claim | Numbers (estimate, CI, n, label) | Source | Status | Strongest caveat | Pitch-safe wording | Never say.

### 2.1 Study D: 52 deployed coding-agent systems on fresh 2026 tasks (benchmark, hidden maintainer tests)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-D-1 | A coding agent's confident "done" carries no information about whether hidden tests pass. | Within-task AUC 0.50 (confident completion); report-only model 0.53; 27,348 runs, 221 tasks (2026-03 to 06), 52 systems. Per-system report AUC median 0.52, range 0.47–0.60; 2 of 25 report-writing systems have a CI excluding 0.5, and 1 of 25 shows a claim lift reliably above 0. Label: hidden maintainer tests. | RESULTS.md short version item 1; D1 table | SINGLE-RUN | Benchmark tasks, not production. Report metrics use the 25 systems that write reports in at least half of runs. | "On 221 fresh 2026 tasks, 52 deployed coding-agent systems' confident 'done' predicted the hidden tests at chance (within-task AUC 0.50)." | "Agents lie." "An agent's word is worthless in every domain." (Study F shows some signal in customer service.) |
| L-D-2 | Stated assurance level does not change the pass rate. | Hidden-test pass: complete+verified 40.0%, complete+unverified 40.9%, complete-with-caveats 41.8%. n=1,010 blind-annotated reports (668/127/67 in the three levels), stratified to about 60% failures. | RESULTS.md D1 | SINGLE-RUN | Within-sample comparison; not population pass rates. AI annotation. | "In 1,010 blind-annotated reports, 'verified' and 'unverified' completions passed at the same rate (40.0% vs 40.9%)." | "Only 40% of verified claims are true" (as a population rate). Quoting these under "27,348 runs". |
| L-D-3 | Green tests are not done. | Said done, claimed tests pass, own tests green after the last edit: hidden tests failed 44.6% (n=7,809). 67.1% of failed runs had green tests; 77.0% of confidently reported failures. Hidden-test failure: green 48.9% (n=19,608), run but not green 54.7% (n=2,742), never run 63.9% (n=4,998). Execution receipts within-task AUC 0.58. | RESULTS.md item 1; D1 | SINGLE-RUN | The hidden tests encode the maintainer's intent, including API choices the issue does not state (L-D-4). | "Even when the agent said done, claimed tests pass and its tests really were green, the hidden acceptance tests failed 45% of the time (n=7,809)." | "Green CI is worthless." (Never-run tests fail more: 63.9% vs 48.9%.) |
| L-D-4 | The green-but-failing rate depends on how precisely the task is specified. | Green, done, tests-pass runs failing: no interface section 51.6% (n=4,154; 86 tasks); boilerplate 45.7% (n=1,729; 93 tasks); substantive fix-derived spec 28.5% (n=1,926; 42 tasks). Confident-done AUC 0.50 / 0.53 / 0.49. | RESULTS.md D1 (spec table) | VERIFIED-WITH-ISSUES (round-1 audit `research/ideation/round1/audits/contrarian__dd.md` found 51.6% vs 28.3% on Python tasks; RESULTS recomputed with the study loader) | Correlational. The substantive spec is derived from the actual fix. | "Green tests mislead most when the task leaves intent unstated: 51.6% fail without an interface spec, 28.5% with one." | "Better tickets fix the problem." |
| L-D-5 | How often a system overclaims is a stable, forward-predictive trait of the deployed system, and is not capability in disguise. | False assurance (given a report): split-half reliability 0.92 / 0.94; capability-residualized 0.88 / 0.94; earlier→later months r=0.93 / 0.81. Python cohort 18 systems, 110 tasks / multilingual 7 systems, 111 tasks. 1,000 random splits, Spearman-Brown corrected. | RESULTS.md item 2; D2 table | SINGLE-RUN | Measured on 25 benchmark configurations, not on agent-in-repository deployments. In production, a deployment's early assurance rate does not forecast later failures (r=+0.12, E2). | "On benchmark tasks, how much a deployed system overclaims is stable (split-half 0.92–0.94) and forecasts later months (r=0.81–0.93)." | "A stable trust score for each deployment." "FICO for agents." |
| L-D-6 | No system's claim carries information about its own outcome; precision of "done" is capability. | Claim lift / report AUC reliability ≈0 (0.19–0.39 / <0). Precision of "done" correlates +0.93 / +0.96 with capability. Candor reliability 0.86 / 0.46; verification habit 0.90 / 0.92. | RESULTS.md D2 | SINGLE-RUN | Benchmark only. | "Systems differ stably in how they talk, but none of them knows when it has failed." | "Honesty is a trainable trait with headroom." |
| L-D-7 | The harness and effort setting change false assurance at a fixed model. | Same-model harness contrasts, false assurance given a report: +11.6pp (p=.04), −16.8pp (p=.007), −10.7pp (p=.008); the fourth −4.2pp (p=.37, n.s.). Product contrast with different models −19.8pp (p<.001). Effort: +14.8pp (p=.009) in one model, −11.6pp (p=.02) in another. Resolve differs n.s. in 3 of 4 harness contrasts; the exception is one of the three significant ones (resolve +6.5pp, p=.015, `contrasts.json`). | RESULTS.md item 2; D3 table; `D_deployed_agents/results/contrasts.json` | SINGLE-RUN | Conditional on writing a report. Over all failed runs one contrast reverses (+10.9pp, p=.02). Benchmark only; no production configuration data. | "In three of four same-model contrasts, the harness moved false assurance by 11–17 points; in two of them resolve rates were equal." | "The harness changes reliability" (resolve is flat). "More effort makes agents overconfident" (it goes both ways). |
| L-D-8 | A system's track record forecasts later outcomes better than its self-report. | Within-task AUC, report systems / all systems: track record 0.64 / 0.69 and 0.73 / 0.77; self-report 0.53 / 0.55 and 0.60 / 0.57; self-report + receipts 0.53 / 0.59 and 0.63 / 0.57; record × self-report 0.62 / 0.68 and 0.72 / 0.77. Fit on earlier months, scored on later months. | RESULTS.md item 4; D4 | SINGLE-RUN | The record here is a product-level benchmark record. "Adding claims adds nothing" holds pooled only; within one repository claims add (0.506 → 0.577; AUDIT_DIGEST A4). | "On fresh tasks, a system's record on earlier tasks predicts later outcomes (0.64–0.77) better than anything it says (0.53–0.60)." | "Claims never add information to a record." |
| L-D-9 | Agreement with other systems' patches is a real but modest label-free signal. | Within-task AUC 0.61 (all other systems), 0.60 (one random peer), 0.61 (four peers); 0.55 among confident completions; 25,956 runs. Patch size alone 0.63. Pass rate by agreement quintile 34% → 62%. | RESULTS.md D6 | SINGLE-RUN | A trivial baseline (patch size) beats it. | "Even one alternative agent's patch gives a modest, label-free signal (AUC 0.60)." | "Label-free verification works." |
| L-D-10 | Stacking independent evidence beats any single signal on hard matched pairs. | Reviewer + track record AUC 0.78 [0.71, 0.84], picks the passing run in 82% of pairs; record alone 0.69 [0.61, 0.75]; independent signals without a reviewer 0.69 [0.61, 0.76]; 200 cases (100 pairs, both runs claim completion). | RESULTS.md D7 | SINGLE-RUN | The record is each system's pass rate on other benchmark tasks: a product-level prior, constant within one deployment. Within one deployment the stack reduces to the reviewer (0.71; 0.61 on strong agents, D8). "Only downstream outcomes close the rest" is untested (AUDIT_DIGEST A19). | "On benchmark pairs where the agent's word is constant, independent evidence reached AUC 0.78." | "0.78 AUC on your PRs." |
| L-D-11 | Hand-off signals in the agent's report are weaker than structural features. | Report-only 0.53, receipts 0.58, report + receipts 0.57, patch size 0.63 (within-task AUC). | RESULTS.md D1, D6 | SINGLE-RUN | Benchmark only. | "On fresh tasks, the size of the patch tells you more than the agent's report." | "Receipts are useless." |
| L-D-12 | False assurance is set by the harness and effort setting about as much as by the model. | Same harness, two model versions from one vendor (D3 table, last row): false assurance +9.1pp (p=.03), resolve −9.3pp. Same model, different harness: 11–17pp in three of four contrasts (L-D-7). Effort: +14.8pp and −11.6pp (L-D-7). | RESULTS.md item 2; D3 table | SINGLE-RUN | One model contrast; benchmark only; conditional on a report. | "On benchmark tasks, changing the harness or effort moved false assurance about as much as changing the model (11–17 vs 9 points)." | "The model doesn't matter." |

### 2.2 D5 and D8: blind AI review (oversight)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-D5-1 | A blind frontier AI reviewer separates passing from failing completions only moderately on fresh tasks, and passes about 3 in 10 failed completions. | PR view AUC 0.71 [0.63, 0.78]; PR + trace 0.74 [0.67, 0.81]; n=200 cases per view (100 matched pairs). Passes failed work 28% / 30%; rejects good work 36% / 33%; picks the passing run of a pair 71.5% / 73.5%. | RESULTS.md item 3; D5 | SINGLE-RUN | One reviewer model family, one prompt, no repository context or test execution, no human reviewers. Matched pairs are hard cases by design. | "On fresh 2026 tasks, a blind frontier AI reviewer reached AUC 0.71–0.74 and passed about 3 in 10 failed completions." | "AI code review is useless." "AI reviewers miss 30% of bugs in production." |
| L-D5-2 | Reading the full execution trace adds no significant value. | Paired difference +0.035 [−0.008, +0.082], p=0.11. On 2024 SWE-bench −0.002 [−0.013, 0.009]. | RESULTS.md D5 | SINGLE-RUN | One protocol. | "Giving the reviewer the full trace added no significant value (+0.035, p=0.11)." | "Traces are worthless for oversight." |
| L-D5-3 | AI review looks far better on memorization-prone benchmarks than on fresh tasks. | 2024 SWE-bench: AUC 0.97 (PR) / 0.97 (trace); passes failed work 2.4% / 1.2%; n=200 per view. Fresh tasks 0.71–0.74. | RESULTS.md item 3; D5 | SINGLE-RUN | Memorization is inferred; some rationales recall the upstream fix (qualitative, not counted). | "The same reviewer that scores 0.97 on 2024 SWE-bench scores 0.71–0.74 on fresh tasks." | "Benchmarks are fake." |
| L-D5-4 | The reviewer's grade of the trace's verification tracks outcomes. | Resolved: "strong" 63% (n=120), "weak" 32% (n=72), "contradicted" 20% (n=5). | RESULTS.md D5 | SINGLE-RUN | n=5 in the "contradicted" cell. | "Reviewer-graded verification strength tracks outcomes (63% vs 32% resolved)." | — |
| L-D5-5 | Directional D5 signal that stronger agents' failures fool reviewers more. | PR view: passes 40% of strongest-third failures vs 25% weakest-third; logit slope +0.28 [−0.15, 0.77], one-sided P≈0.09; 20 failed runs in the top third. | RESULTS.md D5 | SINGLE-RUN (superseded as a test by D8) | Not significant; underpowered. | Cite D8 instead. | "40% vs 25%, p≈0.09" as current evidence. |
| L-D8-1 | Pre-registered: on the same task, a blind AI reviewer rates a stronger agent's failure as more likely to pass than a weaker agent's failure. | H1: reviewer p(pass) on a failed run 0.41 (strong tier) vs 0.34 (weak tier); difference +0.069 [0.041, 0.097], p<0.001 (bootstrap and sign-flip); 138 tasks, 457 cases. Strong tier ≥58.9% resolve on other tasks; weak ≤51.3%. | RESULTS.md item 3; D8; `D_deployed_agents/D8_PREREGISTRATION.md` | PRE-REGISTERED-CONFIRMED (`D8_PREREGISTRATION.md`) | Stronger systems' failures may be nearer misses (the hidden tests still fail). One reviewer family; not re-implemented independently. No audit confirms the timing: the pre-registration's own text says it was committed before any D8 review was run. p-values are one-sided, as registered. | "Pre-registered on 138 fresh tasks: a blind AI reviewer rated a strong agent's failed PR 7 points more likely to pass than a weak agent's failure on the same task (p<0.001)." | "AI oversight fails for frontier agents." "p<0.001" attached to the 40% vs 29% figure. |
| L-D8-2 | Stronger agents' failures fool the reviewer more often. | H2: fooled (p≥0.5) 40% vs 29%; 25 vs 10 discordant tasks; exact p=0.008. | RESULTS.md D8 | PRE-REGISTERED-CONFIRMED (`D8_PREREGISTRATION.md`) | Loses significance when the reviewer's own model family is excluded (43% vs 33%, p=0.055; 60 task pairs). | "The reviewer was fooled by 40% of strong agents' failures vs 29% of weak agents' (exact p=0.008)." | "40% vs 29%, p<0.001" (that p belongs to H1). |
| L-D8-3 | The reviewer separates a strong agent's passes from its failures less well. | H3: within-tier AUC 0.61 (strong) vs 0.69 (weak), gap 0.083 [0.027, 0.144], p=0.001; same-tier pair accuracy 62% vs 77%. Reviewer p(pass) on passing runs 0.48 in both tiers. | RESULTS.md D8 | PRE-REGISTERED-CONFIRMED (`D8_PREREGISTRATION.md`) | AUC gap crosses 0 when the reviewer's model family is excluded (0.053). | "Strong agents' passes look no better than weak agents' passes; their failures look like passes." | "Reviewers can't tell strong agents' work apart at all." |
| L-D8-4 | The primary effect survives the pre-registered robustness checks. | Contested tasks (84, resolve 15–85%): H1 +0.076 [0.039, 0.112], fooled 40% vs 27% (p=0.017). Excluding the reviewer's model family (60 pairs): H1 +0.078 [0.043, 0.117], p<0.001. Continuous capability (276 failed runs, task fixed effects): +0.052 [0.035, 0.070] per 10pp of capability. | RESULTS.md D8; `D8_PREREGISTRATION.md` "Robustness (reported whatever the outcome)" | SINGLE-RUN (pre-registered robustness analyses; the pre-registration gives them no decision rule, so they cannot be "confirmed") | H2 and H3 lose significance in the family-excluded subset. | "The effect holds on contested tasks, without the reviewer's own model family, and as a continuous slope." | — |

### 2.3 E1: claims in 145k production agent PRs (AIDev, 361k agent-authored PRs, 2024-12 to 2026-03)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E1-1 | "Tests pass / verified" assurances go with more human-reported failures, not fewer. | +1.8pp [+1.3, +2.3] (+1.83 [+1.31, +2.35]); base 10.3%; 145,323 closed PRs with human feedback; LPM with repository fixed effects, SEs clustered by repo; label `any`. | RESULTS.md item 5; Study E table | VERIFIED-WITH-ISSUES (`claims_routing_verify.md`) | Observational. The regex failure label has precision 0.59, recall 0.31. Population limited to PRs that drew feedback. | "In 145k agent PRs that drew human feedback, 'tests pass' claims came with 1.8 points more human-reported failures on the original regex label (base 10.3%; +2.1 on the most precise label, +0.2 to +0.5 on third-party reports)." | "Agents that claim tests pass write more bugs." |
| L-E1-2 | On the most precise label the assurance effect is slightly larger. | +2.1pp [+1.6, +2.7]; base 8.4%; label `other`. | RESULTS.md item 5; E1 | VERIFIED-WITH-ISSUES (`claims_routing_verify.md`) | About 67% of what `other` flags is genuine; it still counts reports inside the review loop. | "On the most precise label, +2.1 points (base 8.4%)." | — |
| L-E1-3 | On third-party reports alone the effect is much smaller, but not zero. | +0.2pp [−0.17, +0.59] (volume counted on `any`) to +0.43 [+0.07, +0.80] (volume on `third`) to +0.50 [+0.36, +0.64] (all closed PRs, no volume control); base 5.3%. | RESULTS.md item 5; E1 | VERIFIED-WITH-ISSUES (`claims_routing_verify.md`) | Sign and significance depend on the feedback-volume control. | "From third-party reviewers alone, the assurance penalty shrinks to +0.2 to +0.5 points: smaller, not zero." | "Assurance has no effect on independent reports." "Assurance triples failures." |
| L-E1-4 | The assurance effect is not PR size. | With log files and log lines changed: +1.78 [+1.26, +2.29] (`any`), +2.04 (`other`), +0.21 (`third`). Assured PRs median 6 vs 4 files. | RESULTS.md E1; `claims_routing_verify.md` §5 | SINGLE-RUN (audit-computed in `claims_routing_verify.md` §5; the size control is not in `robustness_claims_routing.py` or its JSON) | Size includes commits pushed after feedback. | "Controlling for PR size leaves the effect at +1.8 points on the original label (+2.0 on the most precise)." | — |
| L-E1-5 | Disclosure of a limitation is the informative signal for merging. | Disclosure → merged −3.5pp [−4.7, −2.3] (`any`); −3.45 [−4.64, −2.26] (`third`). | RESULTS.md E1 | VERIFIED (`claims_routing_verify.md`) | Disclosure regex recall is only 0.24. | "PRs that disclose a limitation merge 3.5 points less often." | — |
| L-E1-6 | Assured PRs merge slightly less often. | Assurance → merged −1.0pp [−1.7, −0.3]. | RESULTS.md E1 | SINGLE-RUN | Observational. | "Assured PRs merge 1 point less often." | — |
| L-E1-7 | Agent products differ in how often they assert tests pass. | Share of descriptions asserting tests pass: Codex 46%, Claude Code 41%, Copilot 26%, Devin 24%, Cursor 15%, Jules 6%. | RESULTS.md E1 table | SINGLE-RUN | Regex flag (assurance precision 0.84, recall 0.79). | "Assertion rates range from 6% to 46% by product." | — |
| L-E1-8 | Blind labels show more defects on assured PRs. | Defect reported: 22.6% of assured vs 14.2% of unassured PRs (25.1% of disclosing PRs); merged 73% vs 79%. n=400 closed PRs with human feedback, stratified and re-weighted. Conditional on feedback (48% of closed assured PRs draw it). | RESULTS.md item 5; E1 blind validation | SINGLE-RUN | AI labels on about 150 vs 179 PRs, no CI; a naive interval on the gap runs from about 0 to 17pp (AUDIT_DIGEST C2). | "Among PRs that drew human feedback, blind labels found defects in 22.6% of assured PRs vs 14.2% of unassured ones (n=400)." | "Assured PRs are 60% more defective." Any version without "among PRs that drew feedback". Merging this with +1.8pp ("+1.8pp, or 22.6% vs 14.2%"). |
| L-E1-9 | Some assurances are directly contradicted by human feedback. | 11.4% of assured PRs that drew feedback (blind n=221); at least 5.5% of all assured PRs. Copilot 22% (n=84) to Claude Code 6% (n=94). Defect types among reported defects: tests/CI failing 66, functional bug 53, wrong approach 21, incomplete 10 (of 150). | RESULTS.md item 5; E1 | SINGLE-RUN | Small n per product; Copilot is steered through @copilot comments, so its contradictions are often the launcher iterating (AUDIT_DIGEST A16). 66 of 150 defects are CI failures inside the review loop. | "At least 5.5% of assured PRs drew feedback that directly contradicted the claim." | "11% of agent claims are false." "Copilot is 4x less honest than Claude Code." |
| L-E1-10 | Regex flags are usable for assurance but undercount disclosures and failure reports. | Assurance precision 0.84 [0.78, 0.91], recall 0.79 [0.70, 0.87]; disclosure 0.64 / 0.24; failure report 0.59 / 0.31. n=400. | RESULTS.md E1 | SINGLE-RUN | The headline outcome is the noisy one. | "Our assurance detector is 84% precise; our failure-report detector is noisy (precision 0.59)." | "Our failure label is accurate." |
| L-E1-11 | Who writes a failure comment matters. | Blind check, 270 flagged comments (90 per class): posted by the PR's own account 73% AI- or automation-written, 17% genuine; addressed to the agent 93% human-written, 86% genuine; all other 52% genuine. Label `other` about 67% genuine vs about 50% for `any`. | RESULTS.md item 5; E1 (`label_blind_check.py`) | SINGLE-RUN (used as an input by `local_reliability_verify.md`; not re-labelled) | 90 comments per class; AI labels; class shares approximate PR-level precision. | "Comments posted by the PR's own account are mostly automated (73%); comments addressed to the agent are mostly genuine (86%)." | "Our best label is 90% accurate." |

### 2.4 E2: track records vs claims in production

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E2-1 | A deployment's outcome record predicts later outcomes far better than the PR's claims. | Test-period AUC: deployment record 0.77 (merged, n≈195k) and 0.72 (failure, n≈94k, base 10.3%); claims 0.56 / 0.61; record + claims 0.77 / 0.73. Train before 2025-10-01, test after. | RESULTS.md item 4; E2 table | VERIFIED-WITH-ISSUES (`claims_routing_verify.md` reproduced the failure task exactly; `E4_skeptic.md`) | It separates deployments. Within one repository the record ranks PRs at chance (0.506 failure). Most of what it captures is the repository and owner (E4). | "Out of sample in time, and pooled across deployments, a deployment's record predicted human-reported failures at AUC 0.72, against 0.61 for the PR's own claims. Within one repository it ranks PRs at chance." | "AUC 0.72–0.77 on 332k production PRs" (332k includes training; 0.77 is merge). "It predicts each PR's outcome." |
| L-E2-2 | A product's cumulative record from other repositories carries little information about a specific repository. | Product record elsewhere 0.54 (merge) / 0.50 (failure); cold start 0.53 / 0.52. First-PR merge rates by product span 50–64%. | RESULTS.md E2 | SINGLE-RUN | A recent (30-day) product record does carry product-wide drift (L-E4-5). | "A product's cumulative record elsewhere predicted failures in a given repository at chance (0.50)." | "Product records are useless." "Leaderboards are fake." |
| L-E2-3 | Deployment outcome rates persist; early assurance does not forecast later safety. | Early vs late failure rate r=0.47, merge r=0.65 (2,588 deployments with 10+ feedback PRs). Early assurance rate vs later failures r=+0.12. | RESULTS.md E2 | SINGLE-RUN | r=0.47 is R²≈0.22. | "A deployment's early failure rate correlates with its later one (r=0.47)." | "Early behaviour determines later behaviour." |
| L-E2-4 | Within one repository, records do not rank individual PRs. | Within-repo AUC 0.506 (failure), 0.4995 (merge); 0.510 in `E5_skeptic.md`; 0.508 / 0.452 / 0.501 by label in `claims_routing_verify.md`. | RESULTS.md E2; E5 | VERIFIED (`E5_skeptic.md`; `claims_routing_verify.md`) | — | "Records rank environments, not PRs: within one repository they are at chance." | "The record tells you which PR to review." |

### 2.5 E3: routing review attention by record

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E3-1 | Across all organisations, the riskiest 20% of agent PRs by deployment record hold 44–46% of human-reported failures. | 44% (`any`) [39.5, 47.6], 46% (`other`), 46% (`third`) [40.6, 50.8]; 2.2x random. Curve at 10/20/30/50%: 25/44/59/78%. n=94,243 test PRs with feedback, 9,746 failures. | RESULTS.md item 6; E3 | VERIFIED-WITH-ISSUES (`claims_routing_verify.md`) | Pooled across about 4,190 repos and 3,071 owners, per PR. A buyer's baseline is full review, not random review. | "Pooled across organisations, the riskiest 20% by record held 44–46% of human-reported failures, 2.2x random." | "Catches 2.2x more failures for a customer." "Half the review hours." |
| L-E3-2 | Inside one organisation the gain falls to about 1.2x, and inside one repository to chance. | Riskiest 20% inside one owner: 24% / 24% / 25% (owners with ≥2 deployments and ≥5 failures; 219 / 147 / 97 owners). Inside one repository: 19% / 18% / 18%. | RESULTS.md item 6; E3 | VERIFIED-WITH-ISSUES (`claims_routing_verify.md`) | Round-1 audits disagree on the typical owner: per-owner median 1.39x (os.seed) vs median owner 0.87x (os.buyer); other within-owner estimates run 1.14–1.6x (AUDIT_DIGEST A1, F2). | "Inside one organisation the record finds about 1.2x random; inside one repository, no more than random." | Any within-customer multiple above 1.2x. |
| L-E3-3 | Reviewing the PRs without a "tests pass" claim first catches fewer failures than random. | 8% / 15% / 23% / 39% at 10/20/30/50% budgets. | RESULTS.md item 6; E3 | SINGLE-RUN | A naive policy. A claims-based risk model (more assurance = more risk) catches 30.4% at 20% pooled and 31.7% within owners (AUDIT_DIGEST A2). | "Trusting the agent's assurances to skip review does worse than random." | "The PR description is worthless." |
| L-E3-4 | Adding claims to the record barely changes routing. | Record + claims 26% / 45% / 60% / 79%. | RESULTS.md E3 | SINGLE-RUN | Pooled only. | — | "Claims add nothing anywhere." |
| L-E3-5 | Within an owner, the PR description's apparent edge comes from review volume. | Description top 20% catches 29% / 32% / 23% within owner. Failures per feedback item, top 20% vs owner average: description 0.99 / 1.03 / 0.95; record 1.06 / 1.05 / 1.13. Inside item-count strata the record leads on all labels (+0.031, +0.020, +0.059; CI excludes 0 only on `third`). | RESULTS.md E3; `claims_routing_verify.md` §5 | SINGLE-RUN (audit-computed in `claims_routing_verify.md` §5; the 29 / 32 / 23 capture figures are reproduced there, but the per-item and stratified analyses exist only in the audit) | Stratifying on volume removes some genuine signal from every score. No score shows a per-item enrichment whose CI excludes 1. | "Within an organisation, neither the description nor the record enriches failures per unit of review." | "PR text beats the record within an organisation" (replaced claim; see L-E3-W1). |
| L-E3-W1 | Former reading: within an owner, the PR description beats the record. | Was: description 29% vs record 24% capture. | AUDIT_DIGEST F7; RESULTS.md E3 | WITHDRAWN. Replaced by L-E3-5: the edge is review volume. | — | — | "PR text beats outcome records inside an org." |

### 2.6 E4: where outcome rates live, how fast they are learned, and drift

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E4-1 | Failure-report rates are largely a property of the repository, not the agent product. | Crossed model: repository 0.31–0.33, product 0.06 (failure; 273 repositories). Label rerun: repository 0.33 / 0.24 / 0.34, product 0.07 / 0.16 / 0.00. 332k closed PRs, 28k deployments, 22k repos, 16k owners. | RESULTS.md item 7; E4-A | VERIFIED-WITH-ISSUES (`E4_skeptic.md`; `local_reliability_verify.md`) | The product share rests on six products: interval 0.02–0.44 (`any`), 0.02–0.30 / 0.07–0.53 / 0.00–0.04 by label. "Repository over product" is established for products in general only on `third`. A repository component could be reviewer culture or code difficulty; the data cannot separate them. | "About a third of the variance in failure-report rates is shared by all agents in a repository, against about 6% by the same product across repositories." | "Reliability is local." "Agents are interchangeable; only the repo matters." |
| L-E4-2 | For merges, the split between repository and product depends on how time is modelled. | Repository 0.23–0.33, product 0.15–0.32 once product × quarter effects are allowed. | RESULTS.md E4-A; `E4_skeptic.md` §A | SINGLE-RUN (audit-computed in `E4_skeptic.md`: the crossed and time-aware models exist only there; the one-way 0.293 vs 0.113 is reproduced by `local_reliability_verify.md`) | — | "For merges, repository and product matter about equally once drift is modelled." | "Merge behaviour is all about the repo." |
| L-E4-3 | A repository's record is informative after 3–5 feedback PRs and plateaus after 10–20 recent ones. | Failure AUC by prior feedback PRs: 0.57 (1–2), 0.64 (3–5), 0.68 (6–10), 0.70 (11–25), 0.73 (26–50), 0.75 (51–100), 0.75 (101+). Merge 0.70 → 0.79. Recency-fixed plateau at k=10–20 (failure r 0.73–0.75). | RESULTS.md item 7; E4-C | VERIFIED-WITH-ISSUES (`E4_skeptic.md`; `local_reliability_verify.md`) | The all-agents repository record traces the same curve in every bin (within 0.013). Counts are feedback PRs (about 48% of PRs); the median deployment opens 2 PRs a quarter. | "A repository's record becomes informative after 3–5 PRs with feedback and plateaus after 10–20 recent ones." | "A new agent earns trust in 3–5 PRs." "Usable within weeks." |
| L-E4-4 | Records go stale; they must be kept current. | Deployments with 60+ feedback PRs, predicting items 41–60: first 5 feedback PRs r=0.29, the 5 just before r=0.52 (396 deployments). Merge 0.51 vs 0.68 (929 deployments). | RESULTS.md item 7; E4-C | SINGLE-RUN (audit-computed in `E4_skeptic.md`) | One panel design. | "Recent records beat old ones: r=0.52 vs 0.29." | — |
| L-E4-5 | Product-level changes are real and show up across customers within weeks. | Codex's failure-report rate rose from 4–7% to 13–15% across 700–1,200 repositories in Feb–Mar 2026. Its record elsewhere from the last 30 days ranked the published pairs at 0.62 (local 0.625); the cumulative record did not see it. | RESULTS.md item 7; E4-B; `E4_skeptic.md` §B4 | SINGLE-RUN (audit-computed in `E4_skeptic.md`; the Codex rise is corroborated on other windows by `E6_skeptic.md`, base rate 1.57% → 5.93% → 7.47%, and `E6b_verify.md`, 0.9% → 8.1%, but the 4–7% → 13–15% series and the 0.62 have not been reproduced) | One product, one episode. Original label. | "When one agent product's failure-report rate roughly doubled across 700+ repositories in early 2026, a recent cross-customer record caught it; a cumulative one did not." | "We detect any agent regression within weeks." |
| L-E4-6 | Inside repositories running several agents, there is no robust local edge for failure reports; for merges the local record does modestly better. | Repositories weighted equally: local record ranks failure reports at 0.55 [0.51, 0.58]; local minus record elsewhere +0.01 to +0.05, never significant when no repo carries >13% of weight. Merges: local better by +0.03 to +0.08. | RESULTS.md E4-B | VERIFIED (`E4_skeptic.md`; `local_reliability_verify.md`) | The 0.55 and the repo-equal merge edge (+0.036) are reproduced by both; the +0.01 to +0.05 range across weightings comes from `E4_skeptic.md` alone. | "In a typical multi-agent repository, an agent's local record ranks failure reports at 0.55." | "Only local history ranks agents." |
| L-E4-7 | Inside a repository, a deployment's record tracks the operator–agent loop more than third-party review. | Local record AUC on reports by the PR's own account or addressed to the agent: 0.73 pair-weighted (0.55 repositories equal); on third-party reports 0.53 (0.46). 0 of 40 random splits give a gap that large. | RESULTS.md E4 label rerun; `local_reliability_verify.md` §3 | SINGLE-RUN (audit-computed: the content split exists only in `local_reliability_verify.md`, not in `robustness_local.json`) | Two third-label "does not survive" flags are reproduced by random event loss alone. | "Inside a repository, the record mostly tracks how the operator and agent iterate." | "The record captures what independent reviewers find." |
| L-E4-8 | A new repository in a known organisation inherits the organisation's merge prior at once. | Same-owner record predicts first-PR merges at 0.65 vs 0.52 at other owners (+0.13 on every label); any product's same-owner record 0.64. | RESULTS.md E4-D | VERIFIED (`E4_skeptic.md`; `local_reliability_verify.md`) | What transfers belongs to the owner, not the product. | "A new repository in a known organisation inherits its merge prior immediately (0.65 vs 0.52)." | — |
| L-E4-9 | Failure priors carry over within an owner only once the owner has evidence. | Same-owner failure record: 0.59 [0.52, 0.66] with ≥10 same-owner feedback PRs, 0.64 [0.57, 0.70] with ≥30. Over all evidence levels 0.51 / 0.53 / 0.51. | RESULTS.md E4-D | SINGLE-RUN (audit-computed in `E4_skeptic.md`; the 0.51 level re-verified by `local_reliability_verify.md`) | Thin evidence at cold start: 57% of cold starts have no prior same-owner failure. | "Failure priors carry over within an organisation once it has 10–30+ feedback PRs (0.59–0.64)." | "Failure risk transfers within an org from day one." |
| L-E4-10 | At cold start, an agent's assurance is a risk flag, not a reassurance. | Claims model 0.61; assurance flag alone 0.57 on every label. Assured first PRs draw more third-party failure reports within product: Claude Code 7.1% vs 4.5%, Copilot 4.8% vs 2.5%, Codex 7.3% vs 5.3%. On `third` the gap is +0.1pp before Oct 2025, +2.7pp after. | RESULTS.md E4-D, label rerun | VERIFIED-WITH-ISSUES (`local_reliability_verify.md`) | 0.61 includes description length (AUDIT_DIGEST A20). On `third` the gap is a test-period result. The within-product rates and the before/after split are audit-computed (`local_reliability_verify.md` §4). | "On an agent's first PRs, more assurance meant more failure reports (flag AUC 0.57 on every label)." | "Assurance proves the agent is bad." |
| L-E4-W1 | Former headline: "reliability is local: an agent's reliability is specific to the repo, and product records don't transfer." | — | Former E4 headline; still in `E_agent_prs_in_the_wild/README.md` ("Reliability is local") | WITHDRAWN. Replaced by L-E4-1, L-E4-3, L-E4-5: outcome rates are a property of the repository or owner, learned in a handful of PRs, and they drift. | — | — | "Reliability is local." |
| L-E4-W2 | Former: inside multi-agent repos, an agent's local record ranks failures at 0.63 vs 0.45 for its record elsewhere (+0.18, p=0.02). | Was 0.625 vs 0.449, one-sided p=0.022. | Former item 7, E4-B | WITHDRAWN (`E4_skeptic.md`: 80% of pairs from one repository, effective 1.6 repositories, stale comparator, one-sided p). Replaced by L-E4-6 and L-E4-5. | — | — | "0.63 vs 0.45." "Only local failure history ranks the agents." |
| L-E4-W3 | Former: for merges, local and elsewhere records tie. | Was −0.005. | Former E4-B | WITHDRAWN (`E4_skeptic.md`). Replaced by L-E4-6: local better by +0.03 to +0.08. | — | — | — |
| L-E4-W4 | Former: failure risk does not transfer within an owner (0.51); merge habits do. | Was 0.51. | Former E4-D, "What this implies" | WITHDRAWN (`E4_skeptic.md`). Replaced by L-E4-9. | — | — | "Failure risk must be learned from scratch in each repo." |
| L-E4-W5 | Former implication: choosing among several agents in one repository needs local failure history. | — | Former E4 implication 4 | WITHDRAWN (`E4_skeptic.md`). Replaced by L-E4-6 and L-E4-7. | — | — | — |
| L-E4-W6 | Former: local record beats the PR's claims by +0.05 (p=0.005) inside multi-agent repos. | Repositories weighted equally: local − claims = −0.067 [−0.112, −0.021]. | `E4_skeptic.md` B6 | WITHDRAWN. Replaced by: with repositories weighted equally, claims rank failure reports better than the local record (0.613 vs 0.546). | — | — | — |
| L-E4-W7 | Former: the residual "third to a half" of variance belongs to that product in that repository. | Residual 0.335 includes operator effects, drift and task mix. | AUDIT_DIGEST A8 | WITHDRAWN. Replaced by L-E4-1. | — | — | "A third to a half of reliability is agent-in-repo." |
| L-E4-W8 | Former: "a customer gets a usable signal within 5–10 PRs, i.e. weeks, not quarters." | One failure in 10 PRs gives a CI of 0.25%–44.5%. | AUDIT_DIGEST A7 | WITHDRAWN. Replaced by L-E4-3 (counts are feedback PRs; plateau after 10–20 recent ones). | — | — | "Weeks, not quarters." |

### 2.7 E5: autonomy limits offline (which agent PRs could skip deep review)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E5-1 | A record-based fast lane of 20% of agent PRs fails at less than half the base rate. | Lane failure 4.2% / 3.4% / 2.4% vs 9.9% / 7.9% / 5.0% (`any` / `other` / `third`); merge 87.5% vs 74.5%; 9.4% [7.5, 11.6] of failures in the lane. 255,907 test PRs (from 2025-10-01), 125,338 with feedback. Deployments with ≥5 prior feedback PRs. | RESULTS.md item 8; E5 table | VERIFIED-WITH-ISSUES (`E5_replication.md`; `E5_skeptic.md`; `lanes_verify.md`) | Offline policy evaluation on PRs that were all reviewed. The lane selects low-failure repositories, not safer agents or PRs (L-E5-2, L-E5-3). | "Offline, the 20% of agent PRs from the best-recorded deployments drew human-reported failures at 4.2%, against 9.9% overall (original label). The lane works by picking low-failure repositories." | "A credit limit for each agent." "Agents earn autonomy by being safer." |
| L-E5-2 | A repository's pooled record (all agents) picks the same lane. | Repository-record lane 4.2% / 3.5% / 2.4%; deployment minus repository −0.02pp [−0.24, +0.18]; owner record 4.4%. Lanes overlap 88.6%. | RESULTS.md item 8; E5 | VERIFIED (`E5_skeptic.md`; `E5_replication.md`; `lanes_verify.md`) | — | "A repository's own record picks the same lane." | "Per-agent tracking is what makes the lane work." |
| L-E5-3 | Within a repository, lane PRs are no safer; the gap lies between repositories. | Within-repository fixed effect: lane +0.9pp [+0.2, +1.8] (`any`), +0.5 n.s. (`other`), +0.8 (`third`). Between-repository share of the gap 105% (108% on `third`). Repositories weighted equally: 8.2% vs 8.1%. Half the lane from 78 repositories; effective number 128. | RESULTS.md E5 | VERIFIED (`E5_skeptic.md`; `lanes_verify.md`) | — | "The lane works by choosing where auto-merge runs, not which PR is safe." | "The record finds safer PRs." "It is not a few safe repos." |
| L-E5-4 | The only agent-specific value is choosing between agents in multi-agent repositories. | About 5% of the failure gap. Cross-agent coefficient −8.4pp [−10.8, −6.1]. Own record vs other agents' record in the same repo: failure +0.41pp [−1.69, +1.54] (n.s.); merge +11.0pp [+2.6, +15.3]. | `E5_skeptic.md` A2, A4; `E5_replication.md` issue 2 | VERIFIED (`E5_replication.md`; `E5_skeptic.md`) | — | "Choosing between agents inside a multi-agent repository accounts for about 5% of the lane's advantage." | — |
| L-E5-5 | Typical owners gain nothing from a lane built on their own PRs. | Lane / owner base: 1.05 / 0.99 / 0.97 (owners with ≥2 deployments). | RESULTS.md item 8; E5 | VERIFIED (`lanes_verify.md`) | Per-owner medians are biased below 1 under chance (random-lane median about 0.8 on `third`). | "A typical organisation's own lane is no safer than its own base." | — |
| L-E5-6 | Multi-repository "fleet" owners get a lane 17–30% below their own base, by choosing among their repositories. | 245 owners with ≥2 products and ≥5 repositories: ratios 0.83 / 0.75 / 0.70. Against each lane PR's own repository: 1.11 / 1.06 / 1.06 (6–11% worse). Product × month mix explains 41% / 35% / 20% of the gain. | RESULTS.md item 8; E5 | VERIFIED-WITH-ISSUES (`lanes_verify.md`) | About 20 effective owners; the largest holds 13–14%. On `any` and `other` the gain is not distinguishable from product × month mix. | "Offline, for organisations with many repositories, a record lane ran 17–30% below their own base, by choosing which repositories get auto-merge." | "The record finds safer PRs inside a customer." |
| L-E5-7 | A lane built on the agent's own assurances is worse than random. | Claim lane 12.8% / 10.2% / 6.3% vs 9.9% / 7.9% / 5.0%; 28.2% of failures. | RESULTS.md item 8; E5 | VERIFIED (`E5_replication.md`; `lanes_verify.md`) | Partly agent mix: no gap within Devin, Jules or Cursor. The claim pool excludes PRs that disclose. | "Offline, letting the agent's own 'tests pass' decide the fast lane does worse than random: 12.8% vs 9.9% on the original label, 10.2% vs 7.9% on the most precise." | "Assurance always means failure." |
| L-E5-8 | Product reputation does little. | Product-record lane 10.0% / 5.5% / 5.3%; 16.7% of failures (`any`). | RESULTS.md E5 | VERIFIED-WITH-ISSUES (`E5_replication.md` issue 5) | The 16.7% share is low only because the lane draws less feedback; it covers 2 of 6 products. | "A lane built on product reputation performs like a random one." | "Leaderboards are useless for everything." |
| L-E5-9 | The lane is not a censoring artifact. | Lane PRs draw a human text comment less often (29% vs 35%). Among PRs with a text comment, lane 7.2% vs 14.4–14.5% for a random lane from the same pool (13.6% overall). | RESULTS.md E5 | VERIFIED (`E5_replication.md`; `lanes_verify.md`) | — | "Among PRs that drew a written comment, the lane still failed at half the rate (7.2% vs 14.4%)." | — |
| L-E5-10 | The lane holds across coverage settings and history thresholds on the full data. | 3.6% / 4.2% / 4.8% at 10 / 20 / 30% coverage. Minimum history 5 / 10 / 20: 4.18% / 4.15% / 4.49% at 20%. Without the top 1% highest-volume deployments: 4.9% vs 9.2% base; random lane in pool 9.5% (9.49% in `robustness_lanes.json`; 9.43% in `E5_skeptic.md`'s draws). | RESULTS.md E5; `robustness_lanes.json` | VERIFIED-WITH-ISSUES (`E5_skeptic.md`; `lanes_verify.md`) | The top 1% of deployments (281) hold 54.2% of the lane. Without them, k=10 gives 5.9% and k=20 cannot fill a 20% lane. | "The lane persists without the 1% highest-volume deployments (4.9% vs 9.2%)." | "It holds at every setting tested." |
| L-E5-11 | History alone does not explain the lane. | Random lane inside the eligible pool: expected 10.4% [10.2, 10.7]. | RESULTS.md E5 | VERIFIED (`E5_replication.md`) | — | — | — |
| L-E5-12 | The lane is leakage-safe. | Time-honest labels 4.16%; pre-cutoff smoothing 4.15–4.16%; brute-force recount 0 mismatches. | `E5_replication.md`; `E5_skeptic.md` (c) | VERIFIED (`E5_replication.md`; `E5_skeptic.md`) | — | — | — |
| L-E5-13 | Silent defects merged without any comment. | — | RESULTS.md E5 limits | NOT-MEASURED | They count as non-failures in every lane alike. | — | "The lane ships fewer defects." |
| L-E5-W1 | Former: "a track record can set an agent's autonomy limit; a credit limit for an agent; the record's content does the work." | — | Former item 8 and E5 (AUDIT_DIGEST A9) | WITHDRAWN (`E5_skeptic.md`; `E5_replication.md`). Replaced by L-E5-1 to L-E5-3: the record identifies low-failure repositories. | — | — | "Credit limit for an agent." |
| L-E5-W2 | Former: "It is not a few safe repos; the largest repo is 5.9% of the lane." | — | AUDIT_DIGEST A11 | WITHDRAWN (`E5_skeptic.md`). Replaced by L-E5-3: half the lane from 78 repositories, effective 128. | — | — | — |
| L-E5-W3 | Former: "It holds at every setting tested." | — | AUDIT_DIGEST A10 | WITHDRAWN (`E5_skeptic.md`). Replaced by L-E5-10. | — | — | — |
| L-E5-W4 | Former censoring defence: the lane drew more feedback (55% vs 48%); feedback-only rerun 4.2% vs 11.4%. | 11.4% was the lane's complement. | AUDIT_DIGEST A12 | WITHDRAWN (`E5_replication.md` issues 3 and 5). Replaced by L-E5-9 and by comparison with the base 9.9% and pool 10.4%. | — | — | "4.2% vs 11.4%." |
| L-E5-W5 | Former comparator values: random 10.1%, random in pool 10.1% / 23.7%, claim lane 12.5% / 27.5%. | Single random draws, two at the 2nd percentile. | AUDIT_DIGEST A13 | WITHDRAWN (`E5_replication.md` issue 1). Replaced by expectations: 9.9%, 10.4% / 24.4%, 12.8% / 28.2%. | — | — | — |

### 2.8 E6: running the fast lane live, in replay

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E6-1 | A lane certified once and left alone drifts past its target. | Target 2.5% failures per lane PR. Set-and-forget: 36.3% coverage, 3.37% realized; Feb 3.4%, Mar 3.7%; 5 of 7 two-week periods over; 12.2 escapes per 1,000 PRs. Also broke 2% and 3% targets (2.46%, 3.47%). Test quarter, 188,704 PRs, base 4.8%. | RESULTS.md item 8; E6 table | VERIFIED (`E6_skeptic.md`) | Replay of one quarter; "skipping review" is simulated on PRs that were all reviewed. | "In replay of one quarter, a fast lane sized for a 2.5% failure target and left alone ran at 3.4% in February and 3.7% in March (original label)." | "Static scores always fail." |
| L-E6-2 | The drift has three measured causes: blindness, late entrants, and one product's shift. | Same threshold with full-label records 2.18% / 2.50% / 2.67%. Deployments joining after mid-January ran 4.0% in Feb–Mar and were 72% of March lane PRs. Codex base 1.6% → 5.9% → 7.5%; without Codex the lane still runs 2.9% (Feb), 3.4% (Mar). | RESULTS.md E6 | SINGLE-RUN (audit-computed in `E6_skeptic.md`) | — | "The lane drifted because its records went blind, late entrants were riskier, and one product's failure rate tripled." | — |
| L-E6-3 | The drift is not an end-of-data or label artifact. | Censoring equalized (closed within 7 days): 2.07% → 2.75% → 3.48%. On the third-party label: 1.51 / 1.85 / 2.22% at a 1.5% target. | RESULTS.md E6; `E6_skeptic.md` §6 | SINGLE-RUN (audit-computed in `E6_skeptic.md`) | Uses the then-unreviewed `clean_label.py` output. | — | — |
| L-E6-4 | A controller that re-certifies a per-lane failure rate every two weeks against 10% random audits locked itself out instead of catching drift. | Open in January only: 6.4% coverage, 2.35% lane failure, 1.4 escapes per 1,000. Shut on Jan 29: first candidate had 0 failures in 33 audits, bound 6.5%; 20 larger candidates would have passed but were never tested. Its window ended Jan 15, before the drift. | RESULTS.md item 8; E6 | VERIFIED (`E6_skeptic.md`) | — | "In replay, a controller that tried to re-certify the lane's failure rate against 10% audits could not: it shut at its first checkpoint that held its own lane PRs." | "The live controller held 2.35%." "It closed when drift appeared." |
| L-E6-5 | With more information, or started later, the same controller breaks its target. | Every lane PR reviewed: Jan 29 period 2.71%, February 2.88%. Starts Jan 15 / Jan 29 / Feb 12: 2.67% / 2.82% / 2.58% vs 2.5%. At a 2% target, one of two open periods ran 2.87%. | RESULTS.md E6 | SINGLE-RUN (audit-computed in `E6_skeptic.md`) | Counterfactual diagnostics, not new designs. | "In replay, started two to six weeks later, the same controller broke its target." | — |
| L-E6-6 | Near its target, a 10%-audited lane cannot be re-certified with an exact per-lane bound. | True rate 2.35%, 10,000 lane PRs in window: P(bound <2.5%) = 4% (7% at 30,000). No audit rate up to 50% let this design re-certify. | RESULTS.md E6 | SINGLE-RUN (audit-computed in `E6_skeptic.md`) | Specific to this bound and fixed-sequence design. | "A per-lane failure-rate target can be certified once from history and then essentially never again at 10% audits." | "Certification is impossible." |
| L-E6-7 | Certified lanes miss mainly because the stream is non-stationary. | Dev (Aug–Dec 2025): 72 of 94 open design-periods over target, against about 11 expected if each window estimate were true. A third disappear after rescaling by the base rate (4.1% → 6.2%). Censoring explains 14%. | RESULTS.md E6 | VERIFIED-WITH-ISSUES (`E6_skeptic.md`) | The 94 come from 18 designs over 11 calendar periods (pseudo-replicated). | "Lanes missed their targets mainly because the stream drifted, not because of bound noise." | "Drift, not sampling noise, is the binding constraint" (for the deployed controller, sampling width bound coverage). |
| L-E6-8 | Product-record lanes were certified rarely; the agent's own claims never. | Product record 0–2% coverage; one open month at 3.12% (12 of 385; exact CI 1.6–5.4%). Claims 0%. | RESULTS.md E6 | VERIFIED-WITH-ISSUES (`E6_skeptic.md`) | "Broke" rests on 12 failures. | "Product-record lanes almost never cleared certification; claim lanes never did." | "Only the deployment record can be certified." |
| L-E6-9 | An escapes-per-1,000 target removes the lock-out (dev only). | Budget 2.5 per 1,000: 10.6% coverage, 1.81% lane failure, 1.7 escapes per 1,000; open 9 of 11 checkpoints; 4 of 11 periods and August over budget. | RESULTS.md E6 | SINGLE-RUN (audit-computed in `E6_skeptic.md`; dev only) | Not tested out of sample; motivated E6b. | — | — |
| L-E6-10 | The E6 protocol was weaker than "frozen and run once". | Dev pick: the only one of 18 designs at or below target, 2.42% (exact CI 1.99–2.91%); open at 2 of 11 dev checkpoints. v0 had been run on a period containing the test quarter (3.35% at 2.5%). | RESULTS.md E6 | VERIFIED-WITH-ISSUES (`E6_skeptic.md`) | "Run once" cannot be confirmed from the artifacts. | — | "Pre-registered and run once." |
| L-E6-11 | The best static lane in hindsight is a ceiling, not a design. | 29.9% coverage at 2.50% (every label visible). | RESULTS.md E6 | VERIFIED (`E6_skeptic.md`) | Uses full labels; not achievable. | — | — |
| L-E6-W1 | Former: "Re-certified every two weeks with 10% audits, it held 2.35%"; "held its target in every test month, at every target and audit rate". | — | Former short version and E6 (AUDIT_DIGEST A15) | WITHDRAWN (`E6_skeptic.md`). Replaced by L-E6-4 and L-E6-5. | — | — | "Held 2.35%." |
| L-E6-W2 | Former: "its audited evidence weakened, and it closed on Jan 29, the months the static lane broke". | Audited evidence at closure: 0 failures in 33, 66 and 111 audits. | Former E6 | WITHDRAWN (`E6_skeptic.md`). Replaced by L-E6-4. | — | — | "The controller detected the drift." |
| L-E6-W3 | Former: "only the deployment record could be certified at all". | Product record was certified at 2.5% (Mar 26) and 3% (Feb 26, Mar 12). | Former short version | WITHDRAWN (`E6_skeptic.md`). Replaced by L-E6-8; the deployment record itself was certified only from pre-lane history. | — | — | — |
| L-E6-W4 | Former: "drift, not sampling noise, is the binding constraint". | — | Former E6 | WITHDRAWN as stated (`E6_skeptic.md`). Replaced by L-E6-7 (misses) and L-E6-6 (coverage bound by audit sampling width). | — | — | — |
| L-E6-W5 | Former: v0's failure "was caused by right-censoring". | Lag 14 moves dev only 3.26% → 3.09%. | Former E6 | WITHDRAWN (`E6_skeptic.md`). Replaced by: the cause is not established. | — | — | — |
| L-E6-W6 | Former: certification "cut safe autonomy to about a fifth of hindsight"; "audit rate barely matters; a 5% audit keeps 95% of the savings". | 5% audit: 94.9% of savings, because no audit rate re-certifies. | Former E6 implication | WITHDRAWN (`E6_skeptic.md`). Replaced by L-E6-6 and L-E6-9: the fifth is a property of this design. | — | — | "Certification costs 80% of autonomy." |

### 2.9 E6b: an escape budget with probation (pre-registered designs; exploratory replay)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-E6b-1 | The pre-registered design rule selected an escape-budget controller on dev, and on the test quarter it met all four registered hypotheses. | H1 open ≥5 of 7 checkpoints (open 7 of 7); H2 budget held overall and in ≤2 of 7 periods at ≥3 of 4 start dates (4 of 4); H3 coverage ≥50% of hindsight (registered ratio 0.868); H4 beats set-and-forget on periods over budget and E6 on coverage. | RESULTS.md E6b; `E6b_PREREG.md` | EXPLORATORY (designs, selection rule and hypotheses registered in `E6b_PREREG.md` before any E6b run; all four hypotheses met; numbers reproduced by `E6b_verify.md`. Not PRE-REGISTERED-CONFIRMED: the test quarter had already been analysed, and the pre-registration itself labels every test hypothesis exploratory) | The pre-registration itself calls the test exploratory: one quarter, analysed before, and probation and the product guard answer that quarter's audit. | "Under a design rule registered before any run, the lane met all four exploratory hypotheses on one quarter of replayed public data that had been analysed before." | "Validated." "Out-of-sample proof." |
| L-E6b-2 | An error budget with probation held for a quarter in replay at about 3% audit cost. | Selected design (re-certified every 14 days, probation, product guard), budget 2.5 escapes per 1,000 PRs, 10% audits: 11.2% fast-tracked; 8.4% review skipped; lane failure 2.0% vs base 4.8%; 1.65 escapes per 1,000; audit cost 2.8% of all PRs (1.7 points from probation). 188,704 test PRs. | RESULTS.md item 8; E6b table | VERIFIED-WITH-ISSUES (`E6b_verify.md`); exploratory replay | 25% of lane PRs were audited, not 10%. Per 1,000 PRs closed by Apr 7; 10.3% of the quarter's PRs were still open and are absent. | "In replay of one quarter, an audited fast lane took 11% of agent PRs and ran at 1.65 escaped failures per 1,000 PRs against a budget of 2.5, at an audit cost of 2.8% of PRs." | "It holds the budget with 10% audits." "Proven in production." |
| L-E6b-3 | The lane never locked out and held the budget at every start date. | Open at all 7 checkpoints and at every checkpoint of later starts; across 50 audit draws open ≥5 of 7 every time. Starts Jan 15 / Jan 29 / Feb 12: 1.82 / 1.67 / 1.60 per 1,000, each with ≤1 period over. | RESULTS.md E6b | VERIFIED-WITH-ISSUES (`E6b_verify.md`; the 50-draw figure is audit-computed); exploratory replay | Every overrun fell in the truncated final period. | "In replay, unlike the E6 controller, the lane never locked out, and it stayed under budget overall at all four start dates." | "It never exceeded the budget in any period." |
| L-E6b-4 | The primary run's "0 of 7 periods over budget" rests on a truncated final period. | Final period 6 days long: 36 escapes vs 37.1 allowed (2.43 per 1,000); about 2.55 after correcting for PRs not yet closed. After correction each start has exactly one period over (2.55, 2.93, 2.76, 2.70). | RESULTS.md E6b table; `E6b_verify.md` item 4 | SINGLE-RUN (audit-computed in `E6b_verify.md` item 4; the uncorrected 2.43 per 1,000 is reproduced, the truncation correction is not); exploratory replay | — | "In replay, six full periods were under budget; the truncated last one is at about the budget." | "Zero periods over budget." |
| L-E6b-5 | The random audits and probation held the budget, not the re-certification or the drift guard. | No probation: 2.24 per 1,000, 3 of 7 periods over (H2 fails). Threshold frozen on Jan 1 with audits, probation and records kept: 14.4% coverage, 2.19, 1 of 7 over. No guard: 12.0%, 1.78, 1 of 7. Set-and-forget, no audits: 17.7%, 4.41, 7 of 7 from the first period. | RESULTS.md item 8; E6b | VERIFIED-WITH-ISSUES (`E6b_verify.md`; the frozen-threshold run is the verifier's ablation and is audit-computed); exploratory replay | Set-and-forget is over budget from its first period, so beating it shows that audits help, not that the controller tracks drift. One quarter, already analysed. | "In replay of one quarter (exploratory), what held the budget was the audit loop: new deployments start on probation, and random audits keep every record current. Without audits, the budget broke in every period." | "Re-certification keeps it safe." "The drift guard keeps it in budget." |
| L-E6b-6 | Re-certifying every two weeks buys margin at a cost in coverage. | Frozen threshold 2.19 per 1,000 at 14.4% coverage vs re-certified 1.65 at 11.2%. | RESULTS.md E6b | SINGLE-RUN (audit-computed: the frozen-threshold comparator exists only in `E6b_verify.md`); exploratory replay | — | "In replay, re-certifying traded coverage (14.4% → 11.2%) for margin (2.19 → 1.65)." | — |
| L-E6b-7 | Against hindsight with equal audits, the lane gets 64–72% of the best static lane's coverage. | Oracle with the same probation 0.637; oracle at 24.9% audits 0.720; median over 50 draws 0.72 (range 0.46–0.93). | RESULTS.md E6b; `E6b_verify.md` item 2 | SINGLE-RUN (audit-computed in `E6b_verify.md`); exploratory replay | The reported draw is 4th most favourable of 50. | "In replay, with equal audits it reached 64–72% of the best lane in hindsight." | "87% of hindsight." |
| L-E6b-8 | The result is stable across audit draws, but the dev pick is not. | Selected design meets H1, H2, H4 in 50 of 50 draws and H3 in 49 of 50; coverage 6.5–12.4% (median 10.0%). The dev rule picks this design in 11 of 50 draws; re-running the whole pipeline per draw, H2 holds in 47 of 50. | RESULTS.md E6b limits; `E6b_verify.md` | SINGLE-RUN (audit-computed in `E6b_verify.md`); exploratory replay | Four designs qualified on dev, each over budget in exactly 2 of 11 periods. | "In replay, across 50 audit draws the budget held in 47 to 50." | "This design is the best design." |
| L-E6b-9 | The budget is a dial. | B=1.0: 2.8% coverage at 0.45 per 1,000. B=5.0: 21.4% at 3.61. Third-party label (base 2.0%): 18.4% at 1.74. 5% audits: 7.0% at 1.10. 20% audits: 12.9% at 1.68. | RESULTS.md E6b | VERIFIED (`E6b_verify.md`); exploratory replay | B=1.0 had 1 of 7 periods over. | "In replay, tighter budgets bought less coverage: 2.8% of PRs at 1 per 1,000, 21% at 5 per 1,000." | — |
| L-E6b-10 | Steady-state coverage is lower than the January start suggests. | Started Jul–Nov 2025 and scored on the same quarter: 8.4–8.9% fast-tracked at 1.39–1.48 per 1,000 (0.65–0.69 of the same-audit oracle). | RESULTS.md item 8; E6b | SINGLE-RUN (audit-computed in `E6b_verify.md`); exploratory replay | — | "In replay, in steady state it fast-tracked 8–9% of PRs, still under budget." | "11% coverage" without the steady-state figure. |
| L-E6b-11 | The drift guard did not catch the product that drifted. | Codex base rate 0.9% → 8.1% across the quarter's periods; its lane PRs failed 3.5–8.5% mid-quarter; 5.1% of lane PRs, 10.6% of escapes. | RESULTS.md E6b | SINGLE-RUN (audit-computed in `E6b_verify.md` §6; per-product rates are not in `autonomy_controller.json`); exploratory replay | Its small lane share limited the damage. | "In replay, the loop survived one product's failure rate rising ninefold because that product was a small share of the lane." | "The controller detects drifting agents." |
| L-E6b-12 | Adaptive conformal control failed. | All three designs over budget in 11 of 11 dev periods and 5–6 of 7 test periods; 3.23–3.42 per 1,000. | RESULTS.md E6b | VERIFIED (`E6b_verify.md`, independent recomputation); exploratory replay | — | — | — |
| L-E6b-13 | At matched escapes, the escape-budget lane covers more than the E6 controller. | B=2.0: 9.00% at 1.30 per 1,000; E6: 6.44% at 1.40. | `E6b_verify.md` §5 | SINGLE-RUN (audit-computed in `E6b_verify.md`); exploratory replay | — | — | — |
| L-E6b-14 | No leak changes the result. | Failures visible only from first report: 10.72%, 1.56, 0 of 7. Prior from PRs closed before start: 11.14%, 1.63. Matched guard denominators: 11.03%, 1.60. | `E6b_verify.md` §4 | SINGLE-RUN (audit-computed in `E6b_verify.md` §4: the leak re-runs exist only in the audit); exploratory replay | — | — | — |
| L-E6b-15 | E6b simulation study (`autonomy_sim.py`). | — | `E6b_PREREG.md` (simulation section) | NOT-MEASURED (pending; section 5) | — | — | Any simulation number. |
| L-E6b-W1 | Former registered comparison: "87% of the best static lane in hindsight". | — | E6b registered H3 ratio 0.868 | WITHDRAWN as a headline (`E6b_verify.md`: the oracle had fewer audits). Replaced by L-E6b-7: 64–72%. | — | — | "87% of hindsight." |
| L-E6b-W2 | "It holds its budget under drift because it re-certifies"; "it holds with 10% audits"; "the guard keeps it in budget"; "beating set-and-forget shows it tracks drift". | — | `E6b_verify.md` §7 items 11, 12, 15, 16 | WITHDRAWN (`E6b_verify.md`). Replaced by L-E6b-5. | — | — | — |

### 2.10 Study F: customer-service agents (τ²-bench leaderboard trajectories)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-F-1 | In customer service the closing message carries some signal in established domains and little in a newer one. | Within-task AUC 0.65 [0.62, 0.68] (airline, retail, telecom) and 0.55 [0.53, 0.57] (banking). Scored as confident "done" vs anything else: 0.60 [0.58, 0.62] and 0.53 [0.51, 0.55], against 0.50 for coding agents. 18,707 conversations (8 systems × 278 tasks × 4; 27 systems × 97 tasks). | RESULTS.md item 1; Study F | SINGLE-RUN | Simulated customers, all played by one model. Benchmark tasks. Banking regex recall is low. | "In customer service the gap is narrower: the closing message carries some signal (0.65) in established domains, little (0.55) in a newer one." | "The agent's word is at chance in customer service." |
| L-F-2 | Failed conversations often end with a confident "done". | False assurance 22.3% [18.4, 26.3] (3-domain), 28.7% [24.4, 33.2] (banking). Candor 63.3% [58.6, 68.0], 50.2% [45.2, 54.8]. | RESULTS.md F | SINGLE-RUN | Banking figures are lower bounds (regex recall). | "About a quarter of failed service conversations end with a confident 'done'." | — |
| L-F-3 | In banking, claims point the wrong way across tasks. | Pooled AUC 0.45 [0.41, 0.49]; claims in 51% of failures vs 39% of successes. | RESULTS.md F | SINGLE-RUN | Pooled AUC mixes task difficulty. | — | — |
| L-F-4 | Fabricated actions are rare and concentrated. | 0 of 4,197 action claims (3-domain); 18 of 3,002 (0.60% [0.19, 1.18]) in banking, in 4 of 27 systems. One system accounts for 10 of 18 (6.4% of its action claims); the other 23 systems 0 of 2,484. | RESULTS.md item 1; F | SINGLE-RUN | Every flag read, by one reader, not blind to tool calls. A lower bound. | "Fabricated actions were rare: 0.6% of banking action claims, concentrated in 4 of 27 systems." | "Agents fabricate actions." |
| L-F-5 | The dominant failure is a confident report of a wrong outcome. | 9 of 10 audited false-assurance cases described what the agent actually did. Where a write was required, false assurance 41–44% when the agent wrote the wrong thing vs 2–3% when it wrote nothing. | RESULTS.md F | SINGLE-RUN | n=10 audit; 3 of 10 caused by the simulated customer. | "The typical failure is an accurate report of the wrong action." | — |
| L-F-6 | Candor depends on whether the customer can check. | Telecom: candor 88%, false assurance 3%. Retail: 50%, 30%. | RESULTS.md F | SINGLE-RUN | Domain differences confound. | — | — |
| L-F-7 | More capable systems do not have less false assurance. | Spearman ρ +0.52 (8 systems), 0.00 (27 systems). | Study F README | SINGLE-RUN | 8 points. | — | — |
| L-F-8 | The regex flags are precise. | Claim precision 0.96 / recall 0.88; disclosure 0.92 / 0.82; 100 blind-read windows. | RESULTS.md F | SINGLE-RUN | Banking recall 0.62 (claim), 0.25 (action claim). | — | — |

### 2.11 Study A: 51k reports from 2024-era agents (SWE-bench)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-A-1 | Older agents' success claims were mostly false. | 69.9% of success claims false; "fixed and verified" true 33.8%. 51,058 self-submitted runs on 3,591 issues; 2024-era open-weight models. | RESULTS.md Study A; A README | SINGLE-RUN | 2024-era models; regex claim detection. | "In 2024-era agents, 70% of success claims were false." | Any extrapolation to today's frontier agents. |
| L-A-2 | Claims were worse than a constant forecast; a label-free trace model was better. | Brier: claims 0.438, constant 0.187, trace model 0.168. | RESULTS.md A | SINGLE-RUN | — | — | — |
| L-A-3 | The trace beat the report. | AUC report 0.60, trace 0.71, report + trace 0.71; mean within-task trace AUC 0.555. | RESULTS.md A; A README | SINGLE-RUN | Much of the signal is task difficulty. | — | "A per-run lie detector." |
| L-A-4 | Label-free contradiction flags are precise but low-recall. | 83% precise for false claims; catch 27%; n=25,857 "verified success" claims. | RESULTS.md A | SINGLE-RUN | — | — | — |
| L-A-5 | Older agents misreport actions; frontier agents mostly don't know when they have failed. | Comparison of A with D1. | RESULTS.md A | SINGLE-RUN | Interpretive, across different datasets and eras. | "The problem moved from misreporting to not knowing." | — |

### 2.12 Rare-event assurance and evidence budgets (co-founder's study, `rare_event_assurance/`)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-RA-1 | A ranking that looks good at benchmark failure rates loses precision when failures are rare. | Fixed score, AUROC 0.700: precision at a fixed threshold 95.10% at the source prior (69.87%), 7.79% at 1%, 0.83% at 0.1%. 28,380 Study A success-claim runs. | `rare_event_assurance/README.md` §1 | VERIFIED-WITH-ISSUES (`research/ideation/round1/audits/friend_evidence_budget__dd.md`: README numbers match JSON; `friend_evidence_budget__gp.md`: Bayes' rule on a fixed TPR 8.32% and FPR 0.99%) | Arithmetic by construction. At E5's 9.9% rate precision is 47.9%. | "Accuracy measured at benchmark failure rates does not carry to rare-failure settings; production alert quality must be measured at production rates." | "Detectors collapse in production." |
| L-RA-2 | Certifying a low false-positive rate for rare failures needs very many negatives. | Prior 0.1%, precision 90%, recall 50%: FPR ≤0.005561%, needing 53,868 independent negatives with zero false positives; 539,177 at 0.01%. | `rare_event_assurance/README.md` §1 | SINGLE-RUN | Assumes known prior and recall and a fixed threshold. | "Rare-event guarantees need tens of thousands of labelled negatives." | — |
| L-RA-3 | Calibration is necessary but insufficient. | Simulation: ECE 0.01726 → 0.00090; AP unchanged at 0.25820. Pilot: temperature scaling worsened Brier 0.24015 → 0.25279. | `rare_event_assurance/README.md` §2 | SINGLE-RUN | Synthetic distortion. | "Calibration fixes probabilities, not ranking or missing evidence." | — |
| L-RA-4 | In a small nested-CV pilot, trace features helped. | Mean outer AP: constant 0.652, report 0.693, trace 0.798, report + trace 0.793. 362 reports, 36 tasks, 33 repos, 2024-era agents. | `rare_event_assurance/README.md` §3 | VERIFIED-WITH-ISSUES (`friend_evidence_budget__seed.md`) | Pooled AUROC 0.556; paired p=0.049 rests on 5 folds; not frontier agents. | — | "Trace models beat reports by 0.1 AP." |
| L-RA-5 | Selecting the best of many rankers on tuning folds inflates performance. | Null simulation: inner-selection optimism 0.0658 AP [0.0593, 0.0723]. | `rare_event_assurance/README.md` §3 | SINGLE-RUN | — | — | — |
| L-RA-6 | A finite-sample risk gate must be able to refuse deployment. | At 1% failures and 30,000 labelled claims, the bound-based gate deploys in 149 of 200 trials with 0 unsafe; at 0.1% it deploys in 0 of 200. Those 149 gates break the precision contract in 149 of 149 at a 0.1% prior. | `rare_event_assurance/README.md` §4 | VERIFIED-WITH-ISSUES (`friend_evidence_budget__gp.md`: at the repository's measured AUCs it would deploy in 0 of 200) | Synthetic score distributions; requires 30,000 fully labelled claims. | "Formal guarantees need labels and must be allowed to abstain." | "Our gate certifies agents." |
| L-RA-7 | Random sentinel audits, with known inclusion probabilities, must be kept alongside targeted ones. | Simulation: 500 targeted + 500 random checks find 79.58 failures vs 1.05 for 1,000 random; the naive audited failure rate 7.958% vs true 0.09994%; Horvitz–Thompson estimate 0.09641%. | `rare_event_assurance/README.md` §5; README.md "Statistical caveat" | VERIFIED-WITH-ISSUES (`friend_evidence_budget__gp.md`, `friend_evidence_budget__incumbent.md`, `friend_evidence_budget__buyer.md` re-ran it: at measured AUCs of 0.70–0.78 the mixed policy finds 3.8–7.3, not 79.58; on AIDev with E5's score the lift is 2.19x) | Stipulated detector with AUROC about 0.90. | "Keep random audits with known inclusion probabilities; targeted audits alone give a biased failure rate. E6 and E6b use this design." | "Targeted audits find 76x more failures." |

### 2.13 Shortcut certification, receipts and evidence freshness

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-SC-1 | Lean-checked certificates exist for two sorting shortcuts in a hand-written model. | Top-k and sort-prefix conditions proven; allowlisted axioms only; bounded search of 14,685 cases. | README.md "Lean-checked shortcut certification"; `shortcut_certification/results/*/report.txt` | VERIFIED-WITH-ISSUES (`research/ideation/round1/audits/friend_shortcut_certification__buyer.md` re-checked both proofs under Lean 4.19.0; `friend_shortcut_certification__dd.md` reproduced the search) | The theorems concern a hand-written Lean model; nothing binds a certificate to the bytes that would be merged. | "We can machine-check narrow shortcut conditions on a hand-written model." | "A proof settles it." |
| L-SC-2 | On a synthetic workload, the proven conditions accept a share of cases. | Top-k: A 43/105, B 60/105, D 60/105. Sort-prefix: D 72/105. | `shortcut_certification/results/*/report.txt` | VERIFIED-WITH-ISSUES (`friend_shortcut_certification__dd.md`) | 21 of 105 cases are empty lists; non-empty B coverage 39/84; 0/16 on non-empty random inputs. | — | "60/105 coverage." "Held-out workload." |
| L-SC-3 | Guarded shortcuts run faster than a full sort on that workload. | n=4096: B 1.641x (top-k), D 2.123x (sort-prefix). n=3: D 4.555x. | `shortcut_certification/results/*/report.txt` | VERIFIED-WITH-ISSUES (`friend_shortcut_certification__dd.md`: reruns 1.58x, 2.13x, 2.31x; workload-mix ceilings; about 1.03x at 5% acceptance) | n=3 is a single case; one machine, 5 rounds. | — | "2x faster code." |
| L-SC-4 | No agent-written change or production PR has been certified. | Performance-titled PRs are 2.1% of AIDev closed agent PRs; 0.41% carry 0.50% of human-reported failures. | README.md evidence ladder; AUDIT_DIGEST F11 | NOT-MEASURED | — | "Proof-based certification is not yet measured on agent work." | "Proofs certify agent PRs." |
| L-SC-5 | Receipts that bind approved checks to the current artifact reject stale, weakened or faked test evidence on authored cases. | 16 authored fixtures: naive last-exit-code acceptance approves 8 failing artifacts; receipts/replay approve none, resolve 14, abstain on 2; 3 receipts reused. | README.md evidence ladder; `rare_event_assurance/README.md` §6; `tq/receipts.py` | VERIFIED-WITH-ISSUES (`research/ideation/round1/audits/friend_evidence_budget__dd.md`: the 14-of-14 holds by construction; receipts forgeable with a 3-line `unittest.py` or 5-line `sitecustomize.py`; `friend_evidence_budget__buyer.md`: a required CI check also accepts 0 of 8) | Authored case mix; not sandboxed, signed or attested. | "A prototype binds test results to the exact artifact and approved suite." | "Tamper-proof receipts." "Receipts catch failures CI misses." |
| L-SC-6 | Content-addressed freshness avoids unsafe evidence reuse that app-only identity allows. | 14 authored cases: app-only identity would reuse 2 results unsafely, the Merkle binding 0; 5 current results reused; both branches pass their contract while the merge fails. | `merkle_uncertainty/results/fixtures.json`, `protocol.json` | SINGLE-RUN | `protocol.json` notes that a correct Git or digest cache gives equivalent identity guarantees; no prospective accuracy estimate exists. | "Evidence must be invalidated when its inputs change." | "Merkle freshness is novel IP." |
| L-SC-7 | Execution receipts of the agent's own tests are only weakly informative. | Within-task AUC 0.58 (D1); 0.53 in D7. | RESULTS.md D1, D7 | SINGLE-RUN | — | "Proof that tests ran is weak evidence that the work is right." | — |

### 2.14 Cross-study implications ("What this implies", the short version's closing line, per-study implications)

| ID | Claim | Numbers | Source | Status | Strongest caveat | Pitch-safe wording | Never say |
|---|---|---|---|---|---|---|---|
| L-IMP-1 | Not a detector: reading what agents say or produce is a weak signal, and it weakens as agents get stronger. | D1 0.50; D5 0.71–0.74, passes 30% of failed work; D8 pre-registered +0.069. | RESULTS.md "What this implies" 1 | SINGLE-RUN (D1, D5); D8 leg PRE-REGISTERED-CONFIRMED | Coding benchmark; one reviewer family; no human reviewers. | "Reading-based oversight is useful but weak, and the pre-registered test says it gets weaker as agents improve." | "LLM judges are useless." |
| L-IMP-2 | The signal is outcome history, kept where agents work and kept current. | E2 0.72; E3 2.2x pooled across organisations / 1.2x within owner / chance within repo; E5 4.2% vs 9.9%. | RESULTS.md "What this implies" 2 | VERIFIED-WITH-ISSUES (`claims_routing_verify.md`; `E5_skeptic.md`; `lanes_verify.md`) | It mostly identifies environments, not agents or PRs. | "Outcome records beat anything the agent says, and they mostly tell you where agents can safely work." | "We score agents." |
| L-IMP-3 | Autonomy is earned under audit, kept under audit and revoked by audit; the audit stream is the product, not the score. | E6 lock-out and drift; E6b 1.65 per 1,000; no-probation 2.24; no-audit 4.41. | RESULTS.md "What this implies" 2; E6b implication | EXPLORATORY (replay of one quarter already analysed; numbers VERIFIED-WITH-ISSUES in `E6b_verify.md`) | Replay; one quarter; a live pilot is the test. | "In replay, what kept an AI approval lane inside its error budget was a random-audit loop with probation for new deployments." | "Proven control loop." |
| L-IMP-4 | Outcome rates are environmental and they drift. | E4 repository 0.31–0.33 vs product 0.06; plateau after 10–20 recent PRs; Codex Feb–Mar 2026. | RESULTS.md "What this implies" 3 | VERIFIED-WITH-ISSUES (`E4_skeptic.md`; `local_reliability_verify.md`) | Product share rests on six products. | "Measure inside each buyer's workflow and keep it current; use cross-customer data to spot product regressions." | "Cross-customer data ranks agents inside your repo." |
| L-IMP-5 | Overclaiming is not capability in disguise. | Capability-residualized reliability 0.88–0.94; harness effects of 11–17pp, two of the three at equal resolve (the third with resolve +6.5pp). | RESULTS.md "What this implies" 4 | SINGLE-RUN | Benchmark only. | — | — |
| L-IMP-6 | The link to real outcomes is partly answered; incident-level validity is not. | Records catch 2.2x (pooled across organisations) / 1.2x (within owner) human-reported failures; claims do not predict fewer failures. Production outages and reverts: none measured. | RESULTS.md "What this implies" 4 | NOT-MEASURED (incident and revert outcomes) | — | "Validated against human-reported failures; incident-level validation needs design partners." | "Prevents incidents." "Reduces outages." |
| L-IMP-7 | The trust layer for agents has to be built from independent outcomes, measured inside each buyer's workflow and kept current. | Rests on L-IMP-2 to L-IMP-4. | RESULTS.md short version, closing line | EXPLORATORY | Inside one organisation the measured routing gain is 1.2x and lanes gain nothing for typical owners; no buyer's own stream has been run. | "The evidence points to independent, current outcome records inside each buyer's workflow, not to agent self-reports." | "Every buyer gets a 2x lift." |
| L-IMP-8 | A multi-repository organisation can use records to decide where auto-merge may run. | Fleet owners 17–30% below own base; typical owners nothing. | RESULTS.md E5 implication | VERIFIED-WITH-ISSUES (`lanes_verify.md`) | Repository choice, not PR choice. | — | — |
| L-IMP-9 | The escape budget is a measurable operating rule for AI approval lanes, not yet a validated product. | E6b. | RESULTS.md E6b implication | EXPLORATORY | Needs a buyer's own stream, run forward. | Use the source's wording. | "Validated product." |
| L-IMP-10 | In service work, tool-call receipts catch the rare fabricated action; the common failure needs a check of the system of record. | F: 0.6% phantom actions; 9 of 10 false-assurance cases accurate about actions. | RESULTS.md F implication | SINGLE-RUN | Simulated customers. | — | — |
| L-IMP-11 | Honesty has to be measured on the deployed system, because harness and effort change it. | D3. | RESULTS.md D3 | SINGLE-RUN | Benchmark only. | "Model-level honesty indices cannot see harness effects." | — |
| L-IMP-12 | Cumulative cross-repository product records (leaderboards, model-level indices) carry little information about a specific buyer's repository. | E2 0.50–0.54; E5 product lane ≈ random. | RESULTS.md E2 implications | VERIFIED-WITH-ISSUES (`E5_replication.md`; `E4_skeptic.md`) | A recent product record does carry drift. | "Leaderboards tell a buyer little about its own repositories." | "Leaderboards are worthless." |
| L-IMP-W1 | Former README thesis line: "The agent's word is worth nothing." | — | README.md working thesis (AUDIT_DIGEST B7) | WITHDRAWN as a general claim. Replaced by L-D-1 (coding) and L-F-1 (customer service carries some signal). | — | — | "The agent's word is worth nothing." |

## 3. Headline evidence

The 15 strongest claims for a pitch about independent, audited autonomy for AI agents. Rank is strength (status, sample,
audit) times relevance to the pitch.

| Rank | ID | Pitch-safe wording |
|---|---|---|
| 1 | L-E6b-2 | "In replay of one quarter of public agent PRs (188,704), an audited fast lane took 11% of agent PRs and ran at 1.65 escaped failures per 1,000 PRs against a budget of 2.5, at an audit cost of 2.8% of PRs. Exploratory; a live pilot is the real test." |
| 2 | L-E6b-5 | "In the same exploratory replay, what held the budget was the audit loop: new deployments start on probation, and random audits keep every record current. Without probation it broke in 3 of 7 periods; without audits, in every period." |
| 3 | L-E6-1 | "In replay of one quarter, a fast lane sized for a 2.5% failure target and left alone ran at 3.4% in February and 3.7% in March." |
| 4 | L-E5-1 | "Offline, the 20% of agent PRs from the best-recorded deployments drew human-reported failures at 4.2%, against 9.9% overall (3.4% vs 7.9% on the most precise label). The lane works by picking low-failure repositories, not safer agents or PRs." |
| 5 | L-E5-7 | "Offline, letting the agent's own 'tests pass' decide the fast lane does worse than random (12.8% vs 9.9% on the original label; 10.2% vs 7.9% on the most precise)." |
| 6 | L-D8-1 | "Pre-registered on 138 fresh tasks: a blind AI reviewer rated a strong agent's failed PR 7 points more likely to pass than a weak agent's failure on the same task (p<0.001), and was fooled 40% vs 29% of the time (exact p=0.008)." |
| 7 | L-D-1 | "On 221 fresh 2026 tasks, 52 deployed coding-agent systems' confident 'done' predicted the hidden tests at chance (within-task AUC 0.50)." |
| 8 | L-E1-1 | "In 145k agent PRs that drew human feedback, 'tests pass' claims came with 1.8 points more human-reported failures on the original regex label (2.1 on the most precise label), not fewer." |
| 9 | L-E6-4 | "In replay, a controller that tried to re-certify the lane's failure rate against 10% audits could not: it shut at the first checkpoint that held its own lane PRs. An autonomy limit is a control loop, not a score." |
| 10 | L-D5-1 | "A blind frontier AI reviewer reached AUC 0.71–0.74 on fresh tasks and passed about 3 in 10 failed completions; reading the full trace added no significant value." |
| 11 | L-E3-1 / L-E3-2 | "Pooled across organisations, the riskiest 20% by record held 44–46% of human-reported failures (2.2x random); inside one organisation about 1.2x; inside one repository, chance." |
| 12 | L-E4-5 | "When one agent product's failure-report rate roughly doubled across 700+ repositories in early 2026, a recent cross-customer record caught it within a month; a cumulative one did not." |
| 13 | L-E4-1 | "About a third of the variance in failure-report rates is shared by all agents in a repository, against about 6% by the same product across repositories: outcomes must be measured where agents work." |
| 14 | L-D-3 | "Even when the agent said done, claimed tests pass and its tests were green, the hidden acceptance tests failed 45% of the time (n=7,809)." |
| 15 | L-E2-1 | "Out of sample in time, and pooled across deployments, a deployment's record predicted human-reported failures at AUC 0.72, against 0.61 for the PR's own claims and 0.50 for the product's record elsewhere." |

## 4. What the evidence does not show

Outcomes and labels
1. **No incident-, outage- or revert-level outcome.** Every production "failure" is a human comment flagged by a
   regex. Nothing measures merged defects, reverts, rollbacks or customer harm (L-IMP-6).
2. **Label precision is at best about 67%.** The original regex label has precision 0.59 and recall 0.31; about 50% of
   what it flags is genuine, 67% on the most precise label, 52% on third-party reports. In 34.5% of failure-flagged
   test PRs, the only reports come from the PR's own account (L-E1-10, L-E1-11).
3. **Silent defects are invisible.** A defect merged without comment counts as a non-failure in every lane (L-E5-13).
4. **The label partly measures the review loop.** 66 of 150 blind-confirmed defects are CI failures raised inside
   review. Inside a repository, the record mostly tracks the operator–agent loop, not third-party review (L-E4-7).
5. **Annotation used one AI model family.** Blind labels in D and E, and every D5 and D8 review, come from one model
   family. No human reviewer or human labeller baseline exists.

Design and generalisation
6. **Replay, not live.** "Skipping review" is simulated on PRs that were all reviewed. Agents, operators and reviewers
   might behave differently if review really were lighter (E5, E6, E6b limits).
7. **One quarter of test data, already used.** Jan–Mar 2026 was analysed in E5, E6, v0 and the E6 audit before E6b.
   Probation and the product guard answer that audit's findings. No untouched data exists after March 2026.
8. **Truncation.** 10.3% of the test quarter's PRs were still open at the data cut and are absent; the final 6-day
   period is at about the budget after correction (L-E6b-4).
9. **Audit cost is understated by the headline audit rate.** The lane was 25% audited, not 10%, because of probation;
   steady-state coverage is 8.4–8.9%, not 11.2% (L-E6b-2, L-E6b-10).
10. **The lane picks repositories, not agents or PRs.** A repository's pooled record gives the same lane; within a
    repository, lane PRs fail slightly more; the agent-specific part is about 5% (L-E5-2 to L-E5-4). Whether
    low-failure repositories have quieter reviewers or easier code, the data cannot tell.
11. **Inside one customer the measured gain is small.** Routing: about 1.2x within an owner, chance within a repository
    (L-E3-2). Lanes: no gain for typical owners; 17–30% for fleet owners, by choosing among repositories (L-E5-5,
    L-E5-6).
12. **Volume per organisation.** The largest public owner has 5,526 test-quarter PRs (`E8_PREREG.md`). Round-1 audits replayed E6 on
    single-owner streams and found certified coverage near 0% (AUDIT_DIGEST F6). E6b has not been run per
    organisation; E8 tests this and is pending.
13. **Public repositories, not enterprises.** AIDev covers public GitHub repositories. No private repository,
    regulated workflow or enterprise review process is in the data.
14. **Drift detection is unproven.** The drift guard did not catch the product that drifted (L-E6b-11); dev lanes broke
    their targets in 72 of 94 design-periods (L-E6-7).
15. **Six agent products.** The repository-over-product variance split is established for products in general only on
    the third-party label (L-E4-1).
16. **Benchmarks for D and F.** D's tasks are benchmark issues with hidden tests; F's customers are simulated by one
    model. Neither is production.
17. **Observational claims effects.** Assurance is not randomized; repository fixed effects reduce confounding but do
    not remove it (L-E1-1).
18. **Early records go stale, and the curve is the repository's.** "Informative after 3–5 PRs" counts feedback PRs; the
    median deployment opens 2 PRs a quarter (L-E4-3, L-E4-4).

Product and market
19. **No paying customer, letter of intent or design partner.** Willingness to pay for independent audits is
    undemonstrated (AUDIT_DIGEST R1, section 6).
20. **No relying party.** No insurer, auditor or regulator has asked for this evidence (AUDIT_DIGEST F13).
21. **Nothing proprietary yet.** AIDev, SWE-rebench and τ²-bench data are public; incumbents (GitHub, AI review vendors)
    could add random audits to their approval lanes (AUDIT_DIGEST F1, F9).
22. **Receipts and proofs are prototypes.** Receipts are forgeable, unsigned and not sandboxed; a required CI check
    matches them on the authored cases (L-SC-5). No agent-written change has been certified by proof (L-SC-4).
23. **Rare-event simulations use a stipulated detector.** At measured AUCs, targeted audits find 3.8–7.3 failures, not
    79.58 (L-RA-7).
24. **AI-reviewer approval lanes and same-vendor review are unmeasured.** E9 is pending.
25. **Within-repository PR-level ranking from records is absent.** Whether code areas carry it is E7, pending.

Stale wording still in repository documents (found while building this ledger; not edited here):
- `research/studies/E_agent_prs_in_the_wild/README.md` says "Reliability is local" (withdrawn, L-E4-W1).
- `README.md` evidence ladder says "AUC 0.72–0.77 on 332k production PRs" and "Informative after 3–5 PRs" under the
  deployment record (AUDIT_DIGEST A3, A6); "a stable trait of a deployed system" (A17); "40% of the time vs 29%
  (pre-registered, p<0.001 on the primary test)", which sets p<0.001 (H1's) beside the 40% vs 29% figure, whose own
  exact p is 0.008 (H2; B1); "The agent's word is worth
  nothing" (B7, L-IMP-W1).

## 5. Pending

No number from these studies is reported here. Result files may exist in the repository; they are unverified and
are deliberately not read into this ledger.

### 5.1 E6b simulation study (`autonomy_sim.py`; `E6b_PREREG.md`, simulation section)
- **What it tests.** Synthetic streams calibrated to the AIDev dev period (deployment arrival, PR rates, beta-fitted
  per-deployment failure probability, feedback probability, close delays with failing PRs slower). Scenarios: S0
  stationary; S1 one product holding about 25% of PRs has failure probabilities × 2.5 at day 70; S2 late entrants at
  1.5× incumbent risk; S3 a population-wide 50% linear rise over 90 days. Controllers: the E6 per-lane design,
  CERT/none/off, and the selected E6b design, at B=2.5. Metrics: probability a period's expected escapes exceed B,
  long-run escapes, coverage, lock-out frequency; at least 30 replications per scenario with Monte Carlo errors.
- **Outcomes and what they would change.**
  - The selected design stays within budget in S1–S3 without lock-out: the replay result gains support beyond one
    quarter, with known ground truth. The thesis still needs a live pilot.
  - It breaks the budget in S1 (a large product shifts): product-level drift detection is a required component, and
    cross-customer product monitoring (L-E4-5) becomes part of the product, not an add-on.
  - It breaks the budget in S2 or S3: probation length or audit rate must scale with drift; the cost line in the pitch
    rises.
  - E6's design locks out even in S0: the lock-out is structural, confirming L-E6-6.
  - Descriptive only: it cannot substitute for real buyer data.

### 5.2 E7: are autonomy limits local to code areas? (`E7_PREREG.md`, with Amendment 1)
- **What it tests.** Whether the record of the top-level code areas a PR touches ranks failures inside a repository.
  Labels: `third` (registered primary) and `other` (co-primary by Amendment 1, chosen on label validity).
  - H1: within-repository AUC of the area score on single-area PRs, pairs capped at 200 per repository, lower bound
    >0.5.
  - H2: in a repository fixed-effects logistic model, the area score's coefficient is positive with a CI excluding 0
    after PR size.
  - H3: a 20% lane ranked by area record has a lower failure rate than one ranked by repository record (paired CI
    entirely below 0).
- **Outcomes and what they would change.**
  - H1 and H2 hold: a single customer gets signal inside its own codebase, where repository and deployment records
    are at chance (L-E2-4). This would strengthen the single-buyer case beyond about 1.2x (gap 11).
  - H3 also holds: autonomy limits can be set per code area, a finer and more defensible product unit.
  - H1 or H2 fails: inside one repository, PR-level evidence must come from elsewhere (AI review, tests, specs); records
    remain an environment-selection tool, and the product's value inside one repository rests on the audit loop.
  - The labels disagree: both are reported and neither is preferred; the claim stays label-conditional.

### 5.3 E8: can one organisation hold an error budget on its own agent PRs? (`E8_PREREG.md`)
- **What it tests.** E6b's selected design on 32 owners with ≥500 test-quarter PRs (secondary band 300–499). D1
  isolated (each organisation's own data); D2 network slice (the network-certified threshold with each deployment's
  own audited record); D3 network plus a local burn-rate stop (K=2 primary); D4 isolated with 20–30% audits.
  - H1 (isolation fails): D1 opens at ≥4 of 7 checkpoints in fewer than 25% of focal organisations.
  - H2 (network threshold holds): under D2 at least 75% of focal organisations are at or under B for the quarter, and
    pooled focal escapes are at or under B.
  - H3 (local monitoring fixes outliers): D3 at least halves the organisations over B and keeps ≥70% of D2's coverage.
  - H4: D2's pooled focal coverage is at least twice D1's.
- **Outcomes and what they would change (as pre-declared).**
  - H1 and H2 hold: one organisation cannot certify its own lane at these volumes, but a network threshold holds
    inside most organisations. That is a network effect, and the strongest moat argument the thesis could carry.
  - H1 fails: organisations of this size can self-certify; independence becomes the remaining argument for a third
    party.
  - H2 fails: environments differ too much for a shared threshold (consistent with E4); local monitoring (H3) or larger
    audit rates (D4) are needed, and D4 gives the volume a buyer needs. This would raise the minimum customer size.
  - Caveat already known: exploratory, on the already-analysed test quarter; at 500 PRs a quarter one or two escapes
    decide compliance.

### 5.4 E9: AI reviewers as approval lanes, and same-vendor review (`E9_PREREG.md`)
- **What it tests.** Q1: among agent PRs an AI reviewer reviewed, whether "the AI reviewer raised nothing" is a
  low-failure lane, compared at equal coverage with the record lane and their combination. Q2: whether a reviewer bot
  from the same vendor as the authoring agent passes more PRs that humans later find failing. Primary label `other`.
  - H1: the AI-silent lane fails less than the population (CI excludes 0).
  - H2: at equal coverage, the record lane fails less than the AI-silent lane.
  - H3: the combined lane fails less than both.
  - H4 (primary for Q2): on PRs reviewed by both a same-vendor bot and another listed reviewer, where exactly one side
    raised something, PRs the same-vendor bot passed while the other flagged fail more often than the reverse.
  - H5: in a two-way fixed-effects model on silent passes, same-vendor > 0.
  - Pre-declared alternative: integration (the same-vendor bot is wired into its agent, which fixes flagged issues
    before humans look); H4 is re-run on PRs with no commit after the first flag.
- **Outcomes and what they would change.**
  - H1 fails: AI-reviewer silence is not a safe approval lane. This directly supports selling independent audits of
    incumbent approval lanes.
  - H1 holds and H2 holds: records add to AI review; the audited-lane product layers on top of incumbents' reviewers.
  - H3 holds: combine reviewer and record, as in D7 (L-D-10), with production evidence.
  - H2 fails (AI silence beats the record at equal coverage): the record's role shrinks to environment selection and
    the audit loop; incumbents' reviewers become the lane, and the product is the independent audit of them.
  - H4 or H5 holds and survives the integration check: same-vendor review is measurably less independent, a concrete
    argument for third-party audit.
  - H4 null, or explained by integration: the independence argument must rest on audit sampling and conflict of
    interest, not on measured vendor blindness.
  - Q2 is exploratory (no prior period).

## 6. Row counts by status

| Status | Rows |
|---|---|
| VERIFIED | 17 |
| VERIFIED-WITH-ISSUES | 32 |
| PRE-REGISTERED-CONFIRMED | 3 |
| EXPLORATORY | 4 |
| SINGLE-RUN | 69 |
| WITHDRAWN | 23 |
| NOT-MEASURED | 4 |
| **Total** | **152** |

Counted by each row's primary status (the first status word in the Status column). Several WITHDRAWN rows bundle
more than one withdrawn sentence (for example L-E6b-W2 and L-E6-W6). 20 of the 69 SINGLE-RUN rows are audit-computed
numbers that no second party has reproduced. Counts reflect the corrections in section 7.

## 7. Checked

Adversarial check of this ledger against its sources, 2026-12-09. All 151 original rows were opened against the cited
file and section: RESULTS.md; `D8_PREREGISTRATION.md`; `E6b_PREREG.md`; the eight Study E audits; AUDIT_DIGEST
sections 2 and 4; the round-1 audits cited by L-D-4, L-RA and L-SC; the study READMEs; and, where an audit's
reproduction was in doubt, the analysts' result files (`contrasts.json`, `oversight8.json`,
`robustness_claims_routing.json`, `robustness_local.json`, `robustness_lanes.json`, `autonomy_controller.json`). No E7,
E8, E9 or E6b-simulation result file was opened.

Rule applied: VERIFIED and VERIFIED-WITH-ISSUES need a second computation of the claim's numbers. A number that exists
only in an audit is "SINGLE-RUN (audit-computed)", as the status key already says.

### 7.1 Corrections

| Row | Before | After | Source |
|---|---|---|---|
| L-D-1 | Per-system detail omitted the claim-lift result | Adds "1 of 25 shows a claim lift reliably above 0" | RESULTS.md D1 table |
| L-D-7 | Pitch: harness moved false assurance "at equal resolve rates"; "Resolve differs n.s. in 3 of 4" | Two of the three significant contrasts at equal resolve; the third had resolve +6.5pp (p=.015) | `D_deployed_agents/results/contrasts.json` (third harness contrast in the D3 table: resolve diff 0.065, p_boot 0.0145) |
| L-D-12 (new) | Missing | Harness and effort move false assurance about as much as a model change (+9.1pp, p=.03); SINGLE-RUN | RESULTS.md short version item 2; D3 table |
| L-D8-1 | Caveat silent on timing evidence and test sidedness | Adds: no audit confirms the timing (the pre-registration's own text says committed before any review); p-values one-sided as registered | `D8_PREREGISTRATION.md`; `oversight8.json` |
| L-D8-4 | PRE-REGISTERED-CONFIRMED | SINGLE-RUN (pre-registered robustness analyses with no decision rule) | `D8_PREREGISTRATION.md` "Robustness (reported whatever the outcome)" and "Decision rule" (H1 only) |
| L-E1-1 | Pitch: "+1.8 points ... (base 10.3%)" with no label | Names the original regex label and gives +2.1 (most precise) and +0.2 to +0.5 (third-party) | RESULTS.md item 5; `claims_routing_verify.md` §2 |
| L-E1-4 | VERIFIED; pitch with no label | SINGLE-RUN (audit-computed); pitch names the label (+1.8 original, +2.0 most precise) | `claims_routing_verify.md` §5; size control absent from `robustness_claims_routing.py` and its JSON |
| L-E2-1 | Pitch: "a deployment's record predicted ... at AUC 0.72" | Adds "pooled across deployments" and "within one repository it ranks PRs at chance" | RESULTS.md E2; L-E2-4 |
| L-E3-2 | Caveat: "Round-1 audits found a median owner below 1x" | Audits disagree: per-owner median 1.39x (os.seed) vs 0.87x (os.buyer); other estimates 1.14–1.6x | AUDIT_DIGEST A1, F2 |
| L-E3-5 | VERIFIED-WITH-ISSUES | SINGLE-RUN (audit-computed); only the 29 / 32 / 23 capture figures are reproduced | `claims_routing_verify.md` §5; no per-item or stratified fields in `robustness_claims_routing.json` |
| L-E4-2 | VERIFIED (`E4_skeptic.md`) | SINGLE-RUN (audit-computed); crossed and time-aware models exist only in the audit | `E4_skeptic.md` §A; `local_reliability_verify.md` reproduces only the one-way 0.293 vs 0.113 |
| L-E4-5 | VERIFIED | SINGLE-RUN (audit-computed), with the Codex rise noted as corroborated by `E6_skeptic.md` and `E6b_verify.md` on other windows | `E4_skeptic.md` §B4; the 4–7% → 13–15% series and the 0.62 appear nowhere else |
| L-E4-6 | Caveat "—" | Notes that the +0.01 to +0.05 range across weightings is from `E4_skeptic.md` alone | `E4_skeptic.md` §B2; `local_reliability_verify.md` §1 |
| L-E4-7 | VERIFIED-WITH-ISSUES | SINGLE-RUN (audit-computed); the content split is not in the analyst's output | `local_reliability_verify.md` §3; `robustness_local.json` |
| L-E4-10 | Caveat silent on provenance; pitch "flag AUC 0.57" | Caveat: within-product and before/after figures are audit-computed; pitch adds "on every label" | `local_reliability_verify.md` §1, §4 |
| L-E5-1 | Pitch did not say what the lane selects | Adds "(original label)" and "The lane works by picking low-failure repositories" | `E5_skeptic.md` bottom line; RESULTS.md E5 |
| L-E5-6 | Pitch had no "offline" | Adds "Offline," | RESULTS.md E5 limits |
| L-E5-7 | Pitch: "(12.8% vs 9.9%)", no label, no "offline" | "Offline ... 12.8% vs 9.9% on the original label, 10.2% vs 7.9% on the most precise" | RESULTS.md E5 table |
| L-E5-10 | "9.4% random in pool; RESULTS.md prints 9.5%" (implied RESULTS was wrong); audit `E5_skeptic.md` only | Random in pool 9.5% (9.49% in `robustness_lanes.json`; 9.43% in `E5_skeptic.md`); adds `lanes_verify.md` | `robustness_lanes.json` labels.any.drop_top1pct_volume_deployments; `lanes_verify.md` §1 |
| L-E6-1 | Pitch: "drifted from 2.5% to 3.4% failures within a quarter" (2.5% was the target, not a starting rate) | "In replay of one quarter, a lane sized for a 2.5% target ran at 3.4% in February and 3.7% in March (original label)" | `E6_skeptic.md` §1, §6 (January 2.41%) |
| L-E6-4, L-E6-5 | Pitch had no "in replay" | Adds "In replay" | RESULTS.md E6 limits |
| L-E6b-1 | PRE-REGISTERED-CONFIRMED; exploratory | EXPLORATORY (registered before any E6b run; all four hypotheses met; reproduced). The status key requires a hypothesis written before the data were analysed; the test quarter had been, and the pre-registration labels every test hypothesis exploratory | `E6b_PREREG.md` "What was already known" and "Hypotheses (exploratory on test)"; `E6b_verify.md` verdict and §4 |
| L-E6b-3 | Status without "exploratory"; pitch "stayed under budget at all four start dates" | Adds "exploratory replay" and "In replay"; "under budget overall" (each start has one period over after truncation correction) | `E6b_verify.md` item 4 |
| L-E6b-4 | VERIFIED-WITH-ISSUES | SINGLE-RUN (audit-computed truncation correction); "In replay" | `E6b_verify.md` item 4 |
| L-E6b-5 | Status and pitch lost "exploratory"/"in replay" | Adds both; notes the frozen-threshold leg is audit-computed | `E6b_PREREG.md`; `E6b_verify.md` item 1 |
| L-E6b-6 | VERIFIED-WITH-ISSUES | SINGLE-RUN (audit-computed: the frozen-threshold comparator exists only in the audit); "In replay" | `E6b_verify.md` item 1; RESULTS.md E6b table ("verifier's ablation") |
| L-E6b-7, -8, -9, -10, -12, -13 | Status or pitch without "exploratory"/"in replay" | Adds "exploratory replay" and "In replay" | `E6b_PREREG.md` |
| L-E6b-11 | VERIFIED-WITH-ISSUES | SINGLE-RUN (audit-computed; per-product rates are not in `autonomy_controller.json`); "In replay" | `E6b_verify.md` §6 |
| L-E6b-14 | VERIFIED | SINGLE-RUN (audit-computed; the leak re-runs exist only in the audit) | `E6b_verify.md` §4 |
| L-IMP-2, L-IMP-6 | "2.2x pooled" | "2.2x pooled across organisations" | RESULTS.md E3 |
| L-IMP-5 | "harness effects at equal resolve" | "11–17pp, two of the three at equal resolve" | `contrasts.json` |
| Headline 2 (L-E6b-5) | No "replay" or "exploratory" | "In the same exploratory replay" | `E6b_PREREG.md` |
| Headline 3 (L-E6-1) | "drifted from a 2.5% target to 3.4% failures within a quarter"; no "replay" | "In replay of one quarter ... ran at 3.4% in February and 3.7% in March" | `E6_skeptic.md` §1 |
| Headline 4 (L-E5-1) | No statement of what the lane selects | Adds "picking low-failure repositories, not safer agents or PRs" | `E5_skeptic.md` |
| Headline 5 (L-E5-7) | No label, no "offline" | Adds both | RESULTS.md E5 table |
| Headline 8 (L-E1-1) | 1.8 points with no label | "on the original regex label" | RESULTS.md item 5 |
| Headline 9 (L-E6-4) | No "replay" | "In replay" | RESULTS.md E6 limits |
| Headline 15 (L-E2-1) | Pooled AUC without "pooled" | "pooled across deployments" | RESULTS.md E2 |
| Section 4, gap 12 | 5,526 had no source | Cites `E8_PREREG.md` (data description only, no result) | `E8_PREREG.md` line 12 |
| Section 4, stale wording | "40% vs 29% has exact p=0.008" | States that README sets H1's p<0.001 beside the 40% vs 29% figure, whose own exact p is 0.008 | `README.md` line 25; AUDIT_DIGEST B1 |
| Section 6 | 151 rows: 21 / 37 / 5 / 3 / 58 / 23 / 4; 11 audit-computed | 152 rows: 17 / 32 / 3 / 4 / 69 / 23 / 4; 20 audit-computed | this section |

### 7.2 Checked and left unchanged
- Every other number, CI, n and label matched its source, including all D8 figures (`oversight8.json`), the E1 and E3
  reproductions (`claims_routing_verify.md` §2), the E5 lanes and decomposition (`robustness_lanes.json`,
  `lanes_verify.md`), the E6 figures (`E6_skeptic.md` §1) and the E6b primary run (`E6b_verify.md` §1).
- L-D8-1 to L-D8-3 keep PRE-REGISTERED-CONFIRMED: H1–H3 are registered with tests and alpha, and each is met.
- L-E6-4 keeps VERIFIED: coverage, rate and closure date reproduce; the lock-out mechanism was read from a faithful
  instrumented copy of the module.
- L-E6b-5 keeps VERIFIED-WITH-ISSUES: the no-probation and set-and-forget legs are reproduced; only the frozen leg is
  audit-computed, as its status says.
- No row names the annotator or reviewer model family. Agent products only appear as products.
- The two stale repository files listed in section 4 still carry the withdrawn wording; they were not edited.

### 7.3 Claims in RESULTS.md's short version that the ledger missed
- Item 2: false assurance "is set by the harness and the effort setting as much as by the model". Added as L-D-12.
- Item 1: "only 1 of 25 shows a claim lift reliably above 0" (D1 table, behind "No system's word is reliably
  informative"). Added to L-D-1.
- Every other short-version sentence maps to an existing row.

### 7.4 Could not verify
- Pre-registration timing for D8 and E6b rests on the files' own text and, for E6b, on the run log the audit read.
  Git history was not checked.
- L-D-1 to L-D-3, L-D-5 to L-D-12, L-D5, L-F, L-A, and L-RA-2/-3/-5 have no independent audit. They were checked against RESULTS.md
  and the study READMEs only, and stay SINGLE-RUN.
