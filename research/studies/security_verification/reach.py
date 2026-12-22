"""Reach of the module checks of tq security-check and tq optimize on a corpus of Python files, parse-only.

Usage: python3 reach.py CORPUS_DIR > reach.json

Corpus files are parsed (ast.parse), never imported or executed. Run it at the commit before a change and at the
commit after it, and compare the counts.
- security: for each parseable .py file with a call of open(), the reason the module is refused at module level
  (untrusted_binding with an empty function), or null when it is not refused.
- optimize: for each parseable .py file that decodes as UTF-8, a function top_posts is appended, the module is
  rewritten with each rule, and the name check (name_conflicts) runs on the rewritten text; [] means accepted.
"""
import ast
import json
from pathlib import Path
import sys
import warnings

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq import security  # noqa: E402
from tq.optimize import name_conflicts, rewrite_module  # noqa: E402
from tq.python_subset import Unsupported  # noqa: E402

TOP_POSTS = "def top_posts(items, n):\n    return sorted(items, key=lambda p: (-p[0], p[1]))[:n]\n"
EMPTY = ast.parse("def _empty():\n    pass\n").body[0]


def measure(root):
    files, refused, accepted = {}, {}, {}
    for path in sorted(root.rglob("*.py")):
        if path.is_symlink() or not path.is_file():
            continue
        name = path.relative_to(root).as_posix()
        data = path.read_bytes()
        try:
            tree = ast.parse(data, filename=name)
        except (SyntaxError, ValueError, RecursionError):
            continue
        row = files[name] = {}
        if any(security.is_open_call(node) for node in ast.walk(tree)):
            try:
                row["security"] = security.untrusted_binding(tree, EMPTY)
            except RecursionError:
                row["security"] = "RecursionError"
            refused[name] = row["security"]
        try:
            source = data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        for rule in ("prefix", "heap"):
            try:
                text = rewrite_module(source.rstrip("\n") + "\n\n\n" + TOP_POSTS, "top_posts", ["items", "n"],
                                      "tuple", rule)
                row[rule] = name_conflicts(ast.parse(text), "top_posts", rule)
            except (Unsupported, SyntaxError, ValueError, RecursionError) as exc:
                row[rule] = f"error: {type(exc).__name__}: {exc}"
            accepted.setdefault(rule, []).append(row[rule] == [])
    return {"parseable_files": len(files),
            "security": {"files_with_open": len(refused), "refused": sum(r is not None for r in refused.values())},
            "optimize": {rule: {"modules": len(flags), "accepted": sum(flags)} for rule, flags in accepted.items()},
            "files": files}


if __name__ == "__main__":
    warnings.simplefilter("ignore")
    json.dump(measure(Path(sys.argv[1])), sys.stdout, indent=1)
    print()
