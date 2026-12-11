# Mainprise: first prospective pilot

This is a proposed pilot brief and discovery guide. It records no customer commitments. The longer research protocol is [NEXT_EXPERIMENTS §2](../research/thesis/NEXT_EXPERIMENTS.md).

## Offer

Measure what an existing AI approval lane lets through over a 60-day shadow pilot. Mainprise provides the sampling configuration, audit queue, integrity checks and Running Fix report; the buyer supplies an audit owner and engineering review time. Proposed price: $10,000–15,000, unvalidated. The deliverable is an estimate with stated uncertainty and a record of audit cost and usefulness.

## Who to speak with first

Engineering leaders already running an AI approver with authority to merge without a human review. Start with the thesis's 5,000+ agent PRs a quarter hypothesis, but record actual lane volume separately. A high total PR count with almost no AI-only lane is not a qualified measurement pilot.

Ask for a recent example of the decision the buyer cannot make today. Identify the person responsible for review policy, the person who would do the audits and the budget owner. A positive reaction to a demo is not willingness to install or pay.

## Six interview questions

1. In the last 90 days, how many agent PRs merged, and how many had an AI approval with no human approval? How do you know those counts?
2. Describe the last defect that escaped this workflow. Who connected the incident, revert or follow-up fix to the original PR?
3. When did you last expand or restrict the lane? What evidence would have changed that decision?
4. Who can devote time to a random audit, and what would an audit displace? Can we time a few real examples?
5. How do you measure the lane today, and why is that insufficient? Would you build this internally?
6. If a read-only shadow pilot answered that decision, who could authorize it, from which budget and on what timeline? What would prevent paying the proposed fee?

Log the date, role, actual volume and source, current process, concrete pain, audit owner, procurement blocker, next agreed step and exact commitment. Separate observed facts from founder interpretation. Store identifiable interview notes inside the team's approved system; do not put them in a public demo.

## What would count as useful progress

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| Ten qualified conversations | Which problem and workflow recur | Product demand by itself |
| A named team agrees to provide a real lane and audit owner | Access and operational willingness | Willingness to pay |
| A signed paid pilot with an owner and start date | Purchase intent at that price | Successful installation or recurring value |
| A completed prospective audit and a documented policy decision | Feasibility and usefulness at one buyer | General effectiveness across customers |
| Paid continuation or a second independent buyer | Early evidence of repeatability | A large market or a moat |

These are internal milestones, not Neo admission requirements. Keep the existing thesis's three-paid-pilot kill criterion separate.

## Freeze before observing the period

- Lane rule and AI reviewer accounts, covered repositories and immutable repository IDs, period dates and inclusion criteria.
- Outcome definition, maturity window, missing-outcome handling, audit share, expected count and engineer-time budget.
- Sampling configuration hash and seed commitment, with a timestamped publication outside the lane owner's unilateral control.
- Seed custody: an independent holder, or a public beacon round specified in advance and published after the period. The lane owner holding a seed without a future beacon can predict selection.
- Human audit rubric and escalation path. Audit entries carry outcomes only; a missing audit remains missing, not a pass.
- Analysis and decision: estimate, interval, missingness, label disagreement, actual audit time and how the buyer will use the result. Do not choose a success threshold after seeing it.

The offline demo's public seed and 25% share illustrate mechanics. They are not a pilot configuration.

## Install and data boundary

Use a dedicated, fine-grained read-only GitHub token supplied by the buyer inside their own environment. Do not request write scopes or reuse a broad personal login token. Exact endpoint and permission requirements are in [mainprise/README.md](../mainprise/README.md#permissions). The helper uses GitHub CLI GET requests.

Persisted data includes titles, references, SHAs, account logins, repository IDs, timestamps, review states and CI names/states. Fetch responses can contain bodies temporarily; the helper extracts references and drops the remaining body text before writing. Therefore describe the install as metadata retention, not as never receiving text. Default ledger output now pools human reviewers; individual ledger or per-PR account exports require `--include-human-accounts`. Raw PR metadata still contains identities. Disclose this and keep raw exports inside the buyer's perimeter. See the [security packet](SECURITY.md) for data flow, token scope and operator controls. Retention, access controls and deletion must be agreed before install. There is no demonstrated SOC 2 report or external security audit.

Mainprise does not cast approvals, block PRs or perform merges. This pilot observes an existing workflow; it does not authorize expanding that workflow.

## Outcome quality is a deliverable

Use human adjudication as the pilot's reference. Review a defined sample independently, preserve disagreements and resolve them under a written rubric. If the planned 200-PR label check yields too few positive cases to estimate recall, report that limitation and design a labeled follow-up with appropriate sampling weights; do not silently treat zero observed false negatives as perfect recall. Study E's comment-label precision and recall do not validate Mainprise's different metadata label.

Record unresolved or unobserved outcomes, days since merge and whether each 30-day window has matured. A 60-day pilot cannot give every final-day PR a full 30-day follow-up; freeze an earlier inclusion cutoff or schedule a later final report. Record reverts or fixes missed by the metadata path.

## Deliverables and stopping conditions

| When | Deliverable | Decision |
|---|---|---|
| Before start | Named owners, signed scope, permissions review, frozen lane and sampling plan | Is there enough volume and audit capacity to proceed? |
| First week | Complete lane enumeration checked against platform records, sealed schedule and expected workload | Can the team operate the workflow? |
| During period | Audit queue, timed human verdicts, missingness and disagreement log | Is the planned audit actually being completed? |
| After outcome maturity | Reproducible report, selection verification, stated units/intervals and total audit time | Did this change a named buyer decision enough to justify paying again? |

Pause if lane enumeration is incomplete, seed custody permits advance steering, audit capacity disappears or labels cannot support the stated units. Return an incomplete result when necessary. A wide interval is a result, not grounds to change the sample after the fact.

## Outreach draft — not sent

“We’re building Mainprise for teams already merging AI-approved code without human review. It selects a verifiable random sample for audit and reports escaped failures with uncertainty. We have a working prototype and public-data replays, but have not run a customer pilot. I’d like to understand how you measure your lane today and whether an independent audit would change a review-policy decision. Would you be open to a 20-minute conversation with whoever owns that workflow?”
