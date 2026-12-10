"""E14 part B: X5 (a bound a live system can compute, under drift) and X8 (strata under one joint bound).
Pre-registered: E14_PREREG.md (X5, X8). Everything here is exploratory: both periods were used before (E5-E13).

  Baseline  E10's R-ALL (randomized_lanes.r_sim), 50 draws, both periods; must reproduce randomized_lanes.json exactly.
  X5(a)     walk-forward exceedance: per focal organisation and 14-day period (grid anchored at 2026-01-01, extended
            back to the data start), does the reviewed eligible PRs' failure rate in [t, t+14d) exceed E10's bound
            U_t x R_t computed at t? Lane-free history (primary) and E10's in-run bounds (secondary, 50 draws).
  X5(b)     concurrent accounting under an anytime-valid upper confidence sequence (beta-binomial mixture, Robbins
            1970; Howard et al. 2021): daily shares, carry-forward of unspent budget within the period, cap 0.5,
            probation, n < 50 control PRs means no lane.
  X5(c)     E10's R-ALL plus a Bernoulli CUSUM (Page 1954) on the control group's 3-day failures; an alarm closes the
            lane for 14 days. Parameters chosen on dev only, logged (interim JSON) before any test run.
  X5(d)     E12's G2 (faster local guard, network_radar.sim, kL = 3, daily) as the comparator.
  X8        E11's S1, S2, S6 (and a random-split placebo with S3's shares) under one Fay-Feuer (1997) gamma upper
            bound on the weighted stratum sum; shares chosen numerically to maximize coverage.
Run from the repo root: nice -n 10 python research/studies/E_agent_prs_in_the_wild/live_bounds.py [--profile N]
Output: results/live_bounds.json
"""
import sys
sys.dont_write_bytecode = True
import json, os, time, warnings  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.special import betaln, xlogy, xlog1py, gammaincinv  # noqa: E402
from scipy.stats import binom, poisson  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import randomized_lanes as rl  # noqa: E402  (E10, read-only)
import network_radar as nr  # noqa: E402  (E12, read-only: G2 simulator)
import signal_lanes as sl  # noqa: E402  (E11, read-only: window statistics per stratum, strat_sim)
ac = rl.ac
from autonomy_controller import DAY, STEP, WINDOW, LAG, G_K, TS, cp_vec  # noqa: E402

