"""What reserving an idempotency key does (fastapi-idempotency-key): the key is inserted only if it is not there yet, in one step, so of two requests with the same key at the same time at most one wins the right to run the handler.

  tq debt docs/debt/reserve_rule.py --against docs/debt/reserve_never.py

`present` is whether the key is already stored before either request runs.
`both_win` is as a reserve that looks, then inserts: the two requests both read the old state before either writes, so both can see it absent and both win.  `both_win_fixed` is the real one, an insert-if-absent in one step (a PRIMARY KEY, or SET NX): the winner makes the key present in the same step, so whoever runs second sees it and loses."""


def both_win(present: bool) -> bool:
    first_sees = present
    second_sees = present          # both read the old state before either inserts (the race)
    first_wins = not first_sees
    second_wins = not second_sees
    return first_wins and second_wins


def both_win_fixed(present: bool) -> bool:
    first_wins = not present
    present_after = True if first_wins else present   # the atomic insert: present in the same step
    second_wins = not present_after
    return first_wins and second_wins
