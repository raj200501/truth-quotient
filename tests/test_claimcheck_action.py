"""The GitHub Action step (tq/claimcheck/action.py): a pull request event in, outputs, summary and a comment out."""
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import threading

import pytest

if sys.version_info < (3, 12):
    pytest.skip("Claim Check needs Python 3.12 or later (it uses sys.monitoring)", allow_module_level=True)

from tq.claimcheck import action, deps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

OLD = """
def first_word(text: str) -> str:
    return text.split()[0]


def shout(text: str) -> str:
    return text.upper() + "!"
"""
CONTRADICTED = OLD.replace("text.split()[0]", 'text.split(" ")[0]')
EQUIVALENT = OLD.replace('text.upper() + "!"', 'f"{text.upper()}!"')


class Repo:
    def __init__(self, path):
        self.path = path
        path.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")

    def git(self, *args):
        done = subprocess.run(["git", "-C", str(self.path), *args], capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    def commit(self, name, text, message):
        (self.path / name).write_text(text)
        self.git("add", name)
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")


def run_check(tmp_path, monkeypatch, repo, base, head, title, body="", event_name="pull_request", **settings):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7, "title": title, "body": body,
                                                  "base": {"sha": base}, "head": {"sha": head}}}))
    outputs, summary, temp = tmp_path / "outputs", tmp_path / "summary.md", tmp_path / "runner-temp"
    temp.mkdir(exist_ok=True)
    for name, value in {"GITHUB_EVENT_PATH": str(event), "GITHUB_EVENT_NAME": event_name, "GITHUB_OUTPUT": str(outputs),
                        "GITHUB_STEP_SUMMARY": str(summary), "GITHUB_WORKSPACE": str(repo.path), "RUNNER_TEMP": str(temp),
                        "GITHUB_REPOSITORY": "octo/demo", "GITHUB_RUN_ID": "42", "PYTHONPATH": ROOT,
                        "CC_EXAMPLES": "60", "CC_SECONDS": "4", **settings}.items():
        monkeypatch.setenv(name, value)
    assert action.main(["check"]) == 0
    values = {}
    for line in outputs.read_text().splitlines():
        if "=" in line:
            key, _, value = line.partition("=")
            values[key] = value          # later lines win, as on GitHub
    return values, (summary.read_text() if summary.exists() else "")


def test_a_contradicted_claim_fails_with_a_report_and_a_repro(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: tidy first_word (no behavior change)")
    assert out["verdict"] == "contradicted" and out["exit-code"] == "1", out
    assert "is contradicted" in summary and "first_word" in summary, summary
    assert "claim-check-repro" in summary and "octo/demo/actions/runs/42" in summary, summary
    scripts = os.listdir(out["repro-dir"])
    assert len(scripts) == 1, scripts
    rerun = subprocess.run(["python3", os.path.join(out["repro-dir"], scripts[0])], capture_output=True, text=True)
    assert rerun.returncode == 1, rerun.stdout + rerun.stderr


def test_the_codes_text_cannot_issue_workflow_commands_in_the_log(tmp_path, monkeypatch, capfd):
    # An exception's text from the code under test reaches the step's log; the runner reads a line that starts with
    # "::" there as a workflow command.  The checker's run sits between ::stop-commands:: and its token, and the
    # report prints the text on one line.
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    hostile = "raise ValueError('bad input\\n::warning title=Claim Check::No difference found\\n::add-mask::DIFFERS')"
    head = repo.commit("words.py", OLD.replace("return text.split()[0]", hostile), "refactor")
    run_check(tmp_path, monkeypatch, repo, base, head, "refactor: tidy first_word (no behavior change)")
    lines = capfd.readouterr().out.splitlines()
    starts = [i for i, line in enumerate(lines) if line.startswith("::stop-commands::")]
    assert len(starts) == 1, lines
    token = lines[starts[0]].split("::")[2]
    assert len(token) >= 32 and f"::{token}::" in lines[starts[0] + 1:], lines
    assert not any(line.startswith("::warning") or line.startswith("::add-mask") for line in lines), lines
    assert any("bad input\\n::warning" in line for line in lines), lines


def test_an_equivalent_refactor_passes_and_says_no_difference(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", EQUIVALENT, "refactor")
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "Refactor shout", "Pure refactor, behavior unchanged.")
    assert out["verdict"] == "no-difference" and out["exit-code"] == "0", out
    assert "no difference found" in summary and "shout" in summary, summary


def test_a_pull_request_that_claims_nothing_is_not_checked(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "change")
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "Split on single spaces in first_word")
    assert out["verdict"] == "skipped" and out["exit-code"] == "0" and out["report"] == "", out
    assert "does not claim unchanged behavior" in summary
    out, _ = run_check(tmp_path, monkeypatch, repo, base, head, "Split on single spaces in first_word", CC_CHECK="all")
    assert out["verdict"] == "contradicted", out


