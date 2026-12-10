# GP memo: five theses on audited autonomy for coding agents

*Role-play: an AI agent in this program wrote this from the seat described below. It is not the view of any real person, investor, buyer or company.*

*Written 2026-12-10 from the point of view of a general partner whose fund backs companies in evals, RL environments,
data labs and AI code review. Inputs: the five candidate theses in `research/thesis/candidates/`, `research/RESULTS.md`,
`research/thesis/EVIDENCE_LEDGER.md` (as of 2026-12-10, with E8–E10 rows), the audits in
`research/studies/E_agent_prs_in_the_wild/audits/`, `research/ideation/synthesis/AUDIT_DIGEST.md`, landscape notes 00,
06, 12–17, `research/thesis/ECONOMICS.md` and `research/thesis/BRAND_CANDIDATES.md`. Three free web searches on
2026-12-10 checked competitor offers. Evidence citations use ledger row IDs or audit files. All replay results are
exploratory.*

## 1. Verdict in five lines

1. **Winner: T1, certified autonomy.** Its pitch is that every AI-approval lane should run as a randomized rollout,
   sized and revoked by the organisation's own still-reviewed PRs. I would take a partner meeting. I would not issue
   a term sheet on today's evidence.
2. **T2 is not a separate company.** Fold its independence, its approval ledger and its evidence pack into T1 as the
   second product.
3. **T5 is the best expansion.** The same randomization engine moves into agent-spend budgets, a larger budget line
   than compliance.
4. **T4 is a network layer, and only if E12 says so.** T3 is a side line, and it sits in the data-lab space my
   partners already call saturated.
5. **No thesis shows a believable path to $100M ARR on the repository's own central numbers.** T1 gets there only if
   three things hold, each with a dated test (section 6).

## 2. How I scored

Each dimension is scored from 1 to 10, where 10 is best. For copy_safety, 10 means hard for an incumbent to copy.

