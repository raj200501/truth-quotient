"""What counting a hit must get right when many land at once (django-hitcount): the +1 must be done by the database on the current value, not by reading the count, adding one in Python, and writing it back.

  tq debt docs/debt/hitcount_rule.py --against docs/debt/hitcount_never.py

`another_hit_in_between` is whether another hit was counted and committed between the moment this worker read the count and the moment it wrote.
`loses_read_modify` reads the count, adds one, and writes it back: if another hit committed in between, this write overwrites it and that hit is lost.  `loses_atomic` does `hits = hits + 1` (an `F('hits') + 1` update, as hitcount does): the database adds to whatever the current value is, so the other hit is included."""


def loses_read_modify(another_hit_in_between: bool) -> bool:
    return another_hit_in_between      # my write of (my_read + 1) clobbers the hit that landed in between


def loses_atomic(another_hit_in_between: bool) -> bool:
    return another_hit_in_between and False   # the DB adds to the current value, so nothing is lost
