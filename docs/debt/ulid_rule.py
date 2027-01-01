"""What a monotonic ULID generator does when two ids are made in a row (python-ulid, ulid-py): the later one always sorts after the earlier one, because on the same millisecond the randomness is incremented, not drawn fresh.

  tq debt docs/debt/ulid_rule.py --against docs/debt/ulid_never.py

`later_ts_bigger` is whether the second id's millisecond is larger, `same_ts` whether the two share a millisecond.  A ULID sorts by its millisecond first, then by its randomness.
`sorts_wrong` is the real rule: on the same millisecond the randomness is incremented, so the later id's randomness is always bigger; the later id can never sort before the earlier one (unless the clock went backwards, which is not this generator's concern).  `sorts_wrong_fresh` is a generator that draws fresh randomness on the same millisecond: then the later id's randomness may be smaller, and it can sort before the earlier one."""


def sorts_wrong(later_ts_bigger: bool, same_ts: bool) -> bool:
    later_rand_bigger = True                      # incremented: strictly bigger on the same millisecond
    went_back = (not later_ts_bigger) and (not same_ts)
    later_is_bigger = later_ts_bigger or (same_ts and later_rand_bigger)
    return (not went_back) and (not later_is_bigger)


def sorts_wrong_fresh(later_ts_bigger: bool, same_ts: bool, later_rand_bigger: bool) -> bool:
    went_back = (not later_ts_bigger) and (not same_ts)
    later_is_bigger = later_ts_bigger or (same_ts and later_rand_bigger)
    return (not went_back) and (not later_is_bigger)
