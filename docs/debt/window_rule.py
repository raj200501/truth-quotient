"""Why a sliding-window rate limiter has no boundary burst (dramatiq WindowRateLimiter): it sums the current and previous buckets and caps that sum, so two adjacent buckets can't both be full -- unlike a fixed window that resets its counter at the boundary and lets a full bucket sit next to another full one.

  tq debt docs/debt/window_rule.py --against docs/debt/window_never.py

`prev_at_limit` and `curr_at_limit` are whether the previous and current one-second buckets each hold a full `limit` of grants.
`rolling_over_fixed` is a fixed window: it checks only the current bucket and resets at the boundary, so adjacent buckets can each reach the limit and a rolling window covering both holds twice the limit.  `rolling_over_sliding` sums the two buckets and caps the sum, so they can't both be full and a rolling window never exceeds the limit."""


def rolling_over_fixed(prev_at_limit: bool, curr_at_limit: bool) -> bool:
    return prev_at_limit and curr_at_limit                  # both adjacent buckets full -> 2x over the rolling window


def rolling_over_sliding(prev_at_limit: bool, curr_at_limit: bool) -> bool:
    return prev_at_limit and curr_at_limit and False        # the summed cap stops both being full at once
