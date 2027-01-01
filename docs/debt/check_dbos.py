"""DBOS (from PyPI), which goes on with a workflow after a crash, under TLC: is a step that is done done again, and can two executors both finish a workflow?

  python docs/debt/check_dbos.py FOLDER [--plant] [--postgres postgresql://postgres@127.0.0.1:5432/postgres]      needs $TQ_TLA_JAR

FOLDER has dbos and what it needs (wf/needs, ob/needs), unpacked (in wf/).  Two executors take one workflow of two steps from a queue, by the library's own SystemDatabase, in a real SQLite file, or in a database of its own on a real PostgreSQL server.  Each call of it is one transaction, and is one step here, so what PostgreSQL does if two of them overlap isn't tried: start_queued_workflows, check_operation_execution, record_operation_result, update_workflow_outcome.
In which order an executor calls them is written here by hand, as DBOS's core does it.  An executor may be killed, or taken for dead while it goes on; then its workflow is put back by reenqueue_for_recovery.  Time stands still.  The rules:
  Kept    a workflow that isn't done is with an executor that is up, or in the queue, or waits for recovery
  Once    the outcome is accepted once
  Fixed   the result of a step that was recorded is never replaced, and the outcome is made of the recorded ones
  Goes    the executor that has the workflow is never refused: DBOS would end the workflow with an error
  Skips   nobody begins a step whose result is recorded (this can't hold if an executor is taken for dead and goes on)
With --plant the check of the owner is taken out, for a step and for the outcome.  What claim, finish, recover, cancel and resume do is also compared with fence_owner.py."""
import collections
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import types

STEPS = 2
WF = "w"


