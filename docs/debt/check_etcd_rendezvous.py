"""PyTorch's other rendezvous, on etcd, under TLC: a lock that expires, a compare-and-set, and a lease for each node.

  python docs/debt/check_etcd_rendezvous.py FOLDER [--nodes 2] [--min 2] [--versions 2] [--plant] [--large]     needs $TQ_TLA_JAR

FOLDER has PyTorch's etcd_rendezvous.py; neither the rest of PyTorch nor etcd is needed.

What a node does is not written down by hand: EtcdRendezvous.rendezvous_barrier() runs, is stopped at every call to etcd, and is given each
answer that etcd can give there.  Where it then stands is told by its frames and their variables.  TLC gets these steps as a table, and
if it comes to an answer that is not in the table, that step is run and added.  Written by hand are etcd itself (keys, compare-and-set, keys that
expire), and what may happen: a key with a time limit may expire whenever nobody renews it, a wait may end at any time."""
import argparse
import importlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import types

LATE = 1000000   # added to an answer: the time for more nodes to join is over
PLANTED = [   # (what, least number of nodes, old, new); one version
    ("joining doesn't compare", 1, 'prev_value=active_version.value,\n                    ttl=set_ttl,', 'prev_value=None,\n                    ttl=set_ttl,'),
    ("closing the round doesn't compare", 1, 'value=json.dumps(state),\n                        prev_value=active_version.value,', 'value=json.dumps(state),\n                        prev_value=None,'),
    ("the rank is counted from the wrong end", 2, 'this_rank = len(state["participants"])\n', 'this_rank = self._num_max_workers - len(state["participants"]) - 1\n')]


class Halt(BaseException):
    pass


class Result:
    def __init__(self, value, children=()):
        self.value, self.children, self.etcd_index = value, children, 0

    def __repr__(self):
        return f"R({self.value!r})"


class Lease:
    def __init__(self, key):
        self.key, self.stopped = key, False

    def set(self):
        self.stopped = True

    def __repr__(self):
        return f"L({self.key},{self.stopped})"


def load(folder, change=None):
    for name in [n for n in sys.modules if n == "torch" or n.startswith("torch.")]:
        del sys.modules[name]
    base = "torch.distributed.elastic.rendezvous"
    for name in ("torch", "torch.distributed", "torch.distributed.elastic", base, base + ".etcd_store", base + ".utils"):
        sys.modules[name] = types.ModuleType(name)
    package = sys.modules[base]
    package.__path__ = []
    for name in ("RendezvousError", "RendezvousHandler", "RendezvousInfo", "RendezvousParameters", "RendezvousStoreInfo"):
        setattr(package, name, type(name, (Exception,), {}))
    for name in ("RendezvousClosedError", "RendezvousTimeoutError"):
        setattr(package, name, type(name, (package.RendezvousError,), {}))
    sys.modules[base + ".etcd_store"].cas_delay = lambda: None
    sys.modules[base + ".etcd_store"].EtcdStore = sys.modules[base + ".utils"].parse_rendezvous_endpoint = None
    etcd = types.ModuleType("etcd")
    for name in ("EtcdKeyNotFound", "EtcdCompareFailed", "EtcdAlreadyExist", "EtcdEventIndexCleared", "EtcdWatchTimedOut"):
        setattr(etcd, name, type(name, (Exception,), {}))
    etcd.Client = None
    sys.modules["etcd"] = etcd
    module = types.ModuleType(base + ".etcd_rendezvous")
    module.__package__ = base
    with open(os.path.join(folder, "etcd_rendezvous.py"), encoding="utf-8") as handle:
        text = handle.read()
    if change:
        assert text.count(change[0]) == 1, change
        text = text.replace(*change)
    sys.modules[module.__name__] = module
    exec(compile(text, "etcd_rendezvous.py", "exec"), module.__dict__)
    module.logger.setLevel("CRITICAL")
    return module, etcd


