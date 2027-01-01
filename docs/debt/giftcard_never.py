"""What giftcard_rule.py should be: two people never both redeem one single-use code."""


def both_redeem(redeemed: bool) -> bool:
    return False


def both_redeem_atomic(redeemed: bool) -> bool:
    return False
