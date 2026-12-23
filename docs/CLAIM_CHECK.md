# Claim Check

**AI coding agents label their pull requests "refactor", "cleanup" or "perf" and write "no functional
changes". Claim Check tests that claim: it runs the old and the new version of each changed Python
function it can call on the same generated inputs, in a sandbox, and shows you an input where they differ, with a
standalone script that reproduces it.**

It answers with one of three things for each changed function:

| Answer | Meaning |
|---|---|
| **Counterexample** (tier A or B) | An input the old version handled, on which the new version returns something else, raises an exception that is not the old one or a subclass of it (or none, or one that lost a base class an `except` could catch it by), prints something else, exits with another status, leaves its arguments, object or module in a different state, or does not finish in time where the old version answered quickly (tier B). *Handled* means the old version returned, or rejected the input on purpose: with a `raise` statement (also one that runs while a returned iterator is read), a `ValueError`, an `OSError`, an exit through `sys.exit`, or an exception class of the code or of a library. A crash such as a `TypeError` from an operation, or the interpreter's recursion limit, on an input the code did not expect is not a promise the new version has to keep. Reproduced in fresh processes. Tier B carries a caveat: a difference `==` does not see (dict order, the type of an equal value), an edge-case input, a guessed input type, a stand-in for missing code, a name whose binding the change removed, an exception from inside an installed package that may need settings the sandbox lacks, and others ([plan](../research/studies/claim_check/PLAN.md#outcomes)). |
| **No difference on N inputs** | The two versions agreed on all N inputs compared, and those inputs ran at least one changed line of each version that has one (the report gives how many of the changed lines ran; lines that only inputs set aside ran do not count). Inputs set aside (a version ran past the time limit or out of memory, needed a stand-in, met the sandbox's refusal, or the old version did not repeat itself; or a getter ran out of time in one version only and a difference remained) are not in N; the report counts them and says why. Not a proof. |
| **Unknown / not checked** | The checker could not run it, or no compared input ran the change, with the reason: async code, a changed signature, a constructor it cannot build, a change outside any function it can run, a change that no compared input ran (including one that only inputs set aside reached, such as inputs that needed a stand-in). Nothing is passed over in silence: added, deleted and moved files and added or removed functions are listed too. |

The wording is deliberate: Claim Check says a claim is *contradicted on this input*, never that the code
has a bug. Sometimes the new behavior is the better one; the claim that nothing changed is still false.

## What it looks like

[`claim_check/demo.py`](claim_check/demo.py) builds a small repository with one agent-style pull
request, "refactor: modernize helpers (no behavior change)", that rewrites six helpers the way coding
agents often do, then runs `tq claim-check` on it as a CI job would. The comment it writes
([`claim_check/output/comment.md`](claim_check/output/comment.md)):

> ### Claim Check: the claim "refactor: modernize helpers (no behavior change)" is contradicted
>
> 4 of 6 changed function(s) behave differently from the version they replace, on inputs the old version handled.
>
> | Function | Call | Before | After | Evidence |
> |---|---|---|---|---|
> | `shop/batching.py::chunk` | `chunk([-1], 1)` | `[[-1]]` | `[(-1,)]` | tier A |
> | `shop/client.py::default_headers` | `result = default_headers(); result[<probe>] = <probe>; default_headers() # the second call differs` | `{'Accept': 'application/json', 'User-Agent': 'shop/2.3'}` | `{'Accept': 'application/json', 'User-Agent': 'shop/2.3', <probe>: <probe>}` | tier A |
> | `shop/text.py::slugify` | `slugify('ß')` | `''` | `'ß'` | tier A |
> | `shop/timeutil.py::to_utc_iso` | `to_utc_iso(0.0)` | `'1970-01-01T00:00:00'` | `'1969-12-31T20:30:00'` | tier A |
>
> Each row reproduced in fresh processes. Repro scripts (standard library only; exit status 1 when the versions differ): output/repro/
>
> <details><summary>1 more function(s) differ only with a caveat (an edge-case input, a difference <code>==</code> does not see, or a stand-in for missing code)</summary>
>
> | Function | Call | Before | After | Evidence |
> |---|---|---|---|---|
> | `shop/stats.py::mean` | `mean([float('inf'), float('-inf')])` | `nan` | raises `builtins.ValueError` | tier B: edge-case input (nan or infinite float) |
>
> </details>
>
> No difference found (not a proof): `total_quantity` (400 inputs, changed lines run: old 4/4, new 1/1)
>
> <sub>Claim Check runs the old and the new version of each changed function on generated inputs, each in a sandbox without network or file writes. A difference counts only on an input the old version handled (it returned, rejected the input with an error it raises on purpose, or exited through <code>sys.exit</code>) and only if it repeats in fresh processes.</sub>

Each of the five is a real difference a reviewer skimming the diff would likely miss (the `mean` one only on an
infinite input, so it is tier B and folded):
`itertools.batched` yields tuples, not lists; the new `lru_cache` hands every caller the same dict, so
one caller's change leaks into the next call; `statistics.fmean` raises where `sum/len` returned NaN;
`\W` keeps letters like ß that `[^a-z0-9]` dropped; and replacing the deprecated `utcfromtimestamp`
with `fromtimestamp` silently switches from UTC to local time (the sandbox runs in a time zone 3h30
behind UTC so that this shows). The one honest rewrite, a loop turned into `sum()`, is reported as
no difference, with the changed lines it ran.

The repro script for the time-zone row is committed, as an example of what the comment links to:
`python3 docs/claim_check/output/repro/shop_timeutil__to_utc_iso.py` prints both results and exits 1. It carries the
two dependency slices and the checker's loader, and needs nothing but Python 3.10 or later on Linux or macOS (its
time limits use `signal.setitimer`, which Windows lacks; a script for code that used installed packages names
them, and imports exactly those).

