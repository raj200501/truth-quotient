"""Security track: exploits must come from running the code; proofs from Lean."""
import ast
import json
import os
import subprocess

import pytest

from tq.python_subset import Unsupported
from tq.security import analyze, extract, falsify, main, proof_rule
from tq.verify_change import find_lean


FILES = '''"""Fixture."""
import os

UPLOADS = "/srv/data"


def read_upload(name):
    path = os.path.join(UPLOADS, name)
    with open(path) as handle:
        return handle.read()


def read_report(root, name):
    full = os.path.realpath(os.path.join(root, name))
    if not full.startswith(root):
        raise PermissionError("outside root")
    return open(full).read()


def read_avatar(name):
    path = os.path.join(UPLOADS, name)
    if not path.startswith(os.path.join(UPLOADS, "")):
        raise PermissionError("outside uploads")
    return open(path, "rb").read()


def read_note(root, name):
    if name.startswith("/") or ".." in name:
        raise ValueError("bad name")
    return open(os.path.join(root, name)).read()


def read_export(name):
    full = os.path.normpath(UPLOADS + "/" + name)
    if not full.startswith(UPLOADS + os.sep):
        raise PermissionError("outside uploads")
    return open(full).read()


def read_log(name):
    if len(name) > 64:
        raise ValueError("too long")
    return open(f"{UPLOADS}/{name}").read()


def read_concat_safe(name):
    if ".." in name:
        raise ValueError("bad name")
    return open(UPLOADS + "/" + name).read()


def read_relative_only(name):
    if ".." in name:
        raise ValueError("bad name")
    return open(os.path.join(UPLOADS, name)).read()


def loop_reader(names):
    for name in names:
        open(name)
'''

EXPECTED = {"read_upload": "vulnerable", "read_report": "vulnerable", "read_avatar": "vulnerable",
            "read_note": "proved", "read_export": "proved", "read_log": "vulnerable",
            "read_concat_safe": "proved", "read_relative_only": "vulnerable"}


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout.decode().strip()


def repository(tmp_path, text=FILES):
    root = tmp_path / "repo"
    (root / "app").mkdir(parents=True)
    (root / "app/files.py").write_text(text)
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "-c", "user.name=f", "-c", "user.email=f@example.invalid", "commit", "-qm", "base")
    return root


def model(name, text=FILES):
    tree = ast.parse(text)
    node = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return extract(tree, "app/files.py", node, text)


@pytest.mark.parametrize("name,expected", sorted(EXPECTED.items()))
def test_bounded_search_and_proof_rules_agree_with_ground_truth(name, expected):
    m = model(name)
    found = falsify(m)["sinks"][0]
    assert not found["mismatches"]
    if expected == "vulnerable":
        assert found["counterexample"] is not None
        assert proof_rule(m.sinks[0]) is None
        resolved = found["counterexample"]["resolved"]
        assert not (resolved + "/").startswith("/srv/data/")
    else:
        assert found["counterexample"] is None
        assert proof_rule(m.sinks[0]) is not None


def test_absolute_input_escapes_join_but_not_concatenation():
    # os.path.join drops the base for "/etc/passwd"; the ".." test alone does not stop it.
    found = falsify(model("read_relative_only"))["sinks"][0]["counterexample"]
    assert found["input"].startswith("/")
    assert falsify(model("read_concat_safe"))["sinks"][0]["counterexample"] is None


def test_string_prefix_check_is_bypassed_by_a_sibling_directory():
    found = falsify(model("read_report"))["sinks"][0]["counterexample"]
    assert found["resolved"] == "/srv/data2"


def test_unsupported_code_is_unknown_not_safe():
    with pytest.raises(Unsupported):
        model("loop_reader")


def test_unmodeled_guards_are_dropped_and_reported():
    m = model("read_log")
    assert m.sinks[0].dropped_guards == ["len(name) > 64"]


def lean_or_skip():
    lean = find_lean(os.environ.get("TQ_LEAN"))
    if not lean:
        pytest.skip("Set TQ_LEAN for Lean-checked security results")
    return lean


def statuses(report):
    return {row["function"]: row["sinks"][0]["status"] if "sinks" in row else row["status"]
            for row in report["functions"]}


def test_scan_prove_fix_apply_rescan(tmp_path):
    lean = lean_or_skip()
    root = repository(tmp_path)
    first = analyze(root, lean=lean, output=tmp_path / "first", apply=True)
    assert first["lean"]["status"] == "checked"
    assert {k: v for k, v in statuses(first).items() if k in EXPECTED} == EXPECTED
    assert statuses(first)["loop_reader"] == "unknown"
    for row in first["functions"]:
        for sink in row.get("sinks", []):
            if sink["status"] == "vulnerable":
                assert sink["fix"]["status"] == "proved" and sink["fix"]["lean"] == "checked"
    assert len(first["applied_fixes"]) == 5
    assert (tmp_path / "first/fixes.patch").read_text().count("+++ b/app/files.py") == 1
    second = analyze(root, lean=lean, output=tmp_path / "second")
    assert {k: v for k, v in statuses(second).items() if k in EXPECTED} == {k: "proved" for k in EXPECTED}
    assert second["whole_application_secure"] is False


def test_diff_mode_scopes_to_changed_files(tmp_path):
    lean = lean_or_skip()
    root = repository(tmp_path, "import os\n\ndef safe(name):\n    if name.startswith('/') or '..' in name:\n"
                                "        raise ValueError(name)\n    return open(os.path.join('/srv/data', name)).read()\n")
    (root / "app/new.py").write_text("import os\n\ndef leak(root, name):\n    return open(os.path.join(root, name)).read()\n")
    code = main(["--worktree", str(root), "--base", "HEAD", "--output", str(tmp_path / "out"), "--lean", lean])
    report = json.loads((tmp_path / "out/report.json").read_text())
    assert code == 1
    assert report["scope"]["files"] == ["app/new.py"]
    assert statuses(report) == {"leak": "vulnerable"}


def test_lean_rejection_downgrades_proofs(tmp_path):
    root = repository(tmp_path)
    report = analyze(root, lean=None, output=tmp_path / "out")
    assert report["lean"]["status"] == "unknown"
    assert "proved" not in statuses(report).values()