| Dimension | Weight | Why this weight |
|---|---|---|
| Fundability (would I take the meeting, would my partners back it) | 20% | The question the founders asked |
| Wedge (sharp, and different from what my portfolio does) | 15% | The VCs' stated objection |
| Frontier (holds a result incumbents do not have) | 15% | The founders' only asset |
| Moat | 10% | |
| Evidence (strength and honesty, within the audits' may-claim lists) | 10% | |
| Copy safety | 10% | |
| Market (budget line, ACV, path to $100M ARR) | 10% | |
| Founder fit (two technical founders, $0, strong research) | 10% | |

Total = weighted mean, out of 10.

| | Fundability | Wedge | Frontier | Moat | Evidence | Copy safety | Market | Founder fit | **Total** | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| **T1** certified autonomy | 6 | 7 | 7 | 3 | 7 | 3 | 4 | 8 | **5.80** | Partner meeting, conditional |
| **T2** auditor of approvers | 5 | 6 | 6 | 4 | 6 | 5 | 3 | 6 | **5.20** | Fold into T1 |
| **T5** randomized agent trials | 5 | 6 | 6 | 3 | 4 | 3 | 6 | 7 | **5.10** | Expansion of T1; revisit after the power study |
| **T4** regression radar | 3 | 5 | 6 | 5 | 3 | 4 | 2 | 7 | **4.35** | Pass standalone; network layer if E12 passes |
| **T3** verified failure data | 2 | 4 | 5 | 2 | 4 | 2 | 2 | 6 | **3.35** | Pass |

## 3. Each thesis, as I would argue it in the Monday meeting

### T1: certified autonomy (Mainprise). Partner meeting, conditional.

**Is the wedge sharp, and different from my portfolio?** Yes. It is the sharpest of the five.
- My eval and judge companies grade outputs by reading them. D8 is pre-registered and shows that reading-based
  review misses more failures as agents get stronger: +0.069 in rated pass probability for a strong agent's failure,
  p<0.001 (L-D8-1).
- My code-review companies sell the approval. T1 measures what the approval lets through, with a control group the
  approver does not choose.
- No approver vendor publishes a post-merge escape rate (note 15, summary item 3). Two December searches found no
  product running a random holdout of live approvals. Dash0's own docs grade decisions only in dry run, against
  "agreement with humans".

**Frontier.** The replay record of designs that failed is real, and none of my companies has it.
- A risk-selected certificate run on one organisation's PRs opened once in a quarter (L-E8-2).
- A network-certified lane held its own budget in only 2 of the 13 organisations where it was material (L-E8-4).
- Inside an organisation, the network lane was no better than a random lane of the same size (L-E8-5).
- A random lane sized by the reviewed PRs opened in all 32 large organisations. It stayed within budget in
  expectation in 30 of 32, against 22 for the network lane (L-E10-2, L-E10-4).
- Lane PRs failed at 0.98–0.99 times the control rate (L-E10-5).

That is a design result, not a data asset. The math fits on a page.

**$100M ARR.** Not on the central case. The serviceable market is about $26M in 2027 and $98M in 2029 (ECONOMICS §6,
built on assumptions). At $25–60k ACV, $100M ARR needs roughly 1,700–4,000 customers. ECONOMICS puts about 1,500
organisations at 5,000+ agent PRs a quarter (central, assumption). Section 6 gives the only path I believe.

**Why now holds.**
- Copilot approvals count toward required reviews since 28 Oct 2026.
- Claude Approvals beta (23 Nov), Dash0 AutoMerge GA (18 Nov), Devin Autoapprover, Qodo, CodeRabbit and gitStream all
  approve.
- Agents started over 40% of GitHub PRs in September 2026 (note 15).

The approval feature shipped before anyone measured it. That is a real window. It may be a short one.

**Fundable with $0?** Yes, as a research-led seed, if the founders bring one paid shadow pilot. They have run an
unusually honest pre-registration programme. E6b, E8 and E10 were independently re-implemented (`E6b_verify.md`,
`E8_verify.md`, `E10_verify.md`). That is the team signal.

**What T1 gets wrong.** The day-90 arithmetic is wrong (section 5, item 1). It also understates the cost side: the
lane ships failures that a reviewer would have caught.

### T2: independent auditor of approvers (Assize). Fold into T1.

- **For.** It has the right instinct about position. Approvers grade themselves, and 208,145 of 248,641 AI-reviewed
  agent PRs were reviewed by the product that wrote them (note 15, item 8). At one fintech, 27% of gated merges rested
  on an agent's approval cast through a human's account (note 15). The approval ledger is a cheap, concrete feature
  that no gate vendor sells.
- **Against.**
  - The buyer is compliance, with a total budget of about $24–49k (ECONOMICS summary, corrected from $30–50k).
  - There is no mandate. The AICPA draft applies to engagements beginning on or after 31 Dec 2027, and by note 14's
    reading none of its AI points of focus covers AI-approved code.
  - At the central audit price the gross margin is zero (ECONOMICS summary item 5).
  - E9 found no evidence that same-vendor review is softer, and its test cannot see gaps under about 10 points
    (L-E9-7). So independence is a design argument with no measured harm behind it.
- **Verdict.** As the evidence pack and the second SKU of T1, this is good. As a standalone company it is a services
  business waiting for an auditor to ask.

### T5: randomized trials of agent configurations (Probata). Expansion, not the wedge.

- **For.** This has the best budget line of the five: agent spend, not compliance. It reuses the one design that held
  inside an organisation (L-E10-4). Its argument against AI-graded bake-offs is plausible.
- **Against.**
  - **No evidence that configurations differ detectably at a buyer's volume.** Product explains about 6% of variance
    in failure reports (L-E4-1). T5's own arithmetic needs 1,250–2,200 dispatched agent PRs a month.
  - **The D8 argument is an inference.** D8 used one reading-only reviewer. Whether AI-graded replay mis-ranks
    configurations is untested, which T5's own needs-proof table admits.
  - **Crowded and conflicted.** Faros ships replay routing, LaunchDarkly ships AgentControl, OpenAI owns Statsig, and
    Agent HQ sits at GitHub. Experimentation is a crowded category, and the closest owners are conflicted.
- **Verdict.** Run the $0 AIDev power study. If within-repository differences of 4+ points are common among owners
  with 2+ products, this becomes T1's second product, on the same engine.

### T4: cross-customer regression radar (Probata). Pass standalone.

- **For.** It is the only thesis with a true network effect: one organisation cannot see a product-wide shift in
  time (L-E8-2).
- **Against.**
  - It rests on one episode, audit-computed, and a change in Codex's user mix is not ruled out (L-E4-5;
    `E4_skeptic.md` §B4).
  - Inside an organisation, network records add nothing (L-E10-7, L-IMP-14).
  - Avoided losses are about $7K a year per customer on T4's own numbers.
- **E12 decides this.** E12 is pre-registered and has no result yet. It asks the exact question: does a network see a
  regression before one organisation does?
