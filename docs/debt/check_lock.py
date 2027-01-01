"""Distributed locks (python-redis-lock and sherlock, from PyPI), on a real Redis server, under TLC: do two ever hold one lock, and can the wrong one unlock it?

  python docs/debt/check_lock.py FOLDER      needs $TQ_TLA_JAR and redis-server

FOLDER has python-redis-lock and sherlock (in lk2/), and redis, unpacked.  Two workers take one lock and let it go, by the library's own code; a third had it and its lock ran out (so the key is gone) before the two begin.  Every command, script too, is run by a real Redis server, once for every content that comes up.
A third worker is not used here; the two simply contend.  Steps, table and search are those of check_queues.py.  The rule:
  Alone  never do two hold the lock at the same time
release_rule.py, which Rattle proves, is about the other half: a release only deletes the key if it is still this worker's."""
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import uuid

import check_queues

ME = threading.local()
SCRIPTS = check_queues.SCRIPTS


class Library:
    alone = True
    workers = 2

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker
        lock = self.make(worker.me)
        if lock.acquire(blocking=False):
            worker.holding = 1
            worker.ask("work")
            try:
                lock.release()   # both libraries refuse to release a lock they no longer own, which is right
            except self.not_owned:
                pass
            worker.holding = 0

    def kept(self, content):
        return True


class RedisLock(Library):
    name = "python-redis-lock, 2 workers"

    def __init__(self, redis):
        import redis_lock
        self.module, self.client = redis_lock, check_queues.clients(redis)
        self.not_owned = (redis_lock.NotAcquired,)

    def scripts(self, raw):
        for name, text in (("'release'", self.module.UNLOCK_SCRIPT), ("'reset'", self.module.RESET_SCRIPT), ("'reset_all'", self.module.RESET_ALL_SCRIPT)):
            SCRIPTS[raw.script_load(text)] = name
        return ()

    def make(self, me):
        client = self.client()
        client.worker = ME.worker
        return self.module.Lock(client, "res", expire=None, id=f"id{me}")


class Sherlock(Library):
    name = "sherlock, RedisLock, 2 workers"

    def __init__(self, redis):
        import sherlock
        self.sherlock, self.client = sherlock, check_queues.clients(redis)
        self.not_owned = (sherlock.LockException,)

    def scripts(self, raw):
        lock = self.sherlock.RedisLock("x", client=self.raw_for_scripts)
        for name, func in (("'release'", lock._release_func), ("'acquire'", lock._acquire_func), ("'renew'", lock._renew_func)):
            if func is not None:
                SCRIPTS[raw.script_load(func.script)] = name
        return ()

    def make(self, me):
        client = self.client()
        client.worker = ME.worker
        lock = self.sherlock.RedisLock("res", client=client, expire=None, retry_interval=0, timeout=0)
        lock._owner = f"id{me}"
        return lock


def main():
    folder = os.path.abspath(sys.argv[1])
    for package in ("redis", "lk2/python-redis-lock", "lk2/sherlock"):
        sys.path.insert(0, os.path.join(folder, package))
    import redis
    wrong = 0
    with tempfile.TemporaryDirectory() as where:
        socket = os.path.join(where, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", where], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = check_queues.Redis(redis, socket)
            raw = server.raw
            for library in (RedisLock(redis), Sherlock(redis)):
                library.raw_for_scripts = raw
                SCRIPTS.clear()
                library.scripts(raw)
                table = check_queues.Table(library, server, library.workers)
                states, found = check_queues.search(table, ())
                found = {r: s for r, s in found.items() if r == "Alone"}
                kinds = {p[2][0] for p in table.places[1:]}
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert not raised and {"work", "end"} <= kinds, raised
                rules = ("Alone",)
                text, jar = check_queues.module(table), os.environ["TQ_TLA_JAR"]
                there, broken = check_queues.tlc(jar, text, (), [r for r in rules if r not in found])
                if broken or there != states or any(check_queues.tlc(jar, text, (), [r])[1] != r for r in found):
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if found else 'holds'}  {library.name}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
                for rule, steps in found.items():
                    print(f"       {rule}:")
                    for step in steps:
                        if step[1]:
                            print(f"         {check_queues.words(step)[:150]}")
                sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
