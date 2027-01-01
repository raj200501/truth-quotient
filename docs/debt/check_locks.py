"""Locks on Redis, from two libraries on PyPI, under TLC: redlock-py (several servers) and python-redis-lock (one), and the lock of redis-py, the client itself.

  python docs/debt/check_locks.py FOLDER [--clients 2]      needs $TQ_TLA_JAR

FOLDER has redlock-py, python-redis-lock, sherlock, redis, and etcd3 with tenacity 6 (in tenacity6) and six (in rq_needs), unpacked; no server is needed.

Each client takes the lock, works, and gives it back, by the library's own code, which is stopped at every call to Redis and at every look
at the clock, and is given each answer that it can get there.  TLC gets these steps as a table.  Written by hand is Redis as far as it is
used here: set if not set, delete if mine, a list to wait on; and time: a key expires only if its client was slower than the time it asked for.

  One      no two clients work at the same time, each within the time that its lock is good for
  Awake    if the lock is free, somebody can go on: not all who are left wait for a word that won't come
           for redis-py also: nobody waits for a lock that is its own
  Served   a client is not turned away with an exception
  Mine     for sherlock also: nobody deletes the key of another one"""
import argparse
import collections
import glob
import importlib
import os
import re
import subprocess
import sys
import tempfile
import threading
import types

RULES = ("One", "Awake", "Served")


class Halt(BaseException):
    pass


class RedisError(Exception):
    pass


class Client:
    """One client, stopped at each call"""

    def __init__(self, library, me):
        self.me, self.now, self.go, self.rests, self.at = me, 0, threading.Semaphore(0), threading.Semaphore(0), None
        self.answer, self.halted, self.library, self.later = None, False, library, []
        self.thread = threading.Thread(target=self.run, args=(library,), daemon=True)
        self.thread.start()
        self.rests.acquire()

    def run(self, library):
        try:
            took = library.use(self)
            self.at = ("end", "took it" if took else "gave up")
        except Halt:
            return
        except Exception as error:
            self.at = ("raised", type(error).__name__)
        self.rests.release()

    def call(self, op, server=0, extra=0):
        if self.halted:   # the library may have caught it
            raise Halt
        frame, where = sys._getframe(1), []
        while frame.f_code.co_name != "run":
            if "site" in frame.f_globals.get("__tq__", ""):
                seen = {k: v - self.now if k == "start_time" else v for k, v in frame.f_locals.items() if isinstance(v, (int, bool, str, bytes, type(None), float))}
                size = {k: len(v) for k, v in frame.f_locals.items() if isinstance(v, list)}
                if hasattr(self.library, "seen"):
                    where.append((frame.f_code.co_name, frame.f_lasti, self.library.seen(frame.f_locals)))
                    frame = frame.f_back
                    continue
                where.append((frame.f_code.co_name, frame.f_lasti, repr(sorted(seen.items())), repr(sorted(size.items())), repr(frame.f_locals.get("server"))))
            frame = frame.f_back
        self.at = ("call", op, server, extra, (*where, *map(repr, self.later)))
        self.rests.release()
        self.go.acquire()
        if self.halted:
            raise Halt
        if self.answer == 9:
            raise self.library.error("the server is down")
        return self.answer

    def give(self, answer):
        self.answer = answer
        self.go.release()
        self.rests.acquire()

    def halt(self):
        if self.at[0] == "call":
            self.halted = True
            self.go.release()
        self.thread.join()

    def time(self):
        self.now += 10 ** 9 * self.call("clock")
        return self.now / 1000


class Server:
    def __init__(self, client, number):
        self.client, self.number = client, number

    def __repr__(self):
        return f"server{self.number}"

    def set(self, key, value, nx=None, px=None, ex=None):
        assert nx
        return bool(self.client.call("set", self.number))

    def eval(self, script, n, key, value):
        return self.client.call("delete", self.number)

    def get(self, key):
        owner = self.client.call("get", self.number)
        return f"c{owner}".encode() if owner else None

    def blpop(self, key, timeout):
        return self.client.call("wait", self.number, int(bool(timeout))) or None

    def register_script(self, script):
        return script

    def __deepcopy__(self, memo):
        return self


