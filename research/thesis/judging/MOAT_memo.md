# Moat and frontier memo: judging T1–T5

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of any real person, investor, buyer or company.*

*Written 2026-12-10 from the seat of a technical investor and former research scientist. Inputs: the five candidate
files in `research/thesis/candidates/`, `research/RESULTS.md`, `research/thesis/EVIDENCE_LEDGER.md` (as of
2026-12-10, with E8–E10 rows), the E6b, E8, E9 and E10 audits and their may-claim lists, `AUDIT_DIGEST.md` (R1–R15,
F1–F26), landscape notes 00, 06, 12, 14, 15, 16 and 17, `ECONOMICS.md` and `BRAND_CANDIDATES.md`. All replay results
are exploratory. "Failure" means a human reported one in review; no post-merge defect has been measured (ledger §4
item 1). Economic figures are `ECONOMICS.md` assumptions unless sourced.*

## 1. Verdict in five lines

1. **Winner: T1 (certified autonomy), with T2's independence and gate-integrity features grafted on.** It has the
   best evidence (E10), a buyer with an engineering budget, and a shadow-mode first step. Score 5.2 of 10.
2. **None of the five has a technical moat.** The statistics are acceptance sampling from the 1940s and SRE error
   budgets. GitHub or Dash0 could ship a random holdout within a quarter (note 15 §7).
3. **No network effect is shown.** Inside one organisation, network records add nothing (L-E8-5, L-E10-7). The only
   candidate is cross-customer drift detection, which rests on one episode (L-E4-5, SINGLE-RUN).
4. **The one genuinely novel research result is D8** (L-D8-1, PRE-REGISTERED-CONFIRMED). It is a narrative asset and a
   reason to buy randomized ground truth, not a moat.
5. **Fundable only as a small seed bet on kill tests**, not on current numbers. At a strict budget the median
   organisation's lane is 3.5% of its PRs (L-E10-2), and the business is a niche in the central case (`ECONOMICS.md`
   §8).

## 2. Scores

Weights: fundability 20%, wedge 15%, frontier 15%, moat 15%, evidence 10%, copy_safety 10%, market 10%, founder_fit
5%. Total is the weighted mean on a 10-point scale. Fundability carries most weight because the founders' problem is
a VC meeting. Moat and frontier carry as much as wedge because the VCs' objection is saturation. Founder fit carries
little because all five use the same $0 public-data skills.

| Thesis | Fund. | Wedge | Frontier | Moat | Evidence | Copy safety | Market | Founder fit | **Total** | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 Certified autonomy | 5 | 7 | 6 | 3 | 7 | 3 | 4 | 8 | **5.2** | Lead, with T2 grafts. Fund only after kill tests 1–3 in §9 |
| T2 Auditor of approvers | 4 | 6 | 6 | 4 | 6 | 5 | 3 | 6 | **4.9** | Graft as the paid independent tier of T1; no standalone buyer yet |
| T5 Randomized config trials | 4 | 6 | 5 | 3 | 4 | 3 | 5 | 6 | **4.4** | Second product on T1's randomizer; run the $0 power study first |
| T4 Regression radar | 3 | 4 | 5 | 4 | 3 | 3 | 2 | 7 | **3.7** | Fold in as a tighten-only drift input; wait for E12 |
| T3 Verified failure data | 2 | 4 | 5 | 2 | 4 | 2 | 2 | 6 | **3.2** | Do not pitch. Keep D8-style studies as research marketing |

Why the numbers differ:
- **T1** scores highest on evidence: E10 opened a lane in all 32 large organisations and held the budget in expectation
  in 30 (L-E10-2, L-E10-4). Moat and copy safety are 3 because the rule is a page and the builder says so.
- **T2** has slightly better copy safety: an approver cannot credibly audit itself. But the buyer has no mandate and a
  $24–49k budget (`ECONOMICS.md` §8 item 5; note 14 §8). Deep audits have zero gross margin at the central $210 cost.
- **T5** has the largest budget line (agent spend), but no evidence that configurations differ enough to detect at a
  buyer's volume. Product explains about 6% of variance (L-E4-1).
- **T4** has the only real network-effect story, built on one episode that may be a change in who uses the product
  (`E4_skeptic.md`). Its own arithmetic puts avoided loss at about $7K a year.
- **T3** fails on supply and ownership (note 16 §5–6). Its builder already calls it a side line.

