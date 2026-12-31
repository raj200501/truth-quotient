# Claim Check on agent pull requests: analysis plan (draft)

*Draft begun 13 Dec 2026; revision 25 of 30 Dec 2026. The first pilot fired KC1 (revision 22), and the study
stopped. Revision 24 measured KC1 again on a second pilot of 60 pull requests no run had seen, with the engine changed
in between; the rule, the engine and the draw were each committed before the next step used them. The second pilot
fired KC1 again (revision 25), and the study stops there. As drafted: if KC1 passes, this plan becomes `PREREG.md`,
unchanged except where the pilot forces a change (each change listed), in a commit made before any main-sample pull
request is run. Every revision up to 21 was written before any pull request from the pilot or main sample was run;
revisions 23 to 25 were written after the study stopped, 24 before the second pilot's draw and 25 after its run.*

*Revision 2: frame rules version 2, evidence tiers, kill criteria. Revision 3, after the engine was
run once on the 8 dev pull requests (engine debugging only, in no reported number; what it showed
is in [`dev_notes.md`](dev_notes.md)):*
- *The counterexample definition now states the rule the engine applies: the old version handled the
  input (it returned, or rejected the input with an error it raises on purpose). Revision 2 said
  "returns normally", which was narrower than the engine.*
- *Printed output that differs before the same accidental crash in both versions no longer counts.*
- *Dependencies: each repository's declared dependencies are installed before its pull request is
  checked, and the checker imports installed packages for real (Procedure). Revision 2 replaced
  every package with a stand-in.*
- *The list of differences that do not count as tier A follows the engine's grading (Outcomes).*

*Revision 4, after a review of the engine against this plan (no pull request run):*
- *An exit through `sys.exit` is a deliberate rejection everywhere (the engine had counted it only for
  printed output and exit status); an accidental crash, the recursion limit included, is never a
  promise, even when the other version raises the same error at another moment. Engine and plan now
  agree on both.*
- *Outcomes now name every class of difference the engine does not count, every class it counts only
  at tier B, and every caveat; revision 3's list left some out.*
- *The per-function budget includes the fixed edge-case inputs the engine tries before the generated
  ones, and states that the generated inputs no longer depend on constants Hypothesis collects from
  other loaded modules (Procedure).*

*Revision 5, after a second review of the engine against this plan (no pull request run):*
- *Engine and plan agree on these rules, which the engine now applies: a `raise` statement marks a
  deliberate rejection also when the error comes while a returned iterator is read, and for a
  `RecursionError` raised on purpose; an exit is compared by the status the process exits with (the
  same status with another `SystemExit.code` is tier B); an exception that loses any of its base
  classes counts (one the code itself defines only at tier B); a new version that runs past the time
  limit where the old version answered quickly counts at tier B; a module statement the sandbox
  refuses is not a load failure of the code.*
- *Revision 4 said Outcomes named every class of difference the engine does not count. They did not:
  Outcomes now also list the inputs that are set aside (time limits, memory, the sandbox's refusals,
  stand-ins, nondeterminism), state the rounding rule as the engine applies it, and say when a
  difference `==` does not see counts at tier A after all.*
- *Procedure lists every search phase with its cap and which functions skip the fixed sweeps, states
  that the versions share one sandboxed process, and gives the per-pull-request time budget and the
  selection rules [`run_aidev.py`](run_aidev.py) applies; the definition of a checkable function adds
  the two conditions the engine checks.*

*Revision 6, after the standard-library and hunt runs on revision 5's engine (no pull request run):*
- *A new version that runs past the time limit no longer ends the search. The input is kept aside, the
  later phases still look for another difference, and the hang is reported (tier B) only if none is
  found. Before, the first such input ended the search, and a plain difference on another input was
  never looked for.*
- *Every call under test runs at the checker's recursion limit (4000). While Hypothesis generates
  inputs it lowers the limit to its own entry depth plus 2000, so a difference in recursion depth found
  in phases 3, 6 and 7 did not repeat on fresh copies.*
- *The seed of the generated inputs is now a constant in the checker. Before, Hypothesis derived it
  from the source text of the checker's own search function, so a change to that function's code
  changed the inputs tried after the first. The constant is the value it derived, so the inputs tried
  are unchanged.*

