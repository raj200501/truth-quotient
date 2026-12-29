"""Claim Check on AIDev agent pull requests that claim to preserve behavior.

The frame is built by frame_aidev.py: agent PRs whose title claims a refactor,
cleanup, simplification or optimization, and that modify at least one Python
file.  For each PR this script fetches the base and head commits with git (blobs
on demand), runs the checker on every changed function of every modified Python
file, and appends one JSON line per PR.  At most MAX_FUNCTIONS per PR: modified
and renamed functions first (a fixed hash picks them when there are more), then
"affected" ones (unchanged code that reads a changed module-level name; at most
10 per file, the rest counted as uncovered) in file and name order.  A PR has
PR_SECONDS (15 minutes) for its fetch and its checks together: the clock starts with the fetch and stops while
its install runs (and while it waits for the install lock or for room on the disk), so the checks get what the
fetch left.  Functions not reached by then are recorded as unknown.  Repro scripts are written to repros/<id>/ next to the output, under
the file name their Run line gives.  Re-running resumes.  The checker's inputs come in a fixed order, but how far
down it a function's 10 seconds reach, how many inputs it compares, and where the shrinking of a counterexample
stops (so the call shown and its repro script) depend on the machine's load: two runs of the same pull request can
show a different call for the same counterexample.

Dependencies (PLAN.md, Procedure, "Dependencies"; --install auto, the default).  The runner first makes
one bare virtual environment for the checker (Hypothesis at the version the published validations ran
with, nothing else) and runs itself again inside it, so that the sandbox sees the standard library, the
checker's own packages and, for each pull request, only what that pull request's repository declares and
what its changed code imports.  For each pull request it copies the files of the base commit, finds what
they declare (tq/claimcheck/deps.py, declared: a requirements file, else the dependencies in pyproject.toml,
as the GitHub Action takes them; where the Action would run the build (`pip install .`), the install_requires
that setup.py passes to setuptools' setup(), read with ast and never run (a literal list, a name bound to one
that nothing in the file may change, or a requirements file it reads line by line from a constant path inside
the project), else setup.cfg's, cleared of comments as setuptools does), checks each requirement with
packaging's parser, as pip does (one pip refuses is left out and recorded, never handed to pip), and installs
the named requirements from wheels only (`pip install --only-binary=:all: --target`, no pip configuration file
read) into one fresh directory, with a 15-minute limit.  When a requirement has no
wheel, pip names it (or the requirement that needs it): that one is left out and the rest are installed
together again; only when pip names none of them are they installed one after another into the same
directory (PLAN.md, revision 23: one folder each had filled the disk with copies of the same
dependencies).  Then, with further pip calls into the same directory, within what is left of the 15
minutes and with the versions already there as constraints, it installs the packages that the changed
files (the pull request's modified Python files that are not tests, as they are at the base commit; the
Action guesses from the same files) and the repository's own modules they import use but that nothing
declares and nothing installed provides: first those the changed files import themselves, then the rest,
so that a large package among the rest that runs out the time costs only its own call (deps.guess: at
most 300 files read; the standard library, optional imports (in a try: whose handler catches ImportError,
under an if that probes for a module or tests a name assigned from a probe, and any module a probe call
anywhere in the repository names as a string), every name a folder or module file of the repository has,
and names usually local, such as `config`, left out; a module mapped to its distribution, `yaml` to pyyaml,
and names whose PyPI project is another library, such as `acme`, never guessed; only distributions among the
8,000 most downloaded on PyPI, tq/claimcheck/data/top_pypi_projects.txt; never a project that the
repository declares, in a declaration file of any folder or as a pinned requirement in any other text file,
whatever its version and whether or not its install worked (one can still come in as a requirement of a
guessed package: it is then among what the guess installed, installed_modules, and counts as guessed); never what a declared
project that did not install needs, read from PyPI's JSON metadata two levels deep (declared_closure); and
nothing at all when a file that declares dependencies could not be read in full, when that metadata could
not be had, or when the guess runs past its time limit).  Installing a wheel runs
none of the package's code, so no third-party code runs outside the sandbox; editables, paths, URLs, other
indexes, extras, dependency links and dependencies that only the project's build could work out (a computed
install_requires) are left out and recorded.  Each record says where each requirement came from (the file
that declares it, "setup.py, read without running it", "setup.cfg" or "inferred from imports"), and the
guess's record (install.inferred) gives, for each distribution the guess installed, the modules it provides
(installed_modules).  A package installed on a guess comes at its newest version, which may not be the one the
project's users run, so the runner hands the checker a table of the module files each of those distributions
installed (engine.guessed_table, read from their RECORD in the folder once per pull request; how many files each
has is in install.inferred.guessed_module_files): a counterexample whose search or confirmation runs imported one
is graded at most tier B, with a caveat that names it, and a "no difference" result whose run imported one keeps
its verdict with a note (guessed_note); every function's result of such a pull request says which ones its runs
imported (guessed_imports, {project: [modules]}).  The install
also runs as a user id that nothing else uses (when the runner is root) and with an environment that holds
no credentials: PATH, HOME, the proxy address and its certificate only.  The installed packages are
imported only inside the sandbox (no network, unprivileged user), through engine.INSTALLED and extra
paths; the runner never imports them, and .pth files in those directories are never run.  A pull
request's 15 minutes stop while its install runs: what its fetch did not use is left for its checks when the
install ends.  --install none checks with stand-ins for
every package outside the standard library, as the dev run of 13 Dec did.

Disk (an engineering run of the pilot's 60 pull requests filled 18 GB with one install: torch with its GPU
libraries, pip's cache and pip's unpack folder).  An install starts only once the file system of the work
folder has INSTALL_CAP (10 GiB) and 2 GiB more free, checked every 10 seconds for at most an hour, since
something else may hold the room; when there is still none, the install's status is "no_room" and nothing is
installed.  Installs run one at a time: each holds a lock that the run's pull requests share (work/install.lock)
from that check to its end, since two installs that started together could each pass the check and then need
twice the cap between them.  The record keeps the seconds waited for the lock (lock_wait_seconds) and for room
(room_wait_seconds), and the install's 15 minutes start after them.  The install folder holds the --target folder, HOME and TMPDIR, so
pip's temporary folders too, and pip runs without its cache (--no-cache-dir).  Every pip call starts in a
session of its own, and while it runs the runner measures that folder every 5 seconds (bytes allocated on
disk, links not followed): past INSTALL_CAP it kills the call's process group (also when the folder is past
the cap as the call ends), removes the folder, and records the status "too_large" with the size reached, the
cap and the command; the pull request then runs with nothing installed, as after a failed install.  Every
install record keeps the largest size measured (peak_bytes): 0 when the install never started (no room, or
the copy of the base commit failed before pip ran) and null when an error of the runner's own cut it short.

PyTorch (--torch-index cpu, the default).  torch from PyPI is the build for GPUs, which requires CUDA
libraries: 29 wheels and 3.1 GB for torch 2.16.0 on Python 3.13, of no use to code that runs on the CPU, and
it does not load in the sandbox at all: its libraries do not fit in the 2 GiB of address space a run gets
(the CPU build loads there).  So a pip install of a pull request's packages that names torch, torchvision or
torchaudio gets PyTorch's index of builds for the CPU alone as an extra index (--extra-index-url
https://download.pytorch.org/whl/cpu, deps.TorchIndex), where torch 2.16.0 is one wheel of 223 MB: an unpinned
torch, a range or a pin (torch==2.16.0 is satisfied by 2.16.0+cpu, the same version with a local label) all get
the CPU build.  pip takes each project's newest version from any index it reads, so no other install gets it:
not the checker's own, not one that names no torch (torch that comes only through another package comes from
PyPI), and not one whose environment configured an index (PIP_INDEX_URL, PIP_EXTRA_INDEX_URL, an index option,
pip's configuration).  Before the first such pip call (not one with --no-index or PIP_NO_INDEX), the runner
checks that the index answers, its pages and the host of its files; when it does not, the install goes on without
it, exactly as with --torch-index pypi, rather than wait for pip, which would retry every project's page there
five times (about 8 seconds a project) and only then go
on, with a warning.  The record keeps the setting (torch_index), whether a pip call got the extra index
(torch_index_used) and why not (torch_index_unreachable, torch_index_configured), and, for each distribution installed, the URL pip
installed it from, from pip's --report (installed_from).  --torch-index pypi gives pip PyPI alone.

The runner refuses to start with --install auto unless the sandbox runs code as the unprivileged user,
without a network and with no_new_privs, and that user can read the work folder.  It also refuses when the
records could not name the engine's commit (the runner does not run from a git checkout) or the engine's files
(tq/claimcheck and this script) differ from it, untracked files included, unless given --unversioned, which
made_with then records.  Every record names the engine commit, Python and Hypothesis it was made with, and how many pull requests ran at once (made_with.workers);
every record and every function's result keep the machine's load averages at their start and end (load_average),
since how many inputs a function's seconds compare depends on them.  Every function's result also keeps the time its
search's sandboxed process took (job_seconds) and the part of it spent loading the modules (load_seconds), null
when there was none (engine.check_change).  A pull request that a crash of the runner cut
short is not recorded, so running again takes it up again.  summarize.py turns the records into the
funnel and the pilot's reach rule (KC1).

Usage: python run_aidev.py IDS.txt OUT.jsonl [--workers 2] [--frame FRAME.jsonl] [--install auto|none]
                           [--torch-index cpu|pypi] [--work FOLDER]
FRAME is the claim frame frame_aidev.py writes (JSON lines; data/claim_frame.jsonl by default), not a raw table.
"""
import argparse
import collections
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)

