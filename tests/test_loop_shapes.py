"""Generic loop shapes: Lean proofs, the recognizer, and a check that each recognized loop computes what its theorem says."""
import ast
import copy
import itertools
import os
import shutil

import pytest

from tq import certify as backend
from tq import loop_shapes
from tq.verify_change import find_lean

FIXTURES = {
    "map": ("def f(xs):\n    out = []\n    for x in xs:\n        out.append(x * 2 + 1)\n    return out\n",
            lambda xs: [x * 2 + 1 for x in xs]),
    "filter": ("def f(xs):\n    out = []\n    for x in xs:\n        if x % 3 != 0:\n            out.append(-x)\n    return out\n",
               lambda xs: [-x for x in xs if x % 3 != 0]),
    "count": ("def f(xs):\n    n = 0\n    for x in xs:\n        if x > 1:\n            n += 1\n    return n\n",
              lambda xs: len([x for x in xs if x > 1])),
    "sum": ("def f(xs):\n    total = 0\n    for x in xs:\n        total += abs(x)\n    return total\n",
            lambda xs: sum(abs(x) for x in xs)),
    "fold": ("def f(xs):\n    best = -100\n    for x in xs:\n        best = max(best, x)\n    return best\n",
             lambda xs: max([-100] + list(xs))),
    "search": ("def f(xs):\n    for x in xs:\n        if x < 0:\n            return x * 10\n    return 7\n",
               lambda xs: next((x * 10 for x in xs if x < 0), 7)),
    "any": ("def f(xs):\n    for x in xs:\n        if x == 2:\n            return True\n    return False\n",
            lambda xs: any(x == 2 for x in xs)),
    "all": ("def f(xs):\n    for x in xs:\n        if not x >= 0:\n            return False\n    return True\n",
            lambda xs: all(x >= 0 for x in xs)),
    # Widened forms: local assignments, continue guards, earlier accumulators, break searches, for-else.
    "map:let": ("def f(xs):\n    out = []\n    for x in xs:\n        y = x * 3\n        z = y - 1\n        out.append(z)\n    return out\n",
                lambda xs: [x * 3 - 1 for x in xs]),
    "filter:continue": ("def f(xs):\n    out = []\n    for x in xs:\n        if x < 0:\n            continue\n        out.append(x + 1)\n    return out\n",
                        lambda xs: [x + 1 for x in xs if not x < 0]),
    "filter:continue+if": ("def f(xs):\n    out = []\n    for x in xs:\n        y = abs(x)\n        if y == 1:\n            continue\n"
                           "        if x != 3:\n            out.append(y)\n    return out\n",
                           lambda xs: [abs(x) for x in xs if abs(x) != 1 and x != 3]),
    "count:earlier": ("def f(xs):\n    n = 0\n    m = len(xs)\n    for x in xs:\n        if x > m - 3:\n            n += 1\n    return n\n",
                      lambda xs: len([x for x in xs if x > len(xs) - 3])),
    "search:break": ("def f(xs):\n    hit = None\n    for x in xs:\n        if x > 1:\n            hit = x * x\n            break\n    return hit\n",
                     lambda xs: next((x * x for x in xs if x > 1), None)),
    "search:else": ("def f(xs):\n    for x in xs:\n        if x == 0:\n            return 'zero'\n    else:\n        return 'none'\n",
                    lambda xs: 'zero' if 0 in xs else 'none'),
    "search:let": ("def f(xs):\n    for x in xs:\n        y = x + 10\n        if y % 4 == 0:\n            return y\n    return -1\n",
                   lambda xs: next((x + 10 for x in xs if (x + 10) % 4 == 0), -1)),
}

