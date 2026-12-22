"""The agent-PR study runner's dependency step (research/studies/claim_check/run_aidev.py), on an owned fixture.

A repository declares one dependency, a local wheel built here, and a pull request changes what a function
that calls it returns.  With the plan's install step the package runs for real inside the sandbox and the
change is a counterexample; with stand-ins only, the input needs a stand-in and nothing is claimed.  The
install takes named requirements from wheels only, so no package's build code runs outside the sandbox.
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pytest

pytest.importorskip("hypothesis")
pytestmark = pytest.mark.skipif(sys.version_info < (3, 12), reason="Claim Check needs Python 3.12+")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNNER = os.path.join(ROOT, "research", "studies", "claim_check", "run_aidev.py")
SUMMARIZE = os.path.join(os.path.dirname(RUNNER), "summarize.py")


def load_runner(path=RUNNER):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wheel(folder):
    """A wheel for a package nothing else installs, built by hand (no network, no build backend)."""
    path = os.path.join(folder, "tinydep_cc-1.0-py3-none-any.whl")
    info = "tinydep_cc-1.0.dist-info"
    files = {
        "tinydep_cc/__init__.py": "def double(x):\n    return 2 * x\n",
        f"{info}/METADATA": "Metadata-Version: 2.1\nName: tinydep-cc\nVersion: 1.0\n",
        f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: hand\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    record = "".join(f"{name},,\n" for name in files) + f"{info}/RECORD,,\n"
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in files.items():
            archive.writestr(name, text)
        archive.writestr(f"{info}/RECORD", record)
    return path


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args],
                          check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def fixture_pr():
    # World-readable, so the sandbox's unprivileged user can read the installed package when the tests run as root.
    parent = tempfile.mkdtemp(prefix="pilot-runner-", dir=os.path.dirname(ROOT) if os.access(os.path.dirname(ROOT), os.W_OK) else None)
    os.chmod(parent, 0o755)
    repo = os.path.join(parent, "repo")
    os.makedirs(os.path.join(repo, "vendor"))
    os.makedirs(os.path.join(repo, "pkg"))
    wheel(os.path.join(repo, "vendor"))
    with open(os.path.join(repo, "requirements.txt"), "w") as handle:
        # a local folder of wheels, a named requirement, and lines that would need a build or another index
        handle.write("--find-links vendor\ntinydep-cc==1.0\n-e .\n./vendor/tinydep\ngit+https://example.invalid/x.git\n"
                     "--index-url https://example.invalid/simple\n")
    with open(os.path.join(repo, "pkg", "__init__.py"), "w") as handle:
        handle.write("")
    module = os.path.join(repo, "pkg", "mod.py")
    with open(module, "w") as handle:
        handle.write("import tinydep_cc\n\n\ndef bump(x: int) -> int:\n    return tinydep_cc.double(x) + 1\n")
    subprocess.run(["git", "init", "-q", repo], check=True)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    with open(module, "w") as handle:
        handle.write("import tinydep_cc\n\n\ndef bump(x: int) -> int:\n    return tinydep_cc.double(x) + 2\n")
    git(repo, "commit", "-qam", "refactor: no behavior change")
    head = git(repo, "rev-parse", "HEAD")
    yield parent, repo, base, head
    shutil.rmtree(parent, ignore_errors=True)


def run(runner, parent, repo, base, head, setting):
    from tq.claimcheck.prsource import PullRequest
    copy = os.path.join(parent, f"clone-{setting}")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = copy, base, head
    row = {"id": 1, "agent": "test", "merged": True, "owner_repo": "owner/repo", "number": 1, "html_url": "",
           "title": "refactor: no behavior change", "n_commits": 1, "modified_py": ["pkg/mod.py"]}
    work = os.path.join(parent, f"work-{setting}")
    os.makedirs(work)
    return runner.run_pr(row, work, os.path.join(parent, "repros"), setting, pr=pr)


def test_the_declared_dependency_runs_for_real_and_the_change_is_found(fixture_pr):
    runner = load_runner()
    record = run(runner, *fixture_pr, "auto")
    assert record["status"] == "done", record
    install = record["install"]
    assert install["status"] == "installed", install
    assert install["declared_in"] == "requirements.txt" and install["requirements"] == 1
    assert install["left_out"] == ["-e .", "./vendor/tinydep", "git+https://example.invalid/x.git",
                                   "--index-url https://example.invalid/simple"]
    assert any(name.startswith("tinydep_cc-1.0") for name in install["packages"])
    if os.getuid() == 0:
        assert install["user"] == f"uid {runner.INSTALL_UID}"
    [result] = record["functions"]
    assert result["qualname"] == "bump"
    assert result["status"] == "counterexample", result


def test_with_stand_ins_only_nothing_is_claimed(fixture_pr):
    record = run(load_runner(), *fixture_pr, "none")
    assert record["install"]["status"] == "off"
    [result] = record["functions"]
    assert result["status"] != "counterexample", result


def test_the_install_gets_no_credentials(monkeypatch, fixture_pr):
    """The install runs third-party build code: its environment holds the proxy address, nothing secret."""
    runner = load_runner()
    seen = {}
    real = subprocess.run

    def spy(command, *args, **kwargs):
        if "pip" in command and "--target" in command:
            seen["env"] = kwargs.get("env")
        return real(command, *args, **kwargs)

    monkeypatch.setenv("GH_TOKEN", "secret-value")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret-value")
    monkeypatch.setattr(runner.subprocess, "run", spy)
    parent, repo, base, head = fixture_pr
    from tq.claimcheck.prsource import PullRequest
    copy = os.path.join(parent, "clone-env")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = copy, base, head
    work = os.path.join(parent, "work-env")
    os.makedirs(work)
    sites, info = runner.install(pr, work, "auto")
    assert info["status"] == "installed", info
    assert "secret-value" not in " ".join(seen["env"].values())
    assert set(seen["env"]) <= {"PATH", "HOME", "LANG", "TMPDIR", "PIP_CERT", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE",
                                *runner.PROXY_VARIABLES}


def test_requirements_are_read_only_inside_the_copy(tmp_path):
    runner = load_runner()
    (tmp_path / "req").mkdir()
    (tmp_path / "wheels").mkdir()
    (tmp_path / "requirements.txt").write_text("-r req/base.txt\n--find-links wheels\n--find-links ../outside\n"
                                               "-r ../../etc/passwd\nflask==3.0 --hash=sha256:aa\n")
    (tmp_path / "req" / "base.txt").write_text("numpy ; python_version > '3'\n./vendored\n")
    requirements, links, left_out = runner.read_requirements(str(tmp_path), "requirements.txt")
    assert requirements == ["numpy ; python_version > '3'", "flask==3.0"]
    assert links == [os.path.realpath(tmp_path / "wheels")]
    assert left_out == ["./vendored", "--find-links ../outside", "-r ./../../etc/passwd"]


def test_a_project_that_declares_its_dependencies_only_through_its_build_gets_nothing_installed(fixture_pr):
    """setup.py would have to run to learn the dependencies; the runner does not run it."""
    runner = load_runner()
    parent, repo, base, head = fixture_pr
    os.remove(os.path.join(repo, "requirements.txt"))
    with open(os.path.join(repo, "setup.py"), "w") as handle:
        handle.write("raise SystemExit('setup.py must not run')\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "setup.py only")
    from tq.claimcheck.prsource import PullRequest
    copy = os.path.join(parent, "clone-build")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = copy, git(repo, "rev-parse", "HEAD"), head
    work = os.path.join(parent, "work-build")
    os.makedirs(work)
    sites, info = runner.install(pr, work, "auto")
    assert sites == [] and info["status"] == "build_only", info


def test_a_whole_run_from_fetch_to_summary(fixture_pr):
    """The command itself, on six local pull requests three at a time: fetch, install, check, record, resume, summary.
    Without root there is no isolated sandbox, and the runner refuses to start."""
    parent, repo, _, head = fixture_pr
    git(repo, "update-ref", "refs/pull/1/head", head)
    git(repo, "config", "uploadpack.allowFilter", "true")
    git(repo, "config", "uploadpack.allowAnySHA1InWant", "true")
    served = os.path.join(parent, "served", "owner")
    os.makedirs(served)
    ids = list(range(101, 107))
    for i in ids:
        shutil.copytree(repo, os.path.join(served, f"r{i}"))
    config = os.path.join(parent, "gitconfig")
    with open(config, "w") as handle:       # github.com is these folders; nothing leaves the machine
        handle.write(f'[url "file://{parent}/served/"]\n\tinsteadOf = https://github.com/\n[safe]\n\tdirectory = *\n')
    paths = {name: os.path.join(parent, name) for name in ("ids.txt", "frame.jsonl", "out.jsonl", "work")}
    with open(paths["ids.txt"], "w") as handle:
        handle.write("".join(f"{i}\n" for i in ids))
    with open(paths["frame.jsonl"], "w") as handle:
        for i in ids:
            handle.write(json.dumps({"id": i, "agent": "test", "merged": True, "owner_repo": f"owner/r{i}", "number": 1, "html_url": "",
                                     "title": "refactor: no behavior change", "tier": "AB"[i % 2], "n_commits": 1,
                                     "modified_py": ["pkg/mod.py"]}) + "\n")
    environment = {**os.environ, "GIT_CONFIG_GLOBAL": config, "GIT_CONFIG_COUNT": "0", "CLAIMCHECK_PILOT_ENGINE": "1"}
    command = [sys.executable, RUNNER, paths["ids.txt"], paths["out.jsonl"], "--frame", paths["frame.jsonl"],
               "--work", paths["work"], "--workers", "3"]
    done = subprocess.run(command, env=environment, capture_output=True, text=True)
    if os.getuid() != 0:
        assert done.returncode != 0 and "refusing to run: the sandbox is not isolated" in done.stderr, done.stderr
        assert not os.path.exists(paths["out.jsonl"])
        return
    assert done.returncode == 0, done.stderr
    with open(paths["out.jsonl"]) as handle:
        records = [json.loads(line) for line in handle]
    assert sorted(r["id"] for r in records) == ids
    for record in records:
        assert record["status"] == "done" and record["install"]["status"] == "installed", record
        assert [f["status"] for f in record["functions"]] == ["counterexample"], record
        assert record["functions"][0]["stand_ins"] == []
        assert record["made_with"]["engine_commit"] and record["made_with"]["python"] == sys.version.split()[0]
        assert os.path.exists(os.path.join(parent, "repros", record["functions"][0]["repro"]["file"]))
    assert os.listdir(paths["work"]) == []                       # each pull request's own folder is gone
    again = subprocess.run(command, env=environment, capture_output=True, text=True)
    assert "6 done, 0 to run" in again.stdout, again.stdout
    summary = load_runner(SUMMARIZE).summarize(ids, {i: {"tier": "AB"[i % 2]} for i in ids}, records)
    assert summary["kc1"]["count"] == 6 and summary["kc1"]["result"] == "passes" and len(summary["made_with"]) == 1


def test_the_reach_rule_counts_what_the_plan_says():
    summary = load_runner(SUMMARIZE)

    def function(status, examples=0, excluded=0, old=(1, 1), new=(1, 1), **more):
        coverage = {f"<cc:{side}>/m.py": {"reached": ran, "changed": changed} for side, (ran, changed) in (("old", old), ("new", new))}
        return {"status": status, "counts": {"examples": examples}, "excluded": {"return/timeout": excluded} if excluded else {},
                "coverage": coverage, "monitored": True, **more}

    assert summary.verdict(function("counterexample", 1, tier="B")) == "counterexample"
    assert summary.verdict(function("no_difference", 200)) == "no_difference"
    assert summary.verdict(function("no_difference", 199)) is None
    assert summary.verdict(function("no_difference", 250, excluded=51)) is None          # 199 were compared
    assert summary.verdict(function("no_difference", 300, old=(3, 5), new=(0, 0))) == "no_difference"
    assert summary.verdict(function("no_difference", 300, old=(5, 5), new=(2, 5))) is None    # each version, not pooled
    assert summary.verdict(function("unknown", 300)) is None

    ids = list(range(5))
    frame = {i: {"tier": "A"} for i in ids}
    records = [{"id": 0, "status": "done", "functions": [function("no_difference", 300), function("unknown", reason="signature changed: x")]},
               {"id": 1, "status": "unavailable"}, {"id": 2, "status": "done", "functions": [function("no_difference", 60)]},
               {"id": 3, "status": "done", "functions": []}]
    partial = summary.summarize(ids, frame, records)
    assert partial["kc1"]["result"] == "incomplete" and partial["not_run"] == 1
    records.append({"id": 4, "status": "done", "functions": [function("counterexample", 5, tier="A")]})
    whole = summary.summarize(ids, frame, records)
    assert (whole["kc1"]["count"], whole["kc1"]["of"], whole["kc1"]["result"]) == (2, 5, "passes")       # exactly 40%
    assert whole["funnel"]["fetched"] == 4 and whole["functions_not_checkable"] == {"signature changed": 1}
    assert whole["kc1_sensitivity"]["50 inputs instead of 200"]["count"] == 3
    with pytest.raises(ValueError):
        summary.summarize(ids[:4], frame, records)
