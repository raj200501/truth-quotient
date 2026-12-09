# E9 pre-registration: AI reviewers as approval lanes, and reviewers from the agent's own vendor

Written on 2026-12-09, before any E9 outcome has been computed or looked at. Seen before writing:
- review counts by reviewer account and authoring product;
- the number of PRs reviewed both by the authoring product's own vendor and by another reviewer (3,065);
- each authoring product's top PR author accounts;
- the share of each reviewer bot's reviews on PRs it authored itself;
- three review bodies per vendor reviewer, to see their formats.

No failure label was joined to any review data.

## Why this matters
AI approval of AI-written code is now standard: GitHub Copilot approvals, Claude approvals, Cursor Bugbot, CodeRabbit
and others (`landscape/15-agent-gating-automerge.md`). An approval lane passes the PRs the reviewer had nothing to say
about. Its escape rate is the failure rate among those silent passes, and no vendor publishes it. Most AI review is
also self-review: in one 2026 study, 208,145 of 248,641 AI-reviewed agent PRs were reviewed by the product that wrote
them. That study lists "distinguishing independent review from automatic same-product review" as future work. E9
measures both on public data.

## Questions
- **Q1. Head to head.** Among agent PRs an AI reviewer reviewed, is "the AI reviewer raised nothing" a low-failure
  lane? At equal coverage, how does it compare with the record lane (E5) and with both combined?
- **Q2. Independence.** When a reviewer comes from the same vendor as the agent that wrote the PR, does it pass more of
  the PRs that humans later find failing?

## Data
- PRs and records: `data/cache/E/e4_features.parquet` (closed agent PRs, products, repositories, owners, and the
  leakage-safe deployment record columns).
- Labels: `data/cache/E/clean_labels.parquet` (E1).
  - `fail_other` is primary, with `fb_other` as the feedback indicator.
  - `fail_any` and `fail_third` are secondary.
  - A sensitivity label, `fail_other_nobot`, drops failure comments (`fail_items.parquet`) that name or quote an AI
    reviewer. The token list is fixed in the code before outcomes are joined and logged in the JSON.
- Reviews: `data/raw/aidev/pr_reviews.parquet` (bot reviews). Inline comments come from `pr_review_comments.parquet`,
  joined on `pull_request_review_id`. Only top-level comments count; replies (`in_reply_to_id` set) do not.

## Reviewers
- **Vendor reviewers**, mapped to the authoring product of the same vendor:
  - `copilot-pull-request-reviewer[bot]` → Copilot
  - `chatgpt-codex-connector[bot]` → OpenAI_Codex
  - `cursor[bot]` → Cursor
  - `devin-ai-integration[bot]` → Devin. This account also authors every Devin PR, so on Devin PRs it is reported
    both as same-vendor and as same-account.
  - `claude[bot]` → Claude_Code
  - `gemini-code-assist[bot]` → Google_Jules. Google is the vendor; same-vendor Jules PRs are too few to analyse.
- **Independent reviewers:** `coderabbitai[bot]`, `greptile-apps[bot]`, `cubic-dev-ai[bot]`, `sourcery-ai[bot]`,
  `ellipsis-dev[bot]`, `baz-reviewer[bot]`, `qodo-code-review[bot]`, `graphite-app[bot]`, `macroscopeapp[bot]`,
  `mondoo-code-review[bot]`.
- **Excluded:** the authoring agents' own accounts acting on their PRs (`copilot-swe-agent[bot]`,
  `google-labs-jules[bot]`), and non-reviewer bots (`github-actions[bot]`, `github-advanced-security[bot]`,
  `sentry[bot]`, `vercel[bot]` and similar).
- Any review row whose reviewer account equals the PR's author account is excluded, except the Devin rows named above.

## Signals (fixed before outcomes are joined)
- **Window.** Reviewer activity within 24 hours of the PR opening (primary), or any time before the PR closed
  (secondary).
- **Reviewed.** The reviewer submitted at least one review in the window.
- **Raised something.** At least one top-level inline comment by the reviewer in the window, or a review with state
  CHANGES_REQUESTED.
- **Silent pass.** Reviewed, and raised nothing. "AI-silent" means every listed AI reviewer that reviewed the PR in
  the window was silent.
