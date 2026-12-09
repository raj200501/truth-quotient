"""E6b. Escape-budget fast-lane controllers under drift, replayed on real agent PRs (pre-registered: E6b_PREREG.md).

E6 (`certified_autonomy.py`) certified a per-lane failure rate. Its audit (`audits/E6_skeptic.md`) found that a lane
certified once and left blind drifts over target, and that the live controller locks itself out once its own
mostly-unaudited lane PRs enter the window. E6b controls an escape budget instead: escapes (failures in fast-lane PRs
that were not audited) per 1,000 agent PRs, with every PR in the stream as the denominator.

Kept from E6 (imported, not copied where possible): data loading and event order, the f_fb risk score of the
deployment (A=2, K_MIN=5), 14-day checkpoints, the 56-day window ending 14 days before the checkpoint (only PRs closed
before it), delta=0.05, the 60-quantile threshold grid, sentinel audits at rate pi with Horvitz-Thompson records.

Designs (9, selected on dev only):
  CERT x drift guard {none, all, product} x probation {off, on}
    bound E_ucb = [(1-pi)(n_a U_a + N_b U_b) + 0.5 N_c U_c] / N_w, exact Clopper-Pearson at delta/3 per stratum
    (a: fully observed PRs in the candidate lane; b: lane PRs audited at pi; c: probation lane PRs audited at 50%);
    fixed sequence from the most conservative theta; candidates with < 200 labelled PRs are skipped;
    guard: inflate by max(1, R), R = (x_rec + 5) / (n_rec p_win + 5) on 7-day failures of reviewed PRs;
    probation: a deployment's first 20 fast-lane PRs are audited at 50% (HT weight 2).
  ACI, eta in {0.02, 0.05, 0.10}: q <- clip(q + eta (B - E_hat) / B, 0, 0.9); the lane admits eligible PRs at or
    below the grid threshold at quantile level q; E_hat = HT escapes per 1,000 PRs opened in [t-28d, t-14d).
Protocol: dev (start 2025-08-01, evaluate Aug-Dec 2025, B=2.5, pi=10%) selects one design by the pre-registered rule;
the dev table and the selection are written to the JSON before any test run. The frozen design then runs on
Jan-Mar 2026 (exploratory) with every pre-registered variant, the references and all 9 designs.
Run from the repo root: python research/studies/E_agent_prs_in_the_wild/autonomy_controller.py [--dev-only]
Output: results/autonomy_controller.json
"""
import sys
sys.dont_write_bytecode = True
import json, os, time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import beta as beta_dist  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import certified_autonomy as ca  # noqa: E402  (published E6 module, used read-only)
from certified_autonomy import DAY, TS, STEP, WINDOW, K_MIN, DELTA  # noqa: E402
from track_record import A, OUT  # noqa: E402

OUTF = os.path.join(OUT, "autonomy_controller.json")
LAG = 14 * DAY                       # frozen E6 design: score f_fb, lag 14
CERT_SPLIT = 3                       # delta/3 per stratum
NMIN_LAB = 200                       # labelled PRs a candidate needs before it is tested
NMIN_COUNT = "labelled"              # what NMIN_LAB counts ("tot" = E6's rule, used only by scratch checks)
PROB_N, PROB_P = 20, 0.5             # probation: first 20 fast-lane PRs of a deployment, audited at 50%
G_K = 5                              # pseudo-count of the drift-guard ratio
H7 = 7 * DAY                         # horizon of a "7-day failure"
LEVELS = np.linspace(0.01, 0.9, 60)  # E6 grid quantile levels
Q_MAX = 0.9
DEV_START, DEV_END = TS("2025-08-01"), TS("2026-01-01")
TEST_END = TS("2026-04-01")
B_PRIMARY, PI_PRIMARY = 2.5, 0.1
DESIGNS = ([{"name": f"CERT/{g}/{p}", "family": "cert", "guard": g, "prob": p == "on"} for g in ("none", "all", "product") for p in ("off", "on")]
           + [{"name": f"ACI/eta={e}", "family": "aci", "eta": e} for e in (0.02, 0.05, 0.10)])
T0 = time.time(); C0 = time.process_time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def day(t):
    return str(pd.Timestamp(int(t), unit="s", tz="UTC").date())


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def cp_vec(x, n, d):
    """Exact Clopper-Pearson upper bound, vectorized certified_autonomy.cp_upper (1.0 when n <= 0 or x >= n)."""
    x = np.asarray(x, dtype=float); n = np.asarray(n, dtype=float)
    out = np.ones(x.shape)
    ok = (n > 0) & (x < n)
    if ok.any():
        out[ok] = beta_dist.ppf(1 - d, x[ok] + 1, n[ok] - x[ok])
    return out


def fixed_sequence(ok, tested):
    """Test candidates from the most conservative theta upward; keep the last pass before the first failure."""
    j_star = None
    for j in np.flatnonzero(tested):
        if ok[j]:
            j_star = int(j)
        else:
            break
    return j_star


