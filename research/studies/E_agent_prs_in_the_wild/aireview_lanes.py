"""E9. AI reviewers as approval lanes, and reviewers from the agent's own vendor (pre-registered: E9_PREREG.md).

Q1 (head to head). Among closed agent PRs opened on/after 2025-10-01 that a listed AI reviewer reviewed in the window,
    with human feedback on the label: is "every AI reviewer that reviewed was silent" a low-failure lane? Compared at
    equal coverage c with (b) the best-deployment-record lane (E5's dep_risk), (c) AI-silent PRs with a better-than-median
    record, and (d) a random lane. Pooled, within owner and within repository (units with >= 20 PRs).
Q2 (independence). On PRs reviewed in the window both by the authoring product's own vendor reviewer (S) and by another
    listed reviewer (O): failure rate when S was silent and O raised something, minus the rate when O was silent and S
    raised something (discordant pairs, H4). Two-way fixed-effects LPM on silent vendor passes (H5). Within-repository
    AUC of inline-comment counts on own-vendor vs other PRs. Integration check: commits after the first flag.

Order of work: stage 1 builds every reviewer signal and logs counts (no outcome is read). Stage 2 joins outcomes.
Usage (from the repository root):
  python3 research/studies/E_agent_prs_in_the_wild/aireview_lanes.py --signals-only   # stage 1, writes the protocol log
  python3 research/studies/E_agent_prs_in_the_wild/aireview_lanes.py                  # stages 1 + 2
Output: results/aireview_lanes.json
"""
import hashlib, json, os, re, sys, time
from datetime import datetime, timezone
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from track_record import prior_counts, A  # noqa: E402
from autonomy_limits import CUTOFF  # noqa: E402

RAW = "data/raw/aidev"
CACHE = "data/cache/E"
OUTF = os.path.join(HERE, "results", "aireview_lanes.json")
PREREG = "research/studies/E_agent_prs_in_the_wild/E9_PREREG.md"
B = 2000
SEED = 0
KMIN = 5            # E5: record lane draws first from PRs whose deployment has >= 5 prior PRs with feedback
MIN_UNIT = 20       # within-owner / within-repository lanes: units with >= 20 population PRs
DAY = 86400
T0 = time.time()

# ------------------------------------------------------------------ reviewers (E9_PREREG.md, "Reviewers") ----------
VENDOR = {"copilot-pull-request-reviewer[bot]": "Copilot", "chatgpt-codex-connector[bot]": "OpenAI_Codex",
          "cursor[bot]": "Cursor", "devin-ai-integration[bot]": "Devin", "claude[bot]": "Claude_Code",
          "gemini-code-assist[bot]": "Google_Jules"}
INDEP = ["coderabbitai[bot]", "greptile-apps[bot]", "cubic-dev-ai[bot]", "sourcery-ai[bot]", "ellipsis-dev[bot]",
         "baz-reviewer[bot]", "qodo-code-review[bot]", "graphite-app[bot]", "macroscopeapp[bot]", "mondoo-code-review[bot]"]
LISTED = list(VENDOR) + INDEP
SAME_ACCOUNT_OK = ("devin-ai-integration[bot]", "Devin")   # the one same-account review kept (prereg)

# ------------------------------------------------------------------ fixed text signals (before outcomes) -----------
# secondary signal: explicit "no issues" review bodies, for the vendors whose review bodies use a fixed phrase
NOISSUE = {
    "copilot-pull-request-reviewer[bot]": r"generated no (?:new )?comments",
    "cursor[bot]": r"bugbot reviewed your changes and found no (?:new )?(?:issues|bugs)",
    "devin-ai-integration[bot]": r"Devin Review: No Issues Found",
    "claude[bot]": r"\*\*\(0\) Total Issues\*\*|\A\s*LGTM\s*\Z",
    "coderabbitai[bot]": r"Actionable comments posted: 0\b",
    "greptile-apps[bot]": r"reviewed, no comments",
    "cubic-dev-ai[bot]": r"\*\*No issues found\*\*",
}
# sensitivity only: review rows that are service notices, not reviews (errors, trials, disabled, skipped)
NOTICE = (r"encountered an error and was unable to review|wasn't able to review any files|free trial has ended|"
          r"configured for manual code reviews|automated review is disabled|Code review skipped|"
          r"reviews? (?:is |are |has been |have been )?(?:paused|skipped)|rate limit(?:ed)? exceeded|usage limit")
# fail_other_nobot: failure comments that name or quote an AI reviewer are dropped. Bare agent handles (@copilot,
# @claude, @cursor, @devin, devin-ai-integration) are NOT tokens: on agent PRs they address the coding agent.
NOBOT = (r"coderabbit|greptile|cubic-dev|\bcubic\b|sourcery|ellipsis-dev|\bqodo\b|macroscope|mondoo|baz-reviewer|"
         r"graphite-app|bugbot|gemini-code-assist|chatgpt-codex-connector|copilot-pull-request-reviewer|claude\[bot\]|"
         r"cursor\[bot\]|"
         r"\b(?:copilot|codex|cursor|devin|claude|gemini|graphite|baz|ellipsis)(?:'s|\s*\[bot\])?\s+(?:code\s+)?"
         r"(?:review|reviewer|reviews|bot|pointed|flagged|noted|found|caught|suggest\w*|comment\w*|mentioned|raised|"
         r"says|said|identified|is\s+right)\b|"
         r"\bP[0-3]\s+Badge|Potential\s+issue|Refactor\s+suggestion|Actionable\s+comments|devin-review|"
         r"Prompt\s+for\s+AI\s+agents|Codex\s+Review")
WINDOWS = {"24h": "reviewer activity within 24 hours of the PR opening (primary)",
           "preclose": "reviewer activity any time before the PR closed (secondary)"}
LABELS = {"other": ("fb_other", "fail_other"), "any": ("fb_any", "fail_any"), "third": ("fb_third", "fail_third"),
          "other_nobot": ("fb_other", "fail_other_nobot")}
CONFIGS = [("primary", "other", "24h", False), ("label_any", "any", "24h", False), ("label_third", "third", "24h", False),
           ("window_preclose", "other", "preclose", False), ("label_other_nobot", "other_nobot", "24h", False),
           ("sens_no_service_notices", "other", "24h", True)]


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def r4(x):
    if x is None:
        return None
    x = float(x)
    return round(x, 4) if np.isfinite(x) else None


def ci(a):
    a = np.asarray(a, float)
    a = a[np.isfinite(a)]
    return [r4(np.percentile(a, 2.5)), r4(np.percentile(a, 97.5))] if len(a) else [None, None]


def div(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(b > 0, a / np.where(b > 0, b, 1), np.nan)


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 24), b""):
            h.update(ch)
    return h.hexdigest()


