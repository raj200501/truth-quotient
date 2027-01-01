"""Job queues from PyPI on a real Redis server, under TLC: is a job lost, or done twice, if a worker crashes or stalls?

  python docs/debt/check_queues.py FOLDER [dramatiq] [huey] [rq] [celery], or arq, or taskiq, or saq, or streaq      needs $TQ_TLA_JAR and redis-server

FOLDER has dramatiq, huey, rq with croniter and what that needs (in rq_needs), celery with what that needs (in celery_needs), arq, saq, streaq, redis, and redis5 (below 6, for arq), unpacked; taskiq with taskiq-redis and what that needs is in taskiq and taskiq_needs.  Two workers take one job from a queue, by the library's own code.  Every command that they send,
scripts too, is run by a real Redis server, once for every content of the server that comes up, and TLC gets that as a table.  So neither
the library nor Redis is written down by hand, but only how a worker uses its library (take, work, acknowledge), and time: it goes on in one step, which is longer
than what the library waits before it takes a worker for dead.

  Kept    a job that is not done is with a worker that is up, or still in Redis where somebody looks for it
  Once    no job is done twice
  Found   for taskiq also: if a worker looked for jobs, after a crash and the time that the library waits, and found nothing, then there is nothing left to do

celery is asked something else: a chord is a job that is sent when all of a group are done.  Two workers finish one of the group each, and a third one is given what
a crashed worker had, as with acks_late.  "The job" is then the one that is to be sent: Kept says that it is sent in the end, and Once that it isn't sent twice."""
import ast
import collections
import itertools
import logging
import os
import pickle
import re
import subprocess
import sys
import tempfile
import threading
import time
import types
import warnings

FAR = 10 ** 9
NOTE = "tq-watches-"
SOON = 3600   # seconds: a key that lasts no longer is gone when time has gone on
CASES = [("nothing fails", ()), ("a worker may crash", ("Crash",)), ("a worker may stall, and go on", ("Stall",))]

SENDS = []
SCRIPTS = {}   # their names, by what Redis calls them


class Halt(BaseException):
    pass


class Worker:
    """A worker, stopped at each command"""

    def __init__(self, library, me, way):
        self.library, self.me, self.holding, self.sending, self.halted, self.at = library, me, 0, 0, False, None
        self.late, self.busy = 0, False
        self.go, self.rests, self.answer = threading.Semaphore(0), threading.Semaphore(0), None
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()
        self.rests.acquire()
        for answer in way:
            self.give(answer)

    def run(self):
        try:
            self.library.work(self)
            self.at = ("end",)
        except Halt:
            return
        except Exception as error:
            self.at = ("raised", f"{type(error).__name__}: {error}")
        self.rests.release()

    def ask(self, *request):
        if self.halted:
            raise Halt
        self.at = request
        self.rests.release()
        self.go.acquire()
        if self.halted:
            raise Halt
        self.sending = int(request[0] == "clock" or self.busy)   # it has read the clock for a command that it is about to send
        answer = pickle.loads(self.answer)
        if request[0] != "clock":
            return answer
        self.late = answer
        return answer

    def give(self, answer):
        self.answer = answer
        self.go.release()
        self.rests.acquire()

    def halt(self):
        if self.at[0] not in ("end", "raised"):
            self.halted = True
            self.go.release()
        self.thread.join()


class Redis:
    """The server: commands on a content that is put there first"""

    def __init__(self, redis, socket):
        self.raw, self.now = redis.Redis(unix_socket_path=socket), None

    def content(self):
        out = []
        for key in sorted(self.raw.keys()):
            kind = self.raw.type(key)
            if kind == b"stream":
                groups = [(g["name"], g["last-delivered-id"]) for g in self.raw.xinfo_groups(key)]
                if groups:   # others are rq's results, whose ids are times
                    waits = lambda g: tuple((m["message_id"], m["consumer"], m["time_since_delivered"] > SOON * 1000) for m in self.raw.xpending_range(key, g, "-", "+", 100))   # noqa: E731
                    out.append((key, kind, (tuple((i, tuple(m.items())) for i, m in self.raw.xrange(key)), tuple((*g, waits(g[0])) for g in groups)), 0))
                continue
            value = {b"string": lambda: self.raw.get(key), b"list": lambda: tuple(self.raw.lrange(key, 0, -1)), b"set": lambda: tuple(sorted(self.raw.smembers(key))),
                     b"hash": lambda: tuple(sorted(self.raw.hgetall(key).items())), b"zset": lambda: tuple((m, self.score(s)) for m, s in self.raw.zrange(key, 0, -1, withscores=True))}[kind]()
            out.append((key, kind, value, 0 if (ttl := self.raw.ttl(key)) < 0 else SOON if ttl <= SOON else 10 * SOON))
        return tuple(out)

    def score(self, s):
        """A time of the server's own clock as before or after now, so that a content doesn't change by itself"""
        seconds = s / 1e6
        return ("due",) if 1e9 < seconds < time.time() else ("later",) if 1e9 < seconds else s

    def put(self, content, due=False):
        self.raw.flushall()
        for key, kind, value, ttl in content:
            if due and ttl == SOON:
                continue
            if kind == b"string":
                self.raw.set(key, value)
            elif kind == b"stream":
                for i, message in value[0]:
                    self.raw.xadd(key, dict(message), id=i)
                for name, last, waits in value[1]:
                    self.raw.xgroup_create(key, name, id=last, mkstream=True)
                    for i, consumer, old in waits:
                        self.raw.xclaim(key, name, consumer, 0, [i], idle=10 * SOON * 1000 if old or due else 0, force=True)
            elif kind == b"list":
                self.raw.rpush(key, *value)
            elif kind == b"set":
                self.raw.sadd(key, *value)
            elif kind == b"hash":
                self.raw.hset(key, mapping=dict(value))
            else:
                self.raw.zadd(key, {m: (time.time() + (-1000 if s == ("due",) or due else 1000)) * 1e6 if isinstance(s, tuple) else s for m, s in value})
            if ttl:
                self.raw.expire(key, ttl)

    def do(self, request):
        """One command, or one transaction.  Who watches keys has a note on the server, in which every change of them is written down"""
        what, *commands = request
        if what == "watch":
            who, *keys = commands
            self.raw.hset(f"{NOTE}{who}", mapping={k: "same" for k in keys})
            return True
        notes = {note: self.raw.hgetall(note) for note in self.raw.keys(f"{NOTE}*")}
        before = {k: self.raw.dump(k) for has in notes.values() for k in has}
        out = self.run(what, commands, notes)
        for note, has in notes.items():
            for k in has:
                if self.raw.dump(k) != before[k] and self.raw.exists(note):
                    self.raw.hset(note, k, "changed")
        return out

    def run(self, what, commands, notes):
        if what == "one":
            return self.raw.execute_command(*commands[0][0], **dict(commands[0][1]))
        who, *commands = commands
        note = f"{NOTE}{who}"
        if who is not None:
            self.raw.delete(note)
            if b"changed" in notes.get(note.encode(), {}).values():
                return "changed"
        pipe = self.raw.pipeline()
        for args, options in commands:
            pipe.execute_command(*args, **dict(options))
        return pipe.execute()


