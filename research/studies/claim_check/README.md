# Claim Check study: are agents' "no behavior change" claims true?

**Status: stopped at the second pilot, 30 Dec 2026.** A fresh draw of 60 pull requests, run with the engine changed on
the first pilot's 60, reached a verdict on 20 (33.3%); the plan needed 24 (40%), so KC1 fires again: the funnel is
published, no rate of contradicted claims is, and the main sample is not run. The first pilot (22 Dec 2026) reached 19.
Blind adjudication of the second pilot's counterexamples confirmed 3 of 15 at tier A ([second pilot](#second-pilot)).
The engine is validated on trusted code ([`docs/CLAIM_CHECK.md`](../../../docs/CLAIM_CHECK.md)); before the first pilot
it was run once on the 8 development pull requests, for debugging only ([`dev_notes.md`](dev_notes.md)).

## Question

Among AI-agent pull requests that claim to preserve behavior ("refactor", "no functional changes",
"behavior unchanged"), how often is the claim contradicted by an input that the old version of a
changed function handled (it returned, or rejected the input with an error it raises on purpose) and on
which the new version does something else?

## Pilot result

One run, 22 Dec 2026, engine `4b5c912` from a clean checkout, Python 3.13.18, Hypothesis 6.173.2, dependencies installed
as the plan says, in the isolated sandbox. All 60 pull requests have a record. Counts:
[`results/pilot_summary.json`](results/pilot_summary.json), made by [`summarize.py`](summarize.py).

| Stage | All | Tier A claims (explicit statement) | Tier B claims |
|---|---|---|---|
| Drawn | 60 | 30 | 30 |
| Fetched | 59 | 30 | 29 |
| Has a changed function to check | 51 | 26 | 25 |
| At least one function compared | 21 | 8 | 13 |
| **Reaches a verdict (KC1)** | **19** | **6** | **13** |

The readings of the rule that `summarize.py` reports beside it do not change the result: 19 of the 51 with a function to
check (37.3%), 19 of 60 with 50 inputs instead of 200, 21 of 60 with any number of inputs and any lines.

**What stopped the other 41.** This breakdown was made after the run and is not in the plan. Each pull request is
counted once, under the most common outcome among its functions.

| Main blocker | Pull requests |
|---|---|
| Not comparable, with a stand-in for a missing package among the code it loads | 15 |
| No changed function to check | 8 |
| The old version raised on every generated input | 6 |
| Async functions, which the pilot's engine did not run (coroutine functions are run since) | 3 |
| The signature or the kind of method changed | 3 |
| Other | 3 |
| The checker failed or ran out of time | 2 |
| Repository no longer public | 1 |

- **The checker's own failures do not explain the result.** In one pull request 3 functions failed with too many open
  files, and in another the only function ran out of time. If both had reached a verdict, the count would be 21.
- **PyTorch could not be imported properly in the sandbox** in 6 pull requests, 4 of which reached no verdict. The
  check of widely used packages before the pilot (plan, revision 21) did not bring this up.
