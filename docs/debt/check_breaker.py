"""Circuit breakers (circuitbreaker and pybreaker, from PyPI) under TLC: does the state machine behave, whatever the order of successes, failures and the passing of time?

  python docs/debt/check_breaker.py FOLDER      needs $TQ_TLA_JAR

FOLDER has circuitbreaker and pybreaker (in cb/), unpacked.  The breaker (threshold 2, a timeout to recover) is driven by its own code: a call that succeeds, one that fails, and time that goes on past the timeout.  Each event is applied to a real breaker from every state that comes up, so the state machine is read out of the library, not written by hand, and TLC goes through it.  The rules:
  Trips    once it is closed, it opens only after the failures reach the threshold
  Blocks   while it is open and the timeout has not passed, a call is blocked (not let through to the backend)
  Recovers after the timeout and a call that succeeds, it is closed again
  Legal    the state is always one of closed, open, half-open"""
import os
import re
import subprocess
import sys
import tempfile
import types


class Circuitbreaker:
    name = "circuitbreaker 2.3.0"

    def __init__(self):
        import circuitbreaker
        self.module = circuitbreaker
        self.now = [1000.0]
        circuitbreaker.monotonic = lambda: self.now[0]

    def make(self):
        return self.module.CircuitBreaker(failure_threshold=2, recovery_timeout=10)

    def state(self, b):
        return {"closed": "C", "open": "O", "half_open": "H"}[b.state]

    def step(self, b, event):
        """Apply the event; return whether a call reached the backend"""
        if event == "tick":
            if b._state == self.module.STATE_OPEN:
                b._opened = self.now[0] - b._recovery_timeout - 1   # the timeout has passed
            return False
        if b.opened:   # the wrapper blocks before calling
            return False
        try:
            with b:
                if event == "fail":
                    raise ValueError
        except ValueError:
            pass
        return True

    def restore(self, b, snap):
        b._state, b._failure_count, b._opened = snap


class Pybreaker:
    name = "pybreaker 1.4.1"

    def __init__(self):
        import pybreaker
        self.module = pybreaker
        self.now = [__import__("datetime").datetime(2030, 1, 1, tzinfo=__import__("datetime").timezone.utc)]
        pybreaker.datetime = types.SimpleNamespace(now=lambda tz=None: self.now[0], min=__import__("datetime").datetime.min)

    def make(self):
        return self.module.CircuitBreaker(fail_max=2, reset_timeout=10)

    def state(self, b):
        name = b.current_state
        if name == "open":   # pybreaker keeps the name "open" after the timeout elapses; treat that as half-open, as circuitbreaker does
            import datetime
            opened = b._state_storage.opened_at
            if opened and self.now[0] >= opened + datetime.timedelta(seconds=b.reset_timeout):
                return "H"
        return {"closed": "C", "open": "O", "half-open": "H"}[name]

    def step(self, b, event):
        import datetime
        if event == "tick":
            if b._state_storage._state == self.module.STATE_OPEN and b._state_storage.opened_at:
                b._state_storage._opened_at = self.now[0] - datetime.timedelta(seconds=b.reset_timeout + 1)
            return False

        def func():
            if event == "fail":
                raise ValueError
        try:
            b.call(func)
            return True
        except ValueError:
            return True
        except self.module.CircuitBreakerError:
            return False

    def restore(self, b, snap):
        b._state_storage._state, b._state_storage._fail_counter, b._state_storage._opened_at, name = snap
        b._state = {"closed": self.module.CircuitClosedState, "open": self.module.CircuitOpenState, "half-open": self.module.CircuitHalfOpenState}[name](b)


def snapshot(library, b):
    if isinstance(library, Circuitbreaker):
        return (b._state, min(b._failure_count, b._failure_threshold), b._opened)   # only reaching the threshold matters
    s = b._state_storage
    return (s._state, min(s._fail_counter, b.fail_max), s._opened_at, b.current_state)


