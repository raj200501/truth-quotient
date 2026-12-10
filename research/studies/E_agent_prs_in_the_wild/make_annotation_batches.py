"""Build blind annotation batches to validate Study E's regex flags (claims in PR bodies; failure reports in human feedback)
and to label direct claim contradictions.

Sample: 400 closed agent PRs with human feedback, stratified by (regex assure / disclose / neither) x (regex failure report yes/no).
Annotators see the agent-written PR description and the human feedback, never the regex flags or merge outcome.
Outputs: data/cache/E/annot/in/batch_XX.md ; key -> $E_ANNOT_KEY (outside the repo)
"""
import json, os, random, re
import pandas as pd

KEY = os.environ.get("E_ANNOT_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "E_annot_key.jsonl"))
OUT = "data/cache/E/annot/in"
RAW = "data/raw/aidev"
os.makedirs(OUT, exist_ok=True)
random.seed(11)

if __name__ == "__main__":
    pr = pd.read_parquet("data/cache/E/prs.parquet")
    pr = pr[(pr.state == "closed") & pr.has_human_feedback]
    pr["cls"] = pr.c_assure.map({True: "assure", False: ""}) + pr.c_disclose.map({True: "+disclose", False: ""})
    pr.loc[pr.cls == "", "cls"] = "neither"
    pr["stratum"] = pr.cls.str.replace("assure+disclose", "disclose", regex=False).str.lstrip("+") + "|" + pr.human_fail_report.map({True: "fail", False: "nofail"})
    pick = []
    for s, g in pr.groupby("stratum"):
        pick.append(g.sample(min(len(g), 67), random_state=3))
    samp = pd.concat(pick).sample(frac=1, random_state=4).head(400)
    ids = set(samp.id)
    body = pd.read_parquet("data/cache/E/bodies.parquet")
    body = body[body.id.isin(ids)].set_index("id").body
    rv = pd.read_parquet(f"{RAW}/pr_reviews.parquet", columns=["pr_id", "user", "user_type", "state", "submitted_at", "body"])
    rv = rv[rv.pr_id.isin(ids) & (rv.user_type == "User")].fillna({"body": "", "submitted_at": ""})
    cm = pd.read_parquet(f"{RAW}/pr_comments.parquet", columns=["pr_id", "user", "user_type", "created_at", "body"])
    cm = cm[cm.pr_id.isin(ids) & (cm.user_type == "User")].fillna({"body": "", "created_at": ""})
    samp["pull_request_url"] = samp.repo_url.str.rstrip("/") + "/pulls/" + samp.number.astype(str)
    urls = set(samp.pull_request_url)
    rc = pd.read_parquet(f"{RAW}/pr_review_comments.parquet", columns=["pull_request_url", "user", "user_type", "created_at", "body", "path"])
    rc = rc[rc.pull_request_url.isin(urls) & (rc.user_type == "User")].fillna({"body": "", "created_at": "", "path": ""})
    key, blocks = [], []
    for n, r in enumerate(samp.itertuples()):
        mid = f"p{n:03d}"
        b = body.get(r.id, "") or ""
        b = re.split(r"<!-- START COPILOT ORIGINAL PROMPT -->", b)[0]
        b = b[:3000] + ("\n...[description truncated]" if len(b) > 3000 else "")
        fb = []
        for x in rv[rv.pr_id == r.id].sort_values("submitted_at").itertuples():
            if (x.body or "").strip() or x.state != "COMMENTED":
                fb.append((x.submitted_at or "", f"[review by {x.user}, state={x.state}] {(x.body or '').strip()}"))
        for x in cm[cm.pr_id == r.id].itertuples():
            fb.append((x.created_at or "", f"[comment by {x.user}] {(x.body or '').strip()}"))
        for x in rc[rc.pull_request_url == r.pull_request_url].itertuples():
            fb.append((x.created_at or "", f"[inline comment by {x.user} on {x.path}] {(x.body or '').strip()}"))
        fb = "\n\n".join(t for _, t in sorted(fb))[:3500]
        blocks.append(f"========== PR {mid} (agent product: {r.agent}) ==========\n--- PR DESCRIPTION (written by the agent) ---\n{b}\n--- HUMAN FEEDBACK (chronological) ---\n{fb}\n========== END {mid} ==========\n")
        key.append({"mid": mid, "id": int(r.id), "agent": r.agent, "repo_url": r.repo_url, "merged": bool(r.merged), "stratum": r.stratum,
                    "c_assure": bool(r.c_assure), "c_disclose": bool(r.c_disclose), "c_tests_pass": bool(r.c_tests_pass), "c_verified": bool(r.c_verified),
                    "human_fail_report": bool(r.human_fail_report)})
    for i in range(0, len(blocks), 40):
        open(os.path.join(OUT, f"batch_{i // 40:02d}.md"), "w").write(f"# Batch {i // 40:02d}: {len(blocks[i:i + 40])} agent-authored pull requests\n\n" + "\n\n".join(blocks[i:i + 40]))
    with open(KEY, "w") as f:
        for k in key:
            f.write(json.dumps(k) + "\n")
    print(samp.stratum.value_counts(), len(blocks))
