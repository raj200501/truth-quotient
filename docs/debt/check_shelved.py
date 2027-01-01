"""shelved-cache (from PyPI) under TLC: does a program read what was kept last, after it was started again?

  python docs/debt/check_shelved.py FOLDER [--fixed]      needs $TQ_TLA_JAR

FOLDER has shelved-cache and cachetools (in cache_needs), unpacked (in lq/).  One key is kept up to twice, thrown out as a full cache does, and the program is started again up to twice, in every order.  It is the library's own code, with a real file; only hash(), which Python makes
anew for texts in each run, is given: in each run it is larger or smaller than in all before.  The rule:
  Latest  what the cache has for the key is what was kept last, or nothing if that was thrown out
With --fixed the name of the key in the file is made from its text, and so is the same in each run."""
import collections
import os
import re
import subprocess
import sys
import tempfile


def main():
    for package in ("shelved-cache", "cache_needs"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), "lq", package))
    import logging
    import shelved_cache.persistent_cache as module
    from cachetools import LRUCache
    logging.disable(logging.CRITICAL)
    fixed, now = "--fixed" in sys.argv, [500]
    module.hash = lambda key: 500 if fixed else now[0]

    def read(history):
        """What the cache has for the key after all this"""
        with tempfile.TemporaryDirectory() as folder:
            def begin():
                return module.PersistentCache(LRUCache, os.path.join(folder, "cache"), maxsize=10)
            now[0], runs, kept = 500, 0, 0
            cache = begin()
            for step in history:
                if step == "keep":
                    kept += 1
                    cache["key"] = kept
                elif step == "throw out":
                    assert "key" in cache   # the file is read at the first use
                    del cache.wrapped["key"]   # so cachetools does it, which then calls the library
                else:
                    cache.close()
                    runs += 1
                    now[0] = 500 + runs if step == "start again, larger" else 500 - runs
                    cache = begin()
            got = cache["key"] if "key" in cache else 0
            cache.close()
            return got

    nodes, table, todo, found = {(): 0}, collections.defaultdict(list), collections.deque([((), 0)]), None
    while todo:
        history, latest = todo.popleft()
        steps = ["keep"] if history.count("keep") < 2 else []
        steps += ["throw out"] if nodes[history] else []
        steps += ["start again, larger", "start again, smaller"] if sum(s.startswith("start") for s in history) < 2 else []
        for step in steps:
            if step == "start again, smaller" and fixed:
                continue
            after = (*history, step)
            nodes[after] = read(after)
            new = history.count("keep") + 1 if step == "keep" else 0 if step == "throw out" else latest
            if nodes[after] != new and not found:
                found = (*after, f"the cache has {nodes[after] or 'nothing'}, and should have {new or 'nothing'}")
            table[history].append((step, after))
            todo.append((after, new))
    number = {h: i + 1 for i, h in enumerate(nodes)}
    text = f"""---- MODULE Shelved ----
(* Written by check_shelved.py: what the library can do at each place, and what it then reads. *)
EXTENDS Integers
Step == <<{', '.join('{' + ', '.join(f'<<"{s.split()[0]}", {number[t]}>>' for s, t in table.get(h, [])) + '}' for h in nodes)}>>
Read == <<{', '.join(str(r) for r in nodes.values())}>>
VARIABLES at, kept, latest
vars == <<at, kept, latest>>
Init == at = 1 /\\ kept = 0 /\\ latest = 0
Next == \\E s \\in Step[at] : /\\ at' = s[2] /\\ kept' = (IF s[1] = "keep" THEN kept + 1 ELSE kept)
                            /\\ latest' = (CASE s[1] = "keep" -> kept + 1 [] s[1] = "throw" -> 0 [] OTHER -> latest)
Spec == Init /\\ [][Next]_vars
Latest == Read[at] = latest
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Shelved.tla", text), ("Shelved.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\nINVARIANT Latest\n")):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "1", "Shelved.tla"], cwd=folder, capture_output=True, text=True)
    broken = "Invariant Latest is violated" in run.stdout
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    states = int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", ""))
    wrong = broken != bool(found) or not broken and states != len(nodes)
    if wrong:
        print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {states} and {len(nodes)} states")
    print(f"{'FAILS' if found else 'holds'}  shelved-cache{', fixed' if fixed else ''}: Latest {'fails' if found else 'holds'} ({len(nodes):,} states)")
    for step in found or ():
        print(f"         {step}")
    return wrong


if __name__ == "__main__":
    sys.exit(main())
