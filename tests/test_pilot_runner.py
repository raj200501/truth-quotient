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

# The runner starts an install once INSTALL_CAP + ROOM_MARGIN of disk is free, 12 GiB, and waits up to an hour for it.
# A test machine may never have that free, and the tests install a few megabytes at most, so they ask for this much.
SMALL_CAP = 2**29


def load_runner(path=RUNNER):
    spec = importlib.util.spec_from_file_location(os.path.basename(path)[:-3], path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if path == RUNNER:
        module.INSTALL_CAP, module.ROOM_MARGIN = SMALL_CAP, 0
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


def run(runner, parent, repo, base, head, setting, name=None):
    from tq.claimcheck.prsource import PullRequest
    name = name or setting
    copy = os.path.join(parent, f"clone-{name}")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = copy, base, head
    row = {"id": 1, "agent": "test", "merged": True, "owner_repo": "owner/repo", "number": 1, "html_url": "",
           "title": "refactor: no behavior change", "n_commits": 1, "modified_py": ["pkg/mod.py"]}
    work = os.path.join(parent, f"work-{name}")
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
    assert 0 < install["peak_bytes"] < runner.INSTALL_CAP, install      # the disk guard measured the install folder
    if os.getuid() == 0:
        assert install["user"] == f"uid {runner.INSTALL_UID}"
    [result] = record["functions"]
    assert result["qualname"] == "bump"
    assert result["status"] == "counterexample", result
    # The layers each sandboxed process had, as the record keeps them: the search's, the two repro runs' of the input
    # shown, and the two of the smallest input the search found, which a more ordinary one is shown in place of.
    from tq.claimcheck import sandbox
    counterexample = result["counterexample"]
    assert counterexample["call"] == "bump(2)" and counterexample["minimal_input"]["call"] == "bump(0)", counterexample
    [seen] = record["sandbox_layers"]
    assert seen["processes"] == 5 and seen["layers"] == result["layers"], record["sandbox_layers"]
    assert seen["layers"]["private_tmp"] == sandbox.isolation()["private_tmp"], seen


def test_with_stand_ins_only_nothing_is_claimed(fixture_pr):
    record = run(load_runner(), *fixture_pr, "none")
    assert record["install"]["status"] == "off"
    [result] = record["functions"]
    assert result["status"] != "counterexample", result
    # The machine's load at the start and end of the pull request and of each function: input counts depend on it.
    for kept in (record, result):
        assert sorted(kept["load_average"]) == ["end", "start"], kept
        assert all(len(value) == 3 and min(value) >= 0 for value in kept["load_average"].values()), kept
    # And the time of the function's sandboxed job and of loading its modules (bookkeeping only).
    assert 0 < result["load_seconds"] <= result["job_seconds"] <= result["seconds"], result


def test_two_pull_requests_run_at_a_time_unless_told_otherwise():
    runner = load_runner()
    assert runner.arguments(["ids.txt", "out.jsonl"]).workers == 2
    assert runner.arguments(["ids.txt", "out.jsonl", "--workers", "3"]).workers == 3


def test_the_frame_must_be_the_claim_frame(tmp_path):
    runner = load_runner()
    frame = runner.read_frame(os.path.join(os.path.dirname(RUNNER), "data", "claim_frame.jsonl"))
    assert frame and all(column in row for row in frame.values() for column in runner.FRAME_COLUMNS)
    # A raw table of pull requests (parquet, or JSON lines without the frame's columns) is refused with a reason.
    with pytest.raises(ValueError, match="not a claim frame: give the JSON lines file"):
        runner.read_frame(str(tmp_path / "pull_request.parquet"))
    raw = tmp_path / "raw.jsonl"
    raw.write_text(json.dumps({"id": 1, "number": 2, "title": "t", "agent": "a", "html_url": ""}) + "\n")
    with pytest.raises(ValueError, match="lacks merged, owner_repo, n_commits, modified_py"):
        runner.read_frame(str(raw))


def test_an_install_the_runner_failed_on_says_its_size_is_not_known(monkeypatch, fixture_pr):
    runner = load_runner()

    def broken(*args):
        raise RuntimeError("a defect of the runner's own")

    monkeypatch.setattr(runner, "_install", broken)
    record = run(runner, *fixture_pr, "auto")
    assert record["install"]["status"] == "error" and record["install"]["peak_bytes"] is None, record["install"]
    assert "a defect of the runner's own" in record["install"]["reason"], record["install"]


def test_the_runner_refuses_an_engine_its_records_could_not_name(tmp_path, monkeypatch):
    runner = load_runner()
    repo = tmp_path / "checkout"
    (repo / "tq" / "claimcheck").mkdir(parents=True)
    (repo / "tq" / "claimcheck" / "engine.py").write_text("x = 1\n")
    (repo / "other.txt").write_text("a\n")
    monkeypatch.setattr(runner, "ROOT", str(repo))
    monkeypatch.setattr(runner, "ENGINE_PATHS", ("tq/claimcheck",))
    # Not a git checkout (a copy made with git archive): no commit to name.
    assert runner.engine_version() == (None, None)
    assert "is not a git checkout" in runner.unversioned(None, None)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    git(str(repo), "add", "-A")
    git(str(repo), "commit", "-qm", "engine")
    commit, dirty = runner.engine_version()
    assert len(commit) == 40 and dirty is False and runner.unversioned(commit, dirty) is None
    # A change outside the engine's files does not count; a change to one, or a new file git does not track, does.
    (repo / "other.txt").write_text("b\n")
    assert runner.engine_version() == (commit, False)
    (repo / "tq" / "claimcheck" / "new_module.py").write_text("y = 2\n")
    assert runner.engine_version() == (commit, True)
    assert "differ from commit" in runner.unversioned(commit, True)
    # The command refuses before it does anything else, unless given --unversioned.
    ids, frame = tmp_path / "ids.txt", os.path.join(os.path.dirname(RUNNER), "data", "claim_frame.jsonl")
    ids.write_text("")
    monkeypatch.setattr(sys, "argv", ["run_aidev.py", str(ids), str(tmp_path / "out.jsonl"), "--frame", frame,
                                      "--work", str(tmp_path / "work"), "--install", "none"])
    with pytest.raises(SystemExit, match="refusing to run: the engine's files .* or pass --unversioned"):
        runner.main()
    assert not (tmp_path / "work").exists()


def test_the_install_gets_no_credentials(monkeypatch, fixture_pr):
    """The install runs third-party build code: its environment holds the proxy address, nothing secret."""
    runner = load_runner()
    seen = {}

    class Spy(subprocess.Popen):    # pip runs under the disk guard, which starts it with Popen
        def __init__(self, command, *args, **kwargs):
            if "pip" in command and "--target" in command:
                seen["env"] = kwargs.get("env")
            super().__init__(command, *args, **kwargs)

    monkeypatch.setenv("GH_TOKEN", "secret-value")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret-value")
    monkeypatch.setattr(runner.subprocess, "Popen", Spy)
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
    assert set(seen["env"]) <= {"PATH", "HOME", "LANG", "TMPDIR", "PIP_CONFIG_FILE", "PIP_CERT", "SSL_CERT_FILE",
                                "REQUESTS_CA_BUNDLE", *runner.PROXY_VARIABLES}
    # No pip configuration file is read (one could name another index), as in the Action's install of guesses.
    assert seen["env"]["PIP_CONFIG_FILE"] == os.devnull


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
        handle.write("raise SystemExit('setup.py must not run')\nfrom setuptools import setup\n"
                     "from pkg.meta import REQUIRES\nsetup(install_requires=REQUIRES)\n")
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
    start = ("import sys; sys.path.insert(0, sys.argv.pop(1)); import run_aidev as runner; "
             f"runner.INSTALL_CAP, runner.ROOM_MARGIN = {SMALL_CAP}, 0; runner.main()")     # its workers are forked: the same
    command = [sys.executable, "-c", start, os.path.dirname(RUNNER), paths["ids.txt"], paths["out.jsonl"],
               "--frame", paths["frame.jsonl"], "--work", paths["work"], "--workers", "3",
               "--unversioned"]   # the tests may run from a checkout with changes not committed yet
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
        assert record["made_with"]["workers"] == 3 and record["made_with"]["unversioned_allowed"] is True, record["made_with"]
        assert os.path.exists(os.path.join(parent, "repros", record["functions"][0]["repro"]["file"]))
    assert os.listdir(paths["work"]) == ["install.lock"]         # each pull request's own folder is gone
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
    # A load failure both versions' programs share (child.shared_load_reason) is its own reason, whatever the error's
    # message says ("construct" is another reason's key).
    shared = ("both versions fail when appconfig is loaded (line 11: RuntimeError: cannot construct the settings): only "
              "the new version's slice ran the failing statement, but the old version's code runs it too when m is imported")
    assert summary.reason({"reason": shared}) == "both versions fail when a module loads"


def test_the_summary_counts_distinct_counterexamples_next_to_functions():
    """One cause counts once: functions of one pull request whose counterexamples have the same call (the comment that
    names the function a module load was checked for left out) and the same outcomes are one distinct counterexample,
    at the strongest tier of the functions it stands for."""
    summary = load_runner(SUMMARIZE)
    fails = {"kind": "raise", "error": "ModuleNotFoundError", "message": "No module named 'x'"}

    def function(name, tier, call, new=fails):
        return {"status": "counterexample", "tier": tier, "qualname": name,
                "counterexample": {"call": call, "old": {"kind": "return", "value": "the module loads"}, "new": new}}

    records = [{"id": 1, "status": "done", "functions": [
                    function("f", "B", "import m  # the module of f"), function("g", "A", "import m  # the module of g"),
                    function("h", "B", "import m  # the module of h", new=dict(fails, message="No module named 'y'"))]},
               {"id": 2, "status": "done", "functions": [function("f", "B", "import m  # the module of f")]}]
    whole = summary.summarize([1, 2], {1: {"tier": "A"}, 2: {"tier": "A"}}, records)
    assert whole["counterexamples"] == {"functions": {"A": 1, "B": 3}, "distinct": {"A": 1, "B": 2}}


def test_the_summary_counts_the_reach_of_pull_requests_with_packages_installed_on_a_guess():
    # How much of the reach depends on guessing: the pull requests for which run_aidev.install installed a package
    # on a guess (record["install"]["inferred"]), their verdicts and their counterexamples, beside every other key,
    # none of which changes.
    summary = load_runner(SUMMARIZE)

    def function(status, tier=None):
        return {"status": status, "tier": tier, "counts": {"examples": 300}, "excluded": {}, "monitored": True,
                "coverage": {"<cc:old>/m.py": {"reached": 1, "changed": 1}, "<cc:new>/m.py": {"reached": 1, "changed": 1}}}

    def install(installs=(), not_installed=(), **more):
        guessed = sorted({project for step in installs for project in step} | set(not_installed))
        inferred = {"requirements": guessed, "installs": [{"requirements": list(step)} for step in installs],
                    "not_installed": list(not_installed), **more}
        return {"status": "installed", "inferred": inferred,
                "requirement_sources": {project: "inferred from imports" for project in guessed}}

    records = [
        {"id": 0, "status": "done", "install": install([["pyyaml"]]),
         "functions": [function("counterexample", "A"), function("no_difference")]},
        # Every guess failed: pip found no wheel, or the install's time ran out before its call.
        {"id": 1, "status": "done", "install": install([["torch"]], ["torch"]), "functions": [function("counterexample", "B")]},
        {"id": 2, "status": "done", "install": install((), ["numpy"], status="no_time_left"),
         "functions": [function("no_difference")]},
        {"id": 3, "status": "done", "install": install([["requests", "rich"]], ["rich"]),
         "functions": [function("counterexample", "B"), function("unknown")]},
        {"id": 4, "status": "done", "install": {"status": "installed"}, "functions": [function("counterexample", "B")]},
        {"id": 5, "status": "done", "install": install([["attrs"]]), "functions": [function("unknown")]},
        {"id": 6, "status": "unavailable"}]
    ids = [r["id"] for r in records]
    assert [summary.installed_on_a_guess(r) for r in records] == [["pyyaml"], [], [], ["requests"], [], ["attrs"], []]
    whole = summary.summarize(ids, {i: {"tier": "A"} for i in ids}, records)
    # These records predate "guessed_imports": whether the verdicts of pull requests with a package installed on a
    # guess (0 and 3) imported it is not known, so they are left out of the counts without such verdicts.
    assert whole["installed_on_a_guess"] == {
        "pull_requests": 3,
        "reach_a_verdict": {"count": 2, "of": 5, "share": 0.4},
        "counterexamples": {"A": {"count": 1, "of": 1, "share": 1.0}, "B": {"count": 1, "of": 3, "share": 0.3333}},
        "function_verdicts": {"total": 6, "imported_a_guess": 0, "not_known": 3},
        "kc1": {"as_written": {"count": 5, "of": 7, "share": 0.7143},
                "without_those_verdicts": {"count": 3, "of": 7, "share": 0.4286}},
        "counterexamples_by_tier": {"A": {"as_written": 1, "without_those_verdicts": 0},
                                    "B": {"as_written": 3, "without_those_verdicts": 2}}}
    assert whole["kc1"]["count"] == 5 and whole["kc1"]["of"] == 7
    unguessed = [dict(r, install={k: v for k, v in r["install"].items() if k != "inferred"}) if "install" in r else r
                 for r in records]
    without = summary.summarize(ids, {i: {"tier": "A"} for i in ids}, unguessed)
    assert without.pop("installed_on_a_guess")["pull_requests"] == 0
    whole.pop("installed_on_a_guess")
    assert whole == without   # every other key, KC1 among them, is as it was


def test_the_summary_counts_reach_and_counterexamples_without_verdicts_that_imported_a_guessed_package():
    # KC1 as written and again without every function verdict whose runs imported a package installed on a guess (the
    # result's "guessed_imports") or of which that is not known, and the counterexamples of each tier with and without
    # them.  KC1's decision stays the one computed as written.
    summary = load_runner(SUMMARIZE)

    def function(status, tier=None, **more):
        return {"status": status, "tier": tier, "counts": {"examples": 300}, "excluded": {}, "monitored": True,
                "coverage": {"<cc:old>/m.py": {"reached": 1, "changed": 1}, "<cc:new>/m.py": {"reached": 1, "changed": 1}},
                **more}

    guess = {"status": "installed", "inferred": {"requirements": ["polars"], "installs": [{"requirements": ["polars"]}],
                                                 "not_installed": [], "installed_modules": {"polars": ["polars"]}}}
    records = [
        # The counterexample's runs imported the guessed package (so it is tier B); the no-difference verdict's did not.
        {"id": 0, "status": "done", "install": guess,
         "functions": [function("counterexample", "B", guessed_imports={"polars": ["polars"]}),
                       function("no_difference", guessed_imports={})]},
        # Its only verdict imported the guessed package: without it, this pull request reaches none.
        {"id": 1, "status": "done", "install": guess,
         "functions": [function("no_difference", guessed_imports={"polars": ["polars.io"]}, guessed_note="note")]},
        # A run could not list its modules: not known, so it is left out too.
        {"id": 2, "status": "done", "install": guess,
         "functions": [function("counterexample", "B", guessed_imports={},
                                guessed_imports_error="the run could not list the modules it imported")]},
        # A package installed on a guess that the runs never imported: the verdict stays.
        {"id": 3, "status": "done", "install": guess, "functions": [function("counterexample", "A", guessed_imports={})]},
        # Nothing installed on a guess, so no table and no field: the verdict stays.
        {"id": 4, "status": "done", "install": {"status": "installed"}, "functions": [function("counterexample", "A")]},
        {"id": 5, "status": "unavailable"}]
    ids = [r["id"] for r in records]
    whole = summary.summarize(ids, {i: {"tier": "A"} for i in ids}, records)
    guessed = whole["installed_on_a_guess"]
    assert guessed["pull_requests"] == 4, guessed
    assert guessed["function_verdicts"] == {"total": 6, "imported_a_guess": 2, "not_known": 1}, guessed
    assert guessed["kc1"] == {"as_written": {"count": 5, "of": 6, "share": 0.8333},
                              "without_those_verdicts": {"count": 3, "of": 6, "share": 0.5}}, guessed
    assert guessed["counterexamples_by_tier"] == {"A": {"as_written": 2, "without_those_verdicts": 2},
                                                  "B": {"as_written": 2, "without_those_verdicts": 0}}, guessed
    assert whole["kc1"] == {"count": 5, "of": 6, "share": 0.8333, "threshold": 0.4, "result": "passes"}, whole["kc1"]


# --- installs that leave a requirement out share one folder (PLAN.md, revision 23) -----------------------------------
# A requirement with no wheel fails pip's joint install.  The runner used to install every other requirement in a
# folder of its own, each with all it needs, so a dependency many of them share (torch with its GPU libraries)
# was installed once per requirement: in a run of the pilot's pull requests one install filled 28 GB of disk and
# three others failed for lack of space.


def test_two_pilot_runs_are_compared_by_file_and_name_on_status_tier_and_verdict(tmp_path):
    compare = load_runner(os.path.join(os.path.dirname(RUNNER), "compare_pilots.py"))

    def function(path, qualname, status, tier=None, examples=300):
        return {"path": path, "qualname": qualname, "status": status, "tier": tier, "counts": {"examples": examples},
                "excluded": {}, "monitored": True,
                "coverage": {"<cc:old>/m.py": {"reached": 1, "changed": 1}, "<cc:new>/m.py": {"reached": 1, "changed": 1}}}

    a = {1: {"id": 1, "functions": [function("a/x.py", "main", "counterexample", "A"), function("b/y.py", "main", "unknown")]},
         2: {"id": 2, "functions": [function("m.py", "f", "counterexample", "A")]},
         3: {"id": 3, "functions": [function("m.py", "g", "no_difference", examples=250)]}}
    b = {1: {"id": 1, "functions": [function("a/x.py", "main", "counterexample", "A"),
                                    function("b/y.py", "main", "counterexample", "B")]},
         2: {"id": 2, "functions": [function("m.py", "f", "counterexample", "B")]},
         3: {"id": 3, "functions": [function("m.py", "g", "no_difference", examples=150)]}}
    result = compare.compare(a, b)
    # Same name in two files: each matched by its own file, so the unknown that became a counterexample shows.
    # A tier that changed shows; so does a "no difference" that kept its status but fell below KC1's inputs.
    transitions = {(tuple(t["a"]), tuple(t["b"])): t["functions"] for t in result["function_transitions"]}
    assert transitions == {(("unknown", None, None), ("counterexample", "B", "counterexample")): 1,
                           (("counterexample", "A", "counterexample"), ("counterexample", "B", "counterexample")): 1,
                           (("no_difference", None, "no_difference"), ("no_difference", None, None)): 1}, transitions
    assert result["reach"] == {"verdict in both": 2, "lost": 1} and result["lost"] == [3] and result["gained"] == [], result
    assert all("qualname" not in entry for entry in result["functions_changed"])   # no names unless asked
    assert {entry["qualname"] for entry in compare.compare(a, b, names=True)["functions_changed"]} == {"main", "f", "g"}
    # A name twice in one file is matched by its order there, not overwritten.
    twice = {9: {"id": 9, "functions": [function("m.py", "h", "unknown"), function("m.py", "h", "unknown")]}}
    again = {9: {"id": 9, "functions": [function("m.py", "h", "unknown"), function("m.py", "h", "counterexample", "A")]}}
    assert len(compare.compare(twice, again)["functions_changed"]) == 1
    # Runs over different pull requests are refused unless only the common ones are asked for.
    with pytest.raises(ValueError, match="different pull requests"):
        compare.compare(a, {1: b[1]})
    common = compare.compare(a, {1: b[1]}, only_common=True)
    assert common["pull_requests"] == 1 and common["left_out"] == {"only_in_a": 2, "only_in_b": 0}, common
    # The command reads JSON lines, a resumed run's later record winning.
    for name, run in (("a.jsonl", a), ("b.jsonl", b)):
        with open(tmp_path / name, "w") as handle:
            handle.write("".join(json.dumps(r) + "\n" for r in [{"id": 2, "functions": []}, *run.values()]))
    out = tmp_path / "comparison.json"
    assert compare.main([str(tmp_path / "a.jsonl"), str(tmp_path / "b.jsonl"), "--out", str(out)]) == json.loads(out.read_text())
    assert json.loads(out.read_text())["lost"] == [3]


def hand_wheel(folder, name, version, requires=(), body=None):
    """A pure-Python wheel built by hand, with its Requires-Dist lines (no network, no build backend)."""
    dist = name.replace("-", "_")
    info = f"{dist}-{version}.dist-info"
    files = {f"{dist}/__init__.py": body if body is not None else f"VERSION = {version!r}\n",
             f"{info}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n"
                                 + "".join(f"Requires-Dist: {r}\n" for r in requires),
             f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: hand\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    with zipfile.ZipFile(os.path.join(folder, f"{dist}-{version}-py3-none-any.whl"), "w") as archive:
        for path, text in files.items():
            archive.writestr(path, text)
        archive.writestr(f"{info}/RECORD", "".join(f"{path},,\n" for path in files) + f"{info}/RECORD,,\n")


def install_declared(requirements, wheels):
    """runner.install on a one-commit repository that declares `requirements` next to a folder of `wheels`."""
    runner = load_runner()
    parent = tempfile.mkdtemp(prefix="pilot-install-")
    os.chmod(parent, 0o755)
    repo = os.path.join(parent, "repo")
    os.makedirs(os.path.join(repo, "vendor"))
    for spec in wheels:
        hand_wheel(os.path.join(repo, "vendor"), *spec)
    with open(os.path.join(repo, "requirements.txt"), "w") as handle:
        handle.write("--find-links vendor\n" + "".join(f"{r}\n" for r in requirements))
    subprocess.run(["git", "init", "-q", repo], check=True)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    copy = os.path.join(parent, "clone")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = type("PR", (), {"dir": copy, "base": git(repo, "rev-parse", "HEAD")})()
    work = os.path.join(parent, "work")
    os.makedirs(work)
    try:
        sites, info = runner.install(pr, work, "auto")
        folders = sorted(os.listdir(os.path.join(work, "install")))
        return runner, sites, info, folders, work
    finally:
        shutil.rmtree(parent, ignore_errors=True)


def test_a_requirement_without_a_wheel_is_left_out_and_the_rest_install_together():
    runner, sites, info, folders, work = install_declared(
        ["tinydep-cc==1.0", "nowheel-cc-zz-pilot"], [("tinydep-cc", "1.0")])
    assert sites == [os.path.join(work, "install", "site")], info
    assert info["status"] == "partly_installed", info
    assert [line.split(":")[0] for line in info["not_installed"]] == ["nowheel-cc-zz-pilot"]
    assert "tinydep_cc-1.0.dist-info" in info["packages"]
    assert "one_at_a_time" not in info
    assert not [name for name in folders if name.startswith("site") and name != "site"], folders


def test_a_dependency_without_a_wheel_leaves_out_the_requirement_that_needs_it():
    runner, sites, info, folders, work = install_declared(
        ["needs-missing-cc", "tinydep-cc==1.0"],
        [("needs-missing-cc", "1.0", ["missing-dep-cc-zz-pilot>=1"]), ("tinydep-cc", "1.0")])
    assert info["status"] == "partly_installed", info
    assert [line.split(":")[0] for line in info["not_installed"]] == ["needs-missing-cc"]
    assert "tinydep_cc-1.0.dist-info" in info["packages"]
    assert not any(name.startswith("needs_missing_cc") for name in info["packages"])
    assert sites == [os.path.join(work, "install", "site")]


def test_a_conflict_pip_cannot_pin_on_one_requirement_installs_them_in_turn_into_one_folder():
    runner, sites, info, folders, work = install_declared(
        ["a-cc", "b-cc"],
        [("a-cc", "1.0", ["shared-cc==1.0"]), ("b-cc", "1.0", ["shared-cc==2.0"]),
         ("shared-cc", "1.0"), ("shared-cc", "2.0")])
    assert info.get("one_at_a_time") is True, info
    assert sites == [os.path.join(work, "install", "site")]
    assert {"a_cc-1.0.dist-info", "b_cc-1.0.dist-info", "shared_cc-1.0.dist-info"} <= set(info["packages"]), info
    assert not [name for name in folders if name.startswith("site") and name != "site"], folders


def test_pips_messages_name_the_requirement_to_leave_out():
    runner = load_runner()
    direct = "ERROR: Could not find a version that satisfies the requirement nowheel-cc (from versions: none)\n"
    assert runner.without_wheel(direct, ["tinydep-cc==1.0", "NoWheel_CC>=1"]) == ["NoWheel_CC>=1"]
    needed = ("ERROR: Could not find a version that satisfies the requirement missing-dep>=1 (from needs-missing) "
              "(from versions: none)\nERROR: No matching distribution found for missing-dep>=1\n")
    assert runner.without_wheel(needed, ["needs-missing[extra]>=0.1", "x"]) == ["needs-missing[extra]>=0.1"]
    assert runner.without_wheel(needed, ["x", "y"]) == []          # needed by something not declared: not named
    conflict = ("ERROR: Cannot install a-cc and b-cc because these package versions have conflicting dependencies.\n"
                "ERROR: ResolutionImpossible: for help visit https://pip.pypa.io/\n")
    assert runner.without_wheel(conflict, ["a-cc", "b-cc"]) == []


# --- what a repository declares outside a requirements file, and what its code imports without declaring -------------
# (tq/claimcheck/deps.py).  setup.py and setup.cfg are read, never run; imports nobody declared are installed only
# when their distribution is among the most-downloaded PyPI projects (here a test-sized list).

from tq.claimcheck import deps  # noqa: E402

NO_RUN = "raise SystemExit('setup.py must not run')\n"


def project(folder, files):
    """A folder holding `files` ({path: text}; a value starting with "->" makes a symbolic link to that target)."""
    os.makedirs(folder, exist_ok=True)
    for path, text in files.items():
        full = os.path.join(folder, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if text.startswith("->"):
            os.symlink(text[2:], full)
        else:
            with open(full, "w") as handle:
                handle.write(text)
    return str(folder)


def test_setup_py_install_requires_is_read_without_running_it(tmp_path):
    def read(name, setup_py, **files):
        return deps.declared(project(tmp_path / name, {"setup.py": NO_RUN + setup_py, **files}))

    literal = read("literal", "from setuptools import setup\nsetup(name='x', install_requires=['attrs>=22', 'idna'],\n"
                              "      extras_require={'dev': ['pytest']}, dependency_links=['https://example.invalid/x'])\n")
    assert literal["source"] == "setup.py" and literal["complete"], literal
    assert literal["items"] == [("req", "attrs>=22"), ("req", "idna")]
    assert literal["left_out"] == ["extras_require (extras are not installed)", "dependency_links (links are not followed)"]

    bound = read("bound", "import setuptools\nREQUIRES = ('attrs', 'idna==3.4')\nsetuptools.setup(install_requires=REQUIRES)\n")
    assert bound["items"] == [("req", "attrs"), ("req", "idna==3.4")] and bound["complete"], bound

    # A requirements file read from a constant path inside the project, in the usual ways.
    with_open = read("with-open", "from setuptools import setup\nwith open('requirements/prod.in') as f:\n"
                                  "    required = f.read().splitlines()\nsetup(install_requires=required)\n",
                     **{"requirements/prod.in": "attrs\n"})
    assert with_open["items"] == [("file", "requirements/prod.in")] and with_open["complete"], with_open
    path_read = read("path-read", "from pathlib import Path\nfrom setuptools import setup\nhere = Path(__file__).parent\n"
                                  "setup(install_requires=(here / 'deps.txt').read_text().splitlines())\n",
                     **{"deps.txt": "attrs\n"})
    assert path_read["items"] == [("file", "deps.txt")], path_read
    helper = read("helper", "import os\nfrom setuptools import setup\nhere = os.path.abspath(os.path.dirname(__file__))\n"
                            "def parse(name):\n    with open(os.path.join(here, name)) as handle:\n"
                            "        return [l.strip() for l in handle if l.strip() and not l.startswith('#')]\n"
                            "setup(install_requires=parse('base.txt'))\n", **{"base.txt": "attrs\n"})
    assert helper["items"] == [("file", "base.txt")], helper
    filtered = read("filtered", "from setuptools import setup\ndef reqs(name):\n    return list(filter(lambda l: not "
                                "l.startswith('#'), open(name).read().splitlines()))\nsetup(install_requires=reqs('r.in'))\n",
                    **{"r.in": "attrs\n"})
    assert filtered["items"] == [("file", "r.in")] and filtered["complete"], filtered
    both_files = read("both-files", "from setuptools import setup\nwith open('README.md') as f:\n    readme = f.read()\n"
                                    "with open('requirements.txt') as f:\n    required = f.read().splitlines()\n"
                                    "setup(long_description=render(readme), install_requires=required)\n",
                      **{"README.md": "x\n", "requirements.txt": "attrs\n"})
    assert both_files["items"] == [("file", "requirements.txt")] and both_files["complete"], both_files   # f, twice
    nested = read("nested", "from setuptools import setup\ndef reqs():\n    def inner(name):\n        return open(name)"
                            ".read().splitlines()\n    return inner('r.in')\nsetup(install_requires=reqs())\n",
                  **{"r.in": "attrs\n"})
    assert nested["items"] == [] and nested["left_out"] == ["install_requires=reqs(): reqs() defines functions of its own"]

    # Anything computed is left out, with the reason; so is a file outside the project, even through a link.
    computed = read("computed", "import sys\nfrom setuptools import setup\nreqs = ['attrs']\nif sys.platform == 'win32':\n"
                                "    reqs.append('pywin32')\nsetup(install_requires=reqs)\n")
    assert computed["items"] == [] and not computed["complete"], computed
    assert computed["left_out"] == ["install_requires=reqs: reqs is changed after it is bound, or bound in a loop"]
    handed = read("handed", "from setuptools import setup\nreqs = ['attrs']\nadd_platform_extras(reqs)\nsetup(install_requires=reqs)\n")
    assert handed["items"] == [] and handed["left_out"] == [
        "install_requires=reqs: reqs is passed to a function that could change it"], handed
    matched = read("matched", "import sys\nfrom setuptools import setup\nreqs = ['attrs']\nmatch sys.platform:\n"
                              "    case 'win32':\n        reqs = ['attrs', 'pywin32']\nsetup(install_requires=reqs)\n")
    assert matched["items"] == [] and not matched["complete"], matched
    partly = read("partly", "from setuptools import setup\nversion = '1'\nsetup(install_requires=['attrs', f'idna=={version}'])\n")
    assert partly["items"] == [("req", "attrs")] and not partly["complete"], partly
    outside = read("outside", "from setuptools import setup\nsetup(install_requires=open('../secret.txt').read().splitlines())\n")
    assert outside["items"] == [] and "not a file inside the project" in outside["left_out"][0], outside
    linked = read("linked", "from setuptools import setup\nsetup(install_requires=open('link.txt').read().splitlines())\n",
                  **{"link.txt": "->/etc/hostname"})
    assert linked["items"] == [] and not linked["complete"], linked
    hidden = read("hidden", "from setuptools import setup\nsetup()\n")
    assert hidden["source"] is None and hidden["complete"], hidden           # setup() with no install_requires: nothing
    # A setup.py that calls no build helper's setup() and passes no packaging keyword to any setup() is no
    # packaging script: it declares nothing, as pip would not build it, and the record says it was ignored.
    unseen = deps.declared(project(tmp_path / "unseen", {"setup.py": NO_RUN}))
    assert unseen["source"] is None and unseen["complete"], unseen
    assert unseen["left_out"] == ["setup.py: ignored, as no packaging script: it calls no setup() of a build helper "
                                  "and passes no packaging keyword to any setup()"], unseen
    unknown = read("unknown", "from mylib import setup\nsetup(name='x', install_requires=['attrs'])\n")
    assert unknown["source"] == "setup.py" and not unknown["complete"], unknown   # someone's setup(): the build decides


def test_setup_cfg_and_a_dependencies_file_named_in_pyproject_are_read(tmp_path):
    config = deps.declared(project(tmp_path / "cfg", {
        "setup.py": NO_RUN + "from setuptools import setup\nsetup()\n",
        "setup.cfg": "[metadata]\nname = x\n[options]\ninstall_requires =\n    attrs>=22  # data classes\n"
                     "    idna ; python_version > '3'\n    # a comment\n    file: more.txt\n[options.extras_require]\ndev = pytest\n",
        "more.txt": "six\n"}))
    assert config["source"] == "setup.cfg" and config["complete"], config
    # As setuptools reads it: the " #" comment is cut off, and `file:` names files only when it starts the value (here
    # it is a line of the list, which pip would refuse as a requirement: the runner leaves it out, below).
    assert config["items"] == [("req", "attrs>=22"), ("req", "idna ; python_version > '3'"), ("req", "file: more.txt")]
    assert config["left_out"] == ["setup.cfg extras_require (extras are not installed): dev"]
    requirements, links, skipped, sources = load_runner().expand(str(tmp_path / "cfg"), config)
    assert requirements == ["attrs>=22", "idna ; python_version > '3'"] and skipped[-1] == "file: more.txt", skipped
    files = deps.declared(project(tmp_path / "cfg-files", {
        "setup.cfg": "[options]\ninstall_requires = file: more.txt, base.txt\n", "more.txt": "six\n", "base.txt": "attrs\n"}))
    assert files["items"] == [("file", "more.txt"), ("file", "base.txt")] and files["complete"], files
    one_line = deps.declared(project(tmp_path / "cfg-line", {"setup.cfg": "[options]\ninstall_requires = attrs; idna  # x\n"}))
    assert one_line["items"] == [("req", "attrs"), ("req", "idna")], one_line      # one line splits at semicolons
    dynamic = deps.declared(project(tmp_path / "dynamic", {
        "pyproject.toml": "[build-system]\nrequires = ['setuptools']\n[project]\nname = 'x'\ndynamic = ['dependencies']\n"
                          "[tool.setuptools.dynamic]\ndependencies = {file = ['requirements/core.in']}\n",
        "requirements/core.in": "attrs\n"}))
    assert dynamic["source"] == "pyproject.toml" and dynamic["items"] == [("file", "requirements/core.in")], dynamic
    poetry = deps.declared(project(tmp_path / "poetry", {
        "pyproject.toml": "[build-system]\nrequires = ['poetry-core']\n[tool.poetry.dependencies]\nattrs = '^22'\n"}))
    assert poetry["source"] is None and not poetry["complete"], poetry       # not read: the build decides


def committed(parent, files, changed, message="refactor: no behavior change"):
    """A repository with `files` at its base commit and `changed` ({path: text}) at its head."""
    repo = project(os.path.join(parent, "repo"), files)
    subprocess.run(["git", "init", "-q", repo], check=True)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    project(repo, changed)
    git(repo, "commit", "-qam", message)
    return repo, base, git(repo, "rev-parse", "HEAD")


@pytest.fixture
def parent():
    folder = tempfile.mkdtemp(prefix="pilot-deps-", dir=os.path.dirname(ROOT) if os.access(os.path.dirname(ROOT), os.W_OK) else None)
    os.chmod(folder, 0o755)   # the sandbox's unprivileged user reads the installed package when the tests run as root
    yield folder
    shutil.rmtree(folder, ignore_errors=True)


MODULE = "import tinydep_cc\n\n\ndef bump(x: int) -> int:\n    return tinydep_cc.double(x) + {}\n"


def test_a_requirements_file_that_setup_py_reads_is_installed(parent):
    os.makedirs(os.path.join(parent, "repo", "vendor"))
    wheel(os.path.join(parent, "repo", "vendor"))
    repo, base, head = committed(parent, {
        "setup.py": NO_RUN + "from setuptools import setup\nsetup(install_requires=open('deps/base.txt').read().splitlines())\n",
        "deps/base.txt": "--find-links ../vendor\ntinydep-cc==1.0\n", "pkg/__init__.py": "", "pkg/mod.py": MODULE.format(1)},
        {"pkg/mod.py": MODULE.format(2)})
    runner = load_runner()
    record = run(runner, parent, repo, base, head, "auto")
    install = record["install"]
    assert install["status"] == "installed" and install["declared_in"] == "setup.py", install
    assert install["requirement_sources"] == {"tinydep-cc==1.0": "setup.py, read without running it (deps/base.txt)"}
    assert [f["status"] for f in record["functions"]] == ["counterexample"], record
    # Declared, not guessed: no table, no field, and the counterexample keeps tier A.
    assert record["functions"][0]["tier"] == "A" and "guessed_imports" not in record["functions"][0], record


def test_an_import_nobody_declares_is_installed_when_its_project_is_on_the_list(parent, monkeypatch):
    vendor = os.path.join(parent, "wheels")
    os.makedirs(vendor)
    wheel(vendor)
    # Nothing declares tinydep_cc; pkg/mod.py imports it through a module of the project's own.
    repo, base, head = committed(parent, {
        "pkg/__init__.py": "", "pkg/helpers.py": "from tinydep_cc import double\n",
        "pkg/mod.py": "from .helpers import double\n\n\ndef bump(x: int) -> int:\n    return double(x) + 1\n"},
        {"pkg/mod.py": "from .helpers import double\n\n\ndef bump(x: int) -> int:\n    return double(x) + 2\n"})
    runner = load_runner()
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"tinydep-cc"}))
    monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", vendor))
    record = run(runner, parent, repo, base, head, "auto")
    install = record["install"]
    assert install["status"] == "installed" and install["declared_status"] == "nothing_declared", install
    assert install["inferred"]["requirements"] == ["tinydep-cc"] and install["inferred"]["files"] == 2, install
    # Imported through the project's own module, so in the second group (deps.stages), the only one here.
    assert install["inferred"]["direct"] == [] and [i["requirements"] for i in install["inferred"]["installs"]] == [
        ["tinydep-cc"]], install
    assert install["requirement_sources"] == {"tinydep-cc": "inferred from imports"}
    assert any(name.startswith("tinydep_cc-1.0") for name in install["packages"])
    # Which modules came from the guess: each distribution the guess installed, with the modules it provides.
    assert install["inferred"]["modules"] == {"tinydep_cc": "tinydep-cc"}, install
    assert install["inferred"]["installed_modules"] == {"tinydep-cc": ["tinydep_cc"]}, install
    assert install["inferred"]["guessed_module_files"] == {"tinydep-cc": 1}, install
    # The same record keeps the disk guard's and the torch index's fields: the largest size measured, the setting (not
    # given to pip, which read no index: --no-index) and the URL each installed wheel came from.
    assert 0 < install["peak_bytes"] < runner.INSTALL_CAP and install["torch_index"] == "cpu", install
    assert install["torch_index_used"] is False and "torch_index_unreachable" not in install, install
    assert install["installed_from"] == {
        "tinydep-cc==1.0": "file://" + os.path.join(vendor, "tinydep_cc-1.0-py3-none-any.whl")}, install
    [result] = record["functions"]
    assert result["status"] == "counterexample" and result["stand_ins"] == [], result
    # The package came on a guess, at its newest version: the counterexample is graded tier B with a caveat that names
    # it, and the result and each repro run say which guessed modules the runs imported.
    assert result["tier"] == "B" and result["guessed_imports"] == {"tinydep-cc": ["tinydep_cc"]}, result
    assert any(c.startswith("the run imported tinydep-cc (installed on a guess at its newest version")
               for c in result["caveats"]), result
    assert [run["guessed_imports"] for run in result["repro"]["runs"]] == [{"tinydep-cc": ["tinydep_cc"]}] * 2, result
    summary = load_runner(SUMMARIZE)
    assert summary.installed_on_a_guess(record) == ["tinydep-cc"] and summary.imported_a_guess(result, record) is True

    # Off the list, the same import is not installed: the record says why, and the package gets a stand-in.
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"something-else"}))
    record = run(runner, parent, repo, base, head, "auto", name="off-the-list")
    assert record["install"]["status"] == "nothing_declared", record["install"]
    assert record["install"]["inferred"]["not_in_top_list"] == ["tinydep_cc"], record["install"]
    assert record["functions"][0]["status"] != "counterexample", record["functions"]
    assert "guessed_imports" not in record["functions"][0], record["functions"]   # nothing installed on a guess


