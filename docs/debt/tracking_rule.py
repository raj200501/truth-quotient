"""How eventsourcing notes up to which event a program has come, with SINGLE_ROW_TRACKING: INSERT .. ON CONFLICT DO UPDATE .. WHERE tracking.notification_id < the new one.

  tq debt docs/debt/tracking_rule.py --against docs/debt/tracking_never.py
  python docs/debt/tracking_rule.py FOLDER      compares it with the library's own SQL, in SQLite

`at` is the event that is noted, and `new` the one to note.  `goes_back`: the note is then of an earlier event.  `twice`: it takes an event that was noted already, or one before it, so that it would be worked on again."""


def goes_back(at: int, new: int) -> bool:
    after = at
    if at < new:
        after = new
    return after < at


def twice(at: int, new: int) -> bool:
    takes = at < new
    return takes and new <= at


def compare(folder):
    import os
    import sys
    sys.path[:0] = [os.path.join(os.path.abspath(folder), "wf", "eventsourcing"), os.path.join(os.path.abspath(folder), "ob", "needs")]
    from eventsourcing.persistence import IntegrityError, Tracking
    from eventsourcing.sqlite import SQLiteDatastore, SQLiteTrackingRecorder
    n = 0
    for at in range(1, 7):
        for new in range(1, 7):
            recorder = SQLiteTrackingRecorder(SQLiteDatastore(":memory:", single_row_tracking=True))
            recorder.create_table()
            recorder.insert_tracking(Tracking("app", at))
            try:
                recorder.insert_tracking(Tracking("app", new))
                takes = True
            except IntegrityError:
                takes = False
            after = recorder.max_tracking_id("app")
            assert takes == (at < new) and after == (new if at < new else at), (at, new, takes, after)
            assert goes_back(at, new) == (after < at) and twice(at, new) == (takes and new <= at)
            n += 1
    return n


if __name__ == "__main__":
    import sys
    print(f"the same as the library in all {compare(sys.argv[1])} cases that were tried")
