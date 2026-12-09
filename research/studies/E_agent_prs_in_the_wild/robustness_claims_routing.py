"""Robustness of E1 (claim effects) and E2/E3 (record routing) to author-aware failure labels and to ranking inside one
owner or one repository.

Labels (clean_label.py -> data/cache/E/clean_labels.parquet), for each variant v:
  any    every non-bot human review, comment and inline comment; the original label (reproduces extract.py)
  other  excludes items written by the PR's own user account
  third  also excludes items that address a coding agent (e.g. "@copilot")
  fb_<v>  the PR drew at least one such item;  fail_<v>  fb_<v> and at least one such item is failure-flagged.

Part 1, E1 claim effects. Reproduces analyze.py / results/summary.json exactly (same function, same frame), then reruns
the identical specification -- linear probability model with repository fixed effects; controls log1p(body length),
log1p(number of human feedback items), agent-product dummies; standard errors clustered by repository -- with the outcome
replaced by fail_<v>: (a) among closed PRs with fb_<v>, (b) among all closed PRs; overall and per agent product
(products with more than 2,000 PRs in the population, as in analyze.py). Intervals: analytic cluster-robust (as
analyze.py) and a repository-cluster bootstrap. Sensitivities: the feedback-volume control counted on the same label;
no feedback-volume control (all closed PRs). Secondary: merged and changes requested among PRs with fb_<v>.

Part 2, E2/E3 routing. Reproduces triage_value.py (results/triage_value.json) and the failure task of track_record.py
exactly, then for each label rebuilds the deployment records on that label (track_record.prior_counts on a copy with
has_human_feedback = fb_<v>, human_fail_report = fail_<v>; every count uses only PRs that closed before the focal PR
opened; smoothing A = 2 toward the label's global rate), refits the risk models on PRs opened before 2025-10-01 and
scores PRs opened on or after it (PRs with fb_<v> whose deployment has >= 3 prior PRs with fb_<v>, as in E3).
Models: deployment record (E3's track_record), PR description only (new baseline: c_tests_pass, c_verified, c_disclose,
c_test_section, c_success, checked and unchecked checkbox counts, log1p(body length), agent-product dummies), record +
description, and E3's claims-only and record + claims models and the "review PRs without an assurance first" policy.
Evaluation: pooled; within owner (each owner reviews its own riskiest 20%); within repository.

Output: results/robustness_claims_routing.json
"""
import json, os, sys, time, warnings, zlib
import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore", message="This pattern is interpreted as a regular expression")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from analyze import fe_lpm  # noqa: E402  E1 specification, unchanged
from track_record import prior_counts, A, within_group_auc  # noqa: E402
from triage_value import capture  # noqa: E402  E3 capture curve, unchanged
from local_reliability import concordant  # noqa: E402
from extract import CHECKED, UNCHECKED, RAW  # noqa: E402
from clean_label import tag  # noqa: E402

OUT = os.path.join(HERE, "results")
CACHE = "data/cache/E"
CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())
LABELS = ("any", "other", "third")
NBOOT = 2000
FRAC = 0.2            # review budget: the riskiest 20% of PRs
MIN_FAIL = 5          # an owner / repository is evaluated if its test sample holds >= 5 failures on that label
MIN_DEP = 2           # owners: >= 2 deployments (agent product x repository) in the test sample
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:5.0f}s]", *a, flush=True)


def seed_of(*parts):
    return zlib.crc32("|".join(map(str, parts)).encode())


def r4(x):
    if x is None:
        return None
    x = float(x)
    return round(x, 4) if np.isfinite(x) else None


def pct_ci(a, nd=4):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return [round(float(np.percentile(a, 2.5)), nd), round(float(np.percentile(a, 97.5)), nd)] if len(a) else None


def max_abs_diff(mine, ref):
    """largest absolute difference over the numeric leaves that both nested structures share"""
    if isinstance(ref, dict) and isinstance(mine, dict):
        return max([max_abs_diff(mine[k], ref[k]) for k in ref if k in mine] or [0.0])
    if isinstance(ref, (list, tuple)) and isinstance(mine, (list, tuple)) and len(ref) == len(mine):
        return max([max_abs_diff(a, b) for a, b in zip(mine, ref)] or [0.0])
    if isinstance(ref, (int, float)) and isinstance(mine, (int, float, np.integer, np.floating)):
        return abs(float(mine) - float(ref))
    return 0.0


# ======================================================================================================================
# data
# ======================================================================================================================
def feedback_item_counts():
    """human feedback items per PR on each label, tagged exactly as clean_label.py tags them (bots dropped; 'self' =
    written by the PR's own user account; 'addressed' = mentions a coding-agent handle)"""
    pr = pd.read_parquet(f"{RAW}/pull_request.parquet", columns=["id", "number", "user", "repo_url"])
    pr["pull_request_url"] = pr.repo_url.str.rstrip("/") + "/pulls/" + pr.number.astype(str)
    pr_user = pr.set_index("id").user
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "body"])
    cm = pd.read_parquet(f"{RAW}/pr_comments.parquet", columns=["pr_id", "user", "user_type", "body"])
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["user", "user_type", "body", "pull_request_url"])
    rc = rc.merge(pr[["id", "pull_request_url"]].rename(columns={"id": "pr_id"}), on="pull_request_url", how="inner").drop(columns="pull_request_url")
    it = pd.concat([tag(rv, pr_user), tag(cm, pr_user), tag(rc, pr_user)], ignore_index=True)
    third = ~it.self & ~it.addressed
    return {"any": it.groupby("pr_id").size(), "other": it[~it.self].groupby("pr_id").size(), "third": it[third].groupby("pr_id").size()}


