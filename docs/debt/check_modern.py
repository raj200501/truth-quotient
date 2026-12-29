"""Checks tq/debt/modern.py, which brings two spellings of one thing to one: run both on every such expression in real code.

    python check_modern.py FOLDER..      # folders of Python files

Every name, attribute and call in an expression gives a stand-in, which notes when it is worked out, called and turned into
text.  Both spellings must give the same.  If an expression has nothing to assume, they must also do it in the same order.  (Sets are compared as
sets: their order can differ, which modern.py names as something to assume.)  And with
a mistake planted (two values swapped, a value or a text changed, another conversion) they must come out different.
"""
import ast
import builtins
import collections
import copy
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from tq.debt import modern  # noqa: E402

log = []


class Thing:
    def __init__(self, path):
        self.path = path

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        log.append(("attribute", self.path, name))
        return Thing(f"{self.path}.{name}")

    def __call__(self, *a, **k):
        if (self.path.endswith(".get") and a[1:] == (None,)) or (self.path == "open" and a[1:] in (("r",), ("rt",))):
            a = a[:1]   # what dict.get and open do without it
        log.append(("call", self.path, repr(a), repr(k)))
        return Thing(f"{self.path}({a!r},{k!r})")

    def __getitem__(self, i):
        log.append(("item", self.path, repr(i)))
        return Thing(f"{self.path}[{i!r}]")

    def __iter__(self):
        return iter([Thing(f"first of {self.path}"), Thing(f"second of {self.path}")])

    def __repr__(self):
        return f"<{self.path}>"

    def __str__(self):
        log.append(("text", self.path))
        return f"str {self.path}"

    def __format__(self, spec):
        log.append(("text", self.path))
        return f"str {self.path}" + (f" as {spec}" if spec else "")


class Names(dict):
    def __missing__(self, name):
        if name in ("set", "dict", "list", "IOError", "EnvironmentError", "OSError", "str", "repr"):
            return getattr(builtins, name)
        log.append(("name", name))
        return Thing(name)


def run(e):
    """(the result, what happened in which order) of an expression; None if the stand-ins can't do it"""
    log.clear()
    try:
        got = eval(compile(ast.fix_missing_locations(ast.Expression(copy.deepcopy(e))), "", "eval"), {"__builtins__": {}}, Names())   # noqa: S307
    except Exception:
        return None
    address = re.compile(r" at 0x[0-9a-f]+")   # of lambdas and generators, which are new each time
    return address.sub("", repr(sorted(map(repr, got)) if isinstance(got, set) else got)), tuple(tuple(address.sub("", x) for x in entry) for entry in log)


def happened(entries):
    """What happened, in any order.  To read a variable once more is nothing."""
    return collections.Counter(x for x in entries if x[0] != "name"), {x for x in entries if x[0] == "name"}


def mistakes(e):
    """Copies of an expression with one thing wrong."""
    if isinstance(e, ast.JoinedStr):
        fields = [i for i, v in enumerate(e.values) if isinstance(v, ast.FormattedValue)]
        for i, j in zip(fields, fields[1:]):
            if ast.dump(e.values[i].value) != ast.dump(e.values[j].value):
                new = copy.deepcopy(e)
                new.values[i].value, new.values[j].value = new.values[j].value, new.values[i].value
                yield new
        for i, v in enumerate(e.values):
            new = copy.deepcopy(e)
            if isinstance(v, ast.Constant):
                new.values[i].value += " "
            else:
                new.values[i].conversion = -1 if v.conversion == ord("r") else ord("r")
            yield new
    elif isinstance(e, ast.Dict) and e.keys:
        new = copy.deepcopy(e)
        new.keys[0] = ast.Constant(new.keys[0].value + "_")
        yield new
    elif isinstance(e, ast.Set) and len(e.elts) > 1:
        new = copy.deepcopy(e)
        new.elts.pop()
        yield new


def main():
    count, wrong, seen = collections.Counter(), [], set()
    for top in sys.argv[1:]:
        for folder, _, files in os.walk(top):
            for file in files:
                path = os.path.join(folder, file)
                try:
                    with open(path, encoding="utf-8") as handle:
                        tree = ast.parse(handle.read()) if file.endswith(".py") else ast.Module([], [])
                except (SyntaxError, UnicodeDecodeError, ValueError):
                    continue
                for e in ast.walk(tree):
                    same = modern.Modern(set(), set(), None).found(e) if isinstance(e, ast.expr) and not isinstance(e, ast.Name) else None
                    if not same or hash(ast.dump(e)) in seen:
                        continue
                    seen.add(hash(ast.dump(e)))
                    func = getattr(e, "func", None)
                    kind = type(e).__name__ + " " + (func.id if isinstance(func, ast.Name) else func.attr if func else "%")
                    one, two = run(e), run(same[0])
                    if one is None and two is None:
                        count[kind, "could not be run"] += 1
                        continue
                    ordered = not same[1]
                    good = one and two and one[0] == two[0] and (one[1] == two[1] if ordered else happened(one[1]) == happened(two[1]))
                    count[kind, "the same" + (", in the same order" if ordered else "")] += 1
                    if not good:
                        wrong.append((path, ast.unparse(e), one, two))
                    for bad in mistakes(same[0]):
                        count["mistakes planted"] += 1
                        if run(bad) and run(bad)[0] == one[0]:
                            count["mistakes that make no difference here"] += 1
                        elif ast.dump(modern.Modern(set(), set(), None).run(copy.deepcopy(ast.Expression(e)))) == ast.dump(modern.Modern(set(), set(), None).run(ast.Expression(copy.deepcopy(bad)))):
                            wrong.append((path, "mistake not seen", ast.unparse(e), ast.unparse(bad)))
    for k, n in sorted(count.items(), key=str):
        print(f"{n:,} {k if isinstance(k, str) else ': '.join(k)}")
    if not count:
        sys.exit("nothing checked: no such expressions in " + (", ".join(sys.argv[1:]) or "no folder at all"))
    print(f"{len(wrong)} wrong")
    for w in wrong[:10]:
        print(*w, sep="\n   ")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
