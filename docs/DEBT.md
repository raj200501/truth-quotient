# tq debt: clean up old code, and change only what is proved

Keeping the lights on includes code that nobody dares to touch: loops over indexes from a port, flags that were rolled out years
ago, the same helper pasted twice. Each cleanup is small, and each could break something. `tq debt` makes the cleanup and
writes it to the file only if [Rattle](https://github.com/anthropics/rattle) proves that the function still returns the same for every input it covers.

It works in two ways. In **any function**, it tidies the control flow, by editing only the lines concerned. In **small functions of plain
values**, it also rewrites loops, flags and copies. It is a research prototype: the second kind is rare in real code ([below](#what-it-covers)).

```sh
python -m tq debt src/                            # files or folders
python -m tq debt orders.py                       # find old habits, rewrite, check, prove, print the diff
python -m tq debt orders.py --write               # and change the file, for the functions that are proved
python -m tq debt old.py --against new.py         # judge a rewrite that a person or an agent made
python -m tq debt old/ --against new/             # the same for two folders, such as two releases
```

`--against` sets a changed docstring or type hint aside, and then lists it under `assumes`; if the same file reads docstrings or hints of functions, it does not prove such a change. When it can't prove a rewrite, it says where the two versions part.
Then it also runs both on up to a few thousand small inputs, and shows one on which they differ: `average([]): before 0, after ZeroDivisionError`. If it finds none it says so, and that is no proof.
It does this only for functions that are made of plain values, their harmless methods and a few builtins, so nothing that could touch a file, the network or another module is run.
It runs in a process of its own, with those builtins only, at most 5 seconds and (on Linux and macOS) limited memory. If something got through all the same, that process ends at the first file, import, process or socket that it asks for.
A parameter gets values of its type hint in either version, if that is `int`, `bool`, `str`, `bytes`, `float`, a `list` of them, or one of these or `None`. Any other gets values of several types, and dicts with the keys that the code mentions. The function may never be called so, and then the input is a hint for
the reader and the verdict stays `not proved`; it says on how many of the inputs they differ, though a rare one can be the one that matters.
A method is tried in the same way if it only reads and sets attributes of `self` that hold plain values; what they hold is always a guess. One that calls another method isn't tried.
A proof that rests on a guessed type is tried as well: if another type breaks it, the first of the `assumes` lines is a call that does, as `no call is like this one, where they do differ: has_stock(''): before True, after TypeError`.
It reads modern spellings as the old ones: `super()`, f-strings for `.format(..)` and `%`, `{..}` for `set([..])` and `dict(..)`, `OSError` for `IOError`, `open(f)` for `open(f, "r")`, `return v` for `x = v; return x`, `f()` for `x = f()` if nothing reads x, `[*a, b]` for `a + [b]`, `contextlib.suppress(E)` for `except E: pass`, `assertEqual` for `assertEquals`, `return any(..)` and `return all(..)` for the loops that they stand for, `yield from`. Where that has a condition,
`assumes` gives it: read those lines, as the proof doesn't cover them.
For `"x" + a` as `f"x{a}"` it gives no proof, but says which values must be plain texts: flynt broke web.py so.
Of 2,981 functions that Ruff's safe fixes changed it proved 2,571, and one that it refused was a fix that is wrong ([more](debt/real.md#changes-that-ruff-made)).
Between releases of ten packages it proved 34 functions that people had rearranged ([the numbers](debt/real.md#changes-that-people-made)).

## On real code

We ran it on 11 published Python packages, tests and examples in them included, and let it write ([the numbers](debt/real.md)). It
changed 602 functions in 160 files, each proved, in 5½ minutes. In the ten packages whose tests we could run, every one of about 12,500 tests had the same outcome
before and after. The changes are small. Most, 512, drop an `else` or `elif` after a branch that has already returned, raised or left the loop:

```diff
         if is_header:
             return make_header_line(True, colwidths, colaligns) + "\n" + data_line
-        else:
-            return data_line
+        return data_line
```

That one is a matter of taste; `--skip "else after"` leaves it alone, and the same goes for the others by a word of their name. Next are 185 needless
`pass` statements, 169 of them in one package, and 69 nested ifs. All 602 changes are of control flow: none of these packages had a function that the second kind could rewrite.

On 12 older packages, from 2014 to 2021, it changed 1,087 functions, each proved, and none of the 7,235 test outcomes that we compared changed.
In a copy of Python's own standard library it changed 806 functions, each proved, and Python's 42,206 tests came out as before; 655 of the 806 ran in them.
In SQLAlchemy it was 969 functions, in 2¼ minutes, with the same outcome of 21,923 tests. In Django 4.2 it was 505 functions in 1½ minutes, with the same outcome of its 16,338 tests; 368 of the 505 ran in them.

It also left alone what looks dead but isn't. Nine methods of `pycparser` end like this, where removing the last line would make them return
nothing instead of an empty iterator:

```python
    def __iter__(self):
        return
        yield
```

## On a demo

On [`legacy_orders.py`](debt/legacy_orders.py), which we wrote for the demo, it cleans and proves 8 of 9 functions in about two
minutes ([its whole output](debt/output.txt), from a copy
outside this repository: in here the two flags stay, since the tests mention them). For example:

```diff
 def contains_code(codes, code):
     # copied from has_sku in 2019
-    hit = False
-    k = 0
-    while k < len(codes):
-        if codes[k] == code:
-            hit = True
-        k += 1
-    return hit
+    return has_sku(codes, code)
```

A wrong rewrite gets an input on which it differs:

```
different    first_over: first_over([-1, 0], -1): before 0, after -1
```

## Distributed code: do all replicas end up the same?

`tq debt` looks at functions that run on their own.  `tq converge` looks at the rule by which the copies of some data on
several machines decide between two updates, such as "the last write wins".  It uses TLA+ and Rattle as well, and no Lean.

```
tq converge docs/debt/replicas.py newest newest_no_tie_break
tq converge kombu/clocks.py timetuple.__lt__ --parts clock:int,timestamp:float,id:str
```

1. TLC runs two replicas on every choice of three small updates.  Each may arrive late, twice, in any order, or through the
   other replica.  If both can have had the same updates and hold different values, it shows the steps, and they are run again with
   the Python function itself.  A method such as `__lt__` is read from the library's own file.
   In `--parts`, `int?` is an int or None.  `--given 'version is not None or not inclusive'` says what holds for every update that there can be; it is taken as it is, and not checked.
   What the method asks of its own class, such as `self._key()` or `self._cmp(other) < 0`, is read along with it, if that only compares and returns.  With many parts, TLC tries some of the updates, and says how many.
2. If not, Rattle proves for every int the laws that make it so.  For a merge: the order, the grouping and repeats make no
   difference.  For "does this one win": two different updates never beat each other, one always wins, and there is no circle of three.
   That these laws are enough for any number of replicas and updates is a known fact, which is not itself proved here.

**Found in kombu**, the messaging library under Celery (4.6.11 and 5.2.4): `timetuple.__lt__` compares logical clocks, and falls back
to timestamps if one of two events has none.  So the events (clock 1, time 3), (clock 2, time 1) and (no clock, time 2) come before
each other in a circle, and in 5.2.4 `sorted` gives three different orders of them, by the order in which they arrived.  It takes events with and
without a clock in one list; whether that happens in practice depends on who sends them, and wasn't looked at.

[replicas.py](debt/replicas.py) has seven such rules, right ones and usual mistakes, and [converge.txt](debt/converge.txt) what it says about them.
[check_converge.py](debt/check_converge.py) has random rules judged both by TLC and by a search in Python that shares no code with it.

**PyTorch's elastic rendezvous**, by which the machines of a training run agree on who takes part and with which rank (2.5.1 and 2.16.0).
Here a whole protocol is checked, and not only a rule.  [check_rendezvous.py](debt/check_rendezvous.py) runs PyTorch's own classes on every
state that can come up with three nodes, and TLC tries every order in which the nodes can take turns.  Two rounds, at least two nodes
([rendezvous.txt](debt/rendezvous.txt)):

- If all nodes stay up, or a node times out, all is well: every rank is below the number of nodes, no two nodes have one rank, and
  all have the same number of nodes.
- No two nodes have one rank in the other cases either.
- If a node leaves a finished round before a slower one has read it, the slower one counts the nodes without it but keeps its old rank: it gets
  rank 1 of 1, or one node has 2 nodes and another 3.  A node leaves when it asks for the next round, or when it crashed and its last heartbeat is 15 seconds old.
  Both were run again through PyTorch's classes, with one thread for each node and one clock for all, and the same happened.  (For rank
  1 of 1 the time to wait for more nodes was set to almost nothing; PyTorch's default is 30 seconds.)
  The slower node has to miss the finished round for that long; it normally looks about once a second.
  What PyTorch does after that wasn't looked at, nor was it reported.
- Rattle proves that the order of its node names (`_NodeDesc.__lt__`, by which 2.5.1 gives out ranks) has no ties and no circles.
  The protocol itself has no Rattle proof: it is tried for three nodes.

**PyTorch's rendezvous on etcd** (2.5.1 and 2.16.0) does the same job with a shared store, keys that expire, and a lease for each node.
[check_etcd_rendezvous.py](debt/check_etcd_rendezvous.py) runs PyTorch's own method, stops it at every call to etcd, and gives TLC what each answer leads to.
In the same round every rank is below the number of nodes, no two nodes have one rank, and all have the same number of nodes: with two nodes and two
rounds also if nodes crash, ask for the next round, or lose a lease while they live; with three nodes and one round if nodes crash
(2.16.0, [etcd_rendezvous.txt](debt/etcd_rendezvous.txt)).  A search in Python finds the same number of states as TLC each time but that last one, which was too large for it, and
three mistakes that were put into PyTorch's code are all found.  It says nothing about whether the nodes ever finish, and there is no Rattle proof here.

**Three small libraries from PyPI** for data that is copied to several machines ([crdts.txt](debt/crdts.txt)).  [check_crdts.py](debt/check_crdts.py)
runs the library's own class as each copy, and TLC tries every order of up to three operations and their messages on two copies, for some on three.
Eleven of the sixteen types hold, and five don't:

- crdts 0.0.4, `LWWMap` and `MVMap`: if one copy sets a key while another unsets it, both can have had the same messages and show different values for good.
  And `MVMap.history()`, by which one copy brings another up to date, sends only the first of several values that were set at the same time.
- crdts, `LWWRegister`: the history of a register that was never written can't be taken in by another such one; it raises a `TypeError`.
- python3-crdt 1.0.3, `PNCounter` can't be made at all (it makes itself, without end), and `ORSet.remove` on an empty set breaks the set.

Of those that hold, `RGArray` and `FIArray` were used as they are meant: an item is only removed from a list that has one.
`PNCounter` of crdts was only checked for showing the same everywhere: it keeps one total, so of two increments at the same time one is lost.  `CounterSet` is right.

hlcpy 0.0.2 is a clock for such systems ([check_clock.py](debt/check_clock.py)).  Rattle proves that after a message its time is later than before, and later than the message's.  But it
keeps nanoseconds and sends milliseconds, so of two times that it sends the second can be the earlier one.  None of this was reported to the libraries.

**Two locks on Redis** ([locks.txt](debt/locks.txt)).  [check_locks.py](debt/check_locks.py) runs the libraries' own code for two clients, stops it at every call to Redis, and TLC tries
every order.  If nobody is slow and no server fails, both are right: two clients never work at the same time, and nobody waits for nothing.  Otherwise:

- redlock-py 1.0.8 takes a lock on most of several servers, so that one may fail.  But if one is down it raises an exception although it has the lock on the
  others, and leaves it there until its time is over.
- python-redis-lock 4.0.1 without an expiry: who waits is told by a word that lasts a second (`signal_expire`).  A client that is slower than that, between finding the lock
  taken and waiting, waits forever, though the lock is free.
- What is known of such locks shows up too: a server that restarts and has forgotten its keys lets two in, and so does a lock that expires while its owner is slow.

The first two were run again with real Redis servers ([check_locks_server.py](debt/check_locks_server.py)), and happened.  They weren't reported.  There is no Rattle proof here.

**The lock of redis-py 8.2.1**, the client itself, is right as long as no answer is lost.  If one is, the client sends the command again by default: after a lost answer to the command that took the lock it finds the lock taken, by itself, and
waits for it, without a timeout forever.  That happened too with a real server and a proxy that lost one answer.  If the answer to the release is lost, it says that the lock wasn't its own, though it was released.

**sherlock 0.5.1** has locks for several stores.  On Redis nobody can delete the lock of another one.  On Memcached it can happen: who gives its lock back reads whose it is, and then deletes it, and if
its time runs out in between, that is the lock of somebody else, and a third client gets it as well.  That happened too on a real Memcached server.  Its locks on Kubernetes and on files were not looked at.

**pottery 3.0.1** does better ([check_pottery.py](debt/check_pottery.py)).  Its lock asks all servers at once, and goes on when most have answered; here any command that is under way may be the next to be done, also one
that nobody waits for any more.  With two clients and three servers, two never work at the same time, also if clients are slow, or if one server is down.  Its `NextID` never
gives a number twice, and only bigger ones than before, also if one server is down.  Both go wrong if a server restarts and has forgotten what it had, so the servers have to keep it on disk.

**aioredlock 0.7.3** ([check_aioredlock.py](debt/check_aioredlock.py)) is right as well with two clients and three servers, also if clients are slow or one server is down, and wrong if a server restarts and has forgotten what it had.
Its lock without a timeout, which it lengthens in the background, was not looked at.

**etcd3 0.12.0** has a lock that goes wrong although nothing fails: `with lock:` runs what is in it without the lock if that wasn't free within ten seconds, and who waits without a timeout can miss that the lock was given back, and waits forever.
With tenacity 7 or newer, which it accepts, it can't wait for a lock at all.  All three happened too on a real etcd server.

**The locks of kazoo 2.11.0** ([check_kazoo.py](debt/check_kazoo.py)), ZooKeeper's client, are right in all that was tried: three clients, with its lock for one alone, or its locks for readers and writers,
also if an answer of the server is lost, a session expires, or one gives up waiting.  Nobody works beside a writer, and nobody waits for nothing.  Four mistakes that were put into kazoo's code are all found.
Its leader election is the same lock.  ZooKeeper is a stand-in there, and who loses its session while it works isn't counted, as it has to stop by itself.

**Raft in raftos 0.2.6** ([raft.txt](debt/raft.txt)), by which machines choose a leader.  Raft rests on there being at most one leader in a term.  [check_raftos.py](debt/check_raftos.py)
runs raftos' own nodes, and TLC tries every order of messages and timers with two elections.  With three nodes that don't fail it holds.  It fails

- with four nodes, and nothing going wrong: a node doesn't count itself, and takes two of four for most;
- with three, if a leader that hears nothing for a while steps down, or if a node restarts: it forgets whom it voted for, and votes again in the same term;
- with five, if a message comes twice, as UDP allows: one node's vote is counted twice.

**Raft in pysyncobj 0.3.17** does better ([check_pysyncobj.py](debt/check_pysyncobj.py)).  Here a second rule is checked too: no two machines hold different entries for agreed on.
With three nodes and two elections, or one and a leader that goes on with its work, both rules hold, also if a leader steps down, or if a node restarts that has a journal.
Without a journal, which is the default, a node that restarts has forgotten its vote, and there can be two leaders in a term; the description of `journalFile` doesn't warn of it.

Timers and the network are stand-ins in both, and so are the files of raftos; it wasn't run on real machines or reported.  There is no Rattle proof.

**Ten job queues** ([queues.txt](debt/queues.txt)).  [check_queues.py](debt/check_queues.py) has two workers take one job by the library's own code, and every command that they send
is run by a real Redis server, so neither side is written by hand.  If nothing fails, all do the job once.  If a worker crashes, or stalls for longer than the library waits:

- dramatiq 2.2.1 and arq 0.28.0 never lose the job, but may do it twice;
- huey 3.6.1, as it is by default, loses it if the worker crashes after it took it; with `acks=True` it is neither lost nor done twice: it is put aside, until somebody asks for it
  to be done again.

That is how such queues are meant, and no bug: a job has to bear being done twice, or being lost.

- rq 3.1.0 with a worker for one queue: the job is neither lost nor done twice, but ends among the failed ones.  With a worker for two queues it is lost if the worker crashes right after it took it,
  and rq goes on saying that it is queued.  That happened too when a real worker was killed there.  rq's own description recommends several queues, and doesn't warn of this.

- taskiq-redis 1.2.4 with its stream broker keeps the job of a worker that crashed, but the others only look for it when another job arrives.  If none does, it is never done.  That happened too with real brokers.

- saq 0.26.5 can lose a job, if a worker crashes with it and the one that cleans up after it is stopped within the next five seconds: it takes the job from all lists before it puts it back.  And although nothing fails,
  a job that was just taken can be found stuck by another worker, and is done twice or noted as aborted though it was done.  Both happened too with real workers.

- procrastinate 3.12.0, on a real PostgreSQL server (`check_procrastinate.py`), loses no job, if stalled jobs are put back by a task as its documentation has it.  A job is only done twice if its worker crashed or stalled before it could say that the job was done.
  A worker that was silent for 30 seconds can be removed by another one that starts, and stops with a database error at its next job.  That happened too with a real worker; the job is kept.

- streaq 8.0.0, and pgqueuer 2.5.0 on a real PostgreSQL server (`check_pgqueuer.py`), lose no job, and do it twice only if its worker crashed or stalled before it could say that the job was done.
  How streaq reads from a Redis server of version 8 or newer was not looked at.

One job and two workers, of which one cleans up in rq, and three for saq; retries and delays were not looked at.

**celery 5.7.0** was asked something else: a chord sends a job when all of a group are done, and its results are kept in Redis.  If nothing fails it is sent once.  The worker that ends the last one claims
the chord, for six seconds by default, and for about twenty once it begins to send the job.  If it crashes between the claim and the sending, and its task is given to another worker within that time, that one finds the chord claimed and
ends, and the job is never sent.  If the task comes later, all is well.  So this takes `acks_late`, and a broker that gives the task of a lost worker away at once, as RabbitMQ does; Redis as the broker waits for an hour by default.
A crash right after the job was sent can have it sent twice.  Giving the task to another worker is a stand-in here; it wasn't run with a broker or reported.

**Buildbot 4.3.0 with two masters on one database** ([buildbot.txt](debt/buildbot.txt)).  [check_buildbot.py](debt/check_buildbot.py) runs buildbot's own code for the database, for taking build requests, and
for looking after masters that are gone, on a real SQLite database.  No request is ever built twice.  But if a master crashes that has taken one, the other master finds after ten minutes that it is gone,
and then gives back its own requests, and not those of the other: `unclaimBuildRequests` only looks at those of the master that calls it.  So the request stays taken; by reading, until the master that crashed
is started again.  If the right ones were given back (`--fixed`), no request would be lost, and one whose master crashed or stalled might be built twice.  The round of a master is written by hand, it wasn't run with two real masters,
and it wasn't reported.

**dogpile.cache 1.5.0** ([dogpile.txt](debt/dogpile.txt)) lets only one program at a time make a value that is missing or has expired, with its lock on a Redis server ([check_dogpile.py](debt/check_dogpile.py)).  A missing value is made once.
One that has expired can be made again right after another program made it, as it isn't looked at again once the lock is there; if it is, each is made once in every order (`--fixed`).  If making it takes longer than `lock_timeout`, two can do it at the same time, and the first gets an error in place of its value.
The second making and the error happened too on a real server.

**The rate limiter limits 5.8.0** ([limits.txt](debt/limits.txt)) lets programs that ask at the same time go over the limit, with its sliding window on memcached ([check_limits.py](debt/check_limits.py)): when it checks again after it counted itself in, `min` stands where `max` should, so the last window isn't counted.
On a real server ten got in where there was place for one.  With `max` none goes over in any order of two or three programs (`--fixed`), and one always gets in.  Its fixed window on memcached and on Redis, and its moving window on Redis, hold; its sliding window on Redis was not looked at.

**Which one comes first, in well-known libraries** (at the end of [converge.txt](debt/converge.txt)).  TLC finds no fault in how MongoDB's `bson.Timestamp`, `DefaultEndPoint` of cassandra-driver, `QueueTicket` of Apache Beam and a request of Ray's autoscaler are compared, and Rattle proves for every value
that of two different ones exactly one comes first, and never three in a circle.  Two others are wrong: `SniEndPoint` of cassandra-driver and scylla-driver compares a name with itself, and two `ConfigResource`s of confluent-kafka can each come before the other, so that sorting gives another result by the order that they came in.
A method may begin with `if isinstance(other, Timestamp)`; that both are one is then assumed, and said.

Some of these values can be None.  Rattle proves the order of the two ends of a version range in `packaging`, as Poetry brings it along, if an end without a version is never `inclusive`, as newer releases of `packaging` see to themselves; and that of `IdOrName` in Apache Beam and `NoneComparator` in Buildbot.
Buildbot's `Change` has none: one without a number comes neither before nor after any other.  Nothing was found in Buildbot that sorts them.

All the comparison methods of several dozen packages were tried without being picked, 338 in all: 249 can't be read, as they call other code or compare lists, and TLC finds no fault in 82.  In the other seven are the two bugs above, Buildbot's `Change`, and values that can't be there.
Most of the 82 compare one value only.  Rattle then proved the order of Python's entry points in `importlib_metadata`, and of the clock in `hlcpy`.

**Versions in Conan 2.36.0**, the package manager for C and C++, can come before each other in a circle: 1.1.9 < 1.1.10 < 1.1.1k < 1.1.9, as a number and a text are compared as texts.  Which one is the newest then depends on the order of the list.
TLC finds the circle in a copy of the rule ([conan_item.py](debt/conan_item.py)), and Rattle proves that with every number before every text it is an order, for all values.  Conan's own classes go in a circle too.

**charset_normalizer 3.5.3**, which guesses the encoding of a text, takes two guesses as alike if they differ by little.  Three of them can so come before each other in a circle, which happens with real text, though rarely.
TLC finds it in a copy of the rule in whole numbers ([charset_order.py](debt/charset_order.py)), and Rattle proves that going by steps is an order.  Such a rule goes wrong only near the numbers in it, which TLC alone doesn't try: `tq converge` first looks for three updates near them, and gives these to TLC.

**Ids that are to be unique on all servers** ([snowflake.txt](debt/snowflake.txt)).  With snowflake-id-toolkit 0.6.0 two servers can make the same id: once the numbers of a millisecond are used up, the next one doesn't begin at 0, and runs over into the number of the server.
TLC finds it with the library's own generator ([check_snowflake.py](debt/check_snowflake.py)) in four ids, and in a real run two servers at full speed made over 270,000 ids twice in a second.  With the sequence set to 0, none is made twice in any order, and Rattle proves that the next number always fits ([snowflake_rule.py](debt/snowflake_rule.py)).

**Migrations of a database** ([migrations.txt](debt/migrations.txt)).  With yoyo-migrations 9.0.0 on PostgreSQL ([check_yoyo.py](debt/check_yoyo.py)), two programs never apply the same migration if nothing fails.
If one fails inside `with backend.lock():` and the same program tries again with the same backend, it goes on without the lock, and the migration can be applied twice, as a flag isn't taken back after the error.  That happened too on a real server; if the flag is taken back, both hold (`--fixed`).
What happens if a program crashes was not looked at.

**Leader election of the Kubernetes client for Python, 37.0.3** ([leader.txt](debt/leader.txt)).  Here the model was written by hand ([check_leader.py](debt/check_leader.py)), and the library was run beside it with a small stand-in for the API server, not a real cluster.
If the leader's requests get no answer, it never gives up, as they have no timeout, and there are two leaders once another one takes over.  If they fail at once, the settings of the library's own example hold, but it accepts others that don't, such as 16, 15 and 4 seconds.  The library did both too.

**A semaphore and more rate limits, on Redis** ([semaphore.txt](debt/semaphore.txt), [check_semaphore.py](debt/check_semaphore.py)).  The semaphore of redis-rate-limiters 0.5.0 never lets in more than may, unless one stays longer than `expiry`, by default 30 seconds: then the next one makes it anew.
On a real server it then also keeps letting in too many, as both put their place back.  In walrus 0.9.8, two programs that ask `rate_limit` at the same time can go over the limit; `rate_limit_lua` holds against that, but forgets too early, as its key lasts by the count and not by the time.
And a lock of walrus with a `ttl` below one second can wait without end.  These last two were seen on a real server, without TLC.
token-throttler 1.5.1 lets two at once go over the limit as well.  The token bucket of throttled-py 3.5.0, its default, doesn't limit at all on Redis if `burst` is less than half the rate per second, as its key is then deleted at once.
With pyrate-limiter 4.6.0 a request doesn't count another one that came first but read a later time, so two can go over the limit, and more if the clocks of two servers differ.
The circuit breaker pybreaker 1.4.1, shared by way of Redis, lets every server try a service that failed once the time is over, and not only one.  These happened too on a real server.

**Job queues in a file of SQLite**, shared by programs on one computer ([sqlite_queues.txt](debt/sqlite_queues.txt), [check_sqlite_queues.py](debt/check_sqlite_queues.py)).  liteq 0.2.1 does a job once if nothing fails, but if a worker crashes, its job stays taken for ever.
Its retries and scheduled jobs, which TLC wasn't asked about, don't run on the day that they are due, as two ways to write a time are compared as texts.  persist-queue 1.1.0 promises to be safe for threads only; with two programs a job can be done twice.  All this happened in real runs too.

litequeue 0.14 gets it right.  With `retry_expired` a job of a crashed worker is found again, and `done()` accepts a job only once, whatever crashes or stalls; the work itself can be done twice, as in any queue that gives a job out again.
Rattle proves that a worker whose claim has run out changes nothing, for any claims ([fence_rule.py](debt/fence_rule.py), compared with the SQL of litequeue in 144 cases).  In a real run with workers that were killed ([litequeue_kill.py](debt/litequeue_kill.py)) each of 1,000 jobs was accepted once.

**What is left if a program is killed** ([crash.txt](debt/crash.txt), [check_crash.py](debt/check_crash.py)): queues and stores in files, killed before each line of the library that is run, for every order of up to three jobs.
In pqueue 0.1.7 and the file `Queue` of persist-queue 1.1.0, a job that is in work is lost if another one is put, or finished by another worker, before the kill.  With a small fix none is lost, and Rattle proves the rule behind it ([queue_place.py](debt/queue_place.py)).
TinyDB 4.9.0, which promises nothing here, can leave a file that it can't read any more; pickleDB 1.6.3 loses nothing that was saved.  This is about a program that is killed, and not about a computer that loses its power.

**Caches in files** ([caches.txt](debt/caches.txt)).  shelved-cache 0.5.0 names its entries by `hash()`, which Python makes anew for texts in each run, so after a restart an old value can come back ([check_shelved.py](debt/check_shelved.py)).
cachier 4.2.0 can leave an entry marked as being calculated, so that whoever asks for it waits for ever, if a program is killed, but also if two programs write at the same time ([check_cachier.py](debt/check_cachier.py)).  Both happened in real runs.
With a name that is the same in each run, and with a change in one step, TLC finds neither, but a program that is killed still leaves its mark.

**DiskCache 5.6.4** ([diskcache.txt](debt/diskcache.txt), [check_diskcache.py](debt/check_diskcache.py)).  Large values are files of their own, and two things go wrong with them: a transaction that is rolled back can't bring back the old value, as its file is gone already; and `get()` can miss a key that is always there, while another program sets it.
Both happened in real runs, and with a fix for each TLC finds neither, in every order of up to three programs of which one may be killed.  Rattle proves that its `RLock` is never taken or freed while another program has it, and finds that `Lock` can be freed by another one, once it ran out ([lock_rule.py](debt/lock_rule.py)).

**Following a log of events** ([events.txt](debt/events.txt)).  Who reads all events after the last one that it has loses an event whose number is lower but which is there later.  In django-eventstream 5.3.4 with its `RedisStorage`, TLC finds this on a real Redis server ([check_eventstream.py](debt/check_eventstream.py)), and it happened in a real run.
eventsourcing 9.5.10 takes a lock against it: on a real PostgreSQL server no event of 800 was missed, and 142 without that lock ([eventsourcing_gaps.py](debt/eventsourcing_gaps.py)).  Rattle proves that its note of how far a program has come never goes back, and never takes an event twice ([tracking_rule.py](debt/tracking_rule.py)).

**Workflows that go on after a crash: DBOS 3.9.0** ([dbos.txt](debt/dbos.txt), [check_dbos.py](debt/check_dbos.py)).  With its own code on a real SQLite file, TLC finds no way for two executors to lose a workflow, to finish it twice, to replace a result, or to do a step again whose result was recorded, if one of them is killed.
If one is taken for dead and goes on, a step can be done twice, which no library can rule out, but only one result counts.  A comment in its code says that who owns a workflow is enough to know that it is pending; Rattle proves that claim, finish, recovery, cancel and resume keep that so ([fence_owner.py](debt/fence_owner.py), compared with the library in 50 cases).
In a real run with 15 kills, 20 of 20 workflows had the right result, and no step was begun after its result was there ([dbos_kill.py](debt/dbos_kill.py)).

On a real PostgreSQL server, where its code is other code in part, TLC finds the same, and so does the comparison with the rules that Rattle proves.  There each transaction is one step; that they overlap was tried for real ([dbos_many.py](debt/dbos_many.py)): three executors did 200 workflows, while executors were killed 15 times, and 19 times said to be dead while they went on.
All 200 ended with the recorded results, none of which was replaced, and there were never more than the 8 at a time that the queue allows.

**Outboxes**, which keep a message in the database with the change that it is about, and send it later ([outbox.txt](debt/outbox.txt)).  In faststream-outbox 1.1.0, with its own client on a real PostgreSQL server, TLC finds no way to lose a message or to settle it twice, if a worker is killed or too slow ([check_outbox.py](debt/check_outbox.py)), and Rattle proves the rules for who may do what to a message ([outbox_rule.py](debt/outbox_rule.py)).
Two others lost messages in real runs, which TLC wasn't asked about: django-outbox-pattern 3.3.0 marks messages as succeeded that the broker never got, if the connection ends; and django-jaiminho 2.3.0, as it is set by default, keeps nothing of a message if the program is killed right after the COMMIT.

**Jobs at fixed times, on two servers** ([cron.txt](debt/cron.txt), [check_cron.py](debt/check_cron.py)).  django-cron 0.6.0 reads its lock and then takes it, so if two servers start a job at the same moment, both run it; in a real run with a start as close as one computer can do it, 196 of 200 jobs with `CacheLock`, and 198 with `DatabaseLock`.
Taken in one step, TLC finds that only one gets it, and Rattle proves it for whatever is stored ([cron_rule.py](debt/cron_rule.py)).  rq-scheduler 0.14.0 is right if nothing fails, but sends a job twice if a server crashes, or stalls for longer than its lock lasts, before the job is taken off the list.
With `--fixed` that one is taken off first, which has a price that isn't asked about here: a job can then be lost in a crash.

**django-q2 1.11.1**, with its database as the broker ([djangoq.txt](debt/djangoq.txt), [check_djangoq.py](debt/check_djangoq.py)).  On a real PostgreSQL server TLC finds no way for two clusters to lose a scheduled task, or to have it at the same time, if nothing fails or one crashes; one that is given out again after a crash or a stall can be done twice, as in any such queue.
Rattle proves the rule by which a task is claimed ([claim_rule.py](debt/claim_rule.py)), and in a real run four clusters sent and took each of 300 tasks once ([djangoq_many.py](debt/djangoq_many.py)).
Reading the code for this showed another fault, which neither was asked about: a schedule whose arguments can't be read makes all others that are due run again at every round, or with the database as the broker never, which a real run confirmed.

**Idempotency keys**, so that a payment isn't made twice if its request is sent twice ([idem.txt](debt/idem.txt), [check_idem.py](debt/check_idem.py)).  In AWS Lambda Powertools 3.42.2, with a real Redis server, TLC finds that two requests are never at work at the same time, also if a third one crashed before; after a crash between the payment and the record of it, the payment is made again, which no record can rule out.
Rattle proves the rule by which a request takes over from one that crashed ([orphan_rule.py](debt/orphan_rule.py)).  django-idempotency-key 1.3.0 carries out both of two requests that come at the same time, which a real run confirmed: 100 payments in place of 50.
asgi-idempotency-header 0.2.0 makes none twice, but after an error or a crash it refuses the key for ever.

**The last one in stock, and money in wallets** ([stock.txt](debt/stock.txt)).  [check_sql.py](debt/check_sql.py) runs two transactions of a library on a real PostgreSQL server in every order of their steps, so that the locks and what each one sees are PostgreSQL's own, and TLC goes through what came of it.
In dj-wallet 0.1.0 no money is lost or given away twice, in withdrawals, confirmations, refunds and transfers, but two refunds of transfers each way wait for each other.  In django-oscar 4.2.1 two customers can both buy the last one (in a real run all ten who tried did), and in django-shop 1.2.4 the count in stock is wrong too.
Rattle proves that looking at what is left in the same step as taking it is enough ([stock_rule.py](debt/stock_rule.py)).

**Refunds, subscriptions and points** ([money.txt](debt/money.txt), [check_money.py](debt/check_money.py)), tried in the same way.  django-plans 2.13.0 is right in every order: an order that is completed or returned twice counts once, and two that are completed at the same time both count.
django-payments 4.1.0 refunds a payment twice if it is asked to at the same time, which a real run confirmed, and loses count of partial refunds.  In pinax-points 2.0.0 points can be spent twice.  For both, the rule that Rattle proves in [stock_rule.py](debt/stock_rule.py) is what is missing: to look at what is left in the same step as taking it.

**The next number** of an invoice, or the next place in a list or a tree ([numbers.txt](debt/numbers.txt), [check_numbers.py](debt/check_numbers.py)), tried in the same way.  django-sequences and django-invoicing 15.2.2 never give a number twice, in any order, and neither do children of one node in django-treebeard 7.0.3; of two roots one fails.
In django-ordered-model 3.7.4 and django-autosequence 0.8.0 two rows get the same: in a real run with four threads, 200 rows had 63 and 64 different numbers.  Rattle proves that it is enough if the second one sees the number of the first ([number_rule.py](debt/number_rule.py)).

**What should count once**: votes, ratings, coupons and codes ([once.txt](debt/once.txt), [check_once.py](debt/check_once.py)), tried in the same way.  In django-vote 2.5.0, django-magiclink 2.1.0 and django-otp 1.8.1 each vote, link and code counts once in every order.  django-magiclink does it by the rule that Rattle proves in [claim_rule.py](debt/claim_rule.py): it changes the row only if it is still as it was seen.
In django-simple-coupons 0.5 a coupon for one use is accepted twice (in a real run from all eight who tried), and in django-star-ratings 0.9.2 the count can stay wrong, which happened for 10 of 200.

**Limits on requests and failed logins** ([throttle.txt](debt/throttle.txt), [check_throttle.py](debt/check_throttle.py)), with a cache on a real Redis server.  django-ratelimit 4.1.0, django-axes and django-defender count each request or failed login once in every order, as they add to the count in one step (an atomic `INCR`); Rattle proves that counting oneself first and looking at the number one gets is enough ([limit_rule.py](debt/limit_rule.py)).
Django REST framework's `SimpleRateThrottle` reads the count and then writes, so a few extra requests can get through at the same time; this is written in its own documentation, under "A note on concurrency", and no bug.

**Caches that memoize a slow function** ([stampede.txt](debt/stampede.txt), [check_stampede.py](debt/check_stampede.py)).  cashews 7.6.0 solves the cache-stampede problem: its `@early` and `@locked` take a `SET NX` lock, and in a real run the function ran once among 30 requests at the same time.  Rattle proves the rule behind such a lock in [cron_rule.py](debt/cron_rule.py) (take in one step, only one wins).
django-cache-memoize 0.2.1 has no lock: TLC finds, on a real Redis server, that two requests which miss at the same time both run the function, though its README says (for `store_result=False`) it "won't be called more than once".

**Distributed locks** ([lock.txt](debt/lock.txt), [check_lock.py](debt/check_lock.py)).  python-redis-lock 4.0.1 and sherlock 0.5.1, with a real Redis server, never let two workers hold one lock at the same time, in any order TLC tried.  Both take the lock with a `SET NX` and release with a Lua script that deletes the key only if the value stored is still this worker's id.
Rattle proves that this release frees only one's own lock, and that a release which doesn't check the id would free a lock that is now another worker's ([release_rule.py](debt/release_rule.py)).  sherlock also hands out a fencing token, which is the safe way to use a lock whose holder may stall.  redis-py 8.2.1's own `Lock` is a third implementation of the same idea (`SET NX`, release by a token-checked Lua script): in a real run 8 workers took it 320 times and at most one ever held it ([redispy_lock.txt](debt/redispy_lock.txt)).

**Renewing a lock's lease while a job runs** ([lease.txt](debt/lease.txt)).  python-redis-lock 4.0.1 can keep a lock alive in the background (`auto_renewal=True`): in a real run a job of 3 seconds kept a lock whose expiry was 1 second, and a rival could not take it, where without renewal the lock ran out and the rival got in.
Both it and redis-py extend the lease with a script that reads the id first: it gives more life only to a lock that is still this worker's and has not already run out.  Rattle proves that rule, and that a renewal without the check would give life back to a lock that is gone ([lease_rule.py](debt/lease_rule.py)).

**Circuit breakers** ([breaker.txt](debt/breaker.txt), [check_breaker.py](debt/check_breaker.py)).  A breaker is driven by its own code through successes, failures and the passing of time, from every state that comes up, so its state machine is read out of the library; TLC then goes through it.  circuitbreaker 2.3.0 and pybreaker 1.4.1 both keep the rules in every order: closed until the failures reach the threshold, then open (no call reaches the backend) until the timeout passes and a success in half-open closes it again.  Rattle proves that this never opens the breaker before the threshold, where a naive breaker that opens on any one failure would ([breaker_rule.py](debt/breaker_rule.py)).
One shared caveat, not a bug: in half-open neither limits how many calls are tried at once -- in a real run 20 requests at the same moment all reached the backend.  For a backend that must not be hit hard while it recovers, add a lock so only one trial runs.

**Idempotency keys** so a retried web request is not handled twice ([reserve.txt](debt/reserve.txt)).  fastapi-idempotency-key 0.1.1 reserves the key before running the handler, and does it atomically: the memory backend under an asyncio lock, the SQLite backend by an `INSERT` on a `PRIMARY KEY` that catches the clash.  In a real run, 20 requests at once with the same key ran the handler once, over 40 keys, on both backends.  Its Redis backend does the same with an atomic Lua GET-then-SET-if-absent, and in a real run on a live Redis server it too ran the handler once over 40 keys, 20 requests each ([reserve_redis.txt](debt/reserve_redis.txt)).  Rattle proves that an insert-if-absent in one step lets at most one of two requests win, where a reserve that looks and then inserts would let both win ([reserve_rule.py](debt/reserve_rule.py)).

**Sortable ids (ULIDs)** ([ulid.txt](debt/ulid.txt)).  python-ulid 4.2.0 and ulid-py 1.1.0 both make ids that sort in the order they are made and never repeat: in a real run 5,000 in a row from one thread were strictly increasing, and 16,000 from eight threads sharing one generator were all different.  Both guard a generator with a lock and, on the same millisecond, increment the random part rather than draw it fresh.  Rattle proves that this keeps the sort order, where a generator that drew fresh randomness on the same millisecond could put a later id before an earlier one ([ulid_rule.py](debt/ulid_rule.py)).

**A money ledger** ([ledger.txt](debt/ledger.txt)).  django-hordak 2.0.0 keeps accounts by double entry: a transfer is one transaction with legs that sum to zero (a PostgreSQL trigger refuses any that do not), and a balance is the sum of an account's legs, never a stored number.  So there is no count to race on.  In a real run, eight threads made 320 transfers between five accounts at the same time: the total over all accounts stayed 10,000, and every transaction balanced.  Rattle proves that transfers with balanced legs never change the total, where a ledger that recorded only one side of each transfer would make money ([ledger_rule.py](debt/ledger_rule.py)).

**A job queue in PostgreSQL** ([jobqueue.txt](debt/jobqueue.txt)).  pq 1.9.1 hands each job to one worker: it claims with `SELECT ... FOR UPDATE SKIP LOCKED` and marks the row taken in the same statement.  In a real run, 10 workers drained 500 jobs at the same time -- all 500 were taken, each exactly once, none twice.  Rattle proves that this row lock lets only one of two workers take a job, where reading the row and then marking it (without the lock) would let both take it ([claim_job_rule.py](debt/claim_job_rule.py)).  This is the safe version of the homemade claim that django-cron got wrong.

**Denormalized (computed) fields** kept in step with their sources ([recompute.txt](debt/recompute.txt)).  django-computedfields 0.3.6 recomputes a stored field from its current source rows whenever a source changes, inside a transaction.  In a real run, 60 parent rows each had two children added at the same time, and the stored `total` was right (20) for all of them: because the recompute re-reads the children at write time, the transaction that commits second sees both.  This was found by testing, not assumed.  Rattle proves that recomputing from the sources keeps the stored value equal to the true value, where keeping a number and adjusting it by a delta could be left stale if a change at the same time is missed ([recompute_rule.py](debt/recompute_rule.py)).

**Retried webhooks and telling a retry from the first** ([webhook.txt](debt/webhook.txt)).  django-webhook 0.0.15 retries a failed delivery, but the only id it sends is the endpoint's own UUID, the same on every event and every retry (a real run shows two deliveries with the same `Django-Webhook-UUID` and an identical body).  So a receiver cannot tell a retry from the first delivery and may handle it twice.  Rattle proves that a receiver deduplicates a retry only when the id is unique to the message, not when it is the endpoint's constant id ([webhook_rule.py](debt/webhook_rule.py)).  This is bug report 68.

**Redeeming a single-use code** ([giftcard.txt](debt/giftcard.txt)).  django-coupons 1.1.0 redeems by check-then-act: its form checks `redeemed_at is None`, then a view calls `redeem()`, with no lock in between -- so two people redeeming one code at the same time would both succeed.  I could not run this live, because django-coupons 1.1.0 and django-vouchers 0.6 are both unmaintained and no longer import on a modern Django (they use `python_2_unicode_compatible`, `ugettext_lazy`, `Signal(providing_args=)` and `ForeignKey` without `on_delete`, all long removed), so no bug-report number is claimed here.  Rattle proves the safe shape: marking the code redeemed only if it is still unredeemed, in one `UPDATE`, lets at most one of two redeem it, where the check-then-act way lets both ([giftcard_rule.py](debt/giftcard_rule.py)).

**Optimistic locking against lost updates** ([lostupdate.txt](debt/lostupdate.txt)).  django-concurrency 2.8.1 gives a model a version field and saves with `UPDATE ... WHERE version = the_version_it_read`, raising `RecordModifiedError` if no row matched.  In a real run, two people loaded the same row and both saved: the second (stale) save was refused all 30 times, where a plain model with no version field silently lost the first person's change.  Rattle proves that writing only when the version is unchanged can never overwrite a change made in between, where a plain save does ([lostupdate_rule.py](debt/lostupdate_rule.py)).

**A queryset cache and a write during a read** ([stalecache.txt](debt/stalecache.txt)).  django-cachalot 2.9.1 caches a queryset and keeps, per table, the time of the last write; it serves a cached result only if the result's time is at least that.  But it stamps the result with the time it is stored, after the query ran, so a write that commits in between leaves a stale result that outranks the invalidation and is served.  A real run caught this: over 60 reader/writer races, 30 reads through the cache disagreed with the real table (checked with `cachalot_disabled()`).  This is bug report 69; it is not among cachalot's documented limits.  Rattle proves that stamping the result with the time the query started would drop it instead, where stamping at store time serves it ([stalecache_rule.py](debt/stalecache_rule.py)).

**The other queryset cache, django-cacheops** ([cachecheck.txt](debt/cachecheck.txt)).  Where cachalot keeps a result by comparing times (and so served stale data above), cacheops 7.2 keeps a result only while the exact table stamp it recorded still matches the current one.  A write changes the stamp, so a result stored just after a write no longer matches and is dropped.  In the same race that tripped cachalot -- 60 reader/writer pairs, both its default and its insideout mode -- cacheops served 0 stale reads (and a sanity check confirms it really was caching and invalidating).  Rattle proves that keeping a result by stamp value never serves stale after a write in between, where keeping it by a time comparison does ([cachecheck_rule.py](debt/cachecheck_rule.py)).

**Positions for an ordered list** ([position.txt](debt/position.txt)).  django-positions 0.6.0 shifts the other items with an `F()` update and then stores the new item's position, on save, with no lock: two items inserted at the same slot at the same time end up sharing a position.  A real run caught it every time -- 6 cards prepended at once, 40 of 40 trials had two cards on one position (e.g. `[1, 2, 3, 3, 4, 4]`).  This is bug report 70, the same kind as django-ordered-model (report 61).  Rattle proves that doing the shift-and-place as one locked step keeps positions unique, where the unlocked way lets two share ([position_rule.py](debt/position_rule.py)).

**The maintained reordering library, django-admin-sortable2** ([adminsortable2.txt](debt/adminsortable2.txt)).  Where django-positions shifts without a lock (report 70), django-admin-sortable2 2.4 does its move inside `transaction.atomic()` with `select_for_update()` on the rows it shifts.  In a real run, two opposing drags at the same time, 20 times, left positions a clean `[0, 1, 2, 3, 4, 5]` every time with none shared (a deadlock may abort one drag, which is safe: it just doesn't move).  This is the locked shift-and-place that [position_rule.py](debt/position_rule.py) proves keeps positions unique.

**Marking a notification read from several devices** ([markread.txt](debt/markread.txt)).  django-notifications-hq 1.8.3 marks read by setting a flag, and computes the unread count from the flag rather than keeping a number.  So marking read twice is the same as once: a real run had six devices mark one notification read at the same time, 40 times, and it ended read with an unread count of 0 every time.  Rattle proves that a flag read like this never makes the tally wrong, where keeping a stored unread counter and decrementing it per mark would ([markread_rule.py](debt/markread_rule.py)).

**A feature flag stays the same within a request** ([flag.txt](debt/flag.txt)).  django-waffle 6.0.0 stores a flag's first result on the request and reuses it, so a percentage-rollout flag read many times in one request never flips mid-request.  A real run bore this out: a 50% flag read 100 times in each of 200 requests was stable every time, while across 200 fresh requests both values appeared (so the roll is a real per-request one, not frozen).  Rattle proves that reusing the stored value makes two reads in a request always agree, where re-rolling on each read lets them disagree ([flag_rule.py](debt/flag_rule.py)).

**A unique slug for new content** ([slug.txt](debt/slug.txt)).  django-autoslug 1.9.9 finds a free slug by querying and then using it, with no lock.  With `unique=True` a database unique constraint catches a clash, but with `unique_with` there is no constraint, so two items created at once get the same slug -- a real run hit this every time (40 of 40, e.g. two `hello-world`).  This is bug report 71.  Rattle proves that a check-then-use without a constraint lets two share a slug, where a database unique index stops the second ([slug_rule.py](debt/slug_rule.py)).

**A PostgreSQL advisory lock** ([advisory.txt](debt/advisory.txt)).  django-pglock 1.8.0 wraps `pg_try_advisory_lock`: 8 workers contended for one lock in a real run and at most one ever held it (peak 1), while all 8 eventually ran the section.  This is the database doing the mutual exclusion, the sound alternative to the homemade claims that django-cron and others got wrong.  Rattle proves that an atomic grant lets at most one of two workers hold the lock, where a look-then-take would let both ([advisory_rule.py](debt/advisory_rule.py)).

**A hit counter** ([hitcount.txt](debt/hitcount.txt)).  django-hitcount 1.3.5 counts a hit with `hits = F('hits') + 1`, so the database adds to the current value rather than a worker reading the count and writing it back.  In a real run, 8 workers each counted 200 hits at the same time and all 1,600 were kept, none lost.  Rattle proves that this atomic `+1` loses no hit to a hit that lands in between, where reading-adding-writing would ([hitcount_rule.py](debt/hitcount_rule.py)).

**Following someone** ([follow.txt](debt/follow.txt)).  django-friendship 1.12.0 makes a follow with `get_or_create` over a `(follower, followee)` pair that has a unique constraint, and busts the follower/following caches on follow and unfollow.  In a real run, 6 concurrent follows of one pair left exactly one follow row and a follower count of 1 every time, 40 of 40, with one request reporting success.  Rattle proves that get_or_create over a unique pair makes at most one row where a check-then-insert without the constraint would make two ([follow_rule.py](debt/follow_rule.py)).

**Saving a file without corrupting it on a crash** ([atomicwrite.txt](debt/atomicwrite.txt)).  boltons 26.2.0 `atomic_save` writes to a temporary file and renames it into place only once the write is complete.  In a real run, a crash partway through a save left the old file untouched (and no temp file behind), a completed save held the whole new content, while a plain `open(dest, "w")` that crashed left the file truncated to 1,200 of 3,000 characters.  Rattle proves that the temp-then-rename keeps the destination whole (old or new, never half-written), where writing in place does not ([atomicwrite_rule.py](debt/atomicwrite_rule.py)).

**An append log with a torn last record** ([journal.txt](debt/journal.txt)).  jsonlines 4.0.0 stores one record per line, so a crash that leaves a half-written last line costs only that line.  In a real run, a file of 100 complete records plus a torn tail read back all 100 (the error came only on the torn line, and `skip_invalid=True` recovered the 100 cleanly), while loading the same bytes as a single JSON document failed entirely and lost all 100.  Rattle proves that line-framing keeps the earlier records when the tail is torn, where a single-document format loses them ([journal_rule.py](debt/journal_rule.py)).

**Retrying with a limit** ([retry.txt](debt/retry.txt)).  tenacity 9.2.1 with `stop_after_attempt(4)` attempted a flaky call exactly the right number of times across every case: `min(failures + 1, 4)`, never retrying a success and giving up with `RetryError` after the fourth failure.  Rattle proves that retrying only while the attempt count is below the limit never exceeds it, where an off-by-one (`<=`) would retry once too many ([retry_rule.py](debt/retry_rule.py)).

**A bounded connection pool** ([pool.txt](debt/pool.txt)).  SQLAlchemy 2.1.10 `QueuePool` (size 3, no overflow) under 12 threads doing 50 checkouts each never had more than 3 connections in use at once and never handed one connection to two threads at the same time.  Rattle proves that handing out a connection only while fewer than the size are in use keeps the number in use within the limit, where an uncapped pool would exceed it ([pool_rule.py](debt/pool_rule.py)).  dramatiq 2.2.1's `ConcurrentRateLimiter` (a distributed counting semaphore backed by Redis `WATCH`/`MULTI`) enforces the same limit across processes: 10 workers against a limit of 3 never had more than 3 holders and never went over ([semaphore.txt](debt/semaphore.txt)).

**Two replicas converging (a CRDT)** ([crdt.txt](debt/crdt.txt)).  pycrdt 0.14.13 (the Yjs engine) let two replicas each make random concurrent edits to a shared map and list and then exchange updates; in 300 trials both ended in exactly the same state every time, applying the updates in opposite orders.  Rattle proves that deciding a conflict by a fixed total order on the updates leaves the replicas in the same state whichever order the updates arrive, where keeping whichever was applied last makes them diverge ([crdt_rule.py](debt/crdt_rule.py)).

**A stream consumer group surviving a crash** ([stream.txt](debt/stream.txt)).  With redis-py 8.2.1 and a Redis stream consumer group, consumer A read 200 messages, acknowledged 120 and then crashed; consumer B reclaimed the 80 pending with `XAUTOCLAIM` and finished them.  All 200 were processed exactly once, none twice, none left pending.  Rattle proves that acknowledging only after processing keeps a message for redelivery when a consumer crashes, where acknowledging first would lose it ([stream_rule.py](debt/stream_rule.py)).

**A reader-writer lock** ([rwlock.txt](debt/rwlock.txt)).  fasteners 0.20 `ReaderWriterLock` under 6 readers and 3 writers let readers share (up to 6 at once) but never let a writer overlap a reader or another writer (0 violations).  Rattle proves that granting a write lock only when no reader and no other writer hold it keeps the writer exclusive, where forgetting to exclude readers would let a writer run while a reader holds it ([rwlock_rule.py](debt/rwlock_rule.py)).

**A distributed barrier** ([barrier.txt](debt/barrier.txt)).  dramatiq 2.2.1 `Barrier` has each party atomically decrement a Redis counter, and tells exactly the party whose decrement crosses the floor that the barrier is cleared.  In 40 trials with all 8 parties arriving at once, exactly one party was the releaser every time.  Rattle proves that releasing only when the decrement takes the count below the floor makes exactly one releaser, where an off-by-one that also releases on the floor itself would make two ([barrier_rule.py](debt/barrier_rule.py)).

**A sliding-window rate limiter** ([window.txt](debt/window.txt)).  dramatiq 2.2.1 `WindowRateLimiter` sums the current and previous one-second buckets and caps the sum, so it has no fixed-window boundary burst: with a controlled clock, limit 5 over a 2s window granted `[5, 0, 5, 0, 5, 0]` per second and the worst 2s span was exactly 5.  (A first measurement read 7 until I binned grants by dramatiq's own clock instead of mine.)  Rattle proves that summing the two buckets keeps a rolling window within the limit, where a fixed window that resets at the boundary lets adjacent buckets each reach the limit for twice as many ([window_rule.py](debt/window_rule.py)).

**huey's lock_task** ([huey_lock.txt](debt/huey_lock.txt)).  huey 3.6.1 `lock_task` acquires a lock with an atomic insert-if-absent (`put_if_empty`) and raises `TaskLockedException` if it is taken, so overlapping runs of the same task are refused.  In a real run, 8 workers made 160 calls to one `lock_task` function: at most one ran at a time (peak 1), 7 ran and 153 were locked out.  Rattle proves this is the same insert-if-absent that lets at most one win ([reserve_rule.py](debt/reserve_rule.py)).

**arq's job uniqueness** ([arq_unique.txt](debt/arq_unique.txt)).  arq 0.28.0 enqueues a job only if its `_job_id` key does not already exist, checked inside a Redis `WATCH`/`MULTI` transaction that retries on a concurrent change, returning `None` for a duplicate.  In 40 trials of 10 concurrent enqueues of one id, exactly one job was created every time.  Rattle proves this is the same insert-if-absent that lets at most one win ([reserve_rule.py](debt/reserve_rule.py)).

**A vector clock telling causality from concurrency** ([vclock.txt](debt/vclock.txt)).  vectorclock 0.6.0's `compare` matched the true happens-before relation on every one of 126,234 event pairs across 60 simulated message-passing histories: ordered where one event was in the other's causal past, concurrent otherwise.  (A first run showed 1,608 disagreements until I fixed a bug in my own simulation -- colliding event ids -- not the library.)  Rattle proves that calling one event "before" another only when this clock is ahead nowhere keeps truly concurrent events unordered, where a comparator that ignores per-process counts would order them ([vclock_rule.py](debt/vclock_rule.py)).

**Locks on files** ([files.txt](debt/files.txt)).  [check_files.py](debt/check_files.py) runs the library's own code on a real folder, for two programs that each try twice to get the lock, stops them before the operations on files that another one could notice,
and tries every order; TLC goes through the same steps and has to find as many states.  `FileLock` and `SoftFileLock` of filelock 4.7.0, and `Lock`, `TemporaryFileLock` and `PidFileLock` of portalocker 4.5.0, hold: never do two programs have the lock,
also if one crashes, or if a third one crashed while it had the lock and both want to take it over, and none is left behind if nothing crashes.  With one check of portalocker's `TemporaryFileLock` taken out, or with filelock not putting back the file of another program that it took away, two get in, and that is found.
This is for Linux and a folder in memory.  Waiting for a lock, other systems and network drives were not looked at.  `StrictSoftFileLock` has too many steps to try every order, and filelock's other locks were not looked at either.

What `tq converge` does not say:

- It is about the rule alone: not about locks, leader election, lost messages, or the code that sends, stores and calls the rule.
- An update has ints, bools, and texts and floats that are only compared with each other.  No lists or None, and it assumes that no float is `nan`.
- Updates whose named parts are equal count as the same update.

## How it decides about control flow

The tool can't know what `item.owner.refresh()` does, and doesn't try. Each statement or test that both versions share is an **event**, and a
test can turn out true or false. If the two versions give the same events in the same order for every way the tests can turn out, they
behave the same, whatever the events do: each starts from the state that the same events left. If one raises, both versions are at the same point.

Each part that differs becomes two small functions from the tests' answers to the list of events. TLC tries every combination of answers,
Rattle proves the two equal, and Python runs the original lines with each event replaced by a note, which has to give the same lists. Around that
part, everything is the same text, so it behaves the same.

Fixed here are nested ifs, statements that never run, needless `pass`, `return` and `continue`,
`else` after a branch that leaves, `not x in y`, empty branches, two branches that do the same,
and ifs that return True or False. The last only if the test is sure to give a bool: `a == b` may not, since `__eq__` can return anything.
A version that does other things, or in another order, is `not proved`, never `different`, as the order may not matter.

## How it decides about values

1. **Rewrite.** Fixed rules, no model: flags that are always the same, branches and statements that never run, unused variables, loops over
   indexes, nested ifs, `== True`, loops that a comprehension says better, copies of another function in the file. No rule is trusted.
2. **TLA+.** Both versions become one TLA+ module, and TLC runs them on every small input: lists of up to 3 or 4 items, and the ints
   around every number in the code (with a list, only 12 of them if there are more). It finds wrong results, missing `i += 1` and bad indexes within seconds, with the input.
3. **Cross-check.** CPython runs both versions on the same inputs, and rustc's build of the Rattle translation does too. If either
   disagrees with TLC, a translation is wrong and the tool stops.
4. **Rattle.** The old version becomes a recursive spec, and both versions are proved to return what it says, for lists of any length.
   The invariants are generated. Rattle checks them, so a mistake there can lose a proof but not make a wrong one pass.

Neither prover would do alone. TLC can't see a bug that needs a list of 7 items; Rattle can't show the input when a proof fails.

| Verdict | Meaning |
|---|---|
| `proved` | The two versions return the same for every input that meets the `assumes` lines printed with it |
| `different` | They differ on the input shown |
| `not proved` | No difference was found on the inputs that were tried, if any, but there is no proof. The file isn't changed |
| `not covered` | The function uses something outside the subset, or the old version doesn't finish |

The exit status is 0 if every change is proved, 1 if one differs, 3 if one is not proved or not covered, and 2 if the tool couldn't run.

## What it covers

It doesn't look into the cases of a `match`: a change in there is not proved.

**Control flow:** any function or method, `async` ones too, with up to 10 tests in the part that changes. From 9 on, Rattle may not finish the proof of a right change, and then the tool refuses it. Tabs are fine if all blocks of the file are indented
with them. Files with both tabs and spaces there, form feeds or mixed line ends are skipped, and the tool names them; Windows line ends are fine, and kept. Skipped too are edits that need a line longer than `--width` (that of the project's black, ruff or flake8, or else 100), and the tool names those functions at the end.
Of Python 3.13's standard library, it finds something to tidy in 805 functions.

**Values:** functions at the top of a file that take and return ints, bools, strings, lists of ints and lists of strings, or `None` for "not found", with:
assignments, `if`, `while`, `for` over a parameter or its `range(len(..))`, `return`, `append`, comparisons, `and`/`or`/`not`, `in` a
literal tuple, `a if c else b` as a whole answer or value, list comprehensions, `any`, `all`, `next(.., default)`, `sum(1 for ..)`, `len` and `list`, also as `len(xs) == 4 and all(..)`, and constants of the file, texts too. Strings may only be compared with `==` and `!=`.

The proof also wants at most one loop, no `break`, and no arithmetic on ints other than counting. TLC still checks the rest.

In the 23 packages we tried there is little for it to do: among 40,507 functions, tests included, we counted 22 loops that `any` or `all` says better and
14 over `range(len(xs))` that only use `xs[i]`. Nearly all are in methods, on objects whose types the code doesn't say. **The second is little of real code.** Of the 2,856 top-level functions of Python 3.13's standard library (without its tests), the reader accepts 30,
the proof could be attempted for 24, and none of those has a loop. Calls to other functions are the most common reason. Attributes, dicts,
I/O and exceptions are out too ([`reach.py`](debt/reach.py)). Code of business rules over plain values does better: of twenty such functions that we wrote for two tests it cleaned thirteen ([more](debt/real.md#ten-business-rules)).

## What a proof does not say

- It holds for the types in the `assumes` lines. Annotations are among them, as Python holds nobody to them. Without annotations those are guessed from the code, so read them (that a parameter is a bool because the code tests it is never enough for a change that is right only for a bool; a guess that a default or a call with a value written out in the same file contradicts is dropped): add `list[str]` and
  so on where a guess is wrong. Another type, such as a NumPy array, may behave differently. A loop over `range(len(xs))` becomes one over `xs`, which is wrong for a dict or a pandas Series; `assumes` says so.
- It takes builtins such as `list` for what they are, unless the file itself gives them another meaning. Another file that does so is not seen.
- It holds for ints that fit in 64 bits and lists that fit in memory.
- The project is the repository that a file is in. Without one it is the highest folder above the file with something like `pyproject.toml`, or the folder that you name. For a file by itself, with none of these, only its own folder is looked at: name the folder of the project instead.
- A flag is folded only if no other code file in the repository mentions it, and its own file has it in no string ([`debt/check_flags.py`](debt/check_flags.py) tries 37 ways to change one). A copy becomes a call only if no other code file patches the original, as in `mock.patch("orders.has_sku")` (44 more cases in `check_flags.py`).
  The line that sets the flag stays, as Django and others read settings by name, and no proof covers that. The tool names such a flag at the end; only one that starts with `_` is taken away once nothing uses it.
  Both stay if the file itself uses `globals()`, `setattr`, `exec` or the like. Setting one by a computed name from another file would go unseen; `assumes` says so. So would one that sits in a zip file, or a command in a `.md`, `.rst` or `.log` file that is not a doctest. If the project can't be looked through, as a folder may not be read, both stay.
- For control flow, it is about what the function does and in which order. Code that looks at its own source, line numbers or bytecode can tell.
- `--write` puts the new text in a temporary file next to yours and then swaps the two, so a full disk or a killed run leaves the old file or the new one, never half of one. A killed run can leave a `.tq-*.tmp` behind. A file that can't be written is named, and the others are still done. A file with a second name (a hard link) is written in place, without that protection.
- A link to a file, found in a folder, is left alone and said so, as it may lead out of the folder. Name it to have it done.
- A file is read in the encoding that it declares, and written back in it. One that Python can't read, or with code that is nested too deeply, is left alone and said so.
- Python files that are data, such as the samples that a linter's tests read, have other line numbers and other findings after `--write`. Leave such folders out: the tool can't tell them from code.
- With 8 files or more it works in several processes, one for each processor. If one is killed, as when memory runs out, the rest is done one by one. `TQ_ONE_PROCESS=1` turns this off.
- A file that can't be read, as one for Python 2, or written is counted in the last line and is in the JSON report, as "not read" or "not written", and the exit code is 2.
- In a small function too, only the lines that change are written, and the comments of a line that goes stay above the next one. If a comment for a tool, such as `# noqa` or `# type: ignore`, is on a line that would change, the function is left. One with two statements on a line, or in an unusual layout, is written anew as a whole. [`debt/check_layout.py`](debt/check_layout.py) tries this on messy layouts.
- It doesn't format code. Run your formatter after `--write`: what has moved to the left may now fit on one line.
- An `else` stays after `if sys.version_info ..`, `if sys.platform ..` and `if TYPE_CHECKING`, and if both branches define the same function: type checkers go by it.
- It is about results. Speed, tracebacks, and what a debugger or a monkeypatch sees may change. A deduplicated function now
  depends on the one it calls.
- Trusted are the translation from Python, which the cross-check tests on small inputs but nothing proves, and Rattle itself.

## Trying to fool it

[`debt/check.py`](debt/check.py) runs the real tools on pairs written to mislead it, and on every one-step change to its own rewrites of the demo, with
plain Python on longer lists as the judge ([log](debt/check.log)). All 29 pairs got the verdict that we expected, among them 4 wrong rewrites that
differ only on inputs too long for TLC. Of 168 one-step changes, plain Python tells 57 apart from the old code: TLC found 47,
Rattle refused the other 10, and none was proved. Another 109 fell outside the subset, so they say nothing about the provers.

[`debt/check_values.py`](debt/check_values.py) does it on random functions of numbers and lists. The tool rewrote 17,227 of them, and plain Python finds every rewrite right, before any proof.
Of 200 pairs, many made to differ on long lists alone, it proved 35, all the same to Python; 107 differ, and none of those was proved, 21 of them only thanks to the step after TLC.
Trying to mislead it by hand showed that two names for one list stopped the whole run. Such a function is now "not covered".
Sixteen of its pairs are about what a comparison of results doesn't show: a copy instead of the list itself, a change to the caller's list, an annotation that isn't true, a constant that `from m import *` may replace.

[`debt/check_wild.py`](debt/check_wild.py) makes functions that nobody would write, to find where the model reads Python wrongly. It found four such places, among them `return xs or b`, which gives the list and not
True. CPython or rustc had noticed three of them, and the fourth was a crash, but each stopped the whole run. They are fixed, and 880 more functions show no other. Should one turn up, only that function is "not covered", and the tool says that the mistake is its own.
With `--pairs`, Rattle judges such functions beside a changed copy. Of 247 pairs, plain Python tells 65 apart, 26 of them where TLC sees nothing, and none of the 65 is proved. Of the other 182 it proves 149.

[`debt/check_flow.py`](debt/check_flow.py) does the same for control flow, on the standard library ([log](debt/check_flow.log)). Its judge is an interpreter of
its own that runs whole functions, with loops, exceptions and `finally`, where everything unknown happens at random. Of 28,625 one-step
changes it tells 20,275 apart from the original, and none of those passes. It also finds all 805 tidied functions the same. Of the 9,181 pieces that
do pass, Rattle proves 9,179, and the tool refuses the other two: they make no difference, but have ten conditions each, and from about nine the proof may not finish. The whole run takes about 25 minutes on 4 cores. With two or
three changes at a time (`--steps`), which could hide each other, 37,136 of 56,738 are told apart, and none of those passes either; Rattle wasn't run there. An earlier run
of it found a bug in our editor, `return f(x)` for `if not f(x): return False; return True`. The proof had refused that edit already.

[`debt/check_against.py`](debt/check_against.py) attacks `--against` as a whole, with the comparison of spellings, which no proof covers. It plants one mistake, mostly in an
expression, in the old or the new version of functions that Ruff's fixes or a newer release changed. Of 1,676,667, none passes, apart from 494 that take back just what had been refused, and those that Python itself
defines to be the same. `--self-test` breaks the comparison in 22 ways, one at a time, and the attack notices each.

[`debt/check_lookalikes.py`](debt/check_lookalikes.py) does it by hand: 264 pairs of functions that look alike, alone and beside harmless changes.
[`debt/check_write.py`](debt/check_write.py) looks at what `--write` does to the files of a folder, on a copy: comments, everything outside the proved functions, and a second run.

## Setting it up

It needs Java, rustc, [`tla2tools.jar`](https://github.com/tlaplus/tlaplus/releases/tag/v1.7.4), Bazelisk and a built copy of Rattle
([how we built it](../research/studies/rattle_port/README.md)). The first proof in a workspace takes about 25 minutes and 9 GB of disk, since Bazel also proves
Rattle's library; after that a function takes about 10 seconds. Given a folder, it proves what
all the files need together, many in one crate, and changes of the same form only once. If Rattle refuses such a crate, each change in it gets one of its own.

```sh
export TQ_TLA_JAR=/path/to/tla2tools.jar TQ_RATTLE=/path/to/rattle/rattle TQ_BAZEL=bazelisk TQ_RATTLE_WORKSPACE=~/.cache/tq/rattle
```

If `TQ_RATTLE` was wrong, or Rattle has moved, set it right and run again: the workspace follows. Several runs may share a workspace, as when pre-commit starts them at once: one proves at a time, and the others wait. Without Rattle the command still looks for differences, but it proves nothing, so `--write` changes nothing. `--evidence DIR` keeps the TLA+ modules and the Rattle crates.
