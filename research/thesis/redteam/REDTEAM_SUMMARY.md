# Red team summary: Mainprise, then framed as certified autonomy

*Role-play: AI agents in this program wrote the five seats summarised below. None is the view of a real person, investor, buyer or company.*

*2026-12-10. Seats: GP who passed (GP), statistician (ST), VP Engineering buyer (VP), incumbent PM (PM), data-lab
partner (DL). E12 and E13 results are not assumed.*

## 1. Verdict

The thesis does not survive as pitched. Four of five seats found the same gap independently. E10 tested a random lane
that ignores any approver (L-E10-5). The pitch sells a controller on AI approvals to buyers who already run AI-only
lanes of 19–58% (note 15 §4). At a strict budget it would cap those lanes at 3.5% (L-E10-2). An approver's own lane is
selected, not random, and a 10% holdout cannot certify a 40% lane at B 2.5 (ST 5). "Certified" is also weaker than
written. Corrected for recall of 0.31, E10's 1.70 escapes per 1,000 becomes about 3.2 against a budget of 2.5 (ST 1).

What survives is the measurement layer. It is a randomized holdout on the AI-approval lane the buyer already runs,
plus the provenance ledger. It reports estimates with intervals, not certificates. The skip lane becomes an option.

**Single biggest change:** sell an estimate, in post-merge units, of what the buyer's existing AI approvals let
through. Stop selling a certificate for a new 3.5% lane in comment-label units.

## 2. Attacks, deduplicated and ranked

