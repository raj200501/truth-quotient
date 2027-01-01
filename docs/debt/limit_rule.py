"""Two requests come at the same time, and `limit` may be let through: can both be, though there is room for one only?

  tq debt docs/debt/limit_rule.py --against docs/debt/limit_never.py

`count` is how many were counted already, and `one` and `two` what the count is after one more and after two more.
`too_many` is as in Django REST framework, where each reads the count, and then writes its own.  `too_many_fixed` is as in django-ratelimit, where each counts itself first, in one step, and looks at the number that it gets."""


def too_many(count: int, one: int, two: int, limit: int) -> bool:
    if one <= count or two <= one:
        return False
    first = count < limit and one <= limit
    second = count < limit and one <= limit
    return first and second and two > limit


def too_many_fixed(count: int, one: int, two: int, limit: int) -> bool:
    if one <= count or two <= one:
        return False
    first = one <= limit
    second = two <= limit
    return first and second and two > limit
