# Security track: find or disprove path traversal with Lean-checked results

*Research prototype, added 12 Dec 2026 and revised 22 Dec 2026 after a code review and four follow-up reviews (the
fixes are listed at the end). It reuses the Lean verification track's loop (Merkle snapshot → affected functions →
obligations → Lean → change added to the worktree), with a stated safety property in place of a reference
implementation. Not run on agent-written changes or production code, and not summarised in RESULTS.md.*

## The loop

| Step | Optimization track (`tq verify-change`) | Security track (`tq security-check`) |
|---|---|---|
| Snapshot | Merkle diff of the baseline commit and the worktree | Same with `--base`; without it, the whole snapshot (a new codebase). Only the tool's own output directory (`data/cache/security-check/`, and `--output` when it is inside the worktree) is left out, and `report.txt` and `report.json` list what was left out. An `--output` inside the worktree that holds tracked files (the worktree itself included) is refused with exit 2, since the scan would skip those files. Untracked files that Git ignores are not in the snapshot |
| Functions | Changed and affected sort/take functions | Top-level functions containing `open(...)` in the scanned files. Every other `open(...)` call in those files is reported unknown (see below) |
| Specification | The baseline is the reference: prove the candidate equivalent | A safety property: the file `open` reaches lies under the function's base directory, in a lexical POSIX path model |
| Search | Falsify conditions on small inputs | Run the extracted function on 1,405 distinct bounded inputs (1,560 generated strings before duplicates are removed); an input for which the function calls `open()` with a path outside the base is an exploit |
| Lean | Conditional equivalence and an operation minimum | A containment theorem under the code's own modeled guards, or a theorem that the exploit input passes those guards and escapes |
| Back to the worktree | `Guard.py`, with fallback to the reference | A guarded fix, re-analysed and proved before it is offered; `--apply` writes it |

```sh
tq security-check --worktree /path/to/checkout                 # whole snapshot
tq security-check --worktree /path/to/checkout --base HEAD~1    # changed and affected files only
tq security-check --worktree /path/to/checkout --apply          # write proved fixes into the worktree
python research/studies/security_verification/run_demo.py --lean "$(command -v lean)"
```

With `--base`, the scan covers the Python files changed since that commit and the files that import one of them,
directly or through other files. `python_impact` in [`tq/merkle.py`](../tq/merkle.py) finds these from literal
`import` statements only, so a file that loads a changed module in another way (`importlib.import_module`,
`__import__`, `exec`) is not included. A Python file that it cannot read or parse may import anything, so it stays in
scope, and so do the files that import it: the file gets an unknown row with the reason, so the scan exits 2 (or 1, if
an exploit was found elsewhere). That covers a file with a syntax error, a symlink (its target is not collected), and
a path that the snapshot lists but could not read, such as a file deleted from the working tree but not from the
index. It also covers a file that the running Python cannot parse but a later version can: on Python 3.11, an
expression nested too deeply for 3.11's parser (such as a sum of about 3,000 terms) or a `type` statement. On 3.12 or
later the same file is parsed and analysed, and it is in scope only if it imports a changed file. Run the scan with
the Python version the code is written for.

Exit 1 if any exploit was found; otherwise 2 if anything is unknown (including a proof Lean did not check) or the scan
could not run (for example, the worktree is not a Git repository); otherwise 0. An error inside the tool, including a
failure to load the Lean backend or to print the report, also exits 2, not 1, with the message on standard error.
Characters that the encoding of standard output cannot represent are printed as backslash escapes (`report.txt` itself
is UTF-8). Exit 0 therefore means that every `open()` call in scope was proved, or that there was none; in the second
case the report says that nothing was checked. A file named with `--file` that is not a Python file in the snapshot is
reported unknown. `--function NAME` (repeatable) selects every `open()` call in the body of a function, method or
class, at any depth, whose name or dotted path is NAME, including the calls in definitions nested in that body:
`--function Store` selects the calls in all of class `Store`'s methods, and `--function inner` or
`--function outer.inner` those in a function `inner` defined inside a function `outer`. A top-level function is
analysed as a whole, so its row is reported when NAME names it or selects an `open()` call in it. A NAME that matches
no function, method or class in the scanned files is reported unknown. Artifacts go to
`data/cache/security-check/latest/` under the current directory unless `--output` is given: `report.txt`, `report.json`,
`Proof.lean`, `lean-check.log` and `fixes.patch` (one combined diff per file). All of them, and files patched by
`--apply`, are written as UTF-8.

## Safety

`tq security-check` runs functions extracted from the repository it scans, in its own process. Repository modules
are parsed, never imported. Before a function runs, `check_function` in [`tq/security.py`](../tq/security.py) checks
its whole body against an explicit list of the constructs the reader models:

