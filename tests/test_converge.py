"""`tq converge`: how it reads a rule, and what TLC finds.  The runs with the real Rattle are in docs/debt/converge.txt."""
import ast
import itertools
import os
import subprocess
import sys

import pytest

from tq.debt import converge
from tq.debt.model import Module, Unsupported, read

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(os.path.join(ROOT, "docs", "debt", "replicas.py"), encoding="utf-8") as handle:
    RULES = handle.read()
CLOCK = '''class timetuple(tuple):
    def __lt__(self, other):
        try:
            A, B = self[0], other[0]
            if A and B:
                if A == B:
                    return self[2] < other[2]
                return A < B
            return self[1] < other[1]
        except IndexError:
            return NotImplemented
'''
PARTS = [("clock", "int"), ("timestamp", "int"), ("id", "str")]


class Trusting:
    """In place of TLC and Rattle on the laws."""
    def __init__(self, verdict="proved"):
        self.verdict, self.seen = verdict, []

    def check(self, old, new, name):
        self.seen.append((old, new, name))
        return {"verdict": self.verdict, "why": ""}

    def keep(self, name, files):
        pass


@pytest.fixture
def jar():
    found = os.environ.get("TQ_TLA_JAR")
    if not found:
        pytest.skip("no TLC")
    return found


def of(text, parts=PARTS, name="timetuple.__lt__"):
    text, plain, original = converge.method(text, name, parts)
    return converge.Rule(Module(text), plain, original, name.split(".")[1], [p for p, _ in parts])


@pytest.mark.parametrize("name, right", [("high_water_mark", True), ("add_up", False), ("newest", True), ("newest_no_tie_break", False), ("newest_or_same", False),
                                         ("delete_wins", True), ("within_clock_skew", False)])
def test_the_examples(name, right, jar):
    checker = Trusting()
    r = converge.converge(RULES, name, checker, jar)
    assert r["verdict"] == ("converges" if right else "diverges") and bool(r.get("steps")) == (not right)
    assert len(checker.seen) == (3 if right else 0)


NEAR = '''def f(mess: int, fits: int, wide: int, other_mess: int, other_fits: int, other_wide: int) -> bool:
    apart = mess - other_mess if mess > other_mess else other_mess - mess
    more = fits - other_fits if fits > other_fits else other_fits - fits
    if apart < 50 and more > 20:
        return fits > other_fits
    return (mess, other_fits, other_wide) < (other_mess, fits, wide)
'''   # as charset_normalizer has it


def test_a_rule_that_goes_wrong_only_near_the_numbers_in_it(jar):
    rule = converge.Rule(Module(NEAR), "f")
    assert converge.explore(jar, rule)["steps"] is None
    r = converge.converge(NEAR, "f", Trusting(), jar)
    assert r["verdict"] == "diverges" and len(r["steps"]) >= 3
    better = "def f(mess: int, fits: int, other_mess: int, other_fits: int) -> bool:\n    if mess > 50 and other_mess <= 50:\n        return False\n    return (mess, fits) < (other_mess, other_fits)\n"
    assert converge.hunt(converge.Rule(Module(better), "f")) is None and converge.converge(better, "f", Trusting(), jar)["verdict"] == "converges"


@pytest.mark.parametrize("text, name", [(RULES, "delete_wins"), (RULES, "newest"), (RULES, "high_water_mark"), ("def f(a: bool, b: bool) -> bool:\n    return a or b\n", "f")])
def test_the_laws_are_in_words_that_the_provers_take(text, name):
    rule = converge.Rule(Module(text), name)
    for law, _, params, inlined, _ in rule.laws():
        types = rule.types * 3
        read(Module(f"def {law}({', '.join(f'{p}: {t}' for p, t in zip(params, types))}) -> bool:\n    return {inlined}\n"), law)


FLOATS = "def f(ts: float, node: str, other_ts: float, other_node: str) -> bool:\n    return (ts, node) > (other_ts, other_node)\n"