def load(path, name):
    redis = types.ModuleType("redis")
    redis.StrictRedis, redis.exceptions = type("StrictRedis", (), {}), types.ModuleType("redis.exceptions")
    redis.exceptions.RedisError = RedisError
    sys.modules["redis"], sys.modules["redis.exceptions"] = redis, redis.exceptions
    module = types.ModuleType(name)
    module.__tq__ = "site"
    with open(path, encoding="utf-8") as handle:
        exec(compile(handle.read(), path, "exec"), module.__dict__)
    return module


class Redlock:
    error = RedisError

    def __init__(self, folder, servers):
        self.expire = True
        self.module, self.servers = load(glob.glob(os.path.join(folder, "redlock-py", "*", "redlock", "__init__.py"))[0], "redlock"), servers

    def use(self, client):
        m = self.module
        m.time = types.SimpleNamespace(time=client.time, sleep=lambda _: None)
        m.logging = types.SimpleNamespace(exception=lambda *_: None)
        lock = m.Redlock([Server(client, n + 1) for n in range(self.servers)], retry_count=2)
        lock.get_unique_id = lambda: b"id"
        got = lock.lock("x", 1000)
        if got:
            client.call("work")
            lock.unlock(got)
        return bool(got)


class RedisLock:
    error = RedisError
    servers = 1

    def __init__(self, folder, expire):
        self.module, self.expire = load(os.path.join(folder, "python-redis-lock", "redis_lock", "__init__.py"), "redis_lock"), expire

    def use(self, client):
        m, server = self.module, Server(client, 1)
        lock = m.Lock(server, "x", expire=self.expire, strict=False, id=f"c{client.me}")
        lock.unlock_script = lambda client, keys, args: client.client.call("unlock", 1)
        if lock.acquire():
            client.call("work")
            lock.release()
            return True
        return False


class RedisPy:
    """redis.lock.Lock.  The client sends a command again if the connection is lost, by default, as Loss has it"""
    error = RedisError
    servers, polls = 1, True

    def __init__(self, folder, expire):
        self.expire, self.module = expire, types.ModuleType("redis.lock")
        path = os.path.join(folder, "redis", "redis", "lock.py")
        sys.modules["redis"] = sys.modules["redis.exceptions"] = None
        for name in ("redis", "redis.exceptions", "redis.typing"):
            sys.modules[name] = types.ModuleType(name)
        sys.modules["redis"].__path__ = []
        for name in ("LockError", "LockNotOwnedError"):
            setattr(sys.modules["redis.exceptions"], name, type(name, (Exception,), {"__init__": lambda self, *a, **k: None}))
        sys.modules["redis.typing"].Number = float
        self.module.__package__, self.module.__tq__ = "redis", "site"
        with open(path, encoding="utf-8") as handle:
            exec(compile(handle.read(), path, "exec"), self.module.__dict__)

    def use(self, client):
        m, server = self.module, Server(client, 1)
        m.mod_time = types.SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None)
        m.Lock.lua_release = staticmethod(lambda keys, args, client: client.client.call("delete", 1))
        m.Lock.lua_extend = m.Lock.lua_reacquire = staticmethod(lambda **_: None)
        m.uuid = types.SimpleNamespace(uuid4=lambda: types.SimpleNamespace(hex=f"c{client.me}"))
        lock = m.Lock(server, "x", timeout=self.expire)
        lock.acquire()
        client.call("work")
        lock.release()
        return True