- **Secondary.** The count of inline comments, and a fixed phrase match for "no issues" review bodies where a vendor
  uses one. The phrases are listed in the code and logged.

## Q1 design (head to head)
- **Population.** Closed agent PRs opened on or after 2025-10-01 (E2's test period), reviewed by at least one listed
  AI reviewer in the window, with feedback on the label. The unconditional version, on all such PRs, is secondary.
- **Lanes, sized to equal coverage.** Let c be the share of the population that is AI-silent.
  - (a) AI-silent lane: all AI-silent PRs.
  - (b) Record lane: the c share with the best deployment record, using E5's score definition (read
    `autonomy_limits.py`). Ties are broken by a fixed seed.
  - (c) Combined lane: the best-record PRs among the AI-silent ones, sized to c if there are enough; otherwise all
    AI-silent PRs with a record better than the population median, with its size reported.
  - (d) A random lane of size c (seed 0).
- **Measures.** The failure rate of each lane and of the population, with repository-cluster bootstrap 95% CIs
  (2,000 draws, seed 0).
  - These are also computed with lanes formed inside each owner and inside each repository, as in E3 and E5, and
    aggregated over units with at least 20 PRs.
  - Also reported: the AI reviewers' coverage of the population, and c by reviewer type.
- **Hypotheses.**
  - **H1.** The AI-silent lane's failure rate is lower than the population rate (CI excludes 0).
  - **H2.** At equal coverage, the record lane's failure rate is lower than the AI-silent lane's (pooled; CI of the
    difference excludes 0).
  - **H3.** The combined lane's failure rate is lower than both (a) and (b).

## Q2 design (independence)
- **Primary: discordant pairs on identical PRs.**
  - Take PRs reviewed in the window both by the authoring product's vendor reviewer (S) and by at least one other
    listed reviewer (O), in any period.
  - Among PRs where exactly one side raised something, compare:
    - the failure rate when S was silent and O raised something;
    - the failure rate when O was silent and S raised something.
  - If several O reviewers exist, O "raised something" when any of them did.
  - Estimand: the difference (S-silent-only minus O-silent-only), with a repository-cluster bootstrap 95% CI. It is
    also reported per authoring product.
  - **H4.** The difference is positive: PRs the same-vendor reviewer passes while another reviewer flags them fail
    more often than the reverse. The CI excludes 0.
- **Secondary: two-way fixed effects on silent passes.**
  - The unit is a pair (PR, vendor reviewer) where that reviewer reviewed the PR in the window and was silent.
  - Linear probability model: fail ~ same_vendor + reviewer FE + authoring-product FE + repository FE, with SEs
    clustered by repository.
  - **H5.** same_vendor > 0, so the same-vendor reviewer's silent passes fail more often.
- **Secondary: informativeness.**
  - For each vendor reviewer, compute the within-repository AUC of its inline-comment count for failure. Do this
    separately on PRs written by its own vendor's agent and on PRs written by other agents.
  - Δ = own − other, pooled with inverse-variance weights. A negative Δ means it is less informative on its own
    vendor's PRs.
- **Pre-declared alternative explanation: integration.**
  - A same-vendor reviewer may be wired into its agent, which then fixes what the reviewer flagged before humans look.
    That would lower failures after a same-vendor flag and could create a positive H4 without blindness.
  - Measure, per reviewer type, the share of flagged PRs with a new commit within 24 hours after the flag
    (`pr_commits` or timeline `committed` events, as available).
  - Re-run H4 on PRs with no commit after the first flag.

## Reporting
- Every hypothesis is reported for the primary label and window, then for the secondary labels, the secondary window
  and `fail_other_nobot`.
- Counts of PRs, failures and discordant pairs are given for every estimate.
- The test is exploratory for Q2 (no prior period), and Q1's split follows E2.
- Products are named, as elsewhere in Study E. Reviewer accounts are public bots and are named.
- Output: `aireview_lanes.py` → `results/aireview_lanes.json`, with a protocol log and `changes_after_test`.
- An independent check, `audits/E9_verify.md`, re-implements Q1(a)/(b) and Q2-H4 and lists what may and may not be
  claimed.
