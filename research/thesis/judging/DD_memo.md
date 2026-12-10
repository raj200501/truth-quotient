# Evidence due-diligence memo: five candidate theses

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of any real person, investor, buyer or company.*

*Evidence DD analyst, 2026-12-10. I hold a veto on claims. Sources checked: `research/RESULTS.md` (short version, D,
E2–E10), `research/thesis/EVIDENCE_LEDGER.md` (header "As of 2026-12-10", so E8–E10 rows are in it), the audits in
`research/studies/E_agent_prs_in_the_wild/audits/` (E6b, E8, E9, E10, local_reliability, lanes, claims_routing,
E4_skeptic), `AUDIT_DIGEST.md` (R1–R15, F1–F26), `ECONOMICS.md` (it exists; its fact-check log is dated 2026-12-10),
landscape notes 12, 14 and 15, and `BRAND_CANDIDATES.md`. Two free web searches checked competitors as of December
2026. No money spent, no git run.*

## 1. Verdict in five lines

1. **Winner: T1, certified autonomy (a random, budgeted lane sized by the buyer's own reviewed PRs).** It is the only
   thesis whose core claim sits inside an audit's may-claim list (`E10_verify.md` may-claim 2, 5, 6, 8).
2. **T2 is a strong second and should be grafted in as T1's second product,** not pitched alone. Its core value claim
   (deep verification finds escapes that reverts and vendor metrics miss) has no data yet.
3. **T4 and T5 cannot win.** Their core claims are unsupported: T4 rests on one SINGLE-RUN episode that may be user
   mix; T5 rests on configuration differences nobody has measured inside a buyer.
4. **T3 disqualifies itself.** Its own verdict is "a side line inside T2, not a company", and I agree.
5. **Brand for the winner: Mainprise** (CLEAR in round 2, not legal clearance), with **Running Fix** as the name of the
   monthly evidence report.

## 2. How I scored

Each dimension is scored 1–10. The total is a weighted average × 10, out of 100.

| Dimension | Weight | Why this weight |
|---|---|---|
| Evidence | 20% | My job. A thesis whose core claim is unsupported cannot win, whatever its total. |
| Fundability | 15% | The founders' brief: a pitch VCs will take after hearing "saturated". |
| Wedge | 15% | The brief asks for a frontier wedge the VCs' portfolio companies are not doing. |
| Frontier | 10% | Is the asset new? Note 15 §4 finds no product that randomly samples AI-approved PRs. |
| Moat | 10% | Hard to fake in a deck, so weighted below evidence. |
| Copy safety | 10% | 10 = hard for incumbents to copy. |
| Market | 10% | ECONOMICS.md central cases, which rest on unsourced multipliers. |
| Founder fit | 10% | $0 so far, public data only, and the founders built the replay stack (E6–E10). |

**The evidence gate.** Before scoring, I asked of each thesis: "Is the sentence the company is built on inside a
may-claim list or a VERIFIED, VERIFIED-WITH-ISSUES or PRE-REGISTERED-CONFIRMED row?" Only T1 passes cleanly. T2
passes on demand-side facts (no vendor publishes an escape rate, note 15 §3) but not on its own value claim. T3, T4
and T5 fail.

## 3. Scores

| ID | Fund. | Wedge | Frontier | Moat | Evidence | Copy safety | Market | Founder fit | Total | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 | 5 | 7 | 7 | 3 | 7 | 3 | 4 | 8 | 57.0 | **Winner** (passes the gate; fix 4 claims) |
| T2 | 4 | 6 | 6 | 4 | 6 | 5 | 3 | 5 | 50.0 | Graft into T1 as product two |
| T5 | 5 | 6 | 6 | 3 | 4 | 3 | 5 | 6 | 47.5 | Fails the gate; keep as T1 upsell to test |
| T4 | 3 | 5 | 6 | 4 | 3 | 3 | 2 | 6 | 39.0 | Fails the gate; fold into T1 as drift add-on if E12 holds |
| T3 | 2 | 4 | 5 | 2 | 4 | 2 | 2 | 6 | 34.0 | Fails the gate and its own verdict; by-product only |

### Why each evidence score

- **T1: 7.** The core claim is a random lane sized by the reviewed PRs: all 32 organisations got a lane, 6.35% pooled
  and 3.5% median, at 1.70 escapes per 1,000, within budget in expectation in 30 of 32. That is `E10_verify.md`
  may-claim 2 and 5, and ledger L-E10-2 (VERIFIED-WITH-ISSUES) and L-E10-4. Caveats are attached in the right places:
  6 of 32 over in realized escapes, the median not the pooled figure, sudden drift. It loses points for one misstated
  number, two over-broad headings and an economics section that omits the escape cost (§5). Everything is replay on a
  reused quarter (ledger §4 items 6–7), so it cannot score above 7.
- **T2: 6.** The citations are clean and mostly within may-claim lists. But the claim the product sells is unmeasured:
  that deep verification finds escapes that reverts and vendor proxies miss, and that production approvers (some of
  which execute code) miss at D5 rates. T2 lists both under "needs proof" (§13). That honesty is why the score is 6
  and not 4. E9 removes the bias story (L-E9-7), and T2 says so.
- **T5: 4.** The evidence cited is mostly benchmark (D-study). The core claim, that configurations differ detectably
  inside one buyer's work, is unmeasured. L-E4-1 (product about 6% of variance) points the other way. T5 also has
  four claims beyond the ledger (§5).
- **T4: 3.** The flagship episode, L-E4-5, is SINGLE-RUN and audit-computed. Its 4–7% → 13–15% series and its 0.62
  have not been reproduced. The rise coincides with Codex's repository count going 119 → 710 → 1,244
  (`E4_skeptic.md`). E10's two misses were organisation-specific (L-E10-6). Network data add nothing inside an
  organisation (L-E10-7 VERIFIED). T4 labels all of this honestly, but honest labelling of a thin core is still a thin
  core.
- **T3: 4.** The demand-side evidence (D5, D8) is sound but benchmark-only. The supply-side evidence says the product
  is small: 1,222 public candidates on a label about 67% genuine (L-E9-2, L-E1-11). It also calls AI-silent PRs
  "approver-passed", which E9 forbids (§5).

## 4. Winner: T1, and what it must become

**The pitch in one sentence (evidence-bounded).** Engineering leaders who already let AI approve agent PRs buy the
randomized control group no approver vendor runs. A logged random share of agent PRs skips review, sized and revoked
by the failure rate of the PRs that are still reviewed, against a written per-organisation escape budget.

**Why it is a frontier wedge VCs can hear.**
- Every approver the VCs backed sells the approval: Dash0 (Balderton), CodeRabbit (Atomico, Smash), Greptile (Menlo),
  Qodo (Qumra). Every judge company they backed grades by reading: Braintrust, Judgment Labs, Raindrop, LangChain,
  Arena.
- None runs a random holdout of live approvals or publishes a post-merge escape rate (note 15 §3–§5; note 14 §3).
- My two searches on 2026-12-10 found nothing that changes this. The closest designs are DIY:
  - Vercel describes a control group of low-risk PRs that still got human review: 2 of 513 reverted, 0.39%. Whether
    the group was random I did not check.
  - Rootly describes monthly human sampling.
  - Dash0's Agent0 replays settings changes on a saved sample of past PRs. That is not a live holdout.
- So the wedge is real today. It is also thin: DIY teams are already building versions of it.

**What survives scrutiny, and what the founders may say (all exploratory replay):**
1. "On 221 fresh 2026 tasks, 52 deployed coding-agent systems' confident 'done' predicted the hidden tests at chance
   (within-task AUC 0.50)." (L-D-1, SINGLE-RUN; benchmark)
2. "Pre-registered on 138 fresh tasks: a blind AI reviewer rated a strong agent's failed PR 7 points more likely to
   pass than a weak agent's failure on the same task (p<0.001), and was fooled 40% vs 29% (exact p=0.008)." (L-D8-1,
   L-D8-2; one reviewer family, reading only, benchmark)
