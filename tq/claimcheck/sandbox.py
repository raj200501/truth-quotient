"""Running untrusted code: a separate Python process with an unprivileged user and resource limits.

The operating-system layers below are the security boundary.  The audit hook inside the process is defense in
depth: it keeps code that writes a file or opens a socket by accident from changing the comparison, but code that
means to can get past it, so it holds against nothing on its own.

Always: a process of its own, in a session of its own, with no_new_privs, no inherited environment, and limits on
CPU time, address space, file size (zero: no file can be given content), open files (1024) and core dumps.  The
checker reads a run's output and standard error in pieces and at most OUTPUT_BYTES of the two: past that it stops
the run (see _talk); of what it reads, the checker builds at most RESULT_VALUES JSON values (see parse_result), so
what a run writes cannot fill the checker's memory.

As root on Linux, the layers this host allows, found once per checker process by trusted probe runs that run the
checker's own code and nothing else (layers_here), never by anything a run does:

- the unprivileged user `nobody`, with at most 64 tasks: the pids limit of the run's own cgroup (below), or, on a
  host without one, RLIMIT_NPROC, which counts every task of that user on the host, so that runs at the same time
  share it there (a thread or process a run could not start for a limit sets its input aside, runtime.lacked);
- a network namespace (no interfaces but a loopback that is down) and an IPC namespace (System V shared memory,
  semaphores and message queues, and POSIX message queues, die with the run);
- a PID namespace: the code runs as the second process of a namespace whose first is a small init that waits for
  it, outside which nothing can be addressed (signals, priorities, processor affinity, ptrace, pidfds), and every
  process the run starts ends when the code's own process ends.  A fresh /proc, in a mount namespace of its own,
  shows the run's processes only.  The process the checker starts stays outside and ends as the code's process
  ended, so the checker sees its exit status, or the signal that ended it, as before;
- a memory cgroup of the run's own (cgroup v2: memory.max = the run's memory limit, memory.swap.max = 0,
  pids.max = 64; on a host whose memory controller is cgroup v1's, its memory limit, its memory-and-swap limit and
  the pids controller), made before the run and removed after it.  It counts what the address-space limit does not
  (files in tmpfs, memfd files, shared memory), and the checker ends every process left in it;
- a seccomp filter (on x86_64 and aarch64, SECCOMP_CALLS): no kernel keyrings, which no namespace separates, no new
  user namespaces, no io_uring, userfaultfd or perf_event_open, and sockets of the Unix, IPv4, IPv6 and netlink
  families only (AF_VSOCK and the rest are refused), by every entry point of the processor;
- the private folders, which come with Landlock and the memory cgroup, or not at all.  A mount namespace of the
  run's own, every mount made private first (nothing done there reaches the host's mounts), where the whole file
  system is read-only, and /tmp, /var/tmp, /dev/shm and the other folders every user may write to (PRIVATE_DIRS)
  are empty folders of one tmpfs that holds 64 MiB in all.  The folders that hold the host's Unix sockets (/run
  and /var/run, HIDDEN_DIRS) are empty and read-only there; /dev/log, when it is a socket itself, and any socket
  inside a folder bound back in, are /dev/null, and so are the pty multiplexers (/dev/ptmx, /dev/pts/ptmx), so that
  a run cannot hold the host's terminals.  What the process reads from under those folders (the interpreter's
  folders, the checker, a folder of installed packages under /tmp) is bound back in at the same path, read-only,
  and the folders on the way to it keep the host's modes and owners; a folder it would read that is itself one of
  them (/tmp on the import path) is left out, so that it reads its own empty one there.  No variable points into
  them (no TMPDIR, no XDG folders: tempfile finds the private /tmp by itself, and so do the packages that look
  for a temporary folder) and HOME stays /nonexistent, as the password database has it, so that the code sees the
  environment a repro script gives it outside.  The file-size limit is 64 MiB.  Landlock lets the process write
  beneath the private folders (and to /dev/null) and nowhere else, whatever it runs, and keeps it from tracing or
  reading the files of any process outside it (/proc/<pid>/root and the like) and, from Landlock ABI 6 (Linux
  6.12), from signalling one, which the PID namespace prevents on any kernel.

A layer the checker plans for a run and cannot set up there makes the run fail ("the sandbox could not be set up
for this run"): subprocess reports the failure through its own pipe, which closes when Python starts, so nothing a
run does can send that report, and no run is ever repeated without a layer.  Where the host does not allow a layer
(without root: none of these), the run goes without it, `isolation()` says which layers were in force and why the
others were not, and run_job and run_script say which layers each run had (every run has the layers the probes
found, or fails).  Without the private folders no file can be given content (the file-size limit is zero), and
nothing hides the host's Unix sockets: a program the code starts past the audit hook (below) can connect to any
that its user may write to.

Inside the process, a Python audit hook (child.audit) refuses file writes, sockets, fork, exec, subprocesses,
memory maps and changes to environment variables; threads are allowed, and so is an unconnected AF_UNIX socket,
which an asyncio event loop makes to wake itself (binding, connecting or sending to an address stays refused), and
opening the null device for writing by its path (os.devnull itself, symbolic links resolved, child.null_device: what
is written there goes nowhere, and dill, which datasets imports, opens it so when it is imported).  While a module is
being imported (an installed package, a module of the standard library), it lets the import change environment
variables, map memory (anonymous, or a file it only reads) and write inside the private folders, and nowhere else:
jax and others set variables when imported,
polars maps memory, and matplotlib, polars and datasets need a writable configuration, cache or temporary folder.
The code under test can reach that exception on purpose (it can call its own code through a frame of the import
system, or import a module of its own making), which is one reason the hook is no boundary.  Where the process
itself confirms, before any code under test runs, that the checker set it up as root with every layer that holds
against native code (the unprivileged user, no_new_privs, the private network, the private folders and Landlock),
the hook does not refuse ctypes (child.NATIVE): installed packages run native code there through their extension
modules, which the hook cannot see, so refusing ctypes protected nothing those layers do not, and it kept PyTorch,
the packages built on it, ray and pycryptodome from being imported.  Elsewhere it still refuses ctypes.

What an import may do and a call may not (set environment variables, map memory), and the 1024 open files, reach
nothing outside the process.  What does not hold is listed in docs/CLAIM_CHECK.md (Limits): among it, os.mknod,
os.mkfifo, os.setpriority, os.sched_setaffinity, signal.pidfd_send_signal and _posixsubprocess.fork_exec raise no
audit event, nor does making a subinterpreter with Python 3.13's _interpreters module.  So without the private
folders the first two make empty files and pipes in the host's world-writable folders; without the PID namespace
the next three reach other processes of the same user; and a program started through fork_exec, or code run in
such a subinterpreter, is free of the hook, without root as the checker's own user with only the resource limits
around it.  Runs at the same time also share the user's kernel limits that no namespace or cgroup divides
(inotify instances, the pipe-buffer allowance, POSIX message queue bytes, pending signals).

The layers keep the code in; they do not keep it honest.  The code under test runs in the same process as the
comparison and can reach the pipe the result goes back through (or, in a repro run, print a result line), so code
written to deceive the check can change what it reports.  The check is evidence about ordinary code, not a defence
against code that targets it (SECURITY.md).
"""
import ctypes
import itertools
import json
import os
import re
import resource
import secrets
import select
import selectors
import signal
import _signal   # the C functions themselves (see _end_as)
import stat
import subprocess
import sys
import threading
import time

try:
    _LIBC = ctypes.CDLL(None, use_errno=True)
except OSError:  # pragma: no cover
    _LIBC = None
PR_SET_PDEATHSIG, PR_SET_DUMPABLE, PR_SET_NO_NEW_PRIVS = 1, 4, 38

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BOOT = f"import sys; sys.path.insert(0, {ROOT!r}); from tq.claimcheck.child import main; main()"
NOBODY = 65534
OPEN_FILES = 1024   # was 256, which a run of the pilot's pull requests ran out of
# Processes and threads: pids.max of a run's cgroup, which counts that run's alone; without a cgroup, RLIMIT_NPROC of
# the unprivileged user, which counts all of that user's on the host, the runs at the same time included.
TASKS = 64
OUTPUT_BYTES = 64 << 20   # the most of a run's output and standard error, together, the checker reads (see _talk)

