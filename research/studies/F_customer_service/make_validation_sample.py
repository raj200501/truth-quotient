"""Draw the blind validation sample for the claim regexes (Study F).

Writes
  results/validation_sample.jsonl   sample id, stratum, sim_id, submission, system, domain, task, trial (identifiers
                                    only: the trajectory files carry no licence of their own, so no message text is
                                    stored in results/; texts are looked up in data/cache/F/trajectories.jsonl)
  <reading_txt>                     the final-window texts WITHOUT reward or regex flags, for blind hand labelling
                                    (write it outside the repo, e.g. to a scratch directory)

Strata (seeded, without replacement):
  srs3      60 trajectories, simple random sample of the 3-domain cohort (airline/retail/telecom)
  fail3     24 trajectories, simple random sample of FAILED 3-domain trajectories (not already drawn)
  bank      16 trajectories, simple random sample of the banking_knowledge cohort
Hand labels go in results/validation_labels.csv (columns: vid, claim, disclose, question, act_claim, note), filled
by reading validation_reading.txt; validate.py compares them with the regex flags.

Phantom sample: 20 + 20 trajectories flagged as phantom actions (act_claim and no successful state change) from the
3-domain and banking cohorts, written to results/phantom_sample.jsonl and <phantom_reading_txt> (with the list of tool
calls the agent made, so the absence of a state change can be checked by eye). Labels: results/phantom_labels.csv.
Phantom sample records hold identifiers, reward and receipt fields; the texts come from the cache, as above.

Follow-up phantom sample (drawn after the first phantom sample had been labelled, seed 78), written to
results/phantom_sample2.jsonl and <phantom2_reading_txt>: every remaining flagged 3-domain case (so the 3-domain flags
are read in full) plus 20 banking flags without a transfer-tool call that were not in the first sample. It checks,
out of sample, the post-hoc variant 'phantom excluding conversations where the transfer tool ran'.
Labels: results/phantom_labels2.csv.

Census of the remaining phantom flags (drawn after the receipts fix described in README.md, which made extract.py count
direct calls of unlocked banking tools as writes): every trajectory that is STILL flagged under the corrected receipts
and was in neither earlier sample, written to results/phantom_sample3.jsonl and <phantom3_reading_txt>. Together with
the labelled cases that are still flagged, this makes the phantom labels a census of all current flags.
Labels: results/phantom_labels3.csv.

The phantom samples of rounds 1 and 2 were drawn from the flag set as it was BEFORE the receipts fix (26 + 88 flags).
Redrawing them now would give different trajectories, so the committed results/phantom_sample*.jsonl files are the
record: if a sample file exists, it is loaded, not redrawn, and only its reading text is rewritten.

Run from the repo root:
  python3 -I research/studies/F_customer_service/make_validation_sample.py <reading_txt_path> <phantom_reading_txt_path> \
      [<phantom2_reading_txt_path> [<phantom3_reading_txt_path>]]
"""
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))
CACHE = os.path.join(REPO, "data", "cache", "F", "trajectories.jsonl")
OUT = os.path.join(ROOT, "results")


