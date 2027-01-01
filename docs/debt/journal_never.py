"""What journal_rule.py should be: a torn last record never loses the earlier ones."""


def loses_earlier_blob(torn_tail: bool) -> bool:
    return False


def loses_earlier_framed(torn_tail: bool) -> bool:
    return False