class Sherlock:
    """sherlock's lock on Memcached or on Redis, that lasts for 10 seconds"""
    error, servers, expire = RedisError, 1, 10

    def __init__(self, folder, kind):
        self.kind = kind
        for name in ("pylibmc", "redis"):
            sys.modules[name] = types.ModuleType(name)
        sys.path.insert(0, os.path.join(os.path.abspath(folder), "sherlock"))
        sys.modules["pylibmc"].Error = sys.modules["redis"].RedisError = RedisError
        sys.modules["pylibmc"].Client = sys.modules["redis"].Redis = Server   # sherlock asks whether it is given one
        self.module = importlib.import_module("sherlock.lock")
        self.module.__tq__ = "site"
        self.module.BaseLock.__del__ = lambda self: None   # gives the lock back when Python throws it away; here that is no time of its own
        self.module.time = types.SimpleNamespace(monotonic=lambda: 0, sleep=lambda _: None)

    def use(self, client):
        m, server = self.module, Server(client, 1)
        server.add = lambda key, owner, seconds: bool(client.call("set", 1))
        server.delete = lambda key: bool(client.call("erase", 1))
        get, server.get = server.get, lambda key: (owner := get(key)) and owner.decode()
        server.register_script = lambda script: lambda keys, args: client.call("delete", 1)
        m.uuid = types.SimpleNamespace(uuid4=lambda: f"c{client.me}")
        lock = getattr(m, self.kind)("x", client=server, expire=10, timeout=10)
        lock.acquire()
        client.call("work")
        try:
            lock.release()
        except m.LockNotOwnedException:   # its time was over
            pass
        return True


class Etcd3:
    """etcd3's lock, with tenacity in an old version (6), as it can't wait for a lock with a newer one.  `patient`: acquire(timeout=None); otherwise `with lock:`, which waits for 10 seconds"""
    error, servers, expire = RedisError, 1, None

    def __init__(self, folder, patient):
        self.patient = patient
        sys.path[:0] = [os.path.join(os.path.abspath(folder), "tenacity6"), os.path.join(os.path.abspath(folder), "rq_needs")]
        import asyncio
        if not hasattr(asyncio, "coroutine"):   # for the old tenacity
            asyncio.coroutine = lambda f: f
        package = sys.modules["etcd3"] = types.ModuleType("etcd3")
        package.__path__ = glob.glob(os.path.join(folder, "etcd3", "*", "etcd3"))
        self.module = importlib.import_module("etcd3.locks")
        self.module.__tq__ = "site"
        tenacity = self.module.tenacity
        tenacity.nap.time = types.SimpleNamespace(sleep=lambda _: None)
        tenacity._utils.now = lambda: 0

    def seen(self, names):
        return repr(sorted((k, v) for k, v in names.items() if isinstance(v, (int, str, type(None)))))

    def use(self, client):
        m, WatchTimedOut = self.module, self.module.exceptions.WatchTimedOut

        class Key:
            def __init__(self, what):
                self.what = what

            def __eq__(self, other):
                return self.what, other

        class Etcd:
            transactions = types.SimpleNamespace(create=lambda key: Key("create"), value=lambda key: Key("value"), put=lambda *a, **k: None, delete=lambda key: None, get=lambda key: None)

            def lease(self, ttl):
                return "lease"

            def transaction(self, compare, success, failure):
                (what, value), = compare
                return bool(client.call("set" if what == "create" else "delete", 1)), None

            def watch_once(self, key, timeout=None):   # it hears what happens from now on
                client.call("listen", 1)
                if not client.call("hear", 1, int(timeout is not None)):
                    self.out = True
                    client.later = ["its time is over"]   # belongs to where the client stands
                    raise WatchTimedOut
        etcd = Etcd()
        etcd.out = False
        m.uuid = types.SimpleNamespace(uuid1=lambda: types.SimpleNamespace(bytes=f"c{client.me}"))
        # Time for tenacity: it stops when a wait ended because the time was over.
        m.tenacity.stop_after_delay = lambda seconds: lambda *a, **k: etcd.out
        lock = m.Lock("x", etcd_client=etcd)
        if self.patient:
            lock.acquire(timeout=None)
            client.call("work")
            lock.release()
        else:
            with lock:
                client.call("work")
        return True