- statements: assignment to one name, `if`, `raise`, `return`, expression statements, and `with open(...) as name`
  (the reader also requires every `if` in the function body to be `if ...: raise ...`, with no `else`);
- expressions: names (none starting with `__`), constants, f-strings without format specs, `+`, `not`, `and`, `or`,
  comparisons, `os.sep` and `posixpath.sep`;
- calls: `open`, `len`, `str`, `ValueError`, `PermissionError`, `FileNotFoundError` and `Exception`; `join`,
  `normpath`, `realpath`, `abspath` and `isabs` from `os.path` or `posixpath`; the string method `startswith`; and
  `read`, `readline`, `readlines` or `write` on the object `open()` returns.

Anything else makes the function unknown, and the function is not run. For a construct in the function body, the
reason names the construct and its line. That covers loops, comprehensions, lambdas, nested functions, classes,
`try`, imports, subscripts, every other attribute (including all attributes starting with `_`), star-arguments, and
the operators other than `+` (`*`, `**` and `%` can allocate without bound). Async functions, decorators, default
arguments, keyword-only arguments, `*args`, `**kwargs` and type parameters are refused with one reason for all of
them ("Only undecorated functions with plain positional arguments are modeled"), and a body whose expressions are
nested too deeply to check gets a reason without a line; in both cases the report row gives the line of the `def`.
Annotations are removed before the function is compiled, so they never run. `compile_function` repeats the check on
the exact tree it compiles.

A function that passes runs once per bounded input, against a stub `os` (posixpath, with `realpath` and `abspath`
mapped to `normpath`) and an `open` that records the path and raises before any file is opened. The tests check
that code reaching the real `os` module from the positions the reader used to skip (expression statements, guard
tests, `raise` arguments, `return` expressions, `with` items, annotations) is never run.

This is not an OS sandbox: there is no separate process, user, file-system or network isolation. Run the scan only on
code you would run yourself.

## Each `open()` call gets one of three results

- **Proved.** Lean checks `Contained base (normalize (evalVal j v base u))` for every untrusted input `u`, taking the
  code's modeled guards as hypotheses. With a base parameter the theorem holds for every clean absolute base. In
  addition, at least one bounded run must have reached `open()` and agreed with the model. Three proof rules exist
  ([`tq/lean/PathSafety.lean.inc`](../tq/lean/PathSafety.lean.inc)):
  - `safe_of_notAbs_noDotDot`: `os.path.join` with checks that the input is relative and has no `..` segment;
  - `safe_of_noDotDot_concat`: `base + "/" + name` (or an f-string) with a `..` check. A leading `/` only adds an
    empty segment;
  - `safe_of_sepPrefix_norm`: a separator-aware prefix check, `startswith(base + os.sep)` or
    `startswith(os.path.join(base, ""))`, on the *normalized* path. In the model, `normpath`, `realpath` or
    `abspath` of the base is the base (a clean base is already normal).
- **Vulnerable.** On a bounded input, the extracted function called `open()` with a path outside the base (the
  recording `open` raises before anything is opened). When Lean runs,
  it also checks, by `decide`, that this input passes every modeled guard and that the model's opened path leaves
  the base; the report's `lean` field says whether it did.