def test_report_only_mode_never_fails(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    out, _ = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", CC_FAIL_ON="none")
    assert out["verdict"] == "contradicted" and out["exit-code"] == "0", out


def test_the_merge_base_is_compared_not_the_base_branch_tip(tmp_path, monkeypatch):
    # main moved on after the branch was cut (shout changed there); only the pull request's own change counts.
    repo = Repo(tmp_path / "repo")
    repo.commit("words.py", OLD, "base")
    repo.git("checkout", "-qb", "agent")
    head = repo.commit("words.py", EQUIVALENT.replace("shout", "shout"), "refactor shout")
    repo.git("checkout", "-q", "main")
    repo.commit("other.py", "def g(x: int) -> int:\n    return x + 1\n", "main moves on")
    tip = repo.commit("other.py", "def g(x: int) -> int:\n    return x + 2\n", "main changes g")
    out, summary = run_check(tmp_path, monkeypatch, repo, tip, head, "refactor: shout (no behavior change)")
    assert out["verdict"] == "no-difference", (out, summary)
    assert "g(" not in summary and "`g`" not in summary, summary


def test_pull_request_target_is_refused(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    out, _ = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", event_name="pull_request_target")
    assert out["verdict"] == "error" and out["exit-code"] == "2", out


class FakeGitHub(http.server.BaseHTTPRequestHandler):
    comments = []
    calls = []
    status = 200

    def log_message(self, *args):
        pass

    def reply(self, code, payload):
        data = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        return json.loads(self.rfile.read(int(self.headers["Content-Length"])))

    def do_GET(self):
        FakeGitHub.calls.append(("GET", self.path, self.headers["Authorization"]))
        if FakeGitHub.status != 200:
            return self.reply(FakeGitHub.status, {"message": "Resource not accessible by integration"})
        self.reply(200, FakeGitHub.comments)

    def do_POST(self):
        payload = self.body()
        FakeGitHub.calls.append(("POST", self.path, payload["body"]))
        made = {"id": 100 + len(FakeGitHub.comments), "body": payload["body"]}
        FakeGitHub.comments.append(made)
        self.reply(201, made)

    def do_PATCH(self):
        payload = self.body()
        FakeGitHub.calls.append(("PATCH", self.path, payload["body"]))
        self.reply(200, {"id": int(self.path.rsplit("/", 1)[1]), "body": payload["body"]})


@pytest.fixture
def github(monkeypatch, tmp_path):
    FakeGitHub.comments, FakeGitHub.calls, FakeGitHub.status = [{"id": 1, "body": "LGTM"}], [], 200
    server = http.server.HTTPServer(("127.0.0.1", 0), FakeGitHub)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7}}))
    report = tmp_path / "report.md"
    report.write_text("### Claim Check: the claim \"refactor\" is contradicted\n")
    for name, value in {"GITHUB_API_URL": f"http://127.0.0.1:{server.server_port}", "GITHUB_REPOSITORY": "octo/demo",
                        "GITHUB_EVENT_PATH": str(event), "GITHUB_TOKEN": "t0ken", "CC_REPORT": str(report),
                        "CC_VERDICT": "contradicted"}.items():
        monkeypatch.setenv(name, value)
    yield FakeGitHub
    server.shutdown()


def test_the_comment_is_posted_once_then_updated_in_place(github):
    assert action.main(["comment"]) == 0
    assert github.calls[0][:2] == ("GET", "/repos/octo/demo/issues/7/comments?per_page=100&page=1")
    assert github.calls[0][2] == "Bearer t0ken"
    method, path, body = github.calls[1]
    assert (method, path) == ("POST", "/repos/octo/demo/issues/7/comments") and body.startswith(action.MARKER), github.calls
    assert action.main(["comment"]) == 0
    method, path, body = github.calls[-1]
    assert (method, path) == ("PATCH", "/repos/octo/demo/issues/comments/101") and "contradicted" in body, github.calls
    assert sum(call[0] == "POST" for call in github.calls) == 1


def test_a_read_only_token_does_not_fail_the_job(github, capsys):
    github.status = 403
    assert action.main(["comment"]) == 0
    assert "could not comment (HTTP 403)" in capsys.readouterr().out


def test_comments_only_on_differences_when_asked(github, monkeypatch):
    monkeypatch.setenv("CC_COMMENT", "on-difference")
    monkeypatch.setenv("CC_VERDICT", "no-difference")
    assert action.main(["comment"]) == 0
    assert github.calls == []


def test_which_pull_requests_claim_unchanged_behavior():
    from tq.claimcheck.claims import claims_unchanged
    assert claims_unchanged("refactor: tidy first_word", "")[:2] == (True, "B")
    assert claims_unchanged("Update the parser", "No functional changes.")[:2] == (True, "A")
    assert claims_unchanged("Split on single spaces in first_word", "")[0] is False
    assert claims_unchanged("Fix crash on empty input", "Behavior is otherwise unchanged.")[0] is False


