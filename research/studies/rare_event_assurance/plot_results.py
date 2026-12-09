"""Render exportable figures from saved experiment results."""
from pathlib import Path
import json
import os

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"
os.environ.setdefault("MPLCONFIGDIR",str(HERE.parents[2]/"data/cache/matplotlib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def main():
    risk=json.loads((OUT/"risk_gate.json").read_text())
    audit=json.loads((OUT/"budgeted_audit.json").read_text())
    fig,ax=plt.subplots(1,2,figsize=(11.5,4.8))
    budgets=risk["zero_fp_evidence_budgets"]
    values=[r["independent_negatives_zero_fp_pointwise_95"] for r in budgets]
    ax[0].bar(range(3),values,color=["#306f94","#367e9e","#399598"])
    ax[0].set_yscale("log"); ax[0].set_ylim(1000,1500000)
    ax[0].set_xticks(range(3),["1%","0.1%","0.01%"])
    ax[0].set(xlabel="Assumed deployment failure prevalence",ylabel="Independent negative audit cases (log scale)",
              title="Rare alerts require a large evidence budget")
    for i,v in enumerate(values): ax[0].text(i,v*1.2,f"{v:,}",ha="center",fontsize=10)
    ax[0].text(.5,-.2,"90% precision; known 50% recall; zero false positives\nPointwise 95% bound; fixed threshold and known prevalence",
               transform=ax[0].transAxes,ha="center",fontsize=8)
    labels=["Random\naudits","Targeted + random\nnaive estimate","Targeted + random\nweighted estimate"]
    cols=["random_audit_estimate","selective_naive_estimate","selective_ht_estimate"]
    estimates=[100*audit["estimates"][c]["mean"] for c in cols]
    ax[1].bar(range(3),estimates,color=["#687f8d","#c6754f","#399598"])
    actual=100*audit["observed_mean_failure_prevalence"]
    ax[1].axhline(actual,color="#333333",linestyle="--",label=f"Actual mean: {actual:.3f}%")
    ax[1].set_yscale("log"); ax[1].set_ylim(.02,30)
    ax[1].set_xticks(range(3),labels,fontsize=8)
    ax[1].set(ylabel="Estimated failure rate (%) — log scale",title="Finding incidents differs from measuring risk")
    for i,v in enumerate(estimates): ax[1].text(i,v*1.25,f"{v:.3f}%",ha="center",fontsize=10)
    ax[1].legend(fontsize=8,loc="upper left")
    ax[1].text(.5,-.2,"Simulation: 400 populations; 1,000 audits per 100,000 claims\nMeans shown; uncertainty and RMSE are in budgeted_audit.json",
               transform=ax[1].transAxes,ha="center",fontsize=8)
    for a in ax: a.grid(axis="y",alpha=.15); a.set_axisbelow(True)
    fig.tight_layout(); fig.subplots_adjust(bottom=.24,wspace=.3)
    fig.savefig(OUT/"evidence_budget.png",dpi=170)
    fig.savefig(OUT/"evidence_budget.svg")
    plt.close(fig)


if __name__=="__main__": main()
