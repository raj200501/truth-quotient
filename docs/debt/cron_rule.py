"""Two servers ask for one lock: can both get it?  `held` is what is stored for the lock, 0 if it is free.

  tq debt docs/debt/cron_rule.py --against docs/debt/cron_never.py

`both_get` is as in django-cron, where both may read before one of them writes.  `both_get_fixed` reads and writes in one step, as cache.add() and select_for_update do, so that the second sees what the first has written."""


def both_get(held: int) -> bool:
    first = held == 0
    second = held == 0
    return first and second


def both_get_fixed(held: int) -> bool:
    first = held == 0
    after = held
    if first:
        after = 1
    second = after == 0
    return first and second
