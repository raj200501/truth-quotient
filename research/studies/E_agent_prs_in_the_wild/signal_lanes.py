"""E11. Which signals available before human review buy certified coverage inside one organisation? (pre-registered:
E11_PREREG.md, including Amendment 1).

E10 (`randomized_lanes.py`) certifies a uniformly random lane per organisation (R-ALL) from the eligible PRs that were
still reviewed. E11 randomizes inside strata defined by signals available before any human feedback, and certifies
each stratum from its own reviewed PRs (per-stratum exact bound x the organisation's E6b "all" drift guard; strata with
fewer than 50 window PRs get no lane; the budget is spent greedily from the stratum with the lowest bound, with a cap of
0.5 per stratum).
  S0  one stratum: E10's R-ALL (randomized_lanes.r_sim, imported and called unchanged)
  S1  pre-feedback lines <= 20 / 21-200 / > 200 / no pre-feedback commit row
  S2  pre-feedback file kind: docs only / tests only / config or dependency only / other / no commit row
  S3  AI-reviewer silence (E9 reviewer list and definitions, 24h window, Amendment 1: only AI activity before the PR's
      human feedback time counts): AI-silent / AI-flagged / not AI-reviewed. S3r = sensitivity without reply-only rows.
  S4  the deployment's f_fb record (E6b form, records observed under this lane) in the organisation's own terciles
      (cut points from the organisation's PRs opened in the 56 days before each checkpoint)
  S5  agent product (six)
  S6  S1 x S3 (S6r = S1 x S3r)
Stage 1 (signals, no outcome read) builds the human feedback time, the pre-feedback diff and the AI-review signals and
caches them in data/cache/E/e11_signals.parquet. Stage 2 runs S0-S6 for both periods over seeds 1-50 (E10's draws).
Run from the repo root:
  nice python research/studies/E_agent_prs_in_the_wild/signal_lanes.py --signals-only   # stage 1
  nice python research/studies/E_agent_prs_in_the_wild/signal_lanes.py [--profile N]    # stages 1 (cached) + 2
Output: results/signal_lanes.json
"""
import sys
sys.dont_write_bytecode = True
import hashlib, json, os, re, time, warnings  # noqa: E402
from datetime import datetime, timezone  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow as pa  # noqa: E402
import pyarrow.compute as pc  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
from scipy.stats import poisson  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import autonomy_controller as ac  # noqa: E402  (E6b, read-only)
import randomized_lanes as rl  # noqa: E402  (E10, read-only: R-ALL machinery, measures, aggregates)
import aireview_lanes as ar  # noqa: E402  (E9, read-only: reviewer lists, epoch(), signal code for the E9 check)
from extract import BOT_USER  # noqa: E402
from code_areas import MERGE_COMMIT  # noqa: E402  (E7's merge-commit rule)
from autonomy_controller import DAY, STEP, WINDOW, LAG, G_K, cp_vec  # noqa: E402
from track_record import A  # noqa: E402

RAW = "data/raw/aidev"
CACHE = "data/cache/E"
SIGF = os.path.join(CACHE, "e11_signals.parquet")
PAIRF = os.path.join(CACHE, "e11_pairs.parquet")
DIAGF = os.path.join(CACHE, "e11_signals_diag.json")
OUTF = os.path.join(ac.OUT, "signal_lanes.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E11_PREREG.md"
SIG_VERSION = "e11-signals-v1"
B0, PI0 = rl.B0, rl.PI0
B_DIAL = (5.0, 10.0, 25.0)
S_MAX, NMIN_WIN, CP_D, ALPHA = rl.S_MAX, rl.NMIN_WIN, rl.CP_D, rl.ALPHA
S4_LOOKBACK = 56 * DAY
SEEDS = rl.SEEDS
REVIEWED_MIN_H4, REVIEWED_MIN_REV = 0.30, 0.20
T0 = time.time(); C0 = time.process_time()
warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", message="This pattern is interpreted as a regular expression")

SIGNALS = {
    "S0": ["all"],
    "S1": ["lines<=20", "lines21-200", "lines>200", "no commit row"],
    "S2": ["docs only", "tests only", "config/deps only", "other", "no commit row"],
    "S3": ["AI-silent", "AI-flagged", "not AI-reviewed"],
    "S3r": ["AI-silent", "AI-flagged", "not AI-reviewed"],
    "S4": ["record tercile 1 (lowest)", "record tercile 2", "record tercile 3 (highest)"],
    "S5": None,       # filled with the six product names
    "S6": None,       # S1 x S3
    "S6r": None,      # S1 x S3r
}
SINGLE = ["S1", "S2", "S3", "S4", "S5"]


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


md5 = rl.md5


def r6(x):
    return None if x is None or not np.isfinite(x) else round(float(x), 6)


# ================================================================================================ stage 1: signals
DOCS_RX = r"(\.md$|\.rst$|\.txt$|\.adoc$|(^|/)docs?/)"
TESTS_RX = r"((^|/)(test|tests|__tests__|spec)/|(^|/)test_[^/]*$|(^|/)[^/]*_test\.[^/]*$|(^|/)[^/]*\.test\.[^/]*$|(^|/)[^/]*\.spec\.[^/]*$)"
CONFIG_RX = (r"(\.json$|\.yaml$|\.yml$|\.toml$|\.ini$|\.cfg$|\.lock$|(^|/)requirements[^/]*\.txt$|(^|/)package\.json$|(^|/)go\.mod$|"
             r"(^|/)go\.sum$|(^|/)cargo\.toml$|(^|/)dockerfile$|(^|/)\.github/)")
EV_CODE = {"committed": 1, "reviewed": 2, "commented": 3, "closed": 4}


def stream_frame():
    """Closed PRs in E6b/E10 stream order (created_t, closed_t, stable)."""
    E = pd.read_parquet(f"{CACHE}/e4_features.parquet", columns=["id", "agent", "user", "repo_url", "created_t", "closed_t"])
    E = E.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    return E


def human_items(E):
    """Human feedback items (E11: user_type == 'User', not extract.BOT_USER, not the PR's own account): reviews,
    review (inline) comments and issue comments. Returns per-PR first time, source and user."""
    pos = pd.Series(np.arange(len(E)), index=E.id.values)
    author = pd.Series(E.user.fillna("\0").str.lower().values, index=E.id.values)
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "pull_request_review_id", "user", "user_type", "submitted_at"])
    rv = rv[rv.pr_id.isin(pos.index)]
    cm = pd.read_parquet(f"{RAW}/pr_comments.parquet", columns=["pr_id", "user", "user_type", "created_at"])
    cm = cm[cm.pr_id.isin(pos.index)]
    pr = pd.read_parquet(f"{RAW}/pull_request.parquet", columns=["id", "number", "repo_url"])
    pr = pr[pr.id.isin(pos.index)]
    url = pd.Series(pr.id.values, index=(pr.repo_url.str.rstrip("/") + "/pulls/" + pr.number.astype(str)).values)
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["user", "user_type", "pull_request_url", "created_at", "pull_request_review_id"])
    rc["pr_id"] = url.reindex(rc.pull_request_url.values).values
    rc = rc[rc.pr_id.notna()].copy()
    rc["pr_id"] = rc.pr_id.astype(np.int64)
    parts = []
    for src, d, tcol in (("review", rv, "submitted_at"), ("comment", cm, "created_at"), ("inline", rc, "created_at")):
        u = d.user.fillna("")
        keep = (d.user_type == "User").values & ~u.str.contains(BOT_USER).values & (u.str.lower().values != author.reindex(d.pr_id.values).values)
        x = d[keep]
        parts.append(pd.DataFrame({"pr_id": x.pr_id.values, "t": ar.epoch(x[tcol]).values, "src": src, "user": x.user.values}))
    H = pd.concat(parts, ignore_index=True)
    assert H.t.notna().all(), "human feedback item without a timestamp"
    n_items = {k: int((H.src == k).sum()) for k in ("review", "comment", "inline")}
    srank = H.src.map({"review": 0, "comment": 1, "inline": 2})
    H = H.assign(sr=srank).sort_values(["pr_id", "t", "sr"], kind="stable")
    first = H.drop_duplicates("pr_id")
    # all reviews (any user type) per PR, for mapping untimed 'reviewed' timeline events
    rv_all = rv.assign(t=ar.epoch(rv.submitted_at).values)
    return first, n_items, rv_all


