# `tq scope`: the local and global scope of each change

*Added 16 Dec 2026; revised 22 Dec 2026 after a review. Static analysis only: it runs no repository code and checks
no proof. It can read `tq optimize` certificates and check that the code they cover has not changed.*

A proof or a check says something about one function. A reviewer also needs to know three more things:
- **Local scope:** what that function depends on.
- **Global scope:** what depends on it.
- **Concurrent changes:** whether other worktrees of this local clone, or new commits on one upstream ref, change
  either of those.

`tq scope` reports all three for every function, method, class and block of module-level code that a change touches.

```sh
tq scope                                   # the worktree against HEAD, uncommitted changes included
tq scope --base origin/main --upstream origin/main --output data/cache/scope/pr
tq scope --certificate data/cache/optimize/latest/certificate.json     # also check a tq optimize certificate
tq scope --check-certificate data/cache/optimize/latest/certificate.json --worktree .
```

It writes `report.json` and a reviewer-facing `report.md`.
- `report.json` holds every list in full.
- `report.md` cuts each list to `--limit` items (default 25) and says how many it left out. `--limit` changes nothing
  else: the overlap check, the list of indirectly affected code and every count use the full lists.
- `report.json` contains the absolute paths and branch names of the local worktrees that were compared, and
  `report.md` shows them for each overlap. Check a report before sharing it outside the team.

## What each change gets

