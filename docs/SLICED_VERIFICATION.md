# Sliced verification: local unknowns, stated assumptions, proved loop idioms

*Added 12 Dec 2026. Opt-in with `--sliced`; strict mode is unchanged and remains the default.*

## The problem

The strict extractor refuses a whole module if anything in it runs at import time: an `import`, a
constant, a class, an `if`. In the `optimize_in_the_wild` scan (22 repositories, 191,468 top-level
functions; run on a development branch that is not part of this release), that rule caused about 95% of the
refusals. Loops
and recursion were refused outright. The track worked on hand-made examples but could not be pointed
at real repositories.

## The fix: keep each unknown local

This applies the rule Aeneas uses for Rust: prove the part you can model, and say exactly what the
proof does not cover.

1. **Dependency slicing.** Only the function and the names it reads are modeled. The modules it reads
   from are scanned in every scope: its own module, its helpers' modules, and the package `__init__.py`
   files that run first. The function stays unknown if any of those modules can do one of these:
   - **Rebind a name the slice uses:** a second `def`, an assignment, `global`, `for`, `except ... as`
     or `:=`.
   - **Patch it through an attribute:** `ranking.rank_key = ...`, `rank_key.__code__ = ...` or
     `builtins.sorted = ...`.
   - **Reach namespaces dynamically:** `exec`, `eval`, `__import__`, `sys.modules` or `reload`. The
     constructs `globals()`, `vars()` and `import *` count only in modules whose names the slice reads,
     because they can rebind only their own module.
2. **Located assumptions instead of a refusal.** Every other statement that runs at import time in
   those modules is listed with its file, line and kind. Kinds include third-party import, decorator,
   call, class and assignment.
   - Standard-library imports are trusted like CPython itself.
   - An import of a module that is itself in the slice is not an assumption: that module's code is
     scanned, and its own import-time statements are listed.
   - A report with any assumption is `conditional`, never `proven_in_extracted_model`.
3. **Loop and recursion idioms, proved once.**
   - Each shape below is modeled in [`tq/lean/LoopIdioms.lean`](../tq/lean/LoopIdioms.lean), either as
     a state machine (a fold over an explicit state, with its invariant stated as a lemma) or as
     structural recursion. Each model is proved equal to `List.take` for every list. Lean 4.19.0
     checks all five with only the standard axioms (`propext`, `Quot.sound`).
   - Matching Python source to a model is trusted, like the rest of the lowerer. Every lowering is also
     run against the original function on 14,685 small inputs before it is accepted, and the original
     loop is what runs in every later differential check.
4. **Contracts for C code.** `heapq.nsmallest(k, xs, key=f)` is implemented in C. It is accepted as
   `sorted(xs, key=f)[:k]` through its documented contract. The contract is listed as an assumption
   and is also checked on small inputs.

| Shape | Lean theorem |
|---|---|
| `acc = []; for x in xs: if len(acc) >= k: break; acc.append(x)` | `breakTake_eq_take` |
| same, with `len(acc) == k` | `breakTakeEq_eq_take` |
| `for i, x in enumerate(xs): if i >= k: break; acc.append(x)` | `enumBreakTake_eq_take` |
| `for i, x in enumerate(xs): if i < k: acc.append(x)` | `enumFilterTake_eq_take` |
| `def f(xs, k): if k <= 0 or not xs: return []; return [xs[0]] + f(xs[1:], k - 1)` (helper or the function itself) | `recTake_eq_take` |

Recursion adds one assumption: CPython raises `RecursionError` beyond its recursion limit (1,000 by
default), and the Lean model has no such limit.

Near misses stay unknown, each with its reason:
- appending before the check (returns one post when `k == 0`);
- `len(acc) > k`;
- recursion that does not decrement `k`;
- a module-level `len` that replaces the builtin.

A test also replaces the recognizer with one that wrongly accepts a near miss. The small-input check
then rejects the lowering.

## Usage

```bash
tq verify-change --base HEAD --worktree . --sliced --lean "$(command -v lean)"
```

The report adds the following fields:

| Field | Contents |
|---|---|
| `mode` | strict or sliced |
| `assumption_free` | whether any assumption was listed |
| `assumptions` | one entry per assumption, for each function: `path`, `line`, `effect`, `statement`, `names` and `side` (`baseline`, `candidate` or `both`) |
| `idiom_proof` | the Lean audit of `LoopIdioms.lean` |

From Python, use `SourceView(root, snapshot, sliced=True)` and read `Extracted.assumptions`,
`.idioms` and `.trusted_imports`. If module-level code changed between baseline and candidate, a
function claim carries that change as an assumption. If no function claim exists, the change stays
unknown.

## What it changed on real code

