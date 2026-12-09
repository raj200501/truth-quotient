"""E8. Can one organisation hold an escape budget on its own agent PRs? (pre-registered: E8_PREREG.md)

E6b (`autonomy_controller.py`, imported read-only) held B = 2.5 escapes per 1,000 PRs on the full public stream with
CERT/product/on. E8 replays that design per organisation (owner = repo_url.split('/')[-2]):
  D1 ISOLATED       E6b's CERT/product/on on the organisation's PRs alone, with E6b's global grid and prior g.
  D2 NETWORK SLICE  one full-stream CERT/product/on run per audit draw; each organisation keeps its lane decisions.
  D3 NETWORK + STOP D2 plus a local burn-rate stop on the organisation's own audits (K = 2 primary, K = 1 secondary).
  D4 ISOLATED, pi   D1 with pi = 0.20 and 0.30 (exploratory).
Audit draws: seed s gives np.random.default_rng(s).random(n) over the full sorted stream (seed 1 = E6's draw), so a PR
has the same uniform in every design. Seeds 1..50.
Run from the repo root: nice python research/studies/E_agent_prs_in_the_wild/org_controller.py [--profile N]
Output: results/org_controller.json
"""
import sys
sys.dont_write_bytecode = True
import hashlib, json, os, time, warnings  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import autonomy_controller as ac  # noqa: E402  (E6b module, used read-only)
from autonomy_controller import (A, K_MIN, DELTA, DAY, STEP, WINDOW, LAG, CERT_SPLIT, NMIN_LAB, NMIN_COUNT, PROB_N,  # noqa: E402
                                 PROB_P, G_K, LEVELS, TS, TEST_END, cp_vec, fixed_sequence, evaluate, day)

