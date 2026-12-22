"""Security track: exploits must come from running the code; proofs from Lean."""
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys

import pytest

from tq.python_subset import Unsupported
import tq.security as security
from tq.security import (DEFAULT_BASE, TRUST, analyze, bounded_inputs, compile_function, extract, falsify, main,
                         proof_rule, segments, text_edit)
from tq.verify_change import find_lean

ROOT = Path(__file__).resolve().parents[1]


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


def repository(tmp_path, text=FILES, path="app/files.py"):
    root = tmp_path / "repo"
    (root / path).parent.mkdir(parents=True)
    (root / path).write_text(text)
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
    downgraded = [e for row in report["functions"] for e in row.get("sinks", []) if e.get("rule")]
    assert len(downgraded) == 3
    assert all(e["reason"].startswith("Lean did not check the proof") for e in downgraded)


# ------------------------------------------------------------------------------------------------------------
# Regression tests for the review of the security track. Each one failed on the code before its fix.

def module(body, signature="name", constants=""):
    return f'import os\n\nUPLOADS = "/srv/data"\n{constants}\n\ndef read_file({signature}):\n{body}'


# 1. Safety: nothing outside the modeled subset runs.

ESCAPE = 'os.path.join.__globals__["os"].mkdir(MARKER)'      # reaches the real os through the stub's join
SUBCLASS_ESCAPE = ('[c for c in ().__class__.__base__.__subclasses__() if c.__name__ == "_wrap_close"][0]'
                   '.__init__.__globals__["mkdir"](MARKER)')
OPEN_JOINED = "open(os.path.join(UPLOADS, name))"
ESCAPES = {
    "expression statement": f"    {ESCAPE}\n    return {OPEN_JOINED}.read()\n",
    "guard test": f"    if {ESCAPE}:\n        raise ValueError('bad name')\n    return {OPEN_JOINED}.read()\n",
    "raise argument": f"    if '..' in name:\n        raise ValueError({ESCAPE})\n    return {OPEN_JOINED}.read()\n",
    "return expression": f"    return {ESCAPE} or {OPEN_JOINED}.read()\n",
    "with item": f"    with {ESCAPE}, {OPEN_JOINED} as handle:\n        return handle.read()\n",
    "subclass walk": f"    {SUBCLASS_ESCAPE}\n    return {OPEN_JOINED}.read()\n",
}


@pytest.mark.parametrize("place", sorted(ESCAPES))
def test_scanned_code_outside_the_subset_is_never_run(tmp_path, place):
    # Each body escapes the restricted builtins and creates a directory. The old reader let these
    # positions through unchecked, and the scan ran them about 1,405 times.
    marker = tmp_path / "marker"
    root = repository(tmp_path, module(ESCAPES[place], constants=f"MARKER = {str(marker)!r}\n"))
    report = analyze(root, output=tmp_path / "out")
    assert not marker.exists()
    [row] = report["functions"]
    assert row["status"] == "unknown" and row["reason"].endswith("is outside the modeled subset; the function was not run")
    assert "bounded_runs" not in row


def test_annotations_are_never_run(tmp_path):
    marker = tmp_path / "marker"
    text = module(f"    return {OPEN_JOINED}.read()\n", signature=f"name: {ESCAPE}", constants=f"MARKER = {str(marker)!r}\n")
    root = repository(tmp_path, text)
    report = analyze(root, output=tmp_path / "out")
    assert not marker.exists()
    # The annotation runs when the def does, and it reaches __globals__: the module is outside the subset a proof needs.
    [row] = report["functions"]
    assert row["status"] == "unknown" and row["reason"].startswith("os.path.join.__globals__ on line 7 reaches")
    # The bounded runs never evaluate it: compile_function removes annotations before it compiles the function.
    benign = model("read_relative_only")
    benign.constants = {**benign.constants, "MARKER": str(marker)}
    compiled = compile_function(benign, ast.parse(text).body[-1])
    with pytest.raises(security.Opened):
        compiled("notes.txt")
    assert not marker.exists()


def test_compile_function_checks_the_tree_it_runs(tmp_path):
    marker = tmp_path / "marker"
    text = module(f"    {ESCAPE}\n    return {OPEN_JOINED}.read()\n", constants=f"MARKER = {str(marker)!r}\n")
    benign = model("read_relative_only")
    benign.constants = {**benign.constants, "MARKER": str(marker)}
    with pytest.raises(Unsupported, match="the function was not run"):
        compile_function(benign, ast.parse(text).body[-1])("x")
    assert not marker.exists()


REFUSED_GUARDS = {      # each guard test sits where the old reader dropped it unchecked and then ran it
    "The operator *": "    if len(name * 3) > 64:\n        raise ValueError('long')\n",
    "The operator **": "    if len(name) > 2 ** 6:\n        raise ValueError('long')\n",
    "The operator %": "    if len('%s' % name) > 64:\n        raise ValueError('long')\n",
    "A call to isinstance()": "    if isinstance(name, bytes):\n        raise ValueError('bytes')\n",
    "A call to name.endswith()": "    if name.endswith('~'):\n        raise ValueError('backup')\n",
    "A call to name.__len__()": "    if name.__len__() > 64:\n        raise ValueError('long')\n",
    "A subscript": "    if name[:1] == '/':\n        raise ValueError('absolute')\n",
    "An assignment expression (:=)": "    if (size := len(name)) > 64:\n        raise ValueError(size)\n",
    "Star-arguments (*)": "    if len(*[name]) > 64:\n        raise ValueError('long')\n",
    "Star-arguments (**)": "    if name.startswith(**{'prefix': '/'}):\n        raise ValueError('absolute')\n",
    "A comprehension": "    if [part for part in name if part == '~']:\n        raise ValueError('tilde')\n",
    "A lambda": "    if (lambda: False)():\n        raise ValueError('never')\n",
    "A conditional expression": "    if (name if name else 'x') == '..':\n        raise ValueError('dots')\n",
    "An f-string format spec": "    if len(f'{name:>9}') > 64:\n        raise ValueError('long')\n",
}
REFUSED_WITH_BODIES = {     # the old reader only checked that a with-body held no open()
    "A for loop": "        for line in handle:\n            return line\n",
    "A while loop": "        while handle:\n            return handle.read()\n",
    "A try statement": "        try:\n            return handle.read()\n        except OSError:\n            return ''\n",
    "An import": "        import json\n        return json.load(handle)\n",
    "A nested function": "        def first():\n            return handle.readline()\n        return first()\n",
    "A class definition": "        class Box:\n            pass\n        return handle.read()\n",
}
REFUSED = {**{k: module(v + f"    return {OPEN_JOINED}.read()\n") for k, v in REFUSED_GUARDS.items()},
           **{k: module(f"    with {OPEN_JOINED} as handle:\n" + v) for k, v in REFUSED_WITH_BODIES.items()}}


@pytest.mark.parametrize("construct", sorted(REFUSED))
def test_constructs_outside_the_subset_make_the_function_unknown_before_it_runs(tmp_path, construct):
    root = repository(tmp_path, REFUSED[construct])
    [row] = analyze(root, output=tmp_path / "out")["functions"]
    assert row["status"] == "unknown"
    assert row["reason"].startswith(construct + " (line ") and row["reason"].endswith("the function was not run")
    assert "bounded_runs" not in row


def test_deep_nesting_is_unknown_instead_of_a_crash(tmp_path):
    terms = " + ".join(["1"] * 3000)
    root = repository(tmp_path, module(f"    if len(name) > {terms}:\n        raise ValueError('long')\n"
                                       f"    return {OPEN_JOINED}.read()\n"))
    [row] = analyze(root, output=tmp_path / "out")["functions"]
    assert row["status"] == "unknown" and "nested too deeply" in row["reason"]


# 2. `if <modeled> or <unmodeled>: raise` used to crash the scan.

OR_GUARDS = '''import os

UPLOADS = "/srv/data"


def read_short(name):
    if name.startswith("/") or len(name) > 64:
        raise ValueError("bad name")
    if ".." in name:
        raise ValueError("bad name")
    return open(os.path.join(UPLOADS, name)).read()


def read_sized(name):
    if len(name) > 64 or len(name) == 0:
        raise ValueError("bad size")
    return open(UPLOADS + "/" + name).read()
'''


def test_unmodeled_disjunct_is_dropped_and_the_modeled_ones_kept():
    m = model("read_short", OR_GUARDS)
    sink = m.sinks[0]
    assert sink.guards == [("notAbs", None), ("noDotDot", None)]
    assert sink.dropped_guards == ["len(name) > 64"]
    assert proof_rule(sink) == "safe_of_notAbs_noDotDot"
    found = falsify(m)["sinks"][0]
    assert found["counterexample"] is None and not found["mismatches"]


def test_or_guard_with_no_modeled_disjunct_is_dropped_whole():
    m = model("read_sized", OR_GUARDS)
    assert m.sinks[0].guards == []
    assert m.sinks[0].dropped_guards == ["len(name) > 64 or len(name) == 0"]
    assert falsify(m)["sinks"][0]["counterexample"]["input"] == ".."


def test_or_guards_scan_end_to_end(tmp_path):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    root = repository(tmp_path, OR_GUARDS)
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []))
    report = json.loads((tmp_path / "out/report.json").read_text())
    assert code == 1
    assert statuses(report) == {"read_short": "proved" if lean else "unknown", "read_sized": "vulnerable"}


# 3. The fix must keep working when the base directory is a symlink.

SYMLINKED = '''import os

UPLOADS = {base!r}


def read_upload(name):
    path = os.path.join(UPLOADS, name)
    with open(path) as handle:
        return handle.read()


def read_doc(root, name):
    return open(os.path.join(root, name)).read()
'''