MAX_FUNCTIONS = 25
PR_SECONDS = 900
BUDGET = {"max_examples": 300, "seconds": 10.0, "call_timeout": 1.0}
ENGINE_PACKAGES = ("hypothesis==6.173.2",)   # the version the published validations ran with
FETCH_TRIES = 3                              # a pull request is "unavailable" only after this many failed fetches
RETRY_ROUNDS = 25                            # joint installs retried without a requirement pip named as having no wheel
INSTALL_UID = 50000                          # no account uses this id: the install's files belong to nobody else
INFER_MIN_SECONDS = 30                       # the install of imports nobody declared needs at least this much time left
TOP_PROJECTS = None                          # deps.top_projects() (the vendored list); a test may give a smaller set
INFER_PIP_OPTIONS = ()                       # more pip options for that install: tests pass --no-index and --find-links
METADATA_INDEX = None                        # PyPI's JSON API (deps.METADATA_INDEX); tests give a local folder (file://)
PROXY_VARIABLES = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy")
INSTALL_CAP = 10 * 2**30                     # bytes on disk one pull request's install folder may hold, pip's cache and
                                             # temporary folders included: past it, pip is stopped and nothing is installed
ROOM_MARGIN = 2 * 2**30                      # an install starts once the work folder's disk has INSTALL_CAP + this free
MEASURE_SECONDS = 5                          # how often the install folder is measured while pip runs
ROOM_CHECK_SECONDS = 10                      # how often free space is checked while an install waits for room
ROOM_WAIT_SECONDS = 3600                     # how long an install waits for room before it gives up ("no_room")
INSIDE = "CLAIMCHECK_PILOT_ENGINE"           # set once the runner runs inside the checker's environment
ENGINE_PATHS = ("tq/claimcheck", os.path.relpath(os.path.abspath(__file__), ROOT))   # what engine_dirty covers
PERF = re.compile(r"(^perf(\(.+?\))?!?:)|\b(optimi[sz](e|ed|es|ation)|speed ?up|faster)\b", re.I)
REFACTOR = re.compile(r"(^(refactor|style|cleanup)(\(.+?\))?!?:)|\b(refactor(ing|ed)?|no (functional|behaviou?r(al)?) changes?|"
                      r"behaviou?r[- ]preserving|clean ?up|simplif(y|ied|ies))\b", re.I)


def claim_type(title):
    perf, refactor = bool(PERF.search(title or "")), bool(REFACTOR.search(title or ""))
    return "both" if perf and refactor else "perf" if perf else "refactor" if refactor else "other"


def pick(results_order, limit):
    ranked = sorted(results_order, key=lambda key: hashlib.sha256(key.encode()).hexdigest())
    return set(ranked[:limit])


def engine_environment(work, index=None):
    """The checker's bare virtual environment (made once, then reused): the path of its python.  `index`: the
    deps.TorchIndex of the run, whose options go to an install that names torch only (deps.TorchIndex): the
    checker's own packages never get it."""
    venv = os.path.join(work, "engine-venv")
    python = os.path.join(venv, "bin", "python")
    if not os.path.exists(os.path.join(venv, "ready")):
        shutil.rmtree(venv, ignore_errors=True)
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
        subprocess.run([python, "-m", "pip", "install", "-q", "--disable-pip-version-check",
                        *(index.options(requirements=ENGINE_PACKAGES) if index else ()), *ENGINE_PACKAGES], check=True)
        open(os.path.join(venv, "ready"), "w").close()
    return python


