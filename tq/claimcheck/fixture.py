"""The fixture folder: a small tree of sample files offered to path-like parameters.

A parameter hinted `Path`, `PurePath` or `os.PathLike`, and a str parameter (or one of unknown type) with a
path-like name (see infer.PATH_NAMES), is offered the folder and every file and folder in it, as a Path or a
str per the hint, next to the generated values (strategies.build).  Code that lists a folder, checks that a
file exists or reads one then has something to work on, where generated paths name nothing.  The paths name
the checker's own sample folder, never the project's files.

The tree is the same everywhere: the same names, contents, modification times and access times (TREE, ATIME).
Its name comes from a hash of all that (NAME), so two checker versions whose trees differ never share a folder.
Its place is fixed per user, never under /tmp, /var/tmp or /dev/shm (the sandbox may see those as private
folders of its own):

* /var/cache/claimcheck/fixture-<hash> when the checker runs as root.  Files are read-only (0444) and folders
  readable and enterable only (0555).  The sandbox runs the code under test as `nobody`, who can read the
  folder but not change anything in it, nor in the folder that holds it.
* $XDG_CACHE_HOME/claimcheck/fixture-<hash> (by default ~/.cache/claimcheck/...) for any other user.  The
  sandbox then runs the code as that same user, the folder's owner, so its modes are no barrier and are left
  owner-writable (files 0644, folders 0755: the user can remove the folder with `rm -rf`).  What keeps it
  unchanged is the sandbox's audit hook (child.audit), which refuses opening a file for writing, truncating,
  removing, renaming, linking, changing a mode, an owner, a time or an extended attribute, and making a
  folder.  It cannot refuse what Python raises no audit event for (os.mkfifo and os.mknod can still add an
  entry), and it lets fcntl.ioctl through, audited (it can change a file's flags).

Either way the checker makes the folder (ensure) outside the sandbox before a check that offers it, puts its
access times back, and checks it again afterwards (intact, signature): a check during which it changed is
reported as unknown, never as a counterexample.  That check is what stands behind the gaps above.  The access
time is set in the future (2038) so that reading a file does not move it on file systems mounted with
`relatime` (the usual setting): the old, new and control copies of a call then see the same times.  On a file
system mounted with `strictatime` every read moves it; a call whose result shows it then differs from the
control's and is set aside.

Checks in flight.  The signature holds each entry's change time: it is the only time that shows a change made
with fcntl.ioctl (a file's flags), which code under test can make without root.  Putting access times back
(reset_times) changes it as well, so one check doing it would end another check in flight as unknown.  ensure()
therefore takes a shared lock (flock) on a file next to the folder (.fixture-<hash>.lock, 0600: as root, the
sandbox's user cannot open it), which the process keeps until release(); the engine releases it when the check
that took the signature has compared it again.  Access times are put back only by an ensure() that can take the
lock alone, that is when no check is in flight anywhere; otherwise they are left as they are (on `strictatime`
the calls whose results show them are set aside, as they are there anyway).

Repro scripts carry this module: a script whose input names the folder uses it where the check had it.  If it
is missing there, the script makes it again: in the same place when that is where the checker keeps it for the
user running the script, else in a new temporary folder that the input's paths are moved to (with the modes the
checker's folder had: read-only when it was the one root keeps), and which the script removes when it ends
(for_script, moved, discard).  The checker tries such a script on a second copy before it reports the
counterexample (elsewhere): one in a new folder named as a script names its own, with the fixture's modes and
owned by the user who runs the code, as a script's copy is owned by whoever runs it, in a place whose path shares no folder name with the fixture's (/srv,
/opt or /var/lib as root; it cannot be the temporary folder a script would use, which the sandbox may not see).
Standard library only.
"""
import hashlib
import json
import os
import shutil
import stat
import tempfile
import time

try:
    import fcntl
except ImportError:   # (repro scripts carry this module, and may run where there is no fcntl)
    fcntl = None

