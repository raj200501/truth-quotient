# Synthesis: the thesis to pitch

*Written 2026-12-10 from the five theses, the three judges' memos, `EVIDENCE_LEDGER.md` (as of 2026-12-10), the
Study E audits (including `E11_verify.md`, which appeared during writing), `ECONOMICS.md`, `BRAND_CANDIDATES.md` and
landscape notes 12, 14 and 15. All replay results are exploratory. "Failure" means a human reported one in review; no
post-merge defect has been measured (ledger §4 item 1). Economic figures are unchecked `ECONOMICS.md` assumptions
(ledger §5.4). Two free web searches checked competitors. No money spent.*

**Decision: T1 (certified autonomy) merged with T2's independence features.** T1 is the only thesis whose core claim
sits inside an audit's may-claim list (`E10_verify.md` may-claim 2, 5, 6, 8), so it alone passes the DD gate cleanly,
and it has the GP's highest fundability (6). Its weakness is the MOAT judge's copy safety (3). T2 scores higher there
(5), because an approver vendor cannot credibly grade itself, but fails as a company: no mandate, a $24–49k compliance
budget, no gross margin at the central audit cost. So T2's copy-resistant part is grafted onto T1's buyer and
evidence, as all three judges proposed. T5, T4 and T3 become gated options.

**Since the judges wrote,** E11 gained an independent check (`E11_verify.md`): no signal known before review raised
certified coverage. The thesis therefore sells the budget dial, not a risk score (section 13).

## 1. The thesis

**One sentence.** Engineering leaders who let AI approve agent PRs buy an independent, cross-vendor controller that
runs a random holdout of those approvals and lets a random share of agent PRs skip review only within an escape budget
they sign, sized and revoked by the failure rate of the PRs that are still reviewed.

**One paragraph.** Since 28 Oct 2026, Copilot's approval can count toward required reviews, and Dash0, Qodo,
CodeRabbit, Devin and Claude Approvals approve too. No vendor publishes a post-merge escape rate, and we found no
product that runs a random holdout of live approvals (note 15 §1, §5). Mainprise sits beside whichever approvers a
customer runs. It records who or what cast each approval. It sends a random share of would-approve PRs to humans,
which measures each approver's false-approval rate. It sizes a random skip-review lane from the still-reviewed PRs,
against a budget the buyer signs in escapes per 1,000 PRs, and shrinks the lane on drift. A quarterly report, Running
Fix, goes to the owner of the change-management control and the auditor. In replay of public data this design opened
a lane in all 32 large organisations and stayed within budget in expectation in 30. It is small: 3.5% of PRs at the
median organisation at a strict budget (L-E10-2). It grows only if buyers sign looser budgets, AI-only review spreads
and the same randomizer sells into agent spend.

## 2. Why this is not what the saturated field is doing

| Space | Portfolio companies (backers, note 12) | What they do |
|---|---|---|
| Evals, judges | Braintrust (a16z, Greylock, ICONIQ, Elad Gil), Judgment Labs, Raindrop, Patronus (Lightspeed), Arena (a16z, Felicis, Khosla, Kleiner), LangChain (Benchmark, Sequoia, Amplify), HUD (YC) | Grade outputs, mostly by reading, per customer or on their own traffic |
| Data labs, RL environments | Mercor (Felicis, General Catalyst), Scale (Index, Accel), Applied Compute (Kleiner), Prime Intellect (Founders Fund, Radical) | Train agents, not govern what they ship |
| Safety, assurance | AIUC (NFDG), Goodfire (Menlo) | Quarterly vendor certification; model internals |
| AI code review | Dash0 (Balderton), CodeRabbit (Atomico, Smash), Greptile (Menlo), Qodo (Qumra) | Sell the approval |

**The gap.** None runs a randomized control on live approvals or states a per-organisation escape rate. Approvers
grade themselves with pre-merge proxies: GitHub's "no later human change request", Dash0's "agreement with humans"
(note 15 §1). D8 (L-D8-1) is a reason to want randomized ground truth, not evidence about any portfolio product.

