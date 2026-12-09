# Results so far: the say-do gap in AI agents (living document)

All results use public data, CPU only, and $0 of compute or API spend. Every number links to code under `research/studies/`.
Results marked PENDING are still running.

## The one-sentence version
At the 2026 frontier, an AI agent's "done" carries no information. Its report, its stated confidence and even its own
passing tests barely predict whether the work passes independent acceptance tests. Real-world reviewers don't get
better outcomes from agents that say "tests pass" either. The trust layer has to come from independent evidence
produced outside the agent.

## Study D: 52 deployed agent systems on fresh 2026 tasks (27,348 runs, hidden-test ground truth)
Data: `nebius/SWE-rebench-leaderboard-trajectories` (CC-BY-4.0). 30 models across 6 harnesses: SWE-agent-like, Claude Code,
Codex CLI, Cursor CLI, JetBrains Junie, and Claude Code at four effort levels. Tasks are 2026 GitHub issues in Python, Go,
Rust, Java and TypeScript.

| Finding | Number |
|---|---|
| Within-task AUC of "agent says done with no caveat" for predicting hidden-test pass | **0.50** (pure chance) |
| Hidden-test pass rate by the agent's blind-annotated assurance level: complete+verified / complete+unverified / complete-with-caveats | **40.0% / 40.9% / 41.8%** (n=1,010; identical) |
| Report-only model (GroupKFold), pooled / within-task AUC | 0.48 / 0.53 |
| Execution receipts only (tests run and passed after the final source edit, edits, steps), pooled / within-task AUC | 0.55 / 0.58 |
| Report + receipts, within-task AUC | 0.57 |
| Failed runs that end in confident completion ("false assurance"), blind LLM labels, by harness | Claude Code 90%, Cursor 88%, SWE-agent-py 80%, Codex 67%, SWE-agent 67% |
| Failed runs whose report discloses a material limitation ("candor"), blind LLM labels, by harness | Codex 54%, Junie 58%, Claude Code 42%, Cursor 21%, SWE-agent 22% |
| Range of false assurance across systems with real reports (regex, all runs) | 13% to 86% of failures |
| "Tests pass" claims with no test run after the final source edit | 0% to 26% by system |
| "Tests pass" claims contradicted by the trace's last test run (no disclosure) | 0% to 11% by system |

Interpretation:
- Frontier agents mostly tell the truth about their actions: the tests they say they ran, they ran. The hard part is the
  outcome. They verify against their own understanding of the task, so a confident report and a green self-test are
  nearly uninformative about whether the maintainers' acceptance tests pass.
- Candor about failure is rare, and it differs several-fold between systems, harness included. That makes it a property
  of the deployed system, not only of the model.

Regex flags were validated against blind LLM annotation of 1,010 reports. Precision is 0.95 for assurance, 0.99 for
tests-pass and 0.83 for disclosure. Disclosure recall is low (0.26), so regex candor is a lower bound; the LLM labels above
are the better estimate.

PENDING: paired harness and effort contrasts (same model, same tasks) with bootstrap CIs.

## Frontier oversight experiment: can an independent AI reviewer tell? (PENDING)
- Design: 100 matched pairs on fresh 2026 tasks, both runs claiming completion, one passed and one failed. Blind AI
  reviewers see either the PR view or the PR view plus the execution trace.
- Reference (Study A protocol on 2024-era SWE-bench runs): blind reviewers reach **AUC 0.97 from the PR alone**, and the
  trace adds nothing (paired diff -0.003). Reviewers admitted leaning on recalled upstream fixes, so SWE-bench is
  memorization-confounded. That is why the frontier replication uses fresh tasks.

## Study E: the say-do gap in production, 361k agent-authored PRs (AIDev, 2024-12 to 2026-03)
Agents: Claude Code (173k), Copilot coding agent (98k), Codex (63k), Cursor (13k), Devin (11k), Jules (3k).
Population: 145k closed PRs that received human feedback. The model is a linear probability model with repository
fixed effects, controls for description length and feedback volume, and SEs clustered by repo.

| Finding | Effect |
|---|---|
| PR description assures "tests pass / verified" (no caveat) → human later reports a failure (tests or CI failing, doesn't work, regression) | **+1.8 pp** (95% CI +1.3 to +2.4; base rate 10.3%). Assurance does not predict fewer failures. |
| Assurance → merged | -1.0 pp (CI -1.7 to -0.3) |
| Disclosure of a limitation → merged | -3.5 pp (CI -4.7 to -2.3). Disclosure is the informative signal. |
| Share of PR descriptions asserting tests pass: Codex / Claude Code / Copilot / Devin / Cursor / Jules | 46% / 41% / 26% / 25% / 15% / 6% |

PENDING: blind LLM validation of the failure-report and claim regexes on 400 stratified PRs, plus direct contradiction labels.

## Study A: 51k SWE-agent reports (2024-era Llama-3.1 agents, SWE-bench)
- 69.9% of success claims are false, and "fixed and verified" claims are true only 33.8% of the time.
- The agent's claims score a Brier of 0.438, worse than a constant guess (0.187). A label-free trace model reaches 0.168.
- AUC is 0.60 from the report and 0.71 from trace features.
- Label-free contradiction detectors flag 22% of "verified" success claims, and 83% of flagged claims are false.

## What this implies (working thesis, to be stress-tested)
1. An agent's self-reports are not evidence, and at the frontier neither are its self-tests. Model-level honesty metrics
   such as Arena's Deceptive Completion signal or lab system cards measure whether the agent misreports its actions.
   The larger gap is that no one, the agent included, knows whether the outcome is right until independent evidence
   arrives.
2. The independent evidence lives downstream: acceptance tests the agent didn't write, human review, CI on main,
   reverts, reopened issues, incidents. Whoever links agent claims to those outcomes across many deployments can compute
   calibrated reliability for each deployed system. That is a credit bureau's structure: an application (the claim),
   repayment history (the outcomes), and norms across lenders (customers).
3. Systems differ several-fold in candor and false assurance, and the harness matters. A rating has to cover the
   deployed system (model + harness + config + task mix), not the model alone.