FILE_MODE = 0o444        # as root (see the module docstring)
DIR_MODE = 0o555
USER_FILE_MODE = 0o644   # for any other user, and in a repro script's own copy
USER_DIR_MODE = 0o755
ATIME = 2145916800   # 2038-01-01 00:00 UTC, for every entry (see the module docstring)
# Folders the sandbox may get as private folders of its own, where it would not see the fixture.
PRIVATE_TEMP = ("/tmp", "/var/tmp", "/dev/shm")
SAFE_ROOT = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-")
# Where a second copy of the fixture can go as root (elsewhere): folders every user can enter and only root can
# write in, none of them under a folder the sandbox may see as its own (PRIVATE_TEMP), in order of preference.
ELSEWHERE_BASES = ("/srv", "/opt", "/var/lib")
SANDBOX_UID = 65534   # the user the sandbox runs the code as when the checker runs as root (sandbox.NOBODY)
COPY_PREFIX = "claimcheck-fixture-"   # the new folder a copy made for a script, or a second copy, goes in

# (path in the folder, contents or None for a folder, modification time).  The folder itself first; parents
# before their entries.  The times are whole seconds between 2019 and 2023, in no particular order of names.
TREE = (
    ("", None, 1700000000),
    (".hidden", "token=example\n", 1600000000),
    ("README.md", "# Example\n\nA small folder of sample files.\n", 1650000000),
    ("config.yaml", "name: example\ncount: 3\nenabled: true\n", 1620000000),
    ("data.json", '{"name": "example", "count": 3, "tags": ["a", "b"]}\n', 1690000000),
    ("empty.txt", "", 1580000000),
    ("events.log", "2024-01-01 00:00:00 INFO started\n2024-01-01 00:00:05 ERROR stopped\n", 1695000000),
    ("notes.txt", "first line\nsecond line\n", 1560000000),
    ("script.py", "def main():\n    return 42\n", 1640000000),
    ("table.csv", "id,name,score\n1,alpha,0.5\n2,beta,1.5\n", 1570000000),
    ("empty", None, 1610000000),
    ("sub", None, 1680000000),
    ("sub/inner", None, 1670000000),
    ("sub/inner/deep.json", "[1, 2, 3]\n", 1660000000),
    ("sub/nested.txt", "nested\n", 1630000000),
)


def _name():
    """fixture-<hash>: the hash of everything the tree holds (see the module docstring)."""
    data = json.dumps({"tree": TREE, "atime": ATIME, "modes": [FILE_MODE, DIR_MODE, USER_FILE_MODE, USER_DIR_MODE]})
    return "fixture-" + hashlib.sha256(data.encode("utf-8")).hexdigest()[:12]


NAME = _name()
WHY = [""]   # why the last ensure() gave no folder (see unavailable)
HELD = [None]   # (root, descriptor) of this process's lock file next to the fixture (see "Checks in flight" above)


def modes(writable):
    """(folder mode, file mode): owner-writable ones, or read-only ones."""
    return (USER_DIR_MODE, USER_FILE_MODE) if writable else (DIR_MODE, FILE_MODE)


def location(uid=None):
    """Where the fixture folder goes for a user (default: this process's), or None when that place is under a
    folder the sandbox may see as private, or there is no home folder to put it in."""
    uid = os.geteuid() if uid is None else uid
    if uid == 0:
        base = "/var/cache/claimcheck"
    else:
        cache = os.environ.get("XDG_CACHE_HOME") or ""
        if not os.path.isabs(cache):
            home = os.path.expanduser("~")
            if not os.path.isabs(home) or home == "/":
                return None
            cache = os.path.join(home, ".cache")
        base = os.path.join(cache, "claimcheck")
    if under_private_temp(base):
        return None
    return os.path.join(base, NAME)


def under_private_temp(path):
    """Whether a path (its folders' links followed) is in /tmp, /var/tmp or /dev/shm."""
    real = os.path.realpath(path)
    for folder in PRIVATE_TEMP:
        for form in {folder, os.path.realpath(folder)}:
            if real == form or real.startswith(form.rstrip("/") + "/"):
                return True
    return False


def offered(root):
    """The paths the inputs are offered: the folder, then every file and folder in it (TREE order)."""
    return [os.path.join(root, rel) if rel else root for rel, _, _ in TREE]


def _children(rel):
    prefix = rel + "/" if rel else ""
    return {r[len(prefix):] for r, _, _ in TREE if r and r.startswith(prefix) and "/" not in r[len(prefix):]}