class Node:
    """One run of rendezvous_barrier(), which stops at each call to etcd."""

    def __init__(self, module, etcd, least, most, lease):
        self.etcd, self.module, self.now = etcd, module, 0
        self.go, self.rests, self.answer, self.at, self.machines = threading.Semaphore(0), threading.Semaphore(0), None, None, ()
        module.time = types.SimpleNamespace(time=lambda: self.now, sleep=lambda _: None)
        r = self.r = module.EtcdRendezvous.__new__(module.EtcdRendezvous)
        r.client, r._prefix, r._run_id, r._num_min_workers, r._num_max_workers, r._timeout, r._last_call_timeout = self, "/", "x", least, most, 1e12, 30
        r._lease_run_id_stop, r._lease_this_rank_stop = None, lease
        r.setup_lease_renewal = lambda path, ttl: Lease(path)
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        self.rests.acquire()

    def run(self):
        try:
            got = self.r.rendezvous_barrier()
            self.at = ("done", (int(got[0]), got[1], got[2], repr(self.r._lease_this_rank_stop)))
        except Halt:
            return
        except Exception as error:
            self.at = ("error", type(error).__name__)
        self.rests.release()

    def call(self, *request):
        frame, where = sys._getframe(2), []
        last_call = False
        while frame.f_code.co_name != "run":
            last_call |= frame.f_code.co_name == "handle_join_last_call" and frame.f_locals["deadline"] > self.now
            seen = {k: (v - self.now > 0 if type(v) in (int, float) and "deadline" in k else v) for k, v in frame.f_locals.items() if k not in ("self", "timeout", "overall_timeout")}
            where.append((frame.f_code.co_name, frame.f_lasti, repr(sorted(seen.items(), key=lambda p: p[0]))))
            frame = frame.f_back
        self.at = ("call", (request, last_call, tuple(where), repr(self.r._lease_this_rank_stop)))
        self.rests.release()
        self.go.acquire()
        if self.answer is None:
            raise Halt
        late, answer = divmod(self.answer, LATE)
        self.now += 1000 * late
        return answer

    def give(self, answer):
        self.answer = answer
        self.go.release()
        self.rests.acquire()

    def halt(self):
        if self.at[0] == "call":
            self.answer = None
            self.go.release()
        self.thread.join()

    def failed(self, answer):
        if answer != 1:
            raise self.etcd.EtcdKeyNotFound if answer == 2 else self.etcd.EtcdCompareFailed

    def name(self, key):
        return key.replace("//", "/").removeprefix("/run_x/rdzv").strip("/")

    # etcd's client, as far as it is used
    def write(self, key, value, prevExist=None, ttl=None, dir=False):
        name = self.name(key)
        if dir:
            if self.call("mkdir", int(name[2:])) != 1:
                raise self.etcd.EtcdAlreadyExist
        else:
            assert name == "active_version" and prevExist is False
            if self.call("create", value, bool(ttl)) != 1:
                raise self.etcd.EtcdAlreadyExist
        return Result(value)

    def get(self, key):
        name = self.name(key)
        if name == "version_counter":
            return Result(str(self.call("count")))
        if name == "active_version":
            got = self.call("get")
            if not got:
                raise self.etcd.EtcdKeyNotFound
            return Result(VALUES[got - 1])
        v = int(name[2:])
        got = self.call("list", v)
        return Result(None, [types.SimpleNamespace(key=f"/run_x/rdzv/v_{v}/rank_{i}") for i in range(8) if got >> i & 1])

    def update(self, result):
        self.failed(self.call("bump", int(result.value)))

    def test_and_set(self, key, value, prev_value, ttl=None):
        assert self.name(key) == "active_version"
        self.failed(self.call("cas", value, prev_value, bool(ttl)))
        return Result(value)

    def set(self, key, value, ttl=None):
        v, rank = re.fullmatch(r"v_(\d+)/rank_(\d+)", self.name(key)).groups()
        self.call("lease", int(v), int(rank))

    def delete(self, key, prevValue):
        self.failed(self.call("delete", prevValue))

    def watch(self, key, index=None, recursive=None, timeout=None):
        self.call("watch")


VALUES = []


def value(text):
    if text is None:
        return 0
    if text not in VALUES:
        VALUES.append(text)
    return VALUES.index(text) + 1


def waiting(number):
    return json.loads(VALUES[number - 1]).get("num_workers_waiting", 0)