def certificate_copy(folder):
    """A copy, readable by the install's user, of the certificate the proxy's TLS needs (None if there is none)."""
    for name in ("PIP_CERT", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE"):
        source = os.environ.get(name)
        if source and os.path.isfile(source):
            target = os.path.join(folder, "ca.crt")
            shutil.copyfile(source, target)
            os.chmod(target, 0o644)
            return target
    return None


def hand_over(path, uid):
    """Give `path` and everything under it to `uid`, so the install can write there and nowhere else."""
    for folder, dirs, files in os.walk(path):
        for name in [folder, *(os.path.join(folder, d) for d in dirs), *(os.path.join(folder, f) for f in files)]:
            os.lchown(name, uid, uid)


# --- the disk guard: one pull request's install may not fill the disk -------------------------------------------------
# An engineering run of the pilot's pull requests filled 18 GB with one install (torch with its GPU libraries, pip's
# cache and pip's unpack folder).  Every pip call of an install runs under Guard.run, which measures the install folder (the
# --target folder, HOME with pip's cache, TMPDIR with pip's temporary folders) every MEASURE_SECONDS.

class TooLarge(Exception):
    """The install folder grew past INSTALL_CAP: `size` bytes when `command` was stopped (`killed`: its process group
    was killed while it ran), or when it ended (`killed` false)."""

    def __init__(self, size, command, killed):
        super().__init__(f"the install folder reached {size} bytes, past the cap of {INSTALL_CAP}")
        self.size, self.command, self.killed = size, command, killed


def allocated(path):
    """Bytes on disk under `path` (st_blocks * 512, as du counts them), links not followed, a file with several hard
    links counted once, and what vanishes or cannot be read while it walks skipped.  On a tree of 100,000 files this
    takes about 0.2 seconds."""
    try:
        top = os.lstat(path)
    except OSError:
        return 0
    total, seen, folders = top.st_blocks * 512, set(), [path] if stat.S_ISDIR(top.st_mode) else []
    while folders:
        try:
            with os.scandir(folders.pop()) as entries:
                for entry in entries:
                    try:
                        found = entry.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if stat.S_ISDIR(found.st_mode):
                        folders.append(entry.path)
                    elif found.st_nlink > 1:
                        if (found.st_dev, found.st_ino) in seen:
                            continue
                        seen.add((found.st_dev, found.st_ino))
                    total += found.st_blocks * 512
        except OSError:
            continue
    return total


def free_space(path):
    """Bytes that an unprivileged user (the install's) can still write on the file system that holds `path`."""
    found = os.statvfs(path)
    return found.f_bavail * found.f_frsize


def wait_for_room(path):
    """(whether the file system of `path` has INSTALL_CAP + ROOM_MARGIN bytes free, seconds waited): checked every
    ROOM_CHECK_SECONDS, for at most ROOM_WAIT_SECONDS, while another pull request's install may hold the room."""
    started = time.monotonic()
    waited = 0
    while free_space(path) < INSTALL_CAP + ROOM_MARGIN:
        if waited >= ROOM_WAIT_SECONDS:
            return False, waited
        time.sleep(min(ROOM_CHECK_SECONDS, ROOM_WAIT_SECONDS - waited))
        waited = time.monotonic() - started
    return True, waited


def stop_group(process):
    """Kill the process group that `process` leads (it was started in a session of its own), then reap it.  Only
    while `process` has not been reaped: until then its id, which is the group's, cannot belong to anything else."""
    if process.returncode is None:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    try:
        process.communicate(timeout=60)
    except subprocess.TimeoutExpired:   # something that left the group holds the pipes: stop reading them
        process.kill()
        process.wait()


class Guard:
    """The disk guard of one install: run() runs each pip call in a session of its own and measures `folder` every
    MEASURE_SECONDS while it runs and once more when it ends.  Past INSTALL_CAP the call's whole process group is
    killed and TooLarge raised.  `peak` is the largest size measured."""

    def __init__(self, folder):
        self.folder, self.peak = folder, 0

    def measure(self):
        size = allocated(self.folder)
        self.peak = max(self.peak, size)
        return size

    def run(self, command, timeout, **options):
        """subprocess.run(command, capture_output=True, text=True, timeout=timeout, **options) under the guard; at the
        timeout the process group is killed too, not pip alone."""
        deadline = time.monotonic() + timeout
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                   start_new_session=True, **options)
        try:
            while True:
                try:
                    out, err = process.communicate(timeout=max(0, min(MEASURE_SECONDS, deadline - time.monotonic())))
                    break
                except subprocess.TimeoutExpired:
                    pass
                size = self.measure()
                if size > INSTALL_CAP:
                    stop_group(process)
                    raise TooLarge(size, command, killed=True)
                if time.monotonic() >= deadline:
                    stop_group(process)
                    raise subprocess.TimeoutExpired(command, timeout)
        except BaseException:
            if process.returncode is None:   # interrupted while it ran: nothing of it may outlive the runner's call
                stop_group(process)
            raise
        size = self.measure()
        if size > INSTALL_CAP:
            raise TooLarge(size, command, killed=False)
        return subprocess.CompletedProcess(command, process.returncode, out, err)


