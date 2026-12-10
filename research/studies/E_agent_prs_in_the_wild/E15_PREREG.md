# E15 pre-registration: do comment-based failure labels track post-merge reverts and fix-forwards?

Red-team experiment X3, using only follow-ups that agents authored.

Written on 2026-12-10, before any E15 code or result exists. It adopts X3 from the red team's summary
(`research/thesis/redteam/REDTEAM_SUMMARY.md`, section 3) and makes it exact. No association between a post-merge
outcome and a failure label has been computed. Feasibility code only counted candidate follow-up events and checked
coverage. It never loaded `clean_labels.parquet`, `fail_items.parquet`, `e4_features.parquet`'s `fail`, or the
annotations. What it saw is listed in "Seen before writing".

## Why
- E10's budget is in comment units: a failure is a non-author comment that reports one.
- Against 400 blind-annotated PRs, that label has precision 0.59 and recall 0.31 (E14 X2).
- 66 of the 150 annotated defects were failing tests or CI, which CI may still catch.
- The red team asks whether comment escapes track what a buyer pays for: reverts and fix-forwards within 30 days.
  - Under 30% overlap, or E10 coverage moving by more than 30% when the label changes: switch the unit to post-merge
    outcomes.
  - 50% or more overlap: keep comments as a proxy.
- The red team also asks for E10 without CI-only reports, and for outcome base rates for an intention-to-treat (ITT)
  power calculation.

## The central limit: only agent follow-ups are visible
- AIDev holds agent-authored PRs only. This session has no GitHub API access to other repositories.
- A revert or fix is visible only if a later AIDev PR made it. Human reverts, human fixes and direct pushes are
  invisible.
- One rough gauge: in the 30 days after merge, 46,153 commits mentioned a population PR (timeline `referenced`
  events). Only 12.5% of them are commits of a later AIDev PR. The rest are human commits, cherry-picks and release
  merges, which cannot be told apart.
- So every outcome label here is a visible subset: O_vis = O_true ∩ V. Rates are lower bounds. The design reads only
  quantities that survive this, or bounds them.

## Seen before writing (feasibility counts, crude rules)
These came from scratch code whose rules differ in small ways from the ones below. None used a failure label.
- **Coverage.** AIDev PRs were opened from 2024-12-24 to 2026-03-31 23:58:42 UTC; merges run to 2026-04-07; timeline
  events run to 2026-08-31. A follow-up must be an AIDev PR, so **follow-up coverage ends at 2026-04-01 00:00 UTC**.
- 246,777 PRs were merged. 179,061 were merged by 2026-03-02 00:00 UTC, so they have a full 30-day follow-up window.
- The `merged` timeline event carries a merge commit sha for 245,758 merged PRs. Only 0.5% of those shas are among the
  PR's own commits, so most merges are squash or merge commits.
- `pr_commits` and `pr_files` cover 99.7% of merged PRs.
- 31.4% of all AIDev PR titles contain a fix keyword.
- References in later AIDev PRs' titles, bodies and commit messages: 32,675 rows point to 10,907 population PRs within
  30 days of merge. 10,695 of these rows come from PRs that share commits with the PR they cite (stacked or carrier
  PRs).
- **Candidate counts** (per 1,000 population PRs):

  | Component | PRs | Per 1,000 |
  |---|---|---|
  | R, all | 279 | 1.6 |
  | R by title | 16 | |
  | R by sha | 123 | |
  | R by #number and revert keyword | 217 | |
  | F-ref | 1,642 | 9.2 |
  | R ∪ F-ref | 1,872 | 10.5 |
  | F-file, literal rule, any operator | 97,874 | 547 |
  | F-file, literal rule, other operator | 38,591 | 216 |
  | F-file, last-toucher rule, other operator | 16,025 | 89.5 |
  | R ∪ F-ref ∪ F-file (last-toucher) | 17,513 | 97.8 |

- The operator could be identified for 95.8% of population PRs. For the two smallest products, which open PRs under a
  shared bot account, it was 17–25%.
- **E10 focal subsets:**
  - test, 32 organisations: 40,482 closed PRs and 28,748 merged. Only 16,419 merged PRs (57%) have a full follow-up
    window. 23,884 closed PRs were opened from Jan 1 to Feb 28.
  - dev, 4 organisations: 13,881 closed PRs and 10,473 merged; 10,460 have a full window.

