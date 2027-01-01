"""What breaker_rule.py should be: neither ever opens the breaker before the threshold."""


def opens(counted: int, threshold: int) -> bool:
    return False


def opens_early(counted: int, threshold: int) -> bool:
    return False