def epoch(s):
    return (pd.to_datetime(s, utc=True, format="ISO8601") - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()


def mkW(G, seed=SEED):
    return np.random.default_rng(seed).multinomial(G, np.ones(G) / G, size=B).astype(np.float32)


def verdict(lo, hi, sign):
    """sign=-1: hypothesis predicts a negative quantity; +1 positive"""
    if lo is None or hi is None:
        return "not estimable"
    if (sign < 0 and hi < 0) or (sign > 0 and lo > 0):
        return "supported (CI excludes 0 in the predicted direction)"
    if (sign < 0 and lo > 0) or (sign > 0 and hi < 0):
        return "contradicted (CI excludes 0 in the opposite direction)"
    return "not supported (CI includes 0)"


# ================================================================== stage 1: signals ===============================
def load_prs():
    E = pd.read_parquet(f"{CACHE}/e4_features.parquet", columns=["id", "agent", "user", "repo_url", "owner", "created_t",
                                                                 "closed_t", "merged", "dep_n", "dep_merged", "dep_fb", "dep_fail"])
    assert E.index.equals(pd.RangeIndex(len(E)))
    return E


def build_signals(E):
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "pull_request_review_id", "user", "state", "submitted_at", "body"],
                         filters=[("user", "in", LISTED)])
    n_raw = int(len(rv))
    P = E[["id", "agent", "user", "created_t", "closed_t"]].rename(columns={"id": "pr_id", "user": "author"})
    rv = rv.merge(P, on="pr_id", how="inner")
    n_closed = int(len(rv))
    selfrow = (rv.user.str.lower() == rv.author.fillna("").str.lower())
    keep_dev = (rv.user == SAME_ACCOUNT_OK[0]) & (rv.agent == SAME_ACCOUNT_OK[1])
    n_self_dropped = int((selfrow & ~keep_dev).sum())
    n_devin_same_account = int((selfrow & keep_dev).sum())
    rv = rv[~selfrow | keep_dev].copy()
    rv["t"] = epoch(rv.submitted_at).astype("int64")
    body = rv.body.fillna("")
    rv["noissue"] = False
    for u, p in NOISSUE.items():
        m = (rv.user == u).values
        rv.loc[m, "noissue"] = body[m].str.contains(p, case=False, regex=True).values
    rv["notice"] = body.str.contains(NOTICE, case=False, regex=True)
    rv["cr"] = rv.state == "CHANGES_REQUESTED"
    rv = rv.drop(columns=["body", "submitted_at"])
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["pull_request_review_id", "in_reply_to_id", "created_at", "original_commit_id"])
    n_rc = int(len(rc))
    rc = rc[rc.pull_request_review_id.isin(rv.pull_request_review_id.values)]
    n_rc_listed = int(len(rc))
    rc = rc[rc.in_reply_to_id.isna()].copy()
    rc["t"] = epoch(rc.created_at).astype("int64")
    rc = rc.merge(rv[["pull_request_review_id", "pr_id", "user", "created_t", "closed_t"]], on="pull_request_review_id", how="inner")
    counts = {"review_rows_by_listed_accounts": n_raw, "on_closed_prs": n_closed, "dropped_reviewer_equals_author": n_self_dropped,
              "kept_devin_same_account_rows": n_devin_same_account, "review_rows_kept": int(len(rv)),
              "inline_comments_all": n_rc, "inline_under_listed_reviews": n_rc_listed, "inline_top_level_kept": int(len(rc)),
              "review_rows_noissue_phrase": int(rv.noissue.sum()), "review_rows_service_notice": int(rv.notice.sum()),
              "review_rows_changes_requested": int(rv.cr.sum())}
    pairs = {}
    for w in WINDOWS:
        hi_r = rv.created_t + DAY if w == "24h" else rv.closed_t
        hi_c = rc.created_t + DAY if w == "24h" else rc.closed_t
        r = rv[(rv.t >= rv.created_t) & (rv.t <= hi_r)]
        c = rc[(rc.t >= rc.created_t) & (rc.t <= hi_c)].sort_values(["pr_id", "user", "t"], kind="stable")
        g = r.groupby(["pr_id", "user"])
        pr_ = pd.DataFrame({"n_reviews": g.size(), "cr": g.cr.any(), "noissue": g.noissue.any(), "notice_only": g.notice.all()})
        cr_t = r[r.cr].groupby(["pr_id", "user"]).t.min().rename("cr_t")
        gi = c.groupby(["pr_id", "user"])
        inl = pd.DataFrame({"n_inline": gi.size(), "inl_t": gi.t.first(), "inl_commit": gi.original_commit_id.first()})
        X = pr_.join(cr_t).join(inl).reset_index()
        X["n_inline"] = X.n_inline.fillna(0).astype(int)
        X["raised"] = (X.n_inline > 0) | X.cr
        X["flag_t"] = X[["cr_t", "inl_t"]].min(axis=1)
        X["flag_commit"] = np.where(X.inl_t.notna() & ((X.cr_t.isna()) | (X.inl_t <= X.cr_t)), X.inl_commit, None)
        X = X.merge(E[["id", "agent", "repo_url", "owner", "created_t"]].rename(columns={"id": "pr_id"}), on="pr_id")
        X["rev_product"] = X.user.map(VENDOR)
        X["is_vendor"] = X.rev_product.notna()
        X["same_vendor"] = X.rev_product == X.agent
        X["rtype"] = np.where(X.same_vendor, "same_vendor", np.where(X.is_vendor, "other_vendor", "independent"))
        X["same_account"] = (X.user == SAME_ACCOUNT_OK[0]) & (X.agent == SAME_ACCOUNT_OK[1])
        pairs[w] = X
    return rv, pairs, counts


def pr_level(X):
    """PR-level signals from (PR, reviewer) pairs"""
    g = X.groupby("pr_id")
    S, O = X[X.same_vendor], X[~X.same_vendor]
    D = pd.DataFrame({"n_reviewers": g.size(), "any_raised": g.raised.any(), "flag_t": g.flag_t.min(),
                      "S_reviewed": S.groupby("pr_id").size() > 0, "S_raised": S.groupby("pr_id").raised.any(),
                      "O_reviewed": O.groupby("pr_id").size() > 0, "O_raised": O.groupby("pr_id").raised.any(),
                      "noissue_any_silent": X[~X.raised & X.noissue].groupby("pr_id").size() > 0})
    for c in ["S_reviewed", "S_raised", "O_reviewed", "O_raised", "noissue_any_silent"]:
        D[c] = D[c].fillna(False).astype(bool)
    D["ai_silent"] = ~D.any_raised
    for t in ["same_vendor", "other_vendor", "independent"]:
        T = X[X.rtype == t].groupby("pr_id")
        D[f"rev_{t}"] = (T.size() > 0).reindex(D.index).fillna(False).astype(bool)
        D[f"silent_{t}"] = (~T.raised.any()).reindex(D.index).fillna(False).astype(bool)
    return D


