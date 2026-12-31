"""Whether running a function on small inputs tells what it should, on the functions of real code (see tq/debt/tried.py).

    python docs/debt/check_tried.py FOLDER ..

Each function that can be tried is compared with itself, which must never differ; with what `tq debt` makes of it, which must
not differ either, though no prover is asked here; and with up to three copies that have a mistake in them, to count how many it finds."""
import argparse
import ast
import collections
import copy
import os
import pathlib
import random
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2]), str(pathlib.Path(__file__).resolve().parent)]
from check import changes   # noqa: E402
from tq.debt import cli, rules, tidy, tried   # noqa: E402
from tq.debt.model import Module, Unsupported, read   # noqa: E402


class Yes:
    """A checker that agrees with every rewrite, so that a wrong one shows here."""
    def check_flow(self, old, new, name, rebound):
        return {"function": name, "assumes": [], "verdict": "proved", "why": ""}


def takes(module, name):
    try:
        node = tried.method(module, name)[0] if "." in name else module.function(name)
        return bool(tried.runnable(module, node.name, node))
    except Unsupported:
        return False


def cleaned(text, module, names):
    """(how, the file with functions cleaned, which)"""
    now, _ = cli.tidied(text, names, set(), Yes(), lambda record: None, 100)
    yield "by control flow", Module(now), names
    for name in [n for n in names if "." not in n]:
        try:
            read(module, name)
            cleaner = rules.Cleaner(module, module.functions[name], {})
            now = cleaner.run() and rules.rewritten(text, module.functions[name], cleaner.body)
        except (Unsupported, KeyError):
            continue
        if now:
            yield "by values", Module(now), [name]


class Swap(ast.NodeTransformer):
    """A tree with one function in another's place, and the first tree as it was."""
    def __init__(self, old, new):
        self.old, self.new = old, new

    def visit_Module(self, node):
        node.body = [self.visit(s) for s in node.body]
        return node

    def visit_ClassDef(self, node):
        node = copy.copy(node)
        node.body = [self.visit(s) for s in node.body]
        return node

    def visit(self, node):
        return self.new if node is self.old else super().visit(node) if isinstance(node, (ast.Module, ast.ClassDef)) else node


def planted(module, name, pick):
    ways, node = [], tidy.functions(module.tree)[name]
    try:
        for new in changes(node):
            ways.append(new)
    except KeyError:   # `is`, which changes() doesn't know
        pass
    def of_self(f):   # `self` for another name, or a decorator, is no mistake that people make
        return sum(isinstance(n, ast.Name) and n.id == "self" for n in ast.walk(f)), [ast.dump(d) for d in f.decorator_list]
    ways = [new for new in ways if of_self(new) == of_self(node)]
    for new in pick.sample(ways, min(3, len(ways))):
        yield Module(ast.unparse(ast.fix_missing_locations(Swap(node, new).visit(copy.copy(module.tree)))))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folders", nargs="+")
    pool = ThreadPoolExecutor(os.cpu_count() or 1)
    count, pick, seen, bad = collections.Counter(), random.Random(1), set(), 0
    for path in sorted(p for folder in parser.parse_args().folders for p in pathlib.Path(folder).rglob("*.py")):
        try:
            text = cli.unix(path.read_bytes().decode())[0]
            module = Module(text)
        except (SyntaxError, ValueError, RecursionError, OSError):
            continue
        functions = tidy.functions(module.tree)
        new = [n for n, node in functions.items() if (n in module.functions or n.count(".") == 1) and node.args.args and ast.unparse(node) not in seen]
        seen |= {ast.unparse(functions[n]) for n in new}
        names = [n for n in new if takes(module, n)]
        for kind, some in ("functions with parameters", new), ("of them can be tried", names):
            count[kind] += sum("." not in n for n in some)
            count["methods: " + kind] += sum("." in n for n in some)
        jobs = [("itself", module, n) for n in names]
        if names:
            jobs += [(f"cleaned {how}", now, n) for how, now, some in cleaned(text, module, names) for n in some if ast.dump(tidy.functions(now.tree)[n]) != ast.dump(functions[n])]
        jobs += [("with a mistake", now, n) for n in names for now in planted(module, n, pick)]
        for (what, now, name), found in zip(jobs, pool.map(lambda job: tried.tried(module, *job[1:]), jobs)):   # noqa: B023
            says = "not known" if not found or not found.get("same", 1) else "different" if "input" in found else "the same"
            count[f"{'methods' if '.' in name else 'functions'}, {what}: {says}"] += 1
            count["inputs of cleaned ones"] += found.get("same", 0) if found and what.startswith("cleaned") else 0
            if says == "different" and what != "with a mistake":
                bad += 1
                print(f"BAD {path} {name}, {what}: {found['why']}")
    for what, n in sorted(count.items()):
        print(f"{n:,} {what}")
    print(f"{bad} not as expected")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
