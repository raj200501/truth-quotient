"""Generic loop shapes: Lean proofs, the recognizer, and a check that each recognized loop computes what its theorem says."""
import ast
import builtins
import collections
import copy
import functools
import itertools
import json
import os
import pickle
import random
import re
import shutil
import sys
import textwrap
import types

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
    "let with unknown call": "def f(xs):\n    out = []\n    for x in xs:\n        y = g(x)\n        out.append(1)\n    return out\n",
    "let rebinds accumulator": "def f(xs):\n    out = []\n    for x in xs:\n        out = [x]\n        out.append(x)\n    return out\n",
    "break search reads its result": "def f(xs):\n    hit = 0\n    for x in xs:\n        if x > hit:\n            hit = x\n            break\n    return hit\n",
    "output call with unknown argument": "def f(xs):\n    out = []\n    for x in xs:\n        print(describe(x))\n        out.append(x)\n    return out\n",
    "json under another binding": "import mylib as json\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n    return out\n",
    "file read in body": "def f(paths):\n    out = []\n    for p in paths:\n        out.append(p.read_text())\n    return out\n",
    "lambda argument": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(sorted(x, key=lambda y: -y))\n    return out\n",
    # Keywords are accepted only by the builtins and contract functions that list them, not by methods.
    "keyword argument to a method": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x.decode(errors='replace'))\n"
                                    "    return out\n",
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


# A local read in more than one place: inlining evaluates its value once per place, where the loop evaluates it
# once. That is refused when something the loop evaluates may change state (list(x) uses up an iterator), when
# two copies are kept (the co-founder's "flat:lets" appends `a` and, through `b = a + 1`, `a + 1`), or when two
# copies meet in one operation (two lists holding NaN compare unequal, one list compared with itself equal).
DUPLICATED_LOCALS = {
    "list of an iterator, tested then appended": "def f(xs):\n    out = []\n    for x in xs:\n        y = list(x)\n"
                                                 "        if y:\n            out.append(y)\n    return out\n",
    "co-founder's flat:lets": "def f(xs):\n    out = []\n    for x in xs:\n        a = x * 2\n        out.append(a)\n"
                              "        b = a + 1\n        out.append(b)\n    return out\n",
    "two copies kept in one value": "def f(xs):\n    out = []\n    for x in xs:\n        y = [x]\n"
                                    "        out.append((y, y))\n    return out\n",
    "two copies compared with each other": "def f(xs):\n    out = []\n    for x in xs:\n        y = [float(x)]\n"
                                           "        if y == y:\n            out.append(x)\n    return out\n",
}

# A local read in several places where nothing the loop evaluates may change state, and every copy but one is
# only tested: the values agree, though the claim evaluates the local's value more often. The first two were
# refused by the rule above before it was narrowed (review item O5 and O6, the co-founder's fixtures).
DUPLICATES_THAT_AGREE = {
    "read by the test and the result": ("def f(xs):\n    for x in xs:\n        y = x + 10\n        if y % 4 == 0:\n"
                                        "            return y\n    return -1\n",
                                        lambda xs: next((x + 10 for x in xs if (x + 10) % 4 == 0), -1)),
    "read by a continue guard and appended": ("def f(xs):\n    out = []\n    for x in xs:\n        y = abs(x)\n"
                                              "        if y == 1:\n            continue\n        if x != 3:\n"
                                              "            out.append(y)\n    return out\n",
                                              lambda xs: [abs(x) for x in xs if abs(x) != 1 and x != 3]),
    "a new list tested, then kept": ("def f(xs):\n    out = []\n    for x in xs:\n        y = [x] * x\n"
                                     "        if len(y) > 1:\n            out.append(y)\n    return out\n",
                                     lambda xs: [[x] * x for x in xs if len([x] * x) > 1]),
}

# Builtins the function rebinds: the call is not the builtin the meaning names.
SHADOWED_BUILTINS = {
    "parameter": "def f(xs, len):\n    out = []\n    for x in xs:\n        out.append(len(x))\n    return out\n",
    "local": "def f(xs):\n    str = repr\n    out = []\n    for x in xs:\n        out.append(str(x))\n    return out\n",
    "import": "def f(xs):\n    from operator import neg as abs\n    out = []\n    for x in xs:\n        out.append(abs(x))\n"
              "    return out\n",
    "the function's own name": "def max(xs):\n    best = 0\n    for x in xs:\n        best = max(best, x)\n    return best\n",
    # The co-founder's check (a builtin named like the loop variable) and the output builtin, through the same rule.
    "a contract builtin named by the loop variable": "def f(xs):\n    out = []\n    for type in xs:\n"
                                                     "        out.append(type(type))\n    return out\n",
    "print, a parameter": "def f(xs, print):\n    out = []\n    for x in xs:\n        print(x)\n        out.append(x)\n"
                          "    return out\n",
}

