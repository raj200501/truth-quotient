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
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

from tq.debt import modern  # noqa: E402

log = []


class Thing:
    def __init__(self, path):
        self._path = path

    def __hash__(self):   # so that a set of them has the same order each time
        return zlib.crc32(self._path.encode())

    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        name = modern.UNITTEST.get(name, name)
        log.append(("attribute", self._path, name))
        return Thing(f"{self._path}.{name}")

    def __getstate__(self):   # else it is that of every object
        return Thing(f"{self._path}.__getstate__()")

    def __call__(self, *a, **k):
        if (self._path.endswith(".get") and a[1:] == (None,)) or (self._path == "open" and a[1:] in (("r",), ("rt",))):
            a = a[:1]   # what dict.get and open do without it
        log.append(("call", self._path, repr(a), repr(k)))
        return Thing(f"{self._path}({a!r},{k!r})")

    def __getitem__(self, i):
        log.append(("item", self._path, repr(i)))
        return Thing(f"{self._path}[{i!r}]")

    def __add__(self, other):   # as the list, tuple or text that it is assumed to be
        return f"{self}{other}" if isinstance(other, str) else type(other)(self) + other if isinstance(other, (list, tuple)) else Sum(self, other) if isinstance(other, Thing) else NotImplemented

    def __radd__(self, other):
        return f"{other}{self}" if isinstance(other, str) else other + type(other)(self) if isinstance(other, (list, tuple)) else NotImplemented

    def __iter__(self):
        return iter([Thing(f"first of {self._path}"), Thing(f"second of {self._path}")])

    def __repr__(self):
        return f"<{self._path}>"

    def __str__(self):
        log.append(("text", self._path))
        return f"str {self._path}"

    def __format__(self, spec):
        log.append(("text", self._path))
        return f"str {self._path}" + (f" as {spec}" if spec else "")


class Sum(Thing):
    """Two stand-ins added up"""

    def __init__(self, one, two):
        super().__init__(f"{one._path} + {two._path}")
        self._both = one, two

    def __iter__(self):
        return (x for part in self._both for x in part)

    def __format__(self, spec=""):   # one that is added to a text is one itself
        return "".join(format(x) for x in self._both)

    __str__ = __format__


class Names(dict):
    def __missing__(self, name):
        if name in ("set", "dict", "list", "tuple", "sorted", "IOError", "EnvironmentError", "OSError", "str", "repr"):
            return getattr(builtins, name)
        if name in ("len", "id", "ord", "int"):
            return lambda *a: log.append(("call", name, repr(a))) or zlib.crc32(repr(a).encode()) % 97   # small, as some texts are made that long
        log.append(("name", name))
        return Thing(name)


class Joined(ast.NodeTransformer):
    """What is given to "".join([..]) turned into the text that it is assumed to be"""

    def visit_Call(self, e):
        e = self.generic_visit(e)
        if isinstance(e.func, ast.Attribute) and e.func.attr == "join" and isinstance(e.func.value, ast.Constant) and e.args and isinstance(e.args[0], (ast.List, ast.Tuple)):
            e.args[0].elts = [ast.JoinedStr([ast.FormattedValue(x, -1)]) for x in e.args[0].elts]
        return e


def run(e):
    """(the result, what happened in which order) of an expression; None if the stand-ins can't do it"""
    log.clear()
    try:
        got = eval(compile(ast.fix_missing_locations(ast.Expression(Joined().visit(copy.deepcopy(e)))), "", "eval"), {"__builtins__": Names()}, Names())   # noqa: S307
    except Exception:
        return None
    address = re.compile(r" at 0x[0-9a-f]+")   # of lambdas and generators, which are new each time
    return address.sub("", repr(sorted(map(repr, got)) if isinstance(got, set) else got)), tuple(tuple(address.sub("", x) for x in entry) for entry in log)


def holds(assumed):
    """Whether what must be a plain str or number is one here.  A stand-in is taken for a str, but can't be a number."""
    what, _, kind = assumed.rpartition(" is a plain ")
    if not what or kind not in ("str", "int", "int or float"):
        return True
    try:
        return isinstance(eval(what, {"__builtins__": {}}, Names()), (str, Thing) if kind == "str" else (int, float))   # noqa: S307
    except Exception:
        return False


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
    elif isinstance(e, (ast.List, ast.Tuple)):
        for i in range(len(e.elts)):
            for elts in (e.elts[:i] + e.elts[i + 1:], e.elts[:i] + e.elts[i:i + 2][::-1] + e.elts[i + 2:]):
                if elts and list(map(ast.dump, elts)) != list(map(ast.dump, e.elts)):
                    yield type(e)(copy.deepcopy(elts), ast.Load())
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
                if not file.endswith(".py"):
                    continue
                try:
                    with open(path, encoding="utf-8") as handle:
                        tree = ast.parse(handle.read())
                except (SyntaxError, UnicodeDecodeError, ValueError, OSError):   # a link to nowhere, too
                    continue
                for e in ast.walk(tree):
                    same = modern.Modern(set(), set(), None).found(e) if isinstance(e, ast.expr) and not isinstance(e, ast.Name) else None
                    if not same or hash(ast.dump(e)) in seen:
                        continue
                    seen.add(hash(ast.dump(e)))
                    func = getattr(e, "func", None)
                    kind = type(e).__name__ + " " + (func.id if isinstance(func, ast.Name) else func.attr if func else type(e.op).__name__ if hasattr(e, "op") else "")
                    one, two = run(e), run(same[0])
                    if one is None and two is None:
                        count[kind, "could not be run"] += 1
                        continue
                    ordered = not same[1]
                    good = one and two and one[0] == two[0] and (one[1] == two[1] if ordered else happened(one[1]) == happened(two[1]))
                    count[kind, "the same" + (", in the same order" if ordered else "")] += 1
                    if not good and not all(map(holds, same[1])):
                        count[kind, "the same"] -= 1
                        count[kind, "what it assumes isn't so here"] += 1
                        continue
                    if not good:
                        wrong.append((path, ast.unparse(e), one, two))
                    if one is None:
                        continue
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