- **Unknown.** Anything else: the function is outside the subset (see Safety; also several `open`s in one function,
  unmodeled arguments, one argument used as both the base and the input, a base that is neither a parameter nor a
  module-level string constant bound once, a constant base in a module with a star import (the reason gives the
  import's line), an `open()` in the function's annotations); the module or the function binds `open`, `os`,
  `posixpath` or `__builtins__` other than by the standard imports, the module has a star import or a `global`
  declaration of one of these names, it assigns to or deletes an attribute through `os`, `posixpath`, `builtins` or
  `__builtins__` or an item through `builtins` or `__builtins__`, or it leaves the subset of Python that a proof needs
  (for example `import os.path as p` in a class body, `object.__setattr__(os.path.join, ...)` or `sys.settrace(f)`;
  the reason names the construct and its line; Trusted boundary lists every check); the `open()` call is not in a
  top-level function (methods, class bodies, functions defined inside other blocks, module-level code); the model and
  execution disagree; no bounded run reached `open()`; Lean did not check the proof; or neither a proof rule nor a
  bounded counterexample applies. Unknown never means safe. Outside top-level functions, the row names the scope that
  runs the call: decorators, default values, annotations, base classes and class keywords run in the enclosing scope
  (a method's decorator in the class body, a class keyword in module-level code), and only a definition's body runs in
  its own scope. An `open()` in the body of a lambda runs when the lambda is called, and one in a generator expression
  (other than in its first iterable) runs when the generator is consumed; the row says which.

Guards the reader cannot model (for example `len(name) > 64`) are dropped from the proof's hypotheses and listed in
the report. In `if a or b: raise`, a disjunct the reader cannot model is dropped the same way and the modeled
disjuncts are kept; if no disjunct is modeled, the whole test is dropped. Dropping a hypothesis can only weaken what a
proof assumes, and exploits always come from running the real code with all of its guards.

The bounded runs also cross-check the reader. On every run that reaches `open()`, the opened path must equal the
model's, and the modeled guards must accept the input (dropped guards can only make the code reject more, so this
holds whether or not guards were dropped). Any disagreement makes the result unknown. If no run reaches `open()`
(every run was rejected, raised an error or returned), nothing was compared, and the result is unknown rather than
proved. The report row of each function that ran gives `bounded_runs`, `inconclusive_runs` and `compared_runs`.

## Fixes

For a vulnerable sink the tool inserts three lines before the sink statement and opens the resolved path:

```python
_tq_resolved = os.path.realpath(<path passed to open>)
if not _tq_resolved.startswith(os.path.join(os.path.realpath(<base>), '')):
    raise PermissionError('path escapes the base directory')
```

Both sides are resolved, so a base directory that is itself a symlink keeps working; a test runs the patched
functions on a real temporary directory whose base is a symlink, and checks that a file inside is read and that
`../secret.txt` is rejected. The fixed function is re-analysed, run on the bounded inputs, and proved in Lean before
it is offered. `--apply` writes it only when Lean checked the whole proof file, and the edited text must parse to
exactly the function that was proved; nothing outside the sink statement is re-printed.

What the proof covers: in the lexical model, the opened path stays inside the base. It does not show that the fixed
function behaves like the original on other inputs. For example, the fix opens the resolved path instead of the
original one, and rejects a path inside the base that resolves through a symlink to a file outside it.

## What the fixture shows

The [saved demo run](../research/studies/security_verification/results/) scans
[`fixture/app/files.py`](../research/studies/security_verification/fixture/app/files.py): 3 proved, 5 vulnerable, 1
unknown. All 5 fixes were proved, applied and rescanned: 8 proved, 0 vulnerable, 1 unknown (a loop). The run was
regenerated with Lean 4.19.0 after the first review's fixes. The counts and the Lean proof files are the same as
before them; the fixes now also resolve the base. Reruns after each later review's fixes, the fifth's included, gave
the same counts, proof files, Lean log and fixes, byte for byte; only the reports changed, and the saved reports are
from the run after the fifth review (see the study's README). The exploits include three common mistakes:

| Code | Exploit found by execution |
|---|---|
| `full = realpath(join(root, name)); if not full.startswith(root): raise` | `name='../data2'` opens `/srv/data2`: a sibling directory shares the string prefix |
| `path = join(UPLOADS, name); if not path.startswith(join(UPLOADS, "")): raise` | `name='..'`: the check runs on the unnormalized path |
| `if ".." in name: raise` then `open(os.path.join(UPLOADS, name))` | `name='/.'` opens `/`: `os.path.join` discards the base for an absolute input |

The fixture and its ground truth were written together with the tool, and the input alphabet includes the base's
last segment followed by `2` so that the sibling-directory case is reachable. This is a demonstration on an owned
fixture, not an evaluation.

## Trusted boundary

Lean proves theorems about a segment-list model of paths. The following are trusted, not proved:

- the AST reader, and the correspondence between `os.path.join`, `normpath`, `realpath`, `str.startswith` and the
  model. The differential run on every bounded input that reaches `open()` compares the model's opened path and guard
  decisions with the executed code, and any disagreement makes the result unknown;
- POSIX paths only: the model and the bounded runs use `posixpath`. Windows paths (`ntpath`: drive letters,
  backslash separators) are outside the model, and the proofs say nothing about them;
- that `open`, `os` and `posixpath` in the function are the builtin `open()` and the standard `os` and `posixpath`
  modules, so that `os.path.join` and the other modeled functions are the standard ones. What is checked (otherwise
  the function is unknown, with the construct and its line in the reason):
  1. neither the module scope nor the function binds `open`, `os`, `posixpath` or `__builtins__` except by
     `import os`, `import os.path` or `import posixpath`: not by another import or an alias
     (`from codecs import open`, `import fakeos as os`), an assignment, `def`, `class`, parameter, `for`, `with`,
     `except` or `match` target, `:=`, `del` or `type` statement (`type os = int`); there is no `global` declaration
     of one of these names anywhere in the module, and no star import (`from x import *`), which may bind any name;
  2. nothing in the module assigns to or deletes an attribute through the names `os`, `posixpath`, `builtins` or
     `__builtins__` (`os.path.join = ...`), or an item through `builtins` or `__builtins__`
     (`__builtins__["open"] = ...`);
  3. every scope of the module (functions, classes, lambdas and comprehensions included) stays in a subset of Python
     that has no way to change these names or objects at run time:
     - it does not use `exec`, `eval`, `compile`, `setattr`, `delattr`, `globals`, `locals`, `vars` or `__import__`
       where the name may be the builtin, that is, anywhere but as a local variable of the function it is in or of an
       enclosing function (a module-level `from re import compile` does not make `compile` local: the name may not be
       bound yet when it is used);
     - it does not import `builtins` or `importlib`, and does not mention `__builtins__`; `sys.modules` (the attribute
       `modules` of `sys` under any name, or of any name or attribute called `sys`; `from sys import modules`); an
       attribute named `__builtins__`, `__globals__`, `__self__`, `f_globals`, `f_locals` or `f_builtins` (also as a
       literal `getattr` or `hasattr` name); or a string equal to one of those six names;
     - it uses `os`, `os.path`, `posixpath` and `sys`, under any name its imports give them (`import os.path as p`,
       `from os import path`) and as the modules that are attributes of them (`os.path`, `os.sys`), only as the object
       of an attribute whose name does not start with `__` (`sys.__stdin__`, `sys.__stdout__` and `sys.__stderr__`
       aside): `os.path.join`, `sys.stdout = ...`, or `getattr(os, "name")` and `hasattr(os, "name")` with a literal
       name; not as a value (`p = os.path`, `f(os)`);
     - a class attribute is not such a name, so it does not import `os`, `os.path`, `posixpath` or `sys`, in any form
       (`import os`, `import os.path as p`, `from os import path`), in a class body
       (`class Paths: import os.path as p` binds `Paths.p`);
     - it assigns to or deletes nothing through `os`, `os.path` or `posixpath`, except items of `os.environ` and
       `os.environb`;
     - it assigns to or deletes an attribute only through a name, or attributes and items of a name
       (`self.cache.size = 0`), not of a value computed there (`getattr(os, "path").join = ...`);
     - it assigns to or deletes no attribute named `open`, `os`, `posixpath`, `__code__`, `__defaults__` or
       `__kwdefaults__`, and no item with the literal key `"open"`, `"os"`, `"posixpath"` or `"__builtins__"`, of any
       object;
     - it does not use the special methods `__setattr__`, `__delattr__`, `__set__` and `__delete__`, which set or delete
       an attribute as `setattr` and `delattr` do: no attribute with one of those names, of any object
       (`object.__setattr__(f, "__code__", c)`, `super().__setattr__(name, value)`), also as a literal `getattr` or
       `hasattr` name, and no string equal to one of them (`operator.methodcaller("__setattr__", ...)`); and it calls
       `__setitem__` or `__delitem__` with none of those four literal keys (`d.__setitem__("open", f)`,
       `dict.__setitem__(d, "open", f)`);
     - it does not install a trace or profile function, which runs at every call or line and can change what a
       function does (a trace function can set `f_lineno` and skip a guard): no attribute named `settrace`,
       `setprofile`, `settrace_all_threads`, `setprofile_all_threads`, `_settraceallthreads`, `_setprofileallthreads`,
       `_trace_hook`, `_profile_hook` or `monitoring`, of any object (`sys.settrace`, `threading.settrace`,
       `sys.monitoring`), also as a literal `getattr` or `hasattr` name; no string equal to one of those names but
       `monitoring`; and no import of one of them from `sys` or `threading` (`from sys import settrace`).

  Ordinary code stays in the subset: `self.x = ...`, `os.environ[...] = ...`, `sys.path.insert(...)`, reads and calls
  such as `os.path.join(...)` and `getattr(os, "O_BINARY", 0)`, and logging through a name
  (`log = logging.getLogger(__name__)`, then `log.propagate = False`). An assignment to an attribute of a call's
  result is outside it, as an attribute set through a value computed on that line
  (`logging.getLogger("urllib3").propagate = False`), and so are `object.__setattr__(self, ...)` and
  `super().__setattr__(...)` in a class's own methods (see Reach cost below).

  `tq optimize` states its subset in one sentence (`SUBSET_RULE` in `tq/optimize.py`; see
  [LEAN_VERIFICATION.md](LEAN_VERIFICATION.md)): a module tq rewrites calls none of exec, eval, compile, setattr,
  delattr, globals, locals, vars or __import__; does not reference __builtins__, __globals__ or sys.modules; does not
  import importlib. security-check holds a module to the same sentence. The two checks were not made identical, since
  that is more than a one-line change; they differ here:
  - calls: security-check counts a read of one of those names where it may be the builtin, that is, anywhere but as a
    local variable of the function it is in or of an enclosing function; `tq optimize` counts every read of the name,
    so it also refuses a function that reads a parameter named `vars`;
  - references: both refuse the name `__builtins__`, and an attribute named `__builtins__` or `__globals__` of any
    object, also as a literal `getattr` name; security-check also refuses those two names as a literal `hasattr` name
    and as a string. For `sys.modules`, security-check matches the attribute `modules` of `sys` under any name its
    imports give it, or of any name or attribute called `sys` (`os.sys.modules`), also as a literal `getattr` or
    `hasattr` name; `tq optimize` matches the attribute `modules` of the name `sys` or of a name that
    `import sys as s` binds, also as a literal `getattr` name, and lists a module reached as an attribute of another
    object (`os.sys.modules`) among the routes it does not detect. Both refuse `from sys import modules`;
  - imports: both refuse an import of `importlib` or of a submodule of it, in any form, and an import of or from
    `builtins` (security-check under this clause, `tq optimize` as a separate form).

  Both tools also refuse the forms the fifth review added, with these differences:
  - an import in a class body: security-check refuses one of `os`, `os.path`, `posixpath`, `sys`, `builtins` or
    `importlib`; `tq optimize` one of `sys` or, for the heap rule, `heapq` or `operator`, the modules its generated
    code uses;
  - special methods: both refuse an attribute named `__setattr__`, `__delattr__`, `__set__` or `__delete__`, of any
    object, also as a literal `getattr` name; security-check also as a literal `hasattr` name and as a string, and it
    refuses `__setitem__` and `__delitem__` called with the literal key `"open"`, `"os"`, `"posixpath"` or
    `"__builtins__"` (any positional argument equal to one of them counts, so `state.__setitem__("door", "open")` is
    refused too, although `state["door"] = "open"` proves). `tq optimize` has no such item rule: it refuses the reads it matches that reach a module's
    names (`heapq.__dict__`, `vars(heapq)`, `globals()`, `f.__globals__`, `sys.modules`);
  - trace and profile functions: both refuse the same names, as an attribute of any object, as a literal `getattr`
    name and imported from `sys` or `threading`; security-check also as a literal `hasattr` name and, `monitoring`
    aside, as a string.

  The other forms each tool refuses follow from what its claim rests on: security-check `open`, `os` and
  `posixpath` (items 1 to 3), `tq optimize` the names its generated code reads (LEAN_VERIFICATION.md lists them).
  Only security-check refuses `__self__`, `f_globals`, `f_locals` and `f_builtins` as a literal `hasattr` name and as
  a string (both refuse them as an attribute and a literal `getattr` name), and `os`, `os.path`, `posixpath` or `sys`
  used as a value.

  What stays assumed after the fifth review, and is not checked:
  - that those imports load the standard library modules;
  - other modules: that no other module changes these names or objects or runs code for this one (a string it
    evaluates), and that no other module, and no library or builtin function this module calls
    (`pdb.set_trace()`, the `set_trace()` of a `bdb.Bdb` subclass, `breakpoint()` after `sys.breakpointhook` is set),
    installs a trace or profile function;
  - values from other modules or calls: that nothing changes these names or objects through a value this module gets
    from another module or from a call (`shutil.os.path.join = ...`, `inspect.getmodule(len).__dict__.update(open=f)`,
    `operator.setitem(inspect.getmodule(len).__dict__, "open", f)`), or through a bound method held under another
    name (`put = inspect.getmodule(len).__dict__.__setitem__`, then `put("open", f)`), or through a library function
    that sets an attribute or an item it is given by name (`functools.update_wrapper(os.path.join, f,
    assigned=("__code__",))`, `functools.wraps`, `unittest.mock.patch("os.path.join", f)`, `patch.object`,
    `patch.dict`);
  - this module imported under another name (`import app.files as me`, then `me.__dict__.update(open=f)`);
  - attribute names computed at run time (`getattr(f, name)`, `getattr(threading, "set" + "trace")`), and strings
    other than the refused names that a library function looks up (`operator.attrgetter("x.__globals__")`);
  - code objects built at run time (marshal, the function type);
  - `ctypes`, `gc` and similar tools that reach into the interpreter;
- that the OS opens the lexical normalization of the path. Symlinks, hard links, mounts, case-insensitive file
  systems and time-of-check/time-of-use races are outside the model. The fix uses `realpath` on the path and the
  base, which resolves symlinks at check time, but the model treats `realpath` as `normpath`;
- that a base parameter is a clean absolute path. A constant base must be a module-level string literal that is bound
  nowhere else in the module, in a module without a star import (`from x import *` may bind any name, so a module with
  one has no constant base), and it is checked to be clean; the module's own dynamic ways to rebind it (`globals()`,
  `setattr`, `exec`) are outside the subset above, but rebinding it from another module, or through this module
  imported under another name, is not detected;
- coverage: only calls to the builtin `open()` and only path containment. Other file APIs (`io.open`, `os.open`,
  `pathlib.Path.open` and so on), other vulnerability classes and whole-application security are not assessed.
  `report.json` lists this boundary under `trusted`; `report.txt` states the property and that whole-application
  security is not assessed.

Theorem names are built from the file path and function name, start with a letter, and get a numeric suffix when two
would otherwise be the same, so one bad name cannot make Lean reject the whole file.

### Reach cost

The subset refuses some ordinary code. [`reach.py`](../research/studies/security_verification/reach.py) measures
how much, parse-only (no corpus code runs) with Python 3.13, on the 3,046 parseable Python files of the ten repositories of
[the sliced-extraction study](../research/studies/sliced_extraction/README.md) (requests, flask, httpx, lektor, rich,
reddit, scrapy, poetry, mitmproxy and pip). 193 of them call the builtin `open()`. Files refused at module level, by
the first reason given:

| First reason | Before the fourth review's rules | After them | After the fifth review's |
|---|---:|---:|---:|
| An import of `importlib` | 0 | 6 | 6 |
| `setattr` | 0 | 4 | 4 |
| `__import__` | 0 | 4 | 4 |
| A module used as a value | 0 | 4 | 4 |
| A special method that sets an attribute (`__setattr__`) | 0 | 0 | 3 |
| `compile` | 0 | 2 | 2 |
| `sys.modules` | 0 | 3 | 2 |
| An assignment through `os` or `os.path` | 1 | 2 | 2 |
| `frame.f_locals` | 0 | 2 | 2 |
| `globals` | 0 | 1 | 1 |
| An attribute set through a computed value | 0 | 1 | 1 |
| A star import | 1 | 1 | 1 |
| **Refused, of 193** | **2** | **30** | **32** |

The fifth review's rules refuse two more files: a class whose `__setattr__` calls `super().__setattr__(name, value)`,
and a test that calls `f.__setattr__("flow", ...)`. A third file, a cached-property descriptor that calls
`object.__setattr__(obj, name, value)`, was already refused, for `sys.modules`, and now gives the special method as
its first reason. None of the 193 files imports `os`, `os.path`, `posixpath`, `sys`, `builtins` or `importlib` in a
class body, uses one of the trace-function names, calls `__setitem__` or `__delitem__` with one of the four keys, or
holds one of the strings the fifth review refuses. Python 3.12 gives the same counts, and so does 3.11, on which five
mitmproxy files that need newer syntax do not parse (none of them calls `open()`).

## Changes after the 22 Dec 2026 review

Each item has a regression test in [`tests/test_security.py`](../tests/test_security.py) that failed before the
change.

- The scan ran code it had not checked: expression statements, `with` bodies and items, `return` expressions,
  dropped guard tests, `raise` arguments and annotations were not validated, and the restricted builtins could be
  escaped. `check_function` now checks the whole function first (see Safety).
- `if <modeled> or <unmodeled>: raise` crashed the scan; the unmodeled disjunct is now dropped.
- The synthesized fix compared the resolved path with the unresolved base, so a symlinked base directory rejected
  every file; the fix now resolves the base too.
- `open()` calls in methods, class bodies, nested functions and module-level code were skipped silently, and the
  snapshot left out the scanned repository's `data/` directory. Both are now reported or scanned.
- A proof was emitted when no bounded run reached `open()`, and the check that the modeled guards accept every
  opened input was skipped whenever a guard had been dropped. Both are fixed.
- Also fixed: this guide said 1,560 bounded inputs (1,405 distinct inputs run); the trusted boundary did not say
  POSIX only; the tool read its Lean library and wrote its artifacts and `--apply` edits in the locale's encoding;
  theorem names could start with a digit or collide; a module name rebound after its string assignment was still
  used as a constant base; one argument could serve as both the base and the input; a deeply nested expression
  crashed the scan; a `--file` that could not be scanned was dropped without a word; a scan with no `open()` call
  said nothing; a proof downgraded because Lean did not check it carried no reason; an error inside the tool
  exited 1, the code for an exploit.

## Changes after the follow-up review

A second review of the fixed code found one regression and five smaller points. Each item has a regression test in
[`tests/test_security.py`](../tests/test_security.py) that failed before the change.

- Regression: the search for `open()` outside top-level functions walked the module recursively, outside any error
  handling, so one file with an expression nested about 3,000 levels deep (in module-level code, a class body or a
  method) stopped the whole scan and every other file's results were lost. That file now gets one unknown row, and
  the scan goes on.
- Printing the report sat outside `main`'s error handling, so an output error (for example a file name that the
  encoding of standard output cannot represent) exited 1, the code for an exploit. An output error now exits 2, and
  such characters are printed as backslash escapes.