## 3. Is there a frontier asset? Novelty against the literature

### 3.1 The lane designs are classical statistics. Say so.

| Our component | Classical source | What is actually new |
|---|---|---|
| Error budget in escapes per 1,000 PRs (E6b, E10) | Average outgoing quality and its limit (AOQL), Dodge's continuous sampling plan CSP-1 (1943), MIL-STD-1235; SRE error budgets (Google, 2016) | The unit (agent PRs) and the setting (AI approvals that count toward required reviews since 28 Oct 2026, note 15) |
| Probation: a deployment's first 20 PRs always reviewed | CSP-1's clearance number: 100% inspection until i conforming units | Nothing |
| Random lane, audits of 10% of lane PRs, revoke on drift | CSP-1 sampling fraction f and reversion to full inspection; skip-lot plans (Dodge 1955) | Nothing in method |
| Lane sized from the control group's upper bound | Clopper–Pearson (1934); canary analysis against a baseline; holdout groups in experimentation platforms | Using the still-reviewed PRs as the control group of a randomized rollout is neat, but it is a canary turned around |
| Horvitz–Thompson escape estimates | Horvitz–Thompson (1952) | Nothing |
| "Faster drift detector" (T1 §12) | CUSUM (Page 1954), EWMA | Nothing yet; untested here |
| Random human labels to validate AI approvals (T2) | Auditors' attribute sampling; prediction-powered inference (2023); Dorner, Nastl and Hardt on the limits of judge debiasing (note 17 §4.1) | Applied to AI approvers in production |
| "1,460 failure-free PRs to certify 2.5 per 1,000" (E8) | The rule of three for zero-event bounds | Nothing; it is arithmetic (L-E8-2 calls it that) |

### 3.2 What is new

1. **D8** (L-D8-1, L-D8-2, L-D8-3). Same task, natural failures, capability tiers set from other tasks, hidden maintainer
   tests, pre-registered. Note 17 §4.4 found no prior study with this design. It agrees in direction with Wen et al.
   (human evaluators, after RLHF) and Engels et al. (synthetic backdoor games). Say "we found no prior test", not
   "first". Limits: one reviewer model family, reading-only, benchmark tasks; the fooled gap loses significance without
   that family's systems (L-D8-2).
2. **Negative results on the "smart" lanes inside one buyer.** Risk-selected lanes under E6b's exact certifier did not
   open inside one organisation (L-E8-2). The network lane did no better than a random lane of the same size
   (L-E8-5). AI-reviewer silence before humans engage was worth 0.49pp, matched by a smallest-PRs lane (L-E9-3, L-E9-4).
   These are useful and publishable. But they point to the simplest classical design, which is the opposite of a moat.
3. **Independent re-implementation of E6b, E8 and E10.** E10 reproduced 28,743 of 28,743 values (`E10_verify.md`
   may-claim 1). This is a quality signal for diligence, not an asset.

### 3.3 Does the classical lineage matter?

- **For the pitch, it helps.** Auditors already sample attributes (note 14 §4.1). "A 1943 quality-control standard,
  applied to AI approvals, re-implemented independently" is easy for a CISO and an auditor to accept.
- **For the moat, it is fatal.** Anything a quality engineer can write from a 1943 standard, Dash0 can ship in weeks
  (note 15 §7). The frontier claim must rest on D8, on the empirical map of what fails (E6, E8, E9), and on position.
  It cannot rest on method.

## 4. Could an incumbent replicate it within a quarter?

| Thesis | GitHub | Dash0 | CodeRabbit | Anthropic | OpenAI | What they cannot copy |
|---|---|---|---|---|---|---|
| T1 controller | Yes. A holdout setting, free in Copilot seats | Yes, in weeks: dry run and replay already ship (note 15 §7) | Yes, one quarter | Already samples its own approvals in-house, risk-weighted, not random (note 14 §3) | Yes for Codex | A credible grade of their own approvals; cross-vendor coverage |
| T2 auditor | Holdout yes; independence no | Same | Same | Same | Same | Independence and expert deep verification; auditor acceptance, if it ever comes |
| T3 escape set | — | — | Builds in-house sets | Mines its own logs | Evaluates on Codex logs (note 16) | Nothing material. AuraOne and Martian are weeks away (T3 §7) |
| T4 radar | Has every agent's PRs; weeks | No cross-customer data | No | No | No | Neutrality toward its own agent; Jellyfish (121M PRs) is the bigger data threat |
| T5 trials | Agent HQ dispatches to several agents; one quarter | — | — | — | Owns Statsig | Neutrality across vendors |

