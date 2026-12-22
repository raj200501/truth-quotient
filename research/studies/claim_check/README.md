# Claim Check study: are agents' "no behavior change" claims true?

**Status: planned, not run.** The engine is built and validated on trusted code
([`docs/CLAIM_CHECK.md`](../../../docs/CLAIM_CHECK.md)); no agent pull request has been checked for
any reported number. The engine was run once on the 8 development pull requests, for debugging only
([`dev_notes.md`](dev_notes.md)). Running the study means fetching and executing code from public
repositories, in the sandbox the engine provides, and waits for that step to be approved.

## Question

Among AI-agent pull requests that claim to preserve behavior ("refactor", "no functional changes",
"behavior unchanged"), how often is the claim contradicted by an input that the old version of a
changed function handled (it returned, or rejected the input with an error it raises on purpose) and on
which the new version does something else?

## Files

| File | What |
|---|---|
| [`PLAN.md`](PLAN.md) | The analysis plan: frame, outcomes, estimands, blind adjudication, kill criteria. It becomes `PREREG.md`, frozen, in a commit made before any main-sample pull request is run. |
| [`claims.py`](claims.py), [`frame_aidev.py`](frame_aidev.py) | Which AIDev pull requests claim unchanged behavior (frame rules version 2): 1,895 pull requests in 654 repositories, 193 with an explicit statement in the description (tier A). |
| [`data/`](data/) | The frame summary and the fixed, disjoint draws: 8 development pull requests (never in a reported number), a 60-pull-request pilot, the main order. |
| [`run_aidev.py`](run_aidev.py) | Fetches each pull request with git, installs the dependencies its repository declares at the base commit (named requirements, from wheels only, so no package's build code runs outside the sandbox; as a user id nothing else uses, with no credentials in its environment; plan revision 20), and runs the engine on it with those packages imported only inside the sandbox. Each record keeps the install's status and, per function, which packages ran for real. Tested on an owned fixture (`tests/test_pilot_runner.py`); not yet run on the pilot or main sample, which run code from public repositories. |
| [`summarize.py`](summarize.py) | Turns the runner's records into the funnel and the pilot's reach rule (KC1). Its output is counts only and can be committed; the records and repro scripts embed the projects' code and stay outside the repository. |
| [`dev_notes.md`](dev_notes.md) | What the one run on the development pull requests showed and what changed because of it (no rates). |
| [`validate_stdlib.py`](validate_stdlib.py), [`results/stdlib_validation.json`](results/stdlib_validation.json) | Engine validation on the standard library: recall on planted changes, false positives on behavior-preserving rewrites and on a function compared with itself. |
| [`hunt/`](hunt/README.md) | The adversarial hunt: 340 synthetic old/new pairs written to fool the checker, its verdicts, and the label corrections. |
| [`refactor_trial/`](refactor_trial/README.md) | A pre-registered lab trial on trusted code: AI agents refactor 60 held-out standard-library functions under the instruction that behavior must not change, Claim Check compares the versions, and reading-only AI reviewers judge the same diffs. Result: 1 of 108 claims contradicted (0.9%, 95% CI 0.2–5.1%); the reviewers approved all 108. |

## Decisions fixed before the run

The kill criteria in [`PLAN.md`](PLAN.md) decide what is published: if fewer than 40% of pilot pull
requests reach a verdict, only the funnel is published (KC1); if fewer than 70% of tier-A counterexamples survive blind adjudication, or maintainers reject 3 of the first 8 reported to them, no rate is published (KC2); if fewer than 8 adjudicated counterexamples turn up in merged tier-A pull requests, or review bots on those pull requests had already flagged half of them, Claim Check is presented as a feature of the holdout product rather than a product of its own (KC3). Counterexamples go to maintainers as "the claim
is contradicted on this input", with the repro script, never publicly before they can answer.
