# Adversarial hunt: 340 old/new pairs written to fool Claim Check

**What it measures.** Whether the checker says "the versions differ" when they do and keeps quiet when they do not,
on code written to make it fail. Every pair is synthetic (written for the hunt) and runs only against the Python
standard library, each function in the checker's sandbox. This is a test of the engine, not an estimate of how
often real agent pull requests are wrong; that study is planned and has not run ([`../README.md`](../README.md)).

## The pairs

Three files under [`pairs/`](pairs/), written in rounds by AI agents asked to break the checker, each pair labelled
`same` or `differ` by what a careful reviewer would say:

| File | Pairs | What they target |
|---|---|---|
| [`values.json`](pairs/values.json) | 142 | numbers, strings, rounding, exceptions, precedence, big integers, bytes |
| [`collections.json`](pairs/collections.json) | 88 | ordering, sorting stability, sharing, iterators, mapping types, `bisect` |
| [`objects_environment.json`](pairs/objects_environment.json) | 110 | classes, properties, caches, enums, dataclasses, decorators, module state, closures, generators, environment |

`same` pairs are rewrites that preserve behavior but trip a naive comparison: a loop turned into `sum()`, a class
moved to another module, `functools.wraps` added, a context manager rewritten as a class, a private cache. `differ`
pairs are real differences that are easy to miss: a stale `cached_property`, a list moved to the class and shared
between instances, a dropped `except` base class, a time-zone switch, a cache moved from the instance to the class.

## Scoring

[`run_hunt.py`](run_hunt.py) runs every pair and judges the pair as a whole:
- a `same` pair is **wrong** if any changed function gets a tier-A counterexample (tier B, which carries a caveat
  such as an edge-case input, is allowed: the rewrite may really differ there);
- a `differ` pair is **wrong** unless some changed function gets a counterexample. An "unknown" verdict, or no
  verdict at all, counts as a miss.

```sh
python research/studies/claim_check/hunt/run_hunt.py research/studies/claim_check/hunt/pairs/values.json --json out.json
```

## Result (engine `2e09927`, Python 3.13, 13 Dec 2026)

[`results.json`](results.json) has every verdict (348 changed functions in 340 pairs; one pair name,
`tuple-to-namedtuple`, appears in two files). Against the labels as written, 328 of 340 pairs agree. With the ten
corrections below (`corrected_label` in `results.json`):

| Pairs | Tier-A counterexample | Tier-B counterexample (with a caveat) | No difference | Unknown |
|---|---|---|---|---|
| 163 whose versions differ | 138 | 23 | 2 (missed) | 0 |
| 177 whose versions behave the same | **0** | 49 | 124 | 4 |

- **No tier-A counterexample on a pair that preserves behavior.** Every counterexample reproduced in a fresh process.
- **161 of 163 real differences found** (99%), 138 of them at tier A.
- **Tier B is where the checker hedges.** It fired on 49 of the 177 behavior-preserving pairs (28%), each time with the
  caveat that says why:
  - 20: the results are equal under `==` and differ only in type, sign of zero, dict order or mapping type;
  - 18: the input is an edge case (NaN or infinity, an integer beyond 64 bits, a `bool` where an `int` is expected,
    an iterator, a list out of the order `bisect` assumes);
  - 8: the old version's own order comes from iterating a set;
  - 3: more than one of these, or a stand-in for missing code.

  The hunt was written to provoke exactly these. Because tier B is this common on rewrites that are fine, the pull
  request comment folds tier B away from the headline, and only tier A sets a failing exit status unless
  `--fail-on B` is given.
- **Unknown on 4 behavior-preserving pairs:** a difference that came from set order or randomness and did not repeat
  in fresh processes, so it was not reported.
- **Time:** median 0.55 s per pair, 90th percentile 1.5 s, slowest 14.7 s; 4.8 minutes for all 340 on one core.
- **Re-run after the coverage fix.** The verdicts are those of engine `4eca740` for every one of the 340 pairs;
  the fix for a removed `else:` (`2e09927`) changed none of them.

### Labels we corrected

Reading the code behind each disagreement showed ten labels to be wrong; the checker's verdict stands in each, with
the input that shows it:

| Pair | Label | What the code does |
|---|---|---|
| `S24-private-cache-reciprocal` | same | `Weights([]).normalize()`: the new version divides by zero where the old returned `None`. |
| `S28-clamp` | same | `clamp(1.0, hi=-1.0)`: the two versions disagree when `lo > hi` (and on NaN). |
| `E3-reciprocal-perf` | same | `normalize([], 0.0)`: the new version computes `1.0 / total` first and raises `ZeroDivisionError` where the old returned `[]`. |
| `B1-bytes-of-int` | same | `byte(-1)`: `bytes([n])` raised `ValueError`, `n.to_bytes(1, 'big')` raises `OverflowError`, which `except ValueError` no longer catches. |
| `BIG1-raise-limit-weak` | same | The upper limit went from 4000 to 5000: `power_of_ten(4001)` returns where the old version raised `ValueError`. |
| `max-key-sorted-reverse` | same | `longest([])`: `max()` raised `ValueError`, `sorted(...)[0]` raises `IndexError`. |
| `use-existing-cached-property` | same | `describe()` now reads the cached `area`: once `h` changes after the first read, it shows the stale area. |
| `float-rounding-plus-mapping-type` | same | The result became a `defaultdict(float)`: looking up a missing key returns `0.0` instead of raising `KeyError`. |
| `D06-mod-and-precedence` | differ | `n & 1 == 0` parses as `(n & 1) == 0` in Python, so the rewrite is equivalent. |
| `dataclass-slots-super` | differ | On Python 3.13 the two versions behave the same. |

The labels in `pairs/` are left as written, so the run above can be repeated as is; the corrected count is the
uncorrected one with these ten flipped.

### What it still misses

Two differences, each outside what the checker takes as an input:
- **`simplequeue-contents`.** The new version fills a `queue.SimpleQueue` in reverse order. A `SimpleQueue` cannot be
  read without consuming it, so the checker does not compare its contents.
- **`fn_env_var_renamed`.** The new version reads `TIMEOUT` instead of `MYAPP_TIMEOUT`. Environment variables are not
  inputs, and both are unset in the sandbox, so both versions return the default.

### How the hunt changed the engine

Each round's misses became fixes and regression tests in [`tests/test_claimcheck.py`](../../../../tests/test_claimcheck.py).
An earlier scoring counted an "unknown" verdict on a `differ` pair as acceptable and a pair with no verdict as
nothing; scored strictly as above, the engine as of commit `84c7a3e` agreed with 316 of 340 labels and abstained on 11
pairs that do differ. Commit `e828b25` fixed all 11 (cached properties, enum methods, name-mangled methods,
inherited constructors and dataclass fields, a method pulled up into its base class, functions registered by a
decorator, a stand-in in an `X | None` annotation, `__eq__` behind `isinstance`, and state kept between calls), each
with a regression test. That left three misses. Commit `4eca740` fixed one of them, `fn_registry_setdefault`:
`_REGISTRY[name] = handler` became `_REGISTRY.setdefault(name, handler)`, which differs only when one name is
registered twice with different handlers. The A/A control copy had run only the inputs that showed a difference, so
its history fell behind the old copy's; after the first difference in state, 113 of 200 inputs looked
nondeterministic and were set aside. The control now replays the inputs it missed before it is used, and the
earlier-call search tries inputs that share argument values first. The checker now reports
`register('', ''); register('', None)  # the second call differs` at tier B (the registry is private). No other
verdict in the hunt changed.
