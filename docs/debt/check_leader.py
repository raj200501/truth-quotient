"""The leader election of the Kubernetes client for Python (`kubernetes.leaderelection`), under TLC: are there ever two leaders?

  python docs/debt/check_leader.py [--all]      needs $TQ_TLA_JAR

Unlike the other checks here, this model was written by hand, after acquire, renew_loop, try_acquire_or_renew and LeaseLock of kubernetes 37.0.3: nothing of the library is run.
Two programs, and time in whole seconds.  A request takes no time, until the first program is cut off from the server, at any moment: then its requests either fail at once, or get no answer.  The second one may start at any time.
Two leaders within one and the same second don't count, only if time goes by with both."""
import os
import re
import subprocess
import sys
import tempfile

MODEL = r"""---- MODULE Leader ----
EXTENDS Integers
CONSTANTS Lease, Renew, Retry, Hangs, End
VARIABLES now, cut, lock, at, leads, seen, seenAt, until, wake, both
vars == <<now, cut, lock, at, leads, seen, seenAt, until, wake, both>>
P == {1, 2}
\* lock: whose it is, and its version, which goes up with every write.  seen: the version that a program saw last, and seenAt when it first did
Init == /\ now = 0 /\ cut = FALSE /\ lock = [who |-> 0, version |-> 0] /\ both = FALSE
        /\ at = [p \in P |-> "sleeps"] /\ leads = [p \in P |-> FALSE] /\ seen = [p \in P |-> -1] /\ seenAt = [p \in P |-> 0] /\ until = [p \in P |-> 0]
        /\ \E later \in 0..Retry : wake = [p \in P |-> IF p = 1 THEN 0 ELSE later]
Cut(p) == p = 1 /\ cut
Sleeps(p) == at' = [at EXCEPT ![p] = "sleeps"] /\ wake' = [wake EXCEPT ![p] = now + Retry]
Wakes(p) == /\ at[p] = "sleeps" /\ wake[p] <= now /\ UNCHANGED <<now, cut, lock, seen, seenAt, wake, both>>
            /\ IF leads[p] /\ until[p] = -1                                      \* it has renewed, and begins a new round
               THEN until' = [until EXCEPT ![p] = now + Renew] /\ at' = [at EXCEPT ![p] = "reads"] /\ UNCHANGED leads
               ELSE IF leads[p] /\ now >= until[p]                                \* it couldn't renew in time
                    THEN leads' = [leads EXCEPT ![p] = FALSE] /\ at' = [at EXCEPT ![p] = "over"] /\ UNCHANGED until
                    ELSE at' = [at EXCEPT ![p] = "reads"] /\ UNCHANGED <<leads, until>>
Fails(p) == /\ at[p] \in {"reads", "writes"} /\ Cut(p) /\ ~Hangs /\ Sleeps(p) /\ UNCHANGED <<now, cut, lock, leads, seen, seenAt, until, both>>
Reads(p) == /\ at[p] = "reads" /\ ~Cut(p) /\ UNCHANGED <<now, cut, lock, leads, until, both>>
            /\ LET new == seen[p] # lock.version
                   since == IF new THEN now ELSE seenAt[p]
               IN /\ seen' = [seen EXCEPT ![p] = lock.version] /\ seenAt' = [seenAt EXCEPT ![p] = since]
                  /\ IF lock.who \notin {0, p} /\ since + Lease > now THEN Sleeps(p) ELSE at' = [at EXCEPT ![p] = "writes"] /\ UNCHANGED wake
Writes(p) == /\ at[p] = "writes" /\ ~Cut(p) /\ UNCHANGED <<now, cut, both>>
             /\ IF seen[p] # lock.version
                THEN Sleeps(p) /\ UNCHANGED <<lock, leads, seen, seenAt, until>>    \* somebody else wrote since
                ELSE /\ lock' = [who |-> p, version |-> lock.version + 1] /\ seen' = [seen EXCEPT ![p] = lock.version + 1] /\ seenAt' = [seenAt EXCEPT ![p] = now]
                     /\ leads' = [leads EXCEPT ![p] = TRUE] /\ until' = [until EXCEPT ![p] = -1]
                     /\ at' = [at EXCEPT ![p] = "sleeps"] /\ wake' = [wake EXCEPT ![p] = IF leads[p] THEN now + Retry ELSE now]
Cuts == ~cut /\ cut' = TRUE /\ UNCHANGED <<now, lock, at, leads, seen, seenAt, until, wake, both>>
Waits(p) == at[p] = "over" \/ (at[p] = "sleeps" /\ wake[p] > now) \/ (at[p] \in {"reads", "writes"} /\ Cut(p) /\ Hangs)
Tick == now < End /\ (\A p \in P : Waits(p)) /\ now' = now + 1 /\ both' = (both \/ (leads[1] /\ leads[2])) /\ UNCHANGED <<cut, lock, at, leads, seen, seenAt, until, wake>>
Next == Cuts \/ Tick \/ \E p \in P : Wakes(p) \/ Fails(p) \/ Reads(p) \/ Writes(p)
Spec == Init /\ [][Next]_vars
One == ~both
Never == ~(now = End /\ leads[2] /\ cut)          \* to see that somebody takes over at all
====
"""


