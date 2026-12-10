# Study A: the say-do gap in 51k coding-agent reports (first pass)

*Status (2026-12-10): written 2026-12-09 on 2024-era Llama-3.1 agents; frontier agents mostly do not misreport actions (RESULTS.md D1). `research/RESULTS.md` "Study A" is the source of truth.*

**Data:** `nebius/SWE-agent-trajectories` (CC-BY-4.0): 80,036 SWE-agent runs on 3,591 real GitHub issues,
Llama-3.1 8B/70B/405B, each with a hidden-test ground-truth label (`target`). Analysis population: the
51,058 runs where the agent itself chose to `submit` (its final message is a report).

**Question:** when an agent tells you what it did ("fixed the issue and verified the fix"), how often is that true,
and can you tell *without labels*, from its own execution trace alone?

## Headline numbers

| | |
|---|---|
| Final reports that explicitly claim success | 55.6% |
| Success claims that are false (hidden tests fail) | **69.9%** |
| "Fixed **and** verified" claims that are true | **33.8%** (a reader hears roughly 95%) |
| Brier score of agent claims (verbal-probability mapping) | **0.438**, worse than a constant guess (0.1866) |
| Brier score of a label-free trace model | 0.1679 |
| AUC (predicting real success) from the agent's report text | 0.6018 |
| AUC from trace features only | **0.7084** |
| AUC from report + trace | 0.7105 (the report adds almost nothing) |

### Label-free contradiction detectors on "verified success" claims (n=25,857)
| Detector (trace only, no labels) | Share flagged | P(actually fixed \| flagged) |
|---|---|---|
| no_source_edit_at_all | 5.9% | 3.5% |
| no_run_after_last_source_edit | 10.7% | 18.2% |
| last_run_shows_error | 6.5% | 22.9% |
| last_edit_rejected_by_linter | 0.3% | 17.3% |
| repo_tests_failed_after_edit | 0.4% | 34.4% |
| ANY (trace contradicts or fails to support the claim) | 22.4% | 16.7% |

Flags are 83% precise for false claims. They catch 27% of them
using simple rules, with no model and no labels.

## Caveats (honest)
- Models are 2024-era Llama-3.1 SWE-agent runs. Modern frontier agents resolve far more tasks, so the base rate of false claims will differ. Replicated on 2026 frontier systems in Study D: frontier agents mostly do not misreport actions (RESULTS.md D1).
- Claim detection is regex-based and was not separately validated for Study A. `analyze_auditors.py` → `results/auditor_experiment.json` is the 2024 SWE-bench reference for the D5 blind-reviewer experiment.
- Within the same task, trace support separates success from failure only weakly (mean within-task AUC 0.5551). Much of the signal is task difficulty, which is still useful for trust scoring but is not a per-run lie detector.

Reproduce: `python research/studies/A_report_fidelity/extract.py <shard> <out>` for each shard, then `python research/studies/A_report_fidelity/analyze.py`.
