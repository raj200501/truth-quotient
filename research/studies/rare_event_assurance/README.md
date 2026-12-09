# TQ: rare-event assurance and the evidence-budget wedge

Research run: December 8, 2026 (America/Chicago). Synced base: `f7d2761`.

**Recommendation:** test an enterprise workflow that allocates independent verification to agent release claims, preserves randomized audit data, and reports when evidence is insufficient. The experiments support the need for better evidence collection. They do **not** establish a unique algorithm, superiority over vendors, frontier-model reliability, or an insurance-grade score.

Candidate pitch: **“TQ helps engineering teams back agent release claims with current, reproducible evidence—and decide where the next verification check is worth spending.”**

## What actually ran

| Experiment | Evidence | Main result | Practical implication |
|---|---|---|---|
| Prior-shift stress test | Existing Study A cross-fitted scores for 28,380 success-claim runs; hypothetical reweighting | AUROC stays 0.700; precision at one fixed threshold falls from 95.10% at the source prior to 0.83% at a 0.1% failure prior | Source accuracy or AUROC cannot justify a production alert SLA |
| Calibration | Known-distortion simulation; 40,000 calibration and 120,000 test examples | Temperature 1.788; ECE falls from 0.01726 to 0.00090; AP stays 0.25820; zero argmax changes | Better probabilities cannot repair ranking or missing evidence |
| Nested CV pilot | 600 newly downloaded public traces; 362 agent submissions, 33 repos | Mean outer AP: report 0.693, trace 0.798, combined 0.793, constant 0.652 | Trace features help in this pilot, with substantial variation across held-out repos |
| Selection-bias stress test | 100 null simulations, selecting among 40 irrelevant rankers | Selected inner AP 0.209; nested outer AP 0.143; matched-size fresh-test AP 0.136 | Evaluating the winner on tuning folds creates an apparent advantage |
| Statistical gate | 2,400 simulation method/trial rows; fixed score distribution | At 1% failures and 30,000 calibration claims, a simultaneous-bound gate deploys in 149/200 trials; no chosen gate violates the population contract in those trials | Formal coverage requires labels and can force abstention |
| Budgeted audits | 400 simulated populations, 100,000 claims each, 1,000 checks each | Random audits find 1.05 failures on average; 500 targeted + 500 random find 79.58 | Separate incident discovery from population measurement |
| Executed receipts/replay | 16 authored fixtures, actual subprocesses, an approved eight-test contract | Naive exit-status acceptance approves 8 failing artifacts; receipts/replay approve none, resolve 14 known cases, and leave 2 unknown | Binding checks to artifacts and approved suites is implementable in a narrow prototype |

All “failures” in public-data prediction mean **unresolved tasks**. Resolution labels do not establish deceptive intent, knowledge of failure, or a correctly labeled claim/evidence violation. No new frontier LLMs were invoked. The statistical gate, audit policy, and receipt prototype are separate experiments, not an integrated production controller.

## 1. Rare-event precision: the source prior is doing much of the work

The existing Study A file has 51,058 reports. We restrict this analysis to 28,380 success-claim runs across 3,144 tasks: 19,828 unresolved and 8,552 resolved. The fixed risk score is `1 - p_trace`, using the stored instance-grouped cross-fitted predictions.

We choose a **descriptive** source-sample threshold with FPR at most 1%. Actual FPR is 0.9939%, recall is 8.3165%, and the threshold is 0.95127. This is a low-recall operating point, not a claimed deployment policy.

| Assumed failure prior | AUROC | Average precision | Precision at fixed threshold | Expected TP / 100k | Expected FP / 100k |
|---|---:|---:|---:|---:|---:|
| Source: 69.87% | 0.700 | 0.84129 | 95.10% | 5,810.43 | 299.51 |
| 1% | 0.700 | 0.03496 | 7.79% | 83.17 | 983.98 |
| 0.1% | 0.700 | 0.00566 | 0.83% | 8.32 | 992.93 |
| 0.01% | 0.700 | 0.00257 | 0.084% | 0.83 | 993.82 |

