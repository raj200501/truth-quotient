"""Claim Check on AIDev agent pull requests that claim to preserve behavior.

The frame is built by frame_aidev.py: agent PRs whose title claims a refactor,
cleanup, simplification or optimization, and that modify at least one Python
file.  For each PR this script fetches the base and head commits with git (blobs
on demand), runs the checker on every changed function of every modified Python
file and on every definition moved from one Python file to another (paired across
files by tq/claimcheck/moves.py: out of a modified or deleted file, into an added or
modified one), and appends one JSON line per PR.  At most MAX_FUNCTIONS per PR: modified
and renamed functions first, then moved ones (a fixed hash picks them when there are more),
then "affected" ones (unchanged code that reads a changed module-level name; at most
10 per file, the rest counted as uncovered) in file and name order.  A PR has
PR_SECONDS from the start of its fetch; functions not reached by then are
recorded as unknown.  Repro scripts are written to repros/<id>/ next to the output, under
the file name their Run line gives.  Re-running resumes.

Dependencies (PLAN.md, Procedure, "Dependencies"; --install auto, the default).  The runner first makes
one bare virtual environment for the checker (Hypothesis at the version the published validations ran
with, nothing else) and runs itself again inside it, so that the sandbox sees the standard library, the
checker's own packages and, for each pull request, only what that pull request's repository declares.
For each pull request it copies the files of the base commit, finds what they declare by the GitHub
Action's rule (tq/claimcheck/action.py, install_command: a requirements file, else the dependencies in
pyproject.toml, else the project's build), and installs the named requirements from wheels only
(`pip install --only-binary=:all: --target`) into one fresh directory, with a 15-minute limit.  When a requirement
has no wheel, pip names it (or the requirement that needs it): that one is left out and the rest are installed
together again; only when pip names none of them are they installed one after another into the same directory
(PLAN.md, revision 23: one folder each had filled the disk with copies of the same dependencies).  Installing
a wheel runs none of the package's code, so no third-party code runs outside the sandbox; editables,
paths, URLs, other indexes and projects that declare dependencies only through their build (setup.py)
are left out and recorded.  The install also runs as a user id that nothing else uses (when the runner
is root) and with an environment that holds no credentials: PATH, HOME, the proxy address and its
certificate only.  The installed packages are imported only inside the sandbox (no network,
unprivileged user), through engine.INSTALLED and extra paths; the runner never imports them, and .pth
files in those directories are never run.  A pull request's 15 minutes for
checks start when its install ends.  --install none checks with stand-ins for every package outside
the standard library, as the dev run of 13 Dec did.

The runner refuses to start with --install auto unless the sandbox runs code as the unprivileged user,
without a network and with no_new_privs, and that user can read the work folder.  Every record names the
engine commit, Python and Hypothesis it was made with.  A pull request that a crash of the runner cut
short is not recorded, so running again takes it up again.  summarize.py turns the records into the
funnel and the pilot's reach rule (KC1).

Usage: python run_aidev.py IDS.txt OUT.jsonl [--workers 3] [--frame FRAME.jsonl] [--install auto|none]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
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
RESUME_RETRIES = 5                           # a large download cut off by the network resumes instead of failing the install
INSTALL_UID = 50000                          # no account uses this id: the install's files belong to nobody else
PROXY_VARIABLES = ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "NO_PROXY", "no_proxy")
INSIDE = "CLAIMCHECK_PILOT_ENGINE"           # set once the runner runs inside the checker's environment
TEST_PATH = re.compile(r"(?:^|/)(?:tests?|testing)/|(?:^|/)test_[^/]*\.py$|_test\.py$|(?:^|/)conftest\.py$")
PERF = re.compile(r"(^perf(\(.+?\))?!?:)|\b(optimi[sz](e|ed|es|ation)|speed ?up|faster)\b", re.I)
REFACTOR = re.compile(r"(^(refactor|style|cleanup)(\(.+?\))?!?:)|\b(refactor(ing|ed)?|no (functional|behaviou?r(al)?) changes?|"
                      r"behaviou?r[- ]preserving|clean ?up|simplif(y|ied|ies))\b", re.I)


def claim_type(title):
    perf, refactor = bool(PERF.search(title or "")), bool(REFACTOR.search(title or ""))
    return "both" if perf and refactor else "perf" if perf else "refactor" if refactor else "other"


def pick(results_order, limit):
    ranked = sorted(results_order, key=lambda key: hashlib.sha256(key.encode()).hexdigest())
    return set(ranked[:limit])


def engine_environment(work):
    """The checker's bare virtual environment (made once, then reused): the path of its python."""
    venv = os.path.join(work, "engine-venv")
    python = os.path.join(venv, "bin", "python")
    if not os.path.exists(os.path.join(venv, "ready")):
        shutil.rmtree(venv, ignore_errors=True)
        subprocess.run([sys.executable, "-m", "venv", venv], check=True)
        subprocess.run([python, "-m", "pip", "install", "-q", "--disable-pip-version-check", *ENGINE_PACKAGES], check=True)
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
    with open(path, encoding="utf-8", errors="replace") as handle:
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
        (requirements if named(requirement) else skipped).append(requirement[:120])
    return requirements, links, skipped


