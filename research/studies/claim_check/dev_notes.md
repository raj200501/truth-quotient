# Engineering notes from the dev pull requests

The 8 pull requests in [`data/dev_ids.txt`](data/dev_ids.txt) are for debugging the engine only. They
are kept out of every sample and appear in no reported number ([PLAN.md](PLAN.md)). On 13 Dec 2026,
the engine as of commit `159026d`, which replaced every package outside the standard library with a
stand-in, was run on them once. A scratch driver fetched each pull request and checked its modified
Python files. The raw output stays outside the repository, because it embeds the projects' code.

This note gives what the run showed and what changed because of it. It reports no rates.

## A false counterexample from printed output

In one pull request, both versions of a function crashed with the same `AttributeError` on every
input: a module-level object that the function expects to be set up first was `None`. Before crashing,
each version printed a log line naming a model file, and the two names differed. The checker reported
this as a tier-A counterexample ("printed output differs").

The pull request's description states the change of model file, so the planned adjudication would
have rejected it. The rule was still wrong. When both versions crash the same accidental way, the old
version did not handle the input, so what it printed before crashing is not a promise. Such a
difference is now graded weak (`child.compare`): never a counterexample, though the command line
mentions the first one as a note under a "no difference" result.

Printed output still counts when the old version printed and then raised on purpose, or exited (a
usage message before `sys.exit(2)`). The test is
`test_printed_output_before_the_same_crash_is_not_a_counterexample`. None of the published
counterexamples (standard-library validation, hunt, trial) goes through this rule. Other changes made
since those runs do change what the search tries or how a result is confirmed, so all three were re-run
on the same functions, pairs and refactors after each round of changes up to `901d8c8`; after the 22 Dec
sandbox changes (`88493b7`, `06f087c`) only the standard-library validation was re-run, at `7c64735`, with
the same verdict on all 925 cases; the
[guide](../../../docs/CLAIM_CHECK.md#validation) gives what moved the last time. At `1d26361`, planted
changes caught went from 222 to 224 of 318, but the new search was not why. The fixed edge cases and the
search that no longer depends on constants Hypothesis collects from the checker's own files gained two
and lost one; the rule for an error raised while a result is read took one away; and the other two had
been found before, in `_has_surrogates`, but counted only once the repro script stopped crashing on the
lone surrogate in its input (`6c32756`). At `346bb87`, after the later rounds of fixes, the count
stayed at 224: a changed constant in `glob.iglob` gained a counterexample and one in
`email.quoprimime._max_append` lost one. At `cc2bd51`, where only inputs that were compared count as running a
changed line, it stayed at 224 again, and 8 planted changes and 1 rewrite went from "no difference" to "unknown".
At `c68e2e7` it rose to 242 (and stayed there at `901d8c8`, which only reworded the caveat), all 18 new ones at
tier B: deleted statements that removed a binding the new version still reads, where the checker now leaves the
name undefined, as plain Python does, instead of giving it a stand-in.
Two earlier versions of that rule (`0e9475b`, `e770d0b`) graded such counterexamples tier A; an adversarial review
of each found code outside a module that can still set the name (a package initializer, a loop of `setattr`
calls, a decorator that writes its caller's globals), so the counterexample now carries a caveat instead
([PLAN.md](PLAN.md), revision 19).
None of these runs had a false positive: no counterexample on a
behavior-preserving rewrite or on a function compared with itself, and no tier-A one on a hunt pair
that preserves behavior. The study on real agent pull requests stopped at its pilot: 19 of 60 pull requests
reached a verdict, below the 24 its plan needed ([README.md](README.md#pilot-result)).

## The documented rule was narrower than the engine's

The guide, the comment and the plan said that a difference counts only on an input where the old
version returned normally. The engine also counts inputs that the old version rejected with an error
it raises on purpose: a `raise` statement, a `ValueError` or `OSError`, or an exception class of the
code or of a library. "The new version accepts what the old one rejected" is a change of behavior, so
the engine's rule is the one we want. The guide, the comment's footer and the plan (revision 3) now
state it.

## Stand-ins limited reach the most

Many of the functions that could not be checked used a package that was a stand-in: an ORM, a GUI
toolkit, or a project class built on one of them. Every package was a stand-in at the time, even an
installed one. Three changes followed:

- **The checker imports installed packages for real,** inside the sandbox. This is the default in the
  Action, and in the CLI wherever the sandbox's unprivileged user and private network are in force
  (compiled code in a package is beyond the audit hook, so elsewhere the CLI uses stand-ins unless
  told `--packages installed`). `--packages stand-ins` restores the old behavior; the published hunt
  run uses it, and run with installed packages instead it changes one verdict. A package that cannot
  be imported inside the sandbox gets a stand-in. Examples are one that writes a cache file outside the
  sandbox's private temporary folders or opens a socket when imported. So does one whose first import
  takes longer than its own time limit, which is separate from the call's. The project's own modules always come
  from the version under test, never from an installed copy.
- **The repro script imports exactly the packages the check ran for real.** Without this, a package
  that the sandbox had refused could import in the repro, and the difference vanished. A test caught
  this.
- **The GitHub Action installs the project's dependencies** before the check (`install: auto`). The
  install runs outside the sandbox, so it uses a copy of the base branch's files at its tip, never
  the pull request's own files. (A review pointed out that the merge base, used at first, is chosen by
  whoever cuts the branch.) The plan now installs each repository's declared dependencies from a copy
  of its files too.

## Other reasons a function could not be checked

- **The sandbox refused something.** Functions that write files or start subprocesses, such as test
  fixtures and task runners, were refused and reported as unknown. This is by design, and the funnel
  reports it.
- **A constructor the checker could not build.** One example was a constructor inherited from a class
  outside the slice.

## The dev draw predates frame rules version 2

Most of the eight were drawn under frame rules version 1 and are not in the version-2 frame. One of
them modifies only a test file, so it gave nothing to check, as version 2 intends.
[`frame_aidev.py`](frame_aidev.py) keeps all eight out of every sample by id.