def explore(library):
    """{node: [(event, reached_backend, node)]}, start node.  A node is (state, the breaker's innards)."""
    b = library.make()
    start = (library.state(b), snapshot(library, b))
    goes, todo, seen = {}, [start], {start}
    while todo:
        node = todo.pop()
        _, snap = node
        goes[node] = []
        for event in ("ok", "fail", "tick"):
            library.restore(b, snap)
            reached = library.step(b, event)
            after = (library.state(b), snapshot(library, b))
            goes[node].append((event, reached, after))
            if after not in seen:
                seen.add(after)
                todo.append(after)
    return start, goes


def tlc(start, goes):
    number = {n: i + 1 for i, n in enumerate(goes)}
    ev = {"ok": 0, "fail": 1, "tick": 2}
    state = {n: n[0] for n in goes}
    rows = ", ".join("{" + ", ".join(f"<<{ev[e]}, {1 if reached else 0}, {number[t]}>>" for e, reached, t in goes[n]) + "}" for n in goes)
    C = "".join("1" if state[n] == "C" else "0" for n in goes)
    O = "".join("1" if state[n] == "O" else "0" for n in goes)
    H = "".join("1" if state[n] == "H" else "0" for n in goes)
    text = f"""---- MODULE Breaker ----
(* Written by check_breaker.py: Goes[n] is the events from node n: <<event (0 ok,1 fail,2 tick), reached backend, next node>>. St[n] is 1 where the state is that letter. *)
EXTENDS Integers
Goes == <<{rows}>>
IsC == <<{', '.join(C)}>>
IsO == <<{', '.join(O)}>>
IsH == <<{', '.join(H)}>>
VARIABLES at, fails, blocked, recovered, opened_after
vars == <<at, fails, blocked, recovered, opened_after>>
Init == at = {number[start]} /\\ fails = 0 /\\ blocked = TRUE /\\ recovered = TRUE /\\ opened_after = TRUE
Next == \\E e \\in Goes[at] :
  /\\ at' = e[3]
  /\\ fails' = (IF e[1] = 1 /\\ IsC[at] = 1 THEN (IF fails + 1 > 2 THEN 2 ELSE fails + 1) ELSE IF IsC[at] = 1 /\\ e[1] = 0 THEN 0 ELSE fails)
  (* when it opens straight from closed, it must be because the failures reached 2 *)
  /\\ opened_after' = (opened_after /\\ (~(IsC[at] = 1 /\\ IsO[e[3]] = 1) \\/ fails + 1 >= 2))
  (* while open, no event lets a call reach the backend *)
  /\\ blocked' = (blocked /\\ (~(IsO[at] = 1) \\/ e[2] = 0))
  (* from half-open, a success closes it *)
  /\\ recovered' = (recovered /\\ (~(IsH[at] = 1 /\\ e[1] = 0) \\/ IsC[e[3]] = 1))
Spec == Init /\\ [][Next]_vars
Legal == at \\in 1..{len(goes)}
Trips == opened_after
Blocks == blocked
Recovers == recovered
====
"""
    names = ("Legal", "Trips", "Blocks", "Recovers")
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Breaker.tla", text), ("Breaker.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\n" + "".join(f"INVARIANT {r}\n" for r in names))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Breaker.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    states = int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", ""))
    return states, broken and broken[1], names


def main():
    for package in ("cb/circuitbreaker", "cb/pybreaker"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    wrong = 0
    for library in (Circuitbreaker(), Pybreaker()):
        start, goes = explore(library)
        assert any(reached for n in goes for _, reached, _ in goes[n]) and any(n[0] == "O" for n in goes), library.name
        states, broken, names = tlc(start, goes)
        print(f"{'FAILS' if broken else 'holds'}  {library.name}: " + ", ".join(f"{r} {'fails' if broken == r else 'holds'}" for r in names) + f" ({len(goes)} nodes, {states} states)")
        if broken:
            wrong += 1
    return wrong


if __name__ == "__main__":
    sys.exit(main())
