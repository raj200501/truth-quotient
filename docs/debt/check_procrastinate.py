"""procrastinate (job queue on PostgreSQL, from PyPI) under TLC: is a job lost, or done twice, if a worker crashes or stalls?

  python docs/debt/check_procrastinate.py FOLDER      needs $TQ_TLA_JAR, PostgreSQL 16, and root, to run it as the user postgres

FOLDER has procrastinate, unpacked, and what it needs in procrastinate_needs, rq_needs and buildbot_needs.  Two workers take one job by procrastinate's own job manager, and every query is run by a real PostgreSQL server,
once for every content that comes up.  Both workers are registered.  In each round a worker gives a sign of life, removes the workers that gave none for 30 seconds, as every worker does when it starts, puts the jobs of workers that gave none for 30 seconds back, as procrastinate's documentation
has it in a task of one's own, takes a job, does it, and says so.  The rules are those of check_queues.py."""
import asyncio
import contextlib
import os
import shutil
import subprocess
import sys
import tempfile
import types

import check_queues

CASES = [("nothing fails", ()), ("a worker may crash", ("Crash",)), ("a worker may stall, and go on", ("Stall",))]
RULES = ("Kept", "Once")
BIN = "/usr/lib/postgresql/16/bin/"


class Database:
    def __init__(self, psycopg, port):
        self.psycopg = psycopg
        self.conn = psycopg.connect(host="127.0.0.1", port=port, user="postgres", dbname="postgres", autocommit=True, row_factory=psycopg.rows.dict_row)
        self.raw = types.SimpleNamespace(flushall=lambda: None)

    def rows(self, query, **values):
        cursor = self.conn.execute(query, values)
        return cursor.fetchall() if cursor.description else []

    def content(self):
        jobs = self.rows("SELECT id, status::text, attempts, abort_requested, worker_id FROM procrastinate_jobs ORDER BY id")
        workers = self.rows("SELECT id, last_heartbeat < now() - interval '1 hour' AS old FROM procrastinate_workers ORDER BY id")
        return tuple(tuple(j.values()) for j in jobs), tuple(tuple(w.values()) for w in workers), self.rows("SELECT last_value, is_called FROM procrastinate_workers_id_seq")[0]["last_value"]

    def put(self, content, due=False):
        jobs, workers, last = content
        with self.conn.transaction():
            self.conn.execute("SET LOCAL session_replication_role = replica")   # no triggers: this is not something that happens to the jobs
            self.conn.execute("DELETE FROM procrastinate_events; DELETE FROM procrastinate_jobs; DELETE FROM procrastinate_workers")
            for i, old in workers:
                self.conn.execute("INSERT INTO procrastinate_workers (id, last_heartbeat) OVERRIDING SYSTEM VALUE VALUES (%s, now() - %s * interval '1 day')", (i, int(old or due and i == 1)))
            for i, status, attempts, abort, worker in jobs:
                self.conn.execute("INSERT INTO procrastinate_jobs (id, queue_name, task_name, status, attempts, abort_requested, worker_id) VALUES (%s, 'q', 'job', %s, %s, %s, %s)", (i, status, attempts, abort, worker))
        self.conn.execute("SELECT setval('procrastinate_workers_id_seq', %s)", (last,))

    def do(self, request):
        _, query, values = request
        try:
            return "answer", self.rows(query, **dict(values))
        except self.psycopg.Error as error:
            return "raised", str(error).split("\n")[0]


