"""Locks on files (filelock, portalocker, from PyPI) under TLC: do two programs ever have one at the same time?

  python docs/debt/check_files.py FOLDER [NAME...] [--crash | --no-crash | --left] [--plant]      needs $TQ_TLA_JAR and Linux

FOLDER has filelock and portalocker, unpacked.  Each worker is a coroutine (greenlet, in files_needs) that stands for a program, with a process id of its own.  It runs the library's own code on a real folder, and stops before each operation on a file; every order
of them is tried, by doing it all again from an empty folder.  A worker that crashes does nothing more, and the system closes its files, which ends a lock by flock but leaves what was written.

What each operation did to the folder, by where the workers were, is the table that TLC gets.  It has to find as many states as the search here.  The rules:
  One      never do two have the lock
  Someone  not all go away without it, if nothing crashed
  Gone     when all are done and nothing crashed, no lock is left behind"""
import _thread
import builtins
import collections
import fcntl
import os
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import types
import warnings

ROOT = tempfile.mkdtemp(prefix="tq-files-", dir="/dev/shm")
REAL = {name: getattr(os, name) for name in ("open", "close", "stat", "lstat", "fstat", "read", "write", "unlink", "remove", "rename", "replace", "link", "utime", "ftruncate", "scandir", "fsync", "fchmod", "mkdir", "rmdir", "getpid")}
FLOCK, OPEN = fcntl.flock, builtins.open
ME = threading.local()
KNOWN = {}   # what a worker went through, by what it went through before and the last thing, so that it is a number


def everything():
    """What is in the folder, as paths in it"""
    out, todo = [], [""]
    while todo:
        folder = todo.pop()
        for entry in sorted(os.listdir(os.path.join(ROOT, folder))):
            path = os.path.join(folder, entry)
            out.append(path)
            if stat.S_ISDIR(REAL["lstat"](os.path.join(ROOT, path)).st_mode):
                todo.append(path)
    return sorted(out)


class Halt(BaseException):
    pass


def name(x):
    return os.path.relpath(x, ROOT) if isinstance(x, str) and x.startswith(ROOT) else x


class Worker:
    def __init__(self, world, me, work):
        self.world, self.me, self.work = world, me, work
        self.way, self.at, self.halted, self.holding, self.worked, self.count, self.fds, self.slow = [], None, False, 0, 0, collections.Counter(), {}, 0
        self.tries, self.past = 0, KNOWN.setdefault(me, len(KNOWN))
        self.files = []   # those of open(), which close themselves
        self.main, self.thread = greenlet.getcurrent(), greenlet.greenlet(self.run)
        self.on()

    def on(self):
        """Goes on until the next stop"""
        ME.worker = self
        try:
            self.thread.switch()
        finally:
            ME.worker = None

    def run(self):
        try:
            self.work(self)
            self.at = ("end",)
        except Halt:
            return
        except BaseException as error:
            self.at = ("raised", f"{type(error).__name__}: {error}".replace(ROOT, ""))

    def step(self, do, *what, quiet=False):
        """Stops, and then does one thing; what came of it is a part of where the worker is"""
        if self.halted:
            raise Halt
        self.at = tuple(name(x) for x in what)
        if not quiet:
            self.main.switch()
        if self.halted:
            raise Halt
        ME.worker = None
        try:
            try:
                out = do()
            except OSError as error:
                self.went(self.at, "error", error.errno)
                raise
            if what[0] in ("open", "mkdir"):
                self.world.see(self)
            self.went(self.at, self.world.plain(out, self))
            return out
        finally:
            ME.worker = self

    def new(self):
        """With a new lock nothing of before matters"""
        self.tries += 1
        self.count.clear()
        self.slow = 0
        self.past = KNOWN.setdefault((self.me, "try", self.tries), len(KNOWN))

    def went(self, *event):
        self.way.append(event)
        self.past = KNOWN.setdefault((self.past, event), len(KNOWN))

    def place(self):
        return self.past, self.at, self.holding, self.worked, self.me

    def halt(self):
        if not self.halted and self.at[0] not in ("end", "raised"):
            self.halted = True
            self.on()
        for file in list(self.files):
            file.close()
        for fd in set(self.fds) - {file.number for file in self.files}:
            try:
                REAL["close"](fd)
            except OSError as error:
                raise RuntimeError(f"somebody closed {fd}") from error
        self.fds, self.files = {}, []


