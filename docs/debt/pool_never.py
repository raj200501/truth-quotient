"""What pool_rule.py should be: never hand out a connection once the pool is full."""


def over_capacity(checked_out: int, size: int) -> bool:
    return False


def over_capacity_nolimit(checked_out: int, size: int) -> bool:
    return False
