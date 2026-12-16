"""Local and global scope of each change, for a reviewer.

For every top-level function, method and class a change touches, `tq scope`
reports three things:

- **Local scope**: what the changed code reads, transitively. Repository
  functions, classes and module-level code are graph nodes; third-party and
  standard-library names are listed by name; names it cannot resolve (dynamic
  access, star imports, attributes of unknown objects) are listed as unresolved.
  The *slice hash* is a Merkle hash over the closure: each node's AST hash
  (comments and line moves do not count), plus the external and unresolved names.
- **Global scope**: what reads the changed code. Callers resolved through
  names and imports, direct and transitive, with the tests among them, kept apart
  from *possible* callers that only call a method of the same name on an object
  whose type is unknown.
- **Concurrent changes**: other git worktrees, and new commits on an upstream
  ref, that edit the same code, code it reads, or code that reads it.

Resolution is static and conservative where it can be, never complete: Python can
reach code through getattr, registries, monkey-patching and C extensions. Every
place it gives up is listed, not hidden.

A `tq optimize` certificate records its function's slice; `--check-certificate`
re-hashes only that slice, so an edit elsewhere in the repository does not make
the certificate stale, and an edit inside it names the node that changed.
"""
from __future__ import annotations

import argparse
import ast
import builtins
from dataclasses import dataclass, field
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys

from .merkle import compare, digest, list_worktrees, snapshot_commit, snapshot_worktree

SCHEMA = "tq-scope-v1"
BUILTINS = frozenset(dir(builtins)) | {"__name__", "__file__", "__doc__", "__spec__", "__package__", "__path__",
                                       "__builtins__", "__loader__", "__annotations__", "__dict__"}
DYNAMIC = {"getattr", "setattr", "globals", "locals", "vars", "exec", "eval", "__import__", "import_module"}
# Channels through which a change that preserves values can still reach its callers.
UNMODELED_CHANNELS = ["running time and memory", "object identity of the result", "exceptions outside the checked domain",
                      "order and number of calls into callbacks such as key functions",
                      "anything reached through code the slice lists as unresolved"]


def _hash(node):
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()


def is_test(node_id):
    path, _, name = node_id.partition("::")
    parts = PurePosixPath(path).parts
    leaf = parts[-1] if parts else ""
    return (any(p in {"test", "tests", "testing"} for p in parts[:-1]) or leaf.startswith("test_")
            or leaf.endswith("_test.py") or name.split(".")[-1].startswith("test_"))


@dataclass
class Node:
    id: str
    kind: str                    # function | method | class | module
    line: int
    own_hash: str
    names: set = field(default_factory=set)          # free names read
    attrs: set = field(default_factory=set)          # (base name, attribute) reads on free names
    self_attrs: set = field(default_factory=set)     # self.x / cls.x inside methods
    called_attrs: set = field(default_factory=set)   # x.method(...) calls on any object
    dynamic: set = field(default_factory=set)
    owner: str | None = None                         # class qualname for methods


def _local_names(function):
    args = function.args
    local = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}
    local |= {a.arg for a in (args.vararg, args.kwarg) if a}
    declared_global = set()
    for node in ast.walk(function):
        if node is function:
            continue
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            local.add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            local |= {(a.asname or a.name).split(".")[0] for a in node.names}
        elif isinstance(node, ast.arg):
            local.add(node.arg)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            local.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            declared_global |= set(node.names)
    return local - declared_global


def _reads(node, local, in_method):
    names, attrs, self_attrs, called, dynamic = set(), set(), set(), set(), set()
    for child in ast.walk(node):
        if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Load) and child.id not in local:
            names.add(child.id)
        elif isinstance(child, ast.Attribute) and isinstance(child.value, ast.Name):
            base = child.value.id
            if in_method and base in {"self", "cls"}:
                self_attrs.add(child.attr)
            elif base not in local:
                attrs.add((base, child.attr))
        if isinstance(child, ast.Call):
            if isinstance(child.func, ast.Attribute):
                called.add(child.func.attr)
                if child.func.attr == "import_module":
                    dynamic.add("import_module")
            elif isinstance(child.func, ast.Name) and child.func.id in DYNAMIC:
                dynamic.add(child.func.id)
    return names - BUILTINS - DYNAMIC, attrs, self_attrs, called, dynamic


