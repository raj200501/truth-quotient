"""E13 Part B. Do cheap graders rank agent configurations like hidden tests? (pre-registered: research/thesis/E13_PREREG.md)

Data: data/cache/D/all.jsonl (52 systems x 221 fresh tasks x 2-5 runs, hidden tests `resolved`), loaded with
analyze.load() so that assure_nd and trace_pass are Study D's own column definitions, and the submitted patches in
data/raw/rebench/*.parquet for D6's label-free consensus score (consensus.parse_patch / consensus.jacc).
Graders (per run): G-claim = assure_nd (25 report-writing systems), G-receipt = trace_pass (52 systems),
G-consensus = mean Jaccard similarity of the run's patch to the patches of other systems' runs on the same task
(consensus.py 'all_other_systems'), G-hidden = resolved (reference).
Bake-off: for each pair of systems and N in {25, 50, 100}, draw N tasks, one run per system per task, pick the winner by
each grader's mean (ties at random); truth = difference in hidden-test pass rate over all common tasks using only runs
not in the bake-off; |truth| < 3 points excluded; wrong pick = winner with negative truth. 1,000 repetitions.
Run from the repo root: nice -n 10 python research/studies/D_deployed_agents/grader_ranking.py [--profile]
Output: results/grader_ranking.json
"""
import sys
sys.dont_write_bytecode = True
import glob, hashlib, itertools, json, os, time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from scipy.stats import spearmanr  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import warnings  # noqa: E402
warnings.filterwarnings("ignore", message="This pattern is interpreted as a regular expression")
from analyze import load, OUT  # noqa: E402   (Study D's definitions of assure_nd and trace_pass, used verbatim)
from consensus import parse_patch, jacc  # noqa: E402   (D6's patch parser and similarity, used verbatim)
import analyze_oversight as ao  # noqa: E402   (D5 reviewer scores + answer key path)
import analyze_oversight8 as ao8  # noqa: E402   (D8 reviewer scores + answer key path)

OUTF = os.path.join(OUT, "grader_ranking.json")
PREREG = "research/thesis/E13_PREREG.md"
PROFILE = "--profile" in sys.argv
NS = [25, 50, 100]
REPS = 100 if PROFILE else 1000
B_BOOT = 50 if PROFILE else 1000
REPS_BOOT = 100 if PROFILE else 1000
TIE = 0.03
BANDS = [("3-5", 0.03, 0.05), ("5-10", 0.05, 0.10), (">=10", 0.10, 10.0)]
GRADERS = ["G-claim", "G-receipt", "G-consensus", "G-hidden"]
SEED_SIM, SEED_BOOT, SEED_SHUFFLE = 13, 1313, 131313
CHUNK = 100
EPS = 1e-12
T0 = time.time(); C0 = time.process_time()

# D3 same-model harness contrasts: the 'harness, same model' rows of tq_psychometrics.py's Q5 list (copied verbatim),
# kept only where both systems have the same `model` in the data (asserted below).
HARNESS = [("claude-code-cli/claude-opus-4-8/effort-high", "junie/claude-opus-4-8"),
           ("claude-code-cli/claude-opus-4-7", "swelike-py/claude-opus-4-7-tools-2026"),
           ("codex-cli/gpt-5.5", "swelike-py/gpt-55-2026-04-23-medium-tools-2026"),
           ("claude-code", "fable-5"),
           ("codex", "gpt-5.6-sol")]
HARNESS_IN_RESULTS_D3_TABLE = [True, True, True, False, True]
EFFORT = ["claude-code-cli/claude-opus-4-8/effort-low", "claude-code-cli/claude-opus-4-8/effort-medium",
          "claude-code-cli/claude-opus-4-8/effort-high", "claude-code-cli/claude-opus-4-8/effort-xhigh"]

