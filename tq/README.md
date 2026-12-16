# `tq` package

Python package. It keeps the project's earlier working name, Truth Quotient (TQ); the brand is now Mainprise. The
say-do score it implements was retired as a product (see [`docs/TQ_SPEC.md`](../docs/TQ_SPEC.md) and
[`research/RESULTS.md`](../research/RESULTS.md)). The code is kept because the studies use it.

| Modules | What they are |
|---|---|
| `schema`, `claims`, `lexicon`, `verify`, `score`, `adapters/`, `cli`, `__main__` | Say-do reference implementation (2026-12-09): extract an agent's claims from its trace, check them against the trace, score them |
| `receipts`, `merkle` | Executable receipts and content-addressed evidence inputs (prototype from the co-founder's evidence-budget work; see `research/studies/rare_event_assurance/` and `merkle_uncertainty/`) |
| `certify`, `verify_change`, `python_subset`, `optimality`, `optimize`, `review_context`, `lean/` | Co-founder's Lean verification work (see `research/studies/shortcut_certification/`, `change_verification/` and `operation_optimality/`) |
| `loop_idioms`, `lean/LoopIdioms.lean`, sliced mode in `python_subset` | `tq verify-change --sliced`: dependency slicing, located assumptions instead of refusals, Lean-proved loop and recursion idioms ([docs/SLICED_VERIFICATION.md](../docs/SLICED_VERIFICATION.md)) |
| `claimcheck/` | Claim Check (`tq claim-check`): runs the old and the new version of each changed Python function side by side in a sandbox and reports a reproduced counterexample, "no difference on N inputs" or "not checked" ([docs/CLAIM_CHECK.md](../docs/CLAIM_CHECK.md)) |
| `scope` | `tq scope`: what each change reads (slice hash), what reads it, and concurrent edits in other worktrees or upstream ([docs/SCOPE.md](../docs/SCOPE.md)) |
