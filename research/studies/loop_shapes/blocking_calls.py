"""Which calls stop agent-added loops from being "plain"? Saves, per loop, the calls that block it.

Usage: python3 blocking_calls.py OUT.json [ROW_GROUP ...]   (default 0 12 44: Codex, Claude Code, Copilot)

Same snippets as agent_prs.py. A callee is written as `module.func` when called through a name
that is not assigned in the snippet (`json.dumps`), as `.method` for a method on anything else, and as
`func()` for a bare name. Nothing is executed.
"""
from __future__ import annotations

import ast
import collections
import importlib.util
import json
import sys
import warnings
from pathlib import Path

import fsspec
import pyarrow.parquet as pq

_spec = importlib.util.spec_from_file_location("agent_prs", Path(__file__).with_name("agent_prs.py"))
agent_prs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agent_prs)
shapes = agent_prs.shapes


def callee(call, local):
    f = call.func
    if isinstance(f, ast.Name):
        return f"{f.id}()"
    if isinstance(f, ast.Attribute):
        if isinstance(f.value, ast.Name) and f.value.id not in local and f.value.id != "self":
            return f"{f.value.id}.{f.attr}"
        if isinstance(f.value, ast.Attribute) and isinstance(f.value.value, ast.Name) and f.value.value.id not in local:
            return f"{f.value.value.id}.{f.value.attr}.{f.attr}"
        return f".{f.attr}"
    return "other"


ALLOWED_METHODS = shapes.COLLECTION_METHODS


def blocking(call, local):
    """The callee if this call is outside what `plain` allows, else None.

    Unlike shapes.plain, collection and string methods are allowed on any receiver: an
    accumulator set above the snippet's few lines of context would otherwise look non-local.
    """
    f = call.func
    if isinstance(f, ast.Name) and f.id in shapes.PURE_BUILTINS:
        return None
    if isinstance(f, ast.Attribute) and f.attr in ALLOWED_METHODS:
        return None
    return callee(call, local)


def main(out, groups):
    fs = fsspec.filesystem("https")
    details = pq.ParquetFile(fs.open(agent_prs.BASE + "pr_commit_details.parquet", block_size=1 << 22))
    counts, loops, seen, sets = collections.Counter(), 0, set(), []
    for g in groups:
        table = details.read_row_group(g, columns=["pr_id", "filename", "patch"]).to_pandas()
        table = table[table.filename.fillna("").str.endswith(".py") & table.patch.notna()]
        for pr_id, filename, patch in table.itertuples(index=False):
            if agent_prs.is_test(filename):
                continue
            for snippet, offset in agent_prs.added_loops(patch):
                try:
                    function = ast.parse("def _s():\n" + "\n".join("    " + l for l in snippet.splitlines())).body[0]
                except (SyntaxError, ValueError, RecursionError):
                    continue
                local = shapes.local_names(function)
                for loop in (s for s in function.body if isinstance(s, shapes.LOOPS)):
                    key = (pr_id, filename, ast.dump(loop))
                    if key in seen or shapes.plain(loop, local):
                        continue
                    seen.add(key)
                    loops += 1
                    nodes = list(shapes.own_nodes(loop.body + [getattr(loop, "iter", None) or loop.test]))
                    if any(isinstance(n, ast.Await) for n in nodes):
                        names = {"await"}
                    else:
                        names = {b for n in nodes if isinstance(n, ast.Call) and (b := blocking(n, local))}
                    counts.update(names)
                    sets.append(sorted(names))
        print(f"row group {g}: {loops} non-plain loops", file=sys.stderr, flush=True)
    unblocked_now = sum(not x for x in sets)
    Path(out).write_text(json.dumps({"row_groups": groups, "non_plain_loops": loops,
                                     "plain_once_methods_allowed_on_any_receiver": unblocked_now,
                                     "blocking_callees": counts.most_common(200), "loops": sets}) + "\n")


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    main(sys.argv[1], [int(g) for g in sys.argv[2:]] or [0, 12, 44])