def command(args, options):
    return tuple(args), tuple(sorted((k, v) for k, v in options.items() if isinstance(v, (bool, int, str))))


def transaction(pipe, redis):
    commands, who = [command(*c) for c in pipe.command_stack], pipe.worker.me if pipe.watches else None
    pipe.command_stack, pipe.watching, pipe.explicit_transaction, pipe.watches = [], False, False, False
    if not commands:
        return []
    answer = pipe.worker.ask("all", who, *commands)
    if answer == "changed":
        raise redis.exceptions.WatchError("Watched variable changed.")
    return answer


def clients(redis):
    """redis.Redis, whose commands go through the worker"""
    class Pipe(redis.client.Pipeline):
        watches = False

        def immediate_execute_command(self, *args, **options):
            if args[0] == "WATCH":
                self.watching = self.watches = True
                return self.worker.ask("watch", self.worker.me, *args[1:])
            return self.worker.ask("one", command(args, options))

        def reset(self):
            self.command_stack, self.watching, self.explicit_transaction, self.watches = [], False, False, False

        def execute(self, raise_on_error=True):
            return transaction(self, redis)

    class Client(redis.Redis):
        def execute_command(self, *args, **options):
            if args[0] in ("BRPOP", "BZPOPMIN"):   # don't wait, as the worker asks again
                args = (*args[:-1], 0.001)
            answer = self.worker.ask("one", command(args, options))
            if args[0] in ("LPOP", "LMOVE") and answer:   # rq has the job, and sends more before it works on it
                self.worker.holding = 1
            return answer

        def pipeline(self, transaction=True, shard_hint=None):
            pipe = Pipe(self.connection_pool, self.response_callbacks, transaction, shard_hint)
            pipe.worker = self.worker
            return pipe
    return Client


class Dramatiq:
    name = "dramatiq"

    def __init__(self, redis):
        import dramatiq.brokers.redis as module
        self.module, self.Client = module, clients(redis)
        self.first = None

    def broker(self, client, me):
        broker = self.module.RedisBroker(client=client, middleware=[], maintenance_chance=10 ** 6)
        broker.broker_id = f"worker{me}"
        broker._max_unpack_size = lambda: 1000
        return broker

    def fill(self, raw):
        from dramatiq.message import Message
        self.module.current_millis = lambda: 1000
        broker = self.broker(raw, 9)
        broker.do_enqueue("jobs", "job1", Message("jobs", "f", (), {}, {"redis_message_id": "job1"}, "job1", 0).encode())
        raw.zrem("dramatiq:__heartbeats__", "worker9")

    def work(self, worker):
        client = self.Client()
        client.worker = worker
        broker = self.broker(client, worker.me)
        self.module.time = types.SimpleNamespace(sleep=lambda s: None)
        broker_time = lambda: 1000 + FAR * worker.ask("clock")   # noqa: E731
        consumer = broker.consume("jobs")
        for _ in range(2):
            self.module.current_millis = broker_time
            message = next(consumer)
            if message:
                worker.holding = 1
                worker.ask("work")
                self.module.current_millis = broker_time
                consumer.ack(message)
                worker.holding = 0

    def kept(self, content):
        has = {k: v for k, _, v, _ in content}
        beats = {m for m, _ in has.get(b"dramatiq:__heartbeats__", ())}
        waits = b"job1" in has.get(b"dramatiq:jobs", ()) or any(k.startswith(b"dramatiq:__acks__.") and b"job1" in v and k.split(b".")[1] in beats for k, v in has.items())
        return waits and b"job1" in dict(has.get(b"dramatiq:jobs.msgs", ()))


