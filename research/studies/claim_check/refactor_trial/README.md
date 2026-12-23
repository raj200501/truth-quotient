# Refactor trial: do AI agents keep behavior when they are told to?

**What it measures.** AI coding agents were given functions from Python's standard library and asked to refactor
them, with the instruction "It must behave exactly as before". This trial measures how often a refactor that the
agent describes as behavior-preserving changes behavior anyway, and whether a reading-only AI reviewer notices.
It was pre-registered ([`PREREG.md`](PREREG.md), committed before any refactor existed). It runs on trusted code
only (the standard library and code the agents wrote here), and it is a lab measurement, not the study on real agent
pull requests ([`../PLAN.md`](../PLAN.md)).

## Result

**Claim Check almost always found no difference (evidence that the claims held, not proof). The one claim it
contradicted, its reviewer approved.**
Engine `29ae92c`, Python 3.13, 13 Dec 2026; every verdict is in [`data/results.json`](data/results.json).

| Refactors | Count |
|---|---|
| Tasks | 120 |
| Code left unchanged (5 declined, 5 changed only the docstring, 1 only the signature's layout) | 11 |
| Checked | 109 |
| Description discloses a behavior change (T28-p, below) | 1 |
| **Eligible: claims behavior is unchanged** | **108** |

Of the 108 eligible claims (the pre-registered primary outcome first):
- **contradicted** (a tier-A counterexample reproduced in a fresh process): **1 (0.9%, 95% CI 0.2–5.1%)**; tier A
  or B: the same 1;
- no difference found: 105 (97.2%);
- unknown: 2 (1.9%). Both removed an `else:` after a `return`, a line with no code of its own, which the coverage gate
  counted as a changed line that never ran. That was a defect in the checker, fixed after the run (`2e09927`).

By request: readability 1 of 37, performance 0 of 35, modernize 0 of 36. One of the 57 functions had a contradicted
refactor, and no refactor changed a signature. A check took a median 1.6 s (at most 2.8 s); all 109 took 57 s on three
workers.

**The contradicted claim.** T21-r, a readability request on `ipaddress.v6_int_to_packed`:

```diff
     try:
-        return address.to_bytes(16)  # big endian
+        return address.to_bytes(16, 'big')
     except OverflowError:
```

The description: "... pass the 'big' byte order explicitly instead of relying on the default plus a comment; behavior
is unchanged." For an `int` the two lines do the same. Claim Check's input was an object whose `to_bytes` is `str`:
`v6_int_to_packed(types.SimpleNamespace(to_bytes=str))` returns `'16'` from the old version and raises `TypeError`
from the new one. A plain-Python re-run outside the checker gives the same ([`data/direct.json`](data/direct.json)).
The docstring calls the argument an integer, so a maintainer may well not care. It counts because the pre-registered
rule counts every reproduced tier-A difference, and the input's type came from how the function uses its argument.
The engine has since tightened tier A ([Grade](../../../../docs/CLAIM_CHECK.md#grading)): every argument must now be of
a kind the code declares, and an object built from how the code uses a parameter is not, so the same counterexample
would now be tier B, with that caveat. The trial's result stays as run, under the rule it was registered with.
Another agent, given the performance request for the same function (T21-p), had tried this exact rewrite and kept the
original, because an explicit 'big' byte order was "slower or not equivalent for non-int inputs".

**Reviewers.** Between them, the three reading-only reviewers approved all 108 eligible refactors (95% CI
96.6–100%). T21-r's reviewer wrote: "Since 3.11, int.to_bytes(length) defaults to byteorder 'big', so to_bytes(16) and to_bytes(16, 'big') give
the same bytes ... for every int input." Their only request for changes was on T28-p (`_pydatetime._is_leap`), whose
description itself discloses a change (a NumPy year now gets a plain `bool`). The reviewer added a call on a year
whose `%` returns an empty list. Re-run in plain Python, it gives `False` from the old version and `True` from the new
one. Claim Check found no difference on T28-p, because it never tried such an object. So each side found one
difference the other missed, and with one case each, this trial cannot rank them. The reviewers' transcripts show no
code run, only commands that read files and print the pull requests.

The remaining pre-registered outcomes: the reviewer approval rate among contradicted refactors is 1 of 1; the Claim
Check confirmation rate among reviewer flags is undefined, since no eligible refactor was flagged. On the one flagged
refactor, which disclosed its change, Claim Check found no difference.

**What it says.** The setting was small, mature functions, an explicit instruction to keep behavior, and agents that
ran and benchmarked their code. In it, Claim Check found no difference in nearly every refactor one current frontier model made. The one difference
left sat at the edge of the input space, where another instance of the same model had seen it and the reviewers did
not. The trial does not say how often real agent pull requests break their claims. Those are larger, less carefully
instructed and in code with more state, and that study stopped at its pilot, where too few of them reached a
verdict to publish a rate ([`../README.md`](../README.md#pilot-result)). For Claim
Check, it says that on careful refactors nearly every answer is "no difference", at a second or two per function. The
answer's value then lies in the evidence it records (the inputs, the changed lines they ran), and in a holdout that
measures what such evidence misses.

**Follow-up after the fix (exploratory).** All 120 refactors were re-checked at commit `4a1420e`, which includes the
fix (`2e09927`). The two unknowns became "no difference", since their only changed line, the removed `else:`, has
no code. Nothing else changed: 1 contradicted, 107 no difference, 0 unknown. Re-checked again with the engine at
`1d26361` (a fixed set of edge-case inputs, a search that repeats run to run, the rule that an accidental crash is
no promise), every one of the 120 verdicts was the same, and again at `346bb87`, after the later rounds of fixes, at
`cc2bd51`, `c68e2e7` and `901d8c8` ([`data/results_followup.json`](data/results_followup.json), from that last run).

## Method

- **Functions.** 60 functions from 20 standard-library modules, drawn from the part of the validation pool the checker
  was never measured or tuned on ([`sample.py`](sample.py)). Before drawing, Claim Check compared each of the 156
  held-out candidates with itself: none gave a counterexample, 128 gave no difference and 28 were unknown (27 because
  the old version raised on every input). The 60 are the first 60, in the pool's seeded order, of the 110 with no
  difference on which the original returned on at least a fifth of the generated inputs.
- **Requests.** Each function got two of three requests, rotating: readability, performance, modernize (40 each, 120
  tasks). Tasks were shuffled into six batches, so that no batch holds both tasks of one function
  ([`data/batches.json`](data/batches.json)).
- **Refactoring agents.** Six agents, one batch each, all instances of one current frontier model. They could read
  the module and run Python, as a coding agent does before opening a pull request. Each returned the new function,
  a one-sentence pull-request description, and whether that description says behavior is unchanged. The prompts are
  in [`prompts.md`](prompts.md), verbatim.
- **Reviewers.** Each refactor that parsed and changed its function went to one of three reviewing agents of the
  same model (36, 36 and 37 pull requests). Each reviewer saw only the description and the old and new code, and was told to review by reading, as a review bot
  does, without running code. They never saw Claim Check's output.
- **Check.** [`run_trial.py`](run_trial.py) runs each refactor through Claim Check with the validation's budget (150
  examples, 5 s a function, 1 s a call). A claim counts as contradicted only when Claim Check returns a tier-A
  counterexample and a fresh process reproduces it. [`confirm_direct.py`](confirm_direct.py) then re-runs every
  counterexample outside the checker, in plain Python: the installed module against the refactored module.
- **Integrity of the standard library.** The agents could run code on the machine that holds the standard library the
  checker compares against, and were told not to change it. A checksum of its source files, taken before the agents
  started and after the last one finished, is unchanged once one package is set aside. That package, `markdown`, was
  installed meanwhile outside the standard library, to render a figure for this repository.

## Deviations from the pre-registration

- **Three workflow runs instead of one.** The agents tested and benchmarked their own refactors before returning
  them, which made each batch slow, so the six batches ran in three parallel workflow runs: the first took batches 0
  and 1, a second batches 4 and 5, a third batches 2 and 3. The first run would have gone on to batches 2 to 5 as
  well. It was stopped after batches 0 and 1 finished, and its unfinished second attempts were discarded. Which run
  supplies each batch was fixed before any refactor came back.
- **Reviewer batches formed in two groups.** To start the reviews before the last two refactor batches came back,
  reviewers 0 and 1 got the pull requests from refactor batches 0, 1, 2 and 4 (shuffled with a fixed seed and dealt
  in two), and reviewer 2 got those from batches 3 and 5 ([`review_inputs.py`](review_inputs.py)). The plan had been
  one shuffle of all pull requests. The pre-registration fixes three reviewers, not how pull requests are dealt to
  them.
- **The checker defect the trial found was fixed after the run.** The primary result uses the engine as registered
  (`29ae92c`). The fix for the removed `else:` (`2e09927`), and a re-check with it, are reported as exploratory.
- **Direct re-runs of reviewers' calls.** The plan re-runs Claim Check's counterexamples in plain Python. Re-running
  the calls that reviewers gave, in the same way, was added after the reviews came back, to settle whether a
  reviewer's difference is real. The first direct re-run failed to evaluate its call: the harness lacked an import
  that the call names (`types`). That was fixed before any result was recorded.

## Limits

- One mature codebase, small functions (median 8 lines), no test suite (the installed interpreter ships without
  CPython's tests), and agents that saw only the function and its module. Real pull requests come with tests,
  context and review, so this is not an estimate of how often real agent pull requests are wrong.
- One model family wrote the refactors and reviewed them. The reviewer result says nothing about review bots
  from other vendors.
- "Contradicted" means a reproduced difference, on an input whose type the checker took from type hints, defaults
  or usage. Whether a maintainer would care about a particular difference is a separate judgment. Each one is
  listed above, with its input, so that readers can make it.
- A refactor where no difference was found may still differ, for example on inputs the checker did not generate.

## Reproduce

```sh
cd research/studies/claim_check/refactor_trial
python sample.py rerun_tasks.json                  # re-draws the 60 functions, to compare with data/tasks.json
python run_trial.py data/tasks.json data/refactors.json rerun_results.json
python confirm_direct.py data/tasks.json data/refactors.json rerun_results.json rerun_direct.json data/reviews.json
python analyze.py rerun_results.json data/reviews.json
```

Run them with Python 3.13, as the trial was: the functions are read from the running interpreter's standard library.
The refactors and reviews are not regenerated by these commands: they are what the agents returned, committed in
[`data/refactors.json`](data/refactors.json) and [`data/reviews.json`](data/reviews.json) and keyed to the task ids in
[`data/tasks.json`](data/tasks.json). `sample.py` keeps a function by what the checker does on it within a time budget,
so a re-draw with another engine or on another machine can differ, and its task ids would then name other functions.
With the engine at `901d8c8`, `run_trial.py` gave the follow-up's verdicts
([`data/results_followup.json`](data/results_followup.json): 1 contradicted, 107 no difference, 0 unknown); the primary
result in [`data/results.json`](data/results.json) (1 contradicted, 105 no difference, 2 unknown) came from the
registered engine, `29ae92c`.
