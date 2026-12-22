# Lean-checked verification track

*Full guide, moved verbatim from the repository README on 10 Dec 2026; only relative link paths were adjusted for this
folder. "Earlier agent-report research remains below" referred to that README; that research is now summarised in
[the README](../README.md) and [research/RESULTS.md](../research/RESULTS.md).*

**Update (12 Dec 2026):** `tq verify-change --sliced` models only each function's dependency slice, lists unmodeled import-time code as located assumptions instead of refusing the module, and lowers Lean-proved loop and recursion idioms. See [SLICED_VERIFICATION.md](SLICED_VERIFICATION.md).

### Lean-checked verification of code changes

*Find a checkable condition under which Python operations are correct and provably minimal in an explicit cost model.*

**Status:** research prototype. The connected pipeline turns Merkle worktree changes into source-derived Lean obligations for a restricted Python sort/take subset. It now synthesizes a fresh-list shortcut and proves its minimum operation count under a condition. Correctness, optimality, workload coverage, measured runtime, and unknowns are separate results. Earlier agent-report research remains below.

#### Prove an operation minimum

For a reference `sorted(posts, key=rank_key)[:k]`, the pipeline enumerates small sort/take expressions, rejects incorrect proposals on small inputs, emits Python, re-extracts its operations, and generates `optimization/Optimality.lean`. Lean checks both conditional equivalence and a universal lower bound. Enumeration finds a proposal; it does **not** establish optimality.

Under **B** (the prefix is sorted and outranks the tail), the generated `posts[:k]` returns the right result and has cost `m = min(k, n)`. Every equivalent expression returning a fresh outer list costs at least `m`. The theorem covers **all finite nesting depths** in this grammar:

```text
e := input | sorted(e, key=rank_key) | e[:k]
```

The explicit unit-cost model charges one operation per output-list slot write or rank-key evaluation. Slicing pays `min(k, len(e))` writes. Sorting pays `len(e)` output-slot writes, `len(e)` key evaluations, and an arbitrary nonnegative internal sorting charge `S(e)`, which can include comparisons and additional moves. The proof holds for **every** `S`. Header allocation, variable bindings, control/index overhead, CPU instruction counts, and wall-clock time are outside this model. This is a trusted abstract interpretation of Python builtins, not a proved CPython cost semantics.

The fresh-list requirement matters: returning `posts` is ineligible even when `k >= n`. The source reader also checks that its cost expression includes every executed sort/slice; unused expensive assignments cannot inherit the slice's minimum certificate.

The body minimum assumes B. `optimization/Guarded.py` validates the domain and checks B at runtime, with the reference as fallback. A second theorem includes an arbitrary common guard/validation cost `G` and proves a minimum among bodies using that **same guard and fallback**. It does not establish the best guard strategy or the fastest Python implementation. The actual wrapper is benchmarked separately, with validation and condition-check costs included.

```sh
tq verify-change --base HEAD --worktree /path/to/checkout \
  --file feed/posts.py --function top_posts --require-optimality
```

`--require-optimality` exits 2 if any selected supplied candidate lacks a checked conditional minimum proof. Without it, exit status concerns conditional correctness certificates. The report distinguishes a synthesized minimum from the user's supplied candidate: `sorted(posts[:k], key=rank_key)` can receive a correctness proof under `dominates` while its optimality remains **unknown**. A generated slice suggestion for that function has the narrower B condition; it does not inherit the broader coverage.

The report gives workload coverage for A and B, exact body cost, the proved lower bound, and a zero optimality gap on covered inputs. Outside B, optimality is unknown; a successful fallback is not an optimality proof. Coverage is a measured workload fraction, not a probability that arbitrary code is correct.

Run the [reproducible operation-optimality experiment](../research/studies/operation_optimality/run_demo.py):

```sh
python research/studies/operation_optimality/run_demo.py
```

#### Apply a checked rewrite to a worktree (`tq optimize`)

`tq optimize` closes the loop: snapshot → checked rewrite → measured choice → new worktree. It takes one function in the current checkout (uncommitted state included) as its own reference. If the function lowers to `take(sort(posts), k)`, it builds one candidate per rule, checks each, measures each on the workload, and applies the fastest, **only if it measured faster than the original** (by any margin: there is no noise threshold). Every rewrite keeps the original body as the fallback behind a generated guard.