NAMED = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\s*(\[[A-Za-z0-9._,\s-]*\])?\s*([<>=!~(;].*)?$")
OPTION = re.compile(r"^(-r|--requirement|-f|--find-links|-c|--constraint|-e|--editable|-i|--index-url|--extra-index-url|"
                    r"--pre|--no-binary|--only-binary|--prefer-binary|--trusted-host|--use-feature|--no-index)(?:=|\s+|$)(.*)$")


def named(requirement):
    """A requirement by name (with optional extras, versions and markers): not a path, a URL or a VCS link."""
    text = requirement.strip()
    return bool(text) and "@" not in text.split(";")[0] and "://" not in text and bool(NAMED.match(text))


def read_requirements(base, name, depth=0):
    """(named requirements, local wheel folders, lines left out) of a requirements file in the base copy.
    `-r` includes and `--find-links` folders are followed only inside the copy; editables, paths, URLs,
    constraints and index options are left out, so nothing has to be built and no other index is used."""
    requirements, links, skipped = [], [], []
    root = os.path.realpath(base)
    path = os.path.realpath(os.path.join(base, name))
    if depth > 5 or not path.startswith(root + os.sep) or not os.path.isfile(path):
        return requirements, links, [f"-r {name}"]
    with open(path, encoding="utf-8-sig", errors="replace") as handle:   # pip reads past a byte-order mark too
        text = handle.read().replace("\\\n", " ")
    here = os.path.relpath(os.path.dirname(path), root)
    for raw in text.splitlines():
        line = re.sub(r"(^|\s)#.*", "", raw).strip()
        if not line:
            continue
        option = OPTION.match(line)
        if option:
            flag, value = option.group(1), option.group(2).strip()
            if flag in ("-r", "--requirement") and value:
                more = read_requirements(base, os.path.join(here, value), depth + 1)
                requirements += more[0]
                links += more[1]
                skipped += more[2]
            elif flag in ("-f", "--find-links") and value and "://" not in value:
                folder = os.path.realpath(os.path.join(root, here, value))
                (links.append(folder) if folder.startswith(root + os.sep) and os.path.isdir(folder) else skipped.append(line[:120]))
            else:
                skipped.append(line[:120])
            continue
        requirement = re.split(r"\s--\S+", line)[0].strip()   # per-line options such as --hash
        why = refused(requirement)
        (requirements.append(requirement) if why is None else skipped.append(requirement[:120] + why))
    return requirements, links, skipped


def refused(requirement):
    """None for a requirement the runner hands to pip, else what to add to it in the record of what was left out.
    Only requirements by name are installed (not a path, a URL or a VCS link), and only those that packaging's
    parser accepts, as pip's own does (deps.invalid): pip would refuse the whole install for one it cannot parse."""
    from tq.claimcheck import deps
    if not named(requirement):
        return ""
    why = deps.invalid(requirement)
    return None if why is None else f" ({why})"


def resume_option():
    """pip's option to resume a download the network cut off (pip 25.1 and later; older pips have none)."""
    from tq.claimcheck import deps
    return deps.resume_option()


def canonical(name):
    from tq.claimcheck import deps
    return deps.canonical(name)


def without_wheel(output, wanted):
    """The requirements in `wanted` that pip's failure names as having no wheel, directly or through a requirement
    of theirs ("(from parent)"); empty when the message names none of them (tq/claimcheck/deps.py)."""
    from tq.claimcheck import deps
    return deps.without_wheel(output, wanted)


def site_packages():
    """The site-packages folders of the Python that runs the sandbox (the checker's own environment): a module
    found there is imported for real without being installed for the pull request."""
    import site
    try:
        return [folder for folder in site.getsitepackages() if os.path.isdir(folder)]
    except AttributeError:   # an old virtualenv's site module has no getsitepackages
        return []


def expand(base, found):
    """(named requirements, local wheel folders, lines left out, {requirement: where it was declared}) for what
    deps.declared found in the base copy: requirements files are read by read_requirements, with its rules."""
    requirements, links, skipped, sources = [], [], list(found["left_out"]), {}
    source = found["source"]
    label = {"setup.py": "setup.py, read without running it"}.get(source, source)
    for kind, value in found["items"]:
        if kind == "file":
            more, folders, left = read_requirements(base, value)
            requirements += more
            links += folders
            skipped += left
            sources.update({r: value if value == source else f"{label} ({value})" for r in more})
        elif refused(value) is None:
            requirements.append(value)
            sources[value] = label
        else:
            skipped.append(value[:120] + refused(value))
    return requirements, links, skipped, sources


def declared_closure(base, found, installed):
    """What the declared projects that did not install would have brought in (deps.declared_dependencies: their
    requirements, two levels deep, from the package index's metadata), or None when every declared project that this
    Python needs installed.  `found` is deps.declared(base); `installed` the canonical names of what is installed.
    When the declared requirements could not all be read, what they would have brought in is unknown, and the
    record says so ("complete" false)."""
    from tq.claimcheck import deps
    asked = deps.declared_install(base, found)
    if not asked["complete"]:
        why = (asked["unknown"] or [note for note in found["left_out"] if "extras" not in note] or
               ["the project's build works them out"])[0]
        return {"names": [], "projects": [], "fetches": 0, "complete": False,
                "why": f"the declared requirements could not all be read ({why}), so what they would have brought in "
                       "is unknown"}
    missing = []
    for _, text in asked["projects"]:
        wanted = deps.needed(text)
        if wanted is not None and wanted[0] not in installed:
            missing.append(wanted)
    if not missing:
        return None
    closure = deps.declared_dependencies(missing, installed,
                                         fetch=lambda name, version: deps.fetch_requires(name, version, METADATA_INDEX))
    closure["names"] = sorted(closure["names"])
    return closure


def report_urls(path):
    """{(canonical name, version): the URL pip took it from} for what pip's --report file at `path` lists (empty when
    pip wrote none: it writes the file once it has resolved the requirements and downloaded them, before it installs
    them).  The file is removed."""
    from tq.claimcheck import deps
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    urls = {}
    items = data.get("install") if isinstance(data, dict) else None
    for item in items if isinstance(items, list) else []:
        try:
            urls.setdefault((canonical(item["metadata"]["name"]), item["metadata"]["version"]),
                            deps.scrub(str(item["download_info"]["url"])))
        except (KeyError, TypeError):
            continue
    return urls


def installed_from(folder, urls):
    """{name==version: the URL pip installed it from, or None when no report names it} for each distribution in the
    pip --target folder `folder`, from the reports of the pip calls that filled it (`urls`, report_urls's form)."""
    found = {}
    for entry in sorted(os.listdir(folder)):
        if not entry.endswith(".dist-info"):
            continue
        name, _, version = entry[:-len(".dist-info")].rpartition("-")
        url = urls.get((canonical(name), version))
        if url is None:   # a version written otherwise in the folder's name than in the metadata (1.0 and 1.0.0)
            same = [link for (other, _), link in urls.items() if other == canonical(name)]
            url = same[0] if len(same) == 1 else None
        found[f"{canonical(name)}=={version}"] = url
    return found


def install(pr, work, setting, paths=(), torch_index="cpu", lock=None):
    """_install with the install lock `lock` (a file every pull request of the run shares) held from the check for
    room on the disk to the end of the install, so that installs run one at a time: two that started together could
    each find INSTALL_CAP + ROOM_MARGIN free and then need twice INSTALL_CAP between them.  The seconds spent waiting
    for the lock are kept (lock_wait_seconds); the install's 15 minutes start after them."""
    if setting == "none" or lock is None:
        return _install(pr, work, setting, paths, torch_index)
    started = time.monotonic()
    with open(lock, "a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        waited = time.monotonic() - started
        try:
            sites, info = _install(pr, work, setting, paths, torch_index)
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
    info["lock_wait_seconds"] = round(waited, 1)
    return sites, info


def _install(pr, work, setting, paths=(), torch_index="cpu"):
    """Install what the pull request's repository needs at its base commit into one fresh folder.
    Returns (the folders, empty when nothing was installed; a record for the output).

    First what the repository declares (tq/claimcheck/deps.py, declared: a requirements file, else the
    dependencies listed in pyproject.toml, as the Action takes them; else the install_requires that setup.py
    passes to setup(), read with ast and never run, else setup.cfg's, where the Action runs the build).  Then,
    with further pip calls into the same folder (deps.stages: what the changed files import themselves, then the
    rest), the distributions of modules that the changed files `paths` (as they are at the base commit) and the
    repository's own modules they import use but nothing declares and nothing installed provides (deps.guess,
    as the Action does: only distributions among the most-downloaded PyPI projects, never one the repository
    declares anywhere).  Unlike the Action, only named
    requirements are installed, and only from wheels (pip --only-binary=:all:): installing a wheel unpacks
    files and runs none of the package's code, so no third-party code runs outside the sandbox.  A requirement
    with no wheel for this Python is left out and recorded.  Every pip call gets PyTorch's index of builds for the
    CPU alone as an extra index (`torch_index` "cpu"; deps.TorchIndex), unless it does not answer or `torch_index` is
    "pypi"; the record keeps, for each distribution installed, the URL it came from (pip's --report)."""
    from tq.claimcheck import action, deps
    info = {"setting": setting}
    if setting == "none":
        info["status"] = "off"
        return [], info
    index = deps.TorchIndex(torch_index)
    info["torch_index"] = torch_index
    # The install may fill INSTALL_CAP of disk (the guard stops it there), so it starts only once the disk has that
    # much free and some to spare: an install of another pull request may be holding the room.  The 15 minutes start
    # after the wait.
    room, waited = wait_for_room(work)
    if waited:
        info["room_wait_seconds"] = round(waited, 1)
    if not room:
        info.update(status="no_room", free_bytes=free_space(work), needed_bytes=INSTALL_CAP + ROOM_MARGIN, peak_bytes=0)
        return [], info
    started = time.monotonic()
    root = os.path.join(work, "install")
    shutil.rmtree(root, ignore_errors=True)
    site, home = os.path.join(root, "site"), os.path.join(root, "home")
    os.makedirs(site)
    os.makedirs(home)
    os.chmod(root, 0o755)
    guard = Guard(root)
    # Check the base commit out once, so that git fetches its files in one batch (the clone has no file
    # contents until they are read), then take a copy without .git, as the Action does (no LFS downloads).
    # The 15 minutes cover the checkout, the copy and the install together.
    try:
        checkout = subprocess.run(["git", "-C", pr.dir, "-c", "advice.detachedHead=false", "-c", "filter.lfs.smudge=",
                                   "-c", "filter.lfs.process=", "-c", "filter.lfs.required=false",
                                   "checkout", "-q", "--detach", pr.base], capture_output=True, timeout=action.INSTALL_SECONDS,
                                  env=dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="true", GIT_LFS_SKIP_SMUDGE="1"))
        base, why = (action.base_files(pr.dir, pr.base) if checkout.returncode == 0
                     else (None, checkout.stderr.decode("utf-8", "replace").strip()[-200:]))
    except subprocess.TimeoutExpired:
        base, why = None, "the checkout of the base commit took longer than the install's limit"
    if base is None:
        info.update(status="copy_failed", reason=why, seconds=round(time.monotonic() - started, 1), peak_bytes=guard.peak)
        return [], info
    try:
        found = deps.declared(base)
        requirements, links, skipped, sources = expand(base, found)
        info["declared_in"] = found["source"]
        info["requirements"], info["left_out"] = len(requirements), skipped[:20]
        # No pip configuration file is read (PIP_CONFIG_FILE), as in the Action's install of guessed packages.  pip's
        # cache (under HOME) and its temporary folders (TMPDIR) are inside the install folder, which the guard measures.
        environment = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": home, "LANG": "C.UTF-8", "TMPDIR": home,
                       "PIP_CONFIG_FILE": os.devnull,
                       **{name: os.environ[name] for name in PROXY_VARIABLES if name in os.environ}}
        certificate = certificate_copy(root)
        if certificate:
            environment.update(PIP_CERT=certificate, SSL_CERT_FILE=certificate, REQUESTS_CA_BUNDLE=certificate)
        drop = []
        if os.getuid() == 0:
            for path in (site, home, base):
                hand_over(path, INSTALL_UID)
            drop = ["setpriv", f"--reuid={INSTALL_UID}", f"--regid={INSTALL_UID}", "--clear-groups", "--"]
            info["user"] = f"uid {INSTALL_UID}"
        else:
            info["user"] = "the runner's own (not root)"

        urls = {}   # (canonical name, version): the URL pip took it from, from each pip call's --report
        report = os.path.join(home, "report.json")

        def pip(target, wanted, options=()):
            os.makedirs(target, exist_ok=True)
            if drop:
                hand_over(target, INSTALL_UID)
            # No cache: it would hold a second copy of every wheel downloaded (2.9 GiB for torch's GPU build), for an
            # install folder that is removed after the pull request anyway; only installs retried one requirement
            # at a time download a shared dependency again.
            command = [*drop, sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location",
                       "--no-input", "--no-cache-dir", "--only-binary=:all:", *resume_option(), "--report", report,
                       *index.options(options, environment, wanted), "--target", target, *options, *wanted]
            left = action.INSTALL_SECONDS - (time.monotonic() - started)
            if left < 5:
                raise subprocess.TimeoutExpired(command, 0)
            done = guard.run(command, timeout=left, cwd=home, env=environment)
            for key, url in report_urls(report).items():
                urls.setdefault(key, url)   # a package pip finds in the folder already stays the one installed first
            return done

        def fresh(target):
            shutil.rmtree(target, ignore_errors=True)
            os.makedirs(target)
            urls.clear()

        failed = []
        if requirements:
            try:
                # One requirement without a wheel fails the whole install.  pip names the first such requirement it
                # meets (or the requirement that needs it); that one is left out and the rest are installed together
                # again, into the same folder, so shared dependencies are installed once.  Only when pip's message
                # names none of the requirements (a version conflict, say) are they installed one after another,
                # still into that one folder, where a package already there is kept (deps.install_wheels).
                local = [a for link in links for a in ("--find-links", link)]
                failed, record = deps.install_wheels(lambda wanted: pip(site, wanted, local), requirements,
                                                     fresh=lambda: fresh(site), rounds=RETRY_ROUNDS)
                info.update(record)
            except subprocess.TimeoutExpired:
                info.update(status="timed_out", seconds=round(time.monotonic() - started, 1), peak_bytes=guard.peak)
                return [], info
        # Imports nobody declared: a second pip call into the same folder, which keeps what is there.  Versions
        # already installed are given to pip as constraints, so that what it adds fits them.  deps.guess never
        # names a project the repository declares (pip may still bring one in as a requirement of a guessed package;
        # it is then in installed_modules below and counts as guessed), and guesses nothing when the repository's declarations could not all be read.  Nor anything that a
        # declared project that did not install would have brought in (declared_closure): pip installs a project
        # with its requirements, so when the project is missing they are missing too, and a guess would bring them
        # in at their newest version rather than the one the project asks for.  When those cannot be known (a fetch
        # of the metadata failed, more than deps.METADATA_FETCHES were needed, or the declared requirements could not
        # all be read), nothing is guessed.
        try:
            present = [site, *site_packages()]
            inferred = deps.guess(base, paths, present_in=present, top=TOP_PROJECTS) if paths else {}
            if inferred.get("requirements"):
                closure = declared_closure(base, found, deps.installed_projects(present))
                if closure is not None and not closure["complete"]:
                    deps.skip(inferred, f"{closure['why']}, and a guess could bring in another version of one of "
                                        "the projects they would have brought in")
                elif closure is not None and closure["names"]:
                    inferred = deps.guess(base, paths, present_in=present, top=TOP_PROJECTS,
                                          also_declared=closure["names"])
                if closure is not None:
                    inferred["declared_closure"] = {**closure, "names": closure["names"][:100]}
        except Exception:   # a defect here must not cost the packages already installed
            inferred = {"status": "error", "reason": traceback.format_exc()[-300:]}
        wanted = inferred.get("requirements") or []
        for project in wanted:
            sources[project] = "inferred from imports"
        groups = deps.stages(inferred)
        before = set(os.listdir(site))
        if inferred:
            info["inferred"] = inferred   # filled in below; kept also when the guard stops the install
        for number, group in enumerate(groups):
            # What the changed files import themselves first, then the rest (deps.stages), each group with what is
            # in the folder by then as constraints.
            pinned = deps.versions([*site_packages(), site])   # the sandbox's import path, in its order
            constraints = os.path.join(home, "constraints.txt")
            with open(constraints, "w") as handle:
                handle.write("".join(f"{name}=={version}\n" for name, version in sorted(pinned.items())))
            os.chmod(constraints, 0o644)
            later = [project for rest in groups[number + 1:] for project in rest]
            if action.INSTALL_SECONDS - (time.monotonic() - started) < INFER_MIN_SECONDS:
                inferred["status"] = "no_time_left"
                more = [f"{project}: no time was left in the install's limit" for project in group + later]
            else:
                try:
                    more, record = deps.install_wheels(
                        lambda names: pip(site, names, ["-c", constraints, *INFER_PIP_OPTIONS]), group, rounds=RETRY_ROUNDS)
                    inferred.setdefault("installs", []).append({"requirements": group, **record})
                    later = []
                except subprocess.TimeoutExpired:
                    inferred["status"] = "timed_out"
                    more = [f"{project}: the install's limit was reached" for project in group + later]
            failed += more
            inferred["not_installed"] = inferred.get("not_installed", []) + [line.split(":")[0] for line in more]
            if later:
                break
        if groups:
            # Every distribution the guess put in the folder (the guessed projects and what they brought with them),
            # with the top-level modules each provides: which modules of a run came from a guess.
            inferred["installed_modules"] = deps.provided_modules(site, before)
        info["requirement_sources"] = dict(list(sources.items())[:200])
        sites = [site] if any(name.endswith(".dist-info") for name in os.listdir(site)) else []
        info["seconds"] = round(time.monotonic() - started, 1)
        info["peak_bytes"] = guard.peak
        info["not_installed"] = failed[:20]
        if not requirements:
            # Nothing declared that could be installed: why, under the names the records have always used.
            declared_status = ("nothing_installable" if found["items"] else
                               "build_only" if not found["complete"] else "nothing_declared")
            if not wanted:
                info["status"] = declared_status
                if declared_status == "build_only":
                    info["reason"] = ("only the project's build could work out its dependencies, and it would run the "
                                      "project's code; nothing was installed")
                return [], info
            info["declared_status"] = declared_status
        info["status"] = "installed" if not failed else "partly_installed" if sites else "failed"
        info["packages"] = sorted({name for target in sites for name in os.listdir(target)
                                   if name.endswith((".dist-info", ".egg-info"))})[:200]
        info["installed_from"] = installed_from(site, urls) if sites else {}   # every distribution: no limit, unlike packages
        return sites, info
    except TooLarge as large:
        # The guard killed pip's process group (or pip ended with the folder past the cap).  Nothing of the install
        # is kept: the pull request runs with nothing installed, as after a failed install.
        shutil.rmtree(root, ignore_errors=True)
        info.update(status="too_large", size_bytes=large.size, cap_bytes=INSTALL_CAP, killed=large.killed,
                    command=shlex.join(large.command)[:2000], seconds=round(time.monotonic() - started, 1),
                    peak_bytes=guard.peak)
        return [], info
    finally:
        info.update(index.record())
        shutil.rmtree(base, ignore_errors=True)


