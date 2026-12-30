# Claim Check

**AI coding agents label their pull requests "refactor", "cleanup" or "perf" and write "no functional
changes". Claim Check tests that claim: it runs the old and the new version of each changed Python
function it can call on the same generated inputs, in a sandbox, and shows you an input where they differ, with a
standalone script that reproduces it.**

It answers with one of three things for each changed function:

| Answer | Meaning |
|---|---|
| **Counterexample** (tier A or B) | An input the old version handled, on which the new version returns something else, raises an exception that is not the old one or a subclass of it (or none, or one that lost a base class an `except` could catch it by), prints something else, exits with another status, leaves its arguments, object or module in a different state, or does not finish in time where the old version answered quickly (tier B). *Handled* means the old version returned, or rejected the input on purpose: with a `raise` statement (also one that runs while a returned iterator is read), a `ValueError`, an `OSError`, an exit through `sys.exit`, or an exception class of the code or of a library. A crash such as a `TypeError` from an operation, or the interpreter's recursion limit, on an input the code did not expect is not a promise the new version has to keep. Reproduced in fresh processes. Tier A, the strongest evidence, also needs the old version to have accepted the input, or to have rejected it by a check of the changed function's own (a `raise` statement or a `sys.exit` call in it, a check the new version drops or makes reject in another way; a new version that fails where the old one returned stays tier A), and every argument, and every argument of the constructor call that built the instance, to be of a kind the code declares: a type hint the checker could use, a default value, a literal the code compares the parameter with, or an `isinstance` check ([how it grades](#grading)). Tier B carries a caveat: both versions reject the input and differ only in how (the exception, its message, the output, the exit status), the old version rejected the input and the new one accepts it (either one unless the old version's rejection was a check of the changed function's own), an argument whose kind was inferred (from how the code uses it, from its name, from a constant taken from elsewhere in the code) or guessed, an object built from how the code uses a parameter, a value its type hint does not allow, a hint the checker could not use, a difference `==` does not see (dict order, the type of an equal value), an edge-case input, a stand-in for missing code, a name whose binding the change removed, an exception from inside an installed package that may need settings the sandbox lacks, a run that imported a package installed on a guess (at its newest version, since nothing in the repository names one; see [Limits](#limits)), and others ([plan](../research/studies/claim_check/PLAN.md#outcomes)). |
| **No difference on N inputs** | The two versions agreed on all N inputs compared, and those inputs ran at least one changed line of each version that has one (the report gives how many of the changed lines ran; lines that only inputs set aside ran do not count). Inputs set aside (a version ran past the time limit, ran into a resource limit (it could not start a thread or a process, or ran out of memory or open files), needed a stand-in, met the sandbox's refusal, or the old version did not repeat itself; or a getter ran out of time in one version only and a difference remained) are not in N; the report counts them and says why. A run that imported a package installed on a guess keeps this answer, with a note that names the package. Not a proof. |
| **Unknown / not checked** | The checker could not run it, or no compared input ran the change, with the reason: an async generator or a change between a plain and an async function, a changed signature, a constructor it cannot build, a change outside any function it can run, a change that no compared input ran (including one that only inputs set aside reached, such as inputs that needed a stand-in). Nothing is passed over in silence: added, deleted and moved files and added or removed functions are listed too. |

The wording is deliberate: Claim Check says a claim is *contradicted on this input*, never that the code
has a bug. Sometimes the new behavior is the better one; the claim that nothing changed is still false.

## What it looks like

[`claim_check/demo.py`](claim_check/demo.py) builds a small repository with one agent-style pull
request, "refactor: modernize helpers (no behavior change)", that rewrites six helpers the way coding
agents often do, then runs `tq claim-check` on it as a CI job would. The comment it writes
([`claim_check/output/comment.md`](claim_check/output/comment.md)):

> ### Claim Check: the claim "refactor: modernize helpers (no behavior change)" is contradicted
>
> 4 of 6 changed function(s) behave differently from the version they replace, on inputs the old version handled (tier A: inputs it accepted or its own check rejected, every argument of a kind the code declares).
>
> | Function | Call | Before | After | Evidence |
> |---|---|---|---|---|
> | `shop/batching.py::chunk` | `chunk([1], 1)`<br>smallest: `chunk([-1], 1)` | `[[1]]` | `[(1,)]` | tier A |
> | `shop/client.py::default_headers` | `result = default_headers(); result[<probe>] = <probe>; default_headers() # the second call differs` | `{'Accept': 'application/json', 'User-Agent': 'shop/2.3'}` | `{'Accept': 'application/json', 'User-Agent': 'shop/2.3', <probe>: <probe>}` | tier A |
> | `shop/text.py::slugify` | `slugify('ß')` | `''` | `'ß'` | tier A |
> | `shop/timeutil.py::to_utc_iso` | `to_utc_iso(1.5)`<br>smallest: `to_utc_iso(0.0)` | `'1970-01-01T00:00:01.500000'` | `'1969-12-31T20:30:01.500000'` | tier A |
>
> Each row reproduced in fresh processes. Repro scripts (standard library only; exit status 1 when the versions differ): output/repro/. A repro script runs the pull request's code with no sandbox, as whoever runs it: run it only in a throwaway container or virtual machine. Where a call has a smallest input under it, the call shown is the most ordinary input found that shows the same difference, and the smallest is the one the search shrank it to; both reproduced in fresh processes.
>
> <details><summary>1 more function(s) differ only with a caveat (such as an input both versions reject or only the new version accepts, an argument of a kind the code does not declare, an edge-case input, a difference <code>==</code> does not see, a stand-in for missing code, or a package installed on a guess)</summary>
>
> | Function | Call | Before | After | Evidence |
> |---|---|---|---|---|
> | `shop/stats.py::mean` | `mean([float('inf'), float('-inf')])` | `nan` | raises `builtins.ValueError` | tier B: edge-case input (nan or infinite float) |
>
> </details>
>
> No difference found (not a proof): `total_quantity` (400 inputs, changed lines run: old 4/4, new 1/1)
>
> <sub>Claim Check runs the old and the new version of each changed function on generated inputs, each in a sandbox without network or file writes outside temporary folders of its own. A difference counts only on an input the old version handled (it returned, rejected the input with an error it raises on purpose, or exited through <code>sys.exit</code>) and only if it repeats in fresh processes. Tier A needs the old version to have accepted the input (returned, not raised) or to have rejected it by a check of the changed function's own (a raise statement or sys.exit call in it), every argument to be of a kind the code declares (a type hint, a default value, a literal the code compares it with, an isinstance check), and no other caveat; every other difference is tier B, with the caveats that say why.</sub>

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
two dependency slices and the checker's loader, and needs Python 3.10 or later on Linux or macOS (its
time limits use `signal.setitimer`, which Windows lacks; a script for code that used installed packages names
them, and imports exactly those).

**A repro script runs the pull request's code with no sandbox,** with the rights of whoever runs it: the
checker ran that code in its sandbox, the script does not. Run a script from a pull request you do not trust
only in a throwaway container or virtual machine. Code can tell the two kinds of run apart (the user, the
network, the environment), so code written to do so can behave one way in the check and another in the
script. Each script says so at its top, and so does the report wherever it points to the scripts.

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
    X -->|difference| F["Shrink, confirm on fresh copies,<br/>look for a more ordinary input,<br/>write a one-file repro script"]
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
   Action has them, and first installs the dependencies the project declares, and packages the changed
   code imports without declaring them). A package that is not installed, or cannot be imported inside
   the sandbox, becomes a stand-in that refuses to be used, so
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
   in full: as it is, with a newline appended when the pattern has a `$` (which also matches before a
   newline that ends the string, so `re.match(r"\d$", s)` and `re.fullmatch(r"\d", s)` differ on
   `"1\n"`), and, for a pattern with `^` or `$` under `re.MULTILINE`, as the last line of a short text.
   A pattern no generated string can match in full is skipped, and so is one whose strings are long by force
   (a part repeated more than 100 times, or no match shorter than 256 characters) or whose character classes name more than 65,536 characters in all (`[\U00010000-\U0010FFFF]`, the usual test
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
   `TypeError` from an operation a `types.SimpleNamespace` refuses; also one met in a finalizer, which
   Python reports and goes on from), or when one version used an operation
   on it that the other did not, unless the old version returned and the two agree. An attribute the new version looks for in vain and
   handles itself (`getattr(obj, "discount", 0)`, `hasattr`, an `except AttributeError`) leaves the input
   compared, and a difference on it carries a caveat naming the attribute (tier B). The checker's own
   reading of a result (is it an iterator, what does it hold) notes nothing. In an async function's run,
   everything from the call until the run has ended counts as the code's (its tasks, the end of the run,
   the garbage collected after it), and what an earlier call in the same copy did counts for the call
   after it, as for any function. A parameter hinted `Path` or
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

   An `async def` function or method (a static or a class method too) runs as `asyncio.run(main())` runs a
   `main` that builds the call's arguments and awaits it: one coroutine of the checker's does both in an event
   loop of the run's own, and the run then ends as `asyncio.run` ends one (the tasks still pending cancelled,
   async generators closed, the loop closed), inside the call's time limit, with its state and lines watched
   as for any call; what it returns or raises is the outcome. Every loop is of one class (asyncio's selector
   loop, whatever event loop policy the code sets), with debugging off, so both versions run under the same
   loop. Calls the checker makes one after the other in one copy (an earlier call, a second call) are one
   program, run exactly as printed: that coroutine awaits them in turn, with no turn of the loop between them,
   as `await f(a); await f(b)` does, so a task the first call left gets the turns the printed calls give it
   and no others; a lock or an event the first call left bound to the loop still works in the next, and the
   context variables a call set are set for the next. The repro script runs the calls the same way, and the
   inputs of a long-lived copy share that copy's loop. The garbage collector runs as in any program (automatic
   collection on, none of the code's objects frozen, objects made at import as collectable as any), so a
   collection comes when allocations pass a threshold, at another point in a version that allocates more. What
   is written while a collection runs, on standard output or standard error (a `__del__` method that prints,
   asyncio's "Task exception was never retrieved" for a failed task held in a reference cycle, a warning or a
   log message from a finalizer), is therefore left out of each call's output and compared once for the whole
   run: the run ends with one more collection, and each version's run gives the lines written while garbage
   was collected, compared in any order. A difference there is at most tier B, with a caveat that says so.
   Garbage left before the run (by earlier runs, other copies or the checker) is collected first, printing
   nothing. A plain (not async) call is treated the same way, as a run of its own: the garbage there is before
   it is collected first, printing nothing; what is written while a collection runs during the call is left
   out of its printed output; the call ends with one more collection, before what it left behind is read; and
   the lines each version's call wrote while garbage was collected are compared in any order, at most tier B
   with the same caveat (a version that only allocates more starts a collection inside its call, which frees
   its own cycles there, and, before this, the other copies' too). A `__del__` that runs inside the call
   because reference counting freed its object (no reference cycle) runs at the same point in any program,
   and what it prints is the call's own output, compared as before. So that these collections do not go
   through the checker's own objects every time, the process that checks a function freezes the objects it
   holds before any module of the code loads (one collection,
   then `gc.freeze()`: the checker's objects, Hypothesis's and the standard library's), and the repro script
   does the same. A program can see that in two ways only: `gc.get_freeze_count()` is not 0, and a
   `gc.unfreeze()` in the code unfreezes the checker's objects as well, which changes nothing for the code's
   own (later collections take longer). What the code froze is unfrozen when its run ends, and the checker's
   objects with it. Every run starts with no warning remembered, and a coroutine never awaited is reported as
   `sys:1: RuntimeWarning: coroutine '...' was never awaited` whichever frame freed it (the code's own line or
   asyncio's). An event loop, or its selector, wherever a result or a state holds one, is one mark, the
   same in every copy (each copy's loop holds file descriptors of its own); an asyncio lock, event,
   condition, semaphore, barrier, queue, timeout or callback handle is compared by what a caller can see of
   it (locked or set, the count left, the items queued in the order they come out, the callback and its
   arguments, whether it was cancelled). A task or a future the code returns or keeps is compared by its
   state and its result or exception, and printed text without the number asyncio names each task with
   (`Task-12`), which no two runs share. When a counterexample's runs cancelled tasks still pending at the
   end, the input runs again in fresh copies with those tasks given time to finish first; a difference that
   then changes or goes away depends on their being cancelled (a longer-lived program would let them finish)
   and carries that caveat (tier B). Only a definite outcome of that run counts: when it is set aside
   instead (letting the tasks finish made the run vary, or run past the time limit), the caveat says that
   this could not be checked, and the counterexample is tier B. Async generators, async properties and
   async constructors are not run, nor a function that changed between a plain and an async one.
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
   zero-width space carries no such caveat. A new version that runs past the time limit does not end the search: up to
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
   that only the confirmation runs saw finish, the repro script is run that way). An outcome that changes
   there only in the order of items gets the caveat about iteration order instead: those copies lay memory
   out another way, and a set of objects hashed by identity (the sets of tasks `asyncio.wait` returns) is
   iterated in another order. The repro script asks for
   the same stack, starts at the same depth and watches lines the same way. The search uses a fixed seed,
   so a change gets the same sequence of inputs on every run; how far down it the time budget reaches
   depends on the machine. So does the call shown for a counterexample: once an input differs, it is
   made smaller within the same time budget, and where that stops depends on how fast the machine is,
   so two runs on a loaded machine can show different calls (and repro scripts) for the same
   counterexample.
6. **Compare what a caller can observe:** the return value under Python's `==`; the exception type,
   and whether `except` clauses that caught it still do (a base class it lost; one the code itself
   defines counts at tier B, since an alias the new version keeps would still catch it); changes to
   the arguments, the instance and module-level data; printed output, all of it (with the line numbers of
   the code's own files left out, as in `m.py:?: UserWarning`: an edit above a line moves it; past the first
   4,000 characters of a stream, which are kept as text, by the stream's length and a digest of all of it, so
   the report shows a long stream's length but not where past that point it differs) and the status a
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

   A version can also differ before any call, while its modules load. A module-level statement of the new
   version's slice that raises as its module loads, where the old version's slice raises no error of that type
   in that module (a decorator misused, `enum.unique` on members with the same value, a class body that raises),
   is a counterexample of its own, whose call is the import of that module, if it fails again when the new
   version's modules are loaded once more. A failure the checker may have caused does not count (a stand-in
   used, a time limit, a `NameError` or `ImportError`, the recursion or memory limit, something the sandbox
   refused, an error raised inside an installed package). Each version's slice holds only what its function
   needs, so a statement both versions' files run when they are imported (an import at the top of both files, a
   module-level call) can be in the new version's slice alone, when only the new function uses what it binds;
   when it then fails (it reads a settings file the sandbox does not have), the old version's program would
   fail the same way. So such a failure counts only when the old version's own program would not fail the same
   way. Where the failing statement has a copy with the same text (positions and comments aside) at the top
   level of the same module in the old version, and that module is one the old version's program always loads
   when the function's module is imported (that module and the packages above it, and every repository module
   that one of those imports with a plain `import` or `from ... import` statement at its own top level, not
   inside an `if`, a `try`, a function or a class, followed from module to module), the checker runs the old
   version's copy too, with what it needs from the old version's code, loaded from the function's module as
   the old version's program loads it. If the copy fails in the same place with an error of the same type, the
   load failure is not a difference the change made: the function is unknown, with a reason that names the
   module, the line and the error ("both versions fail when appconfig is loaded (line 11: RuntimeError:
   ...)"), as other load failures are reported, not a counterexample. A failure in a statement only the new
   version has (a new import at the top of a file, a changed module-level statement, a file only the new
   version has) stays a counterexample, and so does one that comes from code the change made (a changed
   function the statement calls), since the copy runs the old version's code, which does not fail that way.
   When the new version fails in more than one place, the function is unknown only if the copy fails the same
   way in every one of them; otherwise the first failure the copy does not share is the counterexample. The
   repro script makes the same check with the same code.
7. **Confirm and report.** A difference is shrunk to a small input, re-run on three fresh copies of
   both versions, and written out as a standalone script (standard library only, plus any installed
   package the check ran for real) that a fresh process runs with a different hash seed. Only differences that reproduce every time are reported, and the
   report shows what the fresh copies did. The input it shows is the most ordinary one found that shows the
   same difference, with the smallest beside it when they differ (see [More ordinary inputs](#more-ordinary-inputs)).
   When fresh copies do not repeat a difference that one of the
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
   with the fixture's modes, owned by the user who runs the code (the sandbox's user as root), as a
   script's own copy is owned by whoever runs it, at a place whose path shares no folder name
   with the fixture's (`/srv`, `/opt` or `/var/lib` as root; without root, `$XDG_RUNTIME_DIR`, or else the
   home folder, which the fixture's path under it shares; failing those, the folder that holds the fixture;
   it cannot be the temporary folder a script would use, which the sandbox may not see). If the difference does not come back (it hangs on the folder's
   path, its length or its text, or on its permissions), it is reported at tier B with the caveat "it
   depends on where the checker's sample folder is or its permissions". A counterexample in which a
   version was refused by the operating system (a `PermissionError` from EACCES or EPERM, not the
   sandbox's own refusal) is tier B with the caveat that the check ran the code as an unprivileged user,
   and a repro script run as root says so too: with other privileges the difference may not show. The report says once that paths
   under the folder name the checker's own sample files, not the project's. Where packages were installed on a guess (see
   [Limits](#limits)), whoever installed them (the GitHub Action, the study's runner, the command line's
   `--guessed`) gives the checker the projects and their folder, and the checker reads, once per check and
   outside the sandbox, which module files each of those distributions installed (its `RECORD`). At its end,
   after both versions and the fresh copies ran (after their runs' garbage collections too), the search's process lists the modules it holds whose file lies in a package folder, and so does
   each run of the repro script (the two confirmation runs, the second pair after a slow first call, the runs
   with less recursion headroom or with pending tasks let finish, and the run on the fixture's second copy);
   a module whose file a guessed distribution installed means the run imported that project. A
   counterexample whose search or confirmation runs imported one is graded at most tier B, with a caveat
   that names it, such as "the run imported polars (installed on a guess at its newest version, since
   nothing in the repository names a version; the project's users may run another version)"; so is one
   whose runs could not say. A "no difference" answer whose run imported one keeps its verdict, with a note
   that names the projects. By file, not by name: a namespace package that a guessed project shares with a
   declared one (`google`, `azure`) counts only when a module the guessed project installed was loaded, and
   a package that only a declared package imports counts too. The checker's own modules are not in package
   folders, and a stand-in is not a module, so neither counts: the list is read from each module's own
   namespace, and asks nothing of a stand-in (an object built from usage, or a stub) put in `sys.modules`,
   of a module's `__getattr__`, or of a module that `importlib.util.LazyLoader` has not loaded yet, which
   counts by its file and stays unloaded. Each result keeps the list (`guessed_imports`, the projects and
   their modules), as does each confirmation run its repro record holds; the other runs of the script add to
   the result's list without being kept.
8. <a id="grading"></a>**Grade.** A reproduced counterexample is tier A when nothing qualifies it, else tier B with a
   caveat for each cause (one caveat per cause, however many arguments or outcomes it covers). Besides the
   caveats above (an edge-case input, a difference `==` does not see, a stand-in, a hang, and the others),
   these rules decide what tier A means:
   - **Both versions reject the input** (each ends with an exception, a `SystemExit` with an error status
     included; or one raises at the call and the other only while its result is read): tier B, with the caveat
     "both versions reject this input; they differ only in how (...)", naming what differs: the exception
     (and the `except` that no longer catches it), its message, the exit status or `SystemExit.code`, the
     printed or error output, the state after the call. Such an input is one whose answer callers do not
     depend on beyond its being an error, when the old version's rejection did not come from a check of the
     changed function's own (see the exception below).
   - **The old version rejected the input and the new one accepts it** (returns, or exits with status 0):
     tier B, with the caveat "the old version rejected this input (ValueError); the new version accepts it".
   - **The exception: a check of the changed function's own.** When the old version's rejection came from the
     changed function's own code on purpose (a `raise` statement in its body or in a function defined inside it,
     also one that runs while a returned iterator is read, or its own call of `sys.exit`) and every argument
     is of a kind the code declares (the next rule), neither caveat applies: the change drops a check the old
     version made, or makes it reject in another way (another exception, one that lost a base class an `except`
     caught it by, another exit status, other output, at another time), which callers can depend on, so the
     counterexample stays tier A (old: `if n < 0: raise ValueError('negative')`, new: no check; `f(-1)` is a
     tier-A counterexample). A difference `==` does not see between the two exceptions keeps its caveat ("both
     versions raise SystemExit; ..."). A rejection that came from a function the changed one calls (a helper of
     the project, a library, a builtin such as `int(text)`, a helper that calls `sys.exit`), from one of
     Python's own operations, or on an argument whose kind the code does not declare gets the caveats above. A
     new version that fails where the old one returned stays tier A.
   - **Every argument's kind comes from what the code declares.** For each argument of the input, and each
     argument of the constructor call that built the instance a method is called on (an argument left out,
     whose default is used, has nothing to check), the value must be of a kind the code itself declares: one
     its type hint allows (where the checker could use the hint), the kind of its default (or `None` where the
     default is `None`), a kind the code compares the parameter with a literal of (`x == "a"`, `x > 0`, `x is
     None`), or one an `isinstance` check names. Otherwise the counterexample is tier B with one caveat that
     says, for each such argument, what its kind came from: how the code uses it (`len(x)`, iterating over it,
     indexing it, calling one of its methods, arithmetic, a constant the code combines it with), its name, a
     guess (nothing in the code says), an object built from the attributes the code reads of it, a constant
     taken from a call elsewhere in the code (a call-site input of an undeclared kind), a value its usable hint
     does not allow (`None` for a hint that is not `Optional`), or a hint the checker could not use (a class it
     does not find, `np.array`, the items of `list[np.ndarray]`, the signature of a `Callable[[int], int]`,
     for which it passes stand-in functions). Truthiness and formatting (`if x:`, `f"{x}"`) tell no kind, so a
     parameter used only that way is a guess. A call without arguments and a module that fails to load have
     nothing to infer. A hint or default that names a container but not its items (a bare `list` or `dict`
     hint, `list[Any]`, a default of `()` or `[]`) declares the container's kind and leaves its items open, as
     `Any` does: items of any kind pass, so a call such as `order(names=([], [0]))` for `def order(names=())`
     can be tier A although nothing in the code declares lists as its items.

### More ordinary inputs

Shrinking ends at the smallest input that shows a difference, and that is often the emptiest one: `''`, `{}`,
`[]`, `0`, a lone comma. A reader takes such an input for an edge case even where any input shows the difference.
So once a difference is confirmed on fresh copies, the search's own sandboxed process looks for a more ordinary
input of the same kinds that shows it ([`ordinary.py`](../tq/claimcheck/ordinary.py)), and the input the report
shows is the most ordinary one found. The rule:

- **Substitutes of the same kind.** Each argument (and the instance) that is not already ordinary takes, in turn,
  values of exactly its own type: a `str` the words `'hello'`, `'Alice'`, `'the quick brown fox'`, `'report.txt'`
  (first, for a path-like parameter), `'red, green, blue'`, `'red, green,'` and `'42'`, and, when it is up to three
  characters of punctuation or spaces, the same characters next to a word (`'red,'`, `', blue'`); an `int` 2, 1, 3
  and 10; a `float` 1.5, 2.5, 0.5 and 10.0; `bytes` `b'hello'` and `b'data'`. A list, tuple, set, frozenset, dict,
  iterator argument, instance of the code's own class or object built from usage takes the same value with its
  parts that are not ordinary made typical, then with all of them typical: `'red'`, `'green'`, `'blue'` for its
  strings, 1, 2, 3 for its ints, equal values staying equal and distinct ones distinct; an empty one gets two items
  (then one, then three) of the kind its hint names, and an empty dict the keys the code reads, where the checker
  knows them (a `TypedDict`'s required keys, at least). A value with an edge note (NaN, a lone surrogate, an integer
  beyond 64 bits), a `bool`, `None`, an enum or `Literal` member, a path, a decimal, a date and a callable stay as
  they are.
- **One argument at a time, then all together.** First each argument alone, in order, until a substitute that is
  itself ordinary keeps the difference; then every argument at once, with its most ordinary substitute that kept
  the difference alone, and with its first, its second and its third substitute; when three or more arguments
  kept it alone and their best ones together do not, those are added one argument at a time while the difference
  stays. At most 64 inputs (8 of them kept for the inputs that change several arguments) and 3 seconds in all.
  Nothing is tried for an input from a call site, for a new version that ran past the time limit, for a difference
  that needs an earlier call, or when less than 30 seconds of the search process's time limit is left.
- **What counts.** An input counts only if fresh copies of both versions and the control run it as the search
  requires (the control repeats the old result) and it gives the same tier and exactly the same class of
  difference, with the same stand-ins looked at and the same edge notes.
- **The most ordinary.** Inputs are compared on, in this order: fewer values with an edge note; fewer empty
  strings, bytes and containers; fewer `None`s, zeros and negative numbers; fewer non-empty strings that are not
  plain text (plain: ASCII letters, digits, spaces and `.,;:-_/'!?()`, at least one letter or digit, no space at
  either end); then the distance from typical sizes (a string of 2 to 24 characters, a container of at most 3
  items, an int of at most four digits, a positive float from 0.001 to 1,000,000). Every value counts, at any
  depth. A tie goes to the input tried first, and the smallest input wins a tie with any other.
- **Confirmed as the smallest one was.** The most ordinary input is re-run on three fresh copies (the next one, up
  to three, if it does not repeat there, and none once the time that would take is no longer left before the
  search process's limit), and its counterexample must match the smallest one's in everything a caveat reads (the
  class, the stand-ins, the edge notes, the depth, order and cancellation checks). The engine
  confirms and grades the smallest input first, exactly as before; then it runs the more ordinary input's own
  repro script in two fresh processes (hash seeds 0 and 1, and on the fixture's second copy if the input names the
  folder) and shows that input only if it reproduces and gets exactly the same tier, caveats and provenance.
  Otherwise the smallest input is shown. The verdict and the tier never change, and no value becomes one of
  another kind.
- **What the result keeps.** When a more ordinary input is shown, the counterexample keeps the smallest one as
  `minimal_input` (its call, its input, both outcomes and its repro script's digest and runs), and the repro
  script is the shown input's. `ordinary_input` says how many inputs were tried and kept, and why the smallest
  input was kept, when it was (with the call of a more ordinary input that was confirmed on fresh copies and then
  not shown). The text report gives the call as "the most ordinary input found that shows this
  difference" with "smallest input found:" under it, and the comment puts the smallest under the call, with a
  sentence that says which is which: `split_tags('red, green,')`, smallest `split_tags('')`.

## Safety

Claim Check executes the code under review. Each run is a separate Python process. What holds against
code written to get out is the operating system's layers around that process; the audit hook inside it
keeps a write or a socket made by accident from changing the comparison, and is no boundary.

Always, the process has a session of its own, no_new_privs, no inherited environment, and limits on CPU
time, address space, file size (zero: no file it writes can get content), open files (1024) and core
dumps, and the checker reads at most 64 MiB of what it writes: past that it stops the run, and the
answer is unknown ("the run wrote more than 64 MiB of output"). What a run gives as its result is read
as untrusted: one that is not a JSON object, nests too deeply or holds more than a million values gives
that function unknown with the reason, and the checker's failure on one function costs only that
function its result. As root on Linux (the GitHub Action runs the check through sudo where the runner allows it), it
also gets the layers the host allows, which the checker finds once, with probe runs of its own code,
never from anything a run does:

- the unprivileged `nobody` user, with at most 64 tasks: the limit of its own cgroup (below), or, on a host
  where the checker cannot make one, `RLIMIT_NPROC`, which counts every task of the user, so that runs at
  the same time share it there;
- a network namespace (no network) and an IPC namespace (System V and POSIX IPC objects end with the run);
- a PID namespace, with a `/proc` of its own: the run sees and reaches only its own processes (signals,
  priorities, processor affinity, ptrace, pidfds), and every process it starts ends when it ends;
- a memory cgroup of its own (cgroup v2, or the memory and pids controllers of cgroup v1): its limit is
  the run's memory limit, with no swap, and 64 tasks. It counts what the address-space limit does not
  (files in memory, tmpfs files, shared memory), and the checker ends what is left in it and removes it
  after the run;
- a seccomp filter (x86_64 and aarch64): no kernel keyrings, which no namespace separates; no new user
  namespaces; no io_uring, userfaultfd or perf_event_open, large parts of the kernel that ordinary code does
  not use; and sockets of the Unix, IPv4, IPv6 and netlink families only (`AF_VSOCK`, which reaches a
  virtual machine's host past any network namespace, and every other family are refused, as by a kernel
  without them). It covers every way into the kernel the processor has: on x86_64 also x32's calls and
  i386's (`int 0x80`, whose `socketcall` makes no socket at all), on aarch64 also arm's;
- the private folders, which come with Landlock and the memory cgroup, or not at all. In a mount namespace
  of its own, with every mount made private first, the whole file system is read-only, and `/tmp`,
  `/var/tmp`, `/dev/shm` and the other folders every user may write to are empty folders of a tmpfs of
  its own, 64 MiB in all, gone when the run ends. `/run` and `/var/run`, where the host keeps its Unix
  sockets, are empty and read-only; `/dev/log`, when it is a socket, and any socket inside a folder bound
  back in are `/dev/null`, and so are `/dev/ptmx` and `/dev/pts/ptmx`, which would hand the run one of the
  host's ptys. Folders the run reads from under those (the interpreter's, the checker's, the installed
  packages') are bound back in, read-only; a folder it would read that is itself one of them (`/tmp` on the
  import path, where a script in `/tmp` started the checker) is left out, and the run reads its own empty
  one there. No variable points into the private folders: `tempfile`, and the packages that look for a
  temporary folder, find the private `/tmp` by themselves (matplotlib keeps its configuration in a folder
  it makes there), and a repro script removes `TMPDIR`, `TEMP`, `TMP`, the XDG folders, `MPLCONFIGDIR` and the login names
  (`LOGNAME`, `USER`, `LNAME`, `USERNAME`, which the sandbox does not set either)
  before it runs the code, and says so, so that the user's run sees what the search and the confirming
  runs saw. `HOME` stays `/nonexistent`, as the password database has it. The file-size limit is then
  64 MiB. Landlock
  lets the run write beneath its private folders (and to `/dev/null`) and nowhere else, whatever it
  runs, compiled code included, and keeps it from tracing or reading the files of any process outside
  it. Landlock scopes signals from its ABI 6 (Linux 6.12); the PID namespace scopes them on any kernel.

A layer the checker plans for a run and cannot set up there makes that run fail ("the sandbox could not
be set up for this run"): Python's subprocess module reports it through a pipe of its own before the
code starts, so a run cannot fake it, and no run is repeated without the layer. Where the host lacks a
layer (without root, all of them), runs go without it. The JSON result's `isolation.layers` is what a
probe run had (`sandbox.isolation()`: each layer, the Landlock ABI, and why a layer is off), each
function's result and each repro run carry the layers their own process had (`layers`), and the
comment's footer says whether the layers that hold against native code were all in force. The weakest
run decides: the footer, and `isolation.level`, claim those layers only if every run had them
(`isolation.runs_short_of_a_layer` counts the runs that did not). A process that gives no result
(one that ran out of time or wrote too much included) leaves the last 600 characters of its standard
error (Python's traceback, say), with any credentials in URLs hidden, in a field of their own,
`stderr_tail`: the reason, the report and the comment never show them.

A limit can stop either version on any input, whatever the code: one run's 64 tasks and 2 GiB of address
space (in which each thread reserves its stack), what other runs and programs hold at the same time.
So where a version could not start a thread or a process for a limit (`RuntimeError: can't start new
thread`, `EAGAIN` from `fork`, `subprocess` or `threading`) or ran out of memory or open files
(`MemoryError`, `ENOMEM`, `EMFILE`, `ENFILE`), raised or caught by the code, the input is set aside with
that reason and counted, in the search, the confirming runs and the repro script alike (which then
prints "set aside" and exits 0). An async function's calls count alike, wherever its tasks and threads
meet the limit while the call runs.

The layers keep the code in; they do not keep it honest. The code under test runs in the same process as
the comparison of its results, so code written to deceive the check can change what the check reports
(it can write to the pipe the search's result goes back through, or print a result line of its own in a
confirming run). The check is evidence about ordinary code, not a defence against code that targets it
([SECURITY.md](../SECURITY.md)).

Inside, an audit hook refuses file writes, sockets, fork, exec, subprocesses, memory maps and changes to
environment variables; threads are allowed, and so are unconnected AF_UNIX sockets, which an asyncio event
loop makes to wake itself (binding, connecting or sending to an address stays refused, as does every other
socket family), and so is opening the null device for writing by its path (`/dev/null` itself, symbolic
links resolved; not another device, nor a file descriptor): what is written there goes nowhere, and dill,
which datasets imports, opens it so when it is imported. While a module is being imported (an installed package, or a
module of the standard library), the hook lets the import change environment variables, map memory
(anonymous, or a file it only reads) and write inside the private folders, and nowhere else: jax sets
variables when it is imported, polars maps memory, and matplotlib, polars and datasets need a writable
configuration, cache or temporary folder. The checker loads the code's own modules itself, not as
imports, but the code under test can reach that exception on purpose: a call can run code of its own
through a frame of the import system, or import a module of its own making. What it then gets (variables,
maps of memory, files in the private folders) stays inside the process and its private folders, as do
the 1024 open files. Where the process confirms for itself, before the code runs, that it is `nobody`
with no_new_privs, the private network, the private folders and Landlock in force (which only a checker
running as root sets up), the hook does not refuse ctypes: installed packages run native code there
through their extension modules, which the hook cannot see, so refusing ctypes protected nothing the
operating-system layers do not, and it kept PyTorch, the packages built on it, ray and pycryptodome from
being imported. Elsewhere it still refuses ctypes. The ways past the hook that remain are listed under
[Limits](#limits).

The fixture folder offered to path-like inputs (see Build inputs) is made outside the sandbox, before
the run. As root it is read-only and the `nobody` user owns nothing in it, so the operating system
refuses every change; it is outside the private folders, so a run reads it where it is, and Landlock
lets it write nothing there. Without root the code runs as the folder's owner, and only the audit hook
stands in the way: it refuses opening a file for writing, truncating, removing, renaming, linking,
changing a mode, an owner, a time or an extended attribute, and making a folder, but `os.mkfifo` and
`os.mknod` raise no audit event (they can add an entry) and `fcntl.ioctl` is audited but not refused (it
can change a file's flags). What stands behind that is the check made after every check: a check during
which the folder changed in any way (an entry, a mode, a change time) is reported as unknown, whatever it
found, and the folder is made again before the next. The change time stays in that comparison, since it
is the only time that shows a change made with `fcntl.ioctl`; and putting access times back changes it
too, so a check never does that while another is in flight: each check holds a shared lock on a file next
to the folder from before it notes the folder's state until after it compares it (as root that file is
root's alone, so the sandbox's user cannot open it), and access times are put back only by a check that
can take the lock alone.

Installed packages are imported inside the same sandbox; one that needs something the sandbox refuses
when it is imported (writing a file outside the private folders, opening a socket) gets a stand-in, and
every first import has its own time limit, apart from the call's. Compiled code in a package (a database
driver, an HDF5 reader) can open a socket or write a file without the audit hook seeing it, so by
default installed packages run for real only where the user, network, private-folder (with its memory
cgroup) and Landlock layers are all in force; elsewhere they are stand-ins unless `--packages installed`
is passed, which prints a warning. Use it on code you would already run in CI.

The GitHub Action installs the project's dependencies before the check, and that install runs outside
the sandbox, as any CI install does. So it works on a copy of the base branch's files at its tip: it
installs what the repository declares, with the build scripts it has, never the pull request's own
files. (Not the merge base, which whoever cuts the branch chooses: it can be any commit in the base
branch's history.) Like any CI install it runs the dependencies' own install code, which your CI
already trusts. Packages that the changed files import there but that nothing declares and the runner's
Python lacks are a guess, so they are treated as the code under test is: installed from wheels only (no
package code runs while a wheel is installed), with an environment that holds no credentials and reads
no pip configuration, into a folder of their own that only the sandbox imports from (its `.pth` files
never run) and that is removed after the check. A guess never names a project that the repository
names as a dependency (in the files listed under Limits), whatever version it pins and whether or not
that version installed. Such a project can still come in as a requirement of a guessed package, at
whatever version pip picks for it; it then counts as installed on a guess like the package that brought
it, so a counterexample whose runs imported it is graded tier B at most and a "no difference" result
gets a note. Nothing is guessed when the install of what the repository declares failed (pip
installs all of it or none of it, so the versions it would have brought in are unknown), when a file
that declares dependencies cannot be read in full without running the build, or when the files cannot
all be read within the guess's limits; the report then names the packages that were not installed. On
the `pull_request` event GitHub runs the pull
request's own copy of the workflow, so a pull request can change any step of it; that is why GitHub
gives runs for fork pull requests a read-only token and no secrets. The action's Python processes start
outside the checkout, so a module the pull request adds at its root (a `json.py`, say) cannot stand in
for one they import.

## Validation

Three measurements on trusted code only (the Python standard library, code written for the tests, and
refactors that agents wrote for the trial). The study on real agent pull requests stopped at its second
pilot, a fresh draw after the engine changed, where 20 of 60 reached a verdict (the first pilot: 19) and the plan
needed 24; blind review confirmed 3 of that pilot's 15 tier-A counterexamples as contradicted claims
([result](../research/studies/claim_check/README.md#second-pilot)).

- **Planted changes in the standard library**
  ([`validate_stdlib.py`](../research/studies/claim_check/validate_stdlib.py),
  [results](../research/studies/claim_check/results/stdlib_validation.json)): 80 functions from 28 standard-library modules, last run at commit `b8a6252` (the second pilot's engine; its engine code is `c5782d7`'s) from a clean checkout on 30 Dec 2026, on the same functions and planted changes as the runs at `1d26361`, `364209a`, `346bb87`, `cc2bd51`, `c68e2e7`, `901d8c8`, `7c64735` and `2f5df1a` before it. The sample is screened twice. The candidates are the top-level functions of those modules that pass a static filter (1 to 5 parameters, 3 to 80 lines, no decorator, generator, nested function, lambda or `global`, and no name for files, the clock, randomness, printing or the environment). When the sample was drawn (engine `18b00ea`), 160 of them, drawn at random, were each compared with itself, and the first 80 on which the checker found no difference and the original returned on at least a fifth of the inputs were kept, so these are functions it can run; every later run reuses those 80. **Recall:** 318 planted single-point changes (a flipped comparison or boolean, a changed constant or arithmetic operator, a negated or altered condition, a deleted statement); the checker gave a reproduced counterexample for 242 (76.1%), 48 of them at tier A under the present rule (178 under the rule before it, below), and for 242 of the 281 whose changed line ran in an input it compared (86.1%). In 4 others the changed line ran only in inputs it set aside (a stand-in, or the time limit in both versions), and it said "unknown"; counted as run, they make the share 242 of 285 (84.9%). Some planted changes cannot change behavior at all, so these are lower bounds. Without input inference (every parameter typed "anything", no constants taken from the code) it caught 191 (60.1%). **False positives:** no counterexample on any of 289 behavior-preserving rewrites (renamed locals, reformatting, a dead branch, return through a variable, if/else as an expression; 8 unknown) or on 160 functions compared with themselves (127 no difference, 33 unknown). Against `cc2bd51`, the 18 planted changes that moved are deleted statements whose removed binding the new version still reads: the checker now leaves that name undefined, as plain Python does, where it used to give it a stand-in (see Limits), and found a tier-B counterexample for each, 17 of them "unknown" before and 1 "no difference". Tier A stayed at 178; without input inference, 17 more were caught for the same reason; no rewrite or function compared with itself changed. A second run at `901d8c8` gave the same verdict, with the same counterexample input, on all 925 cases. The run at `7c64735`, after the 22 Dec changes that let installed packages such as numpy load in the sandbox, gave the same verdict as `901d8c8` on all 925. The input changes described under Build inputs came after it. They change the generated inputs of 5 of the 80 functions: three in `glob` and `ntpath.isreserved`, whose path-named parameters are now offered the fixture folder, and `statistics._exact_ratio`, through a helper it passes its parameter to. Two more now say their input type came from usage rather than from the parameter's name, with the same inputs; for the other 73 the job the checker runs is the same, byte for byte, though for 3 of them (`statistics._isfinite`, `ipaddress.v4_int_to_packed`, `urllib.parse._decode_args`) the objects built from usage are now set aside where the new version looks for an attribute they lack. Re-run on those 8 and on `copy._deepcopy_dict`, which takes a dict (their 23 planted changes, 33 rewrites and 9 comparisons with themselves), every verdict was the same as at `7c64735`; the planted changes were not re-run without input inference, which these changes do not touch. The changes after those (each copy's own working folder, objects built from usage that note the operations only a class defines, the fixture's second copy and its lock, `TypedDict` fields, the time limits on patterns) change no job the checker builds for the 80 functions; re-run on the 8 whose inputs include an object built from usage or the fixture folder (their 21 planted changes, 29 rewrites and 8 comparisons with themselves), every verdict was again the same as at `7c64735`. Under the tier-A rule of [Grade](#grading) (all 925 cases, a counterexample shown on its more ordinary input as [More ordinary inputs](#more-ordinary-inputs) says), every case has the status it had at `7c64735` (60 ran another number of inputs, and 128 counterexamples show another call; the input changes above and the more ordinary inputs came after that run), and 48 of the 242 caught are tier A. The 130 that moved to tier B all name an argument whose kind was inferred (in 115 from how the code uses it, in 14 from its name alone, in 1 an object built from usage), 124 of them for that alone; the other 6 also say that both versions reject the input or that the old version rejected it. No rewrite or comparison of a function with itself gave a counterexample (8 and 33 unknown, as before). That run was at `2f5df1a`. The run at `b8a6252`, after the output and security changes that followed it, gave every one of the 925 cases and 160 comparisons with itself the same status, tier, caveats and reason; its file is the one committed.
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

  Under the tier-A rule of [Grade](#grading), compared with a run of the engine just before it (`68f8428`, which
  gave every verdict above but one: `set-of-objects-order`, whose verdict depends on chance, was tier B there and
  is unknown, as published, here), 8 pairs move from tier A to tier B and no other verdict changes: 132 of the
  162 differences found are tier A. Seven moved because the old version's rejection came from a function it
  calls or from Python itself (`int()`, `max()`, `bytes()`, `statistics.mean`) and the new version rejects the
  input with another exception or accepts it, among them two pairs written as behavior-preserving whose labels
  were corrected (`B1-bytes-of-int`, `max-key-sorted-reverse`); one, `eq-without-isinstance`, because its
  argument is an object built from how the code uses it. The five pairs whose old version rejects the input by a
  check of its own (a `raise` statement or `sys.exit` call in the changed function: `BIG1-raise-limit-weak`,
  `eager-to-lazy-validation`, `fn_generator_lazy_validation`, `fn_sysexit_code`, `fn_exc_hierarchy`) stay tier
  A. The 176 behavior-preserving pairs are as before: no tier A, 56 tier B.

  Run with installed packages imported for real instead of stand-ins, one verdict changes: a tier-B flag that
  came from a stand-in goes away. A second run at the same commit gave the same verdict on every pair. One
  behavior-preserving pair, whose old version lists objects' names in a set's order, which follows their
  memory addresses, was tier B (with the set-order caveat) at two engine commits, `c68e2e7` and `68f8428`, and unknown at the others.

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
- **Input generator:** Hypothesis 6.173.2, which the GitHub Action installs. It generates the inputs, so another version
  tries other ones: with 6.177.1 (22 Dec, engine `329682e`), 14 more of the 925 standard-library verdicts moved, all of
  them without input inference, and no false positive appeared. The package itself accepts any version from 6.100.
- **Tests:** 406 in [`tests/test_claimcheck.py`](../tests/test_claimcheck.py), most of them a case that was
  once wrong (some of them for the grading rules under [Grade](#grading)), 92 for the inputs described under Build inputs (paths and the fixture folder, its second copy and
  checks in flight, dict keys and `TypedDict`s, keyword-only fields, abstract and generic bases, classes named in
  annotations, pattern strings and the time they take, usage through helpers, objects built from usage and what
  only a class defines, in async functions and finalizers too), each copy's own working folder, inference kept per function, definitions nested too
  deeply and files Python cannot parse, and the more ordinary input a counterexample is shown on (any string, only
  the empty string, a dict, a list, the same input on every run, an equivalent pair, the time cap, shown only when
  its repro script reproduces it with the same grade, the substitutes and the score), and where each argument's kind comes from, in
  [`tests/test_claimcheck_inputs.py`](../tests/test_claimcheck_inputs.py), and 32 for the GitHub Action in
  [`tests/test_claimcheck_action.py`](../tests/test_claimcheck_action.py); all pass on Python 3.12 and 3.13 from a
  clean checkout.

## Checking itself

```sh
python -m tq self-check --trusted "$(cat .github/trusted-verifier)"   # about 6 minutes on 4 cores
```

A checker that is wrong can be wrong about itself, so `tq self-check` ([`tq/selfcheck.py`](../tq/selfcheck.py)) never
takes its word. CI runs it on every push, as a job of its own. It fails on any of these:

- **Known answers.** 64 small old/new pairs whose right verdict and tier are written down, and for some also
  what the report must say: the kind of difference, how many of the changed lines ran, which definitions it lists. Where the answer is a
  difference, or that there is none, plain Python shows it on a hand-written call before the checker is asked. Each
  repro script is run the way a reviewer would run it, and must exit 1.
- **Its own source.** In 20 of its own functions it must raise no alarm on rewrites that keep behavior, and must find at
  least 60% of the bugs planted in them. A bug counts as found only if plain Python, run by code that imports nothing
  from the checker, gives different results on the input it reported; a reported difference that is not there fails.
  Now: 44 of 59 found (some planted changes cannot change behavior), no alarm on 32 rewrites.
- **Sabotaged copies.** 12 copies of the checker, each broken on purpose in one way (it sees no difference, misses a new
  exception, invents differences, skips its own confirmation, and so on), are asked the known answers. Each must get
  one wrong, or the exam is not worth passing.
- **The trusted version.** The checker of the commit in `.github/trusted-verifier` takes the same exam, and the
  version under test may not miss a bug that one caught. Tried on a copy that ignored the constants in the code: 5 catches
  lost, though its total, 42 of 59, still passed. The commit is moved forward by hand, in a commit of its own.

**What it does not show.** It is evidence, not a proof; no checker can prove itself right.

- **Small faults can pass.** `--random 60 --skip 180` breaks the code that turns outcomes into verdicts at 60 random
  places that nobody had looked at when the questions were written: the known answers notice 46 (77%).
- **Going through the misses helps less each time.** Twice, every miss among 60 breakages was gone through, questions were
  added, and old and new questions were tried on 60 others:

  | Misses gone through | Wrong verdict | Wrong report | Next to nothing | Unseen 60: before | after |
  |---|---|---|---|---|---|
  | 21 | 13 | 5 | 3 | 37 | 44 |
  | 16 | 7 | 6 | 3 | 44 | 46 |

  Every miss with a wrong verdict or a wrong report is noticed now. Left out on purpose: limits and lists off by one (11
  affected definitions checked and not 10, a caveat that names one more helper or attribute, a similarity of exactly 0.7).
  The 14 misses among the last 60 have not been gone through.
- **It does not cover everything.** The 20 functions were chosen because the checker can run them: most of the sandbox, the
  search and the GitHub action are not among them. Switching off both fixed sweeps of inputs goes unnoticed, since on
  this exam the other inputs find the same bugs. The test suite is the other guard.
- **The checker and its judge share one Python interpreter**, and a fault in it would show in neither. The Lean proofs
  are a separate track, checked by Lean's kernel.

## Limits

- **Python functions and methods it can call.** Async generators (an `async def` with `yield`, such as an
  `@asynccontextmanager` function), async properties, async constructors, functions that changed between a
  plain and an async function, changed signatures and constructors it cannot build are reported as unknown.
  An async function runs as `asyncio.run(main())` runs a `main` that builds its arguments and awaits it; one
  that needs a loop the program already runs (a task started before the call, a server that keeps serving)
  is called without it, and the tasks it leaves pending are cancelled when the call ends, as `asyncio.run`
  cancels them (a difference that rests on that carries a caveat). What code writes while the garbage
  collector runs is compared for the whole run (a plain function's call is a run of its own), in any order,
  not where in the run it was written, and only where nothing else differs; what the objects the checker
  holds after a run (the call's result, the frames an exception holds) print when they are freed is not
  compared, nor what garbage made before the run prints. Each run
  takes two full collections (not counted in a call's time), which go through what was made since the checker
  froze its own objects (see above): about 1 to 2 ms each. With the budget the study gives each function (300
  inputs, 10 seconds a phase), the async checks tried that found no difference compared 400 to 430 inputs
  each, in 2 to 8 seconds, two to three times as long as when the collector was held still during a call; code
  that unfreezes the checker's objects, or freezes its own (unfrozen with the checker's when its run ends),
  makes the rest of its check slower. A plain call takes one full collection before it and, at its end, a
  collection of the young generations only (a full one if a collection of an older generation ran during
  the call, which is when what the call made can have reached the oldest one): on the hunt's 142 pairs of
  values, which ran the same inputs and gave the same verdicts, the checks took about a fifth more processor
  time than when nothing was collected around a plain call (149 seconds instead of 123; 169 with a full
  collection at the end too). A constructor that runs an event loop of its own (`asyncio.run`,
  `run_until_complete`) cannot run inside the loop an async method's call runs in; such a method is unknown,
  with a reason that says so. The loop policy, and a loop the code makes its policy's current loop, are shared
  by both versions in one process, like other interpreter settings. Inputs are generated, so a difference that
  needs a rare input can be missed; "no difference on N inputs" is evidence, not a proof. A definition nested too deeply for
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
  are moved to, and which it removes when it ends; the call it prints names the paths it used. It finds
  both places with the variables it removes for the code under test (`TMPDIR`, `XDG_CACHE_HOME`) put back
  while it does, so the copy goes where that user keeps temporary files (or `/tmp` or `/var/tmp` when
  that folder's path holds a character a copy's path may not). The copy has the modes the checker's
  folder had: read-only when the check ran as root. The
  checker's second copy of the folder (see Confirm and report) cannot be in that temporary folder, which
  the sandbox may not see, so a difference that hangs on the temporary folder's own name (a path that
  starts with `/tmp`) keeps its tier while a script run elsewhere shows none. State built up by calls is
  explored one earlier call deep, with earlier inputs taken from the search itself. A difference that
  needs a longer sequence of calls, or a call to another function first, can be missed. So can the
  content of a `queue.SimpleQueue`, which cannot be read without consuming it.
- **The input shown is the most ordinary one found, not the most ordinary there is.** The substitutes are a fixed
  list (see [More ordinary inputs](#more-ordinary-inputs)): a difference that needs a particular value (a word with
  `ß`, a negative number, a key the checker does not know the code reads) is shown on the smallest input, and the
  score is a fixed rule, not a judgment of what is typical for the function. The 3 seconds can cut the list short
  on a slow machine or for slow code, which may then show another input than a faster machine shows; a
  counterexample whose more ordinary input is shown costs two more runs of a repro script.
- **Code that depends on time, randomness or memory addresses** is set aside by the control run, not
  compared. An order that comes from memory addresses but repeats in every copy (a set of objects hashed by
  identity, such as the sets of tasks `asyncio.wait` returns, iterated in the same order in each fresh copy)
  is reported, with the caveat about iteration order when the old version builds such a set itself, gets one
  from `asyncio.wait`, `asyncio.all_tasks` or `concurrent.futures.wait` (under any name it imported them as;
  a function of the code's own named `wait` does not count), or the order changed in the depth check's
  copies (tier B).
- **Packages that are not installed,** or that cannot be imported inside the sandbox, are stand-ins; a function
  that needs one to run is unknown. Where the private folders are not in force (without root, or on a host
  without Landlock or a memory cgroup the checker can make; see [Safety](#safety)), these include the packages
  that need a writable folder when they are imported, matplotlib and polars among them. The GitHub Action
  installs what the base branch declares, and what the changed files
  (the pull request's modified Python files other than tests) import there without declaring it when its
  project is one of the 8,000 most downloaded on PyPI
  ([list](../tq/claimcheck/data/top_pypi_projects.txt), mapped from module names such as `yaml` and
  `sklearn` to `pyyaml` and `scikit-learn`), so a package that only the pull request adds is a stand-in,
  unless it is already installed in the Python that runs the checker (Claim Check's own dependencies, for
  example). Nothing is guessed for an import the code guards, as the code runs without it by design: one
  in a `try:` whose handler catches `ImportError`, in such a handler, under `suppress(ImportError)`, or
  under an `if` that probes for a module or tests a name assigned from such a probe, and any module whose
  name a probe call anywhere in the repository's Python code gives as a string (`find_spec`,
  `import_module`, `find_loader`, `get_loader`, `importlib.metadata`'s `version`, `distribution` and
  `metadata`, `__import__`, or a function whose name says "available"). Nor for a name that any folder or
  module file of the repository has (its own code, wherever it sits), for a name whose project on PyPI is
  another library (`acme`, `gnupg`, the bare `snowflake` and `databricks` namespaces), or for a project the
  repository declares. What counts as declared, in every folder outside environment folders (`.git`,
  virtual environments, `node_modules` and the like): requirements and constraints files (by name, and any
  file one of the files here names), `pyproject.toml` (the project's dependencies and extras, dependency
  groups, the build system's requirements, the tables of Poetry, PDM, uv, Flit and Hatch), `setup.py` and
  `setup.cfg` (install_requires, extras_require, tests_require, setup_requires; a `setup.py` that calls no
  build helper's `setup()` and passes no packaging keyword to any `setup()` is no packaging script and is
  ignored), `Pipfile`, `Pipfile.lock`, `poetry.lock`, `pdm.lock`, `uv.lock`, `tox.ini` and conda
  environment files; and in every other text file up to 1 MB (not one with a binary ending or a NUL byte
  near its start; at most 5,000 files, within 30 seconds), every requirement-shaped token with a version
  (`name==1`, `name>=1`, `name~=1`, `name<2`, `name!=1`, `name===1`, also inside quotes and after
  `pip install`), `name @ url`, a link's `#egg=name`, a wheel's file name, a TOML entry or YAML list item that
  gives a project a version, a `name=1.0` line of a `.txt` file (conda's spec files), and a `conda install`
  argument with one. The study's runner, whose declared install leaves out what has no wheel, also counts what a declared
  project that did not install needs, read from PyPI's metadata two levels deep, and guesses nothing when
  that metadata cannot be had. A package installed on such a guess is the latest release with a wheel, which
  may not be the version, or for an unusual module name even the project, the code was written for; the
  report names each one, and a counterexample whose runs imported one (or a package it brought with it) is
  graded at most tier B, with a caveat that names it, while a "no difference" answer whose run imported one
  gets a note (see How it works, step 7). Installed packages are shared by the two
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
- **A module that fails as it loads is compared with the old version's own copy only where the old program
  surely runs it** (see How it works, step 6). The copy is found by its text, in modules the old version's
  program reaches through plain imports at the top level of each module from the function's module on. A
  statement whose text changed though it means the same, or a module the old version imports only under an
  `if`, in a `try`, in a function or through `importlib`, has no copy, so a failure there stays a
  counterexample even where the old program would fail the same way. The copy runs with what it needs from
  the old version's code, not with every statement the old program runs before it, so a failure that
  depends on one of those (a module-level call that sets up what the failing statement reads) can come out
  the same in the copy where the old program would not fail: the function is then unknown, not a
  counterexample.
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
- **What the sandbox does not hold against** (see [Safety](#safety)). The audit hook is no boundary. Besides the
  import exception a call can reach on purpose, some calls raise no audit event at all. `os.mknod` and
  `os.mkfifo` make empty files and named pipes: in the private folders where those are in force, and elsewhere in
  the host's world-writable folders (`/tmp`, `/var/tmp`, `/dev/shm`), as `nobody` with root and as the checker's
  own user without. `os.setpriority`, `os.sched_setaffinity` and `signal.pidfd_send_signal` reach other processes
  of the same user where there is no PID namespace: they change their priority or processors, and below Landlock
  ABI 6 signal them (other runs; without root, the checker's own processes too). `_posixsubprocess.fork_exec`
  starts a program the hook never sees: the operating-system layers hold it as they hold the run, but without
  root it runs as the checker's own user, with the network, and can delete or change any file that user may (the
  file-size limit of zero keeps it from giving a file content); and where there is neither a PID namespace nor a
  memory cgroup (always, without root), a process it starts in a session of its own can outlive the run (the
  checker stops waiting for its output 5 seconds after the time limit). On Python 3.13 the `_interpreters` module
  makes a subinterpreter without an audit event, and the code it runs is free of the hook in the same way (the
  hook refuses every other way to make one, and every way on 3.12, where Python 3.12.3 crashes instead, which
  ends the run). Without the private folders, nothing hides the host's Unix sockets: a program or a
  subinterpreter started this way can connect to any that its user may write to. With every layer in force, a
  Unix socket of the host outside the folders the sandbox hides (`/run`, `/var/run`) and the private ones is
  still reachable by path if `nobody` may write to it; a run can read the checker's command line (the first
  process of its PID namespace is a copy of the checker); the seccomp filter exists for x86_64 and aarch64 only;
  and the kernel itself is the boundary, as for any sandbox of its kind.
- **Runs at the same time share the user's kernel limits** that no namespace or cgroup divides: inotify
  instances and watches (128 instances per user by default), the pipe-buffer allowance (past
  `fs.pipe-user-pages-soft`, a new pipe holds 8 KiB instead of 64 KiB), POSIX message-queue bytes and pending signals; and,
  on a host where the checker cannot make a cgroup, the 64 tasks (`RLIMIT_NPROC`). A run can use one of
  these up while another runs. Where that makes a version fail (`EMFILE` from `inotify_init`, a thread it
  could not start), the input is set aside, not compared (see [Safety](#safety)); where it only changes
  timing (a smaller pipe buffer), nothing tells. One cheap measure is in place: a run gets no pty of the
  host's.
- **Code that keeps many threads alive at once.** Each thread reserves its 32 MiB stack, and its share of
  the C library's memory arenas, in the run's 2 GiB of address space, so a run starts about twenty threads
  at a time before one fails to start: a version that keeps more alive is set aside on those inputs, and a
  function whose every input needs more is unknown ("no input ran to completion in both versions").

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
(an input the old version accepted, every argument of a kind the code declares, nothing else qualifying the
difference: see [Grade](#grading)); `fail-on: B` also fails on those with a caveat; `fail-on: none` only reports. On
real agent pull requests that grade is not yet precise: in the second pilot, blind review confirmed 3 of 15 tier-A
counterexamples as contradicted claims and found the others to be changes the pull request states or inputs that do
not fit the function's purpose ([study](../research/studies/claim_check/README.md#second-pilot)), so read one as a
difference to look at, and a team trying the action may start with `fail-on: none`. Before the check it
installs the dependencies the base branch declares at its tip (`install: auto`: `requirements.txt` or
`requirements/base.txt`, `main.txt` or `prod.txt`, else the dependencies in `pyproject.toml`, else
`pip install .` for a project that declares them through `setup.py`, `setup.cfg` or a build backend), so
that code using them runs for real. The install runs only where the check gets root (the runner is root, or
`sandbox: auto` and passwordless sudo): on a runner that is not root, with `sandbox: user` or without sudo,
nothing is installed, not even an `install` command, because packages are stand-ins there and the report
says so. Then, from wheels only and into a folder that
only the sandbox imports from, it installs packages that the changed files import there but that nothing
declares or has installed, when their project is one of the 8,000 most downloaded on PyPI (see
Limits; nothing is guessed when the declared install failed); the report names them, and
`$RUNNER_TEMP/claim-check/guessed.json` lists each with the modules it provides. The check reads that file
(`--guessed`), so a counterexample whose runs imported one of them is tier B at most, with a caveat that
names it. `install: none` skips both, and any other
value is a command to run instead of both, in a copy of those files. A pip install of `install: auto` that
names torch, torchvision or torchaudio gets PyTorch's index of builds for the CPU alone,
`https://download.pytorch.org/whl/cpu`, as an extra index (`torch-index: cpu`, the default; `torch-index:
pypi` turns it off). torch from PyPI is the build for GPUs, with CUDA libraries that code under test
never uses (29 wheels, 3.1 GB for torch 2.16.0) and that can fill a runner's disk; from that index torch is
one wheel of 223 MB. The build for GPUs does not load in the checker's sandbox at all: its libraries do not
fit in the 2 GiB of address space a run gets, while the CPU build does. A pin such as `torch==2.16.0` gets
`2.16.0+cpu`, the same version built for the CPU. pip takes each package's newest version from any index it
reads, so a package that PyTorch's index also serves (30 general ones, such as jinja2, numpy, pillow,
requests and setuptools) can come from PyTorch's server in such an install. No other install gets the extra
index: not the checker's own, not one that does not name torch (a project that gets torch only through
another package gets the build from PyPI), and not one where the workflow configured an index of its own
(`PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL`, an index option in a requirement file, or pip's configuration).
Before such an install the action checks that the index answers, and installs without it when it does not, rather
than wait for pip to retry every package there; a custom `install` command gets no extra index. It refuses to run under
`pull_request_target`, which would put a write token and secrets within the code's reach. The check runs
through sudo where the runner allows it, as GitHub-hosted runners do, so that the code under test runs in
the sandbox's operating-system layers (as `nobody`, without network; see [Safety](#safety)); the token goes
only to the step that comments, which runs none of the pull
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
real where all of the sandbox's operating-system layers that hold against compiled code are in force (the
unprivileged user, `no_new_privs`, the private network, the private folders with their memory cgroup, and
Landlock; as root on Linux, as in the Action), and are stand-ins otherwise. `--packages installed` imports them anyway, with a warning;
`--packages stand-ins` replaces every package outside the standard library with a stand-in. With
`--no-sandbox` (trusted code only) they are imported for real, and the comment says the code ran
without the sandbox. `--package-path DIR` (repeatable) adds a folder that `pip install --target` filled, which
the sandboxed run imports from after the checker's own Python. `--guessed FILE` names the projects in those
folders that were installed on a guess, as the Action's `guessed.json` does (`{"projects": {"polars":
["polars"]}}`): a counterexample whose runs imported one is graded at most tier B, with a caveat that names
it, and a "no difference" answer whose run imported one gets a note. A file it cannot read, or that holds
no such list, is an argument it cannot read (exit status 2); a project that no `--package-path` folder holds
gets a warning.
`--require-claim` checks only pull requests whose title or description claims unchanged behavior
([`tq/claimcheck/claims.py`](../tq/claimcheck/claims.py)). Exit status 1 means a tier-A counterexample was
reproduced; `--fail-on B` counts those with a caveat too. Exit status 2 means the check could not run: an
argument it cannot read (a `--repo`, `--base`, `--head` or `--pr` URL, a `--guessed` file, or a
`--claim-body-file` given with `--require-claim`), a pull request it could not fetch, or an internal error. Otherwise it exits 0, also when
nothing could be checked (every function unknown or not checked), when only tier-B differences were found
without `--fail-on B`, and, with `--require-claim`, when no claim of unchanged behavior is found. In the comment, tier-B differences are listed
apart and folded, so that a dict-order or `-0.0` difference, or an input both versions reject, does not read as the
headline; the report and the comment end with the rule tier A follows. In `--json` output each function's result
keeps time as bookkeeping that changes no limit and no verdict: `seconds` for its whole check, `job_seconds` for
the sandboxed search process from its start to its result, and `load_seconds` for the part of it spent loading
both versions' modules (each null when no job ran or the process wrote no result).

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
F1 0.63, and 3.5% among refactors. No code was executed. Our study ran the behavior claims' code, in two pilots of 60 AIDev pull requests, and
stopped at the second on reach ([study](../research/studies/claim_check/README.md#second-pilot)).
