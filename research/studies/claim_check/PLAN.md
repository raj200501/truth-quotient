# Claim Check on agent pull requests: analysis plan (draft)

*Draft of 13 Dec 2026. Not frozen. It becomes `PREREG.md`, unchanged except where the pilot forces
a change (each change listed), in a commit made before any main-sample PR is run.*

## Question

AI coding agents label many of their own pull requests "refactor", "cleanup", "simplify" or
"optimize". Each of those words claims that the code still does what it did. How often does a
changed function in such a pull request behave differently from the version it replaced, on an
input the old version handled without error?

## Data

- **Frame.** Agent pull requests in AIDev (local copy; six agents) whose title matches the claim
  pattern in [`frame_aidev.py`](frame_aidev.py) and that modify at least one existing Python file:
  3,741 pull requests, 2,642 merged, 1,176 repositories. Built by `frame_aidev.py` and saved in
  `data/claim_frame.jsonl`.
- **Disjoint draws (fixed seeds).** `data/dev_ids.txt`: 8 pull requests drawn for engine debugging
  (never part of any reported number). `data/pilot_ids.txt`: 60, ten per agent. `data/main_order.txt`:
  the other 3,673 in a random order.
- **Claim type** from the title: *refactor* (refactor, cleanup, style, simplify, "no functional
  change", "behavior-preserving"), *perf* (perf, optimize, speed up, faster), or *both*.

## Procedure

For each pull request, [`run_aidev.py`](run_aidev.py) fetches the base and head commits with git and
runs `tq.claimcheck` on every changed top-level function and method of every modified Python file
(at most 25 per pull request, picked by a fixed hash). Per function: up to 300 generated inputs and
10 seconds of search, 1 second per call. Inputs that touch an unavailable package, time out, or hit
the sandbox are excluded, never guessed. Every counterexample is shrunk, re-run on fresh copies of
both versions three times, and re-run as a standalone script in two fresh processes with different
hash seeds; only counterexamples that reproduce every time count.

## Outcomes

- **Checkable function:** at least one input ran to completion in both versions.
- **Checkable pull request:** at least one checkable function.
- **Mechanical counterexample (function):** a reproduced input on which the old version returns
  normally and the new version returns a different value, leaves its arguments or object in a
  different state, or raises. Differences only in floating-point rounding (relative 1e-9) or in
  dictionary order are counted separately, as minor.
- **Primary outcome (pull request):** at least one changed function has a mechanical counterexample.
- **Adjudicated outcome:** after blind review (below), the counterexample uses an input that fits
  the function's evident purpose, and the behavior change is neither stated in the pull request's
  title or description nor needed by its stated purpose.

## Estimands and analysis

1. **Primary:** the share of checkable claim pull requests with a mechanical counterexample, with a
   95% interval from a bootstrap over repositories (pull requests from one repository are not
   independent), and the Wilson interval for reference.
2. The same share for the adjudicated outcome.
3. By agent; merged versus not merged; claim type. Descriptive, with intervals; no test is primary.
4. Function level: counterexamples per checkable function; the classes of difference (new value,
   new exception, changed mutation, order of the same items).
5. Coverage: the share of changed lines that the inputs reached, for functions with no difference.
6. Reach: the share of pull requests and of changed functions that were checkable, and the reasons
   for the rest (unavailable package, signature change, constructor the checker cannot build, async,
   no completed input).

## Blind adjudication

Each counterexample is shown to two independent automated reviewers and, where they disagree, to a
third. They see the function's old and new code, the input, both outcomes, and the pull request's
title and description with the agent's name removed. They answer: (a) does the input fit the
function's evident purpose (yes, borderline, no); (b) is the change stated or plainly required by the
pull request's stated purpose (yes, no). The family of the reviewing model is not named in any
output. A 20% random subset is also checked by a person before publication, and agreement is reported.

## Decisions fixed in advance

- If fewer than 15% of pull requests are checkable, the result is reported as a measurement of the
  engine's reach, and no claim is made about agent pull requests in general.
- If the adjudicated share among checkable merged pull requests is below 2%, the headline is that
  behavior-preserving claims mostly hold where they can be checked, and the product pitch leans on
  the checked-safe label rather than on catching bugs.
- Main-sample pull requests are run in `main_order.txt` order. If the run is stopped early, all
  analyses use the completed prefix of that order, and the stopping time is reported.

## Engine validation (reported alongside)

[`validate_stdlib.py`](validate_stdlib.py): recall on planted single-point bugs and false positives
on behavior-preserving rewrites, on standard-library functions, with an ablation without input
inference.