class World:
    def __init__(self, work, number):
        for entry in os.listdir(ROOT):
            path = os.path.join(ROOT, entry)
            shutil.rmtree(path) if os.path.isdir(path) else REAL["unlink"](path)
        self.inodes, self.locks, self.written = {}, {}, collections.Counter()
        self.workers = []
        for i in range(number):
            self.workers.append(Worker(self, i, work))
        if number == 3:   # the third one has the lock, and crashes, before the others begin
            last = self.workers[2]
            while last.at[0] != "has the lock":
                self.move(("step", 2))
            self.move(("crash", 2))

    def see(self, worker):
        """New files get a name by who made them"""
        for entry in everything():
            ino = REAL["lstat"](os.path.join(ROOT, entry)).st_ino
            if ino not in self.inodes:
                self.inodes[ino] = f"made by {worker.me} at {worker.past}"

    def plain(self, out, worker):
        if isinstance(out, os.stat_result):
            if stat.S_ISDIR(out.st_mode):
                return "a folder"
            return ("stat", self.inodes.get(out.st_ino, "?"), out.st_nlink, out.st_size, self.written[out.st_ino])
        if isinstance(out, list):
            return tuple(e.name for e in out)
        return out if isinstance(out, (bytes, int, str, bool, type(None))) else type(out).__name__

    def folder(self):
        files = {}
        for entry in everything():
            path = os.path.join(ROOT, entry)
            st = REAL["lstat"](path)
            if stat.S_ISDIR(st.st_mode):
                files[entry] = (self.inodes.get(st.st_ino, "?"), "a folder")
                continue
            with OPEN(path, "rb") as f:
                files[entry] = (self.inodes.get(st.st_ino, "?"), st.st_nlink, f.read(), self.written[st.st_ino])
        opened = {}
        for w in self.workers:
            for number, fd in enumerate(w.fds):
                st = REAL["fstat"](fd)
                if stat.S_ISREG(st.st_mode):
                    with OPEN(f"/proc/self/fd/{fd}", "rb") as f:
                        opened[w.me, number] = (self.inodes.get(st.st_ino, "?"), st.st_nlink, f.read(), self.written[st.st_ino])
                else:
                    opened[w.me, number] = "a folder"
        locked = tuple(sorted((w.me, list(w.fds).index(fd)) for w in self.workers for fd in w.fds if (id(w), fd) in self.locks))
        return tuple(files.items()), tuple(sorted(opened.items())), (locked, tuple(w.me for w in self.workers if w.halted))

    def state(self):
        return tuple(None if w.halted else w.place() for w in self.workers), self.folder()

    def move(self, what):
        kind, i = what
        w = self.workers[i]
        if kind == "crash":
            for fd in w.fds:
                self.locks.pop((id(w), fd), None)
            w.halt()
            w.halted = True
        else:
            w.on()

    def end(self):
        for w in self.workers:
            w.halt()


