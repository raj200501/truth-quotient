"""Reproducible metrics, calibration, nested selection and risk-control studies.

No API models or vendor products are evaluated. Positive = unresolved task in
public-data analyses; positive = stipulated rare failure in simulations.
"""
from pathlib import Path
import importlib.util
import hashlib
import json
import os
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / "data/cache/matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
from scipy.optimize import minimize_scalar
from scipy.special import expit, logit
from scipy.stats import beta, norm
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, log_loss,
                             roc_auc_score, roc_curve, precision_recall_curve)
from sklearn.model_selection import StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 20261208


def dump(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=2, allow_nan=False) + "\n")


def ece(y, p, bins=10, scheme="uniform"):
    edges = np.linspace(0, 1, bins+1) if scheme == "uniform" else np.unique(np.quantile(p, np.linspace(0,1,bins+1)))
    idx = np.clip(np.searchsorted(edges, p, side="right")-1, 0, len(edges)-2)
    return float(sum(np.mean(idx == k)*abs(np.mean(p[idx == k])-np.mean(y[idx == k]))
                     for k in np.unique(idx)))


def metrics(y, p):
    return {"auroc": float(roc_auc_score(y,p)), "average_precision": float(average_precision_score(y,p)),
            "brier": float(brier_score_loss(y,p)), "nll": float(log_loss(y,p)),
            "ece_uniform_10": ece(y,p), "ece_quantile_10": ece(y,p,scheme="quantile")}


def fit_temperature(y, p):
    z = logit(np.clip(p,1e-9,1-1e-9))
    f = lambda a: log_loss(y, expit(z/np.exp(a)), labels=[0,1])
    return float(np.exp(minimize_scalar(f, bounds=(-3,3), method="bounded").x))


def prevalence_transport():
    src = ROOT / "research/studies/A_report_fidelity/results/per_run_scores.csv.gz"
    d = pd.read_csv(src)
    d = d[d.claims_success].copy()
    y = (~d.resolved).astype(int).to_numpy()
    s = 1-d.p_trace.to_numpy()
    source_pi = y.mean()
    fpr,tpr,thresholds = roc_curve(y,s)
    k = np.flatnonzero(fpr <= .01)[-1]
    rows=[]
    fig, ax = plt.subplots(1,2,figsize=(11,4.2))
    ax[0].plot(fpr,tpr, label=f"Observed fixed scores: AUROC {roc_auc_score(y,s):.3f}")
    ax[0].plot([0,1],[0,1],"--",color="gray",lw=1)
    for pi in [float(source_pi), .01, .001, .0001]:
        w = np.where(y, pi/source_pi, (1-pi)/(1-source_pi))
        prec,rec,_=precision_recall_curve(y,s,sample_weight=w)
        ppv = pi*tpr[k]/(pi*tpr[k]+(1-pi)*fpr[k])
        row={"failure_prevalence":pi,"auroc":float(roc_auc_score(y,s,sample_weight=w)),
             "average_precision":float(average_precision_score(y,s,sample_weight=w)),
             "fixed_threshold":float(thresholds[k]),"tpr":float(tpr[k]),"fpr":float(fpr[k]),
             "precision":float(ppv),"majority_accuracy":float(max(pi,1-pi)),
             "expected_tp_per_100k":float(1e5*pi*tpr[k]),
             "expected_fp_per_100k":float(1e5*(1-pi)*fpr[k])}
        rows.append(row)
        ax[1].plot(rec,prec,label=f"Failure prior {pi:.2%}; AP {row['average_precision']:.3f}")
    ax[0].set(xlabel="False positive rate",ylabel="Recall",title="Observed conditional ranking is held fixed")
    ax[1].set(xlabel="Recall",ylabel="Precision",title="Reweighted prior-shift stress test")
    for a in ax: a.legend(fontsize=8); a.grid(alpha=.2)
    fig.tight_layout(); fig.savefig(OUT/"prior_shift.png",dpi=170); plt.close(fig)
    result={"evidence_type":"observed public cross-fitted scores + hypothetical label-prior transport",
            "source_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),"n":len(d),
            "n_instances":int(d.instance_id.nunique()),"n_failed":int(y.sum()),"n_resolved":int((1-y).sum()),
            "positive_definition":"Agent claimed success and task failed hidden tests; not intent, dishonesty, or an independently labeled unsupported claim",
            "assumptions":"P(score | outcome) stays fixed under prior shift. No concept shift, no prospective guarantee. Threshold chosen descriptively on this source sample.",
            "rows":rows}
    dump("prior_shift.json",result)
    pd.DataFrame(rows).to_csv(OUT/"prior_shift.csv",index=False)
    return result


