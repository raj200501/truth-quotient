# Proposal (co-founder track): Lean-checked shortcut certification

**Status (2026-12-10): historical round-1 proposal (2026-12-09)**, written under the old working name Truth Quotient
and an earlier thesis. Some figures below were later corrected or withdrawn; see the
[ideation README](../README.md). Current numbers: [`research/RESULTS.md`](../../RESULTS.md).

**Source:** co-founder anirudhs1010's work, merged in PR #1. This file only indexes it for the round-1 audit. The
authoritative text is in:
- `research/studies/shortcut_certification/`, `research/studies/change_verification/` and
  `research/studies/operation_optimality/README.md` (at the time of writing, the top section of `README.md`);
- `tq/certify.py`, `tq/lean/` and `tests/test_certify.py`;
- `research/studies/shortcut_certification/results/`: the top-k and sort-prefix reports and `Proof.lean` files.

**What it does, per the README:** it searches a small library of conditions under which an optimization shortcut equals
the reference, e.g. taking a prefix instead of sorting the whole list. It then:
1. falsifies candidates on exhaustive small inputs;
2. emits Lean theorems for the survivors;
3. checks them with Lean 4.19 under an axiom allowlist;
4. measures workload coverage and native speedups separately.

**Commercial framing is not yet written in the source.** Auditors should judge it as a potential company or wedge, for
example certifying optimizations or refactors that agents propose:
- what buyer would pay, and for what;
- how it relates to the say-do research in `research/RESULTS.md`;
- whether it could combine with the other proposals in this folder.