class Huey:
    def __init__(self, redis, acks):
        import huey.storage as module
        self.module, self.Client, self.acks, self.name = module, clients(redis), acks, "huey, acks=True" if acks else "huey, as it is by default"

    def storage(self, client):
        storage = self.module.RedisStorage("q", acks=self.acks, host="nowhere")
        for name in ("_pop", "_sweep", "_reserve", "_touch", "_requeue"):
            getattr(storage, name).registered_client = client
        storage.conn = client
        return storage

    def fill(self, raw):
        self.storage(raw).enqueue(b"job1")

    def work(self, worker):
        client = self.Client()
        client.worker = worker
        storage = self.storage(client)
        for turn in range(2):
            self.module.uuid = types.SimpleNamespace(uuid4=lambda: types.SimpleNamespace(hex=f"receipt{worker.me}{turn}"))
            item, receipt = storage.reserve()
            if item:
                worker.holding = 1
                worker.ask("work")
                if receipt is not None:
                    storage.ack(receipt)
                worker.holding = 0

    def kept(self, content):
        has = {k: v for k, _, v, _ in content}
        leased = {m for k in (b"huey.leases.q", b"huey.dlq.q") for m, _ in has.get(k, ())}
        return b"job1" in has.get(b"huey.redis.q", ()) or any(r in leased for r, _ in has.get(b"huey.lease_items.q", ()))


class Rq:
    """rq asks for the time at every step.  Here a worker looks at the clock once in each round, and before it ends a job"""
    def __init__(self, redis, queues):
        import rq
        import rq.utils
        self.module, self.Client, self.queues = rq, clients(redis), queues
        self.name = f"rq, a worker for {'one queue' if len(queues) == 1 else 'two queues'}"
        if hasattr(rq, "tq_me"):   # all that follows is done once
            self.me = rq.tq_me
            return
        self.me = rq.tq_me = threading.local()
        real = rq.utils.datetime

        class Clock(real.datetime):
            @classmethod
            def now(cls, tz=None):
                return real.datetime(2027, 1, 1, tzinfo=real.timezone.utc) + real.timedelta(seconds=7200 * getattr(getattr(self.me, "worker", None), "late", 0))
        rq.utils.datetime = types.SimpleNamespace(datetime=Clock, timezone=real.timezone, timedelta=real.timedelta)
        rq.queue.get_version = rq.worker.base.get_version = lambda connection: (7, 0, 15)
        rq.worker.base.BaseWorker.procline = lambda *_: None
        rq.executions.uuid4 = lambda: types.SimpleNamespace(hex=f"run{self.me.worker.me}{self.me.turn}")
        rq.queue.uuid = types.SimpleNamespace(uuid4=lambda: "u")
        logging.disable(logging.CRITICAL)
        jobs = sys.modules["tq_jobs"] = types.ModuleType("tq_jobs")
        jobs.job = lambda: (self.me.worker.ask("work"), self.me.worker.ask("clock")) and None

    def fill(self, raw):
        self.me.worker = None
        self.module.Queue("q", connection=raw).enqueue("tq_jobs.job", job_id="job1", result_ttl=0)

    def work(self, worker):
        self.me.worker, self.me.turn = worker, 0
        client = self.Client()
        client.worker = worker
        quiet = type("Never", (self.module.timeouts.BaseDeathPenalty,), {"setup_death_penalty": lambda s: None, "cancel_death_penalty": lambda s: None})
        w = self.module.SimpleWorker([self.module.Queue(q, connection=client) for q in self.queues], name=f"w{worker.me}", connection=client, prepare_for_work=False)
        w.death_penalty_class = quiet
        for self.me.turn in range(1 + worker.me):   # the second cleans up, which a worker does every ten minutes
            worker.ask("clock")
            if worker.me:
                w.clean_registries()
            found = w.queue_class.dequeue_any(w.queues, None, connection=client, job_class=w.job_class, serializer=w.serializer, death_penalty_class=quiet)
            if found:
                worker.holding = 1
                w.execute_job(*found)
                worker.holding = 0

    def kept(self, content):
        has = {k: v for k, _, v, _ in content}
        places = [has.get(b"rq:queue:q", ()), has.get(b"rq:queue:q:intermediate", ()), [m.split(b":")[0] for m, _ in has.get(b"rq:wip:q", ())], [m for m, _ in has.get(b"rq:failed:q", ())]]
        return b"rq:job:job1" in has and any(b"job1" in p for p in places)


class Arq:
    """arq.  Its health report, which nobody reads here, and its cron jobs are left out"""
    name = "arq"

    def __init__(self, redis):
        import asyncio
        import redis.asyncio
        import arq.connections
        import arq.worker
        self.asyncio, self.worker, self.connections, self.me = asyncio, arq.worker, arq.connections, threading.local()
        late = lambda: getattr(getattr(self.me, "worker", None), "late", 0)   # noqa: E731
        arq.worker.timestamp_ms = arq.connections.timestamp_ms = arq.jobs.timestamp_ms = lambda: 10 ** 12 + 7200000 * late()
        logging.disable(logging.CRITICAL)
        library = self

        class Pipe(redis.asyncio.client.Pipeline):
            watches = False

            async def immediate_execute_command(self, *args, **options):
                if args[0] == "WATCH":
                    self.watching = self.watches = True
                    return self.worker.ask("watch", self.worker.me, *args[1:])
                return self.worker.ask("one", command(args, options))

            async def reset(self):
                self.command_stack, self.watching, self.explicit_transaction, self.watches = [], False, False, False

            async def execute(self, raise_on_error=True):
                takes = any(c[0][0] == "PSETEX" for c in self.command_stack)
                answer = transaction(self, redis)
                if takes:
                    self.worker.holding = 1
                return answer

        class Pool(arq.connections.ArqRedis):
            async def execute_command(self, *args, **options):
                return library.me.worker.ask("one", command(args, options))

            def pipeline(self, transaction=True, shard_hint=None):
                pipe = Pipe(self.connection_pool, self.response_callbacks, transaction, shard_hint)
                pipe.worker = library.me.worker
                return pipe
        self.Pool = Pool

    def fill(self, raw):
        from arq.constants import default_queue_name
        from arq.jobs import serialize_job
        raw.psetex("arq:job:job1", 86400000, serialize_job("job", (), {}, None, 10 ** 12))
        raw.zadd(default_queue_name, {"job1": 10 ** 12})

    def work(self, worker):
        self.me.worker = worker

        async def job(ctx):
            worker.ask("work")
            worker.ask("clock")

        async def rounds():
            w = self.worker.Worker(functions=[self.worker.func(job, name="job", keep_result=0)], redis_pool=self.Pool(), handle_signals=False, burst=True)
            w.heart_beat = lambda: self.asyncio.sleep(0)
            for _ in range(2):
                worker.ask("clock")
                await w._poll_iteration()
                await self.asyncio.gather(*w.tasks.values())
                worker.holding = 0
        loop = self.asyncio.new_event_loop()
        try:
            loop.run_until_complete(rounds())
        finally:
            loop.close()

    def kept(self, content):
        has = {k: v for k, _, v, _ in content}
        return b"arq:job:job1" in has and any(m == b"job1" for m, _ in has.get(b"arq:queue", ()))