# The private temporary folder (see above).  The folders every user may write to: /tmp, /var/tmp and /dev/shm,
# and the others found on the machines the checker was built on (find / -xdev -type d -perm -0002) or that are
# usual on Linux.  Each one that exists is covered by a folder of one tmpfs; the rest of the file system is
# read-only, so a folder missing from this list is not writable either.
PRIVATE_DIRS = ("/tmp", "/var/tmp", "/dev/shm", "/run/lock", "/var/lock", "/var/lib/php/sessions", "/var/crash")
# The folders that hold the host's Unix sockets (find / -xdev -type s, on the machines the checker was built on and
# on Linux generally: systemd's, D-Bus's, Docker's, the journal's), hidden behind an empty read-only tmpfs.  The
# private folders inside one (/run/lock) are made again in it.  Sockets elsewhere stay reachable by path.
HIDDEN_DIRS = ("/run", "/var/run")
LOG_SOCKET = "/dev/log"   # the system log: a link into /run under systemd, a socket of its own elsewhere
PTY_DEVICES = ("/dev/ptmx", "/dev/pts/ptmx")   # where a new pty comes from: the host's devpts, shared by every user
PRIVATE_BYTES = 64 << 20   # what the private folders hold in all, and the file-size limit while the layer is in force
PRIVATE_INODES = 16384     # files and folders they hold in all (these cost kernel memory that the size does not count)
MS_RDONLY, MS_NOSUID, MS_NODEV, MS_NOEXEC, MS_BIND, MS_REC, MS_PRIVATE = 1, 2, 4, 8, 4096, 16384, 1 << 18
SYS_MOUNT_SETATTR, AT_FDCWD, AT_RECURSIVE, MOUNT_ATTR_RDONLY = 442, -100, 0x8000, 1   # Linux 5.12; one number on every architecture
# Landlock (Linux 5.13), which comes with the private folders or neither does: the process may write beneath them (and
# to /dev/null) and nowhere else, whatever it runs, compiled code included, and it may not trace, read the files of
# (/proc/<pid>/root and the like) or, from ABI 6 (Linux 6.12), signal any process outside it, another sandbox's included.
SYS_LANDLOCK_CREATE_RULESET, SYS_LANDLOCK_ADD_RULE, SYS_LANDLOCK_RESTRICT_SELF = 444, 445, 446   # one number everywhere
LANDLOCK_VERSION, LANDLOCK_PATH_BENEATH = 1, 1
LANDLOCK_WRITE_FILE, LANDLOCK_REFER, LANDLOCK_TRUNCATE = 1 << 1, 1 << 13, 1 << 14   # REFER: ABI 2; TRUNCATE: ABI 3
LANDLOCK_WRITES = LANDLOCK_WRITE_FILE | sum(1 << n for n in range(4, 13))   # write a file, remove or make anything
LANDLOCK_SCOPES = 1 | 2   # abstract Unix sockets and signals of processes outside it
LANDLOCK_SIGNALS = 6      # the first Landlock ABI that scopes them
CGROUP_PREFIX = "claimcheck-"   # a run's cgroup: claimcheck-<checker's pid>-<serial>-<random>
_SERIAL = itertools.count(1)
# Seccomp (Linux 3.5).  Refused (EPERM): the kernel's keyrings, which no namespace separates (a key one run adds to
# the unprivileged user's keyring would be there for the next, and a key it asks for can start the host's request-key
# helper as root); new user namespaces, which would open more of the kernel to the code; and io_uring, userfaultfd and
# perf_event_open, large parts of the kernel that ordinary code does not use and through which code has often got out
# of a sandbox.  Sockets: only of the families ordinary code uses (Unix, IPv4, IPv6, netlink; the network namespace
# leaves those nowhere to go).  AF_VSOCK, which reaches a virtual machine's host past any network namespace, and every
# other family are refused as the kernel refuses a family it lacks (EAFNOSUPPORT); i386's socketcall, whose arguments
# a filter cannot read, makes no socket at all.  clone3, whose flags a filter cannot read either, is reported missing
# (ENOSYS), so that the C library starts threads with clone instead.
PR_SET_SECCOMP, SECCOMP_MODE_FILTER, CLONE_NEWUSER = 22, 2, 0x10000000
SOCKET_FAMILIES = (1, 2, 10, 16)   # AF_UNIX, AF_INET, AF_INET6, AF_NETLINK
SYS_SOCKET, SYS_SOCKETPAIR = 1, 8   # socketcall's numbers for socket and socketpair
AUDIT_ARCH_X86_64 = 0xC000003E
# For each architecture (AUDIT_ARCH_*), the numbers of: the calls refused (add_key, request_key, keyctl,
# io_uring_setup, io_uring_enter, io_uring_register, userfaultfd, perf_event_open); unshare, clone; socket,
# socketpair; socketcall (None where there is none); clone3.
SECCOMP_CALLS = {
    AUDIT_ARCH_X86_64: ((248, 249, 250, 425, 426, 427, 323, 298), (272, 56), (41, 53), None, 435),   # x86_64, and x32 (bit 30 set)
    0x40000003: ((286, 287, 288, 425, 426, 427, 374, 336), (310, 120), (359, 360), 102, 435),        # i386 (int 0x80), which x86_64 runs too
    0xC00000B7: ((217, 218, 219, 425, 426, 427, 282, 241), (97, 220), (198, 199), None, 435),        # aarch64
    0x40000028: ((309, 310, 311, 425, 426, 427, 388, 364), (337, 120), (281, 288), None, 435)}       # arm, which aarch64 may run too
# Where the filter is used, the numbers of the calls the probe makes to see that it holds (see PROBE).
SECCOMP_MACHINES = {"x86_64": {"add_key": 248, "unshare": 272, "io_uring_setup": 425, "userfaultfd": 323, "perf_event_open": 298},
                    "aarch64": {"add_key": 217, "unshare": 97, "io_uring_setup": 425, "userfaultfd": 282, "perf_event_open": 241}}

if _LIBC is not None and sys.platform.startswith("linux"):
    _LIBC.mount.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_ulong, ctypes.c_char_p)


class _MountAttr(ctypes.Structure):
    _fields_ = [("attr_set", ctypes.c_uint64), ("attr_clr", ctypes.c_uint64), ("propagation", ctypes.c_uint64),
                ("userns_fd", ctypes.c_uint64)]


def _under(path, folder):
    return path == folder or path.startswith(folder.rstrip("/") + "/")


def _read(path):
    with open(path) as handle:
        return handle.read()


def _write(path, text):
    """Write to a file that exists (a cgroup's), with nothing but system calls (it runs in subprocess's preexec_fn too)."""
    fd = os.open(path, os.O_WRONLY | os.O_CLOEXEC)
    try:
        os.write(fd, text.encode())
    finally:
        os.close(fd)


def _prctl(option, value):
    if _LIBC.prctl(ctypes.c_int(option), ctypes.c_ulong(value), ctypes.c_ulong(0), ctypes.c_ulong(0), ctypes.c_ulong(0)) != 0:
        error = ctypes.get_errno()
        raise OSError(error, f"prctl({option}): {os.strerror(error)}")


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


# -- the private folders -------------------------------------------------------------------------------------------

def _sockets_in(folder):
    """The sockets inside `folder` (symbolic links not followed): a folder bound back in brings none (see _private_layer)."""
    found, stack = [], [folder]
    while stack:
        try:
            with os.scandir(stack.pop()) as entries:
                for entry in entries:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        elif (not entry.is_file(follow_symlinks=False) and not entry.is_symlink()
                              and stat.S_ISSOCK(entry.stat(follow_symlinks=False).st_mode)):
                            found.append(entry.path)
                    except OSError:
                        pass
        except OSError:
            pass
    return found


