# `tq optimize` on real codebases (exploratory, 12 Dec 2026)

**Question.** Does `tq optimize` find and apply anything in real Python codebases, and when it applies a rewrite, does
that help?

**Short answer.**
- **No unmodified real code qualified.** Across 22 public repositories the extractor accepted 0 of 191,468 top-level
  functions.
- **Two hand-adapted versions of real code passed end to end** inside the real Sentry and PostHog checkouts: a
  Lean-checked proof, an applied commit, and a fixed point on the second pass.
- **Both applied rewrites were slower than the code they replaced.**

This is an exploratory study, not pre-registered and not in RESULTS.md.

## 1. Scan of unmodified code (`scan.py`, `pattern.py`)

- **What it ran.** `scan.py` runs the tq extractor (`tq.python_subset.extract`) on every top-level function of a
  repository. `pattern.py` counts every `sorted(...)[:N]` expression anywhere, methods and tests included.
- **Repositories.** 22 public repositories, pinned in `results/scan.json`: home-assistant core, django, fastapi,
  flask, httpx, lektor, mitmproxy, netbox, pip, poetry, posthog, pydantic, reddit (archive), requests, rich, saleor,
  scrapy, sentry, sqlalchemy, streamlit, wagtail and zulip.

| | Count |
|---|---|
| Python files parsed | 83,903 |
| Top-level functions | 191,468 |
| Functions the extractor accepts | **0** |
| `sorted(...)[:N]` sites anywhere (methods and tests included) | 187, of which 160 are in PostHog |

**Why every function was rejected.**
- **The file is rejected before the function is looked at.** The extractor rejects any module that runs anything at
  import time. That rule caused 159k of the rejections (module-level `import`), 15k (module-level assignment), 5k
  (class) and 3k (module-level `if`).
- **Even the sites that do exist don't match.**
  - They rank attributes, dictionary values, durations or dates, not `(-score, id)` with a unique integer
    tie-breaker.
  - Most use `reverse=True` with no tie-breaker.
  - They sit inside methods or bodies with side effects.

Closest real matches (same shape: descending count, unique tie-breaker):
- Sentry `anomaly_detection/inputs/measurements.py`: `sorted(counts, key=lambda env: (-counts[env], env))[:MAX_ENVIRONMENTS]`.
  The rows come from a Snuba query already ordered by `["-count()", "environment"]` and are sorted again in Python.
- Sentry `tagstore/snuba/backend.py`: `sorted(vals.items(), key=lambda kv: (-kv[1]["count"], str(kv[0])))[:value_limit]`.
- PostHog `models/integration_repository_cache.py`: `sorted(extensions.items(), key=lambda item: (-item[1], item[0]))[:TOP_EXTENSION_COUNT]`.

## 2. Adapted real code, inside the real repositories (`run_adapted.py`)

**Method.**
- Each of three real sites was rewritten by hand into the supported subset as a new module in its own repository.
  Their IDs are interned to integers, and Reddit gets the tie-breaker its original leaves unspecified.
- The new module was committed in each real repository.
- `tq optimize --apply` was run against the full checkout, followed by a second pass over the applied worktree.
- Each case had a workload shaped like its data:
  - Sentry and Reddit: rows already in rank order, as a database `ORDER BY` returns them, with one case in three
    perturbed.
  - PostHog: unordered `Counter.items()`.

| Case (repo files) | Result | Fast path on workload | Speed vs original |
|---|---|---|---|
| Sentry `busiest_environments` (24,077) | **applied**: proof checked, fixed point reached | 8 of 12 | **0.22×** (slower) |
| PostHog `top_extensions` (79,233) | **applied**: proof checked, fixed point reached | 0 of 12 | **0.69×** (slower) |
| Reddit `top_subreddits` (1,357) | refused, `unknown`: `r2/r2/__init__.py` runs imports, so the rank helper's import cannot be modelled | n/a | n/a |

**Bug this found (fixed).**
- **Symptom.** `tq optimize` refused any repository that contained a symlink anywhere. PostHog has dozens of
  `CLAUDE.md` links, and Reddit has links among its static assets.
- **Fix.** Only unknown inputs among the function's dependencies now block a run, and the extractor already refuses to
  read those.