- An `--output` inside the worktree was left out of the snapshot even when it held source code: `--output app`
  scanned nothing and exited 0. Such an `--output` is now refused when it holds tracked files, and `report.txt`
  lists the paths left out.
- A `--function` name that matched nothing printed "nothing was checked" and exited 0; it now gets an unknown row.
- A star import (`from x import *`) did not count as a rebinding of a constant base; a module with one now has no
  constant base.
- Rows for an `open()` in a class keyword, or in a method's decorator or default value, named the definition instead
  of the scope that runs the call; an `open()` in the annotations of a top-level function got no row; and the
  Safety section said that every refusal gives the construct and its line, which the signature and nesting
  refusals do not.

## Changes after the third review

A third review found four more points. Each item has a regression test in
[`tests/test_security.py`](../tests/test_security.py) that failed before the change.

- False proof: a proof took `open`, `os` and `posixpath` to be the builtin and the standard modules, and nothing
  checked it. With a base parameter, a module with a `def open` that opened another file, a star import,
  `from codecs import open` or `import fakeos as os` was reported proved, with exit 0. Such a binding now makes the
  function unknown (see Trusted boundary for exactly what is checked and what is still assumed).
- On Python 3.11, `--base` stopped the whole scan with an internal error (exit 2) when any Python file in the
  snapshot, changed or not, held an expression nested too deeply for 3.11's parser: the import scan that picks the
  affected files (`python_impact` in `tq/merkle.py`) parses every Python file, and it did not catch the parser's
  `RecursionError`. It now records such a file as one it could not parse, and the scan goes on. A changed file of
  this kind got an unknown row, but an unchanged one was left out of the scope without a word; since the fourth
  review, every file that the import scan cannot read or parse stays in scope with an unknown row (see the paragraph
  on `--base` near the top). The test makes the parser fail on every Python version.
