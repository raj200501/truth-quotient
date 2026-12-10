# E15 pre-registration: do comment-based failure labels track post-merge reverts and fix-forwards?

Red-team experiment X3, using only follow-ups that agents authored.

Written on 2026-12-10, before any E15 code or result exists. It adopts X3 from the red team's summary
(`research/thesis/redteam/REDTEAM_SUMMARY.md`, section 3) and makes it exact. No association between a post-merge
outcome and a failure label has been computed. Feasibility code only counted candidate follow-up events and checked
coverage. It never loaded `clean_labels.parquet`, `fail_items.parquet`, `e4_features.parquet`'s `fail`, or the
annotations. What it saw is listed in "Seen before writing".

Revised the same day after a statistical review, before any E15 code existed. The review computed nothing. It fixed
the audit's blinding, the placebo, denominators, look-ahead, label leakage paths and the decision rules. The changes
are listed in the protocol log's first entry.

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

**Where the overlap is measured.** The red team's overlap is with E10's lane escapes. Those hold about 15 outcome
events per draw (see the power note), too few to tell 30% from 50%. In R-ALL a PR enters the lane by a uniform draw
among eligible PRs of its organisation and period. So overlap among lane PRs estimates overlap among eligible PRs, and
that in turn is close to overlap among all merged PRs. The overlap rule is therefore read on all of P. Lane-escape
overlap and the eligible-PR version are reported beside it (measure 6).

## The central limit: only agent follow-ups are visible
- AIDev holds agent-authored PRs only. This session has no GitHub API access to other repositories.
- A revert or fix is visible only if a later AIDev PR made it. Human reverts, human fixes and direct pushes are
  invisible.
- One rough gauge: in the 30 days after merge, 46,153 commits mentioned a population PR (timeline `referenced`
  events). Only 12.5% of them are commits of a later AIDev PR. The rest are human commits, cherry-picks and release
  merges, which cannot be told apart.
- So every outcome label here is a visible subset: O_vis = O_true ∩ V. Rates are lower bounds. The design reads only
  quantities that survive this, or bounds them.
- **0.125 is a gauge, not a bound.** It mixes cherry-picks and release merges with follow-ups. The visibility of
  reverts and fixes could be lower or higher. Every rule below that uses 0.125 prints that assumption beside its
  result.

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
rules were fixed. The revision's new rules (quote-line removal, the review-work exclusion, the mirrored placebo) were
also written after these counts, and none of them was tried on the data.

## Population
- **P:** AIDev PRs with `merged_at` ≤ 2026-03-02 00:00 UTC, so that merge + 30 days ≤ the coverage end. About 179k
  PRs. Every rate "per 1,000 merged PRs" has P, or the stated subset of P, as its denominator.
- **P_closed (ITT denominator):** AIDev PRs closed (merged or not) by 2026-03-02 00:00 UTC. Unmerged PRs have
  outcome 0. Used only for ITT base rates.
- **Censored PRs:** PRs merged after 2026-03-02 keep labels computed over the window they have (to 2026-04-01). They
  carry `o_censored = True` and the observable days. They are outside P. They enter only the E10 runs that state so.
- **Organisation** is the repository owner. **Cluster** means organisation everywhere: every bootstrap resamples
  organisations. This is coarser than repository and so more conservative.
