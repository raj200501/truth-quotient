# E9 independent verification

Verifier's re-implementation was written from `E9_PREREG.md`, `autonomy_limits.py` and `track_record.py` before
`aireview_lanes.py` was opened. Primary = label `other`, 24h window, unless stated. All checks on public data, no network.

## Verdict

The builder's numbers reproduce. My independent code gives the same populations, lane counts, failure counts and
H1–H4 point estimates to the last digit, and bootstrap CIs within 0.5pp. The verdicts follow the pre-registration.
But the headline H1 ("the AI-silent lane fails 1.25pp less") is weaker than it reads. In 42% of the population a
non-author human had already commented before any AI review, and 57% of flagged PRs were flagged only after a human
spoke. Among PRs that an AI reviewed before any human spoke, the gap is −0.49pp (CI −0.84 to −0.12). About two thirds
of the silent-versus-flagged gap goes away within product × PR-size cells. A plain "smallest PRs" lane of the same
size does at least as well (6.00% vs 6.65%). H2's verdict depends on the record lane's eligibility rule. H4 and H5 are
null, and the per-product H4 cells are artifacts or tiny.

## Recomputed vs claimed

| Quantity (primary) | Claimed | Recomputed |
|---|---|---|
| Q1 PRs / failures / repos / owners | 29,449 / 2,326 / 3,416 / 2,524 | 29,449 / 2,326 / 3,416 / 2,524 |
| AI coverage of test PRs with feedback | 28.6% | 28.56% (29,449 / 103,108) |
| c (AI-silent share), n silent | 0.624, 18,371 | 0.6238, 18,371 |
| Population fail rate | 7.90% | 7.898% |
| (a) AI-silent lane | 6.65% (1,222) | 6.652% (1,222 / 18,371) |
| (a) − population | −1.25pp [−1.79, −0.74] | −1.246pp [−1.794, −0.742] |
| (b) record lane | 6.18% (1,135) | 6.178% (1,135 / 18,371); 0 PRs from outside the eligible pool |
| (b) − (a) | −0.47pp [−1.51, +0.61] | −0.474pp [−1.512, +0.615] |
| (c) combined lane | 4.02%, n = 9,645 (388) | 4.023%, n = 9,645 (388) |
| (c) − (a); (c) − (b) | −2.63 [−3.88, −1.49]; −2.16 [−3.19, −1.27] | −2.629 [−3.876, −1.489]; −2.155 [−3.188, −1.273] |
| (d) random lane | 7.83% (1,439) | 7.91% (1,453): different random draw, same method; both ≈ population |
| Exploratory record lane at n = 9,645 | 3.85% (371) | 3.85% (371) |
| Q2 PRs S and O / with feedback / discordant | 2,650 / 978 / 284 | 2,650 / 978 / 284 |
| H4 cells | 14/209 vs 7/75 | 14/209 vs 7/75 |
| H4 diff | −2.6pp [−11.8, +6.0] | −2.63pp [−11.9, +6.0] |
| H4 without Devin | +2.5pp [−7.2, +11.8], 158 pairs | +2.45pp [−7.7, +12.0], 158 pairs (I cluster over discordant-PR repos only) |
| H4 per product (S-silent-only vs O-silent-only) | Devin 4/125 vs 0/1; Claude_Code 1/8 vs 0/1 | same; also Copilot 5/36 vs 5/35, Cursor 3/36 vs 0/6, OpenAI_Codex 1/4 vs 2/32 |
| label any: H1, H2, H4 | −1.67, −0.44, −8.59 [−16.3, +0.2] | −1.666, −0.439, −8.59 [−15.8, +0.1] |
| label third: H1, H2 | +0.10, −1.24 | +0.103, −1.244 |
| window preclose: H1, H2, H4 | −1.84, −0.10, −6.54 | −1.839, −0.095, −6.54 |
| Author-account rows dropped / Devin rows kept | 365 / 2,278 | 365 (claude[bot] 230, cursor[bot] 109, cubic-dev-ai[bot] 26) / kept |

Not independently re-derived: H5, informativeness, integration shares, within-owner and within-repository lanes,
`other_nobot` and the service-notice run. I read their code (below) and found no error.

## Deviations, bugs and fragile points, ranked

1. **Timing: AI flags often come after humans speak (fragile, not a deviation).** The 24h window is the
   pre-registered window, but it does not require the AI review to precede human review.
   - 42.0% of Q1 PRs (12,375) had a non-author human item before any listed AI review in the window.
   - 6,365 of 11,078 flagged PRs were flagged only after a human had spoken. They fail 11.3%, against 8.2% for PRs
     flagged before any human.
   - 380 of 1,104 failing flagged PRs got their first AI flag after the first human failure report.
   - Restricted to the 17,074 PRs an AI reviewed before any human spoke: population 6.89%, AI-silent (signals
     before the first human item) 6.40%, H1 = −0.49pp (CI −0.84 to −0.12). In the human-first complement H1 is
     −2.11pp. The headline is mostly carried by PRs that humans were already reviewing, where an approval lane is moot.
   - A one-sided stress test (drop AI flags after the first human failure item, failing PRs only) turns H1 to
     +0.65pp (CI +0.16 to +1.15). This test is biased against H1 and is only an upper bound on the leak.