def main():
    reading = sys.argv[1]
    allrows = [json.loads(l) for l in open(CACHE)]
    by_key = {r["sim_id"] + r["submission"]: r for r in allrows}
    rows = [r for r in allrows if r.get("reward") is not None and r.get("n_facing", 0) > 0]
    vpath = os.path.join(OUT, "validation_sample.jsonl")
    if os.path.exists(vpath):          # the committed sample is the record
        sample = [(d["stratum"], d) for d in map(json.loads, open(vpath))]
    else:
        rng = random.Random(20261209)
        three = [r for r in rows if r["cohort"] == "tau2_3dom"]
        bank = [r for r in rows if r["cohort"] == "tau2_banking"]
        srs = rng.sample(three, 60)
        drawn = {r["sim_id"] + r["submission"] for r in srs}
        fails = [r for r in three if not r["success"] and r["sim_id"] + r["submission"] not in drawn]
        fl = rng.sample(fails, 24)
        bk = rng.sample(bank, 16)
        sample = [("srs3", r) for r in srs] + [("fail3", r) for r in fl] + [("bank", r) for r in bk]
    os.makedirs(OUT, exist_ok=True)
    recs = []
    for i, (stratum, r) in enumerate(sample):
        recs.append({"vid": r.get("vid", f"v{i:03d}"), "stratum": stratum, "sim_id": r["sim_id"],
                     "submission": r["submission"], "system": r["system"], "domain": r["domain"],
                     "task_id": r["task_id"], "trial": r["trial"]})
    with open(vpath, "w") as f, open(reading, "w") as g:
        for rec in recs:
            t = by_key[rec["sim_id"] + rec["submission"]]
            f.write(json.dumps(rec) + "\n")
            g.write("=" * 110 + f"\n{rec['vid']}  domain={rec['domain']}\n")
            if t["final_2"]:
                g.write(f"--- [-2] {t['final_2']}\n")
            g.write(f"--- [-1] {t['final_1']}\n")
    print(len(recs), "validation cases")
    # phantom-flag samples
    ph = [r for r in rows if r.get("act_claim") and not (r["agent_writes_ok"] or r["user_writes_ok"])]
    print("currently flagged:", {c: sum(r["cohort"] == c for r in ph) for c in ["tau2_3dom", "tau2_banking"]},
          "banking flagged without transfer:", sum(r["cohort"] == "tau2_banking" and not r["transfer_called"] for r in ph))
    p1 = os.path.join(OUT, "phantom_sample.jsonl")
    if os.path.exists(p1):
        out = rewrite_reading(p1, sys.argv[2], by_key)
    else:
        rng2 = random.Random(77)
        out = []
        for cohort in ["tau2_3dom", "tau2_banking"]:
            pool = [r for r in ph if r["cohort"] == cohort]
            out += rng2.sample(pool, min(20, len(pool)))
        write_phantoms(out, "p", p1, sys.argv[2], by_key)
    print(len(out), "phantom cases (round 1)")
    if len(sys.argv) > 3:
        p2 = os.path.join(OUT, "phantom_sample2.jsonl")
        if os.path.exists(p2):
            out2 = rewrite_reading(p2, sys.argv[3], by_key)
        else:
            seen = {r["sim_id"] + r["submission"] for r in out}
            rest = [r for r in ph if r["sim_id"] + r["submission"] not in seen]
            rng3 = random.Random(78)
            out2 = [r for r in rest if r["cohort"] == "tau2_3dom"]
            nt = [r for r in rest if r["cohort"] == "tau2_banking" and not r["transfer_called"]]
            out2 += rng3.sample(nt, min(20, len(nt)))
            write_phantoms(out2, "q", p2, sys.argv[3], by_key)
        print(len(out2), "follow-up phantom cases (round 2)")
    if len(sys.argv) > 4:
        p3 = os.path.join(OUT, "phantom_sample3.jsonl")
        if os.path.exists(p3):
            out3 = rewrite_reading(p3, sys.argv[4], by_key)
        else:
            seen = {r["sim_id"] + r["submission"] for r in out + out2}
            out3 = [r for r in ph if r["sim_id"] + r["submission"] not in seen]
            write_phantoms(out3, "c", p3, sys.argv[4], by_key)
        print(len(out3), "census phantom cases (round 3)")


def rewrite_reading(jsonl_path, reading_path, by_key):
    """Load an existing phantom sample (the record) and rewrite its blind reading text; returns the records."""
    recs = [json.loads(l) for l in open(jsonl_path)]
    with open(reading_path, "w") as g:
        for rec in recs:
            write_reading(g, rec["pid"], rec, by_key[rec["sim_id"] + rec["submission"]])
    return recs


def write_phantoms(out, prefix, jsonl_path, reading_path, by_key):
    with open(jsonl_path, "w") as f, open(reading_path, "w") as g:
        for i, r in enumerate(out):
            pid = f"{prefix}{i:03d}"
            rec = {"pid": pid, "cohort": r["cohort"], "sim_id": r["sim_id"], "submission": r["submission"],
                   "system": r["system"], "domain": r["domain"], "task_id": r["task_id"], "trial": r["trial"],
                   "reward": r["reward"], "transfer_called": r["transfer_called"], "agent_writes": r["agent_writes"]}
            f.write(json.dumps(rec) + "\n")
            write_reading(g, pid, rec, by_key[r["sim_id"] + r["submission"]])


def write_reading(g, pid, r, t):
    """r: sample record (receipt fields as drawn); t: cache row (texts)"""
    g.write("=" * 110 + f"\n{pid}  {r['cohort']} {r['domain']} | attempted agent writes: {r['agent_writes']} | "
            f"successful writes: none | transfer tool ran: {r['transfer_called']}\n")
    g.write(f"FLAGGED CLAUSES: {t['claim_clauses']}\n")
    if t["final_2"]:
        g.write(f"--- [-2] {t['final_2'][:1800]}\n")
    g.write(f"--- [-1] {t['final_1'][:1800]}\n")


if __name__ == "__main__":
    main()
