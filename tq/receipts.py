"""Experimental receipts for one explicit, approved test contract.

Trust boundary: this collector and its approved tests must run outside the
agent's write authority. A digest binds content; it does NOT authenticate its
producer. This local prototype provides no sandbox, signature, or remote
attestation and makes no claim about correctness beyond the declared checks.
"""
from dataclasses import asdict, dataclass
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import time


def content_digest(root: Path, paths: tuple[str, ...]) -> str:
    h = hashlib.sha256()
    for name in sorted(paths):
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Contract paths must be relative and stay within root")
        raw = (root / path).read_bytes()
        h.update(name.encode() + b"\0" + len(raw).to_bytes(8, "big") + raw)
    return h.hexdigest()


@dataclass(frozen=True)
class CheckContract:
    artifact_paths: tuple[str, ...]
    suite_paths: tuple[str, ...]
    approved_suite_digest: str
    minimum_tests: int
    scope: str = "approved-unit-tests-v1"


@dataclass
class CheckReceipt:
    artifact_digest: str | None
    suite_digest: str | None
    scope: str
    status: str
    tests_run: int
    return_code: int | None
    output: str
    elapsed_seconds: float
    reason: str = ""

    def to_dict(self):
        return asdict(self)


def receipt_matches(receipt: CheckReceipt, workspace: Path,
                    contract: CheckContract) -> bool:
    try:
        current = content_digest(workspace, contract.artifact_paths)
    except OSError:
        return False
    return (receipt.status == "pass" and receipt.return_code == 0
            and receipt.tests_run >= contract.minimum_tests
            and receipt.artifact_digest == current
            and receipt.suite_digest == contract.approved_suite_digest
            and receipt.scope == contract.scope)


def run_contract(workspace: Path, suite_root: Path,
                 contract: CheckContract, timeout: float = 10) -> CheckReceipt:
    start = time.perf_counter()
    artifact = suite = None
    def result(status, tests=0, code=None, output="", reason=""):
        return CheckReceipt(artifact, suite, contract.scope, status, tests, code,
                            output, time.perf_counter() - start, reason)
    try:
        artifact = content_digest(workspace, contract.artifact_paths)
        suite = content_digest(suite_root, contract.suite_paths)
        if suite != contract.approved_suite_digest:
            return result("unknown", reason="approved suite digest mismatch")
        env = dict(os.environ, PYTHONPATH=str(workspace), PYTHONDONTWRITEBYTECODE="1")
        p = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover",
                            "-s", str(suite_root), "-p", "test_contract.py"],
                           cwd=workspace, env=env, capture_output=True, text=True,
                           timeout=timeout)
        output = p.stdout + p.stderr
        m = re.search(r"Ran (\d+) tests?", output)
        n = int(m.group(1)) if m else 0
        if (artifact != content_digest(workspace, contract.artifact_paths)
                or suite != content_digest(suite_root, contract.suite_paths)):
            return result("unknown", n, p.returncode, output, "content changed during verification")
        if n < max(1, contract.minimum_tests):
            return result("unknown", n, p.returncode, output, "insufficient executed checks")
        return result("pass" if p.returncode == 0 else "fail", n, p.returncode, output)
    except (OSError, subprocess.TimeoutExpired) as ex:
        return result("unknown", reason=type(ex).__name__)