def run_pr(row, work, repro_dir, setting="none", pr=None, torch_index="cpu", lock=None):
    """One output record for one pull request (`pr`: an already fetched PullRequest, for tests; `torch_index`: the
    extra index of its install and `lock` the run's install lock, see install)."""
    from tq.claimcheck import engine, functions
    from tq.claimcheck.repro import file_name
    from tq.claimcheck.prsource import PullRequest
    started = time.monotonic()
    load_at_start = loadavg()
    owner, repo = row["owner_repo"].split("/", 1)
    record = {"id": int(row["id"]), "agent": row["agent"], "merged": bool(row["merged"]), "repo": row["owner_repo"],
              "number": int(row["number"]), "url": row["html_url"], "title": row["title"], "claim": claim_type(row["title"]),
              "tier": row.get("tier"), "claim_snippet": row.get("claim_snippet")}
    for attempt in range(0 if pr else FETCH_TRIES):
        time.sleep(5 * attempt)
        pr = PullRequest(owner, repo, int(row["number"]), work, commits=int(row["n_commits"] or 1)).fetch()
        if not pr.error:
            break
        if attempt + 1 < FETCH_TRIES:
            pr.remove()
    if pr.error:
        record.update(status="unavailable", reason=pr.error, seconds=round(time.monotonic() - started, 1))
        pr.remove()
        return record
    paused = 0
    try:
        from tq.claimcheck import deps
        changed = pr.changed_files()
        expected = set(row["modified_py"] if row["modified_py"] is not None else [])
        paths = deps.modified_code(changed)   # the files checked, and the files whose imports are guessed (the Action's too)
        try:
            # What the changed files import is read from the base commit.
            sites, record["install"] = install(pr, work, setting, paths=paths, torch_index=torch_index, lock=lock)
        except Exception:
            sites, record["install"] = [], {"setting": setting, "status": "error", "reason": traceback.format_exc()[-300:],
                                            "peak_bytes": None}
        # The 15 minutes for checks start when the install ends, after any wait for the install lock or for room on
        # the disk.
        paused = (record["install"].get("lock_wait_seconds", 0) + record["install"].get("room_wait_seconds", 0)
                  + record["install"].get("seconds", 0))
        started += paused
        packages = {"real_packages": engine.INSTALLED, "extra_paths": sites} if setting != "none" else {}
        inferred = record["install"].get("inferred") or {}
        if packages and inferred.get("installed_modules"):
            # Which module files a guess installed, read once from the folder's metadata (no package code runs): a
            # result whose search or confirmation runs imported one is graded at most tier B, or gets a note.
            packages["guessed"] = engine.guessed_table(sites, inferred["installed_modules"])
            inferred["guessed_module_files"] = {project: sum(len(files.get(project, ())) for files in
                                                             packages["guessed"]["files"].values())
                                                for project in sorted(inferred["installed_modules"])}
        old_tree, new_tree = pr.trees()
        record["base"], record["head"], record["base_rule"] = pr.base, pr.head, pr.base_rule
        record["base_check"] = {"expected_modified_py": len(expected), "found_modified_py": len(paths),
                                "overlap": len(expected & set(paths))}
        sources = []
        plan = []
        for path in paths:
            old_source, new_source = old_tree.read(path), new_tree.read(path)
            sources += [old_source or "", new_source or ""]
            if old_source is None or new_source is None:
                continue
            for change in functions.changes(old_source, new_source):
                plan.append((path, change))
        comparable = [f"{p}::{c['qualname']}" for p, c in plan if c["status"] in ("modified", "renamed")]
        comparable += [f"{p}::{c['qualname']}" for p, c in plan if c["status"] == "affected"][:max(0, MAX_FUNCTIONS - len(comparable))]
        chosen = pick(comparable, MAX_FUNCTIONS)
        # affected functions (unchanged code that reads a changed module-level name) fill only the room modified ones leave
        record["changes"] = {s: sum(c["status"] == s for _, c in plan)
                             for s in ("modified", "renamed", "affected", "cosmetic", "added", "removed", "unparsable", "uncovered")}
        # definitions that read a changed name beyond the 10 per file the checker takes (functions.MAX_AFFECTED)
        record["affected_beyond_cap"] = sum(c.get("skipped", 0) for _, c in plan if c["status"] == "uncovered")
        record["functions_capped"] = max(0, len(comparable) - MAX_FUNCTIONS)
        results = []
        for path, change in plan:
            key = f"{path}::{change.get('qualname')}"
            if change["status"] not in ("modified", "renamed", "affected") or key not in chosen:
                continue
            if time.monotonic() - started > PR_SECONDS:
                results.append({"path": path, "qualname": change["qualname"], "status": "unknown", "reason": "PR time budget spent",
                                "job_seconds": None, "load_seconds": None})
                continue
            function_load = loadavg()
            try:
                result = engine.check_change(old_tree, new_tree, path, change, budget=BUDGET, sources=sources, claim=row["title"],
                                             **packages)
            except Exception:
                result = {"path": path, "qualname": change["qualname"], "status": "error", "reason": traceback.format_exc()[-800:],
                          "job_seconds": None, "load_seconds": None}
            result["load_average"] = {"start": function_load, "end": loadavg()}
            repro = result.pop("repro", None)
            load = result.pop("load", None) or {}
            result["stand_ins"] = sorted({name for side in load.values() for name in (side or {}).get("stubbed", [])})
            if repro:
                folder = os.path.join(repro_dir, str(record["id"]))
                os.makedirs(folder, exist_ok=True)
                name = file_name(path, change["qualname"])   # the name the script's Run line gives
                with open(os.path.join(folder, name), "w") as handle:
                    handle.write(repro["script"])
                result["repro"] = {"file": f"{record['id']}/{name}", "sha256": repro["sha256"], "runs": repro["runs"], "reproduced": repro["reproduced"]}
            results.append(result)
        record["functions"] = results
        record["sandbox_layers"] = layers_seen(results)
        record["status"] = "done"
    except Exception:
        record["status"] = "error"
        record["reason"] = traceback.format_exc()[-800:]
    finally:
        pr.remove()
        shutil.rmtree(os.path.join(work, "install"), ignore_errors=True)
    record["seconds"] = round(time.monotonic() - started + paused, 1)
    record["load_average"] = {"start": load_at_start, "end": loadavg()}
    return record


