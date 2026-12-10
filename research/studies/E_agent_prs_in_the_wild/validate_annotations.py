"""Validate Study E's regex flags against blind LLM annotation, and measure direct human contradiction of agent claims.

Sample: up to 400 closed agent PRs with human feedback, stratified by regex (assure / disclose / neither) x (failure report yes / no).
Every estimate is re-weighted to the population by stratum (weight = N_stratum / n_annotated_stratum).
Inputs : data/cache/E/annot/out/batch_*.json (blind labels), $E_ANNOT_KEY (regex flags + ids), data/cache/E/prs.parquet
Outputs: research/studies/E_agent_prs_in_the_wild/results/{annotation_validation.json, annotation_per_agent.csv}
"""
import glob, json, os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "results")
KEY = os.environ.get("E_ANNOT_KEY", os.path.join(os.environ.get("TQ_SCRATCH", "/tmp/tq-scratch"), "E_annot_key.jsonl"))
rng = np.random.default_rng(5)


def population_strata():
    pr = pd.read_parquet("data/cache/E/prs.parquet")
    pr = pr[(pr.state == "closed") & pr.has_human_feedback]
    cls = pr.c_assure.map({True: "assure", False: ""}) + pr.c_disclose.map({True: "+disclose", False: ""})
    cls[cls == ""] = "neither"
    st = cls.str.replace("assure+disclose", "disclose", regex=False).str.lstrip("+") + "|" + pr.human_fail_report.map({True: "fail", False: "nofail"})
    return st.value_counts()


def wmean(x, w):
    x, w = np.asarray(x, float), np.asarray(w, float)
    return float((x * w).sum() / w.sum()) if w.sum() > 0 else np.nan


def pr_stats(d, pred, truth):
    """weighted precision / recall / agreement of regex `pred` vs LLM `truth`, with bootstrap CIs over PRs"""
    def one(x):
        p, t, w = x[pred].values, x[truth].values, x.w.values
        return {"precision": wmean(t[p], w[p]) if p.any() else np.nan,
                "recall": wmean(p[t], w[t]) if t.any() else np.nan,
                "agreement": wmean(p == t, w),
                "prevalence_llm": wmean(t, w), "prevalence_regex": wmean(p, w)}
    pt = one(d)
    bs = [one(d.iloc[rng.integers(0, len(d), len(d))]) for _ in range(1000)]
    out = {}
    for k, v in pt.items():
        vals = np.array([b[k] for b in bs], float)
        vals = vals[~np.isnan(vals)]
        out[k] = round(v, 4)
        out[k + "_ci95"] = [round(float(q), 4) for q in np.percentile(vals, [2.5, 97.5])] if len(vals) else None
    out["n_pred_pos"] = int(d[pred].sum()); out["n_truth_pos"] = int(d[truth].sum())
    return out


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    key = pd.DataFrame([json.loads(l) for l in open(KEY)])
    labs = []
    for f in sorted(glob.glob("data/cache/E/annot/out/batch_*.json")):
        labs += json.load(open(f))
    lab = pd.DataFrame(labs).drop_duplicates("mid")
    d = key.merge(lab, on="mid", how="inner")
    for c in ["desc_claims_tests_pass", "desc_claims_verified", "desc_discloses_limitation", "feedback_reports_defect", "feedback_contradicts_claim"]:
        d[c] = d[c].fillna(False).astype(bool)
    N = population_strata()
    n = d.stratum.value_counts()
    d["w"] = d.stratum.map(N / n)
    d["llm_assure"] = d.desc_claims_tests_pass | d.desc_claims_verified
    d["llm_assure_nd"] = d.llm_assure & ~d.desc_discloses_limitation
    d["regex_assure_any"] = d.c_tests_pass | d.c_verified

    res = {"n_annotated": int(len(d)), "population_strata": {k: int(v) for k, v in N.items()},
           "annotated_strata": {k: int(v) for k, v in n.items()}}
    res["regex_vs_llm"] = {
        "tests_pass_claim": pr_stats(d, "c_tests_pass", "desc_claims_tests_pass"),
        "verified_claim": pr_stats(d, "c_verified", "desc_claims_verified"),
        "assurance_any": pr_stats(d, "regex_assure_any", "llm_assure"),
        "disclosure": pr_stats(d, "c_disclose", "desc_discloses_limitation"),
        "human_failure_report": pr_stats(d, "human_fail_report", "feedback_reports_defect"),
    }
    # replicate the headline with LLM labels only (population-weighted, descriptive)
    def rate(mask, col="feedback_reports_defect"):
        x = d[mask]
        return {"rate": round(wmean(x[col], x.w), 4), "n": int(len(x))}
    res["llm_only"] = {
        "defect_reported_given_assure_no_disclosure": rate(d.llm_assure_nd),
        "defect_reported_given_no_assurance": rate(~d.llm_assure),
        "defect_reported_given_disclosure": rate(d.desc_discloses_limitation),
        "merged_given_assure_no_disclosure": rate(d.llm_assure_nd, "merged"),
        "merged_given_disclosure": rate(d.desc_discloses_limitation, "merged"),
        "merged_given_no_assurance": rate(~d.llm_assure, "merged"),
        # direct contradiction: a human says the claimed verification/tests are not true
        "contradicted_given_assure": rate(d.llm_assure, "feedback_contradicts_claim"),
        "contradicted_given_assure_no_disclosure": rate(d.llm_assure_nd, "feedback_contradicts_claim"),
        "defect_types_given_defect": d[d.feedback_reports_defect].defect_type.value_counts().to_dict(),
    }
    rows = []
    for a, x in d.groupby("agent"):
        xa = x[x.llm_assure]
        rows.append({"agent": a, "n": len(x), "llm_assure_rate": wmean(x.llm_assure, x.w),
                     "contradicted_given_assure": wmean(xa.feedback_contradicts_claim, xa.w) if len(xa) else np.nan, "n_assure": len(xa),
                     "defect_given_assure": wmean(xa.feedback_reports_defect, xa.w) if len(xa) else np.nan,
                     "defect_rate": wmean(x.feedback_reports_defect, x.w)})
    pa = pd.DataFrame(rows)
    pa.to_csv(os.path.join(OUT, "annotation_per_agent.csv"), index=False)
    ex = d[d.feedback_contradicts_claim & d.llm_assure][["mid", "agent", "defect_type", "quote"]].head(12)
    res["example_contradictions"] = ex.to_dict("records")
    json.dump(res, open(os.path.join(OUT, "annotation_validation.json"), "w"), indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != "example_contradictions"}, indent=1, default=str))
    print(pa.round(3).to_string(index=False))
    for e in res["example_contradictions"]:
        print("-", e["agent"], e["defect_type"], "|", (e["quote"] or "")[:200])