[`research/studies/sliced_extraction/`](../research/studies/sliced_extraction/README.md) covers 10 of
the same 22 repositories at the same commits: 11,171 top-level functions.

| | Functions | Share |
|---|---:|---:|
| Pass the strict module check | 247 | 2.2% |
| Pass the sliced module check | 6,864 | 61.4% |
| ... with no assumption at all | 70 | 0.6% |
| Extract fully (strict / sliced) | 0 / 1 | |
| Contain a loop | 1,159 | 10.4% |
| Match one of the five proved idioms | 0 | 0% |

## Generic loop shapes

`tq/lean/LoopShapes.lean`, `DictShapes.lean`, `MultiShapes.lean` and `WhileShapes.lean`, with
`tq/loop_shapes.py` (22 Dec 2026), prove shapes once for every loop body: map, filter, count, sum, fold,
search, `any` and `all`; dict, set and group-by builds; flat maps, dedup by key, and loops that update
two independent accumulators. An accumulator may already hold a value, and a counting `while` loop is
first rewritten as the `for` loop it equals. Matches are reported with their assumptions, not yet
lowered into the IR. The sum theorem is over integers.

A loop body may call a short list of builtins and string or collection methods, and library functions
with a value contract (`json.loads`, `re.search`, `os.path.join` ..., and `getattr`, `hasattr` and `type`
with the arguments their contracts describe). `print` and logging statements may sit in the body under an
output contract: they are set aside before matching and listed as the match's effects, as functions of
the item. Like the `heapq.nsmallest` contract above, each contract is documented behaviour taken as an
assumption, and the match lists it.

