"""Where does an "existing accumulator" get its value? A static check of the recognizer's assumption.

For each match that tq/loop_shapes.py reports with `existing_accumulator`, this finds the last
binding of the accumulator's name before the loop, in the enclosing function or at module level,
and classifies it:

  confirmed      a builtin of the kind the write needs: a literal, comprehension or builtin
                 constructor (list, dict, set, defaultdict, OrderedDict, Counter, deque, sorted,
                 str.split ...), or an annotation naming one (list[str], Dict[str, int] ...); for a
                 fold, also int, float, str, bytes, bool
  contradicted   evidence against it: an annotation or constructor naming another class
                 (HTTPMessage, Headers ...), or a builtin of the wrong kind (a set where a list is
                 appended to)
  unknown        no evidence either way: an unannotated parameter, an abstract annotation
                 (Mapping, Sequence, Any), a call's result, an attribute, a loop variable, a global
                 or import with no visible value

Nothing is imported or run. Usage, on repositories: python3 provenance.py REPO_ROOT ... > OUT.json
"""
from __future__ import annotations

import ast
import collections
import json
import subprocess
import sys
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq import loop_shapes  # noqa: E402

binding, classify, annotation_kind, value_kind = (loop_shapes.binding, loop_shapes.classify,
                                                  loop_shapes.annotation_kind, loop_shapes.value_kind)


def check(function, module, bindings=None):
    rows = []
    # module=None: report every existing-accumulator match, contradicted ones included.
    for m in loop_shapes.find(function, bindings, check_evidence=False):
        if not m.get("existing_accumulator"):
            continue
        loop = next(n for n in ast.walk(function) if isinstance(n, (ast.For, ast.While)) and n.lineno == m["line"])
        name = m["accumulator"]
        if name is None:
            continue
        how, evidence = binding(function, module, name, loop.lineno)
        verdict, kind = classify(how, evidence, m["shape"])
        rows.append({"line": m["line"], "shape": m["shape"], "name": name, "binding": how, "verdict": verdict,
                     "evidence": str(kind)})
    return rows


def scan(root):
    files = subprocess.run(["git", "-C", str(root), "ls-files", "*.py"], capture_output=True, text=True).stdout.split()
    rows = []
    for path in sorted(files):
        if any(part.startswith("test") or part in {"tests", "testing", "conftest.py"} for part in Path(path).parts):
            continue
        try:
            module = ast.parse((root / path).read_bytes())
        except (SyntaxError, ValueError, OSError):
            continue
        bindings = loop_shapes.module_bindings(module)
        for node in ast.walk(module):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for row in check(node, module, bindings):
                    rows.append({"where": f"{root.name}/{path}:{row['line']}", **row})
    return rows


def summarize(rows):
    return {"matches": len(rows), "verdicts": dict(collections.Counter(r["verdict"] for r in rows)),
            "bindings": dict(collections.Counter(r["binding"] for r in rows)),
            "contradicted": [r for r in rows if r["verdict"] == "contradicted"],
            "evidence_when_unknown": dict(collections.Counter(r["evidence"] for r in rows if r["verdict"] == "unknown"))}


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    rows = [r for p in sys.argv[1:] for r in scan(Path(p).resolve())]
    json.dump({"summary": summarize(rows), "rows": rows}, sys.stdout, indent=1)
    print()
