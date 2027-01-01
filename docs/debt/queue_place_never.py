"""What queue_place.py should be: no job is lost."""


def loses(saved: int, tail: int, oldest: int, busy: int) -> bool:
    return False


def loses_fixed(saved: int, tail: int, oldest: int, busy: int) -> bool:
    return False


def loses_get(saved: int, tail: int) -> bool:
    return False
