"""eventsourcing (from PyPI) on a real PostgreSQL server: does a reader that follows the log of events get each one?

  python docs/debt/eventsourcing_gaps.py "host=127.0.0.1 port=... user=postgres dbname=postgres" [--plant]      needs eventsourcing and psycopg

Eight programs (threads with connections of their own) write 400 transactions with two events each, by the library's recorder, while a reader asks select_notifications() for all after the last one that it has.  The numbers come from a sequence, so without care a later number can be there first.  --plant takes out the lock on the table that the library takes."""
import sys
import threading
import uuid

from eventsourcing.persistence import StoredEvent
from eventsourcing.postgres import PostgresApplicationRecorder, PostgresDatastore


def main():
    given = dict(x.split("=") for x in sys.argv[1].split())
    store = PostgresDatastore(dbname=given["dbname"], host=given["host"], port=given["port"], user=given["user"], password="", pool_size=10, max_overflow=5)
    recorder = PostgresApplicationRecorder(store, events_table_name="events_" + uuid.uuid4().hex[:8])
    recorder.create_table()
    if "--plant" in sys.argv:
        recorder.lock_table_statements = []

    def write():
        for _ in range(50):
            one = uuid.uuid4()
            recorder.insert_events([StoredEvent(originator_id=one, originator_version=v, topic="t", state=b"x") for v in (0, 1)])
    writers = [threading.Thread(target=write) for _ in range(8)]
    for t in writers:
        t.start()
    got, last = [], 0
    while True:
        over = not any(t.is_alive() for t in writers)
        events = recorder.select_notifications(start=last, limit=1000, inclusive_of_start=False)
        got += [e.id for e in events]
        last = got[-1] if got else 0
        if over and not events:
            break
    there = [e.id for e in recorder.select_notifications(start=None, limit=10000)]
    store.close()
    print(f"eventsourcing{', without its lock' if '--plant' in sys.argv else ''}: {len(there)} events are there, the reader got {len(got)}, and never saw {len(set(there) - set(got))}")


if __name__ == "__main__":
    main()