def _private_mounts(keep=()):
    """(plan, None) for the private folders' mounts, or (None, why they cannot be made for this run).  `keep`: paths
    the process reads (installed packages, a repro script's import path); those under a folder made private or hidden,
    and the interpreter's and the checker's own, are bound back in, read-only.  A path in `keep` that is itself one of
    those folders (/tmp on the import path, where a script in /tmp was run) is left out: the process reads its own
    empty one there, and the run keeps every layer rather than going without the private folders for it."""
    covered = []
    for name in PRIVATE_DIRS:
        real = os.path.realpath(name)
        if os.path.isdir(real) and real != "/" and real not in covered:
            covered.append(real)
    covered = [d for d in covered if not any(other != d and _under(d, other) for other in covered)]
    tmp = os.path.realpath("/tmp")
    if tmp not in covered:
        return None, "there is no /tmp folder"
    hidden = []
    for name in HIDDEN_DIRS:
        real = os.path.realpath(name)
        if os.path.isdir(real) and real != "/" and real not in hidden and not any(_under(real, d) for d in covered):
            hidden.append(real)
    hidden = [h for h in hidden if not any(other != h and _under(h, other) for other in hidden)]
    tops = covered + hidden
    own = [os.path.join(ROOT, "tq"), sys.prefix, sys.exec_prefix, sys.base_prefix, sys.base_exec_prefix,
           os.path.dirname(os.path.abspath(sys.executable)), os.path.dirname(os.path.realpath(sys.executable))]
    binds = []
    for path in [*own, *keep]:
        if not path or not os.path.exists(path):
            continue
        real = os.path.realpath(path)
        if real in tops and path not in own:
            continue
        if real in tops:
            return None, f"the sandbox reads {path}, one of the folders it would {'make private' if real in covered else 'hide'}"
        if stat.S_ISSOCK(os.stat(real).st_mode):
            continue   # never a socket
        if any(_under(real, d) for d in tops) and real not in binds:
            binds.append(real)
    binds = [b for b in binds if not any(other != b and _under(b, other) for other in binds)]
    sockets = [found for b in binds for found in _sockets_in(b)]
    try:
        log = os.path.realpath(LOG_SOCKET)
        if stat.S_ISSOCK(os.stat(log).st_mode) and not any(_under(log, d) for d in tops):
            sockets.append(log)
    except OSError:
        pass
    ptys = []   # the pty multiplexers: a pty a run opens is one of the host's, which has a few thousand in all
    for name in PTY_DEVICES:
        try:
            real = os.path.realpath(name)
            if stat.S_ISCHR(os.stat(real).st_mode) and real not in ptys and not any(_under(real, d) for d in tops):
                ptys.append(real)
        except OSError:
            pass
    return {"covered": covered, "hidden": hidden, "binds": binds, "sockets": sockets, "ptys": ptys, "tmp": tmp}, None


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
    attr = _LandlockRuleset(writes, 0, LANDLOCK_SCOPES if abi >= LANDLOCK_SIGNALS else 0)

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


def _parents(path, tops):
    """The folders between the innermost of `tops` that holds `path` and `path` itself, top first, each with its mode
    and owners as the host has them."""
    root = max((folder for folder in tops if _under(path, folder)), key=len)
    out = []
    folder = os.path.dirname(path)
    while folder != root and _under(folder, root):
        info = os.stat(folder)
        out.append((folder, stat.S_IMODE(info.st_mode), info.st_uid, info.st_gid))
        folder = os.path.dirname(folder)
    return out[::-1]


def _make(parents):
    for folder, mode, uid, gid in parents:
        if not os.path.isdir(folder):
            os.mkdir(folder, 0o700)
            os.chown(folder, uid, gid)
            os.chmod(folder, mode)