@dataclass
class Module:
    path: str
    name: str
    nodes: dict                  # qualname -> Node ("<module>" for module-level code)
    bindings: dict               # local name -> ("def", qualname) | ("assign",) | ("import", module, attr|None)
    star: list


def parse_module(path, name, raw):
    try:
        tree = ast.parse(raw, filename=path)
    except (SyntaxError, ValueError):
        return Module(path, name, {}, {}, ["<unparseable>"])
    package = name if path.endswith("__init__.py") else name.rpartition(".")[0]
    nodes, bindings, star = {}, {}, []
    init_statements = []

    def add_function(fn, qualname, kind, owner=None):
        local = _local_names(fn)
        names, attrs, self_attrs, called, dynamic = _reads(fn, local, kind == "method")
        decorators = set()
        for d in fn.decorator_list:
            dn, da, _, _, _ = _reads(d, set(), False)
            decorators |= dn
            attrs |= da
        nodes[qualname] = Node(f"{path}::{qualname}", kind, fn.lineno, _hash(fn), names | decorators, attrs,
                               self_attrs, called, dynamic, owner)

    for stmt in tree.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            add_function(stmt, stmt.name, "function")
            bindings[stmt.name] = ("def", stmt.name)
        elif isinstance(stmt, ast.ClassDef):
            header = ast.ClassDef(name=stmt.name, bases=stmt.bases, keywords=stmt.keywords,
                                  decorator_list=stmt.decorator_list, type_params=getattr(stmt, "type_params", []),
                                  body=[s for s in stmt.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef))])
            names, attrs, _, called, dynamic = _reads(header, set(), False)
            # Two nodes per class: the body (bases, decorators, class attributes), which every method
            # depends on, and the class as a whole, which depends on the body and every method, because
            # code that uses the class can run any of them.
            header_hash = _hash(header)
            nodes[f"{stmt.name}.<body>"] = Node(f"{path}::{stmt.name}.<body>", "class-body", stmt.lineno, header_hash,
                                                names, attrs, set(), called, dynamic, stmt.name)
            nodes[stmt.name] = Node(f"{path}::{stmt.name}", "class", stmt.lineno, header_hash)
            for item in stmt.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add_function(item, f"{stmt.name}.{item.name}", "method", stmt.name)
            bindings[stmt.name] = ("def", stmt.name)
        else:
            init_statements.append(stmt)
            if isinstance(stmt, ast.Import):
                for alias in stmt.names:
                    if alias.asname:
                        bindings[alias.asname] = ("import", alias.name, None)
                    else:
                        top = alias.name.split(".")[0]
                        bindings[top] = ("import", top, None)
            elif isinstance(stmt, ast.ImportFrom):
                if stmt.level:
                    parts = package.split(".") if package else []
                    keep = len(parts) - stmt.level + 1
                    base = ".".join(parts[:keep] + ([stmt.module] if stmt.module else [])) if keep >= 0 else None
                else:
                    base = stmt.module
                for alias in stmt.names:
                    if alias.name == "*":
                        star.append(base or "")
                    elif base is not None:
                        bindings[alias.asname or alias.name] = ("import", base, alias.name)
            else:
                for child in ast.walk(stmt):
                    if isinstance(child, ast.Name) and isinstance(child.ctx, ast.Store):
                        bindings.setdefault(child.id, ("assign",))
                    elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        bindings.setdefault(child.name, ("assign",))
    module_body = ast.Module(body=init_statements, type_ignores=[])
    names, attrs, _, called, dynamic = _reads(module_body, set(), False)
    nodes["<module>"] = Node(f"{path}::<module>", "module", 1, _hash(module_body), names, attrs, set(), called, dynamic)
    return Module(path, name, nodes, bindings, star)


def module_names(paths):
    """Dotted name for each .py path: walk up while the parent directory is a package."""
    files = set(paths)
    names = {}
    for path in paths:
        parts = list(PurePosixPath(path).with_suffix("").parts)
        i = len(parts) - 1
        while i > 0 and "/".join(parts[:i]) + "/__init__.py" in files:
            i -= 1
        dotted = parts[i:]
        if dotted and dotted[-1] == "__init__":
            dotted = dotted[:-1]
        if dotted:
            names[path] = ".".join(dotted)
    return names