def test_imports_that_are_the_standard_library_the_project_or_already_installed_are_not_inferred(tmp_path):
    root = project(tmp_path / "copy", {
        "app/__init__.py": "",
        "app/mod.py": "from __future__ import annotations\nimport os, json.decoder\nfrom typing import TYPE_CHECKING\n"
                      "if TYPE_CHECKING:\n    import pandas\nfrom . import sibling\nimport app.other\nimport mylib\n"
                      "import helper_script\nimport config\nimport _private_thing\nimport attr\nimport notlisted_cc\n"
                      "from PIL import Image\nfrom google.cloud import storage\nfrom google.protobuf import message\n"
                      "import azure.storage.blob\nimport google\nimport backports\n"
                      "try:\n    import ujson\nexcept ImportError:\n    ujson = None\n"
                      "def later():\n    import importlib\n    return importlib.import_module('yaml')\n",
        "app/sibling.py": "import requests\n",
        "app/other.py": "from .deeper import x\n",
        "app/deeper.py": "import cachetools\n",
        "src/mylib/__init__.py": "import numpy\n",
        "scripts/helper_script.py": "",
        "venv/lib/python3.12/site-packages/six.py": ""})
    installed = project(tmp_path / "site", {"attr/__init__.py": ""})
    top = frozenset({"requests", "cachetools", "numpy", "pillow", "google-cloud-storage", "protobuf", "azure-storage-blob",
                     "ujson", "pyyaml", "pandas", "attrs", "config", "google", "azure"})
    found = deps.infer(root, ["app/mod.py"], present_in=[installed], top=top)
    # Nearest first: what app/mod.py imports, then what the project's modules it imports do (src/mylib is one).
    assert found["requirements"] == ["azure-storage-blob", "google-cloud-storage", "pillow", "protobuf",
                                     "numpy", "requests", "cachetools"], found
    assert found["modules"]["PIL"] == "pillow" and found["modules"]["azure.storage.blob"] == "azure-storage-blob"
    assert found["direct"] == ["azure-storage-blob", "google-cloud-storage", "pillow", "protobuf"]
    # ujson is imported in a try: whose handler catches ImportError; yaml only through import_module("yaml"), a
    # probe call, so the code chooses at run time whether to use it.
    assert found["optional"] == ["ujson", "yaml"], found
    assert deps.stages(found) == [found["direct"], ["numpy", "requests", "cachetools"]]
    assert found["local"] == ["helper_script"] and found["usually_local"] == ["config"], found
    assert found["private"] == ["_private_thing"] and found["already_installed"] == ["attr"], found
    assert found["not_in_top_list"] == ["notlisted_cc"] and found["no_distribution"] == ["backports"], found
    assert "pandas" not in str(found)                                         # imported for type checking only
    assert found["files"] == 6         # app/mod.py, app/__init__.py, sibling, other, src/mylib, deeper
    capped = deps.infer(root, ["app/mod.py"], present_in=[installed], top=top, limit=1)
    assert capped["files"] == 1 and capped["files_not_read"] == 4, capped
    assert "requests" not in capped["requirements"]


