# E7 pre-registration: are autonomy limits local to code areas?

*Written and committed before any association between code areas and outcomes was computed. The only file-level
statistics looked at beforehand describe PR shape: 99.6% of Study E's closed PRs have file lists; a PR touches a
median of 4 files and 2 top-level directories; 39% touch a single top-level directory.*

## Why
Audits of E3–E5 found that the outcome record mostly separates organisations and repositories from one another.
Ranked within one owner, record routing falls from 2.2x to about 1.2x, and within one repository the deployment record
ranks failures at AUC 0.506. A customer can act only on signal *inside* its own codebase. The repository's own record is
constant within the repository, so it cannot rank there. E7 asks whether the record of the **code areas** a PR touches
can.

## Data
- AIDev closed PRs (332,406), as in E3–E6. File lists come from AIDev v5 `pr_commit_details`: the union of `filename`
  over a PR's commits, read column-only into `data/raw/aidev/pr_files.parquet`.
- Test period: PRs opened on or after 2025-10-01.
- Leakage rule, as in E3–E6: a record at the time PR p opens counts only PRs that **closed before p opened**.

## Outcome
- **Primary: the cleaned failure label** (`clean_label.py`, written before E7 runs, with this definition fixed now):
  - A failure report counts only if it comes from a human account that is **not the PR's own user account** and
    the comment **does not address the agent**, i.e. it does not mention a coding-agent handle (@copilot, @claude,
    @codex, @chatgpt-codex-connector, @cursor, @devin / @devin-ai-integration, @jules / @google-labs-jules, @gemini,
    @openhands). Bots are excluded as before.
  - "Has feedback" uses the same exclusions.
  - The failure regex is unchanged (`extract.py` FAILREPORT).
- Secondary: the original label `fail`.

## Areas and scores
- **Area (primary):** the top-level directory of each changed file (first path component); files at the repository
  root form the area `<root>`. Secondary: the depth-2 directory.
- **Area record:** for each area a of PR p, in the same repository, count the prior PRs that touched a and drew
  cleaned feedback, n_fb(a), and the number of those with a cleaned failure, n_fail(a).
- **Smoothed area rate:** r(a) = (n_fail(a) + 2 · r_repo) / (n_fb(a) + 2). Here r_repo is the repository's
  cleaned-label rate, itself smoothed to the global rate with A = 2. Areas with no history therefore inherit the
  repository rate.
- **PR area score:** the maximum of r(a) over the areas the PR touches.
- **Size covariates:** log(1 + lines changed) and log(1 + files changed).

## Hypotheses
**H1 (primary).** Within a repository, the area score ranks cleaned failures.
- Sample: test-period PRs that touch exactly one top-level area and drew cleaned feedback.
- Statistic: within-repository AUC over pairs of such PRs in the same repository with one failure and one
  non-failure. Pairs are capped at 200 per repository (random subsample, seed 0) so that a few large repositories
  cannot dominate.
- Test: repository-cluster bootstrap, B = 2000.
- **H1 holds if the 95% CI lower bound is above 0.5.**
- Also reported: the equal-repository-weight AUC.

**H2.** The area score adds to PR size.
- Sample: all test-period PRs with cleaned feedback.
- Model: conditional (repository fixed-effects) logistic regression of the cleaned failure on the standardized area
  score, log(1 + lines changed) and log(1 + files changed).
- **H2 holds if the repository-cluster bootstrap 95% CI of the area coefficient excludes 0, with a positive point
  estimate.**

**H3.** A lane ranked by area record beats a lane ranked by repository record.
- Eligible pool: test-period PRs whose repository has at least 5 prior PRs with cleaned feedback.
- Lanes: each covers 20% of all test-period PRs, filled from the lowest-risk end of the eligible pool. One is ranked
  by the area score; the other by the repository's smoothed cleaned-label rate.
- Statistic: the difference in cleaned failure rate among lane PRs with cleaned feedback (area lane minus repository
  lane).
- Test: paired repository-cluster bootstrap, lanes held fixed.
- **H3 holds if the 95% CI is entirely below 0.**

## Decision rule
- "Code areas carry within-repository signal" requires H1 and H2.
- "Area records make a better lane" requires H3.
- Everything else is exploratory and labelled as such: depth-2 areas, file-level records, the original label,
  within-owner lanes, multi-area PRs, and combinations with the deployment record.

## Deviations
Any change to this plan after outcomes are computed will be listed here with its reason, and the pre-registered
version reported alongside.

## Amendment 1 (2026-12-09, about 22:35 UTC, before any E7 result existed: `results/code_areas.json` had not been written)
**What changed.** A blind check of the failure label finished after this pre-registration was written
(`label_blind_check.py`; 270 failure-flagged comments, 90 per class). For each class, the share that is AI- or
automation-written, and the share that reports a genuine problem with the PR:

| Class | AI- or automation-written | Reports a genuine problem with the PR |
|---|---|---|
| Posted by the PR's own account | 73% | 17% |
| Addressed to an agent | 6% | 86% |
| Third (neither) | 33% | 52% |

The `other` label drops the PR's own account but keeps comments addressed to an agent. It is the most precise
(about 67% genuine, against about 52% for `third` and 50% for `any`).

**How the analysis changes.**
- E7 still reports the registered primary label, `third`, first, and evaluates H1–H3 on it.
- `other` is added as a co-primary label, chosen on label validity alone.
- The conclusion is stated for each label. If the two disagree, both are reported and neither is preferred after the
  fact.
