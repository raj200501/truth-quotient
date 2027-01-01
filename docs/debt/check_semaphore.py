"""The semaphore of redis-rate-limiters and the rate limits of walrus, token-throttler, throttled-py and pyrate-limiter, and the circuit breaker pybreaker (from PyPI), with a Redis server, under TLC: do more get in than may?

  python docs/debt/check_semaphore.py FOLDER      needs $TQ_TLA_JAR and redis-server

FOLDER has redis-rate-limiters, walrus, token-throttler, throttled-py, pyrate-limiter, pybreaker and redis, and typing_extensions (in streaq_needs), unpacked.  Steps, table and search are those of check_queues.py; here "the job" is what a program does if it may.
The semaphore has room for one.  The limit has room for one more.  The rules:
  Alone  never are two in at the same time (the semaphore)
  Once   no more than one may (the limits), or tries the service (the breaker)"""
import os
import subprocess
import sys
import tempfile
import threading
import time
import types

import check_queues

ME = threading.local()


class GaveUp(Exception):
    pass


def through(base, redis):
    """The client of Redis `base`, whose commands go through the worker"""
    class Pipe(redis.client.Pipeline):
        watches, worker = False, None

        def execute(self, raise_on_error=True):
            self.worker, self.watches = ME.worker, False
            return check_queues.transaction(self, redis)

    class Client(base):
        def execute_command(self, *args, **options):
            if args[0] == "BLPOP":   # here it tries twice, and gives up then
                for _ in range(2):
                    got = ME.worker.ask("one", check_queues.command(("LPOP", args[1]), {}))
                    if got:
                        ME.worker.holding = 1   # it is in, and the rest of what it asks is part of that
                        return args[1], got
                raise GaveUp
            return ME.worker.ask("one", check_queues.command(args, options))

        def pipeline(self, transaction=True, shard_hint=None):
            return Pipe(self.connection_pool, self.response_callbacks, transaction, shard_hint)
    return Client


class Semaphore:
    name, alone, beats, workers, rule = "redis-rate-limiters, a semaphore for one, 3 programs", True, True, 3, "Alone"

    def __init__(self, redis):
        from limiters import SyncSemaphore
        self.make, self.Client = SyncSemaphore, through(redis.Redis, redis)

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker
        try:
            with self.make(connection=self.Client(), name="x", capacity=1, expiry=check_queues.SOON):
                worker.ask("work")
                worker.ask("pause")
                worker.holding = 0
        except GaveUp:
            pass

    def kept(self, content):
        return True


class Limit:
    alone, beats, workers, rule = False, True, 2, "Once"

    def __init__(self, redis, lua):
        import walrus
        import walrus.rate_limit
        walrus.rate_limit.time = types.SimpleNamespace(time=lambda: 10 ** 9)
        self.name, self.lua = "walrus, " + ("rate_limit_lua" if lua else "rate_limit") + ", 2 programs", lua
        self.Client = through(walrus.Database, redis)

    def fill(self, raw):
        raw.lpush("limit:x", 10 ** 9)

    def work(self, worker):
        ME.worker = worker
        database = self.Client()
        if not (database.rate_limit_lua if self.lua else database.rate_limit)("limit", limit=2, per=1000).limit("x"):
            worker.ask("work")

    def kept(self, content):
        return True


class Throttler:
    """token-throttler, whose bucket has one token left"""
    name, alone, beats, workers, rule = "token-throttler, 2 programs", False, True, 2, "Once"

    def __init__(self, redis):
        import token_throttler.token_bucket as bucket
        from token_throttler import TokenThrottler, TokenBucket
        from token_throttler.storage.redis import RedisStorage
        frozen = types.SimpleNamespace(timestamp=lambda: 1e9)
        bucket.datetime = types.SimpleNamespace(now=lambda _: frozen)
        self.made, self.Client = (TokenThrottler, TokenBucket, RedisStorage), through(redis.Redis, redis)

    def throttler(self, client):
        TokenThrottler, TokenBucket, RedisStorage = self.made
        storage = RedisStorage(client, ":")
        throttler = TokenThrottler(1, storage)
        storage._save_bucket, save = lambda *_: None, storage._save_bucket   # the first one has saved it already
        throttler.add_bucket("x", TokenBucket(replenish_time=1000, max_tokens=2))
        storage._save_bucket = save
        return throttler

    def fill(self, raw):
        throttler = self.throttler(raw)
        assert throttler.consume("x")

    def work(self, worker):
        ME.worker = worker
        if self.throttler(self.Client()).consume("x"):
            worker.ask("work")

    def kept(self, content):
        return True