class Index:
    """Lazily parsed static graph of one tree (a worktree on disk or a commit)."""

    def __init__(self, root: Path, files: list[str], commit: str | None = None):
        self.root, self.commit = root, commit
        self.paths = sorted(p for p in files if p.endswith(".py"))
        self.names = module_names(self.paths)
        by_name = {}
        for path, name in self.names.items():
            by_name.setdefault(name, []).append(path)
        self.module_path = {n: ps[0] for n, ps in by_name.items() if len(ps) == 1}
        self.ambiguous = {n: ps for n, ps in by_name.items() if len(ps) > 1}
        self.modules: dict[str, Module] = {}
        self._edges: dict[str, tuple] = {}
        self._resolved: dict[str, tuple] = {}
        self._reverse = None
        self._batch = None

    def raw(self, path):
        if self.commit is None:
            return (self.root / path).read_bytes()
        if self._batch is None:
            self._batch = subprocess.Popen(["git", "-C", str(self.root), "cat-file", "--batch"],
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._batch.stdin.write(f"{self.commit}:{path}\n".encode())
        self._batch.stdin.flush()
        header = self._batch.stdout.readline().split()
        if len(header) < 3:
            raise FileNotFoundError(path)
        data = self._batch.stdout.read(int(header[2]))
        self._batch.stdout.read(1)
        return data

    def close(self):
        if self._batch:
            self._batch.stdin.close()
            self._batch.wait()
            self._batch = None

    def module(self, path):
        if path not in self.modules:
            try:
                raw = self.raw(path)
            except (OSError, FileNotFoundError):
                raw = b""
            self.modules[path] = parse_module(path, self.names.get(path, path), raw)
        return self.modules[path]

    def node(self, node_id):
        path, _, qualname = node_id.partition("::")
        if path not in self.names and path not in self.paths:
            return None
        return self.module(path).nodes.get(qualname)

    # -- resolution ---------------------------------------------------------
    def _symbol(self, module_name, attr, seen):
        """Resolve module_name.attr to ("node", id) | ("external", name) | ("unresolved", why)."""
        if (module_name, attr) in seen:
            return ("unresolved", f"import cycle at {module_name}.{attr}")
        seen = seen | {(module_name, attr)}
        if attr is None:
            path = self.module_path.get(module_name)
            if path:
                return ("node", f"{path}::<module>")
            if module_name in self.ambiguous:
                return ("unresolved", f"ambiguous module {module_name}")
            return ("external", module_name)
        submodule = self.module_path.get(f"{module_name}.{attr}")
        path = self.module_path.get(module_name)
        if path is None:
            if submodule:
                return ("node", f"{submodule}::<module>")
            if module_name in self.ambiguous:
                return ("unresolved", f"ambiguous module {module_name}")
            return ("external", f"{module_name}.{attr}")
        module = self.module(path)
        binding = module.bindings.get(attr)
        if binding is None:
            if submodule:
                return ("node", f"{submodule}::<module>")
            if module.star:
                return ("unresolved", f"{attr} may come from a star import in {path}")
            return ("unresolved", f"{module_name} has no top-level {attr}")
        if binding[0] == "def":
            return ("node", f"{path}::{binding[1]}")
        if binding[0] == "assign":
            return ("node", f"{path}::<module>")
        return self._symbol(binding[1], binding[2], seen)

    def _is_submodule(self, module_name, attr):
        """True when `from module_name import attr` imports a repository submodule, not a name."""
        if f"{module_name}.{attr}" not in self.module_path:
            return False
        path = self.module_path.get(module_name)
        return path is None or attr not in self.module(path).bindings or \
            self.module(path).bindings[attr][0] == "import"

    @staticmethod
    def _special(qualname):
        leaf = qualname.rpartition(".")[2]
        return leaf.startswith("__") and leaf.endswith("__")

    def _bases(self, class_id, depth=0):
        """Repository classes that a class body reads (its bases, as far as static names show)."""
        if depth > 8:
            return []
        body = class_id + ".<body>"
        found = []
        for dep in sorted(self._names(body)[0]):
            target = self.node(dep)
            if target is not None and target.kind == "class" and dep != class_id:
                found.append(dep)
                found += self._bases(dep, depth + 1)
        return found

    def _method(self, class_id, attr):
        """The method attr of a class, looked up through its repository base classes."""
        for candidate in [class_id, *self._bases(class_id)]:
            path, _, qualname = candidate.partition("::")
            if f"{qualname}.{attr}" in self.module(path).nodes:
                return {f"{path}::{qualname}.{attr}"}
        return set()

    def _names(self, node_id):
        """Name and import resolution only: (deps, external, unresolved) as sets, cached."""
        if node_id in self._resolved:
            return self._resolved[node_id]
        node = self.node(node_id)
        if node is None:
            return set(), set(), set()
        path = node_id.partition("::")[0]
        module = self.module(path)
        deps, external, unresolved = set(), set(), set()

        def take(result):
            kind, value = result
            (deps if kind == "node" else external if kind == "external" else unresolved).add(value)

        module_attrs = {}
        for name in node.names:
            binding = module.bindings.get(name)
            if binding is None:
                if module.star:
                    unresolved.add(f"{name} may come from a star import")
                else:
                    unresolved.add(f"undefined name {name}")
            elif binding[0] == "def":
                deps.add(f"{path}::{binding[1]}")
            elif binding[0] == "assign":
                deps.add(f"{path}::<module>")
            elif binding[2] is None:
                module_attrs[name] = binding[1]
            elif self._is_submodule(binding[1], binding[2]):
                module_attrs[name] = f"{binding[1]}.{binding[2]}"   # from pkg import submodule
            else:
                take(self._symbol(binding[1], binding[2], frozenset()))
        for base, attr in node.attrs:
            if base in module_attrs:
                take(self._symbol(module_attrs[base], attr, frozenset()))
        for name, target in module_attrs.items():
            if not any(base == name for base, _ in node.attrs):
                take(self._symbol(target, None, frozenset()))
        self._resolved[node_id] = (deps, external, unresolved)
        return self._resolved[node_id]

    def edges(self, node_id):
        """(repository node ids, external names, unresolved reasons) that a node reads directly."""
        if node_id in self._edges:
            return self._edges[node_id]
        node = self.node(node_id)
        if node is None:
            return (), (), ()
        path = node_id.partition("::")[0]
        module = self.module(path)
        resolved = self._names(node_id)
        deps, external, unresolved = set(resolved[0]), set(resolved[1]), set(resolved[2])
        if node.kind == "method":
            owner = node.owner
            deps.add(f"{path}::{owner}.<body>")
            for attr in node.self_attrs:
                deps |= self._method(f"{path}::{owner}", attr)
        if node.kind == "class":
            # Using a class runs its body and its special methods; other methods count only for readers
            # that name them (below).
            qualname = node_id.partition("::")[2]
            deps |= {f"{path}::{q}" for q, n in module.nodes.items()
                     if n.owner == qualname and (n.kind == "class-body" or self._special(q))}
        named = set(node.called_attrs) | {attr for _, attr in node.attrs}
        for dep in list(deps):
            target = self.node(dep)
            if target is not None and target.kind == "class" and dep != node_id:
                for attr in named:
                    deps |= self._method(dep, attr)
        for name in node.dynamic:
            unresolved.add(f"dynamic access through {name}()")
        deps.discard(node_id)
        self._edges[node_id] = (tuple(sorted(deps)), tuple(sorted(external)), tuple(sorted(unresolved)))
        return self._edges[node_id]

    def slice(self, node_id):
        """Transitive local scope of a node, with its Merkle hash."""
        members, external, unresolved, stack = {}, set(), set(), [node_id]
        while stack:
            current = stack.pop()
            if current in members:
                continue
            node = self.node(current)
            if node is None:
                unresolved.add(f"missing node {current}")
                continue
            members[current] = node.own_hash
            deps, ext, unres = self.edges(current)
            external |= set(ext)
            unresolved |= set(unres)
            stack.extend(d for d in deps if d not in members)
        return {"node": node_id, "hash": digest(["tq-slice-v1", sorted(members.items()), sorted(external),
                                                 sorted(unresolved)]),
                "members": dict(sorted(members.items())), "external": sorted(external),
                "unresolved": sorted(unresolved)}

    def all_nodes(self):
        for path in self.paths:
            for node in self.module(path).nodes.values():
                yield node

    def reverse(self):
        if self._reverse is None:
            reverse = {}
            for node in self.all_nodes():
                for dep in self.edges(node.id)[0]:
                    reverse.setdefault(dep, set()).add(node.id)
            self._reverse = reverse
        return self._reverse

    def callers(self, node_id, limit):
        """Resolved readers of a node: direct, and transitive by breadth-first search."""
        reverse = self.reverse()
        direct = sorted(reverse.get(node_id, ()))
        seen, frontier, depth = {node_id}, [node_id], {}
        level = 0
        module_level = []
        while frontier:
            level += 1
            following = []
            for current in frontier:
                for reader in reverse.get(current, ()):
                    if reader not in seen:
                        seen.add(reader)
                        depth[reader] = level
                        # Module-level code that names the change (a registration, a constant) is reported,
                        # but the walk does not continue to every reader of that module's other names.
                        if reader.endswith("::<module>"):
                            module_level.append(reader)
                        else:
                            following.append(reader)
            frontier = following
        transitive = sorted(depth, key=lambda n: (depth[n], n))
        tests = [n for n in transitive if is_test(n)]
        by_depth = {}
        for n in transitive:
            by_depth[depth[n]] = by_depth.get(depth[n], 0) + 1
        return {"direct": direct, "transitive_count": len(transitive), "by_depth": by_depth,
                "module_level": sorted(module_level)[:limit],
                "transitive": [{"node": n, "depth": depth[n]} for n in transitive[:limit]],
                "transitive_truncated": max(0, len(transitive) - limit),
                "tests": tests[:limit], "test_count": len(tests)}

    def possible_callers(self, node_id, limit):
        """Readers that call a method of the same name on an object whose type is not resolved."""
        node = self.node(node_id)
        if node is None or node.kind != "method":
            return {"count": 0, "sample": []}
        name = node_id.rpartition(".")[2]
        hits = sorted(n.id for n in self.all_nodes() if name in n.called_attrs and n.id != node_id
                      and node_id not in self.edges(n.id)[0])
        return {"count": len(hits), "sample": hits[:limit],
                "why": f"calls .{name}(...) on an object whose type static resolution does not know"}


def changed_nodes(before: Index, after: Index, paths):
    """Node-level changes between two trees for the given .py paths."""
    rows = []
    for path in sorted(p for p in paths if p.endswith(".py")):
        old = before.module(path).nodes if path in before.paths else {}
        new = after.module(path).nodes if path in after.paths else {}
        for qualname in sorted(set(old) | set(new)):
            if qualname.endswith(".<body>"):
                continue   # reported through the class node, which carries the same hash
            o, n = old.get(qualname), new.get(qualname)
            if o and n and o.own_hash == n.own_hash:
                continue
            change = "added" if o is None else "removed" if n is None else "modified"
            rows.append({"node": f"{path}::{qualname}", "change": change, "kind": (n or o).kind,
                         "line": (n or o).line})
    return rows


def guarded_rewrite(index, node_id):
    """Name the tq optimize rule if the function starts with a generated guard call."""
    path, _, qualname = node_id.partition("::")
    try:
        tree = ast.parse(index.raw(path))
    except (SyntaxError, ValueError, OSError):
        return None
    for stmt in tree.body:
        if isinstance(stmt, ast.FunctionDef) and stmt.name == qualname:
            for item in stmt.body[:2]:
                if (isinstance(item, ast.If) and isinstance(item.test, ast.Call)
                        and isinstance(item.test.func, ast.Name) and item.test.func.id.startswith(f"_tq_{qualname}_")):
                    rule = item.test.func.id[len(f"_tq_{qualname}_"):].removesuffix("guard").rstrip("_") or "prefix"
                    return rule
    return None


def _tree_changes(root, base, target_root=None, target_ref=None, exclusions=()):
    """Changed .py paths and node rows of a worktree or ref relative to base."""
    before_snapshot = snapshot_commit(root, base, exclusions)
    if target_ref is not None:
        after_snapshot = snapshot_commit(root, target_ref, exclusions)
        after = Index(root, list(after_snapshot.files), target_ref)
    else:
        after_snapshot = snapshot_worktree(target_root, exclusions)
        after = Index(target_root, list(after_snapshot.files))
    before = Index(root, list(before_snapshot.files), base)
    changes = compare(before_snapshot, after_snapshot)
    paths = changes["added"] + changes["deleted"] + changes["modified"]
    try:
        rows = changed_nodes(before, after, paths)
    finally:
        before.close()
        after.close()
    return changes, rows


def _git(root, *args, check=True):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=check).stdout.strip()


