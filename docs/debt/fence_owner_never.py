"""What fence_owner.py should be: never."""


def claim_breaks(status: int, owner: int, mine: int) -> bool:
    return False


def finish_breaks(status: int, owner: int, mine: int) -> bool:
    return False


def recover_breaks(status: int, owner: int, mine: int) -> bool:
    return False


def cancel_breaks(status: int, owner: int, mine: int) -> bool:
    return False


def resume_breaks(status: int, owner: int, mine: int) -> bool:
    return False


def finish_twice(status: int, owner: int, mine: int) -> bool:
    return False
