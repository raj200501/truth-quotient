"""Loops that coding agents add to Python files in their pull requests (AIDev).

Usage: python3 agent_prs.py OUT.json [ROW_GROUP ...]

Data: AIDev (hao-li/AIDev, public), table pr_commit_details: one row per commit and file, with the
unified-diff patch. Only the columns pr_id, filename and patch are read, over HTTP range requests,
from the row groups given (default: 0, 10, 20, 30, 40, 50 of 61). PR metadata (agent, title) comes
from pull_request (AIDev-pop, 361k PRs).

A loop counts as agent-written when its header line (`for ...:`, `async for ...:`, `while ...:`)
is an added line of the patch. Its block is the new-side lines below it that are indented further,
plus a one-line `return` right after it at its indent (which closes a search);
up to five new-side lines just above it at the same indent are kept, so that an accumulator set
before the loop can be seen. The snippet is dedented, wrapped in a function and parsed; then the
loop is given a shape and the "plain" tag by shapes.py and checked by tq/loop_shapes.py. A loop that
appears in several commits of one PR (same file, same code) is counted once. Nothing is executed.
"""
from __future__ import annotations

import ast
import collections
import importlib.util
import json
import re
import sys
import textwrap
import warnings
from pathlib import Path

import fsspec
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq import loop_shapes  # noqa: E402

_spec = importlib.util.spec_from_file_location("shapes", Path(__file__).with_name("shapes.py"))
shapes = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(shapes)

BASE = "https://huggingface.co/datasets/hao-li/AIDev/resolve/main/"
HEADER = re.compile(r"^(\s*)(async\s+for|for|while)\b.*:\s*(#.*)?$")
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@")
PERF = re.compile(r"\b(perf|performance|optimi[sz]\w*|speed\s*up|faster|latency|slow)\b", re.I)


def is_test(path):
    return any(part.startswith("test") or part in {"tests", "testing", "conftest.py"} for part in Path(path).parts)


def new_side(patch):
    """Hunks as lists of (added, text) for every line on the new side."""
    hunks, current = [], None
    for line in patch.splitlines():
        if HUNK.match(line):
            current = []
            hunks.append(current)
        elif current is not None and line[:1] in {"+", " "}:
            current.append((line[0] == "+", line[1:]))
        elif current is not None and line == "":
            current.append((False, ""))
    return hunks


def indent(text):
    return len(text) - len(text.lstrip(" \t"))


def added_loops(patch):
    for lines in new_side(patch):
        for i, (added, text) in enumerate(lines):
            match = HEADER.match(text)
            if not added or not match:
                continue
            base = indent(text)
            end = i + 1
            while end < len(lines) and (not lines[end][1].strip() or indent(lines[end][1]) > base):
                end += 1
            # A one-line `return` right after the loop, at its indent, closes a search.
            if end < len(lines) and indent(lines[end][1]) == base and lines[end][1].strip().startswith("return") \
                    and not lines[end][1].rstrip().endswith(("(", "[", "{", ",", "\\")):
                end += 1
            start = i
            while start > 0 and i - start < 5 and lines[start - 1][1].strip() and indent(lines[start - 1][1]) == base \
                    and not lines[start - 1][1].rstrip().endswith(":"):
                start -= 1
            snippet = textwrap.dedent("\n".join(t for _, t in lines[start:end]))
            yield snippet, i - start


def analyse(snippet, offset):
    try:
        function = ast.parse("def _snippet():\n" + textwrap.indent(snippet, "    ")).body[0]
    except (SyntaxError, ValueError, RecursionError):
        return None
    loops = [s for s in function.body if isinstance(s, shapes.LOOPS)]
    if not loops:
        return None
    loop = loops[-1] if offset else loops[0]
    for s in function.body:
        if isinstance(s, shapes.LOOPS) and s.lineno == offset + 2:
            loop = s
    kind, sub = shapes.shape(loop)
    # The snippet is the loop, up to five lines above it and a `return` right after it, wrapped in a function, so
    # find() gets neither bindings nor the module. Not known here: the file's imports (a module name in a contract
    # call is assumed to be the standard-library module, and the contract text says so); what the module binds at
    # top level (a builtin or module name rebound there is not seen, and the assumptions name it); and the rest of
    # the real function (names it binds outside the snippet, and reads of the loop's names after the snippet).
    recognized = [m for m in loop_shapes.find(function) if m["line"] == loop.lineno]
    return {"key": ast.dump(loop), "shape": kind, "sub": sub, "plain": shapes.plain(loop, shapes.local_names(function)),
            "while": isinstance(loop, ast.While),
            "recognized": ("pair" if len(recognized) > 1 else recognized[0]["shape"]) if recognized else None,
            "contracts": bool(recognized and recognized[0]["contracts"]), "effects": bool(recognized and recognized[0]["effects"]),
            "existing": (recognized[0].get("accumulator_evidence") if recognized and recognized[0].get("existing_accumulator")
                         else None)}