NO_WHEEL = re.compile(r"Could not find a version that satisfies the requirement ([A-Za-z0-9][A-Za-z0-9._-]*)[^\n(]*"
                      r"((?:\([^)\n]*\)\s*)*)")


def resume_option():
    """pip's option to resume a download the network cut off (pip 25.1 and later; older pips have none)."""
    try:
        from importlib.metadata import version
        major, minor = (int(part) for part in version("pip").split(".")[:2])
    except Exception:
        return []
    return ["--resume-retries", str(RESUME_RETRIES)] if (major, minor) >= (25, 1) else []


def canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def without_wheel(output, wanted):
    """The requirements in `wanted` that pip's failure names as having no wheel, directly or through a requirement
    of theirs ("(from parent)"); empty when the message names none of them."""
    names = {canonical(re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", r.strip()).group(0)): r for r in wanted}
    found = []
    for match in NO_WHEEL.finditer(output):
        name = canonical(match.group(1))
        parents = [p.strip() for p in re.findall(r"\(from ([^)\n]*)\)", match.group(2)) if not p.startswith("versions:")]
        for candidate in [name, *(canonical(re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", p).group(0)) for p in parents
                                  if re.match(r"[A-Za-z0-9]", p))]:
            if candidate in names and names[candidate] not in found:
                found.append(names[candidate])
                break
    return found


def install(pr, work, setting):
    """Install what the pull request's repository declares at its base commit into fresh directories.
    Returns (the directories, empty when nothing was installed; a record for the output).

    Which file declares the dependencies follows the GitHub Action's rule (a requirements file, else the
    dependencies listed in pyproject.toml, else the project's build).  Unlike the Action, only named
    requirements are installed, and only from wheels (pip --only-binary=:all:): installing a wheel
    unpacks files and runs none of the package's code, so no third-party code runs outside the sandbox.
    A project that declares its dependencies only through its build (setup.py, dynamic metadata) gets
    nothing installed ("build_only"), and a requirement with no wheel for this Python is left out."""
    from tq.claimcheck import action
    started = time.monotonic()
    info = {"setting": setting}
    if setting == "none":
        info["status"] = "off"
        return [], info
    root = os.path.join(work, "install")
    shutil.rmtree(root, ignore_errors=True)
    site, home = os.path.join(root, "site"), os.path.join(root, "home")
    os.makedirs(site)
    os.makedirs(home)
    os.chmod(root, 0o755)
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
        info.update(status="copy_failed", reason=why, seconds=round(time.monotonic() - started, 1))
        return [], info
    try:
        declared = action.install_command("auto", base)
        options = [c for c in (declared or [])[4:] if c != action.PIP_QUIET]
        if declared is None:
            info["status"] = "nothing_declared"
        elif options == ["."]:
            info.update(status="build_only", reason="the dependencies are declared only through the project's build, "
                                                    "which would run its code; nothing was installed")
        if "status" in info:
            info["seconds"] = round(time.monotonic() - started, 1)
            return [], info
        if options[:1] == ["-r"]:
            info["declared_in"] = options[1]
            requirements, links, skipped = read_requirements(base, options[1])
        else:
            info["declared_in"] = "pyproject.toml"
            requirements, links, skipped = [o for o in options if named(o)], [], [o[:120] for o in options if not named(o)]
        info["requirements"], info["left_out"] = len(requirements), skipped[:20]
        if not requirements:
            info.update(status="nothing_installable", seconds=round(time.monotonic() - started, 1))
            return [], info
        environment = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": home, "LANG": "C.UTF-8", "TMPDIR": home,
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

        def pip(target, wanted):
            os.makedirs(target, exist_ok=True)
            if drop:
                hand_over(target, INSTALL_UID)
            command = [*drop, sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location",
                       "--no-input", "--only-binary=:all:", *resume_option(), "--target", target,
                       *[a for link in links for a in ("--find-links", link)], *wanted]
            left = action.INSTALL_SECONDS - (time.monotonic() - started)
            if left < 5:
                raise subprocess.TimeoutExpired(command, 0)
            return subprocess.run(command, cwd=home, env=environment, capture_output=True, text=True, timeout=left)

        def output(done):
            return (done.stdout or "") + (done.stderr or "")

        def fresh(target):
            shutil.rmtree(target, ignore_errors=True)
            os.makedirs(target)

        try:
            # One requirement without a wheel fails the whole install.  pip names the first such requirement it
            # meets (or the requirement that needs it); that one is left out and the rest are installed together
            # again, into the same folder, so shared dependencies are installed once.  Only when pip's message
            # names none of the requirements (a version conflict, say) are they installed one after another,
            # still into that one folder, where a package already there is kept.
            wanted, failed = list(requirements), []
            done = pip(site, wanted)
            if done.returncode != 0:
                info["joint_install"] = action.failure_line(output(done))
            rounds = 0
            while done.returncode != 0 and wanted and rounds < RETRY_ROUNDS:
                rounds += 1
                left_out = without_wheel(output(done), wanted)
                if not left_out:
                    break
                failed += [f"{r}: " + action.failure_line(output(done))[:150] for r in left_out]
                wanted = [r for r in wanted if r not in left_out]
                fresh(site)
                if wanted:
                    done = pip(site, wanted)
            if wanted and done.returncode != 0:
                info["one_at_a_time"] = True
                fresh(site)
                for requirement in wanted:
                    one = pip(site, [requirement])
                    if one.returncode != 0:
                        failed.append(f"{requirement}: " + action.failure_line(output(one))[:150])
            sites = [site] if any(name.endswith(".dist-info") for name in os.listdir(site)) else []
        except subprocess.TimeoutExpired:
            info.update(status="timed_out", seconds=round(time.monotonic() - started, 1))
            return [], info
        info["seconds"] = round(time.monotonic() - started, 1)
        info["not_installed"] = failed[:20]
        info["status"] = "installed" if not failed else "partly_installed" if sites else "failed"
        info["packages"] = sorted({name for target in sites for name in os.listdir(target)
                                   if name.endswith((".dist-info", ".egg-info"))})[:200]
        return sites, info
    finally:
        shutil.rmtree(base, ignore_errors=True)


def run_pr(row, work, repro_dir, setting="none", pr=None):
    """One output record for one pull request (`pr`: an already fetched PullRequest, for tests)."""
    from tq.claimcheck import engine, moves
    from tq.claimcheck.repro import file_name
    from tq.claimcheck.prsource import PullRequest
    started = time.monotonic()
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
    try:
        try:
            sites, record["install"] = install(pr, work, setting)
        except Exception:
            sites, record["install"] = [], {"setting": setting, "status": "error", "reason": traceback.format_exc()[-300:]}
        started += record["install"].get("seconds", 0)   # the 15 minutes for checks start when the install ends
        packages = {"real_packages": engine.INSTALLED, "extra_paths": sites} if setting != "none" else {}
        old_tree, new_tree = pr.trees()
        changed = pr.changed_files()
        expected = set(row["modified_py"] if row["modified_py"] is not None else [])
        paths = sorted(p for s, p in changed if s == "M" and p.endswith(".py") and not TEST_PATH.search(p))
        record["base"], record["head"], record["base_rule"] = pr.base, pr.head, pr.base_rule
        record["base_check"] = {"expected_modified_py": len(expected), "found_modified_py": len(paths),
                                "overlap": len(expected & set(paths))}
        # Definitions moved from one file to another (out of a modified or a deleted file, into an added or a
        # modified one) are paired across files and compared like modified ones (tq/claimcheck/moves.py).
        statuses = [(s, p) for s, p in changed if s in ("M", "A", "D") and p.endswith(".py") and not TEST_PATH.search(p)]
        rows = moves.plan(old_tree, new_tree, statuses)
        sources = []
        plan = []
        for path in paths:
            old_source, new_source = old_tree.read(path), new_tree.read(path)
            sources += [old_source or "", new_source or ""]
            if old_source is None or new_source is None:
                continue
            for change in rows.get(path, ()):
                plan.append((path, change))
        deleted = [(path, change) for path in sorted(p for s, p in statuses if s == "D") for change in rows.get(path, ())]
        primary = [f"{p}::{c['qualname']}" for p, c in plan if c["status"] in ("modified", "renamed")]
        moved = [f"{p}::{c['qualname']}" for p, c in plan + deleted if c["status"] == "moved"]
        # Modified and renamed functions first; definitions moved to another file fill the room they leave, and affected
        # functions (unchanged code that reads a changed module-level name) the room both leave.
        chosen = pick(primary, MAX_FUNCTIONS) | pick(moved, max(0, MAX_FUNCTIONS - len(primary)))
        chosen |= set([f"{p}::{c['qualname']}" for p, c in plan if c["status"] == "affected"][:max(0, MAX_FUNCTIONS - len(primary) - len(moved))])
        record["changes"] = {s: sum(c["status"] == s for _, c in plan)
                             for s in ("modified", "renamed", "affected", "cosmetic", "added", "removed", "unparsable", "uncovered")}
        # moved: paired with a definition in another file (out of a modified or a deleted file); moved_refused: a
        # definition that left its module, for which a candidate was found and refused (the record's "removed" counts
        # only modified files, as before).  Recorded only for a pull request that has them.
        refused = [{"path": p, "qualname": c["qualname"], "reason": c["reason"]}
                   for p, c in plan + deleted if c["status"] == "removed" and c.get("reason")]
        if moved or refused:
            record["changes"]["moved"] = len(moved)
            record["changes"]["moved_refused"] = len(refused)
        if refused:
            record["moved_refused"] = refused[:MAX_FUNCTIONS]
        plan += deleted
        # definitions that read a changed name beyond the 10 per file the checker takes (functions.MAX_AFFECTED)
        record["affected_beyond_cap"] = sum(c.get("skipped", 0) for _, c in plan if c["status"] == "uncovered")
        record["functions_capped"] = max(0, len(primary) + len(moved) - MAX_FUNCTIONS)
        results = []
        # (moved definitions run last, after the functions the pull request changed in place, as they are chosen)
        for path, change in [x for x in plan if x[1]["status"] != "moved"] + [x for x in plan if x[1]["status"] == "moved"]:
            key = f"{path}::{change.get('qualname')}"
            if change["status"] not in engine.COMPARED or key not in chosen:
                continue
            if time.monotonic() - started > PR_SECONDS:
                results.append({"path": path, "qualname": change["qualname"], "status": "unknown", "reason": "PR time budget spent",
                                **engine.moved_fields(change)})
                continue
            own = sources
            if change["status"] == "moved":   # call sites of a moved definition: in its old file and its new one as well
                own = sources + [old_tree.read(path) or "", new_tree.read(change["moved_to"]["path"]) or ""]
            try:
                result = engine.check_change(old_tree, new_tree, path, change, budget=BUDGET, sources=own, claim=row["title"],
                                             **packages)
            except Exception:
                result = {"path": path, "qualname": change["qualname"], "status": "error", "reason": traceback.format_exc()[-800:],
                          **engine.moved_fields(change)}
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
        record["status"] = "done"
    except Exception:
        record["status"] = "error"
        record["reason"] = traceback.format_exc()[-800:]
    finally:
        pr.remove()
        shutil.rmtree(os.path.join(work, "install"), ignore_errors=True)
    record["seconds"] = round(time.monotonic() - started + record.get("install", {}).get("seconds", 0), 1)
    return record


def provenance():
    """What the run was made with; stored in every record."""
    def git(*args):
        done = subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True)
        return done.stdout.strip() if done.returncode == 0 else None
    import hypothesis
    dirty = git("status", "--porcelain", "--untracked-files=no", "--", "tq/claimcheck", os.path.relpath(__file__, ROOT))
    return {"engine_commit": git("rev-parse", "HEAD"), "engine_dirty": None if dirty is None else bool(dirty),
            "python": sys.version.split()[0], "hypothesis": hypothesis.__version__}


def unsafe(work):
    """Why packages from public repositories must not run here, or None.  Compiled code in a package is beyond the
    sandbox's audit hook, so the unprivileged user and the private network have to be in force."""
    from tq.claimcheck import cli, sandbox
    layers = sandbox.isolation()
    if not cli.isolated(layers):
        return f"the sandbox is not isolated on this machine (run as root on Linux): {layers}"
    probe = os.path.join(work, "readable")
    with open(probe, "w") as handle:
        handle.write("yes")
    os.chmod(probe, 0o644)
    out, _ = sandbox.run(["-c", f"print(open({probe!r}).read())"], b"", 20)
    os.remove(probe)
    if (out or b"").strip() != b"yes":
        return f"the sandbox's unprivileged user cannot read {work}; pass --work a folder every user can enter"
    return None


def run_one(row, work, repro_dir, setting, made_with):
    """run_pr in a folder of the pull request's own.  Pull requests that run at the same time must not share
    one: each starts by clearing the install folder."""
    folder = os.path.join(work, f"pr{int(row['id'])}")
    os.makedirs(folder, exist_ok=True)
    try:
        return {**run_pr(row, folder, repro_dir, setting), "made_with": made_with}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def read_frame(path):
    """{id: row} from the frame (JSON lines; a parquet file needs pandas)."""
    if path.endswith(".jsonl"):
        with open(path) as handle:
            rows = [json.loads(line) for line in handle if line.strip()]
    else:
        import pandas as pd
        rows = pd.read_parquet(path).to_dict("records")
    return {int(row["id"]): row for row in rows}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("ids")
    parser.add_argument("out")
    parser.add_argument("--frame", default=os.path.join(HERE, "data", "claim_frame.jsonl"))
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--work", default="/tmp/claimcheck-prs")
    parser.add_argument("--install", choices=("auto", "none"), default="auto",
                        help="install each repository's declared dependencies (auto, the plan's procedure) or use stand-ins (none)")
    args = parser.parse_args()
    os.makedirs(args.work, exist_ok=True)
    if args.install == "auto" and not os.environ.get(INSIDE):
        python = engine_environment(os.path.abspath(args.work))
        os.execve(python, [python, os.path.abspath(__file__), *sys.argv[1:]], {**os.environ, INSIDE: "1"})
    frame = read_frame(args.frame)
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
    made_with = provenance()
    why = unsafe(os.path.abspath(args.work)) if args.install == "auto" else None
    if why:
        sys.exit(f"refusing to run: {why}")
    todo = [i for i in ids if i not in done]
    repro_dir = os.path.join(os.path.dirname(os.path.abspath(args.out)), "repros")
    os.makedirs(repro_dir, exist_ok=True)
    print(f"{len(ids)} ids, {len(done)} done, {len(todo)} to run", flush=True)
    with ProcessPoolExecutor(args.workers) as executor, open(args.out, "a") as out:
        futures = {executor.submit(run_one, frame[i], os.path.abspath(args.work), repro_dir, args.install, made_with): i
                   for i in todo}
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