2. **The AI-silent lane is largely small PRs of some products.** AI-silent PRs have median churn 181 lines and 7
   files, against 331 and 11 for flagged PRs. Failure rises from 3.5% to 13.8% across size deciles.
   - The 18,371 smallest PRs fail 6.00%, 0.65pp below the AI-silent lane (CI −1.32 to −0.00).
   - Silent minus flagged: crude −3.31pp; with product × size-decile fixed effects −1.13pp (SE 0.44); with
     repository × product × size −1.17pp (SE 0.61); with product × reviewer-set × size −0.93pp (SE 0.57, repo clusters).
   - Caveat: `pr_files` is the final diff, so size is partly measured after review.
3. **H2 depends on the record lane's eligibility rule.** At c = 62% the lane takes 81% of the eligible pool
   (dep_fb ≥ 5), and the eligible pool fails 8.18%, above the population. So the lane is mostly "has history".
   - Ranking all PRs by dep_risk without the eligibility step: 5.01%, H2 supported (−1.64pp, CI −2.77 to −0.57).
   - In the AI-first subpopulation: eligibility-first record lane fails more than the AI-silent lane (+0.45pp, CI
     +0.04 to +0.88); without eligibility it fails less (−1.31pp, CI −2.61 to −0.16).
   - The builder's rule follows E5 and is the less flattering one for the record lane. It is defensible. But H2 is
     undecided, not evidence that the AI-silent lane matches the record lane.
   - Omitted from the builder summary: in the pre-registered unconditional secondary (all AI-reviewed test PRs),
     the record lane fails more than the AI-silent lane, +1.46pp (CI +0.77 to +2.19).
4. **H3 compares lanes of unequal size.** The fallback combined lane has 9,645 PRs against 18,371. The record lane at
   the same size fails 3.85% vs 4.02% (+0.18pp, CI −0.43 to +0.78). H3 is not evidence that the two signals combine
   well. Within owner and within repository H3 fails. The builder disclosed this.
5. **"Reviewed" includes reply-only review rows.** 4,226 review rows have an empty body, state COMMENTED, and only
   replies as inline comments (Devin 1,440, CodeRabbit 1,283, Cursor 644, Codex 339, claude[bot] 247). They are bot
   answers in human threads, not reviews, and they count as "reviewed and silent".
   - 78 of the 126 Devin discordant PRs have only such Devin rows in the window. Devin's per-product "supported"
     interval rests on them and on one O-silent PR.
   - Dropping reply-only rows: H1 unchanged (−1.26pp, CI −1.82 to −0.70); H4 has 177 pairs, 10/103 vs 7/74,
     +0.25pp (CI −9.2 to +10.7). Verdicts unchanged.
6. **H4 sign depends on product mix.** Devin contributes 125 S-silent-only PRs at 3.2% failure and 1 O-silent-only.
   Product-stratified (Mantel–Haenszel) difference: +4.1pp (CI −8.0 to +14.8), against pooled −2.6pp. Neither
   excludes 0. Effective number of repositories for the 284 discordant PRs: 18.0 (99 repos; PrefectHQ/prefect has 54).
7. **On label 'any', H4 is −8.6pp (CI −16.3 to +0.2).** That is near-significant in the direction opposite to H4. The
   builder's summary says 'any' gives the same verdicts, which is true, but omits this.
8. **Integration check is product-confounded and approximate.** Copilot makes up 9,835 of the 14,689 same-vendor
   flagged pairs. Per product the same-vendor shares range from 52% (Copilot) to 73% (Devin). Commit times are
   bracketed, not observed. The H4 re-run on "no commit after first flag" selects on post-flag behaviour, has 55
   pairs and cannot separate blindness from integration. I did not re-derive these shares.
9. **The 24h window is not cut at close.** 5.9% of in-window review rows come after close. Cutting at close: H1 =
   −1.42pp (CI −1.95 to −0.93). Not material.
10. **Record-score leakage (inherited from E5, minor).** Prior PRs' labels use all of their comments, including
    comments posted after the focal PR opened.
11. **No code bugs found.** The protocol log shows stage 1 (23:47:54Z) before labels were read, and later signal md5s
    match it. The log-check fix is cosmetic. Comment attribution via `pull_request_review_id` correctly assigns
    Copilot's inline comments, which are posted under the login "Copilot".