def test_inference_reads_only_regular_files_inside_the_copy(tmp_path):
    outside = project(tmp_path / "outside", {"x.py": "import numpy\n"})
    root = project(tmp_path / "copy", {"pkg/__init__.py": "", "pkg/mod.py": "import requests\nfrom . import dev, out\n",
                                       "pkg/dev.py": "->/dev/zero", "pkg/out.py": "->" + os.path.join(outside, "x.py")})
    found = deps.infer(root, ["pkg/mod.py"], top=frozenset({"requests", "numpy"}))
    assert found["requirements"] == ["requests"], found      # neither a device nor a file outside is read


def test_the_list_of_projects_is_the_vendored_one():
    top = deps.top_projects()
    assert len(top) == 8000 and {"requests", "numpy", "pillow", "pyyaml", "scikit-learn"} <= top
    assert all(name == deps.canonical(name) for name in top)
    assert all(deps.canonical(project_name) in top for project_name in deps.DISTRIBUTIONS.values())
    with open(deps.TOP_PROJECTS) as handle:
        assert handle.readline().startswith("# The 8000 most-downloaded projects on PyPI")
    assert deps.distribution("sklearn.linear_model", top) == ("scikit-learn", "sklearn")
    assert deps.distribution("google.cloud.storage.blob", top) == ("google-cloud-storage", "google.cloud.storage")
    assert deps.distribution("azure", top) == (None, None)        # the namespace alone names no project to install


