"""Claim Check as a GitHub Action step (see action.yml at the repository root).

  python -m tq.claimcheck.action check     # the check step: runs the pull request's code (sandboxed), holds no token
  python -m tq.claimcheck.action comment   # the comment step: posts or updates one comment, runs no code

The check step reads the pull request from $GITHUB_EVENT_PATH, decides whether its title or
description claims unchanged behavior, and runs `tq claim-check` on the pull request's own commits
(merge base to head).  It writes the report to the job summary and sets the step outputs `verdict`,
`report`, `repro-dir` and `exit-code`; it exits 0 itself, so that the steps after it can upload the
repro scripts and comment before the action's last step sets the status.

Before the check, the step installs the project's dependencies (`install: auto`), so that code which
uses them runs for real instead of against stand-ins; installed packages run inside the sandbox too.
The install runs outside the sandbox, so it works on a copy of the base branch's files at its tip:
the pull request's own files (its requirements, its setup.py) take no part in it.  Not the merge
base: whoever cuts the branch chooses that, and could point it at any commit in the base branch's
history.  Like any CI install, it runs the dependencies' own install code, as your CI already trusts
them.  Packages that the changed files (the modified Python files other than tests, as for the study's
runner) import there but that nothing declares (tq/claimcheck/deps.py, guess) are a guess, so they get
what the code under test gets: wheels only, an environment without credentials, and a folder of their
own that only the sandbox imports from (install_inferred).  A guess never names a project that the
repository declares anywhere; one can still come in as a requirement of a guessed package, and then counts as
installed on a guess (it is in guessed.json, so its runs are graded as below).  Nor is anything guessed
when the install of what the project declares failed: that install is all or nothing, so the versions it would
have brought in are unknown, and a guess could bring in another.  What a guess installed comes at its newest
version, which may not be the one the project's users run: the step lists it in guessed.json and hands that to
the check (--guessed), so that a counterexample whose runs imported one of those packages is graded at most
tier B, with a caveat that names it.
(On the `pull_request` event GitHub runs the pull request's own copy of the workflow file, so
a pull request can change any step, this one included; that is why GitHub gives runs for fork pull
requests a read-only token and no secrets, and can hold them for a maintainer's approval.)

Every Python process here starts outside the checkout (the action's steps change to $RUNNER_TEMP and
set PYTHONSAFEPATH), so that a module the pull request adds at the repository root (json.py,
tarfile.py, tq/) cannot stand in for one these processes import.

The code under test runs in Claim Check's sandbox.  The sandbox's operating-system layers (a separate
user, `nobody`, no network, namespaces, a memory cgroup, private folders, Landlock) need root.
GitHub-hosted runners run jobs as an ordinary user with passwordless sudo, so by default
(`sandbox: auto`) the check runs through sudo when it can.  The token used for commenting is never in
the check step's environment.

Only `pull_request` events are supported, never `pull_request_target`: that event runs with a
write token and secrets in reach, and running a pull request's code there would hand both to it.
"""
import ast
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from . import deps
from .deps import REQUIREMENTS, failure_line, pyproject, scrub  # noqa: F401  (the Action's names for them)

MARKER = "<!-- mainprise-claim-check -->"
COMMENT_LIMIT = 65000            # GitHub refuses comments longer than 65536 characters
INSTALL_SECONDS = 900            # the install of what the project declares and of what its code imports, together
INFER_MIN_SECONDS = 30           # the install of imports nobody declared needs at least this much time left
NO_INSTALL = ("", "none", "false", "no", "off")
PIP_QUIET = "--disable-pip-version-check"   # else pip's upgrade notice can be the last line of a failed install
# What the install of imports nobody declared may see of the environment: how to reach the network, nothing else.
NETWORK_VARIABLES = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy",
                     "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "PIP_CERT")
TOP_PROJECTS = None              # deps.top_projects() (the vendored list); a test may give a smaller set
INFER_PIP_OPTIONS = ()           # more pip options for that install: tests pass --no-index and --find-links


def env(name, default=""):
    value = os.environ.get(name)
    return default if value is None or value == "" else value