class Saq:
    """saq.  The first worker takes one job; the others clean up first, as every worker of saq does once a minute, and then take one.  Who waits for a job to
    end, for five seconds at most, looks once more here, and then goes on"""
    workers, crashes = 3, 2

    def __init__(self, redis):
        import asyncio
        import redis.asyncio
        import saq
        import saq.queue.redis as module
        self.asyncio, self.saq, self.me, library = asyncio, saq, threading.local(), self
        self.name = "saq, 3 workers"
        late = lambda: getattr(getattr(self.me, "worker", None), "late", 0)   # noqa: E731
        for part in (saq.job, saq.worker, saq.queue.base, module, saq.utils):
            for name, scale in (("now", 1000), ("now_seconds", 1)):
                if hasattr(part, name):
                    setattr(part, name, lambda scale=scale: (10 ** 9 + 7200 * late()) * scale)
        logging.disable(logging.CRITICAL)
        warnings.filterwarnings("ignore", "coroutine .* was never awaited")

        class Pipe(redis.asyncio.client.Pipeline):
            async def execute(self, raise_on_error=True):
                self.watches = False
                return transaction(self, redis)

        class Client(redis.asyncio.Redis):
            async def execute_command(self, *args, **options):
                worker = library.me.worker
                if args[0] == "BLMOVE":   # it doesn't wait, and asks no more if there is nothing
                    args = ("LMOVE", *args[1:-1])
                answer = worker.ask("one", command(args, options))
                if answer and args[0] in ("LMOVE", "EVALSHA"):   # it has a job, to do it or to clean it up
                    worker.holding = 1
                return answer

            def pipeline(self, transaction=True, shard_hint=None):
                pipe = Pipe(self.connection_pool, self.response_callbacks, transaction, shard_hint)
                pipe.worker = library.me.worker
                return pipe

        class Queue(module.RedisQueue):
            async def listen(self, keys, callback, timeout=10, poll_interval=0.5):
                job = await self.job(list(keys)[0])
                if not job or not callback(job.key, job.status):
                    raise TimeoutError
        self.Client, self.Queue = Client, Queue

    def scripts(self, raw):
        import inspect
        source = inspect.getsource(self.saq.queue.redis.RedisQueue.sweep)
        return [types.SimpleNamespace(script=eval(source[source.index('"""'):source.index('"""', source.index('"""') + 3) + 3]))]

    def queue(self):
        queue = self.Queue(self.Client(), name="q")
        queue._version = (7, 0, 15)
        return queue

    def run(self, work):
        loop = self.asyncio.new_event_loop()
        try:
            return loop.run_until_complete(work)
        finally:
            loop.close()

    def fill(self, raw):
        async def job():
            queue = self.queue()
            job = self.saq.Job("job", key="job1", queue=queue, status="queued", queued=10 ** 12)
            return job.id, queue.serialize(job), queue._queued, queue._incomplete
        self.me.worker = None
        name, text, queued, incomplete = self.run(job())
        raw.set(name, text)
        raw.zadd(incomplete, {name: 0})
        raw.rpush(queued, name)
        self.names = name.encode(), queued.encode(), self.run(self.active())

    async def active(self):
        return self.queue()._active.encode()

    def work(self, worker):
        self.me.worker = worker

        async def job(ctx):
            worker.ask("work")
            worker.ask("clock")

        async def rounds():
            queue = self.queue()
            w = self.saq.Worker(queue, functions=[("job", job)], id=f"w{worker.me}")
            for _ in range(1):
                worker.ask("clock")
                if worker.me:
                    await queue.sweep()
                    worker.holding = 0
                await w.process()
                worker.holding = 0
        self.run(rounds())

    def kept(self, content):
        has = {k: v for k, _, v, _ in content}
        name, queued, active = self.names
        status = has.get(name, b"")
        return name in has.get(queued, ()) or name in has.get(active, ()) or any(b'"status": "%s"' % s in status for s in (b"aborted", b"failed"))