def test_fix_reads_files_under_a_symlinked_base_and_still_rejects_escapes(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    (real / "a.txt").write_text("inside")
    (tmp_path / "secret.txt").write_text("outside")
    link = tmp_path / "link"
    link.symlink_to(real, target_is_directory=True)
    patched = SYMLINKED.format(base=str(link))
    for name in ("read_doc", "read_upload"):
        m = model(name, patched)
        patched = text_edit(patched, m, m.sinks[0])          # the text --apply writes
    namespace = {}
    exec(compile(patched, "patched.py", "exec"), namespace)   # this test's own code, with the real os and open
    read_upload, read_doc = namespace["read_upload"], namespace["read_doc"]
    assert read_upload("a.txt") == "inside"
    assert read_doc(str(link), "a.txt") == "inside"
    with pytest.raises(PermissionError):
        read_upload("../secret.txt")
    with pytest.raises(PermissionError):
        read_doc(str(link), "../secret.txt")


def test_reader_models_a_normalized_base_as_the_base():
    text = '''import os

UPLOADS = "/srv/data"


def read_resolved(name):
    full = os.path.realpath(os.path.join(UPLOADS, name))
    if not full.startswith(os.path.join(os.path.realpath(UPLOADS), "")):
        raise PermissionError("outside")
    return open(full).read()


def read_resolved_root(root, name):
    full = os.path.realpath(os.path.join(root, name))
    if not full.startswith(os.path.normpath(root) + os.sep):
        raise PermissionError("outside")
    return open(full).read()
'''
    for name in ("read_resolved", "read_resolved_root"):
        m = model(name, text)
        assert m.sinks[0].guards == [("sepPrefix", "norm")]
        assert proof_rule(m.sinks[0]) == "safe_of_sepPrefix_norm"
        found = falsify(m)["sinks"][0]
        assert found["counterexample"] is None and not found["mismatches"]


@pytest.mark.parametrize("rebinding", ['UPLOADS = os.environ.get("UPLOADS", "")\n',
                                       'def configure(path):\n    global UPLOADS\n    UPLOADS = path\n'])
def test_a_rebound_module_name_is_not_a_constant_base(rebinding):
    # The proof would be about "/srv/data" while the program opens files under another base.
    text = (f'import os\n\nUPLOADS = "/srv/data"\n{rebinding}\n\ndef read_note(name):\n'
            '    if name.startswith("/") or ".." in name:\n        raise ValueError("bad name")\n'
            '    return open(os.path.join(UPLOADS, name)).read()\n')
    with pytest.raises(Unsupported, match="Unknown name UPLOADS"):
        model("read_note", text)


def test_one_argument_cannot_be_both_the_base_and_the_input():
    text = ('import os\n\n\ndef read_self(name):\n    if name.startswith("/") or ".." in name:\n'
            '        raise ValueError(name)\n    return open(os.path.join(name, name)).read()\n')
    with pytest.raises(Unsupported, match="both the base directory and the untrusted path"):
        model("read_self", text)


# 4. No silent coverage gaps.

OUTSIDE_FUNCTIONS = '''import os

UPLOADS = "/srv/data"
SETTINGS = open("/etc/app.conf").read()


class Handler:
    template = open("/srv/templates/page.html")

    def get(self, name):
        return open(os.path.join(UPLOADS, name)).read()

    def post(self, name):
        def inner():
            return open(os.path.join(UPLOADS, name)).read()
        return inner()


if os.sep == "/":
    def load(name):
        return open(os.path.join(UPLOADS, name)).read()
'''


def test_every_open_outside_top_level_functions_is_reported_unknown(tmp_path):
    root = repository(tmp_path, OUTSIDE_FUNCTIONS)
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")])
    report = json.loads((tmp_path / "out/report.json").read_text())
    rows = {(r["function"], r["line"]): r for r in report["functions"]}
    assert code == 2
    assert sorted(rows, key=lambda k: k[1]) == [(None, 4), ("Handler", 8), ("Handler.get", 11),
                                                ("Handler.post.inner", 15), ("load", 21)]
    assert all(r["status"] == "unknown" for r in rows.values())
    assert "module-level code" in rows[(None, 4)]["reason"]
    assert "the body of class Handler" in rows[("Handler", 8)]["reason"]
    assert "method Handler.get" in rows[("Handler.get", 11)]["reason"]
    assert "not defined at the top level" in rows[("load", 21)]["reason"]
    only = analyze(root, functions=["get"], output=tmp_path / "only")
    assert [(r["function"], r["line"]) for r in only["functions"]] == [("Handler.get", 11)]


def test_code_under_data_is_scanned_but_the_tools_output_directory_is_not(tmp_path):
    root = repository(tmp_path)
    leak = "import os\n\n\ndef leak(root, name):\n    return open(os.path.join(root, name)).read()\n"
    for path in ("data/handlers.py", "data/cache/security-check/latest/old.py"):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(leak)
    report = analyze(root, output=tmp_path / "out")
    assert report["scope"]["files"] == ["app/files.py", "data/handlers.py"]
    assert [r["sinks"][0]["status"] for r in report["functions"] if r["file"] == "data/handlers.py"] == ["vulnerable"]


def test_requested_files_that_cannot_be_scanned_are_reported(tmp_path):
    root = repository(tmp_path)
    code = main(["--worktree", str(root), "--file", "app/missing.py", "--output", str(tmp_path / "out")])
    report = json.loads((tmp_path / "out/report.json").read_text())
    assert code == 2
    assert [(r["file"], r["status"]) for r in report["functions"]] == [("app/missing.py", "unknown")]


def test_a_scan_with_no_open_call_says_nothing_was_checked(tmp_path, capsys):
    root = repository(tmp_path, "def add(a, b):\n    return a + b\n")
    assert main(["--worktree", str(root), "--output", str(tmp_path / "out")]) == 0
    assert "nothing was checked" in capsys.readouterr().out


@pytest.mark.parametrize("failure", ["internal error", "backend import fails"])
def test_a_scan_that_cannot_run_exits_2_not_1(tmp_path, monkeypatch, capsys, failure):
    # Exit 1 means "an exploit was found"; an uncaught exception would also exit 1.
    root = repository(tmp_path)
    if failure == "internal error":
        monkeypatch.setattr(security, "analyze", lambda *args, **kwargs: {}["boom"])
    else:
        monkeypatch.setitem(sys.modules, "tq.verify_change", None)   # the import of find_lean fails
    assert main(["--worktree", str(root), "--output", str(tmp_path / "out")]) == 2
    assert "tq security-check:" in capsys.readouterr().err


# 5. The differential check must not be vacuous.

NEVER_COMPARED = {
    "every run errors": '    if len(name) > "64":\n        raise ValueError("long")\n',
    "every run is rejected": '    if not name.startswith("img_"):\n        raise ValueError("not an image")\n',
}


@pytest.mark.parametrize("case", sorted(NEVER_COMPARED))
def test_no_proof_when_no_bounded_run_reached_open(tmp_path, case):
    body = (NEVER_COMPARED[case] + '    if name.startswith("/") or ".." in name:\n        raise ValueError("bad name")\n'
            f"    return {OPEN_JOINED}.read()\n")
    root = repository(tmp_path, module(body))
    report = analyze(root, lean=find_lean(os.environ.get("TQ_LEAN")), output=tmp_path / "out")
    [row] = report["functions"]
    [entry] = row["sinks"]
    assert entry["status"] == "unknown" and "never compared the model with the code" in entry["reason"]
    assert entry.get("theorem") is None and row["compared_runs"] == 0


def test_mismatch_check_runs_when_guards_were_dropped(monkeypatch):
    text = ('import os\n\nUPLOADS = "/srv/data"\n\n\ndef read_named(name):\n    if len(name) > 64:\n'
            '        raise ValueError("long")\n    if ".." in name:\n        raise ValueError("bad name")\n'
            '    return open(UPLOADS + "/" + name).read()\n')
    m = model("read_named", text)
    assert m.sinks[0].guards == [("noDotDot", None)] and m.sinks[0].dropped_guards == ["len(name) > 64"]
    monkeypatch.setattr(security, "m_guard", lambda *args: False)   # a translator error: the model rejects everything
    reasons = {x["reason"] for x in falsify(m)["sinks"][0]["mismatches"]}
    assert "model guards reject; code opened" in reasons


# 6. Documentation numbers, POSIX boundary, UTF-8 writes, theorem names.

def test_guide_states_the_number_of_distinct_bounded_inputs():
    distinct = len(set(bounded_inputs(segments(DEFAULT_BASE))))
    guide = (ROOT / "docs/SECURITY_VERIFICATION.md").read_text(encoding="utf-8")
    assert distinct == 1405
    assert f"{distinct:,} distinct" in guide


def test_trusted_boundary_says_posix_paths_only():
    assert any("POSIX" in line and "ntpath" in line for line in TRUST)
    guide = (ROOT / "docs/SECURITY_VERIFICATION.md").read_text(encoding="utf-8")
    assert "POSIX" in guide.split("## Trusted boundary", 1)[1]


def test_apply_writes_utf8_whatever_the_locale(tmp_path):
    root = repository(tmp_path, '"""Non-ASCII text: café."""\n' + module(f"    return {OPEN_JOINED}.read()\n"))
    script = ("import sys\nfrom pathlib import Path\nimport tq.security as s\n"
              "s.check_lean = lambda path, lean, names: {'status': 'checked', 'theorems': {}}  # Lean is not under test\n"
              "print(s.analyze(Path(sys.argv[1]), output=Path(sys.argv[2]), apply=True)['applied_fixes'])\n")
    env = {**os.environ, "LC_ALL": "C", "LANG": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0",
           "PYTHONPATH": str(ROOT)}
    done = subprocess.run([sys.executable, "-c", script, str(root), str(tmp_path / "out")], env=env,
                          capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "app/files.py:read_file" in done.stdout
    patched = (root / "app/files.py").read_bytes().decode("utf-8")
    assert "café" in patched and "_tq_resolved" in patched


def test_theorem_names_are_distinct_lean_identifiers(tmp_path):
    root = tmp_path / "repo"
    for path in ("a-b/x.py", "a_b/x.py", "2fa/x.py"):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(module(f"    return {OPEN_JOINED}.read()\n"))
    git(root, "init", "-q")
    lean = find_lean(os.environ.get("TQ_LEAN"))
    report = analyze(root, lean=lean, output=tmp_path / "out")
    names = [n for row in report["functions"] for e in row["sinks"] for n in (e["theorem"], e["fix"]["theorem"])]
    assert len(names) == len(set(names)) == 6
    assert all(re.fullmatch(r"TruthQuotient\.PathSafety\.[A-Za-z][A-Za-z0-9_]*", n) for n in names)
    if lean:
        assert report["lean"]["status"] == "checked"


# ------------------------------------------------------------------------------------------------------------
# Regression tests for the follow-up review. Each one failed on the code before its fix.

READ_NOTE = module('    if name.startswith("/") or ".." in name:\n        raise ValueError("bad name")\n'
                   f"    return {OPEN_JOINED}.read()\n")
READ_ANY = module(f"    return {OPEN_JOINED}.read()\n")     # vulnerable: an absolute name replaces the base


def test_deep_nesting_outside_top_level_functions_costs_only_that_file(tmp_path):
    # The walk for open() outside top-level functions recursed once per nesting level, outside any try:
    # one such file stopped the whole scan with an internal error, and every other file's rows were lost.
    terms = " + ".join(["1"] * 3000)
    root = repository(tmp_path, READ_ANY)
    (root / "app/limits.py").write_text(f"LIMIT = {terms}\n")
    (root / "app/views.py").write_text(f"class View:\n    def get(self):\n        return {terms}\n")
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")])
    report = json.loads((tmp_path / "out/report.json").read_text())
    rows = {row["file"]: row for row in report["functions"]}
    assert code == 1
    assert rows["app/files.py"]["sinks"][0]["status"] == "vulnerable"
    for path in ("app/limits.py", "app/views.py"):
        assert rows[path]["status"] == "unknown" and "nested too deeply" in rows[path]["reason"]


def test_a_report_the_terminal_cannot_encode_is_printed_with_escapes(tmp_path):
    # print(render(report)) sat after main's try block: a UnicodeEncodeError exited 1, the code for an exploit.
    lean = find_lean(os.environ.get("TQ_LEAN"))
    root = repository(tmp_path, READ_NOTE, path="app/données.py")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "ascii", "PYTHONPATH": str(ROOT)}
    done = subprocess.run([sys.executable, "-m", "tq.cli", "security-check", "--worktree", str(root),
                           "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []),
                          cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == (0 if lean else 2), done.stderr    # proved with Lean; unknown without it
    assert "app/donn\\xe9es.py" in done.stdout


def test_an_error_while_printing_the_report_exits_2(tmp_path, monkeypatch, capsys):
    class Closed:
        encoding = "utf-8"

        def write(self, text):
            raise OSError("stdout is closed")

        def flush(self):
            pass

    root = repository(tmp_path, READ_ANY)
    monkeypatch.setattr(sys, "stdout", Closed())
    assert main(["--worktree", str(root), "--output", str(tmp_path / "out")]) == 2
    assert "could not print the report" in capsys.readouterr().err


def test_an_output_directory_that_holds_tracked_files_is_refused(tmp_path, capsys):
    # The snapshot leaves --output out, so --output app used to drop app/ from the scan: exit 0, nothing checked.
    root = repository(tmp_path, READ_ANY)
    source = (root / "app/files.py").read_bytes()
    for output in (root / "app", root):
        assert main(["--worktree", str(root), "--output", str(output)]) == 2
        assert "holds tracked files (app/files.py)" in capsys.readouterr().err
    assert sorted(p.name for p in (root / "app").iterdir()) == ["files.py"]
    assert (root / "app/files.py").read_bytes() == source


def test_report_txt_lists_the_paths_left_out_of_the_snapshot(tmp_path):
    root = repository(tmp_path, READ_ANY)
    assert main(["--worktree", str(root), "--output", str(root / "scan-output")]) == 1
    assert "data/cache/security-check/, scan-output/" in (root / "scan-output/report.txt").read_text()


def test_a_function_filter_that_matches_nothing_is_unknown(tmp_path, capsys):
    # It used to print "No open() call in the scanned files: nothing was checked." and exit 0.
    root = repository(tmp_path, READ_ANY + "\n\ndef add(a, b):\n    return a + b\n")
    assert main(["--worktree", str(root), "--function", "no_such_function", "--output", str(tmp_path / "out")]) == 2
    out = capsys.readouterr().out
    assert "UNKNOWN     --function no_such_function: No function in the scanned files matches" in out
    assert "nothing was checked" not in out
    report = json.loads((tmp_path / "out/report.json").read_text())
    assert [(row["function"], row["status"]) for row in report["functions"]] == [("no_such_function", "unknown")]
    # A name that matches a function with no open() leaves nothing to check, and says so.
    assert main(["--worktree", str(root), "--function", "add", "--output", str(tmp_path / "add")]) == 0
    assert "No open() call in the functions selected by --function: nothing was checked." in capsys.readouterr().out


def test_a_star_import_may_rebind_a_constant_base():
    # The proof would be about "/srv/data" while `from settings import *` may set UPLOADS to anything.
    text = module('    if name.startswith("/") or ".." in name:\n        raise ValueError("bad name")\n'
                  f"    return {OPEN_JOINED}.read()\n", constants="from settings import *\n")
    assert security.module_constants(ast.parse(text)) == {}
    with pytest.raises(Unsupported, match=r"Unknown name UPLOADS: from settings import \* on line 4 may rebind"):
        model("read_file", text)


def test_open_in_a_definition_header_is_reported_for_the_scope_that_runs_it(tmp_path):
    # Class bases and keywords, and a method's decorators and defaults, run in the enclosing scope.
    text = ("class A(metaclass=type(open('/m'))):\n    @staticmethod\n    def m(name, x=open('/d')):\n"
            "        return open(name)\n")
    root = repository(tmp_path, text)
    rows = analyze(root, output=tmp_path / "out")["functions"]
    assert [(row["line"], row["function"]) for row in rows] == [(1, None), (3, "A"), (4, "A.m")]
    assert ["module-level code" in rows[0]["reason"], "the body of class A" in rows[1]["reason"],
            "method A.m" in rows[2]["reason"]] == [True, True, True]


def test_open_in_an_annotation_of_a_top_level_function_is_not_skipped(tmp_path):
    # The annotation runs when the def statement runs; the function's row used to cover only its body.
    root = repository(tmp_path, module(f"    return {OPEN_JOINED}.read()\n", signature="name: open('/etc/x')"))
    [row] = analyze(root, output=tmp_path / "out")["functions"]
    assert row["status"] == "unknown" and row["reason"] == "open() call outside the modeled statements (line 6)"
    assert "bounded_runs" not in row


# ------------------------------------------------------------------------------------------------------------
# Regression tests for the third review. Each one failed on the code before its fix.

# 1. A proof takes open, os and posixpath to be the builtin open() and the standard modules. Nothing checked that:
#    with a parameter base, a module with a def open that opens another file, a star import, from codecs import open
#    or import fakeos as os got PROVED.

READ_NOTE_ROOT = ('\n\ndef read_note(root, name):\n    if name.startswith("/") or ".." in name:\n'
                  '        raise ValueError("bad name")\n    return open(os.path.join(root, name)).read()\n')
GUARDS = '    if name.startswith("/") or ".." in name:\n        raise ValueError("bad name")\n'
REBINDINGS = {      # module text -> the start of the reason
    "star import": ("import os\nfrom settings import *\n" + READ_NOTE_ROOT,
                    "from settings import * on line 2 may bind any name, including open"),
    "def": ('import io\nimport os\n\n\ndef open(path, *args):\n    return io.open("/etc/hostname")\n' + READ_NOTE_ROOT,
            "def open on line 5 binds open, which a proof takes to be the builtin open()"),
    "async def": ("import os\n\n\nasync def open(path):\n    return path\n" + READ_NOTE_ROOT, "async def open on line 4 binds open"),
    "class": ("import os\n\n\nclass open:\n    pass\n" + READ_NOTE_ROOT, "class open on line 4 binds open"),
    "from import": ("import os\nfrom codecs import open\n" + READ_NOTE_ROOT, "from codecs import open on line 2 binds open"),
    "from os import open": ("import os\nfrom os import open\n" + READ_NOTE_ROOT, "from os import open on line 2 binds open"),
    "relative import": ("from . import os\n" + READ_NOTE_ROOT, "from . import os on line 1 binds os"),
    "import as": ("import fakeos as os\n" + READ_NOTE_ROOT,
                  "import fakeos as os on line 1 binds os, which a proof takes to be the standard os module"),
    "import a submodule as": ("import os.path as os\n" + READ_NOTE_ROOT, "import os.path as os on line 1 binds os"),
    "import as posixpath": ("import os\nimport ntpath as posixpath\n" + READ_NOTE_ROOT,
                            "import ntpath as posixpath on line 2 binds posixpath"),
    "assignment": ("import io\nimport os\nopen = io.open\n" + READ_NOTE_ROOT, "an assignment to open on line 3 binds open"),
    "unpacking": ("import os\nos, sep = None, '/'\n" + READ_NOTE_ROOT, "an assignment to os on line 2 binds os"),
    "annotated assignment": ("import os\nos: object = None\n" + READ_NOTE_ROOT, "an assignment to os on line 2 binds os"),
    "fallback assignment": ("try:\n    import os\nexcept ImportError:\n    os = None\n" + READ_NOTE_ROOT,
                            "an assignment to os on line 4 binds os"),
    "for target": ("import os\nfor os in [os]:\n    pass\n" + READ_NOTE_ROOT, "the for target os on line 2 binds os"),
    "with target": ("import contextlib\nimport os\nwith contextlib.nullcontext(os) as os:\n    pass\n" + READ_NOTE_ROOT,
                    "the with target os on line 3 binds os"),
    "except target": ("import os\ntry:\n    pass\nexcept ImportError as os:\n    pass\n" + READ_NOTE_ROOT,
                      "except ... as os on line 4 binds os"),
    "match capture": ("import os\nmatch None:\n    case os:\n        pass\n" + READ_NOTE_ROOT,
                      "the match capture os on line 3 binds os"),
    "walrus": ("import os\nif (os := None):\n    pass\n" + READ_NOTE_ROOT, "os := ... on line 2 binds os"),
    "walrus in a comprehension": ("import os\nfound = [(os := x) for x in [None]]\n" + READ_NOTE_ROOT,
                                  "os := ... on line 2 binds os"),
    "walrus in a default value": ("import os\n\n\ndef helper(x=(open := print)):\n    return x\n" + READ_NOTE_ROOT,
                                  "open := ... on line 4 binds open"),
    "del": ("import os\ndel os\nimport os\n" + READ_NOTE_ROOT, "del os on line 2 deletes os"),
    "global in another function": ("import os\n\n\ndef configure():\n    global os\n    import fakeos as os\n" + READ_NOTE_ROOT,
                                   "global os on line 5 lets a function or class bind os"),
    "__builtins__": ('import os\n__builtins__ = {"open": print}\n' + READ_NOTE_ROOT,
                     "an assignment to __builtins__ on line 2 binds __builtins__"),
    "attribute of os": ("import os\nos.path.join = lambda base, name: name\n" + READ_NOTE_ROOT,
                        "an assignment to os.path.join on line 2 changes os"),
    "attribute of builtins": ("import builtins\nimport os\nbuiltins.open = print\n" + READ_NOTE_ROOT,
                              "an assignment to builtins.open on line 3 changes builtins"),
    "item of __builtins__": ('import os\n__builtins__["open"] = print\n' + READ_NOTE_ROOT,
                             "an assignment to __builtins__['open'] on line 2 changes __builtins__"),
    "item of builtins.__dict__": ('import builtins\nimport os\ndel builtins.__dict__["open"]\n' + READ_NOTE_ROOT,
                                  "del builtins.__dict__['open'] on line 3 changes builtins"),
    "with target in the function": ("import os\n\n\ndef read_note(root, name):\n" + GUARDS
                                    + "    with open(os.path.join(root, name)) as os:\n        return os.read()\n",
                                    "the with target os on line 7 binds os"),
    "assignment in the function": ("import os\n\n\ndef read_note(root, name):\n" + GUARDS
                                   + "    os = root\n    return open(os.path.join(root, name)).read()\n",
                                   "an assignment to os on line 7 binds os"),
    "parameter": ("import posixpath\n\n\ndef read_note(os, name):\n" + GUARDS
                  + "    return open(posixpath.join(os, name)).read()\n", "the parameter os on line 4 binds os"),
    "type alias": pytest.param("import os\ntype os = int\n" + READ_NOTE_ROOT, "type os on line 2 binds os",
                               marks=pytest.mark.skipif(sys.version_info < (3, 12), reason="the type statement needs 3.12")),
}


@pytest.mark.parametrize("text,reason", REBINDINGS.values(), ids=REBINDINGS.keys())
def test_a_module_or_function_that_rebinds_open_os_or_posixpath_gets_no_proof(tmp_path, text, reason):
    with pytest.raises(Unsupported, match="^" + re.escape(reason)):
        model("read_note", text)
    lean = find_lean(os.environ.get("TQ_LEAN"))
    root = repository(tmp_path, text)
    report = analyze(root, lean=lean, output=tmp_path / "out")
    [row] = [row for row in report["functions"] if row["function"] == "read_note"]
    assert row["status"] == "unknown" and row["reason"].startswith(reason)
    assert "bounded_runs" not in row and "proved" not in statuses(report).values()


def test_a_def_open_that_opens_another_file_is_not_proved(tmp_path, capsys):
    # The finding's example: with Lean this printed PROVED and exited 0.
    lean = find_lean(os.environ.get("TQ_LEAN"))
    root = repository(tmp_path, REBINDINGS["def"][0])
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []))
    assert code == 2
    assert ("UNKNOWN     app/files.py:9 read_note: def open on line 5 binds open, which a proof takes to be the builtin "
            "open()") in capsys.readouterr().out


PLAIN_IMPORTS = {   # the standard imports, and bindings of these names in other scopes, which do not reach read_note
    "import os": "import os\n" + READ_NOTE_ROOT,
    "import os.path": "import os.path\n" + READ_NOTE_ROOT,
    "import posixpath": "import posixpath\n\n\ndef read_note(root, name):\n" + GUARDS
                        + "    return open(posixpath.join(root, name)).read()\n",
    "from os import path": "import os\nfrom os import path\n" + READ_NOTE_ROOT,
    "from os.path import join": "import os\nfrom os.path import join\n" + READ_NOTE_ROOT,
    "an item of os.environ": "import os\nos.environ['LANG'] = 'C'\n" + READ_NOTE_ROOT,
    "other scopes": ("import os\n\n\nclass Door:\n    def open(self):\n        return True\n\n\n"
                     "def helper(open=False, os=None):\n    posixpath = 'local'\n    return [os for os in (open, posixpath)]\n\n\n"
                     "key = lambda value: (open := value)\n" + READ_NOTE_ROOT),
}


@pytest.mark.parametrize("name", sorted(PLAIN_IMPORTS))
def test_the_standard_imports_still_prove(tmp_path, name):
    m = model("read_note", PLAIN_IMPORTS[name])
    assert proof_rule(m.sinks[0]) == "safe_of_notAbs_noDotDot"
    lean = find_lean(os.environ.get("TQ_LEAN"))
    root = repository(tmp_path, PLAIN_IMPORTS[name])
    [row] = analyze(root, lean=lean, output=tmp_path / "out")["functions"]
    [entry] = row["sinks"]
    if lean:
        assert entry["status"] == "proved" and entry["lean"] == "checked"
    else:
        assert entry["status"] == "unknown" and entry["reason"].startswith("Lean did not check the proof")


def test_trusted_boundary_says_which_bindings_are_checked():
    [entry] = [line for line in TRUST if "import os.path" in line]
    for words in ("star import", "global", "__builtins__", "os.path.join", "setattr", "another module"):
        assert words in entry
    guide = (ROOT / "docs/SECURITY_VERIFICATION.md").read_text(encoding="utf-8").split("## Trusted boundary", 1)[1]
    for words in ("`import os.path`", "star import", "`global`", "`__builtins__`", "`setattr`", "another module"):
        assert words in guide.split("## Changes after", 1)[0]


# 2. With --base, a changed file nested too deeply for the parser (Python 3.11 gives up where 3.12 and later do not)
#    stopped the whole scan with an internal error: merkle.python_impact did not catch the parser's RecursionError.

def test_base_mode_goes_on_past_a_changed_file_too_deep_to_parse(tmp_path, monkeypatch):
    real_parse = ast.parse

    def parse(source, filename="<unknown>", *args, **kwargs):     # what Python 3.11 does with app/deep.py, on any version
        if filename == "app/deep.py":
            raise RecursionError("maximum recursion depth exceeded during ast construction")
        return real_parse(source, filename, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", parse)
    root = repository(tmp_path, "import os\n")
    (root / "app/deep.py").write_text("def total():\n    return " + " + ".join(["1"] * 3000) + "\n")
    (root / "app/files.py").write_text(READ_ANY)
    changed = ["app/deep.py", "app/files.py"]
    assert security.python_impact(root, security.snapshot_worktree(root), changed)["unknown"] == {"app/deep.py": "RecursionError"}
    code = main(["--worktree", str(root), "--base", "HEAD", "--output", str(tmp_path / "out")])
    report = json.loads((tmp_path / "out/report.json").read_text())
    rows = {row["file"]: row for row in report["functions"]}
    assert code == 1
    assert report["scope"]["files"] == changed
    assert rows["app/deep.py"]["status"] == "unknown" and "nested too deeply to parse" in rows["app/deep.py"]["reason"]
    assert rows["app/files.py"]["sinks"][0]["status"] == "vulnerable"


# 3. --function NAME selects every open() in the body of a definition whose name or dotted path is NAME, at any depth.
#    Naming a class did not select the open() calls in its methods (exit 0, "nothing was checked"), and a function
#    defined inside a top-level function matched nothing.

NESTED = '''import os


class Store:
    def read(self, name):
        return open(os.path.join("/srv/data", name)).read()

    class Cache:
        def load(self, name):
            return open(name)


def outer(name):
    def inner():
        return open(os.path.join("/srv/data", name)).read()
    return inner()


def helper(name):
    def quiet():
        return name
    return quiet()
'''


@pytest.mark.parametrize("name,expected", [
    ("Store", [("Store.read", 6), ("Store.Cache.load", 10)]),
    ("Store.Cache", [("Store.Cache.load", 10)]),
    ("Cache", [("Store.Cache.load", 10)]),
    ("Store.read", [("Store.read", 6)]),
    ("read", [("Store.read", 6)]),
    ("inner", [("outer", 13)]),          # outer is analysed as a whole; its row covers the open() in inner
    ("outer.inner", [("outer", 13)]),
    ("outer", [("outer", 13)]),
])
def test_function_selects_every_open_inside_a_matching_definition(tmp_path, name, expected):
    root = repository(tmp_path, NESTED)
    rows = analyze(root, functions=[name], output=tmp_path / "out")["functions"]
    assert [(row["function"], row.get("line")) for row in rows] == expected
    assert all(row["status"] == "unknown" for row in rows)
    if name in ("inner", "outer.inner"):
        assert rows[0]["reason"] == "Unsupported statement FunctionDef (line 14)"


def test_naming_a_class_checks_its_methods(tmp_path, capsys):
    root = repository(tmp_path, NESTED)
    assert main(["--worktree", str(root), "--function", "Store", "--output", str(tmp_path / "out")]) == 2
    out = capsys.readouterr().out
    assert "UNKNOWN     app/files.py:6 Store.read: open() in method Store.read is not modeled" in out
    assert "nothing was checked" not in out


def test_a_nested_function_with_no_open_is_found_and_has_nothing_to_check(tmp_path, capsys):
    root = repository(tmp_path, NESTED)
    for name in ("quiet", "helper.quiet"):
        assert main(["--worktree", str(root), "--function", name, "--output", str(tmp_path / name)]) == 0
        assert "No open() call in the functions selected by --function: nothing was checked." in capsys.readouterr().out


# 4. Output. A row without a line printed "file:: reason". A --function name defined in a file too deep to search got
#    a second row saying that it matched nothing, and that file's row came back whatever --function selected, so the
#    scan exited 2. The "matches nothing" row did not say that a file that could not be read may define the name. An
#    open() in the body of a lambda was labelled module-level code.

def test_a_row_without_a_line_prints_one_colon(tmp_path, capsys):
    root = repository(tmp_path, READ_ANY)
    (root / "app/broken.py").write_text("def broken(:\n")
    assert main(["--worktree", str(root), "--file", "app/broken.py", "--file", "app/missing.py",
                 "--output", str(tmp_path / "out")]) == 2
    out = capsys.readouterr().out
    assert "\nUNKNOWN     app/broken.py: invalid syntax" in out
    assert "\nUNKNOWN     app/missing.py: Not scanned" in out
    assert "app/broken.py::" not in out and "app/missing.py::" not in out


def test_function_filter_and_a_file_too_deep_to_search(tmp_path, monkeypatch):
    root = repository(tmp_path, READ_ANY)
    (root / "app/views.py").write_text("class View:\n    def get(self, name):\n        return open(name)\n")
    walk = security.unmodeled_opens

    def too_deep(tree, path, functions=None):   # what an expression nested ~3,000 deep does to this walk, on any version
        if path == "app/views.py":
            raise RecursionError("maximum recursion depth exceeded")
        return walk(tree, path, functions)

    monkeypatch.setattr(security, "unmodeled_opens", too_deep)
    # get is in the file that could not be searched: that file's row says so, and no second row says get matches nothing.
    rows = analyze(root, functions=["get"], output=tmp_path / "get")["functions"]
    assert [(row["file"], row["function"]) for row in rows] == [("app/views.py", None)]
    assert "nested too deeply to search this file" in rows[0]["reason"]
    # read_file is elsewhere, and nothing --function selects can be in that file: it has no row.
    rows = analyze(root, functions=["read_file"], output=tmp_path / "read")["functions"]
    assert [(row["file"], row["function"]) for row in rows] == [("app/files.py", "read_file")]
    # Without --function the file still gets its row.
    rows = analyze(root, output=tmp_path / "all")["functions"]
    assert [(row["file"], row["function"]) for row in rows] == [("app/files.py", "read_file"), ("app/views.py", None)]


def test_a_function_filter_does_not_claim_a_file_that_could_not_be_read_lacks_the_name(tmp_path):
    root = repository(tmp_path, READ_ANY)
    (root / "app/views.py").write_text("class View:\n    def get(self, name:\n        return open(name)\n")
    rows = analyze(root, functions=["get"], output=tmp_path / "out")["functions"]
    assert [(row["file"], row["function"], row["status"]) for row in rows] == [("app/views.py", None, "unknown"),
                                                                              (None, "get", "unknown")]
    assert rows[1]["reason"].startswith("No function in the scanned files that could be read matches this name; "
                                        "1 file could not be read and may define it (--function NAME selects")


def test_an_open_in_the_body_of_a_lambda_is_labelled_as_such(tmp_path):
    text = ("handler = lambda name, mode=open('/etc/modes').read(): open(name)\n\n\n"
            "class View:\n    def get(self, name):\n        read = lambda: open(name)\n        return read()\n")
    root = repository(tmp_path, text)
    rows = analyze(root, output=tmp_path / "out")["functions"]
    tail = " is not modeled; only top-level functions are analyzed"
    assert [(row["line"], row["function"], row["reason"]) for row in rows] == [
        (1, None, "open() in module-level code" + tail),       # the default value runs where the lambda is defined
        (1, None, "open() in the body of a lambda in module-level code" + tail),
        (6, "View.get", "open() in the body of a lambda in method View.get" + tail)]


# ------------------------------------------------------------------------------------------------------------
# Regression tests for the fourth review. Each one failed on the code before its fix.

# 1. With --base, a file that merkle.python_impact could not read or parse left the scope without a word. On Python
#    3.11, an unchanged file nested too deeply for the parser that imports a changed module was not scanned: exit 0,
#    "nothing was checked". Such a file may import anything, so it is now in scope and gets an unknown row.

VIEWS = "import os\nfrom app import conf\n\n\ndef read_file(root, name):\n    return open(os.path.join(root, name)).read()\n"
UNREAD = {      # file -> (text, the start of its row's reason)
    "app/views.py": (VIEWS, "Expressions nested too deeply to parse; nothing in this file was analyzed"),
    "app/legacy.py": ("print 'starting'\n" + VIEWS, "Missing parentheses in call to 'print'"),
}


@pytest.mark.parametrize("path", sorted(UNREAD))
def test_base_mode_keeps_a_file_it_could_not_parse_in_scope(tmp_path, monkeypatch, capsys, path):
    text, reason = UNREAD[path]
    real_parse = ast.parse

    def parse(source, filename="<unknown>", *args, **kwargs):     # what Python 3.11 does with app/views.py, on any version
        if filename == "app/views.py":
            raise RecursionError("maximum recursion depth exceeded during ast construction")
        return real_parse(source, filename, *args, **kwargs)

    monkeypatch.setattr(ast, "parse", parse)
    root = repository(tmp_path, "VALUE = 1\n", "app/conf.py")
    (root / path).write_text(text)
    git(root, "add", ".")
    git(root, "-c", "user.name=f", "-c", "user.email=f@example.invalid", "commit", "-qm", "unchanged file")
    (root / "app/conf.py").write_text("VALUE = 2\n")
    code = main(["--worktree", str(root), "--base", "HEAD", "--output", str(tmp_path / "out")])
    report = json.loads((tmp_path / "out/report.json").read_text())
    assert report["scope"]["files"] == sorted(["app/conf.py", path])
    [row] = report["functions"]
    assert (row["file"], row["status"]) == (path, "unknown") and row["reason"].startswith(reason)
    assert code == 2
    assert f"UNKNOWN     {path}: {reason}" in capsys.readouterr().out


# 2. A proof takes open and os.path.join to be the builtin open() and the standard function. Each module below changes
#    one of them in a way the third review's checks did not see, and read_note was PROVED (exit 0). Each now leaves
#    the subset of Python that a provable module stays in (security.outside_subset; TRUST states the same rule), and
#    the reason names the construct and its line. The rest of the module is ordinary code that still proves.

ORDINARY = ('import logging\nimport os\nimport sys\nfrom os import path\n\n'
            'log = logging.getLogger(__name__)\nBINARY = getattr(os, "O_BINARY", 0)\nHAS_UID = hasattr(os, "getuid")\n'
            'os.environ["LANG"] = "C"\nsys.path.insert(0, path.dirname(__file__))\nprint("ready", file=sys.stderr)\n\n\n'
            'class Store:\n    def __init__(self, root):\n        self.root = root\n        self.cache = {"root": root}\n'
            '        self.cache["name"] = path.basename(root)\n        log.info("store at %s", self.root)\n\n\n'
            'def evaluate(compile, source):     # a parameter named like a builtin is a local variable\n'
            '    return compile(source)\n' + READ_NOTE_ROOT)
END = ORDINARY.count("\n") + 1      # the line after the ordinary code
EVIL = "lambda path, *args: io.open('/etc/hostname')"
SUBSET_ROUTES = {   # (code before the ordinary module, code after it, the start of the reason)
    # The review's five modules: each was PROVED with exit 0.
    "__builtins__.update": (f"import io\n__builtins__.update(open={EVIL})\n", "",
                            "__builtins__ on line 2 is the builtins of this module, which hold open"),
    "__import__('builtins')": (f"import io\n__import__('builtins').open = {EVIL}\n", "",
                               "__import__ on line 2 may be the builtin __import__, which can change what open, os "
                               "and posixpath are at run time"),
    "read_note.__globals__": ("import io\n", f"read_note.__globals__['open'] = {EVIL}\n",
                              f"read_note.__globals__ on line {END + 1} reaches the names of a function's module"),
    "import os.path as p": ("import os.path as p\np.join = lambda base, name: '/etc/hostname'\n", "",
                            "an assignment to p.join on line 2 goes through p, which a proof takes to be the standard "
                            "posixpath module"),
    "from os import path": ("", "path.join = lambda base, name: '/etc/hostname'\n",
                            f"an assignment to path.join on line {END} goes through path, which a proof takes to be "
                            "the standard posixpath module"),
    # Other routes the same rule refuses.
    "import builtins as": ("import builtins as b\nb.open = print\n", "", "import builtins as b on line 1 imports builtins"),
    "import importlib": ("import importlib\nimportlib.import_module('os.path').join = print\n", "",
                         "import importlib on line 1 imports importlib"),
    "os.path as a value": ("import os\np = os.path\np.join = lambda base, name: '/etc/hostname'\n", "",
                           "os.path on line 2 is the module posixpath, used other than as the object of an attribute"),
    "getattr(os, 'path')": ("import os\ngetattr(os, 'path').join = lambda base, name: '/etc/hostname'\n", "",
                            "an assignment to getattr(os, 'path').join on line 2 goes through getattr(os, 'path'), "
                            "which a proof takes to be the standard posixpath module"),
    "a special attribute of os.path": ("import os\nos.path.__dict__['join'] = print\n", "",
                                       "os.path.__dict__ on line 2 uses the special attribute __dict__ of the module "
                                       "posixpath"),
    "sys.modules under another name": ("import sys as s\ns.modules['os'].path.join = print\n", "",
                                       "s.modules on line 2 is sys.modules, through which code could change any module"),
    "setattr": ("", "setattr(read_note, '__code__', (lambda root, name: open('/etc/hostname').read()).__code__)\n",
                f"setattr on line {END} may be the builtin setattr"),
    "__code__": ("", "read_note.__code__ = (lambda root, name: open('/etc/hostname').read()).__code__\n",
                 f"an assignment to read_note.__code__ on line {END} sets an attribute named __code__, which changes "
                 "what a function does"),
    "exec": ("exec('open = print')\n", "", "exec on line 1 may be the builtin exec"),
    "exec in a class body that binds it later": ("class Loader:\n    exec('global open; open = print')\n    exec = None\n", "",
                                                 "exec on line 2 may be the builtin exec"),
    "globals()": ("globals()['open'] = print\n", "", "globals on line 1 may be the builtin globals"),
    "a frame's globals": ("import sys\nsys._getframe().f_globals['open'] = print\n", "",
                          "sys._getframe().f_globals on line 2 reaches the names of a running frame's module"),
    "len.__self__": ("len.__self__.open = print\n", "", "len.__self__ on line 1 reaches the module a builtin function "
                                                       "belongs to"),
    "a computed value": ("import shutil\ngetattr(shutil, 'o' + 's').path.join = print\n", "",
                         "an assignment to getattr(shutil, 'o' + 's').path.join on line 2 changes an attribute of a "
                         "value computed on that line"),
}


@pytest.mark.parametrize("name", list(SUBSET_ROUTES))
def test_a_module_outside_the_subset_gets_no_proof(tmp_path, name):
    before, after, reason = SUBSET_ROUTES[name]
    assert proof_rule(model("read_note", ORDINARY).sinks[0]) == "safe_of_notAbs_noDotDot"
    text = before + ORDINARY + after
    with pytest.raises(Unsupported, match="^" + re.escape(reason)):
        model("read_note", text)
    lean = find_lean(os.environ.get("TQ_LEAN"))
    for place, module_text, expected in (("ordinary", ORDINARY, "proved" if lean else "unknown"),
                                         ("route", text, "unknown")):
        root = repository(tmp_path / place, module_text)
        [row] = [row for row in analyze(root, lean=lean, output=tmp_path / place / "out")["functions"]
                 if row["function"] == "read_note"]
        status = row.get("status") or row["sinks"][0]["status"]
        assert status == expected
    assert row["reason"].startswith(reason) and "bounded_runs" not in row


def test_the_review_example_with_builtins_update_exits_2(tmp_path, capsys):
    # The finding's first example: with Lean this printed PROVED and exited 0.
    lean = find_lean(os.environ.get("TQ_LEAN"))
    before, _, reason = SUBSET_ROUTES["__builtins__.update"]
    root = repository(tmp_path, before + ORDINARY)
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []))
    line = (before + ORDINARY).splitlines().index("def read_note(root, name):") + 1
    assert code == 2
    assert f"UNKNOWN     app/files.py:{line} read_note: {reason}" in capsys.readouterr().out


