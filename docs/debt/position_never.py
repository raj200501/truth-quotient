"""What position_rule.py should be: two items never share a position."""


def both_take_slot(free: bool) -> bool:
    return False


def both_take_slot_locked(free: bool) -> bool:
    return False
