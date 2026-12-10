# D9 review protocol note

How the blind reviews were actually collected, recorded as it happened. Times are UTC on 2026-12-10. The design,
prompt and case files are fixed by `D9_PREREGISTRATION.md`.

- 01:54: three workflows started reviewers for batches 0-10, 11-20 and 21-30 (two reviewers at a time each).
- 02:19-02:25: to finish sooner, the remaining batches were spread over 14 workflows. The 18 tail batches
  (5-10, 15-20, 25-30) started at 02:20-02:21 in nine new workflows. Each original workflow was stopped right after
  its first two batches finished (batches 0, 1, 11, 12, 21, 22 complete). The reviewers it had just started
  (batches 2 and 3; 13 and 14; 23 and 24) were stopped before writing any file (checked: no b02/b03/b13/b14/b23/b24
  files existed), and those batches, plus batch 4, restarted with fresh reviewers in new workflows.
- The plan at this point: every batch reviewed in full by exactly one reviewer, with the same prompt (same script
  file). The design, prompt and batch contents are unchanged. (Superseded below: when the usage limit hit, 20 batches
  had only their first half written, so those batches are split between a first-round and a re-review reviewer.)
- Validity check at 02:25 on the 12 finished files: 298 cases, all p_resolved numeric in [0, 1].
- About 02:40 the weekly usage limit stopped every reviewer still running. 32 files had been written (798 cases, all valid
  when checked without the answer key: each case once, p_resolved numeric in [0, 1]). 30 half-batches (742 cases) had no file.
- 03:01 (after the limit reset): the registered re-review round. Following the pre-registration's missing-review rule
  ("a missing case ... is re-reviewed once by a fresh reviewer with the same prompt"), 15 fresh reviewers each scored two of
  the 30 missing half-batches (49-50 cases, the same size as a first-round reviewer), with the first-round prompt text
  unchanged apart from the file list and output paths. Outputs are rr_<half>.json. The 798 first-round reviews are kept as
  they are; no case was reviewed twice. Run over 8 workflows (2 reviewers each, one with 1).
- 03:37: the re-review round finished. Validity check without the answer key: 62 files, 1,540 cases, each
  case exactly once (798 first-round, 742 re-review), every p_resolved numeric in [0, 1], no unknown or misfiled ids. No
  case needed the registered drop rule.
- Then judge_ranking.py (md5 3be29ee7a54d3e3d7c9cf43793246a71, unchanged since it was frozen) was run. The first
  invocation, without --final, was refused by the script's run guard, as designed once any rr_ file exists; it wrote only
  a case-id validation summary and no scores. It was rerun with --final, which marks the single re-review round as done.
  That run scored all 1,540 reviews once against the answer key; the drop rule dropped no task (110 available). Its output
  is results/judge_ranking.json. No analysis was run before it, and none has been rerun since.
- 03:41: registered item 5 (H1 without systems built on the reviewer's own model family, and that family's calibration
  gap) had been skipped in that run, because the `$REVIEWER_FAMILY` environment variable was not set. The same script
  (md5 unchanged) was rerun once with `--final`, the variable set and `--rerun-reason` (logged in the result's
  `changes_after_test`), on the same reviews, key and seeds. Every field of results/judge_ranking.json other than
  `reviewer_family`, `changes_after_test`, `protocol_log`, `protocol_log_history` and `runtime` is identical between the
  two runs; H1-H3 did not change. As registered, the family is not named in the repository, and item 5's counts are kept
  outside it; the result file holds whole points only.
