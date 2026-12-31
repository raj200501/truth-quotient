"""Whether running a function on small inputs tells what it should, on the functions of real code (see tq/debt/tried.py).

    python docs/debt/check_tried.py FOLDER ..

Each function that can be tried is compared with itself, which must never differ; with what `tq debt` makes of it, which must
not differ either, though no prover is asked here; and with up to three copies that have a mistake in them, to count how many it finds."""
import argparse
import ast
import collections
import pathlib
import random
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2]), str(pathlib.Path(__file__).resolve().parent)]
from check import changes   # noqa: E402
from tq.debt import cli, rules, tried   # noqa: E402
from tq.debt.model import Module, Unsupported, read   # noqa: E402


class Yes:
    """A checker that agrees with every rewrite, so that a wrong one shows here."""
    def check_flow(self, old, new, name, rebound):
        return {"function": name, "assumes": [], "verdict": "proved", "why": ""}


def takes(module, name):
    try:
        tried.kinds(module.function(name))
        return bool(tried.runnable(module, name))
    except Unsupported:
        return False


def cleaned(text, module, names):
    """(how, the file with functions cleaned, which)"""
    now, _ = cli.tidied(text, names, set(), Yes(), lambda record: None, 100)
    yield "by control flow", Module(now), names
    for name in names:
        try:
            read(module, name)
            cleaner = rules.Cleaner(module, module.functions[name], {})
            now = cleaner.run() and rules.rewritten(text, module.functions[name], cleaner.body)
        except (Unsupported, KeyError):
            continue
        if now:
            yield "by values", Module(now), [name]


def planted(module, name, pick):
    ways, node = [], module.functions[name]
    try:
        for new in changes(node):
            ways.append(new)
    except KeyError:   # `is`, which changes() doesn't know
        pass
    for new in pick.sample(ways, min(3, len(ways))):
        yield Module(ast.unparse(ast.Module([ast.fix_missing_locations(new) if s is node else s for s in module.tree.body], [])))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+")
    count, pick, seen, bad = collections.Counter(), random.Random(1), set(), 0
    for path in sorted(p for folder in parser.parse_args().folders for p in pathlib.Path(folder).rglob("*.py")):
        try:
            text = cli.unix(path.read_bytes().decode())[0]
            module = Module(text)
        except (SyntaxError, ValueError, RecursionError, OSError):
            continue
        new = [n for n, node in module.functions.items() if node.args.args and ast.unparse(node) not in seen]
        seen |= {ast.unparse(module.functions[n]) for n in new}
        names = [n for n in new if takes(module, n)]
        count["functions with parameters"] += len(new)
        count["that can be tried"] += len(names)
        jobs = [("itself", module, n) for n in names]
        if names:
            jobs += [(f"cleaned {how}", now, n) for how, now, some in cleaned(text, module, names) for n in some if ast.dump(now.functions[n]) != ast.dump(module.functions[n])]
        jobs += [("with a mistake", now, n) for n in names for now in planted(module, n, pick)]
        for what, now, name in jobs:
            found = tried.tried(module, now, name)
            says = "not known" if not found or not found.get("same", 1) else "different" if "input" in found else "the same"
            count[f"{what}: {says}"] += 1
            count["inputs of cleaned ones"] += found.get("same", 0) if found and what.startswith("cleaned") else 0
            if says == "different" and what != "with a mistake":
                bad += 1
                print(f"BAD {path} {name}, {what}: {found['why']}")
    for what, n in count.items():
        print(f"{n:,} {what}")
    print(f"{bad} not as expected")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
