"""Leader election in raftos (Raft, from PyPI) under TLC: is there ever more than one leader in a term?

  python docs/debt/check_raftos.py FOLDER      needs $TQ_TLA_JAR

FOLDER has raftos, unpacked.  Each node is raftos' own State, with its own Follower, Candidate, Leader, log and storage; only files, timers and
the network are stand-ins.  What a message, a timer or a restart does to a node is found by running it, and TLC gets that as a table.

Written by hand: messages come in any order, late or not at all, and once unless said otherwise; and a timer may go off at any time."""
import asyncio
import collections
import copy
import importlib
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import types

CASES = [   # (words, nodes, what may happen)
    ("3 nodes", 3, ()), ("3 nodes, a leader that hears nothing steps down", 3, ("StepDown",)), ("3 nodes, a node may restart", 3, ("Restart",)),
    ("3 nodes, a message may come twice", 3, ("Twice",)), ("4 nodes", 4, ()), ("5 nodes, a message may come twice", 5, ("Twice",))]


class Disk(dict):
    def open(self, name, mode):
        disk = self

        class File(io.BytesIO):
            def close(self):
                if "r" not in mode and not self.closed:
                    disk[name] = self.getvalue()
                super().close()
        if "r" in mode and name not in self:
            raise FileNotFoundError(name)
        file = File(self.get(name, b"") if "w" not in mode else b"")
        file.seek(0, 0 if "r" in mode else 2)
        return file


class Loop:
    """Timers that are only written down"""
    def call_later(self, after, what):
        return types.SimpleNamespace(cancel=lambda: None)


def load(folder):
    sys.path.insert(0, folder)
    for name, has in (("msgpack", {}), ("raftos.cryptors", {"default_cryptor": None})):
        sys.modules[name] = types.ModuleType(name)
        vars(sys.modules[name]).update(has)
    package = sys.modules["raftos"] = types.ModuleType("raftos")
    package.__path__ = [os.path.join(folder, "raftos")]
    parts = {n: importlib.import_module(f"raftos.{n}") for n in ("conf", "storage", "timer", "state", "server")}
    parts["conf"].configure({"serializer": types.SimpleNamespace(pack=lambda x: json.dumps(x).encode(), unpack=lambda b: json.loads(b.decode())), "log_path": "/disk"})

    def now(work, loop=None):   # what is to be done soon is done at once; it only sends
        if asyncio.iscoroutine(work):
            try:
                work.send(None)
            except StopIteration:
                return
            raise AssertionError("it waits for something")
    parts["state"].asyncio = types.SimpleNamespace(ensure_future=now, iscoroutinefunction=lambda f: False, Future=None, futures=asyncio.futures)
    parts["timer"].asyncio = types.SimpleNamespace(get_event_loop=Loop)
    parts["storage"].os = types.SimpleNamespace(path=os.path, makedirs=lambda *a, **k: None)
    return parts


class Server:
    """In place of raftos.server.Node: messages are kept"""
    def __init__(self, me, nodes, count):
        self.host, self.port, self.loop, self.sent = "n", me, None, []
        self.cluster = [("n", other) for other in range(nodes) if other != me]
        self.cluster_count = count(self)   # by raftos itself, from `cluster`, in which it puts the other nodes

    async def send(self, data, destination):
        to = int(str(destination).split(":")[1]) if isinstance(destination, str) else destination[1]
        self.sent.append((to, {**data, "sender": ["n", self.port]}))

    def broadcast(self, data):
        for _, other in self.cluster:
            self.sent.append((other, {**data, "sender": ["n", self.port]}))


