"""Buildbot with two masters on one database, under TLC: is a build request lost, or built twice?

  python docs/debt/check_buildbot.py FOLDER [--fixed]      needs $TQ_TLA_JAR

FOLDER has buildbot, unpacked, and what it needs in buildbot_needs and rq_needs.  The masters are buildbot's own code for the database, for taking and giving back requests, and for
looking after masters that are gone; and every call to the database is run on a real SQLite database, once for every content that comes up.  Written by hand is what a master does in a
round: say that it is there, look for masters that are gone, take a request, build, and say that it is done.  Time goes on in one step, longer than a master may be silent.

  Kept    a request that isn't built can be taken, or a master has it that is up, or one that the others still take for one
  Once    no request is built twice"""
import argparse
import os
import sys
import types

import check_queues

CASES = [("nothing fails", ()), ("a master may crash", ("Crash",)), ("a master may stall, and go on", ("Stall",))]
RULES = ("Kept", "Once")


class Database:
    """Calls to buildbot's database on a content that is put there first"""
    tables = ("masters", "buildrequests", "buildrequest_claims")

    def __init__(self, sa, model):
        self.sa, self.model, self.calls = sa, model, {}
        self.engine = sa.create_engine("sqlite://", poolclass=sa.pool.StaticPool, connect_args={"check_same_thread": False})
        model.metadata.create_all(self.engine)
        self.raw = types.SimpleNamespace(flushall=lambda: None)

    def content(self):
        with self.engine.connect() as conn:
            return tuple((t, tuple(sorted(map(tuple, conn.execute(getattr(self.model, t).select())), key=str))) for t in self.tables)

    def put(self, content, due=False):
        with self.engine.begin() as conn:
            for name, rows in content:
                table = getattr(self.model, name)
                conn.execute(table.delete())
                for row in rows:
                    conn.execute(table.insert().values(dict(zip([c.name for c in table.columns], row))))

    def do(self, request):
        conn = self.engine.connect()
        try:
            return "answer", self.calls[request](conn)
        except Exception as error:
            return "raised", error
        finally:
            conn.close()   # as in buildbot's pool: what isn't committed is gone


