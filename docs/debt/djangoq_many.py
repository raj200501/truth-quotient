"""django-q2 for real on a PostgreSQL server: four clusters at once run the scheduler for 300 schedules that are due, and take the tasks.  Each has to be there, and be taken, once.

  python docs/debt/djangoq_many.py HOST PORT USER DBNAME      needs django, django-q2, django-picklefield and psycopg"""
import collections
import logging
import multiprocessing
import sys
import time
from datetime import timedelta

from django.conf import settings

host, port, user, name = sys.argv[1:5]
settings.configure(USE_TZ=True, SECRET_KEY="x", INSTALLED_APPS=["django_q"], DEFAULT_AUTO_FIELD="django.db.models.AutoField", Q_CLUSTER={"name": "q", "retry": 90, "timeout": 60, "orm": "default", "poll": 0, "bulk": 5},
                   DATABASES={"default": {"ENGINE": "django.db.backends.postgresql", "HOST": host, "PORT": port, "USER": user, "NAME": name}})


def cluster(begin, out):
    import django
    django.setup()
    logging.disable(logging.CRITICAL)
    from django_q.brokers import get_broker
    from django_q.scheduler import scheduler
    broker, got, empty = get_broker(), [], 0
    time.sleep(max(0, begin - time.time()))
    scheduler(broker)
    while empty < 20:
        tasks = broker.dequeue() or ()
        empty = 0 if tasks else empty + 1
        got += [pk for pk, _ in tasks]
    out.put(got)


def main():
    import django
    django.setup()
    from django.core.management import call_command
    from django.db import connections
    from django.utils import timezone
    from django_q.models import OrmQ, Schedule
    call_command("migrate", verbosity=0)
    for n in range(300):
        Schedule.objects.create(func="math.sqrt", args=str(n), schedule_type=Schedule.DAILY, next_run=timezone.now() - timedelta(minutes=1))
    connections.close_all()
    out, begin = multiprocessing.Queue(), time.time() + 3
    clusters = [multiprocessing.Process(target=cluster, args=(begin, out)) for _ in range(4)]
    for p in clusters:
        p.start()
    took = [out.get() for _ in clusters]
    for p in clusters:
        p.join()
    times = collections.Counter(pk for got in took for pk in got)
    print(f"300 schedules were due; {OrmQ.objects.count()} tasks were sent; {len(times)} were taken, {sum(t > 1 for t in times.values())} of them more than once; each cluster took {sorted(map(len, took))}")


if __name__ == "__main__":
    main()
