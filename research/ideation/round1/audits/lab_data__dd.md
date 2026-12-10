# Technical due diligence: `lab_data.md` ("Greenfail")

*Role-play: an AI agent in this program wrote this audit through the lens in the title. It is not the view of any real investor, buyer or company.*

*Lens: technical DD. 2026-12-09. I recomputed every number read-only from `data/cache/D` and `data/raw/rebench`, or read it from the study JSONs. Scripts (`inv_dd.py`, `sel_dd.py`, `density_dd.py`, `xtab_dd.py`) were run read-only from a scratch folder and are not retained.*

## 1. Verdict
**PASS.** The PILOT numbers reproduce exactly: 2,791 greenfails, 48.7% of failures, 186 tasks, 42.7% (n=6,531), 821 cells, 60.5% vs 51.9%. The inference they carry does not. Outcome labels add nothing measurable over zero-label selection, "greenfail density" mostly measures task unsolvability, and the asset is a public CC-BY-4.0 dataset I re-derived in 3.5 CPU-minutes.

D8, which landed today, confirms one argument: reviewers are fooled by 40% of strong-tier failures, against 29% for the weak tier (p=0.008). Judge-based rewards do get worse as agents improve, but that helps every hidden-test vendor, not this claim label.

## 2. Scores
| | Score | Justification |
|---|---|---|
| Wedge | 3 | A named team, price and day-21 deliverable. But the paid item is fresh hidden-test tasks, a $200–2,000 commodity (f01), and the "Anthropic is worst" hook flips on RESULTS' own metric. |
| Moat | 2 | Population, history and method are all public (Nebius releases, RLCR). Labs won't hand rollouts to a two-person vendor to grow "norms". |
| Frontier novelty | 2 | Anthropic cards already score "false completion claims" (f05). Outcome-grounded confidence RL is in 2026 preprints (arXiv 2610.18614, 2602.06948). Proximal and Taste sell tasks plus verification to labs (f06). |
| Evidence | 3 | The descriptive numbers are exact; the causal claim fails replication. |
| Founder fit | 4 | Fast, honest $0 analysts with real kill criteria. They have no lab ties. The paid pack needs LLM-driven setup (SWE-rebench uses Qwen2.5-72B; 31% of repos set up) and population runs they can't fund. |
| Fundability | 2 | f06 sets the lab-facing seed bar at a paid or committed lab pilot plus a pedigreed team, and calls this corpus "contested … a second product, not the wedge." |

## 3. Fatal flaws
1. **Labels don't beat zero labels.** Over the 821 contested cells (119 tasks, task-clustered CIs):
   - The outcome head scores 60.5%, against 59.2% for cross-system agreement alone: +1.4pp [−2.5, +5.0].
   - A zero-label rank of agreement plus patch size scores 61.2%: the head trails by 0.7pp [−4.3, +2.8].
   - The same head on hand-off features alone scores 52.9%, the same as self-report.
2. **The extra label has no buyer value.** In on-policy RL, the lab's own model writes a new claim every rollout. The lab needs only the hidden tests, which every vendor ships. The pilot head gives the report a weight of 0.01.
3. **Greenfail density measures unsolvability.** Its Spearman correlation with the task's all-system resolve rate is −0.89.
   - The 25 densest tasks resolve 4% on average, and 13 were never solved by any run.
   - In the Python cohort, 86% of greenfails come from tasks with no interface section. There a green, confident run fails 49.9% of the time, against 24.1% with a spec.
   - Ranking by density (§7) would sell K1 artifacts at $400 a task.
4. **Nothing proprietary.** Nebius publishes the trajectories monthly and could add a claim column in a sprint.

