"""limits (rate limiter, from PyPI) under TLC: can programs that ask at the same time go over the limit?

  python docs/debt/check_limits.py FOLDER [--fixed]      needs $TQ_TLA_JAR, memcached and redis-server

FOLDER has limits, pymemcache (in limits_needs), redis, and what else they need (in streaq_needs and rq_needs), unpacked.  The limit is 2, and the last window had 2, of which one still counts, as half of this window is over: there is place for one.
Two or three programs each ask once, by hit().  Steps, table and search are those of check_queues.py; here "the job" is what the program does if it may.  The rules:
  Limit    no more than one may
  Someone  not all are refused"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import types

import check_queues

WINDOW, NOW = 60, 6000 + 30
ME = threading.local()


class Memcached:
    """The server of check_queues.py, but for memcached; nothing runs out here"""

    def __init__(self, pymemcache, port):
        self.raw = pymemcache.Client(("127.0.0.1", port), default_noreply=False)
        self.raw.flushall, self.keys = self.raw.flush_all, []

    def content(self):
        return tuple((k, v) for k in self.keys if (v := self.raw.get(k)) is not None)

    def put(self, content, due=False):
        self.raw.flush_all()
        for key, value in content:
            self.raw.set(key, value)

    def do(self, request):
        _, name, args = request
        answer = getattr(self.raw, name)(*(list(a) if isinstance(a, tuple) else a for a in args))
        return {k.decode() if isinstance(k, bytes) else k: v for k, v in answer.items()} if isinstance(answer, dict) else answer


class Limits:
    alone, beats = False, True

    def __init__(self, strategy, workers, client, fill):
        self.strategy, self.workers, self.client, self.fill_ = strategy, workers, client, fill

    def fill(self, raw):
        self.fill_(raw)

    def work(self, worker):
        ME.worker = worker
        if self.client(self.strategy):
            worker.ask("work")

    def kept(self, content):
        return True


def main():
    for package in ("streaq_needs", "rq_needs", "procrastinate_needs", "limits_needs", "limits", "redis"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import limits
    import limits.storage.memcached as module
    import pymemcache
    import redis
    from limits.strategies import MovingWindowRateLimiter, FixedWindowRateLimiter, SlidingWindowCounterRateLimiter
    limit = limits.parse("2 per 1 minute")
    module.time = types.SimpleNamespace(time=lambda: NOW)
    sys.modules["limits.storage.redis"].time = types.SimpleNamespace(time=lambda: NOW)
    if "--fixed" in sys.argv:   # the only min() there is the one that should be max()
        module.min = max

    class Client:
        """pymemcache's, with every command by way of the worker"""
        def __getattr__(self, name):
            return lambda *args, **kwargs: ME.worker.ask("one", name, tuple(tuple(a) if isinstance(a, list) else a for a in args))

    def memcached(strategy):
        storage = limits.storage.MemcachedStorage("memcached://127.0.0.1:1", client_getter=lambda *_, **__: Client())
        return strategy(storage).hit(limit, "x")

    def by_redis(strategy):
        client = check_queues.clients(redis)()
        client.worker = ME.worker
        storage = limits.storage.RedisStorage("redis://nowhere")
        for name, script in vars(storage).items():
            if name.startswith("lua_"):
                script.registered_client = client
        storage.storage = client
        return strategy(storage).hit(limit, "x")
    wrong, port = 0, 17012
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        servers = [subprocess.Popen(["memcached", "-u", "nobody", "-l", "127.0.0.1", "-p", str(port)], stderr=subprocess.DEVNULL),
                   subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)]
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            time.sleep(.5)
            cached, store = Memcached(pymemcache, port), check_queues.Redis(redis, socket)
            last, this = (k.replace("//", "/") for k in limits.storage.MemcachedStorage.sliding_window_keys(limit.key_for("x"), WINDOW, NOW))
            cached.keys = [last, this, limit.key_for("x")]
            for name in dir(limits.storage.RedisStorage):
                if name.startswith("SCRIPT_"):
                    check_queues.SCRIPTS[store.raw.script_load(getattr(limits.storage.RedisStorage, name))] = f"'{name[7:].lower()}'"
            sliding = lambda raw: raw.set(last, b"2")   # noqa: E731
            one = lambda raw: raw.set(limit.key_for("x"), b"1")   # noqa: E731

            def moving(raw):
                raw.lpush("LIMITS:" + limit.key_for("x"), str(NOW - 1))
            for title, server, library in [("memcached, sliding window", cached, Limits(SlidingWindowCounterRateLimiter, n, memcached, sliding)) for n in (2, 3)] + [
                    ("memcached, fixed window", cached, Limits(FixedWindowRateLimiter, 3, memcached, one)),
                    ("Redis, fixed window", store, Limits(FixedWindowRateLimiter, 3, by_redis, lambda raw: raw.set("LIMITS:" + limit.key_for("x"), 1))),
                    ("Redis, moving window", store, Limits(MovingWindowRateLimiter, 3, by_redis, moving))]:
                table = check_queues.Table(library, server, library.workers)
                states, found = check_queues.search(table, ())
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert not raised and {"work", "end"} <= {p[2][0] for p in table.places[1:]}, f"{title}: nobody ever could, but {raised}"
                text = check_queues.module(table).replace("\n====", "\nSomeone == ~(done = 0 /\\ \\A w \\in Up : Kind[at[w]] = \"end\")\n====")
                there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, (), ["Someone", *(["Once"] if "Once" not in found else [])])
                if broken or there != states or "Once" in found and check_queues.tlc(os.environ["TQ_TLA_JAR"], text, (), ["Once"])[1] != "Once":
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if found else 'holds'}  limits, {title}, {library.workers} programs: Limit {'fails' if found else 'holds'}, Someone holds ({states:,} states)")
                for step in found.get("Once", ()):
                    who, what = step
                    print(f"         program {who + 1} " + ("may" if what == "does the job" else f"sends {what[1]} {' '.join(map(str, what[2]))}" if what[0] == "one" and isinstance(what[1], str) else str(what)))
                sys.stdout.flush()
        finally:
            for process in servers:
                process.terminate()
                process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
