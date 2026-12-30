# Adversarial hunt: 340 old/new pairs written to fool Claim Check

**What it measures.** Whether the checker says "the versions differ" when they do and keeps quiet when they do not,
on code written to make it fail. Every pair is synthetic (written for the hunt) and runs only against the Python
standard library, each function in the checker's sandbox. This is a test of the engine, not an estimate of how
often real agent pull requests are wrong; that study stopped at its second pilot, before its main sample, and
publishes no such rate ([`../README.md`](../README.md)).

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

## Result (engine `901d8c8`, Python 3.13, 14 Dec 2026)

[`results.json`](results.json) has every verdict (348 changed functions in 340 pairs; one pair name,
`tuple-to-namedtuple`, appears in two files). Against the labels as written, 327 of 340 pairs agree. With the eleven
corrections below (`corrected_label` in `results.json`):

| Pairs | Tier-A counterexample | Tier-B counterexample (with a caveat) | No difference | Unknown |
|---|---|---|---|---|
| 164 whose versions differ | 140 | 22 | 2 (missed) | 0 |
| 176 whose versions behave the same | **0** | 56 | 117 | 3 |

- **No tier-A counterexample on a pair that preserves behavior.** Every counterexample reproduced in a fresh process.
- **162 of 164 real differences found** (99%), 140 of them at tier A.
- **Tier B is where the checker hedges.** It fired on 56 of the 176 behavior-preserving pairs (32%), each time with the
  caveat that says why:
  - 19: the results are equal under `==` and differ only in type, sign of zero, dict order or mapping type;
  - 28: the input is an edge case (NaN or infinity, the largest float, a subnormal float, an integer beyond 64 bits,
    a `bool` where an `int` is expected, a list out of the order `bisect` assumes);
  - 8: the old version's own order comes from iterating a set;
  - 1: more than one of these, or a stand-in for missing code.

  The hunt was written to provoke exactly these. Because tier B is this common on rewrites that are fine, the pull
  request comment folds tier B away from the headline, and only tier A sets a failing exit status unless
  `--fail-on B` is given.
- **Unknown on 3 behavior-preserving pairs:** a difference that came from set order or randomness and did not repeat
  in fresh processes, so it was not reported.
- **Time:** median 0.7 s per pair, 90th percentile 1.8 s, slowest 20.0 s; 5.9 minutes for all 340 on one core.
- **Repeatable.** A second run at the same commit gave the same verdict on all 340 pairs.
- **What changed since the run at `1d26361`:** 8 of the 340 pairs, all by the run at `346bb87`; none at `cc2bd51` or
  `901d8c8`.
  - Five rewrites gained a tier-B flag, each for a real difference on an input the search did not reach before:
    `S27-assoc` (`rate(5e-324, 1.0, 5e-324)` is `1.0` as `a * b / c` and `inf` as `a * (b / c)`), `M4-midpoint` (on
    two copies of the largest float, `(a + b) / 2` overflows to `inf` and `a / 2 + b / 2` does not) and
    `M4c-scale-percent` (`part / whole * 100` is `100.0` there and `100 * part / whole` is `inf`), all three because
    two parameters of one type now also take the same edge value together; `E4-reorder-product`
    (`cost(-9.633642573354239e-129, -969, 0)` is `0.0` one way and `-0.0` the other, on a generated input); and
    `Q6-complex-conj-idiom`, whose only difference, the sign of an imaginary zero, shows when the `int` `0` is passed
    where `float` is hinted, an input the boundary sweep now tries rather than one left to chance draws (the run at
    `346bb87` printed both results as `(1+0j)`; this run's report prints the old one as `(1-0j)`).
  - `D27-ceil-div-bigint` moved from tier B to tier A: `pages(-9007199254740993, -9007199254740992)` is `1` with
    `math.ceil(n / per)` and `2` with `-(-n // per)`, on integers within 64 bits, which is not an edge case.
  - `PCT1-percent-string` got a tier-A counterexample, and its label is wrong (below).
  - `fp_recursion_helper_frame` (a helper function adds a frame at each level of a recursion) went from unknown to no
    difference: every call now starts at the same depth with the same recursion headroom, so `depth_sum(997)`, which
    ran out of stack in the new version only when called from deep inside the search, returns in both.
- **One verdict depends on the checker's build.** `set-of-objects-order` was tier B, with the set-order caveat, at
  `c68e2e7` and in the run at `68f8428`, and unknown in every other run, `901d8c8` included. Its old version lists names in the iteration order
  of a set of objects, which follows their memory addresses, so whether the difference repeats in fresh processes
  can change with the checker's own code. Within one commit it did not change (both runs, and the run with installed
  packages, agreed). Either verdict fits the label, since a caller cannot rely on a set's order; neither is tier A.
- **With installed packages.** Run with `--packages installed` (the packages installed here imported for real),
  one verdict changes: `fp_exc_stub_mixin` loses its tier-B flag, which came from a stand-in for
  `requests.RequestException`. The published run uses stand-ins.
- **Under the present tier-A rule** ([Grade](../../../../docs/CLAIM_CHECK.md#grading): tier A also needs an input
  the old version accepted, or rejected by a check of the changed function's own, and every argument of a kind
  the code declares). Run with the rule and with the engine just before it (`68f8428`), 8 pairs move
  from tier A to tier B and no other verdict changes but `set-of-objects-order`, tier B in the run at `68f8428`
  and unknown in the run with the rule, as in the table (its verdict depends on chance; see above). Of the 164
  real differences, 132 are now tier A and 30 tier B; the 176 behavior-preserving pairs are as in the table.
  - 6 pairs where both versions reject the input with different exceptions and the old version's rejection
    came from a function it calls or from Python itself (`D19-mean-int-type`, `D28-float-decimal-parse`,
    `EX1-int-via-decimal`, `max-ties-last`, and the corrected labels `B1-bytes-of-int` and
    `max-key-sorted-reverse`);
  - 1 where the old version rejected the input through a function it calls (`int('1.5')`) and the new one
    accepts it (`F1-int-float-long-digits`);
  - 1 whose argument is an object built from how the code uses it (`eq-without-isinstance`).

  Five pairs whose old version rejects the input by a check of the changed function's own stay tier A: the
  corrected label `BIG1-raise-limit-weak` (its own `raise`, whose limit the new version raises), `fn_exc_hierarchy` (its
  own exception class lost the base an `except` caught it by), `fn_sysexit_code` (its own `sys.exit` with
  another status), and `eager-to-lazy-validation` and `fn_generator_lazy_validation` (its own `raise`, now only
  while the result is read).

### Labels we corrected

Reading the code behind each disagreement showed eleven labels to be wrong; the checker's verdict stands in each, with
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
| `PCT1-percent-string` | same | `share(4503599627370469, 99)`: past 2\*\*53, `part / whole * 100` and `100 * part / whole` round differently, giving `'4549090532697444.0%'` and `'4549090532697443.0%'`. |

The labels in `pairs/` are left as written, so the run above can be repeated as is; the corrected count is the
uncorrected one with these eleven flipped.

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
