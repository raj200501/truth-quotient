"""What slug_rule.py should be: two items never get the same slug."""


def both_use(taken: bool) -> bool:
    return False


def both_use_constrained(taken: bool) -> bool:
    return False