# --- review findings on the guess (tq/claimcheck/deps.py) -----------------------------------------------------------

def test_a_project_the_repository_pins_is_never_guessed_at_another_version(parent, monkeypatch):
    """requirements.txt pins fakepin-cc==1.0, which has no wheel; the newest release (2.0) changed what encode()
    returns.  Guessing fakepin-cc from the import would install 2.0, under which the refactor differs, although
    under the pinned version it does not: the package must stay a stand-in, as when nothing is guessed."""
    wheels = os.path.join(parent, "wheels")
    os.makedirs(wheels)
    hand_wheel(wheels, "fakepin-cc", "2.0", body="def encode(x):\n    return 'tok' + str(x)\n")
    old = ("import fakepin_cc\n\n\ndef token(x: int) -> str:\n    t = fakepin_cc.encode(x)\n"
           "    return t if isinstance(t, str) else t.decode()\n")
    new = "import fakepin_cc\n\n\ndef token(x: int) -> str:\n    return fakepin_cc.encode(x).decode()\n"
    repo, base, head = committed(parent, {"requirements.txt": "fakepin-cc==1.0\n", "pkg/__init__.py": "", "pkg/mod.py": old},
                                 {"pkg/mod.py": new})
    runner = load_runner()
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"fakepin-cc"}))
    monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", wheels))
    monkeypatch.setattr(runner, "PROXY_VARIABLES", (*runner.PROXY_VARIABLES, "PIP_NO_INDEX"))
    monkeypatch.setenv("PIP_NO_INDEX", "1")          # the declared install sees no index: the pin cannot install
    record = run(runner, parent, repo, base, head, "auto")
    install = record["install"]
    assert [line.split(":")[0] for line in install["not_installed"]] == ["fakepin-cc==1.0"], install
    assert install["inferred"]["requirements"] == [] and install["inferred"]["declared"] == ["fakepin-cc"], install
    assert not any(name.startswith("fakepin") for name in install.get("packages", [])), install
    [result] = record["functions"]
    assert result["status"] != "counterexample", result


def test_a_pinned_project_a_guessed_package_requires_comes_in_and_counts_as_guessed(parent, monkeypatch):
    """docs/setup.md pins fakepin-cc==1.0, so the guess never names it; but the changed file also imports
    carrier-cc, which nothing declares and which requires fakepin-cc.  pip brings fakepin-cc 2.0 in with it: the
    record lists it among what the guess installed, and a counterexample whose runs import it is tier B."""
    wheels = os.path.join(parent, "wheels")
    os.makedirs(wheels)
    hand_wheel(wheels, "fakepin-cc", "2.0", body="def encode(x):\n    return 'tok' + str(x)\n")
    hand_wheel(wheels, "carrier-cc", "1.0", requires=("fakepin-cc",))
    old = "import carrier_cc\nimport fakepin_cc\n\n\ndef token(x: int) -> str:\n    return fakepin_cc.encode(x)\n"
    new = "import carrier_cc\nimport fakepin_cc\n\n\ndef token(x: int) -> str:\n    return fakepin_cc.encode(x + 1)\n"
    repo, base, head = committed(parent, {"docs/setup.md": "pip install fakepin-cc==1.0\n", "pkg/__init__.py": "",
                                          "pkg/mod.py": old}, {"pkg/mod.py": new})
    runner = load_runner()
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"fakepin-cc", "carrier-cc"}))
    monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", wheels))
    record = run(runner, parent, repo, base, head, "auto")
    inferred = record["install"]["inferred"]
    assert inferred["requirements"] == ["carrier-cc"] and inferred["declared"] == ["fakepin-cc"], inferred
    assert inferred["installed_modules"] == {"carrier-cc": ["carrier_cc"], "fakepin-cc": ["fakepin_cc"]}, inferred
    [result] = record["functions"]
    assert result["status"] == "counterexample" and result["tier"] == "B", result
    assert result["guessed_imports"]["fakepin-cc"] == ["fakepin_cc"], result


def test_every_project_the_repository_declares_anywhere_is_left_out_of_the_guess(tmp_path):
    top = frozenset({"requests", "numpy", "pyyaml", "orjson", "black", "certifi", "opencv-python-headless", "lxml",
                     "tensorflow", "azure-storage-blob", "google-cloud-storage", "six"})
    imports = ("import requests, numpy, yaml, orjson, black, certifi, cv2, lxml, tensorflow, six\n"
               "import azure.storage.blob\nfrom google.cloud import storage\n")
    root = project(tmp_path / "declared", {
        "requirements.txt": "-r requirements/dev.txt\n-c constraints.txt\nNumPy==1.0 ; python_version < '3.20'  # pinned\n",
        "requirements/dev.txt": "--requirement=extra.in\n", "requirements/extra.in": "Black\n",
        "constraints.txt": "pyyaml<6\n", "docs/requirements-docs.txt": "opencv-python>=4\n",
        "pyproject.toml": "[project]\nname = 'x'\ndependencies = []\n[project.optional-dependencies]\nfast = ['orjson>=3']\n",
        "libs/inner/setup.py": "from setuptools import setup\nsetup(name='inner', extras_require={'x': ['lxml']})\n",
        "Pipfile": "[packages]\nRequests = '*'\n", "poetry.lock": "[[package]]\nname = 'certifi'\nversion = '1'\n",
        "tox.ini": "[testenv]\ndeps =\n    py312: tensorflow-cpu\n", "setup.cfg": "[options]\ntests_require = six\n",
        "environment.yml": "dependencies:\n  - azure-storage\n", "app/mod.py": imports})
    names = deps.declared_names(root)
    assert names["complete"] and {"requests", "numpy", "pyyaml", "orjson", "black", "certifi", "opencv-python", "lxml",
                                  "tensorflow-cpu", "azure-storage", "six"} <= names["names"], names
    found = deps.guess(root, ["app/mod.py"], top=top)
    # Each import names a declared project (or one that provides the module: opencv-python, tensorflow-cpu, and
    # azure-storage, whose old bundle holds azure.storage.blob); google-cloud-storage is declared nowhere.
    assert found["requirements"] == ["google-cloud-storage"], found
    assert found["declared"] == ["azure-storage-blob", "black", "certifi", "lxml", "numpy", "opencv-python-headless",
                                 "orjson", "pyyaml", "requests", "six", "tensorflow"], found

    # setup.py computes its lists: every word of its strings, and of the files they name, counts as a declared name.
    words = deps.guess(project(tmp_path / "words", {
        "setup.py": "import json, sys\nfrom setuptools import setup\nreqs = json.load(open('deps.json'))\n"
                    "if sys.platform == 'win32':\n    reqs.append('lxml')\nsetup(install_requires=reqs)\n",
        "deps.json": '["NumPy>=1", "six"]\n', "app/mod.py": "import numpy, six, lxml, requests\n"}), ["app/mod.py"], top=top)
    assert words["requirements"] == ["requests"] and words["declared"] == ["lxml", "numpy", "six"], words
    # A declaration the reader cannot read in full (setup.py takes its list from a module of the project, a link
    # names no project) could pin anything: nothing is guessed.
    for name, files in {"imported": {"setup.py": "from setuptools import setup\nfrom app.meta import REQUIRES\n"
                                                 "setup(install_requires=REQUIRES)\n"},
                        "link": {"requirements.txt": "git+https://example.invalid/x.git\n"}}.items():
        skipped = deps.guess(project(tmp_path / name, {**files, "app/mod.py": "import requests\n"}), ["app/mod.py"], top=top)
        assert skipped["status"] == "skipped" and skipped["requirements"] == [], skipped
        assert skipped["not_guessed"] == ["requests"] and skipped["declarations_not_read"], skipped


def test_optional_imports_are_not_guessed(tmp_path):
    """An import the code guards against failing is optional by design: installing a guessed accelerator would
    change what the code does only for users who install it."""
    root = project(tmp_path / "optional", {"app/mod.py": (
        "try:\n    import simplejson as json\nexcept ImportError:\n    import json\n"
        "try:\n    import ujson\nexcept (AttributeError, ModuleNotFoundError):\n    from fallback_cc import ujson\n"
        "try:\n    import orjson\nexcept:\n    orjson = None\n"
        "try:\n    import lxml\nexcept Exception:\n    pass\nelse:\n    import cssselect\n"
        "import contextlib, importlib.util\nwith contextlib.suppress(ImportError):\n    import rich\n"
        "if importlib.util.find_spec('numba'):\n    import numba\n"
        "try:\n    import requests\nexcept ValueError:\n    pass\nfinally:\n    import numpy\n"),
        "app/flags.py": "try:\n    import numexpr\n    FAST = True\nexcept ImportError:\n    FAST = False\n"
                        "if FAST:\n    import numexpr.evaluate\n"})
    top = frozenset({"simplejson", "ujson", "orjson", "lxml", "cssselect", "rich", "numba", "requests", "numpy", "fallback-cc",
                     "numexpr"})
    found = deps.infer(root, ["app/mod.py", "app/flags.py"], top=top)
    assert found["requirements"] == ["numpy", "requests"], found        # a ValueError handler and finally: not optional
    # A module imported optionally is optional wherever it is imported (numexpr, again under `if FAST:`).
    assert found["optional"] == ["cssselect", "fallback_cc", "lxml", "numba", "numexpr", "orjson", "rich", "simplejson",
                                 "ujson"], found