class Procrastinate:
    name, beats, fails = "procrastinate, 2 workers", True, (0,)   # both do the same, so it is enough if the first one fails; a healthy one always gives its sign of life in time

    def __init__(self, psycopg):
        from procrastinate import connector, exceptions, jobs, manager, utils
        utils.utcnow = lambda: __import__("datetime").datetime(2020, 1, 1, tzinfo=__import__("datetime").timezone.utc)
        self.connector, self.exceptions, self.jobs, self.manager = connector, exceptions, jobs, manager

    def fill(self, raw):
        self.database.put((((1, "todo", 0, False, None),), ((1, False), (2, False)), 2))

    def work(self, worker):
        library = self

        class Connector(self.connector.BaseAsyncConnector):
            async def execute_query_all_async(self, query, **values):
                kind, answer = worker.ask("sql", query, tuple(sorted((k, tuple(v) if isinstance(v, list) else v) for k, v in values.items())))
                if kind == "raised":
                    raise library.exceptions.ConnectorException(answer)
                return answer

            async def execute_query_one_async(self, query, **values):
                return (await self.execute_query_all_async(query, **values))[0]

            async def execute_query_async(self, query, **values):
                await self.execute_query_all_async(query, **values)

        async def rounds():
            jobs = self.manager.JobManager(Connector())
            me = worker.me + 1   # both are registered from the start
            for _ in range(2):
                await jobs.update_heartbeat(me)
                await jobs.prune_stalled_workers(30)
                for job in await jobs.get_stalled_jobs(seconds_since_heartbeat=30):
                    try:
                        await jobs.retry_job(job)
                    except self.exceptions.ConnectorException:   # another one was faster
                        pass
                job = await jobs.fetch_job(queues=None, worker_id=me)
                if job:
                    worker.holding = 1
                    worker.ask("work")
                    try:
                        await jobs.finish_job(job, status=self.jobs.Status.SUCCEEDED, delete_job=False)
                    except self.exceptions.ConnectorException:   # it was given to another one, and that one has ended it
                        pass
                    worker.holding = 0
        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(rounds())
        finally:
            loop.close()

    def kept(self, content):
        return content[0][0][1] in ("todo", "doing")


def words(step):
    who, what = step
    if who is not None and not isinstance(what, str) and what[0] == "sql":
        text = " ".join(what[1].split())
        name = next((n for n in ("update_heartbeat", "prune_stalled_workers", "fetch_job", "finish_job", "retry_job") if "procrastinate_" + n in text), "looks for jobs of workers that are gone")
        return f"worker {who + 1}: {name}"
    return check_queues.words(step)


@contextlib.contextmanager
def server(port=17041):
    folder = tempfile.mkdtemp(prefix="postgres")
    shutil.chown(folder, "postgres")
    run = lambda *command: subprocess.run(["runuser", "-u", "postgres", "--", *command], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd="/")   # noqa: E731
    try:
        run(BIN + "initdb", "-D", folder + "/db", "-A", "trust", "-E", "UTF8", "--locale=C")
        run(BIN + "pg_ctl", "-D", folder + "/db", "-w", "-l", folder + "/log", "-o", f"-p {port} -k {folder} -c fsync=off -c listen_addresses=127.0.0.1", "start")
        yield port
    finally:
        subprocess.run(["runuser", "-u", "postgres", "--", BIN + "pg_ctl", "-D", folder + "/db", "-m", "immediate", "stop"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd="/")
        shutil.rmtree(folder, ignore_errors=True)


def check(library, database, words):
    """How many cases are wrong, as TLC and the search in Python disagree"""
    wrong = 0
    for when, can in CASES:
        table = check_queues.Table(library, database)
        states, found = check_queues.search(table, can)
        raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
        assert {"work", "end"} <= {p[2][0] for p in table.places[1:]}, f"nothing was ever done, but {raised}"
        text = check_queues.module(table)
        there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in RULES if r not in found])
        if broken or there != states or any(check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        print(f"{'FAILS' if found else 'holds'}  {library.name}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in RULES) + f" ({states:,} states)" + (f"  raised: {raised}" if raised else ""))
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in steps:
                if step[1]:
                    print(f"         {words(step)}")
        sys.stdout.flush()
    return wrong


def main():
    for package in ("rq_needs", "buildbot_needs", "procrastinate_needs", "procrastinate"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import psycopg
    import psycopg.rows
    from procrastinate import schema
    with server() as port:
        database = Database(psycopg, port)
        database.conn.execute(schema.SchemaManager.get_schema().replace("%%", "%").encode())
        library = Procrastinate(psycopg)
        library.database = database
        return bool(check(library, database, words))


if __name__ == "__main__":
    sys.exit(main())