def install():
    """The functions of the system, as they are for everyone but the workers"""
    def wrapped(key, real, record=None):
        def call(*args, **kwargs):
            w = getattr(ME, "worker", None)
            if w is None:
                return real(*args, **kwargs)
            if args and isinstance(args[0], int) and args[0] not in w.fds and key != "open":
                return real(*args, **kwargs)
            by = kwargs.get("dir_fd", kwargs.get("src_dir_fd"))
            shown = [list(w.fds).index(a) if n == 0 and isinstance(a, int) and a in w.fds else w.world.inodes.get(a, a) if isinstance(a, int) else os.fspath(a) if hasattr(a, "__fspath__") else a for n, a in enumerate(args)]
            shown = [bytes(a) if isinstance(a, memoryview) else a for a in shown]
            shown += [f"in {n}" for n, fd in enumerate(w.fds) if fd == by and by is not None]
            if by is None and not any(isinstance(a, str) and a.startswith(ROOT) for a in shown) and not (args and isinstance(args[0], int)) and key != "scandir":
                return real(*args, **kwargs)
            # Nobody can tell when these happen: closing a file without a lock on it, its mode, and looking at a folder itself, which always stays
            at = args[0] if args else None
            quiet = by is None and (key == "close" and (id(w), at) not in w.world.locks or key == "fchmod" or key == "fstat" and stat.S_ISDIR(REAL["fstat"](at).st_mode) or key in ("stat", "lstat", "mkdir") and at in (ROOT, ROOT + "/"))
            return w.step(lambda: (record or (lambda w, out, args: out))(w, real(*args, **kwargs), args), key, *shown, quiet=quiet)
        return call

    def opened(w, fd, args):
        w.fds[fd] = True
        return Number(fd)

    def looked(w, out, args):
        """The time of the last change is how often it was written to, as the clock of the system may or may not have gone on"""
        times = w.world.written[out.st_ino]
        return os.stat_result(tuple(out), {n: getattr(out, n) for n in ("st_atime", "st_ctime", "st_atime_ns", "st_ctime_ns", "st_blksize", "st_blocks", "st_rdev")} | {"st_mtime": float(times), "st_mtime_ns": times * 10 ** 9})

    def wrote(w, out, args):
        w.world.written[REAL["fstat"](args[0]).st_ino if isinstance(args[0], int) else REAL["stat"](args[0]).st_ino] += 1
        return out

    def closed(w, out, args):
        w.fds.pop(args[0], None)
        w.world.locks.pop((id(w), args[0]), None)
        return out
    for key, real in REAL.items():
        if key == "getpid":
            def getpid():   # filelock's core asks whether it was forked, which no thread here was
                mine = getattr(ME, "worker", None) and not sys._getframe(1).f_globals["__name__"].startswith("filelock._core")
                return 1000 + ME.worker.me if mine else REAL["getpid"]()
            os.getpid = getpid
        elif key == "scandir":
            def scandir(path="."):
                if getattr(ME, "worker", None) is None:
                    return real_scandir(path)
                shown = list(ME.worker.fds).index(path) if isinstance(path, int) else os.fspath(path)
                return Listed(ME.worker.step(lambda: sorted(real_scandir(path), key=lambda e: e.name), "scandir", shown))
            real_scandir = real
            os.scandir = scandir
        else:
            setattr(os, key, wrapped(key, real, {"open": opened, "close": closed, "stat": looked, "lstat": looked, "fstat": looked, "write": wrote, "ftruncate": wrote, "utime": wrote}.get(key)))

    for known in (os.supports_dir_fd, os.supports_fd, os.supports_follow_symlinks):   # the libraries ask whether a function can do that
        known |= {getattr(os, key) for key, real in REAL.items() if real in known}

    def flock(fd, how):
        w = getattr(ME, "worker", None)
        if w is None:
            return FLOCK(fd, how)
        fd = fd if isinstance(fd, int) else fd.fileno()

        def do():
            FLOCK(fd, how)
            if how & fcntl.LOCK_UN:
                w.world.locks.pop((id(w), fd), None)
            else:
                w.world.locks[id(w), fd] = True
        return w.step(do, "unlock" if how & fcntl.LOCK_UN else "lock", list(w.fds).index(fd))
    fcntl.flock = flock

    ident = _thread.get_ident
    threading.get_ident = lambda: ident() + 1 + ME.worker.me if getattr(ME, "worker", None) else ident()

    def open_file(file, mode="r", *args, **kwargs):
        w = getattr(ME, "worker", None)
        path = os.fspath(file) if not isinstance(file, int) else ""
        if w is None or not path.startswith(ROOT):
            return OPEN(file, mode, *args, **kwargs)
        kwargs.pop("opener", None)

        def do():
            f = OPEN(file, mode, *args, **kwargs)
            w.fds[f.fileno()] = True
            w.files.append(Opened(f, f.fileno(), w))
            return w.files[-1]
        return w.step(do, "open", path, mode)
    builtins.open = open_file
    token, clock = secrets.token_hex, {n: getattr(time, n) for n in ("monotonic", "perf_counter", "sleep")}

    def token_hex(n=16):
        w = getattr(ME, "worker", None)
        if w is None:
            return token(n)
        w.count["token"] += 1
        return f"{w.me + 1:x}{w.tries:x}{w.count['token']:x}".rjust(2 * n, "0")
    secrets.token_hex = token_hex
    urandom = os.urandom

    def chance(n):
        w = getattr(ME, "worker", None)
        if w is None:
            return urandom(n)
        w.count["token"] += 1
        return bytes([w.me, w.tries, w.count["token"]]).rjust(n, b"\0")
    os.urandom = chance
    time.monotonic = lambda: 1000.0 + ME.worker.slow if getattr(ME, "worker", None) else clock["monotonic"]()
    time.perf_counter = lambda: 1000.0 + ME.worker.slow if getattr(ME, "worker", None) else clock["perf_counter"]()

    def sleep(seconds):
        if getattr(ME, "worker", None) is None:
            return clock["sleep"](seconds)
        ME.worker.slow += max(seconds, .7)   # a sleep may take longer than asked, and so a wait with a limit has few rounds
    time.sleep = sleep


