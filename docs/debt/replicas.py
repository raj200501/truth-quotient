"""Rules by which replicas decide between updates, right ones and the usual mistakes, for `tq converge`."""


def high_water_mark(mine: int, other: int) -> int:
    return max(mine, other)


def add_up(mine: int, other: int) -> int:   # a counter that is sent twice counts twice
    return mine + other


def newest(ts: int, node: str, other_ts: int, other_node: str) -> bool:
    return (ts, node) > (other_ts, other_node)


def newest_no_tie_break(ts: int, node: str, other_ts: int, other_node: str) -> bool:
    return ts > other_ts


def newest_or_same(ts: int, node: str, other_ts: int, other_node: str) -> bool:
    return ts >= other_ts


def delete_wins(ts: int, deleted: bool, other_ts: int, other_deleted: bool) -> bool:
    if ts == other_ts:
        return deleted and not other_deleted
    return ts > other_ts


def within_clock_skew(ts: int, node: str, other_ts: int, other_node: str) -> bool:   # two writes at about the same time by one node: a tie
    if ts > other_ts + 1:
        return True
    if other_ts > ts + 1:
        return False
    return node > other_node