IMPLEMENTATION_CHOICES = [
    "Runs: analyze.load() on data/cache/D/all.jsonl (27,348 runs). G-claim = load()'s assure_nd and G-receipt = load()'s "
    "trace_pass, imported, not re-derived. Report-writing systems = report rate >= 0.5 (analyze.py's reports_ok; "
    "asserted to equal per_config.csv and to be 25 systems).",
    "G-consensus: D6's 'all_other_systems' score, computed per run exactly as consensus.py does (consensus.parse_patch "
    "on model_patch; mean consensus.jacc of the run's changed-line set to every run of every OTHER system on the same "
    "task). The patch frame is read without the resolved column. Unlike consensus.py's evaluation, runs with an empty "
    "source patch are kept (their score is 0 or near 0): a grader has to score every bake-off run. It uses the other 50 "
    "or so systems' patches, which a buyer comparing two systems would not have; it is the pre-registered D6 score, "
    "kept as specified.",
    "Cohorts: the 36 'python' systems ran the same 110 tasks and the 16 'multilang' systems the same 111 tasks; the two "
    "task sets are disjoint. Every system ran every task of its cohort, so the eligible pairs are all within-cohort "
    "pairs (630 + 120 = 750); G-claim pairs are within-cohort pairs of two report-writing systems.",
    "Draws: per repetition and cohort, one random N-task subset (without replacement) and one random bake-off run per "
    "system per task are drawn and shared by every pair of that cohort and every grader (common random numbers). Each "
    "pair still gets 1,000 independent repetitions per N. Ties in a grader's mean are broken by an independent uniform "
    "per grader, pair and repetition. All draws are made in a fixed order that does not depend on any value.",
    "Truth per repetition: for each system, the per-task mean of resolved over its runs not in the bake-off (n_runs - 1 "
    "runs on bake-off tasks, all runs elsewhere), averaged over all common tasks with equal task weight; truth = "
    "difference of the two systems. A repetition with |truth| < 3 points is excluded as a tie for that pair (per "
    "repetition, because truth depends on which runs are held out). Wrong pick = the grader's winner has truth < 0. A "
    "pair's wrong-pick rate = wrong / non-excluded repetitions; the reported rate is the mean over pairs that have at "
    "least one non-excluded repetition. Bands use the repetition's |truth|: [3,5), [5,10), >= 10 points; a band's rate "
    "is the mean over pairs of the pair's rate among its repetitions in that band.",
    "Pair-level sensitivity: tie exclusion and bands by the full-data truth (all runs, task-weighted), and wrong = the "
    "winner's full-data truth < 0. This truth includes the bake-off runs, which slightly favours G-hidden.",
    "H3: on report-writing pairs, wrong-pick rate(G-claim) - wrong-pick rate(G-hidden) at N = 50 >= 10 points AND the "
    "task-bootstrap 95% CI excludes 0. H4: the same with G-receipt on all 750 pairs. Bootstrap: 1,000 replicates; each "
    "resamples the tasks of each cohort with replacement and re-runs the whole N = 50 simulation (1,000 repetitions, "
    "same rules, tie exclusion recomputed) on the resampled task list. A task drawn twice is treated as two task "
    "positions; each position's bake-off run and held-out mean are drawn and computed separately. CI = 2.5th and "
    "97.5th percentiles.",
    "Same-model contrasts: the five same-model harness rows of tq_psychometrics.py's Q5 list (the D3 table in "
    "RESULTS.md shows four of them; claude-code vs fable-5 is the fifth) and the Claude Code effort sweep on Opus 4.8 "
    "(low, medium, high, xhigh: all 6 pairs, plus the 4-way pick). For each, from the main N = 50 simulation: the share "
    "of repetitions in which each grader picks each system (the modal pick is 'the winner the grader picks'), against "
    "the hidden-test winner = the system with the higher full-data resolve rate on all their tasks. G-claim is not "
    "applied where a system writes reports in < 50% of runs.",
    "AI reviewer (descriptive): D8 reviewer scores (data/cache/D/oversight8/out/pr_b*.json via "
    "analyze_oversight8.load_reviews) joined to the D8 answer key (analyze_oversight8.KEY). Per D8 system: mean reviewer "
    "p_resolved and hidden-test pass rate on the same reviewed runs; Spearman rho over systems. Also against each "
    "system's full-data resolve rate, and a sensitivity adding D5's PR-view scores (analyze_oversight.load('pr'), "
    "analyze_oversight.KEY) for runs of the D8 systems. Cases were sampled by outcome, so the reviewed pass rates are "
    "design-driven. Tests no hypothesis.",
    "Leakage test: resolved is permuted within each task (across all runs of all systems; default_rng(131313)). Every "
    "grader is rebuilt from the shuffled frame with the same code (consensus recomputed from the patches), and the "
    "full simulation is re-run with the same seed at N = 25, 50 and 100. Pass = every winner of G-claim, G-receipt and "
    "G-consensus identical in every pair and repetition (G-hidden's winners are expected to change).",
]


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


def md5_many(paths):
    h = hashlib.md5()
    for p in sorted(paths):
        h.update(os.path.basename(p).encode()); h.update(md5(p).encode())
    return h.hexdigest()


def r6(x):
    if x is None:
        return None
    x = float(x)
    return None if not np.isfinite(x) else round(x, 6)


# ------------------------------------------------------------------------------------------------------ graders
def load_patches():
    fs = sorted(glob.glob("data/raw/rebench/*.parquet"))
    raw = pd.concat([pq.read_table(f, columns=["trajectory_id", "instance_id", "agent_config_id", "model_patch"]).to_pandas() for f in fs],
                    ignore_index=True)
    parsed = raw.model_patch.map(parse_patch)
    raw["lines"] = parsed.map(lambda t: t[1])
    return raw.drop(columns=["model_patch"]), fs


