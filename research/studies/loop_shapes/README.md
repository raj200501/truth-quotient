# Loop shapes in real repositories

*22 Dec 2026. Exploratory measurement, not pre-registered. Step 3 of the plan after the sliced study
([`../sliced_extraction/`](../sliced_extraction/README.md)), which found 1,159 functions with loops
and none matching the five Lean-proved idioms.*

> **Status of the counts.** Every coverage count in this study was measured with an earlier version of
> the recognizer, before the [soundness fixes and the rules where they meet the contracts](#soundness-fixes-and-the-current-rules-22-dec):
> the ten repositories' 22, 31 and 38 production matches, and the agent pull requests' 1,382 (3.3%) and
> 1,636 (3.9%) matches, with their breakdowns by agent, shape and PR title. The recognizer now matches a
> subset of what the version with contracts matched, so 38 of 1,092 and 1,636 of 41,889 are upper bounds.
> The counts are being re-measured with `recognize.py` and `agent_prs.py`; until then this README gives no
> new ones.

**Question.** What do those loops compute, by shape? A shape such as "search a list" or "fold to a
value" could be proved once in Lean, as the five take idioms in `tq/lean/LoopIdioms.lean` were, and
then cover every loop of that shape. Which shapes would cover the most?

**Data.** The same ten repositories at the same commits as the sliced study (requests, flask, httpx,
lektor, rich, reddit, scrapy, poetry, mitmproxy, pip). The population matches it exactly:
11,171 top-level functions, 1,159 with a loop, 1,595 loops in all.
402 of the functions with loops are in test files; the rest are "production". 333 of the 1,092 production loops are in vendored (`pip/_vendor`) or `contrib` directories ([details](#soundness-fixes-and-the-current-rules-22-dec)).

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
  16-18%; folds 8%.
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

1. Prove the three pure shapes once each in Lean (they are now in `tq/lean/LoopShapes.lean`), as generic theorems over a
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
44 tests passed at that point, among them seven widened fixtures, each run against its theorem's meaning on all
small inputs, and ten near misses.

[`recognize.py`](recognize.py) runs it on the ten repositories
([`results/recognized.json`](results/recognized.json); measured before the [soundness fixes](#soundness-fixes-and-the-current-rules-22-dec)):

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
IR cannot express their bodies, so a match is reported and not checked further.

## Agent pull requests (AIDev, 22 Dec)

**Question.** Which loops do coding agents actually write, and how many would the eight proved shapes
cover? The ten repositories above are human-written code; the product's unit is the agent PR.

**Data.** AIDev ([`hao-li/AIDev`](https://huggingface.co/datasets/hao-li/AIDev)), table
`pr_commit_details`: one row per commit and file, with the diff. Its 61 row groups are ordered by
agent, so 8 were read, chosen to cover all six agents: 0 (OpenAI Codex), 8 (Cursor), 10 (Devin), 12
and 30 (Claude Code), 43 (Claude Code and Google Jules), 44 and 54 (Copilot). That is
49,708 PRs of AIDev-pop's 361,296 (14%). Only three columns were read, over HTTP range
requests; nothing was executed.

**Method.** [`agent_prs.py`](agent_prs.py). A loop counts as agent-written when its header is an
added line of a `.py` file's diff. Its block (new-side lines below it), up to five lines above it at
its indent, and a one-line `return` right after it are parsed together; the loop then gets a shape
and the "plain" tag from `shapes.py`, and is checked by `tq/loop_shapes.py`. A loop repeated across a
PR's commits is counted once. 4,216 snippets (about 8%) did not parse, mostly
loops cut off at a hunk's edge, and are left out. Test files are left out of the tables.

**Results** ([`results/agent_prs.json`](results/agent_prs.json); measured before the soundness fixes, see the
status note at the top).

- 8,119 of the 49,708 sampled PRs (16%) change a
  Python file; 3,056 (6.1%) add a loop outside test files,
  41,889 loops in all (2,563 of them `while` loops).

| Shape | Agent-added loops | Share | In the ten repositories |
|---|---:|---:|---:|
| build_list | 12,323 | 29% | 16% |
| effects_only | 9,075 | 22% | 17% |
| build_mapping | 7,972 | 19% | 16% |
| early_exit | 6,310 | 15% | 22% |
| fold | 3,306 | 8% | 8% |
| generator | 1,356 | 3% | 18% |
| check | 548 | 1% | 2% |
| other | 999 | 2% | 1% |

Of the list builds, 7,274 map and 5,049 filter.

| Agent | Loops added | Recognized | Share |
|---|---:|---:|---:|
| Claude Code | 22,604 | 764 | 3.4% |
| OpenAI Codex | 5,916 | 219 | 3.7% |
| Copilot | 5,514 | 152 | 2.8% |
| Cursor | 4,317 | 169 | 3.9% |
| Devin | 2,142 | 49 | 2.3% |
| Google Jules | 1,396 | 29 | 2.1% |
| **All sampled** | **41,889** | **1,382** | **3.3%** |

Recognized by shape: search 504, map 415, filter 241, fold 126, any 68, count 15, sum 10, all 3. 7,377 loops (18%) are plain. PRs whose titles mention
performance (perf, optimize, speed up, faster, latency, slow): 116 add 1,984 loops, of
which 51 (2.6%) are recognized.

**Checking.** In a random sample of 10 recognized loops from Cursor's row group, all 10 had the right
shape (searches that set a variable and `break`, filters with `continue`, maps with local
assignments). A sample of 8 misses showed a fault in the first run: snippets ended with the loop, so a
search closed by a `return` after it could never match. The window was widened by that one line and
everything was rerun; recognized searches went from 240 to 504. The sample was not re-read after.

**Reading.**

- **Agents write more list-building loops than these repositories do:** 29% of
  agent-added loops against 16%, and fewer generators (3% against 18%).
- **The eight shapes reach about 3% of agent-added loops** (3.3%), about the same as in the
  repositories (2.8%), with little spread across agents (1.4% to 3.9%). Performance-titled PRs are no
  better (2.6%).
- **Most loops call code the proof language does not model:** only 18% are plain. The
  snippet sees only a few lines, so some accumulators look non-local and this share is a lower bound.
- **Low ceiling.** Even if every plain loop were recognized, about 18% of agent-added loops
  would be in reach. More shapes alone will not change that; contracts for common library calls would.
- **Different claims.** A recognized loop gives an equivalence ("this loop computes this list
  function"), not a ranking certificate and not an escape rate.

**Recommendation.** Pause work on the loop shapes. The measurement does not justify more recognizer
or theorem work for agent PRs: about 3% reach now, and under a fifth at best. If the Lean track goes
on, contracts for common library calls in loop bodies are the lever that this data supports.

**Limits.** Eight of 61 row groups, chosen by agent, so pooled shares lean on Claude Code (54% of
the loops) and Copilot. Loops are counted where an agent added the header; changes to the body of an
existing loop are not counted. Snippets see a few lines of context, which undercounts accumulators set
further up and "plain" loops. Test files are judged by path.

## Contracts for library calls (22 Dec)

**Which calls block loops.** [`blocking_calls.py`](blocking_calls.py) lists, for each agent-added loop
that is not plain, the calls that stop it (AIDev row groups 0, 12 and 44: Codex, Claude Code and
Copilot; 15,562 non-plain loops; [`results/blocking_calls.json`](results/blocking_calls.json)).
String and collection methods are allowed on any receiver here, because an accumulator set above the
snippet's window would otherwise look non-local; that alone makes 2,063
of them plain. The most common blockers: `print()` 1216, `await` 881, `getattr()` 386, `logger.warning` 358, `.exists` 325, `logger.info` 318, `.to` 297, `logger.debug` 286, `.group` 254, `json.loads` 247, `hasattr()` 246, `time.sleep` 233.

A simulation on those blocking sets chose the contracts: value contracts for pure library functions
would unblock 591 more loops, output contracts for `print` and logging 772, both together 1,449
(9.3% of the non-plain loops). `await` (881 loops) is the largest blocker left and is out of scope,
as are file and network I/O, time and tensor code.

**What the contracts cover** ([`tq/loop_shapes.py`](../../../tq/loop_shapes.py)), as first written; how
contract calls and outputs are checked since the merge with the soundness fixes is in
[the current rules](#soundness-fixes-and-the-current-rules-22-dec):

- **Value contracts.** `json.loads` and `json.dumps`; `re.search`, `match`, `fullmatch`, `sub`,
  `findall` and `split`, with `group`, `start`, `end` and `span` on their matches; `os.path.join`,
  `basename`, `dirname`, `splitext` and `normpath`; `fnmatch.fnmatch`; a few `math` functions;
  `getattr`, `hasattr` and `type`; more string methods, and keyword arguments to `sorted`, `min`,
  `max`, `round`, `int` and `str`. Each contract is the function's documented behaviour, listed with
  the match as an assumption. A module function counts only if the module's imports bind its name to
  that standard-library module (`import mylib as json` does not count). Without the imports, as in
  a diff snippet, the binding is listed as assumed.
- **Output contracts.** `print(...)` and `logger.info(...)`-style statements (receivers `logger`,
  `log`, `logging` and the like) may sit in a loop body, also inside the `if` of a filter or search.
  They are set aside before matching, their arguments must be pure, and the match lists them as
  effects, with the assumption that they change nothing the loop reads.

The contracts came with four fixtures (a JSON map, a regex filter, a logged search, a path fold), each
checked against its theorem's meaning on all small inputs, and three near misses (an unknown call
inside `print`, `json` bound to another module, a file read).

**Effect on coverage** (measured before the soundness fixes; upper bounds for the current recognizer, see
the status note at the top).

| Population | Recognized before | With contracts |
|---|---:|---:|
| Agent-added production loops (41,889) | 1,382 (3.3%) | **1,636 (3.9%)** |
| Ten repositories, production loops (1,092) | 31 (2.8%) | **38 (3.5%)** |

Of the agent-loop matches, 151 use a value contract and
21 carry output effects. By agent:

| Agent | Loops added | Recognized |
|---|---:|---:|
| Claude Code | 22,604 | 909 (4.0%) |
| OpenAI Codex | 5,916 | 277 (4.7%) |
| Copilot | 5,514 | 165 (3.0%) |
| Cursor | 4,317 | 192 (4.4%) |
| Devin | 2,142 | 60 (2.8%) |
| Google Jules | 1,396 | 33 (2.4%) |

Performance-titled PRs: 57 of 1,984 loops
(2.9%).

**Reading.** Contracts unblock many loops but add few matches: 9.3% of non-plain loops become
plain, yet recognized loops rise by under a fifth (from 3.3% to 3.9%). Most loops that only
printed or logged were effect loops, not searches or list builds, so they have no value shape to
match. The share of agent-added loops that a value theorem can speak to stays in single digits.
That confirms the earlier recommendation, now with contracts in place: the loop-shape track has
reached the point where each step buys little. Its matches are equivalence claims about loops, not
ranking certificates and not escape rates.

## Limits

Ten open-source repositories, not agent pull requests. Shapes are syntactic: a loop labelled "search"
may also have effects (`flow.kill()` before `break`). One label per loop, by rule order. The
hand check covers 24 loops, before the final rule change.

## Soundness fixes and the current rules (22 Dec)

An independent review ran the widened recognizer on probe loops and found matches whose stated meaning
was false. The fixes were made on a branch of their own, alongside the contracts above, and then merged
with them; where the two meet, contract calls and output statements now pass the same checks as the rest
of the body. This section describes the recognizer as it is now; the docstring of
[`tq/loop_shapes.py`](../../../tq/loop_shapes.py) states the exact rules.

**What a match may contain.** A loop body may call the builtins and the string and collection methods
from before, and the library functions with a value contract (above). `getattr`, `hasattr` and `type`
are accepted only with the arguments their contracts describe: two or three, two, and one (with three,
`type` creates a new class on every call). Keyword arguments are accepted by `sorted`, `min`, `max`,
`round`, `int` and `str`, where `key=` must be None or one of the modelled builtins, and by the contract
functions that list them (`indent=` and the like for `json.dumps`; `flags=`, `count=` and `maxsplit=` for
`re`), which take plain values. A hook, a default function or a `re.sub` replacement function would run
code that no contract describes. Output statements are set aside before matching, inlined with the
locals set before them, and listed as the match's effects: each says what is written for the item, not
when or how often.

**What is refused.** A loop that fits a shape is still refused when:

- a local, a `continue` guard, a part or an output statement reads a name that the loop body sets: state
  carried from one item to the next. Skipping consecutive duplicates (`if x == prev: continue`, then
  `prev = x` and `out.append(x)`) was reported as `filterLoop_eq` with `p = not x == prev`; on `[1, 1, 2]`
  the loop gives `[1, 2]` and that meaning gives `[1, 1, 2]`. A running sum appended (map), a
  running-total early return (search) and a carried counter (count) were wrong in the same way. An output
  that reads such a name was listed as an effect that writes something else: `print(prev, x)` before
  `prev = x` writes the previous item, not `prev` as it was before the loop;
- an output is called on the loop variable or on a name the body sets: `log.info(...)` for each `log` in
  the items may not be a logger, and may change what the loop reads;
- a search's default after the loop reads the loop variable or a name the body sets, as
  `return bool(value)` does: it is not a constant, and on empty input the name it reads may be unbound;
- the loop variable or a local may be read after the loop, since the theorems describe only the result;
- inlining would copy a local into more than one place, output statements included, unless its value is
  a plain name or constant: for `y = list(x)` then `if y: out.append(y)`, the loop gives `[[1]]` on one
  iterator and the stated meaning gives `[[]]`;
- an in-place fold (`a += e`) starts from anything but an immutable literal: from `[]`, `+=` accepts a
  string where `+` raises, and a start shared with the caller is changed;
- a builtin it calls, prints with or passes as `key=` is rebound in the function (a parameter, local,
  import, loop variable or the function's own name), or in the module (also by `import *`) when find()
  is given the module;
- a contract call `m.f(...)` goes through a name `m` that the function binds (a parameter, a local, an
  import inside the function) or, when find() is given the module, that the module binds by more than
  the import `module_bindings()` records (an assignment, a definition, a nested import, a `global`
  rebinding in another function) or may bind by `import *`;
- a call passes a keyword argument or a function that the rules above do not accept.

A loop with an output statement after the `return` or `break` that leaves it is not matched: that
output never runs. Each match lists its assumptions: builtins it calls are the real ones and run no user
code with effects; module names in its contract calls are the standard-library modules (a rebinding in
an enclosing function, or in the module when find() was not given it, is not seen); a receiver named
`logger`, `log` and the like is a logger; the sum shape's values are integers.
`find(function, bindings=None, module=None, refusals=None)` leaves nested functions, lambdas and classes
out entirely and can report why it refused a loop that fits a shape. [`recognize.py`](recognize.py)
passes each file's module. [`agent_prs.py`](agent_prs.py) has only a diff snippet, so it passes neither
bindings nor the module, and the module names in its matches stay assumptions.

**Effect on the counts above.** Every count in this study, from the ten repositories and from agent pull
requests, was measured before these fixes and before the rules where they meet the contracts. None was
re-run here: the scans need the repositories and the AIDev data, which are not in this checkout. They are
being re-measured. Working with the repositories, the review found four published matches of the kinds
now refused: `rich/_pick.py:11` and its copy in `pip/_vendor` (the default `bool(value)` reads the loop
variable), mitmproxy's `net/http/cookies.py:61` (the default `(s[start:i + 1], i + 1)` reads it), and
distlib's `is_string_sequence` in `pip/_vendor` (`assert i is not None` reads it after the loop). The new
rules refuse each of these loops as the review and the published parts describe them (checked on
reproductions, not on the repositories). For the recognizer without contracts, that left at most 27 of
the 1,092 production loops (2.5%, against 2.8%). With contracts, the 38 counted above are an upper bound.
The other new refusals were not checked against the published matches, so the true counts may be lower.

**Vendored code.** By the review's count, 311 of the 1,092 production loops are in `pip/_vendor` (copies
of other libraries) and 22 in reddit's and mitmproxy's `contrib` directories: 333 (30%). 9 of the 31
widened matches are in that code, and 4 of them are copies of matches already counted in requests and
rich. Outside it, 22 of 759 production loops matched (2.9%) before these fixes, and at most 20 (2.6%)
after, for the recognizer without contracts.

**Tests.** [`tests/test_loop_shapes.py`](../../../tests/test_loop_shapes.py) has 124 tests. Each refusal
has its own test, with the false meaning shown on a small input where it can be run, next to cases that
must still match. Each rule where contracts and outputs meet the refusals has tests that run a loop the
first merge of the two branches matched and show what that match got wrong, or that the reason for
refusing it holds. Three fixtures read a local twice and are now refusal cases: `search:let` and
`filter:continue+if` from the widened recognizer, and the contract fixture "regex filter", which kept its
match in `m` for both the test and the result. The fixtures now read their local once, or write both calls
out. A self-check generates 600 small loops, replaces each match by what its theorem names (a
comprehension, `sum`, `functools.reduce`, `next`, `any` or `all`) and compares the two on small inputs; it
fails on the recognizer from before the soundness fixes. A second batch of 900 adds `json.dumps`, `len`,
string methods, `print` and `logger.info`, and also checks that every line the loop writes is what one of
the listed effects gives for the item the loop is on; it fails on the first merge, which listed outputs
that read loop state as written. The Lean check of the eight theorems runs when `TQ_LEAN` names Lean
4.19.0 and is skipped otherwise.