class Table:
    """Where a node can stand, and how each answer moves it on"""

    def __init__(self, folder, least, most, change=None):
        self.module, self.etcd = load(folder, change)
        self.least, self.most = least, most
        self.places, self.ids, self.ways, self.steps, self.runs = [], {}, [], {}, 0
        self.first = {}
        self.start = self.begin(None)

    def begin(self, lease):
        if lease not in self.first:
            node = self.node(lease)
            self.first[lease] = self.number(node, lease, ())
            node.halt()
        return self.first[lease]

    def node(self, lease):
        self.runs += 1
        m = lease and re.match(r"L\((.*),(True|False)\)", lease)
        return Node(self.module, self.etcd, self.least, self.most, Lease(m[1]) if m else None)

    def number(self, node, lease, way):
        if node.at not in self.ids:
            self.places.append(node.at)
            self.ways.append((lease, way))
            self.ids[node.at] = len(self.places)
        return self.ids[node.at]

    def step(self, place, answer):
        if (place, answer) not in self.steps:
            lease, way = self.ways[place - 1]
            node = self.node(lease)
            for a in way:
                node.give(a)
            assert node.at == self.places[place - 1], "PyTorch's code went another way on the same answers"
            node.give(answer)
            self.steps[place, answer] = self.number(node, lease, (*way, answer))
            node.halt()
        return self.steps[place, answer]

    def renews(self, place):
        """(version, rank) of the lease that a node there renews"""
        m = re.match(r"L\(.*/v_(\d+)/rank_(\d+),False\)", self.places[place - 1][1][-1])
        return m and (int(m[1]), int(m[2]))


def explore(table, nodes, versions, can, most=3000000):
    """All states, by a search here: this finds which answers are needed.  (number of states, whether the rules hold)"""
    first = (0, False, 0, frozenset(), (table.start,) * nodes, ("run",) * nodes, False)
    seen, todo, good = {first}, [first], True
    while todo:
        s = todo.pop()
        active, short, count, leases, at, phase, again = s
        new = []
        if active and short:
            new.append((0, False, count, leases, at, phase, again))
        kept = {table.renews(p) for p, f in zip(at, phase) if f != "out"}
        new += [(active, short, count, leases - {k}, at, phase, again) for k in leases if k not in kept or "Slow" in can]
        put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
        for i, place in enumerate(at):
            if phase[i] == "out":
                continue
            if "Crash" in can:
                new.append((active, short, count, leases, at, put(phase, i, "out"), again))
            kind, what = table.places[place - 1]
            if kind == "done" and "Again" in can and not again:
                new.append((active, short, count, leases, put(at, i, table.begin(what[3])), phase, True))
            if kind != "call":
                continue
            (op, *a), last_call = what[0], what[1]
            n, answer = (active, short, count, leases), 1
            if op == "create":
                n, answer = (n, 0) if active else ((value(a[0]), a[1], count, leases), 1)
            elif op == "count":
                answer = count
            elif op == "get":
                answer = active
            elif op == "bump":
                n, answer = ((active, short, count + 1, leases), 1) if a[0] == count + 1 else (n, 0)
            elif op == "cas":
                answer = 2 if not active else int(a[1] is None or value(a[1]) == active)
                n = (value(a[0]), a[2], count, leases) if answer == 1 else n
            elif op == "lease":
                n = (active, short, count, leases | {(a[0], a[1])})
            elif op == "list":
                answer = sum(1 << r for v, r in leases if v == a[0])
            elif op == "delete":
                answer = 2 if not active else int(value(a[0]) == active)
                n = (0, False, count, leases) if answer == 1 else n
            if n[2] > versions or n[0] and waiting(n[0]) > 2:
                continue   # so far and no further
            for late in (0, LATE) if last_call else (0,):
                new.append((*n, put(at, i, table.step(place, answer + late)), phase, again))
        for t in new:
            both = sorted(zip(t[4], t[5]))   # nodes have no names here, so their order says nothing
            t = (*t[:4], tuple(b[0] for b in both), tuple(b[1] for b in both), t[6])
            if t not in seen:
                seen.add(t)
                todo.append(t)
                got = [table.places[p - 1][1] for p, f in zip(t[4], t[5]) if f != "out" and table.places[p - 1][0] == "done"]
                good &= all(0 <= r < n for _, r, n, _ in got) and all(x[0] != y[0] or x[1] != y[1] and x[2] == y[2] for k, x in enumerate(got) for y in got[:k])
        if len(seen) > most:
            return None, good
    return len(seen), good


CASES = [("all nodes start and stay up", ()), ("a node may crash", ("Crash",)), ("a node may ask for the next round", ("Again",)),
         ("a lease may end though its node is alive", ("Slow",)), ("all of these", ("Crash", "Again", "Slow"))]