NEAR_MISSES = {
    "loop else clause": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x)\n    else:\n        pass\n    return out\n",
    "unknown call in body": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(transform(x))\n    return out\n",
    "accumulator read in guard": "def f(xs):\n    out = []\n    for x in xs:\n        if len(out) < 3:\n            out.append(x)\n    return out\n",
    "no return after search": "def f(xs):\n    for x in xs:\n        if x:\n            return x\n",
    "let with unknown call": "def f(xs):\n    out = []\n    for x in xs:\n        y = g(x)\n        out.append(1)\n    return out\n",
    "let rebinds accumulator": "def f(xs):\n    out = []\n    for x in xs:\n        out = [x]\n        out.append(x)\n    return out\n",
    "break search reads its result": "def f(xs):\n    hit = 0\n    for x in xs:\n        if x > hit:\n            hit = x\n            break\n    return hit\n",
    "output call with unknown argument": "def f(xs):\n    out = []\n    for x in xs:\n        print(describe(x))\n        out.append(x)\n    return out\n",
    "json under another binding": "import mylib as json\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n    return out\n",
    "file read in body": "def f(paths):\n    out = []\n    for p in paths:\n        out.append(p.read_text())\n    return out\n",
    "lambda argument": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(sorted(x, key=lambda y: -y))\n    return out\n",
}


def function(source):
    return [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)][0]


def bindings(source):
    return loop_shapes.module_bindings(ast.parse(source))


@pytest.mark.parametrize("shape", sorted(FIXTURES))
def test_each_shape_is_recognized_with_its_theorem(shape):
    matches = loop_shapes.find(function(FIXTURES[shape][0]))
    kind = shape.split(":")[0]
    assert [m["shape"] for m in matches] == [kind]
    assert matches[0]["theorem"] == "TruthQuotient." + loop_shapes.theorem_name(kind)
    assert any("iterating xs" in a for a in matches[0]["assumptions"])


@pytest.mark.parametrize("shape", sorted(FIXTURES))
def test_recognized_loop_computes_its_theorem_on_small_inputs(shape):
    source, meaning = FIXTURES[shape]
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    for n in range(4):
        for xs in itertools.product((-2, -1, 0, 1, 2, 3), repeat=n):
            assert namespace["f"](list(xs)) == meaning(list(xs)), (shape, xs)


@pytest.mark.parametrize("reason", sorted(NEAR_MISSES))
def test_near_misses_are_not_recognized(reason):
    source = NEAR_MISSES[reason]
    assert loop_shapes.find(function(source), bindings(source)) == []


CONTRACT_FIXTURES = {
    "json map": ("import json\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n    return out\n",
                 lambda xs: [__import__("json").loads(x) for x in xs], ['"1"', "[2]", '{"a": 3}', "null"]),
    "regex filter": ("import re\ndef f(xs):\n    out = []\n    for x in xs:\n        m = re.match(r'(\\d+)-', x)\n"
                     "        if m:\n            out.append(m.group(1))\n    return out\n",
                     lambda xs: [__import__("re").match(r"(\d+)-", x).group(1) for x in xs if __import__("re").match(r"(\d+)-", x)],
                     ["12-a", "x-1", "7-", "", "3"]),
    "logged search": ("import logging\nlogger = logging.getLogger(__name__)\ndef f(xs):\n    for x in xs:\n"
                      "        logger.debug('checking %s', x)\n        if x.startswith('b'):\n            print('found', x)\n"
                      "            return x.upper()\n    return None\n",
                      lambda xs: next((x.upper() for x in xs if x.startswith("b")), None), ["a", "b1", "bb", "c"]),
    "path join fold": ("import os.path\ndef f(xs):\n    path = 'root'\n    for x in xs:\n        path = os.path.join(path, x)\n    return path\n",
                       lambda xs: __import__("functools").reduce(__import__("os").path.join, xs, "root"), ["a", "b", "c d"]),
}


@pytest.mark.parametrize("name", sorted(CONTRACT_FIXTURES))
def test_contract_fixtures_match_and_compute_their_theorem(name, capsys):
    source, meaning, items = CONTRACT_FIXTURES[name]
    [match] = loop_shapes.find(function(source), bindings(source))
    assert match["contracts"] or match["effects"]
    namespace = {"__name__": "fixture"}
    exec(source, namespace)  # our own fixture, not repository code
    for n in range(4):
        for xs in itertools.product(items, repeat=n):
            assert namespace["f"](list(xs)) == meaning(list(xs)), (name, xs)


