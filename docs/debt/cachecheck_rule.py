"""Two ways a queryset cache can decide a stored result is still good, and why one serves stale data and the other does not (django-cachalot vs django-cacheops).

  tq debt docs/debt/cachecheck_rule.py --against docs/debt/cachecheck_never.py

`wrote_during_read` is whether a write committed (changing the table's stamp) between the read's query running and its result being stored.
`serves_stale_timecompare` keeps the result if its time is at least the table's invalidation time (as cachalot does): a result stored after the write has a newer time, so it is served -- stale.  `serves_stale_stampvalue` keeps the result only if the exact table stamp it recorded still equals the current stamp (as cacheops does): a write changes the stamp, so the recorded one no longer matches and the result is dropped."""


def serves_stale_timecompare(wrote_during_read: bool) -> bool:
    result_time_ge_invalidation = wrote_during_read    # stored after the write, so its time is newer
    return wrote_during_read and result_time_ge_invalidation


def serves_stale_stampvalue(wrote_during_read: bool) -> bool:
    recorded_stamp_still_current = not wrote_during_read   # a write changed the stamp, so it no longer matches
    return wrote_during_read and recorded_stamp_still_current