def intact(root, owner=None, writable=None):
    """Whether `root` holds the fixture exactly: the same entries and nothing else, no links, the same kinds,
    contents and modification times, and one of the two sets of modes (modes) throughout, or with `writable` the
    one it names; with `owner`, every entry owned by that user id.  Reading only."""
    try:
        found = stat.S_IMODE(os.lstat(root).st_mode) == USER_DIR_MODE
        if writable is not None and found != writable:
            return False
        dir_mode, file_mode = modes(found)
        for rel, content, mtime in TREE:
            path = os.path.join(root, rel) if rel else root
            info = os.lstat(path)
            if owner is not None and info.st_uid != owner:
                return False
            if info.st_mtime_ns != mtime * 10 ** 9:
                return False
            if content is None:
                if not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != dir_mode:
                    return False
                if set(os.listdir(path)) != _children(rel):
                    return False
            else:
                data = content.encode("utf-8")
                if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != file_mode or info.st_size != len(data):
                    return False
                with open(path, "rb") as handle:
                    if handle.read() != data:
                        return False
    except (OSError, ValueError):
        return False
    return True


def signature(root):
    """What would show any change to the fixture or its replacement by another copy: each entry's inode, change
    time, modification time, size and mode (reading a file changes none of them); None when an entry is missing."""
    out = []
    try:
        for rel, _, _ in TREE:
            info = os.lstat(os.path.join(root, rel) if rel else root)
            out.append((rel, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size, info.st_mode))
    except OSError:
        return None
    return out


def times_moved(root):
    """Whether an entry's access time is no longer ATIME (reading moves it on a file system mounted with
    `strictatime`)."""
    try:
        return any(os.lstat(os.path.join(root, rel) if rel else root).st_atime_ns != ATIME * 10 ** 9 for rel, _, _ in TREE)
    except OSError:
        return False


def reset_times(root):
    """Put every entry's access time back to ATIME, its modification time unchanged (deepest first: setting a
    folder's times after its entries')."""
    order = sorted(TREE, key=lambda entry: (entry[1] is None, -entry[0].count("/") if entry[0] else 1))
    for rel, _, mtime in order:
        os.utime(os.path.join(root, rel) if rel else root, (ATIME, mtime), follow_symlinks=False)


def _write(folder, writable):
    """The tree, written into the empty folder `folder` (which becomes the fixture's root), with the modes
    modes(writable) gives."""
    for rel, content, _ in TREE:
        if rel and content is None:
            os.mkdir(os.path.join(folder, rel), 0o700)
    for rel, content, _ in TREE:
        if content is not None:
            descriptor = os.open(os.path.join(folder, rel), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0), 0o600)
            with os.fdopen(descriptor, "wb") as handle:
                handle.write(content.encode("utf-8"))
    # Times after every entry exists (adding an entry moves its folder's time), deepest first, the root last;
    # then the modes, which leave the times alone.
    reset_times(folder)
    dir_mode, file_mode = modes(writable)
    order = sorted(TREE, key=lambda entry: (entry[1] is None, -entry[0].count("/") if entry[0] else 1))
    for rel, content, _ in order:
        os.chmod(os.path.join(folder, rel) if rel else folder, dir_mode if content is None else file_mode)


def _remove(path):
    """Remove whatever is at `path`: a damaged fixture, or one half made (its folders are read-only)."""
    if not os.path.lexists(path):
        return
    if os.path.islink(path) or not os.path.isdir(path):
        os.unlink(path)
        return

    def writable(folder):
        os.chmod(folder, 0o700)
        for name in os.listdir(folder):
            child = os.path.join(folder, name)
            if os.path.isdir(child) and not os.path.islink(child):
                writable(child)
    if os.geteuid() != 0:   # (root needs no write permission; nor does it change modes in a copy another user owned)
        try:
            writable(path)
        except OSError:
            pass
    shutil.rmtree(path, ignore_errors=True)


