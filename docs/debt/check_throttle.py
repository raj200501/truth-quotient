"""Limits for requests and failed logins (from PyPI), with a cache on a real Redis server, under TLC: is the count right, if requests come at the same time?

  python docs/debt/check_throttle.py FOLDER      needs $TQ_TLA_JAR and redis-server

FOLDER has django-ratelimit and django-axes (in vote/), djangorestframework and django-defender (rate/), redis, and Django 5.2 and asgiref (plans/), unpacked.  Each request goes to a server of its own, and through the library's own code and Django's own cache for Redis.  Every command is run by Redis, once for every content that comes up.
Steps, table and search are those of check_queues.py.  The rules:
  Once  for django-ratelimit and Django REST framework, with a limit of one: no more than one of the three requests is let through
  Kept  for django-axes and django-defender: if two logins have failed, both are in the count, and with that the next one is locked out"""
import logging
import os
import pickle
import subprocess
import sys
import tempfile
import threading
import time
import types
import warnings

import check_queues

ME = threading.local()


def cache(redis):
    """Django's own cache for Redis, whose commands go through the worker"""
    from django.core.cache.backends.redis import RedisCache, RedisCacheClient
    kind = check_queues.clients(redis)

    class Client(RedisCacheClient):
        def get_client(self, key=None, *, write=False):
            client = kind()
            client.worker = ME.worker
            return client

    class Cache(RedisCache):
        _cache = property(lambda self: Client(["redis://localhost"]))
    return Cache("redis://localhost", {})


class Limit:
    """What is done is that a request is let through"""
    workers = 3

    def fill(self, raw):
        pass

    def kept(self, content):
        return True

    def work(self, worker):
        ME.worker = worker
        if self.allows():
            worker.ask("work")


class Ratelimit(Limit):
    name, rule = "django-ratelimit, 1 in an hour, 3 requests", "Once"

    def __init__(self, store):
        import django_ratelimit.core as module
        module.caches = {"default": store}
        module.time = types.SimpleNamespace(time=lambda: 1000.0)
        self.module = module

    def allows(self):
        return not self.module.is_ratelimited(types.SimpleNamespace(method="POST", limited=False), group="g", key=lambda group, request: "k", rate="1/h", increment=True)


class Rest(Limit):
    name, rule = "Django REST framework, SimpleRateThrottle, 1 in an hour, 3 requests", "Once"

    def __init__(self, store):
        from rest_framework.throttling import SimpleRateThrottle

        class Throttle(SimpleRateThrottle):
            rate, cache, timer = "1/hour", store, staticmethod(lambda: 1000.0)

            def get_cache_key(self, request, view):
                return "k"
        self.kind = Throttle

    def allows(self):
        return self.kind().allow_request(None, None)


class Failures:
    """Both have failed from the beginning; what is done is that one of them is told that it is locked out"""
    workers, rule = 2, "Kept"

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker, worker.holding = worker, 1
        self.fail()
        worker.holding = 0


class Axes(Failures):
    name = "django-axes, AxesCacheHandler, 2 failed logins"

    def __init__(self, store):
        from axes.handlers import cache as module
        self.module, self.store = module, store

    def fail(self):
        handler = self.module.AxesCacheHandler.__new__(self.module.AxesCacheHandler)
        handler.cache = self.store
        request = types.SimpleNamespace(axes_locked_out=False, axes_ip_address="1.2.3.4", axes_user_agent="x", axes_path_info="/", axes_http_accept="", GET={}, POST={}, META={}, method="POST")
        handler.user_login_failed("axes", {"username": "u"}, request)

    def kept(self, content):
        return any(b"axes" in key and value in (b"2", pickle.dumps(2)) for key, _, value, _ in content)


class Defender(Failures):
    name = "django-defender, 2 failed logins, of which 1 is allowed"

    def __init__(self, redis):
        from defender import config, utils
        config.IP_FAILURE_LIMIT = config.USERNAME_FAILURE_LIMIT = 1
        config.LOCKOUT_COOLOFF_TIMES = [10 ** 9]   # so that 'time goes on' doesn't end the block, which is the question here
        self.kind, self.utils = check_queues.clients(redis), utils
        utils.get_approx_account_lockouts_from_login_attempts = lambda *_, **__: 0   # this asks the database, how long it is to last
        utils.send_ip_block_signal = utils.send_username_block_signal = lambda *_: None

    def fail(self):
        client = self.kind()
        client.worker = ME.worker
        self.utils.REDIS_SERVER = types.SimpleNamespace(pipeline=lambda: own(client).pipeline(), set=lambda *a, **k: own(client).set(*a, **k), get=lambda *a: own(client).get(*a), expire=lambda *a: own(client).expire(*a), keys=None)
        self.utils.record_failed_attempt("1.2.3.4", "u")

    def kept(self, content):
        blocked = [key for key, *_ in content if b"blocked" in key]
        return len(blocked) == 2


def own(client):
    """The client of the worker who asks, as the module has only one"""
    client.worker = ME.worker
    return client


def main():
    folder = os.path.abspath(sys.argv[1])
    for package in ("redis", "plans", "vote/needs", "vote/django-ratelimit", "vote/django-axes", "rate/djangorestframework", "rate/django-defender"):
        sys.path.insert(0, os.path.join(folder, package))
    from django.conf import settings
    settings.configure(USE_TZ=True, SECRET_KEY="x", AXES_HANDLER="axes.handlers.cache.AxesCacheHandler", AXES_FAILURE_LIMIT=2, DEFENDER_REDIS_URL="redis://localhost:1/0",
                       INSTALLED_APPS=["django.contrib.contenttypes", "django.contrib.auth", "axes", "defender"], DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}})
    import django
    import redis
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    django.setup()
    store, wrong = cache(redis), 0
    with tempfile.TemporaryDirectory() as where:
        socket = os.path.join(where, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", where], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = check_queues.Redis(redis, socket)
            for library in (Ratelimit(store), Rest(store), Axes(store), Defender(redis)):
                table = check_queues.Table(library, server, library.workers)
                states, found = check_queues.search(table, ())
                found = {r: s for r, s in found.items() if r == library.rule}
                kinds = {p[2][0] for p in table.places[1:]}
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert not raised and "end" in kinds and ("work" in kinds or library.rule == "Kept"), raised
                text, jar = check_queues.module(table), os.environ["TQ_TLA_JAR"]
                there, broken = check_queues.tlc(jar, text, (), [] if found else [library.rule])
                if broken or there != states or found and check_queues.tlc(jar, text, (), [library.rule])[1] != library.rule:
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if found else 'holds'}  {library.name}: {library.rule} {'fails' if found else 'holds'} ({states:,} states)")
                for step in found.get(library.rule, ()):
                    if step[1]:
                        print(f"         {''.join(c for c in check_queues.words(step) if c.isprintable()).replace('worker', 'request').replace('does the job', 'is let through').encode('ascii', 'ignore').decode()[:150]}")
                sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
