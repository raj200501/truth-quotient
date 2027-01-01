"""faststream-outbox (from PyPI) on a real PostgreSQL server, under TLC: is a message lost, or settled twice, if a worker is killed or too slow?

  python docs/debt/check_outbox.py FOLDER postgresql://postgres@127.0.0.1:5432/postgres [--plant]      needs $TQ_TLA_JAR

FOLDER has faststream-outbox and what it needs (in ob/, ob/needs, ob/needs2, wf/needs), unpacked.  Two workers take one message from the table, by the library's own client: fetch, and then delete_with_lease (it was sent), mark_pending_with_lease (try again, once) or delete_with_lease with a dead-letter table (given up).
Each is one statement, and one step here, run once by the server for every content that comes up.  In which order a worker does them is written by hand.  Time goes on once, by more than the lease.  The rules:
  Kept   a message that wasn't settled is in the table
  Found  a worker that asks when the lease of a killed or slow one is over gets the message
  Once   it is settled once, and is then in the dead-letter table just if it was given up
  Own    who lost the lease changes nothing
With --plant, delete_with_lease and mark_pending_with_lease take the token that is there."""
import asyncio
import collections
import os
import re
import subprocess
import sys
import tempfile
import uuid


class Library:
    def __init__(self, url, plant):
        import sqlalchemy as sa
        from sqlalchemy.ext.asyncio import create_async_engine
        import faststream_outbox.client as module
        from faststream_outbox import make_outbox_table
        from faststream_outbox.schema import make_dlq_table
        self.sa, self.module, self.plant, self.loop = sa, module, plant, asyncio.new_event_loop()
        meta = sa.MetaData()
        self.table, self.dead = make_outbox_table(meta, "tq_outbox"), make_dlq_table(meta, "tq_dead")
        self.engine = create_async_engine(url.replace("postgresql://", "postgresql+asyncpg://"))
        self.client = module.OutboxClient(self.engine, self.table, dlq_table=self.dead)
        self.token = None
        module.uuid = type("U", (), {"uuid4": lambda: self.token, "UUID": uuid.UUID})

        async def begin():
            async with self.engine.begin() as c:
                await c.run_sync(meta.drop_all)
                await c.run_sync(meta.create_all)
        self.loop.run_until_complete(begin())
        self.conn = self.loop.run_until_complete(self.connect())
        self.begin = ((None, False, 0),), 0

    async def connect(self):
        return await self.engine.connect().__aenter__()

    async def put(self, content):
        """(who has it, is that long ago, attempts) of each message, and how many are dead"""
        sa, rows, dead = self.sa, *content
        await self.conn.execute(sa.text("DELETE FROM tq_outbox"))
        await self.conn.execute(sa.text("DELETE FROM tq_dead"))
        for token, late, attempts in rows:
            await self.conn.execute(sa.text("INSERT INTO tq_outbox (id, queue, payload, attempts_count, next_attempt_at, acquired_at, acquired_token) VALUES (1, 'q', 'x', :a, now() - interval '1 day', CASE WHEN CAST(:t AS uuid) IS NULL THEN NULL ELSE now() - :s * interval '1 second' END, :t)"),
                                    {"a": attempts, "t": token, "s": 3600 if late else 0})
        for _ in range(dead):
            await self.conn.execute(sa.text("INSERT INTO tq_dead (original_id, queue, payload, deliveries_count, created_at, failure_reason) VALUES (1, 'q', 'x', 1, now(), 'x')"))
        await self.conn.commit()

    async def dump(self):
        rows = (await self.conn.execute(self.sa.text("SELECT acquired_token, acquired_at < now() - interval '1 minute', attempts_count FROM tq_outbox"))).all()
        dead = (await self.conn.execute(self.sa.text("SELECT count(*) FROM tq_dead"))).scalar()
        await self.conn.commit()
        return tuple((t, bool(late), a) for t, late, a in rows), dead

    def do(self, content, name, *args):
        async def all_of_it():
            await self.put(content)
            said = await getattr(self, name)(content, *args)
            await self.conn.commit()
            return await self.dump(), said
        return self.loop.run_until_complete(all_of_it())

    async def fetch(self, content, token):
        self.token = token
        return bool(await self.client.fetch(self.conn, ["q"], limit=1, lease_ttl_seconds=60))

    async def settle(self, content, how, token):
        if self.plant and content[0]:
            token = content[0][0][0] or token
        if how == "again":
            now = self.module.utcnow()
            done = await self.client.mark_pending_with_lease(self.conn, 1, token, delay_seconds=0, attempts_count=1, first_attempt_at=now, last_attempt_at=now)
            await self.conn.execute(self.sa.text("UPDATE tq_outbox SET next_attempt_at = now() - interval '1 day'"))
            return done
        return await self.client.delete_with_lease(self.conn, 1, token, dlq_payload={"failure_reason": "x", "last_exception": None} if how == "give up" else None)

    def compare(self):
        import outbox_rule
        ids, n = [None, uuid.UUID(int=1), uuid.UUID(int=2)], 0
        for token in range(3):
            for late in (0, 1) if token else (0,):
                for mine in (1, 2):
                    content = ((ids[token], bool(late), 0),), 0
                    _, gets = self.do(content, "fetch", uuid.UUID(int=9))
                    assert outbox_rule.steals(token, late, mine) == (gets and token != 0 and late == 0)
                    assert outbox_rule.missed(token, late, mine) == (not gets and (token == 0 or late != 0))
                    assert gets == (token == 0 or late != 0)
                    n += 1
                    for how in ("sent", "again", "give up"):
                        after, did = self.do(content, "settle", how, ids[mine])
                        assert did == (token == mine) == (after != content), (token, mine, how, after)
                        assert outbox_rule.meddles(token, mine) == (did and token != mine)
                        n += 1
        return n


