# Proposal (co-founder track): evidence budgets for agent release claims

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

**Source:** co-founder anirudhs1010's research, merged in PR #1 (branch `codex/rare-event-assurance`). This file only
indexes that work for the round-1 audit. The authoritative text is in:
- `research/studies/rare_event_assurance/README.md`: experiments, results, candidate wedge and kill criteria.
- `research/landscape/13-evidence-budget-competitive-update.md`: competitive overlap.
- `tq/receipts.py`, `tq/merkle.py` and `research/studies/merkle_uncertainty/`: the receipt and freshness prototype.

**Candidate pitch, in the source's words:** "TQ helps engineering teams back agent release claims with current,
reproducible evidence—and decide where the next verification check is worth spending."

**Beachhead, as the source describes it:** an engineering platform approving agent-generated releases across multiple
repositories and harnesses. TQ would:
- attach evidence to narrowly scoped claims;
- invalidate that evidence when dependencies change;
- request additional checks under a budget;
- preserve random audits;
- display absolute rates, coverage and uncertainty by workflow.

**For auditors:** evaluate this as the proposal, using the source files above. Also judge how it combines with the
say-do findings in `research/RESULTS.md`, in particular:
- per-deployment track records and how fast they become informative (E2, E4);
- the triage value of track records (E3);
- the ceiling on AI review (D5);
- the finding that green tests are not done (D1).
