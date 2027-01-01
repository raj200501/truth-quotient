"""Why a vector clock never orders two truly concurrent events (vectorclock): it says one event is before another only if that event's clock is behind on some process and ahead on none -- so if each clock is ahead of the other somewhere, they are reported concurrent, not ordered.

  tq debt docs/debt/vclock_rule.py --against docs/debt/vclock_never.py

`a_ahead_somewhere` is whether this clock has a higher count than the other on at least one process; `b_ahead_somewhere` the reverse.
`wrongly_ordered` is the real rule: it calls this event "before" the other only when it is ahead nowhere and behind somewhere, so it never calls a concurrent pair ordered.  `wrongly_ordered_maxonly` ignores whether this clock is ahead anywhere (e.g. compares only a total), so it can call two concurrent events ordered."""


def wrongly_ordered(a_ahead_somewhere: bool, b_ahead_somewhere: bool) -> bool:
    says_before = (not a_ahead_somewhere) and b_ahead_somewhere
    return says_before and a_ahead_somewhere        # says "before" yet ahead somewhere: must never happen


def wrongly_ordered_maxonly(a_ahead_somewhere: bool, b_ahead_somewhere: bool) -> bool:
    says_before = b_ahead_somewhere                 # ignores that this clock is ahead somewhere
    return says_before and a_ahead_somewhere