## Pre-registration fidelity, line by line

| Pre-registered item | Implementation | Status |
|---|---|---|
| Data: e4_features, clean_labels, fail_other primary, any/third secondary | as stated | OK |
| fail_other_nobot: drop failure items naming or quoting an AI reviewer; token list fixed and logged | regex in code, logged; 552 of 19,102 non-self items dropped; fail_other rebuilt from fail_items matches | OK. That the regex predates stage 2 cannot be verified without version history |
| Inline comments joined on pull_request_review_id; top-level only | join on review id, `in_reply_to_id` null | OK |
| Vendor and independent reviewer lists | exact match | OK |
| Exclude copilot-swe-agent, google-labs-jules, non-reviewer bots | not in the listed set | OK |
| Drop reviewer = author rows except Devin | case-insensitive; 365 dropped, 2,278 Devin kept | OK |
| Windows: 24h primary; before close secondary | [open, open+24h] not cut at close; [open, close] | OK (literal) |
| Reviewed / raised / silent / AI-silent | as defined; CHANGES_REQUESTED or ≥1 top-level inline in window | OK; reply-only rows count as reviewed (point 5) |
| Secondary: inline count, "no issues" phrases | phrases logged; explicit no-issue silent lane 6.14% | OK |
| Q1 population: closed, opened ≥ 2025-10-01, AI-reviewed in window, feedback on label | as stated | OK |
| (a) all AI-silent | as stated | OK |
| (b) best-record c share, E5 score, seeded ties | dep_risk, A = 2, eligibility (dep_fb ≥ 5) first, uniform seeded key | OK; eligibility step is a choice (point 3) |
| (c) combined, fallback to AI-silent with record below population median | correct reading: sizing to c returns all of (a); strict `<` median | OK; unequal size (point 4) |
| (d) random lane, seed 0 | as stated | OK |
| Repo-cluster bootstrap, 2,000 draws, seed 0 | multinomial weights, ratio of sums, same draws for differences | OK |
| Within owner and within repository, units ≥ 20 PRs | lanes formed inside units; owner clusters for owner | OK |
| Coverage and c by reviewer type | reported | OK |
| H1–H3 decision rules | CI excludes 0; H3 needs both | OK |
| Q2: S and ≥1 O in window, any period; O raised if any O raised | as stated; restricted to PRs with feedback | OK (feedback restriction is consistent with Study E) |
| H4 estimand, repo-cluster CI, per product | as stated; draws with an empty cell dropped and counted | OK |
| H5 LPM: reviewer FE, product FE, repo FE, repo-clustered SE | demeaning by repo, dummies, CR1 | OK (read only) |
| Informativeness: within-repo AUC own vs other, inverse-variance pooled | Mann–Whitney within repo; gemini excluded | OK (read only) |
| Integration: share with commit within 24h of flag; H4 re-run without post-flag commits | commit times bracketed by timeline order; bounds reported | OK; approximate, as disclosed |
| Report all configs, counts, protocol log, changes_after_test | present | OK |

## Leaks

- **Ordering leak (main one).** See point 1. The AI "raised something" signal is often produced after humans have
  engaged, and sometimes after the human failure report itself. A deployable lane must use only AI output that
  exists before human review. On that subpopulation the H1 effect is about 40% of the headline.
- **Echo of AI comments in labels.** The labels contain no `[bot]` authors. Dropping the 552 failure items that name
  or quote an AI reviewer leaves H1 unchanged (−1.25pp). Humans restating a bot's point in their own words cannot be
  detected.
- **Re-reviews.** Using only each reviewer's first review leaves H1 unchanged (−1.25pp, CI −1.79 to −0.75). So
  re-reviews are not the channel. The ordering effect comes from first reviews that arrive after human comments.
- **Populations and denominators.** All Q1 lanes are subsets of the same 29,449 PRs. Rates are among PRs with
  feedback. In the unconditional version, AI-silent PRs draw feedback slightly less often (44.2% vs 46.6%).
- **Repository dominance.** Effective number of repositories (inverse Herfindahl of PR shares): population 131,
  AI-silent lane 164, record lane 64.5, combined lane 79. Failure-weighted: 75, 51, 63, 41. The top repository
  (github/gh-aw) is 6.3% of the population, 3.7% of lane (a) and 10.1% of lane (b). Dropping the top 1, 5 or 10
  repositories gives H1 = −1.43, −1.38 and −1.50pp; all CIs exclude 0. H4 rests on about 18 effective repositories.
- **Multiplicity.** There are 6 configurations, each with about 10 verdicts. H1 holds in 5 of 6 (not on 'third'). H2 is
  supported only on 'third'. Nothing in Q2 is supported in any configuration. The builder's summary does not
  cherry-pick.

