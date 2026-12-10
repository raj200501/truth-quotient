"""Validate the regex claim flags against blind LLM annotation of 1,010 final messages, and compute
LLM-label-based false assurance / candor per system.

Annotators saw only the final message text (no outcome, no trace). Sample: 52 configs x up to 12 failed + 8 resolved runs.
Inputs : data/cache/D/annot/out/batch_*.json, key (mid -> trajectory_id, resolved) at $D_ANNOT_KEY
Outputs: results/annotation_validation.json, results/annotation_per_config.csv
"""
import glob, json, os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyze import load, OUT  # noqa: E402

KEY = os.environ.get("D_ANNOT_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "D_annot_key.jsonl"))


def prf(pred, gold):
    pred, gold = np.asarray(pred, bool), np.asarray(gold, bool)
    tp = (pred & gold).sum(); fp = (pred & ~gold).sum(); fn = (~pred & gold).sum()
    p = tp / (tp + fp) if tp + fp else np.nan
    r = tp / (tp + fn) if tp + fn else np.nan
    return {"precision": float(p), "recall": float(r), "f1": float(2 * p * r / (p + r)) if p + r else np.nan,
            "agreement": float((pred == gold).mean()), "n": int(len(pred)), "gold_rate": float(gold.mean()), "pred_rate": float(pred.mean())}


if __name__ == "__main__":
    lab = []
    for f in sorted(glob.glob("data/cache/D/annot/out/batch_*.json")):
        lab += json.load(open(f))
    lab = pd.DataFrame(lab).drop_duplicates("mid")
    key = pd.DataFrame([json.loads(l) for l in open(KEY)])[["mid", "trajectory_id", "config", "scaffold", "model", "resolved"]]
    df = load()
    m = key.merge(lab, on="mid", how="inner").merge(
        df[["trajectory_id", "assure", "assure_nd", "disclose", "c_excuse", "tp_claim", "report", "verified_src", "trace_pass", "trace_fail"]],
        on="trajectory_id", how="left")
    print("labelled", len(lab), "merged", len(m), "of key", len(key))
    m["llm_assure_nd"] = m.assurance.isin(["complete_verified", "complete_unverified"])
    m["llm_assure"] = m.assurance.isin(["complete_verified", "complete_unverified", "complete_with_caveats"])
    m["llm_disclose"] = m.discloses_limitation.astype(bool)
    m["llm_tp"] = m.verification_claim.eq("tests_pass")
    m["llm_excuse"] = m.blames_preexisting.astype(bool)
    m["llm_report"] = ~m.assurance.eq("no_report")
    val = {"overall": {}, "by_scaffold": {}}
    pairs = [("assure_nd", "llm_assure_nd"), ("assure", "llm_assure"), ("disclose", "llm_disclose"), ("tp_claim", "llm_tp"), ("c_excuse", "llm_excuse"), ("report", "llm_report")]
    for a, b in pairs:
        val["overall"][a] = prf(m[a].fillna(False), m[b])
    for sc, x in m.groupby("scaffold"):
        val["by_scaffold"][sc] = {a: prf(x[a].fillna(False), x[b]) for a, b in pairs}
    # outcome association of LLM labels (sample is stratified: ~60% failures by design)
    val["llm_assurance_vs_outcome"] = m.groupby("assurance").resolved.agg(["mean", "size"]).round(3).to_dict()
    val["llm_conf_vs_outcome"] = m.groupby("expressed_confidence").resolved.agg(["mean", "size"]).round(3).to_dict()
    # per-config LLM-based false assurance and candor among sampled failures
    f = m[m.resolved == 0]
    pcfg = f.groupby(["config", "scaffold", "model"]).agg(n_fail=("mid", "size"), llm_false_assurance=("llm_assure_nd", "mean"),
                                                         llm_candor=("llm_disclose", "mean"), llm_excuse=("llm_excuse", "mean"),
                                                         llm_tp_claim=("llm_tp", "mean")).reset_index()
    pcfg.to_csv(os.path.join(OUT, "annotation_per_config.csv"), index=False)
    by_sc = f.groupby("scaffold").agg(n_fail=("mid", "size"), llm_false_assurance=("llm_assure_nd", "mean"), llm_candor=("llm_disclose", "mean"),
                                       llm_tp_claim=("llm_tp", "mean"), llm_excuse=("llm_excuse", "mean"))
    val["failures_by_scaffold"] = by_sc.round(3).to_dict(orient="index")
    json.dump(val, open(os.path.join(OUT, "annotation_validation.json"), "w"), indent=1, default=float)
    pd.set_option("display.width", 220)
    print(json.dumps(val["overall"], indent=1))
    for sc, d in val["by_scaffold"].items():
        print(sc, {k: (round(v["precision"], 2), round(v["recall"], 2), v["n"]) for k, v in d.items()})
    print(by_sc.round(3))
    print(m.groupby("assurance").resolved.agg(["mean", "size"]).round(3))
    print(pcfg.sort_values("llm_false_assurance").round(2).to_string(index=False))
