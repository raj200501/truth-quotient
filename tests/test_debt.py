"""`tq debt` without its provers: what it reads, how it rewrites, and what it hands to TLC and Rattle.  The runs with the
real TLC and Rattle are in docs/debt/check.log, from docs/debt/check.py."""
import ast
import itertools
import json
import os
import re
import time
import subprocess
import multiprocessing.connection
import struct
import sys

import pytest

from tq.debt import tried, together, model, cli, flow, modern, rattle, rules, tidy, tla
from tq.debt.model import Module, Unsupported, read

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
with open(os.path.join(ROOT, "docs", "debt", "legacy_orders.py"), encoding="utf-8") as handle:
    LEGACY = handle.read()


class Trusting:
    """In place of TLC and Rattle: every change passes, and is kept to be judged by the test."""

    def __init__(self, verdict="proved"):
        self.verdict, self.seen = verdict, []

    def check(self, old, new, name):
        self.seen.append((old, new, name))
        return {"function": name, "verdict": self.verdict, "why": ""}

    def check_flow(self, old, new, name, rebound):
        return {"function": name, "verdict": self.verdict, "why": ""}

    def prepare(self, pieces):
        pass


def clean(text, tmp_path, verdict="proved"):
    path = tmp_path / "old.py"
    path.write_text(text)
    checker = Trusting(verdict)
    now, records = cli.clean(str(path), text, None, checker, lambda record: None)
    return now, {r["function"]: r for r in records}, checker


def inputs(function):
    ints = [-1, 0, 1, 6, 7, 8, 13, 99, 100]
    word = {i: w for i, w in zip(ints, ["closed", "new", "a", "b", "c", "d", "e", "f", "g"])}
    pools = {"int": ints, "bool": [False, True], "list": [list(p) for n in range(4) for p in itertools.product(ints, repeat=n)]}
    text = lambda p, v: v if p not in function.strings else [word[i] for i in v] if isinstance(v, list) else word[v]   # noqa: E731
    for args in itertools.product(*(pools[t] for _, t in function.params)):
        yield [text(p, a) for (p, _), a in zip(function.params, args)]


def test_the_rewrites_of_the_demo_behave_the_same_and_are_clean(tmp_path):
    now, records, _ = clean(LEGACY, tmp_path)
    before, after = {}, {}
    exec(LEGACY, before)
    exec(now, after)
    changed = [n for n, r in records.items() if r["verdict"] == "proved"]
    assert sorted(changed) == ["active_skus", "contains_code", "count_billable", "first_over", "has_sku", "is_allowed", "large_orders", "open_tickets"]
    for name in changed:
        for args in inputs(read(Module(LEGACY), name)):
            assert before[name](*args) == after[name](*args), (name, args)
    assert now.count("AUDIT_MODE") == now.count("USE_NEW_LIMITS") == 1 and "MIN_CENTS = 100" in now
    assert cli.left_over(LEGACY, now) == ["USE_NEW_LIMITS", "AUDIT_MODE"] and cli.left_over(now, now) == []
    assert "# 7 cents is what the old test harness sent" in now and "    return has_sku(codes, code)" in now
    again, records, _ = clean(now, tmp_path)
    assert again == now and {r["verdict"] for r in records.values()} == {"clean", "not covered"}


def test_only_what_is_proved_changes(tmp_path):
    for verdict in ("different", "not proved", "not covered"):
        assert clean(LEGACY, tmp_path, verdict)[0] == LEGACY


def test_a_flag_that_other_code_mentions_stays(tmp_path):
    (tmp_path / "settings.py").write_text("import old\nold.AUDIT_MODE = True\n")
    now, records, _ = clean(LEGACY, tmp_path)
    assert "AUDIT_MODE = False" in now and "if AUDIT_MODE:" in now and "if USE_NEW_LIMITS" not in now


@pytest.mark.parametrize("text, why", [
    ("def f(a):\n    return a / 2\n", "BinOp"),
    ("def f(a):\n    return g(a)\n", "Call"),
    ("def f(a):\n    print(a)\n    return a\n", "Expr statement"),
    ("def f(xs):\n    xs.append(1)\n    return len(xs)\n", "the caller"),
    ("def f(xs):\n    for x in xs:\n        y = x\n    return y\n", "before it is set"),
    ("def f(a):\n    if a > 0:\n        b = 1\n    return b\n", "before it is set"),
    ("def f(xs):\n    for x in xs:\n        n = 1\n    return len(xs) if n else 0\n", "truth of a value"),
    ("def f(a: bool, x: int):\n    if a:\n        n = 1\n    return n if x == 1 else 0\n", "n may be read before it is set"),
    ("def f(a: int, b: bool):\n    return a if b else (a == 1)\n", "returns bool and int"),
    ("def f(a):\n    if a > 0:\n        return 0\n    return False\n", "bool and a number"),
    ("def f(name):\n    return name < 'a'\n", "between int and str"),
    ("def f(a: float):\n    return a > 0\n", "float"),
    ("def f(a, *b):\n    return a > 0\n", "args"),
    ("@cache\ndef f(a):\n    return a > 0\n", "decorators"),
    ("from x import *\ndef f(xs):\n    return len(xs)\n", "rebind len"),
    ("def g():\n    global len\ndef f(xs):\n    return len(xs)\n", "rebind len"),
    ("def f(a):\n    return a > 0\nf = 1\n", "more than once"),
    ("def f(a):\n    return a > 0\ndef f(a):\n    return a < 0\n", "more than once"),
    ("def f(xs):\n    return g(xs)\ndef g(xs):\n    return f(xs)\n", "call each other"),
    ("K = 1\ndef f(a, K):\n    return g(a)\ndef g(a):\n    return a > K\n", "means something else"),
])
def test_code_outside_the_subset_is_refused(text, why):
    with pytest.raises(Unsupported, match=why):
        read(Module(text), "f")


def test_a_name_that_another_function_uses_locally_is_no_obstacle():
    assert read(Module("def g(list):\n    return list\ndef f(xs):\n    return list(xs)\n"), "f").result == "list"


def test_strings_are_numbered_alike_in_both_versions_and_only_compared():
    codes = {}
    a = read(Module("def f(s):\n    if s == 'x':\n        return 'y'\n    return None\n"), "f", (), codes)
    b = read(Module("def f(s):\n    if s != 'x':\n        return None\n    return 'y'\n"), "f", (), codes)
    assert codes == {"x": 0, "y": 1} and a.strings == b.strings == {"s", ""} and a.result == b.result == "opt"
    assert cli.spell([0, 5], codes) == ["x", "other string 5"]


@pytest.mark.parametrize("body, word", [("return any(x == k for x in xs)", "an int or a string"), ("return any(x > k for x in xs)", "an int"),
                                        ("return any(x == 3 and k == x for x in xs)", "an int"),
                                        ("b = 0\n    for x in xs:\n        if x == b:\n            b = k\n    return b", "an int")])
def test_ints_and_strings_are_interchangeable_only_if_no_number_is_involved(body, word):
    assert f"k is {word} (it has no annotation)" in read(Module(f"def f(xs, k):\n    {body}\n"), "f").assumed


def both(old, new):
    codes = {}
    return read(Module(old), "f", (), codes), read(Module(new), "f", (), codes)


FIND = "def f(xs, k):\n    hit = False\n    i = 0\n    while i < len(xs):\n        if xs[i] == k:\n            hit = True\n        i += 1\n    return hit\n"
ANY = "def f(xs, k):\n    return any(x == k for x in xs)\n"


def test_the_two_versions_have_one_contract_and_no_precondition():
    files, plain = rattle.crate(*both(FIND, ANY), "x")
    code = files["src", "lib.rt"]
    assert code.count("ensures { result ≡ specs.answer v_xs.now v_k }") == 2 and "requires" not in code and "ensures" not in plain
    # The spec is the old version's meaning, and nothing in the proof is taken on trust.
    assert "go p_xs p_k (x ∷ rest) s_hit = (cond (eqb_ℤ x p_k) (go p_xs p_k rest true) (go p_xs p_k rest s_hit))" in files["specs", "Lib.antt"]
    assert not any(word in text for text in files.values() for word in ("axiom", "postulate", "sorry", "trust"))


@pytest.mark.parametrize("old, new, why", [
    (ANY, FIND, "no rule for hit"),
    ("def f(a, b):\n    return a + b\n", "def f(a, b):\n    return b + a\n", "arithmetic"),
    ("def f(xs):\n    for x in xs:\n        for y in xs:\n            if x < y:\n                return True\n    return False\n",) * 2 + ("one loop",),
    (FIND.replace("hit = True", "hit = True\n            break"),) * 2 + ("break",),
    (FIND.replace("i = 0", "i = 1"),) * 2 + ("count from 0",),
])
def test_what_the_proof_does_not_cover_is_refused(old, new, why):
    with pytest.raises(Unsupported, match=why):
        rattle.crate(*both(old, new), "x")


def test_tlc_gets_the_numbers_around_those_in_the_code():
    ints, longest = tla.domain(*both(ANY.replace("== k", "== 40"), ANY))
    assert {-1, 0, 1, 39, 40, 41} <= set(ints) and longest >= 3
    module = tla.module(*both(FIND, ANY), ints, longest)
    assert "Same == pc = \"done\" => old_kind = new_kind" in module and "~(old_i >= -Len(p_xs) /\\ old_i < Len(p_xs))" in module


def test_cpython_judges_the_model():
    old, new = Module(FIND), Module(ANY)
    function = read(old, "f")
    right = [([[0, 1], 1], ("value", True), ("value", True))]
    wrong = [([[0, 1], 1], ("value", False), ("value", True))]
    assert cli.run_python(old, new, "f", function, (), right, {}) is None
    assert "CPython gives ['value', True]" in cli.run_python(old, new, "f", function, (), wrong, {})


def test_comments_docstring_and_the_rest_of_the_file_stay():
    text = "import os\n\n\ndef f(xs):\n    '''Doc.'''\n    # why\n    out = []  # start\n    for x in xs:\n        out.append(x)\n    return out\n\n\nX = 1\n"
    module = Module(text)
    cleaner = rules.Cleaner(module, module.functions["f"], {})
    assert cleaner.run()
    assert rules.rewritten(text, module.functions["f"], cleaner.body) == (
        "import os\n\n\ndef f(xs):\n    '''Doc.'''\n    # why\n    # start\n    return list(xs)\n\n\nX = 1\n")