**Why now (note 15).** Copilot approvals: preview 1 Sep, GA 28 Oct 2026. Agents started over 40% of GitHub PRs in
September. GitHub's outcome metrics (17 Nov) stop at merge. Dash0 AutoMerge GA and Qodo Auto Approval 18 Nov; Claude
Approvals beta 23 Nov. The AICPA's SOC 2 draft adds AI points of focus; comments due 15 Jan 2027 (note 14).

**Least-conflicted leads (note 12 §6):** Redpoint, Conviction, NEA, Bessemer, Basis Set. Not Balderton, Menlo or
Atomico.

## 3. The wedge product

**Shape.** A self-hosted container or read-only GitHub App that reads metadata, never code or comment text (R7);
advisory first (R15); flat price per organisation (R9). It never casts an approval: it decides which PRs are held out
for review or may skip it. Agents' claims never lower review (R6). The label is built in the buyer's perimeter:
non-author failure reports, 30-day reverts and fix-forwards, red main after merge (R3).

**Day 1: approval ledger and backfill.**
- It records every approval, the product that cast it and the account it came through. At one fintech, 71 of 263
  gated merges (27%) rested on an agent's approval cast through a human's account (note 15 §6).
- A 90-day backfill shows the AI-only share, each approver's volume, and the random lane a budget of 2.5, 5 or 10
  escapes per 1,000 PRs would certify.
- Shadow randomization starts: designated PRs are still reviewed, so the merge path does not change.

**Day 30: shadow report.** Designated PRs against the reviewed control; implied escapes per 1,000 against each budget;
each approver's verdicts inside the holdout, cumulative, never a monthly bound; drift alarms; a 200-PR blind check of
the in-perimeter label (R3).

**Day 90: one live lane and the first Running Fix.**
- The customer may turn the lane on in one repository group, at a budget it signs.
- The evidence pack (sampling rationale, inclusion probabilities, lane sizes, audits, revocations, approval
  provenance) is mapped to COSO monitoring and SOC 2 change management and delivered into Vanta or Drata. A CPA firm
  gives any opinion.
- Day 90 cannot show the buyer's own escape rate. At 10,000 agent PRs a quarter a 2.5 budget allows 25 escapes;
  E10's pooled 1.70 per 1,000 implies about 17 (L-E10-2). The Poisson test has median power 0.26 at twice the budget
  (L-E10-3). One quarter is a bound, not a verdict.

**Safety margin, not coverage.** Size strata made E11's lanes safer (about 20 against 27 escapes per 1,000 lane PRs)
but smaller (`E11_verify.md` may-claim 4). They ship only once defined at a time a live system can see (may-not 3).

## 4. The evidence (claimable only)

All E rows are exploratory replay on public repositories. The test quarter was used before (ledger §4 items 6, 7, 13).

