# Rattle port of the top-k exact boundary

*22-25 Dec 2026. Exploratory; not cited in RESULTS.md or the thesis.*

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
| `rattle/` | **Proved by Rattle** (23 Dec): the crate builds with every proof accepted, and a program that uses it gets a verdict with no axioms. The compiler was bootstrapped here to stage 2 only, see [below](#how-rattle-was-built) |
| `posts/` | **Proved by Rattle** (24 Dec), in the same way: the same three functions over real posts, a score and an ID, in `tq`'s order |
| `tla/` | **Model-checked by TLC, on small inputs only** (23 Dec): the crate compiled to TLA+ meets its contracts on every list of up to 5 items from 0..3 with `k` up to 6, and the loop invariants in its proof hold on small states; since 25 Dec the same holds for `posts/`, on lists of up to 4 posts ([`tla/README.md`](tla/README.md)) |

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

## The Rattle crate

`rattle/src/lib.rt` has three functions over `u64` rank keys, all `#[total]`: they return, without panicking, for every
input that their contract allows.

- `top_k_prefix`: the shortcut, with `requires { B }`; its result equals the first k items of every sorted order;
- `meets_b`: the runtime guard, with `ensures { (result ≡ true) ↔ B }`;
- `top_k`: the guarded version with no precondition, which sorts a copy when B fails. Its result equals the first k items
  of every sorted order, for every input.

Rattle proves all three for lists of any length and any `k`, where TLC checked only small ones. The code is the draft's,
unchanged; its contracts have since been [made stronger](#harder-contracts). What the proof needed:

- [`Invariants.antt`](rattle/proofs/Invariants.antt), the invariants that TLC had checked. One name was wrong: `meets_b`'s
  loops can't see `k` itself, only the argument `now.args.k`. The model had not noticed, since it is lenient there. Otherwise
  they were enough as written, and Rattle's tactic then proved every array bound, overflow check and measure by itself.
- [`Lib.antt`](rattle/proofs/Lib.antt), answers to the 12 goals that the tactic left, all about sortedness and order.
- [`Sorting.antt`](rattle/proofs/Sorting.antt) and [`Order.antt`](rattle/proofs/Order.antt), the theorem above and list lemmas.

Rattle warns that a library which builds "can still have a false contract", and says to rely on a contract only from a
verified program. So [`program/`](rattle/program/src/main.rt) calls all three functions, nine calls in all, and proves each
answer and its exit status from their contracts alone. The calls include equal keys, an empty list, `k = 0` and a `k` past the
end. Rattle gives it a verdict, and the executable exits with that status. The verdict covers that program, not every use of the
crate.

[`rattle/check.py`](rattle/check.py) repeats this and plants 19 bugs, the 17 of the TLA+ check among them; Rattle refuses each
([`check.log`](rattle/check.log)). That is weaker than it sounds. The proof cites facts by names that come from the code, so
the check's two harmless rewrites are refused as well. For eight of the bugs Rattle reports an open goal at the broken line, such
as `in_bounds-keys`; for the others the proof just no longer fits. That those changes really are wrong comes from
TLC's counterexamples.

## Harder contracts

The first contracts (23 and 24 Dec) were true, but said less than they seemed to. `top_k` promised that *for every* sorted order
`s` of the input, the result is `s`'s first k items. Read alone, that says nothing unless such an `s` exists, and nothing in the
contract said so. Since 24 Dec, both crates have more (the code did not change):

- **A promise with no "for every sorted order".** `top_k` and `top_k_prefix` have a second clause, `ranked`, stated with
  `specs.Top xs k out`: there is a `rest` such that `out ++ rest` is a permutation of the input, `out` is sorted, nothing in
  `rest` outranks anything in `out`, and `out` has `min k (length xs)` items.
- **It is the stronger one.** In [`Sorting.antt`](rattle/proofs/Sorting.antt), `top-unique` proves that `Top` allows only one
  answer, and `top-first` that it implies the older clause. The older one stays, since it is easier to use with a sorted list at hand.
- **What the functions may do.** `specs/Allows.antt` limits the guard (and `before`) to nothing but returning, and the two others to
  allocating. So none makes a system call of its own, starts a thread or waits.
- **Programs that lean on the new parts.** Both programs call every public function, edge cases included, and their
  proofs take some of the answers from `ranked` alone.
- **False contracts, planted.** `check.py` changes a contract as well as code: `k` items even past the end, the left-out items ranked
  first, one item too many, a guard that checks only the prefix, and code that allocates where that isn't allowed. All are refused.
  For the four on `topk` that TLA+ can state, TLC gives a counterexample, so they are false and not just badly proved.

What the contracts still don't say: how long a call takes, that memory or stack is enough, and anything of what `requires`
excludes (calling `top_k_prefix` where B fails).

## Bugs in Rattle's parser

Looked at on 24 Dec. `anthropics/rattle` had **no fix to fetch**: `main` was still at `3237c149`, the commit used here. There are
bug reports and proposed fixes, but as pull requests by outside contributors that nobody had merged. We don't build with those: some change
the parser's grammar and proofs, one says that its author could not run the proofs, and a changed compiler has to be bootstrapped again.

So the question is whether a known bug can touch these crates. We went through the pull requests that change the parser and are not
spam (about 15), and searched our four sources for what each needs: `impl` blocks, `&pin`, ranges without an end, `<=` or a lone `::`
in a macro call, attributes before a pattern, raw names, `async`, char literals, and items inside a function's body. **None of the
sources has any of these.** Six of the bugs were also tried on the compiler built here
(the numbers are the reports that the pull requests cite):

| Bug | What the compiler here does |
|---|---|
| `impl <() as X>::V {}` ([#146](https://github.com/anthropics/rattle/issues/146)) | Refuses valid code, with an error |
| `x = 1.. == y` ([#246](https://github.com/anthropics/rattle/issues/246)) | The same |
| `-> &pin total_if {..}` ([#283](https://github.com/anthropics/rattle/issues/283)) | The same |
| A macro call `m!(<= 3)` ([#314](https://github.com/anthropics/rattle/issues/314)) | The same |
| `#[allow(..)] 'a' =>` ([#53](https://github.com/anthropics/rattle/issues/53)) | The same |
| A raw tab in a char literal ([#254](https://github.com/anthropics/rattle/issues/254)) | Accepts code that Rust refuses |

None of the six gives a program another meaning silently. Rattle's threat model does list
[front-end bugs that do](https://github.com/anthropics/rattle/blob/main/rattle/docs/THREAT_MODEL_DETAILS.md#known-bugs-in-the-front-end), mostly in
method lookup and coercion, and says to expect more. Three things here would show a misread crate: `rattle2tla.py` reads the source
and contracts with a parser of its own, rustc's build gives the same results as that model, and the programs prove concrete answers
from the contracts.

## The same crate for posts

[`posts/src/lib.rt`](posts/src/lib.rt) has the three functions over `tq`'s posts: a pair of an `i64` score and a `u64` ID, where a
higher score comes first and a lower ID breaks ties. `specs.Before` is the order in `antt/src/PostOrder.antt`. Each comparison
goes through one function, `before`, and `top_k` sorts with a comparison closure built from it.

- Rattle's tactic proved `before` and the closure by itself, and left the same 12 goals as for numbers.
- [`Order.antt`](posts/proofs/Order.antt) proves that this is a total order. Unlike the boundary theorem, the loops need it to
  be transitive, since they compare only neighbours. [`Boundary.antt`](posts/proofs/Boundary.antt) has the loop lemmas for
  any such order.
- [`posts/program/`](posts/program/src/main.rt) gets a verdict with no axioms. Its inputs have a tie in score and negative scores.
- `rattle/check.py` plants 11 more bugs here, each refused, 8 of them with an open goal. Three drop or reverse the tie-break,
  one of those in the spec too.

Since 25 Dec `rattle2tla.py` reads pairs and the sort's closure, so this crate is also model-checked and compared with rustc, like
the other ([`tla/README.md`](tla/README.md)). TLC reports a counterexample for each of the 10 planted changes that it can state.

## How Rattle was built

Rattle's README asks for 32 GiB of memory for its bootstrap. This machine had 15 GB and 4 cores, and an earlier version of
this page said that the crate could not be built here. That was wrong: 32 GiB is for the whole bootstrap, and its first
stages fit.

- Stages 0 to 2 were run with Rattle's own steps (`bootstrap/steps.sh`), at commit `3237c149`. Stage 2 is the first compiler
  with the prover. Stage 1 took about 3 hours 45 minutes and stage 2 took 40 minutes. 24 GB of swap was added, and was not used
  whenever it was looked at.
- **Stages 3 to 5 were not run.** They compile the compiler with itself and compare the last two results byte for byte. So
  the usual check that the bootstrap reached a fixed point is missing, and the compiler used here is not the one that a full
  bootstrap or a release gives.

The first build of the crate also proved Rattle's logic and standard library, in about 25 minutes; after that, a build of the crate
takes under a minute.

To repeat it, for both crates (about 10 minutes after the first build), with the compiler at `rattle/build/rattle` in Rattle's
repository:

```sh
python research/studies/rattle_port/rattle/check.py /path/to/rattle/rattle --workspace /a/folder/to/keep
```

## What the verdict trusts

From Rattle's threat model: AnTT (kernel, elaborator, cache and native extension), the front end that turns source into the
MIR that is proved, the definitions of the logic, the models of x86-64 and Linux, the unverified `rattle` executable, and
Bazel. A verified program can still run out of memory or stack. By the Lean track's rule on trusted native procedures (above),
this too is a cross-check and not a kernel-checked result.

The proofs are about these two crates. They say nothing of `tq`'s own Python or Lean code, and `tq`'s Lean model has unbounded
scores and IDs where `posts/` has 64-bit ones.

## Next steps

1. Run stages 3 to 5 of the bootstrap, on a machine with 32 GiB, and build the crate again with that compiler.
2. Look at `anthropics/rattle` again for merged parser fixes, and rebuild and re-prove with them.