def _parent(root, public):
    """Make the folder that holds the fixture, and every missing folder above it; with `public`, each one made
    here can be entered by every user (the sandbox's user must reach the fixture).  Raises PermissionError
    unless the holding folder is this user's own and no one else can write in it (else another user could
    swap the fixture for a folder of their own)."""
    parent = os.path.dirname(root)
    missing = []
    folder = parent
    while folder and not os.path.lexists(folder):
        missing.append(folder)
        folder = os.path.dirname(folder)
    for folder in reversed(missing):
        try:
            os.mkdir(folder, 0o755 if public else 0o700)
        except FileExistsError:
            continue
        os.chmod(folder, 0o755 if public else 0o700)
    info = os.lstat(parent)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
        raise PermissionError(f"{parent} is not a folder that only this user can write in")
    if public and not info.st_mode & 0o005:
        os.chmod(parent, stat.S_IMODE(info.st_mode) | 0o005)
    return parent


def _clear(root, parent):
    """Take a damaged fixture (or anything else) out of the way at `root`."""
    if os.path.islink(root) or not os.path.isdir(root):
        os.unlink(root)
        return
    aside = tempfile.mkdtemp(prefix=f".{NAME}-old-", dir=parent)
    try:
        os.rename(root, aside)   # onto the empty folder just made: a folder may replace an empty one
    finally:
        _remove(aside)


def build_at(root, public=None, writable=None):
    """Make the fixture at `root`, replacing anything there that is not the fixture.  It is written into a new
    folder next to `root` and renamed into place, so another process never sees it half made; when two make it at
    once, the second finds the first's.  `public` (default: when running as root): folders made above it can be
    entered by every user.  `writable` (default: when not running as root): owner-writable modes (see the module
    docstring).  OSError when it cannot be made there."""
    public = os.geteuid() == 0 if public is None else public
    writable = os.geteuid() != 0 if writable is None else writable
    parent = _parent(root, public)
    for _ in range(3):
        if intact(root, owner=os.geteuid(), writable=writable):
            return root
        made = tempfile.mkdtemp(prefix=f".{NAME}-", dir=parent)
        try:
            _write(made, writable)
            try:
                os.rename(made, root)
                made = None
            except OSError:
                if os.path.lexists(root) and not intact(root, owner=os.geteuid(), writable=writable):
                    try:
                        _clear(root, parent)
                    except OSError:
                        pass
        finally:
            if made is not None:
                _remove(made)
    if not intact(root, owner=os.geteuid(), writable=writable):
        raise OSError(f"could not make the fixture folder at {root}")
    return root


def reachable_by_all(path):
    """Whether every user can enter each folder above `path` (the sandbox's user must, to reach it)."""
    current = os.path.sep
    for part in [p for p in path.split(os.path.sep) if p]:
        try:
            if not os.stat(current).st_mode & stat.S_IXOTH:
                return False
        except OSError:
            return False
        current = os.path.join(current, part)
    return True


def held_safely(root):
    """Whether the folder that holds `root` is this user's own and no one else can write in it: else another
    user (the sandbox's included) could rename the fixture away and put a folder of their own in its place."""
    try:
        info = os.lstat(os.path.dirname(root))
    except OSError:
        return False
    return stat.S_ISDIR(info.st_mode) and info.st_uid == os.geteuid() and not info.st_mode & 0o022


def ensure():
    """The fixture's root, made or mended if needed, its access times put back unless a check may be in flight,
    held by this process until release() (see "Checks in flight" in the module docstring); None when it cannot be
    made at its place (see location),
    when its holding folder is not safe (held_safely), or, when running as root, the sandbox's user could not
    reach it.  WHY then says which (see unavailable)."""
    WHY[0] = ""
    root = location()
    if root is None:
        WHY[0] = ("its place (/var/cache/claimcheck as root, else under $XDG_CACHE_HOME or ~/.cache) is in a temporary "
                  "folder the sandbox may see as its own, or there is no home folder")
        return None
    if not set(root) <= SAFE_ROOT:   # a repro script moves the input's paths by plain text replacement
        WHY[0] = f"its place, {root}, has characters a repro script could not move by plain text replacement"
        return None
    if not intact(root, owner=os.geteuid(), writable=os.geteuid() != 0):
        try:
            build_at(root)
        except OSError as error:
            WHY[0] = f"it could not be made at {root} ({error})"
            return None
    if not held_safely(root):
        WHY[0] = f"the folder that holds it, {os.path.dirname(root)}, is not this user's own, or others can write in it"
        return None
    if os.geteuid() == 0 and not reachable_by_all(root):
        WHY[0] = f"the sandbox's user cannot reach {root}: a folder above it is not open to every user"
        return None
    lock = _lock_file(root)
    if times_moved(root) and lock is not None:   # reading moved them (a file system mounted with strictatime)
        _flock(lock, "LOCK_UN")   # (this process's own: none of its checks is in flight while it calls this)
        if _flock(lock, "LOCK_EX"):   # no check in flight anywhere: put them back (see "Checks in flight" above)
            try:
                reset_times(root)
            except OSError as error:
                _flock(lock, "LOCK_UN")
                WHY[0] = f"its access times could not be put back ({error})"
                return None
    if lock is not None:
        _flock(lock, "LOCK_SH", wait=HOLD_WAIT)
    return root