def load():
    X = pd.read_parquet(f"{CACHE}/e4_features.parquet").reset_index(drop=True)
    lab = pd.read_parquet(f"{CACHE}/clean_labels.parquet").set_index("id")
    assert X.id.is_unique and X.id.isin(lab.index).all()
    for v in LABELS:
        for c in (f"fb_{v}", f"fail_{v}"):
            X[c] = X.id.map(lab[c]).astype(bool)
    chk = {"n_closed_prs": int(len(X)),
           "fb_any_equals_has_human_feedback": bool((X.fb_any == X.has_human_feedback).all()),
           "fail_any_equals_original_fail": bool((X.fail_any == X.fail).all()),
           "fail_any_equals_human_fail_report_and_feedback": bool((X.fail_any == (X.human_fail_report & X.has_human_feedback)).all())}
    # feedback volume per label (for the label-matched sensitivity)
    cnt = feedback_item_counts()
    for v in LABELS:
        X[f"n_items_{v}"] = X.id.map(cnt[v]).fillna(0).astype(int)
        X[f"log_fb_{v}"] = np.log1p(X[f"n_items_{v}"])
    n_feedback = X.n_hreviews + X.n_hcomments + X.n_hinline
    chk["items_any_equals_analyze_feedback_count"] = bool((X.n_items_any == n_feedback).all())
    for v in LABELS:
        chk[f"fb_{v}_equals_items_{v}_positive"] = bool((X[f"fb_{v}"] == (X[f"n_items_{v}"] > 0)).all())
    # checkbox counts. The stored n_checked / n_unchecked are capped at 1: on pandas 3's default string dtype, str.count with
    # a compiled pattern drops the pattern's flags (MULTILINE, IGNORECASE), so '^' matches only at the start of the
    # description. Recount with re.
    bod = pd.read_parquet(f"{CACHE}/bodies.parquet", columns=["id", "body"]).set_index("id").body
    body = X.id.map(bod).fillna("")
    X["n_checked_desc"] = np.fromiter((len(CHECKED.findall(t)) for t in body), int, len(X))
    X["n_unchecked_desc"] = np.fromiter((len(UNCHECKED.findall(t)) for t in body), int, len(X))
    chk["checkbox_counts"] = {"stored_n_checked_max": int(X.n_checked.max()), "stored_n_unchecked_max": int(X.n_unchecked.max()),
                              "stored_share_n_checked_pos": r4((X.n_checked > 0).mean()),
                              "recount_n_checked_max": int(X.n_checked_desc.max()), "recount_n_unchecked_max": int(X.n_unchecked_desc.max()),
                              "recount_share_n_checked_pos": r4((X.n_checked_desc > 0).mean()),
                              "recount_share_n_unchecked_pos": r4((X.n_unchecked_desc > 0).mean())}
    agents = sorted(X.agent.unique())
    for a in agents:
        X["ag_" + a] = (X.agent == a).astype(float)
    return X, ["ag_" + a for a in agents][1:], chk


# ======================================================================================================================
# Part 1: E1 claim effects
# ======================================================================================================================
def lpm_boot(d, y, xs, seed, by="repo_url"):
    """repository-cluster bootstrap of fe_lpm: resample repositories with replacement; each drawn copy keeps its own
    fixed effect, so a replicate is OLS on the within-repository demeaned rows weighted by the draw counts"""
    d = d[d.groupby(by)[y].transform("size") >= 2]            # as fe_lpm: singletons carry no within-repo information
    cols = [y] + xs
    dm = d[cols] - d.groupby(by)[cols].transform("mean")
    Xm, ym = dm[xs].astype(float).values, dm[y].astype(float).values
    g = pd.factorize(d[by])[0]
    o = np.argsort(g, kind="stable")
    starts = np.r_[0, np.flatnonzero(np.diff(g[o])) + 1]
    Xo, yo, k = Xm[o], ym[o], len(xs)
    XtX = np.add.reduceat(np.einsum("ij,ik->ijk", Xo, Xo).reshape(len(o), k * k), starts, axis=0)
    Xty = np.add.reduceat(Xo * yo[:, None], starts, axis=0)
    G = len(starts)
    full = np.linalg.pinv(XtX.sum(0).reshape(k, k)) @ Xty.sum(0)       # statsmodels OLS also solves by pseudo-inverse
    rng = np.random.default_rng(seed)
    out = []
    for b0 in range(0, NBOOT, 250):
        W = rng.multinomial(G, np.full(G, 1.0 / G), size=min(250, NBOOT - b0)).astype(float)
        out.append(np.einsum("bij,bj->bi", np.linalg.pinv((W @ XtX).reshape(-1, k, k)), W @ Xty))
    return full, np.vstack(out)


def lpm_report(d, y, xs, seed, keep=("c_assure", "c_disclose")):
    r = fe_lpm(d, y, xs)
    full, bs = lpm_boot(d, y, xs, seed)
    out = {"n": r["n"], "n_repos": r["n_repos"], "mean_y": r4(r["mean_y"])}
    for j, x in enumerate(xs):
        if x in keep:
            assert abs(full[j] - r[x]["coef"]) < 1e-8, (x, full[j], r[x]["coef"])
            out[x] = {"coef": round(r[x]["coef"], 5), "se": round(r[x]["se"], 5), "p": float(f"{r[x]['p']:.3g}"),
                      "ci95": [round(c, 5) for c in r[x]["ci95"]], "ci95_repo_bootstrap": pct_ci(bs[:, j], 5)}
    return out


def raw_rates(d, y):
    out = {}
    for k, m in [("assure", d.c_assure == 1), ("disclose", d.c_disclose == 1), ("neither", (d.c_assure == 0) & (d.c_disclose == 0))]:
        out[k] = {"n": int(m.sum()), "fail_rate": r4(d.loc[m, y].mean())}
    return out