def set_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    with open(path, "a", encoding="utf-8") as handle:
        if "\n" in value:
            handle.write(f"{name}<<CLAIMCHECK_EOF\n{value}\nCLAIMCHECK_EOF\n")
        else:
            handle.write(f"{name}={value}\n")


def add_summary(text):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(text.rstrip("\n") + "\n\n")


def notice(kind, text):
    print(f"::{kind}::{text}", flush=True)


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)


def have_commit(repo, sha):
    return git(repo, "cat-file", "-e", f"{sha}^{{commit}}").returncode == 0


def pull_request_commits(repo, base_sha, head_sha):
    """(old, head, note): the merge base of the pull request and its head, fetching what a shallow
    checkout lacks.  The merge base, not the base branch's tip, is the version the pull request
    changes: comparing with the tip would count the base branch's newer commits as the pull request's."""
    missing = [sha for sha in (base_sha, head_sha) if not have_commit(repo, sha)]
    if missing:
        git(repo, "fetch", "--no-tags", "--quiet", "--depth=1", "origin", *missing)
    if not have_commit(repo, head_sha):
        return None, None, f"the pull request's head commit {head_sha[:12]} could not be fetched"
    found = git(repo, "merge-base", base_sha, head_sha)
    if found.returncode != 0 and git(repo, "rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        git(repo, "fetch", "--no-tags", "--quiet", "--unshallow", "origin")
        found = git(repo, "merge-base", base_sha, head_sha)
    if found.returncode == 0 and found.stdout.strip():
        return found.stdout.strip(), head_sha, ""
    if have_commit(repo, base_sha):
        return base_sha, head_sha, ("no merge base was found, so the comparison is with the base branch's tip; changes made "
                                    "there since the pull request branched off count as the pull request's")
    return None, None, f"the base commit {base_sha[:12]} could not be fetched"


def passwordless_sudo():
    if not shutil.which("sudo"):
        return False
    try:
        return subprocess.run(["sudo", "-n", "true"], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def isolation_plan(mode):
    """("root" | "sudo" | "user", sentence for the report)."""
    if os.geteuid() == 0:
        return "root", ""
    if mode in ("auto", "root") and passwordless_sudo():
        return "sudo", ""
    weaker = ("The runner gave no root access, so the code ran as the runner's own user, without a private network "
              "namespace or the sandbox's other operating-system layers: the checker's audit hook still refused network "
              "access and file writes made from Python, but code written to get past it could have, and installed "
              "packages were replaced by stand-ins (compiled code in a package is beyond the audit hook). It still ran "
              "with resource limits (a file-size limit of zero among them) and no inherited environment.")
    return "user", weaker


def install_pyproject(root):
    """pyproject.toml at the root as the install reads it: parsed as it is, a byte-order mark and all (pip's own
    reader refuses one too), with no size limit; None when it cannot be parsed, or when it is not a file inside the
    copy (a link that leads outside it)."""
    if deps.inside(root, "pyproject.toml") is None:
        return None
    import tomllib
    try:
        with open(os.path.join(root, "pyproject.toml"), "rb") as handle:
            return tomllib.load(handle)
    except (OSError, ValueError, RecursionError, MemoryError):   # TOMLDecodeError and UnicodeDecodeError are ValueErrors
        return None


def install_command(setting, root, extra=()):
    """The command that installs the project's dependencies before the check, or None.  `extra`: more options for
    pip (PyTorch's index, TorchIndex.options, for an install that names torch), given to the commands of `auto` only.

    auto: requirements.txt (or requirements/base.txt and the like) if there is one; else the
    dependencies listed in pyproject.toml, each passed to pip as it is written; else, for a project
    that declares a build (setup.py, setup.cfg, or a pyproject.toml build system), `pip install .`,
    which works the dependencies out by running the build, as your CI does.  A dependency list with
    nothing pip could install from it (empty, or options alone such as "--pre", which pip refuses
    without a requirement) installs nothing.  Installing the project itself is harmless: its own
    modules are always taken from the versions under test, never from site-packages.  Any other
    setting except "none" is a shell command."""
    setting = (setting or "").strip()
    if setting.lower() in NO_INSTALL:
        return None
    if setting.lower() != "auto":
        return ["bash", "-c", setting]
    for name in REQUIREMENTS:
        if os.path.isfile(os.path.join(root, name)):
            return [sys.executable, "-m", "pip", "install", PIP_QUIET, *extra, "-r", name]
    data = install_pyproject(root) or {}
    project = data.get("project") if isinstance(data.get("project"), dict) else {}
    dependencies = project.get("dependencies")
    if isinstance(dependencies, list) and "dependencies" not in (project.get("dynamic") or []):
        dependencies = [d for d in dependencies if isinstance(d, str) and d.strip()]
        installs = [d for d in dependencies if not d.strip().startswith("-")
                    or re.match(r"\s*(-e|--editable|-r|--requirement)\b", d)]
        return [sys.executable, "-m", "pip", "install", PIP_QUIET, *extra, *dependencies] if installs else None
    if "build-system" in data or any(os.path.isfile(os.path.join(root, n)) for n in ("setup.py", "setup.cfg")):
        return [sys.executable, "-m", "pip", "install", PIP_QUIET, *extra, "."]
    return None


def base_files(repo, commit):
    """(a temporary copy of the files at `commit` without .git, ""), or (None, why git could not give one)."""
    import tarfile
    target = tempfile.mkdtemp(prefix="claim-check-base-")

    def keep(member, path):
        # A link that points outside the copy (a committed virtualenv's python -> /usr/bin/python3) is
        # left out rather than failing the whole copy.
        try:
            return tarfile.data_filter(member, path)
        except tarfile.FilterError:
            return None

    # No smudge filters: with git-lfs set up system-wide, `git archive` would download every large file
    # (and fail without credentials). The install needs only the small files that declare dependencies.
    command = ["git", "-c", "filter.lfs.smudge=", "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false",
               "-C", repo, "archive", "--format=tar", commit]
    with tempfile.TemporaryFile() as errors:
        try:
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors,
                                  env={**os.environ, "GIT_LFS_SKIP_SMUDGE": "1"}) as archive:
                with tarfile.open(fileobj=archive.stdout, mode="r|") as tar:
                    tar.extractall(target, filter=keep)
            if archive.returncode != 0:
                errors.seek(0)
                lines = [line for line in errors.read().decode("utf-8", "replace").splitlines() if line.strip()]
                raise OSError(f"git archive exited with status {archive.returncode}" + (f": {lines[-1][:200]}" if lines else ""))
        except (OSError, tarfile.TarError) as error:
            shutil.rmtree(target, ignore_errors=True)
            return None, scrub(str(error))
    return target, ""


def install_base_dependencies(setting, repo, commit, paths=(), torch_index="cpu"):
    """Install the dependencies that `commit` (the base branch's tip) declares, from a copy of its files, and
    with `install: auto` the packages that the changed files `paths` import there but nothing declares
    (install_inferred).  The install runs outside the sandbox, so the pull request's own files take no part
    in it.  A pip install that names torch, torchvision or torchaudio gets PyTorch's index of builds for the CPU
    alone as an extra index (`torch_index` "cpu", deps.TorchIndex: never where the workflow configured an index of
    its own, checked once, and left out when it does not answer), unless `torch_index` is "pypi".
    Returns (notes for the report, a folder of packages for the sandbox to import from or None)."""
    started = time.monotonic()
    setting = (setting or "").strip()
    if setting.lower() in NO_INSTALL:
        return [], None
    infer = setting.lower() == "auto" and bool(paths)
    if setting.lower() == "auto" and not infer:
        declared = git(repo, "ls-tree", "--name-only", commit, "--", *REQUIREMENTS, "pyproject.toml", "setup.py", "setup.cfg")
        if declared.returncode == 0 and not declared.stdout.strip():
            return [], None   # nothing declares dependencies: no copy needed
    base, why = base_files(repo, commit)
    if base is None:
        return [("The base branch's files could not be copied" + (f" ({why})" if why else "") + ", so the project's "
                 "dependencies were not installed and packages that were not already installed were replaced by "
                 "stand-ins.")], None
    index = deps.TorchIndex(torch_index)
    try:
        failure = install_dependencies(setting, base, index)
        notes = [failure] if failure else []
        folder = None
        if infer:
            note, folder = install_inferred(base, paths, INSTALL_SECONDS - (time.monotonic() - started),
                                            declared_failed=bool(failure), index=index)
            notes += [note] if note else []
        if index.why:
            print(f"Claim Check: PyTorch's index of builds for the CPU alone did not answer ({index.why}), so the "
                  "installs used PyPI alone, as with torch-index: pypi.", flush=True)
        return notes, folder
    finally:
        shutil.rmtree(base, ignore_errors=True)


def changed_code(repo, old, head):
    """The files whose imports a guess reads: the pull request's modified Python files that are not tests, the
    study's runner's rule (deps.modified_code), so that the Action and the runner guess from the same files."""
    listed = git(repo, "diff", "--name-status", "--no-renames", old, head)
    return deps.modified_code(line.partition("\t")[::2] for line in listed.stdout.splitlines()) if listed.returncode == 0 else []


def install_inferred(base, paths, seconds, declared_failed=False, index=None):
    """Install the distributions of modules that the changed files (as they are in the copy `base`), and the
    project's own modules they import, use but that neither the project declares nor this Python has
    (deps.guess, as the study's runner does: only distributions among the most-downloaded PyPI projects, never one
    the project declares anywhere, and none at all when its declarations cannot all be read).  Only from wheels, so that no
    package's code runs while it is installed, with an environment that holds no credentials (how to reach the
    network only, and no pip configuration files), into a new folder that only the sandbox imports from, after
    the packages this Python already has: .pth files there are never run and nothing outside the sandbox
    imports from it.  With `declared_failed` (the install of what the project declares failed: pip installs all
    of it or none of it, so the versions it would have brought in are unknown), nothing is installed, and the note
    names what was not.  `index`: the deps.TorchIndex whose options each pip call gets.  Returns (a note for the
    report or "", the folder or None)."""
    from .engine import import_paths
    folders = import_paths(exclude=[env("GITHUB_WORKSPACE", os.getcwd())])
    try:
        found = deps.guess(base, paths, present_in=folders, top=TOP_PROJECTS)
    except Exception as error:   # a defect here must cost only this guess, never the check
        return f"Packages that the changed code imports were not looked for ({type(error).__name__}).", None
    wanted = found.get("requirements") or []
    if declared_failed and wanted:
        found = deps.skip(found, "the install of the project's declared dependencies failed")
        names = ", ".join(f"`{name}`" for name in found.get("not_guessed") or [])
        return (f"Packages that the changed code imports and the project does not declare ({names}) were not installed: "
                "the install of the project's declared dependencies failed, so the versions it would have brought in "
                "are unknown, and a guessed version could differ from them; they were replaced by stand-ins."), None
    if found.get("status") == "skipped":
        names = ", ".join(f"`{name}`" for name in found.get("not_guessed") or [])
        if not names:
            return (f"Packages that the changed code imports were not looked for: {found.get('reason')}; packages that "
                    "were not installed were replaced by stand-ins."), None
        return (f"Packages that the changed code imports and the project does not declare ({names}) were not installed: "
                "the project declares dependencies in a form that could not be read in full without running its build, "
                "or in a file that could not be read, and a guessed version could differ from one it pins; they were "
                "replaced by stand-ins."), None
    if not wanted:
        return "", None
    names = ", ".join(f"`{name}`" for name in wanted)
    if seconds < INFER_MIN_SECONDS:
        return (f"The changed code imports packages that the project does not declare ({names}); no time was left to "
                "install them, so they were replaced by stand-ins."), None
    # The sandbox's user (nobody) must reach the folder: the system's shared temporary folder, which every user
    # can pass through, rather than one under the runner's home.
    folder = tempfile.mkdtemp(prefix="claim-check-packages-", dir="/tmp" if os.path.isdir("/tmp") else None)
    os.chmod(folder, 0o755)
    home = tempfile.mkdtemp(prefix="claim-check-pip-")
    environment = {"PATH": os.environ.get("PATH") or "/usr/local/bin:/usr/bin:/bin", "HOME": home, "TMPDIR": home,
                   "LANG": "C.UTF-8", "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_CONFIG_FILE": os.devnull,
                   **{name: os.environ[name] for name in NETWORK_VARIABLES if os.environ.get(name)}}
    constraints = os.path.join(home, "constraints.txt")
    deadline = time.monotonic() + seconds
    print(f"Claim Check: installing packages that the changed code imports and the project does not declare: "
          f"{', '.join(wanted)}", flush=True)

    def pip(requirements):
        left = deadline - time.monotonic()
        command = [sys.executable, "-m", "pip", "install", PIP_QUIET, "--no-input", "--no-warn-script-location",
                   "--only-binary=:all:", "--target", folder, "-c", constraints,
                   *(index.options(INFER_PIP_OPTIONS, environment, requirements) if index else ()), *INFER_PIP_OPTIONS,
                   *requirements]
        if left < 5:
            raise subprocess.TimeoutExpired(command, 0)
        return subprocess.run(command, cwd=home, env=environment, capture_output=True, text=True, timeout=left, umask=0o022)

    failed, groups, number = [], deps.stages(found), 0
    try:
        for number, group in enumerate(groups):
            # What the changed files import themselves first, then the rest (deps.stages).  What this Python has
            # comes first on the sandbox's path, then what is in the folder by then, so what pip adds must fit them.
            with open(constraints, "w", encoding="utf-8") as handle:
                handle.write("".join(f"{name}=={version}\n" for name, version in
                                     sorted(deps.versions([*folders, folder]).items())))
            if deadline - time.monotonic() < INFER_MIN_SECONDS:
                failed += [f"{name}: no time was left" for rest in groups[number:] for name in rest]
                break
            try:
                failed += deps.install_wheels(pip, group)[0]
            except subprocess.TimeoutExpired:
                failed += [f"{name}: the install's limit was reached" for rest in groups[number:] for name in rest]
                break
    except OSError as error:   # pip could not start, or the disk is full: this group and those after it
        reached = {line.split(":")[0] for line in failed}
        failed += [f"{name}: {scrub(str(error))}" for rest in groups[number:] for name in rest if name not in reached]
    finally:
        shutil.rmtree(home, ignore_errors=True)
    missing = [line.split(":")[0] for line in failed]
    done = [name for name in wanted if name not in missing]
    parts = []
    if done:
        parts.append("Packages that the changed code imports and the project does not declare were installed from wheels "
                     "for the check (" + ", ".join(f"`{name}`" for name in done) + "); they may not be the versions the "
                     "project uses.")
    if missing:
        parts.append("Not installed, so replaced by stand-ins: " + ", ".join(f"`{name}`" for name in missing) + ".")
    if not done:
        shutil.rmtree(folder, ignore_errors=True)
        folder = None
    return " ".join(parts), folder


def project_name(root):
    """The project's distribution name: from pyproject.toml, setup.cfg, or a literal name= in setup.py."""
    project = (pyproject(root) or {}).get("project")
    if isinstance(project, dict) and isinstance(project.get("name"), str) and project["name"].strip():
        return project["name"].strip()
    import configparser
    config = configparser.ConfigParser(interpolation=None)
    try:
        config.read(os.path.join(root, "setup.cfg"), encoding="utf-8")
        name = config.get("metadata", "name", fallback="").strip()
        if name:
            return name
    except (configparser.Error, OSError, ValueError):
        pass
    try:
        with open(os.path.join(root, "setup.py"), encoding="utf-8") as handle:
            tree = ast.parse(handle.read())
    except (OSError, SyntaxError, ValueError, RecursionError, MemoryError):
        return None
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for keyword in node.keywords:
                if keyword.arg == "name" and isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, str):
                    return keyword.value.value
    return None