3. "A lane certified once and left alone drifted: sized for 2.5%, it ran at 3.4% in February and 3.7% in March." (L-E6-1
   VERIFIED)
4. "Run on one organisation's PRs alone, E6b's exact certifier opened once in a quarter, for 18 PRs. Its bound needs
   about 1,460 failure-free window PRs, and about 14,700 once its own lane is in the window. No organisation had more
   than 4,090. This is specific to that bound." (L-E8-2; `E8_verify.md` may-claim 2, may-not 3)
5. The headline is the ledger's rank-2 wording for L-E10-2 / L-E10-4, verbatim. That wording names 3.5% at the median
   organisation and 6 of 32 over budget in the median draw.
6. "The budget is a dial: 12.0% pooled coverage at 5 per 1,000, 19.0% at 10." (L-E10-8 VERIFIED; pooled, not median)

**What T1 must change before any VC meeting** (from my violations list, §5):
- Fix the day-90 arithmetic (V-T1-1).
- Rename the E8 heading to name the bound (V-T1-2).
- Report the median beside every pooled coverage figure (V-T1-3).
- Put ECONOMICS §4.3 in §10. Each escape is a failure a human flagged, which would now ship. At central review value,
  the lane pays only if a shipped defect costs the buyer less than about $900–1,100.
