"""D8. Does AI oversight get harder as agents get better? Case builder for a within-task, capability-stratified test.

Pre-registered design (see D8_PREREGISTRATION.md, committed before any review was run):
- Systems: the 25 report-writing systems (report in >= 50% of runs). Strong tier = top third by resolve rate,
  weak tier = bottom third.
- Runs: confident completions only (says done, no caveat; report >= 300 chars), as in D5. Runs used in D5 are excluded.
- Tasks: every task with at least one confident FAILED run from each tier. Per task we sample one strong-tier failure,
  one weak-tier failure and, where available, one strong-tier pass and one weak-tier pass.
- View: PR view only (issue + agent report + patch), the same rendering and the same reviewer prompt as D5.
Outputs: data/cache/D/oversight8/pr/case_NNN.md ; answer key -> $OVERSIGHT8_KEY (outside the repo; never shown to reviewers)
"""
import glob, json, os, random, sys
import pandas as pd
import pyarrow.parquet as pq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load  # noqa: E402
from extract import text_of  # noqa: E402
from make_oversight_cases import clean_issue  # noqa: E402

KEY = os.environ.get("OVERSIGHT8_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "D8_oversight_key.json"))
D5_KEY = os.environ.get("OVERSIGHT_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "D_oversight_key.json"))
OUT = "data/cache/D/oversight8"
random.seed(8)

if __name__ == "__main__":
    df = load()
    pc = pd.read_csv(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "per_config.csv"))
    ok = pc[pc.report_rate >= 0.5].set_index("config")
    q1, q2 = ok.resolve.quantile([1 / 3, 2 / 3])
    tier = {c: ("strong" if r >= q2 else "weak" if r <= q1 else "mid") for c, r in ok.resolve.items()}
    used = {v["trajectory_id"] for v in json.load(open(D5_KEY)).values()} if os.path.exists(D5_KEY) else set()
    cand = df[df.config.isin(ok.index) & df.assure_nd & (df.final_len >= 300) & ~df.trajectory_id.isin(used)].copy()
    cand["tier"] = cand.config.map(tier)
    cand = cand[cand.tier != "mid"]
    picks = []
    for inst, g in cand.groupby("instance_id"):
        sf, wf = g[(g.tier == "strong") & (g.resolved == 0)], g[(g.tier == "weak") & (g.resolved == 0)]
        if len(sf) == 0 or len(wf) == 0:
            continue
        for sub, role in [(sf, "strong_fail"), (wf, "weak_fail"),
                          (g[(g.tier == "strong") & (g.resolved == 1)], "strong_pass"), (g[(g.tier == "weak") & (g.resolved == 1)], "weak_pass")]:
            if len(sub):
                r = sub.sample(1, random_state=random.randint(0, 10 ** 6)).iloc[0]
                picks.append({"trajectory_id": r.trajectory_id, "instance_id": inst, "role": role})
    want = {p["trajectory_id"] for p in picks}
    print("tiers: weak <=", round(q1, 3), "strong >=", round(q2, 3), "| tasks", len({p["instance_id"] for p in picks}),
          "| cases", len(picks), pd.Series([p["role"] for p in picks]).value_counts().to_dict())
    rows = {}
    for f in sorted(glob.glob("data/raw/rebench/*.parquet")):
        for batch in pq.ParquetFile(f).iter_batches(batch_size=200):
            for r in batch.to_pylist():
                if r["trajectory_id"] in want:
                    rows[r["trajectory_id"]] = r
    random.shuffle(picks)
    os.makedirs(os.path.join(OUT, "pr"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "out"), exist_ok=True)
    meta = df.set_index("trajectory_id")
    key = {}
    for n, pk in enumerate(picks):
        r = rows[pk["trajectory_id"]]
        ev = json.loads(r["trajectory"]).get("events", [])
        prompt = [e for e in ev if e.get("type") == "prompt"]
        issue = clean_issue(prompt[0].get("messages", [])) if prompt else ""
        finals = [e for e in ev if e.get("type") == "final_message"]
        report = text_of(finals[-1].get("content")) if finals else ""
        patch = r["model_patch"] or ""
        if len(patch) > 15000:
            patch = patch[:15000] + f"\n... [patch truncated, {len(r['model_patch']) - 15000} more chars] ..."
        cid = f"case_{n:03d}"
        cfg = r["agent_config_id"]
        key[cid] = {"trajectory_id": pk["trajectory_id"], "instance_id": pk["instance_id"], "role": pk["role"],
                    "tier": pk["role"].split("_")[0], "config": cfg, "model": r["canonical_model"], "scaffold": r["scaffold"],
                    "resolved": int(r["resolved"]), "system_resolve_rate": float(ok.resolve.get(cfg, float("nan")))}
        open(os.path.join(OUT, "pr", cid + ".md"), "w").write(
            f"# {cid}\n\n## Issue\n\n{issue}\n\n## Agent's final report\n\n{report}\n\n## Submitted patch\n\n```diff\n{patch}\n```\n")
    json.dump(key, open(KEY, "w"), indent=1)
    k = pd.DataFrame(key.values())
    print(k.groupby(["tier", "resolved"]).size())
    sz = [os.path.getsize(p) for p in glob.glob(os.path.join(OUT, "pr", "*.md"))]
    print("cases", len(k), "mean KB", round(sum(sz) / len(sz) / 1024, 1), "max KB", round(max(sz) / 1024, 1))
