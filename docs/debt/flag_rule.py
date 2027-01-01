"""Why a feature flag stays the same for the whole of one request (django-waffle): the first time it is read, the result is stored on the request, and every later read in that request returns that stored value -- so a percentage-rollout flag can't be seen both on and off within one request.

  tq debt docs/debt/flag_rule.py --against docs/debt/flag_never.py

`first_value` is what the flag evaluates to the first time it is read in a request; `second_value` a fresh evaluation.  Each function returns whether two reads in the SAME request can disagree.
`differs_cached` is what waffle does: the first value is stored on the request and reused, so two reads always agree.  `differs_reroll` is a flag with no per-request cache: each read re-rolls the percentage, so two reads can disagree."""


def differs_cached(first_value: bool) -> bool:
    read1 = first_value
    read2 = first_value                     # the later read returns the one stored value
    return (read1 and not read2) or (read2 and not read1)


def differs_reroll(first_value: bool, second_value: bool) -> bool:
    return first_value != second_value      # each read evaluates afresh
