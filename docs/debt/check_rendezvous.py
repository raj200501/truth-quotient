"""PyTorch's elastic rendezvous, by which machines agree on who takes part in a training run and with which rank, under TLC.

  python docs/debt/check_rendezvous.py FOLDER [--nodes 3] [--min 2]     needs $TQ_TLA_JAR

FOLDER has PyTorch's dynamic_rendezvous.py, api.py and utils.py (torch/distributed/elastic/rendezvous); the rest of PyTorch isn't needed.

Nothing of the protocol is written down by hand.  What a node does with what it reads is found by running PyTorch's own classes, once
for every state, node and choice of who looks dead, and TLC gets that as a table.  Written by hand are only the store (one record, with
compare-and-set), and that nodes take turns in any order.  A heartbeat is fresh or too old, and a write may also fail for no reason, as
it does when only a heartbeat has changed."""
import argparse
import datetime
import importlib
import itertools
import os
import pickle
import re
import subprocess
import sys
import tempfile
import threading
import types

CASES = [   # (what may happen, its name in the module)
    ("all nodes start and stay up", ()),
    ("a node may crash", ("Crash",)),
    ("a node may time out", ("Late",)),
    ("a node that has its rank may ask for the next round", ("Restart",)),
    ("a node may look dead and be alive", ("Suspect",))]


def load(folder):
    """PyTorch's module, with stand-ins for what it imports from the rest of PyTorch"""
    for name in ("torch", "torch.distributed", "torch.distributed.elastic", "torch.distributed.elastic.events", "torch.distributed.elastic.utils",
                 "torch.distributed.elastic.utils.distributed", "torch.distributed.elastic.rendezvous"):
        sys.modules[name] = types.ModuleType(name)
    root, events = sys.modules["torch.distributed"], sys.modules["torch.distributed.elastic.events"]
    sys.modules["torch"].distributed = root
    root.Store = root.PrefixStore = root.TCPStore = object
    events.construct_and_record_rdzv_event = lambda **_: None
    events.NodeState = types.SimpleNamespace(RUNNING=0, SUCCEEDED=1, FAILED=2)
    sys.modules["torch.distributed.elastic.utils.distributed"].get_free_port = None
    sys.modules["torch.distributed.elastic.rendezvous"].__path__ = [folder]
    module = importlib.import_module("torch.distributed.elastic.rendezvous.dynamic_rendezvous")
    module.get_method_name = lambda depth=2: ""   # for the log only, and slow
    module._delay = lambda seconds: None
    return module


class Stop(BaseException):
    pass


