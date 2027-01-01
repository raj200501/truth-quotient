"""django-eventstream's RedisStorage (from PyPI), on a real Redis server, under TLC: does a client that comes back get every event that it missed?

  python docs/debt/check_eventstream.py FOLDER [--fixed]      needs $TQ_TLA_JAR and redis-server

FOLDER has django-eventstream (in ob/), django, asgiref and redis, unpacked.  Two programs send one event each, by append_event().  A client asks get_events() for all after the last one that it has, up to three times, by the library's own code.  Every command is run by Redis, once for every content that comes up.  TLC gets that as a table.  The rule:
  Gapless  the client never has an event while one before it is missing: it asks only for later ones from then on, so that one is lost to it
With --fixed the number and the event are stored in one step."""
import collections
import os
import re
import subprocess
import sys
import tempfile
import time
import types

from check_queues import Redis, Table

SCRIPT = "local i = redis.call('INCR', KEYS[1]) redis.call('SETEX', KEYS[2] .. i, ARGV[1], ARGV[2]) return i"


class Pipe:
    def __init__(self, worker):
        self.worker, self.commands = worker, []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def incr(self, key):
        self.commands.append((("INCRBY", key, 1), ()))

    def setex(self, key, seconds, value):
        self.commands.append((("SETEX", key, seconds, value), ()))

    def execute(self):
        commands, self.commands = self.commands, []
        return self.worker.ask("all", None, *commands)


class Stream:
    name = "django-eventstream, RedisStorage"

    def __init__(self, fixed):
        from django.conf import settings
        settings.configure(EVENTSTREAM_STORAGE_CONNECTION={})
        import django_eventstream.storage as module
        self.module, self.fixed = module, fixed

    def fill(self, raw):
        pass

    def work(self, worker):
        storage = self.module.RedisStorage()
        storage.redis_client = types.SimpleNamespace(pipeline=lambda: Pipe(worker), get=lambda key: worker.ask("one", (("GET", key), ())))
        if worker.me < 2:
            if self.fixed:
                worker.ask("one", (("EVAL", SCRIPT, 2, "event_counter:c", "event:c:", 86400, f'{{"type": "message", "data": "from {worker.me + 1}"}}'), ()))
            else:
                storage.append_event("c", "message", f"from {worker.me + 1}")
            return
        last, got = 0, set()
        for _ in range(3):
            events = storage.get_events("c", last)
            got |= {e.id for e in events}
            last = events[-1].id if events else last
            if got != set(range(1, last + 1)):
                worker.holding = 1
                return


def words(me, request):
    commands = [request[1]] if request[0] == "one" else request[2:]
    return f"{'the client' if me == 2 else f'program {me + 1}'} sends " + "; ".join(" ".join(str(x) for x in args)[:80] for args, _ in commands)


def search(table):
    first = table.content, tuple(table.start)
    come, todo, found = {first: None}, collections.deque([first]), None
    while todo:
        s = content, at = todo.popleft()
        if found is None and any(table.places[p][3] for p in at):
            found, t = [], s
            while come[t]:
                found.insert(0, come[t][1])
                t = come[t][0]
        for i in range(table.workers):
            request = table.request(at[i])
            assert request[0] != "raised", request
            if request[0] != "end":
                after, answer = table.do(content, at[i])
                t = after, (*at[:i], table.go(at[i], answer), *at[i + 1:])
                if t not in come:
                    come[t] = s, words(i, request)
                    todo.append(t)
    return len(come), found


def tlc(table):
    contents, places = range(1, len(table.contents)), range(1, len(table.places))
    row = lambda c: " @@ ".join(f"{p} :> <<{after}, {table.goes[p, answer]}>>" for (d, request), (after, answer) in table.does.items() if d == c for p in places if table.request(p) == request and (p, answer) in table.goes) or "<<>>"   # noqa: E731
    text = f"""---- MODULE Stream ----
(* Written by check_eventstream.py: Does[content][place] is the content after the step, and where the program is then. *)
EXTENDS Integers, TLC
Does == <<{', '.join('(' + row(c) + ')' for c in contents)}>>
Missed == {{{', '.join(str(p) for p in places if table.places[p][3])}}}
VARIABLES content, at
Init == content = {table.content} /\\ at = <<{', '.join(map(str, table.start))}>>
Next == \\E i \\in 1..3 : /\\ at[i] \\in DOMAIN Does[content]
                       /\\ content' = Does[content][at[i]][1] /\\ at' = [at EXCEPT ![i] = Does[content][at[i]][2]]
Spec == Init /\\ [][Next]_<<content, at>>
Gapless == at[3] \\notin Missed
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Stream.tla", text), ("Stream.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANT Gapless\n")):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Stream.tla"], cwd=folder, capture_output=True, text=True)
    broken = "Invariant Gapless is violated" in run.stdout
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken


def main():
    for package in ("django", "asgiref", "redis", "ob/needs", "ob/django-eventstream"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import redis
    fixed = "--fixed" in sys.argv
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            table = Table(Stream(fixed), Redis(redis, socket), 3)
            states, found = search(table)
        finally:
            process.terminate()
            process.wait()
    there, broken = tlc(table)
    wrong = broken != (found is not None) or not broken and there != states
    if wrong:
        print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
    print(f"{'FAILS' if found else 'holds'}  {Stream.name}{', fixed' if fixed else ''}: Gapless {'fails' if found else 'holds'} ({states:,} states)")
    for step in found or ():
        print(f"         {step}")
    return wrong


if __name__ == "__main__":
    sys.exit(main())