def _private_layer(plan, fresh_proc=False):
    """Set up the private folders (see the module's docstring) in the process about to run the code, while it is still
    root.  `fresh_proc`: the process is in a PID namespace of its own, whose processes alone a new /proc shows.  Any
    failure raises, and the run fails (see run)."""
    os.unshare(os.CLONE_NEWNS)
    # First of all, so that no mount below can reach the host: a copied mount that is shared would pass
    # every mount made on top of it to its peers outside.
    _mount(None, b"/", None, MS_REC | MS_PRIVATE, None)
    # Before they are covered: what is bound back in, and the folders on the way to it and to each private folder
    # inside a hidden one, which are made again with the host's modes and owners (a folder the unprivileged user
    # cannot enter on the host stays so).
    covered, hidden = plan["covered"], plan["hidden"]
    tops = (*covered, *hidden)
    held = [(path, os.open(path, os.O_PATH | os.O_CLOEXEC), _parents(path, tops)) for path in plan["binds"]]
    inside = [(folder, _parents(folder, hidden)) for folder in covered if any(_under(folder, h) for h in hidden)]
    # The folders that hold the host's sockets: an empty tmpfs over each, read-only once the rest is set up.
    for folder in hidden:
        _mount(b"tmpfs", folder.encode(), b"tmpfs", MS_NOSUID | MS_NODEV | MS_NOEXEC, b"size=64k,nr_inodes=256,mode=755")
    for folder, parents in inside:
        _make(parents)
        os.mkdir(folder, 0o755)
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
        _make(parents)
        if stat.S_ISDIR(os.fstat(fd).st_mode):
            if not os.path.isdir(path):
                os.mkdir(path, 0o755)
        else:
            os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o644))
        _mount(b"/proc/self/fd/%d" % fd, path.encode(), None, MS_BIND | MS_REC, None)
        os.close(fd)
    # Never a socket: one inside a folder bound back in, and /dev/log when it is one, become /dev/null; and no pty:
    # the multiplexers, which hand out the host's (opened for reading only, which Landlock allows), too.
    for path in (*plan["sockets"], *plan["ptys"]):
        _mount(b"/dev/null", path.encode(), None, MS_BIND, None)
    if fresh_proc:
        _mount(b"proc", b"/proc", b"proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, None)
    # Then everything read-only, the folders bound back in and the hidden ones included, except the private folders.
    _mount_setattr(b"/", AT_RECURSIVE, attr_set=MOUNT_ATTR_RDONLY)
    for folder in covered:
        _mount_setattr(folder.encode(), 0, attr_clr=MOUNT_ATTR_RDONLY)
    # Last, Landlock: the mounts are what a process may write to, and Landlock what it may reach.  Without Landlock a
    # process could write to another one's /tmp, through /proc/<pid>/root, where that one runs as the same user.
    _landlock(covered, plan["landlock"])


# -- the memory cgroup ---------------------------------------------------------------------------------------------

def _mountinfo():
    """(mount point, the folder of its file system mounted there, file system type, superblock options) of each mount."""
    def unescape(text):
        return re.sub(r"\\([0-7]{3})", lambda match: chr(int(match.group(1), 8)), text)
    found = []
    with open("/proc/self/mountinfo") as handle:
        for line in handle:
            parts = line.split()
            dash = parts.index("-")
            found.append((unescape(parts[4]), unescape(parts[3]), parts[dash + 1], parts[dash + 3].split(",")))
    return found


def _own_cgroups():
    """{controller: the checker's cgroup}, "" for the unified hierarchy (cgroup v2)."""
    found = {}
    with open("/proc/self/cgroup") as handle:
        for line in handle:
            _, names, path = line.rstrip("\n").split(":", 2)
            for name in names.split(",") if names else [""]:
                found[name] = path
    return found


def _own_namespaces():
    found = {}
    for name in ("ipc", "mnt", "net", "pid"):
        try:
            found[name] = os.readlink(f"/proc/self/ns/{name}")
        except OSError:
            pass
    return found


def _swap_total():
    with open("/proc/meminfo") as handle:
        for line in handle:
            if line.startswith("SwapTotal:"):
                return int(line.split()[1])
    return 0


def _cgroup_places(mounts, own):
    """Where a run's cgroup could be made, the preferred first: ("v2", [folder]) for the parent of the checker's own
    cgroup in the unified hierarchy (a cgroup with processes in it cannot give its own children controllers), then
    for the hierarchy's top; ("v1", [memory folder, pids folder]) for the checker's own cgroups in cgroup v1's memory
    and pids hierarchies, which allow children of a cgroup with processes."""
    def folder(point, root, path):
        if not _under(path, root):
            return None
        return os.path.normpath(point + "/" + path[len(root.rstrip("/")):])
    places = []
    unified = next(((point, root) for point, root, kind, _ in mounts if kind == "cgroup2"), None)
    if unified is not None and "" in own:
        path = own[""]
        for parent in ([os.path.dirname(path)] if path not in ("", "/") else []) + [unified[1]]:
            place = folder(*unified, parent)
            if place and ("v2", [place]) not in places:
                places.append(("v2", [place]))
    memory = next(((point, root) for point, root, kind, options in mounts if kind == "cgroup" and "memory" in options), None)
    pids = next(((point, root) for point, root, kind, options in mounts if kind == "cgroup" and "pids" in options), None)
    if memory and pids and "memory" in own and "pids" in own:
        both = [folder(*memory, own["memory"]), folder(*pids, own["pids"])]
        if all(both):
            places.append(("v1", both))
    return places


class _Cgroup:
    """A run's memory cgroup (see the module's docstring), made in the checker before the run, removed after it."""

    def __init__(self, kind, parents, memory_bytes):
        self.kind, self.dirs, self.procs = kind, [], []
        self.name = f"{CGROUP_PREFIX}{os.getpid()}-{next(_SERIAL)}-{secrets.token_hex(3)}"
        try:
            for parent in parents:
                folder = os.path.join(parent, self.name)
                os.mkdir(folder, 0o755)
                self.dirs.append(folder)
            if kind == "v2":
                folder = self.dirs[0]
                _write(os.path.join(folder, "memory.max"), str(memory_bytes))
                self._no_swap(os.path.join(folder, "memory.swap.max"), "0")
                _write(os.path.join(folder, "pids.max"), str(TASKS))
                if os.path.exists(os.path.join(folder, "memory.oom.group")):   # out of memory, the whole run ends
                    _write(os.path.join(folder, "memory.oom.group"), "1")
                self.procs = [os.path.join(folder, "cgroup.procs")]
            else:
                memory, pids = self.dirs
                _write(os.path.join(memory, "memory.limit_in_bytes"), str(memory_bytes))
                self._no_swap(os.path.join(memory, "memory.memsw.limit_in_bytes"), str(memory_bytes))
                _write(os.path.join(pids, "pids.max"), str(TASKS))
                self.procs = [os.path.join(memory, "cgroup.procs"), os.path.join(pids, "cgroup.procs")]
        except BaseException:
            self.close()
            raise

    @staticmethod
    def _no_swap(path, value):
        if os.path.exists(path):
            _write(path, value)
        elif _swap_total():
            raise OSError(f"{os.path.basename(path)} is missing, so the cgroup cannot keep a run's memory out of swap")

    def tasks(self):
        found = set()
        for path in self.procs:
            try:
                found.update(int(pid) for pid in _read(path).split())
            except OSError:
                pass
        return found

    def kill(self):
        """End every process left in the cgroup (one a run started in a session of its own, where it had no PID namespace)."""
        if self.kind == "v2" and self.dirs:
            try:
                _write(os.path.join(self.dirs[0], "cgroup.kill"), "1")   # Linux 5.14
            except OSError:
                pass
        for _ in range(200):
            left = self.tasks()
            if not left:
                return
            for pid in left:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
            time.sleep(0.005)

    def close(self):
        self.kill()
        for folder in reversed(self.dirs):
            for _ in range(200):   # a process just ended may hold the cgroup a moment longer
                try:
                    os.rmdir(folder)
                    break
                except FileNotFoundError:
                    break
                except OSError:
                    time.sleep(0.005)


def _clear_stale(parents):
    """Remove the cgroups that checkers no longer running left behind (one killed in the middle of a run)."""
    for parent in parents:
        try:
            names = os.listdir(parent)
        except OSError:
            continue
        for name in names:
            parts = name.split("-")
            stale = len(parts) == 4 and parts[1].isdigit() and not os.path.exists(f"/proc/{parts[1]}")
            if name.startswith(CGROUP_PREFIX) and stale:
                try:
                    os.rmdir(os.path.join(parent, name))
                except OSError:
                    pass


def _find_cgroup():
    """((kind, parent folders), None) where this host lets the checker make a run's memory cgroup, or (None, why not)."""
    try:
        places = _cgroup_places(_mountinfo(), _own_cgroups())
    except (OSError, ValueError, IndexError):
        return None, "this host shows no cgroups"
    tried = []
    for kind, parents in places:
        if kind == "v2":
            try:
                enabled = set(_read(os.path.join(parents[0], "cgroup.subtree_control")).split())
            except OSError as error:
                tried.append(f"{parents[0]}: {error.strerror}")
                continue
            if not {"memory", "pids"} <= enabled:
                tried.append(f"{parents[0]} gives its cgroups no memory and pids controllers")
                continue
        _clear_stale(parents)
        try:
            _Cgroup(kind, parents, 64 << 20).close()
        except OSError as error:
            tried.append(f"cgroup {kind} in {parents[0]}: {error}")
            continue
        return (kind, parents), None
    return None, ("no memory cgroup can be made here: " + ("; ".join(tried) if tried else
                  "no cgroup v2 hierarchy with the memory and pids controllers, nor cgroup v1's"))


# -- the process: what it gets, set up in subprocess's preexec_fn ---------------------------------------------------

def _close_all_but(keep):
    for name in os.listdir("/proc/self/fd"):
        if int(name) != keep:
            try:
                os.close(int(name))
            except OSError:
                pass


def _end_as(status):
    """End this process as the one whose wait status is `status` ended: with its exit status, or by its signal.

    This and _init run in processes forked from the checker's, so they call the signal module's C functions
    (_signal) rather than what the signal module holds now: a process that also ran the runtime's guards
    (runtime.guard_signals: a test, a study script) holds functions there that refuse SIGALRM, and the namespace's
    first process, refused the mask it sets, ended at once and took the run with it."""
    if os.WIFSIGNALED(status):
        number = os.WTERMSIG(status)
        try:
            _prctl(PR_SET_DUMPABLE, 0)   # no core dump of this process, whatever the host's core pattern
            _signal.signal(number, _signal.SIG_DFL)
        except (OSError, ValueError, RuntimeError):
            pass
        _signal.pthread_sigmask(_signal.SIG_UNBLOCK, {number})
        os.kill(os.getpid(), number)
        os._exit(128 + number)
    os._exit(os.WEXITSTATUS(status) if os.WIFEXITED(status) else 255)


def _relay(first, status_read, status_write):
    """The process the checker started, outside the run's PID namespace: it waits for the namespace's first process,
    then ends as the code's process ended, which that one wrote down for it (see _init).  The checker's time limit
    kills it, and with it the namespace (PR_SET_PDEATHSIG)."""
    try:
        os.close(status_write)
        _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)   # the checker gone, the run goes too
        _close_all_but(status_read)
        _, status = os.waitpid(first, 0)
        told = os.read(status_read, 4)
        _end_as(int.from_bytes(told, "little") if len(told) == 4 else status)
    finally:
        os._exit(255)


def _init(job, status_write):
    """The first process of the run's PID namespace: it waits for the code's process, its child, taking in every
    orphan meanwhile, writes down how that one ended, and exits, which ends every process left in the namespace.
    It blocks every signal (a signal from inside the namespace cannot end it early) and holds no other descriptor.
    If it fails before it has written that down, it exits with 255, so that the run does not read as a clean exit."""
    told = False
    try:
        _signal.pthread_sigmask(_signal.SIG_BLOCK, _signal.valid_signals())   # (see _end_as)
        _close_all_but(status_write)
        while True:
            pid, status = os.waitpid(-1, 0)
            if pid == job:
                break
        told = os.write(status_write, status.to_bytes(4, "little")) == 4
    finally:
        os._exit(0 if told else 255)


def _enter(setup, procs, fresh_proc=False):
    """The run's cgroup (before anything else is set up in it), the private folders, no_new_privs.  `fresh_proc`: the
    process is the first of a PID namespace of its own, whose processes alone a new /proc shows; it gets one in a
    mount namespace of its own, the private folders' or, without them, one that differs from the host's in that only."""
    for path in procs:
        _write(path, "0")
    if setup["private"] is not None:
        _private_layer(setup["private"], fresh_proc)
    elif fresh_proc:
        os.unshare(os.CLONE_NEWNS)
        _mount(None, b"/", None, MS_REC | MS_PRIVATE, None)
        _mount(b"proc", b"/proc", b"proc", MS_NOSUID | MS_NODEV | MS_NOEXEC, None)
    if _LIBC is not None:
        _prctl(PR_SET_NO_NEW_PRIVS, 1)


class _SockFilter(ctypes.Structure):
    _fields_ = [("code", ctypes.c_uint16), ("jt", ctypes.c_uint8), ("jf", ctypes.c_uint8), ("k", ctypes.c_uint32)]


class _SockProgram(ctypes.Structure):
    _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.POINTER(_SockFilter))]