- **The cause, found afterwards** in an engineering run of the same 60 with the changed runner (plan, revision 23;
  it enters no number). That run gave the same funnel at every stage and the same function verdicts
  ([`results/pilot_rerun_summary.json`](results/pilot_rerun_summary.json)), so the runner defect fixed there cost
  no verdict. PyTorch, the packages built on it and ray load native libraries through ctypes when imported, and the
  checker's sandbox refused ctypes: those are the 6. Two other refusals stopped packages while they imported: no
  writable temporary folder (matplotlib, polars, datasets; 7 pull requests, 2 without a verdict) and no changes to
  environment variables (jax; 2, both with a verdict). The three together touch 5 of the 41 pull requests without a
  verdict, so lifting them would add at most 5 verdicts: 24 at best, the bar itself. (The sandbox has lifted them
  since, for packages being imported, where its operating-system layers are in force:
  [safety](../../../docs/CLAIM_CHECK.md#safety).)
- **Differences found are not findings yet.** `pilot_summary.json` counts pull requests with a counterexample, as part
  of the funnel. None has been adjudicated: nobody has checked whether the change was intended or stated. Those counts
  are not a rate of false claims and must not be quoted as one.

A better engine would need its validations run again, a revised plan and a fresh pilot draw: these 60 pull requests have
been seen.

## Second pilot

One run, 30 Dec 2026, under plan revision 24 ([`PLAN.md`](PLAN.md)): 60 pull requests no run had seen, drawn by
[`draw_pilot2.py`](draw_pilot2.py) from `main_order.txt`, none from a repository of the development set or of the first
pilot. The revision and the draw script were committed before the draw, and the draw
([`data/pilot2_ids.txt`](data/pilot2_ids.txt)) before any of its pull requests was fetched. Engine of commit `b8a6252`
(its engine code is `c5782d7`'s, changed on the first pilot's 60 as revision 24 lists) from a clean checkout, Python
3.13.18, Hypothesis 6.173.2, two pull requests at a time, dependencies installed as the plan says, in the isolated
sandbox. All 60 pull requests have a record. Counts: [`results/pilot2_summary.json`](results/pilot2_summary.json), made
by [`summarize.py`](summarize.py).

| Stage | All | Tier A claims (explicit statement) | Tier B claims |
|---|---|---|---|
| Drawn | 60 | 30 | 30 |
| Fetched | 60 | 30 | 30 |
| Has a changed function to check | 57 | 29 | 28 |
| At least one function compared | 26 | 12 | 14 |
| **Reaches a verdict (KC1)** | **20** | **9** | **11** |

**KC1 fires again: 20 of 60 (33.3%) reached a verdict, and the plan needed 24.** Of the readings `summarize.py` reports
beside it, three agree: 20 of the 57 with a function to check (35.1%), 20 of 60 with 50 inputs instead of 200, and 1 of
60 when every changed function must reach a verdict. One does not: counting a pull request with any number of compared
inputs and any share of its changed lines run, 26 of 60 (43.3%) would clear the bar. KC1 is the rule as written (200
inputs, 60% of the changed lines), so it fires; the 6 pull requests between the two readings compared fewer inputs or
ran fewer of their changed lines than it asks. 7 pull requests had packages installed on a guess; without every verdict whose run imported one, 19 of 60 reach a
verdict. So the funnel is published, no rate of contradicted claims is, and the main sample is not run. Against the
first pilot's 19 of 60 this is on other pull requests with a changed engine, so not like for like; the changes made on
the development set did not raise reach measurably on a fresh draw.

**Where the reach goes.** Of the 541 changed functions checked, 62 showed no difference, 47 a counterexample and 432
ended unknown (and 4 pull requests had 233 more past the cap of 25 functions each). The engine's reasons for the
unknowns: no input completed in both versions (169), the old version raised on every input (90), async (43), signature
changed (35), a constructor it could not build (28), changed lines that ran only in inputs set aside (20), the
sandbox's time limit (14) or the time budget (6), and other (27); 171 of the unknowns had a stand-in for a package that
was not installed. These are counted by function, by `summarize.py`, not by pull request as the first pilot's breakdown
was, by hand, after its run.

**Blind adjudication, as revision 24 set before the draw.** The 47 functions with a counterexample are 24 distinct
counterexamples (one cause counted once: 15 at tier A, 9 at tier B) in 12 pull requests. Each went, as a blind packet
(the pull request's title and description, the old and new code, the input and both outcomes;
[`adjudication.md`](adjudication.md)), to two automated reviewers, and to a third where their confirmations differed
(one packet). A counterexample is confirmed when its input fits the function's evident purpose (borderline does not
count) and its change is neither stated nor plainly required by the pull request's stated purpose. Counts:
[`results/pilot2_adjudication.json`](results/pilot2_adjudication.json), from `adjudicate.py tally --counts`.

| Evidence tier | Distinct counterexamples | Confirmed | 95% interval (Clopper-Pearson) |
|---|---|---|---|
| A | 15 | 3 (20.0%) | 4.3%–48.1% |
| B | 9 | 2 (22.2%) | 2.8%–60.0% |
| All | 24 | 5 (20.8%) | 7.1%–42.2% |

- **This is the pilot's estimate of KC2's quantity, not KC2**, which is measured on the main sample, and it is far below
  KC2's 70%. As the engine stands, most tier-A counterexamples in real agent pull requests are real differences but not
  contradicted claims. Of the 12 tier-A counterexamples not confirmed, the reviewers found 5 to be changes the pull
  request states (a "refactor" whose description also announces a fix or a new default, say), 5 to come from inputs that
  do not fit the function's purpose (no, or borderline: `None` for every argument of a constructor, a placeholder
  string), and 2 both.