| # | Attack | Seats | Severity | Answered by | Change |
|---|---|---|---|---|---|
| 1 | Evidence tests a random lane; product sells control of AI approvals. An approver lane is selected; at B 2.5 a 400-PR holdout with zero failures bounds at 0.75%, above the 0.69% required. | GP, VP, PM, ST | Fatal | Existing evidence confirms it (L-E10-5; `E9_verify.md` may-not 1; L-E8-2). X1. Pilots. | Measure the existing approver lane; estimates, not certificates. |
| 2 | It shrinks lanes buyers already run (Intercom 19.2%, Dash0 46%, Vercel 58% unverified) to 3.5–12%. GitHub will not co-sell it. | GP, VP, PM | Fatal to headline | Existing: L-E10-2, L-E10-8, note 15 §4. Reframe; X1. | "Evidence to keep, scope or widen your lane." |
| 3 | The budget is in label units: precision 0.59, recall 0.31. K5 tests only precision. 66 of 150 confirmed defects were CI failures that CI may still catch. | ST, VP, GP, PM | Serious | $0: X2, X3. Pilot K5 with recall. | Budget in 30-day reverts, fix-forwards, linked incidents. |
| 4 | The median organisation breaks even at $597–677 per escape (VP). The buyer's estimated cost is about $1,550, or $870 without CI-catchable defects. | GP, VP | Serious | $0: X6. Pilots price defects. | Per-organisation break-even on the slide. |
| 5 | The guarantee holds in expectation only. The bound lags 14–70 days. The Poisson check cannot run live. A customer has about a 56% chance of at least one over-budget quarter a year. | ST, VP | Serious | $0: X5 (includes K6). | "Expected escapes ≤ B, with an interval"; anytime-valid accounting on the concurrent control. |
| 6 | Compliance holds the budget and is advised to keep humans ([Dash0](https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance), [Vanta thread](https://community.vanta.com/x/grc/nwnr9uwkwu1y/ai-only-code-reviews-and-soc-2-change-management-e)). CISO and counsel refuse. Signable groups are under 800 PRs a quarter. | GP, VP | Serious | Customers (K2 with co-signers); X9. | Offer a dollars-for-hours trade. |
| 7 | Copyable: GitHub in 20–28 engineer-weeks, Dash0 in weeks. A buyer builds it for about $16k or waits for a free holdout. | PM, GP, VP | Serious | Existing: MOAT §3.1, note 15 §7. Customers. | Publish the rule. Charge for provenance, cross-customer comparison and attestation. |
| 8 | In a randomized holdout the customer's reviewers grade and the log can be re-performed. So independence matters only for attestation, cross-customer data and other SCMs. | PM, GP | Serious | Existing: L-E9-7, ledger §4 item 20. K4 asked sharply; X9. | Claim independence only where a relying party asks. |
| 9 | The market is unmeasured: $26–98M central, a 1,000x spread; 32 of 11,097 owners at 500+ agent PRs a quarter. | GP, DL | Serious | Customers (K3, named list of 40). | Show measured volume beside the model. |
| 10 | A live lane is not read-only. It needs `checks:write` and an approval that counts toward required reviews, both platform controls with no approval API. | PM | Serious | $0 spike in a free GitHub organisation. | State the dependency in §3. |
| 11 | Replay misses re-roll gaming, looser authoring and interference; one quarter hosted 40+ designs. | ST, GP | Serious | X7. Pilots. | Committed-hash assignment; pooled ITT. |
| 12 | E11's null is partly an artifact of summed per-stratum bounds: a random split lost 24.6%. | ST | Serious | $0: X8. | §13: "not under per-stratum bounds". |
| 13 | Why now favours incumbents: Copilot approvals default off; the AICPA draft starts 31 Dec 2027. | GP | Serious | Customers; $0 desk count. | Add to §2. |
| 14 | No network effect; a positive E12 helps GitHub more. | GP, DL, PM | Minor | L-E8-5, L-E10-7; E12. | Keep "no network effect". |
| 15 | No lab-grade data: 16–29 usable tasks a year (ECONOMICS §7 central case $0.13M). R7 bars ownership. | DL | Fatal for that fund; minor here | Existing: ECONOMICS §7, note 16. | "Processor only, no training, no resale." |
| 16 | D8 rests on one reviewer family (fooled gap not significant without it). | DL | Minor | X12. | Caveat slide 2. |
| 17 | A gate-vendor exit or a data line ends independence. | GP, DL | Minor | Reframe. | Name GRC or audit acquirers. |
| 18 | The platform can fix provenance at source. | PM | Minor | Customers; X11. | Ledger is a hook, not a moat. |

## 3. $0 experiments to run next

**X1. Approver-lane arithmetic** (ST 5, GP 1, VP 1, PM 3)
- *Hypothesis:* a strict budget can certify a realistic AI-approval lane from a holdout of 10% or less.
- *Data:* `data/cache/E/e4_features.parquet`, E9's AI-reviewer fields, `results/randomized_lanes.json`.
- *Design:* For each of the 32 focal organisations, treat "AI silent before any human" as a stand-in approver. Size
  its lane at 20%, 40% and 60%, and report escapes per 1,000 total PRs. Compute the Clopper–Pearson holdout share
  needed to certify at B 2.5, 5 and 10. Compare with the share that gets no human feedback today. Silence is not
  approval (`E9_verify.md` may-not 1).
- *Reading:* Fewer than 8 of 32 certify a 20% lane at B 5 with a holdout of 10% or less: drop "certified" for
  approver lanes. 16 or more: keep it as a tier. Stand-in lanes over 5 per 1,000: strict budgets mean rollback.

**X2. Recall-corrected escapes** (ST 1)
- *Hypothesis:* in blind-label units, E10 stays within B 2.5.
- *Data:* `studies/E_agent_prs_in_the_wild/results/annotation_validation.json` (400 PRs), `randomized_lanes.json`.
- *Design:* Compute precision and recall for both labels, with bootstrap intervals. Restate escapes as label escapes ×
  precision ÷ recall.
- *Reading:* Corrected pooled escapes above 2.5: delete "within budget" everywhere. 2.5 or below: keep it, with the
  interval.

**X3. Post-merge labels on AIDev** (GP, VP, PM, ST; planned as R3)
- *Hypothesis:* comment escapes track 30-day reverts and fix-forwards.
- *Data:* AIDev merged agent PRs and public commit history.
- *Design:* Label reverts and fix-forwards on the same files within 30 days. Report their overlap with E10's lane
  escapes. Re-run E10 without CI-only reports. Report outcome base rates for the ITT power calculation.
- *Reading:* Under 30% overlap, or coverage moving over 30%: switch the unit to outcomes. 50%+: keep comments as a
  proxy.

**X4. E13 (existing, running).** As pre-registered in `thesis/E13_PREREG.md`. If K8 fails, T5 and wedge B are dead.
If it passes, wedge B becomes the venture story.

**X5. Drift and live-estimator replay** (ST 2, 3 and 8; VP 6; includes K6)
- *Hypothesis:* a bound and an estimator that a live system can compute hold B.
- *Data:* `e4_features.parquet`, `randomized_lanes.json`, public release dates.
- *Design:* Walk forward over 14-day checkpoints from spring 2025 to March 2026, and count how often the next
  period's rate exceeds U_t. Score the control-based escape estimate against realized escapes over 50 draws. Replay
  anytime-valid accounting, CUSUM and a 14-day close after each release.
- *Reading:* Exceedance over 10%: sell only "expected ≤ B". Success: median coverage of at least 4.4%, at most 2
  organisations over in expectation and at most 6 realized. If nodetool-ai and vm0-ai are not brought within budget,
  K6 fires: no live lanes.

**X6. Per-organisation break-even** (VP 2)
- *Hypothesis:* the median buyer's break-even beats a plausible defect cost.
- *Data:* `randomized_lanes.json`.
- *Design:* For each organisation, divide $29 × coverage × PRs by realized escapes. Report the median and the share
  under $1,000.
- *Reading:* A median under $870: the strict skip lane loses money for the median buyer. Over $1,500: it survives as
  an option.

**X7. Held-out quarter, April–November 2026** (ST 7)
- *Hypothesis:* frozen R-ALL holds on unseen data.
- *Data:* public agent PRs via the free GitHub API; frozen regex label.
- *Design:* Freeze R-ALL and B 2.5, pre-register, and run once.
- *Reading:* Within budget in 28+ of 32 organisations gives the first confirmatory claim. Under 24: drop slide 5.

**X8. E11 joint-bound rerun** (ST 6)
- *Hypothesis:* size strata gain coverage under one bound.
- *Data:* `data/cache/E/e11_signals.parquet`, `e11_pairs.parquet`.
- *Design:* Rerun S1, S2 and S6 on the same draws with one Fay–Feuer bound on the weighted sum. The random-split
  placebo must lose about 0%.
- *Reading:* +25% in both halves reopens §13. Otherwise the null stands.

**X9. Market-structure counts** (PM 2, VP 4). Count organisations with 2+ AI review products at 50+ PRs each a
quarter, and docs, tests or tools groups at 800+ agent PRs. Under 5 of 32 multi-approver: drop "cross-vendor". Under 5
signable groups: no certifiable lane buyers would sign.

**X10. E12 (existing, running).** As pre-registered, plus: how many organisations before a lead time appears? None:
drop network claims. Hundreds: it is the platform's asset.

**X11. Provenance prototype** (VP 5; planned). Share of public approvals with an ambiguous actor. Near zero: the Day 1
hook is unproven before a pilot.

**X12. Verifier checks** (DL 2–5). D8 near-miss regression and related checks. They decide only wedge C.

## 4. Better wedges proposed

**A. Measure the approval lane the buyer already runs.** Proposed by VP, with PM's approval-enablement variant and
ST's "measured value of review".
- *For:* It matches lanes that exist (19–58%). It reports estimates, which clears ST 1 and ST 5. It grows approver
  usage, so vendors can refer customers. No vendor found offers a randomized holdout with post-merge outcomes (note 15
  §1, §5; VP's searches of 10 Dec 2026).
- *Against:* It is as copyable as T1 (PM 1). Power is thin: a 5% holdout of a 30% lane gives about 180 PRs a quarter.
- *Decision:* **Adopt as the wedge.** It beats T1 on evidence and buyer fit. It is only partly frontier and is not
  defensible alone.

**B. A neutral randomized-trial layer for agent spend** (GP; this is T5).
- *For:* The budget is larger ($1–1.5M a year by VP's estimate). Neutrality has a reason, because the buyer is choosing
  between vendors. Nobody signs a failure count. It reuses a randomizer that balanced in replay (L-E10-5). No
  portfolio company in the four spaces randomizes dispatch across vendors.
- *Against:* Product explains about 6% of variance (L-E4-1). Statsig, LaunchDarkly and Faros are adjacent.
- *Decision:* **Best fit for the brief, but gated.** If E13 passes, pitch B to VCs, with A as the entry. If E13 fails,
  drop B.

**C. Outcome-graded verifier stress tests** (DL).
- *For:* It is frontier-relevant, needs no customer code, and lab eval contracts run $251K–3.05M (2 points, note 16 §3).
- *Against:* It re-enters the saturated eval space, where Martian, GitHub, Scale or Arena could copy it in weeks. It
  needs compute. D8 has one reviewer family.
- *Decision:* **Reject as the company.** Keep it as a scores-only research note.

## 5. Customer questions that only conversations can answer

1. What share of your agent PRs merge on an AI approval alone? *Kill:* fewer than 5 of 20 run an AI-only lane at 5,000+
   agent PRs a quarter.
2. If AI-approved PRs failed after merge at X% against Y% for reviewed PRs, what would you change? *Kill:* most say
   nothing.
3. Will you, your CISO and counsel co-sign a tolerance in any unit? *Kill:* none at 5+ per 1,000, and none accepts a
   dollars-for-hours trade.
4. Which outcomes do you track, and what does a shipped defect cost? *Kill:* the cost is above X6's break-even and no
   outcome is tracked.
5. Would you build the holdout yourself? *Kill:* most would, and none values provenance, cross-vendor data or
   attestation.
6. (Auditors) Would a vendor-run holdout with an exportable log and seed suffice? *Kill:* 3 of 5 say yes.
7. (Auditors) Can AI-approved changes with this evidence pass change-management testing? *Kill:* all 5 say no.
8. How many AI approvers and SCMs do you run? *Kill:* fewer than 5 of 20 run two or more.
9. (GitHub, Dash0) Would you expose holdout assignments through an API? *Kill:* both refuse and ship their own
   post-merge report.
10. Who owns agent spend, and would they randomize dispatch? *Kill:* no single owner, or under $250k a year.

## 6. Edits to SYNTHESIS.md

1. §1 sentence: "...buy a randomized holdout that measures what their AI approvals let through, in post-merge
   outcomes, with an interval; a budgeted skip lane is optional." (Attacks 1, 2)
2. §1 and §4 row 10: add "in comment-label units; about 3.2 per 1,000 after recall correction (pending X2)". (3)
3. §4 row 10: add "realized, about a 56% chance of an over-budget quarter a year". (5)
4. §3 Day 30/90: approver results are "estimates with intervals; a strict budget cannot certify a 40% lane from a
   10% holdout". (1)
5. §3 Shape: state that a live lane needs `checks:write` and a counting approval. (10)
6. §3 and R3: budgets in 30-day reverts, fix-forwards and linked Sev2+ incidents. (3)
7. §8: replace the pooled $900–1,100 with X6's median; cite the buyer's $1,550 ($870 excluding CI-catchable). (4)
8. §6 and §7: limit independence to attestation, cross-customer data and other SCMs; "cross-vendor" waits on X9. (8)
9. §2: add Copilot's off-by-default approvals, the AICPA start date and Dash0's human-approval guidance. (6, 13)
10. §13: "not at all" becomes "not under per-stratum bounds; X8 pending". (12)
11. §12: K5 also kills on recall. Sharpen K4 to vendor-run holdouts. K7 becomes the integration plan. Add K9 = X1.
    (1, 3, 7, 8)
12. §4 Needs proof: committed-hash assignment, re-roll rate under 2%, a pooled ITT, and X7. (11)
13. §8 and R7: add "processor only, no training, no resale". (15, 17)
14. §10 slide 2: add D8's own-family caveat. (16)
15. §8: add "32 of 11,097 owners at 500+ agent PRs a quarter"; E13 gates a venture case over a $20–60M outcome.
    (9; wedge B)