- **Verdict.** If E12 passes, this becomes T1's moat story. If it fails, T1 has no network effect, and the founders
  should say so.

### T3: verified failure data (Merent). Pass.

- **For.** The builder's own verdict is honest: $1–2M a year at best (T3 §10).
- **Against.**
  - The public supply is AI-silent failures from a period before AI approval features existed. Calling them
    "failures that fooled the approver" is not supported (section 5, item 4).
  - AuraOne and Martian sit next to it.
  - My data-lab partners would see it as a feature of companies we already own.
- **Verdict.** Keep the sealed, scores-only escape set as a later R&D product inside T1. It only becomes possible
  once T1's holdouts produce consented escapes with a denominator.

## 4. The winning pitch, with grafts

**One line.** Inside each organisation, AI-approval lanes run as a randomized rollout. The share of agent PRs that
skip review is sized by the failure rate of the PRs that are still reviewed, held to an error budget the buyer signs,
and shrunk automatically on drift. Every approver's escape rate comes out of the same random holdout.

**Grafts, in order of value.**
1. **From T2: independence and the approval ledger.**
   - Record who or what cast each approval, including agent approvals made through human accounts (note 15).
   - Report each approver's false-approval rate inside the random holdout.
   - Map the evidence pack to COSO and the SOC 2 change-management control, as a permission slip rather than the
     payer.
   - Never sell an approval.
2. **From T5: the same engine at dispatch.**
   - Randomize agent, model or effort settings across eligible work.
   - Report cost per merged PR that needed no follow-up fix, never AI grades.
   - This moves the ACV from developer tooling into agent spend. It ships only after the power study passes.
3. **From T4: tighten-only cross-customer alarms.**
   - A product-wide alarm can shrink a lane and can never widen one.
   - Ship only if E12 shows the network fires before the organisation's own guard. A free public bulletin on public
     PRs is cheap distribution in the meantime.
4. **From T1's own plan: a faster drift detector.** E10's misses were sudden drift the 7-day guard never saw
   (L-E10-6). CUSUM on the control group, tuned on dev and scored on test, is the cheapest next experiment.
5. **From T3, later: a sealed escape set.** Built from consented holdout escapes with their denominator, and sold
   scores-only to approver vendors. Never sold as training data.

**Fixes T1 needs before any VC sees it.**
- Correct the day-90 escape arithmetic (section 5, item 1).
- Put the escape-cost break-even on the first economics slide. ECONOMICS summary item 4: value is positive only if
  a shipped failure costs the customer less than about $1,100.
- Pre-register the lane against the strongest free comparator: the smallest-PRs lane, which matched AI silence
  (L-E9-4), and the approver's own risk-selected lane (R5).
- State the floor: nothing holds under about 800 PRs a quarter (`E10_verify.md` may-not 8).
- Describe E6b, E8 and E10 as "pre-registered designs, exploratory results". Do not call them "a pre-registered
  record".

## 5. Evidence violations found

1. **T1 §2, day 90.** "At 10,000 agent PRs a quarter and 3.5% coverage, a 90-day lane holds about 350 PRs and about
   one expected escape."
   - This is wrong by about 15x. The budget and E10's escapes are counted per 1,000 of the organisation's PRs (RESULTS
     E8: "B = 2.5 escapes per 1,000 of its own PRs").
   - At 1.70 per 1,000 (L-E10-2), 10,000 PRs give about 17 expected escapes a quarter. A lane sized to the budget
     allows 25.
   - With about 17 expected escapes, the one-sided Poisson test still has weak power: 0.26 at twice the budget
     (`E10_verify.md` may-not 2). T1's conclusion, that day 90 cannot show the buyer's escape rate, survives. Its
     stated reason does not.
2. **T1 §6, item 1.** "A pre-registered failure record of autonomy designs" reads as confirmatory. Nothing in E6b, E8
   or E10 is confirmatory. The test quarter was used before (ledger §4 item 7; `E10_verify.md` may-not 9;
   `E8_verify.md` may-not 8).
3. **T2 §5, row 9.** The claim column says "Risk-selected certification fails inside one organisation." That is
   broader than `E8_verify.md` may-not 3 allows: the result is specific to this bound's constants. The caveat column
   says so, but a pitch slide would carry the claim column.