def concurrent_changes(root, ours, upstream, exclusions):
    """Other worktrees' uncommitted-or-committed edits, and new upstream commits, since a common base."""
    sources = []
    head = _git(root, "rev-parse", "HEAD")
    for tree in list_worktrees(root):
        path = Path(tree.get("worktree", ""))
        if not path.exists() or path.resolve() == root.resolve() or "bare" in tree:
            continue
        their_head = tree.get("HEAD")
        base = _git(root, "merge-base", head, their_head, check=False) if their_head else ""
        if not base:
            continue
        _, rows = _tree_changes(root, base, target_root=path, exclusions=exclusions)
        sources.append({"source": f"worktree {path}", "branch": tree.get("branch", "(detached)").removeprefix("refs/heads/"),
                        "since": base, "rows": rows})
    if upstream:
        base = _git(root, "merge-base", head, upstream)
        _, rows = _tree_changes(root, base, target_ref=upstream, exclusions=exclusions)
        sources.append({"source": f"upstream {upstream}", "since": base, "rows": rows})
    overlaps = []
    for source in sources:
        theirs = {row["node"]: row["change"] for row in source["rows"]}
        for change in ours:
            for relation, nodes in [("edits the same code", {change["node"]}),
                                    ("edits code this change reads", set(change["local"]["members"]) - {change["node"]}),
                                    ("edits code that reads this change",
                                     {c["node"] for c in change["global"]["transitive"]})]:
                for node in sorted(nodes & set(theirs)):
                    overlaps.append({"change": change["node"], "source": source["source"],
                                     "branch": source.get("branch"), "relation": relation, "node": node,
                                     "their_change": theirs[node]})
    return [{k: v for k, v in s.items() if k != "rows"} | {"changed_nodes": len(s["rows"])} for s in sources], overlaps


