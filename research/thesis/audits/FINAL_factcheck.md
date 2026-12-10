# Fact check of the final thesis documents

*10 December 2026. Scope: [`FINAL_THESIS.md`](../FINAL_THESIS.md), [`PITCH_MEMO.md`](../PITCH_MEMO.md),
[`NEXT_EXPERIMENTS.md`](../NEXT_EXPERIMENTS.md), [`SYNTHESIS.md`](../SYNTHESIS.md) and [`ECONOMICS.md`](../ECONOMICS.md).*

## Method

- Every sentence with a number or an empirical claim was listed and traced, in this order of authority:
  [`research/RESULTS.md`](../../RESULTS.md); the audits it cites (`research/thesis/audits/`,
  `research/studies/*/audits/`); [`EVIDENCE_LEDGER.md`](../EVIDENCE_LEDGER.md) (IDs such as L-E10-2); the
  pre-registrations. Market, vendor and prior-work facts were traced to the landscape notes (`research/landscape/`),
  role-played red-team seats and judging memos, or `ECONOMICS.md`.
- Each claim was checked for number, unit, interval, caveat and the ledger's never-say and the audits' MAY NOT CLAIM
  lists. Arithmetic was recomputed where a document derives a number (Clopper–Pearson intervals, powers, products).
- The prototype's test file was run from the repository root: `python3 -m pytest tests/test_mainprise.py -q` gave 36
  passed (10 Dec 2026).
- Where a sentence did not match, it was fixed in place. RESULTS.md, the ledger, the audits and the pre-registrations
  were not edited. No git command was run.
- Status: **OK** (matches its source); **OK-EXT** (an external or role-play fact, matches its landscape note, seat or
  memo and is labelled as such where needed); **FIXED** (changed in place in this check); **UNRESOLVED** (the sources
  disagree or the fact cannot be verified from the repository; the sentence is labelled, and the item is listed at
  the end).
- One row may cover a sentence's several numbers when they share one source. Rows with the same claim in several
  documents are traced once per document.

## Counts

- Claims checked: 437 rows (FINAL_THESIS 126, PITCH_MEMO 68, NEXT_EXPERIMENTS 58, SYNTHESIS 105, ECONOMICS 80),
  plus 21 cross-document checks.
- Status of the 437 rows: 298 OK, 88 OK-EXT, 44 FIXED, 7 UNRESOLVED.
- Fixes made in place: 48 edits (X01–X48): SYNTHESIS 30, ECONOMICS 6, PITCH_MEMO 6, FINAL_THESIS 5,
  NEXT_EXPERIMENTS 1. Some fixes cover several rows; X47 and X48 are vocabulary fixes.
- Unresolved: 6 items (U1–U6): one conflict inside the sources (U1, the X1 unit in RESULTS.md and L-E14-3), four
  external facts that cannot be verified from the repository and are labelled in the text (U2–U5), and one
  plan-timing inconsistency between documents (U6). They are quoted at the end.

## Fixes made in place

