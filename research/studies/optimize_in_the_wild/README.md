# `tq optimize` on real codebases (exploratory; runs of 12 and 15 Dec 2026)

**Question.** Does `tq optimize` find and apply anything in real Python codebases, and when it applies a rewrite, does
that help?

**Short answer.**
- **No unmodified real code qualified in strict mode.** Across 22 public repositories the strict-mode extractor
  accepted 0 of 191,468 top-level functions. This study has no sliced-mode scan.
- **First run (12 Dec, strict mode, prefix rule only).** Two hand-adapted versions of real code passed end to end
  inside local clones of Sentry and PostHog: a Lean-checked proof, an applied commit on a local branch, and a fixed
  point on the second pass. Both rewrites were slower than the code they replaced (0.22× and 0.69×).
- **Second run (15 Dec, sliced mode, both rules).** The heap rule was applied to the hand-adapted PostHog copy and
  measured 3.16× faster, in one run on one machine, on a synthetic workload. The heap rule has no Lean proof: it rests
  on the documented heapq contract and differential tests. The commit is on a local branch of a local clone. The real
  PostHog function passes a dict view, which the guard rejects, so at the real call site the original body would run.
  Sentry was refused; the Reddit case was checked and not applied, because neither rule was faster.
- **Both runs predate the fixes of 22 Dec 2026** (section 5) and were not repeated after them.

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
- **Carry-over.** Uncommitted symlinks are now copied as links, not as the files they point to. (Since 22 Dec, only
  tracked files are carried over; see section 5.)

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
| PostHog `top_extensions` (unordered, like `Counter.items()`) | **applied heap rule, 3.16× faster** on this workload; fixed point on the second pass | checked, 0.67× | checked, **3.16×** | 78: the heapq contract, 76 local imports in `posthog/models/__init__.py`, 1 in `posthog/__init__.py` |
| Reddit `top_subreddits` (rows already in rank order) | checked, **not applied**: neither rule was faster | checked, 0.24× | checked, 0.78× | n/a |

What the 3.16× is, and is not:
- **A hand-adapted copy, not PostHog's code.** The adapted function takes a list of (count, extension ID) pairs, with
  extension names interned to integers. The real function sorts `extensions.items()`, a dict view, which the heap
  guard rejects (it admits only lists), so at the real call site the original body would run.
- **A synthetic workload.** 12 unordered lists of 10 to 10,000 posts (`workload("counter_items", 3)` in
  `run_adapted.py`, seed 7). Only the six lists of 1,000 or 10,000 posts are long enough for the fast path (at least 512
  posts). The total is a sum over the 12 lists, and the three 10,000-post lists take most of it: in a re-timing of the
  original function alone on 22 Dec, about 94%.
- **One run on one machine**, with `--rounds 3`, committed on a local branch (`tq/optimize-posthog-v2`) of a local
  shallow clone. Nothing was proposed upstream.
- **No Lean proof.** The heap rule rests on the documented heapq contract and differential tests.
- **Before the fixes of 22 Dec 2026**, and not repeated after them (section 5).
- **Its branch is no longer recognized as a tq rewrite.** The rewrite on `tq/optimize-posthog-v2` was generated on
  15 Dec, by code whose heap guard had the earlier docstring (the guard's text did not change between the commit that
  added the heap rule and the fixes). The fixes of 22 Dec 2026 changed that docstring, and tq recognizes a guard by its
  whole AST, docstring included, so the current tq does not recognize this rewrite. On a fixture repository with the
  earlier guard text, a rerun reads the rewritten function as ordinary code, which is outside the supported subset, so
  it reports `unknown`, not `already_optimized`, in strict and sliced mode, and rewrites nothing
  (`tests/test_optimize.py`). The PostHog branch itself was not rerun.

What the second run shows:
- **The Sentry refusal is correct, and it is new.** Sliced mode checks the package initializers that run before the
  module. Strict mode never read them, because the adapted module had no imports.
- **Reddit is now accepted.** The first run refused it because its package `__init__.py` runs imports. It is now
  checked, and it is correctly left alone, because sorting already-sorted rows takes linear time.
- **The heap rule needs its type guard.** On NaN scores, `heapq.nsmallest` and `sorted(...)[:k]` disagree in 3,214 of
  8,301 small cases: 1 to 4 posts, scores NaN, 0 or 1, every ID order, every `k < n` (`nan_disagreement.py`,
  `results/nan_disagreement.json`, CPython 3.13.18). The count depends on the Python version: 2,490 of the same 8,301
  on CPython 3.12.3 (`results/nan_disagreement_py312.json`). This README said 3,054 of 8,199 before 22 Dec 2026; no script for
  that count was kept, so it is not reproducible from the repository.
- **A bug this found (fixed).** A rerun on an unchanged repository crashed when its default branch name already
  existed. It is now reported as `unknown`, with the reason.

## 5. Fixes after these runs (22 Dec 2026, runs not repeated)

A review found defects in `tq optimize` that these runs did not exercise. They were fixed on 22 Dec 2026; the runs above
were not repeated, so their numbers are as measured before the fixes.
- **Name check.** The generated guard and fast path read builtins (`len`, `all`, `type`, ...), `heapq` and helper
  names through the module's globals, while tq checked them with the real builtins. A module that bound `len` or `all`
  itself could get a rewrite that raised on every call or returned the wrong top-k. tq now refuses such modules. The
  three adapted modules pass this check on their own text; whether those clones contain a top-level module named
  `heapq` or `operator` (which the heap rule now also refuses) was not rechecked.
- **`--apply` commits tracked files only.** It used to carry every untracked, not-ignored file (a `.env`, earlier
  output) into its carry-over commit. `run_adapted.py` commits its adapted module first, so its inputs are tracked.
- **Labels.** The heap rule's record is now `check-record.json`, not `certificate.json`, and its commit has a
  `TQ-Basis` trailer instead of a proof-hash trailer. The heap guard's docstring no longer says a certificate binds
  it; because of that change, heap rewrites applied before 22 Dec are no longer recognized (section 4).
- **`run_adapted.py`** now has a `__main__` guard, so importing it (for `workload`) runs nothing.

## Reproduce

Not run as part of the 22 Dec fixes. `results/scan.json` pins every repository's URL and commit; a plain
`git clone --depth 1` gets whatever is newest instead, so fetch the pinned commit:

```sh
mkdir -p data/cache/optimize-in-the-wild/repos/sentry && cd data/cache/optimize-in-the-wild/repos/sentry
git init -q && git fetch --depth 1 https://github.com/getsentry/sentry 9026f46ae68838c6273b813b9781629d783716c2
git checkout -q FETCH_HEAD && cd -       # posthog: 91bf421c3992a75773e7b2a5194978f76b57fa22, reddit: 753b17407e9a9dca09558526805922de24133d53
python -I research/studies/optimize_in_the_wild/scan.py data/cache/optimize-in-the-wild/repos/sentry
TQ_LEAN=$(command -v lean) python research/studies/optimize_in_the_wild/run_adapted.py            # first run (strict, prefix rule)
TQ_LEAN=$(command -v lean) python research/studies/optimize_in_the_wild/run_adapted.py --sliced   # second run
python research/studies/optimize_in_the_wild/nan_disagreement.py --output research/studies/optimize_in_the_wild/results/nan_disagreement.json
```
`run_adapted.py` expects the sentry, posthog and reddit clones under `$TQ_SCRATCH/repos` (default
`data/cache/optimize-in-the-wild`). It commits its adapted module into each clone and creates applied worktrees next to
them. `nan_disagreement.py` needs no data or network.