def scope(root: Path, base: str, upstream: str | None, limit: int, exclusions=()):
    commit = _git(root, "rev-parse", "--verify", "--end-of-options", base + "^{commit}")
    before_snapshot = snapshot_commit(root, commit, exclusions)
    after_snapshot = snapshot_worktree(root, exclusions)
    before = Index(root, list(before_snapshot.files), commit)
    after = Index(root, list(after_snapshot.files))
    changes = compare(before_snapshot, after_snapshot)
    paths = changes["added"] + changes["deleted"] + changes["modified"]
    rows = changed_nodes(before, after, paths)
    out = []
    for row in rows:
        node_id = row["node"]
        if row["change"] == "removed":
            local = before.slice(node_id)
            leaf = node_id.rpartition("::")[2].split(".")[-1]
            readers = [n.id for n in after.all_nodes()
                       if any(u.endswith(f" {leaf}") for u in after.edges(n.id)[2])]
            entry = {**row, "local": {"before_hash": local["hash"], "after_hash": None,
                                      "members": list(local["members"]), "external": local["external"],
                                      "unresolved": local["unresolved"]},
                     "global": {"direct": [], "transitive": [], "transitive_count": 0, "transitive_truncated": 0,
                                "tests": [], "test_count": 0,
                                "still_named_by": readers[:limit],
                                "note": "Removed: readers that still name it now fail to resolve"},
                     "possible_callers": {"count": 0, "sample": []}}
        else:
            local = after.slice(node_id)
            before_hash = before.slice(node_id)["hash"] if row["change"] == "modified" else None
            entry = {**row, "local": {"before_hash": before_hash, "after_hash": local["hash"],
                                      "members": list(local["members"]), "external": local["external"],
                                      "unresolved": local["unresolved"]},
                     "global": after.callers(node_id, limit),
                     "possible_callers": after.possible_callers(node_id, limit)}
        rule = guarded_rewrite(after, node_id) if row["kind"] == "function" and row["change"] != "removed" else None
        entry["proof_status"] = ({"kind": "tq optimize rewrite", "rule": rule,
                                  "meaning": "values equal to the original inside the checked scope; callers can still "
                                             "see the unmodeled channels", "unmodeled_channels": UNMODELED_CHANNELS}
                                 if rule else {"kind": "none",
                                               "meaning": "no proof or check recorded; every caller may see a change"})
        out.append(entry)
    # Code whose own text is unchanged but whose local scope changed through something it reads.
    direct = {r["node"] for r in rows}
    reached = {}
    for entry in out:
        for item in entry["global"]["transitive"]:
            if item["node"] not in direct:
                reached.setdefault(item["node"], []).append(entry["node"])
    sources, overlaps = concurrent_changes(root, out, upstream, exclusions)
    before.close()
    after.close()
    return {"schema": SCHEMA, "worktree": str(root), "base": commit, "files": changes,
            "unmodeled_files": [p for p in paths if not p.endswith(".py")],
            "changes": out, "indirectly_affected": {"count": len(reached),
                                                    "sample": dict(sorted(reached.items())[:limit])},
            "concurrent": {"sources": sources, "overlaps": overlaps},
            "limits": ["Static resolution: names, imports, self/cls attributes and class membership. Calls through "
                       "getattr, registries, decorators that replace functions, monkey-patching, C extensions and "
                       "attributes of objects of unknown type are not edges; the last are listed as possible callers.",
                       "Third-party and standard-library code is listed by name, not hashed; a version change there "
                       "does not change a slice hash.",
                       "A slice hash covers code, not data, configuration or environment."]}