| # | Claim, as we may say it | Source | Caveat |
|---|---|---|---|
| 1 | On 221 fresh 2026 tasks, 52 deployed systems' confident "done" predicted hidden tests at chance (within-task AUC 0.50). | L-D-1 | SINGLE-RUN; benchmark |
| 2 | A blind frontier AI reviewer reached AUC 0.71–0.74 on fresh tasks and passed about 3 in 10 failed completions. | L-D5-1 | One reviewer family, one prompt, no test execution |
| 3 | Pre-registered on 138 tasks: the reviewer rated a strong agent's failed PR 7 points more likely to pass than a weak agent's (p<0.001), and was fooled 40% vs 29% (exact p=0.008). | L-D8-1, L-D8-2 | One family, reading only; the fooled gap loses significance without that family's systems; possible near misses |
| 4 | In 145k agent PRs with human feedback, "tests pass" claims came with 1.8 points more human-reported failures on the original regex label (2.1 on the most precise), not fewer. | L-E1-1 | Observational; +0.2 to +0.5 on third-party reports |
| 5 | The riskiest 20% by record held 44–46% of failures pooled (2.2x random); about 1.2x inside one organisation; chance inside a repository. | L-E3-1, L-E3-2 | Label about 67% genuine at best |
| 6 | A lane sized for a 2.5% target and left alone ran at 3.4% in February and 3.7% in March. | L-E6-1 | One quarter |
| 7 | Pooled over 11,097 owners, an audited lane fast-tracked 11.2% at 1.65 escapes per 1,000 against 2.5. Probation and random audits held it, not re-certification. | L-E6b-2, L-E6b-5 | 25% of lane PRs audited, not 10%; the median organisation got under 1% |
| 8 | On one organisation's PRs alone, E6b's exact certifier opened once in a quarter, for 18 PRs. Its bound needs about 1,460 failure-free window PRs (14,700 with its own lane in the window); no organisation had over 4,090. | L-E8-2 | Specific to that bound |
| 9 | Of 13 organisations where the network lane took 5%+ of PRs, 2 stayed within their own budget. Inside an organisation it did no better than a random lane of the same size. | L-E8-4, L-E8-5 | SINGLE-RUN, audit-computed |
| 10 | A random lane sized by each organisation's still-reviewed PRs opened in all 32 large organisations: 6.35% pooled, 3.5% at the median, 1.70 escapes per 1,000 against 2.5. Over 50 draws it stayed within budget in expectation in 30 of 32 (network lane 22). In the median draw 6 went over (11 on the primary draw), about what chance predicts. | L-E10-2, L-E10-4 | High-failure organisations get 1–3%. Nothing per period or under about 800 PRs a quarter. |
| 11 | Lane PRs failed at 0.98 times the rate of the same organisation's reviewed PRs, so the reviewed PRs work as the control group. | L-E10-5 | Per organisation 0.72–1.21. The bound is optimistic by 4% (L-E10-9). |
| 12 | The overruns came from sudden jumps the 7-day guard missed: one organisation went from 1 failure in 644 window PRs to 10.9%. | L-E10-6 | No decomposition by product |
| 13 | A fixed 5% random lane broke the budget (3.03 per 1,000); sizing by reviewed PRs kept it at 1.70. Network records added nothing inside an organisation. | L-E10-7 | Replay |
| 14 | The budget is a dial: 12.0% of PRs at 5 per 1,000 (3.3 escapes), 19.0% at 10 (6.1). | L-E10-8 | Pooled; no median reported |
| 15 | Stratifying the lane by size, file kind, AI-reviewer silence, record or product did not raise coverage. The best signal on dev changed test coverage by −6.9%. | `E11_verify.md` may-claim 2, 5 | Only these signals at B 2.5. Not "signals cannot help". |
| 16 | Where an AI reviewed before any human spoke, AI-silent PRs failed 0.49 points less often (6.40% vs 6.89%). A smallest-PRs lane did at least as well. | L-E9-3, L-E9-4 | Observational. The data predate approval features; silence is not approval. |
| 17 | Public data cannot show that vendors' reviewers are softer on their own agents. The test cannot see gaps under about 10 points. | L-E9-7 | Underpowered |

**Needs proof, with the experiment.**
- A lane holds its budget run forward: live lanes at 3+ customers for 2 quarters, pooled escapes ≤ B.
- Comment escapes track real defects: 30-day reverts and fix-forwards on AIDev; a 200-PR blind check per partner.
- A faster detector catches sudden drift: CUSUM on the control group, tuned on dev, scored on E10's test quarter.
- Production approvers miss enough to matter: per-approver false-approval rates in holdouts at 3+ customers.
- A network sees regressions first: E12 (pre-registered, no result).
- Auditors weight an independent holdout: 2+ of 5 SOC 2 firms say so.
- Behaviour is unchanged once review is skipped, and private repositories behave like public ones: pilot data.

## 5. The frontier research asset, and what is classical

**Classical, said plainly (MOAT memo §3.1).** The error budget is average outgoing quality and Dodge's continuous
sampling plan (1943); probation is its clearance number; audits and revocation are skip-lot plans; the bound is
Clopper–Pearson (1934); escape estimates are Horvitz–Thompson (1952); a faster detector would be CUSUM (1954). The
holdout is a canary turned around. The rule fits on a page.

**What is new.**
1. **D8.** We found no prior test of whether a blind reviewer misses stronger agents' failures more, on the same task
   with hidden tests (L-D8-1; note 17). Say "we found no prior test", not "first".
2. **A map of what failed inside one organisation** (designs registered in advance; exploratory replay).
   Set-and-forget drifted (L-E6-1); E6b's exact certifier did not open (L-E8-2); a network lane was no better than
   random (L-E8-5); the pre-review signals tested bought no coverage (`E11_verify.md`). E6b, E8, E10 and E11 were
   re-implemented independently (E10: 28,743 of 28,743 values).