- **Size quintile:** quintiles of a PR's summed `additions + deletions` in `pr_files`, cut points computed on P.
- **E10 focal subsets** (E10's lists, not recomputed):
  - **test-JF:** E10's 32 test-focal organisations. Evaluation covers PRs opened from 2026-01-01 up to, not
    including, 2026-03-01.
    - Checkpoints are E10's: Jan 1, Jan 15, Jan 29, Feb 12 and Feb 26.
    - The window at checkpoint t holds PRs opened in [t − 70d, t − 14d) and closed before t. At Feb 26 these closed
      by Feb 26, so their 30-day outcome windows end by Mar 28, inside coverage.
    - Evaluation PRs merged after Mar 2 are censored. Their number is reported.
  - **test:** E10's full test quarter (Jan 1 to Mar 31). Outcome labels are censored for about 43% of merged PRs.
  - **dev:** E10's 4 dev-focal organisations, Aug 1 to Dec 31 2025, with complete follow-up.

## Definitions shared by all outcome labels
- **Follow-up PR g of focal PR f:** an AIDev PR with g ≠ f and `created_at`(g) in (`merged_at`(f), `merged_at`(f) + 30
  days].
  - Follow-up time is g's opening time. g need not be merged.
  - `O_merged` repeats every label, counting only g with `merged_at`(g) ≤ `merged_at`(f) + 30 days.
- **Carrier exclusion:** g is excluded for f if g's commits include any of f's commits or f's merge sha. These are
  stacked, sync, release or backport branches that contain f.
- **f's shas:** f's `pr_commits` shas, plus the `commit_id` of f's `merged` timeline event. That is the squash commit
  for squash merges and the merge commit for merge commits. Sha matching accepts a prefix of 7 or more hex
  characters.
- **Texts of g:** its title, its body, and each commit message in `pr_commits`.
  - Text inside ``` fences is removed.
  - Texts are split into lines; a title is one line.
  - Lines containing `cherry picked from commit`, `cherry-pick` or `backport` are dropped.
  - **Quoted lines are dropped:** lines whose first non-space character is `>`. They usually quote a review comment or
    an issue, and would let a comment's own words create an outcome event.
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
  - FIX_KW_strict = `\b(fix(es|ed|ing)?|hot-?fix(es)?|bug-?fix(es)?|repair(s|ed|ing)?)\b`. It drops the five words
    that `extract.FAILREPORT` also uses (regression, broke, broken, breaks, breakage). Used for a sensitivity run.
  - REVIEW_KW = `\b(address(es|ed|ing)?|apply|applies|applied|resolv(e|es|ed|ing))\b[^.\n]{0,30}\b(review|feedback|comments?|suggestions?|nits?)\b|\breview (comments?|feedback|suggestions?)\b`
- **Review-work exclusion.** A line matching REVIEW_KW never counts for R-ref or F-ref. A g whose title matches
  REVIEW_KW never counts for F-file. Such a follow-up carries out deferred review work. It is caused by the comment,
  not by a post-merge defect, and counting it would make the outcome partly a copy of the comment label. The number of
  events this removes is reported.
- **Operator of a PR** (compared case-insensitively):
  - the PR's `user` if that is not a bot account (`extract.BOT_USER`);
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
- g's title matches FIX_KW, does not match REVIEW_KW and does not start with a revert;
- g and f share at least one non-generic file in `pr_files`;
- for one such shared file, no other AIDev PR touching that file was merged in (`merged_at`(f), `created_at`(g)).
  That is, f is the last merged AIDev PR to touch the file before g opened (last-toucher attribution, like
  `git blame`);
- g's operator differs from f's.

Why these two rules are added to the rule in the task:
- **Same operator excluded.** An operator who opens another "fix"-titled PR on the same files within weeks is mostly
  continuing stacked or iterative work. Feasibility showed this sequence dominates the single-operator repositories
  that hold the most PRs. F-ref and R keep same-operator follow-ups, because an explicit "revert #N" or "fixes the bug
  from #N" states the defect whoever writes it.
- **Last-toucher attribution.** Without it, any fix in a busy file within 30 days counts. That flags 22% of merged PRs
  even with other operators.

**F-file-pre (placebo), the primary rule mirrored in time.** A PR g with `created_at`(g) in [`created_at`(f) − 30
days, `created_at`(f)), so g existed before f and cannot fix it. Every other condition of F-file holds unchanged
(repository, not a carrier, title rules, shared non-generic file, other operator), with last-toucher mirrored: for one
shared file, no other AIDev PR touching that file was merged in [`created_at`(g), `created_at`(f)). Its rate measures
how often the full F-file rule fires by chance. The placebo must use the same rule as F-file, or a gap between them
would only show that the rules differ.

Variants (reported, not used for decisions):
- **F-file-broad:** the literal rule, without last-toucher attribution, other operator.
- **F-file-any:** last-toucher, same operator allowed.
- **O_core_strict:** O_core rebuilt with FIX_KW_strict in place of FIX_KW.

**Unions.**
- O_core = R ∪ F-ref (explicit links).
- O = R ∪ F-ref ∪ F-file.
- **O\*** is the outcome label used for decisions. It is O if F-file passes the audit gate below, otherwise O_core.

**Timing fields.** Each label stores its first event time and the follow-up PR ids, so that a time-aware variant can
be built.

## Blind audit of the outcome labels (before any comment label is loaded)
**Strata.** They are disjoint, so that precisions combine by counts:
- S_R: PRs in R;
- S_Fref: PRs in F-ref and not in R;
- S_Ffile: PRs in F-file and not in O_core. These are what F-file adds;
- S_pre: PRs in F-file-pre (placebo).

**Sample.** Seed 15, drawn after the labels are built. 100 PRs from each stratum, or all of them if fewer. Each
sampled PR f is shown with one follow-up g: for the three forward strata, the earliest matching g; for S_pre, the
latest-opened matching g (the one closest to f). All items are shuffled together.

**Blinding.** The decoys must not be recognizable by anything other than content.
- No dates and no PR numbers are shown, because PR numbers rise with time.
- In all texts, a reference to f's number becomes `#F`, every other `#N` becomes `#X`, and the same holds inside
  URLs. Shas are kept.
- The annotator is told the pairs are candidate follow-ups. It is not told that some pairs are decoys.

**Annotator.** The project's blind annotator, as used for E14's 400-PR sample.
- It sees, for f: title, body (first 3,000 characters) and file list. For g: title, body, commit messages and file
  list.
- It never sees comments or reviews on f or g, or any failure label.
- It answers three questions:
  - Q1: does g revert f, or repair a defect that f introduced? (yes / no / unclear)
  - Q2: is g the same work continued, such as a stacked or follow-on part? (yes / no)
  - Q3: if Q1 is yes, is the defect a failing test, CI or build only? (yes / no)
- An item is a **true positive** if Q1 is yes and Q2 is no. Unclear counts as no.

**Measures.**
- Raw precision of each forward stratum, with a Wilson 95% interval.
- The placebo's true-positive rate f_pre, with a Wilson interval. It estimates how often the annotator says yes to a
  pair that cannot be a fix.
- **Corrected precision of S_Ffile:** p_Ffile = max(0, (y − f_pre) / (1 − f_pre)), with y its raw precision. This
  assumes the annotator says yes to true fixes. The interval comes from 10,000 parametric draws with y and f_pre from
  their Jeffreys Beta posteriors, seed 15. R and F-ref items are not corrected: they carry explicit links, which the
  decoys lack.
- **Precision of O_core:** p_core = (n_R × p_R + n_Fref × p_Fref) / (n_R + n_Fref), with n the stratum's PR count in
  P. Precision of O adds the S_Ffile term with p_Ffile.
- The share of true positives with Q3 yes, per stratum (reported only).
- The sample shows one g per f, so it measures the precision of the earliest link. PR-level precision can only be
  higher.

**Rules.**
- **Gate 1, O_core measurable:** p_core ≥ 0.70. If not, outcome labels are not measurable at $0 in AIDev. The
  decision rules are not applied, X3 goes to pilots, and only descriptive numbers are reported.
- **Gate 2, F-file enters O\*:** both hold.
  - p_Ffile ≥ 0.50.
  - The incidence ratio of F-file to F-file-pre on P has a cluster-bootstrap lower bound above 1.
- A placebo rate f_pre above 0.20 is printed as an annotator warning beside every precision.
- The audit is frozen, with an md5 for each file, before the script loads any comment label.

## Comment labels compared
On P, from `clean_labels.parquet` and `fail_items.parquet`. Each label L has a feedback set fb_L: the PR received at
least one human item in L's author set.
- `fail` (E10's primary label; equals `fail_any`); fb_L = `fb_any`.
- `fail_other` (the PR's own account excluded) and `fail_third` (items addressed to an agent also excluded); fb_L =
  `fb_other`, `fb_third`.
- **`fail_noCI` and `fail_other_noCI`:** the same labels with CI-only reports removed; fb_L as for the parent label.
- **`fail_premerge`:** a failure-flagged item of the `any` author set with `created_at` < `merged_at`(f). fb_L = any
  human item of the `any` set with `created_at` < `merged_at`(f).
  - Why: a post-merge comment such as "this broke X, reverted in #M" can fire both a comment label and O from the same
    event. So can an operator who posts on f, under the account that also opens the fix. `fail_premerge` cannot be
    fired by such an event. It is a subset of `fail`, so its overlap is never higher.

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
- An item is **CI-only** if it matches FAILREPORT and a CI alternative, and no non-CI alternative. An item that
  matches only the neutral alternative is not CI-only, so it stays a failure in `fail_noCI`.
- A PR's failure under a label variant is CI-only if every failure-flagged item in that variant's author set is
  CI-only. Then `fail_noCI` = `fail` and not CI-only.
- **Check against the 400 blind annotations,** among annotated PRs with `fail` and an annotated defect, weighted to
  the population as in E14:
  - the precision and recall of "CI-only" for the annotated defect type `tests_ci_failing`, with bootstrap intervals;
  - the weighted share of `fail` PRs that are CI-only.
- **Gate 3, the split is valid:** the weighted precision of "CI-only" for `tests_ci_failing` is at least 0.70. If not,
  the `fail_noCI` runs are reported but rule B1 below is not applied.

## Measures
All intervals are 95%. "Cluster bootstrap" means 1,000 resamples of organisations with seed 15, percentile intervals.
Products are reported anonymized (product_1 to product_6, by PR count), as in E6b.

1. **Incidence per 1,000 merged PRs**
   - For each of R (and its three rules), F-ref, F-file, F-file-broad, F-file-any, F-file-pre, O_core, O_core_strict,
     O and O\*.
   - For P overall, by product, by month of merge, for the E10 focal subsets (their PRs in P), and with the five
     repositories with the most P PRs excluded.
   - Wilson and cluster-bootstrap intervals.
   - The same with `O_merged`, and per 1,000 PRs of P_closed.
2. **Overlap, both directions,** on P, for each comment label L and for O\*, O_core, O, R, F-ref and F-file. With n(·)
   a count of PRs in P:
   - **ρ = n(L ∧ O) / n(O):** the share of outcome events that the comment label flagged;
   - **c = n(fb_L ∧ O) / n(O):** the share of outcome events where a comment was possible (the ceiling);
   - **ρ_fb = n(L ∧ O) / n(fb_L ∧ O):** the same as ρ, among PRs with feedback. Because L implies fb_L, ρ = c × ρ_fb
     exactly;
   - **κ = n(L ∧ O) / n(L):** the share of comment failures with a visible outcome;
   - the null value of ρ under independence, n(L) / n(P), and of ρ_fb, n(L) / n(fb_L);
   - cluster-bootstrap intervals for all of them.
3. **Precision-corrected overlap ρ\*.** False-positive outcome events dilute ρ. With strata k (S_R, S_Fref and, if
   F-file is in O\*, S_Ffile), stratum counts n_k, stratum overlaps ρ_k, audited precisions p_k, and q = n(L ∧ not O\*)
   / n(not O\*):
   - ρ\* = Σ_k n_k (ρ_k − (1 − p_k) q) / Σ_k n_k p_k, truncated to [0, 1].
   - This assumes a false-positive event is flagged by L at the rate of PRs without an outcome.
   - Interval: in each cluster-bootstrap replicate, p_k is drawn from its Jeffreys Beta posterior (corrected as above
     for S_Ffile).
   - ρ\* is computed for `fail` and for `fail_premerge`, and also among the audited true positives alone (descriptive;
     n reported).
4. **Association**
   - Crude risk and odds ratios with cluster-bootstrap intervals.
   - **Content test (H1):** among PRs in P with fb_L, the Mantel–Haenszel risk ratio of O for L versus not L,
     stratified by organisation × size quintile, with the Greenland–Robins interval. Restricting to PRs with feedback
     asks whether the comment's content carries information, not only whether a comment was possible. Size and
     organisation are the confounders most likely to raise both comments and follow-ups. The MH odds ratio with the
     Robins–Breslow–Greenland interval is reported beside it.
   - The same for F-file-pre in place of F-file. The ratio OR_MH(L, F-file) / OR_MH(L, F-file-pre) gets a
     cluster-bootstrap interval (H5).
5. **Visibility strata**
   - Each PR f gets a leave-one-out visibility index v_f. Take the distinct `referenced` commit ids on the other P PRs
     of f's repository, within 30 days after each one's merge. v_f is the share of them found in `pr_commits` of an
     AIDev PR other than the one referenced. Leaving f out keeps f's own follow-ups from setting its own stratum.
   - PRs whose repository has at least 10 such commits, excluding f's, are split into terciles of v_f with equal PR
     counts. The rest form a fourth group.
   - ρ, ρ\*, ρ_fb and the H1 risk ratio are reported per group.
   - **Trend:** the cluster-bootstrap interval of ρ\*(top tercile) − ρ\*(bottom tercile). A trend exists if it
     excludes 0.
   - **Visibility-weighted ρ (reported only):** each organisation's ρ weighted by n(O\*) / v̄_o, where v̄_o is its pooled
     index. This undoes the over-weighting of organisations whose follow-ups agents make.
6. **Overlap with E10's lane escapes**
   - Per draw (R-ALL, `fail`, B 2.5, test-JF and test), among unaudited lane PRs in P:
     - the share of `fail` escapes with O\* (denominator: those escapes);
     - the share of O\* lane PRs that are `fail` escapes (denominator: unaudited O\* lane PRs). This is the lane-level
       ρ.
   - Median and 5th–95th percentiles over 50 draws; the count of O\* lane PRs per draw is printed beside them.
   - **ρ_elig:** ρ among eligible PRs (E10's `elig_prob`) of the focal organisations in P, evaluation period of
     test-JF.

## Which direction is less biased, and why
- Write the visible label as O_vis = O × V, where V = 1 if the follow-up was made by an agent and is in AIDev.
- If V is independent of the comment label L given the true outcome O, then:
  - **P(L | O_vis) = P(L | O)**. Invisibility thins the outcome events but does not change what share of them
    comments flagged.
  - **P(O_vis | L) = v × P(O | L).** This is scaled down by the visibility v, which may be about 0.1–0.5. It is a
    lower bound and cannot be compared with 30% or 50%.
  - The risk ratio P(O_vis | L) / P(O_vis | not L) equals the true risk ratio. The odds ratio is close to it while O
    is rare.
- So ρ\* is the direction the red team's overlap rule is applied to. κ is reported as a lower bound, with the scaled
  range κ / v for v ∈ {1, 0.5, 0.25, 0.125}, capped at 1.
- **The assumption can fail in two ways:**
  - **Upward bias:** a comment reporting a failure may lead the operator to ask an agent for the fix, so V is higher
    when L. The review-work exclusion and the quoted-line rule remove the plainest form of this. `fail_premerge`
    bounds the rest of the shared-event part.
  - **Downward bias:** repositories with active human reviewers both comment more and fix by hand, so V is lower when
    L.
- The visibility strata in measure 5 probe this. Rule A below requires the top tercile to agree with the pooled
  value.

## E10 under the outcome label
- **Rule unchanged.** E10's R-ALL is re-run with `randomized_lanes.r_sim`, imported unchanged: probation, 14-day
  checkpoints, the [t − 70d, t − 14d) window, the Clopper–Pearson bound times the E6b drift guard, n ≥ 50, the 0.5 cap,
  pi = 10%, B = 2.5, and 50 draws with E10's seeds.
- **Each run swaps only the label dict:**
  - `fail` = the unit's label;
  - `f7` = label and (closed − created ≤ 7 days), E10's formula.
- **Two streams.**
  - **Full stream:** E10's 332,406 closed PRs (`autonomy_controller.prepare`). Unmerged PRs get outcome 0.
  - **Merged stream:** the same arrays restricted to merged PRs, with `elig_prob` taken from the full stream.
  - Why both: on the full stream, a PR that reviewers rejected counts as a comment failure but can never be an
    outcome. That alone lowers the O-unit rate and raises O-unit coverage. On the merged stream both units are
    defined on the same PRs.
- **Sizing units:** `fail` (reproduction), `fail_noCI`, `fail_other`, `fail_other_noCI`, `fail_premerge`, O_core, O
  and O\*.
- **Which run feeds which rule:**
  - fail → fail_noCI (rule B1): full stream, full test quarter (E10's own period; comment labels are not censored).
    test-JF and dev are reported.
  - fail → O\* (rules B2 and B3): merged stream, test-JF, both units run on it. Full stream, full test and dev are
    reported, with censored outcome labels marked.
- **Reproduction.** The `fail` run on the full stream, test and dev periods, must reproduce E10's R-ALL aggregates
  exactly (asserted).
- **Coverage** is E10's: lane PRs over all PRs opened in the evaluation period in the focal organisations, pooled. On
  the merged stream the denominator is merged PRs.
- **Coverage change:** for each draw d, Δ_d = (cov_unit,d − cov_fail,d) / cov_fail,d, on the same seed. Δ is the
  median of Δ_d over the 50 draws.
- **Escapes per 1,000,** a matrix: rows give the unit that sized the lane, columns the unit that counts escapes. The
  denominator is evaluation PRs. In outcome columns, evaluation PRs with `o_censored` are removed from numerator and
  denominator, and their number is printed.
- **Break-even visibility v\*.** On the merged stream, test-JF, per draw: the sum over checkpoints and focal
  organisations of window control failures (r_sim's `x_g`) under O\*, over the same sum under `fail`. v\* is the
  median over draws. If the true outcome rate were rate_O\* / v, it would equal the comment rate at v = v\*.
- **Look-ahead, stated.** At checkpoint t the window holds PRs merged as late as just before t. Their outcome windows
  run up to 30 days past t. So the O-unit runs use matured labels that a live system would not have at t, and the
  same holds for `f7` in the drift guard. They measure what a budget in this unit means once outcomes are known, not
  what a live system could run. A live O-unit system would need a window of PRs merged at least 30 days before t.
- **Time-aware variant.** A window PR counts as an O\* failure only if its first outcome event came before checkpoint
  t, which is what a live system would know.
  - It runs on a local copy of `r_sim` with that one change.
  - The copy must reproduce `r_sim` exactly when all event times are set before the start.
  - Its Δ is printed beside every Δ that a rule uses. It enters no rule.
- **What this replay measures.** The replayed PRs were reviewed. So O-unit lane "escapes" here are defects that got
  past real review: a lower bound on what an unreviewed lane would let through. Only a randomized pilot measures the
  lane's own outcome rate (see the power note).

## Hypotheses (primary label `fail`, primary outcome O\*, population P)
Each can fail. All are exploratory in the sense of the last section.
- **H1 (content).** Among PRs with feedback, comment failures are more likely to have a visible post-merge outcome:
  the lower bound of the stratified MH risk ratio (measure 4) is above 1.
- **H2 (proxy, the red team's rule).** Rule A reads "proxy".
- **H3 (CI unit).** |Δ| ≤ 0.30 for fail → fail_noCI (full stream, full test quarter).
- **H4 (outcome unit).** |Δ| ≤ 0.30 for fail → O\* (merged stream, test-JF).
- **H5 (F-file specificity).** The lower bound of OR_MH(`fail`, F-file) / OR_MH(`fail`, F-file-pre) is above 1.

## Predictions, written before any label is compared
These are stated so that the result can contradict them.
- **H2 fails.** ρ = c × ρ_fb, and about half of merged PRs draw no human feedback, so c is likely near 0.5 or below.
  ρ ≥ 0.50 would then need nearly every outcome PR with feedback to draw a failure report, against a base rate of
  about 10%.
- **H3 fails, with coverage rising.** 66 of 150 annotated defects (44%) were tests or CI. If a share s of `fail`
  window failures is CI-only, the window rate falls by about s, and coverage rises by about s / (1 − s) until the 0.5
  cap or the n ≥ 50 rule binds. That passes 30% once s exceeds about 0.23. The script prints this prediction from the
  realized s beside the realized Δ, so a reader can see that B1 measures the CI share.
- **H1 holds.** The direction is not predicted for H4 or H5.

## Decision rules (the red team's, adapted to the visibility limit)
These rules apply only if Gate 1 passes (p_core ≥ 0.70). Bands: low is below 0.30, mid is 0.30 to below 0.50, high
is 0.50 or more.

**A. Overlap,** on ρ\* only, the less-biased direction. κ never enters a decision.
- **A = switch** if all hold:
  - ρ\*(`fail`) is low, and its upper bound is below 0.50;
  - ρ\*(`fail`) in the top visibility tercile is low.
- **A = proxy** if all hold:
  - ρ\*(`fail_premerge`) is high, and its lower bound is above 0.30. The pre-merge label is used so that a shared
    post-merge event cannot buy a "proxy" reading. Since it is a subset of `fail`, ρ\*(`fail`) is then high too;
  - ρ\*(`fail`) in the top visibility tercile is high;
  - H1 holds.
- **Otherwise A = partial.** Budgets are stated in both units, and pilots measure outcomes.
- **Mechanical flag.** If c (measure 2, for `fail` and O\*) is below 0.30, raw ρ is low whatever the comments say. An
  A = switch reading is then printed as "switch (mechanical): most outcome events draw no comment". The unit still
  switches: a lane PR skips review, so a comment budget has no observation on it.
- **Content reading (reported, not in C).** The same bands applied to ρ_fb\*: the formula for ρ\* computed on PRs
  with fb_L only. It says whether comments catch outcomes where humans comment.

**B. Coverage.** Each rule fires only if |Δ| > 0.30 and at least 40 of the 50 per-draw Δ_d pass 0.30 in the same
direction.
- **B1, fail → fail_noCI, either direction:** the budget depends on CI-catchable reports. This triggers the switch,
  by the red team's rule. It needs Gate 3. This comparison involves no visibility problem.
- **B2, fail → O\*, falling:** this triggers the switch. Invisibility can only lower O-unit rates and so raise O-unit
  coverage, so a fall is robust to it.
- **B3, fail → O\*, rising:**
  - it triggers the switch only if v\* < 0.125. The reading is printed with its assumption: "if at least one outcome
    in eight is visible, the true outcome rate is below the comment rate, so the comment unit is miscalibrated";
  - otherwise the rise is reported as undetermined: it may come from invisibility.

**C. Final reading.**
- **Switch** if A = switch, or B1, B2 or B3 fires.
- **Keep comments as a proxy** only if A = proxy and none of B1, B2 or B3 fires.
- **Otherwise partial.**
- The reading always lists which routes fired.

**What kills "comment labels as a proxy":** any of these.
- A = switch.
- The stratified MH risk ratio's lower bound is at most 1 against O_core, the explicit-link outcomes with the highest
  expected precision. Comments would then carry no detectable information about visible post-merge outcomes.
- B1 fires (with Gate 3 passed).

## Multiplicity
- The decision rests on these numbers only: p_core, p_Ffile, the F-file/F-file-pre incidence ratio, the CI split's
  precision, ρ\*(`fail`), ρ\*(`fail_premerge`), ρ\* in the top tercile, c, the H1 risk ratio against O\* and O_core,
  Δ for B1, Δ for B2 and B3, and v\*.
- Every other label, outcome, stratum and variant is descriptive. It carries no test and changes no reading.
- "Switch" has four routes. The union raises the chance of a switch beyond any one route's. This is accepted: each
  route answers a different red-team question, and the reading lists which fired.
- "Keep" needs every condition at once, so it needs no correction.

## Power note
- **Overlap.** About 1,900 O_core events are expected. A proportion near 0.3 then has a half-width of about 0.02, or
  about 0.03 with a design effect of 2 from clustering. That is enough to tell 0.30 from 0.50. O\*, if F-file enters,
  has about 17,000 events. ρ\* is wider than ρ, by the audit's uncertainty in p_k.
- **E10 replay.** Escapes in outcome units will be few: about 6% coverage × 24,000 test-JF PRs × about 1% O_core,
  about 15 per draw. Per-organisation significance tests in outcome units will have little power. Pooled numbers are
  the result.
- **ITT pilot base rates.**
  - **Denominator.** An ITT pilot compares all PRs assigned to the lane with all PRs assigned to review, and a
    rejected PR has outcome 0. So the base rate p0 is per PR of P_closed, not per merged PR. Both are reported; the
    MDE uses the P_closed rate.
  - The script reports O_core, O and O\* incidence among P_closed PRs of the 32 focal organisations, per 91 days,
    pooled and at the median organisation (median of the 32 organisations' own rates and volumes).
  - **Design.** PR-level randomization within organisation, as in R-ALL. The contrast is then within organisation,
    and organisation clustering adds no design effect. An organisation-randomized alternative is also computed, with
    design effect 1 + (m̄ − 1) × ICC, m̄ the mean organisation size and ICC the one-way ANOVA estimator by
    organisation.
  - Minimum detectable increase (lane minus control), one-sided α = 0.05, power 0.8, two-proportion z with the base
    rate in both arms: MDE = 2.487 × sqrt(p0(1 − p0)(1/(sN) + 1/((1 − s)N))).
  - This is computed for lane shares s = 5%, 10%, 20% and 50%, and for the sample size needed to detect +2.5 per
    1,000 and relative increases of 25%, 50% and 100%.
  - Base rates are visible-only. A pilot with repository access sees human follow-ups too, so the calculation is
    repeated at p0 / v for v ∈ {0.5, 0.25, 0.125}.
  - Illustrative figures from feasibility counts, with the P-wide O_core rate (10.5 per 1,000 merged PRs) and no
    clustering:

    | Organisations | Denominator | PRs a quarter | Lane share s | MDE per 1,000 |
    |---|---|---|---|---|
    | All 32, pooled | merged | 28.7k | 50% | about 3.0 |
    | All 32, pooled | merged | 28.7k | 10% | about 5.0 |
    | Median organisation | merged | 609 | 50% | about 20.5 (about triple the base) |
    | All 32, pooled | closed (ITT), p0 about 7.5 | 40.5k | 50% | about 2.1 |
    | All 32, pooled | closed (ITT), p0 about 7.5 | 40.5k | 10% | about 3.5 |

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
  - In E10's test quarter, 43% of merged focal PRs are censored. This is why the outcome-unit rules use test-JF.
  - Follow-up PRs still open at the snapshot count, because opening is the event. `O_merged` shows the difference.
- **Commit timing.** `pr_commits` has no dates. A commit pushed to g after day 30 still counts if g opened within
  the window. Bodies are as of the snapshot and may have been edited later.
- **Look-ahead in the replay.** The O-unit E10 runs use matured labels (see "Look-ahead, stated"). The time-aware Δ
  shows how much this matters.
- **Rejected PRs.** On the full stream, rejected PRs have outcome 0 by definition. The merged stream removes this
  asymmetry for the rules.
- **Keyword noise.** Fix keywords are in 31% of titles. F-file is judged against its mirrored placebo (Gate 2, H5) and
  its audit. Reverts can be for non-defect reasons, such as release timing, a feature flag or the wrong branch. The
  audit measures this.
- **Shared vocabulary.** FIX_KW shares five words with FAILREPORT. They are matched on different texts (g's texts
  versus comments on f), so this is not leakage by itself. O_core_strict shows whether those words drive the overlap.
- **Reference noise.** `#N` inside pasted logs or tables, and agents citing a PR as context with "fix" on the same
  line. Mitigations are fenced-code removal, quoted-line removal, title deletion and the audit.
- **Comment-caused follow-ups.** A follow-up that carries out review comments would make O copy L. The review-work
  exclusion removes those that say so. Those that do not are an upward bias on ρ.
- **Concentration.** A few single-operator repositories hold many PRs. Mitigations are the organisation bootstrap,
  results without the five largest repositories, and the visibility-weighted ρ.
- **Shared events.** A post-merge comment can report the same revert that O detects. Rule A's "proxy" branch uses
  `fail_premerge` for this reason.
- **Comment label error.** `fail` has precision 0.59 and recall 0.31. Low ρ may reflect the regex more than the
  idea of comment labels. `fail` is what E10 budgets on, so it is the label tested; the 400-PR annotated sample gives
  a small annotation-unit check of ρ (descriptive, n of O\* events reported).

## Outputs
- **`post_merge_labels.py`** runs from the repository root with `nice -n 10`, one process at a time.
  - It imports `extract` (FAILREPORT, BOT_USER), `randomized_lanes` and `autonomy_controller` read-only.
  - It writes `data/cache/E/post_merge_labels.parquet`: one row per merged PR, with every label, flag, first event
    time, follow-up ids, operator, size quintile, visibility index, `o_censored` and observable days.
  - It writes `data/cache/E/post_merge_events.parquet`: one row per (f, g, rule) with the matching line.
  - It writes `data/cache/E/annot15/`: the audit sample, the blinded batches and the key that maps items to strata.
    The key is not given to the annotator.
  - It writes **`results/post_merge_labels.json`**: coverage dates, P counts, incidence, audit precision and gates,
    overlap, ρ\*, ORs and RRs, visibility strata, the E10 re-runs and the matrix, v\*, the power tables, predictions
    beside results, hypotheses and the decision with the routes that fired. It also holds implementation choices, a
    protocol log, `changes_after_test` and md5s of inputs and of this file.
- **Stages, in order.** Stage k writes `results/post_merge_labels.stage{k}.json` with md5s of its outputs. Stage k + 1
  refuses to run unless that file exists and the md5s match.
  1. Build labels, incidence, visibility, base rates and the audit sample. No comment label is loaded.
  2. The blind audit, then Gates 1 and 2, which fix O\*. No comment label is loaded.
  3. Load comment labels; Gate 3; overlap, association, the E10 re-runs and the decision.
- **Enforcing the blind stages.** Stages 1 and 2 receive no path to `clean_labels.parquet`, `fail_items.parquet`,
  `e4_features.parquet` or the annotations. A test wraps `pandas.read_parquet` and fails if either stage opens them.
- **Independent check.** `audits/E15_verify.md` re-implements R, F-ref and ρ for a sample of repositories, and lists
  what may and may not be claimed.
- **Everything is exploratory.** The PRs were used in earlier studies, and the feasibility counts above were seen
  before the rules were fixed.
