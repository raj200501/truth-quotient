# Agent refactor trial: pre-registration

Written 13 Dec 2026, before any refactor was generated or checked. It is not edited after the run.
Deviations, if any, are listed in this folder's README.

## Question

When an AI coding agent is asked to refactor real library functions and to keep their behavior
exactly the same, how often does the change it describes as behavior-preserving actually change
behavior? And does a reading-only AI reviewer catch those changes?

This is a lab measurement on trusted code, which is everything the current setup allows. It stands in
for the study on real agent pull requests ([../PLAN.md](../PLAN.md)) and is not that study.

## Sample

- Functions: the held-out part of the standard-library pool that `../validate_stdlib.py` draws from,
  meaning the same modules, filters and seeded shuffle, but positions 160 onward. The validation used
  positions 0 to 159, so no function here was used to measure or tune the checker. A function is kept
  when Claim Check, comparing it with itself, finds no difference and the original returns on at
  least a fifth of the generated inputs (`sample.py`). At most 60 functions are kept.
- Requests: each function gets two of the three requests (readability, performance, modernize),
  rotating, so each request type covers the same number of functions. That gives at most 120 tasks.
- Agents: six refactoring agents, each given about 20 tasks. They may read the module and run
  Python, as a coding agent does before opening a pull request. Three reviewing agents read the
  diffs and pull-request descriptions without running code, as a review bot does. The reviewers
  never see Claim Check's output. All agents are instances of one current frontier model. The
  prompts are in [prompts.md](prompts.md), verbatim.

## Outcomes

- **Primary:** among eligible refactors, the share whose claim is contradicted, with a Wilson 95%
  interval. A refactor is eligible when it parses, keeps the function, changes its code, and its
  description says behavior is unchanged. "Contradicted" means Claim Check returns a tier-A
  counterexample that a fresh process reproduces.
- **Secondary:**
  - the share with a tier-A or tier-B counterexample;
  - the share where no difference was found, and the share left unknown;
  - each of these by request type;
  - how many functions have at least one contradicted refactor;
  - the kind of each tier-A difference: a different return value, raising where the original
    returned, returning where it raised, a different exception, or different effects on arguments
    or state;
  - among contradicted refactors, the share the reviewer approved;
  - among the refactors the reviewer flagged, the share Claim Check confirmed.
- **Reported separately, not in the denominator:**
  - refactors that do not parse, drop the function or leave its code unchanged;
  - refactors whose description discloses a behavior change.

## Fixed in advance

- The engine commit is recorded in the results file. The run must not happen with uncommitted
  engine changes; `run_trial.py` records a dirty flag.
- The check budget is the validation's: 150 examples, 5 seconds a function, 1 second a call.
- No threshold defines success. The estimates are reported whatever they turn out to be, and every
  refactor, review and check result is committed in `data/`.

## Known limits, stated now

- The functions come from one mature codebase. Agents saw only the function and its module. There
  was no test suite: the installed interpreter ships without CPython's tests.
- The refactoring agents and the reviewers are one model family, so the reviewer result says nothing
  about reviewers from other vendors.
- "Contradicted" is a reproduced difference on an input that the checker types from hints, defaults
  or usage. Whether a maintainer would care about a particular difference is a separate judgment.
  The README lists every contradicted claim with its input, so readers can make that judgment.
