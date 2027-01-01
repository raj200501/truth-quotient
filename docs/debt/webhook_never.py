"""What webhook_rule.py should be: a retry is never processed twice."""


def missed_duplicate_msgid(is_retry: bool) -> bool:
    return False


def missed_duplicate_endpoint(is_retry: bool) -> bool:
    return False
