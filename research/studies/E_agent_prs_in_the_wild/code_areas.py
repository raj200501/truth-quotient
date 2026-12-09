"""E7 (pre-registered in E7_PREREG.md): are autonomy limits local to code areas?

Audits of E3-E5 found that outcome records separate repositories from one another but do not rank PRs inside one
repository (the deployment record ranks failures within a repository at AUC 0.506). E7 asks whether the record of the
CODE AREAS a PR touches can.

Data
  data/cache/E/e4_features.parquet   the 332,406 closed AIDev agent PRs of Study E
  data/cache/E/clean_labels.parquet  author-aware labels from clean_label.py
  data/raw/aidev/pr_files.parquet    AIDev v5 pr_commit_details, one row per file per commit; a PR's file list is the
                                     union of file names over its commits
Labels (every record is rebuilt on the same label as the outcome; track_record.prior_counts on a relabelled copy)
  third  primary: failure reports by human accounts other than the PR's own account that do not address a coding agent
  other  excludes only items written by the PR's own account
  any    the original Study E label (reproduces extract.py)
Areas
  primary    top-level directory of each changed file; files at the repository root form the area "<root>"
  secondary  the file's directory truncated at depth 2 ("a/b/c.py" -> "a/b", "a/c.py" -> "a", "c.py" -> "<root>")
Records (leakage rule as in E3-E6: only PRs that CLOSED strictly before the focal PR OPENED)
  repository  r_repo = (prior failures + 2 g) / (prior PRs with feedback + 2), g = the global rate on the same label
  area a      r(a) = (n_fail(a) + 2 r_repo) / (n_fb(a) + 2), counts over earlier PRs of the same repository that
              touched a; areas without history inherit the repository rate
  area score  max of r(a) over the areas the PR touches
Hypotheses (test period: PRs opened on or after 2025-10-01 UTC)
  H1  within-repository AUC of the area score, single-area PRs with feedback, pairs capped at 200 per repository
      (seed 0); repository-cluster bootstrap B=2000. Holds if the 95% CI lower bound is above 0.5.
  H2  conditional (repository fixed-effects) logit of failure on z(area score), log(1+lines), log(1+files) among PRs
      with feedback. Holds if the repository-cluster bootstrap 95% CI of the area coefficient excludes 0 and the
      estimate is positive.
  H3  lanes covering 20% of all test PRs, filled from the lowest-risk end of PRs whose repository has >= 5 prior PRs
      with feedback, ranked by area score vs repository record. Holds if the paired repository-cluster bootstrap 95% CI
      of the failure-rate difference (area minus repository) lies entirely below 0.
Exploratory, labelled as such in the output: depth-2 areas, file-level records, the original label, multi-area PRs,
the area score combined with the deployment record, and file lists without merge commits.
Output: results/code_areas.json
"""
import json, os, re, sys, time
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from track_record import prior_counts, A  # noqa: E402

