"""Who owns a workflow in DBOS: a comment in its code says that "the owner check alone implies PENDING".  Is that so, after each thing that can be done to a workflow?

  tq debt docs/debt/fence_owner.py --against docs/debt/fence_owner_never.py

`status` is 0 enqueued, 1 pending, 2 success, 3 cancelled; `owner` is the token of who works on it, 0 for nobody, and `mine` that of who calls, which is never 0.  A workflow is right if it has an owner just when it is pending.
Each function says whether a workflow that was right isn't after it; check_dbos.py compares what they do with the library.  `finish_twice` says whether a workflow that is done can be finished once more."""


def claim_breaks(status: int, owner: int, mine: int) -> bool:
    if mine == 0 or owner != 0 and status != 1 or owner == 0 and status == 1:
        return False
    after = status
    whose = owner
    if status == 0:
        after = 1
        whose = mine
    return whose != 0 and after != 1 or whose == 0 and after == 1


def finish_breaks(status: int, owner: int, mine: int) -> bool:
    if mine == 0 or owner != 0 and status != 1 or owner == 0 and status == 1:
        return False
    after = status
    whose = owner
    if owner == mine:
        after = 2
        whose = 0
    return whose != 0 and after != 1 or whose == 0 and after == 1


def recover_breaks(status: int, owner: int, mine: int) -> bool:
    if mine == 0 or owner != 0 and status != 1 or owner == 0 and status == 1:
        return False
    after = status
    whose = owner
    if status == 1:
        after = 0
        whose = 0
    return whose != 0 and after != 1 or whose == 0 and after == 1


def cancel_breaks(status: int, owner: int, mine: int) -> bool:
    if mine == 0 or owner != 0 and status != 1 or owner == 0 and status == 1:
        return False
    after = status
    whose = owner
    if status != 2 and status != 3:
        after = 3
        whose = 0
    return whose != 0 and after != 1 or whose == 0 and after == 1


def resume_breaks(status: int, owner: int, mine: int) -> bool:
    if mine == 0 or owner != 0 and status != 1 or owner == 0 and status == 1:
        return False
    after = status
    whose = owner
    if status != 2:
        after = 0
        whose = 0
    return whose != 0 and after != 1 or whose == 0 and after == 1


def finish_twice(status: int, owner: int, mine: int) -> bool:
    if mine == 0 or owner != 0 and status != 1 or owner == 0 and status == 1:
        return False
    return owner == mine and status == 2