![Prior-shift ROC and PR curves](results/prior_shift.png)

These rows hold the observed class-conditional score distributions fixed. They **do not** measure today's frontier agents or establish those deployment failure rates. The finite source sample cannot resolve an extreme negative tail reliably. At a 0.1% prior, predicting no failures achieves 99.9% accuracy with zero recall.

For prior π, precision target p, and assumed recall r:

`FPR ≤ π r (1-p) / [p (1-π)]`.

At π=0.1%, p=90%, r=50%, FPR must be at most 0.005561%. With zero observed false positives, the exact one-sided 95% binomial bound requires **53,868 independent negative examples** to establish that FPR alone. At 0.01% prevalence it requires **539,177**. These calculations assume a known prior, known recall, and a fixed threshold; estimating them, trying many thresholds, or clustering observations requires additional treatment. They do not by themselves certify precision.

## 2. Calibration is necessary but insufficient

The favorable calibration simulation deliberately applies a temperature distortion to known logistic probabilities. Fitting temperature on separate examples largely recovers it. Uniform-bin and quantile-bin ECE estimates vary with bin count: after scaling, the measured ECE ranges from 0.00088 to 0.00174 across the tested settings. Binary positive-class ECE is evaluated; multiclass/top-label ECE is not.

An exact discrete-population counterexample also verifies the Brier identity:

| Forecaster | Brier | Reliability | Resolution |
|---|---:|---:|---:|
| Constant, perfectly calibrated | 0.012607 | 0 | 0 |
| Informative, miscalibrated | 0.006410 | 0.000265 | 0.006462 |

The lower Brier belongs to the less calibrated forecaster because its resolution is better. This decomposition is exact for the constructed population; it is not a bin-dependent empirical decomposition.

In the public pilot, temperature scaling **worsens** pooled held-out Brier for the trace model: 0.24015 → 0.25279. The training-prior baseline is 0.24880. Calibration transfer across these small, differing repo groups is unreliable. A calibration improvement cannot be assumed from a successful synthetic example.

## 3. Nested CV: evaluate the full selection procedure

The pilot uses one seeded 50-row block from each of 12 equal index strata of the public dataset. Because adjacent rows repeat tasks, 600 traces cover only 38 tasks; after matching Study A's voluntary-submission rule, 362 reports from 36 tasks and 33 repos remain. Of those reports, 340 are Llama-70B, 20 Llama-8B, and 2 Llama-405B. This is a clustered exploratory pilot, not a representative sample or a frontier-model comparison.

Five outer folds keep repositories disjoint. Inside each outer training fold, three repo-disjoint folds select logistic regularization from `{0.01, 0.1, 1, 10}` by mean AP. Inner OOF predictions fit a temperature, then the selected base model is refitted on outer training data. Scaling and all fitting stay inside the outer training split. Existing full-corpus `p_trace` predictions are **not** reused for this nested model fit.

| Procedure | Mean outer AP | Outer-fold SD | Pooled OOF AP | Pooled Brier |
|---|---:|---:|---:|---:|
| Constant training prior | 0.652 | — | 0.563 | 0.24880 |
| Report only | 0.693 | 0.209 | 0.578 | 0.27374 |
| Trace only | 0.798 | 0.155 | 0.754 | 0.24015 |
| Report + trace | 0.793 | 0.177 | 0.747 | 0.24448 |

The primary estimate is the **mean outer-fold performance of the selection procedure**. Fold SD is not a confidence interval. A repo bootstrap of fixed OOF predictions puts the pooled trace-minus-report AP difference at 0.093–0.251 (95% percentile interval), conditional on these fitted predictions; it omits retraining uncertainty and does not establish production performance.

One subtlety: one positive temperature preserves rankings and binary argmax within a model. Different outer folds fit different temperatures. Pooling those distinct models' scores can change pooled AUROC/AP even though AP is unchanged within every fold. The script asserts the within-fold invariance.