def test_output_calls_are_listed_as_effects_and_assumed_harmless():
    source = CONTRACT_FIXTURES["logged search"][0]
    [match] = loop_shapes.find(function(source), bindings(source))
    assert match["shape"] == "search" and match["parts"]["p"] == "x.startswith('b')"
    assert match["effects"] == ["logger.debug('checking %s', x)", "print('found', x)"]
    assert any("print and logging" in a for a in match["assumptions"])


def test_without_imports_module_bindings_become_assumptions():
    source = CONTRACT_FIXTURES["json map"][0]
    [match] = loop_shapes.find(function(source))
    assert any("assuming `json` is the standard-library module" in c for c in match["contracts"])
    [match] = loop_shapes.find(function(source), bindings(source))
    assert not any("assuming" in c for c in match["contracts"])


def test_inlined_parts_say_what_the_theorem_is_about():
    [match] = loop_shapes.find(function(FIXTURES["filter:continue+if"][0]))
    assert match["parts"] == {"f": "abs(x)", "p": "not abs(x) == 1 and x != 3"}
    assert any("raises no exception" in a for a in match["assumptions"])
    [match] = loop_shapes.find(function(FIXTURES["search:break"][0]))
    assert match["parts"] == {"p": "x > 1", "f": "x * x", "d": "None"}


def test_loops_inside_branches_and_tuple_targets_are_found():
    source = ("def f(pairs, flag):\n    if flag:\n        keys = []\n        for k, v in pairs:\n"
              "            if v:\n                keys.append(k)\n        return keys\n    return []\n")
    [match] = loop_shapes.find(function(source))
    assert match["shape"] == "filter" and match["parts"] == {"f": "k", "p": "v"}


def test_body_assumptions_follow_what_the_body_uses():
    source = "def f(items):\n    names = []\n    for item in items:\n        names.append(item.name.lower())\n    return names\n"
    [match] = loop_shapes.find(function(source))
    text = " ".join(match["assumptions"])
    assert "attribute reads" in text and "string and collection methods" in text


