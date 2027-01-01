"""Why exactly one party releases a barrier when all arrive at once (dramatiq Barrier): each party atomically decrements the count, and a party is the releaser only if its decrement takes the count below the floor -- so only the one that crosses it releases, not the one that merely lands on it.

  tq debt docs/debt/barrier_rule.py --against docs/debt/barrier_never.py

`value_after` is the count after this party's atomic decrement, `floor` the minimum.
`double_release` is dramatiq's rule: a party releases only when `value_after < floor` (its decrement returned "below minimum"), so it never releases while the count is still at or above the floor.  `double_release_offbyone` uses `value_after <= floor`, an off-by-one that also releases the party that lands exactly on the floor -- so two parties release."""


def double_release(value_after: int, floor: int) -> bool:
    releaser = value_after < floor
    return releaser and value_after >= floor        # releasing while still at/above the floor: must never happen


def double_release_offbyone(value_after: int, floor: int) -> bool:
    releaser = value_after <= floor                 # off-by-one
    return releaser and value_after >= floor
