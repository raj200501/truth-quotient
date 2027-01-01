"""DiskCache (from PyPI) under TLC: is a key that is always there always found, and does a rollback bring back the value?

  python docs/debt/check_diskcache.py FOLDER [--fixed]      needs $TQ_TLA_JAR

FOLDER has diskcache, unpacked (in lq/).  A large value goes into a file of its own, and the table in SQLite has the name of that file.  Programs run the library's own code, and stop before each statement of SQL, and each time that a file is made, opened or taken out.  SQLite runs the statements, once for every content that comes up;
what a program did since BEGIN is kept apart until its COMMIT, and is gone if it is killed; meanwhile the BEGIN of another one waits.  Every order is tried, and TLC gets it as a table; it has to find as many states as the search here.  The rules, for a key that has a value from the beginning and is never deleted for good:
  There  get() never says that it is missing
  Whole  the file that the table names is always there
With --fixed, files are taken out only when the outermost transaction is over, and get() looks again if the file was gone."""
import collections
import contextlib
import io
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import threading
import types

from check_queues import Table

ME = threading.local()
TABLES = ("Cache", "Settings")


class Answer(list):
    """What a statement gives"""
    def fetchall(self):
        return list(self)

    def fetchone(self):
        return self[0] if self else None


class Store:
    """The database, as (what is committed, (who has a transaction, what it has), the files)"""
    raw = types.SimpleNamespace(flushall=lambda: None)

    def __init__(self, path):
        self.sql = sqlite3.connect(path, isolation_level=None, check_same_thread=False).execute
        self.now = self.dump(), None, ("old",)

    def dump(self):
        return tuple(tuple(self.sql(f"SELECT * FROM {t} ORDER BY rowid")) for t in TABLES)

    def load(self, rows):
        if self.dump() != rows:
            for table, content in zip(TABLES, rows):   # Settings comes last, as triggers change it
                self.sql(f"DELETE FROM {table}")
                for row in content:
                    self.sql(f"INSERT INTO {table} VALUES ({', '.join('?' * len(row))})", row)

    def content(self):
        return self.now

    def put(self, content, due=False):
        self.now = content

    def do(self, request):
        me, kind, what, *more = request
        rows, open_one, files = self.now
        if kind == "makes":
            self.now = rows, open_one, tuple(sorted({*files, what}))
        elif kind == "takes out":
            self.now = rows, open_one, tuple(f for f in files if f != what)
        elif kind == "opens":
            return what in files
        elif what == "BEGIN IMMEDIATE":
            assert not open_one
            self.now = rows, (me, rows), files
        elif what == "COMMIT":
            self.now = open_one[1], None, files
        elif what == "ROLLBACK":
            self.now = rows, None, files
        else:
            mine = open_one and open_one[0] == me
            self.load(open_one[1] if mine else rows)
            out = [tuple(r) for r in self.sql(what, more[0])]
            after = self.dump()
            if mine:
                self.now = rows, (me, after), files
            elif after != rows:
                raise RuntimeError("it writes without a transaction")
            return out
        return None


def killed(content, me):
    rows, open_one, files = content
    return rows, None if open_one and open_one[0] == me else open_one, files


class Library:
    def __init__(self, folder, works, fixed):
        import diskcache.core as core
        self.works, self.core = works, core
        core.time = types.SimpleNamespace(time=lambda: 1000.0)
        core.open = lambda path, mode="r", **_: self.opens(path) if hasattr(ME, "worker") else open(path, mode)
        data = b"x" * 40_000

        class Disk(core.Disk):
            def filename(self, key=None, value=None):
                ME.worker.files += 1
                name = f"new {ME.worker.me + 1}.{ME.worker.files}"
                return name, name

            def _write(self, full_path, iterator, mode, encoding=None):
                ME.worker.ask(ME.worker.me, "makes", full_path)
                return len(data)

            def remove(self, name):
                ME.worker.ask(ME.worker.me, "takes out", name)

        class Cache(core.Cache):
            @property
            def _sql(self):
                def sql(query, values=()):
                    if not hasattr(ME, "worker"):
                        return super(Cache, self)._sql(query, values)
                    got = ME.worker.ask(ME.worker.me, "sends", query, tuple(bytes(v) if isinstance(v, memoryview) else v for v in values))
                    return Answer(got or [])
                return sql

        class Fixed(Cache):
            names = None

            @contextlib.contextmanager
            def _transact(self, retry=False, filename=None):
                if self._txn_id == threading.get_ident():   # within another one
                    yield self._sql, self.names.append
                    return
                self.names = []
                with super()._transact(retry, filename) as (sql, cleanup):
                    yield sql, self.names.append
                    for name in self.names:
                        cleanup(name)

            def get(self, key, default=None, **options):
                while True:
                    value = super().get(key, default=core.ENOVAL, **options)
                    if value is not core.ENOVAL:
                        return value
                    if not self._sql("SELECT 1 FROM Cache WHERE key = ?", (key,)).fetchall():
                        return default
        real = core.Cache(folder)
        real["a"] = data
        real.close()
        con = sqlite3.connect(os.path.join(folder, "cache.db"))
        con.execute("UPDATE Cache SET filename = 'old'")
        con.commit()
        con.close()
        self.caches = [(Fixed if fixed else Cache)(folder, disk=Disk) for _ in works]
        self.store = Store(os.path.join(folder, "cache.db"))

    def opens(self, path):
        if not ME.worker.ask(ME.worker.me, "opens", os.path.basename(path)):
            raise FileNotFoundError(path)
        return io.BytesIO(b"x")

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker, worker.files, cache = worker, 0, self.caches[worker.me]
        cache._txn_id = None
        kind = self.works[worker.me]
        if kind == "reads":
            worker.holding = int(cache.get("a") is None)   # it is said to be missing
        elif kind == "sets":
            cache["a"] = b"y" * 40_000
        else:
            try:
                with cache.transact(retry=True):
                    if kind == "sets, and rolls back":
                        cache["a"] = b"y" * 40_000
                    else:
                        del cache["a"]
                    raise ValueError
            except ValueError:
                pass