4. **T3 title, §1 and §6.** These frame public AI-silent failures as failures that "fooled the approver" or "passed an
   approver". The E9 data predate the approval features, and silence is not approval (RESULTS E9 limits; ledger §4
   item 32). The AI-silent advantage mostly arises after humans engage (`E9_verify.md` may-not 1). T3's evidence row 8
   carries the caveat. The headline does not.
5. **T4 summary and §9.** "E10's two misses were organisation-specific" and "organisation-specific jumps, which caused
   E10's misses". L-E10-6 shows sudden drift, with no decomposition by product. T4's own needs-proof table lists that
   decomposition as untested.
6. **T5 §5, row 8.** "Only a random lane sized by the reviewed PRs held its budget in expectation." E8 and E10 tested
   a handful of designs. `E8_verify.md` may-not 3 forbids claiming that no other single-organisation method can work.
7. **T5 §6, item 2.** "Inside one buyer, records, network thresholds and AI silence fall to chance or near it (L-E8-5,
   L-E9-3)."
   - Records still route about 1.2x inside an organisation (L-E3-2).
   - AI silence before humans engage is −0.49pp with a CI excluding 0 (L-E9-3).
   - E9 is pooled across owners, not measured inside one buyer.
8. **T5 §5, row 2, labelled pitch-safe.** "AI-graded bake-offs flatter the stronger agent's failures." This goes past
   L-D8-1 and L-D8-2: one reading-only reviewer, and no test of configuration rankings. It belongs only in needs-proof,
   where T5 also lists it.
9. **Sourcing, not evidence.** Several dates are absent from the repository's landscape notes and rest on the
   builders' searches:
   - T4: the Sep 2025 postmortem.
   - T5: the Agent HQ date (4 Feb), the a16z–Vals date (13 Aug) and the Faros dates (15 Oct, 24 Nov).
   - Check them before a deck.
10. **Minor.**
    - T1 and T2 quote compliance budgets as "$30–50k". ECONOMICS corrected this to $24–49k.
    - T2 says the ledger is dated 2026-12-09. It now reads 2026-12-10. T2's E8–E10 claims still match the audits.

All five builders correctly kept E11's unverified first run (`results/signal_lanes.json`) out of their evidence.

## 6. The only $100M path I believe, and how to test it in 90 days at $0

T1 becomes venture-scale only if all three of these hold.

1. **Buyers sign budgets of 5–10 escapes per 1,000.** Coverage is about the budget divided by the failure rate:
   12.0% at 5 and 19.0% at 10 (L-E10-8). Stratification is not yet a route.
   - E11 is pending, with no verified result.
   - ECONOMICS reports that an unverified first run found no stratification gain. Until `E11_verify.md` exists, I
     assume budgets are the only lever.
   - **Test:** in 20 buyer conversations, how many will sign a written budget of 5+ per 1,000 for a stratum, knowing
     the lane ships reviewer-catchable failures at that rate? Kill below 3 of 20.
2. **The AI-only lane grows from 0.9% at the median company toward the 12.8% "leading" share (note 15).** The
   controller is worth more as the share of merges that no human touches rises.
   - **Test:** among the 20 conversations, count the organisations running an AI approver on 5,000+ agent PRs a
     quarter. Fewer than 5 means wait.
3. **The same engine sells into agent spend (T5) and gains a network signal (T4).**
   - **Test:** the T5 AIDev power study and E12. If both fail, T1 is a $20–60M acquisition by a gate vendor or an
     engineering-analytics vendor, not a fund-returner. Note 06 lists that as a common exit for this category.

## 7. Killer objections an investment committee will raise

1. **"It skips 3.5% of reviews."**
   - At the strict budget the median organisation's lane is 3.5% (L-E10-2), and high-failure organisations get 1–3%.
   - Net value is about $0.87–1.74 per agent PR at 3–6% coverage (ECONOMICS §3).
   - A $25k fee pays back only above about 3,600–7,200 agent PRs a quarter (ECONOMICS).
2. **"Your lane ships bugs on purpose."**
   - At E10's rates the lane lets through about 1.7 reviewer-reported failures per 1,000 PRs (L-E10-2).
   - Value is positive only if each costs the customer less than about $1,100. No source prices that cost (ECONOMICS
     summary item 4).
3. **"Dash0 or GitHub ships a holdout toggle next quarter."**
   - Note 15 calls it "weeks of work" for Dash0.
   - Anthropic already samples its own approvals in-house (note 14).
   - A December search summary says Vercel already ran a reviewed control group for low-risk PRs itself. That is
     unverified: the page has returned 404 before (note 15).
   - The rule fits on a page, and one large organisation can run it alone (L-E10-2).
