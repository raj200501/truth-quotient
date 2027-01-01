"""Idempotency keys (three packages from PyPI) on a real Redis server, under TLC: is one payment made twice, if its request is sent twice?

  python docs/debt/check_idem.py FOLDER [--fixed]      needs $TQ_TLA_JAR and redis-server

FOLDER has django-idempotency-key, asgi-idempotency-header and aws-lambda-powertools, unpacked (in idem/), and django, asgiref, redis, and what they need (wf/needs, ob/needs2, idem/needs).  The same request with the same key comes to two servers, and goes through the library's own code.
Each command is run by Redis, once for every content that comes up.  Steps, table and search are those of check_queues.py.  For AWS Lambda Powertools a third server had the request first, and time goes on by more than it may take.  The rules:
  Once   the payment isn't made twice
  Alone  never do two make it at the same time
  Kept   if it wasn't made, and nobody is at it, a request that comes later can still make it
With --fixed, django-idempotency-key takes the key in one step before the view is run."""
import asyncio
import datetime
import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import warnings

import check_queues

ME = threading.local()


def ask(*args):
    return ME.worker.ask("one", (args, ()))


def pay():
    ME.worker.holding = 1
    ME.worker.ask("pause")
    ME.worker.ask("work")


class Django:
    name, alone, workers = "django-idempotency-key, with its lock in Redis", True, 2

    def __init__(self, fixed):
        import idempotency_key.middleware as middleware
        import idempotency_key.storage as storage
        self.middleware, self.storage, self.fixed = middleware, storage, fixed

        class Cache:
            def __contains__(self, key):
                return bool(ask("EXISTS", key))

            def get(self, key):
                return ask("GET", key)

            def set(self, key, value):
                ask("SET", key, value)
        storage.caches = {"default": Cache()}

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker
        one = self.middleware.IdempotencyKeyMiddleware.__new__(self.middleware.IdempotencyKeyMiddleware)
        one.storage = self.storage.CacheKeyStorage()
        one.encoder = types.SimpleNamespace(encode_key=lambda request, key: "key")
        one.storage_lock = types.SimpleNamespace(acquire=lambda: bool(ask("SET", "MyLock", "x", "NX")), release=lambda: ask("DEL", "MyLock"))

        def view(request):
            pay()
            return types.SimpleNamespace(status_code=201)
        request = types.SimpleNamespace(META={"HTTP_IDEMPOTENCY_KEY": "1"}, method="POST", path="/")

        def get_response(request):   # as Django does it
            answer = one.process_view(request, view, (), {})
            if answer is None and self.fixed and not ask("SET", "taken", "x", "NX"):
                answer = types.SimpleNamespace(status_code=409)
            return answer or view(request)
        one.get_response = get_response
        one(request)
        worker.holding = 0

    def kept(self, content):
        return not any(key == b"taken" for key, *_ in content)


class Asgi:
    name, alone, workers = "asgi-idempotency-header, RedisBackend", True, 2

    def __init__(self):
        from idempotency_header_middleware.backends.redis import RedisBackend
        from idempotency_header_middleware.middleware import IdempotencyHeaderMiddleware
        self.kind, self.backend = IdempotencyHeaderMiddleware, RedisBackend

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker

        class Client:
            def __getattr__(self, name):
                async def command(*args):
                    return ask(name.upper(), *args)
                return command
        backend = self.backend(Client())

        async def app(scope, receive, send):
            pay()
            await send({"type": "http.response.start", "status": 201, "headers": [(b"content-type", b"application/json")]})
            await send({"type": "http.response.body", "body": b'{"paid": 1}'})

        async def send(message):
            pass
        scope = {"type": "http", "method": "POST", "headers": [(b"idempotency-key", b"1")]}
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(self.kind(app, backend=backend)(scope, None, send))
        finally:
            loop.close()
        worker.holding = 0

    def kept(self, content):   # a member of the set never runs out
        return not any(key == b"idempotency-key-keys" for key, *_ in content)