*Revision 7, after a review of revision 6's engine (no pull request run):*
- *Up to three inputs the new version hangs on are kept aside and confirmed in turn, one whose run
  looked at a stand-in last; after four such inputs the search stops looking for another difference.
  Revision 6 kept only the first, dropped one whose run looked at a stand-in (the verdict became "no
  difference"), and went on through every input of the boundary sweep at the full time limit each, so
  a version that hangs on every input could run the job out of time.*
- *After any call that runs past the time limit, the search goes on in fresh copies of both versions:
  the interrupted call may have left its copy half-changed, in a state no caller can reach. Revision 6
  could report a difference that state caused. An earlier call that does not finish is no evidence.*
- *Every call under test has the same recursion headroom below it, wherever the checker calls it from.
  Revision 6 gave every call the same limit, but the limit counts the whole stack and generated inputs
  run about 20 frames deeper, so a difference in recursion depth still did not repeat. The checker's
  processes raise their stack limit to 64 MB once started (threads keep their usual size), so deep
  recursion through C code (list.sort calling a Python `__lt__`) raises RecursionError instead of
  crashing the process; the repro script does the same where the machine allows it.*
- *Phases 1 and 2 stop after 10 inputs that run past the time limit (as many as fit in the budget's
  10 seconds).*

*Revision 8, after a review of revision 7's engine (no pull request run):*
- *The time limit cannot be caught. The interruption repeats every 0.05 s until the call ends, every
  `except` clause of the code under test passes it on, and a call that kept running after its time was
  up has no result. Revision 7 interrupted once, so code with a catch-all (a retry loop, `except
  BaseException`, `contextlib.suppress`) could swallow it, keep the job busy, or return a result after its
  time. Limits nest: a module loaded during a call has its own limit and pauses the call's, where revision 7
  switched the call's limit off when the load ended. The interruption is never raised where the
  interpreter would skip the running frame's `finally` clauses and context-manager exits, as CPython 3.13
  does at the back edge of a `while` loop.*
- *A hang counts only against an old version that finished on the same history. A repeated call or a
  stable check whose earlier call did not finish is set aside. The search stops looking for another
  difference after four different inputs hang (revision 7 counted one input as often as it ran), and an
  input already known to hang is not run again. A difference kept for later is confirmed after the
  earlier calls it was found after, and a hang that the old version's cold start hides is confirmed after
  an earlier call. An unconfirmed hang's reason says what the fresh copies did.*
- *Every call, in a thread or a consequence probe too, starts at the same stack depth (160 frames) with the
  same headroom below it (3,992 frames), so code that sets its own recursion limit reaches the same depth
  from every caller. Revision 7 measured the headroom from wherever the checker made the call, which
  differed between threads, probes and plain calls.*
- *Line monitoring (which changed lines ran) is on in every copy of both versions, the control's and the
  repro script's included: a monitoring callback changes how deep recursion goes, so a copy without it
  could disagree on a difference in depth. The repro script runs at the same C recursion depth as the
  search (its code comes in on standard input), a returned generator is closed within the call's limit,
  and a repro run confirms a counterexample only with the same class and tier.*

*Revision 9, after a review of revision 8's engine (no pull request run):*
- *The checker's instrumentation takes no frame from the code under test. Revision 8's line monitor
  called a Python function the first time a line ran, and every `except` clause started with a call, so
  at the deepest point of a recursion the checker's own frame could change a result: a dead call
  removed, or a catch moved from the deepest frame to the top, came back as a tier-A counterexample. The
  monitor is now a C function, the check at the start of an `except` clause calls nothing until a limit
  has passed, and an `except` clause names its type through a call only in copies that have stand-ins.
  A counterexample is run once more with 40 frames less headroom; if a result changes, it carries a
  caveat (tier B) that it depends on how deep the stack lets the code go, which a local `import` can
  still change.*
- *A thread the code starts has the call's headroom, within a frame or two, on a 32 MB stack. A recursion
  limit the code sets, when its module loads or during a call, is the headroom of its copy's later calls,
  and a module-level `sys.setrecursionlimit` is part of the slice; a change to it is listed as not checked
  for the file's other definitions.*
- *The time limit holds against more code: a `finally` block that leaves by `return`, `break` or
  `continue`, and an `__exit__` method that returns, pass it on as `except` clauses do, and a block that
  ends after its deadline raises even if its interruption was caught. The code under test cannot set the
  alarm signal's handler, block or raise it, or set the real-time timer: such an input is set aside like a
  sandbox refusal, and an unknown names the first refusal.*
- *Reading what a call left behind has its own time limit, apart from the call's: a property getter that
  takes longer than the call limit is left out for both versions, one that raises `RecursionError` reads
  as unreadable, and module data of more than 10,000 items is compared by type and size. A hang that the
  confirmation runs (10 seconds a call) see finish with another difference is reported as that
  difference, with a note. The repro script exits without waiting for threads the code left running.*

*Revision 10, after a review of revision 9's engine (no pull request run):*
- *The two versions try `except` clauses alike. Revision 9 named a clause's type through a call only in a
  copy that had made a stand-in, so an optional import moved into a function left one version a frame
  short at the deepest point of a recursion: a tier-A counterexample. Once any copy makes a stand-in,
  every copy does so. The depth check (40 frames less headroom) now compares what the calls printed and
  left behind and how they exited, not only their results, and it also runs for a hang that the
  confirmation runs saw finish with another difference.*
- *The line monitor tells each copy's code apart. Code objects that differ only in their file name are
  equal, so the lines of a function the change left alone counted for whichever copy ran it first, and a
  change to a constant or a decorator was reported as not exercised.*
- *A recursion limit the code sets holds at once, also for the rest of its module's loading, and one
  below the depth the code has reached is refused, as Python refuses it, instead of being kept.*
- *A getter that ran out of time on one input is tried again on the next. An object's stored attributes
  are read before its getters run, and in name order, not the order they were set in (which decided
  which of two attributes holding one object showed it, and which a reference). Where a getter ran out
  of time in one version only, no difference is reported from that input or after it as an earlier call.
  Reading what a call left behind that takes longer than the call limit leaves that state out of the
  comparison, not the call: a version that raised and one that returned still differ. Module data of
  more than 10,000 items is compared by type and by how many items it holds in all, nested ones included
  (counted up to 200,000), whatever order its parts were added in.*
- *An `__exit__` written as a lambda passes the time limit on, and a check the operating system stopped
  for processor time says that it ran out of time.*

*Revision 11, after a review of revision 10's engine (no pull request run):*
- *An `except` clause tries its types without a call unless it names a stand-in: the test is made of C
  functions and runs in the function's own frame (Python 3.12 inlines the list comprehension it is
  written as). Revision 10 made every copy name its types through a call once any copy had made a
  stand-in; a bare `except:` then cost nothing where a narrowed one cost frames (a tier-A counterexample
  on a lint cleanup), and code that ran before the first stand-in measured its depth differently from
  code that ran after (identical versions came out unknown).*
- *The depth check compares the outcomes by the comparison the two versions get, so module data a call
  left alone (a module's own name, a load time) and an error's message no longer count as a change with
  less headroom.*
- *Where a shared object's full form sits no longer depends on the order the reading met it: it goes
  where a walk of the finished forms, in name order, meets it first. An attribute turned into a property
  no longer makes an object look shared the other way round.*
- *The size of large module data is counted as the forms read it: a tuple each time it is met (a tuple
  shared rather than built again counts the same), an object by the names it shows (an attribute turned
  into a property, or a class-level default moved into `__init__`, counts the same). Past 200,000 items
  the size keeps the number at the top level, so a call that removes an entry still shows; a table of
  rows of plain values is counted in C.*
- *A getter that ran out of time leaves out only what it could not read: revision 10 left all a call left
  behind out of the comparison whenever a getter ran out of time anywhere, including on a module-level
  object read before every call. A module-level object's slow getter is not run again. A getter that ran
  out of time in one version only, while what the call left behind was read, now sets the input aside
  too, as one that did while the result was read already did.*

*Revision 12, after a review of revision 11's engine (no pull request run):*
- *An `except` clause's test calls nothing: it compares classes by identity (`x.__class__ is ...`, for
  each item of a tuple in a nested list comprehension). Revision 11's test called C functions
  (`isinstance`, `any`, `map`), which take C recursion that Python's own matching does not; in a
  recursion stopped by the C recursion limit (through `map()`, with the recursion limit raised), the
  deepest clause raised, and a lint fix (`except (Exception,):` to `except Exception:`, or a bare
  `except:` to `except Exception:`) came out a tier-A counterexample. A clause holding an assignment
  expression is left as written (Python allows none in a comprehension's iterable; the function could
  not be defined).*
- *Large module data counts an object's public names (an attribute turned into a property that reads a
  private attribute counted one name more, a tier-A "module state" change) and counts an enum member, an
  exception or an unread iterator as one value, as the forms show them (a 100-member enum's member counted
  as all its class's members, so the module variable holding it became the same large value whichever
  member it held).*
- *Every tracked object's full form is an object of its own: an unread iterator's form is a constant,
  and placing shared objects turned every other unread iterator into a reference to a tracked one (a
  false "the same object" tier-B counterexample).*
- *Where a getter ran out of time in one version only while what a call left behind was read (before the
  call or after it), a difference in the result still counts, as in revision 10; revision 11 set every
  such input aside, so a module-level object's property made fast in one version hid a real change. A
  module-level object's slow getter is tried again, with 0.05 s, at later calls instead of never being
  run again, so one that is slow only until a cache fills is read again.*

*Revision 13, after re-running the earlier reviewers' cases on revision 12's engine (no pull request run):*
- *A module-level object's slow getter is tried again at the 1st, 3rd, 7th, 15th... call after it ran out
  of time, not at every call: one that never finishes cost 0.05 s per call in every version, and a search
  ran a third as many inputs in its time. Each copy counts its own calls, so both versions try it at the
  same calls.*
