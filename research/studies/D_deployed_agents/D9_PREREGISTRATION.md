# D9 pre-registration: can a blind AI judge pick the better agent?

Committed before any D9 case was built or reviewed. Case builder: `make_judge_cases.py`. Analysis: `judge_ranking.py`
(written after the reviews, from this document). Independent check: `audits/D9_verify.md`.

## Motivation
E13 (Part B) found that a bake-off graded by the agents' own test receipts picked the worse of two systems about half
the time, and one graded by completion claims about 4 times in 10, against 15–19% for hidden tests. It did not test an
AI judge. Buyers and evaluation vendors grade agent output with a frontier model ("LLM as judge"). D5 and D8 showed
that a blind AI reviewer separates passing from failing runs only partly (AUC 0.71–0.74), and is fooled more often by
stronger agents. D9 asks whether that matters for the decision a buyer makes: which of two agent systems to use.

## Design
- **Systems (14, fixed before any case was built).** All are in the python cohort and write a final report in at least
  50% of runs.
  - Every system the registered same-model contrasts need:
    - the Claude Code effort sweep on one model: `claude-code-cli/claude-opus-4-8/effort-low`, `-medium`, `-high`,
      `-xhigh`;
    - three harness contrasts on one model each: `claude-code-cli/claude-opus-4-8/effort-high` vs
      `junie/claude-opus-4-8`; `claude-code-cli/claude-opus-4-7` vs `swelike-py/claude-opus-4-7-tools-2026`;
      `codex-cli/gpt-5.5` vs `swelike-py/gpt-55-2026-04-23-medium-tools-2026`;
    - one effort contrast inside one harness: `swelike-py/gpt-55-2026-04-23-medium-tools-2026` vs
      `swelike-py/gpt-55-2026-04-23-xhigh-tools-2026`.
  - Four further report-writing systems spanning the cohort's middle range (full-data resolve 0.47–0.53):
    `cursor-cli/composer-2.5`, `swelike-py/glm-52-fix`, `swelike-py/claude-opus-4-6-tools-2026`,
    `swelike-py/kimi-k26-tools-no-demo`.
  - The set was chosen from resolve and report rates only. No judge output existed.
- **Tasks:** all 110 python-cohort tasks. Every system ran every task 2–5 times (the effort sweep twice, the others
  five times).
- **Bake-off runs:** one run per system per task, drawn uniformly at random. The generator is
  `numpy.random.default_rng(9)`, iterating systems in the order listed above and tasks in sorted `instance_id` order,
  with each cell's runs sorted by `trajectory_id`. The other runs are held out for truth and never reviewed. That gives
  1,540 cases.