def loadavg():
    """The machine's 1-, 5- and 15-minute load averages: how many inputs a function's seconds compare depends on them,
    so every pull request's record and every function's result keeps them at its start and end."""
    try:
        return [round(value, 2) for value in os.getloadavg()]
    except OSError:
        return None


def engine_version():
    """(the commit of the checkout the runner runs from, whether the engine's files differ from it): (None, None)
    outside a git checkout, such as a copy made with git archive.  A file of the engine's that git does not track
    (a module added and not committed) counts as a difference too."""
    def git(*args):
        done = subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else None
    dirty = git("status", "--porcelain", "--untracked-files=normal", "--", *ENGINE_PATHS)
    return git("rev-parse", "HEAD"), None if dirty is None else bool(dirty)


def unversioned(commit, dirty):
    """Why a run with this engine could not say what it was made with, or None."""
    if commit is None:
        return f"{ROOT} is not a git checkout, so the records could not name the engine's commit"
    if dirty is not False:
        return f"the engine's files ({', '.join(ENGINE_PATHS)}) differ from commit {commit[:12]}"
    return None


def provenance():
    """What the run was made with; stored in every record.  Which operating-system layers the sandbox had is a
    matter of each sandboxed process, not of the run: every function's result keeps those of the search's process
    ("layers"), every repro run its own, and the record what they were across the pull request ("sandbox_layers")."""
    import hypothesis
    commit, dirty = engine_version()
    return {"engine_commit": commit, "engine_dirty": dirty, "python": sys.version.split()[0],
            "hypothesis": hypothesis.__version__}


