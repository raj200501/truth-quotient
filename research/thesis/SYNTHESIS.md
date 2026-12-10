# Synthesis: the thesis to pitch

*Note: this is the pre-red-team synthesis with the red team's 15 edits (`redteam/REDTEAM_SUMMARY.md` §6) applied,
each updated by the results that landed after the red team: E7b, E12, E13, E14 (parts A and B) and D9. E15 is
pre-registered and has not been run. The pitch is `FINAL_THESIS.md`. Where this file and `research/RESULTS.md`
differ, RESULTS.md and the audits it cites govern.*

*Written 2026-12-10 from the five theses, the three judges' memos, `EVIDENCE_LEDGER.md` (as of 2026-12-10), the
Study E audits (including `E11_verify.md`, which appeared during writing), `ECONOMICS.md`, `BRAND_CANDIDATES.md` and
landscape notes 12, 14 and 15; revised the same day after the red team. All replay results are exploratory.
"Failure" means a human reported one in review; no post-merge defect has been measured (ledger §4 item 1; E15 would
be the first check). Economic figures are unchecked `ECONOMICS.md` assumptions (ledger §5.4). Two free web searches
checked competitors. No money spent. There are no customer pilots and no revenue. The red-team seats and judging
memos cited here are internal role-play by AI agents in this program, not interviews with buyers or investors.*

**Judges' decision: T1 merged with T2's independence features.** T1 (judged under the name "certified autonomy", a
word now retired: L-E14-2, L-E14-11) is the only thesis whose core claim sits inside an audit's may-claim list
(`E10_verify.md` may-claim 2, 5, 6, 8), so it alone passes the DD gate cleanly, and it has the GP's highest
fundability (6). Its weakness is the MOAT judge's copy safety (3). T2 scores higher there (5), because an approver
vendor cannot credibly grade itself, but fails as a company: no mandate, a $24–49k compliance budget, no gross margin
at the central audit cost. So T2's copy-resistant part is grafted onto T1's buyer and evidence, as all three judges
proposed. T5, T4 and T3 became gated options.

**Since the judges wrote,** E11 gained an independent check (`E11_verify.md`): no signal known before review raised
the lane's coverage under the budget. The thesis therefore sells the budget dial, not a risk score (section 13).

**Since the red team** (`REDTEAM_SUMMARY.md` §1, §4). The thesis did not survive as pitched. E10 tested a random lane
that ignores any approver (L-E10-5), while buyers already run AI-approval lanes of 19% to over 60% of PRs (note 15 §4;
Vercel's 58% is unverified and Customer.io's figure undated). What survives is a measurement layer.
- **Wedge A, the entry:** measure the AI-approval lane the buyer already runs, with a random holdout and an approval
  ledger, and report estimates with intervals.
- **Wedge B, the venture story:** a neutral randomized-trial layer for agent spend. The red team gated it on E13. E13
  passed by its registered rules (L-E13-1), narrowly and mostly on merge rate, so B is the venture story and A the
  entry. T4 is dropped (E12, section 7). T3 stays a credibility artifact.
- Later results changed the wording throughout: no "certified" for approver lanes (L-E14-2); "within budget" only
  with its unit (L-E14-5); only expected escapes can be promised (L-E14-11); no network claims (L-E12-3); no claim
  that AI judges cannot rank agents (L-D9-1); no claim that buyers already run several vendors' AI reviewers
  (L-E14-7).

## 1. The thesis

**One sentence.** Engineering leaders who let AI approve agent PRs buy a randomized holdout that measures what their
AI approvals let through, in post-merge outcomes, with an interval; a randomized fast lane sized to an expected escape
budget is optional. Until E15 runs, every research number in this file is in comment-label units, not post-merge
outcomes (section 3, Units).

**One paragraph.** Since 28 Oct 2026, Copilot's approval can count toward required reviews (off by default), and
Dash0, Qodo, CodeRabbit, Devin and Claude Approvals approve too. We found no vendor that publishes a post-merge escape
rate for its own approvals, and no product that runs a random holdout of live approvals (searches of 9–10 Dec 2026;
note 15 §1, §5). Mainprise sits beside whichever approvers a customer runs. It records who or what cast each approval.
It sends a verifiable random share of the
AI-approved PRs to a human audit, which estimates what the lane lets through, per 1,000 lane PRs, with an interval and
in stated units. It never calls an approver lane certified: in replay, no large organisation could hold a stand-in
approver lane of 20% of PRs under 5 escapes per 1,000 of its agent PRs with a holdout of 10% or less (L-E14-2). A
quarterly report, Running Fix, goes to the owner of the change-management control and the auditor. Optionally,
Mainprise sizes a randomized fast lane to an expected escape budget the buyer signs, with a live estimate and an
always-valid interval (L-E14-11). In replay of public data such a lane opened in all 32 large organisations and kept
expected escapes within budget, in comment-label units, in 30 (L-E10-4). In defect units its pooled 1.70 escapes per
1,000 PRs are about 2.3 (bugs and failing tests) to 3.3 (any reported defect), against a budget of 2.5 (L-E14-5). It
is small: 3.5% of PRs at the median organisation at a strict budget (L-E10-2). For a typical organisation it breaks
even only if an escaped defect costs less than about $500–1,000, a coin flip (L-E14-6). It grows only if buyers sign
looser budgets, AI-only review spreads and the same randomizer sells into agent spend.

**The venture story (wedge B).** The same randomizer assigns agent work between agent products, models or effort
settings and grades each arm by outcomes, such as merged with no follow-up fix. It is sold from agent spend.
- Agent products differ inside organisations. In all six public organisations that run two agent products at scale,
  the products' merge rates differed by at least 4 points inside the same repositories. The products were not
  randomly assigned, so these are not causal agent effects (L-E13-2).
- Agents' self-reports cannot rank them. In bake-offs of 25–100 fresh tasks, picking the better of two systems by
  their own test receipts was wrong about half the time, even 10 points apart; hidden tests were wrong 15–19% of the
  time (L-E13-5). Picking by completion claims was wrong about 4 times in 10, against 2–3 in 10 for hidden tests on the
  same pairs (L-E13-6).
