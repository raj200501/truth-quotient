"""What window_rule.py should be: a rolling window never holds more than the limit."""


def rolling_over_fixed(prev_at_limit: bool, curr_at_limit: bool) -> bool:
    return False


def rolling_over_sliding(prev_at_limit: bool, curr_at_limit: bool) -> bool:
    return False
