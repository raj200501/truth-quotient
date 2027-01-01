"""Two who ask for the next number: can they get the same?  Each gets one that is larger than the last one that it sees.

  tq debt docs/debt/number_rule.py --against docs/debt/number_never.py

`last` is the last number that is stored, `one` what somebody gets who sees `last`, and `two` what somebody gets who sees `one`.  `twice` is as in django-ordered-model and django-autosequence, where both may look before one of them has stored its number.
`twice_fixed` is as in django-sequences, where the second has to wait until the first is done, and sees its number."""


def twice(last: int, one: int, two: int) -> bool:
    if one <= last or two <= one:
        return False
    first = one
    second = one
    return first == second


def twice_fixed(last: int, one: int, two: int) -> bool:
    if one <= last or two <= one:
        return False
    first = one
    second = two
    return first == second
