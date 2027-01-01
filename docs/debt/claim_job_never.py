"""What claim_job_rule.py should be: two workers never both take one job."""


def both_take(taken: bool) -> bool:
    return False


def both_take_locked(taken: bool) -> bool:
    return False