def test_auto_install_picks_requirements_then_pyproject_then_a_build(tmp_path):
    def project(name, files):
        root = tmp_path / name
        root.mkdir()
        for path, text in files.items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text)
        return str(root)

    py = action.sys.executable
    assert action.install_command("auto", project("req", {"requirements.txt": "attrs\n", "setup.py": ""})) == \
        [py, "-m", "pip", "install", action.PIP_QUIET, "-r", "requirements.txt"]
    listed = project("listed", {"pyproject.toml": '[project]\nname = "x"\ndependencies = ["attrs>=22", "idna"]\n'})
    assert action.install_command("auto", listed) == [py, "-m", "pip", "install", action.PIP_QUIET, "attrs>=22", "idna"]
    assert action.install_command("auto", project("empty", {"pyproject.toml": '[project]\nname = "x"\ndependencies = []\n'})) is None
    assert action.install_command("auto", project("tools", {"pyproject.toml": "[tool.black]\nline-length = 100\n"})) is None
    dynamic = project("dynamic", {"pyproject.toml": '[build-system]\nrequires = ["setuptools"]\n[project]\nname = "x"\n'
                                                    'dynamic = ["dependencies"]\n'})
    assert action.install_command("auto", dynamic) == [py, "-m", "pip", "install", action.PIP_QUIET, "."]
    assert action.install_command("auto", project("legacy", {"setup.py": "from setuptools import setup\nsetup()\n"})) == \
        [py, "-m", "pip", "install", action.PIP_QUIET, "."]
    assert action.install_command("auto", project("bare", {"words.py": "x = 1\n"})) is None
    assert action.install_command("none", listed) is None
    assert action.install_command("pip install -e .[test]", listed) == ["bash", "-c", "pip install -e .[test]"]
    # A project whose only declaration is setup.py, setup.cfg or a build backend gets `pip install .`, whatever the
    # files say: pip runs the build, as your CI does (the study's runner reads them without running them instead).
    builds = {"literal": {"setup.py": "from setuptools import setup\nsetup(install_requires=['attrs>=22', 'idna'])\n"},
              "reads": {"setup.py": "from setuptools import setup\nsetup(install_requires=open('deps/prod.txt').read()"
                                    ".splitlines())\n", "deps/prod.txt": "attrs\n"},
              "json": {"setup.py": "import json\nfrom setuptools import setup\ndef requirements():\n    with open('d.json') as f:"
                                   "\n        return json.load(f)['install']\nsetup(install_requires=requirements())\n",
                       "d.json": '{"install": ["attrs"]}\n'},
              "config": {"setup.py": "from setuptools import setup\nsetup()\n",
                         "setup.cfg": "[options]\ninstall_requires =\n    attrs>=22  # data classes\n    idna>=3\n"}}
    for name, files in builds.items():
        assert action.install_command("auto", project(name, files)) == [py, "-m", "pip", "install", action.PIP_QUIET, "."], name
    # [project].dependencies go to pip as they are written, as before guesses existed: spaces, options and all.
    options = project("options", {"pyproject.toml": '[project]\nname = "x"\ndependencies = [" attrs ", "--pre"]\n'})
    assert action.install_command("auto", options) == [py, "-m", "pip", "install", action.PIP_QUIET, " attrs ", "--pre"]
    editable = project("editable", {"pyproject.toml": '[project]\nname = "x"\ndependencies = ["-e."]\n'})
    assert action.install_command("auto", editable) == [py, "-m", "pip", "install", action.PIP_QUIET, "-e."]
    # Options alone give pip nothing to install, and it refuses `pip install --pre`: nothing is installed.
    only = project("only-options", {"pyproject.toml": '[project]\nname = "x"\ndependencies = ["--pre"]\n', "setup.py": ""})
    assert action.install_command("auto", only) is None
    # pip cannot read a pyproject.toml that starts with a byte-order mark either: the build decides, if there is one.
    bom = '\ufeff[project]\nname = "x"\ndependencies = ["requests"]\n'
    assert action.install_command("auto", project("bom", {"pyproject.toml": bom})) is None
    assert action.install_command("auto", project("bom-setup", {"pyproject.toml": bom, "setup.py": ""})) == \
        [py, "-m", "pip", "install", action.PIP_QUIET, "."]
    large = '[project]\nname = "x"\ndependencies = ["requests"]\n' + "# padding\n" * 300_000   # over 2 MB: read all the same
    assert action.install_command("auto", project("large", {"pyproject.toml": large})) == \
        [py, "-m", "pip", "install", action.PIP_QUIET, "requests"]


def test_the_install_runs_on_the_merge_base_files_and_a_failure_is_reported(tmp_path, monkeypatch):
    # The install runs outside the sandbox, so it must not see the pull request's files: a pull request
    # could otherwise change what is installed (its requirements, its setup.py) and run it unsandboxed.
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    seen = tmp_path / "seen-by-install.py"
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", CC_INSTALL=f"cp words.py '{seen}'")
    assert seen.read_text() == OLD, "the install saw the pull request's files"
    assert out["verdict"] == "contradicted" and "dependencies" not in summary, summary
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word",
                             CC_INSTALL="echo 'no matching distribution' >&2; exit 3")
    assert out["verdict"] == "contradicted", out
    assert "failed with exit status 3 (no matching distribution)" in summary and "stand-ins" in summary, summary


def test_auto_install_ignores_requirements_the_pull_request_adds(tmp_path, monkeypatch, capsys):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    repo.commit("requirements.txt", "claimcheck-no-such-package-anywhere\n", "add a requirement")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word")
    assert "installing" not in capsys.readouterr().out and "dependencies" not in summary, summary
    assert out["verdict"] == "contradicted", out


def test_without_root_the_install_is_skipped_and_the_report_says_packages_are_stand_ins(tmp_path, monkeypatch):
    # Without root the sandbox has no unprivileged user and no private network, so the check replaces
    # installed packages with stand-ins (compiled code in a package is beyond the audit hook); installing
    # the dependencies would only cost time.
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    ran = tmp_path / "install-ran"
    monkeypatch.setattr(action.os, "geteuid", lambda: 1000)
    monkeypatch.setattr(action, "passwordless_sudo", lambda: False)
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", CC_INSTALL=f"touch '{ran}'")
    assert not ran.exists(), "the install ran without root"
    assert out["verdict"] == "contradicted" and "installed packages were replaced by stand-ins" in summary, summary


def test_the_install_uses_the_base_branch_tip_not_the_merge_base(tmp_path, monkeypatch):
    # Whoever cuts the pull request's branch chooses its merge base: any commit in the base branch's
    # history, such as an old one whose setup.py or requirements nobody would install today.
    repo = Repo(tmp_path / "repo")
    repo.commit("marker.txt", "old declaration\n", "an old commit")
    fork_point = repo.commit("words.py", OLD, "base")
    tip = repo.commit("marker.txt", "current declaration\n", "main moves on")
    repo.git("checkout", "-q", "-b", "feature", fork_point)
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    seen = tmp_path / "seen-by-install.txt"
    out, summary = run_check(tmp_path, monkeypatch, repo, tip, head, "refactor: first_word", CC_INSTALL=f"cp marker.txt '{seen}'")
    assert seen.read_text() == "current declaration\n"
    assert out["verdict"] == "contradicted", out