def signal_counts(pairs, E):
    test_ids = set(E.id[E.created_t >= CUTOFF].values)
    out = {}
    for w, X0 in pairs.items():
        o = {}
        for nn, X in [("all_review_rows", X0), ("service_notices_dropped", X0[~X0.notice_only])]:
            D = pr_level(X)
            tD = D[D.index.isin(test_ids)]
            per = X.groupby("user").agg(prs=("pr_id", "size"), raised=("raised", "sum"), inline=("n_inline", "sum"),
                                        cr=("cr", "sum"), noissue=("noissue", "sum"), notice_only=("notice_only", "sum"))
            per["silent"] = per.prs - per.raised
            both = D.S_reviewed & D.O_reviewed
            o[nn] = {"reviewer_pr_pairs": int(len(X)), "prs_ai_reviewed_all_periods": int(len(D)),
                     "prs_ai_silent_all_periods": int(D.ai_silent.sum()),
                     "test_period_prs_ai_reviewed": int(len(tD)), "test_period_prs_ai_silent": int(tD.ai_silent.sum()),
                     "test_period_ai_silent_with_explicit_noissue": int((tD.ai_silent & tD.noissue_any_silent).sum()),
                     "q2_prs_reviewed_by_S_and_O": int(both.sum()),
                     "q2_discordant_S_silent_O_raised": int((both & ~D.S_raised & D.O_raised).sum()),
                     "q2_discordant_O_silent_S_raised": int((both & D.S_raised & ~D.O_raised).sum()),
                     "q2_both_silent": int((both & ~D.S_raised & ~D.O_raised).sum()),
                     "q2_both_raised": int((both & D.S_raised & D.O_raised).sum()),
                     "h5_silent_vendor_pairs": int((X.is_vendor & ~X.raised).sum()),
                     "h5_silent_same_vendor_pairs": int((X.same_vendor & ~X.raised).sum()),
                     "per_reviewer": {u: {k: int(v) for k, v in r.items()} for u, r in per.iterrows()},
                     "pairs_by_type": X.rtype.value_counts().to_dict()}
        out[w] = o
    return out


# ------------------------------------------------------------------ integration check (signals only) ---------------
def load_timeline(pr_ids):
    tl = pd.read_parquet(f"{RAW}/pr_timeline.parquet", columns=["pr_id", "event", "created_at", "commit_id"],
                         filters=[("pr_id", "in", list(map(int, pr_ids)))])
    tl["pos"] = np.arange(len(tl))
    tl["t"] = epoch(tl.created_at)
    g = tl.groupby("pr_id").t
    tl["t_prev"] = g.ffill()
    tl["t_next"] = g.bfill()
    ts = tl.dropna(subset=["t"])
    d = ts.groupby("pr_id").t.diff().dropna()
    chk = {"timeline_rows": int(len(tl)), "prs_in_timeline": int(tl.pr_id.nunique()),
           "share_timestamped_steps_non_decreasing_in_file_order": r4((d >= 0).mean())}
    return tl, chk


def classify_flags(F, tl):
    """F: DataFrame(key, pr_id, flag_t, flag_commit). For each flag: is there a new commit after it, and within 24h?
    committed events have no timestamp; their time is bracketed by the nearest timestamped timeline events in file order
    (t_prev <= commit <= t_next). Ambiguous commits (t_prev < flag < t_next) are resolved by position relative to the
    flagged inline comment's original commit when that commit is in the timeline. head_ref_force_pushed counts as a new
    commit at its own timestamp."""
    cm = tl[tl.event == "committed"][["pr_id", "pos", "commit_id", "t_prev", "t_next"]]
    fp = tl[tl.event == "head_ref_force_pushed"][["pr_id", "t"]]
    firstpos = cm.drop_duplicates(["pr_id", "commit_id"]).set_index(["pr_id", "commit_id"]).pos
    F = F.copy()
    F["fc_pos"] = [firstpos.get((p, c), np.nan) if isinstance(c, str) else np.nan for p, c in zip(F.pr_id, F.flag_commit)]
    M = F.merge(cm, on="pr_id", how="inner")
    tp = M.t_prev.fillna(-np.inf).values
    tn = M.t_next.fillna(np.inf).values
    ft = M.flag_t.values
    after = tp >= ft
    before = tn <= ft
    amb = ~after & ~before
    res_after = amb & np.isfinite(M.fc_pos.values) & (M.pos.values > np.nan_to_num(M.fc_pos.values, nan=np.inf))
    res_before = amb & np.isfinite(M.fc_pos.values) & (M.pos.values <= np.nan_to_num(M.fc_pos.values, nan=-np.inf))
    amb_left = amb & ~res_after & ~res_before
    aft = after | res_after
    M["after"] = aft
    M["possible_after"] = aft | amb_left
    M["w24_point"] = aft & (tp <= ft + DAY)
    M["w24_lower"] = aft & (tn <= ft + DAY)
    M["w24_upper"] = (aft | amb_left) & (tp <= ft + DAY)
    M["amb_left"] = amb_left
    agg = M.groupby("key")[["after", "possible_after", "w24_point", "w24_lower", "w24_upper", "amb_left"]].any()
    Q = F.merge(fp, on="pr_id", how="inner")
    fpa = Q[Q.t > Q.flag_t].groupby("key").size() > 0
    fp24 = Q[(Q.t > Q.flag_t) & (Q.t <= Q.flag_t + DAY)].groupby("key").size() > 0
    out = F.set_index("key")[["pr_id"]].join(agg)
    for c in ["after", "possible_after", "w24_point", "w24_lower", "w24_upper", "amb_left"]:
        out[c] = out[c].fillna(False).astype(bool)
    fpa = fpa.reindex(out.index).fillna(False).astype(bool)
    fp24 = fp24.reindex(out.index).fillna(False).astype(bool)
    for c in ["after", "possible_after"]:
        out[c] |= fpa
    for c in ["w24_point", "w24_lower", "w24_upper"]:
        out[c] |= fp24
    in_tl = set(tl.pr_id.unique())
    out["in_timeline"] = out.pr_id.isin(in_tl)
    out["no_commit_after"] = out.in_timeline & ~out.possible_after
    return out.drop(columns="pr_id")