def timeline_positions(E, first, rv_all):
    """Pre-feedback status of every 'committed' timeline event (Amendment 1: by the timeline's event order).
    'committed' and 'reviewed' events carry no timestamp. 'reviewed' events get the submitted_at of the k-th review of
    the PR (all reviewers, ordered by submitted_at) where the PR's counts of 'reviewed' events and review rows agree.
    The human feedback position is the first timeline event at or after the human feedback time T (timestamped events
    by their own time, mapped 'reviewed' events by the mapped time). Where counts disagree and the feedback is a review
    or an inline comment, an unmapped 'reviewed' event between the last timestamped event before that position and
    the position moves it earlier (conservative). A commit is pre-feedback if its first position precedes it."""
    ids = pa.array(E.id.values)
    pf = pq.ParquetFile(f"{RAW}/pr_timeline.parquet")
    main, com, cmt = [], [], []
    off = 0
    for b in pf.iter_batches(batch_size=1_000_000, columns=["pr_id", "event", "created_at", "commit_id", "actor"]):
        nb = len(b)
        b = b.append_column("row", pa.array(np.arange(off, off + nb, dtype=np.int64)))
        off += nb
        b = b.filter(pc.is_in(b.column("pr_id"), value_set=ids))
        ev = b.column("event").to_pandas()
        code = ev.map(EV_CODE).fillna(0).astype(np.int8).values
        ca = b.column("created_at").to_pandas()
        t = np.full(len(ca), np.nan)
        m = ca.notna().values
        if m.any():
            t[m] = ar.epoch(ca[m]).values
        pid = b.column("pr_id").to_numpy(); row = b.column("row").to_numpy()
        main.append(pd.DataFrame({"pr_id": pid, "row": row, "ev": code, "t": t}))
        mc = code == 1
        com.append(pd.DataFrame({"pr_id": pid[mc], "row": row[mc], "sha": b.column("commit_id").to_pandas().values[mc]}))
        mm = code == 3
        cmt.append(pd.DataFrame({"row": row[mm], "actor": b.column("actor").to_pandas().values[mm]}))
    T = pd.concat(main, ignore_index=True).sort_values(["pr_id", "row"], kind="stable").reset_index(drop=True)
    C = pd.concat(com, ignore_index=True)
    CM = pd.concat(cmt, ignore_index=True)
    del main, com, cmt
    T["pos"] = T.groupby("pr_id").cumcount().astype(np.int32)
    diag = {"timeline_rows_closed_prs": int(len(T)), "prs_in_timeline": int(T.pr_id.nunique()),
            "committed_events": int((T.ev == 1).sum()), "committed_events_with_timestamp": int(((T.ev == 1) & T.t.notna()).sum()),
            "reviewed_events": int((T.ev == 2).sum()), "reviewed_events_with_timestamp": int(((T.ev == 2) & T.t.notna()).sum())}
    # chronology of timestamped events in file order
    ts = T[T.t.notna()]
    d = ts.groupby("pr_id").t.diff().dropna()
    diag["share_consecutive_timestamped_events_non_decreasing_in_file_order"] = r6((d >= 0).mean())
    # map 'reviewed' events to review rows
    R = T[T.ev == 2][["pr_id", "pos"]].copy()
    R["k"] = R.groupby("pr_id").cumcount()
    rvs = rv_all.sort_values(["pr_id", "t", "pull_request_review_id"], kind="stable")[["pr_id", "t"]].copy()
    rvs["k"] = rvs.groupby("pr_id").cumcount()
    nR = R.groupby("pr_id").size(); nV = rvs.groupby("pr_id").size()
    okp = nR.index[nR.reindex(nR.index).values == nV.reindex(nR.index).fillna(-1).values]
    mapped = R[R.pr_id.isin(okp)].merge(rvs.rename(columns={"t": "tm"}), on=["pr_id", "k"], how="left")
    T = T.merge(mapped[["pr_id", "pos", "tm"]], on=["pr_id", "pos"], how="left")
    diag["prs_with_reviewed_events"] = int(len(nR))
    diag["share_prs_reviewed_events_mapped_by_count"] = r6(len(okp) / max(len(nR), 1))
    T["te"] = T.t.fillna(T.tm)
    te_ok = T[T.te.notna()]
    d2 = te_ok.groupby("pr_id").te.diff().dropna()
    diag["share_consecutive_events_non_decreasing_incl_mapped_review_times"] = r6((d2 >= 0).mean())
    # human feedback time per PR (close time when none)
    hf = pd.Series(E.closed_t.values.astype(float), index=E.id.values)
    hf.loc[first.pr_id.values] = first.t.values
    src = pd.Series("none", index=E.id.values, dtype=object)
    src.loc[first.pr_id.values] = first.src.values
    hfu = pd.Series("", index=E.id.values, dtype=object)
    hfu.loc[first.pr_id.values] = first.user.fillna("").values
    T["T"] = hf.reindex(T.pr_id.values).values
    npos = T.groupby("pr_id").pos.max() + 1
    at = T[T.te >= T["T"]]
    hpos = at.groupby("pr_id").pos.min().reindex(npos.index)
    hpos = hpos.fillna(npos).astype(np.int64)
    T["hpos"] = hpos.reindex(T.pr_id.values).values
    # conservative patch for unmapped reviewed events when the feedback is a review / inline comment
    psrc = src.reindex(T.pr_id.values).values
    unm = (T.ev == 2).values & T.tm.isna().values & np.isin(psrc, ["review", "inline"])
    lastts = T[T.t.notna() & (T.pos < T.hpos)].groupby("pr_id").pos.max()
    T["p0"] = lastts.reindex(T.pr_id.values).fillna(-1).values
    cand = T[unm & (T.pos > T.p0) & (T.pos < T.hpos)].groupby("pr_id").pos.min()
    diag["prs_hf_position_moved_earlier_by_unmapped_review"] = int(len(cand))
    hpos.loc[cand.index] = np.minimum(hpos.loc[cand.index].values, cand.values)
    T["hpos"] = hpos.reindex(T.pr_id.values).values
    # identification of the event at the feedback position
    at_h = T[T.pos == T.hpos].drop_duplicates("pr_id").set_index("pr_id")
    at_h = at_h.join(CM.set_index("row"), on="row")
    s_ = src.reindex(at_h.index).values; u_ = hfu.reindex(at_h.index).fillna("").str.lower().values
    exact = np.where(s_ == "comment", (at_h.ev.values == 3) & (at_h.t.values == at_h["T"].values) & (at_h.actor.fillna("").str.lower().values == u_),
                     np.where(s_ == "none", (at_h.ev.values == 4) & (at_h.t.values == at_h["T"].values),
                              (at_h.ev.values == 2) & (at_h.te.values == at_h["T"].values)))
    exact_s = pd.Series(exact, index=at_h.index)
    diag["hf_event_identified_exactly_share_by_source"] = {
        k: r6(exact_s[pd.Series(s_, index=at_h.index) == k].mean()) for k in ("review", "comment", "inline", "none")}
    diag["prs_with_no_event_at_or_after_T"] = int((hpos.values >= npos.values).sum())
    # commits
    C = C.merge(T[["pr_id", "row", "pos", "hpos", "T"]], on=["pr_id", "row"], how="left")
    C = C.sort_values(["pr_id", "pos"], kind="stable")
    ndup = int(C.duplicated(["pr_id", "sha"]).sum())
    C = C.drop_duplicates(["pr_id", "sha"], keep="first")
    C["pre"] = C.pos < C.hpos
    # chronology check for commits: next / previous timestamped event in file order
    TS = T[["pr_id", "pos", "t"]].copy()
    TS["t_prev"] = TS.groupby("pr_id").t.ffill(); TS["t_next"] = TS.groupby("pr_id").t.bfill()
    C = C.merge(TS[["pr_id", "pos", "t_prev", "t_next"]], on=["pr_id", "pos"], how="left")
    post = ~C.pre
    diag["commits"] = {"unique_commit_events": int(len(C)), "duplicate_commit_events_dropped": ndup,
                       "share_pre_feedback": r6(C.pre.mean()),
                       "pre_feedback_unambiguous_by_bracketing_timestamps": r6((C.t_next[C.pre] <= C["T"][C.pre]).mean()),
                       "pre_feedback_resolved_by_event_order_only": r6((C.t_next[C.pre].isna() | (C.t_next[C.pre] > C["T"][C.pre])).mean()),
                       "post_feedback_whose_previous_timestamp_is_at_or_after_T": r6((C.t_prev[post] >= C["T"][post]).mean()),
                       "post_feedback_whose_next_timestamp_is_before_T_(order_not_chronological)": r6((C.t_next[post] < C["T"][post]).mean()),
                       "pre_feedback_whose_previous_timestamp_is_after_T_(order_not_chronological)": r6((C.t_prev[C.pre] > C["T"][C.pre]).mean())}
    diag["hf_source_counts"] = src.value_counts().to_dict()
    return C[["pr_id", "sha", "pos", "pre"]], hf, src, diag


def file_diffs(E, C):
    """Pre-feedback and all-commit diffs from pr_files (one row per file per commit), merge commits excluded (E7's
    rule). Each file counted once, with the line counts (additions + deletions) of its last commit in timeline order."""
    pos = pd.Series(np.arange(len(E)), index=E.id.values)
    ids = pa.array(E.id.values)
    merge_h = []
    for b in pq.ParquetFile(f"{RAW}/pr_commits.parquet").iter_batches(batch_size=200_000, columns=["sha", "pr_id", "message"]):
        hit = pc.fill_null(pc.match_substring_regex(b.column("message"), pattern=MERGE_COMMIT.pattern), False)
        s = b.filter(hit).column("sha").to_pandas()
        if len(s):
            merge_h.append(pd.util.hash_array(s.values.astype(object)))
    merge_h = np.unique(np.concatenate(merge_h))
    C = C.copy()
    C["sh"] = pd.util.hash_array(C.sha.values.astype(object))
    Ck = C[["pr_id", "sh", "pos", "pre"]]
    parts, n_rows, n_rows_closed = [], 0, 0
    for b in pq.ParquetFile(f"{RAW}/pr_files.parquet").iter_batches(batch_size=1_000_000, columns=["pr_id", "sha", "filename", "additions", "deletions"]):
        n_rows += len(b)
        b = b.filter(pc.and_(pc.is_valid(b.column("filename")), pc.is_in(b.column("pr_id"), value_set=ids)))
        n_rows_closed += len(b)
        fn = b.column("filename").to_pandas()
        inv, uf = pd.factorize(fn)
        uf = np.asarray(uf, dtype=object)
        ufs = pd.Series(uf).str.lower()
        fl_d = ufs.str.contains(DOCS_RX, regex=True).values[inv]
        fl_t = ufs.str.contains(TESTS_RX, regex=True).values[inv]
        fl_c = ufs.str.contains(CONFIG_RX, regex=True).values[inv]
        fh = pd.util.hash_array(uf)[inv]
        sha = b.column("sha").to_pandas()
        d = pd.DataFrame({"pr_id": b.column("pr_id").to_numpy(), "sh": pd.util.hash_array(sha.values.astype(object)), "fh": fh,
                          "lines": np.nan_to_num(b.column("additions").to_numpy(zero_copy_only=False))
                          + np.nan_to_num(b.column("deletions").to_numpy(zero_copy_only=False)),
                          "fd": fl_d, "ft": fl_t, "fc": fl_c})
        parts.append(d)
    F = pd.concat(parts, ignore_index=True).drop_duplicates(["pr_id", "sh", "fh"])
    del parts
    F["merge"] = np.isin(F.sh.values, merge_h)
    F = F.merge(Ck, on=["pr_id", "sh"], how="left")
    F["pos"] = F.pos.fillna(-1).astype(np.int64)
    F["pre"] = F.pre.fillna(False).astype(bool)
    F["pr"] = pos.reindex(F.pr_id.values).values
    diag = {"pr_files_rows": int(n_rows), "rows_on_closed_prs_with_filename": int(n_rows_closed), "rows_after_dedup": int(len(F)),
            "share_rows_from_merge_commits": r6(F["merge"].mean()),
            "share_rows_whose_commit_is_not_a_timeline_committed_event": r6((F.pos < 0).mean()),
            "prs_with_rows_not_in_timeline": int(F[F.pos < 0].pr.nunique())}
    n = len(E)

    def per_pr(G):
        G = G.sort_values(["pr", "fh", "pos"], kind="stable").drop_duplicates(["pr", "fh"], keep="last")
        g = G.groupby("pr")
        out = pd.DataFrame({"lines": g.lines.sum(), "files": g.size(), "d": g.fd.all(), "t": g.ft.all(), "c": g.fc.all()})
        return out.reindex(np.arange(n))

    P = per_pr(F[F.pre & ~F["merge"] & (F.pos >= 0)])
    Al = per_pr(F[~F["merge"] & (F.pos >= 0)])
    g7 = F.groupby("pr")
    e7 = pd.DataFrame({"lines": g7.lines.sum(), "files": g7.fh.nunique()}).reindex(np.arange(n))
    del F
    has = P.files.notna().values
    kind = np.full(n, 4, np.int8)
    kind[has] = 3
    kind[has & P.c.fillna(False).values.astype(bool)] = 2
    kind[has & P.t.fillna(False).values.astype(bool)] = 1
    kind[has & P.d.fillna(False).values.astype(bool)] = 0
    res = pd.DataFrame({"pre_row": has, "pre_lines": P.lines.values, "pre_files": P.files.values, "kind": kind,
                        "all_row": Al.files.notna().values, "all_lines": Al.lines.values, "all_files": Al.files.values,
                        "e7_lines": e7.lines.values, "e7_files": e7.files.values})
    return res, diag