- `--function` matched only the innermost definition around an `open()` call, and only outside top-level functions:
  `--function Store` did not select the calls in the methods of class `Store` and exited 0 with "nothing was
  checked", and `--function inner`, for a function `inner` defined inside a top-level function `outer`, was reported
  as matching nothing. NAME now selects every `open()` call in the body of a definition whose name or dotted path is
  NAME, at any depth, and this guide's sentence on `--function` says exactly that.
- Output: a row without a line printed `file:: reason`; it now prints `file: reason`. A `--function` name defined in
  a file too deep to search for `open()` outside top-level functions got, besides that file's row, a second row
  saying that it matched nothing; the names are now collected without recursion, so that row no longer appears.
  Under `--function`, such a file's row is now reported only when NAME selects a definition outside its top-level
  functions, so a scan whose selected functions are elsewhere no longer exits 2 because of it. When a file could not
  be read, the "matches nothing" row now says that the file may define the name. An `open()` in the body of a
  lambda was labelled module-level code (or the code of the enclosing definition); its row now says that it is in a
  lambda.

## Changes after the fourth review

A fourth review found one regression from the third review's fixes and three more points. Each item has a regression
test that failed before the change, in [`tests/test_security.py`](../tests/test_security.py) unless another file is
named.

- Regression: with `--base` on Python 3.11, an unchanged file too deep for 3.11's parser that imports a changed file
  was left out of the scope without a word (exit 0, "nothing was checked"), because the scope was built only from the
  files that the import scan could read. A Python file that the import scan cannot read or parse, including a path
  that the snapshot lists but could not read, now counts as possibly importing a changed file: it stays in scope, with
  the files that import it, and gets an unknown row with the reason (see the paragraph on `--base` near the top). Also
  tested in [`tests/test_merkle.py`](../tests/test_merkle.py).