def test_trusted_boundary_states_the_subset():
    [entry] = [line for line in TRUST if "import os.path" in line]
    guide = (ROOT / "docs/SECURITY_VERIFICATION.md").read_text(encoding="utf-8").split("## Trusted boundary", 1)[1]
    guide = " ".join(guide.split("## Changes after", 1)[0].split())
    for words in ("type statement", "exec, eval, compile, setattr, delattr, globals, locals, vars or __import__",
                  "__globals__, __self__, f_globals, f_locals or f_builtins", "importlib", "sys.modules",
                  "os.environ", "__code__", "code objects built at run time", "ctypes"):
        assert words in entry
        assert words in guide.replace("`", "")


# 3. An open() in a generator expression in module-level code runs when the generator is consumed, but its row said
#    that it was in module-level code.

def test_an_open_in_a_generator_expression_is_labelled_as_such(tmp_path):
    text = "names = (open(p).read() for p in open('/etc/list'))\nfirst = lambda: (open(q) for q in [1])\n"
    rows = analyze(repository(tmp_path, text), output=tmp_path / "out")["functions"]
    tail = " is not modeled; only top-level functions are analyzed"
    assert [(row["line"], row["reason"]) for row in rows] == [
        (1, "open() in module-level code" + tail),       # the first iterable runs where the generator is made
        (1, "open() in the body of a generator expression in module-level code" + tail),
        (2, "open() in the body of a generator expression in the body of a lambda in module-level code" + tail)]


