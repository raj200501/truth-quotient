"""What ulid_rule.py should be: a later id never sorts before an earlier one."""


def sorts_wrong(later_ts_bigger: bool, same_ts: bool) -> bool:
    return False


def sorts_wrong_fresh(later_ts_bigger: bool, same_ts: bool, later_rand_bigger: bool) -> bool:
    return False