OUTF = os.path.join(ac.OUT, "org_controller.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E8_PREREG.md"
START = TS("2026-01-01")
END = TEST_END                                    # PRs opened 2026-01-01 .. 2026-03-31
B0, PI0 = 2.5, 0.1
B_EXPL = (5.0, 10.0)
PI_D4 = (0.2, 0.3)
K_PRIMARY, K_SECONDARY = 2.0, 1.0
FOCAL_MIN, SEC_MIN = 500, 300
SEEDS = list(range(1, 51))
VOL_BANDS = [("300-499", 300, 500), ("500-999", 500, 1000), ("1000-1999", 1000, 2000), (">=2000", 2000, 10 ** 9)]
GUARD, PROB = "product", True                     # E6b's selected design CERT/product/on
T0 = time.time(); C0 = time.process_time()
warnings.filterwarnings("ignore", category=RuntimeWarning)   # empty periods in small streams give nan (handled)


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------- events and simulator
def events_local(S, start, end):
    """ac.events with a cache held by the stream itself (ac._EV is keyed by (start, end) only, so sub-streams must
    not share it). Same event order: checkpoint, then opens, then closes at equal times, ties by row index."""
    cache = S.setdefault("_ev", {})
    if (start, end) not in cache:
        n = S["n"]; ck = np.arange(start, end, STEP)
        ev_t = np.concatenate([ck, S["created"], S["closed"]])
        ev_k = np.concatenate([np.full(len(ck), -1), np.zeros(n, np.int64), np.ones(n, np.int64)])
        ev_i = np.concatenate([np.arange(len(ck)), np.arange(n), np.arange(n)])
        o = np.lexsort((ev_i, ev_k, ev_t))
        m = int(np.searchsorted(ev_t[o], end, side="left"))
        o = o[:m]
        cache[(start, end)] = (ev_t[o].tolist(), ev_k[o].tolist(), ev_i[o].tolist())
    return cache[(start, end)]


def simulate_inj(S, lab, start, end, pi, B, guard="product", prob=True, gvals=None, g_ffb=None):
    """Copy of the CERT family of ac.simulate (record_mode 'ht'), with the grid's 60 quantile values (gvals) and the
    prior g injected. gvals=None / g_ffb=None compute them from the stream as ac.simulate does."""
    created, closed, agt = S["created"], S["closed"], S["agt"]
    fail, f7 = lab["fail"], lab["f7"]
    n, nk, npd = S["n"], S["nk"], S["npd"]
    pre = created < start
    if g_ffb is None:
        g_ffb = lab["failf"][pre].sum() / lab["fbf"][pre].sum()
    Ag = A * g_ffb
    eff_pi = pi
    budget = B / 1000.0
    risk = np.full(n, np.nan); elig = np.zeros(n, bool)
    inlane = np.zeros(n, bool); aud = np.zeros(n, bool); probf = np.zeros(n, bool)
    obs_fb, obs_f, nlane = [0.0] * nk, [0.0] * nk, [0] * nk
    inlane_l, wgt_l = [False] * n, [0.0] * n
    created_l, key_l, u_l, fail_l, fb_l = S["created_l"], S["dep_l"], S["u_l"], lab["fail_l"], lab["fb_l"]
    ctl = {"grid": None, "gvals": None}
    timeline = []

    def stats(t):
        w = (created >= t - LAG - WINDOW) & (created < t - LAG) & (closed < t)
        we = np.flatnonzero(w & elig)
        we = we[np.argsort(risk[we], kind="stable")]
        r = risk[we]
        L, P, Au, F = inlane[we], probf[we], aud[we], fail[we]
        a, b, c = ~L, L & ~P, L & P
        cols = np.column_stack([a, a & F, b, b & Au, b & Au & F, c, c & Au, c & Au & F]).astype(np.int64)
        cum = np.vstack([np.zeros((1, 8), np.int64), np.cumsum(cols, axis=0)])
        k = np.searchsorted(r, ctl["grid"], side="right")
        return w, int(w.sum()), we, k, cum[k]

    def guard_factor(t, w, we, k, g):
        rec = (created >= t - 21 * DAY) & (created < t - 7 * DAY) & ~inlane
        win = w & ~inlane
        if g == "all":
            n_win = int(win.sum()); p_win = int((win & f7).sum()) / n_win if n_win else 0.0
            x_rec, n_rec = int((rec & f7).sum()), int(rec.sum())
            R = (x_rec + G_K) / (n_rec * p_win + G_K)
            return np.full(len(k), max(1.0, R)), {"R": R, "x_rec": x_rec, "n_rec": n_rec, "p_win": p_win}
        xr = np.bincount(agt[rec & f7], minlength=npd); nr = np.bincount(agt[rec], minlength=npd)
        xw = np.bincount(agt[win & f7], minlength=npd); nw = np.bincount(agt[win], minlength=npd)
        pw = np.divide(xw, nw, out=np.zeros(npd), where=nw > 0)
        Rp = (xr + G_K) / (nr * pw + G_K)
        oh = np.zeros((len(we), npd)); oh[np.arange(len(we)), agt[we]] = 1.0
        comp = np.vstack([np.zeros((1, npd)), np.cumsum(oh, axis=0)])[k]
        tot = comp.sum(axis=1)
        Rj = np.where(tot > 0, (comp @ Rp) / np.maximum(tot, 1.0), 1.0)
        return np.maximum(1.0, Rj), {"R_product": {S["pname"][p]: float(Rp[p]) for p in range(npd)}}

    def cert_choose(t, pi_b, g):
        w, N_w, we, k, s = stats(t)
        n_a, x_a, N_b, n_b, x_b, N_c, n_c, x_c = s.T
        d = DELTA / CERT_SPLIT
        U_a = np.where(n_a > 0, cp_vec(x_a, n_a, d), 0.0)
        U_b = np.where(N_b > 0, cp_vec(x_b, n_b, d), 0.0)
        U_c = np.where(N_c > 0, cp_vec(x_c, n_c, d), 0.0)
        E = ((1 - pi_b) * (n_a * U_a + N_b * U_b) + (1 - PROB_P) * N_c * U_c) / N_w   # N_w = 0: nan, never tested
        factor, ginfo = guard_factor(t, w, we, k, g) if g != "none" else (np.ones(len(E)), {})
        E = E * factor
        nlab = n_a + n_b + n_c if NMIN_COUNT == "labelled" else n_a + N_b + N_c
        tested = nlab >= NMIN_LAB
        j = fixed_sequence(E <= budget, tested)
        ft = np.flatnonzero(tested)
        j0 = int(ft[0]) if len(ft) else None
        info = {"bound": None if j is None else float(E[j]), "guard_factor": float(factor[j if j is not None else (j0 or 0)]),
                "n_tested_candidates": int(tested.sum()), "first_tested_bound": None if j0 is None else float(E[j0]),
                "n_labelled": None if j is None else int(n_a[j] + n_b[j] + n_c[j]),
                "lane_prs_in_window": None if j is None else int(N_b[j] + N_c[j]), "N_w": N_w, **ginfo}
        return j, info

    def checkpoint(t):
        if ctl["grid"] is None:
            if gvals is None:
                pm = (created < start) & elig
                ctl["gvals"] = np.quantile(risk[pm], LEVELS)
            else:
                ctl["gvals"] = np.asarray(gvals, dtype=float)
            ctl["grid"] = np.unique(ctl["gvals"])
        grid = ctl["grid"]
        rec = {"t": int(t), "date": day(t)}
        j, info = cert_choose(t, eff_pi, guard)
        theta = None if j is None else float(grid[j])
        rec.update({"lane_open": theta is not None, "theta": theta, **info})
        timeline.append(rec)
        return theta

    theta = None
    ev_t, ev_k, ev_i = events_local(S, start, end)
    for t, k, i in zip(ev_t, ev_k, ev_i):
        if k == 0:
            kk = key_l[i]
            ofb = obs_fb[kk]
            r_i = (obs_f[kk] + Ag) / (ofb + A)
            e_i = ofb >= K_MIN
            risk[i] = r_i; elig[i] = e_i
            if theta is not None and e_i and r_i <= theta and start <= created_l[i] < end:
                inlane[i] = True; inlane_l[i] = True
                if prob and nlane[kk] < PROB_N:
                    probf[i] = True; p_i = PROB_P
                else:
                    p_i = eff_pi
                nlane[kk] += 1
                if u_l[i] < p_i:
                    aud[i] = True; wgt_l[i] = 1.0 / p_i
        elif k == 1:
            wgt = 1.0 if not inlane_l[i] else wgt_l[i]
            if wgt:
                kk = key_l[i]
                obs_fb[kk] += wgt * fb_l[i]; obs_f[kk] += wgt * fail_l[i]
        else:
            theta = checkpoint(t)
    return {"inlane": inlane, "aud": aud, "prob": probf, "timeline": timeline, "risk": risk, "elig": elig}


# -------------------------------------------------------------------------------------------------- sub-streams
LAB_ARR = ("fail", "fb", "failf", "fbf", "f7")


def substream(S, labs, idx):
    """An organisation's PRs (all opened before END that the cache holds), in the full stream's order, re-indexed.
    Deployments are re-factorized; products keep the full stream's ids and names."""
    idx = np.asarray(idx)
    dep = pd.factorize(S["dep"][idx])[0].astype(np.int64)
    So = {"n": len(idx), "idx": idx, "created": S["created"][idx], "closed": S["closed"][idx], "dep": dep,
          "agt": S["agt"][idx], "nk": int(dep.max()) + 1, "npd": S["npd"], "pname": S["pname"],
          "created_l": S["created"][idx].tolist(), "dep_l": dep.tolist(), "month": S["month"][idx]}
    lo = {}
    for nm, L in labs.items():
        d = {"name": nm}
        for k in LAB_ARR:
            d[k] = L[k][idx]
        d["fail_l"] = d["failf"].tolist(); d["fb_l"] = d["fbf"].tolist()
        lo[nm] = d
    return So, lo


def set_draw(So, u):
    So["u"] = u[So["idx"]] if "idx" in So else u
    So["u_l"] = So["u"].tolist()


def slice_sim(net, idx, timeline=None):
    return {"inlane": net["inlane"][idx], "aud": net["aud"][idx], "prob": net["prob"][idx],
            "timeline": net["timeline"] if timeline is None else timeline}


def overlay(So, lab, sl, K, B, pi, start, end):
    """D3: local burn-rate stop on top of the organisation's D2 slice. At each checkpoint t with t - 28d >= start,
    E_hat = 1000 * sum over audited failing lane PRs (opened in [t-28d, t), closed before t) of (1-p_i)/p_i, divided
    by the count of the organisation's PRs opened in [t-28d, t) and closed before t. If E_hat / B > K, the
    organisation's PRs opened in [t, t+14d) leave the lane (fully reviewed)."""
    cr, cl, F = So["created"], So["closed"], lab["fail"]
    lane = sl["inlane"].copy(); aud = sl["aud"]; prob = sl["prob"]
    p = np.where(prob, PROB_P, pi)
    w = (1 - p) / p
    tl, stops = [], []
    for c in sl["timeline"]:
        t = c["t"]; rec = {"t": t, "date": c["date"], "theta": c["theta"], "network_open": c["lane_open"]}
        stopped = False
        if t - 2 * STEP >= start:
            W = (cr >= t - 2 * STEP) & (cr < t) & (cl < t)
            nW = int(W.sum())
            x = float(w[W & lane & aud & F].sum())
            Ehat = 1000.0 * x / nW if nW else 0.0
            burn = Ehat / B
            stopped = burn > K
            rec.update({"n_set": nW, "E_hat": Ehat, "burn": burn, "stopped": stopped})
        if stopped:
            P = (cr >= t) & (cr < t + STEP)
            lane[P] = False
            stops.append(c["date"])
        rec["lane_open"] = bool(c["lane_open"]) and not stopped
        tl.append(rec)
    return {"inlane": lane, "aud": aud & lane, "prob": prob & lane, "timeline": tl, "stops": stops}


ROWKEYS = ("n_prs", "n_lane", "coverage", "escapes", "escapes_per_1000_prs", "reviews_skipped_share", "sentinel_reviews_share",
           "lane_fail_per_pr", "open_checkpoints", "pattern", "periods_over_B", "probation_lane_prs", "probation_audits")


def org_row(So, lab, sim, B, pi):
    e = evaluate(So, lab, sim, START, END, B, pi)
    r = {k: e[k] for k in ROWKEYS}
    r["n_audits"] = int((sim["aud"] & sim["inlane"]).sum())
    per = e["periods"]
    r["admitting_periods"] = int(sum(p["n_lane"] > 0 for p in per))
    r["open_periods"] = int(sum(bool(p["lane_open"]) for p in per))
    r["open_periods_over_B"] = int(sum(bool(p["lane_open"]) and p["escapes_per_1000_prs"] > B for p in per))
    r["period_escapes_per_1000"] = [p["escapes_per_1000_prs"] for p in per]
    return r


# ------------------------------------------------------------------------------------------------- aggregation
def aggregate(rows, B):
    """Aggregates over a list of organisation rows (one design, one draw)."""
    if not rows:
        return None
    n = np.array([r["n_prs"] for r in rows], float)
    lane = np.array([r["n_lane"] for r in rows], float)
    esc = np.array([r["escapes"] for r in rows], float)
    aud = np.array([r["n_audits"] for r in rows], float)
    cov = lane / n
    epk = 1000.0 * esc / n
    op = np.array([r["open_checkpoints"] for r in rows])
    opp = sum(r["open_periods"] for r in rows); opo = sum(r["open_periods_over_B"] for r in rows)
    return {"n_orgs": len(rows), "share_open_ge1": float(np.mean(op >= 1)), "share_open_ge4": float(np.mean(op >= 4)),
            "share_admitting_ge4": float(np.mean(np.array([r["admitting_periods"] for r in rows]) >= 4)),
            "median_coverage": float(np.median(cov)), "pooled_coverage": float(lane.sum() / n.sum()),
            "share_orgs_at_or_under_B": float(np.mean(epk <= B)), "n_orgs_over_B": int((epk > B).sum()),
            "share_org_periods_over_B_among_open": (opo / opp) if opp else None, "n_open_org_periods": int(opp),
            "pooled_escapes_per_1000": float(1000.0 * esc.sum() / n.sum()),
            "pooled_reviews_skipped_share": float((lane - aud).sum() / n.sum()),
            "pooled_audit_share": float(aud.sum() / n.sum())}


def groups_of(orgs, info):
    """Breakdowns: all; volume band; tercile of the organisation's base failure rate (label fail), within the set."""
    g = {"all": list(orgs)}
    for nm, lo, hi in VOL_BANDS:
        m = [o for o in orgs if lo <= info[o]["n_prs"] < hi]
        if m:
            g[f"volume {nm}"] = m
    srt = sorted(orgs, key=lambda o: (info[o]["base_fail_per_pr"], o))
    for r, o in enumerate(srt):
        tname = ["low", "mid", "high"][3 * r // len(srt)]
        g.setdefault(f"base-rate tercile {tname}", []).append(o)
    return g


def summarize(vals):
    v = np.array([np.nan if x is None else x for x in vals], float)
    ok = v[np.isfinite(v)]
    if not len(ok):
        return {"primary": None, "median": None, "p05": None, "p95": None}
    return {"primary": None if not np.isfinite(v[0]) else float(v[0]), "median": float(np.median(ok)),
            "p05": float(np.percentile(ok, 5)), "p95": float(np.percentile(ok, 95)), "n_draws": int(len(ok))}


# ------------------------------------------------------------------------------------------------------- main
VARIANTS = {   # name: (design, label, B, pi, K)
    "D1": ("D1", "fail", B0, PI0, None), "D2": ("D2", "fail", B0, PI0, None),
    "D3_K2": ("D3", "fail", B0, PI0, K_PRIMARY), "D3_K1": ("D3", "fail", B0, PI0, K_SECONDARY),
    "D4_pi0.2": ("D1", "fail", B0, 0.2, None), "D4_pi0.3": ("D1", "fail", B0, 0.3, None),
}
for _B in B_EXPL:
    VARIANTS.update({f"D1_B{_B}": ("D1", "fail", _B, PI0, None), f"D2_B{_B}": ("D2", "fail", _B, PI0, None),
                     f"D3_K2_B{_B}": ("D3", "fail", _B, PI0, K_PRIMARY), f"D3_K1_B{_B}": ("D3", "fail", _B, PI0, K_SECONDARY)})
VARIANTS.update({"D1_fail_other": ("D1", "fail_other", B0, PI0, None), "D2_fail_other": ("D2", "fail_other", B0, PI0, None),
                 "D3_K2_fail_other": ("D3", "fail_other", B0, PI0, K_PRIMARY),
                 "D3_K1_fail_other": ("D3", "fail_other", B0, PI0, K_SECONDARY)})
MAIN = ["D1", "D2", "D3_K2", "D3_K1", "D4_pi0.2", "D4_pi0.3"]

IMPLEMENTATION_CHOICES = [
    "Simulator: simulate_inj is a copy of the CERT branch of autonomy_controller.simulate (record_mode 'ht'), with "
    "the 60 grid quantile values and the prior g injected. Asserted: with E6b's own values it gives identical lane, "
    "audit and probation arrays and an identical timeline to autonomy_controller.simulate on the full stream (seed 1).",
    "Global grid and prior: computed from the full stream for each label (fail; fail_other for the label variant) at "
    "start 2026-01-01, exactly as E6b computes them. They do not depend on the audit draw or on B (no lane exists "
    "before the start), so one value per label is injected into every run, isolated or network.",
    "Sub-streams: an organisation's PRs are the full stream's rows whose owner (repo_url.split('/')[-2]) matches, in "
    "the full stream's sorted order, re-indexed. Deployments (agent x repo) are re-factorized within the "
    "organisation; agent products keep the full stream's ids, so the product guard uses the same product split. "
    "Each sub-stream holds its own event cache (autonomy_controller._EV is keyed by (start, end) only and is used "
    "only for the full stream). Event order within a sub-stream equals the full-stream order restricted to it.",
    "D1 history: every PR of the organisation opened before 2026-01-01 that the cache holds (closed PRs only, as E6b). "
    "Records, window, bound, product guard, probation and eligibility use only those PRs. The grid and g are global.",
    "D1 with an empty certification window (N_w = 0) gives a nan bound; such checkpoints have no tested candidate "
    "(fewer than 200 labelled PRs) and the lane stays closed, as E6b's rule says.",
    "Audit draws: seed s gives np.random.default_rng(s).random(332406) over the full sorted stream (all PRs the cache "
    "holds, not only test-quarter PRs); seed 1 is E6's draw. An organisation's PRs take their full-stream uniforms, "
    "so a PR has the same draw in D1, D2, D3 and D4. Probation audits use u < 0.5 with the same uniform, as in E6b.",
    "D2: one full-stream CERT/product/on run per draw, per label and per budget (B 2.5, 5.0, 10.0 on fail; B 2.5 on "
    "fail_other). Each organisation keeps that run's lane, audit and probation flags. D2's 'open checkpoint' is the "
    "network lane's state. We also report 'admitting periods' (14-day periods with at least one lane PR of the "
    "organisation), which is the organisation-level counterpart.",
    "D3: overlay on the D2 slice of the same draw, label and B. Checkpoints t with t - 28 days >= 2026-01-01 "
    "(Jan 29, Feb 12, Feb 26, Mar 12, Mar 26). The set is the organisation's PRs opened in [t-28d, t) and closed before "
    "t; E_hat = 1000 x sum over audited failing lane PRs in the set of (1-p_i)/p_i, divided by the set's PR count; "
    "p_i = 0.5 for probation lane PRs, pi otherwise. Lane membership in the set is D3's own (PRs removed by an earlier "
    "stop are not lane PRs). If the set is empty, E_hat = 0 (no stop). Stop if E_hat / B > K (strict). A stop removes "
    "the organisation's PRs opened in [t, t+14d) from the lane: they are fully reviewed, so they are neither audits "
    "nor escapes. Probation flags and the network's records are unchanged. D3's open checkpoint = network open and "
    "not stopped.",
    "D4: D1 with pi = 0.20 or 0.30 as the base audit rate; probation stays at 50% for the first 20 lane PRs. B = 2.5.",
    "Measures: coverage = lane PRs / the organisation's PRs opened Jan 1 - Mar 31; review skipped = unaudited lane PRs "
    "/ PRs; audit share = audited lane PRs (base and probation) / PRs; escapes per 1,000 = unaudited failing lane PRs x "
    "1,000 / PRs. Periods are E6b's 14-day periods; the last is 6 days. 'Over B' is strictly greater than B, 'at or "
    "under B' is <= B, as in E6b. A period with no PRs of the organisation is not over B.",
    "Organisation-periods over B among open periods: periods whose checkpoint had an open lane (D1/D4: own "
    "certification passed; D2: network open; D3: network open and not stopped), pooled over organisations.",
    "Base-rate terciles: organisations of a set sorted by their test-quarter base failure rate on label fail (ties by "
    "owner name), split by rank into thirds (rank r of n goes to tercile floor(3r/n)). The same terciles are used for "
    "the fail_other variants. Volume bands use test-quarter PR counts.",
    "Draw statistics: 'primary' = seed 1; 'median', 'p05', 'p95' = np.median and np.percentile (linear) over the 50 "
    "draws of the per-draw aggregate. Draws where an aggregate is undefined (no open periods) are left out of its "
    "statistics, and n_draws says how many remain.",
    "H1 is met if the share of focal organisations whose D1 lane opens at >= 4 of 7 checkpoints is < 25% on the primary "
    "draw AND its median over draws is < 25% (the pre-registration names both).",
    "H2 is met if the median over draws of the share of organisations at or under B is >= 75% AND the median over draws "
    "of pooled escapes per 1,000 is <= B. The primary draw's values are reported beside them.",
    "H3 is met if median_over_draws(number of organisations over B under D3 K=2) <= 0.5 x median_over_draws(number "
    "under D2) AND the median over draws of the per-draw ratio (D3 K=2 pooled coverage / D2 pooled coverage) is >= 0.70. "
    "If D2's median count is 0 the first prong holds trivially; this is flagged. Per-draw pass rates are reported.",
    "H4 names no draw statistic. It is met if D2 pooled coverage >= 2 x D1 pooled coverage on the primary draw AND for "
    "the median over draws of the per-draw ratio. A ratio with D1 pooled coverage 0 is infinite (met if D2 > 0).",
    "Volume analysis: bands 300-499 (the secondary band), 500-999, 1,000-1,999, >= 2,000. 'The smallest volume at "
    "which D1 or D4 opens at >= 4 of 7 checkpoints in at least half the organisations of a band' is the lower edge of "
    "the lowest band whose share (median over draws, and primary draw) is >= 0.5.",
    "Exploratory budgets (B 5.0, 10.0) and the fail_other label run over all 50 draws like the primary budget. For "
    "fail_other, the label replaces fail and feedback everywhere (score, eligibility, records, bound, guard, "
    "evaluation), as in E6b's label variants; B is not rescaled.",
    "The no-lane reference is 0 coverage and 0 escapes for every organisation; it is stated, not simulated.",
]


def main():
    prof = None
    if "--profile" in sys.argv:
        prof = int(sys.argv[sys.argv.index("--profile") + 1])
    plog = {"started_at": now_utc()}
    res = {"study": "E8", "prereg": PREREG, "module": "org_controller.py",
           "module_md5": {"org_controller.py": md5(os.path.join(HERE, "org_controller.py")),
                          "autonomy_controller.py": md5(os.path.join(HERE, "autonomy_controller.py"))},
           "data_md5": {p: md5(p) for p in ("data/cache/E/e4_features.parquet", "data/cache/E/clean_labels.parquet")},
           "status": "exploratory: the test quarter (Jan-Mar 2026) was analysed before (E5, E6, E6b and their audits)",
           "design_fixed": {"design": "E6b CERT/product/on", "score": "f_fb (A=2)", "k_min": K_MIN, "checkpoint_days": 14,
                            "window_days": 56, "lag_days": 14, "delta": DELTA, "delta_per_stratum": f"delta/{CERT_SPLIT}",
                            "nmin_labelled": NMIN_LAB, "probation": {"first_lane_prs": PROB_N, "audit_rate": PROB_P, "weight": 1 / PROB_P},
                            "guard": "product, pseudo-count 5", "pi": PI0, "B_primary": B0, "B_exploratory": list(B_EXPL),
                            "pi_D4": list(PI_D4), "K_primary": K_PRIMARY, "K_secondary": K_SECONDARY,
                            "start": "2026-01-01", "evaluate": "PRs opened 2026-01-01 to 2026-03-31 (closed PRs only)",
                            "grid": "E6b's 60 quantile levels (1%-90%) of the full stream's pre-start eligible scores",
                            "prior_g": "full stream, PRs opened before 2026-01-01", "seeds": [SEEDS[0], SEEDS[-1]],
                            "focal_min_prs": FOCAL_MIN, "secondary_band": [SEC_MIN, FOCAL_MIN - 1]},
           "implementation_choices": IMPLEMENTATION_CHOICES, "changes_after_test": []}

    # ---- data, owners, sets ----
    S, labs = ac.prepare()
    X = pd.read_parquet("data/cache/E/e4_features.parquet", columns=["id", "repo_url", "created_t", "closed_t"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    assert np.array_equal(X.created_t.values.astype(np.int64), S["created"]) and np.array_equal(X.closed_t.values.astype(np.int64), S["closed"])
    owner = X.repo_url.str.split("/").str[-2].values
    cr = S["created"]
    test = (cr >= START) & (cr < END)
    vc = pd.Series(owner[test]).value_counts()
    focal = sorted(vc[vc >= FOCAL_MIN].index.tolist(), key=lambda o: (-vc[o], o))
    second = sorted(vc[(vc >= SEC_MIN) & (vc < FOCAL_MIN)].index.tolist(), key=lambda o: (-vc[o], o))
    log(f"data: {S['n']} PRs, {int(test.sum())} test-quarter PRs, {len(vc)} owners; focal {len(focal)}, secondary {len(second)}")
    res["sets"] = {"n_prs_cache": S["n"], "n_test_prs": int(test.sum()), "n_owners_test": int(len(vc)),
                   "focal": {"n_orgs": len(focal), "n_test_prs": int(vc[focal].sum()), "share_of_test_prs": float(vc[focal].sum() / test.sum())},
                   "secondary": {"n_orgs": len(second), "n_test_prs": int(vc[second].sum()), "share_of_test_prs": float(vc[second].sum() / test.sum())}}
    plog["data_loaded_at"] = now_utc()

    # ---- global grid and prior per label (full stream, start Jan 1) ----
    assert np.array_equal(S["u"], np.random.default_rng(1).random(S["n"])) and S["u_l"] == S["u"].tolist()   # E6's draw
    inj = {}
    ref = {}
    for lb in ("fail", "fail_other"):
        L = labs[lb]
        pre = cr < START
        g = L["failf"][pre].sum() / L["fbf"][pre].sum()
        sim = ac.simulate(S, L, START, END, "cert", PI0, B=B0, guard=GUARD, prob=PROB)
        gv = np.quantile(sim["risk"][pre & sim["elig"]], LEVELS)
        inj[lb] = {"gvals": gv, "g": g}
        ref[lb] = sim
    res["global_grid_and_prior"] = {lb: {"g": inj[lb]["g"], "n_unique_thresholds": int(len(np.unique(inj[lb]["gvals"]))),
                                         "grid_values": np.unique(inj[lb]["gvals"]).tolist()} for lb in inj}

    # ---- reproduction checks ----
    E6B = json.load(open(os.path.join(ac.OUT, "autonomy_controller.json")))
    e6b_primary = [s for s in E6B["test"]["settings"] if s["setting"] == "primary"][0]["selected"]
    sim_c = simulate_inj(S, labs["fail"], START, END, PI0, B0, GUARD, PROB, gvals=inj["fail"]["gvals"], g_ffb=inj["fail"]["g"])
    r0 = ref["fail"]
    copy_ok = all(np.array_equal(sim_c[k], r0[k]) for k in ("inlane", "aud", "prob", "elig")) and \
        np.array_equal(sim_c["risk"], r0["risk"], equal_nan=True) and sim_c["timeline"] == r0["timeline"]
    ev_c = evaluate(S, labs["fail"], sim_c, START, END, B0, PI0)
    keys_cmp = [k for k in e6b_primary if k not in ("periods", "months", "timeline", "design")]
    js_c = ac.js(ev_c)
    json_ok = all(js_c[k] == e6b_primary[k] for k in keys_cmp)
    per_ok = ac.js(ev_c["periods"]) == e6b_primary["periods"] and ac.js(sim_c["timeline"]) == e6b_primary["timeline"]
    res["reproduction"] = {
        "copied_simulator_with_E6b_values_identical_to_autonomy_controller_simulate": bool(copy_ok),
        "network_run_seed1_matches_E6b_primary_json": {"match_summary": bool(json_ok), "match_periods_and_timeline": bool(per_ok),
                                                        "keys_compared": keys_cmp,
                                                        "this_module": {k: js_c[k] for k in ("coverage", "escapes_per_1000_prs", "periods_over_B", "n_lane", "open_checkpoints")},
                                                        "E6b_json": {k: e6b_primary[k] for k in ("coverage", "escapes_per_1000_prs", "periods_over_B", "n_lane", "open_checkpoints")}}}
    log("reproduction:", copy_ok, json_ok, per_ok, {k: js_c[k] for k in ("coverage", "escapes_per_1000_prs", "periods_over_B", "n_lane")})
    assert copy_ok and json_ok and per_ok, "reproduction failed"
    plog["reproduction_checked_at"] = now_utc()

    # ---- sub-streams ----
    orgs = focal + second
    if prof:
        orgs = focal[:prof // 2] + second[:prof - prof // 2]
    sub, info = {}, {}
    upto = cr < END
    for o in orgs:
        idx = np.flatnonzero((owner == o) & upto)
        So, lo = substream(S, labs, idx)
        tm = test[idx]
        sub[o] = (So, lo)
        prods = pd.Series(S["agt"][idx][tm]).map(S["pname"]).value_counts(normalize=True)
        info[o] = {"owner": o, "set": "focal" if o in focal else "secondary", "n_prs": int(tm.sum()), "n_prs_before_start": int((~tm).sum()),
                   "n_deployments": So["nk"], "base_fail_per_pr": float(lo["fail"]["fail"][tm].mean()),
                   "base_fail_other_per_pr": float(lo["fail_other"]["fail"][tm].mean()),
                   "products": {k: float(v) for k, v in prods.items()}}
    # sanity: the sub-stream's event order is the full order restricted (checked on the first organisation)
    So0 = sub[orgs[0]][0]
    evl = events_local(So0, START, END)
    pos = np.empty(S["n"], np.int64); pos[So0["idx"]] = np.arange(So0["n"])
    evf = ac.events(S, START, END)
    sel = [(t, k, pos[i]) for t, k, i in zip(*evf) if k >= 0 and (owner[i] == orgs[0])]
    assert sel == [(t, k, i) for t, k, i in zip(*evl) if k >= 0], "sub-stream event order"
    for o in orgs:
        sub[o][0].pop("_ev", None)

    # ---- draws ----
    plog["first_test_run_at"] = now_utc()
    log(f"draws: {len(SEEDS)} seeds x {len(VARIANTS)} variants x {len(orgs)} orgs" + (" (PROFILE)" if prof else ""))
    nets_needed = sorted({(v[1], v[2]) for v in VARIANTS.values() if v[0] in ("D2", "D3")})
    iso_needed = sorted({(v[1], v[2], v[3]) for v in VARIANTS.values() if v[0] == "D1"})
    seeds = SEEDS[:2] if prof else SEEDS
    rows = {s: {} for s in seeds}          # rows[seed][variant][org]
    extra = {}                             # primary-draw details
    tprof = {}
    for s in seeds:
        ts = time.time()
        u = np.random.default_rng(s).random(S["n"])
        Sd = dict(S); Sd["u"] = u; Sd["u_l"] = u.tolist()
        for o in orgs:
            set_draw(sub[o][0], u)
        nets = {}
        t1 = time.time()
        for lb, B in nets_needed:
            nets[(lb, B)] = simulate_inj(Sd, labs[lb], START, END, PI0, B, GUARD, PROB, gvals=inj[lb]["gvals"], g_ffb=inj[lb]["g"])
        if s == 1:
            for o in orgs:   # D3 with an infinite K is D2
                So, lo = sub[o]; sl = slice_sim(nets[("fail", B0)], So["idx"])
                assert np.array_equal(overlay(So, lo["fail"], sl, np.inf, B0, PI0, START, END)["inlane"], sl["inlane"])
            assert np.array_equal(nets[("fail", B0)]["inlane"], r0["inlane"]) and np.array_equal(nets[("fail", B0)]["aud"], r0["aud"])
            extra["network_primary"] = {(lb, B): ac.summary(evaluate(Sd, labs[lb], nets[(lb, B)], START, END, B, PI0)) for lb, B in nets_needed}
        tprof["network"] = tprof.get("network", 0) + time.time() - t1
        t1 = time.time()
        iso = {}
        for o in orgs:
            So, lo = sub[o]
            for lb, B, pi in iso_needed:
                iso[(o, lb, B, pi)] = simulate_inj(So, lo[lb], START, END, pi, B, GUARD, PROB, gvals=inj[lb]["gvals"], g_ffb=inj[lb]["g"])
        tprof["isolated"] = tprof.get("isolated", 0) + time.time() - t1
        t1 = time.time()
        for vn, (dsg, lb, B, pi, K) in VARIANTS.items():
            rows[s][vn] = {}
            for o in orgs:
                So, lo = sub[o]
                if dsg == "D1":
                    sim = iso[(o, lb, B, pi)]
                elif dsg == "D2":
                    sim = slice_sim(nets[(lb, B)], So["idx"])
                else:
                    sim = overlay(So, lo[lb], slice_sim(nets[(lb, B)], So["idx"]), K, B, pi, START, END)
                r = org_row(So, lo[lb], sim, B, pi)
                if dsg == "D3":
                    r["stops"] = sim["stops"]
                    if s == 1:
                        r["burn_timeline"] = [{k: c.get(k) for k in ("date", "network_open", "n_set", "E_hat", "burn", "stopped")} for c in sim["timeline"]]
                if s == 1 and dsg == "D1" and vn == "D1":
                    r["timeline"] = [{k: c.get(k) for k in ("date", "lane_open", "theta", "bound", "first_tested_bound", "n_tested_candidates", "N_w")}
                                     for c in sim["timeline"]]
                rows[s][vn][o] = r
        tprof["evaluate"] = tprof.get("evaluate", 0) + time.time() - t1
        log(f"seed {s}: {time.time() - ts:.1f}s (cumulative network {tprof['network']:.0f}s, isolated {tprof['isolated']:.0f}s, evaluate {tprof['evaluate']:.0f}s)")
        if prof:
            continue
    plog["draws_finished_at"] = now_utc()
    if prof:
        log("profile only; per seed:", {k: round(v / len(seeds), 1) for k, v in tprof.items()}, "nothing written")
        return

    # ---- aggregates ----
    sets = {"focal": focal, "secondary": second}
    grp = {sn: groups_of(ol, info) for sn, ol in sets.items()}
    AGG = {}
    for sn in sets:
        AGG[sn] = {}
        for vn, (dsg, lb, B, pi, K) in VARIANTS.items():
            AGG[sn][vn] = {}
            for gn, gl in grp[sn].items():
                per = [aggregate([rows[s][vn][o] for o in gl], B) for s in seeds]
                AGG[sn][vn][gn] = {k: summarize([p[k] for p in per]) for k in per[0]}
    res["aggregates"] = {"note": "per set, variant and breakdown: primary draw (seed 1), median and 5th-95th percentiles over 50 draws",
                         "groups": {sn: {gn: gl for gn, gl in g.items()} for sn, g in grp.items()}, "by_set": AGG}

    # ---- hypotheses ----
    def per_draw(sn, vn, key, gl=None):
        gl = gl or sets[sn]
        B = VARIANTS[vn][2]
        return [aggregate([rows[s][vn][o] for o in gl], B)[key] for s in seeds]

    def hyp(sn):
        B = B0
        h1v = per_draw(sn, "D1", "share_open_ge4")
        h2s, h2p = per_draw(sn, "D2", "share_orgs_at_or_under_B"), per_draw(sn, "D2", "pooled_escapes_per_1000")
        n2, n3 = per_draw(sn, "D2", "n_orgs_over_B"), per_draw(sn, "D3_K2", "n_orgs_over_B")
        c1, c2, c3 = per_draw(sn, "D1", "pooled_coverage"), per_draw(sn, "D2", "pooled_coverage"), per_draw(sn, "D3_K2", "pooled_coverage")
        r32 = [b / a if a else (np.inf if b else np.nan) for a, b in zip(c2, c3)]
        r21 = [b / a if a else (np.inf if b > 0 else np.nan) for a, b in zip(c1, c2)]
        md = lambda v: float(np.median(v))  # noqa: E731
        H = {}
        H["H1"] = {"claim": "D1 opens at >= 4 of 7 checkpoints in fewer than 25% of organisations (primary draw and median over draws)",
                   "numbers": {"share_open_ge4_primary": h1v[0], "share_open_ge4_median": md(h1v), "p05": float(np.percentile(h1v, 5)),
                               "p95": float(np.percentile(h1v, 95)), "draws_meeting": int(sum(x < 0.25 for x in h1v))},
                   "met_primary": bool(h1v[0] < 0.25), "met_median": bool(md(h1v) < 0.25)}
        H["H1"]["met"] = H["H1"]["met_primary"] and H["H1"]["met_median"]
        H["H2"] = {"claim": "under D2, >= 75% of organisations at or under B for the quarter (median over draws), and pooled escapes <= B",
                   "numbers": {"share_at_or_under_B_median": md(h2s), "share_at_or_under_B_primary": h2s[0],
                               "share_p05": float(np.percentile(h2s, 5)), "share_p95": float(np.percentile(h2s, 95)),
                               "pooled_escapes_per_1000_median": md(h2p), "pooled_escapes_per_1000_primary": h2p[0],
                               "pooled_p05": float(np.percentile(h2p, 5)), "pooled_p95": float(np.percentile(h2p, 95)),
                               "draws_meeting_both": int(sum(a >= 0.75 and b <= B for a, b in zip(h2s, h2p)))},
                   "met": bool(md(h2s) >= 0.75 and md(h2p) <= B), "met_primary": bool(h2s[0] >= 0.75 and h2p[0] <= B)}
        prong1 = md(n3) <= 0.5 * md(n2)
        prong2 = md(r32) >= 0.70
        H["H3"] = {"claim": "D3 (K=2) at least halves the number of organisations over B vs D2 (median over draws) and keeps >= 70% of D2's pooled coverage",
                   "numbers": {"n_over_B_D2_median": md(n2), "n_over_B_D3_K2_median": md(n3), "n_over_B_D2_primary": n2[0], "n_over_B_D3_K2_primary": n3[0],
                               "coverage_ratio_D3_over_D2_median": md(r32), "coverage_ratio_primary": r32[0],
                               "coverage_ratio_of_medians": md(c3) / md(c2) if md(c2) else None,
                               "draws_meeting_halving": int(sum(b <= 0.5 * a for a, b in zip(n2, n3))),
                               "draws_meeting_coverage": int(sum(x >= 0.70 for x in r32)),
                               "draws_meeting_both": int(sum(b <= 0.5 * a and x >= 0.70 for a, b, x in zip(n2, n3, r32)))},
                   "halving_trivial_because_D2_median_is_0": bool(md(n2) == 0),
                   "met_halving": bool(prong1), "met_coverage": bool(prong2), "met": bool(prong1 and prong2),
                   "met_primary": bool(n3[0] <= 0.5 * n2[0] and r32[0] >= 0.70)}
        H["H4"] = {"claim": "D2 pooled coverage is at least twice D1's",
                   "numbers": {"D1_pooled_coverage_primary": c1[0], "D2_pooled_coverage_primary": c2[0], "ratio_primary": r21[0],
                               "D1_pooled_coverage_median": md(c1), "D2_pooled_coverage_median": md(c2), "ratio_median": md(r21),
                               "ratio_p05": float(np.percentile(r21, 5)), "ratio_p95": float(np.percentile(r21, 95)),
                               "draws_meeting": int(sum(x >= 2 for x in r21))},
                   "met_primary": bool(r21[0] >= 2), "met_median": bool(md(r21) >= 2)}
        H["H4"]["met"] = H["H4"]["met_primary"] and H["H4"]["met_median"]
        return H

    res["hypotheses"] = {"status": "exploratory (the test quarter has been analysed before)", "focal": hyp("focal"), "secondary_band": hyp("secondary")}
    for sn in ("focal", "secondary_band"):
        log(sn, {k: v["met"] for k, v in res["hypotheses"][sn].items()})
    hf = res["hypotheses"]["focal"]
    reading = ("H1 and H2 hold: network effect" if hf["H1"]["met"] and hf["H2"]["met"] else
               "H1 fails: organisations of this size can self-certify" if not hf["H1"]["met"] else
               "H2 fails: a shared threshold does not hold inside most organisations; see H3 and D4")
    res["hypotheses"]["pre_declared_reading_focal"] = reading

    # ---- per-organisation tables ----
    def strip(r):
        return {k: v for k, v in r.items() if k not in ("period_escapes_per_1000",)}
    tables = {}
    for o in orgs:
        t = {"info": info[o], "primary_draw": {vn: strip(rows[1][vn][o]) for vn in MAIN},
             "primary_draw_exploratory": {vn: {k: rows[1][vn][o][k] for k in ("coverage", "escapes_per_1000_prs", "open_checkpoints", "periods_over_B", "n_lane", "escapes")}
                                          for vn in VARIANTS if vn not in MAIN},
             "over_draws": {}}
        for vn in VARIANTS:
            B = VARIANTS[vn][2]
            cv = [rows[s][vn][o]["coverage"] for s in seeds]; ep = [rows[s][vn][o]["escapes_per_1000_prs"] for s in seeds]
            op = [rows[s][vn][o]["open_checkpoints"] for s in seeds]
            t["over_draws"][vn] = {"coverage_median": float(np.median(cv)), "coverage_p05": float(np.percentile(cv, 5)), "coverage_p95": float(np.percentile(cv, 95)),
                                   "escapes_per_1000_median": float(np.median(ep)), "escapes_per_1000_p05": float(np.percentile(ep, 5)),
                                   "escapes_per_1000_p95": float(np.percentile(ep, 95)),
                                   "share_draws_over_B": float(np.mean(np.array(ep) > B)), "share_draws_open_ge4": float(np.mean(np.array(op) >= 4))}
        tables[o] = t
    res["organisations"] = {"focal": {o: tables[o] for o in focal}, "secondary": {o: tables[o] for o in second}}

    # ---- the organisations over B under D2 ----
    ob = {}
    F1 = labs["fail"]["fail"]

    def _shares(m):
        return {k: float(v) for k, v in pd.Series(S["agt"][m]).map(S["pname"]).value_counts().items()} if m.any() else {}

    def lane_products(o):   # counts of the organisation's D2 lane PRs (primary draw) by product
        m = np.zeros(S["n"], bool); m[sub[o][0]["idx"]] = True
        return _shares(m & r0["inlane"] & test)

    def escape_products(o):
        m = np.zeros(S["n"], bool); m[sub[o][0]["idx"]] = True
        return _shares(m & r0["inlane"] & ~r0["aud"] & F1 & test)

    for sn, ol in sets.items():
        terc = {o: gn.split()[-1] for gn, gl in grp[sn].items() if gn.startswith("base-rate") for o in gl}
        bf = np.array([info[o]["base_fail_per_pr"] for o in ol])
        lst = []
        for o in ol:
            r2 = rows[1]["D2"][o]
            if r2["escapes_per_1000_prs"] <= B0:
                continue
            band = [nm for nm, lo, hi in VOL_BANDS if lo <= info[o]["n_prs"] < hi][0]
            d3 = {}
            for vn in ("D3_K2", "D3_K1"):
                r3 = rows[1][vn][o]
                d3[vn] = {"stops": r3["stops"], "first_stop": r3["stops"][0] if r3["stops"] else None, "caught": bool(r3["stops"]),
                          "escapes_per_1000_prs": r3["escapes_per_1000_prs"], "at_or_under_B": bool(r3["escapes_per_1000_prs"] <= B0),
                          "escapes": r3["escapes"], "escapes_prevented": r2["escapes"] - r3["escapes"], "coverage": r3["coverage"],
                          "burn_timeline": r3["burn_timeline"]}
            lst.append({"owner": o, "n_prs": info[o]["n_prs"], "volume_band": band, "base_fail_per_pr": info[o]["base_fail_per_pr"],
                        "base_rate_tercile": terc[o], "base_rate_rank_in_set_desc": int((bf > info[o]["base_fail_per_pr"]).sum()) + 1,
                        "products": info[o]["products"], "D2": {k: r2[k] for k in ("coverage", "n_lane", "escapes", "escapes_per_1000_prs", "lane_fail_per_pr",
                                                                                   "periods_over_B", "sentinel_reviews_share")},
                        "D2_period_escapes_per_1000": r2["period_escapes_per_1000"],
                        "D2_lane_products": lane_products(o), "D2_escape_products": escape_products(o), **d3,
                        "share_draws_over_B": {vn: tables[o]["over_draws"][vn]["share_draws_over_B"] for vn in ("D2", "D3_K2", "D3_K1")}})
        ob[sn] = {"n_over_B_primary_draw": len(lst), "orgs": lst,
                  "set_median_base_fail_per_pr": float(np.median(bf)),
                  "over_draws": {o: {vn: tables[o]["over_draws"][vn]["share_draws_over_B"] for vn in ("D2", "D3_K2", "D3_K1")}
                                 for o in ol if tables[o]["over_draws"]["D2"]["share_draws_over_B"] > 0}}
    res["d2_over_budget"] = ob

    # ---- volume analysis ----
    allorgs = focal + second
    va = {"per_org": [], "bands": {}}
    for o in sorted(allorgs, key=lambda o: info[o]["n_prs"]):
        va["per_org"].append({"owner": o, "n_prs": info[o]["n_prs"], "base_fail_per_pr": info[o]["base_fail_per_pr"],
                              **{f"{vn}_coverage_primary": rows[1][vn][o]["coverage"] for vn in ("D1", "D4_pi0.2", "D4_pi0.3", "D2")},
                              **{f"{vn}_open_primary": rows[1][vn][o]["open_checkpoints"] for vn in ("D1", "D4_pi0.2", "D4_pi0.3")},
                              **{f"{vn}_coverage_median": tables[o]["over_draws"][vn]["coverage_median"] for vn in ("D1", "D4_pi0.2", "D4_pi0.3")},
                              **{f"{vn}_share_draws_open_ge4": tables[o]["over_draws"][vn]["share_draws_open_ge4"] for vn in ("D1", "D4_pi0.2", "D4_pi0.3")}})
    from scipy.stats import spearmanr
    vol = np.array([info[o]["n_prs"] for o in allorgs])
    va["spearman_volume_vs_coverage"] = {}
    for vn in ("D1", "D4_pi0.2", "D4_pi0.3", "D2"):
        cp = np.array([rows[1][vn][o]["coverage"] for o in allorgs]); cm = np.array([tables[o]["over_draws"][vn]["coverage_median"] for o in allorgs])
        va["spearman_volume_vs_coverage"][vn] = {"primary": float(spearmanr(vol, cp).correlation) if cp.std() > 0 else None,
                                                 "median_coverage": float(spearmanr(vol, cm).correlation) if cm.std() > 0 else None}
    smallest = {}
    for vn in ("D1", "D4_pi0.2", "D4_pi0.3"):
        va["bands"][vn] = {}
        for nm, lo, hi in VOL_BANDS:
            bl = [o for o in allorgs if lo <= info[o]["n_prs"] < hi]
            sh = [float(np.mean([rows[s][vn][o]["open_checkpoints"] >= 4 for o in bl])) for s in seeds]
            cv = [aggregate([rows[s][vn][o] for o in bl], B0) for s in seeds]
            va["bands"][vn][nm] = {"n_orgs": len(bl), "share_open_ge4_primary": sh[0], "share_open_ge4_median": float(np.median(sh)),
                                   "share_open_ge4_p05": float(np.percentile(sh, 5)), "share_open_ge4_p95": float(np.percentile(sh, 95)),
                                   "median_coverage_primary": cv[0]["median_coverage"], "pooled_coverage_primary": cv[0]["pooled_coverage"],
                                   "pooled_coverage_median": float(np.median([c["pooled_coverage"] for c in cv])),
                                   "pooled_escapes_per_1000_median": float(np.median([c["pooled_escapes_per_1000"] for c in cv])),
                                   "share_orgs_at_or_under_B_median": float(np.median([c["share_orgs_at_or_under_B"] for c in cv]))}
        ok_m = [nm for nm, lo, hi in VOL_BANDS if va["bands"][vn][nm]["share_open_ge4_median"] >= 0.5]
        ok_p = [nm for nm, lo, hi in VOL_BANDS if va["bands"][vn][nm]["share_open_ge4_primary"] >= 0.5]
        lo_of = {nm: lo for nm, lo, hi in VOL_BANDS}
        opened = [o for o in allorgs if rows[1][vn][o]["open_checkpoints"] >= 4]
        smallest[vn] = {"lowest_band_median": ok_m[0] if ok_m else None, "smallest_volume_median": lo_of[ok_m[0]] if ok_m else None,
                        "lowest_band_primary": ok_p[0] if ok_p else None, "smallest_volume_primary": lo_of[ok_p[0]] if ok_p else None,
                        "bands_meeting_median": ok_m,
                        "smallest_org_volume_open_ge4_primary": min(info[o]["n_prs"] for o in opened) if opened else None,
                        "n_orgs_open_ge4_primary": len(opened)}
    va["smallest_volume_half_open_ge4"] = smallest
    res["volume_analysis"] = va
    res["network_primary_draw_full_stream"] = {f"{lb} B={B}": v for (lb, B), v in extra["network_primary"].items()}

    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1),
                      "per_seed_seconds": {k: round(v / len(seeds), 2) for k, v in tprof.items()}}
    with open(OUTF, "w") as fh:
        fh.write(ac.dumps(ac.js(res)) + "\n")
    log("wrote", OUTF)


if __name__ == "__main__":
    main()