Free web searches on 2026-12-10 found no Dash0, Copilot or CodeRabbit page that publishes a holdout or a post-merge
escape rate. Dash0's GA changelog shows dry run and "agreement with humans"
([dash0.com changelog](https://www.dash0.com/changelog/automerge-is-generally-available)). GitHub's code-review
material reports usage, not escapes ([GitHub blog](https://github.blog/news-insights/product-news/60-million-copilot-code-reviews-and-counting/)).
CodeRabbit's dashboard metrics do not mention escaped defects
([docs](https://docs.coderabbit.ai/guides/dashboard-metrics)). No source reported a randomized dispatch trial across
coding agents. Absence on public pages is not proof (note 13).

**Reading.** Every thesis is copyable in a quarter on technique. Only independence survives, and independence has no
paying relying party yet (ledger §4 item 20; AUDIT_DIGEST F13). E9 found no evidence that a vendor's reviewer goes easy
on its own agent, and cannot see gaps under about 10 points (L-E9-7). So independence is a design argument, not a
measured bias.

## 5. Is there a network effect?

| Candidate | Evidence | Verdict |
|---|---|---|
| Pooled records make each customer's lane safer or bigger | Network lane no better than random inside an organisation (L-E8-5). Network-records-first lane covered 5.06% against 6.35% for the plain random lane (L-E10-7). | **No.** Shown absent. |
| Pooled certification lets small customers certify | The network lane held the pooled budget but only 2 of 13 organisations where it was material (L-E8-4). Nothing may be claimed for organisations under about 800 PRs a quarter (`E10_verify.md` may-not 8). | **No.** |
| Cross-customer drift alarms | One product's failure-report rate roughly doubled across 700+ repositories; a 30-day cross-customer record caught it (L-E4-5, SINGLE-RUN, audit-computed). E10's two misses were organisation-specific (L-E10-6). E12 is running. | **Unproven.** One episode; user mix not ruled out. |
| Cross-vendor approver ratings from pooled holdouts | Not built. Outcome rates are mostly environmental: repository about a third of variance, product about 6% (L-E4-1); records elsewhere predict at chance (L-E2-2). | **Unproven**, and the evidence leans against transfer. |
| Accumulated randomized labels per customer | Lane PRs fail at 0.98–0.99 times the control rate, so randomized labels are unbiased (L-E10-5). They cannot be backfilled. | **A data asset per customer, not a network effect.** It raises switching costs. |

Pitch it this way: "Randomized labels on live AI approvals accrue only with customers and cannot be backfilled." Do
not say "network effect" (ledger never-say for L-E8-1 and L-E10-7).

## 6. Thesis-by-thesis judgment

### T1: Certified autonomy (Mainprise)
- **Frontier:** real but thin. A randomized, budgeted lane beside any approver. No vendor runs one (note 15 §5).
- **Strength:** the evidence chain is the best in the repository. Set-and-forget drifts (L-E6-1). Per-lane
  re-certification locks out (L-E6-4). Audits and probation held a pooled budget (L-E6b-2, L-E6b-5). The random lane
  opened in all 32 organisations at 1.70 escapes per 1,000 (L-E10-2), within budget in expectation in 30 of 32
  (L-E10-4).
- **Weakness:** coverage is about budget divided by failure rate. Median 3.5% at 0.25%; 12.0% at 0.5%; 19.0% at 1%
  (L-E10-8). Organisations failing at 15–16% get 1–3%.
- **A problem the builder missed.** Jellyfish's "leading companies" already let AI be the only reviewer on 12.8% of
  merged PRs (note 15 §6). At a 0.25% budget, T1 would often tell them to shrink their lane. The product sells
  restraint into a market where every vendor sells more automation. The answer is to sell the budget as the buyer's
  choice and show the escape count at each setting.
- **A second problem the builder missed:** escape cost. `ECONOMICS.md` §4.3 finds net value is positive only if an
  escaped defect costs the customer under about $1,100 (about $740 at the full 2.5 budget). T1 §10 reports the savings
  without that term.

### T2: Auditor of approvers (Assize)
- **Frontier:** the same holdout, plus deep verification and a cross-vendor rating. The rating is the one asset an
  approver vendor cannot produce credibly about itself.
- **Fatal for now:** no one demands it. No framework mandates independent re-verification (note 14 §8). A 5% random
  re-review is "a sprint" (note 14 §8). The budget is compliance's $24–49k. At $210 a deep audit and a $60K price, the
  central case loses money (`ECONOMICS.md` §8 item 5).
- **Best parts to keep:** the approval ledger and gate-integrity check (at one fintech, 71 of 263 gated merges, 27%,
  rested on an agent's approval cast through a human's account; note 15 §6). The COSO-mapped monitoring-control memo
  (note 14 §9). Deep verification of the audit sample as an upsell.

### T3: Verified failure data (Merent)
- The builder's own verdict holds: $1–2M a year at best, and 350 tasks would need about 56,000 deep audits (T3 §10).
- Selling customers' failures to the labs whose agents you grade destroys independence (note 16 §10).
- The public "escape set" is not what it says. Its failures are review comments from PRs that predate AI approvals;
  silence there is not approval (`E9_verify.md` may-not 1).

### T4: Regression radar (Probata)
- The only thesis with a mechanism a single customer cannot compute: one organisation's largest window held 4,090 PRs
  (L-E8-2), too few to see a product doubling quickly.
- Evidence is one episode (L-E4-5), possibly user mix (`E4_skeptic.md` §B4). Products explain about 6% of variance
  (L-E4-1). E10's misses were organisation-specific (L-E10-6).
- Keep it as a tighten-only input to T1, gated on E12 and on T4's own within-repository Codex test.

### T5: Randomized configuration trials (Probata)
- The cleverest commercial idea: same randomizer, larger budget (agent spend), and D8 attacks the AI-graded-replay
  method of the closest competitor (Faros).
- Evidence that configurations differ in production at detectable size is absent. Its own arithmetic needs
  1,250–2,200 dispatched agent PRs a month. LaunchDarkly, Statsig (OpenAI) and Eppo (Datadog) own experimentation.
  GitHub Agent HQ owns dispatch.
- Run its $0 AIDev power study. If within-repository product differences of 4+ points are common, it becomes T1's
  second product.

## 7. The recommended thesis (T1 with grafts)

**One sentence.** Engineering leaders who let AI approve agent PRs buy an independent controller that runs a random
holdout of those approvals, sizes the skip-review lane from their own still-reviewed PRs to a budget they choose, and
hands the evidence to their auditor.

**What VCs' portfolios are not doing.** Dash0 (Balderton), CodeRabbit (Atomico, Smash), Qodo (Qumra) and Greptile
(Menlo) sell the approval. Braintrust, Judgment Labs, Raindrop and LangChain grade by reading, which D8 shows weakens as
agents improve (L-D8-1). [Superseded: D8 used one reviewer model family on benchmark tasks and tested no vendor's product; D9's system-level check
could not test it (RESULTS.md D9).] Arena rates models on its own traffic. AIUC certifies
vendors quarterly without production
telemetry. None runs a randomized control on live AI approvals or states a per-organisation escape rate (note 15 §5;
note 12).

**Why now.** Copilot approvals count toward required reviews since 28 Oct 2026. Dash0 AutoMerge GA and Qodo Auto
Approval on 18 Nov, Claude Approvals beta on 23 Nov (note 15). GitHub's outcome metrics stop at merge (17 Nov). The
AICPA's SOC 2 exposure draft adds AI points of focus; comments close 15 Jan 2027 (note 14).

**What makes it more than a feature (F1):** cross-vendor, independent of the approver, metadata-only inside the
perimeter (R7), advisory first (R15), flat pricing (R9). That is a position, and it will be tested by kill test 3.

## 8. Best grafts

1. **From T2: the approval ledger.** Record every AI approval and the account that cast it. Day-1 value with no
   statistics: it found 27% of gated merges at one fintech resting on an agent's approval through a human account
   (note 15 §6).
2. **From T2: deep verification of the audit sample** (sandbox run, readers from other vendors, an expert on
   disputes) as the paid independent tier, priced above the $210 central audit cost (`ECONOMICS.md` §4).
3. **From T2: the COSO monitoring-control narrative,** delivered into Vanta or Drata, with a CPA partner (Schellman or
   A-LIGN) giving any opinion (note 14 §9).
4. **From T2 and T4: per-approver escape rates inside random holdouts across customers,** reported only once two or
   more customers run the same approver. This is the long-run data asset.
5. **From T4: a cross-customer drift signal that can only tighten a lane,** never widen it, plus a free weekly public
   bulletin on public PRs for distribution. Ship only if E12 and the within-repository Codex test pass.
6. **From T5: randomized dispatch for configuration trials** (agent, model, effort) on the same randomizer, sold from
   the agent-spend budget as cost non-inferiority.
7. **From T3: a recurring D8-design study** on fresh tasks with more than one reviewer family and execution-capable
   reviewers, published as research. No training-data sales.
8. **From T1 itself: CUSUM on the control group** to address E10's sudden-drift misses (L-E10-6), tuned on dev only.

## 9. Killer objections an investment committee will raise

1. **"It's a page of 1940s statistics. Dash0 ships a holdout in weeks and GitHub gives it away."** True on technique
   (§3, §4). The answer is independence and cross-vendor coverage, which no relying party has yet asked for.
2. **"Your network adds nothing."** L-E8-5 and L-E10-7 show it. Drift detection is one episode (L-E4-5).
3. **"Coverage is 3.5% at the median organisation."** (L-E10-2.) Bigger lanes need a looser budget in writing (12.0% at
   0.5%, 19.0% at 1%; L-E10-8). Leaders already at 12.8% AI-only review would be told to shrink.
4. **"Every escape is a defect you shipped."** At E10's rate, a customer with 10,000 agent PRs a quarter ships about 17
   human-reportable failures a quarter. Value is positive only if each costs under about $1,100 (`ECONOMICS.md` §4.3,
   assumption). No source prices that.
5. **"Your label is a regex on review comments."** About 67% genuine on the best label; no revert, incident or
   post-merge outcome (ledger §4 items 1–2). Live, nobody reviews lane PRs, so failures are seen only through audits
   and post-merge signals.
6. **"It is replay on a reused quarter, in public repositories."** Nothing in E6b, E8 or E10 is confirmatory (ledger §4
   item 7). Agents and operators may behave differently once review is skipped (item 6). No private repository is in
   the data (item 13).
7. **"Drift beat you twice."** The 7-day guard stayed at 1.0 while one organisation went from 0.2% to 10.9% failures
   (L-E10-6).
8. **"Who must buy this?"** No framework mandates it (note 14 §8). Compliance budgets are $24–49k. Auditors test that an
   approval exists, not that it was right (note 14 §4).
9. **"Too few customers."** A $25k fee pays back only above about 3,600 agent PRs a quarter at 6% coverage, 7,200 at 3%
   (`ECONOMICS.md` §8). The median company's AI-only lane is 0.9% of merged PRs (note 15 §6).
10. **"Stratification will not save you."** `ECONOMICS.md` reports that a first E11 run, not yet independently checked
    or in RESULTS.md, found no coverage gain. We cite none of its numbers. Plan as if it fails.
11. **"No $1B path"** (F16). $100M ARR needs about 1,000 customers at $100K; the central 2029 case has 2,500 top-tier
    organisations running lanes (`ECONOMICS.md` §8 item 8).
12. **"No customers, no money, no design partners"** (ledger §4 item 19).

## 10. Evidence violations found

| # | Where | Problem | Fix |
|---|---|---|---|
| 1 | T1 §2, Day 90 | "A 90-day lane holds about 350 PRs and about one expected escape." At E10's 1.70 escapes per 1,000 PRs (L-E10-2), 10,000 PRs give about 17 escapes, not 1. Off by about 17x, and it understates the buyer's risk. | "About 17 expected escapes a quarter, against a budget of 25." |
| 2 | T1 §10 and summary | Net value ($29 × coverage) omits the escape-cost term in `ECONOMICS.md` §4.3 (break-even about $1,100 per escaped defect). | Add the break-even. |
| 3 | T1 §6 "a pre-registered failure record"; T1 strongest point "the one design that held" | Reads as confirmatory. L-E8-1 and L-E10-1 are EXPLORATORY ("Confirmed", "Validated" are never-say). In realized escapes 6 of 32 went over (`E10_verify.md` may-not 1). | "Designs registered in advance, tested on a reused quarter, exploratory." |
| 4 | T1 §5 item 7; T2 claim 9; the brief | "One organisation cannot certify a risk-selected lane" sits next to L-E8-2's never-say. The result is specific to E6b's exact bound (`E8_verify.md` may-not 3). | "E6b's exact certifier, at this bound, did not open inside one organisation." |
| 5 | T3 one sentence and §2 | "Real coding-agent failures that already fooled an approver." The public pool predates AI approvals; silence is not approval; 57% of flagged PRs were flagged only after a human spoke (`E9_verify.md` may-not 1; ledger §4 item 32). The failures are review comments, not escapes. | "Failures on which every AI reviewer was silent." |
| 6 | T5 evidence row 9 | "Nothing holds under about 800 PRs a quarter." `E10_verify.md` may-not 8 bars any claim for those organisations, including a negative one. | "Nothing is known for organisations under about 800 PRs a quarter." |
| 7 | T5 evidence row 8 | "Only a random lane sized by the reviewed PRs held its budget." E10 compared five designs; realized, 6 of 32 went over (may-not 1). | "Of the designs tested, it held in expectation in 30 of 32." |
| 8 | T5 evidence row 2 | "AI-graded bake-offs flatter the stronger agent's failures." D8 used one reviewer family, reading only, on benchmark tasks; ranking flips are in T5's own needs-proof list. | Move to "needs proof". |
| 9 | T1 §5 item 10; T2 claim 5 | "AI silence lowered failures by 0.49pp." The ledger headline uses the same verb, but E9 is observational (`E9_verify.md` may-not 7). | "Failed 0.49pp less often." |
| 10 | T2 §2 | "A monthly escape rate with an exact 95% bound" per approver. Per-period claims are barred (`E8_verify.md` may-not 7; `E10_verify.md` may-not 8), and T2's own §10 shows the median lane is too small. | "An annual estimate below about 1,200 AI-approved PRs a quarter." |
| 11 | T4 §4 | The Sep 2025 postmortem is not in the landscape notes (the builder flagged this). L-E4-5 is SINGLE-RUN and user mix is not ruled out (T4 says so). | Source it or drop it. |
| 12 | `ECONOMICS.md` summary (not a thesis) | Reads an unverified E11 run into its conclusions. The theses correctly do not. | Mark as pending until E11's independent check. |

No thesis names the reviewer model family or writes a model identifier.

## 11. Needs proof (for the winner)

| Claim we want | Experiment |
|---|---|
| Lanes hold a budget run forward | Shadow, then live lanes at 3+ customers for two quarters; pooled escapes at or under B |
| Escapes track real defects | 30-day reverts, fix-forwards and incidents; a 200-PR blind expert check per partner (R3) |
| A faster detector catches sudden drift | CUSUM on the control group against the 7-day guard on E10's two misses, tuned on dev only |
| Strata raise coverage | E11 H1 and H2 with an independent re-implementation |
| Cross-customer alarms fire first | E12; T4's within-repository Codex test |
| Approver verdicts make useful strata, and approvers differ | False-approval rates inside random holdouts at 3+ customers per approver |
| Independence has a buyer | 2+ of 5 SOC 2 firms would request or weight an independent random re-review in 2027 Type II periods |
| D8 holds for execution-capable reviewers and other model families | Repeat D8 with 3 reviewer families and a code-running reviewer |
| Configurations differ detectably inside one buyer (T5 graft) | $0 AIDev within-repository power study |
| Buyers accept a written budget | 3 of 20 qualified engineering leaders sign a paid shadow pilot within 75 days |

## 12. Brand

**Pick: Mainprise** for the company, with **Running Fix** as the name of the recurring evidence report.

- **Clearance.** Mainprise is CLEAR in round 2 of `BRAND_CANDIDATES.md`: no company, product, trademark, GitHub, PyPI or
  domain use found. Assize, the screen's first choice, is CAUTION (dormant GitHub handle; the .com is probably held).
  Probata is CAUTION and sits near Probatia and ProRata.ai. Running Fix is CLEAR but generic, so it suits a report, not
  a company. This is a search screen, not legal clearance; run USPTO, EUIPO and UKIPO searches in classes 9 and 42.
- **Meaning.** Mainprise is release into freedom on a surety's warrant, revocable if the warrant fails. That is the
  product: autonomy granted under a budget, kept under random audit and withdrawn on drift.
- **Buyer fit.** The winner sells to the VP of Engineering first. Assize sounds like a court and suits a
  compliance-first T2. Mainprise points at earned autonomy.
- **Risks.** People will spell it "Mainprize", and the word needs one line of explanation. Register both spellings.
