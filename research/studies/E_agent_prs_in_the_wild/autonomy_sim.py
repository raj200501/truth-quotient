"""E6b simulation study: escape-budget fast-lane controllers on synthetic PR streams with known failure probabilities.

Pre-registered in E6b_PREREG.md, section "Simulation study". Every synthetic PR i has a known failure probability p_i
and its outcome is Bernoulli(p_i). A period's EXPECTED escapes per 1,000 PRs (sum of p_i over unaudited fast-lane PRs
opened in the period, divided by all PRs opened in it, x 1000) is therefore known exactly: budget violations are
ground truth, not estimates.

Calibration, AIDev dev period only (PRs created 2025-08-01 to 2025-12-31, plus their history):
  - deployment (agent product x repository) arrival: Poisson, rate = deployments whose first PR falls in dev, per day;
  - per-deployment PR process: a share of one-PR deployments; the others open PRs as a Poisson process whose daily
    rate is log-normal, during an exponential lifetime (maximum likelihood on dev arrivals, censored at Dec 31);
  - per-deployment failure probability per PR p_d: beta, method of moments on deployments with >= 5 dev PRs, with the
    binomial sampling variance removed;
  - feedback: a failing PR always has human feedback (as in the data); a clean PR gets feedback with a per-deployment
    probability q_d (beta, same method), tied to p_d by a Gaussian copula matched to the split-half correlation;
  - close delay: empirical quantiles by outcome class (failing; clean with feedback; no feedback). Failing PRs are slower.
Generator: the deployment population is drawn from its steady state, 60 days of history are imported (full review),
then the controller runs for 182 days (13 checkpoints, 13 periods of 14 days). Products are 4 synthetic labels with
equal expected shares (the pre-registered calibration does not cover products). The same base draws (deployments, PR
times, uniforms) are reused across scenarios and controllers of a replication (common random numbers).
Scenarios (t = days since the controller start):
  S0 stationary; S1 product 0 (about 25% of PRs): p x 2.5 for PRs opened from day 70; S2 deployments that arrive after
  the start: p x 1.5 (mean risk 1.5x incumbents); S3 population-wide p x (1 + 0.5 min(t/90, 1)) from day 0.
Controllers at B = 2.5 escapes per 1,000 PRs and pi = 10%:
  - E6 per-lane frozen design (tau 2.5%, f_fb, lag 14, nmin 500), run with certified_autonomy.simulate itself;
  - CERT/none/off and the E6b design selected on dev (results/autonomy_controller.json, key "selection").
Metrics per scenario x controller (Monte Carlo standard errors over replications): probability that a period's expected
escapes per 1,000 exceed B; long-run expected escapes per 1,000; coverage; lock-out (share of checkpoints with the lane
closed); also realized escapes and audit share.
Output: results/autonomy_sim.json
"""
import json, os, sys, time, importlib, inspect
for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")   # one core: the machine is shared
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import optimize  # noqa: E402
from scipy.stats import beta as beta_dist, norm  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import certified_autonomy as ca  # noqa: E402  (published E6 controller, used as is)

DAY = ca.DAY
STEP = ca.STEP
SD, ED = ca.TS("2025-08-01"), ca.TS("2026-01-01")
DEV_DAYS = (ED - SD) / DAY
HIST_DAYS, EVAL_DAYS = 60, 182
N_CKPT = EVAL_DAYS // 14
B = 2.5            # escape budget per 1,000 PRs
PI = 0.10          # sentinel audit rate
N_PROD = 4
N_CAP = 20000      # cap on PRs per deployment in the generator (largest dev deployment: about 4,200 PRs in dev)
BURN_DAYS = 365    # deployments arrive from 365 days before the imported history (agent products are about a year old)
SCENARIOS = ["S0", "S1", "S2", "S3"]
LEVELS = np.linspace(0.0, 1.0, 201)
OUT_JSON = os.path.join(HERE, "results", "autonomy_sim.json")
CTRL_JSON = os.path.join(HERE, "results", "autonomy_controller.json")