class Machine:
    """What one node does with what it reads, by PyTorch's code"""

    def __init__(self, folder, nodes, least):
        m = self.m = load(folder)
        self.nodes = [m._NodeDesc(f"node{i}", 100, 0) for i in range(nodes)]
        self.settings = m.RendezvousSettings("run", least, nodes, m.RendezvousTimeout(), datetime.timedelta(seconds=5), 3)
        self.now = datetime.datetime.now(datetime.timezone.utc)
        if "utcnow" in open(os.path.join(folder, "dynamic_rendezvous.py"), encoding="utf-8").read():
            self.now = self.now.replace(tzinfo=None)   # the older versions have times without a zone
        self.soon, self.ago = self.now + datetime.timedelta(days=1), self.now - datetime.timedelta(days=1)
        self.ids, self.states = {}, []
        self.empty = self.number(m._RendezvousState())

    def number(self, state):
        at = self.nodes.index
        key = (state.round, state.complete, state.deadline is not None, tuple(sorted((at(n), r) for n, r in state.participants.items())),
               tuple(sorted(map(at, state.wait_list))), tuple(sorted(map(at, state.redundancy_list))), tuple(sorted(map(at, state.last_heartbeats))))
        if key not in self.ids:
            self.states.append(key)
            self.ids[key] = len(self.states)
        return self.ids[key]

    def state(self, number, dead, passed):
        s, n = self.m._RendezvousState(), self.nodes
        s.round, s.complete, deadline, participants, waiting, spare, beats = self.states[number - 1]
        s.deadline = (self.ago if passed else self.soon) if deadline else None
        s.participants = {n[i]: r for i, r in participants}
        s.wait_list, s.redundancy_list = {n[i] for i in waiting}, {n[i] for i in spare}
        s.last_heartbeats = {n[i]: self.ago if i in dead else self.soon for i in beats}
        return s

    def act(self, op, number, node, dead, passed, late):
        """(what the node does, the state that it then has)"""
        m, read = self.m, []

        class Backend:
            def get_state(_):
                if read:
                    raise Stop("wait")
                read.append(1)
                return pickle.dumps(self.state(number, dead, passed)), b"token"

            def set_state(_, state, token=None):
                raise Stop("write", state)
        holder = m._BackendRendezvousStateHolder(Backend(), self.settings, 0)
        executor = m._DistributedRendezvousOpExecutor(self.nodes[node], holder, self.settings)
        try:
            executor.run(m._RendezvousExitOp() if op == "exit" else m._RendezvousJoinOp(), self.deadline(late), lambda _: self.deadline(late))
            return "done", self.number(holder.state)
        except Stop as stop:
            return stop.args[0], self.number(pickle.loads(stop.args[1])) if len(stop.args) > 1 else 0
        except (m.RendezvousTimeoutError, m.RendezvousClosedError):
            return "error", 0

    def deadline(self, late):
        return self.m.time.monotonic() + (-1 if late else 1e6)

    def table(self, rounds):
        """{(op, node, state): {(what, new state, who looks dead, late)}} for all states that can come up"""
        out, at = {}, 0
        while at < len(self.states):
            at += 1
            _, _, deadline, _, _, _, beats = self.states[at - 1]
            for op, node in itertools.product(("exit", "join"), range(len(self.nodes))):
                found = out[op, node, at] = set()
                if self.states[at - 1][0] >= rounds:
                    continue
                others = [b for b in beats if b != node]
                for size in range(len(others) + 1):
                    for dead in itertools.combinations(others, size):
                        for passed, late in itertools.product((False, True) if deadline else (False,), (False, True)):
                            found.add((*self.act(op, at, node, dead, passed, late), dead, late))
        return out