def ai_signals(E, hf):
    """S3 per PR (codes 0 AI-silent, 1 AI-flagged, 2 not AI-reviewed) under three rules: Amendment 1 (activity within
    24h of opening AND strictly before the human feedback time), its reply-only sensitivity, and E9's plain 24h rule."""
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "pull_request_review_id", "user", "state", "submitted_at", "body"],
                         filters=[("user", "in", ar.LISTED)])
    P = E[["id", "agent", "user", "created_t", "closed_t"]].rename(columns={"id": "pr_id", "user": "author"})
    P["hf_t"] = hf.reindex(P.pr_id.values).values
    rv = rv.merge(P, on="pr_id", how="inner")
    selfrow = rv.user.str.lower() == rv.author.fillna("").str.lower()
    keep_dev = (rv.user == ar.SAME_ACCOUNT_OK[0]) & (rv.agent == ar.SAME_ACCOUNT_OK[1])
    rv = rv[~selfrow | keep_dev].copy()
    rv["t"] = ar.epoch(rv.submitted_at).astype("int64")
    rv["cr"] = rv.state == "CHANGES_REQUESTED"
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["pull_request_review_id", "in_reply_to_id", "created_at"])
    rc = rc[rc.pull_request_review_id.isin(rv.pull_request_review_id.values)].copy()
    k = rc.groupby("pull_request_review_id").agg(n=("in_reply_to_id", "size"), nrep=("in_reply_to_id", lambda s: s.notna().sum()))
    rv = rv.merge(k, left_on="pull_request_review_id", right_index=True, how="left").fillna({"n": 0, "nrep": 0})
    rv["reply_only"] = (rv.body.fillna("").str.strip() == "") & (rv.state == "COMMENTED") & (rv.n > 0) & (rv.n == rv.nrep)
    rv = rv.drop(columns=["body", "submitted_at"])
    rc = rc[rc.in_reply_to_id.isna()].copy()
    rc["t"] = ar.epoch(rc.created_at).astype("int64")
    n = len(E)
    pos = pd.Series(np.arange(n), index=E.id.values)

    def classify(rvx, cut):
        c = rc.merge(rvx[["pull_request_review_id", "pr_id", "user", "created_t", "hf_t"]], on="pull_request_review_id", how="inner")
        wr = (rvx.t >= rvx.created_t) & (rvx.t <= rvx.created_t + DAY)
        wc = (c.t >= c.created_t) & (c.t <= c.created_t + DAY)
        if cut:
            wr &= rvx.t < rvx.hf_t
            wc &= c.t < c.hf_t
        r = rvx[wr]; c = c[wc]
        g = r.groupby(["pr_id", "user"])
        X = pd.DataFrame({"cr": g.cr.any()}).join(c.groupby(["pr_id", "user"]).size().rename("n_inline")).reset_index()
        X["n_inline"] = X.n_inline.fillna(0).astype(int)
        X["raised"] = (X.n_inline > 0) | X.cr
        flag = X.groupby("pr_id").raised.any()
        code = np.full(n, 2, np.int8)
        ix = pos.reindex(flag.index.values).values
        code[ix] = np.where(flag.values, 1, 0)
        return code, X[["pr_id", "user", "raised"]]

    s3, pairs = classify(rv, True)
    s3r, _ = classify(rv[~rv.reply_only], True)
    s3_e9, _ = classify(rv, False)
    diag = {"review_rows_kept": int(len(rv)), "reply_only_rows": int(rv.reply_only.sum()),
            "reply_only_rows_by_reviewer": rv[rv.reply_only].user.value_counts().to_dict()}
    return s3, s3r, s3_e9, pairs, diag


def stage1():
    log("stage 1: signals (no outcome label is read)")
    t0 = now_utc()
    E = stream_frame()
    first, n_items, rv_all = human_items(E)
    log("human feedback items", n_items)
    C, hf, src, dtl = timeline_positions(E, first, rv_all)
    log("timeline done", {k: v for k, v in dtl.items() if not isinstance(v, dict)})
    FD, dfd = file_diffs(E, C)
    log("file diffs done", dfd)
    s3, s3r, s3_e9, pairs, dai = ai_signals(E, hf)
    # E9 check: without the feedback cut, the classification must equal E9's own signal code (24h window)
    rv9, pairs9, _ = ar.build_signals(ar.load_prs())
    D9 = ar.pr_level(pairs9["24h"])
    pos = pd.Series(np.arange(len(E)), index=E.id.values)
    e9 = np.full(len(E), 2, np.int8)
    e9[pos.reindex(D9.index.values).values] = np.where(D9.ai_silent.values, 0, 1)
    dai["check_plain_24h_equals_E9_pr_level"] = {"prs_compared": int(len(E)), "mismatches": int((e9 != s3_e9).sum())}
    assert (e9 == s3_e9).all(), "S3 without the feedback cut does not reproduce E9"
    sig = pd.DataFrame({"id": E.id.values, "hf_t": hf.reindex(E.id.values).values, "hf_src": src.reindex(E.id.values).values,
                        "s3": s3, "s3r": s3r, "s3_e9": s3_e9})
    sig = pd.concat([sig, FD], axis=1)
    sig.to_parquet(SIGF, index=False)
    pairs.to_parquet(PAIRF, index=False)
    diag = {"version": SIG_VERSION, "built_at_start": t0, "built_at_end": now_utc(), "human_feedback_items": n_items,
            "timeline": dtl, "files": dfd, "ai_review": dai}
    json.dump(diag, open(DIAGF, "w"), indent=1, default=str)
    log("stage 1 written", SIGF)
    return sig, diag


# ================================================================================================ stage 2: lanes
def alloc(t, D, lab, inlane, sw, K, b, pi, keep):
    """Per-organisation, per-stratum lane shares at checkpoint t (R-ALL per stratum, greedy from the lowest bound).
    sw: stratum of each PR in the window slice [t-70d, t-14d). Mirrors randomized_lanes.r_sim exactly for K = 1."""
    cr, cl, og, no = D["created"], D["closed"], D["og"], D["no"]
    fail, f7 = lab["fail"], lab["f7"]
    elig = D["elig_prob"]
    ss = lambda x: int(np.searchsorted(cr, x, side="left"))  # noqa: E731
    w0, w1 = ss(t - LAG - WINDOW), ss(t - LAG)
    Wc = cl[w0:w1] < t; ogw = og[w0:w1]; el = elig[w0:w1]; L = inlane[w0:w1]; F = fail[w0:w1]; F7 = f7[w0:w1]
    allw = np.bincount(ogw[Wc], minlength=no).astype(float)
    ctrl = Wc & el & ~L
    r0, r1 = ss(t - 21 * DAY), ss(t - 7 * DAY)
    rec = ~inlane[r0:r1]
    n_rec = np.bincount(og[r0:r1][rec], minlength=no).astype(float)
    x_rec = np.bincount(og[r0:r1][rec & f7[r0:r1]], minlength=no).astype(float)
    win = Wc & ~L
    n_win = np.bincount(ogw[win], minlength=no).astype(float)
    x_win = np.bincount(ogw[win & F7], minlength=no).astype(float)
    p_win = np.divide(x_win, n_win, out=np.zeros(no), where=n_win > 0)
    R = np.maximum(1.0, (x_rec + G_K) / (n_rec * p_win + G_K))
    key = ogw * K + sw
    n_g = np.bincount(key[ctrl], minlength=no * K).reshape(no, K).astype(float)
    x_g = np.bincount(key[ctrl & F], minlength=no * K).reshape(no, K).astype(float)
    e_num = np.bincount(key[Wc & el], minlength=no * K).reshape(no, K).astype(float)
    e_g = np.divide(e_num, allw[:, None], out=np.zeros((no, K)), where=allw[:, None] > 0)
    ok = n_g >= NMIN_WIN
    U = np.full((no, K), np.nan)
    if ok.any():
        U[ok] = cp_vec(x_g[ok], n_g[ok], CP_D)
    den = (1 - pi) * U * R[:, None] * e_g
    order = np.argsort(np.where(ok, U, np.inf), axis=1, kind="stable")
    left = np.full(no, b)
    s = np.zeros((no, K))
    ar_ = np.arange(no)
    for j in range(K):
        k = order[:, j]
        d = den[ar_, k]; okd = ok[ar_, k] & (d > 0)
        sk = np.zeros(no)
        sk[okd] = np.minimum(S_MAX, left[okd] / d[okd])
        left = np.where(okd, np.maximum(0.0, left - sk * np.where(okd, d, 0.0)), left)
        s[ar_, k] = sk
    rec_tl = {"t": t, "R": R, "n": n_g, "x": x_g, "U": U, "e": e_g, "s": s} if keep else None
    return s, rec_tl


def strat_sim(D, lab, start, end, B, pi, v, strat, K, keep_tl=False):
    """Stratified randomized lane with fixed per-PR strata (S1, S2, S3, S5, S6)."""
    cr, og = D["created"], D["og"]
    elig = D["elig_prob"]
    inlane = np.zeros(len(cr), bool)
    b = B / 1000.0
    tl = []
    for t in range(int(start), int(end), STEP):
        p0, p1 = int(np.searchsorted(cr, t)), int(np.searchsorted(cr, min(t + STEP, end)))
        w0, w1 = int(np.searchsorted(cr, t - LAG - WINDOW)), int(np.searchsorted(cr, t - LAG))
        s, rec = alloc(t, D, lab, inlane, strat[w0:w1], K, b, pi, keep_tl)
        inlane[p0:p1] |= elig[p0:p1] & (v[p0:p1] < s[og[p0:p1], strat[p0:p1]])
        if keep_tl:
            tl.append(rec)
    return inlane, tl


def tercile_cuts(cr, og, risk, no, t):
    """Per organisation: 1/3 and 2/3 quantiles (numpy 'linear') of the f_fb record at open of its PRs opened in
    [t-56d, t). Organisations without such PRs get +inf cuts (every PR in tercile 1)."""
    a, b = int(np.searchsorted(cr, t - S4_LOOKBACK)), int(np.searchsorted(cr, t))
    o, r = og[a:b], risk[a:b]
    c1 = np.full(no, np.inf); c2 = np.full(no, np.inf)
    if b > a:
        srt = np.lexsort((r, o)); o, r = o[srt], r[srt]
        cnt = np.bincount(o, minlength=no); st = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        has = np.flatnonzero(cnt > 0)
        for q, cc in ((1 / 3, c1), (2 / 3, c2)):
            h = (cnt[has] - 1) * q
            lo = np.floor(h).astype(np.int64); hi = np.minimum(lo + 1, cnt[has] - 1)
            fr = h - lo
            vlo, vhi = r[st[has] + lo], r[st[has] + hi]
            cc[has] = vlo + fr * (vhi - vlo)
    return c1, c2


