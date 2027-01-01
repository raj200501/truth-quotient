"""Data types that are copied to several machines (CRDTs), from two libraries on PyPI, under TLC.

  python docs/debt/check_crdts.py FOLDER [NAME ..] [--copies 2]      needs $TQ_TLA_JAR

FOLDER has the packages py3crdt (python3-crdt), crdts and packify, unpacked.

Each copy is an object of the library's own class.  What an operation, a message and a merge do to it is found by running the library, for
every state that comes up, and TLC gets that as a table.  Written by hand are only how each class is used, and what its content should be.
Every operation happens at most once, on any copy, at any time; a message may come late, more than once, and in any order.

  Works     nothing raises an exception
  Agree     copies that have had the same operations show the same
  Meaning   and it is what these operations say: a counter has all of them; an element is there if an add of it is not undone by a remove"""
import argparse
import collections
import copy
import datetime
import itertools
import os
import re
import subprocess
import sys
import tempfile

ADDS = (("add", 0), ("add", 0), ("remove", 0))
COUNTS = (("inc", 1), ("inc", 1), ("dec", -1))


class Old:
    """py3crdt: the whole object is sent, and merged"""
    def __init__(self, name, ops, meaning):
        module = __import__("py3crdt." + name.lower().removesuffix("elementset"), fromlist=["x"])
        self.kind, self.ops, self.meaning, self.module = getattr(module, name), ops, meaning, module
        self.counts = meaning == "count"

    def new(self, r, copies):
        x = self.kind(f"copy{r}")
        for other in range(copies) if self.counts else ():
            x.add_new_node(f"copy{other}")
        return x

    def do(self, x, r, n):
        what, item = self.ops[n]
        if hasattr(self.module, "datetime"):   # each operation has a time of its own, which needn't be the order in which they happen
            self.module.datetime = type("Clock", (), {"now": staticmethod(lambda: datetime.datetime(2027, 1, 1, 0, 0, n))})
        if self.counts:
            getattr(x, what)(f"copy{r}")
        elif self.kind.__name__ == "ORSet" and what == "add":
            x.add(item, f"tag{n}")
        else:
            getattr(x, what)(item)
        return x

    def take(self, x, message):
        x.merge(message)

    sync = take

    def view(self, x):
        return x.query() if self.counts else int(bool(x.query(0)))


class New:
    """crdts: every operation gives an update, which is sent, and a copy can send its history"""
    def __init__(self, name, ops, meaning):
        import crdts
        self.crdts, self.kind, self.ops, self.meaning = crdts, getattr(crdts, name), ops, meaning

    def new(self, r, copies):
        clock = self.crdts.ScalarClock(uuid=b"clock-of-all-1234")
        return self.kind(name="x", clock=clock) if "Register" in self.kind.__name__ else self.kind(clock=clock)

    def do(self, x, r, n):
        what, item = self.ops[n]
        if what in ("inc", "dec"):
            return getattr(x, {"inc": "increase", "dec": "decrease"}[what])(*([f"copy{r}".encode()] if self.kind.__name__ == "CounterSet" else []))
        if what == "write":
            return x.write(item, *([r] if self.kind.__name__ == "LWWRegister" else []))
        if what in ("set", "unset"):
            return getattr(x, what)("key", *([item] if what == "set" else []), *([r] if self.kind.__name__ == "LWWMap" else []))
        if what == "append":
            return x.append(item, r)
        if what == "cut":
            return x.remove(0, *([r] if self.kind.__name__ == "FIArray" else []))
        return getattr(x, {"add": "observe", "remove": "remove"}[what] if self.kind.__name__ != "GSet" else "add")(item)

    def take(self, x, message):
        x.update(message)

    def sync(self, x, other):
        for update in other.history():
            x.update(copy.deepcopy(update))

    def view(self, x):
        got = x.read()
        return got if self.meaning == "count" else int(0 in got) if self.meaning else repr(sorted(got) if isinstance(got, set) else got)


WRITES = (("write", "a"), ("write", "b"), ("write", "c"))
MAP = (("set", "a"), ("set", "b"), ("unset", 0))
LIST = (("append", "a"), ("append", "b"), ("cut", 0))
# careful: a copy removes only what it shows; messages: no copy sends its history; heard: only a copy that has had something does
KINDS = {"py3crdt GCounter": (Old, (("inc", 1),) * 3, "count"), "py3crdt PNCounter": (Old, COUNTS, "count"), "py3crdt GSet": (Old, (("add", 0), ("add", 0)), "add wins"),
         "py3crdt TwoPSet": (Old, ADDS, "remove wins"), "py3crdt LWWElementSet": (Old, ADDS, "last"), "py3crdt ORSet": (Old, ADDS, "add wins"),
         "py3crdt ORSet, careful": (Old, ADDS, "add wins"), "crdts GSet": (New, (("add", 0), ("add", 0)), "add wins"), "crdts CounterSet": (New, COUNTS, "count"),
         "crdts PNCounter": (New, COUNTS, None), "crdts ORSet": (New, ADDS, None), "crdts LWWRegister": (New, WRITES, None), "crdts LWWRegister, heard": (New, WRITES, None),
         "crdts MVRegister": (New, WRITES, None), "crdts LWWMap": (New, MAP, None), "crdts LWWMap, careful": (New, MAP, None), "crdts MVMap": (New, MAP, None),
         "crdts MVMap, careful": (New, MAP, None), "crdts MVMap, careful, messages": (New, MAP, None), "crdts RGArray, careful": (New, LIST, None), "crdts FIArray, careful": (New, LIST, None)}


