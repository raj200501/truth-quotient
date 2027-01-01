"""What a circuit breaker does when a call fails while it is closed (circuitbreaker, pybreaker): it opens only once the failures in a row reach the threshold, not before.

  tq debt docs/debt/breaker_rule.py --against docs/debt/breaker_never.py

`counted` is how many failures in a row have now been counted (this one included), `threshold` the number that trips it (at least 1).
Both functions are read as "this failure opens the breaker while still below the threshold" -- the thing that must never happen.  `opens` is the real rule (open once `counted` reaches `threshold`): it can never be below the threshold and open at once.  `opens_early` is a naive breaker that opens on any single failure, and so opens while still below the threshold."""


def opens(counted: int, threshold: int) -> bool:
    opened = counted >= threshold
    return opened and counted < threshold


def opens_early(counted: int, threshold: int) -> bool:
    opened = True                 # opens on any single failure
    return opened and counted < threshold