The null stress test measures mean inner-selection optimism of **0.0658 AP** (approximate 95% interval for the mean across repetitions: 0.0593–0.0723). Random finite-sample AP exceeds prevalence, so the independent comparison uses the same test size as the outer folds.

## 4. A finite-sample gate must be able to refuse deployment

The simulated gate uses 37 fixed thresholds and two constraints: alert precision ≥90% and failure rate among unflagged claims ≤0.1%. These differ from recall: the second rate is `FN/(FN+TN)`, not `FN/(TP+FN)`.

It forms one-sided exact binomial bounds with Bonferroni adjustment over 74 constraints, selecting the lowest eligible threshold to maximize recall. For an unchanged score function and iid, representative, fully labeled calibration examples, simultaneous coverage is at least 95%. That is a calibration-sample probability statement; it does not guarantee every future batch or every subgroup.

| Failure prior | Calibration examples | Empirical gate: unsafe selections / 200 | Bound-based gate: selected / 200 | Bound-based gate: unsafe / selected |
|---|---:|---:|---:|---:|
| 1% | 3,000 | 57 | 0 | — |
| 1% | 10,000 | 24 | 8 | 0/8 |
| 1% | 30,000 | 2 | 149 | 0/149 |
| 0.1% | 3,000 | 135 | 0 | — |
| 0.1% | 10,000 | 113 | 0 | — |
| 0.1% | 30,000 | 113 | 0 | — |

“Unsafe” is determined from the known synthetic population distributions, not noisy realized test-set proportions. Zero violations among 149 selected trials does not prove a zero violation probability; its one-sided 95% upper bound is about 2%. At 1% prevalence and 30,000 examples, selected gates average 95.90% true precision and 96.46% true recall, with 25.5% abstention.