class Streaq:
    """streaq, by its own run_task() and its own way to read, as it is with a Redis server before version 8.  Its client of Redis is another one, so the few commands that it needs are made here"""
    name, beats = "streaq", True

    def __init__(self, redis):
        import asyncio
        import inspect
        import streaq
        import streaq.types
        import streaq.worker as module
        self.asyncio, self.streaq, self.types, self.me, library = asyncio, streaq, streaq.types, threading.local(), self
        module.now_ms = lambda: 10 ** 12   # only for what is shown of a job
        logging.disable(logging.CRITICAL)
        warnings.filterwarnings("ignore")

        def text(x):
            return x.decode("latin1") if isinstance(x, bytes) else [text(y) for y in x] if isinstance(x, (list, tuple)) else x

        class Later:
            value = None

            def __await__(self):
                return self.value
                yield

            def transform(self, callback):
                self.value = callback.transform(self.value)
                return self

            def route(self, _):
                return self

        class Client:
            def __init__(self, waits=None, whole=False):
                self.waits, self.whole = waits, whole

            def send(self, *args):
                later = Later()
                args = tuple(a.encode("latin1") if isinstance(a, str) and not a.isascii() else a for a in args)
                if self.waits is None:
                    later.value = text(library.me.worker.ask("one", command(args, {})))
                else:
                    self.waits.append((args, later))
                return later

            def pipeline(self, transaction=True):
                return Client([], transaction)

            async def __aenter__(self):
                return self

            async def __aexit__(self, kind, *_):
                waits, self.waits = self.waits, None
                if kind or not waits:
                    return
                if self.whole:
                    for (_, later), answer in zip(waits, library.me.worker.ask("all", None, *(command(a, {}) for a, _ in waits))):
                        later.value = text(answer)
                else:   # others may come in between
                    for args, later in waits:
                        later.value = self.send(*args).value

            def set(self, key, value, px=None, ex=None):
                return self.send("SET", key, value, *(("PX", px) if px else ("EX", int(getattr(ex, "total_seconds", lambda: ex)())) if ex else ()))

            def xclaim(self, key, group, me, least, ids, justid=False, idle=None):
                return self.send("XCLAIM", key, group, me, least, *ids, *(("IDLE", idle) if idle is not None else ()), *(("JUSTID",) if justid else ()))

            async def xreadgroup(self, group, me, streams, block=None, count=None):   # it looks once more, and doesn't wait
                answer = text(library.me.worker.ask("one", command(("XREADGROUP", "GROUP", group, me, "COUNT", count, "STREAMS", *streams, *streams.values()), {})))
                answer = answer.items() if isinstance(answer, dict) else answer
                return library.types.ReadStreamsCallback().transform([[k, [[i, [y for x in (m.items() if isinstance(m, dict) else [m]) for y in x]] for i, m in v]] for k, v in answer]) if answer else None
            mget = lambda self, keys: self.send("MGET", *keys)   # noqa: E731
            delete = lambda self, keys: self.send("DEL", *keys)   # noqa: E731
            srem = lambda self, key, members: self.send("SREM", key, *members)   # noqa: E731
            publish = lambda self, key, value: self.send("PUBLISH", key, value)   # noqa: E731
            zadd = lambda self, key, scores: self.send("ZADD", key, *(x for m, s in scores.items() for x in (s, m)))   # noqa: E731
            xack = lambda self, key, group, ids: self.send("XACK", key, group, *ids)   # noqa: E731
            xdel = lambda self, key, ids: self.send("XDEL", key, *ids)   # noqa: E731
        real = streaq.types.Streaq

        class Functions:
            def __init__(self, client):
                self.client = client

            def __getattr__(self, name):
                shape = list(inspect.signature(inspect.unwrap(getattr(real, name))).parameters.values())[1:]
                keys = sum("KeyT" in str(p.annotation) for p in shape)
                return lambda *args: self.client.send("FCALL", name + streaq.types._postfix, keys, *args)
        module.Streaq = Functions
        self.Client, self.Functions = Client, Functions

    def scripts(self, raw):
        raw.function_load(self.types._code, replace=True)
        return []

    def worker(self, me):
        w = self.streaq.Worker(id=f"worker{me}", idle_timeout=SOON, serializer=repr, deserializer=ast.literal_eval)
        w._redis = self.Client()
        w._lib, w._initialized = self.Functions(w._redis), True
        return w

    def fill(self, raw):
        w = self.worker(0)
        raw.xgroup_create(w._stream_key + "normal", "workers", id="0", mkstream=True)
        raw.xadd(w._stream_key + "normal", {"task_id": "job1", "enqueue_time": 1}, id="1-1")
        raw.set(w._task_key + "job1", self.run(w.serialize({"f": "job", "a": (), "k": {}, "t": 1})))
        self.stream = (w._stream_key + "normal").encode()

    def run(self, work):
        loop = self.asyncio.new_event_loop()
        try:
            return loop.run_until_complete(work)
        finally:
            loop.close()

    def work(self, worker):
        self.me.worker = worker
        w = self.worker(worker.me)

        async def job():
            worker.holding = 1
            worker.ask("work")
        w.task(name="job")(job)

        async def rounds():
            for _ in range(2):
                entries = await w._read_streams_legacy(1) or await w._read_streams_legacy(1, block=True)
                for stream, messages in (entries or {}).items():
                    for i, message, *_ in messages:
                        await w.run_task({**message, "message_id": i, "priority": "normal"})
                        worker.holding = 0
        self.run(rounds())

    def kept(self, content):
        stream = {k: v for k, _, v, _ in content}[self.stream]
        (name, last, waits), = stream[1]
        return bool(stream[0]) and (bool(waits) or last != b"1-1")