- **Stop leading with strata.** ECONOMICS.md reports an unverified first E11 run (`results/signal_lanes.json`, no
  audit, not in RESULTS.md) in which every signal lowered pooled coverage. That number may not be cited. But until
  `E11_verify.md` exists, the founders must not imply strata raise coverage. T1's 90-day product lists "Strata from
  pre-review signals" as a shipped feature, and its §11 risk 1 is exactly the case where E11 fails. The safe framing
  is a single random lane, with strata as a research item.

**Grafts.** In priority order:
1. **From T2: an independent, cross-vendor approver escape rate, packaged as management's monitoring control.**
   - The approval ledger records which approver cast each approval, including agent approvals cast through a human's
     account (71 of 263 at one fintech, note 15).
   - Deep verification is applied only to the audited 10% of lane PRs and to disputed cases, not to 300 PRs a year
     per customer at $210 each.
   - The output is the COSO-mapped evidence pack into Vanta or Drata, under the report name Running Fix.
   - This is the only part incumbents cannot bundle credibly (ECONOMICS §8 item 6).
   - Keep T2's auditor kill question (note 14 §7): fewer than 2 of 5 SOC 2 firms would weight it means drop the
     independence pitch.
2. **From T4: drift attribution as an add-on, conditional on E12.** E10's misses were sudden drift that the 7-day guard
   did not catch (L-E10-6). T4's two $0 kill tests should run before any radar claim:
   - the within-repository Codex test (rise under 1.3x kills the example);
   - the product-shift census.
   The lane hook is the right shape: a network signal may only tighten a lane, never widen it.
3. **From T5: configuration trials on the same randomization machinery, sold from the agent-tools budget.** It is the
   only graft paid from a line larger than compliance (note 11). Run T5's $0 AIDev power study first. If fewer than 25%
   of multi-product owners show a 4-point within-repository difference, drop it.
4. **From T3: one public, scores-only reviewer false-pass report as a credibility artifact, not a revenue line.** Use
   D8's capability-tiered design on fresh public PRs. Do not call AI-silent PRs "approver-passed" (E9 may-not 1).
5. **From T1 itself, kept:**
   - shadow mode first (R15);
   - flat pricing (R9);
   - in-perimeter, metadata-only deployment (R7);
   - a 200-PR blind label check per partner (R3);
   - every kill criterion in its §11.

## 5. Evidence violations

Severity key: **H** = misstated number, or a core claim beyond a may-claim list. **M** = a heading or claim that
generalises past its row, or rests on SINGLE-RUN without saying so. **L** = wording or label omissions.

**T1 (Mainprise)**
- **V-T1-1 (H, misstated number), §2 Day 90.** The thesis says "at 10,000 agent PRs a quarter and 3.5% coverage, a
  90-day lane holds about 350 PRs and about one expected escape".
  - The budget B is per 1,000 of the organisation's PRs (`E8_verify.md` pre-registration table; E10 design). At
    10,000 PRs, B = 2.5 allows 25 escapes.
  - E10's pooled 1.70 per 1,000 at 6.35% coverage means lane PRs escape at about 2.7%. So 350 lane PRs give about 9
    expected escapes, and up to about 22 for an organisation whose lane is sized to spend the full budget.
  - "About one" holds only if B is applied per 1,000 lane PRs, or if only the 35 audited PRs are counted.
- **V-T1-2 (M, beyond may-claim), §5 item 7 heading.** "One organisation cannot certify a risk-selected lane at public
  volumes." E8 tested one bound. `E8_verify.md` may-not 3 and L-E8-2's never-say ("One organisation cannot certify its
  own lane") forbid the general form. The caveat ("specific to that bound") is present, but headings travel alone.
  Reword: "E6b's exact certifier, run on one organisation alone, opened once in a quarter."