# ------------------------------------------------------------------------------------------------------------------
# Calibration
# ------------------------------------------------------------------------------------------------------------------
def fit_pr_process(k, s, T):
    """Maximum likelihood for the per-deployment PR process, on deployments whose first PR falls in dev (censored at
    Dec 31). k = PRs after the first one observed by then, s = days from the first PR to the last one, T = days from
    the first PR to the censoring date.
    Model: a deployment opens N PRs in total. N - 1 is 0 with probability pi0 (one-PR deployments), otherwise
    ceil(exp(Z)) with Z ~ N(mu_n, sd_n^2) (heavy tail: many small deployments, a few large ones). After the first PR,
    PRs arrive as a Poisson process with daily rate lam, log(lam) ~ N(mu_r, sd_r^2), independent of N, until N are open.
    P(data | lam) = lam^k e^{-lam s} [P(N-1 = k) + P(N-1 > k) e^{-lam (T - s)}], integrated over log(lam) on a grid."""
    u = np.linspace(-12.0, 6.0, 901)
    du = u[1] - u[0]
    lam = np.exp(u)
    k = k.astype(float)
    LA = k[:, None] * u[None, :] - lam[None, :] * s[:, None]
    ma = LA.max(axis=1)
    A = np.exp(LA - ma[:, None])
    del LA
    LB = k[:, None] * u[None, :] - lam[None, :] * T[:, None]
    mb = LB.max(axis=1)
    Bm = np.exp(LB - mb[:, None])
    del LB
    pos = k >= 1
    lk = np.log(np.where(pos, k, 1.0))
    lkm1 = np.log(np.where(k >= 2, k - 1, 1.0))

    def n_terms(th):
        pi0, mu_n, sd_n = 1.0 / (1.0 + np.exp(-th[0])), th[1], np.exp(th[2])
        cdf_k = norm.cdf((lk - mu_n) / sd_n)
        cdf_km1 = np.where(k >= 2, norm.cdf((lkm1 - mu_n) / sd_n), 0.0)
        p_eq = np.where(pos, (1 - pi0) * np.maximum(cdf_k - cdf_km1, 1e-300), pi0)
        p_gt = np.where(pos, (1 - pi0) * np.maximum(norm.sf((lk - mu_n) / sd_n), 1e-300), 1 - pi0)
        return np.log(p_eq), np.log(p_gt)

    def nll(th):
        w = norm.pdf((u - th[3]) / np.exp(th[4])) / np.exp(th[4]) * du
        la = np.log(A @ w + 1e-300) + ma
        lb = np.log(Bm @ w + 1e-300) + mb
        le, lg = n_terms(th)
        return -float(np.logaddexp(la + le, lb + lg).sum())

    x0 = np.array([0.0, 1.0, np.log(1.5), -1.0, np.log(1.5)])
    r = optimize.minimize(nll, x0, method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-3, "maxiter": 6000,
                                                                  "maxfev": 6000})
    r = optimize.minimize(nll, r.x, method="Nelder-Mead", options={"xatol": 1e-5, "fatol": 1e-4, "maxiter": 6000,
                                                                   "maxfev": 6000})
    x = r.x
    return {"one_pr_share": float(1 / (1 + np.exp(-x[0]))), "log_count_mean": float(x[1]),
            "log_count_sd": float(np.exp(x[2])), "log_rate_mean": float(x[3]), "log_rate_sd": float(np.exp(x[4])),
            "neg_loglik": float(r.fun), "converged": bool(r.success), "n_deployments": int(len(k))}


def pr_process_moments(pp, rng, n=400000):
    """Monte Carlo moments of the fitted process (N capped at N_CAP PRs)."""
    one = rng.random(n) < pp["one_pr_share"]
    nm1 = np.where(one, 0, np.minimum(np.ceil(np.exp(pp["log_count_mean"] + pp["log_count_sd"] * rng.standard_normal(n))),
                                      N_CAP - 1))
    lam = np.exp(pp["log_rate_mean"] + pp["log_rate_sd"] * rng.standard_normal(n))
    life = np.where(nm1 > 0, nm1 / lam, 0.0)
    return {"expected_prs_per_deployment": float(1 + nm1.mean()), "median_rate_per_day": float(np.exp(pp["log_rate_mean"])),
            "median_active_days_2plus": float(np.median(life[nm1 > 0])), "count_cap": N_CAP}


def beta_mom(x, n, nmin=5):
    """Beta for a per-deployment probability, by the method of moments on deployments with >= nmin trials.
    Mean: pooled rate (so the PR-level rate matches). Between-deployment variance: variance of the observed rates
    minus the expected binomial sampling variance (shrinks the raw spread for sampling noise)."""
    keep = n >= nmin
    x, n = x[keep].astype(float), n[keep].astype(float)
    r = x / n
    mu = x.sum() / n.sum()
    mu_eq, s2, inv = r.mean(), r.var(ddof=1), (1.0 / n).mean()
    var_p = (s2 - mu_eq * (1 - mu_eq) * inv) / (1 - inv)
    conc = mu * (1 - mu) / var_p - 1.0
    return {"alpha": float(mu * conc), "beta": float((1 - mu) * conc), "mean": float(mu), "sd": float(np.sqrt(var_p)),
            "raw_sd_of_rates": float(np.sqrt(s2)), "unweighted_mean_of_rates": float(mu_eq),
            "n_deployments": int(keep.sum()), "min_trials": nmin}


def split_half_corr(D, rng, nmin=10):
    """Correlation of deployment failure-per-PR and clean-PR feedback rate, free of shared sampling noise: covariances
    across two random halves of each deployment's dev PRs (deployments with >= nmin PRs in each half)."""
    hlf = rng.random(len(D)) < 0.5
    agg = lambda d: d.groupby("dep").agg(n=("fail", "size"), x=("fail", "sum"), fb=("fb", "sum"))  # noqa: E731
    j = agg(D[hlf]).join(agg(D[~hlf]), lsuffix="_a", rsuffix="_b", how="inner")
    j = j[(j.n_a >= nmin) & (j.n_b >= nmin)]
    pa, pb = j.x_a / j.n_a, j.x_b / j.n_b
    qa = (j.fb_a - j.x_a) / (j.n_a - j.x_a).clip(lower=1)
    qb = (j.fb_b - j.x_b) / (j.n_b - j.x_b).clip(lower=1)
    cpq = 0.5 * (np.cov(pa, qb)[0, 1] + np.cov(pb, qa)[0, 1])
    return float(cpq / np.sqrt(np.cov(pa, pb)[0, 1] * np.cov(qa, qb)[0, 1])), int(len(j))