def whole(content):
    return all(name is None or name in content[2] for row in content[0][0] for name in [row[10]])


def words(me, request):
    what = " ".join(request[2].split())
    return f"program {me + 1} {request[1]} {what[:100]}{'..' if len(what) > 100 else ''}"


def search(table, crash):
    first = table.content, tuple(table.start), frozenset()
    come, todo, found, dies = {first: None}, collections.deque([first]), {}, {}
    while todo:
        s = content, at, out = todo.popleft()
        bad = {"There": any(table.places[p][3] for p in at), "Whole": not whole(table.contents[content])}
        for rule in bad:
            if bad[rule] and rule not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[rule] = steps[::-1]
        for i in set(range(table.workers)) - out:
            request = table.request(at[i])
            if request[0] == "end":
                continue
            assert request[0] != "raised", request
            new = []
            if crash and not out:
                dies[content, i] = table.number(killed(table.contents[content], i), table.contents, table.content_ids)
                new.append(((dies[content, i], at, out | {i}), f"program {i + 1} is killed"))
            if request[2] == "BEGIN IMMEDIATE" and table.contents[content][1]:   # it waits
                todo_now = ()
            else:
                after, answer = table.do(content, at[i])
                todo_now = [((after, (*at[:i], table.go(at[i], answer), *at[i + 1:]), out), words(i, request))]
            for t, step in [*new, *todo_now]:
                if t not in come:
                    come[t] = s, step
                    todo.append(t)
    return len(come), found, dies


def tlc(table, crash, dies, names):
    contents, places = range(1, len(table.contents)), range(1, len(table.places))
    does = {}
    for (c, request), (after, answer) in table.does.items():
        for p in places:
            if table.request(p) == request and (p, answer) in table.goes:
                does[c, p] = after, table.goes[p, answer]
    row = lambda c: " @@ ".join(f"{p} :> <<{v[0]}, {v[1]}>>" for (d, p), v in does.items() if d == c) or "<<>>"   # noqa: E731
    text = f"""---- MODULE DiskCache ----
(* Written by check_diskcache.py: Does[content][place] is the content after the step, and where the program is then. *)
EXTENDS Integers, TLC
CONSTANT Crash
Programs == 1..{table.workers}
Does == <<{', '.join('(' + row(c) + ')' for c in contents)}>>
Dies == <<{', '.join('<<' + ', '.join(str(dies.get((c, i), c)) for i in range(table.workers)) + '>>' for c in contents)}>>
End == {{{', '.join(str(p) for p in places if table.request(p)[0] == 'end')}}}
Missed == {{{', '.join(str(p) for p in places if table.places[p][3])}}}
WholeOnes == {{{', '.join(str(c) for c in contents if whole(table.contents[c]))}}}
VARIABLES content, at, out
vars == <<content, at, out>>
Init == content = {table.content} /\\ at = <<{', '.join(map(str, table.start))}>> /\\ out = {{}}
Step(i) == /\\ i \\notin out /\\ at[i] \\in DOMAIN Does[content] /\\ UNCHANGED out
           /\\ content' = Does[content][at[i]][1] /\\ at' = [at EXCEPT ![i] = Does[content][at[i]][2]]
Killed(i) == Crash /\\ out = {{}} /\\ at[i] \\notin End /\\ out' = {{i}} /\\ content' = Dies[content][i] /\\ UNCHANGED at
Next == \\E i \\in Programs : Step(i) \\/ Killed(i)
Spec == Init /\\ [][Next]_vars
There == \\A i \\in Programs : at[i] \\notin Missed
Whole == content \\in WholeOnes
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("DiskCache.tla", text), ("DiskCache.cfg", f"SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nCONSTANT Crash = {str(crash).upper()}\n" + "".join(f"INVARIANT {r}\n" for r in names))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "DiskCache.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1]


def main():
    sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), "lq", "diskcache"))
    wrong, fixed = 0, "--fixed" in sys.argv
    for works in (("sets", "reads"), ("sets", "sets", "reads"), ("sets, and rolls back", "reads"), ("deletes, and rolls back", "reads")):
        for crash in (False, True):
            with tempfile.TemporaryDirectory() as folder:
                library = Library(folder, works, fixed)
                table = Table(library, library.store, len(works))
                states, found, dies = search(table, crash)
                assert any(table.request(p)[0] == "end" and not table.places[p][3] for p in range(1, len(table.places)) if works[table.places[p][0]] == "reads")
            there, broken = tlc(table, crash, dies, [r for r in ("There", "Whole") if r not in found])
            if broken or there != states or any(tlc(table, crash, dies, [r])[1] != r for r in found):
                wrong += 1
                print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
            print(f"{'FAILS' if found else 'holds'}  DiskCache{', fixed' if fixed else ''}; {'; '.join(f'program {i + 1} {w}' for i, w in enumerate(works))}{'; one may be killed' if crash else ''}: "
                  + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in ("There", "Whole")) + f" ({states:,} states)")
            for rule, steps in found.items():
                print(f"       {rule}:")
                for step in steps:
                    print(f"         {step}")
            sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