- **V-T1-3 (M, pooled read as typical), summary and §5 table.** "12–19% at 0.5–1%" are pooled figures (L-E10-8). No
  median is given at those budgets. By the logic of `E10_verify.md` may-not 4, a pooled coverage figure must not stand
  for a typical buyer.
- **V-T1-4 (L, framing), §6 item 1.** "A pre-registered failure record of autonomy designs on 361k production agent
  PRs."
  - The replays ran on the 188,704-PR test quarter and the dev period, not on 361k.
  - E6 was not pre-registered.
  - E6b, E8 and E10 are EXPLORATORY, not PRE-REGISTERED-CONFIRMED (L-E8-1, L-E10-1 never-say "Confirmed").
  - Say "designs registered in advance; exploratory replay on one reused quarter".
- **V-T1-5 (L, label), §5 item 3.** "+1.8pp on a 10.3% base" does not name the original regex label. The ledger's
  §7.1 correction to L-E1-1 requires the label, and +2.1 on the most precise one.
- **V-T1-6 (L, extrapolation), §8.** "They grade outputs by reading, which D8 shows weakens." D8 is one reviewer
  family, reading-only, on benchmark tasks. It does not show that portfolio companies' judges weaken (L-D8-1
  never-say "AI oversight fails for frontier agents").
- **V-T1-7 (economics, not a ledger claim), §10.** The value per agent PR ($29 × coverage) omits the cost of escapes.
  ECONOMICS §4.3 adds that term: break-even at about $900–1,100 per shipped defect. The compliance budget "$30–50k" is
  corrected in ECONOMICS to $24–49k.
- **Allowed, but should show status.** Items 8–9 rely on L-E10-4, L-E10-5 and L-E10-6, which are SINGLE-RUN
  (audit-computed). They are inside `E10_verify.md` may-claim 5–7, so they may be said. The deck should mark them
  "exploratory replay, audit-computed".

**T2 (Assize)**
- **V-T2-1 (M), §5 row 9.** "Risk-selected certification fails inside one organisation." This is the same
  generalisation as V-T1-2 (`E8_verify.md` may-not 3). The caveat is present.
- **V-T2-2 (H, core claim unsupported, correctly flagged).** §1 and §2 sell a "deep-verified escape rate". Nothing
  shows that deep verification finds escapes beyond reverts or vendor proxies. Nothing shows that production approvers
  that execute code (CodeRabbit Verify, Greptile TREX) miss at D5's reading-only rates. T2 lists both in §13. It must
  not appear in the pitch as a finding.
- **V-T2-3 (L), header.** It says the ledger is dated 2026-12-09; it is 2026-12-10. Harmless: the E8–E10 claims match
  the audits' may-claim lists.
- **V-T2-4 (economics).** The price ($40–60K for up to 300 audits) is below the central cost (300 × $210 = $63K).
  ECONOMICS §8 item 5 says a price with margin is about $95K, above the whole compliance budget. "$30–50k" should be
  $24–49k.

**T3 (Merent)**
- **V-T3-1 (M, beyond may-claim), §1, §2 and §5 row 8.** It treats the 1,222 PRs on which "every AI reviewer raised
  nothing" (L-E9-2) as failures that "passed an approver". `E9_verify.md` may-not 1 and ledger §4 item 32: silence is
  not approval, and the data predate the approval features.
- **V-T3-2 (L, misstated caveat), §5 row 8.** "Mostly after humans engaged." L-E9-2 says a human had already
  commented in 42% of these PRs, which is not "mostly". The "mostly" in L-E9-1 refers to where H1's effect comes from,
  not to the PRs.
- **V-T3-3 (L, near a WITHDRAWN row), §5 row 11 and §9.** "Failures encode local norms; data travels poorly" echoes
  L-E4-W1 ("reliability is local", WITHDRAWN). L-E4-1's never-say is "Reliability is local".
- **V-T3-4 (SINGLE-RUN), §5 row 6.** L-E1-9 (n=221) is labelled SINGLE-RUN. It is acceptable as labelled, but it
  carries demand-side weight.

**T4 (Probata)**
- **V-T4-1 (H, core claim on SINGLE-RUN rows).** The thesis's core sentence is that product-wide regressions happen
  and a network sees them first. It rests on L-E4-5 and L-E6b-11, both SINGLE-RUN and audit-computed. L-E4-5's
  4–7% → 13–15% series and its 0.62 are unreproduced, and a user-mix explanation is open. T4 labels this honestly; it
  is still unsupported.
