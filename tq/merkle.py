"""Content-addressed evidence inputs, including dirty Git worktrees.

Hashes identify observed bytes and executable modes, not semantic correctness or
authenticity. A directory tree is not a program dependency graph. Reusing a check
also requires an unchanged approved suite, execution context, and complete input
scope. This prototype does not establish that scope's completeness.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import subprocess


def digest(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def _git(root: Path, *args: str, input: bytes | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(root), *args], input=input,
                          capture_output=True, check=True).stdout


def _excluded(path: str, exclusions: tuple[str, ...]) -> bool:
    return any(path == p.rstrip("/") or path.startswith(p.rstrip("/") + "/")
               for p in exclusions)


def _leaf(raw: bytes, mode: str) -> str:
    return digest(["tq-file-v1", mode, hashlib.sha256(raw).hexdigest()])


@dataclass
class Snapshot:
    root: str
    files: dict[str, str]
    directories: dict[str, str]
    unknown: dict[str, str]

    def to_dict(self) -> dict:
        return asdict(self)


def _tree(files: dict[str, str], unknown: dict[str, str] | None = None) -> Snapshot:
    """Hash sorted child names and tagged child digests, up to the root."""
    unknown = unknown or {}
    children: dict[str, dict[str, tuple[str, str]]] = {"": {}}
    for path, content_hash in sorted(files.items()):
        parts = PurePosixPath(path).parts
        for i in range(len(parts) - 1):
            parent, child = "/".join(parts[:i]), "/".join(parts[:i + 1])
            children.setdefault(parent, {})[parts[i]] = ("directory", child)
            children.setdefault(child, {})
        parent = "/".join(parts[:-1])
        children.setdefault(parent, {})[parts[-1]] = ("file", content_hash)
    directories = {}
    for parent in sorted(children, key=lambda p: (p.count("/"), len(p)), reverse=True):
        entries = [[name, kind, directories[value] if kind == "directory" else value]
                   for name, (kind, value) in sorted(children[parent].items())]
        directories[parent] = digest(["tq-directory-v1", entries])
    return Snapshot(directories[""], files, directories, unknown)


def snapshot_paths(root: Path, paths: list[str] | tuple[str, ...]) -> Snapshot:
    """Snapshot explicit inputs; missing paths are recorded as unknown.

    Symlinks are fingerprinted without following them. Their runtime targets and
    submodule contents require separate collection, so remain unknown here.
    """
    root = root.resolve()
    files, unknown = {}, {}
    for name in sorted(set(paths)):
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or not relative.parts:
            raise ValueError("Snapshot paths must be nonempty relative paths")
        path = root.joinpath(*relative.parts)
        if any(root.joinpath(*relative.parts[:i]).is_symlink() for i in range(1, len(relative.parts))):
            unknown[name] = "symlinked parent; target not collected"
            continue
        try:
            mode = path.lstat().st_mode
            if stat.S_ISLNK(mode):
                files[name] = _leaf(os.fsencode(os.readlink(path)), "120000")
                unknown[name] = "symlink target content not collected"
            elif stat.S_ISREG(mode):
                files[name] = _leaf(path.read_bytes(), "100755" if mode & 0o111 else "100644")
            else:
                unknown[name] = "non-file input; submodules require separate snapshots"
        except OSError as exc:
            unknown[name] = type(exc).__name__
    return _tree(files, unknown)


def snapshot_worktree(root: Path, exclusions: tuple[str, ...] = ()) -> Snapshot:
    """Include tracked files and unignored untracked files; never write Git state."""
    names = _git(root, "ls-files", "--cached", "--others", "--exclude-standard", "-z")
    paths = [os.fsdecode(p) for p in names.split(b"\0") if p]
    return snapshot_paths(root, [p for p in paths if not _excluded(p, exclusions)])


def snapshot_commit(root: Path, ref: str, exclusions: tuple[str, ...] = ()) -> Snapshot:
    """Read Git objects without checking out or modifying the index."""
    commit = _git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
    entries = []
    unknown = {}
    for row in _git(root, "ls-tree", "-rz", "--full-tree", commit.decode()).split(b"\0"):
        if not row:
            continue
        meta, raw_name = row.split(b"\t", 1)
        mode, kind, oid = meta.split()
        name = os.fsdecode(raw_name)
        if _excluded(name, exclusions):
            continue
        if kind != b"blob":
            unknown[name] = "submodule contents not collected"
            continue
        entries.append((name, mode.decode(), oid))
    batch = _git(root, "cat-file", "--batch", input=b"".join(oid + b"\n" for _, _, oid in entries))
    stream, files = io.BytesIO(batch), {}
    for name, mode, _ in entries:
        _, kind, raw_size = stream.readline().split()
        size = int(raw_size)
        raw = stream.read(size)
        if kind != b"blob" or len(raw) != size or stream.read(1) != b"\n":
            raise ValueError("Unexpected Git object response")
        files[name] = _leaf(raw, mode)
        if mode == "120000":
            unknown[name] = "symlink target content not collected"
    return _tree(files, unknown)


def compare(before: Snapshot, after: Snapshot) -> dict[str, list[str]]:
    old, new = set(before.files), set(after.files)
    return {"added": sorted(new - old), "deleted": sorted(old - new),
            "modified": sorted(p for p in old & new if before.files[p] != after.files[p])}


def list_worktrees(root: Path) -> list[dict[str, str]]:
    trees, current = [], {}
    for raw in _git(root, "worktree", "list", "--porcelain", "-z").split(b"\0"):
        if not raw:
            if current:
                trees.append(current)
                current = {}
            continue
        key, _, value = os.fsdecode(raw).partition(" ")
        current[key] = value
    if current:
        trees.append(current)
    return trees


def python_impact(root: Path, inputs: Snapshot, changed: list[str]) -> dict:
    """Conservative hints from literal Python imports, never a safe test selector.

    Directory hierarchy does not express dependencies. This separate, incomplete
    graph demonstrates the extra semantic layer that evidence reuse needs.
    A Python file whose source could not be read or parsed may import anything,
    so it counts as possibly affected, and so do the files that import it.
    """
    def module_name(path):
        parts = list(PurePosixPath(path).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        return ".".join(parts)

    # A path the snapshot could not read (only in inputs.unknown) is a Python file whose imports are unknown too.
    paths = sorted(p for p in set(inputs.files) | set(inputs.unknown) | set(changed) if p.endswith(".py"))
    modules = {module_name(p): p for p in paths}
    dependencies = {}
    unknown = {}
    unread = set()
    for path in paths:
        if path not in inputs.files or path in inputs.unknown:
            unknown[path] = "Source absent or incomplete"
            unread.add(path)
            continue
        try:
            tree = ast.parse((root / path).read_bytes(), filename=path)
        except (OSError, SyntaxError, ValueError, RecursionError) as exc:
            # RecursionError: Python 3.11's parser gives up on deeply nested expressions that later versions parse.
            unknown[path] = type(exc).__name__
            unread.add(path)
            continue
        current = module_name(path)
        package = current if path.endswith("/__init__.py") else current.rpartition(".")[0]
        imported = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.level:
                    parts = package.split(".") if package else []
                    prefix = ".".join(parts[:len(parts) - node.level + 1])
                    target = ".".join(p for p in (prefix, node.module) if p)
                else:
                    target = node.module or ""
                imported.add(target)
                imported.update(target + "." + alias.name for alias in node.names if alias.name != "*")
            elif isinstance(node, ast.Call):
                function = node.func
                if ((isinstance(function, ast.Name) and function.id in {"__import__", "eval", "exec"}) or
                        (isinstance(function, ast.Attribute) and function.attr == "import_module")):
                    unknown[path] = "Dynamic execution/import heuristic; dependencies incomplete"
        resolved = set()
        for name in imported:
            parts = name.split(".")
            for i in range(1, len(parts) + 1):
                match = modules.get(".".join(parts[:i]))
                if match and match != path:
                    resolved.add(match)
        dependencies[path] = sorted(resolved)
    affected = set(p for p in changed if p.endswith(".py")) | unread
    while True:
        expanded = affected | {p for p, imports in dependencies.items() if affected.intersection(imports)}
        if expanded == affected:
            break
        affected = expanded
    return {"literal_import_dependencies": dependencies, "possibly_affected_python_paths": sorted(affected),
            "possibly_affected_tests": sorted(p for p in affected if PurePosixPath(p).name.startswith("test_")
                                              or PurePosixPath(p).name.endswith("_test.py")),
            "unknown": unknown,
            "limitations": "Literal imports under repository-root module names only; misses path aliases, plugins, runtime data, non-Python code, and many dynamic dependencies. A Python file that could not be read or parsed counts as possibly affected, with the files that import it. Not proof of test coverage or a complete input scope."}


@dataclass
class EvidenceBinding:
    input_root: str
    input_files: dict[str, str]
    suite_digest: str
    context_digest: str
    outcome: str


def bind_evidence(inputs: Snapshot, suite_digest: str, context: dict, outcome: str) -> EvidenceBinding:
    if inputs.unknown or not inputs.files or not suite_digest or not context:
        raise ValueError("Cannot bind incomplete observed inputs, suite, or context")
    if outcome not in {"pass", "fail"}:
        raise ValueError("A binding needs an observed pass or fail")
    return EvidenceBinding(inputs.root, dict(inputs.files), suite_digest, digest(context), outcome)


def assess_evidence(binding: EvidenceBinding | None, inputs: Snapshot,
                    suite_digest: str | None, context: dict | None) -> dict:
    """Assess freshness only. A current passing result is not a correctness proof."""
    if binding is None:
        return {"status": "missing", "reasons": ["no bound independent result"]}
    if inputs.unknown or not inputs.files or not suite_digest or not context:
        return {"status": "unknown", "reasons": ["incomplete observed inputs, suite, or context"]}
    reasons = []
    if inputs.root != binding.input_root:
        reasons.append("input tree changed")
    if suite_digest != binding.suite_digest:
        reasons.append("approved suite changed")
    if digest(context) != binding.context_digest:
        reasons.append("execution context changed")
    changes = compare(_tree(binding.input_files), inputs)
    return {"status": "stale" if reasons else "current", "reasons": reasons,
            "observed_outcome": binding.outcome, "input_changes": changes,
            "interpretation": "freshness of declared evidence; residual failure risk unestimated"}