4. **"Where is the moat?"**
   - Network records add nothing inside an organisation (L-E10-7, L-IMP-14).
   - Independence has no measured harm behind it (L-E9-7).
   - Holdout labels accumulate only with customers, and none exist.
   - E12, the one network-effect test, has no result.
5. **"Who is forced to buy?"** No auditor, insurer or regulator asks for this evidence (ledger §4 item 20). The AICPA
   draft would apply from engagements beginning 31 Dec 2027, and by note 14's reading none of its AI points of focus
   covers AI-approved code.
6. **"Is the evidence real?"**
   - It is replay on public repositories.
   - The failure label is review comments, about 67% genuine (ledger §4 item 2).
   - No post-merge outcome has been measured.
   - The test quarter was reused.
   - Behaviour may change once review is really skipped (ledger §4 items 1, 6, 7, 13).
7. **"Two organisations of 32 broke it in expectation, six in realized escapes."** The drift guard stayed at 1.0
   while one organisation went from 0.2% to 10.9% (`E10_verify.md` may-not 1 and 7). A faster detector is untested.
8. **"The market is the whole market."** $100M ARR at $25–60k needs more customers than the central 2029 serviceable
   market holds (ECONOMICS §6). That market spans about 1,000x between the low and high cases.
9. **"Small customers are out."** Nothing holds under about 800 PRs a quarter (`E10_verify.md` may-not 8). The
   product needs 5,000+ agent PRs a quarter, so the early customer list is a few hundred organisations.

## 8. Brand

**Pick: Mainprise** for the company, with **Running Fix** as the name of the recurring evidence report.

- **Screen.** Mainprise is CLEAR in round 2 of `BRAND_CANDIDATES.md`. No company, product, trademark, GitHub, PyPI or
  domain use was found. This is not legal clearance.
- **Story.** Mainprise is release into freedom on a surety's warrant, revocable if the warrant fails. That is T1:
  autonomy granted under a signed budget and revoked by the control group.
- **Against Assize.** Assize (CAUTION, minor) suits an outside authority sitting in judgement. That fits T2's auditor
  framing, which I folded in. The winner's buyer is a VP of Engineering, who buys a controller, not a court.
- **Against Probata.** Probata is CAUTION, is phonetically close to Probatia, and was used by two other theses.
- **Running Fix.** It is CLEAR but generic, so it works as a product or report name rather than a company mark. Its
  metaphor fits: the agent's "done" is dead reckoning that drifts, and the holdout is the fix.
- **Risks.** People will spell it "Mainprize", and the word needs one line of explanation.
- **Next step.** USPTO, EUIPO and UKIPO searches for MAINPRISE and MAINPRIZE in classes 9 and 42, plus WHOIS for
  mainprise.ai and mainprise.com, before any public use.

## 9. Needs proof (for the winner)

| Claim the pitch wants | Experiment that would show it |
|---|---|
| Pre-review strata raise coverage | E11 H1/H2 with an independent check (`E11_verify.md`) |
| A faster detector catches sudden drift | CUSUM on the control group against the 7-day guard, tuned on dev, scored on E10 test |
| A network fires before the organisation's own guard | E12 as pre-registered |
| Comment-based escapes track real defects | 30-day reverts and fix-forwards on merged AIDev agent PRs; a 200-PR blind expert check per partner (R3) |
| Buyers sign loose budgets and accept random designation | 20 engineering leaders; at least 3 paid shadow pilots at $10–15k (R1, R15) |
| The holdout measures approver false-approval rates usefully | Per-approver escape rates inside random holdouts at 3+ customers |
| Agent configurations differ detectably (T5 graft) | AIDev within-repository power study, then two advisory trials |
| Behaviour does not change once review is skipped | Live lane against shadow failure rates at one partner |

Sources for the web checks (accessed 2026-12-10, search summaries only):
[Dash0 AutoMerge docs](https://www.dash0.com/docs/dash0/darkplane/automerge/recommendations),
[Vercel blog](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review),
[GitHub, 60 million Copilot code reviews](https://github.blog/ai-and-ml/github-copilot/60-million-copilot-code-reviews-and-counting/),
[CSA research note on the SOC 2 AI gap](https://labs.cloudsecurityalliance.org/research/csa-research-note-soc2-ai-controls-gap-20260830-csa-styled/).