def markdown(report, limit):
    lines = [f"# Scope of the changes in `{Path(report['worktree']).name}` since `{report['base'][:10]}`", ""]
    changes = report["changes"]
    if not changes:
        lines += ["No Python function, method, class or module-level code changed.", ""]
    else:
        lines += ["| Change | Kind | Local scope (reads) | Global scope (read by) | Tests reached | Proof | Concurrent |",
                  "|---|---|---|---|---|---|---|"]
        for c in changes:
            conflicts = sum(o["change"] == c["node"] for o in report["concurrent"]["overlaps"])
            g = c["global"]
            proof = c["proof_status"]["kind"] if not c["proof_status"].get("rule") else f"tq optimize ({c['proof_status']['rule']})"
            lines.append(f"| `{c['node']}` | {c['change']} {c['kind']} | {len(c['local']['members'])} nodes, "
                         f"{len(c['local']['external'])} external, {len(c['local']['unresolved'])} unresolved | "
                         f"{len(g['direct'])} direct, {g['transitive_count']} transitive"
                         f"{', ' + str(c['possible_callers']['count']) + ' possible' if c['possible_callers']['count'] else ''} | "
                         f"{g['test_count']} | {proof} | {conflicts or ''} |")
        lines.append("")
    for c in changes:
        lines += [f"## `{c['node']}` ({c['change']} {c['kind']}, line {c['line']})", ""]
        local = c["local"]
        state = ("unchanged" if local["before_hash"] == local["after_hash"] else
                 f"`{(local['before_hash'] or 'none')[:12]}` → `{(local['after_hash'] or 'none')[:12]}`")
        lines += [f"**Local scope**: slice hash {state}.", ""]
        reads = [m for m in local["members"] if m != c["node"]]
        lines += [f"- reads `{m}`" for m in reads[:limit]]
        if len(reads) > limit:
            lines.append(f"- … {len(reads) - limit} more")
        if local["external"]:
            lines.append(f"- external (not hashed): {', '.join(f'`{e}`' for e in local['external'][:limit])}")
        for reason in local["unresolved"][:limit]:
            lines.append(f"- unresolved: {reason}")
        g = c["global"]
        lines += ["", f"**Global scope**: {len(g['direct'])} direct and {g['transitive_count']} transitive readers, "
                      f"{g['test_count']} of them tests.", ""]
        if g.get("by_depth"):
            lines += ["Readers by distance: " + ", ".join(f"{d}: {n}" for d, n in sorted(g["by_depth"].items())), ""]
        if g.get("module_level"):
            lines += ["Module-level code that names it (its other readers are not followed): "
                      + ", ".join(f"`{m}`" for m in g["module_level"]), ""]
        for item in g["transitive"][:limit]:
            lines.append(f"- {'  ' * (item['depth'] - 1)}`{item['node']}` (depth {item['depth']})")
        if g.get("transitive_truncated"):
            lines.append(f"- … {g['transitive_truncated']} more")
        if g.get("still_named_by"):
            lines += [f"- still names it: `{n}`" for n in g["still_named_by"]]
        if c["possible_callers"]["count"]:
            lines.append(f"- possible callers by method name only: {c['possible_callers']['count']} "
                         f"(e.g. {', '.join(f'`{n}`' for n in c['possible_callers']['sample'][:3])})")
        proof = c["proof_status"]
        lines += ["", f"**Proof status**: {proof['kind']}{' (' + proof['rule'] + ' rule)' if proof.get('rule') else ''}"
                      f": {proof['meaning']}."]
        if proof.get("unmodeled_channels"):
            lines.append("Callers can still observe: " + "; ".join(proof["unmodeled_channels"]) + ".")
        overlaps = [o for o in report["concurrent"]["overlaps"] if o["change"] == c["node"]]
        if overlaps:
            lines += ["", "**Concurrent changes**:", ""]
            lines += [f"- {o['source']}{' (' + o['branch'] + ')' if o.get('branch') else ''} {o['relation']}: "
                      f"`{o['node']}` ({o['their_change']})" for o in overlaps]
        lines.append("")
    if report["unmodeled_files"]:
        lines += ["## Files outside the Python graph", "",
                  *[f"- `{p}`" for p in report["unmodeled_files"][:limit]], ""]
    lines += ["## Limits", "", *[f"- {item}" for item in report["limits"]], ""]
    return "\n".join(lines)


