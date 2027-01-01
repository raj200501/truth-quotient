"""DBOS for real on a PostgreSQL server: three executors do 200 workflows of four steps from one queue, of which 8 may go on at a time.  Needs dbos.

  python docs/debt/dbos_many.py postgresql://postgres@127.0.0.1:5432/postgres

Meanwhile one executor after the other is killed and started again, or only said to be dead while it goes on; each time its workflows are put back by the library."""
import collections
import json
import os
import random
import signal
import subprocess
import sys
import tempfile
import time

QUEUED, AT_ONCE = 200, 8


def executor(url, name, folder):
    from dbos import DBOS, SetWorkflowID
    DBOS(config={"name": "many-test", "system_database_url": url, "log_level": "CRITICAL", "executor_id": name, "application_version": "1"})

    @DBOS.step()
    def step(workflow, n):
        with open(f"{folder}/log", "a") as f:
            f.write(f"{workflow} {n}\n")
        time.sleep(random.random() / 2)
        return f"{workflow}-{n}-{name}-{time.time()}"

    @DBOS.workflow()
    def work(workflow):
        return [step(workflow, n) for n in range(4)]
    DBOS.launch()
    queue = DBOS.register_queue("many", global_concurrency=AT_ONCE, polling_interval_sec=0.1)
    if name == "first":
        for i in range(QUEUED):
            with SetWorkflowID(f"w{i}"):
                queue.enqueue(work, f"w{i}")
        os._exit(0)
    time.sleep(1000)


def main():
    import logging
    import psycopg
    from dbos._serialization import DefaultSerializer
    from dbos._sys_db_postgres import PostgresSystemDatabase
    random.seed(2)
    url, folder = sys.argv[1].rsplit("/", 1)[0] + "/tq_many", tempfile.mkdtemp()
    with psycopg.connect(sys.argv[1], autocommit=True) as c:
        c.execute("DROP DATABASE IF EXISTS tq_many")
        c.execute("CREATE DATABASE tq_many")
    start = lambda name: subprocess.Popen([sys.executable, __file__, url, name, folder], stderr=subprocess.DEVNULL)   # noqa: E731
    assert start("first").wait(60) == 0
    logging.disable(logging.CRITICAL)
    system = PostgresSystemDatabase(system_database_url=url, engine_kwargs={}, engine=None, schema=None, serializer=DefaultSerializer(), executor_id=None)
    up, sql = {f"e{i}": start(f"e{i}") for i in range(3)}, psycopg.connect(url, autocommit=True)
    kills = said = back = most = 0
    recorded, replaced, next_one, end = {}, 0, time.time() + 4, time.time() + 80
    while time.time() < end:
        most = max(most, sql.execute("SELECT count(*) FROM dbos.workflow_status WHERE status = 'PENDING'").fetchone()[0])
        for workflow, n, output in sql.execute("SELECT workflow_uuid, function_id, output FROM dbos.operation_outputs"):
            replaced += recorded.setdefault((workflow, n), output) != output
        if sql.execute("SELECT count(*) FROM dbos.workflow_status WHERE status = 'SUCCESS'").fetchone()[0] == QUEUED:
            break
        if time.time() > next_one:
            name = random.choice(list(up))
            if random.random() < .6:
                up[name].send_signal(signal.SIGKILL)
                up[name].wait()
                kills += 1
            else:
                said += 1
            back += sum(system.reenqueue_for_recovery(w.workflow_id, [name], "many") for w in system.get_pending_workflows(name))
            if up[name].returncode is not None:
                up[name] = start(name)
            next_one = time.time() + .7
        time.sleep(.01)
    for p in up.values():
        p.kill()
        p.wait()
    status = collections.Counter(s for s, in sql.execute("SELECT status FROM dbos.workflow_status"))
    steps = collections.defaultdict(dict)
    for workflow, n, output in sql.execute("SELECT workflow_uuid, function_id, output FROM dbos.operation_outputs WHERE function_name LIKE '%step%' ORDER BY function_id"):
        steps[workflow][n] = output
    load = DefaultSerializer().deserialize
    same = sum([load(steps[w][n]) for n in sorted(steps[w])] == load(out) for w, out in sql.execute("SELECT workflow_uuid, output FROM dbos.workflow_output"))
    begun = collections.Counter(open(f"{folder}/log").read().splitlines())
    print(f"{kills} times killed, {said} times said to be dead while it went on, {back} workflows put back; ended: {json.dumps(status)}; {same} results are made of the recorded steps, {replaced} recorded steps were replaced; "
          f"{sum(c > 1 for c in begun.values())} of {len(begun)} steps were begun more than once; never more than {most} workflows at a time, where {AT_ONCE} are allowed")
    system.destroy()


if __name__ == "__main__":
    executor(*sys.argv[1:]) if len(sys.argv) > 2 else main()
