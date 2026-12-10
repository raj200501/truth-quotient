"""E12. Does a network see an agent's regression before one organisation does? (pre-registered: E12_PREREG.md)

E10 (`randomized_lanes.py`) gives each organisation a random fast lane sized from its still-reviewed PRs. Its realized
misses were mostly drift that its own 7-day guard did not catch. E12 asks whether a vendor that sees every
organisation's PRs from the same agent product (the "network") detects a regression earlier than one organisation.
  Signals at day d (only PRs opened before d - k; labels only of PRs closed before d):
    R_L(k)    own organisation's non-lane PRs; recent [d-14d-k, d-k); baseline = k-day failure rate of non-lane PRs
              opened [t-70d, t-14d) and closed before t (t = latest checkpoint); R = (x + K) / (n p + K), K = 5.
    R_N(k,a)  the same for product a over every OTHER organisation's PRs (lane or not); focal organisation left out.
    R_G(k)    as R_N, all products pooled.        R_P(k,a)  R_N evaluated at d - 56 days (placebo, eight weeks stale).
  Part A: Poisson GLM, offset log(n_next p_base), cluster-robust by organisation; (org, 14-day period) units.
  Part B: E10's R-ALL re-run per PR, per product, daily, with guard factor G0..G7, 50 draws per period.
Run from the repo root: nice -n 10 python research/studies/E_agent_prs_in_the_wild/network_radar.py [--profile N]
Output: results/network_radar.json
"""
import sys
sys.dont_write_bytecode = True
import hashlib, json, os, time, warnings  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import poisson  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import randomized_lanes as rl  # noqa: E402  (E10 module, used read-only; imports E8 and E6b)
ac = rl.ac                       # E6b module (autonomy_controller), read-only
from autonomy_controller import DAY, STEP, WINDOW, LAG, G_K, TS, cp_vec  # noqa: E402