class Library:
    def __init__(self, folder, plant, postgres):
        import sqlalchemy as sa
        import dbos._sys_db as module
        from dbos._error import DBOSWorkflowConflictIDError, DBOSStepNondeterminismError
        from dbos._serialization import DefaultSerializer
        from dbos._sys_db_postgres import PostgresSystemDatabase
        from dbos._sys_db_sqlite import SQLiteSystemDatabase

        class Database(PostgresSystemDatabase if postgres else SQLiteSystemDatabase):
            def _now_ms_sql(self):
                return sa.literal(1000, sa.BigInteger)

            def _check_owner_txn(self, conn, workflow_id, owner_xid):
                if not plant:
                    super()._check_owner_txn(conn, workflow_id, owner_xid)
        module.time = types.SimpleNamespace(time=lambda: 1.0, sleep=None, monotonic=lambda: 1.0, perf_counter=lambda: 1.0)
        self.plant, self.refused = plant, (DBOSWorkflowConflictIDError, DBOSStepNondeterminismError)
        options = {"engine_kwargs": {}, "engine": None, "schema": None, "serializer": DefaultSerializer(), "executor_id": None}
        self.postgres = bool(postgres)
        if postgres:
            import psycopg
            with psycopg.connect(postgres, autocommit=True) as c:
                c.execute("DROP DATABASE IF EXISTS tq_dbos")
                c.execute("CREATE DATABASE tq_dbos")
            url = postgres.rsplit("/", 1)[0] + "/tq_dbos"
            self.db = Database(system_database_url=url.replace("postgresql://", "postgresql+psycopg://"), **options)
            self.db.run_migrations()
            self.raw = psycopg.connect(url, autocommit=True)
            self.raw.execute("SET search_path TO dbos")
            self.raw.execute("SET session_replication_role = replica")
            self.tables = [t for t, in self.raw.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'dbos' ORDER BY tablename")]
        else:
            path = os.path.join(folder, "sys.db")
            self.db = Database(system_database_url=f"sqlite:///{path}", **options)
            self.db.run_migrations()
            self.raw = sqlite3.connect(path, isolation_level=None)
            self.raw.execute("PRAGMA busy_timeout=5000")
            self.raw.execute("PRAGMA foreign_keys=OFF")
            self.tables = [t for t, in self.raw.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        self.queue = types.SimpleNamespace(name="q", **{k: None for k in ("_concurrency", "_partition_concurrency", "_limiter", "_partition_limiter", "_worker_concurrency", "_partition_worker_concurrency")})
        fields = module.WorkflowStatusInternal.__annotations__
        status = {**{k: None for k in fields}, "workflow_uuid": WF, "status": "ENQUEUED", "name": "work", "queue_name": "q", "priority": 0, "inputs": "x", "app_id": "", "is_debounced": False}
        self.db.init_workflow(status, creator_xid="begin")
        self.sql("UPDATE workflow_status SET created_at = 1000, updated_at = 1000")
        self.begin, self.now = self.dump(), None

    def sql(self, query, values=()):
        return self.raw.execute(query.replace("?", "%s") if self.postgres else query, values)

    def dump(self):
        what = "to_jsonb(t)::text" if self.postgres else "*"
        return tuple((t, rows) for t in self.tables if (rows := tuple(sorted(self.sql(f'SELECT {what} FROM "{t}" t'), key=repr))))

    def put(self, content):
        if self.now != content:
            self.sql("BEGIN" if self.postgres else "BEGIN IMMEDIATE")
            for t in self.tables:
                self.sql(f'DELETE FROM "{t}"')
            for t, rows in content:
                for row in rows:
                    self.sql(f'INSERT INTO "{t}" SELECT * FROM jsonb_populate_record(NULL::"{t}", ?::text::jsonb)' if self.postgres else f'INSERT INTO "{t}" VALUES ({", ".join("?" * len(row))})', row)
            self.sql("COMMIT")
        self.now = None

    def do(self, content, name, *args):
        """(content after it, what it said)"""
        self.put(content)
        said = getattr(self, name)(*args)
        self.now = self.dump()
        return self.now, said

    def claim(self, me, token):
        return bool(self.db.start_queued_workflows(self.queue, f"executor {me}", "1", None, owner_xid=token, is_latest_version=True)[0])

    def check(self, step):
        found = self.db.check_operation_execution(WF, step, "step")
        return found and found["output"]

    def record(self, step, output, token):
        if self.plant and self.postgres:   # there it is a part of the statement
            token = self.sql("SELECT owner_xid FROM workflow_status").fetchone()[0] or token
        result = {"workflow_uuid": WF, "function_id": step, "function_name": "step", "started_at_epoch_ms": 1, "output": output, "error": None, "child_workflow_id": None, "serialization": None}
        try:
            with self.db.engine.begin() as c:   # as record_operation_result does, with another time for each executor
                self.db._record_operation_result_txn(result, int(output.split()[-1]), c, owner_xid=token)
            return True
        except self.refused:
            return False

    def finish(self, outputs, token):
        if self.plant:
            token = self.sql("SELECT owner_xid FROM workflow_status").fetchone()[0] or token
        return self.db.update_workflow_outcome(WF, "SUCCESS", output=" + ".join(outputs), owner_xid=token)

    def recover(self, me):
        return self.db.reenqueue_for_recovery(WF, [f"executor {me}"], "q")

    def cancel(self):
        self.db.cancel_workflows([WF])

    def resume(self):
        self.db.resume_workflows([WF], queue_name="q")

    def row(self, content):
        self.put(content)
        return self.sql("SELECT status, owner_xid, executor_id FROM workflow_status").fetchone()

    def recorded(self, content):
        self.put(content)
        return dict(self.sql("SELECT function_id, output FROM operation_outputs"))

    def outcome(self, content):
        self.put(content)
        return (self.sql("SELECT output FROM workflow_output").fetchone() or (None,))[0]

    def compare(self):
        """How many cases were tried in which fence_owner.py says what the library does"""
        import fence_owner
        names, n = ["ENQUEUED", "PENDING", "SUCCESS", "CANCELLED"], 0
        for status in range(4):
            for owner in range(3) if status == 1 else (0,):
                if (owner != 0) != (status == 1):
                    continue
                for mine in (1, 2):
                    for does, call in (("claim", lambda: self.claim(0, f"t{mine}")), ("finish", lambda: self.finish(["x"], f"t{mine}")), ("recover", lambda: self.recover(0)), ("cancel", self.cancel), ("resume", self.resume)):
                        self.put(self.begin)
                        self.sql("UPDATE workflow_status SET status = ?, owner_xid = ?, executor_id = 'executor 0'", (names[status], f"t{owner}" if owner else None))
                        call()
                        after, whose, _ = self.sql("SELECT status, owner_xid, executor_id FROM workflow_status").fetchone()
                        after, whose = names.index(after), int(whose[1:]) if whose else 0
                        want = {"claim": (1, mine) if status == 0 else (status, owner), "finish": (2, 0) if owner == mine else (status, owner), "recover": (0, 0) if status == 1 else (status, owner),
                                "cancel": (3, 0) if status < 2 else (status, owner), "resume": (0, 0) if status != 2 else (status, owner)}[does]
                        assert (after, whose) == want, (does, status, owner, mine, after, whose)
                        assert getattr(fence_owner, does + "_breaks")(status, owner, mine) == ((whose != 0) != (after == 1))
                        n += 1
        self.now = None
        return n


# An executor: (what it does next, how many claims it made, the results that it has)
def explore(library, may):
    """({state: [(what, state)]}, {state: the rules that it breaks}).  A state is (content, both executors, who is killed, how often the outcome was accepted, who was put back)"""
    first = (library.begin, (("claim", 0, ()),) * 2, frozenset(), 0, 0)
    goes, breaks, todo = {}, {}, collections.deque([first])
    seen = {first}
    while todo:
        s = content, at, out, accepted, back = todo.popleft()
        recorded, (status, owner, who) = library.recorded(content), library.row(content)
        new, bad = [], set()
        for i in {0, 1} - out:
            kind, n, has = at[i]
            token, step = f"{i}.{n}", len(has) + 1
            put = lambda c, place, more=0, i=i: (c, (*at[:i], place, *at[i + 1:]), out, accepted + more, back)   # noqa: E731
            if kind == "claim" and n < 2:
                after, said = library.do(content, "claim", i, f"{i}.{n + 1}")
                if said:
                    new.append((f"executor {i + 1} takes the workflow", put(after, ("check", n + 1, ()))))
            elif kind == "check":
                after, said = library.do(content, "check", step)
                new.append((f"executor {i + 1} asks for step {step}, and {'gets its result' if said else 'there is none'}", put(after, ("check" if said and step < STEPS else "finish" if said else "work", n, (*has, said) if said else has))))
            elif kind == "work":
                if step in recorded:
                    bad.add("Skips")
                new.append((f"executor {i + 1} does step {step}", put(content, ("record", n, has))))
            elif kind == "record":
                output = f"step {step} by {2 * n + i}"
                after, said = library.do(content, "record", step, output, token)
                if said and step in recorded:
                    bad.add("Fixed")
                if not said and owner == token:
                    bad.add("Goes")
                new.append((f"executor {i + 1} records step {step}, which is {'accepted' if said else 'refused'}", put(after, ("check" if step < STEPS else "finish", n, (*has, output)) if said else ("claim", n, ()))))
            elif kind == "finish":
                after, said = library.do(content, "finish", has, token)
                if said and {k + 1: v for k, v in enumerate(has)} != recorded:
                    bad.add("Fixed")
                new.append((f"executor {i + 1} finishes, which is {'accepted' if said else 'refused'}", put(after, ("claim", n, ()), int(said))))
            if "killed" in may and not out:
                new.append((f"executor {i + 1} is killed", (content, at, out | {i}, accepted, back)))
        for i in (0, 1):
            if who == f"executor {i}" and status == "PENDING" and back < 1 and (i in out or "stalls" in may):
                after, said = library.do(content, "recover", i)
                assert said
                new.append((f"executor {i + 1} is taken for dead, and the workflow is put back", (after, at, out, accepted, back + 1)))
        if accepted > 1:
            bad.add("Once")
        if status != "SUCCESS" and not (status == "ENQUEUED" or status == "PENDING" and who in ("executor 0", "executor 1")):
            bad.add("Kept")
        goes[s], breaks[s] = new, bad
        for _, t in new:
            if t not in seen:
                seen.add(t)
                todo.append(t)
    return first, goes, breaks


def shortest(first, goes, breaks, rule):
    come, todo = {first: None}, collections.deque([first])
    while todo:
        s = todo.popleft()
        if rule in breaks[s]:
            steps = []
            while come[s]:
                steps.append(come[s][1])
                s = come[s][0]
            return steps[::-1]
        for step, t in goes[s]:
            if t not in come:
                come[t] = s, step
                todo.append(t)
    return None


def tlc(first, goes, rules, folder_rows):
    """TLC goes through the executors and the calls by itself: what each call does to each content, and says, is the table"""
    number = {s: i + 1 for i, s in enumerate(goes)}
    rows = ", ".join("{" + ", ".join(str(number[t]) for _, t in goes[s]) + "}" for s in goes)
    text = f"""---- MODULE Dbos ----
(* Written by check_dbos.py: Goes[s] is where one call of the library, one step of work, a kill or a recovery leads from s.  The rest is what the rules look at, which is counted here anew. *)
EXTENDS Integers, TLC
Goes == <<{rows}>>
{folder_rows(number)}
VARIABLE at, times
Init == at = {number[first]} /\\ times = 0
Next == \\E t \\in Goes[at] : at' = t /\\ times' = times + (IF <<at, t>> \\in Accepts THEN 1 ELSE 0)
Spec == Init /\\ [][Next]_<<at, times>>
Once == times < 2
Kept == at \\notin Lost
Fixed == at \\notin Replaced
Goes1 == at \\notin Refused
Skips == at \\notin Again
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Dbos.tla", text), ("Dbos.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\n" + "".join(f"INVARIANT {'Goes1' if r == 'Goes' else r}\n" for r in rules))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Dbos.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1].rstrip("1")


def main():
    for package in ("wf/needs", "ob/needs", "wf/dbos"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    import logging
    logging.disable(logging.CRITICAL)
    postgres = sys.argv[sys.argv.index("--postgres") + 1] if "--postgres" in sys.argv else None
    wrong, plant, rules = 0, "--plant" in sys.argv, ("Kept", "Once", "Fixed", "Goes", "Skips")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as folder:
        library = Library(folder, plant, postgres)
        for when, may in (("nothing fails", ()), ("one may be killed", ("killed",)), ("one may be taken for dead, and go on", ("stalls",))):
            first, goes, breaks = explore(library, may)
            assert any(s[3] for s in goes), "it was never done"

            def sets(number):
                name = {"Lost": "Kept", "Replaced": "Fixed", "Refused": "Goes", "Again": "Skips"}
                return "\n".join(f"{k} == {{{', '.join(str(number[s]) for s in goes if r in breaks[s])}}}" for k, r in name.items()) + f"\nAccepts == {{{', '.join(f'<<{number[s]}, {number[t]}>>' for s in goes for step, t in goes[s] if 'finishes, which is accepted' in step)}}}"
            found = {r: w for r in rules if (w := shortest(first, goes, breaks, r)) is not None}
            there, broken = tlc(first, goes, [r for r in rules if r not in found], sets)
            if broken or there != len(goes) or any(tlc(first, goes, [r], sets)[1] != r for r in found):
                wrong += 1
                print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {len(goes)} states")
            print(f"{'FAILS' if found else 'holds'}  DBOS{' on PostgreSQL' if postgres else ''}{', without the check of the owner' if plant else ''}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({len(goes):,} states)")
            for rule, steps in found.items():
                print(f"       {rule}:")
                for step in steps:
                    print(f"         {step}")
            sys.stdout.flush()
        if not plant:
            print(f"claim, finish, recover, cancel and resume do what fence_owner.py says in all {library.compare()} cases that were tried")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
