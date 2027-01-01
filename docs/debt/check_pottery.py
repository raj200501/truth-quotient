"""pottery (from PyPI) under TLC: its lock on several Redis servers, and its numbers that always grow.

  python docs/debt/check_pottery.py FOLDER      needs $TQ_TLA_JAR

FOLDER has pottery and redis, unpacked, and typing_extensions in rq_needs.  pottery asks all servers at once, and goes on when most have answered.
Here any of the commands that are under way may be the next to be done, also one that nobody waits for any more.

The lock is checked as in check_locks.py.  For the numbers of NextID, two clients take one each from three servers, or one takes two if nothing fails:

  Unique   no number is given twice
  Grow     a number is bigger than all that were given before it was asked for"""
import argparse
import collections
import importlib
import os
import re
import subprocess
import sys
import tempfile
import threading
import types

import check_locks


class Task:
    def __init__(self, what, name):
        self.what, self.name, self.out, self.error = what, name, None, None

    def __repr__(self):
        return f"{self.name}={self.out}{type(self.error).__name__ if self.error else ''}"

    def fire(self, error):
        try:
            self.out = self.what()
        except error as e:
            self.error = e

    def result(self):
        if self.error:
            raise self.error
        return self.out


def show(x):
    if isinstance(x, (set, frozenset)):
        return "{" + ",".join(sorted(map(show, x))) + "}"
    if isinstance(x, (list, tuple)):
        return "[" + ",".join(map(show, x)) + "]"
    return repr(x) if isinstance(x, (int, float, str, bytes, type(None), Task)) else type(x).__name__ if isinstance(x, Exception) else ""


class Pottery:
    servers = 3
    expire = True

    def __init__(self, folder, name):
        for module in [m for m in sys.modules if m.split(".")[0] == "redis"]:
            del sys.modules[module]
        for package in ("redis", "rq_needs", "pottery"):
            sys.path.insert(0, os.path.join(os.path.abspath(folder), package))
        package = sys.modules["pottery"] = types.ModuleType("pottery")   # without all the rest of pottery
        package.__path__ = [os.path.join(os.path.abspath(folder), "pottery", "pottery")]
        import redis
        self.error, self.now = redis.RedisError, threading.local()
        self.module = importlib.import_module("pottery." + name)
        self.module.logger = types.SimpleNamespace(exception=lambda *_: None, info=lambda *_: None)
        self.module.__tq__ = "site"
        library = self

        class Executor:
            def __enter__(self):
                self.tasks = []
                return self

            def submit(self, what, *args, **kwargs):
                self.tasks.append(Task(lambda: what(*args, **kwargs), f"{len(self.tasks)}{getattr(what, '__name__', 'script')}{args}{kwargs.get('args', '')}{kwargs.get('client', '')}"))
                return self.tasks[-1]

            def __exit__(self, *_):   # what is still under way goes on, as in pottery's BailOutExecutor
                library.now.client.later += [t for t in self.tasks if t.out is None and t.error is None and library.matters(t)]

        def as_completed(futures):
            client = library.now.client
            waits = sorted(futures, key=lambda t: t.name)
            while waits:
                at = client.call("pick", 0, len(waits) + len(client.later))
                if at < len(waits):
                    task = waits.pop(at)
                    task.fire(library.error)
                    if task.out is None:
                        task.out = False
                    yield task
                else:
                    client.later.pop(at - len(waits)).fire(library.error)
        self.module.BailOutExecutor = Executor
        self.module.concurrent = types.SimpleNamespace(futures=types.SimpleNamespace(as_completed=as_completed))

    def matters(self, task):
        """Whether a command that nobody waits for any more still changes something"""
        return not re.match(r"\dget\(", task.name)

    def seen(self, names):
        return repr(sorted((k, show(v)) for k, v in names.items() if k not in ("self", "executor", "client", "library")) + [repr(v) for k, v in names.items() if k == "timer"])

    def finish(self, client):
        while client.later:
            client.later.pop(client.call("pick", 0, len(client.later))).fire(self.error)


class Server(check_locks.Server):
    def __hash__(self):
        return self.number


