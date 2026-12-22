# Loop shapes in real repositories

## Summary (22 Dec 2026; track paused)

**Question.** Can loops in real code, and in the code coding agents write, be proved equal to
standard list functions, so that `tq` can say exactly what a loop computes?

**What is proved.** Five Lean files, all checked by Lean 4.19.0 with at most `propext`,
`Quot.sound` and `Classical.choice`. Each theorem holds for every loop body and every starting
value; a test kernel-checks every theorem the recognizer can cite.

| File | Shapes |
|---|---|
| [`tq/lean/LoopShapes.lean`](../../../tq/lean/LoopShapes.lean) | map, filter, count, sum (integers), fold, search with a default, any, all |
| [`tq/lean/DictShapes.lean`](../../../tq/lean/DictShapes.lean) | dict build (last write wins, insertion order), set build, group-by, filtered forms |
| [`tq/lean/MultiShapes.lean`](../../../tq/lean/MultiShapes.lean) | two independent accumulators, flat map, deduplication by key |
| [`tq/lean/WhileShapes.lean`](../../../tq/lean/WhileShapes.lean) | counting `while` loops as `for` loops |

**Recognizer.** [`tq/loop_shapes.py`](../../../tq/loop_shapes.py) matches Python loops to those
theorems and lists, with each match, what it assumes: the body is pure and raises nothing, operators
and methods are the builtin ones, contracts for library calls (json, re, os.path ...), output-only
`print` and logging, and, for accumulators that already hold a value, that they are builtin
containers. That last assumption is checked against the code: contradicted matches are dropped, the
rest are marked "confirmed" or "assumed". 114 tests, each recognized form run against an independent
Python meaning on all small inputs.