def test_the_runner_hands_pip_only_requirements_it_accepts_and_reads_files_only_line_by_line(tmp_path):
    runner = load_runner()
    root = project(tmp_path / "invalid", {"requirements.txt": "attrs>=22\nfoo==1.0 bar\nidna ; python_version > '3'\n"})
    requirements, links, left_out = runner.read_requirements(root, "requirements.txt")
    assert requirements == ["attrs>=22", "idna ; python_version > '3'"], requirements
    assert len(left_out) == 1 and left_out[0].startswith("foo==1.0 bar (not a valid requirement"), left_out
    found = deps.declared(project(tmp_path / "items", {
        "setup.py": NO_RUN + "from setuptools import setup\nsetup(install_requires=['attrs  # data classes', 'six >= 1 x'])\n"}))
    requirements, links, left_out, sources = runner.expand(str(tmp_path / "items"), found)
    assert requirements == ["attrs"] and left_out[0].startswith("six >= 1 x (not a valid requirement"), left_out
    # A file that setup.py parses as JSON, INI, YAML or TOML is not a requirements file: left out, never `-r`.
    parsers = {"json": "import json\nreqs = json.load(open('d.json'))['install']\n",
               "ini": "import configparser\nc = configparser.ConfigParser()\nc.read('deps.ini')\nreqs = c['deps']['base'].split()\n",
               "yaml": "import yaml\nreqs = yaml.safe_load(open('d.yml'))\n",
               "toml": "import tomllib\nreqs = tomllib.loads(open('d.toml').read())['deps']\n",
               "words": "reqs = open('r.txt').read().split()\n",
               "decoded": "reqs = open('r.txt', 'rb').read().decode().split()\n",
               "replaced": "reqs = [l.strip().replace('tensorflow', 'tensorflow-cpu') for l in open('r.txt')]\n"}
    for name, code in parsers.items():
        read = deps.declared(project(tmp_path / name, {
            "setup.py": NO_RUN + "from setuptools import setup\n" + code + "setup(install_requires=reqs)\n",
            "d.json": "{}\n", "deps.ini": "[deps]\n", "d.yml": "[]\n", "d.toml": "", "r.txt": "attrs\n"}))
        assert read["items"] == [] and not read["complete"], (name, read)
    lines = deps.declared(project(tmp_path / "lines", {
        "setup.py": NO_RUN + "from setuptools import setup\n"
                             "reqs = [l.split('#')[0].strip() for l in open('r.txt') if l.strip() and not l.startswith('-')]\n"
                             "setup(install_requires=reqs)\n", "r.txt": "attrs\n"}))
    assert lines["items"] == [("file", "r.txt")] and lines["complete"], lines


def test_every_name_a_module_or_folder_of_the_project_has_is_its_own(tmp_path):
    """Dependency confusion: a project's own module taken for a PyPI project of the same name."""
    root = project(tmp_path / "local", {
        "services/api/acme/__init__.py": "", "services/api/main.py": "import acme\nimport requests\n",   # below a root
        "tools/run.py": "import schema\nimport validators\n", "tools/schema.py": "", "tools/validators.py": "",
        "pkg/fast.py": "import lap\nimport speedups\nimport fastlap\nimport compiled\n", "pkg/lap/_lap.pyx": "",
        "fastlap.pyx": "", "ext/speedups.c": "", "lib/compiled.cpython-312-x86_64-linux-gnu.so": "",
        "venv/lib/python3.12/site-packages/numpy/__init__.py": "", "node_modules/six.py": "",
        "env/pyvenv.cfg": "home = /usr/bin\n", "env/lib/python3.12/site-packages/yaml/__init__.py": "",
        "pkg/uses.py": "import numpy\nimport six\nimport yaml\n"})
    top = frozenset({"acme", "requests", "schema", "validators", "lap", "speedups", "fastlap", "compiled", "numpy", "six", "pyyaml"})
    found = deps.infer(root, ["services/api/main.py", "tools/run.py", "pkg/fast.py", "pkg/uses.py"], top=top)
    assert found["requirements"] == ["numpy", "pyyaml", "requests", "six"], found   # environment folders are not the project
    # acme, schema and validators are read as the project's own files (4 changed files and 3 more); the modules that
    # are built (Cython, C, a compiled module) have no Python file to read, and count as the project's by name.
    assert found["files"] == 7 and found["local"] == ["compiled", "fastlap", "lap", "speedups"], found
    # A namespace package (no __init__.py) in a folder that is not one of the roots imports are looked for in.
    namespace = deps.infer(project(tmp_path / "namespace", {
        "libs/acme/billing.py": "", "services/api/handler.py": "import acme.billing\n"}), ["services/api/handler.py"], top=top)
    assert namespace["requirements"] == [] and namespace["local"] == ["acme"], namespace


def test_vendor_packages_map_to_their_projects_and_ambiguous_names_are_never_guessed():
    top = deps.top_projects()
    for module, project_name in {"snowflake.connector": "snowflake-connector-python",
                                 "snowflake.snowpark.functions": "snowflake-snowpark-python", "databricks.sdk": "databricks-sdk",
                                 "databricks.sql": "databricks-sql-connector", "databricks.connect": "databricks-connect",
                                 "MeCab": "mecab-python3"}.items():
        assert deps.distribution(module, top)[0] == project_name, module
    for module in ("snowflake", "databricks", "acme", "acme.messages", "gnupg", "mecab", "whois", "environ", "multipart",
                   "ConfigParser", "fpdf"):
        assert deps.distribution(module, top) == (None, None), module
    root = tempfile.mkdtemp(prefix="pilot-names-")
    try:
        project(root, {"mod.py": "import acme\nimport gnupg\nimport snowflake\nimport snowflake.connector\n"})
        found = deps.infer(root, ["mod.py"], top=top)
        assert found["requirements"] == ["snowflake-connector-python"], found
        assert found["never_guessed"] == ["acme", "gnupg"], found
    finally:
        shutil.rmtree(root, ignore_errors=True)


def test_setup_py_values_that_anything_may_change_are_left_out(tmp_path):
    def read(name, code):
        return deps.declared(project(tmp_path / name, {"setup.py": NO_RUN + code}))

    changed = {
        "kwargs": "from setuptools import setup\nkwargs = dict(install_requires=['requests'])\n"
                  "kwargs['install_requires'].append('uvloop')\nsetup(**kwargs)\n",
        "function": "from setuptools import setup\nreqs = ['numpy']\ndef add():\n    reqs.append('scipy')\nadd()\n"
                    "setup(install_requires=reqs)\n",
        "alias": "from setuptools import setup\nreqs = ['numpy']\nalias = reqs\nalias += ['scipy']\nsetup(install_requires=reqs)\n",
        "nested": "from setuptools import setup\nmeta = {'install_requires': ['requests']}\nadd_extras(meta['install_requires'])\n"
                  "setup(**meta)\n",
        "class": "from setuptools import setup\nREQ = ['a']\nclass C:\n    REQ.append('b')\nsetup(install_requires=REQ)\n",
        "decorator": "from setuptools import setup\nREQ = ['a']\n@REQ.append\ndef b():\n    pass\nsetup(install_requires=REQ)\n",
        "exec": "from setuptools import setup\nREQ = ['a']\nexec('REQ = [\"b\"]')\nsetup(install_requires=REQ)\n",
        "globals": "from setuptools import setup\nREQ = ['a']\nglobals()['REQ'] = ['b']\nsetup(install_requires=REQ)\n",
        "item": "from setuptools import setup\nREQ = ['a']\nfor x in [REQ]:\n    x[0] = 'b'\nsetup(install_requires=REQ)\n",
        "rebound": "from setuptools import setup\nsetup = make_setup()\nsetup(install_requires=['a'])\n",
    }
    for name, code in changed.items():
        read_back = read(name, code)
        assert read_back["items"] == [] and not read_back["complete"], (name, read_back)
    # Only setuptools' or distutils' setup() is read: a logging library's setup() is not.
    both = read("both", "import mylog\nimport setuptools\nmylog.setup(install_requires=['bogus'])\n"
                        "setuptools.setup(install_requires=['requests'])\n")
    assert both["items"] == [("req", "requests")] and both["complete"], both
    other = read("other", "from mylib import setup\nsetup(install_requires=['bogus'])\n")
    assert other["items"] == [] and not other["complete"], other
    aliased = read("aliased", "from distutils import core as c\nc.setup(install_requires=['attrs'])\n")
    assert aliased["items"] == [("req", "attrs")], aliased


def test_a_file_too_deep_for_the_parser_costs_only_itself(tmp_path):
    root = project(tmp_path / "deep", {
        "scripts/ok.py": "import requests\nfrom table import X\n",
        "scripts/table.py": "X = " + " + ".join(["1"] * 100_000) + "\n",           # RecursionError in the parser
        "scripts/unary.py": "import numpy\nY = " + "-" * 50_000 + "1\n",          # MemoryError in the parser
        "setup.py": NO_RUN + "from setuptools import setup\nsetup(install_requires=[" + "[" * 300 + "]" * 300 + "])\n"})
    top = frozenset({"requests", "numpy"})
    for paths in (["scripts/ok.py"], ["scripts/table.py", "scripts/ok.py"], ["scripts/unary.py", "scripts/ok.py"]):
        found = deps.infer(root, paths, top=top)
        assert found["requirements"] == ["requests"], (paths, found)
    assert deps.infer(root, ["scripts/table.py", "scripts/unary.py"], top=top)["files_not_parsed"] == 2
    read = deps.declared(root)
    assert read["source"] == "setup.py" and not read["complete"], read
    assert deps.read_setup_py(root)["left_out"] == ["setup.py could not be parsed"]
    assert deps.guess(root, ["scripts/ok.py"], top=top)["status"] == "skipped"     # the deep setup.py was not read


def test_the_runner_and_the_action_guess_from_the_same_files(parent):
    from tq.claimcheck import action
    from tq.claimcheck.prsource import PullRequest
    repo, base, head = committed(parent, {
        "pkg/__init__.py": "", "pkg/mod.py": "x = 1\n", "pkg/old.py": "", "tests/test_mod.py": "", "pkg/conftest.py": "",
        "pkg/mod_test.py": "", "notes.txt": ""},
        {"pkg/mod.py": "x = 2\n", "tests/test_mod.py": "# changed\n", "pkg/conftest.py": "# changed\n",
         "pkg/mod_test.py": "# changed\n", "pkg/new.py": "", "notes.txt": "changed\n"})
    git(repo, "add", "-A")
    git(repo, "rm", "-q", "pkg/old.py")
    git(repo, "commit", "-qm", "more")
    head = git(repo, "rev-parse", "HEAD")
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = repo, base, head
    assert deps.modified_code(pr.changed_files()) == action.changed_code(repo, base, head) == ["pkg/mod.py"]


# --- second review of the guess ---------------------------------------------------------------------------------------

def metadata_index(folder, releases):
    """A folder laid out as PyPI's JSON API ({(name, version or None): requires_dist}), for deps.fetch_requires
    through a file:// URL: no network."""
    for (name, version), requires in releases.items():
        page = os.path.join(folder, name, *([version] if version else []), "json")
        os.makedirs(os.path.dirname(page), exist_ok=True)
        with open(page, "w") as handle:
            json.dump({"info": {"name": name, "requires_dist": list(requires)}}, handle)
    return "file://" + folder


def test_what_a_declared_project_that_did_not_install_needs_is_never_guessed(parent, monkeypatch):
    """requirements.txt pins parent-cc==1.0, which does not install; parent-cc 1.0 needs child-cc==1.0, so pip
    would have installed child-cc 1.0 with it.  The changed code imports child_cc, whose newest release (2.0)
    changed what encode() returns.  A guess of child-cc would install 2.0, under which the refactor differs, though
    under 1.0 it does not: child-cc counts as declared (the index's metadata says what parent-cc needs) and stays
    a stand-in."""
    wheels = os.path.join(parent, "wheels")
    os.makedirs(wheels)
    hand_wheel(wheels, "child-cc", "2.0", body="def encode(x):\n    return 'tok' + str(x)\n")
    index = metadata_index(os.path.join(parent, "index"), {("parent-cc", "1.0"): ["child-cc==1.0"],
                                                          ("child-cc", "1.0"): []})
    old = ("import child_cc\n\n\ndef token(x: int) -> str:\n    t = child_cc.encode(x)\n"
           "    return t if isinstance(t, str) else t.decode()\n")
    new = "import child_cc\n\n\ndef token(x: int) -> str:\n    return child_cc.encode(x).decode()\n"
    repo, base, head = committed(parent, {"requirements.txt": "parent-cc==1.0\n", "pkg/__init__.py": "", "pkg/mod.py": old},
                                 {"pkg/mod.py": new})
    runner = load_runner()
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"child-cc", "parent-cc"}))
    monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", wheels))
    monkeypatch.setattr(runner, "METADATA_INDEX", index)
    monkeypatch.setattr(runner, "PROXY_VARIABLES", (*runner.PROXY_VARIABLES, "PIP_NO_INDEX"))
    monkeypatch.setenv("PIP_NO_INDEX", "1")          # the declared install sees no index: parent-cc cannot install
    record = run(runner, parent, repo, base, head, "auto")
    install = record["install"]
    assert [line.split(":")[0] for line in install["not_installed"]] == ["parent-cc==1.0"], install
    inferred = install["inferred"]
    assert inferred["requirements"] == [] and inferred["declared"] == ["child-cc"], inferred
    assert inferred["declared_closure"] == {"names": ["child-cc"], "projects": ["parent-cc"], "fetches": 2,
                                            "complete": True, "why": None}, inferred
    assert not any(name.startswith("child") for name in install.get("packages", [])), install
    [result] = record["functions"]
    assert result["status"] != "counterexample", result