class Lock(Pottery):
    def __init__(self, folder):
        super().__init__(folder, "redlock")

    def use(self, client):
        m, self.now.client = self.module, client

        class Timer:
            def __enter__(self):
                client.time()
                self.late = 0
                return self

            def __repr__(self):
                return f"late={self.late}"

            def __exit__(self, *_):
                pass

            def elapsed(self):
                self.late = self.late or client.call("clock")   # once late, always late
                return 1e9 * self.late
        m.ContextTimer = Timer
        m.time, m.random = types.SimpleNamespace(sleep=lambda _: None), types.SimpleNamespace(uniform=lambda a, b: 0)
        m.uuid = types.SimpleNamespace(uuid4=lambda: f"client{client.me}")
        m.Redlock._acquired_script = m.Redlock._extend_script = staticmethod(lambda **_: None)
        m.Redlock._release_script = staticmethod(lambda keys, args, client: client.client.call("delete", client.number))
        lock = m.Redlock(key="x", masters={Server(client, n + 1) for n in range(3)})
        got = lock.acquire(blocking=False)
        if got:
            client.call("work")
            try:
                lock.release()
            except m.ReleaseUnlockedLock:   # its time was over
                pass
        self.finish(client)
        return got


class Numbers(Pottery):
    def __init__(self, folder, takes):
        super().__init__(folder, "nextid")
        self.takes = takes

    def use(self, client):
        self.now.client = client
        m = self.module

        class Store(Server):
            def get(self, key):
                return str(client.call("read", self.number)).encode()
        m.NextID._set_id_script = staticmethod(lambda keys, args, client: client.client.call("raise", client.number, args[0]) or None)
        numbers = m.NextID(key="x", masters={Store(client, n + 1) for n in range(3)}, num_tries=1)
        for _ in range(self.takes[client.me - 1]):
            client.call("asks")
            try:
                client.call("has", 0, next(numbers))
            except m.QuorumNotAchieved:
                client.call("none")
        self.finish(client)
        return True


def search(table, can):
    """All states of two clients that take numbers.  given: the numbers so far; least: the biggest one when a client asked"""
    n = len(table.start)
    first = (tuple(table.start), (0, 0, 0), frozenset(), (0,) * n, frozenset(), False, None)
    come, todo, found = {first: None}, collections.deque([first]), {}
    put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
    while todo:
        s = todo.popleft()
        at, stores, given, least, down, forgot, bad = s
        if bad:
            if bad not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[bad] = steps[::-1]
            continue
        new = []
        for i, place in ((i, p) for i in range(n) for p in check_locks.picked(table, at[i])):
            op, server, extra = table.request(place)
            go = lambda answer, **now: new.append(((i, op, server, extra, answer), (put(at, i, table.step(place, answer)), now.get("stores", stores), now.get("given", given),   # noqa: E731
                                                                                 now.get("least", least), down, forgot, now.get("bad"))))
            if server and server in down:
                go(9)
            elif op == "read":
                go(stores[server - 1])
            elif op == "raise":
                go(extra, stores=put(stores, server - 1, extra)) if stores[server - 1] < extra else go(0)
            elif op == "asks":
                go(1, least=put(least, i, max(given, default=0)))
            elif op == "has":
                go(1, given=given | {extra}, bad="Unique" if extra in given else "Grow" if extra <= least[i] else None)
            elif op == "none":
                go(1)
        for k in range(1, 4):
            if "Down" in can and not down:
                new.append(((None, "server goes down", k, 0, 0), (at, stores, given, least, frozenset({k}), forgot, None)))
            if "Restart" in can and not forgot:
                new.append(((None, "server restarts with nothing", k, 0, 0), (at, put(stores, k - 1, 0), given, least, down, True, None)))
        for step, t in new:
            if t not in come:
                come[t] = (s, step)
                todo.append(t)
        if len(come) > 4000000:
            raise RuntimeError("too many states")
    return len(come), found


