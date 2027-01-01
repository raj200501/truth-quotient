"""What lease_rule.py should be: never."""


def revives(held: int, ttl: int, mine: int) -> bool:
    return False


def revives_checked(held: int, ttl: int, mine: int) -> bool:
    return False