def s4_sim(D, S, lab, start, end, B, pi, v, u, keep_tl=False, single=False):
    """S4: strata = terciles of the deployment's f_fb record at open (E6b form: (failures + A g) / (feedback + A); g =
    the label's pre-start rate; records hold each deployment's PRs closed before the PR opened, reviewed PRs at weight
    1, audited lane PRs at weight 1/pi, unaudited lane PRs not at all). Event order as E6 (checkpoint, opens, closes).
    single=True puts every PR in one stratum (check against r_sim)."""
    cr, og, no = D["created"], D["og"], D["no"]
    n = len(cr)
    created_l, dep_l, og_l = S["created_l"], S["dep_l"], D["og_l"]
    elig_l = D["elig_l"]
    fail_l, fb_l = lab["fail_l"], lab["fb_l"]
    pre = cr < start
    Ag = A * (lab["failf"][pre].sum() / lab["fbf"][pre].sum())
    obs_fb, obs_f = [0.0] * S["nk"], [0.0] * S["nk"]
    risk = np.full(n, np.nan); strat = np.full(n, -1, np.int8)
    inlane = np.zeros(n, bool); aud = np.zeros(n, bool)
    wgt_l = [1.0] * n
    v_l, u_l = v.tolist(), u.tolist()
    b = B / 1000.0
    K = 1 if single else 3
    s_l = c1_l = c2_l = None
    tl = []
    ev_t, ev_k, ev_i = ac.events(S, start, end)
    for t, k, i in zip(ev_t, ev_k, ev_i):
        if k == 0:
            kk = dep_l[i]
            r = (obs_f[kk] + Ag) / (obs_fb[kk] + A)
            risk[i] = r
            if s_l is not None and created_l[i] >= start:
                o = og_l[i]
                kx = 0 if single else int(r > c1_l[o]) + int(r > c2_l[o])   # int(): numpy bools would add as logical or
                strat[i] = kx
                if elig_l[i] and v_l[i] < s_l[o][kx]:
                    inlane[i] = True
                    if u_l[i] < pi:
                        aud[i] = True; wgt_l[i] = 1.0 / pi
                    else:
                        wgt_l[i] = 0.0
        elif k == 1:
            w = wgt_l[i]
            if w:
                kk = dep_l[i]
                obs_fb[kk] += w * fb_l[i]; obs_f[kk] += w * fail_l[i]
        else:
            if single:
                c1 = c2 = np.full(no, np.inf)
            else:
                c1, c2 = tercile_cuts(cr, og, risk, no, t)
            w0, w1 = int(np.searchsorted(cr, t - LAG - WINDOW)), int(np.searchsorted(cr, t - LAG))
            rw, ow = risk[w0:w1], og[w0:w1]
            sw = np.zeros(w1 - w0, np.int64) if single else (rw > c1[ow]).astype(np.int64) + (rw > c2[ow]).astype(np.int64)
            strat[w0:w1] = np.where(cr[w0:w1] < start, sw, strat[w0:w1])   # pre-start PRs: stratum by the cuts in force
            s, rec = alloc(t, D, lab, inlane, sw, K, b, pi, keep_tl)
            s_l = s.tolist(); c1_l = c1.tolist(); c2_l = c2.tolist()
            if keep_tl:
                rec["c1"], rec["c2"] = c1, c2
                tl.append(rec)
    return inlane, aud, strat, tl


def strat_counts(D, lab, ev, lane, aud, strat, K):
    """Per-organisation counts (randomized_lanes.counts form) and per-stratum counts over the period."""
    a, b_ = ev
    og = D["og"][a:b_]; no = D["no"]
    L = lane[a:b_]; Au = aud[a:b_] & L; F = lab["fail"][a:b_]
    c = {"lane": np.bincount(og[L], minlength=no), "aud": np.bincount(og[Au], minlength=no),
         "esc": np.bincount(og[L & ~Au & F], minlength=no), "lfail": np.bincount(og[L & F], minlength=no)}
    st = strat[a:b_].astype(np.int64)
    key = og * K + st
    E_ = L & ~Au & F
    ks = {"lane": np.bincount(key[L], minlength=no * K).reshape(no, K), "esc": np.bincount(key[E_], minlength=no * K).reshape(no, K)}
    return c, ks


