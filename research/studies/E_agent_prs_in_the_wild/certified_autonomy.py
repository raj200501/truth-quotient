"""E6. Risk-controlled autonomy limits: an online fast-lane controller with random sentinel audits, replayed on real PRs.

E5 showed that, offline and with every label visible, a deployment's outcome record can pick a fast lane of agent PRs
with less than half the baseline failure rate. A real fast lane removes the labels it needs: PRs that skip review stop
generating review feedback, so both the record and the lane's own risk become invisible. This study replays the AIDev
stream in time order with a controller that only sees what it would see in production.

Controller (one "deployment" = agent x repo):
  - Before the start date every PR is reviewed normally (full labels): a team connects the tool and imports history.
  - At PR open: the PR enters the fast lane if its key (deployment, or product for the comparison) has at least K_MIN
    observed PRs with feedback and its risk score, computed from observed outcomes only, is at or below the current
    threshold theta.
  - A random sentinel fraction pi of fast-lane PRs is still fully reviewed. Non-sentinel fast-lane PRs are invisible to
    the controller and add nothing to any record. Sentinel PRs enter records with weight 1/pi (Horvitz-Thompson).
  - Every 14 days the controller re-chooses theta from a fixed grid (quantiles of the pre-start score distribution),
    using PRs that opened in a trailing 56-day window ending LAG days before the checkpoint and closed before it.
    For each candidate theta it bounds the candidate lane's per-PR failure rate: fully observed PRs form one stratum
    (exact binomial upper bound), lane PRs are estimated from their sentinel sample (exact binomial upper bound), each
    at delta/2, combined by stratum size. Candidates are tested in fixed sequence from the most conservative theta
    with at least NMIN candidates upward (learn-then-test style); the largest theta whose bound is at or below the
    target tau is used until the next checkpoint. If none passes, the lane closes.

Protocol (to avoid tuning on the evaluation data):
  - DEV replay: controller starts 2025-08-01, evaluated Aug-Dec 2025. Design choices (risk score, LAG, NMIN) are
    picked there by a rule fixed in advance: among designs whose dev lane failure rate is at or below tau, take the
    one with the largest dev coverage (canonical setting tau=2.5%, pi=10%).
  - TEST replay: frozen design, controller starts 2026-01-01 with history imported, evaluated Jan-Mar 2026, for every
    tau, pi and signal.
  - v0 (the first design tried, before the dev/test split) is reported too: it overshot its target; see `v0` below.

Outcome: "failure" = a human-reported failure on the PR (AIDev labels). For fast-lane PRs that were not sentinels,
that failure is an ESCAPE: in production nobody would have reviewed them. Evaluation uses the full historical labels;
the controller never sees them.
Signals compared with the same machinery: deployment record, product record (agent across repos), the agent's own
claim (lane = PRs asserting tests pass / verified; the controller can only open or close it). Also: a set-and-forget
lane (theta fixed at the start, no sentinels, never re-tested) and the best static theta in hindsight (oracle).
Output: results/certified_autonomy.json
"""
import json, os, sys, itertools
import numpy as np
import pandas as pd
from scipy.stats import beta as beta_dist

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from track_record import A, OUT  # noqa: E402

DAY = 86400
TS = lambda s: int(pd.Timestamp(s, tz="UTC").timestamp())  # noqa: E731
STEP, WINDOW = 14 * DAY, 56 * DAY
K_MIN = 5
DELTA = 0.05


def cp_upper(x, n, d):
    if n <= 0 or x >= n:
        return 1.0
    return float(beta_dist.ppf(1 - d, x + 1, n - x))


