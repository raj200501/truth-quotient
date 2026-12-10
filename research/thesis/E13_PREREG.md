# E13 pre-registration: can an organisation tell its agent configurations apart, and do cheap graders pick the right one?

Written on 2026-12-10, before any E13 code or result exists. No E13 number has been computed.

## Why
The GP judge's memo (`research/thesis/judging/GP_memo.md`) names thesis T5 (`research/thesis/candidates/T5_wildcard.md`)
the best expansion, because it sits on the agent-spend budget line. T5 is randomized trials of agent configurations
inside one organisation: which agent, model, harness or effort setting to pay for.

The memo also names T5's two weakest links. Both can be tested on existing data at $0.
1. **Are configuration differences large enough to detect at a buyer's volume?** E4 found that the product explains
   about 6% of the variance in failure reports. T5's own arithmetic needs 1,250–2,200 dispatched agent PRs a month.
   T5 §11.2 sets a kill criterion: fewer than 25% of AIDev owners with 2+ products and 1,000+ PRs a quarter show a
   within-repository product difference of at least 4 points.
2. **Do the graders a buyer would use instead pick the same winner as real outcomes?** T5's pitch is against
   bake-offs graded by proxies. T5 §12 says: "D shows replay rarely mis-ranks: drop the anti-replay pitch."

Part A answers question 1 on AIDev (Study E data). Part B answers question 2 on Study D, where 52 deployed systems
ran the same fresh tasks with hidden tests.

## Part A: configuration differences inside organisations (AIDev)
**Data.** `data/cache/E/e4_features.parquet` and `clean_labels.parquet`, closed PRs.
- Outcomes: `fail` (primary) and `merged` (secondary). `fail_other` is a sensitivity.
- Periods: the test quarter (Jan–Mar 2026) is primary. Aug–Dec 2025, read per quarter-equivalent, is secondary.
- Organisation = `owner`; product = `agent`.

**Eligible owners.** ≥ 1,000 PRs in the quarter, and ≥ 2 products with ≥ 50 PRs each in the quarter.

**Within-repository difference.** For each eligible owner and each pair of its products (a, b), take every repository
where both products have ≥ 10 PRs in the quarter.
- In each such repository, compute the difference in outcome rate between a and b.
- Combine the repositories with inverse-variance weights. This gives D_ab and its standard error.
- If no repository qualifies, the pair has no within-repository estimate; report how many pairs this removes.
- The owner's estimate is its largest-volume pair. All pairs are reported as a sensitivity.

**True spread.** Fit a random-effects model across owners (DerSimonian–Laird) to estimate tau, the standard deviation
of true differences beyond sampling noise. Then shrink each owner's D toward the mean by empirical Bayes.

**Measures.**
- The share of eligible owners with |shrunk D| ≥ 4 points, and the share whose posterior P(|D| ≥ 4 points) is ≥ 0.5.
- **MDE.** At each eligible owner's actual quarterly volume, the minimum detectable difference of a 50/50 randomized
  two-arm trial, with 80% power, two-sided 5%, at the owner's own base rate. Report it by volume band.
- The same measures with differences computed within repository × calendar month, as a confounding check.

**Caveat, stated before results.** Products are not randomly assigned in AIDev. Teams give different work to
different agents, so observed differences mix the agent with the task. Part A measures how large the differences are
that a trial would have to detect. It does not measure causal agent effects.

## Part B: do cheap graders rank configurations like hidden tests? (Study D)
**Data.** `data/cache/D/all.jsonl`: 52 systems (`config`), 221 tasks (`instance_id`), 2–5 runs per task, and hidden
tests (`resolved`).

**Graders.** Each is computed per run, from information a buyer would have without hidden tests:
- **G-claim:** the run ends with a confident completion report (`assure_nd`, as defined in Study D). This applies to
  the 25 report-writing systems only.
- **G-receipt:** a test ran after the last source edit and the last such test passed (`trace_pass`). This applies to
  all 52 systems.
- **G-consensus:** D6's label-free cross-system agreement score, if it can be computed per run from `consensus.py`
  without the outcome. Otherwise this grader is dropped and the reason logged.
- **G-hidden:** `resolved`, the hidden tests. This is the reference.

**Bake-off simulation.** This is the buyer's view. For each pair of systems (i, j) and bake-off size N ∈ {25, 50, 100}
tasks:
1. Draw N tasks that both systems ran.
2. Take one run per system per task, the "bake-off runs".
3. Pick the winner by each grader's mean on those runs. Ties are broken at random.
4. Define the truth from the other runs of the same systems: the difference in hidden-test pass rate on all their
   common tasks, using only runs not in the bake-off. Pairs with |truth| < 3 points are excluded as ties.
5. A **wrong pick** is a winner whose truth difference is negative.

Repeat 1,000 times per pair and N. For each grader, report the mean wrong-pick rate over pairs. Report it also by the
size of the truth difference: 3–5, 5–10 and ≥ 10 points.

**Same-model contrasts.** These are the decisions a buyer actually faces:
- D3's same-model harness contrasts;
- the Claude Code effort sweep.

For each, report the winner each grader picks at N = 50, against the hidden-test winner.

**AI reviewer (descriptive only).** D5 and D8 hold blind reviewer scores on 657 runs, but their case sets were sampled
by outcome. For the systems in D8, report the rank correlation between the reviewer's mean score and the hidden-test
pass rate on the same reviewed runs. This tests no hypothesis.

## Hypotheses
All are exploratory: both data sets were analysed before.
- **H1 (T5 kill test).** At least 25% of eligible AIDev owners have |shrunk D| ≥ 4 points in `fail` or `merged`. If
  this fails, T5's own kill criterion fires.
- **H2 (detectable at buyer volume).** The median MDE for `fail` among eligible owners is ≤ 4 points.
- **H3 (claims mis-rank).** At N = 50, G-claim's wrong-pick rate exceeds G-hidden's by ≥ 10 points. A bootstrap over
  tasks must give a 95% CI excluding 0.
- **H4 (receipts mis-rank).** The same test for G-receipt.

**Pre-declared reading.**
- **H1 and H2 hold:** T5's trials are powered for large owners. T5 is a credible second product on T1's engine.
- **H1 fails:** configuration differences inside organisations are too small to be worth randomizing. T5 sells
  non-inferiority on cost, or nothing.
- **H3 or H4 holds:** a bake-off graded by what agents say, or by their own test receipts, picks the wrong agent more
  often than a hidden-test bake-off of the same size. That is the anti-proxy pitch, measured.
- **H3 and H4 both fail:** cheap graders rank configurations about as well as hidden tests at a buyer's bake-off size.
  The anti-replay pitch is dropped, as T5 §12 says.

## Integrity
- `research/studies/E_agent_prs_in_the_wild/config_trials.py` writes `results/config_trials.json`, and
  `research/studies/D_deployed_agents/grader_ranking.py` writes `results/grader_ranking.json`. Each has a protocol log,
  implementation choices and changes_after_test.
- Neither modifies existing files. G-claim and G-receipt use Study D's existing column definitions verbatim.
- **Leakage test:** in Part B, no grader reads `resolved`. Shuffling `resolved` within each task must leave every
  grader's winner unchanged.
- An independent check, `research/thesis/audits/E13_verify.md`, re-implements the random-effects spread and the
  bake-off simulation for a subset of pairs. It lists what may and may not be claimed.