def pretend_version(root):
    """The setuptools-scm variable that gives the project itself a version, for `pip install .` in a copy
    without .git (setuptools-scm and hatch-vcs read the version from git, and the installed copy's version
    does not matter: the project's own modules always come from the versions under test).  Only for the
    project: the generic SETUPTOOLS_SCM_PRETEND_VERSION would give every dependency pip builds from
    source version 0 too, and pip then discards it as inconsistent with its file name."""
    name = project_name(root)
    if not name:
        return {}
    return {"SETUPTOOLS_SCM_PRETEND_VERSION_FOR_" + re.sub(r"[-_.]+", "-", name).replace("-", "_").upper(): "0"}


def outside_workspace(pythonpath):
    """PYTHONPATH without entries inside the checkout (or relative to wherever a process starts): they
    would put the pull request's files ahead of the standard library in processes outside the sandbox."""
    workspace = os.path.realpath(env("GITHUB_WORKSPACE", os.getcwd()))
    keep = [entry for entry in (pythonpath or "").split(os.pathsep)
            if entry and os.path.isabs(entry) and not (os.path.realpath(entry) + os.sep).startswith(workspace + os.sep)]
    return os.pathsep.join(keep)


def install_dependencies(setting, root, index=None):
    """Run the install command, if any, in `root`.  Returns a note for the report when it did not work, else "".
    The commands of `auto` get the options of `index` (a deps.TorchIndex); a command of the workflow's own runs
    as it is written."""
    command = install_command(setting, root)
    if command is None:
        return ""
    custom = command[0] == "bash"
    if not custom and index is not None:   # (PyTorch's index only for an install that names torch: deps.TorchIndex)
        command = install_command(setting, root, index.options(environment=os.environ, requirements=command[5:], root=root))
    # A command from the workflow can hold a secret (a private index URL with its token): the report, which
    # becomes a pull request comment, names it only as the `install` command.
    shown = scrub(" ".join(["pip", *[c for c in command[3:] if c != PIP_QUIET]])) if not custom else ""
    what = "The `install` command" if custom else f"Installing the project's dependencies (`{shown}`)"
    print(f"Claim Check: installing the project's dependencies: {shown or 'the install command'}", flush=True)
    environment = {**os.environ, "PIP_DISABLE_PIP_VERSION_CHECK": "1"}
    pythonpath = outside_workspace(environment.pop("PYTHONPATH", ""))
    if pythonpath:
        environment["PYTHONPATH"] = pythonpath
    if not custom and command[-1] == ".":
        environment.update(pretend_version(root))
    try:
        done = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=INSTALL_SECONDS, env=environment)
    except subprocess.TimeoutExpired:
        return (f"{what} took longer than {INSTALL_SECONDS // 60} minutes and was stopped, so packages that were not "
                "installed were replaced by stand-ins.")
    except OSError as error:
        return f"{what} could not be run ({scrub(str(error))}), so packages that were not installed were replaced by stand-ins."
    output = (done.stdout or "") + (done.stderr or "")
    print(output[-4000:], flush=True)
    if done.returncode != 0:
        last = failure_line(output)
        return (f"{what} failed with exit status {done.returncode}" + (f" ({last.replace('`', chr(39))})" if last else "")
                + ", so packages that were not installed were replaced by stand-ins.")
    return ""


