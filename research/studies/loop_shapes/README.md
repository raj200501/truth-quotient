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

## Limits

Ten open-source repositories, not agent pull requests. Shapes are syntactic: a loop labelled "search"
may also have effects (`flow.kill()` before `break`). One label per loop, by rule order. The
hand check covers 24 loops, before the final rule change.
