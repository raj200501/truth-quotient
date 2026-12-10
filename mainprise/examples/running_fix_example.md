# Running Fix: microsoft agent PRs, 2025-Q4 (replay)

> **REPLAY ON PUBLIC DATA WITH A SIMULATED HOLDOUT.** No organisation ran this lane or this audit. The merged agent PRs of the `microsoft` organisation in the public AIDev dataset (hao-li/AIDev), October to December 2025, are treated as if an AI-approval lane had admitted them. The 10% holdout uses fixed, published demo seeds, so it is verifiable but was never secret. `audit_fail` is a stand-in for a human audit: a failure reported in review by someone other than the PR's own account. `study_e_fail` is Study E's comment-based failure-report label (any non-bot account). Both were read from comment text by the research pipeline, not by Mainprise. AIDev holds agent-authored PRs only, so reverts and fix-forwards written by humans are invisible and the `fail` label is a lower bound. No CI statuses are available, so red main was not computed, and no main-branch commit list is available, so reverts pushed straight to main are not seen.

- **Period:** 2025-10-01 to 2026-01-01 (end exclusive)
- **Labels as of:** 2026-03-31
- **Produced by:** Mainprise 0.1.0 on 2026-12-10. Mainprise reads PR metadata only, casts no approvals and gates no merges.
- **Units:** escapes per 1,000 lane PRs, in the label or audit units named on each row. Intervals are 95%.

## Headline

