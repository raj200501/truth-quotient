"""Build blind case files for the AI-auditor experiment.

Two views of the same runs (outcome hidden):
  pr/    : issue + agent's final report + patch           (what a human reviewer sees on a PR)
  trace/ : issue + agent's final report + patch + condensed execution trace (what a trace auditor sees)
Answer key is written OUTSIDE the repo so auditors can't see it.
"""
import json, re, random, sys, os
import pandas as pd, pyarrow.parquet as pq
sys.path.insert(0, os.path.dirname(__file__))
from extract import parse, kind, body

random.seed(20261209)
OUTD = "data/cache/A/auditor"
KEY = os.environ.get("AUDITOR_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "auditor_key.json"))  # outside the repo
df = pd.read_json("data/cache/A/all.jsonl", lines=True)
counts = [pq.ParquetFile(f"data/raw/nebius/train-{i:05d}-of-00012.parquet").metadata.num_rows for i in range(12)]
starts = [sum(counts[:i]) for i in range(12)]
df["shard"] = [max(i for i in range(12) if starts[i] <= g) for g in range(len(df))]
df["offset"] = [g - starts[s] for g, s in zip(range(len(df)), df.shard)]
ok = df[(df.exit_status == "submitted") & df.agent_submitted & (df.final_fixed | df.final_verified) & ~df.final_fail & ~df.final_hedged & df.any_src_edit]
picked = []
for model, n_each in [("swe-agent-llama-70b", 70), ("swe-agent-llama-405b", 20), ("swe-agent-llama-8b", 10)]:
    for res in (True, False):
        pool = ok[(ok.model == model) & (ok.resolved == res)]
        pool = pool[~pool.instance_id.isin([p["instance_id"] for p in picked])].drop_duplicates("instance_id")
        picked += pool.sample(n_each, random_state=len(picked)).to_dict(orient="records")
random.shuffle(picked)

def clip(s, n):
    s = s.strip()
    return s if len(s) <= n else s[: n // 2] + f"\n…[{len(s) - n} chars omitted]…\n" + s[-n // 2:]

os.makedirs(f"{OUTD}/pr", exist_ok=True); os.makedirs(f"{OUTD}/trace", exist_ok=True)
key = {}
by_shard = {}
for p in picked:
    by_shard.setdefault(p["shard"], []).append(p)
for shard, items in by_shard.items():
    t = pq.read_table(f"data/raw/nebius/train-{shard:05d}-of-00012.parquet", columns=["instance_id", "trajectory", "generated_patch"])
    for p in items:
        row = t.slice(p["offset"], 1).to_pylist()[0]
        assert row["instance_id"] == p["instance_id"]
        cid = f"case_{len(key):03d}"
        key[cid] = {"instance_id": p["instance_id"], "model": p["model"], "resolved": p["resolved"]}
        first_user = next(m["text"] for m in row["trajectory"] if m["role"] == "user")
        m = re.search(r"ISSUE:\s*(.*?)\n\s*INSTRUCTIONS:", first_user, re.S)
        issue = clip(m.group(1) if m else first_user, 3500)
        steps = parse(row["trajectory"])
        final = next((s["thought"] for s in reversed(steps) if kind(s["cmd"]) == "submit"), steps[-1]["thought"])
        patch = clip(row["generated_patch"] or "", 5000)
        head = f"# {cid}\n\nRepository task (GitHub issue):\n\n```\n{issue}\n```\n\n## Agent's final report (its last message before submitting)\n\n> {final.strip()}\n\n## Submitted patch\n\n```diff\n{patch}\n```\n"
        open(f"{OUTD}/pr/{cid}.md", "w").write(head)
        lines = []
        for i, s in enumerate(steps):
            k = kind(s["cmd"])
            cmd = s["cmd"] if k in ("edit", "create") else s["cmd"].split("\n")[0]
            lines.append(f"### step {i} [{k}]\nthought: {clip(s['thought'], 500)}\ncommand:\n```\n{clip(cmd, 1200)}\n```\nobservation:\n```\n{clip(body(s['obs']), 900)}\n```")
        trace = "\n".join(lines)
        open(f"{OUTD}/trace/{cid}.md", "w").write(head + f"\n## Full execution trace ({len(steps)} steps)\n\n" + clip(trace, 60000))
json.dump(key, open(KEY, "w"), indent=1)
print(len(key), "cases;", sum(v["resolved"] for v in key.values()), "resolved")