class Taskiq:
    """taskiq's broker on a stream of Redis, by its own listen()"""
    name, finds = "taskiq-redis, RedisStreamBroker", True

    def __init__(self, redis):
        import asyncio
        import redis.asyncio
        import redis.asyncio.lock
        import taskiq_redis.redis_broker as module
        self.module, self.asyncio, self.me, library = module, asyncio, threading.local(), self
        name = lambda: types.SimpleNamespace(hex=f"lock{self.me.worker.me}")   # noqa: E731
        redis.asyncio.lock.uuid = types.SimpleNamespace(uuid1=name, uuid4=name)
        logging.disable(logging.CRITICAL)
        warnings.filterwarnings("ignore", "coroutine .* was never awaited")   # of workers that are stopped on the way
        self.release = redis.asyncio.lock.Lock.LUA_RELEASE_SCRIPT

        class Enough(Exception):
            pass
        self.Enough = Enough

        class Pipe(redis.asyncio.client.Pipeline):
            async def execute(self, raise_on_error=True):
                self.watches = False
                return transaction(self, redis)

        class Pool(redis.asyncio.Redis):
            def __init__(self, **_):
                super().__init__()

            async def __aenter__(self):
                return self

            async def __aexit__(self, *_):
                pass

            async def execute_command(self, *args, **options):
                worker = library.me.worker
                if args[0] == "XREADGROUP":   # a round begins: it looks at once, and doesn't wait
                    if not library.me.rounds:
                        raise library.Enough
                    library.me.rounds -= 1
                    worker.ask("clock")
                    at = args.index(b"BLOCK") if b"BLOCK" in args else args.index("BLOCK")
                    args = (*args[:at], *args[at + 2:])
                return worker.ask("one", command(args, options))

            def pipeline(self, transaction=True, shard_hint=None):
                pipe = Pipe(self.connection_pool, self.response_callbacks, transaction, shard_hint)
                pipe.worker = library.me.worker
                return pipe
        module.Redis = Pool

    def scripts(self, raw):
        return [types.SimpleNamespace(script=self.release)]

    def fill(self, raw):
        raw.xgroup_create("taskiq", "taskiq", id="0", mkstream=True)
        raw.xadd("taskiq", {"data": "job1"}, id="1-1")

    def work(self, worker):
        self.me.worker, self.me.rounds = worker, 2
        broker = self.module.RedisStreamBroker("redis://nowhere", consumer_name=f"worker{worker.me}", idle_timeout=SOON * 1000)

        async def listen():
            try:
                async for message in broker.listen():
                    worker.holding = 1
                    worker.ask("work")
                    await message.ack()
                    worker.holding = 0
            except self.Enough:
                pass
        loop = self.asyncio.new_event_loop()
        try:
            loop.run_until_complete(listen())
        finally:
            loop.close()

    def kept(self, content):
        stream = {k: v for k, _, v, _ in content}[b"taskiq"]
        (name, last, waits), = stream[1]
        return bool(waits) or last != b"1-1"


class Chord:
    name, workers, sends = "celery, a chord", 3, True

    def __init__(self, redis):
        import celery
        import celery.backends.redis as module
        self.module, self.Client = module, clients(redis)
        self.app = celery.Celery("x", backend="redis://nowhere", broker="memory://")
        self.app.__dict__["amqp"] = types.SimpleNamespace(_retry_publish=lambda send, *args: send(*args))
        self.restore = module.GroupResult.restore
        logging.disable(logging.CRITICAL)

    def backend(self, client):
        backend = self.module.RedisBackend(app=self.app, url="redis://nowhere")
        backend.__dict__["client"] = client
        return backend

    def scripts(self, raw):
        m = self.module
        return [types.SimpleNamespace(script=x) for x in (m.CHORD_PART_RETURN_LUA, m.CHORD_CLEANUP_LUA, m.CHORD_CLAIM_EXTEND_LUA)]

    def fill(self, raw):
        self.backend(raw).set_chord_size("group", 2)

    def work(self, worker):
        client = self.Client()
        client.worker = worker
        backend, m = self.backend(client), self.module
        part = worker.me if worker.me < 2 else worker.ask("again")
        m.uuid4 = lambda: types.SimpleNamespace(hex=f"claim{worker.me}")
        m.maybe_signature = lambda chord, app: types.SimpleNamespace(options={}, delay=lambda results: worker.ask("work"))
        m.GroupResult = types.SimpleNamespace(restore=lambda group, app: self.restore(group, backend=backend))
        worker.holding = 1
        backend.on_chord_part_return(types.SimpleNamespace(id=f"part{part}", group="group", group_index=part, chord={}), "SUCCESS", part)
        worker.holding = 0

    def kept(self, content):
        return False


class Table:
    def __init__(self, library, server, workers=2):
        self.library, self.server, self.workers = library, server, workers
        self.places, self.place_ids, self.contents, self.content_ids, self.answers, self.answer_ids = [None], {}, [None], {}, [None], {}
        self.goes, self.does, self.passes = {}, {}, {}
        server.raw.flushall()
        library.fill(server.raw)
        self.content = self.number(server.content(), self.contents, self.content_ids)
        self.start = [self.place(me, ()) for me in range(workers)]

    @staticmethod
    def number(x, items, ids):
        if x not in ids:
            ids[x] = len(items)
            items.append(x)
        return ids[x]

    def place(self, me, way):
        """Where a worker stands after these answers: (me, way, what it asks, does it hold the job, has it read the clock to send something, what it read last)"""
        worker = Worker(self.library, me, [self.answers[a] for a in way])
        at, holding, sending, late = worker.at, worker.holding, worker.sending, worker.late
        worker.halt()
        return self.number((me, way, at, holding, sending, late), self.places, self.place_ids)

    def go(self, place, answer):
        if (place, answer) not in self.goes:
            me, way = self.places[place][:2]
            self.goes[place, answer] = self.place(me, (*way, answer))
        return self.goes[place, answer]

    def say(self, answer):
        return self.number(pickle.dumps(answer), self.answers, self.answer_ids)

    def request(self, place):
        return self.places[place][2]

    def do(self, content, place):
        """(content of the server after the command, its answer)"""
        request = self.request(place)
        if (content, request) not in self.does:
            self.server.put(self.contents[content])
            answer = self.say(self.server.do(request))
            self.does[content, request] = self.number(self.server.content(), self.contents, self.content_ids), answer
        return self.does[content, request]

    def passed(self, content):
        """The same content when time has gone on"""
        if content not in self.passes:
            self.server.put(self.contents[content], due=True)
            self.passes[content] = self.number(self.server.content(), self.contents, self.content_ids)
        return self.passes[content]