class Table:
    begin = ("Follower",)   # whose timer begins an election

    def __init__(self, parts, nodes):
        self.parts, self.nodes, self.states, self.ids, self.messages, self.mids, self.steps, self.errors = parts, nodes, [None], {}, [None], {}, {}, {}
        self.start = [self.number(me, *self.boot(me, Disk())) for me in range(nodes)]

    def boot(self, me, disk):
        self.parts["storage"].open = disk.open
        state = self.parts["state"].State(Server(me, self.nodes, self.parts["server"].Node.cluster_count.fget))
        state.start()
        return state, disk

    def facts(self, state):
        kind, log = type(state.state).__name__, state.log
        return (kind, state.storage.term, state.storage.voted_for, getattr(state.state, "vote_count", 0), getattr(state.state, "request_id", 0), repr(getattr(state.state, "response_map", "")),
                repr(log.cache), log.commit_index, log.last_applied, repr(log.next_index), repr(log.match_index))

    def number(self, me, state, disk):
        facts = (me, self.facts(state), repr(sorted(disk.items())))
        if facts not in self.ids:
            self.ids[facts] = len(self.states)
            self.states.append((me, copy.deepcopy({k: v for k, v in vars(state.state).items() if k in ("vote_count", "request_id", "response_map")}), type(state.state), copy.deepcopy(
                {k: v for k, v in vars(state.log).items() if k != "serializer"}), Disk(disk), facts[1]))
        return self.ids[facts]

    def wake(self, number):
        """A node in that state, made anew"""
        me, own, kind, log, disk, facts = self.states[number]
        disk = Disk(disk)
        self.parts["storage"].open = disk.open
        state = self.parts["state"].State(Server(me, self.nodes, self.parts["server"].Node.cluster_count.fget))
        vars(state.log).update(copy.deepcopy(log))
        state.state = kind(state)
        vars(state.state).update(copy.deepcopy(own))
        for timer in ("election_timer", "heartbeat_timer", "step_down_timer"):
            if hasattr(state.state, timer):
                getattr(state.state, timer).start()
        assert self.facts(state) == facts
        return state, disk

    def step(self, number, what):
        """(new state, the messages that it sends)"""
        if (number, what) not in self.steps:
            state, disk = self.wake(number)
            me = self.states[number][0]
            if what == "timer":   # of a follower: be a candidate; of a candidate: be a follower; of a leader: step down
                (state.state.election_timer if hasattr(state.state, "election_timer") else state.state.step_down_timer).callback()
            elif what == "restart":
                sent = state.server.sent
                state, disk = self.boot(me, disk)
                state.server.sent = sent
            else:
                try:
                    state.request_handler(copy.deepcopy(self.messages[what][1]))
                except Exception as error:   # asyncio logs it, and goes on with the next message
                    self.errors[f"{type(error).__name__}: {error}, on {self.messages[what][1]['type']}"] = None
            out = []
            for message in state.server.sent:
                key = repr((message[0], sorted(message[1].items())))
                if key not in self.mids:
                    self.mids[key] = len(self.messages)
                    self.messages.append(message)
                out.append(self.mids[key])
            self.steps[number, what] = self.number(me, state, disk), frozenset(out)
        return self.steps[number, what]

    def leads(self, number):
        """The term that it leads, or 0"""
        facts = self.states[number][-1]
        return facts[1] if facts[0] == "Leader" else 0


    def agreed(self, number):
        """{(place, term)} of the log entries that it holds for agreed on; looked at for pysyncobj only"""
        return frozenset()


def wrong_in(led, done):
    """The first rule that is broken"""
    return "OneLeader" if len({term for _, term in led}) < len(led) else "Agreed" if len({place for place, _ in done}) < len(done) else None


def search(table, can, elections, turns=0, most=3000000):
    """(states, None or the shortest steps to where a rule is broken, which rule)"""
    first = (tuple(table.start), frozenset(), frozenset(), 0, False, 0, frozenset().union(*map(table.agreed, table.start)))
    come, todo = {first: None}, collections.deque([first])
    put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
    while todo:
        s = todo.popleft()
        at, sent, led, begun, restarted, worked, done = s
        new = []

        def move(i, what, sent=sent, begun=begun, restarted=restarted, worked=worked):
            state, out = table.step(at[i], what)
            term = table.leads(state)
            new.append(((i, what), (put(at, i, state), sent | out, led | {(i, term)} if term else led, begun, restarted, worked, done | table.agreed(state))))
        for m in sent:
            move(table.messages[m][0], m, sent=sent if "Twice" in can else sent - {m})
        for i, number in enumerate(at):
            kind = table.states[number][-1][0]
            if kind in table.begin and begun < elections:
                move(i, "timer", begun=begun + 1)
            elif kind == "Candidate" and kind not in table.begin or kind == "Leader" and "StepDown" in can:
                move(i, "timer")
            if kind == "Leader" and worked < turns:
                move(i, "tick", worked=worked + 1)
            if "Restart" in can and not restarted:
                move(i, "restart", restarted=True)
        for step, t in new:
            if t not in come:
                come[t] = (s, step)
                rule = wrong_in(t[2], t[6])
                if rule:
                    steps = []
                    while come[t]:
                        steps.append(come[t][1])
                        t = come[t][0]
                    return len(come), steps[::-1], rule
                todo.append(t)
        if len(come) > most:
            raise RuntimeError(f"too many states: {len(come)}, and {len(table.steps)} steps")
    return len(come), None, None