def copula_rho(bp, bq, target, rng, n=40000):
    """Gaussian-copula parameter whose induced Pearson correlation of (p_d, q_d) equals the target."""
    z = rng.standard_normal((2, n))
    p = beta_dist.ppf(norm.cdf(z[0]), bp["alpha"], bp["beta"])

    def corr(rho):
        q = beta_dist.ppf(norm.cdf(rho * z[0] + np.sqrt(1 - rho ** 2) * z[1]), bq["alpha"], bq["beta"])
        return np.corrcoef(p, q)[0, 1]
    return float(optimize.brentq(lambda r: corr(r) - target, -0.95, 0.95, xtol=1e-4))


def calibrate(X):
    t0 = time.time()
    cr = X.created_t.values
    dev = (cr >= SD) & (cr < ED)
    H = X[cr < ED]
    first = H.groupby("dep").created_t.min()
    arr = first[first >= SD]
    months = pd.to_datetime(arr.values, unit="s").to_period("M").astype(str)
    cal = {"dev_period": "2025-08-01 to 2025-12-31", "n_dev_prs": int(dev.sum()),
           "n_deployments_active_in_dev": int(X.dep[dev].nunique())}
    # deployment arrival
    cal["arrival"] = {"model": "Poisson, constant rate (stationary)",
                      "new_deployments_per_day": float(len(arr) / DEV_DAYS), "n_new_deployments": int(len(arr)),
                      "per_month": {m: int(c) for m, c in pd.Series(months).value_counts().sort_index().items()}}
    # per-deployment PR process (dev arrivals, censored at Dec 31)
    g = H[H.dep.isin(arr.index)].groupby("dep").created_t.agg(["min", "max", "size"])
    k = g["size"].values - 1
    s = (g["max"].values - g["min"].values) / DAY
    T = (ED - g["min"].values) / DAY
    fit = fit_pr_process(k, s, T)
    fit.update(pr_process_moments(fit, np.random.default_rng(7)))
    fit["long_run_prs_per_day"] = float(cal["arrival"]["new_deployments_per_day"] * fit["expected_prs_per_deployment"])
    fit["observed_dev_prs_per_day"] = float(dev.sum() / DEV_DAYS)
    fit["observed_span_days_median_2plus"] = float(np.median(s[k >= 1]))
    cal["pr_process"] = fit
    # failure and feedback probabilities per deployment (dev PRs)
    D = pd.DataFrame({"dep": X.dep.values[dev], "fail": X.fail.values[dev].astype(int),
                      "fb": X.has_human_feedback.values[dev].astype(int)})
    G = D.groupby("dep").agg(n=("fail", "size"), x=("fail", "sum"), fb=("fb", "sum"))
    cal["failure_beta"] = beta_mom(G.x.values, G.n.values)
    cal["clean_feedback_beta"] = beta_mom((G.fb - G.x).values, (G.n - G.x).values)
    rng = np.random.default_rng(20251231)
    r_t, n_t = split_half_corr(D, rng)
    cal["copula"] = {"target_corr_p_q": r_t, "n_deployments": n_t,
                     "rho": copula_rho(cal["failure_beta"], cal["clean_feedback_beta"], r_t, rng)}
    cal["dev_rates"] = {"fail_per_pr": float(D.fail.mean()), "feedback_rate": float(D.fb.mean()),
                        "fail_given_feedback": float(D.fail.sum() / D.fb.sum())}
    # close delay by outcome class
    dly = np.clip((X.closed_t.values[dev] - cr[dev]) / DAY, 0, None)
    fl, fb = X.fail.values[dev].astype(bool), X.has_human_feedback.values[dev].astype(bool)
    cls = np.where(fl, 0, np.where(fb, 1, 2))
    names = ["failing", "clean_with_feedback", "no_feedback"]
    cal["close_delay_days"] = {"levels": "201 equally spaced quantile levels 0..1; sampled by linear interpolation"}
    for c, nm in enumerate(names):
        d = dly[cls == c]
        cal["close_delay_days"][nm] = {"n": int(len(d)), "median": float(np.median(d)), "mean": float(d.mean()),
                                       "share_over_7d": float((d > 7).mean()), "share_over_14d": float((d > 14).mean()),
                                       "quantiles": [round(float(v), 5) for v in np.quantile(d, LEVELS)]}
    cal["fit_seconds"] = round(time.time() - t0, 1)
    return cal