class Throttled:
    """throttled-py's token bucket, three in a second and one at once"""
    name, alone, beats, workers, rule = "throttled-py, token_bucket, 3 per second, burst 1, 2 programs", False, True, 2, "Once"

    def __init__(self, redis):
        import throttled
        self.library, self.Client = throttled, through(redis.Redis, redis)

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker
        store = self.library.store.RedisStore(server="redis://nowhere")
        store._backend.get_client = lambda: client
        client = self.Client()
        if not self.library.Throttled(key="x", using="token_bucket", quota=self.library.rate_limiter.per_sec(3, burst=1), store=store).limit().limited:
            worker.ask("work")

    def kept(self, content):
        return True


class Pyrate:
    """pyrate-limiter, with a limit of one.  Time may go on by a millisecond at any moment, and is read before the server is asked"""
    name, alone, beats, workers, rule = "pyrate-limiter, RedisBucket, 2 programs", False, True, 2, "Once"

    def __init__(self, redis):
        import pyrate_limiter.buckets.redis_bucket as module
        from pyrate_limiter import Rate, RateItem
        module.time_ns = lambda: (10 ** 9 + ME.worker.ask("clock")) * 10 ** 6
        module.id_generator = lambda: f"p{ME.worker.me + 1}"
        self.module, self.Rate, self.Item, self.Client = module, Rate, RateItem, through(redis.Redis, redis)

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker
        bucket = self.module.RedisBucket([self.Rate(1, 60000)], self.Client(), "x", self.hash)
        if bucket.put(self.Item("x", bucket.now())):
            worker.ask("work")

    def kept(self, content):
        return True


class Breaker:
    """pybreaker, whose circuit is open, and whose time is over.  Every call fails, and the next trial may only be after another time"""
    alone, beats, rule = False, True, "Once"

    def __init__(self, redis, workers):
        import datetime
        import pybreaker
        self.library, self.workers, self.Client, self.old = pybreaker, workers, check_queues.clients(redis), datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc)
        self.name = f"pybreaker, CircuitRedisStorage, {workers} programs"
        real = datetime.datetime

        class Frozen(real):
            @classmethod
            def now(cls, tz=None):
                return real(2021, 1, 1, tzinfo=tz)
        pybreaker.datetime = Frozen

    def storage(self, client):
        return self.library.CircuitRedisStorage("closed", client)

    def fill(self, raw):
        storage = self.storage(raw)
        storage.opened_at, storage.state = self.old, "open"

    def work(self, worker):
        ME.worker = worker
        client = self.Client()
        client.worker = worker
        breaker = self.library.CircuitBreaker(fail_max=1, reset_timeout=60, state_storage=self.storage(client))

        def service():
            worker.ask("work")
            raise OSError("the service is down")
        try:
            breaker.call(service)
        except (OSError, self.library.CircuitBreakerError):
            pass

    def kept(self, content):
        return True


def main():
    for package in ("pybreaker", "pyrate-limiter", "streaq_needs", "throttled-py", "token-throttler", "walrus", "redis-rate-limiters", "redis"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import glob
    import redis
    wrong = 0
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = check_queues.Redis(redis, socket)
            for path in glob.glob(os.path.join(sys.argv[1], "walrus", "walrus", "scripts", "*.lua")) + glob.glob(os.path.join(sys.argv[1], "redis-rate-limiters", "limiters", "*.lua")):
                with open(path, encoding="utf-8") as f:
                    check_queues.SCRIPTS[server.raw.script_load(f.read())] = f"'{os.path.basename(path)}'"
            from throttled.rate_limiter.token_bucket import RedisLimitAtomicAction
            check_queues.SCRIPTS[server.raw.script_load(RedisLimitAtomicAction.SCRIPTS)] = "'token bucket'"
            pyrate = Pyrate(redis)
            pyrate.hash = server.raw.script_load(pyrate.module.LuaScript.PUT_ITEM)
            check_queues.SCRIPTS[pyrate.hash] = "'put item'"
            for library, (when, can) in [(Semaphore(redis), ("all are quick", ())), (Semaphore(redis), ("one may take longer than expiry", ("Stall",))),
                                         (Limit(redis, False), ("all are quick", ())), (Limit(redis, True), ("all are quick", ())), (Throttler(redis), ("all are quick", ())), (Throttled(redis), ("all are quick", ())),
                                         (pyrate, ("all are quick, and no time goes by", ())), (pyrate, ("all are quick", ("Stall",))), (Breaker(redis, 2), ("all are quick", ()))]:
                table = check_queues.Table(library, server, library.workers)
                states, found = check_queues.search(table, can)
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert not raised and {"work", "end"} <= {p[2][0] for p in table.places[1:]}, f"{library.name}: {raised}"
                text, rule = check_queues.module(table), library.rule
                there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [rule] if rule not in found else [])
                if broken or there != states or rule in found and check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [rule])[1] != rule:
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if rule in found else 'holds'}  {library.name}, {when}: {rule} {'fails' if rule in found else 'holds'} ({states:,} states)")
                for step in found.get(rule, ()):
                    if step[1] and step[1] != ("pause",):
                        print("         " + check_queues.words(step).replace("does the job", "may, and does it" if rule == "Once" else "is in").replace("worker", "program"))
                sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
