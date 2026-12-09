"""Synthetic fixed-budget audits: incident discovery vs unbiased measurement.

The naive selective-audit estimate is intentionally a bad baseline. Importance
weighting and randomized auditing are established methods, not new algorithms.
This experiment does not implement a confidence sequence or risk certificate.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

OUT=Path(__file__).resolve().parent/"results"


def main():
    rng=np.random.default_rng(20261208); rows=[]
    n=100000; budget=1000; exploit=500
    for repeat in range(400):
        y=rng.binomial(1,.001,n)
        # Twenty percent of failures look like negatives to the detector.
        visible=(y==1)&(rng.random(n)>=.2)
        scores=np.where(visible,rng.beta(8,2,n),rng.beta(1,10,n))
        top=np.argpartition(scores,-exploit)[-exploit:]
        rest=np.setdiff1d(np.arange(n),top,assume_unique=True)
        sentinel=rng.choice(rest,budget-exploit,replace=False)
        uniform=rng.choice(n,budget,replace=False)
        selected=np.r_[top,sentinel]
        q=(budget-exploit)/(n-exploit)
        ht=(np.sum(y[top])+np.sum(y[sentinel])/q)/n
        rows.append({"repeat":repeat,"true_failure_rate":float(y.mean()),
            "random_audit_estimate":float(y[uniform].mean()),
            "selective_naive_estimate":float(y[selected].mean()),
            "selective_ht_estimate":float(ht),
            "random_failures_found":int(np.sum(y[uniform])),
            "mixed_failures_found":int(np.sum(y[selected])),
            "total_failures":int(y.sum()),"sentinel_failures":int(np.sum(y[sentinel]))})
    d=pd.DataFrame(rows); OUT.mkdir(exist_ok=True)
    d.to_csv(OUT/"budgeted_audit_trials.csv",index=False)
    summary={"evidence_type":"simulation; 400 independent populations, Beta scores, 20% hidden failures",
             "n_per_population":n,"audit_budget":budget,"top_score_audits":exploit,
             "random_sentinel_audits":budget-exploit,"nominal_failure_prevalence":.001,
             "observed_mean_failure_prevalence":float(d.true_failure_rate.mean()),
             "mean_random_failures_found":float(d.random_failures_found.mean()),
             "mean_mixed_failures_found":float(d.mixed_failures_found.mean()),
             "mean_mixed_recall":float((d.mixed_failures_found/d.total_failures).mean()),
             "estimates":{},
             "limitations":"Stipulated score quality and equal audit costs; perfect audit labels assumed. Horvitz-Thompson is unbiased under known nonzero inclusion probabilities but can have large variance. No deployment claim, no sequential certificate, no unique-method claim. Random sentinel data must be retained when training or certifying from selectively collected labels.",
             "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    for c in ["random_audit_estimate","selective_naive_estimate","selective_ht_estimate"]:
        error=d[c]-d.true_failure_rate
        summary["estimates"][c]={"mean":float(d[c].mean()),"bias":float(error.mean()),
            "rmse":float(np.sqrt(np.mean(error**2))),
            "estimate_5_95_percentiles":list(map(float,np.quantile(d[c],[.05,.95])))}
    (OUT/"budgeted_audit.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))


if __name__=="__main__": main()
