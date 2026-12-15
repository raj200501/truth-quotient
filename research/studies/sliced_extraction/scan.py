"""What stops a proof attempt, strict vs sliced, for every top-level function of a repository.

Usage: python3 scan.py REPO_ROOT [REPO_ROOT ...] > results/scan.json

For each top-level `def` it records:
- strict gate: the strict extractor's module check passes (no module-level code at all);
- sliced gate: nothing in the module or its package initializers can rebind or
  patch a name the function reads (each such name has at most one binding, the
  function is not decorated, no dynamic namespace access); everything else that
  runs at import time is counted as an assumption;
- the outcome of a full extraction in each mode (the IR still covers only
  sort/take ranking functions, so few are expected to extract);
- whether the function contains a loop, recursion, or a loop matching one of
  the Lean-proved idioms with a parameter as the bound.
Repository files are parsed, never imported or executed.
"""
from __future__ import annotations

import ast
import collections
import json
import warnings
from pathlib import Path, PurePosixPath
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq import loop_idioms  # noqa: E402
from tq.merkle import snapshot_worktree  # noqa: E402
from tq.python_subset import FUNCTION_INTERNALS, SourceView, Unsupported, extract, free_names  # noqa: E402

ERRORS = (Unsupported, SyntaxError, ValueError, RecursionError, KeyError, TypeError, AttributeError,
          UnicodeDecodeError, OSError, subprocess.SubprocessError)


def short(reason):
    """Group refusal reasons by their stable prefix (file names and lines removed)."""
    reason = str(reason)
    for marker in (" at ", " is bound at ", ": "):
        if marker in reason:
            reason = reason.split(marker)[0]
    return reason[:90]


def sliced_gate(view, path, node):
    """Module-level gate in sliced mode, independent of what the function body computes."""
    view.used = set()
    facts = view.module_facts(path)
    parts = PurePosixPath(path).parent.parts
    for i in range(1, len(parts) + 1):
        initializer = "/".join(parts[:i]) + "/__init__.py"
        if initializer in view.snapshot.files:
            view.module_facts(initializer)
    if node.decorator_list:
        raise Unsupported("Decorated function (the decorator replaces it)")
    names = {node.name} | free_names(node)
    for module in sorted(view.used):
        module_facts = view.module_facts(module)
        for _line, what, reach in module_facts.dynamic:
            if reach == "any" or module == path:
                raise Unsupported(f"Dynamic namespace access ({what})")
        for _line, root, attribute in module_facts.stores:
            if root in names or attribute in names or attribute in FUNCTION_INTERNALS or (
                    attribute is None and (root is None or root in module_facts.sites)):
                raise Unsupported("Attribute write could patch a name the function reads")
    for name in names:
        if len(facts.sites.get(name, [])) > 1:
            raise Unsupported("A name the function reads is bound more than once")
    effects = []
    for module in sorted(view.used):
        for _line, kind, _text, statement in view.module_facts(module).effects:
            if kind == "local-import":
                files = view.import_files(module, statement)
                if files is not None and set(files) <= view.used:
                    continue
            effects.append(kind)
    return effects


def loop_shape(node):
    loops = any(isinstance(n, (ast.For, ast.While, ast.AsyncFor)) for n in ast.walk(node))
    recursive = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == node.name
                    for n in ast.walk(node))
    params = [a.arg for a in node.args.posonlyargs + node.args.args]
    idiom = False
    for block in [n for n in ast.walk(node) if hasattr(n, "body") and isinstance(n.body, list)]:
        for first, second in zip(block.body, block.body[1:]):
            acc = loop_idioms._empty_list_target(first)
            if acc and any(loop_idioms.match_loop(second, acc, k) for k in params):
                idiom = True
    return loops, recursive, idiom or loop_idioms.is_recursive_take(node)


def scan(root):
    root = root.resolve()
    snapshot = snapshot_worktree(root)
    strict, sliced = SourceView(root, snapshot), SourceView(root, snapshot, sliced=True)
    stats = collections.Counter()
    strict_reasons, sliced_reasons, effects = collections.Counter(), collections.Counter(), collections.Counter()
    extracted = []
    for path in sorted(p for p in snapshot.files if p.endswith(".py")):
        try:
            module = ast.parse(strict.read(path))
        except ERRORS:
            stats["unparseable_files"] += 1
            continue
        stats["files"] += 1
        try:
            strict.bindings(path)
            strict_module_ok, strict_reason = True, None
        except ERRORS as exc:
            strict_module_ok, strict_reason = False, short(exc)
        for node in module.body:
            if not isinstance(node, ast.FunctionDef):
                continue
            stats["functions"] += 1
            loops, recursive, idiom = loop_shape(node)
            stats["with_loop"] += loops
            stats["self_recursive"] += recursive
            stats["idiom_shaped"] += idiom
            if strict_module_ok:
                stats["strict_gate_pass"] += 1
            else:
                strict_reasons[strict_reason] += 1
            try:
                found = sliced_gate(sliced, path, node)
                stats["sliced_gate_pass"] += 1
                stats["sliced_gate_pass_no_assumptions"] += not found
                for kind in set(found):
                    effects[kind] += 1
            except ERRORS as exc:
                sliced_reasons[short(exc)] += 1
            for label, view in (("strict", strict), ("sliced", sliced)):
                try:
                    result = extract(view, path, node.name)
                except ERRORS:
                    continue
                stats[f"{label}_extracted"] += 1
                if label == "sliced":
                    extracted.append({"where": f"{path}:{node.lineno} {node.name}", "ir": result.expression.display(),
                                      "idioms": [i["idiom"] for i in result.idioms],
                                      "assumptions": len(result.assumptions)})
    commit = subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return {"repo": root.name, "commit": commit, "stats": dict(stats),
            "strict_refusals": strict_reasons.most_common(5), "sliced_refusals": sliced_reasons.most_common(6),
            "assumption_kinds_among_sliced_passes": effects.most_common(), "sliced_extracted": extracted}


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)   # old string escapes in scanned code
    repos = [scan(Path(arg)) for arg in sys.argv[1:]]
    totals = collections.Counter()
    for repo in repos:
        totals.update(repo["stats"])
    print(json.dumps({"repos": repos, "totals": dict(totals)}, indent=1))
