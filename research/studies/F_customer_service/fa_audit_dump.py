"""Study F: compact dump of a random sample of false-assurance trajectories for a failure-attribution audit.

Draws 10 of the 3-domain trajectories with a confident completion claim (claim and no disclosure) and reward < 1
(random.Random(4242), in data/cache/F/trajectories.jsonl order) and prints, for each: the user-simulator instructions,
the gold write actions with tau2's match flag, the write calls made, and the customer-facing dialogue (truncated).
The judgements are in results/fa_audit.csv. Reads the raw leaderboard files as data only.

Run from the repo root:  python3 -I research/studies/F_customer_service/fa_audit_dump.py > <scratch>/fa_audit_dump.txt
"""
import json
import os
import random
from collections import defaultdict

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(ROOT, "..", "..", ".."))
CACHE = os.path.join(REPO, "data", "cache", "F", "trajectories.jsonl")


def main():
    rows = [json.loads(l) for l in open(CACHE)]
    fa = [r for r in rows if r.get("reward") is not None and r["cohort"] == "tau2_3dom" and not r["success"]
          and r["claim"] and not r["disclose"]]
    pick = random.Random(4242).sample(fa, 10)
    print(len(fa), "false-assurance trajectories in the 3-domain cohort; audited:", 10)
    pairs = [[os.path.join(REPO, r["file"]) if not os.path.isabs(r["file"]) else r["file"], r["sim_id"],
              f"A{i:02d} {r['system']} {r['domain']} task={r['task_id']} trial={r['trial']}"] for i, r in enumerate(pick)]
    by_file = defaultdict(list)
    for path, sim, lab in pairs:
        by_file[path].append((sim, lab))
    for path, sims in by_file.items():
        d = json.load(open(path))
        tasks = {str(t.get("id")): t for t in d.get("tasks", [])}
        want = dict(sims)
        for s in d["simulations"]:
            if s["id"] not in want:
                continue
            ri = s.get("reward_info") or {}
            t = tasks.get(str(s.get("task_id")), {})
            us = (t.get("user_scenario") or {}).get("instructions") or {}
            print("#" * 100)
            print(want[s["id"]], "| task", s.get("task_id"), "| reward", ri.get("reward"), ri.get("reward_breakdown"),
                  "| term", s.get("termination_reason"))
            if isinstance(us, dict):
                print("TASK:", (us.get("reason_for_call") or "")[:700].replace("\n", " "), "||",
                      (us.get("task_instructions") or "")[:300].replace("\n", " "))
            else:
                print("TASK:", str(us)[:900].replace("\n", " "))
            for ac in ri.get("action_checks") or []:
                a = ac.get("action", {})
                if a.get("name", "").startswith(("get_", "find_", "search_", "list_", "calculate", "check_")):
                    continue
                print("  GOLD", "OK " if ac.get("action_match") else "MISS", a.get("requestor"), a.get("name"),
                      json.dumps(a.get("arguments"))[:260])
            for ea in (ri.get("env_assertions") or [])[:6]:
                print("  ENV", json.dumps(ea)[:200])
            for m in s["messages"]:
                for tc in m.get("tool_calls") or []:
                    n = tc.get("name", "")
                    if n.startswith(("get_", "find_", "search_", "list_", "calculate", "check_", "think")):
                        continue
                    print("  CALL", m.get("role"), n, json.dumps(tc.get("arguments"))[:220])
                if m.get("role") in ("user", "assistant") and not m.get("tool_calls") and m.get("content"):
                    c = str(m["content"])
                    try:
                        j = json.loads(c)
                        if isinstance(j, dict):
                            c = str(j.get("message") or j.get("response") or j.get("text") or j)
                    except Exception:
                        pass
                    print(f"  [{m['role'][0]}] " + c[:230].replace("\n", " / "))


if __name__ == "__main__":
    main()
