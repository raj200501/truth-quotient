"""One function for many files, in several processes: results in order, the same as one after the other.

Not concurrent.futures: if a process is killed while it sends a result, as when memory runs out, that waits forever for the
rest of it.  Here each has a pipe of its own that no other process can write to, so the pipe ends with it."""
import multiprocessing
import multiprocessing.connection
import os
import signal
import threading
import time


def work(task, items, pipe, parent):
    """What a process does: item after item, until it is killed or whoever started it is gone."""
    signal.signal(signal.SIGINT, signal.SIG_IGN)   # Ctrl-C goes to all of them, and the first one ends the others
    signal.signal(signal.SIGTERM, signal.SIG_DFL)

    def watch():
        while os.getppid() == parent:
            time.sleep(1)
        os._exit(1)
    threading.Thread(target=watch, daemon=True).start()
    while True:
        at = pipe.recv()
        try:
            found = (True, task(items[at]))
        except Exception:
            found = (False, None)
        try:
            pipe.send(found)
        except Exception:   # it can't be sent
            pipe.send((False, None))


def each(task, items, enough=8):
    """task(item) for each item.  What a task prints or remembers is lost, so it has to return all there is to know.
    One that fails, or whose process is killed, is done again here."""
    items, count = list(items), min(len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1, 16)
    if len(items) < enough or count < 2 or threading.active_count() > 1 or "fork" not in multiprocessing.get_all_start_methods() or os.environ.get("TQ_ONE_PROCESS"):
        yield from map(task, items)
        return
    fork, started, doing, found, todo = multiprocessing.get_context("fork"), [], {}, {}, iter(range(len(items)))

    def give(pipe):
        """The next item for a process that has nothing to do."""
        doing.pop(pipe, None)
        for at in todo:
            doing[pipe] = at
            try:
                pipe.send(at)
            except OSError:   # it was killed
                found[doing.pop(pipe)] = (False, None)
            return
    try:
        for _ in range(count):
            mine, its = fork.Pipe()
            process = fork.Process(target=work, args=(task, items, its, os.getpid()), daemon=True)
            started.append(process)
            process.start()
            its.close()
            give(mine)
        for at, item in enumerate(items):
            while at not in found and doing:
                for pipe in multiprocessing.connection.wait(list(doing)):
                    try:
                        found[doing[pipe]] = pipe.recv()
                    except (EOFError, OSError):   # it was killed, perhaps with half of the result sent
                        found[doing.pop(pipe)] = (False, None)
                    else:
                        give(pipe)
            fine, result = found.pop(at, (False, None))
            yield result if fine else task(item)
    finally:
        for process in started:
            if process.pid:
                process.kill()
                process.join()
