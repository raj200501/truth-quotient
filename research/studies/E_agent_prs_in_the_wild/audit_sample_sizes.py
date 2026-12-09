"""How many independently audited agent PRs does it take to certify, or merely measure, a fast lane's escape rate?

Exact binomial arithmetic, no data. A lane is certified at target tau when the one-sided (1 - delta) Clopper-Pearson upper
bound on its per-PR failure rate, from n audited PRs, is at most tau. For a true rate p we report the n at which
certification succeeds with 80% probability, and the n needed when no failure is seen at all (the floor). For measurement
we report the n that gives a 95% interval of half-width h.
Output: results/audit_sample_sizes.json
"""
import json, os
import numpy as np
from scipy.stats import beta, binom

ROOT = os.path.dirname(os.path.abspath(__file__))
DELTA = 0.05


def cp_upper(x, n, delta=DELTA):
    return 1.0 if x >= n else float(beta.ppf(1 - delta, x + 1, n - x))


def max_failures_certifying(n, tau):
    """largest x with CP upper bound <= tau (or -1 if even x=0 fails)"""
    x = -1
    while x + 1 <= n and cp_upper(x + 1, n) <= tau:
        x += 1
    return x


def n_for_power(p, tau, power=0.8, n_max=200000):
    lo, hi = 1, n_max
    def ok(n):
        k = max_failures_certifying(n, tau)
        return k >= 0 and binom.cdf(k, n, p) >= power
    if not ok(hi):
        return None
    while lo < hi:  # power is not monotone in n step by step, so search on a grid and then refine
        mid = (lo + hi) // 2
        if ok(mid):
            hi = mid
        else:
            lo = mid + 1
    return lo


if __name__ == "__main__":
    out = {"delta": DELTA, "certify": [], "measure": []}
    for tau in [0.01, 0.025, 0.05, 0.10]:
        n0 = int(np.ceil(np.log(DELTA) / np.log(1 - tau)))
        row = {"target_tau": tau, "n_if_zero_failures": n0}
        for frac in [0.5, 0.75]:
            row[f"n_for_80pct_power_if_true_rate_is_{frac}_tau"] = n_for_power(frac * tau, tau)
        out["certify"].append(row)
    for p in [0.02, 0.05, 0.10]:
        for h in [0.01, 0.02]:
            n = int(np.ceil(1.96 ** 2 * p * (1 - p) / h ** 2))
            out["measure"].append({"true_rate": p, "half_width": h, "n_audited": n})
    # what a customer can certify: audited PRs per 56-day window at a 10% sentinel rate on a lane of 20% of its agent PRs
    out["customer_examples"] = []
    for prs_per_month in [500, 2000, 10000, 50000]:
        lane = prs_per_month * 0.2 * 56 / 30
        out["customer_examples"].append({"agent_prs_per_month": prs_per_month, "lane_prs_per_56_days": round(lane),
                                         "audited_at_10pct": round(0.1 * lane), "audited_at_100pct": round(lane)})
    json.dump(out, open(os.path.join(ROOT, "results", "audit_sample_sizes.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
