"""Why a Redis stream consumer group loses no message when a consumer crashes (redis-py): a message is acknowledged only after it is processed, so a crash before the ack leaves it on the pending list for another consumer to reclaim, rather than dropping it.

  tq debt docs/debt/stream_rule.py --against docs/debt/stream_never.py

`crashed_before_ack` is whether the consumer crashed after reading a message but before acknowledging it.
`loses_on_crash` is the real order (process, then ack): on a crash before the ack the message is still pending, so it is redelivered, not lost.  `loses_on_crash_ack_first` acknowledges (removes) the message before processing it: a crash then loses it, because it is already gone from the pending list."""


def loses_on_crash(crashed_before_ack: bool) -> bool:
    removed_from_pending = False       # not acked yet, so still pending and reclaimable
    return crashed_before_ack and removed_from_pending


def loses_on_crash_ack_first(crashed_before_ack: bool) -> bool:
    removed_from_pending = True        # acked/removed before processing
    return crashed_before_ack and removed_from_pending