- `tq verify-change` (the optimization track), which picks its files with the same import scan, crashed with an
  uncaught `RecursionError` when an affected file held a function nested too deeply (about 3,000 terms): Python 3.12
  and later parse it, and comparing the old and new function recursed. On 3.11, whose parser gives up, the file left
  the candidates without a word. The function, or on 3.11 the file, now gets an unknown row with the reason. Tested
  in [`tests/test_verify_change.py`](../tests/test_verify_change.py).
- False proofs: a module could change `open` or `os.path.join` in ways the third review's checks did not see, and
  `read_note` was proved (exit 0): `__builtins__.update(open=...)`, `__import__("builtins").open = ...`,
  `read_note.__globals__["open"] = ...`, and `p.join = ...` after `import os.path as p` or `from os import path`.
  Instead of one more check per route, a proof now needs a module that stays in a stated subset of Python (item 3 of
  the entry on `open`, `os` and `posixpath` under Trusted boundary, and the same text in `TRUST`); the reason names
  the construct and its line. The test checks the five modules and fourteen other routes, and that the ordinary code
  around them still proves.
- Documentation: the Unknown entry said only that the module "assigns to an attribute of `os`, `posixpath` or
  `builtins`"; it now lists every check, as Trusted boundary does. That list now names the `type` statement
  (`type os = int`), which the code already refused.
