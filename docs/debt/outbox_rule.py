"""Who may do what to a message in faststream-outbox: `token` is that of the worker who has it, 0 if nobody has, `late` whether its time ran out (not 0), and `mine` the token of who asks, which is never 0.

  tq debt docs/debt/outbox_rule.py --against docs/debt/outbox_never.py

`steals`: fetch() gives me a message that another one has in time.  `missed`: fetch() doesn't give me one that is free, or whose time ran out.  `meddles`: delete_with_lease() or mark_pending_with_lease() by me changes one that isn't mine any more.  check_outbox.py compares them with the library."""


def steals(token: int, late: int, mine: int) -> bool:
    if mine == 0:
        return False
    gets = token == 0 or late != 0
    return gets and token != 0 and late == 0


def missed(token: int, late: int, mine: int) -> bool:
    if mine == 0:
        return False
    gets = token == 0 or late != 0
    return not gets and (token == 0 or late != 0)


def meddles(token: int, mine: int) -> bool:
    if mine == 0:
        return False
    does = token == mine
    return does and token != mine