- **V-T4-2 (M, beyond may-claim), §6 item 3.** "The only unbiased measure of what an agent or approver lets through
  unreviewed (L-E10-5)." E10 may-claim 6 shows balance, not uniqueness. May-not 6 says the control-group bound is not
  unbiased (L-E10-9).
- **V-T4-3 (L, number), §4 and §5 row 1.** "700–1,244 repositories": the ledger row says 700–1,200. 1,244 is
  `E4_skeptic.md`'s repository count, a different quantity.
- **V-T4-4 (L, sourcing), §4.** The Sep 2025 postmortem date is not in the repository's notes (the builder flags this).

**T5 (Probata, the same working name as T4)**
- **V-T5-1 (H, misstated finding), §5 row 9.** "Nothing holds under about 800 PRs a quarter." `E10_verify.md` may-not
  8 and L-E10-4 say nothing may be claimed under about 800 PRs, in either direction. Absence of evidence has been
  turned into a negative finding.
- **V-T5-2 (M, beyond may-claim), §5 row 8 and preamble.** "Inside one organisation, only a random lane sized by the
  reviewed PRs held its budget." E8 may-not 3 and 5 forbid saying that other single-organisation methods cannot work.
  "Record ... lanes did no better than random" is wrong for the record certifier, which simply did not open (L-E8-2).
  The equal-to-random result is for the network lane (L-E8-5).
- **V-T5-3 (M, extrapolation), §5 row 1.** "Agents' reports cannot rank agents." L-D-1 is within-task pass
  prediction. Ranking systems was not tested, and L-D-5 shows overclaiming is a stable system-level trait.
- **V-T5-4 (M, core differentiator extrapolated), summary, §5 row 2 and §6 item 1.** "AI-graded bake-offs flatter the
  stronger agent's failures" and "undercuts ... Faros". D8 is one reviewer family, reading-only, on benchmark tasks,
  and the stronger agents' failures may be near misses (L-D8-1 caveat). T5 does list the ranking-flip test under needs
  proof. Until then this is a hypothesis.
- **V-T5-5 (L), §6 item 2.** "AI silence falls to chance or near it inside one buyer (L-E9-3)." L-E9-2 holds within
  owner and within repository, and L-E9-3's CI (−0.84 to −0.12) excludes 0.
- **V-T5-6 (L), §9.** "Repository dominates product (L-E4-1)." L-E4-1's caveat: this is established for products in
  general only on the third-party label.

**No thesis cites a WITHDRAWN row as a finding.** I checked every L-*-W* row against the five files. The closest is
V-T3-3. No thesis cites an E11 number, and the T1 and T4 builders said explicitly that they did not.

## 6. Killer objections an investment committee will raise

1. **"Feature, not company" (F1).** The rule fits on a page. Dash0 or GitHub can add a "send x% of would-approve PRs
   to a human" setting in weeks (note 15). Anthropic already samples its own approvals in-house (note 14). Vercel,
   Rootly and Meta's RADAR run their own controls. T1's own §9 concedes DIY is the main competitor.
2. **The lane is tiny at a strict budget.**
   - 3.5% at the median organisation, 1–3% for organisations failing at 15–16% (L-E10-2). That is about $0.87–1.74 of
     net value per agent PR (ECONOMICS §3).
   - A $25K fee needs about 3,600 agent PRs a quarter at 6% coverage. $100K ACV needs about 17,000 at 20% coverage
     (ECONOMICS §8).
   - The only lever on the table, stratification, is untested. Its one unverified run in ECONOMICS.md points the wrong
     way.
3. **It ships defects by design.** Every escape is a failure a human flagged that would now merge. At E10's numbers the
   buyer gains only if a shipped defect costs under about $1,000 (ECONOMICS §4.3). No source prices that cost. The
   buyer has to sign the budget.
4. **The outcome label is not a loss.**
   - "Failure" is a regex-flagged human comment, about 67% genuine at best (L-E1-11).
   - No revert, incident or post-merge defect is measured (ledger §4 item 1).
   - Silent defects are invisible (§4 item 3).
   - Public repositories only (§4 item 13).
5. **Nothing is confirmatory except D8, and D8 is a benchmark.**
   - E6b, E8 and E10 reuse one quarter (ledger §4 item 7).
   - No untouched data exists after March 2026.
   - "Skipping review" is simulated on PRs that were all reviewed. Behaviour may change once review really is lighter
     (§4 item 6).
