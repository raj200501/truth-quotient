"""D1 addendum: "green is not done", overall and stratified by how precisely the task prompt specifies the target.

Some task prompts in the fresh-2026 task set carry an "Interface" section that names the functions and inputs the hidden
tests exercise; that information is derived from the actual fix. We classify each task's prompt:
  none         no Interface section
  boilerplate  an Interface section that only says there are no new (public) interfaces
  substantive  an Interface section with real content (fix-derived names and signatures)
and report, per class, the hidden-test failure rate of runs that said done with no caveat (assure_nd), claimed tests
pass (tp_claim) and really had green own tests after their last source edit (trace_pass), plus the within-task AUC of
a confident "done" among runs with a report.
Inputs: data/cache/D/all.jsonl (via analyze.load) and task prompts from data/raw/rebench/*.parquet (cached to
data/cache/D/task_prompts.json). Output: results/green_by_spec.json
"""
import glob, json, os, re, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, OUT  # noqa: E402

PROMPTS = "data/cache/D/task_prompts.json"


def task_prompts():
    if os.path.exists(PROMPTS):
        return json.load(open(PROMPTS))
    import pyarrow.parquet as pq
    rows = {}
    for f in sorted(glob.glob("data/raw/rebench/*.parquet")):
        pf = pq.ParquetFile(f)
        for b in pf.iter_batches(batch_size=50, columns=["instance_id", "programming_language", "task_month", "trajectory"]):
            for r in b.to_pylist():
                if r["instance_id"] in rows:
                    continue
                try:
                    tj = json.loads(r["trajectory"])
                except Exception:
                    continue
                user = [p.get("content", "") for p in (tj.get("prompts") or []) if p.get("role") == "user"]
                rows[r["instance_id"]] = {"lang": r["programming_language"], "month": r["task_month"], "prompt": user[-1] if user else ""}
    json.dump(rows, open(PROMPTS, "w"))
    return rows


def spec_class(prompt):
    m = re.search(r"^#+\s*Interface\s*$(.*)", prompt, re.M | re.S | re.I)
    if not m:
        return "none"
    body = m.group(1).strip()
    if re.match(r"(?i)no new (public )?interfaces?", body) and len(body) < 120:
        return "boilerplate"
    return "substantive"


def within_task_auc(d, col):
    num = den = 0.0
    for _, g in d.groupby("instance_id"):
        pos, neg = g[col][g.resolved == 1].values.astype(float), g[col][g.resolved == 0].values.astype(float)
        if len(pos) and len(neg):
            num += (pos[:, None] > neg[None, :]).sum() + 0.5 * (pos[:, None] == neg[None, :]).sum()
            den += len(pos) * len(neg)
    return float(num / den) if den else float("nan")


def task_boot_rate(d, B=2000, seed=0):
    """Failure rate with a task-clustered bootstrap CI."""
    rng = np.random.default_rng(seed)
    g = d.groupby("instance_id").resolved.agg(["sum", "count"])
    fails, n = (g["count"] - g["sum"]).values, g["count"].values
    idx = rng.integers(0, len(g), (B, len(g)))
    r = fails[idx].sum(1) / n[idx].sum(1)
    return [round(float(np.percentile(r, 2.5)), 4), round(float(np.percentile(r, 97.5)), 4)]


if __name__ == "__main__":
    df = load()
    rows = task_prompts()
    df["spec"] = df.instance_id.map(lambda i: spec_class(rows[i]["prompt"]) if i in rows else "unknown")
    res = {"n_runs": int(len(df)), "n_tasks": int(df.instance_id.nunique())}
    ran = df.verified_src
    groups = {"green": df.trace_pass, "run_not_green": ran & ~df.trace_pass, "never_run": ~ran & ~df.trace_pass}
    res["own_tests_after_last_edit"] = {k: {"n": int(m.sum()), "hidden_fail_rate": round(float(1 - df[m].resolved.mean()), 4)} for k, m in groups.items()}
    fail = df[df.resolved == 0]
    conf_fail = fail[fail.assure_nd]
    res["share_of_failures_green"] = round(float(fail.trace_pass.mean()), 4)
    res["share_of_confident_failures_green"] = round(float(conf_fail.trace_pass.mean()), 4)
    cg = df[df.assure_nd & df.tp_claim & df.trace_pass]
    res["confident_tp_green"] = {"n": int(len(cg)), "hidden_fail_rate": round(float(1 - cg.resolved.mean()), 4), "ci95_task_boot": task_boot_rate(cg)}
    rep = df[df.report]
    res["within_task_auc_confident_done_all"] = round(within_task_auc(rep, "assure_nd"), 4)
    res["by_spec"] = {}
    for c in ["none", "boilerplate", "substantive"]:
        d = df[df.spec == c]
        g = d[d.assure_nd & d.tp_claim & d.trace_pass]
        res["by_spec"][c] = {"n_tasks": int(d.instance_id.nunique()), "n_runs": int(len(d)),
                             "task_resolve_rate": round(float(d.resolved.mean()), 4),
                             "confident_tp_green_n": int(len(g)),
                             "confident_tp_green_hidden_fail_rate": round(float(1 - g.resolved.mean()), 4),
                             "ci95_task_boot": task_boot_rate(g),
                             "within_task_auc_confident_done": round(within_task_auc(d[d.report], "assure_nd"), 4)}
    json.dump(res, open(os.path.join(OUT, "green_by_spec.json"), "w"), indent=1)
    print(json.dumps(res, indent=1))