def test_without_its_tools_the_command_says_so(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("TQ_TLA_JAR", raising=False)
    path = tmp_path / "a.py"
    path.write_text(ANY)
    assert cli.main([str(path)]) == 2 and "tla2tools.jar" in capsys.readouterr().err
    assert path.read_text() == ANY


def test_the_recorded_attack_let_nothing_through():
    with open(os.path.join(ROOT, "docs", "debt", "check.log"), encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    assert lines[-1] == "0 not as expected" and not any(line.startswith("BAD") for line in lines)
    assert any("and 0 are proved" in line for line in lines)


# ---- Any function, by its control flow

def one(text, name="f"):
    return tidy.functions(ast.parse(text))[name]


def passes(old, new, rebound=frozenset()):
    """Whether two versions give the same events, by running the source: what TLC and Rattle are then asked to confirm."""
    return all(p.traces(0) == p.traces(1) for p in flow.pieces(flow.own(one(old)), flow.own(one(new)), rebound))


HEAD = "def f(a, b):\n"


@pytest.mark.parametrize("old, new, same", [
    ("    if a():\n        if b.c:\n            d()\n", "    if a() and b.c:\n        d()\n", True),
    ("    if a():\n        if b.c:\n            d()\n", "    if b.c and a():\n        d()\n", False),
    ("    if a():\n        if b.c:\n            d()\n        e()\n", "    if a() and b.c:\n        d()\n    e()\n", False),
    ("    if a:\n        x()\n    elif b:\n        x()\n    else:\n        y()\n", "    if a or b:\n        x()\n    else:\n        y()\n", True),
    ("    if a is b:\n        return True\n    return False\n", "    return a is b\n", True),
    ("    if a == b:\n        return True\n    return False\n", "    return a == b\n", False),   # __eq__ may return anything
    ("    if not a(b):\n        return False\n    return True\n", "    return a(b)\n", False),
    ("    if isinstance(a, b):\n        return False\n    return True\n", "    return not isinstance(a, b)\n", True),
    ("    if a in b:\n        pass\n    else:\n        c()\n", "    if a not in b:\n        c()\n", True),
    ("    if a > b:\n        pass\n    else:\n        c()\n", "    if a <= b:\n        c()\n", False),    # not so for nan
    ("    a()\n    return\n", "    a()\n", True),
    ("    for x in a:\n        b(x)\n        continue\n", "    for x in a:\n        b(x)\n", True),
    ("    for x in a:\n        b(x)\n        break\n", "    for x in a:\n        b(x)\n", False),
    ("    for x in a:\n        if x:\n            continue\n        b(x)\n", "    for x in a:\n        if not x:\n            b(x)\n", True),
    ("    try:\n        a()\n    except E:\n        if a:\n            if b:\n                raise\n", "    try:\n        a()\n    except E:\n        if a and b:\n            raise\n", True),
    ("    if a:\n        return 1\n    elif b():\n        raise E\n    else:\n        c()\n    d()\n", "    if a:\n        return 1\n    if b():\n        raise E\n    c()\n    d()\n", True),
    ("    if a:\n        c()\n    else:\n        d()\n", "    if a:\n        c()\n    d()\n", False),
    ("    if a:\n        if b:\n            return 1\n    else:\n        d()\n", "    if a:\n        if b:\n            return 1\n    d()\n", False),
    ("    x = not a in b\n", "    x = a not in b\n", True),
    ("    x = not a in b\n", "    x = a in b\n", False),
    ("    a()\n    b()\n", "    b()\n    a()\n", False),
    ("    b()\n    return a\n    return []\n", "    b()\n    return a\n", True),    # the last line never runs
    ("    for x in a:\n        b()\n        continue\n        c()\n", "    for x in a:\n        b()\n        continue\n", True),
    ("    if a:\n        return 1\n    else:\n        raise b\n    c()\n", "    if a:\n        return 1\n    else:\n        raise b\n", True),
    ("    if a:\n        return 1\n    return []\n", "    if a:\n        return 1\n", False),    # but this one does
    ("    if a():\n        b()\n    if a():\n        b()\n", "    if a():\n        b()\n        b()\n", False),   # a() may change its mind
])
def test_two_versions_are_the_same_if_they_do_the_same_in_the_same_order(old, new, same):
    assert passes(HEAD + old, HEAD + new) is same


@pytest.mark.parametrize("old, new, why", [
    (HEAD + "    return\n    yield\n", HEAD + "    return\n", "generator"),
    (HEAD + "    return x\n    x = 1\n", HEAD + "    return x\n", "variables"),
    (HEAD + "    a()\n", "def f(a, b=1):\n    a()\n", "header"),
    (HEAD + "    '''Doc.'''\n    a()\n", HEAD + "    a()\n", "docstring"),
])
def test_what_the_events_would_not_show_is_refused(old, new, why):
    with pytest.raises(Unsupported, match=why):
        passes(old, new)


def test_isinstance_counts_as_a_test_only_if_the_file_leaves_it_alone():
    old, new = HEAD + "    if isinstance(a, b):\n        return True\n    return False\n", HEAD + "    return isinstance(a, b)\n"
    assert passes(old, new) and not passes(old, new, {"isinstance"})


def test_a_piece_is_a_function_that_rattle_and_tlc_can_check():
    old, new = HEAD + "    if a():\n        if b.c:\n            d()\n", HEAD + "    if a() and b.c:\n        d()\n"
    piece, = flow.pieces(one(old), one(new))
    files, plain = rattle.crate(*piece.functions, "x")
    assert files["src", "lib.rt"].count("ensures { result ≡ specs.answer v_o0 v_o1 }") == 2
    module = tla.module(*piece.functions, *tla.domain(*piece.functions))
    assert "p_o0 \\in BOOLEAN" in module and "Same == " in module


REAL = '''class A:
    def go(self, x, y):
        """Doc."""
        for item in self.things(x):  # all of them
            if item.ready:
                # only the ones we own
                if item.owner is self or y:
                    self.log(item,
                             1)
        if isinstance(x, str) and x in y:
            return True
        return False

    def keep(self):
        return iter(())
        yield
'''


def test_an_edit_touches_only_its_lines():
    text, did = tidy.tidy(REAL, "A.go", set(), 100)
    assert sorted(did) == ["an if that returns True or False", "nested ifs"]
    assert text == '''class A:
    def go(self, x, y):
        """Doc."""
        for item in self.things(x):  # all of them
            # only the ones we own
            if item.ready and (item.owner is self or y):
                self.log(item,
                         1)
        return isinstance(x, str) and x in y

    def keep(self):
        return iter(())
        yield
'''
    assert tidy.tidy(REAL, "A.keep", set(), 100) == (REAL, [])


def test_long_lines_and_multiline_strings_are_left_alone():
    nested = HEAD + "    if a:\n        if b:\n            c('''x\n  y''')\n"
    assert tidy.tidy(nested, "f", set(), 100)[1] == []
    assert tidy.tidy(HEAD + "    if a:\n        if b:\n            c()\n", "f", set(), 12)[1] == []


def test_the_recorded_attack_on_control_flow_let_nothing_through():
    with open(os.path.join(ROOT, "docs", "debt", "check_flow.log"), encoding="utf-8") as handle:
        lines = handle.read().splitlines()
    assert "0 told apart yet passed" in lines and lines[-1] == "0 not as expected"
    # Two changes that make no difference, in conditions of ten parts, are too long for Rattle: refused, which is safe.
    assert int(lines[-2].rsplit("and not ", 1)[1]) <= 2


def test_an_else_after_a_return_goes_and_its_comments_stay():
    old = HEAD + """    if a:
        return 1
    elif not a in (b or c):  # odd
        raise E
    else:
        # last
        d(1,
          2)
        # end
    e()
"""
    text, did = tidy.tidy(old, "f", set(), 100)
    assert text == HEAD + """    if a:
        return 1
    if a not in (b or c):  # odd
        raise E
    # last
    d(1,
      2)
    # end
    e()
"""
    assert passes(old, text)
    assert "else after" not in " ".join(tidy.tidy(old, "f", set(), 100, ("else after",))[1])


def test_a_long_chain_is_proved_in_small_pieces():
    old = HEAD + "    if a(0):\n        return 0\n" + "".join(f"    elif a({i}):\n        return {i}\n" for i in range(1, 30))
    text, did = tidy.tidy(old, "f", set(), 100)
    assert len(did) == 29 and "elif" not in text
    found = flow.pieces(one(old), one(text))
    assert {len(p.answers) for p in found} == {1} and len({str(p.functions) for p in found}) == 1


class Lights:
    """A prover that proves what it is told to, and remembers how it was asked."""

    def __init__(self, wrong=()):
        self.asked, self.wrong = [], wrong

    def prove(self, files, name):
        return self.prove_all([(files, name)])[0]

    def prove_all(self, crates):
        self.asked.append([name for _, name in crates])
        return [(i not in self.wrong, "" if i not in self.wrong else "open goals") for i in range(len(crates))]


@pytest.fixture
def no_tools(monkeypatch):
    """TLC and rustc, by running the pieces in Python instead."""
    def check(jar, before, after):
        text = lambda pair: tla.module(*pair, *tla.domain(*pair))   # noqa: E731
        piece = next(p for p in PIECES if text(p.functions) == text((before, after)))
        old, new = piece.traces(0), piece.traces(1)
        return {"module": "", "config": "", "holds": old == new, "input": next((list(k) for k in old if old[k] != new[k]), None),
                "old": ("value", None), "new": ("value", None), "results": [(list(k), ("value", old[k]), ("value", new[k])) for k in old]}
    monkeypatch.setattr(tla, "check", check)
    monkeypatch.setattr(rattle, "run_rust", lambda *a: None)


PIECES = []


def test_forms_are_proved_together_once_each_and_a_refusal_stays_with_its_own(no_tools):
    changes = [("    if a():\n        if b():\n            c()\n", "    if a() and b():\n        c()\n"),
               ("    if x():\n        if y():\n            z()\n", "    if x() and y():\n        z()\n"),   # the same form
               ("    if a:\n        x()\n    elif b:\n        x()\n", "    if a or b:\n        x()\n")]
    PIECES[:] = [flow.pieces(one(HEAD + o), one(HEAD + n))[0] for o, n in changes]
    prover = Lights()
    checker = cli.Checker("jar", prover)
    checker.prepare([(p, "f") for p in PIECES])
    assert [checker.piece(p, "f") for p in PIECES] == [(True, "")] * 3
    assert prover.asked == [["tq_debt_flows_0"]]

    class OneBad(Lights):
        def prove_all(self, crates):
            self.asked.append([name for _, name in crates])
            return [(False, "open goals") if name in ("tq_debt_flows_0", "tq_debt_flow_1") else (True, "") for _, name in crates]
    prover = OneBad()
    checker = cli.Checker("jar", prover)
    checker.prepare([(p, "f") for p in PIECES])
    *good, (proved, why) = [checker.piece(p, "f") for p in PIECES]
    assert good == [(True, ""), (True, "")] and not proved
    assert why.startswith("Rattle did not finish the proof, though TLC finds no difference (open goals)")
    assert prover.asked == [["tq_debt_flows_0"], ["tq_debt_flow_0", "tq_debt_flow_1"]]


def test_a_shared_crate_has_each_pair_with_its_own_two_contracts():
    pairs = [flow.pieces(one(HEAD + o), one(HEAD + n))[0].functions for o, n in [
        ("    if a():\n        if b():\n            c()\n", "    if a() and b():\n        c()\n"),
        ("    if a:\n        x()\n    elif b:\n        x()\n", "    if a or b:\n        x()\n")]]
    files = rattle.together(pairs, "x")
    code, specs = files["src", "lib.rt"], files["specs", "Lib.antt"]
    for i in (0, 1):
        assert code.count(f"ensures {{ result ≡ specs.answer_{i} v_o0 v_o1 }}") == 2 and specs.count(f"\nanswer_{i} ") == 1
        assert all(code.count(f"pub fn {which}_{i}(") == 1 for which in ("before", "after"))
    assert code.count("#[total]") == code.count("ensures") == 4


def test_one_failed_build_is_looked_at_crate_by_crate(tmp_path):
    bazel = tmp_path / "bazel"
    bazel.write_text('#!/bin/sh\necho "$@" >> log\ncase "$*" in *axioms*) echo "warning: axiom";; *bad*) echo "    goal returns, line 3"; exit 1;; esac\n')
    bazel.chmod(0o755)
    prover = rattle.Prover(str(tmp_path), str(bazel), str(tmp_path / "ws"))
    crate = {("src", "lib.rt"): "x"}
    assert prover.prove_all([(crate, "good"), (crate, "fine")]) == [(True, "")] * 2
    assert len((tmp_path / "ws" / "log").read_text().splitlines()) == 1
    assert prover.prove_all([(crate, "good"), (crate, "bad")]) == [(True, ""), (False, "open goals: returns")]
    assert [ok for ok, _ in prover.prove_all([(crate, "good"), (crate, "axioms")])] == [False, False]


def test_what_is_left_out_for_its_length_is_said():
    text = HEAD + "    if a.is_ready_to_go():\n        if b.is_ready_to_go():\n            c()\n"
    assert cli.too_long(text, None, 40) == ["f"] and cli.too_long(text, None, 100) == []
    assert cli.too_long(text, None, 40, ("nested",)) == [] and cli.too_long(text, ["g"], 40) == []


def test_many_ifs_in_a_row_are_proved_one_by_one():
    ifs = "".join(f"    if a({i}):\n        if b({i}):\n            c({i})\n" for i in range(12))
    old = HEAD + ifs + "    if a:\n        raise b\n    else:\n        return 1\n"
    text, did = tidy.tidy(old, "f", set(), 100)
    assert len(did) == 13
    found = flow.pieces(one(old), one(text))
    assert max(len(p.answers) for p in found) == 2 and passes(old, text)
    for wrong in (text.replace("a(7) and b(7)", "b(7) and a(7)"), text.replace("c(3)", "c(4)")):
        with pytest.raises(Unsupported, match="tests in one piece"):   # refused: no small pieces show it, and it is too much for one
            passes(old, wrong)


def test_windows_line_ends_are_kept_and_mixed_ones_left_alone(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Checker", lambda *a: Trusting("proved"))
    monkeypatch.setattr(cli.shutil, "which", lambda name: name)
    old = (HEAD + "    if a():\n        if b():\n            c('''x\n    y''')\n            d()\n    if a:\n        if b:\n            c()\n").encode()
    files = {"windows.py": old.replace(b"\n", b"\r\n"), "mixed.py": old.replace(b"\n", b"\r\n", 2), "tabs.py": old.replace(b"    ", b"\t"),
             "both.py": old + b"def g():\n\tpass\n"}
    for name, content in files.items():
        (tmp_path / name).write_bytes(content)
    (tmp_path / "tla.jar").write_bytes(b"")
    cli.main([str(tmp_path), "--write", "--tla", str(tmp_path / "tla.jar"), "--rattle", ""])
    new = (tmp_path / "windows.py").read_bytes()
    assert new.count(b"\r\n") == new.count(b"\n") == new.count(b"\r") and b"    if a and b:\r\n        c()\r\n" in new
    assert ast.dump(ast.parse(new)) == ast.dump(ast.parse(new.replace(b"\r\n", b"\n"))) and b"'''x\r\n    y'''" in new
    assert all((tmp_path / n).read_bytes() == files[n] for n in ("mixed.py", "both.py"))
    assert b"\tif a and b:\n\t\tc()\n" in (tmp_path / "tabs.py").read_bytes()
    said = capsys.readouterr().out
    assert "mixed line ends" in said and "mixed.py" in said.split("mixed line ends")[1] and "both.py" in said.split("mixed line ends")[1]
    assert "tabs.py" not in said.split("mixed line ends")[1] and "windows.py" not in said.split("mixed line ends")[1]


def test_against_sets_the_docstring_and_type_hints_aside_and_says_so(tmp_path):
    class Judge(Trusting):
        def check_flow(self, old, new, name, rebound):
            try:
                ok = all(p.traces(0) == p.traces(1) for p in flow.pieces(flow.own(old), flow.own(new), rebound))
            except Unsupported:
                ok = False
            return {"function": name, "verdict": "proved" if ok else "not covered", "why": "", "assumes": []}

    def judged(old, new):
        (tmp_path / "a.py").write_text(old)
        (tmp_path / "b.py").write_text(new)
        r = cli.against(str(tmp_path / "a.py"), str(tmp_path / "b.py"), None, Judge(), lambda r: None)[0]
        return r["verdict"], r["assumes"]

    old = "class A:\n    def f(self, x, *y, z=1, **k):\n        '''Old.'''\n        if x:\n            return a()\n        else:\n            return b()\n"
    new = "class A:\n    def f(self, x: int, *y: str, z: int = 1, **k: T) -> V:\n        '''New.'''\n        if x:\n            return a()\n        return b()\n"
    assert judged(old, new) == ("proved", ["nothing reads its docstring or type hints, which changed"])
    assert judged(old, new.replace("New", "Old")) == ("proved", ["nothing reads its type hints, which changed"])
    assert judged("class A:\n    def f(self):\n        'Doc.'\n", "class A:\n    def f(self):\n        pass\n")[0] == "proved"
    for a, b in (("b()", "c()"), ("z: int = 1", "z: int = 2"), ("*y: str, ", ""), ("    def", "    @d\n    def"), ("    def", "    async def")):
        assert a in new and judged(old, new.replace(a, b))[0] == "not covered", b
    inner = "class A:\n    def f(self):\n        def g(x: h()):\n            pass\n        return g\n"
    assert judged(inner, inner.replace(": h()", ""))[0] == "not covered"   # that one runs each time f does


def test_two_folders_are_compared(tmp_path, monkeypatch, capsys):
    class Judge(Trusting):
        def prepare(self, pieces):
            self.ahead = [name for _, name in pieces]

        def check_flow(self, old, new, name, rebound):
            assert name in self.ahead
            ok = all(p.traces(0) == p.traces(1) for p in flow.pieces(flow.own(old), flow.own(new), rebound))
            return {"function": name, "verdict": "proved" if ok else "not proved", "why": "", "assumes": []}

    monkeypatch.setattr(cli, "Checker", lambda *a: Judge())
    monkeypatch.setattr(cli.shutil, "which", lambda name: name)
    body = "class A:\n    def f(self):\n        if x():\n            return a()\n        else:\n            return b()\n"
    files = {("same.py",): (body, body), ("p", "tidied.py"): (body, body.replace("        else:\n            return b", "        return b")),
             ("p", "broken.py"): (body, body.replace("return b()", "return c()")), ("gone.py",): (body, None), ("extra.py",): (None, body),
             ("hints.py",): (body, body.replace("(self)", "(self) -> int").replace("        else:\n            return b", "        return b")),
             ("moved.py",): (body, "import os\n" + body), ("old2.py",): (body, body + "print 1\n")}
    for parts, texts in files.items():
        for side, text in zip(("old", "new"), texts):
            path = tmp_path.joinpath(side, *parts)
            path.parent.mkdir(parents=True, exist_ok=True)
            if text is not None:
                path.write_text(text)
    (tmp_path / "tla.jar").write_text("")
    common = ["--tla", str(tmp_path / "tla.jar"), "--rattle", "", "--json", str(tmp_path / "out.json")]
    old, new = str(tmp_path / "old"), str(tmp_path / "new")
    assert cli.main([old, "--against", new, *common]) == 2   # one file could not be read
    said = capsys.readouterr()
    assert "old2.py: not read" in said.err and said.out.rstrip().endswith(", 1 file not read")
    found = {(r["file"], r["function"]): r["verdict"] for r in json.loads((tmp_path / "out.json").read_text())}
    tidied, broken = os.path.join("p", "tidied.py"), os.path.join("p", "broken.py")
    assert found.pop(("old2.py", "(the file)")) == "not read"
    assert found == {("gone.py", "(the file)"): "not covered", ("extra.py", "(the file)"): "not covered", (tidied, "A.f"): "proved",
                     (broken, "A.f"): "not proved", ("hints.py", "A.f"): "proved", ("moved.py", "(the rest of the file)"): "not covered"}
    (tmp_path / "new" / "old2.py").unlink()
    assert cli.main([old, "--against", new, *common]) == 3
    with pytest.raises(SystemExit):
        cli.main([old, "--against", str(tmp_path / "new" / "same.py"), *common])
    (tmp_path / "none").mkdir()
    assert cli.main([old, "--against", str(tmp_path / "none"), *common]) == 2   # an empty folder is a mistake, not a pass
    assert cli.main([old, "--against", new, "--function", "nowhere", *common]) == 2


def test_the_reason_starts_where_the_two_versions_part():
    old = HEAD + "    if a:\n        b()\n        c()\n        d()\n    e()\n"
    [piece] = flow.pieces(one(old), one(old.replace("        d()", "        z()").replace("    e()", "    y()")))
    proved, why = cli.Checker("", None).piece(piece, "f")
    assert not proved and why == "it does other things, or in another order after 3 steps that are the same. Before: d(); e(); return None. After: z(); y(); return None"


def test_long_texts_are_cut_where_they_can_be_told_apart():
    assert flow.apart("a", "b", 80) == ["a", "b"]
    one, two = flow.apart("x" * 500 + "a" + "y" * 500, "x" * 500 + "b" + "y" * 500, 80)
    assert len(one) == len(two) == 86 and one != two and one.replace("a", "b") == two
    one, two = flow.apart("x" * 500, "x" * 501, 80)
    assert one != two
    old = HEAD + "    a('" + "x" * 300 + "1')\n    b()\n"
    [piece] = flow.pieces(tidy.functions(ast.parse(old))["f"], tidy.functions(ast.parse(old.replace("x1'", "x2'")))["f"])
    before, after = piece.spelled(piece.traces(0)[()], piece.traces(1)[()])
    assert "x1')" in before and "x2')" in after and before.endswith("b(); return None") and len(before) < 120


def modernized(old, new, rebound=()):
    """(judged the same, what that assumes) for f in class C, as --against does it"""
    [(_, assumed, versions)] = list(cli.changed(Module(old), Module(new)))
    try:
        return all(p.traces(0) == p.traces(1) for p in flow.pieces(*versions, set(rebound))), assumed
    except Unsupported:
        return False, []


def method(line, top="", head="def f(self, a, b):"):
    return f"{top}class C(D):\n    {head}\n        {line}\n"


@pytest.mark.parametrize("old, new, assumed", [
    ("g('{}'.format(a))", "g(f'{a}')", 0),
    ("g('{0!r:>5}{{'.format(a))", "g(f'{a!r:>5}{{')", 0),
    ("g('{} {x}'.format(a, x=b))", "g(f'{a} {b}')", 1),
    ("g('%r%%' % (a,))", "g(f'{a!r}%')", 0),
    ("g('%s: %r' % (a, b))", "g(f'{a}: {b!r}')", 2),
    ("g('%s!' % a)", "g(f'{a}!')", 2),   # a is no tuple
    ("g('%r!' % a.b())", "g(f'{a.b()!r}!')", 1),
    ("g('x: ' + a + b.c + '!')", "g(f'x: {a}{b.c}!')", 2),   # both are texts
    ("g(a + '/x')", "g(f'{a}/x')", 1),
    ("g('%s' % a + ':' + b)", "g(f'{a}:{b}')", 3),
    ("g('%d of %5.1f' % (a, b))", "g(f'{a} of {b:5.1f}')", 3),   # a is an int, b a number
    ("g('%d of %i' % (a, len(b)))", "g(f'{a:d} of {len(b)}')", 2),
    ("g('%02x' % a)", "g(f'{a:02x}')", 1),
    ("g('%d' % (a // 2))", "g(f'{a // 2}')", 1),
    ("g('%.1f' % (a / 2))", "g(f'{a / 2:.1f}')", 1),
    ("g(f'{repr(a)}')", "g(f'{a!r}')", 0),
    ("g(f'{str(a)}')", "g(f'{a!s}')", 1),
    ("g('a' + 'b')", "g('ab')", 0),
    ("g('x' + f'{a!r}' + 'y')", "g(f'x{a!r}y')", 0),
    ("g(', '.join([a, 'x', b]))", "g(f'{a}, x, {b}')", 2),
    ("super(C, self).f(a, b)", "super().f(a, b)", 1),
    ("g(set([a, b]))", "g({a, b})", 1),
    ("g(dict(a=a, b=1), dict(), list())", "g({'a': a, 'b': 1}, {}, [])", 0),
    ("raise IOError(a)", "raise OSError(a)", 0),
    ("g(u'x', a.get(b, None))", "g('x', a.get(b))", 1),
    ("g('{0.x}: {0.y} {1}'.format(a, b))", "g(f'{a.x}: {a.y} {b}')", 1),
    ("g('a b  c'.split(), 'a,,b'.split(','))", "g(['a', 'b', 'c'], ['a', '', 'b'])", 0),
    ("g(open(a, 'r', encoding=b), 'x'.encode('utf-8'))", "g(open(a, encoding=b), 'x'.encode())", 0),
    ("class E(object):\n            x = 1", "class E:\n            x = 1", 0),
])
def test_modern_spellings_are_the_same(old, new, assumed):
    good, why = modernized(method(old), method(new))
    assert good and len(why) == assumed, why


@pytest.mark.parametrize("old, new", [
    ("g('%s' % a)", "g(f'{a!r}')"),
    ("g('%s' % tuple(a))", "g(f'{tuple(a)}')"),
    ("g('%s' % ((a,) + b))", "g(f'{(a,) + b}')"),
    ("g('%s %s' % a)", "g(f'{a} {a}')"),
    ("g('f(%r)' % 'a b')", "g('f(a b)')"),   # as flynt 1.0.6 does to Jinja2
    ("g('%5d' % a)", "g(f'{a}')"),
    ("g('%d' % (a / 2))", "g(f'{a / 2}')"),   # 1, and 1.5
    ("g('%02x' % min(255, 50 + a / 10))", "g(f'{min(255, 50 + a / 10):02x}')"),   # from nltk: both fail, each in its own way
    ("g('%d' % True)", "g(f'{True}')"),
    ("g(f'{True:d}')", "g(f'{True}')"),
    ("g('%-5d' % a)", "g(f'{a:5}')"),
    ("g('%.2f' % a)", "g(f'{a:.3f}')"),
    ("g('%x' % a)", "g(f'{a}')"),
    ("g('%5s' % a)", "g(f'{a:5}')"),   # the other side
    ("g(f'{repr(a)}')", "g(f'{a}')"),
    ("g(f'{repr(a, b)}')", "g(f'{a!r}')"),
    ("g(f'{a:x}')", "g(f'{a}')"),
    ("g('x' + 3)", "g(f'x{3}')"),   # an error before
    ("g('x' + [a])", "g(f'x{[a]}')"),
    ("g('x' + a)", "g(f'x{a!r}')"),
    ("g('x' + a + b)", "g(f'x{b}{a}')"),
    ("g(a + b)", "g(f'{a}{b}')"),   # may be numbers
    ("g(b'x' + a)", "g(f'x{a}')"),
    ("g(', '.join([a, b]))", "g(f'{a},{b}')"),
    ("g(', '.join([a, 3]))", "g(f'{a}, 3')"),
    ("g(', '.join([*a, b]))", "g(f'{a}, {b}')"),
    ("g(', '.join(a))", "g(f'{a}')"),
    ("g('%d' % (a, b))", "g(f'{a}')"),
    ("g('%s %r' % (a, b))", "g(f'{b} {a!r}')"),
    ("g('%s %s' % (a, b))", "g(f'{a} {a}')"),
    ("g('{} {}'.format(a, b))", "g(f'{a}{b}')"),
    ("g('{1} {0}'.format(a(), b()))", "g(f'{b()} {a()}')"),   # the calls change places
    ("g('{}'.format(a, b()))", "g(f'{a}')"),
    ("g('{:{}}'.format(a, b))", "g(f'{a}')"),
    ("g('{}'.format(*a))", "g(f'{a}')"),
    ("super(E, self).f(a, b)", "super().f(a, b)"),   # skips a class
    ("super(C, a).f(a, b)", "super().f(a, b)"),
    ("self = a; super(C, self).f(a, b)", "self = a; super().f(a, b)"),
    ("g(lambda: super(C, self).f(a, b))", "g(lambda: super().f(a, b))"),
    ("g(set([a, b]))", "g({a})"),
    ("g(set(a))", "g({a})"),
    ("g(dict(a=a))", "g({a: a})"),
    ("g(dict(**a))", "g({})"),
    ("g(a.get(b, 0))", "g(a.get(b))"),
    ("g(b in a and a[b])", "g(a.get(b))"),   # not if a is a dict of its own kind
    ("g('{0.x} {0.x}'.format(a()))", "g(f'{a().x} {a().x}')"),   # calls it twice
    ("g('{0[x]}'.format(a))", "g(f'{a.x}')"),
    ("g('a b'.split())", "g(['a b'])"),
    ("g(a.split('x'))", "g([a])"),
    ("g(open(a, 'w'))", "g(open(a))"),
    ("g(open(a, 'rb'))", "g(open(a))"),
    ("g(a.encode('utf-8'))", "g(a.encode())"),
    ("g('x'.encode('latin1'))", "g('x'.encode())"),
    ("g(b'x')", "g('x')"),
])
def test_what_only_looks_like_a_modern_spelling_is_not(old, new):
    assert not modernized(method(old), method(new))[0]


def test_modern_spellings_need_the_names_that_python_gives():
    for top in ("from x import *\n", "from x import dict, IOError, super\n", "def dict(**k): pass\nIOError = super = 1\n"):
        for old, new in (("g(dict(a=1))", "g({'a': 1})"), ("raise IOError(a)", "raise OSError(a)"), ("super(C, self).f(a)", "super().f(a)")):
            assert not modernized(method(old, top), method(new, top))[0], (top, old)
    head = "def f(self, dict):"
    assert not modernized(method("dict(a=1)", head=head), method("{'a': 1}", head=head))[0]


def test_two_errors_that_are_one_in_an_except_clause():
    old = method("try:\n            a()\n        except (IOError, OSError):\n            b()")
    assert modernized(old, old.replace("(IOError, OSError)", "OSError")) == (True, [])
    assert not modernized(old, old.replace("(IOError, OSError)", "KeyError"))[0]
    assert not modernized(old.replace("OSError)", "KeyError)"), old.replace("(IOError, OSError)", "OSError"))[0]


def test_every_small_format_gives_what_python_gives_or_is_left_alone():
    """Also those that are errors, such as "{} {0}": they must not become something that runs."""
    class Thing:
        def __init__(self, n, inner=True):
            self.n, self.y = n, Thing(n + "y", False) if inner else None

        def __str__(self):
            return "s" + self.n

        def __repr__(self):
            return "r" + self.n

    def run(e):
        try:
            return eval(compile(ast.fix_missing_locations(ast.Expression(e)), "", "eval"), {"a": Thing("a"), "b": Thing("b")})
        except Exception as error:
            return type(error)

    done = 0
    fields = ["{}", "{0}", "{1}", "{x}", "{.y}", "{0.y}", "{!r}", "{0!s}", "{{", "{1.y!r}"]
    for n in (1, 2, 3):
        for text in map(" ".join, itertools.product(fields, repeat=n)):
            for given in ("a", "a, b", "a, x=b", "x=a", "b, a.y"):
                e = ast.parse(f"{text!r}.format({given})", mode="eval").body
                same = modern.from_format(e)
                if same:
                    done += 1
                    assert run(same[0]) == run(e), ast.unparse(e)
    assert done > 300
    done = 0
    for n in (1, 2, 3):
        for text in map(" ".join, itertools.product(["%s", "%r", "%%", "%d", "%", "%5s", "%(x)s", "{}"], repeat=n)):
            for given in ("(a,)", "(a, b)", "()", "a", "(a, b, 1)"):
                e = ast.parse(f"{text!r} % {given}", mode="eval").body
                same = modern.from_percent(e)
                if same and not any(a.endswith(" is a plain int") for a in same[1]):   # a and b are none
                    done += 1
                    assert run(same[0]) == run(e), ast.unparse(e)
    assert done > 40


def test_a_value_that_is_not_only_true_or_false(tmp_path):
    """The kind of edit that made nltk split "Dr. Smith" into two sentences: "unknown" is true, but it is not == True."""
    old = "def f(w):\n    s = g(w)\n    if s == True:\n        return 1\n    for x in w:\n        if s == True and h(x):\n            k(x)\n"
    new = old.replace("s == True", "s")
    for name, text in (("a.py", old), ("b.py", new)):
        (tmp_path / name).write_text(text)
    checker = Trusting()
    checker.check = lambda old, new, name: {"function": name, "verdict": "not covered", "why": ""}
    checker.check_flow = lambda old, new, name, rebound: {"function": name, "verdict": "not covered", "why": "some reason", "assumes": []}
    [r] = cli.against(str(tmp_path / "a.py"), str(tmp_path / "b.py"), None, checker, lambda r: None)
    assert r["why"] == "some reason. Changed: if s == True: became if s:; if s == True and h(x): became if s and h(x):"
    assert not passes(old.split("    for")[0], new.split("    for")[0])


@pytest.mark.parametrize("old, new", [
    ("x = g(a); return x", "return g(a)"),
    ("x: list[int] = g(a); h(x)", "x: List[int] = g(a); h(x)"),
    ("x = 1\n        if a:\n            x = x + 1; return x\n        return x", "x = 1\n        if a:\n            return x + 1\n        return x"),
    ("a = g(a); return a", "return g(a)"),
    ("if a:\n            return b\n        else:\n            b = g(b)\n        return b", "if a:\n            return b\n        b = g(b)\n        return b"),
])
def test_a_name_only_to_return_it_and_hints_of_variables(old, new):
    assert modernized(method(old), method(new)) == (True, [])


@pytest.mark.parametrize("old, new", [
    ("x = g(a); return y", "return g(a)"),
    ("global x; x = g(a); return x", "return g(a)"),
    ("try:\n            x = g(a); return x\n        finally:\n            h(x)", "try:\n            return g(a)\n        finally:\n            h(x)"),
    ("x = lambda: x; return x", "return lambda: x"),   # x is itself, or something at the top of the file
    ("def x(): return x\n        x = g(x); return x", "def x(): return x\n        return g(x)"),
    ("if a: return x\n        x = g(a); return x", "if a: return x\n        return g(a)"),   # an error, or the x of the file
    ("x = g(a); return x", "x = g(a); return locals()"),
    ("x = g(locals()); y = 1; return y", "x = g(locals()); return 1"),
    ("class E:\n            x: h() = 1", "class E:\n            x = 1"),   # that one runs
    ("a.b: int = g()", "a.c: int = g()"),
])
def test_what_only_looks_like_it_is_not(old, new):
    assert not modernized(method(old), method(new))[0]


@pytest.mark.parametrize("old, new, assumed", [
    ("return a + [b]", "return [*a, b]", ["a is a plain list"]),
    ("return a[:1] + (b, 1)", "return (*a[:1], b, 1)", ["a[:1] is a plain tuple"]),
    ("return [1] + a + b", "return [1, *a, *b]", ["a is a plain list", "b is a plain list"]),
    ("return a + b + [1]", "return [*a + b, 1]", ["a + b is a plain list"]),
    ("return list(a) + [g(b)]", "return [*list(a), g(b)]", []),
    ("return [x for x in a] + [1]", "return [*[x for x in a], 1]", []),
    ("return a + [a.next()]", "return [*a, a.next()]", ["a is a plain list", "working out [a.next()] doesn't change a"]),
    ("return a + (b.pop(),)", "return (*a, b.pop())", ["a is a plain tuple"]),
])
def test_a_sum_of_lists_written_as_one(old, new, assumed):
    assert modernized(method(old), method(new)) == (True, assumed)


@pytest.mark.parametrize("old, new", [
    ("return a + [b]", "return [b, *a]"),
    ("return a + [b]", "return [a, b]"),
    ("return a + [b]", "return (*a, b)"),
    ("return a + (b,)", "return [*a, b]"),
    ("return [1] + (2,)", "return [1, 2]"),   # an error
    ("return a - [b]", "return [*a, b]"),
    ("return a + (b + [1])", "return [*b, 1, *a]"),
])
def test_a_sum_of_lists_that_is_another(old, new):
    assert not modernized(method(old), method(new))[0]


def test_list_may_be_a_name_of_ones_own():
    old, new, top = "return list(a) + [1]", "return [*list(a), 1]", "def list(x): return x\n"
    assert modernized(method(old), method(new)) == (True, [])
    assert modernized(method(old, top), method(new, top)) == (True, ["list(a) is a plain list"])


@pytest.mark.parametrize("old, new, same", [
    ("try:\n            g(a)\n        except KeyError:\n            pass", "with contextlib.suppress(KeyError):\n            g(a)", True),
    ("try:\n            g(a)\n        except (KeyError, OSError):\n            pass", "with suppress(KeyError, OSError):\n            g(a)", True),
    ("try:\n            g(a)\n        except:\n            pass", "with contextlib.suppress(BaseException):\n            g(a)", True),
    ("try:\n            g(a)\n        except:\n            pass", "with contextlib.suppress(Exception):\n            g(a)", False),
    ("try:\n            g(a)\n        except KeyError:\n            pass", "with contextlib.suppress(OSError):\n            g(a)", False),
    ("try:\n            g(a)\n        except KeyError:\n            h(a)", "with contextlib.suppress(KeyError):\n            g(a)", False),
    ("try:\n            g(a)\n        except KeyError:\n            pass", "with contextlib.suppress(KeyError):\n            g(a); h(a)", False),
    ("try:\n            g(a)\n        except KeyError:\n            pass\n        else:\n            h(a)", "with contextlib.suppress(KeyError):\n            g(a); h(a)", False),
    ("try:\n            g(a)\n        except KeyError:\n            pass", "with contextlib.suppress(KeyError), b:\n            g(a)", False),
])
def test_suppress(old, new, same):
    got, assumed = modernized(method(old), method(new))
    assert got == same and (not same or len(assumed) == 2)


def test_folders_without_a_file_in_common(tmp_path):
    """As two releases unpacked: the folder in each has the version in its name."""
    for version in ("1.0", "2.0"):
        for name in ("a.py", "b/c.py", "b/__init__.py"):
            path = tmp_path / version / f"x-{version}" / "x" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("def f():\n    return 1\n")
    old, new = (str(tmp_path / v) for v in ("1.0", "2.0"))
    with pytest.raises(RuntimeError, match=re.escape(f"Did you mean {old}/x-1.0 and {new}/x-2.0?")):
        cli.folders_against(old, new, None, Trusting(), lambda r: None)
    (tmp_path / "2.0" / "x-2.0" / "x").rename(tmp_path / "2.0" / "y")
    for path in (tmp_path / "2.0" / "y").rglob("*.py"):
        path.rename(path.with_name("z" + path.name))
    with pytest.raises(RuntimeError, match="no Python file has the same path in .*2.0$"):
        cli.folders_against(old, new, None, Trusting(), lambda r: None)


STOPS = 1   # with the condition that no StopIteration comes out


@pytest.mark.parametrize("old, new, assumed", [
    ("for x in a:\n            if g(x):\n                return True\n        return False", "return any(g(x) for x in a)", STOPS),
    ("for x in a:\n            if not g(x):\n                return False\n        return True", "return all(g(x) for x in a)", STOPS),
    ("for x in a:\n            if x:\n                return True\n        return False", "return any(x for x in a)", 0),
    ("for x in a:\n            for y in x:\n                if y:\n                    return True\n        return False", "return any(y for x in a for y in x)", STOPS),
    ("for x in a:\n            if x:\n                if g(x):\n                    return True\n        return False", "return any(g(x) for x in a if x)", STOPS),
    ("if g(a):\n            return True\n        return False", "return bool(g(a))", 0),
    ("if a:\n            return True\n        else:\n            return False", "return bool(a)", 0),
    ("for x in g(a):\n            yield x", "yield from g(a)", 1),
    ("if b:\n            for x in a:\n                yield x\n        h(b)", "if b:\n            yield from a\n        h(b)", 1),
])
def test_loops_that_have_a_name(old, new, assumed):
    same, given = modernized(method(old), method(new))
    assert same and len(given) == assumed


@pytest.mark.parametrize("old, new", [
    ("for x in a:\n            if g(x):\n                return True\n        return False", "return all(g(x) for x in a)"),
    ("for x in a:\n            if g(x):\n                return True\n        return False", "return any(g(y) for x in a)"),
    ("for x in a:\n            if g(x):\n                return True\n        return False", "return any([g(x) for x in a])"),   # goes over all of them
    ("for x in a:\n            if g(x):\n                return True\n        return None", "return any(g(x) for x in a)"),
    ("for x in a:\n            if g(x):\n                return x\n        return False", "return any(g(x) for x in a)"),
    ("h(x)\n        for x in a:\n            if g(x):\n                return True\n        return False", "h(x)\n        return any(g(x) for x in a)"),   # x: an error, or that of the file
    ("for a in a:\n            if a:\n                return True\n        return False", "return any(x for x in a)"),
    ("global x\n        for x in a:\n            if g(x):\n                return True\n        return False", "global x\n        return any(g(x) for x in a)"),
    ("for x in a:\n            if super().g(x):\n                return True\n        return False", "return any(super().g(x) for x in a)"),   # an error in Python
    ("if g(a):\n            return True\n        return False", "return g(a)"),
    ("if g(a):\n            return True\n        return False", "return bool(g(a), b)"),
    ("for x in a:\n            yield x\n        h(x)", "yield from a\n        h(x)"),
    ("for x in a:\n            yield x\n        else:\n            h(a)", "yield from a"),
    ("for x in a:\n            yield g(x)", "yield from a"),
])
def test_loops_that_are_another(old, new):
    assert not modernized(method(old), method(new))[0]


def test_any_of_ones_own():
    old, new, top = "if g(a):\n            return True\n        return False", "return bool(g(a))", "def bool(x): return x\n"
    assert modernized(method(old), method(new))[0]
    assert not modernized(method(old, top), method(new, top))[0]


def test_the_attack_on_against_notices_what_is_broken():
    """docs/debt/check_against.py: it lets no mistake pass in the examples, and does if a rule of modern.py is broken."""
    done = subprocess.run([sys.executable, os.path.join(ROOT, "docs", "debt", "check_against.py"), "--self-test"], capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr


OUTSIDE = "import a\n\n\nclass C(D):\n    x = 1\n\n    @a.b\n    def f(self, y: int) -> int:\n        if y:\n            return 1\n        else:\n            return 2\n\n    def g(self): pass\n\n\nz = 'a\\x0cb'\n"


@pytest.mark.parametrize("before, after, same", [
    ("        else:\n            return 2", "        return 2", True),
    ("y: int", "y: str", True),   # its own hints go with it
    ("x = 1", "x = 2", False),
    ("class C(D)", "class C(E)", False),
    ("@a.b", "@a.c", False),
    ("def g(self): pass", "def g(self, h): pass", False),
    ("z = ", "y = ", False),
    ("import a\n", "import a\nimport b\n", False),
    ("import a\n", "import a   # and more\n", True),
    ("class C(D):\n", "class C(D):\n    'text'\n", False),
    ("self, y: int", "self, w: int", False),
])
def test_what_is_outside_a_function(before, after, same):
    assert before in OUTSIDE
    texts = OUTSIDE, OUTSIDE.replace(before, after)
    trees = [ast.parse(t) for t in texts]
    kept = [ast.dump(t) for t in trees]
    assert cli.same_outside(trees, texts, [tidy.functions(t)["C.f"] for t in trees]) == same
    assert (ast.dump(cli.outside(texts[0], ["C.f"])) == ast.dump(cli.outside(texts[1], ["C.f"]))) == same   # the plain way
    assert [ast.dump(t) for t in trees] == kept


def test_what_is_surely_a_tuple_is_left_out_of_an_f_string():
    head = "def f(self, *a):"
    assert not modernized(method("g('%s' % a)", head=head), method("g(f'{a}')", head=head))[0]
    assert modernized(method("g('%s' % a[0])", head=head), method("g(f'{a[0]}')", head=head))[0]


def test_what_python_tells_apart_needs_no_tlc():
    pieces = [flow.pieces(*(flow.own(ast.parse(f"def f(a):\n    {s}\n").body[0]) for s in pair), set())[0] for pair in [("g(a); h(a)", "h(a); g(a)"), ("g(a) if a else h(a)", "g(a)")]]
    checker = cli.Checker(None, None)   # to ask TLC would fail
    checker.prepare([(p, "f") for p in pieces])
    for p in pieces:
        proved, why = checker.piece(p, "f")
        assert not proved and "it does other things, or in another order" in why


def test_every_number_format_gives_what_python_gives():
    ints = [0, 1, -1, 7, -42, 255, 10 ** 12]
    floats = [0.0, -0.0, 1.5, -2.25, 1e-9, 123456.789, 1e22, float("inf"), float("-inf"), float("nan")]
    done = 0
    for flags in map("".join, itertools.chain.from_iterable(itertools.permutations("+ #0-", n) for n in range(4))):
        for width, digits, kind in itertools.product(["", "1", "6", "12"], ["", ".0", ".2"], "diuxXfFeEgG"):
            text = f"%{flags}{width}{digits}{kind}"
            for value in ints + (floats if kind in "fFeEgG" else []):
                e = ast.parse(f"{text!r} % v", mode="eval").body
                same = modern.from_percent(e)
                if same:
                    done += 1
                    got = eval(compile(ast.fix_missing_locations(ast.Expression(same[0])), "", "eval"), {"v": value})
                    assert got == text % value, (text, value)
    assert done > 10000


def test_a_text_that_is_added_up_is_a_question_and_no_proof(tmp_path):
    """flynt 1.0.6 breaks web.py so: sqlquote(..) gives a query, and "x" + query is one too, but f"x{query}" is a text."""
    (tmp_path / "a.py").write_text("def f(a):\n    return 'x' + g(a) + 'y'\n\n\ndef h(a):\n    return 'x' + '%r' % a\n")
    (tmp_path / "b.py").write_text("def f(a):\n    return f'x{g(a)}y'\n\n\ndef h(a):\n    return f'x{a!r}'\n")
    checker = Trusting()
    checker.check = lambda old, new, name: {"function": name, "verdict": "not covered", "why": ""}
    checker.check_flow = lambda old, new, name, rebound: {"function": name, "verdict": "proved", "why": "", "assumes": []}
    one, two = cli.against(str(tmp_path / "a.py"), str(tmp_path / "b.py"), None, checker, lambda r: None)
    assert one["verdict"] == "not proved" and one["why"].startswith("the same if these are plain texts: g(a).")
    assert two["verdict"] == "proved" and two["assumes"] == ["a is no tuple"]


@pytest.mark.parametrize("old, new, assumed", [
    ("x = g(a); h(b)", "g(a); h(b)", 1),
    ("x = 1; h(b)", "h(b)", 0),
    ("try: g(a)\n        except E as x: h(b)", "try: g(a)\n        except E: h(b)", 0),
])
def test_a_variable_that_nothing_reads(old, new, assumed):
    same, given = modernized(method(old), method(new))
    assert same and len(given) == assumed


@pytest.mark.parametrize("old, new", [
    ("x = g(a); h(b)", "h(b)"),   # the call is gone
    ("x = g(a); h(x)", "g(a); h(x)"),
    ("x = g(a); return lambda: x", "g(a); return lambda: x"),
    ("global x; x = g(a)", "global x; g(a)"),
    ("x = g(a); h(locals())", "g(a); h(locals())"),
    ("x = 1; x += g(a)", "x += g(a)"),
    ("x = 1; del x", "del x"),
    ("self.x = g(a)", "g(a)"),
    ("x = y = g(a); h(y)", "y = g(b); h(y)"),
    ("class E:\n            x = g(a)\n        h(E)", "class E:\n            g(a)\n        h(E)"),
    ("try: g(a)\n        except E as x: h(x)", "try: g(a)\n        except E: h(x)"),
])
def test_a_variable_that_may_be_read(old, new):
    assert not modernized(method(old), method(new))[0]


@pytest.mark.parametrize("before, after, verdict, said", [
    ("'''one'''\n", "'''two'''\n", "proved", "nothing reads the docstring of the file, which changed"),
    ("    'three'\n", "    'four'\n", "proved", "nothing reads the docstring of class C, which changed"),
    ("'''one'''\n", "", "proved", "of the file"),
    ("    'three'\n", "    'four'\n    y = 1\n", "not covered", 'became """four"""; nothing became y = 1'),
    ("import a\n", "", "not covered", "Changed: import a became nothing"),
])
def test_what_changed_outside_the_functions(before, after, verdict, said):
    text = "'''one'''\nimport a\n\n\nclass C:\n    'three'\n    x = 1\n\n    def f(self):\n        return 1\n"
    assert before in text
    r = cli.rest_of_file([text, text.replace(before, after)], ["C.f"])
    assert r["verdict"] == verdict and said in " ".join([r["why"], *r["assumes"]])
    if verdict == "proved":   # such as docopt(__doc__)
        more = [t + "print(__doc__)\n" for t in (text, text.replace(before, after))]
        assert cli.rest_of_file(more, ["C.f"])["verdict"] == "not covered"
    assert cli.rest_of_file([text, text.replace("return 1", "return 2")], ["C.f"]) is None
    assert cli.rest_of_file(["x = u'a'\n", 'x = "a"\n'], []) is None


@pytest.mark.parametrize("old, new, assumed", [
    ("self.assertEquals(a, b)", "self.assertEqual(a, b)", 1),
    ("while 1: g(a)", "while True: g(a)", 0),
    ("g(set([x.y for x in a]))", "g({x.y for x in a})", 1),
    ("g(set(x.y for x in a))", "g({x.y for x in a})", 2),
    ("g(list(x.y for x in a))", "g([x.y for x in a])", 1),
    ("g(sorted(list(a.values()), key=b))", "g(sorted(a.values(), key=b))", 0),
])
def test_what_2to3_writes(old, new, assumed):
    same, given = modernized(method(old), method(new))
    assert same and len(given) == assumed


@pytest.mark.parametrize("old, new", [
    ("self.assertEquals(a, b)", "self.assertTrue(a, b)"),   # a mistake that is made: b is only the message then
    ("self.assertNotEquals(a, b)", "self.assertEqual(a, b)"),
    ("while a: g(a)", "while True: g(a)"),
    ("while 0: g(a)", "while True: g(a)"),
    ("g(set([x.y for x in a]))", "g([x.y for x in a])"),
    ("for x in list(a.items()): g(x)", "for x in a.items(): g(x)"),   # not if g changes a
    ("g(len(list(a)))", "g(len(a))"),
    ("g(list(a))", "g(a)"),
    ("print('x', a)", "print(('x', a))"),   # 2to3 without a future import
    ("g(type(a) is E)", "g(isinstance(a, E))"),
])
def test_what_2to3_gets_wrong_or_may(old, new):
    assert not modernized(method(old), method(new))[0]


@pytest.mark.parametrize("old, new", [
    ("x = 1\n        def h(): return x\n        return g(h, dict(a=a))", "x = 2\n        def h(): return x\n        return g(h, {'a': a})"),
    ("x = 1\n        def h(): return x\n        return g(h)", "def h(): return x\n        return g(h)"),
    ("x = g(a)\n        async def h():\n            def k(): x.y()\n        return h", "g(a)\n        async def h():\n            def k(): x.y()\n        return h"),
    ("try: g(a)\n        except E as x:\n            def h(): return x\n            h()", "try: g(a)\n        except E:\n            def h(): return x\n            h()"),
    ("x = 1\n        def h():\n            nonlocal x\n            x += 1\n        return h", "x = 5\n        def h():\n            nonlocal x\n            x += 1\n        return h"),
    ("def h(): return x\n        k(h)\n        for x in a:\n            if g(x): return True\n        return False", "def h(): return x\n        k(h)\n        return any(g(x) for x in a)"),
])
def test_a_function_inside_reads_the_variables_too(old, new):
    """The comparison is without the bodies of functions inside.  It must not take a variable that they read for one that nothing reads."""
    assert not modernized(method(old), method(new))[0]
    assert flow.mentioned_inside(flow.own(flow.own(tidy.functions(ast.parse(method(old)))["C.f"]))) >= {"x"}


@pytest.mark.parametrize("old, new", [
    ("g('%d' % (a > 2))", "g(f'{a > 2}')"),   # 1, and True
    ("g('%d' % (not a))", "g(f'{not a}')"),
    ("g('%d' % isinstance(a, int))", "g(f'{isinstance(a, int)}')"),
    ("g('%d' % float(a))", "g(f'{float(a)}')"),
    ("g('%d' % (a * 0.5))", "g(f'{a * 0.5}')"),
    ("x = (a,); g('%s' % x)", "x = (a,); g(f'{x}')"),
    ("a = tuple(a); x = a; g('%s' % x)", "a = tuple(a); x = a; g(f'{x}')"),
    ("return a + [a.pop()]", "return [*a, a.pop()]"),
    ("c = a; return a + [c.pop()]", "c = a; return [*a, c.pop()]"),
    ("x = 1; return sys._getframe().f_locals", "return sys._getframe().f_locals"),
])
def test_a_condition_that_is_seen_to_be_false_is_no_condition(old, new):
    assert not modernized(method(old), method(new))[0]


def test_a_class_with_its_own_assert_equals():
    top = "class T:\n    def assertEquals(self, a, b): return 2\n\n\n"
    assert not modernized(method("self.assertEquals(a, b)", top), method("self.assertEqual(a, b)", top))[0]


BIG = """
def f(a: int) -> int:
    if a > 9223372036854775806:
        return True
    else:
        return False


def ok(a: bool, b: bool) -> bool:
    if a:
        return True
    else:
        return False
"""


def test_what_tlc_cant_do_is_not_covered(tmp_path):
    """One such function must not stop the run for all the others."""
    jar = os.environ.get("TQ_TLA_JAR")
    if not jar:
        pytest.skip("no TLC")
    path = tmp_path / "a.py"
    path.write_text(BIG)
    cli.main([str(path), "--json", str(tmp_path / "out.json")])
    found = {x["function"]: x["verdict"] for x in json.loads((tmp_path / "out.json").read_text())}
    assert set(found) == {"f", "ok"}
    f = read(Module(BIG), "f")
    with pytest.raises(Unsupported, match="32 bits"):
        tla.check(jar, f, f)


def test_too_many_inputs_are_not_covered():
    names = "abcdeg"
    text = f"def f({', '.join(n + ': int' for n in names)}) -> bool:\n    return " + " and ".join(f"{n} > {9 ** i + 5}" for i, n in enumerate(names))
    f = read(Module(text), "f")
    with pytest.raises(Unsupported, match="too many inputs"):
        tla.domain(f, f)


@pytest.fixture
def tools(monkeypatch, tmp_path_factory):
    monkeypatch.setattr(cli, "Checker", lambda *a: Trusting("proved"))
    monkeypatch.setattr(cli.shutil, "which", lambda name: name)
    jar = tmp_path_factory.mktemp("jar") / "tla.jar"
    jar.write_bytes(b"")
    return ["--tla", str(jar), "--rattle", ""]


@pytest.mark.parametrize("encoding, first, letter", [("latin-1", b"# -*- coding: latin-1 -*-\n", "é"), ("koi8-r", b"#!/usr/bin/python\n# coding: koi8-r\n", "Ж"),
                                                     ("cp1252", b"# coding: cp1252\r\n", "€"), ("utf-8", b"\xef\xbb\xbf", "é")])
def test_a_file_keeps_its_encoding(tmp_path, tools, encoding, first, letter):
    end = "\r\n" if b"\r" in first else "\n"
    lines = ["def f(a):", "    if a:", f'        return g("{letter}")', "    else:", f'        return h("{letter}")  # {letter}', ""]
    path = tmp_path / "a.py"
    path.write_bytes(first + end.join(lines).encode(encoding))
    assert cli.main([str(path), "--write", *tools]) == 0
    lines[3:5] = [lines[4][4:]]
    assert path.read_bytes() == first + end.join(lines).encode(encoding)


def test_what_python_refuses_is_not_read(tmp_path):
    for i, raw in enumerate((b"# coding: nonesuch\nx = 1\n", 'x = "é"\n'.encode("latin-1"))):
        path = tmp_path / f"{i}.py"
        path.write_bytes(raw)
        with pytest.raises((SyntaxError, UnicodeDecodeError)):
            cli.source(path)


def test_one_function_that_is_too_deep_does_not_stop_the_run(tmp_path, tools, capsys):
    (tmp_path / "a.py").write_text("def f(a):\n    if a:\n        return " + " + ".join("a" * 3000) + "\n    else:\n        return 2\n")
    (tmp_path / "b.py").write_text("def f(a):\n    if a:\n        return g(1)\n    else:\n        return h(2)\n")
    assert cli.main([str(tmp_path), "--json", str(tmp_path / "out.json"), *tools]) == 2
    assert "a.py" in capsys.readouterr().err
    found = {os.path.basename(x["file"]): x["verdict"] for x in json.loads((tmp_path / "out.json").read_text())}
    assert found.pop("a.py") == "not read" and set(found) == {"b.py"} and found["b.py"] != "not read"


@pytest.mark.parametrize("body", [
    '    """doc"""\n    pass  # pragma: no cover\n',
    "    a()\n    return  # done\n",
    "    for x in a:\n        b(x)\n        continue  # the next one\n",
    "    return a()\n    # or else, if that breaks:\n    return b()\n",
])
def test_a_line_with_a_comment_is_not_taken_away(body):
    assert tidy.tidy(HEAD + body, "f", set(), 100) == (HEAD + body, [])
    bare = HEAD + re.sub(" +# .*\n", "\n", body)
    assert tidy.tidy(bare, "f", set(), 100)[1] != []


def test_no_edit_may_lose_a_comment(monkeypatch):
    """Not even one of a rule that doesn't look for them."""
    text = HEAD + "    a()  # why\n    b()\n"
    monkeypatch.setattr(tidy, "edits", lambda source, *_: iter([("a rule", 2, 2, [])] if "a()" in "".join(source.lines) else []))
    assert tidy.tidy(text, "f", set(), 100) == (text, [])
    assert tidy.tidy(text.replace("  # why", ""), "f", set(), 100) == (HEAD + "    b()\n", ["a rule"])


@pytest.mark.parametrize("odd", "\v\x1c\x1d\x1e\x85\u2028\u2029")
def test_only_a_line_end_ends_a_line(tmp_path, tools, odd):
    """str.splitlines() stops at these too, Python doesn't.  One of them in a string stopped the whole run."""
    text = f"X = 'a{odd}b'\n\n\ndef f(a):\n    s = 'x{odd}y'\n    if a:\n        return g(s)\n    else:\n        return h(s)\n\n\ndef k(xs: list[int]) -> bool:\n    for x in xs:\n        if x == 3:\n            return True\n    return False\n"
    path = tmp_path / "a.py"
    path.write_bytes(text.encode())
    assert cli.main([str(path), "--write", *tools]) == 0
    new = path.read_bytes().decode()
    assert new.startswith(text[:text.index("    else:")] + "    return h(s)\n") and "return any(x == 3 for x in xs)" in new


def test_an_edit_in_a_part_of_a_file_is_the_edit_in_the_file():
    """Only the top-level statement with the function is read again for each edit; two of the same name keep their number."""
    one = "    if a:\n        return 1\n    else:\n        return 2\n"
    two = "    if a:\n        return 1\n    return 2\n"
    f = "def f(a):\n"
    text = "# first\n" + f + one + "# between\n@d(\n  1)\n" + f + one + "\nif x:\n" + "".join("    " + line + "\n" for line in (f + one).splitlines()) + "# last\n"
    assert list(tidy.functions(ast.parse(text))) == ["f", "f#2", "f#3"]
    new, did = tidy.tidy(text, "f#2", set(), 100)
    assert new == "# first\n" + f + one + "# between\n@d(\n  1)\n" + f + two + text[text.index("\nif x:"):] and len(did) == 1
    assert tidy.tidy(text, "f", set(), 100)[0] == "# first\n" + f + two + text[text.index("# between"):]
    assert tidy.tidy(text, "f#3", set(), 100)[0] == text[:text.index("\nif x:")] + "\nif x:\n" + "".join("    " + line + "\n" for line in (f + two).splitlines()) + "# last\n"


def test_a_link_in_a_folder_is_not_written_through(tmp_path, tools, capsys):
    """It has another name too, or is not in the folder at all.  And one that leads nowhere must not stop the run."""
    old = "def f(a):\n    if a:\n        return g(1)\n    else:\n        return h(2)\n"
    new = "def f(a):\n    if a:\n        return g(1)\n    return h(2)\n"
    folder = tmp_path / "in"
    folder.mkdir()
    for path in (tmp_path / "outside.py", folder / "b.py"):
        path.write_text(old)
    for name, to in (("a.py", "nowhere.py"), ("c.py", "b.py"), ("d.py", "../outside.py")):
        (folder / name).symlink_to(to)
    out = tmp_path / "out.json"
    assert cli.main([str(folder), "--write", "--json", str(out), *tools]) == 0
    assert [os.path.basename(r["file"]) for r in json.loads(out.read_text())] == ["b.py"]
    assert (folder / "b.py").read_text() == new and (tmp_path / "outside.py").read_text() == old and (folder / "c.py").is_symlink()
    assert "links to other files" in capsys.readouterr().out
    assert cli.main([str(folder / "d.py"), "--write", *tools]) == 0   # named itself, it is what was asked for
    assert (tmp_path / "outside.py").read_text() == new
    other = tmp_path / "other"
    other.mkdir()
    (other / "a.py").write_text(old)
    (other / "b.py").write_text(old)
    assert cli.main([str(folder), "--against", str(other), "--json", str(out), *tools]) == 2   # a.py can't be read
    assert ("b.py", "proved") in [(r["file"], r["verdict"]) for r in json.loads(out.read_text())]


@pytest.mark.parametrize("breaks", ["fsync", "replace", "utime"])
def test_a_write_that_is_cut_short_leaves_the_file_as_it_was(tmp_path, tools, monkeypatch, capsys, breaks):
    old = "def f(a):\n    if a:\n        return g(1)\n    else:\n        return h(2)\n"
    for name in "ab":
        (tmp_path / f"{name}.py").write_text(old)
    real, times = getattr(os, breaks), []

    def once(*args, **more):
        times.append(1)
        if len(times) == 1:
            raise OSError("No space left on device")
        return real(*args, **more)
    monkeypatch.setattr(cli.os, breaks, once)
    assert cli.main([str(tmp_path), "--write", *tools]) == 2
    assert "a.py: not written: No space left" in capsys.readouterr().err
    assert (tmp_path / "a.py").read_text() == old and "else" not in (tmp_path / "b.py").read_text()   # and the next one is done
    assert sorted(os.listdir(tmp_path)) == ["a.py", "b.py"]


def test_a_file_that_is_written_keeps_its_mode_and_its_other_names(tmp_path):
    one, two, script = tmp_path / "one.py", tmp_path / "two.py", tmp_path / "script.py"
    one.write_bytes(b"x = 1  # long\n")
    os.link(one, two)
    script.write_bytes(b"x = 1\n")
    script.chmod(0o755)
    (tmp_path / "link.py").symlink_to("script.py")
    cli.replace(str(one), b"x = 2\n")
    cli.replace(str(tmp_path / "link.py"), b"x = 2\n")
    assert one.read_bytes() == two.read_bytes() == script.read_bytes() == b"x = 2\n"
    assert script.stat().st_mode & 0o777 == 0o755 and (tmp_path / "link.py").is_symlink() and len(os.listdir(tmp_path)) == 4


def test_a_second_name_for_a_list_is_refused():
    """What happens to a list happens under both of its names, and the caller's own list is not a copy of it."""
    for body in ("a = []\n    b = a\n    for x in xs:\n        a.append(x)\n    return b", "out = xs\n    return out"):
        with pytest.raises(Unsupported, match="second name for the list"):
            read(Module(f"def f(xs: list[int]):\n    {body}\n"), "f")
    read(Module("def f(xs: list[int]):\n    a = []\n    a = a\n    for x in xs:\n        a.append(x)\n    return a\n"), "f")


@pytest.mark.parametrize("body, why", [
    ("return k in (0, xs[0])", "in a tuple"),             # Python reads xs[0] even if k is 0
    ("return xs or k == 1", "a test on list"),            # the list itself, not whether it has items
    ("return (xs and k == 1) == True", "a test on list"),
])
def test_what_the_model_would_get_wrong_is_refused(body, why):
    with pytest.raises(Unsupported, match=why):
        read(Module(f"def f(xs: list[int], k: int):\n    {body}\n"), "f")


def test_code_after_a_return_is_no_part_of_the_model():
    body = "    if k:\n        return []\n        k2 = list(xs)\n    return [x for x in xs]\n"
    dead = read(Module("def f(xs: list[int], k: bool):\n" + body + "    return list(xs)\n"), "f")
    assert str(dead.body).count("return") == 2 and "k2" not in str(dead.body)
    read(Module("def f(xs: list[int], k: int):\n    if xs or k == 1:\n        return 1\n    return 0\n"), "f")


def test_a_mistake_of_the_tool_itself_does_not_stop_the_run(monkeypatch):
    checker = cli.Checker("no jar", None)
    monkeypatch.setattr(checker, "checked", lambda *a: (_ for _ in ()).throw(cli.Mistranslated("on [1] CPython gives 2")))
    got = checker.check(None, None, "f")
    assert got["verdict"] == "not covered" and got["why"] == "a mistake in tq debt itself, please report it: on [1] CPython gives 2"


HAS = "def %s(xs: list[int], k: int):\n    found = False\n    for i in range(len(xs)):\n        if xs[i] == k:\n            found = True\n    return found\n\n\n"
FLAG = "OLD = False\n\n\ndef f(xs: list[int], k: int):\n    if OLD:\n        return False\n    return k in (1, 2)\n\n\n"


@pytest.mark.parametrize("more, other, edited", [
    ("", "import m\nm.has([1], 1) == 2\n", True),
    ("def on(name):\n    globals()[name] = 1\n", "", False),
    ("import sys\nsetattr(sys.modules[__name__], 'O' 'LD', True)\n", "", False),
    ("exec('x = 1')\n", "", False),
    ("", "mock.patch('m.has')\nOLD\n", False),
    ("", "import m\nm.has = len\nm.OLD = 1\n", False),
])
def test_flags_and_copies_stay_if_something_may_replace_them(tmp_path, more, other, edited):
    text = FLAG + HAS % "has" + HAS % "owns" + more
    (tmp_path / "m.py").write_text(text)
    (tmp_path / "other.py").write_text(other)
    checker = cli.Checker("no jar", None)
    checker.checked = lambda old, new, name: {"function": name, "assumes": [], "verdict": "proved", "why": ""}
    now, _ = cli.clean(str(tmp_path / "m.py"), text, None, checker, lambda record: None)
    assert ("return has(xs, k)" in now) == edited and ("if OLD" not in now) == edited


def test_a_call_in_place_of_a_copy_has_a_condition(monkeypatch):
    def stop(*a):
        raise Unsupported("no TLC here")
    monkeypatch.setattr(cli.tla, "check", stop)
    old, new = Module(HAS % "has" + HAS % "owns"), Module(HAS % "has" + "def owns(xs: list[int], k: int):\n    return has(xs, k)\n")
    assert "nothing replaces has while the program runs" in cli.Checker("no jar", None).check(old, new, "owns")["assumes"]


@pytest.mark.parametrize("old, new", [
    ("def f(a):\n    a()\n\n    return\n\n\ndef g():\n    pass\n", "def f(a):\n    a()\n\n\ndef g():\n    pass\n"),
    ("def f(a):\n    a()\n\n    return\n", "def f(a):\n    a()\n"),
    ("def f(a):\n    a()\n\n    return\ndef g():\n    pass\n", "def f(a):\n    a()\n\ndef g():\n    pass\n"),
    ("def f(a):\n    a()\n\n    pass\n\n    b()\n", "def f(a):\n    a()\n\n    b()\n"),
    ("def f(a):\n    a()\n\n    pass\n    b()\n", "def f(a):\n    a()\n\n    b()\n"),
    ('def f(a):\n    """Text.\n\n    """\n\n    pass\n\n\nx = 1\n', 'def f(a):\n    """Text.\n\n    """\n\n\nx = 1\n'),
])
def test_what_goes_takes_the_empty_lines_before_it_along(old, new):
    assert tidy.tidy(old, "f", frozenset(), 100)[0] == new


def test_a_type_hint_alone_adds_no_other_condition():
    """The code is the same, so nothing in it has to be read as another spelling."""
    text = "def f(a)%s:\n    try:\n        a()\n    except IOError:\n        pass\n    with contextlib.suppress(OSError):\n        a()\n"
    [(name, assumed, versions)] = cli.changed(Module(text % ""), Module(text % " -> None"))
    assert assumed == ["nothing reads its type hints, which changed"] and ast.dump(versions[0]) == ast.dump(versions[1])
    [(name, assumed, _)] = cli.changed(Module(text % ""), Module((text % " -> None").replace("OSError", "IOError")))
    assert len(assumed) > 1


BRANCH = "def %s(a):\n    if a:\n        return 1\n    else:\n        return b(a)\n"
MANY = ("# first\n\nimport x\n\n" + BRANCH % "f" + "\n\n@d(\n    1)\n" + BRANCH % "f" + "# between\nclass A:\n    @p\n    " + (BRANCH % "f").replace("\n", "\n    ").rstrip(" ")
        + "\nif x:\n    " + (BRANCH % "g").replace("\n", "\n    ").rstrip(" ") + "else:\n    " + (BRANCH % "g").replace("\n", "\n    ").rstrip(" ") + "x = 1; y = 2\n# last\n")


def test_a_file_in_parts_is_the_file():
    parts, names = tidy.parts(MANY), list(tidy.functions(ast.parse(MANY)))
    assert "".join(p for p, _, _ in parts) == MANY and len(parts) == 1     # x = 1; y = 2 share a line
    parts = tidy.parts(MANY.replace("; ", "\n"))
    assert "".join(p for p, _, _ in parts) == MANY.replace("; ", "\n") and len(parts) == 8
    assert [n for _, _, local in parts for n in local] == names == ["f", "f#2", "A.f", "g", "g#2"]
    assert [local for _, _, local in parts if local] == [{"f": "f"}, {"f#2": "f"}, {"A.f": "A.f"}, {"g": "g", "g#2": "g#2"}]


@pytest.mark.parametrize("text", [MANY, MANY.replace("; ", "\n")])
def test_every_function_of_a_file_in_parts_is_tidied(tmp_path, text):
    now, records, _ = clean(text, tmp_path)
    assert set(records) == {"f", "f#2", "A.f", "g", "g#2"} and now.count("else:") == 1
    assert now == text.replace("    else:\n        return b(a)", "    return b(a)").replace("        else:\n            return b(a)", "        return b(a)")


def test_a_long_file_is_not_read_again_for_each_edit(tmp_path, monkeypatch):
    sizes, parse = [], ast.parse
    monkeypatch.setattr(ast, "parse", lambda text, *a, **k: sizes.append(len(text)) or parse(text, *a, **k))
    text = "\n\n".join(BRANCH % f"f{i}" for i in range(60))
    clean(text, tmp_path)
    assert sum(n > len(text) // 2 for n in sizes) < 20


def test_first_runs_at_once_share_a_workspace(tmp_path):
    """pre-commit, for one, starts several at a time."""
    code = "import sys, time; from tq.debt import rattle\nwhile time.time() < float(sys.argv[2]): pass\nfor i in range(40): rattle.Prover('/rattle', 'bazel', f'{sys.argv[1]}/{i}')"
    at = str(time.time() + 1.5)
    runs = [subprocess.Popen([sys.executable, "-c", code, str(tmp_path), at], cwd=ROOT, stderr=subprocess.PIPE, text=True) for _ in range(4)]
    assert [run.communicate()[1] for run in runs] == [""] * 4
    module = tmp_path / "0" / "MODULE.bazel"
    first = rattle.Prover("/a path/typo", "bazel", str(tmp_path / "0"))
    second = rattle.Prover("/another", "bazel", str(tmp_path / "0"))   # the path was put right, or Rattle was moved
    assert '"/another"' in module.read_text() and "typo" not in module.read_text()
    with first.alone():   # each proof is by the Rattle that was asked for, whoever was there in between
        assert '"/a path/typo"' in module.read_text()
    with second.alone():
        assert '"/another"' in module.read_text()
    module.write_text('module(name = "mine")\n')
    with pytest.raises(RuntimeError, match="is not from tq debt"):
        rattle.Prover("/another", "bazel", str(tmp_path / "0"))
    assert module.read_text() == 'module(name = "mine")\n'


def test_what_is_missing_is_said_before_anything_is_made(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli.shutil, "which", lambda name: None if name == "nobazel" else name)
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "t.jar").write_text("")
    (tmp_path / "repo" / "rattle").mkdir(parents=True)
    (tmp_path / "repo" / "rattle" / "MODULE.bazel").write_text("")

    def said(*args):
        assert cli.main([str(tmp_path / "a.py"), "--workspace", str(tmp_path / "ws"), *args]) == 2
        assert not (tmp_path / "ws").exists()
        return capsys.readouterr().err
    jar = ["--tla", str(tmp_path / "t.jar")]
    assert "$TQ_TLA_JAR" in said("--tla", "") and "/no.jar is no file" in said("--tla", "/no.jar")
    assert "/nowhere is not it; give it with" in said(*jar, "--rattle", "/nowhere", "--bazel", "b")
    assert f"it is {tmp_path / 'repo' / 'rattle'}" in said(*jar, "--rattle", str(tmp_path / "repo"), "--bazel", "b")
    assert "no nobazel on the PATH" in said(*jar, "--rattle", str(tmp_path / "repo" / "rattle"), "--bazel", "nobazel")


def test_a_name_that_the_terminal_cannot_show(tmp_path, tools):
    (tmp_path / "a.py").write_text("def naïve(a):\n    if a:\n        return 1\n    else:\n        b('ü')\n", encoding="utf-8")
    code = f"import sys; sys.path.insert(0, {os.path.dirname(__file__)!r}); import test_debt as t; t.cli.Checker = lambda *a: t.Trusting('proved'); t.cli.shutil.which = str; sys.exit(t.cli.main(sys.argv[1:]))"
    ran = subprocess.run([sys.executable, "-c", code, *tools, str(tmp_path / "a.py"), "--write"], cwd=ROOT, capture_output=True,
                         env={**os.environ, "PYTHONIOENCODING": "ascii"})
    assert ran.returncode == 0 and b"na\\xefve" in ran.stdout, ran.stderr
    assert "    b('ü')" in (tmp_path / "a.py").read_text(encoding="utf-8")


def test_a_json_file_that_cannot_be_written_is_said_first(tmp_path, tools, capsys):
    path = tmp_path / "a.py"
    path.write_text(BRANCH % "f")
    with pytest.raises(SystemExit):
        cli.main([*tools, str(path), "--write", "--json", str(tmp_path / "no" / "x.json")])
    assert "--json: " in capsys.readouterr().err and path.read_text() == BRANCH % "f"


@pytest.mark.parametrize("old, new, assumed", [
    ("return a + b\n    return '<' + a + '>' + b", "return a + b", []),                          # a line that never runs
    ("if a:\n        return a + b\n    else:\n        return '<' + a", "if a:\n        return a + b\n    return '<' + a", []),
    ("return '<' + a + '>'", "return f'<{a}>'", ["a is a plain str"]),
])
def test_no_condition_that_the_versions_do_without(old, new, assumed):
    [(_, got, _)] = cli.changed(*(Module(f"def f(a, b):\n    {body}\n") for body in (old, new)))
    assert got == assumed


@pytest.mark.parametrize("text, names", [
    ("globals()['a'] = 1", {"a"}), ("g = globals()\ng['a'] = 1", {"a"}), ("g = globals()\nh = g\nh[x] = 1", {"*"}), ("globals().update(b)", {"*"}),
    ("g = globals()\ng |= {'a': 1}", {"*"}), ("setattr(sys.modules[__name__], 'a', 1)", {"a"}), ("m = sys.modules[__name__]\nsetattr(m, n, 1)", {"*"}),
    ("import builtins as b\nb.list = 1", {"list"}), ("vars(builtins)['a'] = 1", {"a"}), ("del globals()['a']", {"a"}), ("locals()['a'] = 1", {"a"}),
    ("exec(x)", {"*"}), ("exec(x, None)", {"*"}), ("exec(x, globals())", {"*"}), ("f(globals())", {"*"}), ("a.b = globals()", {"*"}),
    ("for g in [globals()]: g['a'] = 1", {"*"}), ("def f(): return globals()", {"*"}),
    ("x = globals()['a']\nf(x)", set()), ("globals().get('a')", set()), ("'%(a)s' % globals()", set()), ("setattr(self, n, 1)", set()),
    ("def f(): locals()['a'] = 1", set()), ("exec(x, scope)", set()), ("builtins.list", set()), ("'a' in globals()", set()),
])
def test_names_that_a_file_replaces_in_itself(text, names):
    assert model.replaced(ast.parse(text)) == names


@pytest.mark.parametrize("first, same", [("globals()['list'] = tuple", False), ("globals()[x] = tuple", False), ("globals()['other'] = tuple", True)])
def test_a_builtin_replaced_through_globals(first, same):
    old, new = (Module(f"{first}\ndef f():\n    return g({v})\n") for v in ("list()", "[]"))
    [(_, _, (a, b))] = cli.changed(old, new)
    assert (ast.dump(a) == ast.dump(b)) is same


def test_a_constant_replaced_through_globals_is_none():
    assert Module("N = 3\nM = 4\nglobals()['N'] = 5").constants == {"M": 4}
    assert Module("N = 3\nglobals()[x] = 5").constants == {}


def test_blocks_that_are_indented_with_tabs():
    nested = HEAD + "\tif a:\n\t\t# why\n\t\tif b:\n\t\t\tc(1,\n\t\t\t  2)\n\n\t\t\td()\n"
    assert tidy.tidy(nested, "f", set(), 100)[0] == HEAD + "\t# why\n\tif a and b:\n\t\tc(1,\n\t\t  2)\n\n\t\td()\n"
    leaves = HEAD + "\tif a:\n\t\treturn 1\n\telse:\n\t\t# so\n\t\tb()\n\t\tc()\n"
    assert tidy.tidy(leaves, "f", set(), 100)[0] == HEAD + "\tif a:\n\t\treturn 1\n\t# so\n\tb()\n\tc()\n"
    assert tidy.tidy(HEAD + "\tif a:\n\t\tif b:\n\t\t\tc()\n", "f", set(), 14)[1] == []    # a tab is as wide as 4


@pytest.mark.parametrize("line", ["\t\t\tc(1,\n        2)", "\t\t\tc()\n        # so"])
def test_a_line_that_is_indented_in_another_way_does_not_move(line):
    assert tidy.tidy(HEAD + f"\tif a:\n\t\tif b:\n{line}\n\t\t\td()\n", "f", set(), 100)[1] == []


def test_tabs_in_strings_and_in_lines_that_go_on_are_no_odd_layout():
    assert not tidy.odd_layout("def f():\n    x = \'\'\'\n\ty\'\'\'\n    g(1,\n\t2)\n")
    assert tidy.odd_layout("def f():\n    x\ndef g():\n\ty\n") and tidy.odd_layout("def f():\n \tx\n") and tidy.odd_layout("\f\n")


def test_a_long_list_of_names_is_cut():
    assert cli.some(["a"] * 8) == ", ".join("a" * 8) and cli.some(["a"] * 1010).endswith("a and 1,002 more")


@pytest.mark.parametrize("text, moves", [
    ('"a "\n              "b"', True), ('f"a {b}"\n              "c"', True), ('("a "\n               \'b\')', True),
    ('"""a\n    b"""', False), ('"a \\\n              b"', False), ('f"""a\n    {b}"""', False), ('"a" """b\n    c"""', False),
])
def test_only_a_line_that_starts_in_a_string_can_not_move(text, moves):
    for before, after in ((f"    if a:\n        if b:\n            c({text})\n", "    if a and b:\n"), (f"    if a:\n        return 1\n    else:\n        c({text})\n", "    c(")):
        now, did = tidy.tidy(HEAD + before, "f", set(), 100)
        assert bool(did) is moves and ("\n" + after in now) is moves
        if moves:
            assert [n.value for n in ast.walk(ast.parse(now)) if isinstance(n, ast.Constant)] == [n.value for n in ast.walk(ast.parse(HEAD + before)) if isinstance(n, ast.Constant)]


def test_a_docstring_that_changed_is_a_condition_of_a_proof_by_values_too(tmp_path):
    for name, text, code in (("a", "One", "if k > 0:\n        return True\n    return False"), ("b", "Two", "return k > 0"), ("c", "One", "return k > 0")):
        (tmp_path / name).write_text(f'def f(k: int):\n    """{text}."""\n    {code}\n')

    class ByValues:
        check = staticmethod(lambda old, new, name: {"function": name, "verdict": "proved", "why": "", "assumes": ["ints fit in 64 bits"]})
    for new, assumes in (("b", ["nothing reads its docstring, which changed", "ints fit in 64 bits"]), ("c", ["ints fit in 64 bits"])):
        [record] = cli.against(str(tmp_path / "a"), str(tmp_path / new), (), ByValues, lambda r: None)
        assert record["assumes"] == assumes


@pytest.mark.parametrize("before, after, more, verdict", [
    ('"""One."""', '"""Two."""', "", "proved"), ('"""One."""', '"""Two."""', "x = f.__doc__", "not proved"), ('"""One."""', '"""Two."""', "inspect.getdoc(f)", "not proved"),
    ('"""One."""', '"""Two."""', "docopt(__doc__)", "proved"), ('"""One."""', '"""Two."""', "typing.get_type_hints(f)", "proved"),
    ("", " -> int", "typing.get_type_hints(f)", "not proved"), ("", " -> int", "x = f.__doc__", "proved"),
])
def test_a_condition_that_the_file_itself_breaks(tmp_path, before, after, more, verdict):
    for name, text in (("a", before), ("b", after)):
        hint, doc = ("", text) if '"' in text else (text, "")
        (tmp_path / name).write_text(f"def f(k){hint}:\n    {doc}\n    return g(k)\n\n{more}\n")

    class Same:
        check = staticmethod(lambda old, new, name: {"function": name, "verdict": "not covered", "why": "", "assumes": []})
        check_flow = staticmethod(lambda old, new, name, rebound: {"function": name, "verdict": "proved", "why": "", "assumes": []})
    [record] = cli.against(str(tmp_path / "a"), str(tmp_path / "b"), (), Same, lambda r: None)
    assert record["verdict"] == verdict and ("reads such" in record["why"]) == (verdict != "proved")


@pytest.mark.parametrize("old, new, assumed", [
    ("'[%s]' % ', '.join(a)", "'[{}]'.format(', '.join(a))", []), ("'[%s]' % 'x{}'.format(a)", "'[{}]'.format('x{}'.format(a))", []),
    ("'[%s]' % a.join(b)", "'[{}]'.format(a.join(b))", ["a.join(b) is no tuple", "format() and str() give the same for a.join(b)"]),
    ("'[%s]' % a", "'[{}]'.format(a)", ["a is no tuple", "format() and str() give the same for a"]),
])
def test_what_is_surely_a_text_needs_no_condition(old, new, assumed):
    [(_, got, (a, b))] = cli.changed(*(Module(f"def f(a, b):\n    return g({x})\n") for x in (old, new)))
    assert got == assumed and ast.dump(a) == ast.dump(b)


@pytest.mark.parametrize("text, condition, broken", [
    ("def f(a=2.5): pass", "a is an int (it has no annotation)", "2.5"), ("def f(a=None): pass", "a is an int (it has no annotation)", "None"),
    ("def f(a): pass\nf(-1.5)", "a is an int (it has no annotation)", "-1.5"), ("def f(b, a): pass\nf(1, a='x')", "a is a bool (it has no annotation)", "'x'"),
    ("def f(a): pass\nf(3)", "a is a bool (it has no annotation)", "3"), ("def f(a): pass\nf(['x'])", "a is a list of ints (it has no annotation)", "['x']"),
    ("def f(*, a=()): pass", "a is a list of ints (it has no annotation)", "()"), ("def f(a): pass\nf(float(x))", "a is an int (it has no annotation)", "float(x)"),
    ("def f(a): pass\nf((1, 2))", "a is no tuple", "(1, 2)"), ("def f(a): pass\nf(True)", "a is a plain int", "True"), ("def f(a): pass\nf((1,))", "a is a plain list", "(1,)"),
    ("def f(a=1): pass\nf(True)\nf(x)\nf(*y, 'x')\nf(**z)", "a is an int (it has no annotation)", None), ("def f(a): pass\nf([1, 'x'])", "a is a plain list", None),
    ("def f(a): pass\nf([])\nf([1])", "a is a list of ints (it has no annotation)", None), ("def f(a): a = str(a)\nf((1,))", "a is no tuple", None),
    ("def f(a): pass\ng(2.5)\nx.f(2.5)", "a is an int (it has no annotation)", None), ("def f(a): pass\nf(2.5)", "a.b is a plain int", None),
])
def test_a_guess_that_the_file_itself_contradicts(text, condition, broken):
    said = model.contradicted(Module(text), "f", ["ints fit in 64 bits", condition])
    assert said is None if broken is None else said.endswith(f"in the file it is also {broken}")


def test_super_is_left_alone_if_the_name_of_the_class_stands_for_something_else_too():
    text = "class C(B):\n    def m(self):\n        return {}.m()\n"
    for more, same in (("", True), ("C = G\n", False), ("def h():\n    global C\n    C = G\n", False)):
        [(_, _, (a, b))] = cli.changed(Module(text.format("super(C, self)") + more), Module(text.format("super()") + more))
        assert (ast.dump(a) == ast.dump(b)) is same


@pytest.mark.parametrize("arguments, assumed, broken", [
    ("a: bool = 5", "a is a bool (as its annotation says)", "a is taken for a bool, but in the file it is also 5"),
    ("a: bool = None", "a is a bool (as its annotation says)", "a is taken for a bool, but in the file it is also None"),
    ("a: bool = True", "a is a bool (as its annotation says)", None), ("a: bool", "a is a bool (as its annotation says)", None),
    ("a=True", "a is a bool (it has no annotation)", None),
])
def test_an_annotation_is_a_condition_too(arguments, assumed, broken):
    module = Module(f"def f({arguments}):\n    if a == True:\n        return 1\n    return 2\n")
    function = model.read(module, "f")
    assert function.assumed == [assumed] and model.contradicted(module, "f", function.assumed) == broken


def test_a_star_import_may_bring_another_value_of_a_constant():
    for text, known in (("L = 10\nfrom m import *", {}), ("from m import *\nL = 10", {"L": 10}), ("L = True\ntry:\n    from m import *\nexcept E: pass\nK = 2", {"K": 2}),
                        ("L = 10\nfrom m import x", {"L": 10})):
        assert Module(text).constants == known


def test_a_constant_that_a_function_is_called_with_can_break_a_condition():
    says = ["a is a bool (as its annotation says)"]
    for top, broken in (("D = 5", True), ("D = True", False), ("D = 5\nD = x", False)):
        assert bool(model.contradicted(Module(f"{top}\ndef f(a: bool): pass\nf(D)"), "f", says)) is broken
        assert bool(model.contradicted(Module(f"{top}\ndef f(a: bool = D): pass"), "f", says)) is broken


@pytest.mark.parametrize("more, kept", [
    ("", False), ("load_into(__name__)", True), ("log = getLogger(__name__)", False), ("__all__ = ['NEW']", True), ("def g(m): return getattr(m, 'NEW')", True), ("FLAGS = ['RENEW', 'NEW_ONE']", False), ("execfile('local.py')", True),
    ("f.__globals__['NEW'] = True", True), ("f.__globals__['OLD'] = True", False), ("sys._getframe().f_globals.update(x)", True), ("print(sys._getframe(1).f_globals['__name__'])", False),
])
def test_a_flag_that_its_own_file_may_set_by_name_stays(tmp_path, more, kept):
    text = f"NEW = False\n\n\ndef f(a: int):\n    if NEW:\n        return a > 1\n    return a > 2\n\n\n{more}\n"

    class Yes:
        def check(self, old, new, name):
            return {"function": name, "verdict": "proved", "why": "", "assumes": []}
    assert ("if NEW" in cli.clean(str(tmp_path / "a.py"), text, None, Yes(), lambda record: None)[0]) is kept


@pytest.mark.parametrize("text, may", [
    ("a.a1([], 1)", False), ("if a.a1 (x) == 2: pass", False), ("from a import a1", False), ("a.a11 = 1", False), ("a.a1 = x", True), ("a.a1, z = x", True),
    ("with x as a.a1: pass", True), ("del a.a1", True), ("patch.multiple('a', a1=x)", True), ("patch('a.a1')", True), ("a.a1.__code__ = x", True),
])
def test_what_in_another_file_may_replace_a_function(tmp_path, text, may):
    (tmp_path / "a.py").write_text("")
    (tmp_path / "b.py").write_text(text)
    assert bool(cli.mentioned_elsewhere(str(tmp_path / "a.py"), ["a1"], cli.PATCHED)) is may


@pytest.mark.parametrize("more", ["h(f.__annotate__)", "annotationlib.call_annotate_function(f, 1)", "inspect.getfullargspec(f)", "typing.get_type_hints(f)"])
def test_what_reads_type_hints(more):
    assert re.search(cli.READERS["type hints"], more)


@pytest.mark.skipif(sys.version_info < (3, 14), reason="t-strings are new in Python 3.14")
@pytest.mark.parametrize("old, new", [("t'{str(a)}'", "t'{a}'"), ("t'{a!s}'", "t'{a}'"), ("t'{a==1}'", "t'{a == 1}'"), ("t'{(a)}'", "t'{a}'"), ("t'{a.get(1, None)}'", "t'{a.get(1)}'"),
                                      ("t'{a}'", "f'{a}'")])
def test_a_t_string_keeps_the_text_of_its_parts(old, new):
    [(_, _, (a, b))] = cli.changed(*(Module(f"def f(a):\n    return {x}\n") for x in (old, new)))
    assert ast.dump(a) != ast.dump(b)


@pytest.mark.parametrize("test, made, kept", [
    ("sys.version_info >= (3, 14)", "", True), ("sys.platform == 'win32' and a", "", True), ("TYPE_CHECKING", "", True), ("not typing.TYPE_CHECKING", "", True),
    ("a.platform", "", False), ("a", "", False), ("a", "def g(): pass", True), ("a", "class g: pass", True),
])
def test_an_else_that_a_type_checker_needs_stays(test, made, kept):
    text = f"def f(a):\n    if {test}:\n        {made or 'x()'}\n        return 1\n    else:\n        {made or 'y()'}\n        return 2\n"
    now, _ = cli.tidied(text, None, set(), Trusting(), lambda record: None, 100)
    assert ("else:" in now) is kept


@pytest.mark.parametrize("text, same", [
    ("    if TYPE_CHECKING:\n        if a:\n            x()\n", True), ("    if a:\n        if sys.version_info >= (3, 14):\n            x()\n", True), ("    if a:\n        if b:\n            x()\n", False),
    ("    \"\"\"Does nothing.\"\"\"\n    return\n", True), ("    \"\"\"Does it.\"\"\"\n    x()\n    return\n", False), ("    x()\n    return\n", False),
])
def test_what_is_there_for_a_reader_or_a_type_checker_stays(text, same):
    text = f"def f(a):\n{text}"
    assert (cli.tidied(text, None, set(), Trusting(), lambda record: None, 100)[0] == text) is same


@pytest.mark.parametrize("files, length", [
    ({}, 100), ({"pyproject.toml": "[tool.black]\nline-length = 79"}, 79), ({"pyproject.toml": "[tool.black]\npreview = true"}, 88), ({"pyproject.toml": "[tool.ruff]\nline-length = 120"}, 120),
    ({"pyproject.toml": "[tool.ruff.lint]\nselect = ['E']"}, 100), ({"pyproject.toml": "[tool.ruff.format]\nquote-style = 'single'"}, 88), ({"ruff.toml": "line-length = 90"}, 90),
    ({".flake8": "[flake8]\nmax-line-length = 80"}, 80), ({"setup.cfg": "[flake8]\nmax-line-length = 160"}, 100), ({"tox.ini": "[pycodestyle]\nmax-line-length = 72"}, 72),
    ({".flake8": "[flake8]\nmax-line-length = 80", "pyproject.toml": "[tool.black]\nline-length = 90"}, 90), ({"pyproject.toml": "[tool.black\n"}, 100), ({"pyproject.toml": "tool = 1"}, 100),
    ({"setup.cfg": "[flake8]\nmax-line-length = wide"}, 100), ({"src/pyproject.toml": "[project]\nname = 'x'", "ruff.toml": "line-length = 70"}, 70),
    ({"src/a/ruff.toml": "line-length = 60", "ruff.toml": "line-length = 70"}, 60), ({"src/.git/x": "", "ruff.toml": "line-length = 70"}, 100),
])
def test_the_longest_line_is_that_of_the_project(tmp_path, files, length):
    for name, text in {"src/a/b.py": "", ".git/x": "", **files}.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text)
    assert cli.line_length(tmp_path / "src" / "a" / "b.py") == length


def test_work_in_several_processes_comes_back_in_order_and_survives_a_killed_worker(monkeypatch):
    mine = os.getpid()

    def task(n):
        if n == 13 and os.getpid() != mine:
            os.kill(os.getpid(), 9)
        time.sleep(.01 * (n % 3))
        return n, os.getpid()
    found = list(together.each(task, range(30)))
    assert [n for n, _ in found] == list(range(30)) and mine in {p for _, p in found}
    fine = list(together.each(lambda n: (n, os.getpid()), range(30)))
    assert [n for n, _ in fine] == list(range(30))
    monkeypatch.setenv("TQ_ONE_PROCESS", "1")
    assert {p for _, p in together.each(task, range(30))} == {mine}


def test_files_done_in_several_processes_are_the_same_as_one_after_the_other(tmp_path, monkeypatch, capsys):
    text = "NEW = False\n\n\ndef f{0}(a):\n    x(a)\n    if a:\n        return {0}\n    else:\n        return None\n"
    monkeypatch.setattr(cli, "Checker", lambda *a: Trusting())
    monkeypatch.setattr(Trusting, "prepare", lambda self, pieces: None, raising=False)
    monkeypatch.setattr(Trusting, "check_flow", lambda self, *a: {"function": a[2], "verdict": "proved", "why": ""})
    (tmp_path / "tla2tools.jar").write_text("")
    seen = []
    for one in ("", "1"):
        monkeypatch.setenv("TQ_ONE_PROCESS", one)
        top = tmp_path / "w"
        for n in range(12):
            (top / f"d{n % 3}").mkdir(parents=True, exist_ok=True)
            (top / f"d{n % 3}" / f"m{n}.py").write_text(text.format(n) if n != 7 else "def f(:")
        code = cli.main([str(top), "--write", "--tla", str(tmp_path / "tla2tools.jar"), "--json", str(tmp_path / "out.json")])
        out = capsys.readouterr()
        seen.append((code, out.out, out.err, (tmp_path / "out.json").read_text(), [p.read_text() for p in sorted(top.rglob("*.py"))]))
    assert seen[0] == seen[1] and "else:" not in "".join(seen[0][4])


def test_two_folders_are_judged_alike_in_several_processes_and_in_one(tmp_path, monkeypatch, capsys):
    for n in range(14):
        for side, end in (("old", "    else:\n        return None\n"), ("new", "    return None\n")):
            (tmp_path / side).mkdir(exist_ok=True)
            (tmp_path / side / f"m{n:02}.py").write_text(f"def f{n}(a):\n    x(a)\n    if a:\n        return {n}\n{end}" if n != 5 or side == "old" else "def f(:")
    (tmp_path / "new" / "more.py").write_text("")
    monkeypatch.setattr(Trusting, "prepare", lambda self, pieces: None, raising=False)
    monkeypatch.setattr(Trusting, "check_flow", lambda self, *a: {"function": a[2], "verdict": "proved", "why": "", "assumes": []})
    seen = []
    for one in ("", "1"):
        monkeypatch.setenv("TQ_ONE_PROCESS", one)
        said = []
        seen.append((cli.folders_against(str(tmp_path / "old"), str(tmp_path / "new"), None, Trusting("not covered"), said.append), said, capsys.readouterr()))
    assert seen[0] == seen[1] and seen[0][0][1] == 1
    assert [r["function"] for r in seen[0][0][0]] == ["(the file)", "(the file)", *(f"f{n}" for n in range(14) if n != 5)]


def test_the_files_that_read_type_hints_are_named_if_a_proof_depends_on_them(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Checker", lambda *a: Trusting("not covered"))
    monkeypatch.setattr(Trusting, "prepare", lambda self, pieces: None, raising=False)
    monkeypatch.setattr(Trusting, "check_flow", lambda self, *a: {"function": a[2], "verdict": "proved", "why": "", "assumes": []})
    (tmp_path / "tla2tools.jar").write_text("")
    for name, text in {"lib/m.py": "def f(a: Optional[int]):\n    return g(a)\n", "new/m.py": "def f(a: int | None):\n    return g(a)\n", "test/t.py": "x = m.f.__annotations__\n", "test/u.py": "x = 1\n"}.items():
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text(text)
    subprocess.run(["git", "init", "-q", tmp_path], check=True)

    def said(old, new):
        cli.main([str(tmp_path / old), "--against", str(tmp_path / new), "--tla", str(tmp_path / "tla2tools.jar")])
        return [line for line in capsys.readouterr().out.splitlines() if "reads such" in line]
    for old, new in (("lib", "new"), ("lib/m.py", "new/m.py")):
        [line] = said(old, new)
        assert line == f"1 proved if nothing reads the type hints that changed, but some of the project reads such: {os.path.join('test', 't.py')}"
    (tmp_path / "test" / "t.py").write_text("")
    assert said("lib", "new") == []


@pytest.mark.parametrize("files, named, top", [
    (["a/b/x.py", ".git/HEAD"], [], "."), (["a/b/x.py", ".git"], [], "."), (["a/b/x.py", "a/.hg/x", "pyproject.toml"], [], "a"), (["a/b/x.py", "setup.py"], [], "."),
    (["a/b/x.py", "a/b/__init__.py"], [], "a"), (["a/b/x.py", "a/b/__init__.py", "a/__init__.py"], [], "."), (["a/b/x.py"], ["."], "."), (["a/b/x.py"], ["a"], "a"),
    (["a/b/x.py"], [], "a/b"), (["a/b/x.py", "a/setup.cfg", "requirements.txt"], ["a/b"], "."),
])
def test_where_a_project_starts(tmp_path, monkeypatch, files, named, top):
    for name in files:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text("")
    monkeypatch.setattr(cli, "NAMED", [str(tmp_path / n) for n in named])
    assert cli.project(str(tmp_path / "a" / "b")) == os.path.realpath(tmp_path / top)


def test_a_file_of_settings_at_home_makes_no_project_of_all_there(tmp_path, monkeypatch):
    (tmp_path / "a").mkdir()
    (tmp_path / "setup.cfg").write_text("")
    monkeypatch.setattr(cli, "NAMED", [])
    assert cli.project(str(tmp_path / "a")) == os.path.realpath(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path))
    assert cli.project(str(tmp_path / "a")) == os.path.realpath(tmp_path / "a")


def test_what_cannot_be_looked_through_may_mention_a_flag(tmp_path, monkeypatch):
    (tmp_path / ".git").mkdir()
    for name in "abcd":
        (tmp_path / f"{name}.py").write_text("OLD = 1\n")
    path = str(tmp_path / "a.py")
    assert cli.mentioned_elsewhere(path, ["NEW", "OLD"]) == {"OLD"}
    cli.KNOWN.clear()
    with monkeypatch.context() as patch:
        patch.setattr(cli, "MOST_FILES", 2)
        assert cli.mentioned_elsewhere(path, ["NEW"]) == {"NEW"}
    (tmp_path / "x").mkdir()
    cli.KNOWN.clear()
    real = os.scandir
    monkeypatch.setattr(os, "scandir", lambda p: (_ for _ in ()).throw(PermissionError()) if str(p).endswith("x") else real(p))
    assert cli.mentioned_elsewhere(path, ["NEW"]) == {"NEW"}


def test_output_may_be_closed(tmp_path, monkeypatch):
    (tmp_path / "m.py").write_text("x = 1\n")
    monkeypatch.setattr(cli, "Checker", lambda *a: Trusting("not covered"))
    monkeypatch.setattr(Trusting, "prepare", lambda self, pieces: None, raising=False)
    (tmp_path / "tla2tools.jar").write_text("")
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    assert cli.main([str(tmp_path / "m.py"), "--write", "--tla", str(tmp_path / "tla2tools.jar")]) == 0


def test_a_worker_killed_halfway_through_its_result_is_noticed(monkeypatch):
    mine, real = os.getpid(), multiprocessing.connection.Connection._send_bytes

    def half(self, buf):
        if os.getpid() != mine and len(buf) > 90_000:
            os.write(self.fileno(), struct.pack("!i", len(buf)) + bytes(buf[:1000]))
            os.kill(os.getpid(), 9)
        real(self, buf)
    monkeypatch.setattr(multiprocessing.connection.Connection, "_send_bytes", half)
    assert [len(x) for x in together.each(lambda n: b"x" * (100_000 if n in (3, 4, 20) else n), range(30))] == [100_000 if n in (3, 4, 20) else n for n in range(30)]


def test_what_fails_or_cannot_be_sent_is_done_again_here():
    found = list(together.each(lambda n: (lambda: n) if n % 2 else n, range(20)))
    assert [f() if callable(f) else f for f in found] == list(range(20))
    got = []
    with pytest.raises(ZeroDivisionError):
        for x in together.each(lambda n: 1 // (n - 12), range(20)):
            got.append(x)
    assert len(got) == 12 and not multiprocessing.active_children()


def test_a_file_that_is_not_read_or_not_written_is_in_the_report_and_the_last_line(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cli, "Checker", lambda *a: Trusting("not covered"))
    monkeypatch.setattr(Trusting, "prepare", lambda self, pieces: None, raising=False)
    monkeypatch.setattr(Trusting, "check_flow", lambda self, *a: {"function": a[2], "verdict": "proved", "why": "", "assumes": []})
    (tmp_path / "tla2tools.jar").write_text("")
    (tmp_path / "a.py").write_text("print 1\n")
    (tmp_path / "b.py").write_text("print 2\n")
    (tmp_path / "c.py").write_text("def f(a):\n    x(a)\n    if a:\n        return 1\n    else:\n        return 2\n")
    monkeypatch.setattr(cli, "replace", lambda path, raw: (_ for _ in ()).throw(OSError("no space")))
    assert cli.main([str(tmp_path), "--write", "--tla", str(tmp_path / "tla2tools.jar"), "--json", str(tmp_path / "j")]) == 2
    assert capsys.readouterr().out.rstrip().endswith("\n1 proved, 2 files not read, 1 file not written")
    assert [r["verdict"] for r in json.loads((tmp_path / "j").read_text())] == ["not read", "not read", "proved", "not written"]


def test_the_first_proof_says_that_it_takes_long(tmp_path, capsys):
    bazel = tmp_path / "bazel"
    bazel.write_text("#!/bin/sh\nexit $(cat code)\n")
    bazel.chmod(0o755)
    prover = rattle.Prover("/rattle", str(bazel), str(tmp_path / "ws"))
    (tmp_path / "ws" / "code").write_text("1")
    with pytest.raises(RuntimeError, match="not on a proof"):
        prover.prove({}, "a")
    (tmp_path / "ws" / "code").write_text("0")
    assert prover.prove({}, "a") == (True, "") and capsys.readouterr().err.count("25 minutes") == 2   # it was not built yet
    assert prover.prove({}, "a") == (True, "") and capsys.readouterr().err == ""


def test_the_line_of_a_flag_stays_as_a_framework_may_read_it_by_name(tmp_path, tools, capsys):
    """Django does so with its settings: without CSRF_COOKIE_HTTPONLY = True cookies are less safe."""
    text = "%s = True\n\n\ndef f(a: int):\n    if %s:\n        return a > 1\n    return a > 2\n"
    for name in ("CSRF_COOKIE_HTTPONLY", "_NEW"):
        path = tmp_path / name / "conf.py"
        path.parent.mkdir()
        path.write_text(text % (name, name))
        assert cli.main([str(path), "--write", *tools]) == 0
        now, said = path.read_text(), capsys.readouterr().out
        assert f"if {name}" not in now and (f"{name} = True\n" in now) == ("may read them: " + name in said) == (name != "_NEW")


def test_a_project_is_searched_once_for_the_same_names(tmp_path, monkeypatch):
    asked = []
    monkeypatch.setattr(cli, "search", lambda path, names, form: asked.append(sorted(names)) or {"A"})
    cli.KNOWN.clear()
    assert [cli.mentioned_elsewhere("m.py", n) for n in (["A", "B"], ["A"], ["B", "C"])] == [{"A"}, {"A"}, set()] and asked == [["A", "B"], ["C"]]
    cli.KNOWN.clear()


@pytest.mark.parametrize("comment, stays", [("# noqa: E712", True), ("# type: ignore", True), ("#pragma: no cover", True), ("# pylint: disable=R1705", True), ("# x  # nosec", True), ("# fmt: skip", True),
                                            ("# the type of it", False), ("# just words", False)])
def test_a_line_with_a_comment_for_a_tool_is_not_changed(tmp_path, comment, stays):
    """Above the statements # noqa does nothing, and # pylint: disable holds for all of the function."""
    text = f"def f(x: bool, y: int):\n    if x == True:  {comment}\n        return y\n    return 0\n"
    now, records, _ = clean(text, tmp_path)
    assert (now == text) == stays and records["f"]["verdict"] == ("not covered" if stays else "proved")
    elsewhere = text.replace(f"  {comment}", "").replace("return 0", f"return 0  {comment}")
    assert clean(elsewhere, tmp_path)[0] == elsewhere.replace("x == True", "x")


KEEPS = """def f(x: int, on: bool, s: str):
    # about seen
    seen = 0  # nobody reads it

    if (
        x == 0xFF   # all bits
        or x == 1_000_000
    ):
        return "it's"

    # the other case
    elif_ = s == "\\x1b"
    if on == True and s == "a" "b" and x == 0o755 and s != r"c\\d":
        return s

    else:
        # neither
        if x > 0b11:
            return "x"  ;
    return ("long "
            "text")
"""


def test_only_the_lines_that_change_are_written(tmp_path):
    text = KEEPS.replace("  ;", "")
    now, records, _ = clean(text, tmp_path)
    assert records["f"]["verdict"] == "proved"
    want = text.replace("    seen = 0  # nobody reads it\n\n", "    # nobody reads it\n\n").replace('    elif_ = s == "\\x1b"\n', "") \
        .replace('on == True and s == "a" "b" and x == 0o755 and s != r"c\\d"', """on and s == 'ab' and (x == 0o755) and (s != r"c\\d")""") \
        .replace('    else:\n        # neither\n        if x > 0b11:\n            return "x"\n', '    # neither\n    if x > 0b11:\n        return "x"\n')   # tidied in the same run
    assert now == want


def test_an_unusual_layout_is_written_anew(tmp_path):
    text = "def f(x: bool, y: int):\n  # why\n  if x == True: return 0x10\n  return y\n"
    four = text.replace("\n  ", "\n    ")
    assert clean(four, tmp_path)[0] == "def f(x: bool, y: int):\n    # why\n    if x:\n        return 16\n    return y\n"
    assert clean(four.replace("0x10", "0x10  # noqa"), tmp_path)[0].count("if x == True") == 1


def test_a_function_is_rewritten_and_tidied_in_one_run(tmp_path):
    text = "def f(x: bool, y: int):\n    if x == True:\n        return y\n    else:\n        return 0\n"
    now, records, _ = clean(text, tmp_path)
    assert now == "def f(x: bool, y: int):\n    if x:\n        return y\n    return 0\n" and list(records) == ["f"]
    assert records["f"]["verdict"] == "proved" and len(records["f"]["debt"]) == 2 and clean(now, tmp_path)[0] == now


GUESSED = [("if s == 'x' and role:\n        return True\n    return False", "return s == 'x' and role"), ("if role == True:\n        return 1\n    return 2", "if role:\n        return 1\n    return 2"),
           ("if role == False:\n        return 1\n    return 2", "if not role:\n        return 1\n    return 2"), ("if not role:\n        return False\n    return True", "return role"),
           ("y = role\n    if y and s == 'x':\n        return True\n    return False", "y = role\n    return y and s == 'x'")]
SURE = [("if s == 'x' and not role:\n        return True\n    return False", "return s == 'x' and not role"), ("if role:\n        return s == 'x' and True\n    return False", "if not role:\n        return False\n    return s == 'x' and True"),
        ("y = s == 'x'\n    if y and not role:\n        return True\n    return False", "y = s == 'x'\n    return y and not role"), ("seen = role\n    if role:\n        return 1\n    return 2", "if role:\n        return 1\n    return 2")]


@pytest.mark.parametrize("old, new, sure", [(*x, False) for x in GUESSED] + [(*x, True) for x in SURE])
def test_what_is_right_only_for_a_bool_needs_an_annotation(old, new, sure):
    """In Ansible, _system_state_change(state, role) gave True, and `return state == "absent" and role` would give an object."""
    for header, passes in (("def f(s: str, role):", sure), ("def f(s: str, role: bool):", True)):
        a, b = (Module(f"{header}\n    {body}\n") for body in (old, new))
        guessed = [] if "bool" in header else ["role"]
        assert (rules.rests_on_a_guess(a.functions["f"], b.functions["f"], guessed, (a, b)) is None) == passes


def test_a_tested_parameter_is_not_given_back(tmp_path):
    text = "def f(state, role):\n    if state == 'present' and not role:\n        return True\n    if state == 'absent' and role:\n        return True\n    return False\n"
    now, records, _ = clean(text, tmp_path)
    assert now == text
    now, records, _ = clean(text.replace("role):", "role: bool):"), tmp_path)
    assert now.endswith("    return state == 'absent' and role\n") and records["f"]["verdict"] == "proved"
    for test, kept in (("role == False", True), ("not role == True", True), ("(state == 'x') == True", False)):
        text = f"def f(state, role):\n    if {test}:\n        return 1\n    return 2\n"
        assert (clean(text, tmp_path)[0] == text) == kept


def test_an_order_is_turned_round_only_for_ints(tmp_path):
    """not nan < 0 is True, and nan >= 0 isn't."""
    text = "def f({}):\n    if x < {}:\n        return False\n    return True\n"
    for header, limit, answer in (("x", "0", "not x < 0"), ("x: int", "0", "x >= 0"), ("x: int, y", "y", "not x < y"), ("x: int, y: list[int]", "len(y)", "x >= len(y)")):
        assert clean(text.format(header, limit), tmp_path)[0].endswith(f"    return {answer}\n")
    loop = "def f(xs{}):\n    n = 0\n    for x in xs:\n        if x < 3:\n            continue\n        n += 1\n    return n\n"
    assert "x >= 3" in clean(loop.format(": list[int]"), tmp_path)[0] and "not x < 3" in clean(loop.format(""), tmp_path)[0]


@pytest.mark.parametrize("body, sure", [("y = x + 1", True), ("y = 0\n    y += x", True), ("y = x / 2", False), ("y = z", False), ("y = 1\n    y = z", False), ("for y in range(z):\n        pass", True), ("for y in z:\n        pass", False),
                                        ("y = 1\n    y /= 2", False), ("for y in zs:\n        pass", True), ("y = len(z)", True), ("y, w = z", False), ("y = K", True), ("y = zs[0] - K", True), ("y = 1\n    with z as y:\n        pass", False)])
def test_what_is_surely_an_int(body, sure):
    module = Module(f"K = 3\ndef f(x: int, z, zs: list[int]):\n    {body}\n    return y\n")
    node = module.functions["f"]
    assert ("y" in rules.sure_ints(node, node.body, module)) == sure


def test_the_output_of_the_demo_is_up_to_date(tmp_path):
    with open(os.path.join(ROOT, "docs", "debt", "output.txt"), encoding="utf-8") as handle:
        diff = handle.read().split("\n--- ")[1]
    now, _, _ = clean(LEGACY, tmp_path)
    added = {line[1:] for line in diff.splitlines()[2:] if line.startswith("+")}
    assert added and added <= set(now.splitlines())


@pytest.mark.parametrize("header, old, new, said", [
    ("x", "return not x < 0", "return x >= 0", "NaN"), ("x", "return x < 0", "return 0 > x", None), ("x: int", "return not x < 0", "return x >= 0", None),
    ("x, y", "return not (x < y)", "return y <= x", "NaN"), ("x, y", "return x <= y or 1 < 0 or x < 3", "return x <= y or x < 3", None),
    ("x, y", "if 0:\n        return x < y\n    return x <= y", "return x <= y", None), ("x, y", "return y <= 3 or not x < y", "return y <= 3 or x >= y", "NaN"), ("xs", "return not len(xs) > 0", "return len(xs) <= 0", None),
    ("xs", "for i in range(len(xs)):\n        if xs[i] == 1:\n            return 1\n    return 2", "for x in xs:\n        if x == 1:\n            return 1\n    return 2", "pandas"),
    ("xs: list[int]", "for i in range(len(xs)):\n        if xs[i] == 1:\n            return 1\n    return 2", "for x in xs:\n        if x == 1:\n            return 1\n    return 2", None),
])
def test_the_report_names_what_a_guess_leaves_out(header, old, new, said):
    a, b = (Module(f"def f({header}):\n    {body}\n") for body in (old, new))
    found = rules.dangers(a.functions["f"], b.functions["f"], ["xs"] if header == "xs" else [], (a, b))
    assert len(found) == (said is not None) and all(said in line for line in found)


@pytest.mark.parametrize("letter", ["f", pytest.param("t", marks=pytest.mark.skipif(sys.version_info < (3, 14), reason="t-strings are new in Python 3.14"))])
def test_the_text_in_a_format_string_stays(tmp_path, letter):
    """f"{x=}" and t"{x}" give the text of x, so `not a in b` isn't `a not in b` there; the rest is tidied."""
    text = f'def f(a, b, log):\n    log.go()\n    if not a in b:\n        return {letter}"{{not a in b=}}"\n    else:\n        return 1\n'
    now, _, _ = clean(text, tmp_path)
    assert now == text.replace("if not a in b", "if a not in b").replace("    else:\n        return 1", "    return 1")


@pytest.mark.parametrize("text, python_2", [('print "a"', True), ('exec "a"', True), ("x = 0777", True), ("def f((a, b)): pass", True), ("def f(: pass", False), ("raise E, 'x'", False)])
def test_a_file_for_python_2_is_called_that(text, python_2, capsys):
    with pytest.raises(SyntaxError) as error:
        ast.parse(text)
    for why in (error.value, str(error.value)):
        assert ("looks like Python 2" in cli.unread("a.py", why)["why"]) == python_2
    assert "a.py: not read: " in capsys.readouterr().err


@pytest.mark.parametrize("header, body, wants, fits", [
    ("a: int, b: int", "if a == 429 or a == 503:\n        return 1\n    if a >= 500 and a != 501:\n        return 2\n    return b", {428, 429, 430, 499, 500, 501, 502, 503, 504, -1}, 4),
    ("xs: list[int]", "for x in xs:\n        if x in (100, 200, 300, 400, 500, 600, 700):\n            return 1\n    return 0", {100, 200, 300, 400, 500, 600, 700}, 1),
    ("a: int, b: int, c: int, d: int", "if a == 10 and b == 20 and c == 30:\n        return d\n    return 0", {0, 10, 20, 30}, 4),
])
def test_tlc_tries_every_number_in_the_code(header, body, wants, fits):
    """It left out 501, so a rewrite that is wrong for 501 was not told apart."""
    f = model.read(Module(f"def f({header}):\n    {body}\n"), "f")
    ints, longest = tla.domain(f, f)
    assert wants <= set(ints) and longest >= fits
    size = 1
    for _, t in f.params:
        size *= len(ints) if t == "int" else sum(len(ints) ** n for n in range(longest + 1))
    assert size <= 15000


def test_a_conditional_expression_is_read_as_an_if():
    a, b = (model.read(Module(f"def f(a: int, c: bool, d: bool):\n    {body}\n"), "f").body for body in (
        "x = 1 if c else a\n    return x if d else 2 if c else 3",
        "if c:\n        x = 1\n    else:\n        x = a\n    if d:\n        return x\n    else:\n        if c:\n            return 2\n        else:\n            return 3"))
    assert a == b
    with pytest.raises(model.Unsupported):
        model.read(Module("def f(a: int, c: bool):\n    return (1 if c else a) + 1\n"), "f")


@pytest.mark.parametrize("old, new", [
    ("if x:\n        return True\n    return False", "return x"), ("if x:\n        return False\n    else:\n        return True", "return not x"),
    ("if y:\n        return y\n    if x:\n        return True\n    return False", "if y:\n        return y\n    return x"), ("if x:\n        return True\n    return y", None),
    ("if x:\n        return True\n    return True", None),
])
def test_a_test_that_gives_true_or_false_is_given_itself(old, new):
    a, b = (rattle.straight(read(Module(f"def f(x: bool, y: bool):\n    {body}\n"), "f").body) for body in (old, new or old))
    assert a == b
    if new is None:
        assert a == read(Module(f"def f(x: bool, y: bool):\n    {old}\n"), "f").body


def test_a_variable_that_is_first_set_in_an_if_is_declared_above_it():
    f = read(Module("def f(a: int, b: bool):\n    if b:\n        n = 1\n        m = 2\n        a2 = m\n    else:\n        n = a\n    return n\n"), "f")
    body = rattle.declared(f.body, f.types)
    assert body[0] == ("set", "n", ("num", 0)) and body[1:] == f.body   # m and a2 are used in the if alone
    assert rattle.declared(body, f.types) == body


def test_a_length_in_a_variable_for_other_ints_is_refused_before_rustc_sees_it():
    """n = -1, and later n = len(out): rustc refused that, and the tool took it for a mistake of its own."""
    text = "def f():\n    n = {}\n    v = ''\n    out = []\n    v = 'a'\n    n = len(out)\n    return ''\n"
    rattle.Shape(read(Module(text.format(0)), "f"))
    with pytest.raises(Unsupported, match="doesn't mix lengths"):
        rattle.Shape(read(Module(text.format(-1)), "f"))


@pytest.mark.parametrize("short, long", [
    ("return b and any(x > 2 for x in xs)", "if not b:\n        return b\n    for x in xs:\n        if x > 2:\n            return True\n    return False"),
    ("return b or c or not all(x > 2 for x in xs)", "if b or c:\n        return b or c\n    for x in xs:\n        if not x > 2:\n            return True\n    return False"),
    ("return next((x for x in xs if x > k), -1)", "for x in xs:\n        if x > k:\n            return x\n    return -1"),
    ("return next((x for x in xs if x > k), None)", "for x in xs:\n        if x > k:\n            return x\n    return None"),
])
def test_one_line_is_read_as_the_loop_that_it_stands_for(short, long):
    a, b = (read(Module(f"def f(xs: list[int], k: int, b: bool, c: bool):\n    {body}\n"), "f").body for body in (short, long))
    assert repr(a).replace("item1", "x") == repr(b)


@pytest.mark.parametrize("body", ["return xs and all(x > 2 for x in xs)", "return k and any(x > 2 for x in xs)", "return next((x for x in xs if x > k), xs)", "return next((x for x in xs if x > k))",
                                  "return next((x for x in xs if x > k), xs[0])", "next = 1\n    return next((x for x in xs), next)", "return any(x > 2 for x in xs) and all(x > 1 for x in xs)",
                                  "return b and -all(x > 2 for x in xs)", "for y in xs:\n        z = y\n    return next((x for x in xs if x > k), z)"])
def test_a_line_that_only_looks_like_it_is_refused(body):
    with pytest.raises(Unsupported):
        read(Module(f"def f(xs: list[int], k: int, b: bool):\n    {body}\n"), "f")


def test_a_named_text_is_read_as_the_text():
    module = Module('ADMIN = "admin"\nROLE = "x"\nROLE = "y"\ndef f(r: str):\n    return r == ADMIN\ndef g(r: str):\n    return r == "admin"\ndef h(r: str):\n    return r == ROLE\n')
    assert read(module, "f").body == read(module, "g").body
    own = Module('ADMIN = "admin"\ndef f(r: str, ADMIN: str):\n    return r == ADMIN\n')
    assert read(own, "f").body != read(module, "f").body
    with pytest.raises(Unsupported, match="the name ROLE"):
        read(module, "h")


def tried_on(old, new, head="def f(xs: list[int], s: str, k: int):", top=""):
    return tried.tried(*(Module(f"{top}{head}\n    {body}\n") for body in (old, new)), "f")


@pytest.mark.parametrize("old, new, why", [
    ("return sum(xs)", "return sum(xs[1:])", "f([1], '', 0): before 1, after 0"),
    ("return max([0, *xs])", "return max(xs)", "f([], '', 0): before 0, after ValueError"),
    ("return s.startswith('ab')", "return s.startswith('a')", "f([], 'a', 0): before False, after True"),
    ("return k % 400 == 0", "return k % 400 == 0 and k != 400", "f([], '', 400): before True, after False"),
    ("return len(xs)", "xs.append(1)\n    return len(xs) - 1", "f([], '', 0): before 0, with its arguments left as [[], '', 0], after 0, with its arguments left as [[1], '', 0]"),
    ("return sum(xs)", "return sum(xs) if len(xs) <= 50 else 0.5", None),
    ("return any(x == 2 for x in xs)", "return any(x == 2 for x in xs) or len(xs) > 6", None),
    ("return k == 1", "return int(k == 1)", "f([], '', 0): before False, after 0"),
])
def test_what_no_proof_covers_is_tried(old, new, why):
    found = tried_on(old, new)["why"]
    assert found == why if why else ": before " in found
    assert tried_on(old, old)["same"] > 100


@pytest.mark.parametrize("body", [
    "return open(s)", "return [open for open in xs] and open(s)", "return print(s)", "return s.__class__", "return s.format(k)", "import os\n    return os", "return eval(s)", "return getattr(s, 'x')",
    "return __builtins__", "[__builtins__ for __builtins__ in [1]]\n    return __builtins__", "return '{0.__class__}'.format(k)", "return f'{k.__class__}'", "return f'{k:{open(s)}}'", "return sorted(xs, key=open)",
    "try:\n        return 1 // 0\n    except Exception as e:\n        return e.__traceback__", "[__import__ for __import__ in xs]\n    return __import__(s)", "return 'a'.encode('idna')", "return (lambda: 1)()", "global g\n    g = 1", "return other(s)", "return CHANGED['a']", "return s is 'a'", "with s:\n        return 1", "return k.real", "while True:\n        pass",
    "return [k] * 10 ** 12",
])
def test_code_that_could_do_harm_or_never_ends_is_not_tried(body):
    assert tried_on(body, "return 1", top="CHANGED = {'a': 1}\nCHANGED['a'] = 2\n\n") is None
    assert tried_on("return 1", body, top="CHANGED = {'a': 1}\nCHANGED.update(a=2)\n\n") is None or "10 ** 12" in body


@pytest.mark.parametrize("head", ["@cache\ndef f(xs: list[int], s: str, k: int):", "def f(xs: list[int], s: str, k: int, *a):"])
def test_a_function_that_more_happens_to_is_not_tried(head):
    assert tried_on("return sum(xs)", "return 0", head) is None


@pytest.mark.parametrize("head, old, new, why", [
    ("def f(xs):", "return sum(xs)", "return sum(xs[1:])", None),
    ("def f(data):", "return data['state'] == 'on' and data['id'] == 1", "return data['state'] == 'on'", None),
    ("def f(h):", "c = h.get('content-type')\n    return 'latin' if c and 'text' in c else None",
     "c = h.get('content-type')\n    return 'latin' if c and 'text' in c else 'utf-8' if c and 'application/json' in c else None", "f({'content-type': 'application/json'}): before None, after 'utf-8'"),
    ("def f(items, name):", "return [i['id'] for i in items if i['name'] == name]", "return [i['id'] for i in items if i['name'] != name]", None),
    ("def f(name):", "return name.startswith('INV-')", "return name.startswith('INV')", "f('INV'): before False, after True"),
    ("def f(d, k):", "return d.get(k, 0)", "return d.get(k, 0) or None", None),
    ("def f(s: str | None):", "return s is None or s == 'x'", "return s == 'x'", "f(None): before True, after False"),
    ("def f(s: Optional[str]):", "return s is None or s == 'x'", "return s == 'x'", "f(None): before True, after False"),
])
def test_a_function_without_hints_is_tried_with_guessed_types(head, old, new, why):
    found = tried_on(old, new, head)
    assert found["why"] == why if why else ": before " in found["why"]
    assert found["guessed"] == (head[-2:] == "):" and ":" not in head[:-1])
    assert tried_on(old, old, head)["same"]


def test_a_difference_on_a_guessed_type_is_no_verdict(tmp_path):
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_text("def f(x):\n    return x.upper()\n")
    b.write_text("def f(x):\n    return x.title()\n")
    record, = cli.against(str(a), str(b), ["f"], cli.Checker("", None), lambda r: None)
    assert record["verdict"] == "not proved"
    assert " inputs, such as f(" in record["why"] and record["why"].endswith("see whether it is ever called so")


@pytest.mark.parametrize("one, two, guessed", [("x", "x: int", False), ("x: int", "x", False), ("x", "x", True), ("x: Sequence[int]", "x: Sequence[int]", True), ("x: int", "x: Any", False), ("x: 'str'", "x: str", False)])
def test_a_hint_of_either_version_will_do(one, two, guessed):
    old, new = Module(f"def f({one}):\n    return x == 1\n"), Module(f"def f({two}):\n    return x != 1\n")
    assert tried.tried(old, new, "f")["guessed"] == guessed


def of_class(body, head="def f(self, k: int):", mark=""):
    return Module(f"class A:\n    {mark}{head}\n        {body}\n")


@pytest.mark.parametrize("old, new, why", [
    ("return self.size > k", "return self.size >= k", "A.f(0) with self.size = 0: before False, after True"),
    ("self.n = k", "self.n = k + 1", None),
    ("if self.done:\n            return 0\n        self.done = True\n        return k", "if self.done:\n            return 0\n        return k", None),
    ("return [x for x in self.items if x]", "return [x for x in self.items]", None),
])
def test_a_method_of_plain_attributes_is_tried_too(old, new, why):
    found = tried.tried(of_class(old), of_class(new), "A.f")
    assert found["guessed"] and (found["why"] == why if why else ": before " in found["why"])
    assert tried.tried(of_class(old), of_class(old), "A.f")["same"]


def test_a_property_and_a_static_method_are_tried():
    assert "input" in tried.tried(*(of_class(f"return self.a {op} 1", "def f(self):", "@property\n    ") for op in ("<", "<=")), "A.f")
    assert tried.tried(*(of_class(f"return k {op} 1", "def f(k: int):", "@staticmethod\n    ") for op in ("<", "<=")), "A.f")["guessed"] is False


@pytest.mark.parametrize("body, head, mark", [
    ("return self", "def f(self):", ""), ("return self.other(1)", "def f(self):", ""), ("return g(self)", "def f(self):", ""), ("return self.a.b", "def f(self):", ""), ("self = 1\n        return self", "def f(self):", ""),
    ("return self.new", "def f(self):", ""), ("return self.a", "def f(this):", ""), ("return self.a", "def f(self):", "@cached\n    "), ("return super().f()", "def f(self):", ""), ("return self.a", "def f(self, *b):", ""),
    ("return open(self.a)", "def f(self):", ""), ("return self.__class__.__name__", "def f(self):", ""), ("return [self for self in self.a]", "def f(self):", ""),
])
def test_a_method_that_needs_its_object_is_not_tried(body, head, mark):
    assert tried.tried(of_class("return self.a", head, mark), of_class(body, head, mark), "A.f") is None


def test_how_often_they_differ_is_counted():
    found = tried.tried(Module("def f(b: bool, c: bool):\n    return b\n"), Module("def f(b: bool, c: bool):\n    return b or c\n"), "f")
    assert (found["differ"], found["of"], found["why"]) == (1, 4, "f(False, True): before False, after True")


@pytest.mark.parametrize("body", ["self.add = self.items.append", "self.it = iter(self.items)", "return str(iter(self.items))", "return f'<{map(str, self.items)}>'", "return [iter(self.items)]"])
def test_an_object_that_is_another_each_time_is_no_difference(body):
    found = tried.tried(of_class(body, "def f(self):"), of_class(body, "def f(self):"), "A.f")
    assert found is None or "input" not in found


@pytest.mark.parametrize("head, old, new, why", [
    ("def f(line):", "return line.endswith(b'\\r\\n')", "return line.endswith(b'\\n')", "f(b'\\n'): before False, after True"),
    ("def f(line: bytes):", "return line[:1] == b'#'", "return line[:1] != b'#'", "f(b''): before False, after True"),
    ("def f(tokens, i):", "return tokens[i][2][0]", "return tokens[i][2][1]", None),
    ("def f(s: str):", "return s.encode('ascii')", "return s.encode('ascii') + b'x'", "f(''): before b'', after b'x'"),
])
def test_bytes_and_nested_lists_are_tried(head, old, new, why):
    found = tried_on(old, new, head)
    assert found["why"] == why if why else ": before " in found["why"]


@pytest.mark.parametrize("act", ["open({mark!r}, 'w').write('x')", "__import__('os').system('touch ' + {mark!r})", "__import__('os').mkdir({mark!r})", "__import__('subprocess').run(['touch', {mark!r}])",
                                 "__import__('socket').socket()", "__import__('pathlib').Path({mark!r}).touch()"])
def test_the_second_wall_stands_on_its_own(tmp_path, act):
    """What would happen if runnable() let through a way to all of Python."""
    mark = tmp_path / "mark"
    way = "[c for c in ().__class__.__base__.__subclasses__() if c.__name__ == '_wrap_close'][0].__init__.__globals__['__builtins__']"
    code = f"def f():\n    b = {way}\n    b = b if type(b) is dict else b.__dict__\n    __import__, open = b['__import__'], b['open']\n    return {act.format(mark=str(mark))} and 1\n"
    given = json.dumps({"code": [code, code], "name": "f", "inputs": ["[]"], "builtins": sorted(tried.FUNCTIONS | {"type"})})
    walls = tried.RUNNER, tried.RUNNER.replace("sys.addaudithook(wall)", "")
    assert walls[0] != walls[1]
    with_wall, without = (subprocess.run([sys.executable, "-I", "-c", w], input=given, capture_output=True, text=True, timeout=60) for w in walls if not mark.exists() or pytest.fail("the mark is there"))
    assert with_wall.returncode == 1 and with_wall.stdout == ""
    assert mark.exists() or "socket" in act   # so the way does lead out, and only the wall stopped it
    assert without.returncode == 0


class Agrees:
    """A Rattle that proves everything, for what is said beside a proof."""
    def prove(self, files, crate):
        return True, ""


def judged(old, new, monkeypatch):
    monkeypatch.setattr(cli.tla, "check", lambda *a: {"holds": True, "results": [], "ints": [0], "longest": 1, "module": "", "config": ""})
    monkeypatch.setattr(cli, "run_python", lambda *a: None)
    monkeypatch.setattr(cli.rattle, "run_rust", lambda *a: None)
    return cli.Checker("", Agrees()).check(Module(old), Module(new), "f")


def test_a_proof_on_a_guessed_type_shows_a_call_that_breaks_it(monkeypatch):
    old, new = "def f(n):\n    return n != 0\n", "def f(n):\n    return n > 0 or n < 0\n"
    got = judged(old, new, monkeypatch)
    assert got["verdict"] == "proved" and got["assumes"][0] == "no call is like this one, where they do differ: f(''): before True, after TypeError"
    got = judged(old.replace("(n)", "(n: int)"), new.replace("(n)", "(n: int)"), monkeypatch)
    assert got["verdict"] == "proved" and not any("no call is like" in x for x in got["assumes"])
    got = judged(old, "def f(n):\n    return not n == 0\n", monkeypatch)
    assert not any("no call is like" in x for x in got["assumes"])