def main(out, groups):
    fs = fsspec.filesystem("https")
    meta = pq.read_table(fs.open(BASE + "pull_request.parquet", block_size=1 << 22),
                         columns=["id", "agent", "title"]).to_pandas().set_index("id")
    details = pq.ParquetFile(fs.open(BASE + "pr_commit_details.parquet", block_size=1 << 22))
    seen, loops = set(), []
    prs, python_prs, unparsed = set(), set(), 0
    for g in groups:
        table = details.read_row_group(g, columns=["pr_id", "filename", "patch"]).to_pandas()
        prs.update(table.pr_id.unique().tolist())
        table = table[table.filename.fillna("").str.endswith(".py") & table.patch.notna()]
        python_prs.update(table.pr_id.unique().tolist())
        for pr_id, filename, patch in table.itertuples(index=False):
            for snippet, offset in added_loops(patch):
                found = analyse(snippet, offset)
                if found is None:
                    unparsed += 1
                    continue
                key = (pr_id, filename, found.pop("key"))
                if key in seen:
                    continue
                seen.add(key)
                row = meta.loc[pr_id] if pr_id in meta.index else None
                loops.append({**found, "pr_id": int(pr_id), "test": is_test(filename),
                              "agent": None if row is None else row.agent,
                              "perf": bool(row is not None and isinstance(row.title, str) and PERF.search(row.title))})
        print(f"row group {g}: {len(loops)} loops so far", file=sys.stderr, flush=True)
    result = summarize(loops, prs, python_prs, unparsed, meta, groups)
    Path(out).write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")


def summarize(loops, prs, python_prs, unparsed, meta, groups):
    def count(rows):
        c = collections.Counter(r["shape"] for r in rows)
        c.update(f"{r['shape']}:{r['sub']}" for r in rows if r["sub"])
        return dict(c)
    production = [r for r in loops if not r["test"]]
    in_pop = [p for p in prs if p in meta.index]
    result = {
        "row_groups": groups, "prs_in_sample": len(prs), "prs_in_aidev_pop": len(in_pop),
        "prs_touching_python": len(python_prs),
        "prs_adding_a_production_loop": len({r["pr_id"] for r in production}),
        "loops_added": len(loops), "production_loops_added": len(production), "snippets_unparsed": unparsed,
        "production_shapes": count(production),
        "production_plain": count([r for r in production if r["plain"]]),
        "production_while": sum(r["while"] for r in production),
        "production_recognized": dict(collections.Counter(r["recognized"] for r in production if r["recognized"])),
        "production_recognized_with_contracts": sum(r["contracts"] for r in production),
        "production_recognized_with_effects": sum(r["effects"] for r in production),
        "production_existing_evidence": dict(collections.Counter(r["existing"] for r in production if r["existing"])),
        "production_while_recognized": sum(bool(r["recognized"]) and r["while"] for r in production),
        "production_by_agent": {a: {"loops": len(rs), "recognized": sum(bool(r["recognized"]) for r in rs)}
                                for a, rs in _group(production, "agent").items()},
        "perf_titled": {"prs": len({r["pr_id"] for r in production if r["perf"]}),
                        "loops": sum(r["perf"] for r in production),
                        "recognized": sum(bool(r["recognized"]) for r in production if r["perf"])},
    }
    return result


def _group(rows, key):
    groups = collections.defaultdict(list)
    for r in rows:
        groups[str(r[key])].append(r)
    return groups


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    groups = [int(g) for g in sys.argv[2:]] or [0, 10, 20, 30, 40, 50]
    main(sys.argv[1], groups)
