"""What stops a double follow when someone taps "follow" twice at once (django-friendship): the follow row is made with get_or_create over a pair that has a unique constraint, so the second insert finds the row already there rather than making a duplicate.

  tq debt docs/debt/follow_rule.py --against docs/debt/follow_never.py

`exists` is whether a follow row for the pair already exists when a request looks.
`both_make` is a follow that checks then inserts with no constraint: two requests both see none and both insert, making two rows (and a double-counted follower).  `both_make_unique` is get_or_create over a unique pair: the first insert makes the row, and the second's insert clashes with the unique constraint and returns the existing row instead."""


def both_make(exists: bool) -> bool:
    first_sees = exists
    second_sees = exists          # both look before either inserts (no constraint)
    first_makes = not first_sees
    second_makes = not second_sees
    return first_makes and second_makes


def both_make_unique(exists: bool) -> bool:
    first_makes = not exists
    exists_after = True if first_makes else exists   # the unique constraint: the row exists once the first inserts
    second_makes = not exists_after
    return first_makes and second_makes