class Number(int):
    """A file descriptor, whose number is not a part of where a worker is"""


class Listed(list):
    def __enter__(self):
        return iter(self)

    def __exit__(self, *_):
        pass

    def close(self):
        pass


class Opened:
    """A file that the worker forgets when it closes it"""

    def __init__(self, file, number, worker):
        self._f, self.number, self._w = file, number, worker

    def __getattr__(self, key):
        return getattr(self._f, key)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        if not self._f.closed:
            self._w.fds.pop(self.number, None)
            self._w.world.locks.pop((id(self._w), self.number), None)
            self._w.files.remove(self)
            self._f.close()


World.plain_inner = World.plain
World.plain = lambda self, out, w: "fd" if isinstance(out, Number) else World.plain_inner(self, out, w)


def tries(acquire, release, failed, pause, rounds=2, same=False):
    """Tries to get the lock without waiting, as often as there are rounds, also after it had it; `pause` seconds go by if it isn't free"""
    def work(worker):
        for _ in range(rounds):
            if not same:
                worker.new()
                worker.lock = None
            try:
                acquire(worker)
            except failed:
                worker.slow += pause
                continue
            worker.holding = 1
            worker.step(lambda: None, "has the lock")
            worker.holding, worker.worked = 0, 1
            release(worker)
    return work


def libraries():
    global greenlet
    import greenlet
    import filelock
    import filelock._filesystem as files
    import portalocker
    path = os.path.join(ROOT, "x")
    if "--plant" in sys.argv:   # to see that a mistake is found: portalocker doesn't look whether the file that it locked is still the one with that name
        portalocker.utils._fh_matches_path = lambda *_: True

    def stale(pid, *_):
        if not 1000 <= pid < 1010:
            return True
        w = ME.worker
        return w.step(lambda: w.world.workers[pid - 1000].halted, "asks if it still runs:", f"program {pid - 999}", quiet=pid - 1000 == w.me)
    assert filelock.StrictSoftFileLock and filelock.SoftFileLock
    exchange = files.exchange_names
    instead = {"owner_is_stale": stale, "process_start_token": lambda pid: 7,
               "exchange_names": lambda a, b: ME.worker.step(lambda: exchange(a, b), "exchange", str(a), str(b)) if getattr(ME, "worker", None) else exchange(a, b)}
    assert files.exchange_supported()
    if "--plant" in sys.argv:   # it doesn't put back the file of another one that it took away
        instead["exchange_back"] = lambda *_, **__: True
    for module in [m for n, m in sys.modules.items() if n.startswith("filelock")]:
        for key in instead:
            if key in vars(module):
                setattr(module, key, instead[key])
    for kind in (filelock.BaseFileLock, *filelock.BaseFileLock.__mro__):
        if "__del__" in vars(kind):
            del kind.__del__   # it would close files of the next run

    def lock(make, failed, pause=0, rounds=2):
        def acquire(w):
            w.lock = getattr(w, "lock", None) or make()   # with time going by, it is the same one, which remembers what it saw
            w.lock.acquire(timeout=0)
        return tries(acquire, lambda w: w.lock.release(), failed, pause, rounds, same=bool(pause))
    away = portalocker.exceptions.AlreadyLocked
    return [("filelock, FileLock", lock(lambda: filelock.FileLock(path), filelock.Timeout), ()),
            ("filelock, SoftFileLock", lock(lambda: filelock.SoftFileLock(path), filelock.Timeout), ("x",)),
            ("filelock, SoftFileLock, 10 seconds between the tries", lock(lambda: filelock.SoftFileLock(path), filelock.Timeout, 10), ("x",)),
            ("filelock, StrictSoftFileLock, one try each", lock(lambda: filelock.StrictSoftFileLock(path), filelock.Timeout, 0, 1), ()),
            ("portalocker, Lock", lock(lambda: portalocker.Lock(path, timeout=0, fail_when_locked=True), away), ()),
            ("portalocker, TemporaryFileLock", lock(lambda: portalocker.TemporaryFileLock(path, timeout=0), away), ("x",)),
            ("portalocker, PidFileLock", lock(lambda: portalocker.PidFileLock(path, timeout=0), away), ("x", "x.lock"))]