def seccomp_program():
    """The seccomp filter (see SECCOMP_CALLS) as (code, jt, jf, k) instructions of classic BPF: for each architecture,
    a block that the architecture's calls go through and every other one jumps over; calls of an architecture not
    listed are allowed (no such process runs where the filter is used, SECCOMP_MACHINES)."""
    load, mask, equal, any_bit, give = 0x20, 0x54, 0x15, 0x45, 0x06
    allow, eperm, enosys, eafnosupport = 0x7FFF0000, 0x00050000 | 1, 0x00050000 | 38, 0x00050000 | 97
    program = []
    for arch, (refused, (unshare, clone), sockets, socketcall, clone3) in SECCOMP_CALLS.items():
        items = [(load, 0)]                       # seccomp_data.nr
        if arch == AUDIT_ARCH_X86_64:
            items.append((mask, 0xBFFFFFFF))      # x32's calls: x86_64's numbers with bit 30 set
        items += [(equal, nr, "eperm") for nr in refused]
        items += [(equal, clone3, "enosys"), (equal, unshare, "flags"), (equal, clone, "flags")]
        items += [(equal, nr, "family") for nr in sockets]
        if socketcall is not None:
            items.append((equal, socketcall, "socketcall"))
        items += [(give, allow),
                  "flags", (load, 16), (any_bit, CLONE_NEWUSER, "eperm"), (give, allow),   # the low half of args[0]
                  "family", (load, 16), *((equal, family, "allow") for family in SOCKET_FAMILIES), (give, eafnosupport)]
        if socketcall is not None:   # args[0]: which call; its arguments are in memory, where a filter cannot look
            items += ["socketcall", (load, 16), (equal, SYS_SOCKET, "eafnosupport"), (equal, SYS_SOCKETPAIR, "eafnosupport"),
                      (give, allow)]
        items += ["allow", (give, allow), "eperm", (give, eperm), "enosys", (give, enosys), "eafnosupport", (give, eafnosupport)]
        where, n = {}, 0
        for item in items:
            if isinstance(item, str):
                where[item] = n
            else:
                n += 1
        block = []
        for item in items:
            if not isinstance(item, str):
                block.append((item[0], where[item[2]] - len(block) - 1 if len(item) > 2 else 0, 0, item[1]))
        program += [(load, 0, 0, 4), (equal, 0, len(block), arch)] + block   # seccomp_data.arch
    return program + [(give, 0, 0, allow)]


def _seccomp(program):
    filters = (_SockFilter * len(program))(*(_SockFilter(*instruction) for instruction in program))
    whole = _SockProgram(len(program), filters)
    if _LIBC.prctl(ctypes.c_int(PR_SET_SECCOMP), ctypes.c_ulong(SECCOMP_MODE_FILTER), ctypes.byref(whole),
                   ctypes.c_ulong(0), ctypes.c_ulong(0)) != 0:
        error = ctypes.get_errno()
        raise OSError(error, f"seccomp: {os.strerror(error)}")


def _restrict(setup):
    """The resource limits, then the unprivileged user (as root, NOFILE's hard limit can still be raised), then the
    seccomp filter."""
    cpu, memory = setup["cpu"], setup["memory"] << 20
    resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu + 5))
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
    size = PRIVATE_BYTES if setup["private"] is not None else 0   # without the private folders, no file can be written
    resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
    files = OPEN_FILES
    if os.getuid() != 0:   # only root may raise the hard limit
        hard = resource.getrlimit(resource.RLIMIT_NOFILE)[1]
        files = files if hard == resource.RLIM_INFINITY else min(files, hard)
    resource.setrlimit(resource.RLIMIT_NOFILE, (files, files))
    if setup["user"]:
        os.setgroups([])
        os.setgid(NOBODY)
        os.setuid(NOBODY)
        # Threads are allowed (a thread pool is ordinary code); new processes are refused by the child's audit hook
        # (os.fork, subprocess, os.exec*, os.posix_spawn).  Both are capped: by the run's own cgroup (pids.max), or
        # without one by RLIMIT_NPROC, which counts every task of the user, other runs' too.  Not both: with the
        # cgroup, RLIMIT_NPROC would let threads another run holds keep this one from starting its own.
        if setup["cgroup"] is None:
            resource.setrlimit(resource.RLIMIT_NPROC, (TASKS, TASKS))
    if setup["seccomp"] is not None:
        _seccomp(setup["seccomp"])


def _preexec(setup, procs, report):
    """The code the new process runs before Python starts (subprocess's preexec_fn).  Any failure is written to
    `report`, a pipe the checker made for this run, and raised: subprocess then tells the checker through a pipe of
    its own.  Both close before Python starts (close-on-exec), and the processes that never start Python (the
    namespace's first process, and the process outside it) close every descriptor but the one they need, so nothing
    the code under test does can send either report."""
    def apply():
        try:
            os.setsid()
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            flags = (os.CLONE_NEWNET if setup["network"] else 0) | (os.CLONE_NEWIPC if setup["ipc"] else 0)
            if flags:
                os.unshare(flags)
            if setup["pid"]:
                os.unshare(os.CLONE_NEWPID)   # for the children of this process, not for itself
                status_read, status_write = os.pipe()
                first = os.fork()
                if first:
                    _relay(first, status_read, status_write)   # never returns
                os.close(status_read)
                _enter(setup, procs, fresh_proc=True)
                _prctl(PR_SET_PDEATHSIG, signal.SIGKILL)
                job = os.fork()
                if job:
                    _init(job, status_write)   # never returns
            else:
                _enter(setup, procs)
            _restrict(setup)
        except BaseException as error:
            try:
                os.write(report, f"{type(error).__name__}: {error}".encode("utf-8", "replace")[:400])
            except OSError:
                pass
            raise
    return apply


# -- which layers a run gets ---------------------------------------------------------------------------------------

_HERE = {}
_HERE_LOCK = threading.Lock()


def layers_here():
    """What this host gives the sandbox, found once per process (see _find_layers) and kept: "root", "network",
    "ipc", "pid", "private" (booleans), "cgroup" ((kind, parent folders) or None), "landlock_abi", and "off": why
    each layer that is not there is not."""
    with _HERE_LOCK:
        if not _HERE:
            _HERE.update(_find_layers())
    return _HERE


def _in_run_cgroup(lines):
    return any(os.path.basename(line.rstrip("/")).startswith(f"{CGROUP_PREFIX}{os.getpid()}-") for line in lines)


def _probe(layers, cgroup, abi):
    """([the layers that hold], the report or why not): a run of PROBE (the checker's own code, nothing else) with
    `layers`, which says from inside which of them hold."""
    setup = {"user": True, "network": "network" in layers, "ipc": "ipc" in layers, "pid": "pid" in layers,
             "cgroup": cgroup if "cgroup" in layers else None, "private": None, "private_off": None, "cpu": 25, "memory": 2048,
             "seccomp": seccomp_program() if "seccomp" in layers else None}
    if "private" in layers:
        plan, why = _private_mounts()
        if plan is None:
            return [], why
        setup["private"] = dict(plan, landlock=abi)
    out, code, _, _ = _run(["-c", PROBE], b"", 20, setup=setup)
    try:
        report = json.loads(out.decode())
    except (AttributeError, UnicodeDecodeError, ValueError):
        return [], code if isinstance(code, str) else f"the probe exited {code}"
    if report.get("uid") != NOBODY or report.get("no_new_privs") is not True:
        return [], "the probe did not run as the unprivileged user with no_new_privs"
    own, names = _own_namespaces(), report.get("namespaces", {})
    holds = {"network": report.get("network") == "isolated",
             "ipc": names.get("ipc") not in (None, own.get("ipc")),
             "pid": names.get("pid") not in (None, own.get("pid")),
             "cgroup": _in_run_cgroup(report.get("cgroups", [])),
             "private": report.get("private_tmp") is True and report.get("landlock") is True and report.get("ptys") == "refused",
             "seccomp": all(report.get(name) == "refused" for name in ("keyrings", "kernel_interfaces", "vsock", "user_namespaces"))}
    return [layer for layer in layers if holds[layer]], report


