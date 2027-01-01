"""litequeue for real: six programs do 1000 jobs, some kill themselves and others stall.  Needs litequeue, and no server.

  python docs/debt/litequeue_kill.py"""
import multiprocessing
import os
import random
import signal
import tempfile
import time

from litequeue import LiteQueue

def work(path, out, seed):
    random.seed(seed)
    q, idle = LiteQueue(path), 0
    while idle < 12:
        q.retry_expired(0.5)
        m = q.pop()
        if m is None:
            idle += 1
            time.sleep(.1)
            continue
        idle = 0
        r = random.random()
        if r < .02:
            os.kill(os.getpid(), signal.SIGKILL)
        if r < .04:
            time.sleep(.8)      # slower than the limit
        out.write(f"{m.data} {q.done(m.message_id, claim_id=m.claim_id)}\n")
        out.flush()


def main():
    folder = tempfile.mkdtemp()
    path, programs, killed = folder + "/q.db", [], 0
    q = LiteQueue(path)
    for i in range(1000):
        q.put(str(i))

    def start(n):
        programs.append(multiprocessing.Process(target=work, args=(path, open(f"{folder}/{n}", "w"), n)))
        programs[-1].start()
    n = 6
    for i in range(n):
        start(i)
    while any(p.is_alive() for p in programs):
        for p in programs[:]:
            if p.exitcode == -signal.SIGKILL:
                killed += 1
                programs.remove(p)
                start(n)
                n += 1
        time.sleep(.05)
    lines = [line.split() for k in range(n) for line in open(f"{folder}/{k}")]
    accepted = [job for job, said in lines if said == "True"]
    print(f"1000 jobs, workers killed {killed} times; worked on to the end {len(lines)} times; done() said True {len(accepted)} times for {len(set(accepted))} jobs; done in the file {q.done_count()}")


if __name__ == "__main__":
    main()