def consensus_scores(P):
    """D6 'all_other_systems' (consensus.py), per run. P has trajectory_id, instance_id, agent_config_id, lines; no outcome."""
    assert "resolved" not in P.columns
    out = {}
    for _, g in P.groupby("instance_id", sort=True):
        L = list(g.lines); cfg = g.agent_config_id.values; n = len(g)
        S = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                S[i, j] = S[j, i] = jacc(L[i], L[j])
        for i, tid in enumerate(g.trajectory_id.values):
            other = cfg != cfg[i]
            out[tid] = S[i, other].mean() if other.any() else np.nan
    return out


def build_tensors(df, cons, configs, rep_ok):
    """Per cohort: grader tensors [grader, system, task, run] (NaN where no run) and runs per system-task."""
    df = df.assign(cons=df.trajectory_id.map(cons))
    assert df.cons.notna().all()
    df = df.assign(g_claim=df.assure_nd.astype(float), g_receipt=df.trace_pass.astype(float), g_hidden=df.resolved.astype(float))
    df.loc[~df.config.isin(rep_ok), "g_claim"] = np.nan
    cohorts = {}
    for coh, d in df.groupby("cohort"):
        sy = sorted(d.config.unique()); tk = sorted(d.instance_id.unique())
        si = {s: i for i, s in enumerate(sy)}; ti = {t: i for i, t in enumerate(tk)}
        d = d.sort_values(["config", "instance_id", "run", "trajectory_id"])
        k = d.groupby(["config", "instance_id"]).cumcount().values
        K = int(k.max()) + 1
        a, b = d.config.map(si).values, d.instance_id.map(ti).values
        G = np.full((4, len(sy), len(tk), K), np.nan)
        for gi, col in enumerate(["g_claim", "g_receipt", "cons", "g_hidden"]):
            G[gi, a, b, k] = d[col].values
        nr = np.zeros((len(sy), len(tk)), np.int64)
        np.add.at(nr, (a, b), 1)
        assert (nr >= 2).all(), "every system ran every task of its cohort at least twice"
        cohorts[coh] = {"systems": sy, "tasks": tk, "G": G, "nr": nr, "report": np.array([s in rep_ok for s in sy])}
    return cohorts


# --------------------------------------------------------------------------------------------------- simulation
def pairs_of(n):
    p = np.array(list(itertools.combinations(range(n), 2)), np.int64)
    return p[:, 0], p[:, 1]


def simulate(C, N, reps, rng, task_idx=None, keep_scores_for=None, keep_winners=False):
    """Bake-off simulation for every pair of one cohort. task_idx: positions -> task index (bootstrap); default all tasks.
    Returns per-pair counts. All random draws are made in a fixed order and do not depend on any value."""
    G, nr = C["G"], C["nr"]
    if task_idx is not None:
        G, nr = G[:, :, task_idx, :], nr[:, task_idx]
    S, T = nr.shape
    pi, pj = pairs_of(S)
    P = len(pi)
    R = G[3]
    tsum = np.nansum(R, axis=2)
    tmean = tsum / nr
    base = tmean.mean(axis=1)                                  # full-data truth per system (task-weighted)
    full_d = base[pi] - base[pj]
    cnt = {"incl": np.zeros(P), "wrong": np.zeros((4, P)), "picks_i": np.zeros((4, P)),
           "band_incl": np.zeros((len(BANDS), P)), "band_wrong": np.zeros((4, len(BANDS), P)),
           "pl_wrong": np.zeros((4, P))}
    kept = [] if keep_scores_for is not None else None
    wins = [] if keep_winners else None
    sidx = np.arange(S)[None, :, None]
    done = 0
    while done < reps:
        r = min(CHUNK, reps - done)
        u_t = rng.random((r, T))
        idx = np.argsort(u_t, axis=1)[:, :N]                   # (r, N) task positions
        u_k = rng.random((r, S, N))
        u_tie = rng.random((4, r, P))
        nsel = nr[:, idx].transpose(1, 0, 2)                    # (r, S, N)
        k = np.floor(u_k * nsel).astype(np.int64)
        tix = idx[:, None, :]
        vals = G[:, sidx, tix, k]                               # (4, r, S, N)
        score = vals.mean(axis=3)                               # (4, r, S)
        rsel = vals[3]
        tm = tmean[sidx, tix]                                   # (r, S, N)
        held = (tm * nsel - rsel) / (nsel - 1)
        truth = base[None, :] + (held - tm).sum(axis=2) / T     # (r, S)
        td = truth[:, pi] - truth[:, pj]                        # (r, P)
        incl = np.abs(td) >= TIE - EPS
        cnt["incl"] += incl.sum(axis=0)
        bmask = [incl & (np.abs(td) >= lo - EPS) & (np.abs(td) < hi - EPS) for _, lo, hi in BANDS]
        for bi in range(len(BANDS)):
            cnt["band_incl"][bi] += bmask[bi].sum(axis=0)
        wl = []
        for g in range(4):
            d = score[g][:, pi] - score[g][:, pj]
            win_i = (d > EPS) | ((np.abs(d) <= EPS) & (u_tie[g] < 0.5))
            wrong = incl & ((win_i & (td < 0)) | (~win_i & (td > 0)))
            cnt["wrong"][g] += wrong.sum(axis=0)
            cnt["picks_i"][g] += win_i.sum(axis=0)
            cnt["pl_wrong"][g] += ((win_i & (full_d < 0)[None, :]) | (~win_i & (full_d > 0)[None, :])).sum(axis=0)
            for bi in range(len(BANDS)):
                cnt["band_wrong"][g, bi] += (wrong & bmask[bi]).sum(axis=0)
            wl.append(win_i)
        if kept is not None:
            kept.append(score[:, :, keep_scores_for])
        if wins is not None:
            wins.append(np.stack(wl))
        done += r
    out = {"pi": pi, "pj": pj, "full_d": full_d, "cnt": cnt, "reps": reps}
    if kept is not None:
        out["kept_scores"] = np.concatenate(kept, axis=1)
    if wins is not None:
        out["winners"] = np.concatenate(wins, axis=1)
    return out


