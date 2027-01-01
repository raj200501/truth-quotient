"""Locks of schedulers (django-cron and rq-scheduler, from PyPI) under TLC: do two servers run one job at the same time, or send it twice?

  python docs/debt/check_cron.py FOLDER [--fixed]      needs $TQ_TLA_JAR and redis-server

FOLDER has both, unpacked (in sc/), and django below 5.1 (in django42), asgiref, redis, rq and croniter.  Two servers begin at the same time, by the library's own code.  Every command is run by a real Redis server, once for every content that comes up.
For django-cron's DatabaseLock, get_or_create is one read and save is one write, as the two transactions have it that overlap in PostgreSQL; the cache of its CacheLock is one in Redis.  Steps, table and search are those of check_queues.py.  The rules:
  Alone  never do two have the lock for one job
  Once   a job isn't sent twice
With --fixed, CacheLock takes the lock by cache.add(), DatabaseLock reads with select_for_update, and rq-scheduler takes the job out first, and sends it only if it was there."""
import datetime
import os
import subprocess
import sys
import tempfile
import time
import types

import check_queues


class Cron:
    alone = True

    def __init__(self, redis, kind, fixed):
        from django_cron.backends.lock.cache import CacheLock
        from django_cron.backends.lock.database import DatabaseLock
        self.kind, self.fixed, self.name = {"CacheLock": CacheLock, "DatabaseLock": DatabaseLock}[kind], fixed, f"django-cron, {kind}"

    def fill(self, raw):
        pass

    def work(self, worker):
        ask = lambda *args: worker.ask("one", (args, ()))   # noqa: E731
        lock = self.kind.__new__(self.kind)
        lock.job_name, lock.parallel = "job", False
        if self.kind.__name__ == "CacheLock":
            lock.lock_name, lock.timeout = "job", 86400
            lock.cache = types.SimpleNamespace(get=lambda key: ask("GET", key) and datetime.datetime.now(datetime.timezone.utc), set=lambda key, value, seconds: ask("SET", key, "taken", "EX", seconds), delete=lambda key: ask("DEL", key))
            if self.fixed:
                lock.lock = lambda: bool(ask("SET", "job", "taken", "EX", 86400, "NX"))
        else:
            class Row:
                def __init__(self, locked):
                    self.locked = locked

                def save(self):
                    ask("SET", "locked", int(self.locked))
            rows = types.SimpleNamespace(get_or_create=lambda job_name: (Row(ask("GET", "locked") == b"1"), False), filter=lambda **_: types.SimpleNamespace(first=lambda: Row(True) if ask("GET", "locked") == b"1" else None))
            self.kind.lock.__wrapped__.__globals__["CronJobLock"] = types.SimpleNamespace(objects=rows)
            lock.lock, lock.release = (lambda: self.kind.lock.__wrapped__(lock)), (lambda: self.kind.release.__wrapped__(lock))
            if self.fixed:   # the row is locked from the read to the COMMIT, so the two are one step
                lock.lock = lambda: ask("GETSET", "locked", 1) != b"1"
        try:
            with lock:
                worker.holding = 1
                worker.ask("pause")
                worker.ask("work")
                worker.holding = 0
        except self.kind.LockFailedException:
            pass
        except AttributeError as error:   # DatabaseLock.release(), if the other one has released it already
            if "'NoneType'" not in str(error):
                raise
            worker.holding = 0

    def kept(self, content):
        return True


class Scheduler:
    name, alone = "rq-scheduler", True

    def __init__(self, redis, fixed):
        import rq_scheduler.scheduler as module
        self.module, self.client, self.fixed = module, check_queues.clients(redis), fixed
        module.time = types.SimpleNamespace(time=lambda: 1000.0)

    def fill(self, raw):
        raw.zadd("rq:scheduler:scheduled_jobs", {"job": 1})

    def work(self, worker):
        client = self.client()
        client.worker = worker
        one = self.module.Scheduler.__new__(self.module.Scheduler)
        job = types.SimpleNamespace(id="job", meta={}, origin="default", func_name="f", enqueue_at_front=False)
        queue = types.SimpleNamespace(enqueue_job=lambda job, at_front: worker.ask("work"))
        one.connection, one._interval, one._lock_acquired, one.name, one.log = client, 60, False, str(worker.me), types.SimpleNamespace(debug=lambda *a: None, info=lambda *a: None)
        one.job_class = types.SimpleNamespace(fetch=lambda i, connection=None: job)
        one.get_queue_for_job = lambda job: queue
        one.get_jobs_to_queue = lambda: one.get_jobs(1000)   # until now
        if self.fixed:
            send = one.enqueue_job
            one.enqueue_job = lambda job: client.zrem(one.scheduled_jobs_key, job.id) and send(job)
        if one.acquire_lock():
            worker.holding = 1
            one.enqueue_jobs()
            one.remove_lock()
            worker.holding = 0

    def kept(self, content):
        return True


def main():
    for package in ("django42", "asgiref", "redis", "rq_needs", "rq", "wf/needs", "ob/needs2", "sc/django-cron", "sc/rq-scheduler"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    from django.conf import settings
    settings.configure(USE_TZ=True, INSTALLED_APPS=["django_cron"])
    import django
    django.setup()
    import redis
    wrong, fixed = 0, "--fixed" in sys.argv
    with tempfile.TemporaryDirectory() as folder:
        socket = os.path.join(folder, "redis.sock")
        process = subprocess.Popen(["redis-server", "--port", "0", "--unixsocket", socket, "--save", "", "--dir", folder], stdout=subprocess.DEVNULL)
        try:
            while not os.path.exists(socket):
                time.sleep(.05)
            server = check_queues.Redis(redis, socket)
            for library, rules, cases in ((Cron(redis, "CacheLock", fixed), ("Alone",), 1), (Cron(redis, "DatabaseLock", fixed), ("Alone",), 1), (Scheduler(redis, fixed), ("Alone", "Once"), 3)):
                for when, can in check_queues.CASES[:cases]:
                    table = check_queues.Table(library, server)
                    states, found = check_queues.search(table, can)
                    found = {r: s for r, s in found.items() if r in rules}
                    raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                    assert not raised and {"work", "end"} <= {p[2][0] for p in table.places[1:]}, raised
                    text, jar = check_queues.module(table), os.environ["TQ_TLA_JAR"]
                    there, broken = check_queues.tlc(jar, text, can, [r for r in rules if r not in found])
                    if broken or there != states or any(check_queues.tlc(jar, text, can, [r])[1] != r for r in found):
                        wrong += 1
                        print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                    print(f"{'FAILS' if found else 'holds'}  {library.name}{', fixed' if fixed else ''}, {when.replace('worker', 'server')}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
                    for rule, steps in found.items():
                        print(f"       {rule}:")
                        for step in steps:
                            if step[1]:
                                print(f"         {check_queues.words(step).replace('worker', 'server')}")
                    sys.stdout.flush()
        finally:
            process.terminate()
            process.wait()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