def canon(x):
    """All that an object holds, in words"""
    if isinstance(x, (set, frozenset)):
        return "{" + ", ".join(sorted(map(canon, x))) + "}"
    if isinstance(x, dict):
        return "{" + ", ".join(sorted(f"{canon(k)}: {canon(v)}" for k, v in x.items())) + "}"
    if isinstance(x, (list, tuple)):
        return type(x).__name__ + "(" + ", ".join(map(canon, x)) + ")"
    if hasattr(x, "__dict__") and not callable(x):
        return type(x).__name__ + canon(vars(x))
    return repr(x)


class Table:
    def __init__(self, library, copies, flags=()):
        self.flags = flags
        self.library, self.copies, self.things, self.ids, self.views, self.errors = library, copies, [None], {}, [0], {}
        self.does, self.takes, self.syncs = {}, {}, {}
        self.start = [self.number(library.new(r, copies)) for r in range(copies)]

    def number(self, x):
        key = canon(x)
        if key not in self.ids:
            self.ids[key] = len(self.things)
            self.things.append(x)
        return self.ids[key]

    def run(self, memory, key, state, action):
        """0 stands for a copy that an exception has stopped"""
        if key not in memory:
            x = copy.deepcopy(self.things[state])
            try:
                message = action(x)
                self.library.view(copy.deepcopy(x))
                memory[key] = (self.number(x), self.number(copy.deepcopy(message)) if message is not None else 0)
            except Exception as error:
                self.errors[key] = f"{type(error).__name__}: {error}"
                memory[key] = (0, 0)
        return memory[key]

    def do(self, n, r, state):
        """-1 stands for an operation that isn't done there"""
        if "careful" in self.flags and self.library.ops[n][0] in ("remove", "unset", "cut") and self.view(state) in (0, "{}", "()"):
            self.does[n, r, state] = (-1, 0)
        return self.run(self.does, (n, r, state), state, lambda x: self.library.do(x, r, n))

    def take(self, message, state):
        return self.run(self.takes, (message, state), state, lambda x: self.library.take(x, copy.deepcopy(self.things[message])) and None)[0]

    def sync(self, other, state):
        return self.run(self.syncs, (other, state), state, lambda x: self.library.sync(x, copy.deepcopy(self.things[other])) and None)[0]

    def view(self, state):
        return self.library.view(copy.deepcopy(self.things[state]))


def meant(library, seen, before):
    """What the operations in `seen` say; `before` has those that each operation's copy had had"""
    ops, how = library.ops, library.meaning
    if how == "count":
        return sum(ops[n][1] for n in seen)
    adds, removes = [n for n in seen if ops[n][0] == "add"], [n for n in seen if ops[n][0] == "remove"]
    if how == "remove wins":
        return int(bool(adds) and not removes)
    if how == "last":
        return int(bool(adds) and max(adds) > max(removes, default=-1))
    return int(any(all(a not in before[r] for r in removes) for a in adds))


RULES = ("Works", "Agree", "Meaning")


