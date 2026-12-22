"""Claim Check on AIDev agent pull requests that claim to preserve behavior.

The frame is built by frame_aidev.py: agent PRs whose title claims a refactor,
cleanup, simplification or optimization, and that modify at least one Python
file.  For each PR this script fetches the base and head commits with git (blobs
on demand), runs the checker on every changed function of every modified Python
file, and appends one JSON line per PR.  At most MAX_FUNCTIONS per PR: modified
and renamed functions first (a fixed hash picks them when there are more), then
"affected" ones (unchanged code that reads a changed module-level name; at most
10 per file, the rest counted as uncovered) in file and name order.  A PR has
PR_SECONDS from the start of its fetch; functions not reached by then are
recorded as unknown.  Repro scripts are written to repros/<id>/ next to the output, under
the file name their Run line gives.  Re-running resumes.

Dependencies (PLAN.md, Procedure, "Dependencies"; --install auto, the default).  The runner first makes
one bare virtual environment for the checker (Hypothesis at the version the published validations ran
with, nothing else) and runs itself again inside it, so that the sandbox sees the standard library, the
checker's own packages and, for each pull request, only what that pull request's repository declares.
For each pull request it copies the files of the base commit and installs what they declare by the
GitHub Action's rule (tq/claimcheck/action.py, install_command: a requirements file, else the
dependencies in pyproject.toml, else the project itself) with `pip install --target` into a fresh
directory, with a 15-minute limit.  The install runs third-party build code, so it runs as a user id
that nothing else uses (when the runner is root) and with an environment that holds no credentials:
PATH, HOME, the proxy address and its certificate only.  The installed packages are imported only inside
the sandbox (no network, unprivileged user), through engine.INSTALLED and an extra path; the runner
never imports them, and .pth files in that directory are never run.  A pull request's 15 minutes for
checks start when its install ends.  --install none checks with stand-ins for every package outside
the standard library, as the dev run of 13 Dec did.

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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, ROOT)

MAX_FUNCTIONS = 25
PR_SECONDS = 900
BUDGET = {"max_examples": 300, "seconds": 10.0, "call_timeout": 1.0}
ENGINE_PACKAGES = ("hypothesis==6.173.2",)   # the version the published validations ran with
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


def install(pr, work, setting):
    """Install what the pull request's repository declares at its base commit, by the Action's rule, into a
    fresh directory.  Returns (the directory, or None when nothing was installed; a record for the output)."""
    from tq.claimcheck import action
    started = time.monotonic()
    info = {"setting": setting}
    if setting == "none":
        info["status"] = "off"
        return None, info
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
        return None, info
    try:
        declared = action.install_command("auto", base)
        if declared is None:
            info.update(status="nothing_declared", seconds=round(time.monotonic() - started, 1))
            return None, info
        options = [c for c in declared[4:] if c != action.PIP_QUIET]
        info["command"] = action.scrub("pip install " + " ".join(options))
        command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check", "--no-warn-script-location",
                   "--no-input", "--target", site, *options]
        environment = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": home, "LANG": "C.UTF-8", "TMPDIR": home,
                       **{name: os.environ[name] for name in PROXY_VARIABLES if name in os.environ}}
        certificate = certificate_copy(root)
        if certificate:
            environment.update(PIP_CERT=certificate, SSL_CERT_FILE=certificate, REQUESTS_CA_BUNDLE=certificate)
        if options[-1:] == ["."]:
            environment.update(action.pretend_version(base))
        if os.getuid() == 0:
            for path in (site, home, base):
                hand_over(path, INSTALL_UID)
            command = ["setpriv", f"--reuid={INSTALL_UID}", f"--regid={INSTALL_UID}", "--clear-groups", "--", *command]
            info["user"] = f"uid {INSTALL_UID}"
        else:
            info["user"] = "the runner's own (not root)"
        try:
            left = max(1.0, action.INSTALL_SECONDS - (time.monotonic() - started))
            done = subprocess.run(command, cwd=base, env=environment, capture_output=True, text=True, timeout=left)
        except subprocess.TimeoutExpired:
            info.update(status="timed_out", seconds=round(time.monotonic() - started, 1))
            return None, info
        info["seconds"] = round(time.monotonic() - started, 1)
        if done.returncode != 0:
            info.update(status="failed", reason=action.failure_line((done.stdout or "") + (done.stderr or "")))
            return None, info
        info["status"] = "installed"
        info["packages"] = sorted(name for name in os.listdir(site) if name.endswith((".dist-info", ".egg-info")))[:200]
        return site, info
    finally:
        shutil.rmtree(base, ignore_errors=True)


def run_pr(row, work, repro_dir, setting="none", pr=None):
    """One output record for one pull request (`pr`: an already fetched PullRequest, for tests)."""
    from tq.claimcheck import engine, functions
    from tq.claimcheck.repro import file_name
    from tq.claimcheck.prsource import PullRequest
    started = time.monotonic()
    owner, repo = row["owner_repo"].split("/", 1)
    record = {"id": int(row["id"]), "agent": row["agent"], "merged": bool(row["merged"]), "repo": row["owner_repo"],
              "number": int(row["number"]), "url": row["html_url"], "title": row["title"], "claim": claim_type(row["title"]),
              "tier": row.get("tier"), "claim_snippet": row.get("claim_snippet")}
    pr = pr or PullRequest(owner, repo, int(row["number"]), work, commits=int(row["n_commits"] or 1)).fetch()
    if pr.error:
        record.update(status="unavailable", reason=pr.error, seconds=round(time.monotonic() - started, 1))
        pr.remove()
        return record
    try:
        try:
            site, record["install"] = install(pr, work, setting)
        except Exception:
            site, record["install"] = None, {"setting": setting, "status": "error", "reason": traceback.format_exc()[-300:]}
        started += record["install"].get("seconds", 0)   # the 15 minutes for checks start when the install ends
        packages = {"real_packages": engine.INSTALLED, "extra_paths": [site] if site else []} if setting != "none" else {}
        old_tree, new_tree = pr.trees()
        changed = pr.changed_files()
        expected = set(row["modified_py"] if row["modified_py"] is not None else [])
        paths = sorted(p for s, p in changed if s == "M" and p.endswith(".py") and not TEST_PATH.search(p))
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
                results.append({"path": path, "qualname": change["qualname"], "status": "unknown", "reason": "PR time budget spent"})
                continue
            try:
                result = engine.check_change(old_tree, new_tree, path, change, budget=BUDGET, sources=sources, claim=row["title"],
                                             **packages)
            except Exception:
                result = {"path": path, "qualname": change["qualname"], "status": "error", "reason": traceback.format_exc()[-800:]}
            repro = result.pop("repro", None)
            result.pop("load", None)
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
    todo = [i for i in ids if i not in done and i in frame]
    repro_dir = os.path.join(os.path.dirname(os.path.abspath(args.out)), "repros")
    os.makedirs(repro_dir, exist_ok=True)
    print(f"{len(ids)} ids, {len(done)} done, {len(todo)} to run", flush=True)
    with ProcessPoolExecutor(args.workers) as executor, open(args.out, "a") as out:
        futures = {executor.submit(run_pr, frame[i], os.path.join(args.work, f"w{n % args.workers}"), repro_dir, args.install): i
                   for n, i in enumerate(todo)}
        for count, future in enumerate(as_completed(futures), 1):
            try:
                record = future.result()
            except Exception:
                record = {"id": futures[future], "status": "error", "reason": traceback.format_exc()[-800:]}
            out.write(json.dumps(record, default=str) + "\n")
            out.flush()
            found = sum(f.get("status") == "counterexample" for f in record.get("functions", []))
            print(f"[{count}/{len(todo)}] {record['id']} {record.get('status')} install={record.get('install', {}).get('status')} "
                  f"functions={len(record.get('functions', []))} counterexamples={found} {record.get('seconds')}s", flush=True)


if __name__ == "__main__":
    main()
