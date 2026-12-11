# Mainprise (prototype)

Measures what an AI-approval lane lets through.

Many teams already run approval lanes in which agent PRs merge without a human: an AI reviewer's approval is enough,
or auto-merge follows an AI review. In searches of 9–10 Dec 2026 we found no product that measures what those lanes
let through with a random holdout run by someone other than the lane owner (searches cannot prove absence). Mainprise
holds out a verifiable random share of the lane's merged PRs for a human audit. Its recurring report, the **Running
Fix**, gives escaped failures per 1,000 lane PRs with intervals, always in stated units (label, audit or, on
request, defect units).

## What it does
- **Verifiable holdout** (`holdout.py`).
  - Before each period, two values are published: `sha256(seed)` and the period's configuration hash. The hash covers
    the period's dates, share, cap, probation rule, lane definition (lane rule and AI reviewer list) and optional
    beacon round, and the seed commitment. Seeds are exactly 32 bytes.
  - PR `owner/repo#N` is designated for audit iff `HMAC-SHA256(seed, "owner/repo#N") / 2^256 < share`. With a public
    beacon round, the HMAC key is `HMAC-SHA256(seed, beacon value)`, so nobody knows any designation until the beacon
    is published.
  - After the period the seed is revealed. A verifier re-derives every row from the lane PR list, the schedule and the
    seeds, and compares each field: period, stratum, share, u, designated, inclusion probability, cap flag.
  - The holdout supports a share per period, a cap per period (the cap PRs with the smallest u are kept), and
    probation: a higher share for the first K PRs of a new agent product or a new repository.
  - A seed may not be reused across periods. A PR listed twice is an error. Keys are canonical (lower case, no `.git`).