def module(table):
    places = range(1, len(table.places) + 1)
    ways = {p: [] for p in places}
    for (p, answer), q in sorted(table.steps.items()):
        ways[p].append(f"{answer} :> {q}")
    return f"""---- MODULE Numbers ----
(* Written by check_pottery.py: Ask and Way are what pottery's own code does. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Down, Restart
Clients == 1..{len(table.start)}
Servers == 1..3
Ask == <<{', '.join('<<"%s", %d, %d>>' % table.request(p) for p in places)}>>
Way == <<{', '.join('(' + ' @@ '.join(w) + ')' if w else '<<>>' for w in ways.values())}>>
Most(S) == IF S = {{}} THEN 0 ELSE CHOOSE x \\in S : \\A y \\in S : y <= x

VARIABLES at, stores, given, least, down, forgot, bad
vars == <<at, stores, given, least, down, forgot, bad>>
Init == at = <<{', '.join(map(str, table.start))}>> /\\ stores = <<0, 0, 0>> /\\ given = {{}} /\\ least = [c \\in Clients |-> 0] /\\ down = {{}} /\\ forgot = FALSE /\\ bad = ""
Goes(c, p, answer) == at' = [at EXCEPT ![c] = Way[p][answer]]
Does(c, p) == LET q == Ask[p] IN
  /\\ q[1] \\notin {{"end", "raised"}} /\\ UNCHANGED <<down, forgot>>
  /\\ IF q[2] \\in down THEN Goes(c, p, 9) /\\ UNCHANGED <<stores, given, least, bad>>
     ELSE CASE q[1] = "read" -> Goes(c, p, stores[q[2]]) /\\ UNCHANGED <<stores, given, least, bad>>
            [] q[1] = "raise" -> /\\ UNCHANGED <<given, least, bad>>
                                 /\\ IF stores[q[2]] < q[3] THEN Goes(c, p, q[3]) /\\ stores' = [stores EXCEPT ![q[2]] = q[3]] ELSE Goes(c, p, 0) /\\ UNCHANGED stores
            [] q[1] = "asks" -> Goes(c, p, 1) /\\ least' = [least EXCEPT ![c] = Most(given)] /\\ UNCHANGED <<stores, given, bad>>
            [] q[1] = "has" -> Goes(c, p, 1) /\\ given' = given \\union {{q[3]}} /\\ UNCHANGED <<stores, least>>
                               /\\ bad' = IF q[3] \\in given THEN "Unique" ELSE IF q[3] <= least[c] THEN "Grow" ELSE ""
            [] q[1] = "none" -> Goes(c, p, 1) /\\ UNCHANGED <<stores, given, least, bad>>
\\* Any of the commands that are under way may be the next: which one, and that it is done, is one step.
Turn(c) == IF Ask[at[c]][1] = "pick" THEN \\E a \\in 0..(Ask[at[c]][3] - 1) : Does(c, Way[at[c]][a]) ELSE Does(c, at[c])
GoesDown(k) == Down /\\ down = {{}} /\\ down' = {{k}} /\\ UNCHANGED <<at, stores, given, least, forgot, bad>>
Forgets(k) == Restart /\\ ~forgot /\\ forgot' = TRUE /\\ stores' = [stores EXCEPT ![k] = 0] /\\ UNCHANGED <<at, given, least, down, bad>>
Next == bad = "" /\\ ((\\E c \\in Clients : Turn(c)) \\/ \\E k \\in Servers : GoesDown(k) \\/ Forgets(k))
Spec == Init /\\ [][Next]_vars
Unique == bad # "Unique"
Grow == bad # "Grow"
====
"""


def tlc(jar, text, can, rules):
    config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nCONSTANTS\n" + "".join(f"  {c} = {str(c in can).upper()}\n" for c in ("Down", "Restart")) + "".join(f"INVARIANT {r}\n" for r in rules)
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Numbers.tla", text), ("Numbers.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx3g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "2", "Numbers.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-300:])
    return int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", "")), broken and broken[1]


def words(step):
    i, op, server, extra, answer = step
    if i is None:
        return op.replace("server", f"server {server}")
    return f"client {i + 1} " + {"read": f"reads {answer} on server {server}", "raise": f"{'sets' if answer else 'can not set'} server {server} to {extra}", "asks": "asks for a number", "has": f"has number {extra}",
                                 "none": "gets none"}[op] if answer != 9 else f"client {i + 1} asks server {server}, which is down"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("what", nargs="?", choices=("lock", "numbers"))
    parser.add_argument("--case", type=int, help="only this one")
    parser.add_argument("--clients", type=int, default=2)
    args = parser.parse_args()
    wrong, only = 0, lambda cases: cases if args.case is None else cases[args.case:args.case + 1]
    if args.what != "numbers":
        wrong += check_locks.check(args, [("pottery Redlock, 3 servers", Lock(args.folder), only([(), ("Slow",), ("Down",), ("Restart",)]))])
    for can in only([(), ("Down",), ("Restart",)]) if args.what != "lock" else ():
        takes = (2, 1) if not can else (1,) * args.clients   # with a failure, more is too much
        table = check_locks.Table(Numbers(args.folder, takes), args.clients)
        states, found = search(table, can)
        assert {"has", "end"} <= {table.request(p)[0] for p in range(1, len(table.places) + 1)}, "no client ever got a number"
        text = module(table)
        there, broken = tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in ("Unique", "Grow") if r not in found])
        if broken or there != states or any(tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        when = {(): "all goes well", ("Down",): "one server may go down", ("Restart",): "one server may restart and forget"}[can]
        print(f"{'FAILS' if found else 'holds'}  pottery NextID, 3 servers, {' and '.join(map(str, takes))} by 2 clients, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in ("Unique", "Grow")) + f" ({states:,} states)")
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in steps:
                if step[1] != "pick":
                    print(f"         {words(step)}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
