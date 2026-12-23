"""Running untrusted code: a separate Python process with an unprivileged user and resource limits.

Layers, outermost first: the container the checker runs in; a process running as
the `nobody` user (when the checker runs as root) in its own session and its own
network namespace (no interfaces but a loopback that is down), with
no_new_privs set, no inherited environment, and limits on CPU time, memory, file
size, open files (1024) and processes (at most 64 tasks for the unprivileged user,
so thread pools work).

Files: a private temporary folder, where the host allows one.  When the checker runs
as root on Linux, the process gets a mount namespace of its own, with every mount made
private first (nothing done there reaches the host's mounts).  In it the whole file
system is read-only, and /tmp, /var/tmp, /dev/shm and the other folders every user may
write to (PRIVATE_DIRS) are empty folders of a tmpfs of its own, which holds 64 MiB in
all (memory the process's own limit does not count), gone when the process exits.  What the process needs from under one of them (the interpreter's
folders, the checker, a folder of installed packages under /tmp) is bound back in at
the same path, read-only, and the folders on the way to it keep the host's modes and
owners.  HOME, TMPDIR and the XDG and matplotlib folders point into the private /tmp,
and the file-size limit is 64 MiB.  Landlock comes with it, or neither does: the
process may write beneath the private folders (and to /dev/null) and nowhere else,
whatever it runs, and it may not trace, read the files of (through /proc/<pid>/root
and the like) or signal any process outside it, another sandbox's included.  Where
that layer cannot be set up (not root, no mount namespace, a kernel before 5.13 or
without Landlock), no file can be written at all, as before: the file-size limit is
zero and nothing in the environment points to a writable folder.  `isolation()` says
which applied, and why.

Inside the process, a Python audit hook (child.audit) refuses file writes, sockets,
fork, exec, subprocesses, memory maps and changes to environment variables.  While a
module is being imported (an installed package, a module of the standard library), it
lets the import change environment variables, map memory (anonymous, or a file it only
reads) and write inside the private folders, and nowhere else: jax and others set
variables when imported, polars maps memory, and matplotlib, polars and datasets need
a writable configuration, cache or temporary folder.  The code under test itself,
outside an import, can do neither.  Where the unprivileged user and private network
are in force, the hook does not refuse ctypes: installed packages run native code there
through their extension modules, which the hook cannot see, so refusing ctypes, as the
hook once did, protected nothing the operating-system layers do not, and it kept
PyTorch, the packages built on it, ray and pycryptodome from being imported.  Without
them (the checker without root) the hook is all that stands between the code and the
host, and it still refuses ctypes (child.NATIVE).  The audit hook is not a security
boundary on its own; the
operating-system layers are what hold if it is bypassed.  Layers the host does not
allow (a network namespace needs root) are skipped, and `isolation()` reports which
ones were in force.
"""
import ctypes
import json
import os
import resource
import signal
import stat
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
OPEN_FILES = 1024   # was 256, which a run of the pilot's pull requests ran out of

# The private temporary folder (see above).  The folders every user may write to: /tmp, /var/tmp and /dev/shm,
# and the others found on the machines the checker was built on (find / -xdev -type d -perm -0002) or that are
# usual on Linux.  Each one that exists is covered by a folder of one tmpfs; the rest of the file system is
# read-only, so a folder missing from this list is not writable either.
PRIVATE_DIRS = ("/tmp", "/var/tmp", "/dev/shm", "/run/lock", "/var/lock", "/var/lib/php/sessions", "/var/crash")
PRIVATE_BYTES = 64 << 20   # what the private folders hold in all, and the file-size limit while the layer is in force
PRIVATE_INODES = 16384     # files and folders they hold in all (these cost kernel memory that the size does not count)
MS_RDONLY, MS_NOSUID, MS_NODEV, MS_BIND, MS_REC, MS_PRIVATE = 1, 2, 4, 4096, 16384, 1 << 18
SYS_MOUNT_SETATTR, AT_FDCWD, AT_RECURSIVE, MOUNT_ATTR_RDONLY = 442, -100, 0x8000, 1   # Linux 5.12; one number on every architecture
# Landlock (Linux 5.13), which comes with the private folders or neither does: the process may write beneath them (and
# to /dev/null) and nowhere else, whatever it runs, compiled code included, and it may not trace, read the files of
# (/proc/<pid>/root and the like) or, from Linux 6.12, signal any process outside it, another sandbox's included.
SYS_LANDLOCK_CREATE_RULESET, SYS_LANDLOCK_ADD_RULE, SYS_LANDLOCK_RESTRICT_SELF = 444, 445, 446   # one number everywhere
LANDLOCK_VERSION, LANDLOCK_PATH_BENEATH = 1, 1
LANDLOCK_WRITE_FILE, LANDLOCK_REFER, LANDLOCK_TRUNCATE = 1 << 1, 1 << 13, 1 << 14   # REFER: ABI 2; TRUNCATE: ABI 3
LANDLOCK_WRITES = LANDLOCK_WRITE_FILE | sum(1 << n for n in range(4, 13))   # write a file, remove or make anything
LANDLOCK_SCOPES = 1 | 2   # abstract Unix sockets and signals of processes outside it (ABI 6)
LAYER_FAILED = b"\0claimcheck-private-folder-failed: "   # what the process writes when the layer cannot be set up
LAYER_EXIT = 113
_LAYER = {"failed": None}   # why the layer could not be set up on this host, once a run found out

