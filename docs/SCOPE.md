# `tq scope`: the local and global scope of each change

*Added 16 Dec 2026; revised 22 Dec 2026 after two reviews. It reads the repository's code without running it, with
one exception, described under [Code it runs](#code-it-runs): to tell whether a function is a `tq optimize` rewrite,
it can run that function and its rank helpers on small inputs. It checks no proof. It can read the records `tq
optimize` writes and check that the code they cover has not changed.*

A proof or a check says something about one function. A reviewer also needs to know three more things:
- **Local scope:** what that function depends on.
- **Global scope:** what depends on it.
- **Concurrent changes:** whether other worktrees of this local clone, or new commits on one upstream ref, change
  either of those.

`tq scope` reports all three for every function, method, class and block of module-level code that a change touches.

```sh
tq scope                                   # the worktree against HEAD, uncommitted changes included
tq scope --base origin/main --upstream origin/main --output data/cache/scope/pr
tq scope --certificate data/cache/optimize/latest/check-record.json    # also check a tq optimize record
tq scope --check-certificate data/cache/optimize/latest/check-record.json --worktree .
```

`tq optimize` writes one record per applied rewrite: `certificate.json` for the prefix rule, whose rewrite has a Lean
proof, and `check-record.json` for the heap rule, which has no Lean proof and rests on `heapq`'s documented contract
and differential tests. `--certificate` and `--check-certificate` take either file; the option names are older than
the heap rule.

It writes `report.json` and a reviewer-facing `report.md`.
- `report.json` holds every list in full.
- `report.md` cuts each list to `--limit` items (default 25) and says how many it left out. `--limit` changes nothing
  else: the overlap check, the list of indirectly affected code and every count use the full lists.
- `report.json` contains the absolute paths and branch names of the local worktrees that were compared, and
  `report.md` shows them for each overlap. Check a report before sharing it outside the team.

## What each change gets

| Section | Contents |
|---|---|
| **Local scope** | Everything the changed code reads, transitively: repository functions, methods, classes and module-level code. Third-party and standard-library names are listed by name. Names it cannot resolve are listed with the reason: `getattr`, star imports, imports inside a `try` or `if` block, undefined names, a file that does not parse. The **slice hash** covers all of it. |
| **Global scope** | Readers of the change, resolved through names and imports, direct and transitive. They are grouped by distance, and the tests among them are listed. For a class, the readers of its class body count too: its methods read class attributes through `self`, so changing `limit = 10` in class `Feed` lists `Feed.build` and the code that reads `Feed.build`. *Possible* callers are listed apart: they call a method of the same name on an object whose type static analysis cannot know. |
| **Rewrite status** | `none`, or `guard pattern found, not verified`. See [Rewrite status](#rewrite-status). |
| **Concurrent changes** | Edits in the other worktrees of this local clone (`git worktree list`; committed or not, since the merge base with this worktree's `HEAD`) and new commits on the one ref given with `--upstream`. Each is tagged by how it relates to the change: it *edits the same code*, *edits code this change reads*, or *edits code that reads this change*. Other clones, work on other machines, branches without a worktree here (other than `--upstream`) and open pull requests are not seen. |

`report.json` also lists, under `indirectly_affected`, the code whose own text did not change but which reads a change,
with the changes it reads. Its schema is `tq-scope-v3`: each change has its status under `rewrite_status`, and the
records given with `--certificate` are under `records`.

## Rewrite status

| Status | When |
|---|---|
| `none` | No guard of the shape `tq optimize` writes (only top-level functions are looked at), or the code was removed or not analysed. |
| `guard pattern found, not verified` | One of the function's first two statements is `if _tq_<name>_...(...):`, the shape `tq optimize` writes. Anyone can write a helper with that name, so the name alone shows nothing. The entry says whether `optimize.recognize()` matches the generated template, and why the label below is not given. |
| `tq optimize rewrite (<rule> rule): values equal to the original inside the checked scope` | Only for a function whose record is passed with `--certificate`, and only when all three hold: the record is `current` for this worktree (as `--check-certificate` reports it), `optimize.recognize()` finds the record's rule in the function, and the change under review does not edit the function or make its file unparseable. The label carries the record's `basis` as `tq optimize` wrote it. Prefix rule: "Lean proof of the IR rewrite under condition B; guard and AST lowering checked by tests, not proved". Heap rule: "heapq documentation contract and differential tests; no Lean proof". |

Every row in the list of changes is code that the change edits, so no row gets the third label. It can appear only in
the "tq optimize records given (--certificate)" section of the report. The reason: a record compares the guarded
rewrite with its own fallback body as it was when the record was made. It says nothing about the code before the
reviewed change, or about an edit made after the record.

`tq scope` does not re-run the proof or the checks behind a record. It takes the record file as given and checks only
that the code the record covers has not changed.

A rewrite that preserves values can still reach its callers through channels the checks do not model. These are
listed with the label: running time and memory, object identity of the result, exceptions outside the checked domain,
the order and number of calls into callbacks such as key functions, and anything reached through code the slice lists
as unresolved.

## Code it runs

`tq scope` builds its graph, hashes code and checks records by reading files. It imports none of the repository's
modules and runs none of their code, with one exception: to tell whether a function is the template `tq optimize`
writes, it calls `optimize.recognize()`, in the `tq scope` process,
- for each changed top-level function that has a guard (see [Rewrite status](#rewrite-status)), unless a record for it
  is given with `--certificate`;
- for the function of each record given with `--certificate`.

`recognize()` stops without running anything unless the function's first statement is `if <guard>(a, k): return
...`, with the function's two parameters and the guard name `tq optimize` generates for a rule. It then passes the
fallback body and the fast branch, each on its own, to the `tq optimize` extractor. The extractor accepts only a small
subset of Python: a function with two positional parameters and no decorators or defaults, whose body is assignments
and a final `return` built from `sorted(..., key=...)`, `[:k]`, a rank helper that returns its key, and, in sliced
mode, a few loop idioms, recursive take helpers and `heapq.nsmallest`. For a function it accepts, it:
- compiles that function, a copy of its rank helper and any recursive take helper it calls, and nothing else: no
  import, module-level statement, decorator, default or guard of the repository runs, and annotations stay strings.
  The compiled code sees only the builtins `sorted` (strict mode) or `sorted`, `len`, `enumerate` and an import
  function that loads only `heapq` (sliced mode). This narrows what the code can call; it is not a sandbox;
- calls the compiled function when the lowered code uses a loop idiom, a recursive take helper or `heapq.nsmallest`:
  on every small input (0 to 4 posts, scores -1, 0 and 1, every order of IDs, 0 ≤ k ≤ n + 2), at most 14,685 calls,
  until one disagrees with the lowered expression. The function's code and its rank helper run in those calls.

`tq scope` asks for sliced mode for a changed function, and for the record's mode for a record given with
`--certificate`; the heap rule is always lowered in sliced mode. The heap template's fast branch calls
`heapq.nsmallest`, so for a function in that shape the extractor runs the fast branch, and its rank helper, once it
has accepted the fallback body. For the prefix template nothing is called unless the fallback body uses a loop idiom,
a recursive take helper or `heapq.nsmallest`. `--check-certificate` on its own runs no repository code.

## How the graph is built

- **Nodes.** Each top-level function, each method, each class, each class body (bases, decorators, class attributes,
  nested classes), and each module's top-level code is a node.
- **Node hash.** SHA-256 over a canonical form of the node's syntax tree, so comments, blank lines and line moves do
  not count. The form leaves out positions and every field whose value is `None` or an empty list, and it merges
  adjacent text pieces of f-strings. Without that, `ast.dump` gives different text for the same code on Python 3.11,
  3.12 (which adds `type_params` and empty format-spec pieces) and 3.13 (which leaves empty fields out). The test suite
  checks that one sample, which uses most statement and expression types, gets the same hash on each of Python 3.11,
  3.12 and 3.13 that is installed. Other versions were not compared.
- **Edges.** A node reads a name. The name is resolved through the module's own bindings first: `def`, `class`,
  imports and assignments. Imports are followed, including relative imports, `from pkg import submodule` aliases,
  `src/` layouts and re-exports.
  - A name the module binds is an edge even when a builtin has the same name (`def format`,
    `from .ranking import rank_key as min`).
  - A name the module does not bind and that is a builtin is not an edge. If the module has a star import that may
    bind the name, it is listed as unresolved.
  - An import inside a module-level block (`try`, `if`, `with`, a loop) is not followed. A name it binds is listed as
    unresolved, naming the file: also when a builtin has the same name (`try: from .ranking import rank_key as min`)
    and when another module imports the name from that file. A star import from that file lists the name as one that
    may come from the star import. If the module also binds the name with a `def`, a `class` or an assignment, that
    binding is an edge as well.
  - Names that a function, lambda or comprehension binds (parameters, assignments, loop and comprehension variables,
    imports inside it) are local to it and to the code nested in it, as in Python. So `[rank_key for rank_key in
    posts]` does not hide the module's `rank_key` from the rest of the function. Defaults, decorators and annotations
    are read where the `def` stands, and a name declared `global` is read from the module.
  - Reads inside a class body are looked up in the module, even when the class body assigns the name
    (`rank_key = staticmethod(rank_key)` reads the module's `rank_key`). A class body that reads its own attribute
    (`double = limit * 2`) therefore gets an edge to a module name of the same spelling, or lists an undefined name.
  - A method reads its class body.
  - `self.x` resolves to a method of the class, or of a repository base class.
  - Code that uses a class reads the class body and the class's special methods, plus the methods it names
    (`Feed().build(...)` reads `Feed.build`).
- **Module-level code** that names a changed function (a registration, a constant) is reported. The global walk does
  not continue through it to every reader of that module's other names.
- **Files not analysed.** A file is left out of the graph when it does not parse, cannot be read, or has a syntax tree
  too deep for Python to build (a very long chain of `+`, for example). Which files are too deep depends on the Python
  version. Each is listed under "Files not analysed" with the reason. Code in such a file is missing from every slice
  and every list of readers, and names imported from it are listed as unresolved with the kind of failure (`does not
  parse` or `could not be analysed`), not the parser's message, which differs between Python versions.
- **Changed files that do not parse.** A changed file whose worktree copy does not parse (or that was deleted and did
  not parse at the base) is reported as one row, "file that does not parse" (with the line of the error) or "file
  that could not be analysed". Its functions are not reported as removed. A changed file that did not parse at the
  base but parses in the worktree is analysed as it is now: each of its functions, methods and classes, and its
  module-level code, is a row "not compared with the base", with the base's error. Each such row gets the local
  scope, global scope and rewrite status of a changed function, with no slice hash before the change.

## Freshness of a record

`tq optimize` stores in each record (`certificate.json` or `check-record.json`):
- the slice of the function it covers: the hash of each node in it, and its external and unresolved names;
- the import-time code of every file that holds a node of the slice: module-level statements, class bodies,
  decorators and signatures, without function bodies. A later top-level `rank_key = ...`, which the graph does not
  follow, changes this hash;
- every other file the extractor read when it checked the rewrite (a package's `__init__.py`, for example), whole
  (its syntax tree, so comments do not count);
- the slice format (`tq-slice-v3`) and the Python version.

Both records have the same keys, so tools read them the same way. In `check-record.json`, `artifact_hashes` is empty:
the field holds the SHA-256 of each Lean proof file `tq optimize` wrote, and the heap rule has no Lean proof. `tq
scope` does not read `artifact_hashes`.

`tq scope --check-certificate <record> --worktree <checkout>` re-hashes all of that in the checkout. Without
`--worktree` it uses the worktree recorded in the record (the one `tq optimize --apply` wrote to). If that directory
no longer exists, it stops with an error that asks for `--worktree`.

| Result | When |
|---|---|
| `current` | Every recorded hash matches. |
| `stale` | A hash differs and none of the cases under `unknown` applies: a node of the slice changed, joined it or left it; an external or unresolved name is now read or no longer read; the import-time code of a file that holds a node changed; or another file the extractor read changed. Each reason names the node, name or file. |
| `unknown` | The record has no slice, or records it in an earlier format: `tq-slice-v1` (no format field; `tq optimize` wrote it before 22 Dec 2026) or `tq-slice-v2` (written earlier on 22 Dec 2026; it hashed text constants with `repr()` and resolved some names differently). Run `tq optimize` again. Also when hashes differ but the difference may not come from the code: a file of the record could not be analysed here (a recursion or memory limit), or the record was made on another Python version than the one checking it and either a file of the record does not parse here or one of the two versions is not 3.11, 3.12 or 3.13. |

The exit code is 0 for `current` and 2 for `stale`, `unknown` or an error.

Text constants are hashed by their code points. `repr()`, which the earlier formats used, escapes the characters
that its Python's Unicode database does not know, so `LABEL = '\U0001f6dc'` hashed one way on 3.11 and another on
3.12 and 3.13. The test suite makes a record with the Python that runs the tests and checks it with each of
python3.11, 3.12 and 3.13 that is installed. That record covers a character that `repr()` escapes on 3.11 only, one
that only 3.13's Unicode database knows, a builtin that only 3.13 has, and an imported file whose parse error 3.11
words differently. Each check must report `current`. Other code and other versions were not compared.

The record stays `current` when only these change: bodies of functions outside the slice in the same files, and
files that hold no node of the slice and that the extractor did not read. Not seen either: edits that reach the
function only at run time (through `getattr`, registries or monkey-patching), edits reached through a gap listed
under [Limits](#limits), and upgrades of third-party or standard-library code, which is named, not hashed.

## On a large repository

*Measured on 16 Dec 2026, before the fixes of 22 Dec 2026. No command, patch or report of this run is committed, so
these numbers cannot be reproduced from this repository. The fixes change how names resolve (names that shadow
builtins, imports inside blocks, comprehension and lambda variables), so a new run may give different counts.*

We made a one-line edit to `truncatechars` in Sentry at commit `9026f46ae688`, the commit pinned in
`research/studies/optimize_in_the_wild/results/scan.json`, which counts 9,316 Python files that parse at that commit.
Git tracked 24,077 files in the study's clone (`git ls-files`, stored as `files_in_repo` in `results/adapted-v2.json`).
That count was taken after `run_adapted.py` had committed its adapted module
(`src/sentry/anomaly_detection/inputs/busiest_ranked.py`) on top of `9026f46ae688`; `adapted-v2.json` records no
commit for Sentry. The run took 54 seconds in a cloud container.

| | Readers |
|---|---|
| Direct | 29 |
| Transitive, by distance | 1: 29, 2: 135, 3: 138, 4: 113, 5: 286, 6: 334, 7: 1,581, 8: 746, 9: 196, then 70 more |
| Of which tests | 3,383 |
| Module-level code that registers it | 4 |

The first version reported 62,670 transitive readers for the same edit. Almost all came through class nodes that
counted every method as read. Distances 1–3 are what a reviewer reads. The deeper numbers mostly measure how connected
the codebase is.

The fixes of 22 Dec 2026 made parsing slower: timed file by file in turn with the code before them, on Python 3.13
over the 540 files of its standard library (seven runs; the timing script is not committed), `parse_module`, which
parses, hashes and reads the names of one file, took 12–15% longer (median 14%, about 0.8 s on a pass of 5.5 s).

## Limits

- **Resolution is static.** These are not edges:
  - calls through `getattr`, registries and signals;
  - decorators that replace functions;
  - monkey-patching and C extensions;
  - attributes of objects whose type is unknown. These are listed as *possible* callers instead.
- **Known gaps.** The report does not mark where these occur.
  - `super().m()` is not an edge to the base class's `m`. The call appears only among the possible callers of `m`.
  - After `import a.b`, a call `a.b.f()` reads the module-level code of `a/b.py`, not `f`.
  - A later top-level assignment to a name that a `def` or `class` binds (`rank_key = other`) is not followed: readers
    still resolve to the `def`. A record's import-time hash does change.
  - Base classes are searched in the sorted order of their names, not in method resolution order. With several base
    classes, `self.m()` can resolve to the wrong `m`.
  - A class attribute that names a class (`model = Post`) is taken as a base class.
  - `self.m()` resolves to the class's own `m` or a base class's. An override in a subclass is not an edge.
  - A test receives a pytest fixture as a parameter, which is not a name it reads. A changed fixture shows 0 readers.
- **Third-party and standard-library code is named, not hashed.** Upgrading a dependency does not change a slice hash.
- **A slice hash covers code, not data, configuration or the environment.**
- **The tests listed are those that statically reach the change.** That list is a starting point, not a safe selection
  of tests to run.

Files: [`tq/scope.py`](../tq/scope.py), [`tests/test_scope.py`](../tests/test_scope.py).
