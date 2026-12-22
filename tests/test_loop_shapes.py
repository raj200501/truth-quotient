"""Generic loop shapes: Lean proofs, the recognizer, and a check that each recognized loop computes what its theorem says."""
import ast
import functools
import itertools
import os
import random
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
                           "        if x != 3:\n            out.append(x)\n    return out\n",
                           lambda xs: [x for x in xs if abs(x) != 1 and x != 3]),
    "count:earlier": ("def f(xs):\n    n = 0\n    m = len(xs)\n    for x in xs:\n        if x > m - 3:\n            n += 1\n    return n\n",
                      lambda xs: len([x for x in xs if x > len(xs) - 3])),
    "search:break": ("def f(xs):\n    hit = None\n    for x in xs:\n        if x > 1:\n            hit = x * x\n            break\n    return hit\n",
                     lambda xs: next((x * x for x in xs if x > 1), None)),
    "search:else": ("def f(xs):\n    for x in xs:\n        if x == 0:\n            return 'zero'\n    else:\n        return 'none'\n",
                    lambda xs: 'zero' if 0 in xs else 'none'),
    "search:let": ("def f(xs):\n    for x in xs:\n        y = x + 10\n        if x % 4 == 0:\n            return y\n    return -1\n",
                   lambda xs: next((x + 10 for x in xs if x % 4 == 0), -1)),
}

NEAR_MISSES = {
    "loop else clause": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x)\n    else:\n        pass\n    return out\n",
    "unknown call in body": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(transform(x))\n    return out\n",
    "accumulator read in guard": "def f(xs):\n    out = []\n    for x in xs:\n        if len(out) < 3:\n            out.append(x)\n    return out\n",
    "no return after search": "def f(xs):\n    for x in xs:\n        if x:\n            return x\n",
    "count by two": "def f(xs):\n    n = 0\n    for x in xs:\n        if x:\n            n += 2\n    return n\n",
    "let with unknown call": "def f(xs):\n    out = []\n    for x in xs:\n        y = g(x)\n        out.append(1)\n    return out\n",
    "let rebinds accumulator": "def f(xs):\n    out = []\n    for x in xs:\n        out = [x]\n        out.append(x)\n    return out\n",
    "accumulator used in between": "def f(xs):\n    out = []\n    out.append(0)\n    for x in xs:\n        out.append(x)\n    return out\n",
    "break search reads its result": "def f(xs):\n    hit = 0\n    for x in xs:\n        if x > hit:\n            hit = x\n            break\n    return hit\n",
    "output call with unknown argument": "def f(xs):\n    out = []\n    for x in xs:\n        print(describe(x))\n        out.append(x)\n    return out\n",
    "json under another binding": "import mylib as json\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n    return out\n",
    "file read in body": "def f(paths):\n    out = []\n    for p in paths:\n        out.append(p.read_text())\n    return out\n",
    "lambda argument": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(sorted(x, key=lambda y: -y))\n    return out\n",
}

# Loops whose local or `continue` guard reads state carried from the previous item. Before the fix each was
# matched with the meaning below, which treats the carried name as its value from before the loop; the input
# shows that meaning is false.
CARRIED_STATE = {
    "skip consecutive duplicates": (
        "def f(xs):\n    out = []\n    prev = None\n    for x in xs:\n        if x == prev:\n            continue\n"
        "        prev = x\n        out.append(x)\n    return out\n",
        lambda xs: [x for x in xs if not x == None], [1, 1, 2]),  # noqa: E711 (the claimed p was `not x == prev`)
    "running sum appended": (
        "def f(xs):\n    out = []\n    total = 0\n    for x in xs:\n        total = total + x\n        out.append(total)\n"
        "    return out\n",
        lambda xs: [0 + x for x in xs], [1, 2]),
    "running total search": (
        "def f(xs):\n    total = 0\n    for x in xs:\n        total = total + x\n        if total > 2:\n            return x\n"
        "    return None\n",
        lambda xs: next((x for x in xs if 0 + x > 2), None), [2, 2]),
    "carried counter": (
        "def f(xs):\n    n = 0\n    i = 0\n    for x in xs:\n        i = i + 1\n        if x > i:\n            n += 1\n"
        "    return n\n",
        lambda xs: len([x for x in xs if x > 0 + 1]), [2, 2]),
}


