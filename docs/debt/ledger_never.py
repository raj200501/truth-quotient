"""What ledger_rule.py should be: a transfer never changes the total over all accounts."""


def creates_money(total: int, amount: int, other: int) -> bool:
    return False


def creates_money_single(total: int, amount: int, other: int) -> bool:
    return False
