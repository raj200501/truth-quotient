"""Study E robustness: who wrote the "human" failure report?

extract.py's comment says human feedback excludes the PR author and bots, but its filter removes only bots. On agent PRs
the PR's own account is often the agent itself (local agents open PRs and post comments under the user's login) or the
operator steering it, and many Copilot failure comments are instructions addressed to "@copilot". This script rebuilds
the feedback and failure labels with explicit authorship, using the same FAILREPORT regex and bot filter:

  any     every human (non-bot) review, comment and inline comment; reproduces extract.py
  other   excludes items written by the PR's own user account
  third   also excludes items that address a coding agent (pre-registered handle list in E7_PREREG.md):
          a report from an independent human reviewer, not part of the operator-agent loop

For each variant: fb_<v> (any feedback item) and fail_<v> (fb_<v> and a failure-flagged item). Also per PR:
n_fail_items_self / _addressed / _third, and a table of every failure-flagged item for annotation.
Outputs: data/cache/E/clean_labels.parquet, data/cache/E/fail_items.parquet, results/clean_label.json
"""
import json, os, re, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from extract import FAILREPORT, BOT_USER, flags, RAW  # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
OUTR = os.path.join(ROOT, "results")
CACHE = "data/cache/E"
AGENT_MENTION = re.compile(r"@(?:copilot|claude|codex|chatgpt-codex-connector|cursor|devin|devin-ai-integration|jules|google-labs-jules|gemini|openhands)(?:\[bot\])?\b", re.I)
CUTOFF = int(pd.Timestamp("2025-10-01", tz="UTC").timestamp())


def tag(items, pr_user):
    items = items[(items.user_type == "User") & ~items.user.fillna("").str.contains(BOT_USER)].copy()
    items["self"] = items.user.fillna("").str.lower().values == items.pr_id.map(pr_user).fillna("\0").str.lower().values
    items["addressed"] = items.body.fillna("").str.contains(AGENT_MENTION)
    items["failflag"] = flags(items.body, FAILREPORT)
    return items