def fit_check(cal, rng, reps=20):
    """Goodness of fit: PR counts of deployments that arrive in a 153-day window (counted up to its end), observed
    (dev) vs the fitted model; and the median span from first to last PR among deployments with >= 2 PRs."""
    pp = cal["pr_process"]
    bins = [(1, 1), (2, 4), (5, 19), (20, 99), (100, 999), (1000, 10 ** 9)]
    out, spans = [], []
    for _ in range(reps):
        n = rng.poisson(cal["arrival"]["new_deployments_per_day"] * DEV_DAYS)
        D = DEV_DAYS - rng.uniform(0, DEV_DAYS, n)
        nm1 = np.where(rng.random(n) < pp["one_pr_share"], 0,
                       np.minimum(np.ceil(np.exp(pp["log_count_mean"] + pp["log_count_sd"] * rng.standard_normal(n))), N_CAP - 1))
        lam = np.exp(pp["log_rate_mean"] + pp["log_rate_sd"] * rng.standard_normal(n))
        C = rng.poisson(np.minimum(lam * D, 1e7))
        obs = np.minimum(C, nm1)
        cnt = 1 + obs
        # time of the last observed PR: max of C uniforms, or the (N-1)-th of C uniform order statistics if N stops it
        full = C <= nm1
        span = np.where(obs == 0, 0.0, np.where(full, D * rng.random(n) ** (1.0 / np.maximum(C, 1)),
                                                D * rng.beta(np.maximum(nm1, 1), np.maximum(C - nm1 + 1, 1))))
        spans.append(np.median(span[obs > 0]))
        out.append([((cnt >= lo) & (cnt <= hi)).mean() for lo, hi in bins] +
                   [cnt[(cnt >= lo) & (cnt <= hi)].sum() / cnt.sum() for lo, hi in bins])
    return np.mean(out, axis=0), bins, float(np.mean(spans))


def observed_count_classes(X):
    cr = X.created_t.values
    H = X[cr < ED]
    first = H.groupby("dep").created_t.min()
    arr = first[first >= SD].index
    cnt = H[H.dep.isin(arr)].groupby("dep").size().values
    bins = [(1, 1), (2, 4), (5, 19), (20, 99), (100, 999), (1000, 10 ** 9)]
    return np.array([((cnt >= lo) & (cnt <= hi)).mean() for lo, hi in bins] +
                    [cnt[(cnt >= lo) & (cnt <= hi)].sum() / cnt.sum() for lo, hi in bins])


# ------------------------------------------------------------------------------------------------------------------
# Generator
# ------------------------------------------------------------------------------------------------------------------
def _first_order_stats(rng, C, kept, W):
    """Times of the first `kept` of C uniform points on [0, W] (deployments in one vector), via exponential spacings:
    U_(j) = S_j / (S_kept + Gamma(C + 1 - kept)), S_j = cumulative sum of Exp(1)."""
    tot = int(kept.sum())
    owner = np.repeat(np.arange(len(kept)), kept)
    e = rng.exponential(1.0, tot)
    cs = np.cumsum(e)
    start = np.r_[0, np.cumsum(kept)[:-1]]
    base = np.where(kept > 0, cs[np.maximum(start - 1, 0)] * (start > 0), 0.0)
    S = cs - base[owner]
    S_last = np.zeros(len(kept))
    np.add.at(S_last, owner, e)
    den = S_last + rng.gamma(np.maximum(C - kept + 1, 1).astype(float))
    return owner, S / den[owner] * W[owner]


def gen_base(cal, rng, burn=BURN_DAYS, scale=1.0):
    """One synthetic world: deployments and PR times over [-HIST_DAYS, EVAL_DAYS) days, plus the uniforms that turn
    per-PR failure probabilities into outcomes, feedback and close delays (shared by all scenarios and controllers)."""
    pp, bp, bq = cal["pr_process"], cal["failure_beta"], cal["clean_feedback_beta"]
    t_lo, t0, t1 = -HIST_DAYS - burn, -HIST_DAYS, EVAL_DAYS
    nd = rng.poisson(cal["arrival"]["new_deployments_per_day"] * scale * (t1 - t_lo))
    arr = np.sort(rng.uniform(t_lo, t1, nd))
    nm1 = np.where(rng.random(nd) < pp["one_pr_share"], 0,
                   np.minimum(np.ceil(np.exp(pp["log_count_mean"] + pp["log_count_sd"] * rng.standard_normal(nd))),
                              N_CAP - 1)).astype(np.int64)
    lam = np.exp(pp["log_rate_mean"] + pp["log_rate_sd"] * rng.standard_normal(nd))
    # later PRs that fell before the stream start (not imported), then those inside the stream
    pre = rng.poisson(np.minimum(lam * np.clip(t0 - arr, 0, None), 1e9))
    rem = np.maximum(nm1 - pre, 0)
    lo = np.maximum(arr, t0)
    W = t1 - lo
    C = rng.poisson(np.minimum(lam * W, 1e9))
    kept = np.minimum(C, rem)
    owner, tt = _first_order_stats(rng, C, kept, W)
    first_in = arr >= t0
    dep = np.r_[np.nonzero(first_in)[0], owner]
    t = np.r_[arr[first_in], lo[owner] + tt]
    # deployment attributes: product label; (p_d, q_d) from the beta marginals tied by the Gaussian copula
    z1 = rng.standard_normal(nd)
    z2 = cal["copula"]["rho"] * z1 + np.sqrt(1 - cal["copula"]["rho"] ** 2) * rng.standard_normal(nd)
    p_d = beta_dist.ppf(norm.cdf(z1), bp["alpha"], bp["beta"])
    q_d = beta_dist.ppf(norm.cdf(z2), bq["alpha"], bq["beta"])
    prod = rng.integers(0, N_PROD, nd)
    n = len(t)
    return {"t": t, "dep": dep, "u": rng.random((3, n)), "p_d": p_d, "q_d": q_d, "prod": prod, "arr": arr,
            "n_deployments_in_stream": int(len(np.unique(dep)))}