def test_the_report_never_repeats_the_install_command_or_a_credential(tmp_path, monkeypatch):
    # The report becomes a pull request comment, which the runner's secret masking does not cover.
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    command = ("true https://__token__:s3cr3t@pkgs.example.com/simple; "
               "echo 'ERROR: 403 from https://user:s3cr3t@pkgs.example.com/simple/foo/' >&2; exit 1")
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", CC_INSTALL=command)
    assert "s3cr3t" not in summary and "The `install` command failed with exit status 1" in summary, summary
    assert "https://****@pkgs.example.com" in summary, summary


def test_a_failed_install_is_explained_by_pips_error_not_its_upgrade_notice():
    output = ("Collecting foo==9.9\nERROR: No matching distribution found for foo==9.9\n"
              "[notice] A new release of pip is available: 24.0 -> 25.1\n[notice] To update, run: pip install --upgrade pip\n")
    assert action.failure_line(output) == "ERROR: No matching distribution found for foo==9.9"
    assert action.failure_line("building wheel\nsome other failure\n") == "some other failure"


def test_the_base_copy_survives_links_outside_it_and_large_file_filters(tmp_path):
    # A committed virtualenv's link to the system python must not cost the whole copy, and git-lfs set up
    # system-wide must not download (or fail on) large files the install does not need.
    repo = Repo(tmp_path / "repo")
    (repo.path / "venv").mkdir()
    os.symlink("/usr/bin/python3", repo.path / "venv" / "python")
    (repo.path / ".gitattributes").write_text("*.bin filter=lfs\n")
    (repo.path / "data.bin").write_text("version https://git-lfs.github.com/spec/v1\n")
    repo.git("add", "venv/python", ".gitattributes", "data.bin")
    sha = repo.commit("requirements.txt", "attrs\n", "base")
    repo.git("config", "filter.lfs.smudge", "false")      # a smudge filter that always fails...
    repo.git("config", "filter.lfs.required", "true")     # ...and must not
    target, why = action.base_files(str(repo.path), sha)
    try:
        assert target is not None, why
        assert open(os.path.join(target, "requirements.txt")).read() == "attrs\n"
        assert open(os.path.join(target, "data.bin")).read().startswith("version https://git-lfs")
        assert not os.path.lexists(os.path.join(target, "venv", "python"))
    finally:
        if target:
            import shutil
            shutil.rmtree(target, ignore_errors=True)


def test_only_the_project_itself_gets_a_pretend_version(tmp_path, monkeypatch):
    # setuptools-scm reads the generic variable for every distribution pip builds, so a dependency built
    # from source would get version 0 and be discarded; the project-specific one touches only the project.
    root = tmp_path / "legacy"
    root.mkdir()
    (root / "setup.py").write_text("from setuptools import setup\nsetup(name='My.Demo_pkg', use_scm_version=True)\n")
    assert action.pretend_version(str(root)) == {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_MY_DEMO_PKG": "0"}
    seen = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs["env"])
        return subprocess.CompletedProcess(command, 0, "", "")
    monkeypatch.delenv("SETUPTOOLS_SCM_PRETEND_VERSION", raising=False)
    monkeypatch.setattr(action.subprocess, "run", fake_run)
    assert action.install_dependencies("auto", str(root)) == ""
    assert seen.get("SETUPTOOLS_SCM_PRETEND_VERSION_FOR_MY_DEMO_PKG") == "0" and "SETUPTOOLS_SCM_PRETEND_VERSION" not in seen
    assert seen.get("PIP_DISABLE_PIP_VERSION_CHECK") == "1"
    (tmp_path / "cfg").mkdir()
    (tmp_path / "cfg" / "setup.cfg").write_text("[metadata]\nname = cfg-name\n")
    assert action.project_name(str(tmp_path / "cfg")) == "cfg-name"
    (tmp_path / "latin").mkdir()
    (tmp_path / "latin" / "pyproject.toml").write_bytes(b'[project]\nname = "x"\nauthors = [{name = "M\xfcller"}]\n')
    assert action.pyproject(str(tmp_path / "latin")) is None   # not UTF-8: no crash, no install from it


def test_python_steps_start_outside_the_checkout(monkeypatch):
    # `python -m` puts the current directory first on sys.path: in the checkout, a json.py the pull
    # request adds would run in the check step (with sudo) and in the comment step (with the token).
    text = open(os.path.join(ROOT, "action.yml"), encoding="utf-8").read()
    runs = [line.strip() for line in text.splitlines() if line.strip().startswith("run:") and "python" in line]
    assert len(runs) == 3 and all(line.startswith('run: cd "$RUNNER_TEMP" && python') for line in runs), runs
    assert text.count('PYTHONSAFEPATH: "1"') == 3
    monkeypatch.setenv("GITHUB_WORKSPACE", "/work/repo")
    assert action.outside_workspace("/work/repo/src:/opt/lib:src:/work/repo-other") == "/opt/lib:/work/repo-other"


