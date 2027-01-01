"""Two customers want `a` and `b` of something, of which there are `there`.  Can both get it though there isn't enough?

  tq debt docs/debt/stock_rule.py --against docs/debt/stock_never.py

`oversold` is as in django-oscar and django-shop, where both may look before one of them has taken: what the second one sees is still `there`, and `left` is what is really left after the first one.  `oversold_fixed` is an UPDATE with a WHERE that looks at what is left."""


def oversold(there: int, left: int, a: int, b: int) -> bool:
    first = a <= there
    second = b <= there
    return first and second and b > left


def oversold_fixed(there: int, left: int, a: int, b: int) -> bool:
    first = a <= there
    now = there
    if first:
        now = left
    second = b <= now
    return first and second and b > left