def main():
    prof = int(sys.argv[sys.argv.index("--profile") + 1]) if "--profile" in sys.argv else None
    plog = {"before_this_run": [
        "2026-12-10 ~00:10-00:19 UTC (previous build attempt, interrupted by a container restart at ~00:19 UTC): read the "
        "pre-registration and the modules, ran label-free scratch probes of pr_timeline (its own log: 'committed' and "
        "'reviewed' events never carry a timestamp; 'reviewed' event counts equal review-row counts for ~78% of PRs), and "
        "left an unfinished signal_lanes.py (~1,000 lines). It computed no outcome and wrote no result.",
        "2026-12-10 00:20-00:24 UTC (this build): read E11_PREREG.md with Amendment 1, E10_PREREG.md, audits/E9_verify.md, "
        "randomized_lanes.py (it existed, so R-ALL is imported from it), aireview_lanes.py, code_areas.py, extract.py, "
        "clean_label.py, autonomy_controller.py and the unfinished draft; checked the draft line by line against the "
        "pre-registration and kept it (see implementation_choices). Label-free probes: timeline event types and timestamp "
        "presence; no null timestamps in reviews, comments or inline comments; PR URLs unique; e4_features.user equals "
        "pull_request.user for every PR.",
        "2026-12-10 00:24:36-00:25:44 UTC: stage 1 (signals) built data/cache/E/e11_signals.parquet, e11_pairs.parquet and "
        "e11_signals_diag.json. No outcome label is read in stage 1. S3 without the feedback cut reproduces E9's PR-level "
        "classification for all 332,406 PRs (0 mismatches).",
        "2026-12-10 00:26 UTC: scratch check (scratchpad e11_naive_check.py): a naive per-organisation loop gave lanes "
        "identical to strat_sim for S1, S5 and S6 on github, microsoft, openclaw, Automattic and PrefectHQ in both periods, "
        "on seed 999 (not an E11 draw). Only lane sizes were printed. tercile_cuts equals numpy quantiles on synthetic data.",
        "2026-12-10 00:26:38 UTC: first profile run (--profile 2) crashed in s4_sim before any S4 result: the tercile index "
        "was a numpy bool sum (True + True = True, so tercile 3 would have been read as tercile 2). Fixed with int(). "
        "00:26:50 UTC: profile run (--profile 2, seeds 1-2) printed timings, data set sizes, label-free signal diagnostics "
        "and the integrity checks (S0 lane sizes on seed 1). No aggregate, coverage of S1-S6 or hypothesis was printed. "
        "The profile exit was moved before the best-signal choice for this reason (the draft printed dev coverage there)."],
        "started_at": now_utc()}
    seeds = SEEDS[:prof] if prof else SEEDS
    if ("--rebuild-signals" in sys.argv or not os.path.exists(SIGF) or not os.path.exists(DIAGF)
            or json.load(open(DIAGF)).get("version") != SIG_VERSION):
        sig, sdiag = stage1()
    else:
        sig = pd.read_parquet(SIGF); sdiag = json.load(open(DIAGF))
        log("stage 1 cache read", SIGF)
    plog["signals_stage"] = {"built_at_start": sdiag["built_at_start"], "built_at_end": sdiag["built_at_end"]}
    if "--signals-only" in sys.argv:
        return

    res = {"study": "E11", "prereg": PREREG, "prereg_md5": md5(PREREG), "module": "signal_lanes.py",
           "module_md5": {f: md5(os.path.join(HERE, f)) for f in ("signal_lanes.py", "randomized_lanes.py", "org_controller.py", "autonomy_controller.py",
                                                                    "aireview_lanes.py", "code_areas.py", "extract.py", "certified_autonomy.py")},
           "data_md5": {p: md5(p) for p in (f"{CACHE}/e4_features.parquet", f"{CACHE}/clean_labels.parquet", SIGF)},
           "status": "exploratory: both periods were analysed in earlier studies (E5, E6, E6b, E8, E10)",
           "R_ALL_source": "imported from randomized_lanes.py (E10), which existed when E11 started; S0 = randomized_lanes.r_sim(design='R-ALL') unchanged"}

    # ---- data (as randomized_lanes.main) ----
    S, labs = ac.prepare()
    X = pd.read_parquet(f"{CACHE}/e4_features.parquet", columns=["id", "repo_url", "created_t", "closed_t", "agent"])
    X = X.sort_values(["created_t", "closed_t"], kind="stable").reset_index(drop=True)
    cr, cl = S["created"], S["closed"]
    assert np.array_equal(X.created_t.values.astype(np.int64), cr) and np.array_equal(X.closed_t.values.astype(np.int64), cl)
    assert np.array_equal(sig.id.values, X.id.values), "signal cache not in stream order"
    owner = X.repo_url.str.split("/").str[-2].values
    og, onames = pd.factorize(owner)
    og = og.astype(np.int64); no = len(onames)
    rank = pd.Series(S["dep"]).groupby(S["dep"]).cumcount().values
    D = {"created": cr, "closed": cl, "og": og, "no": no, "elig_prob": rank >= rl.PROB_FIRST}
    D["og_l"] = og.tolist(); D["elig_l"] = D["elig_prob"].tolist()
    n = S["n"]
    log(f"data: {n} PRs, {no} owners")
    plog["data_loaded_at"] = now_utc()

    # ---- strata ----
    pl = sig.pre_lines.values
    s1 = np.where(~sig.pre_row.values, 3, np.where(pl <= 20, 0, np.where(pl <= 200, 1, 2))).astype(np.int64)
    s2 = sig.kind.values.astype(np.int64)
    s3 = sig.s3.values.astype(np.int64); s3r = sig.s3r.values.astype(np.int64)
    prods = sorted(X.agent.unique().tolist())
    s5 = pd.Categorical(X.agent.values, categories=prods).codes.astype(np.int64)
    SIGNALS["S5"] = prods
    SIGNALS["S6"] = [f"{a} x {b}" for a in SIGNALS["S1"] for b in SIGNALS["S3"]]
    SIGNALS["S6r"] = [f"{a} x {b}" for a in SIGNALS["S1"] for b in SIGNALS["S3r"]]
    STRATA = {"S0": np.zeros(n, np.int64), "S1": s1, "S2": s2, "S3": s3, "S3r": s3r, "S5": s5, "S6": s1 * 3 + s3, "S6r": s1 * 3 + s3r}
    KS = {k: len(v) for k, v in SIGNALS.items()}

    # ---- periods (as randomized_lanes.main) ----
    P = {}
    for pn, pp in rl.PERIODS.items():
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
        groups = {"focal": focal, "all": active, **{f"volume {nm}": ix for nm, ix in bands.items()}}
        P[pn] = {"start": st, "end": en, "ev": (a, b_), "N": N, "active": active, "focal": focal, "tab": tab, "groups": groups,
                 "edges": edges, "band_of": {int(o): nm for nm, ix in bands.items() for o in ix}}
        log(f"{pn}: {b_ - a} PRs, focal {len(focal)}, tables {len(tab)}")
    res["sets"] = {pn: {"n_prs": int(p["ev"][1] - p["ev"][0]), "focal": [str(onames[o]) for o in p["focal"]],
                        "n_focal_prs": int(p["N"][p["focal"]].sum()), "n_table_orgs": int(len(p["tab"]))} for pn, p in P.items()}

    # ---- diagnostics (signals; label-free except the fb_other consistency check) ----
    CL = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id", "fb_other"]).set_index("id").fb_other.reindex(X.id.values).values
    has_hf = sig.hf_src.values != "none"
    diag = {"stage1": sdiag, "hf_item_presence_equals_clean_labels_fb_other": r6(np.mean(has_hf == CL.astype(bool)))}
    dd = {}
    for pn, p in list(P.items()) + [("all_closed", {"ev": (0, n)})]:
        a, b_ = p["ev"]
        sl = slice(a, b_)
        pr_ = sig.pre_row.values[sl]; ar_ = sig.all_row.values[sl]
        pls = sig.pre_lines.values[sl][pr_]
        both = pr_ & ar_
        fd = sig.pre_files.values[sl] != sig.all_files.values[sl]     # pre-feedback files are a subset of all-commit files
        ld = sig.pre_lines.values[sl] != sig.all_lines.values[sl]
        e7d = sig.pre_lines.values[sl] != sig.e7_lines.values[sl]
        foc = np.isin(og[sl], p["focal"]) if "focal" in p else np.ones(b_ - a, bool)
        dd[pn] = {"n_prs": int(b_ - a), "share_with_pre_feedback_commit_row": r6(pr_.mean()),
                  "share_with_any_timeline_commit_row": r6(ar_.mean()),
                  "pre_feedback_lines_quartiles": [r6(q) for q in np.percentile(pls, [25, 50, 75])] if len(pls) else None,
                  "pre_feedback_files_median": r6(np.median(sig.pre_files.values[sl][pr_])) if pr_.any() else None,
                  "among_prs_with_both": {"n": int(both.sum()), "share_file_set_differs": r6(fd[both].mean()),
                                          "share_lines_differ": r6(ld[both].mean()), "share_either_differs": r6((fd | ld)[both].mean()),
                                          "share_lines_differ_from_E7_sum_over_all_commit_rows": r6(e7d[both].mean())},
                  "among_prs_with_any_all_commit_row": {"n": int(ar_.sum()), "share_no_pre_feedback_row": r6((~pr_[ar_]).mean()),
                                                        "share_pre_feedback_diff_differs_incl_empty": r6((~pr_ | fd | ld)[ar_].mean()),
                                                        "same_among_prs_with_a_human_feedback_item": r6((~pr_ | fd | ld)[ar_ & has_hf[sl]].mean())},
                  "share_with_human_feedback_item": r6(has_hf[sl].mean()),
                  "S3_shares_amendment1": {nm: r6((sig.s3.values[sl] == i).mean()) for i, nm in enumerate(SIGNALS["S3"])},
                  "S3r_shares": {nm: r6((sig.s3r.values[sl] == i).mean()) for i, nm in enumerate(SIGNALS["S3"])},
                  "S3_shares_plain_E9_24h_window": {nm: r6((sig.s3_e9.values[sl] == i).mean()) for i, nm in enumerate(SIGNALS["S3"])},
                  "share_AI_reviewed_under_E9_but_not_before_feedback": r6(((sig.s3_e9.values[sl] != 2) & (sig.s3.values[sl] == 2)).mean()),
                  "focal_shares": {s_: {nm: r6((STRATA[s_][sl][foc] == i).mean()) for i, nm in enumerate(SIGNALS[s_])}
                                   for s_ in ("S1", "S2", "S3", "S3r", "S5")} if "focal" in p else None}
    diag["by_period"] = dd
    res["diagnostics"] = diag
    log("diagnostics", {k: (v["share_with_pre_feedback_commit_row"], v["pre_feedback_lines_quartiles"]) for k, v in dd.items()})

    # ---- draws ----
    plog["first_simulation_at"] = now_utc()
    RUNS = {"primary": ("fail", B0)}
    store = {}      # store[pn][variant][signal] = list of per-draw (counts, stratum counts)
    PRIM = {}       # primary-draw lane, aud, strata and timeline per (pn, signal) for variant primary
    tprof = {}

    def run_one(sname, lab, pn, B, s, u, v, keep):
        p = P[pn]; st, en = p["start"], p["end"]
        t1 = time.time()
        if sname == "S0":
            lane, _ = rl.r_sim(D, lab, st, en, B, PI0, "R-ALL", v)
            aud = (u < PI0) & lane
            strat = STRATA["S0"]; tl = None
            if keep:
                lane2, tl = strat_sim(D, lab, st, en, B, PI0, v, strat, 1, keep_tl=True)
                assert np.array_equal(lane, lane2)
        elif sname == "S4":
            lane, aud, strat, tl = s4_sim(D, S, lab, st, en, B, PI0, v, u, keep_tl=keep)
        else:
            strat = STRATA[sname]
            lane, tl = strat_sim(D, lab, st, en, B, PI0, v, strat, KS[sname], keep_tl=keep)
            aud = (u < PI0) & lane
        tprof[sname] = tprof.get(sname, 0.0) + time.time() - t1
        c, ks = strat_counts(D, lab, p["ev"], lane, aud, strat, KS[sname])
        return c, ks, (lane, aud, strat, tl)

    def run_variant(vn, lb, B, signals):
        for s in seeds:
            u = np.random.default_rng(s).random(n)
            v = np.random.default_rng(rl.LANE_OFFSET + s).random(n)
            for pn in P:
                for sname in signals:
                    keep = s == seeds[0] and vn == "primary"
                    c, ks, extra = run_one(sname, labs[lb], pn, B, s, u, v, keep)
                    store.setdefault(pn, {}).setdefault(vn, {}).setdefault(sname, []).append((c, ks))
                    if keep:
                        PRIM[(pn, sname)] = extra
            if s in (seeds[0], seeds[-1]) or s % 10 == 0:
                log(f"{vn} seed {s} done; cumulative " + ", ".join(f"{k} {x:.0f}s" for k, x in tprof.items()))

    # checks on the primary draw before the runs: generalized allocation with one stratum == r_sim; s4_sim(single) == r_sim
    u1 = np.random.default_rng(1).random(n); v1 = np.random.default_rng(rl.LANE_OFFSET + 1).random(n)
    chk = {}
    for pn, p in P.items():
        lane0, _ = rl.r_sim(D, labs["fail"], p["start"], p["end"], B0, PI0, "R-ALL", v1)
        lane1, _ = strat_sim(D, labs["fail"], p["start"], p["end"], B0, PI0, v1, STRATA["S0"], 1)
        lane2, _, _, _ = s4_sim(D, S, labs["fail"], p["start"], p["end"], B0, PI0, v1, u1, single=True)
        chk[pn] = {"strat_sim_K1_equals_r_sim": bool(np.array_equal(lane0, lane1)), "s4_sim_single_equals_r_sim": bool(np.array_equal(lane0, lane2)),
                   "n_lane_seed1": int(lane0.sum())}
        assert chk[pn]["strat_sim_K1_equals_r_sim"] and chk[pn]["s4_sim_single_equals_r_sim"], chk
    res["integrity_checks"] = {"seed1_label_fail_B2.5": chk}
    log("integrity checks", chk)

    PRIMARY_SIGNALS = ["S0", "S1", "S2", "S3", "S3r", "S4", "S5", "S6", "S6r"]
    run_variant("primary", "fail", B0, PRIMARY_SIGNALS)
    plog["primary_runs_finished_at"] = now_utc()
    if prof:
        log("profile only; seconds per signal per draw (both periods):", {k: round(x / len(seeds), 2) for k, x in tprof.items()}, "nothing written")
        return

    # ---- best single signal: highest pooled focal coverage on dev (median over draws) ----
    def pooled_cov(pn, vn, sname, ix=None):
        ix = P[pn]["focal"] if ix is None else ix
        Nn = P[pn]["N"][ix].sum()
        return np.array([c["lane"][ix].sum() / Nn if Nn else np.nan for c, _ in store[pn][vn][sname]])
    dev_cov = {s_: float(np.median(pooled_cov("dev", "primary", s_))) for s_ in SINGLE}
    best = max(SINGLE, key=lambda s_: (dev_cov[s_], -SINGLE.index(s_)))
    res["best_single_signal"] = {"rule": "highest median pooled focal coverage on dev among S1-S5 (ties: lower index)", "best": best,
                                 "dev_pooled_focal_coverage_median": dev_cov,
                                 "test_pooled_focal_coverage_median_(descriptive)": {s_: float(np.median(pooled_cov("test", "primary", s_))) for s_ in SINGLE}}
    log("best single signal on dev:", best, dev_cov)
    plog["best_signal_chosen_at"] = now_utc()
    for B in B_DIAL:
        RUNS[f"B{B}"] = ("fail", B)
        run_variant(f"B{B}", "fail", B, ["S0", best])
    RUNS["fail_other"] = ("fail_other", B0)
    run_variant("fail_other", "fail_other", B0, list(dict.fromkeys(["S0", best, "S6"])))
    plog["all_runs_finished_at"] = now_utc()

    # ---- aggregates ----
    AGG, PER = {}, {}
    for pn, p in P.items():
        AGG[pn], PER[pn] = {}, {}
        for vn, (lb, B) in RUNS.items():
            AGG[pn][vn], PER[pn][vn] = {}, {}
            for sname, lst in store[pn][vn].items():
                AGG[pn][vn][sname], PER[pn][vn][sname] = {}, {}
                for gn, ix in p["groups"].items():
                    per = [rl.aggregate(c, p["N"], B, ix) for c, _ in lst]
                    if per[0] is None:
                        continue
                    PER[pn][vn][sname][gn] = per
                    AGG[pn][vn][sname][gn] = {k: rl.summarize([q[k] for q in per]) for k in per[0]}
    res["aggregates"] = {"note": "per period, variant, signal and organisation group: primary draw (seed 1), median and 5th-95th "
                                 "percentiles over 50 draws (randomized_lanes.aggregate / summarize).", "by_period": AGG}
    res["headline_focal"] = {pn: {vn: {sname: {k: AGG[pn][vn][sname]["focal"][k]["median"] for k in
                                               ("pooled_coverage", "pooled_escapes_per_1000", "median_coverage", "n_significantly_over_B", "share_significantly_over_B")}
                                       | {"pooled_coverage_primary": AGG[pn][vn][sname]["focal"]["pooled_coverage"]["primary"],
                                          "pooled_coverage_p05": AGG[pn][vn][sname]["focal"]["pooled_coverage"]["p05"],
                                          "pooled_coverage_p95": AGG[pn][vn][sname]["focal"]["pooled_coverage"]["p95"],
                                          "n_significantly_over_B_primary": AGG[pn][vn][sname]["focal"]["n_significantly_over_B"]["primary"],
                                          "n_significantly_over_B_all_orgs_median": AGG[pn][vn][sname]["all"]["n_significantly_over_B"]["median"]}
                                       for sname in AGG[pn][vn]} for vn in RUNS} for pn in P}
    res["budget_dial"] = {pn: {sname: {f"B{B}": {k: AGG[pn]["primary" if B == B0 else f"B{B}"][sname]["focal"][k]["median"]
                                                 for k in ("pooled_coverage", "pooled_escapes_per_1000", "n_significantly_over_B")}
                                       for B in (B0,) + B_DIAL} for sname in ("S0", best)} for pn in P}

    # ---- hypotheses ----
    def md(x):
        return float(np.median(x))

    def hyp(pn):
        g = PER[pn]["primary"]
        f = lambda sn, k, grp="focal": np.array([q[k] for q in g[sn][grp]], float)  # noqa: E731
        cov = {sn: f(sn, "pooled_coverage") for sn in g}
        H = {}
        gain = cov[best] / cov["S0"] - 1
        H["H1"] = {"claim": "the best of S1-S5 (chosen on dev) raises pooled focal coverage by >= 25% relative to S0 (median over draws of the per-draw relative gain)",
                   "best_signal": best, "numbers": {"S0_pooled_coverage_median": md(cov["S0"]), "best_pooled_coverage_median": md(cov[best]),
                                                    "relative_gain_median": md(gain), "relative_gain_primary": float(gain[0]),
                                                    "relative_gain_p05": float(np.percentile(gain, 5)), "relative_gain_p95": float(np.percentile(gain, 95)),
                                                    "ratio_of_medians_minus_1": md(cov[best]) / md(cov["S0"]) - 1, "draws_meeting": int((gain >= 0.25).sum()),
                                                    "relative_gain_median_by_signal": {sn: md(cov[sn] / cov["S0"] - 1) for sn in SINGLE}},
                   "met": bool(md(gain) >= 0.25), "met_primary": bool(gain[0] >= 0.25)}
        h2 = {}
        for sn in ["S1", "S2", "S3", "S4", "S5", "S6", "S3r", "S6r", "S0"]:
            sh, es, nsig = f(sn, "share_significantly_over_B"), f(sn, "pooled_escapes_per_1000"), f(sn, "n_significantly_over_B")
            h2[sn] = {"share_significantly_over_B_median": md(sh), "n_significantly_over_B_median": md(nsig), "n_primary": int(nsig[0]),
                      "pooled_escapes_per_1000_median": md(es), "pooled_escapes_primary": float(es[0]),
                      "pooled_escapes_p95": float(np.percentile(es, 95)), "met": bool(md(sh) <= 0.10 and md(es) <= B0),
                      "met_primary": bool(sh[0] <= 0.10 and es[0] <= B0)}
        H["H2"] = {"claim": "for each of S1-S6: at most 10% of focal organisations significantly over B and pooled focal escapes <= B (medians over draws)",
                   "n_focal": int(len(P[pn]["focal"])), "per_signal": h2,
                   "met": bool(all(h2[sn]["met"] for sn in ["S1", "S2", "S3", "S4", "S5", "S6"])),
                   "met_primary": bool(all(h2[sn]["met_primary"] for sn in ["S1", "S2", "S3", "S4", "S5", "S6"])),
                   "note": "S3r, S6r (sensitivity) and S0 reported for reference; they do not enter the verdict"}
        better = np.maximum(cov["S1"], cov["S3"])
        g3 = cov["S6"] / better - 1
        H["H3"] = {"claim": "S6 raises pooled focal coverage by >= 10% relative to the better of S1 and S3 (per draw; median over draws)",
                   "numbers": {"S6_median": md(cov["S6"]), "S1_median": md(cov["S1"]), "S3_median": md(cov["S3"]), "relative_gain_median": md(g3),
                               "relative_gain_primary": float(g3[0]), "draws_meeting": int((g3 >= 0.10).sum()),
                               "sensitivity_S6r_vs_better_of_S1_S3r": md(cov["S6r"] / np.maximum(cov["S1"], cov["S3r"]) - 1)},
                   "met": bool(md(g3) >= 0.10), "met_primary": bool(g3[0] >= 0.10)}
        # H4: focal organisations where listed reviewers reviewed >= 30% of PRs (Amendment-1 S3 definition, PRs in the period)
        a, b_ = P[pn]["ev"]
        Nn = P[pn]["N"]
        rev = np.bincount(og[a:b_][s3[a:b_] != 2], minlength=no) / np.maximum(Nn, 1)
        rev9 = np.bincount(og[a:b_][sig.s3_e9.values[a:b_] != 2], minlength=no) / np.maximum(Nn, 1)
        out = {}
        for nm, rr in (("amendment1_pre_feedback_definition (primary)", rev), ("plain_E9_24h_definition (sensitivity)", rev9)):
            ix = P[pn]["focal"][rr[P[pn]["focal"]] >= REVIEWED_MIN_H4]
            if len(ix) == 0:
                out[nm] = {"n_orgs": 0, "met": None}
                continue
            c3, c0 = pooled_cov(pn, "primary", "S3", ix), pooled_cov(pn, "primary", "S0", ix)
            c3r = pooled_cov(pn, "primary", "S3r", ix)
            out[nm] = {"n_orgs": int(len(ix)), "orgs": [str(onames[o]) for o in ix], "S3_pooled_coverage_median": md(c3), "S0_pooled_coverage_median": md(c0),
                       "difference_median": md(c3 - c0), "relative_gain_median": md(c3 / c0 - 1), "draws_S3_above_S0": int((c3 > c0).sum()),
                       "S3r_minus_S0_median": md(c3r - c0), "met": bool(md(c3 - c0) > 0), "met_primary": bool(c3[0] > c0[0])}
        H["H4"] = {"claim": "S3 raises pooled coverage over S0 in focal organisations where listed reviewers reviewed >= 30% of PRs (median over draws of S3 - S0)",
                   "sets": out, "met": out["amendment1_pre_feedback_definition (primary)"]["met"],
                   "met_primary": out["amendment1_pre_feedback_definition (primary)"].get("met_primary")}
        return H

    res["hypotheses"] = {"status": "exploratory; evaluated mechanically per period, median over 50 draws", **{pn: hyp(pn) for pn in P}}
    def both(k):
        m = [res["hypotheses"][pn][k]["met"] for pn in ("dev", "test")]
        return False if False in m else (None if None in m else True)
    hb = {k: both(k) for k in ("H1", "H2", "H3", "H4")}
    rd = []
    if hb["H1"] and hb["H2"]:
        rd.append("H1 and H2 hold: certified autonomy grows with the quality of the signals, and any signal can be used without trusting it.")
    if not hb["H1"]:
        rd.append("H1 fails: the available signals are too weak; certified coverage inside one organisation stays near E10's random-lane level.")
    if not hb["H2"]:
        bad = {pn: [sn for sn in ("S1", "S2", "S3", "S4", "S5", "S6") if not res["hypotheses"][pn]["H2"]["per_signal"][sn]["met"]] for pn in P}
        rd.append(f"H2 fails: smaller strata make the drift guard and the window too noisy (failing signals by period: {bad}; "
                  "organisations in significantly_over_B_primary_draw).")
    res["hypotheses"]["both_periods"] = {"rule": "a hypothesis holds if it is met on dev AND on test (medians over 50 draws); it fails if it "
                                                 "fails in either period; null if it cannot be evaluated in one period and holds in the other",
                                         "met": hb,
                                         "pre_declared_reading": " ".join(rd)}
    for pn in P:
        log(pn, {k: res["hypotheses"][pn][k]["met"] for k in ("H1", "H2", "H3", "H4")})

    # ---- stratum anatomy (focal organisations pooled) ----
    anat = {}
    Ff = labs["fail"]["fail"]
    for pn, p in P.items():
        a, b_ = p["ev"]
        foc = np.isin(og[a:b_], p["focal"])
        eli = D["elig_prob"][a:b_]
        anat[pn] = {}
        for sname in PRIMARY_SIGNALS:
            lane, aud, strat, tl = PRIM[(pn, sname)]
            K = KS[sname]
            stp = strat[a:b_].astype(np.int64)
            lane_k = np.array([[ks["lane"][p["focal"]].sum(axis=0)[k] for _, ks in store[pn]["primary"][sname]] for k in range(K)], float)
            esc_k = np.array([[ks["esc"][p["focal"]].sum(axis=0)[k] for _, ks in store[pn]["primary"][sname]] for k in range(K)], float)
            rows = []
            for k in range(K):
                m = foc & (stp == k)
                if tl:
                    nw = sum(float(c["n"][p["focal"], k].sum()) for c in tl); xw = sum(float(c["x"][p["focal"], k].sum()) for c in tl)
                    Uk = np.concatenate([c["U"][p["focal"], k] for c in tl]); sk = np.concatenate([c["s"][p["focal"], k] for c in tl])
                    open_ = np.isfinite(Uk)
                else:
                    nw = xw = None; Uk = sk = np.array([]); open_ = np.array([], bool)
                rows.append({"stratum": SIGNALS[sname][k], "n_prs": int(m.sum()), "share_of_focal_prs": r6(m.sum() / foc.sum()),
                             "share_eligible": r6(eli[m].mean()) if m.any() else None,
                             "period_fail_rate": r6(Ff[a:b_][m].mean()) if m.any() else None,
                             "window_fail_rate_pooled_over_checkpoints_primary_draw": r6(xw / nw) if nw else None,
                             "window_prs_pooled_over_checkpoints": None if nw is None else int(nw),
                             "share_org_checkpoints_open_(n>=50)": r6(open_.mean()) if len(open_) else None,
                             "median_U_when_open": r6(np.median(Uk[open_])) if open_.any() else None,
                             "mean_s_when_open": r6(sk[open_].mean()) if open_.any() else None,
                             "lane_prs_median_over_draws": r6(np.median(lane_k[k])), "lane_share_of_stratum_median": r6(np.median(lane_k[k]) / m.sum()) if m.any() else None,
                             "escapes_median_over_draws": r6(np.median(esc_k[k])), "share_of_lane_median": r6(np.median(lane_k[k] / np.maximum(lane_k.sum(axis=0), 1)))})
            anat[pn][sname] = rows
    res["stratum_anatomy"] = {"note": "focal organisations pooled; S4 strata are those of the primary draw; window rates use the "
                                      "primary-draw timeline (the reviewed eligible PRs of each stratum in each checkpoint's window)", "by_period": anat}

    # ---- value of each AI reviewer's silence (descriptive, exploratory) ----
    pairs = pd.read_parquet(PAIRF)
    pos_id = pd.Series(np.arange(n), index=X.id.values)
    pairs["ix"] = pos_id.reindex(pairs.pr_id.values).values
    rvv = {}
    for pn, p in P.items():
        a, b_ = p["ev"]
        pp_ = pairs[(pairs.ix >= a) & (pairs.ix < b_)]
        rvv[pn] = {}
        for user, d in pp_.groupby("user"):
            share = np.bincount(og[d.ix.values], minlength=no) / np.maximum(p["N"], 1)
            for setname, base in (("focal", p["focal"]), ("orgs_>=300_per_quarter_(exploratory)", p["tab"])):
                ix = base[share[base] >= REVIEWED_MIN_REV]
                if not len(ix):
                    continue
                c3, c0 = pooled_cov(pn, "primary", "S3", ix), pooled_cov(pn, "primary", "S0", ix)
                c3r = pooled_cov(pn, "primary", "S3r", ix)
                rvv[pn].setdefault(user, {})[setname] = {"n_orgs": int(len(ix)), "orgs": [str(onames[o]) for o in ix],
                                                         "S0_pooled_coverage_median": r6(md(c0)), "S3_pooled_coverage_median": r6(md(c3)),
                                                         "gain_median": r6(md(c3 - c0)), "relative_gain_median": r6(md(c3 / c0 - 1)),
                                                         "S3r_gain_median": r6(md(c3r - c0)),
                                                         "silent_share_of_its_reviewed_prs": r6(1 - d.raised.mean())}
    res["reviewer_silence_value"] = {"note": "descriptive, exploratory: organisations where the listed reviewer reviewed >= 20% of the "
                                             "organisation's PRs in the period (Amendment-1 definition: within 24h and before human feedback); "
                                             "gain = S3 minus S0 pooled coverage over those organisations (median over draws). S3 uses all "
                                             "listed reviewers jointly.", "by_period": rvv}

    # ---- per-organisation tables ----
    tables = {}
    for pn, p in P.items():
        tables[pn] = {}
        a, b_ = p["ev"]
        base_f = np.bincount(og[a:b_][Ff[a:b_]], minlength=no)
        for o in p["tab"]:
            o = int(o); nm = str(onames[o]); Nf = float(p["N"][o])
            t = {"info": {"n_prs": int(p["N"][o]), "focal": bool(o in set(p["focal"].tolist())), "volume_band": p["band_of"][o],
                          "base_fail_per_pr": base_f[o] / Nf}, "primary_draw": {}, "over_draws": {}}
            for vn, (lb, B) in RUNS.items():
                for sname, lst in store[pn][vn].items():
                    key = sname if vn == "primary" else f"{sname} {vn}"
                    c0 = {k: lst[0][0][k][o:o + 1] for k in lst[0][0]}
                    m0 = rl.measures(c0, p["N"][o:o + 1], B)
                    t["primary_draw"][key] = {"n_lane": int(c0["lane"][0]), "coverage": float(m0["coverage"][0]), "escapes": int(c0["esc"][0]),
                                              "escapes_per_1000_prs": float(m0["epk"][0]), "poisson_p": float(m0["p_pois"][0]),
                                              "significantly_over_B": bool(m0["sig"][0])}
                    cv = np.array([c["lane"][o] for c, _ in lst]) / Nf; es = np.array([c["esc"][o] for c, _ in lst])
                    ep = 1000.0 * es / Nf
                    pv = np.where(es > 0, poisson.sf(es - 1, B * Nf / 1000.0), 1.0)
                    t["over_draws"][key] = {"coverage_median": float(np.median(cv)), "coverage_p05": float(np.percentile(cv, 5)),
                                            "coverage_p95": float(np.percentile(cv, 95)), "escapes_per_1000_median": float(np.median(ep)),
                                            "escapes_per_1000_p95": float(np.percentile(ep, 95)), "share_draws_significantly_over_B": float(np.mean(pv < ALPHA))}
            tables[pn][nm] = t
    res["organisations"] = tables

    # ---- integrity: S0 vs E10's results/randomized_lanes.json ----
    e10f = os.path.join(ac.OUT, "randomized_lanes.json")
    if os.path.exists(e10f):
        E10 = json.load(open(e10f))
        mism, nchk = 0, 0
        for pn in P:
            for nm, t in tables[pn].items():
                r10 = E10["organisations"][pn].get(nm)
                if r10 is None:
                    mism += 1; continue
                a0, b0 = t["primary_draw"]["S0"], r10["primary_draw"]["R-ALL"]
                for k in ("n_lane", "escapes"):
                    nchk += 1; mism += int(a0[k] != b0[k])
                od0, od10 = t["over_draws"]["S0"], r10["over_draws"]["R-ALL"]
                for k in ("coverage_median", "coverage_p05", "coverage_p95", "escapes_per_1000_median", "escapes_per_1000_p95", "share_draws_significantly_over_B"):
                    nchk += 1; mism += int(round(od0[k], 6) != od10[k])
            for vn, vn10 in (("primary", "primary"), ("B5.0", "B5.0"), ("B10.0", "B10.0"), ("fail_other", "fail_other")):
                for gn in ("focal", "all"):
                    for k in ("pooled_coverage", "pooled_escapes_per_1000", "n_significantly_over_B"):
                        for q in ("primary", "median", "p05", "p95"):
                            nchk += 1
                            mism += int(r6(AGG[pn][vn]["S0"][gn][k][q]) != E10["aggregates"]["by_period"][pn][vn10]["R-ALL"][gn][k][q])
        res["integrity_checks"]["S0_vs_E10_randomized_lanes_json"] = {
            "file_md5": md5(e10f), "E10_module_md5_recorded": E10.get("module_md5", {}).get("randomized_lanes.py"),
            "E10_module_md5_now": md5(os.path.join(HERE, "randomized_lanes.py")), "checks": nchk, "mismatches": mism,
            "what": "per organisation (>= 300 PRs per quarter-equivalent, both periods): primary-draw R-ALL lane and escapes, and 50-draw "
                    "coverage / escape summaries; focal and all-organisation aggregates at B 2.5, 5, 10 and fail_other (4 quantiles each)"}
        log("S0 vs E10 json:", nchk, "checks,", mism, "mismatches")
    else:
        res["integrity_checks"]["S0_vs_E10_randomized_lanes_json"] = "results/randomized_lanes.json not present"

    # ---- organisations significantly over B (primary draw), with stratum, when and why ----
    over = {}
    for pn, p in P.items():
        a, b_ = p["ev"]; en = p["end"]
        over[pn] = {}
        for sname in PRIMARY_SIGNALS:
            c0 = store[pn]["primary"][sname][0][0]
            m0 = rl.measures(c0, p["N"], B0)
            sig_o = [int(o) for o in p["active"] if m0["sig"][o]]
            lane, aud, strat, tl = PRIM[(pn, sname)]
            elig = D["elig_prob"]
            cases, by_band = [], {}
            for o in sig_o:
                by_band[p["band_of"][o]] = by_band.get(p["band_of"][o], 0) + 1
            for o in sorted(sig_o, key=lambda o: -p["N"][o]):
                rows = []
                for c in tl:
                    t = c["t"]
                    i0, i1 = int(np.searchsorted(cr, t)), int(np.searchsorted(cr, min(t + STEP, en)))
                    mo = og[i0:i1] == o
                    for k in range(KS[sname]):
                        mk = mo & (strat[i0:i1] == k)
                        Lm = lane[i0:i1] & mk
                        esc = int((Lm & ~aud[i0:i1] & Ff[i0:i1]).sum())
                        if not esc:
                            continue
                        U = c["U"][o, k]; bound = float(U * c["R"][o]) if np.isfinite(U) else None
                        Rv = elig[i0:i1] & mk & ~lane[i0:i1]
                        frev = float(Ff[i0:i1][Rv].mean()) if Rv.any() else None
                        flane = float(Ff[i0:i1][Lm].mean())
                        why = ("no bound in force" if bound is None else "drift" if frev is not None and frev > bound else
                               "lane draw" if flane > bound else "neither")
                        rows.append({"period_start": ac.day(t), "stratum": SIGNALS[sname][k], "escapes": esc, "n_lane": int(Lm.sum()),
                                     "s": r6(c["s"][o, k]), "window_n": int(c["n"][o, k]), "window_x": int(c["x"][o, k]), "U": r6(U), "R": r6(c["R"][o]),
                                     "bound_U_x_R": r6(bound), "reviewed_eligible_fail_per_pr_in_period": r6(frev), "lane_fail_per_pr": r6(flane), "why": why})
                cases.append({"owner": str(onames[o]), "n_prs": int(p["N"][o]), "volume_band": p["band_of"][o], "focal": bool(o in set(p["focal"].tolist())),
                              "escapes": int(c0["esc"][o]), "escapes_per_1000_prs": float(m0["epk"][o]), "poisson_p": float(m0["p_pois"][o]),
                              "coverage": float(m0["coverage"][o]),
                              "escapes_by_stratum": {SIGNALS[sname][k]: int(sum(r["escapes"] for r in rows if r["stratum"] == SIGNALS[sname][k])) for k in range(KS[sname])},
                              "escapes_by_why": {w_: int(sum(r["escapes"] for r in rows if r["why"] == w_)) for w_ in ("drift", "lane draw", "neither", "no bound in force")},
                              "when": sorted({r["period_start"] for r in rows}), "escape_cells": rows if p["N"][o] >= p["edges"][2][1] else "omitted (< 300 PRs per quarter-equivalent)"})
            over[pn][sname] = {"n_significantly_over_B_all_orgs": len(sig_o), "n_focal": int(sum(m0["sig"][o] for o in p["focal"])), "by_band": by_band,
                               "cases": cases}
            log(pn, sname, "significantly over B (primary):", len(sig_o), [(c_["owner"], c_["escapes_by_why"]) for c_ in cases if c_["focal"]])
    res["significantly_over_B_primary_draw"] = {"note": "label fail, B 2.5, seed 1; every organisation active in the period is tested; "
                                                        "'why' per (14-day period, stratum) cell with escapes, E10's rule applied to the stratum: drift = "
                                                        "the stratum's reviewed eligible PRs opened in that period failed above the bound U_k x R in force; "
                                                        "lane draw = they did not but the lane's PRs did; neither = both within the bound",
                                                "by_period": over}
    res["implementation_choices"] = IMPLEMENTATION_CHOICES
    res["changes_after_test"] = CHANGES_AFTER_TEST
    plog["finished_at"] = now_utc()
    res["protocol_log"] = plog
    res["runtime"] = {"wall_seconds": round(time.time() - T0, 1), "cpu_seconds": round(time.process_time() - C0, 1),
                      "seconds_per_draw_by_signal_all_variants": {k: round(x / len(seeds), 2) for k, x in tprof.items()}}
    with open(OUTF, "w") as fh:
        fh.write(ac.dumps(ac.js(res)) + "\n")
    log("wrote", OUTF)


