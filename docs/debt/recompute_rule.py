"""What a denormalized (computed) field does when a source changes (django-computedfields): it recomputes the value from the current source rows and stores that, rather than adjusting a kept number by a delta.

  tq debt docs/debt/recompute_rule.py --against docs/debt/recompute_never.py

`true_value` is the correct value from the current source rows, `stored` whatever was stored before.
`wrong_recompute` is the real way: it reads the sources and stores the freshly computed value, so what is stored always equals the true value.  `wrong_delta` keeps a number and adjusts it by each change's delta; if a change at the same time is missed, the stored number is left not equal to the true value."""


def wrong_recompute(true_value: int, stored: int) -> bool:
    stored_after = true_value      # recomputed from the current sources and stored
    return stored_after != true_value


def wrong_delta(true_value: int, stored: int) -> bool:
    return stored != true_value    # a kept number, not refreshed from the sources: can be left stale