def test_the_metadata_of_declared_projects_is_read_two_levels_deep_and_a_failed_fetch_guesses_nothing(tmp_path):
    releases = {("parent-cc", "1.0"): ["child-cc==1.0", "winonly-cc ; sys_platform == 'win32'",
                                       "fast-cc ; extra == 'fast'"],
                ("child-cc", "1.0"): ["grandchild-cc>=2"], ("grandchild-cc", None): ["deep-cc"],
                ("other-cc", None): ["present-cc"], ("fast-cc", None): []}
    asked = []

    def fetch(name, version):
        asked.append((name, version))
        if (name, version) not in releases:
            raise OSError("HTTP Error 404: Not Found")
        return releases[(name, version)]

    found = deps.declared_dependencies([("parent-cc", "1.0", ()), ("other-cc", None, ())], {"present-cc"}, fetch=fetch)
    # Two levels: child-cc and what it needs; deep-cc (a third level) is not read, nor what present-cc needs (it is
    # installed, and what it needs came with it); a requirement for Windows or for an extra does not apply.
    assert found["complete"] and found["names"] == {"child-cc", "grandchild-cc", "present-cc"}, found
    assert asked == [("other-cc", None), ("parent-cc", "1.0"), ("child-cc", "1.0")] and found["fetches"] == 3, asked
    with_extra = deps.declared_dependencies([("parent-cc", "1.0", ("fast",))], set(), fetch=fetch)
    assert with_extra["complete"] and "fast-cc" in with_extra["names"], with_extra
    failed = deps.declared_dependencies([("missing-cc", "1.0", ())], set(), fetch=fetch)
    assert not failed["complete"] and "missing-cc==1.0 could not be fetched (HTTP Error 404" in failed["why"], failed
    capped = deps.declared_dependencies([("parent-cc", "1.0", ())], set(), fetch=fetch, limit=1)
    assert not capped["complete"] and capped["why"] == "they need more than 1 metadata fetches", capped

    # The runner: the declared projects that did not install, a local project's own requirements included (taken
    # from the root, as pip does), through the index's JSON pages; a page that cannot be had guesses nothing.
    runner = load_runner()
    index = metadata_index(str(tmp_path / "index"), {("parent-cc", "1.0"): ["child-cc==1.0"], ("child-cc", "1.0"): [],
                                                     ("localdep-cc", None): []})
    base = project(tmp_path / "base", {"requirements/main.txt": "parent-cc==1.0\n-e ./localpkg\nwinonly-cc ; "
                                                               "sys_platform == 'win32'\ninstalled-cc\n",
                                       "requirements.txt": "-r requirements/main.txt\n",
                                       "localpkg/setup.py": "from setuptools import setup\n"
                                                            "setup(name='localpkg', install_requires=['localdep-cc'])\n"})
    runner.METADATA_INDEX = index
    closure = runner.declared_closure(base, deps.declared(base), {"installed-cc"})
    assert closure["complete"] and closure["names"] == ["child-cc"], closure
    assert closure["projects"] == ["localdep-cc", "parent-cc"] and closure["fetches"] == 3, closure
    runner.METADATA_INDEX = "file://" + str(tmp_path / "empty")
    closure = runner.declared_closure(base, deps.declared(base), {"installed-cc"})
    assert not closure["complete"] and "could not be fetched" in closure["why"], closure
    assert runner.declared_closure(base, deps.declared(base), {"installed-cc", "parent-cc", "localdep-cc"}) is None
    # Declared requirements the reader cannot read in full: what they would bring in is unknown.
    computed = project(tmp_path / "computed", {"setup.py": "from setuptools import setup\nfrom pkg.meta import REQ\n"
                                                           "setup(install_requires=REQ)\n"})
    closure = runner.declared_closure(computed, deps.declared(computed), set())
    assert not closure["complete"] and "could not all be read" in closure["why"], closure


PINNED = "import fakepin_cc\n\n\ndef f(x: int) -> int:\n    return x\n"


def test_a_project_pinned_in_any_text_file_is_never_guessed(tmp_path):
    """Pins in files the structured reader does not know: each file pins fakepin-cc, and the code imports it."""
    forms = {
        "environment-dev.yml": "dependencies:\n  - fakepin-cc=1.0\n", "env.yml": "dependencies:\n  - pip:\n    - fakepin-cc==1.0\n",
        "ci/environment_py311.yaml": "dependencies:\n  - fakepin-cc 1.0.*\n",
        "pixi.toml": "[project]\nname='x'\n[dependencies]\nfakepin-cc = '==1.0'\n",
        "pyproject.toml": "[project]\nname='x'\ndependencies=[]\n[tool.pixi.pypi-dependencies]\nfakepin-cc = { version = '>=1.0' }\n",
        "requirements.lock": "fakepin-cc==1.0\n", "install_requires.txt": "fakepin-cc ~= 1.0\n",
        "requirements/prod.lst": "fakepin-cc<2\n", "hatch.toml": "[envs.default]\ndependencies = ['fakepin-cc!=2.0']\n",
        "Dockerfile": "FROM python:3.12\nRUN pip install 'fakepin-cc===1.0'\n",
        "noxfile.py": "import nox\n@nox.session\ndef tests(session):\n    session.install('fakepin-cc>=1,<2')\n",
        ".pre-commit-config.yaml": "repos:\n- repo: local\n  hooks:\n  - id: x\n    additional_dependencies: [fakepin-cc==1.0]\n",
        "scripts/install.sh": "pip install fakepin-cc@git+https://example.invalid/fakepin.git@v1\n",
        "ci/spec.txt": "fakepin-cc=1.0=py_0\n", "docs/conda.sh": "conda install -y fakepin-cc=1.0\n",
        "vendor/links.txt": "https://example.invalid/wheels/fakepin_cc-1.0-py3-none-any.whl\n",
        "setup.cfg": "[options.extras_require]\nold = fakepin-cc (>=1.0)\n"}
    for number, (path, text) in enumerate(forms.items()):
        root = project(tmp_path / str(number), {"pkg/__init__.py": "", "pkg/mod.py": PINNED, path: text})
        found = deps.guess(root, ["pkg/mod.py"], top=frozenset({"fakepin-cc"}))
        assert found["requirements"] == [] and found["declared"] == ["fakepin-cc"], (path, found)
        assert found.get("status") is None, (path, found)
    # A name with no version is no pin: the guess would install what an unpinned install gets.
    root = project(tmp_path / "unpinned", {"pkg/mod.py": PINNED, "Dockerfile": "RUN pip install fakepin-cc\n"})
    assert deps.guess(root, ["pkg/mod.py"], top=frozenset({"fakepin-cc"}))["requirements"] == ["fakepin-cc"]
    # Not text, or not inside the copy: not read.
    outside = project(tmp_path / "outside", {"pins.txt": "fakepin-cc==1.0\n"})
    root = project(tmp_path / "not-text", {"pkg/mod.py": PINNED, "logo.png": "fakepin-cc==1.0\n",
                                           "data.dat": "\0fakepin-cc==1.0\n", "pins.txt": "->" + os.path.join(outside, "pins.txt")})
    found = deps.guess(root, ["pkg/mod.py"], top=frozenset({"fakepin-cc"}))
    assert found["requirements"] == ["fakepin-cc"] and found["text_files_scanned"] == 1, found


def test_a_scan_that_cannot_read_every_text_file_guesses_nothing(tmp_path, monkeypatch):
    root = project(tmp_path / "copy", {"pkg/mod.py": PINNED, "a.txt": "x\n", "b.txt": "y\n"})
    monkeypatch.setattr(deps, "MAX_SCAN_FILES", 2)
    found = deps.guess(root, ["pkg/mod.py"], top=frozenset({"fakepin-cc"}))
    assert found["status"] == "skipped" and found["not_guessed"] == ["fakepin-cc"], found
    assert found["reason"].startswith("the copy has more than 2 text files"), found
    monkeypatch.setattr(deps, "MAX_SCAN_FILES", 5000)
    monkeypatch.setattr(deps, "SCAN_SECONDS", -1)
    found = deps.guess(root, ["pkg/mod.py"], top=frozenset({"fakepin-cc"}))
    assert found["status"] == "skipped" and "took longer than -1 s" in found["reason"], found
    # A text file over the size the scan reads is not read, and does not stop the guess.
    monkeypatch.setattr(deps, "SCAN_SECONDS", 30)
    monkeypatch.setattr(deps, "MAX_SCAN_BYTES", 10)
    found = deps.guess(root, ["pkg/mod.py"], top=frozenset({"fakepin-cc"}))
    assert found["requirements"] == ["fakepin-cc"] and found.get("status") is None, found


def test_a_module_that_a_probe_names_anywhere_is_optional(tmp_path):
    """The code asks whether a module is there before it uses it: whatever a guess installs would change what it
    does only for users who install it."""
    cases = {
        "flag": "import importlib.util\nHAS_ORJSON = importlib.util.find_spec('orjson') is not None\nif HAS_ORJSON:\n"
                "    import orjson\n",
        "flag in a function": "import importlib.util\n_HAS = importlib.util.find_spec('ujson') is not None\ndef dumps(x):\n"
                              "    if _HAS:\n        import ujson\n        return ujson.dumps(x)\n",
        "spec variable": "import importlib.util\nspec = importlib.util.find_spec(name='regex')\nif spec is not None:\n"
                         "    import regex\n",
        "conditional expression": "import importlib\njson = importlib.import_module('simplejson') if HAVE else None\n",
        "metadata": "from importlib import metadata\ntry:\n    metadata.version('msgpack')\n    HAS = True\nexcept "
                    "metadata.PackageNotFoundError:\n    HAS = False\nif HAS:\n    import msgpack\n",
        "available function": "from .utils import is_torch_available\nif is_torch_available():\n    import torch\n",
        "wrapper with the name": "from .utils import package_available\nif package_available('rich'):\n    import rich\n",
        "probe elsewhere": "import numba\n",
        "flag from elsewhere": "from .compat import USE_LXML\nif USE_LXML:\n    import lxml\n",
        "multi-line flag": "from .utils import is_css_available\nHAS_X = (\n    is_css_available()\n    and True\n)\n"
                           "if HAS_X:\n    import cssselect\n",
        "required": "try:\n    import requests\nexcept AttributeError:\n    requests = None\n"}
    top = frozenset({"orjson", "ujson", "regex", "simplejson", "msgpack", "torch", "rich", "numba", "lxml", "cssselect",
                     "requests"})
    for number, (name, text) in enumerate(cases.items()):
        root = project(tmp_path / str(number), {
            "pkg/__init__.py": "", "pkg/mod.py": text,
            "pkg/compat.py": "import os\nUSE_LXML = os.environ.get('X') and __import__('importlib.util').util.find_spec('x')\n",
            "tools/check.py": "import importlib.util\nprint(importlib.util.find_spec('numba') is not None)\n"})
        found = deps.guess(root, ["pkg/mod.py"], top=top)
        if name == "required":       # a handler that does not catch a failed import: the import is required
            assert found["requirements"] == ["requests"], (name, found)
        else:
            assert found["requirements"] == [] and found.get("optional"), (name, found)


def test_a_setup_py_that_is_no_packaging_script_is_ignored(tmp_path):
    """A helper script or a test fixture that happens to be called setup.py declares nothing (pip would not build
    it): it does not stop the guess, and the record says it was ignored."""
    mod = {"requirements.txt": "requests\n", "pkg/__init__.py": "",
           "pkg/mod.py": "import requests\nimport simplejson\n\ndef f(x: int) -> int:\n    return x\n"}
    top = frozenset({"requests", "simplejson", "attrs"})
    ignored = {"scripts/setup.py": "from pkg import mod\n\ndef setup(env):\n    return mod.f(env)\n",
               "tests/integration/setup.py": "import requests\n\ndef setup():\n    return requests.Session()\n",
               "tools/setup.py": "import helpers\nhelpers.setup(verbose=True)\n"}
    for number, (path, text) in enumerate(ignored.items()):
        found = deps.guess(project(tmp_path / f"ignored{number}", {**mod, path: text}), ["pkg/mod.py"], top=top)
        assert found["requirements"] == ["simplejson"] and found.get("status") is None, (path, found)
        assert found["declarations_ignored"] == [f"{path}: ignored, as no packaging script: it calls no setup() of a "
                                                 "build helper and passes no packaging keyword to any setup()"], found
    # A packaging script: the setup() of a build helper, or any setup() given packaging keywords or a mapping.
    packaging = {"skbuild": "from skbuild import setup\nfrom pkg.meta import REQUIRES\nsetup(install_requires=REQUIRES)\n",
                 "numpy.distutils": "import numpy.distutils.core\nfrom pkg.meta import REQUIRES\n"
                                    "numpy.distutils.core.setup(install_requires=REQUIRES)\n",
                 "someone's setup": "from helpers import setup\nsetup(name='x', install_requires=['attrs'])\n",
                 "a mapping": "from helpers import setup\nsetup(**CONFIG)\n"}
    for number, (name, text) in enumerate(packaging.items()):
        found = deps.guess(project(tmp_path / f"packaging{number}", {**mod, "lib/setup.py": text}), ["pkg/mod.py"], top=top)
        assert found["status"] == "skipped" and found["not_guessed"] == ["simplejson"], (name, found)


