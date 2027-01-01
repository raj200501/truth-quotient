"""Raft in pysyncobj (from PyPI) under TLC: one leader in a term, and no two machines that hold different entries for agreed on.

  python docs/debt/check_pysyncobj.py FOLDER [--elections 2 --turns 1] [--case 0]      needs $TQ_TLA_JAR

FOLDER has pysyncobj, unpacked.  Each node is pysyncobj's own SyncObj, with its own journal in a file; the transport and the clock are
stand-ins.  What a message, a timer, a tick or a restart does to a node is found by running it, and TLC gets that as a table.
Messages come in any order, late or not at all, which is more than TCP allows.  The search is that of check_raftos.py."""
import argparse
import itertools
import os
import pickle
import shutil
import sys
import tempfile
import types

import check_raftos

CASES = [("nothing fails", True, ()), ("a leader that hears nothing steps down", True, ("StepDown",)), ("a node may restart, with a journal", True, ("Restart",)),
         ("a node may restart, without a journal (the default)", False, ("Restart",))]


class Table(check_raftos.Table):
    begin = ("Follower", "Candidate")

    def __init__(self, folder, nodes, journal):
        sys.path.insert(0, folder)
        import pysyncobj.syncobj as module
        from pysyncobj.node import Node
        from pysyncobj.transport import Transport
        self.m, self.Node, self.journal, self.now = module, Node, journal, 0.0
        module.monotonicTime = lambda: self.now
        module.createPoller = lambda kind: types.SimpleNamespace(poll=lambda wait: None)
        outer = self

        class Wire(Transport):
            def __init__(self, me):
                super().__init__(None, None, [])
                self.me, self.sent = me, []

            ready = True

            def send(self, node, message):
                self.sent.append((int(node.id[1:]), {**pickle.loads(pickle.dumps(message)), "sender": [None, self.me]}))
                return True

            def destroy(self):
                pass
        self.Wire, outer.nodes = Wire, nodes
        self.states, self.ids, self.messages, self.mids, self.steps, self.errors, self.ways = [None], {}, [None], {}, {}, {}, [None]
        self.folder = tempfile.mkdtemp(prefix="pysyncobj")
        self.start = []
        for me in range(nodes):
            x = self.boot(me)
            self.start.append(self.keep(me, x, ()))
            self.end(x)

    def boot(self, me):
        conf = self.m.SyncObjConf(autoTick=False, journalFile=os.path.join(self.folder, "journal") if self.journal else None, fullDumpFile=None, commandsWaitLimit=1)
        wire = self.Wire(me)
        x = self.m.SyncObj(f"n{me}", [f"n{o}" for o in range(self.nodes) if o != me], conf, transport=wire, nodeClass=self.Node)
        for o in range(self.nodes):
            if o != me:
                wire._onNodeConnected(self.Node(f"n{o}"))
        return x

    def end(self, x):
        x._SyncObj__raftLog._destroy()
        for name in os.listdir(self.folder):
            os.remove(os.path.join(self.folder, name))

    def facts(self, x):
        g = lambda name: getattr(x, "_SyncObj__" + name)   # noqa: E731
        log = g("raftLog")
        entries = tuple(log[i][1:] for i in range(len(log)))
        plain = lambda d: tuple(sorted((n.id, v) for n, v in d.items()))   # noqa: E731
        return ({0: "Follower", 1: "Candidate", 2: "Leader"}[g("raftState")], g("raftCurrentTerm"), g("votedForNodeId"), g("votesCount") if g("raftState") == 1 else 0, str(g("raftLeader")),
                entries, g("raftCommitIndex"), g("raftLastApplied"), plain(g("raftNextIndex")), plain(g("raftMatchIndex")), g("leaderCommitIndex"), g("transferInProgress"),
                log.getCurrentTerm(), log.getVotedForNodeId(), log.getRaftCommitIndex())

    def keep(self, me, x, way):
        key = (me, self.facts(x))
        if key not in self.ids:
            self.ids[key] = len(self.states)
            self.states.append(key)
            self.ways.append(way)
        return self.ids[key]

    def act(self, me, x, what):
        """(the node afterwards, what it sent)"""
        wire = x._SyncObj__transport
        wire.sent = []
        if what == "restart":
            x._SyncObj__raftLog._destroy()
            return self.boot(me), []
        if what == "timer":   # so much later that an election is due, or that a leader has heard from nobody
            self.now += 1000
            x._onTick()
        elif what == "tick":
            self.now += .2
            for node in x._SyncObj__lastResponseTime:
                x._SyncObj__lastResponseTime[node] = self.now
            x._onTick()
        else:
            message = dict(self.messages[what][1])
            wire._onMessageReceived(self.Node(f"n{message.pop('sender')[1]}"), message)
        return x, wire.sent

    def step(self, number, what):
        if (number, what) not in self.steps:
            me, facts = self.states[number]
            x = self.boot(me)
            for old in self.ways[number]:
                x, _ = self.act(me, x, old)
            assert self.facts(x) == facts, "pysyncobj went another way on the same steps"
            x, sent = self.act(me, x, what)
            out = []
            for message in sent:
                key = repr((message[0], sorted(message[1].items(), key=str)))
                if key not in self.mids:
                    self.mids[key] = len(self.messages)
                    self.messages.append(message)
                out.append(self.mids[key])
            self.steps[number, what] = self.keep(me, x, (*self.ways[number], what)), frozenset(out)
            self.end(x)
        return self.steps[number, what]

    def agreed(self, number):
        facts = self.states[number][-1]
        return frozenset((place, term) for place, term in facts[5] if place <= facts[6])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--elections", type=int)
    parser.add_argument("--turns", type=int, default=0, help="how often a leader looks what is agreed on, and sends what is new")
    parser.add_argument("--case", type=int, help="only this one")
    args = parser.parse_args()
    wrong = 0
    sizes = [(args.elections, args.turns)] if args.elections else [(2, 0), (1, 2)]   # both at once take minutes and gigabytes
    for (words, journal, can), (elections, turns) in itertools.product(CASES if args.case is None else CASES[args.case:args.case + 1], sizes):
        table = Table(os.path.join(os.path.abspath(args.folder), "pysyncobj", "pysyncobj-0.3.17"), 3, journal)
        try:
            states, steps, rule = check_raftos.search(table, can, elections, turns)
        finally:
            shutil.rmtree(table.folder)
        there, holds = check_raftos.tlc(os.environ["TQ_TLA_JAR"], check_raftos.module(table, elections, "pysyncobj", turns), can)
        if holds == bool(steps) or holds and there != states:
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {holds}, {there} and {states} states")
        print(f"{'FAILS' if steps else 'holds'}  3 nodes, elections: {elections}, turns of a leader: {turns}, {words}" + (f" ({states:,} states)" if holds else f": {rule}"))
        at = list(table.start)
        for i, what in steps or ():
            old = table.states[at[i]][-1]
            at[i] = table.step(at[i], what)[0] if (at[i], what) not in table.steps else table.steps[at[i], what][0]
            new = table.states[at[i]][-1]
            event = {"timer": "'s timer goes off", "restart": " restarts", "tick": " works"}.get(what) or f" gets {table.messages[what][1]['type']} of node {table.messages[what][1]['sender'][1]}"
            print(f"         node {i}{event}: {old[0]} -> {new[0]}, term {new[1]}, voted for {new[2] and 'node ' + new[2][1:]}, agreed up to {new[6]}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