def module(machine, table):
    n = len(machine.nodes)
    world = [dict(s[3]) for s in machine.states]
    say = lambda o: f'<<"{o[0]}", {o[1]}, {{{", ".join(str(d + 1) for d in o[2])}}}, {str(o[3]).upper()}>>'   # noqa: E731
    rows = {op: ",\n".join("<<" + ", ".join("{" + ", ".join(sorted(map(say, table[op, i, s]))) + "}" for s in range(1, len(machine.states) + 1)) + ">>" for i in range(n)) for op in ("exit", "join")}
    return f"""---- MODULE Rendezvous ----
(* Written by check_rendezvous.py: the tables are what PyTorch's own code does. *)
EXTENDS Integers, FiniteSets
CONSTANTS Crash, Late, Restart, Suspect
Nodes == 1..{n}
Exit == <<{rows['exit']}>>
Join == <<{rows['join']}>>
Round == <<{', '.join(str(s[0]) for s in machine.states)}>>
Size == <<{', '.join(str(len(w)) for w in world)}>>
Rank == <<{', '.join('<<' + ', '.join(str(w.get(i, -1)) for i in range(n)) + '>>' for w in world)}>>

VARIABLES store, phase, token, mine, got, again, last
vars == <<store, phase, token, mine, got, again, last>>
Init == /\\ store = {machine.empty} /\\ phase = [i \\in Nodes |-> "join"] /\\ token = [i \\in Nodes |-> {machine.empty}] /\\ mine = [i \\in Nodes |-> 0]
        /\\ got = [i \\in Nodes |-> 0] /\\ again = FALSE /\\ last = <<"start", 0, FALSE, {{}}, FALSE>>

Put(i, p, t, m) == phase' = [phase EXCEPT ![i] = p] /\\ token' = [token EXCEPT ![i] = t] /\\ mine' = [mine EXCEPT ![i] = m]

\\* The node sends its change, if it has one, gets the newest state back, and decides.
Turn(i) == /\\ phase[i] \\in {{"exit", "join"}}
           /\\ \\E now \\in IF mine[i] # 0 /\\ token[i] = store THEN {{mine[i], store}} ELSE {{store}} :
                /\\ store' = now
                /\\ \\E o \\in (IF phase[i] = "exit" THEN Exit ELSE Join)[i][now] :
                     /\\ Late \\/ ~o[4]
                     /\\ Suspect \\/ \\A d \\in o[3] : phase[d] = "out"
                     /\\ last' = <<"turn", i, now = mine[i], o[3], o[4]>>
                     /\\ CASE o[1] = "write" -> Put(i, phase[i], now, o[2]) /\\ UNCHANGED got
                          [] o[1] = "wait" -> Put(i, phase[i], now, 0) /\\ UNCHANGED got
                          [] o[1] = "error" -> Put(i, "out", now, 0) /\\ UNCHANGED got
                          [] o[1] = "done" /\\ phase[i] = "exit" -> Put(i, "join", now, 0) /\\ UNCHANGED got
                          [] o[1] = "done" /\\ phase[i] = "join" -> Put(i, "done", now, 0) /\\ got' = [got EXCEPT ![i] = o[2]]
           /\\ UNCHANGED again
Down(i) == Crash /\\ phase[i] # "out" /\\ phase' = [phase EXCEPT ![i] = "out"] /\\ last' = <<"crash", i, FALSE, {{}}, FALSE>> /\\ UNCHANGED <<store, token, mine, got, again>>
Ask(i) == /\\ Restart /\\ ~again /\\ phase[i] = "done" /\\ phase' = [phase EXCEPT ![i] = "exit"] /\\ again' = TRUE
          /\\ last' = <<"again", i, FALSE, {{}}, FALSE>> /\\ UNCHANGED <<store, token, mine, got>>
Next == \\E i \\in Nodes : Turn(i) \\/ Down(i) \\/ Ask(i)
Spec == Init /\\ [][Next]_vars
View == <<store, phase, token, mine, got, again>>

Has == {{i \\in Nodes : phase[i] = "done"}}
InRange == \\A i \\in Has : Rank[got[i]][i] \\in 0..(Size[got[i]] - 1)
OneRankEach == \\A i, j \\in Has : i # j /\\ Round[got[i]] = Round[got[j]] => Rank[got[i]][i] # Rank[got[j]][j]
SameSize == \\A i, j \\in Has : Round[got[i]] = Round[got[j]] => Size[got[i]] = Size[got[j]]
====
"""


def replay(machine, steps, last_call, pause=0.0):
    """{node: (rank, number of nodes)} after these turns, by PyTorch's classes with one thread for each node and a real compare-and-set on
    the bytes.  No table and no TLC.  All nodes have one clock: a turn takes a second, and `pause` seconds go by after a crash."""
    m, store, clock = machine.m, [None], [machine.now]

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return clock[0]
        utcnow = now
    m.datetime = Clock
    settings = m.RendezvousSettings("run", machine.settings.min_nodes, machine.settings.max_nodes, m.RendezvousTimeout(last_call=last_call), datetime.timedelta(seconds=5), 3)
    got, ends = {}, threading.Event()

    class Node(threading.Thread):
        def __init__(self, node):
            super().__init__(daemon=True)
            self.node, self.go, self.rests = node, threading.Semaphore(0), threading.Semaphore(0)
            self.holder = m._BackendRendezvousStateHolder(self, settings, 0)
            self.executor = m._DistributedRendezvousOpExecutor(node, self.holder, settings)

        def turn(self):
            self.rests.release()
            self.go.acquire()
            if ends.is_set():
                raise Stop

        def get_state(self):
            self.turn()
            return store[0] and (store[0], store[0])

        def set_state(self, state, token=None):
            self.turn()
            won = store[0] == token
            if won:
                store[0] = state
            return store[0], store[0], won

        def run(self):
            try:
                while True:   # as in next_rendezvous()
                    self.executor.run(m._RendezvousExitOp(), m.time.monotonic() + 1e6)
                    self.executor.run(m._RendezvousJoinOp(), m.time.monotonic() + 1e6, None)
                    state = self.holder.state
                    got[self.node] = state.round, state.participants[self.node], len(state.participants)
                    self.turn()   # it trains
                    del got[self.node]
            except Stop:
                pass
    nodes = [Node(n) for n in machine.nodes]
    for n in nodes:
        n.start()
        n.rests.acquire()
        n.go.release()   # the first exit has nothing to do, which the model leaves out
        n.rests.acquire()
    for what, i, *_ in steps:
        if what == "crash":
            clock[0] += datetime.timedelta(seconds=pause)
        else:
            clock[0] += datetime.timedelta(seconds=1)
            nodes[i].go.release()
            nodes[i].rests.acquire()
    m.datetime = datetime.datetime
    for what, i, *_ in steps:
        if what == "crash":
            got.pop(machine.nodes[i], None)
    world = {n.addr: (rank, size) for n, (_, rank, size) in got.items()}
    ends.set()
    for n in nodes:
        n.go.release()
    return world