# ------------------------------------------------------------------------------------------------------------ data
def prepare():
    X = pd.read_parquet("data/cache/E/e4_features.parquet",
                        columns=["id", "agent", "repo_url", "created_t", "closed_t", "merged", "has_human_feedback", "fail", "c_assure"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)   # as certified_autonomy.load
    X["dep"] = pd.factorize(X.agent + "||" + X.repo_url)[0]
    X["agt"] = pd.factorize(X.agent)[0]
    X0 = ca.load()
    same_as_e6 = bool(X0.equals(X.drop(columns="id")))
    C = pd.read_parquet("data/cache/E/clean_labels.parquet", columns=["id", "fb_other", "fail_other", "fb_third", "fail_third", "fail_any"])
    M = X[["id"]].merge(C, on="id", how="left", validate="one_to_one")
    assert np.array_equal(M.id.values, X.id.values) and M.fail_third.notna().all()
    n = len(X)
    created, closed = X.created_t.values.astype(np.int64), X.closed_t.values.astype(np.int64)
    agt = X.agt.values.astype(np.int64)
    rank = np.argsort(-np.bincount(agt), kind="stable")          # products anonymized: product_1 = most PRs
    pname = {int(c): f"product_{r + 1}" for r, c in enumerate(rank)}
    u = np.random.default_rng(1).random(n)                       # E6's sentinel draws (seed 1), shared by every run
    S = {"n": n, "created": created, "closed": closed, "dep": X.dep.values.astype(np.int64), "agt": agt,
         "nk": int(X.dep.max()) + 1, "npd": int(agt.max()) + 1, "u": u, "pname": pname,
         "created_l": created.tolist(), "dep_l": X.dep.values.tolist(), "u_l": u.tolist(),
         "month": pd.to_datetime(X.created_t, unit="s").dt.to_period("M").astype(str).values,
         "X0": X0, "same_as_e6_loader": same_as_e6,
         "fail_any_equals_fail": bool((M.fail_any.astype(bool).values == X.fail.values.astype(bool)).all())}
    labs = {}
    for name, f, fb in [("fail", X.fail.values, X.has_human_feedback.values),
                        ("fail_other", M.fail_other.values, M.fb_other.values),
                        ("fail_third", M.fail_third.values, M.fb_third.values)]:
        f, fb = f.astype(bool), fb.astype(bool)
        labs[name] = {"name": name, "fail": f, "fb": fb, "failf": f.astype(float), "fbf": fb.astype(float),
                      "fail_l": f.astype(float).tolist(), "fb_l": fb.astype(float).tolist(),
                      "f7": f & ((closed - created) <= H7)}
    return S, labs


_EV = {}


def events(S, start, end):
    """E6's event order (checkpoint, then opens, then closes at equal times), cut at `end`: later events cannot change
    any lane decision for PRs opened before `end`."""
    if (start, end) not in _EV:
        n = S["n"]; ck = np.arange(start, end, STEP)
        ev_t = np.concatenate([ck, S["created"], S["closed"]])
        ev_k = np.concatenate([np.full(len(ck), -1), np.zeros(n, np.int64), np.ones(n, np.int64)])
        ev_i = np.concatenate([np.arange(len(ck)), np.arange(n), np.arange(n)])
        o = np.lexsort((ev_i, ev_k, ev_t))
        m = int(np.searchsorted(ev_t[o], end, side="left"))
        o = o[:m]
        _EV[(start, end)] = (ev_t[o].tolist(), ev_k[o].tolist(), ev_i[o].tolist())
    return _EV[(start, end)]


# ------------------------------------------------------------------------------------------------------- simulator
def simulate(S, lab, start, end, family, pi, B=None, guard="none", prob=False, eta=None, record_mode="ht", tau=0.025, nmin_e6=500):
    """family: 'cert' | 'aci' | 'static' (set-and-forget: certified once at start with pi=0, no audits, blind records)
    | 'e6' (E6's per-lane target, used for the reproduction check). record_mode 'full' = records see every label
    (diagnostic, not deployable)."""
    created, closed, agt = S["created"], S["closed"], S["agt"]
    fail, f7 = lab["fail"], lab["f7"]
    n, nk, npd = S["n"], S["nk"], S["npd"]
    pre = created < start
    g_ffb = lab["failf"][pre].sum() / lab["fbf"][pre].sum()
    Ag = A * g_ffb
    eff_pi = 0.0 if family == "static" else pi
    budget = None if B is None else B / 1000.0
    full = record_mode == "full"
    risk = np.full(n, np.nan); elig = np.zeros(n, bool)
    inlane = np.zeros(n, bool); aud = np.zeros(n, bool); probf = np.zeros(n, bool)
    obs_fb, obs_f, nlane = [0.0] * nk, [0.0] * nk, [0] * nk
    inlane_l, wgt_l = [False] * n, [0.0] * n
    created_l, key_l, u_l, fail_l, fb_l = S["created_l"], S["dep_l"], S["u_l"], lab["fail_l"], lab["fb_l"]
    ctl = {"grid": None, "gvals": None, "q": None, "wouldbe": None}
    timeline = []

    def stats(t):
        """Per grid candidate: stratum counts of the candidate lane in the certification window."""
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
        rec = (created >= t - 21 * DAY) & (created < t - 7 * DAY) & ~inlane    # fully reviewed (non-lane), recent
        win = w & ~inlane                                                      # fully reviewed, certification window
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
        comp = np.vstack([np.zeros((1, npd)), np.cumsum(oh, axis=0)])[k]       # candidate lane's window PRs by product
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
        E = ((1 - pi_b) * (n_a * U_a + N_b * U_b) + (1 - PROB_P) * N_c * U_c) / N_w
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

    def e6_choose(t):
        w, N_w, we, k, s = stats(t)
        n_a, x_a = s[:, 0], s[:, 1]
        N_b, n_b, x_b = s[:, 2] + s[:, 5], s[:, 3] + s[:, 6], s[:, 4] + s[:, 7]
        tot = n_a + N_b
        U_a = np.where(n_a > 0, cp_vec(x_a, n_a, DELTA / 2), 0.0)
        U_b = np.where(N_b > 0, cp_vec(x_b, n_b, DELTA / 2), 0.0)
        ucb = (n_a * U_a + N_b * U_b) / np.maximum(tot, 1)
        j = fixed_sequence(ucb <= tau, tot >= nmin_e6)
        return j, {"bound": None if j is None else float(ucb[j])}

    def aci_estimate(t):
        """HT escapes per 1,000 PRs opened in [t-28d, t-14d): audited lane PRs closed before t, plus failures of fully
        observed PRs that would have been in the lane, each an escape with probability (1-pi)."""
        P = (created >= t - 2 * STEP) & (created < t - STEP)
        done = P & (closed < t) & fail
        p = np.where(probf, PROB_P, pi)
        x_ht = float(((1 - p) / p)[done & inlane & aud].sum())
        x_full = float((done & ~inlane & ctl["wouldbe"]).sum()) * (1 - pi)
        return 1000.0 * (x_ht + x_full) / int(P.sum()), {"E_hat_audited_part": 1000.0 * x_ht / int(P.sum()), "n_period": int(P.sum())}

    def checkpoint(t):
        if ctl["grid"] is None:   # fixed grid from the pre-start score distribution of eligible PRs (E6)
            pm = (created < start) & elig
            ctl["gvals"] = np.quantile(risk[pm], LEVELS)
            ctl["grid"] = np.unique(ctl["gvals"])
        grid = ctl["grid"]
        rec = {"t": int(t), "date": day(t)}
        if family == "static" and timeline:
            rec.update({k2: timeline[0][k2] for k2 in ("lane_open", "theta", "bound")})
            timeline.append(rec)
            return timeline[0]["theta"]
        if family == "e6":
            j, info = e6_choose(t)
            theta = None if j is None else float(grid[j])
        elif family in ("cert", "static"):
            j, info = cert_choose(t, eff_pi, guard if family == "cert" else "none")
            theta = None if j is None else float(grid[j])
        else:
            if ctl["q"] is None:   # q_1: CERT/none/off certification on the imported history
                j, info = cert_choose(t, pi, "none")
                th0 = None if j is None else grid[j]
                ctl["q"] = 0.0 if th0 is None else float(LEVELS[np.flatnonzero(ctl["gvals"] == th0).max()])
                ctl["wouldbe"] = (pre & elig & (risk <= th0)) if th0 is not None else np.zeros(n, bool)
                info["E_hat"] = None
            else:
                Ehat, info = aci_estimate(t)
                ctl["q"] = min(max(ctl["q"] + eta * (B - Ehat) / B, 0.0), Q_MAX)
                info["E_hat"] = Ehat
            jq = int(np.searchsorted(LEVELS, ctl["q"] + 1e-12, side="right")) - 1   # largest grid level <= q
            theta = None if jq < 0 else float(ctl["gvals"][jq])
            info["q"] = ctl["q"]
        rec.update({"lane_open": theta is not None, "theta": theta, **info})
        timeline.append(rec)
        return theta

    theta = None
    ev_t, ev_k, ev_i = events(S, start, end)
    for t, k, i in zip(ev_t, ev_k, ev_i):
        if k == 0:     # PR opens: score from observed records, admission, audit draw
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
        elif k == 1:   # PR closes: enters its deployment's record (HT weight; 0 for unaudited lane PRs)
            wgt = 1.0 if (not inlane_l[i] or full) else wgt_l[i]
            if wgt:
                kk = key_l[i]
                obs_fb[kk] += wgt * fb_l[i]; obs_f[kk] += wgt * fail_l[i]
        else:
            theta = checkpoint(t)
    return {"inlane": inlane, "aud": aud, "prob": probf, "timeline": timeline, "risk": risk, "elig": elig}


# ----------------------------------------------------------------------------------------------------- evaluation
def evaluate(S, lab, sim, start, end, B, pi):
    cr, F, u = S["created"], lab["fail"], S["u"]
    ev = (cr >= start) & (cr < end); N = int(ev.sum())
    lane = sim["inlane"] & ev; au = sim["aud"] & lane; esc = lane & ~sim["aud"] & F; pr = sim["prob"] & lane
    tl = {c["t"]: c for c in sim.get("timeline", [])}
    periods = []
    for t in np.arange(start, end, STEP):
        P = ev & (cr >= t) & (cr < t + STEP); NP = int(P.sum()); LP = lane & P
        c = tl.get(int(t), {})
        periods.append({"start": day(t), "lane_open": c.get("lane_open"), "theta": c.get("theta"), "n_prs": NP, "n_lane": int(LP.sum()),
                        "escapes": int((esc & P).sum()), "escapes_per_1000_prs": 1000.0 * (esc & P).sum() / NP,
                        "lane_fail_per_pr": float(F[LP].mean()) if LP.any() else None, "coverage": LP.sum() / NP,
                        "base_fail_per_pr": float(F[P].mean())})
    months = []
    for mo in sorted(set(S["month"][ev])):
        mm = ev & (S["month"] == mo); LM = lane & mm
        months.append({"month": mo, "n_prs": int(mm.sum()), "escapes_per_1000_prs": 1000.0 * (esc & mm).sum() / mm.sum(),
                       "lane_fail_per_pr": float(F[LM].mean()) if LM.any() else None, "coverage": LM.sum() / mm.sum()})
    opened = [p["lane_open"] for p in periods]
    return {"n_prs": N, "n_lane": int(lane.sum()), "coverage": lane.sum() / N,
            "lane_fail_per_pr": float(F[lane].mean()) if lane.any() else None,
            "escapes": int(esc.sum()), "escapes_per_1000_prs": 1000.0 * esc.sum() / N,
            "reviews_skipped_share": (lane & ~sim["aud"]).sum() / N,
            "sentinel_reviews_share": au.sum() / N,
            "probation_lane_prs": int(pr.sum()), "probation_audits": int((pr & au).sum()),
            "probation_extra_audits_share": (pr & au & (u >= pi)).sum() / N,
            "open_checkpoints": int(sum(bool(o) for o in opened)), "n_checkpoints": len(periods),
            "pattern": "".join("O" if o else "." for o in opened),
            "periods_over_B": int(sum(p["escapes_per_1000_prs"] > B for p in periods)),
            "months_over_B": int(sum(m["escapes_per_1000_prs"] > B for m in months)),
            "periods": periods, "months": months}


def summary(e):
    return {k: v for k, v in e.items() if k not in ("periods", "months")}


def full_label_risk(S, lab, start):
    """f_fb from records that see every label (PRs of the deployment closed strictly before this PR opened), with
    E6's prior from PRs created before start: the hindsight oracle's score."""
    created, closed, dep = S["created"], S["closed"], S["dep"]
    pre = created < start
    g_ffb = lab["failf"][pre].sum() / lab["fbf"][pre].sum()
    SH = np.int64(1) << 32
    kc = dep * SH + closed
    o = np.argsort(kc, kind="stable"); kc = kc[o]
    cfb = np.concatenate([[0.0], np.cumsum(lab["fbf"][o])]); cf = np.concatenate([[0.0], np.cumsum(lab["failf"][o])])
    hi = np.searchsorted(kc, dep * SH + created, side="left"); lo = np.searchsorted(kc, dep * SH, side="left")
    pfb, pf = cfb[hi] - cfb[lo], cf[hi] - cf[lo]
    return (pf + A * g_ffb) / (pfb + A), pfb >= K_MIN, pfb, pf


def oracle(S, lab, start, end, B, pi):
    """Best static theta in hindsight for the escape budget: test labels, full-label records (not achievable).
    Escapes use the same sentinel draws at rate pi (pi=0: every lane failure is an escape)."""
    risk, elig, _, _ = full_label_risk(S, lab, start)
    cr, F, u = S["created"], lab["fail"], S["u"]
    ev = (cr >= start) & (cr < end); N = int(ev.sum())
    idx = np.flatnonzero(ev & elig)
    idx = idx[np.argsort(risk[idx], kind="stable")]; r = risk[idx]
    esc = np.cumsum(F[idx] & (u[idx] >= pi))
    cut = np.r_[np.flatnonzero(np.diff(r) > 0), len(r) - 1]      # last PR at each distinct score
    ok = (1000.0 * esc[cut] / N <= B) & (cut + 1 >= 200)
    theta = float(r[cut[ok][-1]]) if ok.any() else None
    inl = ev & elig & (risk <= theta) if theta is not None else np.zeros(S["n"], bool)
    sim = {"inlane": inl, "aud": inl & (u < pi), "prob": np.zeros(S["n"], bool),
           "timeline": [{"t": int(t), "lane_open": theta is not None, "theta": theta} for t in np.arange(start, end, STEP)]}
    return {"theta": theta, **evaluate(S, lab, sim, start, end, B, pi)}


def e6_published(S, lab, start, end, B, pi):
    """The E6 per-lane controller exactly as published (certified_autonomy.simulate, frozen design, tau 2.5%)."""
    Xv = S["X0"].copy()
    Xv["fail"] = lab["fail"]; Xv["has_human_feedback"] = lab["fb"]
    inl, sen, tl = ca.simulate(Xv, "dep", 0.025, pi, start, end, score="f_fb", lag=LAG, nmin=500)
    sim = {"inlane": inl, "aud": sen & inl, "prob": np.zeros(S["n"], bool), "timeline": tl}
    return sim, evaluate(S, lab, sim, start, end, B, pi)


def run(S, labs, d, start, end, B, pi, label="fail", record_mode="ht"):
    kw = {k: d[k] for k in ("guard", "prob", "eta") if k in d}
    sim = simulate(S, labs[label], start, end, d["family"], pi, B=B, record_mode=record_mode, **kw)
    return sim, evaluate(S, labs[label], sim, start, end, B, pi)


# -------------------------------------------------------------------------------------------------------- output
def js(o, nd=6):
    if isinstance(o, dict):
        return {str(k): js(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [js(v, nd) for v in o]
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else round(float(o), nd)
    return o


def dumps(o, ind=0):
    """JSON with one line per flat record (period rows, months, timeline entries)."""
    flat = lambda v: not isinstance(v, (dict, list))  # noqa: E731
    pad = " " * (ind + 1)
    if isinstance(o, dict) and not all(flat(v) for v in o.values()):
        return "{\n" + ",\n".join(f"{pad}{json.dumps(k)}: {dumps(v, ind + 1)}" for k, v in o.items()) + "\n" + " " * ind + "}"
    if isinstance(o, list) and not all(flat(v) for v in o):
        return "[\n" + ",\n".join(pad + dumps(v, ind + 1) for v in o) + "\n" + " " * ind + "]"
    return json.dumps(o)


def write(res):
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1)}
    with open(OUTF, "w") as fh:
        fh.write(dumps(js(res)) + "\n")
    log("wrote", OUTF)


def test_stage(S, labs, sel, starts, end):
    """The selected design at the primary setting and every pre-registered variant (one factor at a time), the
    references at the same budget, and all 9 designs (flagged not_selected)."""
    base = {"start": starts[0], "B": B_PRIMARY, "pi": PI_PRIMARY, "label": "fail"}
    settings = ([("primary", {})] + [(f"start {s}", {"start": s}) for s in starts[1:]]
                + [("pi 5%", {"pi": 0.05}), ("pi 20%", {"pi": 0.2}), ("B 1.0", {"B": 1.0}), ("B 5.0", {"B": 5.0}),
                   ("label fail_third", {"label": "fail_third"}), ("label fail_other (extra)", {"label": "fail_other"})])
    cache_sf, cache_e6, sims, outs = {}, {}, {}, []
    for sname, ch in settings:
        s = {**base, **ch}
        st, B, pi, lb = TS(s["start"]), s["B"], s["pi"], s["label"]
        lab = labs[lb]
        m = (S["created"] >= st) & (S["created"] < end)
        out = {"setting": sname, **s, "n_prs": int(m.sum()), "base_fail_per_pr": float(lab["fail"][m].mean())}
        sim, e = run(S, labs, sel, st, end, B, pi, lb)
        sims[sname] = sim
        out["selected"] = {"design": sel["name"], **e, "timeline": sim["timeline"]}
        log(f"test {sname:26s} SELECTED cov {e['coverage']:.4f} lane {e['lane_fail_per_pr']} esc/1k {e['escapes_per_1000_prs']:.3f} "
            f"periods>B {e['periods_over_B']}/{e['n_checkpoints']} open {e['pattern']}")
        kf = (s["start"], B, lb)
        if kf not in cache_sf:
            simf, ef = run(S, labs, {"family": "static"}, st, end, B, 0.0, lb)
            cache_sf[kf] = {**ef, "theta": simf["timeline"][0]["theta"]}
        ke = (s["start"], pi, lb)
        if ke not in cache_e6:
            cache_e6[ke] = e6_published(S, lab, st, end, B, pi)
        e6 = evaluate(S, lab, cache_e6[ke][0], st, end, B, pi)
        out["references"] = {"set_and_forget": cache_sf[kf], "e6_per_lane_controller": e6,
                             "oracle_same_pi": oracle(S, lab, st, end, B, pi), "oracle_no_audit": oracle(S, lab, st, end, B, 0.0)}
        r_ = out["references"]
        log(f"   refs: set-and-forget cov {r_['set_and_forget']['coverage']:.4f} esc/1k {r_['set_and_forget']['escapes_per_1000_prs']:.3f} "
            f"periods>B {r_['set_and_forget']['periods_over_B']} | E6 cov {e6['coverage']:.4f} esc/1k {e6['escapes_per_1000_prs']:.3f} "
            f"periods>B {e6['periods_over_B']} | oracle cov {r_['oracle_same_pi']['coverage']:.4f} (no audit {r_['oracle_no_audit']['coverage']:.4f})")
        out["not_selected"] = []
        for d in DESIGNS:
            if d["name"] != sel["name"]:
                _, e2 = run(S, labs, d, st, end, B, pi, lb)
                out["not_selected"].append({"design": d["name"], "flag": "not_selected", **e2})
        log("   all 9 (cov/esc per 1k/periods>B):", " | ".join(f"{x['design']} {x['coverage']:.3f}/{x['escapes_per_1000_prs']:.2f}/{x['periods_over_B']}"
                                                          for x in [out["selected"]] + out["not_selected"]))
        outs.append(out)
    return outs, sims


def hypotheses(T, starts, B0):
    P0 = T["primary"]; sp = P0["selected"]
    names = ["primary"] + [f"start {s}" for s in starts[1:]]
    h2 = {}
    for nm in names:
        x = T[nm]["selected"]
        h2[T[nm]["start"]] = {"escapes_per_1000_prs": x["escapes_per_1000_prs"], "periods_over_B": x["periods_over_B"], "n_periods": x["n_checkpoints"],
                              "holds": bool(x["escapes_per_1000_prs"] <= B0 and x["periods_over_B"] <= 2)}
    n_hold = int(sum(v["holds"] for v in h2.values()))
    orc, orc0 = P0["references"]["oracle_same_pi"], P0["references"]["oracle_no_audit"]
    sf, e6r = P0["references"]["set_and_forget"], P0["references"]["e6_per_lane_controller"]
    H = {"H1": {"claim": "lane open at >= 5 of the 7 test checkpoints (primary run)", "met": bool(sp["open_checkpoints"] >= 5),
                "numbers": {"open_checkpoints": sp["open_checkpoints"], "n_checkpoints": sp["n_checkpoints"], "pattern": sp["pattern"]}},
         "H2": {"claim": "escapes per 1,000 <= B and at most 2 periods over B, for at least 3 of the 4 start dates", "B": B0,
                "met": bool(n_hold >= 3), "numbers": {"by_start": h2, "starts_holding": n_hold}},
         "H3": {"claim": "coverage >= 50% of the best static lane in hindsight at the same budget (same pi)",
                "met": bool(orc["coverage"] > 0 and sp["coverage"] >= 0.5 * orc["coverage"]),
                "numbers": {"coverage": sp["coverage"], "oracle_coverage": orc["coverage"],
                            "ratio": sp["coverage"] / orc["coverage"] if orc["coverage"] else None,
                            "oracle_no_audit_coverage": orc0["coverage"],
                            "ratio_to_no_audit_oracle": sp["coverage"] / orc0["coverage"] if orc0["coverage"] else None}},
         "H4": {"claim": "fewer periods over B than set-and-forget at the same budget, and more coverage than the E6 per-lane controller",
                "met": bool(sp["periods_over_B"] < sf["periods_over_B"] and sp["coverage"] > e6r["coverage"]),
                "numbers": {"periods_over_B": sp["periods_over_B"], "set_and_forget_periods_over_B": sf["periods_over_B"],
                            "coverage": sp["coverage"], "e6_coverage": e6r["coverage"], "e6_escapes_per_1000_prs": e6r["escapes_per_1000_prs"],
                            "e6_periods_over_B": e6r["periods_over_B"], "set_and_forget_escapes_per_1000_prs": sf["escapes_per_1000_prs"]}}}
    return H, h2, names


def cause_analysis(S, labs, sel, T, sims, h2, names, end):
    """Per-period causes for the selected design (as in the E6 audit): late entrants vs incumbents, per-product shift,
    blindness (rerun with records that see every label). Primary run, plus every start date that broke H2."""
    out = {}
    cr, dep, agt = S["created"], S["dep"], S["agt"]
    F = labs["fail"]["fail"]
    for nm in names:
        x = T[nm]
        if nm != "primary" and h2[x["start"]]["holds"]:
            continue
        st = TS(x["start"]); sim = sims[nm]
        ev = (cr >= st) & (cr < end)
        lane = sim["inlane"] & ev; esc = lane & ~sim["aud"] & F
        inc = np.isin(dep, np.unique(dep[lane & (cr < st + STEP)]))   # incumbents: a lane PR in the first period
        _, ef = run(S, labs, sel, st, end, B_PRIMARY, PI_PRIMARY, "fail", record_mode="full")
        rows = []
        for p, pf in zip(x["selected"]["periods"], ef["periods"]):
            t = TS(p["start"]); P = ev & (cr >= t) & (cr < t + STEP); NP = int(P.sum())

            def grp(Lm):
                return {"n_lane": int(Lm.sum()), "lane_fail_per_pr": float(F[Lm].mean()) if Lm.any() else None,
                        "escapes_per_1000_prs": 1000.0 * (esc & Lm).sum() / NP}
            prods = {}
            for c in range(S["npd"]):
                Pc = P & (agt == c); Lc = lane & Pc
                prods[S["pname"][c]] = {"n_prs": int(Pc.sum()), "base_fail_per_pr": float(F[Pc].mean()) if Pc.any() else None,
                                        "n_lane": int(Lc.sum()), "lane_fail_per_pr": float(F[Lc].mean()) if Lc.any() else None,
                                        "escapes": int((esc & Lc).sum()), "share_of_escapes": (esc & Lc).sum() / max((esc & P).sum(), 1)}
            top = max(range(S["npd"]), key=lambda c: prods[S["pname"][c]]["escapes"])
            Pn = P & (agt != top)
            rows.append({"start": p["start"], "over_B": bool(p["escapes_per_1000_prs"] > B_PRIMARY), "escapes_per_1000_prs": p["escapes_per_1000_prs"],
                         "base_fail_per_pr": p["base_fail_per_pr"], "coverage": p["coverage"], "lane_fail_per_pr": p["lane_fail_per_pr"],
                         "incumbents": grp(lane & P & inc), "late_entrants": grp(lane & P & ~inc),
                         "late_entrant_share_of_lane": (lane & P & ~inc).sum() / max((lane & P).sum(), 1),
                         "late_entrant_share_of_escapes": (esc & P & ~inc).sum() / max((esc & P).sum(), 1),
                         "products": prods, "top_escape_product": S["pname"][top],
                         "escapes_per_1000_without_top_product": 1000.0 * (esc & Pn).sum() / max(Pn.sum(), 1),
                         "records_see_every_label": {"escapes_per_1000_prs": pf["escapes_per_1000_prs"], "coverage": pf["coverage"],
                                                     "lane_fail_per_pr": pf["lane_fail_per_pr"], "lane_open": pf["lane_open"]}})
        out[x["start"]] = {"design": sel["name"], "incumbent_definition": "deployment with a lane PR in the first 14-day period",
                           "periods_over_B": [r["start"] for r in rows if r["over_B"]], "periods": rows,
                           "blindness_records_see_every_label": summary(ef)}
        log(f"cause analysis {x['start']}: periods over B {out[x['start']]['periods_over_B']} | records see every label: "
            f"periods over B {ef['periods_over_B']}, esc/1k {ef['escapes_per_1000_prs']:.3f}, cov {ef['coverage']:.4f}")
    return out


IMPLEMENTATION_CHOICES = [
    "Labels: for a label variant v, fail_v and fb_v replace the failure and feedback flags everywhere (risk score, "
    "K_MIN eligibility, records, bound, drift guard, evaluation), as in the E6 audit's label check. B is not rescaled.",
    "CERT bound: every stratum uses Clopper-Pearson at delta/3, also when probation is off (stratum c then empty). "
    "U = 0 for an empty stratum; U_b (U_c) = 1 when the stratum has lane PRs but no audits.",
    "nmin: a candidate with fewer than 200 labelled PRs (n_a + n_b + n_c) is skipped. Labelled counts grow with theta, "
    "so only a prefix is skipped. If no candidate is tested, or the first tested candidate fails, the lane is closed "
    "until the next checkpoint.",
    "Drift guard: 'fully reviewed (non-lane)' = PRs not in the fast lane (audited lane PRs excluded). n_rec counts all "
    "such PRs opened in [t-21d, t-7d), closed or not. p_win uses the non-lane PRs of the certification window as "
    "defined (opened in [t-70d, t-14d) and closed before t). 7-day failure = fail and closed_t - created_t <= 7 days. "
    "Product guard: R = sum over products of (share of the candidate lane's window PRs, all three strata) x R_product, "
    "then max(1, R); p_win of a product with no reviewed window PRs is 0.",
    "Probation: a deployment's first 20 fast-lane PRs since the start, never reset (also if the lane closes and "
    "reopens). The audit draw reuses the PR's sentinel uniform (audited if u < 0.5), so base-rate sentinels are a "
    "subset of probation audits. Extra audit cost = probation audits with u >= pi.",
    "ACI threshold: theta(q) = the grid value at the largest grid quantile level <= q (levels 1%..90%); q < 1% closes "
    "the lane. q_1 = the largest grid level whose value equals the CERT/none/off threshold at the start (0 if that "
    "certification closes the lane). q is updated at every checkpoint after the first.",
    "ACI estimate: E_hat = 1000 x [sum over audited lane PRs opened in [t-28d, t-14d) and closed before t of "
    "fail x (1-pi)/pi + (1-pi) x failures of fully observed PRs that would have been in the lane] / all PRs opened in "
    "[t-28d, t-14d). 'Would have been in the lane' = PRs opened before the start that the start lane (theta(q_1)) "
    "admits; after the start every PR meeting the lane rule was in the lane, so this term only enters the first update.",
    "Open checkpoint: CERT, a candidate passed; ACI, q >= 1%; set-and-forget, its one decision.",
    "Set-and-forget: the CERT/none/off bound with pi = 0 on the start date only; no audits; records blind to lane PRs "
    "(E6's static mode).",
    "E6 reference: certified_autonomy.simulate as published (score f_fb, lag 14, nmin 500, tau 2.5%) at the run's "
    "pi, start and label, evaluated with this module's escape metrics.",
    "Hindsight oracle: exact best static threshold over all distinct full-label scores of eligible test PRs, lane of "
    "at least 200 PRs (as E6's oracle). Escapes use the run's own sentinel draws at the same pi; a no-audit oracle "
    "(pi = 0) is also reported. H3 uses the same-pi oracle.",
    "Periods: 14-day intervals from the start; the last is cut at the end of the window (dev: Dec 19-31). Months: "
    "calendar months within the window. 'Over B' means strictly greater than B. Decisions use unrounded values.",
    "Selection ties on coverage (none expected) go to the earlier design in the listed order.",
    "Test variants change one factor at a time around the primary setting. H2 counts 'at most 2 periods over B' for "
    "every start date, although later starts have 6, 5 and 4 periods. For a later start date the references start on "
    "that date too (set-and-forget is certified on it).",
    "Event processing stops at the end of the evaluation window; later events cannot change any lane decision.",
    "Agent products are reported as product_1..product_6 (product_1 = most PRs in the data).",
]


# ------------------------------------------------------------------------------------------------------------ main
if __name__ == "__main__":
    log("loading")
    S, labs = prepare()
    res = {"study": "E6b", "prereg": "E6b_PREREG.md", "module": "autonomy_controller.py", "n_prs": S["n"],
           "design_fixed": {"score": "f_fb (A=2)", "k_min": K_MIN, "checkpoint_days": 14, "window_days": 56, "lag_days": 14,
                            "delta": DELTA, "delta_per_stratum": f"delta/{CERT_SPLIT}", "nmin_labelled": NMIN_LAB,
                            "grid": "60 quantiles (1%-90%) of the pre-start score among eligible PRs",
                            "probation": {"first_lane_prs": PROB_N, "audit_rate": PROB_P}, "guard_pseudo_count": G_K,
                            "aci_q_range": [0.0, Q_MAX]},
           "designs": [d["name"] for d in DESIGNS], "implementation_choices": IMPLEMENTATION_CHOICES,
           "data_checks": {"loader_identical_to_E6": S["same_as_e6_loader"], "clean_fail_any_equals_fail": S["fail_any_equals_fail"]},
           "changes_after_test": []}

    # ---- 1. reproduce E6 (frozen design, tau 2.5%, pi 10%, start 2026-01-01) with this module's code path ----
    st0 = TS("2026-01-01")
    pub = json.load(open(os.path.join(OUT, "certified_autonomy.json")))
    pr = [r for r in pub["test"]["runs"] if r["policy"] == "controller: deployment record" and r["tau"] == 0.025 and r["pi"] == 0.1][0]
    sim_e6 = simulate(S, labs["fail"], st0, TEST_END, "e6", 0.1, tau=0.025, nmin_e6=500)
    ev_e6 = evaluate(S, labs["fail"], sim_e6, st0, TEST_END, B_PRIMARY, 0.1)
    inl, sen, tl = ca.simulate(S["X0"], "dep", 0.025, 0.1, st0, TEST_END, score="f_fb", lag=LAG, nmin=500)
    e6tl = lambda tl_: [{**c, "ucb": None if c["bound"] is None else round(c["bound"], 5)} for c in tl_]  # noqa: E731  E6's timeline key
    ca_ev = ca.evaluate(S["X0"], sim_e6["inlane"], sim_e6["aud"], 0.025, st0, TEST_END, e6tl(sim_e6["timeline"]))
    same = bool(np.array_equal(inl, sim_e6["inlane"]) and np.array_equal(sen & inl, sim_e6["aud"]))
    pd_dev = [r for r in pub["dev"]["candidates"] if r["score"] == "f_fb" and r["lag_days"] == 14 and r["nmin"] == 500][0]
    sim_e6d = simulate(S, labs["fail"], DEV_START, DEV_END, "e6", 0.1, tau=0.025, nmin_e6=500)
    ev_e6d = ca.evaluate(S["X0"], sim_e6d["inlane"], sim_e6d["aud"], 0.025, DEV_START, DEV_END, e6tl(sim_e6d["timeline"]))
    keys = ["coverage", "lane_fail_per_pr", "escapes_per_1000_prs", "reviews_skipped_share", "periods_open", "periods_realized_over_tau"]
    res["reproduces_e6"] = {
        "design": {"score": "f_fb", "lag_days": 14, "nmin": 500, "tau": 0.025, "pi": 0.1, "start": "2026-01-01"},
        "published": {k: pr[k] for k in keys},
        "this_module": {k: ca_ev[k] for k in keys},
        "match": all(ca_ev[k] == pr[k] for k in keys),
        "identical_lane_and_sentinels_to_certified_autonomy_simulate": same,
        "this_module_escapes_per_1000_exact": ev_e6["escapes_per_1000_prs"],
        "dev_check_f_fb_14_500": {"published": {k: pd_dev[k] for k in keys}, "this_module": {k: ev_e6d[k] for k in keys},
                                  "match": all(ev_e6d[k] == pd_dev[k] for k in keys)}}
    log("reproduces E6:", res["reproduces_e6"]["match"], "identical arrays:", same, "dev check:", res["reproduces_e6"]["dev_check_f_fb_14_500"]["match"],
        {k: ca_ev[k] for k in keys[:3]})
    assert res["reproduces_e6"]["match"] and same, "E6 reproduction failed"

    # ---- 2. DEV: all 9 designs, then the pre-registered selection rule ----
    dev_rows = []
    for d in DESIGNS:
        sim, e = run(S, labs, d, DEV_START, DEV_END, B_PRIMARY, PI_PRIMARY)
        e["qualifies"] = bool(e["escapes_per_1000_prs"] <= B_PRIMARY and e["periods_over_B"] <= 2)
        dev_rows.append({"design": d["name"], **e, "timeline": sim["timeline"]})
        log(f"dev {d['name']:18s} cov {e['coverage']:.4f} lane {e['lane_fail_per_pr']} esc/1k {e['escapes_per_1000_prs']:.3f} "
            f"periods>B {e['periods_over_B']}/{e['n_checkpoints']} months>B {e['months_over_B']} open {e['pattern']} audit {e['sentinel_reviews_share']:.4f}")
    qual = [r for r in dev_rows if r["qualifies"]]
    if qual:
        pick = max(qual, key=lambda r: r["coverage"]); met = True
    else:
        pick = min(dev_rows, key=lambda r: (r["periods_over_B"], -r["coverage"])); met = False
    sel = [d for d in DESIGNS if d["name"] == pick["design"]][0]
    res["dev"] = {"setting": {"start": "2025-08-01", "evaluate": "2025-08-01 to 2025-12-31", "B_per_1000": B_PRIMARY, "pi": PI_PRIMARY, "label": "fail"},
                  "table": [{k: r[k] for k in ("design", "coverage", "lane_fail_per_pr", "escapes_per_1000_prs", "periods_over_B", "months_over_B",
                                                "open_checkpoints", "n_checkpoints", "pattern", "reviews_skipped_share", "sentinel_reviews_share",
                                                "probation_extra_audits_share", "qualifies")} for r in dev_rows],
                  "runs": dev_rows,
                  "selection": {"rule": "qualify: dev escapes per 1,000 <= B and at most 2 of 11 periods over B; pick the largest dev coverage; "
                                        "fallback: fewest periods over B, then larger coverage",
                                "qualifying": [r["design"] for r in qual], "selected": pick["design"], "criterion_met": met,
                                "selected_on": "dev only", "written_before_any_test_run": True}}
    res["protocol_log"] = {"dev_selection_written_at": now_utc()}
    write(res)
    log("SELECTED", pick["design"], "criterion met:", met)
    if "--dev-only" in sys.argv:
        sys.exit(0)

    # ---- 3. TEST (exploratory): selected design, every variant, references, all 9 designs ----
    res["protocol_log"]["first_test_run_at"] = now_utc()
    starts = ["2026-01-01", "2026-01-15", "2026-01-29", "2026-02-12"]
    settings, sims = test_stage(S, labs, sel, starts, TEST_END)
    res["test"] = {"status": "exploratory: the test quarter was used before (E5, E6, v0, E6 audit)", "evaluate_to": "2026-03-31",
                   "selected_design": sel["name"], "settings": settings}
    T = {x["setting"]: x for x in settings}

    # ---- 4. hypotheses, mechanically; 5. cause analysis if H2 fails ----
    res["hypotheses"], h2, names = hypotheses(T, starts, B_PRIMARY)
    log("hypotheses:", {k: v["met"] for k, v in res["hypotheses"].items()})
    res["cause_analysis"] = None if res["hypotheses"]["H2"]["met"] else cause_analysis(S, labs, sel, T, sims, h2, names, TEST_END)
    res["protocol_log"]["finished_at"] = now_utc()
    write(res)
    log("done; wall", round(time.time() - T0, 1), "s; cpu", round(time.process_time() - C0, 1), "s")
