# Ideation (round 1): historical

**Status (2026-12-10): historical.** These are the round-1 wedge proposals and their adversarial audits, written on
2026-12-09 under the project's old working name, Truth Quotient (TQ), and an earlier thesis. The brand is now
Mainprise. They are kept as a dated record. Changes since: small redactions of scratch paths and wording, a dated status banner
on each proposal, and inline brackets that mark figures later corrected or withdrawn.

- **Names.** The proposal names (Afterdone, Holdout, Afterproof, Greenfail, Counterfoil) are discarded candidates.
- **Numbers.** The figures they cite predate the E4 audit, E7b and E6b–E15, and several were later corrected or
  withdrawn. For example:
  - "Reliability is local" and "0.63 vs 0.45" (an agent's local record ranks agents in a fleet) did not survive audit.
    They came from one repository and a stale comparator; in a typical multi-agent repo the local record ranks failure
    reports at 0.55 [0.51, 0.58] (RESULTS.md E4 B).
  - The 0.51 owner warm start was replaced by 0.59–0.64 once the owner has 10–30+ feedback PRs (RESULTS.md E4).
  - The interim D8 figure (40% vs 25%, p≈0.09) became 40% vs 29%, exact p=0.008, in the pre-registered test (RESULTS.md D8).
  - Study F, described as "running", has finished: customer-service closing messages reach within-task AUC 0.65 in
    established domains and 0.55 in banking (RESULTS.md Study F).
  - E6's re-certifying controller did not hold its target by catching drift; it locked itself out (RESULTS.md E6).
- **Current sources.** Numbers: [`research/RESULTS.md`](../RESULTS.md), which is the source of truth for every number.
  Thesis: [`research/thesis/`](../thesis/).

| Path | What it is |
|---|---|
| `round1/<proposal>.md` | Eight wedge proposals (2026-12-09) |
| `round1/audits/<proposal>__<lens>.md` | Five adversarial audits per proposal (gp, seed, dd, buyer, incumbent). All five lenses are role-played by AI agents in this program, not real investors', buyers' or companies' views. Each ends with a machine-readable scorecard. |
| `synthesis/AUDIT_DIGEST.md` | Digest of the 40 audits |