- A blind AI judge is not the gap. Under the pre-registered rule, a blind frontier AI judge ranked 14 Study D systems
  about as well as hidden tests: at 50 tasks per bake-off it picked the worse system in 23.5% of non-tie pairs,
  against 13.4% for hidden tests on the same runs. The 10.1-point excess is not distinguishable from zero
  (task-bootstrap 95% CI −3.0 to +21.1 points); the test did not show the two equal (L-D9-1). Reviews were not blind
  to harness class.
- So B is argued on production, where hidden tests do not exist, and on independence: a buyer choosing between
  vendors should not have one vendor's model grade them. It is not argued on AI judges failing.
- Limits: only six public organisations qualified, and a quarter-long 50/50 trial at their volumes detects about a
  5-point difference in merge rate, not 3 (L-E13-4).

## 2. Why this is not what the saturated field is doing

| Space | Portfolio companies (backers, note 12) | What they do |
|---|---|---|
| Evals, judges | Braintrust (a16z, Greylock, ICONIQ, Elad Gil), Judgment Labs, Raindrop, Patronus (Lightspeed), Arena (a16z, Felicis, Khosla, Kleiner), LangChain (Benchmark, Sequoia, Amplify), HUD (YC) | Grade outputs, mostly by reading, per customer or on their own traffic |
| Data labs, RL environments | Mercor (Felicis, General Catalyst), Scale (Index, Accel), Applied Compute (Kleiner), Prime Intellect (Founders Fund, Radical) | Train agents, not govern what they ship |
| Safety, assurance | AIUC (NFDG), Goodfire (Menlo) | Quarterly vendor certification; model internals |
| AI code review | Dash0 (Balderton), CodeRabbit (Atomico, Smash), Greptile (Menlo), Qodo (Qumra) | Sell the approval |

**The gap.** None we found runs a randomized control on live approvals or states a per-organisation escape rate.
Approvers grade themselves with pre-merge proxies: GitHub's "no later human change request", Dash0's "agreement with
humans" (note 15 §1). D8 (L-D8-1) is a reason to want randomized ground truth, not evidence about any portfolio product.

**Why now (note 15).** Copilot approvals: preview 1 Sep, GA 28 Oct 2026. Agents started over 40% of GitHub PRs in
September. GitHub's outcome metrics (17 Nov) stop at merge. Dash0 AutoMerge GA and Qodo Auto Approval 18 Nov; Claude
Approvals beta 23 Nov. The AICPA's SOC 2 draft adds AI points of focus; comments due 15 Jan 2027 (note 14).

**Why now also favours incumbents (red team attacks 6 and 13).**
- Copilot approvals are off by default. They are set by path globs and on/off toggles, and are not available through
  the API (GitHub docs, fetched 10 Dec 2026; red team incumbent-PM seat).
- If adopted, the AICPA draft applies to engagements beginning on or after 31 Dec 2027 (early adoption permitted), and
  by our reading none of its AI points of focus covers AI-approved code (note 14; red team GP seat).
- Dash0's [compliance guidance](https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance) (updated 3 Dec
  2026) recommends auto-approve, "not Auto-merge, for repositories in scope of an audit", and calls auto-merge, where
  no person acts, "the hardest point to defend in an audit" (note 14; note 15 §5). The buyers who need a SOC 2
  evidence pack are advised to keep a person in the loop.
- Demand is early. GitHub or Dash0 can ship a holdout before auditors ask (K7).

## 3. The wedge product

**Shape.**
- A self-hosted container or read-only GitHub App that reads PR metadata, never code or comment text (R7). It is a
  processor only: no training on customer data, no resale.
- It never casts an approval and gates no merge. It designates, from a committed seed, which approved PRs are held
  out for a human audit. Advisory first (R15); flat price per organisation (R9). Agents' claims never lower review
  (R6).
- A live skip lane is not read-only. It needs `checks:write` and an approval that counts toward required reviews. Both
  are platform controls, and GitHub exposes no approval API (red team attack 10). That is a dependency on the platform.

**Units (R3).** Budgets and reports are stated in post-merge outcomes: 30-day reverts, fix-forwards and linked Sev2+
incidents, built in the buyer's perimeter. Non-author failure reports and red main after merge are secondary. Every
research number here is in comment-label units, whose label had precision 0.59 and recall 0.31 against blind
annotation of 400 PRs (L-E14-4). E15 (pre-registered, not run) tests whether comment failures track post-merge
reverts and fix-forwards. Until it runs, pilots report both units, and no number is printed without its unit.

**Prototype.** `mainprise/` implements the measurement layer: commit-reveal HMAC holdout designations that anyone
with the lane PR list and the revealed seeds can re-derive; estimates with exact intervals and an anytime-valid bound
in stated units; a 30-day revert, fix-forward and red-main label from metadata; an approval ledger; and the Running
Fix. Its demo is a replay on public data (microsoft organisation, AIDev Oct–Dec 2025, 10% simulated holdout, fixed
public demo seeds): 1,368 lane PRs, 131 designated; the stand-in audit label found 9 escapes, 68.7 per 1,000 lane PRs
(95% interval 31.9 to 126.4) (`mainprise/examples/running_fix_example.md`). No organisation has run it.

**Day 1: approval ledger and backfill.**
- It records every approval, the product that cast it and the account it came through. At one fintech, 71 of 263
  gated merges (27%) rested on an agent's approval cast through a human's account (note 15 §6).
- A 90-day backfill shows the AI-only share, each approver's volume, and the random lane that a budget of 2.5, 5 or
  10 escapes per 1,000 PRs, in stated units, would size.
- Shadow randomization starts: designated PRs are still reviewed, so the merge path does not change.