class Powertools:
    name, alone, workers, fails, beats = "AWS Lambda Powertools, with Redis", True, 3, (0,), True

    def __init__(self):
        from aws_lambda_powertools.utilities.idempotency import IdempotencyConfig, idempotent_function
        from aws_lambda_powertools.utilities.idempotency.persistence import base, datarecord, redis
        from aws_lambda_powertools.utilities.idempotency import base as handler
        from aws_lambda_powertools.utilities.idempotency.exceptions import IdempotencyAlreadyInProgressError, IdempotencyInconsistentStateError
        self.config, self.decorate, self.redis, self.refused = IdempotencyConfig, idempotent_function, redis, (IdempotencyAlreadyInProgressError, IdempotencyInconsistentStateError)

        class Now(datetime.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls.fromtimestamp(1000 + 600 * self.late())
        clock = types.SimpleNamespace(datetime=Now, timedelta=datetime.timedelta)
        for module in (base, datarecord, redis, handler):
            module.dt = clock if hasattr(module, "dt") else None
            if hasattr(module, "datetime"):
                module.datetime = clock

    def late(self):
        return ME.worker.ask("clock")

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker

        def put(name, value, ex=None, nx=False):
            return ask("SET", name, value, *(("EX", ex) if ex else ()), *(("NX",) if nx else ()))
        client = types.SimpleNamespace(get=lambda name: ask("GET", name), set=put, delete=lambda name: ask("DEL", name), get_connection_kwargs=lambda: {})
        store = self.redis.CachePersistenceLayer(client=client)
        config = self.config(expires_after_seconds=10 * 86400)
        config.register_lambda_context(types.SimpleNamespace(get_remaining_time_in_millis=lambda: 60000))

        def charge(order):
            pay()
            return {"paid": 1}
        charge.__module__, charge.__qualname__ = "shop", "charge"
        try:
            self.decorate(charge, data_keyword_argument="order", persistence_store=store, config=config)(order={"n": 1})
        except self.refused:
            pass
        worker.holding = 0

    def kept(self, content):
        for key, _, value, _ in content:
            if not key.endswith(b":lock"):
                record = json.loads(value)
                return record["status"] == "COMPLETED" or "in_progress_expiration" in record
        return True


def main():
    for package in ("django", "asgiref", "redis", "wf/needs", "ob/needs2", "idem/needs", "idem/django-idempotency-key", "idem/asgi-idempotency-header", "idem/aws-lambda-powertools"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    from django.conf import settings
    settings.configure(USE_TZ=True)
    import redis
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    wrong, fixed = 0, "--fixed" in sys.argv
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = check_queues.Redis(redis, socket)
            for library in (Django(fixed), *([] if fixed else [Asgi(), Powertools()])):
                for when, can in check_queues.CASES[:2]:
                    table = check_queues.Table(library, server, library.workers)
                    states, found = check_queues.search(table, can)
                    known = {"TypeError: int() argument must be a string, a bytes-like object or a real number, not 'NoneType'"} if isinstance(library, Asgi) else set()
                    raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                    assert raised <= known and {"work", "end"} <= {p[2][0] for p in table.places[1:]}, raised
                    text, rules, jar = check_queues.module(table), ("Once", "Alone", "Kept"), os.environ["TQ_TLA_JAR"]
                    there, broken = check_queues.tlc(jar, text, can, [r for r in rules if r not in found])
                    if broken or there != states or any(check_queues.tlc(jar, text, can, [r])[1] != r for r in found):
                        wrong += 1
                        print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                    print(f"{'FAILS' if found else 'holds'}  {library.name}{', fixed' if fixed else ''}, {when.replace('worker', 'server')}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)" + (f"; a request may end with {raised.pop()}" if raised else ""))
                    for rule, steps in found.items():
                        print(f"       {rule}:")
                        for step in steps:
                            if step[1]:
                                print(f"         {check_queues.words(step).replace('worker', 'server').replace('does the job', 'makes the payment')[:180]}")
                    sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
