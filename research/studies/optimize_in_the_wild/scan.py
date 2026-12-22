"""Run tq's extractor over every top-level function of a repo; report matches and near-misses."""
import ast, collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tq.merkle import snapshot_worktree
from tq.python_subset import SourceView, Unsupported, extract, REFERENCE

root = Path(sys.argv[1]).resolve()
snap = snapshot_worktree(root)
view = SourceView(root, snap)
stats = collections.Counter(); reasons = collections.Counter(); near = []; hits = []
for path in sorted(p for p in snap.files if p.endswith(".py")):
    try:
        mod = ast.parse((root/path).read_bytes())
    except Exception:
        stats["unparseable_files"] += 1; continue
    stats["files"] += 1
    for node in mod.body:
        if not isinstance(node, ast.FunctionDef):
            continue
        stats["functions"] += 1
        src = ast.unparse(node)
        shaped = "sorted(" in src and "[:" in src   # "sort then slice" shape, any key
        stats["sort_and_slice_shape"] += shaped
        try:
            ex = extract(view, path, node.name)
        except (Unsupported, Exception) as e:
            r = str(e).split(":")[0][:90]
            reasons[r] += 1
            if shaped:
                near.append({"where": f"{path}:{node.lineno} {node.name}", "reason": str(e)[:160]})
            continue
        stats["extracted"] += 1
        row = {"where": f"{path}:{node.lineno} {node.name}", "ir": ex.expression.display(),
               "is_reference": ex.expression == REFERENCE, "cost_faithful": ex.cost_faithful}
        hits.append(row)
print(json.dumps({"repo": root.name, "stats": stats, "extracted": hits, "near_misses": near[:15],
                  "top_rejections": reasons.most_common(6)}, indent=1))
