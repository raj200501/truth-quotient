"""The two findings of check_locks.py once more, with real Redis servers and the real client.

  python docs/debt/check_locks_server.py FOLDER      FOLDER also has redis, unpacked; starts redis-server on ports 17001 to 17003"""
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time


def main():
    for package in ("redis", "python-redis-lock", "redlock-py/redlock-py-1.0.8"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import redis
    import redis_lock
    import redlock
    logging.disable(logging.CRITICAL)
    ports = (17001, 17002, 17003)
    with tempfile.TemporaryDirectory() as folder:
        servers = [subprocess.Popen(["redis-server", "--port", str(p), "--save", "", "--dir", folder], stdout=subprocess.DEVNULL) for p in ports]
        try:
            time.sleep(1)
            clients = [redis.StrictRedis(port=p) for p in ports]
            first = redis_lock.Lock(clients[0], "x")
            first.acquire()
            slow = redis.StrictRedis(port=ports[0])
            wait = slow.blpop
            slow.blpop = lambda *a: (time.sleep(1.5), wait(*a))[1]   # the word that the lock is free lasts a second
            second, got = redis_lock.Lock(slow, "x"), []
            waiter = threading.Thread(target=lambda: got.append(second.acquire()), daemon=True)
            waiter.start()
            time.sleep(.3)
            first.release()
            waiter.join(8)
            print(f"python-redis-lock: the lock is {'taken' if first.locked() else 'free'}, and the one who waits {'got it' if got else 'still waits, 8 seconds later'}")
            lock = redlock.Redlock([{"port": p} for p in ports])
            print(f"redlock-py, 3 of 3 servers up: {'locked' if lock.lock('y', 600000) else 'not locked'}")
            servers[2].terminate()
            servers[2].wait()
            try:
                print(f"redlock-py, 2 of 3 servers up: {'locked' if lock.lock('z', 600000) else 'not locked'}")
            except redlock.MultipleRedlockException:
                print(f"redlock-py, 2 of 3 servers up: MultipleRedlockException, and its key is still on {sum(c.get('z') is not None for c in clients[:2])} servers")
        finally:
            for server in servers:
                server.terminate()
                server.wait()


if __name__ == "__main__":
    main()
