"""Job queues in a file of SQLite (persist-queue and liteq, from PyPI), shared by two programs, under TLC: is a job lost, or done twice?

  python docs/debt/check_sqlite_queues.py FOLDER      needs $TQ_TLA_JAR

FOLDER has both, unpacked (in lq/).  Two programs take one job by the library's own code, and each statement of SQL is run by SQLite, in a real file, once for every content that comes up.  Steps, table, search and the rules are those of check_queues.py.
persist-queue promises to be safe for threads, and not for programs; this shows what happens if it is used so.  Time stands still, as liteq has no time after which a job of a worker that is gone is taken over."""
import os
import sqlite3
import sys
import tempfile
import threading
import types

import check_queues

ME = threading.local()
REAL, NOW = sqlite3.connect, "2020-01-01 00:00:00"


class Row(tuple):
    """A row that is also asked by name, and can be sent"""
    def __new__(cls, names, values):
        row = tuple.__new__(cls, values)
        row.names = list(names)
        return row

    def __getnewargs__(self):
        return self.names, tuple(self)

    def __getitem__(self, key):
        return tuple.__getitem__(self, self.names.index(key) if isinstance(key, str) else key)


class Connection:
    """What a library connects to: each statement goes through the worker.  BEGIN, commit and PRAGMA do nothing, as here no transaction has more than one statement that changes anything"""
    row_factory = None

    def execute(self, query, values=()):
        query = " ".join(query.split()).replace("CURRENT_TIMESTAMP", f"'{NOW}'")
        self.rows, self.lastrowid = [], None
        if query.split()[0].upper() not in ("BEGIN", "PRAGMA", "CREATE", "ALTER"):
            kind, self.rows, self.lastrowid = ME.worker.ask("sql", query, tuple(values))
            if kind == "raised":
                raise sqlite3.OperationalError(self.rows)
        return self

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def fetchall(self):
        return list(self.rows)

    def cursor(self):
        return self

    def commit(self):
        pass
    rollback = close = commit

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class File:
    def __init__(self, path):
        self.conn = REAL(path, isolation_level=None, check_same_thread=False)
        self.raw = types.SimpleNamespace(flushall=lambda: None)

    def tables(self):
        return [t for t, in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]

    def content(self):
        return tuple((t, tuple(self.conn.execute(f'SELECT * FROM "{t}"'))) for t in self.tables())

    def put(self, content, due=False):
        self.conn.execute("BEGIN")
        for table, rows in content:
            self.conn.execute(f'DELETE FROM "{table}"')
            for row in rows:
                self.conn.execute(f'INSERT INTO "{table}" VALUES ({", ".join("?" * len(row))})', row)
        self.conn.execute("COMMIT")

    def do(self, request):
        _, query, values = request
        try:
            cursor = self.conn.execute(query, values)
            names = [d[0] for d in cursor.description or ()]
            return "answer", [Row(names, r) for r in cursor.fetchall()], cursor.lastrowid
        except sqlite3.Error as error:
            return "raised", str(error), None


class Persist:
    beats, fails = True, (0,)

    def __init__(self, folder, resume):
        import persistqueue.sqlackqueue as module
        self.queue, self.folder, self.resume = module.SQLiteAckQueue, folder, resume
        self.name = f"persist-queue, SQLiteAckQueue, auto_resume={resume}"
        module._time = types.SimpleNamespace(time=lambda: 1.0)
        queue = self.queue(folder)
        queue.put("job")
        queue.close()
        self.file = File(os.path.join(folder, "data.db"))
        self.begin = self.file.content()

    def fill(self, raw):
        self.file.put(self.begin)

    def work(self, worker):
        from persistqueue.exceptions import Empty
        ME.worker = worker
        queue = self.queue(self.folder, auto_resume=self.resume)
        try:
            job = queue.get(block=False, raw=True)
        except Empty:
            return
        worker.holding = 1
        worker.ask("work")
        queue.ack(id=job["pqid"])
        worker.holding = 0

    def kept(self, content):   # with auto_resume, one that was taken and not done is back once the queue is opened anew
        return any(row[3] in ((0, 1, 2) if self.resume else (0, 1)) for table, rows in content if "ack" in table for row in rows)


class Liteq:
    name, beats, fails = "liteq, 2 workers", True, (0,)

    def __init__(self, folder):
        import liteq.db
        import liteq.worker
        from liteq import task
        self.module, self.path = liteq.worker, os.path.join(folder, "q.db")
        liteq.db.DB_PATH = self.path
        liteq.db.init_db()

        @task()
        def job():
            ME.worker.ask("work")
        job.delay()
        self.file = File(self.path)
        self.file.conn.execute("UPDATE tasks SET run_at = ?, created_at = ?", (NOW, NOW))
        self.begin = self.file.content()

    def fill(self, raw):
        self.file.put(self.begin)

    def work(self, worker):
        ME.worker = worker
        found = self.module.Worker(queues=["default"], concurrency=1)

        def submit(function, *args):
            worker.holding = 1
            function(*args)
            worker.holding = 0
            return types.SimpleNamespace(done=lambda: True)
        found.pool, found.worker_id = types.SimpleNamespace(submit=submit), f"worker{worker.me}"
        for _ in range(2):
            found._fetch_and_run()

    def kept(self, content):
        return any(row[4] in ("pending", "done") for table, rows in content if table == "tasks" for row in rows)


def words(step):
    who, what = step
    if who is not None and not isinstance(what, str) and what[0] == "sql":
        return f"worker {who + 1} sends {what[1][:110]}{'..' if len(what[1]) > 110 else ''}"
    return check_queues.words(step)


def main():
    for package in ("persist-queue", "liteq"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), "lq", package))
    import logging
    logging.disable(logging.CRITICAL)
    wrong = 0
    connect = lambda *args, **kwargs: Connection() if getattr(ME, "worker", None) else REAL(*args, **kwargs)   # noqa: E731
    sqlite3.connect = connect
    with tempfile.TemporaryDirectory() as folder:
        for library in (Persist(os.path.join(folder, "a"), False), Persist(os.path.join(folder, "b"), True), Liteq(folder)):
            for when, can in (("nothing fails", ()), ("a worker may crash", ("Crash",))):
                table = check_queues.Table(library, library.file)
                states, found = check_queues.search(table, can)
                raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
                assert not raised and {"work", "end"} <= {p[2][0] for p in table.places[1:]}, f"{library.name}: {raised}"
                text, rules = check_queues.module(table), ("Kept", "Once")
                there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in rules if r not in found])
                if broken or there != states or any(check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
                print(f"{'FAILS' if found else 'holds'}  {library.name}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
                for rule, steps in found.items():
                    print(f"       {rule}:")
                    for step in steps:
                        if step[1]:
                            print(f"         {words(step)}")
                sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