def test_loop_shape_lemmas_are_kernel_checked(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN to kernel-check the loop shape lemmas")
    copied = tmp_path / loop_shapes.LEAN_FILE
    shutil.copy(backend.LEAN_DIR / loop_shapes.LEAN_FILE, copied)
    names = sorted("LoopShapes." + name for name in loop_shapes.THEOREMS.values())
    audit = backend.check_proof(copied, lean, names)
    assert audit["status"] == "checked", audit
    assert set(audit["theorems"]) == {"TruthQuotient." + name for name in names}


def test_dict_shape_lemmas_are_kernel_checked(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN to kernel-check the dict shape lemmas")
    copied = tmp_path / loop_shapes.DICT_LEAN_FILE
    shutil.copy(backend.LEAN_DIR / loop_shapes.DICT_LEAN_FILE, copied)
    names = sorted({"DictShapes." + n for n in loop_shapes.DICT_THEOREMS.values()} | {loop_shapes.GUARD_THEOREM})
    audit = backend.check_proof(copied, lean, names)
    assert audit["status"] == "checked", audit
    assert set(audit["theorems"]) == {"TruthQuotient." + name for name in names}


def _grouped(pairs):
    out = {}
    for k, v in pairs:
        out.setdefault(k, []).append(v)
    return out


DICT_FIXTURES = {
    "dict": ("def f(xs):\n    d = {}\n    for x in xs:\n        d[x % 3] = x * 10\n    return d\n",
             lambda xs: {x % 3: x * 10 for x in xs}),
    "dict:filtered": ("def f(xs):\n    d = dict()\n    for x in xs:\n        if x != 0:\n            d[abs(x)] = x\n    return d\n",
                      lambda xs: {abs(x): x for x in xs if x != 0}),
    "set": ("def f(xs):\n    seen = set()\n    for x in xs:\n        seen.add(x * x)\n    return seen\n",
            lambda xs: {x * x for x in xs}),
    "group:setdefault": ("def f(xs):\n    g = {}\n    for x in xs:\n        g.setdefault(x % 2, []).append(x)\n    return g\n",
                         lambda xs: _grouped((x % 2, x) for x in xs)),
    "group:not-in": ("def f(xs):\n    g = {}\n    for x in xs:\n        key = abs(x)\n        if key not in g:\n"
                     "            g[key] = []\n        g[key].append(x)\n    return g\n",
                     lambda xs: _grouped((abs(x), x) for x in xs)),
    "group:defaultdict": ("from collections import defaultdict\ndef f(xs):\n    g = defaultdict(list)\n    for x in xs:\n"
                          "        if x > -2:\n            g[x > 0].append(-x)\n    return dict(g)\n",
                          lambda xs: _grouped((x > 0, -x) for x in xs if x > -2)),
}

DICT_NEAR_MISSES = {
    "dict write reads the dict": "def f(xs):\n    d = {}\n    for x in xs:\n        d[x] = len(d)\n    return d\n",
    "defaultdict of int": "from collections import defaultdict\ndef f(xs):\n    d = defaultdict(int)\n    for x in xs:\n        d[x].append(1)\n    return d\n",
    "not-in guard on another key": "def f(xs):\n    g = {}\n    for x in xs:\n        if x not in g:\n            g[x] = []\n        g[-x].append(x)\n    return g\n",
    "set add with unknown call": "def f(xs):\n    s = set()\n    for x in xs:\n        s.add(normalize(x))\n    return s\n",
}


@pytest.mark.parametrize("name", sorted(DICT_FIXTURES))
def test_dict_shapes_match_and_compute_their_theorem(name):
    source, meaning = DICT_FIXTURES[name]
    kind = name.split(":")[0]
    [match] = loop_shapes.find(function(source), bindings(source))
    assert match["shape"] == kind and match["theorem"] == "TruthQuotient." + loop_shapes.theorem_name(kind)
    assert any("__hash__" in a for a in match["assumptions"])
    assert (match["guard_theorem"] is not None) == ("p" in match["parts"])
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    for n in range(5):
        for xs in itertools.product((-2, -1, 0, 1, 2, 3), repeat=n):
            got, want = namespace["f"](list(xs)), meaning(list(xs))
            assert got == want, (name, xs)
            if isinstance(want, dict):
                assert list(got) == list(want), ("key order", name, xs)


@pytest.mark.parametrize("reason", sorted(DICT_NEAR_MISSES))
def test_dict_near_misses_are_not_recognized(reason):
    source = DICT_NEAR_MISSES[reason]
    assert loop_shapes.find(function(source), bindings(source)) == []


def test_the_sum_shape_assumes_integers_because_float_sums_round_differently():
    # sumLoop_eq is over Int. On floats the loop and sum() really differ in Python 3.12+ (compensated summation),
    # so a recognized sum loop must say that it assumes integers rather than claim sum() outright.
    [match] = loop_shapes.find(function(FIXTURES["sum"][0]))
    assert match["shape"] == "sum"
    assert any("integers" in a and "float" in a for a in match["assumptions"])
    assert "for integers" in match["means"]
    namespace = {}
    exec(FIXTURES["sum"][0], namespace)  # our own fixture, not repository code
    loop, builtin = namespace["f"]([0.1] * 10), sum(abs(x) for x in [0.1] * 10)
    import sys
    if sys.version_info >= (3, 12):
        assert loop != builtin   # 0.9999999999999999 against 1.0
    [count] = loop_shapes.find(function(FIXTURES["count"][0]))
    assert not any("integers" in a for a in count["assumptions"])


WHILE_FIXTURES = {
    "map": ("def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        out.append(xs[i] + 1)\n        i += 1\n    return out\n",
            lambda xs: [x + 1 for x in xs], "items"),
    "filter": ("def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        v = xs[i]\n        if v % 2:\n"
               "            out.append(v)\n        i += 1\n    return out\n",
               lambda xs: [x for x in xs if x % 2], "items"),
    "search": ("def f(xs):\n    i = 0\n    while i < len(xs):\n        if xs[i] < 0:\n            return xs[i] * 3\n"
               "        i += 1\n    return 0\n",
               lambda xs: next((x * 3 for x in xs if x < 0), 0), "items"),
    "search:break": ("def f(xs):\n    hit = -1\n    i = 0\n    while i < len(xs):\n        if xs[i] == 2:\n            hit = i\n"
                     "            break\n        i += 1\n    return hit\n",
                     lambda xs: next((k for k, x in enumerate(xs) if x == 2), -1), "range"),
    "sum": ("def f(xs, n):\n    total = 0\n    i = 0\n    while i < n:\n        total += i * i\n        i += 1\n    return total\n",
            None, "range"),
}

WHILE_NEAR_MISSES = {
    "continue skips the step": "def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        if xs[i]:\n            continue\n        out.append(1)\n        i += 1\n    return out\n",
    "body writes the counter": "def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        out.append(xs[i])\n        i = i + 2\n        i += 1\n    return out\n",
    "body grows the list": "def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        out.append(xs[i])\n        xs.append(0)\n        i += 1\n    return out\n",
    "counter read after": "def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        out.append(xs[i])\n        i += 1\n    return out, i\n",
    "counter starts at one": "def f(xs):\n    out = []\n    i = 1\n    while i < len(xs):\n        out.append(xs[i])\n        i += 1\n    return out\n",
    "no step": "def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        out.append(xs[i])\n    return out\n",
    "less or equal": "def f(xs):\n    out = []\n    i = 0\n    while i <= len(xs):\n        out.append(i)\n        i += 1\n    return out\n",
}


@pytest.mark.parametrize("name", sorted(WHILE_FIXTURES))
def test_counting_while_loops_lower_and_compute_their_theorem(name):
    source, meaning, form = WHILE_FIXTURES[name]
    kind = name.split(":")[0]
    [match] = loop_shapes.find(function(source))
    assert match["shape"] == kind
    expected = [loop_shapes.WHILE_THEOREMS["range"]] + ([loop_shapes.WHILE_THEOREMS["items"]] if form == "items" else [])
    assert match["lowered_from_while"] == ["TruthQuotient." + t for t in expected]
    assert any("aliasing" in a for a in match["assumptions"])
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    for n in range(4):
        for xs in itertools.product((-2, -1, 0, 1, 2, 3), repeat=n):
            if kind == "sum":
                assert namespace["f"](None, n) == sum(i * i for i in range(n))
            else:
                assert namespace["f"](list(xs)) == meaning(list(xs)), (name, xs)


@pytest.mark.parametrize("reason", sorted(WHILE_NEAR_MISSES))
def test_while_near_misses_are_not_lowered(reason):
    assert loop_shapes.find(function(WHILE_NEAR_MISSES[reason])) == []


def test_while_shape_lemmas_are_kernel_checked(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN to kernel-check the while shape lemmas")
    copied = tmp_path / loop_shapes.WHILE_LEAN_FILE
    shutil.copy(backend.LEAN_DIR / loop_shapes.WHILE_LEAN_FILE, copied)
    names = sorted(loop_shapes.WHILE_THEOREMS.values())
    audit = backend.check_proof(copied, lean, names)
    assert audit["status"] == "checked", audit
    assert set(audit["theorems"]) == {"TruthQuotient." + name for name in names}


def _first_by_key(xs, key):
    return [x for i, x in enumerate(xs) if key(x) not in {key(y) for y in xs[:i]}]


MULTI_FIXTURES = {
    "dedup": ("def f(xs):\n    seen = set()\n    out = []\n    for x in xs:\n        if x not in seen:\n"
              "            seen.add(x)\n            out.append(x)\n    return out, seen\n",
              lambda xs: (_first_by_key(xs, lambda x: x), set(xs))),
    "dedup:key-continue": ("def f(xs):\n    out = []\n    seen = set()\n    for x in xs:\n        if abs(x) in seen:\n"
                           "            continue\n        out.append(x)\n        seen.add(abs(x))\n    return out, seen\n",
                           lambda xs: (_first_by_key(xs, abs), {abs(x) for x in xs})),
    "flat:appends": ("def f(xs):\n    out = []\n    for x in xs:\n        out.append(x)\n        if x > 0:\n"
                     "            out.append(-x)\n    return out\n",
                     lambda xs: [y for x in xs for y in ([x] + ([-x] if x > 0 else []))]),
    "flat:extend": ("def f(xs):\n    out = []\n    for x in xs:\n        out.extend(range(x if x > 0 else 0))\n    return out\n",
                    lambda xs: [y for x in xs for y in range(x if x > 0 else 0)]),
    "flat:lets": ("def f(xs):\n    out = []\n    for x in xs:\n        a = x * 2\n        out.append(a)\n        b = a + 1\n"
                  "        out.append(b)\n    return out\n",
                  lambda xs: [y for x in xs for y in (2 * x, 2 * x + 1)]),
    "pair:map+sum": ("def f(xs):\n    doubled = []\n    total = 0\n    for x in xs:\n        doubled.append(x * 2)\n"
                     "        total += x\n    return doubled, total\n",
                     lambda xs: ([x * 2 for x in xs], sum(xs))),
    "pair:filter+count": ("def f(xs):\n    pos = []\n    zeros = 0\n    for x in xs:\n        if x > 0:\n            pos.append(x)\n"
                          "        if x == 0:\n            zeros += 1\n    return pos, zeros\n",
                          lambda xs: ([x for x in xs if x > 0], xs.count(0))),
    "pair:dict+set": ("def f(xs):\n    last = {}\n    keys = set()\n    for x in xs:\n        last[x % 2] = x\n        keys.add(abs(x))\n"
                      "    return last, keys\n",
                      lambda xs: ({x % 2: x for x in xs}, {abs(x) for x in xs})),
}

MULTI_NEAR_MISSES = {
    "second reads the first": "def f(xs):\n    names = []\n    total = 0\n    for x in xs:\n        names.append(x)\n        total += len(names)\n    return total\n",
    "dedup appends the key": "def f(xs):\n    seen = set()\n    out = []\n    for x in xs:\n        if abs(x) not in seen:\n            seen.add(abs(x))\n            out.append(abs(x))\n    return out\n",
    "dedup without add": "def f(xs):\n    seen = set()\n    out = []\n    for x in xs:\n        if x not in seen:\n            out.append(x)\n            out.append(x)\n    return out\n",
    "dedup on a list": "def f(xs):\n    seen = []\n    out = []\n    for x in xs:\n        if x not in seen:\n            seen.add(x)\n            out.append(x)\n    return out\n",
}


@pytest.mark.parametrize("name", sorted(MULTI_FIXTURES))
def test_multi_shapes_match_and_compute_their_theorem(name):
    source, meaning = MULTI_FIXTURES[name]
    kind = name.split(":")[0]
    matches = loop_shapes.find(function(source))
    if kind == "pair":
        assert len(matches) == 2 and all(m["pair_theorem"] == "TruthQuotient." + loop_shapes.PAIR_THEOREM for m in matches)
        assert [m["shape"] for m in matches] == name.split(":")[1].split("+")
    else:
        [match] = matches
        assert match["shape"] == kind and match["theorem"] == "TruthQuotient." + loop_shapes.theorem_name(kind)
        if kind == "dedup":
            assert match["also_proves"] == ["TruthQuotient." + t for t in loop_shapes.DEDUP_THEOREMS]
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    for n in range(5):
        for xs in itertools.product((-2, -1, 0, 1, 2, 3), repeat=n):
            got, want = namespace["f"](list(xs)), meaning(list(xs))
            assert got == want, (name, xs)


@pytest.mark.parametrize("reason", sorted(MULTI_NEAR_MISSES))
def test_multi_near_misses_are_not_recognized(reason):
    assert loop_shapes.find(function(MULTI_NEAR_MISSES[reason])) == []


def test_multi_shape_lemmas_are_kernel_checked(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN to kernel-check the multi shape lemmas")
    copied = tmp_path / loop_shapes.MULTI_LEAN_FILE
    shutil.copy(backend.LEAN_DIR / loop_shapes.MULTI_LEAN_FILE, copied)
    names = sorted(set(loop_shapes.MULTI_THEOREMS.values()) | set(loop_shapes.DEDUP_THEOREMS) | {loop_shapes.PAIR_THEOREM})
    audit = backend.check_proof(copied, lean, names)
    assert audit["status"] == "checked", audit
    assert set(audit["theorems"]) == {"TruthQuotient." + name for name in names}


EXISTING_FIXTURES = {
    "map:param": ("def f(out, xs):\n    for x in xs:\n        out.append(x * 2)\n    return out\n",
                  lambda out, xs: out + [x * 2 for x in xs]),
    "map:prefilled": ("def f(_, xs):\n    out = []\n    out.append(0)\n    for x in xs:\n        out.append(x)\n    return out\n",
                      lambda _, xs: [0] + list(xs)),
    "fold:guarded": ("def f(_, xs):\n    n = 0\n    for x in xs:\n        if x:\n            n += 2\n    return n\n",
                     lambda _, xs: 2 * sum(1 for x in xs if x)),
    "dict:update": ("def f(d, xs):\n    for x in xs:\n        d[x % 2] = x\n    return d\n",
                    lambda d, xs: {**d, **{x % 2: x for x in xs}}),
    "set:existing": ("def f(s, xs):\n    for x in xs:\n        s.add(abs(x))\n    return s\n",
                     lambda s, xs: s | {abs(x) for x in xs}),
    "group:existing": ("def f(g, xs):\n    for x in xs:\n        g.setdefault(x > 0, []).append(x)\n    return g\n",
                       lambda g, xs: {k: g.get(k, []) + [x for x in xs if (x > 0) == k]
                                      for k in list(g) + [x > 0 for x in xs]}),
    "map:if-else": ("def f(out, xs):\n    for x in xs:\n        if x > 0:\n            out.append(x)\n        else:\n"
                    "            out.append(-x)\n    return out\n",
                    lambda out, xs: out + [x if x > 0 else -x for x in xs]),
    "flat:elif": ("def f(out, xs):\n    for x in xs:\n        if x > 1:\n            out.append('big')\n        elif x == 0:\n"
                  "            out.append('zero')\n    return out\n",
                  lambda out, xs: out + [('big' if x > 1 else 'zero') for x in xs if x > 1 or x == 0]),
    "fold:elif-counts": ("def f(_, xs):\n    score = 0\n    for x in xs:\n        if x > 0:\n            score += 2\n"
                         "        elif x < 0:\n            score -= 1\n        else:\n            pass\n    return score\n",
                         lambda _, xs: 2 * sum(1 for x in xs if x > 0) - sum(1 for x in xs if x < 0)),
    "fold:string": ("def f(_, xs):\n    text = 'items:'\n    for x in xs:\n        text += ' '\n        label = str(x)\n"
                    "        text += label\n    return text\n",
                    lambda _, xs: 'items:' + ''.join(' ' + str(x) for x in xs)),
}

EXISTING_NEAR_MISSES = {
    "append to a set": "def f(xs):\n    out = set()\n    for x in xs:\n        out.append(x)\n    return out\n",
    "add to a list": "def f(xs):\n    out = [1]\n    for x in xs:\n        out.add(x)\n    return out\n",
    "self is no container": "class S:\n    def f(self, xs):\n        for x in xs:\n            self.add(x)\n",
    "slice store": "def f(m, xs):\n    for x in xs:\n        m[x, :2] = 0\n    return m\n",
    "branches write different lists": "def f(a, b, xs):\n    for x in xs:\n        if x:\n            a.append(x)\n        else:\n            b.append(x)\n            b.append(x)\n    return a\n",
}


@pytest.mark.parametrize("name", sorted(EXISTING_FIXTURES))
def test_existing_accumulators_and_branches_compute_their_theorem(name):
    source, meaning = EXISTING_FIXTURES[name]
    kind = name.split(":")[0]
    [match] = loop_shapes.find(function(source))
    assert match["shape"] == kind, match
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    starts = {"dict:update": [{}, {0: 9, 5: 5}], "set:existing": [set(), {7, 1}],
              "group:existing": [{}, {True: [9], "x": [0]}]}.get(name, [[], ["a"]])
    for start in starts:
        for n in range(4):
            for xs in itertools.product((-2, -1, 0, 1, 2, 3), repeat=n):
                got = namespace["f"](copy.deepcopy(start), list(xs))
                want = meaning(copy.deepcopy(start), list(xs))
                assert got == want, (name, start, xs)


@pytest.mark.parametrize("reason", sorted(EXISTING_NEAR_MISSES))
def test_existing_near_misses_are_not_recognized(reason):
    tree = ast.parse(EXISTING_NEAR_MISSES[reason])
    functions = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
    assert all(loop_shapes.find(f) == [] for f in functions)


def test_every_theorem_the_recognizer_cites_is_kernel_checked(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN to kernel-check the cited lemmas")
    cited = ({"LoopShapes." + n for n in loop_shapes.THEOREMS.values()}
             | {"DictShapes." + n for n in loop_shapes.DICT_THEOREMS.values()} | {loop_shapes.GUARD_THEOREM}
             | set(loop_shapes.MULTI_THEOREMS.values()) | set(loop_shapes.DEDUP_THEOREMS) | {loop_shapes.PAIR_THEOREM}
             | set(loop_shapes.WHILE_THEOREMS.values()) | set(loop_shapes.EXISTING_THEOREMS.values()))
    files = {"LoopShapes": loop_shapes.LEAN_FILE, "DictShapes": loop_shapes.DICT_LEAN_FILE,
             "MultiShapes": loop_shapes.MULTI_LEAN_FILE, "WhileShapes": loop_shapes.WHILE_LEAN_FILE}
    for prefix, filename in files.items():
        names = sorted(n for n in cited if n.startswith(prefix + "."))
        copied = tmp_path / filename
        source = (backend.LEAN_DIR / filename).read_text()
        source += "".join(f"\n#print axioms TruthQuotient.{n}" for n in names)
        copied.write_text(source)
        audit = backend.check_proof(copied, lean, names)
        assert audit["status"] == "checked", (filename, audit)
        assert set(audit["theorems"]) == {"TruthQuotient." + n for n in names}


EVIDENCE_CASES = {
    "annotation names another class": ("from http.client import HTTPMessage\ndef f(message: HTTPMessage, items):\n"
                                       "    for name, value in items:\n        message[name] = value\n", None),
    "constructed from another class": ("def f(items):\n    builder = URLBuilder()\n    for item in items:\n"
                                       "        builder.append(item)\n    return builder\n", None),
    "builtin of the wrong kind": ("def f(items, d: dict):\n    for item in items:\n        d.append(item)\n", None),
    "annotation confirms": ("def f(out: list[str], items):\n    for item in items:\n        out.append(item)\n", "confirmed"),
    "optional annotation confirms": ("from typing import Optional\ndef f(items, seen: Optional[set] = None):\n"
                                     "    for item in items:\n        seen.add(item)\n", "confirmed"),
    "earlier constructor confirms": ("def f(items):\n    rows = sorted(items)\n    for item in items:\n"
                                     "        rows.append(item)\n    return rows\n", "confirmed"),
    "module-level dict confirms": ("REGISTRY = {}\ndef f(items):\n    for item in items:\n        REGISTRY[item] = 1\n", "confirmed"),
    "unannotated parameter is assumed": ("def f(out, items):\n    for item in items:\n        out.append(item)\n", "assumed"),
    "abstract annotation is assumed": ("from typing import Mapping\ndef f(m: Mapping, items):\n    for item in items:\n"
                                       "        m[item] = 1\n", "assumed"),
}


@pytest.mark.parametrize("name", sorted(EVIDENCE_CASES))
def test_existing_accumulators_carry_their_evidence(name):
    source, expected = EVIDENCE_CASES[name]
    module = ast.parse(source)
    f = [n for n in module.body if isinstance(n, ast.FunctionDef)][0]
    matches = loop_shapes.find(f, loop_shapes.module_bindings(module), module)
    if expected is None:
        assert matches == []
        assert loop_shapes.find(f, loop_shapes.module_bindings(module), module, check_evidence=False)
    else:
        [match] = matches
        assert match["existing_accumulator"] and match["accumulator_evidence"] == expected, match