def search(work, number, crash, left):
    """Every order, as states and the table of what leads from where to where.  What a step does is decided by the folder and where the worker is, so it is done once for each of these, and done again now and then to see that it is so"""
    world = World(work, number)
    first = world.state()
    world.schedule = ()
    ids, bad, edges, todo, does, again = {first: 1}, {}, {}, [], {}, 0

    def look(s, schedule):
        places, (files, opened, locked) = s
        out = [p is None for p in places]
        over = [p is None or p[1][0] in ("end", "raised") for p in places]
        names = {n for n, *_ in files}
        for rule, holds in (("One", sum(p[2] for p in places if p) < 2), ("Someone", not all(over) or any(out) or any(p[3] for p in places)), ("Gone", not all(over) or any(out) or not names & set(left))):
            if not holds and (rule not in bad or len(schedule) < len(bad[rule])):
                bad[rule] = schedule
        live = [i for i in range(number) if not over[i]]
        for move in [("step", i) for i in live] + [("crash", i) for i in live if crash and not any(out)]:
            todo.append((s, schedule, move))
    look(first, ())
    while todo:
        before, schedule, (kind, i) = todo.pop()
        key = before[1], before[0][i], kind, i
        known = does.get(key)
        again += known is not None
        if known is None or again % 50 == 0:
            if world.schedule != schedule:
                world.end()
                world = World(work, number)
                for m in schedule:
                    world.move(m)
                assert world.state() == before, f"the same steps led to another state: {schedule} {before}"
            world.move((kind, i))
            world.schedule = (*schedule, (kind, i))
            after = world.state()
            assert all(a == b for n, (a, b) in enumerate(zip(before[0], after[0])) if n != i)
            now = after[1], after[0][i]
            assert known is None or known == now, f"a step is not decided by the folder and the place: {key} {known} {now}"
            does[key] = known = now
        after = (*before[0][:i], known[1], *before[0][i + 1:]), known[0]
        edges.setdefault(ids[before], {})[kind, i] = after
        if after not in ids:
            ids[after] = len(ids) + 1
            look(after, (*schedule, (kind, i)))
    world.end()
    return ids, edges, bad, {p[1][1] for s in ids for p in s[0] if p and p[1][0] == "raised"}


def module(ids, edges, number, left):
    """Workers' places and the folder are numbered apart, so that TLC puts the steps together itself"""
    places, folders = {}, {}
    num = lambda d, x: d.setdefault(x, len(d) + 1)   # noqa: E731
    first = next(iter(ids))
    num(folders, first[1])
    for s in ids:
        num(folders, s[1])
        for p in s[0]:
            if p is not None:
                num(places, p)
    does, falls = {}, {}
    by = {n: s for s, n in ids.items()}
    for n, moves in edges.items():
        s = by[n]
        for (kind, i), t in moves.items():
            if kind == "step":
                key, value = (num(folders, s[1]), num(places, s[0][i])), (num(folders, t[1]), num(places, t[0][i]))
                assert does.setdefault(key, value) == value, f"a step is not decided by the folder and the place: {s} {kind} {i} {t}"
            else:
                key, value = (num(folders, s[1]), i + 1), num(folders, t[1])
                assert falls.setdefault(key, value) == value
    steps = {}
    for (f, p), v in does.items():
        steps.setdefault(f, {})[p] = v
    drops = {}
    for (f, i), v in falls.items():
        drops.setdefault(f, {})[i] = v
    row = lambda d, say: "(" + " @@ ".join(f"{k} :> {say(v)}" for k, v in sorted(d.items())) + ")" if d else "<<>>"   # noqa: E731
    flag = lambda values: "<<" + ", ".join("TRUE" if v else "FALSE" for v in values) + ">>"   # noqa: E731
    pair = lambda v: f"<<{v[0]}, {v[1]}>>"   # noqa: E731
    return f"""---- MODULE Files ----
(* Written by check_files.py: Does is what one step of a worker at a place does to the folder, and where it is then. *)
EXTENDS Integers, FiniteSets, TLC
CONSTANT Crash
Workers == 1..{number}
Does == <<{', '.join(row(steps.get(f, {}), pair) for f in folders.values())}>>
Drops == <<{', '.join(row(drops.get(f, {}), str) for f in folders.values())}>>
Over == {flag(p[1][0] in ('end', 'raised') for p in places)}
Holds == {flag(p[2] for p in places)}
Worked == {flag(p[3] for p in places)}
Left == {flag(set(left) & {n for n, _ in f[0]} for f in folders)}
VARIABLES at, folder
vars == <<at, folder>>
Init == at = <<{', '.join(str(places[p] if p else 0) for p in first[0])}>> /\\ folder = 1
Step(w) == at[w] # 0 /\\ ~Over[at[w]] /\\ LET to == Does[folder][at[w]] IN folder' = to[1] /\\ at' = [at EXCEPT ![w] = to[2]]
Crashes(w) == Crash /\\ (\\A v \\in Workers : at[v] # 0) /\\ ~Over[at[w]] /\\ folder' = Drops[folder][w] /\\ at' = [at EXCEPT ![w] = 0]
Next == \\E w \\in Workers : Step(w) \\/ Crashes(w)
Spec == Init /\\ [][Next]_vars
All == \\A w \\in Workers : at[w] # 0 /\\ Over[at[w]]
One == Cardinality({{w \\in Workers : at[w] # 0 /\\ Holds[at[w]]}}) < 2
Someone == All => \\E w \\in Workers : Worked[at[w]]
Gone == All => ~Left[folder]
====
"""