class Buildbot:
    name = "buildbot, 2 masters"
    beats = True   # a master that is up says so every minute, so it is silent for long only if it crashed or stalls

    def __init__(self, folder, database, fixed):
        import buildbot.data.masters as data
        import buildbot.db.buildrequests as requests
        import buildbot.db.masters as masters
        from buildbot.db.buildrequests import AlreadyClaimedError, NotClaimedError
        from twisted.internet import defer
        from twisted.python import log
        log.msg = data.log.msg = requests.log.msg = lambda *a, **k: None
        self.data, self.requests, self.masters, self.defer = data, requests, masters, defer
        self.claimed, self.not_claimed, self.database, self.fixed = AlreadyClaimedError, NotClaimedError, database, fixed

    def fill(self, raw):
        m = self.database.model
        with self.database.engine.begin() as conn:
            for table in (m.sourcestamps, m.builders, m.buildsets, m.buildset_sourcestamps, m.buildrequests, m.buildrequest_claims, m.masters):
                conn.execute(table.delete())
            conn.execute(m.sourcestamps.insert().values(id=1, ss_hash="s", repository="", codebase="", project="", created_at=0))
            conn.execute(m.builders.insert().values(id=1, name="b", name_hash="b"))
            conn.execute(m.buildsets.insert().values(id=1, submitted_at=0, complete=0))
            conn.execute(m.buildset_sourcestamps.insert().values(id=1, buildsetid=1, sourcestampid=1))
            conn.execute(m.buildrequests.insert().values(id=1, buildsetid=1, builderid=1, submitted_at=0, complete=0))
            for i in (1, 2):
                conn.execute(m.masters.insert().values(id=i, name=f"master{i}", name_hash=f"{i}", active=1, last_active=1000))

    def work(self, worker):
        defer, calls, me = self.defer, self.database.calls, worker.me + 1

        def do(thd, *args, **kwargs):
            cells = {n: c.cell_contents for n, c in zip(thd.__code__.co_freevars, thd.__closure__ or ())}
            request = ("db", thd.__qualname__.split(".")[1], (me, worker.late), repr(sorted((n, v) for n, v in cells.items() if isinstance(v, (int, str, bool, list, type(None))))))
            # Who calls, and when, belongs to it: some look at the clock when they run.
            calls[request] = lambda conn, late=worker.late: at(late, lambda: thd(conn, *args, **kwargs))
            kind, answer = worker.ask(*request)
            return defer.fail(answer) if kind == "raised" else defer.succeed(answer)

        def at(late, what):
            was, worker.late = worker.late, late
            try:
                return what()
            finally:
                worker.late = was

        def result(deferred):
            out = []
            deferred.addBoth(out.append)
            if hasattr(out[0], "raiseException"):
                out[0].raiseException()
            return out[0]
        reactor = types.SimpleNamespace(seconds=lambda: 1000 + 7200 * worker.late)
        nothing = types.SimpleNamespace(_masterDeactivated=lambda masterid: defer.succeed(None))
        master = types.SimpleNamespace(reactor=reactor, masterid=me)
        db = master.db = types.SimpleNamespace(pool=types.SimpleNamespace(do=do), model=self.database.model, master=master)
        db.buildrequests, db.masters = self.requests.BuildRequestsConnectorComponent(db), self.masters.MastersConnectorComponent(db)
        db.buildrequests.parent = db.masters.parent = types.SimpleNamespace(master=master)
        master.data = types.SimpleNamespace(rtypes=types.SimpleNamespace(worker=nothing, builder=nothing, scheduler=nothing, changesource=nothing), get=lambda *a, **k: defer.succeed([]))
        resource = types.SimpleNamespace(master=master, produceEvent=lambda *a: None)
        resource._masterDeactivated = lambda i, n: self.data.Master._masterDeactivated(resource, i, n)
        resource._masterDeactivatedHousekeeping = lambda i, n: self.data.Master._masterDeactivatedHousekeeping(resource, i, n)
        if self.fixed:   # what it would do if it gave back the requests of the master that is gone
            real = db.buildrequests._unclaim_buildrequests_for_master
            looking = []
            clean = resource._masterDeactivatedHousekeeping
            resource._masterDeactivatedHousekeeping = lambda i, n: (looking.append(i), clean(i, n))[1]
            db.buildrequests._unclaim_buildrequests_for_master = lambda brids, masterid: real(brids, looking[-1] if looking else masterid)
        for _ in range(2):
            worker.busy = True   # a round takes no ten minutes, unless the master stalls
            worker.ask("clock")
            result(self.data.Master.masterActive(resource, f"master{me}", me))
            worker.holding = 1   # it looks after a master that is gone, and it is up
            result(self.data.Master.expireMasters(resource))
            worker.holding = 0
            for request in result(db.buildrequests.getBuildRequests(builderid=1, claimed=False)):
                try:
                    result(db.buildrequests.claimBuildRequests([request.buildrequestid]))
                except self.claimed:
                    continue
                worker.holding = 1
                worker.ask("work")
                worker.ask("clock")
                try:
                    result(db.buildrequests.completeBuildRequests([request.buildrequestid], 0))
                except self.not_claimed:
                    pass
                worker.holding = 0
            worker.busy, worker.sending = False, 0

    def kept(self, content):
        rows = dict(content)
        active = {m[0] for m in rows["masters"] if m[3]}
        owners = [c[1] for c in rows["buildrequest_claims"]]
        return all(o in active for o in owners)


def words(step):
    who, what = step
    if who is not None and not isinstance(what, str) and what[0] == "db":
        return f"master {who + 1}: {what[1]}" + (f", of master {[v for n, v in eval(what[3]) if n == 'masterid'][0]}" if "'masterid'" in what[3] and what[1] != "getBuildRequests" else "")
    return check_queues.words(step).replace("worker", "master").replace("does the job", "builds")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("folder")
    parser.add_argument("--fixed", action="store_true", help="as it would be if the requests of a master that is gone were given back")
    args = parser.parse_args()
    for package in ("rq_needs", "buildbot_needs", "buildbot"):
        sys.path.insert(0, os.path.join(os.path.abspath(args.folder), package))
    import sqlalchemy as sa
    from buildbot.db.model import Model
    wrong = 0
    database = Database(sa, Model)
    library = Buildbot(args.folder, database, args.fixed)
    for when, can in CASES:
        table = check_queues.Table(library, database)
        states, found = check_queues.search(table, can)
        assert {"work", "end"} <= {p[2][0] for p in table.places[1:]}, "nothing was ever built"
        text = check_queues.module(table)
        there, broken = check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r for r in RULES if r not in found])
        if broken or there != states or any(check_queues.tlc(os.environ["TQ_TLA_JAR"], text, can, [r])[1] != r for r in found):
            wrong += 1
            print(f"TLC AND THE SEARCH IN PYTHON DISAGREE: {broken}, {there} and {states} states")
        raised = {p[2][1] for p in table.places[1:] if p[2][0] == "raised"}
        print(f"{'FAILS' if found else 'holds'}  {library.name}{', put right' if args.fixed else ''}, {when}: " + ", ".join(f"{r} {'fails' if r in found else 'holds'}" for r in RULES) + f" ({states:,} states)"
              + (f"  raised: {raised}" if raised else ""))
        for rule, steps in found.items():
            print(f"       {rule}:")
            for step in steps:
                if step[1]:
                    print(f"         {words(step)}")
        sys.stdout.flush()
    return bool(wrong)


if __name__ == "__main__":
    sys.exit(main())