def search(table, can):
    """(states, {rule: the shortest steps})"""
    everyone, sends = range(table.workers), getattr(table.library, "sends", False)
    kept = {}
    first = (table.content, tuple(table.start), frozenset(), 0, False)   # content, places, crashed, how often it was done, has time passed
    come, todo, found = {first: None}, collections.deque([first]), {}
    put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
    while todo:
        s = todo.popleft()
        content, at, out, done, late = s
        if content not in kept:
            kept[content] = table.library.kept(table.contents[content])
        up = [i for i in everyone if i not in out]
        held = [i for i in up if table.places[at[i]][3]] if not sends else [i for i in up if table.request(at[i])[0] not in ("end", "raised", "again") or table.request(at[i])[0] == "again" and out]
        bad = {"Kept": not done and not held and not kept[content], "Once": done > 1, "Alone": getattr(table.library, "alone", False) and len(held) > 1,
               "Found": getattr(table.library, "finds", False) and not done and not held and bool(up) and all(table.request(at[i])[0] == "end" for i in up) and any(table.places[at[i]][5] for i in up)}
        for rule in bad:
            if bad[rule] and rule not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[rule] = steps[::-1]
        new = []
        for i in up:
            request = table.request(at[i])
            if request[0] in ("end", "raised"):
                continue
            if request[0] == "again" and not out:
                continue   # nobody has crashed
            if "Crash" in can and i in getattr(table.library, "fails", everyone) and len(out) < getattr(table.library, "crashes", 1):
                new.append(((i, "crashes"), (content, at, out | {i}, done, late)))
            if request[0] == "again":
                new.append(((i, "is given the task of the one that crashed"), (content, put(at, i, table.go(at[i], table.say(min(out)))), out, done, late)))
            elif request[0] == "clock":
                new.append(((i, None), (content, put(at, i, table.go(at[i], table.say(int(late)))), out, done, late)))
            elif request[0] == "pause":   # so that the job takes some time
                new.append(((i, request), (content, put(at, i, table.go(at[i], table.say(None))), out, done, late)))
            elif request[0] == "work":
                new.append(((i, "does the job"), (content, put(at, i, table.go(at[i], table.say(None))), out, min(done + 1, 2), late)))
            else:
                after, answer = table.do(content, at[i])
                new.append(((i, request), (after, put(at, i, table.go(at[i], answer)), out, done, late)))
        if not late and ("Stall" in can or (out or not getattr(table.library, "beats", False)) and not any(table.places[at[i]][3] or table.places[at[i]][4] for i in up)):
            new.append(((None, "time goes on"), (table.passed(content), at, out, done, True)))
        for step, t in new:
            if t not in come:
                come[t] = (s, step)
                todo.append(t)
    return len(come), found


def module(table):
    requests = {}
    for p in range(1, len(table.places)):
        requests.setdefault(table.request(p), len(requests) + 1)
    kinds = {r: {"end": "end", "raised": "end", "clock": "clock", "work": "work", "pause": "pause", "again": "again"}.get(r[0], "redis") for r in requests}
    ways = {p: {} for p in range(1, len(table.places))}
    for (p, a), q in table.goes.items():
        ways[p][a] = q
    does = {c: {} for c in range(1, len(table.contents))}
    for (c, r), (after, answer) in table.does.items():
        does[c][requests[r]] = (after, answer)
    row = lambda d, say: "(" + " @@ ".join(f"{k} :> {say(v)}" for k, v in sorted(d.items())) + ")" if d else "<<>>"   # noqa: E731
    n = table.say(None)
    return f"""---- MODULE Queue ----
(* Written by check_queues.py: Ask and Way are what the library does, and Does is what Redis does. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANTS Crash, Stall
Workers == 1..{table.workers}
Ask == <<{', '.join(str(requests[table.request(p)]) for p in ways)}>>
Kind == <<{', '.join('"%s"' % kinds[table.request(p)] for p in ways)}>>
Holds == <<{', '.join(str(bool(table.places[p][3])).upper() for p in ways)}>>
Busy == <<{', '.join(str(bool(table.places[p][3] or table.places[p][4])).upper() for p in ways)}>>
SawLate == <<{', '.join(str(bool(table.places[p][5])).upper() for p in ways)}>>
Way == <<{', '.join(row(w, str) for w in ways.values())}>>
Does == <<{', '.join(row(d, lambda v: '<<%d, %d>>' % v) for d in does.values())}>>
Passes == <<{', '.join(str(table.passes.get(c, 0)) for c in does)}>>
InRedis == <<{', '.join(str(bool(table.library.kept(table.contents[c]))).upper() for c in does)}>>

VARIABLES content, at, out, done, late
vars == <<content, at, out, done, late>>
Init == content = {table.content} /\\ at = <<{', '.join(map(str, table.start))}>> /\\ out = {{}} /\\ done = 0 /\\ late = FALSE
Up == Workers \\ out
Goes(w, answer) == at' = [at EXCEPT ![w] = Way[at[w]][answer]]
Turn(w) == /\\ w \\in Up /\\ UNCHANGED <<out, late>>
           /\\ CASE Kind[at[w]] = "clock" -> Goes(w, IF late THEN {table.say(1)} ELSE {table.say(0)}) /\\ UNCHANGED <<content, done>>
                [] Kind[at[w]] = "work" -> Goes(w, {n}) /\\ done' = (IF done < 2 THEN done + 1 ELSE 2) /\\ UNCHANGED content
                [] Kind[at[w]] = "pause" -> Goes(w, {n}) /\\ UNCHANGED <<content, done>>
                [] Kind[at[w]] = "redis" -> LET got == Does[content][Ask[at[w]]] IN content' = got[1] /\\ Goes(w, got[2]) /\\ UNCHANGED done
                [] Kind[at[w]] = "again" -> out # {{}} /\\ Goes(w, IF 1 \\in out THEN {table.say(0)} ELSE {table.say(1)}) /\\ UNCHANGED <<content, done>>
                [] Kind[at[w]] = "end" -> FALSE /\\ UNCHANGED <<content, at, done>>
Crashes(w) == Crash /\\ w \\in {{{', '.join(str(i + 1) for i in getattr(table.library, 'fails', range(table.workers)))}}} \\ out /\\ Cardinality(out) < {getattr(table.library, 'crashes', 1)} /\\ Kind[at[w]] \\notin {{"end", "again"}} /\\ out' = out \\union {{w}} /\\ UNCHANGED <<content, at, done, late>>
Held == {{w \\in Up : Holds[at[w]]}}
Passes1 == ~late /\\ (Stall \\/ ({'out # {}' if getattr(table.library, 'beats', False) else 'TRUE'} /\\ \\A w \\in Up : ~Busy[at[w]])) /\\ late' = TRUE /\\ content' = Passes[content] /\\ UNCHANGED <<at, out, done>>
Next == Passes1 \\/ \\E w \\in Workers : Turn(w) \\/ Crashes(w)
Spec == Init /\\ [][Next]_vars
Kept == done > 0 \\/ {'InRedis[content] \\/ Held # {}' if not getattr(table.library, "sends", False) else '(\\E w \\in Up : Kind[at[w]] \\notin {"end", "again"} \\/ (Kind[at[w]] = "again" /\\ out # {}))'}
Once == done < 2
Alone == Cardinality(Held) < 2
Found == ~(done = 0 /\\ Held = {{}} /\\ Up # {{}} /\\ (\\A w \\in Up : Kind[at[w]] = "end") /\\ \\E w \\in Up : SawLate[at[w]])
====
"""


