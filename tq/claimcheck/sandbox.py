"""Running untrusted code: a separate Python process with an unprivileged user and resource limits.

Layers, outermost first: the container the checker runs in; a process running as
the `nobody` user (when the checker runs as root) in its own session and its own
network namespace (no interfaces but a loopback that is down), with
no_new_privs set, no writable directory, no inherited environment, and limits on
CPU time, memory, file size (zero: no file can be written), open files and
processes (at most 64 tasks for the unprivileged user, so thread pools work);
inside it, a Python audit hook that refuses file writes, sockets, fork, exec,
subprocesses and ctypes (it allows an unconnected AF_UNIX socket, which an asyncio
event loop makes to wake itself).  The audit hook is not a
security boundary on its own; the operating-system layers are what hold if it is
bypassed.  Layers the host does not allow (a network namespace needs root) are
skipped, and `isolation()` reports which ones were in force.
"""
import ctypes
import json
import os
import resource
import signal
import subprocess
import sys

try:
    _LIBC = ctypes.CDLL(None, use_errno=True)
except OSError:  # pragma: no cover
    _LIBC = None
PR_SET_NO_NEW_PRIVS = 38

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BOOT = f"import sys; sys.path.insert(0, {ROOT!r}); from tq.claimcheck.child import main; main()"
NOBODY = 65534


def _limits(cpu_seconds, memory_mb, drop):
    def apply():
        os.setsid()
        if drop and hasattr(os, "unshare") and os.getuid() == 0:
            try:
                os.unshare(os.CLONE_NEWNET)
            except OSError:
                pass
        if _LIBC is not None:
            _LIBC.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb << 20, memory_mb << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        if drop and os.getuid() == 0:
            os.setgroups([])
            os.setgid(NOBODY)
            os.setuid(NOBODY)
            # Threads are allowed (a thread pool is ordinary code); new processes are refused by the
            # child's audit hook (os.fork, subprocess, os.exec*, os.posix_spawn) and capped here.
            resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))
    return apply


TZ = "XST+3:30"   # local time 3h30 behind UTC, no daylight saving: code that mixes local time and UTC shows it


# Variables that numpy (OpenBLAS) and scikit-learn (OpenMP) set for themselves on import when they are missing,
# with the values they set.  The audit hook refuses a change to the process's environment, so without these the
# packages, and all that import them, could only be stand-ins.
SET_ON_IMPORT = {"OPENBLAS_MAIN_FREE": "1", "GOTOBLAS_MAIN_FREE": "1", "KMP_DUPLICATE_LIB_OK": "True", "KMP_INIT_AT_FORK": "FALSE"}


def environment(hash_seed, path=()):
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": TZ,
           "PYTHONHASHSEED": str(hash_seed), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", **SET_ON_IMPORT}
    if path:   # directories a repro script also searches for installed packages (see repro.py)
        env["CLAIMCHECK_PATH"] = os.pathsep.join(path)
    return env


