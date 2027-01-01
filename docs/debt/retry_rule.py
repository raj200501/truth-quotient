"""What a retry policy must get right (tenacity stop_after_attempt): it makes another attempt only if the last one failed and the attempt count is still below the limit, so it never retries a success and never exceeds the limit.

  tq debt docs/debt/retry_rule.py --against docs/debt/retry_never.py

`attempt` is how many attempts have been made, `limit` the maximum allowed, `succeeded` whether the last attempt succeeded.
`retries_too_many` is the real rule (`attempt < limit`): it never decides to retry once the attempt count has reached the limit.  `retries_too_many_offbyone` uses `attempt <= limit`, an off-by-one that retries once even after the limit is reached."""


def retries_too_many(attempt: int, limit: int, succeeded: bool) -> bool:
    retry = (not succeeded) and (attempt < limit)
    return retry and attempt >= limit       # retrying although already at the limit: must never happen


def retries_too_many_offbyone(attempt: int, limit: int, succeeded: bool) -> bool:
    retry = (not succeeded) and (attempt <= limit)   # off-by-one
    return retry and attempt >= limit
