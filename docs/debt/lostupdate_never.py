"""What lostupdate_rule.py should be: a save never overwrites a change it did not see."""


def lost_update(version_seen: int, version_now: int) -> bool:
    return False


def lost_update_plain(version_seen: int, version_now: int) -> bool:
    return False
