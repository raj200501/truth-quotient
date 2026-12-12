# Sliced extraction on real repositories

*12 Dec 2026. Exploratory measurement, not pre-registered. The design is described in
[docs/SLICED_VERIFICATION.md](../../../docs/SLICED_VERIFICATION.md).*

**Question.** How many real functions does sliced mode let a proof attempt reach, compared with
strict mode? Of those, how many does the current proof language actually cover?

**Data.** 10 of the 22 repositories from the `optimize_in_the_wild` scan, at the same commits:
requests, flask, httpx, lektor, rich, reddit, scrapy, poetry, mitmproxy and pip. That is 3,046
parseable Python files and 11,171 top-level functions. The per-repository function counts match that
scan exactly.

**Method.** [`scan.py`](scan.py) parses every file and never imports or runs it. It records four
things for each top-level `def`:
- whether strict mode's module check passes;
- whether the sliced module check passes, and which import-time statements it lists as assumptions;
- whether full extraction succeeds in each mode;
- whether the function contains a loop, recursion, or one of the five Lean-proved idioms with a
  parameter as the bound.

The sliced module check is applied to the names each function reads, because its body may still be
outside the proof language.

## Results

[`results/scan.json`](results/scan.json); units are top-level functions.

| Repository | Functions | Strict gate | Sliced gate | Sliced, no assumptions |
|---|---:|---:|---:|---:|
| requests | 146 | 0 | 92 | 0 |
| flask | 519 | 12 | 187 | 0 |
| httpx | 524 | 0 | 451 | 0 |
| lektor | 930 | 1 | 497 | 4 |
| rich | 835 | 38 | 702 | 0 |
| reddit | 528 | 14 | 414 | 19 |
| scrapy | 1,114 | 16 | 767 | 2 |
| poetry | 2,038 | 9 | 1,205 | 13 |
| mitmproxy | 1,348 | 88 | 1,033 | 23 |
| pip | 3,189 | 69 | 1,516 | 9 |
| **Total** | **11,171** | **247 (2.2%)** | **6,864 (61.4%)** | **70 (0.6%)** |

- **Full extraction:** 0 functions in strict mode and 1 in sliced mode
  (`scrapy/spiders/crawl.py:43 _identity_process_request`, which returns its first argument), with 31
  listed assumptions.
- **Loops:** 1,159 functions (10.4%) contain a loop, and 41 (0.4%) call themselves. None matches one
  of the five proved idioms.
- **Remaining sliced refusals:**

  | Reason | Functions |
  |---|---:|
  | Decorated function (the decorator replaces it) | 2,706 |
  | `__import__` reachable from the module or a package initializer (mostly pip's vendoring) | 899 |
  | Attribute write on an object the function reads (mostly tests) | 327 |
  | `sys.modules` | 148 |
  | A name the function reads is bound more than once | 110 |
  | `eval` | 39 |

- **Most common assumption kinds,** counted as functions with at least one assumption of that kind:

  | Kind | Functions |
  |---|---:|
  | Third-party import | 5,838 |
  | Local import outside the slice | 5,236 |
  | Decorator | 4,157 |
  | Assignment | 3,083 |
  | Class | 2,471 |
  | Call | 1,507 |

## Reading

- **The fix works for its target.** Module-level code no longer makes whole modules unknown: 61.4% of
  functions now reach a proof attempt, against 2.2% before, and each one carries a located list of
  what was not modeled.
- **The next bottleneck is the proof language, not the gate.** Only one function extracts, and no
  loop in the sample matches the five idioms. The co-founder's note advised measuring coverage before
  building. On this evidence, loop invariant mining should wait until the proof language covers more
  ranking forms: key functions, `reverse=True` and methods.
- **Limits.** These are ten open-source repositories, not agent pull requests. The note also proposed
  sampling the 2.1% of agent PRs titled as performance changes; that measurement is not done here.

## Reproduce

Clone each repository at the commit in `results/scan.json` (`git fetch --depth 1 origin <sha>`), then
run:

```bash
python3 research/studies/sliced_extraction/scan.py /path/to/requests /path/to/flask > results/scan.json
```

It takes about 25 seconds on CPU for all ten repositories.