# `a op= e` onto a start that may be mutable or shared. The last three add an output after the write (review item
# F4): the gate refuses them as it refuses the first three.
IN_PLACE_FOLDS = {
    "list start": "def f(xs):\n    a = []\n    for x in xs:\n        a += x\n    return a\n",
    "start shared with the caller": "def f(acc, xs):\n    a = acc\n    for x in xs:\n        a += [x]\n    return a\n",
    "start is the iterated list": "def f(xs):\n    a = xs\n    for x in xs:\n        a += [x]\n    return a\n",
    "list start, then a print": "def f(xs):\n    a = []\n    for x in xs:\n        a += x\n        print(x)\n    return a\n",
    "start shared with the caller, then a print": "def f(acc, xs):\n    a = acc\n    for x in xs:\n"
                                                  "        a += [len(acc)]\n        print(x)\n    return a\n",
    "start is the iterated list, then a print": "def f(xs):\n    a = xs\n    for x in xs:\n        a += [x]\n"
                                                "        print(x)\n    return a\n",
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
    # The co-founder's "regex filter" kept the match in a local read twice (see
    # test_a_regex_match_kept_in_a_local_and_read_twice_is_matched); this one writes both calls out, as the meaning does.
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


def test_a_regex_match_kept_in_a_local_and_read_twice_is_matched():
    # Refused for a while (review item O4), now matched again, as the co-founder had it: a filter with
    # p = re.match(...) and f = re.match(...).group(1). Inlining `m` copies the call into two places, so the
    # claimed meaning calls re.match once more for every item that passes. Nothing the loop evaluates changes
    # state, and the copy in p is only tested, so the two calls give what the loop's one call gives.
    source = REGEX_LOCAL_READ_TWICE
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [match] = loop_shapes.find(function(source), **options)
        assert match["shape"] == "filter" and match["parts"] == {
            "f": "re.match('(\\\\d+)-', x).group(1)", "p": "re.match('(\\\\d+)-', x)"}, match["parts"]
    loop, claimed_by = {"__name__": "fixture"}, {"__name__": "fixture"}
    exec(source, loop)  # our own fixture, not repository code
    exec(rewrite(source, [match]), claimed_by)
    for n in range(4):
        for xs in itertools.product(["12-a", "x-1", "7-", "", "3"], repeat=n):
            assert loop["f"](list(xs)) == claimed_by["f"](list(xs)), xs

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


# Where the contracts for library calls and output statements meet the soundness refusals. The first merge of the
# two branches matched every loop below; each test shows, by running it, that what the match said was wrong, or
# that the reason for refusing it holds.

def run(source, *arguments, **names):
    """Call `f` from `source` (our own fixture), with `names` set in its module namespace first."""
    namespace = {"__name__": "fixture"}
    exec(source, namespace)  # our own fixture, not repository code
    namespace.update(names)
    return namespace["f"](*arguments)


class Counter:
    """Has an `info` method like a logger's, which changes what the loop reads."""

    def __init__(self):
        self.n = 0

    def info(self, *arguments):
        self.n += 1


class Shouting:
    """A stand-in for the json module whose loads is not json.loads."""

    @staticmethod
    def loads(text):
        return text.upper()


PRINT_REBOUND = "def f(xs, print):\n    out = []\n    for x in xs:\n        print(x)\n        out.append(len(x))\n    return out\n"


def test_a_print_that_is_not_the_builtin_is_refused():
    # Rule a: print, like every bare name read as a builtin, goes through the check for names the code rebinds.
    # The match listed print(x) as an effect that changes nothing the loop reads; this print empties each item.
    [reason] = refused(PRINT_REBOUND)
    assert reason == "`print(...)` may not call the builtin: `print` is bound in this function"
    assert run(PRINT_REBOUND, [[1, 2], [3]], list.clear) == [0, 0] != [len(x) for x in [[1, 2], [3]]]
    source = "print = list.clear\n\n" + PRINT_REBOUND.replace("(xs, print)", "(xs)")
    module = ast.parse(source)
    [match] = loop_shapes.find(module.body[1])   # without the module there is no telling
    assert match["effects"] == ["print(x)"]
    assert any("builtins called in the body" in a for a in match["assumptions"])
    reasons = []
    assert loop_shapes.find(module.body[1], module=module, refusals=reasons) == []
    assert reasons[0]["reason"] == "`print(...)` may not call the builtin: `print` is bound in the module"
    assert run(source, [[1, 2], [3]]) == [0, 0]


JSON_BOUND_IN_THE_FUNCTION = {
    "a parameter": ("import json\ndef f(xs, json):\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n"
                    "    return out\n",
                    "`json.loads` may not be the standard-library json.loads: `json` is bound in this function"),
    # The function's own import says which module `json` is here (review item O1).
    "an import inside the function": ("import json\ndef f(xs):\n    import pickle as json\n    out = []\n    for x in xs:\n"
                                      "        out.append(json.loads(x))\n    return out\n",
                                      "`json.loads` is the module function pickle.loads, which is not one of the "
                                      "library functions the recognizer models"),
}


@pytest.mark.parametrize("case", sorted(JSON_BOUND_IN_THE_FUNCTION))
def test_a_contract_call_through_a_name_the_function_binds_is_refused(case):
    # Rule b: m.f(...) gets the contract for m only if m is not bound in the function, whether or not the
    # module's imports are known, unless the function binds it only by importing the module.
    source, why = JSON_BOUND_IN_THE_FUNCTION[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [reason] = refused(source, **options)
        assert reason == why, options
    if case == "a parameter":
        assert run(source, ['"a"'], Shouting) == ['"A"'] != [json.loads(x) for x in ['"a"']]
    else:
        assert run(source, [pickle.dumps(1)]) == [1]
        with pytest.raises(ValueError):   # the claimed meaning, with the standard-library json
            [json.loads(x) for x in [pickle.dumps(1)]]


JSON_MAP = "def f(xs):\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n    return out\n"
# A module that imports json and then binds the name again, or may.
JSON_REBOUND_IN_THE_MODULE = {
    "assigned": ("import json\n\nclass Stripping:\n    @staticmethod\n    def loads(text):\n        return text.strip()\n\n"
                 "json = Stripping()\n\n", "the module binds `json` by more than its import"),
    "global in another function": ("import json\n\ndef configure(module):\n    global json\n    json = module\n\n",
                                   "the module binds `json` by more than its import"),
    "star import": ("import json\nfrom string import *\n\n", "the module's `from ... import *` may bind `json`"),
}


@pytest.mark.parametrize("case", sorted(JSON_REBOUND_IN_THE_MODULE))
def test_a_module_name_the_module_rebinds_is_refused_when_the_module_is_given(case):
    # Rule b: given the module, m gets the contract only if the import module_bindings() records is all that
    # binds m there. Without the module, the match lists that as an assumption.
    head, why = JSON_REBOUND_IN_THE_MODULE[case]
    source = head + JSON_MAP
    module = ast.parse(source)
    reasons = []
    assert loop_shapes.find(module.body[-1], module=module, refusals=reasons) == []
    assert reasons[0]["reason"] == f"`json.loads` may not be the standard-library json.loads: {why}"
    [match] = loop_shapes.find(module.body[-1], bindings(source))
    assert any("module names in contract calls" in a for a in match["assumptions"])
    namespace = {"__name__": "fixture"}
    exec(source, namespace)  # our own fixture, not repository code
    if case == "global in another function":
        namespace["configure"](types.SimpleNamespace(loads=str.strip))
    if case != "star import":   # string's names do not include json; the refusal is for what a star import may bind
        assert namespace["f"]([" 1 "]) == ["1"] != [json.loads(x) for x in [" 1 "]]


# Output statements that read a name the loop sets: as written, the effect reads it as it was before the loop.
OUTPUTS_READING_LOOP_STATE = {   # source, the name, what the loop prints for [1, 2, 3], what the effect said
    "the previous item": ("def f(xs):\n    out = []\n    prev = None\n    for x in xs:\n        print(prev, x)\n"
                          "        prev = x\n        out.append(x)\n    return out\n",
                          "prev", ["None 1", "1 2", "2 3"], ["None 1", "None 2", "None 3"]),
    "the accumulator": ("def f(xs):\n    out = []\n    for x in xs:\n        print(len(out))\n        out.append(x)\n"
                        "    return out\n", "out", ["0", "1", "2"], ["0", "0", "0"]),
    "a local set after it": ("def f(xs):\n    out = []\n    y = 0\n    for x in xs:\n        print(y)\n        y = x * 10\n"
                             "        out.append(y)\n    return out\n", "y", ["0", "10", "20"], ["0", "0", "0"]),
    "a running total": ("def f(xs):\n    t = 0\n    for x in xs:\n        t += x\n        print(t)\n    return t\n",
                        "t", ["1", "3", "6"], ["0", "0", "0"]),
    "the search result, set just before it": ("def f(xs):\n    v = None\n    for x in xs:\n        if x > 1:\n"
                                              "            v = x * 10\n            print(v)\n            break\n"
                                              "    return v\n", "v", ["20"], ["None"]),
}


@pytest.mark.parametrize("case", sorted(OUTPUTS_READING_LOOP_STATE))
def test_an_output_that_reads_loop_state_is_refused(case, capsys):
    # Rule c: the effects list each output as a function of the item, like a part, so an output may read only
    # what a part may read.
    source, name, printed, claimed = OUTPUTS_READING_LOOP_STATE[case]
    [reason] = refused(source)
    assert reason.startswith("the output `") and reason.endswith(
        f"reads `{name}`, which the loop body sets: listed as an effect, it would read `{name}` as it was before the "
        "loop"), reason
    run(source, [1, 2, 3])
    assert capsys.readouterr().out.splitlines() == printed != claimed


LOGGERS_THE_LOOP_SETS = {
    "the loop variable": "def f(logs):\n    out = []\n    for log in logs:\n        log.info('seen')\n        out.append(log.n)\n"
                         "    return out\n",
    "a local": "def f(xs, registry):\n    out = []\n    for x in xs:\n        logger = registry[x]\n        logger.info('seen')\n"
               "        out.append(registry[x].n)\n    return out\n",
}


def test_an_output_called_on_something_the_loop_sets_is_refused():
    # Rule c: the output contract takes log.info(...) to be a logger's, which changes nothing the loop reads.
    # A receiver the loop sets may be anything with an `info` method.
    for case, source in LOGGERS_THE_LOOP_SETS.items():
        [reason] = refused(source)
        assert reason.endswith("which the loop sets: it may not be a logger"), (case, reason)
    assert run(LOGGERS_THE_LOOP_SETS["the loop variable"], [Counter(), Counter()]) == [1, 1]
    assert [log.n for log in [Counter(), Counter()]] == [0, 0]   # the meaning, had info changed nothing
    assert run(LOGGERS_THE_LOOP_SETS["a local"], [7], {7: Counter()}) == [1]


def test_outputs_are_inlined_with_the_locals_set_before_them(capsys):
    # Rule c: an effect says what is written for the item, after inlining, like a part. Before, this one was
    # listed as print('item', y), as if y kept its value from before the loop.
    source = ("def f(xs):\n    out = []\n    y = None\n    for x in xs:\n        y = x + 1\n        print('item', y)\n"
              "        out.append(x)\n    return out\n")
    [match] = loop_shapes.find(function(source))
    assert match["effects"] == ["print('item', x + 1)"] and match["parts"] == {"f": "x"}
    assert run(source, [1, 2]) == [1, 2]
    assert capsys.readouterr().out.splitlines() == ["item 2", "item 3"]


def test_an_output_after_the_return_is_not_listed_as_an_effect(capsys):
    # Rule c: this print never runs. Before, the match listed it as an effect.
    source = ("def f(xs):\n    for x in xs:\n        if x > 1:\n            return x\n            print('found', x)\n"
              "    return None\n")
    assert loop_shapes.find(function(source)) == []
    assert run(source, [1, 2, 3]) == 2 and capsys.readouterr().out == ""


# Keyword and positional arguments that pass code for the call to run, or read loop state.
ARGUMENTS_THAT_RUN_CODE = {
    "a key function": ("def f(xs, rank):\n    out = []\n    for x in xs:\n        out.append(sorted(x, key=rank))\n"
                       "    return out\n", "`key=rank` passes a function the recognizer does not model"),
    "a key lambda": ("def f(xs):\n    out = []\n    for x in xs:\n        out.append(max(x, key=lambda v: -v))\n"
                     "    return out\n", "`key=lambda v: -v` passes a function the recognizer does not model"),
    "a json hook": ("import json\ndef f(xs, hook):\n    out = []\n    for x in xs:\n"
                    "        out.append(json.loads(x, object_hook=hook))\n    return out\n",
                    "`json.loads(x, object_hook=hook)` passes `object_hook=`, which the contract for json.loads "
                    "does not cover"),
    "a json default": ("import json\ndef f(xs, encode):\n    out = []\n    for x in xs:\n"
                       "        out.append(json.dumps(x, default=encode))\n    return out\n",
                       "`json.dumps(x, default=encode)` passes `default=`, which the contract for json.dumps does "
                       "not cover"),
    "a replacement function": ("import re\ndef f(xs, repl):\n    out = []\n    for x in xs:\n"
                               "        out.append(re.sub('a', repl, x))\n    return out\n",
                               "`re.sub('a', repl, x)`: the replacement `repl` may be a function, which runs code "
                               "the contract for re.sub does not describe"),
    "a rebound builtin as the key": ("def f(xs, len):\n    out = []\n    for x in xs:\n"
                                     "        out.append(sorted(x, key=len))\n    return out\n",
                                     "`key=len` may not pass the builtin: `len` is bound in this function"),
    "a keyword that reads loop state": ("import json\ndef f(xs):\n    out = []\n    width = None\n    for x in xs:\n"
                                        "        text = json.dumps(x, indent=width)\n        width = 2\n"
                                        "        out.append(text)\n    return out\n",
                                        "the local `text` reads `width`, which the loop body sets: state carried from "
                                        "one item to the next"),
}


@pytest.mark.parametrize("case", sorted(ARGUMENTS_THAT_RUN_CODE))
def test_arguments_that_run_code_or_read_loop_state_are_refused(case):
    # Rule d: a keyword argument is accepted only where a contract covers it, and its value, like every
    # argument, must pass the purity, carried-state and rebound checks. A function passed to be called (key=,
    # a hook, re.sub's replacement) makes the call run code no contract describes.
    source, why = ARGUMENTS_THAT_RUN_CODE[case]
    [reason] = refused(source, bindings=bindings(source))
    assert reason == why
    flip = itertools.cycle([0, 1, 1, 0]).__next__
    shown = {   # each shows the claimed meaning, or the body as a function of the item, failing
        "a key function": lambda: run(source, [[1, 2], [1, 2]], lambda v: flip()) == [[1, 2], [2, 1]],
        "a key lambda": lambda: run(source, [[1, 2]]) == [1],
        "a json hook": lambda: run(source, ['{"a": 1}'], sorted) == [["a"]] != [json.loads(x) for x in ['{"a": 1}']],
        "a json default": lambda: run(source, [{1}], repr) == ['"{1}"'],
        "a replacement function": lambda: run(source, ["a", "a"], lambda m: str(flip())) == ["0", "1"],
        "a rebound builtin as the key": lambda: run(source, [["bb", "a", "ccc"]], lambda s: -s.__len__())
        == [["ccc", "bb", "a"]] != [sorted(x, key=len) for x in [["bb", "a", "ccc"]]],
        "a keyword that reads loop state": lambda: run(source, [[1], [1]]) == ["[1]", "[\n  1\n]"]
        != [json.dumps(x, indent=None) for x in [[1], [1]]],
    }
    assert shown[case]()
    if case == "a json default":
        with pytest.raises(TypeError):   # the contract: json.dumps of dicts, lists, strings ... and nothing else
            json.dumps({1})


def test_keywords_a_contract_covers_and_builtin_keys_are_still_matched():
    source = ("import json\nimport re\ndef f(xs):\n    out = []\n    for x in xs:\n"
              "        out.append(json.dumps(sorted(x, key=len), indent=2) + re.sub('a', 'b', x[0], count=1))\n"
              "    return out\n")
    [match] = loop_shapes.find(function(source), bindings(source))
    assert match["shape"] == "map" and len(match["contracts"]) == 2
    # A near miss in the base and in fix-loops ("keyword argument"); the co-founder's branch removed it when sorted()
    # came to accept keywords. reverse= takes a plain value, and the match computes its meaning.
    source = "def f(xs):\n    out = []\n    for x in xs:\n        out.append(sorted(x, reverse=True))\n    return out\n"
    [match] = loop_shapes.find(function(source))
    assert match["shape"] == "map" and match["parts"] == {"f": "sorted(x, reverse=True)"}
    for xs in ([], [[2, 1, 3]], [[1], [3, 2], []]):
        assert run(source, xs) == [sorted(x, reverse=True) for x in xs]


def test_a_contract_value_kept_for_an_output_and_the_result_is_refused():
    # Rule e: an output is one more place that reads a local, so the duplicate-evaluation rule counts it. Before,
    # this was matched with f = json.loads(x) and the effect print(d), as if d kept its value from before the loop.
    source = ("import json\ndef f(xs):\n    out = []\n    d = None\n    for x in xs:\n        d = json.loads(x)\n"
              "        print(d)\n        out.append(d)\n    return out\n")
    [reason] = refused(source, bindings=bindings(source))
    assert reason == ("the local `d` is read in 2 places: inlining would evaluate `json.loads(x)` 2 times where the "
                      "loop evaluates it once")

    class CountingJson:
        def __init__(self):
            self.calls = 0

        def loads(self, text):
            self.calls += 1
            return json.loads(text)

    in_the_loop, inlined = CountingJson(), CountingJson()
    assert run(source, ["1", "[2]"], json=in_the_loop, print=lambda *a: None) == [1, [2]]
    assert [(print(inlined.loads(x)), inlined.loads(x))[1] for x in ["1", "[2]"]] == [1, [2]]
    assert (in_the_loop.calls, inlined.calls) == (2, 4)


READ_AFTER_A_CONTRACT_OR_OUTPUT_LOOP = {
    "a contract value": ("import json\ndef f(xs):\n    out = []\n    for x in xs:\n        d = json.loads(x)\n"
                         "        out.append(d)\n    return out, d\n"),
    "the item, after a printing loop": ("def f(xs):\n    out = []\n    for x in xs:\n        print(x)\n        out.append(x)\n"
                                        "    print('last', x)\n    return out\n"),
}


@pytest.mark.parametrize("case", sorted(READ_AFTER_A_CONTRACT_OR_OUTPUT_LOOP))
def test_names_read_after_a_loop_with_contracts_or_outputs_are_refused(case):
    # Rule e: the liveness rule applies to loops with contracts and outputs as to any other.
    source = READ_AFTER_A_CONTRACT_OR_OUTPUT_LOOP[case]
    [reason] = refused(source, bindings=bindings(source))
    assert "may be read after it" in reason, reason


CONTRACT_BUILTINS_WITH_OTHER_ARGUMENTS = {
    "type with three arguments": ("type(x, (), {})", "`type(x, (), {})` passes 3 arguments: the contract for type covers 1 "
                                  "(with three, type creates a new class on every call)"),
    "getattr with one argument": ("getattr(x)", "`getattr(x)` passes 1 argument: the contract for getattr covers 2 or 3"),
    "hasattr with three arguments": ("hasattr(x, 'real', 1)", "`hasattr(x, 'real', 1)` passes 3 arguments: the contract "
                                     "for hasattr covers 2"),
}


@pytest.mark.parametrize("case", sorted(CONTRACT_BUILTINS_WITH_OTHER_ARGUMENTS))
def test_contract_builtins_are_matched_only_with_the_arguments_their_contracts_describe(case):
    # Rule f: the contracts for getattr, hasattr and type describe two or three, two, and one argument.
    call, why = CONTRACT_BUILTINS_WITH_OTHER_ARGUMENTS[case]
    source = f"def f(xs):\n    out = []\n    for x in xs:\n        out.append({call})\n    return out\n"
    [reason] = refused(source)
    assert reason == why
    if case == "type with three arguments":   # "type returns a value's class": here each call makes a new one
        assert run(source, ["C"]) != [type(x, (), {}) for x in ["C"]]
    else:
        with pytest.raises(TypeError):
            run(source, [1])
    [match] = loop_shapes.find(function(source.replace(call, "type(x)")))
    assert match["contracts"] == ["type returns a value's class"]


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


def test_two_copies_of_a_list_compare_where_the_loop_compares_one_list_with_itself():
    namespace = {}
    exec(DUPLICATED_LOCALS["two copies compared with each other"], namespace)  # our own fixture
    assert namespace["f"](["nan"]) == ["nan"]   # one list: equal to itself, item by item, by identity
    assert [x for x in ["nan"] if [float(x)] == [float(x)]] == []   # the inlined test builds two


@pytest.mark.parametrize("case", sorted(DUPLICATES_THAT_AGREE))
def test_a_local_read_in_several_places_is_inlined_when_its_copies_agree(case):
    source, said = DUPLICATES_THAT_AGREE[case]
    [match] = loop_shapes.find(function(source))
    namespace, claimed_by = {}, {"functools": functools}
    exec(source, namespace)  # our own fixture, not repository code
    exec(rewrite(source, [match]), claimed_by)
    for n in range(4):
        for xs in itertools.product((-2, -1, 0, 1, 2, 3), repeat=n):
            assert namespace["f"](list(xs)) == claimed_by["f"](list(xs)) == said(list(xs)), (case, xs)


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


# Expressions whose evaluation may change state though every listed assumption holds: a subscript read, `%`
# formatting by key and a format field `{0[b]}` insert a missing key into the defaultdict `table`; list(),
# sorted(), sum(), any(), max() of one argument, `in` and join (also called unbound: `str.join(sep, it)`,
# `bytes.join(b'', it)`) use up an iterator, the items of the "iterators", "strings" and "bytes" inputs.
EFFECTS = {
    "ints": {"exprs": ["table[x]", "len(table)", "table[x] + x", "'%(a)s' % table", "'{0[b]}'.format(table)"],
             "conds": ["x in table", "table[x] > 0", "len(table) > 1"], "keys": ["table[x]", "len(table)"]},
    "iterators": {"exprs": ["sum(x)", "len(list(x))", "sorted(x)", "max(x, default=0)", "len(table)", "table[x]", "1 in x"],
                  "conds": ["1 in x", "any(x)", "not list(x)", "sum(x) > 1", "x in table", "len(table) > 1"],
                  "keys": ["sum(x)", "len(list(x))", "table[x]", "len(table)", "x"]},
    "strings": {"exprs": ["str.join(',', x)", "len(str.join('', x))", "str.join('-', x) + 'a'", "str.join('', x) * 2",
                          "[str.join(' ', x)]", "''.join(x)", "sorted(x)", "len(list(x))", "max(x, default='')",
                          "len(table)", "table[x]", "'a' in x"],
                "conds": ["'a' in x", "any(x)", "not list(x)", "str.join('', x) == 'a'", "str.join('', x)", "x in table",
                          "len(table) > 1"],
                "keys": ["str.join('', x)", "str.join(',', x)", "len(list(x))", "table[x]", "len(table)", "x"]},
    "bytes": {"exprs": ["bytes.join(b',', x)", "len(bytes.join(b'', x))", "bytes.join(b'-', x) + b'a'",
                        "bytes.join(b'', x) * 2", "[bytes.join(b' ', x)]", "b''.join(x)", "sorted(x)", "len(list(x))",
                        "max(x, default=b'')", "len(table)", "table[x]", "b'a' in x"],
              "conds": ["b'a' in x", "any(x)", "not list(x)", "bytes.join(b'', x) == b'a'", "bytes.join(b'', x)",
                        "x in table", "len(table) > 1"],
              "keys": ["bytes.join(b'', x)", "bytes.join(b',', x)", "len(list(x))", "table[x]", "len(table)", "x"]},
}
ITERATOR_KINDS = ("iterators", "strings", "bytes")   # inputs whose items are iterators


def generated_loops(seed, count, contracts=False, effects=None):
    """Small functions with one loop of a target shape, plus names carried between items, locals, `continue`
    guards, defaults and reads after the loop: the cases the recognizer has to refuse or get right.

    With `contracts`, the module imports json, the expressions also call json.dumps, len and string methods,
    and the body also has print and logger.info statements, in the body or in its last `if`. With `effects` (a
    key of EFFECTS), the function also takes a defaultdict `table`, and the expressions include EFFECTS[effects],
    for items of that kind (for iterators, in place of those that need numbers).
    """
    rng = random.Random(seed)
    exprs = ["x", "x + 1", "prev", "total + x", "abs(x)", "x * 2", "k", "y + 1", "3", "z - x", "-x", "len(str(x))"]
    conds = ["x == prev", "x < 0", "y > 1", "z == 0", "x % 2 == 0", "total > 3", "x > k", "not x"]
    if effects in ITERATOR_KINDS:
        exprs, conds = EFFECTS[effects]["exprs"] + ["prev", "k", "y", "3"], EFFECTS[effects]["conds"] + ["y > 1", "z == 0"]
    elif effects:
        exprs, conds = exprs + EFFECTS[effects]["exprs"], conds + EFFECTS[effects]["conds"]
    if contracts:
        exprs += ["json.dumps(x)", "len(json.dumps([x, k]))", "str(x).zfill(3)", "json.dumps(y)", "str(prev).strip()"]
        conds += ["json.dumps(x) == '1'", "str(x).startswith('-')", "len(json.dumps(z)) > 1"]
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
        if contracts:
            outputs = [f"print({rng.choice(exprs)})", f"logger.info('%s', {rng.choice(exprs)})"]
            for _ in range(rng.choice([0, 1, 1, 2])):
                body.insert(rng.randint(0, len(body)), rng.choice(outputs))
            if last.startswith("if ") and rng.random() < 0.4:   # first in the `if`, or after its first statement
                parts = last.split("\n")
                parts.insert(rng.choice([1, 2]), "    " + rng.choice(outputs))
                last = "\n".join(parts)
        lines = rng.sample(["prev = 0", "total = 0", "y = 1", "k = 2", "z = 5"], rng.randint(0, 3))
        lines += [before.format(start=rng.choice(["()", "[]"])), "for x in xs:"] if before else ["for x in xs:"]
        lines += ["    " + line for statement in body + [last] for line in statement.split("\n")]
        if rng.random() < 0.3 and not after.startswith("return T") and not after.startswith("return F"):
            lines.append(f"q = {rng.choice(['x', 'y', 'total', '0'])}")
            after = after.replace("return {d}", "return {d}, q") if "{d}" in after else after + ", q"
        lines.append(after.format(d=rng.choice(["None", "-1", "x", "y", "k"])))
        yield (("import json\n\n" if contracts else "") + ("def f(xs, table):\n" if effects else "def f(xs):\n")
               + "".join("    " + line + "\n" for line in lines))


def meaning(match, record=False):
    """Python statements that set the match's accumulators to what its theorem says they hold after the loop,
    or, for a search, return what it says the loop returns; with `record`, appended to `_returned` first, since
    the claim is about what calling the function returns."""
    p = {key: f"({value})" for key, value in match["parts"].items()}
    xs, x, r, shape, old = match["iterates"], match["item"], match["result"], match["shape"], match["existing_accumulator"]
    b = "_builtins."   # rewrite() imports the builtins module: the function may rebind list, sum ...
    kept = f"[{x} for {x} in {xs} if {p['p']}]" if "p" in p else f"{b}list({xs})"   # the items that take part
    before = f"{b}list({r}) + " if old else ""
    if shape in ("search", "any", "all"):
        found = f"_r = {b}next((({p.get('f')},) for {x} in {xs} if {p.get('p')}), None)\nif _r is not None:\n"
        given = {"search": found + (f"    {r} = _r[0]" if r else f"    return _r[0]\nreturn {p.get('d')}"),
                 "any": f"return {b}any({p.get('p')} for {x} in {xs})",
                 "all": f"return {b}all({p.get('p')} for {x} in {xs})"}[shape]
        return re.sub(r"(?m)^( *)return (.*)$", r"\1_returned.append(\2)\n\1return _returned[-1]", given) if record and not r \
            else given
    if shape == "dedup":
        out, seen = match["accumulators"]
        return f"{out}, {seen} = _first_by_key({b}list({xs}), lambda {x}: {p['k']}), {{{p['k']} for {x} in {xs}}}"
    return f"{r} = " + {
        "map": f"{before}[{p.get('f')} for {x} in {xs}]",
        "filter": f"{before}[{p.get('f')} for {x} in {xs} if {p.get('p')}]",
        "flat": f"{before}[_y for {x} in {kept} for _y in {p.get('g')}]",
        "count": f"{b}sum(1 for {x} in {xs} if {p.get('p')})",
        "sum": f"functools.reduce(lambda _t, {x}: _t + {p.get('f')}, {xs}, 0)",
        "fold": f"functools.reduce(lambda {r}, {x}: {p.get('g')}, {kept}, {r if old else p.get('init')})",
        "dict": f"{{**({r} if {old} else {{}}), **{{{p.get('k')}: {p.get('v')} for {x} in {kept}}}}}",
        "set": f"{b}set({r} if {old} else ()) | {{{p.get('f')} for {x} in {kept}}}",
        "group": f"_grouped_onto({r} if {old} else {{}}, [({p.get('k')}, {p.get('v')}) for {x} in {kept}])",
    }[shape]


def _grouped_onto(start, pairs):
    """What a group-by loop leaves: the lists `start` holds, extended by each value under its key, in order."""
    out = {key: list(values) for key, values in start.items()}
    for key, value in pairs:
        out.setdefault(key, []).append(value)
    return out


def holding(module, line):
    """The statement list that holds the loop on `line`, wherever it stands, and the loop's index in it."""
    for node in ast.walk(module):
        for field in ("body", "orelse", "finalbody"):
            block = getattr(node, field, None)
            for index, statement in enumerate(block if isinstance(block, list) else []):
                if isinstance(statement, (ast.For, ast.While)) and statement.lineno == line:
                    return block, index
    raise LookupError(line)


def real(statement, bound):
    """`statement` (part of a claim) with each builtin it calls or passes as `key=`, each other builtin name the
    function does not bind (`bound`), and each contract module it calls through read from the builtins module or
    imported: the claim says they are those, whatever the function or the module binds to the name."""
    calls = [n for n in ast.walk(statement) if isinstance(n, ast.Call)]
    called = {id(c.func) for c in calls} | {id(k.value) for c in calls for k in c.keywords if k.arg == "key"}
    heads = set()
    for c in calls:
        head = c.func
        while isinstance(head, ast.Attribute):
            head = head.value
        heads.add(id(head) if head is not c.func else None)

    class Real(ast.NodeTransformer):
        def visit_Name(self, node):
            if not isinstance(node.ctx, ast.Load):
                return node
            if id(node) in heads and node.id in {module.split(".")[0] for module, _ in loop_shapes.VALUE_CONTRACTS}:
                return ast.copy_location(ast.parse(f"_importlib.import_module({node.id!r})", mode="eval").body, node)
            if hasattr(builtins, node.id) and (node.id not in bound or id(node) in called):
                return ast.copy_location(ast.Attribute(ast.Name("_builtins", ast.Load()), node.id, ast.Load()), node)
            return node
    return Real().visit(statement)


def rewrite(source, matches, record=False):
    """`source` with the matched loop replaced by what the theorems of its matches (two for a split loop) say
    it computes, with the builtins and contract modules the claims name taken as the real ones (real)."""
    module = ast.parse(source)
    line = matches[0]["line"]
    function = max((n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.lineno < line <= n.end_lineno),
                   key=lambda n: n.lineno)
    bound = {a.arg for a in ast.walk(function.args) if isinstance(a, ast.arg)} | {
        n.id for n in ast.walk(function) if isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load)} | {
        (a.asname or a.name).split(".")[0] for n in ast.walk(function) if isinstance(n, (ast.Import, ast.ImportFrom))
        for a in n.names} | {n.name for n in ast.walk(function) if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                             and n is not function}
    block, index = holding(module, line)
    block[index:index + 1] = [real(s, bound) for match in matches for s in ast.parse(meaning(match, record)).body]
    module.body[:0] = ast.parse("import builtins as _builtins\nimport importlib as _importlib").body
    return ast.unparse(ast.fix_missing_locations(module))


def said(source, match):
    """`source` with the matched loop and what follows it replaced by code that returns, for every item, the
    arguments each listed effect says is written for it: the effects as functions of the item."""
    module = ast.parse(source)
    function = next(n for n in module.body if isinstance(n, ast.FunctionDef) and n.lineno < match["line"] <= n.end_lineno)
    loop = next(n for n in function.body if isinstance(n, (ast.For, ast.While)) and n.lineno == match["line"])
    lines = ["_said = []", f"for {match['item']} in {match['iterates']}:", "    pass"]
    for effect in match["effects"]:
        arguments = "".join(ast.unparse(a) + ", " for a in ast.parse(effect, mode="eval").body.args)
        lines += ["    try:", f"        _said.append(({match['item']}, ({arguments})))", "    except Exception:",
                  "        pass"]
    function.body[function.body.index(loop):] = ast.parse("\n".join(lines + ["return _said"])).body
    return ast.unparse(module)


class Tracked(list):
    """A list that notes each item its iterator gives out, so a test can tell which item a line was written for."""

    def __init__(self, items, given):
        super().__init__(items)
        self.given = given

    def __iter__(self):
        for item in super().__iter__():
            self.given.append(item)
            yield item


def recorder(given, written):
    """A stand-in for print and logger.info that notes each call's arguments with the item the loop is on."""
    return lambda *arguments: written.append((given[-1], arguments))


def tracked(f, given):
    """`f` called on a Tracked copy of its argument, which notes each item given out in `given`."""
    return lambda items: f(Tracked(items, given))


def outcome(f, xs):
    try:
        return "returns", f(list(xs))
    except Exception as error:  # noqa: BLE001 (the comparison needs the kind of failure)
        return "raises", type(error).__name__


def test_every_match_in_generated_loops_computes_what_its_theorem_says():
    # A self-check of the recognizer: replace each matched loop by the comprehension, sum, reduce, next, any
    # or all that its theorem names, and run both on small inputs. Before the soundness fixes this found
    # false matches (carried state, defaults and reads after the loop, in-place folds); now it finds none.
    # The second batch adds library calls and output statements: there each line the loop writes must also
    # be what one of the listed effects says is written for the item the loop is on.
    inputs = [xs for n in range(4) for xs in itertools.product((-1, 0, 1, 2, 3), repeat=n)]
    matched, contracts, effects = {"plain": 0, "with contracts": 0}, 0, 0
    batches = [("plain", source, {}) for source in generated_loops(seed=7, count=600)]
    for i, source in enumerate(generated_loops(seed=11, count=900, contracts=True)):
        batches.append(("with contracts", source, [{}, {"bindings": bindings(source)}, {"module": ast.parse(source)}][i % 3]))
    for batch, source, options in batches:
        by_line = {}
        for match in loop_shapes.find(function(source), **options):
            by_line.setdefault(match["line"], []).append(match)   # a split loop has two matches on its line
        for matches in by_line.values():
            match = matches[0]
            matched[batch] += 1
            contracts += bool(match["contracts"])
            effects += bool(match["effects"])
            loop, claimed_by, effect = {}, {"functools": functools}, {}
            exec(source, loop)  # our own generated code, not repository code
            exec(rewrite(source, matches), claimed_by)
            exec(said(source, match), effect)
            for xs in inputs:
                given, written = [], []
                loop["print"] = recorder(given, written)
                loop["logger"] = types.SimpleNamespace(info=loop["print"])
                expected = outcome(tracked(loop["f"], given), xs)
                if expected[0] == "returns":   # the theorems assume the body raises no exception
                    assert outcome(claimed_by["f"], xs) == expected, (source, match["parts"], xs)
                    claimed = effect["f"](list(xs))
                    assert all(line in claimed for line in written), (source, match["effects"], xs, written)
    assert matched["plain"] >= 200 and matched["with contracts"] >= 300, matched
    assert contracts >= 100 and effects >= 200, (contracts, effects)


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
    # The co-founder's "flat:lets" read `a` in both appends (`b = a + 1`); it is now refused as a duplicated local
    # (DUPLICATED_LOCALS). Here each local is read once.
    "flat:lets": ("def f(xs):\n    out = []\n    for x in xs:\n        a = x * 2\n        out.append(a)\n        b = x + 1\n"
                  "        out.append(b)\n    return out\n",
                  lambda xs: [y for x in xs for y in (2 * x, x + 1)]),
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


# The co-founder's dict, set, group-by, while, multi-accumulator and existing-accumulator shapes, each with a
# hole the gate now closes: the source, a fragment of the reason, an input, what the loop gives on it, and
# what the match before the fix claimed it gives (None where the claim was about another name, or the input
# cannot be run).
SHAPE_HOLES = {
    # 1. A running total as the value: matched as a dict build with v = `t + x`.
    "running total as a dict value": (
        "def f(xs):\n    d = {}\n    t = 0\n    for x in xs:\n        t = t + x\n        d[x] = t\n    return d\n",
        "reads `t`, the loop's other accumulator, which the loop body sets: state carried from one item to the next",
        ([1, 2, 3],), {1: 1, 2: 3, 3: 6}, {1: 1, 2: 2, 3: 3}),
    # 2. A counter carried between items as the key: matched as a group-by with k = `(n + 1) % 2`.
    "group-by key from a carried counter": (
        "def f(xs):\n    g = {}\n    n = 0\n    for x in xs:\n        n = n + 1\n        g.setdefault(n % 2, []).append(x)\n"
        "    return g\n",
        "reads `n`, the loop's other accumulator, which the loop body sets: state carried from one item to the next",
        ([1, 2, 3],), {1: [1, 3], 0: [2]}, {1: [1, 2, 3]}),
    # 3. A set build whose loop variable is read after the loop: the theorem says nothing about x.
    "set build with the loop variable read after the loop": (
        "def f(xs):\n    s = set()\n    for x in xs:\n        s.add(x)\n    return s, x\n",
        "`x` is set by the loop and may be read after it", ([1, 2],), ({1, 2}, 2), None),
    # 4. Carried state survives the while lowering: matched as a map with f = `prev + xs_item`.
    "running state in a while loop": (
        "def f(xs):\n    out = []\n    prev = 0\n    i = 0\n    while i < len(xs):\n        prev = prev + xs[i]\n"
        "        out.append(prev)\n        i += 1\n    return out\n",
        "reads `prev`, the loop's other accumulator, which the loop body sets: state carried from one item to the next",
        ([1, 2, 3],), [1, 3, 6], [1, 2, 3]),
    # 5. A bound that is not an int: the loop runs three times, range(2.5) raises TypeError.
    "float bound of a while loop": (
        "def f():\n    t = 0\n    i = 0\n    while i < 2.5:\n        t = t + i\n        i += 1\n    return t\n",
        "the bound `2.5` is not an int", (), 3, "TypeError"),
    # 7. The second accumulator reads the first: matched as a fold of b with g = `b + (a + x)`.
    "second accumulator reads the first": (
        "def f(xs):\n    a = 0\n    b = 0\n    for x in xs:\n        a = a + x\n        b = b + a\n    return b\n",
        "the part g of `b` reads `a`, the loop's other accumulator", ([1, 2, 3],), 10, 6),
    # 8. A flat map with a carried previous item: matched with g = `[prev] + [x]`.
    "flat map with a carried previous item": (
        "def f(xs):\n    out = []\n    prev = 0\n    for x in xs:\n        out.append(prev)\n        out.append(x)\n"
        "        prev = x\n    return out\n",
        "the part g reads `prev`, which the loop body sets: state carried from one item to the next",
        ([1, 2, 3],), [0, 1, 1, 2, 2, 3], [0, 1, 0, 2, 0, 3]),
    # Found while making the checks central. A second accumulator that reads the first's list.
    "count of a list the loop builds": (
        "def f(xs):\n    out = []\n    c = 0\n    for x in xs:\n        out.append(x)\n        c = c + len(out)\n"
        "    return c\n",
        "the part g of `c` reads `out`, the loop's other accumulator", ([1, 2, 3],), 6, 0),
    # One local read by both writes of a split loop: each claimed part evaluated list(x) once more.
    "a local read by both writes of a split loop": (
        "def f(xs):\n    a = []\n    b = []\n    for x in xs:\n        y = list(x)\n        a.append(y)\n        b.append(y)\n"
        "    return b\n",
        "the local `y` is read in 2 places", ([iter([1])],), [[1]], [[]]),
    # Two updates merged into one fold step that reads the first twice: `s = (s + list(x)) + (s + list(x))`.
    "a chained update reading the step before it twice": (
        "def f(xs):\n    s = []\n    for x in xs:\n        s = s + list(x)\n        s = s + s\n    return s\n",
        "would evaluate `s + list(x)` 2 times", ([iter([1])],), [1, 1], [1]),
    # The existing list is the iterable: the loop iterates the items it appends (matched as an existing filter).
    "an existing list that is the iterable": (
        "def f(xs):\n    out = xs\n    for x in xs:\n        if x > 100:\n            out.append(x - 50)\n    return out\n",
        "`out` is `xs` before the loop, which the loop iterates", ([200],), [200, 150, 100], [200, 150]),
    # A plain alias of an existing accumulator, read by the body.
    "an existing list the body reads through another name": (
        "def f(acc, xs):\n    alias = acc\n    for x in xs:\n        acc.append(len(alias))\n    return acc\n",
        "`acc` may be the same object as `alias`", ([9], [1, 2]), [9, 1, 2], [9, 1, 1]),
    # A group-by dict that holds one list under two keys: appending under one key changes the other.
    "an existing group-by with one list under two keys": (
        "def f(xs):\n    shared = []\n    g = {0: shared, 1: shared}\n    for x in xs:\n"
        "        g.setdefault(x % 2, []).append(x)\n    return g\n",
        "holds `shared` under two keys", ([1, 2],), {0: [1, 2], 1: [1, 2]}, {0: [2], 1: [1]}),
    # A fold in place on a parameter: matched as an existing fold; `acc += [x]` changes the caller's list.
    "an in-place fold on a parameter": (
        "def f(acc, xs):\n    for x in xs:\n        acc += [x]\n    return acc\n",
        "may change its starting value `acc` in place", ([], [1]), [1], None),
    # `set` is a parameter: `set()` need not be an empty set (matched as a set build of exactly the items).
    "a rebound set() as the empty set": (
        "def f(xs, set):\n    s = set()\n    for x in xs:\n        s.add(x)\n    return s\n",
        "`set()` may not call the builtin: `set` is bound in this function", ([1], lambda: {9}), {9, 1}, {1}),
    # A loop variable declared global: code outside the function may read the last item.
    "a global loop variable": (
        "def f(xs):\n    global last\n    out = []\n    for last in xs:\n        out.append(last)\n    return out\n",
        "`last` is set by the loop and declared global or nonlocal", ([1, 2],), [1, 2], None),
    # An "existing" fold on a local that nothing sets before the loop: the claimed start is no value at all.
    "an existing fold on a local set only after the loop": (
        "def f(xs):\n    for x in xs:\n        t = t + x\n    t = 0\n    return t\n",
        "`t` is a local that nothing sets before the loop", ([],), 0, None),
}


@pytest.mark.parametrize("case", sorted(SHAPE_HOLES))
def test_holes_in_the_newer_shapes_are_refused_by_the_gate(case):
    source, fragment, arguments, loop_gives, claimed_before = SHAPE_HOLES[case]
    [reason] = refused(source, module=ast.parse(source))
    assert fragment in reason, reason
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"](*arguments) == loop_gives
    if claimed_before is not None:
        assert loop_gives != claimed_before


def test_a_continue_branch_that_skips_a_later_write_is_not_folded_into_one_write():
    # Before the fix `else: continue` counted as a silent branch wherever it stood, and this loop was matched as
    # a flat map with g = `list([x] if x > 0 else []) + [-x]`: the later append was claimed for skipped items too.
    source = ("def f(xs):\n    out = []\n    for x in xs:\n        if x > 0:\n            out.append(x)\n"
              "        else:\n            continue\n        out.append(-x)\n    return out\n")
    assert loop_shapes.find(function(source)) == []
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    xs = [1, -2, 3]
    assert namespace["f"](xs) == [1, -1, 3, -3] != [y for x in xs for y in ([x] if x > 0 else []) + [-x]]
    # As the body's last statement, `continue` skips nothing: there it is still a silent branch.
    last = source.replace("        out.append(-x)\n", "").replace("    for x in xs:\n", "    for x in xs:\n        out.append(-x)\n")
    [match] = loop_shapes.find(function(last))
    assert match["shape"] == "flat" and match["parts"]["g"] == "[-x] + list([x] if x > 0 else [])"


def test_a_dedup_that_appends_a_carried_counter_is_not_matched():
    # A dedup appends the item it keys on. This loop appends a counter the body carries from one item to the
    # next; no shape claims it, so find() makes no claim (and records no refusal: no shape fits).
    source = ("def f(xs):\n    seen = set()\n    out = []\n    n = 0\n    for x in xs:\n        n = n + 1\n"
              "        if x not in seen:\n            seen.add(x)\n            out.append(n)\n    return out\n")
    refusals = []
    assert loop_shapes.find(function(source), refusals=refusals) == [] and refusals == []
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"]([5, 5, 6]) == [1, 3] != _first_by_key([5, 5, 6], lambda x: x)


def test_a_position_indexed_while_loop_assumes_its_list_is_a_sequence():
    # Hole 6: `xs[i]` became the item of `for xs_item in xs`. On a dict the loop reads the values and iterating
    # gives the keys; the match now lists the assumption that fails there.
    source = ("def f(xs):\n    out = []\n    i = 0\n    while i < len(xs):\n        out.append(xs[i])\n        i += 1\n"
              "    return out\n")
    [match] = loop_shapes.find(function(source))
    assert match["parts"] == {"f": "xs_item"}
    assert loop_shapes.ASSUMPTIONS["sequence"] in match["assumptions"]
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"]({0: "a", 1: "b", 2: "c"}) == ["a", "b", "c"] != list({0: "a", 1: "b", 2: "c"})
    # Where xs is visibly a dict, xs[i] looks up a key: the loop keeps its counter and claims what it does.
    keyed = source.replace("    out = []\n", "    xs = dict(enumerate(xs))\n    out = []\n")
    [match] = loop_shapes.find(function(keyed))
    assert (match["iterates"], match["item"], match["parts"]) == ("range(len(xs))", "i", {"f": "xs[i]"})
    assert loop_shapes.ASSUMPTIONS["sequence"] not in match["assumptions"]
    assert match["lowered_from_while"] == ["TruthQuotient." + loop_shapes.WHILE_THEOREMS["range"]]


def test_a_while_loop_in_another_loop_is_lowered_unless_its_counter_is_read_in_the_next_pass():
    source = ("def f(rows):\n    total = 0\n    for row in rows:\n        out = []\n        i = 0\n"
              "        while i < len(row):\n            out.append(row[i] * 2)\n            i += 1\n"
              "        total += len(out)\n    return total\n")
    [match] = loop_shapes.find(function(source))   # its own test reads i only after `i = 0` set it again
    assert (match["shape"], match["iterates"], match["parts"]) == ("map", "row", {"f": "row_item * 2"})
    [reason] = refused(source.replace("        out = []\n", "        print(i)\n        out = []\n"))
    assert "`i` is set by the loop and may be read after it" in reason, reason


def test_a_while_bound_held_by_a_name_is_assumed_to_be_an_int():
    source = "def f(n):\n    t = 0\n    i = 0\n    while i < n:\n        t = t + i\n        i += 1\n    return t\n"
    [match] = loop_shapes.find(function(source))
    assert loop_shapes.ASSUMPTIONS["int_bound"] in match["assumptions"]
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"](2.5) == 3   # three passes, where range(2.5) raises TypeError
    for constant in ("3", "len(xs)"):
        [match] = loop_shapes.find(function(source.replace("(n)", "(xs)").replace("i < n", f"i < {constant}")))
        assert loop_shapes.ASSUMPTIONS["int_bound"] not in match["assumptions"]


def test_an_existing_accumulator_that_may_alias_what_the_body_reads_lists_the_assumption():
    # Nothing shows whether `out` and `other` are one object: the match says it assumes they are not.
    source = "def f(out, other, xs):\n    for x in xs:\n        out.append(len(other))\n    return out\n"
    [match] = loop_shapes.find(function(source))
    assert loop_shapes.ASSUMPTIONS["alias"] in match["assumptions"]
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    shared = []
    assert namespace["f"](shared, shared, [1, 2]) == [0, 1] != [] + [len(shared[:0]) for _ in [1, 2]]
    pair = "def f(a, b, xs):\n    for x in xs:\n        a.append(x)\n        b.add(x)\n    return a, b\n"
    matches = loop_shapes.find(function(pair))
    assert len(matches) == 2 and all(loop_shapes.ASSUMPTIONS["pair_alias"] in m["assumptions"] for m in matches)
    group = "def f(g, xs):\n    for x in xs:\n        g.setdefault(x % 2, []).append(x)\n    return g\n"
    [match] = loop_shapes.find(function(group))
    assert loop_shapes.ASSUMPTIONS["group_lists"] in match["assumptions"]
    # A fresh start needs no such assumption.
    fresh = "def f(xs):\n    out = [0]\n    for x in xs:\n        out.append(x)\n    return out\n"
    [match] = loop_shapes.find(function(fresh))
    assert match["existing_accumulator"] and loop_shapes.ASSUMPTIONS["alias"] not in match["assumptions"]


def test_a_call_named_dict_on_another_object_is_not_an_empty_dict():
    # Before the fix `m.dict()` counted as `{}`: the match claimed the dict holds exactly the loop's keys.
    source = "def f(m, xs):\n    d = m.dict()\n    for x in xs:\n        d[x] = x\n    return d\n"
    [match] = loop_shapes.find(function(source))
    assert match["existing_accumulator"] and loop_shapes.ASSUMPTIONS["alias"] in match["assumptions"]
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"](types.SimpleNamespace(dict=lambda: {5: 5}), [1]) == {5: 5, 1: 1}


DEFAULTDICT_STARTS = {   # source, what find() is given, the reason fragment (None: matched, with the assumption)
    "imports not given": ("def f(xs):\n    g = defaultdict(list)\n    for x in xs:\n        g[x % 2].append(x)\n"
                          "    return g\n", "source only", None),
    "bound in the function": ("def f(xs, defaultdict):\n    g = defaultdict(list)\n    for x in xs:\n"
                              "        g[x % 2].append(x)\n    return g\n", "source only", "bound in this function"),
    "imported from elsewhere": ("from mylib import defaultdict\n\ndef f(xs):\n    g = defaultdict(list)\n"
                                "    for x in xs:\n        g[x % 2].append(x)\n    return g\n", "module",
                                "do not bind it to collections.defaultdict"),
    "list rebound": ("from collections import defaultdict\n\ndef f(xs, list):\n    g = defaultdict(list)\n"
                     "    for x in xs:\n        g[x % 2].append(x)\n    return g\n", "module", "may not pass the builtin"),
    "collections rebound": ("import collections\n\ndef f(xs):\n    collections = make()\n    g = collections.defaultdict(list)\n"
                            "    for x in xs:\n        g[x % 2].append(x)\n    return g\n", "module", "bound in this function"),
}


@pytest.mark.parametrize("case", sorted(DEFAULTDICT_STARTS))
def test_a_defaultdict_start_must_be_collections_defaultdict(case):
    source, given, fragment = DEFAULTDICT_STARTS[case]
    options = {"module": ast.parse(source)} if given == "module" else {}
    if fragment is None:
        [match] = loop_shapes.find(function(source), **options)
        assert loop_shapes.ASSUMPTIONS["defaultdict"] in match["assumptions"]
    else:
        [reason] = refused(source, **options)
        assert fragment in reason, reason


def test_every_match_comes_through_the_gate(monkeypatch):
    # The checks sit in one place: patch the gate and every match, of every fixture, must carry its mark.
    gate = loop_shapes._gate

    def marked(*arguments):
        return [dict(match, gated=True) for match in gate(*arguments)]
    monkeypatch.setattr(loop_shapes, "_gate", marked)
    tables = [FIXTURES, DICT_FIXTURES, WHILE_FIXTURES, MULTI_FIXTURES, EXISTING_FIXTURES, CONTRACT_FIXTURES]
    sources = [entry[0] for table in tables for entry in table.values()]
    matches = [m for source in sources for m in loop_shapes.find(function(source), bindings(source))]
    assert len(matches) >= len(sources) and all(m.get("gated") for m in matches)


FAMILIES = {  # before the loop, the loop's writes, what the function returns, the value passed as `acc` (if any)
    "dict": (["d = {}"], ["d[{k}] = {e}"], "d", None),
    "dict guarded": (["d = dict()"], ["if {c}:\n    d[{k}] = {e}"], "d", None),
    "set": (["s = set()"], ["s.add({e})"], "s", None),
    "group": (["g = {}"], ["g.setdefault({k}, []).append({e})"], "g", None),
    "group defaultdict": (["g = defaultdict(list)"], ["g[{k}].append({e})"], "dict(g)", None),
    "group guard": (["g = {}"], ["if {k} not in g:\n    g[{k}] = []", "g[{k}].append({e})"], "g", None),
    "dedup": (["seen = set()", "out = []"], ["if {k} not in seen:\n    seen.add({k})\n    out.append(x)"],
              "out, seen", None),
    "dedup continue": (["out = []", "seen = set()"], ["if {k} in seen:\n    continue", "seen.add({k})", "out.append(x)"],
                       "out, seen", None),
    "flat": (["out = []"], ["out.append({e})", "if {c}:\n    out.append({e})"], "out", None),
    "branches": (["out = []"], ["if {c}:\n    out.append({e})\nelif {c}:\n    {silent}\nelse:\n    out.append({e})"],
                 "out", None),
    "branch updates": (["t = 0"], ["if {c}:\n    t = t + {e}\nelif {c}:\n    {silent}\nelse:\n    t = t * 2"], "t", None),
    "chained updates": (["s = 1"], ["s += {e}", "s = s * 2"], "s", None),
    "two accumulators": (["a = []", "b = 0"], ["a.append({e})", "b = b + {e}"], "a, b", None),
    "counter and list": (["out = []", "z = 0"], ["z = z + 1", "out.append({e})"], "out", None),
    "existing list": ([], ["acc.append({e})"], "acc", "[9]"),
    "existing set": ([], ["acc.add({e})"], "acc", "{9}"),
    "existing dict": ([], ["acc[{k}] = {e}"], "acc", "{9: 9}"),
    "existing group": ([], ["acc.setdefault({k}, []).append({e})"], "acc", "{9: [9], 0: [0]}"),
    "existing fold": ([], ["acc = acc + {e}"], "acc", "5"),
    "existing pair": (["b = []"], ["acc.add({e})", "b.append({e})"], "acc, b", "{9}"),
    "existing aliased": (["alias = acc"], ["acc.append(len(alias))"], "acc", "[9]"),
    "prefilled": (["out = [7]"], ["out.append({e})"], "out", None),
    "outputs in writes": (["out = []"], ["if {c}:\n    out.append({e})\n    print({e})", "print({e})"], "out", None),
    "writes and locals": (["out = []"], ["out.append({e})", "y = {e}", "out.append(y)"], "out", None),
    "while over items": (["out = []"], ["out.append({e})"], "out", None),
    "while over a dict": (["xs = dict(enumerate(xs))", "out = []"], ["out.append({e})"], "out", None),
    "while to a bound": (["t = 0"], ["t = t + {e}"], "t", None),
    # The forms of the third review: a truth test copied into the claim, two updates of one name that a merge
    # would evaluate in the other order, an in-place fold whose name may hold another object first, and a dedup
    # that adds each key after its test.
    "truth tests": (["out = []"], ["y = {t} if x else 0", "if y:\n    out.append(y)"], "out", None),
    "truth tests in a set": (["s = set()"], ["y = {t} if x else 0", "if y:\n    s.add(y)"], "s", None),
    "reordered updates": (["t = 0"], ["t = t + {s}", "t = {s} + t"], "t", None),
    "reordered list updates": (["a = []"], ["a = a + [{s}]", "a = [{s}] + a"], "a", None),
    "or then in place": (["a = 0"], ["a = a or acc", "a += [{e}]"], "a, acc", "[9]"),
    "dedup add after": (["seen = set()", "out = []"], ["if {k} not in seen:\n    out.append(x)", "seen.add({k})"],
                        "out, seen", None),
    # Searches, whose claim is about what the function returns (and a `finally` or a `with` may replace).
    "search": ([], ["if {c}:\n    return {e}"], "-1", None),
    "any": ([], ["if {c}:\n    return True"], "False", None),
}
# The `while` families, which the variant with a way past the `return` draws from one time in two (the counter
# is read again in an outer loop's next round), and the families added with the third review, which the variant
# with no change draws from one time in two.
WHILE_FAMILIES = ["while over items", "while over a dict", "while to a bound"]
NEWER_FAMILIES = ["truth tests", "truth tests in a set", "reordered updates", "reordered list updates",
                  "or then in place", "dedup add after"]
REFUSED_FAMILIES = {"existing aliased", "or then in place"}   # always refused: visibly aliased, or may hold an alias


def family_loops(seed, count, effects=None, families=None):
    """Small functions `f(xs, acc)` with one loop of the newer shape families (dict, set and group-by builds,
    dedup, flat maps, branches folded into one write, chained updates, two accumulators, accumulators that
    already hold a value, counting `while` loops, truth tests, updates a merge would reorder, an in-place fold
    after a rebinding, searches), plus names carried between items, locals, `continue` guards, output
    statements and reads after the loop. In FAMILIES, {e} is an expression, {k} the loop's key, {c} a
    condition, {t} a plain value and {s} an expression of EFFECTS[effects] (with `effects`). Yields (family,
    source, the start passed as `acc`). With `effects`, as for generated_loops: `f(xs, acc, table)`, and
    EFFECTS[effects] among the expressions. With `families`, only those families."""
    rng = random.Random(seed)
    exprs = ["x", "x + 1", "prev", "total + x", "x * 2", "y + 1", "-x", "k", "len(str(x))", "x % 3"]
    keys = ["x % 3", "x", "prev", "y", "-x", "abs(x)", "x > 0", "total"]
    conds = ["x > 0", "x == prev", "y > 1", "x % 2 == 0", "total > 3", "not x", "x < k"]
    if effects in ITERATOR_KINDS:
        exprs, keys, conds = (EFFECTS[effects]["exprs"] + ["prev", "k", "y + 1"], EFFECTS[effects]["keys"] + ["prev", "y"],
                              EFFECTS[effects]["conds"] + ["y > 1", "not prev"])
    elif effects:
        exprs, keys, conds = (exprs + EFFECTS[effects]["exprs"], keys + EFFECTS[effects]["keys"],
                              conds + EFFECTS[effects]["conds"])
    noise = ["y = {e}", "prev = x", "total = total + x", "if {c}:\n    continue", "print({e})"]
    for _ in range(count):
        family = rng.choice(sorted(families or FAMILIES))
        before, writes, result, start = FAMILIES[family]
        key = rng.choice(keys)   # one key per loop: the guard and the write of a group-by or a dedup agree
        fill = lambda text: text.format(e=rng.choice(exprs + (["i"] if family.startswith("while") else [])),
                                        k=key, c=rng.choice(conds), silent=rng.choice(["pass", "continue"]),
                                        t=rng.choice(["1", "2", "k", "x"]) if "{t}" in text else "",
                                        s=rng.choice(EFFECTS[effects]["exprs"] if effects else exprs) if "{s}" in text else "")
        body = [fill(w) for w in writes]
        for _ in range(rng.choice([0, 0, 1, 1, 2, 3])):
            body.insert(rng.randint(0, len(body)), fill(rng.choice(noise)))
        lines = rng.sample(["prev = 0", "total = 0", "y = 1", "k = 2"], rng.randint(0, 4)) + list(before)
        if family.startswith("while"):
            body = [re.sub(r"\bx\b", "xs[i]", b) for b in body] + ["i += 1"]
            bound = rng.choice(["n", "3", "2.5", "len(xs)"]) if family == "while to a bound" else "len(xs)"
            lines += ["n = len(xs)", "i = 0", f"while i < {bound}:"]
        else:
            lines.append("for x in xs:")
        lines += ["    " + line for statement in body for line in statement.split("\n")]
        if rng.random() < 0.25:
            lines.append(f"q = {rng.choice(['x', 'y', 'prev', 'total', 'i', '0'])}")
            result += ", q"
        lines.append(f"return {result}")
        yield family, ("from collections import defaultdict\n\n\n" + ("def f(xs, acc, table):\n" if effects else "def f(xs, acc):\n")
                       + "".join("    " + line + "\n" for line in lines)), start


def test_every_match_in_generated_loops_of_the_newer_shapes_computes_what_its_theorems_say():
    # The same self-check for the newer shapes, through the one gate: each matched loop (both matches of a split
    # loop together) is replaced by what its theorems say it computes, and both run on small inputs with a
    # fresh accumulator, which the listed assumptions allow. Fixed seed; about four seconds.
    inputs = [xs for n in range(4) for xs in itertools.product((-1, 0, 1, 2, 3), repeat=n)]
    matched = {family: 0 for family in FAMILIES}
    quiet = lambda *arguments: None   # noqa: E731
    for family, source, start in family_loops(seed=5, count=1600):
        by_line = {}
        for match in loop_shapes.find(function(source), module=ast.parse(source)):
            by_line.setdefault(match["line"], []).append(match)
        for matches in by_line.values():
            matched[family] += 1
            loop, claimed_by = {"print": quiet}, {"functools": functools, "_grouped_onto": _grouped_onto,
                                                  "_first_by_key": _first_by_key, "print": quiet}
            exec(source, loop)  # our own generated code, not repository code
            exec(rewrite(source, matches), claimed_by)
            for xs in inputs:
                expected = outcome(lambda items: loop["f"](items, eval(start) if start else None), xs)
                if expected[0] == "returns":   # the theorems assume the body raises no exception
                    got = outcome(lambda items: claimed_by["f"](items, eval(start) if start else None), xs)
                    assert got == expected, (source, [m["parts"] for m in matches], xs)
    assert all(matched[f] == 0 for f in REFUSED_FAMILIES), matched
    assert all(matched[f] >= 10 for f in FAMILIES if f not in REFUSED_FAMILIES), matched


# The seeded differential test. Every loop of generated_loops and family_loops, with expressions that change
# state (EFFECTS), one adversarial variant each, and find() given nothing, the bindings or the module. Every
# match is run against what its claim says on small inputs, int items or iterator items (over ints, strings or
# bytes) with a defaultdict `table`, and the two must leave the same result and the same state: the table's keys
# and values, what is left of each iterator, the names a variant declares global; for loops over int items, each
# line an output writes must also be one the claim's effects say is written for that item. Where no match of a
# loop over int items assumes builtin operators, the two must also agree on items whose truth flips (Flip).
ADVERSARIAL_VARIANTS = ("plain", "alias", "module rebinding", "function rebinding", "loop rebinding", "try/finally",
                        "global", "nonlocal", "output keywords", "with", "exits", "enclosing rebinding")
# What a rebinding gives a builtin or module name in place of the real one (the helpers it needs are defined by
# REBINDING_HELPERS): each makes code that calls the name compute something else.
REBOUND_VALUES = {"len": "lambda v: 0", "sorted": "list", "abs": "lambda v: v", "str": "lambda v: 'S'", "max": "min",
                  "sum": "len", "list": "_Twice", "json": "_Json", "defaultdict": "_Defaults"}
REBINDING_HELPERS = """
import collections


class _Twice(list):
    \"\"\"A list whose append adds the value twice.\"\"\"

    def append(self, value):
        super().append(value)
        super().append(value)


class _Json:
    dumps = staticmethod(repr)


_Defaults = lambda factory: collections.defaultdict(lambda: [0])
"""
# The ways code rebinds a name: in the module, also through its namespace (globals(), locals() at module level, a
# function's __globals__, a frame's f_globals, the builtins module's exec, the module object's __dict__), in the
# builtins (through print.__self__: sandbox() gives each copy of a module builtins of its own), and in a function,
# by an assignment or a def.
MODULE_REBINDINGS = ["{name} = {value}", "globals()['{name}'] = {value}", "globals().update({name}={value})",
                     "locals()['{name}'] = {value}", "locals().update({name}={value})",
                     "(lambda: 0).__globals__['{name}'] = {value}",
                     "import sys\nsys._getframe().f_globals['{name}'] = {value}",
                     "import builtins\nbuiltins.exec(\"{name} = {value}\")",
                     "import sys\nsys.modules[__name__].__dict__.update({name}={value})",
                     "print.__self__.{name} = {value}"]
FUNCTION_REBINDINGS = ["{name} = {value}", "def {name}(*arguments, **keywords):\n    return ({value})(*arguments, **keywords)"]
LOOP_REBINDINGS = {"ints": ["x = x", "x = -x", "x = len(table)", "xs = [0]", "{name} = {name}", "table = {{}}"],
                   "iterators": ["x = x", "x = iter([1])", "xs = [iter(())]", "{name} = {name}", "table = {{}}"],
                   "strings": ["x = x", "x = iter(['a'])", "xs = [iter(())]", "{name} = {name}", "table = {{}}"],
                   "bytes": ["x = x", "x = iter([b'a'])", "xs = [iter(())]", "{name} = {name}", "table = {{}}"]}
FINALLY_BLOCKS = ["pass", "print('end')", "table[-1] = 0", "return 'finally'", "table['after'] = prev",
                  "table['after'] = x", "table[-1] = 1 // (len(table) % 2)", "print(1 // (len(table) % 2))",
                  "print([0][len(table) % 2])", "table[-1] = [0][len(table) % 2]"]   # the last four may raise
OUTPUT_KEYWORD_LINES = ["print(x, end='')", "print(x, sep='-', flush=True)", "print(x, file=sys.stderr)",
                        "print(x, file=sink)", "print(x, **opts)", "logger.info('%s', x, exc_info=False)",
                        "print(len(table), file=sink)"]
WITH_CONTEXTS = ["_Exit(table)", "_Quiet()", "contextlib.suppress(ValueError)", "contextlib.nullcontext()"]
WITH_CLASSES = '''
import contextlib


class _Exit:
    """A context manager whose exit raises when the table holds an even number of keys."""

    def __init__(self, table):
        self.table = table

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        if len(self.table) % 2 == 0:
            raise RuntimeError('exit')


class _Quiet:
    """A context manager that swallows any exception."""

    def __enter__(self):
        return self

    def __exit__(self, *exception):
        return True
'''
# The ways `exits` lets code reach a name the loop leaves behind past the `return` after it.
EXIT_FORMS = {
    "next round": "_seen = []\nfor _round in range(2):\n{read}\n{rest}\n    if _round == 0:\n        continue\n"
                  "    return {value}, _seen",
    "break out": "for _round in range(1):\n{rest}\n    if len(xs) % 2:\n        break\n    return {value}\n{after}",
    "except": "try:\n{rest}\n    _check(xs)\n    return {value}\nexcept ValueError:\n    pass\n{after}",
    "suppress": "with contextlib.suppress(ValueError):\n{rest}\n    _check(xs)\n    return {value}\n{after}",
    "finally continue": "_seen = []\nfor _round in range(2):\n{read}\n    try:\n{deeper}\n        return {value}, _seen\n"
                        "    finally:\n        if _round == 0:\n            continue",
    "frame": "{flat}\nreturn {value}, sys._getframe().f_locals.get({name!r})",
}
EXIT_CHECK = "def _check(xs):\n    if len(xs) % 2:\n        raise ValueError(len(xs))"   # placed after f
DECLARED = ["x", "y", "prev", "total"]


class TableSink:
    """A file whose write() changes the run's table: an output that writes to it changes what the loop reads."""

    def __init__(self, table):
        self.table = table

    def write(self, text):
        self.table["written"] += 1


class Flip(int):
    """An int whose truth flips each time it is tested (true, then false, ...): a claim that tests an item's
    truth more or fewer times than the loop does, or in another order, gives a different result."""

    def __bool__(self):
        self.tests = getattr(self, "tests", 0) + 1
        return self.tests % 2 == 1


def rebinding(rng, forms, source, turn=None):
    """Code that rebinds to the value in REBOUND_VALUES each name there that `source` reads, or (one time in two)
    one of them: most often one that what the accumulator starts from reads (`defaultdict(list)`), else any it
    reads (any at all, if it reads none); all in one of `forms`, the one at `turn` if given (json by an
    assignment where the form is a def: json.dumps is read; json and defaultdict too where it writes the
    builtins, which the module's imports shadow)."""
    function = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef))
    at = next(i for i, s in enumerate(function.body) if isinstance(s, (ast.For, ast.While)))
    names_in = lambda nodes: sorted({n.id for s in nodes for n in ast.walk(s) if isinstance(n, ast.Name)}   # noqa: E731
                                    & set(REBOUND_VALUES))
    read, start = names_in([function]), names_in(function.body[:at])
    names = read if read and rng.random() < 0.5 else [rng.choice(start if start and rng.random() < 0.5 else
                                                                 read or sorted(REBOUND_VALUES))]
    form = rng.choice(forms) if turn is None else forms[turn % len(forms)]
    plain = {"json"} | ({"defaultdict"} if form.startswith("print.__self__") else set())
    return "\n".join((forms[0] if name in plain else form).format(name=name, value=REBOUND_VALUES[name])
                     for name in names)