IMPLEMENTATION_CHOICES = [
    "Build history: a previous attempt left an unfinished signal_lanes.py. This build checked it line by line against "
    "E11_PREREG.md and Amendment 1 and kept its structure and most of its code. Changes before any outcome was computed: "
    "(1) fixed a bug in s4_sim: the tercile index was a sum of numpy bools, which is a logical or, so tercile 3 would "
    "have been read as tercile 2 for PRs opened in the period; (2) the profile mode now stops before the best-signal "
    "choice, so a profile prints no coverage; (3) the cache is rebuilt if its diagnostics file is missing; (4) an "
    "assertion that every human feedback item has a timestamp; (5) the both-period verdicts and the pre-declared reading; "
    "(6) this list and the protocol log.",
    "R-ALL source: randomized_lanes.py (E10) existed when this build started. S0 calls randomized_lanes.r_sim(design="
    "'R-ALL') unchanged; measures, aggregates, draw summaries, periods, focal sets, probation (PROB_FIRST = 20), B, pi, "
    "seeds and LANE_OFFSET are imported from it. The stratified allocation (alloc/strat_sim) is new code; with one "
    "stratum it is asserted to give lanes identical to r_sim on seed 1 in both periods, and the event-driven S4 "
    "simulator with one stratum is asserted identical to r_sim too.",
    "Data and units: autonomy_controller.prepare() (332,406 closed PRs in E6b order: created_t, closed_t, stable); owner "
    "= repo_url.split('/')[-2]; focal sets, volume bands and table sets exactly as E10 (dev: >= 833 PRs, 4 focal "
    "organisations; test: >= 500 PRs, 32 focal organisations). Labels: fail (primary), fail_other (secondary).",
    "Human feedback time: the earliest of (a) pr_reviews rows (submitted_at), (b) pr_comments rows (created_at), (c) "
    "pr_review_comments rows (created_at, mapped to the PR by pull_request_url = repo_url + '/pulls/' + number), whose "
    "user_type is 'User', whose login does not match extract.BOT_USER, and whose login (case-insensitive) is not the "
    "PR's own user. Reviews of every state (COMMENTED, APPROVED, CHANGES_REQUESTED, DISMISSED) count. PRs without such "
    "an item use closed_t. Ties at the same second: review, then comment, then inline (only the source label depends on "
    "this). Presence of such an item is compared with clean_labels.fb_other (diagnostics).",
    "Pre-feedback commits (Amendment 1): 'committed' and 'reviewed' timeline events carry no timestamp, so the human "
    "feedback event is located by event order. Timeline rows of each closed PR are kept in file order (position = rank "
    "of the row within the PR). 'reviewed' events are given the submitted_at of the PR's k-th review (all reviewers, "
    "ordered by submitted_at, then review id) where the PR's count of 'reviewed' events equals its count of review rows. "
    "The feedback position is the first event whose own or mapped time is >= the human feedback time T. If the first "
    "human item is a review or an inline comment and an unmapped 'reviewed' event lies between the last event with its "
    "own timestamp before that position and the position, the position moves to that event (conservative: such a "
    "review may be the human one). A commit (first occurrence of its sha in the PR's timeline) is pre-feedback if its "
    "position is before the feedback position. PRs with no human item use T = closed_t, so their commits before the "
    "merge/close event are pre-feedback. If no event is at or after T (281 PRs) every commit counts as pre-feedback.",
    "Chronology check (Amendment 1): the share of consecutive timestamped timeline events of a PR that are non-decreasing "
    "in file order is logged (also with mapped review times), and for commits the bracketing timestamped events are "
    "checked against T (stage1.timeline.commits). The timeline orders commits by GitHub's commit order, not push time, so "
    "a commit authored before feedback but pushed after it counts as pre-feedback; this cannot be resolved from the data.",
    "Pre-feedback diff: pr_files rows (one per file per commit) of closed PRs with a file name, matched to timeline "
    "commits on (pr_id, sha); duplicate (pr, sha, file) rows dropped; merge commits excluded by E7's rule "
    "(code_areas.MERGE_COMMIT on pr_commits.message, matched on sha); rows whose sha is not a timeline 'committed' event "
    "of the PR (0.28% of rows) are excluded. Each file counted once with additions + deletions of its last pre-feedback "
    "commit (timeline order); PR lines = the sum over files. 'No commit row' = no such pre-feedback file row (no "
    "pre-feedback commit, only merge commits, or commits without file rows). The all-commit diff applies the same rule "
    "to every non-merge timeline commit; E7's size (sum over every file row, merge commits included) is also compared.",
    "S1 cut points on PR lines: <= 20, 21-200 (20 < lines <= 200), > 200, no commit row. S2: lower-cased paths; "
    "docs = .md/.rst/.txt/.adoc or a path component docs/ or doc/; tests = a directory named test, tests, __tests__ or "
    "spec, or a file name test_*, *_test.*, *.test.*, *.spec.*; config = .json/.yaml/.yml/.toml/.ini/.cfg/.lock, "
    "requirements*.txt, package.json, go.mod, go.sum, cargo.toml, dockerfile (exact name), or a path component .github/. "
    "Stratum = first of docs, tests, config whose pattern matches EVERY pre-feedback file; otherwise 'other'. So "
    "requirements.txt alone is 'docs only' (.txt), as the stated order implies.",
    "S3 (Amendment 1): E9's reviewer list (aireview_lanes.LISTED), its self-row rule (author-account rows dropped, the "
    "Devin same-account rows kept) and its definitions: a PR is AI-reviewed if a listed reviewer has a review row with "
    "submitted_at in [opened, opened + 24h] AND strictly before the human feedback time T; it is AI-flagged if such a "
    "row is CHANGES_REQUESTED or that reviewer has a top-level inline comment (in_reply_to_id null, joined on "
    "pull_request_review_id) with created_at in the same 24h window and strictly before T; AI-silent otherwise; not "
    "AI-reviewed if no such row. For PRs without human feedback T = close time, so activity after close does not count. "
    "S3r (sensitivity): reply-only rows (empty body after strip, state COMMENTED, >= 1 inline comment and all its "
    "inline comments are replies) are dropped first. Without the T cut the code reproduces E9's PR-level signal exactly.",
    "S4: the deployment's E6b f_fb record at the PR's opening, (failures + A g) / (feedback + A), A = 2, g = the "
    "label's pre-start failure/feedback ratio, over the deployment's PRs closed before the PR opened (E6 event order: "
    "checkpoint, opens, closes). Records are those observed under this S4 lane: reviewed PRs at weight 1, audited lane "
    "PRs at 1/pi, unaudited lane PRs not at all. No K_MIN eligibility step (every PR has a record; PRs of new "
    "deployments carry the prior g). Terciles: at each checkpoint t, the 1/3 and 2/3 quantiles (numpy 'linear') of the "
    "records of the organisation's PRs (all, not only eligible) opened in [t - 56d, t). Stratum = 1 + [r > c1] + "
    "[r > c2]; ties at a cut go to the lower tercile. The same cuts classify the window PRs (their records at opening) "
    "when U_k is computed and the PRs opened in [t, t + 14d). For fail_other the record uses fb_other and fail_other.",
    "S5: the six agent products (e4_features.agent). S6: S1 x S3 (12 strata); S6r: S1 x S3r.",
    "Allocation per organisation and checkpoint, as R-ALL per stratum: window = eligible non-lane PRs opened in "
    "[t-70d, t-14d) and closed before t; n_k, x_k in stratum k; U_k = Clopper-Pearson one-sided 95% (cp_vec); no lane if "
    "n_k < 50; R = the organisation's E6b 'all' drift guard (as r_sim, shared by its strata); e_k = eligible window PRs "
    "of stratum k / all of the organisation's window PRs (closed before t), the R-ALL definition of e applied to the "
    "stratum. Strata with a bound are ordered by U_k (ties: stratum index); s_k = min(0.5, b_left / ((1-pi) U_k R e_k)); "
    "b_left -= s_k (1-pi) U_k R e_k. Lane: eligible PR opened in [t, t+14d) with lane uniform v < s_k of its stratum; "
    "audited if its audit uniform u < pi. Uniforms as E10 (u = default_rng(s), v = default_rng(1000 + s), s = 1..50).",
    "Measures, aggregates and draw summaries are randomized_lanes.measures / aggregate / summarize. Seed 1 = primary.",
    "H1: the best of S1-S5 is the one with the highest median (over 50 draws) pooled focal coverage on dev (ties: lower "
    "index); H1 per period = median over draws of the per-draw relative gain best/S0 - 1 >= 0.25 (the ratio of medians "
    "is also reported). H2 per period: for each of S1-S6, median share of focal organisations significantly over B <= "
    "10% and median pooled focal escapes per 1,000 <= 2.5. H3: median over draws of S6 / max(S1, S3) - 1 >= 0.10, the "
    "max taken per draw (the ratio to the better median is also reported). H4: focal organisations in which listed "
    "reviewers reviewed >= 30% of the period's PRs under the Amendment-1 definition (primary; E9's plain 24h definition "
    "reported as sensitivity); met if the median over draws of S3 - S0 pooled coverage over that set is > 0. A "
    "hypothesis holds overall if met on both dev and test.",
    "Budget dial: S0 and the best signal at B = 5, 10, 25 (label fail). fail_other: S0, the best signal and S6 at B = "
    "2.5, the label replacing fail in windows, the guard, escapes and the S4 record (as E10).",
    "Stratum anatomy: focal organisations pooled; share of PRs per stratum, the stratum's period failure rate, and its "
    "window failure rate pooled over the primary-draw checkpoints (sum of x / sum of n over organisations and "
    "checkpoints), with lane shares over draws. Value of AI-reviewer silence: for each listed reviewer, organisations "
    "where it reviewed >= 20% of the period's PRs (Amendment-1 definition), S3 minus S0 pooled coverage (median over "
    "draws); S3 uses all listed reviewers jointly, so this is descriptive only.",
    "Organisations significantly over B (primary draw, label fail, B 2.5, every active organisation tested): for each "
    "(14-day period, stratum) cell with escapes, E10's rule on the stratum: drift = the stratum's reviewed eligible PRs "
    "opened in that period failed above the bound U_k x R in force; lane draw = they did not but the lane PRs did; "
    "neither = both within the bound; no bound in force = the stratum had no bound (cannot occur with escapes).",
    "S0 versus E10's results/randomized_lanes.json: primary-draw lane and escapes and 50-draw summaries per organisation "
    "with >= 300 PRs per quarter-equivalent, and focal / all aggregates at B 2.5, 5, 10 and fail_other, compared at 6 "
    "decimals; the md5 of the E10 file and module are recorded.",
]
CHANGES_AFTER_TEST = [
    "2026-12-10 ~00:31 UTC, after the first full run (00:28:15-00:30:02 UTC) had written every number: reporting only. "
    "(1) hypotheses.both_periods: H4 could not be evaluated on dev (no dev focal organisation has >= 30% AI-reviewed "
    "PRs) and failed on test; the first run's rule returned null. The rule now returns 'fails' if the hypothesis fails "
    "in either period (null only if one period is not evaluable and the other holds). (2) Diagnostics: added the share "
    "of PRs with any all-commit row whose pre-feedback diff differs including an empty pre-feedback diff, overall and "
    "among PRs with a human feedback item. No lane, draw, measure, aggregate, per-signal verdict or best-signal choice "
    "changed; the rerun's aggregates, organisation tables, anatomy and hypotheses per period were checked identical "
    "to the first run (scratchpad comparison).",
]

if __name__ == "__main__":
    main()
