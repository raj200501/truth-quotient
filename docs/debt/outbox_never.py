"""What outbox_rule.py should be: never."""


def steals(token: int, late: int, mine: int) -> bool:
    return False


def missed(token: int, late: int, mine: int) -> bool:
    return False


def meddles(token: int, mine: int) -> bool:
    return False