# How long ensure waits for the shared lock: another checker holds the lock alone only while it puts the access
# times back.  Without root, code under test runs as the lock file's owner and could keep it; the check then goes
# on without the lock, and if another check puts the times back meanwhile, it ends unknown.
HOLD_WAIT = 2.0


def release():
    """Give up this process's lock on the fixture (see "Checks in flight" in the module docstring): the check
    that took its signature has compared it again."""
    if HELD[0] is not None:
        _flock(HELD[0][1], "LOCK_UN")


def _lock_file(root):
    """The descriptor of the lock file next to the fixture at `root`, opened once per process; None where it
    cannot be had (no fcntl, a folder it cannot be made in)."""
    if fcntl is None:
        return None
    if HELD[0] is None or HELD[0][0] != root:
        path = os.path.join(os.path.dirname(root), "." + os.path.basename(root) + ".lock")
        try:
            descriptor = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
        except OSError:
            return None
        if HELD[0] is not None:
            os.close(HELD[0][1])
        HELD[0] = (root, descriptor)
    return HELD[0][1]


def _flock(descriptor, how, wait=0.0):
    """Whether fcntl.flock(descriptor, how) succeeded within `wait` seconds (never blocking longer)."""
    deadline = time.monotonic() + wait
    while True:
        try:
            fcntl.flock(descriptor, getattr(fcntl, how) | (0 if how == "LOCK_UN" else fcntl.LOCK_NB))
            return True
        except BlockingIOError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.01)
        except OSError:
            return False


def unavailable():
    """Why the last ensure() gave no folder, in words for a report."""
    return WHY[0] or "it could not be made"


def for_script(root):
    """(root to use, note) for a repro script whose input names the fixture at `root`: `root` itself when the
    fixture is there, or when it is missing, `root` is where the checker keeps it for this user (location) and it
    can be made there; else a new folder in the temporary folder, made for the script, that the input's paths are
    moved to.  The script makes no folder anywhere else (a script made on another machine names that machine's
    place).  (None, why) when neither can be had, as in a sandboxed run, which writes nothing."""
    if intact(root):
        return root, None
    if root == location():
        try:
            build_at(root)
            if intact(root):
                return root, f"made the checker's fixture folder at {root}"
        except OSError:
            pass
    # The copy has the modes the checker's own folder had (read-only where the checker ran as root), so that code
    # whose result hangs on whether it may write there sees in this copy what it saw in the check.
    writable = root != location(uid=0)
    for base in temporary_folders():
        folder = None
        try:
            folder = tempfile.mkdtemp(prefix=COPY_PREFIX, dir=base)
            moved_root = os.path.join(folder, NAME)
            if set(moved_root) <= SAFE_ROOT:   # (else another temporary folder: the input's paths are moved as text)
                build_at(moved_root, public=False, writable=writable)
                if intact(moved_root):
                    return moved_root, (f"the checker's fixture folder is not at {root} here; made it at {moved_root} "
                                        "instead (removed when the script ends), and the input's paths point there")
        except OSError:
            pass
        if folder is not None:
            _remove(folder)
    return None, f"this script needs the checker's fixture folder at {root}, which is missing here and cannot be made"


