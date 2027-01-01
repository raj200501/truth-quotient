"""What optimistic locking does (django-concurrency): a save writes only if the row's version is still the one it read, so a save that did not see a change in between cannot overwrite it.

  tq debt docs/debt/lostupdate_rule.py --against docs/debt/lostupdate_never.py

`version_seen` is the version the saver read, `version_now` the version in the row when it goes to write.
`lost_update` is the real rule: the save writes only if `version_now == version_seen` (an `UPDATE ... WHERE version = version_seen`), so it can never overwrite a change made since it read.  `lost_update_plain` is a plain save with no version check: it always writes, so if someone changed the row in between, that change is lost."""


def lost_update(version_seen: int, version_now: int) -> bool:
    wrote = version_seen == version_now          # UPDATE ... WHERE version = version_seen
    change_in_between = version_seen != version_now
    return wrote and change_in_between


def lost_update_plain(version_seen: int, version_now: int) -> bool:
    wrote = True                                 # a plain save always writes
    change_in_between = version_seen != version_now
    return wrote and change_in_between