3. **Randomized labels on live AI approvals.** They cannot be backfilled and accrue only with customers. None exist yet.

Items 1 and 2 are a one-to-two-quarter lead and a diligence signal. Only item 3 compounds.

## 6. Competitive map

| Company | Offers (Dec 2026) | Can it copy us? | Why it may not |
|---|---|---|---|
| GitHub Copilot approvals | Approval counts toward required reviews; metrics stop at merge | Yes, within a quarter, free in seats | Grades its own approvals; blind to other approvers |
| Dash0 AutoMerge ($110M Series B) | Dry run, "agreement with humans", replay of settings on past PRs, health holds, SOC 2 guidance | Yes, in weeks (note 15 §7) | Same conflict. Closest threat. |
| CodeRabbit, Qodo, Greptile, Devin Autoapprover, Claude Approvals | Approve or merge low-risk PRs | Yes, a quarter each | Each sees only its own approvals. Anthropic samples its own, risk-weighted (note 14). |
| LinearB gitStream, MergeShield | Rules and trust scores auto-approve | Fast | Rules never checked against outcomes; we certify them |
| Jellyfish, Faros, Swarmia | Measure AI-only review, reverts, rework | Two quarters | Measure; do not randomize or enforce |
| Schellman, A-LIGN | Test that approvals exist | Partner | We supply evidence; they opine |
| DIY: Vercel, Rootly, PagerDuty, Meta RADAR | Own controls, sampling, revert tracking | Partly done | Vercel's reviewed low-risk control: 2 of 513 reverted (search summary; randomness unverified) |

**If GitHub or Dash0 ships a holdout,** which is likely within a year: ingest it as one input and stay the layer for
customers that run more than one approver or agent; sell what a vendor cannot credibly say about itself (approval
provenance, cross-vendor rates, the auditor pack); and stop the controller if two of three design partners call the
vendor's holdout sufficient (K7).

## 7. Moat and network effects, honestly

- **No network effect in lane sizing.** Inside an organisation, network records chose no safer PRs (L-E8-5) and did
  not help as strata (5.06% vs 6.35%; L-E10-7). Do not say "network effect" (ledger never-say, L-E8-1).
- **No signal moat.** No pre-review signal tested bought coverage (`E11_verify.md` may-claim 2).
- **DIY is the main competitor:** a large organisation can run E10's rule itself.
- **Independence is a design argument.** E9 found no evidence that same-vendor review is softer, and could not see
  gaps under 10 points (L-E9-7). It has no relying party yet (ledger §4 item 20).
- **What could accrue.** Randomized labels per customer raise switching costs. Per-approver rates across customers
  could become a rating asset, though repositories explain about a third of variance and products about 6% (L-E4-1).
- **One open network test.** E12 asks whether a cross-customer signal fires before an organisation's own guard. If
  so, a tighten-only alarm is the one network feature. If not, say so.
- **Verdict.** A weak moat at seed: position (cross-vendor, in-perimeter, auditor-ready), integration, labels.

## 8. Business model and numbers (`ECONOMICS.md`; assumptions unless noted)

- **Value of a skipped review:** about $50 (30 minutes at $100 an hour; assumption, 15–60 minutes). After deep audits
  at $210, net value is about $29 × coverage per agent PR: $0.87 at 3%, $1.74 at 6% (§3–4).
- **The cost of escapes.** Each escape is a failure a human flagged, now shipped. The lane creates value only if a
  shipped defect costs under about $900–1,100 ($740 if the full 2.5 budget is spent). No source prices that (§4.3).
  It goes on the first economics slide.
- **Pricing.** Paid 60-day shadow pilot at $10–15k; then $25k a year up to 10,000 agent PRs a quarter, $60k up to
  40,000. The independent tier is priced above audit cost; a full audit programme with margin is about $95k (§8).
- **Customer break-even.** A $25k fee needs about 3,600 agent PRs a quarter at 6% coverage, 7,200 at 3%; $100k needs
  14,400 at 6% (§8). These are lower bounds: they ignore escape cost.