- An `open()` in a generator expression in module-level code was labelled module-level code, though it runs when the
  generator is consumed; its row now says that it is in a generator expression, as for a lambda.

## Changes after the fifth review

The fifth review found three more ways, written in the module itself, to change what a proof depends on (F1 to F3),
and four points in the documentation (D1 to D4). Each item has a regression test that failed before the change, in
[`tests/test_security.py`](../tests/test_security.py) unless another file is named.

- F1. An import in a class body (`class Paths: import os.path as p`) gave `os`, `os.path` or `sys` a name the check
  did not follow, the class attribute `Paths.p`, so `Paths.p.join = ...` left `read_note` proved (exit 0). An import
  of `os`, `os.path`, `posixpath`, `sys`, `builtins` or `importlib`, in any form, in a class body is now outside the
  subset; the reason names the class, the module and the line. `tq optimize` had the same gap and now refuses an
  import of `sys`, or of a module its rule's generated code uses, in a class body
  ([`tests/test_optimize.py`](../tests/test_optimize.py)).
- F2. A call of a special method changed `os.path.join`'s code with no assignment and no `setattr`
  (`object.__setattr__(os.path.join, "__code__", ...)`, `type(os.path.join).__code__.__set__(...)`). An attribute
  named `__setattr__`, `__delattr__`, `__set__` or `__delete__`, of any object (`super()` and `object` included),
  also as a literal `getattr` or `hasattr` name or a string, is now outside the subset, and so is a call of
  `__setitem__` or `__delitem__` with the literal key `"open"`, `"os"`, `"posixpath"` or `"__builtins__"`, like the
  item store with that key. This also refuses a class that sets its own attributes with `object.__setattr__(self, ...)`
  or `super().__setattr__(...)`. No exemption was added, since a call such as `C.f(os.path.join)` passes any object as
  `self`; the cost is under Reach cost. `tq optimize` had the same gap and now refuses the same four names.
