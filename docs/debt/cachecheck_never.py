"""What cachecheck_rule.py should be: a write during the read is never served a stale result."""


def serves_stale_timecompare(wrote_during_read: bool) -> bool:
    return False


def serves_stale_stampvalue(wrote_during_read: bool) -> bool:
    return False