| Rule | Fast path | Why it is equal to the original | Guard cost | Optimality | Record |
|---|---|---|---|---|---|
| `prefix` | `posts[:k]` | Lean: `optimized_guarded_equivalent` under condition B, for the IR lowered from the source. The guard's agreement with condition B is checked by tests, not proved | O(n) in Python (domain check and condition B) | Lean-checked minimum `min(k, n)` in the operation-count model | `certificate.json` |
| `heap` | `heapq.nsmallest(k, posts, key=...)` | No Lean proof. The documented heapq contract, plus differential tests; sliced extraction lowers the fast path to the same IR and runs it on every small input | O(1) for `k`, then two C-level type scans | Not claimed: the Lean cost model has no heap operation | `check-record.json` |

```python
def top_posts(posts, k):
    if _tq_top_posts_heap_guard(posts, k):        # int k with 0 <= k < n, n >= 512, plain-int scores and IDs
        return heapq.nsmallest(k, posts, key=rank_key)
    ranked = sorted(posts, key=rank_key)          # original body, unchanged
    return ranked[:k]
```

```sh
tq optimize --file feed/posts.py --function top_posts                     # dry run: checks, timings, optimize.patch
tq optimize --file feed/posts.py --function top_posts --sliced --apply    # files with imports; commit in a new worktree
tq optimize --file feed/posts.py --function top_posts --rule prefix --allow-slower --in-place
```

- **Options.**
  - `--rule auto` (the default) checks both rules. `--rule prefix` or `--rule heap` checks only that one.
  - The `prefix` rule needs Lean. The `heap` rule does not, because it has no Lean proof.
  - `--sliced` uses sliced extraction ([SLICED_VERIFICATION.md](SLICED_VERIFICATION.md)), so modules with import-time code are accepted. Their import-time statements are reported as assumptions, located by line in the rewritten file.
  - `--allow-slower` applies the fastest checked rewrite even if the original is faster.