OUT = os.path.join(ROOT, "results", "code_areas.json")
FEATURES = "data/cache/E/e4_features.parquet"
LABELS_FILE = "data/cache/E/clean_labels.parquet"
FILES = "data/raw/aidev/pr_files.parquet"
COMMITS = "data/raw/aidev/pr_commits.parquet"
CLEAN_JSON = os.path.join(ROOT, "results", "clean_label.json")
E5_JSON = os.path.join(ROOT, "results", "autonomy_limits.json")
E2_JSON = os.path.join(ROOT, "results", "track_record.json")
CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())
LABELS = ["third", "other", "any"]          # primary first
PRIMARY = "third"
B = 2000                                     # bootstrap replicates
CAP = 200                                    # H1: pairs per repository
LANE = 0.2                                   # H3: lane coverage (share of all test PRs)
MIN_REPO_FB = 5                              # H3: eligible pool
N_VERIFY = 300                               # brute-force check of the event sweep
ROOT_AREA = "<root>"
MERGE_COMMIT = re.compile(r"^Merge (branch|remote-tracking branch|pull request|.* into )")
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def r4(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else round(float(x), 4)


def ci(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return [r4(np.percentile(a, 2.5)), r4(np.percentile(a, 97.5))]


# ----------------------------------------------------------------------------------------------------------------
# leakage-safe event sweep
# ----------------------------------------------------------------------------------------------------------------
def sweep_prior(group, created, closed, W):
    """For every row r: column sums of W over rows q with group[q] == group[r] and closed[q] < created[r].

    One sort of 2n events (closings carry the weights, openings are queries). Within a group events are ordered by
    time, and at equal times queries come first, so a PR closing in the same second as the focal PR opens is not
    counted (strictly before). Same rule as track_record.prior_counts, without a Python loop over groups."""
    group = np.asarray(group, np.int64)
    n = len(group)
    W = np.asarray(W)
    W = W[:, None] if W.ndim == 1 else W
    g2 = np.concatenate([group, group])
    t2 = np.concatenate([np.asarray(closed, np.int64), np.asarray(created, np.int64)])
    typ = np.concatenate([np.ones(n, np.int8), np.zeros(n, np.int8)])
    order = np.lexsort((typ, t2, g2))
    Ws = np.zeros((2 * n, W.shape[1]), np.int64)
    is_close = order < n
    Ws[is_close] = W[order[is_close]]
    cs = np.cumsum(Ws, axis=0)
    gs = g2[order]
    first = np.r_[True, gs[1:] != gs[:-1]]
    base = (cs[first] - Ws[first])[np.cumsum(first) - 1]
    q = np.flatnonzero(~is_close)
    out = np.empty((n, W.shape[1]), np.int64)
    out[order[q] - n] = cs[q] - base[q]
    return out


# ----------------------------------------------------------------------------------------------------------------
# data
# ----------------------------------------------------------------------------------------------------------------
def load_universe():
    cols = ["id", "agent", "repo_url", "owner", "created_t", "closed_t", "merged", "has_human_feedback", "fail",
            "dep_n", "dep_merged", "dep_fb", "dep_fail", "rep_n", "rep_merged", "rep_fb", "rep_fail"]
    X = pd.read_parquet(FEATURES, columns=cols)
    L = pd.read_parquet(LABELS_FILE, columns=["id"] + [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")])
    X = X.merge(L, on="id", how="left", validate="one_to_one")
    for v in LABELS:
        X[f"fb_{v}"] = X[f"fb_{v}"].fillna(False).astype(bool)
        X[f"fail_{v}"] = (X[f"fail_{v}"].fillna(False).astype(bool) & X[f"fb_{v}"])
    X["test"] = X.created_t >= CUTOFF
    X["repo_code"] = pd.factorize(X.repo_url)[0]
    return X


def build_records(X):
    """repository and deployment records on each label: copy the frame, set has_human_feedback / human_fail_report to
    the label, call track_record.prior_counts. Checks that the 'any' label reproduces e4_features exactly."""
    chk = {}
    g_merge = X.merged.mean()
    for v in LABELS:
        F = X[["agent", "repo_url", "created_t", "closed_t", "merged"]].copy()
        F["has_human_feedback"] = X[f"fb_{v}"].values
        F["human_fail_report"] = X[f"fail_{v}"].values
        rep = prior_counts(F, ["repo_url"], "rep")
        dep = prior_counts(F, ["agent", "repo_url"], "dep")
        g = X[f"fail_{v}"].sum() / X[f"fb_{v}"].sum()
        X[f"g_{v}"] = g
        X[f"rep_fb_{v}"], X[f"rep_fail_{v}"] = rep.rep_fb.values, rep.rep_fail.values
        X[f"dep_fb_{v}"], X[f"dep_fail_{v}"] = dep.dep_fb.values, dep.dep_fail.values
        X[f"r_repo_{v}"] = (X[f"rep_fail_{v}"] + A * g) / (X[f"rep_fb_{v}"] + A)
        X[f"dep_rate_{v}"] = (X[f"dep_fail_{v}"] + A * g) / (X[f"dep_fb_{v}"] + A)
        if v == "any":
            for pre, D in (("rep", rep), ("dep", dep)):
                for k in ("n", "merged", "fb", "fail"):
                    chk[f"{pre}_{k}"] = bool(np.array_equal(D[f"{pre}_{k}"].values, X[f"{pre}_{k}"].values))
        log("records", v, "global rate", round(g, 4))
    X["dep_merge_rate"] = (X.dep_merged + A * g_merge) / (X.dep_n + A)
    for v in LABELS:
        X[f"dep_risk_{v}"] = X[f"dep_rate_{v}"] - 0.5 * X.dep_merge_rate      # E5's fixed combination
    return chk


def file_lists(X):
    """per-PR size covariates and (PR, unit) tables for top-level areas, depth-2 areas and files.
    Also the same tables without merge commits (exploratory)."""
    f = pd.read_parquet(FILES, columns=["pr_id", "sha", "filename", "additions", "deletions"])
    f = f[f.filename.notna() & f.pr_id.isin(X.id)].drop_duplicates(["pr_id", "sha", "filename"])
    pos = pd.Series(np.arange(len(X)), index=X.id.values)
    f["pr"] = pos.reindex(f.pr_id.values).values
    f["lines"] = f.additions.fillna(0) + f.deletions.fillna(0)
    fcode, funiq = pd.factorize(f.filename)
    f["fcode"] = fcode
    s = pd.Series(funiq)
    p1 = s.str.partition("/")
    p2 = p1[2].str.partition("/")
    a1 = np.where(p1[1] == "/", p1[0], ROOT_AREA)
    a2 = np.where(p2[1] == "/", p1[0] + "/" + p2[0], a1)
    a1code, a1uniq = pd.factorize(a1)
    a2code, a2uniq = pd.factorize(a2)
    c = pd.read_parquet(COMMITS, columns=["sha", "pr_id", "message"])
    msha = c[c.message.fillna("").str.match(MERGE_COMMIT)][["pr_id", "sha"]].drop_duplicates()
    f = f.merge(msha.assign(merge_commit=True), on=["pr_id", "sha"], how="left")
    f["merge_commit"] = f.merge_commit.fillna(False).astype(bool)
    out = {}
    for variant, ff in (("all_commits", f), ("no_merge_commits", f[~f.merge_commit])):
        size = ff.groupby("pr").agg(lines=("lines", "sum"), n_files=("fcode", "nunique"))
        u = ff[["pr", "fcode"]].drop_duplicates()
        units = {"top": pd.DataFrame({"pr": u.pr.values, "unit": a1code[u.fcode.values]}).drop_duplicates(),
                 "depth2": pd.DataFrame({"pr": u.pr.values, "unit": a2code[u.fcode.values]}).drop_duplicates(),
                 "file": pd.DataFrame({"pr": u.pr.values, "unit": u.fcode.values})}
        out[variant] = {"size": size, "units": units}
    names = {"top": a1uniq, "depth2": a2uniq, "file": funiq}
    desc = {"file_rows_used": int(len(f)), "share_of_file_rows_from_merge_commits": r4(f.merge_commit.mean()),
            "prs_with_a_merge_commit_that_changes_files": int(f[f.merge_commit].pr.nunique())}
    return out, names, desc


def unit_scores(X, units, labels=LABELS):
    """area records for one unit type: prior counts per (repository, unit), smoothed toward the repository rate;
    per-PR score = max over the PR's units. Returns the (PR, unit) table with counts and a per-PR frame."""
    U = units.copy()
    pr = U.pr.values
    key = X.repo_code.values[pr].astype(np.int64) * (int(U.unit.max()) + 1) + U.unit.values
    U["gid"] = pd.factorize(key)[0]
    cols = ["one"] + [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")]
    W = np.c_[np.ones(len(U), np.int64)] if True else None
    W = np.column_stack([np.ones(len(U), np.int64)] + [X[c].values[pr].astype(np.int64) for c in cols[1:]])
    P = sweep_prior(U.gid.values, X.created_t.values[pr], X.closed_t.values[pr], W)
    U["n_prior"] = P[:, 0]
    per = pd.DataFrame(index=np.arange(len(X)))
    per["n_units"] = np.bincount(pr, minlength=len(X))
    for v in labels:
        j = cols.index(f"fb_{v}")
        U[f"nfb_{v}"], U[f"nfail_{v}"] = P[:, j], P[:, j + 1]
        rr = X[f"r_repo_{v}"].values[pr]
        U[f"r_{v}"] = (U[f"nfail_{v}"].values + A * rr) / (U[f"nfb_{v}"].values + A)
        g = U.groupby("pr")
        per[f"score_{v}"] = g[f"r_{v}"].max().reindex(per.index).values
        per[f"mean_{v}"] = g[f"r_{v}"].mean().reindex(per.index).values
        per[f"hist_{v}"] = g[f"nfb_{v}"].max().reindex(per.index).values           # most-reviewed touched unit
    return U, per


def verify_sweep(X, tables, n=N_VERIFY, seed=0):
    """brute force on a random sample of PRs: recount every record from the raw (PR, unit) lists"""
    rng = np.random.default_rng(seed)
    have = np.flatnonzero(np.bincount(tables["top"].pr.values, minlength=len(X)) > 0)
    sample = np.sort(rng.choice(have, n, replace=False))
    repos = set(X.repo_code.values[sample])
    Xr = X[X.repo_code.isin(repos)]
    lab = [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")]
    res = {"n_prs": int(n), "seed": seed}
    for name, U in tables.items():
        Ur = U[U.pr.isin(Xr.index)]
        byunit = Ur.groupby("pr").unit.apply(set)
        mism = checked = nonzero = 0
        for p in sample:
            rc, t_open = X.repo_code.values[p], X.created_t.values[p]
            prior = Xr.index[(Xr.repo_code.values == rc) & (Xr.closed_t.values < t_open)]
            prior_units = byunit.reindex(prior).dropna()
            for _, row in Ur[Ur.pr == p].iterrows():
                hit = prior_units.index[[row.unit in s for s in prior_units.values]] if len(prior_units) else []
                brute = [len(hit)] + [int(X[c].values[np.asarray(hit, int)].sum()) for c in lab]
                fast = [int(row.n_prior)] + [int(row[f"n{c}"]) for c in lab]
                mism += brute != fast
                checked += 1
                nonzero += brute[0] > 0
        res[name] = {"units_checked": checked, "units_with_prior_history": nonzero, "mismatches": mism}
    # repository record on every label
    mism = 0
    for p in sample:
        prior = Xr[(Xr.repo_code == X.repo_code.values[p]) & (Xr.closed_t < X.created_t.values[p])]
        for v in LABELS:
            mism += (int(prior[f"fb_{v}"].sum()) != int(X[f"rep_fb_{v}"].values[p])) + (int(prior[f"fail_{v}"].sum()) != int(X[f"rep_fail_{v}"].values[p]))
    res["repository_record_mismatches"] = int(mism)
    return res


# ----------------------------------------------------------------------------------------------------------------
# H1: within-repository AUC with capped pairs
# ----------------------------------------------------------------------------------------------------------------
def capped_pairs(D, ycol, cap=CAP, seed=0):
    """fixed random subsample of within-repository (failure, non-failure) pairs: all pairs if a repository has at most
    `cap`, otherwise `cap` drawn without replacement. Repositories in sorted order, PRs by id, one generator."""
    rng = np.random.default_rng(seed)
    D = D.sort_values(["repo_url", "id"])
    P, N, R, allp = [], [], [], []
    for k, (repo, g) in enumerate(D.groupby("repo_url", sort=True)):
        y = g[ycol].values.astype(bool)
        pos, neg = g.index.values[y], g.index.values[~y]
        m = len(pos) * len(neg)
        if m == 0:
            continue
        sel = rng.choice(m, cap, replace=False) if m > cap else np.arange(m)
        P.append(pos[sel // len(neg)]); N.append(neg[sel % len(neg)]); R.append(np.full(len(sel), len(allp)))
        allp.append((pos, neg))
    return np.concatenate(P), np.concatenate(N), np.concatenate(R), allp


def concordance(sp, sn):
    return (sp > sn) + 0.5 * (sp == sn)


def repo_auc(pos_s, neg_s):
    a, b = np.sort(neg_s), np.asarray(pos_s)
    lo, hi = np.searchsorted(a, b, "left"), np.searchsorted(a, b, "right")
    return (lo.sum() + 0.5 * (hi - lo).sum()) / (len(a) * len(b))


def within_auc(D, ycol, scores, seed=0, boot_seed=0):
    """pooled AUC over capped pairs and equal-repository-weight AUC (all pairs per repository), for several scores on
    the same pairs; repository-cluster bootstrap (B) shared across scores so differences are paired"""
    P, N, R, allp = capped_pairs(D, ycol, seed=seed)
    nrep = len(allp)
    W = np.random.default_rng(boot_seed).multinomial(nrep, np.ones(nrep) / nrep, size=B).astype(float)
    nr = np.bincount(R, minlength=nrep).astype(float)
    den = W @ nr
    out = {"n_prs": int(len(D)), "n_failures": int(D[ycol].sum()), "n_repos_in_sample": int(D.repo_url.nunique()),
           "n_repos_with_pairs": int(nrep), "n_pairs_capped": int(len(P)),
           "n_pairs_uncapped": int(sum(len(p) * len(n) for p, n in allp)), "scores": {}}
    boots = {}
    for name, col in scores.items():
        s = D[col].values if False else D.loc[:, col]
        c = concordance(s.loc[P].values, s.loc[N].values)
        cr = np.bincount(R, weights=c, minlength=nrep)
        eq = np.array([repo_auc(s.loc[p].values, s.loc[n].values) for p, n in allp])
        bp, be = (W @ cr) / den, (W @ eq) / W.sum(1)
        boots[name] = (bp, be)
        out["scores"][name] = {"auc": r4(cr.sum() / nr.sum()), "ci95": ci(bp), "p_boot_le_0.5": r4(np.mean(bp <= 0.5)),
                               "auc_equal_repo_weight": r4(eq.mean()), "ci95_equal_repo_weight": ci(be),
                               "share_tied_pairs": r4(np.mean(s.loc[P].values == s.loc[N].values))}
    names = list(scores)
    if len(names) > 1:
        out["paired_differences"] = {}
        for other in names[1:]:
            d = boots[names[0]][0] - boots[other][0]
            de = boots[names[0]][1] - boots[other][1]
            out["paired_differences"][f"{names[0]}_minus_{other}"] = {
                "diff": r4(out["scores"][names[0]]["auc"] - out["scores"][other]["auc"]), "ci95": ci(d),
                "diff_equal_repo_weight": r4(out["scores"][names[0]]["auc_equal_repo_weight"] - out["scores"][other]["auc_equal_repo_weight"]),
                "ci95_equal_repo_weight": ci(de)}
    return out


# ----------------------------------------------------------------------------------------------------------------
# H2: exact conditional logit (repository strata) with a repository-cluster bootstrap
# ----------------------------------------------------------------------------------------------------------------
def _flip(Xg, yg):
    """the conditional likelihood is unchanged when events and non-events swap and x -> -x; use the smaller side"""
    k = int(yg.sum())
    return (-Xg, 1 - yg, len(yg) - k) if k > len(yg) - k else (Xg, yg, k)


def _stratum(Xg, yg, beta, hess=True):
    """exact log-likelihood, score and Hessian of one stratum. Log-space recursion over items for the elementary
    symmetric polynomial e_k(exp(x beta)), propagating the conditional mean and second moment of the summed
    covariates of the event set (each update is a convex combination, so it is numerically stable)."""
    Xg, yg, k = _flip(Xg, yg)
    n, p = Xg.shape
    u = Xg @ beta
    logE = np.full(k + 1, -np.inf); logE[0] = 0.0
    M = np.zeros((k + 1, p))
    S = np.zeros((k + 1, p, p)) if hess else None
    for i in range(n):
        j = min(i + 1, k)
        x = Xg[i]
        b = u[i] + logE[:j]
        new = np.logaddexp(logE[1:j + 1], b)
        pi = np.exp(b - new)
        q = 1.0 - pi
        Mp = M[:j]
        if hess:
            S[1:j + 1] = q[:, None, None] * S[1:j + 1] + pi[:, None, None] * (
                S[:j] + Mp[:, :, None] * x[None, None, :] + x[None, :, None] * Mp[:, None, :] + np.outer(x, x)[None])
        M[1:j + 1] = q[:, None] * M[1:j + 1] + pi[:, None] * (Mp + x)
        logE[1:j + 1] = new
    sx = Xg[yg == 1].sum(0)
    return float(beta @ sx - logE[k]), sx - M[k], (-(S[k] - np.outer(M[k], M[k])) if hess else None)


def _stratum_grad_batch(Xg, yg, Betas):
    """score of one stratum at many parameter vectors at once (rows of Betas)"""
    Xg, yg, k = _flip(Xg, yg)
    n, p = Xg.shape
    U = Xg @ Betas.T
    nb = Betas.shape[0]
    logE = np.full((nb, k + 1), -np.inf); logE[:, 0] = 0.0
    M = np.zeros((nb, k + 1, p))
    for i in range(n):
        j = min(i + 1, k)
        b = U[i][:, None] + logE[:, :j]
        new = np.logaddexp(logE[:, 1:j + 1], b)
        pi = np.exp(b - new)[..., None]
        M[:, 1:j + 1] = (1.0 - pi) * M[:, 1:j + 1] + pi * (M[:, :j] + Xg[i])
        logE[:, 1:j + 1] = new
    return Xg[yg == 1].sum(0)[None, :] - M[:, k]


def clogit(D, ycol, xcols, cluster="repo_url", exact_boot=False, seed=0, tol=1e-9):
    """conditional logit with repository strata. Point estimate by Newton-Raphson on the exact conditional
    likelihood. Repository-cluster bootstrap (B draws over all repositories in the sample): each replicate solves the
    weighted score equations sum_g m_g s_g(beta) = 0. one-step: a single Newton step from the full-sample estimate
    with exact per-repository scores and Hessians; exact_boot: iterate to convergence with exact per-replicate scores
    (Hessian held at the full-sample estimate, which only affects the path, not the solution)."""
    y = D[ycol].values.astype(int)
    Xm = D[xcols].values.astype(float)
    codes, uniq = pd.factorize(D[cluster])
    G = len(uniq)
    order = np.argsort(codes, kind="stable")
    bounds = np.r_[0, np.cumsum(np.bincount(codes, minlength=G))]
    idx = [order[bounds[g]:bounds[g + 1]] for g in range(G)]
    ksum = np.bincount(codes, weights=y, minlength=G)
    inf = np.flatnonzero((ksum > 0) & (ksum < np.diff(bounds)))
    p = len(xcols)
    beta = np.zeros(p)
    for it in range(60):
        ll, Gs, Hs = 0.0, np.zeros(p), np.zeros((p, p))
        for g in inf:
            l, s, h = _stratum(Xm[idx[g]], y[idx[g]], beta)
            ll += l; Gs += s; Hs += h
        step = np.linalg.solve(-Hs, Gs)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    s_g = np.zeros((len(inf), p)); H_g = np.zeros((len(inf), p, p)); ll = 0.0
    for r, g in enumerate(inf):
        l, s_g[r], H_g[r] = _stratum(Xm[idx[g]], y[idx[g]], beta)
        ll += l
    Info = -H_g.sum(0)
    Vinv = np.linalg.inv(Info)
    V_cr = Vinv @ (s_g.T @ s_g) @ Vinv * len(inf) / max(len(inf) - 1, 1)
    W = np.random.default_rng(seed).multinomial(G, np.ones(G) / G, size=B)[:, inf].astype(float)
    Ib = np.einsum("bg,gij->bij", W, -H_g)
    onestep = beta[None, :] + np.linalg.solve(Ib, (W @ s_g)[..., None])[..., 0]
    res = {"n": int(len(D)), "n_events": int(y.sum()), "n_strata": int(G), "n_informative_strata": int(len(inf)),
           "n_in_informative_strata": int(sum(len(idx[g]) for g in inf)), "newton_iterations": it + 1,
           "loglik": round(ll, 3), "coef": {}, "bootstrap": "one-step"}
    boot = onestep
    if exact_boot:
        cur = onestep.copy()
        for rep in range(8):
            Sb = np.zeros_like(cur)
            for r, g in enumerate(inf):
                Sb += W[:, r][:, None] * _stratum_grad_batch(Xm[idx[g]], y[idx[g]], cur)
            step = np.linalg.solve(Ib, Sb[..., None])[..., 0]
            cur = cur + step
            if np.max(np.abs(step)) < 1e-7:
                break
        res["bootstrap"] = "exact"
        res["exact_bootstrap_iterations"] = rep + 1
        res["max_abs_diff_exact_vs_one_step"] = {c: r4(np.max(np.abs(cur[:, j] - onestep[:, j]))) for j, c in enumerate(xcols)}
        res["one_step_ci95"] = {c: ci(onestep[:, j]) for j, c in enumerate(xcols)}
        boot = cur
    for j, c in enumerate(xcols):
        res["coef"][c] = {"estimate": r4(beta[j]), "odds_ratio": r4(np.exp(beta[j])), "ci95_cluster_bootstrap": ci(boot[:, j]),
                          "se_cluster_robust": r4(np.sqrt(V_cr[j, j])), "p_boot_le_0": r4(np.mean(boot[:, j] <= 0))}
    return res


# ----------------------------------------------------------------------------------------------------------------
# H3: lanes
# ----------------------------------------------------------------------------------------------------------------
def make_lane(T, pool, score, n_take):
    cand = T[pool].sort_values(score, kind="stable")
    mask = pd.Series(T.index.isin(cand.index[:n_take]), index=T.index)
    cut = cand[score].iloc[n_take - 1]
    return mask, {"boundary_score": r4(cut), "pool_prs_at_boundary_score": int((cand[score] == cut).sum()),
                  "lane_prs_at_boundary_score": int((cand[score].iloc[:n_take] == cut).sum())}


def lane_stats(T, mask, v):
    L = T[mask]
    fb, fl = f"fb_{v}", f"fail_{v}"
    top = L.groupby("repo_url").size().sort_values(ascending=False)
    return {"coverage": r4(mask.mean()), "n_prs": int(mask.sum()), "n_with_feedback": int(L[fb].sum()),
            "fail_rate_given_feedback": r4(L[fl].sum() / max(L[fb].sum(), 1)),
            "fail_rate_rest": r4(T[~mask][fl].sum() / max(T[~mask][fb].sum(), 1)),
            "feedback_rate": r4(L[fb].mean()), "merge_rate": r4(L.merged.mean()),
            "share_of_all_failures_in_lane": r4(L[fl].sum() / max(T[fl].sum(), 1)),
            "n_repos": int(L.repo_url.nunique()), "top1_repo_share": r4(top.iloc[0] / len(L)),
            "repos_holding_half_the_lane": int(np.searchsorted(np.cumsum(top.values), 0.5 * len(L)) + 1)}


def paired_lane_diff(T, masks, v, seed=0):
    """failure rate among lane PRs with feedback; paired repository-cluster bootstrap with lanes held fixed
    (B draws over all test repositories, as in E5). Differences: first lane minus each other lane."""
    codes, uniq = pd.factorize(T.repo_url)
    G = len(uniq)
    W = np.random.default_rng(seed).multinomial(G, np.ones(G) / G, size=B).astype(float)
    fb, fl = T[f"fb_{v}"].values, T[f"fail_{v}"].values
    rates = {}
    for name, m in masks.items():
        m = m.values
        a = np.bincount(codes, weights=(fl & m).astype(float), minlength=G)
        b = np.bincount(codes, weights=(fb & m).astype(float), minlength=G)
        rates[name] = ((a.sum() / b.sum()), (W @ a) / (W @ b))
    names = list(masks)
    out = {n: {"fail_rate": r4(rates[n][0]), "ci95": ci(rates[n][1])} for n in names}
    for o in names[1:]:
        d = rates[names[0]][1] - rates[o][1]
        out[f"{names[0]}_minus_{o}"] = {"diff": r4(rates[names[0]][0] - rates[o][0]), "ci95": ci(d),
                                        "p_boot_ge_0": r4(np.mean(d >= 0))}
    return out


def h3(T, v, score, n_take, extra=None):
    pool = T[f"rep_fb_{v}"] >= MIN_REPO_FB
    m_area, tie_a = make_lane(T, pool, score, n_take)
    m_repo, tie_r = make_lane(T, pool, f"r_repo_{v}", n_take)
    masks = {"area_lane": m_area, "repo_lane": m_repo}
    for k, m in (extra or {}).items():
        masks[k] = m
    out = {"pool_size": int(pool.sum()), "pool_share_of_test": r4(pool.mean()), "lane_size": int(n_take),
           "pool_fail_rate_given_feedback": r4(T[pool][f"fail_{v}"].sum() / T[pool][f"fb_{v}"].sum()),
           "area_lane": {**lane_stats(T, m_area, v), **tie_a}, "repo_lane": {**lane_stats(T, m_repo, v), **tie_r},
           "lane_overlap_share": r4((m_area & m_repo).sum() / n_take)}
    for k, m in (extra or {}).items():
        out[k] = lane_stats(T, m, v)
    out["paired"] = paired_lane_diff(T, masks, v)
    d = out["paired"]["area_lane_minus_repo_lane"]
    out["holds"] = bool(d["ci95"][1] < 0)
    return out


# ----------------------------------------------------------------------------------------------------------------
def main():
    res = {"study": "E7 code areas (pre-registered: E7_PREREG.md)", "primary_label": PRIMARY, "labels": LABELS,
           "test_period": "PRs opened on or after 2025-10-01 UTC", "smoothing_pseudo_count": A, "bootstrap_B": B,
           "h1_pair_cap_per_repo": CAP, "lane_coverage": LANE, "h3_min_prior_repo_prs_with_feedback": MIN_REPO_FB}
    X = load_universe()
    log("universe", len(X))
    # ---- labels reproduce clean_label.json ----
    cl = json.load(open(CLEAN_JSON))["test_period"]
    T0_ = X[X.test]
    repro = {"fb_any_equals_extract_has_human_feedback": bool((X.fb_any == X.has_human_feedback).all()),
             "fail_any_equals_extract_fail": bool((X.fail_any == X.fail).all()), "test_period_vs_clean_label_json": {}}
    for v in LABELS:
        mine = {"n_feedback": int(T0_[f"fb_{v}"].sum()), "n_fail": int(T0_[f"fail_{v}"].sum()),
                "fail_rate_given_feedback": r4(T0_[f"fail_{v}"].sum() / T0_[f"fb_{v}"].sum())}
        theirs = {k: cl[v][k] for k in mine}
        repro["test_period_vs_clean_label_json"][v] = {"recomputed": mine, "clean_label_json": theirs, "equal": mine == theirs}
    repro["any_label_records_equal_e4_features"] = build_records(X)
    log("records built")
    return X, res, repro


if __name__ == "__main__":
    main()