if _LIBC is not None and sys.platform.startswith("linux"):
    _LIBC.mount.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p)


class _MountAttr(ctypes.Structure):
    _fields_ = [("attr_set", ctypes.c_uint64), ("attr_clr", ctypes.c_uint64), ("propagation", ctypes.c_uint64),
                ("userns_fd", ctypes.c_uint64)]


def _under(path, folder):
    return path == folder or path.startswith(folder.rstrip("/") + "/")


class _LandlockRuleset(ctypes.Structure):
    _fields_ = [("handled_access_fs", ctypes.c_uint64), ("handled_access_net", ctypes.c_uint64), ("scoped", ctypes.c_uint64)]


class _LandlockPath(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("allowed_access", ctypes.c_uint64), ("parent_fd", ctypes.c_int32)]


def landlock_abi():
    """The version of the kernel's Landlock interface, or 0 where it has none (or has it turned off)."""
    if _LIBC is None or not sys.platform.startswith("linux"):
        return 0
    abi = _LIBC.syscall(ctypes.c_long(SYS_LANDLOCK_CREATE_RULESET), None, ctypes.c_size_t(0), ctypes.c_uint32(LANDLOCK_VERSION))
    return max(abi, 0)


def private_plan(drop, keep=()):
    """(plan, None) for a run with the private temporary folder, or (None, why it is off).  `keep`: paths
    the process reads (installed packages, a repro script's import path); those under a folder made private,
    and the interpreter's and the checker's own, are bound back in, read-only."""
    if not drop:
        return None, "the code runs without the sandbox"
    if not sys.platform.startswith("linux") or _LIBC is None or not hasattr(os, "O_PATH"):
        return None, "it needs Linux"
    if not hasattr(os, "unshare"):
        return None, "it needs Python 3.12 or later (os.unshare)"
    if os.getuid() != 0:
        return None, "it needs root (a mount namespace of the sandbox's own)"
    abi = landlock_abi()
    if abi < 1:
        return None, "it needs Landlock (Linux 5.13 or later, with Landlock turned on)"
    if _LAYER["failed"]:
        return None, _LAYER["failed"]
    covered = []
    for name in PRIVATE_DIRS:
        real = os.path.realpath(name)
        if os.path.isdir(real) and real != "/" and real not in covered:
            covered.append(real)
    covered = [d for d in covered if not any(other != d and _under(d, other) for other in covered)]
    tmp = os.path.realpath("/tmp")
    if tmp not in covered:
        return None, "there is no /tmp folder"
    wanted = [os.path.join(ROOT, "tq"), sys.prefix, sys.exec_prefix, sys.base_prefix, sys.base_exec_prefix,
              os.path.dirname(os.path.abspath(sys.executable)), os.path.dirname(os.path.realpath(sys.executable)), *keep]
    binds = []
    for path in wanted:
        if not path or not os.path.exists(path):
            continue
        real = os.path.realpath(path)
        if real in covered:
            return None, f"the sandbox reads {path}, one of the folders it would make private"
        if any(_under(real, d) for d in covered) and real not in binds:
            binds.append(real)
    binds = [b for b in binds if not any(other != b and _under(b, other) for other in binds)]
    home, n = os.path.join(tmp, "home"), 0
    while any(_under(b, home) or _under(home, b) for b in binds):   # a host folder bound back in at that path
        n += 1
        home = os.path.join(tmp, f"home-{n}")
    return {"covered": covered, "binds": binds, "tmp": tmp, "home": home, "landlock": abi}, None