- **Why the heap guard checks types.** On NaN scores, `heapq.nsmallest` and `sorted(...)[:k]` disagree in 3,214 of 8,301 small cases: 1 to 4 posts, scores NaN, 0 or 1, every ID order, every `k < n` ([`nan_disagreement.py`](../research/studies/optimize_in_the_wild/nan_disagreement.py), CPython 3.13.18; 2,490 of the same cases on CPython 3.12.3). So the heap guard admits only lists whose scores and IDs are plain ints. A test confirms that a guard checking only `k` is rejected. (This page said 3,054 of 8,199 before 22 Dec 2026. No script for that count was kept, so it is not reproducible from the repository.)
- **What the rewrite's equality rests on.** Outside each guard the original body runs unchanged. Inside it, the fast path returns what the original would return, under these assumptions:
  - **Prefix rule.** Lean proves the rewrite of the IR under condition B. The AST lowering from Python to that IR, the template recognition, and the generated guard's agreement with condition B are trusted, or checked by tests; none of them is proved.
  - **Heap rule.** There is no Lean proof. Equality rests on the documented heapq contract (`nsmallest(k, xs, key=f) == sorted(xs, key=f)[:k]` when the keys are totally ordered) and on the differential tests below.
  - **Names.** The guard and the fast path read builtins, `heapq` and helper names through the module's globals when they run, and the heap guard imports `operator.itemgetter`; tq checks them with the real builtins and modules. The builtins they read are `type`, `list`, `int`, `all`, `len`, `min`, `range`, `sorted`, and `tuple` (tuple posts) or `dict` and `set` (mapping posts) for the prefix rule; and `type`, `list`, `int`, `len`, `set`, `map`, `Exception`, `__import__` and `sorted` for the heap rule. tq refuses, as `unknown` with the names and lines, a module that contains one of the forms below. The match is syntactic, and only the target module is read.
    - **Bindings.** One of those builtins bound as a module global: at module level (`def`, `class`, assignment, `del`, import, `for`, `with`, `except ... as`, ...), or in a function or class body that declares it `global`. A local variable, parameter or class attribute of the same name is not a module global and is not refused. Also refused: `heapq` (heap rule), the guard or a rank helper not bound exactly once.
    - **Imports.** A star import (`from m import *`), or an import of or from the builtins module (`import builtins`, `from builtins import ...`). Also an import, in any form, of `sys` or, for the heap rule, of `heapq` or `operator` (or a submodule of one) in a class body (`class C: import heapq as h`, `from sys import argv`): the class attribute it binds (`C.h`) is not a name the other forms follow.
    - **Outside the subset.** tq rewrites only a module that calls none of `exec`, `eval`, `compile`, `setattr`, `delattr`, `globals`, `locals`, `vars` or `__import__`; does not reference `__builtins__`, `__globals__` or `sys.modules`; does not import `importlib`. security-check holds a module to the same sentence; [its guide](SECURITY_VERIFICATION.md#trusted-boundary) lists where the two checks differ. By syntax:
      - *Calls.* Every read of one of those names, called or not: `compile(...)`, `run = exec`, `functools.partial(setattr, obj, "name")`. The name counts whatever the module binds it to, since tq matches names, not bindings (and syntax cannot show that a module-level binding has run): `compile(pattern)` after `from re import compile` is refused, and so is a parameter or local variable named `vars` that a function reads. An attribute of that name is not such a read: `re.compile(pattern)` and `model.eval()` pass. `setattr(self, key, value)`, `delattr(self, key)` and `vars(self)` are refused; `self.key = value` and `self.__dict__` pass. At module level `locals()` is the module's globals, as `globals()` is.
      - *References.* The name `__builtins__`; an attribute named `__builtins__` or `__globals__`, of any object, also as `getattr(x, "<name>")` with that literal name; and `sys.modules`, as the attribute `modules` of `sys` or of a name an import statement binds to `sys` (`import sys as s; s.modules`), as `getattr(sys, "modules")`, or imported by name (`from sys import modules`).
      - *Imports.* An import statement of `importlib` or of a submodule of it: `import importlib.util`, `from importlib import resources`, `from importlib.metadata import version`.
    - **Other dynamic access.**
      - A call of `reload()` or `importlib.reload()`.
      - An attribute named `__self__`, `f_builtins`, `f_globals` or `f_locals`, of any object, also as `getattr(x, "<name>")` with that literal name. A builtin function's `__self__` is the builtins module, so `abs.__self__.__dict__['all'] = ...` needs no import.
      - `importlib.import_module` or `importlib.__import__`, matched as `sys.modules` is above.
      - A special method that sets or deletes an attribute, as `setattr` and `delattr` do: an attribute named `__setattr__`, `__delattr__`, `__set__` or `__delete__`, of any object, also as `getattr(x, "<name>")` with that literal name: `heapq.__setattr__("nsmallest", f)`, `object.__setattr__(operator, "itemgetter", f)`, `super().__setattr__(name, value)`, `type(f).__code__.__set__(f, code)`. This also refuses ordinary code: a frozen dataclass whose `__post_init__` calls `object.__setattr__(self, "ident", ident)`, or a class whose `__setattr__` calls `super().__setattr__`.
      - A way to install a trace or profile function, which runs at every call or line. A trace function can set `f_lineno` and so skip the guard, and the fast path then runs on any input: an attribute named `settrace`, `setprofile`, `settrace_all_threads`, `setprofile_all_threads`, `_settraceallthreads`, `_setprofileallthreads`, `_trace_hook`, `_profile_hook` or `monitoring`, of any object (`sys.settrace(f)`, `threading.settrace(f)`, `sys.monitoring.register_callback(...)`), also as `getattr(x, "<name>")` with that literal name, or imported from `sys` or `threading` (`from sys import settrace`).
      - `getattr(x, name)` with a computed name, or with the name `"__dict__"`, where `x` may hold a module, a builtin or a function (defined below): `getattr(abs, name)`, `getattr(top_posts, name)`. This also refuses read-only code anywhere in the target module, which makes the rewrite `unknown`: `getattr(logging, name.upper())`, `getattr(type(x), name)`, `getattr(HANDLERS, name, None)` with a module-global `HANDLERS`, `getattr(str, name)`. A local alias is still not detected: `m = logging; getattr(m, name)` passes.
    - **Attribute writes.** A write or delete of an attribute (`x.a = ...`, `del x.a`, `setattr(x, "a", ...)`, `delattr(x, "a")`) where:
      - the attribute has the name of a global the generated code reads (the builtins above, the name the fast path uses for `heapq`, the guard, a rank helper), or is `nsmallest` or `itemgetter` (heap rule), whatever `x` is. Syntax cannot show that `x` is not the builtins module, so this also refuses ordinary code in any class of the module: `self.type = kind` refuses both rules, and `self.map = {}` refuses the heap rule;
      - `x` starts with a name the generated code reads (`heapq.nsmallest = ...`) or, for the heap rule, with `heapq`, `operator` or a name an import statement binds to one of them (`import operator as op; op.itemgetter = ...`), whatever the attribute;
      - the attribute is `__code__`, `__defaults__` or `__kwdefaults__`, of any object;
      - the attribute name is computed (`setattr(x, name, ...)`, `delattr(x, name)`, `vars(x)`, any use of `x.__dict__`) and `x` may hold a module, a builtin or a function.

      `x` *may hold a module, a builtin or a function* when it starts with a module-global name, a name an import statement binds in any scope (`import sys` inside a function), or the name of a builtin (`abs`, `object`; also where a local variable has that name), or when it does not start with a name (`f().__dict__`, `d[k].__dict__`). A name bound only inside a function, class body, lambda or comprehension, and not by an import (a parameter, a local variable, a class attribute), is not refused: `getattr(self, name)` and `self.__dict__` pass (a call of `setattr`, `delattr` or `vars` is outside the subset above, whatever the object).
    - **Shadowing modules.** For the heap rule, a repository module named `heapq` or `operator` that could shadow the standard-library one.

    Not detected, and assumed not to happen: another module that patches builtins, `heapq`, `operator` or this module's names, or installs a trace function that skips the guard; and, in this module, any route the forms above do not match. Known routes of that kind:
    - an alias held by such a local name: a parameter or local variable that holds a module, a builtin or a function, or an object reached through one (`self.m`), used with a computed attribute name (`def patch(m): m.__dict__[name] = ...`, called with `heapq`); and an alias of `sys` or `importlib` made by assignment (`s = sys; s.modules`);
    - a module reached as an attribute of another object (`os.sys.modules`);
    - a function that looks up an attribute, a module or a namespace from a string or an object, or runs code from a string (`operator.attrgetter("__self__")(len)`, `operator.methodcaller("__setattr__", "nsmallest", f)(heapq)`, `inspect.getmodule(len)`, `pkgutil.resolve_name("builtins")`, `gc.get_referrers(len)`, `timeit.timeit("import builtins; ...")`), and `ctypes`;
    - a library function that installs a trace function (a debugger started with `pdb.set_trace()`, `breakpoint()` or the `set_trace()` of a `bdb.Bdb` subclass);
    - a library function that sets an attribute or an item it is given by name (`functools.update_wrapper(heapq.nsmallest, f, assigned=("__code__",))`, `unittest.mock.patch("heapq.nsmallest", f)`);
    - code objects built at run time (marshal, the function type): `type(lambda: 0)(marshal.loads(data), {})()` runs code that no line of the module shows. Refusing the function type would refuse ordinary code, since it is `type(f)` of any function and `type(a)(b)` or `self.__class__(...)` build ordinary objects;
    - `getattr` called under another name (`g = getattr`, `map(getattr, ...)`); the names of the subset rule are refused wherever they are read;
    - a special method that reads an attribute, called directly, which does what `getattr` does (`object.__getattribute__(len, "__self__")`).
  - **Changed after the fifth review.** The class-body import form (under Imports) and the special-method and trace-function forms (under Other dynamic access) are new. Each was a way to patch `heapq` or skip the guard that left the rewrite `applied`; [SECURITY_VERIFICATION.md](SECURITY_VERIFICATION.md#changes-after-the-fifth-review) lists the same gaps in security-check.
  - **Reach cost of the name check.** Measured parse-only with Python 3.13 (3.12 gives the same counts) with [`reach.py`](../research/studies/security_verification/reach.py) on the 3,045 Python files that parse and decode as UTF-8 in the ten repositories of [the sliced-extraction study](../research/studies/sliced_extraction/README.md): a function `top_posts` is appended to each file, and the name check runs on the rewritten module. It accepted 2,843 modules for the prefix rule and 2,841 for the heap rule before the fourth review's rules, 2,731 and 2,729 after them, and 2,721 and 2,719 after the fifth review's. On Python 3.11, five mitmproxy files that need newer syntax do not parse, so the counts are 2,717 and 2,715 of 3,040. The fifth review's rules refuse the same 10 more modules for each rule. 9 call a special method that sets an attribute: `object.__setattr__(self, ...)`, which sets an object's own attribute (3), `super().__setattr__(...)` in a class's `__setattr__` (2), `x.__setattr__(...)` of another object (3) and a descriptor's `__set__` (1). 1 starts a debugger with its `settrace`. No module imports `sys`, `heapq` or `operator` in a class body.
  - **Not compared.** Time, memory and recursion depth. The guard, and on the heap fast path `heapq.nsmallest`, are Python-level calls, so the rewrite can need more stack depth than the original; near the recursion limit it can raise `RecursionError` where the original would not. Once a list passes the heap guard's length and `k` checks, the guard reads each post's score and ID by item access before either path runs, so for posts whose item access has side effects, those side effects can happen more often than in the original.
  - The rewritten function matched the original's values and exceptions on every input listed below. That is test evidence; it does not show that the rewrite never raises where the original did not.
- **Checks before anything is written.**
  - The rewritten text must match its own template, recognised by AST:
    - the guard helper equals the generated one for its rule;
    - the fast branch lowers to the rule's expression;
    - the remaining body lowers to the reference.
  - The name check above, on the rewritten file. It runs before the Lean step and before any test.
  - Each guard must agree with its stated condition on 14,685 small inputs, 162 stress inputs (512–1,024 posts, heavy ties, sorted, reversed and shuffled orders) and every workload case.
  - The rewritten function must match the original's values and exceptions on all of those inputs, and on 14 inputs outside the domain: NaN, floats, mixed ID types, and negative, float and `None` values of `k`.
- **`--apply`.**
  - Runs `git worktree add -b tq/optimize-<function>-<root>` next to the checkout (or at `--into` and `--branch`), at `HEAD`. An existing path or branch is reported, not overwritten.
  - Carries over uncommitted changes to tracked files only: the files in the Git index, including newly added ones. They are committed in the new worktree as `tq: carry over uncommitted changes to tracked files`. tq checks that the new tree's Merkle root equals the root of the observed tracked files (`TQ-Baseline-Root`), so the parent commit holds the checked function and every file the checks read.
  - Untracked files (a `.env`, scratch output) are never copied or committed. The report lists the untracked files that are not ignored under `applied.untracked_not_carried_over`. If the checks read an untracked file, `--apply` refuses (`unknown`, with `untracked_inputs`) and suggests `git add` or `--in-place`.
  - Commits the single-file rewrite with `TQ-Rule`, `TQ-Basis`, `TQ-Baseline-Root` and `TQ-Candidate-Root` trailers. `TQ-Basis` states what equality rests on. Only a `prefix` commit also has `TQ-Proof-Artifacts-SHA256`, the hash of its Lean artifact hashes; the heap rule has no proof artifacts, so its commit has no such trailer.
  - If any step fails once the worktree is requested, `git worktree add` included, tq removes the new worktree, deletes the new branch, and records what it removed under `removed` in the report.
  - The user's checkout is not touched.
- **Fixed point.** Before reporting `applied`, tq reads the applied file again: it must recognise its own template there and pass the name check. Only then is `fixed_point` true; otherwise it is false and the run is `unknown`. A later run on a function that is already a tq rewrite reports `already_optimized` (with `fixed_point: true`) only if its module still passes the name check, and `unknown` if not.
  - Recognition compares the guard helper's whole AST, docstring included, with the helper tq generates now. The fixes of 22 Dec 2026 changed the heap guard's docstring, so a heap rewrite applied before them is no longer recognised: a later run on it reads the rewritten function as ordinary code, which is outside the supported subset, so it reports `unknown`, not `already_optimized`, and rewrites nothing. The prefix guard's text did not change.
- **Freshness per function.** The record (`certificate.json` for the prefix rule, `check-record.json` for the heap rule) holds the function's slice and hashes of the code around it ([SCOPE.md](SCOPE.md#freshness-of-a-record)). `tq scope --check-certificate` accepts either file and runs no repository code. It names what changed.
  - **Stale** when a node of the slice changes, joins it or leaves it; when an external or unresolved name is read or no longer read; when the import-time code (module-level statements, class bodies, decorators, signatures) of a file holding a node of the slice changes, for example a later top-level `rank_key = ...`; or when any other file the extractor read changes, for example a package's `__init__.py`.
  - **Unknown** when the record has no slice or an earlier slice format (`tq-slice-v1` or `tq-slice-v2`; run `tq optimize` again). Also when hashes differ but a file of the record could not be analysed here (a recursion or memory limit), or the record was made on another Python version and a file of the record does not parse here or one of the two versions is not 3.11, 3.12 or 3.13.
  - **Current** when only function bodies outside the slice change, or files that hold no node of the slice and that the extractor did not read. Edits that reach the function only at run time (`getattr`, registries, monkey-patching) or through a gap SCOPE.md lists are not seen, and neither are upgrades of third-party or standard-library code, which is named, not hashed. It checks whether that code changed, not the proof or the checks behind the record.
- **Speed is measured, not assumed.** The numbers below come from the [exploratory study](../research/studies/optimize_in_the_wild/README.md): one run each, on one machine, before the fixes of 22 Dec 2026, not repeated after them.
  - **Prefix rule: slower everywhere we measured.** Its guard scans the list in Python, which costs more than CPython's sort (0.22×–0.69× in the study's two runs).
  - **Heap rule: faster on unordered input with at least 512 posts, in one run.** It measured 3.16× on a hand-adapted copy of PostHog's top-extensions code: rewritten into the supported subset, with (count, extension ID) pairs, extension names interned to integers, and a list as input. The workload was synthetic: 12 unordered lists of 10 to 10,000 posts. Only the six lists of 1,000 or 10,000 posts are long enough for the fast path, and the three 10,000-post lists take most of the total time. The rewrite was committed on a local branch of a local clone, not proposed upstream, and the heap rule has no Lean proof. The real PostHog function passes `extensions.items()`, a dict view, which the guard rejects, so at that call site the original body would run.
  - This page earlier also gave 4.26× on a fixture of 2,000–100,000 random posts. No script or result file for that number is in the repository, so it is not reproducible from the repository.
  - **Heap rule: slower on input that is already sorted** (0.78× on the hand-adapted Reddit case, with a synthetic workload ordered as a database `ORDER BY` returns it). Sorting already-sorted data takes linear time.
  - The choice is made per workload, so the workload should look like production data.
- **Exit codes.** 0 for `checked` (dry run), `applied` or `already_optimized`. 2 for everything else: `no_rule`, `unknown`, and `checked_not_applied` (checked, but not faster).
- **Not yet covered.** `verify-change` does not lower the guarded template, so running it on the applied commit reports `unknown` for that function. Extending the Lean IR with a guarded node would let it re-prove the applied commit independently. A Lean lower bound for heap selection (every correct top-k must read every key) is also open.
- **On real code.** See [the exploratory study on 22 public repositories](../research/studies/optimize_in_the_wild/README.md). In strict mode the extractor accepted none of 191,468 top-level functions. With sliced mode and the heap rule, a hand-adapted copy of PostHog code got a rewrite measured at 3.16× on a synthetic workload, committed on a local branch of a local clone of the PostHog repository (one run, before the fixes of 22 Dec 2026; see the caveats under "Speed"). The heap rule has no Lean proof.

#### Verify actual code changes

The connected pipeline reads real baseline and worktree source files. Merkle differences select changed and affected Python functions; a restricted AST reader follows local ranking helpers, lowers supported operations into Lean definitions, and generates proof obligations about those extracted definitions.

```sh
tq verify-change --base HEAD --worktree /path/to/checkout --file feed/posts.py
tq verify-change --check data/cache/verify-change/latest/certificate.json --worktree /path/to/checkout
```

Omit `--file` to inspect all changed and statically affected Python files, or add `--function name` to select an entrypoint. A Python file in the working tree (tracked, or untracked and not ignored by Git) that cannot be read or parsed counts as affected, since it may import a changed file, so a run without `--file` gives it an `unknown` row and exits 2 (status `partial` if another row is proved, `unknown` if none is). `--file` limits the run to the named files, each of which must be changed or affected. A `.py` path that is a symbolic link counts as unread, whatever its target. `--base` can be any available commit; the candidate is the current working tree, including uncommitted changes. `--workload` accepts the same score/ID JSON format documented below. The command does not import or execute arbitrary repository modules.

For example, it can discover this transformation directly from Python source:

```python
# Baseline commit
def top_posts(posts, k):
    return sorted(posts, key=lambda p: (-p["score"], p["id"]))[:k]

# Proposed worktree change
def top_posts(posts, k):
    return posts[:k]
```

The supported subset includes the builtin `sorted` with exactly that score/ID key, `[:k]`, local aliases, and pure rank-key helpers reached through repository-local `from` imports. Two-element `(score, id)` tuples are also supported. Side effects, loops, other calls/slices/orders, new or removed functions, and unmodeled initialization changes receive **unknown**. A changed helper can select an otherwise unchanged caller for reanalysis.

For each supported source pair, the output contains `Model.lean`, `Proof.lean`, `Guard.py`, source snapshots, axiom audits, and measurements. Supported references also produce `optimization/Optimized.py`, `Guarded.py`, `Optimality.lean`, and per-input modeled costs. The main obligations are equivalence and the operation-count lower bound. Source/model execution comparisons are secondary checks on the trusted translator, not the optimality argument. The Python benchmark includes domain validation, guard evaluation, the shortcut or reference fallback, and output consumption.

`report.json` separates conditional model proofs, unconditional counterexamples, workload coverage, speed, and unknown obligations. **A conditional certificate does not approve the unguarded patch.** `Guard.py` demonstrates the captured candidate with the required condition and baseline fallback. Exit 0 means that all selected function analyses produced model certificates; consult their conditions. Partial/unknown analyses and stale checks exit 2. Whole-application verification is always reported as false.

`certificate.json` binds the observed baseline/worktree Merkle roots, exact source and helper bytes, generated artifacts, translator, and proof library. Freshness checks conservatively invalidate it if any observed worktree input changes, including unrelated files, or if a bound artifact/tool changes. This is content binding, not producer authentication or an atomic filesystem snapshot.

**Trusted boundary:** Lean proves the theorem about the source-derived IR. The AST translator and its correspondence with Python's builtin sorting/slicing and abstract costs remain trusted; differential execution does not replace a formal Python-semantics proof. The value contract concerns sequences on plain validated inputs for two positional arguments. Optimality additionally requires fresh outer-list results, with that allocation correspondence trusted. Other object-identity behavior, import initialization, arbitrary application behavior, and behavior outside the input domain are excluded.

Run the integrated experiment on an owned Git fixture with real committed reference functions and dirty candidate source:

```sh
python research/studies/change_verification/run_demo.py
```

It discovers both shortcuts without a shortcut-name argument, checks their source-bound proofs, then edits an imported helper to demonstrate stale-certificate detection and scoped unknown results. It preserves the fixture repository and reports under `data/cache/verify-change/demo/`.
For another demo run, pass a new `--output` directory; existing fixture repositories are preserved.
The [saved integrated report](../research/studies/change_verification/results/verified/report.txt) and [helper-change experiment](../research/studies/change_verification/results/summary.json) include exact source snapshots and checked proof artifacts. In this fixture, full Python input validation and guarding cost more than sorting; correctness coverage is not a speed claim.

An [independent reproduction of cf7e1c4](../research/studies/change_verification/results/retest-cf7e1c4/test-summary.json) records 49 passing tests and 16 additional checks, including 1,000 randomized guard/fallback cases. Its archived artifacts, like the saved results above, retain their original hashes, except that the original checkout folder is shown as `<checkout>` and each certificate's `report.json` hash was recomputed after that edit. After running the demo with a fresh output directory, run `python research/studies/change_verification/run_additional_checks.py --output <same-output-directory> --lean /path/to/lean` to repeat the additional checks.

#### Run the shortcut-certification demo

Python 3.11+ and **Lean 4.19.0** are required. No Mathlib download or inference API is needed.
Install the local package in a virtual environment with `python -m pip install -e .`. The `lean-toolchain` file pins Lean for elan users; alternatively pass `--lean /path/to/lean-4.19.0/bin/lean`.

```sh
tq certify top-k
tq certify sort-prefix
```

The module entry point also works without installing the package:

```sh
python -m tq certify top-k --lean /path/to/lean
```

`top-k` compares `sort(posts).take(k)` with `posts.take(k)`, ordered by descending integer score and ascending unique nonnegative post ID. It handles empty inputs, `k = 0`, ties, and `k` beyond the list length.

- **A:** the whole list is sorted.
- **B:** the prefix is sorted and its last element outranks or ties every tail element under the complete score/ID order. An empty prefix accepts immediately; the tail need not be sorted.
- `[10, 8, 1, 5]`, `k = 2`, demonstrates B beyond A.
- `[10, 8, 11, 5]`, `k = 2`, disproves prefix-sorted-only correctness.

The command enumerates conjunctions of `sorted`, `prefixSorted`, `prefixOutranksTail`, and `dominates`. It tries to falsify them on all score assignments in `{-1, 0, 1}`, all ID permutations, lengths 0–4, and `k` through `length + 2`. Survivors require an accepted Lean proof. Missing proof strategies, missing tools, rejected proofs, and disallowed dependencies remain **unknown**.

#### Exact conditions: sufficient and necessary

A sufficient condition says "if it holds, the shortcut is correct". It can be far stronger than needed: whole-list
sortedness (A) is sufficient for `top-k` but fails on many inputs where the shortcut is still correct, for example
any input with `k = 0`. Since 12 Dec 2026 each report also says whether a proven condition is **exact**, meaning
it holds exactly when the shortcut equals the reference:

- `top-k`: B (`prefixSorted && prefixOutranksTail`) is exact. Lean checks `exact_condition`, built from the
  generated sufficiency theorem and the library lemma `guardB_necessary` in `tq/lean/TopK.lean`.
- `sort-prefix`: `dominates` is exact, via `dominates_necessary`.

Each proven condition in `report.json` carries `exactness`:

| Value | Meaning |
|---|---|
| `proven_exact` | Lean checked both directions. |
| `not_exact` | Sufficient, but the bounded search found an input where the shortcut is correct and the condition fails (`not_necessary_example`). |
| `sufficient_only_not_shown_exact` | Sufficient; no counterexample to necessity was found, but none was proved either. For example, `prefixSorted && dominates` is logically equivalent to B but is not claimed exact. |
| `unknown` | The proof file was not accepted. |

The necessity lemmas need no assumption about unique IDs. As with every theorem here, they concern the Lean model,
not arbitrary application code. The saved example artifacts under `research/studies/shortcut_certification/results/`
predate this change and were not regenerated.

`sort-prefix` compares the same reference with `sort(posts.take(k))`. Its `dominates` condition allows an unsorted prefix whose members all outrank the tail. The **same rewrite planner** derives this second certificate from partition, take, and sorted-identity lemmas, omitting the final identity rewrite. There is no dedicated second-shortcut proof. This demonstrates reuse within a narrow sort/take DSL, not general program synthesis.

Outputs default to `data/cache/certify/<shortcut>/`:

| Artifact | Meaning |
|---|---|
| `Proof.lean` | Standalone definitions, generated theorems, concrete counterexamples, and axiom audits |
| `report.json` | Separate proof status, coverage fractions, native timings, and stage costs |
| `report.txt` | Short readable results with coverage and speed kept separate |
| `workload.json` | Exact held-out workload bytes; use `--workload path.json` to supply your own |
| `measurements.json` | Per-case guard decisions, outputs, and repeated native timings |
| `review-context.json` | Observed source hashes, import impact, flow-to-file mapping, and regression cases |
| `lean-check.log` | Checker output for every emitted theorem |

Checked example artifacts are saved for [top-k](../research/studies/shortcut_certification/results/top-k/report.txt) and [sort-prefix](../research/studies/shortcut_certification/results/sort-prefix/report.txt), including the exact proof files, workloads, axiom audits, and native measurements.

Workload format:

```json
{"cases":[{"posts":[{"score":10,"id":0},{"score":8,"id":1},{"score":1,"id":2},{"score":5,"id":3}],"k":2,"group":"example"}]}
```

The default workload is a fixed-seed synthetic set with sorted, partially sorted, adversarial, random, tied, and edge cases. Its coverage is a fraction of **that workload**, not a production prevalence estimate. Native measurements include the condition check, the shortcut or reference fallback, and a common output checksum. Compilation and JSON parsing are excluded. Repetitions are warmed up, policy order rotates, and all timing rounds are retained. On macOS the matching Lean compiler uses system Clang to avoid the old bundled linker's incompatibility with newer dyld.

Proof acceptance requires the exact artifact to remain unchanged during checking and every theorem's dependency audit to use only the explicit standard allowlist: `propext`, `Quot.sound`, and `Classical.choice`. Custom axioms, `sorry`/`admit`, and trusted native decision procedures are rejected. Lean checks the stated **Lean model**; arbitrary application code is not automatically translated or proved. Benchmarking compiles those same definitions, with the compiler and runtime remaining trusted execution components.

#### Review and evaluation practices

Following [Greptile's code-review-agent guide](https://www.greptile.com/blog/how-to-build-a-code-review-agent), the demo records codebase context beyond changed lines, maps code to testable flows, retains diverse regression cases, and validates findings with execution. Deterministic search precedes proof checking, and counterexamples include reproducible inputs and outputs. Lean checking and native execution provide different validation mechanisms; no second reviewer model is invoked. Issue-tracker integrations and an arbitrary-code VM sandbox are outside this demo.

```sh
TQ_LEAN=/path/to/lean python -m pytest -q
```
