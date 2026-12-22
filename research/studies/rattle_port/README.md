# Rattle port of the top-k exact boundary (work in progress)

*Started 22 Dec 2026. Not cited anywhere yet.*

This folder tries the `tq certify` exact-boundary result (see `docs/LEAN_VERIFICATION.md`,
"Exact conditions") in Anthropic's Rattle, a Rust-like language whose contracts and proofs are
written in the AnTT proof checker.

| Part | Status |
|---|---|
| `antt/src/TopK.antt`: the exact-boundary theorem over any sorted permutation | Drafted; **not yet checked** by AnTT |
| `rattle/`: a crate with the shortcut, the guard and a guarded `top_k` | Draft; **not compiled** (no Rattle toolchain in this session) |

This README will be updated with the checker's verdict.