def exits(module, function, at, rng):
    """`function`, whose body holds the loop at `at` and ends with a `return`, rewritten so that what follows the
    loop can reach a name past that `return` (EXIT_FORMS): read at the start of the next round of an outer loop
    the code `continue`s, after an outer loop it `break`s out of, after an `except` or a `with` that swallows an
    exception raised before the `return`, in the next round after a `finally` that `continue`s, or through the
    function's frame. The name is one the loop binds (most often) or one bound before it."""
    loop, last = function.body[at], function.body[-1]
    assert isinstance(last, ast.Return), ast.unparse(function)
    left = sorted({n.id for n in ast.walk(loop) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)})
    before = sorted({n.id for s in function.body[:at] for n in ast.walk(s) if isinstance(n, ast.Name)
                     and isinstance(n.ctx, ast.Store)} - {"_seen"})
    name = rng.choice(left if rng.random() < 0.7 or not before else before)
    rest = "\n".join(ast.unparse(s) for s in function.body[:-1])
    guarded = "try:\n    {use}\nexcept NameError:\n    {unbound}"
    text = EXIT_FORMS[rng.choice(sorted(EXIT_FORMS))].format(
        rest=textwrap.indent(rest, "    "), deeper=textwrap.indent(rest, "        "), flat=rest, name=name,
        value=ast.unparse(last.value), read=textwrap.indent(guarded.format(use=f"_seen.append({name})",
                                                                          unbound="_seen.append('unbound')"), "    "),
        after=guarded.format(use=f"return 'after', {name}", unbound="return 'after', 'unbound'"))
    function.body = ast.parse(text).body
    module.body[:0] = ast.parse("import contextlib\nimport sys").body
    module.body += ast.parse(EXIT_CHECK).body