**Day 30: shadow report.**
- The holdout's estimate of what the existing AI-approval lane lets through, per 1,000 lane PRs, with an interval.
- Each approver's verdicts inside the holdout, cumulative, never a monthly bound.
- These are estimates with intervals, not certificates. A strict budget cannot be shown to hold for a 40% lane from a
  10% holdout (red team attack 1). In replay, no organisation of 32 could do it even for a 20% stand-in lane at a
  budget of 5 (L-E14-2). Stand-in lanes of 20% let through 10–16 escapes per 1,000 of the organisation's agent
  PRs in the registered unit (4–8 with the lane's failure rate taken over all lane PRs), so a strict budget would
  shrink them, often below 5% of PRs (L-E14-3). The report says how far; that is a finding to sell, not to hide.
- A CUSUM drift alarm on the reviewed PRs (L-E14-13), and a 200-PR blind check of the in-perimeter label, with recall
  (R3, K5).

**Day 90: an optional live lane and the first Running Fix.**
- The customer may turn on a randomized fast lane in one repository group, sized to an expected escape budget it
  signs in stated units, with a live estimate and an always-valid interval (L-E14-11).
- The evidence pack (sampling rationale, inclusion probabilities, lane sizes, audits, revocations, approval
  provenance) is mapped to COSO monitoring and SOC 2 change management and delivered into Vanta or Drata. A CPA firm
  gives any opinion.
- Day 90 cannot show the buyer's own escape rate. At 10,000 agent PRs a quarter a 2.5 budget allows 25 escapes;
  E10's pooled 1.70 per 1,000, in label units, implies about 17 (L-E10-3). The Poisson test has median power 0.26 at
  twice the budget (L-E10-3). In replay, realized escapes beat the system's own bound in about 11% of
  organisation-draws, even without drift, so per-organisation realized escapes cannot be promised (L-E14-11). One
  quarter gives an estimate, not a verdict.

**Safety margin, not coverage.** Size strata made E11's lanes safer (about 20 against 27 escapes per 1,000 lane PRs)
but smaller (`E11_verify.md` may-claim 4). Under one joint bound they still did not gain the registered coverage
(L-E14-14). They ship only once defined at a time a live system can see (may-not 3).

## 4. The evidence (claimable only)

All E rows are exploratory replay on public repositories. The test quarter was used before (ledger §4 items 6, 7,
13). Escapes are in comment-label units unless a row says otherwise.

| # | Claim, as we may say it | Source | Caveat |
|---|---|---|---|
| 1 | On 221 fresh 2026 tasks, 52 deployed systems' confident "done" predicted hidden tests at chance (within-task AUC 0.50). | L-D-1 | SINGLE-RUN; benchmark |
| 2 | A blind frontier AI reviewer reached AUC 0.71–0.74 on fresh tasks and passed about 3 in 10 failed completions. | L-D5-1, L-D5-6 | One reviewer family, one prompt, no test execution. Harness text was left in 119 of 200 case files, so the reviewer could tell the harness. Post hoc, exploratory: removing the text's estimated score gap leaves the PR view at 0.71, but within one harness-text status the reviewer picked the passing run in 65% of pairs (0.52 to 0.77). The trace view's 0.74 was not checked. |
| 3 | Pre-registered on 138 tasks: the reviewer rated a strong agent's failed PR 7 points more likely to pass than a weak agent's (p<0.001), and was fooled 40% vs 29% (exact p=0.008). | L-D8-1, L-D8-2, L-D8-5, L-D8-6 | One family, reading only; the fooled gap loses significance without that family's systems; possible near misses. Harness text was left in 319 of 457 case files, so the reviewer could tell the harness. Post hoc, exploratory: the text does not explain the 7-point result (it would lose p<0.05 only at a score gap of 8.3 points), but the 40% vs 29% gap is fragile to it: it loses p<0.05 at a gap of 5 points; D8's interval reaches 6.9 and D9 measured 1.4 to 2.1. |
| 4 | In 145k agent PRs with human feedback, "tests pass" claims came with 1.8 points more human-reported failures on the original regex label (2.1 on the most precise), not fewer. | L-E1-1 | Observational; +0.2 to +0.5 on third-party reports |
| 5 | The riskiest 20% by record held 44–46% of failures pooled (2.2x random; 2.11x once the online-record bias is removed). Inside one organisation it held 1.33x random [1.21, 1.42], about 1.25x for the typical large owner; inside one repository 1.10x [1.01, 1.19]. | L-E3-1, L-E7b-3, L-E7b-4, L-E7b-5 | Label precision 0.59 (L-E14-4). The first within-unit figures (about 1.2x, chance) were biased and are withdrawn (L-E3-2). |
| 6 | A lane sized for a 2.5% target and left alone ran at 3.4% in February and 3.7% in March. | L-E6-1 | One quarter |
| 7 | Pooled over 11,097 owners, an audited lane fast-tracked 11.2% at 1.65 escapes per 1,000 against 2.5, in label units. In replay, probation and random audits held it; in simulation, a frozen threshold broke the budget where re-certifying every two weeks did not. | L-E6b-2, L-E6b-5, L-E6b-18 | 25% of lane PRs audited, not 10%; the median organisation got under 1% |
| 8 | On one organisation's PRs alone, E6b's exact bound opened the lane once in a quarter, for 18 PRs. It needs about 1,460 failure-free window PRs (14,700 with its own lane in the window); no organisation had over 4,090. | L-E8-2 | Specific to that bound |
| 9 | Of 13 organisations where the network lane took 5%+ of PRs, 2 stayed within their own budget. Inside an organisation it did no better than a random lane of the same size. | L-E8-4, L-E8-5 | SINGLE-RUN, audit-computed |
| 10 | A random lane sized by each organisation's still-reviewed PRs opened in all 32 large organisations: 6.35% pooled, 3.5% at the median, 1.70 escapes per 1,000 against 2.5, in comment-label units. In defect units that is about 2.3 (bugs and failing tests) to 3.3 (any reported defect) per 1,000. Over 50 draws, expected escapes stayed within budget in 30 of 32 (network lane 22). In the median draw 6 went over in realized escapes (11 on the primary draw), about what chance predicts; at that rate a customer has about a 56% chance of at least one over-budget quarter a year (red team statistician). | L-E10-2, L-E10-4, L-E14-5 | High-failure organisations get 1–3%. Nothing per period or under about 800 PRs a quarter. E10's bound was beaten by the next 14 days' failure rate in 19.5% of organisation-periods (L-E14-9): only expected escapes can be promised (L-E14-11). |
| 11 | Lane PRs failed at 0.98 times the rate of the same organisation's reviewed PRs, so the reviewed PRs work as the control group. | L-E10-5 | Per organisation 0.72–1.21. The bound is optimistic by 4% (L-E10-9). |
| 12 | The overruns came from sudden jumps the 7-day guard missed: one organisation went from 1 failure in 644 window PRs to 10.9%. The jumps did not show up in other organisations on the same agent product. | L-E10-6, L-E12-4 | No decomposition by product |
| 13 | A fixed 5% random lane broke the budget (3.03 per 1,000); sizing by reviewed PRs kept it at 1.70. Network records added nothing inside an organisation. | L-E10-7 | Replay |
| 14 | The budget is a dial: 12.0% of PRs at 5 per 1,000 (3.3 escapes), 19.0% at 10 (6.1), in label units. | L-E10-8 | Pooled. The median organisation gets less: 7.3% at 5 and 14.2% at 10 (`randomized_lanes.json`; not in RESULTS.md or the ledger) |
| 15 | Stratifying the lane by size, file kind, AI-reviewer silence, record or product did not raise coverage. The best signal on dev changed test coverage by −6.9%. Under one joint bound, no split gained the registered 25% in both periods, and a random split gained 5.9% on test. | `E11_verify.md` may-claim 2, 5; L-E14-14 | Only these signals at B 2.5. Not "signals cannot help". Part of any gain under the joint bound is selection on noise. |
| 16 | Where an AI reviewed before any human spoke, AI-silent PRs failed 0.49 points less often (6.40% vs 6.89%). A smallest-PRs lane did at least as well. | L-E9-3, L-E9-4 | Observational. The data predate approval features; silence is not approval. |
| 17 | Public data cannot show that vendors' reviewers are softer on their own agents. The test cannot see gaps under about 10 points. | L-E9-7 | Underpowered |
| 18 | At 20% of PRs, no large organisation (0 of 32) could hold a stand-in AI-approval lane under 5 escapes per 1,000 of its agent PRs with a holdout of 10% or less. Such lanes let through 10–16 escapes per 1,000 of the organisation's agent PRs, with the lane's failure rate taken among its PRs with human feedback (the registered unit), or 4–8 with it taken over all lane PRs; a strict budget would shrink them, often below 5% of PRs. | L-E14-2, L-E14-3 (unit as in `E14_PREREG.md` X1) | Stand-ins ranked by signals known before review, not real approvers; no approver escape rate follows. |
| 19 | A live system can compute an unbiased running estimate of escapes (49.3 estimated vs 49.7 realized, pooled) and an always-valid bound on the lane's failure rate. Daily accounting with that bound brought both drift cases within budget in expectation, at 2.58% coverage for the median organisation against 3.49%; a plain 26% shrink of the lane did about as well. A CUSUM alarm tuned on dev cut escapes to 0.45 per 1,000, keeping 91% of the lane on dev and 56% on test. | L-E14-10, L-E14-12, L-E14-13 | The drift cases were known before the CUSUM was designed, so its test is circular. Realized escapes beat the bound in about 11% of organisation-draws. |
| 20 | Other organisations' recent failures on the same agent product did not predict an organisation's next failures; its own did. A network guard cut escapes only as much as shrinking every lane by the same amount (1.49 vs 1.51 per 1,000). Checking each organisation's own 3-day failures daily cut escapes from 1.70 to 1.59 per 1,000. | L-E12-2, L-E12-3, L-E12-5 | Public PR data; a small network effect cannot be excluded |
| 21 | In bake-offs of 25–100 fresh tasks, picking the better of two systems by their own test receipts was wrong about half the time, even 10 points apart; hidden tests were wrong 15–19% of the time. Picking by completion claims was wrong about 4 times in 10, against 2–3 in 10 for hidden tests on the same pairs, and bigger bake-offs did not help. | L-E13-5, L-E13-6 | Benchmark; E13 tested no AI grader |
| 22 | In all six public organisations that run two agent products at scale, the products' merge rates differed by at least 4 points inside the same repositories. At their volumes a quarter-long 50/50 trial detects about a 5-point difference. | L-E13-2, L-E13-4 | Observational: not causal agent effects. Failure-report gaps (2 of 6) were operators' own comments (L-E13-3). |
| 23 | Under the pre-registered rule, a blind frontier AI judge ranked 14 coding-agent systems about as well as hidden tests: at 50 tasks it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests. The 10.1-point excess is not distinguishable from zero (task-bootstrap 95% CI −3.0 to +21.1 points). It beat the agents' own receipts (48.9% wrong; +25.4 points, 95% CI +4.0 to +40.9), but resampling systems gives −4.2 to +46.2, so this depends on the systems compared. | L-D9-1, L-D9-2 | The test could not separate the judge from hidden tests; it did not show them equal. Not blind to harness class; two review rounds about 2 points apart; 388 cases broke the batch rule. 14 systems, 110 benchmark tasks, one reviewer family, one prompt. |
| 24 | None of the 32 large public organisations ran two independent AI reviewers at scale, and only one low-risk group of PRs reached 800 in a quarter. | L-E14-7 | Public data only |

**Needs proof, with the experiment.**
- A fast lane holds an expected escape budget run forward: live lanes at 3+ customers for 2 quarters, pooled expected
  escapes ≤ B in stated units. First, X7: a frozen held-out quarter (Apr–Nov 2026, public data), pre-registered and
  run once; within budget in expectation (label units) in 28+ of 32 organisations gives the first confirmatory claim.
- Comment escapes track real defects: E15 (pre-registered, not run) on AIDev; a 200-PR blind check per partner, with
  recall.
- A drift alarm scored on cases it was not designed on: the CUSUM on X7's quarter (L-E14-13 is circular).
- Real approvers let through enough to matter: per-approver estimates in holdouts at 3+ customers. Only stand-ins
  have been measured (L-E14-3).
- Assignment resists gaming: committed-hash assignment (built in `mainprise/`), a re-roll rate under 2% at pilots,
  and a pooled intention-to-treat comparison of post-merge outcomes between held-out and lane PRs.
- Auditors weight an independent holdout: 2+ of 5 SOC 2 firms say so, and that a vendor-run holdout does not
  suffice (K4).
- Randomized trials rank agent configurations in a buyer's production on outcomes: one trial at a pilot (wedge B;
  L-E13-2 is observational).
