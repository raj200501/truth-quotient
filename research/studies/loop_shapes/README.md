# Loop shapes in real repositories

*22 Dec 2026. Exploratory measurement, not pre-registered. Step 3 of the plan after the sliced study
([`../sliced_extraction/`](../sliced_extraction/README.md)), which found 1,159 functions with loops
and none matching the five Lean-proved idioms.*

**Question.** What do those loops compute, by shape? A shape such as "search a list" or "fold to a
value" could be proved once in Lean, as the five take idioms in `tq/lean/LoopIdioms.lean` were, and
then cover every loop of that shape. Which shapes would cover the most?

**Data.** The same ten repositories at the same commits as the sliced study (requests, flask, httpx,
lektor, rich, reddit, scrapy, poetry, mitmproxy, pip). The population matches it exactly:
11,171 top-level functions, 1,159 with a loop, 1,595 loops in all.
402 of the functions with loops are in test files; the rest are "production".

**Method.** [`shapes.py`](shapes.py) parses each tracked `.py` file and never imports or runs it.
It gives each loop one shape, by the first rule that matches (rules in the file's docstring), and
tags it "plain" when every call inside it is a builtin from a short pure list or a list, dict, set or
string method: no unknown code runs in the loop.

## Results

[`results/shapes.json`](results/shapes.json). Units are loops.

| Shape | What the loop does | Production loops | Share | of them plain | All loops |
|---|---|---:|---:|---:|---:|
| early_exit | search: `return` or `break` inside (find, any, all, first match) | 245 | 22% | 69 | 282 |
| generator | yields items | 199 | 18% | 60 | 219 |
| effects_only | calls for their effects, attribute writes, deletes | 183 | 17% | 16 | 341 |
| build_list | appends to a list (map, or filter under an `if`) | 173 | 16% | 49 | 213 |
| build_mapping | builds a dict or set, or groups by key | 171 | 16% | 43 | 232 |
| fold | accumulates a value (sum, count, max, string) | 87 | 8% | 26 | 106 |
| check | asserts or raises on each item | 19 | 2% | 1 | 162 |
| other | none of the above | 15 | 1% | 5 | 40 |
| **Total** | | **1,092** | | **269** (25%) | **1,595** |

- Of the list-building loops, 122 map and 91 filter (all files).
- 885 of the 1,159 functions have one loop; 1,045 have
  loops of a single shape. 257 functions have only plain loops.
- What loops iterate over: a local name 392, a call's result 304,
  a parameter 208, a dict view 129, `range`
  97, `enumerate` 52; `while` loops
  151
  (`while True` 44, counter 23).
- Tags: 179 loops contain another loop, 108 a `try`, 20 have
  an `else` clause.

## Checking the labels

A random sample of 24 production loops (seed 7) was read by hand. 21 had the right shape (88%).
The three misses were two "group by key" loops (`d[key].append(x)`), labelled as effects and as a
list build, and one cleanup loop labelled "check" because of a `raise` inside an `except` clause.
The rules were then changed for both cases (group-by counts as a mapping build; a `raise` inside
`except` does not make a check). The sample was not re-read after the change. "Plain" is lenient: a
method named `get` or `split` counts as pure on any object.

## Reading

- **No single shape dominates.** Searches (early exit) are the largest group of production loops,
  22%; generators, effect loops, list builds and mapping builds are each about
  18%-17%; folds 8%.
- **The bodies are the ceiling, not the shapes.** Only 25% of production loops are
  plain. In the other 75%, the body calls code the proof language does not model, so a
  proof of the loop's shape would still leave that call as an assumption or an unknown, as the
  `heapq.nsmallest` contract does today.
- **What a shape library would reach.** Generic Lean theorems for the three pure shapes, search,
  map/filter and fold (each "this loop equals `List.find?`, `List.map`/`List.filter`, `List.foldl`"),
  would cover 144 plain production loops,
  13% of production loops. Mapping builds need a
  model of dicts and sets (43 more plain loops); generators need lazy
  semantics; effect loops are outside what a value proof can say.
- **These loops are not rankings.** The current proof language is sort/take over scored posts. A
  shape library would prove different claims: that a rewritten loop computes the same list or
  value as before (equivalence of refactors), not that a ranking shortcut is exact.

## Recommendation

1. Prove the three pure shapes once each in `tq/lean/LoopIdioms.lean`, as generic theorems over a
   step function, and lower matching loops to them. Expected reach: about
   13% of production loops in these repositories,
   before the body's own expressions are checked.
2. Before building, measure the same thing on agent pull requests: which loops agents actually
   change, which the sliced study's note asked for and this study did not do.
3. Treat calls inside loop bodies like `heapq.nsmallest`: accept a documented contract for common
   library calls, listed as an assumption. That, more than new shapes, decides coverage.

## Follow-up: the three shapes proved and matched (22 Dec)

[`tq/lean/LoopShapes.lean`](../../../tq/lean/LoopShapes.lean) proves eight generic theorems, each
once for every list and every loop body: map, filter, count, sum, general fold, search with a
default, `any` and `all`. Each Python shape is modeled as a fold over an explicit state, with early
exit kept in the state, and proved equal to `List.map`, `List.filter`, `List.foldl`, `List.find?`,
`List.any` or `List.all`. Lean 4.19.0 checks all eight with only `propext` and `Quot.sound` (the
general fold needs no axiom).

[`tq/loop_shapes.py`](../../../tq/loop_shapes.py) recognizes the exact Python forms: an accumulator
set just before a `for` loop whose body is one statement, or a `for` loop with one `if ...: return`
followed by a `return`. Body expressions may call only a short list of builtins and string or
collection methods; each match lists what it assumes about the body (operators behave as on builtin
values, attribute reads run no code, the methods are the builtin ones, iteration has no effects).
Tests: [`tests/test_loop_shapes.py`](../../../tests/test_loop_shapes.py) checks each shape, seven near
misses, and runs every recognized fixture against its theorem's meaning on all small inputs.

**Widened recognizer (22 Dec, second pass).** Before matching, the loop body is reduced to one
statement: local assignments (`y = e`) are inlined into the expressions that use them, and
`if c: continue` guards join the filter condition as `not c`. The accumulator may be set several
statements before the loop, provided nothing in between mentions it. Searches may `break` after
setting a variable (`v = d` before the loop) or put their default in a `for ... else`. Inlining
moves evaluation, so every match now also assumes that the body's expressions raise no exception.
44 tests pass, among them seven widened fixtures, each run against its theorem's meaning on all
small inputs, and eleven near misses.

[`recognize.py`](recognize.py) runs it on the ten repositories
([`results/recognized.json`](results/recognized.json)):

| Shape | Production loops recognized (first pass) | After widening |
|---|---:|---:|
| search | 13 | 20 |
| filter | 3 | 5 |
| fold | 3 | 3 |
| any | 2 | 2 |
| sum | 1 | 1 |
| **Total** | **22** of 1,092 (2.0%) | **31** of 1,092 (2.8%) |

Of the 144 plain production loops of the target shapes, 26 are now recognized
(18%; 17 before). Why the others were missed (first rule that applies):

| Reason | Loops |
|---|---:|
| The body has more than one statement that the normalization cannot reduce | 37 |
| A `while` loop | 31 |
| The accumulator is not set before the loop in the same block, or other | 26 |
| A search not followed by a plain `return` | 12 |
| A `for ... else` that is not a search default | 6 |
| `break` that does not fit the break-search form | 5 |
| A nested loop | 1 |

A sample of 12 of the remaining multi-statement loops shows what blocks them: two accumulators
(deduplicating with a `seen` set while appending), several exits, state carried from one item to
the next (`tb = tb.tb_next`), `try`/`except` in the body, several appends per item, `extend`
(a flat map) and calls with keyword arguments (`value.decode(errors="replace")`). Each needs a new
model or theorem, not more recognizer work.

**Reading.** The proofs were the easy part; matching real code is the hard part. Widening the
recognizer took production matches from 2.0% to 2.8%. The eight shapes, even widened,
reach a small share of real loops: most of what is left combines several of them in one loop.
Next candidates by size: `while` loops (31 plain target loops), `extend` and
multi-accumulator loops. Recognized loops are not yet lowered into `tq verify-change`: the sort/take
IR cannot express their bodies, so a match is reported, not certified.

## Limits

Ten open-source repositories, not agent pull requests. Shapes are syntactic: a loop labelled "search"
may also have effects (`flow.kill()` before `break`). One label per loop, by rule order. The
hand check covers 24 loops, before the final rule change.
