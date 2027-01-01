"""What FOR UPDATE SKIP LOCKED does when two workers reach for one job (pq): the first locks the row and marks it taken in the same breath, and the second, made to wait for the lock, then sees it taken and skips it -- so a job is never taken by two.

  tq debt docs/debt/claim_job_rule.py --against docs/debt/claim_job_never.py

`taken` is whether the job is already marked taken when a worker looks.
`both_take` is a worker that reads the row and then, separately, marks it taken: two workers both read it as free and both take it.  `both_take_locked` is the real one: the first to get the row lock marks it taken in the same step, so whoever gets the lock second sees it taken."""


def both_take(taken: bool) -> bool:
    first_sees = taken
    second_sees = taken          # both read the old row before either marks it (no lock)
    first_takes = not first_sees
    second_takes = not second_sees
    return first_takes and second_takes


def both_take_locked(taken: bool) -> bool:
    first_takes = not taken
    taken_after = True if first_takes else taken   # the row lock: taken in the same step
    second_takes = not taken_after
    return first_takes and second_takes
