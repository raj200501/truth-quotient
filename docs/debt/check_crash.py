"""Queues and stores in files of one program (from PyPI), under TLC: what is left if the program is killed?

  python docs/debt/check_crash.py FOLDER [NAME...] [--fixed]      needs $TQ_TLA_JAR

FOLDER has pqueue, persist-queue, tinydb and pickledb (with what that needs, in pickledb_needs), unpacked (in lq/).  A program puts up to three jobs, takes them and says that they are done, in every order that there is, by the library's own code.
Before each line of the library that is run, the folder is copied: that is what is left if the program is killed there.  Then the library opens the copy, and takes all that it finds.  What the system wrote stays, as if the program is killed, and not the computer.
TLC gets a table of what came of each step and each crash, and goes through all of it; it has to find as many states as there are here.  The rules:
  Opens  the library can open what is left, and read it
  Kept   a job that put() returned for is still there, if it wasn't said to be done
  Gone   a job that was said to be done doesn't come back
`w` workers means that up to w jobs are taken and not yet done at a time; in a store, put is to write a key and done is to delete it.
With --fixed, pqueue and persist-queue keep the place of the last time that no job was in work, and save that one."""
import collections
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import warnings

ITEMS = 3


class Tiny:
    name, workers = "tinydb, a document for each job", 0

    def __init__(self):
        import tinydb
        self.module, self.code = tinydb, os.path.dirname(tinydb.__file__)

    def open(self, folder):
        return self.module.TinyDB(os.path.join(folder, "db.json"))

    def put(self, db, item):
        db.insert({"job": item})

    def done(self, db, item):
        db.remove(self.module.where("job") == item)

    def left(self, db):
        return [d["job"] for d in db.all()]

    def close(self, db):
        db.close()


class Pickle:
    name, workers = "pickledb, save() after each change", 0

    def __init__(self):
        import pickledb
        self.module, self.code = pickledb, os.path.dirname(pickledb.__file__)
        if "site-packages" in self.code or not hasattr(pickledb, "PickleDB"):
            raise RuntimeError("another pickledb")

    def open(self, folder):
        return self.module.PickleDB(os.path.join(folder, "db.json")).load()

    def put(self, db, item):
        db.set(str(item), "x" * item)
        db.save()

    def done(self, db, item):
        db.remove(str(item))
        db.save()

    def left(self, db):
        return [int(k) for k in db.all()]

    def close(self, db):
        pass


class Queue:
    """pqueue, and the Queue of persist-queue, which began as a copy of it"""
    def __init__(self, module, workers, fixed, **options):
        self.module, self.workers, self.options = module, workers, options
        self.name = f"{module.__name__.split('.')[0]}, Queue{''.join(f', {k}={v}' for k, v in options.items())}, {workers} worker{'s'[:workers > 1]}{', fixed' if fixed else ''}"
        self.code, kind = os.path.dirname(module.__file__), module.Queue
        if fixed:
            class Fixed(kind):
                busy = 0   # jobs that are taken and not done; `place` is where the first of them begins, and `taken` how many were taken since

                def _get(self):
                    if not self.busy:
                        self.place, self.taken = list(self.info["tail"]), 0
                    self.busy, self.taken = self.busy + 1, self.taken + 1
                    return super()._get()

                def task_done(self):
                    self.busy, self.update_info = self.busy - 1, True
                    super().task_done()

                def _saveinfo(self):
                    now = self.info
                    if self.busy:
                        self.info = {**now, "tail": self.place, "size": now["size"] + self.taken}
                    try:
                        super()._saveinfo()
                    finally:
                        self.info = now
            kind = Fixed
        self.kind = kind

    def open(self, folder):
        return self.kind(os.path.join(folder, "q"), chunksize=2, **self.options)

    def put(self, queue, item):
        queue.put(item)

    def get(self, queue):
        return queue.get_nowait()

    def done(self, queue, item):
        queue.task_done()

    def left(self, queue):
        found = []
        while queue.qsize():
            found.append(queue.get_nowait())
        return found

    def close(self, queue):
        for file in (queue.headf, queue.tailf):
            file.close()


