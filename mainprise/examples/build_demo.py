"""Demo: a Running Fix replayed on public data (AIDev, hao-li/AIDev) with a simulated verifiable holdout.

One large organisation's merged agent PRs in 2025-Q4 are treated as if an AI-approval lane had admitted them. A 10%
holdout is designated per month with fixed, published demo seeds (so anyone can re-derive it). Outcomes:
  - `fail`: Mainprise's metadata label (30-day revert / fix-forward / red main), computed from AIDev PR titles,
    references and commit SHAs. AIDev holds agent-authored PRs only, so reverts and fixes written by humans are invisible:
    a lower bound.
  - `audit_fail`: a stand-in for the human audit's verdict: Study E's author-aware failure label (`fail_other`, a failure
    reported in review by someone other than the PR's own account), read from the research cache.
  - `study_e_fail`: Study E's comment-based failure-report label (`fail_any`, the label whose precision and recall were
    measured), read from the research cache for every lane PR. It is the only outcome converted to defect units, with
    its own precision and recall and their source.
Comment text is read by the research pipeline only, never by Mainprise.

Inputs: data/raw/aidev/*.parquet and data/cache/E/clean_labels.parquet (both gitignored).
Outputs: mainprise/examples/running_fix_example.md and the verification inputs in mainprise/examples/demo/
(schedule.json, seeds.json, published.json, lane_prs.jsonl, designations.jsonl: public PR keys, merge times, agent
product names and u values only; no bodies, no account names). Other working JSONL goes to --work (not committed).
Run from the repo root: python mainprise/examples/build_demo.py [--org microsoft] [--work DIR]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
from mainprise import holdout, labels, ledger, report  # noqa: E402
from mainprise._util import extract_refs, write_jsonl  # noqa: E402

RAW = os.path.join(ROOT, "data/raw/aidev")
CACHE = os.path.join(ROOT, "data/cache/E")
OUT = os.path.join(ROOT, "mainprise/examples/running_fix_example.md")
DEMO = os.path.join(ROOT, "mainprise/examples/demo")
MONTHS = [("2025-10", "2025-10-01", "2025-11-01"), ("2025-11", "2025-11-01", "2025-12-01"),
          ("2025-12", "2025-12-01", "2026-01-01")]
SHARE = 0.10


def demo_seed(period: str) -> str:
    """Fixed demo seed (public, so NOT secret: a real deployment draws seeds with `commit-seed`)."""
    return hashlib.sha256(f"mainprise-demo-seed/{period}".encode()).hexdigest()


def _s(x):
    return x if isinstance(x, str) and x else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--org", default="microsoft")
    ap.add_argument("--work", default=os.environ.get("MAINPRISE_WORK", "/tmp/mainprise_demo"))
    a = ap.parse_args()
    os.makedirs(a.work, exist_ok=True)
    org = a.org

    pr = pd.read_parquet(f"{RAW}/pull_request.parquet",
                         columns=["id", "number", "title", "body", "agent", "user", "created_at", "merged_at", "repo_url"])
    pr = pr[pr.repo_url.str.split("/").str[-2] == org].copy()
    pr["repo"] = pr.repo_url.str.split("/").str[-2:].str.join("/")
    ids = pr.id.tolist()
    print(f"{org}: {len(pr)} agent PRs", file=sys.stderr)

    cm = pd.read_parquet(f"{RAW}/pr_commits.parquet", columns=["sha", "pr_id", "message"], filters=[("pr_id", "in", ids)])
    tl = pd.read_parquet(f"{RAW}/pr_timeline.parquet", columns=["pr_id", "event", "commit_id"],
                         filters=[("event", "==", "merged"), ("pr_id", "in", ids)])
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "state", "submitted_at"],
                         filters=[("pr_id", "in", ids)])
    merge_sha = tl.dropna(subset=["commit_id"]).groupby("pr_id").commit_id.last().to_dict()
    repo_of = pr.set_index("id").repo.to_dict()
    cm["refs"] = [extract_refs(m, repo_of[i]) for m, i in zip(cm.message, cm.pr_id)]   # messages dropped after this
    shas = cm.groupby("pr_id").sha.apply(list).to_dict()
    crefs = cm.groupby("pr_id").refs.apply(lambda s: sorted({r for x in s for r in x})).to_dict()
    revs = {k: [{c: _s(v) for c, v in d.items()} for d in g[["user", "user_type", "state", "submitted_at"]].to_dict("records")]
            for k, g in rv.groupby("pr_id")}

    recs = []
    for r in pr.itertuples(index=False):
        refs = sorted(set(extract_refs(r.body, r.repo)) | set(crefs.get(r.id, [])))    # body dropped after this
        recs.append({"repo": r.repo, "number": int(r.number), "title": r.title or "", "author": r.user,
                     "agent": r.agent if isinstance(r.agent, str) else None, "created_at": _s(r.created_at), "merged_at": _s(r.merged_at),
                     "merge_commit_sha": merge_sha.get(r.id), "commit_shas": shas.get(r.id, []), "refs": refs,
                     "reviews": revs.get(r.id, []), "_id": int(r.id)})
    as_of = str(pr.created_at.max())
    write_jsonl(os.path.join(a.work, "prs.jsonl"), recs)

    # lane: merged agent PRs of the org in the quarter (as if an AI-approval lane admitted them)
    t0, t1 = holdout.to_ts(MONTHS[0][1] + "T00:00:00Z"), holdout.to_ts(MONTHS[-1][2] + "T00:00:00Z")
    lane = [p for p in recs if p["merged_at"] and t0 <= holdout.to_ts(p["merged_at"]) < t1]
    seeds = {m: demo_seed(m) for m, _, _ in MONTHS}
    sched_d = holdout.seal_dict({"periods": [
        {"id": m, "start": s + "T00:00:00Z", "end": e + "T00:00:00Z", "share": SHARE, "cap": None, "beacon": None,
         "commitment": holdout.commitment(seeds[m])} for m, s, e in MONTHS]})
    sch = holdout.Schedule.from_dict(sched_d)
    published = {p.id: p.config_hash for p in sch.periods}
    des = holdout.designate(lane, sch, seeds, require_config_hash=True)
    lane_min = [{"repo": p["repo"], "number": p["number"], "merged_at": p["merged_at"], "agent": p["agent"]}
                for p in sorted(lane, key=lambda p: (p["merged_at"], p["repo"], p["number"]))]
    assert holdout.verify_designations(des, sch, seeds, prs=lane_min, published=published) == []
    os.makedirs(DEMO, exist_ok=True)
    with open(os.path.join(DEMO, "schedule.json"), "w", encoding="utf-8") as f:
        json.dump(sched_d, f, indent=1, sort_keys=True)
        f.write("\n")
    for name, obj in (("seeds.json", seeds), ("published.json", published)):
        with open(os.path.join(DEMO, name), "w", encoding="utf-8") as f:
            json.dump(obj, f, indent=1, sort_keys=True)
            f.write("\n")
    write_jsonl(os.path.join(DEMO, "lane_prs.jsonl"), lane_min)
    write_jsonl(os.path.join(DEMO, "designations.jsonl"), des)

    labs = labels.label_prs(recs, as_of=as_of)
    write_jsonl(os.path.join(a.work, "labels.jsonl"), labs)

    # research labels from the Study E cache (comment text read by the research pipeline, not by Mainprise)
    cl = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id", "fb_any", "fail_any", "fail_other"]).set_index("id")
    id_of = {holdout.pr_key(p["repo"], p["number"]): p["_id"] for p in recs}

    def col(k, c):
        v = cl[c].get(id_of[k])
        return False if v is None else bool(v)
    # stand-in audit verdicts for designated PRs: Study E's fail_other
    audits = [{"key": d["key"], "audited": True, "audit_fail": col(d["key"], "fail_other")} for d in des if d["designated"]]
    write_jsonl(os.path.join(a.work, "audits.jsonl"), audits)
    rows = [dict(d, study_e_fail=col(d["key"], "fail_any")) for d in des]
    agree = sum(col(d["key"], "fail_any") == col(d["key"], "fail_other") for d in des)
    no_fb = sum(not col(d["key"], "fb_any") for d in des)

    L = ledger.build_ledger(lane)
    ai = {x.lower() for x in ledger.DEFAULT_AI_REVIEWERS}
    banner = (
        "**REPLAY ON PUBLIC DATA WITH A SIMULATED HOLDOUT.** No organisation ran this lane or this audit. "
        f"The merged agent PRs of the `{org}` organisation in the public AIDev dataset (hao-li/AIDev), "
        "October to December 2025, are treated as if an AI-approval lane had admitted them. The 10% holdout uses fixed, "
        "published demo seeds, so it is verifiable but was never secret. `audit_fail` is a stand-in for a human audit: "
        "a failure reported in review by someone other than the PR's own account. `study_e_fail` is Study E's "
        "comment-based failure-report label (any non-bot account). Both were read from comment text by the research "
        "pipeline, not by Mainprise. AIDev holds agent-authored PRs only, so reverts and fix-forwards written by "
        "humans are invisible and the `fail` label is a lower bound. No CI statuses are available, so red main was not "
        "computed, and no main-branch commit list is available, so reverts pushed straight to main are not seen.")
    rel = "mainprise/examples/demo"
    verify_cmd = (f"python -m mainprise designate --schedule {rel}/schedule.json --seeds {rel}/seeds.json "
                  f"--verify {rel}/designations.jsonl --prs {rel}/lane_prs.jsonl --published {rel}/published.json")
    validation = dict(labels.STUDY_E_COMMENT_LABEL)
    validation["source"] = (validation["source"] + ". Measured on closed PRs with human feedback; here it is applied "
                            f"to all lane PRs, {no_fb:,} of which had no human feedback (an assumption)")
    md = report.build(rows, labs, audits, outcomes=("fail", "audit_fail", "study_e_fail"),
                      units={"audit_fail": "audit units (stand-in): a failure reported in review by someone other than "
                                           "the PR's own account",
                             "study_e_fail": "research label units: a failure reported in review comments by any "
                                             "non-bot account (Study E's comment label)"},
                      lane_name=f"{org} agent PRs, 2025-Q4 (replay)", schedule=sch, seeds_revealed=True,
                      as_of=as_of[:10], banner=banner, approvers=ledger.approvers_by_pr(lane), ai_reviewers=ai,
                      bot_accounts=ledger.bot_accounts(lane), ledger=L, defect_for="study_e_fail",
                      defect_validation=validation, verify_command=verify_cmd,
                      notes=["In this replay the lane is every merged agent PR of one organisation, not a real "
                             "approver's lane; its numbers are not an approver's escape rate. In the data, "
                             f"{100 * L['merges']['human_approved'] / max(L['merged_prs'], 1):.1f}% of these PRs had a "
                             "human approval; the replay ignores that.",
                             f"`audit_fail` (author-aware) and `study_e_fail` (any author) agree on {agree:,} of the "
                             f"{len(des):,} lane PRs here. Defect units are applied to `study_e_fail` only, because "
                             "its precision and recall were measured for that label.",
                             "The verification inputs are committed in mainprise/examples/demo/. The lane PR list "
                             "there comes from the same replay; an independent check re-enumerates it from AIDev."])
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(md)
    print(json.dumps({"lane_prs": len(des), "designated": sum(d["designated"] for d in des), "no_feedback": no_fb,
                      "agree_fail_any_fail_other": agree, "out": OUT}), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