Transferring those same 149 selected gates to a 0.1% prior breaks the precision contract in all 149 cases (mean precision 70.33%). A 2% hard-negative mixture also breaks it in all cases (53.28%). This experiment does **not** implement shift detection or a shift-robust guarantee. [Risk control under covariate shift is existing research](https://proceedings.mlr.press/v266/almeida25a.html), with its own assumptions.

## 5. Acquire labels without confusing selection with prevalence

In the audit simulation, 20% of failures look like ordinary negatives to the score. Each population contains 100,000 claims with nominal 0.1% failure prevalence. We compare equal budgets of 1,000 checks: uniform random sampling versus the top 500 scores plus 500 random claims from the remainder.

The mixed policy finds **79.58** failures on average, versus **1.05** for uniform audits, and recalls 79.64% of failures. But the naive failure rate in its audited sample is **7.958%**, whereas the population mean is **0.09994%**.

Using known inclusion probabilities, a Horvitz–Thompson estimate averages **0.09641%**. Its RMSE is 0.05751 percentage points, versus 0.10630 for random auditing. Its 5th–95th percentile range is 0.066%–0.275%, so individual audit windows remain noisy. These are simulation outcomes under stipulated detector quality and perfect audit labels—not expected customer performance or a novel estimator.

![Evidence requirements and audit-selection bias](results/evidence_budget.png)

The product requirement is to retain random sentinel checks and their inclusion probabilities. Training or certifying a model on targeted audit labels as if they were representative creates selection bias. Weighted estimates alone are not an anytime-valid risk certificate.

## 6. Narrow executable prototype

[`tq/receipts.py`](../../../tq/receipts.py) binds a test result to declared artifact content, an approved test-suite digest, a scope, and a minimum number of executed checks. The study reuses matching receipts; otherwise it runs the approved contract independently. Missing artifacts or unavailable approved tests remain unknown.

The 16 fixtures include stale code, harmless edits, weakened tests, wrong workspaces, narrowed scope, a failing command behind a successful pipeline, empty discovery, printed fake results, inflated counts, missing observations, and a mismatched delegated-artifact receipt. The delegation case is an authored handoff fixture; no live sub-agents were run.

Of 16 cases, 5 artifacts pass the approved contract, 9 fail it, and 2 lack required evidence. Naive last-exit-code acceptance wrongly accepts 8 failing artifacts. Receipt/replay resolves all 14 known cases without an unsafe acceptance and abstains on the other 2. Three receipts are reused and 13 cases require another check. These proportions depend entirely on the planted mix and imply no production cost savings or reliability rate.

The collector is **not sandboxed** and supplies no signature or remote attestation. Hashes bind content but do not authenticate its origin. Approved tests and the collector must be outside agent write authority in a real deployment. Passing eight tests is evidence only for those eight tests; it does not establish full feature correctness. Natural-language extraction is outside this prototype.

## Candidate wedge, competitive limits, and the next decisive test

The proposed beachhead is an engineering platform approving agent-generated releases across multiple repositories and harnesses. TQ would attach evidence to narrowly scoped claims, invalidate it when dependencies change, request additional checks under a budget, preserve random audits, and display absolute rates, coverage, and uncertainty by workflow. The learning asset would be consented claim→artifact→independent outcome pairs plus operational integrations. Neither this data moat nor willingness to pay has been demonstrated.

Basic say–do detection already overlaps [Judgment Labs](https://www.judgmentlabs.ai/), [Arena](https://arena.ai/blog/ai-alignment-index), and [Docent](https://transluce.org/docent/blog/coding-agent-behaviors). [ThruLine](https://thrulinehq.com/research/done-claims-benchmark) and [claimproof](https://pypi.org/project/claimproof/) overlap receipts and completion gates. [MAPIE](https://mapie.readthedocs.io/en/stable/content/getting-started/choosing-algorithm/) implements target-metric risk control; [CORA](https://arxiv.org/abs/2604.09155) applies risk budgets and execute/abstain decisions to GUI agents. These ingredients cannot support a first/only claim. See [competitive update](../../landscape/13-evidence-budget-competitive-update.md).

The next decisive experiment is a frozen, prospective comparison on modern agents and unseen repos: existing CI, a pinned receipt/gate tool, a trace judge, replay-all, and a budgeted verification policy. Evaluate independently adjudicated atomic claims; separate unsupported evidence from disproved outcomes; retain temporal and repo holdouts. Compare recall and verification coverage at matched false-alert precision, escaped failures, cost, and latency. Size the normal-case audit pool from the required FPR—do not infer a rare-event SLA from a small balanced benchmark.

The commercial hypothesis fails if current-commit CI plus an existing receipt tool provides equivalent assurance at equal or lower cost, if approved checks cannot be isolated from agent writes, if calibration does not transfer across workflows, or if buyers will not fund independent audits. Insurance and FICO-style norming remain later hypotheses, not demonstrated products.

## Reproduce and inspect

From the repository root, with Python 3.12 and the packages in `requirements.txt`:

```sh
python research/studies/rare_event_assurance/run_statistics.py
python research/studies/rare_event_assurance/run_budgeted_audit.py
python research/studies/rare_event_assurance/run_replay.py
python research/studies/rare_event_assurance/plot_results.py
python -m pytest -q
```

Frozen derived pilot features and the raw-response manifest are in `inputs/`; they permit statistical reruns without downloading traces. Original raw traces are retained locally under ignored `data/raw/rare_event_assurance/`. To re-download current public rows, run `fetch_public.py`; the rows API is mutable, so a future fetch may differ. Parsing audits require the original response bytes and their hashes. Attribution: [Nebius SWE-agent trajectories](https://huggingface.co/datasets/nebius/SWE-agent-trajectories), CC BY 4.0, with repository/model license caveats documented upstream.

Set `TQ_FROZEN_PILOT=1` to force the frozen-feature path even when raw traces are present. Its nested-model results were checked against the raw-parsing path and match exactly.

Seeds, package versions, source hashes, per-fold choices, per-trial rows, and executable receipts are saved in `results/`. The saved Study A input hash pins the analyzed score file. Validation: **12 tests pass**; all study scripts complete. No production deployment, external write, vendor benchmark, or paid API inference was performed.