- **Budgets nearby.** SOC 2 audit plus GRC: $24–49k a year. Jellyfish's median contract: about $35k. A simulated buyer
  offered $40k, about all of its net value at 6% (§5).
- **Market.** Serviceable P1 about $26M (2027) to $98M (2029) central; under $4M low, over $1B high (§6). Every
  multiplier except coverage is an assumption.
- **Path to $100M ARR.** About 1,000 customers at $100k. The central case does not reach it. It needs all of: signed
  budgets of 5–10 per 1,000; customers at 15,000+ agent PRs a quarter; an independent tier at $50k+; and the T5
  expansion into agent spend. Otherwise the likely outcome is a $20–60M acquisition (GP memo §6).

## 9. Brand

**Pick: Mainprise** for the company. **Running Fix** names the quarterly evidence report. All three judges chose this.

- **Screen.** CLEAR in round 2 of `BRAND_CANDIDATES.md`: no company, product, trademark, GitHub, PyPI or domain use
  for Mainprise or Mainprize; the nearest marks (MPRISE, MINDPRISE) are different words. A search screen, not legal
  clearance.
- **Meaning.** Release into freedom on a surety's warrant, revoked if the warrant fails: autonomy granted under a
  signed budget, kept while the control group's bound holds, revoked when it breaks.
- **Running Fix.** CLEAR but generic, so a report name, not a company mark. The agent's "done" is dead reckoning; the
  random holdout is the fix.
- **Fallback.** Assize (CAUTION: pronunciation, .com probably held, dormant GitHub handle) if the founders lead with
  independence. Not Probata (CAUTION, near Probatia, used by both T4 and T5).
- **Risks and next steps.** "Mainprize" misspellings; the word needs a one-line gloss. Before public use: USPTO, EUIPO
  and UKIPO searches for MAINPRISE and MAINPRIZE in classes 9 and 42; WHOIS for mainprise.ai and mainprise.com.

## 10. Deck outline

1. **Mainprise: autonomy for coding agents, on a warrant**
   - AI approvals count toward required reviews (28 Oct 2026).
   - No vendor publishes what its approvals let through.
   - We run the control group.
2. **The agent's word and AI review are weak evidence**
   - "Done" predicted hidden tests at chance (L-D-1).
   - A blind AI reviewer passed about 3 in 10 failures (L-D5-1).
   - Pre-registered: it missed stronger agents' failures more often (L-D8-1; one family, benchmark).
3. **Why now**
   - Copilot, Dash0, Qodo, Claude Approvals and Devin approve PRs (Sep–Nov 2026).
   - Agents started over 40% of GitHub PRs in September.
   - Vendor metrics stop at merge or at "agreement with humans".
4. **What failed (replay, one quarter, exploratory)**
   - A lane left alone drifted (L-E6-1).
   - E6b's exact certifier, on one organisation alone, opened once (L-E8-2).
   - Network records and the pre-review signals tested added no coverage (L-E10-7, `E11_verify.md`).
5. **What held**
   - A random lane sized by reviewed PRs opened in 32 of 32 organisations (L-E10-2).
   - Within budget in expectation in 30 of 32; misses were sudden drift (L-E10-4, L-E10-6).
   - 3.5% at the median at 2.5 per 1,000; 12% pooled at 5.
6. **Product**
   - Day 1: approval ledger and backfill.
   - Day 30: shadow report with each approver's holdout verdicts.
   - Day 90: one live lane and the first Running Fix.
7. **Why not the incumbents**
   - They sell the approval and grade it themselves.
   - We sit across approvers, inside the perimeter, auditor-ready.
   - If they ship a holdout, we ingest it.
8. **Business**
   - $10–15k paid pilot, then $25–60k a year flat.
   - Pays above about 3,600 agent PRs a quarter, if a shipped defect costs under about $1,100.
   - Expansion: randomized agent-configuration trials from agent spend.
9. **Risks, stated first**
   - Small lanes at strict budgets.
   - No mandate or relying party.
   - The method is classical and copyable.
10. **The 90-day test and the ask**
    - 20 buyers, 5 auditors, 2–3 paid shadow pilots, $0 compute.
    - Dated kill criteria (section 12).
    - Seed to turn pilots into a quarter of live lanes.

## 11. 90-day plan (weeks start Monday; $0 compute)

