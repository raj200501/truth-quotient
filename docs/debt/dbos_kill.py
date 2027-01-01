"""DBOS for real: a program that does 20 workflows of five steps each is killed again and again, and started anew.  Needs dbos, and no server (it uses a SQLite file).

  python docs/debt/dbos_kill.py"""
import collections
import os
import random
import re
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time


def program(folder):
    from dbos import DBOS, SetWorkflowID
    DBOS(config={"name": "kill-test", "system_database_url": f"sqlite:///{folder}/sys.db", "log_level": "CRITICAL"})

    def log(*words):
        with open(folder + "/log", "a") as f:
            f.write(" ".join(map(str, words)) + "\n")

    @DBOS.step()
    def step(workflow, n):
        log("begins", workflow, n)
        time.sleep(random.random() * 2)
        return f"{workflow}-{n}-{os.getpid()}"

    @DBOS.workflow()
    def work(workflow):
        return [step(workflow, n) for n in range(5)]
    DBOS.launch()
    handles = []
    for i in range(20):
        with SetWorkflowID(f"w{i}"):
            handles.append(DBOS.start_workflow(work, f"w{i}"))
    for i, handle in enumerate(handles):
        log("result", f"w{i}", *handle.get_result())
    os._exit(0)


def main():
    random.seed(1)
    folder, kills, recorded, again = tempfile.mkdtemp(), 0, {}, 0
    while True:
        said = len(open(folder + "/log").readlines()) if os.path.exists(folder + "/log") else 0
        p = subprocess.Popen([sys.executable, __file__, folder])
        try:
            p.wait(1 + random.random() if kills < 15 else 60)
        except subprocess.TimeoutExpired:
            p.send_signal(signal.SIGKILL)
            p.wait()
            kills += 1
        if os.path.exists(folder + "/log"):   # did this run begin a step whose result was there before it?
            new = [line.split() for line in open(folder + "/log").readlines()[said:]]
            again += sum((w[1], int(w[2])) in recorded for w in new if w[0] == "begins")
        sql = sqlite3.connect(folder + "/sys.db")
        try:
            for workflow, n, output in sql.execute("SELECT workflow_uuid, function_id, output FROM operation_outputs WHERE function_name LIKE '%step%'"):
                assert recorded.setdefault((workflow, n - 1), output) == output, "a result was replaced"
        except sqlite3.OperationalError:
            pass   # killed before there were tables
        sql.close()
        if p.returncode == 0:
            break
    lines = [line.split() for line in open(folder + "/log")]
    begun = collections.Counter(tuple(w[1:]) for w in lines if w[0] == "begins")
    results = {w[1]: w[2:] for w in lines if w[0] == "result"}
    right = sum(len(r) == 5 and all(re.match(f"{w}-{n}-", x) for n, x in enumerate(r)) for w, r in results.items())
    print(f"killed {kills} times; {right} of 20 workflows have the right result; of 100 steps {sum(c > 1 for c in begun.values())} were begun more than once, and {again} after their result was there")


if __name__ == "__main__":
    program(sys.argv[1]) if len(sys.argv) > 1 else main()
