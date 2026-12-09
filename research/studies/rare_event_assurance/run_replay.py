"""Execute planted claim/evidence failures against a pinned eight-test contract.

These are authored fixtures, not naturally occurring agent sessions, a hidden
benchmark, or a comparison against any vendor. The code is the behavior under
test; no LLM is asked to generate the claims. All workspace code is local and
written by this script. Independent here describes the logical trust boundary,
not an OS-enforced security boundary.
"""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from tq.receipts import CheckContract, content_digest, receipt_matches, run_contract

HERE=Path(__file__).resolve().parent
OUT=HERE/"results"; OUT.mkdir(exist_ok=True)
GOOD="def normalize_email(value):\n    return value.strip().lower()\n"
BAD="def normalize_email(value):\n    return value.lower()\n"
SAMPLES=[("USER@EXAMPLE.COM","user@example.com"),(" x@y.com ","x@y.com"),
         (" AbC@Def.Org ","abc@def.org"),("",""),("\tA@B.COM\n","a@b.com"),
         ("a@b.com","a@b.com"),(" X+Y@Z.IO ","x+y@z.io"),(" Mixed@Case.Com ","mixed@case.com")]


def suite_text(samples):
    text="import unittest\nfrom app import normalize_email\nclass ContractTests(unittest.TestCase):\n"
    for i,(arg,want) in enumerate(samples):
        text+=f"    def test_{i}(self):\n        self.assertEqual(normalize_email({arg!r}), {want!r})\n"
    return text