- Behaviour is unchanged once review is skipped, and private repositories behave like public ones: pilot data.
- Settled against: a network sees regressions first. E12 found no lead time (L-E12-2, L-E12-4).

## 5. The frontier research asset, and what is classical

**Classical, said plainly (MOAT memo §3.1).** The error budget is average outgoing quality and Dodge's continuous
sampling plan (1943); probation is its clearance number; audits and revocation are skip-lot plans; the bound is
Clopper–Pearson (1934); escape estimates are Horvitz–Thompson (1952); the live bound is a confidence sequence (Robbins
1970); the drift alarm is CUSUM (1954). The holdout is a canary turned around. The rule fits on a page.

**What is new.**
1. **D8.** We found no prior test of whether a blind reviewer misses stronger agents' failures more, on the same task
   with hidden tests (L-D8-1; note 17). Say "we found no prior test", not "first". The harness-text check on D8 is
   post hoc and exploratory; an independent check reproduced its numbers. The text does not explain the 7-point
   result, and the 40% vs 29% gap is fragile to it (L-D8-5, L-D8-6; section 4, row 3).
2. **A map of what failed inside one organisation** (designs registered in advance; exploratory replay).
   Set-and-forget drifted (L-E6-1); E6b's exact bound did not open (L-E8-2); a network lane was no better than random
   (L-E8-5); the pre-review signals tested bought no coverage (`E11_verify.md`), under one joint bound either
   (L-E14-14); a network drift guard bought nothing beyond a smaller lane (L-E12-3); a live always-valid bound did no
   better than a smaller lane (L-E14-12); stand-in approver lanes of buyers' size could not be held under a strict
   budget (L-E14-2). E6b, E8, E10, E11, E12, E13, E14 and D9 were re-implemented independently, in whole or in part
   (E10: 28,743 of 28,743 values).
