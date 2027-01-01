"""What a distributed lock's release does (python-redis-lock, sherlock): it deletes the key only if the value stored is this worker's id.

  tq debt docs/debt/release_rule.py --against docs/debt/release_never.py

`held` is the id that is stored (0 if the key is gone), and `mine` the id of the worker that calls release, never 0.
`frees_other` is as a release that doesn't look at the id (deletes whatever is there): it frees a key that is now another worker's.  `frees_other_fixed` is the real one, which deletes only if `held == mine`."""


def frees_other(held: int, mine: int) -> bool:
    after = 0
    return held != 0 and held != mine and after != held


def frees_other_fixed(held: int, mine: int) -> bool:
    after = held
    if held == mine:
        after = 0
    return held != 0 and held != mine and after != held