class Table:
    def __init__(self, library, clients):
        self.library, self.places, self.ids, self.ways, self.steps = library, [], {}, [], {}
        self.start = []
        for me in range(1, clients + 1):
            client = Client(library, me)
            self.start.append(self.number(client, me, ()))
            client.halt()

    def number(self, client, me, way):
        key = (me, client.at)
        if key not in self.ids:
            self.places.append(key)
            self.ways.append(way)
            self.ids[key] = len(self.places)
        return self.ids[key]

    def step(self, place, answer):
        if (place, answer) not in self.steps:
            me, way = self.places[place - 1][0], self.ways[place - 1]
            client = Client(self.library, me)
            for a in way:
                client.give(a)
            assert client.at == self.places[place - 1][1], "the library went another way on the same answers"
            client.give(answer)
            self.steps[place, answer] = self.number(client, me, (*way, answer))
            client.halt()
        return self.steps[place, answer]

    def request(self, place):
        at = self.places[place - 1][1]
        return at[1:4] if at[0] == "call" else (at[0], 0, 0)


def picked(table, place):
    """Where a client may stand when one of the commands that it has under way is done next: that is one step with the command"""
    op, _, extra = table.request(place)
    return [table.step(place, a) for a in range(extra)] if op == "pick" else [place]


def search(table, servers, can, expires, polls=False):
    """All states.  keys: who has each server (0 nobody); slow: who was slower than the lock's time; over: who works past it"""
    n = len(table.start)
    everyone = range(n)
    first = (tuple(table.start), (0,) * servers, False, frozenset(), frozenset(), frozenset(), False, (0,) * n)   # ear: 1 who listens, 2 who was told
    come, todo, found = {first: None}, collections.deque([first]), {}
    put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
    while todo:
        s = todo.popleft()
        at, keys, word, slow, over, down, restarted, ear = s
        ask = [table.request(p) for p in at]
        new = []
        working = [i for i in everyone if ask[i][0] == "work" and i not in over]
        left = [i for i in everyone if ask[i][0] not in ("end", "raised")]
        bad = {"One": len(working) > 1, "Mine": 98 in down, "Served": any(a[0] == "raised" for a in ask) and not slow and not over,
               "Awake": polls and not expires and any(ask[i][0] == "set" and keys[0] == i + 1 for i in everyone) or bool(left) and not any(keys) and not word and all(ask[i][0] == "wait" and not ask[i][2] or ask[i][0] == "hear" and not ask[i][2] and ear[i] != 2 for i in left)}
        for rule in (*RULES, "Mine"):
            if bad[rule] and rule not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[rule] = steps[::-1]
        for i, place in ((i, p) for i in everyone for p in picked(table, at[i])):
            op, server, extra = table.request(place)
            go = lambda answer, **now: new.append(((i, op, server, answer), (put(at, i, table.step(place, answer)), now.get("keys", keys), now.get("word", word),   # noqa: E731
                                                                         now.get("slow", slow), now.get("over", over), now.get("down", down), restarted)))
            mine = i + 1
            if op in ("end", "raised"):
                continue
            if expires and "Slow" in can and i not in slow and op not in ("work", "clock"):
                new.append(((i, "is slow", 0, 0), (at, keys, word, slow | {i}, over, down, restarted)))
            if op == "work" and expires and "Slow" in can and i not in over:
                new.append(((i, "works for too long", 0, 0), (at, keys, word, slow, over | {i}, down, restarted)))
            if "Loss" in can and not down and op in ("set", "delete") and (keys[server - 1] == (0 if op == "set" else mine)):   # done, but the answer is lost: it is sent again
                new.append(((i, f"{'gets' if op == 'set' else 'deletes'} the key, but the answer is lost, and sends that again:", 0, 0),
                            (at, put(keys, server - 1, mine if op == "set" else 0), word, slow, over, frozenset({99}), restarted)))
            if server and server in down:
                go(9)
            elif op == "set":
                go(0) if keys[server - 1] else go(1, keys=put(keys, server - 1, mine))
            elif op in ("delete", "unlock"):
                if keys[server - 1] == mine:
                    go(1 if op == "delete" else 0, keys=put(keys, server - 1, 0), word=word or op == "unlock")
                else:
                    go(0 if op == "delete" else 1)
            elif op == "take":   # free or its own
                go(1, keys=put(keys, server - 1, mine)) if keys[server - 1] in (0, mine) else go(0)
            elif op == "drop":   # its own or gone
                go(1, keys=put(keys, server - 1, 0)) if keys[server - 1] in (0, mine) else go(0)
            elif op == "erase":   # whoever has it
                go(int(bool(keys[server - 1])), keys=put(keys, server - 1, 0), down=down | {98} if keys[server - 1] not in (0, mine) else down)   # 98: the key of another one is gone
            elif op == "get":
                go(keys[server - 1])
            elif op == "wait":
                if word:
                    go(1, word=False)
                if extra:
                    go(0)
            elif op == "listen":
                go(1)
            elif op == "hear":
                if ear[i] == 2:
                    go(1)
                if extra:
                    go(0)
            elif op == "clock":
                go(int(i in slow), slow=slow - {i})
            elif op == "work":
                go(1)
            for k, owner in enumerate(keys):
                if owner == mine and "Slow" in can and (i in slow or i in over):
                    new.append(((i, "has its key expire", k + 1, 0), (at, put(keys, k, 0), word, slow, over, down, restarted)))
        if word and "Slow" in can:
            new.append(((None, "the word that the lock is free expires", 0, 0), (at, keys, False, slow, over, down, restarted)))
        for k in range(1, servers + 1):
            if "Down" in can and not down:
                new.append(((None, "goes down: server", k, 0), (at, keys, word, slow, over, frozenset({k}), restarted)))
            if "Restart" in can and not restarted:
                new.append(((None, "restarts with nothing: server", k, 0), (at, put(keys, k - 1, 0), word, slow, over, down, True)))
        for step, t in new:
            heard = tuple(1 if ask[i][0] == "listen" and t[0][i] != at[i] else 0 if ask[i][0] == "hear" and t[0][i] != at[i] else 2 if e == 1 and t[1] != keys else e for i, e in enumerate(ear))
            t = (*t, heard)
            if t not in come:
                come[t] = (s, step)
                todo.append(t)
    return len(come), found