def module(table, nodes, versions):
    """The same as TLA+, with etcd written once more, and the steps of PyTorch's code as a table"""
    def request(place):
        kind, what = place
        if kind != "call":
            return '<<"' + kind + '", ' + (f"{what[0]}, {what[1]}, {what[2]}>>" if kind == "done" else "0, 0, 0>>")
        op, *a = what[0]
        a = {"create": lambda: (value(a[0]), int(a[1]), 0), "cas": lambda: (value(a[0]), int(a[2]), value(a[1])), "delete": lambda: (value(a[0]), 0, 0)}.get(op, lambda: (*a, 0, 0, 0)[:3])()
        return f'<<"{op}", {a[0]}, {a[1]}, {a[2]}>>'
    places = range(1, len(table.places) + 1)
    requests = ", ".join(request(p) for p in table.places)   # may number another value, so first
    ways = {p: [] for p in places}
    for (p, answer), q in sorted(table.steps.items()):
        ways[p].append(f"<<{answer}, {q}>>")
    again = [table.first.get(p[1][3], 0) if p[0] == "done" else 0 for p in table.places]
    renews = [table.renews(p) or (0, 0) if table.places[p - 1][0] != "error" else (0, 0) for p in places]
    return f"""---- MODULE Etcd ----
(* Written by check_etcd_rendezvous.py: Request, Way, Renews and Again are what PyTorch's own code does. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Crash, Again, Slow, Nodes
Request == <<{requests}>>
Way == <<{", ".join("{" + ", ".join(w) + "}" for w in ways.values())}>>
Renews == <<{", ".join(f"<<{v}, {r}>>" for v, r in renews)}>>
Afresh == <<{", ".join(map(str, again))}>>
Waiting == <<{", ".join(str(waiting(n + 1)) for n in range(len(VALUES)))}>>
Late == {LATE}

VARIABLES active, short, count, leases, at, out, again
vars == <<active, short, count, leases, at, out, again>>
Init == active = 0 /\\ short = FALSE /\\ count = 0 /\\ leases = {{}} /\\ at = [n \\in Nodes |-> {table.start}] /\\ out = {{}} /\\ again = FALSE

Etcd(a, s, c, l) == /\\ c <= {versions} /\\ (IF a = 0 THEN TRUE ELSE Waiting[a] <= 2)
                    /\\ active' = a /\\ short' = s /\\ count' = c /\\ leases' = l
Same == Etcd(active, short, count, leases)
RECURSIVE Bits(_, _)
Bits(v, r) == IF r < 0 THEN 0 ELSE (IF <<v, r>> \\in leases THEN 2 ^ r ELSE 0) + Bits(v, r - 1)

\\* The node gets this answer, and goes on.  An answer that the table doesn't have is said, and the table gets it.
Goes(n, answer) == IF \\E w \\in Way[at[n]] : w[1] = answer
                   THEN \\E w \\in Way[at[n]] : w[1] % Late = answer /\\ at' = [at EXCEPT ![n] = w[2]] /\\ UNCHANGED <<out, again>>
                   ELSE PrintT(<<"no such answer", at[n], answer>>) /\\ FALSE
Inside(a, c) == c <= {versions} /\\ (IF a = 0 THEN TRUE ELSE Waiting[a] <= 2)
Put(n, a, s, c, l, answer) == Inside(a, c) /\\ Etcd(a, s, c, l) /\\ Goes(n, answer)
Turn(n) == LET q == Request[at[n]] IN
  /\\ n \\notin out
  /\\ CASE q[1] = "create" -> IF active # 0 THEN Put(n, active, short, count, leases, 0) ELSE Put(n, q[2], q[3] = 1, count, leases, 1)
       [] q[1] = "count" -> Put(n, active, short, count, leases, count)
       [] q[1] = "get" -> Put(n, active, short, count, leases, active)
       [] q[1] = "bump" -> IF q[2] = count + 1 THEN Put(n, active, short, count + 1, leases, 1) ELSE Put(n, active, short, count, leases, 0)
       [] q[1] = "cas" -> IF active = 0 THEN Put(n, active, short, count, leases, 2)
                          ELSE IF q[4] \\in {{0, active}} THEN Put(n, q[2], q[3] = 1, count, leases, 1) ELSE Put(n, active, short, count, leases, 0)
       [] q[1] = "lease" -> Put(n, active, short, count, leases \\union {{<<q[2], q[3]>>}}, 1)
       [] q[1] = "list" -> Put(n, active, short, count, leases, Bits(q[2], 7))
       [] q[1] = "delete" -> IF active = 0 THEN Put(n, active, short, count, leases, 2)
                             ELSE IF q[2] = active THEN Put(n, 0, FALSE, count, leases, 1) ELSE Put(n, active, short, count, leases, 0)
       [] q[1] \\in {{"mkdir", "watch"}} -> Put(n, active, short, count, leases, 1)
       [] q[1] \\in {{"done", "error"}} -> FALSE
Expire == active # 0 /\\ short /\\ Etcd(0, FALSE, count, leases) /\\ UNCHANGED <<at, out, again>>
End == \\E l \\in leases : /\\ Slow \\/ \\A n \\in Nodes \\ out : Renews[at[n]] # l
                         /\\ Etcd(active, short, count, leases \\ {{l}}) /\\ UNCHANGED <<at, out, again>>
Down(n) == Crash /\\ n \\notin out /\\ out' = out \\union {{n}} /\\ Same /\\ UNCHANGED <<at, again>>
Ask(n) == /\\ Again /\\ ~again /\\ n \\notin out /\\ Request[at[n]][1] = "done" /\\ again' = TRUE
          /\\ at' = [at EXCEPT ![n] = Afresh[at[n]]] /\\ Same /\\ UNCHANGED out
Next == Expire \\/ End \\/ \\E n \\in Nodes : Turn(n) \\/ Down(n) \\/ Ask(n)
Spec == Init /\\ [][Next]_vars
Alike == Permutations(Nodes)

Has == {{n \\in Nodes \\ out : Request[at[n]][1] = "done"}}
Agree == \\A n \\in Has : LET a == Request[at[n]] IN
           a[3] \\in 0..(a[4] - 1) /\\ \\A m \\in Has \\ {{n}} : LET b == Request[at[m]] IN a[2] = b[2] => a[3] # b[3] /\\ a[4] = b[4]
====
""".replace("\\\\", "\\")