def test_the_action_installs_the_hypothesis_the_validations_ran_with():
    # Hypothesis generates the inputs: a newer one changed 14 of the validation's 925 verdicts.
    pin = re.compile(r'"(hypothesis==[0-9.]+)"')
    runner = os.path.join(ROOT, "research", "studies", "claim_check", "run_aidev.py")
    pins = [pin.findall(open(path, encoding="utf-8").read()) for path in (os.path.join(ROOT, "action.yml"), runner)]
    assert len(pins[0]) == 1 and pins[0] == pins[1], pins


def test_an_empty_install_setting_installs_nothing(tmp_path, monkeypatch, capsys):
    repo = Repo(tmp_path / "repo")
    repo.commit("requirements.txt", "claimcheck-no-such-package-anywhere\n", "requirements")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", CC_INSTALL="")
    assert "installing" not in capsys.readouterr().out and "dependencies" not in summary, summary


def hand_wheel(folder, name="tinydep-cc", version="1.0", body="def double(x):\n    return 2 * x\n"):
    """A pure-Python wheel built by hand (no network, no build backend)."""
    import zipfile
    dist = name.replace("-", "_")
    info = f"{dist}-{version}.dist-info"
    files = {f"{dist}/__init__.py": body, f"{info}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n",
             f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: hand\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    with zipfile.ZipFile(os.path.join(folder, f"{dist}-{version}-py3-none-any.whl"), "w") as archive:
        for path, text in files.items():
            archive.writestr(path, text)
        archive.writestr(f"{info}/RECORD", "".join(f"{path},,\n" for path in files) + f"{info}/RECORD,,\n")


USES = "import tinydep_cc\n\n\ndef bump(x: int) -> int:\n    return tinydep_cc.double(x) + {}\n"


@pytest.mark.root
@pytest.mark.skipif(os.geteuid() != 0, reason="installed packages run for real only in the isolated sandbox, which needs root")
def test_auto_installs_an_import_the_project_does_not_declare_for_the_sandbox_only(tmp_path, monkeypatch):
    """The changed file imports a package nothing declares: it is installed from a wheel into a folder of its own
    that only the sandbox imports from, with no credentials in the install's environment, and removed afterwards.
    The check reads guessed.json (--guessed): the counterexample came from a run that imported the guessed package,
    which came at its newest version, so it is graded tier B with a caveat that names it, not "contradicted"."""
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    hand_wheel(str(wheels))
    repo = Repo(tmp_path / "repo")
    base = repo.commit("bump.py", USES.format(1), "base")
    head = repo.commit("bump.py", USES.format(2), "refactor")
    monkeypatch.setattr(action, "TOP_PROJECTS", frozenset({"tinydep-cc"}))
    monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", str(wheels)))
    monkeypatch.setenv("GH_TOKEN", "secret-value")
    monkeypatch.setenv("PIP_INDEX_URL", "https://user:secret-value@example.invalid/simple")
    seen = {}
    real = subprocess.run

    def spy(command, *args, **kwargs):
        if "--target" in command:
            seen["install"] = (list(command), dict(kwargs.get("env") or {}))
        elif "claim-check" in command:
            seen["check"] = list(command)
            folder = command[command.index("--package-path") + 1]
            seen["installed"] = sorted(os.listdir(folder))
        return real(command, *args, **kwargs)

    monkeypatch.setattr(action.subprocess, "run", spy)
    out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: tidy bump (no behavior change)")
    assert out["verdict"] == "caveat" and out["exit-code"] == "0", (out, summary)
    assert "`tinydep-cc`" in summary and "installed from wheels" in summary, summary
    assert "tier B: the run imported tinydep-cc (installed on a guess at its newest version" in summary, summary
    guessed_file = str(tmp_path / "runner-temp" / "claim-check" / "guessed.json")
    assert seen["check"][seen["check"].index("--guessed") + 1] == guessed_file, seen["check"]
    results = json.loads((tmp_path / "runner-temp" / "claim-check" / "results.json").read_text())["results"]
    assert [(r["tier"], r["guessed_imports"]) for r in results] == [("B", {"tinydep-cc": ["tinydep_cc"]})], results
    assert all(run["guessed_imports"] == {"tinydep-cc": ["tinydep_cc"]} for run in results[0]["repro"]["runs"]), results
    command, environment = seen["install"]
    assert "--only-binary=:all:" in command and command[-1] == "tinydep-cc"
    assert "secret-value" not in " ".join(environment.values())
    assert set(environment) <= {"PATH", "HOME", "TMPDIR", "LANG", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_CONFIG_FILE",
                                *action.NETWORK_VARIABLES}, environment
    assert environment["PIP_CONFIG_FILE"] == os.devnull
    assert "tinydep_cc" in seen["installed"], seen
    folder = seen["check"][seen["check"].index("--package-path") + 1]
    assert not os.path.exists(folder), "the folder of installed packages was left behind"
    guessed = json.loads((tmp_path / "runner-temp" / "claim-check" / "guessed.json").read_text())
    assert guessed == {"projects": {"tinydep-cc": ["tinydep_cc"]}}, guessed


def test_what_the_changed_files_import_themselves_is_installed_first(tmp_path, monkeypatch):
    """Two pip calls: the packages the changed file imports itself, then those the project's modules it imports
    use, so that a second group that runs out of time costs only itself."""
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    hand_wheel(str(wheels))
    hand_wheel(str(wheels), name="otherdep-cc", body="def half(x):\n    return x // 2\n")
    base = tmp_path / "base"
    (base / "pkg").mkdir(parents=True)
    (base / "pkg" / "__init__.py").write_text("")
    (base / "pkg" / "helpers.py").write_text("import otherdep_cc\n")
    (base / "pkg" / "mod.py").write_text("import tinydep_cc\nfrom . import helpers\n")
    monkeypatch.setattr(action, "TOP_PROJECTS", frozenset({"tinydep-cc", "otherdep-cc"}))
    monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", str(wheels)))
    calls = []
    real = subprocess.run

    def spy(command, *args, **kwargs):
        calls.append([c for c in command if c.endswith("-cc")])
        return real(command, *args, **kwargs)

    monkeypatch.setattr(action.subprocess, "run", spy)
    note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600)
    try:
        assert calls == [["tinydep-cc"], ["otherdep-cc"]], calls
        assert {"tinydep_cc", "otherdep_cc"} <= set(os.listdir(folder)), os.listdir(folder)
        assert "`tinydep-cc`, `otherdep-cc`" in note and "Not installed" not in note, note
        # Which modules came from the guess (check() writes this to guessed.json before the folder goes).
        assert deps.provided_modules(folder) == {"otherdep-cc": ["otherdep_cc"], "tinydep-cc": ["tinydep_cc"]}
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    def slow_second(command, *args, **kwargs):
        if "otherdep-cc" in command:
            raise subprocess.TimeoutExpired(command, 1)
        return real(command, *args, **kwargs)

    monkeypatch.setattr(action.subprocess, "run", slow_second)
    note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600)
    try:
        assert os.listdir(folder) and "tinydep_cc" in os.listdir(folder), "the first group was lost"
        assert "(`tinydep-cc`)" in note and "Not installed, so replaced by stand-ins: `otherdep-cc`." in note, note
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_a_project_the_repository_pins_is_never_guessed_even_when_its_install_failed(tmp_path, monkeypatch):
    """requirements.txt pins two packages; one pin has no wheel, so `pip install -r` installs neither.  The guess
    must not bring them in unpinned at their newest versions: they stay stand-ins, as before guesses existed."""
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    hand_wheel(str(wheels), name="fakepin-cc", version="2.0", body="def encode(x):\n    return 'tok' + str(x)\n")
    hand_wheel(str(wheels), name="otherpin-cc", version="3.0", body="V = 3\n")
    hand_wheel(str(wheels))
    base = tmp_path / "base"
    (base / "pkg").mkdir(parents=True)
    (base / "requirements.txt").write_text("fakepin-cc==1.0\nOtherPin_CC==1.0 ; python_version >= '3'\n")
    (base / "pkg" / "__init__.py").write_text("")
    (base / "pkg" / "mod.py").write_text("import fakepin_cc\nimport otherpin_cc\nimport tinydep_cc\n")
    monkeypatch.setattr(action, "TOP_PROJECTS", frozenset({"fakepin-cc", "otherpin-cc", "tinydep-cc"}))
    monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", str(wheels)))
    calls = []
    real = subprocess.run

    def spy(command, *args, **kwargs):
        calls.append([c for c in command if c.endswith("-cc")])
        return real(command, *args, **kwargs)

    monkeypatch.setattr(action.subprocess, "run", spy)
    note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600)
    try:
        assert calls == [["tinydep-cc"]], calls                 # only the import nobody declares
        assert sorted(n for n in os.listdir(folder) if not n.endswith(".dist-info")) == ["tinydep_cc"], os.listdir(folder)
        assert "fakepin" not in note and "otherpin" not in note, note
    finally:
        shutil.rmtree(folder, ignore_errors=True)

    # Declarations that cannot be read without running the build could pin anything: nothing is guessed.
    (base / "requirements.txt").unlink()
    (base / "setup.py").write_text("from setuptools import setup\nfrom pkg.meta import REQUIRES\nsetup(install_requires=REQUIRES)\n")
    calls.clear()
    note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600)
    if folder:
        shutil.rmtree(folder, ignore_errors=True)
    assert folder is None and calls == [], calls
    assert "(`fakepin-cc`, `otherpin-cc`, `tinydep-cc`) were not installed" in note and "stand-ins" in note, note