def verdict_of(results, fail_on):
    from .cli import failing
    if any(failing(r, fail_on if fail_on in ("A", "B") else "A") for r in results):
        return "contradicted"
    if any(r.get("status") == "counterexample" for r in results):
        return "caveat"
    if any(r.get("status") == "no_difference" for r in results):
        return "no-difference"
    return "nothing-checked"


def check():
    event_path = env("GITHUB_EVENT_PATH")
    event = json.load(open(event_path, encoding="utf-8")) if event_path and os.path.exists(event_path) else {}
    pr = event.get("pull_request")
    set_output("report", "")
    set_output("repro-dir", "")
    set_output("exit-code", "0")
    if not pr:
        add_summary("Claim Check runs on `pull_request` events; this run has no pull request.")
        set_output("verdict", "skipped")
        return 0
    if env("GITHUB_EVENT_NAME") == "pull_request_target":
        notice("error", "Claim Check refuses to run on pull_request_target: it runs the pull request's code, and that event "
                        "puts a write token and secrets within its reach. Use the pull_request event.")
        set_output("verdict", "error")
        set_output("exit-code", "2")
        return 0
    title, body = pr.get("title") or "", pr.get("body") or ""
    fail_on = env("CC_FAIL_ON", "A")
    if env("CC_CHECK", "claims") == "claims":
        from .claims import claims_unchanged
        included, tier, why = claims_unchanged(title, body)
        if not included:
            add_summary(f"Claim Check: this pull request does not claim unchanged behavior ({why}), so nothing was checked.")
            set_output("verdict", "skipped")
            return 0
    repo = env("GITHUB_WORKSPACE", os.getcwd())
    old, head, note = pull_request_commits(repo, pr["base"]["sha"], pr["head"]["sha"])
    if old is None:
        add_summary(f"Claim Check could not run: {note}. Check out the repository with `fetch-depth: 0`.")
        notice("error", f"Claim Check could not run: {note}")
        set_output("verdict", "error")
        set_output("exit-code", "2")
        return 0

    how, weaker = isolation_plan(env("CC_SANDBOX", "auto"))
    # Without root the check replaces installed packages with stand-ins (cli.package_mode): installing
    # the project's dependencies would only cost time.
    installed, packages, guessed = [], None, {}
    if how != "user":
        paths = changed_code(repo, old, head)
        if env("CC_PATHS").split():
            paths = [path for path in paths if path in set(env("CC_PATHS").split())]
        # torch-index: anything but "pypi" is the default, cpu, as action.yml's install of the checker reads it.
        torch_index = "pypi" if env("CC_TORCH_INDEX", "cpu").strip().lower() == "pypi" else "cpu"
        installed, packages = install_base_dependencies(os.environ.get("CC_INSTALL", "auto"), repo, pr["base"]["sha"], paths,
                                                        torch_index=torch_index)
    out = os.path.join(env("RUNNER_TEMP", tempfile.gettempdir()), "claim-check")
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    guessed_file = os.path.join(out, "guessed.json")
    if packages:
        # Everything in that folder came from a guess: each distribution with the top-level modules it provides.  The
        # check reads it (--guessed), so that a result whose run imported one of them says so (engine.check_change).
        guessed = deps.provided_modules(packages)
        with open(guessed_file, "w", encoding="utf-8") as handle:
            json.dump({"projects": guessed}, handle, indent=1, sort_keys=True)
    body_file, report, results_file, repro = (os.path.join(out, name) for name in ("pr-body.md", "report.md", "results.json", "repro"))
    with open(body_file, "w", encoding="utf-8") as handle:
        handle.write(body)
    run_url = f"{env('GITHUB_SERVER_URL', 'https://github.com')}/{env('GITHUB_REPOSITORY')}/actions/runs/{env('GITHUB_RUN_ID')}"
    args = ["--repo", repo, "--base", old, "--head", head, "--claim", title, "--claim-body-file", body_file,
            "--markdown", report, "--json", results_file, "--repro-dir", repro,
            "--repro-link", f"the `{env('CC_ARTIFACT', 'claim-check-repro')}` artifact of [this run]({run_url})",
            "--examples", env("CC_EXAMPLES", "300"), "--seconds", env("CC_SECONDS", "10"),
            "--fail-on", fail_on if fail_on in ("A", "B") else "A"]
    for path in env("CC_PATHS").split():
        args += ["--path", path]
    if packages:
        args += ["--package-path", packages, "--guessed", guessed_file]
    command = [sys.executable, *(["-P"] if sys.version_info >= (3, 11) else []), "-m", "tq", "claim-check", *args]
    pythonpath = outside_workspace(env("PYTHONPATH"))
    child = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    if pythonpath:
        child["PYTHONPATH"] = pythonpath
    if how == "sudo":
        # Root reads a checkout owned by the runner: git refuses that unless the directory is marked safe.
        command = ["sudo", "-n", "env", "GIT_CONFIG_COUNT=1", "GIT_CONFIG_KEY_0=safe.directory", "GIT_CONFIG_VALUE_0=*",
                   *([f"PYTHONPATH={pythonpath}"] if pythonpath else []), *command]
    print(f"Claim Check: comparing {old[:12]} (merge base) with {head[:12]} (head); sandbox as {how}", flush=True)
    # The checker's output quotes the code under test (its exceptions' text, its values), and the runner reads lines
    # of a step's output that start with "::" as workflow commands (annotations, add-mask).  GitHub's way to stop
    # that: ::stop-commands:: with a token no one can guess, until the token is printed again.
    token = secrets.token_hex(16)
    print(f"::stop-commands::{token}", flush=True)
    try:
        done = subprocess.run(command, cwd=out, env=child)
    finally:
        print(f"::{token}::", flush=True)
        if packages:
            shutil.rmtree(packages, ignore_errors=True)
    if how == "sudo":
        subprocess.run(["sudo", "-n", "chown", "-R", f"{os.getuid()}:{os.getgid()}", out], capture_output=True)
    if not os.path.exists(results_file):
        add_summary(f"Claim Check failed to finish (exit status {done.returncode}); the log of this step says why.")
        set_output("verdict", "error")
        set_output("exit-code", "2")
        return 0
    results = json.load(open(results_file, encoding="utf-8"))["results"]
    verdict = verdict_of(results, fail_on)
    text = open(report, encoding="utf-8").read() if os.path.exists(report) else ""
    extra = [line for line in (note, *installed, weaker) if line]
    if extra:
        text = text.rstrip("\n") + "\n\n" + "\n\n".join(f"<sub>{line}</sub>" for line in extra) + "\n"
        with open(report, "w", encoding="utf-8") as handle:
            handle.write(text)
    add_summary(text)
    set_output("verdict", verdict)
    set_output("report", report)
    if os.path.isdir(repro) and os.listdir(repro):
        set_output("repro-dir", repro)
    failed = done.returncode != 0 and fail_on in ("A", "B")
    set_output("exit-code", "1" if failed else "0")
    print(f"Claim Check: {verdict}", flush=True)
    return 0