def _mount(source, target, fstype, flags, data):
    if _LIBC.mount(source, target, fstype, flags, data) != 0:
        error = ctypes.get_errno()
        raise OSError(error, f"mount {target.decode()}: {os.strerror(error)}")


def _mount_setattr(path, flags, attr_set=0, attr_clr=0):
    attr = _MountAttr(attr_set, attr_clr, 0, 0)
    if _LIBC.syscall(ctypes.c_long(SYS_MOUNT_SETATTR), ctypes.c_int(AT_FDCWD), ctypes.c_char_p(path), ctypes.c_uint(flags),
                     ctypes.byref(attr), ctypes.c_size_t(ctypes.sizeof(attr))) != 0:
        error = ctypes.get_errno()
        raise OSError(error, f"read-only remount of {path.decode()}: {os.strerror(error)}")


def _landlock(folders, abi):
    """Restrict the process with Landlock (see LANDLOCK_WRITES): it may write beneath `folders` and to /dev/null only."""
    writes = LANDLOCK_WRITES | (LANDLOCK_REFER if abi >= 2 else 0) | (LANDLOCK_TRUNCATE if abi >= 3 else 0)
    attr = _LandlockRuleset(writes, 0, LANDLOCK_SCOPES if abi >= 6 else 0)

    def failed(what):
        error = ctypes.get_errno()
        raise OSError(error, f"{what}: {os.strerror(error)}")

    ruleset = _LIBC.syscall(ctypes.c_long(SYS_LANDLOCK_CREATE_RULESET), ctypes.byref(attr), ctypes.c_size_t(ctypes.sizeof(attr)),
                            ctypes.c_uint32(0))
    if ruleset < 0:
        failed("Landlock")
    try:
        for path, access in [*((folder, writes) for folder in folders), ("/dev/null", writes & (LANDLOCK_WRITE_FILE | LANDLOCK_TRUNCATE))]:
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = _LandlockPath(access, fd)
                if _LIBC.syscall(ctypes.c_long(SYS_LANDLOCK_ADD_RULE), ctypes.c_int(ruleset), ctypes.c_int(LANDLOCK_PATH_BENEATH),
                                 ctypes.byref(rule), ctypes.c_uint32(0)) != 0:
                    failed(f"Landlock rule for {path}")
            finally:
                os.close(fd)
        if _LIBC.syscall(ctypes.c_long(SYS_LANDLOCK_RESTRICT_SELF), ctypes.c_int(ruleset), ctypes.c_uint32(0)) != 0:
            failed("Landlock")
    finally:
        os.close(ruleset)


def _parents(path, covered):
    """The folders between the private folder that holds `path` and `path` itself, top first, each with its mode
    and owners as the host has them."""
    root = next(folder for folder in covered if _under(path, folder))
    out = []
    folder = os.path.dirname(path)
    while folder != root and _under(folder, root):
        info = os.stat(folder)
        out.append((folder, stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid))
        folder = os.path.dirname(folder)
    return out[::-1]


