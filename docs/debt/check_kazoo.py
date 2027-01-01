"""The locks of kazoo (ZooKeeper's client for Python, from PyPI) under TLC.  Its leader election is the same lock.

  python docs/debt/check_kazoo.py FOLDER [--case 0]      needs $TQ_TLA_JAR

FOLDER has kazoo, unpacked; neither ZooKeeper nor a server is needed.

Three clients take a lock, work, and give it back, by kazoo's own Lock, ReadLock and WriteLock and its own retries.  Written by hand is ZooKeeper, as far as
it is used here: nodes with a number that grows, a watch that tells once that a node is gone, an answer that is lost on the way, whether or not the thing was
done, and a session that expires and takes its nodes along.

  One      nobody works at the same time as somebody who has the lock for itself, if neither has lost its session
  Awake    not all who are left wait for a word that won't come, while nobody works"""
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

RULES = ("One", "Awake")
W, R = "WriteLock", "ReadLock"
CASES = [(kinds, what, can) for kinds in (("Lock",) * 3, (W, R, R), (W, W, R)) for what, can in (("nothing fails", ()), ("an answer is lost", ("Loss",)), ("a session expires", ("Expire",)),
                                                                                         ("the first two may give up", ("Timeout",)))]

PLANTED = [   # (what, old, new, in which case it has to be found)
    ("a writer doesn't look at readers", '_EXCLUDE_NAMES = ["__lock__", "__rlock__"]', '_EXCLUDE_NAMES = ["__lock__"]', 4),
    ("it doesn't look for the node that it may have made", "        if self.create_tried:\n", "        if False:\n", 1),
    ("who gives up leaves its node", "                if not already_acquired:\n                    self._best_effort_cleanup()\n", "                if not already_acquired:\n                    pass\n", 3),
    ("it waits although the node is gone", "                pass  # predecessor has already been deleted\n            else:\n", "                self.wake_event.wait(timeout)\n            else:\n", 0)]


def show(x):
    return repr(x) if isinstance(x, (int, str, bytes, type(None))) else "[" + ",".join(map(show, x)) + "]" if isinstance(x, (list, tuple)) else x.string if isinstance(x, re.Match) else ""


class Kazoo:
    error = RuntimeError   # of check_locks.Client; not used here

    def __init__(self, folder, kinds, patient, change=None):
        sys.path.insert(0, os.path.join(os.path.abspath(folder), "kazoo"))
        self.kinds, self.patient = kinds, patient
        self.lock, self.retry, self.errors = (importlib.import_module("kazoo." + n) for n in ("recipe.lock", "retry", "exceptions"))
        if change:
            with open(self.lock.__file__, encoding="utf-8") as handle:
                text = handle.read()
            assert text.count(change[0]) == 1, change
            self.lock = types.ModuleType("kazoo.recipe.lock")
            exec(compile(text.replace(*change), "lock.py", "exec"), self.lock.__dict__)
        self.lock.__tq__ = self.retry.__tq__ = "site"
        self.retry.time = self.lock.time = types.SimpleNamespace(monotonic=lambda: 0.0, sleep=lambda _: None)

    def seen(self, names):
        me = names.get("self")
        mine = [getattr(me, n) for n in ("node", "create_tried", "is_acquired", "assured_path")] if hasattr(me, "create_tried") else []
        return repr(sorted((k, show(v)) for k, v in names.items() if k not in ("self", "client"))) + repr(mine)

    def use(self, client):
        errors, number = self.errors, client.me

        def ask(op, extra=0):
            answer = client.call(op, 0, extra)
            if answer == frozenset({-1}):
                raise errors.ConnectionLoss()
            if answer == frozenset({-2}):
                raise errors.SessionExpiredError()
            return answer

        def name(code):   # as kazoo names it: a prefix of its own, the kind, a number of ten digits
            return f"{code // 100:032x}{'__rlock__' if code % 10 else '__lock__'}{code // 10 % 10:010d}"

        def code(path):
            path = path.rsplit("/", 1)[1]
            return int(path[:32], 16) * 100 + int(path[-10:]) * 10 + ("__rlock__" in path)

        class Zookeeper:
            handler = types.SimpleNamespace(lock_object=threading.Lock, sleep_func=lambda _: None, event_object=lambda: types.SimpleNamespace(
                clear=lambda: ask("clear"), wait=lambda t: told.__setitem__(0, ask("wait", int(t is not None)) == {1}), is_set=lambda: told[0], set=lambda: None))

            def ensure_path(self, path):
                pass

            def add_listener(self, listener):
                pass

            remove_listener = add_listener

            def get_children(self, path):
                return [name(c) for c in sorted(ask("children"))]

            def create(self, path, data, ephemeral=True, sequence=False):
                return "/x/" + name(*ask("create", int("__rlock__" in path)))

            def get(self, path, watch=None):
                if ask("watch", code(path)) == {0}:
                    raise errors.NoNodeError()

            def delete(self, path):
                if ask("delete", code(path)) == {0}:
                    raise errors.NoNodeError()

            def retry(self, what):
                return kazoo_retry(what)
        told, zookeeper = [False], Zookeeper()
        kazoo_retry = self.retry.KazooRetry(max_tries=-1, sleep_func=lambda _: None)
        self.lock.uuid = types.SimpleNamespace(uuid4=lambda: types.SimpleNamespace(hex=f"{number:032x}"))
        lock = getattr(self.lock, self.kinds[number - 1])(zookeeper, "/x")
        try:
            lock.acquire(timeout=None if self.patient or number == len(self.kinds) else 1)
        except errors.LockTimeout:
            return False
        client.later = [lock.node]   # belongs to where the client stands
        client.call("work")
        client.later = []
        lock.release()
        return True