def search(table):
    """(states, {rule: the shortest steps to where it fails})"""
    copies, library = range(table.copies), table.library
    nothing = frozenset()
    first = (tuple(table.start), (nothing,) * table.copies, nothing, (None,) * len(library.ops), (None,) * len(library.ops))
    come, todo, found = {first: None}, collections.deque([first]), {}
    put = lambda t, i, x: (*t[:i], x, *t[i + 1:])   # noqa: E731
    views = {}
    while todo:
        s = todo.popleft()
        at, seen, sent, before, who = s
        broken = []
        live = [r for r in copies if at[r]]
        shows = {r: views.setdefault(at[r], table.view(at[r])) if at[r] not in views else views[at[r]] for r in live}
        if len(live) < table.copies:
            broken.append("Works")
        if any(seen[a] == seen[b] and shows[a] != shows[b] for a, b in itertools.combinations(live, 2)):
            broken.append("Agree")
        if library.meaning and any(shows[r] != meant(library, seen[r], before) for r in live):
            broken.append("Meaning")
        for rule in broken:
            if rule not in found:
                steps, t = [], s
                while come[t]:
                    steps.append(come[t][1])
                    t = come[t][0]
                found[rule] = steps[::-1]
        if "Works" in broken:
            continue
        for r in copies:
            new = []
            for n in range(len(library.ops)):
                if before[n] is None:
                    state, message = table.do(n, r, at[r])
                    if state < 0:
                        continue
                    now = put(who, n, r)
                    has = seen[r] | {n} if isinstance(library, Old) else frozenset(m for m, w in enumerate(now) if w == r) if library.meaning == "count" else frozenset({n})
                    new.append((("do", r, n), (put(at, r, state), put(seen, r, seen[r] | {n}), sent | {(message, has)} if message else sent, put(before, n, seen[r]), now)))
            for message, has in sent:
                new.append((("take", r, message), (put(at, r, table.take(message, at[r])), put(seen, r, seen[r] | has), sent, before, who)))
            for o in copies:
                if o != r and "messages" not in table.flags and ("heard" not in table.flags or seen[o]):
                    new.append((("sync", r, o), (put(at, r, table.sync(at[o], at[r])), put(seen, r, seen[r] | seen[o]), sent, before, who)))
            for step, t in new:
                if t not in come:
                    come[t] = (s, step)
                    todo.append(t)
    return len(come), found


def module(table):
    library, ops = table.library, table.library.ops
    size = len(table.things)
    shown = {}
    views = []
    for state in range(1, size):
        try:
            v = table.view(state)
        except Exception:   # a message, and not a copy
            v = 0
        views.append(v if library.meaning else shown.setdefault(v, len(shown) + 1))
    pairs = lambda memory: " @@ ".join(f"<<{', '.join(str(k + 1 if i < len(key) - 1 and len(key) == 3 else k) for i, k in enumerate(key))}>> :> <<{new}, {m}>>" for key, (new, m) in sorted(memory.items())) or "<<>>"   # noqa: E731
    by = lambda name, memory: f"{name}(k) == <<0, 0>>" if not memory else "\n".join(   # noqa: E731
        f"{name}{first} == " + pairs({k: v for k, v in memory.items() if k[0] == first}) for first in sorted({k[0] for k in memory})) + \
        f"\n{name}(k) == CASE " + " [] ".join(f"k[1] = {first + (len(next(iter(memory))) == 3)} -> {name}{first}[k]" for first in sorted({k[0] for k in memory}))
    adds, removes = [{n + 1 for n, o in enumerate(ops) if o[0] == what} for what in ("add", "remove")]
    words = lambda s: "{" + ", ".join(map(str, sorted(s))) + "}"   # noqa: E731
    meaning = {None: "TRUE", "count": "View[at[r]] = Sum(seen[r])", "remove wins": "(View[at[r]] = 1) <=> (seen[r] \\cap Adds # {} /\\ seen[r] \\cap Removes = {})",
               "last": "(View[at[r]] = 1) <=> \\E a \\in seen[r] \\cap Adds : \\A m \\in seen[r] \\cap Removes : a > m",
               "add wins": "(View[at[r]] = 1) <=> \\E a \\in seen[r] \\cap Adds : \\A m \\in seen[r] \\cap Removes : a \\notin before[m]"}[library.meaning]
    has = "seen'[r]" if isinstance(library, Old) else "{m \\in Ops : who'[m] = r}" if library.meaning == "count" else "{n}"
    let = "FALSE" if "messages" in table.flags else "seen[o] # {}" if "heard" in table.flags else "TRUE"
    return f"""---- MODULE Copies ----
(* Written by check_crdts.py: DoT, TakeT, SyncT and View are what the library's own code does. *)
EXTENDS Integers, FiniteSets, TLC
Copies == 1..{table.copies}
Ops == 1..{len(ops)}
Adds == {words(adds)}
Removes == {words(removes)}
Weight == <<{', '.join(str(o[1]) if library.meaning == 'count' else '0' for o in ops)}>>
View == <<{', '.join(map(str, views))}>>
{by('DoT', table.does)}
{by('TakeT', table.takes)}
{by('SyncT', table.syncs)}
RECURSIVE Sum(_)
Sum(S) == IF S = {{}} THEN 0 ELSE LET n == CHOOSE n \\in S : TRUE IN Weight[n] + Sum(S \\ {{n}})
Not == {{0}}   \\* an operation that hasn't happened

VARIABLES at, seen, sent, before, who
vars == <<at, seen, sent, before, who>>
Init == at = <<{', '.join(map(str, table.start))}>> /\\ seen = [r \\in Copies |-> {{}}] /\\ sent = {{}} /\\ before = [n \\in Ops |-> Not] /\\ who = [n \\in Ops |-> 0]
Do(r, n) == /\\ before[n] = Not /\\ before' = [before EXCEPT ![n] = seen[r]] /\\ who' = [who EXCEPT ![n] = r]
            /\\ LET got == DoT(<<n, r, at[r]>>) IN
                 /\\ got[1] # -1 /\\ at' = [at EXCEPT ![r] = got[1]] /\\ seen' = [seen EXCEPT ![r] = @ \\union {{n}}]
                 /\\ sent' = IF got[2] = 0 THEN sent ELSE sent \\union {{<<got[2], {has}>>}}
Take(r, m) == at' = [at EXCEPT ![r] = TakeT(<<m[1], at[r]>>)[1]] /\\ seen' = [seen EXCEPT ![r] = @ \\union m[2]] /\\ UNCHANGED <<sent, before, who>>
Sync(r, o) == {let} /\\ at' = [at EXCEPT ![r] = SyncT(<<at[o], at[r]>>)[1]] /\\ seen' = [seen EXCEPT ![r] = @ \\union seen[o]] /\\ UNCHANGED <<sent, before, who>>
Next == /\\ \\A r \\in Copies : at[r] # 0
        /\\ \\E r \\in Copies : (\\E n \\in Ops : Do(r, n)) \\/ (\\E m \\in sent : Take(r, m)) \\/ \\E o \\in Copies \\ {{r}} : Sync(r, o)
Spec == Init /\\ [][Next]_vars

Live == {{r \\in Copies : at[r] # 0}}
Works == Live = Copies
Agree == \\A r, o \\in Live : seen[r] = seen[o] => View[at[r]] = View[at[o]]
Meaning == \\A r \\in Live : {meaning}
====
"""