def api(method, url, token, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Accept": "application/vnd.github+json", "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "mainprise-claim-check"})
    if data is not None:
        request.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(request, timeout=30) as response:
        text = response.read().decode()
        return json.loads(text) if text else None


def comment():
    report, token = env("CC_REPORT"), env("GITHUB_TOKEN")
    mode = env("CC_COMMENT", "always")
    if not report or not os.path.exists(report) or mode in ("never", "false"):
        return 0
    if mode == "on-difference" and env("CC_VERDICT") not in ("contradicted", "caveat"):
        return 0
    if not token:
        notice("warning", "Claim Check has no token to comment with; the report is in the job summary.")
        return 0
    event = json.load(open(env("GITHUB_EVENT_PATH"), encoding="utf-8"))
    number = event["pull_request"]["number"]
    base = f"{env('GITHUB_API_URL', 'https://api.github.com')}/repos/{env('GITHUB_REPOSITORY')}"
    text = open(report, encoding="utf-8").read()
    if len(text) > COMMENT_LIMIT:
        text = text[:COMMENT_LIMIT] + "\n\n(cut short: the full report is in the job summary)\n"
    body = f"{MARKER}\n{text}"
    try:
        existing = None
        page = 1
        while existing is None:
            batch = api("GET", f"{base}/issues/{number}/comments?per_page=100&page={page}", token) or []
            existing = next((c for c in batch if (c.get("body") or "").startswith(MARKER)), None)
            if len(batch) < 100:
                break
            page += 1
        if existing:
            api("PATCH", f"{base}/issues/comments/{existing['id']}", token, {"body": body})
            print(f"Claim Check: updated comment {existing['id']}")
        else:
            made = api("POST", f"{base}/issues/{number}/comments", token, {"body": body})
            print(f"Claim Check: posted comment {(made or {}).get('id')}")
    except urllib.error.HTTPError as error:
        if error.code in (403, 404):
            notice("warning", f"Claim Check could not comment (HTTP {error.code}): a pull request from a fork gets a read-only "
                              "token, and the workflow needs `permissions: pull-requests: write`. The report is in the job summary.")
            return 0
        raise
    return 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["check"]:
        return check()
    if argv[:1] == ["comment"]:
        return comment()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
