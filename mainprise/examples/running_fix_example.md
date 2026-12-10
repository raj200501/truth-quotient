# Running Fix: microsoft agent PRs, 2025-Q4 (replay)

> **REPLAY ON PUBLIC DATA WITH A SIMULATED HOLDOUT.** No organisation ran this lane or this audit. The merged agent PRs of the `microsoft` organisation in the public AIDev dataset (hao-li/AIDev), October to December 2025, are treated as if an AI-approval lane had admitted them. The 10% holdout uses fixed, published demo seeds, so it is verifiable but was never secret. `audit_fail` is a stand-in for a human audit: a failure reported in review by someone other than the PR's own account (the research label, read from comment text by the research pipeline, not by Mainprise). AIDev holds agent-authored PRs only, so reverts and fix-forwards written by humans are invisible and the `fail` label is a lower bound.

- **Period:** 2025-10-01 to 2026-01-01 (end exclusive)
- **Labels as of:** 2026-03-31
- **Produced by:** Mainprise 0.1.0 on 2026-12-10. Mainprise reads PR metadata only, casts no approvals and gates no merges.
- **Units:** escapes per 1,000 lane PRs, in the label or audit units named on each row. Intervals are 95%.

## Headline

| Outcome (units) | Lane PRs | Holdout share | Designated | Audited | Escapes found | Escapes per 1,000 lane PRs | 95% interval | Anytime-valid 95% upper bound |
|---|---|---|---|---|---|---|---|---|
| `fail`: label units: 30-day revert, fix-forward or red main after merge (metadata label, any author) | 1,368 | 10.0% | 131 | 131 | 3 | **22.9** | 4.7 to 65.5 (Clopper-Pearson) | 80.1 |
| `audit_fail`: audit units (stand-in): a failure reported in review by someone other than the PR's own account | 1,368 | 10.0% | 131 | 131 | 9 | **68.7** | 31.9 to 126.4 (Clopper-Pearson) | 151.8 |

- `fail`: the lane admitted 1,368 PRs. 131 were designated at random for a human audit and 131 have an outcome. 3 escapes were found: 22.9 per 1,000 lane PRs (95% interval 4.7 to 65.5), in label units: 30-day revert, fix-forward or red main after merge (metadata label, any author). Read at any time, the rate is below 80.1 per 1,000 with 95% confidence.
  - Across all 1,368 lane PRs, not only the holdout, the label fired on 17: 12.4 per 1,000 (95% interval 7.3 to 19.8). Outside the holdout nobody audits, so this counts only what production surfaced on its own.
- `audit_fail`: the lane admitted 1,368 PRs. 131 were designated at random for a human audit and 131 have an outcome. 9 escapes were found: 68.7 per 1,000 lane PRs (95% interval 31.9 to 126.4), in audit units (stand-in): a failure reported in review by someone other than the PR's own account. Read at any time, the rate is below 151.8 per 1,000 with 95% confidence.

## By period

`fail`, label units: 30-day revert, fix-forward or red main after merge (metadata label, any author):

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

The anytime-valid bound is a beta-binomial mixture confidence sequence (Robbins 1970; Howard et al. 2021), prior Beta(1, 19). It holds simultaneously at every audit, so the report may be read after every PR without inflating the error. It assumes a constant failure rate among audited PRs; audited stream (equal-probability holdout).

## In defect units (an assumption, not a measurement)

ASSUMPTION: the label's precision and recall, measured on 400 blind-annotated PRs from another sample, apply to this lane. Defect units = label rate x precision / recall.

- From: audit units (stand-in): a failure reported in review by someone other than the PR's own account.
- Precision 0.59 (0.52 to 0.67), recall 0.31 (0.24 to 0.40).
- Result: about **130.8 defects per 1,000 lane PRs** (95% simulation interval 62.7 to 251.7), with the uncertainty in the rate, the precision and the recall carried through.

## Lane vs reviewed control

No reviewed-control stream was supplied, so no comparison is shown.

## Escapes by approver inside the holdout

Counts inside the audited holdout only. A PR approved by two accounts counts for both. Small samples; no correction for comparing many accounts.

`fail`:

| Approver account | AI reviewer | Audited PRs | Escapes | Per 1,000 | 95% interval |
|---|---|---|---|---|---|
| (human approvers, pooled) | n/a | 116 | 3 | 25.9 | 5.4 to 73.7 |
| (no approval recorded) | n/a | 15 | 0 | 0.0 | 0.0 to 218.0 |

`audit_fail`:

| Approver account | AI reviewer | Audited PRs | Escapes | Per 1,000 | 95% interval |
|---|---|---|---|---|---|
| (human approvers, pooled) | n/a | 116 | 9 | 77.6 | 36.1 to 142.2 |
| (no approval recorded) | n/a | 15 | 0 | 0.0 | 0.0 to 218.0 |

## Approval ledger

Over 1,368 PRs (1,368 merged), from review states only:

| Merged PRs by approval | PRs | Share of merged |
|---|---|---|
| At least one human approval | 1,173 | 85.7% |
| AI approval, no human approval | 0 | 0.0% |
| AI review, no approval at all | 59 | 4.3% |
| No review recorded | 136 | 9.9% |

| AI reviewer account | PRs reviewed | Approvals | Changes requested | Sole approver of a merge |
|---|---|---|---|---|
| copilot-pull-request-reviewer[bot] | 679 | 0 | 0 | 0 |

_AI reviewer list is configurable; defaults are common review bots, given as examples only._

## Label quality

- The failure label is noisy. Against 400 blind-annotated agent PRs, the research label it follows had precision 0.59 (0.52 to 0.67) and recall 0.31 (0.24 to 0.40): roughly 4 in 10 flags are not defects, and about 7 in 10 defects are never flagged. Rates in label units are therefore not defect rates.
- The metadata label (30-day revert, fix-forward, red main) has not been validated on its own; it misses any failure nobody reverted or fixed within 30 days, and any fix that does not reference the PR.

## Drift

- `fail`: latest period 2025-12 0/39 audited vs 3/92 before; difference -32.6 per 1,000 (95% interval -91.5 to 59.6): not distinguishable from the earlier periods at this sample size.
- `audit_fail`: latest period 2025-12 1/39 audited vs 8/92 before; difference -61.3 per 1,000 (95% interval -139.6 to 52.9): not distinguishable from the earlier periods at this sample size.
- A pooled rate averages over time. A sudden change in an agent, a reviewer or a repository can raise escapes inside a period before the holdout has enough audits to show it.

## Verify the holdout

Each PR `owner/repo#N` is designated iff HMAC-SHA256(seed, `owner/repo#N`) / 2^256 < its share. The seed's SHA-256 is published before the period begins and the seed is revealed after it ends.

| Period | Share | Cap | Published commitment sha256(seed) |
|---|---|---|---|
| 2025-10 | 10.0% | none | `ef33909ae9f718873123c136c7d426187569e8c453031c194b64fab6f59487fa` |
| 2025-11 | 10.0% | none | `7bcfb4f62b3b118065395a3ab98a45fb33df0b6f9ee2da67c0fc63a8b699788f` |
| 2025-12 | 10.0% | none | `e257cdbe83c0d1903980bbea3ca31dbb824f8431ce4354c8d14ed4af0bcd169d` |

Probation: off.

Seeds revealed: yes. To re-derive every designation: `python -m mainprise designate --schedule schedule.json --seeds seeds.json --verify designations.jsonl`.

## What this report cannot claim

- It does not say the lane is safe, approved, or within any budget. It measures what the lane let through, in the units stated, with intervals.
- It counts only escapes that the audit or the label caught. Failures that neither caught are not in any number here, and label recall is low.
- Defect-unit figures rest on an assumption: that the label's precision and recall, measured elsewhere, hold for this lane.
- It does not compare approvers or agents causally. Lane and control PRs differ in more than their review, and per-approver counts are small.
- It does not judge any individual PR or person. Designation is random and says nothing about the PR.
- Mainprise never approved, blocked or merged anything here, and read no code or comment bodies; only PR titles, references, review states, timestamps and CI states.
- In this replay the lane is every merged agent PR of one organisation, not a real approver's lane; its numbers are not an approver's escape rate. In the data, 85.7% of these PRs had a human approval; the replay ignores that.
- Defect units are applied to the stand-in audit label because the 0.59 / 0.31 precision and recall were measured for that research label.