def integration(pairs, tl):
    res, nocommit = {}, {}
    for w, X in pairs.items():
        Fl = X[X.raised].reset_index(drop=True)
        F = pd.DataFrame({"key": np.arange(len(Fl)), "pr_id": Fl.pr_id.values, "flag_t": Fl.flag_t.values, "flag_commit": Fl.flag_commit.values})
        C = classify_flags(F, tl)
        Fl = pd.concat([Fl, C.reset_index(drop=True)], axis=1)
        Fl = Fl[Fl.in_timeline]

        def blk(d):
            return {"flagged_pairs": int(len(d)), "share_commit_within_24h_after_flag": r4(d.w24_point.mean()),
                    "lower_bound": r4(d.w24_lower.mean()), "upper_bound": r4(d.w24_upper.mean()),
                    "share_any_commit_after_flag": r4(d.after.mean()), "share_ambiguous_unresolved": r4(d.amb_left.mean())}
        res[w] = {"by_reviewer_type": {t: blk(d) for t, d in Fl.groupby("rtype")},
                  "by_reviewer": {u: blk(d) for u, d in Fl.groupby("user")},
                  "same_vendor_by_product": {a: blk(d) for a, d in Fl[Fl.same_vendor].groupby("agent")}}
        # PR-level first flag (any listed reviewer, in window): is there any commit after it?
        P = X[X.raised].sort_values(["pr_id", "flag_t"], kind="stable").drop_duplicates("pr_id")[["pr_id", "flag_t", "flag_commit"]].reset_index(drop=True)
        P["key"] = P.pr_id
        C2 = classify_flags(P[["key", "pr_id", "flag_t", "flag_commit"]], tl)
        nocommit[w] = C2
        res[w]["pr_level_first_flag"] = {"flagged_prs": int(len(C2)), "in_timeline": int(C2.in_timeline.sum()),
                                         "no_commit_after_first_flag": int(C2.no_commit_after.sum())}
    return res, nocommit


# ================================================================== stage 2: outcomes ===============================
def labels(E):
    lab = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id", "fb_any", "fail_any", "fb_other", "fail_other", "fb_third", "fail_third"])
    fi = pd.read_parquet(f"{CACHE}/fail_items.parquet", columns=["pr_id", "self", "body"])
    fo = fi[~fi.self]
    fo_bot = fo.body.fillna("").str.contains(NOBOT, case=False, regex=True)
    keep_ids = set(fo[~fo_bot].pr_id.values)
    lab["fail_other_nobot"] = lab.fb_other & lab.id.isin(keep_ids)
    rec_other = lab.fb_other & lab.id.isin(set(fo.pr_id.values))
    L = E[["id"]].merge(lab, on="id", how="left", validate="one_to_one")
    for c in L.columns[1:]:
        L[c] = L[c].fillna(False).astype(bool)
    chk = {"fail_other_rebuilt_from_fail_items_matches": bool((rec_other.values == lab.fail_other.values).all()),
           "non_self_fail_items": int(len(fo)), "non_self_fail_items_naming_or_quoting_ai_reviewer": int(fo_bot.sum()),
           "closed_prs_fail_other": int(L.fail_other.sum()), "closed_prs_fail_other_nobot": int(L.fail_other_nobot.sum())}
    return L, chk


def records(E, fb, fail):
    D = E[["agent", "repo_url", "created_t", "closed_t", "merged"]].copy()
    D["has_human_feedback"] = fb
    D["human_fail_report"] = fail
    P = prior_counts(D, ["agent", "repo_url"], "dep")
    g_merge = D.merged.mean()
    g_fail = (fail & fb).sum() / fb.sum()
    mr = (P.dep_merged + A * g_merge) / (P.dep_n + A)
    fr = (P.dep_fail + A * g_fail) / (P.dep_fb + A)
    return (fr - 0.5 * mr).values, P.dep_fb.values, P


# ------------------------------------------------------------------ Q1 -----------------------------------------------
def rank_take(T, k_by_unit, unit, tie):
    """take, inside each unit, the k lowest-risk PRs: eligible (dep_fb >= 5) first, then by dep_risk, ties by seeded key"""
    o = np.lexsort((tie, T.risk.values, (T.dep_fb.values < KMIN).astype(int), unit))
    u = unit[o]
    rk = pd.Series(u).groupby(u).cumcount().values
    m = np.zeros(len(T), bool)
    m[o[rk < k_by_unit[u]]] = True
    return m


def q1_lanes(T, unit):
    """lanes a-d inside units (unit = zeros for pooled). returns masks and the unit-level c"""
    rng = np.random.default_rng(SEED)
    tie = rng.random(len(T))
    n_u = np.bincount(unit)
    s_u = np.bincount(unit, weights=T.ai_silent.values.astype(float))
    k_u = s_u.astype(int)                    # = round(c_u * n_u): the AI-silent count
    a = T.ai_silent.values.copy()
    b = rank_take(T, k_u, unit, tie)
    med = pd.Series(T.risk.values).groupby(unit).transform("median").values
    c = a & (T.risk.values < med)
    rnd = np.random.default_rng(SEED).random(len(T))
    o = np.lexsort((rnd, unit))
    u = unit[o]
    rk = pd.Series(u).groupby(u).cumcount().values
    d = np.zeros(len(T), bool)
    d[o[rk < k_u[u]]] = True
    return {"a_ai_silent": a, "b_record": b, "c_combined": c, "d_random": d}, n_u, k_u


def eval_lanes(T, lanes, codes, W):
    G = W.shape[1]
    fb, f = T.fb.values, T.fail.values
    names = ["population"] + list(lanes)
    masks = [np.ones(len(T), bool)] + [lanes[n] for n in lanes]
    cols = []
    for m in masks:
        cols += [m & fb, m & f, m]
    M = np.column_stack([np.bincount(codes, weights=c.astype(float), minlength=G) for c in cols])
    s, WB = M.sum(0), W.astype(np.float64) @ M
    out, rate, br = {}, {}, {}
    for i, n in enumerate(names):
        rate[n] = s[3 * i + 1] / s[3 * i] if s[3 * i] else np.nan
        br[n] = div(WB[:, 3 * i + 1], WB[:, 3 * i])
        out[n] = {"n_prs": int(s[3 * i + 2]), "n_feedback": int(s[3 * i]), "n_fail": int(s[3 * i + 1]),
                  "fail_rate": r4(rate[n]), "ci95": ci(br[n])}
    dif = {}
    for a, b_ in [("a_ai_silent", "population"), ("b_record", "a_ai_silent"), ("c_combined", "a_ai_silent"),
                  ("c_combined", "b_record"), ("d_random", "population"), ("b_record", "population")]:
        dif[f"{a}_minus_{b_}"] = {"diff": r4(rate[a] - rate[b_]), "ci95": ci(br[a] - br[b_])}
    return out, dif


