# Claim Check on agent pull requests: analysis plan (draft)

*Draft of 13 Dec 2026, revision 3. Not frozen. It becomes `PREREG.md`, unchanged except where the
pilot forces a change (each change listed), in a commit made before any main-sample pull request is
run. No pull request from the pilot or main sample has been run at the time of writing.*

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
functions that read a module-level name the change altered ("affected"); at most 25 functions per
pull request (modified and renamed first, then affected, picked by a fixed hash). Per function: up to
300 ordinary inputs and 10 seconds, then up to 100 edge-case inputs; 1 second per call.

**Dependencies.** Before a pull request is checked, the dependencies its repository declares at the
merge base are installed into a fresh virtual environment by the rule the GitHub Action uses
(`install: auto`: a requirements file, else the dependencies in `pyproject.toml`, else `pip install .`),
from a copy of the merge base's files, with a 15-minute limit. Whether the install succeeded is
recorded per pull request.

Each version runs in its own sandboxed process (no network, no file writes, unprivileged user, CPU
and memory limits). Installed packages are imported for real inside the sandbox. Packages that are
not installed, or cannot be imported inside the sandbox, are stand-ins: any input whose run needs
their behaviour is excluded, never guessed. Which packages ran for real and which were stand-ins is
recorded per function. An input is excluded as **nondeterministic** when the old
version, re-run in a fresh copy of itself with every earlier run's objects still alive, does not
repeat its first result (this removes results that depend on time, randomness, id() or memory
layout). A counterexample is shrunk, re-run on three fresh copies of both versions, and re-run as a
standalone script in two fresh processes with different hash seeds; only counterexamples that
reproduce every time count.

## Outcomes

- **Checkable function:** at least one input ran to completion in both versions, and at least one
  input ran a changed line (or, for an affected function, a line that reads the altered name).
- **Checkable pull request:** at least one checkable function.
- **Mechanical counterexample (function):** a reproduced input that the old version handled, on
  which the new version returns a different value, raises a different exception or none, prints
  different output or exits with a different status, or leaves its arguments, object or module state
  different. *Handled:* the old version returned normally, or rejected the input with an error it
  raises on purpose (a `raise` statement, a `ValueError` or `OSError`, or an exception class defined
  by the code or a library). Printed output that differs before the same accidental crash in both
  versions does not count. Not counted at all (reported separately as minor): floating-point rounding
  (relative 1e-9, or no larger than the old version's own change when its float inputs move a few
  steps) and private attributes (names starting with an underscore) that one version adds.
  Differences Python's `==` does not see (dictionary order, the type of an equal value, which objects
  are shared, the sign of a zero) count only at tier B, with that caveat.
- **Evidence tier of a counterexample.** *A:* none of the caveats below. *B:* reproduced, with at least
  one caveat: the input is an edge case (NaN or infinity, lone surrogate, control character, integer
  beyond 64 bits); a run looked at a stand-in for missing code; the input's types were guessed (no
  type hint, default or telling use); the new version hit the recursion limit.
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
5. Coverage: the share of changed lines that inputs ran, for functions with no difference.
6. **The funnel, always shown:** pull requests in the sample, fetched, with a modified function,
   checkable, with a counterexample (tier A, tier B), adjudicated; and the reasons functions were not
   checkable (stand-in needed, signature changed, constructor not buildable, async, no changed line ran),
   split by whether the repository's dependencies installed.

## Blind adjudication

Each counterexample is shown to two independent automated reviewers and, where they disagree, to a
third. They see the function's old and new code, the input, both outcomes, and the pull request's
title and description with the agent's name removed. They answer: (a) does the input fit the
function's evident purpose (yes, borderline, no); (b) is the change stated or plainly required by
the pull request's stated purpose (yes, no). The family of the reviewing model is not named in any
output. A 20% random subset is also checked by a person before publication, and agreement is reported.

## Kill criteria and decisions fixed in advance

- **KC1 reach (pilot).** If fewer than 40% of pilot pull requests reach a verdict (a counterexample,
  or no difference with at least 200 completed inputs and at least 60% of changed lines run in both
  versions), the study publishes the funnel as a measurement of the engine's reach and stops; no rate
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
  single-point changes (split by whether the changed line ran), false positives on
  behavior-preserving rewrites, identity probes (a function against itself; must be zero), and an
  ablation without input inference. Run on the frozen engine; the commit is recorded with the results.
- The checker's own test suite (`tests/test_claimcheck.py`), including the adversarial cases found by
  the red-team pass on synthetic code.
- Known limits stated with the results: functions are checked one at a time, on inputs the checker
  generates; a difference that needs a particular sequence of calls, files, network or a package that
  could not be installed or imported in the sandbox is out of reach; "no difference on N inputs" is
  not a proof.