def _find_layers():
    """Which layers this host gives the sandbox (see layers_here): what it needs (root, Linux, Landlock, a cgroup the
    checker can make), then one trusted probe run with all of them, and where that fails, one with each alone (the
    private folders with the cgroup that comes with them).  Nothing a sandboxed run does can change the answer."""
    abi = landlock_abi()
    here = {"root": False, "network": False, "ipc": False, "pid": False, "cgroup": None, "private": False, "seccomp": False,
            "landlock_abi": abi, "off": {}}
    off = here["off"]
    if not sys.platform.startswith("linux") or _LIBC is None or not hasattr(os, "O_PATH"):
        why = "it needs Linux"
    elif not hasattr(os, "unshare"):
        why = "it needs Python 3.12 or later (os.unshare)"
    elif os.getuid() != 0:
        why = "it needs root"
    else:
        why = None
    if why:
        off.update(dict.fromkeys(("network", "ipc", "pid", "cgroup", "private", "seccomp"), why))
        return here
    here["root"] = True
    cgroup, cgroup_off = _find_cgroup()
    wanted = ["network", "ipc", "pid"]
    if os.uname().machine in SECCOMP_MACHINES:
        wanted.append("seccomp")
    else:
        off["seccomp"] = f"the checker has no seccomp filter for this processor ({os.uname().machine})"
    if cgroup is not None:
        wanted.append("cgroup")
    else:
        off["cgroup"] = cgroup_off
    if abi < 1:
        off["private"] = "it needs Landlock (Linux 5.13 or later, with Landlock turned on), which comes with it"
    elif cgroup is None:
        off["private"] = "it needs a memory cgroup, which comes with it (" + cgroup_off + ")"
    else:
        plan, plan_off = _private_mounts()
        if plan is None:
            off["private"] = plan_off
        else:
            wanted.append("private")
    held, report = _probe(wanted, cgroup, abi)
    if set(held) != set(wanted):
        held, reports = [], {}
        for layer in wanted:
            if layer == "private" and "cgroup" not in held:
                continue
            alone = ["cgroup", "private"] if layer == "private" else [layer]
            found, reports[layer] = _probe(alone, cgroup, abi)
            if set(alone) <= set(found):
                held.append(layer)
        for layer in wanted:
            if layer not in held:
                told = reports.get(layer, report)
                off[layer] = "the probe found it does not hold here" + (f" ({told})" if isinstance(told, str) else "")
        if "private" in wanted and "private" not in reports:
            off["private"] = "it needs a memory cgroup, which comes with it (" + off["cgroup"] + ")"
    for layer in held:
        here[layer] = True
    here["cgroup"] = cgroup if "cgroup" in held else None
    return here


def _setup(drop, keep, cpu_seconds, memory_mb):
    """What one run gets, decided here, in the checker, from what this host allows (layers_here) and the paths the run
    reads (see _private_mounts).  Nothing a run does changes it, for that run or a later one."""
    setup = {"user": False, "network": False, "ipc": False, "pid": False, "cgroup": None, "private": None,
             "private_off": None, "cpu": cpu_seconds, "memory": memory_mb, "seccomp": None}
    if not drop:
        setup["private_off"] = "the code runs without the sandbox"
        return setup
    here = layers_here()
    if not here["root"]:
        setup["private_off"] = here["off"]["private"]
        return setup
    setup.update(user=True, network=here["network"], ipc=here["ipc"], pid=here["pid"], cgroup=here["cgroup"],
                 seccomp=seccomp_program() if here["seccomp"] else None)
    if not here["private"]:
        setup["private_off"] = here["off"]["private"]
        return setup
    plan, why = _private_mounts(keep)
    if plan is None:
        setup["private_off"] = why
    else:
        setup["private"] = dict(plan, landlock=here["landlock_abi"])
    return setup


def _layers_of(setup):
    """The layers a run had, as the checker set them up (run_job and run_script put this in their result)."""
    layers = {"user": "nobody" if setup["user"] else None, "network_namespace": setup["network"],
              "ipc_namespace": setup["ipc"], "pid_namespace": setup["pid"],
              "memory_cgroup": f"cgroup {setup['cgroup'][0]}" if setup["cgroup"] else None,
              "private_tmp": setup["private"] is not None,
              "landlock_abi": setup["private"]["landlock"] if setup["private"] is not None else 0,
              "seccomp": setup["seccomp"] is not None}
    if setup["private"] is None:
        layers["private_tmp_off"] = setup["private_off"]
    return layers


def private_plan(drop, keep=()):
    """(plan, None) for a run with the private temporary folders, or (None, why it gets none).  `keep`: as in run."""
    setup = _setup(drop, keep, 0, 0)
    return (setup["private"], None) if setup["private"] is not None else (None, setup["private_off"])


TZ = "XST+3:30"   # local time 3h30 behind UTC, no daylight saving: code that mixes local time and UTC shows it


# Variables that numpy (OpenBLAS) and scikit-learn (OpenMP) set for themselves on import when they are missing,
# with the values they set.  Set from the start, so that the environment the code sees does not change when one
# of them is first imported, partway through the runs (and before imports could change the environment at all,
# these packages could not otherwise be imported).
SET_ON_IMPORT = {"OPENBLAS_MAIN_FREE": "1", "GOTOBLAS_MAIN_FREE": "1", "KMP_DUPLICATE_LIB_OK": "True", "KMP_INIT_AT_FORK": "FALSE"}


def environment(hash_seed, path=(), private=None):
    """The sandboxed process's whole environment.  `private`: the plan of the private temporary folders (see
    _private_mounts), when the process gets them: CLAIMCHECK_PRIVATE then names them, where the audit hook lets an
    import write (child.audit).  No variable points into them: tempfile, and the packages that keep their temporary
    files, caches and configuration in a temporary folder when they find no other (matplotlib), find the private /tmp
    by themselves, and code under test sees no variable here that a repro script does not give it outside (repro.py
    removes REPRO_UNSET).  HOME stays /nonexistent, the unprivileged user's home in the password database, so that
    code which reads one and code which reads the other agree, as they do outside."""
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": TZ,
           "PYTHONHASHSEED": str(hash_seed), "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", **SET_ON_IMPORT}
    if path:   # directories a repro script also searches for installed packages (see repro.py)
        env["CLAIMCHECK_PATH"] = os.pathsep.join(path)
    if private is not None:
        env["CLAIMCHECK_PRIVATE"] = os.pathsep.join(private["covered"])
    return env


# Variables that tell programs where to keep temporary files, caches and configuration, and who the user is (the ones
# getpass.getuser reads before it falls back to the password database).  The sandbox sets none of them (see
# environment), so a repro script removes them before it runs the code, and says so: the user's run then sees what
# the search and the confirming runs saw.
REPRO_UNSET = ("TMPDIR", "TEMP", "TMP", "XDG_CACHE_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME",
               "XDG_RUNTIME_DIR", "MPLCONFIGDIR", "LOGNAME", "USER", "LNAME", "USERNAME")


def _stop(process, cgroup):
    """End a run that ran out of time or wrote too much: its process group (the process the checker started and the
    namespace's first process, whose end ends every process in the run's PID namespace), then whatever is left in its
    cgroup.  What is left in its output is read and dropped, never kept; of what is left in its standard error, the
    end is returned (STDERR_KEPT bytes at most; b"" when nothing more could be read)."""
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    if cgroup is not None:
        cgroup.kill()
    try:
        process.stdin.close()
    except (AttributeError, OSError, ValueError):
        pass
    # A process the run started in a session of its own may still hold its output, and write to it.  Without a PID
    # namespace or a cgroup (the checker without root) nothing here can reach it; the checker stops waiting for it.
    err, reading = bytearray(), {}
    for stream in (process.stdout, process.stderr):
        try:
            reading[stream.fileno()] = stream is process.stderr
        except (AttributeError, OSError, ValueError):
            pass
    try:
        deadline = time.monotonic() + 5
        while reading and time.monotonic() < deadline:
            ready, _, _ = select.select(list(reading), [], [], max(0.0, deadline - time.monotonic()))
            if not ready:
                break
            for fd in ready:
                piece = os.read(fd, 1 << 16)
                if not piece:
                    del reading[fd]
                elif reading[fd]:
                    err += piece
                    del err[:-STDERR_KEPT]
    except (OSError, ValueError):
        pass
    for stream in (process.stdout, process.stderr):
        try:
            stream.close()
        except (AttributeError, OSError, ValueError):
            pass
    try:
        process.kill()
    except OSError:
        pass
    process.wait()
    return bytes(err)


