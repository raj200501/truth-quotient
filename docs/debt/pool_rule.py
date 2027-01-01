"""What a bounded connection pool must get right (SQLAlchemy QueuePool): hand out a connection only while fewer than the pool size are already out, so the number in use never exceeds the size and a connection is never given to two users at once.

  tq debt docs/debt/pool_rule.py --against docs/debt/pool_never.py

`checked_out` is how many connections are currently in use, `size` the pool's limit.
`over_capacity` is the real rule: a connection is handed out only when `checked_out < size`, so it is never handed out once the pool is full.  `over_capacity_nolimit` is a pool with no cap: it hands one out even when `checked_out` has reached `size`, so more than `size` end up in use."""


def over_capacity(checked_out: int, size: int) -> bool:
    hand_out = checked_out < size
    return hand_out and checked_out >= size       # handing out although already full: must never happen


def over_capacity_nolimit(checked_out: int, size: int) -> bool:
    hand_out = True                               # no limit
    return hand_out and checked_out >= size
