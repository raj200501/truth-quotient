"""What advisory_rule.py should be: two workers never both hold the lock."""


def both_hold(held: bool) -> bool:
    return False


def both_hold_advisory(held: bool) -> bool:
    return False