def load():
    X = pd.read_parquet("data/cache/E/e4_features.parquet",
                        columns=["agent", "repo_url", "created_t", "closed_t", "merged", "has_human_feedback", "fail", "c_assure"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    X["dep"] = pd.factorize(X.agent + "||" + X.repo_url)[0]
    X["agt"] = pd.factorize(X.agent)[0]
    return X


def score_fn(name, f_fb, f_pr, m):
    if name == "mix":
        return f_fb - 0.5 * m
    if name == "f_fb":
        return f_fb
    return f_pr


def simulate(X, signal, tau, pi, start, end, score="mix", lag=0, nmin=200, seed=1, mode="controller", record_mode="ht"):
    """mode: 'controller' (re-tested every 14 days, sentinels) or 'static' (theta set once at start, never re-tested,
    no sentinels). signal in {'dep', 'agt', 'claim'}."""
    n = len(X)
    u = np.random.default_rng(seed).random(n)
    created, closed = X.created_t.values, X.closed_t.values
    merged, fb, fail = X.merged.values.astype(float), X.has_human_feedback.values.astype(float), X.fail.values.astype(float)
    assure = X.c_assure.values.astype(bool)
    key = X[signal].values if signal in ("dep", "agt") else X.dep.values
    nk = int(key.max()) + 1
    pre = created < start
    g_m = merged[pre].mean(); g_ffb = fail[pre].sum() / fb[pre].sum(); g_fpr = fail[pre].mean()
    obs_n, obs_m, obs_fb, obs_f = ([0.0] * nk for _ in range(4))
    risk = np.full(n, np.nan); elig = np.zeros(n, bool); inlane = np.zeros(n, bool); sentinel = np.zeros(n, bool)
    eff_pi = pi if mode == "controller" else 0.0

    ckpts = np.arange(start, end, STEP)
    ev_t = np.concatenate([ckpts, created, closed])
    ev_k = np.concatenate([np.full(len(ckpts), -1), np.zeros(n, int), np.ones(n, int)])
    ev_i = np.concatenate([np.arange(len(ckpts)), np.arange(n), np.arange(n)])
    order = np.lexsort((ev_i, ev_k, ev_t)).tolist()
    ev_t, ev_k, ev_i = ev_t.tolist(), ev_k.tolist(), ev_i.tolist()
    created_l, merged_l, fb_l, fail_l = created.tolist(), merged.tolist(), fb.tolist(), fail.tolist()
    key_l, u_l, assure_l = key.tolist(), u.tolist(), assure.tolist()
    inlane_l = [False] * n
    theta, lane_open, grid, timeline = -np.inf, False, None, []

    def choose(t):
        """Bound each candidate lane on the lagged trailing window; fixed-sequence from conservative to permissive."""
        w = (created >= t - lag - WINDOW) & (created < t - lag) & (closed < t)
        if signal == "claim":
            masks = [(np.inf, w & assure)]
        else:
            masks = ((th, w & elig & (risk <= th)) for th in grid)
        chosen = None
        for th, cm in masks:
            a = cm & ~inlane; b = cm & inlane; s = b & sentinel
            n_a, x_a, N_b, n_b, x_b = int(a.sum()), int(fail[a].sum()), int(b.sum()), int(s.sum()), int(fail[s].sum())
            tot = n_a + N_b
            if tot < nmin:
                if chosen is None:
                    continue
                break
            U_a = cp_upper(x_a, n_a, DELTA / 2) if n_a else 0.0
            U_b = cp_upper(x_b, n_b, DELTA / 2) if N_b else 0.0
            ucb = (n_a * U_a + N_b * U_b) / tot
            if ucb <= tau:
                chosen = (th, ucb, tot)
            else:
                break
        return chosen

    for j in order:
        t, k, i = ev_t[j], ev_k[j], ev_i[j]
        if k == -1:
            if grid is None:   # fixed grid from the pre-start score distribution of eligible PRs (label-free for the eval period)
                pm = (created < start) & elig
                grid = np.unique(np.quantile(risk[pm], np.linspace(0.01, 0.9, 60))) if signal != "claim" else []
            if mode == "static" and timeline:
                timeline.append({"t": int(t), **{k2: timeline[0][k2] for k2 in ("lane_open", "theta", "ucb", "n_window")}})
                continue
            c = choose(t)
            lane_open, theta = (c is not None), (c[0] if c else -np.inf)
            timeline.append({"t": int(t), "lane_open": lane_open, "theta": None if c is None or not np.isfinite(c[0]) else float(c[0]),
                             "ucb": None if c is None else round(c[1], 5), "n_window": None if c is None else c[2]})
        elif k == 0:
            kk = key_l[i]
            f_fb = (obs_f[kk] + A * g_ffb) / (obs_fb[kk] + A)
            f_pr = (obs_f[kk] + A * g_fpr) / (obs_n[kk] + A)
            m = (obs_m[kk] + A * g_m) / (obs_n[kk] + A)
            r_i = score_fn(score, f_fb, f_pr, m); e_i = obs_fb[kk] >= K_MIN
            risk[i] = r_i; elig[i] = e_i
            if lane_open and start <= created_l[i] < end:
                go = assure_l[i] if signal == "claim" else (e_i and r_i <= theta)
                if go:
                    inlane[i] = True; inlane_l[i] = True; sentinel[i] = u_l[i] < eff_pi
        else:
            if not inlane_l[i] or record_mode == "full":   # 'full' = diagnostic: records see every label (not deployable)
                wgt = 1.0
            else:
                wgt = (1.0 / eff_pi) if (eff_pi > 0 and u_l[i] < eff_pi) else 0.0
            if wgt:
                kk = key_l[i]
                obs_n[kk] += wgt; obs_m[kk] += wgt * merged_l[i]; obs_fb[kk] += wgt * fb_l[i]; obs_f[kk] += wgt * fail_l[i]
    return inlane, sentinel, timeline


def evaluate(X, inlane, sentinel, tau, start, end, timeline=None):
    cr = X.created_t.values
    test = (cr >= start) & (cr < end)
    fail = X.fail.values.astype(bool)
    lane = inlane & test
    esc = lane & ~sentinel
    n_test = int(test.sum())
    months = pd.to_datetime(X.created_t, unit="s").dt.to_period("M").astype(str).values
    per_month = []
    for mo in sorted(set(months[test])):
        mm = test & (months == mo); L = mm & lane
        per_month.append({"month": mo, "coverage": round(float(L.sum() / mm.sum()), 4),
                          "lane_fail_per_pr": round(float(fail[L].mean()), 4) if L.sum() else None, "n_lane": int(L.sum()),
                          "month_fail_per_pr": round(float(fail[mm].mean()), 4)})
    out = {"coverage": round(float(lane.sum() / n_test), 4),
           "lane_fail_per_pr": round(float(fail[lane].mean()), 4) if lane.sum() else None,
           "rest_fail_per_pr": round(float(fail[test & ~lane].mean()), 4),
           "period_fail_per_pr": round(float(fail[test].mean()), 4),
           "reviews_skipped_share": round(float(esc.sum() / n_test), 4),
           "sentinel_reviews": int((lane & sentinel).sum()),
           "escaped_failures": int(fail[esc].sum()),
           "escaped_share_of_all_failures": round(float(fail[esc].sum() / fail[test].sum()), 4),
           "escapes_per_1000_prs": round(1000 * float(fail[esc].sum() / n_test), 2),
           "months_over_target": sum(1 for p in per_month if p["lane_fail_per_pr"] is not None and p["lane_fail_per_pr"] > tau),
           "months": per_month}
    if timeline is not None:
        # calibration of each 14-day period: realized lane failure per PR vs the bound that opened it
        per = []
        for c in timeline:
            if not c["lane_open"]:
                continue
            L = lane & (cr >= c["t"]) & (cr < c["t"] + STEP)
            if L.sum() >= 50:
                per.append({"t": c["t"], "ucb": c["ucb"], "realized": round(float(fail[L].mean()), 4), "n": int(L.sum())})
        out["periods_open"] = len(per)
        out["periods_realized_over_tau"] = sum(p["realized"] > tau for p in per)
        out["periods"] = per
    return out


def oracle(X, tau, start, end, score="mix"):
    """Best static theta in hindsight, every label visible, full-label records (E5 features)."""
    cr = X.created_t.values
    test = (cr >= start) & (cr < end)
    pre = cr < start
    R = pd.read_parquet("data/cache/E/e4_features.parquet", columns=["created_t", "closed_t", "dep_n", "dep_merged", "dep_fb", "dep_fail"])
    R = R.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    g_m = X.merged.values[pre].mean(); g_ffb = X.fail.values[pre].sum() / X.has_human_feedback.values[pre].sum(); g_fpr = X.fail.values[pre].mean()
    f_fb = (R.dep_fail + A * g_ffb) / (R.dep_fb + A); f_pr = (R.dep_fail + A * g_fpr) / (R.dep_n + A); m = (R.dep_merged + A * g_m) / (R.dep_n + A)
    risk = score_fn(score, f_fb, f_pr, m).values
    elig = (R.dep_fb >= K_MIN).values
    fail = X.fail.values.astype(bool)
    grid = np.unique(np.quantile(risk[elig & test], np.linspace(0.005, 0.95, 400)))
    best = {"coverage": 0.0, "lane_fail_per_pr": None}
    for th in grid:
        L = test & elig & (risk <= th)
        if L.sum() >= 200 and fail[L].mean() <= tau and L.sum() / test.sum() > best["coverage"]:
            best = {"coverage": round(float(L.sum() / test.sum()), 4), "lane_fail_per_pr": round(float(fail[L].mean()), 4)}
    return best


def summary(ev):
    return {k: v for k, v in ev.items() if k not in ("months", "periods")}


if __name__ == "__main__":
    X = load()
    res = {"n_prs": int(len(X)), "design_fixed": {"checkpoint_days": 14, "window_days": 56, "k_min": K_MIN, "delta": DELTA,
           "grid": "60 quantiles (1%-90%) of the pre-start score among eligible PRs"}}

    # ---- v0: the first design tried (score=mix, no lag, nmin=200), full Oct-Mar period. Reported for transparency. ----
    s0, e0 = TS("2025-10-01"), TS("2026-04-01")
    inl, sen, tl = simulate(X, "dep", 0.025, 0.1, s0, e0, score="mix", lag=0, nmin=200)
    res["v0"] = {"note": "first design, before the dev/test split; overshot its target, which motivated the lag (right-censoring: "
                         "failing PRs close later, so a window of already-closed PRs under-counts failures) and the protocol below",
                 "tau": 0.025, "pi": 0.1, **summary(evaluate(X, inl, sen, 0.025, s0, e0, tl))}
    print("v0", res["v0"])

    # ---- DEV: pick score, lag and nmin on Aug-Dec 2025 only ----
    sd, ed = TS("2025-08-01"), TS("2026-01-01")
    dev = []
    for score, lag, nmin in itertools.product(["mix", "f_fb", "f_pr"], [0, 14, 28], [500, 2000]):
        inl, sen, tl = simulate(X, "dep", 0.025, 0.1, sd, ed, score=score, lag=lag * DAY, nmin=nmin)
        ev = evaluate(X, inl, sen, 0.025, sd, ed, tl)
        r = {"score": score, "lag_days": lag, "nmin": nmin, **summary(ev)}
        dev.append(r)
        print("dev", score, lag, nmin, "cov", ev["coverage"], "lane", ev["lane_fail_per_pr"], "months>tau", ev["months_over_target"],
              "periods>tau", ev.get("periods_realized_over_tau"), "/", ev.get("periods_open"))
    ok = [d for d in dev if d["lane_fail_per_pr"] is not None and d["lane_fail_per_pr"] <= 0.025]
    pick = max(ok, key=lambda d: d["coverage"]) if ok else min(dev, key=lambda d: (d["lane_fail_per_pr"] or 1))
    design = {"score": pick["score"], "lag": pick["lag_days"] * DAY, "nmin": pick["nmin"]}
    res["dev"] = {"period": "2025-08-01 to 2025-12-31", "selection_rule": "largest dev coverage among designs with dev lane failure <= tau (tau=2.5%, pi=10%)",
                  "candidates": dev, "picked": {"score": pick["score"], "lag_days": pick["lag_days"], "nmin": pick["nmin"]}}
    print("PICKED", res["dev"]["picked"])

    # ---- TEST: frozen design, Jan-Mar 2026 ----
    st, et = TS("2026-01-01"), TS("2026-04-01")
    test = (X.created_t.values >= st) & (X.created_t.values < et)
    res["test"] = {"period": "2026-01-01 to 2026-03-31", "n_prs": int(test.sum()),
                   "base_fail_per_pr": round(float(X.fail.values[test].mean()), 4), "runs": []}
    for tau in [0.02, 0.025, 0.03]:
        orc = oracle(X, tau, st, et, score=design["score"])
        res["test"]["runs"].append({"policy": "oracle: best static lane in hindsight, all labels visible", "tau": tau, **orc})
        inl, sen, tl = simulate(X, "dep", tau, 0.0, st, et, mode="static", **design)
        ev = evaluate(X, inl, sen, tau, st, et, tl)
        res["test"]["runs"].append({"policy": "set-and-forget: deployment record, theta fixed on Jan 1, no sentinels", "tau": tau, **summary(ev)})
        print(f"tau {tau} oracle {orc} | static cov {ev['coverage']} lane {ev['lane_fail_per_pr']} months>tau {ev['months_over_target']}")
        for pi in [0.05, 0.1, 0.2]:
            for signal, name in [("dep", "deployment record"), ("agt", "product record"), ("claim", "agent's own claim")]:
                inl, sen, tl = simulate(X, signal, tau, pi, st, et, **design)
                ev = evaluate(X, inl, sen, tau, st, et, tl)
                r = {"policy": f"controller: {name}", "tau": tau, "pi": pi, **summary(ev), "periods": ev.get("periods")}
                res["test"]["runs"].append(r)
                print(f"tau {tau} pi {pi} {name:18s} cov {ev['coverage']:.3f} lane {ev['lane_fail_per_pr']} esc/1k {ev['escapes_per_1000_prs']} "
                      f"skipped {ev['reviews_skipped_share']:.3f} months>tau {ev['months_over_target']} periods>tau {ev.get('periods_realized_over_tau')}/{ev.get('periods_open')}")
    json.dump(res, open(os.path.join(OUT, "certified_autonomy.json"), "w"), indent=1)