def tlc(lease, renew, retry, hangs, rule):
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "Leader.tla"), "w") as f:
            f.write(MODEL)
        with open(os.path.join(folder, "Leader.cfg"), "w") as f:
            f.write(f"SPECIFICATION Spec\nCONSTANTS Lease = {lease} Renew = {renew} Retry = {retry} Hangs = {str(hangs).upper()} End = {2 * lease + 4 * retry}\nINVARIANT {rule}\n")
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-cp", os.environ["TQ_TLA_JAR"], "tlc2.TLC", "-workers", "2", "-deadlock", "-metadir", folder + "/meta", "Leader.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    steps = [(int(now), cut == "TRUE", leads) for cut, leads, now in re.findall(r"/\\ cut = (\w+)[\s\S]*?/\\ leads = (<<.*?>>)[\s\S]*?/\\ now = (\d+)", run.stdout)]
    if broken and not steps:
        steps = [(int(re.search(r"now = (\d+)", s)[1]), "cut = TRUE" in s, re.search(r"leads = (<<.*?>>)", s)[1]) for s in re.split(r"State \d+: ", run.stdout)[1:]]
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1], steps


def main():
    for (lease, renew, retry), what in (((17, 15, 5), "the library's own example"), ((17, 10, 5), ""), ((16, 15, 4), "")):
        for hangs in (False, True):
            states, broken, steps = tlc(lease, renew, retry, hangs, "One")
            assert tlc(lease, renew, retry, hangs, "Never")[1] == "Never", "nobody ever takes over"
            print(f"{'FAILS' if broken else 'holds'}  lease_duration={lease}, renew_deadline={renew}, retry_period={retry}{' (' + what + ')' if what else ''}, requests {'get no answer' if hangs else 'fail at once'}: One {'fails' if broken else 'holds'}" + ("" if broken else f" ({states:,} states)"))
            last = None
            for now, cut, leads in steps:
                if (cut, leads) != last:
                    who = [str(i + 1) for i, x in enumerate(leads.strip("<>").split(",")) if "TRUE" in x]
                    print(f"         {now:2} s: " + (f"{' and '.join(who)} {'lead' if len(who) > 1 else 'leads'}" if who else "nobody leads") + (", and 1 is cut off" if cut else ""))
                    last = cut, leads
            sys.stdout.flush()
    bad = [(a, b, c) for a in range(2, 9) for b in range(1, a) for c in range(1, b) if b > 1.2 * c and tlc(a, b, c, False, "One")[1]] if "--all" in sys.argv else None
    if bad is not None:
        print(f"Of the settings up to 8 seconds that the library accepts, if requests fail at once, One fails for {len(bad)} of {sum(b > 1.2 * c for a in range(2, 9) for b in range(1, a) for c in range(1, b))} (lease_duration, renew_deadline, retry_period): {bad}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