| Outcome (units) | Lane PRs | Holdout share | Designated | Audited | Escapes found | Escapes per 1,000 lane PRs | 95% interval | Anytime-valid 95% upper bound |
|---|---|---|---|---|---|---|---|---|
| `fail`: label units: 30-day revert or fix-forward after merge (metadata label, any author; red main not computed: no CI state supplied for any merge commit; no main-branch commits supplied: reverts and fixes pushed straight to main not seen) | 1,368 | 10.0% | 131 | 131 | 3 | **22.9** | 4.7 to 65.5 (Clopper-Pearson) | 80.1 (lane) |
| `audit_fail`: audit units (stand-in): a failure reported in review by someone other than the PR's own account | 1,368 | 10.0% | 131 | 131 | 9 | **68.7** | 31.9 to 126.4 (Clopper-Pearson) | 151.8 (lane) |
| `study_e_fail`: research label units: a failure reported in review comments by any non-bot account (Study E's comment label) | 1,368 | 10.0% | 131 | 131 | 9 | **68.7** | 31.9 to 126.4 (Clopper-Pearson) | 151.8 (lane) |

- `fail`: the lane admitted 1,368 PRs. 131 were designated at random for a human audit and 131 have an outcome. 3 escapes were found: 22.9 per 1,000 lane PRs (95% interval 4.7 to 65.5), in label units: 30-day revert or fix-forward after merge (metadata label, any author; red main not computed: no CI state supplied for any merge commit; no main-branch commits supplied: reverts and fixes pushed straight to main not seen). Read at any time, the lane's rate is below 80.1 per 1,000 with 95% confidence, assuming a constant failure rate.
  - Across all 1,368 lane PRs, not only the holdout, the label fired on 17: 12.4 per 1,000 (95% interval 7.3 to 19.8). Outside the holdout nobody audits, so this counts only what production surfaced on its own.
- `audit_fail`: the lane admitted 1,368 PRs. 131 were designated at random for a human audit and 131 have an outcome. 9 escapes were found: 68.7 per 1,000 lane PRs (95% interval 31.9 to 126.4), in audit units (stand-in): a failure reported in review by someone other than the PR's own account. Read at any time, the lane's rate is below 151.8 per 1,000 with 95% confidence, assuming a constant failure rate.
- `study_e_fail`: the lane admitted 1,368 PRs. 131 were designated at random for a human audit and 131 have an outcome. 9 escapes were found: 68.7 per 1,000 lane PRs (95% interval 31.9 to 126.4), in research label units: a failure reported in review comments by any non-bot account (Study E's comment label). Read at any time, the lane's rate is below 151.8 per 1,000 with 95% confidence, assuming a constant failure rate.
  - Across all 1,368 lane PRs, not only the holdout, the label fired on 119: 87.0 per 1,000 (95% interval 72.6 to 103.2). Outside the holdout nobody audits, so this counts only what production surfaced on its own.

## By period

`fail`, label units: 30-day revert or fix-forward after merge (metadata label, any author; red main not computed: no CI state supplied for any merge commit; no main-branch commits supplied: reverts and fixes pushed straight to main not seen):

| Period | Share | Lane PRs | Designated | Audited | Escapes | Per 1,000 | 95% interval | Anytime-valid upper after period |
|---|---|---|---|---|---|---|---|---|
| 2025-10 | regular 10.0% | 520 | 57 | 57 | 1 | 17.5 | 0.4 to 93.9 (Clopper-Pearson) | 109.4 |
| 2025-11 | regular 10.0% | 427 | 35 | 35 | 2 | 57.1 | 7.0 to 191.6 (Clopper-Pearson) | 110.7 |
| 2025-12 | regular 10.0% | 421 | 39 | 39 | 0 | 0.0 | 0.0 to 90.3 (Clopper-Pearson) | 80.1 |

`audit_fail`, audit units (stand-in): a failure reported in review by someone other than the PR's own account:

| Period | Share | Lane PRs | Designated | Audited | Escapes | Per 1,000 | 95% interval | Anytime-valid upper after period |
|---|---|---|---|---|---|---|---|---|
| 2025-10 | regular 10.0% | 520 | 57 | 57 | 6 | 105.3 | 39.6 to 215.2 (Clopper-Pearson) | 261.4 |
| 2025-11 | regular 10.0% | 427 | 35 | 35 | 2 | 57.1 | 7.0 to 191.6 (Clopper-Pearson) | 198.1 |
| 2025-12 | regular 10.0% | 421 | 39 | 39 | 1 | 25.6 | 0.6 to 134.8 (Clopper-Pearson) | 151.8 |

`study_e_fail`, research label units: a failure reported in review comments by any non-bot account (Study E's comment label):

| Period | Share | Lane PRs | Designated | Audited | Escapes | Per 1,000 | 95% interval | Anytime-valid upper after period |
|---|---|---|---|---|---|---|---|---|
| 2025-10 | regular 10.0% | 520 | 57 | 57 | 6 | 105.3 | 39.6 to 215.2 (Clopper-Pearson) | 261.4 |
| 2025-11 | regular 10.0% | 427 | 35 | 35 | 2 | 57.1 | 7.0 to 191.6 (Clopper-Pearson) | 198.1 |
| 2025-12 | regular 10.0% | 421 | 39 | 39 | 1 | 25.6 | 0.6 to 134.8 (Clopper-Pearson) | 151.8 |

The anytime-valid bound is a beta-binomial mixture confidence sequence (Robbins 1970; Howard et al. 2021), prior Beta(1, 19). It holds simultaneously at every audit, so the report may be read after every PR without inflating the error. It assumes a constant failure rate over the stream. Scope: the lane; every lane PR had the same inclusion probability, so the audited PRs are a random sample of the lane and the bound applies to the lane's rate, assuming the failure rate is constant over the stream.

## In defect units (an assumption, not a measurement)

ASSUMPTION: the label's precision and recall, measured on another sample, apply to this lane. Defect units = label rate x precision / recall.

- From: research label units: a failure reported in review comments by any non-bot account (Study E's comment label).
- Defect unit: reported defects of any kind, as judged by the research annotator.
- Precision and recall were measured for Study E's comment-based failure-report label (a failure reported in review comments by any non-bot account; Study E fail_any): precision 0.59 (0.52 to 0.67), recall 0.31 (0.23 to 0.42), drawn jointly (correlation 0.30). Source: 400 closed agent PRs with human feedback (AIDev), stratified, annotated blind by one AI annotator without human adjudication; by agent the conversion ratio (precision / recall) runs from 1.3 to 3.5 (E14). Measured on closed PRs with human feedback; here it is applied to all lane PRs, 142 of which had no human feedback (an assumption).
- Result: about **133.5 per 1,000 lane PRs** in reported defects of any kind, as judged by the research annotator (95% simulation interval 56.7 to 257.5), with the uncertainty in the rate, the precision and the recall carried through.

## Lane vs reviewed control

No reviewed-control stream was supplied, so no comparison is shown.

## Escapes by approver inside the holdout

Counts inside the audited holdout only. Rates here are per 1,000 audited PRs, not reweighted to the lane, so they are not comparable with the headline's per-1,000-lane-PR rate when shares differ. A PR approved by two accounts counts for both. Human approvers are pooled; bots are never pooled with humans. Small samples; no correction for comparing many accounts.

`fail`:

| Approver account | Kind | Audited PRs | Escapes | Per 1,000 audited PRs (not reweighted) | 95% interval |
|---|---|---|---|---|---|
| (human approvers, pooled) | human (pooled) | 116 | 3 | 25.9 | 5.4 to 73.7 |
| (no approval recorded) | n/a | 15 | 0 | 0.0 | 0.0 to 218.0 |

`audit_fail`:

| Approver account | Kind | Audited PRs | Escapes | Per 1,000 audited PRs (not reweighted) | 95% interval |
|---|---|---|---|---|---|
| (human approvers, pooled) | human (pooled) | 116 | 9 | 77.6 | 36.1 to 142.2 |
| (no approval recorded) | n/a | 15 | 0 | 0.0 | 0.0 to 218.0 |

`study_e_fail`:

| Approver account | Kind | Audited PRs | Escapes | Per 1,000 audited PRs (not reweighted) | 95% interval |
|---|---|---|---|---|---|
| (human approvers, pooled) | human (pooled) | 116 | 9 | 77.6 | 36.1 to 142.2 |
| (no approval recorded) | n/a | 15 | 0 | 0.0 | 0.0 to 218.0 |

## Approval ledger

Over 1,368 PRs (1,368 merged), from review states only:

| Merged PRs by approval | PRs | Share of merged |
|---|---|---|
| At least one human approval | 1,173 | 85.7% |
| AI approval, no human approval | 0 | 0.0% |
| Bot approval, bot not on AI list (no human or listed AI approval) | 0 | 0.0% |
| AI review, no approval at all | 59 | 4.3% |
| Review by a bot not on AI list, no approval | 11 | 0.8% |
| No review by any account | 125 | 9.1% |

| AI reviewer account | PRs reviewed | Approvals | Changes requested | Sole approver of a merge |
|---|---|---|---|---|
| copilot-pull-request-reviewer[bot] | 679 | 0 | 0 | 0 |

_AI reviewer list is configurable; defaults are common review bots, given as examples only. Bots that approved merges but are not on the list are shown separately: classify them._

## Label quality

- Mainprise's metadata label (30-day revert, fix-forward; red main not computed here; no main-branch commits supplied, so reverts pushed straight to main are not seen) has not been validated on its own. It misses any failure nobody reverted or fixed within 30 days, and any fix that does not reference the PR. Rates in label units are not defect rates.
- The closest measured label is a different one: Study E's comment-based failure-report label (a failure reported in review comments by any non-bot account; Study E fail_any). Against 400 closed agent PRs with human feedback, annotated blind by one AI annotator without human adjudication, it had precision 0.59 (0.52 to 0.67) and recall 0.31 (0.23 to 0.42): roughly 4 in 10 of its flags were not defects, and about 7 in 10 defects were never flagged. By agent, the conversion ratio (precision / recall) ran from 1.3 to 3.5. Those figures describe that comment label, not this one.

## Drift

- `fail`: latest period 2025-12 0/39 audited vs 3/92 before; difference -32.6 per 1,000 audited PRs, not reweighted to the lane (95% interval -91.5 to 59.6): not distinguishable from the earlier periods at this sample size.
- `audit_fail`: latest period 2025-12 1/39 audited vs 8/92 before; difference -61.3 per 1,000 audited PRs, not reweighted to the lane (95% interval -139.6 to 52.9): not distinguishable from the earlier periods at this sample size.
- `study_e_fail`: latest period 2025-12 1/39 audited vs 8/92 before; difference -61.3 per 1,000 audited PRs, not reweighted to the lane (95% interval -139.6 to 52.9): not distinguishable from the earlier periods at this sample size.
- A pooled rate averages over time. A sudden change in an agent, a reviewer or a repository can raise escapes inside a period before the holdout has enough audits to show it.

## Verify the holdout

Each PR `owner/repo#N` is designated iff HMAC-SHA256(key, `owner/repo#N`) / 2^256 < its share, where the key is the period's 32-byte seed (or, if the period names a public beacon round, HMAC-SHA256(seed, the beacon value)). Before the period begins, the seed's SHA-256 and the period's configuration hash (share, cap, dates, probation rule, lane rule and AI reviewer list, beacon round) are published; the seed is revealed after it ends. The verifier re-derives every row from the schedule and the seed and compares it field by field.

| Period | Share | Cap | Beacon round | Seed commitment sha256(seed) | Configuration hash | Lane PRs |
|---|---|---|---|---|---|---|
| 2025-10 | 10.0% | none | none | `ef33909ae9f718873123c136c7d426187569e8c453031c194b64fab6f59487fa` | `2c96735220ea6a493bdefbf42d4e3e01ed40d5eabab2d405ec25ea839043e1e3` | 520 |
| 2025-11 | 10.0% | none | none | `7bcfb4f62b3b118065395a3ab98a45fb33df0b6f9ee2da67c0fc63a8b699788f` | `eca32867b0dae3953770eaad95659ffd7c07e2fc9a1230d588df25425918f9ce` | 427 |
| 2025-12 | 10.0% | none | none | `e257cdbe83c0d1903980bbea3ca31dbb824f8431ce4354c8d14ed4af0bcd169d` | `e6073fbbae7c69da14427a26546a38a7af12366c42fce2c4d0da040b16595478` | 421 |

Lane definition: no lane rule is committed in the schedule. The lane is every merged PR in the PR list (or its `lane` field), so which PRs belong to the lane was not fixed before the period.

Probation: off.

Periods without a beacon round: whoever holds the seed knows every designation in advance. If that is the audited organisation, it could steer PRs away from the audit (for example by delaying a merge into the next period). Commit-reveal stops choosing after the fact, not advance knowledge.

Seeds revealed: yes. To re-derive every designation: `python -m mainprise designate --schedule mainprise/examples/demo/schedule.json --seeds mainprise/examples/demo/seeds.json --verify mainprise/examples/demo/designations.jsonl --prs mainprise/examples/demo/lane_prs.jsonl --published mainprise/examples/demo/published.json`. Here the `--prs` file is the verifier's own list of the lane's PRs, enumerated independently (for example from GitHub with `python -m mainprise.github`); seeds.json holds the revealed seeds and published.json the configuration hashes published before each period. Without an independent `--prs`, lane membership and merge times are as reported by the organisation, and omitted PRs cannot be detected.

## What this report cannot claim

- It does not say the lane is acceptable or meets any budget. It measures what the lane let through, in the units stated, with intervals.
- It counts only escapes that the audit or the label caught. Failures that neither caught are not in any number here, and label recall is low.
- Any defect-unit figure rests on an assumption: that precision and recall measured for that label on another sample hold for this lane.
- It does not compare approvers or agents causally. Lane and control PRs differ in more than their review, and per-approver counts are small.
- It does not judge any individual PR or person. Designation is random and says nothing about the PR.
- Lane membership is self-reported unless it was checked against the platform.
- Mainprise never approved, blocked or merged anything here, and kept no code or comment bodies. It kept PR titles, the first line of main-branch commit messages, PR references and commit SHAs, review states, account logins, repository ids, timestamps, and CI status and check-run names and states. Its fetcher downloads PR bodies and commit messages, extracts PR references and SHAs, and drops the rest of the text.
- In this replay the lane is every merged agent PR of one organisation, not a real approver's lane; its numbers are not an approver's escape rate. In the data, 85.7% of these PRs had a human approval; the replay ignores that.
- `audit_fail` (author-aware) and `study_e_fail` (any author) agree on 1,368 of the 1,368 lane PRs here. Defect units are applied to `study_e_fail` only, because its precision and recall were measured for that label.
- The verification inputs are committed in mainprise/examples/demo/. The lane PR list there comes from the same replay; an independent check re-enumerates it from AIDev.