| Section | Contents |
|---|---|
| **Local scope** | Everything the changed code reads, transitively: repository functions, methods, classes and module-level code. Third-party and standard-library names are listed by name. Names it cannot resolve are listed with the reason: `getattr`, star imports, undefined names, a file that does not parse. The **slice hash** covers all of it. |
| **Global scope** | Readers of the change, resolved through names and imports, direct and transitive. They are grouped by distance, and the tests among them are listed. For a class, the readers of its class body count too: its methods read class attributes through `self`, so changing `limit = 10` in class `Feed` lists `Feed.build` and the code that reads `Feed.build`. *Possible* callers are listed apart: they call a method of the same name on an object whose type static analysis cannot know. |
| **Proof status** | `none`, or `guard pattern found, not verified`. See [Proof status](#proof-status). |
| **Concurrent changes** | Edits in the other worktrees of this local clone (`git worktree list`; committed or not, since the merge base with this worktree's `HEAD`) and new commits on the one ref given with `--upstream`. Each is tagged by how it relates to the change: it *edits the same code*, *edits code this change reads*, or *edits code that reads this change*. Other clones, work on other machines, branches without a worktree here (other than `--upstream`) and open pull requests are not seen. |

`report.json` also lists, under `indirectly_affected`, the code whose own text did not change but which reads a change,
with the changes it reads.

## Proof status

| Status | When |
|---|---|
| `none` | No guard of the shape `tq optimize` writes (only top-level functions are looked at), or the code was removed or not analysed. |
| `guard pattern found, not verified` | One of the function's first two statements is `if _tq_<name>_...(...):`, the shape `tq optimize` writes. Anyone can write a helper with that name, so the name alone shows nothing. The entry says whether `optimize.recognize()` matches the generated template, and why the label below is not given. |
| `tq optimize rewrite (<rule> rule): values equal to the original inside the checked scope` | Only for a function whose certificate is passed with `--certificate`, and only when all three hold: the certificate is `current` for this worktree (as `--check-certificate` reports it), `optimize.recognize()` finds the certificate's rule in the function, and the change under review does not edit the function or make its file unparseable. |

Every row in the list of changes is code that the change edits, so no row gets the third label. It can appear only in
the "Certificates given" section of the report. The reason: a certificate compares the guarded rewrite with its own
fallback body as recorded when it was made. It says nothing about the code before the reviewed change, or about an
edit made after the certificate.

`tq scope` does not re-run the checks or the proof behind a certificate. It takes the certificate file as given and
checks only that the code the certificate covers has not changed.

A rewrite that preserves values can still reach its callers through channels the checks do not model. These are
listed with the label: running time and memory, object identity of the result, exceptions outside the checked domain,
the order and number of calls into callbacks such as key functions, and anything reached through code the slice lists
as unresolved.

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
  - A method reads its class body.
  - `self.x` resolves to a method of the class, or of a repository base class.
  - Code that uses a class reads the class body and the class's special methods, plus the methods it names
    (`Feed().build(...)` reads `Feed.build`).
- **Module-level code** that names a changed function (a registration, a constant) is reported. The global walk does
  not continue through it to every reader of that module's other names.
- **Files not analysed.** A file is left out of the graph when it does not parse, cannot be read, or has a syntax tree
  too deep for Python to build (a very long chain of `+`, for example). Which files are too deep depends on the Python
  version. Each is listed under "Files not analysed" with the reason. Code in such a file is missing from every slice
  and every list of readers, and names imported from it are listed as unresolved. A changed file that does not parse
  is reported as one row, "file that does not parse" (with the line of the error) or "file that could not be
  analysed". Its functions are not reported as removed.

## Freshness of a certificate

`tq optimize` records in its certificate:
- the slice of the function it covers: the hash of each node in it, and its external and unresolved names;
- the import-time code of every file that holds a node of the slice: module-level statements, class bodies,
  decorators and signatures, without function bodies. A later top-level `rank_key = ...`, which the graph does not
  follow, changes this hash;
- every other file the extractor read when it checked the rewrite (a package's `__init__.py`, for example), whole
  (its syntax tree, so comments do not count);
- the slice format (`tq-slice-v2`) and the Python version.

The heap rule has no Lean proof, so `tq optimize` names its record `check-record.json` rather than `certificate.json`;
`--certificate` and `--check-certificate` read either file the same way.

`tq scope --check-certificate certificate.json --worktree <checkout>` re-hashes all of that in the checkout. Without
`--worktree` it uses the worktree recorded in the certificate (the one `tq optimize --apply` wrote to). If that
directory no longer exists, it stops with an error that asks for `--worktree`.

| Result | When |
|---|---|
| `current` | Every recorded hash matches. |
| `stale` | A hash differs and none of the cases under `unknown` applies. Each reason names the node, name or file that changed. |
| `unknown` | The certificate records no slice, or records it in an earlier format (`tq optimize` wrote `tq-slice-v1` slices, which have no format field, before 22 Dec 2026; run it again). Also when a hash differs but the difference may not come from the code: a file of the certificate could not be analysed here (a recursion or memory limit), or the certificate was made on another Python version than the one checking it and either a file of the certificate does not parse here or one of the two versions is not 3.11, 3.12 or 3.13. |

The exit code is 0 for `current` and 2 for `stale`, `unknown` or an error.

The certificate stays `current` when only these change: bodies of functions outside the slice in the same files, and
files that hold no node of the slice and that the extractor did not read. Edits reached only through a gap listed
under [Limits](#limits) are not seen.

## On a large repository

*Measured on 16 Dec 2026, before the fixes of 22 Dec 2026. No command, patch or report of this run is committed, so
these numbers cannot be reproduced from this repository. The fixes change how names that shadow builtins resolve, so a
new run may give different counts.*

We made a one-line edit to `truncatechars` in Sentry at commit `9026f46ae688`, the commit pinned in
`research/studies/optimize_in_the_wild/results/scan.json`. At that commit Git tracks 24,077 files (`git ls-files`,
recorded in `results/adapted-v2.json`); `scan.json` counts 9,316 Python files that parse. The run took 54 seconds in a
cloud container.

| | Readers |
|---|---|
| Direct | 29 |
| Transitive, by distance | 1: 29, 2: 135, 3: 138, 4: 113, 5: 286, 6: 334, 7: 1,581, 8: 746, 9: 196, then 70 more |
| Of which tests | 3,383 |
| Module-level code that registers it | 4 |

The first version reported 62,670 transitive readers for the same edit. Almost all came through class nodes that
counted every method as read. Distances 1–3 are what a reviewer reads. The deeper numbers mostly measure how connected
the codebase is.

## Limits

- **Resolution is static.** These are not edges:
  - calls through `getattr`, registries and signals;
  - decorators that replace functions;
  - monkey-patching and C extensions;
  - attributes of objects whose type is unknown. These are listed as *possible* callers instead.
- **Known gaps.** The report does not mark where these occur.
  - `super().m()` is not an edge to the base class's `m`. The call appears only among the possible callers of `m`.
  - After `import a.b`, a call `a.b.f()` reads the module-level code of `a/b.py`, not `f`.
  - Imports inside `try` or `if` blocks bind nothing in the graph. A name bound only there is listed as unresolved, or,
    when the block also assigns it, read as module-level code.
  - A later top-level assignment to a name that a `def` or `class` binds (`rank_key = other`) is not followed: readers
    still resolve to the `def`. A certificate's import-time hash does change.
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
