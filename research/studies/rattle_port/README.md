# Rattle port of the top-k exact boundary

*22 Dec 2026. Exploratory; not cited in RESULTS.md or the thesis.*

This folder tries the `tq certify` exact-boundary result (`docs/LEAN_VERIFICATION.md`,
"Exact conditions") in [Rattle](https://github.com/anthropics/rattle), Anthropic's Rust-like
research language whose contracts and proofs are written in the AnTT proof checker. Both are research
previews: Anthropic says that AnTT and Rattle both have known holes and should not be used for
production, that Rattle is not security audited, and that neither is maintained.

## What was checked

| Part | Status |
|---|---|
| `antt/src/TopK.antt` | **Checked by AnTT**: 12 declarations admitted, 0 rejected, no holes, with a fresh cache; `exact` rechecked by AnTT's slow kernel (`passed`, axioms: none); 108 of the 1,348 items `exact` rests on were answered by AnTT's native `nat` extension |
| `antt/src/PostOrder.antt` | **Checked by AnTT**: 10 declarations admitted; `exact-posts` rechecked by the slow kernel (`passed`, axioms: none); 162 of its 1,688 items answered by the `nat` extension |
| `rattle/` | **Draft, not compiled by Rattle.** No Rattle toolchain was available |
| `tla/` | **Model-checked by TLC, on small inputs only** (23 Dec): the draft crate compiled to TLA+ meets its contracts on every list of up to 5 items from 0..3 with `k` up to 6, and the loop invariants for its proof hold on small states ([`tla/README.md`](tla/README.md)) |

Answers from the native extension are trusted code outside AnTT's kernel. The Lean track's own acceptance rule
rejects trusted native decision procedures ([`docs/LEAN_VERIFICATION.md`](../../../docs/LEAN_VERIFICATION.md)), so by
that rule these two checks would not count as kernel-checked; they are cross-checks of the Lean result, nothing more.

AnTT was built from `anthropics/rattle` at commit `3237c1496bb7566637d2bacf51c67d8c984d4e56` (17 Dec 2026). To repeat the check:

```bash
research/studies/rattle_port/antt/check.sh /path/to/rattle/antt
```

`antt/check.log` holds the last run's verdict lines.

## The theorem

Rattle's `sort_unstable` does not commit to one sort function. Its contract says only that the
new slice is a permutation of the old one and is sorted. So the reference here is **any** sorted
permutation `s` of the input `xs`, and the theorem is stated for any order `le` that is
reflexive and antisymmetric, takes values that are propositions, on a type that is a set:

```
exact : Perm xs s → Sorted s → (take k s ≡ take k xs) ↔ B xs k
B xs k = Sorted (take k xs) × Separated (take k xs) (drop k xs)
```

That is condition B of `tq certify` ("the first k are sorted and outrank the rest"), now proved
exact against every sorted order rather than one sort function. Other declarations:

- `necessary` and `sufficient`: the two directions.
- `starts-with`: a sorted permutation of `p ++ t`, with `p` sorted and before `t`, begins with
  `p`. This is the core of sufficiency.
- `unique`: sorted permutations are equal (the case `t = []`), so "the" sorted order is well
  defined.

The proof does not use transitivity of the order. The Lean version (`tq/lean/TopK.lean`) fixes
one sort (`mergeSort` on score and ID) and proves the same boundary for it.

A negative check: with the "outranks the tail" half removed from `B`, AnTT rejects `necessary`,
`sufficient` and `exact` (exit 1).

## The order of real posts

`antt/src/PostOrder.antt` instantiates the theorem with the order `tq` uses: a post is a
(score, ID) pair of an integer and a natural number, and

```
Before a b = (b.score < a.score) ⊎ ((a.score ≡ b.score) × (a.id ≤ b.id))
```

the same order as `Before` in `tq/lean/TopK.lean` (higher score first, then lower ID). It proves
the four conditions the theorem is stated with: `Before` takes values that are propositions (the two sides
cannot both hold), posts form a set, `Before` is reflexive, and it is antisymmetric. Then

```
exact-posts : Perm xs s → Sorted s → (take k s ≡ take k xs) ↔ B xs k
```

holds for every list of posts `xs` and every sorted order `s` of it.

The ID tie-break is what makes this work. With it removed (`Before a b = (b.score < a.score) ⊎
(a.score ≡ b.score)`), AnTT rejects only the antisymmetry proof, and names the counterexample:
two posts with the same score and IDs 1 and 0. Ties then have no single sorted order; `tq`'s tests
use the pair `[(10, 1), (10, 0)]` to check that the ID tie-break settles such a tie.

## What the check trusts

From AnTT's README: the fast kernel (for `antt check`), the code that passes terms to the kernel,
the Rust toolchain, the crates `libc`, `num-bigint` and `mimalloc`, and that the elaborator turns
the source into the intended statement. The project enables AnTT's `nat` native extension, which
answered 108 of the 1,348 items `exact` rests on, and 162 of the 1,688 that `exact-posts` rests on; the slow-kernel recheck also trusts it
(`--allow-native-ext nat`). The statements `antt-core` printed for `exact` and `exact-posts` match the
intended ones.

## The draft Rattle crate

`rattle/src/lib.rt` has three functions over `u64` rank keys:

- `top_k_prefix`: the shortcut, with `requires { B }` and a total `ensures` (for every input
  that meets B it returns, and equals the first k items of every sorted order);
- `meets_b`: the runtime guard, with `ensures { result ≡ true ↔ B }`;
- `top_k`: the guarded version with no precondition, which sorts a copy when B fails.

Rattle has not compiled any of it; [`tla/`](tla/README.md) model-checks it on small inputs. Proving it needs the loop
invariants in [`rattle/proofs/Invariants.antt`](rattle/proofs/Invariants.antt), which AnTT has not checked, and the AnTT
lemmas above for the contracts. The guarded version also needs `unique`, since its `ensures` speaks of every
sorted order while the fallback produces one.

## Why the crate was not built

Rattle's README asks for x86-64 Linux with AVX2, rustup, Bazelisk and 32 GiB of memory, and its
bootstrap takes 4-6 hours on 12 cores. The machine used here had 15 GB and 4 cores. AnTT alone needs about
9 GiB and built in about 20 minutes here.

## Next steps

1. On a machine with 32 GiB of memory, bootstrap Rattle and run `bazel run //PACKAGE:topk.dev`
   on the draft crate, then write its invariants and answer its open goals with the lemmas here.
2. Done (22 Dec): the order of `tq` posts, in `antt/src/PostOrder.antt`.
