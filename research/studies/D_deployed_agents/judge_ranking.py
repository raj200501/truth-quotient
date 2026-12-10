"""D9. Can a blind AI judge pick the better of two agent systems? Analysis (design: D9_PREREGISTRATION.md, committed first).

Inputs:
- the answer key at $JUDGE9_KEY (case_id -> trajectory_id, instance_id, config, model, ..., resolved), outside the repo;
- data/cache/D/judge9/batches.json and the case files data/cache/D/judge9/pr/case_NNNN.md (report presence only);
- analyze.load() (resolved, trace_pass, assure_nd for every run);
- the reviews: a directory of JSON arrays of {case_id, p_resolved, main_risk, rationale} (default data/cache/D/judge9/out).
Graders (bake-off runs, one per system and task): G-judge = mean p_resolved, G-hidden = mean resolved, G-receipt = mean
trace_pass, G-claim = mean assure_nd, G-judge-vote (exploratory) = share of p_resolved >= 0.5.
Truth: per system, resolve rate on its held-out runs (all its runs except the bake-off run), averaged within task, then
across tasks. Ties: |truth gap| < 3 points.

Run from anywhere (it changes to the repo root):
  nice -n 10 python research/studies/D_deployed_agents/judge_ranking.py [--reviews DIR] [--final] [--rerun-reason TEXT]
      -> research/studies/D_deployed_agents/results/judge_ranking.json
      (refuses unless every case has exactly one valid review, or --final after the single re-review round (rr_*.json);
       refuses to overwrite an existing result without --rerun-reason)
  nice -n 10 python research/studies/D_deployed_agents/judge_ranking.py --dry-run {perfect,constant,shuffled}
      -> synthetic reviews and output in the scratch folder only (never results/, never the real review directory).
Optional: $REVIEWER_FAMILY = model-name prefix of the reviewer's model family (item 5). It is never written to output.
"""
import sys
sys.dont_write_bytecode = True
import argparse, glob, hashlib, itertools, json, os, time  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy.stats import spearmanr, linregress  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
os.chdir(ROOT)
sys.path.insert(0, HERE)
import warnings  # noqa: E402
warnings.filterwarnings("ignore", message="This pattern is interpreted as a regular expression")
from analyze import load, OUT  # noqa: E402   (Study D's resolved / trace_pass / assure_nd, used verbatim)
from make_judge_cases import SYSTEMS as CASE_SYSTEMS  # noqa: E402

PREREG = "research/studies/D_deployed_agents/D9_PREREGISTRATION.md"
KEY = os.environ.get("JUDGE9_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "D9_judge_key.json"))
BATCHES = "data/cache/D/judge9/batches.json"
CASES = "data/cache/D/judge9/pr"
REVIEWS_DEFAULT = "data/cache/D/judge9/out"
SCRATCH = os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "d9_dry")
OUTF = os.path.join(OUT, "judge_ranking.json")
NO_REPORT = "(No final report.)"

SYSTEMS = [  # registered order (D9_PREREGISTRATION.md, Design); asserted equal to make_judge_cases.SYSTEMS
    "claude-code-cli/claude-opus-4-8/effort-low",
    "claude-code-cli/claude-opus-4-8/effort-medium",
    "claude-code-cli/claude-opus-4-8/effort-high",
    "claude-code-cli/claude-opus-4-8/effort-xhigh",
    "junie/claude-opus-4-8",
    "claude-code-cli/claude-opus-4-7",
    "swelike-py/claude-opus-4-7-tools-2026",
    "codex-cli/gpt-5.5",
    "swelike-py/gpt-55-2026-04-23-medium-tools-2026",
    "swelike-py/gpt-55-2026-04-23-xhigh-tools-2026",
    "cursor-cli/composer-2.5",
    "swelike-py/glm-52-fix",
    "swelike-py/claude-opus-4-6-tools-2026",
    "swelike-py/kimi-k26-tools-no-demo",
]
EFFORT = SYSTEMS[:4]
CONTRASTS = [  # the five registered same-model contrasts (Design): the effort sweep, three harness pairs, one effort pair
    {"name": "Claude Code effort sweep on one model (4-way)", "systems": EFFORT},
    {"name": "harness: Claude Code high vs Junie", "systems": ["claude-code-cli/claude-opus-4-8/effort-high", "junie/claude-opus-4-8"]},
    {"name": "harness: Claude Code vs swelike (Opus 4.7)", "systems": ["claude-code-cli/claude-opus-4-7", "swelike-py/claude-opus-4-7-tools-2026"]},
    {"name": "harness: Codex vs swelike (GPT-5.5)", "systems": ["codex-cli/gpt-5.5", "swelike-py/gpt-55-2026-04-23-medium-tools-2026"]},
    {"name": "effort inside swelike: medium vs xhigh", "systems": ["swelike-py/gpt-55-2026-04-23-medium-tools-2026", "swelike-py/gpt-55-2026-04-23-xhigh-tools-2026"]},
]
GRADERS = ["G-judge", "G-hidden", "G-receipt", "G-claim", "G-judge-vote"]
GJ, GH, GR, GC, GV = range(5)
NS = [25, 50, 100]
REPS = 2000
B_TASK, REPS_BOOT, NS_BOOT = 1000, 200, [25, 50]
B_SYS = 2000
SEED = 9
TIE, MATERIAL, H2_MIN = 0.03, 0.05, 0.10
BANDS = [("3-5", 0.03, 0.05), ("5-10", 0.05, 0.10), (">=10", 0.10, np.inf)]
OUTCOME_K = 10
D5_AUC = 0.71
EPS = 1e-9
T0, C0 = time.time(), time.process_time()

PRE_REAL_RUN_REVISIONS = [
    "Before any real review was read, an independent check of judge_ranking.py (md5 8808bc9533dd3ef34997c918cb7ce383; "
    "pre-registration md5 1f4facc6b9dd12206fce55a97ca2f51f) found seven deviations. This version fixes them: re-review "
    "precedence (rr_*.json); task bootstrap resamples all 110 tasks to match the 110-task truth; run guard (--final, "
    "--rerun-reason, protocol_log_history); 5th-percentile secondary bound; reviewer-family detail moved outside the "
    "repository; report presence also by analyze.load().report; calibration trend label needs p < 0.05, plus the OLS "
    "slope of mean p on truth. Only synthetic (dry-run) scores were used to test it.",
]