def part1(X, AG):
    pr = X.copy()
    pr["changes_req"] = pr.n_changes_req > 0
    pr["n_feedback"] = pr.n_hreviews + pr.n_hcomments + pr.n_hinline
    pr["log_body"] = np.log1p(pr.body_len)
    pr["log_feedback"] = np.log1p(pr.n_feedback)
    for c in ["c_assure", "c_disclose", "human_fail_report", "changes_req", "merged", "c_test_section"] + [f"fail_{v}" for v in LABELS]:
        pr[c] = pr[c].astype(float)
    xs = ["c_assure", "c_disclose", "log_body", "log_feedback"] + AG
    xs_agent = ["c_assure", "c_disclose", "log_body", "log_feedback"]

    # ---- reproduction of analyze.py (summary.json) ----
    ref = json.load(open(os.path.join(OUT, "summary.json")))
    h = pr[pr.has_human_feedback]
    mine = {"n_closed": int(len(pr)), "n_with_human_feedback": int(len(h))}
    for y in ["human_fail_report", "changes_req", "merged"]:
        mine["fe_" + y] = fe_lpm(h, y, xs)
    mine["fe_by_agent"] = {a: fe_lpm(x, "human_fail_report", xs_agent) for a, x in h.groupby("agent") if len(x) > 2000}
    diff = max_abs_diff(mine, {k: ref[k] for k in ["n_closed", "n_with_human_feedback", "fe_human_fail_report", "fe_changes_req", "fe_merged", "fe_by_agent"]})
    repro = {"reference": "results/summary.json (analyze.py)",
             "max_abs_diff_all_numeric_fields": diff,
             "identical": bool(diff < 1e-12 and set(mine["fe_by_agent"]) == set(ref["fe_by_agent"])),
             "fe_human_fail_report": {"assure": mine["fe_human_fail_report"]["c_assure"], "disclose": mine["fe_human_fail_report"]["c_disclose"],
                                      "n": mine["fe_human_fail_report"]["n"], "mean_y": mine["fe_human_fail_report"]["mean_y"]},
             "fe_merged": {"assure": mine["fe_merged"]["c_assure"], "disclose": mine["fe_merged"]["c_disclose"]}}
    log("E1 reproduction: max abs diff vs summary.json", diff)

    by_label = {}
    for v in LABELS:
        yv, fv = f"fail_{v}", f"fb_{v}"
        hv = pr[pr[fv]]
        res = {}
        for pop, D in [("given_feedback", hv), ("all_closed", pr)]:
            per = {}
            for a, x in D.groupby("agent"):
                if len(x) > 2000:
                    try:
                        per[a] = lpm_report(x, yv, xs_agent, seed_of("E1", v, pop, a))
                    except Exception as ex:  # noqa: BLE001  (as analyze.py)
                        per[a] = {"error": repr(ex)}
            res[pop] = {"population": f"closed PRs with {fv}" if pop == "given_feedback" else "all closed PRs",
                        "outcome": yv, "overall": lpm_report(D, yv, xs, seed_of("E1", v, pop)), "per_agent": per,
                        "raw_rates": raw_rates(D, yv)}
            log(f"E1 {v:5s} {pop:14s} assure {res[pop]['overall']['c_assure']['coef']:+.4f} {res[pop]['overall']['c_assure']['ci95']}"
                f" disclose {res[pop]['overall']['c_disclose']['coef']:+.4f}")
        xs_lm = ["c_assure", "c_disclose", "log_body", f"log_fb_{v}"] + AG
        xs_nv = ["c_assure", "c_disclose", "log_body"] + AG
        res["sensitivity"] = {
            "given_feedback_volume_counted_on_same_label": {
                "note": f"log_feedback replaced by log1p(number of human feedback items on label '{v}')",
                **lpm_report(hv, yv, xs_lm, seed_of("E1", v, "lm"))},
            "all_closed_without_volume_control": {
                "note": "log_feedback dropped: in the all-closed population feedback volume is partly a consequence of the PR",
                **lpm_report(pr, yv, xs_nv, seed_of("E1", v, "nv"))},
        }
        res["secondary_given_feedback"] = {y: lpm_report(hv, y, xs, seed_of("E1", v, y)) for y in ["merged", "changes_req"]}
        by_label[v] = res

    head = []
    for v in LABELS:
        for pop in ["given_feedback", "all_closed"]:
            o = by_label[v][pop]["overall"]
            head.append({"label": v, "population": pop, "n": o["n"], "mean_fail": o["mean_y"],
                         "assure_pp": round(100 * o["c_assure"]["coef"], 2), "assure_ci95_pp": [round(100 * c, 2) for c in o["c_assure"]["ci95"]],
                         "assure_ci95_boot_pp": [round(100 * c, 2) for c in o["c_assure"]["ci95_repo_bootstrap"]],
                         "assure_relative_to_mean": r4(o["c_assure"]["coef"] / o["mean_y"]),
                         "disclose_pp": round(100 * o["c_disclose"]["coef"], 2), "disclose_ci95_pp": [round(100 * c, 2) for c in o["c_disclose"]["ci95"]],
                         "disclose_ci95_boot_pp": [round(100 * c, 2) for c in o["c_disclose"]["ci95_repo_bootstrap"]],
                         "assure_pp_per_agent_coef_lo_hi": {a: [round(100 * r["c_assure"]["coef"], 2)] + [round(100 * c, 2) for c in r["c_assure"]["ci95"]]
                                                            for a, r in by_label[v][pop]["per_agent"].items() if "c_assure" in r}})
    return {"reproduction": repro, "headline": head, "by_label": by_label,
            "specification": {"regressors": xs, "fixed_effects": "repo_url (within transformation; repositories with one PR dropped)",
                              "per_agent_regressors": xs_agent, "per_agent_min_prs": 2001,
                              "analytic_ci": "statsmodels cluster-robust by repository (analyze.fe_lpm)",
                              "bootstrap_ci": f"percentile, {NBOOT} repository-cluster resamples, seeds crc32 of the cell name"}}


# ======================================================================================================================
# Part 2: E2/E3 routing
# ======================================================================================================================
def cap_from_levels(P, Wl, frac=FRAC):
    """expected share of failures in the top `frac` of (weighted) PRs; levels are tied-score blocks ordered from the
    highest score; the boundary block is taken fractionally (random tie-breaking in expectation)"""
    cum = np.cumsum(Wl)
    budget = frac * cum[-1]
    j = int(np.searchsorted(cum, budget, side="left"))
    prev = cum[j - 1] if j > 0 else 0.0
    return (P[:j].sum() + (budget - prev) / Wl[j] * P[j]) / P.sum()