# Searches whose default after the loop reads the loop variable (like rich's pick_bool and mitmproxy's cookie
# reader); before the fix they were matched as "returns f(x) for the first x with p(x), else d" with d a constant.
DEFAULT_READS_LOOP_STATE = {
    "return after the loop": "def f(*values):\n    for value in values:\n        if value is not None:\n"
                             "            return value\n    return bool(value)\n",
    "slice up to the last index": "def f(s, start, stops):\n    for i in range(start, len(s)):\n        if s[i] in stops:\n"
                                  "            return s[start:i], i\n    return s[start:i + 1], i + 1\n",
    "for-else": "def f(xs):\n    for x in xs:\n        if x > 1:\n            return x\n    else:\n        return -x\n",
}

# Loops whose variables or locals are read after the loop: the theorem says nothing about their final values.
READ_AFTER_THE_LOOP = {
    # distlib's is_string_sequence: a break search, then `assert i is not None` reads the loop variable.
    "loop variable in an assert": "def f(seq):\n    result = True\n    i = None\n    for i, s in enumerate(seq):\n"
                                  "        if not isinstance(s, str):\n            result = False\n            break\n"
                                  "    assert i is not None\n    return result\n",
    "local returned too": "def f(xs):\n    out = []\n    for x in xs:\n        y = x * 2\n        out.append(y)\n"
                          "    return out, y\n",
    "closure made before the loop": "def f(xs):\n    last = lambda: x\n    out = []\n    for x in xs:\n"
                                    "        out.append(x)\n    return out, last()\n",
    "next pass of an enclosing loop": "def f(rows):\n    sums = []\n    for row in rows:\n        sums.append(x)\n"
                                      "        out = []\n        for x in row:\n            out.append(x)\n    return sums\n",
    "finally clause": "def f(xs):\n    try:\n        hit = None\n        for x in xs:\n            if x:\n                hit = x\n"
                      "                break\n        return hit\n    finally:\n        print(x)\n",
}

# The same names used after the loop without reading the loop's values: still matched.
NOT_READ_AFTER_THE_LOOP = {
    "a later loop rebinds it": "def f(xs, ys):\n    out = []\n    for x in xs:\n        out.append(x + 1)\n"
                               "    for x in ys:\n        print(x)\n    return out\n",
    "a comprehension's own variable": "def f(xs, ys):\n    out = []\n    for x in xs:\n        out.append(x + 1)\n"
                                      "    return out + [x for x in ys]\n",
    "a lambda parameter": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x + 1)\n"
                          "    return sorted(out, key=lambda x: -x)\n",
    "the accumulator itself": "def f(xs):\n    n = 0\n    for x in xs:\n        if x:\n            n += 1\n"
                              "    print(n)\n    return n\n",
    "unreachable after the return": "def f(xs, flag):\n    if flag:\n        for x in xs:\n            if x > 1:\n"
                                    "                return x\n        return None\n    return x\n",
}


# A local read in more than one place: inlining would evaluate its value once per place, where the loop
# evaluates it once. The last two were widened fixtures before the fix.
DUPLICATED_LOCALS = {
    "list of an iterator, tested then appended": "def f(xs):\n    out = []\n    for x in xs:\n        y = list(x)\n"
                                                 "        if y:\n            out.append(y)\n    return out\n",
    "read by the test and the result": "def f(xs):\n    for x in xs:\n        y = x + 10\n        if y % 4 == 0:\n"
                                       "            return y\n    return -1\n",
    "read by a continue guard and appended": "def f(xs):\n    out = []\n    for x in xs:\n        y = abs(x)\n"
                                             "        if y == 1:\n            continue\n        if x != 3:\n"
                                             "            out.append(y)\n    return out\n",
}

# Builtins the function rebinds: the call is not the builtin the meaning names.
SHADOWED_BUILTINS = {
    "parameter": "def f(xs, len):\n    out = []\n    for x in xs:\n        out.append(len(x))\n    return out\n",
    "local": "def f(xs):\n    str = repr\n    out = []\n    for x in xs:\n        out.append(str(x))\n    return out\n",
    "import": "def f(xs):\n    from operator import neg as abs\n    out = []\n    for x in xs:\n        out.append(abs(x))\n"
              "    return out\n",
    "the function's own name": "def max(xs):\n    best = 0\n    for x in xs:\n        best = max(best, x)\n    return best\n",
}