def q1(T, Wcache):
    res = {}
    N = len(T)
    res["population"] = {"n_prs": N, "n_fail": int(T.fail.sum()), "n_repos": int(T.repo_url.nunique()), "n_owners": int(T.owner.nunique()),
                         "c_ai_silent_share": r4(T.ai_silent.mean())}
    res["c_by_reviewer_type"] = {t: {"prs_reviewed_by_type": int(T[f"rev_{t}"].sum()),
                                     "share_type_silent": r4(T.loc[T[f"rev_{t}"], f"silent_{t}"].mean()) if T[f"rev_{t}"].any() else None}
                                 for t in ["same_vendor", "other_vendor", "independent"]}
    for key, unitcol, clus in [("pooled", None, "repo_url"), ("within_owner", "owner", "owner"), ("within_repository", "repo_url", "repo_url")]:
        if unitcol is None:
            U = T
            unit = np.zeros(len(U), int)
        else:
            sz = T.groupby(unitcol)[unitcol].transform("size")
            U = T[sz.values >= MIN_UNIT].reset_index(drop=True)
            unit = pd.factorize(U[unitcol], sort=True)[0]
        lanes, n_u, k_u = q1_lanes(U, unit)
        codes = pd.factorize(U[clus], sort=True)[0]
        G = int(codes.max()) + 1
        W = Wcache.setdefault((key, G), mkW(G))
        out, dif = eval_lanes(U, lanes, codes, W)
        blk = {"units": int(len(n_u)) if unitcol else 1, "unit_min_prs": MIN_UNIT if unitcol else None, "prs": int(len(U)),
               "bootstrap_cluster": clus, "n_clusters": G, "lanes": out, "differences": dif,
               "lane_c_target_prs": int(k_u.sum()), "combined_lane_size": int(lanes["c_combined"].sum()),
               "record_lane_from_ineligible_history": int((lanes["b_record"] & (U.dep_fb.values < KMIN)).sum()),
               "overlap_record_and_ai_silent": int((lanes["b_record"] & lanes["a_ai_silent"]).sum())}
        if key == "pooled":
            ex = U.ai_silent.values & U.noissue_any_silent.values
            o2, _ = eval_lanes(U, {"a_ai_silent": lanes["a_ai_silent"], "b_record": lanes["b_record"], "c_combined": lanes["c_combined"],
                                   "d_random": lanes["d_random"], "explicit_noissue": ex}, codes, W)
            blk["secondary_explicit_noissue_ai_silent"] = o2["explicit_noissue"]
            c5 = lanes["a_ai_silent"] & (U.risk.values < np.median(U.risk.values)) & (U.dep_fb.values >= KMIN)
            o3, _ = eval_lanes(U, {"a_ai_silent": lanes["a_ai_silent"], "b_record": lanes["b_record"], "c_combined": c5,
                                   "d_random": lanes["d_random"]}, codes, W)
            blk["variant_combined_requires_5_prior_feedback_prs"] = o3["c_combined"]
            # added after the test (exploratory, see changes_after_test): record lane sized to the combined lane
            tie = np.random.default_rng(SEED).random(len(U))
            b2 = rank_take(U, np.array([int(lanes["c_combined"].sum())]), unit, tie)
            o4, d4 = eval_lanes(U, {"a_ai_silent": lanes["a_ai_silent"], "b_record": b2, "c_combined": lanes["c_combined"],
                                    "d_random": lanes["d_random"]}, codes, W)
            blk["exploratory_record_lane_at_combined_lane_size"] = {"lane": o4["b_record"], "c_combined_minus_this_lane": d4["c_combined_minus_b_record"]}
        res[key] = blk
    return res


def q1_unconditional(T):
    """secondary: lanes on every AI-reviewed test PR (with or without feedback); failure rate among lane PRs with feedback"""
    unit = np.zeros(len(T), int)
    lanes, _, k_u = q1_lanes(T, unit)
    codes = pd.factorize(T.repo_url, sort=True)[0]
    W = mkW(int(codes.max()) + 1)
    out, dif = eval_lanes(T, lanes, codes, W)
    return {"prs": int(len(T)), "c_ai_silent_share": r4(T.ai_silent.mean()), "feedback_rate": r4(T.fb.mean()),
            "feedback_rate_ai_silent": r4(T.fb[T.ai_silent].mean()), "lanes": out, "differences": dif}


# ------------------------------------------------------------------ Q2 -----------------------------------------------
def h4(Q):
    """Q: PRs reviewed by S and O in the window, with feedback. Discordant-pair difference with repo-cluster bootstrap"""
    s_only = (~Q.S_raised & Q.O_raised).values
    o_only = (Q.S_raised & ~Q.O_raised).values
    f = Q.fail.values
    out = {"prs_S_and_O": int(len(Q)), "n_fail_all": int(f.sum()),
           "S_silent_O_raised": {"n": int(s_only.sum()), "n_fail": int((s_only & f).sum())},
           "O_silent_S_raised": {"n": int(o_only.sum()), "n_fail": int((o_only & f).sum())},
           "both_silent": {"n": int((~Q.S_raised & ~Q.O_raised).sum()), "n_fail": int(((~Q.S_raised & ~Q.O_raised).values & f).sum())},
           "both_raised": {"n": int((Q.S_raised & Q.O_raised).sum()), "n_fail": int(((Q.S_raised & Q.O_raised).values & f).sum())}}
    if s_only.sum() == 0 or o_only.sum() == 0:
        out.update({"diff": None, "ci95": [None, None]})
        return out
    codes = pd.factorize(Q.repo_url, sort=True)[0]
    G = int(codes.max()) + 1
    M = np.column_stack([np.bincount(codes, weights=x.astype(float), minlength=G) for x in [s_only, s_only & f, o_only, o_only & f]])
    s, WB = M.sum(0), mkW(G).astype(np.float64) @ M
    ra, rb = s[1] / s[0], s[3] / s[2]
    out["S_silent_O_raised"]["fail_rate"] = r4(ra)
    out["O_silent_S_raised"]["fail_rate"] = r4(rb)
    for k in ["both_silent", "both_raised"]:
        out[k]["fail_rate"] = r4(out[k]["n_fail"] / out[k]["n"]) if out[k]["n"] else None
    d = div(WB[:, 1], WB[:, 0]) - div(WB[:, 3], WB[:, 2])
    out.update({"diff": r4(ra - rb), "ci95": ci(d), "n_repos": G, "n_discordant": int(s_only.sum() + o_only.sum()),
                "bootstrap_draws_estimable": int(np.isfinite(d).sum())})
    return out


def fe_lpm(y, X, names, g):
    """OLS of y on X with repository fixed effects absorbed (within transformation); CR1 SEs clustered by repository"""
    Z = pd.DataFrame(np.column_stack([y, X]).astype(float))
    Z = Z.values - Z.groupby(g).transform("mean").values
    multi = pd.Series(g).map(pd.Series(g).value_counts()).values >= 2
    Z, gg = Z[multi], g[multi]
    yt, Xt = Z[:, 0], Z[:, 1:]
    keep = Xt.std(0) > 1e-12
    keep[0] = True
    Xt = Xt[:, keep]
    nm = [n for n, k in zip(names, keep) if k]
    XtX = Xt.T @ Xt
    K = np.linalg.matrix_rank(XtX)
    Xi = np.linalg.pinv(XtX)
    beta = Xi @ Xt.T @ yt
    u = yt - Xt @ beta
    codes = pd.factorize(gg)[0]
    G = int(codes.max()) + 1
    S = np.zeros((G, Xt.shape[1]))
    np.add.at(S, codes, Xt * u[:, None])
    N = len(yt)
    V = Xi @ (S.T @ S) @ Xi * (G / (G - 1)) * ((N - 1) / (N - K))
    se = float(np.sqrt(V[0, 0]))
    return {"coef_same_vendor": r4(beta[0]), "se_cluster_repo": r4(se), "ci95": [r4(beta[0] - 1.96 * se), r4(beta[0] + 1.96 * se)],
            "n_pairs_used": int(N), "n_repos_used": G, "n_params_non_absorbed": int(K), "regressors": nm}


