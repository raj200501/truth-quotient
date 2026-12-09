# Competitive update: evidence budgets for agent release claims

Checked December 8, 2026 (America/Chicago), after syncing `f7d2761`.

**Finding:** the new experiments do not establish an uncontested frontier wedge. A claim that no company combines say–do verification, scoring, and assurance is not justified by an inventory of public product pages. Missing documentation does not establish missing capability.

## Verified overlap

| Source | Publicly described capability | Consequence for TQ |
|---|---|---|
| [Judgment Labs](https://www.judgmentlabs.ai/) | Monitoring and improvement for long-horizon agents, including recurring failure discovery | Basic production trace monitoring is crowded |
| [Arena Alignment Index](https://arena.ai/blog/ai-alignment-index) | Cross-model alignment measurement on real agent sessions, including claims about checks | Usage-derived agent trust measurement is not new |
| [Transluce / Docent](https://transluce.org/docent/blog/coding-agent-behaviors) | Analysis of overselling and other misaligned behavior in real coding sessions | Say–do analysis has direct research overlap |
| [ThruLine Done-Claims Benchmark](https://thrulinehq.com/research/done-claims-benchmark) | Claims checked against execution records, receipts, stale-run checks, and an evaluation harness | Claim→run→version receipts cannot be presented as a first |
| [claimproof](https://pypi.org/project/claimproof/) | Runtime completion gating on machine-checkable evidence; an adjacent package probes data tests | Evidence gates and deliberate verification probes have prior art |
| [Braintrust online scoring](https://www.braintrust.dev/foundations/online-scoring) | Automated span- and trace-level production scoring | Continuous scoring is an existing platform feature |
| [MAPIE](https://mapie.readthedocs.io/en/stable/content/getting-started/choosing-algorithm/) | Risk control for target precision/recall, with assumptions and infeasible outcomes | Statistical thresholds and abstention are available methods |
| [CORA](https://arxiv.org/abs/2604.09155) | Conformal risk control for GUI execute/abstain decisions and intervention routing | Risk-budgeted agent gating is existing research |
| [Almeida et al., 2025](https://proceedings.mlr.press/v266/almeida25a.html) | High-probability risk control under covariate shift using importance weighting | Shift-aware risk control is not an untouched algorithmic category |

These are capability descriptions, not independent performance evaluations. We did not install or benchmark any vendor. A search also surfaced a GitHub project called `reallysaurabh/riskgate`, but the repository page and public API returned inaccessible/404 when checked; its search excerpt is an **unverified lead**, not a basis for a product claim.

## The narrow hypothesis that remains worth testing

An enterprise engineering team could buy **evidence collection for agent release decisions under a verification budget**: current artifacts and approved checks, replay when needed, randomized sentinel audits, and workflow-specific uncertainty. The defensibility would have to come from deployment integrations, trusted execution boundaries, and consented independent outcome data. A calibration formula or IQ-style normalization is not that moat.

The existing experiments support the importance of those requirements. They do not yet test the proposed integrated policy against receipt tools, CI, judges, or replay-all at matched cost. No search can certify that all competitors lack the integrated workflow, and a public absence claim should not appear in the pitch.

## Claims suitable for a VC discussion now

- “We tested how source-model results behave when failures become rare, and the apparent alert quality collapses under a prior shift.” Attach the fixed-score assumptions and older-agent scope.
- “We built a narrow prototype that binds approved checks to current artifacts, with explicit unknown outcomes.” Attach the 16 authored-case limitation and lack of OS isolation.
- “Our next product experiment measures how targeted and random verification can improve incident discovery while retaining an auditable population estimate.” Attach the fact that current budgeted-audit results are synthetic.

Do not claim uniqueness, an insurer-validated risk model, frontier-model accuracy, a production failure SLA, tamper-proof evidence, or a measured customer ROI. The first commercial milestone should be a prospective engineering-platform pilot. If existing CI and receipt tools meet the same contract at the same cost, the proposed wedge fails.

Full code, results, assumptions, and proposed falsification criteria: [rare-event assurance study](../studies/rare_event_assurance/README.md).
