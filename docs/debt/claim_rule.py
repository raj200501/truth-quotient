"""django-q2 claims a task in its database by UPDATE .. SET lock = new WHERE lock = the one that it has seen.  Two clusters have seen the same: can both get it?

  tq debt docs/debt/claim_rule.py --against docs/debt/claim_never.py

`lock` is what is stored, `seen` what both have read, and `new` what the first one writes, which is another time than the one that it has seen.  `both_claim_loosely` is the same without the WHERE, and is there to see that the check can fail.  check_djangoq.py runs the library's own SQL."""


def both_claim(lock: int, seen: int, new: int) -> bool:
    if new == seen:
        return False
    first = lock == seen
    after = lock
    if first:
        after = new
    second = after == seen
    return first and second


def both_claim_loosely(lock: int, seen: int, new: int) -> bool:
    return new != seen