class Folder:
    def __init__(self, library):
        self.library, self.path, self.seen = library, os.path.join(tempfile.gettempdir(), "folder"), {}

    def content(self):
        while True:
            try:
                return self.look()
            except FileNotFoundError:   # pickledb writes in a thread of its own, and it went on
                continue

    def look(self):
        out = {}
        for where, _, files in os.walk(self.path):
            for name in files:
                with open(os.path.join(where, name), "rb") as f:
                    out[os.path.relpath(os.path.join(where, name), self.path)] = f.read()
        return tuple(sorted(out.items()))

    def anew(self, content=()):
        shutil.rmtree(self.path, ignore_errors=True)
        os.mkdir(self.path)
        for name, data in content:
            os.makedirs(os.path.dirname(os.path.join(self.path, name)), exist_ok=True)
            with open(os.path.join(self.path, name), "wb") as f:
                f.write(data)

    def left(self, content):
        """The jobs that the library finds there, or None if it can't open it"""
        if content not in self.seen:
            self.anew(content)
            try:
                open_one = self.library.open(self.path)
                found = self.library.left(open_one)
                self.library.close(open_one)
                self.seen[content] = tuple(sorted(found))
            except Exception as error:
                self.seen[content] = None, f"{type(error).__name__}: {error}".replace(self.path, "")[:90]
        return self.seen[content]

    def run(self, history, last):
        """Does all of it anew, and the last step line by line: (what it gave, {what was there if it was killed: the line})"""
        self.anew()
        library, there = self.library, {}
        queue = library.open(self.path)

        def do(step):
            kind, item = step
            return library.get(queue) if kind == "get" else getattr(library, kind)(queue, item)
        for step in history:
            do(step)
        there[self.content()] = "before it begins"

        def trace(frame, event, _):
            if not frame.f_code.co_filename.startswith(library.code):
                return None
            there.setdefault(self.content(), f"before line {frame.f_lineno} of {os.path.basename(frame.f_code.co_filename)}")
            return trace
        threading.settrace(trace)
        sys.settrace(trace)
        try:
            got = do(last)
        finally:
            sys.settrace(None)
            threading.settrace(None)
        there.setdefault(self.content(), "when it has just returned")
        library.close(queue)
        return got, there


def explore(library):
    """(what each step comes to, number of states, {rule: the shortest way})"""
    folder, nodes = Folder(library), {(): (frozenset(), (), frozenset())}   # history: (put, in work, done)
    table, todo, found, crashes = collections.defaultdict(list), collections.deque([()]), {}, set()
    while todo:
        history = todo.popleft()
        stored, hand, finished = nodes[history]
        steps = [("put", len(stored) + 1)] if len(stored) < ITEMS else []
        if library.workers:
            if len(hand) < library.workers and stored - set(hand) - finished:
                steps.append(("get", 0))
            steps += [("done", i) for i in hand]
        else:
            steps += [("done", i) for i in sorted(stored - finished)]
        for step in steps:
            got, there = folder.run(history, step)
            kind, item = step
            if kind == "get":
                assert got in stored and got not in hand and got not in finished, (library.name, history, got)
                item = got
            after = (*history, (kind, item))
            lefts = {}
            for content, line in there.items():
                lefts.setdefault(folder.left(content), line)
            table[history].append((kind, item, after, tuple(lefts)))
            nodes[after] = (stored | {item} if kind == "put" else stored, (*hand, item) if kind == "get" else tuple(i for i in hand if i != item) if kind == "done" else hand, finished | {item} if kind == "done" else finished)
            todo.append(after)
            for left, line in lefts.items():
                broken = bool(left) and left[0] is None
                crashes.add((history, kind, item, None if broken else left))
                bad = {"Opens": broken, "Kept": not broken and not stored - finished - ({item} if kind == "done" else set()) <= set(left), "Gone": not broken and bool(finished & set(left))}
                for rule in bad:
                    if bad[rule] and rule not in found:
                        found[rule] = (*after[:-1], f"{kind} {item}, and is killed {line}", f"when it is opened again: {left[1] if broken else 'jobs ' + ', '.join(map(str, left)) if left else 'nothing'}")
    return table, nodes, len(nodes) + len(crashes), found