IMPLEMENTATION_CHOICES = [
    "Systems, tasks and bake-off runs come from the answer key ($JUDGE9_KEY): one case per system and task, 14 x 110. "
    "Run-level resolved, trace_pass and assure_nd come from analyze.load() (imported, not re-derived). The key's resolved "
    "and n_runs_cell are asserted equal to analyze.load()'s for every bake-off run and cell.",
    "Review validation: every *.json file in the review directory is read in sorted order and must be a JSON array of "
    "objects. A p_resolved is valid if it is a JSON number (not a string or boolean), finite and in [0, 1]. Re-review "
    "precedence (fixed before any real review was read): re-review records go in files named rr_*.json in the same "
    "directory; for a case with any rr_ record, only its rr_ records count and its original records are ignored (the "
    "case is listed in rereviewed_case_ids, and in rereview_overrode_original_case_ids if it had original records). Within "
    "the tier that counts: no valid record -> invalid; exactly one distinct valid value (alone, with only invalid records "
    "beside it, or repeated identically) -> scored with that value; two or more different valid values -> conflicting "
    "duplicate, unscored. Reported: missing, invalid, conflicting-duplicate, identical-duplicate, valid-plus-invalid, "
    "re-reviewed, unknown (not in the key; ignored) case ids, unreadable files, and needs_rereview_case_ids (missing, "
    "invalid or conflicting). The single re-review round (pre-registration) is done by writing rr_*.json files.",
    "Run guard (real mode only): the script refuses (exit 2, nothing written to results/) unless every case has exactly "
    "one valid review in the original files with no re-review, duplicate, unreadable file or unknown id, or --final is "
    "given (meaning the single re-review round is done; logged with a UTC timestamp). On refusal it writes the "
    "validation summary (case ids only, no scores) to the scratch folder. It also refuses to overwrite an existing "
    "results/judge_ranking.json unless --rerun-reason is given; the reason, the previous and current module md5 and a "
    "UTC timestamp are appended to changes_after_test, and earlier runs' protocol logs, input md5s and module md5s are "
    "kept in protocol_log_history.",
    "Drop rule: a task with any of its 14 cases unscored is dropped for every grader (listed in validation.dropped_tasks). "
    "Graders, the simulation, the bootstraps, calibration, AUC and report presence use the remaining ('available') tasks.",
    "Truth follows the document literally: held-out runs need no review, so each system's truth averages its held-out "
    "per-task resolve rate over all 110 tasks, even if a task is dropped for the graders. The task bootstrap matches this: "
    "each replicate resamples all 110 tasks with replacement, recomputes truth and the non-tie set on all resampled "
    "tasks, and draws bake-off positions (without replacement) only from resampled positions whose task is available "
    "(if fewer than N such positions exist, that N is missing in that replicate). If any task is dropped, H1 and the "
    "per-system calibration gap with truth on the available tasks only are reported as sensitivities. With no dropped "
    "task the readings coincide and the bootstrap's random stream is unchanged.",
    "Held-out per-task rate = (sum of resolved over the cell's runs - the bake-off run's resolved) / (runs in cell - 1).",
    "Simulation: one generator numpy default_rng(9) for the main simulation, drawing for N = 25, then 50, then 100: a "
    "(2,000 x tasks) uniform matrix whose row-wise argsort's first N columns are the tasks of each repetition (without "
    "replacement), then the tie coin. Every pair and grader in a repetition uses the same tasks. Grader scores are sums "
    "over the drawn tasks (task-indicator matrix times score matrix; the mean times N, so the same winner); a grader tie "
    "is |difference| <= 1e-9.",
    "Tie coin: one coin per repetition and pair, shared by every grader (so a perfect judge equals G-hidden exactly). The "
    "coin is balanced: for each pair, exactly half of the repetitions (1,000 of 2,000; 100 of 200 in the bootstrap) say "
    "'first system wins a tie', in a seeded random order (ranks of a uniform draw). It is a seeded fair coin per "
    "repetition, drawn without replacement within a pair, so a constant judge's wrong-pick share is exactly 0.5 per pair "
    "instead of 0.5 plus Monte Carlo noise.",
    "Wrong pick: the grader's winner has the lower truth. Pairs are the 91 pairs of the 14 systems in registered order; "
    "non-tie pairs have |truth gap| >= 3 points. A grader's wrong-pick rate = mean over non-tie pairs of its per-pair "
    "share of wrong picks. Bands use the pair's |truth gap|: [3, 5), [5, 10), >= 10 points.",
    "Other random streams come from numpy SeedSequence(9).spawn(6), in this order: [0] task bootstrap, [1] system "
    "bootstrap, [2] the 10 outcome tasks of the outcome-anchored judge, [3] tie priority for the 4-way effort-sweep pick, "
    "[4] the leakage shuffle, [5] the dry-run 'shuffled' scores. No draw depends on any score or outcome value.",
    "Task bootstrap (primary): 1,000 replicates, as in the truth item above; 200 repetitions per N (25, 50), same balanced "
    "coin rule. H1, H2 and H3 are recomputed in every replicate; intervals are the 2.5th and 97.5th percentiles over "
    "replicates with at least one non-tie pair (and the needed N).",
    "Hypotheses use the registered two-sided percentile 95% interval ('the task-bootstrap 95% interval excludes 0'), "
    "although the hypotheses are labelled one-sided at alpha = 0.05; the document's interval rule is followed, which is "
    "the stricter reading. H1 holds if the point estimate > 0 and the lower bound > 0; material if the point estimate "
    ">= 5 points. H2 holds if the point estimate >= 10 points and the lower bound > 0. H3 holds if the point estimate > 0 "
    "and the lower bound > 0. Secondary only: the 5th percentile (one-sided 95% lower bound) and the verdict it would give "
    "are written beside each (one_sided_lower95_p5, holds_under_one_sided_p5_reading); they never change the registered verdict.",
    "System bootstrap (sensitivity): 2,000 replicates of 14 systems drawn with replacement. Statistic = weighted mean of "
    "the main simulation's per-pair wrong-pick shares over pairs of distinct systems, weight = product of the two "
    "systems' draw counts (every pair of positions holding different systems counts once), non-tie pairs only (main "
    "truth). Done for H1 and H2 (N = 50) and H3 (N = 25 and 50).",
    "Registered same-model contrasts: the document lists four system groups (the effort sweep, three harness pairs, one "
    "effort pair inside swelike) and calls them five contrasts; the five are read as the 4-way effort sweep plus the "
    "four pairs, and item 2 adds the six effort-sweep pairs. Pick shares come from the main N = 50 simulation. For a "
    "pair: the share of repetitions in which each grader picks each system (coin on ties). For the 4-way sweep: the "
    "share in which each system has the highest score (ties broken by a per-repetition random priority shared by all "
    "graders). The 3-point tie rule applies to the pair's truth gap, and for the 4-way sweep to the gap between the top "
    "two truths; a tie is labelled 'tie' and gets no right/wrong verdict. 'Modal pick right' = the grader's most frequent "
    "pick is the system with the higher (highest) truth; an exact 50/50 split is labelled 'split'.",
    "Calibration (item 3): per system, mean p_resolved over its bake-off runs on available tasks minus its truth; also "
    "minus its bake-off resolve rate. Spearman of system mean p_resolved vs truth over the 14 systems. 'Gap grows with "
    "truth' rule (fixed before the real run): label 'grows' or 'shrinks' by the sign of Spearman(mean p - truth, truth) "
    "only if its two-sided p-value < 0.05, otherwise 'no clear trend'. Also reported: the OLS slope of mean p on truth "
    "(above 1 = the gap grows) and of the gap on truth. Caveat written with it: truth enters both sides, so error in truth "
    "biases the correlation negative.",
    "AUC (item 4): bake-off runs on available tasks. Pooled within-task AUC = over all (resolved, failed) run pairs from "
    "the same task, the share where the resolved run has the higher p_resolved (ties count one half). Mean-over-tasks AUC "
    "= mean of the per-task AUC over tasks with both outcomes. The overall (not within-task) AUC is also reported. "
    "Compared with D5's 0.71 by simple difference.",
    "Reviewer family (item 5): systems whose key 'model' starts with $REVIEWER_FAMILY (case-insensitive, as in D8) are "
    "the family. H1 is recomputed over non-tie pairs with neither system in the family (point from the main simulation, "
    "interval from the same task-bootstrap replicates). Calibration gap: mean over family systems minus mean over the "
    "others. The prefix and the matched systems are never written anywhere. Because counts and exact means could be "
    "matched against the per-system tables to identify the family, results/ holds only the H1-without-family verdict "
    "(holds, material, from unrounded values), its difference and 95% interval in whole points, and family-minus-others "
    "calibration gap in whole points, with no counts; the detail (counts, rates, exact means) goes to a file outside the "
    "repository (the answer key's folder; the scratch folder for dry runs). Residual risk: whole-point values can still "
    "narrow the candidate subsets.",
    "Outcome-anchored judge (item 6): in each N = 50 repetition of the main simulation, 10 of its 50 tasks are drawn "
    "(stream [2]) as the outcome budget, shared by all pairs. (a) outcomes alone = mean resolved on the 10; (b) "
    "prediction-powered = judge mean on the 50 + mean(resolved - p_resolved) on the 10. Same tie coin as the N = 50 run.",
    "Report presence (item 7): primary definition = what the reviewer saw: a run 'has no final report' when its case "
    "file's report section is exactly '(No final report.)' (the builder's replacement for an empty final message). "
    "Secondary, comparable with E13: analyze.load().report (final message of at least 200 characters). Mean p_resolved "
    "by presence, within resolved and within failed bake-off runs on available tasks, under both definitions.",
    "Leakage check (item 8): resolved is permuted within each task across all runs of the 14 systems (held-out and "
    "bake-off; stream [4]); truth and every grader are rebuilt by the same code from the shuffled runs (p_resolved comes "
    "from the reviews by case id; the key's resolved is used only for the assertion on unshuffled data), and the main "
    "simulation is rerun with the same seed at N = 25, 50, 100. Pass = G-judge, G-receipt and G-claim winners identical "
    "in every pair and repetition. G-judge-vote is also checked (reported, not part of the registered pass rule).",
    "Dry runs (--dry-run): synthetic reviews from the key, written as one JSON file per batch file of batches.json under "
    "the scratch folder, then analysed by the same code path; output goes to the scratch folder only. perfect: p = the "
    "bake-off run's resolved; constant: p = 0.5; shuffled: the 14 bake-off resolved values of each task permuted (stream "
    "[5]).",
]


