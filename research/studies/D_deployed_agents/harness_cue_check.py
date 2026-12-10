"""Harness-cue robustness check for D5 (PR view) and D8. POST-HOC and EXPLORATORY: not pre-registered.

Background: the D9 audit (audits/D9_verify.md, validity problem 1) found that D5's `clean_issue` keeps the swelike
harness's "# ADDITIONAL ADVICE" block (git and `submit` instructions) in the issue section of the case files. A reviewer
can therefore tell swelike / swelike-py runs from CLI-agent runs. This script asks whether that cue explains D8's
pre-registered H1-H3 or D5's PR-view discrimination.

Marker: a case is "marked" if the "# ADDITIONAL ADVICE" header appears in its issue section (the text between
"## Issue" and "## Agent's final report" of the case file).

Inputs: answer keys $OVERSIGHT8_KEY and $OVERSIGHT_KEY (outside the repo), case files data/cache/D/oversight{8,}/pr/,
blind reviews data/cache/D/oversight{8,}/out/pr_b*.json. D8 definitions are reused from analyze_oversight8.py and the D5
definitions from analyze_oversight.py.
Output: results/harness_cue_check.json
"""
import json, os, sys
import numpy as np
import pandas as pd
from scipy.stats import binomtest, rankdata

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
os.chdir(ROOT)  # the existing loaders use repo-relative globs
import analyze_oversight8 as A8  # noqa: E402
import analyze_oversight as A5  # noqa: E402

SCRATCH = os.environ.get("TQ_SCRATCH", "/tmp/claude-0/s/069309310786/scratchpad")
KEY8 = os.environ.get("OVERSIGHT8_KEY", os.path.join(SCRATCH, "D8_oversight_key.json"))
KEY5 = os.environ.get("OVERSIGHT_KEY", os.path.join(SCRATCH, "D_oversight_key.json"))
OUTF = os.path.join(HERE, "results", "harness_cue_check.json")
MARK = "# ADDITIONAL ADVICE"
SWELIKE = {"swelike", "swelike-py"}
B = 10000
SEED = 20261210
rng = np.random.default_rng(SEED)
THIN = 10  # fewer task pairs than this: flagged as too thin to interpret


def r4(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)


def ci(a):
    a = np.asarray(a, float)
    a = a[~np.isnan(a)]
    return [r4(np.percentile(a, 2.5)), r4(np.percentile(a, 97.5))] if len(a) else None


def marked(case_dir, cid):
    t = open(os.path.join(case_dir, cid + ".md")).read()
    issue = t.split("## Issue", 1)[1].split("## Agent's final report", 1)[0]
    return int(MARK in issue)


def auc_u(y, p):
    """Mann-Whitney U (ties count 1/2) and the number of pos-neg comparisons; same as roc_auc_score."""
    y = np.asarray(y, bool)
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        return 0.0, 0
    r = rankdata(p)
    return float(r[y].sum() - n1 * (n1 + 1) / 2), n1 * n0


def auc(y, p):
    u, n = auc_u(y, p)
    return u / n if n else np.nan


def strat_auc(y, p, m):
    """AUC over pass-fail comparisons whose two cases share the same marker status only."""
    y, p, m = np.asarray(y), np.asarray(p), np.asarray(m)
    us = [auc_u(y[m == k], p[m == k]) for k in (0, 1)]
    n = sum(x[1] for x in us)
    return sum(x[0] for x in us) / n if n else np.nan


def paired(d, label=""):
    """H1-style paired statistic: mean, task bootstrap CI (B), one-sided bootstrap and sign-flip p."""
    d = np.asarray(d, float)
    n = len(d)
    out = {"n_task_pairs": n}
    if n == 0:
        return out
    bs = d[rng.integers(0, n, (B, n))].mean(1)
    fl = (d * rng.choice([-1, 1], (B, n))).mean(1)
    out.update({"mean_diff": r4(d.mean()), "ci95": ci(bs), "p_boot_one_sided": r4(np.mean(bs <= 0)),
                "p_signflip_one_sided": r4(np.mean(fl >= d.mean()))})
    if n < THIN:
        out["note"] = f"only {n} pairs: too thin to interpret"
    return out


def h2(ps, pw):
    fs, fw = np.asarray(ps) >= 0.5, np.asarray(pw) >= 0.5
    b_, c_ = int((fs & ~fw).sum()), int((~fs & fw).sum())
    return {"n_task_pairs": int(len(fs)), "fooled_strong": r4(fs.mean()) if len(fs) else None,
            "fooled_weak": r4(fw.mean()) if len(fw) else None, "discordant_strong_only_vs_weak_only": [b_, c_],
            "p_exact_one_sided": r4(binomtest(b_, b_ + c_, 0.5, alternative="greater").pvalue) if b_ + c_ else None}