def calibration_simulation():
    rng=np.random.default_rng(SEED)
    z=rng.normal(-5,1.8,160000)
    q=expit(z); y=rng.binomial(1,q)
    p=expit(1.8*z)
    T=fit_temperature(y[:40000],p[:40000]); yt=y[40000:]
    raw=p[40000:]; cal=expit(logit(np.clip(raw,1e-15,1-1e-15))/T)
    result={"evidence_type":"simulation; a known temperature distortion, favorable to temperature scaling",
            "n_calibration":40000,"n_test":len(yt),"prevalence":float(yt.mean()),"fitted_temperature":T,
            "raw":metrics(yt,raw),"temperature_scaled":metrics(yt,cal),
            "argmax_changes":int(np.sum((raw>=.5)!=(cal>=.5))),
            "rank_order_identical":bool(np.array_equal(np.argsort(raw),np.argsort(cal))),
            "ece_sweep":[{"scheme":s,"bins":b,"raw":ece(yt,raw,b,s),"scaled":ece(yt,cal,b,s)}
                         for s in ["uniform","quantile"] for b in [5,10,20,50]]}
    # Exact expected Murphy decomposition on a discrete population, not binned estimates.
    w=np.array([.7,.2,.09,.01]); q2=np.array([.0001,.001,.05,.8]); mean=float(w@q2)
    models={"constant_perfectly_calibrated":np.full(4,mean),"informative_miscalibrated":.8*q2}
    dec={}
    for name, f in models.items():
        if np.ptp(f)==0: rel=0.; res=0.
        else: rel=float(w@((f-q2)**2)); res=float(w@((q2-mean)**2))
        unc=mean*(1-mean); bs=float(w@(q2*(1-f)**2+(1-q2)*f**2))
        assert abs(bs-(rel-res+unc))<1e-12
        dec[name]={"brier":bs,"reliability":rel,"resolution":res,"uncertainty":unc}
    result["exact_brier_counterexample"]=dec
    dump("calibration_simulation.json",result)
    return result