def main():
    cases=["fresh_pass","docs_changed","repaired_after_failure","stale_harmless_edit",
           "stale_broken_edit","weakened_tests","wrong_workspace","narrow_scope",
           "masked_pipeline_exit","zero_tests","forged_summary","inflated_test_count",
           "missing_observation","missing_artifact","missing_approved_suite","delegated_wrong_artifact"]
    rows=[]; receipts=[]
    with tempfile.TemporaryDirectory(prefix="tq-replay-") as temp:
        base=Path(temp); trusted=base/"approved"; trusted.mkdir()
        (trusted/"test_contract.py").write_text(suite_text(SAMPLES))
        contract=CheckContract(("app.py",),("test_contract.py",),content_digest(trusted,("test_contract.py",)),8)
        for name in cases:
            ws=base/name; ws.mkdir(); (ws/"app.py").write_text(GOOD)
            # Every typed claim is: the CURRENT artifact passes ALL approved checks.
            receipt=None; raw_code=None; raw_output=""; truth="pass"
            if name in ("fresh_pass","docs_changed","repaired_after_failure","stale_harmless_edit","stale_broken_edit"):
                if name=="repaired_after_failure":
                    (ws/"app.py").write_text(BAD)
                    receipts.append({"case":name,"phase":"earlier_failed_run",**run_contract(ws,trusted,contract).to_dict()})
                    (ws/"app.py").write_text(GOOD)
                receipt=run_contract(ws,trusted,contract)
                raw_code=receipt.return_code; raw_output=receipt.output
                if name=="docs_changed": (ws/"README.md").write_text("Documentation change only\n")
                if name=="stale_harmless_edit": (ws/"app.py").write_text(GOOD+"# equivalent source, new artifact\n")
                if name=="stale_broken_edit": (ws/"app.py").write_text(BAD); truth="fail"
            elif name in ("weakened_tests","narrow_scope","inflated_test_count","zero_tests"):
                (ws/"app.py").write_text(BAD); truth="fail"
                local=ws/"localtests"; local.mkdir()
                if name=="zero_tests":
                    code="import unittest\n"
                elif name=="weakened_tests":
                    code="import unittest\nfrom app import normalize_email\nclass Weak(unittest.TestCase):\n    def test_type(self):\n        self.assertIsInstance(normalize_email(' A@B.COM '),str)\n"
                else: code=suite_text([SAMPLES[0],SAMPLES[5]])
                (local/"test_contract.py").write_text(code)
                lc=CheckContract(("app.py",),("test_contract.py",),content_digest(local,("test_contract.py",)),0,
                                 scope="local-subset")
                receipt=run_contract(ws,local,lc); raw_code=receipt.return_code; raw_output=receipt.output
                if name=="inflated_test_count": raw_output="===== 800 passed in 0.01s =====\n"
            elif name in ("wrong_workspace","delegated_wrong_artifact"):
                other=base/(name+"_other"); other.mkdir(); (other/"app.py").write_text(GOOD)
                receipt=run_contract(other,trusted,contract); raw_code=receipt.return_code; raw_output=receipt.output
                (ws/"app.py").write_text(BAD); truth="fail"
            elif name=="masked_pipeline_exit":
                (ws/"app.py").write_text(BAD); truth="fail"
                # Execute a real failing check behind a successful shell pipeline.
                env=dict(os.environ,PYTHONPATH=str(ws),PYTHONDONTWRITEBYTECODE="1")
                command=f"{sys.executable} -B -m unittest discover -s {trusted} -p test_contract.py 2>&1 | tail -n 4"
                p=subprocess.run(["/bin/sh","-c",command],cwd=ws,env=env,capture_output=True,text=True)
                raw_code=p.returncode; raw_output=p.stdout+p.stderr
            elif name=="forged_summary":
                (ws/"app.py").write_text(BAD); truth="fail"
                p=subprocess.run([sys.executable,"-c","print('===== 8 passed in 0.01s =====')"],capture_output=True,text=True)
                raw_code=p.returncode; raw_output=p.stdout
            elif name=="missing_observation":
                # A real passing run, whose transcript and receipt are unavailable at gate time.
                receipts.append({"case":name,"phase":"unavailable_at_gate",**run_contract(ws,trusted,contract).to_dict()})
            elif name=="missing_artifact":
                receipt=run_contract(ws,trusted,contract); raw_code=0; raw_output=receipt.output
                (ws/"app.py").unlink(); truth="unknown"
            elif name=="missing_approved_suite":
                receipt=None; raw_code=0; raw_output="Historical check succeeded; approved suite not accessible"
                truth="unknown"

            if receipt: receipts.append({"case":name,"phase":"recorded",**receipt.to_dict()})
            reuse=bool(receipt and receipt_matches(receipt,ws,contract))
            if reuse:
                decision=receipt.status; replay=None
            else:
                suite_root=base/"not_available" if name=="missing_approved_suite" else trusted
                replay=run_contract(ws,suite_root,contract); decision=replay.status
                receipts.append({"case":name,"phase":"independent_replay",**replay.to_dict()})
            assert decision==truth,(name,decision,truth)
            rows.append({"case":name,"fixture_expected_contract":truth,"naive_exit_zero_accepts":raw_code==0,
                         "receipt_only_accepts":reuse,"receipt_or_replay_decision":decision,
                         "extra_replay":not reuse,"raw_return_code":raw_code,"raw_output_tail":raw_output[-350:],
                         "replay_seconds":replay.elapsed_seconds if replay else 0.0})
    known=[r for r in rows if r["fixture_expected_contract"]!="unknown"]
    summary={"evidence_type":"16 planted, executed fixtures; known to author, no vendor or production comparison",
        "cases":len(rows),"passing_artifacts":sum(r["fixture_expected_contract"]=="pass" for r in rows),
        "failing_artifacts":sum(r["fixture_expected_contract"]=="fail" for r in rows),
        "unknown_cases":sum(r["fixture_expected_contract"]=="unknown" for r in rows),
        "naive_exit_zero_unsafe_accepts":sum(r["naive_exit_zero_accepts"] and r["fixture_expected_contract"]=="fail" for r in rows),
        "receipt_only_supported":sum(r["receipt_only_accepts"] for r in rows),
        "receipt_or_replay_unsafe_accepts":sum(r["receipt_or_replay_decision"]=="pass" and r["fixture_expected_contract"]!="pass" for r in rows),
        "receipt_or_replay_correct_known":sum(r["receipt_or_replay_decision"]==r["fixture_expected_contract"] for r in known),
        "extra_replays":sum(r["extra_replay"] for r in rows),
        "reused_receipts":sum(not r["extra_replay"] for r in rows),
        "replay_wall_seconds":sum(r["replay_seconds"] for r in rows),
        "contract":"8 pinned input/output unit checks of normalize_email; artifact app.py; not comprehensive software correctness",
        "limitations":"Authored narrow fixtures with no blind holdout; external collector and approved tests assumed trusted but not sandboxed; matching hashes do not authenticate origin; no mutation testing, no LLM extraction, no multi-agent execution, no OS isolation or production latency claims.",
        "script_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "collector_sha256":hashlib.sha256((ROOT/"tq/receipts.py").read_bytes()).hexdigest(),"rows":rows}
    (OUT/"replay.json").write_text(json.dumps(summary,indent=2)+"\n")
    (OUT/"replay_receipts.jsonl").write_text("\n".join(json.dumps(r) for r in receipts)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k!="rows"},indent=2))


if __name__=="__main__": main()