def _private_layer(plan):
    """Set up the private temporary folder (see the module's docstring), in the process about to run the code,
    while it is still root.  Any failure raises; the process then reports it and exits (see _limits)."""
    os.unshare(os.CLONE_NEWNS)
    # First of all, so that no mount below can reach the host: a copied mount that is shared would pass
    # every mount made on top of it to its peers outside.
    _mount(None, b"/", None, MS_REC | MS_PRIVATE, None)
    # Before they are covered: what is bound back in, and the folders on the way to it, which are made again
    # with the host's modes and owners (a folder the unprivileged user cannot enter on the host stays so).
    covered = plan["covered"]
    held = [(path, os.open(path, os.O_PATH | os.O_CLOEXEC), _parents(path, covered)) for path in plan["binds"]]
    # One tmpfs for all the private folders, so that together they hold PRIVATE_BYTES at most, not that much
    # each: it is mounted on the first, with a folder in it for each, which is bound onto that one.  The
    # first's is bound last, over the tmpfs's top, where it leaves nothing else in sight.
    top = covered[0]
    _mount(b"tmpfs", top.encode(), b"tmpfs", MS_NOSUID | MS_NODEV,
           f"size={PRIVATE_BYTES},nr_inodes={PRIVATE_INODES},mode=700".encode())
    parts = [os.path.join(top, str(n)) for n in range(len(covered))]
    for part in parts:
        os.mkdir(part, 0o700)
        os.chmod(part, 0o1777)
    for part, folder in reversed(list(zip(parts, covered))):   # a binding keeps the nosuid and nodev of its source
        _mount(part.encode(), folder.encode(), None, MS_BIND, None)
    for path, fd, parents in held:
        for folder, mode, uid, gid in parents:
            if not os.path.isdir(folder):
                os.mkdir(folder, 0o700)
                os.chown(folder, uid, gid)
                os.chmod(folder, mode)
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            if not os.path.isdir(path):
                os.mkdir(path, 0o755)
        else:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o644))
        _mount(b"/proc/self/fd/%d" % fd, path.encode(), None, MS_BIND | MS_REC, None)
        os.close(fd)
    home = plan["home"]
    for folder in (home, os.path.join(home, ".cache"), os.path.join(home, ".config")):
        os.mkdir(folder, 0o700)
        os.chown(folder, NOBODY, NOBODY)
    # Then everything read-only, the folders bound back in included, except the private folders themselves.
    _mount_setattr(b"/", AT_RECURSIVE, attr_set=MOUNT_ATTR_RDONLY)
    for folder in covered:
        _mount_setattr(folder.encode(), 0, attr_clr=MOUNT_ATTR_RDONLY)
    # Last, Landlock: the mounts are what a process may write to, and Landlock what it may reach.  Without Landlock a
    # process could write to another one's /tmp, through /proc/<pid>/root, where that one runs as the same user.
    _landlock(covered, plan["landlock"])


def _limits(cpu_seconds, memory_mb, drop, private=None):
    def apply():
        os.setsid()
        if drop and hasattr(os, "unshare") and os.getuid() == 0:
            try:
                os.unshare(os.CLONE_NEWNET)
            except OSError:
                pass
        if private is not None:
            try:
                _private_layer(private)
            except BaseException as error:   # the parent runs the code again without the layer (see run)
                try:
                    os.write(1, LAYER_FAILED + str(error).encode("utf-8", "replace")[:300])
                finally:
                    os._exit(LAYER_EXIT)
        if _LIBC is not None:
            _LIBC.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb << 20, memory_mb << 20))
        size = PRIVATE_BYTES if private is not None else 0   # without the private folder, no file can be written
        resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
        files = OPEN_FILES
        if os.getuid() != 0:   # only root may raise the hard limit
            hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
            files = files if hard == resource.RLIM_INFINITY else min(files, hard)
        resource.setrlimit(resource.RLIMIT_NOFILE, (files, files))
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
# with the values they set.  Set from the start, so that the environment the code sees does not change when one
# of them is first imported, partway through the runs (and before imports could change the environment at all,
# these packages could not otherwise be imported).
SET_ON_IMPORT = {"OPENBLAS_MAIN_FREE": "1", "GOTOBLAS_MAIN_FREE": "1", "KMP_DUPLICATE_LIB_OK": "True", "KMP_INIT_AT_FORK": "FALSE"}


def environment(hash_seed, path=(), private=None):
    """The sandboxed process's whole environment.  `private`: the plan of the private temporary folder (see
    private_plan), when the process gets one: then HOME and the folders packages keep their configuration,
    caches and temporary files in point into it, and CLAIMCHECK_PRIVATE names the private folders, where the
    audit hook lets an import write (child.audit)."""
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": TZ,
           "PYTHONHASHSEED": str(hash_seed), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", **SET_ON_IMPORT}
    if path:   # directories a repro script also searches for installed packages (see repro.py)
        env["CLAIMCHECK_PATH"] = os.pathsep.join(path)
    if private is not None:
        home = private["home"]
        env.update({"HOME": home, "TMPDIR": private["tmp"], "XDG_CACHE_HOME": os.path.join(home, ".cache"),
                    "XDG_CONFIG_HOME": os.path.join(home, ".config"),
                    "MPLCONFIGDIR": os.path.join(home, ".config", "matplotlib"),
                    "CLAIMCHECK_PRIVATE": os.pathsep.join(private["covered"])})
    return env