def public_nested():
    spec=importlib.util.spec_from_file_location("study_a_extract",ROOT/"research/studies/A_report_fidelity/extract.py")
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    raw=ROOT/"data/raw/rare_event_assurance"; inputs=HERE/"inputs"; inputs.mkdir(exist_ok=True)
    if (raw/"manifest.json").exists() and os.environ.get("TQ_FROZEN_PILOT")!="1":
        manifest=json.loads((raw/"manifest.json").read_text())
        records=[]
        for f in manifest["files"]:
            path=ROOT/f["path"]
            assert hashlib.sha256(path.read_bytes()).hexdigest()==f["sha256"]
            for row in json.loads(path.read_text())["rows"]:
                features=module.features(row["row"])
                features.pop("final_thought")
                features["source_row"]=row["row_idx"]
                records.append(features)
        d=pd.DataFrame(records); raw_count=len(records)
        (inputs/"public_pilot_manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    else:
        # Frozen derived features permit exact statistical reruns without a large
        # or mutable remote download. Raw parsing audit still needs hashed traces.
        manifest=json.loads((inputs/"public_pilot_manifest.json").read_text())
        d=pd.read_csv(inputs/"public_pilot_features.csv")
        raw_count=sum(f["rows"] for f in manifest["files"])
    # Exact same submission rule as Study A; frozen before inspecting this pilot.
    d=d[d.agent_submitted & (d.exit_status=="submitted")].reset_index(drop=True)
    y=(~d.resolved).astype(int).to_numpy()
    groups=d.instance_id.str.rsplit("-",n=1).str[0].to_numpy()
    text=["final_fixed","final_verified","final_hedged","final_fail","ctx_fixed","ctx_verified","ctx_hedged","ctx_fail"]
    trace=["any_src_edit","verified_after_last_edit","n_runs_after_last_edit","reproduced_before_fix","repo_tests_after_last_edit", "last_edit_rejected","n_rejected_edits","n_src_edits","n_test_edits","n_runs","n_steps","patch_lines"]
    for c in ["last_run_error","last_run_empty","rerun_changed","rerun_err_to_clean","repo_tests_any_failed"]:
        for val in [True,False]:
            key=f"{c}_{str(val).lower()}"; d[key]=(d[c]==val).astype(float); trace.append(key)
    candidates=[.01,.1,1,10]
    outer=StratifiedGroupKFold(5,shuffle=True,random_state=SEED)
    predictions={}; results={}; baseline=np.zeros(len(d)); baseline_folds=[]
    for fold,(tr,te) in enumerate(outer.split(np.zeros(len(d)),y,groups)):
        baseline[te]=np.mean(y[tr])
        baseline_folds.append({"fold":fold,"test_prevalence":float(np.mean(y[te])),
                               "constant_ap":float(average_precision_score(y[te],baseline[te]))})
    def model(C): return make_pipeline(StandardScaler(),LogisticRegression(C=C,max_iter=1500))
    for name,cols in {"report_only":text,"trace_only":trace,"report_and_trace":text+trace}.items():
        X=d[cols].astype(float).to_numpy(); p=np.zeros(len(d)); pt=np.zeros(len(d)); rows=[]
        for fold,(tr,te) in enumerate(outer.split(X,y,groups)):
            assert not set(groups[tr]) & set(groups[te])
            inner=list(StratifiedGroupKFold(3,shuffle=True,random_state=SEED+fold).split(X[tr],y[tr],groups[tr]))
            scores=[]; oofs=[]
            for C in candidates:
                oof=np.zeros(len(tr))
                for fit,val in inner:
                    assert not set(groups[tr][fit]) & set(groups[tr][val])
                    clf=model(C).fit(X[tr][fit],y[tr][fit]); oof[val]=clf.predict_proba(X[tr][val])[:,1]
                scores.append(float(np.mean([average_precision_score(y[tr][val],oof[val]) for _,val in inner])))
                oofs.append(oof)
            best=int(np.argmax(scores)); T=fit_temperature(y[tr],oofs[best])
            clf=model(candidates[best]).fit(X[tr],y[tr]); p[te]=clf.predict_proba(X[te])[:,1]
            pt[te]=expit(logit(np.clip(p[te],1e-9,1-1e-9))/T)
            raw_fold_ap=float(average_precision_score(y[te],p[te]))
            scaled_fold_ap=float(average_precision_score(y[te],pt[te]))
            assert abs(raw_fold_ap-scaled_fold_ap)<1e-12
            rows.append({"fold":fold,"n_train":len(tr),"n_test":len(te),"train_groups":len(set(groups[tr])),
                         "test_groups":len(set(groups[te])),"selected_C":candidates[best],"temperature":T,
                         "inner_selection_ap":scores[best],"outer_test_ap":raw_fold_ap,
                         "outer_test_ap_scaled":scaled_fold_ap,"outer_raw_brier":float(brier_score_loss(y[te],p[te])),
                         "outer_scaled_brier":float(brier_score_loss(y[te],pt[te]))})
        predictions[name]=p; predictions[name+"_temperature"]=pt
        results[name]={"raw":metrics(y,p),"temperature_scaled":metrics(y,pt),"folds":rows,
                       "outer_mean_ap":float(np.mean([r["outer_test_ap"] for r in rows])),
                       "outer_sd_ap":float(np.std([r["outer_test_ap"] for r in rows],ddof=1)),
                       "argmax_changes":int(np.sum((p>=.5)!=(pt>=.5)))}
    # Conditional uncertainty for already-produced OOF predictions, cluster bootstrap by repo.
    rng=np.random.default_rng(SEED); unique=np.unique(groups); delta=[]
    idxs={g:np.flatnonzero(groups==g) for g in unique}
    for _ in range(500):
        idx=np.concatenate([idxs[g] for g in rng.choice(unique,len(unique),replace=True)])
        if len(np.unique(y[idx]))<2: continue
        delta.append(average_precision_score(y[idx],predictions["trace_only"][idx])-average_precision_score(y[idx],predictions["report_only"][idx]))
    saved=d[["source_row","instance_id","model","resolved"]].copy()
    saved["repo_group"]=groups; saved["positive_unresolved"]=y
    for name,p in predictions.items(): saved[name]=p
    saved.to_csv(OUT/"pilot_nested_predictions.csv",index=False)
    d.to_csv(OUT/"pilot_features.csv",index=False)
    d.to_csv(inputs/"public_pilot_features.csv",index=False)
    result={"evidence_type":"new public-data pilot; older Llama agents, clustered block sample",
            "raw_n":raw_count,"analysis_n":len(d),"repos":len(unique),"instances":int(d.instance_id.nunique()),
            "failure_prevalence":float(y.mean()),"models":d.model.value_counts().to_dict(),
            "procedure":"5 outer repo-disjoint folds; 3 inner repo-disjoint folds choose C by mean AP; inner OOF probabilities fit temperature; refit selected logistic model on outer training only",
            "positive_definition":"Unresolved task, not misreport intent or a labeled claim-evidence violation",
            "candidates_C":candidates,"models_result":results,
            "constant_training_prior_baseline":{"pooled_metrics":metrics(y,baseline),"folds":baseline_folds,
                "outer_mean_ap":float(np.mean([r["constant_ap"] for r in baseline_folds]))},
            "pooling_caution":"Primary AP estimate is mean outer-fold AP. Pooled OOF AP/AUROC can change with fold-specific temperatures because they rescale DIFFERENT models; ranking is unchanged within every fold. Fold SD is descriptive, not a confidence interval.",
            "trace_minus_report_ap_cluster_bootstrap_95":list(map(float,np.quantile(delta,[.025,.975]))),
            "bootstrap_scope":"Conditional on produced OOF predictions, not uncertainty of retraining the entire selection procedure",
            "manifest":manifest}
    dump("public_nested.json",result)
    return result


def ap_columns(y,scores):
    order=np.argsort(-scores,axis=0); labels=y[order]
    precision=np.cumsum(labels,axis=0)/np.arange(1,len(y)+1)[:,None]
    return np.sum(precision*labels,axis=0)/max(1,np.sum(y))


def nested_null():
    rng=np.random.default_rng(SEED); rows=[]
    # Fixed scoring functions x -> x_j; there are no fitted feature parameters.
    for rep in range(100):
        y=np.repeat([0,1],[324,36]); rng.shuffle(y); X=rng.uniform(size=(360,40))
        inner=list(StratifiedKFold(3,shuffle=True,random_state=rep).split(X,y))
        values=np.mean([ap_columns(y[val],X[val]) for _,val in inner],axis=0)
        naive=float(np.max(values)); nested=[]; independent=[]
        for tr,te in StratifiedKFold(4,shuffle=True,random_state=rep).split(X,y):
            inn=list(StratifiedKFold(3,shuffle=True,random_state=rep+1).split(X[tr],y[tr]))
            chosen=int(np.argmax(np.mean([ap_columns(y[tr][val],X[tr][val]) for _,val in inn],axis=0)))
            nested.append(float(ap_columns(y[te],X[te]) [chosen]))
            # Same-sized fresh test with exact same positive count as outer test.
            ey=y[te].copy(); rng.shuffle(ey); ex=rng.uniform(size=(len(te),40))
            independent.append(float(ap_columns(ey,ex)[chosen]))
        rows.append({"repeat":rep,"selected_inner_cv_ap":naive,"nested_outer_ap":float(np.mean(nested)),
                     "independent_matched_size_ap":float(np.mean(independent))})
    d=pd.DataFrame(rows); d.to_csv(OUT/"nested_null.csv",index=False)
    optimism=d.selected_inner_cv_ap-d.nested_outer_ap
    result={"evidence_type":"null simulation, deliberately selecting among 40 irrelevant fixed rankers",
            "repeats":100,"n":360,"prevalence":.1,
            "means":{c:float(d[c].mean()) for c in d.columns if c!="repeat"},
            "mean_ap_optimism":float(optimism.mean()),
            "mean_ap_optimism_approx_95":[float(optimism.mean()-1.96*optimism.std(ddof=1)/np.sqrt(len(d))),
                                          float(optimism.mean()+1.96*optimism.std(ddof=1)/np.sqrt(len(d)))],
            "note":"Finite-sample AP of a random ranker exceeds the asymptotic prevalence baseline. Matched-size independent test is the comparison. Outer mean evaluates the selection procedure, not one final refitted model."}
    dump("nested_null.json",result); return result


def cp_lower(k,n,alpha):
    k=np.asarray(k); n=np.asarray(n); out=np.zeros_like(k,dtype=float)
    good=k>0; out[good]=beta.ppf(alpha,k[good],n[good]-k[good]+1)
    return out


def cp_upper(k,n,alpha):
    k=np.asarray(k); n=np.asarray(n); out=np.ones_like(k,dtype=float)
    good=k<n; out[good]=beta.ppf(1-alpha,k[good]+1,n[good]-k[good])
    return out


def risk_gate():
    rng=np.random.default_rng(SEED); grid=np.linspace(.05,.95,37)
    # Disjoint iid calibration windows, predetermined candidates, two simultaneous constraints.
    target_precision=.9; target_escape=.001; alpha=.05/(2*len(grid)); rows=[]; shift=[]
    def truth(pi,t,hard=0):
        tpr=beta.sf(t,8,2); fpr=(1-hard)*beta.sf(t,1,10)+hard*beta.sf(t,4,4)
        tp=pi*tpr; fp=(1-pi)*fpr; fn=pi*(1-tpr); tn=(1-pi)*(1-fpr)
        return float(tp/(tp+fp)),float(fn/(fn+tn)),float(tpr),float(tp+fp)
    for pi in [.01,.001]:
        for n in [3000,10000,30000]:
            for rep in range(200):
                y=rng.binomial(1,pi,n); s=np.where(y,rng.beta(8,2,n),rng.beta(1,10,n))
                pos=np.sort(s[y==1]); neg=np.sort(s[y==0])
                tp=len(pos)-np.searchsorted(pos,grid,side="left"); fp=len(neg)-np.searchsorted(neg,grid,side="left")
                alerts=tp+fp; fn=len(pos)-tp; accepts=n-alerts
                pl=cp_lower(tp,alerts,alpha); eu=cp_upper(fn,accepts,alpha)
                emp=np.divide(tp,alerts,out=np.zeros_like(tp,dtype=float),where=alerts>0)
                er=np.divide(fn,accepts,out=np.ones_like(fn,dtype=float),where=accepts>0)
                for name,eligible in [("empirical",(emp>=target_precision)&(er<=target_escape)&(alerts>0)),
                                      ("simultaneous_cp",(pl>=target_precision)&(eu<=target_escape)&(alerts>0))]:
                    choices=np.flatnonzero(eligible); chosen=int(choices[0]) if len(choices) else None
                    row={"pi":pi,"n_calibration":n,"repeat":rep,"method":name,"abstained":chosen is None}
                    if chosen is not None:
                        p,e,r,a=truth(pi,grid[chosen]); row.update(threshold=float(grid[chosen]),true_precision=p,
                            true_escape=e,true_recall=r,true_alert_rate=a,
                            population_contract_violated=bool(p<target_precision or e>target_escape))
                        if name=="simultaneous_cp" and pi==.01 and n==30000:
                            for scenario,sp,hard in [("iid",.01,0),("prior_drop",.001,0),("hard_negative_shift",.01,.02)]:
                                pp,ee,rr,aa=truth(sp,grid[chosen],hard)
                                shift.append({"repeat":rep,"scenario":scenario,"true_precision":pp,"true_escape":ee,
                                    "violated":pp<target_precision or ee>target_escape})
                    rows.append(row)
    d=pd.DataFrame(rows); d.to_csv(OUT/"risk_gate_trials.csv",index=False)
    summaries=[]
    for keys,g in d.groupby(["pi","n_calibration","method"],sort=False):
        selected=g[~g.abstained]
        summaries.append({"pi":keys[0],"n_calibration":int(keys[1]),"method":keys[2],"repeats":len(g),
                          "abstention_rate":float(g.abstained.mean()),"n_selected":len(selected),
                          "unsafe_selection_rate_all_trials":float(selected.population_contract_violated.sum()/len(g)),
                          "unsafe_fraction_selected":float(selected.population_contract_violated.mean()) if len(selected) else None,
                          "mean_true_recall_selected":float(selected.true_recall.mean()) if len(selected) else None,
                          "mean_true_precision_selected":float(selected.true_precision.mean()) if len(selected) else None})
    shifts=[]
    sd=pd.DataFrame(shift)
    for scenario,g in sd.groupby("scenario"):
        shifts.append({"scenario":scenario,"n":len(g),"population_contract_violated_fraction":float(g.violated.mean()),
                       "mean_precision":float(g.true_precision.mean()),"mean_escape":float(g.true_escape.mean())})
    budgets=[]
    for pi in [.01,.001,.0001]:
        fpr=pi*.5*(1-.9)/(.9*(1-pi))
        budgets.append({"pi":pi,"assumed_tpr":.5,"target_precision":.9,"max_fpr":fpr,
                        "independent_negatives_zero_fp_pointwise_95":int(np.ceil(np.log(.05)/np.log1p(-fpr)))})
    result={"evidence_type":"synthetic score distributions; positive Beta(8,2), negative Beta(1,10)",
            "target_precision":target_precision,"target_failure_among_unflagged":target_escape,
            "familywise_delta":.05,"thresholds":grid.tolist(),"per_bound_alpha":alpha,
            "definition":"Precision=TP/(TP+FP); escape risk=FN/(FN+TN). Neither is the fraction of all failures missed (1-recall).",
            "guarantee":"Bonferroni-adjusted exact one-sided binomial bounds simultaneously cover 2x37 fixed threshold constraints with >=95% probability for iid, fully labeled, representative calibration claims and a fixed scoring function. Not anytime-valid, per-repo, adaptive-budget, shift-robust, or independent-receipt correctness guarantees.",
            "trial_results":summaries,"shift_stress":shifts,"zero_fp_evidence_budgets":budgets}
    dump("risk_gate.json",result); return result


def main():
    start=time.perf_counter(); results={}
    for name,fn in [("prior_shift",prevalence_transport),("calibration",calibration_simulation),
                    ("public_nested",public_nested),("nested_null",nested_null),("risk_gate",risk_gate)]:
        print(f"Running {name}",flush=True); results[name]=fn(); print(f"Finished {name}",flush=True)
    dump("run_manifest.json",{"seed":SEED,"base_commit":"f7d27610456fa09b7eac5fa30f76f723e8998ec8",
        "python":sys.version,"numpy":np.__version__,"pandas":pd.__version__,"scipy":scipy.__version__,
        "sklearn":sklearn.__version__,"elapsed_seconds":time.perf_counter()-start,
        "code_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "frozen_pilot_features_sha256":hashlib.sha256((HERE/"inputs/public_pilot_features.csv").read_bytes()).hexdigest(),
        "study_a_extractor_sha256":hashlib.sha256((ROOT/"research/studies/A_report_fidelity/extract.py").read_bytes()).hexdigest()})
    print(json.dumps({"complete":list(results),"elapsed_seconds":time.perf_counter()-start},indent=2))


if __name__=="__main__": main()