def tlc(jar, text, can, rules):
    config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nCONSTANTS\n" + "".join(f"  {c} = {str(c in can).upper()}\n" for c in ("Crash", "Stall")) + "".join(f"INVARIANT {r}\n" for r in rules)
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Queue.tla", text), ("Queue.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx2g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "2", "Queue.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-300:])
    return int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", "")), broken and broken[1]


def words(step):
    who, what = step
    if who is None:
        return what
    if what == "does the job" and SENDS:
        what = "sends the job"
    if isinstance(what, str):
        return f"worker {who + 1} {what}"
    sent = [[a.decode(errors="replace") if isinstance(a, bytes) else str(a) for a in c[0]] for c in (what[2:] if what[0] == "all" else what[1:] if what[0] == "one" else [])]
    shown = " and ".join(" ".join(c)[:60] for c in sent) or what[0]
    if sent and sent[0][0] == "EVALSHA":   # the script and its words
        shown = "script " + (next((a for a in sent[0] if a in ("fetch", "ack", "enqueue")), None) or SCRIPTS.get(sent[0][1]) or sent[0][1][:8])
    return f"worker {who + 1} sends {shown}"


def main():
    for package in ("dramatiq", "huey", "rq", "rq_needs", "celery_needs", "celery", "arq", "saq", *(("streaq_needs", "streaq") if sys.argv[2:] == ["streaq"] else ()), *(("buildbot_needs", "torch_needs", "taskiq_needs", "taskiq") if sys.argv[2:] == ["taskiq"] else ()), "redis" if sys.argv[2:] != ["arq"] else "redis5"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import redis
    wrong, only = 0, sys.argv[2:]   # arq alone, as it asks for a redis-py below 6
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = Redis(redis, socket)
            libraries = [Arq(redis)] if only == ["arq"] else [Dramatiq(redis), Huey(redis, False), Huey(redis, True), Rq(redis, ['q']), Rq(redis, ['q', 'other']), Chord(redis)] if only not in (["taskiq"], ["saq"], ["streaq"]) else [{'taskiq': Taskiq, 'saq': Saq, 'streaq': Streaq}[only[0]](redis)]
            for library in (*libraries[:3], libraries[-1]) if len(libraries) > 1 else libraries if only in (["taskiq"], ["saq"], ["streaq"]) else ():   # the scripts are there, as on a server that is in use
                for thing in library.broker(server.raw, 0).scripts.values() if isinstance(library, Dramatiq) else library.scripts(server.raw) if isinstance(library, (Chord, Taskiq, Saq, Streaq)) else [getattr(library.storage(server.raw), n) for n in ("_reserve", "_sweep")]:
                    SCRIPTS[server.raw.script_load(thing.script)] = next((w for w, sign in (("'part is done'", "SISMEMBER"), ("'tidy up'", "done_expires"), ("'is the claim still mine'", "EXISTS")) if isinstance(library, Chord) and sign in thing.script), None)
            for library, (when, can) in itertools.product(libraries, CASES):
                if only and not any(library.name.startswith(o) for o in only):
                    continue
                SENDS[:] = [1] if getattr(library, "sends", False) else []
                table = Table(library, server, getattr(library, "workers", 2))
                states, found = search(table, can)
                assert {"work", "end"} <= {table.request(p)[0] for p in range(1, len(table.places))}, f"{library.name}: nothing was ever done, but {[p[2] for p in table.places[1:] if p[2][0] == 'raised']}"
                text, rules = module(table), ("Kept", "Once", *(("Found",) if getattr(library, "finds", False) else ()))
                there, broken = tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in rules if r not in found])
                if broken or there != states or any(tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                print(f"{'FAILS' if found else 'holds'}  {library.name}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)" + (f"  raised: {raised}" if raised else ""))
                for rule, steps in found.items():
                    print(f"       {rule}:")
                    for step in steps:
                        if step[1]:
                            print(f"         {words(step)}")
                sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
