"""What litequeue's done(), mark_failed() and retry() do to a job: the status after it.  0 is ready, 1 taken, 2 done, 3 failed.

  tq debt docs/debt/fence_rule.py --against docs/debt/fence_never.py

`claim` is the claim that the job has, and `mine` that of the worker who calls.  check_sqlite_queues.py compares the first three with litequeue's own SQL.
The `stale_*` are what is to be shown: a worker whose claim isn't the job's any more changes nothing, for any claims."""


def done(status: int, claim: int, mine: int) -> int:
    if status == 1 and claim == mine:
        return 2
    return status


def mark_failed(status: int, claim: int, mine: int) -> int:
    if status == 1 and claim == mine:
        return 3
    return status


def retry(status: int, claim: int, mine: int) -> int:
    if (status == 1 or status == 3) and claim == mine:
        return 0
    return status


def stale_done(status: int, claim: int, mine: int) -> bool:
    after = status
    if status == 1 and claim == mine:
        after = 2
    return claim != mine and after != status


def stale_mark_failed(status: int, claim: int, mine: int) -> bool:
    after = status
    if status == 1 and claim == mine:
        after = 3
    return claim != mine and after != status


def stale_retry(status: int, claim: int, mine: int) -> bool:
    after = status
    if (status == 1 or status == 3) and claim == mine:
        after = 0
    return claim != mine and after != status
