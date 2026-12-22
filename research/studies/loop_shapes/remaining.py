"""Why are plain agent-added loops of the value shapes still not recognized?

Usage: python3 remaining.py OUT.json [ROW_GROUP ...]   (default 0 12 44)

Same snippets as agent_prs.py. For each production loop that shapes.py calls plain and gives a value
shape (list build, mapping build, search, fold) but tq/loop_shapes.py does not recognize, the first
matching reason below is counted. Nothing is executed.
"""
from __future__ import annotations

import ast
import collections
import importlib.util
import json
import sys
import textwrap
import warnings
from pathlib import Path

import fsspec
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq import loop_shapes  # noqa: E402

_spec = importlib.util.spec_from_file_location("agent_prs", Path(__file__).with_name("agent_prs.py"))
agent_prs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(agent_prs)
shapes = agent_prs.shapes
VALUE = {"build_list", "build_mapping", "early_exit", "fold"}


def reason(function, loop):
    if isinstance(loop, ast.While):
        return "while loop"
    nodes = list(shapes.own_nodes(loop.body))
    written = loop_shapes._stored(ast.Module(body=loop.body, type_ignores=[])) - set(loop_shapes._target_names(loop.target) or [])
    assigned_before = {n.id for s in function.body if s is not loop and s.lineno < loop.lineno
                       for n in ast.walk(s) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    if any(isinstance(n, (ast.For, ast.While)) for b in loop.body for n in ast.walk(b)):
        return "nested loop"
    if any(isinstance(n, ast.Try) for n in nodes):
        return "try/except in the body"
    for n in nodes:
        if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Subscript) \
                and isinstance(n.targets[0].value, ast.Name) and loop_shapes._uses(n.value, n.targets[0].value.id):
            return "counter or update of a dict entry (d[k] = d.get(k, 0) + 1)"
        if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Subscript):
            return "counter or update of a dict entry (d[k] += 1)"
    if loop.orelse:
        return "for-else"
    if any(w not in assigned_before for w in written) and not any(w in assigned_before for w in written):
        return "accumulator set outside the snippet"
    if any(isinstance(n, ast.If) and n.orelse and not (len(n.orelse) == 1 and isinstance(n.orelse[0], ast.If))
           for n in nodes):
        return "if/else"
    if any(isinstance(n, ast.If) and len(n.orelse) == 1 and isinstance(n.orelse[0], ast.If) for n in nodes):
        return "elif chain"
    exits = sum(isinstance(n, (ast.Return, ast.Break)) for n in nodes)
    if exits > 1:
        return "several exits"
    if len(written) > 2:
        return "three or more names written"
    if any(isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store) for n in nodes):
        return "attribute write"
    return "other"


def main(out, groups):
    fs = fsspec.filesystem("https")
    details = pq.ParquetFile(fs.open(agent_prs.BASE + "pr_commit_details.parquet", block_size=1 << 22))
    counts, examples, seen = collections.Counter(), collections.defaultdict(list), set()
    for g in groups:
        table = details.read_row_group(g, columns=["pr_id", "filename", "patch"]).to_pandas()
        table = table[table.filename.fillna("").str.endswith(".py") & table.patch.notna()]
        for pr_id, filename, patch in table.itertuples(index=False):
            if agent_prs.is_test(filename):
                continue
            for snippet, offset in agent_prs.added_loops(patch):
                try:
                    function = ast.parse("def _s():\n" + textwrap.indent(snippet, "    ")).body[0]
                except (SyntaxError, ValueError, RecursionError):
                    continue
                found = {m["line"] for m in loop_shapes.find(function)}
                local = shapes.local_names(function)
                for loop in (s for s in function.body if isinstance(s, shapes.LOOPS)):
                    key = (pr_id, filename, ast.dump(loop))
                    if key in seen or loop.lineno in found:
                        continue
                    seen.add(key)
                    if shapes.shape(loop)[0] not in VALUE or not shapes.plain(loop, local):
                        continue
                    r = reason(function, loop)
                    counts[r] += 1
                    if len(examples[r]) < 4:
                        examples[r].append(ast.unparse(loop)[:400])
        print(f"row group {g}: {sum(counts.values())} unrecognized plain value loops", file=sys.stderr, flush=True)
    Path(out).write_text(json.dumps({"row_groups": groups, "reasons": counts.most_common(),
                                     "examples": examples}, indent=1) + "\n")


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    main(sys.argv[1], [int(g) for g in sys.argv[2:]] or [0, 12, 44])