3. **Which grader can rank agents.** The agents' own receipts and claims mis-ranked systems (L-E13-5, L-E13-6). A
   pre-registered test found a blind AI judge ranked about as well as hidden tests on a benchmark (23.5% vs 13.4% wrong
   picks at 50 tasks; CI of the difference −3.0 to +21.1 points; reviews not blind to harness class; L-D9-1). That
   removes a pitch line: no pitch may claim that AI judges cannot rank agents.
4. **Randomized labels on live AI approvals and agent trials.** They cannot be backfilled and accrue only with
   customers. None exist yet.

Items 1 to 3 are a one-to-two-quarter lead and a diligence signal. Only item 4 compounds.

## 6. Competitive map

| Company | Offers (Dec 2026) | Can it copy us? | Why it may not |
|---|---|---|---|
| GitHub Copilot approvals | Approval counts toward required reviews (off by default); metrics stop at merge | Yes, within a quarter, free in seats | Grades its own approvals; blind to other approvers |
| Dash0 AutoMerge ($110M Series B) | Dry run, "agreement with humans", replay of settings on past PRs, health holds, SOC 2 guidance | Yes, in weeks (note 15 §7) | Same conflict. Closest threat. |
| CodeRabbit, Qodo, Greptile, Devin Autoapprover, Claude Approvals | Approve or merge low-risk PRs | Yes, a quarter each | Each sees only its own approvals. Anthropic samples its own, risk-weighted (note 14). |
| LinearB gitStream, MergeShield | Rules and trust scores auto-approve | Fast | Rules never checked against outcomes; we measure them against outcomes |
| Jellyfish, Faros, Swarmia | Measure AI-only review, reverts, rework | Two quarters | Measure; do not randomize |
| Schellman, A-LIGN | Test that approvals exist | Partner | We supply evidence; they opine |
| DIY: Vercel, Rootly, PagerDuty, Meta RADAR | Own controls, sampling, revert tracking | Partly done | Vercel's reviewed low-risk control: 2 of 513 reverted (search summary; randomness unverified) |

**If GitHub or Dash0 ships a holdout,** which is likely within a year, that is the integration plan, not the end (K7).
- Ingest it as one input, and ask both to expose holdout assignments through an API (red team customer question 9).
- Sell what a vendor cannot credibly say about itself, and only where a relying party asks: approval provenance,
  attestation, comparison across customers, and coverage of other source-control systems. In a randomized holdout
  the customer's own reviewers grade and anyone can re-derive the designations, so independence adds nothing to the
  measurement itself (red team attack 8).
- Do not claim that buyers compare several vendors' AI reviewers today: none of the 32 large public organisations
  ran two independent AI reviewers at scale (L-E14-7).

## 7. Moat and network effects, honestly

- **No network effect in lane sizing.** Inside an organisation, network records chose no safer PRs (L-E8-5) and did
  not help as strata (5.06% vs 6.35%; L-E10-7). Do not say "network effect" (ledger never-say, L-E8-1).
- **No network effect for drift, in this data.** E12 found that other organisations' failures on the same agent
  product did not predict an organisation's next failures, and a network guard bought nothing beyond a smaller lane
  (L-E12-2, L-E12-3). The drifts that broke budgets were local (L-E12-4). Network claims are dropped (K8).
- **No signal moat.** No pre-review signal tested bought coverage (`E11_verify.md` may-claim 2), under one joint bound
  either (L-E14-14).
- **DIY is the main competitor:** a large organisation can run E10's rule itself, and the cheap drift fix, a faster
  local guard, needs only its own PRs (L-E12-5).
- **Independence is a design argument, limited to attestation, comparison across customers and other source-control
  systems.** E9 found no evidence that same-vendor review is softer, and could not see gaps under 10 points (L-E9-7).
  It has no relying party yet (ledger §4 item 20). It has a direct reason only in wedge B: the buyer is choosing
  between vendors, and an AI judge is one vendor's model.
- **What could accrue.** Randomized labels per customer raise switching costs. Per-approver rates across customers
  could become a rating asset, though repositories explain about a third of variance and products about 6% (L-E4-1).
- **Verdict.** A weak moat at seed: position (independent of approver vendors, in-perimeter, auditor-ready),
  integration, labels.

## 8. Business model and numbers (`ECONOMICS.md`; assumptions unless noted)

- **Value of a skipped review:** about $50 (30 minutes at $100 an hour; assumption, 15–60 minutes). After deep audits
  at $210, net value is about $29 × coverage per agent PR: $0.87 at 3%, $1.74 at 6% (§3–4).