The literal F-file rule flags 22–55% of merged PRs. That cannot be a failure rate: about 10% of PRs with feedback
draw a failure report. These counts caused the last-toucher rule and the placebo below. They were seen before the
rules were fixed.

## Population
- **P:** AIDev PRs with `merged_at` ≤ 2026-03-02 00:00 UTC, so that merge + 30 days ≤ the coverage end. About 179k
  PRs.
- **Censored PRs:** PRs merged later keep labels computed over the window they have (to 2026-04-01). They carry
  `o_censored = True` and the observable days. They enter only the E10 runs that state so.
- **E10 focal subsets** (organisation = owner, E10's lists, not recomputed):
  - **test-JF (primary for E10):** E10's 32 test-focal organisations. Evaluation covers PRs opened from 2026-01-01
    up to, not including, 2026-03-01.
    - Checkpoints are E10's: Jan 1, Jan 15, Jan 29, Feb 12 and Feb 26.
    - Window PRs at these checkpoints were merged by Feb 26, so their outcome windows are complete.
    - Evaluation PRs merged after Mar 2 are censored. Their number is reported.
  - **test:** E10's full test quarter (Jan 1 to Mar 31). Outcome labels are censored for about 43% of merged PRs.
    Secondary.
  - **dev:** E10's 4 dev-focal organisations, Aug 1 to Dec 31 2025, with complete follow-up. Secondary.

## Definitions shared by all outcome labels
- **Follow-up PR g of focal PR f:** an AIDev PR with g ≠ f and `created_at`(g) in (`merged_at`(f), `merged_at`(f) + 30
  days].
  - Follow-up time is g's opening time. g need not be merged. `O_merged` repeats every label with g merged.
- **Carrier exclusion:** g is excluded for f if g's commits include any of f's commits or f's merge sha. These are
  stacked, sync, release or backport branches that contain f.
- **f's shas:** f's `pr_commits` shas, plus the `commit_id` of f's `merged` timeline event. That is the squash commit
  for squash merges and the merge commit for merge commits. Sha matching accepts a prefix of 7 or more hex
  characters.
- **Texts of g:** its title, its body, and each commit message in `pr_commits`.
  - Text inside ``` fences is removed.
  - Texts are split into lines; a title is one line.
  - Lines containing `cherry picked from commit`, `cherry-pick` or `backport` are dropped.
- **Reference to f in a line:** one of these, resolving to f's repository and number:
  - `#N` not preceded by a word character, `/` or `&`, in g's repository;
  - `owner/repo#N`;
  - `https://github.com/owner/repo/pull/N` or `.../issues/N`.

  Numbers are unique per repository across issues and PRs. A reference to f's number therefore means f.
- **Title quoting:** before keyword matching, every occurrence of f's normalized title is deleted from the line. This
  stops "Fix X (#N)", a squash subject or a changelog line, from counting as a fix of f. Normalization: lowercase,
  quotes removed, a trailing `(#N)` removed, whitespace collapsed; titles of 8 characters or fewer are not deleted.
- **Keywords** (case-insensitive):
  - REVERT_KW = `\brevert(s|ed|ing)?\b|\broll(s|ed|ing)?[ -]?back\b|\bback(s|ed|ing)? out\b`
  - FIX_KW = `\b(fix(es|ed|ing)?|hot-?fix(es)?|bug-?fix(es)?|repair(s|ed|ing)?|regressions?|broke|broken|breaks|breakage)\b`
- **Operator of a PR:**
  - the PR's `user` if that is not a bot account (`\[bot\]$`, `^copilot$`, `-bot$`, `^github-actions`, as in
    `extract.BOT_USER`);
  - for the product whose PRs are all opened by the `Copilot` account: the first non-bot actor of a
    `copilot_work_started` event;
  - otherwise the first non-bot actor of a `review_requested` or `assigned` event;
  - otherwise unknown. Unknown operators never count as equal.