def test_the_guess_is_bounded_and_reads_only_the_copy(tmp_path, monkeypatch):
    top = frozenset({"simplejson", "requests"})
    mod = {"pkg/__init__.py": "", "pkg/mod.py": "import simplejson\n"}
    # A time limit: past it, nothing is guessed, and the record says why.
    found = deps.guess(project(tmp_path / "slow", mod), ["pkg/mod.py"], top=top, seconds=0)
    assert found["status"] == "skipped" and found["requirements"] == [], found
    assert found["reason"] == "the guess took longer than 0 s and was given up, so nothing was guessed", found
    # Declaration files that are links leading outside the copy are refused, not read.
    outside = project(tmp_path / "outside", {"secret.toml": "[project]\nname = 'secretname-cc'\ndependencies = []\n",
                                             "secret.cfg": "[options]\ninstall_requires = secretname-cc\n",
                                             "secret.py": "from setuptools import setup\nsetup(name='secretname-cc')\n"})
    for name, target in {"pyproject.toml": "secret.toml", "setup.cfg": "secret.cfg", "setup.py": "secret.py",
                         "Pipfile": "secret.toml"}.items():
        root = project(tmp_path / f"link-{name}", {**mod, f"sub/{name}": "->" + os.path.join(outside, target)})
        names = deps.declared_names(root)
        assert not names["complete"] and "secretname-cc" not in names["names"], (name, names)
        assert any(note.startswith(f"sub/{name}") and "inside the copy" in note for note in names["notes"]), (name, names)
        assert deps.pyproject(project(tmp_path / f"root-{name}", {"pyproject.toml": "->" + os.path.join(outside, "secret.toml")})) is None
    # setup.py's patterns are never followed outside the copy (an absolute one would list the whole disk).
    words = project(tmp_path / "words", {**mod, "setup.py": f"import os\nfrom setuptools import setup\nbase = os.getcwd()\n"
                                                            f"setup(install_requires=list(open(f'{outside}/{{base}}.cfg')))\n"})
    assert "secretname-cc" not in deps.declared_names(words)["names"]
    # A local path in a requirements file is taken from the folder pip runs in (the root), never from outside it.
    local = {**mod, "requirements.txt": "requests\n", "localpkg/setup.py": "from setuptools import setup\nsetup(name='l')\n"}
    assert deps.guess(project(tmp_path / "local", {**local, "requirements/dev.txt": "-e ./localpkg\n"}), ["pkg/mod.py"],
                      top=top)["requirements"] == ["simplejson"]
    found = deps.guess(project(tmp_path / "local-out", {**local, "requirements/dev.txt": "-e ../localpkg\n"}),
                       ["pkg/mod.py"], top=top)
    assert found["status"] == "skipped" and "../localpkg" in found["declarations_not_read"][0], found
    # A skipped guess names its real cause, not a note that does not stop it (extras are not installed).
    computed = project(tmp_path / "computed", {**mod, "reqs.lst": "attrs\n", "setup.py": (
        "from glob import glob\nfrom setuptools import setup\n\ndef get_requirements():\n    def clean(l):\n"
        "        return l.strip()\n    return [clean(l) for l in open('reqs.lst')]\n\n"
        "setup(name='x', extras_require={'fast': ['ujson']}, install_requires=get_requirements(),\n"
        "      data_files=[('share', glob('share/*'))])\n")})
    found = deps.guess(computed, ["pkg/mod.py"], top=top)
    assert found["status"] == "skipped" and "extras" not in found["declarations_not_read"][0], found
    assert "get_requirements() defines functions of its own" in found["reason"], found
    assert "lists folders (glob())" in found["declarations_not_read"][0], found


# --- the disk guard (run_aidev.Guard): an install may not fill the disk ------------------------------------------------
# An engineering run of the pilot's pull requests filled 18 GB with one pull request's install.  Every pip call of an install runs in a
# session of its own while the runner measures the install folder; past INSTALL_CAP the call's process group is
# killed, the folder removed, and the pull request runs with nothing installed.

def big_wheel(folder, megabytes):
    """bigdep-cc 1.0: one file of `megabytes` MiB of random bytes, which no compression shrinks, and a module long
    enough that pip spends seconds byte-compiling it once everything is unpacked, so that pip is still running when
    the folder is past the cap."""
    info = "bigdep_cc-1.0.dist-info"
    texts = {"bigdep_cc/__init__.py": "".join(f"v{i} = {i}\n" for i in range(300_000)),
             f"{info}/METADATA": "Metadata-Version: 2.1\nName: bigdep-cc\nVersion: 1.0\n",
             f"{info}/WHEEL": "Wheel-Version: 1.0\nGenerator: hand\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    with zipfile.ZipFile(os.path.join(folder, "bigdep_cc-1.0-py3-none-any.whl"), "w") as archive:
        with archive.open("bigdep_cc/blob.bin", "w", force_zip64=True) as handle:
            for _ in range(megabytes):
                handle.write(os.urandom(1 << 20))
        for path, text in texts.items():
            archive.writestr(path, text)
        archive.writestr(f"{info}/RECORD", "".join(f"{path},,\n" for path in ["bigdep_cc/blob.bin", *texts]) + f"{info}/RECORD,,\n")


def processes_naming(text):
    """The ids of the processes whose command line contains `text`."""
    found = []
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            with open(f"/proc/{pid}/cmdline", "rb") as handle:
                if text.encode() in handle.read():
                    found.append(int(pid))
        except OSError:
            pass
    return found


BIG = "import bigdep_cc\n\n\ndef bump(x: int) -> int:\n    return x + {}\n"


def test_an_install_past_the_cap_is_stopped_and_the_pull_request_runs_with_nothing_installed(parent, monkeypatch):
    wheels = os.path.join(parent, "wheels")
    os.makedirs(wheels)
    big_wheel(wheels, 48)
    # Nothing declares bigdep-cc: the changed file imports it, so the guess installs it, with --no-index --find-links.
    repo, base, head = committed(parent, {"pkg/__init__.py": "", "pkg/mod.py": BIG.format(1)}, {"pkg/mod.py": BIG.format(2)})
    runner = load_runner()
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"bigdep-cc"}))
    monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", wheels))
    monkeypatch.setattr(runner, "INSTALL_CAP", 16 << 20)
    monkeypatch.setattr(runner, "MEASURE_SECONDS", 0.1)
    from tq.claimcheck.prsource import PullRequest
    copy = os.path.join(parent, "clone-install-only")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = copy, base, head
    work = os.path.join(parent, "work-install-only")
    os.makedirs(work)
    sites, info = runner.install(pr, work, "auto", paths=["pkg/mod.py"])
    assert sites == [] and info["status"] == "too_large", info
    assert info["cap_bytes"] == 16 << 20 and info["size_bytes"] > 16 << 20 and info["peak_bytes"] >= info["size_bytes"], info
    assert info["killed"] is True, info                  # stopped while pip ran, not after it ended
    assert "--no-index" in info["command"] and info["command"].endswith("bigdep-cc"), info
    assert info["inferred"]["requirements"] == ["bigdep-cc"] and "packages" not in info, info
    assert not os.path.exists(os.path.join(work, "install")), os.listdir(work)       # the install folder is gone
    assert processes_naming(os.path.join(work, "install")) == []                     # and nothing of pip is left

    # The pull request still runs, with nothing installed: bigdep_cc gets a stand-in, and bump, which does not use it,
    # gets its result.
    record = run(runner, parent, repo, base, head, "auto", name="cap")
    assert record["status"] == "done" and record["install"]["status"] == "too_large", record
    [result] = record["functions"]
    assert result["qualname"] == "bump" and result["status"] == "counterexample", result


def test_the_guard_measures_what_du_counts_and_kills_the_whole_process_group(tmp_path, monkeypatch):
    runner = load_runner()
    folder = tmp_path / "install"
    folder.mkdir()
    (folder / "data").write_bytes(os.urandom(1 << 20))
    os.link(folder / "data", folder / "same-data")                        # a hard link: counted once
    outside = tmp_path / "outside"
    outside.write_bytes(os.urandom(4 << 20))
    os.symlink(outside, folder / "link")                                  # a link: not followed
    du = subprocess.run(["du", "-s", "-B1", str(folder)], capture_output=True, text=True)
    assert runner.allocated(str(folder)) == int(du.stdout.split()[0]), du.stdout
    assert 1 << 20 <= runner.allocated(str(folder)) < 2 << 20

    # A call whose child (in the same process group) outlives it: the guard kills the group, not only the call.
    monkeypatch.setattr(runner, "INSTALL_CAP", 4 << 20)
    monkeypatch.setattr(runner, "MEASURE_SECONDS", 0.1)
    marker = f"claimcheck-guard-{os.getpid()}"
    grow = ("import os, subprocess, sys, time\n"
            f"subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)', {marker!r}])\n"
            "with open(sys.argv[1], 'wb') as handle:\n"
            "    while True:\n"
            "        handle.write(os.urandom(1 << 20)); handle.flush(); time.sleep(0.05)\n")
    guard = runner.Guard(str(folder))
    with pytest.raises(runner.TooLarge) as stopped:
        guard.run([sys.executable, "-c", grow, str(folder / "grows")], timeout=120)
    assert stopped.value.killed and stopped.value.size > 4 << 20 and guard.peak >= stopped.value.size
    assert processes_naming(marker) == []
    # The timeout kills the group as well.
    os.remove(folder / "grows")
    with pytest.raises(subprocess.TimeoutExpired):
        runner.Guard(str(folder)).run([sys.executable, "-c", f"import subprocess, sys, time\nsubprocess.Popen([sys.executable, "
                                       f"'-c', 'import time; time.sleep(300)', {marker!r}])\ntime.sleep(300)\n"], timeout=1)
    assert processes_naming(marker) == []
    # A call that ends with the folder past the cap is stopped too (killed is false: it had ended).
    with pytest.raises(runner.TooLarge) as ended:
        runner.Guard(str(folder)).run([sys.executable, "-c", f"open({str(folder / 'big')!r}, 'wb').write(bytes(5 << 20))"],
                                      timeout=60)
    assert ended.value.killed is False and ended.value.size > 4 << 20


class Clock:
    """A clock for runner.time: sleep() moves it on."""
    def __init__(self):
        self.now, self.sleeps = 1000.0, []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def test_an_install_waits_for_room_on_the_disk_and_gives_up_after_an_hour(tmp_path, monkeypatch):
    runner = load_runner()
    needed = runner.INSTALL_CAP + runner.ROOM_MARGIN
    free = []

    def statvfs(path):
        assert path == str(tmp_path)
        return os.statvfs_result((4096, 4096, 0, 0, free.pop(0) if len(free) > 1 else free[0], 0, 0, 0, 0, 255))

    monkeypatch.setattr(runner.os, "statvfs", statvfs)
    # Room comes after three checks, ten seconds apart.
    clock = Clock()
    monkeypatch.setattr(runner, "time", clock)
    free[:] = [needed // 4096 - 1] * 3 + [needed // 4096]
    assert runner.wait_for_room(str(tmp_path)) == (True, 30.0)
    assert clock.sleeps == [10, 10, 10]
    # Room never comes: checked every ten seconds for an hour, then given up.
    clock = Clock()
    monkeypatch.setattr(runner, "time", clock)
    free[:] = [1]
    assert runner.wait_for_room(str(tmp_path)) == (False, 3600.0)
    assert clock.sleeps == [10] * 360
    # Room at once: no wait at all.
    free[:] = [needed // 4096]
    assert runner.wait_for_room(str(tmp_path)) == (True, 0)

    # An install with no room: status no_room, the seconds waited, nothing installed, and pip never started.
    monkeypatch.setattr(runner, "time", __import__("time"))
    monkeypatch.setattr(runner, "ROOM_CHECK_SECONDS", 0.05)
    monkeypatch.setattr(runner, "ROOM_WAIT_SECONDS", 0.2)
    started = []

    class Spy(subprocess.Popen):
        def __init__(self, command, *args, **kwargs):
            started.append(command)
            super().__init__(command, *args, **kwargs)

    monkeypatch.setattr(runner.subprocess, "Popen", Spy)
    free[:] = [7]
    pr = type("PR", (), {"dir": str(tmp_path / "missing"), "base": "0" * 40})()
    sites, info = runner.install(pr, str(tmp_path), "auto", paths=["pkg/mod.py"])
    assert sites == [] and info["status"] == "no_room", info
    assert 0.2 <= info["room_wait_seconds"] < 5 and info["free_bytes"] == 7 * 4096 and info["needed_bytes"] == needed, info
    assert started == [] and not os.path.exists(tmp_path / "install"), started
    assert info["peak_bytes"] == 0, info                  # every install record keeps the largest size measured
    # With room, but a base commit that cannot be checked out: copy_failed, also with the size measured.
    free[:] = [needed // 4096]
    sites, info = runner.install(pr, str(tmp_path), "auto", paths=["pkg/mod.py"])
    assert sites == [] and info["status"] == "copy_failed" and info["peak_bytes"] == 0, info


def test_installs_hold_a_shared_lock_from_the_room_check_to_their_end(tmp_path, monkeypatch):
    """Two installs that start together could each find room for one and then need room for two: an install holds
    the run's install lock from its check for room to its end, and the record keeps how long it waited for it."""
    import fcntl
    import threading
    import time
    runner = load_runner()
    lock = str(tmp_path / "install.lock")
    inside = []

    def fake(pr, work, setting, paths, torch_index):
        with open(lock) as handle:        # the lock is held while the install runs
            with pytest.raises(BlockingIOError):
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        inside.append(time.monotonic())
        return [], {"setting": setting, "status": "nothing_declared"}

    monkeypatch.setattr(runner, "_install", fake)
    holder = open(lock, "a")
    fcntl.flock(holder, fcntl.LOCK_EX)
    out = []
    thread = threading.Thread(target=lambda: out.append(runner.install(None, str(tmp_path), "auto", lock=lock)))
    started = time.monotonic()
    thread.start()
    time.sleep(0.5)
    assert inside == []                   # still waiting for the lock
    fcntl.flock(holder, fcntl.LOCK_UN)
    holder.close()
    thread.join(10)
    [(sites, info)] = out
    assert sites == [] and inside and inside[0] - started >= 0.5, (info, inside)
    assert info["lock_wait_seconds"] >= 0.4 and info["status"] == "nothing_declared", info
    # Released at the end: the next install takes it at once.
    sites, info = runner.install(None, str(tmp_path), "auto", lock=lock)
    assert info["lock_wait_seconds"] < 0.5, info
    # Without a lock (a test's direct call) or with stand-ins only, no lock is taken and nothing is recorded.
    monkeypatch.setattr(runner, "_install", lambda *args: ([], {"status": "nothing_declared"}))
    assert "lock_wait_seconds" not in runner.install(None, str(tmp_path), "auto")[1]


def test_a_guess_the_guard_stopped_counts_as_nothing_installed_on_a_guess(parent, monkeypatch):
    # The changed file imports tinydep_cc itself and bigdep_cc through a module of the project's own, so the guess
    # installs them in two pip calls, tinydep-cc first (deps.stages).  The second goes past the cap: the guard removes
    # the whole folder and the pull request runs with nothing installed, while the record still lists the first call.
    # summarize.py counts nothing of it as installed on a guess, and its verdicts as having imported none (with nothing
    # installed, a result gets no guessed_imports), not as "not known".
    wheels = os.path.join(parent, "wheels")
    os.makedirs(wheels)
    wheel(wheels)
    big_wheel(wheels, 8)
    mod = ("import tinydep_cc\nfrom .heavy import big\n\n\n"
           "def bump(x: int) -> int:\n    return tinydep_cc.double(x) + {}\n")
    repo, base, head = committed(parent, {"pkg/__init__.py": "", "pkg/heavy.py": "import bigdep_cc as big\n",
                                          "pkg/mod.py": mod.format(1)}, {"pkg/mod.py": mod.format(2)})
    runner = load_runner()
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"tinydep-cc", "bigdep-cc"}))
    monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", wheels))
    monkeypatch.setattr(runner, "INSTALL_CAP", 4 << 20)
    monkeypatch.setattr(runner, "MEASURE_SECONDS", 0.1)
    sites, info = install_only(runner, parent, repo, base, head, "stopped")
    assert sites == [] and info["status"] == "too_large" and info["command"].endswith("bigdep-cc"), info
    assert [step["requirements"] for step in info["inferred"]["installs"]] == [["tinydep-cc"]], info
    assert "installed_modules" not in info["inferred"], info
    summary = load_runner(SUMMARIZE)
    result = {"status": "counterexample", "tier": "A"}
    record = {"id": 1, "status": "done", "install": info, "functions": [result]}
    assert summary.installed_on_a_guess(record) == [] and summary.imported_a_guess(result, record) is False
    whole = summary.summarize([1], {1: {"tier": "A"}}, [record])
    guessed = whole["installed_on_a_guess"]
    assert guessed["pull_requests"] == 0, guessed
    assert guessed["function_verdicts"] == {"total": 1, "imported_a_guess": 0, "not_known": 0}, guessed
    every = {"count": 1, "of": 1, "share": 1.0}
    assert guessed["kc1"] == {"as_written": every, "without_those_verdicts": every}, guessed
    assert whole["funnel_by_install"]["too_large"]["reach_a_verdict"] == 1, whole["funnel_by_install"]


