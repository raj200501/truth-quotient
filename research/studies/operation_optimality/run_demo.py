"""Run Merkle/source/Lean minimum-operation certification on real Git changes.

Reuses the connected two-shortcut experiment, then saves a compact, checkable
optimality result. Detailed runtime and workload files stay in the output tree.
"""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from tq.certify import sha256
from tq.verify_change import check_certificate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=ROOT/"data/cache/operation-optimality/demo")
    parser.add_argument("--lean",default=str(ROOT/".venv/bin/lean"))
    parser.add_argument("--save-results",type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    subprocess.run([sys.executable,str(ROOT/"research/studies/change_verification/run_demo.py"),
                    "--output",str(output),"--lean",args.lean],cwd=ROOT,check=True,capture_output=True,text=True)
    report = json.loads((output/"verified/report.json").read_text())
    rows = {row["function"]:row for row in report["functions"]}
    assert rows["top_posts"]["optimality"]["proposed_change_status"]=="proven_in_cost_model"
    assert rows["shortlist"]["optimality"]["proposed_change_status"]=="unknown"
    assert all(row["optimality"]["proof"]["status"]=="checked" for row in rows.values())
    freshness = check_certificate(output/"verified/certificate.json",output/"fixture-repository")
    assert freshness["status"]=="current", freshness
    summary = {"schema":"tq-operation-optimality-experiment-v1",
               "baseline_commit":report["base_commit"],"baseline_root":report["baseline_root"],
               "candidate_root":report["candidate_root"],"toolkit_hashes":report["toolkit_hashes"],
               "functions":{name:{key:row[key] for key in ["baseline","candidate","optimality","coverage","runtime"]}
                            for name,row in rows.items()},
               "freshness_after_restoring_helper":freshness,
               "helper_mutation_experiment":json.loads((output/"summary.json").read_text())["freshness_after_helper_edit"],
               "interpretation":"Minimum in an explicit abstract operation model under B, not optimal Python runtime or arbitrary-code verification"}
    (output/"optimality-summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    if args.save_results:
        target = args.save_results.resolve()
        if target.exists():
            raise SystemExit("Choose a new results directory; existing saved artifacts are preserved")
        target.mkdir(parents=True)
        for name,row in rows.items():
            source = output/"verified"/row["artifact_directory"]
            shutil.copytree(source/"optimization",target/name/"optimization")
            shutil.copytree(source/"sources",target/name/"sources")
        summary["saved_artifact_hashes"] = {p.relative_to(target).as_posix():sha256(p)
                                           for p in sorted(target.rglob("*")) if p.is_file()}
        (target/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({"report":str(output/"optimality-summary.json"),
                      "functions":{name:{"supplied_candidate":row["optimality"]["proposed_change_status"],
                                         "synthesized":row["optimality"]["status"],
                                         "condition_comparison":row["optimality"]["condition_comparison"]}
                                   for name,row in rows.items()}},indent=2))


if __name__ == "__main__":
    main()
