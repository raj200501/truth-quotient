"""Demo: a Running Fix replayed on public data (AIDev, hao-li/AIDev) with a simulated verifiable holdout.

One large organisation's merged agent PRs in 2025-Q4 are treated as if an AI-approval lane had admitted them. A 10%
holdout is designated per month with fixed, published demo seeds (so anyone can re-derive it). Outcomes:
  - `fail`: Mainprise's metadata label (30-day revert / fix-forward / red main), computed from AIDev PR titles,
    references and commit SHAs. AIDev holds agent-authored PRs only, so reverts and fixes written by humans are invisible:
    a lower bound.
  - `audit_fail`: a stand-in for the human audit's verdict: Study E's author-aware failure label (`fail_other`, a failure
    reported in review by someone other than the PR's own account), read from the research cache.

Inputs: data/raw/aidev/*.parquet and data/cache/E/clean_labels.parquet (both gitignored).
Output: mainprise/examples/running_fix_example.md (committed); working JSONL goes to --work (not committed).
Run from the repo root: python mainprise/examples/build_demo.py [--org microsoft] [--work DIR]
"""
from __future__ import annotations

import argparse
import hashlib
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
    sch = holdout.Schedule.from_dict({"periods": [
        {"id": m, "start": s + "T00:00:00Z", "end": e + "T00:00:00Z", "share": SHARE,
         "commitment": holdout.commitment(seeds[m])} for m, s, e in MONTHS]})
    des = holdout.designate(lane, sch, seeds)
    assert holdout.verify_designations(des, sch, seeds) == []
    write_jsonl(os.path.join(a.work, "designations.jsonl"), des)

    labs = labels.label_prs(recs, as_of=as_of)
    write_jsonl(os.path.join(a.work, "labels.jsonl"), labs)

    # stand-in audit verdicts for designated PRs: Study E's fail_other (research cache)
    cl = pd.read_parquet(f"{CACHE}/clean_labels.parquet", columns=["id", "fail_other"]).set_index("id").fail_other
    id_of = {holdout.pr_key(p["repo"], p["number"]): p["_id"] for p in recs}
    audits = [{"key": d["key"], "audited": True, "audit_fail": bool(cl.get(id_of[d["key"]], False))}
              for d in des if d["designated"]]
    write_jsonl(os.path.join(a.work, "audits.jsonl"), audits)

    L = ledger.build_ledger(lane)
    ai = {x.lower() for x in ledger.DEFAULT_AI_REVIEWERS}
    banner = (
        "**REPLAY ON PUBLIC DATA WITH A SIMULATED HOLDOUT.** No organisation ran this lane or this audit. "
        f"The merged agent PRs of the `{org}` organisation in the public AIDev dataset (hao-li/AIDev), "
        "October to December 2025, are treated as if an AI-approval lane had admitted them. The 10% holdout uses fixed, "
        "published demo seeds, so it is verifiable but was never secret. `audit_fail` is a stand-in for a human audit: "
        "a failure reported in review by someone other than the PR's own account (the research label, read from "
        "comment text by the research pipeline, not by Mainprise). AIDev holds agent-authored PRs only, so reverts and "
        "fix-forwards written by humans are invisible and the `fail` label is a lower bound.")
    md = report.build(des, labs, audits, outcomes=("fail", "audit_fail"),
                      units={"audit_fail": "audit units (stand-in): a failure reported in review by someone other than "
                                           "the PR's own account"},
                      lane_name=f"{org} agent PRs, 2025-Q4 (replay)", schedule=sch, seeds_revealed=True,
                      as_of=as_of[:10], banner=banner, approvers=ledger.approvers_by_pr(lane), ai_reviewers=ai,
                      ledger=L, defect_for="audit_fail",
                      notes=["In this replay the lane is every merged agent PR of one organisation, not a real "
                             "approver's lane; its numbers are not an approver's escape rate. In the data, "
                             f"{100 * L['merges']['human_approved'] / max(L['merged_prs'], 1):.1f}% of these PRs had a "
                             "human approval; the replay ignores that.",
                             "Defect units are applied to the stand-in audit label because the 0.59 / 0.31 precision "
                             "and recall were measured for that research label."])
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(md)
    o = {e: sum(1 for d in des if d["designated"]) for e in ("designated",)}
    print({"lane_prs": len(des), **o, "label_fail_all_lane": sum(1 for x in labs if x["fail"] and x["key"] in
                                                                {d["key"] for d in des}), "out": OUT}, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