# --- PyTorch's index of builds for the CPU alone -------------------------------------------------------------------
# Every pip install gets it as an extra index (--torch-index cpu, the default), checked once per install; tests point
# it at local servers, so none of them reaches the network.

class Index:
    """A package index on a local port: `pages` ({path: bytes}) answer 200, every other path `status`.  `seen` holds
    the paths asked for, in order."""

    def __init__(self, status=404, pages=None):
        import http.server
        import threading
        seen, pages = [], pages or {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                body = pages.get(self.path, b"")
                self.send_response(200 if self.path in pages else status)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        self.seen = seen
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


def closed_port():
    """A local port that nothing listens on."""
    import socket
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_the_check_that_pytorchs_index_answers():
    from tq.claimcheck import deps
    answering, failing, port = Index(status=403), Index(status=503), closed_port()
    link = f'<a href="http://127.0.0.1:{port}/whl/cpu/torch-1.0-py3-none-any.whl#sha256=00">torch</a>'.encode()
    files_elsewhere = Index(pages={"/whl/cpu/torch/": link})
    try:
        # PyTorch's index answers 403 for a project it does not have, and pip asks once for such a page: it answers.
        assert deps.index_answers(answering.url + "/whl/cpu") == "" and answering.seen == ["/whl/cpu/torch/"]
        # A 5xx answer, which pip retries five times for every project, and no answer at all do not count.
        assert "503" in deps.index_answers(failing.url + "/whl/cpu")
        assert "refused" in deps.index_answers(f"http://127.0.0.1:{port}/whl/cpu").lower()
        # The pages answer but the host the wheels are on does not: pip could not download them.
        why = deps.index_answers(files_elsewhere.url + "/whl/cpu")
        assert "refused" in why.lower() and files_elsewhere.seen == ["/whl/cpu/torch/"], why
    finally:
        for index in (answering, failing, files_elsewhere):
            index.close()
    # Given only to an install that names torch, torchvision or torchaudio, where no index is configured; checked
    # once, at the first pip call that would get it, and never for one that reads no index.
    checked = []
    plain = {"PIP_CONFIG_FILE": os.devnull}
    index = deps.TorchIndex("cpu", check=lambda url: checked.append(url) or "")
    assert index.options([], plain, ["numpy", "torchmetrics"]) == [] and index.options([], plain) == [] and checked == []
    assert index.options(["--no-index"], plain, ["torch"]) == [] == index.options([], dict(plain, PIP_NO_INDEX="true"), ["torch"])
    assert checked == []
    assert index.options([], dict(plain, PIP_NO_INDEX="0"), ["torch==2.16.0"]) == ["--extra-index-url", deps.TORCH_INDEXES["cpu"]]
    assert index.options([], plain, ["numpy", "TorchVision>=0.2"]) == ["--extra-index-url", deps.TORCH_INDEXES["cpu"]]
    assert checked == [deps.TORCH_INDEXES["cpu"]] and index.record() == {"torch_index": "cpu", "torch_index_used": True}
    configured = deps.TorchIndex("cpu", check=lambda url: 1 / 0)
    assert configured.options([], dict(plain, PIP_INDEX_URL="https://mirror.example.invalid/simple"), ["torch"]) == []
    assert configured.options(["--index-url", "https://mirror.example.invalid/simple"], plain, ["torch"]) == []
    assert configured.record() == {"torch_index": "cpu", "torch_index_used": False,
                                   "torch_index_configured": "the install names an index"}
    silent = deps.TorchIndex("cpu", check=lambda url: "URLError: refused")
    assert silent.options([], plain, ["torch"]) == [] and silent.record() == {
        "torch_index": "cpu", "torch_index_used": False, "torch_index_unreachable": "URLError: refused"}
    assert deps.TorchIndex("pypi", check=lambda url: 1 / 0).options([], plain, ["torch"]) == []
    with pytest.raises(ValueError):
        deps.TorchIndex("cuda")


def install_only(runner, parent, repo, base, head, name, **options):
    """runner.install on a fresh clone of `repo`, as run_pr calls it, for the changed file pkg/mod.py."""
    from tq.claimcheck.prsource import PullRequest
    copy = os.path.join(parent, f"clone-{name}")
    subprocess.run(["git", "clone", "-q", "--no-checkout", repo, copy], check=True)
    pr = PullRequest("owner", "repo", 1, parent)
    pr.dir, pr.base, pr.head = copy, base, head
    work = os.path.join(parent, f"work-{name}")
    os.makedirs(work)
    return runner.install(pr, work, "auto", paths=["pkg/mod.py"], **options)


TWO = "import tinydep_cc\nimport otherdep_cc\n\n\ndef bump(x: int) -> int:\n    return tinydep_cc.double(x) + {}\n"


def test_a_pip_call_that_names_torch_gets_pytorchs_index_when_it_reads_one_and_the_index_answers(parent, monkeypatch):
    from tq.claimcheck import deps
    # tinydep-cc is declared (its wheel in a folder of the repository that requirements.txt names); otherdep-cc is
    # declared nowhere and the changed file imports it, so the guess installs it, in a second pip call.
    os.makedirs(os.path.join(parent, "repo", "vendor"))
    wheel(os.path.join(parent, "repo", "vendor"))
    wheels = os.path.join(parent, "wheels")
    os.makedirs(wheels)
    other = os.path.join(wheels, "otherdep_cc-1.0-py3-none-any.whl")
    with zipfile.ZipFile(wheel(wheels)) as source, zipfile.ZipFile(other, "w") as target:
        for item in source.namelist():   # tinydep-cc's wheel renamed
            target.writestr(item.replace("tinydep_cc", "otherdep_cc"),
                            source.read(item).decode().replace("tinydep_cc", "otherdep_cc").replace("tinydep-cc", "otherdep-cc"))
    os.remove(os.path.join(wheels, "tinydep_cc-1.0-py3-none-any.whl"))
    repo, base, head = committed(parent, {"requirements.txt": "--find-links vendor\ntinydep-cc==1.0\n", "pkg/__init__.py": "",
                                          "pkg/mod.py": TWO.format(1)}, {"pkg/mod.py": TWO.format(2)})
    runner = load_runner()
    main, torch = Index(), Index()    # PyPI's stand-in, and PyTorch's: both answer 404 to everything
    monkeypatch.setitem(deps.TORCH_INDEXES, "cpu", torch.url + "/whl/cpu")
    monkeypatch.setattr(runner, "TOP_PROJECTS", frozenset({"otherdep-cc"}))
    monkeypatch.setattr(runner, "PROXY_VARIABLES", (*runner.PROXY_VARIABLES, "PIP_INDEX_URL", "PIP_NO_INDEX"))
    monkeypatch.setenv("PIP_INDEX_URL", main.url + "/simple")
    commands = []

    class Spy(subprocess.Popen):
        def __init__(self, command, *args, **kwargs):
            if "pip" in command and "--target" in command:
                commands.append(list(command))
            super().__init__(command, *args, **kwargs)

    monkeypatch.setattr(runner.subprocess, "Popen", Spy)
    try:
        # Neither install names torch (and PIP_INDEX_URL is set): neither gets PyTorch's index, nor is it checked.
        monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--find-links", wheels))
        sites, info = install_only(runner, parent, repo, base, head, "plain")
        assert info["status"] == "installed" and len(commands) == 2, info
        assert torch.seen == [] and not any("--extra-index-url" in c for c in commands), commands
        assert info["torch_index_used"] is False and "torch_index_unreachable" not in info, info
        # Both pip calls named torch, with no index configured (the stand-ins here: pip's rules are set aside): both
        # get PyTorch's index, checked once before the first.
        del torch.seen[:], main.seen[:], commands[:]
        monkeypatch.setattr(deps, "wants_torch", lambda *args, **kwargs: True)
        monkeypatch.setattr(deps, "configured_index", lambda *args, **kwargs: "")
        sites, info = install_only(runner, parent, repo, base, head, "cpu")
        assert info["status"] == "installed" and info["inferred"]["requirements"] == ["otherdep-cc"], info
        assert len(commands) == 2 and all(c[c.index("--extra-index-url") + 1] == torch.url + "/whl/cpu" for c in commands)
        assert torch.seen == ["/whl/cpu/torch/", "/whl/cpu/tinydep-cc/", "/whl/cpu/otherdep-cc/"], torch.seen
        assert sorted(main.seen) == ["/simple/otherdep-cc/", "/simple/tinydep-cc/"], main.seen
        assert info["torch_index"] == "cpu" and info["torch_index_used"] is True and "torch_index_unreachable" not in info
        # Where each installed wheel came from (pip's --report): here, the two local folders.
        assert sorted(info["installed_from"]) == ["otherdep-cc==1.0", "tinydep-cc==1.0"], info
        assert info["installed_from"]["otherdep-cc==1.0"] == "file://" + other, info
        assert info["installed_from"]["tinydep-cc==1.0"].startswith("file://") and \
            info["installed_from"]["tinydep-cc==1.0"].endswith("/vendor/tinydep_cc-1.0-py3-none-any.whl"), info
        assert not [name for name in os.listdir(os.path.join(parent, "work-cpu", "install", "home")) if "report" in name]

        # pip reads no index (--no-index, PIP_NO_INDEX): PyTorch's is neither checked nor given, and nothing is fetched.
        del torch.seen[:], main.seen[:], commands[:]
        monkeypatch.setenv("PIP_NO_INDEX", "1")
        monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--no-index", "--find-links", wheels))
        sites, info = install_only(runner, parent, repo, base, head, "no-index")
        assert info["status"] == "installed" and len(commands) == 2, info
        assert torch.seen == [] and main.seen == [] and not any("--extra-index-url" in c for c in commands)
        assert info["torch_index_used"] is False and "torch_index_unreachable" not in info, info
        assert sorted(info["installed_from"]) == ["otherdep-cc==1.0", "tinydep-cc==1.0"], info

        # --torch-index pypi: PyPI alone.
        del torch.seen[:], main.seen[:], commands[:]
        monkeypatch.delenv("PIP_NO_INDEX")
        monkeypatch.setattr(runner, "INFER_PIP_OPTIONS", ("--find-links", wheels))
        sites, pypi = install_only(runner, parent, repo, base, head, "pypi", torch_index="pypi")
        assert pypi["status"] == "installed" and torch.seen == [] and len(main.seen) == 2, pypi
        assert not any("--extra-index-url" in c for c in commands) and pypi["torch_index"] == "pypi", pypi
    finally:
        main.close()
        torch.close()

    # PyTorch's index does not answer (a closed port): the install goes on without it, exactly as with pypi, rather
    # than wait for pip's retries (five for each project's page), and the record says why.
    del commands[:]
    monkeypatch.setitem(deps.TORCH_INDEXES, "cpu", f"http://127.0.0.1:{closed_port()}/whl/cpu")
    main = Index()
    monkeypatch.setenv("PIP_INDEX_URL", main.url + "/simple")
    try:
        sites, closed = install_only(runner, parent, repo, base, head, "closed")
    finally:
        main.close()
    assert closed["torch_index"] == "cpu" and closed["torch_index_used"] is False, closed
    assert "refused" in closed["torch_index_unreachable"].lower(), closed
    assert len(commands) == 2 and not any("--extra-index-url" in c for c in commands), commands
    same = ("status", "requirements", "declared_in", "packages", "not_installed", "requirement_sources")
    assert {k: closed[k] for k in same} == {k: pypi[k] for k in same}, (closed, pypi)
    assert closed["inferred"]["installs"] == pypi["inferred"]["installs"], (closed, pypi)
    assert sorted(closed["installed_from"]) == sorted(pypi["installed_from"]), (closed, pypi)
