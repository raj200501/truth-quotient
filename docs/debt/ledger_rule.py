"""What double-entry book-keeping does (django-hordak): every transaction moves money with legs that sum to zero, so across any two transfers at the same time the total over all accounts does not change.

  tq debt docs/debt/ledger_rule.py --against docs/debt/ledger_never.py

A transfer of `amount` takes `amount` from one account and adds it to another, as two legs of one transaction that sum to zero.  `total` is the sum over all accounts before; `after_one` and `after_two` the totals after one and after two such transfers.
`creates_money` is as a ledger that keeps a transaction's legs balanced (each transfer changes the total by zero): the total can never change.  `creates_money_single` is as a ledger that records only the credit leg (a half-entry): each transfer adds `amount`, so the total grows."""


def creates_money(total: int, amount: int, other: int) -> bool:
    after_one = total          # a balanced transfer: -amount on one account, +amount on another, nets to zero
    after_two = after_one
    return after_two != total


def creates_money_single(total: int, amount: int, other: int) -> bool:
    after_one = total + amount     # only the credit leg is recorded (a half-entry)
    after_two = after_one + other
    return after_two != total