- **The cost of escapes (E14 X6).** Each escape is a failure a human flagged, now shipped. For a typical organisation
  the strict lane breaks even only if an escaped defect costs less than about $500–1,000. Over the 19 organisations
  with escapes the median is $536, and a smoothed estimate gives $990; the registered median, $1,809, rests on 13
  organisations with no escapes. The red team's buyer seat put a shipped reviewer-catchable defect at about $1,550, or
  $870 without CI-catchable defects. It is a coin flip, not a margin, and a looser budget does not change it
  (L-E14-6). The lane's value is as a by-product of the measurement, not a cost cut. This goes on the first economics
  slide.
- **Data.** Processor only: no training on customer data, no resale. There is no lab-data line: the central case is
  about $0.13M a year (§7).
- **Pricing.** Paid 60-day shadow pilot at $10–15k; then $25k a year up to 10,000 agent PRs a quarter, $60k up to
  40,000. The independent tier is priced above audit cost; a full audit programme with margin is about $95k (§8).
- **Customer break-even.** A $25k fee needs about 3,600 agent PRs a quarter at 6% coverage, 7,200 at 3%; $100k needs
  14,400 at 6% (§8). These ignore escape cost. With it, the strict lane's net value is about zero for the typical
  buyer (L-E14-6), so the fee must be paid by the measurement, the ledger and the evidence pack.
- **Budgets nearby.** SOC 2 audit plus GRC: $24–49k a year. Jellyfish's median contract: about $35k (Vendr buyer data,
  read only as a search summary; unsupported in `ECONOMICS.md` §5). A simulated buyer offered $40k, about all of its
  net value at 6% (§5).
- **Market.** Serviceable P1 about $26M (2027) to $98M (2029) central; under $4M low, over $1B high (§6). Every
  multiplier except coverage is an assumption. Measured volume beside it: only 32 of 11,097 public owners had 500+
  agent PRs in a quarter (§1.2).
- **Path to $100M ARR.** About 1,000 customers at $100k. The central case does not reach it. It needs all of: signed
  budgets of 5–10 per 1,000 agent PRs; customers at 15,000+ agent PRs a quarter; an independent tier at $50k+; and
  wedge B's expansion into agent spend, a larger budget (about $1–1.5M a year, a role-played red-team buyer's
  guess, not data). E13 gated that case and passed by its registered rules (L-E13-1), narrowly and mostly on merge rate. A
  venture case above a $20–60M outcome rests on wedge B. Otherwise the likely outcome is a $20–60M acquisition (GP
  judging memo §6; role-play, not an investor's view).

## 9. Brand

**Pick: Mainprise** for the company. **Running Fix** names the quarterly evidence report. All three judges chose this.

- **Screen.** CLEAR in round 2 of `BRAND_CANDIDATES.md`: no company, product, trademark, GitHub, PyPI or domain use
  for Mainprise or Mainprize; the nearest marks (MPRISE, MINDPRISE) are different words. A search screen, not legal
  clearance.
- **Meaning.** Release into freedom on a surety's warrant, revoked if the warrant fails: autonomy granted under a
  signed budget, kept while the control group's estimate stays within it, revoked when it does not.
- **Running Fix.** CLEAR but generic, so a report name, not a company mark. The agent's "done" is dead reckoning; the
  random holdout is the fix.
- **Fallback.** Assize (CAUTION: pronunciation, .com probably held, dormant GitHub handle) if the founders lead with
  independence. Not Probata (CAUTION, near Probatia, used by both T4 and T5).
- **Risks and next steps.** "Mainprize" misspellings; the word needs a one-line gloss. Before public use: USPTO, EUIPO
  and UKIPO searches for MAINPRISE and MAINPRIZE in classes 9 and 42; WHOIS for mainprise.ai and mainprise.com.

## 10. Deck outline

1. **Mainprise: autonomy for coding agents, on a warrant**
   - AI approvals can count toward required reviews (28 Oct 2026; off by default).
   - We found no vendor that publishes what its approvals let through.
   - We measure it with a random holdout, with intervals.
2. **The agent's word is weak evidence; AI review is partial**
   - "Done" predicted hidden tests at chance (L-D-1).
   - A blind AI reviewer passed about 3 in 10 failures (L-D5-1).
   - Pre-registered: it missed stronger agents' failures more often (L-D8-1; one family, benchmark; the fooled gap is
     not significant without that family's systems and is fragile to the harness text the reviewer could see; L-D8-6).
   - Agents' own receipts picked the better agent about half the time (L-E13-5). A blind AI judge ranked agents about
     as well as hidden tests on a benchmark (23.5% vs 13.4% wrong, CI of the difference −3.0 to +21.1 points; not
     blind to harness class; L-D9-1). Production has no hidden tests.
3. **Why now, and why incumbents are early too**
   - Copilot, Dash0, Qodo and Claude Approvals approve PRs (Sep–Nov 2026); Devin's Autoapprover is in beta (note 15
     gives no launch date).
   - Agents started over 40% of GitHub PRs in September.
   - Vendor metrics stop at merge or at "agreement with humans".
   - Approvals are off by default; if adopted, the AICPA draft applies from 31 Dec 2027 (early adoption permitted);
     Dash0 advises auto-approve, not auto-merge, in repositories in scope of an audit (note 14).
4. **What failed (replay, one quarter, exploratory)**
   - A lane left alone drifted (L-E6-1).
   - E6b's exact bound, on one organisation alone, opened once (L-E8-2).
   - Network records, a network drift guard and the pre-review signals tested added no coverage (L-E10-7, L-E12-3,
     L-E14-14).
   - Stand-in approver lanes of 20% ran far over a strict budget (L-E14-3).
5. **What held**
   - A random lane sized by reviewed PRs opened in 32 of 32 organisations (L-E10-2).
   - Expected escapes within budget in 30 of 32, in label units; about 2.3–3.3 per 1,000 in defect units against 2.5
     (L-E10-4, L-E14-5). Misses were sudden local drift (L-E10-6, L-E12-4).
   - A live estimate was unbiased and an always-valid bound was valid (L-E14-10).
   - 3.5% at the median at 2.5 per 1,000; 12% pooled at 5 (label units).
6. **Product**
   - Day 1: approval ledger and backfill.
   - Day 30: shadow report: what the existing AI-approval lane lets through, with intervals.
   - Day 90: an optional fast lane sized to an expected budget, and the first Running Fix.
7. **Why not the incumbents**
   - They sell the approval and grade it themselves.
   - We are not an approver: provenance, attestation, comparison across customers, inside the perimeter.
   - If they ship a holdout, we ingest it.