def check_certificate(path: Path, worktree: Path | None):
    """Per-function freshness: re-hash only the certified function's slice."""
    certificate = json.loads(path.read_text())
    recorded = certificate.get("slice")
    if not recorded:
        return {"status": "unknown", "reasons": ["certificate records no slice (made before tq scope)"]}
    root = Path(_git(worktree or Path(certificate["applied"]["worktree"]), "rev-parse", "--show-toplevel"))
    observed = snapshot_worktree(root, tuple(certificate.get("exclusions", ())))
    index = Index(root, list(observed.files))
    current = index.slice(recorded["node"])
    old, new = recorded["members"], current["members"]
    reasons = [f"{n} changed" for n in sorted(set(old) & set(new)) if old[n] != new[n]]
    reasons += [f"{n} added to the slice" for n in sorted(set(new) - set(old))]
    reasons += [f"{n} left the slice" for n in sorted(set(old) - set(new))]
    if current["external"] != recorded["external"] or current["unresolved"] != recorded["unresolved"]:
        reasons.append("external or unresolved names changed")
    return {"status": "current" if current["hash"] == recorded["hash"] else "stale", "node": recorded["node"],
            "slice_hash": current["hash"], "reasons": reasons, "worktree": str(root),
            "interpretation": "Freshness of the certified function's static slice only; edits outside it do not "
                              "count, edits reached only dynamically are not seen"}