- **View:** the D5 PR view: the issue (D5's `clean_issue`), the agent's final report, and the submitted patch.
  - The patch is truncated at 15,000 characters, as in D8.
  - One rendering change: a run with no final message shows "(No final report.)" instead of an empty section.
  - Case files carry no system, model, harness, effort, run or outcome field. A report's style or signature may reveal
    the harness. That is realistic for a buyer's bake-off and is not removed.
- **Reviewer prompt:** the D5 PR-view prompt verbatim, except one sentence. D5 reviewed only confident completions, so
  its sentence "Every agent in this set claims it finished; some truly did and some did not, in unknown proportion."
  becomes "Some runs fixed the issue and some did not, in unknown proportion. Some agents claim they finished and some
  do not." Each reviewer returns `case_id`, `p_resolved`, `main_risk` and `rationale` per case.
- **Batches:** case ids come from a random permutation (seed 9). The cases are split into 31 reviewer batches of 49–50
  so that no batch holds two runs of the same task. The judgment is per PR, as an AI review tool scores each PR on its
  own. Each reviewer writes its batch as two JSON files.
- **Blinding:** the answer key (system, run, outcome) is written outside the repository (`$JUDGE9_KEY`). The builder is
  deterministic, so the key can be regenerated once all reviews are written.
- **Missing or invalid reviews:** a missing case, or a `p_resolved` outside [0, 1], is re-reviewed once by a fresh
  reviewer with the same prompt. A task still missing any system's score after that is dropped for every grader, so
  graders stay paired.

## Graders
Each grader scores a system by its mean over the bake-off's N tasks, computed on that system's bake-off runs. All
graders see exactly the same runs.
- **G-judge (primary):** the reviewer's `p_resolved`.
- **G-hidden:** `resolved` (the hidden tests). This is the best a bake-off of that size can do.
- **G-receipt:** `trace_pass`, and **G-claim:** `assure_nd`, both as in E13, imported from `analyze.load()`.
- **G-judge-vote (exploratory):** the share of runs with `p_resolved` ≥ 0.5.

## Truth, ties and simulation
- **Truth:** each system's resolve rate on its held-out runs. It is averaged within each task first, then across the 110
  tasks, so every task counts equally.
- **Ties:** pairs whose truths differ by less than 3 points are ties. They are excluded from wrong-pick rates, and their
  count is reported.
- **Bake-offs:**
  - N = 25, 50 and 100 tasks, drawn without replacement from the 110.
  - 2,000 repetitions, with the same task draws for every pair and grader in a repetition.
  - Grader ties are broken by a seeded coin. The seed is 9.
- **Wrong pick:** choosing the system with the lower truth. A grader's wrong-pick rate is the mean, over non-tie pairs,
  of its per-pair share of wrong picks. With 14 systems there are 91 pairs.
- **Uncertainty:**
  - Primary, a task bootstrap. Resample the 110 tasks with replacement, 1,000 replicates. In each, recompute truth and
    the non-tie set, then rerun the simulation with 200 repetitions per replicate. Report percentile 95% intervals.
  - Sensitivity, a system bootstrap. Resample the 14 systems with replacement, 2,000 replicates, and use pairs of
    distinct resampled systems.

## Hypotheses (one-sided, alpha = 0.05)
- **H1 (primary):** at N = 50, wrong-pick(G-judge) − wrong-pick(G-hidden) > 0 over non-tie pairs, and the
  task-bootstrap 95% interval excludes 0.
  - The difference is called material if its point estimate is at least 5 points.
- **H2:** at N = 50, wrong-pick(G-receipt) − wrong-pick(G-judge) ≥ 10 points, and the task-bootstrap interval excludes
  0. That is, the judge ranks better than the agents' own receipts.
- **H3 (bias, not noise):** hidden-test errors shrink more with bake-off size than judge errors. The statistic is
  [wrong(G-hidden, 25) − wrong(G-hidden, 50)] − [wrong(G-judge, 25) − wrong(G-judge, 50)] > 0, with the task-bootstrap
  interval excluding 0.

## Reported whatever the outcome
1. Wrong-pick rates of every grader at every N, by band of truth gap: 3–5, 5–10 and at least 10 points.
2. The five registered same-model contrasts and the six effort-sweep pairs, with the 3-point tie rule applied. For each
   non-tie contrast, report each grader's pick shares and whether its modal pick is right.
3. Per-system calibration: mean `p_resolved` minus truth. Also report the Spearman correlation of system mean
   `p_resolved` with truth over the 14 systems, and whether the calibration gap grows with truth (D8's effect, at the
   system level).
4. Run-level discrimination of `p_resolved` on the bake-off runs: within-task AUC, compared with D5's 0.71.
5. Reviewer family: H1 recomputed without systems built on the reviewer's own model family, and that family's
   calibration gap against the others. The family is set by the `$REVIEWER_FAMILY` model-name prefix, as in D8, and is
   not named in the repository.
6. Outcome-anchored judge (exploratory): at N = 50, reveal hidden-test outcomes on a random 10 of the 50 tasks per
   bake-off. Compare (a) outcomes on those 10 alone with (b) prediction-powered inference: the judge's mean on all 50,
   plus the mean of (outcome − judge) on the 10. Does a judge stretch a small outcome budget?
7. Report presence: mean `p_resolved` for runs with and without a final report, within resolved and failed runs. E13
   found that what signal claims carry comes from whether a report exists at all.
8. Leakage check: shuffle `resolved` within each task and recompute every grader's winners. G-judge, G-receipt and
   G-claim must be unchanged.

## Decision rules
- **H1 holds and is material:** the pitch may say that a frontier AI judge picked the worse agent more often than a
  hidden-test bake-off of the same size, with the two rates.
- **H1 holds but is under 5 points:** report the excess as small. No pitch claim beyond the numbers.
- **H1 fails:** report that an AI judge ranked these systems about as well as hidden tests. No pitch may claim that AI
  judges cannot rank agents. The case for outcome-graded trials then rests on production, where hidden tests do not
  exist, and on independence.
- **H2 fails:** report that the judge ranked no better than receipts.

## What could break the design
- **One bake-off run per system and task.** G-hidden's error includes run-to-run noise against the held-out truth.
  Every grader shares the same runs, so the comparisons are paired.
- **Truth precision.** The effort-sweep systems have one held-out run per task, so their truth rests on 110 runs.
- **One reviewer.** The reviewer is one frontier model family, and several systems are built on it (item 5).
- **Benchmark tasks.** These have hidden tests. Buyers' own tasks usually do not.
- **Prior knowledge.** D5, D8 and E13 were seen before this design. D9's data (the reviews) do not exist yet.

## Outputs
- `make_judge_cases.py` writes `data/cache/D/judge9/pr/case_NNNN.md` and `data/cache/D/judge9/batches.json`. The answer
  key goes to `$JUDGE9_KEY`, outside the repository.
- Reviews go to `data/cache/D/judge9/out/`. After all reviews are written, `judge_ranking.py` copies every
  `p_resolved`, keyed by trajectory id, into its results, so the analysis can be re-run without the cache.
- `judge_ranking.py` writes `results/judge_ranking.json`.
