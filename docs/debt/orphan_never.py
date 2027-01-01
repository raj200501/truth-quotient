"""What orphan_rule.py should be: never."""


def repeats(status: int, expired: int, limit: int, now: int) -> bool:
    return False


def steals(status: int, expired: int, limit: int, now: int) -> bool:
    return False


def stuck(status: int, expired: int, limit: int, now: int) -> bool:
    return False


def compare(folder):
    import datetime
    import os
    import sys
    import types
    for package in ("redis", "idem/needs", "ob/needs2", "idem/aws-lambda-powertools"):
        sys.path.insert(0, os.path.join(os.path.abspath(folder), package))
    from aws_lambda_powertools.utilities.idempotency.persistence import redis
    time, n = [0], 0
    redis.dt = types.SimpleNamespace(datetime=types.SimpleNamespace(now=lambda: datetime.datetime.fromtimestamp(time[0])))
    for status in (1, 2, 3):
        for expired in (0, 1):
            for limit in range(5):
                for now in range(1, 5):
                    time[0] = now
                    record = types.SimpleNamespace(status={1: "COMPLETED", 2: "INPROGRESS", 3: "other"}[status], is_expired=bool(expired), in_progress_expiry_timestamp=limit * 1000 or None)
                    orphan = redis.CachePersistenceLayer._is_orphan_record(None, record)
                    assert repeats(status, expired, limit, now) == (orphan and status == 1 and expired == 0)
                    assert steals(status, expired, limit, now) == (orphan and status == 2 and limit > now)
                    assert stuck(status, expired, limit, now) == (not orphan and status == 2 and limit != 0 and limit <= now)
                    assert orphan == (not (status == 1 and expired == 0) and not (status == 2 and (limit == 0 or limit > now)))
                    n += 1
    return n


if __name__ == "__main__":
    import sys
    print(f"the same as the library in all {compare(sys.argv[1])} cases that were tried")