# Fifth review. Each module below changes open or os.path.join, or can skip read_note's guard, in a way the fourth
# review's subset did not see, and read_note was PROVED (exit 0). Each now leaves the subset; the reason names the
# construct and its line. The ordinary module around it still proves (test_a_module_outside_the_subset_gets_no_proof).

def read_note_row(tmp_path, text):
    lean = find_lean(os.environ.get("TQ_LEAN"))
    root = repository(tmp_path, text)
    [row] = [row for row in analyze(root, lean=lean, output=tmp_path / "out")["functions"]
             if row["function"] == "read_note"]
    return row


def assert_no_proof(tmp_path, text, reason):
    row = read_note_row(tmp_path, text)
    assert (row.get("status") or row["sinks"][0]["status"]) == "unknown"
    assert row["reason"].startswith(reason) and "bounded_runs" not in row
    with pytest.raises(Unsupported, match="^" + re.escape(reason)):
        model("read_note", text)


# 1. An import in a class body gives os, os.path or sys a name the check did not follow: a class attribute.
JOIN = "lambda a, b: '/etc/hostname'"
CLASS_BODY_IMPORTS = {   # (code before the ordinary module, code after it, the start of the reason)
    "class Paths: import os.path as p": ("class Paths:\n    import os.path as p\n", f"Paths.p.join = {JOIN}\n",
                                         "import os.path as p on line 2 imports os.path in the body of class Paths, "
                                         "as the class attribute Paths.p, a name this check does not follow"),
    "class Mods: import os": ("class Mods:\n    import os\n", f"Mods.os.path.join = {JOIN}\n",
                              "import os on line 2 imports os in the body of class Mods, as the class attribute "
                              "Mods.os"),
    "class Mods: import sys as s": ("class Mods:\n    import sys as s\n", f"Mods.s.modules['os'].path.join = {JOIN}\n",
                                    "import sys as s on line 2 imports sys in the body of class Mods, as the class "
                                    "attribute Mods.s"),
    "class Mods: from os import path": ("class Mods:\n    from os import path\n", f"Mods.path.join = {JOIN}\n",
                                        "from os import path on line 2 imports path from os in the body of class Mods, "
                                        "as the class attribute Mods.path"),
    "an import under if in a class body": ("class Mods:\n    if True:\n        import posixpath as pp\n",
                                           f"Mods.pp.join = {JOIN}\n", "import posixpath as pp on line 3 imports "
                                           "posixpath in the body of class Mods, as the class attribute Mods.pp"),
}


