# Claim Check: draft public thread

Do not post this until all of the following hold:
- **The second pilot has run.** Fill in `{PILOT2_VERDICTS}`, `{PILOT2_BAR}` and `{PILOT2_KC1}` in post 11, and keep
  version A or version B of its last lines.
- **Readers can run it.** The repository, or at least the Action, is public. Put its address in `{REPO_URL}`, and
  check that the install line works from a machine that is not ours.
- **The numbers belong to the engine you describe.** Posts 7–9 quote the validations published at commit `7eb0439`.
  The engine changes before the second pilot, and its validations are run again. Replace each number with the re-run
  value, update CLAIMS.md, and check that post 11's sentence "the validations were run again" is true.
- **Posts 6 and 12 still describe the released version.** Post 6 describes the sandbox at `7eb0439`, which unmerged
  work changes. Post 12 says the Action has not yet run on GitHub's own runners; change that line if it has.
- **Every counterexample in someone else's code has gone to its maintainer privately first.** Report it as "the
  claim is contradicted on this input", with the script.

Style: plain words, no superlatives. When you edit, keep the wording rules: say "counterexample" or "the claim is
contradicted"; mark every "no difference" as not proof; never word a result as a promise about the code; name no AI
model or AI company.

---

**1/**
Coding agents title pull requests "refactor" or "cleanup" and write "no behavior change". We built Claim Check
to test that sentence. It runs the old and the new version of each changed Python function on the same generated
inputs, in a sandbox, and compares what a caller would see.

**2/**
For each changed function it gives one of three answers:
- a counterexample: an input where the versions differ, with a one-file script that reproduces it
- "no difference found on N inputs": evidence, not proof
- "unknown", with the reason

It says the claim is contradicted on that input, not that the new code is wrong. Sometimes the new behavior is better.

**3/**
An example, from a demo pull request we wrote: six helpers "modernized" with no behavior change claimed. Claim Check
found a difference in five of them, four outright and one only on an edge-case input:
- `fromtimestamp` gives local time where `utcfromtimestamp` gave UTC
- `itertools.batched` yields tuples where slicing gave lists
- an added `lru_cache` hands every caller the same dict
- `\W` keeps "ß", which `[^a-z0-9]` dropped
- `fmean` raises on `[inf, -inf]`, where `sum/len` gave nan (an edge case, so graded lower)

A loop rewritten as `sum()`: no difference found on 400 inputs, which is evidence, not proof.

**4/**
How it searches. It builds inputs from type hints, defaults, call sites and constants in the code. Then it sweeps
boundaries, generates inputs aimed at the changed lines, repeats calls, and tries edge cases, with a fixed seed. A
second copy of the old version runs as a control: an input whose old result doesn't repeat is set aside, not
reported.

**5/**
What it compares: return values; exceptions, including whether an `except` clause still catches them; printed output;
exit status; changes to arguments, the instance and module state; and returned functions and context managers. A
difference is shrunk, re-run on three fresh copies, and written to a script that a fresh process runs. "No
difference" counts only if the inputs ran a changed line of each version.

**6/**
It runs the code under review, so each run is a separate process. As root, the run becomes the unprivileged `nobody`
user, with no network, no_new_privs and resource limits. Inside, an audit hook refuses file writes, sockets and
subprocesses. The hook alone is not the boundary; the operating-system layers are. Without root, the user and network
layers are skipped, and the report says so.

**7/**
Validation, on trusted code only. We took 80 standard-library functions (drawn at random, then screened to ones it
can run) and planted 318 single-point changes in them. It gave a reproduced counterexample for 242 (76.1%). Of the
281 whose changed line ran in an input it compared, it caught 242 (86.1%). Some planted changes cannot alter
behavior, so both are lower bounds. It gave no counterexample on any of 289 rewrites that preserve behavior (8 it
could not check), or on 160 functions compared with themselves (33 it could not check).

**8/**
Next, 340 old/new pairs written to fool it. This is not a held-out test, because earlier misses became fixes. Reading
the code corrected 11 labels. It then found 162 of 164 real differences. On the 176 pairs that behave the same, it
gave no top-grade counterexample, but 56 got a lower-grade flag with a caveat, so the comment folds those away. It
still misses a renamed environment variable and a SimpleQueue's contents.

**9/**
A pre-registered trial: six agents, all one model, refactored 60 small standard-library functions 120 times. They
were told to keep behavior. Of 108 refactors that claimed no change, Claim Check contradicted 1 (0.9%, 95% CI
0.2–5.1%), on an input outside the documented type. Three reading-only AI reviewers approved all 108. Their one
change request found a difference Claim Check missed. One case each way, so this ranks neither.

**10/**
Then real agent pull requests. Pilot 1 drew 60, with a fixed seed, from 1,895 public agent pull requests titled as
refactors, cleanups or optimizations; half of the 60 also say outright that behavior is unchanged. 19 of 60 reached
a verdict (31.7%). Our plan, set in advance, needed 24, so its reach criterion fired: we published the funnel and no
rate. The main blockers were packages it could only stand in for (15), no changed function (8), an old version that
raised on every input (6), async code (3) and changed signatures (3).

**11/**
Those 60 became a development set for changing the engine, and the validations were run again on the changed engine.
Pilot 2 drew a fresh 60, under a revised plan frozen before the run. {PILOT2_VERDICTS} of 60 reached a verdict,
against a bar of {PILOT2_BAR}, so the reach criterion {PILOT2_KC1}.

*Version A (it passed):* Next is the main sample. Each counterexample is adjudicated blind, and goes to the maintainer
privately first, before we publish any rate.

*Version B (it fired):* As before, we publish the funnel and no rate. What blocked the rest is in the write-up.

**12/**
Limits:
- Python only.
- Generated inputs can miss a rare case.
- Environment variables, files and the network are not inputs.
- The Action is tested on simulated pull-request events, not yet on GitHub's own runners.

The code, the method, every number and its limits: {REPO_URL}