| Week of | Milestone |
|---|---|
| 14 Dec | Fix pitch text against the DD violations. Pre-register the CUSUM replay. List 40 targets at 5,000+ agent PRs a quarter. |
| 21 Dec | CUSUM on dev, then one score on E10's test quarter. Start 30-day revert and fix-forward labels on AIDev (R3). |
| 28 Dec | Compare revert labels with comment escapes. Prototype the approval ledger on the public GitHub API. Draft an AICPA comment letter. |
| 4 Jan | 8 buyer conversations. Auditor question to Schellman and A-LIGN. T5's AIDev power study. |
| 11 Jan | Submit the AICPA letter (due 15 Jan). 8 more conversations. Read E12 if checked. |
| 18 Jan | 20 conversations done. Count AI-approver volume and willingness to sign a written budget. |
| 25 Jan | Pilot proposals out. Package the shadow container. Publish a scores-only D8 note (T3 graft). |
| 1 Feb | Pilot 1 signed and installed; backfill and approval ledger delivered. |
| 8 Feb | 200-PR blind label check at pilot 1. Answers from 5 auditors. |
| 15 Feb | Pilot 2 installed. Pilot 1 label result. |
| 22 Feb | Pilot-signing deadline (23 Feb). Pilot 3 if available. |
| 1 Mar | Pilot 1 day-30 shadow report. Running Fix v1. |
| 8 Mar | Decision memo against every kill criterion. Deck with pilot data. Seed conversations begin. |

## 12. Kill criteria

| # | Test | Kill if | By |
|---|---|---|---|
| K1 | Buyers pay | Fewer than 3 of 20 qualified engineering leaders sign a paid shadow pilot of $10k+ | 23 Feb 2027 |
| K2 | Buyers name a budget | Fewer than 3 of 20 will write a budget in escapes per 1,000. If none accepts 5 or more, drop the venture case and run it as a niche product. | 29 Jan 2027 |
| K3 | Volume exists | Fewer than 5 of 20 run an AI approver on 5,000+ agent PRs a quarter: wait for volume | 29 Jan 2027 |
| K4 | Independence has a buyer | Under 2 of 5 SOC 2 firms would weight an independent re-review, or most say a vendor's holdout suffices: drop the independent tier | 12 Feb 2027 |
| K5 | The label holds | Under 70% precision against blind expert review of 200 partner PRs: drop the certification claim | 12 Mar 2027 |
| K6 | Drift is catchable | CUSUM, tuned on dev, brings neither of E10's two expectation-over organisations within budget on test: shadow and approver rates only, no live lanes | 8 Jan 2027 |
| K7 | An incumbent closes the gap | GitHub or Dash0 ships a holdout with a post-merge escape report before we have 3 paying customers, and 2 of 3 partners call it sufficient: stop the controller | Weekly to 8 Mar 2027 |
| K8 | Grafts | T5 power study: under 25% of owners with 2+ products show a 4-point within-repository difference: drop T5. E12 shows no lead time: drop network claims. | 11 Jan 2027; on E12's check |

## 13. E11: what it had to show, what it showed, and what changes

**What the thesis needed.** H1: the best pre-review signal, chosen on dev, raises pooled coverage 25%+ over the plain
lane in both periods, with lanes still certified (H2).

**The three branches, as planned.**
- **A lot (25%+ gain in both periods).** The product sells risk-stratified lanes, an approver's verdict becomes a
  measurable stratum, and pooled coverage at a strict budget reaches about 8% or more.
- **A little (under 25%).** Strata become a premium feature. Coverage at a strict budget stays near 3.5% at the median
  organisation, and the venture case rests on looser budgets.
- **Not at all.** Sell the budget dial and the evidence, not a risk score. Coverage is set by the buyer's failure rate
  and budget.

**What it showed (`E11_verify.md`, exploratory): not at all.** H1 failed in both periods. The best dev signal,
AI-reviewer silence, gained 0.1% on dev and lost 6.9% on test. No signal beat the plain lane; a random split of the
same shape loses as much, because smaller groups are certified on fewer PRs (may-claim 2, 5). Lanes stayed certified
at 0.90–1.56 escapes per 1,000 (may-claim 3). AI silence added nothing in the 7 organisations where AI review is
common (may-claim 6). Size strata made lanes safer, not larger (may-claim 4).

