"""E7 (pre-registered in E7_PREREG.md, with Amendment 1): are autonomy limits local to code areas?

Audits of E3-E5 found that outcome records separate repositories from one another but do not rank PRs inside one
repository (the deployment record ranks failures within a repository at AUC 0.506). E7 asks whether the record of the
CODE AREAS a PR touches can.

Data
  data/cache/E/e4_features.parquet   the 332,406 closed AIDev agent PRs of Study E
  data/cache/E/clean_labels.parquet  author-aware labels from clean_label.py
  data/raw/aidev/pr_files.parquet    AIDev v5 pr_commit_details, one row per file per commit; a PR's file list is the
                                     union of file names over its commits
Labels (every record is rebuilt on the same label as the outcome: track_record.prior_counts on a relabelled copy)
  third  registered primary: failure reports by human accounts other than the PR's own account that do not address a
         coding agent
  other  co-primary (Amendment 1, chosen on label validity alone): excludes only items written by the PR's own account
  any    secondary: the original Study E label (reproduces extract.py)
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
the area score combined with the deployment record; not in the registered list: records frozen at the start of the
test period, a placebo-area calibration of H1, file lists without merge commits, tie and seed sensitivity of H3.
Run from the repository root: python3 research/studies/E_agent_prs_in_the_wild/code_areas.py  (about 20 minutes)
Output: research/studies/E_agent_prs_in_the_wild/results/code_areas.json
"""
import gc, json, os, re, sys, time
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from track_record import prior_counts, within_group_auc, A  # noqa: E402

OUT = os.path.join(ROOT, "results", "code_areas.json")
FEATURES = "data/cache/E/e4_features.parquet"
LABELS_FILE = "data/cache/E/clean_labels.parquet"
FILES = "data/raw/aidev/pr_files.parquet"
COMMITS = "data/raw/aidev/pr_commits.parquet"
CLEAN_JSON = os.path.join(ROOT, "results", "clean_label.json")
E5_JSON = os.path.join(ROOT, "results", "autonomy_limits.json")
E2_JSON = os.path.join(ROOT, "results", "track_record.json")
CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())
LABELS = ["third", "other", "any"]          # registered primary, co-primary (Amendment 1), secondary
PRIMARIES = ["third", "other"]
B = 2000                                     # bootstrap replicates
CAP = 200                                    # H1: pairs per repository
LANE = 0.2                                   # H3: lane coverage (share of all test PRs)
MIN_REPO_FB = 5                              # H3: eligible pool
N_VERIFY = 300                               # brute-force check of the event sweep
N_VALIDATE = 100                             # replicates refit exactly to validate the one-step bootstrap
N_PLACEBO = 100                              # exploratory placebo-area permutations
ROOT_AREA = "<root>"
MERGE_COMMIT = re.compile(r"^Merge (branch|remote-tracking branch|pull request|.* into )")
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def r4(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 4)


def ci(a, nd=4):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return [round(float(np.percentile(a, 2.5)), nd), round(float(np.percentile(a, 97.5)), nd)]


def boot_weights(n, seed):
    """repository-cluster bootstrap: multinomial counts of each cluster in B resamples"""
    return np.random.default_rng(seed).multinomial(n, np.ones(n) / n, size=B).astype(float)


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
    dt = np.int32 if W.sum(0).max() < 2 ** 31 - 1 else np.int64
    g2 = np.concatenate([group, group])
    t2 = np.concatenate([np.asarray(closed, np.int64), np.asarray(created, np.int64)])
    typ = np.concatenate([np.ones(n, np.int8), np.zeros(n, np.int8)])
    order = np.lexsort((typ, t2, g2))
    del t2, typ
    is_close = order < n
    Ws = np.zeros((2 * n, W.shape[1]), dt)
    Ws[is_close] = W[order[is_close]]
    cs = np.cumsum(Ws, axis=0, dtype=dt)
    gs = g2[order]
    del g2
    first = np.r_[True, gs[1:] != gs[:-1]]
    del gs
    start = cs[first] - Ws[first]                      # running total just before each group's first event
    del Ws
    q = np.flatnonzero(~is_close)
    grp = (np.cumsum(first) - 1)[q]
    out = np.empty((n, W.shape[1]), np.int64)
    out[order[q] - n] = cs[q] - start[grp]
    return out