# `a op= e` onto a start that may be mutable or shared.
IN_PLACE_FOLDS = {
    "list start": "def f(xs):\n    a = []\n    for x in xs:\n        a += x\n    return a\n",
    "start shared with the caller": "def f(acc, xs):\n    a = acc\n    for x in xs:\n        a += [x]\n    return a\n",
    "start is the iterated list": "def f(xs):\n    a = xs\n    for x in xs:\n        a += [x]\n    return a\n",
}


def function(source):
    return [n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)][0]


def bindings(source):
    return loop_shapes.module_bindings(ast.parse(source))


def refused(source, **options):
    """Assert that the recognizer matches nothing in `source`, and return why it refused each loop."""
    assert loop_shapes.find(function(source), **options) == []
    reasons = []
    loop_shapes.find(function(source), refusals=reasons, **options)
    return [r["reason"] for r in reasons]


@pytest.mark.parametrize("shape", sorted(FIXTURES))
def test_each_shape_is_recognized_with_its_theorem(shape):
    matches = loop_shapes.find(function(FIXTURES[shape][0]))
    kind = shape.split(":")[0]
    assert [m["shape"] for m in matches] == [kind]
    assert matches[0]["theorem"] == "TruthQuotient.LoopShapes." + loop_shapes.THEOREMS[kind]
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
    # The co-founder's "regex filter" kept the match in a local read twice, which is now refused (see
    # test_a_regex_match_kept_in_a_local_and_read_twice_is_refused); this one writes both calls out, as the meaning does.
    "regex filter": ("import re\ndef f(xs):\n    out = []\n    for x in xs:\n        if re.match(r'(\\d+)-', x):\n"
                     "            out.append(re.match(r'(\\d+)-', x).group(1))\n    return out\n",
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


# The co-founder's "regex filter" fixture as first written: the local `m` is read by the test and by the result.
REGEX_LOCAL_READ_TWICE = ("import re\ndef f(xs):\n    out = []\n    for x in xs:\n        m = re.match(r'(\\d+)-', x)\n"
                          "        if m:\n            out.append(m.group(1))\n    return out\n")


def test_a_regex_match_kept_in_a_local_and_read_twice_is_refused():
    # Changed expectation: this was matched as a filter with p = re.match(...) and f = re.match(...).group(1).
    # Inlining `m` copies the call into two places, so the claimed meaning calls re.match once more for every
    # item that passes, where the loop calls it once per item. The values agree here only because re.match is
    # deterministic; the duplicate-evaluation rule refuses such copies for every call it does not know to be
    # plain, as it does without contracts.
    source = REGEX_LOCAL_READ_TWICE
    [reason] = refused(source, bindings=bindings(source))
    assert "the local `m` is read in 2 places" in reason and "re.match" in reason, reason
    import re

    class CountingRe:
        def __init__(self):
            self.calls = 0

        def match(self, *arguments):
            self.calls += 1
            return re.match(*arguments)

    items = ["12-a", "x-1", "7-"]
    namespace = {"__name__": "fixture"}
    exec(source, namespace)  # our own fixture, not repository code
    namespace["re"] = in_the_loop = CountingRe()
    assert namespace["f"](items) == ["12", "7"]
    in_the_meaning = CountingRe()
    claimed = [in_the_meaning.match(r"(\d+)-", x).group(1) for x in items if in_the_meaning.match(r"(\d+)-", x)]
    assert claimed == ["12", "7"]
    assert (in_the_loop.calls, in_the_meaning.calls) == (3, 5)   # one call per item, against one more per match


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


@pytest.mark.parametrize("case", sorted(CARRIED_STATE))
def test_state_carried_between_items_is_refused(case):
    source, claimed_before_the_fix, xs = CARRIED_STATE[case]
    [reason] = refused(source)
    assert "state carried from one item to the next" in reason, reason
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"](list(xs)) != claimed_before_the_fix(list(xs))


def test_locals_set_earlier_in_the_same_iteration_are_still_inlined():
    # `z = y - 1` reads `y`, which the body sets, but earlier in the same iteration: inlining gives x * 3 - 1.
    [match] = loop_shapes.find(function(FIXTURES["map:let"][0]))
    assert match["parts"] == {"f": "x * 3 - 1"}
    source = ("def f(xs):\n    out = []\n    for x in xs:\n        if y > 0:\n            continue\n        y = x\n"
              "        out.append(y)\n    return out\n")
    [reason] = refused(source)   # the guard reads the previous item's y
    assert "`y`" in reason


@pytest.mark.parametrize("case", sorted(DEFAULT_READS_LOOP_STATE))
def test_a_search_default_that_reads_loop_state_is_refused(case):
    source = DEFAULT_READS_LOOP_STATE[case]
    [reason] = refused(source)
    assert "runs after the loop" in reason and "not a constant" in reason, reason
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    arguments = {"return after the loop": (), "slice up to the last index": ("ab", 5, "x"), "for-else": ([],)}[case]
    with pytest.raises(UnboundLocalError):   # empty input: the "default" is not a value at all
        namespace["f"](*arguments)


def test_a_search_default_that_reads_names_set_before_the_loop_is_still_matched():
    source = ("def f(s1, s2):\n    for i, c in enumerate(s1):\n        if c != s2[i]:\n            return s1[:i]\n"
              "    return s1\n")
    [match] = loop_shapes.find(function(source))
    assert match["shape"] == "search" and match["parts"]["d"] == "s1"


@pytest.mark.parametrize("case", sorted(READ_AFTER_THE_LOOP))
def test_loop_names_read_after_the_loop_are_refused(case):
    [reason] = refused(READ_AFTER_THE_LOOP[case])
    assert "may be read after it" in reason, reason


@pytest.mark.parametrize("case", sorted(NOT_READ_AFTER_THE_LOOP))
def test_names_rebound_or_unreachable_after_the_loop_do_not_block_a_match(case):
    assert len(loop_shapes.find(function(NOT_READ_AFTER_THE_LOOP[case]))) == 1


@pytest.mark.parametrize("case", sorted(DUPLICATED_LOCALS))
def test_a_local_read_in_several_places_is_not_inlined(case):
    [reason] = refused(DUPLICATED_LOCALS[case])
    assert "read in 2 places" in reason, reason


def test_inlining_a_local_twice_can_change_the_result():
    # Before the fix this loop was matched with f = p = list(x): the meaning evaluates list(x) twice, and
    # the second call finds the iterator used up.
    namespace = {}
    exec(DUPLICATED_LOCALS["list of an iterator, tested then appended"], namespace)  # our own fixture
    assert namespace["f"]([iter([1])]) == [[1]]
    xs = [iter([1])]
    assert [list(x) for x in xs if list(x)] == [[]]   # the claimed meaning evaluates list(x) twice


def test_a_plain_name_or_constant_may_still_be_read_twice():
    source = ("def f(xs):\n    out = []\n    for x in xs:\n        k = 3\n        y = x\n        if y > k:\n"
              "            out.append(y + k)\n    return out\n")
    [match] = loop_shapes.find(function(source))
    assert match["shape"] == "filter" and match["parts"] == {"f": "x + 3", "p": "x > 3"}


@pytest.mark.parametrize("case", sorted(SHADOWED_BUILTINS))
def test_a_builtin_the_function_rebinds_is_refused(case):
    [reason] = refused(SHADOWED_BUILTINS[case])
    assert "may not call the builtin" in reason and "bound in this function" in reason, reason


def test_a_rebound_builtin_changes_what_the_loop_computes():
    namespace = {}
    exec(SHADOWED_BUILTINS["parameter"], namespace)  # our own fixture, not repository code
    assert namespace["f"](["ab"], lambda v: 0) == [0] != [len(x) for x in ["ab"]]


def test_builtins_rebound_in_the_module_are_refused_when_the_module_is_given():
    module = ast.parse("len = custom_len\n\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(len(x))\n"
                       "    return out\n")
    [match] = loop_shapes.find(module.body[1])   # without the module there is no telling
    assert any("builtins called in the body" in a for a in match["assumptions"])
    assert loop_shapes.find(module.body[1], module=module) == []
    star = ast.parse("from helpers import *\n\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(len(x))\n"
                     "    return out\n")
    reasons = []
    assert loop_shapes.find(star.body[1], module=star, refusals=reasons) == []
    assert "import *" in reasons[0]["reason"]
    other = ast.parse("def g(len):\n    return len\n\ndef f(xs):\n    out = []\n    for x in xs:\n"
                      "        out.append(len(x))\n    return out\n")
    assert len(loop_shapes.find(other.body[1], module=other)) == 1   # another function's parameter is not module scope


@pytest.mark.parametrize("case", sorted(IN_PLACE_FOLDS))
def test_an_in_place_fold_from_a_start_that_may_be_mutable_is_refused(case):
    [reason] = refused(IN_PLACE_FOLDS[case])
    assert "in place" in reason, reason


def test_an_in_place_fold_differs_from_its_claimed_fold_on_lists():
    import functools
    namespace = {}
    exec(IN_PLACE_FOLDS["list start"], namespace)  # our own fixture, not repository code
    assert namespace["f"](["ab", "c"]) == ["a", "b", "c"]
    with pytest.raises(TypeError):   # the claimed meaning: reduce with g = a + x
        functools.reduce(lambda a, x: a + x, ["ab", "c"], [])
    exec(IN_PLACE_FOLDS["start shared with the caller"], namespace)
    caller = []
    namespace["f"](caller, [1])
    assert caller == [1]   # the loop changed the caller's list; the fold a + [x] would not


def test_an_in_place_fold_from_an_immutable_literal_is_still_matched():
    for start in ("''", "()", "0", "-1", "'a' * 2", "(1, 'b')"):
        source = f"def f(xs):\n    a = {start}\n    for x in xs:\n        a += x\n    return a\n"
        assert [m["shape"] for m in loop_shapes.find(function(source))] == (["sum"] if start == "0" else ["fold"]), start


def test_loops_in_nested_functions_are_left_to_their_own_function():
    source = ("def f(xs):\n    def g(ys):\n        if ys:\n            out = []\n            for y in ys:\n"
              "                out.append(y)\n            return out\n        return []\n    return g(xs)\n")
    outer = function(source)
    assert loop_shapes.find(outer) == []   # before the fix: matched, though it is g's loop, not f's
    reasons = []
    loop_shapes.find(outer, refusals=reasons)
    assert reasons == []   # not examined at all, as for a loop at the top of g's body
    [match] = loop_shapes.find(outer.body[0])
    assert match["shape"] == "map"


def test_calls_to_builtins_list_the_builtins_assumption():
    [match] = loop_shapes.find(function(FIXTURES["sum"][0]))
    assert any("builtins called in the body" in a and "__len__" in a for a in match["assumptions"])
    [match] = loop_shapes.find(function(FIXTURES["map"][0]))
    assert not any("builtins called in the body" in a for a in match["assumptions"])


def generated_loops(seed, count):
    """Small functions with one loop of a target shape, plus names carried between items, locals, `continue`
    guards, defaults and reads after the loop: the cases the recognizer has to refuse or get right."""
    rng = random.Random(seed)
    exprs = ["x", "x + 1", "prev", "total + x", "abs(x)", "x * 2", "k", "y + 1", "3", "z - x", "-x", "len(str(x))"]
    conds = ["x == prev", "x < 0", "y > 1", "z == 0", "x % 2 == 0", "total > 3", "x > k", "not x"]
    shapes = {  # before the loop, the loop's last statement, after the loop
        "map": ("out = []", "out.append({e})", "return out"),
        "filter": ("out = []", "if {c}:\n    out.append({e})", "return out"),
        "count": ("n = 0", "if {c}:\n    n += 1", "return n"),
        "sum": ("t = 0", "t += {e}", "return t"),
        "fold": ("a = -100", "a = max(a, {e})", "return a"),
        "fold in place": ("a = {start}", "a += ({e},)", "return a"),
        "search": ("", "if {c}:\n    return {e}", "return {d}"),
        "break search": ("v = -7", "if {c}:\n    v = {e}\n    break", "return v"),
        "any": ("", "if {c}:\n    return True", "return False"),
        "all": ("", "if not {c}:\n    return False", "return True"),
    }
    for _ in range(count):
        before, last, after = shapes[rng.choice(sorted(shapes))]
        body = [f"{rng.choice(['y', 'z', 'prev', 'total'])} = {rng.choice(exprs)}" if rng.random() < 0.6
                else f"if {rng.choice(conds)}:\n    continue" for _ in range(rng.randint(0, 3))]
        last = last.format(e=rng.choice(exprs), c=rng.choice(conds))
        lines = rng.sample(["prev = 0", "total = 0", "y = 1", "k = 2", "z = 5"], rng.randint(0, 3))
        lines += [before.format(start=rng.choice(["()", "[]"])), "for x in xs:"] if before else ["for x in xs:"]
        lines += ["    " + line for statement in body + [last] for line in statement.split("\n")]
        if rng.random() < 0.3 and not after.startswith("return T") and not after.startswith("return F"):
            lines.append(f"q = {rng.choice(['x', 'y', 'total', '0'])}")
            after = after.replace("return {d}", "return {d}, q") if "{d}" in after else after + ", q"
        lines.append(after.format(d=rng.choice(["None", "-1", "x", "y", "k"])))
        yield "def f(xs):\n" + "".join("    " + line + "\n" for line in lines)


def rewrite(source, match):
    """`source` with the matched loop replaced by what its theorem says the loop computes."""
    function = ast.parse(source).body[0]
    loop = next(n for n in function.body if isinstance(n, ast.For) and n.lineno == match["line"])
    p, xs, shape = match["parts"], match["iterates"], match["shape"]
    breaks = isinstance(loop.body[-1], ast.If) and isinstance(loop.body[-1].body[-1], ast.Break)
    first = f"_r = next((({p.get('f')},) for x in {xs} if {p.get('p')}), None)\nif _r is not None:\n"
    meaning = {
        "map": f"out = [{p.get('f')} for x in {xs}]", "filter": f"out = [{p.get('f')} for x in {xs} if {p.get('p')}]",
        "count": f"n = sum(1 for x in {xs} if {p.get('p')})", "sum": f"t = sum({p.get('f')} for x in {xs})",
        "fold": f"a = functools.reduce(lambda a, x: {p.get('g')}, {xs}, a)",
        "search": first + ("    v = _r[0]" if breaks else f"    return _r[0]\nreturn {p.get('d')}"),
        "any": f"return any({p.get('p')} for x in {xs})", "all": f"return all({p.get('p')} for x in {xs})",
    }[shape]
    function.body[function.body.index(loop):function.body.index(loop) + 1] = ast.parse(meaning).body
    return ast.unparse(function)


def outcome(f, xs):
    try:
        return "returns", f(list(xs))
    except Exception as error:  # noqa: BLE001 (the comparison needs the kind of failure)
        return "raises", type(error).__name__


def test_every_match_in_generated_loops_computes_what_its_theorem_says():
    # A self-check of the recognizer: replace each matched loop by the comprehension, sum, reduce, next, any
    # or all that its theorem names, and run both on small inputs. Before the soundness fixes this found
    # false matches (carried state, defaults and reads after the loop, in-place folds); now it finds none.
    inputs = [xs for n in range(4) for xs in itertools.product((-1, 0, 1, 2, 3), repeat=n)]
    matched = 0
    for source in generated_loops(seed=7, count=600):
        for match in loop_shapes.find(function(source)):
            matched += 1
            loop, meaning = {}, {"functools": functools}
            exec(source, loop)  # our own generated code, not repository code
            exec(rewrite(source, match), meaning)
            for xs in inputs:
                expected = outcome(loop["f"], xs)
                if expected[0] == "returns":   # the theorems assume the body raises no exception
                    assert outcome(meaning["f"], xs) == expected, (source, match["parts"], xs)
    assert matched >= 200


def test_inlined_parts_say_what_the_theorem_is_about():
    [match] = loop_shapes.find(function(FIXTURES["filter:continue+if"][0]))
    assert match["parts"] == {"f": "x", "p": "not abs(x) == 1 and x != 3"}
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
