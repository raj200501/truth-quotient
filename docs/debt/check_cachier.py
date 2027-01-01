"""cachier (from PyPI), with its cache in a file, used by two programs, under TLC: is a result marked as being calculated for ever, or lost?

  python docs/debt/check_cachier.py FOLDER [--fixed]      needs $TQ_TLA_JAR

FOLDER has cachier and what it needs (in cache_needs), unpacked (in lq/).  Two programs call one function with an argument of their own each, by the library's own code.  It reads the whole file under a lock, and writes the whole file under a lock: these are the steps.
Every order of them is tried, and TLC gets them as a table; it has to find as many states as the search here.  The rules:
  Free    when both have ended, or were killed, nothing is marked as being calculated: whoever asks for that waits without end
  Stored  when both have ended and none was killed, both results are there
With --fixed a program changes only its own entry, in one step."""
import collections
import os
import pickle
import re
import subprocess
import sys
import tempfile
import threading
import types

from check_queues import Table

ME = threading.local()


class File:
    raw = types.SimpleNamespace(flushall=lambda: None)
    at = b""

    def content(self):
        return self.at

    def put(self, content, due=False):
        self.at = content

    def do(self, request):
        kind, *what = request
        if kind == "reads":
            return self.at
        if kind == "writes":
            self.at, = what
        else:
            entries = pickle.loads(self.at) if self.at else {}
            entries.update(pickle.loads(what[0]))
            self.at = pickle.dumps(dict(sorted(entries.items())))
        return None


class Cachier:
    def __init__(self, fixed):
        import cachier.cores.pickle as module
        from cachier import cachier
        from cachier.config import CacheEntry
        self.cachier, self.folder = cachier, tempfile.mkdtemp()
        module.datetime = types.SimpleNamespace(now=lambda: 0)

        def load(core):
            entries = pickle.loads(ME.worker.ask("reads") or pickle.dumps({}))
            core._cache_used_fpath = str(core.cache_fpath)
            return {k: CacheEntry(value=v, time=0, stale=False, _processing=p, _completed=c) for k, (v, p, c) in entries.items()}

        def save(core, cache, separate_file_key=None, hash_str=None):
            entries = {k: (e.value, e._processing, e._completed) for k, e in sorted(cache.items())}
            if fixed:
                ME.worker.ask("changes", pickle.dumps({k: v for k, v in entries.items() if k == str(ME.worker.me + 1)}))
            else:
                ME.worker.ask("writes", pickle.dumps(entries))
            core._cache_dict, core._cache_used_fpath = cache, str(core.cache_fpath)
        module._PickleCore._load_cache_dict, module._PickleCore._save_cache = load, save
        module._PickleCore.wait_on_entry_calc = lambda core, key: ME.worker.ask("waits")

    def fill(self, raw):
        pass

    def work(self, worker):
        ME.worker = worker

        @self.cachier(cache_dir=self.folder, hash_func=lambda args, kwds: str(kwds["x"]))
        def double(x):
            worker.ask("work")
            return x * 2
        assert double(worker.me + 1) == 2 * (worker.me + 1)


def rules(table, content, at, out):
    entries = pickle.loads(table.contents[content]) if table.contents[content] else {}
    over = all(i in out or table.request(at[i])[0] == "end" for i in (0, 1))
    return {"Free": not over or not any(p for _, p, _ in entries.values()), "Stored": not over or bool(out) or sum(c for _, _, c in entries.values()) == 2}