def h5(X):
    """X: silent (PR, vendor reviewer) pairs with feedback; fail ~ same_vendor + reviewer FE + product FE + repo FE"""
    out = {"pairs": int(len(X)), "pairs_same_vendor": int(X.same_vendor.sum()), "n_fail": int(X.fail.sum()),
           "fail_rate_same_vendor_silent": r4(X.fail[X.same_vendor].mean()), "fail_rate_other_silent": r4(X.fail[~X.same_vendor].mean())}
    revs = sorted(X.user.unique())
    prods = sorted(X.agent.unique())
    cols = [X.same_vendor.values.astype(float)] + [(X.user == r).values.astype(float) for r in revs[1:]] + [(X.agent == p).values.astype(float) for p in prods[1:]]
    names = ["same_vendor"] + [f"rev:{r}" for r in revs[1:]] + [f"prod:{p}" for p in prods[1:]]
    out["fe"] = fe_lpm(X.fail.values.astype(float), np.column_stack(cols), names, pd.factorize(X.repo_url)[0])
    return out


def informativeness(X):
    """X: (PR, vendor reviewer) pairs reviewed in the window, with feedback. Within-repository AUC of n_inline for failure,
    own-vendor PRs vs other PRs; Delta = own - other; pooled with inverse-variance weights (repo-cluster bootstrap)"""
    codes = pd.factorize(X.repo_url, sort=True)[0]
    G = int(codes.max()) + 1
    W = mkW(G).astype(np.float64)

    def parts(m):
        d = pd.DataFrame({"r": codes[m], "s": X.n_inline.values[m], "y": X.fail.values[m]})
        d["rk"] = d.groupby("r").s.rank(method="average")
        pos = d[d.y]
        npos = np.bincount(pos.r, minlength=G).astype(float)
        nneg = np.bincount(d[~d.y].r, minlength=G).astype(float)
        U = np.bincount(pos.r, weights=pos.rk, minlength=G) - npos * (npos + 1) / 2
        return U, npos * nneg, int(len(d)), int(d.y.sum())
    per, deltas_b, ws = {}, {}, {}
    for v in VENDOR:
        own = (X.user == v).values & X.same_vendor.values
        oth = (X.user == v).values & ~X.same_vendor.values
        Uo, Po, no, fo = parts(own)
        Ux, Px, nx, fx = parts(oth)
        r = {"own": {"pairs": no, "fails": fo, "within_repo_pairs": int(Po.sum())}, "other": {"pairs": nx, "fails": fx, "within_repo_pairs": int(Px.sum())}}
        if Po.sum() > 0 and Px.sum() > 0 and fo >= 5 and fx >= 5 and v != "gemini-code-assist[bot]":
            ao, ax = Uo.sum() / Po.sum(), Ux.sum() / Px.sum()
            bo, bx = div(W @ Uo, W @ Po), div(W @ Ux, W @ Px)
            db = bo - bx
            var = np.nanvar(db)
            r["own"].update({"auc": r4(ao), "ci95": ci(bo)})
            r["other"].update({"auc": r4(ax), "ci95": ci(bx)})
            r["delta"] = {"delta": r4(ao - ax), "ci95": ci(db), "var_bootstrap": float(var)}
            if var > 0:
                deltas_b[v], ws[v] = (ao - ax, db), 1 / var
        else:
            r["excluded"] = "too few failures or within-repository pairs (min 5 failures each side), or Jules (prereg)"
        per[v] = r
    out = {"per_reviewer": per}
    if ws:
        wsum = sum(ws.values())
        est = sum(ws[v] * deltas_b[v][0] for v in ws) / wsum
        bb = sum(ws[v] * deltas_b[v][1] for v in ws) / wsum
        se = 1 / np.sqrt(wsum)
        out["pooled_delta"] = {"delta": r4(est), "ci95_inverse_variance": [r4(est - 1.96 * se), r4(est + 1.96 * se)],
                               "ci95_bootstrap_fixed_weights": ci(bb), "reviewers": list(ws),
                               "weights": {v: r4(ws[v] / wsum) for v in ws}}
    return out