def tlc(jar, text, nodes, can):
    config = ("SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANT Agree\nSYMMETRY Alike\nCONSTANTS\n" + "".join(f"  {c} = {str(c in can).upper()}\n" for c in ("Crash", "Again", "Slow"))
              + "  Nodes = {" + ", ".join(f"n{i}" for i in range(nodes)) + "}\n")
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Etcd.tla", text), ("Etcd.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx6g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "2", "Etcd.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=1800)
    holds = "No error has been found" in run.stdout
    lacks = {(int(p), int(a)) for p, a in re.findall(r'"no such answer",\s*(\d+),\s*(\d+)', run.stdout)}
    if lacks and holds:
        return None, lacks
    if not holds and "Invariant Agree is violated" not in run.stdout:
        raise RuntimeError(run.stdout[-2500:] + run.stderr[-500:])
    return int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", "")), holds


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--nodes", type=int, default=2)
    parser.add_argument("--min", type=int, default=2)
    parser.add_argument("--versions", type=int, default=2)
    parser.add_argument("--plant", action="store_true", help="put known mistakes into PyTorch's code: each has to be found")
    parser.add_argument("--large", action="store_true", help="only without trouble and with crashes: for 3 nodes, and takes some minutes")
    args = parser.parse_args()
    wrong = 0
    for what, least, *change in PLANTED if args.plant else [("PyTorch's code as it is", args.min)]:
        versions = 1 if args.plant else args.versions
        print(f"{what}, {args.nodes} nodes, at least {least}, {versions} version{'s' * (versions > 1)}")
        for words, can in CASES[-1:] if args.plant else CASES[:2] if args.large else CASES:
            VALUES.clear()
            table = Table(args.folder, least, args.nodes, change)
            here, good = explore(table, args.nodes, versions, can)
            states, holds = tlc(os.environ["TQ_TLA_JAR"], module(table, args.nodes, versions), args.nodes, can)
            while states is None:   # too many states for the search here, and TLC came to answers that it hadn't seen
                print(f"    {len(holds)} more steps of the code", file=sys.stderr, flush=True)
                for place, answer in sorted(holds):
                    for late in (0, LATE) if table.places[place - 1][1][1] else (0,):
                        table.step(place, answer + late)
                states, holds = tlc(os.environ["TQ_TLA_JAR"], module(table, args.nodes, versions), args.nodes, can)
            agree = good or not holds if here is None else holds == good and (not holds or states == here)
            wrong += not agree or holds == args.plant
            print(f"  {'holds' if holds else 'FAILS'}, if {words}: {states:,} states, {len(table.steps)} different steps of the code" + ("" if agree else f"  THE SEARCH IN PYTHON SAYS {good}, {here or 0:,} states") + (" (by TLC alone)" if here is None else ""), flush=True)
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