*Since this summary was written, every match passes [one gate](#one-gate-for-every-match-22-dec) of
soundness checks, the evidence check included (a contradicted match is now a refusal with its reason,
and "confirmed" needs the binding to be the only one in view); a [second review](#effects-the-claims-dropped-or-moved-second-review-22-dec)
made each claim evaluate what may change state where the loop does, and a seeded differential test runs
every match against its claim; a [third review](#reads-after-an-exit-rebindings-at-run-time-and-raising-exits-third-review-22-dec)
closed more ways a claim could be false with its assumptions holding; the tests number 347.*

**How far it reaches.** Share of production loops recognized, step by step (agent PRs were first
measured after the second step; a first run that cut snippets before a trailing `return` is not
shown):

| Step | Agent-added loops (41,889; AIDev sample) | Ten repositories (1,092) |
|---|---:|---:|
| Eight shapes, strict forms | not measured | 2.0% |
| Wider forms (local assignments, `continue`, `break` searches) | 3.3% | 2.8% |
| Contracts for library calls, output-only calls | 3.9% | 3.5% |
| Dict, set and group-by | 4.9% | 4.3% |
| Counting `while` loops | 4.9% | 4.3% |
| Two accumulators, dedup, flat map | 5.3% | 4.6% |
| Existing accumulators, branches, chained updates | 12.1% | 7.8% |
| Contradicted existing accumulators dropped | 12.1% | 7.5% |
| One soundness gate for every match | 9.5% (3,982) | 5.2% (57) |
| Second review: effects kept in order, outputs, returns | 9.5% (3,970) | 4.9% (54) |
| **Third review and the replay of both reviews** (current recognizer) | **9.5%** (3,963) | **4.9%** (54) |

*Every row above the gate's was measured before the [soundness fixes](#soundness-fixes-and-the-current-rules-22-dec)
and the [gate](#one-gate-for-every-match-22-dec), which refuse some of the matches those rows count and accept a
few loops they do not; see the status note below. The last three rows were measured with `recognize.py` and
`agent_prs.py` on the same repositories and row groups; the last is the current recognizer.*

**What was learned.**

- **Reading code as written beat new mathematics.** The largest step needed no new theorem: the
  proved lemmas already covered any starting value, and the gain came from accepting accumulators
  built up across a function, branches into one accumulator, and chained `+=`.
- **`while` loops reach nothing.** Real `while` loops scan with variable steps, poll, or test a
  state; plain counting loops are written as `for` loops, by agents and people alike.
- **The builtin-container assumption holds where it can be checked.** Against whole files, 84% of
  sampled agent matches are confirmed by the code and 1% contradicted (vendored code only); in the
  repositories 71% and 7%, every contradiction a visible non-builtin class, which is now refused.
- **The ceiling is effects and unmodeled calls.** Most of the remaining loops do I/O, `await`, call
  code with no contract, or mix shapes with control flow. Each further family has reached fewer
  loops than the last.

**What a match is, and is not.** A match proves that one loop computes a stated list function,
under stated assumptions. It is not a ranking certificate, it is not lowered into
`tq verify-change` (whose IR is sort/take), and it says nothing about escaped failures, which is
what Mainprise measures. It is a reviewer aid: with the gate, about one agent-written loop in ten gets an
exact, checked description.

**If the track resumes.** In order of expected reach: contracts for more library calls (the largest
remaining blocker after effects); lowering recognized loops into the `verify-change` IR so a match
can back a certificate; whole-file analysis in the agent pipeline (to confirm accumulators the diff
cannot see). Not recommended: more `while` models.

The sections below record each step in order, with its method, checks and numbers.

---

*22 Dec 2026. Exploratory measurement, not pre-registered. Step 3 of the plan after the sliced study
([`../sliced_extraction/`](../sliced_extraction/README.md)), which found 1,159 functions with loops
and none matching the five Lean-proved idioms.*

> **Status of the counts.** Every coverage count in this study was measured with an earlier version of
> the recognizer: before the [soundness fixes and the rules where they meet the contracts](#soundness-fixes-and-the-current-rules-22-dec),
> and before [one gate](#one-gate-for-every-match-22-dec) applied those checks to every match. That covers
> the ten repositories' 22 to 85 production matches and the agent pull requests' 1,382 (3.3%) to 5,054
> (12.1%) matches, with their breakdowns by agent, shape and PR title. The gate refuses loops those
> versions matched, and its one-pass reading of a body accepts a few they did not (a local set after the
> last write, an output inside an `if` that writes), so none of these counts is a bound for the current
> recognizer. The current recognizer's totals are the last row of the summary table: 54 of 1,092 production
> loops in the ten repositories and 3,963 of 41,889 agent-added loops (9.5%), in `results/recognized.json` and
> `results/agent_prs.json`. The per-step sections below keep their earlier counts, and the provenance counts
> (77 of 108 and 163 of 195 confirmed) were also measured before the gate.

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
([`results/recognized.json`](results/recognized.json); measured before the [soundness fixes](#soundness-fixes-and-the-current-rules-22-dec)
and the [gate](#one-gate-for-every-match-22-dec)):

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

**Results** ([`results/agent_prs.json`](results/agent_prs.json); measured before the soundness fixes and the
gate, see the status note at the top).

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

**Effect on coverage** (measured before the soundness fixes and the gate; see the status note at the
top).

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

## Dict, set and group-by loops (22 Dec)

Mapping builds are the largest group of plain agent-added loops (2,299), so they came next.

*The counts in this section were measured before the [gate](#one-gate-for-every-match-22-dec), which
refuses some of these matches (a running total as the value, a key from a carried counter).*

**Proofs** ([`tq/lean/DictShapes.lean`](../../../tq/lean/DictShapes.lean)). A Python `dict` is modeled
as a list of (key, value) pairs in insertion order; writing a present key replaces its value in place,
as CPython does. A `set` is a list without duplicates (its order is not modeled). Lean 4.19.0 checks,
with `propext`, `Quot.sound` and `Classical.choice` only:

- `dictLoop_lookup`, `dictLoop_mem_keys`: after `d[k(x)] = v(x)` for each item, `d[key]` is `v` of
  the last item whose key is `key`, and the keys are exactly the `k(x)`;
- `setLoop_mem`, `setLoop_nodup`: after `s.add(f(x))`, `s` holds exactly the `f(x)`, once each;
- `groupLoop_lookup`: after `d.setdefault(k(x), []).append(v(x))`, `d[key]` lists `v(x)` for every
  item with that key, in order;
- `foldl_guard`: a body under `if p(x):` is the same loop over `xs.filter p`, so each theorem also
  covers its filtered form.

**Recognizer.** `d = {}` or `dict()` with `d[k] = v`; `s = set()` with `s.add(e)`; group-by written
three ways: `d.setdefault(k, []).append(v)`, `defaultdict(list)` with `d[k].append(v)`, and
`if k not in d: d[k] = []` followed by `d[k].append(v)`. Each match also assumes keys are hashable
with agreeing `__eq__` and `__hash__`. 65 loop-shape tests pass with Lean: six dict fixtures are
checked on all small inputs against a dict comprehension, a set comprehension or an explicit
grouping, key order included, and four new near misses are refused (a write that reads the dict,
`defaultdict(int)`, a guard on a different key, an unknown call).

**Effect.**

| Population | Before | With dict shapes |
|---|---:|---:|
| Agent-added production loops (41,889) | 1,636 (3.9%) | **2,062 (4.9%)** |
| Ten repositories, production loops (1,092) | 38 (3.5%) | **47 (4.3%)** |

The new shapes add 234 dict builds, 133 group-bys and 59 set builds among agent loops. By agent:

| Agent | Loops added | Recognized |
|---|---:|---:|
| Claude Code | 22,604 | 1143 (5.1%) |
| OpenAI Codex | 5,916 | 328 (5.5%) |
| Copilot | 5,514 | 237 (4.3%) |
| Cursor | 4,317 | 230 (5.3%) |
| Devin | 2,142 | 87 (4.1%) |
| Google Jules | 1,396 | 37 (2.7%) |

Performance-titled PRs: 85 of 1,984 loops (4.3%).

**Checking.** In a random sample of 10 dict, set and group-by matches from Copilot's row group, all
10 had the right shape and parts (the `if k not in d` idiom, filtered set builds, inner loops of
nested loops). Several were the same loop added in different PRs, which counts once per PR.

**Reading.** Each step has bought about one point: the shapes alone 2.5%, widened 3.3%, with
contracts 3.9%, with dict shapes 4.9%. Recognized loops are still under a twentieth of what agents
write, and each claim is an equivalence about one loop.

## Counting while loops (22 Dec)

`while` loops are 2,563 of the 41,889 agent-added loops (6%). The idea was to prove once that a
counting loop is a `for` loop, so every shape above applies to it.

*The result below was measured before the [gate](#one-gate-for-every-match-22-dec), which now also
refuses a bound that is a non-int constant and lowers a counting loop inside another loop.*

**Proofs** ([`tq/lean/WhileShapes.lean`](../../../tq/lean/WhileShapes.lean)). `i = 0; while i < n:
...; i += 1` is modeled by recursion on `n - i`, so Lean sees that it ends. `whileCount_eq_range`
proves it equals a fold over `range(n)`, and `range_foldl_getD` that, when the body reads only `xs[i]`
with `n = len(xs)`, it equals a fold over `xs`. Lean 4.19.0 checks both with `propext` and
`Quot.sound`.

**Recognizer.** Such a loop is rewritten as a `for` loop when the counter starts at 0, the body ends
with `i += 1`, nothing else in the body writes the counter, the list or the bound, the body has no
`continue` (which would skip the step), and the counter is not read after the loop. Matches list the
two theorems and assume no change to the list through another name. 78 loop-shape tests pass with
Lean: five `while` fixtures checked on small inputs, and seven near misses (a `continue`, a second
write to the counter, a growing list, the counter read afterwards, a start at 1, no step, `<=`).

**Result: none.** No `while` loop in the ten repositories, and none of the 2,563 agent-added ones,
qualifies. A synthetic counting loop passed through the same snippet pipeline is recognized, so the
zero is not a measurement fault. In Cursor's row group, the 324 agent-added `while` loops were 162
comparisons that are in fact scanners (a step that varies or depends on a branch, `while i <
len(content) and content[i] != quote`, brace matching), 87 `while True` loops (polling, retrying),
and 75 loops on a state test (`while type_name in used_names`, `while not path.exists()`, `while not
shutdown.is_set()`). In the repositories, the 23 counting-style loops are parsers that advance by
field widths and binary searches. A plain counting loop is written as a `for` loop in Python, by
agents and people alike.

**Reading.** The theorems stand and the lowering is safe, but it reaches nothing here. What real
`while` loops do (scan with a variable step, poll with effects and time, search a state) needs a
loop-specific invariant or a model of effects, not a shared shape. The `while` route is closed for
this proof language.

## Two accumulators, dedup and flat maps (22 Dec)

The remaining multi-statement loops most often updated two things per item.

*The counts in this section were measured before the [gate](#one-gate-for-every-match-22-dec), which
refuses some of these matches (a second accumulator that reads the first, a carried item in a flat map,
a local both writes read).*

**Proofs** ([`tq/lean/MultiShapes.lean`](../../../tq/lean/MultiShapes.lean)), checked by Lean 4.19.0
with `propext` and `Quot.sound` at most (`foldl_prod` needs no axiom):

- `foldl_prod`: a fold over a pair equals the pair of the two folds. A loop that updates two
  accumulators, neither reading the other, splits into two loops, each matched by the shapes above.
- `flatLoop_eq`: `out.extend(g(x))`, or several appends per item, equals `xs.flatMap g`.
- `dedupLoop_out`, `dedup_sublist`, `dedup_nodup`, `dedup_covers`: after `if k(x) not in seen:
  seen.add(k(x)); out.append(x)`, `out` keeps the items of `xs` in order, no two share a key, every key
  of `xs` is present, and `seen` holds exactly their keys. (`out` depends on `seen`, so this is not
  two independent accumulators and needs its own proof.)

**Recognizer.** Two-accumulator bodies are split when each of the last two statements writes its own
accumulator and nothing reads the other's; the loop gives two matches on one line, each naming
`foldl_prod`. Two or more appends or extends to one list are merged into a single flat map, with
assignments between them inlined. Dedup is recognized as `if k not in seen: ...` and as `if k in seen:
continue` followed by the add and the append, in either order. 91 loop-shape tests pass with Lean:
eight new fixtures checked on small inputs against independent Python (dedup by first occurrence of
each key), and four new near misses (a second accumulator that reads the first, an append of the key
instead of the item, no `seen.add`, `seen` a list).

**Effect.**

| Population | Before | Now |
|---|---:|---:|
| Agent-added production loops (41,889) | 2,062 (4.9%) | **2,233 (5.3%)** |
| Ten repositories, production loops (1,092) | 47 (4.3%) | **50 (4.6%)** |

New among agent loops: 102 flat maps, 45 dedups and 24 two-accumulator loops. By agent:

| Agent | Loops added | Recognized |
|---|---:|---:|
| Claude Code | 22,604 | 1223 (5.4%) |
| OpenAI Codex | 5,916 | 360 (6.1%) |
| Copilot | 5,514 | 262 (4.8%) |
| Cursor | 4,317 | 259 (6.0%) |
| Devin | 2,142 | 90 (4.2%) |
| Google Jules | 1,396 | 39 (2.8%) |

Performance-titled PRs: 96 of 1,984 loops (4.8%).

**Checking.** In random samples from Claude Code's row group, all 13 checked matches were right: four
flat maps (including two appends with assignments between them), four dedups (with the add and the
append in either order), and five pairs (two maps; two float folds of a trapezoid rule; a float fold
with an integer counter, which carries the sum theorem's "integers" assumption).

**Reading.** This step added half a point (4.9% to 5.3%). Across all steps, the proved shapes now
reach about one agent-added loop in nineteen. Each further family has reached fewer loops than the
one before; what remains is mostly loops with effects (I/O, `await`), loops that call unmodeled
code, and loops whose bodies mix several of these shapes with control flow.

## Existing accumulators, branches and chained updates (22 Dec)

*The counts in this section were measured before the [gate](#one-gate-for-every-match-22-dec), which
refuses an existing accumulator that is visibly the iterable or read by the body and otherwise lists
that it assumes the two are different objects.*

**What still blocked plain loops.** [`remaining.py`](remaining.py) gives, for each plain agent-added
loop of a value shape that was still unmatched, the first reason that applies (row groups 0, 12 and
44; 1,961 loops; [`results/remaining.json`](results/remaining.json)):

| Reason | Loops |
|---|---:|
| other | 672 |
| accumulator set outside the snippet | 418 |
| nested loop | 252 |
| while loop | 123 |
| if/else | 118 |
| three or more names written | 117 |
| counter or update of a dict entry (d[k] = d.get(k, 0) + 1) | 98 |
| counter or update of a dict entry (d[k] += 1) | 65 |
| elif chain | 49 |
| try/except in the body | 22 |
| several exits | 15 |
| attribute write | 12 |

A sample of the "other" group showed mostly accumulators that already hold a value (a parameter, a
list with a first line, a dict being updated), several `+=` to one name, and writes into existing
dicts. "Accumulator set outside the snippet" is the same thing seen through the diff window.

**No new theorem was needed.** Every `_inv` lemma above already states the result for any starting
value, not only an empty one: the list ends as its old value followed by `[f(x) ...]`, the set holds
its old members and the `f(x)`, a dict entry is the last write or what it held before. The
recognizer now:

- cites those lemmas when an accumulator has no empty initializer. If the initializer is visible,
  its kind must fit the write (no `append` on a set, no `d[k].append` on `defaultdict(int)`);
  otherwise the match assumes a builtin list, dict or set, and that nothing else changes it during
  the loop. `self` and `cls` are refused, and so are slice stores;
- turns if/elif/else branches that each write one accumulator into one write with a conditional
  expression: `out.append(a if p else b)`; a flat map when some branch writes nothing; for `+=`, a
  fold that keeps the old value on a silent branch;
- turns several updates of one name (`s += a; s += b`) into one fold step, in Python's order.

105 loop-shape tests pass with Lean, including ten fixtures checked on small inputs from empty and
non-empty starting values, five near misses, and a test that kernel-checks every theorem the
recognizer can cite, file by file.

**Effect.**

| Population | Before | Now |
|---|---:|---:|
| Agent-added production loops (41,889) | 2,233 (5.3%) | **5,054 (12.1%)** |
| Ten repositories, production loops (1,092) | 50 (4.6%) | **85 (7.8%)** |

| Agent | Loops added | Recognized |
|---|---:|---:|
| Claude Code | 22,604 | 2,807 (12.4%) |
| OpenAI Codex | 5,916 | 737 (12.5%) |
| Copilot | 5,514 | 593 (10.8%) |
| Cursor | 4,317 | 610 (14.1%) |
| Devin | 2,142 | 216 (10.1%) |
| Google Jules | 1,396 | 91 (6.5%) |

Performance-titled PRs: 221 of 1,984 loops (11.1%).

**Checking.** Two hand checks of existing-accumulator matches: in the repositories, 13 of 14 were
right as stated, and one (`message[name] = value` in urllib3) writes to an HTTP message object, where
the "builtin dict" assumption is false; among agent loops (Copilot's row group), 14 of 15 were right,
and one read `self.add(item)` in a custom set class as a builtin set. That case is now refused and
the numbers above are from the run after the fix (10 matches fewer). The urllib3 kind of case cannot
be told apart without types, so it stays an assumption: a match reports what it assumes, and a
reader has to check that for the code at hand.

**Reading.** This was the largest single step: from 5.3% to 12.1% of agent-added loops, more
than all earlier steps together. It came from reading the code as it is written (accumulators built
up across a function, branches, chained `+=`), not from new mathematics. Much of it rests on the
"existing builtin container" assumption, which is usually true but checked here only by samples.

## Testing the "existing builtin container" assumption (22 Dec)

*The counts in this section were measured before the [gate](#one-gate-for-every-match-22-dec). The check
now runs inside it, and a match is "confirmed" only when the binding is the only one in view and an
annotation, a display or a call to a builtin of the right kind (not `m.dict()`, `deque()` or
`text.split()`), so fewer matches are confirmed than counted here.*

Most of the last step's gain rests on one assumption: an accumulator that already holds a value
before the loop is a builtin list, dict or set (or a number or string, for a fold). This section
checks it against the code.

**Method.** [`provenance.py`](provenance.py) finds the last binding of the accumulator's name before
the loop, in its function or else at module level, and classifies it. *Confirmed*: a builtin
literal, comprehension or constructor of the kind the write needs (`[]`, `dict()`, `defaultdict(list)`,
`sorted(...)`, `str.split` ...), or an annotation naming one (`list[str]`, `Optional[set]` ...).
*Contradicted*: an annotation or constructor naming another class, or a builtin of the wrong kind.
*Unknown*: no evidence (an unannotated parameter, an abstract annotation such as `Mapping`, a call's
result, an attribute). Nothing is run.

**Ten repositories** ([`results/provenance_repos.json`](results/provenance_repos.json); methods
included, so 108 matches): 77 confirmed (71%),
23 unknown (21%), 8 contradicted
(7%). Every contradiction is a real non-builtin class: HTTPHeaderDict, HTTPMessage, Message, RFC822Message, URLBuilder, UninstallPathSet.
The urllib3 case found by hand earlier is among them.

**Agent PRs** ([`agent_provenance.py`](agent_provenance.py),
[`results/provenance_agents.json`](results/provenance_agents.json)). The diff snippets rarely show
the binding, so 250 existing-accumulator matches were drawn at random from row groups 0, 8, 10, 12
and 44 (all six agents; seed 2026) and each file was fetched whole at its commit from
raw.githubusercontent.com. 195 could be checked: 163 confirmed
(84%), 30 unknown (15%), 2
contradicted (1%). Both contradictions are vendored third-party code that an
agent committed (a copy of sqlglot; pip inside a committed virtualenv), not loops agents wrote. Of the
other 55: 16 files could not be fetched, 8 loops were not found in the file, and 31 loops were matched
differently, or not at all, once the whole function was visible (for example, an accumulator whose
empty initializer sits above the snippet's window).

**Built into the recognizer.** `tq/loop_shapes.find` now runs the same check (given the module for
module-level bindings): a contradicted match is dropped, and the others carry
`accumulator_evidence`, "confirmed" or "assumed". 114 loop-shape tests pass with Lean, nine of them
on evidence (contradicted by annotation, by constructor, by the wrong builtin; confirmed by
annotation, optional annotation, earlier constructor, module-level dict; assumed for an unannotated
parameter or an abstract annotation).

| Population | Recognized | Existing-accumulator matches |
|---|---:|---|
| Ten repositories, production (1,092) | 82 (7.5%; 3 dropped as contradicted) | 26 confirmed, 6 assumed |
| Agent-added production loops (41,889), snippets only | 5,053 (12.1%) | 161 confirmed, 2,479 assumed |

In the snippets, most bindings are out of view, so most matches stay "assumed"; the full-file sample
above is the measure for them.

**Reading.** The assumption holds where it can be checked: about 84% of sampled
agent matches are confirmed by the code itself, and contradictions are rare (1%
in agent code, 7% in the repositories) and always name a visible
non-builtin class, which the recognizer now refuses. The remaining risk is the unknown fifth or so:
unannotated parameters and call results. Run on whole files, as a tool on a repository would, the
check confirms most matches outright.

## Limits

Ten open-source repositories, not agent pull requests. Shapes are syntactic: a loop labelled "search"
may also have effects (`flow.kill()` before `break`). One label per loop, by rule order. The
hand check covers 24 loops, before the final rule change.

## Soundness fixes and the current rules (22 Dec)

An independent review ran the widened recognizer on probe loops and found matches whose stated meaning
was false. The fixes were made on a branch of their own, alongside the contracts above, and then merged
with them; where the two meet, contract calls and output statements now pass the same checks as the rest
of the body. This section describes the rules as they stood after that merge, for the shapes of the
time; [the gate below](#one-gate-for-every-match-22-dec) now applies them to every shape, and the
docstring of [`tq/loop_shapes.py`](../../../tq/loop_shapes.py) states the exact rules.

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
requests, was measured before these fixes, before the rules where they meet the contracts and before the
gate below. None was
re-run here: the scans need the repositories and the AIDev data, which are not in this checkout. They are
being re-measured. Working with the repositories, the review found four published matches of the kinds
now refused: `rich/_pick.py:11` and its copy in `pip/_vendor` (the default `bool(value)` reads the loop
variable), mitmproxy's `net/http/cookies.py:61` (the default `(s[start:i + 1], i + 1)` reads it), and
distlib's `is_string_sequence` in `pip/_vendor` (`assert i is not None` reads it after the loop). The new
rules refuse each of these loops as the review and the published parts describe them (checked on
reproductions, not on the repositories). For the recognizer without contracts, that left at most 27 of
the 1,092 production loops (2.5%, against 2.8%). With contracts, the 38 counted above were an upper bound
for the recognizer of that merge.
The other new refusals were not checked against the published matches, so the true counts may be lower.

**Vendored code.** By the review's count, 311 of the 1,092 production loops are in `pip/_vendor` (copies
of other libraries) and 22 in reddit's and mitmproxy's `contrib` directories: 333 (30%). 9 of the 31
widened matches are in that code, and 4 of them are copies of matches already counted in requests and
rich. Outside it, 22 of 759 production loops matched (2.9%) before these fixes, and at most 20 (2.6%)
after, for the recognizer without contracts.

**Tests.** [`tests/test_loop_shapes.py`](../../../tests/test_loop_shapes.py) had 124 tests then. Each refusal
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

## One gate for every match (22 Dec)

The fixes above were written for the shapes of their time. The shapes added since (dict, set and
group-by builds, counting `while` loops, two accumulators, dedup, flat maps, existing accumulators,
branches and chained updates) each made their matches on their own path, and the checks did not reach
them. On probe loops a review found claims that were false with no listed assumption failing:

| Probe | Matched as | Loop | Claim |
|---|---|---|---|
| `t = t + x; d[x] = t` on [1, 2, 3] | dict, v = `t + x` | {1: 1, 2: 3, 3: 6} | {1: 1, 2: 2, 3: 3} |
| `n = n + 1; g.setdefault(n % 2, []).append(x)` on [1, 2, 3] | group, k = `(n + 1) % 2` | {1: [1, 3], 0: [2]} | {1: [1, 2, 3]} |
| a set build followed by `return s, x` | set | also returns the last item | says nothing about `x` |
| `prev = prev + xs[i]; out.append(prev)` in a `while` loop | map, f = `prev + xs_item` | [1, 3, 6] | [1, 2, 3] |
| `while i < 2.5` | fold over `range(2.5)` | three passes | TypeError |
| `out.append(xs[i])` with xs = {0: 'a', 1: 'b', 2: 'c'} | map over `xs` | ['a', 'b', 'c'] | [0, 1, 2] |
| `a = a + x; b = b + a` on [1, 2, 3] | fold, g = `b + (a + x)` | b = 10 | b = 6 |
| `out.append(prev); out.append(x); prev = x` on [1, 2, 3] | flat, g = `[prev] + [x]` | [0, 1, 1, 2, 2, 3] | [0, 1, 0, 2, 0, 3] |

Making the checks central turned up more of the same kind: a local read by both writes of a split loop
(`y = list(x)`), a chained update that reads the step before it twice, an `else: continue` branch read as
writing nothing although it skips a later append, an existing list that is the iterated list or that the
body reads through `alias = acc`, a group-by dict holding one list under two keys, `+=` on a parameter
matched as an existing fold, a rebound `set` whose `set()` was read as an empty set, `m.dict()` read as an
empty dict, a loop variable declared `global`, and an "existing" fold on a local set only after the loop.

**The gate.** One function, `_gate` in [`tq/loop_shapes.py`](../../../tq/loop_shapes.py), now turns every
claim into a match; no other code makes one. The body is read once (locals inlined, `continue` guards,
outputs set aside, the writes kept in order), and each way the loop may fit (one shape after merging its
writes, two accumulators, a dedup) is a claim that the gate checks on the loop as written and the parts
as claimed: carried state, an accumulator read by anything but its own fold step, values outside the
loop and the iterable reading what it sets, names it sets read after it or declared global, repeated
evaluation, in-place folds, rebound builtins and module names, `while` bounds, and visible aliasing of an
accumulator that already holds a value. A shape added later is checked the same way; a test replaces the
gate with one that marks its matches and checks that every fixture's match carries the mark. Seven of
the eight probes in the table are now refused. The sixth is matched with the assumption that fails on
it, "xs is a list, tuple or str: xs[i] is the i-th item that iterating xs gives"; where xs is visibly a
dict or set, the loop keeps its counter (`for i in range(len(xs))`) and the claim is what it does.

**New assumptions**, listed only where they apply: an accumulator that already holds a value is a
different object from the iterable and from every object the body reads; two such accumulators are
different objects; the lists an existing group-by dict holds are different objects; a `while` bound held
by a name is an int; `defaultdict` is collections.defaultdict when the imports are not given.

**Fixture changes.** The fixture "flat:lets" read its local `a` in both appends (`b = a + 1`), so the
claim evaluated `x * 2` twice; it is now a refusal case, and the fixture reads each local once. The other
fixtures keep their expectations; several existing-accumulator matches now also list the aliasing
assumption.

**The evidence check.** The check of an existing accumulator's binding, which came in from the shared
branch after the gate was written, runs inside the gate too: a binding that names another class or the
wrong builtin is a refusal with its reason (`message` holds a HTTPMessage before the loop ...), and a
match is "confirmed" only when that binding is the only one in view (bindings in nested functions do not
count) and an annotation, a display or a call to the builtin list, set, dict, frozenset, tuple or
sorted, or to collections.defaultdict by the imports. A parameter replaced by `[]` when it is None, a
list on one branch and another class on the other, `m.dict()` and `deque()` are now "assumed".

**Tests.** [`tests/test_loop_shapes.py`](../../../tests/test_loop_shapes.py) has 225 tests, all passing with
Lean. Each probe and each hole found since is a refusal test with the reason and, where it can be run, the
loop against the claim it had. A second generated-loop check builds 1,200 loops of the newer families
(dict, set and group-by builds, dedup, flat maps, branches, chained updates, two accumulators, existing
accumulators, `while` loops) with carried names, locals, guards, outputs and reads after the loop mixed
in, replaces each match by what its theorems say, and compares the two on small inputs with a fixed seed.

**Effect on the counts.** Not measured: the scans need the repositories and the AIDev data. See the
status note at the top.

## Effects the claims dropped or moved: second review (22 Dec)

A second review of the gate ran probes against what each match claims and found ten ways a claim could
be false with every listed assumption holding (F1 to F10 below), and nine loops refused although a claim
that is true exists (O1 to O9). The docstring of [`tq/loop_shapes.py`](../../../tq/loop_shapes.py) states
the rules as they now stand.

**What the claims got wrong.** Most of the findings share one cause. The assumptions say a body's
expressions run no user code, yet two kinds of builtin evaluation still change state: a subscript read
inserts a missing key into a `collections.defaultdict` (so do `%` formatting by key and a format field
with an index), and `in`, `list()`, `sorted()`, `sum()`, `any()`, `all()`, `min()` or `max()` of one
argument and `str.join` use up an iterator as far as they read. A claim that evaluates such an expression
fewer times, more times or at another point than the loop does is false.

| | Probe | What went wrong | Now |
|---|---|---|---|
| F1 | a dead local `y = table[x]`; a local read only after a `continue` guard or in the last `if` | the claim dropped the insertion, or made it only for items that pass | refused |
| F2 | `print(list(x))` before `out.append(list(x))` | the claim left out the output, which had used up the item first | refused |
| F3 | a search inside a `try` whose `finally` returns; a search in a generator | the claim said what the function returns, which the `finally` (or the generator) replaces | refused |
| F4 | `a += [len(acc)]` followed by `print(x)` | an output after an in-place fold hid it from the old check | already refused by the gate; test added |
| F5 | `import json` then `from . import json`, with the module given | the relative import was not recorded, so `json.loads` was read as the standard library's | refused |
| F6 | a loop variable or local declared `global` or `nonlocal` | code outside the function reads the value it is left with | already refused by the gate; tests added |
| F7 | `globals()['len'] = ...`, `globals().update(...)`, `setattr` on the module object, `exec`, with the module given | the module rebinds a builtin at run time, which the "builtins" assumption said was checked | refused |
| F8 | `os.replace(src, dst)`, `requests.get(u)` | module functions with no contract were read as string methods | refused |
| F9 | `print(x, file=s)`, `print(x, **opts)`, a logger keyword no contract lists | `file=` calls another object's `write()`; `**` may pass it | refused |
| F10 | a break search | its meaning said "returns", though the loop sets a variable | the meaning now says what it leaves in that variable |

**The rule for effects.** With no such change possible in the loop, the order and number of evaluations
cannot change a value under the assumptions, and nothing changes. With one, a loop is refused when its
claim leaves out an output statement, never evaluates a local or evaluates it where it is read instead of
where the loop sets it, reads a dedup or group-by guard's key once where the loop reads it twice, reads a
split loop as two passes, leaves open the order of two parts of a dict, set, group-by, flat map or
existing fold that may read state, evaluates a returning search's default after a test that may change
state, or keeps a `while` loop's counter (`range(len(xs))` takes the length once). The loop's own
accumulators are left out of this check, as is the list a lowered `while` loop indexes unless it is
visibly a defaultdict; that case is part of the `while_bound` assumption, which now says so.

Testing the fixes turned up three more holes of the same kinds, now refused: the builtins module written
to under another name (`import builtins as b; b.len = ...`, `import_module('builtins')`), a contract's
module function replaced by the code (`json.dumps = repr`, in the module or in the function, an import
inside the function included), and a module bound to another name and called through it (`o = os`, a
parameter default `o=os`, `sys.modules['os']`), where `o.replace(...)` renames a file.

**Accepted now.** Each is matched again because its claim is true, with a test that runs the loop against
the claim on small inputs:

- O1: a contract call through a module the function imports itself (`import json` inside it), when that
  import is the name's only binding in the function;
- O2: a local set in a `try` handler, `else` or `finally`: only what of the `try` may run after the part
  holding the loop counts as reading it;
- O3: a method named like a builtin it calls (`def max(self): ... max(...)`), when the module is given and
  shows it is a method: a class body's names are not visible in its methods;
- O4, O5, O6: a local read in two places, when its copies agree: nothing in the loop may change state,
  every copy but one is only tested (by `not`, a comparison, a condition, a format field), and no two
  copies meet in one operation. These are the fixtures "regex filter", `search:let` and
  `filter:continue+if`, refused since the first review. Two kept copies (`(y, y)`) or copies compared with
  each other (`y == y`, false for a list holding NaN) are still refused;
- O7: a name the loop sets and later code assigns again before reading it (`x = len(out)` after the loop);
- O8: a fold step split across a local that reads the accumulator (`y = a * 10; a = y + x`): the step reads
  the accumulator as the item starts, as the inlined step does;
- O9: a nested function's own local named like a loop local.

**Refused on purpose.** These claims could be true, but only by reasoning the gate does not do, and a
refusal only costs coverage:

- two parts of a dict, set, group-by, flat map or existing fold that may read state, when anything in the
  loop may change state, even where a guard rules the change out (`if key in d: result[key] = d[key]`);
- a returning search's default that reads state, after a loop whose test may use up an iterator;
- a split loop (two accumulators) when anything in it may change state;
- a local read in several places when anything may change state, or when two copies are kept or meet;
- a module function no contract covers, and any call through a name bound to a module that is not a
  contract call (`sep = os.sep; sep.join(...)` included, since `os.sep` might be a module);
- an output keyword other than print's `sep=`, `end=`, `flush=` and `file=` (sys.stdout or sys.stderr by
  the imports) and a logger's `exc_info=`, `stack_info=`, `stacklevel=` and `extra=`;
- a search that returns from a generator, or from inside a `try` whose `finally` may return, raise, break
  or continue;
- a method named like a builtin it calls when find() is not given the module (it may be a plain function).

**The differential test.** `test_every_match_agrees_with_its_meaning_under_adversarial_variants` builds
2,600 loops from two fixed seeds: a third from the first generated-loop check (the eight first shapes,
half of them with contracts and output statements), the rest from the second (dict, set and group-by
builds, dedup, flat maps, branches, chained updates, two accumulators, existing accumulators, `while`
loops). Their expressions include the ones above that change state, on int items or on items that are
iterators, with a defaultdict argument. Each loop gets one adversarial variant in turn: none, a name
read through an alias (also by an output), a builtin or module name rebound in the module or the
function, a name rebound in the loop body, the loop and what follows it in a `try` with a `finally`
(that passes, prints, writes, returns or reads a loop name), a name declared `global`, the function
nested with a name declared `nonlocal`, or an output with keywords (a `file=` that writes into the
defaultdict, `**`). Each loop goes to find() with nothing, with the module's bindings, or with the module,
and every source of loops gets every variant, kind of item and mode. Every match is run against what its
claim says on 40 small lists, each with an empty and a filled defaultdict; the two must return the same
thing (for a search, the loop's result against what the claim says the function returns, so a `finally`
that replaces both does not hide a wrong claim) and leave the same keys in the defaultdict, the same items
in each iterator and the same globals, and, for a `for` loop over int items, each line an output writes
must be one the claim's effects give for that item. The claim's builtins and contract modules are taken
from the builtins module and the standard library, as its assumptions say, so a rebinding that find() was
shown and missed is a difference. Only two differences are skipped, each explained by a listed
assumption: a body that raises, and a rebinding in the module when find() was not given the module. It
checks between 13 and 150 matched loops of each of the twenty families and each variant between 23 and
96 times, with over 16,000 runs where the state did change and 16,000 output lines. It takes 13 to 15
seconds on Python 3.11, 3.12 and 3.13. Against the recognizer before this round it fails: the claims of
195 of the loops disagree with the loops, among them the cases of F1, F2, F3, F7 and F9. Run with 60
other seeds (78,000 loops), it found no disagreement.

**Effect on the corpus.** On the top-level functions of the ten repositories, with each file's module
(the population of [`recognize.py`](recognize.py)), this round refuses five loops the gate matched before
and matches two it refused. The five are the refusals on purpose above: mitmproxy's `addons/tlsconfig.py:126`
(the default `SSL.NO_OVERLAPPING_PROTOCOLS` after `alpn in http_alpns`), `tools/console/palettes.py:128`
(k and v of a dict build), pip's `req/req_file.py:194` and distlib's `util.py:342` (a guarded `d[key]`
read in p and v), and pip's `req/req_uninstall.py:171` (a split loop with `in`). The two are lektor's
`i18n.py:43` and mitmproxy's `contentviews/_view_image/image_parser.py:56`, each a local tested and then
kept. The coverage shares are still not re-measured; see the status note at the top.

**Tests.** [`tests/test_loop_shapes.py`](../../../tests/test_loop_shapes.py) has 286 tests, all passing
with Lean on Python 3.11, 3.12 and 3.13. Each finding has a test that fails on the recognizer before this
round and passes now, with the loop run against its old claim where it can be run (F4 and F6 have
regression tests); each accepted loop has a test that runs it against its claim.

## Reads after an exit, rebindings at run time and raising exits: third review (22 Dec)

A third review of the gate sent 29 probes, in eight groups (below), where a loop was matched with a claim it
does not satisfy though every listed assumption held, and two loops refused although a true claim exists (OR1,
OR2). Each probe was run against the recognizer before this round; every one was real. The docstring of
[`tq/loop_shapes.py`](../../../tq/loop_shapes.py) states the rules as they now stand.

| | Probe | What went wrong | Now |
|---|---|---|---|
| A1, A2 | `continue` or `break` between an inner loop and the `return` after it | the check of what reads the loop's names stopped at the `return`, which these skip: the outer loop's next round or the code after it reads the loop variable | refused |
| A3, A4 | the loop and its `return` inside a `try` with a handler, or a `with contextlib.suppress(...)` | code before the `return` may raise; the handler or the exit swallows it and the function goes on to read the loop variable | refused |
| A5 | `finally: continue` around the loop | the `finally` cancels the `return`, and the next round reads the loop variable | refused |
| A6 | a counting `while` loop in an outer loop, `continue` before the `return` | the counter `i` is read in the outer loop's next round | refused |
| A7 | `sys._getframe().f_locals.get('x')` after the loop; a frame from `inspect.currentframe()` | a frame reads every local, as `locals()` does | refused; that no code outside the function reads the frame is a new listed assumption, "frames" |
| B1, B2 | `str.join(',', it)`, `bytes.join(b'', it)` | called unbound, join uses up its second argument; only `sep.join(it)` was checked | a state change, as `sep.join(it)` (`os.path.join(a, b)` is not one) |
| C1 to C4 | `defaultdict(list)` with `list` or `defaultdict` rebound in the module (C1), in an enclosing function (C2, C3), or in the builtins at run time (C4: `print.__self__.list = ...`, `builtins.__dict__.update(...)`, `builtins.exec(...)`, `sys.modules[__name__].__dict__.update(...)`, `locals()['list'] = ...` at module level) | the factory was taken for the builtin list | refused given the module; otherwise the match lists "builtins" for the factory and "modules" (or "defaultdict") for the class |
| R1 to R4 | `locals()['len'] = ...` and `locals().update(len=...)` at module level, `g.__globals__['len'] = ...`, `sys._getframe().f_globals['len'] = ...` | ways to write the module's names at run time that the check of the module missed | refused given the module |
| D1 to D3 | a search in a `try` whose `finally` calls `release()` or `sys.exit(0)`, or in a `with` whose exit raises | the exception replaces what the claim says calling the function returns | refused, unless the `finally` holds only `pass` and output of constants (`print('done')`), which the "output" assumption now says raises nothing |
| E1, E2 | `y = 1 if x else 0`, tested and then kept (a list filter, a set add) | the truth test of x ran twice in the claim and once in the loop, with no assumption listed: an item whose `__bool__` changes state gives another result | the test of `a if c else b`, a set display and a dict display's keys list "operators", whose text now names truth tests and hashing |
| P1, P2 | `a = a or x; a += x` (or `a += [len(ref)]`) from `a = 0` | after `a = a or x`, `a` may be the item, which `+=` changes in place | refused: an in-place fold only while every value the accumulator holds is immutable |
| M1 to M5 | `t = t + len(d); t = d[x] + t` and other chained updates | merged into `t = d[x] + (t + len(d))`, the claim evaluates `d[x]`, which inserts into a defaultdict, before `len(d)` | refused when the merged step would reorder what may change state |

The extended differential test (below) also caught a hole in this round's first fix for C2 and C3, before it
was committed: given a function from one parse of a source and the module from another, find() looked for the
functions around it by node identity, found none, and so missed a builtin an enclosing function rebinds. It
now finds the function in the module by kind, name and position, and raises ValueError for a module that does
not hold it.

Three notes of the review are also settled. A counting `while` loop read as `for i in range(n)` is refused, given
the module, when the module rebinds `range` (S1). A slice is no key: `d[a:b] = v` is no dict write, and a part
that is a slice is refused (S2). module_bindings() reads imports inside `if`, `try` and `with` at module level
(`try: import os`), so a call through such a name is a module function, not a string method (S3).

**The two refusals.** OR2, `if x not in seen: out.append(x)` followed by `seen.add(x)` for every item, is now
matched as a dedup: adding a key already seen changes nothing. A test runs it against its claim. OR1, `name =
x.strip()` followed by `if x in allowed: out.append(name)`, stays refused: the claim strips after the test, and
`in` may run a generator's code that changes x; no listed assumption excludes that. A test shows the loop and
the claim giving different results for such a generator.

**The differential test.** It now has twelve variants and five kinds of items. Three variants are new: the
loop in a `with` (whose exit may raise or swallow); code after the loop that goes on past its `return` (an
outer loop's `continue` or `break`, a handler, `contextlib.suppress`, a `finally: continue`, a frame read);
and the function nested in one that rebinds a name. The module rebinding takes each of ten forms in turn (an
assignment, a subscript or `update` through `globals()` or, at module level, `locals()`, a function's
`__globals__`, a frame's `f_globals`, `builtins.exec`, the module's `__dict__`, `print.__self__`), and a
`finally` may now raise. Items are ints, ints whose truth flips (for matches that do not assume builtin
operators), and iterators over ints, strings or bytes, with `str.join` and `bytes.join` called unbound among
the expressions. Eight families were added: truth tests kept in a list or a set, updates of a number or a
list that a merge would reorder, an in-place fold after `a = a or acc`, a dedup that adds after the test, and
a search and an `any` to wrap. Each copy of a module runs in a module of its own with builtins of its own, so
a rebinding of the builtins changes only that copy. It still runs 2,600 loops from the same two seeds and
takes about ten seconds on Python 3.11, 3.12 and 3.13. It checks between 8 and 119 matched loops of each of
the twenty families it tallies and each variant between 15 and 76 times, with about 11,000 runs where the
state changed, 7,400 output lines, 2,000 runs on items whose truth flips and 800 runs where the function
raised outside the loop. Against the recognizer before this round, the claims of 128 of its loops disagree
with the loops, covering every group above: each of A1 to A7, B1, B2, C1 to C4 (C4 through `builtins.exec`,
the module's `__dict__`, `print.__self__` and `locals()`), R1 to R4, a `finally` and a `with` exit that raise
(D1 to D3), E1, E2, P and M. Run with 30 other seeds (39,000 loops), it found no disagreement.

**Two more holes, found by replaying the reviews.** Running both reviewers' cases again on the repaired
recognizer found two holes this round had not closed. First, a fold's start that code between it and the
loop may change: `a = len(t)`, then `t = [9, 9]`, `t.append(9)`, `grow(t)`, `u.append(9)` with `u` the same
list, or any call. The claim reads `len(t)` where the loop starts, so it gave 5 or 7 where the loop gives 6.
Such a start is no longer taken (the rule is in the module docstring); the match describes the
accumulator from its value before the loop. Second, a loop split in two, `out.append(len(t))` and
`acc.append(x)` with `acc` a parameter: given one list as both `t` and `acc`, the loop gives `[0, 1, 2]` and
the claims `[0, 0, 0]`, and neither match listed an assumption that excludes it. Both now list "pair_alias",
whose text now says that an accumulator that held a value before the loop is a different object from every
object the other part reads. Each has a test that fails before the fix. In the ten repositories the same 198
loops are matched and the same 348 refused; one split loop (in poetry, which adds to a set it started outside
the loop) now lists "pair_alias" on both of its matches.

**Effect on the corpus.** On every function of the ten repositories (methods and nested functions included),
each with its file's module, the recognizer matches the same 198 loops and refuses the same 348 as before this
round. Every match now lists "frames"; five group-bys into a defaultdict also list "builtins" and "modules"
(for the factory and the class), a sixth "modules", and two dict builds "operators" (a conditional
expression, a dict display). Two refusals give another first reason: one now stops at `os.path.isfile`, which
has no contract, since `os.path.join` is known not to use up an iterator; the other iterates
`sys._current_frames()`, which reads every frame. The coverage shares are still not re-measured.

**Tests.** [`tests/test_loop_shapes.py`](../../../tests/test_loop_shapes.py) has 347 tests, all passing with Lean
on Python 3.11, 3.12 and 3.13. Each finding has a test that fails on the recognizer before this round and passes
now, with the loop run against its claim where the claim can be run.