def adversarial(source, variant, rng, kind, turn=0):
    """`source` (a function `f` with one loop in its body) changed by one variant: the accumulator or a name set
    before the loop read through `alias` (in place of `table`, or in an output), a builtin or module name rebound
    in the module, in the function or in a function `f` is nested in, a name rebound in the loop's body, the loop
    and what follows it in a `try` with a `finally` or in a `with`, a name declared global, `f` nested in `outer`
    with a name declared nonlocal, an output with keywords, or a way past the `return` after the loop (exits).
    The module rebinds in the form at `turn` (each form in turn). Returns the source and the function to
    call."""
    module = ast.parse(source)
    function = next(n for n in module.body if isinstance(n, ast.FunctionDef))
    at = next(i for i, s in enumerate(function.body) if isinstance(s, (ast.For, ast.While)))
    loop, entry = function.body[at], "f"
    before = sorted({n.id for s in function.body[:at] for n in ast.walk(s) if isinstance(n, ast.Name)
                     and isinstance(n.ctx, ast.Store)} | {a.arg for a in function.args.args} - {"table"})
    parameters = ", ".join(a.arg for a in function.args.args)
    if variant == "alias":
        function.body.insert(at, ast.parse(f"alias = {rng.choice(before)}").body[0])
        names = [n for n in ast.walk(loop) if isinstance(n, ast.Name) and n.id == "table"]
        for n in names:
            n.id = "alias"
        if not names:
            loop.body.insert(rng.randint(0, len(loop.body)), ast.parse("print(len(alias))").body[0])
    elif variant == "module rebinding":
        at_module = module.body.index(function)
        module.body[at_module:at_module] = ast.parse(REBINDING_HELPERS + rebinding(rng, MODULE_REBINDINGS, source,
                                                                                   turn)).body
    elif variant == "function rebinding":
        function.body[:0] = ast.parse(rebinding(rng, FUNCTION_REBINDINGS, source)).body
        module.body[module.body.index(function):module.body.index(function)] = ast.parse(REBINDING_HELPERS).body
    elif variant == "enclosing rebinding":
        outer = ast.parse(f"def outer({parameters}):\n    return f({parameters})\n").body[0]
        outer.body[:0] = ast.parse(rebinding(rng, FUNCTION_REBINDINGS, source)).body + [function]
        module.body[module.body.index(function):module.body.index(function) + 1] = ast.parse(REBINDING_HELPERS).body + [outer]
        entry = "outer"
    elif variant == "loop rebinding":
        line = rng.choice(LOOP_REBINDINGS[kind]).format(name=rng.choice(before))
        loop.body.insert(rng.randint(0, len(loop.body)), ast.parse(line).body[0])
    elif variant == "try/finally":
        function.body[at:] = [ast.Try(body=function.body[at:], handlers=[], orelse=[],
                                      finalbody=ast.parse(rng.choice(FINALLY_BLOCKS)).body)]
    elif variant == "with":
        context = ast.parse(rng.choice(WITH_CONTEXTS), mode="eval").body
        function.body[at:] = [ast.With(items=[ast.withitem(context_expr=context)], body=function.body[at:])]
        module.body[:0] = ast.parse(WITH_CLASSES).body
    elif variant == "global":
        function.body[:0] = [ast.Global(names=[rng.choice(DECLARED)])]
    elif variant == "nonlocal":
        name = rng.choice(DECLARED)
        function.body[:0] = [ast.Nonlocal(names=[name])]
        outer = ast.parse(f"def outer({parameters}):\n    {name} = 0\n    return f({parameters}), {name}\n").body[0]
        outer.body[1:1] = [function]
        module.body[module.body.index(function)] = outer
        entry = "outer"
    elif variant == "output keywords":
        loop.body.insert(rng.randint(0, len(loop.body)), ast.parse(rng.choice(OUTPUT_KEYWORD_LINES)).body[0])
        module.body[:0] = ast.parse("import sys\nsink = opts = None").body   # set for each run
    elif variant == "exits":
        exits(module, function, at, rng)
    return ast.unparse(ast.fix_missing_locations(module)), entry


