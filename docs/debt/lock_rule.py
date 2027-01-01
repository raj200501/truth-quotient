"""The locks of DiskCache's recipes: can one program take away what another one has?

  tq debt docs/debt/lock_rule.py --against docs/debt/lock_never.py
  python docs/debt/lock_rule.py FOLDER      compares them with the library

`owner` and `me` are numbers of programs, and `count` is how often the owner has the RLock; 0 means that nobody has it.
`rlock_steals`: acquire() gives it to me though another one has it.  `rlock_frees`: release() by me frees it though another one has it.  `lock_frees`: the same for Lock, whose owner is 0 if nobody has it, and which doesn't write down who has it."""


def rlock_steals(owner: int, count: int, me: int) -> bool:
    gets = me == owner or count == 0
    return gets and owner != me and count != 0


def rlock_frees(owner: int, count: int, me: int) -> bool:
    frees = me == owner and count > 0
    return frees and owner != me


def lock_frees(owner: int, me: int) -> bool:
    return owner != 0 and owner != me


def compare(folder):
    """How many cases were tried in which the library does the same"""
    import os
    import sys
    import tempfile
    import types
    sys.path.insert(0, os.path.join(os.path.abspath(folder), "lq", "diskcache"))
    import diskcache
    import diskcache.recipes as recipes

    class Waits(Exception):
        pass

    def sleep(_):
        raise Waits
    who, n = [0], 0
    recipes.os = types.SimpleNamespace(getpid=lambda: 0)
    recipes.threading = types.SimpleNamespace(get_ident=lambda: who[0])
    recipes.time = types.SimpleNamespace(sleep=sleep)
    with tempfile.TemporaryDirectory() as where:
        cache = diskcache.Cache(where)
        for owner in range(1, 4):
            for me in range(1, 4):
                who[0] = me
                for count in range(4):
                    for does, rule in (("acquire", rlock_steals), ("release", rlock_frees)):
                        cache.set("lock", (f"0-{owner}", count))
                        try:
                            getattr(recipes.RLock(cache, "lock"), does)()
                            did = True
                        except (Waits, AssertionError):
                            did = False
                        assert (did and owner != me and count != 0) == rule(owner, count, me), (does, owner, count, me)
                        n += 1
                cache.set("plain", None)
                recipes.Lock(cache, "plain").release()
                assert ("plain" not in cache and owner != me) == lock_frees(owner, me)
                n += 1
        cache.close()
    return n


if __name__ == "__main__":
    import sys
    print(f"the same as the library in all {compare(sys.argv[1])} cases that were tried")