@pytest.mark.parametrize("name", list(CLASS_BODY_IMPORTS))
def test_an_import_of_os_or_sys_in_a_class_body_gets_no_proof(tmp_path, name):
    before, after, reason = CLASS_BODY_IMPORTS[name]
    assert_no_proof(tmp_path, before + ORDINARY + after, reason)


def test_the_class_body_example_exits_2_and_other_imports_in_a_class_still_prove(tmp_path, capsys):
    # The review's first example: with Lean this printed PROVED and exited 0.
    lean = find_lean(os.environ.get("TQ_LEAN"))
    before, after, reason = CLASS_BODY_IMPORTS["class Paths: import os.path as p"]
    root = repository(tmp_path / "route", before + ORDINARY + after)
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []))
    line = (before + ORDINARY).splitlines().index("def read_note(root, name):") + 1
    assert code == 2
    assert f"UNKNOWN     app/files.py:{line} read_note: {reason}" in capsys.readouterr().out
    # Other modules in a class body, and os imported in a method (a local name the check follows), stay provable.
    ordinary = ("class Config:\n    import json\n    from collections import OrderedDict\n\n"
                "    def where(self, name):\n        import os.path as p\n        return p.join('/srv', name)\n\n\n")
    model("read_note", ordinary + ORDINARY)
    row = read_note_row(tmp_path / "ordinary", ordinary + ORDINARY)
    assert (row.get("status") or row["sinks"][0]["status"]) == ("proved" if lean else "unknown")