def _start(args, seconds, memory_mb, hash_seed, drop, path, private):
    return subprocess.Popen([sys.executable, "-s", "-P", "-B", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.DEVNULL, cwd="/", env=environment(hash_seed, path, private),
                            preexec_fn=_limits(int(seconds) + 5, memory_mb, drop, private))


def run(args, stdin, seconds, memory_mb=2048, hash_seed=0, drop=True, path=(), keep=()):
    """(standard output, exit status) of a sandboxed Python process, or (None, "timed out").  `path`: folders a
    repro script searches for installed packages; those and `keep` are paths the process reads (see private_plan).
    When the private temporary folder cannot be set up, the process runs again without it, as do all later ones."""
    private, _ = private_plan(drop, (*path, *keep))
    while True:
        process = _start(args, seconds, memory_mb, hash_seed, drop, path, private)
        try:
            out, _ = process.communicate(stdin, timeout=seconds + 10)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.communicate()
            return None, "timed out"
        if private is not None and process.returncode == LAYER_EXIT and out.startswith(LAYER_FAILED):
            _LAYER["failed"] = "it could not be set up here (" + out[len(LAYER_FAILED):].decode("utf-8", "replace") + ")"
            private = None
            continue
        return out, process.returncode


PROBE = """
import os, socket, json, resource
out = {"uid": os.getuid(), "no_new_privs": None, "network": "reachable"}
try:
    out["no_new_privs"] = open("/proc/self/status").read().split("NoNewPrivs:")[1].split()[0] == "1"
except Exception:
    pass
names = [n for _, n in socket.if_nameindex()] if hasattr(socket, "if_nameindex") else []
out["interfaces"] = names
out["network"] = "isolated" if names in ([], ["lo"]) else "shared"
# The private temporary folder: TMPDIR is writable and the rest of the file system is read-only.
out["private_tmp"] = False
private = [p for p in os.environ.get("CLAIMCHECK_PRIVATE", "").split(os.pathsep) if p]
if private and os.environ.get("TMPDIR") in private:
    try:
        probe = os.path.join(os.environ["TMPDIR"], ".claimcheck-probe")
        with open(probe, "w") as handle:
            handle.write("x")
        os.remove(probe)
        out["private_tmp"] = bool(os.statvfs("/").f_flag & os.ST_RDONLY)
    except OSError:
        pass
if out["private_tmp"]:
    out["private_folders"] = private
# Landlock: /dev/zero, which every user may write to, cannot be opened for writing.
try:
    os.close(os.open("/dev/zero", os.O_WRONLY))
    out["landlock"] = False
except PermissionError:
    out["landlock"] = True
except OSError:
    out["landlock"] = False
out["file_size_limit"] = resource.getrlimit(resource.RLIMIT_FSIZE)[0]
out["open_files"] = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
print(json.dumps(out))
"""


def isolation(drop=True):
    """Which operating-system layers the sandbox gets on this host.  "private_tmp" is whether it had the private
    temporary folder (see the module's docstring); when it did not, "private_tmp_off" says why."""
    out, code = run(["-c", PROBE], b"", 20, drop=drop)
    try:
        report = json.loads((out or b"{}").decode())
    except json.JSONDecodeError:
        return {"error": f"probe exited {code}"}
    if not report.get("private_tmp"):
        report["private_tmp_off"] = private_plan(drop)[1] or "the probe could not write to it"
    return report


def unreadable_by_nobody(root=ROOT):
    """The first path the unprivileged user cannot reach on the way to the checker's own code, or None.

    When the checker runs as root, the code under test runs as `nobody`, which must be able to import
    the checker itself.  A checkout inside a private directory (mode 700) cannot be, and every check
    would then come back unknown."""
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
    out, code = run(["-c", BOOT], json.dumps(job, default=repr).encode(), seconds, memory_mb, job.get("hash_seed", 0), drop,
                    keep=job.get("sys_path") or ())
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
    # As in the search's process, where the checker's own modules load ctypes before the code runs, so that the
    # code meets the same modules loaded.  (Where the hook refuses ctypes, without the unprivileged user and private
    # network, this import is what lets numpy load here on Python 3.12, whose first import of ctypes asks for
    # ctypes.dlopen.)
    try:
        import ctypes as _cc_ctypes
    except ImportError:
        pass
    import os as _cc_os
    if _cc_os.environ.get("CLAIMCHECK_PRIVATE"):
        # The temporary folder, found before the hook as the search finds it (child.main): code that only asks
        # for it gets it, rather than a refusal of the test file Python writes there to find it.
        import tempfile as _cc_tempfile
        _cc_tempfile.gettempdir()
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
