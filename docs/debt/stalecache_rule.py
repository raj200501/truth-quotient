"""What a queryset cache must get right to not serve stale data (about django-cachalot): the cached result must carry the time the read STARTED, not the time it was stored, so a write that commits during the read makes the result look old and is not served.

  tq debt docs/debt/stalecache_rule.py --against docs/debt/stalecache_never.py

`wrote_during_read` is whether a write committed (and bumped the table's invalidation time) between the moment the read's query ran and the moment the read stored its result.
`serves_stale_settime` stamps the result with the time it is STORED (as cachalot does, in `_get_result_or_execute_query`): that time is after the write, so the stale result outranks the invalidation and is served.  `serves_stale_querystart` stamps the result with the time the query STARTED: that is before the write, so the result is older than the invalidation and is dropped."""


def serves_stale_settime(wrote_during_read: bool) -> bool:
    result_newer_than_invalidation = wrote_during_read   # stored after the write, so its stamp is newer
    return wrote_during_read and result_newer_than_invalidation


def serves_stale_querystart(wrote_during_read: bool) -> bool:
    result_newer_than_invalidation = False               # stamped at query start, before the write
    return wrote_during_read and result_newer_than_invalidation