- *The time limit's interruption, when it comes where Python cannot raise it (a `__del__` method, a
  garbage-collector callback such as the search library's own), is dropped without a word and comes again
  0.05 s later. Python printed "Exception ignored in ..." to the standard error, which the call's printed
  output took in on some runs only: a reviewer's case came out tier B, with a depth caveat, on one run in
  three.*

*Revision 14, after an adversarial review of revision 13's engine (no pull request run):*
- *A module-level object's slow getter is tried again at each of the next four calls, then at gaps that
  double, not at doubling gaps from the start: a getter slow just as a table it keeps reaches a power-of-two
  size was tried only at those moments, so it was left out for the whole search, and a reviewer's tier-A
  difference became "no difference". Between tries it is left out on that object only; it was left out on
  every object of its class for the rest of the call, the call's own result among them.*
- *Each copy has its own `sys.unraisablehook`, starting as Python's default, and the checker's own hook,
  which drops the time limit's interruption, stands in for that default instead of being put in place
  around each limit. A module's hook that chained onto the checker's recursed (a false tier-B
  counterexample on an extract-function refactor); one installed only in place of the default stayed out
  (tier B where tier A was right); one that passes reports on to the hook it found lost them (a missed
  difference); and the repro script, which loads the module outside any limit, saw the hook change between
  two module statements (a difference found in the search was "unknown"). The search library's own
  garbage-collector callback, which the limit's interruption could reach, is not installed.*
- *Printed text leaves out the copies' file tags (`<old>/`, `<n0>/`) as it leaves out memory addresses: a
  traceback printed on standard error differed between copies of one version (an input set aside as
  nondeterministic) and between the confirmation copies (a depth caveat).*
- *A candidate difference that did not repeat on fresh copies no longer ends the search with a checker
  error (it rebound the search's list of notes).*

*Revision 15, after re-running every earlier reviewer's case on revision 14's engine (no pull request run):*
- *Generated inputs with two or more required parameters of the same type are drawn independently half
  the time. Four in five were pairs derived from one value (equal, one apart, negated), so floor division
  turned into truncation (`a // b` to `int(a / b)`), which differs only where the signs differ and one
  value is not a multiple of the other, was found only on a 64-bit edge case, at tier B, where
  `ratio(-1, 2)` shows it at tier A.*
- *Ordinary generated inputs are aimed at running the changed lines only while some line that can run has
  not run. Once every one has, the score is the same on almost every input, and Hypothesis's targeting
  phase spent up to half the examples walking that plateau. Edge inputs keep the aim: there the walk's
  growing steps reach numbers far from where they were drawn (a perfect square past 2\*\*53, where a float
  square root is off by one), which that phase is for.*

*Revision 16, after an adversarial review of revision 15's engine (no pull request run):*
- *A module-level statement that installs `sys.unraisablehook` (also inside an `if`, or through `setattr`)
  is part of the slice whenever its module is loaded, like a module-level `sys.setrecursionlimit`. It was
  part of it only if the function used `sys`: a cleanup that replaced `sys.stdout.write` with `print`, the
  function's only use of `sys`, left the hook in the old version's slice only, and the new version's
  report went to standard error (a false tier-A counterexample).*
- *Once a time limit has passed, a filter stands in front of the code's own hook and drops the limit's
  interruption until no limit is pending. The interruption could come in a `__del__` method that a getter
  ran, and Python handed it to the module's hook, which printed a warning no real run prints (a false
  tier-A counterexample).*
- *Printed text leaves out a copy's tag only before the path of a file a copy loaded. Every tag-shaped
  prefix was left out, so paths such as `<old>/job-0` and `<new>/job-0`, swapped by the new version, looked
  the same in values and printed text (a missed difference).*
- *A module-level object's getter that runs out of time, or that is not due to be tried, is left out on
  its class's other module-level objects for the rest of the call's readings of the module's data, never
  on what the call returned or was given. When it ran out of time it was left out on every object of its
  class for the rest of the call, the result among them, but between tries on that object only (revision
  14): the long-lived copies saw a difference in the result's getter that fresh copies, which run it out
  of time at their first calls, did not, so the difference never confirmed and the boundary sweep stopped
  there (a reviewer's case ended "unknown", another at tier B on 2\*\*63, where an ordinary input shows a
  difference at tier A). Left out on its own object only, a module holding many slow objects of one class
  cost a full time limit for each of them, and a search ran out of time.*
- *A fixed list of inputs (call-site inputs, the boundary sweep, the repeated calls, the fixed edge cases)
  whose difference fresh copies do not repeat goes on from its next input, up to twice more while the
  search is within its time budget. It stopped at its first difference, so an input later in the list
  that differs on its own was never tried.*
- *Not changed: a getter that ran out of time in one version only still sets its input aside when a
  difference remains, so a reviewer's case that made a getter slower in one version gets "no difference".
  Counting such an input would let a slow getter's interruption pass as a difference.*

*Revision 17, after an adversarial review of revision 16's engine (no pull request run):*
- *A copy names its files with a tag of the checker's own (`<cc:old>/m.py`), and printed text leaves out
  every such tag, before a path or alone. Revision 16 left one out only before the exact path of a file a
  copy loaded, so a path the code built from its own file name (the directory of `inspect.getfile(...)`
  joined with `rates.csv`) kept it: each copy printed another path, the old version's own runs disagreed,
  and every input was set aside as nondeterministic (two reviewer's cases ended "unknown"; a third, where
  only the new version used that idiom, gave a false tier-B counterexample). The program's own text that
  looks like a tag (`<old>/job-0`) is kept, as in revision 16.*
- *What a module's statements touch or are refused while it loads does not count against a call. A fresh
  copy loads its modules inside its first call, so a module that initialises an error tracker the checker
  does not have, or opens a log file the sandbox refuses, made that call "unavailable" or set it aside,
  where a long-lived copy, loaded before its calls, was not affected: a reviewer's case ended "unknown",
  another was reported as a difference after an earlier call when one call shows it. Revision 16 made this
  common by putting the hook statement, and what it reads, into every slice.*
- *A difference found in a copy where the checker cut a getter short is reported at tier B, with a caveat
  that names the getter. The getter stops where no caller would leave it: in a reviewer's case it kept a
  lock it releases after its wait, and the result's own getter, read next, returned None in the old
  version only (a false tier-A counterexample). Revision 16 had stopped leaving that getter out on the
  result, so that a slow module-level object would not hide a difference there; such a difference now
  comes at tier B.*
- *The boundary sweep, like the fixed edge cases, stops after the budget's seconds of its own running. A
  sweep that went on after a difference fresh copies did not repeat ran the rest of its 160 inputs on code
  that took 0.4 s per call, and the sandbox process ran out of time. The call-site inputs (at most 20, each
  one the code itself passes) have no such bound: with one, an earlier reviewer's case lost its only
  differing input, the sixth call site, behind five whose getters each ran out of time.*