def search(table, crash):
    first = (table.content, tuple(table.start), frozenset())
    come, todo, found = {first: None}, collections.deque([first]), {}
    while todo:
        s = content, at, out = todo.popleft()
        for rule, holds in rules(table, content, at, out).items():
            if not holds and rule not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[rule] = steps[::-1]
        for i in {0, 1} - out:
            request = table.request(at[i])
            if request[0] == "end":
                continue
            assert request[0] in ("reads", "writes", "changes", "work"), request
            if crash and not out:
                todo_crash = (content, at, out | {i})
                if todo_crash not in come:
                    come[todo_crash] = s, f"program {i + 1} is killed"
                    todo.append(todo_crash)
            after, answer = (content, table.say(None)) if request[0] == "work" else table.do(content, at[i])
            entries = {k: "calculating" if p else "done" for k, (_, p, _) in pickle.loads(request[1]).items()} if len(request) > 1 else ""
            t = (after, (*at[:i], table.go(at[i], answer), *at[i + 1:]), out)
            if t not in come:
                come[t] = s, f"program {i + 1} " + ("calculates" if request[0] == "work" else f"{request[0]} the file{f': {entries}' if entries else ''}")
                todo.append(t)
    return len(come), found


def tlc(table, crash, names):
    contents, places = range(1, len(table.contents)), range(1, len(table.places))
    does, none = {}, table.say(None)
    for (c, request), (after, answer) in table.does.items():
        for p in places:
            if table.request(p) == request and (p, answer) in table.goes:
                does[c, p] = after, table.goes[p, answer]
    entry = lambda c: list(pickle.loads(table.contents[c]).values()) if table.contents[c] else []   # noqa: E731
    row = lambda d: " @@ ".join(f"<<{k[0]}, {k[1]}>> :> <<{v[0]}, {v[1]}>>" for k, v in sorted(d.items()))   # noqa: E731
    work = [(p, table.goes[p, none]) for p in places if table.request(p)[0] == "work" and (p, none) in table.goes]
    text = f"""---- MODULE Cachier ----
(* Written by check_cachier.py: Does[content, place] is the content after the step, and where the program is then. *)
EXTENDS Integers, TLC
CONSTANT Crash
Does == {row(does)}
Work == {' @@ '.join(f'{p} :> {q}' for p, q in work)}
End == {{{', '.join(str(p) for p in places if table.request(p)[0] == 'end')}}}
Marked == {{{', '.join(str(c) for c in contents if any(p for _, p, _ in entry(c)))}}}
Both == {{{', '.join(str(c) for c in contents if sum(d for _, _, d in entry(c)) == 2)}}}
VARIABLES content, at, out
vars == <<content, at, out>>
Init == content = {table.content} /\\ at = <<{', '.join(map(str, table.start))}>> /\\ out = {{}}
Step(i) == /\\ i \\notin out /\\ UNCHANGED out
           /\\ IF at[i] \\in DOMAIN Work THEN at' = [at EXCEPT ![i] = Work[at[i]]] /\\ UNCHANGED content
              ELSE /\\ <<content, at[i]>> \\in DOMAIN Does
                   /\\ content' = Does[content, at[i]][1] /\\ at' = [at EXCEPT ![i] = Does[content, at[i]][2]]
Killed(i) == Crash /\\ out = {{}} /\\ at[i] \\notin End /\\ out' = {{i}} /\\ UNCHANGED <<content, at>>
Next == \\E i \\in 1..2 : Step(i) \\/ Killed(i)
Spec == Init /\\ [][Next]_vars
Over == \\A i \\in 1..2 : i \\in out \\/ at[i] \\in End
Free == Over => content \\notin Marked
Stored == Over /\\ out = {{}} => content \\in Both
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Cachier.tla", text), ("Cachier.cfg", f"SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nCONSTANT Crash = {str(crash).upper()}\n" + "".join(f"INVARIANT {r}\n" for r in names))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Cachier.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1]


def main():
    for package in ("cachier", "cache_needs"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), "lq", package))
    wrong, fixed = 0, "--fixed" in sys.argv
    library = Cachier(fixed)
    for crash in (False, True):
        table = Table(library, File())
        states, found = search(table, crash)
        there, broken = tlc(table, crash, [r for r in ("Free", "Stored") if r not in found])
        if broken or there != states or any(tlc(table, crash, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        print(f"{'FAILS' if found else 'holds'}  cachier{', fixed' if fixed else ''}, {'one may be killed' if crash else 'nothing fails'}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in ("Free", "Stored")) + f" ({states:,} states)")
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in steps:
                print(f"         {step}")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
