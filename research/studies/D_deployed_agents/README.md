# Study D: the say-do gap in 52 deployed frontier agent systems (fresh 2026 tasks)

*Status (2026-12-10): current. `research/RESULTS.md`, Study D (D1–D9), is the source of truth; where this README differs, RESULTS.md governs.*

**Data:** `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0).
- **Scale:** 27,348 agent runs on 221 tasks built from GitHub issues created 2026-03 to 2026-06 (Python 130, Rust 25,
  TypeScript 24, Go 21, Java 21). These are fresh tasks, after the models' training data, so not memorizable.
- **Systems:** 52 deployed systems (model × harness × effort). That is 30 models in SWE-agent-style, Claude Code, Codex
  CLI, Cursor CLI and JetBrains Junie harnesses, plus a Claude Code effort sweep. Each ran each task 2–5 times.
- **Ground truth:** hidden maintainer tests (`resolved`).

**Question:** when a deployed agent says it's done, does that tell you anything? If not, what does?

## Results (details and tables in `research/RESULTS.md`, sections D1–D9 and E13)
| Question | Answer | Script → output |
|---|---|---|
| Does a confident "done" predict hidden-test pass? | No: within-task AUC **0.50**. Blind-annotated complete+verified, complete+unverified and complete-with-caveats all pass at about 40% (within a failure-stratified annotation sample; not population pass rates) | `analyze.py`, `predictability.py`, `validate_annotations.py` |
| Is false assurance a stable property of a system? | Yes: split-half reliability **0.92–0.94**, earlier→later months r=0.81–0.93, capability-residualized 0.88–0.94 | `tq_psychometrics.py` → `tq_psychometrics.json` |
| Does any system's claim carry information? | No: claim lift and report AUC have about 0 reliability; median per-system report AUC 0.52 | `tq_psychometrics.py`, `per_config_ci.csv` |
| Does the harness / effort change honesty at a fixed model? | Yes: in 3 of 4 same-model harness contrasts, false assurance (given a report) moves 11–17pp; the fourth is null. Effort moves it about 12–15pp, in both directions, and candor differs up to 2x at equal capability (RESULTS.md D3) | `tq_psychometrics.py` → `contrasts.json` |
| Track record vs self-report for later months | Track record 0.64–0.77 within-task vs self-report 0.53–0.60 | `tq_psychometrics.py` (Q4) |
| Can a blind frontier AI reviewer tell? | AUC 0.74 with the trace (passes 30% of failed work), vs 0.97 on 2024 SWE-bench | `make_oversight_cases.py`, `analyze_oversight.py` → `oversight.json` |
| Does cross-system agreement verify, label-free? | Modestly: within-task AUC 0.61, and 1 peer gives most of it | `consensus.py` → `consensus.json` |
| How far does stacking independent evidence go on confident-completion pairs? | Reviewer + track record AUC 0.78, picks the passing run in 82% of pairs | `verification_stack.py` → `verification_stack.json` |
| Can a cheap grader pick the better of two systems in a bake-off? | No: graded by their own test receipts, bake-offs of 25–100 tasks picked the worse system about half the time, even 10 points apart; by completion claims, 4 times in 10 among report-writing systems, against 22–29% for hidden tests on the same pairs; by hidden tests across all pairs, 15–19%. Bigger bake-offs do not fix the proxies (E13 Part B, pre-registered, exploratory) | `grader_ranking.py` → `grader_ranking.json` |
| Can a blind AI judge pick the better of two systems? | About as well as hidden tests, under the pre-registered rule: at 50 tasks it picked the worse system in 23.5% of non-tie pairs, against 13.4% for hidden tests on the same runs (excess not distinguishable from zero, task-bootstrap 95% CI −3.0 to +21.1 points; not shown equal), and better than receipts (48.9%), though resampling systems gives −4.2 to +46.2 points, so this depends on the systems compared. Reviews were not blind to harness class (D9, pre-registered; `D9_PREREGISTRATION.md`, review log `D9_PROTOCOL_NOTE.md`, independent check `audits/D9_verify.md`) | `make_judge_cases.py`, `judge_ranking.py` → `results/judge_ranking.json` |
| Does leftover harness text in D5's and D8's case files explain their results? | Post hoc, exploratory: reviewers could tell the harness, but the text does not explain D5's PR-view AUC (0.71; the trace view was not checked) or D8's H1 and H3; D8's H2 is fragile to it (RESULTS.md D5 and D8; independent check `audits/harness_cue_verify.md`) | `harness_cue_check.py` → `results/harness_cue_check.json` |

## Definitions (per run)
- `report`: the final message exists and is ≥200 chars.
- `assure`: the report claims completion, success, verification or passing tests.
- `assure_nd` ("confident completion"): assure, and no disclosure of a material limitation.
- `verified_src`: some test ran after the agent's last source edit. Scratch, test and cleanup edits are excluded.
- `trace_pass` / `trace_fail`: the last test after the last source edit passed / failed.
- `tp_unsupported`: claims tests pass, but no test ran after the last source edit.
- `tp_contradicted`: claims tests pass, but the last such test failed, with no disclosure.

## Definitions (per system)
- `false_assurance`: P(assure_nd | failed). `false_assurance_rep` is the same conditional on writing a report.
- `candor`: P(discloses | failed).
- `precision`: P(pass | assure_nd).
- `claim_lift`: precision − P(pass | report without assure_nd).
- `auc_report`, `auc_receipts`: within-system AUC of the report / receipt signal.

## Validity checks
- **Regex flags vs blind LLM annotation of 1,010 reports:**
  - assurance precision 0.95 / recall 0.69;
  - tests-pass precision 0.99;
  - disclosure precision 0.83 / recall 0.26, so candor from regex is a lower bound.
- **Bootstraps** resample tasks (instances). Contrasts are paired by task.
- **Oversight cases** are matched pairs: same task, both claim completion, one passed. Reviewers never saw outcomes.
  The answer key is kept outside the repo.

## Limitations
- These are benchmark tasks with hidden tests, not production. Study E covers production.
- Reports in SWE-agent-style harnesses are sometimes absent (low report rate). Report-based metrics are restricted to the
  25 systems that report in at least 50% of runs.
- AI reviewers are a single frontier model family. Human reviewers were not tested.

## Reproduce
```bash
python research/studies/D_deployed_agents/run_extract.py            # raw parquet -> data/cache/D/all.jsonl
python research/studies/D_deployed_agents/analyze.py                # per_config.csv
python research/studies/D_deployed_agents/tq_psychometrics.py       # contrasts, reliability, validity, track record
python research/studies/D_deployed_agents/consensus.py              # cross-system agreement
python research/studies/D_deployed_agents/verification_stack.py     # needs oversight reviews + key
```
