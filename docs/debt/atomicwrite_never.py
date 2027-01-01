"""What atomicwrite_rule.py should be: the destination file is never left half-written."""


def corrupt_inplace(crashed_mid_write: bool) -> bool:
    return False


def corrupt_atomic(crashed_mid_write: bool) -> bool:
    return False
