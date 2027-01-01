"""What flag_rule.py should be: two reads in one request never disagree."""


def differs_cached(first_value: bool) -> bool:
    return False


def differs_reroll(first_value: bool, second_value: bool) -> bool:
    return False