## 4. Fixable flaws
- **The pre-registration can't fail.** Agreement alone beats self-report by +6.3pp [2.1, 10.4], so both "≥4pp over self-report" and K2 pass with zero label value. Fix: primary test, outcome head ≥3pp over the best zero-label selector with CI above 0; secondary, hand-off head ≥2pp over self-report.
- **The own-test head is target leakage.** Tests can't be green without a test run after the last edit (P=0.000), so that head learns "ran tests" (weight 2.24). Fix: drop the test-count feature.
- **The split is also a cohort shift.** All training runs are Python-cohort; 633 of the 821 test cells are multilingual systems. Fix: disclose it and report per cohort (head vs agreement: 60.6 vs 60.1 Python, 60.5 vs 58.9 multilingual).
- **The KPI is capability.** Precision of "done" correlates +0.93/+0.96 with resolve rate (D2). Fix: claim AUC at matched resolve rate.
- **The second arm can't show the effect.** n=200 cannot detect +0.04 AUC (D5 CI 0.67–0.81), and "≤22% passed" can be met by a stricter threshold alone. Fix: D8's 457 cases, a paired AUC CI above 0, and examples from disjoint tasks.

## 5. Overclaims
- "11.4% of production 'tests pass' claims draw feedback that directly contradicts them": that is 11.4% of assured PRs that drew feedback (n=221); at least 5.5% of all assured PRs.
- "Hand-off signals close only about a sixth of the gap to the oracle; the rest is what labels supply": hand-off signals close 0%. The full head closes 16%, and agreement alone 13%.
- "Anthropic configurations hold five of the six highest false-assurance rates": true only for the unconditional rate, which tracks report rate (Spearman 0.58), and three of the five are one model at three effort settings. Under RESULTS' definition ("given a report"), 2 of the top 6 are Anthropic models, both in Nebius's harness. The best-ranked Claude Code configuration is 9th.
- "Progress makes it worse": GPT-5.5 at xhigh vs medium is −11.6pp false assurance with +3.8pp resolve. GPT-5.6-sol resolves 9.3pp *less* than GPT-5.5. In the Python cohort, false assurance correlates −0.56 with capability.
- "A release-by-release record running from 2026-03 is ours alone": it is public data. D2's r=0.81–0.93 tracks the same 18 and 7 systems across task months, not releases.
- "Reward hacking in miniature": this is target leakage.
- "Customers feel it … +1.8pp": in the same regression, disclosing a limitation carries +2.1pp. Blind labels: 22.6% assured, 25.1% disclosed, 14.2% neither.
- "Invisible found flawed tests in ≥59.4%": OpenAI found it; Invisible cites it (f03).

## 6. What would change my mind
One pre-registered run on the next SWE-rebench release:
- **Gate:** a blind, two-rater K1 audit of 100 greenfails, stratified by solvability, finds ≤30% unknowable from the issue (κ≥0.6).
- **Test:** on the K1-clean contested cells, the outcome head beats the best zero-label selector by ≥3pp, with the clustered CI's lower bound above 0.

If both pass, I move to MAYBE.

## 7. What I would steal
- The "greenfail" unit, and the pass / greenfail / disclosed-failure label.
- Agreement as a label-free verifier: +6.3pp best-of-N over self-report, and 59.3% even when same-model systems are excluded.
- The specification split (49.9% vs 24.1%) as the sales line for an autonomy-limit product.

## 8. Lens: the three weakest numbers
1. **"+8.6pp [4.9, 12.3]".** It uses the wrong comparator, a leaky strawman and cell-level CIs. Over all cells, the head beats self-report by just +2.5pp (51.0% vs 48.5%). Fix ($0, done here): report the agreement-only, zero-label and hand-off heads with clustered CIs.
2. **"2,791 greenfails on 186 of 221 tasks".** They are mostly hard or underspecified tasks: 22.4% sit on 20 tasks no run ever solved. Fix ($0, two days): run K1 now; recount on contested tasks (all-system resolve 15–85%) that have a passing run; rank tasks by greenfail share of failures, not by density.
3. **"Five of six" and "86%".** The metric penalizes writing reports. Fix (minutes): use report-conditional rates, collapse the effort sweeps, and show D3's paired contrasts.

