"""django-q2 (from PyPI) with its database as the broker, on a real PostgreSQL server, under TLC: do two clusters lose a scheduled task, or do it twice?

  python docs/debt/check_djangoq.py FOLDER HOST PORT USER DBNAME [--plant]      needs $TQ_TLA_JAR

FOLDER has django-q2 (in sc/), django, asgiref, and what they need (ob/needs, ob/needs2, wf/needs), unpacked.  Two clusters look at one schedule that is due once, by the library's scheduler(), then take the task from the queue by its dequeue(), do it, and acknowledge it.
scheduler() is one transaction, and one step here; dequeue() is a SELECT and an UPDATE, and so two.  Each is run by the server, once for every content that comes up.  Steps, table, search and the rules are those of check_queues.py, and:
  Alone  never do two have the task
Time goes on once, by more than the `retry` after which a task is given out again.  With --plant, the UPDATE doesn't look at the lock."""
import datetime
import os
import sys
import threading
import types

import check_queues

ME = threading.local()
BEGIN = datetime.datetime(2030, 1, 1, tzinfo=datetime.timezone.utc)
RETRY = 90


class Server:
    """The two tables, as (when the schedule is due, or None, [(lock of each task)], has time gone on)"""
    raw = types.SimpleNamespace(flushall=lambda: None)

    def __init__(self, models, scheduler, broker, plant):
        self.Schedule, self.OrmQ, self.run, self.broker, self.plant, self.now = models.Schedule, models.OrmQ, scheduler, broker, plant, (1, (), False)

    def content(self):
        return self.now

    def put(self, content, due=False):
        self.now = (*content[:2], True) if due else content

    def clock(self):
        return BEGIN + datetime.timedelta(seconds=1000 if self.now[2] else 10)

    def do(self, request):
        what, *more = request
        schedule, tasks, late = self.now
        self.Schedule.objects.all().delete()
        self.OrmQ.objects.all().delete()
        if schedule:
            self.Schedule.objects.create(id=1, func="math.sqrt", args="4", schedule_type="O", next_run=BEGIN)
        for n, lock in enumerate(tasks):
            self.OrmQ.objects.create(id=n + 1, key="q", payload="x", lock=BEGIN + datetime.timedelta(seconds=lock))
        out = None
        if what == "schedules":
            self.run(self.broker)
        elif what == "asks":
            out = tuple((t.pk, (t.lock - BEGIN).total_seconds()) for t in self.OrmQ.objects.filter(key="q", lock__lt=self.clock() + datetime.timedelta(seconds=1)))   # a moment after it was sent
        elif what == "claims":
            pk, seen, me = more
            rows = self.OrmQ.objects.filter(id=pk) if self.plant else self.OrmQ.objects.filter(id=pk, lock=BEGIN + datetime.timedelta(seconds=seen))
            out = rows.update(lock=self.clock() + datetime.timedelta(seconds=RETRY + me / 10))
        elif what == "acknowledges":
            self.OrmQ.objects.filter(pk=more[0]).delete()
        left = tuple((t.lock - BEGIN).total_seconds() for t in self.OrmQ.objects.order_by("pk"))
        self.now = int(self.Schedule.objects.exists()), left, late
        return out


class Cluster:
    name, beats, alone = "django-q2, database as the broker", True, True

    def __init__(self, orm):
        self.kind = orm.ORM

    def fill(self, raw):
        self.server.now = (1, (), False)

    def work(self, worker):
        broker = self.kind.__new__(self.kind)
        broker.list_key = "q"
        rows = [()]

        def select(key=None, lock__lt=None, id=None, lock=None, pk=None):
            if pk is not None:
                return types.SimpleNamespace(delete=lambda: worker.ask("acknowledges", pk))
            if id is not None:
                return types.SimpleNamespace(update=lambda lock: worker.ask("claims", id, rows[0][id], worker.me))
            found = worker.ask("asks")
            rows[0] = dict(found)
            return [types.SimpleNamespace(pk=i, id=i, lock=seen, payload="x") for i, seen in found]
        broker.get_connection = lambda: types.SimpleNamespace(filter=select)
        worker.ask("schedules")
        for _ in range(2):
            for task, _payload in broker.dequeue() or ():
                worker.holding = 1
                worker.ask("work")
                broker.acknowledge(task)
                worker.holding = 0

    def kept(self, content):
        return bool(content[0] or content[1])


def words(step):
    who, what = step
    if who is None or isinstance(what, str) or what[0] not in ("schedules", "asks", "claims", "acknowledges"):
        return check_queues.words(step).replace("worker", "cluster")
    return f"cluster {who + 1} " + {"schedules": "runs the scheduler", "asks": "asks for tasks that are free", "claims": "claims the one that it has seen", "acknowledges": "acknowledges the task"}[what[0]]


def main():
    folder, host, port, user, name = sys.argv[1:6]
    for package in ("django", "asgiref", "ob/needs", "ob/needs2", "wf/needs", "sc/django-q2"):
        sys.path.insert(0, os.path.join(os.path.abspath(folder), package))
    from django.conf import settings
    settings.configure(USE_TZ=True, SECRET_KEY="x", INSTALLED_APPS=["django_q"], DEFAULT_AUTO_FIELD="django.db.models.AutoField", Q_CLUSTER={"name": "q", "retry": RETRY, "timeout": 60, "orm": "default", "poll": 0},
                       DATABASES={"default": {"ENGINE": "django.db.backends.postgresql", "HOST": host, "PORT": port, "USER": user, "NAME": name}})
    import logging
    import django
    django.setup()
    logging.disable(logging.CRITICAL)
    from django.core.management import call_command
    from django_q import models, scheduler
    from django_q.brokers import orm
    call_command("migrate", verbosity=0)
    plant, wrong = "--plant" in sys.argv, 0
    library = Cluster(orm)
    server = library.server = Server(models, scheduler.scheduler, orm.ORM("q"), plant)
    clock = types.SimpleNamespace(now=server.clock)
    scheduler.timezone = orm.timezone = clock
    scheduler.close_old_django_connections, orm.db.close_old_connections, orm.sleep = lambda: None, lambda: None, lambda _: None
    for when, can in check_queues.CASES:
        table = check_queues.Table(library, server)
        states, found = check_queues.search(table, can)
        raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
        assert not raised and {"work", "end"} <= {p[2][0] for p in table.places[1:]}, raised
        text, rules, jar = check_queues.module(table), ("Kept", "Once", "Alone"), os.environ["TQ_TLA_JAR"]
        there, broken = check_queues.tlc(jar, text, can, [r for r in rules if r not in found])
        if broken or there != states or any(check_queues.tlc(jar, text, can, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        print(f"{'FAILS' if found else 'holds'}  {library.name}{', without the WHERE' if plant else ''}, {when.replace('worker', 'cluster')}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in steps:
                if step[1]:
                    print(f"         {words(step)}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