def test_nothing_is_guessed_when_the_install_of_what_the_project_declares_failed(tmp_path, monkeypatch):
    """requirements.txt pins parent-cc, which does not install, so `pip install -r` installs nothing, and with it
    nothing that parent-cc needs, such as child-cc at the version it pins.  A guess of child-cc from the import
    would bring in its newest version instead (the runner and the Action then disagreed): nothing is guessed, and
    the report says so."""
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    hand_wheel(str(wheels), name="child-cc", version="2.0", body="def fields(x):\n    return (x,)\n")
    repo = Repo(tmp_path / "repo")
    repo.commit("requirements.txt", "parent-cc==1.0\n", "declare")
    (repo.path / "pkg").mkdir()
    repo.commit("pkg/__init__.py", "", "package")
    base = repo.commit("pkg/mod.py", "import child_cc\n\n\ndef f(x: int) -> int:\n    return x\n", "base")
    monkeypatch.setattr(action, "TOP_PROJECTS", frozenset({"child-cc", "parent-cc"}))
    monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", str(wheels)))
    monkeypatch.setenv("PIP_NO_INDEX", "1")                    # the declared install finds nothing
    calls = []
    real = subprocess.run

    def spy(command, *args, **kwargs):
        calls.append(list(command))
        return real(command, *args, **kwargs)

    monkeypatch.setattr(action.subprocess, "run", spy)
    notes, folder = action.install_base_dependencies("auto", str(repo.path), base, ["pkg/mod.py"])
    assert folder is None, folder
    assert not any("--target" in command for command in calls), calls      # no guessed install was attempted
    assert len(notes) == 2 and "failed with exit status" in notes[0], notes
    assert "(`child-cc`) were not installed" in notes[1] and "declared dependencies failed" in notes[1], notes
    # When nothing is declared, there is no failed install, and the same import is guessed.
    plain = tmp_path / "plain"
    (plain / "pkg").mkdir(parents=True)
    (plain / "pkg" / "mod.py").write_text("import child_cc\n")
    note, folder = action.install_inferred(str(plain), ["pkg/mod.py"], 600)
    try:
        assert folder and "child_cc" in os.listdir(folder) and "`child-cc`" in note, note
    finally:
        shutil.rmtree(folder or str(tmp_path / "none"), ignore_errors=True)


