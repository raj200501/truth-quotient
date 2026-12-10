# D9 review protocol note

How the blind reviews were actually collected, recorded as it happened. Times are UTC on 2026-12-10. The design,
prompt and case files are fixed by `D9_PREREGISTRATION.md`.

- 01:54: three jobs started reviewers for batches 0-10, 11-20 and 21-30 (two reviewers at a time each).
- 02:19-02:25: to finish sooner, the remaining batches were spread over 14 jobs. The 18 tail batches
  (5-10, 15-20, 25-30) started between 02:19:46 and 02:21 in nine new jobs (the independent check found batch 5's
  start at 02:19:46; this note first said 02:20-02:21). Each original job was stopped right after
  its first two batches finished (batches 0, 1, 11, 12, 21, 22 complete). The reviewers it had just started
  (batches 2 and 3; 13 and 14; 23 and 24) were stopped before writing any file (checked: no b02/b03/b13/b14/b23/b24
  files existed), and those batches, plus batch 4, restarted with fresh reviewers in new jobs.
- The plan at this point: every batch reviewed in full by exactly one reviewer, with the same prompt (same script
  file). The design, prompt and batch contents are unchanged. (Superseded below: when the usage limit hit, 20 batches
  had only their first half written, so those batches are split between a first-round and a re-review reviewer.)
- Validity check at 02:25 on the 12 finished files: 298 cases, all p_resolved numeric in [0, 1].
- About 02:40 a usage limit stopped every reviewer still running. 32 files had been written (798 cases, all valid
  when checked without the answer key: each case once, p_resolved numeric in [0, 1]). 30 half-batches (742 cases) had no file.
- 03:01 (after the limit lifted): the registered re-review round. Following the pre-registration's missing-review rule
  ("a missing case ... is re-reviewed once by a fresh reviewer with the same prompt"), 15 fresh reviewers each scored two of
  the 30 missing half-batches (49-50 cases, the same size as a first-round reviewer), with the first-round prompt text
  unchanged apart from the file list and output paths. Outputs are rr_<half>.json. The 798 first-round reviews are kept as
  they are; no case was reviewed twice. Run over 8 jobs (2 reviewers each, one with 1).
  - Disclosed after the independent check (`audits/D9_verify.md`, validity problem 2): pairing two half-batches from
    different batches broke the registered rule that no batch holds two runs of the same task. For 10 of the 15
    re-review reviewers the two halves shared tasks: 194 same-task pairs on 100 tasks, so 388 cases (25% of all) were
    scored by a reviewer who also saw another system's run on the same issue. This was an error in assigning the
    re-review round, not a planned change. The check detected no effect on discrimination (same-reviewer pair
    concordance 0.75 vs 0.71 for different reviewers), and dropping the affected tasks would leave 10 of 110.
  - The re-review round's scores run about 2 points higher than the first round's at equal outcome, with the same
    discrimination (validity problem 3).
- 03:37: the re-review round finished. Validity check without the answer key: 62 files, 1,540 cases, each
  case exactly once (798 first-round, 742 re-review), every p_resolved numeric in [0, 1], no unknown or misfiled ids. No
  case needed the registered drop rule.
- Then judge_ranking.py (md5 3be29ee7a54d3e3d7c9cf43793246a71, unchanged since it was frozen) was run. The first
  invocation, without --final, was refused by the script's run guard, as designed once any rr_ file exists; it wrote only
  a case-id validation summary and no scores. It was rerun with --final, which marks the single re-review round as done.
  That run scored all 1,540 reviews once against the answer key; the drop rule dropped no task (110 available). Its output
  is results/judge_ranking.json. No analysis was run before it. It was rerun once, at 03:41, only to add item 5 (next
  entry).
- 03:41: registered item 5 (H1 without systems built on the reviewer's own model family, and that family's calibration
  gap) had been skipped in that run, because the `$REVIEWER_FAMILY` environment variable was not set. The same script
  (md5 unchanged) was rerun once with `--final`, the variable set and `--rerun-reason` (logged in the result's
  `changes_after_test`), on the same reviews, key and seeds. Every field of results/judge_ranking.json other than
  `reviewer_family`, `changes_after_test`, `protocol_log`, `protocol_log_history` and `runtime` is identical between the
  two runs; H1-H3 did not change. As registered, the family is not named in the repository, and item 5's counts are kept
  outside it; the result file now holds the verdict only (last entry).
- Independent verification (`audits/D9_verify.md`): an independent re-implementation from the pre-registration
  reproduced every number; H1 fails, H2 and H3 hold. It also found that leftover harness text in the issue section
  (from D5's case builder) let reviewers tell swelike-py runs from CLI-agent runs (validity problem 1). Its may-claim
  and may-not-claim lists govern every D9 statement in the repository.
- Later on 2026-12-10, after every run above (release hygiene, no output change): only the default paths in
  `judge_ranking.py` (`KEY`, `SCRATCH`) and `make_judge_cases.py` (`KEY`) were changed to the repository's usual
  `$TQ_SCRATCH` default. Nothing else in either file changed at that step, and no result was regenerated. The md5 of
  `judge_ranking.py` recorded above and in `results/judge_ranking.json` (`3be29ee7…`) is of the file as run, before the
  changes described in this entry. For the public release the as-run md5 of `make_judge_cases.py`, whose only change
  was that default path, was withheld from `results/judge_ranking.json`, as were those of three other scripts changed
  the same way (`grader_ranking.py` and `analyze_oversight.py` in `results/grader_ranking.json`, and E's
  `validate_annotations.py` in `results/redteam_checks.json`). A rerun needs `JUDGE9_KEY` set,
  as before. Then, for the public release (no result recomputed): item 5's whole-point values (H1 without the family,
  with its interval, and the family-minus-others calibration gap) were removed from `results/judge_ranking.json`,
  because together with the per-system tables they could identify the family. `judge_ranking.py` now writes only
  the verdict, and its item-5 note says so, in the script and in the result file; its check that the detail file
  stays outside the repository now compares resolved paths and stops the run (it was an assert). The verdict (H1 fails without the
  family) is unchanged; the values stay in the detail file outside the repository.
