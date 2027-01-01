"""What claim_rule.py should be: never both."""


def both_claim(lock: int, seen: int, new: int) -> bool:
    return False


def both_claim_loosely(lock: int, seen: int, new: int) -> bool:
    return False