- **Outcome label** (`labels.py`). Computed from metadata only. A merged PR counts as a failure if, within 30 days,
  any of these happens:
  - a revert names it (by PR reference, merge or commit SHA, or GitHub's `Revert "<title>"`);
  - a fix-forward names it (a later PR or commit whose title says fix or hotfix and references it);
  - main goes red on its merge commit (only when CI statuses give a state for a merge commit; otherwise the units say
    so). Without a main-branch commit list (`--commits`), reverts pushed straight to main are not seen, and the units
    say that too.

  Backports and cherry-picks never count. Authorship tiers are analogous to Study E's, not the same: `fail` (any
  author); `fail_other` (not the PR's own author); `fail_third` (also not a coding-agent account). Study E's third
  tier drops comments that address an agent; Mainprise has no comment text, so it drops evidence written by agent
  accounts.
- **Estimates** (`estimate.py`):
  - Escapes per 1,000 lane PRs, with inverse-probability (Hajek) weights when shares differ.
  - Clopper-Pearson intervals for equal-probability samples, and Fay-Feuer intervals for weighted strata.
  - An anytime-valid upper bound, valid at every audit at once. Which bound is used depends on the design:
    - every lane PR had the same inclusion probability: a beta-binomial mixture confidence sequence on the audited
      PRs (Robbins 1970; Howard et al. 2021). It bounds the lane's rate if the rate is constant over time.
    - probabilities differ but were fixed in advance (probation, different period shares): a design-based weighted
      confidence sequence over all lane PRs. It uses only the randomness of the holdout draw, so it needs no
      constant-rate assumption. Its coverage is checked by simulation in the tests.
    - a cap was binding: the bound covers the audited PRs only, and the report says it is not a bound on the lane.
    - designated PRs with no outcome yet: the weighted bound counts them as escapes. The equal-probability bound
      leaves them out, and the report gives the worst case with all of them counted as escapes.
    - lane PRs in a period with share 0 (an audit pause) are not covered by any bound, and the report says how many.
  - Lane vs human-reviewed control on a label both groups have (`--control-outcome`, default `fail`), using a
    Newcombe interval.
  - Escapes per approver account inside the holdout, per 1,000 audited PRs (not reweighted to the lane). Human
    approvers are pooled into one row. Bots are never pooled with humans.
  - Defect units: off by default. See [Units](#units).
- **Approval ledger** (`ledger.py`). From review states only, it reports for each account:
  - whether the account is an AI reviewer (configurable list; the defaults are only examples);
  - its approvals and sole-approver merges;
  - merges by approval type. Approvals by a bot that is not on the AI list get their own row, never "no review", and
    the ledger lists those bots so you can classify them.
- **Running Fix** (`report.py`). Markdown. It covers:
  - the period, lane size, share, and the number of PRs designated and audited;
  - escapes, the rate per 1,000 with its interval and anytime-valid bound, and the units;
  - lane PRs in periods or strata with no audited PR, which the rate extrapolates to;
  - the label's precision and recall caveat, a drift check, how to verify the holdout, and what the report cannot
    claim.
- **Fetcher** (`github.py`, optional). Read-only `gh api` GETs, with `per_page=100&page=N`. See
  [Permissions](#permissions).

## What it never does
- It never casts an approval, blocks a PR, or gates or performs a merge. The audit happens after the merge, on PRs
  the lane already admitted.
- It never keeps code or comment bodies. It keeps only these: PR titles; the first line of each main-branch commit
  message (with `--commits`); PR references and commit SHAs; review states; account logins of PR authors, reviewers
  and commit authors; repository ids; timestamps; and CI status context names, check-run names and their states. The
  fetcher downloads PR bodies and commit messages, extracts references, and drops the rest of the text.
- It never says a lane meets a budget. In this research (E14, an exploratory replay), stand-in approver lanes covering
  20% of PRs could not be shown to stay under a budget of 5 escapes per 1,000 of the organisation's agent PRs in label units (about
  25–28 per 1,000 lane PRs) in any of 32 organisations, with a holdout of 10% or less. With holdouts of up to 50%,
  some could (medians over audit draws): 1–2 organisations with the lane's failure rate taken among its PRs with human feedback, as registered,
  and 6.5–8.5 with it taken over all lane PRs. The stand-ins were not real approvers. So Mainprise reports measured
  escape rates with intervals instead.
- Its reports never rank people: human approvers are pooled. The ledger file (`ledger.json`), which stays inside the
  buyer's perimeter, still lists approvals per account, human logins included and sorted by approvals; pooling or
  hashing human logins there is a planned change before a first install
  ([NEXT_EXPERIMENTS.md](../research/thesis/NEXT_EXPERIMENTS.md) §2.6).

Vocabulary guard: the report generator refuses to emit any word that starts with "certif". In text you supply (lane
name, banner, notes), it also replaces these whole words with `[term not used]`: words starting with "certif" or
"guarant", the words "safe", "safety" and "safely", and the phrase "within budget" (also "within the budget", "within
its budget"). It does not catch other wording. The rest of that text is your responsibility.

## Offline reviewer demo

```sh
python -m pip install -e ".[mainprise]"
mainprise demo
```

Open `data/cache/mainprise/reviewer-demo/index.html` to see the computed estimate, interval, audit verdicts and
links to every input. The same production selection, estimation and report functions are used. No credentials,
network, public research caches or Lean are needed. This is a **synthetic fixture**, separate from the public-data
replay below; every PR, approval and verdict is authored. It demonstrates the workflow, not customer traction.

The command also rechecks the saved selection and shows that flipping a designation or omitting a lane PR is
detected. Read `verification.json` for the actual discrepancies. Its scope is selection integrity, not verdict
accuracy or completeness of real platform data. The audit queue starts with missing outcomes; missing is not a pass.

Use `mainprise demo --output <new-directory>` to repeat it. Existing output is never overwritten.
The module form is `python -m mainprise demo`. The fixed public demo seed must never be used for a real audit.

## Install
```bash
pip install -e ".[mainprise]"      # from the repository root; needs numpy and scipy
```

## Quickstart
```bash
# 1. before the period: write the schedule, then draw a seed. commit-seed writes the seed commitment and the
#    configuration hash into schedule.json and records the hash in published.json. Publish both values now.
#    Keep seeds.json secret until the period ends.
#    The lane rule and the AI reviewer list are part of the configuration hash, so they are fixed before the period.
cat > schedule.json <<'EOF'
{"periods": [{"id": "2026-01", "start": "2026-01-01T00:00:00Z", "end": "2026-02-01T00:00:00Z",
              "share": 0.10, "cap": null}],
 "probation": {"k": 50, "share": 0.5, "by": ["agent", "repo"], "established": {}},
 "lane": {"rule": "ai_only_approved", "ai_reviewers": ["coderabbitai[bot]", "copilot-pull-request-reviewer[bot]"]}}
EOF
python -m mainprise commit-seed --period 2026-01 --seeds seeds.json --schedule schedule.json \
    --published published.json

# 2. after the period: fetch metadata (optional helper; or bring your own JSONL). The helper calls the `gh` CLI.
#    Give it a fine-grained, read-only token with the permissions in the Permissions table, not a `gh auth login`
#    session (whose default token can also write):
export GH_TOKEN="your-fine-grained-read-only-token"
python -m mainprise.github --repo owner/name --since 2026-01-01 --out prs.jsonl \
    --commits commits.jsonl --statuses statuses.jsonl

# 3. designate lane PRs (the lane rule and AI reviewer list come from the schedule: here, merged with an AI
#    approval and no human approval)
python -m mainprise designate --prs prs.jsonl --schedule schedule.json --seeds seeds.json \
    --out designations.jsonl

# 4. a human audits the designated PRs and writes audits.jsonl, one line per audited PR:
#    {"key": "owner/repo#N", "audited": true, "audit_fail": false}
#    The audits file carries outcomes only. A record that sets a designation field (designated, share, stratum, ...)
#    is refused, and records for PRs that were not designated are not counted.

# 5. label, ledger, report
python -m mainprise label  --prs prs.jsonl --commits commits.jsonl --statuses statuses.jsonl \
    --as-of 2026-03-15 --out labels.jsonl
python -m mainprise ledger --prs prs.jsonl --out ledger.json
python -m mainprise report --designations designations.jsonl --labels labels.jsonl --audits audits.jsonl \
    --schedule schedule.json --seeds-revealed --ledger ledger.json --prs prs.jsonl --as-of 2026-03-15 \
    --out running_fix.md

# 6. anyone, after the seed is revealed: enumerate the lane independently, then re-derive every designation
python -m mainprise.github --repo owner/name --since 2026-01-01 --out verifier_prs.jsonl
python -m mainprise designate --schedule schedule.json --seeds seeds.json --verify designations.jsonl \
    --prs verifier_prs.jsonl --published published.json
```
The Running Fix prints this command with the file names it was built from (`report --verify-command` overrides it).
The verifier prints `{"verified": true, ...}` or lists each discrepancy and exits with status 1. It catches a PR
that is missing from the file, a PR that was quietly un-designated, a changed share, stratum, period or cap flag, a
non-canonical key, a duplicate row, a schedule that differs from the published configuration hash, a period that is
in `published.json` but missing from the schedule, and a lane PR merged in a gap between scheduled periods. Without
`--prs` it refuses to run, unless you pass `--lane-from-file`; then lane membership and merge times are taken from the
file, and omitted PRs cannot be detected. A lane digest written by the organisation after the period would not help:
an omission changes it too.

Who holds the seed matters. If the audited organisation holds it and the period names no beacon round, the
organisation knows every designation in advance. It could then steer a PR away from the audit, for example by delaying
its merge into the next period. Commit-reveal stops choosing after the fact, not advance knowledge. To stop advance
knowledge, name a public beacon round in the schedule (`"beacon": "drand:quicknet:round N"`, a round published after
the period ends) and pass its value with `--beacons`, or let the auditor hold the seed.

The schedule's probation rule and lane definition are shared by all periods and are covered by every period's hash.
To change either, start a new schedule.

## Permissions
The fetcher calls `gh api` with GET requests only. It never writes to GitHub. With a fine-grained token, it needs
read access only (check the names against GitHub's current documentation):

| Flag | Endpoints | Fine-grained permission |
|---|---|---|
| (always) | `pulls`, `pulls/N/reviews`, `pulls/N/commits` | Pull requests: read (Metadata: read is implied). On private repositories GitHub may also ask for Contents: read for `pulls/N/commits`. |
| `--commits` | `commits?sha=<branch>` | Contents: read. This is a code-read permission on private repositories. Only commit messages are fetched, not file contents. |
| `--statuses` | `commits/<sha>/statuses`, `commits/<sha>/check-runs` | Commit statuses: read; Checks: read |

PR bodies, commit messages and review bodies arrive with these responses. The fetcher extracts PR references and
SHAs from bodies and commit messages, keeps the first line of commit messages as a title, and drops the rest before
writing anything. Review bodies are dropped on arrival. If you cannot grant Contents: read, leave out `--commits`:
reverts pushed straight to the main branch are then not seen.

## Example
`examples/running_fix_example.md` was built by `examples/build_demo.py`. It is a replay on the public AIDev data with
a simulated 10% holdout. The script needs the gitignored `data/raw/aidev` and `data/cache/E`. Its verification inputs
are committed in `examples/demo/` (fixed public demo seeds, the sealed schedule, the published hashes, the lane PR
list and the designations: PR keys, merge times, agent product names and u values only). From the repository root:
```bash
python -m mainprise designate --schedule mainprise/examples/demo/schedule.json \
    --seeds mainprise/examples/demo/seeds.json --verify mainprise/examples/demo/designations.jsonl \
    --prs mainprise/examples/demo/lane_prs.jsonl --published mainprise/examples/demo/published.json
```

## Units
Every rate is **escapes per 1,000 lane PRs** in named units:
- **label units** (`fail`, `fail_other`, `fail_third`): what the metadata label caught;
- **audit units** (`audit_fail`): what the human auditor recorded;
- **defect units**: only if you ask for them, with `--defect-for <outcome> --defect-validation <file.json>`. The file
  gives that outcome's own precision and recall as `[point, lo, hi]`, their source, and the defect unit they count
  (for example, "reported defects of any kind"). It may also name the outcome it was measured for (`"outcome"`); if
  it does, that must match `--defect-for`. The report prints the source and the unit. The conversion is rate ×
  precision ÷ recall, with all three uncertainties carried through by simulation. The rate is drawn so that it keeps
  its own reported interval. It is an assumption, not a measurement. It is refused for `audit_fail` (a human audit is
  the reference, not a noisy proxy). For the metadata labels (`fail`, `fail_other`, `fail_third`, ...) it needs
  figures you measured for that label yourself. Figures within 0.02 of Study E's, or a source that cites Study E, are
  refused for them: Study E's figures belong to a different label.

The report never prints a rate without its units.

## Limits
- **The labels are noisy.** The metadata label has not been validated on its own. It misses failures that nobody
  reverted or fixed within 30 days, and fixes that do not reference the PR. The closest measured label is a different
  one: Study E's comment-based failure-report label. Against 400 closed agent PRs with human feedback, annotated by
  one AI annotator without human adjudication, it had precision 0.59 (0.52–0.67) and recall 0.31 (0.24–0.40) (E14
  X2). By agent, the ratio of the two ran from 1.3 to 3.5.
- **Recent labels can still change.** Labels for PRs merged less than 30 days before the data were taken are
  incomplete, and the report says how many PRs this affects.
- **The anytime-valid bounds have conditions.** The equal-probability bound assumes a constant failure rate, and it
  leaves out designated PRs with no outcome yet (the report gives the worst case). The weighted bound needs inclusion
  probabilities fixed before each PR entered the lane, and it is wider. With a binding cap there is no lane bound.
  Lane PRs in periods with share 0 are not covered.
- **Lane membership is self-reported** unless a verifier enumerates the lane from the platform.
- **The lane-vs-control comparison is descriptive.** Lanes select PRs, and labels that depend on someone noticing may
  fire less often where nobody looked.
- **Unaudited PRs are assumed to be missing at random.** The report adds a worst-case bound that counts every
  unaudited designated PR as an escape.
- **Renamed repositories.** A PR's key uses the repository name at merge time, as recorded in the designation file.
  The fetcher records the repository id (`repo_id`), and `designate` copies it into each row. When the verifier's PR
  list carries `repo_id` too, the verifier matches a renamed repository by its id and lists the rename in its output
  (`renamed_repositories_matched_by_repo_id`). Check that each listed rename is real: the old name should redirect to
  the repository.
- **This is a prototype.** It has not been piloted with a buyer. The demo's audit verdict is a research stand-in, not
  a human audit.
