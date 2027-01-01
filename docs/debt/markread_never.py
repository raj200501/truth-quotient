"""What markread_rule.py should be: marking read twice never makes the unread tally wrong."""


def flag_design(unread_before: bool) -> bool:
    return False


def counter_design(unread_before: bool) -> bool:
    return False
