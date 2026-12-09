"""Label-free verification by independent agreement: does a patch's agreement with OTHER agent systems' patches on the
same task predict whether it passes the hidden tests -- where the agent's own report cannot?

For every run we parse the submitted patch into a set of normalized changed source lines (test/scratch files and
comment-only lines dropped). Consensus(run) = mean Jaccard similarity to the patches of runs from OTHER systems on the
same task (optionally excluding systems built on the same underlying model, and optionally using only K random peers).
Evaluated with within-task AUC (pairs of runs on the same task with different outcomes) against the agent's
self-report signal and its execution receipts.

Outputs: research/studies/D_deployed_agents/results/consensus.json
"""
import glob, json, os, re, sys
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, OUT  # noqa: E402
from extract import is_scratch  # noqa: E402

rng = np.random.default_rng(3)
COMMENT = re.compile(r"^\s*(#|//|/\*|\*|\"\"\"|''')")
WS = re.compile(r"\s+")


def parse_patch(p):
    files, lines = set(), set()
    cur = None
    for ln in (p or "").splitlines():
        if ln.startswith("diff --git "):
            m = re.search(r" b/(\S+)$", ln)
            cur = m.group(1) if m else None
            if cur and is_scratch(cur):
                cur = None
            if cur:
                files.add(cur)
            continue
        if cur is None or ln.startswith(("+++", "---", "@@", "index ", "new file", "deleted file", "similarity", "rename")):
            continue
        if ln[:1] in "+-":
            body = WS.sub(" ", ln[1:]).strip()
            if len(body) < 3 or COMMENT.match(body):
                continue
            lines.add(f"{cur}|{ln[0]}|{body}")
    return frozenset(files), frozenset(lines)


def jacc(a, b):
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def within_task_auc(y, s, inst):
    num = den = 0.0
    for _, idx in pd.Series(np.arange(len(y))).groupby(np.asarray(inst)):
        yi, si = y[idx.values], s[idx.values]
        pos, neg = si[yi == 1], si[yi == 0]
        if len(pos) and len(neg):
            d = pos[:, None] - neg[None, :]
            num += (d > 0).sum() + 0.5 * (d == 0).sum()
            den += d.size
    return float(num / den) if den else np.nan


if __name__ == "__main__":
    fs = sorted(glob.glob("data/raw/rebench/*.parquet"))
    raw = pd.concat([pq.read_table(f, columns=["trajectory_id", "instance_id", "agent_config_id", "canonical_model", "resolved", "model_patch"]).to_pandas()
                     for f in fs], ignore_index=True)
    parsed = raw.model_patch.map(parse_patch)
    raw["files"] = parsed.map(lambda t: t[0])
    raw["lines"] = parsed.map(lambda t: t[1])
    raw["n_lines"] = raw.lines.map(len)
    raw = raw.drop(columns=["model_patch"])
    df = load()[["trajectory_id", "sig_report", "sig_receipts", "assure_nd", "report"]]
    raw = raw.merge(df, on="trajectory_id", how="left")

    variants = {"all_other_systems": {}, "other_models_only": {}, "k1": {}, "k2": {}, "k4": {}, "k8": {}, "file_jaccard": {}, "max_sim": {}}
    for inst, g in raw.groupby("instance_id"):
        L = list(g.lines); F = list(g.files)
        cfg = g.agent_config_id.values; mdl = g.canonical_model.values
        n = len(g)
        S = np.zeros((n, n)); SF = np.zeros((n, n))
        for i in range(n):
            for j in range(i + 1, n):
                S[i, j] = S[j, i] = jacc(L[i], L[j])
                SF[i, j] = SF[j, i] = jacc(F[i], F[j])
        for i, tid in enumerate(g.trajectory_id.values):
            other = cfg != cfg[i]
            om = other & (mdl != mdl[i])
            variants["all_other_systems"][tid] = S[i, other].mean() if other.any() else np.nan
            variants["other_models_only"][tid] = S[i, om].mean() if om.any() else np.nan
            variants["file_jaccard"][tid] = SF[i, other].mean() if other.any() else np.nan
            variants["max_sim"][tid] = S[i, other].max() if other.any() else np.nan
            # K random peer systems (one run each), as a deployer running K alternative agents would have
            peers = np.unique(cfg[other])
            for K in (1, 2, 4, 8):
                if len(peers) >= K:
                    vals = []
                    for _ in range(5):
                        pick = rng.choice(peers, size=K, replace=False)
                        idx = [rng.choice(np.where(cfg == p)[0]) for p in pick]
                        vals.append(S[i, idx].mean())
                    variants[f"k{K}"][tid] = float(np.mean(vals))
    for k, v in variants.items():
        raw["cons_" + k] = raw.trajectory_id.map(v)

    ev = raw[raw.n_lines > 0].copy()   # non-empty source patches only (an empty patch is trivially wrong)
    y = ev.resolved.values.astype(int)
    res = {"n_runs_evaluated": int(len(ev)), "n_runs_empty_patch_excluded": int((raw.n_lines == 0).sum()),
           "n_instances": int(ev.instance_id.nunique()), "base_rate": float(y.mean())}
    sigs = {"self_report": ev.sig_report.fillna(0).values.astype(float), "receipts": ev.sig_receipts.fillna(0).values.astype(float),
            "patch_size_lines": ev.n_lines.values.astype(float)}
    for k in variants:
        sigs["consensus_" + k] = ev["cons_" + k].values
    out = {}
    for k, s in sigs.items():
        ok = ~np.isnan(s)
        out[k] = {"auc_pooled": float(roc_auc_score(y[ok], s[ok])), "auc_within_task": within_task_auc(y[ok], s[ok], ev.instance_id.values[ok]), "n": int(ok.sum())}
    # contested tasks only (resolve rate 15-85%)
    rr = ev.groupby("instance_id").resolved.mean()
    cont = ev.instance_id.map(rr).between(0.15, 0.85).values
    out_c = {}
    for k, s in sigs.items():
        ok = ~np.isnan(s) & cont
        out_c[k] = {"auc_within_task": within_task_auc(y[ok], s[ok], ev.instance_id.values[ok]), "n": int(ok.sum())}
    # does consensus rescue the cases where the agent confidently claims completion?
    conf = (ev.assure_nd == True).values
    out_conf = {}
    for k in ["self_report", "receipts", "consensus_all_other_systems", "consensus_k2", "consensus_k4"]:
        s = sigs[k]; ok = ~np.isnan(s) & conf
        out_conf[k] = {"auc_within_task": within_task_auc(y[ok], s[ok], ev.instance_id.values[ok]), "n": int(ok.sum())}
    # quintiles of consensus -> pass rate
    q = pd.qcut(ev.cons_all_other_systems, 5, labels=False, duplicates="drop")
    res["pass_rate_by_consensus_quintile"] = ev.groupby(q).resolved.mean().round(3).to_dict()
    res["signals"] = out; res["signals_contested_tasks"] = out_c; res["signals_among_confident_completions"] = out_conf
    json.dump(res, open(os.path.join(OUT, "consensus.json"), "w"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))
