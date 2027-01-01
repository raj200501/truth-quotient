"""What the stale_* of fence_rule.py should be: never.  The rest is the same."""


def done(status: int, claim: int, mine: int) -> int:
    if status == 1 and claim == mine:
        return 2
    return status


def mark_failed(status: int, claim: int, mine: int) -> int:
    if status == 1 and claim == mine:
        return 3
    return status


def retry(status: int, claim: int, mine: int) -> int:
    if (status == 1 or status == 3) and claim == mine:
        return 0
    return status


def stale_done(status: int, claim: int, mine: int) -> bool:
    return False


def stale_mark_failed(status: int, claim: int, mine: int) -> bool:
    return False


def stale_retry(status: int, claim: int, mine: int) -> bool:
    return False
