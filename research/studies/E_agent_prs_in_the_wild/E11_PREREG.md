# E11 pre-registration: which signals buy certified autonomy inside one organisation?

Written on 2026-12-10, before any E11 code exists and before any E10 result has been read. E10 (`E10_PREREG.md`) is
being built and checked in parallel. E11 extends E10's primary design, R-ALL, and does not depend on its outcome.

## Why
E10 certifies a lane that is a uniformly random share of an organisation's eligible PRs. Its failure rate then equals
that of the eligible PRs that were still reviewed, so the reviewed majority bounds it. The lane's size is
s = B / ((1 − pi) × U × e). For an organisation whose PRs fail at 5–8%, that is roughly 3–5% of its PRs.

Coverage can grow only by finding groups of PRs with lower failure rates. Randomizing inside each group keeps the
certification valid: each group's lane is bounded by that group's own reviewed PRs. So a signal can be used without
trusting it. A wrong signal only makes its groups less useful. It cannot break the bound, because the bound is computed
on each group's observed outcomes.

Prior information (disclosed, not tested here):
- E5 and E8: deployment records pick low-failure repositories and organisations, but rank PRs inside a repository at
  about chance.
- E9 (builder's output, not yet independently checked): PRs on which every AI reviewer was silent within 24 hours fail
  about 1.2pp less often than the population, also inside repositories.
- E7's registered H2 model: within a repository, log lines changed and log files changed predict failure reports
  (odds ratio about 1.13–1.18 per unit of log lines). E7 counted every commit, including fix-up commits made after
  feedback, so E11 recomputes size before any feedback.

## Question
For each organisation, how much certified coverage at budget B do signals available before human review buy, when used
as strata for randomized lanes? Which signal buys the most?

## Data, units, budget, draws
As in E10 unless stated.
- `e4_features.parquet` and `clean_labels.parquet`, closed PRs. Label `fail` is primary; `fail_other` is secondary.
- Owner, B = 2.5 escapes per 1,000 of the organisation's PRs (primary), pi = 10%, and audit and lane uniforms as in E10:
  audits from `default_rng(s)`, lane assignment from `default_rng(1000 + s)`, one uniform per PR over the full sorted
  stream, seeds 1–50, seed 1 primary.
- Both periods: dev (start 2025-08-01, evaluated Aug 1 – Dec 31 2025) and test (start 2026-01-01, evaluated Jan 1 –
  Mar 31 2026). Both were used in earlier studies, so all of E11 is exploratory.
- Focal organisations as in E10 (≥ 500 PRs per quarter-equivalent in the period).

## Signals (each defines strata; all use only information available before any human feedback on the PR)
- **Human feedback time.** The PR's first review, review comment or issue comment by an account with
  `user_type == "User"` that does not match `extract.BOT_USER` and is not the PR's own account. PRs with no such event
  use their close time.
- **Pre-feedback diff.** Files and line counts (additions + deletions) from commits whose `committed` event in
  `pr_timeline.parquet` is earlier than the human feedback time. File rows come from `pr_files.parquet`, matched on
  sha. Each file is counted once, with the line counts of its last pre-feedback commit. Merge commits are excluded, as
  in E7. A PR with no pre-feedback commit row forms its own group in S1 and S2.

| Signal | Strata | Cut points |
|---|---|---|
| S0 | none (one stratum) | equals E10's R-ALL |
| S1 size | pre-feedback lines ≤ 20; 21–200; > 200; no commit row | fixed here, not tuned |
| S2 file kind | docs only; tests only; config or dependency files only; other; no commit row | patterns below |
| S3 AI-reviewer silence | AI-silent; AI-flagged; not AI-reviewed | E9's definitions and reviewer list, 24-hour window |
| S4 deployment record | the deployment's f_fb record (E6b) in the organisation's own terciles | terciles of the organisation's PRs opened in the 56 days before each checkpoint |
| S5 agent product | the six products | — |
| S6 size × AI silence | S1 × S3 | — |

File-kind patterns (case-insensitive, on the path):
- docs: `*.md`, `*.rst`, `*.txt`, `*.adoc`, or any path under `docs/` or `doc/`;
- tests: any path with a directory named `test`, `tests`, `__tests__` or `spec`, or a file name matching
  `test_*`, `*_test.*`, `*.test.*` or `*.spec.*`;
- config or dependency: `*.json`, `*.yaml`, `*.yml`, `*.toml`, `*.ini`, `*.cfg`, `*.lock`, `requirements*.txt`,
  `package.json`, `go.mod`, `go.sum`, `Cargo.toml`, `Dockerfile`, or any path under `.github/`.

"Only" means every pre-feedback file matches. A PR matching more than one kind goes to the first in the order docs,
tests, config.

## Design (per organisation, per signal)
- **Probation, checkpoints and window as R-ALL.** A deployment's first 20 PRs are always reviewed. There are 14-day
  checkpoints. The window at t holds the organisation's eligible, non-lane PRs opened in [t − 70d, t − 14d) and closed
  before t.
- **Per stratum k:**
  - U_k is the exact Clopper–Pearson one-sided 95% upper bound on the window's failure rate in stratum k, inflated by
    the organisation's "all" drift guard as in R-ALL.
  - e_k is the stratum's share of the organisation's PRs opened in the window.
  - A stratum with fewer than 50 window PRs gets no lane.
- **Allocation.** Strata are ordered by U_k, lowest first. The organisation's budget b = B / 1000 is spent greedily:
  - s_k = min(0.5, b_left / ((1 − pi) × U_k × e_k));
  - b_left decreases by s_k × (1 − pi) × U_k × e_k.

  Each eligible PR opened in [t, t + 14d) enters the lane with probability s_k of its stratum. Lane PRs are audited with
  probability pi.
- The cap of 0.5 keeps at least half of every stratum reviewed, as its control group.
- **Integrity check.** S0 must reproduce R-ALL. If E10's `randomized_lanes.py` exists, S0 must match its R-ALL
  per-organisation output exactly, on the same seeds. Otherwise E11 implements R-ALL from `E10_PREREG.md`, and the match
  is checked when E10's output exists.

## Measures
As in E10, per organisation and signal:
- coverage;
- review skipped;
- escapes per 1,000;
- realized compliance;
- significantly over B (one-sided Poisson test, p < 0.05).

Aggregates over focal organisations: pooled and median coverage; pooled escapes; the share significantly over B. Each is
reported for seed 1 and as the median and 5th–95th percentiles over 50 draws.

Also reported:
- **The budget dial:** S0 and the best signal at B = 5, 10 and 25 per 1,000.
- **Stratum anatomy:** each stratum's share of PRs and window failure rate, pooled over focal organisations.
- **Value of each AI reviewer's silence (descriptive, exploratory):** for organisations where a listed reviewer
  reviewed at least 20% of PRs, the coverage gain of S3 over S0 by reviewer.
- The label `fail_other` for S0, the best single signal and S6.

## Hypotheses (exploratory; each evaluated on dev and on test, median over 50 draws)
- **H1 (signals buy coverage).** The best of S1–S5 raises pooled focal coverage by at least 25% relative to S0, in both
  periods. The best signal is the one with the highest pooled focal coverage on dev; that same signal is then evaluated
  on test.
- **H2 (certification survives stratification).** For each of S1–S6, at most 10% of focal organisations are
  significantly over B, and pooled focal escapes are at or under B.
- **H3 (signals combine).** S6 raises pooled focal coverage by at least 10% relative to the better of S1 and S3.
- **H4 (AI silence is worth something inside an organisation).** S3 raises pooled coverage over S0 in the focal
  organisations where listed reviewers reviewed at least 30% of PRs.

Pre-declared reading:
- **H1 and H2 hold:** certified autonomy grows with the quality of the signals, and any signal can be used without
  trusting it. The product's value lies in finding and certifying low-risk strata. The size of an AI reviewer's
  contribution becomes a measurable, independent rating of that reviewer.
- **H1 fails:** the available signals are too weak. Certified coverage inside one organisation stays near E10's
  random-lane level.
- **H2 fails:** smaller strata make the drift guard and the window too noisy. Report which strata and organisations.

## Integrity
- `signal_lanes.py` writes `results/signal_lanes.json`. It must not modify E6b's, E8's or E10's modules.
- The protocol log, implementation choices and `changes_after_test` are recorded.
- An independent check, `audits/E11_verify.md`, re-implements the pre-feedback diff and S0, S1 and S3 for a subset of
  organisations, and lists what may and may not be claimed.

## Amendment 1 (2026-12-10 00:10 UTC, before any E11 result exists)
E9's independent check (`audits/E9_verify.md`) found the following:
- In 42% of AI-reviewed PRs, a human commented before any AI review.
- 57% of flagged PRs were flagged only after a human spoke.
- Among PRs an AI reviewed before any human spoke, the silent-versus-population gap falls from −1.25pp to −0.49pp.

E11's rule that every signal uses only information available before human feedback therefore binds S3 as follows:
- **S3 counts only AI reviewer activity before the PR's human feedback time, and within 24 hours of opening.** A PR whose
  only AI reviews come after human feedback is "not AI-reviewed" for S3.
- **Sensitivity, reported next to S3 and S6:** S3 with reply-only review rows (an empty body, state COMMENTED, and only
  replies as inline comments) not counted as reviews. E9's check found these are mostly bot answers in human threads.
- **Commit times.** `committed` timeline events may lack timestamps. A commit counts as pre-feedback if it precedes the
  first human feedback event in the timeline's event order. The builder must check that this order is chronological
  wherever both events carry timestamps, and log the share.

Nothing else changes.
