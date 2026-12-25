"""How many of the standard library's top-level functions `tq debt` can read, and could try to prove.  No tools needed.

  python docs/debt/reach.py"""
import collections
import glob
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from tq.debt import rattle   # noqa: E402
from tq.debt.model import Module, Unsupported, read   # noqa: E402

root, total, readable, provable, why = os.path.dirname(os.__file__), 0, 0, [], collections.Counter()
for path in sorted(glob.glob(os.path.join(root, "**", "*.py"), recursive=True)):
    if any(part in path for part in (os.sep + "test", "site-packages", "dist-packages", "lib2to3")):
        continue
    try:
        with open(path, encoding="utf-8") as handle:
            module = Module(handle.read())
    except (SyntaxError, UnicodeDecodeError):
        continue
    for name in module.functions:
        total += 1
        try:
            function = read(module, name)
            readable += 1
            rattle.crate(function, function, "x")
            provable.append(f"{os.path.relpath(path, root)}:{name}")
        except Unsupported as error:
            why[str(error).split(": ", 1)[-1].split(":")[0][:50]] += 1
print(f"Python {sys.version.split()[0]}: {total} functions, {readable} readable, {len(provable)} that a proof could be tried for")
print("\n".join(provable))
print("most common reasons:", ", ".join(f"{k} ({v})" for k, v in why.most_common(8)))