def test_floats_that_are_only_compared(jar):
    r = converge.converge(FLOATS, "f", Trusting(), jar)
    assert r["verdict"] == "converges" and "ts is a float and not nan (as its annotation says)" in r["assumes"]
    parts = [("clock", "int"), ("timestamp", "float"), ("id", "str")]   # what kombu has
    r = converge.converge(CLOCK, "timetuple.__lt__", Trusting(), jar, parts)
    assert r["verdict"] == "diverges" and "(0, 0.5, 'a')" in r["steps"][0]


@pytest.mark.parametrize("test", ["ts > other_ts + 1", "ts > 0", "ts > other_node", "bool(ts)", "ts", "not ts", "ts + other_ts > other_ts"])
def test_floats_are_not_taken_for_ints(test):
    text = FLOATS.replace("    return", f"    if {test}:\n        return True\n    return")
    assert converge.converge(text, "f", Trusting(), "/no.jar")["verdict"] == "not covered"


def test_no_proof_no_claim(jar):
    r = converge.converge(RULES, "newest", Trusting("not proved"), jar)
    assert r["verdict"] == "not proved" and "never beat each other" in r["why"]


def test_a_method_of_a_library_is_read_from_its_file(jar):
    r = converge.converge(CLOCK, "timetuple.__lt__", Trusting(), jar, PARTS)
    assert r["verdict"] == "diverges" and any("as its class or --parts says" in a for a in r["assumes"])
    lt = converge.real(of(CLOCK))   # and with clocks that differ in a circle: 1 < 2 by clock, and both against none by time
    assert lt(1, 3, "a", 2, 1, "b") and lt(2, 1, "b", 0, 2, "c") and lt(0, 2, "c", 1, 3, "a")


STAMP = '''class Stamp:
    def __gt__(self, other):
        if isinstance(other, Stamp):
            return (self._time, self.inc) > (other._time, other.inc)
        return NotImplemented

    def __lt__(self, other):
        if not isinstance(other, self.__class__):
            return NotImplemented
        if self._time != other._time:
            return self._time < other._time
        return self.inc.__lt__(other.inc)
'''   # as MongoDB's bson.Timestamp, and what other libraries have
TWO = [("_time", "int"), ("inc", "int")]


@pytest.mark.parametrize("name", ["__gt__", "__lt__"])
def test_a_look_at_the_class_of_the_other_one(name, jar):
    checker = Trusting()
    r = converge.converge(STAMP, f"Stamp.{name}", checker, jar, TWO)
    assert r["verdict"] == "converges" and "both updates are a Stamp" in r["assumes"] and len(checker.seen) == 3
    space = {}
    exec(STAMP, space)

    def stamp(time, inc):
        s = space["Stamp"]()
        s._time, s.inc = time, inc
        return s
    ours = converge.real(of(STAMP, TWO, f"Stamp.{name}"))
    for a, b, c, d in [(a, b, c, d) for a in range(3) for b in range(3) for c in range(3) for d in range(3)]:
        assert ours(a, b, c, d) == getattr(stamp(a, b), name)(stamp(c, d))


@pytest.mark.parametrize("old, new", [("isinstance(other, Stamp)", "isinstance(other, Other)"), ("isinstance(other, Stamp)", "isinstance(self, Stamp)"), ("class Stamp:", "def isinstance(a, b):\n    return False\n\n\nclass Stamp:")])
def test_any_other_look_at_a_class_is_not_covered(old, new):
    assert old in STAMP and converge.converge(STAMP.replace(old, new), "Stamp.__gt__", Trusting(), "/no.jar", TWO)["verdict"] == "not covered"


def test_a_typo_that_compares_an_update_with_itself(jar):   # as SniEndPoint of cassandra-driver has it
    r = converge.converge(STAMP.replace("(other._time, other.inc)", "(other._time, self.inc)"), "Stamp.__gt__", Trusting(), jar, TWO)
    assert r["verdict"] == "diverges"


NONE = '''class Box:
    def __lt__(self, other):
        if not isinstance(other, Box):
            return NotImplemented
        if self.value is None and other.value is None:
            return False
        elif self.value is None:
            return True
        elif other.value is None:
            return False
        return self.value < other.value
'''   # as buildbot's NoneComparator