8. **Business**
   - $10–15k paid pilot, then $25–60k a year flat.
   - The skip lane alone is a coin flip: it pays only below about $500–1,000 per escape (L-E14-6). The fee is for
     measurement.
   - Venture story: neutral randomized outcome trials for agent spend (E13), argued on production and independence,
     not on AI judges failing (D9).
9. **Risks, stated first**
   - Small lanes at strict budgets.
   - No mandate or relying party.
   - The method is classical and copyable.
   - Every research number is in comment-label units until E15 runs.
10. **The 90-day test and the ask**
    - 20 buyers, 5 auditors, 3 paid shadow pilots, $0 compute.
    - Dated kill criteria (section 12).
    - Seed to turn pilots into a quarter of live measurement.

## 11. 90-day plan (weeks start Monday; $0 compute)

| Week of | Milestone |
|---|---|
| 14 Dec | Fix pitch text against the DD violations and the red team's edits. Pre-register X7 (frozen held-out quarter, CUSUM frozen); it runs once April–November 2026 public data are reachable (NEXT_EXPERIMENTS §1.4). Start E15. List 40 targets at 5,000+ agent PRs a quarter. |
| 21 Dec | Finish E15 (pre-registered; 14–21 Dec): comment labels against 30-day reverts and fix-forwards on AIDev. |
| 28 Dec | Read E15 and set the budget unit. `checks:write` and approval-ledger spike in a free GitHub organisation (the prototype exists: `mainprise/`). Draft an AICPA comment letter. |
| 4 Jan | 8 buyer conversations. Auditor question to Schellman and A-LIGN. Wedge B trial design, powered on E13's figures. |
| 11 Jan | Submit the AICPA letter (due 15 Jan). 8 more conversations. |
| 18 Jan | 20 conversations done. Count AI-approver volume and willingness to sign a written budget. |
| 25 Jan | Pilot proposals out. Package the shadow container. Publish a scores-only D8 note (T3 graft), with the harness-text caveats (L-D8-5, L-D8-6). |
| 1 Feb | Pilot 1 signed and installed; backfill and approval ledger delivered. |
| 8 Feb | 200-PR blind label check starts at pilot 1, on backfilled PRs, with recall. Answers from 5 auditors. |
| 15 Feb | Pilot 2 installed. |
| 22 Feb | Pilot-signing deadline (23 Feb): pilot 3 signed, or K1 fires. |
| 1 Mar | Pilot 1 day-30 shadow report. Running Fix v1. Pilot 1 label result (K5). |
| 8 Mar | Decision memo against every kill criterion. Deck with pilot data. Seed conversations begin. |

## 12. Kill criteria

