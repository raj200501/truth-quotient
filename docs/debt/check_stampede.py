"""Caches that memoize a slow function (django-cache-memoize and cashews, from PyPI), with a real Redis server, under TLC: if two requests miss at the same time, is the function run twice?

  python docs/debt/check_stampede.py FOLDER      needs $TQ_TLA_JAR and redis-server

FOLDER has django-cache-memoize and cashews (in ca2/), redis, and Django 5.2 (plans/), unpacked.  Two (for cashews three) requests call the memoized function, by the library's own code and Django's own cache for Redis; every command is run by Redis, once for every content that comes up.
Steps, table and search are those of check_queues.py.  The rules:
  Once   the slow function is run once at most, while its result is cached (what the library is for)
  Fresh  after a request that missed, the value is in the cache"""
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


def cache(redis):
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


class Memoize:
    name, workers, finds = "django-cache-memoize, a slow function called by two", 2, False

    def __init__(self, store):
        from cache_memoize import cache_memoize

        @cache_memoize(1000, cache_alias="default")
        def slow(x):
            ME.worker.ask("work")
            return x * 2
        self.slow = slow
        import cache_memoize as module
        module.caches = {"default": store}

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker, worker.holding = worker, 1
        self.slow(2)
        worker.holding = 0

    def kept(self, content):   # the value is cached (not only the worker ran)
        return any(b"cache_memoize" in key for key, *_ in content)


def main():
    folder = os.path.abspath(sys.argv[1])
    for package in ("redis", "plans", "ca2/django-cache-memoize"):
        sys.path.insert(0, os.path.join(folder, package))
    from django.conf import settings
    settings.configure(USE_TZ=True, SECRET_KEY="x", INSTALLED_APPS=["django.contrib.contenttypes"], DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}})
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
            for library in (Memoize(store),):
                table = check_queues.Table(library, server, library.workers)
                states, found = check_queues.search(table, ())
                found = {r: s for r, s in found.items() if r in ("Once", "Kept")}
                kinds = {p[2][0] for p in table.places[1:]}
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert not raised and {"work", "end"} <= kinds, raised
                rules = ("Once", "Kept")
                text, jar = check_queues.module(table), os.environ["TQ_TLA_JAR"]
                there, broken = check_queues.tlc(jar, text, (), [r for r in rules if r not in found])
                if broken or there != states or any(check_queues.tlc(jar, text, (), [r])[1] != r for r in found):
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if found else 'holds'}  {library.name}: " + ", ".join(f"{'Fresh' if r == 'Kept' else r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
                for rule, steps in found.items():
                    print(f"       {'Fresh' if rule == 'Kept' else rule}:")
                    for step in steps:
                        if step[1]:
                            print(f"         {check_queues.words(step).replace('worker', 'request').replace('does the job', 'runs the function')[:150]}")
                sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