# ------------------------------------------------------------------ one configuration --------------------------------
def run_config(name, lab, window, no_notice, E, L, risk, depfb, pairs, nocommit, Wcache):
    fbc, flc = LABELS[lab]
    X = pairs[window]
    if no_notice:
        X = X[~X.notice_only]
    X = X.copy()
    D = pr_level(X)
    F = E[["id", "agent", "repo_url", "owner", "created_t"]].copy()
    F["fb"] = L[fbc].values
    F["fail"] = L[flc].values & F.fb.values
    F["risk"] = risk
    F["dep_fb"] = depfb
    F = F.merge(D, left_on="id", right_index=True, how="inner")
    res = {"label": lab, "feedback_column": fbc, "failure_column": flc, "window": window, "service_notices_dropped": no_notice}
    # Q1
    test = F[F.created_t >= CUTOFF].reset_index(drop=True)
    allt = E[E.created_t >= CUTOFF]
    T = test[test.fb].reset_index(drop=True)
    res["q1_coverage"] = {"test_closed_prs": int(len(allt)), "test_closed_prs_with_feedback": int(L[fbc].values[E.created_t.values >= CUTOFF].sum()),
                          "ai_reviewed_test_prs": int(len(test)), "ai_reviewed_with_feedback": int(len(T)),
                          "ai_review_coverage_of_feedback_prs": r4(len(T) / max(L[fbc].values[E.created_t.values >= CUTOFF].sum(), 1)),
                          "ai_review_coverage_of_all_test_prs": r4(len(test) / len(allt))}
    res["q1"] = q1(T, Wcache)
    res["q1_unconditional_secondary"] = q1_unconditional(test)
    # Q2
    Q = F[F.S_reviewed & F.O_reviewed]
    res["q2_population"] = {"prs_S_and_O_all": int(len(Q)), "with_feedback": int(Q.fb.sum())}
    Qf = Q[Q.fb].reset_index(drop=True)
    res["h4"] = h4(Qf)
    res["h4_per_product"] = {a: h4(d.reset_index(drop=True)) for a, d in Qf.groupby("agent")}
    res["h4_per_product"]["Devin"]["note"] = "devin-ai-integration[bot] is both the same vendor and the same account on Devin PRs" if "Devin" in res["h4_per_product"] else None
    res["h4_excluding_devin"] = h4(Qf[Qf.agent != "Devin"].reset_index(drop=True))
    nc = nocommit[window]
    keep = Qf.id.map(nc.no_commit_after).fillna(True).astype(bool).values      # PRs with no flag have no commit-after question
    disc = (Qf.S_raised != Qf.O_raised).values
    in_tl = Qf.id.map(nc.in_timeline).fillna(True).astype(bool).values
    res["h4_no_commit_after_first_flag"] = h4(Qf[keep & in_tl].reset_index(drop=True))
    res["h4_no_commit_after_first_flag"]["discordant_prs_dropped_commit_after_or_unknown"] = int((disc & ~(keep & in_tl)).sum())
    Y = X.merge(F[["id", "fb", "fail"]], left_on="pr_id", right_on="id")
    Y = Y[Y.fb & Y.is_vendor]
    res["h5"] = h5(Y[~Y.raised].reset_index(drop=True))
    res["h5_excluding_devin_same_account"] = h5(Y[~Y.raised & ~Y.same_account].reset_index(drop=True))
    res["informativeness"] = informativeness(Y.reset_index(drop=True))
    # hypotheses
    P = res["q1"]["pooled"]["differences"]
    h = {"H1_ai_silent_lane_below_population": {**P["a_ai_silent_minus_population"], "verdict": verdict(*P["a_ai_silent_minus_population"]["ci95"], -1)},
         "H2_record_lane_below_ai_silent_lane": {**P["b_record_minus_a_ai_silent"], "verdict": verdict(*P["b_record_minus_a_ai_silent"]["ci95"], -1)},
         "H3_combined_below_both": {"c_minus_a": P["c_combined_minus_a_ai_silent"], "c_minus_b": P["c_combined_minus_b_record"],
                                    "verdict": "supported (both CIs exclude 0 below)" if (verdict(*P["c_combined_minus_a_ai_silent"]["ci95"], -1).startswith("supported")
                                                                                         and verdict(*P["c_combined_minus_b_record"]["ci95"], -1).startswith("supported"))
                                    else "not supported"},
         "H4_same_vendor_silent_passes_fail_more": {"diff": res["h4"]["diff"], "ci95": res["h4"]["ci95"], "n_discordant": res["h4"].get("n_discordant"),
                                                    "verdict": verdict(*res["h4"]["ci95"], +1)},
         "H5_same_vendor_coefficient_positive": {"coef": res["h5"]["fe"]["coef_same_vendor"], "ci95": res["h5"]["fe"]["ci95"],
                                                 "verdict": verdict(*res["h5"]["fe"]["ci95"], +1)}}
    for k in ["within_owner", "within_repository"]:
        d = res["q1"][k]["differences"]
        h[f"H1_{k}"] = {**d["a_ai_silent_minus_population"], "verdict": verdict(*d["a_ai_silent_minus_population"]["ci95"], -1)}
        h[f"H2_{k}"] = {**d["b_record_minus_a_ai_silent"], "verdict": verdict(*d["b_record_minus_a_ai_silent"]["ci95"], -1)}
    hn = res["h4_no_commit_after_first_flag"]
    h["H4_rerun_no_commit_after_first_flag"] = {"diff": hn["diff"], "ci95": hn["ci95"], "n_discordant": hn.get("n_discordant"), "verdict": verdict(*hn["ci95"], +1)}
    res["hypotheses"] = h
    return res


# ================================================================== main =============================================
def main():
    signals_only = "--signals-only" in sys.argv
    prev = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
    plog = prev.get("protocol_log", [])
    E = load_prs()
    rv, pairs, counts = build_signals(E)
    log("signals built", counts)
    sc = signal_counts(pairs, E)
    flagged = set(pairs["preclose"][pairs["preclose"].raised].pr_id) | set(pairs["24h"][pairs["24h"].raised].pr_id)
    tl, tlchk = load_timeline(flagged)
    integ, nocommit = integration(pairs, tl)
    del tl
    log("integration check built")
    sig = {"listed_vendor_reviewers": VENDOR, "listed_independent_reviewers": INDEP, "windows": WINDOWS,
           "noissue_phrases": NOISSUE, "service_notice_regex": NOTICE, "nobot_token_regex": NOBOT,
           "definitions": {"reviewed": "at least one review row (pr_reviews) by the reviewer, submitted in the window",
                           "raised_something": "at least one top-level inline comment (in_reply_to_id null) under one of the reviewer's reviews, "
                                               "created in the window, or a CHANGES_REQUESTED review in the window",
                           "silent": "reviewed and raised nothing", "ai_silent": "every listed reviewer that reviewed the PR in the window was silent",
                           "first_flag": "earliest inline comment or CHANGES_REQUESTED review in the window"},
           "row_counts": counts, "counts_by_window": sc, "timeline_check": tlchk, "integration_check": integ}
    sig_hash = hashlib.md5(json.dumps(sc, sort_keys=True, default=str).encode()).hexdigest()
    if signals_only:
        plog.append({"utc": utc(), "event": "stage 1: all reviewer signals built and logged (counts only); no outcome or label file read",
                     "signal_counts_md5": sig_hash})
        json.dump({"status": "signals logged; outcomes not yet joined", "prereg": PREREG, "signals": sig, "protocol_log": plog},
                  open(OUTF, "w"), indent=1, default=str)
        log("stage 1 written")
        return
    plog.append({"utc": utc(), "event": "stage 2 run: signals rebuilt", "signal_counts_md5": sig_hash,
                 "matches_stage1_log": any(e.get("signal_counts_md5") == sig_hash for e in plog if "stage 1" in e.get("event", ""))})
    L, labchk = labels(E)
    plog.append({"utc": utc(), "event": "outcomes joined (clean_labels.parquet, fail_items.parquet)"})
    log("labels", labchk)
    recs, rchk = {}, {}
    for lab in ["other", "any", "third", "other_nobot"]:
        fbc, flc = LABELS[lab]
        risk, depfb, P = records(E, L[fbc].values, L[flc].values)
        recs[lab] = (risk, depfb)
        if lab == "any":
            rchk["dep_counts_any_label_max_abs_diff_vs_cached_e4"] = float(max(np.abs(P[c].values - E[c].values).max() for c in ["dep_n", "dep_merged", "dep_fb", "dep_fail"]))
    log("records built", rchk)
    out = {}
    Wcache = {}
    for name, lab, w, nn in CONFIGS:
        out[name] = run_config(name, lab, w, nn, E, L, recs[lab][0], recs[lab][1], pairs, nocommit, Wcache)
        log("config", name, json.dumps({k: v.get("verdict") for k, v in out[name]["hypotheses"].items()}))
    plog.append({"utc": utc(), "event": "all estimates computed"})
    files = [f"{CACHE}/e4_features.parquet", f"{CACHE}/clean_labels.parquet", f"{CACHE}/fail_items.parquet", f"{RAW}/pr_reviews.parquet",
             f"{RAW}/pr_review_comments.parquet", f"{RAW}/pr_timeline.parquet"]
    res = {"status": "complete", "prereg": PREREG, "data_md5": {f: md5(f) for f in files},
           "implementation_choices": IMPLEMENTATION_CHOICES, "signals": sig, "label_checks": labchk, "record_checks": rchk,
           "config": {"bootstrap_draws": B, "seed": SEED, "test_cutoff": "2025-10-01", "record_min_prior_feedback": KMIN,
                      "unit_min_prs": MIN_UNIT, "pseudo_count_A": A, "configs": [list(c) for c in CONFIGS]},
           "results": out, "summary": {k: v["hypotheses"] for k, v in out.items()},
           "protocol_log": plog, "runtime_seconds": round(time.time() - T0, 1), "changes_after_test": CHANGES_AFTER_TEST}
    json.dump(res, open(OUTF, "w"), indent=1, default=str)
    log("written", OUTF)


