"""What crdt_rule.py should be: two replicas that saw the same updates never diverge."""


def diverges_total_order(a_wins: bool) -> bool:
    return False


def diverges_last_writer(a_wins: bool) -> bool:
    return False