- **Generic files** never count as shared:
  - lockfiles (`package-lock.json`, `yarn.lock`, `pnpm-lock.yaml`, `bun.lock`, `bun.lockb`, `Cargo.lock`,
    `poetry.lock`, `uv.lock`, `Gemfile.lock`, `composer.lock`, `go.sum`, `Pipfile.lock`, `mix.lock`, `flake.lock`,
    `packages.lock.json`);
  - basenames starting `CHANGELOG`, `CHANGES`, `HISTORY`, `NEWS`, `RELEASE_NOTES` or `README`;
  - files ending `.md`, `.mdx`, `.rst`, `.txt` or `.adoc`.

## Outcome labels (per PR in P)
**R, revert.** A follow-up g in f's repository, not a carrier, meets any of these:
- **R-title:** g's title matches `^\s*(\[[^\]]*\]\s*)?revert(ed|s)?\b[:\s]*` followed by text equal to f's normalized
  title. A title starting `Revert "Revert` is a reapply and is excluded.
- **R-sha:** a line of g's body or commit messages contains `This reverts commit <sha>` and the sha matches one of f's
  shas.
- **R-ref:** a line of g's texts holds a reference to f and REVERT_KW, after the title is deleted. This includes
  GitHub's "Reverts owner/repo#N" body.

**Squash merges.**
- A squash or merge revert cites the merge commit, which R-sha matches through the `merged` event's sha.
- Rebase merges rewrite every sha. Only the last one is recorded, so their reverts are found mainly by R-title and
  R-ref. The share of rebase merges is reported: the merge sha equals the PR's last commit sha in `pr_commits`.
- A follow-up's own `This reverts commit` lines that cite its own or another PR's commits do not match f. This covers
  squash commits that merely quote a revert.

**F-ref, referenced fix-forward.** A follow-up g in any repository, not a carrier, that is not R for f, has a line
that holds a reference to f and FIX_KW after the title is deleted.

**F-file, file fix-forward (primary form).** A follow-up g that meets all of these:
- g is in f's repository and is not a carrier;
- g's title matches FIX_KW and does not start with a revert;
- g and f share at least one non-generic file in `pr_files`;
- for one such shared file, f is the latest merged AIDev PR touching that file before g was opened (last-toucher
  attribution, like `git blame`);
- g's operator differs from f's.

Why these two rules are added to the rule in the task:
- **Same operator excluded.** An operator who opens another "fix"-titled PR on the same files within weeks is mostly
  continuing stacked or iterative work. Feasibility showed this sequence dominates the single-operator repositories
  that hold the most PRs. F-ref and R keep same-operator follow-ups, because an explicit "revert #N" or "fixes the bug
  from #N" states the defect whoever writes it.
- **Last-toucher attribution.** Without it, any fix in a busy file within 30 days counts. That flags 22% of merged PRs
  even with other operators.

Variants (reported, not used for decisions):
- **F-file-broad:** the literal rule, without last-toucher attribution, other operator.
- **F-file-any:** last-toucher, same operator allowed.
- **F-file-pre (placebo):** the broad rule run backwards. g is opened in [`created_at`(f) − 30 days,
  `created_at`(f)), before f existed, so g cannot fix f. Its rate measures how often a fix PR touches the same files
  by chance.

**Unions.**
- O_core = R ∪ F-ref (explicit links).
- O = R ∪ F-ref ∪ F-file.
- **O\*** is the outcome label used for decisions. It is O if F-file passes the audit below, otherwise O_core.

**Timing fields.** Each label stores its first event time and the follow-up PR ids, so that a time-aware variant can
be built.

## Blind audit of the outcome labels (before any label comparison)
- **Sample, drawn with a fixed seed (15) after the labels are built:**
  - 100 R events, or all of them if fewer;
  - 100 F-ref events;
  - 100 F-file events;
  - 50 F-file-pre placebo pairs.
  The pairs are shuffled together.
- **Annotator.** The project's blind annotator, as used for E14's 400-PR sample.
  - It sees, for f: title, body (first 3,000 characters), file list and merge date. For g: title, body, commit
    messages, file list and opening date.
  - It never sees comments or reviews on f, or any failure label.
  - It answers: does g revert f, or repair a defect that f introduced? (yes / no / unclear.) Is g the same work
    continued (stacked)? Is the defect a failing test, CI or build only?