def test_a_part_that_can_be_none(jar):
    checker, parts = Trusting(), [("value", "int?")]
    r = converge.converge(NONE, "Box.__lt__", checker, jar, parts)
    assert r["verdict"] == "converges" and len(checker.seen) == 3 and any("my_value is an int or None" in a for a in r["assumes"]) and not any("_none" in a for a in r["assumes"])
    for _, _, name in checker.seen:   # and each law is one that the provers take
        assert name in ("never_both", "one_wins", "no_circle")
    r = converge.converge(NONE.replace("return True", "return False"), "Box.__lt__", Trusting(), jar, parts)
    assert r["verdict"] == "diverges" and any("None" in s for s in r["steps"])


@pytest.mark.parametrize("test, right", [("self.value != other.value", False), ("self.value is not None and other.value is not None and self.value == other.value", True), ("not self.value == other.value", False)])
def test_what_is_the_same_if_one_is_none(test, right):
    text = f"class Box:\n    def __lt__(self, other):\n        if {test}:\n            return True\n        return False\n"
    plain_text, name, original = converge.method(text, "Box.__lt__", [("value", "int?")])
    rule = converge.Rule(Module(plain_text), name, original, "__lt__", ["value"], (0,))
    converge.agrees(rule)   # for None, and for ints, as Python has it
    assert converge.real(rule)(True, 0, True, 0) is False and converge.real(rule)(False, 0, False, 0) is right


@pytest.mark.parametrize("body", ["return self.value < other.value", "return (self.value, 1) == (other.value, 1)", "return self.value is not None and self.value < other.value"])
def test_none_where_python_would_raise(body, jar):
    r = converge.converge(f"class Box:\n    def __lt__(self, other):\n        {body}\n", "Box.__lt__", Trusting(), jar, [("value", "int?")])
    assert r["verdict"] == "not covered" and ("TypeError" in r["why"] or "can be None" in r["why"])


BOUND = '''class Bound:
    def __lt__(self, other):
        if not isinstance(other, Bound):
            return NotImplemented
        if self.version is None:
            return other.version is not None
        if other.version is None:
            return False
        if self.version != other.version:
            return self.version < other.version
        return self.inclusive and not other.inclusive
'''   # as LowerBound of packaging
ENDS = [("version", "int?"), ("inclusive", "bool")]


def test_what_holds_for_every_update(jar):
    assert converge.converge(BOUND, "Bound.__lt__", Trusting(), jar, ENDS)["verdict"] == "diverges"   # None with and without inclusive
    given, checker = "version is not None or not inclusive", Trusting()
    r = converge.converge(BOUND, "Bound.__lt__", checker, jar, ENDS, given)
    assert r["verdict"] == "converges" and f"{given}, for every update" in r["assumes"]
    for old, _, name in checker.seen:   # each law holds for what is given, and is only about that
        space = {}
        exec(ast.unparse(old.tree), space)
        n = 2 if name != "no_circle" else 3
        every = [(False, v, i) for v in range(3) for i in (False, True)] + [(True, v, i) for v in range(2) for i in (False, True)]
        for us in itertools.product(every, repeat=n):
            assert space[name](*[x for u in us for x in u])
    wrong = BOUND.replace("return self.inclusive and not other.inclusive", "return False")
    assert converge.converge(wrong, "Bound.__lt__", Trusting(), jar, ENDS, given)["verdict"] == "diverges"


@pytest.mark.parametrize("given", ["version is", "size > 1", "version", "open('x')", "inclusive and other"])
def test_any_other_thing_that_is_given_is_not_covered(given):
    assert converge.converge(BOUND, "Bound.__lt__", Trusting(), "/no.jar", ENDS, given)["verdict"] == "not covered"
    assert converge.converge(RULES, "newest", Trusting(), "/no.jar", (), "inclusive")["verdict"] == "not covered"


