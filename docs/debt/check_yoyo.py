"""yoyo-migrations (from PyPI) on PostgreSQL, under TLC: do two programs ever apply the same migration?

  python docs/debt/check_yoyo.py FOLDER [--fixed]      needs $TQ_TLA_JAR, PostgreSQL 16, and root, to run it as the user postgres

FOLDER has yoyo, unpacked, and what it needs in migrate_needs, procrastinate_needs, rq_needs and streaq_needs.  Two programs each do what yoyo's documentation has, `with backend.lock(): backend.apply_migrations(backend.to_apply(migrations))`,
with the same backend again if that fails.  A transaction is one step, as PostgreSQL has it.  Steps, table and search are those of check_queues.py; here "the job" is to apply the migration.  The rules:
  Alone  never do two have the lock
  Once   the migration is applied once"""
import os
import sys
import threading
import types

import check_procrastinate
import check_queues

ME = threading.local()


class Database:
    def __init__(self, psycopg, port):
        self.error = psycopg.Error
        self.conn = psycopg.connect(host="127.0.0.1", port=port, user="postgres", dbname="postgres", autocommit=True)
        self.raw = types.SimpleNamespace(flushall=lambda: None)

    def content(self):
        rows = lambda q: tuple(self.conn.execute(q).fetchall())   # noqa: E731
        return rows("SELECT locked, pid FROM yoyo_lock"), rows("SELECT migration_hash, migration_id FROM _yoyo_migration")

    def put(self, content, due=False):
        self.conn.execute("DELETE FROM yoyo_lock; DELETE FROM _yoyo_migration")
        for row in content[0]:
            self.conn.execute("INSERT INTO yoyo_lock (locked, ctime, pid) VALUES (%s, now(), %s)", row)
        for row in content[1]:
            self.conn.execute("INSERT INTO _yoyo_migration (migration_hash, migration_id, applied_at_utc) VALUES (%s, %s, now())", row)

    def do(self, request):
        try:
            with self.conn.transaction():
                for query, values in request[1:]:
                    cursor = self.conn.execute(query, dict(values) or None)
            return "answer", tuple(cursor.fetchall()) if cursor.description else ()
        except self.error as error:
            return "raised", str(error).split("\n")[0]


class Connection:
    """What a backend of yoyo connects to"""
    autocommit, waits = True, None

    def __init__(self, error):
        self.error, self.info = error, types.SimpleNamespace(transaction_status=0)   # no transaction is open

    def cursor(self):
        return self

    def execute(self, query, values=None):
        if query == "BEGIN":
            self.waits = []
        elif query in ("COMMIT", "ROLLBACK"):
            waits, self.waits = self.waits, None
            if query == "COMMIT" and waits:
                self.send(*waits)
        else:
            one = " ".join(query.split()), tuple(sorted((k, v) for k, v in (values or {}).items() if k != "when")) + ((("when", "2020-01-01"),) if "when" in (values or {}) else ())
            if self.waits is None:
                self.send(one)
            else:
                self.waits.append(one)

    def send(self, *commands):
        kind, self.rows = ME.worker.ask("sql", *commands)
        if kind == "raised":
            raise self.error(self.rows)

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None

    def commit(self):
        pass
    rollback = close = commit


class Yoyo:
    alone, beats = True, True

    def __init__(self, yoyo, stumbles):
        self.yoyo, self.stumbles = yoyo, stumbles

    def fill(self, raw):
        self.database.put(((), ()))

    def work(self, worker):
        import yoyo.migrations
        ME.worker, ME.time, first = worker, 0, [self.stumbles and worker.me == 0]

        def step(connection):
            if first[0]:
                first[0] = False
                raise RuntimeError("the migration failed")
            worker.ask("work")
        migration = yoyo.migrations.Migration("m1", "m1.py", None)
        migration.load, migration._depends = lambda: None, set()
        migration.use_transactions, migration.hash = True, "h1"
        migration.steps = [types.SimpleNamespace(id=1, apply=lambda backend, force=False: step(backend), rollback=lambda *_: None)]
        backend = self.yoyo.get_backend("postgresql+psycopg://nowhere/postgres")
        for _ in range(2):
            try:
                with backend.lock():
                    worker.holding = 1
                    worker.ask("pause")
                    migrations = yoyo.migrations.MigrationList([migration])
                    backend.apply_migrations(backend.to_apply(migrations))
                    worker.holding = 0
                return
            except (RuntimeError, yoyo.exceptions.LockTimeout):
                worker.holding = 0

    def kept(self, content):
        return True


def words(step):
    who, what = step
    if not isinstance(what, tuple) or what[0] != "sql":
        return check_queues.words(step).replace("worker", "program").replace("does the job", "applies the migration")
    query = what[-1][0]
    return f"program {who + 1} " + ("asks for the lock" if "INTO \"yoyo_lock\"" in query else "gives the lock back" if "FROM \"yoyo_lock\"" in query else "looks what was applied" if query.startswith("SELECT") else "notes that it was applied")


def main():
    for package in ("streaq_needs", "rq_needs", "procrastinate_needs", "migrate_needs", "yoyo"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import contextlib
    import psycopg
    import yoyo
    import yoyo.backends.base as base
    from yoyo.backends.core.postgresql import PostgresqlPsycopgBackend as Backend
    wrong = 0
    with check_procrastinate.server() as port:
        real = yoyo.get_backend(f"postgresql+psycopg://postgres@127.0.0.1:{port}/postgres")
        real.ensure_internal_schema_updated()
        database = Database(psycopg, port)
        Backend.connect, Backend.init_database = lambda self, uri: Connection(psycopg.DatabaseError), lambda self: None
        Backend._internal_schema_updated, Backend.log_migration = True, lambda *_: None

        def sleep(_):   # it waits for ten seconds, which are three tries here
            ME.time += 6
        base.time = types.SimpleNamespace(time=lambda: ME.time, sleep=sleep)
        base.os = types.SimpleNamespace(getpid=lambda: 1000 + ME.worker.me)
        if "--fixed" in sys.argv:
            lock = Backend.lock

            @contextlib.contextmanager
            def fixed(self, timeout=10):
                before = self._is_locked
                try:
                    with lock(self, timeout):
                        yield
                finally:
                    self._is_locked = before
            Backend.lock = fixed
        for when, stumbles in (("nothing fails", False), ("the migration fails once in one program", True)):
            library = Yoyo(yoyo, stumbles)
            library.database = database
            table = check_queues.Table(library, database)
            states, found = check_queues.search(table, ())
            raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
            assert {"work", "end"} <= {p[2][0] for p in table.places[1:]}, f"nothing was ever applied, but {raised}"
            text, rules = check_queues.module(table), ("Alone", "Once")
            there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, (), [r for r in rules if r not in found])
            if broken or there != states or any(check_queues.tlc(os.environ["TQ_TLA_JAR"], text, (), [r])[1] != r for r in found):
                wrong += 1
                print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
            print(f"{'FAILS' if found else 'holds'}  yoyo, 2 programs, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)" + (f"  raised: {raised}" if raised else ""))
            for rule, steps in found.items():
                print(f"       {rule}:")
                for step in steps:
                    if step[1] and step[1] != ("pause",):
                        print(f"         {words(step)}")
            sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