- **Carry-over.** Uncommitted symlinks are now copied as links, not as the files they point to.

## 3. Why the rewrite is slower

Timings of the generated guard against the original sort with `top-k = 8`. These are single ad hoc `timeit` runs in a
cloud container.

| Input | n | Original `sorted(...)[:8]` | Guard alone | Guard passes |
|---|---|---|---|---|
| already sorted | 10,000 | 1.5 ms | 5.3 ms | yes |
| already sorted | 100,000 | 22 ms | 89 ms | yes |
| top 8 ranked, rest shuffled | 100,000 | 67 ms | 92 ms | yes |
| random | 100,000 | 71 ms | 47 ms | no (falls back, so the total is 47 + 71 ms) |

**The guard alone costs more than the sort it is meant to skip, in every case where it passes.**
- **On sorted input.** CPython's Timsort is written in C and already runs in linear time on sorted input. The guard is
  also linear, but in Python, and it validates the type of every element.
- **What the cost model misses.** The model counts list-slot writes and rank-key evaluations. It does not distinguish C
  work from Python work, so "minimum in the cost model" does not predict a wall-clock win here.
- **What to change.** A rewrite rule needs either a guard that is cheap compared with the sort (for example, checked at
  the data source instead of on every call), or a cost model calibrated to the runtime.

## 4. Second run, 15 Dec: sliced mode and the heap rule (`run_adapted.py --sliced`)

**What changed in `tq optimize`.**
- **Sliced extraction is available.** Main's `--sliced` mode (see `docs/SLICED_VERIFICATION.md`) lists import-time
  code as assumptions instead of refusing the whole file.
- **There is a second rule.** `heap` rewrites the call to `heapq.nsmallest`, behind a guard costing O(1) plus C-level
  type scans.
- **The tool chooses by measurement.** It checks every rule, measures each one on the workload, and applies the
  fastest, only if that beats the original.

Same three adapted cases, same workloads, same upstream commits (`results/adapted-v2.json`):

| Case | Result | Prefix rule | Heap rule | Assumptions listed |
|---|---|---|---|---|
| Sentry `busiest_environments` | refused: `src/sentry/__init__.py:64` calls `__import__()`, which could rebind modeled names | n/a | n/a | n/a |
| PostHog `top_extensions` (unordered `Counter.items()`) | **applied heap rule, 3.16× faster**; fixed point on the second pass | checked, 0.67× | checked, **3.16×** | 78: the heapq contract, 76 local imports in `posthog/models/__init__.py`, 1 in `posthog/__init__.py` |
| Reddit `top_subreddits` (rows already in rank order) | checked, **not applied**: neither rule was faster | checked, 0.24× | checked, 0.78× | n/a |

What the second run shows:
- **The Sentry refusal is correct, and it is new.** Sliced mode checks the package initializers that run before the
  module. Strict mode never read them, because the adapted module had no imports.
- **Reddit is now accepted.** The first run refused it because its package `__init__.py` runs imports. It is now
  checked, and it is correctly left alone, because sorting already-sorted rows takes linear time.
- **The heap rule needs its type guard.** On NaN scores, `heapq.nsmallest` and `sorted(...)[:k]` disagree in 3,054 of
  8,199 small cases.
- **A bug this found (fixed).** A rerun on an unchanged repository crashed when its default branch name already
  existed. It is now reported as `unknown`, with the reason.

## Reproduce

```sh
git clone --depth 1 https://github.com/getsentry/sentry data/cache/optimize-in-the-wild/repos/sentry   # etc.
python -I research/studies/optimize_in_the_wild/scan.py data/cache/optimize-in-the-wild/repos/sentry
TQ_LEAN=$(command -v lean) python research/studies/optimize_in_the_wild/run_adapted.py            # first run (strict, prefix rule)
TQ_LEAN=$(command -v lean) python research/studies/optimize_in_the_wild/run_adapted.py --sliced   # second run
```
`run_adapted.py` expects the sentry, posthog and reddit clones under `$TQ_SCRATCH/repos` (default
`data/cache/optimize-in-the-wild`). It commits its adapted module into each clone and creates applied worktrees next to
them.