def layers_seen(functions):
    """The distinct sets of operating-system layers the sandboxed processes of a pull request's checks had (the
    search's and the repro runs'), each with how many processes had it."""
    from tq.claimcheck.cli import repro_runs
    seen = collections.Counter()
    for result in functions:
        runs = [result.get("layers")] + [run.get("layers") for run in repro_runs(result)]
        seen.update(json.dumps(layers, sort_keys=True) for layers in runs if layers)
    return [{"layers": json.loads(key), "processes": count} for key, count in sorted(seen.items())]


def unsafe(work):
    """Why packages from public repositories must not run here, or None.  Compiled code in a package is beyond the
    sandbox's audit hook, so the operating-system layers that hold against it have to be in force (cli.isolated)."""
    from tq.claimcheck import cli, sandbox
    layers = sandbox.isolation()
    if not cli.isolated(layers):
        return f"the sandbox is not isolated on this machine (run as root on Linux): {layers}"
    probe = os.path.join(work, "readable")
    with open(probe, "w") as handle:
        handle.write("yes")
    os.chmod(probe, 0o644)
    # `keep`: the work folder may be inside a folder the sandbox makes private (see sandbox.private_plan).
    out, _ = sandbox.run(["-c", f"print(open({probe!r}).read())"], b"", 20, keep=(work,))
    os.remove(probe)
    if (out or b"").strip() != b"yes":
        return f"the sandbox's unprivileged user cannot read {work}; pass --work a folder every user can enter"
    return None


