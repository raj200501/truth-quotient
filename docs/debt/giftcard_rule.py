"""What a safe single-use redeem does (the shape a gift card or single-use coupon needs): it marks the code redeemed only if it is still unredeemed, in one step, so two people redeeming at the same time can't both succeed.

  tq debt docs/debt/giftcard_rule.py --against docs/debt/giftcard_never.py

`redeemed` is whether the code is already marked redeemed when a request looks.
`both_redeem` is the check-then-act way (as django-coupons 1.1.0 does: a form checks `redeemed_at is None`, then a view calls `redeem()`): two requests both read it as unredeemed and both redeem.  `both_redeem_atomic` is the safe way: an `UPDATE ... WHERE redeemed_at IS NULL` that marks it redeemed in the same step, so the second sees it already redeemed."""


def both_redeem(redeemed: bool) -> bool:
    first_sees = redeemed
    second_sees = redeemed          # both read the old state before either marks it (no lock)
    first_ok = not first_sees
    second_ok = not second_sees
    return first_ok and second_ok


def both_redeem_atomic(redeemed: bool) -> bool:
    first_ok = not redeemed
    redeemed_after = True if first_ok else redeemed   # the single UPDATE marks it in the same step
    second_ok = not redeemed_after
    return first_ok and second_ok
