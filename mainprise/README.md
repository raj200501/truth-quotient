# Mainprise (prototype)

Measures what an AI-approval lane lets through.

Many teams already run approval lanes in which agent PRs merge without a human: an AI reviewer's approval is enough,
or auto-merge follows an AI review. Nobody measures what those lanes let through without bias. Mainprise holds out a
verifiable random share of the lane's merged PRs for a human audit. Its recurring report, the **Running Fix**, gives
escaped failures per 1,000 lane PRs with intervals, always in stated label units.

## What it does
- **Verifiable holdout** (`holdout.py`). Before each period the organisation publishes `sha256(seed)`. PR
  `owner/repo#N` is designated for audit iff `HMAC-SHA256(seed, "owner/repo#N") / 2^256 < share`. After the period
  the seed is revealed and anyone can re-derive every designation, so nobody can pick which PRs get audited. The
  holdout supports per-period shares, a cap per period (the cap PRs with the smallest u are kept, and weights use the
  realised inclusion probability), and probation: a higher share for the first K PRs of a new agent product or a new
  repository.
- **Outcome label** (`labels.py`). Computed from metadata only. A merged PR counts as a failure if, within 30 days,
  any of these happens:
  - a revert names it (by PR reference, merge or commit SHA, or GitHub's `Revert "<title>"`);
  - a fix-forward names it (a later PR or commit whose title says fix or hotfix and references it);
  - main goes red on its merge commit (only when CI statuses are supplied).

  Backports and cherry-picks never count. Authorship tiers follow the research labels in Study E: `fail` (any
  author); `fail_other` (not the PR's own author); `fail_third` (also not a coding-agent account).
- **Estimates** (`estimate.py`):
  - Escapes per 1,000 lane PRs, with inverse-probability (Hajek) weights when shares differ.
  - Clopper-Pearson intervals for equal-probability samples, and Fay-Feuer intervals for weighted strata.
  - An anytime-valid upper bound: a beta-binomial mixture confidence sequence (Robbins 1970; Howard et al. 2021).
  - Lane vs human-reviewed control, using a Newcombe interval.
  - Escapes per approver account inside the holdout. Human approvers are pooled into one row.
  - An optional conversion to defect units, labelled as an assumption.
- **Approval ledger** (`ledger.py`). From review states only, it reports for each account:
  - whether the account is an AI reviewer (configurable list; the defaults are only examples);
  - its approvals and sole-approver merges;
  - the share of merges that only AI approved.
- **Running Fix** (`report.py`). Markdown. It covers:
  - the period, lane size, share, and the number of PRs designated and audited;
  - escapes, the rate per 1,000 with Clopper-Pearson and anytime-valid intervals, and the units;
  - the label's precision and recall caveat, a drift check, how to verify the holdout, and what the report cannot
    claim.
- **Fetcher** (`github.py`, optional). Read-only `gh api` GETs, with `per_page=100&page=N`. It scans bodies for
  references and then drops them.

## What it never does
- It never casts an approval, blocks a PR, or gates or performs a merge. The audit happens after the merge, on PRs
  the lane already admitted.
- It never reads code or comment bodies. It reads only PR titles, the references needed for the label, review
  states, accounts, timestamps and CI states.
- It never tells you a lane is safe or certified. The report generator refuses to emit that vocabulary. In this
  research (E14), no organisation could reach that standard for a 20% approver lane, so Mainprise reports measured
  escape rates with intervals instead.
- It never ranks people. Human approvers are pooled in the report.

## Quickstart
```bash
# 1. before the period: draw a seed, publish the commitment (keep seeds.json secret)
python -m mainprise commit-seed --period 2026-01 --seeds seeds.json --schedule schedule.json
#    schedule.json: {"periods": [{"id": "2026-01", "start": "2026-01-01T00:00:00Z", "end": "2026-02-01T00:00:00Z",
#                     "share": 0.10, "cap": null}], "probation": {"k": 50, "share": 0.5, "by": ["agent", "repo"]}}
# 2. fetch metadata (optional helper; or bring your own JSONL)
python -m mainprise.github --repo owner/name --since 2026-01-01 --out prs.jsonl --statuses statuses.jsonl
# 3. designate lane PRs (lane = merged with AI approval and no human approval, or a `lane` field per PR)
python -m mainprise designate --prs prs.jsonl --schedule schedule.json --seeds seeds.json \
    --lane-rule ai_only_approved --out designations.jsonl
# 4. label, ledger, report
python -m mainprise label  --prs prs.jsonl --statuses statuses.jsonl --as-of 2026-03-15 --out labels.jsonl
python -m mainprise ledger --prs prs.jsonl --out ledger.json
python -m mainprise report --designations designations.jsonl --labels labels.jsonl --audits audits.jsonl \
    --schedule schedule.json --seeds-revealed --ledger ledger.json --prs prs.jsonl --out running_fix.md
# anyone, after the seed is revealed:
python -m mainprise designate --schedule schedule.json --seeds seeds.json --verify designations.jsonl
```
`audits.jsonl` has one line per audited PR: `{"key": "owner/repo#N", "audited": true, "audit_fail": false}`.

The example in `examples/running_fix_example.md` was built by `examples/build_demo.py`. It is a replay on the
public AIDev data with a simulated 10% holdout. The script needs the gitignored `data/raw/aidev` and `data/cache/E`.

## Units
Every rate is **escapes per 1,000 lane PRs** in named units:
- **label units** (`fail`, `fail_other`, `fail_third`): what the metadata label caught;
- **audit units** (`audit_fail`): what the human auditor recorded;
- **defect units**: only through the optional conversion rate × precision ÷ recall. That conversion is an assumption,
  not a measurement.

The report never prints a rate without its units.

## Limits
- **The labels are noisy.** Study E's failure label, checked against 400 blind-annotated PRs, had precision 0.59
  (0.52–0.67) and recall 0.31 (0.24–0.40). The metadata label has not been validated on its own. It misses failures
  that nobody reverted or fixed within 30 days, and fixes that do not reference the PR.
- **Recent labels can still change.** Labels for PRs merged less than 30 days before the data were taken are
  incomplete, and the report says how many PRs this affects.
- **The anytime-valid bound assumes a constant failure rate.** It applies to the audited PRs. When shares differ by
  stratum, it describes the audited stream, not the reweighted lane.
- **The lane-vs-control comparison is descriptive.** Lanes select PRs, and labels that depend on someone noticing may
  fire less often where nobody looked.
- **Unaudited PRs are assumed to be missing at random.** The report adds a worst-case bound that counts every
  unaudited designated PR as an escape.
- **This is a prototype.** It has not been piloted with a buyer. The demo's audit verdict is a research stand-in, not
  a human audit.