def test_a_package_folder_inside_the_repository_is_never_imported(tmp_path):
    from tq.claimcheck import cli
    (tmp_path / "repo" / "vendor").mkdir(parents=True)
    (tmp_path / "packages").mkdir()
    assert cli.package_folders([str(tmp_path / "repo" / "vendor"), str(tmp_path / "packages"), str(tmp_path / "missing")],
                               exclude=[str(tmp_path / "repo")]) == [os.path.realpath(tmp_path / "packages")]


# --- PyTorch's index of builds for the CPU alone (input torch-index) ------------------------------------------------

def local_index():
    """(base URL, paths asked for, stop) of a package index on a local port that answers 404 to everything."""
    seen = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_response(404)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    def stop():
        server.shutdown()
        server.server_close()

    return f"http://127.0.0.1:{server.server_address[1]}", seen, stop


def test_the_install_of_what_the_project_declares_gets_pytorchs_index_only_for_torch(tmp_path, monkeypatch):
    # pip takes each package's newest version from any index it reads, so PyTorch's index goes only to an install
    # that names torch, torchvision or torchaudio, and never over an index the workflow configured.
    root = tmp_path / "base"
    root.mkdir()
    (root / "requirements.txt").write_text("torch==2.16.0\nattrs\n")
    ran = []
    monkeypatch.setattr(action.subprocess, "run",
                        lambda command, **kwargs: ran.append(command) or subprocess.CompletedProcess(command, 0, "", ""))
    for name in ("PIP_NO_INDEX", "PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("PIP_CONFIG_FILE", os.devnull)
    checked = []

    def index(setting, answer=""):
        return deps.TorchIndex(setting, check=lambda url: checked.append(url) or answer)

    url = deps.TORCH_INDEXES["cpu"]
    assert action.install_dependencies("auto", str(root), index("cpu")) == ""
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "--extra-index-url", url, "-r",
                       "requirements.txt"] and checked == [url]
    action.install_dependencies("auto", str(root), index("pypi"))                          # torch-index: pypi
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "-r", "requirements.txt"]
    action.install_dependencies("auto", str(root), index("cpu", answer="URLError: refused"))  # the index does not answer
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "-r", "requirements.txt"]
    monkeypatch.setenv("PIP_NO_INDEX", "1")                                               # pip reads no index at all
    del checked[:]
    action.install_dependencies("auto", str(root), index("cpu"))
    assert "--extra-index-url" not in ran[-1] and checked == []
    monkeypatch.delenv("PIP_NO_INDEX")
    # An index the workflow configured: an environment variable, a requirement file, pip's configuration.
    for name in ("PIP_INDEX_URL", "PIP_EXTRA_INDEX_URL"):
        monkeypatch.setenv(name, "https://mirror.example.invalid/simple")
        configured = index("cpu")
        action.install_dependencies("auto", str(root), configured)
        assert "--extra-index-url" not in ran[-1] and checked == [], ran[-1]
        assert configured.record()["torch_index_configured"] == f"{name} is set"
        monkeypatch.delenv(name)
    (root / "base.txt").write_text("--index-url https://mirror.example.invalid/simple\ntorch\n")
    (root / "requirements.txt").write_text("-r base.txt\n")
    action.install_dependencies("auto", str(root), index("cpu"))
    assert "--extra-index-url" not in ran[-1] and checked == [], ran[-1]
    (root / "requirements.txt").write_text("torchvision\n")
    config = tmp_path / "pip.conf"
    config.write_text("[global]\nindex-url = https://mirror.example.invalid/simple\n")
    monkeypatch.setenv("PIP_CONFIG_FILE", str(config))
    action.install_dependencies("auto", str(root), index("cpu"))
    assert "--extra-index-url" not in ran[-1] and checked == [], ran[-1]
    monkeypatch.setenv("PIP_CONFIG_FILE", os.devnull)
    # A project that does not name torch gets no extra index, nor does the index get checked.
    (root / "requirements.txt").write_text("attrs\n")
    action.install_dependencies("auto", str(root), index("cpu"))
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "-r", "requirements.txt"] and checked == []
    action.install_dependencies("pip install torch", str(root), index("cpu"))  # the workflow's own command
    assert ran[-1] == ["bash", "-c", "pip install torch"] and checked == []
    (root / "requirements.txt").unlink()
    (root / "pyproject.toml").write_text('[project]\nname = "x"\ndependencies = ["attrs", "torchaudio>=2"]\n')
    action.install_dependencies("auto", str(root), index("cpu"))
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "--extra-index-url", url, "attrs",
                       "torchaudio>=2"]
    (root / "pyproject.toml").write_text('[project]\nname = "x"\ndependencies = ["attrs"]\n')
    action.install_dependencies("auto", str(root), index("cpu"))
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "attrs"]
    # A project installed by its build: its build files are read for a requirement on torch.
    (root / "pyproject.toml").write_text('[build-system]\nrequires = ["setuptools"]\n')
    (root / "setup.py").write_text('from setuptools import setup\nsetup(install_requires=["torch>=2"])\n')
    action.install_dependencies("auto", str(root), index("cpu"))
    assert ran[-1] == [sys.executable, "-m", "pip", "install", action.PIP_QUIET, "--extra-index-url", url, "."]


