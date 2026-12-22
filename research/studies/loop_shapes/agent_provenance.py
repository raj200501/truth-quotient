"""The provenance check (provenance.py) on agent-added loops, with each file read whole at its commit.

Usage: python3 agent_provenance.py OUT.json PER_GROUP ROW_GROUP ...

For each row group, existing-accumulator matches among agent-added production loops are found in the
diff snippets (as in agent_prs.py), PER_GROUP of them are drawn at random (seed 2026), and each file
is fetched whole at its commit from raw.githubusercontent.com (public files only; nothing is run).
The loop is located in the file by its parsed form, and provenance.py classifies the accumulator.
"""
from __future__ import annotations

import ast
import collections
import importlib.util
import json
import random
import sys
import textwrap
import time
import urllib.request
import warnings
from pathlib import Path

import fsspec
import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from tq import loop_shapes  # noqa: E402


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


agent_prs, provenance = load("agent_prs"), load("provenance")


def fetch(repo, sha, path):
    url = f"https://raw.githubusercontent.com/{repo}/{sha}/{path}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read()
        except Exception as exc:  # noqa: BLE001 - network: retry, then give up on this file
            if getattr(exc, "code", None) == 404:
                return None
            time.sleep(2 ** attempt)
    return None


def main(out, per_group, groups):
    fs = fsspec.filesystem("https")
    meta = pq.read_table(fs.open(agent_prs.BASE + "pull_request.parquet", block_size=1 << 22),
                         columns=["id", "agent", "repo_url"]).to_pandas().set_index("id")
    details = pq.ParquetFile(fs.open(agent_prs.BASE + "pr_commit_details.parquet", block_size=1 << 22))
    rng = random.Random(2026)
    rows, outcomes = [], collections.Counter()
    for g in groups:
        table = details.read_row_group(g, columns=["sha", "pr_id", "filename", "patch"]).to_pandas()
        table = table[table.filename.fillna("").str.endswith(".py") & table.patch.notna()]
        candidates, seen = [], set()
        for sha, pr_id, filename, patch in table.itertuples(index=False):
            if agent_prs.is_test(filename):
                continue
            for snippet, offset in agent_prs.added_loops(patch):
                try:
                    function = ast.parse("def _s():\n" + textwrap.indent(snippet, "    ")).body[0]
                except (SyntaxError, ValueError, RecursionError):
                    continue
                for m in loop_shapes.find(function):
                    if not m.get("existing_accumulator"):
                        continue
                    loop = next(n for n in ast.walk(function) if isinstance(n, (ast.For, ast.While))
                                and n.lineno == m["line"])
                    key = (pr_id, filename, ast.dump(loop))
                    if key not in seen:
                        seen.add(key)
                        candidates.append((sha, pr_id, filename, ast.dump(loop), m["shape"]))
        for sha, pr_id, filename, dump, shape in rng.sample(candidates, min(per_group, len(candidates))):
            repo_url = meta.repo_url.get(pr_id)
            agent = meta.agent.get(pr_id)
            repo = repo_url.split("/repos/")[-1] if isinstance(repo_url, str) else None
            source = fetch(repo, sha, filename) if repo else None
            if source is None:
                outcomes["file not fetched"] += 1
                continue
            try:
                module = ast.parse(source)
            except (SyntaxError, ValueError):
                outcomes["file does not parse"] += 1
                continue
            found = None
            for function in (n for n in ast.walk(module) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))):
                for loop in (n for n in ast.walk(function) if isinstance(n, (ast.For, ast.While))):
                    if ast.dump(loop) == dump:
                        found = (function, loop)
                        break
                if found:
                    break
            if found is None:
                outcomes["loop not found in the file (module level, or changed by a later commit)"] += 1
                continue
            function, loop = found
            checked = [r for r in provenance.check(function, module, loop_shapes.module_bindings(module))
                       if r["line"] == loop.lineno]
            if not checked:
                outcomes["not an existing-accumulator match with the whole function"] += 1
                continue
            outcomes["checked"] += 1
            rows.append({"row_group": g, "agent": agent, "where": f"{repo}@{sha[:10]}/{filename}:{loop.lineno}",
                         **checked[0]})
        print(f"row group {g}: {len(candidates)} candidates, {dict(outcomes)}", file=sys.stderr, flush=True)
    summary = provenance.summarize(rows)
    summary["sampling"] = dict(outcomes)
    summary["by_agent"] = {a: dict(collections.Counter(r["verdict"] for r in rows if r["agent"] == a))
                           for a in sorted({r["agent"] for r in rows})}
    Path(out).write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")


if __name__ == "__main__":
    warnings.simplefilter("ignore", SyntaxWarning)
    main(sys.argv[1], int(sys.argv[2]), [int(g) for g in sys.argv[3:]])