## How it works

```mermaid
flowchart LR
    D["Pull request diff<br/>+ its claim"] --> C["Changed and affected<br/>functions"]
    C --> S["Dependency slice<br/>per version"]
    S --> I["Inputs: hints, defaults,<br/>call sites, usage, constants"]
    I --> R{"Run side by side<br/>in a sandbox"}
    R --> O["old copy"]
    R --> N["new copy"]
    R --> A["A/A control<br/>(second old copy)"]
    O --> X["Compare what a<br/>caller can observe"]
    N --> X
    A --> X
    X -->|difference| F["Shrink, confirm on fresh copies,<br/>write a one-file repro script"]
    X -->|"no difference, and compared inputs<br/>ran a changed line of each version"| ND["No difference on N inputs"]
    X -->|"cannot run, or compared inputs ran<br/>no changed line of a version"| U["Unknown, with the reason"]
    F --> T["Counterexample, tier A or B"]
```

1. **Find what changed.** Modified, renamed and *affected* definitions: functions whose own code is
   unchanged but that read something the change altered (a module-level constant or import, a class
   attribute such as `TAX = 0.2 -> 0.25`, a decorator, a class's bases). Methods of nested classes and
   property getters, setters and deleters are included. A change nothing checkable depends on is
   listed as not checked.
2. **Slice.** Each version of the function is extracted with what it needs: module-level helpers,
   constants, classes, and the repository modules it imports. The classes its inputs are built from are
   kept in both versions too, also one named only in an annotation Python never evaluates (`from
   __future__ import annotations`, a string hint); a version that does not define such a class where the
   other does is reported as unknown, with the class named. Installed packages are imported for real
   wherever the sandbox's unprivileged user and private network are in force (see Safety; the GitHub
   Action has them, and first installs the dependencies the project declares). A package that is not
   installed, or cannot be imported inside the sandbox, becomes a stand-in that refuses to be used, so
   a run never depends on a guess about it; inputs that need it are set aside. So does a module of a
   package that fails when imported (a framework's "settings are not configured"), and an exception
   raised inside an installed package gives a counterexample a caveat. The project's own modules always
   come from the version under test, never from an installed copy, wherever they sit in the tree.
3. **Build inputs.** From type hints, defaults, call sites in the repository, how the code uses each
   parameter (also the attributes, keys and methods used by a function of the same module, or a method of
   the same class, through `self` or `cls`, that it is passed to unchanged: one call deep), and constants in the code. Two required parameters of the same type get related values half the
   time (equal, one apart, negated, re-cased, padded; a path in the fixture folder below is only ever
   repeated as it is), which comparisons between them need, and values
   drawn apart the other half, which arithmetic between them needs. Usage adds to a declared type
   without replacing it: a parameter hinted as a plain `dict` or `Mapping` also gets the keys the code
   reads (`x["k"]`, `x.get("k")`, `"k" in x`), each present or absent, with values of the hint's value
   type, or when the hint gives none, text and simple scalars (`None`, booleans, numbers) first and any
   value later in the search (a rewrite that drops a `str()` around such a value is then reported, on a
   value such as `None`). A `TypedDict` declared as a class is built with exactly its declared keys (its
   bases' too), each value of its field's declared type (any value where the checker cannot build that
   type), required keys always present and the others present or absent, as `total=`, `Required[]` and
   `NotRequired[]` say; one made by calling `TypedDict("Movie", {...})` is not recognized, and its
   parameter gets the keys the code reads, as a plain `dict` does;
   a `str` the code matches against a
   literal regular expression (`re.match`, `re.fullmatch`, `re.search`, or a compiled pattern's methods,
   on the string or its `strip()`, `lower()` and the like) is half the time a string the pattern matches
   in full. A pattern no generated string can match in full is skipped, and so is one whose strings are
   long by force (a part repeated more than 100 times, or no match shorter than 256 characters) or whose
   character classes name more than 65,536 characters in all (`[\U00010000-\U0010FFFF]`, the usual test
   for a character outside the Basic Multilingual Plane, names over a million, and Hypothesis would take
   seconds to go through them; `\w`, `.` and `[^/]` are not counted). Trying a pattern, from reading it to
   the first string generated (compiling it and Hypothesis building and checking its strategy included),
   stops after half a second, a parameter's patterns after one second and a check's after three; the first
   pattern in a run also waits, at most three seconds, for Hypothesis to prepare its regular expression
   support once (about a second in the sandbox, where it cannot keep it on disk); all of that time counts
   against the check's own. An argument the code only reads attributes from is an
   object with just those attributes (a `types.SimpleNamespace` in the report, and it behaves as one); a
   real argument may have more, and is of a class that may define `len()`, `str()`, `==`, iteration and
   the other operations only a class defines. So what the code under test does with such an object is
   noted: the attributes it looks for and does not find, and every such operation it uses. An input is set
   aside, and counted, never reported as a difference, when a version's outcome is an error of the
   object's own (an `AttributeError` for an attribute it lacks that the code did not handle itself, a
   `TypeError` from an operation a `types.SimpleNamespace` refuses), or when one version used an operation
   on it that the other did not, unless the old version returned and the two agree. An attribute the new version looks for in vain and
   handles itself (`getattr(obj, "discount", 0)`, `hasattr`, an `except AttributeError`) leaves the input
   compared, and a difference on it carries a caveat naming the attribute (tier B). The checker's own
   reading of a result (is it an iterator, what does it hold) notes nothing. A parameter hinted `Path` or
   `os.PathLike` gets concrete `pathlib.Path` values. Path-like parameters (those hinted `Path` or
   `os.PathLike`, and `str` parameters, or parameters of unknown type, named `path`, `file`, `filename`,
   `file_name`, `filepath`, `dir`, `dirname`, `directory`, `folder` or `root`, or ending in `_path`, `_dir`,
   `_directory`, `_folder`, `_file` or `_filename`) are half the time a fixed folder of sample files, or a
   file or folder in it, as a `Path` or a `str` as hinted. The folder holds a few small files (`.txt`,
   `.json`, `.csv`, `.py`, `.md`, `.log`, `.yaml`), a hidden file, an empty file, a nested folder and an
   empty folder, all with fixed modification and access times. The checker makes it, only for sandboxed
   checks, at a fixed place outside the sandbox's temporary folders, named by a hash of what it holds
   (`/var/cache/claimcheck/fixture-<hash>` when it runs as root, read-only; else
   `claimcheck/fixture-<hash>` in the user's cache folder, writable by its owner so that `rm -rf` removes
   it), and puts its access times back before a check when no other check is using it (see Safety). Where
   it cannot be had, the result has a note that says why. Instances of
   dataclasses are built with their keyword-only fields passed by name, and a class whose bases are only
   `abc.ABC` or `typing.Generic[...]` is built like one without bases (one with abstract methods then
   fails to build, and those inputs are set aside). A class a hint names is built in each version from
   where that version has it (moved behind a star import, or into the module the new version now imports
   it from); a version that does not have it gets a note, and the inputs built from it are set aside.
4. **Run both versions side by side,** each in its own copy of its modules (its own `contextvars`,
   `decimal` context and module state), plus a second copy of the old version as a control: an input
   whose old result does not repeat is set aside as nondeterministic, never reported. The control
   replays every input the old copy ran before it is consulted, so code that keeps state (a registry,
   a counter) is compared with a control that has the same history, not set aside. Each copy has its own
   working folder, as a separate process would: every copy starts in the sandbox's (`/`), a folder a
   module moves to as it loads, or a call moves to, is where that copy's later calls start, and one copy's
   move never moves another copy or the checker. A repro script starts its copies in `/` too, wherever it
   is run from.
5. **Search in phases:** call-site inputs, a sweep of boundaries (`0`, `-1`, empty, one item, values next
   to the code's constants, the ints `0` and `1` where a float is hinted), ordinary generated inputs
   (Hypothesis, aimed at running the changed lines, which also walks it to inputs fresh draws rarely
   give), repeated calls (the same instance
   with a public attribute changed in between, a new instance, the first result mutated by the caller),
   then edge cases: a fixed list first, for functions (not methods) whose parameters are plain values or
   lists of them (each parameter in turn takes NaN, the infinities, the largest and smallest float,
   integers beyond 64 bits, a lone surrogate or a NUL character; a list of floats also takes `[inf,
   -inf]`, and two parameters of one type also take the same such value together), then generated ones (huge integers, lone surrogates, control characters, perfect squares ±1,
   floats far from zero, `bool` where an `int` is expected). Only some kinds of input carry the edge-case
   caveat (tier B): NaN and the infinities, floats beyond 2\*\*53 or subnormal, integers beyond 64 bits,
   lone surrogates, private-use, unassigned and control characters, and a few more listed in the
   [plan](../research/studies/claim_check/PLAN.md#outcomes); a difference on a perfect square ±1 or a
   zero-width space is tier A. A new version that runs past the time limit does not end the search: up to
   three such inputs are kept aside and confirmed (tier B) only if no other difference turns up, and after
   four different inputs the search stops looking. The code under test cannot hold on to the limit: the
   interruption repeats every 0.05 s; every `except` clause, every `finally` block that leaves by
   `return`, `break` or `continue`, and every `__exit__` method (or lambda) that returns passes it on; and
   a call that kept running after its time was up has no result. An interruption that comes where Python
   cannot raise it (a `__del__` method, a garbage-collector callback) is dropped without printing anything,
   and without reaching a hook the code installed for such exceptions, and comes again 0.05 s later. Nor can the code take the alarm signal or the real-time timer the limit
   uses: an input on which it tries is set aside, like one on which the sandbox refused a file write.
   Reading what a call left behind has a time limit of its own; if it runs out, that state is left out of
   the comparison, not the call (a version that raised and one that returned still differ). A property
   getter that takes longer than the call limit on an input is left out for both versions on that input,
   and only it: the rest of what the call returned and left behind is still compared (a getter of a
   module-level object that has run out of time is tried again, with 0.05 s, at each of the next four calls,
   then at the 6th, 10th, 18th, 34th... call after, and is read as any getter is once it finishes in that
   time; between tries, and for the rest of a call in which it ran out of time, it is left out on the
   class's other module-level objects too, which bounds what many slow ones cost, but never on what a call
   returned or was given, so fresh copies, which run it out of time at their first calls, compare a
   result as the long-lived ones do; each copy counts its own calls, so where it ran out of time at the
   same call in both versions, both try it at the same calls). A getter cut short stops where no caller
   would leave it (one that releases a lock after its wait, not in a `finally` clause, keeps it), and what
   runs in that copy afterwards may differ for that alone: a difference found in a copy where the checker
   cut a getter short is reported at tier B, with that caveat. An
   object's stored attributes are read before its getters run, so a cache a getter fills does not count.
   Where a getter ran out of time in one version only, no difference is reported from that input, but one
   in the result where that happened only while what a call left behind was read (each result had been read
   in full by then). Where the reading met a shared object first does not matter: its full form goes where
   a walk of the forms, in name order, meets it first. Module data of more than 10,000 items is compared by
   type and by how many items it holds in all, nested ones included, counted as the forms read it (an
   object by the public names it shows and by what it stores, so an attribute turned into a property that
   reads a private one counts the same; a tuple each time it is met; an enum member, an exception or an
   unread iterator as one value), whatever order they were put in; past 200,000 items, with the number at
   the top level. After a call that runs past the time limit, the search goes on in fresh copies, since the
   interrupted call may have left its copy half-changed; a call that did not finish is never the earlier
   call of a difference. Every call, in a probe or a thread the code starts too, starts at the same stack
   depth with the same recursion headroom (a thread within a frame or two, on a 32 MB stack), on a stack
   deep recursion through C code cannot exhaust. A recursion limit the code sets, when its module loads or
   during a call, holds at once and is the headroom of its later calls; one below the depth the code has
   reached is refused, as Python refuses it. The checker's own instrumentation takes no frame: the line
   monitor is a C function (which tells each copy's code apart, even a function the change left alone), the
   checks at the start of `except` clauses call nothing until a limit has passed, and a clause tries its
   types without a call, so with no frame and no C recursion either, as Python's own matching (it compares
   classes by identity, in a list comprehension that Python 3.12 runs in the function's own frame), unless
   it names a stand-in; a clause holding an assignment expression is left as written. A counterexample is
   run once more with 40 frames less headroom, and carries a caveat (tier B) if either version's outcome
   changes, by the comparison the two versions get (what it returned, raised, printed or changed; for one
   that only the confirmation runs saw finish, the repro script is run that way). The repro script asks for
   the same stack, starts at the same depth and watches lines the same way. The search uses a fixed seed,
   so a change gets the same sequence of inputs on every run; how far down it the time budget reaches
   depends on the machine.
6. **Compare what a caller can observe:** the return value under Python's `==`; the exception type,
   and whether `except` clauses that caught it still do (a base class it lost; one the code itself
   defines counts at tier B, since an alias the new version keeps would still catch it); changes to
   the arguments, the instance and module-level data; printed output (with the line numbers of the code's
   own files left out, as in `m.py:?: UserWarning`: an edit above a line moves it) and the status a
   `sys.exit` would exit the process with; returned functions (called on derived inputs); returned context managers
   (entered and left, normally and with an exception raised inside); and which objects are shared. A
   new version that runs past the call limit (1 second unless set) on an input the old version answered
   in a tenth of that is reported at tier B, if the confirmation runs (10 seconds per call) see it too;
   if they see it finish with another difference instead (a first call that builds a table, say), that
   difference is reported, with a note that the new version needed longer than the search's limit. Differences
   callers rarely depend on are graded down: floating-point rounding (a relative difference up to 1e-9
   or an absolute one up to 1e-12, or no more than four times the old version's own change when its
   inputs move a few ulps), a new exception that subclasses the old one, dict order, private
   attributes, a moved class, an equal mapping of another type, output only on standard error, the same
   exit status with another `SystemExit.code`.
7. **Confirm and report.** A difference is shrunk to a small input, re-run on three fresh copies of
   both versions, and written out as a standalone script (standard library only, plus any installed
   package the check ran for real) that a fresh process runs with a different hash seed. Only differences that reproduce every time are reported, and the
   report shows what the fresh copies did. When fresh copies do not repeat a difference that one of the
   fixed lists gave (call-site inputs, the boundary sweep, the repeated calls, the fixed edge cases), that
   list goes on from its next input, up to twice more while the search is within its time budget; the
   boundary and fixed edge lists each stop after the budget's seconds of their own running. A difference that shows only after earlier calls (a cache
   moved from the instance to the class, a dropped `global` update, a registry that keeps the first
   handler for a name instead of the last) is searched for as one earlier call followed by the call
   that differs, trying earlier inputs that share argument values with the current one first, and is
   replayed and confirmed the same way: `Pricer(1).price(1); Pricer(0).price(1)  # the second call
   differs`. A "no difference" answer counts only if the inputs compared ran at least one changed line of
   each version that has one; the report gives how many ran. A counterexample whose input names the fixture
   folder is run once more on a second copy of the folder, its paths moved there, as a repro script run by
   another user or on another machine moves them: a copy in a new folder named as a script names its own,
   with the permissions a script gives its copy (owner-writable), at a place whose path shares no folder name
   with the fixture's (`/srv`, `/opt` or `/var/lib` as root; without root, `$XDG_RUNTIME_DIR`, or else the
   home folder, which the fixture's path under it shares; failing those, the folder that holds the fixture;
   it cannot be the temporary folder a script would use, which the sandbox may not see). If the difference does not come back (it hangs on the folder's
   path, its length or its text, or on its permissions), it is reported at tier B with the caveat "it
   depends on where the checker's sample folder is or its permissions". The report says once that paths
   under the folder name the checker's own sample files, not the project's.

## Safety

Claim Check executes the code under review. Each run is a separate Python process that, when the
checker runs as root, switches to the unprivileged `nobody` user in its own session and network
namespace (no network), sets no_new_privs, and runs under limits on CPU time, memory, file size (no
file can be written), open files and processes. Inside, an audit hook refuses file writes, sockets,
fork, exec, subprocesses and ctypes; threads are allowed. The audit hook alone is not a security
boundary; the operating-system layers are. Without root the user and network layers are skipped, and
the JSON result and the comment's footer say which layers were in force. The fixture folder offered to
path-like inputs (see Build inputs) is made outside the sandbox, before the run. As root it is read-only
and the `nobody` user owns nothing in it, so the operating system refuses every change. Without root the
code runs as the folder's owner, and only the audit hook stands in the way: it refuses opening a file for
writing, truncating, removing, renaming, linking, changing a mode, an owner, a time or an extended
attribute, and making a folder, but `os.mkfifo` and `os.mknod` raise no audit event (they can add an entry)
and `fcntl.ioctl` is audited but not refused (it can change a file's flags). What stands behind that is the
check made after every check: a check during which the folder changed in any way (an entry, a mode, a change
time) is reported as unknown, whatever it found, and the folder is made again before the next. The change
time stays in that comparison, since it is the only time that shows a change made with `fcntl.ioctl`; and
putting access times back changes it too, so a check never does that while another is in flight: each
check holds a shared lock on a file next to the folder from before it notes the folder's state until after
it compares it (as root that file is root's alone, so the sandbox's user cannot open it), and access times
are put back only by a check that can take the lock alone. Installed packages are imported inside the same sandbox;
one that needs something the sandbox refuses when it is imported (writing a cache file, opening a
socket) gets a stand-in, and every first import has its own time limit, apart from the call's.
Compiled code in a package (a database driver, an HDF5 reader) can open a socket or read a file
without the audit hook seeing it, so by default installed packages run for real only where the user
and network layers are in force; elsewhere they are stand-ins unless `--packages installed` is passed,
which prints a warning. Use it on code you would already run in CI.

The GitHub Action installs the project's dependencies before the check, and that install runs outside
the sandbox, as any CI install does. So it works on a copy of the base branch's files at its tip: it
installs what the repository declares, with the build scripts it has, never the pull request's own
files. (Not the merge base, which whoever cuts the branch chooses: it can be any commit in the base
branch's history.) Like any CI install it runs the dependencies' own install code, which your CI
already trusts. On the `pull_request` event GitHub runs the pull request's own copy of the workflow,
so a pull request can change any step of it; that is why GitHub gives runs for fork pull requests a
read-only token and no secrets. The action's Python processes start outside the checkout, so a module
the pull request adds at its root (a `json.py`, say) cannot stand in for one they import.

## Validation

Three measurements on trusted code only (the Python standard library, code written for the tests, and
refactors that agents wrote for the trial); the study on real agent pull requests stopped at its
pilot, where 19 of 60 reached a verdict and the plan needed 24 ([result](../research/studies/claim_check/README.md#pilot-result)).

- **Planted changes in the standard library**
  ([`validate_stdlib.py`](../research/studies/claim_check/validate_stdlib.py),
  [results](../research/studies/claim_check/results/stdlib_validation.json)): 80 functions from 28 standard-library modules, last run at commit `7c64735` from a clean checkout, on the same functions and planted changes as the runs at `1d26361`, `364209a`, `346bb87`, `cc2bd51`, `c68e2e7` and `901d8c8` before it. The sample is screened twice. The candidates are the top-level functions of those modules that pass a static filter (1 to 5 parameters, 3 to 80 lines, no decorator, generator, nested function, lambda or `global`, and no name for files, the clock, randomness, printing or the environment). When the sample was drawn (engine `18b00ea`), 160 of them, drawn at random, were each compared with itself, and the first 80 on which the checker found no difference and the original returned on at least a fifth of the inputs were kept, so these are functions it can run; every later run reuses those 80. **Recall:** 318 planted single-point changes (a flipped comparison or boolean, a changed constant or arithmetic operator, a negated or altered condition, a deleted statement); the checker gave a reproduced counterexample for 242 (76.1%), 178 of them at tier A, and for 242 of the 281 whose changed line ran in an input it compared (86.1%). In 4 others the changed line ran only in inputs it set aside (a stand-in, or the time limit in both versions), and it said "unknown"; counted as run, they make the share 242 of 285 (84.9%). Some planted changes cannot change behavior at all, so these are lower bounds. Without input inference (every parameter typed "anything", no constants taken from the code) it caught 191 (60.1%). **False positives:** no counterexample on any of 289 behavior-preserving rewrites (renamed locals, reformatting, a dead branch, return through a variable, if/else as an expression; 8 unknown) or on 160 functions compared with themselves (127 no difference, 33 unknown). Against `cc2bd51`, the 18 planted changes that moved are deleted statements whose removed binding the new version still reads: the checker now leaves that name undefined, as plain Python does, where it used to give it a stand-in (see Limits), and found a tier-B counterexample for each, 17 of them "unknown" before and 1 "no difference". Tier A stayed at 178; without input inference, 17 more were caught for the same reason; no rewrite or function compared with itself changed. A second run at `901d8c8` gave the same verdict, with the same counterexample input, on all 925 cases. The run at `7c64735`, after the 22 Dec changes that let installed packages such as numpy load in the sandbox, gave the same verdict as `901d8c8` on all 925. The input changes described under Build inputs came after it. They change the generated inputs of 5 of the 80 functions: three in `glob` and `ntpath.isreserved`, whose path-named parameters are now offered the fixture folder, and `statistics._exact_ratio`, through a helper it passes its parameter to. Two more now say their input type came from usage rather than from the parameter's name, with the same inputs; for the other 73 the job the checker runs is the same, byte for byte, though for 3 of them (`statistics._isfinite`, `ipaddress.v4_int_to_packed`, `urllib.parse._decode_args`) the objects built from usage are now set aside where the new version looks for an attribute they lack. Re-run on those 8 and on `copy._deepcopy_dict`, which takes a dict (their 23 planted changes, 33 rewrites and 9 comparisons with themselves), every verdict was the same as at `7c64735`; the planted changes were not re-run without input inference, which these changes do not touch. The changes after those (each copy's own working folder, objects built from usage that note the operations only a class defines, the fixture's second copy and its lock, `TypedDict` fields, the time limits on patterns) change no job the checker builds for the 80 functions; re-run on the 8 whose inputs include an object built from usage or the fixture folder (their 21 planted changes, 29 rewrites and 8 comparisons with themselves), every verdict was again the same as at `7c64735`.
- **Adversarial hunt** ([`research/studies/claim_check/hunt/`](../research/studies/claim_check/hunt/README.md)):
  340 synthetic old/new pairs written to fool the checker; earlier misses on them became fixes to the engine, so this
  is not a held-out test. Some are rewrites a careful reviewer would call
  behavior-preserving but that trip naive comparison (a loop to `sum()`, a class moved, `functools.wraps` added, a
  context manager rewritten as a class). The others are real differences that are easy to miss (a stale cached
  property, a shared class-level list, a dropped `except` base class, a time-zone switch). The labels as written
  agree with the checker on 327 of 340. Reading the code showed 11 of the 13 disagreements to be wrong labels (the
  "equivalent" rewrite really does differ, for example on an empty list, when `lo > hi`, or past 2\*\*53, where two
  orders of the same arithmetic round differently). After correcting them (engine `901d8c8`):
  - it found 162 of the 164 real differences, 140 at tier A;
  - it gave no tier-A counterexample on any of the 176 behavior-preserving pairs;
  - 56 of those got a tier-B counterexample, each with its caveat (equal under `==`, an edge-case input, set order).

  Run with installed packages imported for real instead of stand-ins, one verdict changes: a tier-B flag that
  came from a stand-in goes away. A second run at the same commit gave the same verdict on every pair. One
  behavior-preserving pair, whose old version lists objects' names in a set's order, which follows their
  memory addresses, was tier B (with the set-order caveat) at one engine commit and unknown at the others.

  The 2 misses are under Limits. After the input changes under Build inputs, the job the checker runs is the same
  for every pair but one, whose `path` parameter is now offered the fixture folder, and one more pair's input is an
  object built from usage, now set aside where the new version looks for an attribute it lacks; re-run, both gave
  the same verdict, and again after the later changes, which change no pair's job.
- **Refactor trial** ([`research/studies/claim_check/refactor_trial/`](../research/studies/claim_check/refactor_trial/README.md),
  pre-registered). One current frontier model refactored 60 standard-library functions 120 times, for readability,
  performance or modern idiom. The agents were told the function must behave exactly as before, and they could run
  and benchmark their code. Of the 108 refactors that claimed unchanged behavior, Claim Check contradicted 1 (0.9%,
  95% CI 0.2–5.1%), found no difference in 105 and could not check 2. The 1 passes `'big'` to `int.to_bytes`
  explicitly, which differs only for an argument whose `to_bytes` takes no byte order; a plain-Python re-run
  confirms it. The 2 were the removed-`else:` defect, since fixed; with the engine at `901d8c8` they are "no
  difference" and no other verdict changes. After the input changes under Build inputs, the job the checker builds
  differs for 7 of the 109 refactors it checks (path parameters now offered the fixture folder, usage through a
  helper), and 3 more take an object built from usage; re-run, all 10 gave the same verdict as at `901d8c8`.
  Three reading-only AI reviewers of the same model
  between them approved all 108, that one included. Their one request for changes, on a refactor that disclosed its change, gave
  a real difference that Claim Check missed (a year whose `%` returns an empty list).
- **Tests:** 295 in [`tests/test_claimcheck.py`](../tests/test_claimcheck.py), most of them a case that was
  once wrong, 76 for the inputs described under Build inputs (paths and the fixture folder, its second copy and
  checks in flight, dict keys and `TypedDict`s, keyword-only fields, abstract and generic bases, classes named in
  annotations, pattern strings and the time they take, usage through helpers, objects built from usage and what
  only a class defines), each copy's own working folder, inference kept per function, definitions nested too
  deeply and files Python cannot parse, in
  [`tests/test_claimcheck_inputs.py`](../tests/test_claimcheck_inputs.py), and 21 for the GitHub Action in
  [`tests/test_claimcheck_action.py`](../tests/test_claimcheck_action.py); all pass on Python 3.12 and 3.13 from a
  clean checkout.

## Limits

- **Python functions and methods it can call.** Async functions, changed signatures and constructors it
  cannot build are reported as unknown. Inputs are generated, so a difference that needs a rare input
  can be missed; "no difference on N inputs" is evidence, not a proof. A definition nested too deeply for
  the checker's tree walks (a chain of several hundred `elif`s reaches Python's recursion limit) is listed
  as not checked, with that reason; the rest of its file is checked as usual. A file nested too deeply for
  Python itself to parse (a sum of tens of thousands of terms) is listed as not checked as a whole, and the
  other files are checked as usual.
- **Inputs are arguments, the instance and module-level data,** and, for path-like parameters, the
  fixture folder of sample files. Environment variables, other files and the network are not inputs (a
  renamed environment variable is missed; code that reads other files reads those of the machine the
  check runs on, the same in both versions). The order in which a folder's entries are listed depends on
  the file system, so a difference in that order may not repeat on another machine. A repro script whose
  input names the fixture folder makes it again if it is missing: in the same place when that is where the
  checker keeps it for the user running the script, else in a new temporary folder that the input's paths
  are moved to, and which it removes when it ends; the call it prints names the paths it used. The
  checker's second copy of the folder (see Confirm and report) cannot be in that temporary folder, which
  the sandbox may not see, so a difference that hangs on the temporary folder's own name (a path that
  starts with `/tmp/`) keeps tier A while a script run elsewhere shows none. State built up by calls is
  explored one earlier call deep, with earlier inputs taken from the search itself. A difference that
  needs a longer sequence of calls, or a call to another function first, can be missed. So can the
  content of a `queue.SimpleQueue`, which cannot be read without consuming it.
- **Code that depends on time, randomness or memory addresses** is set aside by the control run, not
  compared.
- **Packages that are not installed,** or that cannot be imported inside the sandbox, are stand-ins; a
  function that needs one to run is unknown. matplotlib (it needs a folder it can write) and polars (it changes
  the process's environment on import) are two that cannot, and PyTorch failed to import properly in 6 of the 60 pilot
  pull requests. The GitHub Action installs what the base branch declares, so
  a package that only the pull request adds is a stand-in, unless it is already installed in the Python
  that runs the checker (Claim Check's own dependencies, for example). Installed packages are shared by the two
  versions within one process, as the standard library is: a version that changes a package's settings
  changes them for the other too.
- **Names the code reads that nothing binds.** Such a name gets a stand-in, like a missing package,
  unless the change removed its binding: the old version assigns or imports it at the top of the module,
  or in the same function (or one enclosing it) while reading it from the module nowhere else, and nothing
  in the new version's module can bind it as far as the checker can see (it looks for `globals()`, `sys.modules`, `enum.global_enum`, star imports,
  package submodules and attribute writes in the modules it loads). Then reading it in a function raises
  NameError, as in plain Python, and a counterexample for that function is tier B, with a caveat that
  names it: code outside the module can still set the name in ways the checker does not see (a setter
  module the package initializer imports, `setattr` with a computed name, a decorator that writes the
  caller's globals). A name neither version binds, such as a misspelling, keeps its stand-in, so the
  inputs that reach it are set aside, and a misspelt name behind a branch that other inputs skip can come
  out "no difference".
- **A catch-all the checker does not rewrite can outlast the time limit.** Every `except` clause,
  `finally` exit and returning `__exit__` of the code under test passes the interruption on, but code in
  installed packages and the standard library is not rewritten: a loop that enters
  `contextlib.suppress(BaseException)` anew on every pass can swallow every interruption, and the
  function is then unknown ("the sandbox process ran out of time").
- **Results that depend on how deep the stack goes.** Code that recurses until the interpreter stops it
  reaches a depth that depends on where it is called from. Every call starts at the same depth with the
  same headroom, but some frames are not the checker's to remove: a local `import` costs frames at every
  level, and an `except` clause that names a stand-in calls a function to leave it out (that clause
  only). A counterexample whose result changes when the call has 40 frames less room is reported at
  tier B with that caveat. Recursion that the C recursion limit stops (through C code such as `map()`,
  with the recursion limit raised) is not tried with less room, and the line monitor's first look at each
  line takes a little of that room.
- **A getter the checker cuts short.** A property getter that runs past the time limit while the checker
  reads state (a module-level object's, before or after the call) is interrupted where no caller would stop
  it. A difference found afterwards in the same copy is reported at tier B with a caveat that names the
  getter: it may be real (a module-level object of the result's class that waits, and a result that
  differs) or the interruption's (a lock the getter took and did not release), and the checker does not
  tell the two apart.
- **Line numbers the code prints on its own.** The line number after one of the code's files in a warning,
  a traceback or a logged path is left out of the comparison, but one printed without the file's path (a
  log format with `%(filename)s:%(lineno)d`, or the code's own `f_lineno`) still counts, so a rewrite
  that moves that line is reported as printing something else (tier B).
- **Interpreter settings are shared, except the recursion limit and `sys.unraisablehook`.** A module-level
  `sys.setrecursionlimit` is part of the slice and holds for the module's calls in its own copy. Each copy
  also has its own `sys.unraisablehook` (the hook that reports an exception raised in a `__del__` method),
  starting as Python's default. A module-level statement that installs one (`sys.unraisablehook = report`,
  also inside an `if` or through `setattr`) is part of the slice whenever its module is loaded, like a
  module-level `sys.setrecursionlimit`, whether or not the function uses `sys`; one installed by a function
  the module calls as it loads is not seen, and such exceptions are then printed on standard error, as
  Python's default hook prints them. Other settings a version changes when its module loads (a warnings
  filter, the locale) are shared by both versions in one process, like installed packages' settings. A
  changed module-level recursion limit or hook is listed as not checked for the file's other definitions.
- **Objects are built from attributes, not operators.** An argument the code only reads attributes from becomes an
  object with those attributes, and nothing else, which behaves as a `types.SimpleNamespace`: a rewrite that
  reads one more (a helper turned into a property of the real class), or that relies on what the real class
  defines (its `__str__`, `__len__`, `__eq__`, `__iter__`, `__hash__`, its truth value), cannot be compared on
  it, and its inputs are set aside. A difference on attributes both versions read, and use alike, is still
  found; one where the new version also looked for an attribute in vain and went on with a fallback of its
  own is reported at tier B with a caveat that names it. What the object cannot see is not noted: `type(obj)`
  (it is a subclass of `types.SimpleNamespace`, so `type(obj) is Rect` is false, and `type(obj).__name__` is
  `SimpleNamespace`), `vars(obj)`, `obj.__dict__`, `object.__getattribute__` and `inspect.getattr_static`,
  which on Python 3.12 and later is how `isinstance` checks a runtime-checkable `Protocol`'s members (the
  `isinstance` itself is noted, since it reads the object's `__class__`, as `isinstance` with an abstract
  base class such as `collections.abc.Iterable` does; `isinstance(obj, types.SimpleNamespace)` reads
  nothing and is not noted). Python's own refusals of an operation the class does not define (calling the
  object, a weak reference to it, `obj + 1`, `obj < other`) are told apart by their message, which names
  `'SimpleNamespace'` where a real one's names `'types.SimpleNamespace'`; a version that prints such a
  message prints that name. One used with an operator (`year % 4`) is tried with numbers, never with an object
  whose operator returns something unusual. The refactor trial's one difference found by a reviewer and not by the
  checker was of this kind: a comparison, `year % 4 == 0`, rewritten as a truth test, `if year % 4: return False`.

## Use

**In CI, as a GitHub Action.** Add [`claim_check/claim-check.yml`](claim_check/claim-check.yml) to
`.github/workflows/`. Its core is:

```yaml
on:
  pull_request:
    types: [opened, synchronize, reopened, edited]
permissions:
  contents: read
  pull-requests: write
jobs:
  claim-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: {fetch-depth: 0, persist-credentials: false}
      - uses: raj200501/truth-quotient@main
```

On a pull request whose title or description claims unchanged behavior, the action
([`action.yml`](../action.yml), [`tq/claimcheck/action.py`](../tq/claimcheck/action.py)) compares the pull
request's merge base with its head, writes the report to the job summary, keeps one comment on the pull
request up to date, uploads the repro scripts as an artifact and fails the check on a tier-A counterexample
(`fail-on: B` also fails on those with a caveat; `fail-on: none` only reports). Before the check it
installs the dependencies the base branch declares at its tip (`install: auto`: `requirements.txt` or
`requirements/base.txt`, `main.txt` or `prod.txt`, else the dependencies in `pyproject.toml`, else
`pip install .`), so that code using them runs for real; `install: none` skips this, and any other
value is a command to run instead, in a copy of those files. It refuses to run under
`pull_request_target`, which would put a write token and secrets within the code's reach. The check runs
through sudo where the runner allows it, as GitHub-hosted runners do, so that the code under test runs as
`nobody` without network; the token goes only to the step that comments, which runs none of the pull
request's code. A pull request from a fork gets a read-only token: the comment then fails quietly and the
report stays in the job summary. The action is tested against simulated pull-request events and a local
stand-in for GitHub's API ([`tests/test_claimcheck_action.py`](../tests/test_claimcheck_action.py)), and as a
non-root user with and without sudo; it has not yet run on GitHub's own runners.

**From the command line** (Python 3.12 or later, for `sys.monitoring`, which shows which changed lines ran):

```sh
pip install "truth-quotient[claimcheck] @ git+https://github.com/raj200501/truth-quotient"
python -m tq claim-check                                  # HEAD~1 -> HEAD in this repository
python -m tq claim-check --base main --head HEAD --claim "refactor: no behavior change"
python -m tq claim-check --worktree                       # HEAD -> uncommitted changes
python -m tq claim-check --base "$BASE" --head "$HEAD" --claim "$TITLE" --claim-body-file body.md \
    --require-claim --markdown comment.md --json results.json --repro-dir repro/
```

By default (`--packages auto`), packages installed in the Python that runs the checker are imported for
real when the sandbox's user and network layers are in force (the checker runs as root, as in the
Action), and are stand-ins otherwise. `--packages installed` imports them anyway, with a warning;
`--packages stand-ins` replaces every package outside the standard library with a stand-in. With
`--no-sandbox` (trusted code only) they are imported for real, and the comment says the code ran
without the sandbox.
`--require-claim` checks only pull requests whose title or description claims unchanged behavior
([`tq/claimcheck/claims.py`](../tq/claimcheck/claims.py)). Exit status 1 means a tier-A counterexample was
reproduced; `--fail-on B` counts those with a caveat too. Exit status 2 means the check could not run: an
argument it cannot read (a `--repo`, `--base`, `--head` or `--pr` URL, or a `--claim-body-file` given with
`--require-claim`), a pull request it could not fetch, or an internal error. Otherwise it exits 0, also when
nothing could be checked (every function unknown or not checked), when only tier-B differences were found
without `--fail-on B`, and, with `--require-claim`, when no claim of unchanged behavior is found. In the comment, tier-B differences are listed
apart and folded, so that a dict-order or `-0.0` difference does not read as the headline.

## Prior art and similar tools

Differential testing is old (McKeeman, 1998), and so is checking two programs for equivalence:
regression verification, symbolic tools such as KLEE and shadow symbolic execution. For Python,
CrossHair's `diffbehavior` searches for inputs on which two functions differ, using symbolic execution
with an SMT solver, and Hypothesis's ghostwriter writes property tests that two functions are
equivalent.

Tools that run this kind of check on a pull request already exist. As their own pages described them
on 13 Dec 2026:
- **Graphify** runs a hosted, advisory pull-request check that compares each changed function with its
  previous version, in Python and six other language families, and answers "behavior changed" (with the
  input), "proven same" within bounds, "no change found", "not checked" or "couldn't run". The pages do
  not name the method or give accuracy figures.
- **doppeldiff** (open source, JavaScript and TypeScript) runs the base and head versions of changed
  exported functions on inputs generated from their types and mined from the code, and compares return
  values, thrown errors and argument mutations, with the clock frozen and randomness seeded. It reports
  finding 3 of 13 held-out bug-fix commits.
- **RealDiff** (open source, six languages including Python) runs the existing tests on both sides and
  compares the arguments and return values of the calls they make, leaving out differences that appear
  among three runs of the base.
- **Equivl** compares two snippets on generated inputs in the browser.

What Claim Check adds, as far as those pages show:
- **No tests needed.** It slices each changed Python function out of the repository and runs it with
  the packages that are installed, with stand-ins for the rest.
- **More of what a caller sees.** Beyond return values it compares whether `except` clauses still catch,
  printed output, instance and module state, state that leaks between calls, and returned functions and
  context managers.
- **Coverage-gated agreement.** "No difference" counts only if the inputs compared ran at least one changed line
  of each version that has one, and the report gives how many ran.
- **A one-file repro script** for every counterexample.
- **Published false-positive measurements** (above).
- **It checks the pull request's claim** (`--require-claim`), and runs it in a study of how often agents'
  claims hold.

It lacks Graphify's bounded proofs and its language coverage.

On agents' pull requests themselves, Gong et al. (MSR 2026) measured how often the descriptions of AIDev
pull requests diverge from their diffs: 1.7% of 23,247 by a text-and-metadata score validated at
F1 0.63, and 3.5% among refactors. No code was executed. The planned study tests the behavior claims by
running the code.
