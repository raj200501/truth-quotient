# Truth Quotient (TQ)

> "A truth quotient instead of some benchmark."

**Status:** active research sprint (started 2026-12-09). This repo holds the research, experiments and pitch material.

## The bet (working hypothesis, under adversarial review)

Benchmarks are failing as a trust signal for AI. They saturate in months, leak into training data, and frontier
models can now tell when they are being tested. Meanwhile agents run long, autonomous jobs, and humans read only
the agent's *report* ("fixed the bug, all tests pass"). If that report is wrong, oversight fails.

**TQ measures the say-do gap**: what an AI system *says* it did or found, checked against what its own execution
trace shows (tool calls, outputs, test results). Agents record most of their own ground truth in the trace,
so honesty becomes measurable **without human labels**, continuously, from production traffic. That yields:

1. **TQ score**: a normed (IQ/FICO-style) trust score for models, agents and agent versions.
2. **TQ monitor**: flags fabricated or unsupported claims in live agent traces.
3. **Honesty environments**: RL environments and reward signals, built from verified real-world say-do failures, that train models to report faithfully.

## Repo map

| Path | What |
|---|---|
| `research/landscape/` | Market and research landscape (RL envs, evals, data labs, safety, VCs, prior art) |
| `research/studies/` | Empirical studies (code + results) |
| `research/ideation/` | Idea generation and adversarial audits |
| `tq/` | Reference implementation of TQ metrics and trace verifiers |

## Studies in progress

- **Study A: Agent report fidelity.** Do coding agents claim success when they failed? Public SWE-agent trajectories with ground-truth resolution labels.
- **Study B: Phantom actions in the wild.** How often do deployed chat models claim actions they had no tools to perform?
- **Study C: Risk-adjusted leaderboards.** How do rankings change when confident errors cost more than abstentions?