IMPLEMENTATION_CHOICES = [
    "Population universe: closed agent PRs in data/cache/E/e4_features.parquet (Study E's closed-PR frame). PR author = its 'user' column.",
    "Reviewer attribution: inline comments are attributed to the reviewer who submitted the review they belong to (join on "
    "pull_request_review_id). Copilot's reviewer posts inline comments under the login 'Copilot'; this join assigns them to "
    "copilot-pull-request-reviewer[bot].",
    "Windows: primary = review submitted_at / inline created_at in [PR created, PR created + 24h], taken literally (not cut at "
    "PR close); secondary = [PR created, PR closed].",
    "'Reviewed' is taken literally: any review row counts, including service notices (errors, 'unable to review', ended trials, "
    "disabled or skipped reviews). A sensitivity configuration (sens_no_service_notices) drops reviewer-PR pairs whose in-window "
    "review rows are all service notices (fixed regex, logged).",
    "Record score: E5's dep_risk = smoothed deployment failure rate - 0.5 x smoothed merge rate (A=2 toward all-closed-PR rates), "
    "prior counts from PRs that closed strictly before the focal PR opened (track_record.prior_counts). As in robustness_lanes.py, "
    "the record is rebuilt on the label being evaluated (fail_other_nobot uses its own record).",
    "Record lane (b): the k = (number of AI-silent PRs) lowest-risk PRs, drawn first from PRs whose deployment has >= 5 prior PRs "
    "with feedback (E5's headline eligibility), then from the rest if the eligible pool is too small; ties broken by a uniform "
    "random key (seed 0). The number taken from outside the eligible pool is reported.",
    "Combined lane (c): sizing 'the best-record PRs among the AI-silent ones' to c always returns all AI-silent PRs (the AI-silent "
    "set has exactly c x N members), so the pre-registered fallback is used: AI-silent PRs whose dep_risk is below the population "
    "median; its size is reported. A variant that also requires >= 5 prior feedback PRs is reported.",
    "Random lane (d): k PRs by a uniform random key (seed 0).",
    "Within owner / within repository: lanes are formed inside each unit with >= 20 population PRs (c, record ranking, median and "
    "random draw all inside the unit) and pooled over units. Bootstrap clusters: owners for within-owner, repositories otherwise.",
    "Bootstrap: lanes held fixed; per-cluster sums reweighted with multinomial weights (2,000 draws, seed 0); a ratio of sums per "
    "draw; differences use the same draws.",
    "Q2 population: closed PRs of any period, reviewed in the window by the authoring product's vendor reviewer (S) and by >= 1 "
    "other listed reviewer (O, vendor of another product or independent), restricted to PRs with feedback on the label (failure "
    "rates are defined among PRs with feedback, as everywhere in Study E). Google_Jules PRs (S = gemini-code-assist[bot]) are "
    "kept in the pooled H4 and reported per product; gemini is excluded from the informativeness pool (prereg: too few).",
    "H5: pairs (PR, vendor reviewer) that reviewed in the window and were silent, PR with feedback. Repository FE absorbed by "
    "within-repository demeaning (singleton repositories drop out); reviewer and product dummies; CR1 cluster-robust SEs by "
    "repository; normal 95% interval. A variant drops the Devin same-account pairs.",
    "Informativeness: per vendor reviewer, within-repository AUC (Mann-Whitney within each repository, pooled over repositories) "
    "of its in-window inline-comment count for failure, on own-vendor PRs and on other PRs. Requires >= 5 failures on each side. "
    "Variance of Delta from the repository bootstrap (same draws for own and other); pooled Delta with inverse-variance weights; "
    "the CI is given both from the normal formula and from the bootstrap with the weights fixed.",
    "Integration check: pr_commits has no timestamps and timeline 'committed' events have none either. Commit times are bracketed "
    "by the nearest timestamped timeline events in file order (the timeline is chronological). A commit is after the flag if "
    "the timestamped event just before it is at or after the flag time; ambiguous commits are resolved by position relative to "
    "the flagged inline comment's original_commit_id when that commit is in the timeline. head_ref_force_pushed events count "
    "as new commits. 'Within 24h' point estimate: an after-flag commit whose lower time bound is within 24h; lower and upper "
    "bounds are reported.",
    "H4 re-run: discordant PRs whose first flag (any listed reviewer, in the window) has no commit that is after it or "
    "unresolved-ambiguous, and no force push after it; PRs missing from the timeline are dropped.",
    "fail_other_nobot: fb_other, and at least one non-self failure-flagged item (fail_items.parquet) that does not match the fixed "
    "token regex naming or quoting an AI reviewer. Bare agent handles (@copilot, @claude, @cursor, devin-ai-integration) are "
    "not tokens because on agent PRs they address the coding agent.",
    "Hypothesis verdicts: 'supported' when the 95% CI excludes 0 in the predicted direction; H3 needs both differences.",
]
CHANGES_AFTER_TEST = [
    {"utc": "2026-12-09T23:50Z", "change": "Added q1.pooled.exploratory_record_lane_at_combined_lane_size: the record lane re-sized "
     "to the combined lane's size, because the pre-registered combined lane (fallback rule) is about half the size of lanes a and b, "
     "so H3's comparison is not at equal coverage. Exploratory; H3's verdict is unchanged and still uses the pre-registered lanes."},
    {"utc": "2026-12-09T23:50Z", "change": "Added bootstrap_draws_estimable to every H4 block: draws in which one discordant cell "
     "has no PR are dropped from the percentile interval; with tiny cells (per-product) the interval is conditional on those draws."},
    {"utc": "2026-12-09T23:51Z", "change": "Fixed the protocol-log check 'matches_stage1_log': it was evaluated on the log without its "
     "last entry, so the first stage-2 entry (23:48:17Z) wrongly reads False although its signal-count md5 equals the stage-1 md5. "
     "No estimate is affected."},
]

if __name__ == "__main__":
    main()