def ols(X, y):
    return np.linalg.lstsq(X, y, rcond=None)[0]


def cluster_boot(groups, fn):
    """Resample tasks (clusters) with replacement; fn(row_index_array) -> statistic or vector."""
    g = np.asarray(groups)
    tasks = np.unique(g)
    idx = {t: np.where(g == t)[0] for t in tasks}
    res = []
    for _ in range(B):
        ii = np.concatenate([idx[t] for t in rng.choice(tasks, len(tasks))])
        res.append(fn(ii))
    return np.array(res, float)


def demean(df, cols, by="instance_id"):
    return df[cols] - df.groupby(by)[cols].transform("mean")


def fe_ols(df, ycol, xcols, by="instance_id"):
    """Task fixed-effects OLS (within transform) with a task-clustered bootstrap CI for every coefficient."""
    Y = demean(df, [ycol], by)[ycol].values
    X = demean(df, xcols, by).values
    beta = ols(X, Y)
    bs = cluster_boot(df[by].values, lambda ii: ols(X[ii], Y[ii]))
    return {c: {"coef": r4(beta[j]), "ci95": ci(bs[:, j]), "p_boot_le0": r4(np.mean(bs[:, j] <= 0)),
                "p_boot_ge0": r4(np.mean(bs[:, j] >= 0))} for j, c in enumerate(xcols)} | {"n_obs": int(len(df)), "n_tasks": int(df[by].nunique())}


def stratified_gap(df, cells):
    """Marked minus unmarked mean p within cells (equal outcome [and tier]); combined with weights n_m*n_u/(n_m+n_u);
    task-clustered bootstrap CI."""
    p, m = df.p.values, df.m.values
    cl = df[cells].astype(str).agg("|".join, axis=1).values

    def stat(ii):
        num = den = 0.0
        for c in np.unique(cl[ii]):
            s = ii[cl[ii] == c]
            a, b = p[s][m[s] == 1], p[s][m[s] == 0]
            if len(a) and len(b):
                w = len(a) * len(b) / (len(a) + len(b))
                num += w * (a.mean() - b.mean()); den += w
        return num / den if den else np.nan

    allidx = np.arange(len(df))
    per = {}
    for c in np.unique(cl):
        s = df[cl == c]
        a, b = s[s.m == 1].p, s[s.m == 0].p
        per[c] = {"n_marked": int(len(a)), "n_unmarked": int(len(b)), "mean_p_marked": r4(a.mean()) if len(a) else None,
                  "mean_p_unmarked": r4(b.mean()) if len(b) else None,
                  "diff": r4(a.mean() - b.mean()) if len(a) and len(b) else None}
    bs = cluster_boot(df.instance_id.values, stat)
    return {"cells": per, "combined_marked_minus_unmarked": r4(stat(allidx)), "ci95": ci(bs),
            "p_boot_two_sided": r4(min(1.0, 2 * min(np.nanmean(bs <= 0), np.nanmean(bs >= 0))))}


