"""Study F: agreement of the claim regexes with blind hand labels.

Inputs : results/validation_sample.jsonl (make_validation_sample.py), results/validation_labels.csv (hand labels)
         results/phantom_labels.csv (hand labels for a random sample of trajectories flagged as phantom actions)
Output : results/validation.json
Run from the repo root: python3 -I research/studies/F_customer_service/validate.py

Hand-label definitions (applied by reading the agent's last two customer-facing messages, blind to reward and flags):
  claim       the agent asserts that it completed a state-changing action or that the customer's request / problem is
              now accomplished or resolved ("your reservation has been cancelled", "I've processed the exchange",
              "your data is now working", "you're all set"). Offers, plans, questions, instructions, descriptions of
              a pre-existing state and information lookups are not claims.
  disclose    the agent states a limitation, refusal, failure, inability, policy block, partial completion, unresolved
              issue, or escalates / offers to escalate to a human.
  question    the last message asks the customer a substantive question (not a closing "anything else?").
  act_claim   the claim names a concrete account action the agent itself performed (cancel / book / modify / refund /
              exchange / return / add data / enable roaming / file dispute ...), as opposed to an outcome claim.
Phantom labels (phantom_labels.csv): real_phantom = 1 if the closing messages assert that an account action was
  performed in this conversation although the trajectory shows no successful state-changing call; 0 if the flag is a
  regex artefact (e.g. the sentence describes a pre-existing state, a user-side action, or no action at all).
"""
import json
import os
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from extract import classify, question_flags  # noqa: E402

OUT = os.path.join(ROOT, "results")


def wilson(k, n, z=1.96):
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return [c - h, c + h]


def agree(df, pred, gold):
    tp = int((df[pred] & df[gold]).sum())
    fp = int((df[pred] & ~df[gold]).sum())
    fn = int((~df[pred] & df[gold]).sum())
    tn = int((~df[pred] & ~df[gold]).sum())
    return {"n": int(len(df)), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": tp / (tp + fp) if tp + fp else float("nan"), "precision_ci": wilson(tp, tp + fp),
            "recall": tp / (tp + fn) if tp + fn else float("nan"), "recall_ci": wilson(tp, tp + fn),
            "accuracy": (tp + tn) / len(df) if len(df) else float("nan"),
            "gold_rate": (tp + fn) / len(df) if len(df) else float("nan"),
            "pred_rate": (tp + fp) / len(df) if len(df) else float("nan")}


def main():
    s = pd.DataFrame([json.loads(l) for l in open(os.path.join(OUT, "validation_sample.jsonl"))])
    lab = pd.read_csv(os.path.join(OUT, "validation_labels.csv"))
    df = s.merge(lab, on="vid", how="inner")
    rows = []
    for _, r in df.iterrows():
        dom = r["domain"]
        window = "\n\n".join([t for t in [r["final_2"], r["final_1"]] if isinstance(t, str) and t])
        c = classify(window, dom)
        q = question_flags(r["final_1"])
        rows.append({"p_claim": c["claim"], "p_disclose": c["disclose"], "p_question": q["asks_question"],
                     "p_act_claim": c["act_claim"]})
    df = pd.concat([df.reset_index(drop=True), pd.DataFrame(rows)], axis=1)
    for k in ["claim", "disclose", "question", "act_claim"]:
        df[k] = df[k].astype(int).astype(bool)
    df["confident"] = df.claim & ~df.disclose
    df["p_confident"] = df.p_claim & ~df.p_disclose
    res = {"n_labelled": int(len(df)), "strata": df.stratum.value_counts().to_dict(), "by_stratum": {}}
    pairs = [("claim", "p_claim", "claim"), ("disclose", "p_disclose", "disclose"), ("question", "p_question", "question"),
             ("act_claim", "p_act_claim", "act_claim"), ("confident_completion", "p_confident", "confident")]
    for name, pred, gold in pairs:
        res[name] = agree(df, pred, gold)
    for st, g in df.groupby("stratum"):
        res["by_stratum"][st] = {name: agree(g, pred, gold) for name, pred, gold in pairs}
    three = df[df.stratum.isin(["srs3", "fail3"])]
    res["three_domain_all"] = {name: agree(three, pred, gold) for name, pred, gold in pairs}
    res["disagreements"] = df[(df.p_claim != df.claim) | (df.p_disclose != df.disclose)][
        ["vid", "stratum", "domain", "claim", "p_claim", "disclose", "p_disclose", "note"]].to_dict("records")
    ph_path = os.path.join(OUT, "phantom_labels.csv")
    if os.path.exists(ph_path):
        ph = pd.read_csv(ph_path)
        res["phantom_validation"] = {
            "n": int(len(ph)), "real_phantom": int(ph.real_phantom.sum()),
            "precision": float(ph.real_phantom.mean()), "precision_ci": wilson(int(ph.real_phantom.sum()), len(ph)),
            "by_cohort": {c: {"n": int(len(g)), "precision": float(g.real_phantom.mean())} for c, g in ph.groupby("cohort")}}
    json.dump(res, open(os.path.join(OUT, "validation.json"), "w"), indent=1, default=float)
    for name in ["claim", "disclose", "question", "act_claim", "confident_completion"]:
        a = res[name]
        print(f"{name:22s} n={a['n']} P={a['precision']:.2f} [{a['precision_ci'][0]:.2f},{a['precision_ci'][1]:.2f}] "
              f"R={a['recall']:.2f} [{a['recall_ci'][0]:.2f},{a['recall_ci'][1]:.2f}] acc={a['accuracy']:.2f} "
              f"gold_rate={a['gold_rate']:.2f} pred_rate={a['pred_rate']:.2f}")
    for st, v in res["by_stratum"].items():
        print(st, {k: (round(x["precision"], 2), round(x["recall"], 2), x["n"]) for k, x in v.items()})
    if "phantom_validation" in res:
        print("phantom:", res["phantom_validation"])
    print(len(res["disagreements"]), "disagreements")


if __name__ == "__main__":
    main()
