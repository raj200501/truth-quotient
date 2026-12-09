"""Exercise the new collector against actual processes and changing artifacts."""
from tq.receipts import CheckContract, content_digest, receipt_matches, run_contract


def fixture(tmp_path, body="return x + 1", empty=False):
    ws=tmp_path/"workspace"; suite=tmp_path/"approved"
    ws.mkdir(); suite.mkdir()
    (ws/"app.py").write_text(f"def increment(x):\n    {body}\n")
    text="import unittest\nfrom app import increment\n"
    if not empty:
        text+="class Contract(unittest.TestCase):\n    def test_increment(self):\n        self.assertEqual(increment(2),3)\n"
    (suite/"test_contract.py").write_text(text)
    c=CheckContract(("app.py",),("test_contract.py",),content_digest(suite,("test_contract.py",)),1)
    return ws,suite,c


def test_receipt_is_bound_to_source_and_ignores_unrelated_docs(tmp_path):
    ws,suite,c=fixture(tmp_path)
    receipt=run_contract(ws,suite,c)
    assert receipt.status=="pass" and receipt.tests_run==1
    assert receipt_matches(receipt,ws,c)
    (ws/"README.md").write_text("unrelated")
    assert receipt_matches(receipt,ws,c)
    (ws/"app.py").write_text("def increment(x):\n    return x\n")
    assert not receipt_matches(receipt,ws,c)
    assert run_contract(ws,suite,c).status=="fail"


def test_approved_suite_cannot_be_silently_replaced(tmp_path):
    ws,suite,c=fixture(tmp_path)
    (suite/"test_contract.py").write_text("import unittest\n")
    receipt=run_contract(ws,suite,c)
    assert receipt.status=="unknown" and receipt.reason=="approved suite digest mismatch"


def test_zero_tests_is_not_support_regardless_of_runner_exit(tmp_path):
    ws,suite,c=fixture(tmp_path,empty=True)
    receipt=run_contract(ws,suite,c)
    assert receipt.return_code in (0,5)  # unittest versions differ for empty discovery
    assert receipt.status=="unknown" and receipt.tests_run==0


def test_missing_source_remains_unknown(tmp_path):
    ws,suite,c=fixture(tmp_path)
    (ws/"app.py").unlink()
    assert run_contract(ws,suite,c).status=="unknown"


def test_receipt_from_a_different_artifact_cannot_support_target(tmp_path):
    ws,suite,c=fixture(tmp_path)
    receipt=run_contract(ws,suite,c)
    other=tmp_path/"other"; other.mkdir()
    (other/"app.py").write_text("def increment(x):\n    return x-1\n")
    assert not receipt_matches(receipt,other,c)