- The first two reviewers agreed on 23 of 24 confirmations (Cohen's kappa 0.88; 0.87 on fit, 0.92 on stated). Two
  reviewers of one kind agreeing is not accuracy: the person check of the fixed 20% subset (5 packets) is the founders'
  to do before any counterexample goes to a maintainer, and no counterexample has gone to one.
- The dry run on the development set (an earlier engine) confirmed 7 of 18 at tier A. The stricter tier-A rule written
  after it did not bring the share near 70% on fresh pull requests.

**What it says to build next, in order.** Precision first: the grade that fails a check must hold up under review, and
12 of these 15 did not. Half of that is inputs (build arguments from the types and uses the code shows, not `None` or
placeholder strings where an object is expected), half is changes the pull request discloses (read the description for
stated changes and grade them as disclosed, not contradicted). Then reach: the largest blockers are still code that does
not run in both versions on the generated inputs (169 functions), often for want of a package, and old versions that
raise on every input (90). Neither is started. Any change needs a new revision, the validations run again and a fresh
draw: the 120 pull requests of both pilots have now been seen.

## Files

| File | What |
|---|---|
| [`PLAN.md`](PLAN.md) | The analysis plan: frame, outcomes, estimands, blind adjudication, kill criteria. Had KC1 passed in a pilot, it would have become `PREREG.md`, frozen, in a commit made before any main-sample pull request was run; KC1 fired in both, so it never did. |
| [`claims.py`](claims.py), [`frame_aidev.py`](frame_aidev.py) | Which AIDev pull requests claim unchanged behavior (frame rules version 2): 1,895 pull requests in 654 repositories, 193 with an explicit statement in the description (tier A). |
| [`data/`](data/) | The frame summary and the fixed draws: 8 development pull requests (never in a reported number), the first pilot's 60 and the main order (disjoint from each other), and the second pilot's 60 (`pilot2_ids.txt`), drawn from the main order by [`draw_pilot2.py`](draw_pilot2.py). |
| [`run_aidev.py`](run_aidev.py) | Fetches each pull request with git, installs the dependencies its repository declares at the base commit (named requirements, from wheels only, so no package's build code runs outside the sandbox; as a user id nothing else uses, with no credentials in its environment; plan revision 20; since the pilot, into one folder for each pull request, plan revision 23; since the pilot too, also the `install_requires` that `setup.py` or `setup.cfg` give, read without running them, each requirement checked with packaging's parser as pip does, and packages the changed non-test files import without declaring them when their project is one of the 8,000 most downloaded on PyPI, the same guess the Action makes: never an optional import or a module the code probes for, a name the repository's own folders or modules have, a project the repository declares (in a declaration file of any folder, or pinned in any other text file), what a declared project that did not install needs (from PyPI's metadata, two levels deep), or anything when a declaration or that metadata cannot be read in full; `tq/claimcheck/deps.py`), and runs the engine on it with those packages imported only inside the sandbox. Since an engineering run of the pilot's pull requests filled 18 GB of disk with one install, each install is capped at 10 GiB on disk, pip's temporary folders included and with no pip cache (past it pip's process group is killed, the folder removed and nothing installed: status `too_large`), and starts only once the disk has 12 GiB free (else, after an hour, `no_room`). A pip install that itself names torch, torchvision or torchaudio (in its requirements, the `-r` files it names, or the project's `pyproject.toml`, `setup.cfg` or `setup.py`) gets PyTorch's index of builds for the CPU alone as an extra index (`--torch-index cpu`, the default; `pypi` turns it off), so torch comes as one wheel of 223 MB instead of the build for GPUs with its CUDA libraries (29 wheels, 3.1 GB), which does not load in the sandbox's 2 GiB of address space; no other install gets it (not the engine's own environment, not a project that gets torch only through another package, not one where an index was configured: the record then says why, `torch_index_configured`); pip still takes each project's newest version from either index, and an install goes on without the extra index when it does not answer. Installs run one at a time, under a lock (`lock_wait_seconds`; the pull request's clock stops while it waits), and two pull requests run at once by default (`--workers 2`, recorded in `made_with.workers`). Every record and every function's result keep the machine's load averages at their start and end (`load_average`), and each function's result keeps the seconds of its sandboxed search (`job_seconds`) and of loading both versions' modules (`load_seconds`), bookkeeping that changes no limit or verdict. The runner refuses to start when it cannot name the engine's commit or the engine's files differ from it, unless given `--unversioned` (recorded as `made_with.unversioned_allowed`). Each record keeps the install's status, its largest size on disk, the URL each installed wheel came from and, per function, which packages ran for real and which packages installed on a guess its search and repro runs imported (`guessed_imports`); since such a package comes at its newest version, a counterexample that imported one is graded at most tier B, with a caveat that names it, and a "no difference" result that imported one keeps its verdict with a note. Tested on an owned fixture (`tests/test_pilot_runner.py`) and run on both pilots; the main sample is not run (KC1). |
| [`summarize.py`](summarize.py) | Turns the runner's records into the funnel and the pilot's reach rule (KC1), and counts how much of the reach comes from pull requests for which the runner installed packages on a guess (`installed_on_a_guess`): beside those counts, KC1 computed as written and again without every function verdict whose runs imported a package installed on a guess (or whose record cannot say, as in records made before the runner kept `guessed_imports`), and the counterexamples of each tier with and without them; and the counterexamples by tier, as functions with one and as distinct counterexamples (one per call and pair of outcomes in a pull request, at the strongest tier of the functions it stands for, as the blind adjudication's packets count them). KC1's decision stays the one computed as written. Its output is counts only and can be committed; the records and repro scripts embed the projects' code and stay outside the repository. |
| [`results/pilot_summary.json`](results/pilot_summary.json) | The first pilot's counts, from `summarize.py`. |
| [`compare_runs.py`](compare_runs.py) | Writes compact verdict files for repeat runs of the standard-library validation and the hunt, and compares two runs, full or compact. |
| [`compare_pilots.py`](compare_pilots.py) | Compares two runs of the runner over the same pull requests: functions matched by file and qualified name, each compared on its status, tier and verdict as `summarize.py` counts it; it refuses runs over different pull requests unless told to compare the common ones. Its output holds ids and counts only unless `--names` is given. |
| [`results/pilot_rerun_summary.json`](results/pilot_rerun_summary.json) | The same counts for the engineering run of the same 60 pull requests with the changed runner (plan revision 23); they enter no number. |
| [`draw_pilot2.py`](draw_pilot2.py), [`data/pilot2_ids.txt`](data/pilot2_ids.txt) | The second pilot's draw (plan revision 24): 60 pull requests no run had seen, taken by a fixed rule from `main_order.txt`; the rule and the script were committed before the draw, and the draw before any of its pull requests was fetched. |
| [`results/pilot2_summary.json`](results/pilot2_summary.json) | The second pilot's counts, from `summarize.py`. |
| [`results/pilot2_adjudication.json`](results/pilot2_adjudication.json) | The blind adjudication of the second pilot's counterexamples: counts, shares and 95% intervals from `adjudicate.py tally --counts`, with no packet ids. |
| [`adjudicate.py`](adjudicate.py), [`adjudication.md`](adjudication.md) | The plan's blind adjudication. `packets` writes one blind packet for each distinct counterexample of a pull request (either evidence tier; functions whose counterexamples have the same call and the same outcomes share one, so one cause counts once) from the runner's records: the pull request's title and description with the agent's name, bot accounts, signature lines, co-author trailers and links to agent sessions removed; the function's old and new code, fetched with git as `run_aidev.py` fetches it (for a module that fails to load, its module-level statements); the input as run; and both outcomes in plain words. Beside them goes a private key the reviewers never see (packet id to pull request, function and every function the packet stands for, evidence tier, caveats, claim type, merged). `tally` decides each packet from the reviewers' answers (confirmed: the input fits the function's evident purpose and the change is not stated; a third reviewer where the first two's confirmations differ) and prints the confirmed share per evidence tier for KC2, by claim type and by merged, the packets still open, agreement with Cohen's kappa, and the fixed 20% subset a person checks. `adjudication.md` is the reviewers' fixed instructions and says where they make the plan concrete. Tested on owned fixtures (`tests/test_adjudicate.py`); packets and keys embed the projects' code and stay outside the repository. |
| [`dev_notes.md`](dev_notes.md) | What the one run on the development pull requests showed and what changed because of it (no rates). |
| [`validate_stdlib.py`](validate_stdlib.py), [`results/stdlib_validation.json`](results/stdlib_validation.json) | Engine validation on the standard library: recall on planted changes, false positives on behavior-preserving rewrites and on a function compared with itself. |
| [`hunt/`](hunt/README.md) | The adversarial hunt: 340 synthetic old/new pairs written to fool the checker, its verdicts, and the label corrections. |
| [`refactor_trial/`](refactor_trial/README.md) | A pre-registered lab trial on trusted code: AI agents refactor 60 held-out standard-library functions under the instruction that behavior must not change, Claim Check compares the versions, and reading-only AI reviewers judge the same diffs. Result: 1 of 108 claims contradicted (0.9%, 95% CI 0.2–5.1%); the reviewers approved all 108. |

## Decisions fixed before the run

The kill criteria in [`PLAN.md`](PLAN.md) decide what is published: if fewer than 40% of pilot pull
requests reach a verdict, only the funnel is published (KC1); if fewer than 70% of tier-A counterexamples survive blind adjudication, or maintainers reject 3 of the first 8 reported to them, no rate is published (KC2); if fewer than 8 adjudicated counterexamples turn up in merged tier-A pull requests, or review bots on those pull requests had already flagged half of them, Claim Check is presented as a feature of the holdout product rather than a product of its own (KC3). Counterexamples go to maintainers as "the claim
is contradicted on this input", with the repro script, never publicly before they can answer.
