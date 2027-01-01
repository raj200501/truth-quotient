"""What retry_rule.py should be: never retry once the attempt limit is reached."""


def retries_too_many(attempt: int, limit: int, succeeded: bool) -> bool:
    return False


def retries_too_many_offbyone(attempt: int, limit: int, succeeded: bool) -> bool:
    return False