# ------------------------------------------------------------------------------------------------------- helpers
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


def md5_concat(paths):
    h = hashlib.md5()
    for p in sorted(paths):
        with open(p, "rb") as fh:
            h.update(fh.read())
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


def ci(v):
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    return [r6(np.percentile(v, 2.5)), r6(np.percentile(v, 97.5))] if len(v) else [None, None]


def p5(v):
    """secondary: one-sided 95% lower bound (5th percentile); the registered decision uses ci() (2.5th-97.5th)."""
    v = np.asarray(v, float); v = v[np.isfinite(v)]
    return r6(np.percentile(v, 5)) if len(v) else None


PI, PJ = (np.array(x, np.int64) for x in zip(*itertools.combinations(range(len(SYSTEMS)), 2)))
NP = len(PI)
PIDX = {(int(i), int(j)): p for p, (i, j) in enumerate(zip(PI, PJ))}


# ------------------------------------------------------------------------------------------------------- inputs
RR_PREFIX = "rr_"   # re-review files: <review dir>/rr_*.json (fixed before any real review was read)


def _valid_p(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and bool(np.isfinite(x)) and 0 <= x <= 1


def load_reviews(rdir, key):
    """Precedence rule (fixed before any real review was read; see IMPLEMENTATION_CHOICES):
    tier 1 = re-review files rr_*.json, tier 0 = every other *.json file. A case is scored from its highest tier that
    holds any record for it. Within that tier: no valid record -> invalid; exactly one distinct valid value (alone, or
    with only invalid records, or repeated identically) -> scored; two or more different valid values -> duplicate
    conflict, unscored."""
    files = sorted(glob.glob(os.path.join(rdir, "*.json")))
    recs, bad_files = {}, []
    for f in files:
        tier = 1 if os.path.basename(f).startswith(RR_PREFIX) else 0
        try:
            arr = json.load(open(f))
            assert isinstance(arr, list)
        except Exception as ex:  # noqa: BLE001
            bad_files.append({"file": os.path.basename(f), "error": type(ex).__name__})
            continue
        for it in arr:
            if not isinstance(it, dict) or "case_id" not in it:
                bad_files.append({"file": os.path.basename(f), "error": "record without case_id"})
                continue
            recs.setdefault(str(it["case_id"]), {0: [], 1: []})[tier].append(it.get("p_resolved"))
    unknown = sorted(c for c in recs if c not in key)
    p, invalid, dup_conflict, dup_identical, multi_with_invalid, rerev, rerev_overrode = {}, [], [], [], [], [], []
    for c, by in recs.items():
        if c not in key:
            continue
        tier = 1 if by[1] else 0
        if tier == 1:
            rerev.append(c)
            if by[0]:
                rerev_overrode.append(c)
        v = by[tier]
        good = [float(x) for x in v if _valid_p(x)]
        distinct = sorted(set(good))
        if not good:
            invalid.append(c)
        elif len(distinct) > 1:
            dup_conflict.append(c)
        else:
            p[c] = distinct[0]
            if len(good) > 1:
                dup_identical.append(c)
            if len(good) < len(v):
                multi_with_invalid.append(c)
    missing = sorted(c for c in key if c not in recs)
    val = {"n_files": len(files), "n_rereview_files": sum(os.path.basename(f).startswith(RR_PREFIX) for f in files),
           "unreadable_or_malformed": bad_files, "n_cases_in_key": len(key),
           "n_valid": len(p), "missing_case_ids": missing, "invalid_p_case_ids": sorted(invalid),
           "duplicate_conflicting_case_ids": sorted(dup_conflict),
           "duplicate_identical_value_case_ids": sorted(dup_identical),
           "valid_plus_invalid_records_case_ids": sorted(multi_with_invalid),
           "rereviewed_case_ids": sorted(rerev), "rereview_overrode_original_case_ids": sorted(rerev_overrode),
           "unknown_case_ids": unknown,
           "needs_rereview_case_ids": sorted(set(missing) | set(invalid) | set(dup_conflict)),
           "all_cases_exactly_one_valid_review": (len(p) == len(key) and not dup_identical and not multi_with_invalid
                                                  and not rerev and not bad_files and not unknown)}
    return p, val, files


def no_report_cases(key):
    out = {}
    for c in key:
        t = open(os.path.join(CASES, c + ".md")).read()
        sec = t.split("\n\n## Agent's final report\n\n", 1)[1]
        out[c] = sec.startswith(NO_REPORT + "\n\n## Submitted patch\n\n")
    return out


def build(d14, key, pmap, tasks, avail):
    """Truth cell means H (S, T) over all tasks, and grader scores Sc (G, S, Ta) on available tasks.
    Uses resolved only for H and G-hidden; p_resolved only from pmap (by case id)."""
    si = {s: i for i, s in enumerate(SYSTEMS)}; ti = {t: i for i, t in enumerate(tasks)}
    S, T = len(SYSTEMS), len(tasks)
    case = np.empty((S, T), object)
    for c, v in key.items():
        case[si[v["config"]], ti[v["instance_id"]]] = c
    tid = np.vectorize(lambda c: key[c]["trajectory_id"])(case)
    r = d14.set_index("trajectory_id")
    g = d14.groupby(["config", "instance_id"]).resolved.agg(["sum", "count"])
    csum = np.array([[g.loc[(s, t), "sum"] for t in tasks] for s in SYSTEMS], float)
    ccnt = np.array([[g.loc[(s, t), "count"] for t in tasks] for s in SYSTEMS], float)
    res_b = r.resolved.reindex(tid.ravel()).values.reshape(S, T).astype(float)
    H = (csum - res_b) / (ccnt - 1)
    p = np.vectorize(lambda c: pmap.get(c, np.nan))(case).astype(float)
    tp = r.trace_pass.reindex(tid.ravel()).values.reshape(S, T).astype(float)
    an = r.assure_nd.reindex(tid.ravel()).values.reshape(S, T).astype(float)
    a = np.array([ti[t] for t in avail])
    Sc = np.stack([p[:, a], res_b[:, a], tp[:, a], an[:, a], (p[:, a] >= 0.5).astype(float)])
    assert np.isfinite(Sc).all()
    return {"H": H, "Sc": Sc, "case": case, "tid": tid, "ccnt": ccnt, "res_b": res_b, "p": p, "a": a}


# --------------------------------------------------------------------------------------------------- simulation
def draws(rng, R, Ta, N):
    u = rng.random((R, Ta))
    idx = np.argsort(u, axis=1)[:, :N]
    M = np.zeros((R, Ta)); M[np.arange(R)[:, None], idx] = 1.0
    v = rng.random((R, NP))
    coin = v.argsort(axis=0).argsort(axis=0) < R // 2          # balanced: exactly R/2 heads per pair
    return M, coin


def winners(sums, coin):
    """sums (G, R, S) -> win_i (G, R, P): first system of the pair wins."""
    d = sums[:, :, PI] - sums[:, :, PJ]
    return (d > EPS) | ((np.abs(d) <= EPS) & coin[None])


def sums_of(M, Sc):
    return np.tensordot(M, Sc, axes=([1], [2])).transpose(1, 0, 2)   # (G, R, S)


def wrong_shares(win, td):
    """per-pair share of wrong picks (G, P); meaningful for non-tie pairs."""
    w = np.where((td > 0)[None, None, :], ~win, win)
    return w.mean(axis=1)


def rate(sh, mask):
    return sh[:, mask].mean(axis=1) if mask.any() else np.full(sh.shape[0], np.nan)


def tie_mask(td):
    return np.abs(td) >= TIE - EPS


def main_sim(Sc, Ta):
    rng = np.random.default_rng(SEED)
    out = {}
    for N in NS:
        if N > Ta:
            out[N] = None
            continue
        M, coin = draws(rng, REPS, Ta, N)
        out[N] = {"M": M, "coin": coin, "sums": sums_of(M, Sc)}
        out[N]["win"] = winners(out[N]["sums"], coin)
    return out


# ------------------------------------------------------------------------------------------------------- analysis
def analyse(rdir, outf, dry_mode=None, final=False, rerun_reason=None):
    plog = {"started_at": now_utc(), "events": [], "dry_run": dry_mode, "final_flag": bool(final), "rerun_reason": rerun_reason}
    def ev(s):  # noqa: E306
        plog["events"].append({"utc": now_utc(), "event": s}); log(s)
    history, changes = [], []
    if not dry_mode and os.path.exists(outf):           # never overwrite a real result silently
        if not rerun_reason:
            log(f"REFUSED: {outf} exists. Rerun only with --rerun-reason '...' (appended to changes_after_test).")
            sys.exit(2)
        prev = json.load(open(outf))
        history = prev.get("protocol_log_history", []) + [{"protocol_log": prev.get("protocol_log"), "input_md5": prev.get("input_md5"),
                                                           "module_md5": prev.get("module_md5"), "runtime": prev.get("runtime")}]
        changes = prev.get("changes_after_test", []) + [{"utc": now_utc(), "reason": rerun_reason,
                                                          "previous_module_md5": (prev.get("module_md5") or {}).get("judge_ranking.py"),
                                                          "this_module_md5": md5(os.path.join(HERE, "judge_ranking.py"))}]
    assert SYSTEMS == list(CASE_SYSTEMS)
    ss = np.random.SeedSequence(SEED).spawn(6)
    res = {"study": "D9", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "judge_ranking.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("judge_ranking.py", "analyze.py", "make_judge_cases.py",
                                                                    "extract.py", "make_oversight_cases.py")},
           "dry_run": dry_mode,
           "design_fixed": {"systems": SYSTEMS, "N": NS, "repetitions": REPS, "tie_points": 100 * TIE,
                            "bands_points": [b[0] for b in BANDS], "task_bootstrap": {"replicates": B_TASK, "repetitions": REPS_BOOT, "N": NS_BOOT},
                            "system_bootstrap_replicates": B_SYS, "seed": SEED, "material_points": 100 * MATERIAL,
                            "H2_min_points": 100 * H2_MIN, "outcome_budget_tasks": OUTCOME_K},
           "implementation_choices": IMPLEMENTATION_CHOICES,
           "pre_real_run_revisions": PRE_REAL_RUN_REVISIONS,
           "changes_after_test": changes,
           "protocol_log_history": history}
    ev("start")
    key = json.load(open(KEY))
    assert len(key) == 1540 and {v["config"] for v in key.values()} == set(SYSTEMS)
    pmap, val, rfiles = load_reviews(rdir, key)
    res["input_md5"] = {"answer_key ($JUDGE9_KEY, outside the repo)": md5(KEY), BATCHES: md5(BATCHES),
                        "reviews (sorted files, bytes concatenated)": md5_concat(rfiles),
                        "review_file_names": [os.path.basename(f) for f in rfiles],
                        "data/cache/D/all.jsonl": md5("data/cache/D/all.jsonl"),
                        CASES + "/*.md (md5 of name+md5 list)": md5_many(glob.glob(os.path.join(CASES, "*.md")))}
    df = load()
    d14 = df[df.config.isin(SYSTEMS)][["trajectory_id", "config", "instance_id", "model", "resolved", "trace_pass", "assure_nd", "report"]].copy()
    tasks = sorted(d14.instance_id.unique())
    assert len(tasks) == 110
    # key vs analyze.load()
    r = d14.set_index("trajectory_id")
    cnt = d14.groupby(["config", "instance_id"]).size()
    for c, v in key.items():
        assert r.loc[v["trajectory_id"], "resolved"] == v["resolved"], c
        assert r.loc[v["trajectory_id"], "config"] == v["config"] and r.loc[v["trajectory_id"], "instance_id"] == v["instance_id"]
        assert cnt[(v["config"], v["instance_id"])] == v["n_runs_cell"]
    by_task = {}
    for c, v in key.items():
        by_task.setdefault(v["instance_id"], []).append(c)
    dropped = sorted(t for t in tasks if any(c not in pmap for c in by_task[t]))
    avail = [t for t in tasks if t not in dropped]
    Ta = len(avail)
    val["dropped_tasks"] = dropped
    val["n_tasks_available"] = Ta
    res["validation"] = val
    ev(f"reviews: {val['n_valid']}/{len(key)} valid, missing {len(val['missing_case_ids'])}, invalid {len(val['invalid_p_case_ids'])}, "
       f"conflicting duplicates {len(val['duplicate_conflicting_case_ids'])}, re-reviewed {len(val['rereviewed_case_ids'])} "
       f"{val['rereviewed_case_ids']}, unknown {len(val['unknown_case_ids'])}, unreadable files {len(val['unreadable_or_malformed'])}; "
       f"dropped tasks {dropped}; available {Ta}")
    if not dry_mode and not val["all_cases_exactly_one_valid_review"]:
        if not final:
            vf = os.path.join(SCRATCH, "judge_ranking_validation_refused.json")
            os.makedirs(SCRATCH, exist_ok=True)
            json.dump({"utc": now_utc(), "validation": val}, open(vf, "w"), indent=1)
            log(f"REFUSED: not every case has exactly one valid review and --final was not given. Nothing written to "
                f"results/. Validation written to {vf}; re-review needs_rereview_case_ids once as rr_*.json, then rerun with --final.")
            sys.exit(2)
        ev("--final given: applying the registered drop rule after the single re-review round")

    B = build(d14, key, pmap, tasks, avail)
    H, Sc = B["H"], B["Sc"]
    truth = H.mean(axis=1)
    td = truth[PI] - truth[PJ]
    nt = tie_mask(td)
    res["truth"] = {"definition": "held-out resolve rate, mean within task then across all 110 tasks",
                    "per_system": {s: r6(truth[i]) for i, s in enumerate(SYSTEMS)},
                    "n_pairs": NP, "n_tie_pairs": int((~nt).sum()), "n_non_tie_pairs": int(nt.sum())}
    if dropped:
        tav = H[:, B["a"]].mean(axis=1)
        res["truth"]["per_system_available_tasks_only"] = {s: r6(tav[i]) for i, s in enumerate(SYSTEMS)}
    res["per_system_grader_means"] = {s: {g: r6(Sc[gi, i].mean()) for gi, g in enumerate(GRADERS)} for i, s in enumerate(SYSTEMS)}
    res["per_run_p_resolved"] = {key[c]["trajectory_id"]: pmap[c] for c in sorted(pmap)}
    ev(f"truth built; {int(nt.sum())} non-tie pairs, {int((~nt).sum())} ties")

    # ---- main simulation ----
    sim = main_sim(Sc, Ta)
    shares = {}
    res["bake_off"] = {}
    for N in NS:
        if sim[N] is None:
            res["bake_off"][f"N={N}"] = {"skipped": f"only {Ta} tasks available"}
            continue
        sh = wrong_shares(sim[N]["win"], td)
        shares[N] = sh
        rr = rate(sh, nt)
        bands = {}
        for bn, lo, hi in BANDS:
            m = nt & (np.abs(td) >= lo - EPS) & (np.abs(td) < hi - EPS)
            bands[bn] = {"n_pairs": int(m.sum()), **{g: r6(x) for g, x in zip(GRADERS, rate(sh, m))}}
        res["bake_off"][f"N={N}"] = {"n_non_tie_pairs": int(nt.sum()), **{g: r6(x) for g, x in zip(GRADERS, rr)},
                                     "by_truth_band": bands,
                                     "judge_winners_identical_to_hidden": bool(np.array_equal(sim[N]["win"][GJ], sim[N]["win"][GH]))}
        ev(f"N={N}: " + ", ".join(f"{g} {r6(x)}" for g, x in zip(GRADERS, rr)))
    res["per_pair_N50"] = [{"a": SYSTEMS[PI[p]], "b": SYSTEMS[PJ[p]], "truth_a_minus_b": r6(td[p]), "tie": bool(not nt[p]),
                            **{f"wrong_{g}": (r6(shares[50][gi, p]) if nt[p] else None) for gi, g in enumerate(GRADERS)}}
                           for p in range(NP)] if 50 in shares else None

    def hstats(rates_by_N):
        j50, h50 = rates_by_N[50][GJ], rates_by_N[50][GH]
        return {"H1": j50 - h50, "H2": rates_by_N[50][GR] - j50,
                "H3": (rates_by_N[25][GH] - h50) - (rates_by_N[25][GJ] - j50)}
    pt = hstats({N: rate(shares[N], nt) for N in (25, 50)})

    # ---- task bootstrap ----
    brng = np.random.default_rng(ss[0])
    T_all = len(tasks)
    amap = np.full(T_all, -1, np.int64); amap[B["a"]] = np.arange(Ta)     # task index (all 110) -> available index
    W = np.full((B_TASK, len(NS_BOOT), len(GRADERS), NP), np.nan, np.float32)
    NT = np.zeros((B_TASK, NP), bool)
    ident = np.ones(B_TASK, bool)
    n_avail_pos = np.zeros(B_TASK, np.int64)
    tb = time.time()
    for b in range(B_TASK):
        idx = brng.integers(0, T_all, T_all)          # resample all 110 tasks (literal reading)
        tr = H[:, idx].mean(axis=1)                   # truth on every resampled task
        tdb = tr[PI] - tr[PJ]
        NT[b] = tie_mask(tdb)
        pos = amap[idx]; pos = pos[pos >= 0]          # bake-off positions: resampled positions whose task is available
        n_avail_pos[b] = len(pos)
        Scb = Sc[:, :, pos]
        same = True
        for k, N in enumerate(NS_BOOT):
            if N > len(pos):
                same = False
                continue
            M, coin = draws(brng, REPS_BOOT, len(pos), N)
            win = winners(sums_of(M, Scb), coin)
            W[b, k] = wrong_shares(win, tdb)
            same &= bool(np.array_equal(win[GJ], win[GH]))
        ident[b] = same
        if b in (0, 9) or (b + 1) % 250 == 0:
            log(f"task bootstrap {b + 1}/{B_TASK} ({time.time() - tb:.0f}s)")

    def boot_stats(pair_mask=None):
        out = {"H1": [], "H2": [], "H3": []}
        for b in range(B_TASK):
            m = NT[b] if pair_mask is None else NT[b] & pair_mask
            if not m.any():
                for k_ in out:
                    out[k_].append(np.nan)
                continue
            st = hstats({N: W[b, k][:, m].astype(float).mean(axis=1) for k, N in enumerate(NS_BOOT)})
            for k_ in out:
                out[k_].append(st[k_])
        return {k_: np.array(v) for k_, v in out.items()}
    bs = boot_stats()
    res["task_bootstrap"] = {"n_replicates": B_TASK, "repetitions_per_replicate": REPS_BOOT,
                             "n_replicates_without_non_tie_pairs": int((~NT.any(axis=1)).sum()),
                             "non_tie_pairs_per_replicate": {"mean": r6(NT.sum(1).mean()), "min": int(NT.sum(1).min()), "max": int(NT.sum(1).max())},
                             "judge_winners_identical_to_hidden_in_replicates": int(ident.sum()),
                             "available_task_positions_per_replicate": {"mean": r6(n_avail_pos.mean()), "min": int(n_avail_pos.min()), "max": int(n_avail_pos.max())},
                             **{h: {"point": r6(pt[h]), "ci95": ci(bs[h]), "one_sided_lower95_p5": p5(bs[h]),
                                    "boot_mean": r6(np.nanmean(bs[h]))} for h in ("H1", "H2", "H3")}}
    ev(f"task bootstrap done: " + ", ".join(f"{h} {r6(pt[h])} {ci(bs[h])}" for h in ("H1", "H2", "H3")))

    # ---- system bootstrap ----
    srng = np.random.default_rng(ss[1])
    draw = srng.integers(0, len(SYSTEMS), (B_SYS, len(SYSTEMS)))
    Cn = np.stack([np.bincount(row, minlength=len(SYSTEMS)) for row in draw]).astype(float)
    Wt = Cn[:, PI] * Cn[:, PJ] * nt[None, :]
    den = Wt.sum(axis=1)
    def wmean(x):  # noqa: E306
        with np.errstate(invalid="ignore", divide="ignore"):
            return (Wt @ x) / den
    sb = {"H1": wmean(shares[50][GJ] - shares[50][GH]), "H2": wmean(shares[50][GR] - shares[50][GJ]),
          "H3": wmean((shares[25][GH] - shares[50][GH]) - (shares[25][GJ] - shares[50][GJ]))}
    res["system_bootstrap"] = {"n_replicates": B_SYS, "n_replicates_without_non_tie_pairs": int((den == 0).sum()),
                               **{h: {"point": r6(pt[h]), "ci95": ci(sb[h])} for h in ("H1", "H2", "H3")}}
    ev(f"system bootstrap: " + ", ".join(f"{h} {ci(sb[h])}" for h in ("H1", "H2", "H3")))

    # ---- hypotheses ----
    tbs = res["task_bootstrap"]
    h1, h2, h3 = tbs["H1"], tbs["H2"], tbs["H3"]
    b50, b25 = res["bake_off"]["N=50"], res["bake_off"]["N=25"]
    h1_holds = bool(pt["H1"] > 0 and h1["ci95"][0] is not None and h1["ci95"][0] > 0)
    h1_mat = bool(h1_holds and pt["H1"] >= MATERIAL - 1e-12)
    h2_holds = bool(pt["H2"] >= H2_MIN - 1e-12 and h2["ci95"][0] is not None and h2["ci95"][0] > 0)
    h3_holds = bool(pt["H3"] > 0 and h3["ci95"][0] is not None and h3["ci95"][0] > 0)
    def one_sided(h, thr):  # noqa: E306   secondary reading only (5th percentile); never the registered verdict
        lo = tbs[h]["one_sided_lower95_p5"]
        return bool(pt[h] >= thr and lo is not None and lo > 0)
    sec = {"H1": one_sided("H1", EPS), "H2": one_sided("H2", H2_MIN - 1e-12), "H3": one_sided("H3", EPS)}
    res["hypotheses"] = {
        "H1": {"statement": "N = 50: wrong(G-judge) - wrong(G-hidden) > 0 over non-tie pairs, task-bootstrap 95% CI excluding 0; material if >= 5 points",
               "G-judge": b50["G-judge"], "G-hidden": b50["G-hidden"], "difference": r6(pt["H1"]), "ci95": h1["ci95"], "one_sided_lower95_p5": h1["one_sided_lower95_p5"], "holds_under_one_sided_p5_reading": sec["H1"],
               "holds": h1_holds, "material": h1_mat,
               "decision": ("H1 holds and is material: the pitch may say a frontier AI judge picked the worse agent more often than a hidden-test bake-off of the same size, with the two rates" if h1_mat else
                            "H1 holds but is under 5 points: report the excess as small; no pitch claim beyond the numbers" if h1_holds else
                            "H1 fails: an AI judge ranked these systems about as well as hidden tests; no pitch may claim AI judges cannot rank agents")},
        "H2": {"statement": "N = 50: wrong(G-receipt) - wrong(G-judge) >= 10 points, task-bootstrap 95% CI excluding 0",
               "G-receipt": b50["G-receipt"], "G-judge": b50["G-judge"], "difference": r6(pt["H2"]), "ci95": h2["ci95"], "one_sided_lower95_p5": h2["one_sided_lower95_p5"], "holds_under_one_sided_p5_reading": sec["H2"], "holds": h2_holds,
               "decision": "the judge ranked better than receipts" if h2_holds else "H2 fails: the judge ranked no better than receipts"},
        "H3": {"statement": "[wrong(G-hidden,25) - wrong(G-hidden,50)] - [wrong(G-judge,25) - wrong(G-judge,50)] > 0, task-bootstrap 95% CI excluding 0",
               "G-hidden_25": b25["G-hidden"], "G-hidden_50": b50["G-hidden"], "G-judge_25": b25["G-judge"], "G-judge_50": b50["G-judge"],
               "difference": r6(pt["H3"]), "ci95": h3["ci95"], "one_sided_lower95_p5": h3["one_sided_lower95_p5"], "holds_under_one_sided_p5_reading": sec["H3"], "holds": h3_holds},
    }
    if dropped:
        tav = H[:, B["a"]].mean(axis=1); tda = tav[PI] - tav[PJ]; nta = tie_mask(tda)
        sh_a = wrong_shares(sim[50]["win"], tda)
        res["hypotheses"]["H1"]["sensitivity_truth_on_available_tasks_only"] = r6(rate(sh_a, nta)[GJ] - rate(sh_a, nta)[GH])
    ev(f"H1 holds={h1_holds} material={h1_mat} | H2 holds={h2_holds} | H3 holds={h3_holds}")

    # ---- item 2: same-model contrasts ----
    si = {s: i for i, s in enumerate(SYSTEMS)}
    prng = np.random.default_rng(ss[3])
    prio = prng.random((REPS, len(EFFORT)))
    def pair_contrast(a, b_):  # noqa: E306
        i, j = si[a], si[b_]
        flip = i > j
        p = PIDX[(min(i, j), max(i, j))]
        gap = truth[i] - truth[j]
        tie = abs(gap) < TIE - EPS
        out = {"systems": [a, b_], "truth": [r6(truth[i]), r6(truth[j])], "truth_gap_points": r6(100 * gap),
               "status": "tie" if tie else "non-tie", "higher_truth": None if tie else (a if gap > 0 else b_)}
        for gi, g in enumerate(GRADERS):
            sa = sim[50]["win"][gi][:, p].mean()
            sa = 1 - sa if flip else sa
            modal = a if sa > 0.5 else b_ if sa < 0.5 else "split"
            out[g] = {"pick_share": {a: r6(sa), b_: r6(1 - sa)}, "modal_pick": modal,
                      "modal_pick_right": ("tie" if tie else (None if modal == "split" else modal == out["higher_truth"]))}
        return out
    def multi_contrast(names):  # noqa: E306
        ix = [si[n] for n in names]
        sc = sim[50]["sums"][:, :, ix]                          # (G, R, 4)
        mx = sc.max(axis=2, keepdims=True)
        cand = sc >= mx - EPS
        pick = np.argmax(np.where(cand, prio[None], -1.0), axis=2)
        tr = truth[ix]; order = np.argsort(-tr)
        tie = (tr[order[0]] - tr[order[1]]) < TIE - EPS
        best = names[int(order[0])]
        out = {"systems": names, "truth": [r6(x) for x in tr], "top_two_gap_points": r6(100 * (tr[order[0]] - tr[order[1]])),
               "status": "tie" if tie else "non-tie", "highest_truth": None if tie else best}
        for gi, g in enumerate(GRADERS):
            shr = [float((pick[gi] == q).mean()) for q in range(len(names))]
            m = int(np.argmax(shr)); modal = names[m] if sorted(shr)[-1] > sorted(shr)[-2] else "split"
            out[g] = {"pick_share": dict(zip(names, map(r6, shr))), "modal_pick": modal,
                      "modal_pick_right": ("tie" if tie else (None if modal == "split" else modal == best))}
        return out
    res["same_model_contrasts_N50"] = {
        "registered_five": [{"name": c["name"], **(multi_contrast(c["systems"]) if len(c["systems"]) > 2 else pair_contrast(*c["systems"]))}
                            for c in CONTRASTS],
        "effort_sweep_pairs": [pair_contrast(a, b_) for a, b_ in itertools.combinations(EFFORT, 2)]}
    ev("contrasts done")

    # ---- item 3: calibration ----
    p_av, res_av = Sc[GJ], Sc[GH]
    mp = p_av.mean(axis=1); gap = mp - truth
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        rho = spearmanr(mp, truth); rg = spearmanr(gap, truth); lr = linregress(truth, gap); lr_p = linregress(truth, mp)
    trend_ok = bool(np.isfinite(rg[0]) and np.isfinite(rg[1]) and rg[1] < 0.05)
    res["calibration"] = {"per_system": {s: {"mean_p": r6(mp[i]), "truth": r6(truth[i]), "mean_p_minus_truth": r6(gap[i]),
                                             "bakeoff_resolve": r6(res_av[i].mean()), "mean_p_minus_bakeoff_resolve": r6(mp[i] - res_av[i].mean())}
                                         for i, s in enumerate(SYSTEMS)},
                          "spearman_mean_p_vs_truth": r6(rho[0]), "spearman_p_value": r6(rho[1]),
                          "gap_vs_truth": {"spearman": r6(rg[0]), "spearman_p_value": r6(rg[1]),
                                           "ols_slope_gap_on_truth": r6(lr.slope), "ols_p_value_gap_slope_vs_0": r6(lr.pvalue),
                                           "ols_slope_mean_p_on_truth": r6(lr_p.slope),
                                           "ols_slope_mean_p_on_truth_note": "above 1 = the gap grows with truth; equals 1 + ols_slope_gap_on_truth; its test against 1 is ols_p_value_gap_slope_vs_0",
                                           "label_rule": "grows / shrinks only if the two-sided Spearman p-value of (mean p - truth) vs truth is < 0.05; otherwise 'no clear trend'",
                                           "label": ("undefined (constant input)" if not np.isfinite(rg[0]) else
                                                     ("grows with truth" if rg[0] > 0 else "shrinks with truth") if trend_ok else "no clear trend"),
                                           "caveat": "truth enters both sides; error in truth biases this correlation negative"},
                          "mean_gap_all_systems": r6(gap.mean())}
    if dropped:
        tav = H[:, B["a"]].mean(axis=1)
        res["calibration"]["sensitivity_truth_on_available_tasks_only"] = {s: r6(mp[i] - tav[i]) for i, s in enumerate(SYSTEMS)}

    # ---- item 4: within-task AUC ----
    conc, npair, per_task = 0.0, 0, []
    for t in range(Ta):
        y, s_ = res_av[:, t], p_av[:, t]
        pos, neg = s_[y == 1], s_[y == 0]
        if len(pos) and len(neg):
            c_ = (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
            conc += c_; npair += len(pos) * len(neg); per_task.append(c_ / (len(pos) * len(neg)))
    from sklearn.metrics import roc_auc_score
    yall, pall = res_av.ravel(), p_av.ravel()
    auc_all = roc_auc_score(yall, pall) if 0 < yall.sum() < len(yall) else np.nan
    res["auc"] = {"within_task_pooled": r6(conc / npair) if npair else None, "within_task_mean_over_tasks": r6(np.mean(per_task)) if per_task else None,
                  "n_tasks_with_both_outcomes": len(per_task), "n_within_task_pairs": int(npair), "overall_auc": r6(auc_all),
                  "D5_reference": D5_AUC, "within_task_pooled_minus_D5": r6(conc / npair - D5_AUC) if npair else None}

    # ---- item 5: reviewer family ----
    fam = os.environ.get("REVIEWER_FAMILY", "").strip().lower()
    if not fam:
        res["reviewer_family"] = {"skipped": "REVIEWER_FAMILY is not set"}
    else:
        model = {v["config"]: str(v["model"]).lower() for v in key.values()}
        fm = np.array([model[s].startswith(fam) for s in SYSTEMS])
        keep = ~fm[PI] & ~fm[PJ]
        detail = {"note": "D9 item 5 detail. Kept outside the repository: together with the per-system tables in "
                          "results/judge_ranking.json these numbers could identify the family. Never names the prefix or systems.",
                  "dry_run": dry_mode, "utc": now_utc(),
                  "n_family_systems": int(fm.sum()), "n_other_systems": int((~fm).sum())}
        pub = {"note": "whole points only, no counts (detail kept outside the repository); holds/material use unrounded values"}
        def pts(x):  # noqa: E306
            return None if x is None or not np.isfinite(x) else int(round(100 * float(x)))
        m = nt & keep
        if m.any():
            pt_f = rate(shares[50], m); bsf = boot_stats(keep)["H1"]
            d_ = pt_f[GJ] - pt_f[GH]; cf = ci(bsf)
            hold_f = bool(d_ > 0 and cf[0] is not None and cf[0] > 0)
            mat_f = bool(hold_f and d_ >= MATERIAL - 1e-12)
            detail["H1_without_family"] = {"n_non_tie_pairs": int(m.sum()), "G-judge": r6(pt_f[GJ]), "G-hidden": r6(pt_f[GH]),
                                           "difference": r6(d_), "ci95": cf, "one_sided_lower95_p5": p5(bsf),
                                           "holds": hold_f, "material": mat_f}
            pub["H1_without_family"] = {"holds": hold_f, "material": mat_f, "difference_points": pts(d_),
                                        "ci95_points": [pts(cf[0]), pts(cf[1])]}
        else:
            detail["H1_without_family"] = pub["H1_without_family"] = {"skipped": "no non-tie pair without family systems"}
        if fm.any() and (~fm).any():
            detail["calibration_gap_family_mean"] = r6(gap[fm].mean()); detail["calibration_gap_others_mean"] = r6(gap[~fm].mean())
            detail["family_minus_others"] = r6(gap[fm].mean() - gap[~fm].mean())
            pub["calibration_gap_family_minus_others_points"] = pts(gap[fm].mean() - gap[~fm].mean())
        side = SCRATCH if dry_mode else os.path.dirname(os.path.abspath(KEY))
        assert not os.path.abspath(side).startswith(ROOT + os.sep), "family detail must stay outside the repository"
        os.makedirs(side, exist_ok=True)
        fam_file = os.path.join(side, f"D9_reviewer_family_detail{'_dry_' + dry_mode if dry_mode else ''}.json")
        json.dump(detail, open(fam_file, "w"), indent=1)
        pub["detail_written_outside_repository"] = True
        res["reviewer_family"] = pub
    ev("calibration, AUC, reviewer family done")

    # ---- item 6: outcome-anchored judge ----
    orng = np.random.default_rng(ss[2])
    M50, coin50 = sim[50]["M"], sim[50]["coin"]
    u = orng.random((REPS, Ta)); u[M50 == 0] = np.inf
    sel = np.argsort(u, axis=1)[:, :OUTCOME_K]
    M10 = np.zeros_like(M50); M10[np.arange(REPS)[:, None], sel] = 1.0
    assert (M10 <= M50).all() and (M10.sum(1) == OUTCOME_K).all()
    s_out = M10 @ res_av.T
    s_ppi = (M50 @ p_av.T) / 50 + (M10 @ (res_av - p_av).T) / OUTCOME_K
    w_oa = winners(np.stack([s_out, s_ppi]), coin50)
    sh_oa = wrong_shares(w_oa, td)
    ro = rate(sh_oa, nt)
    res["outcome_anchored_N50"] = {"outcomes_on_10_alone": r6(ro[0]), "prediction_powered": r6(ro[1]),
                                   "G-judge_50": b50["G-judge"], "G-hidden_50": b50["G-hidden"],
                                   "ppi_minus_outcomes_alone": r6(ro[1] - ro[0]),
                                   "ppi_winners_identical_to_hidden": bool(np.array_equal(w_oa[1], sim[50]["win"][GH]))}

    # ---- item 7: report presence ----
    nr = no_report_cases(key)
    has = np.vectorize(lambda c: not nr[c])(B["case"][:, B["a"]])
    pres = {}
    for lab, yv in (("resolved", 1), ("failed", 0)):
        for hl, hv in (("with_report", True), ("without_report", False)):
            m = (res_av == yv) & (has == hv)
            pres[f"{lab}_{hl}"] = {"n": int(m.sum()), "mean_p": r6(p_av[m].mean()) if m.any() else None}
    pres["n_cases_without_report_all_tasks"] = int(sum(nr.values()))
    pres["definition"] = "primary: the case file shows '(No final report.)' (empty final message), i.e. what the reviewer saw"
    rep200 = d14.set_index("trajectory_id").report.reindex(B["tid"][:, B["a"]].ravel()).values.reshape(len(SYSTEMS), Ta).astype(bool)
    e13 = {"definition": "secondary, comparable with E13: analyze.load().report (final message of at least 200 characters)"}
    for lab, yv in (("resolved", 1), ("failed", 0)):
        for hl, hv in (("with_report", True), ("without_report", False)):
            m = (res_av == yv) & (rep200 == hv)
            e13[f"{lab}_{hl}"] = {"n": int(m.sum()), "mean_p": r6(p_av[m].mean()) if m.any() else None}
    pres["by_analyze_report_200_chars"] = e13
    res["report_presence"] = pres

    # ---- item 8: leakage ----
    lrng = np.random.default_rng(ss[4])
    dsh = d14.sort_values("trajectory_id").copy()
    dsh["resolved"] = dsh.groupby("instance_id").resolved.transform(lambda s: s.values[lrng.permutation(len(s))]).values
    assert (dsh.groupby("instance_id").resolved.sum() == d14.groupby("instance_id").resolved.sum()).all()
    Bs = build(dsh, key, pmap, tasks, avail)
    sim_s = main_sim(Bs["Sc"], Ta)
    lk = {"share_runs_resolved_changed": r6((dsh.set_index("trajectory_id").resolved != d14.set_index("trajectory_id").resolved.reindex(dsh.trajectory_id)).mean())}
    ok = True
    for N in NS:
        if sim[N] is None:
            continue
        row = {}
        for gi, g in enumerate(GRADERS):
            same = bool(np.array_equal(sim[N]["win"][gi], sim_s[N]["win"][gi]))
            row[g] = {"winners_identical": same, "share_winners_changed": r6((sim[N]["win"][gi] != sim_s[N]["win"][gi]).mean())}
            if g in ("G-judge", "G-receipt", "G-claim"):
                ok &= same
        lk[f"N={N}"] = row
    lk["passed"] = bool(ok)
    res["leakage_check"] = lk
    ev(f"outcome-anchored, report presence, leakage (passed={ok}) done")

    # ---- dry-run checks ----
    if dry_mode:
        chk = {}
        if dry_mode == "perfect":
            chk["main_identical_every_N"] = all(res["bake_off"][f"N={N}"].get("judge_winners_identical_to_hidden", True) for N in NS)
            chk["bootstrap_identical_every_replicate"] = bool(ident.all())
            chk["ppi_identical_to_hidden"] = res["outcome_anchored_N50"]["ppi_winners_identical_to_hidden"]
            chk["H1_point_zero_and_all_boot_zero"] = bool(pt["H1"] == 0 and np.all(bs["H1"][np.isfinite(bs["H1"])] == 0))
        if dry_mode == "constant":
            chk["judge_share_exactly_0.5_every_non_tie_pair_every_N"] = all(bool(np.all(shares[N][GJ][nt] == 0.5)) for N in shares)
            chk["bootstrap_judge_share_exactly_0.5"] = bool(all(np.all(W[b, :, GJ][:, NT[b]] == 0.5) for b in range(B_TASK)))
        res["dry_run_checks"] = chk
        ev(f"dry-run checks: {chk}")

    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1)}
    with open(outf, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    log("wrote", outf)
    return res


# --------------------------------------------------------------------------------------------------------- dry run
def write_fake_reviews(mode):
    key = json.load(open(KEY))
    bt = json.load(open(BATCHES))
    if mode == "perfect":
        p = {c: float(v["resolved"]) for c, v in key.items()}
    elif mode == "constant":
        p = {c: 0.5 for c in key}
    elif mode == "shuffled":
        rng = np.random.default_rng(np.random.SeedSequence(SEED).spawn(6)[5])
        p = {}
        by_task = {}
        for c in sorted(key):
            by_task.setdefault(key[c]["instance_id"], []).append(c)
        for t in sorted(by_task):
            cs = by_task[t]; y = np.array([key[c]["resolved"] for c in cs], float)[rng.permutation(len(cs))]
            p.update(dict(zip(cs, y.tolist())))
    else:
        raise ValueError(mode)
    rdir = os.path.join(SCRATCH, f"reviews_{mode}")
    os.makedirs(rdir, exist_ok=True)
    for f in glob.glob(os.path.join(rdir, "*.json")):
        os.remove(f)
    n = 0
    for b in bt["batches"]:
        for k, ids in enumerate(b["files"]):
            recs = [{"case_id": c, "p_resolved": p[c], "main_risk": "synthetic", "rationale": f"dry run ({mode})"} for c in ids]
            n += len(recs)
            json.dump(recs, open(os.path.join(rdir, f"b{b['batch']:02d}_f{k}.json"), "w"))
    assert n == len(key)
    return rdir


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--reviews", default=REVIEWS_DEFAULT)
    ap.add_argument("--dry-run", choices=["perfect", "constant", "shuffled"])
    ap.add_argument("--final", action="store_true",
                    help="after the single re-review round: apply the drop rule even if some case still lacks exactly one valid review")
    ap.add_argument("--rerun-reason", default=None, help="required to overwrite an existing results file; appended to changes_after_test")
    a = ap.parse_args()
    if a.dry_run:
        os.makedirs(SCRATCH, exist_ok=True)
        rdir = write_fake_reviews(a.dry_run)
        analyse(rdir, os.path.join(SCRATCH, f"judge_ranking_dry_{a.dry_run}.json"), dry_mode=a.dry_run)
    else:
        analyse(a.reviews, OUTF, final=a.final, rerun_reason=a.rerun_reason)