HELPS = '''class Range:
    @property
    def low(self):
        return self._low

    def _key(self):
        """what it is sorted by"""
        return self.low, self._high

    def _cmp(self, other):
        if self.low > other.low:
            return 1
        elif self.low < other.low:
            return -1
        return self._high_cmp(other) if self._high != other._high else 0

    def _high_cmp(self, other: "Range") -> int:
        found = self._high < other._high
        if found:
            return -1
        return 1

    def __lt__(self, other):
        return self._key() < other._key()

    def __gt__(self, other):
        return self._cmp(other) > 0

    def __le__(self, other):
        return self._cmp(other) <= 0
'''   # as Poetry's VersionRange, and hlcpy's HLC
HIGH = [("_low", "int"), ("_high", "int")]


@pytest.mark.parametrize("name", ["__lt__", "__gt__", "__le__"])
def test_what_a_method_asks_of_its_own_class(name, jar):
    assert converge.converge(HELPS, f"Range.{name}", Trusting(), jar, HIGH)["verdict"] == "converges"
    space = {}
    exec(HELPS, space)

    def made(low, high):
        x = space["Range"]()
        x._low, x._high = low, high
        return x
    read = of(HELPS, HIGH, f"Range.{name}")
    ours = converge.real(read)
    plain_one = {}
    exec(converge.method(HELPS, f"Range.{name}", HIGH)[0], plain_one)
    for a, b, c, d in itertools.product(range(3), repeat=4):
        want = getattr(made(a, b), name)(made(c, d))
        assert ours(a, b, c, d) == want == plain_one[read.name](a, b, c, d)


@pytest.mark.parametrize("old, new", [("return self._key() < other._key()", "return self._other() < other._other()"), ("return self.low, self._high", "log()\n        return self.low, self._high"),
                                      ("def _key(self):", "def _key(self, more=1):"), ("return self.low, self._high", "return self._key()"), ("    def _key(self):", "    @cached\n    def _key(self):")])
def test_other_helpers_are_not_covered(old, new):
    assert old in HELPS and converge.converge(HELPS.replace(old, new), "Range.__lt__", Trusting(), "/no.jar", HIGH)["verdict"] == "not covered"


def test_many_parts_are_tried_with_some_of_the_updates(jar):
    names = "abcdefg"
    text = f"def first({', '.join(f'{n}: int' for n in names)}, {', '.join(f'o{n}: int' for n in names)}) -> bool:\n    return ({', '.join(names)}) < ({', '.join('o' + n for n in names)})\n"
    r = converge.converge(text, "first", Trusting(), jar)
    assert r["verdict"] == "converges" and "16 of the 128 updates with [0, 1]" in r["bounded"]
    assert converge.converge(text.replace("og)", "g)").replace("od, oe", "od, e"), "first", Trusting(), jar)["verdict"] == "diverges"


def test_two_bools_that_are_compared():
    text = "def f(a: bool, b: int, c: bool, d: int) -> bool:\n    if a != c:\n        return c\n    return b < d\n"
    converge.agrees(converge.Rule(Module(text), "f"))
    assert converge.hunt(converge.Rule(Module(text), "f")) is None


NODE = "from dataclasses import dataclass\n\n\n@dataclass(eq=True, order=True, frozen=True)\nclass Node:\n    addr: str\n    pid: int\n"   # as PyTorch's _NodeDesc


def test_a_dataclass_has_the_order_that_python_gives_it(jar):
    space = {"__name__": "node"}
    exec(NODE, space)
    for name, compare in (("__lt__", lambda a, b: a < b), ("__ge__", lambda a, b: a >= b)):
        text, parts = converge.ordered(NODE, f"Node.{name}")
        ours = converge.real(of(text, parts, f"Node.{name}"))
        for a, p, b, q in [(a, p, b, q) for a in "ab" for p in (1, 2) for b in "ab" for q in (1, 2)]:
            assert ours(a, p, b, q) == compare(space["Node"](a, p), space["Node"](b, q))
    checker = Trusting()
    assert converge.converge(NODE, "Node.__lt__", checker, jar)["verdict"] == "converges" and len(checker.seen) == 3


@pytest.mark.parametrize("old, new", [("order=True", "order=False"), ("pid: int", "pid: bytes"), ("pid: int", "pid: int = field(compare=False)"), ("class Node", "class Node(Base)"), ("@data", "@other\n@data")])
def test_any_other_class_is_not_covered(old, new):
    assert old in NODE and converge.converge(NODE.replace(old, new), "Node.__lt__", Trusting(), "/no.jar")["verdict"] == "not covered"


