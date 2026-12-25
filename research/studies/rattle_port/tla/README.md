# The Rattle crates, compiled to TLA+

*23-25 Dec 2026. Exploratory; not cited in RESULTS.md or the thesis.*

`rattle2tla.py` compiles the subset of Rattle that the crates in [`../rattle/`](../rattle/src/lib.rt) and
[`../posts/`](../posts/src/lib.rt) use to TLA+, contracts and specs included, and the
TLC model checker then runs each function on every small input. This is **bounded model checking, not a proof**, and it
is not Rattle's compiler: it says nothing about Rattle's generated code. It was written before Rattle's own toolchain had been
built here. That has since [proved both crates](../README.md#the-rattle-crate) for every input, with the invariants checked here.

## Result

Lists of up to 5 items from 0..3, `k` from 0 to 6 ([`check.log`](check.log)):

| Function | Inputs | States | No undefined operation | `ensures` | Returns |
|---|---|---|---|---|---|
| `top_k_prefix` (inputs that meet B) | 2,620 | 21,590 | holds | holds | holds |
| `meets_b` | 9,555 | 105,044 | holds | holds | holds |
| `top_k` | 9,555 | 382,092 | holds | holds | holds |

The same for `posts/`: lists of up to 4 posts with scores -1, 0 and 1 and IDs 0 and 1, `k` from 0 to 5.

| Function | Inputs | States | No undefined operation | `ensures` | Returns |
|---|---|---|---|---|---|
| `before` (pairs of posts) | 36 | 72 | holds | holds | holds |
| `top_k_prefix` (inputs that meet B) | 3,025 | 24,560 | holds | holds | holds |
| `meets_b` | 9,330 | 96,950 | holds | holds | holds |
| `top_k` | 9,330 | 329,715 | holds | holds | holds |

So on these inputs the code meets the contracts it states. The AnTT proofs in [`../antt/`](../antt/src/TopK.antt) are about the
mathematics, not about these loops.

## Loop invariants for the Rattle proof

A Rattle proof needs an invariant for each loop and a measure for each `while`. They are written in
[`../rattle/proofs/Invariants.antt`](../rattle/proofs/Invariants.antt), and a bad one is much cheaper to find here than in
AnTT. The `*_inductive` modules check them the way a proof has to use them: a loop starts from *every* state its invariant
allows, not only those the program reaches, and a call is known only by its contract.

On lists of up to 4 items from 0..2 and numbers up to 5, all five invariants hold on entry, are kept by every pass and
are enough for the contracts, and all four measures fall. None of the 19 parts can be left out: without it, something
fails. The first version had five more parts, which this showed were not needed.

Rattle's prover has since read the file. It refused one name, since `meets_b`'s loops can't see `k` itself, only `now.args.k`;
this compiler doesn't model which locals a loop can see. With that name changed, the invariants were enough for the proof. This
check is stricter than Rattle in one way: Rattle also remembers what was known before a loop of anything that the loop doesn't
change, such as `requires`, so some of the 19 parts may not be needed there.

The invariants of `posts/` pass the same checks on lists of up to 3 posts, and none of their 19 parts can be left out either.

## How the compiler is checked

- **Against rustc.** With its clauses removed each crate is plain Rust. Built with overflow checks, it gives the same
  result as the TLA+ modules on every input above. The inputs also agree: TLC runs `top_k_prefix` on exactly those that
  `meets_b`, as built by rustc, accepts.
- **Planted bugs.** 17 changes are each reported, by the property they should break: 12 in the code, one that drops
  "outranks the rest" from B, the same negative check as in AnTT, and 4 that make a contract false. For `posts/` there
  are 10. Two rewrites that change
  nothing pass.
- **Refusals.** Anything outside the subset is an error (`tests/test_rattle_tla.py`, which needs no Java).

## What the model says

- One variable per local, one step per statement. Calls are inlined, and the callee's `requires` is checked at the call.
- Rattle leaves overflow, subtraction below zero and an index past the end undefined and makes each a proof goal. Here
  each is a check before the step, and failing one is a fault. `&&` and `||` need their right side to be defined only when
  it runs.
- `sort_unstable` may leave any sorted permutation, as its contract says.
- `sort_unstable_by` promises less, and so does the model: some permutation, which is sorted by the comparison only if that is a
  total order. The closure's own `ensures` is checked for every pair of posts before the sort.
- `UMax` stands for 2^64 - 1. It is set just above the longest list, so overflow is within reach of the search.
- A `#[total]` function must return, assuming only that it keeps taking steps.
- `B`, `Sorted`, `Separated` and `Top` are compiled from each crate's `specs/Lib.antt`. `Perm`, `Pairwise`, `Mem`, `take`, `drop` and
  `min` are written by hand in [`RattlePrelude.tla`](RattlePrelude.tla).

Not modelled: memory, ownership and borrowing, running out of memory (which Rattle's `#[total]` allows too), and
integers other than `u64` and `usize`. A wrong contract that both the crate and its spec share would not be noticed.

## Run it

Needs Java, rustc and `tla2tools.jar` from TLA+ v1.7.4 (sha256
`936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88`; the file is not in the repository).

```sh
cd research/studies/rattle_port/tla
python rattle2tla.py ../rattle/src/lib.rt ../rattle/specs/Lib.antt \
    ../rattle/proofs/Invariants.antt generated                           # write the modules again
python rattle2tla.py ../posts/src/lib.rt ../posts/specs/Lib.antt \
    ../posts/proofs/Invariants.antt generated_posts
python check.py /path/to/tla2tools.jar --log check.log                         # about 4 minutes on 4 cores
```

## Next step

Compile more of Rattle: slices written in place, `match` on `Option`, `for` over ranges, and which locals a loop can see.