**How the thesis changes.** The pitch drops "strata raise coverage" and leads with the median 3.5% and the budget
dial. Size strata become an optional safety margin. The venture case rests on K2 (signed budgets of 5+ per 1,000),
on AI-only review spreading and on T5. Only these signals at B 2.5 were tested; a strong, non-deployable split gained
63% (may-not 1). Two candidates remain: an approver's live verdict, which the public data predate, and task
specification (R8). Test: E11's design on pilot data; success is 25%+ more coverage in both halves of a quarter.

## 14. Open risks and questions for the red team

**The three biggest risks.**
1. **Too small to be a company.** The lane is 3.5% of the median organisation's PRs at a strict budget, E11 removed
   the stratification lever, and venture scale needs signed looser budgets, which is untested (K2).
2. **Copyable, with no forced buyer.** The rule fits on a page, GitHub or Dash0 can ship a holdout within a quarter,
   and no auditor, insurer or regulator asks for independent evidence (ledger §4 item 20).
3. **The evidence is replay on a proxy.** The label is review comments, about 67% genuine at best, with no post-merge
   outcome; the quarter was reused; behaviour may change once review is really skipped; no faster drift detector is
   proven.

**Questions for the red team.**
- Will a VP of Engineering sign "we accept 2.5–5 shipped, reviewer-catchable failures per 1,000 agent PRs"?
- Is a 3.5% lane worth a procurement cycle when a 5% random re-review is a sprint for the buyer?
- What does a shipped defect cost at a pilot? Above about $1,100 the lane destroys value.
- Does the approval ledger sell alone? Would Dash0 or GitHub partner rather than build?
- What survives if E12 and the CUSUM replay both fail?

## 15. Appendix

**Judges' scores.** GP and MOAT totals are out of 10. DD's total is out of 100.

| Thesis | GP fund. | GP total | MOAT copy safety | MOAT total | DD evidence | DD total | Judges' verdict |
|---|---|---|---|---|---|---|---|
| T1 Certified autonomy | 6 | 5.8 | 3 | 5.2 | 7 | 57 | Winner (3 of 3) |
| T2 Auditor of approvers | 5 | 5.2 | 5 | 4.9 | 6 | 50 | Graft into T1 |
| T5 Randomized agent trials | 5 | 5.1 | 3 | 4.4 | 4 | 47.5 | Expansion, gated on power study |
| T4 Regression radar | 3 | 4.35 | 3 | 3.7 | 3 | 39 | Tighten-only add-on, gated on E12 |
| T3 Verified failure data | 2 | 3.35 | 2 | 3.2 | 4 | 34 | Credibility artifact only |

**Grafts from each runner-up.**
- **T2.** Approval ledger with provenance; per-approver false-approval rates in holdouts, cumulative, never monthly
  (`E8_verify.md` may-not 7); deep verification of audited and disputed PRs only, priced above $210; the COSO-mapped
  pack with a CPA partner; the auditor kill question (K4).
- **T5.** Randomized agent, model or effort trials on the same randomizer, scored on cost per merged PR with no
  follow-up fix, never AI grades; sold from agent spend; gated on the power study (K8).
- **T4.** A tighten-only cross-customer alarm and a free public bulletin; gated on E12 and the within-repository Codex
  test (L-E4-5 is SINGLE-RUN and may be user mix).
- **T3.** A scores-only D8-style study with several reviewer families, as research marketing. A sealed escape set only
  later, from consented holdout escapes. AI-silent PRs are never "approver-passed" (`E9_verify.md` may-not 1).

Sources for the 2026-12-10 web checks (search summaries only):
[Rootly](https://rootly.com/blog/when-should-ai-be-allowed-to-approve-a-pull-request),
[Vercel](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review),
[Meta RADAR preprint](https://arxiv.org/abs/2605.30208),
[Dash0 AutoMerge GA](https://www.dash0.com/changelog/automerge-is-generally-available),
[Dash0 Agent0 replay](https://www.dash0.com/changelog/agent0-can-now-test-an-automerge-change-before-you-apply-it),
[GitHub Copilot approvals preview](https://github.blog/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests).