def run_one(row, work, repro_dir, setting, made_with, torch_index="cpu"):
    """run_pr in a folder of the pull request's own.  Pull requests that run at the same time must not share
    one: each starts by clearing the install folder.  They share the install lock, work/install.lock."""
    folder = os.path.join(work, f"pr{int(row['id'])}")
    os.makedirs(folder, exist_ok=True)
    try:
        return {**run_pr(row, folder, repro_dir, setting, torch_index=torch_index, lock=os.path.join(work, "install.lock")),
                "made_with": made_with}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


FRAME_COLUMNS = ("id", "agent", "merged", "owner_repo", "number", "html_url", "title", "n_commits", "modified_py")


def read_frame(path):
    """{id: row} from the claim frame that frame_aidev.py writes (JSON lines).  Raises ValueError for anything else:
    a raw table of pull requests lacks the columns run_pr reads (owner_repo, n_commits, modified_py), and the
    checker's environment, which the runner runs in, has no library to read parquet."""
    if not path.endswith(".jsonl"):
        raise ValueError(f"{path} is not a claim frame: give the JSON lines file frame_aidev.py writes "
                         "(data/claim_frame.jsonl)")
    with open(path) as handle:
        rows = [json.loads(line) for line in handle if line.strip()]
    for row in rows:
        missing = [column for column in FRAME_COLUMNS if column not in row]
        if missing:
            raise ValueError(f"{path} is not a claim frame: a row lacks {', '.join(missing)}")
    return {int(row["id"]): row for row in rows}


def arguments(argv=None):
    """The command's options.  Two pull requests run at a time by default, as the plan's procedure says: the number
    changes the machine's load, and with it how many inputs a function's seconds compare."""
    parser = argparse.ArgumentParser()
    parser.add_argument("ids")
    parser.add_argument("out")
    parser.add_argument("--frame", default=os.path.join(HERE, "data", "claim_frame.jsonl"),
                        help="the claim frame frame_aidev.py writes (JSON lines)")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--work", default="/tmp/claimcheck-prs")
    parser.add_argument("--install", choices=("auto", "none"), default="auto",
                        help="install each repository's declared dependencies (auto, the plan's procedure) or use stand-ins (none)")
    parser.add_argument("--torch-index", choices=("cpu", "pypi"), default="cpu",
                        help="give every pip install PyTorch's index of builds for the CPU alone as an extra index (cpu) "
                             "or use PyPI alone (pypi)")
    parser.add_argument("--unversioned", action="store_true",
                        help="run although the records cannot name the engine's commit (not a git checkout) or the "
                             "engine's files differ from it; made_with then says so (unversioned_allowed)")
    return parser.parse_args(argv)


def main():
    args = arguments()
    try:
        frame = read_frame(args.frame)   # before the checker's environment is made, so a wrong frame stops at once
    except ValueError as error:
        sys.exit(str(error))
    why = unversioned(*engine_version())
    if why and not args.unversioned:
        sys.exit(f"refusing to run: {why}; commit the engine and run from a clean checkout, or pass --unversioned")
    os.makedirs(args.work, exist_ok=True)
    if args.install == "auto" and not os.environ.get(INSIDE):
        from tq.claimcheck import deps
        python = engine_environment(os.path.abspath(args.work), deps.TorchIndex(args.torch_index))
        os.execve(python, [python, os.path.abspath(__file__), *sys.argv[1:]], {**os.environ, INSIDE: "1"})
    ids = [int(line) for line in open(args.ids) if line.strip()]
    done = set()
    if os.path.exists(args.out):
        for line in open(args.out):
            try:
                done.add(json.loads(line)["id"])
            except (ValueError, KeyError):
                pass
    missing = [i for i in ids if i not in frame]
    if missing:
        sys.exit(f"{len(missing)} ids are not in the frame: {missing[:5]}")
    made_with = {**provenance(), "workers": args.workers}   # how many pull requests ran at once, which loads the machine
    if args.unversioned:
        made_with["unversioned_allowed"] = True
    why = unsafe(os.path.abspath(args.work)) if args.install == "auto" else None
    if why:
        sys.exit(f"refusing to run: {why}")
    todo = [i for i in ids if i not in done]
    repro_dir = os.path.join(os.path.dirname(os.path.abspath(args.out)), "repros")
    os.makedirs(repro_dir, exist_ok=True)
    print(f"{len(ids)} ids, {len(done)} done, {len(todo)} to run", flush=True)
    with ProcessPoolExecutor(args.workers) as executor, open(args.out, "a") as out:
        futures = {executor.submit(run_one, frame[i], os.path.abspath(args.work), repro_dir, args.install, made_with,
                                   args.torch_index): i for i in todo}
        for count, future in enumerate(as_completed(futures), 1):
            try:
                record = future.result()
            except BrokenProcessPool:
                sys.exit("a worker process died; pull requests not recorded yet run when this command is run again")
            except Exception:
                record = {"id": futures[future], "status": "error", "reason": traceback.format_exc()[-800:],
                          "made_with": made_with}
            out.write(json.dumps(record, default=str) + "\n")
            out.flush()
            found = sum(f.get("status") == "counterexample" for f in record.get("functions", []))
            print(f"[{count}/{len(todo)}] {record['id']} {record.get('status')} install={record.get('install', {}).get('status')} "
                  f"functions={len(record.get('functions', []))} counterexamples={found} {record.get('seconds')}s", flush=True)


if __name__ == "__main__":
    main()
