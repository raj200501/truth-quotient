# `tq scope`: the local and global scope of each change

*Added 16 Dec 2026. Static analysis only; no proof is involved.*

A proof or a check says something about one function. A reviewer also needs to know three more things:
- **Local scope:** what that function depends on.
- **Global scope:** what depends on it.
- **Concurrent changes:** whether someone else is changing either of those right now.

`tq scope` reports all three for every function, method, class and block of module-level code that a change touches.

```sh
tq scope                                   # the worktree against HEAD, uncommitted changes included
tq scope --base origin/main --upstream origin/main --output data/cache/scope/pr
tq scope --check-certificate data/cache/optimize/latest/certificate.json
```

It writes `report.json` and a reviewer-facing `report.md`.

## What each change gets

| Section | Contents |
|---|---|
| **Local scope** | Everything the changed code reads, transitively: repository functions, methods, classes and module-level code. Third-party and standard-library names are listed by name. Names it cannot resolve are listed with the reason: `getattr`, star imports, undefined names. The **slice hash** covers all of it. |
| **Global scope** | Readers of the change, resolved through names and imports, direct and transitive. They are grouped by distance, and the tests among them are listed. *Possible* callers are listed apart: they call a method of the same name on an object whose type static analysis cannot know. |
| **Proof status** | `none`, or the `tq optimize` rule if the function is a generated guarded rewrite. A rewrite that preserves values can still reach callers through channels the checks do not model: time, memory, object identity, exceptions outside the checked domain, and the order of callback calls. Those channels are listed. |
| **Concurrent changes** | Edits in other git worktrees (committed or not, since the common base) and new commits on `--upstream`. Each is tagged by how it relates to the change: it *edits the same code*, *edits code this change reads*, or *edits code that reads this change*. |

## How the graph is built

- **Nodes.** Each top-level function, each method, each class, each class body (bases, decorators, class attributes), and each module's top-level code is a node. Its hash is the hash of its AST, so comments, blank lines and line moves do not count.
- **Edges.** A node reads a name. The name is resolved through the module's imports, including relative imports, `from pkg import submodule` aliases, `src/` layouts and re-exports.
  - A method reads its class body.
  - `self.x` resolves to a method of the class, or of a repository base class.
  - Code that uses a class reads the class's special methods, plus the methods it names (`Feed().build(...)` reads `Feed.build`).
  - Earlier versions treated a class as reading every one of its methods. That made every user of a large model class a reader of everything its methods called.
- **Module-level code** that names a changed function (a registration, a constant) is reported. The global walk does not continue through it to every reader of that module's other names.
- **Freshness per function.** `tq optimize` records the certified function's slice in its certificate. `--check-certificate` re-hashes only that slice.
  - An edit elsewhere in the repository leaves the certificate `current`. Previously, any change to the worktree's Merkle root made it stale.
  - An edit inside the slice makes it `stale` and names the node that changed.

## On a large repository

We made a one-line edit to `truncatechars` in Sentry (24,077 files) at the commit pinned in
`research/studies/optimize_in_the_wild/results/scan.json`. The run took 54 seconds in a cloud container.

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
- **Third-party and standard-library code is named, not hashed.** Upgrading a dependency does not change a slice hash.
- **A slice hash covers code, not data, configuration or the environment.**
- **The tests listed are those that statically reach the change.** That list is a starting point, not a safe selection of tests to run.

Files: [`tq/scope.py`](../tq/scope.py), [`tests/test_scope.py`](../tests/test_scope.py).