6. **No mandate, no relying party, small compliance budgets.** No auditor has asked for an independent holdout (F13).
   SOC 2 plus GRC costs $24–49k a year. The AI-only lane is 0.9% of merged PRs at the median company (Jellyfish, Dec
   2026).
7. **No data network effect.** Inside an organisation, network records add nothing (L-E10-7, L-E8-5, L-IMP-14). The
   compounding asset, holdout labels across customers, does not exist yet.
8. **Drift beats the guard.** E10's two misses were sudden drift the 7-day guard did not see (L-E10-6). A faster
   detector is unproven.
9. **Exit ceiling (F16).** The central serviceable market is about $26M (2027) to $98M (2029) for P1. A round-1 audit
   called a sibling idea "a $20–60M tuck-in" (AUDIT_DIGEST F16).

## 7. Needs proof before the pitch (for the winner)

| Claim the founders will want | Experiment that would settle it ($0 unless noted) |
|---|---|
| Strata raise certified coverage | `E11_verify.md`: an independent re-implementation of E11 H1 and H2 |
| The lane holds its budget run forward | Shadow, then live lanes at 3+ customers for 2 quarters; pooled escapes ≤ B (customers' infrastructure) |
| Escapes are real defects | 30-day reverts and fix-forwards on merged AIDev agent PRs; a 200-PR blind expert check per partner |
| A faster detector catches sudden drift | CUSUM on the control group against the 7-day guard, tuned on dev, scored on E10's test quarter |
| A network signal fires before an organisation breaks | E12, then E10 replay with a radar hook (T4 risks 3–4) |
| Auditors weight an independent holdout | 2+ of 5 SOC 2 firms say yes (note 14 §7) |
| Approvers miss failures in production | Random holdout inside a paid pilot, stratified by approver |
| Configuration trials are powered at buyer volume | T5's AIDev within-repository power study |

## 8. Brand

**Pick: Mainprise** for the company, **Running Fix** for the monthly evidence report.

- **Screen status.** Mainprise is CLEAR in round 2 of `BRAND_CANDIDATES.md`. No company, product, trademark, GitHub,
  PyPI or domain use was found. This is a search screen, not legal clearance. Counsel must search USPTO, EUIPO and
  UKIPO in classes 9 and 42, for MAINPRISE and MAINPRIZE.
- **Fit to T1.** Mainprise is release into freedom on a surety's warrant, revocable if the warrant fails. That is T1's
  product: autonomy granted under a written budget, kept while the control group's bound holds, revoked when it
  breaks. The screen's own note says it fits "earned" better than any other survivor.
- **Why not Assize.** It is rated CAUTION, with uh-SIZE pronunciation, a .com that is probably held and a taken GitHub
  handle. Its "outside authority sits in judgment" story fits T2's auditor stance better than T1's controller. If the
  founders lead with independence (graft 1) over the controller, Assize is the fallback.
- **Why not Probata.** It is rated CAUTION and is near Probatia (forensic digital evidence). Both T4 and T5 also use it
  as a working name, which already confuses the record.
- **Why Running Fix for the report.** It is CLEAR. A generic nautical phrase cannot carry a company mark, but it names
  the artifact well: the agent's claims are dead reckoning, and the random holdout is the fix.
- **Risks.** People will spell it "Mainprize". The word is obscure and needs a one-line gloss. Register both spellings
  and check mainprise.ai and mainprise.com.

## 9. Sources checked on the web (2026-12-10)

- Rootly, "When should AI be allowed to approve a pull request?" https://rootly.com/blog/when-should-ai-be-allowed-to-approve-a-pull-request
- Vercel, "58% of PRs in our largest monorepo merge without human review" https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review
- Meta RADAR paper https://arxiv.org/abs/2605.30208
- InfoWorld, "Plant a bug before you trust an AI code reviewer" https://www.infoworld.com/article/4255140/plant-a-bug-before-you-trust-an-ai-code-reviewer.html
- Dash0 AutoMerge GA changelog https://www.dash0.com/changelog/automerge-is-generally-available
- Dash0, Agent0 tests an AutoMerge change https://www.dash0.com/changelog/agent0-can-now-test-an-automerge-change-before-you-apply-it

These are search summaries of vendor blogs, with figures self-reported. Neither search found a live random holdout
with a published escape rate.
