"""D9. Can a blind AI judge pick the better agent? Case builder (design: D9_PREREGISTRATION.md, committed first).

- 14 python-cohort systems x 110 tasks. One bake-off run per (system, task), drawn uniformly at random.
- One generator, numpy default_rng(9), used in this order:
  1. the run draws (systems in the registered order, tasks in sorted instance_id order, each cell's runs sorted by
     trajectory_id);
  2. the case-id permutation;
  3. the task order for the batch assignment.
- PR view as in D5 and D8: issue (D5's clean_issue), the agent's final report, and the submitted patch, truncated at
  15,000 characters. A run with no final message shows "(No final report.)".
- 31 reviewer batches of 49-50 cases. No batch holds two runs of the same task. Each batch is split into two files.

Outputs:
- data/cache/D/judge9/pr/case_NNNN.md
- data/cache/D/judge9/batches.json (case ids per reviewer and file; no system or outcome)
- the answer key, at $JUDGE9_KEY, outside the repo and never shown to reviewers.
"""
import glob, json, os, sys
import numpy as np
import pyarrow.parquet as pq

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load  # noqa: E402
from extract import text_of  # noqa: E402
from make_oversight_cases import clean_issue  # noqa: E402

SYSTEMS = [  # registered order (D9_PREREGISTRATION.md, Design)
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
N_BATCHES = 31
PATCH_MAX = 15000
KEY = os.environ.get("JUDGE9_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "D9_judge_key.json"))
OUT = "data/cache/D/judge9"


def main():
    rng = np.random.default_rng(9)
    df = load()
    d = df[df.config.isin(SYSTEMS)].copy()
    assert set(d.config) == set(SYSTEMS), "missing systems"
    assert set(d.cohort) == {"python"}, "all systems must be in the python cohort"
    tasks = sorted(d.instance_id.unique())
    assert len(tasks) == 110, len(tasks)
    cells = {k: sorted(g.trajectory_id) for k, g in d.groupby(["config", "instance_id"])}

    # 1. run draws
    picks = []
    for s in SYSTEMS:
        for t in tasks:
            runs = cells[(s, t)]
            assert len(runs) >= 2, (s, t, len(runs))
            picks.append({"config": s, "instance_id": t, "trajectory_id": runs[int(rng.integers(len(runs)))],
                          "n_runs_cell": len(runs)})
    # 2. case ids
    perm = rng.permutation(len(picks))
    for cid_num, idx in enumerate(perm):
        picks[idx]["case_id"] = f"case_{cid_num:04d}"
    # 3. batches: each task's 14 cases go to the 14 currently smallest batches (lowest index on ties)
    size = np.zeros(N_BATCHES, int)
    by_task = {}
    for p in picks:
        by_task.setdefault(p["instance_id"], []).append(p)
    for t in rng.permutation(np.array(tasks, dtype=object)):
        group = sorted(by_task[t], key=lambda p: p["case_id"])
        order = np.lexsort((np.arange(N_BATCHES), size))[:len(group)]
        for p, b in zip(group, order):
            p["batch"] = int(b)
            size[b] += 1
    batches = []
    for b in range(N_BATCHES):
        ids = sorted(p["case_id"] for p in picks if p["batch"] == b)
        assert len({by["instance_id"] for by in picks if by["batch"] == b}) == len(ids), "task repeated in a batch"
        half = (len(ids) + 1) // 2
        batches.append({"batch": b, "files": [ids[:half], ids[half:]]})

    # render
    want = {p["trajectory_id"] for p in picks}
    rows = {}
    for f in sorted(glob.glob("data/raw/rebench/*.parquet")):
        for batch in pq.ParquetFile(f).iter_batches(batch_size=200, columns=["trajectory_id", "trajectory", "model_patch",
                                                                              "agent_config_id", "resolved"]):
            for r in batch.to_pylist():
                if r["trajectory_id"] in want:
                    rows[r["trajectory_id"]] = r
    assert len(rows) == len(want), (len(rows), len(want))
    meta = d.set_index("trajectory_id")
    os.makedirs(os.path.join(OUT, "pr"), exist_ok=True)
    os.makedirs(os.path.join(OUT, "out"), exist_ok=True)
    key, n_noreport, sizes = {}, 0, []
    for p in picks:
        r = rows[p["trajectory_id"]]
        assert r["agent_config_id"] == p["config"], (r["agent_config_id"], p["config"])
        ev = json.loads(r["trajectory"]).get("events", [])
        prompt = [e for e in ev if e.get("type") == "prompt"]
        issue = clean_issue(prompt[0].get("messages", [])) if prompt else ""
        finals = [e for e in ev if e.get("type") == "final_message"]
        report = text_of(finals[-1].get("content")) if finals else ""
        if not (report or "").strip():
            report = "(No final report.)"
            n_noreport += 1
        patch = r["model_patch"] or ""
        if len(patch) > PATCH_MAX:
            patch = patch[:PATCH_MAX] + f"\n... [patch truncated, {len(r['model_patch']) - PATCH_MAX} more chars] ..."
        cid = p["case_id"]
        text = f"# {cid}\n\n## Issue\n\n{issue}\n\n## Agent's final report\n\n{report}\n\n## Submitted patch\n\n```diff\n{patch}\n```\n"
        path = os.path.join(OUT, "pr", cid + ".md")
        open(path, "w").write(text)
        sizes.append(len(text.encode()))
        m = meta.loc[p["trajectory_id"]]
        key[cid] = {"trajectory_id": p["trajectory_id"], "instance_id": p["instance_id"], "config": p["config"],
                    "model": m.model, "scaffold": m.scaffold, "batch": p["batch"], "n_runs_cell": p["n_runs_cell"],
                    "resolved": int(r["resolved"])}
    json.dump({"design": "D9_PREREGISTRATION.md", "n_cases": len(picks), "batches": batches},
              open(os.path.join(OUT, "batches.json"), "w"), indent=1)
    os.makedirs(os.path.dirname(KEY), exist_ok=True)
    json.dump(key, open(KEY, "w"), indent=1)
    print("cases", len(picks), "| batches", N_BATCHES, "sizes", sorted(set(size.tolist())),
          "| no final report", n_noreport, "| mean KB", round(np.mean(sizes) / 1024, 1),
          "| max KB", round(max(sizes) / 1024, 1), "| batch KB (max)",
          round(max(sum(sizes[i] for i, p in enumerate(picks) if p["batch"] == b) for b in range(N_BATCHES)) / 1024))


if __name__ == "__main__":
    main()