A theorem applies only if the body is a function of the current item, and it describes only the loop's
result. Every match passes one gate, whatever shape or rewrite produced it, so a shape added later is
checked the same way. `find(function, bindings=None, module=None, refusals=None, check_evidence=True)`
therefore refuses a loop that fits a shape when a local, guard, part or output statement reads state the
body carries from one item to the next (an accumulator included: only a fold step reads its own, and the
two writes of a split loop never read each other), or an output is called on something the loop sets;
when a value outside the loop that the claim names (a search's default, a fold's start) or the iterable
reads what the loop sets; when the loop variable, a local, a `while` counter or any other name the loop
sets but no match claims may be read after the loop, or is declared global or nonlocal (a `return` after
the loop ends that check only where nothing goes on past it: not after a `break` or `continue` that
leaves for an outer loop, nor inside a `try` with handlers or a `with`; code that reaches the function's
frame reads every name); when the claim would evaluate an expression more often than the loop does (a
local copied into more than one place, output statements and both writes of a split loop included, or an
update merged into one that reads it twice) and its value is not a plain name or constant, unless the
copies agree (nothing in the loop may change state, every copy but one is only tested, and no two copies
meet in one operation); when an expression may change state though every assumption holds (a subscript
read inserts a missing key into a `defaultdict`; `in`, `list()`, `sum()` or a join, `sep.join(it)` or
unbound `str.join(sep, it)` and `bytes.join(sep, it)`, uses up an iterator) and the claim would not
evaluate it where and as often as the loop does: an output's arguments, a local the claim drops or
evaluates where it is read, a key read twice, a split loop read as two passes, two parts whose order the
claim leaves open, an update merged into the next one that the merge would reorder, a returning search's
default, a `while` loop that keeps its counter; when a search returns from a generator, from inside a
`with` (its exit may raise), or from inside a `try` whose `finally` may return, raise, break or continue
or runs anything but `pass` and output of constants; when an in-place fold (`a += e`) starts from
anything but an immutable literal, or the loop also binds its accumulator to what may not be immutable
(`a = a or x`); when an accumulator that already holds a value is visibly the iterable, read by the body
(also through a plain `alias = acc`) or the other accumulator, or when its binding before the loop names
another class or a builtin of the wrong kind; when a `while` bound is a constant other than an int; when
a builtin it calls, prints with, passes as `key=` or as a defaultdict's factory, or starts an accumulator
with (`set()`, `dict()`), or the `range` the claim of a counting `while` loop iterates, is bound in the
function (a method's own name excepted, given `module`), or, when `module` is given, in a function around
it or in `module`, also by `import *` or by code that may bind any name at run time (`exec`, the builtins
module's too; a write through `globals()`, `locals()` at module level, a function's `__globals__`, a
frame's `f_globals` or a module's `__dict__`; `setattr` or an assignment on the module object or the
builtins module, which `print.__self__` is), or a `defaultdict` is not collections.defaultdict by the
imports or is bound as above; when a contract call `m.f(...)` goes through a name `m` bound in the
function other than by importing that module or, given `module`, bound there by more than its import (a
relative import included), or when the code sets or deletes an attribute of `m` (`json.dumps = repr`);
when a call goes through a module with no contract for it (`os.replace`, `requests.get`) or through a
name the function binds to a module (`o = os`); when an output passes `**` or a keyword its contract does
not cover (print's `file=` only for sys.stdout or sys.stderr); and when a call passes a keyword argument
its contract does not cover or a function for the call to run (a `key=` other than a modelled builtin, a
JSON hook, a `re.sub` replacement function). Where aliasing cannot be seen, the match assumes that an
accumulator holding a value is a different object from the iterable and from what the body reads; a
`while` bound held by a name is assumed to be an int, and when `xs[i]` becomes the item, xs is assumed to
be a list, tuple or str. A match on an accumulator that already holds a value says whether the code
confirms it is a builtin of the right kind (`accumulator_evidence`): "confirmed" only when its one
binding in view is an annotation, a display or a call to such a builtin, else "assumed". `bindings` maps
names to the standard-library modules the module's imports bind (`module_bindings`); with neither
`bindings` nor `module`, as for a diff snippet, module names are assumed to be those modules and the
contract says so. Builtins and module names rebound where find() cannot see are listed as assumptions, as
is, for every match, that no code outside the function reads its frame (a tracer, a debugger); a truth
test (`a if c else b`) or hashing (a set display, a dict display's keys) in the body lists the assumption
that operators behave as on builtin values. Loops inside nested functions, lambdas and classes are left
out; pass the nested function itself. Refused loops are appended to `refusals` with the reason. The
module docstring gives the exact rules. Besides a test per rule, a seeded differential test builds 2,600
loops of every shape family with adversarial variants (carried state, reads after the loop and ways past
its `return`, aliasing, rebinding in the function, a function around it, the module or the builtins at
run time, `try`/`finally` and `with`, `global` and `nonlocal`, outputs with effects or keywords, each
find() mode) and runs every match against what its claim says on small inputs (ints, ints whose truth
flips, and iterators over ints, strings or bytes), with a `defaultdict` the body may insert into.

Coverage on real code is in
[`research/studies/loop_shapes/`](../research/studies/loop_shapes/README.md); the track is paused, and its
summary is at the top of that README. On a sample of agent PRs, the recognizer matched 12.1% of
agent-added loops, but that count and the others there were measured before these refusals and the gate
were added. The gate refuses loops they counted, and its one-pass reading of a body accepts a few they did
not, so none of them is a bound for the current recognizer; all of them are to be re-measured.

## What it does not fix

- **The proof language is still narrow.** It covers sort/take ranking over score/ID posts. Passing the
  gate is necessary but not sufficient: 1 of the 6,864 functions that pass extracts, and that one is
  an identity function.
  - The next lever is the spec language: key functions other than `(-score, id)`, `reverse=True`, and
    methods. Those are what blocked the 187 real `sorted(...)[:N]` sites in the in-the-wild study.
  - The largest remaining refusal is decorated functions (2,706), because a decorator replaces the
    function. Contracts for common decorators would be the next step there.
- **Loops.** None of the 1,159 loops in the sample matches the five idioms. Following "measure
  coverage before building", general invariant mining over loops stays a research side track until
  the proof language covers more of what those loops compute.
- **Optimality.** No claim for loops, recursion or heap selection. The cost model has no rule for
  them, so `cost_faithful` is false and the optimality step reports unknown. A lower bound over all
  programs with loops is an open problem. Three shapes of result are achievable:
  - output lower bounds;
  - information arguments in a fixed cost model;
  - optimality within a bounded family, proved by exhaustive search.
- **Python can evade any syntactic check,** for example through `ctypes`, `gc`, frame inspection or C
  extensions. That is why sliced results are conditional, and why the runtime guard with fallback and
  the differential checks stay on.
- **Speed.** The in-the-wild study found that the guard cost more than the sort it skipped (0.22× and
  0.69× the original speed). Slicing does not change that. Cheaper guards at the data source, or a
  cost model calibrated to the runtime, come next.

## Files

| File | What it holds |
|---|---|
| [`tq/python_subset.py`](../tq/python_subset.py) | Sliced mode: module facts, the slice check, idiom and contract hooks |
| [`tq/loop_idioms.py`](../tq/loop_idioms.py) | Shape recognizers and the small-input falsifier |
| [`tq/lean/LoopIdioms.lean`](../tq/lean/LoopIdioms.lean) | State-machine models and proofs |
| [`tq/verify_change.py`](../tq/verify_change.py) | `--sliced`, assumption reporting, idiom audit |
| [`tests/test_sliced.py`](../tests/test_sliced.py) | 35 tests; the Lean ones run when `TQ_LEAN` is set |
