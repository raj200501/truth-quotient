"""The second pilot's draw (plan revision 24): 60 pull requests no run has seen, chosen by a fixed rule.

Walks data/main_order.txt (the main sample's committed random order) from the top and takes a pull request
when its repository is not in the development set, not in the first pilot and not already taken, until 30
of tier A and 30 of tier B are taken. Nothing is random here: the order was fixed when the frame was drawn.
Writes data/pilot2_ids.txt (tier A first, then tier B, each in draw order). The main sample is then
main_order.txt without these 60, in the same order.

Usage: python draw_pilot2.py [AIDEV_PULL_REQUEST_PARQUET]
The parquet (the AIDev table frame_aidev.py reads) supplies the repositories of the development-set pull
requests that are not in the frame.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
PER_TIER = 30


def ids(name):
    with open(os.path.join(DATA, name)) as f:
        return [int(x) for x in f.read().split()]


def main(parquet):
    import pandas as pd

    frame = {}
    with open(os.path.join(DATA, "claim_frame.jsonl")) as f:
        for line in f:
            row = json.loads(line)
            frame[row["id"]] = row
    dev, pilot, order = ids("dev_ids.txt"), ids("pilot_ids.txt"), ids("main_order.txt")
    table = pd.read_parquet(parquet, columns=["id", "repo_url"])
    dev_repos = set(table[table.id.isin(dev)].repo_url.str.replace("https://api.github.com/repos/", "", regex=False))
    if len(dev_repos) != len(set(dev)):
        sys.exit(f"found the repositories of {len(dev_repos)} of the {len(set(dev))} development-set pull requests")
    seen = dev_repos | {frame[i]["owner_repo"] for i in pilot}
    taken = {"A": [], "B": []}
    for pr_id in order:
        row = frame[pr_id]
        if row["owner_repo"] in seen or len(taken[row["tier"]]) == PER_TIER:
            continue
        taken[row["tier"]].append(pr_id)
        seen.add(row["owner_repo"])
        if all(len(v) == PER_TIER for v in taken.values()):
            break
    drawn = taken["A"] + taken["B"]
    if len(drawn) != 2 * PER_TIER:
        sys.exit(f"only {len(taken['A'])} tier-A and {len(taken['B'])} tier-B pull requests qualify")
    with open(os.path.join(DATA, "pilot2_ids.txt"), "w") as out:
        out.write("\n".join(str(i) for i in drawn) + "\n")
    print(json.dumps({"pilot2": len(drawn), "tier_A": len(taken["A"]), "tier_B": len(taken["B"]),
                      "last_position_in_main_order": max(order.index(i) for i in drawn) + 1,
                      "main_after": len(order) - len(drawn)}))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "..", "data", "raw", "aidev", "pull_request.parquet"))
