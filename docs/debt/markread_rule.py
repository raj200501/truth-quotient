"""Two ways to mark a notification read, and why one is safe when two devices do it at once (django-notifications-hq).

  tq debt docs/debt/markread_rule.py --against docs/debt/markread_never.py

`unread_before` is whether the notification was unread when the two devices looked.  Each function returns whether the unread tally ends up wrong after both devices mark it read.
`flag_design` is what notifications-hq does: marking read sets a flag, and the unread count is computed from the flag.  Setting the flag read twice is the same as once, so nothing goes wrong.  `counter_design` instead keeps a stored unread number and decrements it on each mark: both devices decrement for the one notification, so the number ends up too low."""


def flag_design(unread_before: bool) -> bool:
    return unread_before and False          # the flag is idempotent: two marks == one mark


def counter_design(unread_before: bool) -> bool:
    return unread_before and True           # a stored counter decremented twice for one notification