def tlc(text, crash, rules):
    with tempfile.TemporaryDirectory() as folder:
        with OPEN(os.path.join(folder, "Files.tla"), "w") as f:
            f.write(text)
        with OPEN(os.path.join(folder, "Files.cfg"), "w") as f:
            f.write(f"SPECIFICATION Spec\nCONSTANT Crash = {str(bool(crash)).upper()}\n" + "".join(f"INVARIANT {r}\n" for r in rules))
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.environ["TQ_TLA_JAR"], "tlc2.TLC", "-workers", "2", "-deadlock", "-metadir", folder + "/meta", "Files.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-300:])
    count = re.findall(r"([\d,]+) distinct states found", run.stdout)
    return int(count[-1].replace(",", "")) if count else None, broken and broken[1]


def words(work, number, schedule):
    world, out = World(work, number), []
    for kind, i in schedule:
        w = world.workers[i]
        out.append(f"program {i + 1} crashes" if kind == "crash" else f"program {i + 1}: " + " ".join(str(x) for x in w.at))
        world.move((kind, i))
        if kind != "crash" and len(w.way[-1]) == 3:
            out[-1] += f" -> {os.strerror(w.way[-1][2])}"
    world.end()
    return out


def main():
    install()
    for package in ("files_needs", "portalocker", "filelock"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    warnings.filterwarnings("ignore")
    wrong, cases = 0, [a for a in sys.argv[2:] if a in ("--crash", "--no-crash", "--left")] or ["--no-crash", "--crash", "--left"]
    names = [a for a in sys.argv[2:] if not a.startswith("--")]
    try:
        for title, work, left in libraries():
            if names and title not in names or not names and ("Strict" in title or "10 seconds" in title):   # these take very long, and StrictSoftFileLock didn't end
                continue
            for when, crash, number in (("nothing crashes", False, 2), ("a program may crash", True, 2), ("a third one crashed while it had the lock", False, 3)):
                if ("--crash" if crash else "--left" if number == 3 else "--no-crash") not in cases:
                    continue
                began = time.time()
                ids, edges, bad, raised = search(work, number, crash, left)
                assert any(p and p[3] for s in ids for p in s[0]), f"{title}: nobody ever got the lock, but {raised}"
                text, rules = module(ids, edges, number, left), ("One", "Someone", "Gone")
                there, broken = tlc(text, crash, [r for r in rules if r not in bad])
                if broken or there != len(ids) or any(tlc(text, crash, [r])[1] != r for r in bad):
                    wrong += 1
                    print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {len(ids)} states")
                print(f"{'FAILS' if bad else 'holds'}  {title}, 2 programs, {when}: " + ", ".join(f"{r} {'fails' if r in bad else 'holds'}" for r in rules) + f" ({len(ids):,} states)" + (f"  raised: {raised}" if raised else ""))
                print(f"{time.time() - began:.0f} s", file=sys.stderr)
                for rule, schedule in bad.items():
                    print(f"       {rule}:")
                    for line in words(work, number, schedule):
                        print(f"         {line}")
                sys.stdout.flush()
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
