"""tq self-check: the parts that must hold for its answer to mean anything.  The whole exam runs in CI's own job."""
import ast
import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import pytest

pytest.importorskip("hypothesis")
pytestmark = pytest.mark.skipif(sys.version_info < (3, 12), reason="Claim Check needs Python 3.12+")

from tq import planted, selfcheck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture(scope="module")
def pool():
    with ThreadPoolExecutor(4) as executor:
        yield executor


def test_the_examiner_imports_nothing_from_the_checker():
    """Its judge must not share a fault with what it judges.  (WORKER, a text here, is the checker's side.)"""
    for module in (selfcheck, planted):
        with open(module.__file__, encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
        names = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        names += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not [n for n in names if "claimcheck" in n], names
    assert "import tq" not in selfcheck.JUDGE and "claimcheck" not in selfcheck.JUDGE


def test_plain_python_confirms_every_known_answer(pool):
    cases = selfcheck.known_cases()
    assert selfcheck.check_witnesses(cases, pool) == []
    assert all(case["witnesses"] for case in cases if case["expected"] != "unknown")
    wrong = dict(cases[0], witnesses=["f(3)"])   # both versions agree there
    assert selfcheck.check_witnesses([wrong], pool) == ["a boundary moved: plain Python says same on f(3)"]


def test_every_sabotage_still_finds_the_line_it_breaks(tmp_path):
    for number, (_, edits) in enumerate(selfcheck.SABOTAGE):
        folder = tmp_path / str(number)
        folder.mkdir()
        selfcheck.sabotaged(ROOT, edits, str(folder))
        for file, _, _ in edits:
            ast.parse((folder / "tq" / "claimcheck" / file).read_text(encoding="utf-8"))


def test_a_sabotage_that_no_longer_applies_is_an_error(tmp_path):
    with pytest.raises(SystemExit, match="occurs 0 times"):
        selfcheck.sabotaged(ROOT, [("child.py", "no such line\n", "")], str(tmp_path))


def test_a_function_gone_from_the_checker_is_an_error(monkeypatch):
    monkeypatch.setattr(selfcheck, "OWN", [("child.py", "no_such_function")])
    with pytest.raises(SystemExit, match="no_such_function"):
        selfcheck.own_cases(ROOT)


def answer(status, tier=None, call=None, script="raise SystemExit(1)"):
    return {"status": status, "tier": tier, "call": call, "script": script}


def test_the_marking_goes_by_plain_python_not_by_the_checkers_word(pool, monkeypatch):
    boundary = selfcheck.known_cases()[0]
    marked = lambda case, said: selfcheck.mark([case], [said], pool)[0]   # noqa: E731
    assert marked(boundary, answer("counterexample", "A", "f(10)")) == []
    assert "plain Python shows none" in marked(boundary, answer("counterexample", "A", "f(3)"))[0]
    assert "exits 0, not 1" in marked(boundary, answer("counterexample", "A", "f(10)", script="pass"))[0]
    assert "got no_difference" in marked(boundary, answer("no_difference"))[0]
    assert "tier B" in marked(boundary, answer("counterexample", "B", "f(10)"))[0]
    assert "overlooked" in marked(boundary, answer("overlooked"))[0]
    bug = dict(boundary, part="bug")
    assert marked(bug, answer("counterexample", "A", "f(10)")) == []
    assert "0 of 1 bugs" in marked(bug, answer("no_difference"))[0]
    assert "0 of 1 bugs" in marked(bug, answer("counterexample", "A", "f(object())"))[0]   # not shown: not counted
    rewrite = dict(boundary, part="rewrite", new=boundary["old"])
    assert "false alarm" in marked(rewrite, answer("counterexample", "A", "f(10)"))[0]
    assert "could not decide" in marked(rewrite, answer("unknown"))[0]


def test_the_marking_reads_what_the_report_says_too(pool):
    case = dict(selfcheck.known_cases()[0], says="value", ran={"old": [1, 1]}, rows=[["f", "modified"]])
    right = dict(answer("counterexample", "A", "f(10)"), text="value", ran={"old": [1, 1]}, rows=[["f", "modified"]])
    marked = lambda **other: selfcheck.mark([case], [dict(right, **other)], pool)[0]   # noqa: E731
    assert marked() == []
    assert "does not say" in marked(text="only the type differs")[0]
    assert "ran {'old': [0, 1]}, not" in marked(ran={"old": [0, 1]})[0]
    assert "rows [], not" in marked(rows=[])[0]


def test_answers_come_back_in_the_order_of_the_questions(pool, monkeypatch):
    monkeypatch.setattr(selfcheck, "python", lambda *a, data=None, **k: (0, "\n@@" + data))   # each case is its answer
    cases = [{"n": n, "slow": n in (3, 7)} for n in range(11)]
    assert selfcheck.ask("anywhere", cases, pool) == cases


def test_a_blinded_copy_of_the_checker_fails_and_the_real_one_passes(pool):
    cases = selfcheck.known_cases()[:4]
    with tempfile.TemporaryDirectory() as folder:   # not tmp_path, which the sandbox's user cannot read
        os.chmod(folder, 0o755)
        real, blind = os.path.join(folder, "real"), os.path.join(folder, "blind")
        os.mkdir(real), os.mkdir(blind)
        selfcheck.copy_package(os.path.join(ROOT, "tq"), real)
        selfcheck.sabotaged(real, selfcheck.SABOTAGE[0][1], blind)
        assert selfcheck.mark(cases, selfcheck.ask(real, cases, pool), pool)[0] == []
        assert len(selfcheck.mark(cases, selfcheck.ask(blind, cases, pool), pool)[0]) == 4


def test_the_trusted_commit_is_a_full_commit_id():
    with open(os.path.join(ROOT, ".github", "trusted-verifier"), encoding="utf-8") as handle:
        revision = handle.read().strip()
    assert len(revision) == 40 and int(revision, 16)
