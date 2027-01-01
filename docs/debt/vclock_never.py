"""What vclock_rule.py should be: two concurrent events are never reported as ordered."""


def wrongly_ordered(a_ahead_somewhere: bool, b_ahead_somewhere: bool) -> bool:
    return False


def wrongly_ordered_maxonly(a_ahead_somewhere: bool, b_ahead_somewhere: bool) -> bool:
    return False