def delay_quantile_table(cal):
    names = ["failing", "clean_with_feedback", "no_feedback"]
    return np.array([cal["close_delay_days"][nm]["quantiles"] for nm in names])


def scenario_stream(base, scen, Q):
    """Apply a scenario's risk multipliers, draw outcomes, feedback and close times, and build the PR table in the
    column layout of certified_autonomy.load() (sorted by created_t, then closed_t)."""
    t, dep = base["t"], base["dep"]
    mult = np.ones(len(t))
    if scen == "S1":
        mult[(base["prod"][dep] == 0) & (t >= 70)] = 2.5
    elif scen == "S2":
        mult[base["arr"][dep] >= 0] = 1.5
    elif scen == "S3":
        mult = 1.0 + 0.5 * np.clip(t / 90.0, 0.0, 1.0)
    p = np.minimum(base["p_d"][dep] * mult, 1.0)
    u_fail, u_fb, u_dly = base["u"]
    fail = u_fail < p
    fb = fail | (u_fb < base["q_d"][dep])
    cls = np.where(fail, 0, np.where(fb, 1, 2))
    delay = np.empty(len(t))
    for c in range(3):
        m = cls == c
        delay[m] = np.interp(u_dly[m], LEVELS, Q[c])
    created = np.round(t * DAY).astype(np.int64)
    closed = created + np.round(delay * DAY).astype(np.int64)
    o = np.lexsort((closed, created))
    X = pd.DataFrame({"dep": dep[o], "agt": base["prod"][dep][o], "created_t": created[o], "closed_t": closed[o],
                      "merged": np.zeros(len(t), bool), "has_human_feedback": fb[o], "fail": fail[o],
                      "c_assure": np.zeros(len(t), bool)})
    return X, p[o]


