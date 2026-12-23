"""The fixture folder: a small read-only tree of sample files offered to path-like parameters.

A parameter hinted `Path`, `PurePath` or `os.PathLike`, and a str parameter (or one of unknown type) with a
path-like name (see infer.PATH_NAMES), is offered the folder and every file and folder in it, as a Path or a
str per the hint, next to the generated values (strategies.build).  Code that lists a folder, checks that a
file exists or reads one then has something to work on, where generated paths name nothing.

The tree is the same everywhere: the same names, contents, modification times and access times (TREE, ATIME),
files read-only (0444) and folders readable and enterable only (0555).  Its place is fixed per user, never
under /tmp, /var/tmp or /dev/shm (the sandbox may see those as private folders of its own):

* /var/cache/claimcheck/fixture-1 when the checker runs as root.  The sandbox then runs the code under test
  as `nobody`, who can read the folder but not change anything in it, nor in the folder that holds it.
* $XDG_CACHE_HOME/claimcheck/fixture-1 (by default ~/.cache/claimcheck/fixture-1) for any other user.  The
  sandbox then runs the code as that same user, and what keeps the folder unchanged is the modes above and the
  sandbox's audit hook, which refuses every write, removal, rename, change of mode or time and new folder.

The checker makes the folder (ensure) outside the sandbox before a check that offers it, and checks it again
afterwards (intact): a check during which it changed is reported as unknown, never as a counterexample.  The
access time is set in the future (2038) so that reading a file does not move it on file systems mounted with
`relatime` (the usual setting): the old, new and control copies of a call then see the same times.

Repro scripts carry this module: a script whose input names the folder uses it where the check had it.  If it
is missing there, the script makes it again: in the same place when that is where the checker keeps it for the
user running the script, else in a new temporary folder that the input's paths are moved to (for_script, moved).
Standard library only.
"""
import os
import shutil
import stat
import tempfile

VERSION = 1
NAME = f"fixture-{VERSION}"
FILE_MODE = 0o444
DIR_MODE = 0o555
ATIME = 2145916800   # 2038-01-01 00:00 UTC, for every entry (see the module docstring)
# Folders the sandbox may get as private folders of its own, where it would not see the fixture.
PRIVATE_TEMP = ("/tmp", "/var/tmp", "/dev/shm")
SAFE_ROOT = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_./-")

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


def intact(root, owner=None):
    """Whether `root` holds the fixture exactly: the same entries and nothing else, no links, the same kinds,
    contents, modes and modification times; with `owner`, every entry owned by that user id.  Reading only."""
    try:
        for rel, content, mtime in TREE:
            path = os.path.join(root, rel) if rel else root
            info = os.lstat(path)
            if owner is not None and info.st_uid != owner:
                return False
            if info.st_mtime_ns != mtime * 10 ** 9:
                return False
            if content is None:
                if not stat.S_ISDIR(info.st_mode) or stat.S_IMODE(info.st_mode) != DIR_MODE:
                    return False
                if set(os.listdir(path)) != _children(rel):
                    return False
            else:
                data = content.encode("utf-8")
                if not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != FILE_MODE or info.st_size != len(data):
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


def _write(folder):
    """The tree, written into the empty folder `folder` (which becomes the fixture's root)."""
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
    order = sorted(TREE, key=lambda entry: (entry[1] is None, -entry[0].count("/") if entry[0] else 1))
    for rel, _, mtime in order:
        os.utime(os.path.join(folder, rel) if rel else folder, (ATIME, mtime), follow_symlinks=False)
    for rel, content, _ in order:
        os.chmod(os.path.join(folder, rel) if rel else folder, DIR_MODE if content is None else FILE_MODE)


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


def build_at(root, public=None):
    """Make the fixture at `root`, replacing anything there that is not the fixture.  It is written into a new
    folder next to `root` and renamed into place, so another process never sees it half made; when two make it at
    once, the second finds the first's.  `public` (default: when running as root): folders made above it can be
    entered by every user.  OSError when it cannot be made there."""
    public = os.geteuid() == 0 if public is None else public
    parent = _parent(root, public)
    for _ in range(3):
        if intact(root, owner=os.geteuid()):
            return root
        made = tempfile.mkdtemp(prefix=f".{NAME}-", dir=parent)
        try:
            _write(made)
            try:
                os.rename(made, root)
                made = None
            except OSError:
                if os.path.lexists(root) and not intact(root, owner=os.geteuid()):
                    try:
                        _clear(root, parent)
                    except OSError:
                        pass
        finally:
            if made is not None:
                _remove(made)
    if not intact(root, owner=os.geteuid()):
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
    """The fixture's root, made or mended if needed; None when it cannot be made at its place (see location), when
    its holding folder is not safe (held_safely), or, when running as root, the sandbox's user could not reach it."""
    root = location()
    if root is None or not set(root) <= SAFE_ROOT:   # a repro script moves the input's paths by plain text replacement
        return None
    if not intact(root, owner=os.geteuid()):
        try:
            build_at(root)
        except OSError:
            return None
    if not held_safely(root) or (os.geteuid() == 0 and not reachable_by_all(root)):
        return None
    return root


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
    try:
        folder = tempfile.mkdtemp(prefix="claimcheck-fixture-")
        moved_root = os.path.join(folder, NAME)
        if set(moved_root) <= SAFE_ROOT:
            build_at(moved_root, public=False)
            if intact(moved_root):
                return moved_root, (f"the checker's fixture folder is not at {root} here; made it at {moved_root} "
                                    "instead, and the input's paths point there")
        else:
            os.rmdir(folder)
    except OSError:
        pass
    return None, f"this script needs the checker's fixture folder at {root}, which is missing here and cannot be made"


def moved(source, old, new):
    """A repro script's input (source text of each argument) with the fixture's root `old` replaced by `new`."""
    if not source:
        return source
    change = lambda text: text.replace(old, new) if isinstance(text, str) else text
    return {"args": [change(a) for a in source.get("args", [])],
            "kwargs": {k: change(v) for k, v in source.get("kwargs", {}).items()},
            "self": change(source.get("self"))}