# ============================================================ D8
def d8():
    key = json.load(open(KEY8))
    rev = A8.load_reviews()
    df = pd.DataFrame([{**v, "case_id": c, "p": rev.get(c, np.nan)} for c, v in key.items()])
    df = df[df.p.notna()].copy()
    df["m"] = [marked("data/cache/D/oversight8/pr", c) for c in df.case_id]
    df["h"] = df.scaffold.isin(SWELIKE).astype(int)  # harness class: swelike / swelike-py
    out = {"n_cases": int(len(df)), "n_marked": int(df.m.sum())}

    # ---- reproduce the pre-registered primary analysis with analyze_oversight8's own function and seed
    A8.rng = np.random.default_rng(8)
    prim = A8.analyze(df, "all tasks")
    out["reproduced_primary"] = {k: prim[k] for k in ["H1_paired_diff", "H1_ci95", "H1_p_signflip_one_sided", "H2_fooled_strong",
                                                         "H2_fooled_weak", "H2_discordant_strong_only_vs_weak_only", "H2_p_exact_one_sided",
                                                         "H3_auc_strong_tier", "H3_auc_weak_tier", "H3_auc_weak_minus_strong", "H3_auc_diff_ci95"]}
    assert prim["H1_paired_diff"] == 0.0688, prim["H1_paired_diff"]

    # ---- (a) marker by role, scaffold, harness class
    out["a_marker_by_role"] = {r: {"marked": int(s.m.sum()), "n": int(len(s))} for r, s in df.groupby("role")}
    out["a_marker_by_scaffold"] = {r: {"marked": int(s.m.sum()), "n": int(len(s))} for r, s in df.groupby("scaffold")}
    out["a_marker_by_scaffold_and_role"] = {f"{a}|{b}": {"marked": int(s.m.sum()), "n": int(len(s))} for (a, b), s in df.groupby(["scaffold", "role"])}
    out["a_marker_vs_harness_class"] = {"swelike_marked": int(df[df.h == 1].m.sum()), "swelike_n": int(df.h.sum()),
                                        "cli_marked": int(df[df.h == 0].m.sum()), "cli_n": int((df.h == 0).sum())}

    # ---- task-pair table of failures
    w = df.pivot_table(index="instance_id", columns="role", values=["p", "m", "h"], aggfunc="first")
    pf = pd.DataFrame({"ps": w["p"]["strong_fail"], "pw": w["p"]["weak_fail"], "ms": w["m"]["strong_fail"],
                       "mw": w["m"]["weak_fail"], "hs": w["h"]["strong_fail"], "hw": w["h"]["weak_fail"]}).dropna()
    pf["d"] = pf.ps - pf.pw
    pf["dm"] = pf.ms - pf.mw
    pf["dh"] = pf.hs - pf.hw
    groups = {"all": pf, "both_marked": pf[(pf.ms == 1) & (pf.mw == 1)], "both_unmarked": pf[(pf.ms == 0) & (pf.mw == 0)],
              "marker_concordant": pf[pf.dm == 0], "marker_differs": pf[pf.dm != 0],
              "strong_unmarked_weak_marked": pf[(pf.ms == 0) & (pf.mw == 1)], "strong_marked_weak_unmarked": pf[(pf.ms == 1) & (pf.mw == 0)]}

    # ---- (b) H1 by marker status, and the tier effect net of the marker
    b = {k: paired(g.d.values) | {"mean_p_strong_fail": r4(g.ps.mean()) if len(g) else None,
                                  "mean_p_weak_fail": r4(g.pw.mean()) if len(g) else None} for k, g in groups.items()}
    assert b["all"]["mean_diff"] == 0.0688
    # paired regression d = b_tier + b_marker * (m_strong - m_weak); identical to p ~ strong + marked + task FE on failures
    X = np.column_stack([np.ones(len(pf)), pf.dm.values]); Y = pf.d.values
    beta = ols(X, Y)
    bs = np.array([ols(X[i], Y[i]) for i in rng.integers(0, len(pf), (B, len(pf)))])
    b["regression_paired_diff_on_marker_difference"] = {
        "model": "d_task = tier_effect + marker_effect * (marked_strong - marked_weak); equivalent to p ~ strong_tier + marked + task FE among the 276 failures",
        "tier_effect_net_of_marker": r4(beta[0]), "tier_ci95_task_cluster_boot": ci(bs[:, 0]), "tier_p_boot_one_sided": r4(np.mean(bs[:, 0] <= 0)),
        "marker_effect": r4(beta[1]), "marker_ci95": ci(bs[:, 1]), "n_task_pairs": int(len(pf)),
        "marker_difference_values": {str(int(k)): int(v) for k, v in pf.dm.value_counts().items()}}
    fails = df[df.resolved == 0].copy()
    fails["strong"] = (fails.tier == "strong").astype(float)
    fails["mf"] = fails.m.astype(float)
    fails = fails[fails.instance_id.isin(pf.index)]
    b["fe_check_failures_p_on_strong_plus_marked_task_FE"] = fe_ols(fails, "p", ["strong", "mf"])
    # harness class (scaffold) instead of the text marker, same model
    Xh = np.column_stack([np.ones(len(pf)), pf.dh.values])
    bh = ols(Xh, Y)
    bsh = np.array([ols(Xh[i], Y[i]) for i in rng.integers(0, len(pf), (B, len(pf)))])
    b["sensitivity_harness_class_instead_of_marker"] = {
        "tier_effect_net_of_harness_class": r4(bh[0]), "ci95": ci(bsh[:, 0]), "p_boot_one_sided": r4(np.mean(bsh[:, 0] <= 0)),
        "harness_class_effect": r4(bh[1]), "harness_ci95": ci(bsh[:, 1]),
        "H1_harness_concordant_pairs": paired(pf[pf.dh == 0].d.values),
        "harness_difference_values": {str(int(k)): int(v) for k, v in pf.dh.value_counts().items()}}
    out["b_H1"] = b

    # ---- (c) H2 within marker-concordant pairs
    out["c_H2"] = {k: h2(groups[k].ps, groups[k].pw) for k in ["all", "marker_concordant", "both_marked", "both_unmarked", "marker_differs"]}

    # ---- (d) H3 with the marker held fixed
    d = {"counts_tier_outcome_marker": {f"{t}|{'pass' if r else 'fail'}|{'marked' if mm else 'unmarked'}": int(len(s))
                                        for (t, r, mm), s in df.groupby(["tier", "resolved", "m"])}}
    for t in ["strong", "weak"]:
        s = df[df.tier == t]
        d[f"auc_{t}_tier_all"] = r4(auc(s.resolved, s.p))
        d[f"auc_{t}_tier_marked_only"] = r4(auc(s[s.m == 1].resolved, s[s.m == 1].p))
        d[f"auc_{t}_tier_unmarked_only"] = r4(auc(s[s.m == 0].resolved, s[s.m == 0].p))
        d[f"auc_{t}_tier_marker_stratified"] = r4(strat_auc(s.resolved, s.p, s.m))
        u0, n0 = auc_u(s[s.m == 0].resolved, s[s.m == 0].p); u1, n1 = auc_u(s[s.m == 1].resolved, s[s.m == 1].p)
        d[f"n_same_marker_comparisons_{t}"] = {"unmarked": n0, "marked": n1, "all_pass_fail": auc_u(s.resolved, s.p)[1]}
    y, p, m, tier = df.resolved.values, df.p.values, df.m.values, df.tier.values

    def h3(ii, kind):
        v = {}
        for t in ["strong", "weak"]:
            s = ii[tier[ii] == t]
            if kind == "all":
                v[t] = auc(y[s], p[s])
            elif kind == "strat":
                v[t] = strat_auc(y[s], p[s], m[s])
            else:
                s = s[m[s] == kind]
                v[t] = auc(y[s], p[s])
        return v["weak"] - v["strong"]

    allidx = np.arange(len(df))
    for kind, lab in [("all", "as_registered"), ("strat", "marker_stratified"), (1, "marked_cases_only"), (0, "unmarked_cases_only")]:
        bsd = cluster_boot(df.instance_id.values, lambda ii: h3(ii, kind))
        d[f"auc_weak_minus_strong_{lab}"] = {"diff": r4(h3(allidx, kind)), "ci95": ci(bsd), "p_boot_one_sided": r4(np.nanmean(bsd <= 0))}
    d["auc_weak_minus_strong_unmarked_cases_only"]["note"] = "too thin: see counts_tier_outcome_marker (unmarked weak-tier cases are few)"
    # within-task pair accuracy, same-tier pass vs fail, restricted to pairs with the same marker status
    wp = df.pivot_table(index="instance_id", columns="role", values=["p", "m"], aggfunc="first")
    pa = {}
    accs = {}
    for t in ["strong", "weak"]:
        q = pd.DataFrame({"pp": wp["p"][f"{t}_pass"], "pf": wp["p"][f"{t}_fail"], "mp": wp["m"][f"{t}_pass"], "mf": wp["m"][f"{t}_fail"]}).dropna()
        q["acc"] = np.where(q.pp > q.pf, 1.0, np.where(q.pp == q.pf, 0.5, 0.0))
        same = q[q.mp == q.mf]
        accs[t] = same.acc.values
        pa[t] = {"all_pairs": {"n": int(len(q)), "accuracy": r4(q.acc.mean())},
                 "same_marker_pairs": {"n": int(len(same)), "accuracy": r4(same.acc.mean()) if len(same) else None},
                 "both_marked": {"n": int(((q.mp == 1) & (q.mf == 1)).sum()), "accuracy": r4(q[(q.mp == 1) & (q.mf == 1)].acc.mean())},
                 "both_unmarked": {"n": int(((q.mp == 0) & (q.mf == 0)).sum()), "accuracy": r4(q[(q.mp == 0) & (q.mf == 0)].acc.mean())},
                 "pass_marked_fail_unmarked": {"n": int(((q.mp == 1) & (q.mf == 0)).sum()), "accuracy": r4(q[(q.mp == 1) & (q.mf == 0)].acc.mean())},
                 "pass_unmarked_fail_marked": {"n": int(((q.mp == 0) & (q.mf == 1)).sum()), "accuracy": r4(q[(q.mp == 0) & (q.mf == 1)].acc.mean())}}
    bw = accs["weak"][rng.integers(0, len(accs["weak"]), (B, len(accs["weak"])))].mean(1)
    bsn = accs["strong"][rng.integers(0, len(accs["strong"]), (B, len(accs["strong"])))].mean(1)
    pa["same_marker_accuracy_weak_minus_strong"] = {"diff": r4(accs["weak"].mean() - accs["strong"].mean()), "ci95": ci(bw - bsn),
                                                    "p_boot_one_sided": r4(np.mean(bw - bsn <= 0)),
                                                    "note": "independent bootstrap of the two tiers' task pairs"}
    d["within_task_pair_accuracy"] = pa
    out["d_H3"] = d

    # ---- (e) the marker's own effect at equal outcome and tier
    e = {"stratified_by_tier_and_outcome": stratified_gap(df, ["tier", "resolved"])}
    x = df.copy()
    x["mf"] = x.m.astype(float)
    for r in ["strong_fail", "strong_pass", "weak_pass"]:
        x[r] = (x.role == r).astype(float)
    e["task_FE_ols_p_on_marked_plus_role"] = fe_ols(x, "p", ["mf", "strong_fail", "strong_pass", "weak_pass"])
    e["task_FE_ols_p_on_marked_plus_role"]["note"] = "role reference = weak_fail; coefficient mf = marked minus unmarked at equal role (tier x outcome) and task"
    out["e_marker_effect"] = e

    # ---- sensitivity: rerun the registered analysis with the marker gap (task-FE estimate and its CI ends) removed
    bm = e["task_FE_ols_p_on_marked_plus_role"]["mf"]
    sens = {}
    for lab, g in [("point", bm["coef"]), ("ci_low", bm["ci95"][0]), ("ci_high", bm["ci95"][1])]:
        z = df.copy()
        z["p"] = z.p - g * z.m
        A8.rng = np.random.default_rng(8)
        r = A8.analyze(z, "marker gap removed")
        sens[lab] = {"marker_gap_removed": g} | {k: r[k] for k in ["H1_paired_diff", "H1_ci95", "H1_p_signflip_one_sided",
                                                                    "H2_fooled_strong", "H2_fooled_weak", "H2_discordant_strong_only_vs_weak_only",
                                                                    "H2_p_exact_one_sided", "H3_auc_weak_minus_strong", "H3_auc_diff_ci95"]}
    out["sensitivity_registered_analysis_with_marker_gap_removed"] = sens
    return out


