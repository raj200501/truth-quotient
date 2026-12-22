# Security verification (path traversal)

Fixture, demo and saved results for the security track. The guide is
[`docs/SECURITY_VERIFICATION.md`](../../../docs/SECURITY_VERIFICATION.md); the code is `tq/security.py` and
`tq/lean/PathSafety.lean.inc`.

```sh
python research/studies/security_verification/run_demo.py --lean "$(command -v lean)" --output data/cache/security-check/demo-2
```

The demo copies the fixture into a new Git repository under `--output`, scans it, applies the proved fixes and scans
again. The scan runs the fixture's functions in the same process after checking them against the modeled subset (see
Safety in the guide); the demo runs only this repository's own fixture.

- `fixture/app/files.py`: eight file-reading functions with known ground truth (5 vulnerable, 3 safe) and one
  function outside the subset. It is vulnerable on purpose: do not import, run or deploy it.
- `results/scan/`: first scan of the whole snapshot, with exploits, Lean-checked proofs and exploit theorems, and the
  proved fixes (`fixes.patch`).
- `results/rescan/`: after `--apply`; every modeled sink is proved.
- `results/summary.json`: scan 3 proved / 5 vulnerable / 1 unknown; rescan 8 / 0 / 1; Lean 4.19.0 checked both files.

The saved results were regenerated with Lean 4.19.0 on 22 Dec 2026, after the review fixes listed in the guide. The
counts, `Proof.lean` and `lean-check.log` are the same as before those fixes. What changed: the fixes in `fixes.patch`
now resolve the base directory too (`os.path.realpath(UPLOADS)`), the reports name the lexical POSIX path model and
the excluded output directory, and each function row gives `compared_runs`, the bounded runs that reached `open()`
and were compared with the model (from 240 to 1,405 of the 1,405 runs, depending on the function).

Owned fixture only: not run on agent-written changes or production code.