OUTF = os.path.join(ac.OUT, "live_bounds.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E14_PREREG.md"
B0, PI0, S_MAX, NMIN, CP_D = rl.B0, rl.PI0, rl.S_MAX, rl.NMIN_WIN, rl.CP_D
SEEDS = rl.SEEDS
PERIODS = rl.PERIODS
# ---- X5(a)
WF_ANCHOR = TS("2026-01-01")
EXCEED_READ = 0.10
# ---- X5(b): fixed before any run
CS_ALPHA = 0.05
CS_PRIOR = (1.0, 19.0)          # beta-binomial mixture prior: mean 5% (pooled base rate known from E5-E10), 20 pseudo-PRs
CS_PRIOR_SENS = (1.0, 1.0)      # sensitivity: uniform mixture
DUE_DAYS = 7                    # a PR's 7-day outcome is due at the first midnight more than 7 days after it opened
FORECAST_DAYS = 14              # volume and eligible-share forecast: the organisation's last 14 days
CS_REF = ("Beta-binomial mixture (conjugate mixture) confidence sequence: Robbins, H. (1970), Statistical methods related "
          "to the law of the iterated logarithm, Ann. Math. Statist. 41:1397-1409; Howard, S.R., Ramdas, A., McAuliffe, J., "
          "Sekhon, J. (2021), Time-uniform, nonparametric, nonasymptotic confidence sequences, Annals of Statistics "
          "49(2):1055-1080 (arXiv:1810.08240); validity by Ville's inequality (Ville 1939).")
# ---- X5(c): grid and selection rule fixed before any run
CUSUM_K = 3
CUSUM_RHO = (2.0, 3.0, 5.0)
CUSUM_H = (2.0, 3.0, 4.0, 5.0)
CUSUM_KEEP = 0.90
CUSUM_CLOSE_DAYS = 14
CUSUM_REF = ("Page, E.S. (1954), Continuous inspection schemes, Biometrika 41:100-115 (Bernoulli log-likelihood-ratio "
             "CUSUM; cf. Reynolds and Stoumbos (1999), J. Quality Technology 31:87-108).")
# ---- X5 readings
SUCC_MEDCOV, SUCC_OVER_EXP, SUCC_OVER_REAL = 0.044, 2, 6
# ---- X8
FF_Q = 0.95
FF_REF = ("Fay, M.P. and Feuer, E.J. (1997), Confidence intervals for directly standardized rates: a method based on the "
          "gamma distribution, Statistics in Medicine 16(7):791-801.")
PLACEBO_SEED = 14008
PLACEBO_MAX_LOSS = 0.02
X8_GAIN = 0.25
X8_SIGNALS = ["S1", "S2", "S6"]
FOCUS = ["nodetool-ai", "vm0-ai"]
T0 = time.time(); C0 = time.process_time()
warnings.filterwarnings("ignore", category=RuntimeWarning)
BIG32 = np.int64(1) << 32


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


md5 = rl.md5


# =============================================================================================== bounds
_BBM = {}


def bbm_upper(x, n, prior=CS_PRIOR, alpha=CS_ALPHA):
    """Upper end of the beta-binomial mixture confidence sequence after x failures in n Bernoulli outcomes:
    sup{p : x log p + (n-x) log(1-p) >= log(alpha) + log B(a+x, b+n-x) - log B(a, b)} (bisection, outer end kept).
    Time-uniform: P(exists n: p > bound_n) <= alpha. Monotone increasing in x at fixed n."""
    a, b = prior
    x = np.asarray(x, np.int64); n = np.asarray(n, np.int64)
    key = (n * BIG32 + x).ravel()
    uk, inv = np.unique(key, return_inverse=True)
    vals = np.empty(len(uk))
    miss = []
    for i, k in enumerate(uk.tolist()):
        v = _BBM.get((a, b, alpha, k))
        if v is None:
            miss.append(i)
        else:
            vals[i] = v
    if miss:
        mk = uk[miss]
        nn = (mk // BIG32).astype(float); xx = (mk % BIG32).astype(float)
        thr = np.log(alpha) + betaln(a + xx, b + nn - xx) - betaln(a, b)
        lo = np.divide(xx, nn, out=np.zeros(len(nn)), where=nn > 0); hi = np.ones(len(nn))
        for _ in range(70):
            mid = (lo + hi) / 2
            ins = xlogy(xx, mid) + xlog1py(nn - xx, -mid) >= thr
            lo = np.where(ins, mid, lo); hi = np.where(ins, hi, mid)
        out = np.where(xx >= nn, 1.0, hi)
        for j, i in enumerate(miss):
            vals[i] = out[j]; _BBM[(a, b, alpha, int(uk[i]))] = float(out[j])
    return vals[inv].reshape(x.shape)


def ff_upper(c, n, x):
    """Fay-Feuer one-sided 95% upper bound on sum_k c_k f_k, f_k = x_k / n_k treated as Poisson rates: w = c/n,
    y = sum w x, v = sum w^2 x, wM = max w; Gamma(shape (y+wM)^2/(v+wM^2), scale (v+wM^2)/(y+wM)) 95% quantile."""
    w = np.divide(c, n, out=np.zeros(np.broadcast(c, n).shape), where=n > 0)
    y = (w * x).sum(-1); v = (w * w * x).sum(-1); wM = w.max(-1)
    yy = y + wM; vv = v + wM * wM
    out = np.zeros(yy.shape)
    pos = yy > 0
    out[pos] = gammaincinv(yy[pos] ** 2 / vv[pos], FF_Q) * vv[pos] / yy[pos]
    return out


# =============================================================================================== sub-streams
def build_sub(G, orgs):
    idx = np.flatnonzero(np.isin(G["og"], orgs))
    og_s, uniq = pd.factorize(G["og"][idx])
    C = {"idx": idx, "cr": G["cr"][idx], "cl": G["cl"][idx], "og": og_s.astype(np.int64), "no": len(uniq),
         "full_og": np.asarray(uniq, np.int64), "elig": G["elig"][idx], "F": G["F"][idx], "f7": G["f7"][idx],
         "f3": G["f3"][idx]}
    C["sub_of"] = {int(o): j for j, o in enumerate(C["full_og"])}
    C["D"] = {"created": C["cr"], "closed": C["cl"], "og": C["og"], "no": C["no"], "elig_prob": C["elig"]}
    C["lab"] = {"fail": C["F"], "f7": C["f7"]}
    return C


def ck_stats(C, inlane, t, B=B0, pi=PI0):
    """E10 R-ALL quantities at checkpoint t for every organisation of C (mirrors randomized_lanes.r_sim, one group),
    plus the window control's 3-day failures (for the CUSUM's in-control rate)."""
    cr, cl, og, no, elig, F, f7, f3 = C["cr"], C["cl"], C["og"], C["no"], C["elig"], C["F"], C["f7"], C["f3"]
    ss = lambda x: int(np.searchsorted(cr, x, side="left"))  # noqa: E731
    w0, w1 = ss(t - LAG - WINDOW), ss(t - LAG)
    Wc = cl[w0:w1] < t; ogw = og[w0:w1]; el = elig[w0:w1]; L = inlane[w0:w1]
    allw = np.bincount(ogw[Wc], minlength=no).astype(float)
    ctrl = Wc & el & ~L
    r0, r1 = ss(t - 21 * DAY), ss(t - 7 * DAY)
    rec = ~inlane[r0:r1]
    n_rec = np.bincount(og[r0:r1][rec], minlength=no).astype(float)
    x_rec = np.bincount(og[r0:r1][rec & f7[r0:r1]], minlength=no).astype(float)
    win = Wc & ~L
    n_win = np.bincount(ogw[win], minlength=no).astype(float)
    x_win = np.bincount(ogw[win & f7[w0:w1]], minlength=no).astype(float)
    p_win = np.divide(x_win, n_win, out=np.zeros(no), where=n_win > 0)
    R = np.maximum(1.0, (x_rec + G_K) / (n_rec * p_win + G_K))
    n_g = np.bincount(ogw[ctrl], minlength=no).astype(float)
    x_g = np.bincount(ogw[ctrl & F[w0:w1]], minlength=no).astype(float)
    x3 = np.bincount(ogw[ctrl & f3[w0:w1]], minlength=no).astype(float)
    e_g = np.divide(np.bincount(ogw[Wc & el], minlength=no).astype(float), allw, out=np.zeros(no), where=allw > 0)
    ok = n_g >= NMIN
    U = np.full(no, np.nan)
    if ok.any():
        U[ok] = cp_vec(x_g[ok], n_g[ok], CP_D)
    den = (1 - pi) * U * R * e_g
    okd = ok & (den > 0)
    s = np.zeros(no)
    s[okd] = np.minimum(S_MAX, (B / 1000.0) / den[okd])
    return {"U": U, "R": R, "e": e_g, "n": n_g, "x": x_g, "x3": x3, "s": s}


def period_sub(C, pp):
    st, en = pp["start"], pp["end"]
    nd = int((en - st) // DAY)
    assert (en - st) % DAY == 0
    dstart = np.searchsorted(C["cr"], st + np.arange(nd + 1) * DAY)
    return {"start": st, "end": en, "nd": nd, "dstart": dstart, "a": int(dstart[0]), "b": int(dstart[-1])}


def counts_sub(C, ps, lane, aud):
    a, b = ps["a"], ps["b"]
    og = C["og"][a:b]; no = C["no"]
    L = lane[a:b]; Au = aud[a:b] & L; F = C["F"][a:b]
    return {"lane": np.bincount(og[L], minlength=no), "aud": np.bincount(og[Au], minlength=no),
            "esc": np.bincount(og[L & ~Au & F], minlength=no), "lfail": np.bincount(og[L & F], minlength=no)}


# =============================================================================================== X5(c) / R-ALL day loop
def cusum_batch(ob, z, Cst, h):
    """Bernoulli CUSUM C = max(0, C + z) per organisation over one day's batch (in opening order within an
    organisation), reset to 0 at each alarm. Returns alarmed organisations, organisations in the batch, final C."""
    order = np.argsort(ob, kind="stable"); o = ob[order]; zz = z[order]; m = len(o)
    uo, gstart, gcount = np.unique(o, return_index=True, return_counts=True)
    gid = np.repeat(np.arange(len(uo)), gcount)
    pos = np.arange(m)
    seg = gstart.copy(); c0 = Cst[uo].copy(); alarm = np.zeros(len(uo), bool)
    BG = 1e7
    for _ in range(m + 1):
        act = pos >= seg[gid]
        za = np.where(act, zz, 0.0)
        cs = np.cumsum(za)
        prev = np.concatenate([[0.0], cs])[gstart]
        S = cs - prev[gid]
        T = np.where(act, S - BG * gid, np.inf)
        rm = np.minimum.accumulate(T) + BG * gid
        Cv = S - np.minimum(-c0[gid], rm)
        hit = act & (Cv >= h)
        if not hit.any():
            break
        fh = np.full(len(uo), m)
        np.minimum.at(fh, gid[hit], pos[hit])
        gh = fh < m
        alarm |= gh
        seg[gh] = fh[gh] + 1; c0[gh] = 0.0
    last = gstart + gcount - 1
    cfin = np.where(seg > last, 0.0, Cv[last])
    return uo[alarm], uo, cfin


def run_rall(C, ps, v, u, cus=None, B=B0, pi=PI0, keep=None):
    """E10's R-ALL on a sub-stream, day by day; with cus = {'rho', 'h'} a CUSUM on the control's 3-day failures closes
    the lane for 14 days at each alarm. Without cus it equals randomized_lanes.r_sim (asserted)."""
    og, no, elig = C["og"], C["no"], C["elig"]
    st, nd, ds = ps["start"], ps["nd"], ps["dstart"]
    inlane = np.zeros(len(og), bool)
    closed_until = np.full(no, -np.inf)
    Cst = np.zeros(no); l1 = np.zeros(no); l0 = np.zeros(no)
    s = np.zeros(no)
    n_alarm = np.zeros(no, np.int64)
    alarm_days = {} if keep is not None else None
    closed_days = np.zeros(no, np.int64)
    for i in range(nd):
        d = st + i * DAY
        if i % 14 == 0:
            ck = ck_stats(C, inlane, d, B, pi)
            s = ck["s"]
            if cus is not None:
                p0 = (ck["x3"] + 0.5) / (ck["n"] + 1.0)
                p1 = np.minimum(cus["rho"] * p0, 0.99)
                l1 = np.log(p1 / p0); l0 = np.log((1 - p1) / (1 - p0))
        if cus is not None and i >= 4:
            q0, q1 = ds[i - 4], ds[i - 3]
            m = elig[q0:q1] & ~inlane[q0:q1]
            if m.any():
                ob = og[q0:q1][m]; y = C["f3"][q0:q1][m]
                z = np.where(y, l1[ob], l0[ob])
                al, touched, cfin = cusum_batch(ob, z, Cst, cus["h"])
                Cst[touched] = cfin
                if len(al):
                    closed_until[al] = d + CUSUM_CLOSE_DAYS * DAY
                    n_alarm[al] += 1
                    if keep is not None:
                        for o in al.tolist():
                            if o in keep:
                                alarm_days.setdefault(o, []).append(ac.day(d))
        closed = closed_until > d
        closed_days += closed
        p0_, p1_ = ds[i], ds[i + 1]
        if p1_ > p0_:
            po = og[p0_:p1_]
            sd = np.where(closed[po], 0.0, s[po])
            inlane[p0_:p1_] = elig[p0_:p1_] & (v[p0_:p1_] < sd)
    aud = inlane & (u < pi)
    return inlane, aud, {"n_alarms": n_alarm, "closed_days": closed_days, "alarm_days": alarm_days}


# =============================================================================================== X5(b)
def run_concurrent(C, ps, v, u, prior=CS_PRIOR, open_as_fail=True, B=B0, pi=PI0, keep=None):
    """Concurrent accounting. Cohorts = E10's 14-day periods. At each midnight d:
    control of cohort j = eligible non-lane PRs opened in j and more than 7 days before d (their 7-day outcome is due);
    outcome = failure label if closed before d, else 1 (still open: counted as a failure); UB_j = beta-binomial mixture
    upper CS on that control (n >= 50, else none). Spent = sum_j (due unaudited lane PRs of j) x UB_j (or r_hat if j has
    no UB) + (pending unaudited lane PRs, not yet due) x r_hat, r_hat = UB of the latest cohort that has one, else E10's
    first bound in force (U_t x R at the period start). Allowance = B/1000 x PRs opened since the period start.
    s(d) = clip((b V + slack) / ((1-pi) e V r_hat), 0, 0.5), V and e from the organisation's last 14 days."""
    og, no, elig = C["og"], C["no"], C["elig"]
    st, nd, ds = ps["start"], ps["nd"], ps["dstart"]
    a, b_ = ps["a"], ps["b"]
    J = int(np.ceil(nd / 14))
    b = B / 1000.0
    inlane = np.zeros(len(og), bool); aud = np.zeros(len(og), bool)
    ck0 = ck_stats(C, inlane, st, B, pi)
    first = ck0["U"] * ck0["R"]
    cr_p, cl_p, F_p = C["cr"][a:b_], C["cl"][a:b_], C["F"][a:b_]
    jj = ((cr_p - st) // STEP).astype(np.int64)
    icl = ((cl_p - st) // DAY).astype(np.int64) + 1
    H = nd + DUE_DAYS + 3
    evn = np.zeros((H, no, J)); evx = np.zeros((H, no, J)); evm = np.zeros((H, no, J))
    n_due = np.zeros((no, J)); x_due = np.zeros((no, J)); m_due = np.zeros((no, J))
    lane_cum = np.zeros(no)
    # daily volumes from 14 days before the start
    q0 = int(np.searchsorted(C["cr"], st - FORECAST_DAYS * DAY))
    dd = ((C["cr"][q0:b_] - (st - FORECAST_DAYS * DAY)) // DAY).astype(np.int64)
    cnt = np.bincount(dd * no + og[q0:b_], minlength=(nd + FORECAST_DAYS) * no).reshape(nd + FORECAST_DAYS, no).astype(float)
    cel = np.bincount(dd * no + og[q0:b_], weights=elig[q0:b_].astype(float), minlength=(nd + FORECAST_DAYS) * no).reshape(nd + FORECAST_DAYS, no)
    ccnt = np.vstack([np.zeros(no), np.cumsum(cnt, 0)]); ccel = np.vstack([np.zeros(no), np.cumsum(cel, 0)])
    Ncum = np.zeros(no)
    ar = np.arange(no)
    trace = {o: [] for o in keep} if keep else None

    def spent_now(i):
        valid = n_due >= NMIN
        UB = np.full((no, J), np.nan)
        if valid.any():
            UB[valid] = bbm_upper(x_due[valid], n_due[valid], prior)
        jcur = min(i // 14, J - 1)
        vv = valid[:, :jcur + 1]
        has = vv.any(1)
        last = jcur - np.argmax(vv[:, ::-1], axis=1)
        rhat = np.where(has, UB[ar, last], first)
        rate = np.where(valid, UB, rhat[:, None])
        sd = np.where(m_due > 0, m_due * np.nan_to_num(rate, nan=1.0), 0.0).sum(1)
        pend = lane_cum - m_due.sum(1)
        sp = sd + np.where(pend > 0, pend * np.nan_to_num(rhat, nan=1.0), 0.0)
        return sp, rhat

    for i in range(nd):
        n_due += evn[i]; x_due += evx[i]; m_due += evm[i]
        spent, rhat = spent_now(i)
        slack = b * Ncum - spent
        k = i + FORECAST_DAYS
        V = (ccnt[k] - ccnt[k - FORECAST_DAYS]) / FORECAST_DAYS
        E = np.divide(ccel[k] - ccel[k - FORECAST_DAYS], V * FORECAST_DAYS, out=np.zeros(no), where=V > 0)
        den = (1 - pi) * E * V * rhat
        okd = np.isfinite(den) & (den > 0)
        s = np.zeros(no)
        s[okd] = np.clip((b * V[okd] + slack[okd]) / den[okd], 0.0, S_MAX)
        if trace is not None:
            for o in keep:
                trace[o].append({"date": ac.day(st + i * DAY), "s": float(s[o]), "r_hat": None if not np.isfinite(rhat[o]) else float(rhat[o]),
                                 "spent_ub": float(spent[o]), "allowance": float(b * Ncum[o])})
        p0_, p1_ = ds[i], ds[i + 1]
        if p1_ > p0_:
            po = og[p0_:p1_]
            L = elig[p0_:p1_] & (v[p0_:p1_] < s[po])
            Au = L & (u[p0_:p1_] < pi)
            inlane[p0_:p1_] = L; aud[p0_:p1_] = Au
            k0, k1 = p0_ - a, p1_ - a
            jc = jj[k0:k1]; ic = icl[k0:k1]; fc = F_p[k0:k1]
            idue = i + DUE_DAYS + 1
            ctrl = elig[p0_:p1_] & ~L
            oc, jcc, fcc, icc = po[ctrl], jc[ctrl], fc[ctrl], ic[ctrl]
            np.add.at(evn[idue], (oc, jcc), 1.0)
            if open_as_fail:
                np.add.at(evx[idue], (oc, jcc), (fcc | (icc > idue)).astype(float))
                dec = ~fcc & (icc > idue) & (icc < H)
                np.add.at(evx, (icc[dec], oc[dec], jcc[dec]), -1.0)
            else:   # sensitivity: only failures of PRs closed before d count; open PRs count as non-failures
                np.add.at(evx[idue], (oc, jcc), (fcc & (icc <= idue)).astype(float))
                inc = fcc & (icc > idue) & (icc < H)
                np.add.at(evx, (icc[inc], oc[inc], jcc[inc]), 1.0)
            ul = L & ~Au
            np.add.at(evm[idue], (po[ul], jc[ul]), 1.0)
            lane_cum += np.bincount(po[ul], minlength=no)
        Ncum += cnt[i + FORECAST_DAYS]
    n_due += evn[nd]; x_due += evx[nd]; m_due += evm[nd]
    spent_end, _ = spent_now(nd - 1)
    # point estimate with final labels: unaudited lane x final control failure rate of the cohort
    Lp, Ap, Ep = inlane[a:b_], aud[a:b_], elig[a:b_]
    ogp = og[a:b_]
    key = ogp * J + jj
    m_tot = np.bincount(key[Lp & ~Ap], minlength=no * J).reshape(no, J)
    c_n = np.bincount(key[Ep & ~Lp], minlength=no * J).reshape(no, J)
    c_x = np.bincount(key[Ep & ~Lp & F_p], minlength=no * J).reshape(no, J)
    rate_f = np.divide(c_x, c_n, out=np.zeros((no, J)), where=c_n > 0)
    point = (m_tot * rate_f).sum(1)
    return inlane, aud, {"spent_ub_end": spent_end, "point_estimate": point, "trace": trace}


# =============================================================================================== X8
def fill(d, cap, n, x, bp, iters=60):
    """Largest lambda with ff_upper(min(lambda d, cap)) <= bp, per organisation (rows). Returns c."""
    no = d.shape[0]
    c = np.zeros_like(d)
    act = d.sum(1) > 0
    if not act.any():
        return c
    lam_max = np.where(d > 0, np.divide(cap, d, out=np.zeros_like(d), where=d > 0), 0.0).max(1)
    cm = np.minimum(lam_max[:, None] * d, cap)
    full = act & (ff_upper(cm, n, x) <= bp)
    c[full] = cm[full]
    bis = act & ~full
    if bis.any():
        dd, cc, nn, xx, bb = d[bis], cap[bis], n[bis], x[bis], bp[bis]
        lo = np.zeros(bis.sum()); hi = lam_max[bis]
        for _ in range(iters):
            mid = (lo + hi) / 2
            okm = ff_upper(np.minimum(mid[:, None] * dd, cc), nn, xx) <= bb
            lo = np.where(okm, mid, lo); hi = np.where(okm, hi, mid)
        c[bis] = np.minimum(lo[:, None] * dd, cc)
    return c


def _q_and_grad(m, V):
    """Gamma 95% quantile with mean m and variance V, and its partial derivatives in m and V."""
    a = m * m / V
    Gq = gammaincinv(a, FF_Q)
    eps = 1e-6
    dG = (gammaincinv(a * (1 + eps), FF_Q) - gammaincinv(a * (1 - eps), FF_Q)) / (2 * a * eps)
    Q = V / m * Gq
    return Q, -(V / (m * m)) * Gq + 2 * dG, Gq / m - (m / V) * dG


def solve_one(n, x, cap, bp, c0):
    """One organisation-checkpoint: maximize sum c subject to FF(c) <= bp, 0 <= c <= cap, written smoothly with the
    max weight as a variable W >= c_k / n_k (SLSQP; units of bp). Returns c (not yet made exactly feasible)."""
    from scipy.optimize import minimize
    K = len(n)
    a_ = x / n; q_ = x / (n * n)
    capn = cap / bp

    def parts(z):
        c, W = z[:K], z[K]
        m = (c * a_).sum() + W; V = (c * c * q_).sum() + W * W
        return c, W, m, V

    def con(z):
        c, W, m, V = parts(z)
        if m <= 0:
            return 1.0
        return 1.0 - _q_and_grad(m, V)[0]

    def con_jac(z):
        c, W, m, V = parts(z)
        if m <= 0:
            return np.zeros(K + 1)
        _, dm, dV = _q_and_grad(m, V)
        return -np.concatenate([dm * a_ + dV * 2 * c * q_, [dm + dV * 2 * W]])
    A = np.hstack([-np.eye(K), n[:, None]])          # W n_k - c_k >= 0
    z0 = np.concatenate([c0 / bp, [max((c0 / bp / n).max(), 1e-12)]])
    r = minimize(lambda z: -z[:K].sum(), z0, jac=lambda z: np.concatenate([-np.ones(K), [0.0]]), method="SLSQP",
                 bounds=[(0.0, cp_) for cp_ in capn] + [(0.0, None)],
                 constraints=[{"type": "ineq", "fun": con, "jac": con_jac}, {"type": "ineq", "fun": lambda z: A @ z, "jac": lambda z: A}],
                 options={"maxiter": 100, "ftol": 1e-10})
    return np.clip(r.x[:K], 0.0, capn) * bp


def alloc_joint(n, x, e, R, s_e11, B=B0, pi=PI0):
    """Shares per (organisation, stratum) maximizing coverage sum_k s_k e_k subject to (1-pi) R FF(sum_k s_k e_k f_k)
    <= B/1000, 0 <= s_k <= 0.5; organisation needs >= 50 control window PRs; strata with no window PR get no lane.
    Best of five exactly feasible candidates: proportional shares; E11's per-stratum greedy shares (rescaled); caps on
    the j lowest-rate strata (best j); and SLSQP on the smooth form (max weight as a variable) started from the better of
    the first two and from the third, each made exactly feasible by scaling along its direction."""
    org_ok = n.sum(1) >= NMIN
    valid = (n > 0) & (e > 0) & org_ok[:, None]
    cap = np.where(valid, S_MAX * e, 0.0)
    bp = (B / 1000.0) / ((1 - pi) * R)
    cands = [fill(np.where(valid, e, 0.0), cap, n, x, bp),
             fill(np.where(valid, s_e11 * e, 0.0), cap, n, x, bp)]
    Kn = cap.shape[1]
    c_sort = np.zeros_like(cap); c_sp = np.zeros_like(cap); c_ss = np.zeros_like(cap)
    for o in np.flatnonzero(valid.any(1)):
        k = np.flatnonzero(valid[o])
        # sorted start: caps filled on the j lowest-(x+1)/n strata, j = 1..K, each scaled to the exact bound; best kept
        od = k[np.argsort((x[o, k] + 1) / n[o, k], kind="stable")]
        D = np.zeros((len(od), Kn))
        for j in range(len(od)):
            D[j, od[:j + 1]] = cap[o, od[:j + 1]]
        r_ = len(od)
        Cs_ = fill(D, np.repeat(cap[o:o + 1], r_, 0), np.repeat(n[o:o + 1], r_, 0), np.repeat(x[o:o + 1], r_, 0), np.repeat(bp[o:o + 1], r_))
        c_sort[o] = Cs_[np.argmax(Cs_.sum(1))]
        if len(k) >= 2 and max(cands[0][o].sum(), cands[1][o].sum(), c_sort[o].sum()) < cap[o].sum() * (1 - 1e-9):
            for tgt, c0 in ((c_sp, cands[0][o] if cands[0][o].sum() >= cands[1][o].sum() else cands[1][o]), (c_ss, c_sort[o])):
                try:
                    d = np.zeros(Kn); d[k] = solve_one(n[o, k], x[o, k], cap[o, k], bp[o], c0[k])
                    tgt[o] = fill(d[None], cap[o:o + 1], n[o:o + 1], x[o:o + 1], bp[o:o + 1])[0]
                except Exception:
                    pass
    cands += [c_sort, c_sp, c_ss]
    tot = np.stack([cc.sum(1) for cc in cands], 1)
    best = np.argmax(tot, 1)
    c = np.stack(cands, 0)[best, np.arange(n.shape[0])]
    s = np.clip(np.divide(c, e, out=np.zeros_like(c), where=e > 0), 0.0, S_MAX)
    return s, best, {"n": n, "x": x, "e": e, "R": R, "bp": bp, "cap": cap, "valid": valid, "c": c}


def run_x8(C, ps, v, strat, K, mode="joint", inst=None):
    """Stratified randomized lane on a sub-stream with E11's window statistics (signal_lanes.alloc, unchanged) and
    either E11's allocation (mode 'e11', check only) or the joint Fay-Feuer allocation."""
    cr, og, elig = C["cr"], C["og"], C["elig"]
    st, en = ps["start"], ps["end"]
    inlane = np.zeros(len(cr), bool)
    b = B0 / 1000.0
    picks = np.zeros(5, np.int64)
    for t in range(int(st), int(en), STEP):
        p0, p1 = int(np.searchsorted(cr, t)), int(np.searchsorted(cr, min(t + STEP, en)))
        w0, w1 = int(np.searchsorted(cr, t - LAG - WINDOW)), int(np.searchsorted(cr, t - LAG))
        s_e11, rec = sl.alloc(t, C["D"], C["lab"], inlane, strat[w0:w1], K, b, PI0, True)
        if mode == "e11":
            s = s_e11
        else:
            s, best, info = alloc_joint(rec["n"], rec["x"], rec["e"], rec["R"], s_e11)
            ok = rec["n"].sum(1) >= NMIN
            picks += np.bincount(best[ok], minlength=5)
            if inst is not None:
                for o in np.flatnonzero(ok & info["valid"].any(1)):
                    inst.append({k_: (info[k_][o].copy() if np.ndim(info[k_]) else info[k_]) for k_ in ("n", "x", "e", "bp", "cap", "valid", "c")})
        inlane[p0:p1] |= elig[p0:p1] & (v[p0:p1] < s[og[p0:p1], strat[p0:p1]])
    return inlane, picks


def slsqp_check(inst, limit=150):
    """Optimality check of alloc_joint on real instances: SLSQP on the exact (non-smooth) bound from six starts."""
    from scipy.optimize import minimize
    gaps = []
    for z in inst[:limit]:
        n, x, cap, bp, valid, c0 = z["n"], z["x"], z["cap"], float(z["bp"]), z["valid"], z["c"]
        mine = c0.sum()
        if mine <= 0:
            continue
        idx = np.flatnonzero(valid)
        best = mine
        rg = np.random.default_rng(len(gaps))
        starts = [c0[idx], cap[idx] * 0.5 * (mine / max(cap[idx].sum(), 1e-12)), np.full(len(idx), mine / len(idx))] + \
            [rg.dirichlet(np.ones(len(idx))) * mine for _ in range(3)]
        for x0 in starts:
            def ub(cv):
                full = np.zeros_like(c0); full[idx] = np.clip(cv, 0, cap[idx])
                return float(ff_upper(full[None], n[None], x[None])[0])
            try:
                r = minimize(lambda cv: -cv.sum() / max(mine, 1e-12), np.clip(x0, 0, cap[idx]), method="SLSQP",
                             bounds=list(zip(np.zeros(len(idx)), cap[idx])),
                             constraints=[{"type": "ineq", "fun": lambda cv: (bp - ub(cv)) / bp}], options={"maxiter": 200, "ftol": 1e-12})
                cv = np.clip(r.x, 0, cap[idx])
                d = np.zeros_like(c0); d[idx] = cv
                cf = fill(d[None], cap[None], n[None], x[None], np.array([bp]))[0]   # make it exactly feasible
                best = max(best, cf.sum())
            except Exception:
                pass
        gaps.append((best - mine) / mine)
    g = np.array(gaps)
    return {"instances": int(len(g)), "median_relative_gap": float(np.median(g)) if len(g) else None,
            "p95_relative_gap": float(np.percentile(g, 95)) if len(g) else None, "max_relative_gap": float(g.max()) if len(g) else None,
            "share_gap_over_1pct": float(np.mean(g > 0.01)) if len(g) else None,
            "note": "gap = (best SLSQP coverage made exactly feasible - this module's coverage) / this module's coverage; >= 0"}


# =============================================================================================== measures
def summarize_design(clist, N, focal, onames_sub, B=B0, extra=None):
    per = [rl.aggregate(c, N, B, focal) for c in clist]
    agg = {k: rl.summarize([q[k] for q in per]) for k in per[0]}
    esc = np.array([c["esc"][focal] for c in clist], float)
    lane = np.array([c["lane"][focal] for c in clist], float)
    Nf = N[focal].astype(float)
    allowed = B * Nf / 1000.0
    mean_esc = esc.mean(0)
    pv = np.where(esc > 0, poisson.sf(esc - 1, allowed[None, :]), 1.0)
    over_exp = mean_esc > allowed
    orgs = {}
    for j, o in enumerate(focal):
        orgs[str(onames_sub[o])] = {"n_prs": int(Nf[j]), "coverage_median": float(np.median(lane[:, j] / Nf[j])),
                                    "coverage_p05": float(np.percentile(lane[:, j] / Nf[j], 5)), "coverage_p95": float(np.percentile(lane[:, j] / Nf[j], 95)),
                                    "mean_escapes": float(mean_esc[j]), "allowed_escapes": float(allowed[j]),
                                    "over_budget_in_expectation": bool(over_exp[j]),
                                    "share_draws_realized_over_B": float(np.mean(esc[:, j] > allowed[j])),
                                    "share_draws_significantly_over_B": float(np.mean(pv[:, j] < rl.ALPHA))}
    head = {"pooled_coverage": agg["pooled_coverage"], "median_org_coverage": agg["median_coverage"],
            "pooled_escapes_per_1000": agg["pooled_escapes_per_1000"],
            "n_over_budget_in_expectation": int(over_exp.sum()),
            "orgs_over_budget_in_expectation": [str(onames_sub[o]) for j, o in enumerate(focal) if over_exp[j]],
            "n_realized_over_B": agg["n_over_B"], "n_significantly_over_B": agg["n_significantly_over_B"],
            "n_orgs": int(len(focal)), "n_prs": int(Nf.sum())}
    out = {"headline": head, "focal_aggregates": agg, "organisations": orgs,
           "_per_draw_pooled_cov": [q["pooled_coverage"] for q in per], "_per_draw_median_cov": [q["median_coverage"] for q in per]}
    if extra:
        out.update(extra)
    return out


def ratio_med(a, b):
    r = [x / y if y else np.nan for x, y in zip(a, b)]
    r = np.array(r, float)
    return {"median_per_draw_ratio": float(np.nanmedian(r)), "p05": float(np.nanpercentile(r, 5)), "p95": float(np.nanpercentile(r, 95)),
            "primary": float(r[0])}


# =============================================================================================== main
IMPLEMENTATION_CHOICES = []
PRE_RUN_LOG = [
    "~2026-12-10 01:50 UTC: label-free design work in a scratch script: widths of the beta-binomial mixture bound for several "
    "priors at generic (x, n) values, and its simulated time-uniform miss rate under constant p (0.0-0.6% at alpha 0.05). The "
    "prior Beta(1, 19) and alpha 0.05 were fixed from this, before any E14 run. No PR outcome was read.",
    "~2026-12-10 01:58 UTC: profile run (--profile 2, seeds 1-2) stopped at a KeyError (test table organisations missing from the "
    "sub-stream); fixed (only dev's table set is needed).",
    "~2026-12-10 01:59 UTC: profile run (--profile 2). Printed: timings, reproduction checks (day-loop R-ALL = r_sim on dev; E12 G2 "
    "focal primary values 26 of 26; E11 sub-stream check True) and the CUSUM parameters chosen on dev from 2 draws (rho 5, h 3). No "
    "X5 or X8 measure was printed or opened.",
    "~2026-12-10 02:00-02:04 UTC: synthetic unit checks (scratch, random numbers, no PR data): cusum_batch equals a naive loop on 300 "
    "random batches; the joint-bound optimizer was compared with SLSQP on 120-200 random instances. The first optimizer (coordinate "
    "water-filling) left gaps of up to 4x because the bound's max-weight term makes coordinate moves stall; it was replaced, before "
    "any X8 run on PR data, by the best of five candidates including SLSQP on a smooth form (synthetic p95 gap 0.1%, max 1.3%).",
    "~2026-12-10 02:05 UTC: profile run (--profile 2) of the final code: timings and the same checks only. Then this full run.",
]
CHANGES_AFTER_TEST = [
    "2026-12-10 02:15 UTC, after the first full run (02:06-02:13 UTC) had written every number: three reporting-only fields were "
    "added: X8.placebo_gain_note (the placebo gained 5.9% on test instead of losing ~0%), X8.gains_net_of_placebo_pooled_coverage, "
    "and X5_readings.exceedance_context (no-drift and significance references for the exceedance share). No lane, draw, design, "
    "parameter, measure or reading rule changed. The second run's numbers were compared with the first run's JSON.",
]


def ic(s):
    IMPLEMENTATION_CHOICES.append(s)


def main():
    prof = int(sys.argv[sys.argv.index("--profile") + 1]) if "--profile" in sys.argv else None
    seeds = SEEDS[:prof] if prof else SEEDS
    plog = {"before_this_run": PRE_RUN_LOG, "started_at": now_utc(), "events": []}

    def ev(s):
        plog["events"].append(f"{now_utc()}: {s}")
        log(s)

    tprof = {}

    def tick(k, t_):
        tprof[k] = tprof.get(k, 0.0) + time.time() - t_

    res = {"study": "E14 part B (X5, X8)", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "live_bounds.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("live_bounds.py", "randomized_lanes.py", "network_radar.py", "signal_lanes.py",
                                                                    "autonomy_controller.py", "org_controller.py")},
           "data_md5": {p: md5(p) for p in ("data/cache/E/e4_features.parquet", "data/cache/E/clean_labels.parquet", "data/cache/E/e11_signals.parquet")},
           "inputs_md5": {f: md5(os.path.join(ac.OUT, f)) for f in ("randomized_lanes.json", "network_radar.json", "signal_lanes.json")},
           "status": "exploratory: both periods were used in earlier studies (E5-E13); X5 and X8 as pre-registered in E14_PREREG.md",
           "design_fixed": {
               "B": B0, "pi": PI0, "s_max": S_MAX, "n_min": NMIN, "probation_first_prs": rl.PROB_FIRST, "label": "fail", "seeds": [seeds[0], seeds[-1]],
               "lane_uniforms": "default_rng(1000 + s)", "audit_uniforms": "default_rng(s)",
               "X5a": {"grid": "14-day checkpoints anchored at 2026-01-01, extended back to the data start, last 2026-03-26 (cut at 2026-03-31)",
                       "bound": "E10's bound in force: exact one-sided 95% Clopper-Pearson on the eligible window PRs x E6b 'all' guard R",
                       "reading": "exceedance over 10% of organisation-periods: sell only 'expected <= B'"},
               "X5b": {"confidence_sequence": "beta-binomial mixture upper confidence sequence", "prior_beta": list(CS_PRIOR), "alpha_per_cohort": CS_ALPHA,
                       "reference": CS_REF, "sensitivity_prior_beta": list(CS_PRIOR_SENS), "due_days": DUE_DAYS, "forecast_days": FORECAST_DAYS,
                       "still_open_correction": "control PRs still open at d count as failures (conservative); sensitivity: count as non-failures"},
               "X5c": {"cusum": "Bernoulli log-likelihood-ratio CUSUM on the control's 3-day failures, p0 = (x3 + 0.5)/(n + 1) of the E10 window "
                                "control, p1 = min(rho p0, 0.99), alarm at C >= h, reset to 0, lane closed 14 days", "reference": CUSUM_REF,
                       "grid_rho": list(CUSUM_RHO), "grid_h": list(CUSUM_H),
                       "selection_rule": "dev only, organisations with >= 500 dev PRs (E10's dev table set), medians over 50 draws: among (rho, h) "
                                         "keeping >= 90% of R-ALL's pooled coverage on that set, the lowest pooled escapes per 1,000 (ties: higher "
                                         "coverage, then larger h, then smaller rho); if none keeps 90%, the highest coverage"},
               "X5_success": {"median_org_coverage_at_least": SUCC_MEDCOV, "over_in_expectation_at_most": SUCC_OVER_EXP,
                              "realized_over_at_most_median": SUCC_OVER_REAL, "period": "test (primary); dev reported"},
               "X8": {"bound": "Fay-Feuer gamma upper bound (one-sided 95%) on sum_k c_k x_k/n_k, c_k = s_k e_k, times E11's organisation guard R",
                      "reference": FF_REF, "constraint": "(1 - pi) x R x FF <= B/1000, 0 <= s_k <= 0.5, organisation window n >= 50",
                      "placebo": f"each PR assigned a random stratum with S3's shares over all closed PRs, default_rng({PLACEBO_SEED})",
                      "placebo_stop_if_loss_over": PLACEBO_MAX_LOSS, "reopen_if_gain_at_least_both_periods": X8_GAIN}}}

    # ---------------------------------------------------------------- data
    S, labs = ac.prepare()
    X = pd.read_parquet("data/cache/E/e4_features.parquet", columns=["id", "repo_url", "created_t", "closed_t"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    cr, cl = S["created"], S["closed"]
    assert np.array_equal(X.created_t.values.astype(np.int64), cr) and np.array_equal(X.closed_t.values.astype(np.int64), cl)
    owner = X.repo_url.str.split("/").str[-2].values
    og, onames = pd.factorize(owner); og = og.astype(np.int64); no = len(onames)
    rank = pd.Series(S["dep"]).groupby(S["dep"]).cumcount().values
    elig = rank >= rl.PROB_FIRST
    n = S["n"]
    F = labs["fail"]["fail"]; f7 = labs["fail"]["f7"]; f3 = F & ((cl - cr) <= CUSUM_K * DAY)
    G = {"cr": cr, "cl": cl, "og": og, "no": no, "elig": elig, "F": F, "f7": f7, "f3": f3}
    Dfull = {"created": cr, "closed": cl, "og": og, "no": no, "elig_prob": elig}
    sig = pd.read_parquet("data/cache/E/e11_signals.parquet")
    assert np.array_equal(sig.id.values, X.id.values)
    pl = sig.pre_lines.values
    s1 = np.where(~sig.pre_row.values, 3, np.where(pl <= 20, 0, np.where(pl <= 200, 1, 2))).astype(np.int64)
    s3 = sig.s3.values.astype(np.int64)
    s3_sh = np.bincount(s3, minlength=3) / n
    STRATA = {"S0": (np.zeros(n, np.int64), 1), "S1": (s1, 4), "S2": (sig.kind.values.astype(np.int64), 5), "S6": (s1 * 3 + s3, 12),
              "placebo": (np.random.default_rng(PLACEBO_SEED).choice(3, size=n, p=s3_sh).astype(np.int64), 3)}
    ev(f"data: {n} PRs, {no} owners; S3 shares {np.round(s3_sh, 4).tolist()}")

    E10 = json.load(open(os.path.join(ac.OUT, "randomized_lanes.json")))
    E12 = json.load(open(os.path.join(ac.OUT, "network_radar.json")))
    P = {}
    for pn, pp in PERIODS.items():
        st, en = pp["start"], pp["end"]
        a, b_ = int(np.searchsorted(cr, st)), int(np.searchsorted(cr, en))
        N = np.bincount(og[a:b_], minlength=no)
        active = np.flatnonzero(N > 0)
        edges = rl.band_edges(pp["qe_factor"])
        bands = {nm: active[(N[active] >= lo) & (N[active] < hi)] for nm, lo, hi in edges}
        focal = active[N[active] >= pp["focal_min"]]
        focal = focal[np.lexsort((onames[focal], -N[focal]))]
        tab = active[N[active] >= edges[2][1]]
        tab = tab[np.lexsort((onames[tab], -N[tab]))]
        P[pn] = {"start": st, "end": en, "ev": (a, b_), "N": N, "focal": focal, "tab": tab,
                 "groups": {"focal": focal, "all": active, **{f"volume {nm}": ix for nm, ix in bands.items()}}}
        assert [str(onames[o]) for o in focal] == E10["sets"][pn]["focal"]["owners"]
    res["sets"] = {pn: {"focal": [str(onames[o]) for o in p["focal"]], "n_focal_prs": int(p["N"][p["focal"]].sum()),
                        "cusum_dev_selection_orgs": [str(onames[o]) for o in p["tab"]] if pn == "dev" else None} for pn, p in P.items()}
    plog["data_loaded_at"] = now_utc()

    # ---------------------------------------------------------------- baseline: E10 R-ALL, exact
    t1 = time.time()
    base_full, TLs = {pn: [] for pn in P}, {pn: [] for pn in P}
    for s in seeds:
        v = np.random.default_rng(rl.LANE_OFFSET + s).random(n); u = np.random.default_rng(s).random(n)
        for pn, p in P.items():
            lane, tl = rl.r_sim(Dfull, labs["fail"], p["start"], p["end"], B0, PI0, "R-ALL", v, keep_tl=True)
            base_full[pn].append({"c": rl.counts(Dfull, labs["fail"], p["start"], p["end"], lane, (u < PI0) & lane, p["ev"]), "lane": lane})
            TLs[pn].append(tl)
    tick("baseline_r_sim", t1)
    mism, nchk, diffs = 0, 0, []
    if not prof:
        for pn, p in P.items():
            for gname, ix in p["groups"].items():
                ref = E10["aggregates"]["by_period"][pn]["primary"]["R-ALL"].get(gname)
                if ref is None or not len(ix):
                    continue
                per = [rl.aggregate(d_["c"], p["N"], B0, ix) for d_ in base_full[pn]]
                for meas, rv in ref.items():
                    mine = rl.summarize([q[meas] for q in per])
                    for q in ("primary", "median", "p05", "p95"):
                        nchk += 1
                        a_, b_ = mine[q], rv[q]
                        if not ((a_ is None and b_ is None) or (a_ is not None and b_ is not None and round(a_, 6) == b_)):
                            mism += 1; diffs.append([pn, gname, meas, q, a_, b_])
            c0 = base_full[pn][0]["c"]
            for o in p["tab"]:
                r8 = E10["organisations"][pn][str(onames[o])]["primary_draw"]["R-ALL"]
                for k_, kk in (("lane", "n_lane"), ("aud", "n_audits"), ("esc", "escapes")):
                    nchk += 1
                    if int(c0[k_][o]) != r8[kk]:
                        mism += 1; diffs.append([pn, str(onames[o]), kk, int(c0[k_][o]), r8[kk]])
    res["E10_baseline_reproduction"] = {"checks": nchk, "mismatches": mism, "exact": bool(mism == 0), "first_differences": diffs[:20],
                                        "scope": "every R-ALL aggregate of randomized_lanes.json (label fail, B 2.5; 8 groups x 13 measures x "
                                                 "primary/median/p05/p95, both periods) and the primary-draw lane, audit and escape counts of "
                                                 "E10's tabulated organisations"}
    ev(f"E10 baseline reproduction: checks {nchk}, mismatches {mism}")
    if mism:
        res["status"] = "STOPPED: E10's R-ALL was not reproduced"
        res["protocol_log"] = plog
        with open(OUTF, "w") as fh:
            fh.write(ac.dumps(ac.js(res)) + "\n")
        return

    # ---------------------------------------------------------------- sub-stream of every organisation needed
    need = np.unique(np.concatenate([P["test"]["focal"], P["dev"]["focal"], P["dev"]["tab"]]))
    Cs = build_sub(G, need)
    oname_sub = onames[Cs["full_og"]]
    PS = {pn: period_sub(Cs, pp) for pn, pp in PERIODS.items()}
    for pn in PS:
        ps = PS[pn]
        ps["N"] = np.bincount(Cs["og"][ps["a"]:ps["b"]], minlength=Cs["no"])
        ps["focal"] = np.array([Cs["sub_of"][int(o)] for o in P[pn]["focal"]])
        ps["tab"] = np.array([Cs["sub_of"][int(o)] for o in P[pn]["tab"] if int(o) in Cs["sub_of"]])
        assert np.array_equal(ps["N"][ps["focal"]], P[pn]["N"][P[pn]["focal"]])
    keep_sub = {Cs["sub_of"][int(np.flatnonzero(onames == nm)[0])]: nm for nm in FOCUS}
    ev(f"sub-stream: {len(Cs['idx'])} PRs of {Cs['no']} organisations")

    def uv(s):
        v = np.random.default_rng(rl.LANE_OFFSET + s).random(n); u = np.random.default_rng(s).random(n)
        return v[Cs["idx"]], u[Cs["idx"]]

    # ---------------------------------------------------------------- X5(c) dev selection FIRST (dev only)
    t1 = time.time()
    dev = PS["dev"]
    grid = [None] + [{"rho": r_, "h": h_} for r_ in CUSUM_RHO for h_ in CUSUM_H]
    dev_runs = {i: [] for i in range(len(grid))}
    day_loop_equal = True
    for s in seeds:
        vs, us = uv(s)
        for i, cus in enumerate(grid):
            lane, aud, info = run_rall(Cs, dev, vs, us, cus=cus)
            if cus is None:
                ref = base_full["dev"][s - seeds[0]]["lane"][Cs["idx"]]
                day_loop_equal &= bool(np.array_equal(lane, ref))
            dev_runs[i].append(counts_sub(Cs, dev, lane, aud))
    tick("cusum_dev", t1)
    assert day_loop_equal, "day-loop R-ALL differs from r_sim on dev"
    tabd = dev["tab"]
    sel_rows = []
    for i, cus in enumerate(grid):
        per = [rl.aggregate(c, dev["N"], B0, tabd) for c in dev_runs[i]]
        sel_rows.append({"rho": None if cus is None else cus["rho"], "h": None if cus is None else cus["h"],
                         "pooled_coverage_median": float(np.median([q["pooled_coverage"] for q in per])),
                         "pooled_escapes_per_1000_median": float(np.median([q["pooled_escapes_per_1000"] for q in per]))})
    base_cov = sel_rows[0]["pooled_coverage_median"]
    cand = [r_ for r_ in sel_rows[1:] if r_["pooled_coverage_median"] >= CUSUM_KEEP * base_cov]
    if cand:
        chosen = sorted(cand, key=lambda r_: (r_["pooled_escapes_per_1000_median"], -r_["pooled_coverage_median"], -r_["h"], r_["rho"]))[0]
    else:
        chosen = sorted(sel_rows[1:], key=lambda r_: -r_["pooled_coverage_median"])[0]
    CUS = {"rho": chosen["rho"], "h": chosen["h"]}
    res["X5c_cusum_dev_selection"] = {"set": f"dev organisations with >= 500 dev PRs ({len(tabd)})", "R_ALL_reference": sel_rows[0],
                                      "grid": sel_rows[1:], "chosen": CUS, "selected_at": now_utc(), "any_kept_90pct": bool(cand),
                                      "day_loop_R_ALL_equals_r_sim_on_dev_all_draws": day_loop_equal}
    ev(f"X5(c) CUSUM parameters chosen on dev only: rho {CUS['rho']}, h {CUS['h']} (no test-period number computed yet)")
    if not prof:
        interim = dict(res); interim["status"] = "INTERIM: CUSUM parameters selected on dev; no E14 test-period run yet"
        interim["protocol_log"] = plog
        with open(OUTF, "w") as fh:
            fh.write(ac.dumps(ac.js(interim)) + "\n")
        ev("interim JSON written with the dev selection, before any test-period run")

    # ---------------------------------------------------------------- X5(a) walk-forward
    t1 = time.time()
    focal_any = np.unique(np.concatenate([P["test"]["focal"], P["dev"]["focal"]]))
    Cf = {"cr": cr, "cl": cl, "og": og, "no": no, "elig": elig, "F": F, "f7": f7, "f3": f3}
    nolane = np.zeros(n, bool)
    j0 = -int((WF_ANCHOR - (cr.min() + LAG)) // STEP)
    ts = [WF_ANCHOR + j * STEP for j in range(j0, 7)]
    rows = []
    for t in ts:
        ck = ck_stats(Cf, nolane, t)
        te = min(t + STEP, ac.TEST_END)
        a_, b_ = int(np.searchsorted(cr, t)), int(np.searchsorted(cr, te))
        m = elig[a_:b_]
        nn = np.bincount(og[a_:b_][m], minlength=no); xn = np.bincount(og[a_:b_][m & F[a_:b_]], minlength=no)
        rows.append({"t": t, "U": ck["U"], "R": ck["R"], "n": ck["n"], "x": ck["x"], "nn": nn, "xn": xn})

    def wf(orgs, guarded=True):
        recs = []
        for o in orgs:
            started = False
            for r_ in rows:
                okw = np.isfinite(r_["U"][o])
                started |= okw
                if not started or not okw or r_["nn"][o] < 1:
                    continue
                bnd = r_["U"][o] * (r_["R"][o] if guarded else 1.0)
                nn_, xn_ = int(r_["nn"][o]), int(r_["xn"][o])
                ph = r_["x"][o] / r_["n"][o]
                recs.append((o, r_["t"], nn_, xn_, bnd, xn_ / nn_ > bnd, float(binom.sf(np.floor(bnd * nn_ + 1e-12), nn_, ph)),
                             float(binom.sf(xn_ - 1, nn_, min(bnd, 1.0))) < 0.05 if xn_ > 0 else False))
        return recs

    def wf_sum(recs):
        if not recs:
            return None
        ex = np.array([r_[5] for r_ in recs]); exp0 = np.array([r_[6] for r_ in recs]); sg = np.array([r_[7] for r_ in recs])
        nn_ = np.array([r_[2] for r_ in recs])
        k = int(ex.sum()); N_ = len(recs)
        out = {"org_periods": N_, "n_orgs": len({r_[0] for r_ in recs}), "exceedances": k, "share": k / N_,
               "binomial_reference_5pct": {"expected": 0.05 * N_, "p_value_at_least_observed": float(binom.sf(k - 1, N_, 0.05))},
               "no_drift_expected_share": float(exp0.mean()),
               "significant_exceedances": int(sg.sum()), "share_significant": float(sg.mean()),
               "by_next_period_size": {}}
        for lo, hi in ((1, 50), (50, 200), (200, 10 ** 9)):
            mm = (nn_ >= lo) & (nn_ < hi)
            if mm.any():
                out["by_next_period_size"][f"{lo}-{hi if hi < 10 ** 9 else 'inf'}"] = {
                    "org_periods": int(mm.sum()), "share": float(ex[mm].mean()), "no_drift_expected_share": float(exp0[mm].mean()),
                    "share_significant": float(sg[mm].mean())}
        return out

    rec_f = wf(focal_any)
    wfa = {"primary_focal_guarded_bound": wf_sum(rec_f),
           "focal_unguarded_CP_bound": wf_sum(wf(focal_any, guarded=False)),
           "all_orgs_guarded_bound": wf_sum(wf(np.arange(no))),
           "grid": {"first": ac.day(ts[0]), "last": ac.day(ts[-1]), "n_checkpoints": len(ts)},
           "focal_orgs": [str(onames[o]) for o in focal_any]}
    by_q = {}
    for r_ in rec_f:
        q = pd.Timestamp(int(r_[1]), unit="s").to_period("Q").strftime("%YQ%q")
        by_q.setdefault(q, []).append(r_[5])
    wfa["primary_by_quarter"] = {q: {"org_periods": len(x_), "share": float(np.mean(x_))} for q, x_ in sorted(by_q.items())}
    exc_list = [{"owner": str(onames[r_[0]]), "period_start": ac.day(r_[1]), "n_next": r_[2], "x_next": r_[3], "rate": r_[3] / r_[2], "bound": float(r_[4]),
                 "significant": bool(r_[7])} for r_ in rec_f if r_[5] and r_[1] >= TS("2025-08-01")]
    wfa["exceedances_from_2025_08_focal"] = sorted(exc_list, key=lambda d_: (d_["owner"], d_["period_start"]))
    # in-run: E10's own bound in force, both periods, all draws
    inrun = {}
    for pn, p in P.items():
        tot = ex_ = sg_ = 0
        for s_i, tl in enumerate(TLs[pn]):
            lane = base_full[pn][s_i]["lane"]
            for c in tl:
                t = c["t"]; te = min(t + STEP, p["end"])
                a_, b_ = int(np.searchsorted(cr, t)), int(np.searchsorted(cr, te))
                m = elig[a_:b_] & ~lane[a_:b_]
                nn = np.bincount(og[a_:b_][m], minlength=no); xn = np.bincount(og[a_:b_][m & F[a_:b_]], minlength=no)
                U = c["groups"][0]["U"]
                for o in p["focal"]:
                    if np.isfinite(U[o]) and nn[o] > 0:
                        bnd = U[o] * c["R"][o]; tot += 1
                        e_ = xn[o] / nn[o] > bnd; ex_ += e_
                        sg_ += bool(xn[o] > 0 and binom.sf(xn[o] - 1, nn[o], min(bnd, 1.0)) < 0.05)
        inrun[pn] = {"org_period_draws": tot, "share_exceeding": ex_ / tot if tot else None, "share_significant": sg_ / tot if tot else None}
    wfa["secondary_E10_in_run_bounds_focal_50_draws"] = inrun
    sh = wfa["primary_focal_guarded_bound"]["share"]
    wfa["reading"] = {"share": sh, "threshold": EXCEED_READ, "fires": bool(sh > EXCEED_READ),
                      "text": ("Exceedance is over 10% of organisation-periods: sell only 'expected <= B'." if sh > EXCEED_READ
                               else "Exceedance is at or under 10% of organisation-periods.")}
    res["X5a_walk_forward"] = wfa
    tick("walk_forward", t1)
    ev(f"X5(a) done")

    # ---------------------------------------------------------------- designs over 50 draws on the sub-stream
    DES = {k: {pn: [] for pn in PS} for k in ("E10_R-ALL", "X5b_concurrent_CS", "X5b_sens_uniform_prior", "X5b_sens_open_as_nonfailure",
                                               "X5c_CUSUM", "X5d_G2", "X8_S0-FF", "X8_placebo")}
    EXTRA = {pn: {"spent_ub_end": [], "point": [], "alarms": [], "closed_days": []} for pn in PS}
    TRACE, ALARMS = {}, {}
    inst = []
    picks = {pn: {} for pn in PS}
    g2_ctx = {"cr": Cs["cr"], "cl": Cs["cl"], "og": Cs["og"], "no": Cs["no"], "elig": Cs["elig"], "idx": None}
    g2_L = {"fail": Cs["F"], "fk": {3: Cs["f3"], 7: Cs["f7"]}}
    e11_check = {}
    for s in seeds:
        vs, us = uv(s)
        for pn, ps in PS.items():
            prim = s == seeds[0]
            t1 = time.time()
            lane0 = base_full[pn][s - seeds[0]]["lane"][Cs["idx"]]
            DES["E10_R-ALL"][pn].append(counts_sub(Cs, ps, lane0, lane0 & (us < PI0)))
            lane, aud, info = run_concurrent(Cs, ps, vs, us, keep=list(keep_sub) if prim and pn == "test" else None)
            DES["X5b_concurrent_CS"][pn].append(counts_sub(Cs, ps, lane, aud))
            EXTRA[pn]["spent_ub_end"].append(info["spent_ub_end"]); EXTRA[pn]["point"].append(info["point_estimate"])
            if info["trace"]:
                TRACE = {keep_sub[o]: tr_ for o, tr_ in info["trace"].items()}
            lane, aud, _ = run_concurrent(Cs, ps, vs, us, prior=CS_PRIOR_SENS)
            DES["X5b_sens_uniform_prior"][pn].append(counts_sub(Cs, ps, lane, aud))
            lane, aud, _ = run_concurrent(Cs, ps, vs, us, open_as_fail=False)
            DES["X5b_sens_open_as_nonfailure"][pn].append(counts_sub(Cs, ps, lane, aud))
            tick("X5b", t1); t1 = time.time()
            lane, aud, info = run_rall(Cs, ps, vs, us, cus=CUS, keep=set(keep_sub) if prim else None)
            DES["X5c_CUSUM"][pn].append(counts_sub(Cs, ps, lane, aud))
            EXTRA[pn]["alarms"].append(info["n_alarms"]); EXTRA[pn]["closed_days"].append(info["closed_days"])
            if prim and pn == "test":
                ALARMS = {keep_sub[o]: d_ for o, d_ in (info["alarm_days"] or {}).items()}
            tick("X5c", t1); t1 = time.time()
            r = nr.sim(g2_ctx, g2_L, ps["start"], ps["end"], vs, 3, K=G_K, upd="daily")
            DES["X5d_G2"][pn].append(counts_sub(Cs, ps, r["lane"], r["lane"] & (us < PI0)))
            tick("X5d", t1); t1 = time.time()
            if prim and pn == "test":   # E11 machinery on the sub-stream equals signal_lanes.strat_sim on the full stream
                for sn in ("S1", "S6"):
                    stf, K = STRATA[sn]
                    l_sub, _ = run_x8(Cs, ps, vs, stf[Cs["idx"]], K, mode="e11")
                    l_full, _ = sl.strat_sim(Dfull, labs["fail"], ps["start"], ps["end"], B0, PI0, np.random.default_rng(rl.LANE_OFFSET + s).random(n), stf, K)
                    e11_check[sn] = bool(np.array_equal(l_sub[ps["a"]:ps["b"]], l_full[Cs["idx"]][ps["a"]:ps["b"]]))
            for dn, sn in (("X8_S0-FF", "S0"), ("X8_placebo", "placebo")):
                stf, K = STRATA[sn]
                lane, pk = run_x8(Cs, ps, vs, stf[Cs["idx"]], K)
                DES[dn][pn].append(counts_sub(Cs, ps, lane, lane & (us < PI0)))
                picks[pn][dn] = picks[pn].get(dn, 0) + pk
            tick("X8_placebo_S0FF", t1)
        if s in (seeds[0], seeds[-1]) or s % 10 == 0:
            log(f"seed {s} ({', '.join(f'{k} {x:.0f}s' for k, x in tprof.items())})")
    plog["draws_X5_and_placebo_finished_at"] = now_utc()
    assert all(e11_check.values()), e11_check

    # ---- E12 G2 reproduction
    g2m, g2n = 0, 0
    for pn, ps in PS.items():
        ref = E12["part_B"]["aggregates"]["main"]["fail"][pn]["G2"]["focal"]
        per = [rl.aggregate(c, ps["N"], B0, ps["focal"]) for c in DES["X5d_G2"][pn]]
        for meas, rv in ref.items():
            mine = rl.summarize([q[meas] for q in per])
            for q in ("primary", "median", "p05", "p95"):
                if prof and q != "primary":
                    continue
                g2n += 1
                if not ((mine[q] is None and rv[q] is None) or (mine[q] is not None and rv[q] is not None and round(mine[q], 6) == rv[q])):
                    g2m += 1
    ev(f"E12 G2 focal aggregates reproduced: {g2n - g2m} of {g2n}; E11 sub-stream check {e11_check}")
    if prof:
        log("profile only; seconds:", {k: round(x, 1) for k, x in tprof.items()}, "nothing written")
        return

    # ---------------------------------------------------------------- X8 placebo check, then S1, S2, S6
    SUM = {}
    for dn in DES:
        SUM[dn] = {pn: summarize_design(DES[dn][pn], PS[pn]["N"], PS[pn]["focal"], oname_sub) for pn in PS}
    ploss = {pn: 1.0 - ratio_med(SUM["X8_placebo"][pn]["_per_draw_pooled_cov"], SUM["E10_R-ALL"][pn]["_per_draw_pooled_cov"])["median_per_draw_ratio"]
             for pn in PS}
    s0ff = {pn: 1.0 - ratio_med(SUM["X8_S0-FF"][pn]["_per_draw_pooled_cov"], SUM["E10_R-ALL"][pn]["_per_draw_pooled_cov"])["median_per_draw_ratio"]
            for pn in PS}
    stop = any(x_ > PLACEBO_MAX_LOSS for x_ in ploss.values())
    pl_gain_note = ("The placebo does not lose; it gains " + ", ".join(f"{pn} {-x_:.1%}" for pn, x_ in ploss.items()) +
                    " over S0. The stop rule (loss > 2%) does not fire, but a gain from a random split means the optimizer "
                    "partly spends the budget on strata whose window rates are low by chance: the shares are chosen after seeing the "
                    "window counts, and a fixed-weight bound does not account for that selection. Signal gains should be read "
                    "against the placebo's (reporting only, added after the first full run).") if min(ploss.values()) < -0.005 else None
    ev(f"X8 placebo loss vs S0: {ploss}; stop = {stop}")
    x8 = {"placebo_check": {"loss_vs_S0_median_per_draw": ploss, "threshold": PLACEBO_MAX_LOSS, "stopped": stop,
                            "S0_FF_loss_vs_S0": s0ff,
                            "note": "S0 = E10's R-ALL (Clopper-Pearson). S0-FF = one stratum under the Fay-Feuer machinery (Poisson-gamma), "
                                    "the part of any loss due to the bound family rather than to splitting."},
          "placebo_gain_note": pl_gain_note,
          "candidate_picks": {pn: {dn: {k_: int(v_[i_]) for i_, k_ in enumerate(("proportional", "E11_rescaled", "sorted_caps", "SLSQP_from_best_of_first_two", "SLSQP_from_sorted_caps"))} for dn, v_ in d_.items()}
                              for pn, d_ in picks.items()}}
    if not stop:
        for sn in X8_SIGNALS:
            DES[f"X8_{sn}"] = {pn: [] for pn in PS}
        t1 = time.time()
        for s in seeds:
            vs, us = uv(s)
            for pn, ps in PS.items():
                for sn in X8_SIGNALS:
                    stf, K = STRATA[sn]
                    lane, pk = run_x8(Cs, ps, vs, stf[Cs["idx"]], K, inst=inst if (s == seeds[0] and pn == "test" and sn == "S6") else None)
                    DES[f"X8_{sn}"][pn].append(counts_sub(Cs, ps, lane, lane & (us < PI0)))
                    x8["candidate_picks"][pn][f"X8_{sn}"] = {k_: x8["candidate_picks"][pn].get(f"X8_{sn}", {}).get(k_, 0) + int(pk[i_])
                                                             for i_, k_ in enumerate(("proportional", "E11_rescaled", "sorted_caps", "SLSQP_from_best_of_first_two", "SLSQP_from_sorted_caps"))}
            if s % 10 == 0:
                log(f"X8 seed {s} ({time.time() - t1:.0f}s)")
        tick("X8_signals", t1)
        for sn in X8_SIGNALS:
            SUM[f"X8_{sn}"] = {pn: summarize_design(DES[f"X8_{sn}"][pn], PS[pn]["N"], PS[pn]["focal"], oname_sub) for pn in PS}
        gains = {}
        for sn in X8_SIGNALS:
            gains[sn] = {pn: {"pooled_coverage_vs_S0": ratio_med(SUM[f"X8_{sn}"][pn]["_per_draw_pooled_cov"], SUM["E10_R-ALL"][pn]["_per_draw_pooled_cov"]),
                              "median_org_coverage_vs_S0": ratio_med(SUM[f"X8_{sn}"][pn]["_per_draw_median_cov"], SUM["E10_R-ALL"][pn]["_per_draw_median_cov"])}
                         for pn in PS}
        gains_net = {sn: {pn: ratio_med(SUM[f"X8_{sn}"][pn]["_per_draw_pooled_cov"], SUM["X8_placebo"][pn]["_per_draw_pooled_cov"])["median_per_draw_ratio"]
                          for pn in PS} for sn in X8_SIGNALS}
        x8["gains_net_of_placebo_pooled_coverage"] = {"note": "median per-draw ratio of the signal's pooled focal coverage to the random-split "
                                                              "placebo's (reporting only, added after the first full run; no reading uses it)",
                                                      **gains_net}
        meets = {sn: all(gains[sn][pn]["pooled_coverage_vs_S0"]["median_per_draw_ratio"] >= 1 + X8_GAIN for pn in PS) for sn in X8_SIGNALS}
        x8["gains"] = gains
        x8["reading"] = {"meets_plus_25pct_both_periods": meets,
                         "text": ("+25% coverage over S0 in both periods for " + ", ".join(k for k, m_ in meets.items() if m_) + ": stratification reopens."
                                  if any(meets.values()) else "No signal gains +25% over S0 in both periods: E11's null stands.")}
        t1 = time.time()
        x8["optimizer_check_SLSQP"] = slsqp_check(inst)
        tick("slsqp_check", t1)
    else:
        x8["reading"] = {"text": "The random-split placebo loses more than 2% against S0: the joint bound is mis-specified; X8 stopped."}
    res["X8"] = x8
    plog["X8_finished_at"] = now_utc()

    # ---------------------------------------------------------------- X5 extras and readings
    for pn, ps in PS.items():
        f = ps["focal"]
        esc = np.array([c["esc"][f] for c in DES["X5b_concurrent_CS"][pn]], float)
        ub = np.array([x_[f] for x_ in EXTRA[pn]["spent_ub_end"]]); pt = np.array([x_[f] for x_ in EXTRA[pn]["point"]])
        SUM["X5b_concurrent_CS"][pn]["estimated_vs_realized"] = {
            "pooled_realized_escapes_mean": float(esc.sum(1).mean()), "pooled_point_estimate_mean": float(pt.sum(1).mean()),
            "pooled_upper_bound_at_end_mean": float(ub.sum(1).mean()),
            "share_org_draws_realized_le_upper_bound": float(np.mean(esc <= ub + 1e-9)),
            "note": "point estimate = unaudited lane PRs x final control failure rate of their cohort; upper bound = the controller's own "
                    "spent-escape bound at the period end (labels visible then; still-open PRs counted as failures)"}
        al = np.array([x_[f] for x_ in EXTRA[pn]["alarms"]]); cd = np.array([x_[f] for x_ in EXTRA[pn]["closed_days"]])
        SUM["X5c_CUSUM"][pn]["alarms"] = {"mean_alarms_per_org": float(al.mean()), "share_org_days_closed": float(cd.sum() / (len(f) * ps["nd"] * len(seeds))),
                                          "per_org_mean_alarms": {str(oname_sub[o]): float(al[:, j].mean()) for j, o in enumerate(f)}}
    res["X5c_CUSUM_primary_draw_alarm_days"] = ALARMS
    res["X5b_primary_draw_daily_trace"] = TRACE

    designs_x5 = ["X5b_concurrent_CS", "X5c_CUSUM", "X5d_G2"]
    readings = {}
    for dn in designs_x5:
        h = SUM[dn]["test"]["headline"]
        mc = h["median_org_coverage"]["median"]; pc = h["pooled_coverage"]["median"]
        ok = (mc >= SUCC_MEDCOV) and (h["n_over_budget_in_expectation"] <= SUCC_OVER_EXP) and (h["n_realized_over_B"]["median"] <= SUCC_OVER_REAL)
        readings[dn] = {"median_org_coverage_median": mc, "pooled_coverage_median": pc, "over_in_expectation": h["n_over_budget_in_expectation"],
                        "realized_over_median": h["n_realized_over_B"]["median"], "success": bool(ok),
                        "success_literal_pooled_reading": bool(pc >= SUCC_MEDCOV and h["n_over_budget_in_expectation"] <= SUCC_OVER_EXP
                                                               and h["n_realized_over_B"]["median"] <= SUCC_OVER_REAL),
                        "both_drift_orgs_within_budget_in_expectation": bool(all(not SUM[dn]["test"]["organisations"][nm]["over_budget_in_expectation"] for nm in FOCUS))}
    k6 = not any(readings[dn]["both_drift_orgs_within_budget_in_expectation"] for dn in designs_x5)
    res["X5_readings"] = {"period": "test", "by_design": readings,
                          "success_rule": "median organisation coverage >= 4.4% (E10 3.49% + 25%), <= 2 over budget in expectation, <= 6 realized over (median over draws); "
                                          "the pre-registration's 'median pooled focal coverage' is also evaluated literally",
                          "exceedance_reading": wfa["reading"]["text"],
                          "exceedance_context": (f"Under no drift (next-period failures binomial at the window's rate) the expected raw exceedance "
                                                 f"share is {wfa['primary_focal_guarded_bound']['no_drift_expected_share']:.1%}, not 5%, because a "
                                                 f"14-day realized rate is noisy; the share significantly above the bound (one-sided binomial "
                                                 f"p < 0.05) is {wfa['primary_focal_guarded_bound']['share_significant']:.1%} against 5% "
                                                 f"(reporting only, added after the first full run)."),
                          "K6_fires": bool(k6),
                          "K6_text": ("K6 fires: no design brings nodetool-ai and vm0-ai within budget in expectation; shadow mode and approver rates only."
                                      if k6 else "K6 does not fire: at least one design brings both nodetool-ai and vm0-ai within budget in expectation.")}
    for dn in SUM:
        for pn in SUM[dn]:
            SUM[dn][pn].pop("_per_draw_pooled_cov", None); SUM[dn][pn].pop("_per_draw_median_cov", None)
    res["designs"] = SUM
    res["drift_cases"] = {nm: {dn: {pn: SUM[dn][pn]["organisations"].get(nm) for pn in PS} for dn in SUM} for nm in FOCUS}
    res["E12_G2_reproduction"] = {"checks": g2n, "mismatches": g2m, "scope": "E12 G2 focal aggregates, all measures, primary/median/p05/p95, both periods"}
    res["E11_substream_check"] = {"strat_sim_equals_substream_e11_mode_seed1_test": e11_check}
    res["bound_reference_table"] = {f"n{n_}_x{x_}": {"CP": float(cp_vec(np.array([x_]), np.array([n_]), CP_D)[0]),
                                                     "BBM_primary": float(bbm_upper(np.array([x_]), np.array([n_]))[0]),
                                                     "BBM_uniform": float(bbm_upper(np.array([x_]), np.array([n_]), CS_PRIOR_SENS)[0])}
                                    for n_, x_ in ((100, 5), (300, 15), (1000, 50), (300, 45))}

    # ---------------------------------------------------------------- choices, log, write
    ic("Data, owners, probation, periods, focal sets, checkpoints, window, U_t, R, e_t, audits and lane uniforms are E10's "
       "(randomized_lanes.py). Label fail, B = 2.5, pi = 10%, 50 draws (seeds 1-50), seed 1 = primary.")
    ic("Every design except the baseline runs on a sub-stream holding all PRs (all history) of the organisations it is measured on "
       "(test focal, dev focal and dev's >= 500-PR organisations). Each organisation's lane depends only on its own PRs, so this equals "
       "the full-stream run; checked: the day-loop R-ALL equals randomized_lanes.r_sim on every dev draw, E11's machinery on the "
       "sub-stream equals signal_lanes.strat_sim (S1, S6, seed 1, test), and G2 reproduces E12's focal aggregates.")
    ic("Measures per design (focal organisations): pooled and median coverage, pooled escapes per 1,000 (primary, median, 5-95% over "
       "draws); over budget in expectation = mean escapes over 50 draws > B x N / 1000; realized over = median over draws of the number "
       "with escapes > B N / 1000; significantly over = median number with one-sided Poisson p < 0.05.")
    ic("X5(a): a single 14-day grid anchored at 2026-01-01 and extended back to the data start (not E10's dev grid). Lane-free history: "
       "every eligible PR is reviewed, so U_t x R_t is E10's formula on the full reviewed population. An organisation enters at its first "
       "checkpoint with >= 50 window PRs; later checkpoints with < 50 or with no eligible PR in [t, t+14d) are skipped. Realized rate = final "
       "failure labels of eligible PRs opened in [t, min(t+14d, 2026-04-01)). Focal = test focal union dev focal. Because a realized rate "
       "over a short period is noisy, two references are added: the no-drift expected share (binomial with the window's rate) and the share "
       "significantly above the bound (one-sided exact binomial p < 0.05). Secondary: E10's in-run bounds (lanes of each draw).")
    ic("X5(b): cohorts are E10's 14-day periods. A PR's 7-day outcome is due at the first midnight more than 7 days after it opened. The "
       "confidence sequence for a cohort uses its due control PRs (eligible, not in the lane, audited lane PRs excluded) in opening order, "
       "a prefix of that sequence; still-open PRs count as failures, so the bound is monotone above the bound on true labels and stays "
       "time-uniformly valid under within-cohort exchangeability. One CS per cohort at alpha 0.05 (no correction across cohorts).")
    ic("X5(b): r_hat (the rate for pending lane PRs, for due lane PRs of a cohort without a bound, and for the next day's share) is the "
       "bound of the latest cohort with >= 50 due control PRs; before any, E10's bound in force at the period start (U x R, n >= 50); "
       "otherwise no lane. No drift guard is used. Budget carries forward within the evaluation period (dev: five months). V = mean daily "
       "PRs and e = eligible share over the organisation's last 14 days; s = 0 if V = 0.")
    ic("X5(b) sensitivities (no reading): a uniform mixture prior Beta(1, 1); still-open control PRs counted as non-failures "
       "(anti-conservative).")
    ic("X5(c): the CUSUM starts at 0 at the period start and reads control PRs opened from the start, each at the first midnight more than "
       "3 days after it opened (3-day failure = fail and closed within 3 days), in opening order. p0 is updated at each checkpoint from the "
       "E10 window control. An alarm closes the lane for PRs opened in the next 14 days; the CUSUM keeps running and resets at each alarm. "
       "E10's sizing (U_t x R) is unchanged.")
    ic("X5 success is read on the test period with 'median coverage' as the median organisation's coverage (the statistician's +25% on "
       "E10's 3.49%); the literal 'median pooled focal coverage' reading is also reported. K6 is evaluated over X5(b), (c) and (d).")
    ic("X8: E11's window statistics per stratum (signal_lanes.alloc, unchanged: eligible non-lane window PRs per stratum, e_k over the "
       "organisation's window PRs closed before t, the organisation's guard R). One joint Fay-Feuer bound replaces the per-stratum bounds; "
       "the per-stratum n >= 50 rule is replaced by the organisation-level n >= 50 (sum over strata); strata with no window PR get no lane. "
       "The cap 0.5 applies per stratum.")
    ic("X8 optimizer: best of five exactly feasible candidates per organisation-checkpoint (proportional shares; E11's greedy shares "
       "rescaled; caps on the j lowest-(x+1)/n strata, best j; SLSQP on the smooth form with the max weight as a variable W >= c_k/n_k, "
       "started from the better of the first two and from the third; every candidate scaled along its direction to the exact bound). The "
       "bound is not jointly convex, so this is a numerical optimum. Feasibility is exact; optimality is checked against a different formulation "
       "(the exact non-smooth bound, SLSQP from six starts, three random) on seed-1 test S6 instances.")
    ic("X8 placebo: one fixed random stratum per PR (default_rng(14008)) with S3's shares over all closed PRs; its loss is the median over "
       "draws of 1 - placebo pooled focal coverage / S0 pooled focal coverage, S0 = E10's R-ALL. The check is run before S1, S2, S6; "
       "a loss over 2% in either period stops X8.")
    ic("X8 reading: +25% = median over draws of the per-draw ratio of pooled focal coverage to S0's, >= 1.25 in both periods.")
    res["implementation_choices"] = IMPLEMENTATION_CHOICES
    res["changes_after_test"] = CHANGES_AFTER_TEST
    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1),
                      "section_seconds": {k: round(x, 1) for k, x in tprof.items()}}
    with open(OUTF, "w") as fh:
        fh.write(ac.dumps(ac.js(res)) + "\n")
    ev(f"wrote {OUTF}")


if __name__ == "__main__":
    main()