def search(table, kinds, can):
    """All states.  nodes: owner * 100 + number * 10 + is it a reader's; watch: the node that a client watches; word: it was told"""
    n = len(kinds)
    everyone = range(n)
    first = (tuple(table.start), frozenset(), 0, (0,) * n, (False,) * n, frozenset(), frozenset(), False)
    come, todo, found = {first: None}, collections.deque([first]), {}
    put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
    yes, no = frozenset({1}), frozenset({0})
    while todo:
        s = todo.popleft()
        at, nodes, count, watch, word, expired, over, failed = s   # expired: who has still to hear of it; over: who works though its lock is gone
        ask = [table.request(p) for p in at]
        works = [i for i in everyone if ask[i][0] == "work" and i not in over]
        left = [i for i in everyone if ask[i][0] not in ("end", "raised")]
        bad = {"One": len(works) > 1 and any(kinds[i] != R for i in works),
               "Awake": bool(left) and all(ask[i][0] == "wait" and not ask[i][2] and not word[i] and not (watch[i] and watch[i] not in nodes) and i not in expired for i in left)}
        for rule in RULES:
            if bad[rule] and rule not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[rule] = steps[::-1]
        new = []
        for i in left:
            op, _, extra = ask[i]
            go = lambda answer, nodes=nodes, count=count, watch=watch, word=word, expired=expired, failed=failed, say="": new.append(   # noqa: E731
                ((i, op, extra, answer, say), (put(at, i, table.step(at[i], answer)), nodes, count, watch, word, expired, over - {i} if op == "work" else over, failed)))
            if watch[i] and watch[i] not in nodes and not word[i]:
                new.append(((i, "told", 0, yes, ""), (at, nodes, count, put(watch, i, 0), put(word, i, True), expired, over, failed)))
            if "Expire" in can and not failed:
                mine = frozenset(c for c in nodes if c // 100 == i + 1)
                new.append(((i, "expire", 0, yes, ""), (at, nodes - mine, count, put(watch, i, 0), put(word, i, True), expired | {i}, over | {i} if op == "work" else over, True)))
            if op in ("children", "create", "watch", "delete"):
                if i in expired:
                    go(frozenset({-2}), expired=expired - {i})
                    continue
                if op == "children":
                    done = (nodes, {})
                elif op == "create":
                    made = (i + 1) * 100 + count * 10 + extra
                    done = (frozenset({made}), {"nodes": nodes | {made}, "count": count + 1})
                elif op == "watch":
                    done = (yes, {"watch": put(watch, i, extra)}) if extra in nodes else (no, {})
                else:
                    done = (yes, {"nodes": nodes - {extra}}) if extra in nodes else (no, {})
                go(done[0], **done[1])
                if "Loss" in can and not failed:
                    go(frozenset({-1}), failed=True, say=", but the answer is lost", **done[1])
                    go(frozenset({-1}), failed=True, say=", which doesn't arrive")
            elif op == "clear":
                go(yes, word=put(word, i, False))
            elif op == "wait":
                if word[i]:
                    go(yes)
                if extra and "Timeout" in can:
                    go(no)
            elif op == "work":
                go(yes)
        for step, t in new:
            if t not in come:
                come[t] = (s, step)
                todo.append(t)
        if len(come) > 4000000:
            raise RuntimeError("too many states")
    return len(come), found


def module(table, kinds):
    places = range(1, len(table.places) + 1)
    say = lambda answer: "{" + ", ".join(map(str, sorted(answer))) + "}"   # noqa: E731
    ways = {p: [] for p in places}
    for (p, answer), q in table.steps.items():
        ways[p].append(f"{say(answer)} :> {q}")
    return f"""---- MODULE Zoo ----
(* Written by check_kazoo.py: Ask and Way are what kazoo's own code does. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Loss, Expire, Timeout
Clients == 1..{len(kinds)}
Reader == <<{', '.join(str(k == R).upper() for k in kinds)}>>
Ask == <<{', '.join('<<"%s", %d>>' % (table.request(p)[0], table.request(p)[2]) for p in places)}>>
Way == <<{', '.join('(' + ' @@ '.join(sorted(w)) + ')' if w else '<<>>' for w in ways.values())}>>

VARIABLES at, nodes, count, watch, word, expired, over, failed
vars == <<at, nodes, count, watch, word, expired, over, failed>>
Init == /\\ at = <<{', '.join(map(str, table.start))}>> /\\ nodes = {{}} /\\ count = 0 /\\ watch = [c \\in Clients |-> 0] /\\ word = [c \\in Clients |-> FALSE]
        /\\ expired = {{}} /\\ over = {{}} /\\ failed = FALSE
Goes(c, answer) == at' = [at EXCEPT ![c] = Way[at[c]][answer]]
Left == {{c \\in Clients : Ask[at[c]][1] \\notin {{"end", "raised"}}}}
Gone(c) == watch[c] # 0 /\\ watch[c] \\notin nodes
Put(c, answer, ns, k, w) == Goes(c, answer) /\\ nodes' = ns /\\ count' = k /\\ watch' = [watch EXCEPT ![c] = w] /\\ UNCHANGED <<word, expired, over>>
\\* The thing is done and answered, or done and the answer is lost, or not done.
Sends(c, answer, ns, k, w) == \\/ Put(c, answer, ns, k, w) /\\ UNCHANGED failed
                              \\/ Loss /\\ ~failed /\\ failed' = TRUE /\\ (Put(c, {{-1}}, ns, k, w) \\/ Put(c, {{-1}}, nodes, count, watch[c]))
Turn(c) == LET q == Ask[at[c]] IN
  CASE q[1] \\in {{"children", "create", "watch", "delete"}} /\\ c \\in expired -> Goes(c, {{-2}}) /\\ expired' = expired \\ {{c}} /\\ UNCHANGED <<nodes, count, watch, word, over, failed>>
    [] q[1] = "children" /\\ c \\notin expired -> Sends(c, nodes, nodes, count, watch[c])
    [] q[1] = "create" /\\ c \\notin expired -> LET made == c * 100 + count * 10 + q[2] IN Sends(c, {{made}}, nodes \\union {{made}}, count + 1, watch[c])
    [] q[1] = "watch" /\\ c \\notin expired -> IF q[2] \\in nodes THEN Sends(c, {{1}}, nodes, count, q[2]) ELSE Sends(c, {{0}}, nodes, count, watch[c])
    [] q[1] = "delete" /\\ c \\notin expired -> Sends(c, IF q[2] \\in nodes THEN {{1}} ELSE {{0}}, nodes \\ {{q[2]}}, count, watch[c])
    [] q[1] = "clear" -> Goes(c, {{1}}) /\\ word' = [word EXCEPT ![c] = FALSE] /\\ UNCHANGED <<nodes, count, watch, expired, over, failed>>
    [] q[1] = "wait" -> /\\ UNCHANGED <<nodes, count, watch, word, expired, over, failed>>
                        /\\ \\/ word[c] /\\ Goes(c, {{1}})
                           \\/ q[2] = 1 /\\ Timeout /\\ Goes(c, {{0}})
    [] q[1] = "work" -> Goes(c, {{1}}) /\\ over' = over \\ {{c}} /\\ UNCHANGED <<nodes, count, watch, word, expired, failed>>
Told(c) == Gone(c) /\\ ~word[c] /\\ watch' = [watch EXCEPT ![c] = 0] /\\ word' = [word EXCEPT ![c] = TRUE] /\\ UNCHANGED <<at, nodes, count, expired, over, failed>>
Expires(c) == /\\ Expire /\\ ~failed /\\ failed' = TRUE /\\ nodes' = {{x \\in nodes : x \\div 100 # c}} /\\ watch' = [watch EXCEPT ![c] = 0] /\\ word' = [word EXCEPT ![c] = TRUE]
              /\\ expired' = expired \\union {{c}} /\\ over' = (IF Ask[at[c]][1] = "work" THEN over \\union {{c}} ELSE over) /\\ UNCHANGED <<at, count>>
Next == \\E c \\in Left : Turn(c) \\/ Told(c) \\/ Expires(c)
Spec == Init /\\ [][Next]_vars

Works == {{c \\in Clients \\ over : Ask[at[c]][1] = "work"}}
One == Cardinality(Works) > 1 => \\A c \\in Works : Reader[c]
Awake == Left = {{}} \\/ \\E c \\in Left : Ask[at[c]][1] # "wait" \\/ Ask[at[c]][2] = 1 \\/ word[c] \\/ Gone(c) \\/ c \\in expired
====
"""


def tlc(jar, text, can, rules):
    config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nCONSTANTS\n" + "".join(f"  {c} = {str(c in can).upper()}\n" for c in ("Loss", "Expire", "Timeout")) + "".join(f"INVARIANT {r}\n" for r in rules)
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Zoo.tla", text), ("Zoo.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx3g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "2", "Zoo.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1800:] + run.stderr[-300:])
    return int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", "")), broken and broken[1]


def words(step):
    i, op, extra, answer, say = step
    node = lambda c: f"node {c // 10 % 10} of client {c // 100}"   # noqa: E731
    text = {"children": "asks which nodes there are", "create": "makes a node", "watch": f"watches {node(extra)}", "delete": f"deletes {node(extra)}", "clear": "", "wait": "goes on" if answer == {1} else "gives up",
            "work": "has worked", "told": "is told that the node is gone", "expire": "loses its session"}[op]
    return text and f"client {i + 1} {text}" + (say or (": its session has expired" if answer == {-2} else ": it is gone" if op in ("watch", "delete") and answer == {0} else ""))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--case", type=int, action="append", help=f"only this one, 0 to {len(CASES) - 1} (may be repeated)")
    parser.add_argument("--plant", action="store_true", help="put known mistakes into kazoo's code: each has to be found")
    args = parser.parse_args()
    wrong = 0
    for at, what, change in [(at, what, change) for what, *change, at in PLANTED] if args.plant else [(at, None, None) for at in args.case or range(len(CASES))]:
        kinds, when, can = CASES[at]
        if what:
            print(f"Planted: {what}")
        table = check_locks.Table(Kazoo(args.folder, kinds, "Timeout" not in can, change), len(kinds))
        states, found = search(table, kinds, can)
        ends = {table.request(p)[0] for p in range(1, len(table.places) + 1)}
        assert {"work", "wait", "end"} <= ends, "nobody ever worked, or waited"
        text = module(table, kinds)
        there, broken = tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in RULES if r not in found])
        if broken or there != states or any(tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        wrong += bool(what) and not found
        raised = {at[1] for _, at in table.places if at[0] == "raised"}
        print(f"{'FAILS' if found else 'holds'}  kazoo {', '.join(kinds)}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in RULES) + f" ({states:,} states)"
              + (f"  raised: {', '.join(sorted(raised))}" if raised else ""))
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in filter(None, map(words, steps)):
                print(f"         {step}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
