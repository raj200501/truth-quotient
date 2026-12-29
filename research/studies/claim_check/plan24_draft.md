<!-- Status: draft, not in force. PLAN.md stays at revision 23 until this draft is completed and committed into it,
before the second pilot's draw is run. Since this draft was written, the final engine round changed grading as well
(tier A needs the old version to have accepted the input and every argument's kind to be declared by the code, with a
dropped deliberate check kept at tier A; garbage-collection output in plain calls; whole-stream printed output; shared
load failures reported as unknown; ordinary inputs shown; the PyTorch index used only for torch packages). So the
header's "no rule for grading changed" must become a list of those rules, and {ENGINE} the commit that is measured.
draw_pilot2.py (next to data/) makes the draw; run it only after the revision is committed. -->

<!-- Draft of PLAN.md revision 24. Placeholders in {BRACES}. Goes after revision 23's block; the header line changes too. -->

HEADER (replace the first italic paragraph's first sentence):
*Draft begun 13 Dec 2026; revision 24 of {DATE}. The first pilot fired KC1 (revision 22). Revision 24 measures
KC1 again on a second pilot of pull requests no run has seen, with the engine changed in between; the rule, the
engine and the draw are each committed before the next step uses them.*

*Revision 24, {DATE}, before a second pilot (no rule for grading changed; KC1, KC2 and KC3 unchanged):*
- *After the study stopped, the 60 pilot pull requests became a development set: the engine was changed to reach
  more of them, and these changes enter no number of the study. Changes, each reviewed adversarially on code
  written for the purpose ([`docs/CLAIM_CHECK.md`](../../../docs/CLAIM_CHECK.md)):*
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
    compared; the code under test no longer sees the checker's temporary-folder variables; output past 64 MiB ends
    the run as unknown; a few more system calls are refused. {SANDBOX_EXTRA or drop}*
  - *`async def` functions run on an event loop, as a program awaiting them would, instead of being refused.*
  - *Inputs: concrete paths, a read-only sample folder for path-like parameters, keys of dictionaries the body
    reads, keyword-only dataclass fields, regular-expression-shaped strings, one level of use through helpers;
    objects built from how the body uses a parameter whose type comes from a package that is not installed.*
  - *Runner procedure (not the engine): an install whose folder, with pip's temporary files, grows past 10 GiB is
    stopped and the pull request runs with nothing installed (status `too_large`); an install starts only when the
    disk has 12 GiB free, waiting up to an hour (else status `no_room`); torch, torchvision and torchaudio come from
    PyTorch's CPU-only index {TORCH_INDEX_RULE}, because their build for GPUs cannot load within the 2 GiB of address
    space each sandbox run gets (the CPU build loads in about 3 seconds); when a declared project fails to install,
    the guess reads that project's published requirements from PyPI's JSON metadata (two levels, at most 40
    fetches; if any fetch fails nothing is guessed); every text file of the copy up to 1 MB is read for version
    pins, which count as declared. {TIME_RULE or drop}*
- *The three validations were run again on the changed engine (commit {ENGINE}): {VALIDATION_RESULTS}. On the
  development set the changed engine reaches {DEV_N} of 60 pull requests (the pilot reached 19). That number is
  engineering only: the changes were made to fix what these 60 showed, so it overstates what a fresh draw would
  give.*
- *Second pilot. [`draw_pilot2.py`](draw_pilot2.py) walks `main_order.txt` from the top and takes a pull request
  when its repository is not in the development set, not in the first pilot and not already taken, until 30 of
  tier A and 30 of tier B are taken, and writes [`data/pilot2_ids.txt`](data/pilot2_ids.txt). Nothing in the draw
  is random: the order was fixed when the frame was drawn. This revision, the draw script and the engine are
  committed before the draw is made, and the draw is committed before any of its pull requests is fetched.*
- *The second pilot runs once, with the engine of the commit that adds `pilot2_ids.txt`, Python 3.13.18 and
  Hypothesis 6.173.2, two pull requests at a time. KC1 is applied exactly as to the first pilot: below 24 of the
  60, the funnel is published, no rate is, and the study stops. The engine is not changed between the draw and the
  end of the run; a defect of the runner that stops it (not one of the engine) is fixed, recorded here, and the
  affected pull requests run again.*
- *If KC1 passes, the main sample is `main_order.txt` in its order without the second pilot's pull requests and
  without every pull request from a repository of the development set or of the first pilot, whose code the
  engine was changed while looking at. Everything after (adjudication, KC2, KC3, reports to maintainers) is as
  written.*