if __name__ == "__main__":
    pr = pd.read_parquet(f"{RAW}/pull_request.parquet", columns=["id", "number", "agent", "user", "repo_url", "state", "created_at"])
    pr["pull_request_url"] = pr.repo_url.str.rstrip("/") + "/pulls/" + pr.number.astype(str)
    pr_user = pr.set_index("id").user
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "body", "submitted_at"]).rename(columns={"submitted_at": "created_at"})
    cm = pd.read_parquet(f"{RAW}/pr_comments.parquet", columns=["pr_id", "user", "user_type", "body", "created_at"])
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["user", "user_type", "body", "pull_request_url", "created_at"])
    rc = rc.merge(pr[["id", "pull_request_url"]].rename(columns={"id": "pr_id"}), on="pull_request_url", how="inner").drop(columns="pull_request_url")
    items = pd.concat([tag(rv, pr_user).assign(source="review"), tag(cm, pr_user).assign(source="comment"), tag(rc, pr_user).assign(source="inline")],
                      ignore_index=True)
    items["third"] = ~items.self & ~items.addressed

    g = items.groupby("pr_id")
    lab = pd.DataFrame({
        "fb_any": g.size() > 0,
        "fail_any": g.failflag.any(),
        "fb_other": g.self.apply(lambda s: (~s).any()),
        "fail_other": items[~items.self].groupby("pr_id").failflag.any(),
        "fb_third": items[items.third].groupby("pr_id").size() > 0,
        "fail_third": items[items.third].groupby("pr_id").failflag.any(),
        "n_fail_items_self": items[items.failflag & items.self].groupby("pr_id").size(),
        "n_fail_items_addressed": items[items.failflag & ~items.self & items.addressed].groupby("pr_id").size(),
        "n_fail_items_third": items[items.failflag & items.third].groupby("pr_id").size(),
    })
    lab = pr[["id"]].merge(lab, left_on="id", right_index=True, how="left")
    for c in [c for c in lab.columns if c.startswith(("fb_", "fail_"))]:
        lab[c] = lab[c].fillna(False).astype(bool)
    for c in [c for c in lab.columns if c.startswith("n_fail")]:
        lab[c] = lab[c].fillna(0).astype(int)
    for v in ["any", "other", "third"]:
        lab[f"fail_{v}"] = lab[f"fail_{v}"] & lab[f"fb_{v}"]
    lab.to_parquet(f"{CACHE}/clean_labels.parquet", index=False)
    fi = items[items.failflag][["pr_id", "source", "user", "self", "addressed", "created_at", "body"]]
    fi.to_parquet(f"{CACHE}/fail_items.parquet", index=False)

    # ---- summary on the Study E universe (closed PRs), overall and test period -----------------------------------
    X = pd.read_parquet(f"{CACHE}/e4_features.parquet", columns=["id", "agent", "created_t", "fail", "has_human_feedback", "c_assure"])
    X = X.merge(lab, on="id", how="left")
    chk = {"fb_any_equals_extract": float((X.fb_any == X.has_human_feedback).mean()), "fail_any_equals_extract": float((X.fail_any == X.fail).mean())}

    def block(D):
        out = {"n_prs": int(len(D))}
        for v in ["any", "other", "third"]:
            fb = D[f"fb_{v}"]
            out[v] = {"feedback_rate": round(float(fb.mean()), 4), "n_feedback": int(fb.sum()), "n_fail": int(D[f"fail_{v}"].sum()),
                      "fail_rate_given_feedback": round(float(D[f"fail_{v}"].sum() / max(fb.sum(), 1)), 4)}
        f = D[D.fail_any]
        out["among_failure_flagged_prs"] = {
            "n": int(len(f)),
            "only_self": round(float(((f.n_fail_items_self > 0) & (f.n_fail_items_addressed == 0) & (f.n_fail_items_third == 0)).mean()), 4),
            "any_addressed_to_agent": round(float((f.n_fail_items_addressed > 0).mean()), 4),
            "self_or_addressed_only": round(float((f.n_fail_items_third == 0).mean()), 4),
            "retained_by_third": round(float((f.n_fail_items_third > 0).mean()), 4)}
        out["per_agent"] = {a: {"fail_rate_any": round(float(d.fail_any.sum() / max(d.fb_any.sum(), 1)), 4),
                                "fail_rate_third": round(float(d.fail_third.sum() / max(d.fb_third.sum(), 1)), 4),
                                "feedback_rate_any": round(float(d.fb_any.mean()), 4), "feedback_rate_third": round(float(d.fb_third.mean()), 4),
                                "share_failflags_self_or_addressed_only": round(float((d[d.fail_any].n_fail_items_third == 0).mean()), 4) if d.fail_any.any() else None}
                            for a, d in D.groupby("agent")}
        return out

    res = {"definition": __doc__.split("\n\n")[1].strip(), "agent_mention_regex": AGENT_MENTION.pattern, "consistency_with_extract": chk,
           "all_closed": block(X), "test_period": block(X[X.created_t >= CUTOFF]),
           "n_items": {"human_items": int(len(items)), "fail_flagged": int(items.failflag.sum()),
                       "fail_flagged_self": int((items.failflag & items.self).sum()),
                       "fail_flagged_addressed_not_self": int((items.failflag & ~items.self & items.addressed).sum()),
                       "fail_flagged_third": int((items.failflag & items.third).sum())}}
    json.dump(res, open(os.path.join(OUTR, "clean_label.json"), "w"), indent=1)
    print(json.dumps({k: res[k] for k in ["consistency_with_extract", "n_items"]}, indent=1))
    print(json.dumps({k: v for k, v in res["test_period"].items() if k != "per_agent"}, indent=1))
    print(json.dumps(res["test_period"]["per_agent"], indent=1))
