"""Claim Check: slices, stubs, inference, the sandbox, and end-to-end counterexamples."""
import ast
import json
import os
import subprocess
import sys
import textwrap

import pytest

from tq.claimcheck import engine, functions, infer, sandbox
from tq.claimcheck.slicer import DictTree, slice_function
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
    script = tmp_path / "repro.py"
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
