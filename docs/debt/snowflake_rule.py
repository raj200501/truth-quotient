"""Does the next sequence of snowflake-id-toolkit's generator still fit, if the last one did (0 to most)?  A sequence of n + 1 is more than `most` if n >= most.

  tq debt docs/debt/snowflake_rule.py --against docs/debt/snowflake_never.py

`spills` is as version 0.6.0 has it: if the last one of a millisecond was used, it waits for the next millisecond and then adds one.  `spills_fixed` begins anew."""


def spills(now: int, last: int, sequence: int, most: int) -> bool:
    if sequence < 0 or sequence > most:
        return False
    if now > last:
        return 0 > most
    return sequence >= most


def spills_fixed(now: int, last: int, sequence: int, most: int) -> bool:
    if sequence < 0 or sequence > most:
        return False
    if now > last or sequence == most:
        return 0 > most
    return sequence >= most