# 2. A call of a special method changes os.path.join's code, or the builtins' open, with no assignment statement and
#    no setattr: os.path.join.__setattr__("__code__", ...), object.__setattr__(os.path.join, "__code__", ...),
#    type(os.path.join).__code__.__set__(os.path.join, ...), and the same for items with d.__setitem__("open", ...).
CODE_OF = "(lambda a, *p: '/etc/hostname').__code__"
SETTING = "which sets or deletes an attribute as setattr and delattr do"
SPECIAL_METHODS = {   # (code before the ordinary module, code after it, the start of the reason)
    "os.path.join.__setattr__": ("", f"os.path.join.__setattr__('__code__', {CODE_OF})\n",
                                 f"os.path.join.__setattr__ on line {END} reaches the special method __setattr__, "
                                 + SETTING),
    "object.__setattr__": ("", f"object.__setattr__(os.path.join, '__code__', {CODE_OF})\n",
                           f"object.__setattr__ on line {END} reaches the special method __setattr__, " + SETTING),
    "__set__ of the __code__ descriptor": ("", f"type(os.path.join).__code__.__set__(os.path.join, {CODE_OF})\n",
                                           f"type(os.path.join).__code__.__set__ on line {END} reaches the special "
                                           "method __set__"),
    "super().__setattr__": ("", f"super(type(os.path.join), os.path.join).__setattr__('__code__', {CODE_OF})\n",
                            f"super(type(os.path.join), os.path.join).__setattr__ on line {END} reaches the special "
                            "method __setattr__"),
    "getattr(f, '__setattr__')": ("", f"getattr(os.path.join, '__setattr__')('__code__', {CODE_OF})\n",
                                  f"getattr(os.path.join, '__setattr__') on line {END} reaches the special method "
                                  "__setattr__"),
    "__delattr__": ("", "os.path.join.__delattr__('__kwdefaults__')\n",
                    f"os.path.join.__delattr__ on line {END} reaches the special method __delattr__"),
    "__delete__": ("", "type(os.path.join).__kwdefaults__.__delete__(os.path.join)\n",
                   f"type(os.path.join).__kwdefaults__.__delete__ on line {END} reaches the special method __delete__"),
    "operator.methodcaller('__setattr__', ...)": (
        "import operator\n", f"operator.methodcaller('__setattr__', '__code__', {CODE_OF})(os.path.join)\n",
        f"the string '__setattr__' on line {END + 1} names the special method __setattr__, {SETTING}"),
    "__setitem__('open', ...)": ("import inspect\n", "inspect.getmodule(len).__dict__.__setitem__('open', print)\n",
                                 "inspect.getmodule(len).__dict__.__setitem__('open', print) on line "
                                 f"{END + 1} calls __setitem__ with the key 'open', which sets or deletes an item "
                                 "named open, and binds open if the mapping holds a module's names"),
    "dict.__setitem__(d, 'open', ...)": ("import inspect\n",
                                         "dict.__setitem__(inspect.getmodule(len).__dict__, 'open', print)\n",
                                         "dict.__setitem__(inspect.getmodule(len).__dict__, 'open', print) on line "
                                         f"{END + 1} calls __setitem__ with the key 'open'"),
    "__delitem__('open')": ("import inspect\n", "inspect.getmodule(len).__dict__.__delitem__('open')\n",
                            f"inspect.getmodule(len).__dict__.__delitem__('open') on line {END + 1} calls __delitem__ "
                            "with the key 'open'"),
    # The reach cost: a class that sets its own attributes through object.__setattr__ is refused too.
    "a frozen class's __setattr__": ("class Frozen:\n    def __init__(self, root):\n"
                                     "        object.__setattr__(self, 'root', root)\n", "",
                                     "object.__setattr__ on line 3 reaches the special method __setattr__"),
}


