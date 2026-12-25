"""`tq debt` without its provers: what it reads, how it rewrites, and what it hands to TLC and Rattle.  The runs with the
real TLC and Rattle are in docs/debt/check.log, from docs/debt/check.py."""
import itertools
import os

import pytest

from tq.debt import cli, rattle, rules, tla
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
    assert "AUDIT_MODE" not in now and "USE_NEW_LIMITS" not in now and "MIN_CENTS = 100" in now
    assert "# 7 cents is what the old test harness sent" in now and "    return has_sku(codes, code)" in now
    again, records, _ = clean(now, tmp_path)
    assert again == now and {r["verdict"] for r in records.values()} == {"clean", "not covered"}


def test_only_what_is_proved_changes(tmp_path):
    for verdict in ("different", "not proved", "not covered"):
        assert clean(LEGACY, tmp_path, verdict)[0] == LEGACY


def test_a_flag_that_other_code_mentions_stays(tmp_path):
    (tmp_path / "settings.py").write_text("import old\nold.AUDIT_MODE = True\n")
    now, records, _ = clean(LEGACY, tmp_path)
    assert "AUDIT_MODE = False" in now and "if AUDIT_MODE:" in now and "USE_NEW_LIMITS" not in now


@pytest.mark.parametrize("text, why", [
    ("def f(a):\n    return a / 2\n", "BinOp"),
    ("def f(a):\n    return g(a)\n", "Call"),
    ("def f(a):\n    print(a)\n    return a\n", "Expr statement"),
    ("def f(xs):\n    xs.append(1)\n    return len(xs)\n", "the caller"),
    ("def f(xs):\n    for x in xs:\n        y = x\n    return y\n", "before it is set"),
    ("def f(a):\n    if a > 0:\n        b = 1\n    return b\n", "before it is set"),
    ("def f(xs):\n    for x in xs:\n        n = 1\n    return len(xs) if n else 0\n", "IfExp"),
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
