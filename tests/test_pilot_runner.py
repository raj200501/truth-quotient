"""The agent-PR study runner's dependency step (research/studies/claim_check/run_aidev.py), on an owned fixture.

A repository declares one dependency, a local wheel built here, and a pull request changes what a function
that calls it returns.  With the plan's install step the package runs for real inside the sandbox and the
change is a counterexample; with stand-ins only, the input needs a stand-in and nothing is claimed.
"""
import importlib.util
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


def load_runner():
    spec = importlib.util.spec_from_file_location("run_aidev", RUNNER)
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
    name = os.path.basename(wheel(os.path.join(repo, "vendor")))
    with open(os.path.join(repo, "requirements.txt"), "w") as handle:
        handle.write(f"./vendor/{name}\n")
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
    assert install["command"].startswith("pip install -r requirements.txt")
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
    site, info = runner.install(pr, work, "auto")
    assert info["status"] == "installed", info
    assert "secret-value" not in " ".join(seen["env"].values())
    assert set(seen["env"]) <= {"PATH", "HOME", "LANG", "TMPDIR", "PIP_CERT", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE",
                                *runner.PROXY_VARIABLES}