RULES = {"InRange": "every rank is below the number of nodes", "OneRankEach": "no two nodes have one rank", "SameSize": "all have the same number of nodes"}


def tlc(jar, text, on, rule):
    """(states, None or the steps to where the rule fails)"""
    config = "SPECIFICATION Spec\nVIEW View\nCHECK_DEADLOCK FALSE\nCONSTANTS\n" + "".join(f"  {c} = {str(c in on).upper()}\n" for c in ("Crash", "Late", "Restart", "Suspect")) + f"INVARIANT {rule}\n"
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Rendezvous.tla", text), ("Rendezvous.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx3g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "1", "Rendezvous.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    states = int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", ""))
    if "No error has been found" in run.stdout:
        return states, None
    if f"Invariant {rule} is violated" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-500:])
    steps = re.findall(r'^/\\ last = <<\s*"(\w+)",\s*(\d+),\s*(TRUE|FALSE),\s*\{([^}]*)\},\s*(TRUE|FALSE)\s*>>', run.stdout, re.M)
    return states, [(what, int(i) - 1, landed == "TRUE", tuple(int(d) - 1 for d in re.findall(r"\d+", dead)), late == "TRUE") for what, i, landed, dead, late in steps if what != "start"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--nodes", type=int, default=3)
    parser.add_argument("--min", type=int, default=2)
    parser.add_argument("--rounds", type=int, default=2)
    args = parser.parse_args()
    machine = Machine(os.path.abspath(args.folder), args.nodes, args.min)
    table = machine.table(args.rounds)
    print(f"PyTorch's code, run on {len(machine.states)} states: {sum(map(len, table.values()))} different steps")
    text = module(machine, table)
    for words, on in CASES:
        for rule, meaning in RULES.items():
            states, steps = tlc(os.environ["TQ_TLA_JAR"], text, on, rule)
            print(f"{'holds' if steps is None else 'FAILS':<6} {meaning}, if {words} ({states:,} states)")
            for what, i, landed, dead, late in steps or ():
                print(f"{'':<8}node{i} {what}" + (", its change is in" if landed else "") + (f", takes {['node%d' % d for d in dead]} for dead" if dead else "") + (", late" if late else ""))
            if steps and "Suspect" not in on:   # that one takes a node that stops for a while, and then goes on
                pauses = [p / 2 for p in range(31)] if "Crash" in on else [0]
                for last_call, pause in itertools.product((datetime.timedelta(microseconds=1), datetime.timedelta(seconds=30)), pauses):
                    world = replay(machine, steps, last_call, pause)
                    bad = {"InRange": any(r >= n for r, n in world.values()), "OneRankEach": len({r for r, _ in world.values()}) < len(world), "SameSize": len({n for _, n in world.values()}) > 1}
                    if bad[rule]:
                        break
                print(f"{'':<8}{'The same happens' if bad[rule] else 'NOT SO'} in PyTorch's classes themselves: " + ", ".join(f"{n} gets rank {r} of {size}" for n, (r, size) in sorted(world.items()))
                      + (f"  (node{next(i for w, i, *_ in steps if w == 'crash')} crashed {pause:g} seconds earlier than the next turn)" if "Crash" in on else ""))
            sys.stdout.flush()


if __name__ == "__main__":
    main()