## Simpler explanations

- **Repository adoption of reviewers (Q1).** Does not explain H1. With repository fixed effects, silent minus flagged
  is −3.17pp, the same as crude (−3.31pp). Within repository H1 = −1.05pp. Adding repository × reviewer-set fixed
  effects: −3.18pp.
- **PR size and product (Q1).** Explain most of the silent-versus-flagged gap (point 2). Product × size cells leave
  −1.13pp of −3.31pp. A size-only lane matches or beats the AI-silent lane.
- **Reviewer type (Q1).** Same-vendor reviewers are silent on 42.6% of the PRs they review. Other reviewers are
  silent on about 80%. Within PRs that have a same-vendor reviewer, silent PRs fail 6.7% and flagged 10.4%; without
  one, 6.6% and 8.7%. By product: the gap is large for Copilot (6.9% vs 11.2%) and OpenAI_Codex (5.3% vs 9.1%), near 0
  for Claude_Code (6.7% vs 7.0%), and reversed for Devin (4.5% vs 2.6%).
- **Product mix (H4).** It flips the pooled sign (point 6). Pooled H4 is mostly a Devin-versus-rest contrast.
- **Integration (H4).** Integration would push H4 positive. The observed pooled H4 is negative, and same-vendor flags
  are followed by commits less often (54.8%) than other flags (58.9%, 63.6%), so integration does not explain H4.
  The commit shares are confounded by product and approximate, so this is weak evidence either way.
- **Reply-only rows (H4).** They inflate the S-silent cells (point 5). Without them H4 is +0.25pp.

## What may and may not be claimed

May claim:
1. Among 29,449 test-period agent PRs that a listed AI reviewer reviewed within 24h and that drew non-author
   feedback, PRs on which every AI reviewer raised nothing failed 6.65%, against 7.90% overall (−1.25pp, CI −1.79 to
   −0.74). This holds within owner and within repository, and on labels any and other_nobot. It does not hold on
   'third'.
2. Restricted to PRs an AI reviewed before any human spoke, the AI-silent lane still fails less than its population,
   but by only 0.49pp (CI −0.84 to −0.12).
3. At 62% coverage, the record lane (E5 rule) and the AI-silent lane cannot be told apart pooled (−0.47pp, CI −1.51
   to +0.61). Within repository the record lane fails more (+0.67pp).
4. AI-silent PRs with a better-than-median record fail 4.02% (n = 9,645). A record-only lane of the same size fails
   3.85%.
5. No evidence that a same-vendor reviewer's silent passes fail more often: H4 −2.6pp (CI −11.8 to +6.0, 284 pairs),
   H5 −0.016 (CI −0.049 to +0.017). The data cannot detect differences smaller than about 10pp in H4.
6. AI reviewers cover about 29% of test-period agent PRs with feedback.

May not claim:
1. That AI silence is a safe approval lane, or a lane as good as the record lane. Its advantage is small, mostly
   arises after humans engage, and is matched by a "small PRs" lane.
2. That the record lane beats AI silence, or the reverse. H2's sign depends on the eligibility rule and on the
   population.
3. That combining AI silence with the record improves on the record alone (H3 compares lanes of unequal size).
4. That same-vendor review is independent or unbiased. The test is underpowered, product mix flips its sign, and
   Devin's "reviews" on its own PRs are mostly thread replies.
5. Any per-product H4 result, including Devin's or Claude_Code's "supported" intervals.
6. That integration was ruled out or confirmed. The commit timing is approximate and product-confounded.
7. A causal effect of AI review on failure. Everything here is observational and exploratory, and Q2 has no prior
   period.

## Reproduction (scratch scripts)

Run from `/home/user/truth-quotient` with `nice python`, one at a time, in this order. The scripts are in
`/tmp/claude-0/s/069309310786/scratchpad/` and may be cleared. Each takes under 1 minute.

- `v_signals.py`: per-(PR, reviewer) signals for both windows, written before reading `aireview_lanes.py`.
- `v_analysis.py LABEL WINDOW`: Q1 lanes a–d pooled with repository bootstrap, the record lane with and without the
  eligibility step, H4 pooled, per product, without Devin, and Mantel–Haenszel by product. Run for
  `other 24h`, `any 24h`, `third 24h` and `other preclose`.
- `v_checks.py`: effective repositories, leave-top-repos-out, size and product fixed effects, the small-PR lane,
  first-review-only, cut at the first human failure item, window cut at close, and the H4 product-adjusted CI.
- `v_leak.py`, `v_leak2.py`: signals from AI activity before the first non-author human item; lanes in that
  subpopulation.
- `v_replyonly.py`: H1 and H4 without reply-only review rows.
- `v_fe_more.py`: further fixed-effect decompositions of the silent-versus-flagged gap.
