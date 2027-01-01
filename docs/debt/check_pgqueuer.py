"""pgqueuer (job queue on PostgreSQL, from PyPI) under TLC, as check_procrastinate.py has it: two workers take one job by pgqueuer's own queries, each run by a real PostgreSQL server.

  python docs/debt/check_pgqueuer.py FOLDER      needs $TQ_TLA_JAR, PostgreSQL 16, and root, to run it as the user postgres

FOLDER has pgqueuer, unpacked, and what it needs in streaq_needs, rq_needs and procrastinate_needs.  A worker takes a job, does it, and says so, twice.  A healthy worker always gives its sign of life in time."""
import asyncio
import datetime
import os
import sys
import types
import uuid

import check_procrastinate
import check_queues

NOW = datetime.datetime(2020, 1, 1, tzinfo=datetime.timezone.utc)


class Database:
    def __init__(self, asyncpg, port):
        self.loop, self.error = asyncio.new_event_loop(), asyncpg.PostgresError
        self.conn = self.run(asyncpg.connect(host="127.0.0.1", port=port, user="postgres", database="postgres"))
        self.raw = types.SimpleNamespace(flushall=lambda: None)

    def run(self, work):
        return self.loop.run_until_complete(work)

    def content(self):
        rows = self.run(self.conn.fetch("SELECT id, status::text, queue_manager_id, attempts, cancel_requested IS NOT NULL AS cancel, heartbeat < now() - interval '1 hour' AS old FROM pgqueuer ORDER BY id"))
        return tuple(tuple(r.values()) for r in rows)

    def put(self, content, due=False):
        self.run(self.conn.execute("DELETE FROM pgqueuer; DELETE FROM pgqueuer_log"))
        for i, status, owner, attempts, cancel, old in content:
            self.run(self.conn.execute("INSERT INTO pgqueuer (id, priority, entrypoint, status, queue_manager_id, attempts, cancel_requested, heartbeat, execute_after) "
                                       "VALUES ($1, 0, 'job', $2, $3, $4, CASE WHEN $5::boolean THEN now() END, now() - $6 * interval '1 day', now() - interval '9 days')", i, status, owner, attempts, cancel, int(old or due)))

    def do(self, request):
        _, query, values = request
        try:
            return "answer", [{k: NOW if isinstance(v, datetime.datetime) else v for k, v in r.items()} for r in self.run(self.conn.fetch(query, *(list(v) if isinstance(v, tuple) else v for v in values)))]
        except self.error as error:
            return "raised", str(error)


class Pgqueuer:
    name, beats, fails = "pgqueuer, 2 workers", True, (0,)

    def __init__(self):
        from pgqueuer import queries
        from pgqueuer.domain import types as kinds
        self.queries, self.kinds = queries, kinds

    def fill(self, raw):
        self.database.put(((1, "queued", None, 0, False, False),))

    def work(self, worker):
        class Driver:
            async def fetch(self, query, *values):
                kind, answer = worker.ask("sql", query, tuple(tuple(v) if isinstance(v, list) else v for v in values))
                if kind == "raised":
                    raise RuntimeError(answer)
                return answer
            execute = fetch

        async def rounds():
            queries, me = self.queries.Queries(Driver()), uuid.UUID(int=worker.me + 1)
            limits = types.SimpleNamespace(concurrency_limit=0)
            for _ in range(2):
                for job in await queries.dequeue(1, {"job": limits}, me, None, datetime.timedelta(seconds=30)):
                    worker.holding = 1
                    worker.ask("work")
                    await queries.log_jobs([(job, "successful", None)])
                    worker.holding = 0
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(rounds())
        finally:
            loop.close()

    def kept(self, content):
        return any(row[1] in ("queued", "picked") for row in content)


def words(step):
    who, what = step
    if who is not None and not isinstance(what, str) and what[0] == "sql":
        return f"worker {who + 1} " + ("says that the job is done" if "job_status" in what[1] else "asks for a job")
    return check_queues.words(step)


def main():
    for package in ("rq_needs", "procrastinate_needs", "streaq_needs", "pgqueuer"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import asyncpg
    from pgqueuer.db import AsyncpgDriver
    from pgqueuer.queries import Queries
    with check_procrastinate.server() as port:
        database = Database(asyncpg, port)

        async def install():
            await Queries(AsyncpgDriver(database.conn)).install()
        database.run(install())
        library = Pgqueuer()
        library.database = database
        return bool(check_procrastinate.check(library, database, words))


if __name__ == "__main__":
    sys.exit(main())
