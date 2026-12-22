# Mainprise pilot security packet

Prototype documentation, not a compliance report, legal agreement or completed security review.

## Deployment and authority

Mainprise is a customer-run Python CLI. Its optional fetcher executes read-only `gh api` GET requests under a
customer-supplied token. It performs no approvals, checks writes, branch changes or merges. Use a fine-grained
read-only token limited to the pilot repositories; scope, expiry and revocation remain operator responsibilities.

The offline walkthrough uses no credentials or runtime network calls. Installation downloads dependencies from
the configured package registry.

## Data flow

| Stage | Reads | Retains |
|---|---|---|
| Fetcher | PR/review/commit metadata responses, some containing bodies/messages | PR titles, first lines of main-branch commit messages, references/SHAs, logins, repo IDs, review states, timestamps and CI/check names/states. Bodies are scanned for references then dropped. |
| Sampler/verifier | Local metadata, schedules, commitments, seeds and optional beacon values | Designations and discrepancy reports |
| Labeler/auditor | Metadata and the buyer's audit process | Metadata labels and buyer-provided verdicts |
| Ledger/report | Local metadata and outcomes | Pooled human ledger by default; reports pool humans. Source files retain identities. |
| Delivery | Local customer-selected output | No application telemetry, model call or automatic upload to Mainprise is implemented; sharing is an operator action. |

Titles, references, identities and CI names may reveal sensitive information. No code/comment bodies retained
does not mean no personal or confidential data. Protect the raw inputs and independent lane export too.

## Identity controls

`ledger` pools human accounts unless `--include-human-accounts` is supplied. A per-PR `--approvers` export
also requires that flag. Individual bot accounts remain visible for classification. A PR with two humans
counts once in pooled reviewed/approved-PR counts; review events still count separately.

The in-process `approvers_by_pr` API returns identities for classification. Pooling a derived file is not
anonymisation of raw data or access control for callers who already have the source files.

## Permissions

Pull requests: read, with implied metadata access. Private-repo PR commit metadata may also require
Contents: read. Optional main-branch commit backfill needs Contents: read; that scope can read code even
though Mainprise does not request file contents. Optional CI labels require Commit statuses and Checks: read.
No approval, workflow or merge write scope is part of the measurement install.

See the [endpoint table](../mainprise/README.md#permissions). Confirm the exact mapping with the platform and
customer policy; do not widen scope silently after an endpoint denial.

## Secrets, retention and boundaries

Keep seeds secret until their period ends. Demo seeds are deliberately public and must never be used in a
pilot. Put tokens/seeds in customer-managed secret storage and keep raw outputs out of version control.

The prototype writes local files; it implements no automatic expiry, encryption at rest, managed backup,
access control, immutable outcome ledger or retention scheduler. The pilot operator supplies these controls
and records an agreed retention/deletion schedule. Do not claim automatic deletion or rotation.

Publish commitments/configuration hashes before each period. Use auditor-held seeds or a later public beacon
if the customer must not know designations. Verification checks the draw against supplied commitments and
lane inputs; it does not authenticate publication time, enumerate GitHub independently by itself, validate
audit verdicts or establish a complete defect count.

## Incident and exit

Pause collection and withhold affected estimates on an unexplained designation discrepancy. Preserve evidence,
follow the customer's incident process, revoke the token if needed and document corrections before restarting.
At exit, deliver buyer-owned exports through the agreed channel, revoke access and follow the agreed retention
schedule. Name responsible people and contractual obligations before installing.

There is no staffed incident SLA, SOC 2 report, penetration-test report or insurance claim in this packet.
Privacy/demo regressions and CI are implementation checks, not a security audit or research attestation.
