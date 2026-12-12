# Security track: find or disprove path traversal with Lean-checked results

*Research prototype, added 12 Dec 2026. It reuses the Lean verification track's loop (Merkle snapshot → affected
functions → obligations → Lean → change added to the worktree), with a stated safety property in place of a reference
implementation. Not run on agent-written changes or production code, and not summarised in RESULTS.md.*

## The loop

| Step | Optimization track (`tq verify-change`) | Security track (`tq security-check`) |
|---|---|---|
| Snapshot | Merkle diff of the baseline commit and the worktree | Same with `--base`; without it, the whole snapshot (a new codebase) |
| Functions | Changed and affected sort/take functions | Functions containing `open(...)`, in changed and affected files |
| Specification | The baseline is the reference: prove the candidate equivalent | A safety property: the file `open` reaches lies under the function's base directory |
| Search | Falsify conditions on small inputs | Run the extracted function on 1,560 bounded inputs; an input that opens a file outside the base is an exploit |
| Lean | Conditional equivalence and an operation minimum | A containment theorem under the code's own guards, or a theorem that the exploit input passes the guards and escapes |
| Back to the worktree | `Guard.py`, with fallback to the reference | A guarded fix, re-analysed and proved before it is offered; `--apply` writes it |

```sh
tq security-check --worktree /path/to/checkout                 # whole snapshot
tq security-check --worktree /path/to/checkout --base HEAD~1    # changed and affected files only
tq security-check --worktree /path/to/checkout --apply          # write proved fixes into the worktree
python research/studies/security_verification/run_demo.py --lean "$(command -v lean)"
```

Exit 1 if any exploit was found, 2 if anything is unknown (or Lean did not check the file), 0 if every modeled sink
was proved. Artifacts go to `data/cache/security-check/latest/`: `report.txt`, `report.json`, `Proof.lean`,
`lean-check.log` and `fixes.patch` (one combined diff per file).

## Each sink gets one of three results

- **Proved.** Lean checks `Contained base (normalize (evalVal j v base u))` for every untrusted input `u`, taking the
  code's modeled guards as hypotheses. With a base parameter the theorem holds for every clean absolute base. Three
  proof rules exist ([`tq/lean/PathSafety.lean.inc`](../tq/lean/PathSafety.lean.inc)):
  - `safe_of_notAbs_noDotDot`: `os.path.join` with checks that the input is relative and has no `..` segment;
  - `safe_of_noDotDot_concat`: `base + "/" + name` (or an f-string) with a `..` check. A leading `/` only adds an
    empty segment;
  - `safe_of_sepPrefix_norm`: a separator-aware prefix check, `startswith(base + os.sep)` or
    `startswith(os.path.join(base, ""))`, on the *normalized* path.
- **Vulnerable.** Executing the extracted function on bounded inputs opened a file outside the base. Lean also checks,
  by `decide`, that this input passes every modeled guard and that the model's opened path leaves the base.
- **Unknown.** The function is outside the subset (loops, other calls, several `open`s, unmodeled arguments), the model
  and execution disagree, or neither a proof rule nor a bounded counterexample applies. Unknown never means safe.

Guards the reader cannot model (for example `len(name) > 64`) are dropped from the proof's hypotheses and listed in
the report. Dropping a hypothesis can only weaken what a proof assumes, and exploits always come from running the real
code with all of its guards.

## What the fixture shows

The [saved demo run](../research/studies/security_verification/results/) scans
[`fixture/app/files.py`](../research/studies/security_verification/fixture/app/files.py): 3 proved, 5 vulnerable, 1
unknown. All 5 fixes were proved, applied and rescanned: 8 proved, 0 vulnerable, 1 unknown (a loop). The exploits
include three common mistakes:

| Code | Exploit found by execution |
|---|---|
| `full = realpath(join(root, name)); if not full.startswith(root): raise` | `name='../data2'` opens `/srv/data2`: a sibling directory shares the string prefix |
| `path = join(UPLOADS, name); if not path.startswith(join(UPLOADS, "")): raise` | `name='..'`: the check runs on the unnormalized path |
| `if ".." in name: raise` then `open(os.path.join(UPLOADS, name))` | `name='/.'` opens `/`: `os.path.join` discards the base for an absolute input |

## Trusted boundary

Lean proves theorems about a segment-list model of paths. The following are trusted, not proved:

- the AST reader, and the correspondence between `os.path.join`, `normpath`, `realpath`, `str.startswith` and the
  model. A differential run on every bounded input compares the model's opened path and guard decisions with the
  executed code, and any disagreement makes the result unknown;
- that the OS opens the lexical normalization of the path. Symlinks, hard links, mounts, case-insensitive file
  systems and time-of-check/time-of-use races are outside the model. The proposed fix uses `realpath`, which also
  resolves symlinks at check time, but the model treats it as `normpath`;
- that a base parameter is a clean absolute path. A constant base is checked;
- coverage: only `open()` sinks and only path containment. Other vulnerability classes and whole-application security
  are not assessed, and the report always says so.

The fix re-prints nothing outside the sink statement: it inserts a three-line guard and renames the argument, and the
edited text must parse to exactly the function that was proved.

## Extending it

A new vulnerability class needs four parts: a property in Lean, the reader's lowering of the relevant Python into the
model, proof rules for the guards people write, and a bounded input generator that can reach the bug. Classes with
small models suit this best: injection where the question is whether a parameterizing call or sanitizer runs first,
an authorization check before every write, bounds and arithmetic in parsers, and constant-time comparison. The main
cost is the reader. Most real functions will be unknown until it covers loops, helper calls and framework entry
points.