def tlc(jar, text, rules):
    config = "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\n" + "".join(f"INVARIANT {r}\n" for r in rules)
    with tempfile.TemporaryDirectory() as folder:
        for name, content in (("Copies.tla", text), ("Copies.cfg", config)):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as handle:
                handle.write(content)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-Xmx3g", f"-Djava.io.tmpdir={folder}", "-cp", os.path.abspath(jar), "tlc2.TLC", "-workers", "2", "Copies.tla"],
                             cwd=folder, capture_output=True, text=True, timeout=900)
    states = int((re.findall(r"([\d,]+) distinct states found", run.stdout) or ["0"])[-1].replace(",", ""))
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:] + run.stderr[-300:])
    return states, broken and broken[1]


def replay(table, steps):
    """The steps once more, on the library's objects themselves and with no table: [what each copy shows]"""
    library, xs = table.library, [table.library.new(r, table.copies) for r in range(table.copies)]
    out = []
    for what, r, n in steps:
        try:
            if what == "do":
                library.do(xs[r], r, n)
            elif what == "take":
                library.take(xs[r], copy.deepcopy(table.things[n]))
            else:
                library.sync(xs[r], copy.deepcopy(xs[n]))
            shows = repr(library.view(copy.deepcopy(xs[r])))
        except Exception as error:
            shows = f"{type(error).__name__}: {error}"
        words = {"do": lambda: " ".join(map(str, library.ops[n])), "take": lambda: "gets a message", "sync": lambda: f"gets all from copy {n + 1}"}[what]()
        out.append(f"copy {r + 1}: {words}, and then shows {shows}")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("name", nargs="*", help="such as 'crdts LWWMap, careful'")
    parser.add_argument("--copies", type=int, default=2)
    args = parser.parse_args()
    for package in ("python3-crdt", "crdts", "packify"):
        sys.path.insert(0, os.path.join(os.path.abspath(args.folder), package))
    wrong = 0
    for name in args.name or KINDS:
        how, ops, meaning = KINDS[name]
        flags = name.split(", ")[1:]
        library = how(name.split(", ")[0].split()[1], ops, meaning)
        try:
            table = Table(library, args.copies, flags)
        except Exception as error:
            print(f"FAILS  {name}: one can't be made, {type(error).__name__}: {error}")
            continue
        states, found = search(table)
        rules = [r for r in RULES if r not in found and (r != "Meaning" or meaning)]
        text = module(table)
        if "Works" not in found:   # TLC on the rules that hold, and then on each that doesn't
            there, broken = tlc(os.environ["TQ_TLA_JAR"], text, rules)
            wrong += broken is not None or there != states
            if broken or there != states:
                print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        for rule in found:
            if tlc(os.environ["TQ_TLA_JAR"], text, [rule])[1] != rule:
                wrong += 1
                print(f"TLC DOESN'T FIND THAT {rule} FAILS")
        print(f"{'FAILS' if found else 'holds':<6} {name}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in RULES if r in found or r in rules) + f" ({states:,} states)")
        for rule, steps in found.items():
            print(f"       {rule}:")
            for line in replay(table, steps):
                print(f"         {line}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