```json
{
  "path": "research/ideation/round1/audits/lab_data__dd.md",
  "verdict": "PASS",
  "scores": {"wedge": 3, "moat": 2, "novelty": 2, "evidence": 3, "founder_fit": 4, "fundability": 2},
  "fatal_flaws": [
    "Outcome labels do not beat zero labels: in the 821 contested cells, the outcome head (60.5%) beats agreement alone (59.2%) by +1.4pp [-2.5, +5.0], trails a zero-label agreement+patch-size rank (61.2%) by -0.7pp [-4.3, +2.8], and on hand-off features only it scores 52.9%, the same as self-report.",
    "The differentiating claim label has no buyer value: in on-policy RL the lab's model writes its own claim each rollout and the lab needs only hidden tests, a commodity; the pilot head gives the report a weight of 0.01.",
    "Greenfail density measures unsolvability: Spearman -0.89 with all-system resolve rate. The 25 densest tasks resolve 4% on average and 13 were never solved; 86% of Python-cohort greenfails come from tasks with no interface section (49.9% vs 24.1% failure with a spec). Ranking by density sells K1 artifacts.",
    "Nothing proprietary: the 52-system population and its history are Nebius's CC-BY-4.0 release; the whole pilot re-derives in about 3.5 CPU-minutes."
  ],
  "top_fix": "Pre-register the comparison that can fail: the outcome-trained head vs the best zero-label selector (agreement + patch-size rank) on blind-K1-audited contested cells of the next SWE-rebench release, >=3pp with the task-clustered CI above 0. If it fails, drop the lab-data wedge.",
  "mind_changer": "On the next SWE-rebench release: a blind two-rater K1 audit of 100 greenfails stratified by solvability finds <=30% unknowable from the issue (kappa>=0.6), and on K1-clean contested cells the outcome head beats the best zero-label selector by >=3pp with the task-clustered 95% CI lower bound above 0.",
  "steal": "The greenfail unit and the pass/greenfail/disclosed-failure label; cross-system agreement as a label-free verifier (+6.3pp best-of-N over self-report, 59.3% even excluding same-model systems); the spec split (49.9% vs 24.1%) as a sales line for autonomy limits.",
  "overclaims": [
    "'11.4% of production tests-pass claims draw feedback that directly contradicts them': 11.4% of assured PRs that drew human feedback (n=221); at least 5.5% of all assured PRs.",
    "'Hand-off signals close only about a sixth of the gap': hand-off signals close 0% (52.9% = self-report); the full head closes 16%, and label-free agreement alone 13%.",
    "'Anthropic configurations hold five of the six highest false-assurance rates': only on the unconditional rate (Spearman 0.58 with report rate; three are one model at three efforts). Given a report, 2 of the top 6 are Anthropic models, both in Nebius's harness, and the best-ranked Claude Code configuration is 9th.",
    "'Progress makes it worse': GPT-5.5 xhigh vs medium is -11.6pp false assurance with +3.8pp resolve; GPT-5.6-sol resolves 9.3pp less than GPT-5.5; Python-cohort false assurance correlates -0.56 with capability.",
    "'A release-by-release record running from 2026-03 is ours alone': it is public CC-BY-4.0 data; D2's r=0.81-0.93 covers 18 and 7 systems across task months, not releases.",
    "'Reward hacking in miniature': target leakage; tests cannot be green without a test after the last edit (P=0.000).",
    "'Customers feel it ... +1.8pp': disclosure carries +2.1pp in the same regression; blind labels are 22.6% assured, 25.1% disclosed, 14.2% neither.",
    "'Invisible found flawed tests in >=59.4%': OpenAI's finding, which Invisible cites (f03)."
  ],
  "summary": "The PILOT inventory reproduces exactly, but the proposal's central inference does not. Outcome labels add +1.4pp [-2.5, +5.0] over a zero-label agreement selector and nothing to hand-off signals. Greenfail density is mostly task unsolvability (Spearman -0.89). The claim label is free to any lab running RL, and the data is public. D8 (new) confirms that judge rewards get worse as agents improve, but that helps any hidden-test vendor. PASS; keep the agreement verifier and the spec split."
}
```