def module(table, servers, expires, polls=False):
    n = len(table.start)
    words = {op for p in range(1, len(table.places) + 1) for op in [table.request(p)[0]]}
    assert words <= {"set", "delete", "erase", "take", "drop", "unlock", "get", "wait", "clock", "work", "pick", "listen", "hear", "end", "raised"}
    ways = {p: [] for p in range(1, len(table.places) + 1)}
    for (p, answer), q in sorted(table.steps.items()):
        ways[p].append(f"<<{answer}, {q}>>")
    return f"""---- MODULE Lock ----
(* Written by check_locks.py: Ask and Way are what the library's own code does. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Slow, Down, Restart, Loss
Clients == 1..{n}
Expires == {str(expires).upper()}
Servers == 1..{servers}
Ask == <<{', '.join('<<"%s", %d, %d>>' % table.request(p) for p in ways)}>>
Way == <<{', '.join('{' + ', '.join(w) + '}' for w in ways.values())}>>

VARIABLES at, keys, word, slow, over, down, restarted, ear
vars == <<at, keys, word, slow, over, down, restarted, ear>>
Init == at = <<{', '.join(map(str, table.start))}>> /\\ keys = [k \\in Servers |-> 0] /\\ word = FALSE /\\ slow = {{}} /\\ over = {{}} /\\ down = {{}} /\\ restarted = FALSE /\\ ear = [c \\in Clients |-> 0]
Goes(c, p, answer) == /\\ Assert(\\E w \\in Way[p] : w[1] = answer, <<"no such answer", p, answer>>)
                      /\\ \\E w \\in Way[p] : w[1] = answer /\\ at' = [at EXCEPT ![c] = w[2]]
Does(c, p) == LET q == Ask[p] IN LET k == q[2] IN
  /\\ q[1] \\notin {{"end", "raised"}} /\\ UNCHANGED <<over, restarted>>
  /\\ down' = (IF q[1] = "erase" /\\ k \\notin down /\\ keys[k] \\notin {{0, c}} THEN down \\union {{98}} ELSE down)
  /\\ IF k \\in down THEN Goes(c, p, 9) /\\ UNCHANGED <<keys, word, slow>>
     ELSE CASE q[1] = "set" -> IF keys[k] # 0 THEN Goes(c, p, 0) /\\ UNCHANGED <<keys, word, slow>> ELSE Goes(c, p, 1) /\\ keys' = [keys EXCEPT ![k] = c] /\\ UNCHANGED <<word, slow>>
            [] q[1] = "delete" -> IF keys[k] = c THEN Goes(c, p, 1) /\\ keys' = [keys EXCEPT ![k] = 0] /\\ UNCHANGED <<word, slow>> ELSE Goes(c, p, 0) /\\ UNCHANGED <<keys, word, slow>>
            [] q[1] = "unlock" -> IF keys[k] = c THEN Goes(c, p, 0) /\\ keys' = [keys EXCEPT ![k] = 0] /\\ word' = TRUE /\\ UNCHANGED slow ELSE Goes(c, p, 1) /\\ UNCHANGED <<keys, word, slow>>
            [] q[1] \\in {{"take", "drop"}} -> IF keys[k] \\in {{0, c}} THEN Goes(c, p, 1) /\\ keys' = [keys EXCEPT ![k] = IF q[1] = "take" THEN c ELSE 0] /\\ UNCHANGED <<word, slow>>
                                          ELSE Goes(c, p, 0) /\\ UNCHANGED <<keys, word, slow>>
            [] q[1] = "erase" -> Goes(c, p, IF keys[k] = 0 THEN 0 ELSE 1) /\\ keys' = [keys EXCEPT ![k] = 0] /\\ UNCHANGED <<word, slow>>
            [] q[1] = "get" -> Goes(c, p, keys[k]) /\\ UNCHANGED <<keys, word, slow>>
            [] q[1] = "wait" -> /\\ UNCHANGED <<keys, slow>>
                               /\\ \\/ word /\\ word' = FALSE /\\ Goes(c, p, 1)
                                  \\/ q[3] = 1 /\\ word' = word /\\ Goes(c, p, 0)
            [] q[1] = "listen" -> Goes(c, p, 1) /\\ UNCHANGED <<keys, word, slow>>
            [] q[1] = "hear" -> ((ear[c] = 2 /\\ Goes(c, p, 1)) \\/ (q[3] = 1 /\\ Goes(c, p, 0))) /\\ UNCHANGED <<keys, word, slow>>
            [] q[1] = "clock" -> Goes(c, p, IF c \\in slow THEN 1 ELSE 0) /\\ slow' = slow \\ {{c}} /\\ UNCHANGED <<keys, word>>
            [] q[1] = "work" -> Goes(c, p, 1) /\\ UNCHANGED <<keys, word, slow>>
Lost(c) == LET q == Ask[at[c]] IN
  /\\ Loss /\\ down = {{}} /\\ q[1] \\in {{"set", "delete"}} /\\ keys[q[2]] = (IF q[1] = "set" THEN 0 ELSE c)
  /\\ keys' = [keys EXCEPT ![q[2]] = IF q[1] = "set" THEN c ELSE 0] /\\ down' = {{99}} /\\ UNCHANGED <<at, word, slow, over, restarted>>
Turn(c) == IF Ask[at[c]][1] = "pick" THEN \\E a \\in 0..(Ask[at[c]][3] - 1) : \\E w \\in Way[at[c]] : w[1] = a /\\ Does(c, w[2]) ELSE Does(c, at[c])
IsSlow(c) == /\\ Slow /\\ Expires /\\ c \\notin slow /\\ Ask[at[c]][1] \\notin {{"work", "clock", "end", "raised"}}
             /\\ slow' = slow \\union {{c}} /\\ UNCHANGED <<at, keys, word, over, down, restarted>>
TooLong(c) == Slow /\\ Expires /\\ c \\notin over /\\ Ask[at[c]][1] = "work" /\\ over' = over \\union {{c}} /\\ UNCHANGED <<at, keys, word, slow, down, restarted>>
Expire(k) == /\\ Slow /\\ keys[k] \\in slow \\union over /\\ Ask[at[keys[k]]][1] \\notin {{"end", "raised"}}
             /\\ keys' = [keys EXCEPT ![k] = 0] /\\ UNCHANGED <<at, word, slow, over, down, restarted>>
Forget == Slow /\\ word /\\ word' = FALSE /\\ UNCHANGED <<at, keys, slow, over, down, restarted>>
GoesDown(k) == Down /\\ down = {{}} /\\ down' = {{k}} /\\ UNCHANGED <<at, keys, word, slow, over, restarted>>
Restarts(k) == Restart /\\ ~restarted /\\ restarted' = TRUE /\\ keys' = [keys EXCEPT ![k] = 0] /\\ UNCHANGED <<at, word, slow, over, down>>
Some == (\\E c \\in Clients : Turn(c) \\/ Lost(c) \\/ IsSlow(c) \\/ TooLong(c)) \\/ Forget \\/ \\E k \\in Servers : Expire(k) \\/ GoesDown(k) \\/ Restarts(k)
\\* Who listens is told of every change of the key from then on.
Next == Some /\\ ear' = [c \\in Clients |-> IF Ask[at[c]][1] = "listen" /\\ at'[c] # at[c] THEN 1 ELSE IF Ask[at[c]][1] = "hear" /\\ at'[c] # at[c] THEN 0
                                           ELSE IF ear[c] = 1 /\\ keys' # keys THEN 2 ELSE ear[c]]
Spec == Init /\\ [][Next]_vars

One == Cardinality({{c \\in Clients \\ over : Ask[at[c]][1] = "work"}}) <= 1
Left == {{c \\in Clients : Ask[at[c]][1] \\notin {{"end", "raised"}}}}
Awake == /\\ ~({str(polls and not expires).upper()} /\\ \\E c \\in Clients : Ask[at[c]][1] = "set" /\\ keys[1] = c)
         /\\ ~(Left # {{}} /\\ (\\A k \\in Servers : keys[k] = 0) /\\ ~word /\\ \\A c \\in Left : Ask[at[c]][3] = 0 /\\ (Ask[at[c]][1] = "wait" \\/ (Ask[at[c]][1] = "hear" /\\ ear[c] # 2)))
Mine == 98 \\notin down
Served == slow = {{}} /\\ over = {{}} => \\A c \\in Clients : Ask[at[c]][1] # "raised"
====
"""