def auc_from_levels(P, N):
    below = N.sum() - np.cumsum(N)                 # negatives with a strictly lower score
    return ((P * below).sum() + 0.5 * (P * N).sum()) / (P.sum() * N.sum())


def levels(s):
    return np.unique(-np.asarray(s, float), return_inverse=True)[1].ravel()


def capture_frac(y, s, frac=FRAC):
    """tie-aware review-budget capture: a constant score catches exactly `frac` of the failures"""
    lv = levels(s)
    P = np.bincount(lv, weights=y.astype(float))
    return cap_from_levels(P, np.bincount(lv).astype(float), frac) if P.sum() > 0 else np.nan


def fit_score(tr, te, cols, scaled):
    if scaled:
        m = make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000))
    else:
        m = LogisticRegression(max_iter=2000)       # as triage_value.py / track_record.py
    m.fit(tr[cols].astype(float).values, tr.human_fail_report.astype(int).values)
    return m.predict_proba(te[cols].astype(float).values)[:, 1], m


def pooled_eval(y, scores, clusters, seed, pairs):
    out = {name: {"auc": r4(roc_auc_score(y, s)), "top20_tie_aware": r4(capture_frac(y, s))} for name, s in scores.items()}
    cl = pd.factorize(clusters)[0]
    C = cl.max() + 1
    W = np.random.default_rng(seed).multinomial(C, np.full(C, 1.0 / C), size=NBOOT)
    lv = {k: levels(s) for k, s in scores.items()}
    bs = {k: np.empty((NBOOT, 2)) for k in scores}
    yf = y.astype(float)
    for b in range(NBOOT):
        w = W[b][cl].astype(float)
        wy = w * yf
        for k, l in lv.items():
            P = np.bincount(l, weights=wy)
            Wl = np.bincount(l, weights=w)
            bs[k][b] = (auc_from_levels(P, Wl - P), cap_from_levels(P, Wl))
    for k in scores:
        out[k]["auc_ci95"] = pct_ci(bs[k][:, 0])
        out[k]["top20_ci95"] = pct_ci(bs[k][:, 1])
        out[k]["top20_lift_vs_random"] = r4(out[k]["top20_tie_aware"] / FRAC)
    diffs = {}
    for a, b in pairs:
        if a in scores and b in scores:
            d_auc, d_cap = bs[a][:, 0] - bs[b][:, 0], bs[a][:, 1] - bs[b][:, 1]
            diffs[f"{a}_minus_{b}"] = {"auc": r4(out[a]["auc"] - out[b]["auc"]), "auc_ci95": pct_ci(d_auc),
                                       "top20": r4(out[a]["top20_tie_aware"] - out[b]["top20_tie_aware"]), "top20_ci95": pct_ci(d_cap)}
    return out, diffs


def group_stats(te, y, s, key):
    rows = {}
    for g, ii in te.groupby(key, sort=True).indices.items():
        yy, ss = y[ii], s[ii]
        F = int(yy.sum())
        c, npairs = concordant(yy, ss)
        cap = capture_frac(yy, ss) if F > 0 else np.nan
        rows[g] = (len(ii), F, c, npairs, cap * F if F > 0 else 0.0, cap)
    return pd.DataFrame.from_dict(rows, orient="index", columns=["n", "fails", "conc", "pairs", "caught", "cap"])


