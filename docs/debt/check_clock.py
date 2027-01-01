"""The hybrid logical clock of hlcpy: is the time after a message later than both the clock's own and the message's, and is it still so on the wire?

  python docs/debt/check_clock.py FOLDER      FOLDER has the package hlcpy; needs TLC and Rattle, as `tq debt` does

1. HLC.merge() and sync(), written out as functions of ints (below), are compared with the class itself on small times.
2. TLC tries, and Rattle proves, that the new time is later than both old ones.
3. What to_bytes() sends is compared for one clock that goes on: its times have to go up there too."""
import itertools
import os
import sys
import types

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from tq.debt import cli, rattle   # noqa: E402
from tq.debt.model import Module   # noqa: E402

# Without the `+ 1` of the logical part when the time is not new, as the proof doesn't take arithmetic: x + 1 > y is x >= y.
MERGE = """    nanos = c
    if e > nanos:
        nanos = e
    if w > nanos:
        nanos = w
    if nanos == e and nanos == c:
        if el > cl:
            logical = el
        else:
            logical = cl
    elif nanos == c:
        logical = cl
    elif nanos == e:
        logical = el
    else:
        logical = 0
"""
SYNC = """    nanos = c
    if w > nanos:
        nanos = w
    if nanos == c:
        logical = cl
    else:
        logical = 0
"""
OWN, OTHER = "(nanos > c or (nanos == c and logical >= cl))", "(nanos > e or (nanos == e and logical >= el))"
LAWS = {"merge_is_later": ("c: int, cl: int, e: int, el: int, w: int", MERGE, f"{OWN} and {OTHER}"), "sync_is_later": ("c: int, cl: int, w: int", SYNC, OWN)}


def main():
    sys.path.insert(0, os.path.abspath(sys.argv[1]))
    sys.modules.setdefault("iso8601", types.SimpleNamespace(parse_date=None))   # only for clocks as text
    import hlcpy
    wall = [0]
    hlcpy.time = types.SimpleNamespace(time_ns=lambda: wall[0])
    space = {}
    exec("def merge(c, cl, e, el, w):\n" + MERGE + "    return nanos, logical + (nanos == c or nanos == e)\ndef sync(c, cl, w):\n" + SYNC + "    return nanos, logical + (nanos == c)\n", space)
    for c, cl, e, el, w in itertools.product(range(4), range(3), range(4), range(3), range(4)):
        wall[0] = w
        x, y = hlcpy.HLC(c, cl), hlcpy.HLC(c, cl)
        x.merge(hlcpy.HLC(e, el))
        y.sync()
        assert x.tuple() == space["merge"](c, cl, e, el, w) and y.tuple() == space["sync"](c, cl, w), "the functions here are not what hlcpy does"
    env, bad = os.environ.get, 0
    prover = rattle.Prover(env("TQ_RATTLE"), env("TQ_BAZEL", "bazelisk"), env("TQ_RATTLE_WORKSPACE", os.path.expanduser("~/.cache/tq/rattle")), env("TQ_BAZEL_ROOT"))
    checker = cli.Checker(env("TQ_TLA_JAR"), prover, None)
    for name, (params, body, law) in LAWS.items():
        head = f"def {name}({params}) -> bool:\n"
        r = checker.check(Module(f"{head}{body}    return {law}\n"), Module(f"{head}    return True\n"), name)
        print(f"{r['verdict']:<8} {name}: {r['why'] or r.get('bounded')}")
        bad += r["verdict"] != "proved"
    clock, last = hlcpy.HLC(), None
    for wall[0] in (1_400_000, 1_400_000, 1_600_000):
        clock.sync()
        sent = hlcpy.HLC.from_bytes(clock.to_bytes()).tuple()
        print(f"{'BACK' if last and sent <= last else 'ok':<8} the clock is at {clock.tuple()} and sends {sent}")
        last = sent
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