# ----------------------------------------------------------------------------------------------------------------
# data and records
# ----------------------------------------------------------------------------------------------------------------
def load_universe():
    cols = ["id", "agent", "repo_url", "owner", "created_t", "closed_t", "merged", "has_human_feedback", "fail",
            "dep_n", "dep_merged", "dep_fb", "dep_fail", "rep_n", "rep_merged", "rep_fb", "rep_fail"]
    X = pd.read_parquet(FEATURES, columns=cols)
    L = pd.read_parquet(LABELS_FILE, columns=["id"] + [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")])
    X = X.merge(L, on="id", how="left", validate="one_to_one")
    for v in LABELS:
        X[f"fb_{v}"] = X[f"fb_{v}"].fillna(False).astype(bool)
        X[f"fail_{v}"] = X[f"fail_{v}"].fillna(False).astype(bool) & X[f"fb_{v}"]
    X["test"] = X.created_t >= CUTOFF
    X["repo_code"] = pd.factorize(X.repo_url)[0]
    return X


def build_records(X):
    """repository and deployment records on each label: copy the frame, set has_human_feedback / human_fail_report to
    the label, call track_record.prior_counts. Returns the check that the 'any' label reproduces e4_features."""
    chk = {}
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
    X["dep_merge_rate"] = (X.dep_merged + A * X.merged.mean()) / (X.dep_n + A)
    for v in LABELS:
        X[f"dep_risk_{v}"] = X[f"dep_rate_{v}"] - 0.5 * X.dep_merge_rate      # E5's fixed combination
    return chk


def frozen_repo_rates(X):
    """exploratory: repository record frozen at the cutoff (PRs closed before 2025-10-01) for test PRs"""
    qt = np.minimum(X.created_t.values, CUTOFF)
    W = np.column_stack([X[f"{k}_{v}"].values.astype(np.int64) for v in LABELS for k in ("fb", "fail")])
    P = sweep_prior(X.repo_code.values, qt, X.closed_t.values, W)
    out = {}
    for i, v in enumerate(LABELS):
        out[v] = (P[:, 2 * i + 1] + A * X[f"g_{v}"].values) / (P[:, 2 * i] + A)
    return qt, out


def file_lists(X):
    """per-PR size covariates and (PR, unit) tables for top-level areas, depth-2 areas and files; the same for top-level
    areas without merge commits (exploratory)"""
    ids = pa.array(X.id.values)
    fmap, smap, parts, all_pr_ids = {}, {}, [], []

    def encode(col, mapping):
        codes, uniq = pd.factorize(col.to_pandas())
        return np.fromiter((mapping.setdefault(u, len(mapping)) for u in uniq), np.int64, len(uniq))[codes]

    for b in pq.ParquetFile(FILES).iter_batches(batch_size=1_000_000, columns=["pr_id", "sha", "filename", "additions", "deletions"]):
        all_pr_ids.append(np.unique(b.column("pr_id").to_numpy()))
        b = b.filter(pc.and_(pc.is_valid(b.column("filename")), pc.is_in(b.column("pr_id"), value_set=ids)))
        parts.append(pd.DataFrame({"pr_id": b.column("pr_id").to_numpy(), "scode": encode(b.column("sha"), smap),
                                   "fcode": encode(b.column("filename"), fmap),
                                   "lines": np.nan_to_num(b.column("additions").to_numpy(zero_copy_only=False))
                                   + np.nan_to_num(b.column("deletions").to_numpy(zero_copy_only=False))}))
    f = pd.concat(parts, ignore_index=True).drop_duplicates(["pr_id", "scode", "fcode"])
    del parts
    all_pr_ids = np.unique(np.concatenate(all_pr_ids))
    # descriptive: closed PRs with commit rows but no changed file
    nofile_rows = np.setdiff1d(np.intersect1d(all_pr_ids, X.id.values), np.unique(f.pr_id.values))
    funiq = pd.Series(list(fmap))                      # dict insertion order = code order
    shas = list(smap)
    del fmap, smap
    pos = pd.Series(np.arange(len(X)), index=X.id.values)
    f["pr"] = pos.reindex(f.pr_id.values).values
    p1 = funiq.str.partition("/")
    p2 = p1[2].str.partition("/")
    a1 = np.where(p1[1] == "/", p1[0], ROOT_AREA)
    a2 = np.where(p2[1] == "/", p1[0] + "/" + p2[0], a1)
    a1code = pd.factorize(a1)[0]
    a2code = pd.factorize(a2)[0]
    alt = pd.factorize(np.where(p1[1] == "/", p1[0], funiq.values))[0]   # descriptive: each root file its own "directory"
    del p1, p2, a1, a2
    merge_shas, nf_msgs = set(), []
    nf_ids = pa.array(nofile_rows)
    for b in pq.ParquetFile(COMMITS).iter_batches(batch_size=200_000, columns=["sha", "pr_id", "message"]):
        hit = pc.fill_null(pc.match_substring_regex(b.column("message"), pattern=MERGE_COMMIT.pattern), False)
        merge_shas.update(b.filter(hit).column("sha").to_pylist())
        s = b.filter(pc.is_in(b.column("pr_id"), value_set=nf_ids))
        if len(s):
            nf_msgs.append(pd.DataFrame({"pr_id": s.column("pr_id").to_numpy(), "msg": s.column("message").to_pandas()}))
    nfm = pd.concat(nf_msgs, ignore_index=True)
    nfm["plan"] = nfm.msg.fillna("").str.strip().str.lower().str.startswith("initial plan")
    nfg = nfm.groupby("pr_id").agg(n=("plan", "size"), plan=("plan", "all"))
    share_single_plan = float(((nfg.n == 1) & nfg.plan).sum()) / len(nofile_rows)
    del nf_msgs, nfm, nfg
    sha_is_merge = np.fromiter((s in merge_shas for s in shas), bool, len(shas))
    del shas, merge_shas
    f["merge_commit"] = sha_is_merge[f.scode.values]
    size = f.groupby("pr").agg(lines=("lines", "sum"), n_files=("fcode", "nunique"))
    u = f[["pr", "fcode"]].drop_duplicates()
    units = {"top": pd.DataFrame({"pr": u.pr.values, "unit": a1code[u.fcode.values]}).drop_duplicates(ignore_index=True),
             "depth2": pd.DataFrame({"pr": u.pr.values, "unit": a2code[u.fcode.values]}).drop_duplicates(ignore_index=True),
             "file": pd.DataFrame({"pr": u.pr.values, "unit": u.fcode.values})}
    fn = f[~f.merge_commit]
    un = fn[["pr", "fcode"]].drop_duplicates()
    units["top_no_merge"] = pd.DataFrame({"pr": un.pr.values, "unit": a1code[un.fcode.values]}).drop_duplicates(ignore_index=True)
    size_nm = fn.groupby("pr").agg(lines=("lines", "sum"), n_files=("fcode", "nunique"))
    n_alt = pd.DataFrame({"pr": u.pr.values, "a": alt[u.fcode.values]}).drop_duplicates().groupby("pr").size()
    has_row = np.isin(X.id.values, all_pr_ids)
    desc = {"share_closed_prs_with_any_commit_row": r4(has_row.mean()),
            "n_closed_prs_without_any_commit_row": int((~has_row).sum()),
            "n_test_prs_without_any_commit_row": int((~has_row & X.test.values).sum()),
            "n_closed_prs_with_commit_rows_but_no_changed_file": int(len(nofile_rows)),
            "share_of_those_whose_only_commit_is_an_initial_plan_commit": r4(share_single_plan),
            "share_single_top_level_dir_if_each_root_file_counts_separately": r4((n_alt == 1).mean()),
            "file_rows_used": int(len(f)), "distinct_files": int(len(funiq)), "distinct_top_level_areas": int(a1code.max() + 1),
            "distinct_depth2_areas": int(a2code.max() + 1),
            "share_of_file_rows_from_merge_commits": r4(f.merge_commit.mean()),
            "prs_with_a_merge_commit_that_changes_files": int(f[f.merge_commit].pr.nunique()),
            "merge_commit_rule": "commit message starts with 'Merge branch', 'Merge remote-tracking branch', 'Merge pull request' or 'Merge ... into '"}
    return units, size, size_nm, desc


def unit_scores(X, U, query_t=None, rrepo=None, keep=False, extra=False):
    """records for one unit type: prior counts per (repository, unit) on every label (event sweep), smoothed toward the
    repository rate on the same label; per-PR score = max over the PR's units (extra: also the mean, exploratory, and
    the feedback history of the most-reviewed unit)"""
    pr = U.pr.values
    key = X.repo_code.values[pr].astype(np.int64) * (int(U.unit.max()) + 1) + U.unit.values
    gid = pd.factorize(key)[0]
    del key
    lab = [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")]
    W = np.column_stack([np.ones(len(U), np.int8)] + [X[c].values[pr].astype(np.int8) for c in lab])
    qt = X.created_t.values if query_t is None else query_t
    P = np.empty(W.shape, np.int32)
    n_chunks = int(np.ceil(len(U) / 1_500_000))        # groups are independent: sweep them in chunks to bound memory
    for c in range(n_chunks):
        ix = np.flatnonzero(gid % n_chunks == c)
        P[ix] = sweep_prior(gid[ix], qt[pr[ix]], X.closed_t.values[pr[ix]], W[ix])
    del W, gid
    per = pd.DataFrame(index=X.index)
    per["n_units"] = np.bincount(pr, minlength=len(X))
    tab = pd.DataFrame({"pr": pr, "unit": U.unit.values, "n_prior": P[:, 0]}) if keep else None
    for i, v in enumerate(LABELS):
        nfb, nfail = P[:, 1 + 2 * i], P[:, 2 + 2 * i]
        rr = (X[f"r_repo_{v}"].values if rrepo is None else rrepo[v])[pr]
        r = pd.Series((nfail + A * rr) / (nfb + A))
        per[f"score_{v}"] = r.groupby(pr).max().reindex(X.index).values
        if extra:
            per[f"mean_{v}"] = r.groupby(pr).mean().reindex(X.index).values
            per[f"hist_{v}"] = pd.Series(nfb).groupby(pr).max().reindex(X.index).values
        if keep:
            tab[f"nfb_{v}"], tab[f"nfail_{v}"] = nfb, nfail
    del P
    gc.collect()
    return per, tab


def verify_sweep(X, tables, n=N_VERIFY, seed=0):
    """brute force on a random sample of PRs with file lists: recount every unit record and the repository record from
    the raw (PR, unit) lists and compare with the event sweep / prior_counts"""
    rng = np.random.default_rng(seed)
    have = np.flatnonzero(np.bincount(tables["top"].pr.values, minlength=len(X)) > 0)
    sample = np.sort(rng.choice(have, n, replace=False))
    Xr = X[X.repo_code.isin(set(X.repo_code.values[sample]))]
    lab = [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")]
    res = {"n_prs": int(n), "seed": seed, "n_test_period_prs": int(X.test.values[sample].sum())}
    for name, U in tables.items():
        Ur = U[U.pr.isin(Xr.index)]
        byunit = Ur.groupby("pr").unit.apply(set)
        mism = checked = nonzero = 0
        for p in sample:
            prior = Xr.index[(Xr.repo_code.values == X.repo_code.values[p]) & (Xr.closed_t.values < X.created_t.values[p])]
            pu = byunit.reindex(prior).dropna()
            for row in Ur[Ur.pr == p].itertuples(index=False):
                hit = np.asarray(pu.index[[row.unit in s for s in pu.values]] if len(pu) else [], int)
                brute = [len(hit)] + [int(X[c].values[hit].sum()) for c in lab]
                fast = [int(row.n_prior)] + [int(getattr(row, f"n{c}")) for c in lab]
                mism += brute != fast
                checked += 1
                nonzero += brute[0] > 0
        res[name] = {"units_checked": checked, "units_with_prior_history": nonzero, "mismatches": mism}
    mism = 0
    for p in sample:
        prior = Xr[(Xr.repo_code == X.repo_code.values[p]) & (Xr.closed_t < X.created_t.values[p])]
        for v in LABELS:
            mism += int(int(prior[f"fb_{v}"].sum()) != int(X[f"rep_fb_{v}"].values[p]))
            mism += int(int(prior[f"fail_{v}"].sum()) != int(X[f"rep_fail_{v}"].values[p]))
    res["repository_record_mismatches_all_labels"] = mism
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
    for repo, g in D.groupby("repo_url", sort=True):
        y = g[ycol].values.astype(bool)
        pos, neg = g.index.values[y], g.index.values[~y]
        m = len(pos) * len(neg)
        if m == 0:
            continue
        sel = rng.choice(m, cap, replace=False) if m > cap else np.arange(m)
        P.append(pos[sel // len(neg)]); N.append(neg[sel % len(neg)]); R.append(np.full(len(sel), len(allp)))
        allp.append((pos, neg))
    return np.concatenate(P), np.concatenate(N), np.concatenate(R), allp


def repo_auc_counts(ps, ns):
    a = np.sort(ns)
    lo, hi = np.searchsorted(a, ps, "left"), np.searchsorted(a, ps, "right")
    return lo.sum() + 0.5 * (hi - lo).sum(), len(a) * len(ps)


def within_auc(D, ycol, scores, seed=0, boot_seed=0):
    """pooled AUC over capped pairs (pre-registered), equal-repository-weight AUC (all pairs of each repository) and,
    descriptively, the pooled AUC over all pairs. Several scores on the same pairs and the same repository-cluster
    bootstrap draws, so differences between scores are paired."""
    P, N, R, allp = capped_pairs(D, ycol, seed=seed)
    nrep = len(allp)
    W = boot_weights(nrep, boot_seed)
    nr = np.bincount(R, minlength=nrep).astype(float)
    out = {"n_prs": int(len(D)), "n_failures": int(D[ycol].sum()), "n_repos_in_sample": int(D.repo_url.nunique()),
           "n_repos_with_pairs": int(nrep), "n_pairs_capped": int(len(P)),
           "n_pairs_all": int(sum(len(p) * len(n) for p, n in allp)), "scores": {}}
    boots = {}
    for name, col in scores.items():
        s = pd.Series(D[col].values.astype(float), index=D.index)
        sp, sn = s.loc[P].values, s.loc[N].values
        cr = np.bincount(R, weights=(sp > sn) + 0.5 * (sp == sn), minlength=nrep)
        cn = np.array([repo_auc_counts(s.loc[p].values, s.loc[n].values) for p, n in allp])
        eq = cn[:, 0] / cn[:, 1]
        bp, be = (W @ cr) / (W @ nr), (W @ eq) / W.sum(1)
        boots[name] = (bp, be)
        diff = sp != sn
        out["scores"][name] = {"auc": r4(cr.sum() / nr.sum()), "ci95": ci(bp), "ci95_lower_6dp": round(float(np.percentile(bp, 2.5)), 6),
                               "auc_equal_repo_weight": r4(eq.mean()), "ci95_equal_repo_weight": ci(be),
                               "auc_all_pairs": r4(cn[:, 0].sum() / cn[:, 1].sum()),
                               "share_tied_pairs": r4(1 - diff.mean()),
                               "auc_among_untied_pairs": r4((sp[diff] > sn[diff]).mean()) if diff.any() else None}
    names = list(scores)
    if len(names) > 1:
        out["paired_differences"] = {}
        for other in names[1:]:
            d, de = boots[names[0]][0] - boots[other][0], boots[names[0]][1] - boots[other][1]
            out["paired_differences"][f"{names[0]}_minus_{other}"] = {
                "diff": r4(out["scores"][names[0]]["auc"] - out["scores"][other]["auc"]), "ci95": ci(d),
                "diff_equal_repo_weight": r4(out["scores"][names[0]]["auc_equal_repo_weight"] - out["scores"][other]["auc_equal_repo_weight"]),
                "ci95_equal_repo_weight": ci(de)}
    out["_pairs"] = (P, N, R, allp)
    return out


def strip(d):
    return {k: v for k, v in d.items() if not k.startswith("_")}


# ----------------------------------------------------------------------------------------------------------------
# H2: exact conditional logit (repository strata) with a repository-cluster bootstrap
# ----------------------------------------------------------------------------------------------------------------
def _flip(Xg, yg):
    """the conditional likelihood is unchanged when events and non-events swap and x -> -x; use the smaller side"""
    k = int(yg.sum())
    return (-Xg, 1 - yg, len(yg) - k) if k > len(yg) - k else (Xg, yg, k)


def _stratum(Xg, yg, beta):
    """exact log-likelihood, score and Hessian of one stratum. Log-space recursion over items for the elementary
    symmetric polynomial e_k(exp(x beta)), propagating the conditional mean and second moment of the summed covariates
    of the event set (each update is a convex combination, so it is numerically stable)."""
    Xg, yg, k = _flip(Xg, yg)
    n, p = Xg.shape
    u = Xg @ beta
    logE = np.full(k + 1, -np.inf); logE[0] = 0.0
    M = np.zeros((k + 1, p)); S = np.zeros((k + 1, p, p))
    for i in range(n):
        j = min(i + 1, k)
        x = Xg[i]
        b = u[i] + logE[:j]
        new = np.logaddexp(logE[1:j + 1], b)
        pi = np.exp(b - new); q = 1.0 - pi
        Mp = M[:j]
        S[1:j + 1] = q[:, None, None] * S[1:j + 1] + pi[:, None, None] * (
            S[:j] + Mp[:, :, None] * x[None, None, :] + x[None, :, None] * Mp[:, None, :] + np.outer(x, x)[None])
        M[1:j + 1] = q[:, None] * M[1:j + 1] + pi[:, None] * (Mp + x)
        logE[1:j + 1] = new
    sx = Xg[yg == 1].sum(0)
    return float(beta @ sx - logE[k]), sx - M[k], -(S[k] - np.outer(M[k], M[k]))


def _stratum_grad_batch(Xg, yg, Betas):
    """score of one stratum at many parameter vectors at once (rows of Betas)"""
    Xg, yg, k = _flip(Xg, yg)
    U = Xg @ Betas.T
    nb, p = Betas.shape[0], Xg.shape[1]
    logE = np.full((nb, k + 1), -np.inf); logE[:, 0] = 0.0
    M = np.zeros((nb, k + 1, p))
    for i in range(len(Xg)):
        j = min(i + 1, k)
        b = U[i][:, None] + logE[:, :j]
        new = np.logaddexp(logE[:, 1:j + 1], b)
        pi = np.exp(b - new)[..., None]
        M[:, 1:j + 1] = (1.0 - pi) * M[:, 1:j + 1] + pi * (M[:, :j] + Xg[i])
        logE[:, 1:j + 1] = new
    return Xg[yg == 1].sum(0)[None, :] - M[:, k]


def clogit(D, ycol, xcols, cluster="repo_url", seed=0, validate=0, tol=1e-9):
    """Conditional logit with repository strata; exact conditional likelihood, Newton-Raphson.
    Repository-cluster bootstrap: B multinomial draws over all repositories in the sample; replicate b solves
    sum_g m_bg s_g(beta) = 0. Replicate estimates use one Newton step from the full-sample estimate with exact
    per-repository scores s_g and Hessians H_g (linearized bootstrap). `validate` replicates (random subset) are also
    solved exactly to convergence, and the largest discrepancy is reported."""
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
    for it in range(100):
        Gs, Hs = np.zeros(p), np.zeros((p, p))
        for g in inf:
            _, s, h = _stratum(Xm[idx[g]], y[idx[g]], beta)
            Gs += s; Hs += h
        step = np.linalg.solve(-Hs, Gs)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    s_g = np.zeros((len(inf), p)); H_g = np.zeros((len(inf), p, p)); ll = 0.0
    for r, g in enumerate(inf):
        l, s_g[r], H_g[r] = _stratum(Xm[idx[g]], y[idx[g]], beta)
        ll += l
    Vinv = np.linalg.inv(-H_g.sum(0))
    V_cr = Vinv @ (s_g.T @ s_g) @ Vinv * len(inf) / max(len(inf) - 1, 1)
    W = boot_weights(G, seed)[:, inf]
    Ib = np.einsum("bg,gij->bij", W, -H_g)
    boot = beta[None, :] + np.linalg.solve(Ib, (W @ s_g)[..., None])[..., 0]
    res = {"n": int(len(D)), "n_events": int(y.sum()), "n_repositories": int(G), "n_informative_repositories": int(len(inf)),
           "n_prs_in_informative_repositories": int(sum(len(idx[g]) for g in inf)), "newton_iterations": it + 1,
           "max_abs_score_at_estimate": float(np.max(np.abs(s_g.sum(0)))), "loglik": round(ll, 3), "coef": {},
           "bootstrap": "one-step linearized repository-cluster bootstrap (exact per-repository scores and Hessians)"}
    for j, c in enumerate(xcols):
        res["coef"][c] = {"estimate": r4(beta[j]), "odds_ratio": r4(np.exp(beta[j])), "ci95_cluster_bootstrap": ci(boot[:, j]),
                          "ci95_cluster_bootstrap_6dp": ci(boot[:, j], 6), "se_cluster_robust": r4(np.sqrt(V_cr[j, j])),
                          "ci95_cluster_robust_normal": [r4(beta[j] - 1.96 * np.sqrt(V_cr[j, j])), r4(beta[j] + 1.96 * np.sqrt(V_cr[j, j]))],
                          "share_of_replicates_le_0": r4(np.mean(boot[:, j] <= 0))}
    if validate:
        sub = np.sort(np.random.default_rng(seed + 1).choice(B, validate, replace=False))
        cur = boot[sub].copy()
        for rep in range(10):
            Sb = np.zeros_like(cur)
            for r, g in enumerate(inf):
                Sb += W[sub, r][:, None] * _stratum_grad_batch(Xm[idx[g]], y[idx[g]], cur)
            step = np.linalg.solve(Ib[sub], Sb[..., None])[..., 0]
            cur = cur + step
            if np.max(np.abs(step)) < 1e-8:
                break
        res["validation_of_one_step_bootstrap"] = {
            "replicates_refit_exactly": int(validate), "iterations": rep + 1,
            "max_abs_diff_exact_minus_one_step": {c: float(f"{np.max(np.abs(cur[:, j] - boot[sub, j])):.2e}") for j, c in enumerate(xcols)},
            "median_abs_diff_exact_minus_one_step": {c: float(f"{np.median(np.abs(cur[:, j] - boot[sub, j])):.2e}") for j, c in enumerate(xcols)},
            "coef_se_of_bootstrap": {c: r4(np.std(boot[:, j])) for j, c in enumerate(xcols)}}
    return res


def h2(T, v, score, size_cols=("log_lines", "log_files"), extra=(), validate=0, with_files_only=False):
    """registered sample: all test PRs with feedback. A PR without changed files touches no area, so its area score is
    the repository record (as in H3) and its size is 0. with_files_only=True drops those PRs (reported alongside)."""
    keep = (T[f"fb_{v}"] & (T.n_areas > 0)) if with_files_only else T[f"fb_{v}"]
    D = T[keep].copy()
    m, s = D[score].mean(), D[score].std()
    D["z_score"] = (D[score] - m) / s
    cols = ["z_score"] + list(size_cols)
    for e in extra:
        D[f"z_{e}"] = (D[e] - D[e].mean()) / D[e].std()
        cols.append(f"z_{e}")
    r = clogit(D, f"fail_{v}", cols, validate=validate)
    r["sample"] = ("test PRs with feedback and at least one changed file" if with_files_only else
                   "all test PRs with feedback (registered); PRs without changed files get the repository record as "
                   "area score and size 0")
    r["n_prs_without_changed_files"] = int((D.n_areas == 0).sum())
    r["score_mean_sd_used_for_standardization"] = [r4(m), r4(s)]
    a = r["coef"]["z_score"]
    r["holds"] = bool(a["estimate"] > 0 and a["ci95_cluster_bootstrap_6dp"][0] > 0)
    return r


# ----------------------------------------------------------------------------------------------------------------
# H3: lanes
# ----------------------------------------------------------------------------------------------------------------
def make_lane(T, pool, score, n_take):
    """lowest scores in the pool (stable sort in e4_features row order, as E5); also the fractional tie-robust lane:
    PRs tied at the boundary score enter with equal weight"""
    cand = T[pool].sort_values(score, kind="stable")
    mask = pd.Series(T.index.isin(cand.index[:n_take]), index=T.index)
    cut = cand[score].iloc[n_take - 1]
    below = T[score] < cut
    tied = pool & (T[score] == cut)
    w = pd.Series(np.where(pool & below, 1.0, 0.0), index=T.index)
    w[tied] = (n_take - (pool & below).sum()) / tied.sum()
    return mask, w, {"boundary_score": r4(cut), "pool_prs_at_boundary_score": int(tied.sum()),
                     "lane_prs_at_boundary_score": int((mask & tied).sum())}


def lane_stats(T, mask, v):
    L = T[mask]
    fb, fl = f"fb_{v}", f"fail_{v}"
    top = L.groupby("repo_url").size().sort_values(ascending=False)
    return {"coverage": r4(mask.mean()), "n_prs": int(mask.sum()), "n_with_feedback": int(L[fb].sum()),
            "fail_rate_given_feedback": r4(L[fl].sum() / max(L[fb].sum(), 1)),
            "fail_rate_given_feedback_rest_of_test": r4(T[~mask][fl].sum() / max(T[~mask][fb].sum(), 1)),
            "feedback_rate": r4(L[fb].mean()), "merge_rate": r4(L.merged.mean()),
            "share_of_all_test_failures_in_lane": r4(L[fl].sum() / max(T[fl].sum(), 1)),
            "n_repos": int(L.repo_url.nunique()), "top1_repo_share": r4(top.iloc[0] / len(L)),
            "repos_holding_half_the_lane": int(np.searchsorted(np.cumsum(top.values), 0.5 * len(L)) + 1)}


def paired_lane_diff(T, lanes, v, seed=0):
    """failure rate among lane PRs with feedback (lanes may carry fractional weights); paired repository-cluster
    bootstrap with lanes held fixed (B draws over all test repositories, as in E5). First lane minus each other."""
    codes, uniq = pd.factorize(T.repo_url)
    W = boot_weights(len(uniq), seed)
    fb, fl = T[f"fb_{v}"].values.astype(float), T[f"fail_{v}"].values.astype(float)
    rates = {}
    for name, w in lanes.items():
        w = np.asarray(w, float)
        a = np.bincount(codes, weights=fl * w, minlength=len(uniq))
        b = np.bincount(codes, weights=fb * w, minlength=len(uniq))
        rates[name] = (a.sum() / b.sum(), (W @ a) / (W @ b))
    names = list(lanes)
    out = {n: {"fail_rate": r4(rates[n][0]), "ci95": ci(rates[n][1])} for n in names}
    for o in names[1:]:
        d = rates[names[0]][1] - rates[o][1]
        out[f"{names[0]}_minus_{o}"] = {"diff": r4(rates[names[0]][0] - rates[o][0]), "ci95": ci(d),
                                        "ci95_6dp": ci(d, 6), "share_of_replicates_ge_0": r4(np.mean(d >= 0))}
    return out


def h3(T, v, score, n_take, pool=None, ref=None, seeds=()):
    """area lane vs repository lane (or `ref` lane) in the same pool; pre-registered statistic plus descriptives"""
    pool = (T[f"rep_fb_{v}"] >= MIN_REPO_FB) if pool is None else pool
    ref = f"r_repo_{v}" if ref is None else ref
    m_a, w_a, tie_a = make_lane(T, pool, score, n_take)
    m_r, w_r, tie_r = make_lane(T, pool, ref, n_take)
    out = {"pool_size": int(pool.sum()), "pool_share_of_test": r4(pool.mean()), "lane_size": int(n_take),
           "pool_fail_rate_given_feedback": r4(T[pool][f"fail_{v}"].sum() / T[pool][f"fb_{v}"].sum()),
           "lane_by_score": {**lane_stats(T, m_a, v), **tie_a}, "lane_by_reference": {**lane_stats(T, m_r, v), **tie_r},
           "lane_overlap_share": r4((m_a & m_r).sum() / n_take)}
    pr = paired_lane_diff(T, {"score": m_a, "reference": m_r}, v)
    d = pr["score_minus_reference"]
    out["failure_rate_difference_score_minus_reference"] = d
    out["holds"] = bool(d["ci95_6dp"][1] < 0)
    tr = paired_lane_diff(T, {"score": w_a, "reference": w_r}, v)["score_minus_reference"]
    out["tie_robust_fractional_lanes"] = {"diff": tr["diff"], "ci95": tr["ci95"], "ci95_6dp": tr["ci95_6dp"],
                                          "rule": "PRs tied at the boundary score share the remaining lane slots equally"}
    if seeds:
        ups = [paired_lane_diff(T, {"score": m_a, "reference": m_r}, v, seed=s)["score_minus_reference"]["ci95_6dp"][1] for s in seeds]
        out["bootstrap_seed_sensitivity"] = {"seeds": list(seeds), "ci95_upper_6dp": ups,
                                             "share_of_seeds_with_upper_below_0": r4(np.mean(np.array(ups) < 0))}
    return out


# ----------------------------------------------------------------------------------------------------------------
# exploratory: placebo areas (calibrates the within-repository AUC of an online record)
# ----------------------------------------------------------------------------------------------------------------
def placebo_auc(X, U, H1s, R=N_PLACEBO, seed=7, by_month=False):
    """area sets permuted among PRs of the same repository with the same number of areas (by_month: and opened in the
    same calendar month), records rebuilt, H1 AUC recomputed on the identical capped pairs. Keeps outcomes, timing and
    the repository record; breaks only the link between a PR's real areas and its outcome."""
    n_units = np.bincount(U.pr.values, minlength=len(X))
    prs = np.flatnonzero(n_units > 0)
    strat = X.repo_code.values[prs].astype(np.int64) * (int(n_units.max()) + 1) + n_units[prs]
    if by_month:
        dt = pd.to_datetime(X.created_t.values[prs], unit="s")
        strat = pd.factorize(pd.MultiIndex.from_arrays([strat, dt.year * 12 + dt.month]))[0].astype(np.int64)
    srt = prs[np.lexsort((prs, strat))]
    rng = np.random.default_rng(seed)
    lab = [f"{k}_{v}" for v in LABELS for k in ("fb", "fail")]
    out = {v: {"pooled": [], "equal": []} for v in H1s}
    rep = X.repo_code.values.astype(np.int64)
    for it in range(R):
        shuf = prs[np.lexsort((rng.random(len(prs)), strat))]
        mapping = np.empty(len(X), np.int64)
        mapping[srt] = shuf                       # area set of srt[i] goes to shuf[i] (same stratum)
        pr = mapping[U.pr.values]
        key = rep[pr] * (int(U.unit.max()) + 1) + U.unit.values
        gid = pd.factorize(key)[0]
        W = np.column_stack([X[c].values[pr].astype(np.int64) for c in lab])
        P = sweep_prior(gid, X.created_t.values[pr], X.closed_t.values[pr], W)
        for v, (P_, N_, R_, allp) in H1s.items():
            i = LABELS.index(v)
            rr = X[f"r_repo_{v}"].values[pr]
            r = (P[:, 2 * i + 1] + A * rr) / (P[:, 2 * i] + A)
            sc = np.full(len(X), np.nan)
            single = n_units[pr] == 1
            sc[pr[single]] = r[single]
            sp, sn = sc[P_], sc[N_]
            nrep = len(allp)
            cr = np.bincount(R_, weights=(sp > sn) + 0.5 * (sp == sn), minlength=nrep)
            nr = np.bincount(R_, minlength=nrep)
            eq = np.array([repo_auc_counts(sc[p], sc[n]) for p, n in allp])
            out[v]["pooled"].append(cr.sum() / nr.sum())
            out[v]["equal"].append(np.mean(eq[:, 0] / eq[:, 1]))
    return out


# ----------------------------------------------------------------------------------------------------------------
def main():
    res = {"study": "E7: are autonomy limits local to code areas? (pre-registered: E7_PREREG.md, with Amendment 1)",
           "labels": {"third": "registered primary: reports by human accounts other than the PR's own that do not address a coding agent",
                      "other": "co-primary under Amendment 1: excludes only the PR's own account",
                      "any": "secondary: the original Study E label"},
           "settings": {"test_period": "PRs opened on or after 2025-10-01 UTC", "smoothing_pseudo_count": A, "bootstrap_B": B,
                        "h1_pair_cap_per_repo": CAP, "h1_pair_seed": 0, "bootstrap_seed": 0, "lane_coverage": LANE,
                        "h3_min_prior_repo_prs_with_feedback": MIN_REPO_FB,
                        "global_rate": "fail_<v> / fb_<v> over all 332,406 closed PRs, as in track_record.py and E5"}}
    X = load_universe()
    log("universe", len(X))

    # ---------------- reproduction of existing results (the 'any' label and the label counts) ----------------
    cl = json.load(open(CLEAN_JSON))["test_period"]
    Tt = X[X.test]
    repro = {"fb_any_equals_extract_has_human_feedback": bool((X.fb_any == X.has_human_feedback).all()),
             "fail_any_equals_extract_fail": bool((X.fail_any == X.fail).all()), "test_period_label_counts_vs_clean_label_json": {}}
    for v in LABELS:
        mine = {"n_feedback": int(Tt[f"fb_{v}"].sum()), "n_fail": int(Tt[f"fail_{v}"].sum()),
                "fail_rate_given_feedback": r4(Tt[f"fail_{v}"].sum() / Tt[f"fb_{v}"].sum())}
        theirs = {k: cl[v][k] for k in mine}
        repro["test_period_label_counts_vs_clean_label_json"][v] = {"recomputed": mine, "clean_label_json": theirs, "equal": mine == theirs}
    repro["any_label_records_from_prior_counts_equal_e4_features"] = build_records(X)
    gid = X.repo_code.values
    Wr = np.c_[np.ones(len(X), np.int64), X.merged.values, X.fb_any.values, X.fail_any.values].astype(np.int64)
    Pr = sweep_prior(gid, X.created_t.values, X.closed_t.values, Wr)
    repro["event_sweep_equals_prior_counts_repository_record_any"] = bool(
        all(np.array_equal(Pr[:, j], X[c].values.astype(np.int64)) for j, c in enumerate(["rep_n", "rep_merged", "rep_fb", "rep_fail"])))
    T = X[X.test].copy()
    n_take = int(round(LANE * len(T)))
    # E5 deployment-record lane (any label), recomputed with this script's lane code
    e5 = [p for p in json.load(open(E5_JSON))["policies"] if p["signal"] == "deployment record"
          and p.get("min_prior_prs_with_feedback") == 5 and p["target_coverage"] == 0.2][0]
    m5, _, _ = make_lane(T, T.dep_fb_any >= 5, "dep_risk_any", n_take)
    ls = lane_stats(T, m5, "any")
    mine = {"n_fast_tracked": ls["n_prs"], "fail_rate_ft": ls["fail_rate_given_feedback"], "merge_rate_ft": ls["merge_rate"],
            "share_of_failures_in_fast_lane": ls["share_of_all_test_failures_in_lane"]}
    repro["E5_deployment_record_lane_any"] = {"recomputed": mine, "autonomy_limits_json": {k: e5[k] for k in mine},
                                              "equal": all(mine[k] == e5[k] for k in mine)}
    # E2 within-repository AUC of the deployment record (any label): logistic model on the deployment features
    e2 = json.load(open(E2_JSON))["human-reported failure | feedback, deployment has >=3 prior PRs with feedback"]["track_record_only"]
    g_fail = X.fail.sum() / X.has_human_feedback.sum()
    Z = pd.DataFrame({"dep_merge_rate": X.dep_merge_rate, "dep_fail_rate": (X.dep_fail + A * g_fail) / (X.dep_fb + A),
                      "dep_log_n": np.log1p(X.dep_n)})
    msk = X.has_human_feedback & (X.dep_fb >= 3)
    tr, te = msk & ~X.test, msk & X.test
    lr = LogisticRegression(max_iter=2000, C=1.0).fit(Z[tr].values, X.fail[tr].astype(int).values)
    s2 = lr.predict_proba(Z[te].values)[:, 1]
    repro["E2_deployment_record_failure_auc_any"] = {
        "recomputed": {"auc": r4(roc_auc_score(X.fail[te].astype(int), s2)),
                       "auc_within_repo": r4(within_group_auc(X.fail[te].astype(int).values, s2, X.repo_url[te].values))},
        "track_record_json": {"auc": e2["auc"], "auc_within_repo": e2["auc_within_repo"]}}
    repro["E2_deployment_record_failure_auc_any"]["equal"] = repro["E2_deployment_record_failure_auc_any"]["recomputed"] == \
        repro["E2_deployment_record_failure_auc_any"]["track_record_json"]
    res["reproduction_of_existing_results"] = repro
    log("reproduction", json.dumps(repro))

    # ---------------- file lists, areas, records ----------------
    units, size, size_nm, fdesc = file_lists(X)
    log("file lists", fdesc)
    per, tabs = {}, {}
    for ut in ("top", "depth2", "file"):
        per[ut], tabs[ut] = unit_scores(X, units[ut], keep=True, extra=(ut == "top"))
        log("records", ut, len(units[ut]))
    res["sweep_verification_brute_force"] = verify_sweep(X, tabs)
    log("verification", res["sweep_verification_brute_force"])
    tabs = None
    per["top_no_merge"], _ = unit_scores(X, units["top_no_merge"])
    qt, frr = frozen_repo_rates(X)
    for ut in ("top", "depth2", "file"):
        per[f"{ut}_frozen"], _ = unit_scores(X, units[ut], query_t=qt, rrepo=frr)
    log("frozen records")
    X = X.join(size.reindex(X.index))
    X["n_areas"] = per["top"].n_units.values
    X["n_depth2"] = per["depth2"].n_units.values
    X["log_lines"] = np.log1p(X.lines.fillna(0))
    X["log_files"] = np.log1p(X.n_files.fillna(0))
    for v in LABELS:
        rr = X[f"r_repo_{v}"]
        X[f"area_{v}"] = per["top"][f"score_{v}"].fillna(rr).values        # no changed files -> repository rate (H3 only)
        X[f"area_mean_{v}"] = per["top"][f"mean_{v}"].fillna(rr).values
        X[f"d2_{v}"] = per["depth2"][f"score_{v}"].fillna(rr).values
        X[f"file_{v}"] = per["file"][f"score_{v}"].fillna(rr).values
        X[f"area_hist_{v}"] = per["top"][f"hist_{v}"].fillna(0).values
        X[f"r_repo_frozen_{v}"] = frr[v]
        for ut in ("top", "depth2", "file"):
            X[f"{ut}_frozen_{v}"] = per[f"{ut}_frozen"][f"score_{v}"].fillna(pd.Series(frr[v], index=X.index)).values
        X[f"combined_{v}"] = X[f"dep_risk_{v}"] + X[f"area_{v}"] - rr       # deployment record + area excess over repo
    T = X[X.test].copy()
    na = per["top"].n_units
    tna = na[X.test.values]
    res["data"] = {
        "n_closed_prs": int(len(X)), "n_test_prs": int(len(T)), "n_test_repositories": int(T.repo_url.nunique()),
        "share_closed_prs_with_changed_files": r4((na > 0).mean()), "share_test_prs_with_changed_files": r4((tna > 0).mean()),
        "prs_without_changed_files_note": "either no commit row at all (n_closed_prs_without_any_commit_row) or commit rows "
                                          "that change no file, almost all a single empty commit whose message starts with "
                                          "'Initial plan'; they touch no area",
        "median_files_per_pr": float(X.n_files.median()), "median_top_level_areas_per_pr": float(na[na > 0].median()),
        "share_single_top_level_area_among_prs_with_files": r4((na[na > 0] == 1).mean()),
        "share_single_top_level_area_among_test_prs_with_files": r4((tna[tna > 0] == 1).mean()),
        "median_depth2_areas_per_pr": float(per["depth2"].n_units[per["depth2"].n_units > 0].median()),
        "share_single_depth2_area_among_prs_with_files": r4((per["depth2"].n_units[per["depth2"].n_units > 0] == 1).mean()),
        "n_repo_area_units": int(units["top"].assign(r=X.repo_code.values[units["top"].pr.values]).groupby(["r", "unit"]).ngroups),
        **fdesc}
    for v in LABELS:
        tf = T[T[f"fb_{v}"] & (T.n_areas > 0)]
        res["data"][f"test_prs_with_feedback_{v}"] = {
            "n": int(T[f"fb_{v}"].sum()), "with_changed_files": int(len(tf)),
            "share_whose_most_reviewed_area_has_1plus_prior_feedback_prs": r4((tf[f"area_hist_{v}"] >= 1).mean()),
            "share_whose_most_reviewed_area_has_5plus_prior_feedback_prs": r4((tf[f"area_hist_{v}"] >= 5).mean())}
    log("data summary")

    # ---------------- pre-registered hypotheses, every label ----------------
    head, H1s = {}, {}
    for v in LABELS:
        h = {}
        D1 = T[T[f"fb_{v}"] & (T.n_areas == 1)]
        r1 = within_auc(D1, f"fail_{v}", {"area_score": f"area_{v}", "repository_record": f"r_repo_{v}"})
        H1s[v] = r1["_pairs"]
        a = r1["scores"]["area_score"]
        h["H1"] = {**strip(r1), "holds": bool(a["ci95_lower_6dp"] > 0.5)}
        log("H1", v, a["auc"], a["ci95"])
        h["H2"] = h2(T, v, f"area_{v}", validate=N_VALIDATE if v in PRIMARIES else 0)
        alt = h2(T, v, f"area_{v}", with_files_only=True)
        h["H2"]["alongside_prs_with_changed_files_only"] = {
            "n": alt["n"], "n_events": alt["n_events"], "coef": alt["coef"], "holds": alt["holds"]}
        log("H2", v, h["H2"]["coef"]["z_score"], "| with files only:", alt["coef"]["z_score"]["estimate"],
            alt["coef"]["z_score"]["ci95_cluster_bootstrap"])
        h["H3"] = h3(T, v, f"area_{v}", n_take, seeds=range(1, 21) if v in PRIMARIES else ())
        log("H3", v, h["H3"]["failure_rate_difference_score_minus_reference"])
        h["decision"] = {"code_areas_carry_within_repository_signal (requires H1 and H2)": bool(h["H1"]["holds"] and h["H2"]["holds"]),
                         "area_records_make_a_better_lane (requires H3)": bool(h["H3"]["holds"])}
        head[v] = h
    res["preregistered"] = head

    # ---------------- exploratory ----------------
    ex = {"note": "Exploratory, not confirmatory. The first five blocks are the exploratory analyses listed in the "
                  "pre-registration; the rest were added during the analysis and are labelled as additions."}
    # mechanics: placebo areas
    mech = {"what": "Within a repository, an online record counts a failed PR in the records of later PRs but never in "
                    "its own, and counts successes the same way; failures therefore sit below the PRs around them in any "
                    "record built from the same repository's outcomes. The registered H1 and H2 test against 0.5 and 0, "
                    "which this does not account for. The placebo keeps outcomes, timing and the repository record, "
                    "permutes area sets among PRs of the same repository with the same number of areas (second variant: "
                    "also opened in the same calendar month, which keeps more of the timing of area use), rebuilds "
                    "records and recomputes H1 on the identical pairs.", "n_permutations": N_PLACEBO, "seed": 7}
    for variant, bm in (("repo_and_area_count", False), ("repo_area_count_and_month", True)):
        pl = placebo_auc(X, units["top"], {v: H1s[v] for v in PRIMARIES}, by_month=bm)
        mech[variant] = {}
        for v in PRIMARIES:
            obs = head[v]["H1"]["scores"]["area_score"]
            pp, pe = np.array(pl[v]["pooled"]), np.array(pl[v]["equal"])
            mech[variant][v] = {
                "observed_auc": obs["auc"], "placebo_auc_mean": r4(pp.mean()), "placebo_auc_sd": r4(pp.std(ddof=1)),
                "placebo_auc_2.5_97.5": ci(pp), "observed_minus_placebo_mean": r4(obs["auc"] - pp.mean()),
                "share_of_placebos_at_or_above_observed": r4(np.mean(pp >= obs["auc"])),
                "observed_auc_equal_repo_weight": obs["auc_equal_repo_weight"], "placebo_auc_equal_repo_weight_mean": r4(pe.mean()),
                "share_of_placebos_at_or_above_observed_equal_repo_weight": r4(np.mean(pe >= obs["auc_equal_repo_weight"])),
                "repository_record_auc_same_pairs": head[v]["H1"]["scores"]["repository_record"]["auc"]}
        log("placebo", variant, {v: mech[variant][v]["placebo_auc_mean"] for v in PRIMARIES})
    ex["addition_mechanics_placebo_areas"] = mech

    # frozen records (no test-period outcome enters any test PR's score)
    fz = {"what": "records frozen at 2025-10-01: counts over PRs that closed before the test period, so no test-period "
                  "outcome enters any test PR's score and the mechanical effect above cannot arise. Smoothed toward the "
                  "repository record frozen at the same date."}
    for v in LABELS:
        D1 = T[T[f"fb_{v}"] & (T.n_areas == 1)]
        r1 = within_auc(D1, f"fail_{v}", {"area_score_frozen": f"top_frozen_{v}", "depth2_score_frozen": f"depth2_frozen_{v}",
                                          "file_score_frozen": f"file_frozen_{v}", "repository_record_frozen": f"r_repo_frozen_{v}"})
        fz[v] = {"H1_design_single_area_prs": strip(r1)}
        if v in PRIMARIES:
            fz[v]["H2_design"] = h2(T, v, f"top_frozen_{v}")
        log("frozen", v, r1["scores"]["area_score_frozen"]["auc"])
    ex["addition_frozen_records"] = fz

    # depth-2 areas
    d2 = {}
    for v in LABELS:
        D2 = T[T[f"fb_{v}"] & (T.n_depth2 == 1)]
        d2[v] = {"H1_design_single_depth2_prs": strip(within_auc(D2, f"fail_{v}", {"depth2_score": f"d2_{v}", "area_score": f"area_{v}",
                                                                                  "repository_record": f"r_repo_{v}"})),
                 "H3_design": h3(T, v, f"d2_{v}", n_take)}
        if v in PRIMARIES:
            d2[v]["H2_design"] = h2(T, v, f"d2_{v}")
        log("depth2", v)
    ex["depth2_areas"] = d2

    # file-level records
    fl = {"what": "record of the PR's files: earlier PRs of the same repository that touched the same file; score = "
                  "max over the PR's files, smoothed toward the repository rate"}
    for v in LABELS:
        D1 = T[T[f"fb_{v}"] & (T.n_areas == 1)]
        fl[v] = {"H1_design_single_area_prs": strip(within_auc(D1, f"fail_{v}", {"file_score": f"file_{v}", "area_score": f"area_{v}",
                                                                                "repository_record": f"r_repo_{v}"})),
                 "H3_design": h3(T, v, f"file_{v}", n_take)}
        if v in PRIMARIES:
            fl[v]["H2_design"] = h2(T, v, f"file_{v}")
        log("file", v)
    ex["file_level_records"] = fl

    ex["original_label_any"] = {"where": "preregistered.any holds H1-H3 on the original label with records rebuilt on it; "
                                         "every exploratory block also reports 'any'"}

    # multi-area PRs
    ma = {}
    for v in LABELS:
        DM = T[T[f"fb_{v}"] & (T.n_areas >= 2)]
        DA = T[T[f"fb_{v}"] & (T.n_areas >= 1)]
        ma[v] = {"prs_touching_2plus_areas": strip(within_auc(DM, f"fail_{v}", {"area_score_max": f"area_{v}", "area_score_mean": f"area_mean_{v}",
                                                                              "repository_record": f"r_repo_{v}"})),
                 "all_prs_with_changed_files": strip(within_auc(DA, f"fail_{v}", {"area_score_max": f"area_{v}", "repository_record": f"r_repo_{v}"}))}
        log("multi", v)
    ex["multi_area_prs"] = ma

    # combinations with the deployment record
    dp = {"what": "deployment record = this agent product in this repository (E2-E5), rebuilt on each label. Lanes use "
                  "E5's pool (deployment has >= 5 prior PRs with feedback) and E5's coverage. E5's deployment risk "
                  "(failure rate - 0.5 x merge rate) reproduces E5 on the 'any' label. Area excess = area score - "
                  "repository record. Failure-only comparisons isolate the area information from E5's merge term."}
    for v in LABELS:
        D1 = T[T[f"fb_{v}"] & (T.n_areas == 1)]
        pool = T[f"dep_fb_{v}"] >= 5
        T[f"combined_fail_{v}"] = T[f"dep_rate_{v}"] + T[f"area_{v}"] - T[f"r_repo_{v}"]
        dp[v] = {"H1_design_single_area_prs": strip(within_auc(D1, f"fail_{v}", {"area_score": f"area_{v}", "deployment_record": f"dep_rate_{v}"})),
                 "lane_E5_risk_plus_area_excess_vs_E5_risk": h3(T, v, f"combined_{v}", n_take, pool=pool, ref=f"dep_risk_{v}"),
                 "lane_deployment_failure_rate_plus_area_excess_vs_deployment_failure_rate": h3(
                     T, v, f"combined_fail_{v}", n_take, pool=pool, ref=f"dep_rate_{v}"),
                 "lane_area_score_vs_deployment_failure_rate": h3(T, v, f"area_{v}", n_take, pool=pool, ref=f"dep_rate_{v}")}
        if v in PRIMARIES:
            dp[v]["H2_design_with_deployment_record"] = h2(T, v, f"area_{v}", extra=(f"dep_rate_{v}",))
        log("deployment", v)
    ex["deployment_record"] = dp

    # file lists without merge commits
    nm = {"what": "file lists rebuilt without merge commits (which import the base branch's changes into a PR's file "
                  "list); top-level areas, records and size covariates recomputed"}
    Xn = X.copy()
    Xn = Xn.drop(columns=["lines", "n_files"]).join(size_nm.reindex(Xn.index))
    Xn["n_areas"] = per["top_no_merge"].n_units.values
    Xn["log_lines"], Xn["log_files"] = np.log1p(Xn.lines.fillna(0)), np.log1p(Xn.n_files.fillna(0))
    for v in LABELS:
        Xn[f"area_{v}"] = per["top_no_merge"][f"score_{v}"].fillna(Xn[f"r_repo_{v}"]).values
    Tn = Xn[Xn.test].copy()
    for v in LABELS:
        D1 = Tn[Tn[f"fb_{v}"] & (Tn.n_areas == 1)]
        r1 = strip(within_auc(D1, f"fail_{v}", {"area_score": f"area_{v}", "repository_record": f"r_repo_{v}"}))
        nm[v] = {"H1_design": r1, "H3_design": h3(Tn, v, f"area_{v}", n_take)}
        if v in PRIMARIES:
            nm[v]["H2_design"] = h2(Tn, v, f"area_{v}")
        log("no merge", v)
    ex["addition_no_merge_commits"] = nm
    ex["not_run"] = {"within_owner_lanes": "listed as exploratory in the pre-registration; not run in this script"}
    res["exploratory"] = ex

    res["summary"] = {v: {"H1_auc": head[v]["H1"]["scores"]["area_score"]["auc"], "H1_ci95": head[v]["H1"]["scores"]["area_score"]["ci95"],
                          "H1_holds": head[v]["H1"]["holds"],
                          "H2_area_coef": head[v]["H2"]["coef"]["z_score"]["estimate"],
                          "H2_ci95": head[v]["H2"]["coef"]["z_score"]["ci95_cluster_bootstrap"], "H2_holds": head[v]["H2"]["holds"],
                          "H2_prs_with_changed_files_only_coef_ci95": [
                              head[v]["H2"]["alongside_prs_with_changed_files_only"]["coef"]["z_score"]["estimate"],
                              head[v]["H2"]["alongside_prs_with_changed_files_only"]["coef"]["z_score"]["ci95_cluster_bootstrap"]],
                          "H3_area_lane_fail_rate": head[v]["H3"]["lane_by_score"]["fail_rate_given_feedback"],
                          "H3_repo_lane_fail_rate": head[v]["H3"]["lane_by_reference"]["fail_rate_given_feedback"],
                          "H3_diff": head[v]["H3"]["failure_rate_difference_score_minus_reference"]["diff"],
                          "H3_ci95_6dp": head[v]["H3"]["failure_rate_difference_score_minus_reference"]["ci95_6dp"],
                          "H3_holds": head[v]["H3"]["holds"], **head[v]["decision"]} for v in LABELS}
    def h1s(b, k):
        sc = b["scores"][k]
        return {"auc": sc["auc"], "ci95": sc["ci95"], "auc_all_pairs": sc["auc_all_pairs"]}

    def h3s(b):
        d = b["failure_rate_difference_score_minus_reference"]
        return {"lane": b["lane_by_score"]["fail_rate_given_feedback"], "reference_lane": b["lane_by_reference"]["fail_rate_given_feedback"],
                "diff": d["diff"], "ci95": d["ci95"]}

    def h2s(b, k="z_score"):
        return {"coef": b["coef"][k]["estimate"], "ci95": b["coef"][k]["ci95_cluster_bootstrap"]}

    es = {}
    for v in LABELS:
        e = {"frozen_records_H1": {k: h1s(ex["addition_frozen_records"][v]["H1_design_single_area_prs"], k)
                                   for k in ("area_score_frozen", "depth2_score_frozen", "file_score_frozen")},
             "depth2_H1": h1s(ex["depth2_areas"][v]["H1_design_single_depth2_prs"], "depth2_score"),
             "depth2_H3": h3s(ex["depth2_areas"][v]["H3_design"]),
             "file_H1_on_H1_pairs": h1s(ex["file_level_records"][v]["H1_design_single_area_prs"], "file_score"),
             "file_H3": h3s(ex["file_level_records"][v]["H3_design"]),
             "multi_area_prs_H1": {k: h1s(ex["multi_area_prs"][v]["prs_touching_2plus_areas"], k) for k in ("area_score_max", "area_score_mean", "repository_record")},
             "deployment_record_H1_on_H1_pairs": h1s(ex["deployment_record"][v]["H1_design_single_area_prs"], "deployment_record"),
             "lane_E5_risk_plus_area_excess_vs_E5_risk": h3s(ex["deployment_record"][v]["lane_E5_risk_plus_area_excess_vs_E5_risk"]),
             "lane_deployment_failure_rate_plus_area_excess_vs_deployment_failure_rate": h3s(
                 ex["deployment_record"][v]["lane_deployment_failure_rate_plus_area_excess_vs_deployment_failure_rate"]),
             "no_merge_commits_H1": h1s(ex["addition_no_merge_commits"][v]["H1_design"], "area_score"),
             "no_merge_commits_H3": h3s(ex["addition_no_merge_commits"][v]["H3_design"])}
        if v in PRIMARIES:
            e["placebo_H1"] = {k: {kk: ex["addition_mechanics_placebo_areas"][k][v][kk] for kk in ("observed_auc", "placebo_auc_mean", "share_of_placebos_at_or_above_observed")}
                               for k in ("repo_and_area_count", "repo_area_count_and_month")}
            e["frozen_records_H2"] = h2s(ex["addition_frozen_records"][v]["H2_design"])
            e["depth2_H2"] = h2s(ex["depth2_areas"][v]["H2_design"])
            e["file_H2"] = h2s(ex["file_level_records"][v]["H2_design"])
            e["H2_with_deployment_record"] = {"area": h2s(ex["deployment_record"][v]["H2_design_with_deployment_record"]),
                                              "deployment": h2s(ex["deployment_record"][v]["H2_design_with_deployment_record"], f"z_dep_rate_{v}")}
            e["no_merge_commits_H2"] = h2s(ex["addition_no_merge_commits"][v]["H2_design"])
        es[v] = e
    res["summary_exploratory"] = es

    nofile = {v: int(T[f"fb_{v}"].sum() - (T[f"fb_{v}"] & (T.n_areas > 0)).sum()) for v in LABELS}
    h2_negative = all(head[v]["H2"]["coef"]["z_score"]["estimate"] < 0 for v in LABELS)
    gk = T[T.fb_third].groupby("repo_url").fail_third.agg(["size", "sum"])       # exact likelihood cost ~ n x min(k, n-k)
    big = gk.loc[(gk["size"] * np.minimum(gk["sum"], gk["size"] - gk["sum"])).idxmax()]
    res["deviations_and_implementation_notes"] = [
        "Amendment 1 (E7_PREREG.md) makes 'other' co-primary; 'third' is still reported first and the decision is stated "
        "for each label. Timing disclosure: this analysis computed preliminary H1-H3 numbers in a scratch session at about "
        "22:21-22:24 UTC on 2026-12-09, a few minutes before the amendment was committed (22:25:33 UTC; the amendment text "
        "says about 22:35). Those numbers were not shared with the session that wrote the amendment, whose stated basis "
        "is the blind label check.",
        f"PRs without changed files: {int((na == 0).sum()):,} of {len(X):,} closed PRs ({1 - (na > 0).mean():.1%}) and "
        f"{int((tna == 0).sum()):,} of {len(T):,} test PRs have no changed file. Of these, "
        f"{fdesc['n_closed_prs_without_any_commit_row']:,} closed PRs ({fdesc['n_test_prs_without_any_commit_row']:,} test "
        "PRs) have no commit row at all; the rest have commit rows that change no file "
        f"({fdesc['share_of_those_whose_only_commit_is_an_initial_plan_commit']:.1%} of them a single empty commit whose "
        "message starts with 'Initial plan'). The pre-registration's 99.6% counted PRs with any commit row. These PRs touch no area, and the "
        "registered area score (a maximum over the PR's areas) is undefined for them. H1 excludes them by definition "
        "(single-area PRs). H2 keeps the registered sample, all test PRs with feedback, and gives them the repository record "
        "as area score (areas without history inherit the repository rate) and size 0; H2 on PRs with changed files only "
        "(test PRs with feedback dropped: " + ", ".join(f"{v} {nofile[v]:,}" for v in LABELS) + ") is reported alongside "
        "(preregistered.<label>.H2.alongside_prs_with_changed_files_only). H3's pool keeps them with the same fallback score.",
        "H2 bootstrap: replicate estimates are one Newton step from the full-sample estimate, using exact per-repository "
        "scores and Hessians weighted by each replicate's repository multiplicities (a linearized repository-cluster "
        "bootstrap). Fully iterated exact refits of all 2,000 replicates were not run because of their cost: one exact "
        "pass over 2,000 replicates takes several minutes for the third-party label and about four times longer for the "
        "original label, and a refit needs 4-8 passes. The cost of one repository grows with its PRs times the smaller of "
        f"its failure and non-failure counts; the costliest holds {int(big['size']):,} test PRs with third-party feedback, "
        f"{int(big['sum']):,} of them failures. For the primary labels 100 random replicates were refit exactly to convergence "
        "(validation_of_one_step_bootstrap); a cluster-robust sandwich SE is reported alongside. " +
        ("The H2 verdict does not depend on the bootstrap method: H2 requires a positive estimate, and the area "
         "coefficient's estimate is negative for every label." if h2_negative else
         "The H2 verdict for a label with a positive estimate rests on this bootstrap."),
        "Operational definitions the pre-registration left open: lines changed = additions + deletions summed over all "
        "commit-file rows of the PR (churn across commits, including merge commits, which the registered union over commits "
        "keeps); files changed = distinct file names; depth-2 area = the file's directory truncated at two levels "
        "('a/b/c/d.py' -> 'a/b', 'a/c.py' -> 'a', root files -> '<root>'); the global rate that smooths the repository record = failures / feedback over all 332,406 "
        "closed PRs on the same label, as in track_record.py and E5; the H2 area score is standardized over the H2 sample "
        "and the standardization is held fixed in bootstrap replicates.",
        "H1 pairs: numpy default_rng(0), repositories in sorted URL order, PRs ordered by id, sampled without replacement "
        "from all failure x non-failure pairs of a repository when there are more than 200. The bootstrap resamples the "
        "repositories that contribute pairs (B=2000, seed 0). The equal-repository-weight AUC uses all pairs of each "
        "repository.",
        "H3 lanes take the lowest scores by a stable sort in e4_features row order (E5's convention). The repository record "
        "has large tie blocks at the lane boundary, so a tie-robust variant (tied PRs share the remaining slots equally) "
        "and the result under 20 other bootstrap seeds are reported for the primary labels. The bootstrap resamples all "
        "test repositories (B=2000, seed 0), as in E5.",
        "The pre-registration's PR-shape note says 39% of PRs touch a single top-level directory. Under the registered "
        "definition (root files form one area '<root>') the share is "
        f"{(na[na > 0] == 1).mean():.1%} of closed PRs with changed files; counting each root file as its own directory "
        f"gives {fdesc['share_single_top_level_dir_if_each_root_file_counts_separately']:.1%}. The 39% figure could not be "
        "reproduced; the medians (4 files, 2 top-level areas) are.",
        "Within-owner lanes, listed as exploratory in the pre-registration, were not run.",
    ]
    res["runtime_seconds"] = round(time.time() - T0, 1)
    return res


if __name__ == "__main__":
    out = main()
    json.dump(out, open(OUT, "w"), indent=1)
    log("wrote", OUT)
