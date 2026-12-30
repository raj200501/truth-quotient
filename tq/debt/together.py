"""One function for many files, in several processes: results in order, the same as one after the other."""
import concurrent.futures
import multiprocessing
import os
import threading
import time

TASK = []    # the function that the workers were made for: they are forks, so it needn't be sent to them


def worker(parent):
    """A worker whose parent was killed ends too, and doesn't wait for work forever."""
    def watch():
        while os.getppid() == parent:
            time.sleep(1)
        os._exit(1)
    threading.Thread(target=watch, daemon=True).start()


def run(item):
    return TASK[-1](item)


def each(task, items, enough=8):
    """task(item) for each item.  What a task prints or remembers is lost, so it has to return all there is to know."""
    items, count = list(items), min(len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1, 16)
    if len(items) < enough or count < 2 or threading.active_count() > 1 or "fork" not in multiprocessing.get_all_start_methods() or os.environ.get("TQ_ONE_PROCESS"):
        yield from map(task, items)
        return
    TASK.append(task)
    pool, done = concurrent.futures.ProcessPoolExecutor(count, multiprocessing.get_context("fork"), worker, (os.getpid(),)), 0
    try:
        for found in pool.map(run, items):
            done += 1
            yield found
    except concurrent.futures.process.BrokenProcessPool:   # a worker was killed, as when memory runs out: the rest one by one
        yield from map(task, items[done:])
    except BaseException:   # Ctrl-C, or whoever asked doesn't want the rest
        for process in multiprocessing.active_children():
            process.terminate()
        raise
    finally:   # until its threads have ended too, as a process with threads must not be forked, and the next workers are forks
        pool.shutdown(cancel_futures=True)
        TASK.pop()