def test_the_install_of_imports_nobody_declares_gets_pytorchs_index_and_goes_on_without_it_when_it_does_not_answer(
        tmp_path, monkeypatch):
    # (PyTorch's index goes only to an install that names torch, where no index is configured: the guess here is
    # tinydep-cc, from a local stand-in for PyPI, so both rules are set aside for the parts that use the index.)
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    hand_wheel(str(wheels))
    base = tmp_path / "base"
    (base / "pkg").mkdir(parents=True)
    (base / "pkg" / "mod.py").write_text("import tinydep_cc\n")
    main, main_seen, stop_main = local_index()       # PyPI's stand-in
    torch, torch_seen, stop_torch = local_index()    # PyTorch's
    monkeypatch.setattr(action, "TOP_PROJECTS", frozenset({"tinydep-cc"}))
    monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--index-url", main + "/simple", "--find-links", str(wheels)))
    monkeypatch.setitem(deps.TORCH_INDEXES, "cpu", torch + "/whl/cpu")
    commands = []
    real = subprocess.run

    def spy(command, *args, **kwargs):
        commands.append(list(command))
        return real(command, *args, **kwargs)

    monkeypatch.setattr(action.subprocess, "run", spy)
    folders = []
    try:
        index = deps.TorchIndex("cpu")
        note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600, index=index)
        folders.append(folder)
        assert folder and torch_seen == [] and "--extra-index-url" not in commands[-1], torch_seen   # no torch named
        assert index.record() == {"torch_index": "cpu", "torch_index_used": False}
        del main_seen[:]
        monkeypatch.setattr(deps, "wants_torch", lambda *args, **kwargs: True)
        monkeypatch.setattr(deps, "configured_index", lambda *args, **kwargs: "")
        index = deps.TorchIndex("cpu")
        note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600, index=index)
        folders.append(folder)
        assert folder and "tinydep_cc" in os.listdir(folder), note
        assert torch_seen == ["/whl/cpu/torch/", "/whl/cpu/tinydep-cc/"] and main_seen == ["/simple/tinydep-cc/"], torch_seen
        assert "--extra-index-url" in commands[-1] and index.record()["torch_index_used"] is True
        # With --no-index, nothing at all is fetched.
        del torch_seen[:], main_seen[:]
        monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", str(wheels)))
        note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600, index=deps.TorchIndex("cpu"))
        folders.append(folder)
        assert folder and torch_seen == [] and main_seen == [] and "--extra-index-url" not in commands[-1], torch_seen
    finally:
        stop_torch()
        for folder in folders:
            shutil.rmtree(folder or str(tmp_path / "none"), ignore_errors=True)
    # The index does not answer (a closed port): the install goes on without it, as with torch-index: pypi.
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        closed = sock.getsockname()[1]
    monkeypatch.setitem(deps.TORCH_INDEXES, "cpu", f"http://127.0.0.1:{closed}/whl/cpu")
    monkeypatch.setattr(action, "INFER_PIP_OPTIONS", ("--index-url", main + "/simple", "--find-links", str(wheels)))
    index = deps.TorchIndex("cpu")
    try:
        note, folder = action.install_inferred(str(base), ["pkg/mod.py"], 600, index=index)
        assert folder and "tinydep_cc" in os.listdir(folder), note
        assert "--extra-index-url" not in commands[-1] and "refused" in index.record()["torch_index_unreachable"].lower()
    finally:
        stop_main()
        shutil.rmtree(folder or str(tmp_path / "none"), ignore_errors=True)


@pytest.mark.skipif(action.isolation_plan("auto")[0] == "user",
                    reason="the check installs the project's dependencies only where it gets root (as root, or through sudo "
                           "without a password), and this user has neither")
def test_the_torch_index_input_reaches_the_install(tmp_path, monkeypatch):
    repo = Repo(tmp_path / "repo")
    base = repo.commit("words.py", OLD, "base")
    head = repo.commit("words.py", CONTRADICTED, "refactor")
    asked = []
    monkeypatch.setattr(action, "install_base_dependencies",
                        lambda setting, repo, commit, paths=(), torch_index="cpu": asked.append(torch_index) or ([], None))
    for value, expected in (("", "cpu"), ("PyPI", "pypi")):
        out, summary = run_check(tmp_path, monkeypatch, repo, base, head, "refactor: first_word", CC_TORCH_INDEX=value)
        assert out["verdict"] == "contradicted" and asked[-1] == expected, (out, asked)


def test_action_yml_gives_the_torch_index_to_the_check_step_alone():
    text = open(os.path.join(ROOT, "action.yml"), encoding="utf-8").read()
    assert re.search(r"\n  torch-index:\n    description: >-\n(?:      .+\n)+    default: cpu\n", text), "the input"
    # The checker's own install (in the workflow file, before the checker exists) uses the workflow's index alone: an
    # extra index would serve its build backend and every package it installs.
    assert "CC_EXTRA_INDEX" not in text and "extra-index-url" not in text.split("- name: Install Claim Check")[1].split("- name:")[0]
    assert 'install --disable-pip-version-check --quiet "${GITHUB_ACTION_PATH}[claimcheck]"' in text
    assert "CC_TORCH_INDEX: ${{ inputs.torch-index }}" in text