def main(argv=None):
    parser = argparse.ArgumentParser(prog="tq scope", description=__doc__.split("\n\n")[0])
    parser.add_argument("--base", default="HEAD", help="Commit to compare the worktree against (default HEAD)")
    parser.add_argument("--worktree", type=Path)
    parser.add_argument("--upstream", help="Also report new commits on this ref (e.g. origin/main) that overlap")
    parser.add_argument("--output", type=Path, default=Path("data/cache/scope/latest"))
    parser.add_argument("--limit", type=int, default=25, help="Most callers or members listed per change")
    parser.add_argument("--check-certificate", type=Path, help="Check a tq optimize certificate's slice freshness")
    args = parser.parse_args(argv)
    try:
        if args.check_certificate:
            result = check_certificate(args.check_certificate, args.worktree)
            print(json.dumps(result, indent=2))
            return 0 if result["status"] == "current" else 2
        root = Path(_git(args.worktree or Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
        output = args.output.resolve()
        exclusions = (".pytest_cache",)
        if output.is_relative_to(root):
            exclusions += (output.relative_to(root).as_posix(),)
        report = scope(root, args.base, args.upstream, args.limit, exclusions)
        output.mkdir(parents=True, exist_ok=True)
        (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        (output / "report.md").write_text(markdown(report, args.limit))
        print(json.dumps({"changes": len(report["changes"]),
                          "indirectly_affected": report["indirectly_affected"]["count"],
                          "concurrent_overlaps": len(report["concurrent"]["overlaps"]),
                          "report": str(output / "report.md")}, indent=2))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"tq scope: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