# ------------------------------------------------------------------------------------------------------------------
# Metrics (ground truth from the known p_i)
# ------------------------------------------------------------------------------------------------------------------
def run_metrics(X, p, inlane, audited, timeline):
    """Per-period expected escapes per 1,000 (sum of p_i over unaudited lane PRs opened in the period / all PRs opened
    in it x 1000), long-run expected escapes, coverage, lock-out share, realized escapes and audit share."""
    cr = X.created_t.values
    ev = (cr >= 0) & (cr < EVAL_DAYS * DAY)
    per = np.where(ev, cr // STEP, 0).astype(int)
    esc = inlane & ~audited & ev
    n_k = np.bincount(per[ev], minlength=N_CKPT)[:N_CKPT].astype(float)
    e_k = np.bincount(per[esc], weights=p[esc], minlength=N_CKPT)[:N_CKPT]
    lane_k = np.bincount(per[inlane & ev], minlength=N_CKPT)[:N_CKPT]
    open_ = np.array([bool(c["lane_open"]) for c in timeline][:N_CKPT])
    return {"exp_esc_per_1000_by_period": 1000 * e_k / n_k, "coverage_by_period": lane_k / n_k,
            "long_run_exp_esc_per_1000": 1000 * e_k.sum() / n_k.sum(),
            "coverage": (inlane & ev).sum() / ev.sum(),
            "lockout": 1.0 - open_.mean(),
            "realized_esc_per_1000": 1000 * X.fail.values[esc].sum() / ev.sum(),
            "audit_share": (inlane & audited & ev).sum() / ev.sum(),
            "lane_fail_prob": float(p[inlane & ev].mean()) if (inlane & ev).any() else np.nan,
            "base_fail_prob": float(p[ev].mean())}


def run_e6(X, seed):
    """E6 per-lane controller exactly as published (frozen dev pick: f_fb, lag 14 days, nmin 500), tau 2.5%, pi 10%."""
    inlane, sentinel, timeline = ca.simulate(X, "dep", 0.025, PI, 0, EVAL_DAYS * DAY, score="f_fb", lag=14 * DAY,
                                             nmin=500, seed=seed)
    return inlane, sentinel, timeline


# ------------------------------------------------------------------------------------------------------------------
# E6b controllers: autonomy_controller.py (parallel module), fed with the synthetic stream
# ------------------------------------------------------------------------------------------------------------------
def load_controller_module():
    """Import autonomy_controller.py as it is now; return (module, md5 of its source) or (None, reason)."""
    path = os.path.join(HERE, "autonomy_controller.py")
    if not os.path.exists(path):
        return None, "autonomy_controller.py does not exist"
    try:
        import hashlib
        md5 = hashlib.md5(open(path, "rb").read()).hexdigest()
        ac = importlib.import_module("autonomy_controller")
        need = ["simulate", "DESIGNS", "_EV"]
        if not all(hasattr(ac, x) for x in need) or "S" not in inspect.signature(ac.simulate).parameters:
            return None, "autonomy_controller.py has no simulate(S, lab, ...) / DESIGNS"
        return ac, md5
    except Exception as e:  # pragma: no cover
        return None, f"import failed: {type(e).__name__}: {e}"


def find_selection(path=CTRL_JSON):
    """The design selected on dev, written by autonomy_controller.py under a 'selection' key (searched at any depth)."""
    if not os.path.exists(path):
        return None
    try:
        res = json.load(open(path))
    except Exception:
        return None
    stack = [res]
    while stack:
        o = stack.pop()
        if isinstance(o, dict):
            if isinstance(o.get("selection"), dict):
                sel = o["selection"]
                name = sel.get("selected") or sel.get("design") or sel.get("name")
                if isinstance(name, str):
                    return {"name": name, "criterion_met": sel.get("criterion_met"), "rule": sel.get("rule"),
                            "qualifying": sel.get("qualifying")}
            stack.extend(o.values())
        elif isinstance(o, list):
            stack.extend(o)
    return None


def build_S(X, seed):
    """The arrays autonomy_controller.simulate reads, from a synthetic stream. Sentinel uniforms use the same seed as
    certified_autonomy.simulate, so E6 and E6b designs share audit draws."""
    n = len(X)
    created = X.created_t.values.astype(np.int64)
    closed = X.closed_t.values.astype(np.int64)
    dep = X.dep.values.astype(np.int64)
    u = np.random.default_rng(seed).random(n)
    S = {"n": n, "created": created, "closed": closed, "dep": dep, "agt": X.agt.values.astype(np.int64),
         "nk": int(dep.max()) + 1, "npd": N_PROD, "u": u, "pname": {i: f"product_{i}" for i in range(N_PROD)},
         "created_l": created.tolist(), "dep_l": dep.tolist(), "u_l": u.tolist()}
    fail = X.fail.values.astype(bool)
    fb = X.has_human_feedback.values.astype(bool)
    lab = {"name": "fail", "fail": fail, "fb": fb, "failf": fail.astype(float), "fbf": fb.astype(float),
           "fail_l": fail.astype(float).tolist(), "fb_l": fb.astype(float).tolist(),
           "f7": fail & ((closed - created) <= 7 * DAY)}
    return S, lab


def run_e6b(ac, S, lab, design):
    """One E6b design on one synthetic stream. The caller clears ac._EV whenever the stream changes: the module caches
    the event order by (start, end) only."""
    kw = {k: design[k] for k in ("guard", "prob", "eta") if k in design}
    sim = ac.simulate(S, lab, 0, EVAL_DAYS * DAY, design["family"], PI, B=B, **kw)
    return sim["inlane"], sim["aud"], sim["timeline"]


# ------------------------------------------------------------------------------------------------------------------
# Main
# ------------------------------------------------------------------------------------------------------------------
T0, C0 = time.time(), time.process_time()


def log(*a):
    print(f"[wall {time.time() - T0:7.1f}s cpu {time.process_time() - C0:7.1f}s]", *a, flush=True)


def stream_stats(X, p, base):
    cr = X.created_t.values
    ev = (cr >= 0) & (cr < EVAL_DAYS * DAY)
    per = np.where(ev, cr // STEP, 0).astype(int)
    n_k = np.bincount(per[ev], minlength=N_CKPT)[:N_CKPT]
    arr_pr = base["arr"][X.dep.values]
    return {"prs_per_day_eval": ev.sum() / EVAL_DAYS, "prs_per_day_history": (cr < 0).sum() / HIST_DAYS,
            "prs_per_day_first_period": n_k[0] / 14, "prs_per_day_last_period": n_k[-1] / 14,
            "fail_prob_eval": p[ev].mean(), "fail_prob_history": p[cr < 0].mean(),
            "fail_prob_by_period": np.bincount(per[ev], weights=p[ev], minlength=N_CKPT)[:N_CKPT] / n_k,
            "realized_fail_rate_eval": X.fail.values[ev].mean(), "feedback_rate_eval": X.has_human_feedback.values[ev].mean(),
            "product0_share_eval": (X.agt.values[ev] == 0).mean(),
            "entrant_share_by_period": np.bincount(per[ev & (arr_pr >= 0)], minlength=N_CKPT)[:N_CKPT] / n_k,
            "deployments_in_stream": base["n_deployments_in_stream"]}


def agg(rows):
    """Mean and Monte Carlo standard error over replications."""
    R = len(rows)
    out = {"replications": R}
    for k in ["long_run_exp_esc_per_1000", "coverage", "lockout", "realized_esc_per_1000", "audit_share", "lane_fail_prob"]:
        v = np.array([r[k] for r in rows], float)
        v = v[np.isfinite(v)]
        out[k] = float(v.mean()) if len(v) else None
        out[k + "_se"] = float(v.std(ddof=1) / np.sqrt(len(v))) if len(v) > 1 else None
    E = np.array([r["exp_esc_per_1000_by_period"] for r in rows])
    V = E > B
    out["violation_prob"] = float(V.mean())
    out["violation_prob_se"] = float(V.mean(axis=1).std(ddof=1) / np.sqrt(R))
    out["violation_prob_by_period"] = V.mean(axis=0).tolist()
    out["share_runs_more_than_2_periods_over_B"] = float((V.sum(axis=1) > 2).mean())
    lr = np.array([r["long_run_exp_esc_per_1000"] for r in rows])
    out["share_runs_long_run_over_B"] = float((lr > B).mean())
    out["exp_esc_per_1000_by_period_mean"] = E.mean(axis=0).tolist()
    out["coverage_by_period_mean"] = np.array([r["coverage_by_period"] for r in rows]).mean(axis=0).tolist()
    return out


def rnd(o, nd=5):
    if isinstance(o, dict):
        return {str(k): rnd(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [rnd(v, nd) for v in o]
    if isinstance(o, np.ndarray):
        return rnd(o.tolist(), nd)
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (int, np.integer)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return None if not np.isfinite(o) else round(float(o), nd)
    return o


def main(budget_cpu_min=55.0, r_min=30, r_max=400):
    log("loading AIDev features")
    X = ca.load()
    cal = calibrate(X)
    fc, bins, span_fit = fit_check(cal, np.random.default_rng(11))
    ob = observed_count_classes(X)
    lab_b = [f"{lo}" if lo == hi else (f"{lo}+" if hi > 10 ** 6 else f"{lo}-{hi}") for lo, hi in bins]
    cal["pr_process"]["fit_check"] = {
        "what": "deployments arriving in a 153-day window, PR counts by its end: observed dev vs fitted model (20 draws)",
        "count_class": lab_b,
        "share_of_deployments": {"observed": ob[:6].tolist(), "fitted": fc[:6].tolist()},
        "share_of_prs": {"observed": ob[6:].tolist(), "fitted": fc[6:].tolist()},
        "median_span_days_2plus": {"observed": cal["pr_process"]["observed_span_days_median_2plus"], "fitted": span_fit}}
    del X
    log("calibrated:", {k: round(v, 4) for k, v in cal["failure_beta"].items() if isinstance(v, float)},
        "copula rho", round(cal["copula"]["rho"], 3))
    Q = delay_quantile_table(cal)

    ac, md5 = load_controller_module()
    sel = find_selection()
    notes = []
    if ac is None:
        raise SystemExit(f"autonomy_controller.py not usable ({md5}); the array implementation is not needed when it imports")
    names = [d["name"] for d in ac.DESIGNS]
    if sel is None or sel["name"] not in names:
        notes.append("No selection found in results/autonomy_controller.json: all 9 E6b designs are run as candidates.")
        selected = None
    else:
        selected = sel["name"]
    main_ctrl = ["E6 per-lane (tau 2.5%)", "CERT/none/off"] + ([selected] if selected and selected != "CERT/none/off" else [])
    others = [d for d in ac.DESIGNS if d["name"] not in main_ctrl]
    log("controllers:", main_ctrl, "| also run, not selected:", [d["name"] for d in others])

    rows = {s: {} for s in SCENARIOS}
    sstats = {s: [] for s in SCENARIOS}
    check_e6 = None
    c_loop, r = time.process_time(), 0
    while r < r_max:
        rng = np.random.default_rng([2026, 12, r])
        base = gen_base(cal, rng)
        for scen in SCENARIOS:
            Xs, p = scenario_stream(base, scen, Q)
            seed = 100000 + r
            sstats[scen].append(stream_stats(Xs, p, base))
            inl, sen, tl = run_e6(Xs, seed)
            rows[scen].setdefault(main_ctrl[0], []).append(run_metrics(Xs, p, inl, sen & inl, tl))
            S, lab = build_S(Xs, seed)
            ac._EV.clear()   # new stream: drop the module's cached event order
            if check_e6 is None:
                sim = ac.simulate(S, lab, 0, EVAL_DAYS * DAY, "e6", PI, tau=0.025, nmin_e6=500)
                check_e6 = bool(np.array_equal(sim["inlane"], inl) and np.array_equal(sim["aud"], sen & inl))
            for d in ac.DESIGNS:
                inl, aud, tl = run_e6b(ac, S, lab, d)
                rows[scen].setdefault(d["name"], []).append(run_metrics(Xs, p, inl, aud, tl))
        r += 1
        used = time.process_time() - c_loop
        per = used / r
        line = " | ".join(f"{s}: " + ", ".join(
            f"{c.split(' ')[0]} v{np.mean([np.mean(x['exp_esc_per_1000_by_period'] > B) for x in rows[s][c]]):.2f}"
            f"/e{np.mean([x['long_run_exp_esc_per_1000'] for x in rows[s][c]]):.2f}"
            f"/c{np.mean([x['coverage'] for x in rows[s][c]]):.3f}" for c in main_ctrl) for s in SCENARIOS)
        log(f"rep {r} ({per:.1f} cpu-s/rep) {line}")
        if r >= r_min and used + per > budget_cpu_min * 60:
            break

    res = {"study": "E6b simulation study (secondary, descriptive)", "prereg": "E6b_PREREG.md, section 'Simulation study'",
           "module": "autonomy_sim.py",
           "settings": {"B_per_1000": B, "pi": PI, "history_days": HIST_DAYS, "eval_days": EVAL_DAYS, "period_days": 14,
                        "checkpoints": N_CKPT, "burn_in_days": BURN_DAYS, "n_products": N_PROD, "count_cap": N_CAP,
                        "replications_per_scenario": r,
                        "scenarios": {"S0": "stationary",
                                      "S1": "product 0 (one of 4 equal-share synthetic products, about 25% of PRs): p x 2.5 for PRs opened from day 70",
                                      "S2": "deployments whose first PR is at or after the start (day 0): p x 1.5",
                                      "S3": "every PR opened at day t >= 0: p x (1 + 0.5 min(t/90, 1))"},
                        "violation": "a 14-day period whose expected escapes per 1,000 (sum of p_i over unaudited lane PRs opened in it / all PRs opened in it x 1000) exceed B",
                        "long_run": "sum of p_i over unaudited lane PRs / all PRs opened in the 182 evaluation days x 1000",
                        "lockout": "share of the 13 checkpoints at which the lane is closed",
                        "coverage": "lane PRs / all PRs opened in the 182 evaluation days",
                        "seeds": "world r: numpy default_rng([2026, 12, r]); audit uniforms: default_rng(100000 + r), shared by all controllers",
                        "common_random_numbers": "the 4 scenarios of a replication share deployments, PR times and outcome/feedback/delay uniforms; all controllers share them and the audit draws",
                        "cpu_budget_minutes_for_replications": budget_cpu_min},
           "calibration": cal,
           "controllers": {"E6 per-lane (tau 2.5%)": "certified_autonomy.simulate as published: score f_fb, lag 14, nmin 500, tau 2.5%, pi 10% (targets a per-lane failure rate, not escapes per 1,000)",
                           "CERT/none/off": "autonomy_controller.simulate, escape-budget bound, no drift guard, no probation",
                           "selected": {"name": selected, "source": "results/autonomy_controller.json, key 'selection' (selected on dev by the pre-registered rule)",
                                        **({k: sel[k] for k in ("criterion_met", "qualifying")} if sel else {})},
                           "controller_module": {"file": "autonomy_controller.py", "md5": md5}},
           "checks": {"e6_via_autonomy_controller_identical_to_certified_autonomy_on_a_synthetic_stream": check_e6},
           "synthetic_streams": {s: {k: (np.mean([x[k] for x in sstats[s]], axis=0)) for k in sstats[s][0]} for s in SCENARIOS},
           "results": {s: {c: agg(rows[s][c]) for c in main_ctrl} for s in SCENARIOS},
           "not_selected_designs": {s: {d["name"]: agg(rows[s][d["name"]]) for d in others} for s in SCENARIOS},
           "notes": notes + [
               "Expected escapes use the known p_i, so violations are ground truth; realized escapes (Bernoulli outcomes) are also reported.",
               "E6 targets a per-lane failure rate of 2.5%, not an escape budget; it is a reference only.",
               "Products are synthetic labels without built-in risk differences; the pre-registered calibration does not cover products.",
               "Stream volume grows slowly over the run (older, slower deployments accumulate); risk is stationary in S0.",
               "Close delays are sampled from dev quantiles; dev PRs still open at the end of the data are absent from them."]}
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1),
                      "replication_loop_cpu_seconds": round(time.process_time() - c_loop, 1)}
    with open(OUT_JSON, "w") as fh:
        json.dump(rnd(res), fh, indent=1)
    log("wrote", OUT_JSON)
    for s in SCENARIOS:
        for c in main_ctrl:
            a = res["results"][s][c]
            log(f"{s} {c:24s} viol {a['violation_prob']:.3f} ({a['violation_prob_se']:.3f}) long-run {a['long_run_exp_esc_per_1000']:.2f} "
                f"({a['long_run_exp_esc_per_1000_se']:.2f}) cov {a['coverage']:.4f} ({a['coverage_se']:.4f}) lockout {a['lockout']:.3f} ({a['lockout_se']:.3f})")
    return res


if __name__ == "__main__":
    kw = {}
    if "--reps" in sys.argv:
        n = int(sys.argv[sys.argv.index("--reps") + 1])
        kw = {"r_min": n, "r_max": n}
    if "--budget-min" in sys.argv:
        kw["budget_cpu_min"] = float(sys.argv[sys.argv.index("--budget-min") + 1])
    main(**kw)
