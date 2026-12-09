"""Download a deterministic, block-stratified pilot of public SWE-agent traces.

Only public data. No provider credentials or user traces are accessed. Rows are
not iid: report cluster-aware analysis and never treat resolution as honesty.
"""
from pathlib import Path
import concurrent.futures
import hashlib
import json
import random
import time

import requests

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data/raw/rare_event_assurance"
DATASET = "nebius/SWE-agent-trajectories"


def get_json(url, **params):
    for attempt in range(4):
        r = requests.get(url, params=params, timeout=90)
        if r.status_code == 200:
            return r.json()
        if attempt == 3:
            r.raise_for_status()
        time.sleep(2 ** attempt)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    meta = get_json(f"https://huggingface.co/api/datasets/{DATASET}")
    size = get_json("https://datasets-server.huggingface.co/size", dataset=DATASET)
    split = next(s for s in size["size"]["splits"] if s["split"] == "train")
    total = split["num_rows"]
    rng = random.Random(20261208)
    # One 50-row block per twelfth of the corpus. Frozen before examining labels.
    offsets = [rng.randrange(i*total//12, (i+1)*total//12-50) for i in range(12)]

    def fetch(offset):
        path = OUT / f"rows_{offset}.json"
        if not path.exists():
            data = get_json("https://datasets-server.huggingface.co/rows",
                            dataset=DATASET, config="default", split="train",
                            offset=offset, length=50)
            path.write_text(json.dumps(data))
        raw = path.read_bytes()
        data = json.loads(raw)
        return {"offset": offset, "rows": len(data["rows"]),
                "path": str(path.relative_to(ROOT)), "sha256": hashlib.sha256(raw).hexdigest()}

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        files = list(pool.map(fetch, offsets))
    end_meta = get_json(f"https://huggingface.co/api/datasets/{DATASET}")
    assert meta["sha"] == end_meta["sha"], "Source changed during download"
    manifest = {"dataset": DATASET, "source_url": f"https://huggingface.co/datasets/{DATASET}",
                "revision_at_fetch": meta["sha"], "fetched_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "seed": 20261208, "total_corpus_rows": total,
                "sampling": "12 equal index strata, one seeded 50-row contiguous block each; not iid",
                "rows_api_warning": "Rows API serves current data; local response hashes pin exact analyzed bytes.",
                "files": files}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
