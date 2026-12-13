"""Running untrusted code: a separate Python process with an unprivileged user and resource limits.

Layers, outermost first: the container the checker runs in; a process running as
the `nobody` user (when the checker runs as root) in its own session, with no
writable directory, no inherited environment, and limits on CPU time, memory,
file size (zero: no file can be written), open files and processes (zero: no
fork, no threads); inside it, a Python audit hook that refuses file writes,
sockets, subprocesses and ctypes.  The audit hook is not a security boundary on
its own; the operating-system limits are what hold if it is bypassed.
"""
import json
import os
import resource
import signal
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BOOT = f"import sys; sys.path.insert(0, {ROOT!r}); from tq.claimcheck.child import main; main()"
NOBODY = 65534


def _limits(cpu_seconds, memory_mb, drop):
    def apply():
        os.setsid()
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb << 20, memory_mb << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        if drop and os.getuid() == 0:
            os.setgroups([])
            os.setgid(NOBODY)
            os.setuid(NOBODY)
            resource.setrlimit(resource.RLIMIT_NPROC, (0, 0))
    return apply


def environment(hash_seed):
    return {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC",
            "PYTHONHASHSEED": str(hash_seed), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}


def run(args, stdin, seconds, memory_mb=2048, hash_seed=0, drop=True):
    process = subprocess.Popen([sys.executable, "-s", "-P", "-B", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, cwd="/", env=environment(hash_seed),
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


def run_job(job, seconds=60, memory_mb=2048, drop=True):
    out, code = run(["-c", BOOT], json.dumps(job, default=repr).encode(), seconds, memory_mb, job.get("hash_seed", 0), drop)
    if out is None:
        return {"status": "unknown", "reason": "the sandbox process ran out of time"}
    try:
        return json.loads(out.decode("utf-8", "replace"))
    except json.JSONDecodeError:
        return {"status": "unknown", "reason": f"the sandbox process exited ({code}) without a result"}


def run_script(script, seconds=60, hash_seed=0, memory_mb=2048, drop=True):
    """Run a repro script; return its CLAIMCHECK-RESULT line as data."""
    boot = "import sys; source = sys.stdin.read(); exec(compile(source, 'repro.py', 'exec'), {'__name__': '__main__'})"
    out, code = run(["-c", boot], script.encode(), seconds, memory_mb, hash_seed, drop)
    if out is None:
        return {"ran": False, "reason": "timed out"}
    for line in reversed(out.decode("utf-8", "replace").splitlines()):
        if line.startswith("CLAIMCHECK-RESULT "):
            data = json.loads(line[len("CLAIMCHECK-RESULT "):])
            data["ran"] = True
            return data
    return {"ran": False, "reason": f"no result line (exit {code})"}