def _talk(process, data, seconds):
    """Give the run `data` on its standard input and read its output and its standard error until it exits: (output,
    the end of the standard error, None), or (None, the end of the standard error so far, why) when it ran out of time
    or wrote more than OUTPUT_BYTES to the two together.  Both are read in pieces; the output is kept up to that size
    only, and of the standard error only its last STDERR_KEPT bytes (all stderr_tail reads), so that what a run writes
    cannot fill the checker's memory (communicate would keep it all)."""
    deadline = time.monotonic() + seconds
    out, err, read, sent, data = bytearray(), bytearray(), 0, 0, memoryview(data or b"")
    with selectors.DefaultSelector() as selector:
        if len(data):
            os.set_blocking(process.stdin.fileno(), False)
            selector.register(process.stdin, selectors.EVENT_WRITE)
        else:
            process.stdin.close()
        selector.register(process.stdout, selectors.EVENT_READ)
        selector.register(process.stderr, selectors.EVENT_READ)
        while selector.get_map():
            left = deadline - time.monotonic()
            if left <= 0:
                return None, bytes(err), "timed out"
            for key, _ in selector.select(left):
                if key.fileobj is not process.stdin:
                    piece = os.read(key.fd, 1 << 16)
                    if not piece:
                        selector.unregister(key.fileobj)
                        continue
                    read += len(piece)
                    if key.fileobj is process.stderr:
                        err += piece
                        del err[:-STDERR_KEPT]
                    if read > OUTPUT_BYTES:
                        return None, bytes(err), f"the run wrote more than {OUTPUT_BYTES >> 20} MiB of output"
                    if key.fileobj is process.stdout:
                        out += piece
                    continue
                try:
                    sent += os.write(key.fd, data[sent:sent + (1 << 16)])
                except BlockingIOError:
                    continue
                except OSError:   # it closed its standard input (or ended): it reads no more
                    sent = len(data)
                if sent >= len(data):
                    selector.unregister(key.fileobj)
                    try:
                        process.stdin.close()
                    except OSError:
                        pass
    try:
        process.wait(timeout=max(0.0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        return None, bytes(err), "timed out"
    return bytes(out), bytes(err), None


def _run(args, stdin, seconds, memory_mb=2048, hash_seed=0, drop=True, path=(), keep=(), setup=None):
    """(standard output, exit status, layers, the end of the standard error) of a sandboxed Python process; (None,
    "timed out", layers, the end of the standard error) when it ran out of time, (None, "the run wrote more than 64 MiB
    of output", layers, the end of the standard error) when it wrote more than the checker reads (see _talk: the
    standard error counts), and (None, why, layers, b"") when a layer planned for it could not be set up (see
    _preexec): the run then fails, and nothing runs again without that layer.  The end of the standard error is its
    last STDERR_KEPT bytes, which the callers keep for a run that gave no result only (see stderr_tail).  `setup`:
    given by the probes only (see _probe)."""
    if setup is None:
        setup = _setup(drop, (*path, *keep), int(seconds) + 5, memory_mb)
    layers = _layers_of(setup)
    cgroup = None
    report_read, report_write = os.pipe()
    try:
        try:
            if setup["cgroup"]:
                cgroup = _Cgroup(*setup["cgroup"], setup["memory"] << 20)
            process = subprocess.Popen([sys.executable, "-s", "-P", "-B", *args], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=subprocess.PIPE, cwd="/", env=environment(hash_seed, path, setup["private"]),
                                       preexec_fn=_preexec(setup, cgroup.procs if cgroup else (), report_write))
        except (OSError, subprocess.SubprocessError) as error:
            os.close(report_write)
            report_write = None
            os.set_blocking(report_read, False)
            try:
                told = os.read(report_read, 1000).decode("utf-8", "replace")
            except OSError:
                told = ""
            return None, f"the sandbox could not be set up for this run ({told or error})", layers, b""
        os.close(report_write)
        report_write = None
        try:
            out, err, why = _talk(process, stdin, seconds + 10)
        except BaseException:
            _stop(process, cgroup)
            raise
        if why is not None:
            return None, why, layers, (err + _stop(process, cgroup))[-STDERR_KEPT:]
        return out, process.returncode, layers, err
    finally:
        if report_write is not None:
            os.close(report_write)
        os.close(report_read)
        if cgroup is not None:
            cgroup.close()


def run(args, stdin, seconds, memory_mb=2048, hash_seed=0, drop=True, path=(), keep=()):
    """(standard output, exit status) of a sandboxed Python process; (None, "timed out") when it ran out of time, and
    (None, why) when it wrote more output than the checker reads or the sandbox could not be set up for it.  `path`:
    folders a repro script searches for installed packages; those and `keep` are paths the process reads (see
    _private_mounts)."""
    out, code, _, _ = _run(args, stdin, seconds, memory_mb, hash_seed, drop, path, keep)
    return out, code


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
# The private temporary folder: the temporary folder Python finds is one of them and writable, and the rest of the
# file system is read-only.
out["private_tmp"] = False
private = [p for p in os.environ.get("CLAIMCHECK_PRIVATE", "").split(os.pathsep) if p]
try:
    import tempfile
    tmp = os.path.realpath(tempfile.gettempdir())
except (OSError, IOError):
    tmp = None
if private and tmp in private:
    try:
        probe = os.path.join(tmp, ".claimcheck-probe")
        with open(probe, "w") as handle:
            handle.write("x")
        os.remove(probe)
        out["private_tmp"] = bool(os.statvfs("/").f_flag & os.ST_RDONLY)
    except OSError:
        pass
if out["private_tmp"]:
    out["private_folders"] = private
# No pty: the multiplexers, which hand out the host's, are /dev/null (see _private_mounts).
out["ptys"] = "refused"
for name in ("/dev/ptmx", "/dev/pts/ptmx"):
    try:
        if os.stat(name).st_rdev != os.stat("/dev/null").st_rdev:
            out["ptys"] = "reachable"
    except OSError:
        pass
# Landlock: /dev/zero, which every user may write to, opens for reading and not for writing.
try:
    os.close(os.open("/dev/zero", os.O_RDONLY))
    os.close(os.open("/dev/zero", os.O_WRONLY))
    out["landlock"] = False
except PermissionError:
    out["landlock"] = True
except OSError:
    out["landlock"] = False
out["file_size_limit"] = resource.getrlimit(resource.RLIMIT_FSIZE)[0]
out["open_files"] = resource.getrlimit(resource.RLIMIT_NOFILE)[0]
# The namespaces and cgroups it is in, which the checker compares with its own, and the processes it can see.
out["namespaces"] = {}
for name in ("ipc", "mnt", "net", "pid"):
    try:
        out["namespaces"][name] = os.readlink("/proc/self/ns/" + name)
    except OSError:
        pass
try:
    out["cgroups"] = [line.rstrip("\\n").split(":", 2)[2] for line in open("/proc/self/cgroup")]
except Exception:
    out["cgroups"] = []
out["processes_seen"] = len([entry for entry in os.listdir("/proc") if entry.isdigit()])
# The seccomp filter: a key for this process's own keyring; io_uring, userfaultfd and perf_event_open (EPERM, from the
# filter, whatever the kernel would answer); an AF_VSOCK socket (EAFNOSUPPORT); then a user namespace (last: it would
# change what follows).
calls = SECCOMP_MACHINES.get(os.uname().machine)
if calls:
    import ctypes
    libc = ctypes.CDLL(None, use_errno=True)
    def refused(result, errno=1):
        if result >= 0:
            os.close(result)
            return False
        return ctypes.get_errno() == errno
    added = libc.syscall(calls["add_key"], b"user", b"claimcheck-probe", b"x", 1, -2)
    out["keyrings"] = "refused" if added == -1 and ctypes.get_errno() == 1 else "reachable"
    surface = [refused(libc.syscall(calls["io_uring_setup"], 1, None)), refused(libc.syscall(calls["userfaultfd"], 0)),
               refused(libc.syscall(calls["perf_event_open"], None, 0, -1, -1, 0))]
    out["kernel_interfaces"] = "refused" if all(surface) else "reachable"
    try:
        socket.socket(40, socket.SOCK_STREAM).close()   # AF_VSOCK
        out["vsock"] = "reachable"
    except OSError as error:
        out["vsock"] = "refused" if error.errno == 97 else "reachable"
    made = libc.syscall(calls["unshare"], CLONE_NEWUSER)
    out["user_namespaces"] = "refused" if made == -1 and ctypes.get_errno() == 1 else "allowed"
print(json.dumps(out))
""".replace("SECCOMP_MACHINES", repr(SECCOMP_MACHINES)).replace("CLONE_NEWUSER", str(CLONE_NEWUSER))


def isolation(drop=True):
    """Which operating-system layers the sandbox gets on this host, as a probe run reports them from inside: "uid",
    "no_new_privs", "network" ("isolated" in a network namespace of its own), "ipc_namespace", "pid_namespace" and
    "processes_seen" (with a PID namespace, the run's own two), "memory_cgroup" (with "memory_cgroup_kind"),
    "private_tmp" (with "private_folders" and "sockets_hidden"), "ptys" ("refused": the host's pty multiplexers are
    /dev/null in the run), "landlock" (in force in the probe) and "landlock_abi" (the kernel's: Landlock scopes
    signals from ABI 6), "signals_scoped" (by the PID namespace or Landlock), "keyrings", "kernel_interfaces"
    (io_uring, userfaultfd, perf_event_open), "vsock" (and every socket family but Unix, IPv4, IPv6 and netlink) and
    "user_namespaces" ("refused" by the seccomp filter, on x86_64 and aarch64), "file_size_limit" and "open_files".
    For each of private_tmp, memory_cgroup and pid_namespace that is off, "<name>_off" says why."""
    out, code, layers, _ = _run(["-c", PROBE], b"", 20, drop=drop)
    try:
        report = json.loads((out or b"{}").decode())
    except (UnicodeDecodeError, ValueError):
        report = {}
    if not report:
        return {"error": code if isinstance(code, str) else f"probe exited {code}"}
    own, names, groups = _own_namespaces(), report.pop("namespaces", {}), report.pop("cgroups", [])
    report["ipc_namespace"] = names.get("ipc") not in (None, own.get("ipc"))
    report["pid_namespace"] = names.get("pid") not in (None, own.get("pid"))
    report["memory_cgroup"] = layers["memory_cgroup"] is not None and _in_run_cgroup(groups)
    report["landlock_abi"] = landlock_abi()
    scoped = report.get("landlock") is True and report["landlock_abi"] >= LANDLOCK_SIGNALS
    report["signals_scoped"] = report["pid_namespace"] or scoped
    here = layers_here() if drop else {"off": dict.fromkeys(("private", "cgroup", "pid"), "the code runs without the sandbox")}
    if report.get("private_tmp"):
        plan, _ = private_plan(drop)
        report["sockets_hidden"] = (plan or {}).get("hidden", []) + (plan or {}).get("sockets", [])
    else:
        report["private_tmp_off"] = layers.get("private_tmp_off") or "the probe could not write to it"
    if report["memory_cgroup"]:
        report["memory_cgroup_kind"] = layers["memory_cgroup"]
    else:
        report["memory_cgroup_off"] = here["off"].get("cgroup") or "the probe was in no cgroup of its own"
    if not report["pid_namespace"]:
        report["pid_namespace_off"] = here["off"].get("pid") or "the probe was in the checker's PID namespace"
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
    """The search's result for one job, with "layers": the operating-system layers its process had (see _layers_of)."""
    out, code, layers, err = _run(["-c", BOOT], json.dumps(job, default=repr).encode(), seconds, memory_mb, job.get("hash_seed", 0),
                                  drop, keep=job.get("sys_path") or ())
    result = _job_result(out, code, drop, err)
    result["layers"] = layers
    return result


# The most JSON values (containers, items, keys) the checker builds from what one sandbox process wrote.  The output
# cap (OUTPUT_BYTES) bounds the bytes read, not the objects made from them: 60 MiB of "[]," would become some 20
# million lists, over a gigabyte of the checker's memory.  A genuine result holds far fewer.
RESULT_VALUES = 1_000_000
# A JSON string, or, from a quote that is never closed, the rest of the text: such text is not JSON, and without the
# second branch each later quote would scan to the end again, quadratic time in the checker on text the code wrote.
_STRINGS = re.compile(r'"[^"\\]*(?:\\.[^"\\]*)*"|"[\s\S]*')


class Unreadable(ValueError):
    """What a sandbox process wrote as its result is not one the checker accepts (see parse_result)."""


def parse_result(text):
    """The JSON object `text` holds, read as untrusted: the code under test runs in that process and can write
    anything there.  Raises Unreadable, with why, for text that is not JSON, nests deeper than the parser goes, holds
    more than RESULT_VALUES values, or is not an object."""
    values = _STRINGS.sub("", text)
    count = values.count(",") + values.count("[") + values.count("{")
    if count > RESULT_VALUES:
        raise Unreadable(f"it holds more than {RESULT_VALUES:,} values")
    try:
        data = json.loads(text)
    except RecursionError:
        raise Unreadable("it nests too deeply") from None
    except ValueError as error:
        raise Unreadable(f"it is not JSON ({str(error)[:80]})") from None
    if not isinstance(data, dict):
        raise Unreadable(f"it is a JSON {type(data).__name__}, not an object")
    return data


def _job_result(out, code, drop, err=b""):
    """The result the search's process wrote; when it wrote none, or one the checker does not accept (see
    parse_result), an "unknown" result that says why, with the end of the process's standard error in "stderr_tail"
    (see stderr_tail)."""
    if out is not None:
        text = out.decode("utf-8", "replace")
        try:
            return parse_result(text)
        except Unreadable as error:
            if text.strip():
                return _with_tail({"status": "unknown", "reason": f"the sandbox process's result could not be read: {error}"}, err)
    return _with_tail({"status": "unknown", "reason": _no_result(out, code, drop)}, err)


def _no_result(out, code, drop):
    """Why the search's process wrote no result."""
    if out is None:
        return "the sandbox process ran out of time" if code == "timed out" else code
    blocked = unreadable_by_nobody() if drop and os.getuid() == 0 else None
    if blocked:
        return (f"the sandbox runs the code as the `nobody` user, which cannot read {blocked}:"
                " install the package, or make the checkout world-readable")
    if code == -signal.SIGXCPU:   # its processor-time limit (see _restrict): the code went on past every time limit
        return "the sandbox process ran out of time (the code under test kept running after the checker's time limits)"
    if code == -signal.SIGKILL:
        return "the sandbox process was killed (out of processor time or memory)"
    return f"the sandbox process exited ({code}) without a result"


STDERR_TAIL = 600   # characters of standard error kept from a sandbox process that gave no result
STDERR_KEPT = 16 * STDERR_TAIL   # bytes of it the checker keeps while it reads (see _talk): all stderr_tail reads


def stderr_tail(err, keep=STDERR_TAIL):
    """The last `keep` characters of what a sandbox process wrote to its standard error, for a field of their own:
    never a reason, which reaches the report and the pull request comment.  The sandbox's environment holds no
    secrets (see environment); credentials in URLs are hidden all the same, as in the records (deps.scrub), and over
    more than is kept, so that a URL cut off at the start of the tail does not keep its credentials."""
    if not err:
        return ""
    from .deps import scrub
    return scrub(err[-16 * keep:].decode("utf-8", "replace")).rstrip()[-keep:]


def _with_tail(result, err):
    """`result` (one a process did not give), with "stderr_tail" when the process wrote to its standard error."""
    tail = stderr_tail(err)
    if tail:
        result["stderr_tail"] = tail
    return result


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
    # code meets the same modules loaded.  (Where the hook refuses ctypes, this import is what lets numpy load here
    # on Python 3.12, whose first import of ctypes asks for ctypes.dlopen.)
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
    data, with "layers" (see run_job).  Sandboxed runs get the operating-system layers and the checker's
    audit hook, as the search did.  A run without that line has "ran": False, a reason, and the end of its
    standard error in "stderr_tail" (see stderr_tail)."""
    prelude = REPRO_PRELUDE.replace("SANDBOXED", "True" if drop else "False")
    out, code, layers, err = _run(["-"], (prelude + script).encode(), seconds, memory_mb, hash_seed, drop, path)
    if out is None:
        return _with_tail({"ran": False, "reason": code, "layers": layers}, err)
    for line in reversed(out.decode("utf-8", "replace").splitlines()):
        if line.startswith("CLAIMCHECK-RESULT "):
            try:
                data = parse_result(line[len("CLAIMCHECK-RESULT "):])
            except Unreadable as error:
                return _with_tail({"ran": False, "reason": f"its result line could not be read: {error}", "layers": layers}, err)
            data["ran"] = True
            data["layers"] = layers
            return data
    if code == -signal.SIGXCPU:
        return _with_tail({"ran": False, "reason": "timed out", "layers": layers}, err)
    return _with_tail({"ran": False, "reason": f"no result line (exit {code})", "layers": layers}, err)