OUTF = os.path.join(ac.OUT, "network_radar.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E12_PREREG.md"
B0, PI0 = rl.B0, rl.PI0
S_MAX, NMIN_WIN, CP_D = rl.S_MAX, rl.NMIN_WIN, rl.CP_D
SEEDS = rl.SEEDS
PERIODS = rl.PERIODS
PLACEBO = 56 * DAY
DROP_SHARE, DROP_SEED = 0.064, 12012
TRIM_END = TS("2026-03-17")
BIG = np.int64(1) << 31
TR_MIN_LOSS = 0.005
A_NMIN_BASE, A_NMIN_NEXT = 50, 10
VARIANTS = {
    "G0": {"kL": 7, "net": None, "upd": "checkpoint", "purpose": "E10's R_L(7) at t, held for 14 days (must reproduce E10 R-ALL)"},
    "G1": {"kL": 7, "net": None, "upd": "daily", "purpose": "local guard, daily"},
    "G2": {"kL": 3, "net": None, "upd": "daily", "purpose": "faster local guard"},
    "G3": {"kL": 7, "net": ("N", 7), "upd": "daily", "purpose": "network guard"},
    "G4": {"kL": 3, "net": ("N", 3), "upd": "daily", "purpose": "faster network guard"},
    "G5": {"kL": 3, "net": ("P", 3), "upd": "daily", "purpose": "placebo: stale network signal (d - 56 days)"},
    "G6": {"kL": 3, "net": None, "upd": "daily", "purpose": "G2's factor x constant c (coverage-matched to G4)"},
    "G7": {"kL": 3, "net": ("G", 3), "upd": "daily", "purpose": "global network (secondary)"},
}
VN = list(VARIANTS)
T0 = time.time(); C0 = time.process_time()
warnings.filterwarnings("ignore", category=RuntimeWarning)


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


md5 = rl.md5


# ------------------------------------------------------------------------------------------------------- signals
def range_counts(gk, cr, f, keep, qk, lo, hi):
    """Counts (n, x) of kept PRs with group key gk and created in [lo, hi), per query (qk, lo, hi). x sums f."""
    m = keep
    key = gk[m].astype(np.int64) * BIG + cr[m]
    o = np.argsort(key, kind="stable"); key = key[o]
    cf = np.concatenate([[0], np.cumsum(f[m][o].astype(np.int64))])
    qk = np.asarray(qk, np.int64)
    a = np.searchsorted(key, qk * BIG + lo, side="left"); b = np.searchsorted(key, qk * BIG + hi, side="left")
    return (b - a).astype(float), (cf[b] - cf[a]).astype(float)


def signal(dat, qd, qt, qo, qa, k, K, mode, keep=None, parts=False):
    """R at evaluation time qd (latest checkpoint qt) for queries (organisation qo, product qa).
    mode 'N': product qa, every organisation except qo; 'G': all products, every organisation except qo;
    'L': organisation qo's own PRs (all products). keep: PRs that may be read (e.g. ~lane for R_L, drop mask for
    the network); for 'N'/'G' the organisation's own kept PRs are subtracted from the kept totals.
    Recent: PRs opened in [qd - 14d - k, qd - k), x = k-day failures. Baseline: PRs opened in [qt - 70d, qt - 14d)
    and closed before qt, k-day failure rate (0 if none)."""
    cr, cl, og, agt = dat["cr"], dat["cl"], dat["og"], dat["agt"]
    fk = dat["fk"][k]
    n = len(cr)
    keep = np.ones(n, bool) if keep is None else keep
    qd = np.asarray(qd, np.int64); qt = np.asarray(qt, np.int64); qo = np.asarray(qo, np.int64); qa = np.asarray(qa, np.int64)
    npd = dat["npd"]
    if mode == "N":
        gk_own, q_own, gk_tot, q_tot = og * npd + agt, qo * npd + qa, agt, qa
    elif mode == "G":
        gk_own, q_own, gk_tot, q_tot = og, qo, np.zeros(n, np.int64), np.zeros(len(qo), np.int64)
    else:
        gk_own, q_own, gk_tot, q_tot = og, qo, None, None
    lo, hi = qd - (14 * DAY + k * DAY), qd - k * DAY
    n_o, x_o = range_counts(gk_own, cr, fk, keep, q_own, lo, hi)
    if gk_tot is not None:
        n_t, x_t = range_counts(gk_tot, cr, fk, keep, q_tot, lo, hi)
        n_r, x_r = n_t - n_o, x_t - x_o
    else:
        n_r, x_r = n_o, x_o
    nb, xb = np.zeros(len(qd)), np.zeros(len(qd))
    for t in np.unique(qt):
        sel = qt == t
        m = keep & (cr >= t - LAG - WINDOW) & (cr < t - LAG) & (cl < t)
        ml = int(max(gk_own.max(), q_own.max())) + 1
        No = np.bincount(gk_own[m], minlength=ml); Xo = np.bincount(gk_own[m & fk], minlength=ml)
        bo_n, bo_x = No[q_own[sel]].astype(float), Xo[q_own[sel]].astype(float)
        if gk_tot is not None:
            mt = int(max(gk_tot.max(), q_tot.max())) + 1
            Nt = np.bincount(gk_tot[m], minlength=mt); Xt = np.bincount(gk_tot[m & fk], minlength=mt)
            nb[sel] = Nt[q_tot[sel]] - bo_n; xb[sel] = Xt[q_tot[sel]] - bo_x
        else:
            nb[sel] = bo_n; xb[sel] = bo_x
    p = np.divide(xb, nb, out=np.zeros(len(qd)), where=nb > 0)
    R = (x_r + K) / (n_r * p + K)
    if parts:
        return R, {"x_rec": x_r, "n_rec": n_r, "x_base": xb, "n_base": nb, "p_base": p}
    return R


def eval_times(cr_i, start, end, upd):
    """Evaluation day d (midnight) and latest checkpoint t for PRs opened at cr_i in [start, end)."""
    t = start + ((cr_i - start) // STEP) * STEP
    if upd == "daily":
        d = start + ((cr_i - start) // DAY) * DAY
    elif upd == "weekly":
        d = t + ((cr_i - t) // (7 * DAY)) * (7 * DAY)
    else:
        d = t.copy()
    return d, t


def net_array(dat, kind, k, K, upd, keep=None):
    """Per-PR network signal for every PR opened in either evaluation period (1.0 elsewhere)."""
    out = np.ones(dat["n"])
    for pn, pp in PERIODS.items():
        a, b = int(np.searchsorted(dat["cr"], pp["start"])), int(np.searchsorted(dat["cr"], pp["end"]))
        d, t = eval_times(dat["cr"][a:b], pp["start"], pp["end"], upd)
        if kind == "P":
            d, t = d - PLACEBO, t - PLACEBO
        mode = "G" if kind == "G" else "N"
        out[a:b] = signal(dat, d, t, dat["og"][a:b], dat["agt"][a:b], k, K, mode, keep=keep)
    return out


# ------------------------------------------------------------------------------------------------------ simulator
def make_ctx(dat, idx=None):
    if idx is None:
        return {"cr": dat["cr"], "cl": dat["cl"], "og": dat["og"], "no": dat["no"], "elig": dat["elig"], "idx": None}
    og_sub, uniq = pd.factorize(dat["og"][idx])
    return {"cr": dat["cr"][idx], "cl": dat["cl"][idx], "og": og_sub.astype(np.int64), "no": len(uniq), "elig": dat["elig"][idx],
            "idx": idx, "orig_og": np.asarray(uniq)}


def sim(ctx, L, start, end, v, kL, K=G_K, upd="daily", net=None, c=1.0, B=B0, pi=PI0, want_rl=False):
    """E10's R-ALL with guard factor G per PR. L: label dict with 'fail' and 'fk' {3, 7} (sliced to ctx).
    upd 'checkpoint': R_L(kL) computed at t and held 14 days (G0); 'daily' / 'weekly': re-evaluated at each update day.
    G = max(1, R_L(kL) [, net]) x c. Window, U_t, e_t and R_L use this run's own lane history (closed loop).
    Returns the lane mask, per-PR U x G (bound in force) and G over the evaluation slice, per-checkpoint U, R0, e."""
    cr, cl, og, no, elig = ctx["cr"], ctx["cl"], ctx["og"], ctx["no"], ctx["elig"]
    fail, fkL = L["fail"], L["fk"][kL]
    n = len(cr)
    inlane = np.zeros(n, bool)
    b = B / 1000.0
    ss = lambda x: int(np.searchsorted(cr, x, side="left"))  # noqa: E731
    a_ev, b_ev = ss(start), ss(end)
    bound = np.full(b_ev - a_ev, np.nan); Gpr = np.full(b_ev - a_ev, np.nan)
    RLpr = np.full(b_ev - a_ev, np.nan) if want_rl else None
    tl = []
    step_d = 7 * DAY if upd == "weekly" else DAY
    for t in range(int(start), int(end), STEP):
        tend = min(t + STEP, end)
        w0, w1 = ss(t - LAG - WINDOW), ss(t - LAG)
        Wc = cl[w0:w1] < t; ogw = og[w0:w1]; el = elig[w0:w1]; Lw = inlane[w0:w1]; F = fail[w0:w1]
        allw = np.bincount(ogw[Wc], minlength=no).astype(float)
        ctrl = Wc & el & ~Lw
        win = Wc & ~Lw
        n_win = np.bincount(ogw[win], minlength=no).astype(float)
        x_win = np.bincount(ogw[win & fkL[w0:w1]], minlength=no).astype(float)
        p_base = np.divide(x_win, n_win, out=np.zeros(no), where=n_win > 0)
        n_g = np.bincount(ogw[ctrl], minlength=no).astype(float)
        x_g = np.bincount(ogw[ctrl & F], minlength=no).astype(float)
        e_g = np.divide(np.bincount(ogw[Wc & el], minlength=no).astype(float), allw, out=np.zeros(no), where=allw > 0)
        ok = n_g >= NMIN_WIN
        U = np.full(no, np.nan)
        if ok.any():
            U[ok] = cp_vec(x_g[ok], n_g[ok], CP_D)
        days = [t] if upd == "checkpoint" else list(range(t, tend, step_d))
        R0 = None
        for j, d in enumerate(days):
            dn = days[j + 1] if j + 1 < len(days) else tend
            r0, r1 = ss(d - (14 + kL) * DAY), ss(d - kL * DAY)
            rec = ~inlane[r0:r1]; ogr = og[r0:r1]
            n_rec = np.bincount(ogr[rec], minlength=no).astype(float)
            x_rec = np.bincount(ogr[rec & fkL[r0:r1]], minlength=no).astype(float)
            RL = (x_rec + K) / (n_rec * p_base + K)
            if j == 0:
                R0 = np.maximum(1.0, RL)
            p0, p1 = ss(d), ss(dn)
            if p1 == p0:
                continue
            po = og[p0:p1]
            G = np.maximum(1.0, RL[po])
            if net is not None:
                G = np.maximum(G, net[p0:p1])
            if c != 1.0:
                G = G * c
            den = (1 - pi) * U[po] * G * e_g[po]
            okd = ok[po] & (den > 0)
            s = np.zeros(p1 - p0)
            s[okd] = np.minimum(S_MAX, b / den[okd])
            inlane[p0:p1] |= elig[p0:p1] & (v[p0:p1] < s)
            bound[p0 - a_ev:p1 - a_ev] = U[po] * G; Gpr[p0 - a_ev:p1 - a_ev] = G
            if want_rl:
                RLpr[p0 - a_ev:p1 - a_ev] = RL[po]
        tl.append({"t": t, "U": U, "R0": R0, "e": e_g, "n": n_g, "x": x_g})
    return {"lane": inlane, "bound": bound, "G": Gpr, "RL": RLpr, "tl": tl, "ev": (a_ev, b_ev)}


# ------------------------------------------------------------------------------------------------------- measures
def cell_stats(D, F, start, end, lane, aud, bound, cell_orgs):
    """Per (organisation in cell_orgs, 14-day period) counts over PRs opened in [start, end)."""
    cr, og = D["cr"], D["og"]
    a, b = int(np.searchsorted(cr, start)), int(np.searchsorted(cr, end))
    nper = int(np.ceil((end - start) / STEP))
    mp = np.full(D["no"], -1); mp[cell_orgs] = np.arange(len(cell_orgs))
    fo = mp[og[a:b]]; m = fo >= 0
    per = ((cr[a:b] - start) // STEP).astype(np.int64)
    key = (fo * nper + per)[m]
    L = lane[a:b][m]; Au = aud[a:b][m]; Fm = F[a:b][m]; E = D["elig"][a:b][m]; bd = bound[m]
    ml = len(cell_orgs) * nper
    bc = lambda w: np.bincount(key, weights=w.astype(float), minlength=ml).reshape(len(cell_orgs), nper)  # noqa: E731
    return {"n": bc(np.ones(len(key))), "lane": bc(L), "esc": bc(L & ~Au & Fm), "lane_x": bc(L & Fm),
            "rev_n": bc(E & ~L), "rev_x": bc(E & ~L & Fm), "bsum": bc(np.where(L, np.nan_to_num(bd), 0.0)),
            "gsum": bc(np.where(E, np.nan_to_num(bd), 0.0)), "gn": bc(E & np.isfinite(bd))}


def classify(cs):
    """E10's per-period reason, applied to each cell: drift if reviewed eligible failure rate > bound in force."""
    with np.errstate(invalid="ignore", divide="ignore"):
        bnd = cs["bsum"] / cs["lane"]
        rev = cs["rev_x"] / cs["rev_n"]
        lr = cs["lane_x"] / cs["lane"]
    drift = (cs["lane"] > 0) & (cs["rev_n"] > 0) & (rev > bnd)
    ldraw = (cs["lane"] > 0) & ~drift & (lr > bnd)
    return drift, ldraw


def summarize(vals):
    return rl.summarize(vals)


def tr(esc_x, esc_y, cov_x, cov_y):
    """Targeting ratio of X vs Y: relative escape reduction / relative coverage loss (None if loss < 0.5%)."""
    if esc_y is None or cov_y is None or not cov_y:
        return {"rel_escape_reduction": None, "rel_coverage_loss": None, "TR": None}
    loss = (cov_y - cov_x) / cov_y
    red = (esc_y - esc_x) / esc_y if esc_y else None
    return {"rel_escape_reduction": red, "rel_coverage_loss": loss,
            "TR": (red / loss) if (red is not None and loss >= TR_MIN_LOSS) else None}


# ------------------------------------------------------------------------------------------------------- Part A
def part_a(dat, labs_full, lb, k, K, keep_net=None, trim_end=None, fe=False, add_g=False):
    import statsmodels.api as sm
    cr, cl, og, agt = dat["cr"], dat["cl"], dat["og"], dat["agt"]
    F = labs_full[lb]["fail"]
    datk = dict(dat); datk["fk"] = dat["fk_lab"][lb]
    out = {}
    for pn, pp in PERIODS.items():
        end = pp["end"] if trim_end is None or pn != "test" else trim_end
        rows = []
        for t in range(int(pp["start"]), int(end), STEP):
            te = min(t + STEP, end)
            mb = (cr >= t - LAG - WINDOW) & (cr < t - LAG) & (cl < t)
            mn = (cr >= t) & (cr < te)
            nb = np.bincount(og[mb], minlength=dat["no"]); xb = np.bincount(og[mb & F], minlength=dat["no"])
            nn = np.bincount(og[mn], minlength=dat["no"]); xn = np.bincount(og[mn & F], minlength=dat["no"])
            orgs = np.flatnonzero((nb >= A_NMIN_BASE) & (nn >= A_NMIN_NEXT))
            if not len(orgs):
                continue
            q = np.full(len(orgs), t)
            RLv = signal(datk, q, q, orgs, np.zeros(len(orgs), np.int64), k, K, "L")
            # R_N*: PR-weighted mean of R_N(k, a) over the organisation's products in the baseline window
            qa_o, qa_a = np.nonzero(np.bincount(og[mb] * dat["npd"] + agt[mb], minlength=dat["no"] * dat["npd"]).reshape(dat["no"], dat["npd"])[orgs] > 0)
            w = np.bincount(og[mb] * dat["npd"] + agt[mb], minlength=dat["no"] * dat["npd"]).reshape(dat["no"], dat["npd"])[orgs][qa_o, qa_a]
            qq = np.full(len(qa_o), t)
            RNa = signal(datk, qq, qq, orgs[qa_o], qa_a, k, K, "N", keep=keep_net)
            RNs = np.bincount(qa_o, weights=w * RNa, minlength=len(orgs)) / np.bincount(qa_o, weights=w, minlength=len(orgs))
            RGv = signal(datk, q, q, orgs, np.zeros(len(orgs), np.int64), k, K, "G", keep=keep_net)
            pb = (xb[orgs] + 0.5) / (nb[orgs] + 1.0)
            for j, o in enumerate(orgs):
                rows.append({"org": int(o), "t": t, "x_next": int(xn[o]), "n_next": int(nn[o]), "n_base": int(nb[o]), "x_base": int(xb[o]),
                             "exposure": nn[o] * pb[j], "R_L": RLv[j], "R_N": RNs[j], "R_G": RGv[j]})
        df = pd.DataFrame(rows)
        Xc = pd.DataFrame({"const": 1.0, "log_R_L": np.log(df.R_L), "log_R_N": np.log(df.R_N)})
        if add_g:
            Xc["log_R_G"] = np.log(df.R_G)
        if fe:
            fed = pd.get_dummies(df.t.astype(str), prefix="t", drop_first=True).astype(float)
            Xc = pd.concat([Xc, fed], axis=1)
        mod = sm.GLM(df.x_next.values, Xc, family=sm.families.Poisson(), offset=np.log(df.exposure.values))
        fit = mod.fit(cov_type="cluster", cov_kwds={"groups": df.org.values})
        ci = fit.conf_int()
        coefs = {c: {"beta": float(fit.params[c]), "se": float(fit.bse[c]), "ci95": [float(ci.loc[c, 0]), float(ci.loc[c, 1])],
                     "p": float(fit.pvalues[c]), "IRR": float(np.exp(fit.params[c]))}
                 for c in Xc.columns if not c.startswith("t_")}
        out[pn] = {"n_units": int(len(df)), "n_orgs": int(df.org.nunique()), "n_periods": int(df.t.nunique()),
                   "x_next_total": int(df.x_next.sum()), "expected_total": float(df.exposure.sum()),
                   "n_fe": int(sum(c.startswith("t_") for c in Xc.columns)),
                   "signal_quantiles": {s_: [float(x) for x in np.quantile(df[s_], [0.05, 0.25, 0.5, 0.75, 0.95])] for s_ in ("R_L", "R_N", "R_G")},
                   "corr_log_R_L_log_R_N": float(np.corrcoef(np.log(df.R_L), np.log(df.R_N))[0, 1]),
                   "coefficients": coefs, "converged": bool(fit.converged), "_df": df}
    return out


def glm_selfcheck():
    """statsmodels Poisson GLM with offset and cluster-robust SEs on a simulated example with known coefficients."""
    import statsmodels.api as sm
    rng = np.random.default_rng(7)
    G, T = 200, 8
    g = np.repeat(np.arange(G), T)
    xl = rng.normal(0, 0.3, G * T); xn = rng.normal(0, 0.3, G * T) + 0.3 * xl
    u = np.repeat(rng.normal(0, 0.2, G), T)
    expo = rng.uniform(1, 10, G * T)
    y = rng.poisson(expo * np.exp(-0.1 + 0.5 * xl + 0.8 * xn + u))
    X = sm.add_constant(np.column_stack([xl, xn]))
    f = sm.GLM(y, X, family=sm.families.Poisson(), offset=np.log(expo)).fit(cov_type="cluster", cov_kwds={"groups": g})
    # cover: share of 200 replications whose 95% CI covers the true beta_N
    cov = 0
    for r in range(200):
        u = np.repeat(rng.normal(0, 0.2, G), T)
        y = rng.poisson(expo * np.exp(-0.1 + 0.5 * xl + 0.8 * xn + u))
        ff = sm.GLM(y, X, family=sm.families.Poisson(), offset=np.log(expo)).fit(cov_type="cluster", cov_kwds={"groups": g})
        lo, hi = ff.conf_int()[2]
        cov += int(lo <= 0.8 <= hi)
    return {"true": [-0.1 + 0.0, 0.5, 0.8], "estimate_first": [float(x) for x in f.params], "se_first": [float(x) for x in f.bse],
            "ci95_coverage_of_beta_N_200_reps": cov / 200.0, "note": "random intercept sd 0.2 per cluster (overdispersed); intercept absorbs E[exp(u)]"}


# ------------------------------------------------------------------------------------------------- change points
def binseg(x, n, minseg=2):
    """Binary segmentation of a Poisson rate series (counts x over exposures n). Split accepted if the log-likelihood
    gain exceeds log(T) (BIC: each change point adds a rate and a location)."""
    T = len(x); pen = np.log(T)

    def ll(a, b):
        X, N = x[a:b].sum(), n[a:b].sum()
        return X * np.log(X / N) if X > 0 and N > 0 else 0.0
    cps = []
    stack = [(0, T)]
    while stack:
        a, b = stack.pop()
        best, bj = 0.0, None
        base = ll(a, b)
        for j in range(a + minseg, b - minseg + 1):
            g = ll(a, j) + ll(j, b) - base
            if g > best:
                best, bj = g, j
        if bj is not None and best > pen:
            cps.append((bj, best)); stack += [(a, bj), (bj, b)]
    return sorted(cps)


# ---------------------------------------------------------------------------------------------------------- main
IMPLEMENTATION_CHOICES = []
PRE_RUN_LOG = [
    "~2026-12-10 00:58 UTC: profile run (--profile 2, seeds 1-2) of data loading, network signals, G0 and G1-G7 for both "
    "labels and periods. Printed: timings, the G0 lane-by-lane reproduction against randomized_lanes.r_sim (True) and the "
    "G6 constants c. No hypothesis number was computed.",
    "~2026-12-10 01:01-01:03 UTC: debug run (--quick 3, seeds 1-3) of the whole pipeline, written to a scratch file. "
    "Inspected only: that every section ran, the leakage tests (all passed), the G0 drift anatomy on seed 1 (test: 11 "
    "realized-over focal organisations, 50 escapes, 34 drift / 13 lane draw / 3 neither; dev: microsoft 2/5/4, as "
    "audits/E10_verify.md), Part A unit counts (dev 436, test 1,023) and convergence, the GLM self-check, the number of "
    "change points per product series and the group sizes. Hypothesis verdicts and Part A coefficients were not printed "
    "or opened.",
    "~2026-12-10 01:04 UTC: added a naive boolean-mask reference check of the signals (validation only, no design change); "
    "re-ran --quick 2 to a scratch file (all checks passed). Then this final run.",
]
CHANGES_AFTER_TEST = []


def ic(s):
    IMPLEMENTATION_CHOICES.append(s)


def main():
    prof = int(sys.argv[sys.argv.index("--profile") + 1]) if "--profile" in sys.argv else None
    quick = int(sys.argv[sys.argv.index("--quick") + 1]) if "--quick" in sys.argv else None
    seeds = SEEDS[:prof] if prof else SEEDS[:quick] if quick else SEEDS
    outf = OUTF if not quick else os.path.join(os.environ.get("E12_SCRATCH", "/tmp"), "network_radar_quick.json")
    plog = {"started_at": now_utc(), "events": []}

    def ev(s):
        plog["events"].append(f"{now_utc()}: {s}")
        log(s)

    res = {"study": "E12", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "network_radar.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("network_radar.py", "randomized_lanes.py", "org_controller.py", "autonomy_controller.py", "certified_autonomy.py")},
           "data_md5": {p: md5(p) for p in ("data/cache/E/e4_features.parquet", "data/cache/E/clean_labels.parquet")},
           "E10_results_md5": md5(os.path.join(ac.OUT, "randomized_lanes.json")),
           "status": "exploratory: both periods were used in earlier studies (E5-E11)"}

    # ---- data ----
    S, labs = ac.prepare()
    X = pd.read_parquet("data/cache/E/e4_features.parquet", columns=["id", "agent", "repo_url", "created_t", "closed_t"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    cr, cl = S["created"], S["closed"]
    assert np.array_equal(X.created_t.values.astype(np.int64), cr) and np.array_equal(X.closed_t.values.astype(np.int64), cl)
    owner = X.repo_url.str.split("/").str[-2].values
    og, onames = pd.factorize(owner); og = og.astype(np.int64); no = len(onames)
    acode, anames = pd.factorize(X.agent)
    assert np.array_equal(acode, S["agt"])
    agt = S["agt"].astype(np.int64); npd = int(agt.max()) + 1
    rank = pd.Series(S["dep"]).groupby(S["dep"]).cumcount().values
    elig = rank >= rl.PROB_FIRST
    Dfull = {"created": cr, "closed": cl, "og": og, "no": no, "elig_prob": elig}
    n = S["n"]
    dat = {"cr": cr, "cl": cl, "og": og, "agt": agt, "no": no, "npd": npd, "n": n, "elig": elig}
    LB = {}
    for lb in ("fail", "fail_other"):
        F = labs[lb]["fail"]
        fk = {k: F & ((cl - cr) <= k * DAY) for k in (3, 7)}
        assert np.array_equal(fk[7], labs[lb]["f7"])
        LB[lb] = {"fail": F, "fk": fk}
    dat["fk_lab"] = {lb: LB[lb]["fk"] for lb in LB}
    dat["fk"] = LB["fail"]["fk"]
    res["products"] = {str(anames[a]): int((agt == a).sum()) for a in range(npd)}
    ev(f"data: {n} PRs, {no} owners, {npd} products")
    ic("Data, owners, probation, periods, focal sets, checkpoints, window, U_t (exact one-sided 95% Clopper-Pearson), e_t, "
       "s = min(0.5, (B/1000)/((1-pi) U_t e_t G)), audits (u = default_rng(s), pi 0.10) and lane uniforms (v = default_rng(1000+s)) "
       "are E10's (randomized_lanes.py), reused through its module constants and functions (counts, aggregate, measures, summarize).")
    ic("Product = the `agent` column (6 products). Organisation = owner = repo_url.split('/')[-2], as E8/E10.")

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
        medN = float(np.median(N[active]))
        below, above = active[N[active] < medN], active[N[active] > medN]
        srt = active[np.argsort(N[active], kind="stable")]
        vstar = float(N[srt][np.searchsorted(np.cumsum(N[srt]) / N[srt].sum(), 0.5)])
        medT = float(np.median(N[tab]))
        groups = {"focal": focal, "all": active, **{f"volume {nm}": ix for nm, ix in bands.items()},
                  "H5 below median volume": below, "H5 above median volume": above,
                  "H5s PR-weighted below": active[N[active] < vstar], "H5s PR-weighted above": active[N[active] >= vstar],
                  "H5s tab below": tab[N[tab] < medT], "H5s tab above": tab[N[tab] > medT]}
        P[pn] = {"start": st, "end": en, "ev": (a, b_), "N": N, "active": active, "focal": focal, "tab": tab, "groups": groups,
                 "medN": medN, "PR_weighted_median_volume": vstar, "tab_median_volume": medT, "nper": int(np.ceil((en - st) / STEP))}
        log(pn, "focal", len(focal), "tab", len(tab), "active", len(active), "median volume", medN, "below", len(below), "above", len(above))
    E10 = json.load(open(os.path.join(ac.OUT, "randomized_lanes.json")))
    for pn in P:
        assert [str(onames[o]) for o in P[pn]["focal"]] == E10["sets"][pn]["focal"]["owners"]
    res["sets"] = {pn: {"n_prs": int(p["ev"][1] - p["ev"][0]), "n_owners": int(len(p["active"])), "focal": [str(onames[o]) for o in p["focal"]],
                        "median_volume_all_orgs": p["medN"], "PR_weighted_median_volume": p["PR_weighted_median_volume"],
                        "median_volume_ge300_per_quarter_orgs": p["tab_median_volume"], "groups": {g: {"n_orgs": int(len(ix)), "n_prs": int(p["N"][ix].sum())} for g, ix in p["groups"].items()}}
                   for pn, p in P.items()}
    ic("H5 secondary splits (reported, not the hypothesis): (1) PR-weighted median volume over all organisations "
       "(below = N < v*, above = N >= v*, v* = the volume at which half the period's PRs are in organisations of that size "
       "or smaller); (2) the median volume of the organisations with >= 300 PRs per quarter-equivalent (below <, above >).")
    ic("H5 split: org-level median of N (PRs opened in the period) over every organisation active in the period; below = N < "
       "median, above = N > median; organisations exactly at the median are in neither group.")

    # ---- network signals (fixed for every draw: the network uses every other organisation's PRs, lane or not) ----
    t1 = time.time()
    NET = {}
    keep_drop = np.random.default_rng(DROP_SEED).random(n) >= DROP_SHARE

    def nets(K=G_K, upd="daily", keep=None, lbs=("fail", "fail_other")):
        o = {}
        for lb in lbs:
            dk = dict(dat); dk["fk"] = LB[lb]["fk"]
            o[lb] = {kind: net_array(dk, kind, 3 if kind != "N7" else 7, K, upd, keep=keep) for kind in ("N7", "N", "P", "G")}
        return o
    NET["main"] = nets()
    ev(f"network signals computed ({time.time() - t1:.1f}s)")
    ic("Network signals are computed once per PR at its evaluation day d (midnight UTC of its opening day; weekly sensitivity: "
       "the last weekly update day t or t+7) with t = the latest 14-day checkpoint of E10's grid, and do not depend on the draw: "
       "the network reads every other organisation's PRs, lane or not (as pre-registered).")
    ic("R_P(k, a) at d is R_N(k, a) evaluated at d - 56 days with checkpoint t - 56 days (the grid is extended backwards in "
       "14-day steps, so t - 56 is a grid checkpoint).")
    ic("Recent windows count every PR opened in [d-14d-k, d-k), closed or not (as E10's guard does); only their k-day failure "
       "status is read, which is known at d. Baselines count PRs opened in [t-70d, t-14d) and closed before t. A PR's k-day "
       "failure = label and closed_t - created_t <= k days. p_base = 0 if the baseline is empty.")
    ic("R_N leaves out every PR of the focal organisation in every product (totals minus the organisation's own counts). "
       "R_G pools all products of all other organisations.")
    ic("Guard ratios are used raw inside max(1, ...) in Part B; Part A uses log R without truncation.")

    # ---- Part B: draws ----
    SPEC = {vn: dict(VARIANTS[vn]) for vn in VN}
    tprof = {}

    def tick(kk, t_):
        tprof[kk] = tprof.get(kk, 0.0) + time.time() - t_

    def netsel(spec, NETd, lb):
        if spec["net"] is None:
            return None
        kind, k = spec["net"]
        return NETd[lb]["N7" if (kind == "N" and k == 7) else kind]

    cell_orgs = {pn: P[pn]["focal"] for pn in P}

    def run_one(pn, lb, s, vn, NETd, c=1.0, K=G_K, upd=None, v=None, u=None, want_rl=False):
        p = P[pn]; spec = SPEC[vn]
        up = spec["upd"] if upd is None or vn == "G0" else upd
        t_ = time.time()
        r = sim(ctx_full, LB[lb], p["start"], p["end"], v, spec["kL"], K=K if vn != "G0" else G_K, upd=up,
                net=netsel(spec, NETd, lb), c=c, want_rl=want_rl)
        tick("sim", t_)
        aud = (u < PI0) & r["lane"]
        return r, aud

    def collect(pn, lb, r, aud, end=None):
        p = P[pn]
        en = p["end"] if end is None else end
        a, b_ = p["ev"][0], int(np.searchsorted(cr, en))
        N = p["N"] if end is None else np.bincount(og[a:b_], minlength=no)
        c = rl.counts(Dfull, {"fail": LB[lb]["fail"]}, p["start"], en, r["lane"], aud, (a, b_))
        agg = {g: rl.aggregate(c, N, B0, ix) for g, ix in p["groups"].items() if len(ix)}
        cs = cell_stats(dat, LB[lb]["fail"], p["start"], en, r["lane"], aud, r["bound"][:b_ - a], cell_orgs[pn])
        orgc = {k_: c[k_][p["tab"]].copy() for k_ in c}
        return {"agg": agg, "cells": cs, "org": orgc, "N": N}

    ctx_full = make_ctx(dat)
    STORE = {}
    REPRO = {}
    PRIM = {}

    def calibrate_c(pn, lb, target, K=G_K, upd="daily", seeds_=None):
        """c such that the median over draws of pooled focal coverage under G6 equals target (G4's median). Uses only
        coverage (lane sizes), never escapes or failures in the evaluation period. Run on the focal organisations' own
        PR streams (G6 reads only the organisation's own PRs, so this equals the full run for them)."""
        p = P[pn]
        idx = np.flatnonzero(np.isin(og, p["focal"]))
        ctx = make_ctx(dat, idx)
        Ls = {"fail": LB[lb]["fail"][idx], "fk": {k: LB[lb]["fk"][k][idx] for k in (3, 7)}}
        a_, b_ = int(np.searchsorted(ctx["cr"], p["start"])), int(np.searchsorted(ctx["cr"], p["end"]))
        Nf = b_ - a_
        vs = [np.random.default_rng(rl.LANE_OFFSET + s).random(n)[idx] for s in (seeds_ or seeds)]
        evals = []

        def cov(c):
            vals = []
            for v in vs:
                r = sim(ctx, Ls, p["start"], p["end"], v, 3, K=K, upd=upd, c=c)
                vals.append(r["lane"][a_:b_].sum() / Nf)
            m = float(np.median(vals)); evals.append((float(c), m))
            return m
        lo, hi = 1.0, 2.0
        clo = cov(lo)
        if clo < target:          # c below 1 needed: search downward
            hi, lo = lo, 0.5
            while cov(lo) < target and lo > 1e-3:
                hi, lo = lo, lo / 2
        else:
            while cov(hi) > target and hi < 1e3:
                lo, hi = hi, hi * 2
        for _ in range(40):
            mid = float(np.sqrt(lo * hi))
            m = cov(mid)
            if m > target:
                lo = mid
            elif m < target:
                hi = mid
            else:
                lo = hi = mid
                break
            if hi / lo < 1 + 1e-7:
                break
        # pick the evaluated c whose coverage is closest to the target (ties: smaller c)
        best = min(evals, key=lambda e: (abs(e[1] - target), e[0]))
        return {"c": best[0], "coverage_median_at_c": best[1], "target_G4_median": target, "n_evaluations": len(evals),
                "abs_gap": abs(best[1] - target)}

    def run_block(tag, lbs, pns, vns, NETd, K=G_K, upd=None, reuse=None, check_g0=False):
        """Runs variants vns over seeds for each label and period. reuse: {vn: tag} to copy stored results."""
        for lb in lbs:
            for pn in pns:
                key = (tag, lb, pn)
                STORE.setdefault(key, {vn: [] for vn in VN})
                for vn in vns:
                    STORE[key][vn] = []
                if tag == "main" and lb == "fail" and pn == "test":
                    STORE.setdefault(("trim", lb, pn), {x: [] for x in VN})
                    for vn in vns:
                        STORE[("trim", lb, pn)][vn] = []
                for vn, rt in (reuse or {}).items():
                    STORE[key][vn] = STORE[(rt, lb, pn)][vn]
                todo = [vn for vn in vns if vn != "G6"]
                for s in seeds:
                    u = np.random.default_rng(s).random(n); v = np.random.default_rng(rl.LANE_OFFSET + s).random(n)
                    for vn in todo:
                        prim = (s == seeds[0]) and tag == "main"
                        r, aud = run_one(pn, lb, s, vn, NETd, K=K, upd=upd, v=v, u=u, want_rl=prim and vn in ("G3", "G4"))
                        STORE[key][vn].append(collect(pn, lb, r, aud))
                        if tag == "main" and lb == "fail" and pn == "test" and vn in VN:
                            STORE[("trim", lb, pn)][vn].append(collect(pn, lb, r, aud, end=TRIM_END))
                        if prim:
                            PRIM[(lb, pn, vn)] = {"r": r, "aud": aud}
                        if vn == "G0" and check_g0:
                            t_ = time.time()
                            lane10, _ = rl.r_sim(Dfull, labs[lb], P[pn]["start"], P[pn]["end"], B0, PI0, "R-ALL", v)
                            tick("r_sim", t_)
                            same = bool(np.array_equal(lane10, r["lane"]))
                            a, b_ = P[pn]["ev"]
                            e10 = rl.counts(Dfull, labs[lb], P[pn]["start"], P[pn]["end"], lane10, (u < PI0) & lane10, (a, b_))
                            mine = rl.counts(Dfull, labs[lb], P[pn]["start"], P[pn]["end"], r["lane"], aud, (a, b_))
                            REPRO.setdefault((lb, pn), []).append({"seed": s, "lane_identical": same,
                                                                   "n_lane_diff": int((lane10 != r["lane"]).sum()),
                                                                   "escapes_identical": bool(np.array_equal(e10["esc"], mine["esc"]))})
                    if s % 10 == 0:
                        log(f"{tag} {lb} {pn} seed {s} ({', '.join(f'{k_} {v_:.0f}s' for k_, v_ in tprof.items())})")
                if "G6" in vns:
                    g4 = float(np.median([d_["agg"]["focal"]["pooled_coverage"] for d_ in STORE[key]["G4"]]))
                    t_ = time.time()
                    cal = calibrate_c(pn, lb, g4, K=K, upd=(upd or "daily"))
                    tick("calibrate", t_)
                    CAL[key] = cal
                    log(f"{tag} {lb} {pn} G6 c = {cal['c']:.6f} (gap {cal['abs_gap']:.2e}, {cal['n_evaluations']} evaluations)")
                    for s in seeds:
                        u = np.random.default_rng(s).random(n); v = np.random.default_rng(rl.LANE_OFFSET + s).random(n)
                        r, aud = run_one(pn, lb, s, "G6", NETd, c=cal["c"], K=K, upd=upd, v=v, u=u)
                        STORE[key]["G6"].append(collect(pn, lb, r, aud))
                        if tag == "main" and lb == "fail" and pn == "test":
                            STORE[("trim", lb, pn)]["G6"].append(collect(pn, lb, r, aud, end=TRIM_END))
                        if s == seeds[0] and tag == "main":
                            PRIM[(lb, pn, "G6")] = {"r": r, "aud": aud}
                    g6m = float(np.median([d_["agg"]["focal"]["pooled_coverage"] for d_ in STORE[key]["G6"]]))
                    assert abs(g6m - cal["coverage_median_at_c"]) < 1e-12, "G6 full run differs from focal-only calibration"

    CAL = {}
    plog["draws_started_at"] = now_utc()
    # ---- G0 first: reproduce E10 ----
    run_block("main", ("fail", "fail_other"), list(P), ["G0"], NET["main"], check_g0=True)
    g0 = {}
    ok_all = True
    for (lb, pn), lst in REPRO.items():
        ok = all(x["lane_identical"] and x["escapes_identical"] for x in lst)
        ok_all &= ok
        g0[f"{lb} {pn}"] = {"draws": len(lst), "lane_identical_all_draws": ok, "escapes_identical_all_draws": all(x["escapes_identical"] for x in lst),
                            "draws_with_lane_differences": [x for x in lst if not x["lane_identical"]]}
    # against E10's JSON (aggregates rounded to 6 decimals, per-organisation primary rows)
    mism, nchk, diffs = 0, 0, []
    vmap = {"fail": "primary", "fail_other": "fail_other"}
    if not (prof or quick):
        for lb in ("fail", "fail_other"):
            for pn in P:
                lst = STORE[("main", lb, pn)]["G0"]
                for gname in E10["aggregates"]["by_period"][pn][vmap[lb]]["R-ALL"]:
                    ref = E10["aggregates"]["by_period"][pn][vmap[lb]]["R-ALL"][gname]
                    for meas, rv in ref.items():
                        mine = summarize([d_["agg"][gname][meas] for d_ in lst])
                        for q in ("primary", "median", "p05", "p95"):
                            nchk += 1
                            a_, b_ = mine[q], rv[q]
                            if not ((a_ is None and b_ is None) or (a_ is not None and b_ is not None and round(a_, 6) == b_)):
                                mism += 1; diffs.append([lb, pn, gname, meas, q, a_, b_])
                if lb == "fail":
                    for o in P[pn]["tab"]:
                        r8 = E10["organisations"][pn][str(onames[o])]["primary_draw"]["R-ALL"]
                        j = int(np.flatnonzero(P[pn]["tab"] == o)[0])
                        c0 = lst[0]["org"]
                        for k_, kk in (("lane", "n_lane"), ("aud", "n_audits"), ("esc", "escapes")):
                            nchk += 1
                            if int(c0[k_][j]) != r8[kk]:
                                mism += 1; diffs.append([lb, pn, str(onames[o]), kk, int(c0[k_][j]), r8[kk]])
    ok_all &= mism == 0
    res["G0_reproduction"] = {"reproduced": bool(ok_all), "lane_and_escapes_vs_randomized_lanes.r_sim": g0,
                              "vs_E10_json": {"checks": nchk, "mismatches": mism, "first_differences": diffs[:20]}}
    ev(f"G0 reproduction: {ok_all} (json checks {nchk}, mismatches {mism})")
    ic("G0 is run by this module's own simulator (R_L(7) computed at t with the same code as the daily guards and held for "
       "14 days) and compared with randomized_lanes.r_sim (R-ALL) lane by lane on every draw, for label fail and fail_other, "
       "in both periods, and with E10's JSON (every R-ALL aggregate, primary/median/p05/p95, and the primary-draw rows of "
       "E10's tabulated organisations).")
    if not ok_all:
        res["status"] = "STOPPED: G0 did not reproduce E10; no other variant was run"
        plog["finished_at"] = now_utc(); res["protocol_log"] = plog
        res["implementation_choices"] = IMPLEMENTATION_CHOICES
        with open(outf, "w") as fh:
            fh.write(ac.dumps(ac.js(res)) + "\n")
        log("G0 failed; wrote", outf)
        return

    # ---- the other variants ----
    run_block("main", ("fail", "fail_other"), list(P), [v_ for v_ in VN if v_ != "G0"], NET["main"])
    ev("main runs finished (G1-G7, labels fail and fail_other, both periods)")
    if prof:
        log("profile only; timings:", {k_: round(v_, 1) for k_, v_ in tprof.items()}, "nothing written")
        return
    ic("Part B runs every variant as its own closed loop: the window (control group), U_t, e_t and R_L use the variant's "
       "own lane history (its own non-lane PRs), as a deployment of that variant would. 'U_t is E10's unguarded bound' is "
       "read as E10's formula (exact Clopper-Pearson on the eligible non-lane window PRs), not E10's numbers. For G0 this "
       "is E10 exactly. Because lane = v < s with common uniforms, a variant's lane is nested in E10's wherever its share is "
       "smaller.")
    ic("Guard per PR: G is evaluated at midnight UTC of the PR's opening day d (weekly sensitivity: at t and t + 7 days) "
       "from PRs opened before d - k; G = max(1, R_L(k)[, network term]) x c; s = min(0.5, (B/1000)/((1-pi) U_t G e_t)), "
       "0 if the window has < 50 eligible non-lane PRs. A PR enters the lane if eligible and v < s.")
    ic("R_L(k) in Part B: the organisation's own non-lane PRs (all products, eligible or not, as E10's guard), recent "
       "[d-14d-k, d-k), baseline = k-day failure rate of the non-lane window PRs (opened [t-70d, t-14d), closed before t). "
       "For k = 7 at d = t this is E10's guard exactly (checked through G0).")

    # ---- sensitivities (label fail) ----
    others = [v_ for v_ in VN if v_ != "G0"]
    for K_ in (2, 10):
        NET[f"K{K_}"] = nets(K=K_, lbs=("fail",))
        run_block(f"K{K_}", ("fail",), list(P), others, NET[f"K{K_}"], K=K_, reuse={"G0": "main"})
        ev(f"sensitivity K = {K_} finished")
    NET["weekly"] = nets(upd="weekly", lbs=("fail",))
    run_block("weekly", ("fail",), list(P), others, NET["weekly"], upd="weekly", reuse={"G0": "main"})
    ev("sensitivity weekly finished")
    NET["drop"] = nets(keep=keep_drop, lbs=("fail",))
    run_block("drop", ("fail",), list(P), ["G3", "G4", "G5", "G6", "G7"], NET["drop"], reuse={"G0": "main", "G1": "main", "G2": "main"})
    ev("sensitivity drop-6.4% finished")
    plog["draws_finished_at"] = now_utc()
    ic("Sensitivities use label fail. K = 2 / 10 change the pseudo-count of every guard ratio of G1-G7 (local and network); "
       "G0 stays E10 (K = 5). Weekly: G1-G7 re-evaluate the guard only at t and t + 7 days. Drop: a fixed random 6.4% of all "
       f"PRs (default_rng({DROP_SEED}), Bernoulli) is invisible to the network (R_N, R_P, R_G); G0-G2 are unchanged and "
       "reused. G6's c is re-calibrated to each sensitivity's own G4 median. End-trimmed: the main test runs re-measured over "
       "PRs opened before 2026-03-17 (lanes are causal, so they do not change; G6 keeps the main c).")
    ic("G6's c: bisection on log c for the median over the 50 draws of pooled focal coverage, matched to G4's median; the "
       "evaluated c with the smallest gap is kept (ties: smaller c). It uses lane sizes only. It is run on the focal "
       "organisations' own PR streams (G6 reads nothing else), and the full G6 run is asserted to give the same median.")

    # ---- hypotheses ----
    def getv(key, vn, meas, g="focal"):
        return [None if d_["agg"].get(g) is None else d_["agg"][g][meas] for d_ in STORE[key][vn]]

    def stat(key, vn, meas, g="focal", how="median"):
        v_ = getv(key, vn, meas, g)
        if how == "primary":
            return v_[0]
        ok = [x for x in v_ if x is not None]
        return float(np.median(ok)) if ok else None

    def ratio_or_none(a, b):
        return None if (a is None or b is None or not b) else a / b

    def hyps(key, how="median"):
        st_ = lambda vn, m, g="focal": stat(key, vn, m, g, how)  # noqa: E731
        cov = {vn: st_(vn, "pooled_coverage") for vn in VN}
        esc = {vn: st_(vn, "pooled_escapes_per_1000") for vn in VN}
        nov = {vn: st_(vn, "n_over_B") for vn in VN}
        nsig = {vn: st_(vn, "n_significantly_over_B") for vn in VN}
        H = {}
        t42 = tr(esc["G4"], esc["G2"], cov["G4"], cov["G2"])
        odrop = None if not nov["G2"] else (nov["G2"] - nov["G4"]) / nov["G2"]
        c1 = t42["TR"] is not None and t42["TR"] >= 2
        c2 = odrop is not None and odrop >= 0.30
        c3 = t42["rel_coverage_loss"] is not None and t42["rel_coverage_loss"] <= 0.15
        H["H2"] = {"claim": "G4 vs G2: TR >= 2; realized-over focal organisations fall by >= 30%; pooled focal coverage falls by <= 15% relative",
                   "numbers": {"TR_G4_vs_G2": t42["TR"], "rel_escape_reduction": t42["rel_escape_reduction"], "rel_coverage_loss": t42["rel_coverage_loss"],
                               "n_over_B_G2": nov["G2"], "n_over_B_G4": nov["G4"], "rel_fall_n_over_B": odrop,
                               "n_significantly_over_B_G2": nsig["G2"], "n_significantly_over_B_G4": nsig["G4"]},
                   "criteria": {"TR>=2": c1, "over_fall>=30%": c2, "coverage_loss<=15%": c3}, "met": bool(c1 and c2 and c3)}
        r36 = ratio_or_none(esc["G4"], esc["G6"])
        H["H3"] = {"claim": "G4's pooled focal escapes / G6's <= 0.85 (G6 coverage-matched to G4)",
                   "numbers": {"escapes_per_1000_G4": esc["G4"], "escapes_per_1000_G6": esc["G6"], "ratio": r36,
                               "coverage_G4": cov["G4"], "coverage_G6": cov["G6"]},
                   "met": bool(r36 is not None and r36 <= 0.85)}
        H["H4"] = {"claim": "G4 removes more escapes than the placebo G5 at no more coverage loss (fewer pooled focal escapes, coverage >= G5's)",
                   "numbers": {"escapes_per_1000_G4": esc["G4"], "escapes_per_1000_G5": esc["G5"], "coverage_G4": cov["G4"], "coverage_G5": cov["G5"],
                               "escapes_per_1000_G2": esc["G2"], "coverage_G2": cov["G2"]},
                   "met": bool(esc["G4"] is not None and esc["G5"] is not None and esc["G4"] < esc["G5"] and cov["G4"] >= cov["G5"])}

        def red(g):
            e2, e4 = st_("G2", "pooled_escapes_per_1000", g), st_("G4", "pooled_escapes_per_1000", g)
            return {"escapes_per_1000_G2": e2, "escapes_per_1000_G4": e4, "rel_reduction": None if not e2 else 1 - e4 / e2,
                    "coverage_G2": st_("G2", "pooled_coverage", g), "coverage_G4": st_("G4", "pooled_coverage", g)}
        b_, a_ = red("H5 below median volume"), red("H5 above median volume")
        H["H5"] = {"claim": "among all organisations, G4's relative escape reduction vs G2 is larger below the median volume than above it",
                   "numbers": {"below": b_, "above": a_},
                   "secondary_splits_not_the_hypothesis": {"PR-weighted median, all organisations": {"below": red("H5s PR-weighted below"), "above": red("H5s PR-weighted above")},
                                                           "median of organisations with >= 300 PRs per quarter-equivalent": {"below": red("H5s tab below"), "above": red("H5s tab above")}},
                   "met": bool(b_["rel_reduction"] is not None and a_["rel_reduction"] is not None and b_["rel_reduction"] > a_["rel_reduction"])}
        H["key_numbers"] = {vn: {"pooled_coverage": cov[vn], "pooled_escapes_per_1000": esc[vn], "n_over_B": nov[vn], "n_significantly_over_B": nsig[vn]} for vn in VN}
        return H

    def per_draw_counts(key):
        """How many of the 50 draws meet each H2-H4 criterion when evaluated draw by draw (secondary)."""
        L_ = len(STORE[key]["G0"])
        g = lambda vn, m: getv(key, vn, m)  # noqa: E731
        c = {"H2": 0, "H3": 0, "H4": 0}; trs = []
        for i in range(L_):
            cov = {vn: g(vn, "pooled_coverage")[i] for vn in ("G2", "G4", "G5", "G6")}
            esc = {vn: g(vn, "pooled_escapes_per_1000")[i] for vn in ("G2", "G4", "G5", "G6")}
            nov = {vn: g(vn, "n_over_B")[i] for vn in ("G2", "G4")}
            t_ = tr(esc["G4"], esc["G2"], cov["G4"], cov["G2"]); trs.append(t_["TR"])
            od = None if not nov["G2"] else (nov["G2"] - nov["G4"]) / nov["G2"]
            c["H2"] += int(t_["TR"] is not None and t_["TR"] >= 2 and od is not None and od >= 0.3 and t_["rel_coverage_loss"] <= 0.15)
            c["H3"] += int(esc["G6"] > 0 and esc["G4"] / esc["G6"] <= 0.85)
            c["H4"] += int(esc["G4"] < esc["G5"] and cov["G4"] >= cov["G5"])
        trd = [x for x in trs if x is not None]
        return {"draws": L_, "draws_meeting": c, "TR_G4_vs_G2_per_draw_median": float(np.median(trd)) if trd else None,
                "TR_defined_draws": len(trd)}

    # ---- Part A ----
    t1 = time.time()
    PA = {"primary": part_a(dat, LB, "fail", 7, G_K),
          "i_add_log_R_G": part_a(dat, LB, "fail", 7, G_K, add_g=True),
          "ii_k3": part_a(dat, LB, "fail", 3, G_K),
          "iii_period_fixed_effects": part_a(dat, LB, "fail", 7, G_K, fe=True),
          "iv_fail_other": part_a(dat, LB, "fail_other", 7, G_K)}
    PAS = {"K2": part_a(dat, LB, "fail", 7, 2), "K10": part_a(dat, LB, "fail", 7, 10),
           "network_drops_6.4pct": part_a(dat, LB, "fail", 7, G_K, keep_net=keep_drop),
           "end_trimmed_test": {"test": part_a(dat, LB, "fail", 7, G_K, trim_end=TRIM_END)["test"]}}
    ev(f"Part A fitted ({time.time() - t1:.1f}s)")
    ic("Part A units: (organisation, checkpoint t) on E10's grid (dev 11, test 7 checkpoints); baseline = the organisation's "
       "PRs opened [t-70d, t-14d) and closed before t (no lanes in Part A, so 'non-lane' = all), >= 50 required; outcome = "
       "fail among its PRs opened in [t, min(t+14d, period end)), >= 10 required (the last interval is cut at the period end, "
       "as E10). Exposure n_next x (x_base + 0.5)/(n_base + 1) with the final label. R_L(7), R_N*(7) and R_G(7) are evaluated "
       "at d = t. R_N* weights R_N(7, a) by the organisation's baseline-window PRs of product a.")
    ic("Part A model: statsmodels GLM Poisson (log link) with offset log(exposure), cov_type='cluster' grouped by "
       "organisation (statsmodels' default small-sample correction). p-values are two-sided z tests; H1 needs beta_N > 0 and "
       "p < 0.05. Each period is fitted separately. (iii) adds one dummy per checkpoint (first dropped). (iv) uses fail_other "
       "for the outcome, the baseline and every k-day failure in the signals. (ii) uses k = 3 for R_L, R_N and R_G. The "
       "end-trimmed sensitivity cuts the test outcome windows at 2026-03-17; K = 2/10 change the pseudo-count of all three "
       "signals; the drop sensitivity hides 6.4% of PRs from R_N and R_G only.")

    def pa_clean(d):
        return {pn: {k_: v_ for k_, v_ in x.items() if k_ != "_df"} for pn, x in d.items()}

    def h1(pa, pn):
        c = pa[pn]["coefficients"]["log_R_N"]
        return {"claim": "Part A primary: beta_N > 0 with cluster-robust p < 0.05",
                "numbers": {"beta_N": c["beta"], "ci95": c["ci95"], "p": c["p"], "IRR": c["IRR"], "beta_L": pa[pn]["coefficients"]["log_R_L"]["beta"],
                            "p_L": pa[pn]["coefficients"]["log_R_L"]["p"], "n_units": pa[pn]["n_units"], "n_orgs": pa[pn]["n_orgs"]},
                "met": bool(c["beta"] > 0 and c["p"] < 0.05)}

    def reading(H):
        h = {k_: H[k_]["met"] for k_ in ("H1", "H2", "H3", "H4")}
        if all(h.values()):
            return "H1-H4 hold: a data network effect for drift (pre-declared reading)."
        if h["H1"] and not (h["H2"] or h["H3"] or h["H4"]):
            return "H1 holds and H2-H4 fail: shared shocks exist but are too small or too slow, relative to local ones, to matter for lanes."
        if not h["H1"]:
            return ("H1 fails: drift is local (pre-declared reading); a vendor's network adds nothing to drift detection here. "
                    + ("" if not (h["H2"] or h["H3"] or h["H4"]) else "Mixed: " + ", ".join(k_ for k_ in ("H2", "H3", "H4") if h[k_]) + " nonetheless met."))
        return "Mixed, not one of the pre-declared readings: met " + ", ".join(k_ for k_, x in h.items() if x) + "; failed " + ", ".join(k_ for k_, x in h.items() if not x) + "."

    HYP = {"status": "exploratory: both periods were used in earlier studies; evaluated mechanically per period, medians over 50 draws (Part B)"}
    for pn in P:
        key = ("main", "fail", pn)
        H = {"H1": h1(PA["primary"], pn), **hyps(key)}
        H["pre_declared_reading"] = reading(H)
        Hp = hyps(key, "primary")
        H["primary_draw_verdicts"] = {k_: Hp[k_]["met"] for k_ in ("H2", "H3", "H4", "H5")}
        H["per_draw"] = per_draw_counts(key)
        Hf = {"H1": h1(PA["iv_fail_other"], pn), **hyps(("main", "fail_other", pn))}
        Hf["pre_declared_reading"] = reading(Hf)
        HYP[pn] = {"primary": H, "secondary_label_fail_other": Hf}
        if not quick:
            log(pn, {k_: H[k_]["met"] for k_ in ("H1", "H2", "H3", "H4", "H5")})
    res["hypotheses"] = HYP

    # ---- sensitivities ----
    SENS = {}
    for tag in ("K2", "K10", "weekly", "drop"):
        SENS[tag] = {}
        for pn in P:
            pa = PAS.get(tag if tag != "drop" else "network_drops_6.4pct")
            H = {**({"H1": h1(pa, pn)} if pa is not None else {"H1": {"note": "not applicable (Part A has no update schedule); main H1 applies", **h1(PA["primary"], pn)}}),
                 **hyps((tag, "fail", pn))}
            H["per_draw"] = per_draw_counts((tag, "fail", pn))
            H["G6_c"] = CAL[(tag, "fail", pn)]["c"]
            SENS[tag][pn] = {k_: H[k_] for k_ in H}
    Ht = {"H1": h1(PAS["end_trimmed_test"], "test"), **hyps(("trim", "fail", "test"))}
    Ht["per_draw"] = per_draw_counts(("trim", "fail", "test"))
    SENS["end_trimmed"] = {"test": Ht, "note": "evaluation over PRs opened 2026-01-01..2026-03-16; lanes from the main runs; G6 keeps the main c, so coverage is not exactly matched"}
    res["sensitivities"] = {"note": "label fail; hypotheses H1-H5 re-evaluated; see implementation_choices", **SENS}

    # ---- Part A output ----
    res["part_A"] = {"model": "log E[x_next] = log(n_next p_base) + b0 + b_L log R_L(7) + b_N log R_N*(7); Poisson GLM, cluster-robust by organisation",
                     "glm_selfcheck_simulated": glm_selfcheck(),
                     "primary": pa_clean(PA["primary"]), "secondary": {k_: pa_clean(v_) for k_, v_ in PA.items() if k_ != "primary"},
                     "sensitivities": {k_: pa_clean(v_) for k_, v_ in PAS.items()}}

    # ---- Part B aggregates ----
    AGG = {}
    for (tag, lb, pn), d_ in STORE.items():
        AGG.setdefault(tag, {}).setdefault(lb, {})[pn] = {}
        for vn, lst in d_.items():
            if not lst:
                continue
            gs = P[pn]["groups"] if tag == "main" else {g: None for g in ("focal", "all", "H5 below median volume", "H5 above median volume")}
            AGG[tag][lb][pn][vn] = {g: {m: summarize(getv((tag, lb, pn), vn, m, g)) for m in lst[0]["agg"][g]} for g in gs if lst[0]["agg"].get(g) is not None}
    # targeting ratios
    TRS = {}
    pairs = [("G4", "G2"), ("G3", "G1"), ("G4", "G6"), ("G4", "G5"), ("G6", "G2"), ("G5", "G2"), ("G7", "G2"), ("G3", "G2")] + [(x, "G0") for x in VN if x != "G0"]
    for (tag, lb, pn) in STORE:
        key = (tag, lb, pn)
        o_ = {}
        for x, y in pairs:
            m = tr(stat(key, x, "pooled_escapes_per_1000"), stat(key, y, "pooled_escapes_per_1000"), stat(key, x, "pooled_coverage"), stat(key, y, "pooled_coverage"))
            pd_ = [tr(a, b, c, d)["TR"] for a, b, c, d in zip(getv(key, x, "pooled_escapes_per_1000"), getv(key, y, "pooled_escapes_per_1000"),
                                                             getv(key, x, "pooled_coverage"), getv(key, y, "pooled_coverage"))]
            pdd = [z for z in pd_ if z is not None]
            o_[f"{x} vs {y}"] = {**m, "TR_per_draw_median": float(np.median(pdd)) if pdd else None, "TR_defined_draws": len(pdd)}
        TRS.setdefault(tag, {}).setdefault(lb, {})[pn] = o_
    # drift-escape anatomy
    DR = {}
    for (tag, lb, pn) in STORE:
        key = (tag, lb, pn); lst = STORE[key]
        per = {vn: {"escapes_focal": [], "escapes_in_G0_drift_cells": [], "escapes_in_G0_drift_cells_G0_over_orgs": [], "escapes_G0_over_orgs": [],
                    "own_drift_escapes": []} for vn in VN}
        for i in range(len(lst["G0"])):
            c0 = lst["G0"][i]["cells"]; d0, l0 = classify(c0)
            Nn = c0["n"].sum(1); over0 = c0["esc"].sum(1) > B0 * Nn / 1000.0
            for vn in VN:
                cx = lst[vn][i]["cells"]; dx, _ = classify(cx)
                per[vn]["escapes_focal"].append(float(cx["esc"].sum()))
                per[vn]["escapes_in_G0_drift_cells"].append(float((cx["esc"] * d0).sum()))
                per[vn]["escapes_in_G0_drift_cells_G0_over_orgs"].append(float((cx["esc"] * d0)[over0].sum()))
                per[vn]["escapes_G0_over_orgs"].append(float(cx["esc"][over0].sum()))
                per[vn]["own_drift_escapes"].append(float((cx["esc"] * dx).sum()))
        o_ = {vn: {k_: summarize(v_) for k_, v_ in d_.items()} for vn, d_ in per.items()}
        for vn in VN:
            rem = [a - b for a, b in zip(per["G0"]["escapes_in_G0_drift_cells"], per[vn]["escapes_in_G0_drift_cells"])]
            remo = [a - b for a, b in zip(per["G0"]["escapes_in_G0_drift_cells_G0_over_orgs"], per[vn]["escapes_in_G0_drift_cells_G0_over_orgs"])]
            o_[vn]["G0_drift_escapes_removed"] = summarize(rem); o_[vn]["G0_drift_escapes_removed_in_G0_over_orgs"] = summarize(remo)
        c0 = lst["G0"][0]["cells"]; d0, l0 = classify(c0)
        Nn = c0["n"].sum(1); over0 = c0["esc"].sum(1) > B0 * Nn / 1000.0
        e0 = c0["esc"][over0]
        o_["G0_primary_draw_reasons_realized_over_focal"] = {
            "n_orgs": int(over0.sum()), "orgs": [str(onames[o]) for o in cell_orgs[pn][over0]], "escapes": int(e0.sum()),
            "drift": int((e0 * d0[over0]).sum()), "lane draw": int((e0 * l0[over0]).sum()), "neither": int((e0 * (~d0 & ~l0)[over0]).sum())}
        DR.setdefault(tag, {}).setdefault(lb, {})[pn] = o_
    ic("Drift cells: (focal organisation, 14-day period) where the failure rate (label of the run) of the eligible reviewed "
       "(non-lane) PRs opened in the period exceeds the bound in force (lane-weighted U_t x G over the period's lane PRs; for "
       "G0 this is E10's U_t x R_t), as E10's per-period rule. 'Escapes in G0 drift cells' counts each variant's escapes in "
       "the cells G0 (E10) classifies as drift on the same draw; 'removed' = G0's minus the variant's. 'Own drift escapes' "
       "applies the rule to the variant's own lanes and bound. Realized-over = escapes > B x N / 1000.")

    # ---- per-organisation tables (focal, main) ----
    ORG = {}
    for lb in ("fail",):
        for pn in P:
            key = ("main", lb, pn); ORG[pn] = {}
            tabl = list(P[pn]["tab"])
            for o in P[pn]["focal"]:
                j = tabl.index(o); Nf = float(P[pn]["N"][o]); nm = str(onames[o])
                ORG[pn][nm] = {"n_prs": int(Nf)}
                for vn in VN:
                    lst = STORE[key][vn]
                    lane = np.array([d_["org"]["lane"][j] for d_ in lst]); es = np.array([d_["org"]["esc"][j] for d_ in lst])
                    pv = np.where(es > 0, poisson.sf(es - 1, B0 * Nf / 1000.0), 1.0)
                    ORG[pn][nm][vn] = {"primary": {"n_lane": int(lane[0]), "coverage": lane[0] / Nf, "escapes": int(es[0]), "escapes_per_1000": 1000 * es[0] / Nf,
                                                   "realized_over_B": bool(es[0] > B0 * Nf / 1000), "poisson_p": float(pv[0]), "significantly_over_B": bool(pv[0] < rl.ALPHA)},
                                       "over_draws": {"coverage_median": float(np.median(lane / Nf)), "coverage_p05": float(np.percentile(lane / Nf, 5)),
                                                      "coverage_p95": float(np.percentile(lane / Nf, 95)), "escapes_per_1000_median": float(np.median(1000 * es / Nf)),
                                                      "escapes_per_1000_p05": float(np.percentile(1000 * es / Nf, 5)), "escapes_per_1000_p95": float(np.percentile(1000 * es / Nf, 95)),
                                                      "mean_escapes": float(es.mean()), "allowed_escapes": B0 * Nf / 1000,
                                                      "share_draws_realized_over_B": float(np.mean(es > B0 * Nf / 1000)), "share_draws_significantly_over_B": float(np.mean(pv < rl.ALPHA))}}
    # ---- cases: nodetool-ai, vm0-ai ----
    CASES = {}
    a_t, b_t = P["test"]["ev"]
    RLfull = {}
    for vn, k_ in (("G3", 7), ("G4", 3)):
        arr = np.full(n, np.nan)
        for pn in P:
            a, b_ = P[pn]["ev"]; arr[a:b_] = PRIM[("fail", pn, vn)]["r"]["RL"]
        RLfull[k_] = arr
    for nm in ("nodetool-ai", "vm0-ai"):
        o = int(np.flatnonzero(onames == nm)[0])
        CASES[nm] = {}
        for pn in P:
            if o not in set(P[pn]["focal"].tolist()):
                continue
            fi = int(np.flatnonzero(P[pn]["focal"] == o)[0])
            a, b_ = P[pn]["ev"]; st = P[pn]["start"]
            mo = og[a:b_] == o
            per_ix = ((cr[a:b_] - st) // STEP)
            rows = {}
            for vn in VN:
                cs = STORE[("main", "fail", pn)][vn][0]["cells"]
                Gv = PRIM[("fail", pn, vn)]["r"]["G"]
                rr = []
                for q in range(P[pn]["nper"]):
                    mq = mo & (per_ix == q)
                    lane_q = cs["lane"][fi, q]
                    rr.append({"period_start": ac.day(st + q * STEP), "n_prs": int(cs["n"][fi, q]), "n_lane": int(lane_q), "escapes": int(cs["esc"][fi, q]),
                               "reviewed_eligible_fail_per_pr": float(cs["rev_x"][fi, q] / cs["rev_n"][fi, q]) if cs["rev_n"][fi, q] else None,
                               "bound_in_force_lane_weighted": float(cs["bsum"][fi, q] / lane_q) if lane_q else None,
                               "G_median": float(np.nanmedian(Gv[mq])) if np.isfinite(Gv[mq]).any() else None,
                               "G_max": float(np.nanmax(Gv[mq])) if np.isfinite(Gv[mq]).any() else None})
                rows[vn] = {"primary_draw_periods": rr, **ORG[pn][nm][vn]}
            sig = []
            for q in range(P[pn]["nper"]):
                mq = np.flatnonzero(mo & (per_ix == q)) + a
                if not len(mq):
                    continue
                sig.append({"period_start": ac.day(st + q * STEP),
                            **{f"{lab}_median": float(np.median(arr[mq])) for lab, arr in (("R_N(3)", NET["main"]["fail"]["N"]), ("R_N(7)", NET["main"]["fail"]["N7"]),
                                                                                           ("R_P(3)", NET["main"]["fail"]["P"]), ("R_G(3)", NET["main"]["fail"]["G"]),
                                                                                           ("R_L(3) under G4", RLfull[3]), ("R_L(7) under G3", RLfull[7]))},
                            **{f"{lab}_max": float(np.max(arr[mq])) for lab, arr in (("R_N(3)", NET["main"]["fail"]["N"]), ("R_L(3) under G4", RLfull[3]))}})
            prods = {str(anames[a_]): int(((og[a:b_] == o) & (agt[a:b_] == a_)).sum()) for a_ in range(npd) if ((og[a:b_] == o) & (agt[a:b_] == a_)).any()}
            CASES[nm][pn] = {"products_in_period": prods, "signals_primary_draw_by_period": sig, "variants": rows}
    res["part_B"] = {
        "design": {"B": B0, "pi": PI0, "s_max": S_MAX, "n_min_window": NMIN_WIN, "probation_first_prs": rl.PROB_FIRST, "K": G_K, "seeds": [seeds[0], seeds[-1]],
                   "variants": {vn: {**{k_: v_ for k_, v_ in VARIANTS[vn].items()}} for vn in VN}, "secondary_label": "fail_other"},
        "G6_c": {f"{t_} {lb} {pn}": v_ for (t_, lb, pn), v_ in CAL.items()},
        "aggregates": AGG, "targeting_ratios": TRS, "drift_escape_anatomy": DR, "organisations_focal_label_fail": ORG, "cases": CASES}
    ev("Part B tables built")

    # ---- leakage tests ----
    t1 = time.time()
    LT = {}
    rng = np.random.default_rng(20261210)
    datF = dict(dat); datF["fk"] = LB["fail"]["fk"]
    F0 = LB["fail"]["fail"]
    checks = [("R_N(7)", "N", 7, NET["main"]["fail"]["N7"], None, 0), ("R_N(3)", "N", 3, NET["main"]["fail"]["N"], None, 0),
              ("R_G(3)", "G", 3, NET["main"]["fail"]["G"], None, 0), ("R_P(3)", "N", 3, NET["main"]["fail"]["P"], None, PLACEBO),
              ("R_L(7) under G3 lanes", "L", 7, RLfull[7], ~PRIM[("fail", "dev", "G3")]["r"]["lane"] & ~PRIM[("fail", "test", "G3")]["r"]["lane"], 0),
              ("R_L(3) under G4 lanes", "L", 3, RLfull[3], ~PRIM[("fail", "dev", "G4")]["r"]["lane"] & ~PRIM[("fail", "test", "G4")]["r"]["lane"], 0)]
    # the two periods' lanes never overlap in time windows that matter: dev lanes end 2025-12-31, test windows read
    # dev-period PRs only as history, and test's R_L reads lane flags of PRs opened >= 2025-12-15; see implementation choice
    # (a) exhaustive scramble on every evaluation day
    la = {c_[0]: {"days": 0, "values": 0, "mismatches": 0, "max_abs_diff": 0.0} for c_ in checks}
    for pn, pp in PERIODS.items():
        for d in range(int(pp["start"]), int(pp["end"]), DAY):
            a, b_ = int(np.searchsorted(cr, d)), int(np.searchsorted(cr, d + DAY))
            if a == b_:
                continue
            qd, qt = eval_times(cr[a:b_], pp["start"], pp["end"], "daily")
            for name, mode, k, arr, keep, shift in checks:
                if mode == "L" and keep is not None:
                    keep_ = ~PRIM[("fail", pn, "G3" if k == 7 else "G4")]["r"]["lane"]
                else:
                    keep_ = None
                de = d - shift
                tk, tc = de - k * DAY, de
                cr2, cl2, F2 = cr.copy(), cl.copy(), F0.copy()
                fut = cr >= tk
                cr2[fut] = cr[fut] + rng.integers(0, 30 * DAY, fut.sum())
                F2[fut] = rng.random(fut.sum()) < 0.5
                cl2[fut] = cr2[fut] + rng.integers(0, 60 * DAY, fut.sum())
                lat = (cl >= tc) & ~fut
                F2[lat] = rng.random(lat.sum()) < 0.5
                cl2[lat] = tc + rng.integers(0, 60 * DAY, lat.sum())
                d2 = {"cr": cr2, "cl": cl2, "og": og, "agt": agt, "npd": npd, "fk": {k: F2 & ((cl2 - cr2) <= k * DAY)}}
                vals = signal(d2, qd - shift, qt - shift, og[a:b_], agt[a:b_], k, G_K, mode, keep=keep_)
                ref = arr[a:b_]
                la[name]["days"] += 1; la[name]["values"] += int(b_ - a)
                la[name]["mismatches"] += int((vals != ref).sum())
                la[name]["max_abs_diff"] = max(la[name]["max_abs_diff"], float(np.max(np.abs(vals - ref))))
    LT["a_scramble_every_day"] = {"what": "for every evaluation day d of both periods and each signal, PRs opened at or after d_eval - k get random "
                                          "later opening times, random labels and random closing times, and PRs closed at or after d_eval get random "
                                          "labels and random later closing times (d_eval = d, or d - 56 days for R_P); the signal of every PR opened "
                                          "on day d is recomputed and compared exactly with the value used in the runs (R_L: the primary-draw "
                                          "in-run values of G3 and G4, with those runs' lane flags)",
                                  "results": la, "passed": all(x["mismatches"] == 0 for x in la.values())}
    log("leak (a)", {k_: v_["mismatches"] for k_, v_ in la.items()}, f"{time.time() - t1:.0f}s")
    # (b) leave-one-organisation-out
    orgs_b = sorted(set(P["dev"]["focal"].tolist()) | set(P["test"]["focal"].tolist()))
    pool = np.setdiff1d(np.union1d(P["dev"]["active"], P["test"]["active"]), orgs_b)
    orgs_b += rng.choice(pool, 20, replace=False).tolist()
    lb_ = {"orgs": len(orgs_b), "values": 0, "mismatches": 0}
    for o in orgs_b:
        keepo = og != o
        d2 = {"cr": cr[keepo], "cl": cl[keepo], "og": og[keepo], "agt": agt[keepo], "npd": npd, "fk": {k: LB["fail"]["fk"][k][keepo] for k in (3, 7)}}
        for pn, pp in PERIODS.items():
            a, b_ = P[pn]["ev"]
            ix = np.flatnonzero(og[a:b_] == o) + a
            if not len(ix):
                continue
            qd, qt = eval_times(cr[ix], pp["start"], pp["end"], "daily")
            for name, mode, k, arr, keep, shift in checks[:4]:
                vals = signal(d2, qd - shift, qt - shift, og[ix], agt[ix], k, G_K, mode)
                lb_["values"] += len(ix); lb_["mismatches"] += int((vals != arr[ix]).sum())
    LT["b_focal_org_never_read"] = {"what": "R_N(7), R_N(3), R_G(3) and R_P(3) recomputed for every PR of an organisation from data with ALL of that "
                                            "organisation's PRs deleted; every focal organisation of both periods plus 20 random others",
                                    **lb_, "orgs_tested": [str(onames[o]) for o in orgs_b], "passed": lb_["mismatches"] == 0}
    # (c) truncation test on 20 random (organisation, day) pairs per period
    lc = []
    for pn, pp in PERIODS.items():
        a, b_ = P[pn]["ev"]
        ixs = rng.choice(np.arange(a, b_), 20, replace=False)
        for i in ixs:
            o = int(og[i]); d = int(pp["start"] + ((cr[i] - pp["start"]) // DAY) * DAY)
            m_day = np.flatnonzero((og[a:b_] == o) & (cr[a:b_] >= d) & (cr[a:b_] < d + DAY)) + a
            qd, qt = eval_times(cr[m_day], pp["start"], pp["end"], "daily")
            row = {"period": pn, "org": str(onames[o]), "day": ac.day(d), "n_prs_that_day": int(len(m_day))}
            for k, nmN, arrN, vnL in ((7, "R_N(7)", NET["main"]["fail"]["N7"], "G3"), (3, "R_N(3)", NET["main"]["fail"]["N"], "G4")):
                kp = cr < d - k * DAY
                cl2 = np.where(cl >= d, np.int64(1) << 62, cl)[kp]
                F2 = np.where(cl >= d, False, F0)[kp]
                cr2 = cr[kp]
                d2 = {"cr": cr2, "cl": cl2, "og": og[kp], "agt": agt[kp], "npd": npd, "fk": {k: F2 & ((cl2 - cr2) <= k * DAY)}}
                vN = signal(d2, qd, qt, og[m_day], agt[m_day], k, G_K, "N")
                vL = signal(d2, qd, qt, og[m_day], agt[m_day], k, G_K, "L", keep=~PRIM[("fail", pn, vnL)]["r"]["lane"][kp])
                row[nmN] = {"original": float(arrN[m_day][0]), "truncated": float(vN[0]), "identical": bool(np.array_equal(vN, arrN[m_day]))}
                row[f"R_L({k}) under {vnL}"] = {"original": float(RLfull[k][m_day][0]), "truncated": float(vL[0]), "identical": bool(np.array_equal(vL, RLfull[k][m_day]))}
            lc.append(row)
    LT["c_truncation_20_pairs_per_period"] = {"what": "copy of the data without every PR opened at or after d - k and without the label (and closing time) "
                                                       "of every PR closed at or after d; R_L and R_N recomputed for the organisation's PRs that day",
                                               "pairs": lc, "passed": all(all(v_["identical"] for k_, v_ in r_.items() if isinstance(v_, dict)) for r_ in lc)}
    # naive reference: explicit masks per PR, independent of the sorted-cumsum implementation
    nv = {"prs": 0, "mismatches": 0, "max_abs_diff": 0.0}
    for pn, pp in PERIODS.items():
        a, b_ = P[pn]["ev"]
        for i in rng.choice(np.arange(a, b_), 100, replace=False):
            o, a_ = int(og[i]), int(agt[i])
            d = int(pp["start"] + ((cr[i] - pp["start"]) // DAY) * DAY); t = int(pp["start"] + ((cr[i] - pp["start"]) // STEP) * STEP)
            lane3 = PRIM[("fail", pn, "G4")]["r"]["lane"]
            for name, k, dd, tt, sel, ref in (("R_N(3)", 3, d, t, (og != o) & (agt == a_), NET["main"]["fail"]["N"][i]),
                                              ("R_N(7)", 7, d, t, (og != o) & (agt == a_), NET["main"]["fail"]["N7"][i]),
                                              ("R_P(3)", 3, d - PLACEBO, t - PLACEBO, (og != o) & (agt == a_), NET["main"]["fail"]["P"][i]),
                                              ("R_G(3)", 3, d, t, og != o, NET["main"]["fail"]["G"][i]),
                                              ("R_L(3) under G4", 3, d, t, (og == o) & ~lane3, RLfull[3][i])):
                fk_ = LB["fail"]["fk"][k]
                rec = sel & (cr >= dd - (14 + k) * DAY) & (cr < dd - k * DAY)
                base = sel & (cr >= tt - LAG - WINDOW) & (cr < tt - LAG) & (cl < tt)
                pb = fk_[base].sum() / base.sum() if base.sum() else 0.0
                val = (fk_[rec].sum() + G_K) / (rec.sum() * pb + G_K)
                nv["prs"] += 1
                nv["mismatches"] += int(not np.isclose(val, ref, rtol=1e-12, atol=0))
                nv["max_abs_diff"] = max(nv["max_abs_diff"], abs(float(val) - float(ref)))
    LT["naive_reference_check"] = {"what": "R_N(3), R_N(7), R_P(3), R_G(3) and in-run R_L(3) (G4, primary draw) for 100 random PRs per period, "
                                           "recomputed with explicit boolean masks over the raw arrays", **nv, "passed": nv["mismatches"] == 0}
    LT["in_run_R_L_equals_signal_function"] = {"note": "the (a) test compares the R_L values computed inside the closed-loop runs (G3 k=7, G4 k=3, primary draw) "
                                                       "with the stand-alone signal function on scrambled data; equality also shows the in-run guard reads only "
                                                       "lane flags of PRs opened before d - k"}
    res["leakage_tests"] = LT
    ev(f"leakage tests done ({time.time() - t1:.0f}s): naive {LT['naive_reference_check']['passed']}, a {LT['a_scramble_every_day']['passed']}, b {LT['b_focal_org_never_read']['passed']}, c {LT['c_truncation_20_pairs_per_period']['passed']}")

    # ---- descriptive part ----
    w0, w1 = TS("2025-08-01"), TS("2026-04-01")
    m = (cr >= w0) & (cr < w1)
    wk = (cr - w0) // (7 * DAY)
    nw = int(wk[m].max()) + 1
    cnt = np.bincount(og[m], minlength=no)
    top10 = np.argsort(-cnt, kind="stable")[:10]
    f7 = LB["fail"]["fk"][7]
    DESC = {"weeks": [ac.day(w0 + i * 7 * DAY) for i in range(nw)], "last_week_days": int((w1 - (w0 + (nw - 1) * 7 * DAY)) // DAY),
            "top10_orgs": [str(onames[o]) for o in top10], "series": {}}
    for a_ in range(npd):
        DESC["series"][str(anames[a_])] = {}
        for lab_, mm in (("all", m & (agt == a_)), ("without_top10", m & (agt == a_) & ~np.isin(og, top10))):
            nn = np.bincount(wk[mm], minlength=nw).astype(float); xx = np.bincount(wk[mm & f7], minlength=nw).astype(float)
            cps = binseg(xx, nn)
            segs = []
            bnd = [0] + [c_[0] for c_ in cps] + [nw]
            for s0, s1 in zip(bnd[:-1], bnd[1:]):
                segs.append({"from": DESC["weeks"][s0], "weeks": s1 - s0, "n": int(nn[s0:s1].sum()), "rate": float(xx[s0:s1].sum() / nn[s0:s1].sum()) if nn[s0:s1].sum() else None})
            DESC["series"][str(anames[a_])][lab_] = {"n": nn.astype(int).tolist(), "x7": xx.astype(int).tolist(),
                                                     "rate": [float(x / y) if y else None for x, y in zip(xx, nn)],
                                                     "change_points": [{"week_starting": DESC["weeks"][j], "loglik_gain": float(g)} for j, g in cps],
                                                     "segments": segs}
    DESC["method"] = ("weekly bins from 2025-08-01 (the last bin has 5 days); 7-day failure = fail and closed within 7 days of "
                      "opening, by opening week; binary segmentation on a Poisson rate (exposure = PRs), a split is kept if its "
                      "log-likelihood gain exceeds log(T) (BIC with a rate and a location per change point), minimum segment 2 "
                      "weeks; top 10 = the 10 organisations with most PRs opened 2025-08-01..2026-03-31 (all products)")
    DESC["public_release_dates"] = "not collected (the optional web search was not run); no external date is used"
    res["descriptive"] = DESC

    res["implementation_choices"] = IMPLEMENTATION_CHOICES
    res["changes_after_test"] = CHANGES_AFTER_TEST
    plog["before_this_run"] = PRE_RUN_LOG
    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1),
                      "section_seconds": {k_: round(v_, 1) for k_, v_ in tprof.items()}}
    with open(outf, "w") as fh:
        fh.write(ac.dumps(ac.js(res)) + "\n")
    log("wrote", outf)


if __name__ == "__main__":
    main()