def tlc(table, nodes, rules):
    number = {h: i + 1 for i, h in enumerate(nodes)}
    left = lambda x: "{0}" if x and x[0] is None else "{" + ", ".join(map(str, x)) + "}"   # noqa: E731
    rows = ",\n  ".join("{" + ", ".join(f'<<"{k}", {i}, {number[t]}, {{{", ".join(sorted({left(c) for c in cs}))}}}>>' for k, i, t, cs in table.get(h, [])) + "}" for h in nodes)
    text = f"""---- MODULE Killed ----
(* Written by check_crash.py.  Step[s] has what the library can do there: the kind, the job, where it is then, and what was left ({{0}}: it can't be read) at every point where it was killed. *)
EXTENDS Integers
Step == <<{rows}>>
VARIABLES at, stored, hand, finished, doing, left
vars == <<at, stored, hand, finished, doing, left>>
Up == doing = <<"no", 0>>
Init == at = 1 /\\ stored = {{}} /\\ hand = {{}} /\\ finished = {{}} /\\ doing = <<"no", 0>> /\\ left = {{}}
Go == Up /\\ \\E s \\in Step[at] :
  /\\ at' = s[3] /\\ UNCHANGED <<doing, left>>
  /\\ stored' = (IF s[1] = "put" THEN stored \\union {{s[2]}} ELSE stored)
  /\\ hand' = (CASE s[1] = "get" -> hand \\union {{s[2]}} [] s[1] = "done" -> hand \\ {{s[2]}} [] OTHER -> hand)
  /\\ finished' = (IF s[1] = "done" THEN finished \\union {{s[2]}} ELSE finished)
Killed == Up /\\ \\E s \\in Step[at] : \\E l \\in s[4] : doing' = <<s[1], s[2]>> /\\ left' = l /\\ UNCHANGED <<at, stored, hand, finished>>
Spec == Init /\\ [][Go \\/ Killed]_vars
Opens == Up \\/ left # {{0}}
Kept == Up \\/ left = {{0}} \\/ (stored \\ finished) \\ (IF doing[1] = "done" THEN {{doing[2]}} ELSE {{}}) \\subseteq left
Gone == left \\intersect finished = {{}}
====
""".replace("\\\\", "\\")
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Killed.tla", text), ("Killed.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\n" + "".join(f"INVARIANT {r}\n" for r in rules))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Killed.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1]


def libraries(fixed):
    import persistqueue.queue
    import pqueue.pqueue
    for workers in (1, 2):
        yield Queue(pqueue.pqueue, workers, fixed)
        yield Queue(persistqueue.queue, workers, fixed)
        if not fixed:
            yield Queue(persistqueue.queue, workers, fixed, autosave=True)
    if not fixed:
        yield Tiny()
        yield Pickle()


def main():
    names, fixed = [a for a in sys.argv[2:] if not a.startswith("--")], "--fixed" in sys.argv
    for package in ("pqueue/pqueue-0.1.7", "persist-queue", "tinydb", "pickledb", "pickledb_needs"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), "lq", package))
    logging.disable(logging.CRITICAL)
    warnings.simplefilter("ignore")
    wrong, rules = 0, ("Opens", "Kept", "Gone")
    with tempfile.TemporaryDirectory(dir="/dev/shm") as root:
        tempfile.tempdir = root
        for library in libraries(fixed):
            if names and not any(library.name.startswith(n) for n in names):
                continue
            table, nodes, states, found = explore(library)
            there, broken = tlc(table, nodes, [r for r in rules if r not in found])
            if broken or there != states or any(tlc(table, nodes, [r])[1] != r for r in found):
                wrong += 1
                print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
            print(f"{'FAILS' if found else 'holds'}  {library.name}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in rules) + f" ({states:,} states)")
            for rule, steps in found.items():
                print(f"       {rule}:")
                for step in steps:
                    print(f"         {step if isinstance(step, str) else f'{step[0]} {step[1]}'}")
            sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
