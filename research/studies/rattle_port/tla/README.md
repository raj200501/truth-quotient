# The draft Rattle crate, compiled to TLA+

*23 Dec 2026. Exploratory; not cited in RESULTS.md or the thesis.*

The draft crate in [`../rattle/`](../rattle/src/lib.rt) has never been built, because Rattle's own toolchain needs 32 GiB
of memory. `rattle2tla.py` compiles the subset of Rattle the crate uses to TLA+, contracts and specs included, and the
TLC model checker then runs each function on every small input. This is **bounded model checking, not a proof**, and it
is not Rattle's compiler: it says nothing about Rattle's generated code.

## Result

Lists of up to 5 items from 0..3, `k` from 0 to 6 ([`check.log`](check.log)):

| Function | Inputs | States | No undefined operation | `ensures` | Returns |
|---|---|---|---|---|---|
| `top_k_prefix` (inputs that meet B) | 2,620 | 21,590 | holds | holds | holds |
| `meets_b` | 9,555 | 105,044 | holds | holds | holds |
| `top_k` | 9,555 | 382,092 | holds | holds | holds |

So on these inputs the draft's code meets the contracts it states, which nothing had checked before. The AnTT proofs in
[`../antt/`](../antt/src/TopK.antt) are about the mathematics, not about these loops.

## Loop invariants for the Rattle proof

A Rattle proof needs an invariant for each loop and a measure for each `while`. They are written in
[`../rattle/proofs/Invariants.antt`](../rattle/proofs/Invariants.antt), and a bad one is much cheaper to find here than in
AnTT. The `*_inductive` modules check them the way a proof has to use them: a loop starts from *every* state its invariant
allows, not only those the program reaches, and a call is known only by its contract.

On lists of up to 4 items from 0..2 and numbers up to 5, all five invariants hold on entry, are kept by every pass and
are enough for the contracts, and all four measures fall. None of the 19 parts can be left out: without it, something
fails. The first version had five more parts, which this showed were not needed.

AnTT has not read that file, since its types come from Rattle's toolchain. Its header follows the examples in Rattle's
reference. `top_k_prefix` repeats its `requires` in its invariant, because Rattle says a loop keeps only what its
invariant says; if the prover keeps the `requires` anyway, that part can go.

## How the compiler is checked

- **Against rustc.** With its clauses removed the crate is plain Rust. Built with overflow checks, it gives the same
  result as the TLA+ modules on every input above. The inputs also agree: TLC runs `top_k_prefix` on exactly those that
  `meets_b`, as built by rustc, accepts.
- **Planted bugs.** 13 changes to the code or the spec are each reported, by the property they should break: 12 in the
  code, and one that drops "outranks the rest" from B, the same negative check as in AnTT. Two rewrites that change
  nothing pass.
- **Refusals.** Anything outside the subset is an error (`tests/test_rattle_tla.py`, which needs no Java).

## What the model says

- One variable per local, one step per statement. Calls are inlined, and the callee's `requires` is checked at the call.
- Rattle leaves overflow, subtraction below zero and an index past the end undefined and makes each a proof goal. Here
  each is a check before the step, and failing one is a fault. `&&` and `||` need their right side to be defined only when
  it runs.
- `sort_unstable` may leave any sorted permutation, as its contract says.
- `UMax` stands for 2^64 - 1. It is set just above the longest list, so overflow is within reach of the search.
- A `#[total]` function must return, assuming only that it keeps taking steps.
- `B`, `Sorted` and `Separated` are compiled from `../rattle/specs/Lib.antt`. `Perm`, `Pairwise`, `Mem`, `take` and `drop` are
  written by hand in [`RattlePrelude.tla`](RattlePrelude.tla).

Not modelled: memory, ownership and borrowing, running out of memory (which Rattle's `#[total]` allows too), and
integers other than `u64` and `usize`. A wrong contract that both the crate and its spec share would not be noticed.

## Run it

Needs Java, rustc and `tla2tools.jar` from TLA+ v1.7.4 (sha256
`936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88`; the file is not in the repository).

```sh
cd research/studies/rattle_port/tla
python rattle2tla.py ../rattle/src/lib.rt ../rattle/specs/Lib.antt \
    ../rattle/proofs/Invariants.antt generated                           # write the modules again
python check.py /path/to/tla2tools.jar --log check.log                         # about 75 seconds on 4 cores
```

## Next steps

1. Build the crate with Rattle's toolchain on a machine with 32 GiB, with these invariants, and see which goals its
   tactic leaves open.
2. Compile more of Rattle: slices written in place, `match` on `Option`, `for` over ranges.