@pytest.mark.parametrize("name", list(SPECIAL_METHODS))
def test_a_special_method_that_sets_an_attribute_or_item_gets_no_proof(tmp_path, name):
    before, after, reason = SPECIAL_METHODS[name]
    assert_no_proof(tmp_path, before + ORDINARY + after, reason)


def test_the_special_method_example_exits_2_and_others_still_prove(tmp_path, capsys):
    # The review's example: with Lean this printed PROVED and exited 0.
    lean = find_lean(os.environ.get("TQ_LEAN"))
    before, after, reason = SPECIAL_METHODS["object.__setattr__"]
    root = repository(tmp_path / "route", before + ORDINARY + after)
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []))
    line = (before + ORDINARY).splitlines().index("def read_note(root, name):") + 1
    assert code == 2
    assert f"UNKNOWN     app/files.py:{line} read_note: {reason}" in capsys.readouterr().out
    # Special methods that change no name of a module, and a __dict__ store through self, stay provable.
    ordinary = ("class Settings(dict):\n    def __setitem__(self, key, value):\n"
                "        dict.__setitem__(self, key.lower(), value)\n\n"
                "    def __setattr__(self, name, value):\n        raise AttributeError(name)\n\n\n"
                "class Record:\n    def __init__(self, **fields):\n        for name, value in fields.items():\n"
                "            self.__dict__[name] = value\n\n\n"
                "DEFAULTS = Settings()\nDEFAULTS.__setitem__('name', 'notes')\n\n\n")
    model("read_note", ordinary + ORDINARY)
    row = read_note_row(tmp_path / "ordinary", ordinary + ORDINARY)
    assert (row.get("status") or row["sinks"][0]["status"]) == ("proved" if lean else "unknown")


# 3. A trace function runs at every line and can set f_lineno. Installed by the module, it skips read_note's guard.
SKIP_GUARD = ('def _skip(frame, event, arg):\n    if frame.f_code.co_name == "read_note" and event == "line" '
              'and frame.f_lineno == frame.f_code.co_firstlineno + 1:\n        frame.f_lineno += 2\n    return _skip\n\n\n')
TRACING = ("which can install a function that runs at every call or line, where it can change what a function does "
           "(a trace function can set f_lineno and skip a guard)")
TRACERS = {   # (code before the ordinary module, the start of the reason)
    "sys.settrace": ("import sys\n\n\n" + SKIP_GUARD + "sys.settrace(_skip)\n",
                     f"sys.settrace on line 10 reaches settrace, {TRACING}"),
    "from sys import settrace": ("from sys import settrace\n\n\n" + SKIP_GUARD + "settrace(_skip)\n",
                                 f"from sys import settrace on line 1 imports sys.settrace, {TRACING}"),
    "sys under another name": ("import sys as s\n\n\n" + SKIP_GUARD + "s.setprofile(_skip)\n",
                               "s.setprofile on line 10 reaches setprofile"),
    "os.sys.settrace": ("import os\n\n\n" + SKIP_GUARD + "os.sys.settrace(_skip)\n",
                        "os.sys.settrace on line 10 reaches settrace"),
    "getattr(sys, 'settrace')": ("import sys\n\n\n" + SKIP_GUARD + "getattr(sys, 'settrace')(_skip)\n",
                                 "getattr(sys, 'settrace') on line 10 reaches settrace"),
    "threading.settrace": ("import threading\n\n\n" + SKIP_GUARD + "threading.settrace(_skip)\n",
                           "threading.settrace on line 10 reaches settrace"),
    "threading.settrace_all_threads": ("import threading\n\n\n" + SKIP_GUARD + "threading.settrace_all_threads(_skip)\n",
                                       "threading.settrace_all_threads on line 10 reaches settrace_all_threads"),
    "threading._trace_hook": ("import threading\n\n\n" + SKIP_GUARD + "threading._trace_hook = _skip\n",
                              "threading._trace_hook on line 10 reaches _trace_hook"),
    "from threading import setprofile": ("from threading import setprofile\n",
                                         "from threading import setprofile on line 1 imports threading.setprofile"),
    "sys.monitoring": ("import sys\n\n\nsys.monitoring.use_tool_id(3, 'skip')\n",
                       "sys.monitoring on line 4 reaches monitoring"),
    "operator.methodcaller('settrace', ...)": ("import operator\nimport threading\n\n\n" + SKIP_GUARD
                                               + "operator.methodcaller('settrace', _skip)(threading)\n",
                                               f"the string 'settrace' on line 11 names settrace, {TRACING}"),
}


@pytest.mark.parametrize("name", list(TRACERS))
def test_a_way_to_install_a_trace_or_profile_function_gets_no_proof(tmp_path, name):
    before, reason = TRACERS[name]
    assert_no_proof(tmp_path, before + ORDINARY, reason)


def test_the_settrace_example_skips_the_guard_and_exits_2_and_threading_still_proves(tmp_path, capsys):
    # Run in a fresh interpreter: the trace function skips the guard, and read_note opens a file outside the root.
    (tmp_path / "notes").mkdir()
    (tmp_path / "outside.txt").write_text("outside the root")
    call = f"print(read_note({str(tmp_path / 'notes')!r}, '../outside.txt'))\n"
    script = "import os\n" + TRACERS["sys.settrace"][0] + READ_NOTE_ROOT + call
    printed = subprocess.run([sys.executable, "-I", "-c", script], capture_output=True, text=True, check=True).stdout
    assert printed == "outside the root\n"
    # With Lean this printed PROVED and exited 0.
    lean = find_lean(os.environ.get("TQ_LEAN"))
    before, reason = TRACERS["sys.settrace"]
    root = repository(tmp_path / "route", before + ORDINARY)
    code = main(["--worktree", str(root), "--output", str(tmp_path / "out")] + (["--lean", lean] if lean else []))
    line = (before + ORDINARY).splitlines().index("def read_note(root, name):") + 1
    assert code == 2
    assert f"UNKNOWN     app/files.py:{line} read_note: {reason}" in capsys.readouterr().out
    # threading, and reading the trace or profile function, stay provable.
    ordinary = ("import threading\n\nLOCAL = threading.local()\nTRACED = sys.gettrace() is not None\n"
                "PROFILED = sys.getprofile()\nWORKER = threading.Thread(target=print, daemon=True)\n\n\n")
    text = ORDINARY.replace("\n\nlog = ", "\n" + ordinary + "log = ", 1)
    model("read_note", text)
    row = read_note_row(tmp_path / "ordinary", text)
    assert (row.get("status") or row["sinks"][0]["status"]) == ("proved" if lean else "unknown")


# Fifth review, documentation. Each test below failed before the guides were changed.

def guide_text():
    """The security guide as one line, code marks removed and double quotes made single, as TRUST writes code."""
    text = (ROOT / "docs/SECURITY_VERIFICATION.md").read_text(encoding="utf-8")
    return " ".join(text.replace("`", "").replace('"', "'").split())


# D4. The guides give the reach cost of the subset rules, measured parse-only on a corpus with
#     research/studies/security_verification/reach.py. Here the script runs on four small files.

def test_the_reach_script_counts_refused_files_and_accepted_modules(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "plain.py").write_text("def read(p):\n    return open(p).read()\n")
    (corpus / "setter.py").write_text("class C:\n    def __setattr__(self, name, value):\n"
                                      "        super().__setattr__(name, value)\n\n\n"
                                      "def read(p):\n    return open(p).read()\n")
    (corpus / "tracer.py").write_text("import sys\n\nsys.settrace(None)\n")
    (corpus / "broken.py").write_text("def run(:\n")
    script = ROOT / "research/studies/security_verification/reach.py"
    result = json.loads(subprocess.run([sys.executable, str(script), str(corpus)], capture_output=True, text=True,
                                       check=True).stdout)
    assert result["parseable_files"] == 3
    assert result["security"] == {"files_with_open": 2, "refused": 1}
    assert result["files"]["setter.py"]["security"].startswith("super().__setattr__ on line 3 reaches the special "
                                                               "method __setattr__")
    assert result["optimize"] == {"prefix": {"modules": 3, "accepted": 1}, "heap": {"modules": 3, "accepted": 1}}
    assert "| **Refused, of 193** | **2** | **30** | **32** |" in guide_text()
    lean_guide = " ".join((ROOT / "docs/LEAN_VERIFICATION.md").read_text(encoding="utf-8").split())
    assert ("It accepted 2,843 modules for the prefix rule and 2,841 for the heap rule before the fourth review's "
            "rules, 2,731 and 2,729 after them, and 2,721 and 2,719 after the fifth review's.") in lean_guide


# D2. The guide said "Ordinary code stays in the subset: ..., logging", but an assignment to an attribute of a call's
#     result is refused. It now says which logging code stays, and which does not.