def test_every_rule_is_compared_with_the_function_as_it_was():
    rule = of(CLOCK)
    converge.agrees(rule)
    rule.original = rule.original.replace("self[2] < other[2]", "self[2] > other[2]")
    with pytest.raises(RuntimeError, match="read wrongly"):
        converge.agrees(rule)


@pytest.mark.parametrize("old, new, why", [
    ("self[2] < other[2]", "self[3] < other[3]", "--parts doesn't name"), ("self[2] < other[2]", "self[-1] < other[2]", "--parts doesn't name"), ("self[2] < other[2]", "hash(self) < hash(other)", "as a whole"),
    ("self[2] < other[2]", "self.host < other.host", "--parts doesn't name"), ("self[2] < other[2]", "self[2] < 'x'", "."), ("self[2] < other[2]", "self[2] < other[1]", "more with a text"),
    ("self[2] < other[2]", "print(A)", "."), ("    def __lt__", "    @cached\n    def __lt__", "no decorator"), ("class timetuple", "class other", "no timetuple"),
    ("A, B = self[0], other[0]", "A, B = self[0], other[0]; A, B = B, A", "swaps"), ("self[2] < other[2]", "A if self[2] else B", ".")])
def test_what_it_can_not_read_it_says(old, new, why):
    assert old in CLOCK
    with pytest.raises(Unsupported, match=why):
        rule = of(CLOCK.replace(old, new))
        raise AssertionError(rule.paths)


@pytest.mark.parametrize("text", ["def f(a: int, b: int, c: int) -> int:\n    return a\n", "def f(a: int, b: str) -> bool:\n    return a > 0\n", "def f(a: str, b: str) -> str:\n    return a + b\n",
                                  "def f(a: int, b: int) -> int:\n    while a < b:\n        a += 1\n    return a\n", "def f(a: list[int], b: list[int]) -> bool:\n    return len(a) > len(b)\n",
                                  "def f(a: int, b: int) -> bool:\n    if a > b:\n        return True\n", "def f(t: int, n: int, u: int, m: int) -> int:\n    return max(t, u)\n",
                                  "def f(a: int, b: int) -> int:\n    return max(min(a, b), 1)\n"])
def test_what_is_no_rule_is_not_covered(text):
    r = converge.converge(text, "f", Trusting(), "/no.jar")
    assert r["verdict"] == "not covered" and r["why"]


@pytest.mark.parametrize("op", ["<", "<=", ">", ">=", "==", "!="])
def test_tuples_compare_as_in_python(op):
    converge.agrees(converge.Rule(Module(f"def f(a: int, b: int, c: int, d: int, e: int, g: int) -> bool:\n    return (a, b, c) {op} (d, e, g)\n"), "f"))


@pytest.mark.parametrize("call", ["max(a, b)", "min(a, b)", "a if a and b else b", "a if not a else b", "b if (a or b) and a > 1 else a"])
def test_max_min_and_truth_as_in_python(call):
    converge.agrees(converge.Rule(Module(f"def f(a: int, b: int) -> int:\n    return {call}\n"), "f"))


def test_a_max_of_the_file_s_own_is_not_python_s():
    rule = converge.Rule(Module("def max(a, b):\n    return a\n\n\ndef f(a: int, b: int) -> int:\n    return max(a, b)\n"), "f")
    assert rule.paths == [((), ("var", "a"))] and converge.real(rule)(1, 2) == 1


def test_the_command(tmp_path, jar):
    def run(*args):
        return subprocess.run([sys.executable, "-m", "tq", "converge", *args], cwd=ROOT, capture_output=True, text=True)
    path = tmp_path / "clocks.py"
    path.write_text(CLOCK)
    bad = run(str(path), "timetuple.__lt__", "--parts", "clock:int,timestamp:int,id:str", "--tla", jar, "--rattle", ROOT)
    assert bad.returncode in (1, 2)   # 2 where there is no Bazel
    assert run(str(path), "timetuple.__lt__", "--parts", "clock:bytes", "--tla", jar).returncode == 2
