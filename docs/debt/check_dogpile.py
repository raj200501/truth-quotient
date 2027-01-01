"""dogpile.cache (from PyPI) with a Redis server, under TLC: is a value that is missing or has expired made by one program only?

  python docs/debt/check_dogpile.py FOLDER [--fixed]      needs $TQ_TLA_JAR and redis-server

FOLDER has dogpile.cache, redis, and decorator and stevedore (in dogpile_needs), unpacked.  Two or three programs each ask once for the same value, by get_or_create with distributed_lock.
Steps, table and search are those of check_queues.py; here "the job" is to make the value.  The rules:
  Once   it is made once only
  Alone  never do two make it at the same time"""
import inspect
import os
import subprocess
import sys
import tempfile
import textwrap
import threading
import time
import types

import check_queues

NOW = 10 ** 9
ME = threading.local()


class GaveUp(Exception):
    pass


class Dogpile:
    alone, beats, workers = True, True, 2   # beats: no time goes by if nothing fails

    def __init__(self, redis, old, workers=2):
        import dogpile.cache
        import dogpile.cache.region
        import dogpile.lock
        import redis.lock
        self.name, self.old, self.workers = f"dogpile.cache, {workers} programs, " + ("the value has expired" if old else "no value yet"), old, workers
        self.make, self.release = dogpile.cache.make_region, redis.lock.Lock.LUA_RELEASE_SCRIPT
        frozen = types.SimpleNamespace(time=lambda: NOW)
        dogpile.cache.region.time = dogpile.lock.time = frozen
        redis.lock.uuid = types.SimpleNamespace(uuid4=lambda: types.SimpleNamespace(hex=f"lock{ME.worker.me}"))

        def sleep(_):   # it waits for the lock: here it tries three times
            ME.waits += 1
            if ME.waits == 3:
                raise GaveUp
        redis.lock.mod_time = types.SimpleNamespace(sleep=sleep, monotonic=lambda: 0)
        if "--fixed" in sys.argv and not hasattr(dogpile.lock, "into"):   # it looks again after it got the lock, also if there was an old value
            source = inspect.getsource(dogpile.lock.Lock._enter_create)
            assert source.count("if not has_value:") == 1
            exec(textwrap.dedent(source).replace("if not has_value:", "if True:"), vars(dogpile.lock), into := {})
            dogpile.lock.Lock._enter_create, dogpile.lock.into = into["_enter_create"], into
        self.Client = check_queues.clients(redis)

    def region(self, client):
        region = self.make().configure("dogpile.cache.redis", expiration_time=3600, arguments={"distributed_lock": True, "lock_timeout": check_queues.SOON, "thread_local_lock": False})
        region.backend.writer_client = region.backend.reader_client = client
        return region

    def scripts(self, raw):
        return [types.SimpleNamespace(script=self.release)]

    def fill(self, raw):
        if self.old:
            region = self.region(raw)
            region.set("x", "old")
            raw.set("x", raw.get("x").replace(str(NOW).encode(), str(NOW - 7200).encode()))
            assert region.get("x", ignore_expiration=True) == "old" and region.get("x") != "old"

    def work(self, worker):
        ME.worker, ME.waits = worker, 0
        client = self.Client()
        client.worker = worker

        def make():
            worker.holding = 1
            worker.ask("work")
            worker.ask("pause")
            worker.holding = 0
            return "new"
        try:
            self.region(client).get_or_create("x", make)
        except GaveUp:
            pass

    def kept(self, content):
        return True


def main():
    for package in ("dogpile_needs", "dogpile.cache", "redis"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import redis
    wrong = 0
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = check_queues.Redis(redis, socket)
            for library, (when, can) in [(Dogpile(redis, False), ("nothing fails", ())), (Dogpile(redis, True), ("nothing fails", ())), (Dogpile(redis, True, 3), ("nothing fails", ())),
                                         (Dogpile(redis, False), ("a program may take longer than lock_timeout", ("Stall",)))]:
                for thing in library.scripts(server.raw):
                    check_queues.SCRIPTS[server.raw.script_load(thing.script)] = "'release the lock if it is mine'"
                table = check_queues.Table(library, server, library.workers)
                states, found = check_queues.search(table, can)
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert {"work", "end"} <= {p[2][0] for p in table.places[1:]}, f"nothing was ever made, but {raised}"
                text, rules = check_queues.module(table), ("Once", "Alone")
                there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in rules if r not in found])
                if broken or there != states or any(check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if found else 'holds'}  {library.name}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)" + (f"  raised: {raised}" if raised else ""))
                for rule, steps in found.items():
                    print(f"       {rule}:")
                    for step in steps:
                        if step[1] and step[1] != ("pause",):
                            print("         " + check_queues.words(step).replace("does the job", "makes the value").replace("worker", "program"))
                sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
