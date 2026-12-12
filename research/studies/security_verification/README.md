# Security verification (path traversal)

Fixture, demo and saved results for the security track. The guide is
[`docs/SECURITY_VERIFICATION.md`](../../../docs/SECURITY_VERIFICATION.md); the code is `tq/security.py` and
`tq/lean/PathSafety.lean.inc`.

```sh
python research/studies/security_verification/run_demo.py --lean "$(command -v lean)" --output data/cache/security-check/demo-2
```

- `fixture/app/files.py`: eight file-reading functions with known ground truth (5 vulnerable, 3 safe) and one
  function outside the subset.
- `results/scan/`: first scan of the whole snapshot, with exploits, Lean-checked proofs and exploit theorems, and the
  proved fixes (`fixes.patch`).
- `results/rescan/`: after `--apply`; every modeled sink is proved.
- `results/summary.json`: scan 3 proved / 5 vulnerable / 1 unknown; rescan 8 / 0 / 1; Lean 4.19.0 checked both files.

Owned fixture only: not run on agent-written changes or production code.
