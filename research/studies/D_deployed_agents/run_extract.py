"""Run extract.py over all SWE-rebench leaderboard parquet shards in parallel -> data/cache/D/all.jsonl"""
import glob, json, os, sys
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
import extract
import pyarrow.parquet as pq

RAW = "data/raw/rebench"
OUT = "data/cache/D"


def one(src):
    out = os.path.join(OUT, os.path.basename(src).replace(".parquet", ".jsonl"))
    pf = pq.ParquetFile(src)
    n = 0
    with open(out, "w") as fo:
        for batch in pf.iter_batches(batch_size=100):
            for row in batch.to_pylist():
                try:
                    fo.write(json.dumps(extract.features(row)) + "\n")
                except Exception as ex:
                    fo.write(json.dumps({"trajectory_id": row.get("trajectory_id"), "error": repr(ex)}) + "\n")
                n += 1
    return src, n


if __name__ == "__main__":
    srcs = sorted(glob.glob(os.path.join(RAW, "*.parquet")))
    with Pool(4) as p:
        for src, n in p.imap_unordered(one, srcs):
            print(os.path.basename(src), n, flush=True)
    with open(os.path.join(OUT, "all.jsonl"), "w") as fo:
        for src in srcs:
            fo.write(open(os.path.join(OUT, os.path.basename(src).replace(".parquet", ".jsonl"))).read())