def tlc(jar, text, can, rules):
    config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nCONSTANTS\n" + "".join(f"  {c} = {str(c in can).upper()}\n" for c in ("Slow", "Down", "Restart", "Loss")) + "".join(f"INVARIANT {r}\n" for r in rules)
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Lock.tla", text), ("Lock.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx3g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "2", "Lock.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-300:])
    return int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", "")), broken and broken[1]


def words(step):
    i, op, server, answer = step
    if i is None:
        return op + (f" {server}" if server else "")
    who, on = f"client {i + 1} ", f" on server {server}"
    if answer == 9:
        return f"{who}asks server {server}, which is down"
    return who + {"set": f"{'gets' if answer else 'does not get'} the key{on}", "delete": f"{'deletes' if answer else 'has no'} key{on}", "take": f"{'gets' if answer else 'does not get'} the key{on}", "drop": f"{'gives back' if answer else 'has no'} key{on}", "erase": f"deletes the key{on}, whoever has it", "unlock": "gives the lock back" if not answer else "finds that the lock is not its own",
                  "get": f"reads who has the lock: {f'client {answer}' if answer else 'nobody'}", "wait": "is told that the lock is free" if answer else "waited long enough",
                  "pick": "", "listen": "begins to watch the key", "hear": "is told that the key changed" if answer else "waited long enough", "clock": "looks at the clock" + (": too late" if answer else ""), "work": "has worked"}.get(op, op + (on if server else ""))


