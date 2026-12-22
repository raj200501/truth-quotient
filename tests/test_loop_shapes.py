"""Generic loop shapes: Lean proofs, the recognizer, and a check that each recognized loop computes what its theorem says."""
import ast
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
    "count by two": "def f(xs):\n    n = 0\n    for x in xs:\n        if x:\n            n += 2\n    return n\n",
    "let with unknown call": "def f(xs):\n    out = []\n    for x in xs:\n        y = g(x)\n        out.append(1)\n    return out\n",
    "let rebinds accumulator": "def f(xs):\n    out = []\n    for x in xs:\n        out = [x]\n        out.append(x)\n    return out\n",
    "accumulator used in between": "def f(xs):\n    out = []\n    out.append(0)\n    for x in xs:\n        out.append(x)\n    return out\n",
    "break search reads its result": "def f(xs):\n    hit = 0\n    for x in xs:\n        if x > hit:\n            hit = x\n            break\n    return hit\n",
    "keyword argument": "def f(xs):\n    out = []\n    for x in xs:\n        out.append(sorted(x, reverse=True))\n    return out\n",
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


def function(source):
    return ast.parse(source).body[0]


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
    assert loop_shapes.find(function(NEAR_MISSES[reason])) == []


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