- *Printed text leaves out the line number after one of the code's files (`m.py:?`), as in a warning, a
  traceback or the repr of a frame. An edit above a line moves it: four of the standard library's
  behavior-preserving rewrites (in `glob.py`, whose calls warn that a bool is used as a file
  descriptor) came out as tier-B differences in what they printed, `glob.py:197` against `glob.py:195`,
  in the first validation run of this revision, and so did two of the refactor trial's agent refactors of
  `glob._glob0`, whose verdicts had been "no difference". The published engine compared those numbers too, but set
  those inputs aside as nondeterministic (the old version's control run disagreed with it), so the
  rewrites came out with no difference.*
- *Every ordinary generated input is aimed at running the changed lines again, as before revision 15, which
  had aimed them only while some changed line had not run. The first validation run of this revision
  showed what that cost: Hypothesis's walk across the flat score had reached inputs fresh draws rarely
  give, and without it one planted change (`locale._strip_padding(' 0', -1)`) and one hunt pair
  (`clamp01(0)`, an int where a float is hinted) went unfound, and two planted changes (`calendar.weekday`,
  `statistics.median`) were found only on edge cases, at tier B. Revision 15's other change, related
  values for two parameters half the time instead of four times in five, stays: the reviewer's case it
  fixed (`ratio(-1, 2)` at tier A) needs it. It cost two planted changes no input then ran; for one of
  them (the underflow branch of `statistics._sqrtprod`) the fixed edge cases now give two parameters of
  one type the same edge value together (`(5e-324, 5e-324)`), and the boundary sweep tries the ints `0`
  and `1`, and the code's own whole floats as ints, where a float is hinted. The other
  (`email.quoprimime._max_append`) has no type hints, and the search order no longer reaches its line.*

*Revision 18, after an adversarial check of the release (no pull request run):*
- *Only inputs that were compared count toward the changed-line gate and the coverage the report gives.
  Revision 17 also counted lines that inputs set aside had run (both versions past the time limit, a
  stand-in, the sandbox's refusal), so a change reached only by inputs that hung in both versions came out
  as "no difference on N inputs" with its changed line shown as run, though none of the N had run it.
  Such a change is now "unknown", and the reason says that only inputs set aside reached it. That includes
  an optional import moved into the only branch that calls it, when the module is missing: the inputs that
  reach the branch call the stand-in and are set aside, so a test that expected "no difference" there now
  expects "unknown".*
- *The command line exits 2 when it cannot read what it was given (a `--repo` that is not a repository, a
  `--base` or `--head` git cannot find, a malformed `--pr` URL, an unreadable `--claim-body-file` given
  with `--require-claim`) and on an internal error. A revision git could not read used to check nothing
  and exit 0; the others ended in a traceback with status 1, the status of a reproduced counterexample.*

*Revision 19, after the check of revision 18's validation (no pull request run):*
- *A name the new version reads after the change removed its binding is left undefined instead of getting a
  stand-in, so reading it in a function raises NameError, as in plain Python: an assignment or import the
  code still reads. "Removed" means three things. The old version binds the name at the top of its module
  (assigned or imported there, or in a function that declares it global), or, where it reads the name from
  the module nowhere else, in the same function or one enclosing it (assigned, imported or taken from an
  enclosing function; a renamed function counts as the same). Nothing in the new version's module can bind
  it as far as its syntax shows: not the compiler's symbol table, not a submodule of the same name in a
  package, and not a star import, `globals()`, `vars()`, `locals()`, `exec()`, `eval()`, `sys.modules`
  under any name, frame or function globals, `enum.global_enum`, `Enum._convert_` or
  `import_module(__name__)` (a module with any of these keeps every stand-in). And no module the checker loads writes the name as an attribute. Every
  other unbound name keeps its stand-in: one neither version binds (a misspelling, or a name set from
  outside the module, which the checker cannot tell apart), module dunders, names gettext can install
  among the builtins, and every name of the old version. A counterexample for a function whose new
  version has such a name is tier B, with a caveat that names it: code outside the module can still set
  the name in ways no reading of the syntax shows (a setter module the package initializer imports,
  `setattr` with a computed name, a decorator that writes the caller's globals), and the difference then
  shows as a NameError, or as the fallback of code that catches one. Revision 18's validation found 21
  planted changes of this kind (all deleted assignments) reported "unknown", 8 of them "no difference"
  before revision 18. Under this rule 17 of them, and 1 that was "no difference", give tier-B
  counterexamples; the other 4 stay unknown, since their modules (gettext, locale, posixpath) use `exec`,
  frame globals, `globals()` or a star import, which keep every stand-in. Two adversarial reviews before release shaped the rule. Its first form (any name
  nothing in the module binds, in either version) gave tier-A NameErrors on code that runs in plain
  Python; the narrowed form still did for names set from outside in forms no static reading caught;
  hence tier B. A module-level statement that reads a removed name fails while its module loads; the
  checker treats that failure as its own, so what the statement binds becomes a stand-in and the inputs
  that need it are set aside (the function is unknown if every input does).*

*Revision 20, 22 Dec 2026, how the runner carries out Dependencies (no pull request run; no rule for
grading changed):*
- *The runner makes one bare virtual environment for the checker (Hypothesis at the version the validations
  ran with, nothing else) and runs inside it, so that the sandbox sees no package that the machine happens
  to have and the repository does not declare.*
- *Which file declares a repository's dependencies follows the Action's rule, read from a copy of the base
  commit's files. Unlike the Action, the study installs only named requirements and only from wheels
  (`pip install --only-binary=:all: --target`, into fresh directories for each pull request): installing a
  wheel runs none of the package's code, so no third-party code runs outside the sandbox. Editables, paths,
  URLs, other indexes, and projects that declare their dependencies only through their build (`setup.py`,
  dynamic metadata) are left out; a requirement with no wheel is installed without it, each on its own. Both
  are recorded, and the funnel's split by whether dependencies installed (Analysis) shows what this costs.
  The install also runs as a user id nothing else uses and with an environment that holds no credentials
  (the proxy address and its certificate only). The packages are imported only inside the sandbox; the
  runner never imports them. The checkout, the copy and the install share the 15-minute limit.*
- *A pull request's 15 minutes for checks start when its install ends (revision 19 counted from the start
  of its fetch, which would have let a slow install use up the checks' time).*
- *Each record keeps the install's status (installed, partly installed, failed, nothing declared, build only,
  nothing installable, timed out, copy failed), the file that declared the dependencies, the lines left out,
  the requirements not installed, its time and the installed distributions. Tests on an owned fixture check
  that a declared package then runs for real in the sandbox, that lines needing a build or another index
  are left out, that a `setup.py` is never run, and that the install's environment holds no credentials
  (`tests/test_pilot_runner.py`).*

*Revision 21, 22 Dec 2026, from a rehearsal of the whole run on made-up repositories (no pull request run; no rule
for grading changed):*
- *KC1 is stated exactly, and [`summarize.py`](summarize.py) computes it. The denominator is all 60 drawn pull
  requests, those that cannot be fetched included. A pull request reaches a verdict when at least one of its
  functions does: with a counterexample of either tier, or with no difference on at least 200 compared inputs that
  ran at least 60% of the changed lines of each version that has any. So KC1 fires below 24 of 60. A function with
  few distinct inputs (no parameters, say) cannot reach 200, and counts as not reached; the summary shows the
  share under other readings beside it. Before, the plan did not say how functions add up to a pull request, which
  pull requests the share is of, or which tiers count.*
- *numpy, pandas, scipy and scikit-learn can be imported in the sandbox. numpy and scikit-learn set environment
  variables while they are imported, which the audit hook refuses, so they and all that import them were stand-ins
  whatever the install did. The sandbox's environment now holds those variables, at the values the packages set.
  Of 33 widely used packages (chosen for that, not from the sample), 31 import; matplotlib (it needs a folder it
  can write) and polars (it changes the environment every time) stay stand-ins.*
- *Each pull request runs in a folder of its own. Pull requests checked at the same time could share one, and each
  begins by clearing the folder's installed packages, so one could lose its packages during its checks.*
- *The runner refuses to start unless the sandbox has its unprivileged user, private network and no_new_privs, and
  that user can read the work folder. A fetch is tried three times before a pull request counts as unavailable. A
  pull request cut short by a crash of the runner is not recorded and runs again.*
- *Each record names the engine commit, whether it had uncommitted changes, Python and Hypothesis, and, per
  function, the stand-ins (the plan asked for these; the runner dropped them).*

*Revision 22, 22 Dec 2026, after the pilot (no rule changed):*
- *Between revision 21 and the pilot the engine changed once: the confirmation run loads ctypes before the audit hook,
  without which numpy could not be imported there on Python 3.12. The three validations were run again on that engine,
  with Python 3.13.18 and Hypothesis 6.173.2. The hunt and the refactor trial gave every published verdict. The
  standard-library run gave 924 of 925 on the machine that ran the pilot, and all 925 in a second run elsewhere; the
  one that differs is a planted change to `glob.iglob` that shows only where the root folder holds a hidden file.*
- *The pilot ran once, with engine `4b5c912`. 19 of 60 pull requests reached a verdict (31.7%), below the 24 KC1 needs. KC1
  fires: the funnel is published ([`README.md`](README.md), [`results/pilot_summary.json`](results/pilot_summary.json)),
  no rate of contradicted claims is, and the study stops. KC2 and KC3 are not reached.*

*Revision 23, 23 Dec 2026, after the study stopped (no rule changed, and no number of the study):*
- *A second run of the same 60 pull requests was started on another machine, with the same engine code (`0e16cf8`;
  `4b5c912` adds one document), before the pilot's result had been merged there. It was stopped after 22 pull
  requests. When a requirement had no wheel, the runner installed each of the others in a folder of its own, each
  with everything it needs, so a dependency many of them share (torch with its GPU libraries) was installed again in
  every folder: one pull request's install reached 28 GB and filled that machine's disk, and three other installs
  failed for lack of space. The pilot's run used the same runner, so it did this in at least the 12 pull requests it
  records as partly installed (no install there ran out of its 15 minutes). The second run's records are kept outside
  the repository and enter no number.*
- *The runner now installs into one folder. pip names the first requirement it finds no wheel for, directly or
  through a requirement that needs it; that one is left out (and recorded) and the rest are installed together again.
  Only when pip's message names none of them (a version conflict, say) are they installed one after another into that
  same folder, where a package already there is kept. A download the network cuts off resumes up to five times
  (pip 25.1 and later). The 15-minute limit is unchanged.*
- *These 60 pull requests have been seen, so runs on them with the changed runner are engineering only: they enter no
  number of this study, and KC1's outcome (revision 22) stands. Measuring again needs a revised plan and a fresh draw
  ([`README.md`](README.md#pilot-result)).*
- *That engineering run (engine `d9747d0`, two pull requests at a time) gave the same funnel at every stage as the
  pilot, and the same function verdicts ([`results/pilot_rerun_summary.json`](results/pilot_rerun_summary.json)):
  the runner defect cost disk, not verdicts. Its records show why packages failed inside the sandbox; the README's
  pilot section gives the counts.*

*Revision 24, 30 Dec 2026, before a second pilot (one rule of grading changed, below; KC1, KC2 and KC3 unchanged):*
- *After the study stopped, the 60 pilot pull requests became a development set: the engine was changed to reach
  more of them and to report fewer false counterexamples, and these changes enter no number of the study. Each was
  reviewed adversarially on code written for the purpose ([`docs/CLAIM_CHECK.md`](../../../docs/CLAIM_CHECK.md)):*
  - *Packages: besides what the repository declares, the runner and the Action install, from wheels only, the
    projects of imports that nothing installed provides, when the project is among the 8,000 most downloaded on
    PyPI and nothing in the repository names it, the module is not one of the repository's own, and the import is
    not optional. If any file that declares dependencies cannot be read in full, nothing is guessed. Each record
    lists what was guessed, installed and left out. A guessed package comes at its newest version, which may not be
    the one the project's users run, so a counterexample whose run imported a guessed package is graded at most
    tier B, with a caveat naming the package; KC1 counts it as written (a counterexample of either tier), and the
    summary also shows KC1 without every verdict whose run imported a guessed package.*
  - *Sandbox: code that starts threads runs (where the kernel offers it, a limit of 64 tasks per run replaces the
    per-user process limit); an input on which either version met a resource limit is set aside instead of
    compared; the code under test no longer sees the checker's temporary-folder variables or the sandbox's own; output
    past 64 MiB ends the run as unknown; a few more system calls are refused; a result that comes back from a sandbox
    run is read as untrusted, with bounds on its size and depth, so code under test cannot hang or exhaust the
    checker outside the sandbox.*
  - *`async def` functions run on an event loop, as a program awaiting them would, instead of being refused.*
  - *Inputs: concrete paths, a read-only sample folder for path-like parameters, keys of dictionaries the body
    reads, keyword-only dataclass fields, regular-expression-shaped strings (which may end in the line end that `$`
    allows), one level of use through helpers; objects built from how the body uses a parameter whose type comes from
    a package that is not installed.*
  - *Load failures: a module-level statement that fails where the other version's real program would fail the same
    way is reported as unknown, with a reason naming each shared failure, not as a counterexample; a failure that
    comes from changed code stays a counterexample.*
  - *Output: all that a call prints is compared, not its first 4,000 characters. What is printed while garbage is
    collected (finalizers of objects in reference cycles, which run at moments that depend on how much each version
    allocates) is set apart from each call's output and compared once per run, at most at tier B, in plain calls as
    already in async ones.*
  - *Shown input: a counterexample shows the most ordinary input found with the same difference (at most 64 tried,
    chosen by a fixed score, confirmed in fresh processes), with the smallest one under it. This never changes a
    verdict or a tier.*
  - *Report and repro: a difference that comes from a permission refusal (EACCES or EPERM) is at most tier B; every
    copy of the fixture folder takes the same owner and modes; repro scripts drop the login names the sandbox never
    sets and say that they run the code without a sandbox; text from the code cannot issue workflow commands in the
    Action's log or markup in its comment.*
  - *Runner procedure (not the engine): an install whose folder, with pip's temporary files, grows past 10 GiB is
    stopped and the pull request runs with nothing installed (status `too_large`); an install starts only when the
    disk has 12 GiB free, waiting up to an hour (else status `no_room`), and installs run one at a time; torch,
    torchvision and torchaudio come from PyTorch's CPU-only index when the packages to install name one of them (and
    never over an index the user configured), because their build for GPUs cannot load within the 2 GiB of address
    space each sandbox run gets, while the CPU build loads in about 3 seconds (a project that gets torch only through
    another package gets PyPI's build); when a declared project fails to install, the guess reads that project's
    published requirements from PyPI's JSON metadata (two levels, at most 40 fetches; if any fetch fails nothing is
    guessed); every text file of the copy up to 1 MB is read for version pins, which count as declared. Records name
    the engine's commit (a run whose records could not is refused), the machine's load average, the worker count,
    and each function's job and module-loading seconds; [`compare_pilots.py`](compare_pilots.py) compares two runs
    function by function. Each function's search process keeps its limits: 80 s of wall time and 75 s of processor
    time, module loading included (on the development set loading took at most 5.6 s).*
- *Grading, the one rule changed: tier A now also needs the old version to have accepted the input, or to have
  rejected it by a check of the changed function's own (a raise statement or `sys.exit` call in it), and every
  argument to be of a kind the code declares (a type hint, a default value, a literal the code compares it with, an
  `isinstance` check); every other counterexample is tier B, with caveats that say why. Why: a blind dry run of the
  adjudication on the development set (an earlier engine; engineering only) confirmed 7 of 18 tier-A
  counterexamples, and most of those not confirmed were inputs both versions reject, inputs the old version
  rejected, or arguments of kinds the code never declares. KC1 counts a counterexample of either tier, so this change
  cannot move KC1; KC2 is measured on tier A as now defined. Counterexamples are counted as distinct ones (the same call
  with the same old and new outcomes counts once, whichever functions show it: one cause, counted once), and
  adjudication shows each distinct counterexample once.*
- *Validation on the changed engine, each with the commit it ran on: the hunt's labelled pairs on the merged engine
  (`f58be1f`) found 162 of 164 different pairs (132 at tier A) and gave no tier-A counterexample on 176 equivalent
  pairs (56 at tier B); the standard-library sample on `2f5df1a` (before the output and security changes) caught 242
  of 318 planted changes (48 at tier A, 178 under the old rule) and gave no counterexample on 289 controls or on 160
  identity probes; `tq self-check` at `c5782d7` got 64 of 64 known answers, caught 12 of 12 sabotaged copies and lost
  nothing against its trusted version. The standard-library sample runs again on `c5782d7` alongside the second
  pilot and is reported with it; the refactor trial was not run again. The development set was not run again as a
  whole on this engine; a run of five of its pull requests at `c5782d7` checked the runner before the draw (engineering only). In it, a
  project that gets torch only through another package got PyPI's build of torch, as said above, and 9 of its 19
  functions ended unknown on the 2 GiB limit or the time limits; installing such a torch from the CPU-only index
  without opening that index to other packages is left to a later revision.*
- *Second pilot. [`draw_pilot2.py`](draw_pilot2.py) walks `main_order.txt` from the top and takes a pull request
  when its repository is not in the development set, not in the first pilot and not already taken, until 30 of
  tier A and 30 of tier B are taken, and writes [`data/pilot2_ids.txt`](data/pilot2_ids.txt). Nothing in the draw
  is random: the order was fixed when the frame was drawn. This revision, the draw script and the engine are
  committed before the draw is made, and the draw is committed before any of its pull requests is fetched.*
- *The second pilot runs once, with the engine of the commit that adds `pilot2_ids.txt` (its engine code is
  `c5782d7`'s), Python 3.13.18 and Hypothesis 6.173.2, two pull requests at a time. KC1 is applied exactly as to the
  first pilot: below 24 of the 60, the funnel is published, no rate is, and the study stops. The engine is not changed
  between the draw and the end of the run; a defect of the runner that stops it (not one of the engine) is fixed,
  recorded here, and the affected pull requests run again.*
- *Adjudication in the second pilot (added here, before the draw): every distinct counterexample of the second pilot
  is adjudicated as under [Blind adjudication](#blind-adjudication), by two automated reviewers and a third where
  their verdicts differ. A counterexample is confirmed when its input fits the function's evident purpose
  (borderline does not count) and its change is neither stated nor plainly required by the pull request's stated
  purpose. The share of tier-A counterexamples confirmed, with its count and a 95% Clopper-Pearson interval, is
  reported as the pilot's estimate of KC2's quantity. It is not KC2, which is measured on the main sample, and it is
  reported whether or not KC1 passes, since no rate of contradicted claims depends on it. The person check of a 20%
  subset (drawn by [`adjudicate.py`](adjudicate.py) with its fixed seed) is done by the founders before any
  counterexample is reported to a maintainer. Packets and answers stay outside the repository; only counts are
  committed.*
- *If KC1 passes, the main sample is `main_order.txt` in its order without the second pilot's pull requests and
  without every pull request from a repository of the development set or of the first pilot, whose code the
  engine was changed while looking at. Everything after (adjudication, KC2, KC3, reports to maintainers) is as
  written.*

*Revision 25, 30 Dec 2026, after the second pilot (no rule changed):*
- *The second pilot ran once, as revision 24 set it: the 60 pull requests of `pilot2_ids.txt`, engine `b8a6252`
  (engine code `c5782d7`'s) from a clean checkout, Python 3.13.18, Hypothesis 6.173.2, two at a time. The engine did
  not change during the run, no runner defect stopped it, and nothing was run again; every pull request has a record.
  20 of 60 reached a verdict (33.3%), below the 24 KC1 needs. KC1 fires: the funnel is published
  ([`README.md`](README.md#second-pilot), [`results/pilot2_summary.json`](results/pilot2_summary.json)), no rate of
  contradicted claims is, and the study stops again. KC2 and KC3 are not reached.*
- *The adjudication revision 24 added was done as written: the 24 distinct counterexamples (15 at tier A, 9 at tier
  B) went to two automated reviewers each, and the one packet where their confirmations differed to a third. 3 of the
  15 at tier A were confirmed (20.0%; 95% Clopper-Pearson interval 4.3%–48.1%), reported as the pilot's estimate of
  KC2's quantity, not as KC2 ([`results/pilot2_adjudication.json`](results/pilot2_adjudication.json), from
  `adjudicate.py tally --counts`, which also counts why the others were not confirmed). The person check of the fixed
  20% subset is not done; no counterexample has been reported to a maintainer.*
- *The standard-library sample ran again after the pilot on `c5782d7`'s engine code, as revision 24 said, at
  `b8a6252`: 242 of 318 planted changes caught (48 at tier A), no counterexample on the 289 controls or the 160 identity probes, and every one of
  the 925 cases and 160 probes with the same status, tier, caveats and reason as in the run at `2f5df1a`
  ([`results/stdlib_validation.json`](results/stdlib_validation.json)).*
- *A reading note, no rule changed: in revision 24's account of the draw, "the development set" is the 8 pull
  requests of `dev_ids.txt`, as `draw_pilot2.py` applies it (their repositories and the first pilot's were left out);
  elsewhere revision 24 also calls the first pilot's 60 the development set, as the engine was changed while looking
  at them. The script's docstring gives the main sample as `main_order.txt` without the 60 drawn; revision 24's rule
  also leaves out those two sets of repositories, and the rule is what counts.*
- *Both pilots' 120 pull requests have now been seen. Measuring again would need a revised plan, the validations run
  again and a fresh draw from `main_order.txt` without them and without their repositories.*

## Question

AI coding agents label many of their own pull requests "refactor", "cleanup", "simplify" or
"optimize", and many say so outright: "no functional changes", "behavior is unchanged". Each of those
statements is a claim that the code still does what it did. Where the claim can be checked by running
the old and the new version of each changed function side by side, how often is it contradicted on
an input the old version handled?

## Data

- **Frame (rules version 2).** Agent pull requests in AIDev (local copy; six agents) chosen by
  [`claims.py`](claims.py): a refactor/cleanup/simplify/optimise title (normalised) with no fix,
  feature or removal in it and no feat/fix/docs/test/ci/build/revert type; a bare "optimize X" title
  only with an explicit statement in the body. The pull request must modify, in a commit that is not
  a merge, at least one Python file outside test directories that existed before it and still exists
  after it. 1,895 pull requests, 1,367 merged, 654 repositories
  ([`data/frame_summary.json`](data/frame_summary.json)). Hand checks: titles chosen by version 2
  clearly claim preserved behavior 51% of the time and clearly or partly 84% (version 1: 43% and 70%).
- **Claim tiers.** *Tier A* (193): the agent-written part of the description states that behavior is
  preserved (bot summaries, quotes, HTML comments and unchecked checklist items removed first).
  *Tier B* (1,702): a refactor-type title without such a statement. Tier A is the primary stratum: it
  is an explicit claim that the check either supports or contradicts.
- **Draws (fixed seed, disjoint).** `dev_ids.txt`: 8 pull requests used for engine debugging, never in
  any reported number. `pilot_ids.txt`: 60 (30 tier A, 30 tier B), at most one per repository.
  `main_order.txt`: the other pull requests in a random order, **at most 3 per repository** (51
  repositories hold about half the frame; the cap keeps a few projects from deciding the estimate).
  `overflow_ids.txt`: the pull requests the cap leaves out, not part of any estimate.

## Procedure

For each pull request, [`run_aidev.py`](run_aidev.py) fetches its commits with git (file contents on
demand) and compares against GitHub's three-dot base: the commit the pull request started from, or,
when the branch merged its target branch in, the target-branch side of the latest such merge. The
changed-file list is compared with AIDev's file list and the overlap recorded. The checker runs on
every changed top-level function and method of every modified non-test Python file, and on unchanged
functions that read a module-level name the change altered ("affected"; at most 10 per file, the rest
counted as uncovered). At most 25 functions per pull request: the modified and renamed ones first (a
fixed hash picks 25 when there are more), then affected ones in file and name order in the places
left. A pull request has 15 minutes for checks, from the end of its dependency install; a function not
reached by then is recorded as unknown ("PR time budget spent").

Per function, the search runs these phases in order and stops at the first difference that repeats
on fresh copies of both versions (a hang is the exception; see below):
1. the literal inputs found at call sites in the repository;
2. a boundary sweep, for functions (not methods) whose parameters are all plain values: each in turn
   takes special values (empty and padded strings, signed zeros, the integers the code mentions and
   their neighbours), and pairs of parameters of one type are made equal or one apart; up to 160
   inputs, in at most 10 seconds of its own running (not counting the time spent confirming a
   difference it gave); like phase 1, it also stops after 10 inputs that run past the time limit;
3. up to 300 generated ordinary inputs, in 10 seconds;
4. a repeated call: each version is called twice in one copy, with the first result changed in between
   (a cache or a mutable default that hands one object to every caller shows up the second time);
5. up to 60 fixed edge-case inputs, for functions (not methods) whose parameters are plain values or
   plain lists of them: each parameter in turn takes NaN, the infinities, the largest and smallest
   float, integers beyond 64 bits, a lone surrogate or a NUL character, and a list also takes values
   that cancel or overflow together; at most 10 seconds, and a parameter whose value runs into the
   time limit is not swept further;
6. up to 100 generated edge-case inputs, in 3.5 seconds;
7. when only a difference `==` does not see was found, a second pass of up to 300 ordinary inputs in
   3 seconds that shrinks it; last, a difference set aside earlier because its run looked at a
   stand-in for missing code.

A new version that runs past the time limit, on an input the old version handled in a tenth of it (a
hang), does not stop the search: up to three such inputs are kept aside, and they are confirmed in turn
only if phases 1 to 6 find no other difference, before the weaker differences of phase 7 (a hang whose
run looked at a stand-in comes after those). After four inputs that hang, the search stops looking.
After any call that runs past the time limit, the search goes on in fresh copies of both versions.

Each call has 1 second and the same recursion headroom (3992 frames below the call, wherever the
checker makes it from, a thread the code starts included; a recursion limit the code sets replaces it). The generated inputs depend only on the function (its hints, defaults, call
sites and constants): the search uses a fixed seed, and Hypothesis's own collection of constants from
other loaded modules is turned off. How far down this sequence the time budget reaches depends on the
machine.

**Dependencies.** Before a pull request is checked, the dependencies its repository declares at the
merge base are installed into fresh directories, found by the rule the GitHub Action uses (`install:
auto`: a requirements file, else the dependencies in `pyproject.toml`, else the project's build), from a
copy of the merge base's files, with a 15-minute limit. Only named requirements are installed, and only
from wheels, so no package's build code runs outside the sandbox (revision 20). Whether the install
succeeded, and what it left out, is recorded per pull request.

The old version, the new version and a second copy of the old one (the control) run as separate
copies of the code's modules in one sandboxed process per function (no network, no file writes,
unprivileged user, CPU and memory limits). They share the standard library and the installed
packages, so a setting one version changes there (a warnings filter, numpy's error handling) can
reach the others. Installed packages are imported for real inside the sandbox. Packages that are
not installed, or cannot be imported inside the sandbox, are stand-ins: any input whose run needs
their behaviour is excluded, never guessed. Which packages ran for real and which were stand-ins is
recorded per function. An input is excluded as **nondeterministic** when the old
version, re-run in a fresh copy of itself with every earlier run's objects still alive, does not
repeat its first result (this removes results that depend on time, randomness, id() or memory
layout). A counterexample is shrunk, re-run on three fresh copies of both versions, and re-run as a
standalone script in two fresh processes with different hash seeds (with the search's recursion headroom
and audit hook, and 10 seconds per call); only counterexamples that reproduce every time count.

## Outcomes

- **Checkable function:** at least one input ran to completion in both versions, the old version
  returned normally on at least one input, and compared inputs ran a changed line of each version that has one
  (for an affected function, a line that reads the altered name).
- **Checkable pull request:** at least one checkable function.
- **Mechanical counterexample (function):** a reproduced input that the old version handled, on
  which the new version returns a different value, raises an exception that is neither the old one
  nor a subclass of it (or raises none), raises one that is no longer an instance of one of the old
  exception's base classes, exits with a different status (the status the process would exit with:
  `sys.exit()` and `sys.exit(0)` both exit 0), prints different output, or leaves its arguments, object
  or module state different. *Handled:* the old version returned normally, or rejected the input on
  purpose: with a `raise` statement of the code under test (a re-raise included, and one that runs
  while a returned iterator is read; a line counts only if it starts with the keyword `raise`), a
  `ValueError` or `OSError`, an exit through `sys.exit`, or an exception class defined by the code or
  a library. An accidental crash (a `TypeError`, `KeyError` or `ZeroDivisionError` from an operation,
  or the interpreter's recursion limit) is not handled, even when the other version raises the same
  error at another moment (at the call instead of while its result is read); nor does printed output
  count that differs before the same accidental crash in both versions.
  *Not counted at all* (reported separately as minor): floating-point rounding (a relative difference
  up to 1e-9 or an absolute one up to 1e-12, or a difference in floats no larger than four times what
  the old version itself does when its float inputs move a few steps up and a few steps down); private
  attributes (names starting with an underscore) that one version adds; a new exception that
  subclasses the old one, unless the exit status changes; a subtype that keeps its base type's
  behaviour (a NamedTuple for a tuple, an OrderedDict for a dict, a str subclass, an enum member for
  its value); a returned function or context manager that differs only in name or class, or that
  accepts inputs the old one rejected.
  *Set aside, not compared* (the report says how many inputs and why; "no difference on N inputs"
  counts only those compared): inputs on which the old version ran past the 1-second limit, or the new
  version did where the old version took more than a tenth of it; either version ran out of memory;
  the sandbox refused an operation during either version's call; a run needed a stand-in; the old
  version did not repeat its own result; or the input could not be built.
  *Counted only at tier B,* with that caveat: differences Python's `==` does not see (dictionary order,
  the type of an equal value, which objects are shared, the sign of a zero, a `Counter` that answers a
  missing key where a `dict` raised `KeyError`), except that a type or sharing difference counts at
  tier A when a follow-up operation on the result (appending to it, setting an item, hashing it) then
  behaves differently in the two versions; an instance of another class with the same attributes;
  different values of existing private attributes (an object with no public attributes has its
  private ones compared like any others); output that differs only on standard error (warnings, log
  messages); the same exit status with a different `SystemExit.code` (`sys.exit()` for `sys.exit(0)`);
  an exception that is no longer an instance of a base class the code itself defines (an alias the new
  version keeps would still catch it); and a new version that does not finish within the time limit on
  an input the old version handled in a tenth of it (reported only if the confirmation runs, at 10
  seconds per call, see it too).
- **Evidence tier of a counterexample.** *A:* none of the caveats below. *B:* reproduced, with at least
  one caveat: one of the tier-B differences above; a difference in order where the old version's order
  may come from iterating a set; an old version whose own result changes with the hash seed; an
  edge-case input (NaN or infinity, a float beyond 2**53 or subnormal, a lone surrogate, private-use
  or unassigned character, a control character, an integer beyond 64 bits, a decimal outside the
  default context, an iterator argument, a bool where an int is expected, an unsorted list the code
  passes to bisect); a run that looked at a stand-in for missing code; an exception raised inside an
  installed package (which may need settings, files or a network the sandbox lacks); input types that
  were guessed (no type hint, default or telling use); a new version that hit the interpreter's
  recursion limit; a new version that ran past the time limit; something the sandbox refused while one
  version's modules were loaded and not the other's (that version may not be in the state it would be
  in outside the sandbox); a new version that reads a name whose binding the change removed (revision 19);
  a result that changes when the call has 40 frames less recursion headroom (revision 9); a difference
  found in copies where the checker cut a property getter short (revision 17).
- **Primary outcome (pull request):** at least one changed function has a tier-A counterexample.
- **Adjudicated outcome:** after blind review (below), the input fits the function's evident purpose,
  and the change is neither stated in the pull request nor needed by its stated purpose.

## Estimands and analysis

1. **Primary:** among checkable tier-A pull requests in the main sample, the share with a tier-A
   counterexample (contradicted explicit claims), with a 95% interval from a bootstrap over
   repositories and the Wilson interval for reference.
2. The same share for tier B, and for all checkable pull requests; the adjudicated share for each.
3. By agent (named only with at least 100 checkable pull requests; Cursor, Devin and Jules pooled
   otherwise), merged versus not merged, claim type (refactor, perf). Descriptive, with intervals.
4. Function level: counterexamples per checkable function; the classes of difference (new value, new
   exception, changed mutation, same items in a different order); tier-B counts by caveat.
5. Coverage: the share of changed lines that compared inputs ran (lines that only inputs set aside ran do
   not count), for functions with no difference.
6. **The funnel, always shown:** pull requests in the sample, fetched, with a modified function,
   checkable, with a counterexample (tier A, tier B), adjudicated; and the reasons functions were not
   checkable (stand-in needed, signature changed, constructor not buildable, async, no compared input ran a
   changed line (split by whether inputs set aside ran one),
   the old version raised on every input),
   split by whether the repository's dependencies installed.

## Blind adjudication

Each counterexample is shown to two independent automated reviewers and, where they disagree, to a
third. They see the function's old and new code, the input, both outcomes, and the pull request's
title and description with the agent's name removed. They answer: (a) does the input fit the
function's evident purpose (yes, borderline, no); (b) is the change stated or plainly required by
the pull request's stated purpose (yes, no). The family of the reviewing model is not named in any
output. A 20% random subset is also checked by a person before publication, and agreement is reported.

## Kill criteria and decisions fixed in advance

- **KC1 reach (pilot).** If fewer than 40% of the 60 pilot pull requests (fewer than 24) have a function that
  reaches a verdict (a counterexample of either tier, or no difference with at least 200 compared inputs and at
  least 60% of the changed lines of each version run by them; revision 21, [`summarize.py`](summarize.py)), the study publishes the funnel as a measurement of the engine's reach and stops; no rate
  of contradicted claims is published.
- **KC2 precision.** If fewer than 70% of tier-A counterexamples are confirmed by adjudication, or if
  maintainers reject 3 of the first 8 counterexamples reported to them, no rate is published until
  the cause is fixed and the run repeated on a fresh draw.
- **KC3 value.** If fewer than 8 adjudicated counterexamples are found in merged tier-A pull requests,
  or if review bots on those pull requests had already flagged half of them, Claim Check is presented
  as a feature of the holdout product, not as a product on its own.
- Main-sample pull requests are run in `main_order.txt` order. If the run is stopped early, every
  analysis uses the completed prefix of that order, and the stopping time is reported.
- Counterexamples are reported to maintainers only as "the claim is contradicted on this input", with
  the repro script; never as "a bug", and never publicly before the maintainer has had a chance to
  answer.

## Engine validation (reported alongside)

- [`validate_stdlib.py`](validate_stdlib.py), on standard-library functions: recall on planted
  single-point changes (split by whether a compared input ran the changed line, with those that ran it
  only in inputs set aside counted apart), false positives on
  behavior-preserving rewrites, identity probes (a function against itself; must be zero), and an
  ablation without input inference. Run on the frozen engine; the commit is recorded with the results.
- The checker's own test suite (`tests/test_claimcheck.py`), including the adversarial cases found by
  the red-team pass on synthetic code.
- Known limits stated with the results: functions are checked one at a time, on inputs the checker
  generates; a difference that needs a particular sequence of calls, files, network or a package that
  could not be installed or imported in the sandbox is out of reach; "no difference on N inputs" is
  not a proof.