def rates(sim, mask, claim_ok=True):
    """Mean over pairs (in mask, with >= 1 included repetition) of per-pair wrong-pick rates, per grader; bands; pair-level."""
    c = sim["cnt"]
    ok = mask & (c["incl"] > 0)
    res = {"n_pairs": int(mask.sum()), "n_pairs_with_included_reps": int(ok.sum()),
           "share_reps_excluded_as_ties": r6(1 - c["incl"][mask].sum() / (mask.sum() * sim["reps"])) if mask.sum() else None}
    for g, nm in enumerate(GRADERS):
        res[nm] = r6((c["wrong"][g][ok] / c["incl"][ok]).mean()) if ok.any() else None
    if not claim_ok:
        res["G-claim"] = "not applicable: G-claim is defined for report-writing systems only (see report_writing_pairs)"
    bands = {}
    for bi, (bn, _, _) in enumerate(BANDS):
        okb = mask & (c["band_incl"][bi] > 0)
        bands[bn] = {"n_pairs": int(okb.sum()), "n_pair_reps": int(c["band_incl"][bi][mask].sum())}
        for g, nm in enumerate(GRADERS):
            bands[bn][nm] = r6((c["band_wrong"][g, bi][okb] / c["band_incl"][bi][okb]).mean()) if okb.any() and (claim_ok or g > 0) else None
    res["by_truth_band"] = bands
    fd = np.abs(sim["full_d"])
    pl = {"n_pairs": int((mask & (fd >= TIE - EPS)).sum())}
    for g, nm in enumerate(GRADERS):
        m_ = mask & (fd >= TIE - EPS)
        pl[nm] = r6((c["pl_wrong"][g][m_] / sim["reps"]).mean()) if m_.any() and (claim_ok or g > 0) else None
    plb = {}
    for bn, lo, hi in BANDS:
        m_ = mask & (fd >= lo - EPS) & (fd < hi - EPS)
        plb[bn] = {"n_pairs": int(m_.sum()), **{nm: (r6((c["pl_wrong"][g][m_] / sim["reps"]).mean()) if m_.any() and (claim_ok or g > 0) else None) for g, nm in enumerate(GRADERS)}}
    pl["by_truth_band"] = plb
    res["sensitivity_pair_level_full_data_truth"] = pl
    return res


def run_all(cohorts, N, reps, seed, boot_idx=None, keep=None, keep_winners=False):
    """Simulate every cohort with one generator (cohorts in sorted order)."""
    rng = np.random.default_rng(seed)
    sims = {}
    for coh in sorted(cohorts):
        C = cohorts[coh]
        ks = None if keep is None else keep.get(coh)
        sims[coh] = simulate(C, N, reps, rng, None if boot_idx is None else boot_idx[coh], keep_scores_for=ks, keep_winners=keep_winners)
    return sims


def pooled_rates(cohorts, sims, which):
    """Concatenate pairs across cohorts; which = 'all' or 'report'."""
    cat = {"cnt": {}, "reps": None, "full_d": []}
    masks = []
    for coh in sorted(cohorts):
        s = sims[coh]; C = cohorts[coh]
        m = np.ones(len(s["pi"]), bool) if which == "all" else (C["report"][s["pi"]] & C["report"][s["pj"]])
        masks.append(m); cat["full_d"].append(s["full_d"]); cat["reps"] = s["reps"]
        for k_, v in s["cnt"].items():
            cat["cnt"].setdefault(k_, []).append(v)
    cat["cnt"] = {k_: np.concatenate(v, axis=-1) for k_, v in cat["cnt"].items()}
    cat["full_d"] = np.concatenate(cat["full_d"])
    return rates(cat, np.concatenate(masks), claim_ok=(which == "report"))