def run(args, stdin, seconds, memory_mb=2048, hash_seed=0, drop=True, path=()):
    process = subprocess.Popen([sys.executable, "-s", "-P", "-B", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, cwd="/", env=environment(hash_seed, path),
                               preexec_fn=_limits(int(seconds) + 5, memory_mb, drop))
    try:
        out, _ = process.communicate(stdin, timeout=seconds + 10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.communicate()
        return None, "timed out"
    return out, process.returncode


PROBE = """
import os, socket, json
out = {"uid": os.getuid(), "no_new_privs": None, "network": "reachable"}
try:
    out["no_new_privs"] = open("/proc/self/status").read().split("NoNewPrivs:")[1].split()[0] == "1"
except Exception:
    pass
names = [n for _, n in socket.if_nameindex()] if hasattr(socket, "if_nameindex") else []
out["interfaces"] = names
out["network"] = "isolated" if names in ([], ["lo"]) else "shared"
print(json.dumps(out))
"""


def isolation(drop=True):
    """Which operating-system layers the sandbox gets on this host."""
    out, code = run(["-c", PROBE], b"", 20, drop=drop)
    try:
        return json.loads((out or b"{}").decode())
    except json.JSONDecodeError:
        return {"error": f"probe exited {code}"}


def unreadable_by_nobody(root=ROOT):
    """The first path the unprivileged user cannot reach on the way to the checker's own code, or None.

    When the checker runs as root, the code under test runs as `nobody`, which must be able to import
    the checker itself.  A checkout inside a private directory (mode 700) cannot be, and every check
    would then come back unknown."""
    import stat
    target = os.path.join(root, "tq", "claimcheck", "child.py")
    path = os.path.sep
    for part in os.path.dirname(target).split(os.path.sep)[1:]:
        path = os.path.join(path, part)
        try:
            if not os.stat(path).st_mode & stat.S_IXOTH:
                return path
        except OSError:
            return path
    try:
        return None if os.stat(target).st_mode & stat.S_IROTH else target
    except OSError:
        return target


def run_job(job, seconds=60, memory_mb=2048, drop=True):
    out, code = run(["-c", BOOT], json.dumps(job, default=repr).encode(), seconds, memory_mb, job.get("hash_seed", 0), drop)
    if out is None:
        return {"status": "unknown", "reason": "the sandbox process ran out of time"}
    try:
        return json.loads(out.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        blocked = unreadable_by_nobody() if drop and os.getuid() == 0 else None
        if blocked:
            return {"status": "unknown", "reason": f"the sandbox runs the code as the `nobody` user, which cannot read {blocked}:"
                                                   " install the package, or make the checkout world-readable"}
        if code == -signal.SIGXCPU:   # its processor-time limit (see _limits): the code went on past every time limit
            return {"status": "unknown", "reason": "the sandbox process ran out of time (the code under test kept running "
                                                   "after the checker's time limits)"}
        if code == -signal.SIGKILL:
            return {"status": "unknown", "reason": "the sandbox process was killed (out of processor time or memory)"}
        return {"status": "unknown", "reason": f"the sandbox process exited ({code}) without a result"}


# Run ahead of a repro script, as one program read from standard input (`python -`): the script then runs at
# the same depth of the interpreter's C stack as `python3 repro.py` and the search itself, where running it
# through exec() would cost three levels of C recursion (a nested-repr counterexample at the limit would not
# repeat).  Its names start with _cc_ so the script cannot meet them.
REPRO_PRELUDE = """import sys as _cc_sys
_cc_hooked = []


def _cc_audit(event, args):
    # The checker's own audit hook, from the copy of the checker the script carries, once the script
    # has loaded it: the script loads it before anything else (the installed packages it imports, the
    # two versions of the code).  It records what it refuses where the script's runs see it, so a run
    # that tried to write a file or open a socket is set aside.
    if not _cc_hooked:
        found = getattr(_cc_sys.modules.get("claimcheck_repro.child"), "audit", None)
        if found is None:
            return
        _cc_hooked.append(found)
    _cc_hooked[0](event, args)


if SANDBOXED:
    # Loading ctypes for the first time opens the interpreter's own library, which the hook refuses, and numpy
    # loads it.  In the search Hypothesis has loaded it before the hook is there; here nothing has.  (Python 3.13
    # goes on without that library; on 3.12 the import fails, and numpy's with it.)
    try:
        import ctypes as _cc_ctypes
    except ImportError:
        pass
    _cc_sys.addaudithook(_cc_audit)
"""


def run_script(script, seconds=60, hash_seed=0, memory_mb=2048, drop=True, path=()):
    """Run a repro script, as the checker confirms a counterexample; return its CLAIMCHECK-RESULT line as
    data.  Sandboxed runs get the operating-system layers and the checker's audit hook, as the search did."""
    prelude = REPRO_PRELUDE.replace("SANDBOXED", "True" if drop else "False")
    out, code = run(["-"], (prelude + script).encode(), seconds, memory_mb, hash_seed, drop, path)
    if out is None:
        return {"ran": False, "reason": "timed out"}
    for line in reversed(out.decode("utf-8", "replace").splitlines()):
        if line.startswith("CLAIMCHECK-RESULT "):
            data = json.loads(line[len("CLAIMCHECK-RESULT "):])
            data["ran"] = True
            return data
    if code == -signal.SIGXCPU:
        return {"ran": False, "reason": "timed out"}
    return {"ran": False, "reason": f"no result line (exit {code})"}