def explore(library, may):
    """State: (content, both workers, who is killed, how often it was settled, was it given up, has time gone on)"""
    first = library.begin, (("fetch", 0),) * 2, frozenset(), 0, 0, False
    goes, breaks, todo, seen = {}, {}, collections.deque([first]), {first}
    while todo:
        s = content, at, out, settled, given, late = todo.popleft()
        new, bad = [], set()
        for i in {0, 1} - out:
            kind, n = at[i]
            token = uuid.UUID(int=10 * i + n + 1)
            put = lambda c, place, more=0, up=0, i=i: (c, (*at[:i], place, *at[i + 1:]), out, settled + more, given + up, late)   # noqa: E731
            if kind == "fetch" and n < 3:
                after, said = library.do(content, "fetch", token)
                if not said and content[0] and (content[0][0][0] is None or content[0][0][1]):
                    bad.add("Found")
                if said:
                    new.append((f"worker {i + 1} gets the message", put(after, ("work", n))))
            elif kind == "work":
                new.append((f"worker {i + 1} sends it", put(content, ("settle", n))))
            elif kind == "settle":
                for how in ("sent", "again", "give up") if not (content[0] and content[0][0][2]) else ("sent", "give up"):
                    after, said = library.do(content, "settle", how, token)
                    if after != content and content[0][0][0] != token:
                        bad.add("Own")
                    new.append((f"worker {i + 1} says '{how}', which is {'accepted' if said else 'refused'}", put(after, ("fetch", n + 1), said and how != "again", said and how == "give up")))
            if "killed" in may and not out:
                new.append((f"worker {i + 1} is killed", (content, at, out | {i}, settled, given, late)))
        if not late and ("slow" in may or out):
            new.append(("time goes on", ((tuple((t, t is not None, a) for t, _, a in content[0]), content[1]), at, out, settled, given, True)))
        if not settled and not content[0]:
            bad.add("Kept")
        if settled > 1 or content[1] != given:
            bad.add("Once")
        goes[s], breaks[s] = new, bad
        for _, t in new:
            if t not in seen:
                seen.add(t)
                todo.append(t)
    return first, goes, breaks


RULES = {"Kept": "Lost", "Found": "Missed", "Once": "Twice", "Own": "Meddled"}


def tlc(first, goes, breaks, rules):
    number = {s: i + 1 for i, s in enumerate(goes)}
    text = f"""---- MODULE Outbox ----
(* Written by check_outbox.py: Goes[s] is where one statement, one step of work, a kill or the time leads from s; `times` counts here how often a message was settled. *)
EXTENDS Integers
Goes == <<{', '.join('{' + ', '.join(str(number[t]) for _, t in goes[s]) + '}' for s in goes)}>>
Settles == {{{', '.join(f'<<{number[s]}, {number[t]}>>' for s in goes for step, t in goes[s] if "accepted" in step and "'again'" not in step)}}}
""" + "".join(f"{name} == {{{', '.join(str(number[s]) for s in goes if r in breaks[s])}}}\n" for r, name in RULES.items()) + f"""VARIABLES at, times
Init == at = {number[first]} /\\ times = 0
Next == \\E t \\in Goes[at] : at' = t /\\ times' = times + (IF <<at, t>> \\in Settles THEN 1 ELSE 0)
Spec == Init /\\ [][Next]_<<at, times>>
Kept == at \\notin Lost
Found == at \\notin Missed
Once == times < 2 /\\ at \\notin Twice
Own == at \\notin Meddled
====
"""
    with tempfile.TemporaryDirectory() as folder:
        for name, lines in (("Outbox.tla", text), ("Outbox.cfg", "SPECIFICATION Spec\nCHECK_DEADLOCK FALSE\n" + "".join(f"INVARIANT {r}\n" for r in rules))):
            with open(os.path.join(folder, name), "w") as f:
                f.write(lines)
        run = subprocess.run(["java", "-XX:+UseParallelGC", "-Xss64m", "-cp", os.path.abspath(os.environ["TQ_TLA_JAR"]), "tlc2.TLC", "-workers", "2", "Outbox.tla"], cwd=folder, capture_output=True, text=True)
    broken = re.search(r"Invariant (\w+) is violated", run.stdout)
    if not broken and "No error has been found" not in run.stdout:
        raise RuntimeError(run.stdout[-1500:])
    return int(re.findall(r"([\d,]+) distinct states found", run.stdout)[-1].replace(",", "")), broken and broken[1]


def main():
    for package in ("wf/needs", "ob/needs", "ob/needs2", "ob/faststream-outbox"):
        sys.path.insert(0, os.path.join(os.path.abspath(sys.argv[1]), package))
    from check_dbos import shortest
    plant, wrong = "--plant" in sys.argv, 0
    library = Library(sys.argv[2], plant)
    for when, may in (("nothing fails", ()), ("one may be killed", ("killed",)), ("a worker may be too slow", ("slow",))):
        first, goes, breaks = explore(library, may)
        assert any(s[3] for s in goes) and any(s[4] for s in goes), "it was never done"
        found = {r: w for r in RULES if (w := shortest(first, goes, breaks, r)) is not None}
        there, broken = tlc(first, goes, breaks, [r for r in RULES if r not in found])
        if broken or there != len(goes) or any(tlc(first, goes, breaks, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {len(goes)} states")
        print(f"{'FAILS' if found else 'holds'}  faststream-outbox{', without the token' if plant else ''}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in RULES) + f" ({len(goes):,} states)")
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in steps:
                print(f"         {step}")
    if not plant:
        print(f"fetch, delete_with_lease and mark_pending_with_lease do what outbox_rule.py says in all {library.compare()} cases that were tried")
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
