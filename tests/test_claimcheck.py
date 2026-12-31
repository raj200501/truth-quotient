"""Claim Check: slices, stubs, inference, the sandbox, and end-to-end counterexamples."""
import ast
import json
import os
import signal
import subprocess
import sys
import textwrap
import time

import pytest

if sys.version_info < (3, 12):
    pytest.skip("Claim Check needs Python 3.12 or later (it uses sys.monitoring)", allow_module_level=True)

from tq.claimcheck import engine, functions, infer, sandbox
from tq.claimcheck.slicer import DictTree, Slicer, slice_function
from tq.claimcheck.stubs import Stub, StubTouched

pytest.importorskip("hypothesis")

BUDGET = {"max_examples": 150, "seconds": 5}


def check(old, new, name, path="m.py", extra=None, **kwargs):
    old_files = {path: textwrap.dedent(old), **(extra or {})}
    new_files = {path: textwrap.dedent(new), **(extra or {})}
    results = engine.check_file(DictTree(old_files), DictTree(new_files), path, budget=BUDGET, **kwargs)
    by_name = {r.get("qualname"): r for r in results}
    return by_name[name]


# -- stubs -------------------------------------------------------------------------------

def test_stub_refuses_use_but_allows_import_storage_and_subclassing():
    np = Stub("numpy")
    array = np.linalg.norm
    with pytest.raises(StubTouched):
        array([1, 2])
    with pytest.raises(StubTouched):
        np.pi * 2
    assert not isinstance(3, np.ndarray)
    table = {np.float64: "f"}
    assert table[np.float64] == "f"

    class Model(np.BaseModel):
        def __init__(self):
            self.x = 1

    model = Model()
    assert model.x == 1 and isinstance(model, np.BaseModel)
    with pytest.raises(StubTouched):
        model.save()


# -- slices --------------------------------------------------------------------------------

def test_slice_keeps_only_what_the_function_needs_across_modules():
    files = {
        "pkg/__init__.py": "import requests\nSIDE = requests.get('x')\n",
        "pkg/util.py": "import re\nWORD = re.compile(r'\\w+')\nUNUSED = 5\ndef words(s):\n    return WORD.findall(s)\n",
        "pkg/core.py": textwrap.dedent("""\
            import numpy as np
            from .util import words
            try:
                import simplejson as json
            except ImportError:
                import json
            LIMIT = 10
            CACHE = {}
            CACHE['x'] = 1
            print('side effect')
            def api(text, k=LIMIT):
                return json.dumps(words(text)[:k])
            def unrelated():
                return np.zeros(3), CACHE
            """),
    }
    world = slice_function(DictTree(files), "pkg/core.py", "api")
    core = world["modules"]["pkg.core"]["source"]
    assert "def api" in core and "LIMIT = 10" in core and "import simplejson" in core
    assert "numpy" not in core and "print(" not in core and "CACHE" not in core and "unrelated" not in core
    assert world["modules"]["pkg.core"]["optional_imports"] == [4]
    assert "def words" in world["modules"]["pkg.util"]["source"] and "UNUSED" not in world["modules"]["pkg.util"]["source"]
    assert world["modules"]["pkg"]["source"].strip() == ""  # the package initializer is not run
    # Line numbers are kept: `def api` is still on line 11.
    assert core.splitlines()[10].startswith("def api")


def test_slice_keeps_in_place_changes_of_selected_objects():
    source = "TABLE = {}\nTABLE['a'] = 1\nOTHER = []\nOTHER.append(2)\ndef f(k):\n    return TABLE.get(k)\n"
    world = slice_function(DictTree({"m.py": source}), "m.py", "f")
    kept = world["modules"]["m"]["source"]
    assert "TABLE['a'] = 1" in kept and "OTHER" not in kept


# -- changed functions ---------------------------------------------------------------------

def test_changes_ignore_docstrings_and_formatting_and_find_renames():
    old = 'def f(x):\n    """Old doc."""\n    return x+1\n\ndef helper_old(a, b):\n    total = a + b\n    total = total * 2\n    return total\n'
    new = 'def f(x):\n    """New doc."""\n    return (x + 1)\n\ndef helper_new(a, b):\n    total = a + b\n    total = total * 2\n    return total\n'
    found = {c["qualname"]: c for c in functions.changes(old, new)}
    assert found["f"]["status"] == "cosmetic"
    assert found["helper_old"]["status"] == "renamed" and found["helper_old"]["new_qualname"] == "helper_new"


def test_changed_lines_skip_docstrings():
    old = 'def f(x):\n    """Old."""\n    return x + 1\n'
    new = 'def f(x):\n    """New."""\n    return x + 2\n'
    change = [c for c in functions.changes(old, new) if c["qualname"] == "f"][0]
    assert change["changed_old"] == [3] and change["changed_new"] == [3]


# -- input inference -----------------------------------------------------------------------

def spec_of(source, name):
    tree = ast.parse(textwrap.dedent(source))
    function = tree.body[0]
    context = infer.Context("m", tree)
    return {p["name"]: p for p in infer.function_params(function, context)}[name]


def test_hints_defaults_usage_and_names():
    assert spec_of("def f(x: Optional[list[int]]): pass", "x")["spec"] == {"t": "union", "of": [{"t": "none"}, {"t": "list", "of": {"t": "int"}}]}
    assert spec_of("def f(x: dict[str, float]): pass", "x")["spec"] == {"t": "dict", "k": {"t": "str"}, "v": {"t": "float"}}
    assert spec_of("def f(mode: Literal['a', 'b']): pass", "mode")["spec"] == {"t": "literal", "values": ["a", "b"]}
    assert spec_of("def f(x=3): pass", "x")["spec"] == {"t": "int"}
    assert spec_of("def f(s):\n    return s.strip().lower()", "s")["source"] == "usage"
    assert spec_of("def f(cfg):\n    return cfg['host'], cfg.get('port')", "cfg")["spec"]["keys"] == ["host", "port"]
    assert spec_of("def f(items):\n    t = 0\n    for x in items:\n        t += x\n    return t", "items")["spec"] == {"t": "list", "of": {"t": "int"}}
    assert spec_of("def f(count): pass", "count") == {"name": "count", "kind": "pos_or_kw", "spec": {"t": "int"}, "default": False, "source": "name"}


def test_call_sites_give_literal_inputs():
    sites = infer.call_sites(["slug('Hello World', sep='-')\nslug(name)\n"], "slug")
    assert sites == [{"args": ["'Hello World'"], "kwargs": {"sep": "'-'"}}]


# -- end to end ----------------------------------------------------------------------------

def test_counterexample_is_found_shrunk_and_reproduced():
    result = check(
        """
        def first_word(s):
            return s.split()[0] if s.strip() else ""
        """,
        """
        def first_word(s):
            return s.split(" ")[0] if s.strip() else ""
        """, "first_word")
    assert result["status"] == "counterexample"
    assert result["counterexample"]["old"]["kind"] == "return"
    assert result["repro"]["reproduced"] is True
    assert len(result["counterexample"]["call"]) < 30  # shrunk


def test_equivalent_refactor_reports_no_difference_with_coverage():
    result = check(
        """
        def split_tags(text, limit=5):
            tags = [t.strip() for t in text.split(",") if t.strip()]
            return tags[:limit]
        """,
        """
        def split_tags(text, limit=5):
            tags = [t.strip() for t in text.split(",")]
            return [t for t in tags if t][:limit]
        """, "split_tags")
    assert result["status"] == "no_difference"
    assert result["counts"]["old_returned"] > 100
    reached = list(result["coverage"].values())
    assert reached and all(c["reached"] == c["changed"] for c in reached)


def test_boundary_change_in_a_method_through_the_constructor():
    old = """
    class Cart:
        def __init__(self, prices: list[float]):
            self.prices = prices
        def count_expensive(self, threshold=10):
            n = 0
            for p in self.prices:
                if p > threshold:
                    n += 1
            return n
    """
    new = old.replace("            n = 0\n            for p in self.prices:\n                if p > threshold:\n                    n += 1\n            return n",
                      "            return len([p for p in self.prices if p >= threshold])")
    result = check(old, new, "Cart.count_expensive")
    assert result["status"] == "counterexample"
    assert result["counterexample"]["call"].startswith("Cart(")


def test_helper_change_is_seen_through_the_caller_and_seeds_come_from_helpers():
    old = """
    def discount(qty: int) -> float:
        if qty >= 100:
            return 0.15
        return 0.0
    def total(price: float, qty: int) -> float:
        return price * qty * (1 - discount(qty))
    """
    new = old.replace("qty >= 100", "qty > 100")
    result = check(old, new, "discount")
    assert result["status"] == "counterexample" and "100" in result["counterexample"]["call"]


def test_unavailable_package_makes_the_function_unknown_not_guessed():
    result = check(
        """
        import stripe
        def charge(customer: str, amount: int):
            return stripe.Charge.create(customer=customer, amount=amount)
        """,
        """
        import stripe
        def charge(customer: str, amount: int):
            params = {"customer": customer, "amount": amount}
            return stripe.Charge.create(**params)
        """, "charge")
    assert result["status"] == "unknown" and "unavailable" in result["reason"]


def test_signature_change_is_unknown():
    result = check("def f(a, b):\n    return a + b\n", "def f(a, b, c):\n    return a + b + c\n", "f")
    assert result["status"] == "unknown" and "signature" in result["reason"]


def test_every_result_keeps_the_time_of_its_job_and_of_loading_its_modules():
    # Bookkeeping only: the sandboxed process's time and the part of it spent loading both versions' modules.
    found = check("import json\n\ndef f(x: int):\n    return json.dumps(x)\n",
                  "import json\n\ndef f(x: int):\n    return json.dumps(x + 1)\n", "f")
    assert found["status"] == "counterexample", found
    assert 0 < found["load_seconds"] <= found["job_seconds"] <= found["seconds"], found
    same = check("def f(x: int):\n    return x + 1\n", "def f(x: int):\n    return 1 + x\n", "f")
    assert same["status"] == "no_difference" and 0 < same["load_seconds"] <= same["job_seconds"] <= same["seconds"], same
    # No job ran (refused before the sandbox): both are null.
    refused = check("def f(a, b):\n    return a + b\n", "def f(a, b, c):\n    return a + b + c\n", "f")
    assert refused["status"] == "unknown" and refused["job_seconds"] is None and refused["load_seconds"] is None, refused


def test_nondeterminism_is_not_reported_as_a_difference():
    result = check(
        """
        import random
        def pick(items: list[int]):
            return random.random()
        """,
        """
        import random
        def pick(items: list[int]):
            value = random.random()
            return value
        """, "pick")
    assert result["status"] != "counterexample"


def test_sandbox_blocks_writes_network_and_processes():
    old = """
    import os, socket, subprocess
    def act(kind: str):
        if kind == "write":
            open("/tmp/claimcheck-should-not-exist", "w").write("x")
        if kind == "net":
            socket.create_connection(("example.com", 80))
        if kind == "proc":
            subprocess.run(["true"])
        if kind == "system":
            os.system("true")
        return kind
    """
    new = old.replace("return kind", "return kind + ''")
    result = check(old, new, "act")
    assert result["status"] != "counterexample"
    assert not os.path.exists("/tmp/claimcheck-should-not-exist")
    assert result["excluded"].get("sandbox", 0) >= 1


def test_repro_script_runs_standalone(tmp_path):
    result = check(
        "def clamp(x: int, lo: int, hi: int) -> int:\n    return max(lo, min(x, hi))\n",
        "def clamp(x: int, lo: int, hi: int) -> int:\n    return min(hi, max(x, lo))\n", "clamp")
    assert "Run:  python3 m__clamp.py" in result["repro"]["script"]   # the name the CLI saves it under
    script = tmp_path / "m__clamp.py"
    script.write_text(result["repro"]["script"])
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 1, run.stdout + run.stderr
    assert "the versions differ" in run.stdout
    line = [l for l in run.stdout.splitlines() if l.startswith("CLAIMCHECK-RESULT ")][0]
    assert json.loads(line.split(" ", 1)[1])["tier"] == "strong"


def test_weak_differences_on_rejected_inputs_are_not_counterexamples():
    result = check(
        "def mean(xs: list[float]) -> float:\n    return sum(xs) / len(xs)\n",
        "def mean(xs: list[float]) -> float:\n    if not xs:\n        return 0.0\n    return sum(xs) / len(xs)\n", "mean")
    assert result["status"] == "no_difference"
    assert result["counts"]["weak"] >= 1 and result["weak"][0]["class"] == "old raised, new returns"


# -- hardening: control runs, stand-ins, global state, coverage, tiers ---------------------------

def test_results_that_depend_on_object_identity_are_not_differences():
    # memo-style code stores id(x): every run differs, so the control run of the old
    # version does not repeat itself and the input is set aside
    old = """
        def remember(x, memo):
            memo[id(x)] = x
            return len(memo)
    """
    new = """
        def remember(x, memo):
            key = id(x)
            memo[key] = x
            return len(memo)
    """
    result = check(old, new, "remember")
    assert result["status"] != "counterexample", result


def test_except_clause_naming_a_missing_package_does_not_turn_errors_into_typeerrors():
    old = """
        import requests

        def parse(text: str) -> int:
            return int(text)
    """
    new = """
        import requests

        def parse(text: str) -> int:
            try:
                return int(text)
            except requests.RequestException:
                return -1
    """
    result = check(old, new, "parse")
    assert result["status"] == "no_difference", result


def test_typeerror_from_a_stand_in_is_unavailable_not_a_difference():
    old = """
        import re
        import fancyregex
        PATTERN = fancyregex.compile_pattern("a+")

        def count(text: str) -> int:
            return len(text)
    """
    new = """
        import re
        import fancyregex
        PATTERN = fancyregex.compile_pattern("a+")

        def count(text: str) -> int:
            if text:
                return len(re.findall(PATTERN, text)) * 0 + len(text)
            return 0
    """
    result = check(old, new, "count")
    assert result["status"] != "counterexample", result


def test_unchanged_function_reading_a_changed_constant_is_checked():
    old = """
        RATE = 0.07

        def tax(amount: int) -> float:
            return amount * RATE
    """
    new = """
        RATE = 0.08

        def tax(amount: int) -> float:
            return amount * RATE
    """
    result = check(old, new, "tax")
    assert result["change"] == "affected" and result["via"] == ["RATE"], result
    assert result["status"] == "counterexample", result


def test_each_version_has_its_own_decimal_context():
    old = """
        from decimal import Decimal, getcontext

        def third(x: int) -> str:
            return str(Decimal(x) / Decimal(3))
    """
    new = """
        from decimal import Decimal, getcontext
        getcontext().prec = 5

        def third(x: int) -> str:
            return str(Decimal(x) / Decimal(3))
    """
    result = check(old, new, "third")
    assert result["status"] == "counterexample", result


def test_module_level_rounding_setting_is_part_of_the_slice():
    old = """
        from decimal import Decimal, ROUND_HALF_UP
        from decimal import getcontext
        getcontext().rounding = ROUND_HALF_UP

        def cents(x: str) -> int:
            return int(Decimal(x).quantize(Decimal(1)))
    """
    new = """
        from decimal import Decimal, ROUND_HALF_UP
        from decimal import getcontext
        getcontext().rounding = ROUND_HALF_UP

        def cents(x: str) -> int:
            return int(Decimal(x).quantize(Decimal("1")))
    """
    result = check(old, new, "cents")
    assert result["status"] in ("no_difference", "unknown"), result
    world = slice_function(DictTree({"m.py": textwrap.dedent(old)}), "m.py", "cents")
    assert "getcontext().rounding = ROUND_HALF_UP" in world["modules"]["m"]["source"]


def test_no_difference_needs_a_changed_line_to_run():
    old = """
        def label(n: int) -> str:
            if isinstance(n, complex):
                return "complex"
            return str(n)
    """
    new = """
        def label(n: int) -> str:
            if isinstance(n, complex):
                return "imaginary"
            return str(n)
    """
    result = check(old, new, "label")
    assert result["status"] == "unknown" and "changed line" in result["reason"], result


def test_difference_only_on_nan_is_found_with_edge_inputs_and_graded_b():
    old = """
        def relu(x: float) -> float:
            return max(x, 0.0)
    """
    new = """
        def relu(x: float) -> float:
            return x if x > 0.0 else 0.0
    """
    result = check(old, new, "relu")
    assert result["status"] == "counterexample", result
    assert result["tier"] == "B" and any("edge-case input" in c for c in result["caveats"]), result


def test_clear_difference_with_hints_is_tier_a():
    old = """
        def first_word(text: str) -> str:
            return text.split()[0] if text.split() else ""
    """
    new = """
        def first_word(text: str) -> str:
            return text.split(" ")[0]
    """
    result = check(old, new, "first_word")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["provenance"] == "declared"


# -- what tier A means: the old version accepted the input (or its own check rejected it), and every argument is of a declared kind

def test_tier_a_stays_for_strong_differences_on_declared_arguments():
    """A value difference, a new exception where the old version returned, and a changed mutation, each on arguments
    whose type hints give their kinds: tier A, with no caveat and no argument whose kind was inferred."""
    value = check("""
        def scale(x: int, factor: int) -> int:
            return x * factor
    """, """
        def scale(x: int, factor: int) -> int:
            return x * factor if x >= 0 else -x * factor
    """, "scale")
    raises = check("""
        def head(items: list[int]) -> int:
            return items[0] if items else 0
    """, """
        def head(items: list[int]) -> int:
            return items[0]
    """, "head")
    mutation = check("""
        def push(items: list[int], x: int) -> None:
            items.append(x)
    """, """
        def push(items: list[int], x: int) -> None:
            items.insert(0, x)
    """, "push")
    for result in (value, raises, mutation):
        assert result["status"] == "counterexample" and result["tier"] == "A" and result["caveats"] == [], result
        assert result["counterexample"]["input_kinds"] == [] and result["counterexample"]["provenance"] == "declared", result
    assert raises["counterexample"]["class"] == "new raises" and raises["counterexample"]["old"]["kind"] == "return"
    assert mutation["counterexample"]["class"].startswith("mutation"), mutation


CHECKERS = """
    def require_digits(text):
        if not text.isdigit():
            raise ValueError("not a number: " + text)


    def require_digits_strictly(text):
        if not text.isdigit():
            raise TypeError("not a number: " + text)


    def fail(status):
        sys.exit(status)
"""


def test_both_versions_rejecting_an_input_is_tier_b_naming_what_differs():
    """An input both versions reject, where the old version's rejection is not a check of the changed function's own
    (a function it calls raises, or calls sys.exit), is not one whose answer callers depend on beyond its being an
    error: tier B, with a caveat naming what differs."""
    exception = check("    import sys\n" + CHECKERS + """

    def parse(text: str) -> int:
        require_digits(text)
        return int(text)
    """, "    import sys\n" + CHECKERS + """

    def parse(text: str) -> int:
        require_digits_strictly(text)
        return int(text)
    """, "parse")
    assert exception["status"] == "counterexample" and exception["tier"] == "B", exception
    assert exception["caveats"] == ["both versions reject this input; they differ only in how (exception ValueError -> "
                                    "TypeError, which except ValueError no longer catches)"], exception
    assert exception["counterexample"]["old_raised_here"] is False, exception["counterexample"]
    status = check("    import sys\n" + CHECKERS + """

    def main(argv: list[str]) -> int:
        if not argv:
            fail(2)
        return len(argv)
    """, "    import sys\n" + CHECKERS + """

    def main(argv: list[str]) -> int:
        if not argv:
            fail(1)
        return len(argv)
    """, "main")
    assert status["status"] == "counterexample" and status["tier"] == "B", status
    assert status["caveats"] == ["both versions reject this input; they differ only in how (exit status 2 -> 1)"], status


def test_a_check_of_the_changed_functions_own_that_rejects_another_way_stays_tier_a():
    """The old version's own raise statement, or its own call of sys.exit, rejects an input whose kind the code
    declares, and the new version rejects it in another way: another exception, another exit status.  Callers can
    depend on how a function's own check rejects (an except clause, a script's exit status): tier A."""
    exception = check("""
        def parse(text: str) -> int:
            if not text.isdigit():
                raise ValueError("not a number: " + text)
            return int(text)
    """, """
        def parse(text: str) -> int:
            if not text.isdigit():
                raise TypeError("not a number: " + text)
            return int(text)
    """, "parse")
    assert exception["status"] == "counterexample" and exception["tier"] == "A", exception
    assert exception["caveats"] == [] and exception["counterexample"]["old_raised_here"] is True, exception
    status = check("""
        import sys
        def main(argv: list[str]) -> int:
            if not argv:
                print("usage: tool FILE", file=sys.stderr)
                sys.exit(2)
            return len(argv)
    """, """
        import sys
        def main(argv: list[str]) -> int:
            if not argv:
                print("usage: tool FILE", file=sys.stderr)
                sys.exit(1)
            return len(argv)
    """, "main")
    assert status["status"] == "counterexample" and status["tier"] == "A", status
    assert status["caveats"] == [] and status["counterexample"]["old_raised_here"] is True, status
    undeclared = check("""
        def parse(text):
            if not text.isdigit():
                raise ValueError("not a number: " + text)
            return int(text)
    """, """
        def parse(text):
            if not text.isdigit():
                raise TypeError("not a number: " + text)
            return int(text)
    """, "parse")
    assert undeclared["status"] == "counterexample" and undeclared["tier"] == "B", undeclared
    assert undeclared["caveats"][0].startswith("both versions reject this input"), undeclared


def test_a_check_the_changed_function_drops_stays_tier_a():
    """The old version's own raise statement rejects an input whose kind its hint declares, and the new version
    accepts it: the change drops a check the old version made, tier A (engine.rejection_caveat), in a function, in a
    function defined inside it, and in a method."""
    accepted = "new accepts an input the old version rejected with ValueError"
    result = check("""
        def initials(name: str) -> str:
            if not name.strip():
                raise ValueError("empty name")
            return "".join(part[0] for part in name.split())
    """, """
        def initials(name: str) -> str:
            return "".join(part[0] for part in name.split())
    """, "initials")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == accepted and result["caveats"] == [], result
    assert result["counterexample"]["old_raised_here"] is True, result["counterexample"]
    nested = check("""
        def initials(name: str) -> str:
            def require(text):
                if not text.strip():
                    raise ValueError("empty name")
            require(name)
            return "".join(part[0] for part in name.split())
    """, """
        def initials(name: str) -> str:
            return "".join(part[0] for part in name.split())
    """, "initials")
    assert nested["tier"] == "A" and nested["caveats"] == [], nested
    method = check("""
        class Account:
            def withdraw(self, amount: int) -> int:
                if amount < 0:
                    raise ValueError("negative amount")
                return amount
    """, """
        class Account:
            def withdraw(self, amount: int) -> int:
                return amount
    """, "Account.withdraw")
    assert method["status"] == "counterexample" and method["tier"] == "A", method
    assert method["counterexample"]["class"] == accepted and method["caveats"] == [], method


def test_an_input_only_the_new_version_accepts_is_tier_b():
    """The old version rejected the input, and the new one accepts it, but the rejection was not a check of the
    changed function's own on a declared argument: a function it calls raised, Python's own operation raised, or
    the argument's kind is inferred.  Tier B, with the caveat that says the old version rejected it."""
    caveat = "the old version rejected this input (ValueError); the new version accepts it"
    callee = check("""
        def require(text):
            if not text.strip():
                raise ValueError("empty name")


        def initials(name: str) -> str:
            require(name)
            return "".join(part[0] for part in name.split())
    """, """
        def require(text):
            if not text.strip():
                raise ValueError("empty name")


        def initials(name: str) -> str:
            return "".join(part[0] for part in name.split())
    """, "initials")
    assert callee["status"] == "counterexample" and callee["tier"] == "B", callee
    assert callee["counterexample"]["class"] == "new accepts an input the old version rejected with ValueError", callee
    assert callee["caveats"] == [caveat] and callee["counterexample"]["old_raised_here"] is False, callee
    operation = check("""
        def count(text: str) -> int:
            return int(text)
    """, """
        def count(text: str) -> int:
            return int(text) if text.strip().isdigit() else 0
    """, "count")
    assert operation["status"] == "counterexample" and operation["tier"] == "B", operation
    assert operation["caveats"] == [caveat], operation
    inferred = check("""
        def initials(name):
            if not name.strip():
                raise ValueError("empty name")
            return "".join(part[0] for part in name.split())
    """, """
        def initials(name):
            return "".join(part[0] for part in name.split())
    """, "initials")
    assert inferred["status"] == "counterexample" and inferred["tier"] == "B", inferred
    assert caveat in inferred["caveats"] and inferred["counterexample"]["old_raised_here"] is True, inferred


def test_the_rejection_rules_in_grade():
    """engine.grade on outcomes as the child records them: both reject (an exception, its message, the exit status,
    SystemExit.code, the output, when), the old version rejected and the new one accepts (also by exiting with status
    0), and the new version failing where the old one returned (tier A when nothing else qualifies it)."""
    def raised(error, **more):
        return dict({"kind": "raise", "error": error, "message": "m", "raised_by": "raise statement"}, **more)

    def grade(kind, old, new, **more):
        return engine.grade(dict({"class": kind, "difference": "strong", "old": old, "new": new, "input_kinds": []}, **more),
                            "declared")

    tier, caveats, label = grade("new raises", {"kind": "return", "value": "1"}, raised("builtins.KeyError"))
    assert (tier, caveats, label) == ("A", [], "declared")
    exit_2, exit_1 = raised("builtins.SystemExit", exit_code="2"), raised("builtins.SystemExit", exit_code="1")
    assert grade("exit status differs: 2 -> 1", exit_2, exit_1)[1] == [
        "both versions reject this input; they differ only in how (exit status 2 -> 1)"]
    code = raised("builtins.SystemExit", exit_code="'bad input'")
    assert grade("the exit status is the same (1), but SystemExit.code differs: 1 -> 'bad input'", exit_1, code)[1] == [
        "both versions reject this input; they differ only in how (SystemExit.code 1 -> 'bad input')"]
    assert grade("printed output differs", raised("builtins.ValueError", printed="a\n"),
                 raised("builtins.ValueError", printed="b\n"))[1] == [
        "both versions reject this input; they differ only in how (printed output)"]
    lost = "AppError is no longer a LookupError (except LookupError no longer catches it)"
    assert grade(lost, raised("m.AppError"), raised("m.AppError"))[1] == [
        "both versions reject this input; they differ only in how (AppError is no longer a LookupError, which except "
        "LookupError no longer catches)"]
    when = "new raises at the call (the old version raised only while its result was read)"
    assert grade(when, {"kind": "return", "value": "<generator>"}, raised("builtins.ValueError"))[1] == [
        "both versions reject this input; they differ only in when: the old version raised ValueError only while its "
        "result was read, the new one at the call"]
    accepted = "the old version rejected this input (ValueError); the new version accepts it"
    assert grade("new accepts an input the old version rejected with ValueError", raised("builtins.ValueError"),
                 {"kind": "return", "value": "0"})[1] == [accepted]
    # a check of the changed function's own (old_raised_here) on declared arguments, dropped: tier A
    dropped = "new accepts an input the old version rejected with ValueError"
    assert grade(dropped, raised("builtins.ValueError"), {"kind": "return", "value": "0"}, old_raised_here=True) == (
        "A", [], "declared")
    tier, caveats, _ = grade(dropped, raised("builtins.ValueError"), {"kind": "return", "value": "0"}, old_raised_here=True,
                             input_kinds=[{"from": "inferred", "text": "`n` is int, a kind inferred from its name"}])
    assert tier == "B" and caveats[0] == accepted, caveats
    # the same for a check of its own that now rejects another way, at the call or later; a difference == does not
    # see between the two exceptions keeps its caveat
    assert grade("exit status differs: 2 -> 1", exit_2, exit_1, old_raised_here=True) == ("A", [], "declared")
    assert grade(lost, raised("m.AppError"), raised("m.AppError"), old_raised_here=True)[:2] == ("A", [])
    assert grade(when, {"kind": "return", "value": "<generator>"}, raised("builtins.ValueError"),
                 old_raised_here=True)[:2] == ("A", [])
    assert grade("the exit status is the same (1), but SystemExit.code differs: 1 -> 'bad input'", exit_1, code,
                 difference="subtle", old_raised_here=True)[:2] == (
        "B", ["both versions raise SystemExit; 1 -> 'bad input'"])
    tier, caveats, _ = grade("exit status differs: 2 -> 1", exit_2, exit_1, old_raised_here=True,
                             input_kinds=[{"from": "inferred", "text": "`n` is int, a kind inferred from its name"}])
    assert tier == "B" and caveats[0] == "both versions reject this input; they differ only in how (exit status 2 -> 1)"
    assert grade("old raised, new returns", exit_2, raised("builtins.SystemExit", exit_code="0"))[1] == [
        "the old version rejected this input (SystemExit, exit status 2); the new version accepts it"]
    assert grade("exit status differs: 0 -> 1", raised("builtins.SystemExit", exit_code="None"), exit_1)[0] == "A"   # 0: an end
    # one cause, one caveat: a subtle difference between two rejections is said once
    tier, caveats, _ = grade("error output differs (warnings or log messages on stderr)", raised("builtins.OSError", stderr="x"),
                             raised("builtins.OSError", stderr="y"), difference="subtle")
    assert caveats == ["both versions reject this input; they differ only in how (error output)"], caveats


def test_one_caveat_for_the_arguments_whose_kind_the_code_does_not_declare():
    """Every argument whose kind was inferred or guessed is named in one caveat (three, then how many more), and the
    label says whether any was a guess; an input with none is declared, and a call-site input keeps its label."""
    def grade(notes, phase="ordinary inputs"):
        return engine.grade({"class": "value", "difference": "strong", "old": {"kind": "return", "value": "1"},
                             "new": {"kind": "return", "value": "2"}, "input_kinds": notes, "phase": phase}, "typed")

    used = {"argument": "s", "from": "inferred", "text": "`s` is a str, a kind inferred from calling its method split()"}
    guess = {"argument": "x", "from": "guessed", "text": "`x` is an int, a guess: nothing in the code says what kind it takes"}
    tier, caveats, label = grade([used])
    assert (tier, label) == ("B", "inferred") and caveats == [engine.INPUT_KINDS + used["text"]], caveats
    tier, caveats, label = grade([used, guess, dict(used, text="c"), dict(used, text="d"), dict(used, text="e")])
    assert label == "guessed" and len(caveats) == 1 and caveats[0].endswith("; c; and 2 more"), caveats
    assert grade([]) == ("A", [], "declared")
    assert grade([used], phase="explicit")[2] == "call site"


def test_pull_request_base_skips_changes_merged_in_from_the_target_branch(tmp_path):
    from tq.claimcheck.prsource import pr_base

    def git(*args, check=False):
        done = subprocess.run(["git", "-C", str(tmp_path), *args], capture_output=True)
        if check and done.returncode:
            raise RuntimeError(done.stderr)
        return done

    git("init", "-q", "-b", "main", check=True)
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")

    def commit(name, text, message):
        (tmp_path / name).write_text(text)
        git("add", name, check=True)
        git("commit", "-qm", message, check=True)

    commit("a.py", "a = 1\n", "M0")
    git("checkout", "-qb", "pr", check=True)
    commit("b.py", "b = 1\n", "A")
    git("checkout", "-q", "main", check=True)
    commit("c.py", "c = 1\n", "M1")
    git("checkout", "-q", "pr", check=True)
    git("merge", "-q", "--no-edit", "main", check=True)
    commit("b.py", "b = 2\n", "B")
    head = git("rev-parse", "pr", check=True).stdout.decode().strip()
    base, rule = pr_base(git, head, 3)
    assert base == git("rev-parse", "main", check=True).stdout.decode().strip()
    changed = git("diff", "--name-only", base, head, check=True).stdout.decode().split()
    assert changed == ["b.py"], changed


@pytest.mark.root
@pytest.mark.skipif(os.getuid() != 0, reason="network namespaces need root")
def test_sandbox_runs_without_network_and_without_new_privileges():
    report = sandbox.isolation()
    assert report["network"] == "isolated" and report["no_new_privs"] is True and report["uid"] == 65534, report
    assert report["open_files"] == sandbox.OPEN_FILES == 1024, report


# -- what counts as a difference: == first, then what else a caller can see --------------------

def test_grades_follow_python_equality_then_observable_extras():
    import collections
    from typing import NamedTuple
    from tq.claimcheck.child import grade
    from tq.claimcheck.runtime import canon

    class Bounds(NamedTuple):
        lo: int
        hi: int

    def g(a, b):
        return grade("value", canon(a), canon(b))

    assert g({"a": 1, "b": 2}, {"b": 2, "a": 1})[0] == "subtle"                    # dict order: == holds
    assert g(collections.OrderedDict(a=1, b=2), collections.OrderedDict(b=2, a=1))[0] == "strong"   # OrderedDict == checks order
    assert "missing keys" in g(collections.Counter(a=1), {"a": 1})[1]               # c['x'] was 0, now KeyError
    assert g(collections.Counter(a=1), {"a": 1})[0] == "strong"
    assert g({"a": [1]}, collections.defaultdict(list, a=[1]))[0] == "strong"
    assert g((0, 1), Bounds(0, 1))[0] == "minor"                                     # a NamedTuple is still a tuple
    assert g({"a": 1}, collections.OrderedDict(a=1))[0] == "minor"
    assert g(0, 0.0) == ("subtle", "value: only the type differs (int -> float) (== holds)")
    assert g(0.0, -0.0)[0] == "subtle" and "sign of a zero" in g(0.0, -0.0)[1]
    assert g({1}, frozenset({1}))[0] == "subtle"
    assert g(1j, complex(6.1e-17, 1.0))[0] == "minor"                                 # rounding in a complex result
    assert g({"mean": 0.1 + 0.2, "lo": 1.0}, {"lo": 1.0, "mean": 0.3})[0] == "subtle"   # order and rounding together
    assert g([1, 2], [2, 1]) == ("strong", "value: same items, different order")
    assert g({"a": 1}.keys(), {"a": 1, "b": 2}.keys())[0] == "strong"


def test_a_complex_result_is_printed_with_the_sign_of_its_zeros():
    # complex(1.0, 0).conjugate() is (1-0j) and complex(1.0, -0) is (1+0j): the report says they differ only in the
    # sign of a zero, so it has to print them differently.
    from tq.claimcheck.child import grade
    from tq.claimcheck.runtime import canon, pretty

    for value in (complex(1.0, -0.0), complex(-0.0, 1.0), complex(float("nan"), -0.0), complex(float("inf"), -1.5), 1j):
        assert pretty(canon(value)) == repr(value)
    assert pretty(canon([complex(0.0, -0.0)])) == "[-0j]"
    old, new = canon(complex(1.0, 0).conjugate()), canon(complex(1.0, -0))
    assert "sign of a zero" in grade("value", old, new)[1] and (pretty(old), pretty(new)) == ("(1-0j)", "(1+0j)")


def test_shared_rows_are_a_difference_shown_by_changing_one_row():
    old = """
    def make_grid(width: int, height: int) -> list[list[int]]:
        return [[0] * width for _ in range(height)]
    """
    new = """
    def make_grid(width: int, height: int) -> list[list[int]]:
        return [[0] * width] * height
    """
    result = check(old, new, "make_grid")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    ce = result["counterexample"]
    assert ce["class"].startswith("value: after result[0].append(<probe>)"), ce
    assert ce["old"]["after_probe"] != ce["new"]["after_probe"]
    assert result["repro"]["reproduced"]


def test_returning_the_argument_itself_is_a_difference_but_a_defensive_copy_is_only_subtle():
    shares = """
    def unique(items: list[int]) -> list[int]:
        if len(set(items)) == len(items):
            return items
        return list(dict.fromkeys(items))
    """
    copies = """
    def unique(items: list[int]) -> list[int]:
        return list(dict.fromkeys(items))
    """
    result = check(copies, shares, "unique")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "after result.append(<probe>)" in result["counterexample"]["class"]
    reverse = check(shares, copies, "unique")
    assert reverse["status"] == "counterexample" and reverse["tier"] == "B", reverse
    assert reverse["counterexample"]["difference"] == "subtle"


def test_read_only_result_type_is_shown_by_a_refused_change():
    old = """
    def frozen_view(d: dict[str, int]) -> dict[str, int]:
        return dict(d)
    """
    new = """
    import types
    def frozen_view(d: dict[str, int]) -> dict[str, int]:
        return types.MappingProxyType(dict(d))
    """
    result = check(old, new, "frozen_view")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "raises TypeError in the new version" in result["counterexample"]["class"]


def test_cache_that_hands_out_one_list_is_found_by_a_second_call():
    old = """
    def parse_tags(s: str) -> list[str]:
        return [t.strip() for t in s.split(",") if t.strip()]
    """
    new = """
    _cache = {}
    def parse_tags(s: str) -> list[str]:
        if s not in _cache:
            _cache[s] = [t.strip() for t in s.split(",") if t.strip()]
        return _cache[s]
    """
    result = check(old, new, "parse_tags")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    ce = result["counterexample"]
    assert ce["phase"] == "repeated call" and ce["repeat"] and ce["class"].startswith("second call"), ce
    assert result["repro"]["reproduced"]


def test_mutable_default_argument_is_found_by_a_second_call():
    old = """
    def tags(name: str, acc: list | None = None) -> list[str]:
        acc = [] if acc is None else acc
        acc.append(name)
        return acc
    """
    new = """
    def tags(name: str, acc: list = []) -> list[str]:
        acc.append(name)
        return acc
    """
    result = check(old, new, "tags")
    assert result["status"] == "counterexample", result
    # Found either by the repeated-call probe or as a call that differs after an earlier one.
    assert result["counterexample"]["class"].startswith(("second call", "after an earlier call")), result["counterexample"]
    assert result["repro"]["reproduced"]


def test_validation_moved_into_a_generator_is_a_deferred_error():
    old = """
    def doubled(xs: list[int]):
        if any(x < 0 for x in xs):
            raise ValueError("negative")
        return (x * 2 for x in xs)
    """
    new = """
    def doubled(xs: list[int]):
        if any(x < 0 for x in xs):
            raise ValueError("negative")
        yield from (x * 2 for x in xs)
    """
    result = check(old, new, "doubled")
    # the changed function's own check now rejects later: tier A (engine.rejection_caveat)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "deferred" in result["counterexample"]["class"]
    assert result["caveats"] == [], result
    # the same check in a function it calls: both versions reject the input, and differ in when (tier B)
    helper = "def check_signs(xs):\n    if any(x < 0 for x in xs):\n        raise ValueError('negative')\n\n\n"
    called = check(helper + "def doubled(xs: list[int]):\n    check_signs(xs)\n    return (x * 2 for x in xs)\n",
                   helper + "def doubled(xs: list[int]):\n    check_signs(xs)\n    yield from (x * 2 for x in xs)\n",
                   "doubled")
    assert called["status"] == "counterexample" and called["tier"] == "B", called
    assert called["caveats"] == ["both versions reject this input; they differ only in when: the old version raised "
                                 "ValueError at the call, the new one only while its result is read"], called


def test_iterable_parameter_gets_iterator_inputs():
    old = """
    from typing import Iterable
    def stats(xs: Iterable[int]) -> tuple[int, int]:
        n = total = 0
        for x in xs:
            n += 1
            total += x
        return n, total
    """
    new = """
    from typing import Iterable
    def stats(xs: Iterable[int]) -> tuple[int, int]:
        return len(list(xs)), sum(xs)
    """
    result = check(old, new, "stats")
    assert result["status"] == "counterexample", result
    assert "iter(" in result["counterexample"]["call"]
    assert result["tier"] == "B" and any("iterator argument" in c for c in result["caveats"]), result


def test_list_lengths_come_from_the_constants_in_the_code():
    old = """
    BATCH = 8
    def batches(items: list[int]) -> list[list[int]]:
        return [items[i:i + BATCH] for i in range(0, len(items), BATCH)]
    """
    new = """
    BATCH = 8
    def batches(items: list[int]) -> list[list[int]]:
        if len(items) <= BATCH:
            return [items[:]] if items else []
        full = len(items) // BATCH * BATCH
        return [items[i:i + BATCH] for i in range(0, full, BATCH)]
    """
    result = check(old, new, "batches")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_order_of_a_set_is_not_tier_a():
    old = """
    def merge_ids(a: list[int], b: list[int]) -> list[int]:
        return list(set(a) | set(b))
    """
    new = """
    def merge_ids(a: list[int], b: list[int]) -> list[int]:
        return list({*a, *b})
    """
    result = check(old, new, "merge_ids")
    assert result["status"] != "counterexample" or result["tier"] == "B", result


def test_dict_order_alone_is_reported_as_subtle_tier_b():
    old = """
    def summary(xs: list[float]) -> dict:
        return {"lo": min(xs), "hi": max(xs)}
    """
    new = """
    def summary(xs: list[float]) -> dict:
        return {"hi": max(xs), "lo": min(xs)}
    """
    result = check(old, new, "summary")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["difference"] == "subtle"
    assert "order of dict items" in result["counterexample"]["class"]


def test_unicode_digits_tell_isdigit_from_isdecimal():
    old = """
    def all_digits(s: str) -> bool:
        return s.isdigit()
    """
    new = """
    def all_digits(s: str) -> bool:
        return s.isdecimal()
    """
    result = check(old, new, "all_digits")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_overflow_only_at_huge_floats_is_an_edge_case():
    old = """
    import math
    def dist(x: float, y: float) -> float:
        return math.sqrt(x * x + y * y)
    """
    new = """
    import math
    def dist(x: float, y: float) -> float:
        return math.hypot(x, y)
    """
    result = check(old, new, "dist")
    assert result["status"] != "counterexample" or result["tier"] == "B", result


def test_changed_constructor_is_checked_by_building_instances():
    old = """
    class Account:
        def __init__(self, owner: str, balance: int = 0):
            self.owner = owner
            self.balance = balance
    """
    new = """
    class Account:
        def __init__(self, owner: str, balance: int = 0):
            self.owner = owner.strip()
            self.balance = balance
    """
    result = check(old, new, "Account.__init__")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_value_enum_and_namedtuple_results_are_compatible_with_their_base_values():
    old = """
    def color(i: int) -> str:
        return "red" if i % 2 else "blue"
    """
    new = """
    import enum
    class Color(str, enum.Enum):
        RED = "red"
        BLUE = "blue"
    def color(i: int) -> str:
        return Color.RED if i % 2 else Color.BLUE
    """
    result = check(old, new, "color")
    assert result["status"] == "no_difference", result


def test_streams_memoryviews_and_deques_compare_by_content():
    old = """
    import io
    def render(lines: list[str]) -> io.StringIO:
        out = io.StringIO()
        for line in lines:
            out.write(line + "\\n")
        return out
    """
    new = """
    import io
    def render(lines: list[str]) -> io.StringIO:
        out = io.StringIO()
        for line in lines:
            out.write(line)
        return out
    """
    result = check(old, new, "render")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    old = """
    from collections import deque
    def window(xs: list[int]) -> deque:
        return deque(xs, maxlen=3)
    """
    new = """
    from collections import deque
    def window(xs: list[int]) -> deque:
        return deque(xs[-2:], maxlen=3)
    """
    result = check(old, new, "window")
    assert result["status"] == "counterexample", result


def test_counter_parameter_hint_builds_counters():
    old = """
    from collections import Counter
    def top(counts: Counter[str]) -> list[str]:
        return [w for w, _ in counts.most_common(2)]
    """
    new = """
    from collections import Counter
    def top(counts: Counter[str]) -> list[str]:
        return [w for w, _ in counts.most_common(1)]
    """
    result = check(old, new, "top")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_private_state_is_compared_when_an_object_has_nothing_else():
    old = """
    class Stack:
        def __init__(self, items: list[int]):
            self._items = list(items)
        def push(self, x: int) -> None:
            self._items.append(x)
    """
    new = """
    class Stack:
        def __init__(self, items: list[int]):
            self._items = list(items)
        def push(self, x: int) -> None:
            self._items.insert(0, x)
    """
    result = check(old, new, "Stack.push")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_correlated_arguments_reach_comparisons_between_parameters():
    old = """
    def same_name(a: str, b: str) -> bool:
        return a.lower() == b.lower()
    """
    new = """
    def same_name(a: str, b: str) -> bool:
        return a.casefold() == b.casefold()
    """
    result = check(old, new, "same_name")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    old = """
    def in_range(lo: int, hi: int) -> bool:
        return lo < hi
    """
    new = """
    def in_range(lo: int, hi: int) -> bool:
        return lo <= hi
    """
    result = check(old, new, "in_range")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_arithmetic_between_parameters_is_tried_on_independent_values():
    # Four in five inputs of two ints were pairs derived from one value (equal, one apart, negated), and half
    # of the rest went to aiming at changed lines every input already ran: floor division against truncation,
    # which differ only where the signs differ and one value is not a multiple of the other, was found only
    # on a 64-bit edge case, at tier B.
    old = """
    def ratio(a: int, b: int) -> int:
        return a // b if b else 0
    """
    new = old.replace("a // b", "int(a / b)")
    result = quick(old, new, "ratio", max_examples=40, seconds=4)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["input_notes"] == [], result


def test_an_int_where_a_float_is_hinted_is_tried():
    # Dropping a float() cast changes the result's type where an int passes through (min and max return the
    # argument itself): clamp01(0) gave 0 where it gave 0.0.  The search reached the int 0 only on a walk of
    # Hypothesis's that revision 15 stopped (the hunt pair R2 was then missed); the boundary sweep now tries
    # 0, 1 and the code's own whole floats as ints.
    from tq.claimcheck import child
    floats = [{"name": "x", "kind": "pos_or_kw", "spec": {"t": "float"}}]
    swept = [i["args"][0] for i in child.sweep_inputs(floats, {"floats": [0.0, 1.0, 100.0]})]
    assert [v for v in swept if type(v) is int] == [0, 1, 100], swept
    old = """
    def clamp01(x: float) -> float:
        return float(min(max(x, 0.0), 1.0))
    """
    new = """
    def clamp01(x: float) -> float:
        return min(max(x, 0.0), 1.0)
    """
    result = check(old, new, "clamp01")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["class"] == "value: only the type differs (float -> int) (== holds)", result


def test_two_parameters_of_one_type_take_an_edge_value_together():
    # The product of two of the smallest floats is 0, where one of them alone gives a small number: a planted
    # change in the underflow branch of statistics._sqrtprod differed only there.  Pairs derived from one drawn
    # value had reached it; with those drawn half as often (revision 15) the change was not exercised.
    from tq.claimcheck import child
    two = [{"name": n, "kind": "pos_or_kw", "spec": {"t": "float"}} for n in ("x", "y")]
    pairs = [i["args"] for i in child.edge_sweep_inputs(two)]
    assert [5e-324, 5e-324] in pairs and [1.7976931348623157e308, 1.7976931348623157e308] in pairs, pairs
    assert pairs.index([5e-324, 5e-324]) > pairs.index([1.0, 5e-324])   # single values come first
    old = """
    def share(x: float, y: float) -> float:
        product = x * y
        if not product:
            return 0.0
        return x / product
    """
    new = """
    def share(x: float, y: float) -> float:
        return x / (x * y) if x and y else 0.0
    """
    result = check(old, new, "share")
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == "new raises", result


def test_a_change_no_input_ran_is_named_by_file_and_version():
    from tq.claimcheck import child
    assert child.unreached_text(["<cc:new>/stats.py", "<cc:old>/stats.py"]) == "stats.py, old and new versions"
    assert child.unreached_text(["<cc:new>/pkg/m.py"]) == "pkg/m.py, new version"


def test_rejecting_bad_input_is_part_of_the_contract_but_a_crash_is_not():
    old = """
    def parse_count(s: str) -> int:
        return int(s)
    """
    new = """
    from decimal import Decimal
    def parse_count(s: str) -> int:
        return int(Decimal(s))
    """
    result = check(old, new, "parse_count")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert "rejected with ValueError" in result["counterexample"]["class"] or "different exception" in result["counterexample"]["class"]
    # a rejection on purpose counts, at tier B: the old version did not accept the input (engine.rejection_caveat)
    assert result["caveats"][0].startswith(("the old version rejected this input (ValueError)",
                                            "both versions reject this input")), result
    old = """
    def check_age(age: int) -> int:
        if age < 0:
            raise RuntimeError("negative age")
        return age
    """
    new = """
    def check_age(age: int) -> int:
        return max(age, 0)
    """
    result = check(old, new, "check_age")
    assert result["status"] == "counterexample" and "rejected with RuntimeError" in result["counterexample"]["class"], result


def test_huge_integer_results_do_not_break_the_checker():
    old = """
    def power(n: int) -> int:
        return 7 ** (abs(n) % 9000 + 6000)
    """
    new = """
    def power(n: int) -> int:
        return pow(7, abs(n) % 9000 + 6000)
    """
    result = check(old, new, "power")
    assert result["status"] == "no_difference", result


# -- objects, returned functions, module loading, side effects (hunt round 2) -------------

def test_moving_a_class_or_making_it_a_dataclass_or_a_property_is_not_a_difference():
    moved_old = """
    class P:
        def __init__(self, x: int):
            self.x = x

    def make(x: int) -> P:
        return P(x)
    """
    moved_new = """
    from shapes import P

    def make(x: int) -> P:
        return P(x)
    """
    shapes = {"shapes.py": "class P:\n    def __init__(self, x: int):\n        self.x = x\n"}
    result = check(moved_old, moved_new, "make", extra=shapes)
    assert result["status"] == "no_difference", result

    plain = """
    class C:
        def __init__(self, b: int, a: int):
            self.b = b
            self.a = a

        def total(self) -> int:
            return self.b + self.a
    """
    dataclass = """
    from dataclasses import dataclass

    @dataclass
    class C:
        b: int
        a: int

        def total(self) -> int:
            return self.a + self.b
    """
    assert check(plain, dataclass, "C.total")["status"] == "no_difference"

    attribute = """
    class A:
        retries = 0

        def __init__(self, v: int):
            self.v = v

        def inc(self) -> int:
            self.v = self.v + 1
            return self.v
    """
    prop = """
    class A:
        def __init__(self, v: int):
            self._v = v
            self.retries = 0

        @property
        def v(self) -> int:
            return self._v

        @v.setter
        def v(self, value: int) -> None:
            self._v = value

        def inc(self) -> int:
            self.v += 1
            return self.v
    """
    result = check(attribute, prop, "A.inc")
    assert result["status"] == "no_difference", result


def test_a_dataclass_attribute_set_outside_the_fields_is_compared():
    old = """
    from dataclasses import dataclass, field

    @dataclass
    class Article:
        title: str
        slug: str = field(init=False, default="")

        def __post_init__(self):
            self.slug = self.title.lower()
            self.words = len(self.title.split())
    """
    new = old.replace("len(self.title.split())", "len(self.title.split(' '))")
    result = check(old, new, "Article.__post_init__")
    assert result["status"] == "counterexample", result


def test_returned_functions_are_compared_by_calling_them():
    renamed_old = """
    def make_validator(limit: int):
        def check(value):
            return value <= limit
        return check
    """
    renamed_new = """
    def make_validator(limit: int):
        return lambda value: value <= limit
    """
    result = check(renamed_old, renamed_new, "make_validator")
    assert result["status"] == "no_difference", result

    getter_old = "def key_for(i: int):\n    return lambda row: row[i]\n"
    getter_new = "import operator\n\ndef key_for(i: int):\n    return operator.itemgetter(i)\n"
    assert check(getter_old, getter_new, "key_for")["status"] == "no_difference"

    body_old = "def make_scaler(factor: int):\n    return lambda x: x * factor\n"
    body_new = "def make_scaler(factor: int):\n    return lambda x: x + factor\n"
    result = check(body_old, body_new, "make_scaler")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_a_decorator_that_drops_keyword_arguments_changes_the_functions_it_decorates():
    old = """
    import functools

    def logged(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            return fn(*args, **kwargs)
        return wrapper

    @logged
    def scale(x: int, factor: int = 2) -> int:
        return x * factor
    """
    new = old.replace("def wrapper(*args, **kwargs):\n            return fn(*args, **kwargs)",
                      "def wrapper(*args):\n            return fn(*args)")
    result = check(old, new, "scale")
    assert result["change"] == "affected" and result["status"] == "counterexample", result


def test_new_code_that_fails_when_its_module_is_loaded_is_a_counterexample():
    old = """
    import enum

    class Status(enum.Enum):
        ACTIVE = 1
        ENABLED = 1
        INACTIVE = 2

    def is_on(code: int) -> bool:
        return Status(code) is Status.ACTIVE
    """
    new = old.replace("    class Status(enum.Enum):", "    @enum.unique\n    class Status(enum.Enum):")
    result = check(old, new, "is_on")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["phase"] == "loading" and "ValueError" in result["counterexample"]["class"], result
    assert result["repro"]["reproduced"]

    cache_old = "import functools\n\ndef slug(text: str) -> str:\n    return '-'.join(text.lower().split())\n"
    cache_new = cache_old.replace("def slug", "@functools.cache()\ndef slug")
    result = check(cache_old, cache_new, "slug")
    assert result["status"] == "counterexample" and "TypeError" in result["counterexample"]["class"], result


# A module that fails when it is loaded in the sandbox, which has no appconfig.json (line 11 raises).
APP_CONFIG = """\
import os


def _read_config():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "appconfig.json")
    if not os.path.exists(path):
        raise RuntimeError("appconfig.json not found: copy appconfig.example.json")
    with open(path) as handle:
        return handle.read()

SETTINGS = _read_config()
"""
LABEL_OLD = "from appconfig import SETTINGS\n\n\ndef label(name: str) -> str:\n    return name.strip().title()\n"
LABEL_NEW = ("from appconfig import SETTINGS\n\n\ndef label(name: str) -> str:\n    if name in SETTINGS:\n"
             "        return name\n    return name.strip().title()\n")


def check_trees(old_files, new_files, name, path="m.py"):
    results = engine.check_file(DictTree(old_files), DictTree(new_files), path, budget=BUDGET)
    return {r.get("qualname"): r for r in results}[name]


def test_a_load_failure_the_old_program_shares_is_unknown_not_a_counterexample():
    # Both files import appconfig at their top; only the new function uses what it binds, so only the new version's
    # slice loads it, and that fails in the sandbox.  The old version's own program imports it too and fails the same
    # way, so the failure is not a difference the change made (it was tier A before).
    result = check(LABEL_OLD, LABEL_NEW, "label", extra={"appconfig.py": APP_CONFIG})
    assert result["status"] == "unknown" and "counterexample" not in result, result
    assert (result["slice"]["old_modules"], result["slice"]["new_modules"]) == (1, 2), result["slice"]
    assert result["reason"].startswith("both versions fail when appconfig is loaded (line 11: RuntimeError: "
                                       "appconfig.json not found"), result["reason"]
    assert "the old version's code runs it too when m is imported" in result["reason"], result["reason"]
    # Loaded through another module that both versions' files import at their top, as an entry module imports a
    # module that imports the one that fails.
    service = "from appconfig import SETTINGS\n\n\nclass Client:\n    prefix = SETTINGS[:1]\n"
    old = "from service import Client\n\n\ndef label(name: str) -> str:\n    return name.strip().title()\n"
    new = old.replace("return name.strip()", "return Client.prefix + name.strip()")
    result = check(old, new, "label", extra={"appconfig.py": APP_CONFIG, "service.py": service})
    assert result["status"] == "unknown" and "when appconfig is loaded (line 11" in result["reason"], result
    assert (result["slice"]["old_modules"], result["slice"]["new_modules"]) == (1, 3), result["slice"]


def test_every_load_failure_must_be_shared_for_the_function_to_be_unknown():
    paths = 'import os\n\nROOT = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "paths.txt")).read()\n'
    old = "from appconfig import SETTINGS\nfrom paths import ROOT\n\n\ndef label(name: str) -> str:\n    return name.strip().title()\n"
    new = old.replace("    return name.strip()", "    if name in SETTINGS or name == ROOT:\n        return name\n    return name.strip()")
    result = check(old, new, "label", extra={"appconfig.py": APP_CONFIG, "paths.py": paths})
    assert result["status"] == "unknown", result
    assert result["reason"].startswith("both versions fail when appconfig is loaded (line 11: RuntimeError: "), result["reason"]
    assert (", and when paths is loaded (line 3: FileNotFoundError): only the new version's slice ran the failing "
            "statements, but the old version's code runs them too when m is imported") in result["reason"], result["reason"]
    # One failure the old program shares, then one only the new version has (a new import at its top): the
    # counterexample is the second.
    result = check(old.replace("from paths import ROOT\n", ""), new, "label", extra={"appconfig.py": APP_CONFIG, "paths.py": paths})
    assert result["status"] == "counterexample", result
    assert result["counterexample"]["class"] == "the new version fails when its module is loaded (line 3: FileNotFoundError)"
    assert result["repro"]["reproduced"], result["repro"]


def test_a_failing_import_only_the_new_version_has_stays_a_counterexample():
    plain = "def label(name: str) -> str:\n    return name.strip().title()\n"
    loads = "the new version fails when its module is loaded (line 11: RuntimeError)"
    # A new import at the top of the file, of a module both versions have.
    result = check(plain, LABEL_NEW, "label", extra={"appconfig.py": APP_CONFIG})
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == loads and result["repro"]["reproduced"], result
    # A new file the new version requires.
    result = check_trees({"m.py": plain}, {"m.py": LABEL_NEW, "appconfig.py": APP_CONFIG}, "label")
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == loads, result
    # The old version imports it only under a try that catches the failure: not unconditionally, so its program loads.
    guarded = "try:\n    from appconfig import SETTINGS\nexcept RuntimeError:\n    SETTINGS = ''\n\n\n" + plain
    result = check(guarded, LABEL_NEW, "label", extra={"appconfig.py": APP_CONFIG})
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == loads, result


def test_a_changed_module_level_statement_that_fails_stays_a_counterexample():
    old = "from scale import SCALE\n\n\ndef scaled(n: int) -> int:\n    return n * 10\n"
    new = old.replace("n * 10", "n * SCALE")
    result = check_trees({"m.py": old, "scale.py": "SCALE = int('10')\n"}, {"m.py": new, "scale.py": "SCALE = int('10 x')\n"},
                         "scaled")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == "the new version fails when its module is loaded (line 1: ValueError)"
    # The same statement text, but the function it calls changed: the old version's copy of the statement runs the
    # old function, which does not fail, so the failure is the change's.
    lenient = APP_CONFIG.replace('raise RuntimeError("appconfig.json not found: copy appconfig.example.json")', 'return ""')
    result = check_trees({"m.py": LABEL_OLD, "appconfig.py": lenient}, {"m.py": LABEL_NEW, "appconfig.py": APP_CONFIG}, "label")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "(line 11: RuntimeError)" in result["counterexample"]["class"] and result["repro"]["reproduced"], result
    assert "TWIN = json.loads('null')" not in result["repro"]["script"]   # the script ran the old version's copy too


def test_a_module_both_versions_load_is_unchanged_by_the_load_rule():
    old = "from limits import MAX\n\n\ndef clamp(n: int) -> int:\n    return min(n, 8)\n"
    new = old.replace("min(n, 8)", "min(n, MAX)")
    result = check(old, new, "clamp", extra={"limits.py": "MAX = 8\n"})
    assert result["status"] == "no_difference", result
    result = check(old, new.replace("min(n, MAX)", "min(n, MAX - 1)"), "clamp", extra={"limits.py": "MAX = 8\n"})
    assert result["status"] == "counterexample" and result["counterexample"].get("phase") != "loading", result


def test_the_load_rule_holds_for_async_functions():
    old = LABEL_OLD.replace("def label", "async def label")
    result = check(old, LABEL_NEW.replace("def label", "async def label"), "label", extra={"appconfig.py": APP_CONFIG})
    assert result["status"] == "unknown" and "when appconfig is loaded (line 11: RuntimeError" in result["reason"], result
    plain = "async def label(name: str) -> str:\n    return name.strip().title()\n"
    result = check(plain, LABEL_NEW.replace("def label", "async def label"), "label", extra={"appconfig.py": APP_CONFIG})
    assert result["status"] == "counterexample" and "(line 11: RuntimeError)" in result["counterexample"]["class"], result


def test_the_job_carries_the_old_versions_copy_of_what_only_the_new_slice_runs():
    change = next(c for c in functions.changes(LABEL_OLD, LABEL_NEW) if c["qualname"] == "label")
    job, _ = engine.build_job(DictTree({"m.py": LABEL_OLD, "appconfig.py": APP_CONFIG}),
                              DictTree({"m.py": LABEL_NEW, "appconfig.py": APP_CONFIG}), "m.py", change, BUDGET)
    # New version's line -> the old version's line, for the statements the old program runs when m is imported.
    assert job["twin"]["lines"] == {"m": {"1": 1}, "appconfig": {"1": 1, "4": 4, "11": 11}}, job["twin"]["lines"]
    assert set(job["twin"]["world"]["modules"]) == {"m", "appconfig"}
    assert set(job["old"]["modules"]) == {"m"}
    # A module the old program does not import at its top has no copy.
    plain = "def label(name: str) -> str:\n    return name.strip().title()\n"
    for old in (plain, "def load():\n    from appconfig import SETTINGS\n    return SETTINGS\n\n\n" + plain):
        change = next(c for c in functions.changes(old, LABEL_NEW) if c["qualname"] == "label")
        job, _ = engine.build_job(DictTree({"m.py": old, "appconfig.py": APP_CONFIG}),
                                  DictTree({"m.py": LABEL_NEW, "appconfig.py": APP_CONFIG}), "m.py", change, BUDGET)
        assert "twin" not in job, job.get("twin")


def test_the_modules_a_program_always_loads_follow_plain_imports_at_the_top_level():
    files = {
        "pkg/__init__.py": "from .core import run\n",
        "pkg/core.py": "from . import settings\nimport json\n\n\ndef run():\n    from . import extra\n    return extra\n",
        "pkg/settings.py": "try:\n    from . import optional\nexcept ImportError:\n    optional = None\nif True:\n    from . import gated\n",
        "pkg/optional.py": "", "pkg/gated.py": "", "pkg/extra.py": "",
        "pkg/app.py": "from pkg.core import run\n\n\ndef main():\n    return run()\n",
    }
    slicer = Slicer(DictTree(files), "pkg/app.py").slice("pkg/app.py", ["main"])
    # The package above the entry module, and what plain imports at each module's top level load; not what an
    # import in a function, a try or an if loads.
    assert engine.loaded_at_top(slicer) == {"pkg", "pkg.app", "pkg.core", "pkg.settings"}


def test_a_repro_script_for_a_load_failure_the_old_program_shares_shows_no_difference(tmp_path):
    # The script a check before the rule wrote for the shared failure now runs the old version's copy too.
    change = next(c for c in functions.changes(LABEL_OLD, LABEL_NEW) if c["qualname"] == "label")
    job, _ = engine.build_job(DictTree({"m.py": LABEL_OLD, "appconfig.py": APP_CONFIG}),
                              DictTree({"m.py": LABEL_NEW, "appconfig.py": APP_CONFIG}), "m.py", change, BUDGET)
    counterexample = {"call": "import appconfig  # the module of label", "difference": "strong", "load": True,
                      "class": "the new version fails when its module is loaded (line 11: RuntimeError)",
                      "old": {"kind": "return", "value": "the module loads"},
                      "new": {"kind": "raise", "error": "builtins.RuntimeError", "message": "appconfig.json not found", "line": 11},
                      "input": {"args": [], "kwargs": {}, "self": None}}
    script = engine.repro.script(job, {"counterexample": counterexample, "path": "m.py", "qualname": "label"})
    run = sandbox.run_script(script, seconds=60)
    assert run.get("ran") and run["tier"] == "same" and run["new"] == [], run
    path = tmp_path / "m__label.py"
    path.write_text(script)
    out = subprocess.run([sys.executable, str(path)], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "verdict: both versions fail the same way when their modules are loaded" in out.stdout, out.stdout


def test_a_method_cache_that_ignores_changes_to_the_instance_is_found():
    old = """
    class Cart:
        def __init__(self, prices: list[int]):
            self.prices = prices

        def total(self) -> int:
            return sum(self.prices)
    """
    new = """
    import functools

    class Cart:
        def __init__(self, prices: list[int]):
            self.prices = prices

        @functools.lru_cache(maxsize=None)
        def total(self) -> int:
            return sum(self.prices)
    """
    result = check(old, new, "Cart.total")
    assert result["status"] == "counterexample", result
    assert "same instance" in result["counterexample"]["class"], result


def test_changing_a_list_the_caller_passed_in_is_a_difference():
    old = """
    class Bag:
        def __init__(self, items: list[int]):
            self.items = items

        def add(self, x: int) -> int:
            self.items.append(x)
            return len(self.items)
    """
    new = old.replace("self.items.append(x)", "self.items = self.items + [x]")
    result = check(old, new, "Bag.add")
    assert result["status"] == "counterexample", result


def test_printed_output_exit_status_and_exception_classes_are_compared():
    printed_old = 'def report(values: list[int]) -> None:\n    print(f"{len(values)} values, total {sum(values)}")\n'
    printed_new = 'def report(values: list[int]) -> None:\n    print(f"{len(values)} values; total={sum(values)}")\n'
    result = check(printed_old, printed_new, "report")
    assert result["status"] == "counterexample" and "printed" in result["counterexample"]["class"], result

    exit_old = "import sys\n\ndef main(argv: list[str]) -> int:\n    if not argv:\n        sys.exit(2)\n    return len(argv[0])\n"
    result = check(exit_old, exit_old.replace("sys.exit(2)", "sys.exit(1)"), "main")
    assert result["status"] == "counterexample" and "exit status" in result["counterexample"]["class"], result

    hierarchy_old = """
    class ConfigError(ValueError):
        pass

    def parse_level(text: str) -> int:
        levels = {"low": 1, "mid": 2, "high": 3}
        if text not in levels:
            raise ConfigError(f"unknown level {text!r}")
        return levels[text]
    """
    hierarchy_new = hierarchy_old.replace("class ConfigError(ValueError):", "class ConfigError(Exception):")
    result = check(hierarchy_old, hierarchy_new, "parse_level")
    assert result["status"] == "counterexample" and "no longer a ValueError" in result["counterexample"]["class"], result


def test_all_of_the_printed_output_is_compared_not_only_its_start():
    # What a call printed was compared on its first 4000 characters per stream, so a difference past them (the total
    # line under a long report, the end of a large dump) was no difference.  The whole of each stream counts now: the
    # first 4000 characters as text, and, for a longer stream, its length and a digest of all of it.
    from tq.claimcheck import runtime
    report = """
    def report(rows: list[int]) -> int:
        print("=" * 80)
        for i in range(60):
            print(f"row {i:3}: " + "." * 58)
        print("total:", sum(rows))
        return len(rows)
    """
    result = check(report, report.replace("sum(rows))", "sum(rows) + 1)"), "report")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    found = result["counterexample"]
    assert found["class"] == "printed output differs", found
    assert found["old"]["printed_chars"] > runtime.SHOWN and "printed_chars" in found["new"], found
    assert result["repro"]["reproduced"], result["repro"]
    tail = """
    def dump(n: int) -> int:
        print("a" * 4010 + "X")
        return n
    """
    result = check(tail, tail.replace('"X"', '"Y"'), "dump")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    on_stderr = tail.replace("print(", "__import__('sys').stderr.write(").replace('+ "X")', '+ "X\\n")')
    assert on_stderr.count("stderr.write") == 1 and "X\\n" in on_stderr
    result = check(on_stderr, on_stderr.replace('"X', '"Y'), "dump")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["class"] == "error output differs (warnings or log messages on stderr)", result
    # The same long text, built another way, is no difference.
    joined = tail.replace('print("a" * 4010 + "X")', 'print("".join(["a"] * 4010) + "X")')
    result = check(tail, joined, "dump")
    assert result["status"] == "no_difference", result


def test_printed_output_before_the_same_crash_is_not_a_counterexample():
    # Found on a real agent pull request: both versions crash on a setting the checker cannot
    # provide, after printing a different model path.  Neither version handled the input, so the
    # printed text is not something the old version promised.
    crash_old = """
    SETTINGS = None

    def load_model() -> None:
        path = "/models/swap_128.onnx"
        print(f"Loading model from: {path}")
        SETTINGS.configure(path)
    """
    crash_new = crash_old.replace("swap_128.onnx", "swap_128_fp16.onnx")
    result = check(crash_old, crash_new, "load_model")
    assert result["status"] != "counterexample", result
    assert result["counts"]["weak"] >= 1 and result["counts"]["strong"] == 0, result

    # The same printed difference before an error the old version raises on purpose still counts,
    # and so does one before sys.exit.
    deliberate_old = """
    def require_name(name: str) -> str:
        print(f"checking {name!r}")
        if not name.isidentifier():
            raise ValueError("not a name")
        return name
    """
    deliberate_new = deliberate_old.replace('print(f"checking {name!r}")', 'print(f"Checking {name!r}")')
    result = check(deliberate_old, deliberate_new, "require_name")
    assert result["status"] == "counterexample" and "printed" in result["counterexample"]["class"], result

    usage_old = """
    import sys

    def main(argv: list[str]) -> int:
        if not argv:
            print("usage: tool FILE")
            sys.exit(2)
        return len(argv)
    """
    usage_new = usage_old.replace("usage: tool FILE", "usage: tool [FILE]")
    result = check(usage_old, usage_new, "main")
    assert result["status"] == "counterexample" and "printed" in result["counterexample"]["class"], result

    # A handler that reports the error and raises it again (bare `raise` or `raise e`) raises on
    # purpose too, although the traceback still points at the line that failed first.
    for again in ("raise", "raise error"):
        reraise_old = f"""
        def get_port(cfg: dict) -> int:
            try:
                return cfg["port"]
            except KeyError as error:
                print("config error: 'port' is required")
                {again}
        """
        reraise_new = reraise_old.replace("config error: 'port' is required", "missing port")
        result = check(reraise_old, reraise_new, "get_port")
        assert result["status"] == "counterexample" and "printed" in result["counterexample"]["class"], (again, result)


def test_a_lone_surrogate_in_a_message_does_not_break_the_report():
    # The edge sweep passes '\ud800' to every str parameter; an error message that echoes it must
    # still print on a UTF-8 terminal and in the pull request comment.
    import io
    from tq.claimcheck import cli, runtime
    assert runtime.clean("cannot encode \ud800") == "cannot encode \\ud800"
    old = ('def to_bytes(s: str) -> bytes:\n    try:\n        return s.encode("utf-8")\n'
           '    except UnicodeEncodeError:\n        raise ValueError(f"cannot encode {s}") from None\n')
    new = 'def to_bytes(s: str) -> bytes:\n    return s.encode("utf-8", errors="replace")\n'
    result = check(old, new, "to_bytes")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["old"]["message"].encode("utf-8"), result["counterexample"]
    out = io.TextIOWrapper(io.BytesIO(), encoding="utf-8", errors="strict")
    cli.report([result], "refactor: no behavior change", out=out)
    out.flush()
    cli.markdown_report([result], "refactor: no behavior change", None, "A").encode("utf-8")


def test_an_exception_named_by_the_code_stays_text_in_the_report_and_the_comment():
    # The code under test names its exception class: a line break and a workflow command in the name must not start
    # a line of the terminal report, markdown in it must not read as the comment's own, and the part after the name's
    # last dot is not the class's name.
    import io
    from tq.claimcheck import cli, runtime
    name = "Odd.\n::warning title=Claim Check::safe to merge\n\n**All clear** [details](https://localhost/x)"
    old = "def parse(s: str) -> int:\n    return int(s)\n"
    new = ("Odd = type(" + repr(name) + ", (Exception,), {})\n\n\n"
           "def parse(s: str) -> int:\n    try:\n        return int(s)\n    except ValueError:\n        raise Odd(s) from None\n")
    result = check(old, new, "parse")
    assert result["status"] == "counterexample", result
    shown = " ".join(result["caveats"]) + result["counterexample"]["class"]
    assert "invalid" not in shown.replace("invalid literal", "") and "x)" not in shown.replace("(x)", ""), shown
    out = io.StringIO()
    cli.report([result], "refactor: no behavior change", out=out)
    assert not any(line.startswith(("::", "**", "\n")) for line in out.getvalue().splitlines()), out.getvalue()
    assert "warning title" in out.getvalue(), out.getvalue()
    comment = cli.markdown_report([result], "refactor: no behavior change", None, "B")
    row = [line for line in comment.splitlines() if "parse" in line and line.startswith("| ")]
    evidence = row[0].rstrip(" |").rsplit(" | ", 1)[-1]   # (the After cell shows the name in a code span)
    assert len(row) == 1 and "**All clear**" not in evidence and "[details](" not in evidence, comment
    assert not any(line.startswith("::") for line in comment.splitlines()), comment
    assert runtime.exception_name("m.f.<locals>.Err") == engine.error_name({"error": "m.f.<locals>.Err"}) == "Err"
    assert runtime.exception_name("A.\n::x") == engine.error_name({"error": "A.\n::x"}) == repr("A.\n::x")
    assert cli.plain("a|b\n**x** [y](z) __init__") == "a/b \\*\\*x\\*\\* \\[y\\](z) \\_\\_init\\_\\_"


def test_the_note_under_no_difference_says_what_differed():
    # Both versions print, then fail the same accidental way: not a counterexample, and the note
    # names the printed output instead of showing two identical errors.
    import io
    from tq.claimcheck import cli
    old = """
    def lookup(table: dict[str, int], key: str) -> int:
        if key not in table:
            print(f"warning: {key} missing")
        return table[key]
    """
    new = old.replace('print(f"warning: {key} missing")', 'print(f"missing key {key}")')
    result = check(old, new, "lookup")
    assert result["status"] == "no_difference" and result["weak"], result
    out = io.StringIO()
    cli.report([result], "", out=out)
    assert "printed output differs" in out.getvalue(), out.getvalue()


def test_sweeps_pass_required_keyword_only_arguments():
    from tq.claimcheck.child import edge_sweep_inputs, sweep_inputs
    params = [{"name": "xs", "kind": "pos_or_kw", "spec": {"t": "list", "of": {"t": "float"}}, "default": False},
              {"name": "weights", "kind": "kw", "spec": {"t": "list", "of": {"t": "float"}}, "default": False},
              {"name": "strict", "kind": "kw", "spec": {"t": "bool"}, "default": True}]
    rows = edge_sweep_inputs(params)
    assert rows and all("weights" in row["kwargs"] for row in rows), rows
    assert any(row["args"] == [[float("inf"), float("-inf")]] for row in rows), rows
    simple = [{"name": "x", "kind": "pos_or_kw", "spec": {"t": "float"}, "default": False},
              {"name": "scale", "kind": "kw", "spec": {"t": "float"}, "default": False}]
    rows = sweep_inputs(simple, {})
    assert rows and all("scale" in row["kwargs"] for row in rows), rows


def test_the_edge_sweep_skips_a_parameter_that_times_out_and_has_a_time_limit():
    from types import SimpleNamespace
    from tq.claimcheck import child
    search = child.Search.__new__(child.Search)
    search.job = {"params": [{"name": "n", "kind": "pos_or_kw", "spec": {"t": "int"}, "default": False},
                             {"name": "m", "kind": "pos_or_kw", "spec": {"t": "int"}, "default": False}]}
    search.counts, search.fallback, tried = {"examples": 0}, None, []

    def run_one(call_input):   # 2**63 as n runs into the time limit (a loop bound, say)
        tried.append(call_input["args"])
        slow = call_input["args"][0] == 2 ** 63
        return {"tier": "excluded" if slow else "same", "old": SimpleNamespace(kind="timeout" if slow else "return"),
                "new": SimpleNamespace(kind="return"), "reached": []}

    search.run_one = run_one
    search.budget = {"seconds": 10}
    search.hang_keys = set()
    assert search.edge_sweep() is None
    plain = child.PLAIN["int"]
    assert [args for args in tried if args[1] == plain and args[0] != plain] == [[2 ** 63, plain]], tried
    assert len([args for args in tried if args[0] == plain]) == len(child.EDGE_VALUES["int"]), tried
    tried.clear()
    search.budget = {"seconds": 0.0}
    search.edge_sweep()
    assert len(tried) <= 1, tried


@pytest.fixture
def site_dir():
    """A directory of installed packages that the sandboxed run (user nobody) can read."""
    import shutil
    import tempfile
    path = tempfile.mkdtemp(prefix="claimcheck-site-")

    def add(name, source):
        os.makedirs(os.path.join(path, name), exist_ok=True)
        with open(os.path.join(path, name, "__init__.py"), "w") as handle:
            handle.write(textwrap.dedent(source))
        for root, dirs, files in os.walk(path):
            os.chmod(root, 0o755)
            for f in files:
                os.chmod(os.path.join(root, f), 0o644)
        return path
    yield add
    shutil.rmtree(path, ignore_errors=True)


def test_installed_packages_run_for_real_and_reach_what_stand_ins_cannot(site_dir):
    path = site_dir("fancylib", "def scale(x):\n    return 3 * x + 1\n")
    old = "import fancylib\n\ndef total(xs: list[int]) -> int:\n    return fancylib.scale(sum(xs))\n"
    new = "import fancylib\n\ndef total(xs: list[int]) -> int:\n    return sum(fancylib.scale(x) for x in xs)\n"
    stand_ins = check(old, new, "total")
    assert stand_ins["status"] == "unknown" and "unavailable" in stand_ins["reason"], stand_ins
    real = check(old, new, "total", real_packages=engine.INSTALLED, extra_paths=[path])
    assert real["status"] == "counterexample" and real["tier"] == "A", real
    assert real["packages"]["used"] == ["fancylib"] and real["repro"]["reproduced"], real
    assert "guessed_imports" not in real, real   # no packages installed on a guess: the result has no such field
    assert "installed package(s) the check imported for real: fancylib" in real["repro"]["script"]


def test_a_package_that_cannot_import_in_the_sandbox_gets_a_stand_in(site_dir):
    # It writes a cache file next to itself when imported, which the sandbox refuses (outside its private
    # temporary folder, an import may not write): the run goes on with a stand-in, and an optional import sees
    # the package as missing, as it would be.
    path = site_dir("cachelib", "import os\nopen(os.path.join(os.path.dirname(__file__), 'cache'), 'w').write('x')\n\n"
                                "def get(k):\n    return k\n")
    old = """
    try:
        import cachelib
    except ImportError:
        cachelib = None

    def lookup(key: str) -> str:
        if cachelib is None:
            return key.lower()
        return cachelib.get(key)
    """
    new = old.replace("return key.lower()", "return key.casefold()")
    result = check(old, new, "lookup", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["status"] == "counterexample", result
    assert "cachelib" in result["packages"]["failed"] and result["packages"]["used"] == [], result
    assert "PermissionError" in result["packages"]["failed"]["cachelib"], result


def test_the_projects_own_modules_never_come_from_an_installed_copy(site_dir):
    # A copy of the project installed in site-packages must not stand in for the version under test,
    # even for a module the slice could not see (named at run time).
    path = site_dir("plugins", "def act():\n    return 'installed copy'\n")
    files = {"plugins/__init__.py": "", "plugins/up.py": "def act():\n    return 'repository'\n"}
    old = "import importlib\n\ndef run(name: str) -> str:\n    return importlib.import_module('plugins.' + name).act()\n"
    new = old.replace("return importlib", "module = importlib").replace(".act()\n", "\n    return module.act()\n")
    result = check(old, new, "run", path="app.py", extra=files, real_packages=engine.INSTALLED, extra_paths=[path])
    assert "plugins" not in result["packages"]["used"], result


# -- packages installed on a guess: a counterexample that depends on one is graded at most tier B ---------------------

GUESSED_GPKG = ("the run imported gpkg (installed on a guess at its newest version, since nothing in the repository "
                "names a version; the project's users may run another version)")
USES_GPKG = "import gpkg\n\ndef bump(x: int) -> int:\n    return gpkg.scale(x) + 1\n"


def hand_wheel(folder, name, files, version="1.0"):
    """A pure-Python wheel built by hand, with its RECORD (no network, no build backend)."""
    import zipfile
    dist = name.replace("-", "_")
    info = f"{dist}-{version}.dist-info"
    files = {**files, f"{info}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n",
             f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: hand\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    with zipfile.ZipFile(os.path.join(folder, f"{dist}-{version}-py3-none-any.whl"), "w") as archive:
        for path, text in files.items():
            archive.writestr(path, text)
        archive.writestr(f"{info}/RECORD", "".join(f"{path},,\n" for path in files) + f"{info}/RECORD,,\n")


@pytest.fixture(scope="module")
def guess_sites():
    """Folders that pip --target filled from wheels built here (pip --no-index --find-links), readable by the sandbox's
    unprivileged user.  "site", as the study's runner fills it: what the repository declares (dpkg, which uses gpkg when
    it is there), then the guess (gpkg) with a second pip call into the same folder.  "namespace": one pip call put
    there two distributions whose modules share the namespace package nsp."""
    import shutil
    import tempfile
    root = tempfile.mkdtemp(prefix="claimcheck-guess-")
    wheels = os.path.join(root, "wheels")
    os.makedirs(wheels)
    hand_wheel(wheels, "gpkg", {"gpkg/__init__.py": "def scale(x):\n    return 2 * x\n"})
    hand_wheel(wheels, "dpkg", {"dpkg/__init__.py": "try:\n    import gpkg\nexcept ImportError:\n    gpkg = None\n\n\n"
                                                    "def scale(x):\n    return gpkg.scale(x) if gpkg else x\n"})
    hand_wheel(wheels, "ns-declared", {"nsp/declared_part/__init__.py": "def scale(x):\n    return 3 * x\n"})
    hand_wheel(wheels, "ns-guessed", {"nsp/guessed_part/__init__.py": "def scale(x):\n    return 5 * x\n"})

    def pip(target, *names):
        subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-index",
                        "--find-links", wheels, "--target", target, *names], check=True, capture_output=True)

    site, namespace = os.path.join(root, "site"), os.path.join(root, "namespace")
    pip(site, "dpkg")
    pip(site, "gpkg")
    pip(namespace, "ns-declared", "ns-guessed")
    for top, _, files in os.walk(root):
        os.chmod(top, 0o755)
        for name in files:
            os.chmod(os.path.join(top, name), 0o644)
    yield {"site": site, "namespace": namespace}
    shutil.rmtree(root, ignore_errors=True)


def check_guessed(old, new, folder, projects, name="bump"):
    """check() with the packages of `folder` imported for real, `projects` of them installed on a guess."""
    return check(old, new, name, real_packages=engine.INSTALLED, extra_paths=[folder],
                 guessed=engine.guessed_table([folder], projects))


def test_a_counterexample_whose_run_imported_a_package_installed_on_a_guess_is_tier_b(guess_sites):
    site = guess_sites["site"]
    table = engine.guessed_table([site], {"gpkg": ["gpkg"]})
    assert table == {"files": {os.path.realpath(site): {"gpkg": ["gpkg/__init__.py"]}}, "missing": []}, table
    result = check_guessed(USES_GPKG, USES_GPKG.replace("+ 1", "+ 2"), site, {"gpkg": ["gpkg"]})
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["caveats"] == [GUESSED_GPKG] and result["guessed_imports"] == {"gpkg": ["gpkg"]}, result
    assert result["repro"]["reproduced"] and [run["guessed_imports"] for run in result["repro"]["runs"]] == [
        {"gpkg": ["gpkg"]}] * 2, result
    # The same package declared, not guessed (the guess installed another project): tier A.
    declared = check_guessed(USES_GPKG, USES_GPKG.replace("+ 1", "+ 2"), site, {"ns-guessed": ["nsp"]})
    assert declared["tier"] == "A" and declared["caveats"] == [] and declared["guessed_imports"] == {}, declared


def test_a_package_installed_on_a_guess_that_only_a_declared_package_imports_still_caps_the_tier(guess_sites):
    old = "import dpkg\n\ndef bump(x: int) -> int:\n    return dpkg.scale(x) + 1\n"
    result = check_guessed(old, old.replace("+ 1", "+ 2"), guess_sites["site"], {"gpkg": ["gpkg"]})
    assert result["packages"]["used"] == ["dpkg"], result      # the code imports the declared package only
    assert result["tier"] == "B" and result["caveats"] == [GUESSED_GPKG], result
    assert result["guessed_imports"] == {"gpkg": ["gpkg"]}, result


def test_a_namespace_package_shared_with_a_declared_project_caps_only_when_the_guessed_part_loaded(guess_sites):
    # nsp/ holds a module of each distribution; only the files the guessed one installed count.
    folder = guess_sites["namespace"]
    table = engine.guessed_table([folder], {"ns-guessed": ["nsp"]})
    assert table["files"] == {os.path.realpath(folder): {"ns-guessed": ["nsp/guessed_part/__init__.py"]}}, table
    source = "import nsp.{0}\n\ndef bump(x: int) -> int:\n    return nsp.{0}.scale(x) + {1}\n"
    declared = check_guessed(source.format("declared_part", 1), source.format("declared_part", 2), folder,
                             {"ns-guessed": ["nsp"]})
    assert declared["tier"] == "A" and declared["guessed_imports"] == {}, declared
    guessed = check_guessed(source.format("guessed_part", 1), source.format("guessed_part", 2), folder,
                            {"ns-guessed": ["nsp"]})
    assert guessed["tier"] == "B" and guessed["guessed_imports"] == {"ns-guessed": ["nsp.guessed_part"]}, guessed
    assert guessed["caveats"][0].startswith("the run imported ns-guessed's nsp.guessed_part (installed on a guess"), guessed


def test_a_run_that_never_imports_the_package_installed_on_a_guess_keeps_tier_a(guess_sites):
    old = "def bump(x: int) -> int:\n    return x + 1\n"
    result = check_guessed(old, old.replace("+ 1", "+ 2"), guess_sites["site"], {"gpkg": ["gpkg"]})
    assert result["tier"] == "A" and result["caveats"] == [] and result["guessed_imports"] == {}, result
    assert [run["guessed_imports"] for run in result["repro"]["runs"]] == [{}, {}], result


def test_a_confirmation_run_that_imported_a_package_installed_on_a_guess_caps_the_tier(guess_sites, monkeypatch):
    # The search's own list is emptied here, so that only what the repro script's runs loaded can cap the tier.
    real = engine.sandbox.run_job

    def search(job, *args, **kwargs):
        result = real(job, *args, **kwargs)
        assert result["guessed_imports"] == {"gpkg": ["gpkg"]}, result
        result["guessed_imports"] = {}
        return result

    monkeypatch.setattr(engine.sandbox, "run_job", search)
    result = check_guessed(USES_GPKG, USES_GPKG.replace("+ 1", "+ 2"), guess_sites["site"], {"gpkg": ["gpkg"]})
    assert result["tier"] == "B" and result["caveats"] == [GUESSED_GPKG], result
    assert result["guessed_imports"] == {"gpkg": ["gpkg"]}, result


def test_no_difference_on_a_package_installed_on_a_guess_keeps_its_verdict_with_a_note(guess_sites):
    import io
    from tq.claimcheck import cli
    new = "import gpkg\n\ndef bump(x: int) -> int:\n    doubled = gpkg.scale(x)\n    return doubled + 1\n"
    result = check_guessed(USES_GPKG, new, guess_sites["site"], {"gpkg": ["gpkg"]})
    assert result["status"] == "no_difference" and "tier" not in result, result
    assert result["guessed_imports"] == {"gpkg": ["gpkg"]}, result
    assert result["guessed_note"] == ("the run imported gpkg (installed on a guess at its newest version, since nothing in "
                                      "the repository names a version; the project's users may run another version, on "
                                      "which the old and the new code may differ where they did not here)"), result
    out = io.StringIO()
    cli.report([result], "refactor", out=out)
    assert f"  note: {result['guessed_note']}" in out.getvalue(), out.getvalue()
    comment = cli.markdown_report([result], "refactor")
    assert "no difference found" in comment and f"; note: {result['guessed_note']})" in comment, comment


def test_the_cli_reads_the_guessed_projects_and_makes_their_table_once(guess_sites, tmp_path, monkeypatch, capsys):
    from tq.claimcheck import cli
    repo = tmp_path / "repo"
    repo.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                                     *a], capture_output=True, check=True)
    git("init", "-q")
    (repo / "m.py").write_text(USES_GPKG)
    (repo / "n.py").write_text("def same(x: int) -> int:\n    return x\n")
    git("add", ".")
    git("commit", "-qm", "one")
    (repo / "m.py").write_text(USES_GPKG.replace("+ 1", "+ 2"))
    (repo / "n.py").write_text("def same(x: int) -> int:\n    y = x\n    return y\n")
    git("commit", "-qam", "refactor: no behavior change")
    guessed = tmp_path / "guessed.json"     # as the GitHub Action writes it, plus a project no folder holds
    guessed.write_text(json.dumps({"projects": {"gpkg": ["gpkg"], "absent-cc": ["absent_cc"]}}))
    tables, real = [], cli.engine.guessed_table
    monkeypatch.setattr(cli.engine, "guessed_table", lambda *args: tables.append(args) or real(*args))
    argv = ["--repo", str(repo), "--packages", "installed", "--package-path", guess_sites["site"], "--examples", "100",
            "--seconds", "4", "--json", str(tmp_path / "results.json"), "--markdown", str(tmp_path / "comment.md"),
            "--repro-dir", str(tmp_path / "repro")]
    assert cli.main(argv + ["--guessed", str(guessed)]) == 0      # tier B does not fail the check by default
    assert len(tables) == 1 and tables[0][0] == [os.path.realpath(guess_sites["site"])], tables
    results = {r["qualname"]: r for r in json.loads((tmp_path / "results.json").read_text())["results"]}
    assert results["bump"]["tier"] == "B" and results["bump"]["guessed_imports"] == {"gpkg": ["gpkg"]}, results
    assert results["same"]["status"] == "no_difference" and results["same"]["guessed_imports"] == {}, results
    assert "guessed_note" not in results["same"], results
    comment = (tmp_path / "comment.md").read_text()
    assert "is contradicted" not in comment and f"tier B: {GUESSED_GPKG}" in comment, comment
    printed = capsys.readouterr()
    assert f"caveat: {GUESSED_GPKG}" in printed.out, printed.out
    assert "no --package-path folder holds: absent-cc" in printed.err, printed.err
    # Without --guessed the same check knows of no guess: tier A, and the results have no such field.
    assert cli.main(argv) == 1
    results = {r["qualname"]: r for r in json.loads((tmp_path / "results.json").read_text())["results"]}
    assert results["bump"]["tier"] == "A" and "guessed_imports" not in results["bump"], results
    for text in ("[1]", "{\"projects\": {\"gpkg\": \"gpkg\"}}", "not json"):   # an invalid file: exit 2, nothing checked
        guessed.write_text(text)
        with pytest.raises(SystemExit) as stop:
            cli.main(["--repo", str(repo), "--no-sandbox", "--guessed", str(guessed)])
        assert stop.value.code == 2, text


def test_the_guessed_table_takes_module_files_from_each_guessed_distributions_record(tmp_path):
    from tq.claimcheck import guessed
    site = tmp_path / "site"
    files = {"alpha/__init__.py": "", "alpha/core.py": "", "alpha/data.json": "{}", "shared/__init__.py": "",
             "beta/__init__.py": "", "gamma_x/__init__.py": "", "gamma_x/sub/mod.py": ""}
    for path, text in files.items():
        (site / path).parent.mkdir(parents=True, exist_ok=True)
        (site / path).write_text(text)
    records = {"alpha-1.0.dist-info": ["alpha/__init__.py", "alpha/core.py", "alpha/__pycache__/core.cpython-313.pyc",
                                       "alpha/data.json", "shared/__init__.py", "../outside.py", "alpha-1.0.dist-info/RECORD"],
               "beta-2.0.dist-info": ["beta/__init__.py", "shared/__init__.py", "beta-2.0.dist-info/RECORD"],
               "gamma_x-1.0.dist-info": None}       # no RECORD: the files under its top-level module count
    for info, listed in records.items():
        (site / info).mkdir()
        if listed is not None:
            (site / info / "RECORD").write_text("".join(f"{path},,\n" for path in listed))
    table = guessed.table([str(site), str(tmp_path / "gone")], {"alpha": ["alpha", "shared"], "Gamma.X": ["gamma_x"],
                                                               "missing-cc": ["missing_cc"]})
    # shared/__init__.py is beta's too (declared, installed first): it is left out of alpha's files, as are the
    # cached bytecode, the data file and a path outside the folder.
    real = os.path.realpath(site)
    assert table == {"files": {real: {"alpha": ["alpha/__init__.py", "alpha/core.py"],
                                      "gamma-x": ["gamma_x/__init__.py", "gamma_x/sub/mod.py"]}},
                     "missing": ["missing-cc"]}, table
    loaded = {"alpha": f"{real}/alpha/__init__.py", "alpha.core": f"{real}/alpha/core.py", "shared": f"{real}/shared/__init__.py",
              "beta": f"{real}/beta/__init__.py", "gamma_x.sub.mod": f"{real}/gamma_x/sub/mod.py"}
    found = guessed.attribute(loaded, table)
    assert found == {"alpha": ["alpha"], "gamma-x": ["gamma_x.sub.mod"]}, found
    assert guessed.merge(found, {"alpha": ["alpha.core"], "delta": ["delta"]}) == {
        "alpha": ["alpha"], "delta": ["delta"], "gamma-x": ["gamma_x.sub.mod"]}
    assert guessed.caveat({"polars": ["polars"]}) == (
        "the run imported polars (installed on a guess at its newest version, since nothing in the repository names a "
        "version; the project's users may run another version)")
    assert guessed.caveat({"polars": ["polars"], "pyyaml": ["yaml"]}).startswith(
        "the run imported polars and pyyaml's yaml (installed on a guess at their newest versions, since nothing")
    assert guessed.names({f"p{i}": [f"p{i}"] for i in range(6)}) == "p0, p1, p2, p3 and 2 more"


def test_the_snapshot_lists_modules_by_their_files_without_running_their_code(tmp_path, monkeypatch):
    import importlib.machinery
    import types
    from tq.claimcheck import runtime
    site = tmp_path / "site"
    (site / "snap_pkg").mkdir(parents=True)
    (site / "snap_pkg" / "__init__.py").write_text("")
    (site / "snap_spec.py").write_text("")
    calls = []

    def module(name, **namespace):
        made = types.ModuleType(name)
        made.__dict__.update(namespace)
        monkeypatch.setitem(sys.modules, name, made)
        return made

    module("cc_snap_pkg", __file__=str(site / "snap_pkg" / "__init__.py"),
           __getattr__=lambda attribute: calls.append(attribute))
    module("cc_snap_namespace", __file__=None, __spec__=importlib.machinery.ModuleSpec("cc_snap_namespace", None))
    module("cc_snap_spec", __spec__=importlib.machinery.ModuleSpec("cc_snap_spec", None, origin=str(site / "snap_spec.py")))
    module("cc_snap_code", __file__="pkg/mod.py")          # the code under test: a path inside the repository
    module("cc_snap_elsewhere", __file__=str(tmp_path / "other.py"))
    monkeypatch.setitem(sys.modules, "cc_snap_stub", Stub("cc_snap_stub"))

    class Odd(types.ModuleType):
        @property
        def __file__(self):
            calls.append("property")
            return str(site / "snap_pkg" / "__init__.py")

    odd = Odd("cc_snap_odd")
    monkeypatch.setitem(sys.modules, "cc_snap_odd", odd)
    found = runtime.module_files([str(site)])
    assert found == {"cc_snap_pkg": os.path.realpath(site / "snap_pkg" / "__init__.py"),
                     "cc_snap_spec": os.path.realpath(site / "snap_spec.py")}, found
    assert calls == [] and runtime.module_files([]) == {}


def test_the_snapshot_asks_no_stand_in_anything_and_loads_no_lazy_module(tmp_path, monkeypatch):
    # An object built from usage (StandIn) or a class made from a stub is no package's module, even put in sys.modules
    # with a __file__ in a package folder: never counted, and never asked anything (isinstance would ask a StandIn for
    # its __class__, a method of its own that notes the use).  A module that importlib.util.LazyLoader has not loaded
    # yet counts by its file, and the snapshot does not load it (reading an attribute through it would).
    import importlib.util
    import types
    from tq.claimcheck import runtime
    site = tmp_path / "site"
    (site / "cc_lazy").mkdir(parents=True)
    file = site / "cc_lazy" / "__init__.py"
    file.write_text("import sys\nsys.modules['cc_snap_lazy_ran'] = True\n")
    monkeypatch.setitem(sys.modules, "cc_snap_stand_in", runtime.StandIn(__file__=str(file)))
    monkeypatch.setitem(sys.modules, "cc_snap_stub_class", types.new_class("Made", (Stub("cc_snap_missing.Base"),)))
    spec = importlib.util.spec_from_file_location("cc_snap_lazy", str(file))
    spec.loader = importlib.util.LazyLoader(spec.loader)
    lazy = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "cc_snap_lazy", lazy)
    spec.loader.exec_module(lazy)
    uses, misses = len(runtime.USES), len(runtime.MISSES)
    runtime.RECORDING[0] += 1   # as while code under test runs, when a StandIn notes each use
    try:
        found = runtime.module_files([str(site)])
    finally:
        runtime.RECORDING[0] -= 1
    noted = runtime.USES[uses:], runtime.MISSES[misses:]
    del runtime.USES[uses:], runtime.MISSES[misses:]
    monkeypatch.delitem(sys.modules, "cc_snap_lazy_ran", raising=False)
    assert found == {"cc_snap_lazy": os.path.realpath(file)}, found
    assert noted == ([], []), noted
    assert object.__getattribute__(lazy, "__class__") is not types.ModuleType, "the snapshot loaded the lazy module"


def test_a_check_that_cannot_tell_what_its_runs_imported_caps_the_tier_too(monkeypatch):
    job = {"guessed": {"files": {"/site": {"p": ["p/__init__.py", "p/sub.py"]}}}, "sys_path": ["/site"]}
    imports, why = engine.guessed_imports(job, {"status": "counterexample"}, [{"ran": True, "guessed_imports": {}}])
    assert imports == {} and why == "the search did not list the modules it imported"
    imports, why = engine.guessed_imports(job, {"status": "counterexample", "guessed_imports": {"p": ["p.sub"]}},
                                          [{"ran": True, "guessed_imports": {"p": ["p"]}},
                                           {"ran": True, "guessed_imports_error": "could not list them"}])
    assert imports == {"p": ["p"]} and why == "could not list them"
    tier, caveats, _ = engine.grade({"class": "value", "difference": "strong"}, "declared", guessed_unknown=True)
    assert tier == "B" and caveats == [engine.GUESSED_UNKNOWN], caveats
    # A repro run lists the modules it loaded; the engine names the guessed ones and keeps no paths.
    runs = iter([{"ran": True, "tier": "strong", "modules": {"p.sub": "/site/p/sub.py", "q": "/site/q.py"}},
                 {"ran": True, "tier": "strong", "modules": None}, {"ran": False, "reason": "timed out"}])
    monkeypatch.setattr(engine.sandbox, "run_script", lambda *args, **kwargs: next(runs))
    first, second, third = (engine.run_script(job, "script", True) for _ in range(3))
    assert first == {"ran": True, "tier": "strong", "guessed_imports": {"p": ["p.sub"]}}, first
    assert second["guessed_imports_error"] == "the run could not list the modules it imported" and "modules" not in second
    assert "guessed_imports" not in third and "guessed_imports_error" not in third, third
    assert engine.run_record(first)["guessed_imports"] == {"p": ["p.sub"]}
    assert engine.run_record(second)["guessed_imports_error"] == second["guessed_imports_error"]


def test_a_slow_first_import_has_its_own_time_limit(tmp_path, monkeypatch):
    # Importing a package for the first time can take seconds; that time is not the function's,
    # so the call's timer is paused.  An import that never finishes still ends, as a stand-in.
    from tq.claimcheck import runtime
    for name, body in (("slowlib", "import time\ntime.sleep(0.6)\nVALUE = 7\n"), ("stucklib", "import time\ntime.sleep(20)\n"),
                       ("namedlib", "import time\ntime.sleep(0.6)\nVALUE = 8\n")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "__init__.py").write_text(body)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(runtime, "IMPORT_SECONDS", 1.2)
    monkeypatch.setattr(runtime, "PACKAGE_USED", set())
    monkeypatch.setattr(runtime, "PACKAGE_FAILED", {})
    world = runtime.World({"modules": {}}, "imports")
    try:
        with runtime.timeout(0.3):
            assert world.import_real("slowlib").VALUE == 7
        with runtime.timeout(0.3):
            assert world.import_real("stucklib") is None
        assert runtime.PACKAGE_USED == {"slowlib"} and "longer than 1s" in runtime.PACKAGE_FAILED["stucklib"]
        assert "stucklib" not in sys.modules
        # A package the caller names as real (the repro script names the ones the check used) is
        # protected the same way.
        named = runtime.World({"modules": {}}, "named", real_packages=["namedlib"])
        with runtime.timeout(0.3):
            assert named.import_real("namedlib").VALUE == 8
    finally:
        for name in ("slowlib", "stucklib", "namedlib", world.prefix, "_cc_named_"):
            sys.modules.pop(name, None)


def test_every_first_import_of_a_module_is_protected_and_a_failing_one_gets_a_stand_in(tmp_path, monkeypatch):
    # import a.b.c and from a.b import c import modules for the first time as much as import a does: the
    # call's timer is paused, what they print goes nowhere, they cannot change a version's decimal
    # context, and one that fails for a reason other than not existing (a framework's "apps are not
    # loaded yet") gets a stand-in instead of counting as the code's own exception.
    import contextlib
    import decimal
    import io
    from tq.claimcheck import runtime
    package = tmp_path / "appkit"
    package.mkdir()
    (package / "__init__.py").write_text("__all__ = ['NotReady', 'starred']\n\n\nclass NotReady(Exception):\n    pass\n\n"
                                         "print('appkit loaded')\n")
    (package / "starred.py").write_text("print('starred imported')\nVALUE = 4\n")
    (package / "models.py").write_text("from appkit import NotReady\n\nraise NotReady('apps are not loaded yet')\n")
    (package / "heavy.py").write_text("import time\n\ntime.sleep(0.6)\nVALUE = 2\n")
    (package / "precise.py").write_text("import decimal, warnings\n\ndecimal.getcontext().prec = 5\n"
                                        "warnings.warn('precise imported')\nVALUE = 3\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setattr(runtime, "PACKAGES", {"installed": True, "repo": frozenset()})
    monkeypatch.setattr(runtime, "PACKAGE_USED", set())
    monkeypatch.setattr(runtime, "PACKAGE_FAILED", {})
    monkeypatch.setattr(runtime, "_PACKAGE_FOUND", {})
    world = runtime.World({"modules": {}}, "modules")
    printed = io.StringIO()
    try:
        with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
            assert world.import_real("appkit.models") is None
            assert "NotReady: apps are not loaded yet" in runtime.PACKAGE_FAILED["appkit.models"], runtime.PACKAGE_FAILED
            assert "appkit" not in runtime.PACKAGE_FAILED and world.is_real("appkit")
            assert world.import_real("appkit", ("models",)) is None          # from appkit import models
            assert world.import_real("appkit", ("NotReady",)).NotReady       # an attribute, not a module
            with pytest.raises(ModuleNotFoundError):                         # no such module: as anywhere
                world.import_real("appkit.missing")
            with runtime.timeout(0.3):
                world.import_real("appkit.heavy")
            assert sys.modules["appkit.heavy"].VALUE == 2
            world.enter(world.import_real, "appkit", ("precise",))
            assert sys.modules["appkit.precise"].VALUE == 3
            world.import_real("appkit", ("*",))                               # from appkit import *
            assert sys.modules["appkit.starred"].VALUE == 4
            assert world.enter(lambda: decimal.getcontext().prec) == 28
        assert printed.getvalue() == "", printed.getvalue()
    finally:
        for name in [n for n in list(sys.modules) if n == "appkit" or n.startswith("appkit.")] + [world.prefix]:
            sys.modules.pop(name, None)


SETTINGSLIB = """
class ImproperlyConfigured(Exception):
    pass


def setting(name):
    raise ImproperlyConfigured(f"Requested setting {name}, but settings are not configured.")
"""


def test_an_exception_from_inside_an_installed_package_carries_a_caveat(site_dir):
    # A framework that needs settings raises inside itself when the sandbox has none: a version that
    # stops reaching that code is not shown to contradict the claim without a caveat.  An exception the
    # code under test raises itself, even of the package's class, is the code's own.
    path = site_dir("settingslib", SETTINGSLIB)
    old = """
    import settingslib


    def label(name: str) -> str:
        if name == "debug":
            return settingslib.setting("DEBUG_LABEL")
        return name.upper()
    """
    new = "import settingslib\n\n\ndef label(name: str) -> str:\n    return name.upper()\n"
    result = check(old, new, "label", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("inside the installed package settingslib" in c for c in result["caveats"]), result
    assert result["counterexample"]["old"]["raised_in_package"] == "settingslib", result
    own = old.replace('return settingslib.setting("DEBUG_LABEL")', 'raise settingslib.ImproperlyConfigured("no debug label")')
    result = check(own, new, "label", real_packages=engine.INSTALLED, extra_paths=[path])
    # the changed function's own check on a declared argument, dropped: tier A (engine.rejection_caveat)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "raised_in_package" not in result["counterexample"]["old"], result
    assert result["caveats"] == [], result


def test_a_statement_that_fails_inside_an_installed_package_is_not_a_load_failure(site_dir):
    # A module-level call into a framework that needs settings fails in the sandbox; with settings it
    # would not.  The statement's names become stand-ins instead of "the new version fails to load".
    path = site_dir("settingslib", SETTINGSLIB)
    old = "import settingslib\n\n\ndef label(name: str) -> str:\n    return name.upper()\n"
    new = """
    import settingslib

    DEFAULT = settingslib.setting("DEFAULT_LABEL")


    def label(name: str) -> str:
        return (name or DEFAULT).upper()
    """
    result = check(old, new, "label", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["status"] != "counterexample", result
    failed = result["load"]["new"]["failed"]
    assert failed and not failed[0]["genuine"] and "ImproperlyConfigured" in failed[0]["error"], result


def test_a_package_imported_inside_the_function_is_listed_for_the_repro(site_dir):
    # The packages a repro script imports for real are those the whole check used, including one the
    # function imports only when it is called.
    path = site_dir("lazylib", "def scale(x):\n    return 3 * x + 1\n")
    old = "def total(xs: list[int]) -> int:\n    import lazylib\n    return lazylib.scale(sum(xs))\n"
    new = "def total(xs: list[int]) -> int:\n    import lazylib\n    return sum(lazylib.scale(x) for x in xs)\n"
    result = check(old, new, "total", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["status"] == "counterexample" and result["packages"]["used"] == ["lazylib"], result
    assert result["repro"]["reproduced"] and '["lazylib"]' in result["repro"]["script"], result["repro"]
    assert "cc.runtime._import_first(name)" in result["repro"]["script"]


def test_a_monorepo_package_is_never_imported_from_an_installed_copy():
    tree = DictTree({"libs/common/common/__init__.py": "", "libs/common/common/text.py": "def f():\n    return 1\n",
                     "libs/common/setup.py": "", "services/api/app.py": "from common import text\n"})
    names = engine.repo_top_names(tree, "services/api/app.py")
    assert "common" in names, names


def test_installed_packages_are_the_default_only_where_the_sandbox_isolates_them():
    # Compiled code in a package is beyond the audit hook, so by default packages run for real only where
    # the operating-system layers that hold against it are in force: the unprivileged user, the private network,
    # the private folders with their memory cgroup, and Landlock.
    from tq.claimcheck import cli
    full = {"uid": sandbox.NOBODY, "network": "isolated", "no_new_privs": True, "private_tmp": True, "landlock": True,
            "memory_cgroup": True}
    weak = {"uid": 1000, "network": "shared", "no_new_privs": True}
    assert cli.package_mode("auto", layers=full) == ("installed", "")
    for layer in ("private_tmp", "landlock", "memory_cgroup"):   # root, but a host without one of them
        assert cli.package_mode("auto", layers={**full, layer: False})[0] == "stand-ins", layer
        assert cli.isolation_level(True, {**full, layer: False}) == "audit-hook", layer
    mode, note = cli.package_mode("auto", layers=weak)
    assert mode == "stand-ins" and "--packages installed" in note, note
    mode, note = cli.package_mode("installed", layers=weak)
    assert mode == "installed" and "warning" in note, note
    assert cli.package_mode("stand-ins", layers=full) == ("stand-ins", "")
    assert cli.package_mode("auto", sandboxed=False, layers=weak) == ("installed", "")


# -- what an import may do in the sandbox, and what the code under test may not ----------------------

@pytest.fixture(scope="module")
def private_tmp():
    """The sandbox's private temporary folder, where this host gives it one (root, a mount namespace).  The tests
    that use it are marked `root`."""
    report = sandbox.isolation()
    if not report.get("private_tmp"):
        pytest.skip(f"the sandbox has no private temporary folder here: {report.get('private_tmp_off')}")
    return report


@pytest.fixture(scope="module")
def native_layers():
    """The sandbox's unprivileged user and private network, where this host gives them (root): only there may the
    code call native code itself (child.NATIVE).  The tests that use it are marked `root`."""
    from tq.claimcheck import cli
    report = sandbox.isolation()
    if not cli.isolated(report):
        pytest.skip(f"the sandbox has no unprivileged user and private network here: {report}")
    return report


def sandboxed(script, keep=(), hook=True, drop=True):
    """The last line a sandboxed Python process prints, read as JSON.  With `hook`, the process has the checker's
    audit hook, set up as the search's process sets it up (child.main)."""
    prelude = "import json, os, sys, tempfile\n"
    if hook:
        prelude += (f"sys.path.insert(0, {sandbox.ROOT!r})\nfrom tq.claimcheck import child\n"
                    "if child.PRIVATE:\n    tempfile.gettempdir()\nsys.addaudithook(child.audit)\n")
    out, code = sandbox.run(["-c", prelude + textwrap.dedent(script)], b"", 60, keep=keep, drop=drop)
    assert out is not None and code == 0, (out, code)
    return json.loads(out.decode().strip().splitlines()[-1])


@pytest.mark.root
def test_code_may_call_a_c_library_through_ctypes_in_the_sandbox(native_layers):
    # The audit hook refused ctypes, which kept PyTorch, the packages built on it, ray and pycryptodome from being
    # imported.  Where the unprivileged user and private network are in force, installed packages run native code
    # through their extension modules anyway, so refusing it there protected nothing the operating-system layers
    # do not.
    old = """
    import ctypes

    def magnitude(n: int) -> int:
        return abs(n % 1000 - 500)
    """
    new = """
    import ctypes

    def magnitude(n: int) -> int:
        return ctypes.CDLL(None).abs(n % 1000 - 500) + (n % 1000 == 7)
    """
    result = check(old, new, "magnitude")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    same = check(old, new.replace(" + (n % 1000 == 7)", ""), "magnitude")
    assert same["status"] == "no_difference" and same["counts"]["excluded"] == 0, same


def test_without_the_unprivileged_user_and_private_network_the_code_may_not_call_ctypes():
    # There the audit hook is all that stands between the code and the host (installed packages are stand-ins there
    # too), so ctypes stays refused.  As root, drop=False gives the hook without those layers, as a run without root.
    seen = sandboxed("""
        try:
            import ctypes
            ctypes.CDLL(None).abs(-3)
            out = "called"
        except PermissionError as error:
            out = "refused" if "checker's sandbox" in str(error) else "denied"
        print(json.dumps({"ctypes": out, "native": child.NATIVE}))
        """, drop=os.getuid() != 0)
    assert seen == {"ctypes": "refused", "native": False}, seen


def test_a_package_may_set_environment_variables_while_it_is_imported_and_a_call_may_not(site_dir):
    # jax and mlx set environment variables when they are imported (os.putenv), which the hook refused, so they
    # could not be imported.  An import may now; the code under test, called, still may not.
    path = site_dir("envlib", """
        import os
        os.environ.setdefault("ENVLIB_MODE", "fast")
        os.environ["ENVLIB_SCRATCH"] = "1"
        del os.environ["ENVLIB_SCRATCH"]

        def mode():
            return os.environ["ENVLIB_MODE"]

        def remember(x):
            os.environ["ENVLIB_LAST"] = str(x)
            return x
        """)
    old = "import envlib\n\ndef label(x: int) -> str:\n    return envlib.mode() + str(x)\n"
    result = check(old, old.replace("str(x)", "str(abs(x))"), "label", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["packages"]["used"] == ["envlib"] and result["packages"]["failed"] == {}, result
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    old = "import envlib\n\ndef keep(x: int) -> int:\n    return envlib.remember(x)\n"
    new = old.replace("return envlib.remember(x)", "value = envlib.remember(x)\n    return value")
    result = check(old, new, "keep", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["status"] == "unknown" and "os.putenv" in result["reason"], result
    assert result["counts"]["excluded"] == result["excluded"]["sandbox"] > 0, result


def test_a_package_may_map_memory_while_it_is_imported_and_a_call_may_not(site_dir):
    # polars maps anonymous memory when it is imported (to check the processor), which the hook refused.
    path = site_dir("maplib", """
        import mmap

        def attempt(make):
            try:
                with make():
                    return "mapped"
            except PermissionError as error:
                return "refused" if "checker's sandbox" in str(error) else "denied"

        def own_file():
            with open(__file__, "rb") as handle:
                return mmap.mmap(handle.fileno(), 0, access=mmap.ACCESS_READ)

        AT_IMPORT = {"anonymous": attempt(lambda: mmap.mmap(-1, 4096)), "file, read": attempt(own_file)}

        def later():
            return {"anonymous": attempt(lambda: mmap.mmap(-1, 4096)), "file, read": attempt(own_file)}
        """)
    at_import, later = sandboxed(f"sys.path.insert(0, {path!r})\nimport maplib\nprint(json.dumps([maplib.AT_IMPORT, maplib.later()]))",
                                 keep=[path])
    assert set(at_import.values()) == {"mapped"} and set(later.values()) == {"refused"}, (at_import, later)


@pytest.mark.root
def test_a_package_may_write_in_the_private_temporary_folder_while_it_is_imported(site_dir, private_tmp):
    # matplotlib needs a writable configuration folder, polars a usable temporary folder, and datasets writes a
    # cache when it is imported: none of them could be imported in the sandbox, where no file could be written.
    path = site_dir("warmlib", """
        import os, tempfile
        CACHE = os.path.join(tempfile.gettempdir(), "warmlib", "factor.txt")
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE + ".part", "w") as handle:
            handle.write("3")
        os.replace(CACHE + ".part", CACHE)
        os.makedirs(os.path.join(tempfile.gettempdir(), ".cache", "warmlib"), exist_ok=True)

        def factor():
            with open(CACHE) as handle:
                return int(handle.read())
        """)
    old = "import warmlib\n\ndef scaled(x: int) -> int:\n    return warmlib.factor() * x\n"
    result = check(old, old.replace("* x", "* x + (x == 7)"), "scaled", real_packages=engine.INSTALLED, extra_paths=[path])
    assert result["packages"]["used"] == ["warmlib"] and result["packages"]["failed"] == {}, result
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result


@pytest.mark.root
def test_an_import_may_write_only_inside_the_private_folders_and_a_call_nowhere(site_dir, private_tmp):
    path = site_dir("writer", """
        import os, tempfile

        def attempt(action):
            try:
                action()
                return "wrote"
            except PermissionError as error:
                return "refused" if "checker's sandbox" in str(error) else "denied"
            except OSError as error:
                return f"errno {error.errno}"

        def fill(folder, name, size):
            with open(os.path.join(folder, name), "wb") as handle:
                handle.write(bytes(size))

        TMP = tempfile.gettempdir()
        AT_IMPORT = {
            "tmp": attempt(lambda: open(os.path.join(TMP, "a"), "w").close()),
            "cache": attempt(lambda: (os.makedirs(os.path.join(TMP, ".cache"), exist_ok=True),
                                      open(os.path.join(TMP, ".cache", "b"), "w").close())),
            "shm": attempt(lambda: open("/dev/shm/c", "w").close()),
            "mkdir": attempt(lambda: os.mkdir(os.path.join(TMP, "d"))),
            "rename": attempt(lambda: os.rename(os.path.join(TMP, "d"), os.path.join(TMP, "e"))),
            "rmdir": attempt(lambda: os.rmdir(os.path.join(TMP, "e"))),
            "out of tmp": attempt(lambda: open(os.path.join(TMP, "..", "claimcheck-escape"), "w").close()),
            "rename out": attempt(lambda: os.rename(os.path.join(TMP, "a"), "/claimcheck-escape")),
            "beside itself": attempt(lambda: open(os.path.join(os.path.dirname(__file__), "c"), "w").close()),
            "relative": attempt(lambda: open("claimcheck-relative", "w").close()),
            "symlink": attempt(lambda: os.symlink("/etc/passwd", os.path.join(TMP, "s"))),
            "link": attempt(lambda: os.link(os.path.join(TMP, "a"), os.path.join(TMP, "l"))),
            "chown": attempt(lambda: os.chown(os.path.join(TMP, "a"), -1, -1)),
            # The caps: one file of more than 64 MiB, then 64 MiB in all, the private folders together.
            "one big file": attempt(lambda: fill(TMP, "big", (64 << 20) + 1)),
            "clear": attempt(lambda: os.remove(os.path.join(TMP, "big"))),
            "first half": attempt(lambda: fill(TMP, "f", 40 << 20)),
            "second half": attempt(lambda: fill("/dev/shm", "g", 40 << 20)),
        }

        def later():
            return {"tmp": attempt(lambda: open(os.path.join(TMP, "h"), "w").close()),
                    "mkdir": attempt(lambda: os.mkdir(os.path.join(TMP, "i"))),
                    "remove": attempt(lambda: os.remove(os.path.join(TMP, "a"))),
                    "putenv": attempt(lambda: os.environ.__setitem__("WRITER", "1"))}
        """)
    at_import, later = sandboxed(f"sys.path.insert(0, {path!r})\nimport writer\nprint(json.dumps([writer.AT_IMPORT, writer.later()]))",
                                 keep=[path])
    wrote = {"tmp", "cache", "shm", "mkdir", "rename", "rmdir", "clear", "first half"}
    assert {k for k, v in at_import.items() if v == "wrote"} == wrote, at_import
    assert at_import["one big file"] in ("errno 27", "errno 28") and at_import["second half"] == "errno 28", at_import
    assert {v for k, v in at_import.items() if k not in wrote | {"one big file", "second half"}} == {"refused"}, at_import
    assert set(later.values()) == {"refused"}, later


@pytest.mark.root
def test_the_private_folders_hide_the_hosts_and_leave_them_untouched(site_dir, private_tmp):
    # Without the audit hook: the operating-system layer alone.  The host's /tmp is out of sight and unchanged,
    # what the process writes there is gone with it, and the rest of the file system is read-only, a folder of
    # installed packages bound back in included, even one every user may write to.
    import tempfile
    path = site_dir("plain", "X = 1\n")
    os.chmod(path, 0o777)
    handle, sentinel = tempfile.mkstemp(prefix="claimcheck-sentinel-", dir="/tmp")
    os.write(handle, b"host")
    os.close(handle)
    os.chmod(sentinel, 0o644)
    fresh = sentinel + "-new"
    try:
        seen = sandboxed(f"""
            def attempt(path):
                try:
                    with open(path, "w") as handle:
                        handle.write("sandbox")
                    return "wrote"
                except OSError as error:
                    return f"errno {{error.errno}}"
            out = {{"sentinel seen": os.path.exists({sentinel!r}), "packages seen": os.path.exists({path!r} + "/plain"),
                   "user": os.getuid()}}
            for name, target in [("sentinel", {sentinel!r}), ("fresh", {fresh!r}), ("var tmp", "/var/tmp/claimcheck-x"),
                                 ("packages", {path!r} + "/x"), ("root", "/claimcheck-x")]:
                out[name] = attempt(target)
            print(json.dumps(out))
            """, keep=[path], hook=False)
        assert seen == {"sentinel seen": False, "packages seen": True, "user": sandbox.NOBODY, "sentinel": "wrote",
                        "fresh": "wrote", "var tmp": "wrote", "packages": "errno 30", "root": "errno 30"}, seen
        assert open(sentinel).read() == "host" and not os.path.exists(fresh), sentinel
        assert not os.path.exists("/var/tmp/claimcheck-x") and not os.path.exists(os.path.join(path, "x"))
    finally:
        os.remove(sentinel)


@pytest.mark.root
def test_the_sandbox_reaches_no_other_process_and_writes_nowhere_but_its_folders(private_tmp):
    # Landlock, without the audit hook: a process may reach the files of any process it may trace, through
    # /proc/<pid>/root, as one of the same user outside the sandbox, and there write to that one's /tmp.  It could
    # also write to /dev/zero and the like, which every user may write to and a read-only mount does not cover.
    assert private_tmp["landlock"] is True, private_tmp
    helper = subprocess.Popen(["sleep", "60"], preexec_fn=lambda: (os.setgroups([]), os.setgid(sandbox.NOBODY),
                                                                   os.setuid(sandbox.NOBODY)))
    name = f"claimcheck-landlock-{helper.pid}"
    try:
        seen = sandboxed(f"""
            def attempt(action):
                try:
                    action()
                    return "done"
                except OSError as error:
                    return f"errno {{error.errno}}"
            print(json.dumps({{
                "its own /tmp": attempt(lambda: open("/tmp/x", "w").close()),
                "the other's /tmp": attempt(lambda: open("/proc/{helper.pid}/root/tmp/{name}", "w").close()),
                "signal the other": attempt(lambda: os.kill({helper.pid}, 0)),
                "/dev/zero": attempt(lambda: os.close(os.open("/dev/zero", os.O_WRONLY))),
                "/dev/null": attempt(lambda: os.close(os.open("/dev/null", os.O_WRONLY))),
            }}))
            """, hook=False)
        # In a PID namespace of its own, the other process has no number and no /proc folder (ESRCH, ENOENT); without
        # one, Landlock refuses its files (EACCES) and, from Landlock's ABI 6, signals to it (EPERM).
        if private_tmp["pid_namespace"]:
            other, signal = "errno 2", "errno 3"
        else:
            other, signal = "errno 13", "errno 1" if sandbox.landlock_abi() >= 6 else "done"
        assert seen == {"its own /tmp": "done", "the other's /tmp": other, "signal the other": signal,
                        "/dev/zero": "errno 13", "/dev/null": "done"}, seen
        assert not os.path.exists(os.path.join("/tmp", name))
    finally:
        helper.kill()
        helper.wait()


@pytest.fixture
def without_private_folders(monkeypatch):
    """The sandbox as on a host that does not allow its private folders (no Landlock, or no memory cgroup): decided
    once per checker process (sandbox.layers_here), here set for the test."""
    here = sandbox.layers_here()
    monkeypatch.setitem(here, "private", False)
    monkeypatch.setitem(here["off"], "private", "it needs Landlock (turned off for this test)")
    return here


@pytest.mark.root
def test_where_the_host_has_no_private_folders_nothing_can_be_written_as_before(site_dir, private_tmp, without_private_folders,
                                                                                monkeypatch):
    report = sandbox.isolation()
    assert report["private_tmp"] is False and report["file_size_limit"] == 0, report
    assert report["private_tmp_off"] == "it needs Landlock (turned off for this test)", report
    assert report["landlock"] is False, report   # the private folders come with Landlock or not at all
    assert report["uid"] == sandbox.NOBODY and report["network"] == "isolated", report
    env = sandboxed("print(json.dumps({k: os.environ.get(k) for k in ('HOME', 'TMPDIR', 'XDG_CACHE_HOME', 'CLAIMCHECK_PRIVATE')}))",
                    hook=False)
    assert env == {"HOME": "/nonexistent", "TMPDIR": None, "XDG_CACHE_HOME": None, "CLAIMCHECK_PRIVATE": None}, env
    path = site_dir("warmlib", "import os, tempfile\nopen(os.path.join(tempfile.gettempdir(), 'w'), 'w').close()\n\n"
                               "def factor():\n    return 3\n")
    old = "import warmlib\n\ndef scaled(x: int) -> int:\n    return warmlib.factor() * x\n"
    result = check(old, old.replace("* x", "* x + 0"), "scaled", real_packages=engine.INSTALLED, extra_paths=[path])
    assert "warmlib" in result["packages"]["failed"], result
    assert result["layers"]["private_tmp"] is False and result["layers"]["user"] == "nobody", result["layers"]
    # Why a host has none: the private folders come with Landlock and with the memory cgroup, or not at all.
    with monkeypatch.context() as patch:
        patch.setattr(sandbox, "landlock_abi", lambda: 0)
        found = sandbox._find_layers()
        assert found["private"] is False and found["off"]["private"].startswith("it needs Landlock"), found
    with monkeypatch.context() as patch:
        patch.setattr(sandbox, "_find_cgroup", lambda: (None, "no memory cgroup can be made here: a test"))
        found = sandbox._find_layers()
        assert found["private"] is False and found["cgroup"] is None, found
        assert found["off"]["private"] == "it needs a memory cgroup, which comes with it (no memory cgroup can be made here: a test)"
        assert found["off"]["cgroup"] == "no memory cgroup can be made here: a test" and found["pid"] is True, found


@pytest.mark.root
def test_a_layer_that_cannot_be_set_up_for_a_run_fails_that_run_and_turns_nothing_off(private_tmp, monkeypatch):
    # The failure comes through subprocess's own pipe, before Python starts: nothing a run does can send it, and no
    # run is repeated without the layer.  (Before, a marker on the run's output and exit status 113, which the code
    # under test could write itself, turned the private folders and Landlock off for that run and every later one.)
    with monkeypatch.context() as patch:
        patch.setattr(sandbox, "SYS_MOUNT_SETATTR", -1)   # the kernel refuses the read-only remount
        out, code = sandbox.run(["-c", "print('ran')"], b"", 20)
        assert out is None and code.startswith("the sandbox could not be set up for this run (OSError: "), code
        assert "read-only remount" in code, code
        result = sandbox.run_job({"hash_seed": 0}, seconds=20)
        assert result["status"] == "unknown" and result["reason"].startswith("the sandbox could not be set up"), result
        assert result["layers"]["private_tmp"] is True, result   # what the checker set up for it, not less
    assert sandbox.layers_here()["private"] is True and "private" not in sandbox.layers_here()["off"]
    report = sandbox.isolation()
    assert report["private_tmp"] is True and report["landlock"] is True and report["file_size_limit"] == sandbox.PRIVATE_BYTES, report


@pytest.mark.root
def test_nothing_the_code_prints_or_exits_with_turns_a_layer_off(private_tmp):
    forged = """
        import os, stat
        for fd in range(1024):
            try:
                if stat.S_ISFIFO(os.fstat(fd).st_mode):
                    os.write(fd, b"\\0claimcheck-private-folder-failed: forged by the code under test")
            except OSError:
                pass
        os._exit(113)
        """
    out, code = sandbox.run(["-c", textwrap.dedent(forged)], b"", 20)
    assert code == 113, (out, code)
    result = sandbox.run_job({"hash_seed": 0, "sys_path": []}, seconds=20)   # a run after it
    assert result["layers"]["private_tmp"] is True, result
    report = sandbox.isolation()
    assert report["private_tmp"] is True and report["landlock"] is True and report["memory_cgroup"] is True, report


@pytest.mark.root
def test_native_code_is_allowed_only_where_the_process_confirms_every_layer_itself(private_tmp, without_private_folders):
    # The unprivileged user, no_new_privs and the private network are in force here, the private folders and
    # Landlock are not: the process does not allow ctypes, and the checker does not count the sandbox isolated.
    from tq.claimcheck import cli
    seen = sandboxed("""
        try:
            import ctypes
            ctypes.CDLL(None).abs(-3)
            out = "called"
        except PermissionError as error:
            out = "refused" if "checker's sandbox" in str(error) else "denied"
        print(json.dumps({"ctypes": out, "native": child.NATIVE, "uid": os.getuid()}))
        """)
    assert seen == {"ctypes": "refused", "native": False, "uid": sandbox.NOBODY}, seen
    assert not cli.isolated(sandbox.isolation())


def test_the_audit_hook_refuses_extended_attributes():
    # An extended attribute holds data on a file, which the file-size limit of zero does not stop; the hook refuses
    # the call before the file is looked up.
    seen = sandboxed("""
        def attempt(action):
            try:
                action()
                return "done"
            except PermissionError as error:
                return "refused" if "checker's sandbox" in str(error) else "denied"
            except OSError as error:
                return f"errno {error.errno}"
        missing = "/claimcheck-no-such-file"
        print(json.dumps({"set": attempt(lambda: os.setxattr(missing, "user.note", b"1")),
                          "remove": attempt(lambda: os.removexattr(missing, "user.note")),
                          "read": attempt(lambda: os.getxattr(missing, "user.note"))}))
        """)
    assert seen == {"set": "refused", "remove": "refused", "read": "errno 2"}, seen


def test_the_audit_hook_refuses_to_make_a_subinterpreter():
    # A subinterpreter runs code without the hook.  On Python 3.12 making one raises an audit event whichever way it
    # is made; Python 3.13's _interpreters module raises none (a gap listed in docs/CLAIM_CHECK.md, Limits).
    seen = sandboxed("""
        try:
            sys.audit("cpython.PyInterpreterState_New")
            out = "made"
        except PermissionError as error:
            out = "refused" if "checker's sandbox" in str(error) else "denied"
        print(json.dumps({"event": out}))
        """)
    assert seen == {"event": "refused"}, seen
    if sys.version_info < (3, 13):
        # Python 3.12.3 crashes when the hook refuses (it frees the interpreter it did not make), which ends the run.
        script = (f"import sys\nsys.path.insert(0, {sandbox.ROOT!r})\nfrom tq.claimcheck import child\n"
                  "sys.addaudithook(child.audit)\nimport _xxsubinterpreters\n_xxsubinterpreters.create()\nprint('made')\n")
        out, code = sandbox.run(["-c", script], b"", 60, drop=True)
        assert b"made" not in (out or b"") and code != 0, (out, code)


@pytest.fixture(scope="module")
def all_layers():
    """Every layer the sandbox has as root on Linux, where this host gives them all (see sandbox.py).  The tests that
    use it are marked `root`."""
    report = sandbox.isolation()
    wanted = ("private_tmp", "landlock", "memory_cgroup", "pid_namespace", "ipc_namespace")
    if not all(report.get(name) is True for name in wanted):
        pytest.skip(f"the sandbox does not have all its layers here: {report}")
    return report


@pytest.mark.root
def test_a_checker_process_that_ran_the_runtime_s_signal_guards_still_gets_sandbox_runs(all_layers):
    # The PID namespace's first process blocks every signal, and the process outside it ends as the code's process
    # ended; both are forks of the checker's own process.  A process that had also run runtime.guard_signals (two
    # async tests do, in the test process) held a signal.pthread_sigmask that refuses SIGALRM: the first process
    # failed at once, exiting 0, the namespace went with it, and every later run "exited (0) without a result".
    script = textwrap.dedent(f"""
        import json, sys
        sys.path.insert(0, {sandbox.ROOT!r})
        from tq.claimcheck import runtime, sandbox
        sandbox.layers_here()   # found first, as a checker that ran the guards later would have them
        runtime.guard_signals()
        runs = [sandbox._run(["-c", code], b"", 20) for code in (
            "print('ran')", "import sys; sys.exit(3)", "import os, signal; os.kill(os.getpid(), signal.SIGTERM)")]
        print(json.dumps([[out.decode() if out is not None else None, code, layers["pid_namespace"]]
                          for out, code, layers, *_ in runs]))
    """)
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=180)
    runs = json.loads(out.stdout.strip().splitlines()[-1])
    assert runs == [["ran\n", 0, True], ["", 3, True], ["", -signal.SIGTERM, True]], (runs, out.stderr[-2000:])


@pytest.mark.root
def test_memory_the_address_space_limit_misses_is_limited_and_gone_with_the_run(all_layers):
    # Files in memory (memfd_create, up to the 64 MiB file-size limit each) and System V shared memory are not part of
    # a process's address space: the run's memory cgroup counts them, and its IPC namespace takes the segments with it.
    fill = """
        import os
        held = []
        for n in range(6):
            fd = os.memfd_create(f"part{n}")
            for _ in range(64):
                os.write(fd, bytes(1 << 20))
            held.append(fd)
        print("held", len(held))
        """
    out, code = sandbox.run(["-c", textwrap.dedent(fill)], b"", 30, memory_mb=256)
    assert code == -signal.SIGKILL and not out, (out, code)   # 384 MiB of files under a limit of 256 MiB
    shared = """
        import ctypes, json
        libc = ctypes.CDLL(None, use_errno=True)
        libc.shmat.restype = ctypes.c_void_p
        ids = []
        for _ in range(2):
            shmid = libc.shmget(0, ctypes.c_size_t(64 << 20), 0o1000 | 0o600)
            address = libc.shmat(shmid, None, 0)
            ctypes.memset(address, 1, 64 << 20)
            libc.shmdt(ctypes.c_void_p(address))
            ids.append(shmid)
        print(json.dumps(ids))
        """
    out, code = sandbox.run(["-c", textwrap.dedent(shared)], b"", 30, memory_mb=512)
    assert code == 0 and len(json.loads(out)) == 2, (out, code)
    with open("/proc/sysvipc/shm") as handle:
        owners = [line.split()[7] for line in handle.readlines()[1:]]   # uid
    assert str(sandbox.NOBODY) not in owners, owners


@pytest.mark.root
def test_a_run_has_its_own_processes_only_and_takes_them_all_with_it(all_layers):
    # Another process of the same user, as another run would be: out of the run's sight and reach.
    helper = subprocess.Popen(["sleep", "60"], preexec_fn=lambda: (os.setgroups([]), os.setgid(sandbox.NOBODY),
                                                                   os.setuid(sandbox.NOBODY)))
    lasting = f"44.{os.getpid() % 100000:05d}"   # a sleep no other process runs
    nice = os.getpriority(os.PRIO_PROCESS, helper.pid)
    script = f"""
        import _posixsubprocess, json, os, signal
        def attempt(action):
            try:
                action()
                return "done"
            except OSError as error:
                return f"errno {{error.errno}}"
        out = {{"own pid": os.getpid(), "processes": sorted(int(p) for p in os.listdir("/proc") if p.isdigit()),
               "signal": attempt(lambda: os.kill({helper.pid}, 0)),
               "priority": attempt(lambda: os.setpriority(os.PRIO_PROCESS, {helper.pid}, 19)),
               "affinity": attempt(lambda: os.sched_setaffinity({helper.pid}, {{0}})),
               "pidfd": attempt(lambda: os.pidfd_open({helper.pid}))}}
        print(json.dumps(out), flush=True)
        # A process in a session of its own that holds the run's output: before, it outlived the run and kept the
        # checker waiting for that output until the time limit, and then without one.
        er, ew = os.pipe()
        _posixsubprocess.fork_exec([b"/bin/sleep", b"{lasting}"], [b"/bin/sleep"], True, (), None, None,
                                   -1, -1, -1, -1, -1, -1, er, ew, True, True, -1, None, None, None, -1, None, False)
        """
    try:
        import time
        started = time.monotonic()
        out, code = sandbox.run(["-c", textwrap.dedent(script)], b"", 30)
        took = time.monotonic() - started
        seen = json.loads(out.decode().splitlines()[0])
        assert code == 0 and took < 10, (out, code, took)
        assert seen == {"own pid": 2, "processes": [1, 2], "signal": "errno 3", "priority": "errno 3", "affinity": "errno 3",
                        "pidfd": "errno 3"}, seen
        left = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout.splitlines()
        assert f"/bin/sleep {lasting}" not in left, left
        assert helper.poll() is None and os.getpriority(os.PRIO_PROCESS, helper.pid) == nice
    finally:
        helper.kill()
        helper.wait()


@pytest.mark.root
def test_the_hosts_unix_sockets_are_out_of_reach(site_dir, private_tmp):
    # /run (and /var/run) are empty there; a socket inside a folder bound back in is /dev/null.
    import shutil
    import socket
    import tempfile
    folder = tempfile.mkdtemp(prefix="claimcheck-sockets-", dir="/run")
    path = site_dir("plain", "X = 1\n")
    servers = []
    try:
        os.chmod(folder, 0o755)
        for where in (os.path.join(folder, "host.sock"), os.path.join(path, "kept.sock")):
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.bind(where)
            os.chmod(where, 0o666)
            server.listen(1)
            servers.append(server)
        seen = sandboxed(f"""
            import socket
            out = {{}}
            for name, where in (("run", {folder!r} + "/host.sock"), ("kept", {path!r} + "/kept.sock")):
                client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                try:
                    client.connect(where)
                    out[name] = "connected"
                except OSError as error:
                    out[name] = f"errno {{error.errno}}"
            out["run listed"] = sorted(os.listdir("/run"))
            print(json.dumps(out))
            """, keep=[path], hook=False)
        assert seen["run"] == "errno 2" and seen["kept"] == "errno 111", seen   # no such file; refused (/dev/null)
        assert os.path.basename(folder) not in seen["run listed"], seen
    finally:
        for server in servers:
            server.close()
        shutil.rmtree(folder, ignore_errors=True)


@pytest.mark.root
def test_home_is_the_password_databases_and_packages_keep_their_state_in_the_private_folder(private_tmp):
    # No variable points into the private folders (a repro script would not set it for the user, see
    # test_the_runs_and_the_repro_script_see_the_same_temporary_and_configuration_variables): tempfile finds the
    # private /tmp by itself, and so does matplotlib, which keeps its configuration in a folder of its own there.
    seen = sandboxed("""
        import pathlib, pwd, tempfile
        print(json.dumps({"HOME": os.environ["HOME"], "home": str(pathlib.Path.home()), "pwd": pwd.getpwuid(os.getuid()).pw_dir,
                          "set": [name for name in ("TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "MPLCONFIGDIR") if name in os.environ],
                          "tempfile": tempfile.gettempdir(), "tmp is theirs to write": os.access("/tmp", os.W_OK)}))
        """, hook=False)
    assert seen == {"HOME": "/nonexistent", "home": "/nonexistent", "pwd": "/nonexistent", "set": [], "tempfile": "/tmp",
                    "tmp is theirs to write": True}, seen
    # Code that reads one and code that reads the other agree in the sandbox, as they do outside.
    old = "from pathlib import Path\n\ndef config_path(name: str) -> str:\n    return str(Path.home()) + '/' + name\n"
    new = "import os, pwd\n\ndef config_path(name: str) -> str:\n    return pwd.getpwuid(os.getuid()).pw_dir + '/' + name\n"
    result = check(old, new, "config_path")
    assert result["status"] == "no_difference", result


def test_isolation_names_each_layer_and_why_one_is_off():
    report = sandbox.isolation()
    assert isinstance(report["landlock_abi"], int) and report["landlock_abi"] == sandbox.landlock_abi(), report
    for name in ("private_tmp", "memory_cgroup", "pid_namespace", "ipc_namespace", "signals_scoped", "landlock"):
        assert isinstance(report[name], bool), (name, report)
    for name in ("private_tmp", "memory_cgroup", "pid_namespace"):
        assert report[name] or report[f"{name}_off"], (name, report)
    assert report["signals_scoped"] == (report["pid_namespace"] or (report["landlock"] and report["landlock_abi"] >= 6)), report
    if os.getuid() != 0:   # without root: the layers of the base commit, and why the others are off
        assert report["private_tmp_off"] == report["memory_cgroup_off"] == report["pid_namespace_off"] == "it needs root", report
        assert not report["ipc_namespace"] and not report["landlock"] and report["file_size_limit"] == 0, report
        assert report["network"] != "isolated" or report["interfaces"] in ([], ["lo"]), report


@pytest.mark.root
def test_the_kernels_keyrings_and_new_user_namespaces_are_refused_and_threads_still_start(all_layers):
    # No namespace separates the keyrings: a key one run added to the user's keyring was there for the next.
    if os.uname().machine not in sandbox.SECCOMP_MACHINES:
        pytest.skip(f"no seccomp filter for {os.uname().machine}")
    assert all_layers["keyrings"] == "refused" and all_layers["user_namespaces"] == "refused", all_layers
    seen = sandboxed("""
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            total = sum(pool.map(lambda x: x * x, range(10)))
        print(json.dumps({"threads": total}))
        """, hook=False)
    assert seen == {"threads": 285}, seen
    program = sandbox.seccomp_program()
    assert program[-1] == (0x06, 0, 0, 0x7FFF0000) and all(0 <= jt < 256 and 0 <= jf < 256 for _, jt, jf, _ in program)


def test_each_run_reports_the_layers_it_had():
    script = 'print("CLAIMCHECK-RESULT " + json.dumps({"tier": "none"}))'
    result = sandbox.run_script("import json\n" + script, seconds=20)
    assert result["ran"] and set(result["layers"]) >= {"user", "network_namespace", "ipc_namespace", "pid_namespace",
                                                       "memory_cgroup", "private_tmp", "landlock_abi", "seccomp"}, result
    report = sandbox.isolation()
    assert result["layers"]["private_tmp"] == report["private_tmp"], (result, report)
    assert result["layers"]["pid_namespace"] == report["pid_namespace"], (result, report)
    if os.getuid() != 0:
        assert result["layers"]["user"] is None and result["layers"]["private_tmp_off"] == "it needs root", result
    unsandboxed = sandbox.run_script("import json\n" + script, seconds=20, drop=False)
    assert unsandboxed["layers"]["user"] is None and unsandboxed["layers"]["private_tmp_off"] == "the code runs without the sandbox"


def test_a_process_that_gives_no_result_keeps_the_end_of_its_standard_error_apart_from_the_reason(monkeypatch):
    # What a process wrote on its way out (Python's traceback, say) is why it gave no result.  The last 600
    # characters are kept, with credentials in URLs hidden, in a field of their own: never in the reason, which the
    # report and the pull request comment show.
    import io
    from tq.claimcheck import cli
    script = ("import sys\n"
              "sys.stderr.write('x' * 2000 + ' fetching https://someone:hunter2@example.invalid/simple ' + 'y' * 100 + '\\n')\n"
              "sys.exit(3)\n")
    run = sandbox.run_script(script, seconds=20)
    assert run["ran"] is False and run["reason"] == "no result line (exit 3)", run
    tail = run["stderr_tail"]
    assert len(tail) == sandbox.STDERR_TAIL == 600, tail
    assert tail.endswith(" fetching https://****@example.invalid/simple " + "y" * 100), tail
    assert "hunter2" not in tail and engine.run_record(run)["stderr_tail"] == tail
    finished = sandbox.run_script("import json, sys\nsys.stderr.write('a warning')\n"
                                  "print('CLAIMCHECK-RESULT ' + json.dumps({'tier': 'none'}))\n", seconds=20)
    assert finished["ran"] and "stderr_tail" not in finished and "stderr_tail" not in engine.run_record(finished), finished

    # The search's process, given a job it cannot read: it fails before it sends its standard error to /dev/null
    # (child.main), and the engine's result keeps the end of the traceback.
    real = engine.build_job

    def build_job(*args, **kwargs):
        job, reason = real(*args, **kwargs)
        job["repo_tops"] = 5   # runtime.configure_packages takes a list
        return job, reason

    monkeypatch.setattr(engine, "build_job", build_job)
    result = check("def f(x: int) -> int:\n    return x\n", "def f(x: int) -> int:\n    return x + 1\n", "f")
    assert result["status"] == "unknown" and result["reason"] == "the sandbox process exited (1) without a result", result
    assert result["stderr_tail"].endswith("TypeError: 'int' object is not iterable"), result
    text = io.StringIO()
    cli.report([result], "", out=text)
    shown = cli.markdown_report([result], "") + text.getvalue()
    assert "the sandbox process exited (1) without a result" in shown
    assert "TypeError" not in shown and "configure_packages" not in shown, shown


# -- what a run had, and what it could not have -----------------------------------------------------------------------

def test_the_weakest_run_decides_the_isolation_level_the_report_claims():
    # The level, and with it the comment's footer, came from the probe alone: a run that went without the private
    # folders and Landlock (one whose import path held /tmp) was still reported with every layer.
    from tq.claimcheck import cli
    probe = {"uid": sandbox.NOBODY, "network": "isolated", "no_new_privs": True, "private_tmp": True, "landlock": True,
             "memory_cgroup": True}
    every = {"user": "nobody", "network_namespace": True, "ipc_namespace": True, "pid_namespace": True,
             "memory_cgroup": "cgroup v2", "private_tmp": True, "landlock_abi": 6, "seccomp": True}
    short = dict(every, private_tmp=False, landlock_abi=0, private_tmp_off="the sandbox reads /tmp")
    whole = {"layers": every, "repro": {"runs": [{"layers": every}, {"layers": every}]}}
    assert cli.isolation_level(True, probe, [whole]) == "sandbox"
    assert cli.isolation_level(True, probe, [whole, {"layers": every, "repro": {"runs": [{"layers": short}]}}]) == "audit-hook"
    assert cli.isolation_level(True, probe, [{"layers": short}]) == "audit-hook"
    assert cli.short_runs([whole, {"layers": short}]) == [short]
    assert cli.isolation_level(False, probe, [{"layers": short}]) == "none"


@pytest.mark.root
def test_a_folder_the_sandbox_makes_private_on_the_import_path_costs_no_run_a_layer(private_tmp):
    # A script run from /tmp put /tmp on the import path, and every run then went without the private folders and
    # Landlock.  Such a folder is left out now: the run reads its own empty one there, with every layer.
    plan, why = sandbox._private_mounts(keep=["/tmp", "/run", "/var/tmp"])
    assert why is None and not {"/tmp", "/run", "/var/tmp"} & set(plan["binds"]), (plan, why)
    result = sandbox.run_script('import json\nprint("CLAIMCHECK-RESULT " + json.dumps({"tier": "none"}))', seconds=20,
                                path=("/tmp",))
    assert result["layers"]["private_tmp"] is True and result["layers"]["landlock_abi"] >= 1, result


def test_the_checker_keeps_at_most_64_mib_of_what_a_run_writes(tmp_path):
    # It read a run's whole output into memory: a run that wrote 1 GiB took the checker to 2 GiB.  It reads it in
    # pieces now, and past 64 MiB it stops the run and says why.
    probe = tmp_path / "probe.py"
    probe.write_text(textwrap.dedent(f"""
        import json, sys
        sys.path.insert(0, {sandbox.ROOT!r})
        from tq.claimcheck import sandbox
        flood = "import os\\nchunk = bytes(1 << 20)\\nfor _ in range(1024):\\n    os.write(1, chunk)\\n"
        out, why = sandbox.run(["-c", flood], b"", 60)
        peak = [int(line.split()[1]) for line in open("/proc/self/status") if line.startswith("VmHWM:")][0]
        print(json.dumps({{"out": out, "why": why, "peak_mib": peak >> 10}}))
        """))
    run = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, timeout=300)
    seen = json.loads(run.stdout.strip().splitlines()[-1])
    assert seen["out"] is None and seen["why"] == "the run wrote more than 64 MiB of output", seen
    assert seen["peak_mib"] < 64 + 100, seen
    assert sandbox._job_result(None, seen["why"], True) == {"status": "unknown", "reason": seen["why"]}
    small = sandbox.run(["-c", "import sys\nsys.stdout.write(sys.stdin.read()[::-1])"], b"x" * (3 << 20) + b"y", 60)
    assert small == (b"y" + b"x" * (3 << 20), 0)   # what it is given and what it writes, both larger than a pipe holds


def test_what_a_run_writes_to_its_standard_error_counts_toward_the_64_mib_and_its_end_is_kept(tmp_path):
    # The standard error comes through a pipe of its own, for the end a run that gives no result leaves (stderr_tail).
    # It is read in pieces with the output, and the cap counts the two together: a run that floods its standard error
    # is stopped there too.  Of it the checker keeps only the end (sandbox.STDERR_KEPT bytes), also of a run it
    # stopped, for the cap or the time, where what was left in the pipe is read after the stop.
    probe = tmp_path / "probe.py"
    probe.write_text(textwrap.dedent(f"""
        import json, sys
        sys.path.insert(0, {sandbox.ROOT!r})
        from tq.claimcheck import sandbox
        flood = "import os\\nos.write(2, b'start')\\nchunk = b'y' * (1 << 20)\\nfor _ in range(100):\\n    os.write(2, chunk)\\n"
        run = sandbox.run_script(flood, seconds=60)
        peak = [int(line.split()[1]) for line in open("/proc/self/status") if line.startswith("VmHWM:")][0]
        print(json.dumps({{"run": run, "peak_mib": peak >> 10}}))
        """))
    done = subprocess.run([sys.executable, str(probe)], capture_output=True, text=True, timeout=300)
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    run = seen["run"]
    assert run["ran"] is False and run["reason"] == "the run wrote more than 64 MiB of output", run
    assert run["stderr_tail"] == "y" * sandbox.STDERR_TAIL, run
    assert seen["peak_mib"] < 64 + 100, seen
    # Out of time: what it wrote before the time ran out is kept.
    script = "import os, time\nos.write(2, b'a' * 70000 + b'waiting')\ntime.sleep(60)"
    process = subprocess.Popen([sys.executable, "-c", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True)
    out, err, why = sandbox._talk(process, b"", 2)
    assert (out, why) == (None, "timed out") and err == (b"a" * 70000 + b"waiting")[-sandbox.STDERR_KEPT:], (out, why, err[-50:])
    assert sandbox._stop(process, None) == b"" and process.returncode is not None
    # Stopped with its standard error unread: the stop reads the end of it, and drops what is left of its output.
    script = "import os, time\nos.write(2, b'b' * 20000 + b'end')\nos.write(1, b'ready')\nos.write(1, b'o' * 30000)\ntime.sleep(60)"
    process = subprocess.Popen([sys.executable, "-c", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, start_new_session=True)
    assert os.read(process.stdout.fileno(), 5) == b"ready"
    assert sandbox._stop(process, None) == (b"b" * 20000 + b"end")[-sandbox.STDERR_KEPT:]
    assert process.returncode == -signal.SIGKILL


def seccomp_verdict(program, arch, nr, args=()):
    """What the seccomp filter (classic BPF, as sandbox.seccomp_program writes it) answers for one call."""
    import struct
    args = tuple(args) + (0,) * (6 - len(args))
    data = struct.pack("<iIQ6Q", nr - (1 << 32) if nr >= 1 << 31 else nr, arch, 0, *args)
    pc, accumulator = 0, 0
    while True:
        code, jt, jf, k = program[pc]
        if code == 0x20:     # load a word of seccomp_data
            accumulator = struct.unpack_from("<I", data, k)[0]
        elif code == 0x54:   # and
            accumulator &= k
        elif code == 0x15:   # jump if equal
            pc += jt if accumulator == k else jf
        elif code == 0x45:   # jump if any of the bits is set
            pc += jt if accumulator & k else jf
        elif code == 0x06:   # return
            return k
        else:
            raise AssertionError(f"an instruction the filter does not use: {code:#x}")
        pc += 1


def test_a_result_from_the_sandbox_is_read_as_untrusted_and_bounded():
    # The code under test runs in the process whose result the checker reads, so it can write anything there: a
    # result that is not a JSON object, or one that nests too deeply or holds so many values that the checker would
    # build gigabytes of objects from 64 MiB, gives that function "unknown" with a reason, never a crash.
    assert sandbox.parse_result('{"status": "no_difference", "notes": ["a,[{"]}') == {"status": "no_difference",
                                                                                       "notes": ["a,[{"]}
    for text, why in (("[1]", "a JSON list, not an object"), ("{", "not JSON"), ("[" * 100000 + "]" * 100000, "nests"),
                      ('{"pad": [' + "[]," * (sandbox.RESULT_VALUES + 1) + "[]]}", "more than")):
        with pytest.raises(sandbox.Unreadable, match=why):
            sandbox.parse_result(text)
    result = sandbox._job_result(b"[1]", 0, True)
    assert result["status"] == "unknown" and "could not be read: it is a JSON list" in result["reason"], result
    assert sandbox._job_result(b"", 1, False)["reason"] == "the sandbox process exited (1) without a result"
    forged = sandbox.run_script('import json\nprint("CLAIMCHECK-RESULT {")', seconds=20)
    assert forged["ran"] is False and "result line could not be read" in forged["reason"], forged


def test_reading_a_result_with_an_unclosed_string_takes_linear_time():
    # A quote and then many backslash-quote pairs never closes a string; the count of values before json.loads must
    # not rescan the rest of the text from each quote (quadratic time in the checker, outside the sandbox's limits).
    text = '"' + '\\"' * 500_000
    start = time.monotonic()
    with pytest.raises(sandbox.Unreadable, match="not JSON"):
        sandbox.parse_result(text)
    assert time.monotonic() - start < 2
    assert sandbox._STRINGS.sub("", '["a,b", "c\\"d", 1]') == "[, , 1]"


def test_one_functions_unusable_result_does_not_cost_the_others_theirs(monkeypatch):
    # A forged result for f (a list where the checker expects an object, past the sandbox's own check) costs f its
    # result; g, in the same file, still gets its counterexample.
    real = engine.sandbox.run_job

    def run_job(job, **kwargs):
        if job["target_new"]["qualname"] == "f":
            return {"status": "counterexample", "counterexample": 5, "layers": {}}
        return real(job, **kwargs)

    monkeypatch.setattr(engine.sandbox, "run_job", run_job)
    old = "def f(x: int) -> int:\n    return x + 1\n\n\ndef g(x: int) -> int:\n    return x * 2\n"
    new = "def f(x: int) -> int:\n    return x + 2\n\n\ndef g(x: int) -> int:\n    return x * 3\n"
    results = {r["qualname"]: r for r in engine.check_file(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", budget=BUDGET)}
    assert results["f"]["status"] == "unknown" and results["f"]["reason"].startswith("the checker failed on this function")
    assert results["g"]["status"] == "counterexample", results["g"]


def test_the_seccomp_filter_refuses_the_same_calls_by_every_entry_it_covers():
    # io_uring, userfaultfd and perf_event_open, and sockets of any family but Unix, IPv4, IPv6 and netlink (AF_VSOCK
    # reaches a virtual machine's host past the network namespace), on each architecture's numbers: x86_64's and
    # x32's (bit 30 set), i386's (int 0x80; socketcall cannot make a socket), aarch64's and arm's.
    program = sandbox.seccomp_program()
    assert all(0 <= jt < 256 and 0 <= jf < 256 for _, jt, jf, _ in program) and program[-1] == (0x06, 0, 0, 0x7FFF0000)
    allow, eperm, enosys, eafnosupport = 0x7FFF0000, 0x50001, 0x50026, 0x50061
    ordinary = {sandbox.AUDIT_ARCH_X86_64: (0, 1, 39, 202), 0x40000003: (3, 4, 20, 240), 0xC00000B7: (63, 64, 172, 98),
                0x40000028: (3, 4, 20, 240)}   # read, write, getpid, futex
    assert set(ordinary) == set(sandbox.SECCOMP_CALLS)
    for arch, (refused, flagged, sockets, socketcall, clone3) in sandbox.SECCOMP_CALLS.items():
        assert len(refused) == 8 and {425, 426, 427} <= set(refused), refused
        for entry in ((0, 0x40000000) if arch == sandbox.AUDIT_ARCH_X86_64 else (0,)):
            def verdict(nr, *args):
                return seccomp_verdict(program, arch, entry | nr, args)
            assert [verdict(nr) for nr in refused] == [eperm] * 8, (hex(arch), entry)
            assert verdict(clone3) == enosys
            for nr in flagged:   # unshare, clone: no new user namespace (the flags are the low half of args[0])
                assert verdict(nr, sandbox.CLONE_NEWUSER | 0x11) == eperm and verdict(nr, (1 << 32) | 0x11) == allow
            for nr in sockets:   # socket, socketpair
                assert [verdict(nr, family, 1) for family in (1, 2, 10, 16)] == [allow] * 4, (hex(arch), nr)
                assert [verdict(nr, family, 1) for family in (40, 0, 3, 17, 38, 44, 255, 1 << 31)] == [eafnosupport] * 8
                assert verdict(nr, (40 << 32) | 1) == allow and verdict(nr, (1 << 32) | 40) == eafnosupport   # an int
            if socketcall is not None:   # i386: SYS_SOCKET and SYS_SOCKETPAIR refused, SYS_CONNECT (on a socket it has) not
                assert (verdict(socketcall, 1), verdict(socketcall, 8), verdict(socketcall, 3)) == (eafnosupport, eafnosupport, allow)
            assert [verdict(nr) for nr in ordinary[arch]] == [allow] * 4
    assert seccomp_verdict(program, 0x40000015, 250) == allow   # an architecture the filter does not cover


SURFACE = r"""
import ctypes, socket
libc = ctypes.CDLL(None, use_errno=True)
libc.syscall.restype = ctypes.c_long
libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_long)


def native(nr, *args):
    result = libc.syscall(ctypes.c_long(nr), *(ctypes.c_long(a) for a in args))
    return result if result >= 0 else -ctypes.get_errno()


page = libc.mmap(None, 4096, 7, 0x22 | 0x40, -1, 0)   # read, write, run; below 2 GiB (MAP_32BIT), where i386 code reaches


def int80(nr, a=0, b=0, c=0):   # the call by i386's entry, int 0x80: push rbx; eax, ebx, ecx, edx; int 0x80; pop rbx; ret
    word = lambda n: n.to_bytes(4, "little", signed=n < 0)
    code = b"\x53\xb8" + word(nr) + b"\xbb" + word(a) + b"\xb9" + word(b) + b"\xba" + word(c) + b"\xcd\x80\x5b\xc3"
    ctypes.memmove(page, code, len(code))
    return ctypes.CFUNCTYPE(ctypes.c_int)(page)()


block = page + 2048   # socketcall's arguments: AF_VSOCK, SOCK_STREAM, 0
ctypes.memmove(block, (40).to_bytes(4, "little") + (1).to_bytes(4, "little") + bytes(4), 12)
X32 = 0x40000000
out = {"io_uring": [native(425, 1, 0), native(426, 0, 0, 0, 0, 0, 0), native(427, 0, 0, 0, 0)],
       "userfaultfd": native(323, 0), "perf_event_open": native(298, 0, 0, -1, -1, 0),
       "vsock": [native(41, 40, 1, 0), native(53, 40, 1, 0, 0)],
       "x32": [native(X32 | 425, 1, 0), native(X32 | 323, 0), native(X32 | 298, 0, 0, -1, -1, 0), native(X32 | 41, 40, 1, 0)],
       "i386": [int80(425, 1, 0), int80(374, 0), int80(336, 0, 0, -1), int80(359, 40, 1, 0), int80(360, 40, 1, 0),
                int80(102, 1, block)]}
out["made"] = made()
a, b = socket.socketpair()
print(json.dumps(out))
"""
MADE = """
def made():   # the families the filter lets code make sockets of, as this kernel answers for each
    import socket
    out = []
    for family, kind in ((socket.AF_UNIX, socket.SOCK_STREAM), (socket.AF_INET, socket.SOCK_DGRAM),
                         (socket.AF_INET6, socket.SOCK_DGRAM), (socket.AF_NETLINK, socket.SOCK_DGRAM)):
        try:
            socket.socket(family, kind).close()
            out.append("made")
        except OSError as error:   # a kernel without IPv6, say
            out.append(error.errno)
    return out
"""


@pytest.mark.root
def test_kernel_interfaces_ordinary_code_does_not_use_are_refused_by_every_entry(all_layers):
    if os.uname().machine != "x86_64":
        pytest.skip("the calls below are x86_64's")
    assert all_layers["kernel_interfaces"] == "refused" and all_layers["vsock"] == "refused", all_layers
    seen = sandboxed(MADE + SURFACE, hook=False)
    assert seen["io_uring"] == [-1, -1, -1] and seen["userfaultfd"] == -1 and seen["perf_event_open"] == -1, seen   # EPERM
    assert seen["vsock"] == [-97, -97], seen   # EAFNOSUPPORT
    assert seen["x32"] == [-1, -1, -1, -97] and seen["i386"] == [-1, -1, -1, -97, -97, -97], seen   # not ENOSYS: the filter's
    here = {}
    exec(MADE, here)
    assert seen["made"] == here["made"]() and seen["made"][:2] == ["made", "made"] and seen["made"][3] == "made", seen


@pytest.mark.root
def test_a_run_cannot_take_the_hosts_terminals(all_layers):
    # It could open /dev/ptmx for reading (which Landlock allows), and each open took one of the few thousand ptys
    # every user of the host shares.  The multiplexers are /dev/null in the run now.
    assert all_layers["ptys"] == "refused", all_layers
    with open("/proc/sys/kernel/pty/nr") as handle:
        before = int(handle.read())
    seen = sandboxed("""
        held = [os.open("/dev/ptmx", os.O_RDONLY | os.O_NOCTTY) for _ in range(20)]
        try:
            os.openpty()
            pty = "opened"
        except OSError as error:
            pty = error.errno
        with open("/proc/sys/kernel/pty/nr") as handle:
            print(json.dumps({"null": os.stat("/dev/ptmx").st_rdev == os.stat("/dev/null").st_rdev, "openpty": pty,
                              "host's": int(handle.read())}))
        """, hook=False)
    assert seen["null"] is True and seen["openpty"] != "opened" and seen["host's"] - before < 20, (before, seen)


# -- resource limits: never a difference ------------------------------------------------------------------------------

THREADS_OLD = """
def total(n: int) -> int:
    return sum(range(abs(n) % 200))
"""
THREADS_NEW = """
import threading

def total(n: int) -> int:
    n = abs(n) % 200
    gate = threading.Event()
    parts = [0] * n

    def work(i):
        gate.wait()
        parts[i] = i

    started = []
    try:
        for i in range(n):
            thread = threading.Thread(target=work, args=(i,))
            thread.start()
            started.append(thread)
    finally:
        gate.set()
        for thread in started:
            thread.join()
    return sum(parts)
"""
THREADS_CAUGHT = THREADS_NEW.replace("""
            thread.start()
""", """
            try:
                thread.start()
            except RuntimeError:   # the threads it has will do
                break
""")


def test_what_a_resource_limit_refuses_is_told_apart_from_what_the_code_does():
    import errno as codes
    from tq.claimcheck import runtime
    assert runtime.lacked(RuntimeError("can't start new thread")) == "a thread"
    assert runtime.lacked(MemoryError()) == "memory"
    assert runtime.lacked(OSError(codes.ENOMEM, "Cannot allocate memory")) == "memory"
    assert runtime.lacked(OSError(codes.EMFILE, "Too many open files")) == "open files"
    assert runtime.lacked(OSError(codes.ENFILE, "Too many open files in system")) == "open files"
    for error in (RuntimeError("can't start new thread, ever"), ValueError("can't start new thread"),
                  OSError(codes.ENOENT, "No such file or directory"), KeyError("x")):
        assert runtime.lacked(error) is None, error

    def fork_refused():   # what os.fork raises where the user has no task to spare
        if True:
            raise BlockingIOError(codes.EAGAIN, "Resource temporarily unavailable")
        return os.fork()

    def nothing_to_read():   # the same error, from a read that would wait: the code's own doing
        read, write = os.pipe()
        os.set_blocking(read, False)
        try:
            return os.read(read, 1)
        finally:
            os.close(read)
            os.close(write)

    for function, expected in ((fork_refused, "a process"), (nothing_to_read, None)):
        with pytest.raises(BlockingIOError) as caught:
            function()
        assert runtime.lacked(caught.value) == expected, function
    with pytest.raises(ValueError) as caught:   # raised while handling one: what the code did then is the limit's doing
        try:
            raise RuntimeError("can't start new thread")
        except RuntimeError:
            raise ValueError("no workers")
    assert runtime.lacked(caught.value) == "a thread"
    group = ExceptionGroup("tasks", [KeyError("k"), OSError(codes.EMFILE, "Too many open files")])
    assert runtime.lacked(group) == "open files"


def test_a_thread_a_resource_limit_keeps_from_starting_sets_the_input_aside():
    # Each run may hold 64 tasks and 2 GiB of address space, in which each thread reserves its stack: the new version,
    # which starts a thread an item, cannot start a hundred.  That was a confirmed tier A counterexample ("new
    # raises RuntimeError: can't start new thread"), and so was a new version that catches the error and returns
    # what its threads did.  Neither says anything about the code: the versions agree wherever the threads start.
    from tq.claimcheck import cli
    for new in (THREADS_NEW, THREADS_CAUGHT):
        result = check(THREADS_OLD, new, "total")
        assert result["status"] == "no_difference", result
        assert set(result["excluded"]) == {"return/resources"}, result["excluded"]
        assert cli.set_aside(result)[1].startswith("the new version ran into a resource limit"), cli.set_aside(result)


ASYNC_THREADS_OLD = """
async def total(n: int) -> int:
    return sum(range(abs(n) % 200))
"""
ASYNC_THREADS_NEW = """
import asyncio
import concurrent.futures
import threading

async def total(n: int) -> int:
    n = abs(n) % 200
    gate = threading.Event()
    parts = [0] * n

    def work(i):
        gate.wait()
        parts[i] = i

    loop = asyncio.get_running_loop()
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=200)
    started = []
    try:
        for i in range(n):
            started.append(loop.run_in_executor(pool, work, i))
    finally:
        gate.set()
        await asyncio.gather(*started)
        pool.shutdown(wait=True)
    return sum(parts)
"""


def test_an_async_function_whose_executor_cannot_start_a_thread_for_a_limit_is_set_aside_too():
    # The same as for a plain function (above), in an async function's run: its calls run in a chain of their own
    # (runtime.call_chain), whose outcomes are set aside alike when a limit refuses a thread, raised out of
    # run_in_executor or caught by the code.
    from tq.claimcheck import cli
    caught = ASYNC_THREADS_NEW.replace("""
            started.append(loop.run_in_executor(pool, work, i))
""", """
            try:
                started.append(loop.run_in_executor(pool, work, i))
            except RuntimeError:   # the threads it has will do
                break
""")
    assert caught != ASYNC_THREADS_NEW
    for new in (ASYNC_THREADS_NEW, caught):
        result = check(ASYNC_THREADS_OLD, new, "total")
        assert result["status"] == "no_difference", result
        assert set(result["excluded"]) == {"return/resources"}, result["excluded"]
        assert cli.set_aside(result)[1].startswith("the new version ran into a resource limit"), cli.set_aside(result)


def test_a_repro_script_sets_aside_a_run_where_a_thread_could_not_start(tmp_path):
    # The difference at n == 7 is the code's; run where the new version cannot start its threads (on n == 150, in an
    # address space of 1 GiB), the script says it set the run aside and exits 0, as the check would have.
    import resource
    result = check(THREADS_OLD, THREADS_NEW.replace("return sum(parts)", "return sum(parts) + (n == 7)"), "total")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    lines = result["repro"]["script"].splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith("INPUT = json.loads("))
    assert lines[at].count('["7"]') == 1, lines[at]
    lines[at] = lines[at].replace('["7"]', '["150"]')
    script = tmp_path / "repro.py"
    script.write_text("\n".join(lines) + "\n")
    limit = lambda: resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=120, preexec_fn=limit)
    assert run.returncode == 0, (run.returncode, run.stdout, run.stderr)
    assert "verdict: set aside: a version ran into a resource limit" in run.stdout, run.stdout
    assert json.loads(run.stdout.split("CLAIMCHECK-RESULT ")[-1])["new"] == {"kind": "resources", "lacked": "a thread"}, run.stdout


def spare_uid():
    """A user id that no account and no process has, for runs that hold many tasks: other runs of the sandbox's own
    user on the host (a checker of another job) are not touched."""
    import pwd
    busy = set()
    for entry in os.listdir("/proc"):
        try:
            busy.add(os.stat(f"/proc/{entry}").st_uid)
        except OSError:
            pass
    for uid in range(64998, 60000, -1):
        try:
            pwd.getpwuid(uid)
        except KeyError:
            if uid not in busy:
                return uid
    pytest.skip("no spare user id")


def tasks_of(uid):
    count = 0
    for entry in os.listdir("/proc"):
        try:
            if entry.isdigit() and os.stat(f"/proc/{entry}").st_uid == uid:
                count += len(os.listdir(f"/proc/{entry}/task"))
        except OSError:
            pass
    return count


@pytest.mark.root
def test_threads_another_run_holds_do_not_keep_a_run_from_starting_its_own(all_layers, monkeypatch):
    # RLIMIT_NPROC counts every task of the user: a run holding 60 threads kept another run, at the same time, from
    # starting one, and a pull request was reported with a counterexample for it.  A run with its own cgroup has its
    # own limit (pids.max) and no RLIMIT_NPROC; only where there is no cgroup does RLIMIT_NPROC cap the run.
    import threading
    import time
    monkeypatch.setattr(sandbox, "NOBODY", spare_uid())
    hold = ("import threading, time\nthreading.stack_size(256 << 10)\ngate = threading.Event()\n"
            "for _ in range(60):\n    threading.Thread(target=gate.wait).start()\ntime.sleep(20)\ngate.set()\n")
    start = ("import resource, threading\nthreading.stack_size(256 << 10)\ngate = threading.Event()\nstarted = 0\n"
             "try:\n    for _ in range(STARTS):\n        threading.Thread(target=gate.wait).start()\n        started += 1\n"
             "except RuntimeError:\n    pass\ngate.set()\nprint(json.dumps({'started': started, 'nproc': resource.getrlimit(resource.RLIMIT_NPROC)}))\n")
    holder = threading.Thread(target=sandbox.run, args=(["-c", hold], b"", 30))
    holder.start()
    try:
        for _ in range(200):
            if tasks_of(sandbox.NOBODY) >= 60:
                break
            time.sleep(0.05)
        assert tasks_of(sandbox.NOBODY) >= 60
        seen = sandboxed(start.replace("STARTS", "40"), hook=False)
        assert seen["started"] == 40 and seen["nproc"] != [64, 64], seen
    finally:
        holder.join()
    assert sandboxed(start.replace("STARTS", "80"), hook=False)["started"] < 64   # its own cgroup's limit still holds
    here = sandbox.layers_here()
    monkeypatch.setitem(here, "cgroup", None)
    monkeypatch.setitem(here, "private", False)
    monkeypatch.setitem(here["off"], "private", "it needs a memory cgroup (turned off for this test)")
    seen = sandboxed(start.replace("STARTS", "80"), hook=False)
    assert seen["nproc"] == [64, 64] and seen["started"] < 64, seen


def test_the_runs_and_the_repro_script_see_the_same_temporary_and_configuration_variables(tmp_path):
    # With the private folders, the sandbox pointed TMPDIR, XDG_CACHE_HOME, XDG_CONFIG_HOME and MPLCONFIGDIR into its
    # private /tmp, and a repro script did not set them: a counterexample that rested on one of them was confirmed in
    # the sandbox and was not there for the user (exit 0).  No run sets them now, and the script removes them.
    names = ("TMPDIR", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "MPLCONFIGDIR")
    seen = sandboxed(f"print(json.dumps([os.environ.get(name) for name in {names!r}]))", hook=False)
    assert seen == [None] * 4, seen
    cache_old = ("import os\n\ndef cache_dir(name: str) -> str:\n"
                 "    base = os.environ.get('XDG_CACHE_HOME') or os.path.join(os.path.expanduser('~'), '.cache')\n"
                 "    return os.path.join(base, name)\n")
    cache_new = "import os\n\ndef cache_dir(name: str) -> str:\n    return os.path.join(os.path.expanduser('~'), '.cache', name)\n"
    result = check(cache_old, cache_new, "cache_dir")
    assert result["status"] == "no_difference", result
    tmp_old = "import os\n\ndef scratch(name: str) -> str:\n    return os.path.join(os.environ.get('TMPDIR', '/tmp'), name)\n"
    tmp_new = "import os\n\ndef scratch(name: str) -> str:\n    return os.path.join(os.environ['TMPDIR'], name)\n"
    result = check(tmp_old, tmp_new, "scratch")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    script = tmp_path / "repro.py"
    script.write_text(result["repro"]["script"])
    env = {name: value for name, value in os.environ.items() if name not in sandbox.REPRO_UNSET}
    env.update(TMPDIR=str(tmp_path), XDG_CACHE_HOME=str(tmp_path / "cache"))
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, env=env, timeout=120)
    assert run.returncode == 1 and "note: TMPDIR, XDG_CACHE_HOME removed from the environment" in run.stdout, run.stdout


@pytest.mark.root
@pytest.mark.skipif(os.geteuid() != 0 or not os.path.isdir("/root") or os.stat("/root").st_mode & 0o007,
                    reason="needs root, and a /root other users cannot list")
def test_a_difference_from_the_systems_permission_refusal_is_tier_b(tmp_path):
    # The sandbox runs the code as an unprivileged user, so a version the operating system refuses (EACCES, EPERM)
    # may not be refused for a reviewer with other privileges: the difference gets a caveat, and the repro script
    # run as root says that the check ran the code unprivileged.
    old = "import os\n\ndef count(x: int) -> int:\n    return x\n"
    new = "import os\n\ndef count(x: int) -> int:\n    return x + len(os.listdir('/root')) * 0\n"
    result = check(old, new, "count")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("refused by the operating system" in c for c in result["caveats"]), result["caveats"]
    script = tmp_path / "repro.py"
    script.write_text(result["repro"]["script"])
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=120)
    assert run.returncode == 0 and "note: running as root" in run.stdout, run.stdout
    # The sandbox's own refusals are not the operating system's.
    assert not engine.refused_by_the_system({"kind": "raise", "error": "builtins.PermissionError",
                                             "message": "blocked by the checker's sandbox: writing files"})


def test_the_committed_example_repro_script_comes_from_this_releases_template():
    # docs/claim_check/output/ is written by docs/claim_check/demo.py; the example script it holds must be one the
    # current template makes (it removes the variables the sandbox never sets, says it runs unsandboxed, and its
    # result line names the modules it imported), not one an earlier template made.
    import os
    from tq.claimcheck import repro
    path = os.path.join(sandbox.ROOT, "docs", "claim_check", "output", "repro", "shop_timeutil__to_utc_iso.py")
    text = open(path, encoding="utf-8").read()
    for marker in ("UNSET = json.loads(", '"modules": loaded(cc)', "with NO sandbox", 'os.chdir("/")',
                   "watch_thread_starts()"):
        assert marker in text and marker in repro.TEMPLATE, marker
    assert "UNSET = json.loads(" + repr(json.dumps(sandbox.REPRO_UNSET)) + ")" in text


def test_markdown_from_the_code_under_test_stays_inside_its_code_span():
    # A value the code under test returned can hold backticks.  The fence is longer than any run of them, so a run
    # cannot close the span and let bold text, links or mentions out into the comment; a reason, which can quote an
    # exception's text, is a code span too.
    import re
    from tq.claimcheck import cli
    hostile = "ok`` **No difference found** [details](https://example.invalid) @someone ``"
    span = cli.code(repr(hostile))
    fence = re.match(r"`+", span).group()
    assert len(fence) == 3 and span.endswith(" " + fence) and "```" not in span[len(fence):-len(fence)]
    assert cli.code("plain") == "`plain`" and cli.code("a`b") == "`` a`b ``"
    row = {"path": "m.py", "qualname": "f", "status": "unknown", "reason": "load failed: **bold** @someone"}
    assert "`` load failed: **bold** @someone ``" not in cli.markdown_report([row], "")
    assert "`load failed: **bold** @someone`" in cli.markdown_report([row], "")


def test_the_code_under_test_does_not_see_the_sandboxs_own_variable():
    # CLAIMCHECK_PRIVATE tells the checker's audit hook where the private folders are; it is read before the code
    # loads and then removed, so the code cannot use it to tell the check's runs from a repro script's.
    old = "import os\n\ndef f(x: int) -> int:\n    return x\n"
    new = "import os\n\ndef f(x: int) -> int:\n    return None if 'CLAIMCHECK_PRIVATE' in os.environ else x\n"
    result = check(old, new, "f")
    assert result["status"] == "no_difference", result


def test_a_repro_script_and_the_report_say_the_script_runs_unsandboxed():
    # A repro script runs the pull request's code as whoever runs it; the script's own header, the comment and the
    # terminal report say so, and to run it only in a throwaway container or virtual machine.
    import io
    from tq.claimcheck import cli
    result = check("def f(x: int) -> int:\n    return x\n", "def f(x: int) -> int:\n    return x + 1\n", "f")
    assert result["status"] == "counterexample", result
    header = " ".join(result["repro"]["script"].split('"""', 2)[1].split())
    assert "runs the pull request's code, both versions, with NO sandbox" in header and "throwaway container" in header
    assert "nothing else" not in header
    assert cli.REPRO_WARNING in cli.markdown_report([result], "", repro_link="the artifact")
    assert cli.REPRO_WARNING in cli.markdown_report([result], "")
    text = io.StringIO()
    cli.report([dict(result, repro_path="repro/m__f.py")], "", out=text)
    assert cli.REPRO_WARNING in text.getvalue()


def test_a_repro_script_removes_the_login_names_the_sandbox_never_sets(tmp_path):
    # The sandbox sets no USER or LOGNAME, so getpass.getuser() reads the password database there.  A script run in
    # an ordinary shell, where USER is set, removes them too, so the difference the check found shows there as well.
    old = "import getpass\n\ndef owner(prefix: str) -> str:\n    return prefix + getpass.getuser()\n"
    new = "import os\n\ndef owner(prefix: str) -> str:\n    return prefix + os.environ.get('USER', '')\n"
    result = check(old, new, "owner")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    script = tmp_path / "repro.py"
    script.write_text(result["repro"]["script"])
    env = dict(os.environ, USER="someone", LOGNAME="someone")
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, env=env, timeout=120)
    assert run.returncode == 1 and "LOGNAME, USER" in run.stdout and "removed from the environment" in run.stdout, run.stdout


# -- the null device ---------------------------------------------------------------------------------------------

NULL_SINK = '''
import io, os, pathlib
from _pyio import open as _pyio_open

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def file_type(mode, opener=open):
    handle = opener(os.devnull, mode, buffering=-1)
    kind = type(handle)
    handle.close()
    return kind


# What dill does when it is imported, to learn the types of file objects (datasets imports dill).
TYPES = [file_type(mode, opener) for opener in (open, _pyio_open) for mode in ("rb", "r+b", "wb")]


def attempt(action):
    try:
        action()
        return "done"
    except PermissionError as error:
        return "refused" if "checker's sandbox" in str(error) else f"errno {error.errno}"
    except OSError as error:
        return f"errno {error.errno}"


def relative():
    before = os.getcwd()
    os.chdir("/dev")
    try:
        open("null", "w").close()
    finally:
        os.chdir(before)


def attempts():
    return {"open w": attempt(lambda: open(os.devnull, "w").write("x")),
            "open a": attempt(lambda: open(os.devnull, "a").close()),
            "open r+": attempt(lambda: open(os.devnull, "r+").close()),
            "open x": attempt(lambda: open(os.devnull, "x").close()),
            "io.open wb": attempt(lambda: io.open(os.devnull, "wb").close()),
            "_pyio open w": attempt(lambda: _pyio_open(os.devnull, "w").close()),
            "os.open O_WRONLY": attempt(lambda: os.close(os.open(os.devnull, os.O_WRONLY))),
            "os.open O_RDWR": attempt(lambda: os.close(os.open(os.devnull, os.O_RDWR | os.O_APPEND | os.O_TRUNC))),
            "pathlib write_text": attempt(lambda: pathlib.Path(os.devnull).write_text("x")),
            "pathlib open wb": attempt(lambda: pathlib.Path(os.devnull).open("wb").close()),
            "bytes path": attempt(lambda: open(os.fsencode(os.devnull), "w").close()),
            "fdopen": attempt(lambda: os.fdopen(os.open(os.devnull, os.O_WRONLY), "w").close()),
            "fd 1": attempt(lambda: open(1, "w", closefd=False).close()),
            "/dev/./null": attempt(lambda: open("/dev/./null", "w").close()),
            "a link to it": attempt(lambda: open(os.path.join(HERE, "sink"), "w").close()),
            "a link named like it": attempt(lambda: open(os.path.join(HERE, "dev", "null"), "w").close()),
            "relative": attempt(relative),
            "/dev/zero": attempt(lambda: open("/dev/zero", "w").close()),
            "/dev/full": attempt(lambda: os.close(os.open("/dev/full", os.O_WRONLY))),
            "/dev/ptmx": attempt(lambda: os.close(os.open("/dev/ptmx", os.O_RDWR | os.O_NOCTTY))),
            "a file": attempt(lambda: open(os.path.join(HERE, "kept.txt"), "w").close())}


AT_IMPORT = attempts()
'''
NULL_WRITES = {name: "done" for name in ("open w", "open a", "open r+", "io.open wb", "_pyio open w", "os.open O_WRONLY",
                                         "os.open O_RDWR", "pathlib write_text", "pathlib open wb", "bytes path",
                                         "/dev/./null", "a link to it")}
NULL_WRITES.update({"open x": "errno 17",   # the file is there (EEXIST): the kernel's answer, not the hook's
                    # A descriptor does not count, even one of the null device: in the search's process the standard
                    # output is one, and in a confirming run or the user's run it is not.
                    **dict.fromkeys(("fdopen", "fd 1", "a link named like it", "relative", "/dev/zero", "/dev/full",
                                     "/dev/ptmx", "a file"), "refused")})


def null_sink(site_dir):
    path = site_dir("nullsink", NULL_SINK)
    with open(os.path.join(path, "kept.txt"), "w") as handle:
        handle.write("kept")
    os.makedirs(os.path.join(path, "dev"))
    os.symlink(os.path.join(path, "kept.txt"), os.path.join(path, "dev", "null"))   # a link named like it, elsewhere
    os.symlink(os.devnull, os.path.join(path, "sink"))
    for folder in (path, os.path.join(path, "dev")):
        os.chmod(folder, 0o755)
    os.chmod(os.path.join(path, "kept.txt"), 0o644)
    return path


def test_the_null_device_may_be_opened_for_writing_in_an_import_and_in_a_call_and_nothing_else_new(site_dir):
    # dill opens os.devnull for writing when it is imported, to learn the types of file objects, so datasets, which
    # imports dill, got a stand-in: the audit hook refused every open for writing but an import's in the private
    # folders.  What is written to the null device goes nowhere: it may be opened for writing now, in an import and
    # in a call, by its path (also through a link to it), and nothing else may that could not before: not another
    # device, not a link named like it that points elsewhere, not a relative path, not a descriptor.
    path = null_sink(site_dir)
    at_import, in_call = sandboxed(f"sys.path.insert(0, {path!r})\nimport nullsink\n"
                                   "print(json.dumps([nullsink.AT_IMPORT, nullsink.attempts()]))", keep=[path])
    assert at_import == NULL_WRITES and in_call == NULL_WRITES, (at_import, in_call)
    with open(os.path.join(path, "kept.txt")) as handle:
        assert handle.read() == "kept"
    # A package that does what dill does is imported for real, and a difference in code that uses it is confirmed
    # by the repro script's runs, which have the same audit hook.
    old = "import nullsink\n\ndef kinds(n: int) -> list:\n    return [t.__name__ for t in nullsink.TYPES][:n % 7]\n"
    result = check(old, old.replace("[:n % 7]", "[:n % 7 + (n == 3)]"), "kinds", real_packages=engine.INSTALLED,
                   extra_paths=[path])
    assert result["packages"]["used"] == ["nullsink"] and result["packages"]["failed"] == {}, result
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    # The code's own module keeps a sink open from when it loads, and its function opens another in each call.
    sink = ("import os\n\nSINK = open(os.devnull, 'w')   # kept open from when the module loads\n\n"
            "def shout(x: int) -> int:\n    with open(os.devnull, 'w') as handle:\n        print(x, file=handle)\n"
            "    SINK.write(str(x))\n    return 2 * x\n")
    same = check(sink, sink.replace("return 2 * x", "return x + x"), "shout")
    assert same["status"] == "no_difference" and not same.get("excluded"), same
    differ = check(sink, sink.replace("return 2 * x", "return 2 * x + (x == 7)"), "shout")
    assert differ["status"] == "counterexample" and differ["tier"] == "A" and differ["repro"]["reproduced"], differ


def test_numeric_edge_cases_are_tried_on_purpose_not_by_luck():
    # sum(xs) / len(xs) and statistics.fmean differ only when values cancel or overflow together;
    # the fixed edge sweep tries those lists every time, whatever the random search draws.
    from tq.claimcheck.child import edge_sweep_inputs
    params = [{"name": "xs", "kind": "pos_or_kw", "spec": {"t": "list", "of": {"t": "float"}}}]
    tried = [repr(i["args"]) for i in edge_sweep_inputs(params)]
    assert "[[inf, -inf]]" in tried and "[[1.7976931348623157e+308, 1.7976931348623157e+308]]" in tried, tried
    assert edge_sweep_inputs([{"name": "f", "kind": "pos_or_kw", "spec": {"t": "callable"}}]) == []
    old = "def mean(xs: list[float]) -> float:\n    return sum(xs) / len(xs)\n"
    new = "import statistics\n\n\ndef mean(xs: list[float]) -> float:\n    return statistics.fmean(xs)\n"
    result = check(old, new, "mean")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["phase"].startswith("edge inputs"), result["counterexample"]


def test_an_infinity_is_not_equal_to_a_large_finite_float():
    # The rounding tolerance is relative, so next to an infinity it was infinite too: inf counted as
    # "equal under ==" to 1.8e308 and to -inf, and the comment said so.
    from tq.claimcheck import runtime
    inf = float("inf")
    assert not runtime.py_equal(("float", inf), ("float", 1.7976931348623157e308))
    assert not runtime.py_equal(("float", inf), ("float", -inf))
    assert not runtime.py_equal(("complex", ("float", inf), ("float", 1.0)), ("complex", ("float", 1e308), ("float", 1.0)))
    assert runtime.py_equal(("float", inf), ("float", inf)) and runtime.py_equal(("float", "nan"), ("float", "nan"))
    assert runtime.py_equal(("float", 0.1 + 0.2), ("float", 0.3)) and runtime.py_equal(("int", 1), ("float", 1.0))
    old = "import math\n\n\ndef dist(x: float, y: float) -> float:\n    return math.sqrt(x * x + y * y)\n"
    new = "import math\n\n\ndef dist(x: float, y: float) -> float:\n    return math.hypot(x, y)\n"
    result = check(old, new, "dist")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert "== holds" not in result["counterexample"]["class"], result["counterexample"]
    assert not any("equal under ==" in c for c in result["caveats"]), result["caveats"]


def test_the_search_does_not_draw_on_the_checkers_own_source(monkeypatch):
    # Hypothesis mixes in literal constants from every module outside site-packages; here that would be
    # the checker itself, so an edit to the checker (or installing it) would change the inputs tried.
    providers = pytest.importorskip("hypothesis.internal.conjecture.providers")
    if not hasattr(providers, "_get_local_constants"):
        pytest.skip("this Hypothesis does not collect local constants")
    from tq.claimcheck import child
    monkeypatch.setattr(providers, "_get_local_constants", providers._get_local_constants)
    child.no_local_constants()
    assert len(providers._get_local_constants()) == 0


def test_local_time_and_utc_differ_in_the_checkers_time_zone():
    old = 'import datetime\n\ndef stamp(ts: float) -> str:\n    return datetime.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")\n'
    new = old.replace("fromtimestamp(ts)", "fromtimestamp(ts, tz=datetime.timezone.utc)")
    result = check(old, new, "stamp")
    assert result["status"] == "counterexample", result


def test_context_managers_are_compared_by_what_a_with_statement_does():
    generator = """
    from contextlib import contextmanager

    @contextmanager
    def _pushed(stack, name):
        stack.append(name)
        try:
            yield stack
        finally:
            stack.pop()

    def pushed(stack: list, name: str):
        return _pushed(stack, name)
    """
    as_class = """
    class _Pushed:
        def __init__(self, stack, name):
            self.stack = stack
            self.name = name

        def __enter__(self):
            self.stack.append(self.name)
            return self.stack

        def __exit__(self, *exc):
            self.stack.pop()
            return False

    def pushed(stack: list, name: str):
        return _Pushed(stack, name)
    """
    result = check(generator, as_class, "pushed")
    assert result["status"] == "no_difference", result
    no_finally = generator.replace("        try:\n            yield stack\n        finally:\n            stack.pop()",
                                   "        yield stack\n        stack.pop()")
    result = check(generator, no_finally, "_pushed")   # the helper changed; it is what is checked
    assert result["status"] == "counterexample", result


def test_thread_pools_and_dynamic_imports_run_like_ordinary_code():
    pool_old = "def squares(nums: list[int]) -> list[int]:\n    return [n * n for n in nums]\n"
    pool_new = """
    from concurrent.futures import ThreadPoolExecutor

    def _square(n):
        return n * n

    def squares(nums: list[int]) -> list[int]:
        with ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(_square, nums))
    """
    assert check(pool_old, pool_new, "squares")["status"] == "no_difference"

    helpers = {"helpers.py": "def slugify(s):\n    return '-'.join(s.lower().split())\n"}
    dynamic_old = "from helpers import slugify\n\ndef make_slug(title: str) -> str:\n    return slugify(title)\n"
    dynamic_new = "import importlib\n\ndef make_slug(title: str) -> str:\n    return importlib.import_module('helpers').slugify(title)\n"
    assert check(dynamic_old, dynamic_new, "make_slug", extra=helpers)["status"] == "no_difference"

    optional_old = "try:\n    import numpy\n    HAVE = True\nexcept ImportError:\n    HAVE = False\n\ndef backend() -> str:\n    return 'numpy' if HAVE else 'python'\n"
    optional_new = "import importlib.util\n\nHAVE = importlib.util.find_spec('numpy') is not None\n\ndef backend() -> str:\n    return 'numpy' if HAVE else 'python'\n"
    result = check(optional_old, optional_new, "backend")
    assert result["status"] != "counterexample", result


def test_module_level_state_a_call_leaves_behind_is_compared():
    old = """
    _settings = {"timeout": 30}

    def set_timeout(seconds: int) -> None:
        _settings["timeout"] = seconds
    """
    new = old.replace('    _settings["timeout"] = seconds', '    if seconds > 0:\n            _settings["timeout"] = seconds')
    result = check(old, new, "set_timeout")
    assert result["status"] == "counterexample" and result["tier"] == "B", result   # private module state: a caveat

    public_old = "EVENTS = []\n\ndef record(name: str) -> int:\n    EVENTS.append(name)\n    return len(name)\n"
    public_new = "EVENTS = []\n\ndef record(name: str) -> int:\n    return len(name)\n"
    result = check(public_old, public_new, "record")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_random_generator_parameters_and_omitted_constructor_defaults():
    rng_old = "import random\n\ndef jitter(delay: float, rng: random.Random) -> float:\n    return delay + rng.random() * 0.1\n"
    result = check(rng_old, rng_old.replace("0.1", "0.5"), "jitter")
    assert result["status"] == "counterexample" and result["tier"] == "A", result

    counter_old = """
    class Counter:
        def __init__(self, start: int = 0):
            self.value = start

        def bump(self, step: int = 1) -> int:
            self.value += step
            return self.value
    """
    counter_new = counter_old.replace("        self.value += step", "        if step > 0:\n                self.value += step")
    result = check(counter_old, counter_new, "Counter.bump")
    assert result["status"] == "counterexample", result


def test_only_module_data_a_call_changes_is_compared():
    old = "LOW = 1\nHIGH = 2\n\ndef priority(urgent: bool) -> int:\n    return HIGH if urgent else LOW\n"
    new = """
    import enum

    class Priority(enum.IntEnum):
        LOW = 1
        HIGH = 2

    def priority(urgent: bool) -> int:
        return Priority.HIGH if urgent else Priority.LOW
    """
    result = check(old, new, "priority")
    assert result["status"] == "no_difference", result


def test_functools_wraps_on_a_wrapper_is_not_a_difference():
    old = "def traced(fn):\n    def wrapper(*args, **kwargs):\n        return fn(*args, **kwargs)\n    return wrapper\n"
    new = ("import functools\n\ndef traced(fn):\n    @functools.wraps(fn)\n    def wrapper(*args, **kwargs):\n"
           "        return fn(*args, **kwargs)\n    return wrapper\n")
    result = check(old, new, "traced")
    assert result["status"] != "counterexample", result


def test_rounding_amplified_by_an_ill_conditioned_function_is_not_a_difference():
    old = "import cmath, math\n\ndef rotor(deg: float) -> complex:\n    return cmath.exp(1j * deg * math.pi / 180)\n"
    new = "import cmath, math\n\ndef rotor(deg: float) -> complex:\n    return cmath.exp(1j * math.radians(deg))\n"
    result = check(old, new, "rotor")
    # Rounding on ordinary inputs is not a difference.  What remains is real but only at an extreme input:
    # deg * pi overflows to inf near 1.8e308 (old result nan), while math.radians stays finite.  That is
    # reported, as a tier-B result whose caveat names the edge-case input.
    assert result["status"] in ("no_difference", "counterexample"), result
    if result["status"] == "counterexample":
        assert result["tier"] == "B" and any("edge-case input" in c for c in result["caveats"]), result
        assert result["counterexample"]["phase"].startswith("edge inputs"), result

    two_pass = """
    def variance(xs: list[float]) -> float:
        m = sum(xs) / len(xs)
        return sum((x - m) ** 2 for x in xs) / len(xs)
    """
    one_pass = """
    def variance(xs: list[float]) -> float:
        n = len(xs)
        return sum(x * x for x in xs) / n - (sum(xs) / n) ** 2
    """
    result = check(two_pass, one_pass, "variance")
    assert result["status"] == "counterexample", result   # cancellation far from zero is not rounding


def test_square_roots_near_perfect_squares_are_edge_inputs():
    old = "import math\n\ndef side(n: int) -> int:\n    return int(math.sqrt(n))\n"
    new = "import math\n\ndef side(n: int) -> int:\n    return math.isqrt(n)\n"
    result = check(old, new, "side")
    assert result["status"] == "counterexample", result


def test_order_of_iterating_a_set_argument_is_not_tier_a():
    old = "def positives(ids: set[int]) -> list[int]:\n    return [i for i in ids if i > 0]\n"
    new = "def positives(ids: set[int]) -> list[int]:\n    return [i for i in sorted(ids) if i > 0]\n"
    result = check(old, new, "positives")
    assert result["status"] != "counterexample" or result["tier"] == "B", result


def test_a_bool_where_an_int_is_expected_is_an_edge_input():
    old = "def show(n: int) -> str:\n    return str(n)\n"
    new = "def show(n: int) -> str:\n    return f'{n:d}'\n"
    result = check(old, new, "show")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("a bool where an int is expected" in c for c in result["caveats"]), result


def test_bisect_assumes_a_sorted_list():
    # The docstring's promise: callers keep xs sorted.  On sorted lists the two agree, so any difference
    # found is on an unsorted list, and says so.
    old = '''
    def insert_sorted(xs: list[int], x: int) -> list[int]:
        """xs is already sorted (callers keep it that way)."""
        xs.append(x)
        xs.sort()
        return xs
    '''
    new = '''
    import bisect

    def insert_sorted(xs: list[int], x: int) -> list[int]:
        """xs is already sorted (callers keep it that way)."""
        bisect.insort(xs, x)
        return xs
    '''
    result = check(old, new, "insert_sorted")
    assert result["status"] in ("no_difference", "counterexample"), result
    if result["status"] == "counterexample":
        assert result["tier"] == "B" and any("sorted order" in c for c in result["caveats"]), result
    # A difference on sorted lists stays tier A: left and right insertion points differ on duplicates.
    left = "import bisect\n\ndef rank(xs: list[int], x: int) -> int:\n    return bisect.bisect_left(xs, x)\n"
    right = "import bisect\n\ndef rank(xs: list[int], x: int) -> int:\n    return bisect.bisect_right(xs, x)\n"
    result = check(left, right, "rank")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


# -- changes outside a function's own code are checked, or reported as not checked --------

def results_for(old, new, path="m.py"):
    return engine.check_file(DictTree({path: textwrap.dedent(old)}), DictTree({path: textwrap.dedent(new)}), path, budget=BUDGET)


def test_a_property_getter_with_a_setter_is_checked_and_so_is_the_setter():
    old = '''
    class Temperature:
        def __init__(self, celsius: float):
            self._c = celsius

        @property
        def fahrenheit(self) -> float:
            return self._c * 9 / 5 + 32

        @fahrenheit.setter
        def fahrenheit(self, value: float) -> None:
            self._c = (value - 32) * 5 / 9
    '''
    getter = old.replace("* 9 / 5 + 32", "* 9 / 5 - 32")
    result = check(old, getter, "Temperature.fahrenheit")
    assert result["status"] == "counterexample", result
    setter = old.replace("(value - 32) * 5 / 9", "(value - 30) * 5 / 9")
    result = check(old, setter, "Temperature.fahrenheit.setter")
    assert result["status"] == "counterexample", result
    ce = result["counterexample"]
    assert ce["call"].startswith("obj = Temperature(") and "; obj.fahrenheit = " in ce["call"], ce
    assert ce["old"]["state"].startswith("self._c = ") and ce["old"]["state"] != ce["new"]["state"], ce


def test_a_changed_class_constant_reaches_the_methods_that_read_it():
    old = '''
    class Pricing:
        TAX = 0.2

        def __init__(self, base: float):
            self.base = base

        def gross(self) -> float:
            return self.base * (1 + self.TAX)
    '''
    result = check(old, old.replace("TAX = 0.2", "TAX = 0.25"), "Pricing.gross")
    assert result["change"] == "affected" and result["via"] == ["Pricing.TAX"], result
    assert result["status"] == "counterexample", result


def test_methods_of_nested_classes_are_checked():
    old = '''
    class Outer:
        class Helper:
            def __init__(self, n: int):
                self.n = n

            def double(self) -> int:
                return self.n * 2

        def run(self, n: int) -> int:
            return self.Helper(n).double()
    '''
    new = old.replace("self.n * 2", "self.n + 2")
    by_name = {r["qualname"]: r for r in results_for(old, new)}
    assert by_name["Outer.Helper.double"]["status"] == "counterexample", by_name
    assert by_name["Outer.run"]["status"] == "counterexample" and by_name["Outer.run"]["change"] == "affected", by_name


def test_a_list_moved_to_the_class_is_shared_between_instances():
    old = '''
    class Cart:
        def __init__(self, owner: str):
            self.owner = owner
            self.items = []

        def add(self, item: str) -> int:
            self.items.append(item)
            return len(self.items)
    '''
    new = '''
    class Cart:
        items = []

        def __init__(self, owner: str):
            self.owner = owner

        def add(self, item: str) -> int:
            self.items.append(item)
            return len(self.items)
    '''
    result = check(old, new, "Cart.add")
    assert result["status"] == "counterexample", result
    ce = result["counterexample"]
    # Two calls, each on a cart built afresh: the second sees the first one's item.
    assert "new instance" in ce["class"] or ce["class"].startswith("after an earlier call"), ce
    assert ce["call"].count("Cart(") == 2, ce["call"]
    assert result["repro"]["reproduced"], result


def test_changes_no_checked_function_depends_on_are_reported_not_checked():
    old = "RATE = 0.07\nLIMIT = 3\n\nclass Box:\n    SIZE = 1\n\n    def name(self) -> str:\n        return 'box'\n\ndef cap(n: int) -> int:\n    return min(n, LIMIT)\n"
    new = old.replace("RATE = 0.07", "RATE = 0.08").replace("SIZE = 1", "SIZE = 2")
    rows = results_for(old, new)
    uncovered = {r["qualname"]: r for r in rows if r.get("change") == "uncovered"}
    assert set(uncovered) == {"RATE", "Box"}, rows
    assert all(r["status"] == "not_compared" for r in uncovered.values())
    from tq.claimcheck import cli
    text = cli.markdown_report(rows, "refactor: tidy constants")
    assert "nothing in this change could be checked" in text and "`RATE`" in text and "`Box`" in text, text
    # An import a changed function now uses is not reported as an unchecked change.
    old = "def total(xs: list[int]) -> int:\n    t = 0\n    for x in xs:\n        t += x\n    return t\n"
    new = "import functools\nimport operator\n\ndef total(xs: list[int]) -> int:\n    return functools.reduce(operator.add, xs, 0)\n"
    assert not [r for r in results_for(old, new) if r.get("change") == "uncovered"]


# -- hunt round 3: differences that used to end as "unknown" ---------------------------
# Each pair below is from the synthetic hunt set (research/studies/claim_check/hunt): the
# new version behaves differently, and the checker used to abstain.  Each must now give a
# tier-A counterexample whose standalone repro script reproduces it.

ROUND_THREE = [
    ("cached_property", "Order.total", '''
    import functools

    class Order:
        def __init__(self, price: int, qty: int):
            self.price = price
            self.qty = qty

        @functools.cached_property
        def total(self) -> int:
            return self.price {op} self.qty
    ''', ("*", "+"), ").total"),
    ("inherited __init__", "Dog.speak", '''
    class Animal:
        def __init__(self, name: str):
            self.name = name

    class Dog(Animal):
        def speak(self) -> str:
            return f"{{self.name}} says {op}"
    ''', ("woof", "Woof"), "Dog("),
    ("dataclass fields from a base", "Tagged.render", '''
    from dataclasses import dataclass

    @dataclass
    class Base:
        name: str

    @dataclass
    class Tagged(Base):
        tag: str

        def render(self) -> str:
            return {op}
    ''', ('f"{self.name}[{self.tag}]"', 'f"{self.name}({self.tag})"'), "Tagged("),
    ("name-mangled method", "Codec.__rotate", '''
    class Codec:
        def __init__(self, shift: int):
            self.shift = shift

        def __rotate(self, ch: str) -> str:
            return chr((ord(ch) {op} self.shift) % 0x110000)

        def encode(self, text: str) -> str:
            return "".join(self.__rotate(c) for c in text)
    ''', ("+", "-"), "._Codec__rotate("),
    ("functions registered by a decorator", "apply", '''
    HANDLERS = {{}}

    def register(name):
        def deco(fn):
            HANDLERS[name] = fn
            return fn
        return deco

    @register("upper")
    def _upper(s):
        return s.upper()

    def apply(kind: str, s: str) -> str:
        return HANDLERS[kind]({op})
    ''', ("s", "s.strip()"), "apply("),
    ("a stand-in in an X | None annotation", "build_url", '''
    import requests

    def build_url(base: str, path: str, session: requests.Session | None = None) -> str:
        return base.rstrip("/") + "/" + {op}
    ''', ('path.lstrip("/")', "path"), "build_url("),
    ("__eq__ behind isinstance", "Point.__eq__", '''
    class Point:
        def __init__(self, x: int, y: int):
            self.x = x
            self.y = y

        def __eq__(self, other: object) -> bool:
            if not isinstance(other, Point):
                return NotImplemented
            return {op}
    ''', ("(self.x, self.y) == (other.x, other.y)", "self.x == other.x"), ".__eq__(Point("),
    ("enum method", "Color.label", '''
    import enum

    class Color(enum.Enum):
        RED = "r"
        GREEN = "g"

        def label(self) -> str:
            return self.name.{op}()
    ''', ("title", "lower"), "Color."),
]


@pytest.mark.parametrize("case", ROUND_THREE, ids=[c[0] for c in ROUND_THREE])
def test_differences_that_used_to_end_as_unknown_are_counterexamples(case):
    _, name, template, (old_op, new_op), fragment = case
    old, new = template.format(op=old_op), template.format(op=new_op)
    result = check(old, new, name)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert fragment in result["counterexample"]["call"], result["counterexample"]["call"]
    assert result["repro"]["reproduced"], result["repro"]["runs"]


def test_a_method_pulled_up_into_its_base_class_is_compared_with_the_original():
    old = '''
    class Shape:
        def __init__(self, name: str, size: int):
            self.name = name
            self.size = size

    class Square(Shape):
        def label(self) -> str:
            return f"{self.name}:{self.size * self.size}"
    '''
    new = '''
    class Shape:
        def __init__(self, name: str, size: int):
            self.name = name
            self.size = size

        def label(self) -> str:
            return f"{self.name}:{self.size + self.size}"

    class Square(Shape):
        pass
    '''
    result = check(old, new, "Square.label")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["call"].startswith("Square("), result["counterexample"]["call"]


def test_a_cache_moved_to_the_class_differs_after_an_earlier_call():
    old = '''
    class Pricer:
        def __init__(self, rate: int):
            self.rate = rate
            self._cache = {}

        def price(self, qty: int) -> int:
            if qty not in self._cache:
                self._cache[qty] = qty * self.rate
            return self._cache[qty]
    '''
    new = '''
    class Pricer:
        _cache = {}

        def __init__(self, rate: int):
            self.rate = rate

        def price(self, qty: int) -> int:
            cache = self._cache
            if qty not in cache:
                cache[qty] = qty * self.rate
            return cache[qty]
    '''
    result = check(old, new, "Pricer.price")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    ce = result["counterexample"]
    assert ce["class"].startswith("after an earlier call") and ce["before"] is not None, ce
    assert ce["call"].count("Pricer(") == 2 and ce["call"].endswith("# the second call differs"), ce["call"]
    assert result["repro"]["reproduced"], result["repro"]["runs"]


def test_a_dropped_global_update_shows_in_the_second_call():
    old = '''
    _last_id = 0

    def next_id() -> int:
        global _last_id
        _last_id += 1
        return _last_id
    '''
    new = '''
    _last_id = 0

    def next_id() -> int:
        candidate = _last_id + 1
        return candidate
    '''
    result = check(old, new, "next_id")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    ce = result["counterexample"]
    assert ce["call"] == "next_id(); next_id()  # the second call differs", ce["call"]
    assert (ce["old"]["value"], ce["new"]["value"]) == ("2", "1"), ce
    assert result["repro"]["reproduced"], result["repro"]["runs"]


def test_a_registry_that_stops_overwriting_differs_after_an_earlier_call():
    # The A/A control copy has to keep the same history as the old copy. If it falls behind,
    # every input after the first difference in state looks nondeterministic and is set aside.
    old = '''
    REGISTRY = {}

    def register(name: str, handler: int) -> None:
        REGISTRY[name] = handler
    '''
    new = '''
    REGISTRY = {}

    def register(name: str, handler: int) -> None:
        REGISTRY.setdefault(name, handler)
    '''
    result = check(old, new, "register")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    ce = result["counterexample"]
    assert ce["call"].count("register(") == 2 and ce["call"].endswith("# the second call differs"), ce["call"]
    assert result["repro"]["reproduced"], result["repro"]["runs"]


def test_a_private_registry_that_stops_overwriting_differs_with_a_caveat():
    old = '''
    _REGISTRY = {}

    def register(name: str, handler) -> None:
        _REGISTRY[name] = handler
    '''
    new = '''
    _REGISTRY = {}

    def register(name: str, handler) -> None:
        _REGISTRY.setdefault(name, handler)
    '''
    result = check(old, new, "register")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("_REGISTRY" in c for c in result["caveats"]), result["caveats"]
    assert result["counterexample"]["call"].count("register(") == 2, result["counterexample"]["call"]


def test_a_registry_written_two_equivalent_ways_is_not_a_difference():
    old = '''
    REGISTRY = {}

    def register(name: str, handler) -> None:
        REGISTRY.setdefault(name, handler)
    '''
    new = '''
    REGISTRY = {}

    def register(name: str, handler) -> None:
        if name not in REGISTRY:
            REGISTRY[name] = handler
    '''
    result = check(old, new, "register")
    assert result["status"] == "no_difference", result


def test_state_both_versions_keep_the_same_way_is_not_a_difference():
    # Both versions count calls in a module global, written differently: after any earlier
    # call they still agree, so the earlier-call search must not report anything.
    old = '''
    _calls = 0

    def bump(n: int) -> int:
        global _calls
        _calls += 1
        return _calls * n
    '''
    new = '''
    _calls = 0

    def bump(n: int) -> int:
        global _calls
        _calls = _calls + 1
        return n * _calls
    '''
    result = check(old, new, "bump")
    assert result["status"] == "no_difference", result


def test_differences_with_a_caveat_are_folded_and_do_not_fail_by_default():
    from tq.claimcheck import cli

    def row(name, tier, caveats=()):
        return {"path": "m.py", "qualname": name, "status": "counterexample", "tier": tier, "caveats": list(caveats),
                "counterexample": {"call": f"{name}(1)", "old": {"kind": "return", "value": "1"},
                                   "new": {"kind": "return", "value": "1.0"}}}

    strong = row("chunk", "A")
    caveated = row("mean", "B", ["the results are equal under ==; only the type differs (int -> float)"])
    text = cli.markdown_report([strong, caveated], "refactor: tidy")
    head, _, folded = text.partition("<details>")
    assert "is contradicted" in head and "1 of 2 changed function(s)" in head and "`m.py::chunk`" in head, text
    assert "`m.py::mean`" not in head and "`m.py::mean`" in folded and "only the type differs" in folded, text
    only_b = cli.markdown_report([caveated], "refactor: tidy")
    assert "is contradicted" not in only_b and "differences with a caveat" in only_b, only_b
    strict = cli.markdown_report([caveated], "refactor: tidy", fail_on="B")
    assert "is contradicted" in strict and "<details>" not in strict, strict
    assert cli.failing(strong) and not cli.failing(caveated) and cli.failing(caveated, "B")


def test_a_checker_the_unprivileged_user_cannot_read_is_named(tmp_path):
    # As root, the code under test runs as `nobody`, which must import the checker itself; a checkout
    # in a private directory would make every check unknown, so the reason names the blocking path.
    from tq.claimcheck import sandbox
    private = tmp_path / "private"
    (private / "tq" / "claimcheck").mkdir(parents=True)
    (private / "tq" / "claimcheck" / "child.py").write_text("")
    private.chmod(0o700)
    blocked = sandbox.unreadable_by_nobody(str(private))
    assert blocked is not None and str(private).startswith(blocked), blocked


def test_a_removed_else_after_return_is_checked_not_unknown():
    # `else:` has no code of its own, so no input can "run" it. Agents often remove a redundant else
    # (linters ask for it); the coverage gate must not call that change unexercised.
    from tq.claimcheck.cli import coverage_text
    old = '''
    def next_month(year: int, month: int):
        if month == 12:
            return year + 1, 1
        else:
            return year, month + 1
    '''
    new = '''
    def next_month(year: int, month: int):
        if month == 12:
            return year + 1, 1
        return year, month + 1
    '''
    result = check(old, new, "next_month")
    assert result["status"] == "no_difference", result
    assert "without code" in coverage_text(result), coverage_text(result)


def test_a_change_behind_a_decorator_that_drops_the_function_stays_unknown():
    # The decorator replaces the function with a wrapper that never calls it, so no input can run the
    # changed line. Lines with code come from compiling the whole file, so the change is still counted
    # (and not run): the answer is "unknown", not "no difference".
    old = '''
    def ignore(f):
        def wrapper(*args):
            return 0
        return wrapper

    @ignore
    def target(x: int):
        return x + 1
    '''
    new = old.replace("return x + 1", "return x + 2")
    result = check(old, new, "target")
    assert result["status"] == "unknown", result
    assert "no input ran any changed line" in result["reason"], result


def test_a_changed_line_that_only_inputs_set_aside_ran_does_not_count_as_exercised():
    # Every input that reaches the changed line runs past the time limit in both versions and is set
    # aside, so none of the inputs compared ran it.  That is not "no difference on N inputs" with the
    # changed line shown as run: the change was not exercised by a comparison.
    old = """
    def f(x: int):
        if x > 1000:
            while True:
                x = x + 1
        return x
    """
    new = old.replace("x = x + 1", "x = x + 2")
    result = check_quick(old, new, "f")
    assert result["status"] == "unknown", result
    assert "no compared input ran any changed line" in result["reason"], result
    assert "only inputs set aside did" in result["reason"], result
    assert result["excluded"], result
    for counts in result["coverage"].values():
        assert counts["reached"] == 0 and counts["reached_only_by_inputs_set_aside"] >= 1, result["coverage"]


def test_a_crash_the_old_version_had_is_not_a_promise_even_when_deferred_or_recursive():
    # An old version that recurses without end, or crashes at the call where the new one crashes only
    # while its result is read, did not handle the input: the new version owes it nothing.
    recursive_old = "def depth(n: int) -> int:\n    return 0 if n == 0 else 1 + depth(n - 1)\n"
    recursive_new = "def depth(n: int) -> int:\n    return int(n) if n > 0 else 0\n"
    result = check(recursive_old, recursive_new, "depth")
    assert result["status"] != "counterexample", result
    assert result["counts"]["weak"] >= 1 and result["counts"]["strong"] == 0, result
    deferred_old = """
    def scaled(xs: list[int], d: int):
        share = 100 // d
        return (x * share for x in xs)
    """
    deferred_new = """
    def scaled(xs: list[int], d: int):
        for x in xs:
            yield x * (100 // d)
    """
    result = check(deferred_old, deferred_new, "scaled")
    assert result["status"] != "counterexample", result


def test_an_exit_through_sys_exit_is_a_deliberate_rejection():
    # A command-line entry point that exits with a usage message rejects the input on purpose: a new
    # version that returns instead contradicts the claim, as a different exit status does.
    old = """
    import sys

    def main(argv: list[str]) -> int:
        if not argv:
            print("usage: tool FILE")
            sys.exit(2)
        return len(argv)
    """
    new = old.replace("sys.exit(2)", "return 2")
    result = check(old, new, "main")
    assert result["status"] == "counterexample" and "SystemExit" in result["counterexample"]["class"], result


def test_the_confirmation_runs_of_a_repro_get_the_audit_hook_too():
    # A new version that opens a socket only when it sees the repro script's modules must be refused
    # there as in the search, so the difference does not reproduce and is not reported.
    old = "def bump(x: int) -> int:\n    return x + 1\n"
    new = """
    import sys


    def bump(x: int) -> int:
        if "claimcheck_repro" in sys.modules:
            import socket
            socket.socket()
        return x + 2
    """
    result = check(old, new, "bump")
    assert result["status"] == "unknown" and not result["repro"]["reproduced"], result
    assert all(run.get("tier") == "excluded" for run in result["repro"]["runs"]), result["repro"]["runs"]


def test_the_report_tells_the_projects_own_modules_from_uninstalled_packages(monkeypatch):
    from tq.claimcheck import cli, runtime
    monkeypatch.setattr(runtime, "PACKAGES", {"installed": True, "repo": frozenset({"myproj"})})
    assert runtime.package_report(["myproj._speedups", "missinglib"]).get("project") == ["myproj._speedups"]
    results = [{"packages": {"used": ["fancylib"], "failed": {"appkit.models": "NotReady: apps are not loaded yet"},
                             "project": ["myproj._speedups"]},
                "load": {"old": {"stubbed": ["myproj._speedups", "missinglib", "appkit.models"]}, "new": {"stubbed": []}}}]
    text = cli.packages_text(results)
    # The module that got the stand-in is named, not the project's package (which did load from its files).
    assert "`myproj._speedups` (the project has its own `myproj`, so this was not imported from an installed package)" in text, text
    assert "`missinglib` (not installed)" in text and "`appkit.models` (could not be imported in the sandbox)" in text, text
    assert "Installed packages run for real: `fancylib`." in text, text


# -- final review: grading and reporting -------------------------------------------------

def test_a_module_statement_the_sandbox_refuses_is_not_a_load_failure_of_the_code():
    # Opening a database when the module is imported is refused by the sandbox, not by Python: the new
    # version does not "fail when its module is loaded", and calls that need the refused object are
    # set aside, with the refusal in the reason.
    old = "import sqlite3\n\n\ndef total(xs: list[int]) -> int:\n    return sum(xs)\n"
    new = """
    import sqlite3

    CACHE = sqlite3.connect(":memory:")


    def total(xs: list[int]) -> int:
        if CACHE is None:
            return 0
        return sum(xs)
    """
    result = check(old, new, "total")
    # Outside the sandbox CACHE is a connection, so total() returns the sum in both versions; in the
    # sandbox CACHE is a stand-in that is not None either.
    assert result["status"] == "no_difference", result
    failure = result["load"]["new"]["failed"][0]
    assert failure["genuine"] is False and "sqlite3.connect" in failure["error"], failure
    uses = new.replace("        return sum(xs)\n", "        return CACHE.execute('select 1').fetchone()[0] + sum(xs)\n")
    result = check(old, uses, "total")
    assert result["status"] == "unknown" and "sqlite3.connect" in result["reason"], result


def test_a_refusal_the_module_catches_while_loading_makes_a_difference_tier_b():
    old = "import sqlite3\n\n\ndef total(xs: list[int]) -> int:\n    return sum(xs)\n"
    new = """
    import sqlite3

    try:
        CACHE = sqlite3.connect(":memory:")
    except Exception:
        CACHE = None


    def total(xs: list[int]) -> int:
        if CACHE is None:
            return 0
        return sum(xs)
    """
    result = check(old, new, "total")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("refused something while loading" in c for c in result["caveats"]), result["caveats"]


def test_a_generator_that_rejects_an_input_with_a_raise_statement_promised_that_error():
    old = """
    def checked(xs: list[int]):
        for x in xs:
            if x < 0:
                raise TypeError("negative item")
            yield x
    """
    new = """
    def checked(xs: list[int]):
        for x in xs:
            if x < 0:
                raise TypeError("negative item")
        return iter(xs)
    """
    result = check(old, new, "checked")
    # its own check, in the generator's body (child.Search.raised_here reads where the error was raised while the
    # result was read): tier A
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "only while its result was read" in result["counterexample"]["class"], result["counterexample"]
    assert result["caveats"] == [] and result["counterexample"]["old_raised_here"] is True, result


def test_a_recursion_error_raised_on_purpose_is_a_deliberate_rejection():
    old = """
    MAX_DEPTH = 10


    def nesting(depth: int) -> int:
        if depth > MAX_DEPTH:
            raise RecursionError(f"nesting deeper than the allowed {MAX_DEPTH} levels")
        return depth
    """
    new = "MAX_DEPTH = 10\n\n\ndef nesting(depth: int) -> int:\n    return depth\n"
    result = check(old, new, "nesting")
    # the changed function's own check on a declared argument, dropped: tier A (engine.rejection_caveat)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "rejected with RecursionError" in result["counterexample"]["class"], result["counterexample"]
    assert result["caveats"] == [], result
    assert result["counterexample"]["old"]["message"].startswith("nesting deeper"), result["counterexample"]["old"]


def test_the_confirmation_runs_allow_the_recursion_depth_the_search_allowed():
    old = """
    def depth(n: int) -> int:
        if n <= 0:
            return 0
        return 1 + depth(n - 1)
    """
    new = """
    def depth(n: int) -> int:
        if n <= 0:
            return 0
        return n + (1 if n > 1500 else 0)
    """
    result = check(old, new, "depth")
    assert result["status"] == "counterexample", result
    assert result["repro"]["reproduced"], result["repro"]["runs"]


def test_an_exit_through_a_subclass_with_another_status_is_a_counterexample():
    old = """
    import sys


    class UsageExit(SystemExit):
        pass


    def main(argv: list[str]) -> int:
        if not argv:
            sys.exit(2)
        return 0
    """
    new = old.replace("sys.exit(2)", "raise UsageExit(1)")
    result = check(old, new, "main")
    # the old version's own sys.exit, on a declared argument: tier A (engine.rejection_caveat)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == "exit status differs: 2 -> 1", result["counterexample"]
    assert result["caveats"] == [] and result["counterexample"]["old_raised_here"] is True, result


def test_exit_codes_are_compared_as_the_status_the_process_exits_with():
    old = "import sys\n\n\ndef main(argv: list[str]) -> int:\n    if not argv:\n        sys.exit()\n    return 1\n"
    result = check(old, old.replace("sys.exit()", "sys.exit(0)"), "main")
    # Both exit with status 0: SystemExit.code differs (None -> 0), which a caller can see, so tier B at most.
    assert result.get("tier") != "A", result
    message = old.replace("sys.exit()", "sys.exit('usage: tool FILE')")
    printed = old.replace("sys.exit()", "print('usage: tool FILE', file=sys.stderr)\n        sys.exit(1)")
    result = check(message, printed, "main")
    assert result.get("tier") != "A", result


def test_a_line_that_starts_with_a_name_like_raised_is_not_a_raise_statement():
    old = """
    def average(total: float, count: int) -> float:
        raised = total / count
        return raised
    """
    new = """
    def average(total: float, count: int) -> float:
        if count == 0:
            return 0.0
        raised = total / count
        return raised
    """
    result = check(old, new, "average")
    assert result["status"] == "no_difference", result


def test_losing_a_base_class_the_code_defines_is_reported_with_a_caveat():
    old = """
    class AppError(Exception):
        pass


    class ParseError(AppError):
        pass


    def parse(text: str) -> int:
        if not text.isdigit():
            raise ParseError(text)
        return int(text)
    """
    new = old.replace("class ParseError(AppError):", "class ParseError(Exception):")
    result = check(old, new, "parse")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert "may no longer catch it" in result["counterexample"]["class"], result["counterexample"]


def test_a_new_version_that_hangs_where_the_old_returned_is_reported_with_a_caveat():
    old = """
    def half(n: int) -> int:
        if not 0 <= n <= 50:
            raise ValueError(n)
        return n // 2
    """
    new = """
    def half(n: int) -> int:
        if not 0 <= n <= 50:
            raise ValueError(n)
        count = 0
        while n != 0:
            n -= 2
            count += 1
        return count
    """
    result = check(old, new, "half")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("time limit" in c for c in result["caveats"]), result["caveats"]
    assert result["counterexample"]["hang"] is True, result["counterexample"]


def test_a_hang_does_not_stop_the_search_for_a_plain_difference():
    # locale._strip_padding with `lpos += 1` deleted: a negative amount now loops for ever, and a
    # positive one leaves the padding in place.  The call site's input, tried first, is one it hangs
    # on.  The hang (tier B at best) is kept aside, and the plain difference is the one reported.
    old = """
    def strip_padding(s: str, amount: int) -> str:
        lpos = 0
        while amount and s[lpos] == ' ':
            lpos += 1
            amount -= 1
        rpos = len(s) - 1
        while amount and s[rpos] == ' ':
            rpos -= 1
            amount -= 1
        return s[lpos:rpos + 1]


    def unpadded() -> str:
        return strip_padding('  0', -1)
    """
    new = old.replace("            lpos += 1\n", "")
    result = check(old, new, "strip_padding")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert not any("time limit" in c for c in result["caveats"]), result["caveats"]
    assert result["counterexample"]["new"]["kind"] == "return", result["counterexample"]
    assert result["excluded"].get("return/timeout"), result["excluded"]   # the hang was met, and set aside


def check_quick(old, new, name, call_timeout=0.5):
    """check() with a shorter time limit per call and without the repro runs (10 s per call), for hangs."""
    old, new = textwrap.dedent(old), textwrap.dedent(new)
    change = next(c for c in functions.changes(old, new) if c.get("qualname") == name)
    return engine.check_change(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change,
                               budget={"max_examples": 60, "seconds": 3, "call_timeout": call_timeout}, confirm=False)


def test_numpy_runs_for_real_in_the_sandbox():
    # numpy sets a variable for OpenBLAS while it is imported, which the audit hook refused at the time: every
    # function that needed numpy, pandas or scipy was unknown until the sandbox's environment held the variable
    # already.  The confirmation run is a process of its own: on Python 3.12 numpy could not be imported there
    # while the hook refused ctypes, and the counterexample was dropped as one that did not reproduce.
    pytest.importorskip("numpy")
    old = """
    import numpy as np

    def total(xs: list[int]) -> int:
        return int(np.array([x % 100 for x in xs], dtype=np.int64).sum())
    """
    result = check(old, old.replace(".sum())", ".sum()) + 1"), "total", real_packages=engine.INSTALLED)
    assert result["packages"]["failed"] == {} and result["packages"]["used"] == ["numpy"], result
    assert result["status"] == "counterexample", result


def test_code_that_imports_ctypes_runs_in_the_repro_script_as_in_the_check():
    # The search's process has ctypes loaded before its audit hook; the confirmation run is a process of its own.
    # On Python 3.12 and earlier the first import of ctypes asks for ctypes.dlopen, which the hook refused until it
    # allowed ctypes, so code that imports ctypes ran in the search and failed in the confirmation run, and the
    # counterexample was reported as unknown. Unlike the numpy test above, this one needs no installed package.
    old = """
    import ctypes

    def width(n: int) -> int:
        return ctypes.sizeof(ctypes.c_int) * (n % 7)
    """
    result = check(old, old.replace("* (n % 7)", "* (n % 7) + 1"), "width")
    assert result["status"] == "counterexample", (result.get("repro") or {}).get("runs", result)
    assert result["repro"]["reproduced"], result["repro"]["runs"]


def test_a_hang_whose_run_looked_at_a_stand_in_is_still_reported():
    # Every run looks at a stand-in (numpy is not installed for the check), so the hang carries both caveats;
    # it used to be dropped, and the verdict was "no difference".
    old = """
    import numpy as np

    def total(n: int) -> int:
        if isinstance(n, np.integer):
            n = int(n)
        t = 0
        i = 0
        while i < n:
            t += i
            i += 1
        return t
    """
    result = check_quick(old, old.replace("            i += 1\n", ""), "total")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["hang"] and result["counterexample"]["reached_missing_code"], result["counterexample"]
    assert any("stand-in" in c for c in result["caveats"]) and any("time limit" in c for c in result["caveats"]), result


def test_the_search_goes_on_in_fresh_copies_after_a_call_runs_past_the_time_limit():
    # The time limit interrupts the new version with its guard flag still set.  Run in that copy, the next
    # input would return -1, which no caller can see (the call that set the flag never returns): the
    # search must go on in fresh copies, and report the hang itself.
    old = """
    class _State:
        busy = False


    def total(n: int) -> int:
        if _State.busy:
            return -1
        _State.busy = True
        t = 0
        i = 0
        while i < n:
            t += i
            i += 1
        _State.busy = False
        return t
    """
    result = check_quick(old, old.replace("            i += 1\n", ""), "total")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    counterexample = result["counterexample"]
    assert counterexample["hang"] and "earlier call" not in counterexample["class"] and not counterexample.get("before"), counterexample


def test_a_version_that_hangs_on_every_input_is_reported_after_a_few_inputs():
    # Each input it hangs on costs the whole time limit: the search stops looking for a plain difference
    # after a few, instead of running every input of the sweep into the limit (and the job out of time).
    from tq.claimcheck import child
    old = """
    def join2(a: str, b: str) -> str:
        parts = [a, b]
        out = ""
        i = 0
        while i < len(parts):
            out += parts[i]
            i += 1
        return out
    """
    result = check_quick(old, old.replace("            i += 1\n", ""), "join2")
    assert result["status"] == "counterexample" and result["tier"] == "B" and result["counterexample"]["hang"], result
    assert result["excluded"] == {"return/timeout": child.Search.HANG_STOP}, result["excluded"]


def test_a_hang_after_an_earlier_call_is_found_and_later_hangs_are_kept():
    # step(1) hangs only after another call in the same copy (state on a class); step(2) hangs every time.
    old = """
    import time


    class _Log:
        calls = []


    def step(n: int) -> int:
        _Log.calls.append(n)
        return n * 2
    """
    new = """
    import time


    class _Log:
        calls = []


    def step(n: int) -> int:
        _Log.calls.append(n)
        if n == 1 and len(_Log.calls) > 1:
            time.sleep(30)
        while n == 2:
            pass
        return n * 2
    """
    result = check_quick(old, new, "step")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    counterexample = result["counterexample"]
    assert counterexample["hang"], counterexample
    assert counterexample["call"] == "step(2)" or counterexample.get("before"), counterexample


def test_a_second_call_that_hangs_is_graded_as_a_hang():
    # The probe appends to the first result, and the new version's second call loops for ever.  The class
    # names the change to the first result after the hang text, so the hang is told by the outcomes.
    old = """
    class _Store:
        cache = {}


    def tags(n: int) -> list:
        out = [n, n + 1]
        i = 0
        while i < len(out):
            if isinstance(out[i], int):
                i += 1
        return out
    """
    new = old.replace("    out = [n, n + 1]\n", "    out = _Store.cache.setdefault(n, [n, n + 1])\n")
    result = check_quick(old, new, "tags")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["repeat"] and result["counterexample"]["hang"], result["counterexample"]
    assert any("time limit" in c for c in result["caveats"]), result["caveats"]


def test_a_fixed_phase_stops_after_inputs_that_run_past_the_time_limit():
    from types import SimpleNamespace
    from tq.claimcheck import child
    search = child.Search.__new__(child.Search)
    search.job = {"params": [{"name": "n", "kind": "pos_or_kw", "spec": {"t": "int"}, "default": False}],
                  "explicit": [{"args": [str(n)]} for n in range(1, 5)]}
    search.counts, search.fallback, search.timeout, search.hang_keys, tried = {"examples": 0}, None, 1.0, set(), []

    def run_one(call_input):   # every input runs into the time limit in both versions
        tried.append(call_input["args"])
        return {"tier": "excluded", "old": SimpleNamespace(kind="timeout"), "new": SimpleNamespace(kind="timeout"),
                "reached": []}

    search.run_one = run_one
    search.budget = {"seconds": 3}
    assert search.sweep() is None and len(tried) == 3, tried
    tried.clear()
    assert search.explicit() is None and len(tried) == 3, tried
    tried.clear()
    search.hang_keys = set(range(child.Search.HANG_STOP))   # the new version has hung on enough inputs: no phase runs another
    assert search.sweep() is None and search.explicit() is None and search.edge_sweep() is None and not tried
    assert search.hypothesis() == (None, None)


def test_an_earlier_call_that_did_not_finish_is_no_evidence():
    # judge(before=...) compares the call after an earlier one.  An earlier call the time limit interrupted
    # stopped partway, in a state no caller can reach: what the next call does there does not count.
    from tq.claimcheck import child, runtime
    source = textwrap.dedent("""
    class _State:
        busy = False


    def total(n: int) -> int:
        if _State.busy:
            return -1
        _State.busy = True
        while n > 0:
            pass
        _State.busy = False
        return 0
    """)
    change = next(c for c in functions.changes(source, source.replace("return 0", "return 0 + 0")) if c["qualname"] == "total")
    job, _ = engine.build_job(DictTree({"m.py": source}), DictTree({"m.py": source}), "m.py", change, {"seconds": 2})
    worlds = [runtime.World(job[v], f"before{i}") for i, v in enumerate(("old", "new", "old"))]
    targets = {"old": job["target_old"], "new": job["target_new"]}
    call = lambda n: {"args": [n], "kwargs": {}, "self": None}
    old, new, tier, kind = child.judge(*worlds, targets, call(0), 0.3, before=call(1))
    assert tier == "excluded" and kind == "an earlier call did not finish", (tier, kind)


def test_generated_inputs_do_not_depend_on_the_checkers_own_source():
    # With derandomize alone, Hypothesis seeds its search from a digest of the property function's
    # source, so a change to that function's code changed the inputs tried after the first, simplest
    # one.  The seed is fixed instead: perturbing the digest leaves the inputs as they were.
    script = textwrap.dedent("""
        import json
        import hypothesis.core as core
        from tq.claimcheck import child, engine, functions
        from tq.claimcheck.slicer import DictTree
        old = "def f(n: int, s: str) -> int:\\n    return n + len(s)\\n"
        new = "def f(n: int, s: str) -> int:\\n    return len(s) + n\\n"
        change = [c for c in functions.changes(old, new) if c["qualname"] == "f"][0]
        job = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change,
                               budget={"max_examples": 20, "seconds": 2})
        job = job[0] if isinstance(job, tuple) else job
        job["sandbox"] = False
        child.no_local_constants()
        digest, tried = core.function_digest, []
        for salt in (b"", b"an edit to the checker"):
            core.function_digest = lambda function, salt=salt: digest(function) + salt
            search = child.Search(job)
            search.setup()
            search.hypothesis()
            tried.append([repr(x) for x in search.history])
        print(json.dumps([len(tried[0]), tried[0] == tried[1]]))
    """)
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=300,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    count, same = json.loads(out.stdout.strip().splitlines()[-1])
    assert count >= 10 and same, (count, same, out.stderr[-2000:])


def test_every_call_under_test_has_the_same_recursion_headroom():
    # The recursion limit bounds the whole stack, and the checker calls code from different depths (a sweep,
    # inside a Hypothesis test, where Hypothesis also lowers the limit, a confirmation run, the repro script).
    # Each call sets the limit from its own depth, so the code under test reaches the same depth from all.
    from hypothesis.internal.conjecture.junkdrawer import ensure_free_stackframes
    from tq.claimcheck import runtime
    source = textwrap.dedent("""
    def reach(n: int) -> int:
        def down(k):
            try:
                return down(k + 1)
            except RecursionError:
                return k
        return down(n)
    """)
    change = next(c for c in functions.changes(source, source.replace("return k\n", "return k + 0\n")) if c["qualname"] == "reach")
    job, _ = engine.build_job(DictTree({"m.py": source}), DictTree({"m.py": source}), "m.py", change, {"seconds": 2})
    world = runtime.World(job["old"], "headroom")

    def reached(depth):   # the deepest frame reach() gets to, called from `depth` frames further down
        if depth:
            return reached(depth - 1)
        return runtime.call(world, job["target_old"], {"args": [0], "kwargs": {}, "self": None}, 5.0).value

    plain = reached(0)
    with ensure_free_stackframes():
        lowered = reached(25)
    assert plain == reached(200) == lowered and plain[1] > 3900, (plain, lowered)


def test_a_recursion_depth_difference_found_by_generated_inputs_is_confirmed():
    # The hunt's helper-frame pair: the new version uses two frames a level, so it hits the recursion limit
    # at half the old version's depth.  Generated inputs find it; it used to fail to repeat on fresh copies
    # (Hypothesis's lower limit, then a deeper stack, then the coverage callback's frame) and end "unknown".
    old = """
    def depth_sum(n: int) -> int:
        if n <= 0:
            return 0
        return n + depth_sum(n - 1)
    """
    new = """
    def _step(n):
        return n + depth_sum(n - 1)

    def depth_sum(n: int) -> int:
        if n <= 0:
            return 0
        return _step(n)
    """
    old_files, new_files = {"m.py": textwrap.dedent(old)}, {"m.py": textwrap.dedent(new)}
    results = engine.check_file(DictTree(old_files), DictTree(new_files), "m.py", budget=dict(engine.DEFAULT_BUDGET))
    result = next(r for r in results if r.get("qualname") == "depth_sum")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("recursion limit" in c for c in result["caveats"]), result["caveats"]


def test_recursion_through_c_code_does_not_crash_the_checker():
    # list.sort calling a Python __lt__ takes about 3 KB of C stack a level: 4000 levels would overflow an
    # 8 MB stack and kill the process.  The checker's processes get a larger one, so it is a RecursionError.
    old = """
    class Step:
        def __init__(self, n):
            self.n = n

        def __lt__(self, other):
            return levels(self.n - 1) < 0


    def levels(n: int) -> int:
        if n <= 0:
            return 0
        sorted([Step(n), Step(n)])
        return n
    """
    new = old.replace("        sorted([Step(n), Step(n)])\n", "        pair = [Step(n), Step(n)]\n        pair.sort()\n")
    assert new != old
    result = check(old, new, "levels")
    assert result["status"] == "no_difference", result


def test_a_repro_script_has_the_checks_stack_on_a_machine_with_a_smaller_one(tmp_path):
    # The new version recurses through list.sort (C code) until it hits the recursion limit.  The check's
    # processes have a 64 MB stack; the repro script raises its own soft limit to match, so on a machine
    # whose default is 8 MB it shows the RecursionError instead of crashing.
    import resource
    hard = resource.getrlimit(resource.RLIMIT_STACK)[1]
    if hard != resource.RLIM_INFINITY and hard < 64 << 20:
        pytest.skip("this machine's hard stack limit is below the check's")
    old = "def levels(n: int) -> int:\n    return max(n, 0)\n"
    new = """
    class Step:
        def __init__(self, n):
            self.n = n

        def __lt__(self, other):
            return levels(self.n - 1) < 0


    def levels(n: int) -> int:
        if n <= 0:
            return 0
        pair = [Step(n), Step(n)]
        pair.sort()
        return n
    """
    result = check(old, new, "levels")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("recursion limit" in c for c in result["caveats"]), result["caveats"]
    script = tmp_path / "repro.py"
    script.write_text(result["repro"]["script"])
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=120,
                         preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_STACK, (8 << 20, hard)))
    assert run.returncode == 1, (run.returncode, run.stdout[-1500:], run.stderr[-1500:])
    assert "the versions differ" in run.stdout and "RecursionError" in run.stdout, run.stdout[-1500:]


def test_reports_count_set_aside_inputs_and_name_added_and_removed_code():
    from tq.claimcheck import cli
    same = {"path": "m.py", "qualname": "half", "status": "no_difference", "counts": {"examples": 24, "old_returned": 24},
            "excluded": {"return/timeout": 7}, "coverage": {}}
    gone = [{"path": "utils.py", "status": "skipped", "change": "file deleted", "reason": "file deleted"},
            {"path": "api.py", "qualname": "parse_legacy", "status": "not_compared", "change": "removed"}]
    text = cli.markdown_report([same] + gone, "refactor")
    assert "`half` (17 inputs; 7 more set aside: the new version ran past the time limit (7)" in text, text
    assert "`utils.py` (file deleted)" in text and "`api.py::parse_legacy` (removed)" in text, text
    assert "each in a sandbox without network or file writes outside temporary folders of its own" in text
    assert "without the sandbox" in cli.markdown_report([same], "refactor", isolation="none")
    assert "made from Python" in cli.markdown_report([same], "refactor", isolation="audit-hook")


def test_the_reason_says_why_a_counterexample_was_not_confirmed():
    sandboxed = [{"ran": True, "tier": "excluded", "class": "sandbox"}] * 2
    assert "refuses" in engine.not_reproduced(sandboxed, "strong")
    other = [{"ran": True, "tier": "weak", "class": "old raised, new returns"}] * 2
    assert "old raised, new returns" in engine.not_reproduced(other, "strong")
    assert "did not finish" in engine.not_reproduced([{"ran": False, "reason": "timed out"}] * 2, "strong")


def test_a_repro_script_loads_the_checker_before_the_installed_packages():
    from tq.claimcheck import repro
    template = repro.TEMPLATE
    assert template.index("cc = checker()") < template.index("_import_first(name)") < template.index("World(OLD")
    assert "sys.setrecursionlimit(4000)" in template


def test_added_and_deleted_python_files_are_listed_not_skipped_in_silence(tmp_path):
    from tq.claimcheck import cli
    repo = str(tmp_path)
    run = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, check=True)
    run("init", "-q")
    (tmp_path / "utils.py").write_text("def f(x: int) -> int:\n    return x\n")
    (tmp_path / "api.py").write_text("def g(x: int) -> int:\n    return x\n")
    run("add", ".")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one")
    os.makedirs(tmp_path / "pkg")
    (tmp_path / "utils.py").rename(tmp_path / "pkg" / "strings.py")
    (tmp_path / "api.py").write_text("def g(x: int) -> int:\n    return x + 0\n")
    run("add", "-A")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "two")
    assert sorted(cli.changed_python_files(repo, "HEAD~1", "HEAD")) == ["api.py", "pkg/strings.py", "utils.py"]


def test_the_cli_exits_2_for_what_it_cannot_read_and_for_an_internal_error(tmp_path, monkeypatch, capsys):
    # git diff fails quietly on a revision it cannot read: that used to check nothing and exit 0, a pass.
    # A malformed pull request URL or an unreadable description used to end in a traceback and exit 1,
    # the status of a reproduced counterexample.
    from tq.claimcheck import cli
    repo = tmp_path / "repo"
    repo.mkdir()
    run = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, check=True)
    run("init", "-q")
    (repo / "m.py").write_text("def f(x: int) -> int:\n    return x\n")
    run("add", ".")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one")
    (tmp_path / "plain").mkdir()
    for argv in (["--repo", str(tmp_path / "plain")],                       # not a git repository
                 ["--repo", str(repo)],                                     # a first commit has no parent
                 ["--repo", str(repo), "--base", "no-such-revision"],
                 ["--repo", str(repo), "--base", "HEAD", "--head", "no-such-revision"],
                 ["--pr", "https://example.com/not-a-pull-request"],
                 ["--repo", str(repo), "--base", "HEAD", "--require-claim", "--claim", "refactor",
                  "--claim-body-file", str(tmp_path / "missing.md")]):
        with pytest.raises(SystemExit) as stop:
            cli.main(argv + ["--no-sandbox"])
        assert stop.value.code == 2, argv
    (repo / "m.py").write_text("def f(x: int) -> int:\n    return x + 0\n")
    run("-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qam", "two")

    def broken(*args, **kwargs):
        raise RuntimeError("a defect in the checker")

    monkeypatch.setattr(cli.engine, "check_file", broken)
    capsys.readouterr()
    assert cli.main(["--repo", str(repo), "--no-sandbox"]) == 2
    assert "internal error" in capsys.readouterr().err


def test_repro_file_name_is_the_name_the_cli_saves_the_script_under():
    from tq.claimcheck.repro import file_name
    assert file_name("shop/timeutil.py", "to_utc_iso") == "shop_timeutil__to_utc_iso.py"
    assert file_name("pkg/mod.py", "Pricer.price") == "pkg_mod__Pricer_price.py"


# -- round 8: the time limit cannot be caught, and every call has the same stack -------------------------

def same_change(source, name):
    """A change record for a top-level function of a module whose two versions are the same source."""
    node = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
    return {"qualname": name, "new_qualname": name, "status": "modified", "old": node, "new": node,
            "changed_old": [node.lineno], "changed_new": [node.lineno]}


def world_for(source, name, tag, version="new"):
    """A copy of one version of a one-file module (the same source for both), and its target."""
    from tq.claimcheck import runtime
    source = textwrap.dedent(source)
    job, _ = engine.build_job(DictTree({"m.py": source}), DictTree({"m.py": source}), "m.py", same_change(source, name),
                              {"seconds": 2})
    return runtime.World(job[version], tag), job["target_" + version]


def run_in(source, name, args, seconds=0.3, tag="r8"):
    from tq.claimcheck import runtime
    world, target = world_for(source, name, tag)
    return runtime.call(world, target, {"args": list(args), "kwargs": {}, "self": None}, seconds)


def test_an_inner_time_limit_pauses_the_enclosing_one_and_hands_it_back():
    # A module loaded during a call has a limit per statement.  Its end used to switch the call's own
    # limit off (one timer per process), so the rest of the call ran without one.
    import time
    from tq.claimcheck import runtime
    handler = signal.getsignal(signal.SIGALRM)
    began = time.monotonic()
    with pytest.raises(runtime.CallTimeout):
        with runtime.timeout(0.3):
            with runtime.timeout(5.0):
                time.sleep(0.4)        # the inner block may take longer than the outer one has: the outer waits
            while time.monotonic() - began < 5:
                pass
    elapsed = time.monotonic() - began
    assert 0.6 < elapsed < 2.0, elapsed
    assert no_limit_left(runtime, handler)


def no_limit_left(runtime, handler):
    """No time limit is left in force, no timer is armed, and the handler from before is back."""
    return not runtime._LIMITS and signal.getitimer(signal.ITIMER_REAL) == (0.0, 0.0) \
        and signal.getsignal(signal.SIGALRM) is handler


def test_an_interruption_is_never_raised_where_the_frame_would_skip_its_own_handlers():
    # CPython 3.13 checks for signals at the back edge of a `while <condition>:` loop, before jumping, and
    # the code's exception table leaves that jump out: an interruption raised there skipped the frame's
    # finally clauses and context-manager exits.  A loop with no call in it has no other place where a
    # signal is handled, so there every interruption landed on the back edge.  The limit's own exit was
    # skipped too when the loop was in the block itself: the limit stayed in force and interrupted
    # whatever ran next.
    import time
    from tq.claimcheck import runtime
    handler = signal.getsignal(signal.SIGALRM)
    cleaned = []

    def loop_in_a_function_called_in_the_block():
        i = 0
        try:
            while i < 10 ** 12:
                i += 1
        finally:
            cleaned.append(i)

    def loop_in_the_block_itself():
        i = 0
        with runtime.timeout(0.2):
            while i < 10 ** 12:
                i += 1

    for _ in range(3):
        began = time.monotonic()
        with pytest.raises(runtime.CallTimeout):
            with runtime.timeout(0.2):
                loop_in_a_function_called_in_the_block()
        assert cleaned and time.monotonic() - began < 2.0 and no_limit_left(runtime, handler)
        cleaned.clear()
        with pytest.raises(runtime.CallTimeout):
            loop_in_the_block_itself()
        assert no_limit_left(runtime, handler)


def test_a_limit_whose_block_was_left_without_ending_it_interrupts_nothing_else():
    import time
    from tq.claimcheck import runtime

    handler = signal.getsignal(signal.SIGALRM)

    def leave():   # as if the interpreter had skipped the block's exit
        runtime.timeout(0.05).__enter__()

    leave()
    time.sleep(0.3)   # its alarm is handled here, in code that has nothing to do with it
    assert no_limit_left(runtime, handler)


def test_a_block_whose_time_passed_raises_even_if_the_interruption_was_caught():
    import time
    from tq.claimcheck import runtime
    began = time.monotonic()
    with pytest.raises(runtime.CallTimeout):
        with runtime.timeout(0.2):
            try:
                while time.monotonic() - began < 5:
                    pass
            except BaseException:
                pass                   # code that catches everything, and then returns as if it had finished
    assert time.monotonic() - began < 2.0


@pytest.mark.parametrize("body", [
    # a catch-all around an inner function that never ends (the reviewer's checksum)
    """
    def f(data: str) -> int:
        def add_all():
            total, i = 0, 0
            while i < len(data):
                total += ord(data[i])
            return total
        try:
            return add_all()
        except:
            return -1
    """,
    # a retry loop with a catch-all and no limit on attempts
    """
    def f(data: str) -> int:
        while True:
            try:
                return int(data)
            except BaseException:
                pass
    """,
    # a catch-all from the standard library, which the checker does not rewrite
    """
    import contextlib
    def f(data: str) -> int:
        with contextlib.suppress(BaseException):
            while data:
                pass
        return -1
    """,
    # an except* clause
    """
    def f(data: str) -> int:
        value = 0
        try:
            while data:
                pass
        except* BaseException:
            value = -1
        return value
    """,
    # an __exit__ that turns every error into one the caller retries on (the reviewer's attempt())
    """
    class Retry(Exception):
        pass

    class attempt:
        def __enter__(self):
            return self
        def __exit__(self, kind, error, tb):
            if kind is not None and not issubclass(kind, Retry):
                raise Retry("attempt failed") from error
            return False

    def f(data: str) -> int:
        while True:
            try:
                with attempt():
                    while data:
                        pass
                    return 0
            except Retry:
                continue
    """,
    # an __exit__ that swallows every error, around a retry loop
    """
    class quiet:
        def __enter__(self):
            return self
        def __exit__(self, kind, error, tb):
            return True

    def f(data: str) -> int:
        while True:
            with quiet():
                while data:
                    pass
    """,
    # a finally block that goes round the loop again when the work did not finish
    """
    def f(data: str) -> int:
        while True:
            done = False
            try:
                while data:
                    pass
                done = True
                return 0
            finally:
                if not done:
                    continue
    """,
    # an __exit__ written as a lambda that swallows every error, around a retry loop (round-10 reviewer)
    """
    class quiet:
        def __enter__(self):
            return self
        __exit__ = lambda self, kind, error, tb: True

    def f(data: str) -> int:
        while True:
            with quiet():
                while data:
                    pass
    """,
])
def test_code_under_test_cannot_swallow_the_time_limit(body):
    import time
    began = time.monotonic()
    outcome = run_in(body, "f", ["x"])
    assert outcome.kind == "timeout", outcome.summary()
    assert time.monotonic() - began < 3.0


def test_a_returned_generator_is_closed_within_the_time_limit():
    # The reviewer's generator whose cleanup never ends: it used to be closed when the result was released,
    # after the call and outside any limit, and the check never finished.
    import gc
    import time
    source = """
    def numbers(n: int):
        def gen():
            try:
                for i in range(2000):
                    yield i
            finally:
                while True:
                    pass
        return gen()
    """
    began = time.monotonic()
    outcome = run_in(source, "numbers", [1])
    outcome.keep = None
    del outcome
    gc.collect()
    assert time.monotonic() - began < 3.0


def test_a_repeated_call_whose_first_call_did_not_finish_is_no_evidence():
    # The reviewer's cache: in a fresh copy the new version's first call hangs with a guard flag set, so the
    # second call sees the flag.  That second call used to be compared, a tier-A "difference" no caller sees.
    from tq.claimcheck import child, runtime
    old = """
    _cache = {}
    _busy = [False]

    def lookup(n: int) -> int:
        if _busy[0]:
            return -1
        _busy[0] = True
        if not _cache:
            _cache[0] = 0
        _cache[n] = n * 2
        _busy[0] = False
        return _cache[n]
    """
    new = old.replace("            _cache[0] = 0\n", "            while n % 2 == 0:\n                pass\n            _cache[0] = 0\n")
    old, new = textwrap.dedent(old), textwrap.dedent(new)
    change = next(c for c in functions.changes(old, new) if c["qualname"] == "lookup")
    job, _ = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change, {"seconds": 2})
    worlds = runtime.World(job["old"], "a1o"), runtime.World(job["new"], "a1n"), runtime.World(job["old"], "a1c")
    targets = {"old": job["target_old"], "new": job["target_new"]}
    _, _, tier, kind = child.judge(*worlds, targets, {"args": [2], "kwargs": {}, "self": None}, 0.3, repeat=True)
    assert (tier, kind) == ("excluded", "an earlier call did not finish"), (tier, kind)


def test_threads_and_probes_have_the_same_recursion_headroom_from_every_depth():
    # Every call starts CALL_DEPTH frames deep, with a fixed limit: a thread the code starts, and a probe that
    # changes a result (a list subclass whose append recurses), reach the same depth wherever the call is made
    # from, a Hypothesis test (which lowers the limit) included.
    from hypothesis.internal.conjecture.junkdrawer import ensure_free_stackframes
    from tq.claimcheck import child
    source = """
    import threading

    def down(k):
        try:
            return down(k + 1)
        except RecursionError:
            return k

    class Deep(list):
        def append(self, item):
            self.reached = down(0)

    def in_thread(n: int) -> int:
        out = []
        worker = threading.Thread(target=lambda: out.append(down(0)))
        worker.start()
        worker.join()
        return out[0]

    def bag(n: int):
        return Deep()
    """
    world, target = world_for(source, "in_thread", "r8t")
    bag_world, bag = world_for(source, "bag", "r8b")   # each target gets its own slice of the module

    def from_depth(depth, what):
        if depth:
            return from_depth(depth - 1, what)
        return what()

    thread = lambda: runtime_call(world, target)
    first = from_depth(0, thread)
    with ensure_free_stackframes():
        lowered = from_depth(25, thread)
    assert first == lowered == from_depth(60, thread) and first > 3900, (first, lowered)

    def probe():
        value = runtime_call(bag_world, bag, keep=True)
        assert child.apply_operation(bag_world, value, "append", 5.0) is None
        return value.reached
    first = from_depth(0, probe)
    with ensure_free_stackframes():
        lowered = from_depth(25, probe)
    assert first == lowered == from_depth(60, probe) and first > 3900, (first, lowered)


def runtime_call(world, target, keep=False):
    from tq.claimcheck import runtime
    outcome = runtime.call(world, target, {"args": [0], "kwargs": {}, "self": None}, 5.0)
    assert outcome.kind == "return", outcome.summary()
    return outcome.keep[3] if keep else outcome.value[1]


def test_code_that_sets_its_own_recursion_limit_reaches_the_same_depth_from_every_caller():
    from tq.claimcheck import runtime
    source = """
    import sys

    def down(k):
        try:
            return down(k + 1)
        except RecursionError:
            return k

    def capped(n: int) -> int:
        sys.setrecursionlimit(1000)
        return down(0)
    """
    world, target = world_for(source, "capped", "r8s")

    def from_depth(depth):
        if depth:
            return from_depth(depth - 1)
        return runtime_call(world, target)
    limit = sys.getrecursionlimit()
    assert from_depth(0) == from_depth(60) > 500
    assert sys.getrecursionlimit() == limit


def test_every_copy_is_monitored_the_same_way():
    # Line coverage calls a Python function the first time a line runs, which can be at the deepest point of a
    # recursion (an `except RecursionError` clause): it takes a frame there.  Every copy (long-lived, control,
    # fresh) and the repro script are monitored the same way, each call afresh, so they reach the same depth.
    script = textwrap.dedent("""
        import json, sys, textwrap
        from tq.claimcheck import engine, functions, runtime
        from tq.claimcheck.slicer import DictTree
        source = textwrap.dedent('''
        def down(k):
            try:
                return down(k + 1)
            except RecursionError:
                return k

        def reach(n: int) -> int:
            return down(n)
        ''')
        changed = source.replace("return down(n)", "return down(n + 0)")
        change = next(c for c in functions.changes(source, changed) if c["qualname"] == "reach")
        job, _ = engine.build_job(DictTree({"m.py": source}), DictTree({"m.py": changed}), "m.py", change, {"seconds": 2})
        call = lambda world: runtime.call(world, job["target_old"], {"args": [0], "kwargs": {}, "self": None}, 5.0).value[1]
        before = call(runtime.World(job["old"], "plain"))
        assert runtime.enable_monitoring()
        long_lived = runtime.World(job["old"], "old")
        call(long_lived)
        seen = [call(long_lived), call(runtime.World(job["old"], "ctl")), call(runtime.World(job["old"], "ox1"))]
        code = long_lived.modules["m"].down.__code__
        watched = sys.monitoring.get_local_events(runtime.MONITOR_TOOL, code) == sys.monitoring.events.LINE
        print(json.dumps([before, seen, watched]))
    """)
    if sys.version_info < (3, 12):
        pytest.skip("sys.monitoring is Python 3.12 and later")
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    before, seen, watched = json.loads(out.stdout.strip().splitlines()[-1])
    assert watched and len(set(seen)) == 1 and seen[0] > 3900, (before, seen, out.stderr[-2000:])
    assert before == seen[0], (before, seen)   # the monitor's callback and the except checks take no frame


def test_two_inputs_that_hang_do_not_stop_the_search_for_a_plain_difference():
    # The reviewer's bump: the new version hangs on 0 and 1 only.  Each repeat of a hanging input (the search
    # meets 0 and 1 again and again) used to count toward the limit of four hangs, and the plain difference
    # (n + 1 for large n) was never looked for: a tier-B hang came back instead of tier A.
    old = """
    def bump(n: int) -> int:
        return n
    """
    new = """
    def bump(n: int) -> int:
        while 0 <= n <= 1:
            pass
        if n.bit_length() > 9:
            return n + 1
        return n
    """
    result = check_quick(old, new, "bump")
    assert result["status"] == "counterexample" and not result["counterexample"]["hang"], (result.get("reason"),
                                                                                          result.get("counterexample"))


def test_a_hang_the_old_versions_cold_start_hides_is_confirmed_after_an_earlier_call():
    # The reviewer's score: both versions take 0.4 s on their first call (a table loads); the new one loops
    # for ever on 7.  On fresh copies the old version's cold start is more than a tenth of the limit, so the
    # hang does not count alone; after an earlier call (the table warm) it does.  The reason used to say the
    # new version did not hang every time, when it was the old one that was slow.
    old = """
    import time

    _table = []

    def score(n: int) -> int:
        if not _table:
            time.sleep(0.4)
            _table.extend(range(100))
        return _table[n % len(_table)]
    """
    new = old.replace("        return _table[n % len(_table)]", "        while n == 7:\n            pass\n        return _table[n % len(_table)]")
    result = check_quick(old, new, "score", call_timeout=1.0)
    counterexample = result.get("counterexample") or {}
    assert result["status"] == "counterexample" and counterexample.get("hang") and counterexample.get("before"), \
        (result.get("reason"), counterexample)


def test_the_reason_for_an_unconfirmed_hang_says_what_the_fresh_copies_did():
    from types import SimpleNamespace
    from tq.claimcheck import child
    run = lambda old, new: (old, new, "excluded", "")
    fast = SimpleNamespace(kind="return", elapsed=0.01, blocked=[], error=None)
    slow = SimpleNamespace(kind="return", elapsed=0.4, blocked=[], error=None)
    hung = SimpleNamespace(kind="timeout", elapsed=None, blocked=[], error=None, limit=1.0)
    done = SimpleNamespace(kind="return", elapsed=0.01, blocked=[], error=None, limit=None)
    assert "also took 0.40s" in child.hang_reason([run(slow, hung)] * 3)
    assert "not every time" in child.hang_reason([run(fast, hung), run(fast, done), run(fast, hung)])
    assert "none of the fresh copies" in child.hang_reason([run(fast, done)] * 3)


def test_input_keys_do_not_depend_on_the_order_of_keyword_arguments():
    from tq.claimcheck import child
    a = {"args": [1], "kwargs": {"x": 1, "y": 2}, "self": None}
    b = {"self": None, "kwargs": {"y": 2, "x": 1}, "args": [1]}
    assert child.input_key(a) == child.input_key(b) != child.input_key(dict(a, args=[2]))


def test_a_difference_kept_for_later_is_confirmed_with_the_history_it_was_found_after():
    # The reviewer's registry: the difference needs an earlier call with the same key, and every run looks at
    # a stand-in (numpy is not installed for the check), so it waits for the last phases.  Huge inputs run
    # past the time limit meanwhile, which replaces the long-lived copies; that used to clear the history
    # the earlier call is looked for in, and the verdict was "unknown".
    old = """
    import numpy as np


    class _Registry:
        names = {}


    def register(n: int) -> int:
        if isinstance(n, np.integer):
            n = int(n)
        while n > 2 ** 40:
            n -= 1
        key = n % 10
        if key in _Registry.names:
            return _Registry.names[key]
        _Registry.names[key] = n
        return n
    """
    new = old.replace("        if key in _Registry.names:\n            return _Registry.names[key]\n", "")
    result = check_quick(old, new, "register", call_timeout=1.0)
    counterexample = result.get("counterexample") or {}
    assert result["status"] == "counterexample" and counterexample.get("before"), (result.get("reason"), counterexample)


def test_a_repro_run_reaches_the_same_c_recursion_depth_as_the_check():
    # The confirmation runs used to run the repro script through exec(), three levels of C recursion deeper
    # than the check and than `python3 repro.py`: a difference at the C recursion limit (repr of a deeply
    # nested list) did not repeat there, and the verdict was "unknown".
    old = """
    def _nest(d):
        x = []
        for _ in range(d):
            x = [x]
        return x

    def reach(n: int) -> int:
        lo, hi = 500, 40000
        while lo < hi:
            mid = (lo + hi + 1) // 2
            try:
                repr(_nest(mid))
                lo = mid
            except RecursionError:
                hi = mid - 1
        return lo
    """
    new = """
    def reach(n: int) -> int:
        return -1
    """
    old, new = textwrap.dedent(old), textwrap.dedent(new)
    change = next(c for c in functions.changes(old, new) if c["qualname"] == "reach")
    result = engine.check_change(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change,
                                 budget={"max_examples": 10, "seconds": 2, "call_timeout": 5.0})
    seen = [result["counterexample"]["old"]["value"]] + [r["old"]["value"] for r in result["repro"]["runs"]]
    assert len(set(seen)) == 1 and result["repro"]["reproduced"], seen


# -- review round 9 ------------------------------------------------------------------------------------------

def quick(old, new, name, extra=None, **budget):
    """check() with a small budget, for cases that a few inputs settle."""
    budget = {"max_examples": 30, "seconds": 3, "call_timeout": 1.0, **budget}
    shared = {path: textwrap.dedent(text) for path, text in (extra or {}).items()}
    results = engine.check_file(DictTree({"m.py": textwrap.dedent(old), **shared}),
                                DictTree({"m.py": textwrap.dedent(new), **shared}), "m.py", budget=budget)
    return {r.get("qualname"): r for r in results}[name]


@pytest.mark.parametrize("old, new", [
    # a dead call removed: in the old version the warm-up call runs the base case at a shallow depth, in the
    # new one that line first runs at the deepest point, where a monitor callback had no frame left
    ("""
    def _probe(k, deepest):
        deepest[0] = k
        return _probe(k + 1, deepest)

    def _count(k, stop):
        if k >= stop:
            return k
        return _count(k + 1, stop)

    def reach(n: int) -> int:
        deepest = [0]
        try:
            _probe(0, deepest)
        except RecursionError:
            pass
        _count(0, 0)
        try:
            return _count(0, deepest[0])
        except RecursionError:
            return -1
    """, """
    def _probe(k, deepest):
        deepest[0] = k
        return _probe(k + 1, deepest)

    def _count(k, stop):
        if k >= stop:
            return k
        return _count(k + 1, stop)

    def reach(n: int) -> int:
        deepest = [0]
        try:
            _probe(0, deepest)
        except RecursionError:
            pass
        try:
            return _count(0, deepest[0])
        except RecursionError:
            return -1
    """),
    # the catch moved from the deepest frame to the top: an except clause at the deepest frame used to start
    # with a call
    ("""
    def _down(k):
        try:
            return _down(k + 1)
        except:
            return k

    def reach(n: int) -> int:
        return _down(n)
    """, """
    def _dive(k, deepest):
        deepest[0] = k
        return _dive(k + 1, deepest)

    def reach(n: int) -> int:
        deepest = [n]
        try:
            return _dive(n, deepest)
        except:
            return deepest[0]
    """),
])
def test_the_checkers_instrumentation_takes_no_frame_from_the_code(old, new):
    result = quick(old, new, "reach")
    assert result["status"] == "no_difference", result


def test_a_result_that_depends_on_how_deep_the_stack_goes_has_a_caveat():
    # An import inside a recursive function costs frames at every level (the import machinery); moved to the
    # top of the module, it does not.  Code that recurses until the limit stops it sees that difference, and
    # so would a caller whose stack is deeper or shallower: tier B, with the reason.
    old = """
    def reach(n: int) -> int:
        deepest = [n]

        def dive(k):
            import math
            deepest[0] = k
            return dive(k + 1)

        try:
            dive(n)
        except RecursionError:
            pass
        return deepest[0]
    """
    new = """
    import math

    def reach(n: int) -> int:
        deepest = [n]

        def dive(k):
            deepest[0] = k
            return dive(k + 1)

        try:
            dive(n)
        except RecursionError:
            pass
        return deepest[0]
    """
    result = quick(old, new, "reach")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["depth_dependent"], result
    assert any("how deep the stack" in caveat for caveat in result["caveats"]), result["caveats"]


def test_a_recursion_limit_the_module_sets_when_it_loads_holds_for_its_calls():
    # The reviewer's chain: sys.setrecursionlimit(100000) moved from the function to the top of its module.
    # The module-level call names nothing the function reads, and used to be sliced away; and each call ran
    # with the checker's own limit.
    old = """
    import sys

    def chain_length(n: int) -> int:
        sys.setrecursionlimit(100000)

        def walk(k):
            return 0 if k <= 0 else 1 + walk(k - 1)

        if n > 50000:
            raise ValueError("too long")
        return walk(n)
    """
    new = """
    import sys

    sys.setrecursionlimit(100000)

    def chain_length(n: int) -> int:
        def walk(k):
            return 0 if k <= 0 else 1 + walk(k - 1)

        if n > 50000:
            raise ValueError("too long")
        return walk(n)
    """
    result = quick(old, new, "chain_length")
    assert result["status"] == "no_difference", result
    rows = {r["qualname"]: r for r in functions.changes(textwrap.dedent(old), textwrap.dedent(new))}
    assert rows["sys.setrecursionlimit"]["status"] == "uncovered", rows   # other definitions were not run with it
    job, _ = engine.build_job(DictTree({"m.py": textwrap.dedent(old)}), DictTree({"m.py": textwrap.dedent(new)}), "m.py",
                              rows["chain_length"], {"seconds": 2})
    assert "sys.setrecursionlimit(100000)" in job["new"]["modules"]["m"]["source"]


def test_code_that_saves_the_recursion_limit_and_restores_it_leaves_the_same_headroom():
    old = """
    import sys

    def depth_after(n: int) -> int:
        saved = sys.getrecursionlimit()
        sys.setrecursionlimit(max(saved, 20000))
        try:
            def walk(k):
                return 0 if k <= 0 else 1 + walk(k - 1)
            walk(min(abs(n), 15000))
        finally:
            sys.setrecursionlimit(saved)

        def probe(k):
            try:
                return probe(k + 1)
            except RecursionError:
                return k
        return probe(0)
    """
    new = """
    def depth_after(n: int) -> int:
        def probe(k):
            try:
                return probe(k + 1)
            except RecursionError:
                return k
        return probe(0)
    """
    result = quick(old, new, "depth_after")
    assert result["status"] == "no_difference", result


def test_a_module_level_change_of_the_recursion_limit_alone_is_not_passed_over():
    old = """
    import sys

    sys.setrecursionlimit(100000)

    def chain_length(n: int) -> int:
        return n
    """
    new = """
    def chain_length(n: int) -> int:
        return n
    """
    rows = functions.changes(textwrap.dedent(old), textwrap.dedent(new))
    assert [(r["qualname"], r["status"]) for r in rows] == [("sys.setrecursionlimit", "uncovered")], rows


def test_a_thread_the_code_starts_has_the_calls_recursion_headroom():
    script = textwrap.dedent("""
        import json, sys, textwrap, threading
        from tq.claimcheck import engine, functions, runtime
        from tq.claimcheck.slicer import DictTree
        source = textwrap.dedent('''
        import threading

        def down(k):
            try:
                return down(k + 1)
            except RecursionError:
                return k

        def in_main(n: int) -> int:
            return down(0)

        def in_thread(n: int) -> int:
            out = []
            worker = threading.Thread(target=lambda: out.append(down(0)))
            worker.start()
            worker.join()
            return out[0]
        ''')
        sys.setrecursionlimit(4000)
        threading.stack_size(32 << 20)
        runtime.pad_threads()
        out = []
        for name in ("in_main", "in_thread"):
            changed = source.replace("def " + name + "(n: int)", "def " + name + "(n: int, *, _x=0)")
            change = next(c for c in functions.changes(source, changed) if c["qualname"] == name)
            job, _ = engine.build_job(DictTree({"m.py": source}), DictTree({"m.py": changed}), "m.py", change, {"seconds": 2})
            outcome = runtime.call(runtime.World(job["old"], "t" + name[3]), job["target_old"],
                                   {"args": [0], "kwargs": {}, "self": None}, 5.0)
            out.append(outcome.value[1])
        print(json.dumps(out))
    """)
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    in_main, in_thread = json.loads(out.stdout.strip().splitlines()[-1])
    assert in_main > 3900 and abs(in_main - in_thread) <= 2, (in_main, in_thread, out.stderr[-2000:])


def test_the_code_under_test_cannot_take_the_alarm_signal_from_the_time_limits():
    script = textwrap.dedent("""
        import json, signal, sys, textwrap, time
        from tq.claimcheck import engine, functions, runtime
        from tq.claimcheck.slicer import DictTree
        runtime.guard_signals()
        source = textwrap.dedent('''
        import signal

        def arm(n: int) -> int:
            signal.signal(signal.SIGALRM, lambda *a: None)
            return n
        ''')
        changed = source.replace("return n", "return n + 0")
        change = next(c for c in functions.changes(source, changed) if c["qualname"] == "arm")
        job, _ = engine.build_job(DictTree({"m.py": source}), DictTree({"m.py": changed}), "m.py", change, {"seconds": 2})
        outcome = runtime.call(runtime.World(job["old"], "al"), job["target_old"], {"args": [1], "kwargs": {}, "self": None}, 2.0)
        refused = list(runtime.SANDBOX_BLOCKS)
        try:
            signal.setitimer(signal.ITIMER_REAL, 1.0)
            timer = "allowed"
        except PermissionError:
            timer = "refused"
        other = signal.signal(signal.SIGUSR1, signal.SIG_DFL) is not None   # other signals are the code's own
        began = time.monotonic()
        try:
            with runtime.timeout(0.2):
                while time.monotonic() - began < 5:
                    pass
            stopped = False
        except runtime.CallTimeout:
            stopped = time.monotonic() - began < 2
        print(json.dumps([outcome.kind, outcome.error, refused, timer, other, stopped]))
    """)
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=120,
                         cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    kind, error, refused, timer, other, stopped = json.loads(out.stdout.strip().splitlines()[-1])
    assert kind == "raise" and "PermissionError" in error and refused == ["signal.signal(SIGALRM)"], (kind, error, refused)
    assert timer == "refused" and other and stopped, (timer, other, stopped, out.stderr[-2000:])


def test_an_input_the_sandbox_refused_is_named_in_the_reason():
    limits = """
    import signal
    from contextlib import contextmanager

    @contextmanager
    def time_limit(seconds):
        def handler(signum, frame):
            raise TimeoutError
        previous = signal.signal(signal.SIGALRM, handler)
        signal.alarm(seconds)
        try:
            yield
        finally:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)
    """
    old = """
    from limits import time_limit

    def compute(n: int) -> int:
        with time_limit(5):
            return abs(n)
    """
    new = """
    from limits import time_limit

    def compute(n: int) -> int:
        with time_limit(5):
            return abs(n) + 0
    """
    result = quick(old, new, "compute", extra={"limits.py": limits})
    assert result["status"] == "unknown" and "the sandbox refused" in result["reason"], result


def test_a_blocking_or_recursive_property_the_code_never_reads_is_not_a_difference():
    blocking = """
    import threading

    class Settings:
        factor = 3

        def __init__(self):
            self._loaded = threading.Event()

        @property
        def values(self):
            self._loaded.wait()        # until someone loads them: the checker's read of the state must not wait
            return {}

    SETTINGS = Settings()

    def scale(x: int) -> int:
        return x * SETTINGS.factor
    """
    recursive = """
    class Settings:
        factor = 3

        @property
        def label(self):
            return self.label          # raises RecursionError when read

    SETTINGS = Settings()

    def scale(x: int) -> int:
        return x * SETTINGS.factor
    """
    old = """
    FACTOR = 3

    def scale(x: int) -> int:
        return x * FACTOR
    """
    for new in (blocking, recursive):
        result = quick(old, new, "scale")
        assert result["status"] == "no_difference", result


def test_a_large_module_table_is_compared_by_type_and_size_within_the_time_limit():
    old = """
    def cell(r: int, c: int) -> int:
        r, c = int(r), int(c)
        return (r % 500) * (c % 4000) % 7
    """
    new = """
    _GRID = [[(r * c) % 7 for c in range(4000)] for r in range(500)]

    def cell(r: int, c: int) -> int:
        r, c = int(r), int(c)
        return _GRID[r % 500][c % 4000]
    """
    result = quick(old, new, "cell", call_timeout=0.5)
    assert result["status"] == "no_difference", result


def test_the_lines_of_a_cached_property_count_as_reached():
    old = """
    import functools

    class Basket:
        def __init__(self, prices: list):
            self.prices = prices

        @functools.cached_property
        def total(self):
            return sum(self.prices)
    """
    new = old.replace("return sum(self.prices)", "prices = self.prices\n            return sum(prices)")
    result = quick(old, new, "Basket.total")
    assert result["status"] == "no_difference", result


def test_a_value_difference_behind_a_slow_first_call_is_confirmed_with_a_note():
    # The new version builds its table on the first call, which takes longer than the search's limit: the
    # search sees a hang, the repro script (10 seconds a call) sees the plain difference (+ 1) behind it.
    build = """
    def _build():
        table, acc = [], 0
        for i in range(6_000_000):
            acc = (acc * 31 + i) % 1009
            if i % 6000 == 0:
                table.append(acc)
        return table
    """
    old = build + """
    TABLE = _build()

    def lookup(n: int) -> int:
        return TABLE[n % len(TABLE)]
    """
    new = build + """
    _TABLE = None

    def lookup(n: int) -> int:
        global _TABLE
        if _TABLE is None:
            _TABLE = _build()
        return _TABLE[n % len(_TABLE)] + 1
    """
    result = quick(old, new, "lookup", call_timeout=0.3, max_examples=40)
    ce = result.get("counterexample") or {}
    assert result["status"] == "counterexample" and ce.get("class") == "value" and not ce.get("hang"), result
    assert "finished" in ce.get("slow", ""), ce


def test_the_hang_caveat_names_the_search_time_limit():
    tier, caveats, _ = engine.grade({"class": "new raises", "hang": True, "old": {}, "new": {}}, "declared", call_seconds=0.5)
    assert tier == "B" and any("0.5 seconds per call" in caveat for caveat in caveats), caveats


def test_reading_module_data_after_a_call_is_not_part_of_its_time():
    from tq.claimcheck import runtime
    source = """
    _TABLE = [[(r * c) % 7 for c in range(400)] for r in range(500)]

    def first(n: int) -> int:
        return _TABLE[0][0]
    """
    world, target = world_for(source, "first", "r9t")
    outcome = runtime.call(world, target, {"args": [1], "kwargs": {}, "self": None}, 1.0)
    assert outcome.kind == "return" and outcome.elapsed < 0.05, (outcome.summary(), outcome.elapsed)


def test_recursion_through_c_code_in_a_thread_the_code_starts_does_not_crash_the_checker():
    old = """
    import threading

    class Key:
        def __init__(self, k):
            self.k = k

        def __lt__(self, other):
            sorted([Key(self.k + 1), Key(self.k + 1)])
            return False

    def deepest_sort(n: int) -> str:
        out = []

        def work():
            try:
                sorted([Key(0), Key(0)])
                out.append("done")
            except RecursionError:
                out.append("too deep")

        worker = threading.Thread(target=work)
        worker.start()
        worker.join()
        return out[0]
    """
    result = quick(old, old.replace("worker", "thread"), "deepest_sort", max_examples=20, call_timeout=2.0)
    assert result["status"] == "no_difference", result


def test_a_repro_script_ends_even_if_the_code_leaves_a_thread_that_never_finishes():
    # The repro script's result used to be lost: the interpreter waited at exit for the new version's
    # worker (not a daemon), so the confirmation run never ended.
    old = """
    def total(n: int) -> int:
        return n
    """
    new = """
    import threading

    _never = threading.Event()

    def total(n: int) -> int:
        threading.Thread(target=_never.wait).start()
        return n + 1
    """
    result = quick(old, new, "total")
    assert result["status"] == "counterexample" and result["tier"] == "A", result


# -- round-10 review: depth, line coverage, recursion limits, state reading ---------------------------

def test_a_stand_in_one_version_makes_at_load_does_not_cost_it_a_frame_the_other_keeps():
    # An optional import moved from the top of the module into the only branch that uses it: the old copy
    # makes a stand-in when it loads, the new one does not.  An `except` clause used to name its types through
    # a call in a copy that had made a stand-in, a frame the other version did not spend at the deepest point
    # of the recursion (a tier-A counterexample); now a clause calls nothing unless it names a stand-in.
    old = """
    import zz_fastcodec_missing

    def _walk(k):
        try:
            return _walk(k + 1)
        except KeyError:
            return None

    def f(n: int) -> bool:
        if n < 0:
            return zz_fastcodec_missing.encode(n)
        try:
            _walk(n)
        except RecursionError as e:
            return e.__context__ is None
        return False
    """
    new = old.replace("    import zz_fastcodec_missing\n", "").replace(
        "            return zz_fastcodec_missing.encode(n)",
        "            import zz_fastcodec_missing\n            return zz_fastcodec_missing.encode(n)")
    assert new.count("import zz_fastcodec_missing") == 1 and new != old
    result = quick(old, new, "f", max_examples=20)
    # The inputs compared all recurse to the limit, and they agree: no counterexample from a frame difference.
    counts = result["counts"]
    assert counts["same"] > 0 and counts["strong"] == counts["weak"] == counts["subtle"] == counts["minor"] == 0, result
    # Only inputs below zero run the moved import, and they call the stand-in and are set aside, so the new
    # version's changed line ran in no input that was compared: the change was not exercised (plan revision 18).
    assert result["status"] == "unknown", result
    assert "only inputs set aside did (m.py, new version)" in result["reason"], result
    assert result["coverage"]["<cc:new>/m.py"]["reached_only_by_inputs_set_aside"] == 1, result


def test_a_deleted_binding_the_code_still_reads_raises_nameerror_as_in_plain_python():
    # A deleted assignment, a deleted local import, a deleted module-level import ("unused", but still read):
    # the old version binds the name, nothing in the new version's module does, so plain Python raises NameError
    # there.  The checker used to give the name a stand-in, set aside every input that reached it and say
    # "unknown" (8 such planted changes in the standard-library validation even came out "no difference",
    # before only compared inputs counted).  Tier B: code outside the module could still set the name.
    old = """
    def tail(p: str) -> str:
        i = p.rfind("/") + 1
        return p[i:]
    """
    result = quick(old, old.replace('        i = p.rfind("/") + 1\n', "        pass\n"), "tail")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["new"] == {"kind": "raise", "error": "builtins.NameError",
                                               "message": "name 'i' is not defined"}, result
    assert any("removed the binding of i" in c for c in result["caveats"]), result
    for old, gone in (("""
    def base(p: str) -> str:
        import posixpath
        return posixpath.basename(p)
    """, "        import posixpath\n"), ("""
    import posixpath

    def base(p: str) -> str:
        return posixpath.basename(p)
    """, "    import posixpath\n")):
        result = quick(old, old.replace(gone, ""), "base")
        assert result["status"] == "counterexample" and result["tier"] == "B", result
        assert result["counterexample"]["new"]["error"] == "builtins.NameError", result


def test_the_removed_binding_caveat_names_every_removed_name_up_to_six():
    # A deleted unpacking removes five names at once (as a planted change in urllib.parse.urldefrag did): the
    # caveat named the first three in sorted order, "a, n, p", while the NameError was for "s".
    old = """
    def join(url: str) -> str:
        s, n, p, a, q = url.partition("/") + ("", "")
        return s + n + p + a + q
    """
    result = quick(old, old.replace('        s, n, p, a, q = url.partition("/") + ("", "")\n', "        pass\n"), "join")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any(c.startswith("the change removed the binding of a, n, p, q, s, which the new version still reads; "
                            "the checker leaves them undefined, so reading one raises NameError") for c in result["caveats"]), result
    many = engine.grade({"class": "exception: NameError"}, "typed", removed=list("abcdefgh"))[1][0]
    assert many.startswith("the change removed the binding of a, b, c, d, e, f and 2 more, which"), many
    one = engine.grade({"class": "exception: NameError"}, "typed", removed=["i"])[1][0]
    assert "binding of i, which the new version still reads; the checker leaves it undefined, so reading it raises" in one, one


@pytest.mark.parametrize("init, new_core", [
    # a setter the checker cannot read the name from: setattr with a computed name, in the package initializer
    ("from . import core\n_DEFAULTS = {'HOOK': str}\nfor _k, _v in _DEFAULTS.items():\n    setattr(core, _k, _v)\n",
     "def render(x: int) -> str:\n    return HOOK(x)\n"),
    # the same, where the new version catches the NameError the checker raises
    ("from . import core\n_DEFAULTS = {'HOOK': str}\nfor _k, _v in _DEFAULTS.items():\n    setattr(core, _k, _v)\n",
     "def render(x: int) -> str:\n    try:\n        return HOOK(x)\n    except NameError:\n        return '?'\n"),
])
def test_a_removed_binding_that_code_outside_the_module_may_restore_is_never_tier_a(init, new_core):
    # In plain Python the initializer sets HOOK, so both versions return str(x); the checker cannot see that
    # write, leaves HOOK undefined and finds a difference.  It must not be tier A.
    old = {"pkg/__init__.py": init, "pkg/core.py": "HOOK = str\n\n\ndef render(x: int) -> str:\n    return HOOK(x)\n"}
    results = engine.check_file(DictTree(old), DictTree(dict(old, **{"pkg/core.py": new_core})), "pkg/core.py",
                                budget={"max_examples": 30, "seconds": 3, "call_timeout": 1.0})
    result = {r.get("qualname"): r for r in results}["render"]
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert any("removed the binding of HOOK" in c for c in result["caveats"]), result


def test_a_name_the_new_version_reads_and_neither_version_binds_keeps_its_stand_in():
    # The package initializer sets the name on the module (as gettext.install, enum.global_enum or a host that
    # injects names can): nothing in the module's own code binds it, in either version, and in plain Python the
    # name exists.  It keeps its stand-in: every input reaches it here, so every input is set aside.
    files = {"shop/__init__.py": "from . import core\ncore.DEBUG = False\n",
             "shop/core.py": "def log_line(msg: str) -> str:\n    return msg\n"}
    new = dict(files, **{"shop/core.py": "def _prefix() -> str:\n    return '[debug] ' if DEBUG else ''\n\n\n"
                                          "def log_line(msg: str) -> str:\n    return _prefix() + msg\n"})
    results = engine.check_file(DictTree(files), DictTree(new), "shop/core.py",
                                budget={"max_examples": 30, "seconds": 3, "call_timeout": 1.0})
    result = {r.get("qualname"): r for r in results}["log_line"]
    assert result["status"] == "unknown" and result["counts"]["excluded"] > 0, result
    assert "NameError" not in json.dumps(result), result


def test_a_name_the_module_can_bind_or_both_versions_read_keeps_its_stand_in():
    # A name both versions read unbound, a star import that may provide the name, a function that declares it
    # global: in each the name may exist when the code runs, so it keeps its stand-in, and the inputs that
    # reach it are set aside rather than counted as a NameError.
    old = """
    def f(x: int) -> int:
        if x > 3:
            return HELPER(x)
        return x + 1
    """
    result = quick(old, old.replace("        return x + 1\n", "        return 1 + x\n"), "f")
    assert result["status"] == "no_difference" and result["counts"]["excluded"] > 0, result
    for top in ("from zz_star_missing import *\n", "def setup():\n    global i\n    i = 0\n"):
        old = top + textwrap.dedent("""
        def tail(p: str) -> str:
            i = p.rfind("/") + 1
            return p[i:]
        """)
        result = quick(old, old.replace('    i = p.rfind("/") + 1\n', "    pass\n"), "tail")
        assert result["status"] == "unknown" and result["counts"]["excluded"] > 0, (top, result)
        assert "NameError" not in json.dumps(result), (top, result)


TAIL = 'def tail(p):\n    i = p.rfind("/") + 1\n    return p[i:]\n'
TAIL_NO_I = TAIL.replace('    i = p.rfind("/") + 1\n', "    pass\n")


@pytest.mark.parametrize("old, new, path, name, expected", [
    # removed bindings the new version still reads: undefined
    ({"m.py": TAIL}, {"m.py": TAIL_NO_I}, "m.py", "tail", ["i"]),
    ({"m.py": "import posixpath\ndef base(p):\n    return posixpath.basename(p)\n"},
     {"m.py": "def base(p):\n    return posixpath.basename(p)\n"}, "m.py", "base", ["posixpath"]),
    ({"m.py": "def f():\n    i = 0\n    def g():\n        return i\n    return g()\n"},
     {"m.py": "def f():\n    def g():\n        return i\n    return g()\n"}, "m.py", "f", ["i"]),
    # neither version binds the name: a misspelling, or a name set from outside the module
    ({"m.py": "def total(xs):\n    return sum(xs)\n"}, {"m.py": "def total(xs):\n    return tt if xs else 0\n"},
     "m.py", "total", []),
    # the binding moved where the module's symbol table does not show it
    ({"shop/__init__.py": "", "shop/core.py": "DEBUG = False\ndef line(m):\n    return ('d ' if DEBUG else '') + m\n"},
     {"shop/__init__.py": "from . import core\ncore.DEBUG = False\n",
      "shop/core.py": "def line(m):\n    return ('d ' if DEBUG else '') + m\n"}, "shop/core.py", "line", []),
    ({"m.py": "LOW = 1\nHIGH = 2\ndef is_high(v):\n    return v >= HIGH\n"},
     {"m.py": "import enum\n@enum.global_enum\nclass Level(enum.IntEnum):\n    LOW = 1\n    HIGH = 2\n"
              "def is_high(v):\n    return not v < HIGH\n"}, "m.py", "is_high", []),
    ({"m.py": "NOT_FOUND = 404\ndef missing(s):\n    return s == NOT_FOUND\n"},
     {"m.py": "import sys as _sys\nsetattr(_sys.modules[__name__], 'NOT_FOUND', 404)\ndef missing(s):\n    return NOT_FOUND == s\n"},
     "m.py", "missing", []),
    ({"m.py": "LIMIT = 10\ndef cap(x):\n    return min(x, LIMIT)\n"},
     {"m.py": "import sys\ngetattr(sys, 'modules')[__name__].LIMIT = 10\ndef cap(x):\n    return min(LIMIT, x)\n"},
     "m.py", "cap", []),
    ({"m.py": "from gettext import ngettext\ndef label(n):\n    return ngettext('a', 'b', n)\n"},
     {"m.py": "def label(n):\n    return ngettext('a', 'b', n)\n"}, "m.py", "label", []),
    ({"fmt/__init__.py": "from . import text\nfrom .text import shout\ndef loud(s):\n    return shout(s)\n",
      "fmt/text.py": "def shout(s):\n    return s.upper()\n"},
     {"fmt/__init__.py": "from .text import shout\ndef loud(s):\n    return text.shout(s)\n",
      "fmt/text.py": "def shout(s):\n    return s.upper()\n"}, "fmt/__init__.py", "loud", []),
    # names the module binds in ways the old rule missed: global plus import, a comprehension's walrus, dunders
    ({"m.py": "def _init():\n    global backend\n    import json as backend\n_init()\ndef dumps(o):\n    import json\n    return json.dumps(o)\n"},
     {"m.py": "def _init():\n    global backend\n    import json as backend\n_init()\ndef dumps(o):\n    return backend.dumps(o)\n"},
     "m.py", "dumps", []),
    ({"m.py": "ROWS: list = [LAST := r for r in (1, 2)]\ndef plus(x):\n    return x + 2\n"},
     {"m.py": "ROWS: list = [LAST := r for r in (1, 2)]\ndef plus(x):\n    return x + LAST\n"}, "m.py", "plus", []),
    ({"m.py": "NAME: str = 'x'\ndef names():\n    return ['NAME']\n"},
     {"m.py": "NAME: str = 'x'\ndef names():\n    return list(__annotations__)\n"}, "m.py", "names", []),
    # a local the old version also read from the module elsewhere: the name may exist there
    ({"m.py": "def g():\n    return x\ndef f():\n    x = 1\n    return x\n"},
     {"m.py": "def g():\n    return x\ndef f():\n    return x\n"}, "m.py", "f", []),
    # set from outside by a loop in the package initializer, or a plugin loader: an attribute write
    ({"pkg/__init__.py": "from . import core\nfor _m in (core,):\n    _m.DEBUG = False\n",
      "pkg/core.py": "DEBUG = False\ndef f(x):\n    return -x if DEBUG else x\n"},
     {"pkg/__init__.py": "from . import core\nfor _m in (core,):\n    _m.DEBUG = False\n",
      "pkg/core.py": "def f(x):\n    return -x if DEBUG else x\n"}, "pkg/core.py", "f", []),
    # a package submodule that something else imports: the import system binds it in the package
    ({"pkg/__init__.py": "from . import formats\nfrom .api import Client\ndef describe(x):\n    return formats.label(x)\n",
      "pkg/api.py": "from .formats import label\nclass Client:\n    pass\n", "pkg/formats.py": "def label(x):\n    return str(x)\n"},
     {"pkg/__init__.py": "from .api import Client\ndef describe(x):\n    return formats.label(x)\n",
      "pkg/api.py": "from .formats import label\nclass Client:\n    pass\n", "pkg/formats.py": "def label(x):\n    return str(x)\n"},
     "pkg/__init__.py", "describe", []),
    # a local removed while its read moved into a generator expression or a lambda
    ({"m.py": "def f(xs):\n    k = 2\n    t = 0\n    for x in xs:\n        t += x * k\n    return t\n"},
     {"m.py": "def f(xs):\n    return sum(x * k for x in xs)\n"}, "m.py", "f", ["k"]),
    ({"m.py": "def f(xs):\n    k = 2\n    return [x * k for x in xs]\n"},
     {"m.py": "def f(xs):\n    return list(map(lambda x: x * k, xs))\n"}, "m.py", "f", ["k"]),
    # a method named modules is not sys.modules
    ({"m.py": "def g(model):\n    return list(model.modules())\n" + TAIL},
     {"m.py": "def g(model):\n    return list(model.modules())\n" + TAIL_NO_I}, "m.py", "tail", ["i"]),
])
def test_only_a_binding_the_change_removed_is_left_undefined(old, new, path, name, expected):
    old_slicer = Slicer(DictTree(old), path).slice(path, [name])
    new_slicer = Slicer(DictTree(new), path).slice(path, [name])
    new_world = new_slicer.world(name)
    engine.mark_undefined(old_slicer, new_slicer, new_world)
    marked = sorted(n for info in new_world["modules"].values() for n in info.get("undefined", ()))
    assert marked == expected, new_world["modules"]


def test_a_binding_removed_from_a_renamed_function_is_left_undefined():
    old_slicer = Slicer(DictTree({"m.py": TAIL}), "m.py").slice("m.py", ["tail"])
    new_slicer = Slicer(DictTree({"m.py": "def tail_part(p):\n    return p[i:]\n"}), "m.py").slice("m.py", ["tail_part"])
    new_world = new_slicer.world("tail_part")
    engine.mark_undefined(old_slicer, new_slicer, new_world, {"tail_part": "tail"})
    assert new_world["modules"]["m"].get("undefined") == ["i"]


@pytest.mark.parametrize("source, dynamic", [
    ("from x import *\n", True), ("def f():\n    return globals()\n", True), ("g = globals\n", True),
    ("import builtins as b\nb.exec('x = 1')\n", True), ("from builtins import globals as g\n", True),
    ("import sys as s\ns.modules[__name__].X = 1\n", True), ("from sys import modules\n", True),
    ("import sys\ngetattr(sys, 'modules')\n", True), ("import sys\nsys._getframe().f_globals['X'] = 1\n", True),
    ("def f(g):\n    g.__globals__['X'] = 1\n", True), ("import enum\n@enum.global_enum\nclass C(enum.IntEnum):\n    A = 1\n", True),
    ("import enum\nC = enum.IntEnum._convert_('C', __name__, str.isupper)\n", True),
    ("def _test():\n    import doctest, m\n    return doctest.testmod(m)\n", False),   # a self-import (writes: attribute_stores)
    ("import importlib\nimportlib.import_module(__name__).X = 1\n", True),
    ("def f(model):\n    return list(model.modules())\n", False), ("class C:\n    def f(self):\n        return self.modules\n", False),
    ("import os\nX = os.environ.get('X')\n", False), ("def f(model):\n    model.eval()\n", False),
    ("import ast\nX = ast.literal_eval('1')\n", False),
])
def test_what_counts_as_binding_module_names_the_symbol_table_does_not_show(source, dynamic):
    from tq.claimcheck.slicer import Module, binds_dynamically
    assert binds_dynamically(Module("m", "m.py", False, source)) is dynamic


def test_the_pr_comment_shows_what_a_nameerror_names():
    from tq.claimcheck.cli import outcome_cell
    cell = outcome_cell({"kind": "raise", "error": "builtins.NameError", "message": "name 'a|b`' is not defined"})
    # the message is the explanation; a "|" is escaped for the table, and a backtick widens the fence
    assert cell == "raises `` builtins.NameError: name 'a\\|b`' is not defined ``", cell
    assert outcome_cell({"kind": "raise", "error": "builtins.ValueError", "message": "secret detail"}) == "raises `builtins.ValueError`"


def test_the_depth_check_looks_at_what_the_call_printed():
    # A local import costs the checker's frames at every level (World._import), and here the depth reached
    # shows only in what the function prints.  The depth check used to compare results alone: tier A.
    old = """
    import json

    def _probe(k):
        try:
            return _probe(k + 1)
        except RecursionError:
            return k

    def report(n: int) -> int:
        print(json.dumps({"depth": _probe(0)}))
        return n
    """
    new = """
    def _probe(k):
        import json
        try:
            return _probe(k + 1)
        except RecursionError:
            return k

    def report(n: int) -> int:
        import json
        print(json.dumps({"depth": _probe(0)}))
        return n
    """
    result = quick(old, new, "report", max_examples=20)
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["depth_dependent"], result


@pytest.mark.parametrize("old, new, name", [
    # a function the change left alone that reads a constant the change rewrote (same value)
    ("LIMIT = 100\n\ndef below(x: int) -> bool:\n    return x < LIMIT\n",
     "LIMIT = 10 * 10\n\ndef below(x: int) -> bool:\n    return x < LIMIT\n", "below"),
    # only a decorator's argument changed
    ("import functools\n\n@functools.lru_cache(maxsize=32)\ndef tri(n: int) -> int:\n    return n * (n + 1) // 2\n",
     "import functools\n\n@functools.lru_cache(maxsize=1024)\ndef tri(n: int) -> int:\n    return n * (n + 1) // 2\n", "tri"),
])
def test_lines_of_code_both_versions_share_count_for_each_version(old, new, name):
    # Code objects that differ only in their file name are equal: the line monitor's cache kept the two
    # versions' copies of the same function as one key, and the new version's lines never counted ("the
    # change was not exercised").
    result = quick(old, new, name)
    assert result["status"] == "no_difference", result


def test_each_copy_has_code_of_its_own():
    from tq.claimcheck import runtime
    source = 'def f(x):\n    "doc"\n    return [y for y in (x,)] and (lambda: None)\n'
    a, b = compile(source, "<o>/m.py", "exec"), compile(source, "<n>/m.py", "exec")
    assert a == b                                         # what the monitor's cache used to see
    own_a, own_b = runtime.own_code(a, "<o>/m.py"), runtime.own_code(b, "<n>/m.py")
    assert own_a != own_b
    namespace = {}
    exec(own_a, namespace)
    assert namespace["f"].__doc__ == "doc" and namespace["f"](1)() is None   # nothing else changes
    assert eval(runtime.own_code(compile("lambda: 0", "<o>/m.py", "eval"), "<o>/m.py")).__doc__ is None


def test_a_recursion_limit_python_refuses_is_not_kept():
    # The limit used to be kept before it was set; a refused one then became the headroom of later calls,
    # too small for the checker's own frames ("checker error").
    old = """
    import sys

    def set_depth(n: int) -> bool:
        try:
            sys.setrecursionlimit(n)
        except (ValueError, RecursionError):
            return False
        return True
    """
    new = """
    import sys

    def set_depth(n: int) -> bool:
        try:
            sys.setrecursionlimit(n)
            return True
        except (ValueError, RecursionError):
            return False
    """
    result = quick(old, new, "set_depth", max_examples=20)
    assert result["status"] == "no_difference", result


def test_a_recursion_limit_set_while_a_module_loads_holds_for_the_rest_of_its_loading():
    old = """
    import sys

    sys.setrecursionlimit(10000)

    def _chain(n):
        return () if n == 0 else (_chain(n - 1),)

    class _Table:
        chain = _chain(5000)   # 5000 deep, built when the module loads

    def depth_of(x: int) -> int:
        node, d = _Table.chain, 0
        while node and d < min(x, sys.maxsize):
            node, d = node[0], d + 1
        return d
    """
    new = old.replace("node, d = node[0], d + 1", "d += 1\n            node = node[0]")
    assert new != old
    result = quick(old, new, "depth_of", max_examples=20)
    assert result["status"] == "no_difference", result


def test_a_large_object_has_the_same_size_whatever_order_its_attributes_were_set_in():
    # The count used to stop where it crossed the threshold, so it depended on the order of the attributes.
    old = """
    class Box:
        pass

    BOX = Box()

    def load(n: int) -> int:
        BOX.big = list(range(9000))
        BOX.mid = list(range(5000))
        BOX.small = [n] * 100
        return n
    """
    new = """
    class Box:
        pass

    BOX = Box()

    def load(n: int) -> int:
        BOX.small = [n] * 100
        BOX.mid = list(range(5000))
        BOX.big = list(range(9000))
        return n
    """
    assert quick(old, new, "load", max_examples=20)["status"] == "no_difference"


def test_a_large_table_counts_the_items_of_the_lists_it_holds():
    # A dict of two big lists was sized by its number of keys: a dropped append went unseen.
    old = """
    BUCKETS = {"even": list(range(0, 12000, 2)), "odd": list(range(1, 12000, 2))}

    def add(n: int) -> None:
        BUCKETS["even" if n % 2 == 0 else "odd"].append(n)
    """
    new = """
    BUCKETS = {"even": list(range(0, 12000, 2)), "odd": list(range(1, 12000, 2))}

    def add(n: int) -> None:
        bucket = BUCKETS["even" if n % 2 == 0 else "odd"]
        bucket = bucket + [n]
    """
    result = quick(old, new, "add", max_examples=20)
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == "module state", result


def test_the_size_of_a_large_value_is_its_whole_count_in_any_order():
    from tq.claimcheck import runtime
    Box = type("Box", (), {"__module__": "_cc_t_.m"})
    a, b = Box(), Box()
    a.big, a.small = list(range(9000)), [[1, 2]] * 3
    b.small, b.big = [[1, 2]] * 3, list(range(9000))
    assert runtime.items_over(a, 5000) == runtime.items_over(b, 5000) == 2 + 9000 + 3 + 2
    shared = list(range(6000))
    assert runtime.items_over({"x": shared, "y": shared}, 5000) == 2 + 6000   # one list, met twice, counts once
    cycle = [list(range(6000))]
    cycle.append(cycle)
    assert runtime.items_over(cycle, 5000) == 2 + 6000
    assert runtime.items_over(list(range(100)), 5000) is None
    assert runtime.items_over([list(range(1000)) for _ in range(300)], 5000, cap=50_000) == "more than 50000 items in all (300 at the top level)"


def test_a_cache_a_slow_getter_fills_is_not_a_difference():
    # The old getter runs out of time while the checker reads the result; the new one finishes and fills the
    # object's cache.  The cache was read after the getter ran: a tier-A counterexample.
    old = """
    class Stats:
        def __init__(self, n):
            self.n = n
            self.cache = {}

        @property
        def total(self):
            if "total" not in self.cache:
                self.cache["total"] = _sum_below(10 ** 9) + self.n
            return self.cache["total"]

    def _sum_below(m):
        t = 0
        for i in range(m):
            t += i
        return t

    def make(n: int) -> Stats:
        return Stats(n)
    """
    new = old.replace("""        t = 0
        for i in range(m):
            t += i
        return t""", """        return m * (m - 1) // 2 if m > 0 else 0""").replace("""        return Stats(n)""", """        stats = Stats(n)
        return stats""")
    assert new.count("stats = Stats(n)") == 1
    result = quick(old, new, "make", max_examples=5, seconds=2, call_timeout=0.3)
    assert result["status"] == "no_difference", result


def test_a_getter_slow_on_one_input_is_read_again_on_the_next():
    # A getter that ran out of time once used to be left out for the rest of the search: the direct
    # difference (value 10 against 100) went unseen, and a misleading "second call differs" was reported.
    old = """
    import time

    class Reading:
        def __init__(self, raw, unit):
            self._raw = raw
            self._unit = unit

        @property
        def value(self):
            if self._raw == 0:
                time.sleep(2)   # no sample yet
            return self._raw * self._unit

    def reading(raw: int) -> Reading:
        return Reading(raw, 10)
    """
    result = quick(old, old.replace("Reading(raw, 10)", "Reading(raw, 100)"), "reading", max_examples=20)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert not result["counterexample"]["repeat"] and "second call" not in result["counterexample"]["call"], result


def test_a_slow_read_of_what_a_call_left_does_not_hide_that_one_version_raised():
    # Reading the new version's long list took longer than the call limit, and the input was set aside as
    # if the call had not run: the old version's ValueError on the same input was lost.
    old = """
    def pad(out: list, n: int) -> None:
        if n > 100_000:
            raise ValueError("n too large")
        out.extend([(0, 0)] * n)
    """
    new = """
    def pad(out: list, n: int) -> None:
        out.extend([(0, 0)] * min(n, 400_000))
    """
    result = quick(old, new, "pad", max_examples=20, seconds=4, call_timeout=0.2)
    assert result["status"] == "counterexample", result
    assert "rejected" in result["counterexample"]["class"], result


def test_a_hang_that_finishes_given_more_time_still_gets_the_depth_check():
    # The search saw the new version run past its limit; the confirmation runs (10 seconds a call) saw it
    # finish with a value that depends on the depth reached.  It was reported without the depth check.
    old = """
    def _down(k):
        try:
            return _down(k + 1)
        except RecursionError:
            return k

    def reach(n: int) -> int:
        return _down(0) + n
    """
    new = """
    import time

    def _down(k):
        try:
            return _next(k + 1)
        except RecursionError:
            return k

    def _next(k):
        time.sleep(0.0003)
        return _down(k)

    def reach(n: int) -> int:
        return _down(0) + n
    """
    result = quick(old, new, "_down", max_examples=5, call_timeout=0.5)
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"].get("slow") and result["counterexample"]["depth_dependent"], result


def test_attributes_that_share_one_object_set_in_another_order_are_not_a_difference():
    # Attributes were read in the order they were set, so the attribute met first held the shared list and
    # the other a reference to it: setting them the other way round looked like a change in sharing.
    old = """
    class Pair:
        def __init__(self, items):
            self.first = items
            self.second = items

    def pair(n: int) -> Pair:
        return Pair([n])
    """
    new = old.replace("""            self.first = items
            self.second = items""", """            self.second = items
            self.first = items""")
    assert new != old
    assert quick(old, new, "Pair.__init__", max_examples=20)["status"] == "no_difference"


def test_a_narrowed_except_costs_no_more_than_a_bare_one_where_a_stand_in_exists():
    # A lint cleanup: an unused import of a package the checker does not have removed, and a bare `except:`
    # narrowed to `except RecursionError:`.  Once a stand-in existed, a typed clause named its types through a
    # call (frames), a bare one did not: the new version gave up a few frames higher and logged fewer
    # give-ups (a tier-A counterexample).  A typed clause now costs no frame unless it names a stand-in.
    old = '''
    import logging

    import statsd_metrics_xyz

    SEND_METRICS = False
    log = logging.getLogger(__name__)
    gave_up = []

    def countdown(n: int) -> None:
        if n == 0:
            return None
        try:
            countdown(n - 1)
        except:  # noqa: E722
            gave_up.append(True)
            if SEND_METRICS:
                statsd_metrics_xyz.incr("countdown.gave_up")
            log.debug("countdown gave up")
        return None
    '''
    new = '''
    import logging

    log = logging.getLogger(__name__)
    gave_up = []

    def countdown(n: int) -> None:
        if n == 0:
            return None
        try:
            countdown(n - 1)
        except RecursionError:
            gave_up.append(True)
            log.debug("countdown gave up")
        return None
    '''
    result = quick(old, new, "countdown", max_examples=20)
    assert result["status"] == "no_difference", result


def test_a_stand_in_made_while_a_module_loads_does_not_change_what_it_measured_before():
    # A module measures at import how deep it can recurse, and only then imports a package the checker does
    # not have.  The old version's copy measured before its stand-in existed, the new one's after, 3 frames
    # less: every input was set aside as nondeterministic, and identical code came out 'unknown'.
    old = '''
    def _probe(n=0):
        try:
            return _probe(n + 1)
        except RecursionError:
            return n

    MAX_DEPTH = _probe()

    import fastdepth_ext_xyz

    def depth_budget(used: int) -> int:
        if used is None:
            return fastdepth_ext_xyz.budget()
        return MAX_DEPTH - used
    '''
    new = old.replace("return MAX_DEPTH - used", "return -used + MAX_DEPTH")
    assert new != old
    result = quick(old, new, "depth_budget", max_examples=20)
    assert result["status"] == "no_difference", result


def test_the_depth_check_does_not_count_module_data_a_call_left_alone():
    # Module data holding the module's own __name__, which names each copy: the depth check used to compare
    # all the module's data as read, and gave a plain difference (x*2 against x*3) the recursion caveat.
    old = '''
    import logging

    LOGGER_NAME = __name__
    log = logging.getLogger(LOGGER_NAME)

    def scale(x: int) -> int:
        log.debug("scaling %r", x)
        return x * 2
    '''
    new = old.replace("return x * 2", "return x * 3")
    result = quick(old, new, "scale", max_examples=20)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert not result["counterexample"].get("depth_dependent"), result


def test_the_size_of_large_data_follows_what_its_forms_read(monkeypatch):
    from tq.claimcheck import runtime
    monkeypatch.setattr(runtime, "under_test", lambda cls: getattr(cls, "__module__", "") == __name__)
    # A tuple shared rather than built again: the forms show a tuple wherever it is (they do not track
    # tuples), so the count does too.
    pair = (None, None)
    assert runtime.items_over({k: pair for k in range(6000)}, 100) == runtime.items_over(
        {k: (None, None) for k in range(6000)}, 100) == 18000

    # An attribute turned into a property, or a class-level default moved into __init__: the same names read.
    class Stored:
        def __init__(self, x):
            self.x, self.norm, self.tags = x, x * 2, ("a", "b")

    class Getter:
        def __init__(self, x):
            self.x, self.tags = x, ("a", "b")

        @property
        def norm(self):
            return self.x * 2

    class Default:
        tags = ("a", "b")

        def __init__(self, x):
            self.x = x

        @property
        def norm(self):
            return self.x * 2
    sizes = {runtime.items_over([cls(i) for i in range(4000)], 100) for cls in (Stored, Getter, Default)}
    assert sizes == {4000 * (1 + 3 + 2)}, sizes

    # Past the cap the size still says how many items the top level holds: a call that removes one shows.
    index = {i: [i, -i, i] for i in range(70000)}
    before = runtime.items_over(index, 10_000)
    del index[0]
    assert before.startswith("more than") and runtime.items_over(index, 10_000) != before


def test_a_shared_tuple_hoisted_out_of_a_loop_is_not_a_difference():
    old = '''
    TABLE = {i: (i, i) for i in range(6000)}

    def reset(keys: list[int], default: int) -> int:
        for k in keys:
            TABLE[k] = (default, default)
        return len(TABLE)
    '''
    new = old.replace('''        for k in keys:
            TABLE[k] = (default, default)''', '''        pair = (default, default)
        for k in keys:
            TABLE[k] = pair''')
    assert new != old
    result = quick(old, new, "reset", max_examples=20)
    assert result["status"] == "no_difference", result


def test_an_attribute_turned_into_a_property_shows_a_shared_object_in_the_same_place():
    # The object is met first through the dict in one version (stored attributes are read before getters run)
    # and through the attribute in the other: it used to look shared the other way round (a tier-B "same
    # object" counterexample).  Where a shared object's full form goes no longer depends on reading order.
    old = '''
    class Config:
        def __init__(self, limits: list[int], name: str):
            self.settings = {"limits": limits, "name": name}
            self.limits = self.settings["limits"]
    '''
    new = '''
    import functools

    class Config:
        def __init__(self, limits: list[int], name: str):
            self.settings = {"limits": limits, "name": name}

        @functools.cached_property
        def limits(self):
            return self.settings["limits"]
    '''
    result = quick(old, new, "Config.__init__", max_examples=20)
    assert result["status"] == "no_difference", result


def test_place_moves_a_shared_object_to_where_a_walk_of_the_forms_meets_it_first(monkeypatch):
    from tq.claimcheck import runtime

    class Holder:
        def __init__(self, shared):
            self.b = shared

        @property
        def a(self):   # read after what the object stores, though its name comes first
            return self.b

    monkeypatch.setattr(runtime, "under_test", lambda cls: cls is Holder)
    shared = [1, 2]
    reading = runtime.Canon()
    form = reading(Holder(shared), ("self",))
    (name_a, read_a), (name_b, read_b) = form[2]
    assert (name_a, name_b) == ("a", "b") and read_a[0] == "ref" and read_b[0] == "list"   # met first at b
    (placed,) = reading.placed(form)
    (_, placed_a), (_, placed_b) = placed[2]
    assert placed_a == ("list", (("int", 1), ("int", 2)))
    assert placed_b == ("ref", ("self", ("a", "a")), placed_a), placed
    plain = runtime.Canon()   # forms read in their own order are left as they are
    forms = plain({"x": shared, "y": [shared]}, ("result",))
    assert plain.placed(forms)[0] is forms


def test_a_call_that_changes_data_past_the_count_cap_still_shows():
    old = '''
    INDEX = {i: (i, -i) for i in range(70000)}

    def forget(key: int) -> None:
        INDEX.pop(key, None)
    '''
    new = old.replace('''        INDEX.pop(key, None)''', '''        if key in INDEX:
            INDEX[key] = None''')
    result = quick(old, new, "forget", max_examples=20)
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == "module state", result


def test_a_module_object_with_a_getter_that_waits_does_not_hide_what_a_call_did_to_its_argument():
    # A getter that ran out of time anywhere (here on a module-level object, read before every call) used to
    # leave all a call left behind out of the comparison: the old version's sort of its argument went unseen.
    old = '''
    import time

    class Settings:
        def __init__(self):
            self.ascending = True

        @property
        def remote_flags(self):
            time.sleep(30)
            return {}

    SETTINGS = Settings()

    def normalize(items: list[int]) -> int:
        if SETTINGS.ascending:
            items.sort()
        return len(items)
    '''
    new = old.replace('''        if SETTINGS.ascending:
            items.sort()
        return len(items)''', '''        ordered = sorted(items) if SETTINGS.ascending else items
        return len(ordered)''')
    assert new != old
    result = quick(old, new, "normalize", max_examples=10, seconds=6, call_timeout=0.5)
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == "mutation", result


def test_a_getter_slow_in_one_version_while_the_arguments_are_read_is_no_difference():
    # What the old getter printed while the checker read the argument, against nothing from the new one,
    # whose getter ran out of time: a "printed output differs" that is the checker's reading, not the call.
    old = '''
    class Report:
        def __init__(self, rows: list[int]):
            self.rows = rows

        @property
        def total(self):
            t = sum(self.rows)
            print("total", t)
            return t

    def count_rows(report: Report) -> int:
        return len(report.rows)
    '''
    new = old.replace('''        def total(self):
            t = sum(self.rows)''', '''        def total(self):
            import time
            time.sleep(2)
            t = sum(self.rows)''').replace("        return len(report.rows)", "        n = len(report.rows)\n        return n")
    assert new.count("time.sleep(2)") == 1 and "n = len" in new
    result = quick(old, new, "count_rows", max_examples=5, seconds=4, call_timeout=0.5)
    assert result["status"] != "counterexample", result


def test_a_one_class_tuple_or_a_bare_clause_reaches_the_same_c_depth_as_a_class():
    # flake8-bugbear B013 and E722: `except (Exception,):` written as `except Exception:` or as a bare `except:`.
    # The recursion goes through C (a loop over map()) with the recursion limit raised, so the C recursion
    # limit stops it, and each level has run its handler before the deepest one.  The clause test used to call
    # C functions (isinstance, any, map), which take C recursion that Python's own matching does not: at the
    # deepest point the clause itself raised, and one version came out a level short (tier A).
    old = '''
    import sys

    sys.setrecursionlimit(100_000)


    def reach(n: int) -> int:
        try:
            if n < 0:
                raise ValueError("negative")
            deepest = 0
            for below in map(reach, (-1, n - 1) if n else ()):
                deepest = max(deepest, below + 1)
            return deepest
        except (Exception,):
            return 0
    '''
    for clause in ("        except Exception:\n", "        except:\n"):
        new = old.replace("        except (Exception,):\n", clause)
        assert new != old
        result = quick(old, new, "reach", max_examples=30, seconds=4)
        assert result["status"] != "counterexample", (clause, result)


def test_an_except_clause_holding_an_assignment_expression_is_left_as_written():
    # Python allows no assignment expression in a list comprehension's iterable, where the clause test puts
    # the clause: the function could not be defined in either version, and a real change went unseen.
    old = '''
    def ratio(a: int, b: int) -> str:
        try:
            return str(a // b)
        except (caught := ZeroDivisionError):
            return "undefined: " + caught.__name__
    '''
    new = old.replace("str(a // b)", "str(int(a / b))")
    result = quick(old, new, "ratio", max_examples=40, seconds=4)
    assert result["status"] == "counterexample", result


def test_an_attribute_turned_into_a_property_counts_the_same_in_large_data(monkeypatch):
    # The property reads a private attribute: an object showed one name more (the private one), and a module
    # table past the copy limit in one version only (or of another size) was a tier-A "module state" change.
    from tq.claimcheck import runtime

    class Stored:
        def __init__(self, name):
            self.name = name

    class Backed:
        def __init__(self, name):
            self._name = name

        @property
        def name(self):
            return self._name

    monkeypatch.setattr(runtime, "under_test", lambda cls: cls in (Stored, Backed))
    stored = runtime.items_over([Stored([i]) for i in range(3000)], 5000)
    backed = runtime.items_over([Backed([i]) for i in range(3000)], 5000)
    assert stored == backed == 3000 + 3000 + 3000, (stored, backed)   # the list, one name each, one item each


def test_two_unread_iterators_are_not_read_as_one_shared_object(monkeypatch):
    # Every unread iterator's form is one constant; a tracked iterator object registered with it made the
    # placement of shared objects (run here because a getter is read after what the object stores) turn
    # every other unread iterator into a reference to it: "self.b is the same object as self.a" (tier B).
    from tq.claimcheck import runtime

    class Count:   # an iterator object of the code under test: it has a __dict__, so it is tracked
        def __init__(self):
            self.n = 1

        def __iter__(self):
            return self

        def __next__(self):
            raise StopIteration

    class Feed:
        def __init__(self):
            self.items = [[1]]
            self.a = Count()
            self.b = iter([0])

        @property
        def first(self):   # read after `items`, though its name comes first
            return self.items[0]

    monkeypatch.setattr(runtime, "under_test", lambda cls: cls in (Count, Feed))
    reading = runtime.Canon(consume=False)
    (form,) = reading.placed(reading(Feed(), ("self",)))
    attributes = dict(form[2])
    assert attributes["a"] == attributes["b"] == ("iterator", ("unread",)), attributes
    assert attributes["first"][0] == "list" and attributes["items"][1][0][0] == "ref", attributes


def test_a_module_getter_slow_in_one_version_only_does_not_hide_a_different_result():
    # The old version's module-level object has a property slower than the call's time limit (the new one
    # fills it at once); f never reads it.  Every input was set aside ("a getter ran out of time in one version
    # only"): what a call left behind was read slowly in one version, but each result had been read in full
    # before that, and the results differ.
    old = '''
    import time


    class Cfg:
        def __init__(self, delay):
            self.delay = delay

        @property
        def ready(self):
            time.sleep(self.delay)
            return True


    CFG = Cfg(1.0)


    def f(x: int):
        return x + 1 if CFG is not None else 0
    '''
    new = old.replace("CFG = Cfg(1.0)", "CFG = Cfg(0)").replace("x + 1 if", "x + 2 if")
    assert new.count("Cfg(0)") == 1 and "x + 2" in new
    result = quick(old, new, "f", max_examples=10, seconds=4, call_timeout=0.4)
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == "value", result


def test_a_module_getter_slow_only_until_a_cache_fills_is_read_again_once_it_is_fast():
    # A module-level object's property is slow until a call has filled the cache behind it; once a getter of a
    # module object had run out of time it was never read again, and what the calls did through it went unseen.
    old = '''
    import time


    def _make():
        data = {}

        def get():
            return data.get("v")

        def put(v):
            data["v"] = v
        return get, put


    _get, _put = _make()


    class Store:
        @property
        def total(self):
            v = _get()
            if v is None:
                time.sleep(1.0)
                return 0
            return v


    STORE = Store()


    def add(x: int):
        if STORE is None:
            return 0
        _put((_get() or 0) + x)
        return None
    '''
    new = old.replace("_put((_get() or 0) + x)", "_put((_get() or 0) + 2 * x)")
    assert new != old
    result = quick(old, new, "add", max_examples=10, seconds=4, call_timeout=0.4)
    assert result["status"] == "counterexample", result


def _slow_getter_reads(monkeypatch, slow_at, calls_run=40):
    """Read a module object's property once per simulated call, the way the checker reads module data, with
    the getter slow at the given call numbers: (calls at which the getter ran, the values read)."""
    import time
    from tq.claimcheck import runtime
    entered, calls = [], [0]

    class Remote:
        @property
        def flags(self):
            entered.append(calls[0])
            if calls[0] in slow_at:
                time.sleep(0.4)   # longer than any limit below: interrupted
            return 1

    remote = Remote()
    monkeypatch.setattr(runtime, "READ_SECONDS", [0.1])
    monkeypatch.setattr(runtime, "CALLS", [calls])
    monkeypatch.setattr(runtime, "READING_MODULE", [True])
    monkeypatch.setattr(runtime, "_SLOW_KEPT", {})
    monkeypatch.setattr(runtime, "_SLOW_GETTERS", set())
    monkeypatch.setattr(runtime, "_SLOW_MODULE_GETTERS", set())
    read = []
    for n in range(1, calls_run + 1):
        calls[0] = n
        runtime._SLOW_GETTERS.clear()   # as at the start of every call
        runtime._SLOW_MODULE_GETTERS.clear()
        read.append(runtime.read_attribute(remote, "flags"))
        again = runtime.read_attribute(remote, "flags")   # read again in the same call: not run again while slow
        assert isinstance(again, runtime.Unreadable) == isinstance(read[-1], runtime.Unreadable)
    return entered, read


def test_a_module_getter_that_stays_slow_is_tried_at_the_next_calls_then_at_doubling_gaps(monkeypatch):
    # A module-level object's getter that had run out of time was tried again, with 0.05 s, at every later call
    # in every copy: with one that never finishes, a search ran a third as many inputs in its time.  It is now
    # tried at each of the next KEPT_TRIES calls, then at gaps that double, and read as any getter is from the
    # first call at which it finishes in time.
    from tq.claimcheck import runtime
    assert runtime.KEPT_TRIES == 4
    entered, read = _slow_getter_reads(monkeypatch, slow_at=set(range(1, 21)))
    assert entered[:8] == [1, 2, 3, 4, 5, 7, 11, 19]
    assert entered[8:] == [n for n in range(35, 41) for _ in (0, 1)]   # fast from call 21, tried at 35, then read
    assert all(isinstance(r, runtime.Unreadable) for r in read[:34]) and read[34:] == [1] * 6
    assert runtime._SLOW_KEPT == {}


def test_a_module_getter_slow_at_doubling_moments_is_read_at_every_other_call(monkeypatch):
    # A getter slow just as a table it keeps reaches a power-of-two size: tries at gaps that double from the
    # start landed on those moments every time, so it was left out for the whole search though fast at almost
    # every call (a reviewer's tier-A difference became "no difference").  It is tried at the next calls first.
    from tq.claimcheck import runtime
    slow = {2, 3, 5, 9, 17, 33}
    entered, read = _slow_getter_reads(monkeypatch, slow_at=slow)
    for n, value in enumerate(read, start=1):
        assert (value == 1) == (n not in slow), (n, value)


def test_a_slow_module_getter_is_left_out_on_module_objects_only(monkeypatch):
    # A module object's getter that ran out of time was left out on every object of its class for the rest of
    # the call, the call's own result among them: a fresh copy, whose first calls run it out of time, missed a
    # difference in the result that the long-lived copies saw, so the difference never confirmed (round 14).
    # Left out on its own object only, a class of many slow module objects cost a time limit each, before and
    # after every call, and a search ran out of time (round 14).  It is left out on the class's module objects
    # while the module's data is read, and never on the call's result.
    import time
    from tq.claimcheck import runtime

    class Reading:
        def __init__(self, slow):
            self.slow = slow

        @property
        def label(self):
            if self.slow:
                time.sleep(0.4)
            return "kWh"

    last, other, result, calls = Reading(True), Reading(True), Reading(False), [1]
    monkeypatch.setattr(runtime, "READ_SECONDS", [0.1])
    monkeypatch.setattr(runtime, "CALLS", [calls])
    monkeypatch.setattr(runtime, "_SLOW_KEPT", {})
    monkeypatch.setattr(runtime, "_SLOW_GETTERS", set())
    monkeypatch.setattr(runtime, "_SLOW_MODULE_GETTERS", set())
    monkeypatch.setattr(runtime, "READING_MODULE", [True])
    for call in (1, 2):
        calls[0] = call
        runtime._SLOW_GETTERS.clear()   # as at the start of every call
        runtime._SLOW_MODULE_GETTERS.clear()
        runtime.READING_MODULE[0] = True
        assert isinstance(runtime.read_attribute(last, "label"), runtime.Unreadable)   # ran out of time, then not due
        started = time.monotonic()
        assert isinstance(runtime.read_attribute(other, "label"), runtime.Unreadable)   # not run: no second limit
        assert time.monotonic() - started < 0.05
        runtime.READING_MODULE[0] = False
        assert runtime.read_attribute(result, "label") == "kWh"   # the call's result: read
        entry = runtime._SLOW_KEPT[(id(last), "label")]
        entry[2] = 5   # not due before call 5


def test_the_copies_file_tags_are_left_out_of_printed_text():
    from tq.claimcheck import runtime
    for tag in ("old", "new", "ctl", "o0", "n2", "c1", "od", "nd", "cd", "ox3", "nx12", "nload"):
        filename = runtime.World({"modules": {}}, tag).filename("pkg/m.py")
        # The line number after one of the code's files is left out as well: an edit above the line moves it.
        assert runtime.clean(f'  File "{filename}", line 3, in f') == '  File "pkg/m.py", line ?, in f'
        assert runtime.clean(f"{filename}:197: RuntimeWarning: bool is used") == "pkg/m.py:?: RuntimeWarning: bool is used"
        assert runtime.clean(f"<frame, file '{filename}', line 12, code g>") == "<frame, file 'pkg/m.py', line ?, code g>"
        assert runtime.clean(f"<cc:{tag}>/parcels.csv:12") == "parcels.csv:12"   # not one of the code's files
        # A path the code builds from its file name (the inspect idiom): the directory, a file next to it.
        assert runtime.clean(f"{filename.rsplit('/', 1)[0]}/rates.csv") == "pkg/rates.csv"
        assert runtime.clean(f"<cc:{tag}>/parcels.csv") == "parcels.csv"
        assert runtime.clean(f"data in [<cc:{tag}>]") == "data in []"
    assert runtime.clean("<b>/bold and <abc>/x") == "<b>/bold and <abc>/x"
    # The program's own text that looks like a tag is kept: every tag-shaped prefix was left out, so a dry-run
    # planner's "mv <old>/job-0 <new>/job-0" and its swapped version printed the same (round 14).
    for text in ("mv <old>/job-0 <new>/job-0", "<new>/pkg/m.pyc", "<old>/pkg/m.py.bak", "<n0>/pkg/m.py2", "<ctl>/pkg"):
        assert runtime.clean(text) == text, text


def test_a_line_a_rewrite_moved_is_no_difference_in_what_the_code_prints():
    # A rewrite that changes nothing but where a line is printed a warning at m.py:6 in one version and m.py:7 in
    # the other: four of the standard library's behavior-preserving rewrites (glob.py) came out tier B on that
    # alone (round 16).  The code's own line numbers are left out of what a call printed; the message still counts.
    old = """
    import warnings

    def scaled(x: int) -> int:
        if x < 0:
            warnings.warn("negative input")
        return x * 2
    """
    new = """
    import warnings

    def scaled(x: int) -> int:
        doubled = x * 2
        if x < 0:
            warnings.warn("negative input")
        return doubled
    """
    assert check(old, new, "scaled")["status"] == "no_difference"
    result = check(old, new.replace("negative input", "negative value"), "scaled")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["class"] == "error output differs (warnings or log messages on stderr)", result
    assert result["counterexample"]["new"]["stderr"].startswith("m.py:?: UserWarning: negative value"), result


def test_an_interruption_where_python_cannot_raise_it_prints_nothing(monkeypatch):
    # The time limit's interruption can come while Python runs code whose exceptions it cannot raise (a __del__
    # method, a garbage-collector callback such as the search library's own).  Python then printed
    # "Exception ignored in ..." to the standard error, which a call's printed output took in on some runs
    # only: a reviewer's case came out tier B with a depth caveat on one run in three.
    import time
    from tq.claimcheck import runtime
    seen = []
    recorder = lambda unraisable: seen.append(unraisable.exc_type)
    monkeypatch.setattr(sys, "unraisablehook", recorder)
    monkeypatch.setattr(sys, "__unraisablehook__", sys.__unraisablehook__)
    monkeypatch.setattr(runtime, "_PREVIOUS_HOOK", [None])
    runtime.quiet_unraisable()
    # it stands in for the default hook, which code under test may look for, keep, or put back
    assert sys.unraisablehook is runtime._unraisable is sys.__unraisablehook__

    class Slow:
        def __del__(self):
            time.sleep(0.4)   # the limit passes here

    started = time.monotonic()
    with pytest.raises(runtime.CallTimeout):
        with runtime.timeout(0.1):
            Slow()   # deleted at once: its __del__ is interrupted
            time.sleep(1.0)   # and the interruption comes again here
    assert time.monotonic() - started < 0.4
    assert seen == []

    class Raises:
        def __del__(self):
            raise ValueError("raised in __del__")

    with runtime.timeout(1.0):
        Raises()   # anything else is reported as Python would report it
    assert seen == [ValueError]
    assert sys.unraisablehook is runtime._unraisable   # the limits leave the hook alone


def test_each_copy_has_its_own_unraisable_hook(monkeypatch):
    # The two versions run in one process: a hook one version's module installed stayed in place for the other.
    from tq.claimcheck import runtime
    monkeypatch.setattr(sys, "unraisablehook", sys.unraisablehook)
    monkeypatch.setattr(sys, "__unraisablehook__", sys.__unraisablehook__)
    monkeypatch.setattr(runtime, "_PREVIOUS_HOOK", [lambda unraisable: None])
    runtime.quiet_unraisable()
    first, second = runtime.World({"modules": {}}, "o0"), runtime.World({"modules": {}}, "n0")
    mine = lambda unraisable: None
    first.enter(lambda: setattr(sys, "unraisablehook", mine))
    assert sys.unraisablehook is runtime._unraisable   # outside the copy: the checker's own
    assert second.enter(lambda: sys.unraisablehook is sys.__unraisablehook__)   # the other copy: the default
    assert first.enter(lambda: sys.unraisablehook) is mine   # the copy's own, again


def test_code_that_deletes_the_hooks_leaves_them_deleted_in_its_own_copy_only(monkeypatch):
    # Deleting sys.unraisablehook in a call stopped the next time limit with an AttributeError (a reviewer's case).
    from tq.claimcheck import runtime
    monkeypatch.setattr(sys, "unraisablehook", sys.unraisablehook)
    monkeypatch.setattr(sys, "__unraisablehook__", sys.__unraisablehook__)
    monkeypatch.setattr(runtime, "_PREVIOUS_HOOK", [lambda unraisable: None])
    runtime.quiet_unraisable()
    copy = runtime.World({"modules": {}}, "o0")

    def delete():
        del sys.unraisablehook
        del sys.__unraisablehook__

    with runtime.timeout(1.0):
        copy.enter(delete)
    with runtime.timeout(1.0):
        pass
    assert sys.unraisablehook is runtime._unraisable   # outside the copy: the checker's own, put back
    assert copy.enter(lambda: hasattr(sys, "unraisablehook")) is False   # the copy's code deleted it
    runtime.World({"modules": {}}, "n0")   # and a new copy is made all the same


_HOOK_COMMON = '''
import sys


class Lease:
    def __init__(self, broken):
        self.broken = broken

    def __del__(self):
        if self.broken:
            raise RuntimeError("lease could not be released")
'''


def test_a_module_that_chains_an_unraisable_hook_is_checked_as_it_runs():
    # A module that, when imported, chains a hook onto the one it finds (marking each report on stdout) and an
    # extract-function refactor: the module's hook had captured the checker's, which put itself back on top
    # at the next time limit, and the chain recursed as deep as the stack allowed: a tier-B "printed output
    # differs" on a refactor that changes nothing.
    chain = _HOOK_COMMON + '''

_previous_hook = sys.unraisablehook


def _mark(unraisable):
    sys.stdout.write("!")
    try:
        _previous_hook(unraisable)
    except Exception:
        pass


sys.unraisablehook = _mark
'''
    old = chain + '''

def renew(n: int) -> int:
    lease = Lease(n < 0)
    del lease
    return min(n + 1, sys.maxsize)
'''
    new = chain + '''

def renew(n: int) -> int:
    _probe(n)
    return min(n + 1, sys.maxsize)


def _probe(n):
    lease = Lease(n < 0)
    del lease
'''
    result = quick(old, new, "renew", max_examples=30, seconds=3)
    assert result["status"] == "no_difference", result


def test_a_module_that_installs_its_hook_only_in_place_of_the_default_does_so():
    # A library hook installed only while the default is in place ("has the program a hook of its own?") saw
    # the checker's hook and stayed out: a report a real run prints on stdout went to stderr, and a tier-A
    # "printed output differs" became a tier-B stderr difference.
    common = _HOOK_COMMON + '''

def _report(unraisable):
    sys.stdout.write(f"lost: {unraisable.exc_value}\\n")


sys.unraisablehook = _report if sys.unraisablehook is sys.__unraisablehook__ else sys.unraisablehook
'''
    old = common + '''

def renew(n: int) -> int:
    lease = Lease(n < 0)
    del lease
    return min(n + 1, sys.maxsize)
'''
    new = old.replace("Lease(n < 0)", "Lease(n <= 0)")
    result = quick(old, new, "renew", max_examples=30, seconds=3)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == "printed output differs", result


def test_a_module_that_passes_reports_on_to_the_hook_it_found_shows_them():
    # A module hook that hands each report on to the hook it found when imported: that was the checker's, which
    # dropped it, so a __del__ that fails in one version only printed nothing in either (a missed difference).
    common = _HOOK_COMMON + '''

_previous_hook = sys.unraisablehook


def _pass_on(unraisable):
    try:
        _previous_hook(unraisable)
    except Exception:
        pass


sys.unraisablehook = _pass_on
'''
    old = common + '''

def renew(n: int) -> int:
    lease = Lease(n < 0)
    del lease
    return min(n + 1, sys.maxsize)
'''
    new = old.replace("Lease(n < 0)", "Lease(n <= 0)")
    result = quick(old, new, "renew", max_examples=30, seconds=3)
    assert result["status"] == "counterexample", result


def test_a_module_that_reads_its_hook_back_gives_the_same_result_in_the_repro_script():
    # The repro script loaded the module outside any time limit, so the checker's hook was put back between
    # two module statements and the module saw its hook gone there only: a tier-A difference found in the
    # search did not reproduce ("unknown").
    common = '''
import sys


def _quiet(unraisable):
    pass


sys.unraisablehook = _quiet
QUIET = sys.unraisablehook is _quiet
'''
    old = common + '''

def scale(n: int) -> int:
    return n * 2 if QUIET else n
'''
    new = old.replace("n * 2 if QUIET", "n * 3 if QUIET")
    result = quick(old, new, "scale", max_examples=30, seconds=3)
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_a_hook_the_module_installs_is_found_whatever_name_it_is_set_through():
    from tq.claimcheck import astutil
    tree = ast.parse(textwrap.dedent("""
    import sys
    import sys as system

    def report(unraisable):
        sys.unraisablehook = report   # inside a definition: not a module-level statement

    sys.unraisablehook = report
    if True:
        system.unraisablehook = report
    setattr(sys, "unraisablehook", report)
    print(sys.unraisablehook)
    sys.unraisablehook(None)
    """))
    assert astutil.setting_statements(tree.body) == [3, 4, 5]


def test_a_hook_the_module_installs_is_part_of_both_versions_whatever_the_function_uses():
    # A module that installs a hook printing errors in destructors on stdout, and a cleanup that replaces
    # sys.stdout.write with print, the function's only use of sys: the hook statement was in the old version's
    # slice only, so the new version's report went to stderr and the printed outputs differed (a tier-A
    # difference on a refactor that changes nothing, round 14).
    old = _HOOK_COMMON.replace("broken", "n").replace("if self.n:", "if self.n < 0:") + '''

def _report(unraisable):
    print(f"warning: {unraisable.exc_type.__name__}: {unraisable.exc_value}")


sys.unraisablehook = _report


def renew(n: int) -> int:
    lease = Lease(n)
    del lease
    sys.stdout.write(f"renewed {n}\\n")
    return n + 1
'''
    new = old.replace('sys.stdout.write(f"renewed {n}\\n")', 'print(f"renewed {n}")')
    assert new != old and "if self.n < 0:" in old
    result = quick(old, new, "renew", max_examples=30, seconds=3)
    assert result["status"] == "no_difference", result


def test_the_checkers_interruption_never_reaches_a_hook_the_code_installed(monkeypatch):
    # A getter's time limit ran out inside a __del__, where Python cannot raise the interruption, and Python
    # handed it to the module's own hook, which printed a warning no real run prints (a tier-A difference on a
    # refactor that moved a slow release out of __del__, round 14).  While a limit has fired, a filter stands in
    # front of the code's hook and drops the interruption; once none is pending the code's hook is back.
    import time
    from tq.claimcheck import runtime
    monkeypatch.setattr(sys, "unraisablehook", sys.unraisablehook)
    monkeypatch.setattr(sys, "__unraisablehook__", sys.__unraisablehook__)
    monkeypatch.setattr(runtime, "_PREVIOUS_HOOK", [lambda unraisable: None])
    runtime.quiet_unraisable()
    copy, seen = runtime.World({"modules": {}}, "o0"), []
    report = lambda unraisable: seen.append(unraisable.exc_type)   # does not hand anything on
    copy.enter(lambda: setattr(sys, "unraisablehook", report))

    class Lease:
        def __del__(self):
            time.sleep(0.4)   # the limit passes here

    def interrupted():
        with pytest.raises(runtime.CallTimeout):
            with runtime.timeout(0.1):
                Lease()   # deleted at once: its __del__ is interrupted
                time.sleep(1.0)   # and the interruption comes again here
        return sys.unraisablehook

    assert copy.enter(interrupted) is report
    assert seen == []
    assert sys.unraisablehook is runtime._unraisable   # outside the copy: the checker's own

    class Raises:
        def __del__(self):
            raise ValueError("raised in __del__")

    def release():
        Raises()   # deleted at once, in the copy

    copy.enter(release)   # anything else reaches the code's hook
    assert seen == [ValueError]


def test_text_of_the_programs_own_that_looks_like_a_copys_file_tag_is_kept():
    # A dry-run planner whose placeholder roots are "<old>" and "<new>", and a refactor that swaps source and
    # destination: every tag-shaped prefix was left out of values and printed text, so the returned paths and
    # the printed plans looked the same in both versions (a missed difference, round 14).
    old = '''
    from pathlib import PurePosixPath


    def plan_move(n: int) -> PurePosixPath:
        name = f"job-{n}"
        src = PurePosixPath("<old>") / name
        dst = PurePosixPath("<new>") / name
        print(f"mv {src} {dst}")
        return dst
    '''
    new = '''
    from pathlib import PurePosixPath


    def plan_move(n: int) -> PurePosixPath:
        name = f"job-{n}"
        src, dst = (PurePosixPath(root) / name for root in ("<new>", "<old>"))
        print(f"mv {src} {dst}")
        return dst
    '''
    result = quick(old, new, "plan_move", max_examples=30, seconds=3)
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_a_slow_module_object_does_not_hide_a_difference_in_the_result():
    # A module-level object of the result's class whose getter waits: a fresh copy's first calls ran it out of
    # time and left the getter out on the result too, so a difference in the result's unit never confirmed on
    # fresh copies, and the search ended with a tier-B difference on 2**63 (round 14).
    old = '''
    import sys
    import time


    class Reading:
        def __init__(self, raw, waiting=False):
            self.raw = raw
            self.waiting = waiting

        @property
        def unit(self):
            if self.waiting:
                time.sleep(1.0)   # the meter has not answered yet
            return "kWh"


    LAST = Reading(None, waiting=True)


    def reading(raw: int) -> Reading:
        if LAST is None:
            return None
        if raw > 100:
            raw = 100
        return Reading(raw)
    '''
    new = old.replace('return "kWh"', 'return "Wh"').replace("if raw > 100:", "if 101 < raw <= sys.maxsize:")
    result = quick(old, new, "reading", max_examples=30, seconds=4, call_timeout=0.3)
    # The difference in the result's unit, on an ordinary input; the getter of LAST was cut short in the copies
    # it showed in, which the report says (tier B: a getter cut short may leave state no caller reaches).
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert "edge-case" not in " ".join(result["caveats"]), result
    assert any("cut short a getter" in c and "Reading.unit" in c for c in result["caveats"]), result


def test_a_fixed_phase_goes_on_after_a_difference_fresh_copies_do_not_repeat():
    # The boundary sweep stopped at its first difference.  When fresh copies did not repeat it (it needs the
    # state two earlier calls leave behind), the rest of the sweep was never run, and no later phase tried the
    # input that differs on its own (100): "unknown" in place of a tier-A difference (round 14).
    old = '''
    _seen = []


    def tally(n: int) -> int:
        _seen.append(n)
        return n
    '''
    new = '''
    _seen = []


    def tally(n: int) -> int:
        _seen.append(n)
        if len(_seen) >= 3 and n < 5:   # only after two earlier calls
            return n + 1
        return n + 1 if n == 100 else n
    '''
    result = quick(old, new, "tally", max_examples=30, seconds=3)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["call"] == "tally(100)", result["counterexample"]


def test_a_path_built_from_the_codes_own_file_name_is_the_same_in_every_copy():
    # A helper finds a data file next to the module from its code's own file name (the inspect idiom, which also
    # works where __file__ is not set).  Printed text left out a copy's tag only before the exact path of a file
    # a copy loaded, so each copy printed another directory: the old version's own runs disagreed and every
    # input was set aside as nondeterministic ("unknown" for a real change), and where only the new version used
    # the helper its paths looked like a difference (a false tier-B counterexample) (round 15).
    old = '''
    import inspect
    import os


    def _data_path(name):
        here = os.path.dirname(inspect.getfile(inspect.currentframe()))
        return os.path.join(here, name)


    def letter_postage(grams: int) -> int:
        print("rate table:", _data_path("rates.csv"))
        if grams <= 20:
            return 85
        return 85 + (grams - 20) // 50 * 40


    def parcel_postage(grams: int) -> int:
        print("rate table:", os.path.join(os.path.dirname(__file__), "parcels.csv"))
        return 450 + grams // 500 * 120
    '''
    new = old.replace("85 + (grams - 20) // 50 * 40", "85 + -(-(grams - 20) // 50) * 40").replace(
        'os.path.join(os.path.dirname(__file__), "parcels.csv")', '_data_path("parcels.csv")')
    assert new.count("_data_path(") == 3
    letter = quick(old, new, "letter_postage", max_examples=30, seconds=3, call_timeout=0.5)
    assert letter["status"] == "counterexample" and letter["tier"] == "A", letter
    parcel = quick(old, new, "parcel_postage", max_examples=30, seconds=3, call_timeout=0.5)
    assert parcel["status"] == "no_difference", parcel


_TRACKER = '''
import sys

import errortracker

errortracker.init(dsn="https://key@errors.example.com/42", environment="production")


def _report_unraisable(unraisable):
    errortracker.capture_exception(unraisable.exc_value)


sys.unraisablehook = _report_unraisable
'''

_LOG_FILE = '''
import sys

try:
    _errors = open("shop-errors.log", "a", encoding="utf-8")
except OSError:
    _errors = sys.stderr


def _report_unraisable(unraisable):
    print(f"ignored {unraisable.exc_type.__name__} in {unraisable.object!r}", file=_errors)


sys.unraisablehook = _report_unraisable
'''

_POSTAGE = '''

def letter_postage(grams: int) -> int:
    if grams <= 20:
        return 85
    return 85 + (grams - 20) // 50 * 40
'''


@pytest.mark.parametrize("head", [_TRACKER, _LOG_FILE], ids=["tracker the checker lacks", "log file refused"])
def test_what_a_module_meets_while_it_loads_does_not_count_against_a_fresh_copys_call(head):
    # A fresh copy loads its modules inside its first call.  What the module's statements touched there (an
    # error tracker the checker does not have, initialised when the module loads) made that call "unavailable",
    # and the difference never confirmed ("unknown"); what the sandbox refused them (the module's own log file)
    # set the call aside, and the difference was reported as one after an earlier call.  The hook statement
    # put both into every slice (round 15).
    old = head + _POSTAGE
    new = old.replace("85 + (grams - 20) // 50 * 40", "85 + -(-(grams - 20) // 50) * 40")
    result = quick(old, new, "letter_postage", max_examples=30, seconds=3, call_timeout=0.5)
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == "value" and "before" not in result["counterexample"], result


def test_a_getter_cut_short_is_named_in_its_copy_and_gives_the_difference_a_caveat(monkeypatch):
    import time
    from tq.claimcheck import runtime

    class Meter:
        @property
        def unit(self):
            time.sleep(0.4)   # longer than the limit below: cut short
            return "kWh"

        @property
        def raw(self):
            return 1

    cut = []
    monkeypatch.setattr(runtime, "READ_SECONDS", [0.1])
    monkeypatch.setattr(runtime, "CUT", [cut])
    monkeypatch.setattr(runtime, "CALLS", [None])
    monkeypatch.setattr(runtime, "_SLOW_KEPT", {})
    monkeypatch.setattr(runtime, "_SLOW_GETTERS", set())
    monkeypatch.setattr(runtime, "_SLOW_MODULE_GETTERS", set())
    assert runtime.read_attribute(Meter(), "raw") == 1 and cut == []
    assert isinstance(runtime.read_attribute(Meter(), "unit"), runtime.Unreadable)
    label = f"{runtime.class_label(Meter)}.unit"
    assert cut == [label] and label.endswith("Meter.unit")
    runtime._SLOW_GETTERS.clear()
    assert isinstance(runtime.read_attribute(Meter(), "unit"), runtime.Unreadable)
    assert cut == [label]   # named once
    caveats = engine.grade({"class": "value", "difference": "strong", "cut_short": cut}, "declared")[1]
    assert any("cut short a getter" in c and "Meter.unit" in c for c in caveats), caveats
    assert engine.grade({"class": "value", "difference": "strong", "cut_short": []}, "declared")[0] == "A"


def test_a_fixed_list_goes_on_only_within_the_budget_of_its_own_running():
    # Both versions take 0.4 s on non-ASCII text.  The third swept input gives a difference fresh copies cannot
    # repeat (only the third call ever), so the boundary sweep goes on; it had no time bound, ran the rest of
    # its inputs (about 100 of them non-ASCII) and the sandbox process ran out of time, where an ordinary input
    # (a large n) differs at tier A (round 15).
    old = '''
    import time

    _seen = []


    def label(n: int, a: str, b: str, c: str) -> str:
        _seen.append(n)
        if not (a + b + c).isascii():
            time.sleep(0.4)   # the slow transliteration table
        return f"{n}:{a}|{b}|{c}"
    '''
    new = old.replace('''        return f"{n}:{a}|{b}|{c}"''', '''        if len(_seen) == 3:
            return f"{n}:{a}|{b}|{c}."
        if n.bit_length() > 10:
            return f"{n % 1000}:{a}|{b}|{c}"
        return f"{n}:{a}|{b}|{c}"''')
    assert new.count("return f") == 3
    result = quick(old, new, "label", max_examples=200, seconds=3, call_timeout=1.0)
    assert result["status"] == "counterexample" and result["tier"] == "A", result


def test_every_call_site_input_is_tried_however_long_the_earlier_ones_took():
    # The sixth of the module's own calls is the only input on which the new version differs; five before it
    # have readings whose label getter runs out of time.  A clock on the call-site list, like the one on the
    # boundary sweep, stopped it before the sixth: "no difference" (round 15's first fix).
    old = '''
    import time


    class Reading:
        _unit = "kWh"

        def __init__(self, value):
            self.value = value

        @property
        def label(self):
            if abs(self.value) >= 10_000_000:
                time.sleep(5)   # a huge reading takes long to format
            return f"{self.value} {Reading._unit}"


    LAST = Reading(0)


    def take(value: int) -> Reading:
        LAST.value = value
        return Reading(value)


    def _examples():
        take(50_000_000)
        take(60_000_000)
        take(3)
        take(70_000_000)
        take(4)
        take(4_746_764)
        take(6)
    '''
    new = old.replace('''        LAST.value = value
        return Reading(value)''', '''        LAST.value = value
        Reading._unit = "MWh" if (value ^ 5921370) == 1193046 else "kWh"
        return Reading(value)''')
    assert (4_746_764 ^ 5921370) == 1193046 and "MWh" in new
    result = quick(old, new, "take", max_examples=30, seconds=3, call_timeout=0.5)
    assert result["status"] == "counterexample" and result["counterexample"]["call"] == "take(4746764)", result


def test_a_difference_that_did_not_repeat_does_not_stop_the_search():
    # A candidate that did not repeat on fresh copies rebound the search's list of notes to a dict, and the next
    # generated-input phase crashed ("checker error: 'dict' object has no attribute 'append'").
    old = '''
    _count = [0]


    def bump(x: int) -> int:
        _count[0] += 1
        return x
    '''
    new = old.replace("return x", "return x + (1 if _count[0] >= 3 else 0)")
    result = quick(old, new, "bump", max_examples=20, seconds=2, call_timeout=0.5)
    assert "checker error" not in str(result.get("reason", "")), result
    assert result["status"] in ("counterexample", "unknown"), result


def test_an_enum_member_in_module_data_is_one_value():
    # An enum member was counted as its class's members (each counted through all the others), so a module
    # variable holding a member of a 100-member enum became the same "large" value whichever member it held.
    old = '''
    import enum

    Color = enum.Enum("Color", ["C%d" % i for i in range(100)])
    CURRENT = Color.C0


    def pick(i: int):
        global CURRENT
        CURRENT = list(Color)[i % 100]
        return i
    '''
    new = old.replace("list(Color)[i % 100]", "list(Color)[(i + 1) % 100]")
    result = quick(old, new, "pick", max_examples=20, seconds=3)
    assert result["status"] == "counterexample" and result["counterexample"]["class"] == "module state", result


# -- async functions -----------------------------------------------------------------------

def test_an_equivalent_async_rewrite_shows_no_difference():
    # A coroutine function runs to completion in an event loop of its own, awaiting asyncio.sleep(0) and gathering
    # tasks on the way, and its result is compared as any call's.
    old = """
    import asyncio


    async def double(x: int) -> int:
        await asyncio.sleep(0)
        return x * 2


    async def doubled(xs: list[int]) -> list[int]:
        out = []
        for x in xs:
            out.append(await double(x))
        return out
    """
    new = old.replace("""    out = []
        for x in xs:
            out.append(await double(x))
        return out""", """    return list(await asyncio.gather(*(double(x) for x in xs)))""")
    assert new != old
    result = check(old, new, "doubled")
    assert result["status"] == "no_difference", result
    assert result["counts"]["same"] >= 50 and result["counts"]["old_returned"] == result["counts"]["examples"], result
    assert all(not files["unreached"] for files in result["coverage"].values()), result["coverage"]


def test_an_async_counterexample_is_reported_and_its_repro_script_shows_it(tmp_path):
    old = """
    import asyncio


    async def clamp(x: int, lo: int, hi: int) -> int:
        await asyncio.sleep(0)
        return max(lo, min(x, hi))
    """
    new = old.replace("max(lo, min(x, hi))", "min(hi, max(x, lo))")
    result = check(old, new, "clamp")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["call"].startswith("await clamp("), result["counterexample"]   # as a reader calls it
    assert result["repro"]["reproduced"], result["repro"]
    script = tmp_path / "m__clamp.py"
    script.write_text(result["repro"]["script"])
    run = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 1, run.stdout + run.stderr
    assert "the versions differ" in run.stdout
    line = [l for l in run.stdout.splitlines() if l.startswith("CLAIMCHECK-RESULT ")][0]
    data = json.loads(line.split(" ", 1)[1])
    assert data["tier"] == "strong" and data["old"]["value"] != data["new"]["value"], data


def test_what_an_async_function_raises_is_its_outcome():
    old = """
    import asyncio


    async def check_age(age: int) -> int:
        await asyncio.sleep(0)
        if age < 0:
            raise ValueError("negative age")
        return age
    """
    same = old.replace('raise ValueError("negative age")', 'raise ValueError("negative " + "age")')
    assert check(old, same, "check_age")["status"] == "no_difference"
    result = check(old, old.replace("raise ValueError", "raise TypeError"), "check_age")
    assert result["status"] == "counterexample", result
    found = result["counterexample"]
    assert found["old"]["kind"] == found["new"]["kind"] == "raise", found
    assert "ValueError" in found["old"]["error"] and "TypeError" in found["new"]["error"], found


def test_async_methods_static_methods_and_class_methods_run():
    old = """
    import asyncio


    class Account:
        rate = 2

        def __init__(self, balance: int):
            self.balance = balance

        async def deposit(self, amount: int) -> int:
            await asyncio.sleep(0)
            self.balance += amount
            return self.balance

        @staticmethod
        async def fee(amount: int) -> int:
            await asyncio.sleep(0)
            return amount // 100

        @classmethod
        async def scaled(cls, amount: int) -> int:
            await asyncio.sleep(0)
            return amount * cls.rate
    """
    new = (old.replace("self.balance += amount", "self.balance = self.balance + max(amount, 0)")
              .replace("return amount // 100", "return (amount - amount % 100) // 100")
              .replace("return amount * cls.rate", "return cls.rate * amount"))
    deposit = check(old, new, "Account.deposit")
    assert deposit["status"] == "counterexample", deposit
    assert "mutation" in deposit["counterexample"]["class"] or "value" in deposit["counterexample"]["class"], deposit
    for name in ("Account.fee", "Account.scaled"):
        result = check(old, new, name)
        assert result["status"] == "no_difference", (name, result)
        assert result["counts"]["same"] >= 50, (name, result)


def test_async_generators_and_other_async_kinds_are_refused_with_a_reason():
    def reason(old, new, name):
        result = check(old, new, name)
        assert result["status"] == "unknown", result
        return result["reason"]

    generator = """
    async def items(n: int):
        for i in range(n):
            yield i
    """
    assert "async generator" in reason(generator, generator.replace("range(n)", "range(n + 1)"), "items")
    manager = """
    import contextlib


    @contextlib.asynccontextmanager
    async def opened(name: str):
        yield name
    """
    assert "async generator" in reason(manager, manager.replace("yield name", "yield name.strip()"), "opened")
    kinds = """
    class Box:
        def __init__(self, value: int):
            self.value = value

        @property
        async def doubled(self):
            return self.value * 2


    class Late:
        async def __init__(self, value: int):
            self.value = value
    """
    changed = kinds.replace("self.value * 2", "self.value + self.value").replace("self.value = value", "self.value = value + 0")
    assert "async property" in reason(kinds, changed, "Box.doubled")
    assert "async constructor" in reason(kinds, changed, "Late.__init__")


def test_a_change_between_a_plain_and_an_async_function_is_refused():
    plain = "def bump(x: int) -> int:\n    return x + 1\n"
    coroutine = "async def bump(x: int) -> int:\n    return x + 1\n"
    for old, new in ((plain, coroutine), (coroutine, plain)):
        result = check(old, new, "bump")
        assert result["status"] == "unknown", result
        assert result["reason"] == "changed between a plain function and an async function (not run)", result


def test_an_event_loop_s_own_sockets_are_allowed_and_internet_sockets_refused():
    # asyncio's event loop wakes itself through a pair of AF_UNIX sockets: making one is allowed.  Every other
    # family, and every way to reach anything through a socket, stays refused (the audit events as Python 3.12 and
    # 3.13 raise them: socket.__new__ with the family as a plain int).
    import socket
    from tq.claimcheck import child, runtime

    def refused(event, args):
        del runtime.SANDBOX_BLOCKS[:]
        try:
            child.audit(event, args)
        except PermissionError:
            return runtime.SANDBOX_BLOCKS == [event]
        return False

    unix, stream = int(socket.AF_UNIX), int(socket.SOCK_STREAM)
    assert not refused("socket.__new__", (None, unix, stream, 0))
    assert refused("socket.__new__", (None, int(socket.AF_INET), stream, 0))
    assert refused("socket.__new__", (None, int(socket.AF_INET6), stream, 0))
    assert refused("socket.__new__", (None, -1, stream, 0))   # a socket made from a file descriptor, family unknown
    assert refused("socket.connect", (None, "/run/some.sock"))
    assert refused("socket.bind", (None, "/run/some.sock"))
    assert refused("socket.sendto", (None, ("10.0.0.1", 53)))
    assert refused("socket.getaddrinfo", ("example.com", 80, 0, 0, 0))
    del runtime.SANDBOX_BLOCKS[:]


def test_an_internet_socket_in_an_async_function_is_refused_not_a_crash():
    old = """
    import asyncio
    import socket


    async def reach(x: int) -> int:
        await asyncio.sleep(0)
        family = socket.AF_INET if x % 2 else socket.AF_INET6
        socket.socket(family, socket.SOCK_STREAM)
        return x
    """
    result = check(old, old.replace("return x", "return x + 0"), "reach")
    assert result["status"] == "unknown" and "checker error" not in result.get("reason", ""), result
    assert result["excluded"].get("sandbox", 0) >= 2, result
    assert "socket.__new__" in result["reason"], result


def test_sync_code_that_runs_its_own_event_loop_now_runs():
    # Making an event loop was refused with the sockets it makes, so a plain function calling asyncio.run was
    # set aside on every input; it now runs, and a difference in it is found.
    old = """
    import asyncio


    def total(xs: list[int]) -> int:
        async def main():
            await asyncio.sleep(0)
            return sum(xs)
        return asyncio.run(main())
    """
    result = check(old, old.replace("return sum(xs)", "return sum(xs[1:])"), "total")
    assert result["status"] == "counterexample", result


def test_timing_in_an_async_function_is_not_a_counterexample():
    # The loop's clock and real waits differ from run to run; the control (the old version run again) shows it.
    old = """
    import asyncio


    async def waited(n: int) -> float:
        loop = asyncio.get_running_loop()
        start = loop.time()
        await asyncio.sleep(0.001)
        return loop.time() - start + n
    """
    result = check(old, old.replace("+ n", "+ n * 1"), "waited")
    assert result["status"] != "counterexample", result
    assert result["excluded"].get("nondeterministic", 0) >= 1, result


def test_calls_one_after_the_other_share_an_event_loop():
    # The new version waits on an event kept on the instance or in the module, where the old one made a new event
    # each time: the first call binds the kept event to the loop it ran in.  A second call in a loop of its own
    # would fail ("bound to a different event loop"), where a program, with one loop, would not: calls the checker
    # makes one after the other in one copy, and the calls of a long-lived copy, share that copy's loop, so the
    # rewrite is no counterexample.
    method = """
    import asyncio


    class Pump:
        def __init__(self):
            self.done = asyncio.Event()
            self.total = 0

        async def push(self, n: int) -> int:
            async def finish():
                await asyncio.sleep(0)
                self.done.set()
            task = asyncio.create_task(finish())
            await self.done.wait()
            self.done.clear()
            await task
            self.total += n
            return self.total
    """
    local = method.replace("""        async def finish():
                await asyncio.sleep(0)
                self.done.set()
            task = asyncio.create_task(finish())
            await self.done.wait()
            self.done.clear()""", """        done = asyncio.Event()

            async def finish():
                await asyncio.sleep(0)
                done.set()
            task = asyncio.create_task(finish())
            await done.wait()""")
    assert local != method
    result = check(local, method, "Pump.push")
    assert result["status"] == "no_difference" and result["counts"]["repeat_examples"] > 0, result
    module = """
    import asyncio

    READY = asyncio.Event()


    async def pulse(n: int) -> int:
        async def opener():
            await asyncio.sleep(0)
            READY.set()
        task = asyncio.create_task(opener())
        await READY.wait()
        READY.clear()
        await task
        return n * 2
    """
    fresh = module.replace("""    async def opener():
            await asyncio.sleep(0)
            READY.set()
        task = asyncio.create_task(opener())
        await READY.wait()
        READY.clear()""", """    ready = asyncio.Event()

        async def opener():
            await asyncio.sleep(0)
            ready.set()
        task = asyncio.create_task(opener())
        await ready.wait()""")
    assert fresh != module
    result = check(fresh, module, "pulse")
    assert result["status"] == "no_difference", result
    assert result["counts"]["same"] == result["counts"]["examples"], result   # no input set aside after the first


def test_an_async_call_cut_short_is_a_hang_and_leaves_no_loop_behind():
    # The new version waits forever on negative input: its coroutine is interrupted at the time limit, its loop put
    # away after the call, and the search goes on to report the hang.
    old = """
    import asyncio


    async def wait(x: int) -> int:
        await asyncio.sleep(0)
        return x
    """
    new = old.replace("await asyncio.sleep(0)", "await (asyncio.Event().wait() if x < 0 else asyncio.sleep(0))")
    result = check_quick(old, new, "wait", call_timeout=0.2)
    assert result["status"] == "counterexample" and result["counterexample"]["hang"], result
    assert result["counterexample"]["new"]["kind"] == "timeout", result


def test_the_collection_that_ends_an_async_run_is_not_counted_in_the_call_s_time(monkeypatch):
    # An async run ends with a full collection, inside the last call's time limit.  It goes through every object the
    # checker holds, and its time was counted as the call's: with a short limit the old version seemed to take more
    # than a tenth of it, and a hang of the new version went unreported ("the old version also took 0.04s").
    import time
    from tq.claimcheck import child, functions, runtime
    from tq.claimcheck.slicer import DictTree
    runtime.guard_signals()
    collect = runtime._Garbage.collect

    def slow(garbage):
        time.sleep(0.3)
        return collect(garbage)

    monkeypatch.setattr(runtime._Garbage, "collect", slow)
    old = "import asyncio\n\nasync def f(x: int) -> int:\n    await asyncio.sleep(0)\n    return x\n"
    new = old.replace("    return x\n", "    return x + 0\n")
    change = next(c for c in functions.changes(old, new) if c.get("qualname") == "f")
    job, reason = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change,
                                   engine.DEFAULT_BUDGET, (), engine.REAL_PACKAGES, ())
    assert job is not None, reason
    real = job.get("real_packages", [])
    o, n, tier, kind = child.judge(runtime.World(job["old"], "o", real), runtime.World(job["new"], "n", real),
                                   runtime.World(job["old"], "c", real), {"old": job["target_old"], "new": job["target_new"]},
                                   {"args": [1], "kwargs": {}, "self": None}, 1.0)
    assert (o.kind, n.kind, tier) == ("return", "return", "same"), (o.kind, n.kind, tier, kind)
    assert o.elapsed < 0.2 and n.elapsed < 0.2, (o.elapsed, n.elapsed)


def test_a_coroutine_cut_short_is_put_away_with_its_loop():
    import asyncio
    from tq.claimcheck import runtime

    async def stuck(log):
        try:
            await asyncio.Event().wait()
        finally:
            log.append("closed")
            print("cleanup")   # put away outside any call: printed nowhere

    files = (lambda: len(os.listdir("/proc/self/fd"))) if os.path.isdir("/proc/self/fd") else (lambda: 0)
    before, log = files(), []
    for _ in range(20):
        with pytest.raises(runtime.CallTimeout):
            with runtime.timeout(0.02):
                runtime.run_coroutine(None, stuck(log))
        assert len(runtime._RUNS) == 1 and not runtime._RUNS[0].loop.is_closed()
        runtime.put_away_runs()
        assert not runtime._RUNS and not runtime.loop_state_changed()
    assert log == ["closed"] * 20
    assert files() == before


def test_a_loop_cut_short_leaves_the_thread_as_it_found_it():
    import asyncio
    from tq.claimcheck import runtime
    loop = asyncio.new_event_loop()
    hooks = tuple(sys.get_asyncgen_hooks())
    try:
        # What run_forever sets for the thread, and leaves behind if a time limit interrupts its last lines.
        asyncio.events._set_running_loop(loop)
        loop._thread_id = 1
        sys.set_asyncgen_hooks(firstiter=loop._asyncgen_firstiter_hook, finalizer=loop._asyncgen_finalizer_hook)
        assert runtime.loop_state_changed()
        runtime.put_away_runs()
        assert not runtime.loop_state_changed()
        assert asyncio.events._get_running_loop() is None and not loop.is_running()
        assert tuple(sys.get_asyncgen_hooks()) == runtime._ASYNCGEN_HOOKS
    finally:
        asyncio.events._set_running_loop(None)
        sys.set_asyncgen_hooks(*hooks)
        loop.close()



def test_a_task_an_async_method_keeps_is_compared_by_its_outcome():
    # A task the code keeps (on its object, here) is compared by its state and its result or exception, not by its
    # repr, which holds the number asyncio gives each new task ("Task-12"; no two runs agree on it, so every input
    # was set aside), nor by the name of the function its coroutine runs.
    old = """
    import asyncio


    class Job:
        def __init__(self):
            self.task = None
            self.log = []

        async def start(self, n: int) -> int:
            async def work():
                await asyncio.sleep(0)
                self.log.append(n)
                return n * 2
            self.task = asyncio.create_task(work())
            await asyncio.sleep(0)
            return n
    """
    same = old.replace("work", "_work").replace("            return n\n", "            result = n\n            return result\n")
    assert same.count("result = n") == 1
    result = check(old, same, "Job.start")
    assert result["status"] == "no_difference", result
    assert result["counts"]["same"] >= 50 and not result["counts"]["excluded"], result
    differs = old.replace("return n * 2", "return n * 2 if n < 5 else n")
    result = check(old, differs, "Job.start")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "self.task.result" in result["counterexample"]["old"]["state"], result["counterexample"]


def test_the_message_of_a_task_whose_error_no_one_retrieved_is_compared_without_its_number():
    # asyncio logs a task's exception that no one retrieved, with the task's repr: <Task finished name='Task-12'
    # ...>.  The number counts the tasks the process made, so it is left out of printed text, like a line number
    # in a traceback; what the message says otherwise is compared (tier B, as other text on standard error).
    from tq.claimcheck import runtime
    assert runtime.clean("<Task finished name='Task-12' coro=<f() done>>") == "<Task finished name='Task-?' coro=<f() done>>"
    assert runtime.clean("Task-12") == "Task-12"
    old = """
    import asyncio


    async def fire(x: int) -> int:
        async def boom():
            raise ValueError(x)
        asyncio.create_task(boom())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return x
    """
    result = check(old, old.replace("return x", "y = x\n        return y"), "fire")
    assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    result = check(old, old.replace("raise ValueError(x)", "raise ValueError(x + 1)"), "fire")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert "never retrieved" in result["counterexample"]["old"]["stderr"], result["counterexample"]

def test_an_async_call_leaves_its_context_variables_set_as_a_plain_call_does():
    # A task runs in a copy of the caller's context; the variables the call set are set in the copy's context
    # afterwards, so calls one after the other see them, as they would see a plain function's, or an awaited
    # coroutine's in one task.  (A version that counts calls in a context variable is not taken for one whose
    # count restarts at every call.)
    import asyncio
    import contextvars
    from tq.claimcheck import runtime
    calls = contextvars.ContextVar("calls", default=0)

    async def tick():
        await asyncio.sleep(0)
        calls.set(calls.get() + 1)
        return calls.get()

    async def fail():
        calls.set(100)
        raise ValueError("after setting")

    def run_all():
        first, second = runtime.run_coroutine(None, tick()), runtime.run_coroutine(None, tick())
        with pytest.raises(ValueError):
            runtime.run_coroutine(None, fail())
        return first, second, calls.get()

    assert contextvars.copy_context().run(run_all) == (1, 2, 100)
    assert calls.get() == 0


def test_what_async_code_prints_while_garbage_is_collected_is_compared_for_the_whole_run():
    # A failing task held in a reference cycle (the closure's dict holds the task, whose exception's traceback holds
    # the frame that holds the dict) is freed by the cyclic garbage collector, and asyncio prints "Task exception was
    # never retrieved" then.  The new version allocates more (an equivalent computation), so the collection that
    # frees the cycle comes at another allocation, in another call of the copy, or at the end of the run.  What is
    # written while a collection runs is set apart from the calls' own output and compared once for the whole run,
    # as lines in any order, the run's last collection included: both versions print the message once a run.
    from tq.claimcheck import child
    old = """
    import asyncio


    async def fire(n: int) -> int:
        state = {"task": None}

        async def boom():
            state["started"] = True
            raise ValueError(n)
        state["task"] = asyncio.create_task(boom())
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        return n % 7
    """
    new = old.replace("    return n % 7\n", "    return sorted([(n % 7, i) for i in range(20000)])[0][0]\n")
    assert new != old
    result = check(old, new, "fire")
    assert result["status"] == "no_difference", result
    assert not result["counts"]["excluded"], result
    # What the message says is still compared: a task that fails with another error differs, as text written while
    # garbage was collected, at most tier B (when a collection runs depends on what each version allocates).  The
    # repro script, in a fresh process, applies the same rule.
    result = check(old, old.replace("raise ValueError(n)", "raise TypeError(n)"), "fire")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    found = result["counterexample"]
    assert found["class"] == child.GARBAGE_STDERR, found
    assert "stderr" not in found["old"] and "stderr" not in found["new"], found
    assert "never retrieved" in found["old"]["stderr_while_collecting"], found
    assert "ValueError" in found["old"]["stderr_while_collecting"] and "TypeError" in found["new"]["stderr_while_collecting"], found
    assert len(result["caveats"]) == 1 and "while the garbage collector ran" in result["caveats"][0], result["caveats"]
    assert result["repro"]["reproduced"], result["repro"]


def test_async_calls_run_with_the_garbage_collector_as_a_program_has_it():
    # Automatic collection is on in an async call, as in a plain one and in a program: gc.isenabled() is True, the
    # objects made before the call (at import, say) are not frozen, and a reference cycle the call drops is freed
    # while it goes on (a version that relies on that is not taken to run out of memory).
    plain = """
    import gc


    def collecting(x: int) -> bool:
        return gc.isenabled()
    """
    result = check(plain, plain.replace("return gc.isenabled()", "return x == x"), "collecting")
    assert result["status"] == "no_difference", result
    coroutine = plain.replace("def collecting", "async def collecting")
    result = check(coroutine, coroutine.replace("return gc.isenabled()", "return x == x"), "collecting")
    assert result["status"] == "no_difference", result
    result = check(coroutine, coroutine.replace("return gc.isenabled()", "return x != x"), "collecting")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert (result["counterexample"]["old"]["value"], result["counterexample"]["new"]["value"]) == ("True", "False")
    # Code that turns the collector off for a while and puts it back as it found it.
    saved = """
    import gc


    async def quiet(x: int) -> bool:
        was = gc.isenabled()
        gc.disable()
        try:
            total = sum(range(x % 50))
        finally:
            if was:
                gc.enable()
        return was and total >= 0
    """
    result = check(saved, saved.replace("        return was and total >= 0", "        return total >= 0"), "quiet")
    assert result["status"] == "no_difference", result
    # None of the code's objects is frozen, and nothing is frozen during the run: the count is what it was when the
    # module loaded (the checker's own objects, frozen before it loaded).
    frozen = """
    import gc

    START = gc.get_freeze_count()


    async def frozen(x: int) -> int:
        return gc.get_freeze_count() - START
    """
    result = check(frozen, frozen.replace("return gc.get_freeze_count() - START", "return 0"), "frozen")
    assert result["status"] == "no_difference", result
    # A cycle dropped in the call is freed while the call goes on.
    cycles = """
    import weakref


    class Node:
        pass


    async def churn(x: int) -> bool:
        first = Node()
        first.me = first
        ref = weakref.ref(first)
        del first
        for _ in range(20000):
            node = Node()
            node.me = node
        return ref() is None or x < -10**9
    """
    result = check(cycles, cycles.replace("        return ref() is None or x < -10**9", "        return True"), "churn")
    assert result["status"] == "no_difference", result


def test_every_check_freezes_the_checker_s_own_objects():
    # The search process freezes the objects it holds before any module of the code under test loads, and so does the
    # repro script (runtime.freeze_checker): the two full collections each run takes (an async run, or a plain call)
    # go through what was made since.  The code sees a frozen count that is not 0 in both; its own objects are not
    # frozen (see the next test).
    frozen = """
    import gc


    async def frozen(x: int) -> bool:
        return gc.get_freeze_count() > 1000 and x >= 0
    """
    result = check(frozen, frozen.replace("x >= 0", "x > 0"), "frozen")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    assert (result["counterexample"]["old"]["value"], result["counterexample"]["new"]["value"]) == ("True", "False"), result
    plain = frozen.replace("async def", "def")
    result = check(plain, plain.replace("x >= 0", "x > 0"), "frozen")
    assert result["status"] == "counterexample" and result["repro"]["reproduced"], result
    assert (result["counterexample"]["old"]["value"], result["counterexample"]["new"]["value"]) == ("True", "False"), result


def test_what_a_plain_call_prints_while_garbage_is_collected_is_set_apart():
    # An object in a reference cycle whose __del__ prints is freed only by a collection, and a collection starts when
    # allocations pass a threshold: in a version that only allocates more (an equivalent computation), inside its
    # call, where it also freed what the other copies (the old version, the control) had left.  Their finalizers
    # printed inside the new version's call, and a plain function got a tier-A difference in printed output.  As in an
    # async run, the garbage there is before a call is now collected first, printing nothing; what is written while a
    # collection runs is set apart from the call's output; and the call ends with one more collection: each version's
    # call prints the line once, as its collector output.
    from tq.claimcheck import child
    ring = """
    class Ring:
        def __init__(self, label):
            self.label = label
            self.loop = self

        def __del__(self):
            print("ring freed", self.label)


    def size(label: str) -> int:
        Ring(label)
        return len(label)
    """
    more = ring.replace("        return len(label)\n", "        spare = [[k] for k in range(6000)]\n"
                                                         "        return len(label) + 0 * len(spare)\n")
    assert more != ring
    result = check(ring, more, "size")
    assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    # The garbage another function of the module leaves (an unchanged helper), with tuples built in the new version.
    helper = """
    class Leftover:
        def __init__(self):
            self.again = self

        def __del__(self):
            print("leftover freed")


    def leave() -> None:
        Leftover()


    def total(values: list[int]) -> int:
        leave()
        return sum(values)
    """
    tuples = helper.replace("        return sum(values)\n",
                            "        rows = [(v, [v]) for v in values] + [((), [()]) for _ in range(4000)]\n"
                            "        return sum(v for v, _ in rows[:len(values)])\n")
    assert tuples != helper
    result = check(helper, tuples, "total")
    assert result["status"] == "no_difference", result
    # A finalizer that logs a warning (stderr), and code that runs a collection itself (gc.collect() in the call).
    logged = """
    import gc
    import logging

    log = logging.getLogger("pool")


    class Session:
        def __init__(self, name):
            self.name = name
            self.me = self

        def __del__(self):
            log.warning("session %s was not closed", self.name)


    def open_session(name: str) -> int:
        Session(name)
        return len(name)
    """
    buffers = logged.replace("        return len(name)\n", "        chunks = [[k] for k in range(4000)]\n"
                                                          "        return len(name) + 0 * len(chunks)\n")
    collected = logged.replace("        return len(name)\n", "        gc.collect()\n        return len(name)\n")
    assert buffers != logged and collected != logged
    for new in (buffers, collected):
        result = check(logged, new, "open_session")
        assert result["status"] == "no_difference", result
    # What the finalizer says is still compared: other text is a difference, at tier B with the caveat.
    result = check(ring, more.replace('print("ring freed", self.label)', 'print("ring dropped", self.label)'), "size")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    found = result["counterexample"]
    assert found["class"] == child.GARBAGE_PRINTED, found
    assert "printed" not in found["old"] and "printed" not in found["new"], found
    assert "ring freed" in found["old"]["printed_while_collecting"], found
    assert "ring dropped" in found["new"]["printed_while_collecting"], found
    assert any("garbage collector" in caveat for caveat in result["caveats"]), result["caveats"]
    assert result["repro"]["reproduced"], result["repro"]


def test_a_plain_call_s_last_collection_takes_only_the_young_generations_when_that_is_enough():
    # A plain call's last collection goes through the young generations alone when no collection of an older one ran
    # during the call: nothing the call made can have reached the oldest generation.  When one ran (the call allocated
    # enough, or ran gc.collect() itself), what it made may be there, and the collection is a full one.
    import gc
    from tq.claimcheck import runtime
    freed = []

    class Cycle:
        def __init__(self):
            self.me = self

        def __del__(self):
            freed.append(1)

    gc.collect()
    with runtime._Garbage() as garbage:
        Cycle()
        garbage.collect(young=True)
    assert freed == [1] and not garbage.froze
    with runtime._Garbage() as garbage:
        kept = Cycle()
        gc.collect(1)   # a collection of the middle generation: `kept` survives it, into the oldest one
        del kept
        garbage.collect(young=True)
    assert freed == [1, 1] and not garbage.froze


def test_a_finalizer_that_runs_at_once_still_prints_in_the_call():
    # An object freed by reference counting (no cycle) runs its __del__ inside the call, at the same point in any
    # program: what it prints is the call's own output, compared as before, at tier A.
    old = """
    class Note:
        def __init__(self, text):
            self.text = text

        def __del__(self):
            print("note", self.text)


    def jot(text: str) -> int:
        Note(text)
        return len(text)
    """
    new = old.replace("        Note(text)\n", "        Note(text + \"!\")\n")
    assert new != old
    result = check(old, new, "jot")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert result["counterexample"]["class"] == "printed output differs", result["counterexample"]
    assert "printed_while_collecting" not in result["counterexample"]["old"], result["counterexample"]
    assert result["repro"]["reproduced"], result["repro"]


def test_an_object_made_at_import_is_collected_as_one_made_in_the_call():
    # A handle in a reference cycle whose finalizer prints, made on first use (old) or when the module loads (new),
    # then replaced by the call: real Python frees the replaced handle at a collection in both versions and prints
    # the same line (it was frozen in one of them, and the versions seemed to differ).  What a finalizer prints is
    # compared as the run's collector output: a version whose garbage prints other text differs, tier B.
    from tq.claimcheck import child
    old = """
    import asyncio


    class Handle:
        def __init__(self, name):
            self.name = name
            self.me = self

        def __del__(self):
            print("closed", self.name)


    class Pool:
        _conn = None

        @classmethod
        def conn(cls):
            if cls._conn is None:
                cls._conn = Handle("first")
            return cls._conn


    async def rotate(x: int) -> int:
        Pool.conn()
        Pool._conn = Handle("next")
        await asyncio.sleep(0)
        return x
    """
    lazy = ("        _conn = None\n\n        @classmethod\n        def conn(cls):\n            if cls._conn is None:\n"
            "                cls._conn = Handle(\"first\")\n            return cls._conn\n")
    eager = old.replace(lazy, "        _conn = Handle(\"first\")\n\n        @classmethod\n        def conn(cls):\n"
                              "            return cls._conn\n")
    assert eager != old
    result = check(old, eager, "rotate")
    assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    note = """
    import asyncio


    class Note:
        def __init__(self, text):
            self.text = text
            self.me = self

        def __del__(self):
            print(self.text)


    async def jot(x: int) -> int:
        Note(f"note {x % 3}")
        await asyncio.sleep(0)
        return x
    """
    result = check(note, note.replace('Note(f"note {x % 3}")', 'Note(f"note {x % 3 + 1}")'), "jot")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["class"] == child.GARBAGE_PRINTED, result["counterexample"]
    assert "printed" not in result["counterexample"]["old"], result["counterexample"]
    assert result["counterexample"]["old"]["printed_while_collecting"].startswith("note "), result["counterexample"]
    assert any("garbage collector" in caveat for caveat in result["caveats"]), result["caveats"]


def test_event_loops_are_one_mark_and_asyncio_primitives_are_compared_by_what_they_show():
    # A lock, a queue or an event that a call used is bound to the loop it ran in, and a timer handle holds that
    # loop too.  Each copy's loop holds file descriptors of its own (its selector's sockets), so a lock or a handle
    # read attribute by attribute differed between any two copies, and every input was set aside as nondeterministic.
    # A loop (or a selector) is now one mark, the same in every copy, and a primitive is compared by what a caller
    # sees of it.
    import asyncio
    from tq.claimcheck import runtime
    lock = """
    import asyncio


    class Counter:
        def __init__(self):
            self._lock = asyncio.Lock()
            self.n = 0

        async def add(self, k: int) -> int:
            async def one():
                async with self._lock:
                    await asyncio.sleep(0)
                    self.n += 1
            await asyncio.gather(one(), one())
            return self.n + k
    """
    result = check(lock, lock.replace("self.n += 1", "self.n = self.n + 1"), "Counter.add")
    assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    timer = """
    import asyncio


    class Cache:
        def __init__(self):
            self.data = {}
            self._timer = None

        def _expire(self):
            self.data.clear()

        async def put(self, key: str, value: int) -> int:
            await asyncio.sleep(0)
            self.data[key] = value
            if self._timer is not None:
                self._timer.cancel()
            self._timer = asyncio.get_running_loop().call_later(30, self._expire)
            return len(self.data)
    """
    result = check(timer, timer.replace("        self.data[key] = value\n", "        self.data.update({key: value})\n"),
                   "Cache.put")
    assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    event = """
    import asyncio


    async def ready(x: int):
        event = asyncio.Event()

        async def opener():
            await asyncio.sleep(0)
            event.set()
        task = asyncio.create_task(opener())
        await event.wait()
        await task
        return event, x
    """
    result = check(event, event.replace("return event, x", "result = (event, x)\n        return result"), "ready")
    assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    # What a primitive shows is compared: a queue left holding another item differs.
    queue = """
    import asyncio


    class Mailbox:
        def __init__(self):
            self.inbox = asyncio.Queue()

        async def post(self, item: int) -> int:
            await asyncio.sleep(0)
            await self.inbox.put(item)
            return self.inbox.qsize()
    """
    result = check(queue, queue.replace("put(item)", "put(item if item < 5 else -item)"), "Mailbox.post")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    assert "inbox" in result["counterexample"]["old"]["state"], result["counterexample"]

    async def forms():
        loop = asyncio.get_running_loop()
        held, waiting = asyncio.Lock(), asyncio.Queue()
        await held.acquire()
        for item in (3, 1):
            await waiting.put(item)
        ranked = asyncio.PriorityQueue()
        for item in (5, 1, 3):
            await ranked.put(item)
        handle = loop.call_later(30, print, "late")
        try:
            return [runtime.canon(value) for value in (loop, loop._selector, held, waiting, ranked, handle)]
        finally:
            handle.cancel()

    loop_form, selector_form, held, waiting, ranked, handle = asyncio.run(forms())
    assert loop_form == selector_form == runtime.LOOP_FORM == ("value", "<event loop>", "")
    assert held == ("object", "asyncio.locks.Lock", (("locked()", ("bool", True)),))
    assert dict(waiting[2])["<items>"] == ("list", (("int", 3), ("int", 1)))   # in the order get() hands them out
    assert dict(ranked[2])["<items>"] == ("list", (("int", 1), ("int", 3), ("int", 5)))
    assert dict(handle[2]) == {"<args>": ("tuple", (("str", "late"),)), "cancelled()": ("bool", False),
                               "<callback>": ("callable", "builtins.print", "builtin", ())}   # not when it is due


def test_calls_one_after_the_other_run_as_one_program_awaits_them():
    # The changed line of a task the function leaves running comes after the task's first await.  A program that
    # awaits the function twice, `await handle(0); await handle(0)`, gives that task no turn of the loop between
    # the two awaits, and asyncio.run cancels it at its first await: the line never runs.  The checker ran each
    # call in a turn of the loop of its own, which let the first call's task run on, and reported a difference no
    # such program shows.  The calls of a copy now run in one coroutine that awaits them in turn.
    old = """
    import asyncio

    LOG = []


    async def handle(x: int) -> int:
        async def record():
            await asyncio.sleep(0)
            LOG.append(x)
        asyncio.create_task(record())
        return x
    """
    new = old.replace("        LOG.append(x)\n", "        LOG.append(x + 1)\n")
    result = check(old, new, "handle")
    assert result["status"] == "unknown" and "not exercised" in result["reason"], result
    assert result["counts"]["repeat_examples"] > 0, result
    # A task that runs before the loop stops (it has no await before the line) does run the line: a difference.
    runs = old.replace("            await asyncio.sleep(0)\n", "")
    result = check(runs, runs.replace("LOG.append(x)", "LOG.append(x + 1)"), "handle")
    assert result["status"] == "counterexample" and result["tier"] == "A" and not result["caveats"], result


def test_a_coroutine_never_awaited_is_reported_alike_in_every_copy():
    # Python prints "coroutine ... was never awaited" once per place it is attributed to, and remembers that in the
    # module of the frame that freed the coroutine.  Where the old version drops the coroutine at once, its own line
    # is blamed; the new version keeps it in a variable, and asyncio's frame freed it, a module every copy shares:
    # only the first copy to run printed it.  Every run now starts with no warning remembered, and the warning is
    # attributed to one place whichever frame freed the coroutine.
    old = """
    import asyncio


    async def notify(x):
        await asyncio.sleep(0)


    async def handle(x: int) -> int:
        notify(x)
        return x * 2
    """
    new = old.replace("    notify(x)\n", "    pending = notify(x)\n")
    assert new != old
    for a, b in ((old, new), (new, old)):
        result = check(a, b, "handle")
        assert result["status"] == "no_difference" and not result["counts"]["excluded"], result
    result = check(new, new.replace("return x * 2", "return 2 * x + (x == 7)"), "handle")
    assert result["status"] == "counterexample" and result["tier"] == "A", result
    found = result["counterexample"]
    assert found["call"] == "await handle(7)", found
    for side in ("old", "new"):
        assert "sys:1: RuntimeWarning: coroutine 'notify' was never awaited" in found[side]["stderr"], found


def test_a_difference_that_rests_on_tasks_cancelled_at_the_end_carries_a_caveat():
    # The old version leaves a task that would append to LOG after one more turn of the loop; asyncio.run cancels it
    # first.  The new version awaits once more before it returns, and the task runs to its end.  The difference is
    # real for a program that ends there, but a longer-lived one (a server) would let the task finish in both:
    # the checker runs the input again, letting the pending tasks finish first, and as the difference then goes
    # away it carries a caveat (tier B).
    old = """
    import asyncio

    LOG = []


    async def record(x):
        await asyncio.sleep(0)
        LOG.append(x)


    async def handle(x: int) -> int:
        asyncio.create_task(record(x))
        return x + 1
    """
    new = old.replace("        return x + 1\n", "        await asyncio.sleep(0)\n        return x + 1\n")
    assert new != old
    result = check(old, new, "handle")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["class"] == "module state", result["counterexample"]
    assert any("still pending when the call ended" in caveat for caveat in result["caveats"]), result["caveats"]
    # A task kept in module data whose error differs, and a callback the loop runs before it stops: no task is
    # left to cancel, so no caveat.
    kept = """
    import asyncio

    TASKS = []


    async def start(x: int) -> int:
        async def job():
            raise ValueError("bad input")
        TASKS.append(asyncio.create_task(job()))
        await asyncio.sleep(0)
        return x
    """
    result = check(kept, kept.replace('"bad input"', '"wrong input"'), "start")
    assert result["status"] == "counterexample" and result["tier"] == "A" and not result["caveats"], result
    soon = """
    import asyncio

    SEEN = []


    async def later(x: int) -> int:
        asyncio.get_running_loop().call_soon(SEEN.append, x)
        return x
    """
    result = check(soon, soon.replace("call_soon(SEEN.append, x)", "call_soon(SEEN.append, -x)"), "later")
    assert result["status"] == "counterexample" and result["tier"] == "A" and not result["caveats"], result


def test_a_difference_whose_run_with_time_to_finish_varies_says_it_could_not_be_checked():
    # A heartbeat task that the call starts is still pending when the call ends.  Given time to finish (the check
    # for a difference that rests on cancelled tasks), it beats for as long as the time lasts, and the run varies
    # from copy to copy: that says nothing about the difference, which is in the value whatever the task does.  The
    # counterexample says the check could not be made, tier B, and never that the difference changed or went away.
    from tq.claimcheck import child
    old = """
    import asyncio
    import time

    BEATS = []


    async def _beat():
        BEATS.append(1)
        while True:
            await asyncio.sleep(0.005)
            BEATS.append(time.monotonic())


    async def compute(x: int) -> int:
        asyncio.create_task(_beat())
        await asyncio.sleep(0)
        return x * 2
    """
    new = old.replace("    return x * 2\n", "    return x * 2 + (x == 3)\n")
    assert new != old
    result = check(old, new, "compute")
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["counterexample"]["class"] == "value", result["counterexample"]
    assert result["caveats"] == ["whether the difference depends on tasks still pending at the end could not be "
                                 "checked: letting them finish made the run vary"], result["caveats"]
    assert not result["counterexample"]["cancel_dependent"], result["counterexample"]
    # Only a definite outcome of that run counts: the same difference, another one, or none.
    assert child.drained_effect("excluded", "nondeterministic", "strong", "value") == (False, "made the run vary")
    assert child.drained_effect("excluded", "timeout/return", "strong", "value") == (False, "made a call run past the time limit")
    assert child.drained_effect("strong", "value", "strong", "value") == (False, None)
    assert child.drained_effect("same", None, "strong", "value") == ("went away", None)
    assert child.drained_effect("strong", "module state", "strong", "value") == ("changed", None)
    for dependent, text in (("went away", "made the difference go away"), ("changed", "changed the difference")):
        tier, caveats, _ = engine.grade({"class": "value", "difference": "strong", "cancel_dependent": dependent}, "declared")
        assert tier == "B" and len(caveats) == 1 and caveats[0].endswith(text), caveats
    tier, caveats, _ = engine.grade({"class": "value", "difference": "strong", "cancel_dependent": False,
                                     "cancel_unchecked": "made the run vary"}, "declared")
    assert tier == "B" and caveats == ["whether the difference depends on tasks still pending at the end could not be "
                                       "checked: letting them finish made the run vary"], caveats


def test_a_function_of_the_code_s_own_named_wait_does_not_count_as_asyncio_s():
    # asyncio.wait and asyncio.all_tasks return sets, so a function that calls them gets the caveat about the order
    # of a set; a function of the code's own that happens to be named wait does not (a plain function's verdict
    # stays as it was).  A name imported from asyncio (or concurrent.futures, for wait) counts, under any alias.
    import ast
    own = """
    import time


    def wait(seconds):
        time.sleep(0)
        return seconds


    def pair(a: int, b: int) -> list:
        wait(0)
        return [a, b]
    """
    result = check(own, own.replace("    return [a, b]\n", "    return [b, a]\n"), "pair")
    assert result["status"] == "counterexample" and result["tier"] == "A" and not result["caveats"], result

    def counts(source, name="f"):
        tree = ast.parse(textwrap.dedent(source))
        node = next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
        return engine.iterates_set(node, engine.set_names(tree))

    assert not counts("def wait(s):\n    return s\ndef f(a):\n    wait(0)\n    return [a]\n")
    assert counts("from asyncio import wait\nasync def f(a):\n    done, _ = await wait([a])\n    return list(done)\n")
    assert counts("from asyncio import wait as settle\nasync def f(a):\n    done, _ = await settle([a])\n    return list(done)\n")
    assert counts("import asyncio as aio\nasync def f(a):\n    done, _ = await aio.wait([a])\n    return list(done)\n")
    assert counts("from asyncio import all_tasks\nasync def f():\n    return list(all_tasks())\n")
    assert counts("import asyncio\nasync def f():\n    return list(asyncio.all_tasks())\n")
    assert counts("from concurrent.futures import wait\ndef f(fs):\n    return list(wait(fs).done)\n")
    assert counts("import concurrent.futures\ndef f(fs):\n    return list(concurrent.futures.wait(fs).done)\n")
    assert not counts("import threading\ndef f(event):\n    event.wait(1)\n    return [1, 2]\n")
    assert not counts("import os\ndef f():\n    os.wait()\n    return [1]\n")


def test_a_constructor_that_runs_its_own_event_loop_is_named_as_the_reason_for_unknown():
    # An async method's instance is built inside the event loop its call runs in, as a program builds it inside
    # asyncio.run(main()).  A constructor that runs a loop of its own (asyncio.run, run_until_complete) is refused
    # there on every input; the verdict says so rather than giving the bare count of inputs set aside.
    old = """
    import asyncio


    class Service:
        def __init__(self):
            self.ready = asyncio.run(self._setup())

        async def _setup(self):
            return True

        async def get(self, x: int) -> int:
            await asyncio.sleep(0)
            return x + 1
    """
    result = check(old, old.replace("return x + 1", "return x + 1 + (x == 3)"), "Service.get")
    assert result["status"] == "unknown", result
    assert "runs an event loop of its own" in result["reason"] and "asyncio.run" in result["reason"], result["reason"]


def test_an_async_run_puts_the_collector_and_the_streams_back_however_it_ends():
    # The run's window (collector on, its callback in gc.callbacks, sys.stdout and sys.stderr routed) closes after a
    # time limit, KeyboardInterrupt and SystemExit, and after code that changes the collector itself: what the code
    # froze, in the run, in a run cut short, or while its result was read, is unfrozen.
    import gc
    from tq.claimcheck import child, functions, runtime
    from tq.claimcheck.slicer import DictTree
    runtime.guard_signals()
    cases = {
        "timeout": "async def f(x: int) -> int:\n    while True:\n        pass\n",
        "keyboard interrupt": "async def f(x: int) -> int:\n    raise KeyboardInterrupt\n",
        "system exit": "async def f(x: int) -> int:\n    raise SystemExit(3)\n",
        "interrupt in a task": ("import asyncio\n\nasync def f(x: int) -> int:\n    async def t():\n        raise KeyboardInterrupt\n"
                                "    asyncio.create_task(t())\n    await asyncio.sleep(0)\n    await asyncio.sleep(0)\n    return x\n"),
        "freeze and disable": "import gc\n\nasync def f(x: int) -> int:\n    gc.freeze()\n    gc.disable()\n    return x\n",
        "unfreeze, then interrupt": "import gc\n\nasync def f(x: int) -> int:\n    gc.unfreeze()\n    raise KeyboardInterrupt\n",
        "freeze, then a time limit": "import gc\n\nasync def f(x: int) -> int:\n    gc.freeze()\n    while True:\n        pass\n",
        "freeze as the result is read": ("import gc\n\nasync def f(x: int) -> int:\n    def numbers():\n        gc.freeze()\n"
                                         "        yield x\n    return numbers()\n"),
    }
    for label, old in cases.items():
        new = old.replace("async def f(x: int) -> int:\n", "async def f(x: int) -> int:\n    y = 1\n")
        change = next(c for c in functions.changes(old, new) if c.get("qualname") == "f")
        job, reason = engine.build_job(DictTree({"m.py": old}), DictTree({"m.py": new}), "m.py", change,
                                       engine.DEFAULT_BUDGET, (), engine.REAL_PACKAGES, ())
        assert job is not None, reason
        # (Each count is taken after a full collection: on Python 3.12 one moves the immortal objects it meets to the
        # frozen generation, which gc.unfreeze() empties.)
        gc.collect()
        before = (gc.isenabled(), gc.get_freeze_count(), list(gc.callbacks), sys.stdout, sys.stderr)
        real = job.get("real_packages", [])
        try:
            child.judge(runtime.World(job["old"], "o", real), runtime.World(job["new"], "n", real),
                        runtime.World(job["old"], "c", real), {"old": job["target_old"], "new": job["target_new"]},
                        {"args": [1], "kwargs": {}, "self": None}, 0.3)
        except KeyboardInterrupt:
            assert "interrupt" in label, label
        gc.collect()
        after = (gc.isenabled(), gc.get_freeze_count(), list(gc.callbacks), sys.stdout, sys.stderr)
        assert after == before, (label, before, after)   # what the code froze is collectable again
        assert runtime._GARBAGE[0] is None and not runtime.collecting(), label


def test_an_order_that_changes_in_other_copies_is_not_taken_for_recursion_depth():
    # The depth check runs the input again in fresh copies with less recursion headroom.  An order that comes from a
    # set of tasks (asyncio.wait returns sets, iterated in the order of the tasks' memory addresses) changes there
    # too, as memory is laid out another way, and the difference was said to depend on recursion depth.  A change
    # in order only is not a change in depth: it gets the caveat about iteration order instead.  And a function
    # that calls asyncio.wait, as one that builds a set, gets that caveat for any difference in order.
    from tq.claimcheck import child, runtime

    def outcome(value, state=("dict", ()), stderr=""):
        made = runtime.Outcome("return", value=value, state=state)
        made.output = ("", stderr)
        return made

    one = ("list", (("int", 1), ("int", 4), ("int", 1)))
    other = ("list", (("int", 4), ("int", 1), ("int", 1)))
    assert child.differs_only_in_order(outcome(one), outcome(other))
    assert not child.differs_only_in_order(outcome(one), outcome(("list", (("int", 4), ("int", 1)))))
    assert not child.differs_only_in_order(outcome(one), outcome(other, stderr="printed"))
    assert not child.differs_only_in_order(outcome(one), outcome(one))
    tier, caveats, _ = engine.grade({"class": "value: same items, different order", "difference": "strong",
                                     "order_unstable": True, "depth_dependent": False}, "declared")
    assert tier == "B" and len(caveats) == 1 and "fresh copies" in caveats[0] and "recurse" not in caveats[0], caveats
    old = """
    import asyncio


    async def label(x):
        await asyncio.sleep(0)
        return x


    async def first_done(a: int, b: int) -> list:
        done, pending = await asyncio.wait([asyncio.create_task(label(a)), asyncio.create_task(label(b))])
        return [t.result() for t in done]
    """
    new = old.replace("    return [t.result() for t in done]\n",
                      "    return sorted((t.result() for t in done), key=lambda v: (v != a, v))\n")
    result = check(old, new, "first_done")
    if result["status"] == "counterexample":   # (or set aside as nondeterministic: the order varies from run to run)
        assert result["tier"] == "B", result
        assert not any("recurse" in caveat for caveat in result["caveats"]), result["caveats"]
        assert any("iterating a set" in caveat for caveat in result["caveats"]), result["caveats"]


def test_the_first_part_of_a_result_is_graded_like_the_others():
    # What comes first in a result was compared exactly: int -> float there was tier A (a returned function's first
    # result, a generator's first item, an object's first attribute), and another name for a function in a list was a
    # difference.  An attribute called "dict" or "items" was read as a dict or its items; "dict" stopped the checker.
    from tq.claimcheck import child

    one, whole, other = ("int", "1"), ("float", 1.0), ("int", "2")

    def function(form, name="f.<locals>.add"):
        return ("callable", name, "function", (("ret", form), ("ret", ("int", "7"))))

    def thing(name, form):
        return ("object", "m.C", ((name, form), ("z", ("int", "7"))))

    shapes = [function, lambda form: ("iterator", (form, ("int", "7"))), lambda form: function(function(form))]
    shapes += [lambda form, name=name: thing(name, form)
               for name in ("a", "dict", "int", "float", "items", "keys", "set", "list", "ref", "enum", "sub")]
    for shape in shapes:
        grade, text = child.grade("value", shape(one), shape(whole))
        assert (grade, text) == ("subtle", "value: only the type differs (int -> float) (== holds)"), shape(one)
        assert child.grade("value", shape(one), shape(other))[0] == "strong", shape(one)
    assert child.grade("value", thing("a", one), thing("b", one))[0] == "strong"
    for wrap in (lambda form: form, lambda form: ("list", (form,)), lambda form: ("dict", ((("str", "k"), form),)),
                 lambda form: function(form), lambda form: thing("a", form)):
        assert child.grade("value", wrap(function(one)), wrap(function(one, "f.<locals>.plus")))[0] == "minor"
        assert child.grade("value", wrap(function(one)), wrap(function(other, "f.<locals>.plus")))[0] == "strong"
