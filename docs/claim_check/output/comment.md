### Claim Check: the claim "refactor: modernize helpers (no behavior change)" is contradicted

4 of 6 changed function(s) behave differently from the version they replace, on inputs the old version handled (tier A: inputs it accepted or its own check rejected, every argument of a kind the code declares).

| Function | Call | Before | After | Evidence |
|---|---|---|---|---|
| `shop/batching.py::chunk` | `chunk([1], 1)`<br>smallest: `chunk([-1], 1)` | `[[1]]` | `[(1,)]` | tier A |
| `shop/client.py::default_headers` | `result = default_headers(); result[<probe>] = <probe>; default_headers() # the second call differs` | `{'Accept': 'application/json', 'User-Agent': 'shop/2.3'}` | `{'Accept': 'application/json', 'User-Agent': 'shop/2.3', <probe>: <probe>}` | tier A |
| `shop/text.py::slugify` | `slugify('ß')` | `''` | `'ß'` | tier A |
| `shop/timeutil.py::to_utc_iso` | `to_utc_iso(1.5)`<br>smallest: `to_utc_iso(0.0)` | `'1970-01-01T00:00:01.500000'` | `'1969-12-31T20:30:01.500000'` | tier A |

Each row reproduced in fresh processes. Repro scripts (standard library only; exit status 1 when the versions differ): output/repro/. A repro script runs the pull request's code with no sandbox, as whoever runs it: run it only in a throwaway container or virtual machine. Where a call has a smallest input under it, the call shown is the most ordinary input found that shows the same difference, and the smallest is the one the search shrank it to; both reproduced in fresh processes.

<details><summary>1 more function(s) differ only with a caveat (such as an input both versions reject or only the new version accepts, an argument of a kind the code does not declare, an edge-case input, a difference <code>==</code> does not see, a stand-in for missing code, or a package installed on a guess)</summary>

| Function | Call | Before | After | Evidence |
|---|---|---|---|---|
| `shop/stats.py::mean` | `mean([float('inf'), float('-inf')])` | `nan` | raises `builtins.ValueError` | tier B: edge-case input (nan or infinite float) |

</details>

No difference found (not a proof): `total_quantity` (400 inputs, changed lines run: old 4/4, new 1/1)

<sub>Claim Check runs the old and the new version of each changed function on generated inputs, each in a sandbox without network or file writes outside temporary folders of its own. A difference counts only on an input the old version handled (it returned, rejected the input with an error it raises on purpose, or exited through <code>sys.exit</code>) and only if it repeats in fresh processes. Tier A needs the old version to have accepted the input (returned, not raised) or to have rejected it by a check of the changed function's own (a raise statement or sys.exit call in it), every argument to be of a kind the code declares (a type hint, a default value, a literal the code compares it with, an isinstance check), and no other caveat; every other difference is tier B, with the caveats that say why.</sub>
