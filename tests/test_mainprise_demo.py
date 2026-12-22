"""Reviewer onboarding: exercise the real pipeline without research downloads or network."""
import json
import socket
import subprocess
from html.parser import HTMLParser
from pathlib import Path

import pytest

from mainprise import estimate, report
from mainprise._util import read_jsonl
from mainprise.cli import main
from mainprise.demo import build_demo


def _verify_args(root, filename="designations.jsonl"):
    return ["designate", "--schedule", str(root / "schedule.json"),
            "--seeds", str(root / "seeds.json"), "--verify", str(root / filename),
            "--prs", str(root / "prs.jsonl"), "--published", str(root / "published.json")]


def test_demo_end_to_end_and_tampering(tmp_path, capsys):
    root = tmp_path / "reviewer"
    summary = build_demo(root)
    audits = read_jsonl(root / "audits.jsonl")
    assert summary["input_prs"] == 240
    assert summary["lane_prs"] == 192
    assert 0 < len(audits) < summary["lane_prs"]
    assert summary["audited"] == summary["designated"] == len(audits)
    assert 0 < summary["escapes"] < summary["audited"]
    assert summary["escapes"] == sum(a["audit_fail"] for a in audits)
    assert summary["per_1000"] == pytest.approx(1000 * summary["escapes"] / len(audits))
    lo, hi = summary["interval_95_per_1000"]
    assert 0 <= lo <= summary["per_1000"] <= hi <= 1000
    assert main(_verify_args(root)) == 0
    assert json.loads(capsys.readouterr().out)["verified"] is True
    for filename in ("tampered-designations.jsonl", "missing-designations.jsonl"):
        assert main(_verify_args(root, filename)) == 1
        assert json.loads(capsys.readouterr().out)["verified"] is False
    verification = json.loads((root / "verification.json").read_text())
    assert verification["intact_problems"] == []
    assert verification["changed_designation_problems"]
    assert verification["missing_lane_pr_problems"]


def test_demo_has_repeatable_selection_and_estimates(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    build_demo(a)
    build_demo(b)
    for filename in ("designations.jsonl", "audits.jsonl", "summary.json", "schedule.json", "published.json"):
        assert (a / filename).read_bytes() == (b / filename).read_bytes()


def test_demo_refuses_to_overwrite_existing_output(tmp_path, capsys):
    root = tmp_path / "existing"
    root.mkdir()
    sentinel = root / "keep.txt"
    sentinel.write_text("keep")
    assert main(["demo", "--output", str(root)]) == 2
    assert sentinel.read_text() == "keep"
    assert sorted(p.name for p in root.iterdir()) == ["keep.txt"]
    assert "error:" in capsys.readouterr().err


def test_demo_page_discloses_fixtures_and_links_to_real_artifacts(tmp_path):
    class Links(HTMLParser):
        def __init__(self):
            super().__init__()
            self.hrefs = []

        def handle_starttag(self, tag, attrs):
            if tag == "a":
                self.hrefs.extend(value for name, value in attrs if name == "href")

    root = tmp_path / "with spaces & symbols"
    summary = build_demo(root)
    page = (root / "index.html").read_text()
    links = Links()
    links.feed(page)
    assert "SYNTHETIC DEMO" in page
    assert "No customer ran this pilot" in page
    assert "demo-human" not in (root / "ledger.json").read_text()
    assert json.loads((root / "ledger.json").read_text())["human_account_mode"] == "pooled"
    assert f'{summary["per_1000"]:.1f}' in page
    assert "spaces" not in page        # the folder's own path is not embedded (commands use relative paths)
    assert links.hrefs
    for href in links.hrefs:
        assert "://" not in href and not Path(href).is_absolute()
        assert (root / href).is_file()
    saved = json.loads((root / "summary.json").read_text())
    assert saved["data_kind"] == "synthetic"
    assert saved["customer_pilot"] is False
    assert saved["sample_is_secret"] is False


def test_demo_runs_from_an_unrelated_directory_without_network(tmp_path, monkeypatch, capsys):
    def forbidden(*args, **kwargs):
        raise AssertionError("offline demo attempted network or a child process")

    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(subprocess, "run", forbidden)
    monkeypatch.chdir(tmp_path)
    assert main(["demo"]) == 0
    summary = json.loads(capsys.readouterr().out)
    assert Path(summary["open"]).is_file()
    assert "synthetic" in summary["units"]


def test_unfilled_audit_queue_is_not_counted_as_passing(tmp_path):
    root = tmp_path / "pending"
    build_demo(root)
    rows = read_jsonl(root / "designations.jsonl")
    pending = read_jsonl(root / "audit_queue.jsonl")
    measured = estimate.escape_rate(report.merge_rows(rows, audits=pending), "audit_fail", "synthetic audit units")
    assert measured["overall"]["audited"] == 0
    assert measured["overall"]["rate"] is None
    assert measured["overall"]["unaudited_designated"] == len(pending)


def test_demo_names_its_files_by_relative_paths(tmp_path):
    """A shared demo folder reveals no local path, and its verify command runs from inside the folder."""
    root = tmp_path / "secret-user-dir" / "demo"
    build_demo(root)
    for name in ("index.html", "README.md", "running_fix.md"):
        text = (root / name).read_text(encoding="utf-8")
        assert "secret-user-dir" not in text, name
        assert str(tmp_path) not in text, name
    assert "--schedule schedule.json" in (root / "README.md").read_text(encoding="utf-8")


def test_a_failed_demo_build_leaves_nothing_behind(tmp_path, monkeypatch):
    import mainprise.demo as demo

    def broken(root):
        raise ValueError("reviewer demo integrity checks failed")

    monkeypatch.setattr(demo, "_verify_from_disk", broken)
    root = tmp_path / "demo"
    with pytest.raises(ValueError):
        build_demo(root)
    assert not root.exists()
    assert list(tmp_path.iterdir()) == []
    monkeypatch.undo()
    build_demo(root)     # the same path then works
    assert (root / "index.html").is_file()