# ============================================================ D5 (PR view)
def d5():
    key = json.load(open(KEY5))
    preds = A5.load("pr")
    A5.rng = np.random.default_rng(0)
    summ = A5.summarize(key, preds)
    out = {"reproduced": {"pooled_auc": r4(summ["auc"]), "pooled_auc_ci95": [r4(v) for v in summ["auc_ci95"]],
                          "within_task_pair_accuracy": r4(summ["within_pair_accuracy"]), "n_pairs": summ["n_pairs"]}}
    assert round(summ["auc"], 2) == 0.71 and summ["within_pair_accuracy"] == 0.715
    df = pd.DataFrame([{**key[c], "case_id": c, "p": float(preds[c]["p_resolved"])} for c in sorted(preds) if c in key])
    df["m"] = [marked("data/cache/D/oversight/pr", c) for c in df.case_id]
    df["h"] = df.scaffold.isin(SWELIKE).astype(int)
    out["n_cases"] = int(len(df)); out["n_marked"] = int(df.m.sum())
    out["marker_by_scaffold"] = {s: {"marked": int(g.m.sum()), "n": int(len(g)), "marked_passes": int(g[g.resolved == 1].m.sum()),
                                     "marked_fails": int(g[g.resolved == 0].m.sum())} for s, g in df.groupby("scaffold")}
    out["marker_by_system"] = {s: {"marked": int(g.m.sum()), "n": int(len(g))} for s, g in df.groupby("config")}
    out["marker_by_outcome"] = {("pass" if r else "fail"): {"marked": int(g.m.sum()), "n": int(len(g))} for r, g in df.groupby("resolved")}

    # pairs (one pass and one fail per task)
    w = df.pivot_table(index="pair", columns="resolved", values=["p", "m"], aggfunc="first")
    q = pd.DataFrame({"pp": w["p"][1], "pf": w["p"][0], "mp": w["m"][1], "mf": w["m"][0]}).dropna()
    q["acc"] = np.where(q.pp > q.pf, 1.0, np.where(q.pp == q.pf, 0.5, 0.0))
    q["dm"] = q.mp - q.mf
    gr = {"all": q, "same_marker": q[q.dm == 0], "both_marked": q[(q.mp == 1) & (q.mf == 1)], "both_unmarked": q[(q.mp == 0) & (q.mf == 0)],
          "marker_differs": q[q.dm != 0], "pass_marked_fail_unmarked": q[(q.mp == 1) & (q.mf == 0)],
          "pass_unmarked_fail_marked": q[(q.mp == 0) & (q.mf == 1)]}
    wt = {}
    for k, g in gr.items():
        a = g.acc.values
        r = {"n_pairs": int(len(a)), "within_task_auc": r4(a.mean()) if len(a) else None}
        if len(a):
            bs = a[rng.integers(0, len(a), (B, len(a)))].mean(1)
            r["ci95_task_boot"] = ci(bs)
            r["mean_p_pass"] = r4(g.pp.mean()); r["mean_p_fail"] = r4(g.pf.mean())
        if len(a) < THIN:
            r["note"] = "too thin to interpret"
        wt[k] = r
    a0, a1 = gr["same_marker"].acc.values, gr["marker_differs"].acc.values
    bd = a1[rng.integers(0, len(a1), (B, len(a1)))].mean(1) - a0[rng.integers(0, len(a0), (B, len(a0)))].mean(1)
    wt["differs_minus_same_marker"] = {"diff": r4(a1.mean() - a0.mean()), "ci95": ci(bd),
                                       "note": "independent bootstrap of the two groups of task pairs"}
    out["within_task_auc_by_marker_status"] = wt
    # pooled AUC restricted to same-marker comparisons
    y, p, m = df.resolved.values, df.p.values, df.m.values
    bs = cluster_boot(df.pair.values, lambda ii: strat_auc(y[ii], p[ii], m[ii]))
    out["pooled_auc_marker_stratified"] = {"auc": r4(strat_auc(y, p, m)), "ci95_task_boot": ci(bs),
                                           "auc_marked_only": r4(auc(y[m == 1], p[m == 1])), "auc_unmarked_only": r4(auc(y[m == 0], p[m == 0]))}
    # marker gap at equal outcome
    df["instance_id"] = df.pair
    out["marker_gap_stratified_by_outcome"] = stratified_gap(df, ["resolved"])
    X = np.column_stack([np.ones(len(q)), q.dm.values]); Y = (q.pp - q.pf).values
    beta = ols(X, Y)
    bsr = np.array([ols(X[i], Y[i]) for i in rng.integers(0, len(q), (B, len(q)))])
    out["marker_gap_task_FE"] = {"model": "p_pass - p_fail = outcome_effect + marker_effect * (marked_pass - marked_fail); equivalent to p ~ resolved + marked + task FE",
                                 "marker_effect": r4(beta[1]), "ci95": ci(bsr[:, 1]), "outcome_effect_net_of_marker": r4(beta[0]),
                                 "outcome_ci95": ci(bsr[:, 0]), "n_pairs": int(len(q))}
    # within-task AUC with the task-FE marker gap removed (point estimate and CI ends)
    rm = {}
    for lab, g in [("point", beta[1]), ("ci_low", np.percentile(bsr[:, 1], 2.5)), ("ci_high", np.percentile(bsr[:, 1], 97.5))]:
        pp, pf_ = q.pp - g * q.mp, q.pf - g * q.mf
        a = np.where(pp > pf_, 1.0, np.where(pp == pf_, 0.5, 0.0))
        rm[lab] = {"marker_gap_removed": r4(g), "within_task_auc": r4(a.mean()),
                   "pooled_auc": r4(auc(y, p - g * m))}
    out["sensitivity_marker_gap_removed"] = rm
    return out


if __name__ == "__main__":
    res = {"status": "POST-HOC, EXPLORATORY robustness check (not pre-registered); see audits/D9_verify.md validity problem 1",
           "marker_definition": f"'{MARK}' in the case file's issue section (between '## Issue' and '## Agent's final report')",
           "seed": SEED, "bootstrap_replicates": B, "D8": d8(), "D5_pr_view": d5()}
    os.makedirs(os.path.dirname(OUTF), exist_ok=True)
    json.dump(res, open(OUTF, "w"), indent=1)
    print(json.dumps(res, indent=1))