- **Measures:**
  - precision of each component, with unclear counted as no, and Wilson 95% intervals;
  - the annotator's "yes" rate on placebo pairs, which estimates its false-positive rate.
- **Rules:**
  - F-file enters O\* only if its audited precision is at least 0.50.
  - If the precision of O_core, weighted by component counts, is below 0.70, outcome labels are not measurable at $0
    in AIDev. The decision rules are then not applied, X3 goes to pilots, and only descriptive numbers are reported.
  - A placebo "yes" rate above 0.20 is reported as an annotator warning beside every precision.
- The audit is frozen, with an md5 for each file, before the script loads any comment label.

## Comment labels compared
On P, from `clean_labels.parquet` and `fail_items.parquet`:
- `fail` (E10's primary label; equals `fail_any`);
- `fail_other` (the PR's own account excluded) and `fail_third` (items addressed to an agent also excluded);
- **`fail_noCI` and `fail_other_noCI`:** the same labels with CI-only reports removed;
- **`fail_premerge`:** `fail` counting only items created before `merged_at`. Post-merge comments such as "this broke
  X, reverted in #M" can fire both a comment label and O from the same event. This variant shows how much overlap
  that drives.

**How CI-only reports are identified.** `extract.FAILREPORT` is split into its alternatives:
- **CI alternatives:**
  - `(tests?|ci|build|checks?|pipeline|lint(er)?|compil\w*|type ?check\w*|workflow) … (fail\w*|broken|red|errors?|erroring)`;
  - `(tests?|build) (are|is) (red|failing|broken)`;
  - `please (fix|run) (the )?(tests?|ci|build|lint)`;
  - the negation alternative with the verbs `compile|build|pass`.
- **Non-CI alternatives:**
  - the negation alternative with `work|run|fix|solve|address`;
  - `not working`, `no longer works`, `still (broken|happen…|occur…|see…|get…|throw…|crash…)`;
  - `(this|it|that) (breaks|broke)`, `breaks? (the|existing|other)`, `regression`, `crash…`.
- `still fail…` is neutral.
- An item is **CI-only** if it matches FAILREPORT and a CI alternative, and no non-CI alternative.
- A PR's failure under a label variant is CI-only if every failure-flagged item in that variant's author set is
  CI-only. Then `fail_noCI` = `fail` and not CI-only.
- **Check against the 400 blind annotations:**
  - among annotated PRs with `fail` and an annotated defect, report agreement between "CI-only" and the annotated
    defect type `tests_ci_failing`, weighted to the population as in E14;
  - also report the weighted share of `fail` PRs that are CI-only.

## Measures
All intervals are 95%. "Cluster bootstrap" means 1,000 resamples of repositories with seed 15, percentile intervals.
Products are reported anonymized (product_1 to product_6, by PR count), as in E6b.

1. **Incidence per 1,000 merged PRs**
   - For each of R (and its three rules), F-ref, F-file, F-file-broad, F-file-any, F-file-pre, O_core, O and O\*.
   - For P overall, by product, by month of merge, for the E10 focal subsets, and with the five largest
     repositories excluded.
   - Wilson and cluster-bootstrap intervals.
   - The same with g merged (`O_merged`).
2. **Overlap, both directions,** on P, for each comment label L and for O\*, O_core, O, R, F-ref and F-file:
   - **ρ = P(L | O):** the share of outcome events that the comment label flagged;
   - **ρ_fb = P(L | O, feedback):** the same among PRs with feedback of L's author set, where a comment was possible;
   - **κ = P(O | L):** the share of comment failures with a visible outcome;
   - cluster-bootstrap intervals for all three.
3. **Association**
   - Crude odds ratio with a cluster-bootstrap interval.
   - Mantel–Haenszel odds ratio and risk ratio stratified by organisation, with Robins–Breslow–Greenland intervals.
   - The same for F-file-pre in place of F-file. The ratio OR(L, F-file) / OR(L, F-file-pre) gets a
     cluster-bootstrap interval.
4. **Visibility strata**
   - Each repository gets a visibility index v_r: the share of its population PRs' post-merge `referenced` commits
     (30 days) that are commits of a later AIDev PR. The pooled value is about 0.125.
   - ρ and the MH risk ratio are reported by tercile of v_r, among repositories with at least 10 such commits, plus
     one group for the rest.
5. **Overlap with E10's lane escapes**
   - Per draw (R-ALL, `fail`, B 2.5, test-JF and test), among unaudited lane PRs in P:
     - the share of `fail` escapes with O\*;
     - the share of O\* lane PRs that are `fail` escapes.
   - Median and 5th–95th percentiles over 50 draws.

## Which direction is less biased, and why
- Write the visible label as O_vis = O × V, where V = 1 if the follow-up was made by an agent and is in AIDev.
- If V is independent of the comment label L given the true outcome O, then:
  - **P(L | O_vis) = P(L | O)**. Invisibility thins the outcome events but does not change what share of them
    comments flagged.
  - **P(O_vis | L) = v × P(O | L).** This is scaled down by the visibility v, which may be about 0.1–0.5. It is a
    lower bound and cannot be compared with 30% or 50%.
  - The risk ratio P(O_vis | L) / P(O_vis | not L) equals the true risk ratio. The odds ratio is close to it while O
    is rare.
- So ρ = P(L | O\*) is the direction the red team's overlap rule is applied to. κ is reported as a lower bound, with
  the scaled range κ / v for v ∈ {1, 0.5, 0.25, 0.125}, capped at 1.
- **The assumption can fail in two ways:**
  - **Upward bias:** a comment reporting a failure may lead the operator to ask an agent for the fix, so V is higher
    when L.
  - **Downward bias:** repositories with active human reviewers both comment more and fix by hand, so V is lower when
    L.
- The visibility strata in measure 4 probe this. If ρ is stable across terciles of v_r, the assumption is credible. If
  it trends, the top tercile is the best estimate and the trend is reported.

## E10 under the outcome label
- **Rule unchanged.** E10's R-ALL is re-run with `randomized_lanes.r_sim`, imported unchanged: probation, 14-day
  checkpoints, the [t − 70d, t − 14d) window, the Clopper–Pearson bound times the E6b drift guard, n ≥ 50, the 0.5 cap,
  pi = 10%, B = 2.5, and 50 draws with E10's seeds.
- **Stream.** The stream is E10's 332,406 closed PRs (`autonomy_controller.prepare`).
- **Each run swaps only the label dict:**
  - `fail` = the unit's label;
  - `f7` = label and (closed − created ≤ 7 days), E10's formula;
  - unmerged PRs have no post-merge outcome and get 0.
- **Sizing units:** `fail` (reproduction), `fail_noCI`, `fail_other`, `fail_other_noCI`, O_core, O and O\*.
- **Periods:**
  - test-JF is primary;
  - full test is secondary, with censored outcome labels marked;
  - dev is secondary.
- **Reproduction.** The `fail` run on the full test and dev periods must reproduce E10's R-ALL aggregates exactly
  (asserted).
- **Reported per unit and period** (median and 5th–95th percentiles over draws, focal set):
  - pooled and median coverage;
  - the number of organisations with a lane;
  - escapes per 1,000 PRs counted in every unit. This is a matrix: rows give the unit that sized the lane, columns
    the unit that counts escapes.
  - The coverage change Δ = (coverage_unit − coverage_fail) / coverage_fail.
- **Break-even visibility v\*.** Take the pooled focal window failure rate under O\* over the same rate under
  `fail`, averaged over checkpoints. The true outcome rate equals the comment rate if the visibility is v\*.
- **What this replay measures.** The replayed PRs were reviewed. So O-unit lane "escapes" here are defects that got
  past real review: a lower bound on what an unreviewed lane would let through. PRs that reviewers rejected have no
  outcome. Only a randomized pilot measures the lane's own outcome rate (see the power note).
- **Exploratory, time-aware variant.** A PR in the window counts as an O\* failure only if its first outcome event
  came before checkpoint t, which is what a live system would know.
  - It runs on a local copy of `r_sim` with that one change.
  - The copy must reproduce `r_sim` exactly when all event times are set before the start.
  - It does not enter any decision.

## Hypotheses (exploratory; primary label `fail`, primary outcome O\*, population P, E10 parts on test-JF)
- **H1 (association).** Comment failures are more likely to have a visible post-merge outcome: the MH risk ratio's
  lower bound is above 1.
- **H2 (proxy, the red team's rule).** ρ = P(`fail` | O\*) ≥ 0.50.
- **H3 (CI unit).** R-ALL's median pooled focal coverage under `fail_noCI` is within ±30% of that under `fail`.
- **H4 (outcome unit).** The same under O\*.
- **H5 (F-file specificity).** The lower bound of OR(`fail`, F-file) / OR(`fail`, F-file-pre) is above 1.

We expect H2 to fail in part for a mechanical reason: about half of merged PRs draw no human feedback, so ρ cannot
exceed P(feedback | O\*). That is reported, and it does not rescue the proxy. Lane PRs skip review and draw no
comments, so a budget in comment units has no direct observation on the lane.

## Decision rules (the red team's, adapted to the visibility limit)
These rules apply only if the audit passes (O_core precision ≥ 0.70).

**A. Overlap.** The overlap rule uses ρ only, the less-biased direction. κ never enters a decision.
- ρ < 0.30: switch the product's unit to post-merge outcomes.
- ρ ≥ 0.50 and H1 holds: comments pass as a proxy on this test.
- Between 0.30 and 0.50: partial proxy. Budgets are stated in both units, and pilots measure outcomes.
- ρ and ρ_fb are always reported side by side. If ρ < 0.30 but ρ_fb ≥ 0.50, the reading is: "comments track
  outcomes where humans comment, but most outcome events draw no comment". The unit still switches.

**B. Coverage.**
- **fail → fail_noCI:** a change of more than 30% either way means the budget depends on CI-catchable reports. That
  triggers the switch, by the red team's rule. This comparison involves no visibility problem.
- **fail → O\*, falling by more than 30%:** this triggers the switch. Invisibility can only raise O-unit coverage, so
  a fall is robust.
- **fail → O\*, rising by more than 30%:**
  - it triggers the switch only if v\* < 0.125, the pooled reference visibility. Then even if only one outcome in
    eight is visible, the true outcome rate is below the comment rate, and the comment unit is miscalibrated;
  - otherwise the rise is reported as undetermined: it may come from invisibility.

**C. Final reading.**
- **Switch** if A or B says switch.
- **Keep comments as a proxy** only if A says proxy and neither part of B triggers.
- **Otherwise partial.**

**What kills "comment labels as a proxy":** either of these.
- ρ < 0.30 in the less-biased direction.
- The MH risk ratio's lower bound ≤ 1 against O_core, the explicit-link outcomes with the highest expected precision.
  Comments would then carry no detectable information about visible post-merge outcomes at all.

## Power note
- **Overlap.** About 1,900 O_core events are expected. A proportion near 0.3 then has a half-width of about 0.02, or
  about 0.03 with a design effect of 2 from repository clustering. That is enough to tell 0.30 from 0.50. O\*, if
  F-file enters, has about 17,000 events.
- **E10 replay.** Escapes in outcome units will be few: about 6% coverage × 24,000 test-JF PRs × about 1% O_core,
  about 15 per draw. Per-organisation significance tests in outcome units will have little power. Pooled numbers are
  the result.
- **ITT pilot base rates.** The script reports O_core, O and O\* incidence among merged PRs of the 32 focal
  organisations per quarter-equivalent, pooled and at the median organisation.
  - Minimum detectable increase (lane minus control), one-sided α = 0.05, power 0.8, two-proportion z with the base
    rate in both arms: MDE = 2.487 × sqrt(p0(1 − p0)(1/(sN) + 1/((1 − s)N))).
  - This is computed for lane shares s = 5%, 10%, 20% and 50%, and for the sample size needed to detect +2.5 per
    1,000 and relative increases of 25%, 50% and 100%.
  - The design effect is estimated from the between-organisation variance of the rate.
  - Base rates are visible-only. A pilot with repository access sees human follow-ups too, so the calculation is
    repeated at p0 / v for v ∈ {0.5, 0.25, 0.125}.
  - Illustrative figures from feasibility, with p0 = 10.5 per 1,000 and no clustering:

    | Organisations | Merged PRs a quarter | Lane share s | MDE per 1,000 |
    |---|---|---|---|
    | All 32, pooled | 28.7k | 50% | about 3.0 |
    | All 32, pooled | 28.7k | 10% | about 5.0 |
    | Median organisation | 609 | 50% | about 20.5 (about triple the base) |

  - So an ITT test of "the lane adds no more than about the budget" needs pooling across organisations or several
    quarters.

## What could break it
- **Visibility.** Human follow-ups are invisible. About 12.5% of post-merge referencing commits are visible, and that
  gauge mixes cherry-picks and release merges with follow-ups. Visibility may depend on the comment label (see "Which
  direction"). Every rate is a lower bound.
- **Squash and rebase merges.** Squash and merge commits are matched through the `merged` event's sha. Rebase merges
  lose all but the last sha. Reverts done by hand ("remove X") without a keyword or reference are missed.
- **Bots and automation.** Scheduled agent workflows open many "fix" PRs across shared files.
  - Sensitivity: drop follow-ups whose operator opened 30 or more AIDev PRs on the follow-up's opening day (UTC).
  - Bot accounts never count as operators. For the two small products, the operator is often unknown, so the
    same-operator exclusion rarely applies to them; this is reported by product.
- **Stacked PRs.** Carriers are excluded, and follow-ups must open after the merge. That misses fixes made inside a
  stacked PR opened before the merge.
- **Same-operator exclusion.** It removes genuine self-fixes from F-file. F-file-any reports what it removes.
- **Windows at the data end.**
  - Follow-ups must open by 2026-03-31, so P stops at merges on 2026-03-02.
  - In E10's test quarter, 43% of merged focal PRs are censored. This is why test-JF is primary.
  - Follow-up PRs still open at the snapshot count, because opening is the event. `O_merged` shows the difference.
- **Keyword noise.** Fix keywords are in 31% of titles. F-file is judged against its placebo (H5) and its audit.
  Reverts can be for non-defect reasons, such as release timing, a feature flag or the wrong branch. The audit
  measures this.
- **Reference noise.** `#N` inside pasted logs or tables, and agents citing a PR as context with "fix" on the same
  line. Mitigations are fenced-code removal, title deletion and the audit.
- **Concentration.** A few single-operator repositories hold many PRs. Mitigations are the cluster bootstrap and
  results without the five largest repositories.
- **Shared events.** A post-merge comment can report the same revert that O detects. `fail_premerge` shows how much
  overlap this creates.
- **Comment label error.** `fail` has precision 0.59 and recall 0.31. Low ρ may reflect the regex more than the
  idea of comment labels. `fail` is what E10 budgets on, so it is the label tested; the 400-PR annotated sample gives
  a small annotation-unit check of ρ (descriptive, n of O\* events reported).

## Outputs
- **`post_merge_labels.py`** runs from the repository root with `nice -n 10`, one process at a time.
  - It imports `extract` (FAILREPORT, BOT_USER), `randomized_lanes` and `autonomy_controller` read-only.
  - It writes `data/cache/E/post_merge_labels.parquet`: one row per merged PR, with every label, flag, first event
    time, follow-up ids, operator, `o_censored` and observable days.
  - It writes `data/cache/E/post_merge_events.parquet`: one row per (f, g, rule) with the matching line.
  - It writes `data/cache/E/annot15/`: the audit sample and the blind batches.
  - It writes **`results/post_merge_labels.json`**: coverage dates, P counts, incidence, audit precision, overlap, ORs
    and RRs, visibility strata, the E10 re-runs and the matrix, v\*, the power tables, hypotheses and the decision.
    It also holds implementation choices, a protocol log, `changes_after_test` and md5s of inputs and of this file.
- **Stages, in order. Each stage refuses to run before the previous one is frozen:**
  1. build labels, incidence, visibility, base rates and the audit sample, with no comment label loaded;
  2. the blind audit, then fix O\*;
  3. load comment labels; compute overlap, association, the E10 re-runs and the decision.
- **Independent check.** `audits/E15_verify.md` re-implements R, F-ref and ρ for a sample of repositories, and lists
  what may and may not be claimed.
- **Everything is exploratory.** The PRs were used in earlier studies, and the feasibility counts above were seen
  before the rules were fixed.
