"""What hitcount_rule.py should be: a hit is never lost to a concurrent hit."""


def loses_read_modify(another_hit_in_between: bool) -> bool:
    return False


def loses_atomic(another_hit_in_between: bool) -> bool:
    return False