def adversarial_loops(seed, count):
    """(family, kind of items, variant, find() options, source, function to call, the start passed as `acc` or
    None for a function without `acc`, the source before the variant), `count` times: a third from
    generated_loops (half with contracts and outputs), the rest from family_loops; every variant, every find()
    mode and both kinds of items in turn (for iterators, one in two over strings or bytes). A rebinding is
    seen only given the module, so the variants that rebind names are given it two times in three; they draw
    half their family loops from a group-by into a defaultdict, whose factory a rebinding may replace, the
    variants that wrap the loop in a `try` or a `with` from searches, whose return what follows may undo, the
    variant with a way past the `return` from `while` loops, whose counter it may read again, and the variant
    with no change from NEWER_FAMILIES."""
    rng = random.Random(seed)
    for i in range(count):
        variant = ADVERSARIAL_VARIANTS[i // 3 % len(ADVERSARIAL_VARIANTS)]   # each source gets every variant, mode
        mode = i // (3 * len(ADVERSARIAL_VARIANTS)) % 3                      # and kind in turn
        kind = ("ints", "iterators")[i // (9 * len(ADVERSARIAL_VARIANTS)) % 2]
        if kind == "iterators" and rng.random() < 0.5:
            kind = rng.choice(("strings", "bytes"))
        rebinds = variant in ("module rebinding", "function rebinding", "enclosing rebinding")
        if rebinds and mode < 2 and rng.random() < 0.5:
            mode = 2
        if i % 3 == 0:
            contracts = rng.random() < 0.5
            [plain] = generated_loops(rng.randrange(1 << 30), 1, contracts=contracts, effects=kind)
            family, acc = "contracts and outputs" if contracts else "generated", None
        else:
            favored = (["group defaultdict"] if rebinds else ["search", "any"] if variant in ("try/finally", "with")
                       else NEWER_FAMILIES if variant == "plain" else WHILE_FAMILIES if variant == "exits" else None)
            families = favored if favored and rng.random() < 0.5 else None
            [(family, plain, start)] = family_loops(rng.randrange(1 << 30), 1, effects=kind, families=families)
            acc = start or "None"
        turn = i // (3 * len(ADVERSARIAL_VARIANTS)) * 3 + i % 3   # how many loops had this variant before
        source, entry = adversarial(plain, variant, rng, kind, turn)
        module = ast.parse(source)
        options = [{}, {"bindings": loop_shapes.module_bindings(module)}, {"module": module}][mode]
        yield family, kind, variant, options, source, entry, acc, plain


def canonical(value, items):
    """`value` with each of the input's items (iterators compare by identity) written as its position, also
    where a string shows an object's address (`str(x)` of an iterator); other addresses differ from run to run."""
    position = {id(item): k for k, item in enumerate(items)}
    if id(value) in position and not isinstance(value, (int, str)):
        return ("item", position[id(value)])
    if isinstance(value, str):
        return re.sub(r"0x[0-9a-f]+", lambda m: f"item {position.get(int(m.group(), 16), 'new')}", value)
    if isinstance(value, (list, tuple)):   # a subclass (the Tracked input, _Twice) as its base: they compare equal
        return (list if isinstance(value, list) else tuple)(canonical(v, items) for v in value)
    if isinstance(value, dict):
        return sorted((repr(canonical(k, items)), repr(canonical(v, items))) for k, v in value.items())
    if isinstance(value, (set, frozenset)):
        return sorted(repr(canonical(v, items)) for v in value)
    return value


def adversarial_inputs(kind):
    """The items of each input, and how to make them fresh: int lists ("ints", and "flips", whose items are made
    Flip ints by run_adversarial), or lists of new iterators over ints, strings or bytes."""
    if kind in ("ints", "flips"):
        return [list(t) for n in range(4) for t in itertools.product((-1, 0, 2), repeat=n)], list
    values = {"iterators": ((), (1,), (2, 0)), "strings": ((), ("a",), ("b", "a")), "bytes": ((), (b"a",), (b"b", b"a"))}
    return ([list(t) for n in range(4) for t in itertools.product(values[kind], repeat=n)],
            lambda items: [iter(item) for item in items])


def printer(namespace):
    """Stand-ins for print and logger.info in `namespace`: a line for sys.stdout or sys.stderr is noted in
    `_written` with the item the loop is on (the last one `_given` holds); a line for another file is written
    to it."""
    def stand_in(*arguments, file=None, sep=" ", end="\n", flush=False):
        if file is None or file is sys.stdout or file is sys.stderr:
            namespace["_written"].append((namespace["_given"][-1] if namespace["_given"] else None, arguments))
        else:
            file.write(sep.join(map(str, arguments)) + end)
    namespace.update(print=stand_in, logger=types.SimpleNamespace(info=lambda *arguments, **_: stand_in(*arguments)))
    return namespace


def sandbox(name):
    """A namespace for one copy of a generated module, with printer()'s stand-ins: the dict of a module that
    sys.modules holds under `name` (so `sys.modules[__name__]` is the module), whose builtins are a module of its
    own, a copy of the builtins module, which the stand-in print has as its `__self__` as the builtin print has
    the builtins module. Code that rebinds a builtin through `print.__self__` changes that copy only, never the
    builtins of the test (the `sandboxes` fixture drops the modules afterwards)."""
    module, own = types.ModuleType(name), types.ModuleType("builtins")
    own.__dict__.update(vars(builtins))
    sys.modules[name] = module
    namespace = printer(module.__dict__)
    stand_in = namespace["print"]
    namespace.update(__builtins__=own, print=types.MethodType(lambda _own, *arguments, **keywords:
                                                               stand_in(*arguments, **keywords), own))
    return namespace


@pytest.fixture
def sandboxes():
    """Drops the modules sandbox() put in sys.modules once the test is done."""
    yield
    for name in [name for name in sys.modules if name.startswith("_adversarial_")]:
        del sys.modules[name]


def raised_on(error, name, lines):
    """Whether `error` left the frame of the function `name` on one of `lines`."""
    line, frame = None, error.__traceback__
    while frame is not None:
        line = frame.tb_lineno if frame.tb_frame.f_code.co_name == name else line
        frame = frame.tb_next
    return line in lines


def run_adversarial(namespace, entry, acc, kind, items, table, loop_lines=range(0)):
    """Call `entry` in `namespace` on fresh inputs. Returns what it returned or raised, whether `f` raised on one
    of `loop_lines`, the table's keys and values, what is left of each item (or the items), the names a variant
    may declare global, what a claim recorded the function returns, and the lines the outputs wrote."""
    given, seen = [], collections.defaultdict(int, table)
    if kind in ("ints", "flips"):
        xs = Tracked([Flip(item) for item in items] if kind == "flips" else items, given)
    else:
        xs = adversarial_inputs(kind)[1](items)
    sink = TableSink(seen)
    namespace.update(_returned=[], _given=given, _written=[], sink=sink, opts={"file": sink})
    namespace.update(dict.fromkeys(DECLARED, 0))   # a declared global holds a number before the loop
    arguments = (xs, seen) if acc is None else (xs, eval(acc), seen)
    inside = False
    try:
        result = "returns", (lambda _: namespace[entry](*arguments))(list(xs))
    except Exception as error:  # noqa: BLE001 (the comparison needs the kind of failure)
        result, inside = ("raises", type(error).__name__), raised_on(error, "f", loop_lines)
    return {"outcome": canonical(result, xs), "inside": inside, "table": canonical(dict(seen), xs),
            "items": [list(x) for x in xs] if kind in ITERATOR_KINDS else list(xs),
            "globals": {name: canonical(namespace[name], xs) for name in DECLARED},
            "returned": [canonical(value, xs) for value in namespace["_returned"]], "written": namespace["_written"]}


def test_every_match_agrees_with_its_meaning_under_adversarial_variants(sandboxes):
    # The seeded differential test: 2,600 loops of every shape family from fixed seeds, each with expressions
    # that change state and one adversarial variant, given to find() with nothing, the bindings or the module.
    # Each match is run against what its claim says (rewrite) on small inputs, and the two must agree on
    # everything run_adversarial returns; where the claim is about what the function returns, the loop's result
    # is compared with what the claim says it returns, so a `finally` or a `with` that replaces or swallows the
    # return in both copies does not hide a wrong claim. For a `for` loop over int items in the function's body,
    # each line the loop's outputs write must also be one the claim's effects say is written for that item
    # (said). The only differences skipped are the ones a listed assumption explains: a body that raises (the
    # theorems assume it does not; an exception the loop's own lines raise, not one from a `finally`, a `with` or
    # the code after the loop), a builtin, module or defaultdict name that the module or an enclosing function
    # rebinds when find() was not given the module ("builtins", "modules", "defaultdict"), and items whose truth
    # flips when a match assumes builtin operators ("operators"). The claim's builtins and contract modules are
    # the real ones (rewrite), so a rebinding find() was shown and missed is a difference. Each copy of a module
    # runs in a sandbox (a module of its own in sys.modules, with builtins of its own), so a variant that rebinds
    # a builtin at run time changes that copy only. About ten seconds.
    checked, variants, changed, counts = (collections.Counter() for _ in range(4))
    explained = {loop_shapes.ASSUMPTIONS[key] for key in ("builtins", "modules", "defaultdict")}
    for family, kind, variant, options, source, entry, acc, plain in (
            loop for seed in (2025, 1222) for loop in adversarial_loops(seed, 1300)):
        module = ast.parse(source)
        target = next(n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name == "f")
        by_line = {}
        for match in loop_shapes.find(target, **options):
            by_line.setdefault(match["line"], []).append(match)
        unseen = variant in ("module rebinding", "enclosing rebinding") and "module" not in options
        for line, matches in by_line.items():
            assumed = {a for m in matches for a in m["assumptions"]}
            if unseen and assumed & explained:
                continue   # a rebinding find() was not shown breaks a listed assumption: a difference is explained
            node = next(n for n in ast.walk(target) if isinstance(n, (ast.For, ast.While)) and n.lineno == line)
            plain_run, loop, claimed_by, said_by = (sandbox(f"_adversarial_{role}")
                                                    for role in ("plain", "loop", "claim", "said"))
            claimed_by.update(functools=functools, _grouped_onto=_grouped_onto, _first_by_key=_first_by_key)
            exec(plain, plain_run)  # our own generated code, not repository code
            exec(source, loop)
            exec(rewrite(source, matches, record=True), claimed_by)
            outputs = kind == "ints" and entry == "f" and any(m["effects"] for m in matches) and any(
                isinstance(n, ast.For) and n.lineno == line for n in target.body)
            if outputs:
                exec(said(source, matches[0]), said_by)
            flips = kind == "ints" and loop_shapes.ASSUMPTIONS["operators"] not in assumed
            agreed = 0
            for run_kind in [kind] + (["flips"] if flips else []):
                for items in adversarial_inputs(run_kind)[0]:
                    for table in ({}, {1: 1, 2: 0}):
                        if run_adversarial(plain_run, "f", acc, run_kind, items, table)["outcome"][0] == "raises":
                            continue   # the body raises: the theorems assume it does not
                        by_loop = run_adversarial(loop, entry, acc, run_kind, items, table,
                                                  range(node.lineno, node.end_lineno + 1))
                        by_claim = run_adversarial(claimed_by, entry, acc, run_kind, items, table)
                        if by_loop.pop("inside"):
                            continue   # the loop's own lines raise in this variant: the body raises
                        counts["raised elsewhere"] += by_loop["outcome"][0] == "raises"
                        if by_claim["returned"] and entry == "f":   # the claim says what calling f returns
                            by_claim["outcome"] = ("returns", by_claim["returned"][-1])
                        written = by_loop.pop("written")
                        del by_loop["returned"], by_claim["returned"], by_claim["written"], by_claim["inside"]
                        assert by_loop == by_claim, (variant, run_kind, list(options), source,
                                                     [m["parts"] for m in matches], items, table, by_loop, by_claim)
                        if outputs and written and run_kind == "ints":
                            claimed = run_adversarial(said_by, "f", acc, kind, items, table)["outcome"][1]
                            assert all(line in claimed for line in written), (source, matches[0]["effects"], items,
                                                                             written)
                            counts["lines"] += len(written)
                        agreed += 1
                        counts[run_kind] += 1
                        changed[run_kind] += by_loop["table"] != canonical(table, []) or by_loop["items"] != items
            if agreed:
                for name in {name for match in matches for name in match_families(match, family, len(matches))}:
                    checked[name] += 1
                variants[variant] += 1
    wanted = ["map", "filter", "count", "sum", "fold", "search", "any", "all", "contracts", "outputs", "dict", "set",
              "group", "while lowering", "two accumulators", "dedup", "flat", "existing accumulators", "branches",
              "chained updates"]
    assert all(checked[name] >= 5 for name in wanted), sorted(checked.items())
    assert all(variants[variant] >= 5 for variant in ADVERSARIAL_VARIANTS), variants   # most loop rebindings are refused
    assert changed["ints"] >= 1000 and changed["iterators"] >= 1000, changed   # runs where the state did change
    assert changed["strings"] >= 500 and changed["bytes"] >= 500, changed
    # Lines the outputs wrote, runs on items whose truth flips, and runs where the function raised past the loop.
    assert counts["lines"] >= 1000 and counts["flips"] >= 1000 and counts["raised elsewhere"] >= 100, counts


def match_families(match, family, together):
    """The shape families one checked match counts for."""
    names = {match["shape"]}
    names |= {"contracts"} if match["contracts"] else set()
    names |= {"outputs"} if match["effects"] else set()
    names |= {"while lowering"} if match["lowered_from_while"] else set()
    names |= {"two accumulators"} if together > 1 else set()
    names |= {"existing accumulators"} if match["existing_accumulator"] else set()
    names |= {"branches"} if family in {"branches", "branch updates"} else set()
    names |= {"chained updates"} if family == "chained updates" else set()
    return names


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


def test_a_contradicted_existing_accumulator_is_refused_with_its_binding_and_marked_when_kept():
    source, _expected = EVIDENCE_CASES["annotation names another class"]
    module = ast.parse(source)
    f = [n for n in module.body if isinstance(n, ast.FunctionDef)][0]
    refusals = []
    assert loop_shapes.find(f, loop_shapes.module_bindings(module), module, refusals) == []
    [refusal] = refusals
    assert "`message` holds a HTTPMessage before the loop" in refusal["reason"], refusal
    [kept] = loop_shapes.find(f, loop_shapes.module_bindings(module), module, check_evidence=False)
    assert kept["accumulator_evidence"] == "contradicted" and kept["accumulator"] == "message"
    assert loop_shapes.ASSUMPTIONS["existing"] in kept["assumptions"]


# "confirmed" says the code shows the accumulator's kind. With another binding in view (a nested function's
# own variable does not count) it would not say which one reaches the loop, and a method or class named like a
# builtin (`m.dict()`, `deque()`) may build something else: those matches are only "assumed".
EVIDENCE_IN_VIEW = {
    "a nested function's own list is another variable": (
        "def f(out, items):\n    def fresh():\n        out = []\n        return out\n"
        "    for item in items:\n        out.append(item)\n", "assumed"),
    "a list on one branch, another class on the other": (
        "def f(items, flag):\n    out = Rows()\n    if flag:\n        out = []\n    for item in items:\n"
        "        out.append(item)\n    return out\n", "assumed"),
    "a parameter replaced by a list when it is None": (
        "def f(items, out=None):\n    if out is None:\n        out = []\n    for item in items:\n"
        "        out.append(item)\n    return out\n", "assumed"),
    "a module-level dict bound twice": (
        "REGISTRY = {}\ndef f(items):\n    for item in items:\n        REGISTRY[item] = 1\nREGISTRY = Registry()\n",
        "assumed"),
    "a module-level dict another function rebinds": (
        "REGISTRY = {}\ndef f(items):\n    for item in items:\n        REGISTRY[item] = 1\n"
        "def reset():\n    global REGISTRY\n    REGISTRY = Registry()\n", "assumed"),
    "a method named dict": (
        "def f(m, items):\n    d = m.dict()\n    for item in items:\n        d[item] = 1\n    return d\n", "assumed"),
    "a deque is not a builtin list": (
        "from collections import deque\ndef f(items):\n    out = deque()\n    for item in items:\n"
        "        out.append(item)\n    return out\n", "assumed"),
    "the one binding in view": (
        "def f(items):\n    out = [0]\n    for item in items:\n        out.append(item)\n    return out\n", "confirmed"),
}


@pytest.mark.parametrize("name", sorted(EVIDENCE_IN_VIEW))
def test_an_existing_accumulator_is_confirmed_only_by_its_one_binding_in_view(name):
    source, expected = EVIDENCE_IN_VIEW[name]
    module = ast.parse(source)
    f = [n for n in module.body if isinstance(n, ast.FunctionDef)][0]
    [match] = loop_shapes.find(f, loop_shapes.module_bindings(module), module)
    assert match["existing_accumulator"] and match["accumulator_evidence"] == expected, match
    assert loop_shapes.ASSUMPTIONS["existing"] in match["assumptions"]


# Review of the port, round 1. F1-F10: loops it matched with a claim the loop does not satisfy, though every
# listed assumption holds; each test here fails on the port as reviewed and shows, by running the loop, what the
# claim got wrong. O1-O9: loops it refused that it can match soundly; each test runs the loop against its claim.

def fresh(*values):
    """Fresh copies of the arguments, so the loop and its claimed meaning each start from the same state."""
    return lambda: tuple(copy.deepcopy(v) if not callable(v) else v() for v in values)


# Under the listed assumptions evaluating the body changes no state, except that a subscript read inserts a key
# into a defaultdict (so do `%` formatting by key and a format field `{0[key]}`), and `in`, list(), sorted() ...
# use up an iterator. The claim must then evaluate what the loop evaluates, where the loop evaluates it.
EFFECTS_DROPPED_OR_MOVED = {   # source, the reason, the arguments, what the loop gives, what the claim said
    "a dead local inserts into a defaultdict (F1a)": (
        "def f(xs, seen):\n    out = []\n    for x in xs:\n        hit = seen[x]\n        out.append(len(seen))\n"
        "    return out\n",
        "the claim never evaluates the local `hit`, so it leaves out `seen[x]`",
        fresh([1, 2, 3], lambda: collections.defaultdict(int)), [1, 2, 3], lambda xs, seen: [len(seen) for x in xs]),
    "a local set before the test, inlined after it (F1b)": (
        "def f(xs, seen):\n    out = []\n    for x in xs:\n        y = seen[x]\n        if x in seen:\n"
        "            out.append(y)\n    return out\n",
        "the claim evaluates the local `y` = `seen[x]` where it is read, not where the loop sets it",
        fresh([1, 2], lambda: collections.defaultdict(int)), [0, 0], lambda xs, seen: [seen[x] for x in xs if x in seen]),
    "a dead local uses up an iterator (F1c)": (
        "def f(rows):\n    out = []\n    for row in rows:\n        header = list(row)\n        out.append(sum(row))\n"
        "    return out\n",
        "the claim never evaluates the local `header`, so it leaves out `list(row)`",
        fresh(lambda: [iter([1, 2, 3]), iter([4])]), [0, 0], lambda rows: [sum(row) for row in rows]),
    "a local set before a continue guard, inlined after it (F1d)": (
        "def f(xs):\n    out = []\n    for x in xs:\n        y = sorted(x)\n        if not any(x):\n            continue\n"
        "        out.append(y)\n    return out\n",
        "the claim evaluates the local `y` = `sorted(x)` where it is read, not where the loop sets it",
        fresh(lambda: [iter([1, 2])]), [], lambda xs: [sorted(x) for x in xs if not not any(x)]),
    "an output argument inserts into a defaultdict (F2a)": (
        "def f(xs, seen):\n    out = []\n    for x in xs:\n        print(seen[x])\n        out.append(len(seen))\n"
        "    return out\n",
        "the claim leaves out the output `print(seen[x])`, while `seen[x]` may change state",
        fresh([1, 2, 3], lambda: collections.defaultdict(int)), [1, 2, 3], lambda xs, seen: [len(seen) for x in xs]),
    "an output argument uses up an iterator (F2b)": (
        "def f(xs):\n    out = []\n    for x in xs:\n        print(sorted(x))\n        out.append(sum(x))\n    return out\n",
        "the claim leaves out the output `print(sorted(x))`, while `sorted(x)` may change state",
        fresh(lambda: [iter([1, 2])]), [0], lambda xs: [sum(x) for x in xs]),
    "a guarded dict build that reads its guard's change (order of p and v)": (
        "def f(xs, seen):\n    d = {}\n    for x in xs:\n        if seen[x] == 0:\n            d[x] = len(seen)\n"
        "    return d\n",
        "the claim does not fix the order in which p = `seen[x] == 0` and v = `len(seen)` are evaluated",
        fresh([1, 2], lambda: collections.defaultdict(int)), {1: 1, 2: 2},
        lambda xs, seen: {x: len(seen) for x in [x for x in xs if seen[x] == 0]}),
    "a returning search whose default reads what its test changed": (
        "def f(xs, seen):\n    for x in xs:\n        if seen[x] > 0:\n            return x\n    return len(seen)\n",
        "the default `len(seen)` runs after the loop, while `seen[x]` may change state",
        fresh([1, 2], lambda: collections.defaultdict(int)), 2,
        lambda xs, seen: (lambda d: next((x for x in xs if seen[x] > 0), d))(len(seen))),
    "a while loop that keeps its counter over a defaultdict": (
        "def f(xs):\n    xs = collections.defaultdict(int, xs)\n    out = []\n    i = 0\n    while i < len(xs):\n"
        "        out.append(xs[i])\n        i += 1\n    return out\n",
        "the loop keeps its counter: range(len(xs)) takes the length once, where the while loop reads it on every pass",
        fresh({0: 5, 2: 7}), [5, 0, 7],
        lambda xs: (lambda d: [d[i] for i in range(len(d))])(collections.defaultdict(int, xs))),
}


@pytest.mark.parametrize("case", sorted(EFFECTS_DROPPED_OR_MOVED))
def test_a_claim_that_drops_or_moves_what_may_change_state_is_refused(case, capsys):
    source, why, arguments, loop_gives, claimed = EFFECTS_DROPPED_OR_MOVED[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        reasons = refused(source, **options)
        assert why is None or [why in reason for reason in reasons] == [True], reasons
    assert run(source, *arguments(), collections=collections) == loop_gives
    if claimed is not None:
        assert claimed(*arguments()) != loop_gives


# Changes the claim evaluates where the loop evaluates them, as often: still matched, and the loop and its claimed
# meaning leave the same values and the same state (the defaultdict's keys, what is left of each iterator).
CHANGES_IN_PLACE = {
    "a subscript read appended": "def f(xs, seen):\n    out = []\n    for x in xs:\n        out.append(seen[x])\n"
                                 "    return out\n",
    "a local read where it is set": "def f(xs, seen):\n    out = []\n    for x in xs:\n        y = seen[x] + 1\n"
                                    "        out.append(y)\n    return out\n",
    "a filter over items it uses up": "def f(xs, seen):\n    out = []\n    for x in xs:\n        if 1 in x:\n"
                                      "            out.append(sorted(x))\n    return out\n",
    "a returning search whose result inserts a key": "def f(xs, seen):\n    for x in xs:\n        if x > 1:\n"
                                                     "            return seen[x]\n    return len(seen)\n",
    "a count of keys read": "def f(xs, seen):\n    n = 0\n    for x in xs:\n        if seen[x] == 0:\n            n += 1\n"
                            "    return n\n",
}


@pytest.mark.parametrize("case", sorted(CHANGES_IN_PLACE))
def test_a_claim_that_evaluates_each_change_where_the_loop_does_is_matched(case):
    source = CHANGES_IN_PLACE[case]
    [match] = loop_shapes.find(function(source), module=ast.parse(source))
    loop, claimed_by = {}, {"functools": functools}
    exec(source, loop)  # our own fixture, not repository code
    exec(rewrite(source, [match]), claimed_by)
    for items in ([], [1, 2], [2, 1, 2], [3, 0]):
        for table in ({}, {2: 5, 3: 0}):
            states = []
            for f in (loop["f"], claimed_by["f"]):
                xs = [iter([1, item]) for item in items] if "uses up" in case else list(items)
                seen = collections.defaultdict(int, table)
                states.append((outcome(lambda v: f(v, seen), xs), dict(seen),
                               [list(x) if "uses up" in case else x for x in xs]))
            assert states[0] == states[1], (case, items, table, states)


# A search, any or all claims what calling the function returns. A `finally` that returns, raises, breaks or
# continues replaces it, and a generator's `return` only ends the iteration (review item F3).
RETURN_REPLACED = {   # source, the reason, the argument, what calling f gives, what the claim said
    "a finally that returns (F3a)": (
        "def f(xs):\n    try:\n        for x in xs:\n            if x > 1:\n                return x\n        return None\n"
        "    finally:\n        return 'override'\n",
        "the `finally` of a `try` around the loop may return", [1, 2, 3], "override", 2),
    "a finally that returns None after an any (F3b)": (
        "def f(xs):\n    try:\n        for x in xs:\n            if x == 2:\n                return True\n        return False\n"
        "    finally:\n        return None\n",
        "the `finally` of a `try` around the loop may return", [1, 2], None, True),
    "a finally that breaks an enclosing loop (F3c)": (
        "def f(xs):\n    for _ in range(1):\n        try:\n            for x in xs:\n                if x > 1:\n"
        "                    return x\n            return None\n        finally:\n            break\n    return 'swallowed'\n",
        "the `finally` of a `try` around the loop may return", [1, 2, 3], "swallowed", 2),
    "a generator": (
        "def f(xs):\n    if not xs:\n        yield 0\n    for x in xs:\n        if x > 1:\n            return x\n    return None\n",
        "the function is a generator", [1, 2, 3], [], 2),
}


@pytest.mark.parametrize("case", sorted(RETURN_REPLACED))
def test_a_search_whose_return_a_finally_or_a_generator_replaces_is_refused(case):
    source, why, xs, gives, claimed = RETURN_REPLACED[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [reason] = refused(source, **options)
        assert why in reason, reason
    result = run(source, xs)
    assert (list(result) if case == "a generator" else result) == gives != claimed


def test_a_search_in_a_try_whose_finally_only_runs_more_code_is_still_matched(capsys):
    source = ("def f(xs):\n    try:\n        for x in xs:\n            if x > 1:\n                return x * 10\n"
              "        return None\n    finally:\n        print('done')\n")
    [match] = loop_shapes.find(function(source))
    claimed_by = {}
    exec(rewrite(source, [match]), claimed_by)  # our own fixture, not repository code
    for n in range(4):
        for xs in itertools.product((0, 1, 2, 3), repeat=n):
            assert run(source, list(xs)) == claimed_by["f"](list(xs)) == next((x * 10 for x in xs if x > 1), None)


def test_a_module_name_a_relative_import_binds_again_is_refused_when_the_module_is_given(monkeypatch):
    # Review item F5: module_bindings() skipped relative imports, so `import json` stayed recorded after
    # `from . import json` bound the package's own json.
    source = "import json\nfrom . import json\n\n" + JSON_MAP
    module = ast.parse(source)
    assert loop_shapes.module_bindings(module) == {"json": ".json"}
    for options in ({"bindings": bindings(source)}, {"module": module}):
        [reason] = refused(source, **options)
        assert reason == ("`json.loads` is the module function .json.loads, which is not one of the library functions "
                          "the recognizer models")
    [match] = loop_shapes.find(module.body[-1])   # without the imports, the claim says what it assumes
    assert match["contracts"] == ["json.loads returns the value its JSON text denotes, or raises (assuming `json` is "
                                  "the standard-library module)"]
    package = types.ModuleType("fixture_package")
    package.__path__ = []
    package.json = types.SimpleNamespace(loads=str.upper)
    package.compat = types.SimpleNamespace(path=types.SimpleNamespace(join=lambda *parts: "|".join(parts)))
    monkeypatch.setitem(sys.modules, "fixture_package", package)
    monkeypatch.setitem(sys.modules, "fixture_package.compat", package.compat)
    namespace = {"__name__": "fixture_package.mod", "__package__": "fixture_package"}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["f"](['"a"']) == ['"A"'] != [json.loads(x) for x in ['"a"']]
    path_source = ("from os import path\nfrom .compat import path\n\ndef f(xs):\n    out = []\n    for x in xs:\n"
                   "        out.append(path.join('root', x))\n    return out\n")
    [reason] = refused(path_source, module=ast.parse(path_source))
    assert reason.startswith("`path.join` is the module function .compat.path.join")
    namespace = {"__name__": "fixture_package.mod", "__package__": "fixture_package"}
    exec(path_source, namespace)  # our own fixture, not repository code
    assert namespace["f"](["a"]) == ["root|a"] != [os.path.join("root", x) for x in ["a"]]


# The loop variable or a local declared global or nonlocal: code outside the function reads what the loop leaves
# there (review item F6; the global loop variable is in SHAPE_HOLES).
DECLARED_OUTSIDE = {
    "a nonlocal loop variable": ("def outer(xs):\n    x = 'unset'\n    def f(xs):\n        nonlocal x\n        out = []\n"
                                 "        for x in xs:\n            out.append(x * 2)\n        return out\n    r = f(xs)\n"
                                 "    return r, x\n", "x", ([2, 4, 6], 3)),
    "a local declared global": ("def outer(xs):\n    return f(xs), y\n\ndef f(xs):\n    global y\n    out = []\n"
                                "    for x in xs:\n        y = x * 2\n        out.append(y)\n    return out\n",
                                "y", ([2, 4, 6], 6)),
    "a local declared nonlocal": ("def outer(xs):\n    y = 0\n    def f(xs):\n        nonlocal y\n        out = []\n"
                                  "        for x in xs:\n            y = x * 2\n            out.append(y)\n        return out\n"
                                  "    return f(xs), y\n", "y", ([2, 4, 6], 6)),
}


@pytest.mark.parametrize("case", sorted(DECLARED_OUTSIDE))
def test_a_name_the_loop_sets_and_the_function_declares_global_or_nonlocal_is_refused(case):
    source, name, gives = DECLARED_OUTSIDE[case]
    module = ast.parse(source)
    inner = next(n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name == "f")
    for options in ({}, {"module": module}):
        reasons = []
        assert loop_shapes.find(inner, refusals=reasons, **options) == []
        assert reasons[0]["reason"].startswith(f"`{name}` is set by the loop and declared global or nonlocal"), reasons
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["outer"]([1, 2, 3]) == gives   # the claim says nothing of the value left in the name


LEN_MAP = "def f(xs):\n    out = []\n    for x in xs:\n        out.append(len(x))\n    return out\n"
# Code in the module that may bind any of its names at run time (review item F7).
NAMESPACE_WRITERS = {
    "an item of globals()": "globals()['len'] = lambda v: 0\n\n",
    "globals().update": "globals().update(len=lambda v: 0)\n\n",
    "setattr on the module object": "import sys\nsetattr(sys.modules[__name__], 'len', lambda v: 0)\n\n",
    "an attribute of the module object": "import sys\nsys.modules[__name__].len = lambda v: 0\n\n",
    "exec": "exec('len = lambda v: 0')\n\n",
    "globals() passed on": "def install(names):\n    names['len'] = lambda v: 0\n\ninstall(globals())\n\n",
    # Third review (R1-R4): the module's locals() at module level, a function's __globals__, a frame's f_globals.
    "an item of the module's locals() (R1)": "locals()['len'] = lambda v: 0\n\n",
    "the module's locals().update (R2)": "locals().update(len=lambda v: 0)\n\n",
    "a function's __globals__ (R3)": "def _g():\n    pass\n\n_g.__globals__['len'] = lambda v: 0\n\n",
    "a frame's f_globals (R4)": "import sys\nsys._getframe().f_globals['len'] = lambda v: 0\n\n",
}


def refused_in(module, **options):
    """Why find() refuses the loops of the module's last function, given the module, which it must match nothing in."""
    reasons = []
    assert loop_shapes.find(module.body[-1], module=module, refusals=reasons, **options) == []
    return [r["reason"] for r in reasons]


@pytest.mark.parametrize("case", sorted(NAMESPACE_WRITERS))
def test_a_builtin_the_module_may_rebind_at_run_time_is_refused_when_the_module_is_given(case, monkeypatch):
    source = NAMESPACE_WRITERS[case] + LEN_MAP
    module = ast.parse(source)
    [reason] = refused_in(module)
    assert reason.startswith("`len(...)` may not call the builtin: the module's `") and reason.endswith("may bind `len`")
    [match] = loop_shapes.find(module.body[-1], bindings(source))   # without the module: assumed, and said so
    assert loop_shapes.ASSUMPTIONS["builtins"] in match["assumptions"]
    fixture = types.ModuleType("fixture_namespace")
    monkeypatch.setitem(sys.modules, "fixture_namespace", fixture)
    exec(source, fixture.__dict__)  # our own fixture, not repository code
    assert fixture.f(["ab", "c"]) == [0, 0] != [len(x) for x in ["ab", "c"]]


def test_a_builtin_the_module_replaces_in_the_builtins_module_is_refused_when_the_module_is_given():
    # The builtins module under another name, or fetched by name: a write there rebinds len for every module.
    # (Not run here: it would rebind len in the test process too.)
    for writer in ["import builtins as b\nb.len = lambda v: 0\n\n",
                   "from importlib import import_module\nimport_module('builtins').len = lambda v: 0\n\n",
                   "import sys as s\nsetattr(s.modules['builtins'], 'len', lambda v: 0)\n\n"]:
        [reason] = refused_in(ast.parse(writer + LEN_MAP))
        assert reason.startswith("`len(...)` may not call the builtin: the module's `") and reason.endswith("may bind `len`")


DUMPS_MAP = "def f(xs):\n    out = []\n    for x in xs:\n        out.append(json.dumps(x))\n    return out\n"


def test_a_contract_whose_module_function_the_code_replaces_is_refused(monkeypatch):
    # `json.dumps = repr` in the module, or in the function before the loop: json.dumps is no longer the
    # function its contract describes. In the function it is seen without the module.
    source = "import json\njson.dumps = repr\n\n" + DUMPS_MAP
    assert refused_in(ast.parse(source)) == [
        "`json.dumps` may not be the standard-library json.dumps: `json.dumps = ...` sets or deletes an attribute of "
        "`json`: it may replace the function a contract describes"]
    in_function = "import json\n\n" + DUMPS_MAP.replace("    out = []", "    setattr(json, 'dumps', repr)\n    out = []")
    imported_in_function = DUMPS_MAP.replace("    out = []", "    import json\n    json.dumps = repr\n    out = []")
    for code, patch in [(in_function, "setattr(json, 'dumps', repr)"), (imported_in_function, "json.dumps = ...")]:
        [reason] = refused(code)
        assert reason.endswith(f"`{patch}` sets or deletes an attribute of `json`: it may replace the function a "
                               "contract describes"), reason
    stand_in = types.ModuleType("json")   # the fixture's `json.dumps = repr` must not reach the real module
    stand_in.dumps = json.dumps
    monkeypatch.setitem(sys.modules, "json", stand_in)
    for code in (source, in_function, imported_in_function):
        namespace = {}
        exec(code, namespace)  # our own fixture, not repository code
        assert namespace["f"]([1, "a"]) == ["1", "'a'"] != [json.dumps(1), json.dumps("a")]


def test_a_module_that_only_reads_globals_still_gets_its_builtins():
    reads = ("def hook(name):\n    return globals()[name]\n\ndef known(name):\n    return name in globals() and "
             "globals().get(name) is not None\n\n")
    source = reads + LEN_MAP
    module = ast.parse(source)
    [match] = loop_shapes.find(module.body[-1], module=module)
    assert match["parts"] == {"f": "len(x)"}


# Calls through a name the imports bind to a module, to a function no contract covers (review item F8): before,
# they fell through to the string and collection methods, under an assumption that cannot hold for them.
MODULE_FUNCTIONS = {
    "os.replace renames a file": ("import os\ndef f(pairs):\n    out = []\n    for src, dst in pairs:\n"
                                  "        out.append(os.replace(src, dst))\n    return out\n", "os.replace"),
    "requests.get": ("import requests\ndef f(urls):\n    out = []\n    for u in urls:\n"
                     "        out.append(requests.get(u).status_code)\n    return out\n", "requests.get"),
    "a module the function imports": ("def f(xs):\n    import os.path\n    out = []\n    for x in xs:\n"
                                      "        out.append(os.path.split(x))\n    return out\n", "os.path.split"),
    # Third review (S3): an import inside a `try` at module level binds the name too.
    "os imported in a try (S3)": ("try:\n    import os\nexcept ImportError:\n    pass\n\ndef f(pairs):\n    out = []\n"
                                  "    for src, dst in pairs:\n        out.append(os.replace(src, dst))\n    return out\n",
                                  "os.replace"),
}


@pytest.mark.parametrize("case", sorted(MODULE_FUNCTIONS))
def test_a_module_function_no_contract_covers_is_refused(case, tmp_path):
    source, name = MODULE_FUNCTIONS[case]
    callee = name.rsplit(".", 1)
    for options in ({"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [reason] = refused(source, **options)
        assert reason.startswith(f"`{name.split('.', 1)[0] if case == 'requests.get' else name}"), reason
        assert f"is the module function {name}, which is not one of the library functions" in reason, reason
    if case == "requests.get":   # without the imports `requests` may be any value: its get() is assumed builtin
        [match] = loop_shapes.find(function(source))
        assert loop_shapes.ASSUMPTIONS["methods"] in match["assumptions"]
    else:
        [reason] = refused(source)
        assert callee[0] in reason
    if case == "os.replace renames a file":
        (tmp_path / "a").write_text("")
        assert run(source, [(str(tmp_path / "a"), str(tmp_path / "b"))]) == [None]
        assert sorted(p.name for p in tmp_path.iterdir()) == ["b"]   # an effect the match did not list


# A name the function binds to a module and calls a function through: a module function, never a string or
# collection method, whatever its name (o.replace renames a file).
MODULE_ALIASES = {
    "a plain assignment": ("import os\n\ndef f(xs):\n    o = os\n", "`o = os`"),
    "a parameter's default": ("import os\n\ndef f(xs, o=os):\n", "the default `o=os`"),
    "an entry of sys.modules": ("import sys\n\ndef f(xs):\n    o = sys.modules['os']\n", "`o = sys.modules['os']`"),
    "an alias of an alias": ("import os\n\ndef f(xs):\n    p = os\n    o = p\n", "`o = p`"),
}


@pytest.mark.parametrize("case", sorted(MODULE_ALIASES))
def test_a_call_through_a_name_bound_to_a_module_is_refused(case, tmp_path):
    head, why = MODULE_ALIASES[case]
    source = head + "    out = []\n    for x in xs:\n        out.append(o.replace(x, x + '.bak'))\n    return out\n"
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        assert refused(source, **options) == [f"`o.replace` may be a module function: {why} binds `o` to a module, "
                                              "and no library function the recognizer models is called through it"]
    (tmp_path / "a").write_text("")
    assert run(source, [str(tmp_path / "a")]) == [None]   # not str.replace: the file was renamed
    assert sorted(p.name for p in tmp_path.iterdir()) == ["a.bak"]


class Sink:
    """A file for print(file=...) whose write() changes what the loop reads."""

    def __init__(self):
        self.n = 0

    def write(self, text):
        self.n += 1


# Keyword arguments of output calls (review item F9): print's sep=, end=, flush= and file=sys.stdout or
# sys.stderr, and a logging call's exc_info=, stack_info=, stacklevel= and extra= are covered; nothing else.
OUTPUT_KEYWORDS = {
    "print to the item": ("def f(sinks):\n    out = []\n    for s in sinks:\n        print('seen', file=s)\n"
                          "        out.append(s.n)\n    return out\n",
                          "the output `print('seen', file=s)` writes to `s`, which may not be sys.stdout or sys.stderr"),
    "print with ** arguments": ("def f(xs, opts):\n    out = []\n    for x in xs:\n        print(x, **opts)\n"
                                "        out.append(x)\n    return out\n", "the output `print(x, **opts)` passes `**` arguments"),
    "print to a module named sys that is not sys": ("import mysys as sys\ndef f(xs):\n    out = []\n    for x in xs:\n"
                                                    "        print(x, file=sys.stdout)\n        out.append(x)\n    return out\n",
                                                    "writes to `sys.stdout`, which may not be sys.stdout or sys.stderr"),
    "a logging keyword no contract covers": ("import logging\nlogger = logging.getLogger(__name__)\ndef f(xs):\n"
                                             "    out = []\n    for x in xs:\n        logger.info('x', foo=x)\n"
                                             "        out.append(x)\n    return out\n",
                                             "passes `foo=`, which the output contract does not cover"),
}


@pytest.mark.parametrize("case", sorted(OUTPUT_KEYWORDS))
def test_an_output_keyword_the_output_contract_does_not_cover_is_refused(case):
    source, why = OUTPUT_KEYWORDS[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        if case == "print to a module named sys that is not sys" and not options:
            continue   # without the imports, `sys` is assumed to be the module
        [reason] = refused(source, **options)
        assert why in reason, reason
    if case == "print to the item":
        assert run(source, [Sink(), Sink()]) == [2, 2] != [s.n for s in [Sink(), Sink()]]   # the text, then the end


def test_output_keywords_the_output_contract_covers_are_matched(capsys):
    source = ("import logging\nimport sys\nlogger = logging.getLogger(__name__)\ndef f(xs):\n    out = []\n"
              "    for x in xs:\n        print(x, x, sep='-', end='.', flush=True)\n        print(x, file=sys.stderr)\n"
              "        logger.info('%s', x, exc_info=False, stacklevel=2, extra={'item': x})\n        out.append(x * 2)\n"
              "    return out\n")
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [match] = loop_shapes.find(function(source), **options)
        assert match["parts"] == {"f": "x * 2"} and len(match["effects"]) == 3
    assert run(source, [1, 2]) == [2, 4]
    assert capsys.readouterr().out == "1-1.2-2."


def test_a_break_search_says_it_sets_its_variable():
    # Review item F10: a break search returns nothing; its meaning said "returns f(x) ...".
    source = "def f(xs):\n    v = None\n    for x in xs:\n        if x > 1:\n            v = x\n            break\n    return 'done'\n"
    [match] = loop_shapes.find(function(source))
    assert match["means"] == "v equals f(x) for the first x with p(x), else d (v's value before the loop)"
    assert match["result"] == "v" and match["parts"] == {"p": "x > 1", "f": "x", "d": "None"}
    assert run(source, [1, 2, 3]) == "done"
    [match] = loop_shapes.find(function(FIXTURES["search"][0]))
    assert match["means"] == "returns f(x) for the first x with p(x), else d" and match["result"] is None


# Loops the port refused, matched now (review items O1-O3 and O7-O9; O4-O6 are the duplicate-local tests above):
# the source, the function, the find() options it is matched with, how to call it, and the inputs.
def _call_max(namespace, rows):
    table = namespace["Table"]()
    table.rows = rows
    return table.max(1)


ACCEPTED_ON_REVIEW = {
    "O1 a module the function imports itself": (
        "import json\ndef f(xs):\n    import json\n    out = []\n    for x in xs:\n        out.append(json.loads(x))\n"
        "    return out\n", "f", "all", None, [list(t) for n in range(3) for t in itertools.product(['"a"', "[1]", "2"], repeat=n)]),
    "O2 a loop in an except handler": (
        "def f(xs):\n    try:\n        return int(xs)\n    except TypeError:\n        out = []\n        for x in xs:\n"
        "            y = x * 2\n            out.append(y)\n        return out\n", "f", "all", None,
        [list(t) for n in range(4) for t in itertools.product((-1, 0, 2), repeat=n)]),
    "O2 a loop in a finally block": (
        "def f(xs):\n    try:\n        pass\n    finally:\n        out = []\n        for x in xs:\n            y = x + 1\n"
        "            out.append(y)\n    return out\n", "f", "all", None,
        [list(t) for n in range(4) for t in itertools.product((-1, 0, 2), repeat=n)]),
    "O3 a method named like the builtin it calls": (
        "class Table:\n    def max(self, column):\n        best = -1\n        for row in self.rows:\n"
        "            best = max(best, row[column])\n        return best\n", "max", "module", _call_max,
        [[list(r) for r in t] for n in range(3) for t in itertools.product([(1, 5), (3, -2), (0, 0)], repeat=n)]),
    "O7 the loop variable assigned again before any read": (
        "def f(xs):\n    out = []\n    for x in xs:\n        out.append(x * 2)\n    x = len(out)\n    return out, x\n",
        "f", "all", None, [list(t) for n in range(4) for t in itertools.product((-1, 0, 2), repeat=n)]),
    "O7 a while counter set again after an earlier loop": (
        "def f(lines):\n    total = 0\n    for i in lines:\n        total += i\n    i = 0\n    while i < 3:\n        i += 1\n"
        "    return total + i\n", "f", "all", None, [list(t) for n in range(4) for t in itertools.product((-1, 0, 2), repeat=n)]),
    "O8 a fold step through a local that reads the accumulator": (
        "def f(digits):\n    total = 0\n    for d in digits:\n        shifted = total * 10\n        total = shifted + d\n"
        "    return total\n", "f", "all", None, [list(t) for n in range(5) for t in itertools.product(range(4), repeat=n)]),
    "O9 a nested function's own local named like the loop's": (
        "def f(items):\n    def key(item):\n        name = item.lower()\n        return name\n    names = []\n"
        "    for item in items:\n        name = item.strip()\n        names.append(name)\n    return sorted(names, key=key)\n",
        "f", "all", None, [list(t) for n in range(4) for t in itertools.product([" b", "A ", "c"], repeat=n)]),
    # Third review (OR2): adding a key already seen changes nothing, so the add may follow the test for every item.
    "OR2 a dedup that adds each key after the test": (
        "def f(xs):\n    seen = set()\n    out = []\n    for x in xs:\n        if x % 3 not in seen:\n"
        "            out.append(x)\n        seen.add(x % 3)\n    return out\n", "f", "all", None,
        [list(t) for n in range(5) for t in itertools.product((1, 2, 4, 5, 6), repeat=n)]),
}


@pytest.mark.parametrize("case", sorted(ACCEPTED_ON_REVIEW))
def test_a_loop_refused_before_the_review_is_matched_and_computes_its_claim(case):
    source, name, modes, call, inputs = ACCEPTED_ON_REVIEW[case]
    module = ast.parse(source)
    target = next(n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name == name)
    for options in ({}, {"bindings": bindings(source)}, {"module": module}):
        if modes == "module" and "module" not in options:
            continue   # without the module there is no telling a method from a function that rebinds max
        [match] = loop_shapes.find(target, **options)
    loop, claimed_by = {}, {"functools": functools, "_first_by_key": _first_by_key}
    exec(source, loop)  # our own fixture, not repository code
    exec(rewrite(source, [match]), claimed_by)
    call = call or (lambda namespace, xs: namespace[name](xs))
    for xs in inputs:
        assert outcome(lambda v: call(loop, v), xs) == outcome(lambda v: call(claimed_by, v), xs), (case, xs)


# Review of the port, round 3: more loops matched with a claim the loop does not satisfy, though every listed
# assumption holds. Each test here fails on the recognizer before this round. The first kind: code that runs after
# the loop and reads what it leaves (A1-A7), where the search stopped at a `return` that does not end it.
READ_AFTER_AN_EXIT = {   # source, the name, the arguments, what calling f gives (the name's value shows in it)
    "a continue before the return (A1)": (
        "def f(yss):\n    seen = []\n    x = None\n    for ys in yss:\n        seen.append(x)\n        out = []\n"
        "        for x in ys:\n            out.append(x * 2)\n        if len(out) < 2:\n            continue\n"
        "        return seen, out\n    return seen, None\n", "x", ([[1], [5, 6]],), ([None, 1], [10, 12])),
    "a break before the return (A2)": (
        "def f(yss):\n    x = None\n    for ys in yss:\n        out = []\n        for x in ys:\n"
        "            out.append(x + 1)\n        if len(out) < 3:\n            break\n        return out\n    return x\n",
        "x", ([[1, 2]],), 2),
    "a handler that catches what follows the loop (A3)": (
        "def f(xs, s):\n    out = []\n    x = None\n    try:\n        for x in xs:\n            out.append(x * 2)\n"
        "        n = int(s)\n        return out, n\n    except ValueError:\n        pass\n    return out, x\n",
        "x", ([1, 2, 3], "z"), ([2, 4, 6], 3)),
    "a with that may suppress what follows the loop (A4)": (
        "import contextlib\ndef f(xs, s):\n    out = []\n    x = None\n    with contextlib.suppress(ValueError):\n"
        "        for x in xs:\n            out.append(x * 2)\n        n = int(s)\n        return out, n\n    return out, x\n",
        "x", ([1, 2, 3], "z"), ([2, 4, 6], 3)),
    "a finally that continues (A5)": (
        "def f(yss):\n    seen = []\n    x = None\n    for ys in yss:\n        seen.append(x)\n        try:\n"
        "            out = []\n            for x in ys:\n                out.append(x - 1)\n            return out\n"
        "        finally:\n            continue\n    return seen\n", "x", ([[1, 2], [3]],), [None, 2]),
    "a while loop's counter, continued before the return (A6)": (
        "def f(xss):\n    seen = []\n    i = None\n    for xs in xss:\n        seen.append(i)\n        out = []\n"
        "        i = 0\n        while i < len(xs):\n            out.append(xs[i] * 2)\n            i += 1\n"
        "        if len(out) < 2:\n            continue\n        return seen, out\n    return seen, None\n",
        "i", ([[1], [5, 6]],), ([None, 1], [10, 12])),
    "the function's frame read after the loop (A7)": (
        "import sys\ndef f(xs):\n    out = []\n    for x in xs:\n        out.append(x * 2)\n"
        "    return out, sys._getframe().f_locals.get('x')\n", "x", ([1, 2],), ([2, 4], 2)),
    "a frame taken before the loop, read after it (A7)": (
        "import inspect\ndef f(xs):\n    frame = inspect.currentframe()\n    out = []\n    for x in xs:\n"
        "        out.append(x * 2)\n    return out, frame.f_locals['x']\n", "x", ([1, 2],), ([2, 4], 2)),
}


@pytest.mark.parametrize("case", sorted(READ_AFTER_AN_EXIT))
def test_a_name_read_after_a_return_that_does_not_end_the_function_is_refused(case):
    source, name, arguments, gives = READ_AFTER_AN_EXIT[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        assert refused(source, **options) == [f"`{name}` is set by the loop and may be read after it, where it holds "
                                              "a value the theorem does not describe"]
    assert run(source, *arguments) == gives   # the value left in the name shows; the claim says nothing of it


def test_every_match_assumes_no_code_outside_the_function_reads_its_frame():
    # What the function's own code reads after the loop is checked (A7); a tracer, a debugger or a library that
    # reads its caller's locals cannot be seen, so every match says it assumes there is none.
    for shape, (source, _meaning) in FIXTURES.items():
        [match] = loop_shapes.find(function(source))
        assert loop_shapes.ASSUMPTIONS["frames"] in match["assumptions"], shape


def named(source, name, mode):
    """find()'s matches and refusals for the function `name` in `source`, given nothing, the module's bindings,
    or the module."""
    module = ast.parse(source)
    target = next(n for n in ast.walk(module) if isinstance(n, ast.FunctionDef) and n.name == name)
    options = {"none": {}, "bindings": {"bindings": loop_shapes.module_bindings(module)}, "module": {"module": module}}
    reasons = []
    found = loop_shapes.find(target, refusals=reasons, **options[mode])
    return found, [r["reason"] for r in reasons]


# str.join and bytes.join called unbound, `str.join(sep, it)`: the iterator is the second argument (B1, B2).
UNBOUND_JOINS = {
    "str.join (B1)": ("def f(xs, it):\n    out = []\n    for x in xs:\n        y = str.join(',', it)\n"
                      "        if x in it:\n            out.append(x)\n    return out\n", ["a", "b", "c"], "str.join(',', it)"),
    "bytes.join (B2)": ("def f(xs, it):\n    out = []\n    for x in xs:\n        y = bytes.join(b'', it)\n"
                        "        if x in it:\n            out.append(x)\n    return out\n", [b"a", b"b"], "bytes.join(b'', it)"),
}


@pytest.mark.parametrize("case", sorted(UNBOUND_JOINS))
def test_a_join_called_unbound_uses_up_its_second_argument(case):
    source, items, call = UNBOUND_JOINS[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        assert refused(source, **options) == [f"the claim never evaluates the local `y`, so it leaves out `{call}`, where "
                                              f"`{call}` may change state (join() uses up an iterator)"]
    claimed = (lambda it: [x for x in items if x in it])(iter(items))   # the filter, with the local left out
    assert run(source, items, iter(items)) == [] != claimed == items


def test_a_path_joined_from_the_item_is_not_an_iterator_used_up():
    # os.path.join(cur, part) takes two arguments too, but they are paths: the fold below stays matched (it is
    # distlib's resolve() in pip), and the loop computes its claim.
    source = ("import os\ndef f(path, links):\n    cur = '/'\n    for part in path.split('/'):\n        if part in ('', '.'):\n"
              "            continue\n        cur = links.get(os.path.join(cur, part), os.path.join(cur, part))\n    return cur\n")
    loop, claimed_by = {}, {"functools": functools}
    exec(source, loop)  # our own fixture, not repository code
    for mode in ("none", "bindings", "module"):
        [match], _ = named(source, "f", mode)
        assert match["parts"]["g"] == "links.get(os.path.join(cur, part), os.path.join(cur, part))"
    exec(rewrite(source, [match]), claimed_by)
    for path in ("a/./b", "/a//c", "", "b/a", "./a/b/c"):
        for links in ({}, {"/a": "/z", "/z/b": "/q"}):
            assert loop["f"](path, links) == claimed_by["f"](path, links), (path, links)


TWICE = "class Twice(list):\n    def append(self, v):\n        super().append(v)\n        super().append(v)\n\n"
GROUP_BY_PARITY = "    d = collections.defaultdict(list)\n    for x in xs:\n        d[x % 2].append(x)\n    return dict(d)\n"


def nested(body):
    return "".join("    " + line + "\n" if line else "\n" for line in body.splitlines())


# The defaultdict or its factory, `list`, rebound where the function sees them (C1-C4): each list it makes for a
# missing key is then a Twice, whose append adds the value twice. Given the module, find() refuses; without it the
# claim lists the assumption that fails ("builtins", and "modules" or "defaultdict").
FACTORY_REBOUND = {   # source, the function that calls f, the reason given the module, whether it can run here
    "list bound in the module (C1)": (
        "import collections\n" + TWICE + "list = Twice\n\ndef f(xs):\n" + GROUP_BY_PARITY, "f",
        "`collections.defaultdict(list)` may not pass the builtin `list`: `list` is bound in the module", True),
    "list bound in an enclosing function (C2)": (
        "import collections\n" + TWICE + "def outer(xs):\n    list = Twice\n\n    def f(xs):\n" + nested(GROUP_BY_PARITY)
        + "    return f(xs)\n", "outer",
        "`collections.defaultdict(list)` may not pass the builtin `list`: `list` is bound in an enclosing function", True),
    "defaultdict bound in an enclosing function (C3)": (
        "from collections import defaultdict\nimport collections\n" + TWICE + "def outer(xs):\n"
        "    def defaultdict(factory):\n        return collections.defaultdict(Twice)\n\n    def f(xs):\n"
        "        d = defaultdict(list)\n        for x in xs:\n            d[x % 2].append(x)\n        return dict(d)\n"
        "    return f(xs)\n", "outer",
        "`defaultdict(list)` may not be collections.defaultdict: `defaultdict` is bound in an enclosing function", True),
    "the builtins module through print.__self__ (C4)": (
        "import collections\n" + TWICE + "print.__self__.list = Twice\n\ndef f(xs):\n" + GROUP_BY_PARITY, "f",
        "`collections.defaultdict(list)` may not be collections.defaultdict: the module's `print.__self__.list` may bind "
        "`collections`", False),
    "builtins.__dict__.update (C4)": (
        "import builtins\nimport collections\n" + TWICE + "builtins.__dict__.update(list=Twice)\n\ndef f(xs):\n"
        + GROUP_BY_PARITY, "f", "`collections.defaultdict(list)` may not be collections.defaultdict: the module's "
        "`builtins.__dict__.update(list=Twice)` may bind `collections`", False),
    "exec in the builtins module (C4)": (
        "import builtins\nimport collections\n" + TWICE + "builtins.exec('list = Twice')\n\ndef f(xs):\n" + GROUP_BY_PARITY,
        "f", "`collections.defaultdict(list)` may not be collections.defaultdict: the module's "
        "`builtins.exec('list = Twice')` may bind `collections`", False),
    "the module's __dict__ updated (C4)": (
        "import collections\nimport sys\n" + TWICE + "sys.modules[__name__].__dict__.update(list=Twice)\n\ndef f(xs):\n"
        + GROUP_BY_PARITY, "f", "`collections.defaultdict(list)` may not be collections.defaultdict: the module's "
        "`sys.modules[__name__].__dict__.update(list=Twice)` may bind `collections`", True),
    "the module's locals() written (C4)": (
        "import collections\n" + TWICE + "locals()['list'] = Twice\n\ndef f(xs):\n" + GROUP_BY_PARITY, "f",
        "`collections.defaultdict(list)` may not be collections.defaultdict: the module's `locals()` may bind "
        "`collections`", True),
}


@pytest.mark.parametrize("case", sorted(FACTORY_REBOUND))
def test_a_defaultdict_whose_factory_may_not_be_the_builtin_list_is_refused_or_says_so(case, monkeypatch):
    source, caller, why, runnable = FACTORY_REBOUND[case]
    assert named(source, "f", "module") == ([], [why])
    for mode, starts in (("none", "defaultdict"), ("bindings", "modules")):
        [match], _ = named(source, "f", mode)
        assert {loop_shapes.ASSUMPTIONS["builtins"], loop_shapes.ASSUMPTIONS[starts]} <= set(match["assumptions"]), mode
    if runnable:   # (the others would rebind list in the builtins module of the test process)
        fixture = types.ModuleType("fixture_factory")
        monkeypatch.setitem(sys.modules, "fixture_factory", fixture)
        exec(source, fixture.__dict__)  # our own fixture, not repository code
        assert getattr(fixture, caller)([1, 2, 3]) == {1: [1, 1, 3, 3], 0: [2, 2]} != {1: [1, 3], 0: [2]}


# A builtin or a module name bound in an enclosing function: given the module, find() sees it.
ENCLOSING_REBINDINGS = {   # source, the reason given the module, what outer() gives, what the claim said
    "a builtin bound by an enclosing function": (
        "def outer(xs):\n    len = lambda v: 0\n\n    def f(xs):\n        out = []\n        for x in xs:\n"
        "            out.append(len(x))\n        return out\n    return f(xs)\n",
        "`len(...)` may not call the builtin: `len` is bound in an enclosing function", ["ab", "c"], [0, 0], [2, 1]),
    "a builtin an enclosing function's parameter binds": (
        "def outer(xs, len=lambda v: 0):\n    def f(xs):\n        out = []\n        for x in xs:\n"
        "            out.append(len(x))\n        return out\n    return f(xs)\n",
        "`len(...)` may not call the builtin: `len` is bound in an enclosing function", ["ab", "c"], [0, 0], [2, 1]),
    "a module name an enclosing function imports again": (
        "import json\n\ndef outer(xs):\n    import pickle as json\n\n    def f(xs):\n        out = []\n        for x in xs:\n"
        "            out.append(json.dumps(x))\n        return out\n    return f(xs)\n",
        "`json.dumps` may not be the standard-library json.dumps: `json` is bound in an enclosing function", [1, "a"],
        [pickle.dumps(1), pickle.dumps("a")], ["1", '"a"']),
}


@pytest.mark.parametrize("case", sorted(ENCLOSING_REBINDINGS))
def test_a_name_an_enclosing_function_binds_is_refused_when_the_module_is_given(case):
    source, why, xs, gives, claimed = ENCLOSING_REBINDINGS[case]
    assert named(source, "f", "module") == ([], [why])
    for mode in ("none", "bindings"):   # without the module there is no telling: assumed, and said so
        [match], _ = named(source, "f", mode)
        assert {loop_shapes.ASSUMPTIONS["builtins"], loop_shapes.ASSUMPTIONS["modules"]} & set(match["assumptions"])
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["outer"](xs) == gives != claimed


@pytest.mark.parametrize("case", sorted(ENCLOSING_REBINDINGS))
def test_an_enclosing_function_is_found_for_the_same_function_parsed_again(case):
    # The differential test found this: given the function from one parse of a source and the module from
    # another, find() looked for the functions around it by node identity, found none, and matched. It finds the
    # function in the module by its kind, name and position, so a second parse of the same source counts.
    source, why = ENCLOSING_REBINDINGS[case][:2]
    target = next(n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef) and n.name == "f")
    reasons = []
    assert loop_shapes.find(target, module=ast.parse(source), refusals=reasons) == []
    assert [r["reason"] for r in reasons] == [why]


def test_a_module_that_does_not_hold_the_function_is_an_error():
    # The functions around one, and whether it is a method, come from the module: a module that does not hold
    # the function would hide them, so find() says so rather than guess.
    function = ast.parse("def f(xs):\n    out = []\n    for x in xs:\n        out.append(len(x))\n    return out\n").body[0]
    with pytest.raises(ValueError, match="does not hold the function `f`"):
        loop_shapes.find(function, module=ast.parse("def g():\n    pass\n"))


def test_a_method_does_not_see_the_names_of_its_class_body():
    # A class body's names are not visible in its methods: `len` below is the builtin.
    source = ("class Table:\n    len = staticmethod(lambda v: 0)\n\n    def f(self, xs):\n        out = []\n"
              "        for x in xs:\n            out.append(len(x))\n        return out\n")
    [match], _ = named(source, "f", "module")
    assert match["parts"] == {"f": "len(x)"}
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    assert namespace["Table"]().f(["ab", "c"]) == [2, 1]


# A `finally` or a `with` around a returning search that may raise after the `return` (D1-D3): the exception
# replaces what the claim says calling the function returns.
RETURN_RAISED_OVER = {   # source, the reason, what calling f([1]) raises
    "a finally that calls a function (D1)": (
        "def release():\n    raise RuntimeError('lock not held')\n\ndef f(xs):\n    try:\n        for x in xs:\n"
        "            if x > 0:\n                return True\n        return False\n    finally:\n        release()\n",
        "the `finally` of a `try` around the loop runs `release()` after the `return`: it may raise, which would "
        "replace what the loop returns", RuntimeError),
    "a finally that exits (D2)": (
        "import sys\ndef f(xs):\n    try:\n        for x in xs:\n            if x > 0:\n                return True\n"
        "        return False\n    finally:\n        sys.exit(0)\n",
        "the `finally` of a `try` around the loop runs `sys.exit(0)` after the `return`: it may raise, which would "
        "replace what the loop returns", SystemExit),
    "a with whose exit raises (D3)": (
        "class Closing:\n    def __enter__(self):\n        return self\n\n    def __exit__(self, *exc):\n"
        "        raise RuntimeError('exit')\n\ndef f(xs):\n    with Closing():\n        for x in xs:\n            if x > 0:\n"
        "                return True\n        return False\n",
        "the loop is inside a `with`: its context manager's exit runs after the `return` and may raise, which would "
        "replace what the loop returns", RuntimeError),
}


@pytest.mark.parametrize("case", sorted(RETURN_RAISED_OVER))
def test_a_search_whose_return_code_after_it_may_raise_over_is_refused(case):
    source, why, raises = RETURN_RAISED_OVER[case]
    for mode in ("none", "bindings", "module"):
        assert named(source, "f", mode) == ([], [why]), mode
    namespace = {}
    exec(source, namespace)  # our own fixture, not repository code
    with pytest.raises(raises):
        namespace["f"]([1])   # the claim said it returns True


def test_a_search_in_a_try_whose_finally_only_prints_constants_assumes_the_output_raises_nothing(capsys):
    source = ("def f(xs):\n    try:\n        for x in xs:\n            if x > 1:\n                return x * 10\n"
              "        return None\n    finally:\n        print('done')\n")
    [match] = loop_shapes.find(function(source))
    assert loop_shapes.ASSUMPTIONS["output"] in match["assumptions"]
    assert refused(source.replace("print('done')", "print(len(xs))")) == [
        "the `finally` of a `try` around the loop runs `print(len(xs))` after the `return`: it may raise, which would "
        "replace what the loop returns"]
    assert refused(source.replace("def f(xs):", "def f(xs, print=print):")) == [
        "`print(...)` in the `finally` may not call the builtin: `print` is bound in this function"]


FLIP = ("class Flip:\n    def __init__(self):\n        self.n = 0\n\n    def __bool__(self):\n        self.n += 1\n"
        "        return self.n % 2 == 1\n\n")


def test_a_truth_test_or_a_hash_in_the_body_lists_the_operators_assumption():
    # Review items E1, E2: `y = 1 if x else 0`, read by the test and kept, is copied into p and f, which tests x
    # twice where the loop tests it once. That holds only if the truth test runs no code with effects; with a
    # Flip, whose truth alternates, the loop keeps [1, 1] and the claim [0, 0]. Hashing (`{x}`) is the same.
    filtered = "def f(xs):\n    out = []\n    for x in xs:\n        y = 1 if x else 0\n        if y:\n            out.append(y)\n    return out\n"
    for source, parts in [(filtered, {"f": "1 if x else 0", "p": "1 if x else 0"}),
                          (filtered.replace("out = []", "out = set()").replace("out.append", "out.add"),
                           {"f": "1 if x else 0", "p": "1 if x else 0"}),
                          ("def f(xs):\n    out = []\n    for x in xs:\n        out.append({x})\n    return out\n", {"f": "{x}"}),
                          ("def f(xs):\n    out = []\n    for x in xs:\n        out.append({x: 0})\n    return out\n",
                           {"f": "{x: 0}"})]:
        [match] = loop_shapes.find(function(source))
        assert match["parts"] == parts and loop_shapes.ASSUMPTIONS["operators"] in match["assumptions"], source
    namespace = {}
    exec(FLIP + filtered, namespace)  # our own fixture, not repository code
    flip = namespace["Flip"]
    assert namespace["f"]([flip(), flip()]) == [1, 1]
    assert [(1 if x else 0) for x in [flip(), flip()] if (1 if x else 0)] == [0, 0]   # the claim


# `a = a or x` before `a += ...` (P1, P2): from then on `a` may hold the item itself, which `+=` changes in place.
IN_PLACE_AFTER_A_REBINDING = {   # source, the arguments (L is the item twice, or the item and `ref`)
    "a += x (P1)": ("def f(xs):\n    a = 0\n    for x in xs:\n        a = a or x\n        a += x\n    return a\n", "a += x"),
    "a += [len(ref)] (P2)": ("def f(xs, ref):\n    a = 0\n    for x in xs:\n        a = a or x\n        a += [len(ref)]\n"
                             "    return a\n", "a += [len(ref)]"),
}


@pytest.mark.parametrize("case", sorted(IN_PLACE_AFTER_A_REBINDING))
def test_an_in_place_fold_after_a_binding_that_may_hold_the_item_is_refused(case):
    source, step = IN_PLACE_AFTER_A_REBINDING[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        assert refused(source, **options) == [
            f"`a = a or x` may leave `a` holding an object with in-place operators, or one another name holds, which "
            f"`{step}` would then change in place: an in-place fold is accepted only while every value it holds is "
            "immutable"]
    # The loop changes the item itself; the claimed fold, g = (a or x) + ..., builds new lists and leaves it be.
    item = [1]
    if case == "a += x (P1)":
        assert run(source, [item, item]) == [1, 1, 1, 1] == item
        item = [1]
        assert functools.reduce(lambda a, x: (a or x) + x, [item, item], 0) == [1, 1, 1] and item == [1]
    else:
        assert run(source, [item, [9]], item) == [1, 1, 2] == item
        item = [1]
        assert functools.reduce(lambda a, x: (a or x) + [len(item)], [item, [9]], 0) == [1, 1, 1] and item == [1]


def test_an_in_place_fold_whose_other_bindings_keep_it_immutable_is_still_matched():
    # Every value `a` holds is a new number, string or tuple: `+=` changes nothing in place.
    for start, steps, xs in [("0", "a += x\n        a = a * 2", [1, 2, 3]), ("0", "a = a + x\n        a -= 1", [1, 2]),
                             ("1", "a *= len(x)", ["ab", "c", ""]), ("()", "a = a + (x,)\n        a += (x,)", [1, 2]),
                             ("''", "a += x\n        a = str(a)", ["ab", "c", "d"])]:
        source = f"def f(xs):\n    a = {start}\n    for x in xs:\n        {steps}\n    return a\n"
        [match] = loop_shapes.find(function(source))
        claimed_by = {"functools": functools}
        exec(rewrite(source, [match]), claimed_by)  # our own fixture, not repository code
        assert run(source, xs) == claimed_by["f"](xs), steps


# Two updates of one name merged into one step (M1-M5): `t = t + len(d); t = d[x] + t` read as
# `t = d[x] + (t + len(d))` evaluates the first update after `d[x]`, which may insert a key. The merged step must
# read the name before anything else the second update evaluates.
MERGED_OUT_OF_ORDER = {   # source, the arguments, what the loop gives, the claimed step g(acc, x) and its start
    "M1": ("def f(xs, counts):\n    total = 0\n    for x in xs:\n        total = total + len(counts)\n"
           "        total = counts[x] + total\n    return total\n", "total + len(counts)",
           fresh([1, 2], lambda: collections.defaultdict(int)), 1, lambda counts: lambda t, x: counts[x] + (t + len(counts)), 0),
    "M2": ("def f(xs, table):\n    a = 0\n    for x in xs:\n        a += table[x]\n        a = len(table) + a\n    return a\n",
           "a + table[x]", fresh([1, 2], lambda: collections.defaultdict(int)), 3,
           lambda table: lambda a, x: len(table) + (a + table[x]), 0),
    "M3": ("def f(xs, it):\n    n = 0\n    for x in xs:\n        n = n + (x in it)\n        n = (x in it) * 10 + n\n"
           "    return n\n", "n + (x in it)", fresh([1, 2, 3], lambda: iter([1, 2, 3, 4, 5, 6])), 1,
           lambda it: lambda n, x: (x in it) * 10 + (n + (x in it)), 0),
    "M4": ("def f(xs, counts, total):\n    for x in xs:\n        total = total + len(counts)\n"
           "        total = max(counts[x], total)\n    return total\n", "total + len(counts)",
           fresh([1, 2], lambda: collections.defaultdict(int), 0), 1,
           lambda counts, total: lambda t, x: max(counts[x], t + len(counts)), None),
    "M5": ("def f(xs, table):\n    a = []\n    for x in xs:\n        a = a + [len(table)]\n        a = [table[x]] + a\n"
           "    return a\n", "a + [len(table)]", fresh([1, 2], lambda: collections.defaultdict(int)), [0, 0, 0, 1],
           lambda table: lambda a, x: [table[x]] + (a + [len(table)]), []),
}


@pytest.mark.parametrize("case", sorted(MERGED_OUT_OF_ORDER))
def test_updates_merged_into_one_step_that_would_reorder_what_changes_state_are_refused(case):
    source, earlier, arguments, loop_gives, step, start = MERGED_OUT_OF_ORDER[case]
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [reason] = refused(source, **options)
        assert reason.startswith("merged into `") and f"the update before it, `{earlier}`, would be evaluated where that " \
            "update reads" in reason, reason
    assert run(source, *arguments()) == loop_gives
    xs, *rest = arguments()
    assert functools.reduce(step(*rest), xs, rest[-1] if start is None else start) != loop_gives   # the claim


def test_updates_merged_into_one_step_that_read_the_name_first_are_still_matched():
    # `t = t + len(d); t = t + d[x]`: the second update reads `t` before `d[x]`, so the merged step evaluates the
    # first update where the loop does.
    source = ("def f(xs, counts):\n    total = 0\n    for x in xs:\n        total = total + len(counts)\n"
              "        total = total + counts[x]\n    return total\n")
    [match] = loop_shapes.find(function(source))
    assert match["parts"] == {"g": "total + len(counts) + counts[x]", "init": "0"}
    claimed_by = {"functools": functools}
    exec(rewrite(source, [match]), claimed_by)  # our own fixture, not repository code
    for xs in ([], [1], [1, 2, 1], [3, 0, 3]):
        for table in ({}, {1: 4}):
            states = [(f(xs, counts), dict(counts)) for f, counts in
                      ((lambda *a: run(source, *a), collections.defaultdict(int, table)),
                       (claimed_by["f"], collections.defaultdict(int, table)))]
            assert states[0] == states[1], (xs, table, states)


def test_a_while_loop_whose_claim_names_a_rebound_range_is_refused_when_the_module_is_given():
    # The claim reads the loop as `for i in range(n)`, the builtin range, which the module rebinds (S1).
    source = ("range = lambda n: [0]\n\ndef f(n):\n    t = 0\n    i = 0\n    while i < n:\n        t = t + i\n"
              "        i += 1\n    return t\n")
    assert named(source, "f", "module") == ([], ["the claim iterates `range(n)`, and `range` here may not be the "
                                                 "builtin: `range` is bound in the module"])
    [match], _ = named(source, "f", "none")   # the claim's range is the builtin: the loop never called the module's
    assert run(source, 3) == 3 == sum(builtins.range(3))


def test_a_slice_is_no_key():
    # `d[x:x + 1] = x` assigns to a slice (S2): no dict build, and no claim with a key that is not an expression.
    for source in ("def f(xs):\n    d = {}\n    for x in xs:\n        d[x:x + 1] = x\n    return d\n",
                   "def f(xs):\n    d = collections.defaultdict(list)\n    for x in xs:\n        d[x:, 0].append(x)\n"
                   "    return d\n"):
        for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
            refused(source, **options)


def test_module_bindings_include_imports_inside_if_and_try_at_module_level():
    module = ast.parse("try:\n    import simplejson as json\nexcept ImportError:\n    import json\nif True:\n"
                       "    from os import path\n\ndef g():\n    import re\n")
    assert loop_shapes.module_bindings(module) == {"json": "json", "path": "os.path"}


def test_a_module_that_only_reads_its_locals_still_gets_its_builtins():
    source = "HERE = locals().get('__name__')\nKNOWN = 'len' in locals()\n\n" + LEN_MAP
    module = ast.parse(source)
    [match] = loop_shapes.find(module.body[-1], module=module)
    assert match["parts"] == {"f": "len(x)"}


def test_a_local_moved_past_an_in_test_stays_refused():
    # Review item OR1, refused on purpose: `name = x.strip(); if x in allowed: out.append(name)` claims
    # [x.strip() for x in xs if x in allowed], which strips after the test. `in` may run a generator's code, and
    # no listed assumption says that code leaves x alone: here it changes the bytearray x before the claim strips it.
    source = ("def f(xs, allowed):\n    out = []\n    for x in xs:\n        name = x.strip()\n        if x in allowed:\n"
              "            out.append(name)\n    return out\n")
    for options in ({}, {"bindings": bindings(source)}, {"module": ast.parse(source)}):
        [reason] = refused(source, **options)
        assert reason.startswith("the claim evaluates the local `name` = `x.strip()` where it is read, not where the "
                                 "loop sets it, while `x in allowed` may change state"), reason

    def allowed(x):
        x.extend(b" !")
        yield x

    x = bytearray(b" a ")
    assert run(source, [x], allowed(x)) == [bytearray(b"a")]
    x = bytearray(b" a ")
    assert [x.strip() for x in [x] if x in allowed(x)] == [bytearray(b"a  !")]   # the claim


def test_a_dedup_that_adds_before_the_test_or_appends_every_item_is_not_a_dedup():
    for body in ("        seen.add(x % 3)\n        if x % 3 not in seen:\n            out.append(x)\n",
                 "        if x % 3 not in seen:\n            seen.add(x % 3)\n        out.append(x)\n"):
        source = "def f(xs):\n    seen = set()\n    out = []\n    for x in xs:\n" + body + "    return out\n"
        assert [m["shape"] for m in loop_shapes.find(function(source))] == [], body


# Replaying the third review's differential cases on the repaired recognizer left two holes, closed here. First, a
# fold's start reads an object that code between the start and the loop may change: the claim evaluates the start
# where the loop is, so `a = len(t)` is no start once anything in between may change `t`.
START_CHANGED_BEFORE_THE_LOOP = {   # what runs between `a = len(t)` and the loop, with u the same list as t
    "t bound again": "t = [9, 9]",
    "t changed in place": "t.append(9)",
    "t passed to a function": "grow(t)",
    "t changed through another name": "u.append(9)",
    "a call that reaches t": "more()",
}


@pytest.mark.parametrize("between", sorted(START_CHANGED_BEFORE_THE_LOOP))
def test_a_start_that_code_before_the_loop_may_change_is_not_taken_as_the_start(between):
    source = ("def grow(v):\n    v.append(9)\n\n\ndef f(xs, t, u, more):\n    a = len(t)\n    "
              + START_CHANGED_BEFORE_THE_LOOP[between] + "\n    for x in xs:\n        a = a + x\n    return a\n")
    module = ast.parse(source)
    for options in ({}, {"bindings": bindings(source)}, {"module": module}):
        [match] = loop_shapes.find(module.body[-1], **options)
        assert match["parts"] == {"g": "a + x"} and loop_shapes.ASSUMPTIONS["existing"] in match["assumptions"]
    loop, claimed_by = {}, {"functools": functools}
    exec(source, loop)  # our own fixture, not repository code
    exec(rewrite(source, [match]), claimed_by)

    def call(namespace):
        t = [1, 2, 3]
        return namespace["f"]([1, 2], t, t, lambda: t.append(9)), len(t)

    assert call(loop) == call(claimed_by) == (6, 3 if between == "t bound again" else 4)
    start_read_at_the_loop = {"functools": functools}
    exec(source.replace("    for x in xs:\n        a = a + x\n", "    a = functools.reduce(lambda a, x: a + x, xs, len(t))\n"),
         start_read_at_the_loop)
    assert call(start_read_at_the_loop)[0] in (5, 7)   # what the claim said before: not what the loop gives


def test_a_start_is_kept_when_only_literals_are_bound_before_the_loop():
    source = ("def f(xs, t):\n    a = len(t)\n    n = 0\n    seen: set = {1, -2}\n    pass\n"
              "    for x in xs:\n        a = a + x\n    return a, n, seen\n")
    [match] = loop_shapes.find(function(source))
    assert match["parts"] == {"g": "a + x", "init": "len(t)"}
    source = "def f(xs, more):\n    seen = set()\n    more()\n    out = []\n    for x in xs:\n" \
             "        if x not in seen:\n            seen.add(x)\n            out.append(x)\n    return out\n"
    assert [m["shape"] for m in loop_shapes.find(function(source))] == ["dedup"]   # set() reads no object


def test_a_split_loop_whose_accumulator_held_a_value_assumes_the_other_part_does_not_read_it():
    # Second, a loop split in two: `acc` held a value before the loop, and appending to it changes len(t) when the
    # caller passes one list as both. Neither part's own assumptions said so; both now list pair_alias.
    source = ("def f(xs, t, acc):\n    out = []\n    for x in xs:\n        out.append(len(t))\n        acc.append(x)\n"
              "    return out\n")
    module = ast.parse(source)
    for options in ({}, {"bindings": bindings(source)}, {"module": module}):
        matches = loop_shapes.find(module.body[0], **options)
        assert [m["result"] for m in matches] == ["out", "acc"]
        assert all(loop_shapes.ASSUMPTIONS["pair_alias"] in m["assumptions"] for m in matches)
    loop, claimed_by = {}, {"functools": functools}
    exec(source, loop)  # our own fixture, not repository code
    exec(rewrite(source, matches), claimed_by)
    assert loop["f"]([7, 8, 9], [], []) == claimed_by["f"]([7, 8, 9], [], []) == [0, 0, 0]
    same, other = [], []
    assert loop["f"]([7, 8, 9], same, same) == [0, 1, 2] and claimed_by["f"]([7, 8, 9], other, other) == [0, 0, 0]
    source = source.replace("t, acc):\n    out = []", "t):\n    acc = []\n    out = []")   # a new list: no assumption
    assert not any(loop_shapes.ASSUMPTIONS["pair_alias"] in m["assumptions"] for m in loop_shapes.find(function(source)))