def check(args, libraries):
    wrong = 0
    for title, library, cases, *clients in libraries:
        args = argparse.Namespace(**{**vars(args), "clients": clients[0]}) if clients else args
        library = library() if isinstance(library, types.FunctionType) else library   # now, as they put different things in the place of redis
        table = Table(library, args.clients)
        for can in cases:
            rules = RULES + (("Mine",) if isinstance(library, Sherlock) else ())
            states, found = search(table, library.servers, can, bool(library.expire), getattr(library, "polls", False))
            assert {"work", "end"} <= {table.request(p)[0] for p in range(1, len(table.places) + 1)}, f"no client ever got to work and to the end, but {[a[1] for _, a in table.places if a[0] == 'raised']}"
            text, holds = module(table, library.servers, bool(library.expire), getattr(library, "polls", False)), [r for r in rules if r not in found]
            there, broken = tlc(os.environ["TQ_TLA_JAR"], text, can, holds)
            if broken or there != states or any(tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
                wrong += 1
                print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
            when = {(): "all goes well", ("Slow",): "clients may be slow", ("Down",): "one server may go down", ("Restart",): "one server may restart and forget", ("Loss",): "an answer may be lost"}[can]
            print(f"{'FAILS' if found else 'holds'}  {title}, {args.clients} clients, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
            for rule, steps in found.items():
                print(f"       {rule}:")
                for step in steps:
                    if step[1] != "pick":
                        print(f"         {words(step)}")
            sys.stdout.flush()
    return bool(wrong)



def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--clients", type=int, default=2)
    parser.add_argument("--only", default="", help="those with this in their name")
    args = parser.parse_args()
    return check(args, [(title, make, *rest) for title, make, *rest in [
        ("redlock-py, 3 servers", lambda: Redlock(args.folder, 3), [(), ("Slow",), ("Down",), ("Restart",)]),
        ("python-redis-lock, without an expiry", lambda: RedisLock(args.folder, None), [(), ("Slow",)]),
        ("python-redis-lock, with an expiry", lambda: RedisLock(args.folder, 10), [(), ("Slow",)]),
        ("redis-py Lock, without a timeout", lambda: RedisPy(args.folder, None), [(), ("Loss",)]),
        ("redis-py Lock, with a timeout", lambda: RedisPy(args.folder, 10), [(), ("Slow",), ("Loss",)]),
        ("sherlock on Redis", lambda: Sherlock(args.folder, "RedisLock"), [(), ("Slow",)], 3),
        ("sherlock on Memcached", lambda: Sherlock(args.folder, "MCLock"), [(), ("Slow",)], 3),
        ("etcd3, acquire(timeout=None)", lambda: Etcd3(args.folder, True), [()]),
        ("etcd3, with lock:", lambda: Etcd3(args.folder, False), [()])] if args.only in title])


if __name__ == "__main__":
    sys.exit(main())