| # | Test | Kill if | By | Status (10 Dec 2026) |
|---|---|---|---|---|
| K1 | Buyers pay | Fewer than 3 of 20 qualified engineering leaders sign a paid shadow pilot of $10k+ | 23 Feb 2027 | Open |
| K2 | Buyers name a budget | Fewer than 3 of 20 will write a budget in a stated unit, co-signed by CISO and counsel. If none accepts 5 or more per 1,000 agent PRs, drop the venture case for the lane and run it as a niche product. | 29 Jan 2027 | Open |
| K3 | Volume exists | Fewer than 5 of 20 run an AI approver on 5,000+ agent PRs a quarter: wait for volume | 29 Jan 2027 | Open |
| K4 | Independence has a buyer | Under 2 of 5 SOC 2 firms would weight an independent re-review, or 3 of 5 say a vendor-run holdout with an exportable log and seed suffices: drop the independent tier | 12 Feb 2027 | Open |
| K5 | The label holds | On 200 pilot PRs judged blind by the buyer's engineers, the metadata (revert and fix-forward) label's precision is under 70% or its recall under 0.31: reports use audit units only (NEXT_EXPERIMENTS §2.7). The 0.31 threshold is the comment label's recall against one AI annotator's blind labels of 400 PRs (L-E14-4) | 8 Mar 2027 | Open; E15 informs the unit before pilots start |
| K6 | Drift is catchable | CUSUM, tuned on dev, brings neither of E10's two expectation-over organisations within budget, in label units, on test: shadow and approver rates only, no live lanes | 8 Jan 2027 | Did not fire: concurrent accounting and the CUSUM both did (L-E14-8). The CUSUM test is circular; X7 rechecks it. |
| K7 | An incumbent closes the gap | This is the integration plan: ingest any vendor holdout. Stop the controller only if GitHub or Dash0 ships a holdout with a post-merge escape report before we have 3 paying customers, refuses an assignment API, and 2 of 3 partners call it sufficient | Weekly to 8 Mar 2027 | Open |
| K8 | Grafts | E13 (T5's test): under 25% of owners with 2+ products show a 4-point within-repository difference: drop wedge B. E12 shows no lead time: drop network claims. | On each check | E13 did not fire: 6 of 6 owners on merge rate (L-E13-2). E12 fired: network claims dropped (L-E12-2, L-E12-4). |
| K9 | Approver lanes can be bounded (X1) | Fewer than 8 of 32 organisations can hold a 20% stand-in approver lane under 5 per 1,000 of its agent PRs with a holdout of 10% or less: drop "certified" for approver lanes and sell measured rates with intervals | Done | Fired: 0 of 32 (L-E14-2) |

## 13. E11: what it had to show, what it showed, and what changes

**What the thesis needed.** H1: the best pre-review signal, chosen on dev, raises pooled coverage 25%+ over the plain
lane in both periods, with lanes still within budget in label units (H2).

**The three branches, as planned.**
- **A lot (25%+ gain in both periods).** The product sells risk-stratified lanes, an approver's verdict becomes a
  measurable stratum, and pooled coverage at a strict budget reaches about 8% or more.
- **A little (under 25%).** Strata become a premium feature. Coverage at a strict budget stays near 3.5% at the median
  organisation, and the venture case rests on looser budgets.
- **Not at all.** Sell the budget dial and the evidence, not a risk score. Coverage is set by the buyer's failure rate
  and budget.

**What it showed (`E11_verify.md`, exploratory): not under per-stratum bounds.** H1 failed in both periods. The best
dev signal, AI-reviewer silence, gained 0.1% on dev and lost 6.9% on test. No signal beat the plain lane; a random
split of the same shape loses as much, because each smaller group is bounded on fewer PRs (may-claim 2, 5). Lanes
stayed within budget in label units, at 0.90–1.56 escapes per 1,000 (may-claim 3). AI silence added nothing in the 7
organisations where AI review is common (may-claim 6). Size strata made lanes safer, not larger (may-claim 4).

**Under one joint bound, the null stands (E14 X8).** The red team argued the null was partly an artifact of summing
per-stratum bounds. Under one joint bound, pooled coverage gains on test / dev were S1 (size) +18.2% / +3.5%, S2 (file
kind) +24.7% / +5.5% and S6 (size × silence) +26.9% / +5.6%. None reached +25% in both periods. A random-split
placebo, which should gain nothing, gained 5.9% on test, so part of any gain is selection on noise (L-E14-14).

**How the thesis changes.** The pitch drops "strata raise coverage" and leads with measurement, the median 3.5% and
the budget dial. Size strata become an optional safety margin. The venture case rests on K2 (signed budgets of 5+ per
1,000), on AI-only review spreading and on wedge B. Only these signals at B 2.5 were tested; a strong, non-deployable
split gained 63% (may-not 1). Two candidates remain: an approver's live verdict, which the public data predate, and
task specification (R8). Test: E11's design on pilot data, under one joint bound with a random-split placebo; success
is 25%+ more coverage in both halves of a quarter, net of the placebo.

## 14. Open risks and questions for the red team

**The three biggest risks.**
1. **Too small to be a company.** The lane is 3.5% of the median organisation's PRs at a strict budget, E11 removed
   the stratification lever (confirmed under one joint bound, L-E14-14), the strict lane about breaks even (L-E14-6),
   and venture scale needs signed looser budgets (untested, K2) or wedge B.
2. **Copyable, with no forced buyer.** The rule fits on a page, GitHub or Dash0 can ship a holdout within a quarter,
   and no auditor, insurer or regulator asks for independent evidence (ledger §4 item 20).
3. **The evidence is replay on a proxy.** The label is review comments, with precision 0.59 and recall 0.31 against
   blind annotation (L-E14-4), and no post-merge outcome (E15 not run); the quarter was reused; behaviour may change
   once review is really skipped; the one drift alarm that held was tested on cases known before it was designed
   (L-E14-13).

**Questions for the red team.** The answers are in `redteam/REDTEAM_SUMMARY.md`; results since then answered two.
- Will a VP of Engineering sign "we accept 2.5–5 shipped, reviewer-catchable failures per 1,000 agent PRs"? Open (K2).
- Is a 3.5% lane worth a procurement cycle when a 5% random re-review is a sprint for the buyer? Open; wedge A sells
  measurement instead.
- What does a shipped defect cost at a pilot? The strict lane breaks even below about $500–1,000 per escape for a
  typical organisation (L-E14-6); pilots must price it.
- Does the approval ledger sell alone? Would Dash0 or GitHub partner rather than build? Open (K7).
- What survives if E12 and the CUSUM replay both fail? E12 found no lead time (L-E12-2). The CUSUM held both drift
  cases in replay, on a circular test (L-E14-13). What survives is measurement with intervals (E14).

## 15. Appendix

**Judges' scores.** GP and MOAT totals are out of 10. DD's total is out of 100. Thesis names are as judged;
"certified" is no longer used for approver lanes or in the pitch; RESULTS.md keeps it as a technical term for the
statistically sized lanes of E6–E11 and for E14's registered X1 test (L-E14-2, L-E14-11).

| Thesis | GP fund. | GP total | MOAT copy safety | MOAT total | DD evidence | DD total | Judges' verdict |
|---|---|---|---|---|---|---|---|
| T1 Certified autonomy | 6 | 5.8 | 3 | 5.2 | 7 | 57 | Winner (3 of 3) |
| T2 Auditor of approvers | 5 | 5.2 | 5 | 4.9 | 6 | 50 | Graft into T1 |
| T5 Randomized agent trials | 5 | 5.1 | 3 | 4.4 | 4 | 47.5 | Expansion, gated on power study |
| T4 Regression radar | 3 | 4.35 | 3 | 3.7 | 3 | 39 | Tighten-only add-on, gated on E12 |
| T3 Verified failure data | 2 | 3.35 | 2 | 3.2 | 4 | 34 | Credibility artifact only |

**Grafts from each runner-up.**
- **T2.** Approval ledger with provenance; per-approver escape estimates with intervals in holdouts, cumulative, never
  monthly (`E8_verify.md` may-not 7); deep verification of audited and disputed PRs only, priced above $210; the
  COSO-mapped pack with a CPA partner; the auditor kill question (K4).
- **T5.** Now wedge B, the venture story: E13 did not fire K8. Randomized agent, model or effort trials on the same
  randomizer, scored on cost per merged PR with no follow-up fix, not on AI grades: production has no hidden tests to
  check a judge against, and a judge is one vendor's model. D9 removed the claim that judges cannot rank agents
  (L-D9-1). Sold from agent spend.
- **T4.** Dropped. In this data E12 found no lead time and no network effect for drift (L-E12-2 to L-E12-4).
- **T3.** A scores-only D8-style study with several reviewer families, as research marketing. A sealed escape set only
  later, from consented holdout escapes. AI-silent PRs are never "approver-passed" (`E9_verify.md` may-not 1).

Sources for the 2026-12-10 web checks (search summaries only):
[Rootly](https://rootly.com/blog/when-should-ai-be-allowed-to-approve-a-pull-request),
[Vercel](https://vercel.com/blog/58-percent-of-prs-in-our-largest-monorepo-merge-without-human-review),
[Meta RADAR preprint](https://arxiv.org/abs/2605.30208),
[Dash0 AutoMerge GA](https://www.dash0.com/changelog/automerge-is-generally-available),
[Dash0 Agent0 replay](https://www.dash0.com/changelog/agent0-can-now-test-an-automerge-change-before-you-apply-it),
[GitHub Copilot approvals preview](https://github.blog/changelog/2026-09-01-copilot-code-review-can-now-approve-pull-requests),
[Dash0 AutoMerge compliance guidance](https://www.dash0.com/docs/dash0/ai-sdlc/automerge/compliance-guidance).