- F3. A trace function installed with `sys.settrace` can set `f_lineno` and jump over a guard: run, `read_note` opened
  a file outside its root, and the module was proved. `sys.settrace`, `sys.setprofile`, `sys.monitoring`,
  `threading.settrace`, `threading.setprofile`, `threading.settrace_all_threads`,
  `threading.setprofile_all_threads` and the private names that do the same are now outside the subset in both tools,
  as attributes of any object and imported from `sys` or `threading`.
- D1. The `tq verify-change` paragraph of [LEAN_VERIFICATION.md](LEAN_VERIFICATION.md) now says that a Python file
  in the working tree (tracked, or untracked and not ignored by Git) that cannot be read or parsed gives a run
  without `--file` an unknown row and exit 2, and that `--file` limits the run to the named files
  ([`tests/test_verify_change.py`](../tests/test_verify_change.py)).
- D2. "Ordinary code stays in the subset: ..., logging" was too broad, since
  `logging.getLogger("urllib3").propagate = False` is refused. The sentence now gives the logging code that stays.
- D3. The subset rule that `tq optimize` states is now in this guide, with each place where the two tools' checks
  differ (Trusted boundary).
- D4. Reach cost states, by reason, how many files the fourth and fifth reviews' rules refuse, measured with
  `reach.py`; LEAN_VERIFICATION.md states the same for `tq optimize`. Trusted boundary also lists, in one place, what
  stays assumed.

## Extending it

A new vulnerability class needs four parts: a property in Lean, the reader's lowering of the relevant Python into the
model, proof rules for the guards people write, and a bounded input generator that can reach the bug. Classes with
small models suit this best: injection where the question is whether a parameterizing call or sanitizer runs first,
an authorization check before every write, bounds and arithmetic in parsers, and constant-time comparison. The main
cost is the reader. Most real functions will be unknown until it covers loops, helper calls, methods, decorators
and framework entry points.
