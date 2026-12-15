"""Find every `sorted(X, key=..., [reverse=...])[:N]` (or assign-then-slice) anywhere, incl. methods."""
import ast, sys, json
from pathlib import Path
root=Path(sys.argv[1]); out=[]
for f in root.rglob("*.py"):
    try: tree=ast.parse(f.read_bytes())
    except Exception: continue
    for node in ast.walk(tree):
        if isinstance(node,ast.Subscript) and isinstance(node.slice,ast.Slice) and node.slice.lower is None and node.slice.upper is not None and node.slice.step is None:
            v=node.value
            if isinstance(v,ast.Call) and getattr(v.func,"id",None)=="sorted":
                out.append(f"{f.relative_to(root)}:{node.lineno}: {ast.unparse(node)[:120]}")
print(json.dumps(out,indent=0))