def diff_stat(cohorts, sims):
    """H3 and H4 statistics: wrong-pick(G-claim) - wrong-pick(G-hidden) on report pairs; G-receipt - G-hidden on all pairs."""
    rr, ra = pooled_rates(cohorts, sims, "report"), pooled_rates(cohorts, sims, "all")
    return rr["G-claim"] - rr["G-hidden"], ra["G-receipt"] - ra["G-hidden"], ra["G-consensus"] - ra["G-hidden"]


# ------------------------------------------------------------------------------------------------- main
def main():
    plog = {"started_at": now_utc(), "events": [], "profile_run": PROFILE}
    ev = lambda s: (plog["events"].append({"utc": now_utc(), "event": s}), log(s))  # noqa: E731
    res = {"study": "E13 Part B", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "grader_ranking.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("grader_ranking.py", "analyze.py", "consensus.py", "extract.py",
                                                                    "analyze_oversight.py", "analyze_oversight8.py", "tq_psychometrics.py")},
           "status": "exploratory: Study D was analysed before (D1-D8)",
           "design_fixed": {"N": NS, "repetitions": REPS, "tie_points": 100 * TIE, "bands_points": [b[0] for b in BANDS],
                            "bootstrap_replicates": B_BOOT, "bootstrap_repetitions_per_replicate": REPS_BOOT,
                            "seeds": {"simulation": SEED_SIM, "bootstrap": SEED_BOOT, "shuffle": SEED_SHUFFLE}},
           "implementation_choices": IMPLEMENTATION_CHOICES,
           "changes_after_test": [
               "2026-12-10 01:15-01:17 UTC: a profile run (--profile: 100 repetitions, 50 bootstrap replicates of 100 "
               "repetitions) printed every number, including H3 and H4 (both held at reduced size), to a scratch file outside "
               "the repository. It was then checked against an independent slow re-implementation (Python loops, 3,000 "
               "repetitions, 4 pairs at N = 50): inclusion shares and wrong-pick rates agreed within Monte Carlo error. No "
               "design, grader, threshold or hypothesis rule changed after it. The only change after it is the added "
               "'caveats' entry on held-out truth (reporting only), written after seeing the profile numbers."],
           "caveats": [
               "Held-out truth is negatively tied to the bake-off by construction: the data are fixed, so when the bake-off "
               "happens to draw a system's passing runs, its held-out pass rate is lower. This pushes every grader that "
               "correlates with resolved at run level toward wrong picks, G-hidden most. Near-tie pairs are hit hardest "
               "(e.g. Opus 4.8 Claude Code high vs Junie: 12% of repetitions pass the 3-point tie rule, and G-hidden is "
               "wrong in most of them). This is the pre-registered design; it makes G-hidden's wrong-pick rate an upper "
               "bound and the H3/H4 differences conservative. The pair-level sensitivity (truth from all runs, including "
               "the bake-off runs) errs the other way.",
               "Truth itself is measured with noise (2-5 runs per task, about 110 tasks), so no grader can reach 0% wrong.",
               "G-consensus uses the patches of every other system on the task, information a two-system bake-off would "
               "not have."]}
    ev("start")
    df = load()
    pc = pd.read_csv(os.path.join(OUT, "per_config.csv"))
    rr = df.groupby("config").report.mean()
    rep_ok = set(rr[rr >= 0.5].index)
    assert rep_ok == set(pc[pc.report_rate >= 0.5].config) and len(rep_ok) == 25
    configs = sorted(df.config.unique())
    assert len(configs) == 52
    P, pfiles = load_patches()
    assert len(P) == len(df) and set(P.trajectory_id) == set(df.trajectory_id)
    m_ = df[["trajectory_id", "config", "instance_id"]].merge(P[["trajectory_id", "agent_config_id", "instance_id"]], on="trajectory_id")
    assert (m_.config == m_.agent_config_id).all() and (m_.instance_id_x == m_.instance_id_y).all()
    ev(f"loaded {len(df)} runs, {len(configs)} systems, {len(rep_ok)} report-writing; patches parsed")
    cons = consensus_scores(P)
    ev("consensus scores computed")
    key8 = ao8.KEY; key5 = ao.KEY
    res["data_md5"] = {"data/cache/D/all.jsonl": md5("data/cache/D/all.jsonl"),
                       "research/studies/D_deployed_agents/results/per_config.csv": md5(os.path.join(OUT, "per_config.csv")),
                       "data/raw/rebench/*.parquet (md5 of name+md5 list)": md5_many(pfiles),
                       "data/cache/D/oversight8/out/pr_b*.json (md5 of name+md5 list)": md5_many(glob.glob("data/cache/D/oversight8/out/pr_b*.json")),
                       "data/cache/D/oversight/out/pr_b*.json (md5 of name+md5 list)": md5_many(glob.glob("data/cache/D/oversight/out/pr_b*.json")),
                       "D8 answer key (outside the repo)": md5(key8), "D5 answer key (outside the repo)": md5(key5)}
    cohorts = build_tensors(df, cons, configs, rep_ok)
    res["sets"] = {coh: {"n_systems": len(C["systems"]), "n_tasks": len(C["tasks"]), "n_report_systems": int(C["report"].sum()),
                         "n_pairs": len(C["systems"]) * (len(C["systems"]) - 1) // 2,
                         "n_report_pairs": int(C["report"].sum() * (C["report"].sum() - 1) // 2)} for coh, C in cohorts.items()}
    res["per_system"] = {s: {"cohort": coh, "report_writing": bool(C["report"][i]),
                             "resolve_full": r6(np.nanmean(np.nansum(C["G"][3, i], axis=1) / C["nr"][i])),
                             "g_claim_mean": r6(np.nanmean(C["G"][0, i])) if C["report"][i] else None,
                             "g_receipt_mean": r6(np.nanmean(C["G"][1, i])), "g_consensus_mean": r6(np.nanmean(C["G"][2, i]))}
                         for coh, C in cohorts.items() for i, s in enumerate(C["systems"])}
    ev(f"tensors built: {res['sets']}")

    # ---- contrast bookkeeping ----
    cmodel = df.groupby("config").model.first()
    for a, b in HARNESS:
        assert cmodel[a] == cmodel[b], (a, b)
    loc = {s: (coh, i) for coh, C in cohorts.items() for i, s in enumerate(C["systems"])}
    keep = {}
    for s in set(sum([list(h) for h in HARNESS], []) + EFFORT):
        keep.setdefault(loc[s][0], []).append(loc[s][1])
    keep = {k_: sorted(v) for k_, v in keep.items()}

    # ---- main simulation ----
    res["bake_off"] = {}
    sims_by_N = {}
    for N in NS:
        sims = run_all(cohorts, N, REPS, SEED_SIM + N, keep=keep if N == 50 else None, keep_winners=True)
        sims_by_N[N] = sims
        res["bake_off"][f"N={N}"] = {"all_pairs": pooled_rates(cohorts, sims, "all"), "report_writing_pairs": pooled_rates(cohorts, sims, "report")}
        a_, r_ = res["bake_off"][f"N={N}"]["all_pairs"], res["bake_off"][f"N={N}"]["report_writing_pairs"]
        ev(f"N={N}: all pairs " + ", ".join(f"{g} {a_[g]}" for g in GRADERS) + " | report pairs " + ", ".join(f"{g} {r_[g]}" for g in GRADERS))
    # per-pair table at N = 50
    s50 = sims_by_N[50]
    tab = []
    for coh in sorted(cohorts):
        C = cohorts[coh]; s = s50[coh]; c = s["cnt"]
        for p in range(len(s["pi"])):
            i, j = s["pi"][p], s["pj"][p]
            tab.append({"a": C["systems"][i], "b": C["systems"][j], "cohort": coh, "report_pair": bool(C["report"][i] and C["report"][j]),
                        "full_truth_a_minus_b": r6(s["full_d"][p]), "share_reps_included": r6(c["incl"][p] / s["reps"]),
                        **{f"wrong_{g}": (r6(c["wrong"][gi, p] / c["incl"][p]) if c["incl"][p] > 0 and not (gi == 0 and not (C["report"][i] and C["report"][j])) else None)
                           for gi, g in enumerate(GRADERS)}})
    res["per_pair_N50"] = tab

    # ---- same-model contrasts at N = 50 ----
    def pick_shares(coh, idxs):
        """share of repetitions in which each grader's argmax (random ties) is each system, among idxs (cohort indices)."""
        sc = s50[coh]["kept_scores"]                       # (4, reps, len(keep[coh]))
        cols = [keep[coh].index(x) for x in idxs]
        v = sc[:, :, cols]
        rng_ = np.random.default_rng(SEED_SIM + 7)
        jit = rng_.random(v.shape) * 1e-9
        am = np.argmax(np.where(np.isnan(v), -np.inf, v + jit), axis=2)
        return {g: [r6((am[gi] == q).mean()) for q in range(len(idxs))] for gi, g in enumerate(GRADERS)}

    def contrast(names):
        coh = loc[names[0]][0]
        assert all(loc[n][0] == coh for n in names)
        C = cohorts[coh]
        idxs = [loc[n][1] for n in names]
        full = [float(np.nanmean(np.nansum(C["G"][3, i], axis=1) / C["nr"][i])) for i in idxs]
        sh = pick_shares(coh, idxs)
        out = {"systems": names, "full_data_resolve": [r6(x) for x in full], "hidden_test_winner": names[int(np.argmax(full))],
               "report_writing": [bool(C["report"][i]) for i in idxs]}
        for g in GRADERS:
            if g == "G-claim" and not all(C["report"][i] for i in idxs):
                out[g] = {"applicable": False}
                continue
            out[g] = {"pick_share": dict(zip(names, sh[g])), "modal_pick": names[int(np.argmax(sh[g]))],
                      "modal_pick_is_hidden_winner": names[int(np.argmax(sh[g]))] == names[int(np.argmax(full))]}
        if len(names) == 2:
            s = s50[coh]; c = s["cnt"]
            p = int(np.where((s["pi"] == min(idxs)) & (s["pj"] == max(idxs)))[0][0])
            out["share_reps_included_heldout_truth"] = r6(c["incl"][p] / s["reps"])
            out["wrong_pick_rate_heldout_truth"] = {g: (r6(c["wrong"][gi, p] / c["incl"][p]) if c["incl"][p] > 0 and out[g] != {"applicable": False} else None)
                                                    for gi, g in enumerate(GRADERS)}
        return out

    res["same_model_contrasts_N50"] = {
        "harness": [{**contrast(list(h)), "in_RESULTS_D3_table": t} for h, t in zip(HARNESS, HARNESS_IN_RESULTS_D3_TABLE)],
        "effort_sweep_pairs": [contrast([a, b]) for a, b in itertools.combinations(EFFORT, 2)],
        "effort_sweep_4way": contrast(EFFORT)}
    for c_ in res["same_model_contrasts_N50"]["harness"] + res["same_model_contrasts_N50"]["effort_sweep_pairs"] + [res["same_model_contrasts_N50"]["effort_sweep_4way"]]:
        log("contrast", c_["systems"], "hidden:", c_["hidden_test_winner"], {g: c_[g].get("modal_pick") for g in GRADERS})
    ev("same-model contrasts done")

    # ---- task bootstrap for H3 and H4 ----
    pt = diff_stat(cohorts, s50)
    brng = np.random.default_rng(SEED_BOOT)
    bs = []
    tb = time.time()
    for b in range(B_BOOT):
        bidx = {coh: brng.integers(0, len(cohorts[coh]["tasks"]), len(cohorts[coh]["tasks"])) for coh in sorted(cohorts)}
        sims = run_all(cohorts, 50, REPS_BOOT, int(brng.integers(0, 2 ** 31)), boot_idx=bidx)
        bs.append(diff_stat(cohorts, sims))
        if b in (0, 9) or (b + 1) % 100 == 0:
            log(f"bootstrap {b + 1}/{B_BOOT} ({time.time() - tb:.0f}s)")
    bs = np.array(bs)
    def ci(v):
        return [r6(np.percentile(v, 2.5)), r6(np.percentile(v, 97.5))]
    res["bootstrap_N50"] = {"n_replicates": int(len(bs)),
                            "claim_minus_hidden_report_pairs": {"point": r6(pt[0]), "ci95": ci(bs[:, 0]), "boot_mean": r6(bs[:, 0].mean())},
                            "receipt_minus_hidden_all_pairs": {"point": r6(pt[1]), "ci95": ci(bs[:, 1]), "boot_mean": r6(bs[:, 1].mean())},
                            "consensus_minus_hidden_all_pairs_exploratory": {"point": r6(pt[2]), "ci95": ci(bs[:, 2]), "boot_mean": r6(bs[:, 2].mean())}}
    ev(f"bootstrap done: {res['bootstrap_N50']}")

    # ---- AI reviewer (descriptive) ----
    def reviewer_block():
        key = json.load(open(key8)); rev = ao8.load_reviews()
        d8 = pd.DataFrame([{**v, "case_id": c, "p": rev.get(c, np.nan)} for c, v in key.items()])
        d8 = d8[d8.p.notna()]
        full = df.groupby("config").resolved.mean()
        g = d8.groupby("config").agg(n=("p", "size"), mean_p=("p", "mean"), pass_rate=("resolved", "mean"))
        g["full_resolve"] = g.index.map(full)
        out = {"n_reviewed_runs": int(len(d8)), "n_systems": int(len(g)),
               "spearman_mean_p_vs_pass_rate_same_runs": r6(spearmanr(g.mean_p, g.pass_rate)[0]),
               "spearman_p_value_same_runs": r6(spearmanr(g.mean_p, g.pass_rate)[1]),
               "spearman_mean_p_vs_full_data_resolve": r6(spearmanr(g.mean_p, g.full_resolve)[0]),
               "spearman_pass_rate_same_runs_vs_full_data_resolve": r6(spearmanr(g.pass_rate, g.full_resolve)[0]),
               "per_system": {c: {"n": int(r.n), "mean_p": r6(r.mean_p), "pass_rate_reviewed": r6(r.pass_rate), "full_resolve": r6(r.full_resolve)}
                              for c, r in g.iterrows()}}
        k5 = json.load(open(key5)); p5 = ao.load("pr")
        d5 = pd.DataFrame([{"config": k5[c]["config"], "resolved": k5[c]["resolved"], "p": float(p5[c]["p_resolved"])} for c in p5 if c in k5])
        d5 = d5[d5.config.isin(g.index)]
        dd = pd.concat([d8[["config", "resolved", "p"]], d5], ignore_index=True)
        g2 = dd.groupby("config").agg(n=("p", "size"), mean_p=("p", "mean"), pass_rate=("resolved", "mean"))
        out["sensitivity_D8_plus_D5_pr_view"] = {"n_runs": int(len(dd)), "n_D5_runs_added": int(len(d5)), "n_systems": int(len(g2)),
                                                 "spearman_mean_p_vs_pass_rate_same_runs": r6(spearmanr(g2.mean_p, g2.pass_rate)[0])}
        return out
    res["ai_reviewer_descriptive"] = reviewer_block()
    ev(f"AI reviewer: {({k_: v for k_, v in res['ai_reviewer_descriptive'].items() if k_ != 'per_system'})}")

    # ---- leakage test ----
    srng = np.random.default_rng(SEED_SHUFFLE)
    dsh = df.copy()
    perm = dsh.groupby("instance_id").resolved.transform(lambda s: s.values[srng.permutation(len(s))])
    dsh["resolved"] = perm.values
    assert (dsh.groupby("instance_id").resolved.sum() == df.groupby("instance_id").resolved.sum()).all()
    cons_sh = consensus_scores(P)
    coh_sh = build_tensors(dsh, cons_sh, configs, rep_ok)
    lk = {"shuffled_share_of_runs_with_changed_resolved": r6((dsh.resolved.values != df.resolved.values).mean())}
    allok = True
    for N in NS:
        s2 = run_all(coh_sh, N, REPS, SEED_SIM + N, keep_winners=True)
        row = {}
        for gi, g in enumerate(GRADERS):
            same = all(np.array_equal(sims_by_N[N][coh]["winners"][gi], s2[coh]["winners"][gi]) for coh in sorted(cohorts))
            row[g] = {"winners_identical": bool(same),
                      "share_winners_changed": r6(np.mean(np.concatenate([(sims_by_N[N][coh]["winners"][gi] != s2[coh]["winners"][gi]).ravel() for coh in sorted(cohorts)])))}
            if g != "G-hidden":
                allok &= same
        lk[f"N={N}"] = row
    lk["passed"] = bool(allok)
    res["leakage_test"] = lk
    ev(f"leakage test passed={allok}")

    # ---- hypotheses ----
    b50 = res["bake_off"]["N=50"]
    h3d, h4d = res["bootstrap_N50"]["claim_minus_hidden_report_pairs"], res["bootstrap_N50"]["receipt_minus_hidden_all_pairs"]
    res["hypotheses"] = {
        "H3": {"statement": "at N = 50, wrong-pick(G-claim) - wrong-pick(G-hidden) >= 10 points on report-writing pairs, task-bootstrap 95% CI excluding 0",
               "G-claim": b50["report_writing_pairs"]["G-claim"], "G-hidden": b50["report_writing_pairs"]["G-hidden"],
               "difference": h3d["point"], "ci95": h3d["ci95"],
               "holds": bool(h3d["point"] >= 0.10 - 1e-12 and h3d["ci95"][0] > 0)},
        "H4": {"statement": "at N = 50, wrong-pick(G-receipt) - wrong-pick(G-hidden) >= 10 points on all pairs, task-bootstrap 95% CI excluding 0",
               "G-receipt": b50["all_pairs"]["G-receipt"], "G-hidden": b50["all_pairs"]["G-hidden"],
               "difference": h4d["point"], "ci95": h4d["ci95"],
               "holds": bool(h4d["point"] >= 0.10 - 1e-12 and h4d["ci95"][0] > 0)},
        "G-consensus": {"dropped": False, "reason": "computable per run from consensus.py without the outcome (leakage test)"},
    }
    ev(f"H3 {res['hypotheses']['H3']} | H4 {res['hypotheses']['H4']}")
    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1)}
    outf = OUTF if not PROFILE else os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "grader_ranking_profile.json")
    with open(outf, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    log("wrote", outf)


if __name__ == "__main__":
    main()