def temporary_folders():
    """Where for_script may make a copy, in order: the temporary folder Python finds (it honours TMPDIR), then /tmp
    and /var/tmp, for a TMPDIR whose path holds a character a copy's path may not (SAFE_ROOT)."""
    try:
        first = [tempfile.gettempdir()]
    except OSError:   # (none it can use)
        first = []
    found = []
    for base in first + ["/tmp", "/var/tmp"]:
        if base not in found and os.path.isdir(base):
            found.append(base)
    return found


def discard(root):
    """Remove a copy that for_script made in a new temporary folder, with that folder; nothing else."""
    folder = os.path.dirname(root)
    temporary = set(temporary_folders()) | {os.path.realpath(base) for base in temporary_folders()}
    if os.path.basename(root) == NAME and os.path.basename(folder).startswith(COPY_PREFIX) \
            and os.path.dirname(folder) in temporary:
        _remove(folder)


def elsewhere_base(root):
    """The folder a second copy of the fixture at `root` goes in (see elsewhere), or None.  As root, the first of
    ELSEWHERE_BASES this user alone can write in and every user can reach (the sandbox's user must) whose path
    shares no folder name with the folders above `root`, or failing that the first such folder at all; for any
    other user (the sandbox then runs as that user), $XDG_RUNTIME_DIR, or else the home folder, when only that
    user can write in it.  The folder that holds the fixture (held_safely) comes last: a copy there differs from
    the fixture in its path's length and its modes, if not in the folders above it."""
    uid = os.geteuid()
    candidates = ELSEWHERE_BASES if uid == 0 else (os.environ.get("XDG_RUNTIME_DIR") or "", os.path.expanduser("~"))
    candidates = tuple(candidates) + (os.path.dirname(root),)
    taken = {part for part in os.path.dirname(root).split(os.sep) if part}
    usable = []
    for base in candidates:
        if not os.path.isabs(base) or base == "/" or not set(base) <= SAFE_ROOT or under_private_temp(base):
            continue
        try:
            info = os.lstat(base)
        except OSError:
            continue
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid or info.st_mode & 0o022:
            continue
        if uid == 0 and not reachable_by_all(os.path.join(base, NAME)):
            continue
        usable.append(base)
    apart = [base for base in usable if not taken & {part for part in base.split(os.sep) if part}]
    return (apart or usable or [None])[0]


def elsewhere(root):
    """A second copy of the fixture, for the checker to confirm a counterexample whose input names the fixture the
    way a repro script run by another user or on another machine would (for_script, moved): with the input's
    paths moved to a copy at a place whose path shares no folder name with the fixture's (elsewhere_base), in a
    new folder named as a script names its own.  It has the fixture's modes and, as a script's own copy is owned by
    whoever runs the script, it is owned by the user who runs the code (the sandbox's user, when the checker runs
    as root): a difference that hangs on who owns the folder does not come back there.  None when it cannot be
    made.  remove_copy takes it away."""
    base = elsewhere_base(root)
    if base is None:
        return None
    folder = None
    try:
        folder = tempfile.mkdtemp(prefix=COPY_PREFIX, dir=base)
        public = os.geteuid() == 0
        os.chmod(folder, 0o755 if public else 0o700)
        copy = os.path.join(folder, NAME)
        if set(copy) <= SAFE_ROOT and build_at(copy, public=public) == copy and intact(copy):
            if public:   # owned by the user who runs the code, as a script's own copy is
                for rel, _, _ in TREE:
                    os.lchown(os.path.join(copy, rel) if rel else copy, SANDBOX_UID, SANDBOX_UID)
            return copy
    except OSError:
        pass
    if folder is not None:
        _remove(folder)
    return None


def remove_copy(copy):
    """Remove a copy made by elsewhere, with the folder made for it; nothing else."""
    folder = os.path.dirname(copy)
    if os.path.basename(copy) == NAME and os.path.basename(folder).startswith(COPY_PREFIX):
        _remove(folder)


def moved(source, old, new):
    """A repro script's input (source text of each argument) with the fixture's root `old` replaced by `new`."""
    if not source:
        return source
    change = lambda text: text.replace(old, new) if isinstance(text, str) else text
    return {"args": [change(a) for a in source.get("args", [])],
            "kwargs": {k: change(v) for k, v in source.get("kwargs", {}).items()},
            "self": change(source.get("self"))}