def wmedian(vals, W):
    """median of vals with integer multiplicities W (one row per bootstrap replicate)"""
    o = np.argsort(vals, kind="stable")
    v, cs = vals[o], np.cumsum(W[:, o], axis=1)
    G = int(round(cs[0, -1]))
    i1, i2 = (cs > (G - 1) // 2).argmax(axis=1), (cs > G // 2).argmax(axis=1)
    return 0.5 * (v[i1] + v[i2])


def group_eval(stats, groups, seed, models, pairs, total_fails):
    """within-group AUC (pairs of PRs in the same group), failure-weighted capture of each group's riskiest 20%,
    median per-group capture; cluster bootstrap over the groups"""
    G = len(groups)
    W = np.random.default_rng(seed).multinomial(G, np.full(G, 1.0 / G), size=NBOOT).astype(float)
    first = stats[models[0]].loc[groups]
    out = {"n_groups": G, "n_prs": int(first.n.sum()), "n_failures": int(first.fails.sum()),
           "share_of_all_test_failures": r4(first.fails.sum() / total_fails),
           "largest_group_share_of_failures": r4(first.fails.max() / first.fails.sum()) if G else None,
           "median_group_prs": r4(first.n.median()), "median_group_failures": r4(first.fails.median())}
    bs = {}
    for m in models:
        st = stats[m].loc[groups]
        conc, prs, caught, fails, cap = (st[c].values.astype(float) for c in ["conc", "pairs", "caught", "fails", "cap"])
        has = prs > 0
        auc_g = np.where(has, conc / np.where(has, prs, 1), 0.0)
        a_b, c_b, m_b = (W @ conc) / (W @ prs), (W @ caught) / (W @ fails), wmedian(cap, W)
        e_b = (W @ (auc_g * has)) / (W @ has)
        bs[m] = (a_b, c_b, m_b)
        out[m] = {"auc": r4(conc.sum() / prs.sum()), "auc_ci95": pct_ci(a_b),
                  "top20_capture": r4(caught.sum() / fails.sum()), "top20_capture_ci95": pct_ci(c_b),
                  "top20_lift_vs_random": r4(caught.sum() / fails.sum() / FRAC),
                  "median_group_top20_capture": r4(np.median(cap)), "median_group_top20_capture_ci95": pct_ci(m_b),
                  "share_groups_capture_above_random": r4((cap > FRAC + 1e-12).mean()),
                  "mean_group_auc": r4(auc_g[has].mean()), "mean_group_auc_ci95": pct_ci(e_b)}
    diffs = {}
    for a, b in pairs:
        if a in bs and b in bs:
            diffs[f"{a}_minus_{b}"] = {"auc": r4(out[a]["auc"] - out[b]["auc"]), "auc_ci95": pct_ci(bs[a][0] - bs[b][0]),
                                       "top20_capture": r4(out[a]["top20_capture"] - out[b]["top20_capture"]),
                                       "top20_capture_ci95": pct_ci(bs[a][1] - bs[b][1]),
                                       "median_group_top20_capture": r4(out[a]["median_group_top20_capture"] - out[b]["median_group_top20_capture"]),
                                       "median_group_top20_capture_ci95": pct_ci(bs[a][2] - bs[b][2])}
    out["paired_differences"] = diffs
    return out


def part2(X, AG):
    REC = ["dep_merge_rate", "dep_fail_rate", "dep_log_n"]
    CLAIMS = ["c_assure", "c_disclose", "c_tests_pass", "c_verified", "log_body"]
    DESC = ["c_tests_pass", "c_verified", "c_disclose", "c_test_section", "c_success", "n_checked_desc", "n_unchecked_desc", "log_body"] + AG
    MODELS = {"record": (REC, False), "claims_only": (CLAIMS, False), "record_plus_claims": (REC + CLAIMS, False),
              "description": (DESC, True), "record_plus_description": (REC + DESC, True)}
    MAIN = ["record", "description", "record_plus_description"]
    ALL = list(MODELS) + ["unassured_first"]
    PAIRS = [("record", "description"), ("record_plus_description", "record"), ("record_plus_description", "description")]
    keep = ["id", "agent", "repo_url", "owner", "created_t", "closed_t", "merged", "body_len", "log_body",
            "c_assure", "c_disclose", "c_tests_pass", "c_verified", "c_test_section", "c_success",
            "n_checked_desc", "n_unchecked_desc", "dep_n", "dep_merged", "dep_fb", "dep_fail"] + AG + [f"{p}_{v}" for v in LABELS for p in ("fb", "fail")]
    base = X[keep].copy()
    for c in ["merged", "c_assure", "c_disclose", "c_tests_pass", "c_verified", "c_test_section", "c_success"]:
        base[c] = base[c].fillna(False).astype(bool)
    base["log_body"] = np.log1p(base.body_len.fillna(0))
    g_merge = base.merged.mean()
    tri_ref = json.load(open(os.path.join(OUT, "triage_value.json")))
    tr_ref = json.load(open(os.path.join(OUT, "track_record.json")))["human-reported failure | feedback, deployment has >=3 prior PRs with feedback"]
    res = {"models": {"record": REC, "claims_only": CLAIMS, "record_plus_claims": REC + CLAIMS, "description": DESC,
                      "record_plus_description": REC + DESC,
                      "unassured_first": "policy: PRs without a tests-pass/verified assurance first (score = not c_assure)"},
           "by_label": {}}
    head = []
    for li, v in enumerate(LABELS):
        Xv = base.copy()
        Xv["has_human_feedback"], Xv["human_fail_report"] = Xv[f"fb_{v}"], Xv[f"fail_{v}"]
        stored = Xv[["dep_n", "dep_merged", "dep_fb", "dep_fail"]].values.copy()
        dep = prior_counts(Xv, ["agent", "repo_url"], "dep")          # records rebuilt on this label
        Xv[["dep_n", "dep_merged", "dep_fb", "dep_fail"]] = dep.values
        g_fail = (Xv.human_fail_report & Xv.has_human_feedback).sum() / Xv.has_human_feedback.sum()
        Xv["dep_fail_rate"] = (Xv.dep_fail + A * g_fail) / (Xv.dep_fb + A)
        Xv["dep_merge_rate"] = (Xv.dep_merged + A * g_merge) / (Xv.dep_n + A)
        Xv["dep_log_n"] = np.log1p(Xv.dep_n)
        D = Xv[Xv.has_human_feedback & (Xv.dep_fb >= 3)]
        tr, te = D[D.created_t < CUTOFF], D[D.created_t >= CUTOFF]
        y = te.human_fail_report.astype(int).values
        scores, coefs, rec_coefs = {}, {}, {}
        with warnings.catch_warnings(record=True) as wlist:
            warnings.simplefilter("always", ConvergenceWarning)
            for name, (cols, scaled) in MODELS.items():
                scores[name], m = fit_score(tr, te, cols, scaled)
                if name == "description":
                    coefs = {c: r4(b) for c, b in zip(cols, m[-1].coef_[0])}
                if name == "record":
                    rec_coefs = {c: r4(b) for c, b in zip(cols, m.coef_[0])}
        n_conv = sum(issubclass(w.category, ConvergenceWarning) for w in wlist)
        scores["unassured_first"] = (~te.c_assure).astype(float).values
        L = {"global_fail_rate_for_smoothing": r4(g_fail), "n_train": int(len(tr)), "n_train_failures": int(tr.human_fail_report.sum()),
             "n_test": int(len(te)), "n_test_failures": int(y.sum()), "test_base_rate": r4(y.mean()),
             "n_test_owners": int(te.owner.nunique()), "n_test_repos": int(te.repo_url.nunique()),
             "n_test_deployments": int(te.groupby(["agent", "repo_url"]).ngroups), "logistic_convergence_warnings": int(n_conv),
             "record_model_coefficients": rec_coefs, "description_model_standardized_coefficients": coefs}
        # ---- pooled (as E3) ----
        orig = {k: capture(y, scores[k]) for k in ["claims_only", "record", "record_plus_claims", "description", "record_plus_description"]}
        s_pol = (~te.c_assure).astype(float).values + 1e-9 * np.random.default_rng(0).random(len(te))   # triage_value.py's exact policy score
        orig["unassured_first"] = capture(y, s_pol)
        pooled, pdiff = pooled_eval(y, scores, te.repo_url.values, 100 + li, PAIRS)
        for k in pooled:
            pooled[k]["capture_curve_triage_value"] = orig[k]
        L["pooled"] = {"cluster": "repository", **pooled, "paired_differences": pdiff}
        if v == "any":
            dep_diff = float(np.abs(stored - dep.values).max())
            mine_tri = {"n_test": int(len(te)), "n_test_failures": int(y.sum()), "base_rate": round(float(y.mean()), 4),
                        "claims_only": orig["claims_only"], "agent_says_tests_pass_first": orig["unassured_first"],
                        "track_record": orig["record"], "track_record_plus_claims": orig["record_plus_claims"]}
            multi = (te.groupby("repo_url").agent.transform("nunique") > 1).values
            mine_tr = {"n_train": int(len(tr)), "n_test": int(len(te)), "test_base_rate": float(y.mean()), "n_test_repos": int(te.repo_url.nunique())}
            for a, b in [("claims_only", "claims_only"), ("track_record_only", "record"), ("track_record_plus_claims", "record_plus_claims")]:
                s = scores[b]
                mine_tr[a] = {"auc": round(float(roc_auc_score(y, s)), 4), "auc_within_repo": round(within_group_auc(y, s, te.repo_url.values), 4),
                              "auc_within_repo_multi_agent_repos": round(within_group_auc(y[multi], s[multi], te.repo_url.values[multi]), 4)}
            d1, d2 = max_abs_diff(mine_tri, tri_ref), max_abs_diff(mine_tr, tr_ref)
            res["reproduction"] = {
                "deployment_records_rebuilt_on_fb_any_vs_stored_dep_columns_max_abs_diff": dep_diff,
                "triage_value_json": {"max_abs_diff": d1, "identical": bool(d1 == 0.0), "values": mine_tri},
                "track_record_json_failure_task": {"max_abs_diff": d2, "identical": bool(d2 < 1e-12), "values": mine_tr}}
            log("E3 reproduction: dep diff", dep_diff, "| triage_value diff", d1, "| track_record diff", d2)
        # ---- within owner / within repository ----
        prof = {}
        for key in ["owner", "repo_url"]:
            g = te.groupby(key)
            prof[key] = pd.DataFrame({"n": g.size(), "fails": g.human_fail_report.sum(), "deps": (te.agent + "|" + te.repo_url).groupby(te[key]).nunique()})
        st = {key: {m: group_stats(te, y, scores[m], key) for m in ALL} for key in ["owner", "repo_url"]}
        tot = int(y.sum())
        po, pr_ = prof["owner"], prof["repo_url"]
        own_sets = {
            "primary_owners_ge2_deployments_ge5_failures": po.index[(po.deps >= MIN_DEP) & (po.fails >= MIN_FAIL)],
            "owners_ge2_deployments_ge1_failure": po.index[(po.deps >= MIN_DEP) & (po.fails >= 1)],
            "owners_ge2_deployments_ge10_failures": po.index[(po.deps >= MIN_DEP) & (po.fails >= 10)],
            "owners_any_deployments_ge5_failures": po.index[po.fails >= MIN_FAIL],
            "large_owners_ge10_deployments_ge200_test_prs": po.index[(po.deps >= 10) & (po.n >= 200) & (po.fails >= 1)],
            "all_owners_with_a_failure": po.index[po.fails >= 1],
        }
        rep_sets = {
            "primary_repos_ge5_failures": pr_.index[pr_.fails >= MIN_FAIL],
            "multi_deployment_repos_ge2_deployments_ge5_failures": pr_.index[(pr_.deps >= MIN_DEP) & (pr_.fails >= MIN_FAIL)],
            "repos_ge1_failure": pr_.index[pr_.fails >= 1],
            "repos_ge10_failures": pr_.index[pr_.fails >= 10],
        }
        WO = {}
        for si, (nm, grp) in enumerate(own_sets.items()):
            models = ALL if nm.startswith("primary") else MAIN
            WO[nm] = group_eval(st["owner"], grp, 200 + 10 * li + si, models, PAIRS, tot)
        # pair-weighted within-owner AUC over every owner (groups with one class contribute no pairs)
        WO["all_owners_auc_pair_weighted"] = {m: r4(st["owner"][m].conc.sum() / st["owner"][m].pairs.sum()) for m in ALL}
        WR = {}
        for si, (nm, grp) in enumerate(rep_sets.items()):
            models = ALL if nm.startswith("primary") else MAIN
            WR[nm] = group_eval(st["repo_url"], grp, 300 + 10 * li + si, models, PAIRS, tot)
        WR["all_repos_auc_pair_weighted"] = {m: r4(st["repo_url"][m].conc.sum() / st["repo_url"][m].pairs.sum()) for m in ALL}
        L["within_owner"] = {"cluster": "owner", "eligibility": f"owners with >= {MIN_DEP} deployments and >= {MIN_FAIL} test failures (primary)", **WO}
        L["within_repo"] = {"cluster": "repository", "eligibility": f"repositories with >= {MIN_FAIL} test failures (primary)", **WR}
        # diagnostic: which part of the record ranks inside a group (each component used alone; higher value = riskier)
        comp = {"dep_fail_rate": te.dep_fail_rate.values, "minus_dep_merge_rate": -te.dep_merge_rate.values,
                "dep_log_n": te.dep_log_n.values, "created_time": te.created_t.values.astype(float)}
        diag = {"note": "within-group pair-weighted AUC of each record component alone and of the PR's creation time "
                        "(higher value ranked riskier); the record model's coefficients are in record_model_coefficients"}
        for key, grp, sd, nm in [("owner", own_sets["primary_owners_ge2_deployments_ge5_failures"], 400 + li, "within_owner"),
                                 ("repo_url", rep_sets["primary_repos_ge5_failures"], 500 + li, "within_repo")]:
            stc = {c: group_stats(te, y, s, key) for c, s in comp.items()}
            ge = group_eval(stc, grp, sd, list(comp), [], tot)
            diag[f"{nm}_primary"] = {c: {"auc": ge[c]["auc"], "auc_ci95": ge[c]["auc_ci95"]} for c in comp}
            diag[f"{nm}_all_groups_auc_pair_weighted"] = {c: r4(stc[c].conc.sum() / stc[c].pairs.sum()) for c in comp}
        L["diagnostic_single_record_components"] = diag
        res["by_label"][v] = L
        P, O, R = L["pooled"], WO["primary_owners_ge2_deployments_ge5_failures"], WR["primary_repos_ge5_failures"]
        row = {"label": v, "n_test": L["n_test"], "test_base_rate": L["test_base_rate"],
               "n_owners_primary": O["n_groups"], "owner_share_of_failures": O["share_of_all_test_failures"],
               "n_repos_primary": R["n_groups"], "repo_share_of_failures": R["share_of_all_test_failures"]}
        for m in MAIN + ["claims_only", "unassured_first"]:
            row[m] = {"pooled_auc": P[m]["auc"], "pooled_auc_ci95": P[m]["auc_ci95"],
                      "pooled_top20": P[m]["top20_tie_aware"], "pooled_top20_ci95": P[m]["top20_ci95"],
                      "within_owner_auc": O[m]["auc"], "within_owner_auc_ci95": O[m]["auc_ci95"],
                      "within_owner_top20": O[m]["top20_capture"], "within_owner_top20_ci95": O[m]["top20_capture_ci95"],
                      "within_owner_median_top20": O[m]["median_group_top20_capture"],
                      "within_owner_median_top20_ci95": O[m]["median_group_top20_capture_ci95"],
                      "within_repo_auc": R[m]["auc"], "within_repo_auc_ci95": R[m]["auc_ci95"],
                      "within_repo_top20": R[m]["top20_capture"], "within_repo_top20_ci95": R[m]["top20_capture_ci95"]}
        row["record_pooled_top20_triage_value_function"] = P["record"]["capture_curve_triage_value"]["top_20pct"]
        head.append(row)
        log(f"E3 {v:5s} pooled record top20 {P['record']['top20_tie_aware']} {P['record']['top20_ci95']} | within-owner "
            f"record {O['record']['top20_capture']} desc {O['description']['top20_capture']} both {O['record_plus_description']['top20_capture']}"
            f" (auc {O['record']['auc']}/{O['description']['auc']}/{O['record_plus_description']['auc']}) | within-repo record "
            f"{R['record']['top20_capture']} desc {R['description']['top20_capture']}")
    res["headline"] = head
    return res


def summarize(e1, e3):
    """plain-prose summary, generated from the results of this run"""
    def pp(c, lo, hi):
        return f"{c:+.2f}pp [{lo:+.2f}, {hi:+.2f}]"

    def pc(x, ci):
        return f"{100 * x:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"

    h = {(r["label"], r["population"]): r for r in e1["headline"]}
    out = []
    eff = "; ".join(f"{v} {pp(h[(v, 'given_feedback')]['assure_pp'], *h[(v, 'given_feedback')]['assure_ci95_pp'])} "
                    f"(base {100 * h[(v, 'given_feedback')]['mean_fail']:.1f}%)" for v in LABELS)
    out.append(f"E1 reproduces summary.json exactly (max abs diff {e1['reproduction']['max_abs_diff_all_numeric_fields']}). Assurance and the "
               f"failure-report rate among closed PRs with feedback on the same label (repository fixed effects, repository-clustered "
               f"95% CI): {eff}.")
    ag = []
    for a in ["Copilot", "Claude_Code"]:
        x = [h[(v, "given_feedback")]["assure_pp_per_agent_coef_lo_hi"].get(a) for v in ("any", "third")]
        if all(x):
            ag.append(f"{a} {pp(*x[0])} on 'any' and {pp(*x[1])} on 'third'")
    out.append("Per agent product: " + "; ".join(ag) + ".")
    s3 = e1["by_label"]["third"]["sensitivity"]
    a1, a2 = s3["given_feedback_volume_counted_on_same_label"]["c_assure"], s3["all_closed_without_volume_control"]["c_assure"]
    t_all = h[("third", "all_closed")]
    out.append(f"Third label, other specifications: all closed PRs {pp(t_all['assure_pp'], *t_all['assure_ci95_pp'])}; feedback volume counted on the "
               f"third label {pp(100 * a1['coef'], *(100 * c for c in a1['ci95']))}; all closed PRs without a volume control "
               f"{pp(100 * a2['coef'], *(100 * c for c in a2['ci95']))} (base {100 * t_all['mean_fail']:.1f}% among all closed PRs).")
    dm = e1["by_label"]["third"]["secondary_given_feedback"]["merged"]["c_disclose"]
    out.append(f"Disclosure and failure reports: any {pp(h[('any', 'given_feedback')]['disclose_pp'], *h[('any', 'given_feedback')]['disclose_ci95_pp'])}, "
               f"third {pp(h[('third', 'given_feedback')]['disclose_pp'], *h[('third', 'given_feedback')]['disclose_ci95_pp'])}. Disclosure and merging "
               f"among PRs with third-label feedback: {pp(100 * dm['coef'], *(100 * c for c in dm['ci95']))}.")
    rp = e3["reproduction"]
    out.append(f"E3 reproduces triage_value.json and track_record.json exactly (max abs diff {rp['triage_value_json']['max_abs_diff']} and "
               f"{rp['track_record_json_failure_task']['max_abs_diff']}). Share of failures in the riskiest 20% by deployment record, pooled, "
               f"repository-clustered 95% CI: " + "; ".join(
                   f"{v} {pc(e3['by_label'][v]['pooled']['record']['top20_tie_aware'], e3['by_label'][v]['pooled']['record']['top20_ci95'])}" for v in LABELS) + ".")
    for v in LABELS:
        O = e3["by_label"][v]["within_owner"]["primary_owners_ge2_deployments_ge5_failures"]
        out.append(f"Within owner, {v} ({O['n_groups']} owners with >= {MIN_DEP} deployments and >= {MIN_FAIL} test failures, "
                   f"{100 * O['share_of_all_test_failures']:.0f}% of test failures; owner-clustered 95% CI): riskiest-20% capture record "
                   f"{pc(O['record']['top20_capture'], O['record']['top20_capture_ci95'])}, description "
                   f"{pc(O['description']['top20_capture'], O['description']['top20_capture_ci95'])}, both "
                   f"{pc(O['record_plus_description']['top20_capture'], O['record_plus_description']['top20_capture_ci95'])}; median owner "
                   f"{100 * O['record']['median_group_top20_capture']:.1f}% / {100 * O['description']['median_group_top20_capture']:.1f}% / "
                   f"{100 * O['record_plus_description']['median_group_top20_capture']:.1f}%; AUC {O['record']['auc']:.3f} / "
                   f"{O['description']['auc']:.3f} / {O['record_plus_description']['auc']:.3f}. Random is 20% and 0.5.")
    dg = {v: e3["by_label"][v]["diagnostic_single_record_components"] for v in LABELS}
    def auc_ci(x):
        return f"{x['auc']:.3f} [{x['auc_ci95'][0]:.3f}, {x['auc_ci95'][1]:.3f}]"

    out.append("Record components used alone (higher = riskier), primary groups: the failure-rate component ranks within owner at AUC " +
               "; ".join(f"{v} {auc_ci(dg[v]['within_owner_primary']['dep_fail_rate'])}" for v in LABELS) + " and within repository at " +
               "; ".join(f"{v} {auc_ci(dg[v]['within_repo_primary']['dep_fail_rate'])}" for v in LABELS) +
               ". Within repository, later PRs tend to draw failure reports more often (creation-time AUC " +
               "; ".join(f"{v} {auc_ci(dg[v]['within_repo_primary']['created_time'])}" for v in LABELS) +
               "), while the fitted record model gives history length a negative weight (see record_model_coefficients).")
    R = {v: e3["by_label"][v]["within_repo"]["primary_repos_ge5_failures"] for v in LABELS}
    out.append(f"Within repository (repositories with >= {MIN_FAIL} test failures), riskiest-20% capture by record: " +
               "; ".join(f"{v} {pc(R[v]['record']['top20_capture'], R[v]['record']['top20_capture_ci95'])} (AUC {R[v]['record']['auc']:.3f})" for v in LABELS) +
               ". By description: " + "; ".join(f"{v} {pc(R[v]['description']['top20_capture'], R[v]['description']['top20_capture_ci95'])}" for v in LABELS) + ".")
    return out


if __name__ == "__main__":
    X, AG, chk = load()
    log("loaded", len(X), "closed PRs;", json.dumps({k: v for k, v in chk.items() if k != "checkbox_counts"}))
    assert all(v for k, v in chk.items() if isinstance(v, bool)), chk
    e1 = part1(X, AG)
    e3 = part2(X, AG)
    res = {
        "script": "research/studies/E_agent_prs_in_the_wild/robustness_claims_routing.py",
        "question": "Do the E1 claim effects and the E2/E3 record-routing gains survive (a) failure labels that exclude the PR's own "
                    "account and agent-addressed instructions and (b) ranking inside one owner or one repository?",
        "summary": summarize(e1, e3),
        "labels": {"any": "every non-bot human review, comment and inline comment (original label; reproduces extract.py)",
                   "other": "excludes items written by the PR's own user account",
                   "third": "also excludes items that mention a coding-agent handle (e.g. @copilot)"},
        "settings": {"cutoff_utc": "2025-10-01", "smoothing_pseudo_count": A, "bootstrap_resamples": NBOOT,
                     "review_budget": FRAC, "owner_min_deployments": MIN_DEP, "group_min_failures": MIN_FAIL,
                     "owner": "repo_url owner (e4_features.owner)", "deployment": "agent product x repository"},
        "data_checks": chk,
        "E1_claim_effects": e1,
        "E2_E3_routing": e3,
        "notes": [
            "E1 reproduction calls analyze.fe_lpm on the same frame analyze.py builds; every numeric field of summary.json's "
            "fe_human_fail_report, fe_changes_req, fe_merged and fe_by_agent is reproduced (max_abs_diff_all_numeric_fields).",
            "E1 bootstrap intervals resample repositories (after dropping single-PR repositories, as fe_lpm does); each drawn copy "
            "keeps its own fixed effect. Agent products with 2,000 or fewer PRs in a population are not estimated, as in analyze.py.",
            "E3 reproduction: records rebuilt on fb_any/fail_any equal the stored dep_* columns, and the pooled capture curve "
            "(triage_value.capture: stable sort in file order, ceil boundary) and track_record.py's AUCs are reproduced exactly.",
            "Every record is rebuilt on the label being predicted, using only PRs that closed strictly before the focal PR opened. "
            "The smoothing target is the label's failure rate over all closed PRs, as in triage_value.py.",
            "Models are fit once on PRs opened before 2025-10-01 and scored on PRs opened on or after it; all three evaluations use "
            "the same scores. Bootstrap intervals hold the scores fixed and resample test clusters (repositories for pooled and "
            "within-repository numbers, owners for within-owner numbers); paired differences use the same resamples.",
            "Within-group capture: each owner (or repository) reviews the riskiest 20% of its own test PRs. Tied scores are broken "
            "at random in expectation and the boundary PR is counted fractionally, so a constant or random score catches exactly "
            "20% in every group. The aggregate is failure-weighted (sum caught / sum failures over eligible groups). 'top20_tie_aware' "
            "applies the same rule pooled.",
            "Within-group AUC is pair-weighted: pairs of one failure and one non-failure in the same group. mean_group_auc weights "
            "groups equally.",
            "The description baseline recounts checked and unchecked checkboxes with extract.py's CHECKED / UNCHECKED patterns: the "
            "stored n_checked / n_unchecked columns are capped at 1 because, on pandas 3's default string dtype, str.count with a "
            "compiled pattern drops the pattern's MULTILINE and IGNORECASE flags (see data_checks.checkbox_counts). Other stored "
            "claim flags use str.contains, which keeps the flags. Description and record + description models standardize features (StandardScaler) before the "
            "logistic regression; record, claims-only and record + claims are fit exactly as in triage_value.py.",
            "Descriptions are the stored versions; edits made after a PR opened cannot be ruled out (as in E1-E3).",
        ],
        "runtime_seconds": round(time.time() - T0, 1),
    }
    path = os.path.join(OUT, "robustness_claims_routing.json")
    json.dump(res, open(path, "w"), indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    log("wrote", path)