| # | File | Before | After | Why |
|---|---|---|---|---|
| X01 | SYNTHESIS §1 ("Since the red team") | "AI-approval lanes of 19–58% of PRs (note 15 §4)" | "19% to over 60% of PRs (note 15 §4; Vercel's 58% is unverified and Customer.io's figure undated)" | Note 15 §4 lists Customer.io at "over 60%"; Vercel's post returns 404 |
| X02 | SYNTHESIS §2 | "The AICPA draft applies to engagements beginning 31 Dec 2027, and none of its AI points of focus covers AI-approved code" | "If adopted, ... on or after 31 Dec 2027 (early adoption permitted), and by our reading none ..." | Note 14: an exposure draft, "if adopted", "with early adoption permitted"; the coverage point is our reading |
| X03 | SYNTHESIS §3 Day 30 | "ran at 10–16 escapes per 1,000 lane PRs with human feedback" | "let through 10–16 escapes per 1,000 of the organisation's agent PRs in the registered unit (4–8 with the lane's failure rate taken over all lane PRs)" | Unit: `E14_PREREG.md` X1 and `E14_verify_a.md` count escapes per 1,000 of all agent PRs; see U1 |
| X04 | SYNTHESIS §4 row 2 (D5) | "an exploratory check of its effect awaits independent verification" | Post hoc check: PR view 0.71 with the gap removed; 65% (0.52–0.77) within one harness-text status; the trace view's 0.74 was not checked (L-D5-1, L-D5-6) | `harness_cue_verify.md` exists; L-D5-6; L-IMP-1 |
| X05 | SYNTHESIS §4 row 3 (D8) | "the effect held with the harness marker held fixed, in an exploratory post-hoc check whose independent verification is pending" | The text does not explain the 7-point result (loses p<0.05 only at 8.3 points), but the 40% vs 29% gap is fragile (loses p<0.05 at 5 points; D8's interval reaches 6.9; D9 measured 1.4–2.1) (L-D8-5, L-D8-6) | `harness_cue_verify.md` MAY NOT: "holds without harness cues"; L-D8-6 |
| X06 | SYNTHESIS §4 row 5 (E7b) | "1.33x random [1.21, 1.42]" only | adds "about 1.25x for the typical large owner" | L-E7b-3 reports both; the pooled figure alone overstates the typical owner |
| X07 | SYNTHESIS §4 row 7 (E6b) | "Probation and random audits held it, not re-certification" (L-E6b-2, L-E6b-5) | "In replay, probation and random audits held it; in simulation, a frozen threshold broke the budget where re-certifying every two weeks did not" (adds L-E6b-18) | L-E6b-5 never-say "Re-certification is not needed"; L-E6b-18 |
| X08 | SYNTHESIS §4 row 14 (E10 B=5, 10) | "Pooled; no median reported" | "Pooled. The median organisation gets less: 7.3% at 5 and 14.2% at 10 (`randomized_lanes.json`; not in RESULTS.md or the ledger)" | `randomized_lanes.json` test aggregates: medians 7.29% and 14.15% |
| X09 | SYNTHESIS §4 row 18 (E14 X1) | "ran at 10–16 escapes per 1,000 lane PRs with human feedback (4–8 per 1,000 lane PRs)" | "let through 10–16 escapes per 1,000 of the organisation's agent PRs, with the lane's failure rate taken among its PRs with human feedback (the registered unit), or 4–8 with it taken over all lane PRs" | As X03; see U1 |
| X10 | SYNTHESIS §5 item 1 | "The harness-text check on D8 is exploratory and its independent verification is pending" | "post hoc and exploratory; an independent check reproduced its numbers. The text does not explain the 7-point result, and the 40% vs 29% gap is fragile to it (L-D8-5, L-D8-6)" | `harness_cue_verify.md`; L-D8-5, L-D8-6 |
| X11 | SYNTHESIS §8 | "Jellyfish's median contract: about $35k" | adds "(Vendr buyer data, read only as a search summary; unsupported in `ECONOMICS.md` §5)" | ECONOMICS §5 marks it unsupported; see U3 |
| X12 | SYNTHESIS §10 slide 2 | "the harness-text check awaits verification" | "is fragile to the harness text the reviewer could see; L-D8-6" | L-D8-6 |
| X13 | SYNTHESIS §10 slide 3 | "the AICPA draft applies from 31 Dec 2027" | "if adopted, ... (early adoption permitted)" | Note 14 |
| X14 | SYNTHESIS §11, 14 and 21 Dec | "Run X7 once" on 21 Dec | X7 is pre-registered 14 Dec and "runs once April–November 2026 public data are reachable (NEXT_EXPERIMENTS §1.4)"; E15 runs 14–21 Dec | Agrees with FINAL §10 and NEXT §1.4; X7's data are not yet reachable |
| X15 | SYNTHESIS §11, 11 Jan | "Read X7." | removed | As X14 |
| X16 | SYNTHESIS §11, 25 Jan | "once the harness-text check is verified" | "with the harness-text caveats (L-D8-5, L-D8-6)" | The check is verified |
| X17 | SYNTHESIS §12 K5 | "Under 70% precision against blind expert review of 200 flagged partner PRs, or recall below the AIDev sample's 0.31 on about 400 non-flagged PRs: drop the comment label" | The metadata (revert and fix-forward) label on 200 pilot PRs judged blind by the buyer's engineers; precision under 70% or recall under 0.31: audit units only (NEXT §2.7); 0.31 is the comment label's recall against one AI annotator's blind labels of 400 PRs (L-E14-4) | FINAL §9 and NEXT §2.7 define K5 this way; "AIDev sample's 0.31" omitted that the reference is an AI annotator |
| X18 | SYNTHESIS §12 K6 | "within budget on test" | "within budget, in label units, on test" | L-E14-5: every budget result is in label units |
| X19 | FINAL §9 | "would shrink lanes of 19% to over 60% of PRs to 3.5–12% (L-E10-2, L-E10-8)" | "to about 3.5% of PRs at the median organisation at 2.5 per 1,000, or 12% pooled at 5 (label units, random lanes; L-E10-2, L-E10-8)" | 3.5% is a median at B=2.5 (L-E10-2), 12% a pooled figure at B=5 (L-E10-8); the range mixed both |
| X20 | FINAL §3 rung 4 | "owners with at least 5 failures" | "owners with at least 2 deployments and 5 failures in the evaluation half of a random split" | L-E7b-3; RESULTS.md E7b (random-half split) |
| X21 | FINAL §3 rung 3 limits | D5 65% / 79% with no source, trace view unmentioned | adds "(L-D5-6). The trace view's 0.74 was not checked." | L-D5-6; L-IMP-1 |
| X22 | PITCH, AI review paragraph | "The first result would survive a gap of up to 8.3 points (L-D8-5)" | "By the same post hoc check, the first result would lose p<0.05 only if the text cost runs 8.3 points or more (L-D8-5)" | `harness_cue_verify.md` MAY NOT: no "holds without harness cues"; 8.3 is the p<0.05 tipping point |
| X23 | PITCH, AI review limits | no D5 harness caveat | adds "in D5, within one harness-text status, the reviewer picked the passing run in 65% of pairs (0.52 to 0.77; L-D5-6)" | L-D5-6 |
| X24 | PITCH, break-even | "put a shipped defect at about $870 (L-E14-6)" | "about $870, excluding CI-catchable ones (L-E14-6)" | `redteam/vp_eng_buyer.md` line 49 ($870) vs line 41 ($1,550 including CI-catchable) |
| X25 | PITCH, moat | "No network effect (L-E12-4)" | "No network effect in this data (L-E8-5, L-E12-3, L-E12-4)" | Scope to the evidence; L-E8-5 and L-E12-3 carry the comparison |
| X26 | PITCH, risks | "criteria apply to engagements beginning on or after 31 Dec 2027" | adds "(early adoption permitted)" | Note 14 |
| X27 | ECONOMICS summary item 4 | "about $1.70 per agent PR at 6% coverage" | "about $1.74" | $29 × 0.06 = $1.74 (ECONOMICS §4's own arithmetic) |
| X28 | ECONOMICS §6, P2 | "publishes cross-customer ratings" with no caveat | adds that comparison across customers needs opt-in data rights that the processor-only terms do not grant (`FINAL_THESIS.md` §7) | Agreement with FINAL §7 and §5 |
| X29 | ECONOMICS §2.3 | "agents' completion claims carry no information, and AI review weakens as agents improve (RESULTS.md D1, D8)" | Scoped: on 221 fresh benchmark tasks a confident "done" predicted hidden tests at chance (AUC 0.50; L-D-1); a pre-registered test found the reviewer rated stronger agents' failures more likely to pass (L-D8-1) | L-D-1 and L-D8-1 are benchmark-scoped; "carry no information" and "weakens as agents improve" overstate them |
| X30 | ECONOMICS §6 table | "0.9% of merged PRs have no human review" | "AI was the only reviewer on 0.9% of merged PRs" | Note 15: Jellyfish counts PRs whose only review activity came from AI |
| X31 | FINAL §6 | "Dash0's compliance guidance (3 Dec 2026) says branch protection must enforce human approval, so the buyers who most need audit evidence can least skip review" | It "recommends Auto-approve, "not Auto-merge, for repositories in scope of an audit", and calls Auto-merge, where no person acts, "the hardest point to defend in an audit" (note 14; note 15 §5). So the buyers who most need audit evidence are advised to keep a person in the loop" | Note 14 (line 117) and note 15 §5 (line 102, verified) record no branch-protection requirement; only a role-play seat (`redteam/gp_who_passed.md`) says so |
| X32 | SYNTHESIS §2 | "says branch protection must enforce human approval. The buyers who need a SOC 2 evidence pack are the ones least able to skip review" | As X31 | As X31 |
| X33 | PITCH, risks | "Dash0's own guidance says to keep human approval" | "Dash0's own guidance recommends Auto-approve, "not Auto-merge, for repositories in scope of an audit" (note 14)" | Auto-approve is an AI approval; the guidance does not say to keep human approval |
| X34 | SYNTHESIS §10 slide 3 | "Dash0 advises human approval" | "Dash0 advises auto-approve, not auto-merge, in repositories in scope of an audit (note 14)" | As X33 |
| X35 | FINAL §3 rung 2 | "wrong in 49–50% of comparisons, even 10 points apart" | "wrong in 49–50% of comparisons (47% even when the two were at least 10 points apart)" | L-E13-5: 0.49–0.50 overall; 47% in the 395 pairs at least 10 points apart |
| X36 | NEXT §1.5 (J1) | "without that family's systems the fooled gap had p = 0.055 (L-D8-4)" | "(L-D8-2, L-D8-4)" | The 0.055 figure is in L-D8-2; L-D8-4 records the robustness check |
| X37 | SYNTHESIS §1 paragraph | "under 5 escapes per 1,000 with a holdout of 10% or less" | "under 5 escapes per 1,000 of its agent PRs with a holdout of 10% or less" | Unit (L-E14-2; `E14_PREREG.md` X1) |
| X38 | SYNTHESIS §4 row 18 | "under 5 escapes per 1,000 with a holdout of 10% or less" | "under 5 escapes per 1,000 of its agent PRs ..." | As X37 |
| X39 | SYNTHESIS §3 Day 90 | "E10's pooled 1.70 per 1,000, in label units, implies about 17 (L-E10-2)" | "(L-E10-3)" | The 1.70 figure is in L-E10-3 |
| X40 | SYNTHESIS §8, path to $100M ARR | "signed budgets of 5–10 per 1,000" | "signed budgets of 5–10 per 1,000 agent PRs" | Unit (ECONOMICS §8 item 8; FINAL §8) |
| X41 | SYNTHESIS §10 slide 2 | "CI of the difference −3.0 to +21.1" | "CI of the difference −3.0 to +21.1 points" | Unit |
| X42 | SYNTHESIS §10 slide 3 | "Copilot, Dash0, Qodo, Claude Approvals and Devin approve PRs (Sep–Nov 2026)" | "Copilot, Dash0, Qodo and Claude Approvals approve PRs (Sep–Nov 2026); Devin's Autoapprover is in beta (note 15 gives no launch date)" | Note 15 dates the first four; Devin's docs are undated |
| X43 | SYNTHESIS §12 K2 | "If none accepts 5 or more per 1,000" | "5 or more per 1,000 agent PRs" | Unit |
| X44 | SYNTHESIS §12 K9 | "under 5 per 1,000 with a holdout of 10% or less" | "under 5 per 1,000 of its agent PRs ..." | Unit (FINAL §9 K9) |
| X45 | ECONOMICS summary item 3 | "It covered 12.0% at a budget of 5 and 19.0% at 10." | "It covered 12.0% of PRs pooled at a budget of 5 and 19.0% at 10 (7.3% and 14.2% at the median organisation)." | `randomized_lanes.json`; matches ECONOMICS §3 and SYNTHESIS row 14 |
| X46 | ECONOMICS §6 table | "Copilot, [bare model-family name], Dash0, Qodo, CodeRabbit and Devin approvers all shipped in H2 2026 (note 15)" | "Copilot (GA 28 Oct 2026), Dash0 and Qodo (18 Nov) and Claude Approvals (beta, 23 Nov) approvers shipped in H2 2026; CodeRabbit and Devin also approve or merge, with undated docs (note 15)" | Note 15 gives no 2026 date for CodeRabbit's or Devin's feature; the product is named as a product |
| X47 | SYNTHESIS front matter | Wording rule that quoted the term L-E14-7 retires | "no claim that buyers already run several vendors' AI reviewers (L-E14-7)" | Style rule: the term is never used, even in a rule |
| X48 | SYNTHESIS §6 | "Do not say [the retired term]: none of the 32 ..." | "Do not claim that buyers compare several vendors' AI reviewers today: none of the 32 ..." | As X47 |

## Trace: FINAL_THESIS.md

| ID | Claim (abridged) | Source | Status | Fix |
|---|---|---|---|---|
| F01 | Front matter: public data only; no pilots, no revenue; E15 pre-registered, not run; red-team seats and memos are role-play | Task state; `E15_PREREG.md`; RESULTS.md E15 status | OK | — |
| F02 | At least six companies let AI approve 19% to over 60% of their PRs without a human | Note 15 §4 (Intercom 19.2%, PostHog ~20%, Rewind ~40%, Dash0 46%, Vercel 58%, Customer.io "over 60%") | OK-EXT | — (Vercel: U2) |
| F03 | Searches of 9–10 Dec 2026 found no approver vendor publishing a post-merge escape rate, no product measuring lanes with a random holdout | Note 15 §1, §4, §5 | OK-EXT | — (absence hedged) |
| F04 | Reports escapes per 1,000 lane PRs with intervals in stated units, never certificates | Prototype README; L-E14-11 | OK | — |
| F05 | Estimated vs realized escapes 49.3 vs 49.7, label units, pooled over 32 organisations | L-E14-10 | OK | — |
| F06 | 0 of 32 could show, with a holdout of 10% or less, a 20% stand-in lane under 5 per 1,000 agent PRs | L-E14-2; RESULTS.md item 8 (E14 X1) | OK | — |
| F07 | Agents' receipts and claims mis-ranked them on benchmark tasks | L-E13-5, L-E13-6 | OK | — |
| F08 | Wedge B does not rest on AI judges failing, which D9 did not show | L-D9-1; `D9_verify.md` MAY CLAIM 1–2 | OK | — |
| F09 | Copilot approval counts toward required reviews since 28 Oct 2026, off by default | Note 15 §1 (GA 28 Oct 2026); note 14 (public preview from 1 Sep) | OK-EXT | — |
| F10 | Dash0 and Qodo released approval products on 18 Nov 2026 | Note 15 §1–2 | OK-EXT | — |
| F11 | Intercom 19.2% (over 93% agent-driven); PostHog ~20%; Rewind ~40%; Dash0 46% of merges; Vercel 58% (post 404); Customer.io "over 60%" undated | Note 15 §4 | OK-EXT | — (Vercel: U2) |
| F12 | Jellyfish: AI the only reviewer on 0.9% of merged PRs at the median customer, 12.8% at "leading" ones (November 2026) | ECONOMICS §1; note 15 summary item 6 (November 2026 data) | OK-EXT | — |
| F13 | GitHub's "no later human change request"; Dash0 "a decision nobody responds to counts as agreement" | Note 15 §1–2 (verified quote) | OK-EXT | — |
| F14 | No vendor publishes a post-merge escape rate for its own approvals (searches 9–10 Dec) | Note 15 §5 | OK-EXT | — |
| F15 | LeadDev survey (n=377): 22% track escaped defects | Note 15 §6 | OK-EXT | — |
| F16 | Auditors test that an approval exists, not that the code was right | Note 15 §5 table | OK-EXT | — |
| F17 | One fintech: 71 of 263 gated merges (27%) rested on an agent's approval through a human's account | Note 15 §6; 71/263 = 27.0% | OK-EXT | — |
| F18 | Stand-in 20% lanes: 10–16 escapes per 1,000 agent PRs (feedback unit, registered) or 4–8 (all lane PRs), against budgets of 2.5–5 | L-E14-3; `E14_PREREG.md` X1; `E14_verify_a.md` MAY CLAIM 2 | OK | — (source wording differs: U1) |
| F19 | Per lane PR: 22–46 per 1,000, or 54–89 per 1,000 lane PRs with feedback (median over organisations) | `redteam_checks.json` (E14 X1) | OK | — |
| F20 | Study D: 52 configurations, 30 models in 6 harnesses, 221 fresh 2026 tasks, 27,348 runs | RESULTS.md Study D (line 166) | OK | — |
| F21 | Within-task AUC 0.50 for a confident "done" | L-D-1 | OK | — |
| F22 | Hidden tests failed in 44.6% of 7,809 runs with "done", a tests-pass claim and green own tests | L-D-3 | OK | — |
| F23 | Record AUC 0.64–0.77 vs words 0.53–0.60 | L-D-8 | OK | — |
| F24 | 145k PRs with feedback: +1.8 points on the regex label (base 10.3%); +2.1 most precise; +0.2 to +0.5 third-party | L-E1-1 (may-say verbatim) | OK | — |
| F25 | Receipts wrong in 49–50% of comparisons; hidden tests 15–19% | L-E13-5 | FIXED | X35 (47% at ≥10 points apart) |
| F26 | Completion claims wrong about 4 times in 10 | L-E13-6 | OK | — |
| F27 | Blind reviewer AUC 0.71–0.74; passed 28–30% of failed completions; 200 cases per view | L-D5-1 | OK | — |
| F28 | D8 (138 tasks, 457 cases): 0.41 vs 0.34, 7 points, p<0.001 | L-D8-1 | OK | — |
| F29 | Fooled by 40% vs 29%, exact p=0.008, fragile | L-D8-2, L-D8-6 | OK | — |
| F30 | AI silence before any human: 6.89% to 6.40% | L-E9-3 | OK | — |
| F31 | Without that family's systems H1 held; fooled gap 43% vs 33%, p=0.055 | L-D8-2 | OK | — |
| F32 | Harness text in 119 of 200 D5 and 319 of 457 D8 case files; all weak-tier systems swelike-family | L-D5-1; L-D8-1; `harness_cue_verify.md` line 251 | OK | — |
| F33 | H1 loses p<0.05 only at ≥8.3 points, H2 at 5; D9 measured 1.4–2.1 | L-D8-5, L-D8-6, L-D9-15 | OK | — |
| F34 | D8's interval for the gap reaches 6.9; at ≥5 points H2 is 23 vs 14, p=0.094 | L-D8-6 | OK | — |
| F35 | D5: 65% (0.52–0.77) within one harness-text status, 79% (0.67–0.89) across | L-D5-6 | FIXED | X21 (source added) |
| F36 | The trace view's 0.74 was not checked | L-IMP-1; L-D5-1 (trace view not reproduced) | FIXED | X21 (added) |
| F37 | Record AUC 0.72 pooled vs 0.61 claims; 0.52 within one repository | L-E2-1 | OK | — |
| F38 | Riskiest 20% by record 1.33x [1.21, 1.42]; ~1.25x typical large owner | L-E7b-3; RESULTS.md E7b | FIXED | X20 (owner definition) |
| F39 | Random lane opened in all 32: 6.35% pooled, 3.5% median | L-E10-2 | OK | — |
| F40 | Lane PRs failed at 0.98 times the reviewed rate | L-E10-5; `E10_verify.md` may-claim 6 | OK | — |
| F41 | 50 draws: within budget, label units, in 30 of 32 vs 22 network; median draw 6 of 32 over (11 primary) | L-E10-4; `E10_verify.md` may-claim 5, may-not 1 | OK | — |
| F42 | Pooled 1.70 per 1,000 label units ≈ 2.3–3.3 in defect units vs a budget of 2.5 | L-E14-5 | OK | — |
| F43 | Lagged bound beaten in 59 of 303 organisation-periods (19.5%) | L-E14-9 | OK | — |
| F44 | Lane ignored any approver; no approver holdout run on outcomes | L-E10-5; prototype example | OK | — |
| F45 | D9: 14 systems, 110 tasks, pre-registered | RESULTS.md D9; L-D9-1 | OK | — |
| F46 | H1: 23.5% vs 13.4% at 50 tasks; +10.1 [−3.0, +21.1]; materiality moot | L-D9-1; `D9_verify.md` MAY CLAIM 1, MAY NOT 5 | OK | — |
| F47 | H2: 48.9% vs 23.5%; +25.4 [+4.0, +40.9]; systems −4.2 to +46.2 | L-D9-2 | OK | — |
| F48 | H3: 21.5%→13.4% vs 26.6%→23.5%; +5.0 [+0.8, +7.0]; 100 tasks 19.4% vs 5.7%, descriptive | L-D9-3 | OK | — |
| F49 | 630 of 660 swelike-py cases marked; 1.4–2.1 points lower; H1 lower bound −1.2 to −0.5 | L-D9-15 | OK | — |
| F50 | 742 of 1,540 (48%) re-review by 15 fresh reviewers, ~2 points higher, same discrimination; 388 (25%) batch breach, no effect | L-D9-14 | OK | — |
| F51 | Label precision 0.59, recall 0.31, 400 PRs, one AI annotator, no human adjudication | L-E14-4 | OK | — |
| F52 | One public quarter reused across 40+ designs | RESULTS.md (line 34); red team attack 11 | OK | — |
| F53 | Transluce 34.7% (Aug 2026); METR "overclaim often" (May 2026) | Note 05 | OK-EXT | — |
| F54 | CALM, JudgeBench, CodeJudgeBench; Dorner et al. (no more than half) | Note 17 | OK-EXT | — |
| F55 | Wen et al. 2024: 29.6% to 47.9% | Note 17 | OK-EXT | — |
| F56 | Novelty (D1 census, D8 test), hedged; none claimed for E13, D9, E7b | Notes 05, 17; L-D8-1 | OK-EXT | — |
| F57 | Agent approving through a human's account untested; X11 not run | NEXT §1.2; prototype | OK | — |
| F58 | Commit-reveal HMAC-SHA256 designations; seed custody | Prototype README and tests | OK | — |
| F59 | Running Fix: exact and always-valid intervals; lane-vs-control descriptive | Prototype; NEXT §2.5 | OK | — |
| F60 | Fast lane sized to an expected escape budget, live estimate, always-valid interval; CUSUM drift alarm, circular replay test; realized escapes not promised | L-E14-11, L-E14-13 | OK | — |
| F61 | GitHub has no approval API | Red team attack 10 | OK-EXT | — |
| F62 | 5,000 × 20% × 10% ≈ 100 audits; 10,000 → 200 | Arithmetic; NEXT §2.4 | OK | — |
| F63 | At 10,000 a quarter tells 5 from 50 per 1,000 lane PRs, not from 10 | NEXT §2.4 table (recomputed) | OK | — |
| F64 | 0 escapes in 100 audits leaves an upper bound of 36 per 1,000 lane PRs | Clopper–Pearson: 1 − 0.025^(1/100) = 0.036 | OK | — |
| F65 | 20 vs 10 per 1,000, 200 audits per arm: power ≈ 0.13 | NEXT §2.5; recomputed 0.128 | OK | — |
| F66 | 5 per 1,000 agent PRs ≈ 25–28 per 1,000 lane PRs | 5 ÷ 0.2 = 25; 5 ÷ 0.18 = 27.8 | OK | — |
| F67 | Stand-ins failed at 22–89 per 1,000 lane PRs | `redteam_checks.json` | OK | — |
| F68 | Showing a lane meets 2.5 needs about 40,000 agent PRs a quarter | NEXT §2.4 (recomputed) | OK | — |
| F69 | $50–210 an audit; 100–200 audits ≈ $5–42k a quarter | ECONOMICS §3–4; 100 × $50, 200 × $210 | OK | — |
| F70 | Token scopes: Pull requests, Commit statuses, Checks read; Contents optional | `mainprise/README.md` | OK | — |
| F71 | Fields kept and dropped | `mainprise/README.md` | OK | — |
| F72 | One repository per call; ≥2 extra API calls per closed PR; no rate-limit handling | `mainprise/README.md`; `mainprise/github.py` | OK | — |
| F73 | 36 tests pass | pytest, 10 Dec 2026: 36 passed | OK | — |
| F74 | Demo: microsoft, AIDev Oct–Dec 2025, 10%, 131 of 1,368, 9 escapes, 68.7 per 1,000 lane PRs (31.9–126.4) | `mainprise/examples/running_fix_example.md`; Clopper–Pearson recomputed | OK | — |
| F75 | 85.7% of those PRs had a human approval | 1,173 / 1,368 = 85.7% | OK | — |
| F76 | Agent spend about $1–1.5M a year at one buyer (role-play) | `redteam/vp_eng_buyer.md` line 106 | OK-EXT | — |
| F77 | Wedge B candidate price $15k advisory, $40–60k a year | `candidates/T5_wildcard.md` §10 | OK-EXT | — |
| F78 | Six organisations (1,000+ agent PRs Q1 2026, 50+ second product): ≥4 points; 54–159 PRs in three; main product 6–33 points less | L-E13-2; RESULTS.md E13 eligibility | OK | — |
| F79 | D9 audit quote on production and independence | `D9_verify.md` lines 322–323 | OK | — |
| F80 | Same-vendor review: −2.6 points (95% CI −11.8 to +6.0); blind to gaps under ~10 points | L-E9-7 | OK | — |
| F81 | A 50/50 quarter detects about a 5-point merge-rate difference | L-E13-4 | OK | — |
| F82 | Failure-report gaps vanished without operators' own comments | L-E13-3 | OK | — |
| F83 | Product ~6%, repository ~1/3 of failure-report variance | L-E4-1 | OK | — |
| F84 | E13 passed narrowly, mostly on merge rate | L-E13-1 | OK | — |
| F85 | Wedge-B test: fewer than 2 of the first 3 pilots | NEXT §3.8 | OK | — |
| F86 | §5 table: companies, backers, products | Notes 12 and 15; candidates/T5 §7 | OK-EXT | — |
| F87 | RL environments $200–2,000 a task | Note 01 | OK-EXT | — |
| F88 | LangSmith samples 10% (docs' example); none of 13 vendor pages publishes judge recall | Note 17 | OK-EXT | — |
| F89 | 208,145 of 248,641 AI-reviewed agent PRs reviewed by the product that wrote them | Note 15 | OK-EXT | — |
| F90 | PagerDuty planned, Rootly proposed, Rewind quarterly sampling | Note 15 §4–5 | OK-EXT | — |
| F91 | The gap: no product found running a randomized holdout graded by post-merge outcomes | Note 15; note 13 | OK-EXT | — (hedged) |
| F92 | SF Data quotes; "$100M+" run rate is a company claim | Note 07 | OK-EXT | — |
| F93 | Data-line yield about $0.13M a year | ECONOMICS §7 | OK | — |
| F94 | Agents started over 40% of GitHub PRs in September 2026 | Note 15 (Octoverse, 28 Oct 2026, verified) | OK-EXT | — |
| F95 | AICPA comments due 15 Jan 2027 | Note 14 | OK-EXT | — |
| F96 | Copilot approvals off by default, not in the API | `redteam/incumbent_pm.md` (role-play quoting GitHub docs) | OK-EXT | — |
| F97 | If adopted, AICPA draft from 31 Dec 2027, early adoption permitted | Note 14 | OK-EXT | — |
| F98 | Dash0 compliance guidance (3 Dec 2026) | Note 14 line 117; note 15 §5 | FIXED | X31 |
| F99 | Dodge 1943; Robbins 1970; Howard et al. 2021 | Classical references | OK-EXT | — |
| F100 | GitHub 20–28 engineer-weeks; a buyer about $16k (role-play) | `REDTEAM_SUMMARY.md` attack 7; `vp_eng_buyer.md` line 78 | OK-EXT | — |
| F101 | Network lane 2.10 vs 2.22 per 1,000 PRs | L-E8-5 | OK | — |
| F102 | Network drift guard 1.49 vs 1.51; budget-breaking drifts local | L-E12-3, L-E12-4 | OK | — |
| F103 | No large public organisation ran two independent AI reviewers on 50+ PRs each | L-E14-7 | OK | — |
| F104 | Pricing $10–15k pilot; $25k up to 10,000; $60k up to 40,000 | SYNTHESIS §8 (assumption) | OK | — |
| F105 | Audit programme ≈ $95k with margin (300 deep audits) | ECONOMICS §8 item 5 ($63k × 1.5) | OK | — |
| F106 | ECONOMICS §6 central $200 an audit or $60k a year, below the $210 cost | ECONOMICS §6, §3–4 | OK | — |
| F107 | SOC 2 audit plus GRC $24–49k | ECONOMICS summary | OK | — |
| F108 | Skipped review ≈ $50; net ≈ $29 × coverage per agent PR | ECONOMICS §3–4 | OK | — |
| F109 | Break-even $29 ÷ (0.9 × rate) ≈ $500–1,000; $536 / $990 smoothed (19 organisations); registered $1,809 (13, median zero escapes) | L-E14-6 | OK | — |
| F110 | Role-played buyer: $870, excluding CI-catchable defects | `vp_eng_buyer.md` lines 41, 49 | OK | — |
| F111 | 32 of 11,097 owners with 500+ agent PRs in Jan–Mar 2026 | ECONOMICS §1; `randomized_lanes.json` | OK | — |
| F112 | P1 central $26M (2027) to $98M (2029); P2 $32M to $140M | ECONOMICS §6 | OK | — |
| F113 | Wedge A check: 625 / 2,500 organisations × $25–60k = $16–38M / $63–150M | ECONOMICS §6; arithmetic | OK | — |
| F114 | Low and high cases differ about 1,000-fold | ECONOMICS §6 | OK | — |
| F115 | $100M ARR ≈ 1,000 × $100k; §8 item 8 conditions | ECONOMICS §8 item 8 | OK | — |
| F116 | Wedge B candidate 1,000–3,000 organisations × $50k = $50–150M | `candidates/T5_wildcard.md` §10 | OK-EXT | — |
| F117 | Without B, $20–60M acquisition (role-play) | `judging/GP_memo.md` §6 | OK-EXT | — |
| F118 | A strict budget shrinks lanes to ~3.5% at the median (2.5) or 12% pooled (5) | L-E10-2, L-E10-8; `randomized_lanes.json` | FIXED | X19 |
| F119 | About a 56% chance a year of an over-budget quarter | Statistician seat; 1 − (26/32)^4 = 0.56 | OK | — |
| F120 | K1–K4 and K7 dates, thresholds and status | NEXT §3; SYNTHESIS §12 | OK | — |
| F121 | K5 definition and date (12 Mar 2027) | NEXT §2.7; L-E14-4 | OK | — |
| F122 | K6 did not fire; K9 fired (0 of 32); K8 E13 did not fire, E12 fired | L-E14-8; L-E14-2; L-E13-1; L-E12-1 (H1–H5 not met) | OK | — |
| F123 | Customer-question kills, under $250k a year | `REDTEAM_SUMMARY.md` §5 (line 159) | OK-EXT | — |
| F124 | Security review 6–10 weeks; buyer's limit 3 weeks (role-play) | `vp_eng_buyer.md` lines 80, 104 | OK-EXT | — |
| F125 | Plan: E15 14–21 Dec; X7 when Apr–Nov 2026 data are reachable; X11 and spike 28 Dec–4 Jan; AICPA letter by 15 Jan | NEXT §1.2–1.4; note 14 | OK | — |
| F126 | Ask: 20 conversations by 18 Jan 2027; five auditor answers by 12 Feb 2027; pilots $10–15k; decision memo 8 Mar 2027 | NEXT §3; SYNTHESIS §11 | OK | — |

## Trace: PITCH_MEMO.md

| ID | Claim (abridged) | Source | Status | Fix |
|---|---|---|---|---|
| P01 | Front matter: public data only; no pilots, no revenue; seats and memo are role-play | Task state | OK | — |
| P02 | Mainprise reports escapes as an estimate with an interval in stated units | Prototype README; L-E14-11 | OK | — |
| P03 | Copilot approval counts since 28 Oct 2026, off by default; Dash0 and Qodo 18 Nov 2026 | Note 15 §1–2 | OK-EXT | — |
| P04 | Six companies: Intercom 19.2%, PostHog ~20%, Rewind ~40%, Dash0 46% of merges, Vercel 58% (404), Customer.io "over 60%" (undated) | Note 15 §4 | OK-EXT | — (Vercel: U2) |
| P05 | No approver vendor publishes a post-merge escape rate (searches 9–10 Dec 2026) | Note 15 §5 | OK-EXT | — |
| P06 | Auditors test that an approval exists, not that the code was right | Note 15 §5 | OK-EXT | — |
| P07 | Stand-in 20% lanes: 10–16 per 1,000 agent PRs (registered unit) or 4–8 (all lane PRs) vs budgets of 2.5–5 | L-E14-3; `E14_PREREG.md` X1; `E14_verify_a.md` MAY CLAIM 2 | OK | — (U1) |
| P08 | Study D: 52 configurations, 30 models, 6 harnesses, 221 tasks, 27,348 runs | RESULTS.md Study D | OK | — |
| P09 | Within-task AUC 0.50 | L-D-1 | OK | — |
| P10 | 44.6% of 7,809 runs failed hidden tests despite all three signals | L-D-3 | OK | — |
| P11 | Receipts wrong in 49–50% of comparisons; hidden tests 15–19% | L-E13-5 | OK | — |
| P12 | Completion claims wrong about 4 times in 10 | L-E13-6 | OK | — |
| P13 | AUC 0.71–0.74; passed 28–30% of failed completions | L-D5-1 | OK | — |
| P14 | D8 (138 tasks): 7 points, 0.41 vs 0.34, p<0.001 | L-D8-1 | OK | — |
| P15 | Fooled 40% vs 29%, exact p=0.008 | L-D8-2 | OK | — |
| P16 | Fragile: loses p<0.05 at 5 points; D8 interval reaches 6.9; D9 measured 1.4–2.1 | L-D8-6; L-D9-15 | OK | — |
| P17 | First result loses p<0.05 only at a text cost of 8.3 points or more | L-D8-5 | FIXED | X22 |
| P18 | Without that family's systems, fooled gap p=0.055 | L-D8-2 | OK | — |
| P19 | In D8 the harness text tracks tier | `harness_cue_verify.md` line 251 | OK | — |
| P20 | D5: 65% (0.52–0.77) within one harness-text status | L-D5-6 | FIXED | X23 (added) |
| P21 | D9 H1 in the audit's words: 23.5% vs 13.4%; +10.1 [−3.0, +21.1]; could not separate, did not show equal | L-D9-1; `D9_verify.md` MAY CLAIM 1 | OK | — |
| P22 | 630 of 660 marked; 1.4–2.1 points; lower bound −1.2 to −0.5 | L-D9-15 | OK | — |
| P23 | 742 of 1,540 (48%), ~2 points higher; 388 (25%) batch breach, no detectable effect | L-D9-14 | OK | — |
| P24 | Scope: 14 systems, 110 tasks, one family, one prompt; "We do not claim AI judges cannot rank agents" | L-D9-1; `D9_verify.md` | OK | — |
| P25 | Random lane opened in all 32 large organisations (3.5% at the median) | L-E10-2 | OK | — |
| P26 | 49.3 vs 49.7, label units, pooled | L-E14-10 | OK | — |
| P27 | 0 of 32; K9 fired | L-E14-2 | OK | — |
| P28 | Label precision 0.59, recall 0.31, 400 PRs, one AI annotator; no human reference yet | L-E14-4 | OK | — |
| P29 | E15 pre-registered, not run | `E15_PREREG.md`; task state | OK | — |
| P30 | One public quarter reused across 40+ designs | RESULTS.md; red team attack 11 | OK | — |
| P31 | Known work: Transluce, METR, JudgeBench, Wen et al.; novelty of D1 and D8 hedged | Notes 05, 17 | OK-EXT | — |
| P32 | Self-hosted, read-only token, no code or comment text kept | `mainprise/README.md` | OK | — |
| P33 | X11 has not run | NEXT §1.2 | OK | — |
| P34 | Commit-reveal HMAC-SHA256; seed held by Mainprise or the auditor, or a beacon round published after the period | `mainprise/README.md` (beacon section) | OK | — |
| P35 | Running Fix: exact and always-valid intervals; descriptive comparisons | Prototype | OK | — |
| P36 | 5,000 × 20% × 10% ≈ 100 audits; 10,000 tells 5 from 50, not 10 | NEXT §2.4 (recomputed) | OK | — |
| P37 | Audits cost about $5–42k a quarter | ECONOMICS §3–4; FINAL §4 | OK | — |
| P38 | Optional fast lane quote; CUSUM alarm; `checks:write`; spike not run; realized escapes never promised | L-E14-11, L-E14-13; NEXT §1.3 | OK | — |
| P39 | Prototype: no word starting "certif", no rate without units; 36 tests pass; one repository per call | Prototype; pytest 36 passed | OK | — |
| P40 | Demo: microsoft, Oct–Dec 2025, 10%, 131 of 1,368, 9 escapes, 68.7 (31.9–126.4); 85.7% human-approved | `running_fix_example.md`; recomputed | OK | — |
| P41 | Agent spend $1–1.5M a year at one buyer (role-play) | `vp_eng_buyer.md` line 106 | OK-EXT | — |
| P42 | Same-vendor softness undetectable under ~10 points | L-E9-7 | OK | — |
| P43 | Six organisations qualify; three with 54–159 PRs; main product 6–33 points less | L-E13-2 | OK | — |
| P44 | 50/50 quarter detects ~5 points | L-E13-4 | OK | — |
| P45 | Product ~6%, repository ~1/3 of variance | L-E4-1 | OK | — |
| P46 | Wedge-B test: fewer than 2 of the first 3 pilots | NEXT §3.8 | OK | — |
| P47 | Field table: none of 13 vendor pages publishes judge recall; LangSmith samples traces | Note 17 | OK-EXT | — |
| P48 | 208,145 of 248,641 reviewed by the product that wrote them (mostly 2024–25) | Note 15 | OK-EXT | — |
| P49 | Analytics, in-house designs (PagerDuty planned, Rootly proposed, Rewind bot comments), wedge-B field | Note 15 §2–5; candidates/T5 §7 | OK-EXT | — |
| P50 | No product found running a randomized holdout graded by outcomes (searches 9–10 Dec) | Note 15; note 13 | OK-EXT | — |
| P51 | SF Data quote "naïve user approval ..." | Note 07 | OK-EXT | — |
| P52 | Data line about $0.13M a year | ECONOMICS §7 | OK | — |
| P53 | Pricing $10–15k; $25k; $60k; audit programme ~$95k vs $24–49k | SYNTHESIS §8; ECONOMICS §8 item 5, summary | OK | — |
| P54 | Break-even ~$500–1,000; $536 ($990 smoothed) over 19; registered $1,809 over 32 rests on 13 with median zero | L-E14-6 | OK | — |
| P55 | Buyer's $870, excluding CI-catchable ones | `vp_eng_buyer.md` lines 41, 49; L-E14-6 | FIXED | X24 |
| P56 | 32 of 11,097 owners had 500+ agent PRs in Jan–Mar 2026 | ECONOMICS §1; `randomized_lanes.json` | OK | — |
| P57 | Rough check $16–38M (2027) to $63–150M (2029); ~1,000-fold spread | ECONOMICS §6; FINAL §8 arithmetic | OK | — |
| P58 | $100M ARR needs wedge B; $20–60M acquisition (role-play) | ECONOMICS §8 item 8; `GP_memo.md` §6 | OK-EXT | — |
| P59 | GitHub 20–28 engineer-weeks; a buyer ~$16k (role-play) | `REDTEAM_SUMMARY.md` attack 7 | OK-EXT | — |
| P60 | No network effect in this data | L-E8-5, L-E12-3, L-E12-4 | FIXED | X25 |
| P61 | A quarter not held out cannot be backfilled; record belongs to the buyer | FINAL §7 (design property) | OK | — |
| P62 | 200-PR check would be the program's first human reference (K5) | L-E14-4; NEXT §2.7 | OK | — |
| P63 | 6–10 week security review; plan assumes 3 weeks (role-play) | `vp_eng_buyer.md` lines 80, 104 | OK-EXT | — |
| P64 | Copilot approvals off by default and not in the API; AICPA if adopted from 31 Dec 2027 (early adoption permitted) | `incumbent_pm.md`; note 14 | FIXED | X26 |
| P65 | Dash0's guidance | Note 14 line 117 | FIXED | X33 |
| P66 | K1: under 3 of 20 sign a $10k+ pilot by 23 Feb 2027; wedge-B kill under $250k a year | NEXT §3; `REDTEAM_SUMMARY.md` §5 | OK | — |
| P67 | 90 days at $0; 20 conversations by 18 Jan 2027; auditors by 12 Feb; signing 23 Feb; memo 8 Mar | FINAL §10; NEXT §3 | OK | — |
| P68 | Ask: AI approver on 5,000+ agent PRs a quarter; pilots $10–15k; seed after 8 Mar 2027 | FINAL §10 | OK | — |

## Trace: NEXT_EXPERIMENTS.md

| ID | Claim (abridged) | Source | Status | Fix |
|---|---|---|---|---|
| N01 | Front matter: a plan; nothing run unless stated; no pilots, no revenue | Task state | OK | — |
| N02 | Priority table: E15 14–21 Dec; buyers by 18 Jan, auditors by 12 Feb; X11 and spike 28 Dec–4 Jan; installs 1–23 Feb; X7 when Apr–Nov 2026 data are reachable | FINAL §10; SYNTHESIS §11 (after X14) | OK | — |
| N03 | 90-day dates: signing 23 Feb 2027, memo 8 Mar 2027 | FINAL §10 | OK | — |
| N04 | E15 pre-registered and revised, not run; no E15 number exists | `E15_PREREG.md`; RESULTS.md "E15" | OK | — |
| N05 | E15 data: about 179k merged by 2 March 2026; outcome rates are lower bounds | `E15_PREREG.md` (179,061 merged by 2026-03-02; "The central limit") | OK | — |
| N06 | E15 reading rule (30% / 50% thresholds; Gate 1 precision 0.70) | `E15_PREREG.md` | OK | — |
| N07 | Illustrative MDEs: 3.5 per 1,000 closed PRs pooled at a 10% lane; median organisation 609 merged PRs a quarter, 20.5 per 1,000 at a 50% split | `E15_PREREG.md` MDE table | OK | — |
| N08 | Fintech 71 of 263 (27%), the only private figure | Note 15 §6 | OK-EXT | — |
| N09 | X11 thresholds (1%, 5%) proposed; ledger counts non-bot approvals as human | Plan; prototype | OK | — |
| N10 | Spike design and reading rule; GitHub approval constraints | Red team attack 10; incumbent seat | OK-EXT | — |
| N11 | X7: AIDev snapshot ends 31 March 2026; GitHub access reached one repository | `E14_PREREG.md` (line 9) | OK | — |
| N12 | X7 freezes R-ALL at B = 2.5 per 1,000 PRs in label units; CUSUM chosen on dev (L-E14-13); 28 / 24 of 32 reading rule | L-E14-13; red team | OK | — |
| N13 | J1: fooled gap p = 0.055 without that family's systems | L-D8-2 (number), L-D8-4 (robustness check) | FIXED | X36 (added L-D8-2) |
| N14 | J1: harness text in 119 of 200 D5 and 319 of 457 D8 files; 8.3 / 5 points; D9 1.4–2.1; 6.9; 23 vs 14, p = 0.094 | `harness_cue_verify.md`; L-D8-5, L-D8-6; L-D9-15 | OK | — |
| N15 | All weak-tier systems swelike-family; 630 of 660 marked | `harness_cue_verify.md` line 251; L-D9-15 | OK | — |
| N16 | D8's 457 cases, D9's 1,540 cases; 110 python tasks | L-D8-1; L-D9-14 | OK | — |
| N17 | Wedge B rests on production and independence (D9 audit MAY CLAIM 2) | `D9_verify.md` lines 322–323 | OK | — |
| N18 | J2 data: 6 organisations, 54–159 PRs in three | L-E13-2 | OK | — |
| N19 | Release-close rule shares the CUSUM's circularity | L-E14-13 | OK | — |
| N20 | E13: main product 6–33 points less in every owner | L-E13-2 | OK | — |
| N21 | X6 thresholds $870 and $1,500; coin flip at about $500–1,000 | `E14_PREREG.md` X6; L-E14-6 | OK | — |
| N22 | Data-line yield about $0.13M a year | ECONOMICS §7 | OK | — |
| N23 | Closed items: no network lead time (L-E12-2, L-E12-4); stratification null (L-E14-14); 0 of 32 (L-E14-2); no X5 design met the rule (L-E14-8); two independent reviewers 0 of 32 (L-E14-7) | Ledger rows as cited | OK | — |
| N24 | Qualification: 5,000+ agent PRs a quarter gives about 100 audits | Arithmetic | OK | — |
| N25 | Security review limit 3 weeks; 6–10 weeks expected (role-play) | `vp_eng_buyer.md` lines 80, 104 | OK-EXT | — |
| N26 | Pilot $10–15k (SYNTHESIS §8, assumption) | SYNTHESIS §8 | OK | — |
| N27 | Fetcher limits | `mainprise/README.md`; `github.py` | OK | — |
| N28 | Designation rule `HMAC-SHA256(seed, key) / 2^256 < share`; probation 50% for the first 50 PRs | `mainprise/README.md` (line 15; probation example) | OK | — |
| N29 | Beacon round published after the period; commit-reveal stops choosing after the fact, not advance knowledge | `mainprise/README.md` (lines 144–148) | OK | — |
| N30 | Power table §2.4 (all cells) | Recomputed (Clopper–Pearson at the expected count) | OK | — |
| N31 | 5 ÷ (0.2 × 0.9) ≈ 28 per 1,000 lane PRs; 2.5 ≈ 14 | Arithmetic | OK | — |
| N32 | X1 rates: 4–8 per lane PR, 10–16 registered unit; 22–46 or 54–89 per 1,000 lane PRs | L-E14-3; `redteam_checks.json` | OK | — (U1) |
| N33 | Label recall 0.31 | L-E14-4 | OK | — |
| N34 | Demo 68.7 (31.9–126.4); 85.7% human-approved | `running_fix_example.md` | OK | — |
| N35 | No organisation could show a 20% lane under 5 per 1,000 with ≤10% holdout | L-E14-2 | OK | — |
| N36 | Audit cost: 200 × $210 ≈ $42k; 200 × $50 ≈ $10k; 100 audits ≈ $21k and $5k | ECONOMICS §3, §4.1; arithmetic | OK | — |
| N37 | Lane vs control power about 0.13 | Recomputed 0.128 | OK | — |
| N38 | Ledger writes per-person rows today | Prototype `ledger.json` | OK | — |
| N39 | K5 definition; first human reference; 0.31 from one AI annotator on 400 PRs | L-E14-4 | OK | — |
| N40 | Live-lane power: 2.7-point excess at power about 0.8 (statistician seat) | Statistician seat; normal approximation here gives about 0.76 | OK-EXT | — (attributed to the seat) |
| N41 | Across-pilot kills K1, K5, K4 with dates | FINAL §9 | OK | — |
| N42 | Receipts 49–50%; claims about 4 in 10 | L-E13-5, L-E13-6 | OK | — |
| N43 | D9 MAY CLAIM 1–3 quoted whole | `D9_verify.md` lines 318–326; L-D9-1, L-D9-2 | OK | — |
| N44 | D9 caveats, including "most systems were underrated, by 5 to 7.5 points on average" | `D9_verify.md` required caveats 1–11 (caveat 6 prescribes this wording) | OK | — |
| N45 | Same-vendor review: −2.6 (−11.8 to +6.0); under about 10 points | L-E9-7 | OK | — |
| N46 | Agent-spend owner at $250k a year or more | `REDTEAM_SUMMARY.md` §5 | OK-EXT | — |
| N47 | Repository ~1/3, product ~6% of variance | L-E4-1 | OK | — |
| N48 | Main product 6–33 points less (merge rate not enough) | L-E13-2 | OK | — |
| N49 | A 50/50 quarter detects about 5 points | L-E13-4 | OK | — |
| N50 | Sample sizes §3.5 (385; 1,531; 4,231; 2,316; 10,793) | Recomputed (two-proportion normal formula) | OK | — |
| N51 | Howard et al. 2021 confidence sequences | Classical reference | OK-EXT | — |
| N52 | Wedge-B kill; $20–60M on wedge A alone (role-play memo) | `GP_memo.md` §6; FINAL §8 | OK-EXT | — |
| N53 | Ten customer questions, kills and dates | `REDTEAM_SUMMARY.md` §5; FINAL §9 | OK | — |
| N54 | Paper 1 evidence: AUC 0.50; 44.6% of 7,809; L-E13-5/6; D9 with eleven required caveats | L-D-1; L-D-3; `D9_verify.md` (11 caveats) | OK | — |
| N55 | Paper 3: 0.98; 49.3 vs 49.7; bound beaten about one time in nine; 0 of 32; L-E12-2; L-E14-14 | L-E10-5; L-E14-10; L-E14-11 (89.2% within); L-E14-2 | OK | — |
| N56 | Paper 4: precision 0.59, recall 0.31, 400 PRs, one AI annotator | L-E14-4 | OK | — |
| N57 | Paper 5: 0.506 to 0.519; 1.33x (about 1.25x typical); 1.10x; 2.11x | L-E7b-1 to L-E7b-5 | OK | — |
| N58 | Start-first list (dates as above) | FINAL §10 | OK | — |

## Trace: SYNTHESIS.md

| ID | Claim (abridged) | Source | Status | Fix |
|---|---|---|---|---|
| S01 | Front note: red team's 15 edits applied; E15 not run; RESULTS.md governs | `REDTEAM_SUMMARY.md` §6 (15 numbered edits) | OK | — |
| S02 | No customer pilots, no revenue; replay results exploratory | Task state | OK | — |
| S03 | Judges: T1 GP fundability 6, MOAT copy safety 3, T2 5; T1's core claim inside `E10_verify.md` may-claim 2, 5, 6, 8 | `judging/` memos; `E10_verify.md` | OK | — |
| S04 | T2: $24–49k compliance budget | ECONOMICS summary | OK | — |
| S05 | E11: no signal known before review raised coverage under the budget | `E11_verify.md` may-claim 2, 5 | OK | — |
| S06 | Buyers run AI-approval lanes of 19% to over 60% of PRs | Note 15 §4 | FIXED | X01 |
| S07 | E13 passed by its registered rules, narrowly and mostly on merge rate | L-E13-1 | OK | — |
| S08 | Wording rules (unit with "within budget", expected escapes only, no network claims, no claim that judges cannot rank) | L-E14-2, L-E14-5, L-E14-11, L-E12-3, L-D9-1, L-E14-7 | OK | — |
| S09 | Copilot approval counts since 28 Oct 2026 (off by default); others approve | Note 15 §1–2 | OK-EXT | — |
| S10 | No vendor publishes a post-merge escape rate; no product runs a random holdout of live approvals | Note 15 §1, §5 | OK-EXT | — |
| S11 | No large organisation could hold a 20% stand-in lane under 5 escapes per 1,000 of its agent PRs with ≤10% holdout | L-E14-2 | FIXED | X37 (unit) |
| S12 | Random lane opened in all 32; within budget in comment-label units in 30 | L-E10-2, L-E10-4 | OK | — |
| S13 | Pooled 1.70 ≈ 2.3–3.3 in defect units vs 2.5 | L-E14-5 | OK | — |
| S14 | 3.5% at the median at a strict budget | L-E10-2 | OK | — |
| S15 | Break-even below about $500–1,000, a coin flip | L-E14-6 | OK | — |
| S16 | E13: six organisations, ≥4 points; not causal | L-E13-2 | OK | — |
| S17 | Receipts wrong about half the time, even 10 points apart; hidden tests 15–19%; claims 4 in 10 | L-E13-5, L-E13-6 (may-say wording) | OK | — |
| S18 | D9 H1: 23.5% vs 13.4%; +10.1 [−3.0, +21.1]; not blind to harness class | L-D9-1; `D9_verify.md` | OK | — |
| S19 | Six organisations; a 50/50 quarter detects about 5 points, not 3 | L-E13-4 | OK | — |
| S20 | §2 field table: backers | Note 12 | OK-EXT | — |
| S21 | Approvers grade themselves with pre-merge proxies | Note 15 §1 | OK-EXT | — |
| S22 | Why now: Copilot preview 1 Sep, GA 28 Oct; agents over 40% of PRs in September; GitHub metrics 17 Nov; Dash0 and Qodo 18 Nov; Claude Approvals beta 23 Nov; AICPA comments due 15 Jan 2027 | Notes 14, 15 | OK-EXT | — |
| S23 | Copilot approvals off by default, path globs, not in the API | `incumbent_pm.md` (role-play, GitHub docs) | OK-EXT | — |
| S24 | AICPA draft, if adopted, from 31 Dec 2027 | Note 14 | FIXED | X02 |
| S25 | Dash0's compliance guidance | Note 14; note 15 §5 | FIXED | X32 |
| S26 | [An investor lead list; removed from the public version on 10 Dec 2026] | Note 12 §6 | OK-EXT | — |
| S27 | GitHub exposes no approval API | Red team attack 10 | OK-EXT | — |
| S28 | Label precision 0.59, recall 0.31 against blind annotation of 400 PRs | L-E14-4 | OK | — |
| S29 | Prototype demo: 1,368 lane PRs, 131 designated, 9 escapes, 68.7 (31.9–126.4) | `running_fix_example.md` | OK | — |
| S30 | Fintech: 71 of 263 (27%) | Note 15 §6 | OK-EXT | — |
| S31 | A strict budget cannot be shown for a 40% lane from a 10% holdout | Red team attack 1 | OK-EXT | — |
| S32 | Day 30: 10–16 per 1,000 agent PRs (registered unit) or 4–8 | L-E14-3; `E14_PREREG.md` X1 | FIXED | X03 (U1) |
| S33 | CUSUM drift alarm (L-E14-13); 200-PR check (K5) | L-E14-13 | OK | — |
| S34 | At 10,000 agent PRs, 2.5 allows 25 escapes; pooled 1.70 implies about 17 | L-E10-3 (1.70); arithmetic | FIXED | X39 (cited L-E10-2) |
| S35 | Poisson test median power 0.26 at twice the budget | L-E10-3 | OK | — |
| S36 | Realized escapes beat the bound in about 11% of organisation-draws, even without drift | L-E14-11 (89.2% within; 87.5% with labels permuted) | OK | — |
| S37 | Size strata: about 20 against 27 escapes per 1,000 lane PRs | `E11_verify.md` may-claim 4 | OK | — |
| S38 | Row 1: AUC 0.50 on 221 tasks, 52 systems | L-D-1 | OK | — |
| S39 | Row 2: D5 AUC 0.71–0.74; about 3 in 10; harness caveat | L-D5-1, L-D5-6; L-IMP-1 | FIXED | X04 |
| S40 | Row 3: D8 138 tasks; 7 points, p<0.001; 40% vs 29%, p=0.008; caveats | L-D8-1, L-D8-2, L-D8-5, L-D8-6 | FIXED | X05 |
| S41 | Row 4: 145k PRs, +1.8 points (2.1 most precise); +0.2 to +0.5 third-party | L-E1-1 | OK | — |
| S42 | Row 5: 44–46% of failures (2.2x; 2.11x); 1.33x [1.21, 1.42], ~1.25x typical; 1.10x [1.01, 1.19]; first figures withdrawn | L-E3-1, L-E7b-3, L-E7b-4, L-E7b-5, L-E3-2 | FIXED | X06 |
| S43 | Row 6: 3.4% in February, 3.7% in March | L-E6-1 | OK | — |
| S44 | Row 7: 11.2% at 1.65 per 1,000 vs 2.5; 25% of lane PRs audited; median organisation under 1% | L-E6b-2, L-E6b-5, L-E6b-18 | FIXED | X07 |
| S45 | Row 8: 18 PRs; 1,460 (14,700); 4,090 | L-E8-2 | OK | — |
| S46 | Row 9: 2 of 13 within budget; no better than random | L-E8-4 (seed 1), L-E8-5 | OK | — |
| S47 | Row 10: 6.35%, 3.5%, 1.70 vs 2.5; 2.3–3.3; 30 of 32 (22); 6 (11); 56%; 1–3% for high-failure; nothing under ~800 PRs; 19.5% | L-E10-2, L-E10-4, L-E14-5, L-E14-9; `E10_verify.md` may-not 8 | OK | — |
| S48 | Row 11: 0.98 (per organisation 0.72–1.21); bound optimistic by 4% | L-E10-5, L-E10-9 | OK | — |
| S49 | Row 12: 1 failure in 644 window PRs to 10.9% | L-E10-6, L-E12-4 | OK | — |
| S50 | Row 13: fixed 5% lane 3.03 per 1,000 | L-E10-7 | OK | — |
| S51 | Row 14: 12.0% at 5 (3.3), 19.0% at 10 (6.1); medians 7.3% and 14.2% | L-E10-8; `randomized_lanes.json` | FIXED | X08 |
| S52 | Row 15: −6.9%; none +25% in both periods; placebo +5.9% | `E11_verify.md` may-claim 2, 5; L-E14-14 | OK | — |
| S53 | Row 16: 0.49 points (6.40% vs 6.89%); smallest-PRs lane at least as well | L-E9-3, L-E9-4 | OK | — |
| S54 | Row 17: same-vendor gaps under about 10 points invisible | L-E9-7 | OK | — |
| S55 | Row 18: 0 of 32; 10–16 (registered unit) or 4–8 | L-E14-2, L-E14-3 | FIXED | X09, X38 (unit) |
| S56 | Row 19: 49.3 vs 49.7; 2.58% vs 3.49%; 26% shrink; CUSUM 0.45, 91% / 56%; bound beaten ~11% | L-E14-10, L-E14-12, L-E14-13, L-E14-11 | OK | — |
| S57 | Row 20: network not predictive; 1.49 vs 1.51; 1.70 to 1.59 | L-E12-2, L-E12-3, L-E12-5 | OK | — |
| S58 | Row 21: receipts and claims (may-say wording) | L-E13-5, L-E13-6 | OK | — |
| S59 | Row 22: ≥4 points; ~5-point MDE; failure-report gaps (2 of 6) were operators' comments | L-E13-2, L-E13-4, L-E13-3 | OK | — |
| S60 | Row 23: D9 H1 and H2 with intervals; caveats | L-D9-1, L-D9-2, L-D9-14, L-D9-15 | OK | — |
| S61 | Row 24: no two independent reviewers; one low-risk group reached 800 | L-E14-7 (may-say wording) | OK | — |
| S62 | Needs-proof list: X7 28+ of 32; re-roll under 2%; K4 2+ of 5 | NEXT §1.4, §2.9; FINAL §9 | OK | — |
| S63 | Classical: Dodge 1943, Clopper–Pearson 1934, Horvitz–Thompson 1952, Robbins 1970, CUSUM 1954 | Standard references | OK-EXT | — |
| S64 | §5 item 1: harness-text check status | `harness_cue_verify.md`; L-D8-5, L-D8-6 | FIXED | X10 |
| S65 | §5 item 2: E10 re-implementation 28,743 of 28,743 values | `E10_verify.md` may-claim 1 | OK | — |
| S66 | §5 item 3: 23.5% vs 13.4%; −3.0 to +21.1 points | L-D9-1 | OK | — |
| S67 | §6: Dash0 $110M Series B; copy in weeks | Note 15 (summary item 9; §7) | OK-EXT | — |
| S68 | §6: risk-weighted self-sampling by one approver vendor | Note 14 | OK-EXT | — |
| S69 | §6: DIY list including Meta RADAR | SYNTHESIS sources (search summary only) | UNRESOLVED | U4 |
| S70 | §6: Vercel's reviewed low-risk control, 2 of 513 reverted | Search summary; Vercel post returns 404 | UNRESOLVED | U2 (labelled in text) |
| S71 | §7: network strata 5.06% vs 6.35%; never-say "network effect" | L-E10-7; L-E8-1 | OK | — |
| S72 | §7: drift local; network claims dropped | L-E12-2, L-E12-3, L-E12-4 | OK | — |
| S73 | §7: E9 cannot see gaps under 10 points | L-E9-7 | OK | — |
| S74 | §7: repository ~1/3, product ~6% | L-E4-1 | OK | — |
| S75 | §8: $50 (30 min at $100/h); $29 × coverage: $0.87 at 3%, $1.74 at 6% | ECONOMICS §3–4; arithmetic | OK | — |
| S76 | §8: break-even $500–1,000; $536; $990; $1,809 (13); buyer $1,550 or $870 | L-E14-6; `vp_eng_buyer.md` lines 41, 49 | OK | — |
| S77 | §8: data line about $0.13M a year | ECONOMICS §7 | OK | — |
| S78 | §8: pricing; $95k programme | ECONOMICS §8 | OK | — |
| S79 | §8: $25k fee needs ~3,600 agent PRs a quarter at 6%, 7,200 at 3%; $100k needs 14,400 at 6% | ECONOMICS §8; recomputed ($6,250 ÷ $1.74; ÷ $0.87; $25,000 ÷ $1.74) | OK | — |
| S80 | §8: SOC 2 plus GRC $24–49k; Jellyfish median contract about $35k; simulated buyer $40k | ECONOMICS §5 | FIXED | X11 (U3) |
| S81 | §8: P1 $26M to $98M central; under $4M low, over $1B high | ECONOMICS §6 and summary | OK | — |
| S82 | §8: 32 of 11,097 owners with 500+ agent PRs | ECONOMICS §1.2 | OK | — |
| S83 | §8: $100M ARR path (budgets of 5–10 per 1,000 agent PRs; 15,000+; $50k+; $1–1.5M; $20–60M) | ECONOMICS §8 item 8; `vp_eng_buyer.md`; `GP_memo.md` §6 | FIXED | X40 (unit) |
| S84 | §9 brand screen: CLEAR in round 2; MPRISE, MINDPRISE; Assize and Probata CAUTION | `BRAND_CANDIDATES.md` lines 109–130 | OK | — |
| S85 | §10 slide 1: approvals count from 28 Oct 2026, off by default | Note 15 | OK-EXT | — |
| S86 | §10 slide 2: claims; D8 fragile; D9 23.5% vs 13.4%, −3.0 to +21.1 points | L-D-1, L-D5-1, L-D8-1, L-D8-6, L-E13-5, L-D9-1 | FIXED | X12; X41 (unit "points") |
| S87 | §10 slide 3: approvers and dates (Sep–Nov 2026) | Notes 14, 15 | FIXED | X42 (Devin has no launch date in note 15) |
| S88 | §10 slide 3: AICPA timing; Dash0 advice | Note 14 | FIXED | X13, X34 |
| S89 | §10 slides 4–5: what failed and held | L-E6-1, L-E8-2, L-E10-7, L-E12-3, L-E14-14, L-E14-3, L-E10-2, L-E10-4, L-E14-5, L-E10-6, L-E12-4, L-E14-10, L-E10-8 | OK | — |
| S90 | §10 slide 8: $10–15k pilot; $25–60k; break-even $500–1,000 | SYNTHESIS §8; L-E14-6 | OK | — |
| S91 | §11 plan, 14 and 21 Dec | NEXT §1.1, §1.4; FINAL §10 | FIXED | X14 |
| S92 | §11 plan, 11 Jan | NEXT §1.4 | FIXED | X15 |
| S93 | §11 plan, 25 Jan | L-D8-5, L-D8-6 | FIXED | X16 |
| S94 | §11 plan, other weeks (20 conversations by 18 Jan; signing 23 Feb; memo 8 Mar) | FINAL §10; NEXT §0 | OK | — (label-check timing: U6) |
| S95 | §12 K1–K4, K7 thresholds and dates | FINAL §9; NEXT §4 | FIXED | X43 (K2 unit) |
| S96 | §12 K5 | NEXT §2.7; L-E14-4 | FIXED | X17 |
| S97 | §12 K6: did not fire; circular | L-E14-8, L-E14-13 | FIXED | X18 |
| S98 | §12 K8: E13 did not fire (6 of 6); E12 fired | L-E13-2; L-E12-2, L-E12-4 | OK | — |
| S99 | §12 K9: fired, 0 of 32 | L-E14-2 | FIXED | X44 (unit) |
| S100 | §13 E11: +0.1% dev, −6.9% test; 0.90–1.56; 7 organisations; X8 gains +18.2/+3.5, +24.7/+5.5, +26.9/+5.6; placebo 5.9%; 63% non-deployable | `E11_verify.md` may-claim 2–6, may-not 1; L-E14-14 | OK | — |
| S101 | §13: "about 8% or more" if strata gained 25% | 6.35% × 1.25 ≈ 7.9% | OK | — |
| S102 | §14 risks: 3.5%; break-even; 0.59 / 0.31; circular CUSUM | L-E10-2, L-E14-6, L-E14-4, L-E14-13 | OK | — |
| S103 | §14: "2.5–5 shipped, reviewer-catchable failures per 1,000 agent PRs"; 5% re-review | K2; red team | OK | — |
| S104 | §15 judges' scores table | `judging/` memos (GP, MOAT, DD) | OK | — |
| S105 | §15 grafts: `E8_verify.md` may-not 7; `E9_verify.md` may-not 1; L-D9-1; L-E12-2 to L-E12-4 | Audits and ledger as cited | OK | — |

## Trace: ECONOMICS.md

External figures in ECONOMICS carry the file's own fact-check tags ([verified], [corrected], [unsupported]); they were
checked here against the landscape notes or the tag, not re-fetched. Internal figures were checked against
`randomized_lanes.json`, RESULTS.md, the ledger and the audits, and every derived number was recomputed.

| ID | Claim (abridged) | Source | Status | Fix |
|---|---|---|---|---|
| E01 | Front matter: free sources, no money spent; all budgets and escapes in label units; "certified" dropped for these lanes | L-E14-1, L-E14-5, L-E14-11 | OK | — |
| E02 | P2 publishes ratings across customers | FINAL §7 | FIXED | X28 |
| E03 | Summary 1: 110 million agent-started PRs in September 2026, over 40%, up from 17% in March | Note 15 (Octoverse, verified) | OK-EXT | — |
| E04 | Summary 2: AI the only reviewer on 0.9% (median) and 12.8% (leading) of merged PRs | Note 15 (Jellyfish, verified) | OK-EXT | — |
| E05 | Summary 3: 6.4% pooled, 3.5% median at 2.5 (32 organisations, Jan–Mar 2026) | L-E10-2; `randomized_lanes.json` | OK | — |
| E06 | Summary 3: 12.0% at 5 and 19.0% at 10 | L-E10-8; `randomized_lanes.json` (pooled; medians 7.29% and 14.15%) | FIXED | X45 (pooled; medians added) |
| E07 | Summary 3: base rate <2%: median 9.6% (3.4–31.9%); ≥5%: median 1.6% (0.3–4.1%) | `randomized_lanes.json` (9 and 15 organisations) | OK | — |
| E08 | Summary 3: E10 check reproduces 28,743 of 28,743 values; realized 6 of 32 over (11 primary), 2 in expectation | `E10_verify.md`; L-E10-4 | OK | — |
| E09 | Summary 3: 1.70 ≈ 2.3 (bugs and failing tests) and 3.3 (2.5–4.2) any defect; label budget 1.29 gives 3.29% pooled, 1.73% median | L-E14-5 | OK | — |
| E10 | Summary 4: $50 a skipped review; $1.74 per agent PR at 6% | ECONOMICS §3–4 ($29 × 0.06) | FIXED | X27 |
| E11 | Summary 4: Google 2.6–3.2 reviewer-hours a week for 4 changes; BLS $135,980; 70% wage share → about $93–100 an hour | Sadowski et al. 2018; BLS OOH, ECEC (verified tags); $135,980 ÷ 2,080 ÷ 0.70 = $93 | OK-EXT | — |
| E12 | Summary 4: $25k fee needs ~3,600 agent PRs a quarter at 6%, ~2,000 at 11% | $6,250 ÷ $1.74 = 3,592; ÷ $3.19 = 1,959 | OK | — |
| E13 | Summary 4: $1,840 per 1,000 PRs vs 1.70 escapes → break-even ~$1,100 (~$740 at 2.5) | $1,842 ÷ 1.70 = 1,084; ÷ 2.5 = 737 | OK | — |
| E14 | Summary 4: per-organisation break-even $500–1,000; $536 (19 of 32); $990 smoothed; buyer seat $870 ($1,550 before) | L-E14-6; `vp_eng_buyer.md` lines 41, 49 | OK | — |
| E15 | Summary 5: P1 $26M → $98M; P2 $32M → $140M; low under $4M, high over $1B; ~1,000x | ECONOMICS §6 (cells recomputed) | OK | — |
| E16 | Summary 5: lab-data line $0.1–0.3M centrally; P2 at cost plus 50% ≈ $50M (2027), $220M (2029) | ECONOMICS §7; $31.5M × 1.575; $140M × 1.575 | OK | — |
| E17 | Reading: venture scale needs budgets of 5–10 (label units) and 15,000–17,000 agent PRs a quarter | ECONOMICS §8 item 8 | OK | — |
| E18 | Reading: E11 best dev signal −6.9% (S0 6.35% → S3 5.92%); joint-bound null; one low-risk group reached 800 | `E11_verify.md`; RESULTS.md E11; L-E14-14; L-E14-7 | OK | — |
| E19 | Reading: compliance budgets $24–49k ($12–29K audit plus $12–20K GRC) | Note 14 | OK-EXT | — |
| E20 | §1.1 table: Octoverse totals; Copilot 1.2M PRs a month (2025); Copilot review 60M, 12,000+ organisations; Codex 303,000 a week, 2,425,476 in 8 weeks (84.5%); agent-product tracker 14,147,804 in 8 weeks (90.7%) | Pages as tagged [verified] | OK-EXT | — |
| E21 | §1.1: Devin bank "on track to merge 250,000 pull requests with Devin in October" | The New Stack via search summary; tagged [unsupported] | UNRESOLVED | U5 (labelled in text) |
| E22 | §1.1: Devin tracker 66,446 of 94,115 (70.6%) | amplifying.ai (tagged corrected) | OK-EXT | — |
| E23 | §1.1: Jellyfish 41% / 72% agent involvement; 1,300+ companies, 308K engineers, 121M PRs | Note 15 (verified) | OK-EXT | — |
| E24 | §1.1: AIDev 932,791 PRs, 116,211 repos, 72,189 developers | arXiv 2602.09185 (verified tag) | OK-EXT | — |
| E25 | §1.1: 98,860 (Aug–Dec 2025) vs 188,704 (Jan–Mar 2026), about 3.2x | `randomized_lanes.json` `sets`; 188,704 ÷ 59,316 = 3.18 | OK | — |
| E26 | §1.1 reading: about 2M agent PRs a week; 110M a month ≈ 330M a quarter | Arithmetic (1.77M + 0.30M) | OK | — |
| E27 | §1.2: 11,097 owners; 32 with 500+ (40,482 PRs, 21.5%); largest 5,526; 10,738 under 100 | `randomized_lanes.json` `sets.test` | OK | — |
| E28 | §1.2: PostHog 4,725 (4,868 in its table); 20% → 70%; about 3,300 agent PRs a month | Note 15; PostHog page (verified tag); 4,725 × 0.7 | OK-EXT | — |
| E29 | §1.2: Devin bank ≈ 750,000 a quarter ≈ 75 PostHogs | Arithmetic on U5's figure | UNRESOLVED | U5 |
| E30 | §1.2: Vercel 400+ PRs a week (~5,000 a quarter) | Note 15 (404, unverified) | UNRESOLVED | U2 (labelled in text) |
| E31 | §1.2 parameter table (5 / 12 / 20 PRs a month; 30% / 41% / 72%; 4.5 / 15 / 43; 111 / 34 / 12; 1,111 / 339 / 116) | Recomputed (12 × 3 × 0.41 = 14.76) | OK | — |
| E32 | §1.2: Jellyfish customers ≈ 237 engineers each, ≈ 3,500 agent PRs a quarter | 308K ÷ 1,300; 237 × 14.76 | OK | — |
| E33 | §1.2: organisation counts (3,000 / 10,000 / 30,000; 300 / 1,500 / 5,000) | Assumption, tagged unsupported by any count | OK | — (labelled assumption) |
| E34 | §1.2: sanity check 22.5M ≈ 6.8% of 330M; 96.8% of owners under 100 | Arithmetic; `randomized_lanes.json` | OK | — |
| E35 | §2.1: Google 39–48 minutes; LinearB, Faros, Jellyfish figures | Pages as tagged [verified]; 2.6 h and 3.2 h ÷ 4 | OK-EXT | — |
| E36 | §2.2: $65.38 an hour; $93 loaded; Stack Overflow manager pay | BLS; survey (verified tags) | OK-EXT | — |
| E37 | §2.3: DORA, Faros, Chen and Stratton (secondhand), METR quotes | Pages as tagged | OK-EXT | — |
| E38 | §2.3 "This research": benchmark-scoped claims | L-D-1; L-D8-1; E9 | FIXED | X29 |
| E39 | §3: 0.9 × c; 0.64% audited and 5.72% skipped at 6.35% | `randomized_lanes.json`; arithmetic | OK | — |
| E40 | §3 coverage table (2.5 / 5 / 10: 6.4% / 12.0% / 19.0% pooled; 3.5% / 7.3% / 14.2% median; 1.70 / 3.33 / 6.08; significance and realized columns) | `randomized_lanes.json` `aggregates.by_period.test`; L-E10-3, L-E10-4 | OK | — |
| E41 | §3: base-rate bands 9.6% (9 orgs), 5.7% (8), 1.6% (15); `fastrepl` 31.9%, `openai` 0.3% | `randomized_lanes.json` | OK | — |
| E42 | §3: dev 19.8% / 24.3% / 29.6%; 4 focal organisations; one holds 76%; 6.8% without it | L-E10-2; RESULTS.md E10 (lines 1279–1280) | OK | — |
| E43 | §3: E6b lane 11.2% (8–9% steady state) | L-E6b-2; RESULTS.md | OK | — |
| E44 | §3: E11 S0–S6 test coverage (6.35, 5.28, 6.20, 5.92, 3.56, 6.26, 4.73); escapes 0.9–1.6 | RESULTS.md E11 table; `E11_verify.md` | OK | — |
| E45 | §3: live designs ≈ 3.6% pooled (3.61%, 3.57%) vs 6.35% | L-E14-12, L-E14-13 | OK | — |
| E46 | §3 savings table (15 rows, low–high) | Recomputed | OK | — |
| E47 | §3: Chen and Stratton +1.99 days; LinearB 1,055 minutes | Pages as tagged | OK-EXT | — |
| E48 | §3: Vercel merge time 29 h to 10.9 h | Note 15 (404) | UNRESOLVED | U2 (labelled in text) |
| E49 | §4.1: expert rates (search summaries); sandbox costs (note 15) | Tagged unsupported as point figures | OK-EXT | — (labelled) |
| E50 | §4.1: audit $210 / $55 / $620; net extra $160 | Assumption; arithmetic | OK | — |
| E51 | §4.2: E6b audits 2.8% of PRs at 11.2%, 1.7 points from probation | L-E6b-2 | OK | — |
| E52 | §4.2 table (15 rows; gross, E6b-style, net columns) | Recomputed | OK | — |
| E53 | §4.2: net value $29 × c; table $0.87 / $1.74 / $3.19 / $5.80 / $8.70 | Recomputed | OK | — |
| E54 | §4.2 findings: 36% of savings; −$12 at $620 audits; +$88; +$4.50; −$4,900; 9.4% break-even | Recomputed | OK | — |
| E55 | §4.3 table: $1,842 / $3,480 / $5,510; 1.70 / 3.33 / 6.08; ~$1,080 / $1,050 / $910 | Recomputed; `randomized_lanes.json` | OK | — |
| E56 | §4.3 update: $500–1,000; $536 (19 of 32); $990; $736; $1,809 (13 with no escapes); $870; $510 in any-defect units | L-E14-6 | OK | — |
| E57 | §5 pricing analogs (CodeRabbit, Greptile, Graphite, Qodo, Dash0, Macroscope, MergeShield, Copilot, heygrc, LinearB, Swarmia, Vanta/Drata, SOC 2) | Pages and notes 14–15 as tagged | OK-EXT | — |
| E58 | §5: Jellyfish Vendr median $35,020 (83 purchases) | Search summary; tagged [unsupported] | UNRESOLVED | U3 (labelled in text) |
| E59 | §5: AIUC-1 and ISO 42001 prices | Search summaries; tagged unsupported | OK-EXT | — (labelled) |
| E60 | §5: simulated buyer $15K pilot, $40K a year, about $1.10–1.70 per PR | `friend_evidence_budget__buyer.md`; $40,000 ÷ 36,000 and ÷ 24,000 | OK | — |
| E61 | §5 reading: $0.30–3 a decision; $0.87–3.19; $29–59 a seat; $41.8K | Arithmetic (4 × 6,000 × $1.74) | OK | — |
| E62 | §6 parameters (lane-share basis: AI the only reviewer on 0.9% / 12.8% of merged PRs) and P1 price ($7.0K / $1.0K; $26.1K / $2.6K; $174K / $17.4K) | Note 15 (Jellyfish definition); prices recomputed | FIXED | X30 (basis wording); prices OK |
| E63 | §6: approver products shipped in H2 2026 | Note 15 (dates for Copilot, Dash0, Qodo, Claude Approvals; CodeRabbit and Devin undated) | FIXED | X46 |
| E64 | §6: 119 clean audits bound 2.5% at 95%; 750 audits estimate 2% to ±1 point | ln 0.05 ÷ ln 0.975 = 118.3; 1.96 × √(0.02 × 0.98 ÷ 750) = 0.010 | OK | — |
| E65 | §6: P2 price ($12K / $6K; $60K / $20K; $300K / $80K) | Recomputed | OK | — |
| E66 | §6 result table (twelve cells; 625 + 3,750; 1,225; 5,250; spread 700–1,300x) | Recomputed | OK | — |
| E67 | §6: $98M at a 10–20% share ≈ $10–20M revenue | Arithmetic (assumption) | OK | — |
| E68 | §6 X9: 5 of 32; 3 without same-vendor; 0 independent only | L-E14-7 | OK | — |
| E69 | §7 lab prices: $200–2,000; Mechanize; $5,000; $120–130; contracts; $251K–3.05M; micro1 $1–2M; SF Data "$100M+" and Mercor ~$2B self-reported | Note 16 (verified 2026-12-09) | OK-EXT | — |
| E70 | §7 by-product: 125 tasks × $1,000 ≈ $0.13M; low ~$0; high ~$8M; $0.08–0.19M on §6's figures; note 16's $0.28M | Recomputed | OK | — |
| E71 | §8 item 1: 0.9% | Note 15 | OK-EXT | — |
| E72 | §8 item 2: 3.5% median, 6.4% pooled; 1.6% (0.3–4.1%); 1.73% in any-defect units | L-E10-2; L-E14-5; `randomized_lanes.json` | OK | — |
| E73 | §8 item 3: $10.8K gross / $7K net; $54K / $35K; buyer $41.8K | Recomputed | OK | — |
| E74 | §8 item 4: break-even volume table (20 cells); 244 and 976 engineers | Recomputed (fee ÷ (4 × $29 × c)) | OK | — |
| E75 | §8 item 5: $60K below cost ($63K); ~$95K with margin | 300 × $210; × 1.5 | OK | — |
| E76 | §8 item 6: Dash0 $0.60 per PR; incumbents' holdout in weeks; 0 of 32 with two independent reviewers | Note 15; L-E14-7 | OK | — |
| E77 | §8 items 7, 7a: $620 audits; $500–1,000 break-even; $870 | §4; L-E14-6 | OK | — |
| E78 | §8 item 8: 3,831 customers at $26.1K; 4 × 17,000 × $5.80 × 0.25 ≈ $98,600; $87,000 at 15,000 | Recomputed | OK | — |
| E79 | Too-small list: under ~3,600 agent PRs; base rate over 5%, coverage under 2% | §8 item 4; `randomized_lanes.json` (median 1.6%) | OK | — |
| E80 | Sources and fact-check log (historical record of the 2026-12-10 pass) | Log | OK | — (log entries describe that day's state) |

## Cross-document consistency

| ID | Item | FINAL | PITCH | NEXT | SYNTHESIS | ECONOMICS | Status |
|---|---|---|---|---|---|---|---|
| C01 | Approval lanes at named companies | 19% to over 60% | Same | — | Same (after X01) | — | OK |
| C02 | X1 stand-in escapes and unit | 10–16 (registered unit) or 4–8 per 1,000 agent PRs | Same | Same | Same (after X03, X09) | — | OK (sources: U1) |
| C03 | D9 H1–H3 numbers and caveats | 23.5 vs 13.4; −3.0 to +21.1; H2, H3 | H1 and caveats | MAY CLAIM 1–3 whole | Same | — | OK |
| C04 | D8 harness-text reading (8.3 / 5 points; 6.9; 1.4–2.1) | Same | Same (after X22) | Same | Same (after X05, X10, X12) | — | OK |
| C05 | D5 harness caveat (65%, 0.52–0.77; trace view unchecked) | Same (after X21) | 65% (after X23) | — | Same (after X04) | — | OK |
| C06 | E10 coverage at strict budget | 6.35% pooled, 3.5% median | 3.5% median | — | Same | 6.4% / 3.5% | OK |
| C07 | Coverage at budgets 5 and 10 | 12% pooled at 5 (after X19) | — | — | 12.0% / 19.0% pooled; medians 7.3% / 14.2% (after X08) | Same (after X45) | OK |
| C08 | Break-even | $500–1,000; $536; $990; $1,809; $870 excl. CI-catchable | Same (after X24) | $500–1,000 | Same | Same | OK |
| C09 | Pricing | $10–15k; $25k; $60k; $95k | Same | $10–15k | Same | $95K | OK |
| C10 | Market | P1 $26–98M; P2 $32–140M; wedge A $16–38M to $63–150M; ~1,000-fold | Wedge A check; ~1,000-fold | — | P1 $26–98M | Same | OK |
| C11 | $100M ARR conditions | 5–10 per 1,000 agent PRs (label units); 15,000+; $50k+; $500–1,000 | Needs wedge B | — | Same (after X40) | Same | OK |
| C12 | Wedge B budget and kill | $1–1.5M; under $250k; 2 of first 3 pilots | Same | Same | $1–1.5M | — | OK |
| C13 | Kill criteria K1–K9 dates and status | §9 | K1, K4 | §2.10, §4 | §12 (after X17, X18, X43, X44) | — | OK |
| C14 | E15 and X7 timing | E15 14–21 Dec; X7 when data are reachable | E15 in December | Same | Same (after X14, X15) | — | OK |
| C15 | X11 and spike | 28 Dec – 4 Jan | Not run | 28 Dec – 4 Jan | 28 Dec | — | OK |
| C16 | AICPA timing | If adopted, from 31 Dec 2027, early adoption permitted | Same (after X26) | — | Same (after X02, X13) | — | OK |
| C17 | Dash0 compliance guidance | After X31 | After X33 | — | After X32, X34 | — | OK |
| C18 | Security review | 6–10 weeks vs 3 weeks | Same | Same | — | — | OK |
| C19 | Data line | ~$0.13M | ~$0.13M | ~$0.13M | ~$0.13M | $0.1–0.3M central (~$0.13M in §7) | OK |
| C20 | Bound beaten by realized escapes | — | — | about one time in nine | about 11% | — | OK (10.8%) |
| C21 | 200-PR label check timing vs K5 date | Feb; K5 12 Mar 2027 | — | Day 30 start, Day 60 result; K5 12 Mar 2027 | 8 Feb check, 15 Feb result | — | UNRESOLVED (U6) |

## Source-level discrepancy (not edited)

RESULTS.md (line 115 and the X1 table at line 1531) and ledger row L-E14-3 describe the X1 escapes as "per 1,000 lane
PRs with human feedback". The pre-registration defines them as "Escapes per 1,000 of all PRs, L × (1 − pi) × f_L ×
1,000" (`E14_PREREG.md` X1, line 30), and the audit says "f_L is counted per lane PR with feedback, the pre-registered
unit" (`E14_verify_a.md` line 56). The arithmetic agrees with the pre-registration: 0.2 × 0.9 × 54–89 per 1,000 lane
PRs with feedback = 10–16 per 1,000 agent PRs, and 0.2 × 0.9 × 22–46 = 4–8. The five documents follow the
pre-registration and the audit. RESULTS.md and L-E14-3 should be reworded by their owners (U1).

## Vocabulary checks (after all fixes)

- Words starting "certif": only negations ("never certificates", "no 'certif' words", "drops 'certified' for these
  lanes"), the retired thesis name in the judges' table, third-party certification products and prices, and E6b's
  registered design ("re-certifying every two weeks", the ledger's may-say wording). None calls an approver lane
  certified.
- The vendor-spanning term that L-E14-7 retires: none left. The two rule statements in SYNTHESIS that quoted it were
  reworded (X47, X48).
- No document names the model family used as this research's annotator or reviewer; the research's reviewer is "a
  frontier AI reviewer" or "one reviewer model family". Approver and agent products from model vendors appear only as
  products in market tables (allowed: agent products may be named).
- Brand: Mainprise only; no earlier brand name appears in the five documents.
- "Within budget" carries its unit (label units) or sits under a section-level unit rule. Rates carry "per 1,000 agent
  PRs" or "per 1,000 lane PRs" after X37, X38, X40, X43 and X44.
- No hype words found in a scan for "revolutionary", "game-changing", "unprecedented", "best-in-class",
  "cutting-edge", "world-class", "guarantee", "groundbreaking", "disruptive", "massive", "huge", "seamless" and
  "proven".

## Unresolved items

- **U1. X1 unit in the sources.** RESULTS.md line 115: "At that size the stand-ins' median escapes were 10–16 per
  1,000 lane PRs with human feedback (4–8 per ...". L-E14-3 may-say: "stand-in approval lanes of 20% of PRs ran at
  10–16 escapes per 1,000 lane PRs with feedback". The pre-registration and the audit give the denominator as all of
  the organisation's agent PRs (section above). The five documents use the pre-registered unit; RESULTS.md and the
  ledger were not edited.
- **U2. Vercel figures.** The Vercel post returns 404 (note 15). Quotes: FINAL §2 "Vercel reported 58% in its largest
  monorepo, in a post that now returns 404"; PITCH "Vercel 58% in its largest monorepo (that post now returns 404)";
  SYNTHESIS §6 "Vercel's reviewed low-risk control: 2 of 513 reverted (search summary; randomness unverified)";
  ECONOMICS §3 "Vercel reported merge time falling from 29 h to 10.9 h in its no-human lane (note 15;
  **unverified**, page 404)" and §1.2 "Vercel: 400+ PRs a week in its largest monorepo (about 5,000 a quarter)". All
  are labelled in the text; none can be verified from the repository.
- **U3. Jellyfish contract.** SYNTHESIS §8: "Jellyfish's median contract: about $35k (Vendr buyer data, read only as a
  search summary; unsupported in `ECONOMICS.md` §5)"; ECONOMICS §5: "Vendr median $35,020 a year (83 purchases ...)",
  tagged unsupported. Labelled, not verifiable here.
- **U4. Meta RADAR.** SYNTHESIS §6: "DIY: Vercel, Rootly, PagerDuty, Meta RADAR". It rests only on the search summary
  of an arXiv preprint listed in SYNTHESIS's sources ("search summaries only"); no landscape note covers it.
- **U5. Devin bank.** ECONOMICS §1.1: 'A banking customer "on track to merge 250,000 pull requests with Devin in
  October"', from a secondhand search summary of a podcast (tagged unsupported), and §1.2's derived "about 750,000 a
  quarter ... about 75 PostHogs". Labelled, not verifiable here.
- **U6. Label-check timing.** NEXT §2.2: "Day 30. ... The 200-PR label check starts." and "Day 60. The Running Fix
  v1, the label check's result"; FINAL §10: "1–23 Feb: pilots 1 and 2 installed. ... 200-PR label check with recall
  (K5)"; SYNTHESIS §11: "8 Feb | 200-PR blind label check at pilot 1, with recall." and "15 Feb | Pilot 2 installed.
  Pilot 1 label result."; K5's date is 12 Mar 2027 in FINAL §9, SYNTHESIS §12 and NEXT §2.10. With a 1 Feb install,
  Day 60 is about 2 Apr 2027, and labels of PRs merged in the last 30 days are incomplete (NEXT §2.6). This needs a
  plan decision (run the check on backfill PRs, or move K5's date); it was not changed here.
