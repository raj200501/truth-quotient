"""What a PostgreSQL advisory lock does when two workers try for it at once (django-pglock): the database grants it to at most one; the other's `pg_try_advisory_lock` returns false at once, so the two never both hold it.

  tq debt docs/debt/advisory_rule.py --against docs/debt/advisory_never.py

`held` is whether the lock is already held when a worker tries.
`both_hold` is as a homemade lock with a look-then-take (a row read, then a write) and no real mutual exclusion: two workers both see it free and both take it.  `both_hold_advisory` is the advisory lock: the database grants it in one atomic step, so the instant the first holds it the second's try returns false."""


def both_hold(held: bool) -> bool:
    first_sees = held
    second_sees = held          # both look before either takes it (no real lock)
    first_gets = not first_sees
    second_gets = not second_sees
    return first_gets and second_gets


def both_hold_advisory(held: bool) -> bool:
    first_gets = not held
    held_after = True if first_gets else held   # the database grants it atomically
    second_gets = not held_after
    return first_gets and second_gets
