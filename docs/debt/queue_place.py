"""The place in the file up to which a queue says that its jobs are over, as pqueue and persist-queue save it: does a job that isn't done get lost?

  tq debt docs/debt/queue_place.py --against docs/debt/queue_place_never.py

Places are numbers.  `saved` is the one in the file, `tail` where the next job is taken, `oldest` where the first job begins that is in work, and `busy` how many are.  A killed program goes on at `saved`, so a job is lost if it begins before that.
`loses` is as the two have it: each put() and each task_done() saves the tail.  `loses_fixed` saves it only if nothing is in work.  `loses_get` is the step that takes the first job, where `oldest` becomes the tail.
In each, a state that isn't right to begin with is left out."""


def loses(saved: int, tail: int, oldest: int, busy: int) -> bool:
    if saved > tail or busy > 0 and oldest < saved:
        return False
    return busy > 0 and oldest < tail


def loses_fixed(saved: int, tail: int, oldest: int, busy: int) -> bool:
    if saved > tail or busy > 0 and oldest < saved:
        return False
    after = saved
    if busy <= 0:
        after = tail
    return busy > 0 and oldest < after


def loses_get(saved: int, tail: int) -> bool:
    if saved > tail:
        return False
    return tail < saved
