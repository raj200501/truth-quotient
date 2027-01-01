"""What a lock's extend (renewal) does (python-redis-lock, redis-py): it extends the lock's life only if the value stored is still this worker's id, and only if the lock has not already run out.

  tq debt docs/debt/lease_rule.py --against docs/debt/lease_never.py

`held` is the id stored (0 if the key is gone), `ttl` is -1 if it has run out else how long is left, and `mine` the id of who renews, never 0.
`revives` is as a renewal that only looks at the id (and would give life back to a lock that is gone): `live` after is whether the lock is alive for this worker.  `revives_checked` is the real one, which also refuses when ttl < 0."""


def revives(held: int, ttl: int, mine: int) -> bool:
    mine_before = held == mine and ttl >= 0
    live_after = held == mine
    return live_after and not mine_before


def revives_checked(held: int, ttl: int, mine: int) -> bool:
    mine_before = held == mine and ttl >= 0
    live_after = held == mine and ttl >= 0
    return live_after and not mine_before