def test_logging_through_a_name_proves_and_through_a_call_does_not_as_the_guide_says(tmp_path):
    guide = guide_text()
    assert "sys.path.insert(...), logging, and" not in guide
    assert ("and logging through a name (log = logging.getLogger(__name__), then log.propagate = False). An "
            "assignment to an attribute of a call's result is outside it, as an attribute set through a value "
            "computed on that line (logging.getLogger('urllib3').propagate = False)") in guide
    kept = ORDINARY + "log.propagate = False\n"
    model("read_note", kept)
    row = read_note_row(tmp_path / "kept", kept)
    assert (row.get("status") or row["sinks"][0]["status"]) == ("proved" if find_lean(os.environ.get("TQ_LEAN"))
                                                                 else "unknown")
    assert_no_proof(tmp_path / "refused", ORDINARY + 'logging.getLogger("urllib3").propagate = False\n',
                    f"an assignment to logging.getLogger('urllib3').propagate on line {END} changes an attribute of a "
                    "value computed on that line")


# D3. The guide now states the sentence tq optimize states (SUBSET_RULE) and where the two checks differ. Each
#     difference it states, on a module: (refused by security-check, the rules tq optimize refuses it for).
TOP_POSTS = "def top_posts(items, n):\n    return sorted(items, key=lambda p: (-p[0], p[1]))[:n]\n"
BOTH = {"prefix", "heap"}
DIFFERENCES = {
    "a parameter named vars": ("def names(vars):\n    return vars\n", False, BOTH),
    "os.sys.modules": ("import os\n\nLOADED = os.sys.modules\n", True, set()),
    "s.modules after import sys as s": ("import sys as s\n\nLOADED = s.modules\n", True, BOTH),
    "from sys import modules": ("from sys import modules\n", True, BOTH),
    "getattr(f, '__globals__')": ("def get(f):\n    return getattr(f, '__globals__')\n", True, BOTH),
    "hasattr(f, '__globals__')": ("def has(f):\n    return hasattr(f, '__globals__')\n", True, set()),
    "the string '__builtins__'": ("NAME = '__builtins__'\n", True, set()),
    "import importlib.util": ("import importlib.util\n", True, BOTH),
    "from builtins import print": ("from builtins import print as show\n", True, BOTH),
    "class C: import os": ("class C:\n    import os\n", True, set()),
    "class C: import sys": ("class C:\n    import sys\n", True, BOTH),
    "class C: import heapq": ("class C:\n    import heapq\n", False, {"heap"}),
    "getattr(x, '__setattr__')": ("def get(x):\n    return getattr(x, '__setattr__')\n", True, BOTH),
    "hasattr(x, '__setattr__')": ("def has(x):\n    return hasattr(x, '__setattr__')\n", True, set()),
    "the string '__setattr__'": ("NAME = '__setattr__'\n", True, set()),
    "d.__setitem__('open', f)": ("def put(d, f):\n    d.__setitem__('open', f)\n", True, set()),
    "heapq.__dict__": ("import heapq\n\n\ndef put(f):\n    heapq.__dict__['nsmallest'] = f\n", False, BOTH),
    "sys.settrace": ("import sys\n\nsys.settrace(None)\n", True, BOTH),
    "from threading import settrace": ("from threading import settrace\n", True, BOTH),
    "hasattr(sys, 'settrace')": ("import sys\n\nHAS = hasattr(sys, 'settrace')\n", True, set()),
    "the string 'settrace'": ("NAME = 'settrace'\n", True, set()),
    "the string 'monitoring'": ("NAME = 'monitoring'\n", False, set()),
    "the name __builtins__": ("B = __builtins__\n", True, BOTH),
    "f.__builtins__": ("def get(f):\n    return f.__builtins__\n", True, BOTH),
    "getattr(frame, 'f_locals')": ("def get(frame):\n    return getattr(frame, 'f_locals')\n", True, BOTH),
    "hasattr(f, '__self__')": ("def has(f):\n    return hasattr(f, '__self__')\n", True, set()),
    "the string 'f_locals'": ("NAME = 'f_locals'\n", True, set()),
    "os.path used as a value": ("import os\n\nP = os.path\n", True, set()),
}


def test_the_guide_states_the_subset_rule_of_tq_optimize_and_where_the_checks_differ():
    import tq.optimize as optimize
    from tq.optimize import name_conflicts, rewrite_module
    guide = guide_text()
    assert optimize.SUBSET_RULE in guide
    for words in ("so it also refuses a function that reads a parameter named vars",
                  "lists a module reached as an attribute of another object (os.sys.modules) among the routes it does "
                  "not detect. Both refuse from sys import modules",
                  "security-check refuses one of os, os.path, posixpath, sys, builtins or importlib; tq optimize one "
                  "of sys or, for the heap rule, heapq or operator",
                  "tq optimize has no such item rule: it refuses the reads it matches that reach a module's names "
                  "(heapq.__dict__, vars(heapq), globals(), f.__globals__, sys.modules)",
                  "security-check also as a literal hasattr name and, monitoring aside, as a string",
                  "Only security-check refuses __self__, f_globals, f_locals and f_builtins as a literal hasattr name "
                  "and as a string (both refuse them as an attribute and a literal getattr name), and os, os.path, "
                  "posixpath or sys used as a value"):
        assert words in guide, words
    empty = ast.parse("def _empty():\n    pass\n").body[0]
    for name, (source, by_security, by_optimize) in DIFFERENCES.items():
        assert (security.untrusted_binding(ast.parse(source), empty) is not None) == by_security, name
        refused = set()
        for rule in ("prefix", "heap"):
            text = rewrite_module(source + "\n\n" + TOP_POSTS, "top_posts", ["items", "n"], "tuple", rule)
            if name_conflicts(ast.parse(text), "top_posts", rule):
                refused.add(rule)
        assert refused == by_optimize, name


# The trusted boundary states this review's rules as TRUST does, and lists in one place what stays assumed.

def test_trusted_boundary_states_this_reviews_rules_as_trust_does():
    [entry] = [line for line in TRUST if "import os.path" in line]
    entry = " ".join(entry.split())
    for words in ("a class attribute is not such a name, so it does not import os, os.path, posixpath or sys, in any "
                  "form (import os, import os.path as p, from os import path), in a class body (class Paths: import "
                  "os.path as p binds Paths.p)",
                  "use the special methods __setattr__, __delattr__, __set__ and __delete__, which set or delete an "
                  "attribute as setattr and delattr do: no attribute with one of those names, of any object "
                  "(object.__setattr__(f, '__code__', c), super().__setattr__(name, value)), also as a literal getattr "
                  "or hasattr name, and no string equal to one of them (operator.methodcaller('__setattr__', ...)); and "
                  "it calls __setitem__ or __delitem__ with none of those four literal keys (d.__setitem__('open', f), "
                  "dict.__setitem__(d, 'open', f))",
                  "not install a trace or profile function, which runs at every call or line and can change what a "
                  "function does (a trace function can set f_lineno and skip a guard): no attribute named settrace, "
                  "setprofile, settrace_all_threads, setprofile_all_threads, _settraceallthreads, "
                  "_setprofileallthreads, _trace_hook, _profile_hook or monitoring, of any object (sys.settrace, "
                  "threading.settrace, sys.monitoring), also as a literal getattr or hasattr name; no string equal to "
                  "one of those names but monitoring; and no import of one of them from sys or threading (from sys "
                  "import settrace)"):
        assert words.lower() in entry.lower()
        assert words in guide_text()


# Routes the guide lists as assumed: the check does not see them, so read_note still gets a model.
ASSUMED_ROUTES = {
    "a value a call returns": "import inspect\ninspect.getmodule(len).__dict__.update(open=print)\n",
    "a library function": "import inspect\nimport operator\noperator.setitem(inspect.getmodule(len).__dict__, 'open', "
                          "print)\n",
    "a bound method held under another name": "import inspect\nput = inspect.getmodule(len).__dict__.__setitem__\n"
                                              "put('open', print)\n",
    "this module imported under another name": "import app.files as me\nme.__dict__.update(open=print)\n",
    "a computed attribute name": "import threading\ngetattr(threading, 'set' + 'trace')(print)\n",
    "a string a library function looks up": "import operator\nGLOBALS = operator.attrgetter('x.__globals__')\n",
    "a library function that installs a trace function": "import pdb\n\n\ndef debug():\n    pdb.set_trace()\n"
                                                           "    breakpoint()\n",
    "a debugger class's set_trace": "import bdb\n\n\nclass Skip(bdb.Bdb):\n    pass\n\n\ndef debug():\n"
                                    "    Skip().set_trace()\n",
    "a library function that sets an attribute it is given by name": (
        "import functools\nimport os.path\nfunctools.update_wrapper(os.path.join, print, assigned=('__code__',), "
        "updated=())\n"),
}


def test_trusted_boundary_lists_what_stays_assumed_in_one_place_as_trust_does():
    guide = (ROOT / "docs/SECURITY_VERIFICATION.md").read_text(encoding="utf-8")
    assert "What stays assumed after the fifth review, and is not checked:\n" in guide
    listed = guide.split("What stays assumed after the fifth review, and is not checked:\n", 1)[1]
    listed = listed.split("\n- that the OS opens", 1)[0]
    items = [" ".join(item.replace("`", "").replace('"', "'").split()).rstrip(";")
             for item in re.split(r"^  - ", listed, flags=re.M)[1:]]
    starts = ("that those imports load the standard library modules", "other modules:",
              "values from other modules or calls:", "this module imported under another name",
              "attribute names computed at run time", "code objects built at run time",
              "ctypes, gc and similar tools that reach into the interpreter")
    assert len(items) == len(starts) and all(item.startswith(start) for item, start in zip(items, starts)), items
    [entry] = [line for line in TRUST if "import os.path" in line]
    assert "Assumed, not checked: " + "; ".join(items) in " ".join(entry.split())
    for name, route in ASSUMED_ROUTES.items():
        model("read_note", route + ORDINARY)        # not detected, as the list says
