"""aioredlock (from PyPI) under TLC: a lock on several Redis servers, for asyncio.

  python docs/debt/check_aioredlock.py FOLDER [--case 0]      needs $TQ_TLA_JAR

FOLDER has aioredlock, and attrs in buildbot_needs, unpacked; neither aioredis nor a server is needed.  Its own Aioredlock and Redis run; what its scripts do on a server is written by hand: a key is
set if it is free or the client's own, and deleted if it is its own.  It asks all servers at once, and the commands may be done in any order.  The rules are those of check_locks.py."""
import argparse
import asyncio
import importlib
import os
import sys
import types
import warnings

import check_locks
from check_pottery import show


class Aioredlock:
    error = check_locks.RedisError
    servers, expire = 3, True

    def __init__(self, folder):
        for package in ("aioredlock", "buildbot_needs"):
            sys.path.insert(0, os.path.join(os.path.abspath(folder), package))
        sys.modules["aioredis"], sys.modules["aioredis.sentinel"] = types.ModuleType("aioredis"), types.ModuleType("aioredis.sentinel")
        sys.modules["aioredis"].__path__, sys.modules["aioredis"].sentinel = [], sys.modules["aioredis.sentinel"]
        sys.modules["aioredis"].__version__ = "1.3.1"
        if "distutils" not in sys.modules:   # it is gone from Python, and only asked for the version of aioredis
            sys.modules["distutils"], sys.modules["distutils.version"] = types.ModuleType("distutils"), types.ModuleType("distutils.version")
            sys.modules["distutils.version"].StrictVersion = str
        warnings.filterwarnings("ignore", "coroutine .* was never awaited")   # of clients that are stopped on the way
        self.errors, self.redis, self.algorithm = (importlib.import_module("aioredlock." + n) for n in ("errors", "redis", "algorithm"))
        self.redis.__tq__ = self.algorithm.__tq__ = "site"

        async def sleep(_):
            pass

        async def gather(*work, return_exceptions=False):
            assert return_exceptions
            client, waits, out = self.client, list(enumerate(work)), [None] * len(work)
            while waits:
                client.later = [f"still to ask {[n for n, _ in waits]}, had {show([type(o).__name__ for o in out])}"]
                at, one = waits.pop(client.call("pick", 0, len(waits)))
                try:
                    out[at] = await one
                except Exception as error:
                    out[at] = error
            client.later = []
            return out
        self.algorithm.asyncio = types.SimpleNamespace(sleep=sleep, ensure_future=lambda work: self.behind.append(work), CancelledError=asyncio.CancelledError, wait=asyncio.wait)
        self.algorithm.random = types.SimpleNamespace(uniform=lambda least, most: least)
        self.redis.asyncio = types.SimpleNamespace(gather=gather, Lock=lambda: None)

    def seen(self, names):
        return repr(sorted((k, show(v - self.client.now / 1000) if k == "start_time" else show(v)) for k, v in names.items() if k not in ("self", "i", "exc")))

    def use(self, client):
        errors, library, behind = self.errors, self, []
        self.client, self.behind = client, behind
        self.redis.time = types.SimpleNamespace(monotonic=client.time)

        class Instance:
            def __init__(self, number):
                self.number = number

            async def set_lock(self, resource, identifier, seconds):
                if not client.call("take", self.number):
                    raise errors.LockAcquiringError("taken")

            async def unset_lock(self, resource, identifier):
                if not client.call("drop", self.number):
                    raise errors.LockRuntimeError("not its own")
        library.redis.Instance = Instance

        async def work():
            manager = self.algorithm.Aioredlock([1, 2, 3], retry_count=2)
            try:
                lock = await manager.lock("x", lock_timeout=10, lock_identifier=f"c{client.me}")
            except errors.LockError:
                return False
            finally:
                for task in behind:   # the cleaning up that it leaves behind
                    await task
            client.call("work")
            try:
                await manager.unlock(lock)
            except errors.LockError:   # its time was over
                pass
            return True
        job = work()
        try:
            job.send(None)
        except StopIteration as done:
            return done.value
        raise AssertionError("it waits for something")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--clients", type=int, default=2)
    parser.add_argument("--case", type=int, help="only this one")
    args = parser.parse_args()
    cases = [(), ("Slow",), ("Down",), ("Restart",)]
    return check_locks.check(args, [("aioredlock, 3 servers", Aioredlock(args.folder), cases if args.case is None else cases[args.case:args.case + 1])])


if __name__ == "__main__":
    sys.exit(main())