def module(table, elections, name="raftos", turns=0):
    size = range(1, len(table.states))
    words = lambda s: "{" + ", ".join(map(str, sorted(s))) + "}"   # noqa: E731
    cell = lambda key: "<<%d, %s>>" % (table.steps[key][0], words(table.steps[key][1])) if key in table.steps else "<<0, {}>>"   # noqa: E731
    takes = {}
    for (number, what), (new, out) in table.steps.items():
        if not isinstance(what, str):
            takes.setdefault(number, []).append(f"{what} :> <<{new}, {words(out)}>>")
    return f"""---- MODULE Raftos ----
(* Timer, Tick, Restarts, Take, Kind, Leads and Done are what {name}'s own code does. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS StepDown, Restart, Twice
Nodes == 1..{table.nodes}
Timer == <<{', '.join(cell((n, 'timer')) for n in size)}>>
Ticks == <<{', '.join(cell((n, 'tick')) for n in size)}>>
Restarts == <<{', '.join(cell((n, 'restart')) for n in size)}>>
Take == <<{', '.join('(' + ' @@ '.join(takes[n]) + ')' if n in takes else '<<>>' for n in size)}>>
Kind == <<{', '.join('"%s"' % table.states[n][-1][0] for n in size)}>>
Leads == <<{', '.join(str(table.leads(n)) for n in size)}>>
Done == <<{', '.join('{' + ', '.join('<<%d, %d>>' % e for e in sorted(table.agreed(n))) + '}' for n in size)}>>
To == <<{', '.join(str(m[0] + 1) for m in table.messages[1:])}>>

VARIABLES at, sent, led, begun, restarted, worked, done
vars == <<at, sent, led, begun, restarted, worked, done>>
Init == at = <<{', '.join(map(str, table.start))}>> /\\ sent = {{}} /\\ led = {{}} /\\ begun = 0 /\\ restarted = FALSE /\\ worked = 0 /\\ done = UNION {{Done[n] : n \\in {{{', '.join(map(str, table.start))}}}}}
Goes(i, step, rest) == /\\ Assert(step[1] # 0, <<"no such step", i, at[i]>>)
                       /\\ at' = [at EXCEPT ![i] = step[1]] /\\ sent' = rest \\union step[2]
                       /\\ done' = done \\union Done[step[1]]
                       /\\ led' = IF Leads[step[1]] = 0 THEN led ELSE led \\union {{<<i, Leads[step[1]]>>}}
Gets(m) == Goes(To[m], Take[at[To[m]]][m], IF Twice THEN sent ELSE sent \\ {{m}}) /\\ UNCHANGED <<begun, restarted, worked>>
Begins(i) == Kind[at[i]] \\in {{{', '.join('"%s"' % k for k in table.begin)}}} /\\ begun < {elections} /\\ begun' = begun + 1 /\\ Goes(i, Timer[at[i]], sent) /\\ UNCHANGED <<restarted, worked>>
GivesUp(i) == ({'FALSE' if "Candidate" in table.begin else 'Kind[at[i]] = "Candidate"'} \\/ (Kind[at[i]] = "Leader" /\\ StepDown)) /\\ Goes(i, Timer[at[i]], sent) /\\ UNCHANGED <<begun, restarted, worked>>
Again(i) == Restart /\\ ~restarted /\\ restarted' = TRUE /\\ Goes(i, Restarts[at[i]], sent) /\\ UNCHANGED <<begun, worked>>
Works(i) == worked < {turns} /\\ worked' = worked + 1 /\\ Kind[at[i]] = "Leader" /\\ Goes(i, Ticks[at[i]], sent) /\\ UNCHANGED <<begun, restarted>>
Next == (\\E m \\in sent : Gets(m)) \\/ \\E i \\in Nodes : Begins(i) \\/ GivesUp(i) \\/ Again(i) \\/ Works(i)
Spec == Init /\\ [][Next]_vars
OneLeader == \\A a, b \\in led : a[2] = b[2] => a[1] = b[1]
Agreed == \\A a, b \\in done : a[1] = b[1] => a[2] = b[2]
====
"""


def tlc(jar, text, can):
    config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANT OneLeader\nINVARIANT Agreed\nCONSTANTS\n" + "".join(f"  {c} = {str(c in can).upper()}\n" for c in ("StepDown", "Restart", "Twice"))
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Raftos.tla", text), ("Raftos.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx3g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "1", "Raftos.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    broken = bool(re.search(r"Invariant (OneLeader|Agreed) is violated", run.stdout))
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-300:])
    return int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", "")), not broken


def main():
    parts = load(os.path.join(os.path.abspath(sys.argv[1]), "raftos", "raftos-0.2.6"))
    wrong = 0
    for words, nodes, can in CASES:
        table = Table(parts, nodes)
        states, steps, _ = search(table, can, 2)
        there, holds = tlc(os.environ["TQ_TLA_JAR"], module(table, 2), can)
        if holds == bool(steps) or holds and there != states:
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {holds}, {there} and {states} states")
        print(f"{'FAILS' if steps else 'holds'}  one leader in a term, {words}, 2 elections" + (f" ({states:,} states)" if holds else ""))
        for error in table.errors:
            print(f"         on the way, in raftos: {error}")
        at = list(table.start)
        for i, what in steps or ():
            old = table.states[at[i]][-1]
            at[i] = table.step(at[i], what)[0]
            kind, term, voted = table.states[at[i]][-1][:3]
            event = {"timer": "'s timer goes off", "restart": " restarts"}.get(what) or f" gets {table.messages[what][1]['type']} of node {table.messages[what][1]['sender'][1]}"
            print(f"         node {i}{event}: {old[0]} -> {kind}, term {term}, voted for {voted and 'node ' + voted.split(':')[1]}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
