"""The sandbox process: load both versions, search for an input on which they differ.

Reads one job (JSON) on stdin and writes one result (JSON) on the stdout it was
given; the code under test sees stdout and stderr pointed at /dev/null.
"""
import ast
import collections
import copy
import datetime
import decimal
import functools
import importlib._bootstrap
import importlib._bootstrap_external
import inspect
import json
import math
import os
import pathlib
import stat
import sys
import tempfile
import threading
import time
import types
import unicodedata

from . import runtime
from .runtime import exception_name
from .runtime import (ALL_PRIVATE, PROBE, Construct, EnumPick, OMIT, OneShot, Outcome, World, call, canon, canon_call, close, deref,
                      mask_slow,
                      describe, missing_change, object_state, path_text, private_names, py_equal, same_items, short, strip_private,
                      type_change, type_name, unordered, widen)
from .stubs import StubTouched
from .stubs import TOUCHED

WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_TRUNC
BLOCKED_EVENTS = {
    "os.system", "os.fork", "os.forkpty", "os.kill", "os.killpg", "os.remove", "os.rmdir", "os.rename",
    "os.replace", "os.mkdir", "os.chmod", "os.chown", "os.link", "os.symlink", "os.truncate", "os.utime",
    "os.putenv", "os.unsetenv", "os.chroot", "os.setuid", "os.setgid", "os.add_dll_directory", "os.startfile",
    "pty.spawn", "builtins.input", "webbrowser.open", "sqlite3.connect", "ftplib.connect", "smtplib.connect",
    "poplib.connect", "imaplib.open", "telnetlib.Telnet.open", "nntplib.connect", "http.client.connect",
    "urllib.Request", "mmap.__new__", "msvcrt.locking", "sys._current_frames", "resource.setrlimit", "resource.prlimit",
    "os.setxattr", "os.removexattr",   # data or metadata on a file, which the file-size limit does not stop
    # A subinterpreter runs without this hook.  Python 3.13's _interpreters module makes one with no event at all
    # (docs/CLAIM_CHECK.md, Limits); this refuses every other way, and every way on 3.12 (where 3.12.3 then crashes,
    # which ends the run).
    "cpython.PyInterpreterState_New",
}
BLOCKED_PREFIXES = ("socket.", "subprocess.", "os.exec", "os.spawn", "os.posix_spawn", "shutil.", "winreg.", "_winapi.")
NOBODY = 65534   # sandbox.NOBODY


# The private temporary folders (sandbox.environment), when the sandbox gave the process them.
PRIVATE = tuple(p for p in os.environ.get("CLAIMCHECK_PRIVATE", "").split(os.pathsep) if os.path.isabs(p))
# Read once, then gone, before any code under test loads: the variable would tell that code it runs in the checker's
# sandbox, where a repro script's run outside it has none (code can still tell by other means; see repro.py).
os.environ.pop("CLAIMCHECK_PRIVATE", None)


def _native_allowed():
    """Whether the code may call native code itself, through ctypes: only where the operating system, not this hook,
    is what holds against native code, as for the compiled code of installed packages, which run for real only there
    (cli.package_mode).  That is a process the checker set up as root (sandbox.py): running as the unprivileged user,
    with no_new_privs, in a network namespace of its own, with the private folders (a file system that is read-only
    but for them) and Landlock in force, which this process confirms for itself here, when this module loads, before
    any code under test runs.  Elsewhere (the checker without root, or a host without those layers) this hook is all
    that stands between the code and the host, so ctypes stays refused."""
    try:
        if os.getuid() != NOBODY or os.geteuid() != NOBODY:
            return False
        with open("/proc/self/status") as handle:
            if handle.read().split("NoNewPrivs:")[1].split()[0] != "1":
                return False
        import socket
        if [name for _, name in socket.if_nameindex()] not in ([], ["lo"]):
            return False
        # The private folders: a file system of their own, writable, where the rest is read-only.
        root = os.stat("/").st_dev
        if os.path.realpath("/tmp") not in PRIVATE or not os.statvfs("/").f_flag & os.ST_RDONLY:
            return False
        if any(os.stat(folder).st_dev == root or os.statvfs(folder).f_flag & os.ST_RDONLY for folder in PRIVATE):
            return False
        # Landlock: /dev/zero, a device every user may write to, opens for reading and not for writing.
        if not os.stat("/dev/zero").st_mode & 0o002:
            return False
        os.close(os.open("/dev/zero", os.O_RDONLY))
        try:
            os.close(os.open("/dev/zero", os.O_WRONLY))
            return False
        except PermissionError:
            return True
    except Exception:
        return False


NATIVE = _native_allowed()

# What an import may do that the code under test may not (see sandbox.py): change environment variables, map memory
# (anonymous, or a file it only reads: polars runs a processor check from memory it maps), and write inside the private
# temporary folders, when the sandbox has them.  For each event that writes, where its path arguments are: (index of
# the path or file descriptor, index of the folder descriptor it is relative to, or None).
ENVIRONMENT_EVENTS = ("os.putenv", "os.unsetenv")
MAP_READ, MAP_COPY = 1, 3   # mmap.ACCESS_READ and mmap.ACCESS_COPY: the mapped file is not written
WRITE_PATHS = {"os.mkdir": ((0, 2),), "os.remove": ((0, 1),), "os.rmdir": ((0, 1),), "os.rename": ((0, 2), (1, 3)),
               "os.replace": ((0, 2), (1, 3)), "os.truncate": ((0, None),), "os.utime": ((0, 3),), "os.chmod": ((0, 2),)}


def _import_code(*modules):
    """The code objects of the import system's own functions and methods (importlib._bootstrap and
    importlib._bootstrap_external, the frozen modules every import runs through), found when this module is
    loaded, before any code under test runs.  Held here, so that their ids stay theirs."""
    namespaces = [vars(module) for module in modules]
    found = {}

    def add(code):
        if isinstance(code, types.CodeType) and id(code) not in found:
            found[id(code)] = code
            for constant in code.co_consts:
                add(constant)

    def visit(namespace, classes):
        for value in list(namespace.values()):
            if isinstance(value, (staticmethod, classmethod)):
                value = value.__func__
            for item in (value.fget, value.fset, value.fdel) if isinstance(value, property) else (value,):
                if isinstance(item, types.FunctionType) and any(item.__globals__ is n for n in namespaces):
                    add(item.__code__)
                elif isinstance(item, type) and item not in classes:
                    classes.append(item)
                    visit(vars(item), classes)

    classes = []
    for namespace in namespaces:
        visit(namespace, classes)
    return found


IMPORT_CODE = _import_code(importlib._bootstrap, importlib._bootstrap_external)
IMPORT_GLOBALS = (vars(importlib._bootstrap), vars(importlib._bootstrap_external))


def importing():
    """Whether a module is being imported: a frame running the import system's own code (IMPORT_CODE) is on this
    thread's stack.  That is so while an installed package or a module of the standard library runs its top-level
    code, the first time it is imported; never for the code under test's own modules, which the checker loads
    itself (runtime.World), and never in a call that imports nothing."""
    first, second = IMPORT_GLOBALS
    frame = sys._getframe(1)
    while frame is not None:
        # The globals first: reading f_code is itself an audited event, so it is read only for the import system's frames.
        namespace = frame.f_globals
        if (namespace is first or namespace is second) and id(frame.f_code) in IMPORT_CODE:
            return True
        frame = frame.f_back
    return False


def private_path(path, folder=None, absolute=False):
    """Whether `path` (a path, or a file descriptor) lies inside the private temporary folders once every symbolic
    link in it is resolved, and not in a folder bound back in from the host (read-only, see sandbox.py).
    `folder`: the descriptor of the folder a relative path is relative to (-1 or None for the current one).
    `absolute`: a relative path does not count (for "open", whose event does not say which folder descriptor
    os.open was given).  Anything this cannot tell counts as outside."""
    if not PRIVATE:
        return False
    try:
        if isinstance(path, int):
            target = os.readlink(f"/proc/self/fd/{path}")
        else:
            target = os.fsdecode(os.fspath(path))
            if not os.path.isabs(target):
                if absolute:
                    return False
                if folder not in (None, -1):
                    target = os.path.join(os.readlink(f"/proc/self/fd/{folder}"), target)
        real = os.path.realpath(target)
        if not any(real == root or real.startswith(root + os.sep) for root in PRIVATE):
            return False
        place = real   # the nearest part of it that exists: its mount must be writable
        while not os.path.lexists(place):
            place = os.path.dirname(place)
        return not os.statvfs(place).f_flag & os.ST_RDONLY
    except (TypeError, ValueError, OSError):
        return False


def _null_device():
    """The device number of the null device (os.devnull), found when this module loads, before any code under test
    runs; None where it is not a character device."""
    try:
        status = os.stat(os.devnull)
    except OSError:
        return None
    return status.st_rdev if stat.S_ISCHR(status.st_mode) else None


NULL_DEVICE = _null_device()


def null_device(path):
    """Whether `path` names the null device, which may be opened for writing, in an import or a call alike: what is
    written there goes nowhere (dill, which datasets imports, opens it for writing when it is imported, to learn the
    types of file objects).  Only a path counts that is os.devnull itself once every symbolic link in it is resolved,
    and only while that is the null device: a link named like it that points elsewhere, another device (/dev/zero), a
    file bound over it, a relative path (for "open", whose event does not say which folder descriptor os.open was
    given) and a file descriptor do not.  (In the search's process the standard output and error are the null device;
    in a confirming run and the user's run they are not, so writing to them must stay refused alike.)"""
    if NULL_DEVICE is None or isinstance(path, int):
        return False
    try:
        target = os.fsdecode(os.fspath(path))
        if not os.path.isabs(target) or os.path.realpath(target) != os.devnull:
            return False
        status = os.stat(target)
        return stat.S_ISCHR(status.st_mode) and status.st_rdev == NULL_DEVICE
    except (TypeError, ValueError, OSError):
        return False


def import_writes(event, args):
    """Whether this write is one an import may make: every path it names inside the private folders."""
    places = WRITE_PATHS.get(event)
    if not places or not PRIVATE:
        return False
    args = list(args)
    for path_at, folder_at in places:
        if path_at >= len(args):
            return False
        folder = args[folder_at] if folder_at is not None and folder_at < len(args) else None
        if not private_path(args[path_at], folder):
            return False
    return importing()


def import_maps(args):
    """Whether this memory map (mmap.__new__: file descriptor, length, access, offset) is one an import may make:
    anonymous memory, a file it only reads, or a file inside the private folders."""
    args = list(args)
    if len(args) < 3 or not isinstance(args[0], int):
        return False
    fileno, access = args[0], args[2]
    return (fileno == -1 or access in (MAP_READ, MAP_COPY) or private_path(fileno)) and importing()


def local_socket(event, args):
    """Whether an audit event is the making of an AF_UNIX socket (`socket.__new__` with that family): asyncio's event
    loop makes a connected pair of them, through socket.socketpair, to wake itself (see runtime.CoroutineRun).  Such a
    socket reaches nothing until it is bound, connected or sent through to an address (socket.bind, socket.connect,
    socket.sendto, socket.sendmsg), all still refused, like every socket of another family (AF_INET, AF_INET6)."""
    if event != "socket.__new__" or len(args) < 2:
        return False
    family = getattr(sys.modules.get("_socket"), "AF_UNIX", None)
    return family is not None and type(args[1]) is int and args[1] == family


def audit(event, args):
    if event == "open":
        path, mode, flags = (list(args) + [None, None, None])[:3]
        if (isinstance(mode, str) and any(c in mode for c in "wax+")) or (isinstance(flags, int) and flags & WRITE_FLAGS):
            if null_device(path):
                return
            if PRIVATE and private_path(path, absolute=True) and importing():
                return
            runtime.SANDBOX_BLOCKS.append(f"open for writing {path!r}"[:120])
            raise PermissionError("blocked by the checker's sandbox: writing files")
        return
    if local_socket(event, args):
        return
    if event in ENVIRONMENT_EVENTS and importing():
        return
    if event in WRITE_PATHS and import_writes(event, args):
        return
    if event == "mmap.__new__" and import_maps(args):
        return
    if event in BLOCKED_EVENTS or event.startswith(BLOCKED_PREFIXES) or (not NATIVE and event.startswith("ctypes.")):
        runtime.SANDBOX_BLOCKS.append(event)
        raise PermissionError(f"blocked by the checker's sandbox: {event}")


# -- turning inputs back into source ----------------------------------------------

def to_src(value, world=None):
    if value is OMIT:
        return None
    if isinstance(value, OneShot):
        return "iter([" + ", ".join(to_src(v, world) for v in value.items) + "])"
    if isinstance(value, Construct):
        parts = [to_src(a, world) for a in value.args] + [f"{k}={to_src(v, world)}" for k, v in value.kwargs.items() if v is not OMIT]
        return f"{value.qualname}({', '.join(parts)})"
    if isinstance(value, EnumPick):
        if world is not None:
            try:
                members = list(world.resolve(*world.place(value.module, value.qualname)))
                return f"{value.qualname}.{members[value.index % len(members)].name}"
            except Exception:
                pass
        return f"list({value.qualname})[{value.index}]"
    if isinstance(value, float):
        if math.isnan(value):
            return "float('nan')"
        if math.isinf(value):
            return "float('inf')" if value > 0 else "float('-inf')"
        return repr(value)
    if isinstance(value, list):
        return "[" + ", ".join(to_src(v, world) for v in value) + "]"
    if isinstance(value, tuple):
        inner = ", ".join(to_src(v, world) for v in value)
        return f"({inner},)" if len(value) == 1 else f"({inner})"
    if isinstance(value, frozenset):
        return "frozenset({" + ", ".join(sorted(to_src(v, world) for v in value)) + "})" if value else "frozenset()"
    if isinstance(value, set):
        return "{" + ", ".join(sorted(to_src(v, world) for v in value)) + "}" if value else "set()"
    if isinstance(value, collections.defaultdict):
        factory = getattr(value.default_factory, "__name__", "None")
        return f"collections.defaultdict({factory}, " + "{" + ", ".join(f"{to_src(k, world)}: {to_src(v, world)}" for k, v in value.items()) + "})"
    if isinstance(value, (collections.Counter, collections.OrderedDict)):
        return f"collections.{type(value).__name__}(" + "{" + ", ".join(f"{to_src(k, world)}: {to_src(v, world)}" for k, v in value.items()) + "})"
    if isinstance(value, collections.deque):
        return "collections.deque([" + ", ".join(to_src(v, world) for v in value) + "]" + (f", {value.maxlen}" if value.maxlen is not None else "") + ")"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{to_src(k, world)}: {to_src(v, world)}" for k, v in value.items()) + "}"
    if isinstance(value, types.SimpleNamespace):
        return "types.SimpleNamespace(" + ", ".join(f"{k}={to_src(v, world)}" for k, v in vars(value).items()) + ")"
    if isinstance(value, types.FunctionType) and value.__name__ == "<lambda>":
        return "(lambda *a, **k: None)" if value.__code__.co_flags & 0x04 else "(lambda x: x)"
    if isinstance(value, types.BuiltinFunctionType) or value in (str, bool):
        return getattr(value, "__name__", repr(value))
    if isinstance(value, pathlib.PurePath):
        # pathlib.Path('...') for a concrete path (its class is PosixPath, whose repr names no module on 3.13)
        return f"pathlib.{'Path' if isinstance(value, pathlib.Path) else type(value).__name__}({str(value)!r})"
    text = repr(value)
    module = type(value).__module__
    if module in ("decimal", "pathlib", "fractions", "uuid") and not text.startswith(module):
        return f"{module}.{text}"
    return text


def call_src(name, call_input, world=None, access=None):
    """The call as Python a reader would write.  access: "property" (read without a call),
    "setter" (assignment) or "deleter" (del), for a property's accessors; "await" for an async
    function, whose call is awaited."""
    parts = [to_src(a, world) for a in call_input["args"] if a is not OMIT]
    parts += [f"{k}={to_src(v, world)}" for k, v in call_input["kwargs"].items() if v is not OMIT]
    bits = name.split(".")
    awaited = "await " if access == "await" else ""
    if call_input.get("self") is not None:
        obj = to_src(call_input["self"], world)
        if access in ("setter", "deleter") and len(bits) >= 3:
            prop = bits[-2]
            if access == "setter":
                return f"obj = {obj}; obj.{prop} = {', '.join(parts)}"
            return f"obj = {obj}; del obj.{prop}"
        if access == "property":
            return f"{obj}.{bits[-1]}"
        return f"{awaited}{obj}.{bits[-1]}({', '.join(parts)})"
    return f"{awaited}{name}({', '.join(parts)})"


MISSING_TEXT = "<absent>"


def first_difference(a, b, path):
    """(path, old part, new part) where two forms first differ, descending through containers and
    objects of the same kind; None when they are equal."""
    if a == b:
        return None
    if isinstance(a, tuple) and isinstance(b, tuple) and a and b and isinstance(a[0], str) and a[0] == b[0]:
        head = a[0]
        if head in ("list", "tuple") and len(a) == len(b) == 2 and len(a[1]) == len(b[1]):
            for i, (x, y) in enumerate(zip(a[1], b[1])):
                if x != y:
                    return first_difference(x, y, path + (("i", i),))
        if head == "dict" and len(a) == len(b) == 2:
            da, db = dict(a[1]), dict(b[1])
            for key in list(da) + [k for k in db if k not in da]:
                if da.get(key) != db.get(key):
                    if key in da and key in db:
                        return first_difference(da[key], db[key], path + (("k", key),))
                    return path + (("k", key),), da.get(key), db.get(key)
        if head == "object" and len(a) == len(b) == 3 and a[1] == b[1]:
            da, db = dict(a[2]), dict(b[2])
            for key in sorted(set(da) | set(db)):
                if da.get(key) != db.get(key):
                    if key in da and key in db:
                        return first_difference(da[key], db[key], path + (("a", key),))
                    return path + (("a", key),), da.get(key), db.get(key)
    return path, a, b


def state_difference(old_state, new_state):
    """("self._c", old text, new text) for where the two states first differ after a call, or None."""
    try:
        a, b = module_effects(old_state, new_state)
        da, db = dict(a[1]), dict(b[1])
    except (TypeError, ValueError, IndexError):
        return None
    for key in list(da) + [k for k in db if k not in da]:
        if da.get(key) == db.get(key):
            continue
        root = key[1] if isinstance(key, tuple) and len(key) == 2 else str(key)
        found = first_difference(da.get(key), db.get(key), (root,))
        if found is None:
            continue
        path, x, y = found
        text = lambda form: MISSING_TEXT if form is None else runtime.shorten(runtime.pretty(form), 160)
        return runtime.path_text(path), text(x), text(y)
    return None


# -- comparing two outcomes ---------------------------------------------------------

EXCLUDED = ("unavailable", "invalid", "timeout", "resources")
LIMITED = "an earlier call ran into a resource limit"   # (see runtime.lacked)
CONTROL_LIMITED = "the old version, run again to see that it repeats itself, ran into a resource limit"


def ref_sites(form, path, out):
    """(where, what it is the same object as) for each shared object in a form."""
    if not isinstance(form, tuple) or not form or not isinstance(form[0], str):
        return out
    head = form[0]
    if head == "ref" and len(form) == 3:
        if form[2] != ("cycle",):
            out.append((path, form[1]))
        return out
    if head in ("list", "tuple") and len(form) == 2:
        for i, x in enumerate(form[1]):
            ref_sites(x, path + (("i", i),), out)
    elif head == "seq" and len(form) == 5:
        for i, x in enumerate(form[3]):
            ref_sites(x, path + (("i", i),), out)
    elif head == "dict" and len(form) == 2:
        for k, v in form[1]:
            ref_sites(v, path + (("k", k),), out)
    elif head == "mapping" and len(form) == 4:
        for k, v in form[2]:
            ref_sites(v, path + (("k", k),), out)
    elif head == "object" and len(form) == 3:
        for k, v in form[2]:
            ref_sites(v, path + (("a", k),), out)
    return out


def sites(part, form):
    if part in ("mutation", "module state") and isinstance(form, tuple) and form[:1] == ("dict",):
        out = []
        for key, value in form[1]:
            ref_sites(value, (key[1],), out)
        return out
    return ref_sites(form, ("result",), [])


def sharing(part, a, b):
    old, new = sites(part, a), sites(part, b)
    extra_new = [x for x in new if x not in old]
    extra_old = [x for x in old if x not in new]
    if extra_new:
        where, target = extra_new[0]
        return f"in the new version {path_text(where)} is the same object as {path_text(target)} (== holds)"
    if extra_old:
        where, target = extra_old[0]
        return f"in the old version {path_text(where)} is the same object as {path_text(target)}; the new version copies (== holds)"
    return "only which objects are shared differs (== holds)"


def _pairwise(a, b, special):
    """Walk two forms side by side; `special(a, b)` returns a replacement pair or None."""
    if not (isinstance(a, tuple) and isinstance(b, tuple) and a and b):
        return a, b
    replaced = special(a, b)
    if replaced is not None:
        return replaced
    if len(a) != len(b) or a[0] != b[0] and not (isinstance(a[0], tuple) and isinstance(b[0], tuple)):
        return a, b   # not of one kind (a tuple of forms, such as a list's items, has no kind of its own)
    pairs = [_pairwise(x, y, special) if isinstance(x, tuple) and isinstance(y, tuple) else (x, y) for x, y in zip(a, b)]
    return tuple(p[0] for p in pairs), tuple(p[1] for p in pairs)


def _relax(a, b):
    if a[0] == b[0] == "callable" and len(a) == len(b) == 4 and "class" not in (a[2], b[2]):
        pa, pb = _pairwise(a[3], b[3], _relax)
        return ("callable", "", "", pa), ("callable", "", "", pb)
    if a[0] == b[0] == "cm" and len(a) == len(b) == 5 and a[1] != b[1]:
        pa, pb = _pairwise((a[2], a[3]), (b[2], b[3]), _relax)
        return ("cm", "", pa[0], pa[1], ()), ("cm", "", pb[0], pb[1], ())
    return None


def relax(a, b):
    """The two forms without what a caller of a returned function or context manager cannot
    see: the function's name and kind (a lambda turned into a def, a function into
    operator.itemgetter, a moved function); for context managers of different classes,
    everything but what a with-statement does with them."""
    return _pairwise(a, b, _relax)


def _align(a, b):
    if a[0] == b[0] == "callable" and len(a) == len(b) == 4 and isinstance(a[3], tuple) and isinstance(b[3], tuple) \
            and len(a[3]) == len(b[3]) and a[3] and all(isinstance(x, tuple) and x for x in a[3] + b[3]):
        pa, pb = [], []
        for x, y in zip(a[3], b[3]):
            if x[0] in ("raise", "unavailable") or y[0] == "unavailable":
                pa.append(("skip",))
                pb.append(("skip",))
            else:
                x, y = _pairwise(x, y, _align)
                pa.append(x)
                pb.append(y)
        return a[:3] + (tuple(pa),), b[:3] + (tuple(pb),)
    return None


def align_probes(a, b):
    """Probe calls on which the old function raised (inputs it did not accept) set aside in both."""
    return _pairwise(a, b, _align)


def _erase_class(a, b):
    if a[0] == b[0] == "object" and len(a) == len(b) == 3 and a[1] != b[1]:
        pa, pb = _pairwise(a[2], b[2], _erase_class)
        return ("object", "", pa), ("object", "", pb)
    return None


def grade(part, a, b):
    """How much a difference in one part (the value, or the arguments' state) matters.

    minor:  floating-point rounding; private attributes that one version adds (a
            cache); a subtype that keeps the base type's behaviour (tuple -> NamedTuple).
    subtle: Python's == still holds but something else a caller can see differs:
            which objects are shared, the order of dict items, the type (int -> float,
            set -> frozenset), the sign of a zero, or an existing private attribute.
            Reported, with a caveat, when nothing stronger is found.
    strong: anything else, including mappings whose missing keys now behave
            differently (Counter -> dict) and lists in another order.
    """
    if close(a, b):
        return "minor", f"{part}: floating-point rounding"
    ra, rb = relax(a, b)
    if (ra, rb) != (a, b) and close(ra, rb):
        return "minor", f"{part}: a returned function or context manager differs only in name or class (it behaves the same when called or used)"
    pa, pb = align_probes(ra, rb)
    if (pa, pb) != (ra, rb) and close(pa, pb):
        return "minor", f"{part}: a returned function accepts inputs the old one rejected, or raises another error on them"
    a, b = pa, pb
    a1, b1 = deref(a), deref(b)
    if close(a1, b1):
        return "subtle", f"{part}: {sharing(part, a, b)}"
    a2, b2 = unordered(a1), unordered(b1)
    if close(a2, b2):
        return "subtle", f"{part}: only the order of dict items differs (== holds)"
    hidden = private_names(a2) ^ private_names(b2)
    a3, b3 = strip_private(a2, hidden), strip_private(b2, hidden)
    if hidden and close(a3, b3):
        return "minor", f"{part}: private attributes added or removed ({', '.join(sorted(hidden)[:3])})"
    a4, b4 = strip_private(a3, ALL_PRIVATE), strip_private(b3, ALL_PRIVATE)
    if close(a4, b4):
        names = sorted(private_names(a3) | private_names(b3))[:3]
        return "subtle", f"{part}: only private attributes differ ({', '.join(names)})"
    if close(a4, widen(b4)) or close(unordered(a4), unordered(widen(b4))):
        change = type_change(a4, b4)
        return "minor", f"{part}: a compatible subtype" + (f" ({change[0]} -> {change[1]})" if change else "")
    if py_equal(a4, b4):
        change = type_change(a4, b4)
        if change and "-0.0" in change:
            return "subtle", f"{part}: only the sign of a zero differs ({change[0]} -> {change[1]}) (== holds)"
        return "subtle", f"{part}: only the type differs" + (f" ({change[0]} -> {change[1]})" if change else "") + " (== holds)"
    if py_equal(a4, b4, missing=False):
        change = missing_change(a4, b4)
        text = f"{part}: missing keys behave differently" + (f" ({change[0]} -> {change[1]})" if change else "")
        if change and change[0] in ("dict", "OrderedDict") and change[1] == "Counter":
            # Looking up an absent key raised KeyError and now gives 0 without changing the
            # mapping: the new version answers what the old refused (like "old raised, new returns").
            return "subtle", text + " (== holds)"
        return "strong", text
    ea, eb = _pairwise(a4, b4, _erase_class)
    if (ea, eb) != (a4, b4) and (close(ea, eb) or py_equal(ea, eb)):
        change = type_change(a4, b4)
        return "subtle", f"{part}: an instance of another class with the same attributes" + (f" ({change[0]} -> {change[1]})" if change else "")
    if same_items(a1, b1):
        return "strong", f"{part}: same items, different order"
    return "strong", part


def raised_while_reading(form):
    """The exception type an iterator result raised while it was read, or None."""
    if isinstance(form, tuple) and len(form) == 2 and form[0] == "iterator" and form[1] and isinstance(form[1][-1], tuple) \
            and form[1][-1][:1] == ("raised",):
        return form[1][-1][1]
    return None


HANG = "the new version did not finish within the time limit, on an input the old version handled quickly"


def ran_past_limit(old, new):
    """Whether the new version ran past the call's time limit (not while the sandbox
    refused it something it might have waited on) on an input the old version handled in a tenth of that
    time or less.  The confirmation runs allow ten times as long (10 s), so only a version that hangs, or
    that is a hundred times slower, is reported."""
    return (new.kind == "timeout" and new.limit and not new.blocked and not old.blocked
            and (old.kind == "return" or (old.kind == "raise" and deliberate(old)))
            and old.elapsed is not None and old.elapsed * 10 <= new.limit)


def hang_reason(runs):
    """Why a hang the search saw did not confirm, from the fresh copies' runs (see Search.settle)."""
    limit = next((new.limit for _, new, _, _ in runs if new.limit), None)
    hung = [(old, new) for old, new, _, _ in runs if new.kind == "timeout"]
    if not hung:
        return "the new version ran past the time limit in the search, but on none of the fresh copies"
    if len(hung) < len(runs):
        return ("the new version ran past the time limit in the search, but not every time on fresh copies (it may "
                "depend on the machine's load or on chance)")
    for old, new in hung:   # it hung every time: what the old version did there
        if old.kind == "timeout":
            return "the new version ran past the time limit on every fresh copy, but there the old version did too"
        if old.kind == "resources":
            return ("the new version ran past the time limit on every fresh copy, but there the old version ran into a "
                    "resource limit")
        if old.blocked or new.blocked:
            return "the new version ran past the time limit on every fresh copy, but the sandbox refused one of them something"
        if old.kind == "raise" and not deliberate(old):
            return f"the new version ran past the time limit on every fresh copy, but there the old version raised {old.error}"
        if old.elapsed is not None and limit and old.elapsed * 10 > limit:
            slowest = max(o.elapsed for o, _ in hung if o.elapsed is not None)
            return (f"the new version ran past the time limit on every fresh copy, but there the old version also took "
                    f"{slowest:.2f}s, more than a tenth of the limit")
    return "the new version ran past the time limit on every fresh copy, but the runs did not agree"


ORDER_ONLY = ("same items, different order", "only the order of dict items differs")


def differs_only_in_order(seen, shifted):
    """Whether two outcomes of one version differ only in the order of items: both returned, printed the same, and
    their results and what they left behind are equal or hold the same items in another order (a list, a dict)."""
    if seen.kind != "return" or shifted.kind != "return" or seen.slow_read or shifted.slow_read:
        return False
    if seen.after != shifted.after or output_grade(seen, shifted) or garbage_grade(seen, shifted):
        return False
    grades = []
    if seen.value != shifted.value:
        grades.append(grade("value", seen.value, shifted.value))
    state_seen, state_shifted = module_effects(seen.state, shifted.state)
    if state_seen != state_shifted:
        grades.append(grade(state_part(state_seen, state_shifted), state_seen, state_shifted))
    return bool(grades) and all(any(text in str(kind) for text in ORDER_ONLY) for _, kind in grades)


def changed_with_depth(seen, shifted):
    """Whether an outcome changed when its call had less recursion headroom (see Search.depth_dependent): by
    the comparison two versions get (compare), so that only what that comparison holds the versions to
    counts (what the call changed in the module, not data that differs from one load of it to the next; an
    error's class, not its message), and by what a consequence probe saw afterwards."""
    return compare_outcomes(seen, shifted)[0] != "same" or seen.after != shifted.after


def timed_out(record):
    """Whether either version's call in a search record ran past the time limit (or into a resource limit) just
    now: not an input already known to hang, which was not run again (see Search.run_one)."""
    return not record.get("known") and bool({"timeout", "resources"} & {record["old"].kind, record["new"].kind})


def input_key(call_input):
    """A key for one call input that does not depend on the order its keyword arguments, or the parts
    of the input itself, were put together in."""
    kwargs = call_input.get("kwargs") or {}
    return (repr(list(call_input.get("args") or [])), tuple(sorted((k, repr(v)) for k, v in kwargs.items())),
            repr(call_input.get("self")))


SLOW_ONE_SIDE = "a getter ran out of time in one version only"
# An object built from what the old version reads holds only those attributes, and is a types.SimpleNamespace;
# real objects may have the attribute a version looked for, and a class that defines the operation a version used
# (see runtime.StandIn).
STAND_IN_MISS = "the new version looked for an attribute that the object built from the old version's usage lacks"
STAND_IN_PROTOCOL = ("a version used the object built from the old version's usage in a way only a real object's class "
                     "defines (len(), str(), ==, iteration, isinstance, an operator)")
STAND_IN_KINDS = (STAND_IN_MISS, STAND_IN_PROTOCOL)


def new_misses(old, new):
    """The attributes the new version looked for on an input's stand-in object and did not find, where the
    old version did not look for them in vain (see runtime.StandIn)."""
    return [name for name in getattr(new, "missed", ()) if name not in getattr(old, "missed", ())]


def stand_in_doubt(old, new, tier):
    """Why an input compared as `tier` says nothing about real objects, for what its objects built from usage
    (runtime.StandIn) lack, or None.  A version's outcome is an error of such an object's doing (an attribute it
    lacks that the code did not handle itself, an operation it refused as a types.SimpleNamespace does: see
    runtime.stand_in_error): that outcome is the object's, whatever the other version did.  Or one version used an
    operation only a real object's class defines (len(), str(), ==, isinstance) and the other did not: a
    difference may come from what the object answered, which a real one may answer otherwise, and so may an
    agreement on an input the old version did not return on (both versions failing, each its own way); an
    agreement on one it returned on is kept.  An attribute the new version looked for in vain and handled itself
    (getattr with a default, hasattr) leaves the input compared, and a difference on it carries a caveat (see
    soft_misses)."""
    for outcome in (new, old):
        found = getattr(outcome, "stand_in", None)
        if found:
            return STAND_IN_MISS if found[0] == "attribute" else STAND_IN_PROTOCOL
    if set(getattr(old, "uses", ())) != set(getattr(new, "uses", ())) and (tier != "same" or old.kind != "return"):
        return STAND_IN_PROTOCOL
    return None


def soft_misses(old, new):
    """The attributes the new version looked for in vain on an object built from usage, and handled itself (getattr
    with a default, hasattr, an except clause), in a difference compare let stand: real objects may have them."""
    return new_misses(old, new)


def stand_in_names(old, new):
    """(attributes, operations) for an input set aside for what its objects built from usage lack: what the errors of
    their doing name, the attributes the new version looked for in vain that the old one did not, and the operations
    one version used and the other did not."""
    attributes, operations = [], []
    for outcome in (new, old):
        found = getattr(outcome, "stand_in", None)
        if found:
            (attributes if found[0] == "attribute" else operations).append(found[1])
    attributes += new_misses(old, new)
    operations += sorted(set(getattr(old, "uses", ())) ^ set(getattr(new, "uses", ())))
    return list(dict.fromkeys(attributes)), list(dict.fromkeys(operations))


def carry(outcome, priors):
    """What earlier calls in the same copy (an earlier input, the first of two calls) did with the stand-ins counts
    for the call that follows them: its state may come from there."""
    for prior in priors:
        outcome.missed = tuple(dict.fromkeys(tuple(prior.missed) + tuple(outcome.missed)))
        outcome.uses = tuple(dict.fromkeys(tuple(prior.uses) + tuple(outcome.uses)))
        if outcome.stand_in is None:
            outcome.stand_in = prior.stand_in


def stand_in_reason(excluded, missed, refused):
    """Why no input could be compared, when every one was set aside for what its objects built from usage lack."""
    parts = []
    if missed and excluded.get(STAND_IN_MISS):
        parts.append(f"the new version looked for {missed_text(missed)} on the objects built from what the old version "
                     f"reads, which hold only those attributes (real objects may have it)")
    if refused and excluded.get(STAND_IN_PROTOCOL):
        names = sorted(refused, key=lambda name: (-refused[name], name))[:3]
        parts.append(f"a version used those objects in ways only a real object's class defines ({', '.join(names)}), "
                     f"which they meet as a types.SimpleNamespace would")
    total = sum(excluded.get(kind, 0) for kind in STAND_IN_KINDS)
    return f"no input could be compared: {'; '.join(parts) or STAND_IN_MISS} ({total} inputs set aside)"


def missed_text(missed):
    """'the attribute area' or 'the attributes area, size' for the attributes the new version looked for in vain."""
    names = sorted(missed, key=lambda name: (-missed[name], name))[:3]
    return ("the attribute " if len(names) == 1 else "the attributes ") + ", ".join(names)


def compare(old, new):
    """(tier, class).  Tiers: same, strong, subtle, weak, minor, excluded.  An input whose outcomes may rest on what
    an object built from usage lacks is set aside (see stand_in_doubt)."""
    tier, kind = compare_outcomes(old, new)
    if tier != "excluded":
        doubt = stand_in_doubt(old, new, tier)
        if doubt:
            return "excluded", doubt
    return tier, kind


def compare_outcomes(old, new):
    """(tier, class) of two outcomes, on what they show alone (see compare)."""
    if ran_past_limit(old, new):
        return "strong", HANG
    if old.kind in EXCLUDED or new.kind in EXCLUDED:
        return "excluded", f"{old.kind}/{new.kind}"
    if old.blocked or new.blocked:
        return "excluded", "sandbox"
    if old.kind == "return" and new.kind == "return":
        old_value, new_value, old_state, new_state = old.value, new.value, old.state, new.state
        if old.slow_read or new.slow_read:
            # What either could not read in time is no difference: a getter that ran out of time (where it was),
            # or the reading of all a call left behind (then that whole state, though the result still counts).
            old_value, new_value = mask_slow(old_value, new_value)
            old_state, new_state = mask_slow(old_state, new_state)
        grades = []
        if old_value != new_value:
            grades.append(grade("value", old_value, new_value))
        state_old, state_new = module_effects(old_state, new_state)
        if state_old != state_new:
            grades.append(grade(state_part(state_old, state_new), state_old, state_new))
        printed = output_grade(old, new)
        if printed:
            grades.append(printed)
        if not grades:
            return garbage_grade(old, new) or ("same", None)
        if old.slow_read != new.slow_read:
            # A getter ran out of time in one version's reading and not in the other's.  While the result was read:
            # the one that finished may have changed what was read after it (a cache it filled) or printed
            # something, which the other did not.  Only while what a call left behind was read (before the call or
            # after it): a difference in the result still counts, and only that (what was printed, and the rest of
            # what was read, may be the reading's).  After the call, each result was read in full before; before
            # it, the getter was cut short where no caller would leave it, which the report says (cut_short).
            if ("value" in old.slow_read) != ("value" in new.slow_read) or old_value == new_value:
                return "excluded", SLOW_ONE_SIDE
            return grades[0]   # the result's
        for level in ("strong", "subtle", "minor"):
            for g in grades:
                if g[0] == level:
                    return g
    if old.kind == "return" and new.kind == "raise":
        if raised_while_reading(old.value) == new.error:
            # The old version's result raised while it was read: a promise only if it raised on purpose
            # (a raise statement of the code under test, or a class that says so), not if it crashed.
            if old.read_raised_by != "raise statement" and not deliberate_class(new.error, new.mro):
                return "weak", "the same error, at the call instead of while the result is read"
            return "strong", "new raises at the call (the old version raised only while its result was read)"
        return "strong", "new raises"
    if old.kind == "raise" and new.kind == "return":
        if raised_while_reading(new.value) == old.error and deliberate(old):
            return "strong", "the error is deferred: the old version raised at the call, the new one only while its result is read"
        if deliberate(old):
            return "strong", f"new accepts an input the old version rejected with {exception_name(old.error)}"
        return "weak", "old raised, new returns"
    if old.error == new.error:
        if old.exit_status != new.exit_status:
            return "strong", f"exit status differs: {old.exit_status} -> {new.exit_status}"
        lost = [c for c in (old.mro or ())[1:] if c not in (new.mro or ())]
        if lost and deliberate(old):
            # A built-in or a library's class is the same class in both versions; a class of the code under
            # test is known by its own name, and an alias the new version keeps (AppError = BaseError) still
            # catches it, so losing one of those is reported with a caveat.
            known = [c for c in lost if c not in (old.own_classes or ())]
            return ("strong" if known else "subtle"), (
                f"{exception_name(old.error)} is no longer a {exception_name((known or lost)[0])} "
                f"(except {exception_name((known or lost)[0])} {'no longer catches it' if known else 'may no longer catch it'})")
        code_differs = None
        if old.exit_code != new.exit_code:
            code_differs = ("subtle", f"the exit status is the same ({old.exit_status}), but SystemExit.code differs: "
                                      f"{old.exit_code} -> {new.exit_code}")
        printed = output_grade(old, new)
        if printed:
            if deliberate(old):
                return printed if printed[0] == "strong" or code_differs is None else code_differs
            # Both versions crashed the same way on an input the code did not expect (an
            # AttributeError on a missing setting, say); what each printed on the way is not
            # something the old version promised.
            return "weak", f"{printed[1]} before the same {exception_name(old.error)} in both versions"
        if code_differs:
            return code_differs
        collected = garbage_grade(old, new)
        if collected and not deliberate(old):
            return "weak", f"{collected[1]}, with the same {exception_name(old.error)} in both versions"
        return collected or ("same", None)
    if old.error in (new.mro or ()):
        if old.exit_status is not None and new.exit_status is not None and old.exit_status != new.exit_status:
            return "strong", f"exit status differs: {old.exit_status} -> {new.exit_status}"
        return "minor", f"new raises a subclass of the old exception ({exception_name(old.error)} -> {exception_name(new.error)})"
    if deliberate(old):
        return "strong", (f"different exception: {exception_name(old.error)} -> {exception_name(new.error)} "
                          f"(except {exception_name(old.error)} no longer catches it)")
    return "weak", "different exception"


def _module_rows(state):
    if not (isinstance(state, tuple) and state[:1] == ("dict",)):
        return None
    for key, form in state[1]:
        if key == ("str", "module") and isinstance(form, tuple) and form[:1] == ("module-data",):
            return {row[0]: row for row in form[1]}
    return None


def _changed(row):
    name, before, after = row
    return before is None or after == ("deleted",) or deref(after) != deref(before)


def module_effects(a, b):
    """The two states with the module's data reduced to what the calls changed: a name either
    version's call changed (or added, or deleted), as it is afterwards.  Data the two versions
    simply define differently (a constant one of them dropped) is not something a call did."""
    rows_a, rows_b = _module_rows(a), _module_rows(b)
    if rows_a is None or rows_b is None:
        return a, b
    names = {n for n, row in rows_a.items() if _changed(row)} | {n for n, row in rows_b.items() if _changed(row)}

    def reduce(state, rows):
        kept = tuple((n, rows[n][2]) for n in sorted(names) if n in rows)
        return ("dict", tuple((key, ("object", "<module>", kept)) if key == ("str", "module") else (key, form) for key, form in state[1]))
    return reduce(a, rows_a), reduce(b, rows_b)


def state_part(a, b):
    """'module state' when only the module's data differs after the call, else 'mutation'."""
    try:
        da, db = dict(a[1]), dict(b[1])
    except (TypeError, ValueError, IndexError):
        return "mutation"
    keys = [k for k in set(da) | set(db) if da.get(k) != db.get(k)]
    return "module state" if keys and all(k == ("str", "module") for k in keys) else "mutation"


def output_grade(old, new):
    """What the call printed: a different stdout is strong; a different stderr (warnings, log
    messages) is subtle.  All of each stream counts: past the part an outcome keeps as text, by its
    length and digest (see runtime.set_output)."""
    (out_old, err_old), (out_new, err_new) = old.output or ("", ""), new.output or ("", "")
    (whole_out_old, whole_err_old) = getattr(old, "whole", None) or (None, None)
    (whole_out_new, whole_err_new) = getattr(new, "whole", None) or (None, None)
    if out_old != out_new or whole_out_old != whole_out_new:
        return "strong", "printed output differs"
    if err_old != err_new or whole_err_old != whole_err_new:
        return "subtle", "error output differs (warnings or log messages on stderr)"
    return None


GARBAGE_PRINTED = "output printed while garbage was collected differs"
GARBAGE_STDERR = "error output written while garbage was collected differs (warnings or log messages on stderr)"


def garbage_grade(old, new):
    """What a run (an async run, or a plain call) printed while the garbage collector ran (see runtime._Garbage),
    compared only when nothing else differs: the lines of the whole run, in any order, since a collection comes wherever allocations
    take it.  Subtle at most, on either stream (engine.grade gives it a caveat): when a collection runs, and so
    whether a program prints these lines before it exits, depends on how much each version allocates."""
    (out_old, err_old), (out_new, err_new) = old.garbage or ((), ()), new.garbage or ((), ())
    if out_old != out_new:
        return "subtle", GARBAGE_PRINTED
    if err_old != err_new:
        return "subtle", GARBAGE_STDERR
    return None


CAUGHT = ("builtins.ValueError", "builtins.OSError", "builtins.SystemExit")


def deliberate_class(name, mro=()):
    """Whether an exception class, alone, marks a deliberate rejection: a ValueError (how int(), float()
    and parsers reject a bad value), an OS error, an exit through sys.exit, or a class a library or the
    code defines."""
    return any(c in CAUGHT for c in (mro or (name,))) or not str(name).startswith("builtins.")


def deliberate(outcome):
    """An exception that is part of what the old version promised: one the code under test raises
    with a raise statement, or one whose class says so (deliberate_class).  A ZeroDivisionError,
    IndexError, KeyError, TypeError, AttributeError or RecursionError coming out of an operation is
    usually a crash on an input the code did not expect, and a new version that handles that input is
    not contradicting a claim."""
    if outcome.raised_by == "raise statement":
        return True
    return deliberate_class(outcome.error, outcome.mro)


# -- consequence probes ----------------------------------------------------------------

MISSING = object()
PROBE_RUNS = [0]     # consequence probes run in this process (the search caps them; see Search.MAX_PROBES)


def operation(value, root=False):
    """A change a caller could make to a result of this type (or, at the top, hash it)."""
    if isinstance(value, list):
        return "append"
    if isinstance(value, dict):
        return "setitem"
    if isinstance(value, set):
        return "add"
    if isinstance(value, bytearray):
        return "append-byte"
    if root and isinstance(value, (frozenset, tuple)):
        return "hash"
    return None


def operation_text(path, op):
    where = path_text(("result",) + tuple(path))
    return {"append": f"{where}.append(<probe>)", "setitem": f"{where}[<probe>] = <probe>", "add": f"{where}.add(<probe>)",
            "append-byte": f"{where}.append(0)", "hash": f"hash({where})"}.get(op, f"{op} {where}")


def probe_targets(value, limit=12):
    """(path, operation) for the objects in a result a caller could change, outermost first."""
    out, queue, seen = [], [((), value, 0)], set()
    while queue and len(out) < limit:
        path, obj, depth = queue.pop(0)
        if id(obj) in seen:
            continue
        seen.add(id(obj))
        op = operation(obj, root=not path)
        if op:
            out.append((path, op))
        if depth >= 3:
            continue
        if isinstance(obj, (list, tuple)):
            queue.extend((path + (("i", i),), x, depth + 1) for i, x in enumerate(list(obj)[:20]))
        elif isinstance(obj, dict):
            for k, v in list(obj.items())[:20]:
                try:
                    queue.append((path + (("k", canon(k)),), v, depth + 1))
                except Exception:
                    pass
    return out


def resolve(value, path):
    for step in path:
        try:
            if step[0] == "i":
                value = value[step[1]]
            elif step[0] == "k":
                value = next(v for k, v in value.items() if canon(k) == step[1])
            else:
                return MISSING
        except Exception:
            return MISSING
    return value


def apply_operation(world, value, op, seconds):
    """Apply a probe operation in one version; the exception type it raised, or None."""
    def run():
        with runtime.timeout(seconds):
            if op == "append":
                value.append(PROBE)
            elif op == "setitem":
                value[PROBE] = PROBE
            elif op == "add":
                value.add(PROBE)
            elif op == "append-byte":
                value.append(0)
            elif op == "hash":
                hash(value)
    try:
        world.enter(runtime.at_call_depth, run)
        return None
    except (StubTouched, runtime.CallTimeout):
        return "unavailable"
    except Exception as error:
        return type_name(error)


def instance_operation(instance):
    """A change a caller could make to an instance between two method calls: append a copy of
    an item to a list attribute, add one to a number, extend a string (public attributes only)."""
    try:
        state = dict(vars(instance))
    except TypeError:
        return None
    for name in sorted(state):
        value = state[name]
        if name.startswith("_") or isinstance(value, bool) or hasattr(type(instance), name):
            continue   # private, a flag, or shadowing something the class defines (a cached property)
        if isinstance(value, list) and value:
            return ("append a copy of an item to", name)
        if isinstance(value, (int, float)):
            return ("add 1 to", name)
        if isinstance(value, str):
            return ("extend", name)
    return None


def apply_instance_operation(world, instance, op, seconds):
    kind, name = op

    def run():
        with runtime.timeout(seconds):
            value = getattr(instance, name)
            if kind.startswith("append"):
                value.append(copy.copy(value[0]))
            elif kind == "add 1 to":
                setattr(instance, name, value + 1)
            else:
                setattr(instance, name, value + "x")
    try:
        world.enter(runtime.at_call_depth, run)
        return None
    except (StubTouched, runtime.CallTimeout):
        return "unavailable"
    except Exception as error:
        return type_name(error)


def instance_text(op):
    return f"{op[0]} self.{op[1]}"


def instance_code(op, obj="obj"):
    kind, name = op
    if kind.startswith("append"):
        return f"{obj}.{name}.append(copy.copy({obj}.{name}[0]))"
    if kind == "add 1 to":
        return f"{obj}.{name} += 1"
    return f"{obj}.{name} += 'x'"


def repeat_call_src(name, call_input, world, between, awaited=False):
    """The two calls and the change between them, as one line a reader can run (awaited: the calls of an async
    function, each awaited)."""
    op, instance_op, new_instance = tuple(between or ()) + (None, None, False)[len(between or ()):]
    parts = [to_src(a, world) for a in call_input["args"] if a is not OMIT]
    parts += [f"{k}={to_src(v, world)}" for k, v in call_input["kwargs"].items() if v is not OMIT]
    steps = []
    second = None
    prefix = "await " if awaited else ""
    if call_input.get("self") is not None:
        built = to_src(call_input['self'], world)
        steps.append(f"obj = {built}")
        call = f"{prefix}obj.{name.split('.')[-1]}({', '.join(parts)})"
        if new_instance:
            second = f"{prefix}{built}.{name.split('.')[-1]}({', '.join(parts)})"
    else:
        call = f"{prefix}{name}({', '.join(parts)})"
    steps.append(f"result = {call}" if op else call)
    if op:
        steps.append(operation_text((), op))
    if instance_op:
        steps.append(instance_code(instance_op))
    steps.append(second or call)
    return "; ".join(steps) + "  # the second call differs"


def after(world, outcome, seconds):
    """(value, state) forms of a call's objects again, after a probe changed them."""
    args, kwargs, instance, result = outcome.keep[:4]

    def run():
        with runtime.timeout(seconds):
            return canon_call(result, args, kwargs, instance)
    try:
        return world.enter(runtime.at_call_depth, run)
    except (StubTouched, runtime.CallTimeout):
        return None
    except Exception:
        return None


def probes(form):
    if form == ("probe",):
        return 1
    if isinstance(form, tuple):
        return sum(probes(x) for x in form if isinstance(x, tuple))
    return 0


def consequence(fresh, targets, make, seconds):
    """For a difference == cannot see (shared objects, a read-only type), change the
    result the way a caller could (append to a list, set a key, add to a set, hash
    it) in fresh copies of both versions, and see whether the versions then differ.
    Only a difference the new version introduces counts: if the old version shared
    an object that the new one copies, or refused a change the new one allows, the
    new version is the more forgiving one and the difference stays subtle."""
    PROBE_RUNS[0] += 1
    old_world, new_world = fresh("old"), fresh("new")
    old = call(old_world, targets["old"], make(old_world), seconds)
    new = call(new_world, targets["new"], make(new_world), seconds)
    try:
        if old.kind != "return" or new.kind != "return" or old.keep is None or new.keep is None:
            return None
        steps = []
        for path, op in probe_targets(old.keep[3]):
            target_old, target_new = resolve(old.keep[3], path), resolve(new.keep[3], path)
            if target_old is MISSING or target_new is MISSING:
                continue
            steps.append((path, op))
            error_old = apply_operation(old_world, target_old, op, seconds)
            error_new = apply_operation(new_world, target_new, op, seconds)
            text = operation_text(path, op)
            if "unavailable" in (error_old, error_new):
                return None
            if error_old != error_new:
                if error_new and not error_old:
                    found = after(old_world, old, seconds)
                    return {"class": f"value: {text} raises {exception_name(error_new)} in the new version", "steps": steps,
                            "old_after": found, "old_after_text": "no error", "new_after_text": f"raises {exception_name(error_new)}"}
                return None
            if op == "hash":
                continue
            forms_old, forms_new = after(old_world, old, seconds), after(new_world, new, seconds)
            if forms_old is None or forms_new is None:
                return None
            (value_old, state_old), (value_new, state_new) = forms_old, forms_new
            if py_equal(value_old, value_new) and py_equal(state_old, state_new):
                continue
            if probes(value_new) + probes(state_new) <= probes(value_old) + probes(state_old):
                return None
            part = "value" if not py_equal(value_old, value_new) else "mutation"
            changed = "the result" if part == "value" else "an argument or the instance"
            return {"class": f"{part}: after {text}, {changed} differs (the new version shares an object the old one did not)",
                    "steps": steps, "old_after": forms_old,
                    "old_after_text": runtime.shorten(value_old if part == "value" else state_old, 300),
                    "new_after_text": runtime.shorten(value_new if part == "value" else state_new, 300)}
        return None
    finally:
        old.keep = new.keep = None


def replay(world, target, make, steps, seconds):
    """The old version again, with the same probe steps: its forms afterwards (for the control)."""
    outcome = call(world, target, make(world), seconds)
    try:
        if outcome.kind != "return" or outcome.keep is None:
            return None
        for path, op in steps:
            value = resolve(outcome.keep[3], path)
            if value is MISSING:
                return None
            if apply_operation(world, value, op, seconds) is not None and op != "hash":
                return None
        return after(world, outcome, seconds)
    finally:
        outcome.keep = None


def run_twice(world, target, make, seconds, op, instance_op=None, new_instance=False):
    """Call, change the first result with `op` (when given), call again; both outcomes.  A method
    is called again on the same instance, changed in between with `instance_op` (when given), or
    with new_instance on an instance built afresh (state kept on the class shows through)."""
    first = call(world, target, make(world), seconds)
    reuse = None
    if first.kind == "return" and first.keep is not None:
        if op:
            apply_operation(world, first.keep[3], op, seconds)
        if first.keep[2] is not None and not new_instance:
            reuse = (first.keep[2], first.keep[4])
            if instance_op:
                apply_instance_operation(world, first.keep[2], instance_op, seconds)
    second = call(world, target, make(world), seconds, reuse=reuse)
    return first, second


# -- rounding: a difference no larger than the old version's own sensitivity to its inputs --

def float_pairs(a, b, out=None):
    """(old, new) for the float leaves where two forms differ, or None if they differ anywhere else."""
    out = [] if out is None else out
    if a == b:
        return out
    if not (isinstance(a, tuple) and isinstance(b, tuple) and a and b):
        return None
    if len(a) == len(b) == 2 and a[0] == b[0] == "float":
        out.append((runtime._number(a), runtime._number(b)))
        return out
    if len(a) != len(b) or (isinstance(a[0], str) and a[0] != b[0]):
        return None
    for x, y in zip(a, b):
        if isinstance(x, tuple) and isinstance(y, tuple):
            if float_pairs(x, y, out) is None:
                return None
        elif x != y:
            return None
    return out


def float_distance(pairs):
    worst = 0.0
    for x, y in pairs:
        if x != x or y != y or math.isinf(x) or math.isinf(y):
            if not (x == y or (x != x and y != y)):
                return math.inf
            continue
        worst = max(worst, abs(x - y) / max(1.0, abs(x), abs(y)))
    return worst


def nudge(value, direction, steps=4):
    """The input with every finite non-zero float moved `steps` floating-point steps toward `direction`."""
    if isinstance(value, float) and math.isfinite(value) and value != 0.0:
        for _ in range(steps):
            value = math.nextafter(value, direction)
        return value
    if type(value) is list:
        return [nudge(v, direction, steps) for v in value]
    if type(value) is tuple:
        return tuple(nudge(v, direction, steps) for v in value)
    if type(value) is dict:
        return {k: nudge(v, direction, steps) for k, v in value.items()}
    if isinstance(value, OneShot):
        return OneShot([nudge(v, direction, steps) for v in value.items])
    if isinstance(value, Construct):
        return Construct(value.module, value.qualname, tuple(nudge(a, direction, steps) for a in value.args),
                         {k: nudge(v, direction, steps) for k, v in value.kwargs.items()})
    return value


def within_rounding(world, target, inputs, old, new, seconds):
    """Whether a difference in floats only is no larger than what the old version itself does when
    every float input moves a few steps up, and also a few steps down: then it is rounding
    amplified by an ill-conditioned computation (sin of a huge angle), not a change of behaviour.
    A threshold the input sits on moves the old result in one direction only, so it still counts."""
    if not isinstance(inputs, dict):
        return False
    pairs = float_pairs(("pair", old.value, old.state), ("pair", new.value, new.state))
    if not pairs:
        return False
    moved = nudge(inputs, math.inf)
    if moved == inputs:
        return False
    d_new = float_distance(pairs)
    if not math.isfinite(d_new):
        return False
    spreads = []
    for direction in (math.inf, -math.inf):
        again = call(world, target, nudge(inputs, direction), seconds)
        try:
            if again.kind != "return":
                return False
            shifted = float_pairs(("pair", old.value, old.state), ("pair", again.value, again.state))
            if shifted is None:
                return False
            spreads.append(float_distance(shifted))
        finally:
            again.keep = None
    return min(spreads) > 0 and d_new <= 4 * min(spreads)


def judge(old_world, new_world, control_world, targets, inputs, seconds, fresh=None, repeat=False, new_instance=False,
          before=None, sync=None):
    """Run both versions on one input and grade the difference (see _judge).  For an async function, the calls a
    copy makes one after the other (an earlier call and the call after it, or the two calls of `repeat`) run as one
    program runs them (see _judge_chains)."""
    arguments = (old_world, new_world, control_world, targets, inputs, seconds)
    options = {"fresh": fresh, "repeat": repeat, "new_instance": new_instance, "before": before, "sync": sync}
    if targets["old"].get("coroutine") and (repeat or before is not None):
        return _judge_chains(*arguments, **options)
    return _judge(*arguments, **options)


def chain_steps(world, make, make_before, repeat, new_instance, seconds, between, decide):
    """The calls of one judge run in one copy of an async function, as runtime.call_chain asks for them: an earlier
    call (make_before), then the call, or with repeat the call twice, the first result (and the instance) changed in
    between as _judge changes them.  `between` holds that change: worked out from this copy's first call when decide
    is set (the old copy's), else made as the old copy made it.  It stops after an earlier or first call that did not
    finish (the time limit interrupted it, it met a stand-in): what follows there is no evidence (see _judge)."""
    if make_before is not None:
        earlier = yield make_before(world), None, False
        if earlier.kind not in ("return", "raise"):
            return
    if not repeat:
        yield make(world), None, True
        return
    first = yield make(world), None, False
    if first.kind not in ("return", "raise"):
        return
    reuse = None
    if first.kind == "return" and first.keep is not None:
        if decide:
            between["op"] = operation(first.keep[3])
        if between["op"]:
            apply_operation(world, first.keep[3], between["op"], seconds)
        if first.keep[2] is not None and not new_instance:
            reuse = (first.keep[2], first.keep[4])
            if decide:
                between["instance_op"] = instance_operation(first.keep[2])
                if between["instance_op"] and apply_instance_operation(world, first.keep[2], between["instance_op"],
                                                                       seconds) is not None:
                    between["instance_op"] = None
            elif between["instance_op"]:
                apply_instance_operation(world, first.keep[2], between["instance_op"], seconds)
    yield make(world), reuse, True


def _judge_chains(old_world, new_world, control_world, targets, inputs, seconds, fresh=None, repeat=False,
                  new_instance=False, before=None, sync=None):
    """_judge for the calls an async function makes one after the other in a copy (an earlier call, or the two calls of
    repeat): each copy's calls run as one chain (see runtime.call_chain), awaited in turn by one coroutine with no turn
    of the event loop between them, as `await f(a); await f(b)` runs them, so a task the first call left gets the turns
    the printed calls give it and no others.  Graded as _judge grades them; the control copy runs its chain only when
    the two versions differ, as _judge's does."""
    make = inputs if callable(inputs) else (lambda world: inputs)
    make_before = None if before is None else (before if callable(before) else (lambda world: before))
    between = {"op": None, "instance_op": None}
    calls = (make_before is not None) + (2 if repeat else 1)

    def chain(world, target, decide=False):
        steps = chain_steps(world, make, make_before, repeat, new_instance, seconds, between, decide)
        return runtime.call_chain(world, target, steps, seconds)

    olds = chain(old_world, targets["old"], decide=True)
    news = chain(new_world, targets["new"])
    held = olds + news   # every run's objects stay alive until the verdict (see _judge)
    old, new = olds[-1], news[-1]
    try:
        if len(olds) < calls or len(news) < calls:   # (a chain stops at a call that did not finish, see chain_steps)
            limited = any(outcome.kind == "resources" for outcome in olds + news)
            return old, new, "excluded", LIMITED if limited else "an earlier call did not finish"
        op, instance_op = between["op"], between["instance_op"]
        if repeat:
            old.between = new.between = (op, instance_op, new_instance)
        # What an earlier call in the copy (`before`, or the first of two) did with the stand-ins counts too (see _judge).
        carry(old, olds[:-1])
        carry(new, news[:-1])
        tier, kind = compare(old, new)
        if repeat and tier in ("strong", "subtle", "weak", "minor"):
            first = olds[-2]
            same_instance = instance_op or (first.keep is not None and first.keep[2] is not None)
            kind = ("second call" + (" on a new instance" if new_instance else " on the same instance" if same_instance else "")
                    + ": " + str(kind) + (f" (the first result was changed with {operation_text((), op)})" if op else "")
                    + (f" (after {instance_text(instance_op)})" if instance_op else ""))
        if before is not None and tier in ("strong", "subtle", "weak", "minor"):
            kind = "after an earlier call: " + str(kind)
        if tier in ("strong", "subtle"):
            if sync is not None:
                sync()
            controls = chain(control_world, targets["old"])
            held += controls
            if any(control.kind == "resources" for control in controls):   # the control could not tell (see _judge)
                tier, kind = "excluded", CONTROL_LIMITED
            elif len(controls) < calls:
                tier, kind = "excluded", "an earlier call did not finish"
            elif compare_outcomes(old, controls[-1])[0] != "same":   # (one version: no stand-in doubt, see _judge)
                tier, kind = "excluded", "nondeterministic"
            elif tier == "strong" and not repeat and old.kind == new.kind == "return" \
                    and within_rounding(control_world, targets["old"], inputs, old, new, seconds):
                tier, kind = "minor", f"{kind}: floating-point rounding (no larger than the old version's own change when its float inputs move a few steps)"
        return old, new, tier, kind
    finally:
        for outcome in held:
            outcome.keep = None


def _judge(old_world, new_world, control_world, targets, inputs, seconds, fresh=None, repeat=False, new_instance=False,
           before=None, sync=None):
    """Run both versions on one input and grade the difference.

    A strong or subtle difference counts only if the old version, run again in a
    fresh copy of itself (the control), repeats its first result.  All runs' objects
    stay alive until the verdict, so no run reuses another's memory addresses: a
    result that depends on id() or on memory layout differs between the two old runs
    and is set aside as nondeterministic.  `inputs` is a call input (built afresh for
    each run) or a function from a world to a call input.

    fresh(version) makes a new copy of a version; when given, a subtle difference in
    object sharing or type is followed up by a consequence probe (see consequence).
    repeat=True calls each version twice in the same copy, changing the first result
    in between: a cache or a mutable default that hands one object to every caller
    shows up in the second call.

    before (a call input, or a function from a world to one) is called once in every
    copy first, on its own instance, and only the call after it is compared: state a
    version keeps between calls (on a class, in a module) shows up there.  It must finish
    (return or raise) in every copy: one the time limit interrupted, or that met a
    stand-in, stopped partway, in a state no caller can reach, so what the next call does
    there is no evidence (excluded).

    sync, when given, is called just before the control copy is used, so that a long-lived
    control can first replay the inputs its old copy ran without it (see Search.run_one).
    """
    make = inputs if callable(inputs) else (lambda world: inputs)
    firsts = []
    priors = ((), ())   # the old and new copies' earlier calls (see carry)
    op = instance_op = None
    if before is not None:
        make_before = before if callable(before) else (lambda world: before)
        for world, target in ((old_world, targets["old"]), (new_world, targets["new"]), (control_world, targets["old"])):
            earlier = call(world, target, make_before(world), seconds)
            earlier.keep = None
            if earlier.kind not in ("return", "raise"):
                return earlier, earlier, "excluded", LIMITED if earlier.kind == "resources" else "an earlier call did not finish"
            firsts.append(earlier)
        if len({first.slow_read for first in firsts}) > 1:   # a getter stopped partway in some copies only
            return earlier, earlier, "excluded", "an earlier call's result could not be read in time in every copy"
        priors = ((firsts[0],), (firsts[1],))
        firsts = []
    if repeat:
        old_first = call(old_world, targets["old"], make(old_world), seconds)
        firsts.append(old_first)
        reuse = None
        if old_first.kind == "return" and old_first.keep is not None:
            op = operation(old_first.keep[3])
            if op:
                apply_operation(old_world, old_first.keep[3], op, seconds)
            if old_first.keep[2] is not None and not new_instance:
                reuse = (old_first.keep[2], old_first.keep[4])
                instance_op = instance_operation(old_first.keep[2])
                if instance_op and apply_instance_operation(old_world, old_first.keep[2], instance_op, seconds) is not None:
                    instance_op = None
        old = call(old_world, targets["old"], make(old_world), seconds, reuse=reuse)
        new_first, new = run_twice(new_world, targets["new"], make, seconds, op, instance_op, new_instance)
        firsts.append(new_first)
        old.between = new.between = (op, instance_op, new_instance)
        if any(first.kind not in ("return", "raise") for first in firsts):
            # A first call the time limit interrupted, or that met a stand-in, stopped partway: what the
            # second call does in that copy is no evidence (as for `before`, above).
            for outcome in firsts:
                outcome.keep = None
            old.keep = new.keep = None
            limited = any(first.kind == "resources" for first in firsts)
            return old, new, "excluded", LIMITED if limited else "an earlier call did not finish"
        if firsts[0].slow_read != firsts[1].slow_read:   # a getter stopped partway reading one first result only
            for outcome in firsts:
                outcome.keep = None
            old.keep = new.keep = None
            return old, new, "excluded", "an earlier call's result could not be read in time in every copy"
    else:
        old = call(old_world, targets["old"], make(old_world), seconds)
        new = call(new_world, targets["new"], make(new_world), seconds)
    # What an earlier call in the copy (`before`, or the first of two) did with the stand-ins counts too.
    carry(old, priors[0] + tuple(firsts[:1]))
    carry(new, priors[1] + tuple(firsts[1:2]))
    tier, kind = compare(old, new)
    if repeat and tier in ("strong", "subtle", "weak", "minor"):
        kind = ("second call" + (" on a new instance" if new_instance else " on the same instance" if instance_op or (firsts and firsts[0].keep is not None and firsts[0].keep[2] is not None) else "")
                + ": " + str(kind) + (f" (the first result was changed with {operation_text((), op)})" if op else "")
                + (f" (after {instance_text(instance_op)})" if instance_op else ""))
    if before is not None and tier in ("strong", "subtle", "weak", "minor"):
        kind = "after an earlier call: " + str(kind)
    probe = None
    if tier == "subtle" and fresh is not None and not repeat and before is None and ("same object" in kind or "type differs" in kind):
        probe = consequence(fresh, targets, make, seconds)
        if probe is not None:
            tier, kind = "strong", probe["class"]
            old.after, new.after = probe["old_after_text"], probe["new_after_text"]
    if tier in ("strong", "subtle"):
        if sync is not None and probe is None:
            sync()
        unfinished = limited = False
        if probe is not None:
            control = replay(fresh("old"), targets["old"], make, probe["steps"], seconds)
            stable = control is not None and probe["old_after"] is not None and control == probe["old_after"]
        elif repeat:
            control_first, again = run_twice(control_world, targets["old"], make, seconds, op, instance_op, new_instance)
            unfinished = control_first.kind not in ("return", "raise")
            limited = "resources" in (control_first.kind, again.kind)
            stable = not unfinished and compare_outcomes(old, again)[0] == "same"   # (one version: no stand-in doubt)
            control_first.keep = again.keep = None
        else:
            again = call(control_world, targets["old"], make(control_world), seconds)
            limited = again.kind == "resources"
            stable = compare_outcomes(old, again)[0] == "same"
            again.keep = None
        if limited:   # the control, run to see that the old version repeats itself, could not tell
            tier, kind = "excluded", CONTROL_LIMITED
        elif unfinished:
            tier, kind = "excluded", "an earlier call did not finish"
        elif not stable:
            tier, kind = "excluded", "nondeterministic"
        elif tier == "strong" and not repeat and probe is None and old.kind == new.kind == "return" \
                and within_rounding(control_world, targets["old"], inputs, old, new, seconds):
            tier, kind = "minor", f"{kind}: floating-point rounding (no larger than the old version's own change when its float inputs move a few steps)"
    for outcome in firsts:
        outcome.keep = None
    old.keep = new.keep = None
    return old, new, tier, kind


EDGE_TEXT = {"Cs": "lone surrogate", "Co": "private-use character", "Cn": "unassigned character"}


def unusual(value, out=None, depth=0):
    """Reasons an input is an edge case rather than an ordinary value (empty for ordinary inputs)."""
    out = set() if out is None else out
    if depth > 6 or value is None or value is OMIT:
        return out
    if isinstance(value, bool):
        return out
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            out.add("nan or infinite float")
        elif abs(value) > 2.0 ** 53:
            out.add("float beyond 2**53")
        elif value != 0.0 and abs(value) < 2.2250738585072014e-308:
            out.add("subnormal float")
    elif isinstance(value, int):
        if abs(value) >= 2 ** 63:
            out.add("integer beyond 64 bits")
    elif isinstance(value, str):
        for ch in value[:500]:
            category = unicodedata.category(ch)
            if category in EDGE_TEXT:
                out.add(EDGE_TEXT[category])
            elif category == "Cc" and ch not in "\t\n\r":
                out.add("control character")
    elif isinstance(value, pathlib.PurePath):
        unusual(str(value), out, depth + 1)
    elif isinstance(value, decimal.Decimal):
        if not value.is_finite():
            out.add("nan or infinite decimal")
        elif len(value.as_tuple().digits) > 28 or abs(value.adjusted()) > 100:
            out.add("decimal beyond the default precision or exponent range")
    elif isinstance(value, (list, tuple, set, frozenset)):
        for item in list(value)[:100]:
            unusual(item, out, depth + 1)
    elif isinstance(value, dict):
        for k, v in list(value.items())[:100]:
            unusual(k, out, depth + 1)
            unusual(v, out, depth + 1)
    elif isinstance(value, Construct):
        for item in list(value.args) + list(value.kwargs.values()):
            unusual(item, out, depth + 1)
    elif isinstance(value, OneShot):
        out.add("iterator argument")
        for item in value.items[:100]:
            unusual(item, out, depth + 1)
    elif isinstance(value, types.SimpleNamespace):
        for item in vars(value).values():
            unusual(item, out, depth + 1)
    return out


def declared(value, spec, out, depth=0):
    """Edge notes that depend on a parameter's declared type."""
    if depth > 4 or not isinstance(spec, dict) or value is OMIT:
        return
    t = spec.get("t")
    if t == "int" and isinstance(value, bool):
        out.add("a bool where an int is expected")
    elif t == "list" and isinstance(value, list):
        if spec.get("sorted"):
            try:
                if any(b < a for a, b in zip(value, value[1:])):
                    out.add("a list out of sorted order, which bisect in the code assumes")
            except Exception:
                pass
        for item in value[:100]:
            declared(item, spec.get("of"), out, depth + 1)
    elif t in ("set", "frozenset") and isinstance(value, (set, frozenset)):
        for item in list(value)[:100]:
            declared(item, spec.get("of"), out, depth + 1)


# -- where the kinds of a counterexample's input come from ---------------------------------------------------
#
# Tier A needs every argument's kind to come from what the code declares (engine.grade): a type hint the checker
# could use, a default value, a literal the code compares the parameter with, or an isinstance check that names
# the kind.  input_kinds says, for each argument of a counterexample's input (and each argument the instance it
# calls a method of was built with) whose kind does not, where its kind came from instead.

LIST_LIKE = (list, tuple, collections.deque)


def value_kind(value):
    """A value's kind in words: "None", "a list", "an int", "a Config" (an instance built of a class of the code)."""
    if value is None:
        return "None"
    if isinstance(value, types.SimpleNamespace):
        return "an object built from how the code uses it"
    if isinstance(value, Construct):
        name = value.qualname.split(".")[-1]
    elif isinstance(value, OneShot):
        return "an iterator"
    elif isinstance(value, EnumPick):
        name = value.qualname.split(".")[-1] + " member"
    else:
        name = type(value).__name__
    return f"an {name}" if name[:1].lower() in "aeiou" else f"a {name}"


def leaf_fits(value, t):
    """Whether a value is of a simple kind of spec (see undeclared_part); True for the kinds this does not know."""
    if t == "none":
        return value is None
    if t == "bool":
        return isinstance(value, bool)
    if t == "int":
        return isinstance(value, int)
    if t == "float":   # an int is a valid argument where a float is hinted
        return isinstance(value, (int, float))
    if t == "str":
        return isinstance(value, str)
    if t == "bytes":
        return isinstance(value, (bytes, bytearray))
    if t == "date":
        return isinstance(value, datetime.date)
    if t == "datetime":
        return isinstance(value, datetime.datetime)
    if t == "decimal":
        return isinstance(value, decimal.Decimal)
    if t == "path":
        return isinstance(value, pathlib.PurePath)
    if t == "rng":
        return isinstance(value, runtime.Seeded)
    return True


def undeclared_part(value, spec, depth=0):
    """Why a value is not of a kind its spec declares, or None if it is: ("unusable", hint) for a part of a type hint
    the checker could not use (see infer.unbuilt); ("signature", hint) for a stand-in function passed for a Callable
    whose signature it was not checked against; ("object", None) for an object built from how the code uses a
    parameter (a types.SimpleNamespace, which only usage gives, see infer.usage_spec); ("argument", note) for an
    argument of an instance's constructor whose kind is not declared (see argument_note); ("mismatch", None) for a
    value the spec does not allow (None for a hint that is not Optional).  A union is declared when one of its
    members is; parts a spec leaves open (any, scalar) allow anything."""
    if depth > 6 or not isinstance(spec, dict) or value is OMIT:
        return None
    if isinstance(value, types.SimpleNamespace):
        return ("object", None)
    if spec.get("unusable"):
        return ("unusable", spec["unusable"])
    t = spec.get("t", "any")
    if t == "union":
        reasons = [undeclared_part(value, member, depth + 1) for member in spec.get("of", [])]
        if not reasons or any(r is None for r in reasons):
            return None
        return next((r for r in reasons if r[0] != "mismatch"), reasons[0])
    if t in ("any", "scalar"):
        return None
    if t == "literal":
        allowed = any(type(value) is type(v) and value == v for v in spec.get("values", []))
        return None if allowed else ("mismatch", None)
    if t == "list":
        items = value.items if isinstance(value, OneShot) else value
        if not isinstance(items, LIST_LIKE):
            return ("mismatch", None)
        return next((r for r in (undeclared_part(v, spec.get("of"), depth + 1) for v in list(items)[:100]) if r), None)
    if t in ("set", "frozenset"):
        if not isinstance(value, (set, frozenset)):
            return ("mismatch", None)
        return next((r for r in (undeclared_part(v, spec.get("of"), depth + 1) for v in list(value)[:100]) if r), None)
    if t == "tuple":
        if not isinstance(value, tuple):
            return ("mismatch", None)
        if spec.get("variadic"):
            parts = [(v, spec.get("of")) for v in value[:100]]
        else:
            specs = spec.get("of") or []
            if not isinstance(specs, list) or len(specs) != len(value):
                return ("mismatch", None)
            parts = list(zip(value, specs))
        return next((r for r in (undeclared_part(v, s, depth + 1) for v, s in parts) if r), None)
    if t == "dict":
        if not isinstance(value, dict):
            return ("mismatch", None)
        fields = spec.get("fields")
        for key, item in list(value.items())[:100]:
            if fields is not None:
                found = undeclared_part(item, fields[key], depth + 1) if key in fields else ("mismatch", None)
            elif spec.get("abc") == "Counter":   # Counter[T] counts items of T (infer keeps T as "v"), in ints
                found = undeclared_part(key, spec.get("v"), depth + 1) or (None if isinstance(item, int) else ("mismatch", None))
            else:
                found = undeclared_part(key, spec.get("k"), depth + 1) or undeclared_part(item, spec.get("v"), depth + 1)
            if found:
                return found
        return None
    if t == "class":
        if not isinstance(value, Construct) or value.qualname != spec.get("qualname"):
            return ("mismatch", None)
        notes = construct_notes(value, spec, depth + 1)
        return ("argument", notes[0]) if notes else None
    if t == "enum":
        return None if isinstance(value, EnumPick) and value.qualname == spec.get("qualname") else ("mismatch", None)
    if t == "obj":
        return ("object", None)
    if t == "callable":
        if not callable(value):
            return ("mismatch", None)
        return ("signature", spec["signature"]) if spec.get("signature") else None
    return None if leaf_fits(value, t) else ("mismatch", None)


def bound_arguments(call_input, params):
    """(parameter, value) for each argument of an input, bound as Python binds a call: the positional arguments to
    the positional parameters in order (the generated inputs pass the required ones by position, call-site inputs
    may pass more), the keyword arguments by name.  Arguments left out (OMIT, the default is used) are skipped, and
    so are any the parameters do not name (passed to *args or **kwargs)."""
    params = [p for p in params or () if p.get("kind") not in ("var_pos", "var_kw")]
    positional = [p for p in params if p.get("kind", "pos_or_kw") in ("pos", "pos_or_kw")]
    out = [(p, v) for p, v in zip(positional, call_input.get("args") or ()) if v is not OMIT]
    by_name = {p.get("name"): p for p in params}
    out += [(by_name[k], v) for k, v in (call_input.get("kwargs") or {}).items() if k in by_name and v is not OMIT]
    return out


def argument_note(value, param, owner=None, call_site=False, depth=0):
    """Where the kind of one argument's value comes from, when the code does not declare it: {"argument": name,
    "from": "inferred" | "guessed" | "hint", "text": the caveat's words}, else None.  Declared: a value its type hint
    allows (where the checker could use the hint), of the kind of its default, None where the default is None, a
    kind the code compares the parameter with a literal of, or names in an isinstance check (and None where it
    checks `is None`).  Else the words say what the kind came from: how the code uses the parameter, its name,
    nothing at all (a guess), a constant taken from a call elsewhere in the code (call_site: the input is one, see
    Search.explicit), an object built from how the code uses it, a hint the checker could not use, or a value its
    hint does not allow.  owner: the class whose constructor takes the parameter, for an argument of an instance."""
    if value is OMIT or depth > 6:
        return None
    name = param.get("name", "?")
    label = f"`{name}`" if owner is None else f"`{name}` of `{owner}(...)`"
    source = param.get("source", "none")
    spec = param.get("spec") or {"t": "any"}
    none_default = bool(param.get("none_default"))
    hint = param.get("hint")
    kind = value_kind(value)

    def note(origin, text):
        return {"argument": name if owner is None else f"{owner}.{name}", "from": origin, "text": text}

    declared = source == "hint" or (source == "usage" and param.get("declared_by")) or (source == "default" and not none_default)
    if declared:
        if value is None and none_default:
            return None   # the default
        reason = undeclared_part(value, spec, depth)
        if reason is None:
            return None
        why, detail = reason
        if why == "argument":
            return detail
        if why == "object":
            return note("inferred", f"{label} is an object built from how the code uses it ({value_text(value)}), not a kind "
                                    "a type hint declares")
        if why == "unusable":
            return note("hint", f"{label} is {kind}, where its hint names `{detail}`, which the checker could not use")
        if why == "signature":
            return note("hint", f"{label} is a stand-in function ({value_text(value)}), not checked against the signature "
                                f"its hint gives (`{detail}`)")
        if source == "hint":
            text = f"{label} is {kind}, which its hint `{hint}` does not allow" if hint else f"{label} is {kind}, which its hint does not allow"
        elif source == "default":
            text = f"{label} is {kind}, not of the kind of its default"
        else:
            how = "the code compares it with a literal of" if param.get("declared_by") == "comparison" else "its isinstance check names"
            text = f"{label} is {kind}, not a kind {how}"
        return note("hint", text + (", a constant taken from a call elsewhere in the code" if call_site else ""))
    if value is None and (none_default or (source == "usage" and undeclared_part(None, spec, depth) is None)):
        return None   # the default, or a value the code checks `is None` for
    unused = f" (its hint `{hint}` could not be used)" if hint else ""
    if call_site:
        return note("inferred", f"{label} is {kind}, a constant taken from a call elsewhere in the code, not a kind the "
                                f"function declares{unused}")
    if isinstance(value, types.SimpleNamespace) or (source == "usage" and spec.get("t") == "obj"):
        uses = "; ".join(param.get("inferred_from") or [])
        return note("inferred", f"{label} is an object built from how the code uses it" + (f": {uses}" if uses else "") + unused)
    if source == "usage":
        uses = ", ".join(param.get("inferred_from") or ["how the code uses it"])
        return note("inferred", f"{label} is {kind}, a kind inferred from {uses}{unused}")
    if source == "name":
        return note("inferred", f"{label} is {kind}, a kind inferred from its name{unused}")
    if source == "default":   # a None default, and nothing else known
        return note("guessed", f"{label} is {kind}, a guess: its default is None, and nothing else in the code says what "
                               f"kind it takes{unused}")
    return note("guessed", f"{label} is {kind}, a guess: nothing in the code says what kind it takes" +
                (unused or " (no type hint, default or telling use)"))


def value_text(value, limit=40):
    """A short text of a value for the caveat: what repr gives, cut."""
    try:
        text = getattr(value, "__name__", None) if callable(value) and not isinstance(value, (Construct, types.SimpleNamespace)) else None
        text = text or repr(value)
    except Exception:
        text = type(value).__name__
    return text if len(text) <= limit else text[:limit - 3] + "..."


def construct_notes(value, spec, depth=0):
    """argument_note for each argument an instance was built with (a Construct of the class `spec` names)."""
    owner = str(spec.get("qualname", "?")).split(".")[-1]
    notes = []
    for param, item in bound_arguments({"args": value.args, "kwargs": value.kwargs}, spec.get("params", [])):
        found = argument_note(item, param, owner=owner, depth=depth + 1)
        if found:
            notes.append(found)
    return notes


def input_kinds(call_input, params=(), self_spec=None, call_site=False):
    """The arguments of an input (and of the constructor call that built its instance) whose kind the code does not
    declare, each with where its kind came from (see argument_note): engine.grade gives a counterexample on such an
    input one caveat for all of them.  A call without arguments and a module load have nothing to infer."""
    if not call_input:
        return []
    notes = [n for n in (argument_note(v, p, call_site=call_site) for p, v in bound_arguments(call_input, params)) if n]
    instance = call_input.get("self")
    if isinstance(instance, Construct) and isinstance(self_spec, dict) and self_spec.get("t") == "class":
        notes += construct_notes(instance, self_spec)
    out, seen = [], set()
    for n in notes:
        if n["text"] not in seen:
            seen.add(n["text"])
            out.append(n)
    return out


def input_notes(call_input, params=()):
    out = set()
    for part in (call_input.get("args", []), call_input.get("kwargs", {}), call_input.get("self")):
        unusual(part, out)
    positional = [p for p in params if p.get("kind", "pos_or_kw") == "pos" or (p.get("kind", "pos_or_kw") == "pos_or_kw" and not p.get("default"))]
    for p, value in zip(positional, call_input.get("args", [])):
        declared(value, p.get("spec"), out)
    by_name = {p.get("name"): p for p in params}
    for name, value in call_input.get("kwargs", {}).items():
        if name in by_name:
            declared(value, by_name[name].get("spec"), out)
    return sorted(out)


# -- coverage of changed lines --------------------------------------------------------

class Coverage:
    """Which changed lines the inputs ran, from the line events runtime.enable_monitoring turns on for all
    the code under test, in every copy (see runtime.MONITOR): only the long-lived copies' files count."""

    def __init__(self, tracked, free=None, sources=None):
        self.tracked = tracked            # filename -> set of changed lines
        self.free = free or {}            # filename -> lines that run once, not per call (signature, decorators)
        self.ever = {f: set() for f in tracked}
        self.aside = {f: set() for f in tracked}   # changed lines run by inputs that were set aside
        # filename -> lines that have code of their own, from compiling the whole file (None: unknown)
        self.runnable = {f: lines_with_code(text, f) for f, text in (sources or {}).items()}
        self.enabled = bool(tracked) and runtime.enable_monitoring()

    def start(self):
        runtime.LINES.clear()

    def stop(self):
        """End one input: how many line events fell on changed lines, and which changed lines it ran
        (filename -> set).  Nothing counts as run until keep() is given them."""
        hits = 0
        ran = {}
        for filename, line in runtime.LINES:
            if filename not in self.tracked:
                continue
            lines = ran.setdefault(filename, set())
            if line in self.tracked[filename]:
                hits += 1
                lines.add(line)
        for filename, lines in ran.items():
            free = self.free.get(filename)
            if free:
                lines |= free & self.tracked[filename]
        runtime.LINES.clear()
        return hits, ran

    def keep(self, ran, compared=True):
        """Count an input's changed lines as run.  Only a compared input's count: "no difference on N
        inputs" must rest on lines those N inputs ran, not on lines that only inputs set aside reached
        (both versions past the time limit, a stand-in, the sandbox's refusal).  Those are kept apart, to
        say why a change counts as not exercised."""
        into = self.ever if compared else self.aside
        for filename, lines in ran.items():
            into[filename] |= lines

    def countable(self, filename):
        """Changed lines that can run at all: lines with code of their own, and definition lines that run once.

        A line without code (an `else:` an agent removed, a branch the compiler drops, such as `if False:`)
        can never be reached, so it must not decide that a change was not exercised.  Which lines have code
        comes from compiling the whole file, not from the functions being watched, so that a change in code
        the checker cannot see (a function behind a decorator that drops it) still counts as not run."""
        lines = self.tracked[filename]
        runnable = self.runnable.get(filename)
        if runnable is None:
            return lines
        return lines & (runnable | self.free.get(filename, set()))

    def unreached_versions(self):
        """Versions with changed lines that can run, of which no compared input ran a single one (lines that only
        inputs set aside ran are kept in self.aside and do not count)."""
        return [f for f in self.tracked if self.countable(f) and not self.ever[f] & self.countable(f)]

    def report(self):
        out = {}
        for f, lines in self.tracked.items():
            countable = self.countable(f)
            out[f] = {"changed": len(countable), "reached": len(self.ever[f] & countable),
                      "unreached": sorted(countable - self.ever[f])[:50]}
            aside_only = len((self.aside[f] - self.ever[f]) & countable)
            if aside_only:
                out[f]["reached_only_by_inputs_set_aside"] = aside_only
            if len(countable) < len(lines):
                out[f]["without_code"] = len(lines) - len(countable)
        return out


def lines_with_code(source, filename):
    """Every line of a file that some code object of it runs, nested functions included; None if it
    does not compile."""
    try:
        stack = [compile(source, filename, "exec", dont_inherit=True)]
    except (SyntaxError, ValueError):
        return None
    lines = set()
    while stack:
        code = stack.pop()
        lines.update(line for _, _, line in code.co_lines() if line is not None)
        stack.extend(c for c in code.co_consts if isinstance(c, types.CodeType))
    return lines


# -- the search ---------------------------------------------------------------------------

def literal_input(spec):
    return {"args": [ast.literal_eval(s) for s in spec.get("args", [])],
            "kwargs": {k: ast.literal_eval(v) for k, v in spec.get("kwargs", {}).items()},
            "self": None}


SWEEP = {
    "str": ["", " ", "a", "A", "0", "-1", " 1", "1 ", "1.5", "a b", "a\nb", "\u00df", "\u0130", "\u03a3", "\u03c2", "\ufb01", "\u00b2",
            "\u00bd", "\u0663", "\u4e00", "\u00a0", "\u00e9", "e\u0301", "\u2028", "\u01c5", "\u00c5", "\u212b"],
    "int": [0, 1, -1, 2, 7, 100],
    "float": [0.0, -0.0, 0.5, 1.0, -1.0, 0.1, 2.5, 1e-9],
    "bool": [True, False],
}
CASE = ["\u00df", "\u0130", "\u03a3", "\u03c2", "\ufb01", "\u01c5", "\u00c5", "\u0131", "\u017f"]
PLAIN = {"str": "a", "int": 1, "float": 1.0, "bool": True, "bytes": b"a", "none": None}


def plain_type(spec):
    """'str', 'int', ... for a parameter of a simple type (an Optional of one counts), else None."""
    t = spec.get("t")
    if t in PLAIN:
        return t
    if t == "union":
        kinds = [plain_type(s) for s in spec.get("of", []) if s.get("t") != "none"]
        return kinds[0] if len(kinds) == 1 else None
    return None


class PhaseClock:
    """The running time of a fixed list of inputs (the boundary sweep, the fixed edge inputs): what it spent on
    its own inputs, without the time it waited while a difference it gave was confirmed."""

    def __init__(self, limit):
        self.limit, self.spent, self.mark = limit, 0.0, time.monotonic()

    def over(self):
        return self.spent + (time.monotonic() - self.mark) > self.limit

    def pause(self):
        self.spent += time.monotonic() - self.mark

    def resume(self):
        self.mark = time.monotonic()


def sweep_inputs(params, seeds, limit=160):
    """Fixed inputs tried before the random search, for functions whose parameters are all
    simple values: each parameter in turn takes special values (empty and padded strings,
    non-decimal digits, letters whose case mapping changes length, signed zeros, the integers
    the code mentions and their neighbours, ints where a float is hinted), and pairs of parameters
    of one type are made equal, one apart, or upper- and lower-case forms of one string."""
    kinds = [plain_type(p.get("spec", {})) for p in params]
    if not params or any(k is None for k in kinds) or any(p.get("kind") in ("var_pos", "var_kw") for p in params):
        return []
    positional = [p.get("kind") == "pos" or (p.get("kind", "pos_or_kw") == "pos_or_kw" and not p.get("default")) for p in params]

    def build(values):
        args = [v for v, pos in zip(values, positional) if pos]
        kwargs = {p["name"]: v for p, v, pos in zip(params, values, positional) if not pos}
        return {"args": args, "kwargs": kwargs, "self": None}

    needed = [pos or (p.get("kind") == "kw" and not p.get("default")) for p, pos in zip(params, positional)]
    base = [PLAIN[k] if need else OMIT for k, need in zip(kinds, needed)]   # required keyword-only ones too
    out = []
    ints = sorted({n for v in seeds.get("ints", []) for n in (v - 1, v, v + 1) if isinstance(n, int) and abs(n) < 10 ** 9})[:12]
    # An int is a valid argument where a float is hinted, and code that passes it through unchanged (a clamp that
    # returns its argument, min() with a float bound) returns an int: 0, 1 and the code's own whole floats as ints.
    whole = [0, 1] + sorted({int(v) for v in seeds.get("floats", []) if isinstance(v, float) and v.is_integer() and abs(v) < 10 ** 9} - {0, 1})[:4]
    for i, kind in enumerate(kinds):
        values = SWEEP.get(kind, []) + (ints if kind == "int" else []) + ([float(n) for n in ints[:6]] + whole if kind == "float" else [])
        for value in values:
            row = list(base)
            row[i] = value
            out.append(build(row))
    for i in range(len(kinds)):
        for j in range(i + 1, len(kinds)):
            if kinds[i] != kinds[j]:
                continue
            pairs = []
            if kinds[i] == "str":
                pairs = [(c, f(c)) for c in CASE for f in (str.upper, str.lower, str.casefold)] + [("a", "a"), ("a", "A"), ("a", "a ")]
            elif kinds[i] == "int":
                pairs = [(0, 0), (1, 1), (1, 2), (2, 1), (-1, -1), (5, 5)] + [(n, n) for n in ints[:4]]
            elif kinds[i] == "float":
                pairs = [(0.0, -0.0), (-0.0, 0.0), (1.0, 1.0), (0.5, 1.0), (1.0, 0.5)]
            for a, b in pairs:
                row = list(base)
                row[i], row[j] = a, b
                out.append(build(row))
    unique, seen = [], set()
    for item in out:
        key = repr(item)
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique[:limit]


EDGE_VALUES = {
    "float": [float("nan"), float("inf"), float("-inf"), 1.7976931348623157e308, 5e-324],
    "int": [2 ** 63, -(2 ** 63) - 1, 10 ** 30],
    "str": ["\ud800", "\x00", "a\x00b"],
}
EDGE_ITEMS = {   # whole lists: values that cancel or overflow together, not only one at a time
    "float": [[float("nan")], [float("inf")], [float("-inf")], [float("inf"), float("-inf")],
              [1.7976931348623157e308, 1.7976931348623157e308], [5e-324, 5e-324]],
    "int": [[2 ** 63], [2 ** 63, 2 ** 63], [-(2 ** 63) - 1]],
    "str": [["\ud800"], ["\x00"]],
}


def items_type(spec):
    """'float', 'int' or 'str' for a plain list (or variadic tuple) of one of those, else None."""
    t = spec.get("t")
    if (t == "list" and not spec.get("abc") and not spec.get("sorted")) or (t == "tuple" and spec.get("variadic")):
        kind = plain_type(spec.get("of", {}))
        return kind if kind in EDGE_ITEMS else None
    return None


def edge_sweep_inputs(params, limit=60, with_index=False):
    """Fixed edge cases tried at the start of the edge phase, for functions whose parameters are all
    simple values or lists of them: each parameter in turn takes NaN, the infinities, the largest and
    the smallest float, integers beyond 64 bits or a lone surrogate, and a list of floats also takes
    values that cancel or overflow together ([inf, -inf], [max, max]); so do two parameters of one
    type, which then take the same edge value (the product of two smallest floats is 0, where one of
    them alone gives a small number).  Those are where numeric rewrites (sum to math.fsum or
    statistics.fmean, say) differ, and a random search reaches them only by luck.  A difference found
    this way carries the edge-case caveat (tier B) as usual."""
    kinds = []
    for p in params:
        spec = p.get("spec", {})
        kind, items = plain_type(spec), items_type(spec)
        if p.get("kind") in ("var_pos", "var_kw") or (kind is None and items is None):
            return []
        kinds.append((kind, items, spec.get("t")))
    if not kinds or not any(k in EDGE_VALUES or i for k, i, _ in kinds):
        return []
    positional = [p.get("kind") == "pos" or (p.get("kind", "pos_or_kw") == "pos_or_kw" and not p.get("default")) for p in params]

    def plain(kind, items, t):
        if kind:
            return PLAIN[kind]
        return (PLAIN[items],) if t == "tuple" else [PLAIN[items]]

    def build(values):
        args = [v for v, pos in zip(values, positional) if pos]
        kwargs = {p["name"]: v for p, v, pos in zip(params, values, positional) if not pos}
        return {"args": args, "kwargs": kwargs, "self": None}

    needed = [pos or (p.get("kind") == "kw" and not p.get("default")) for p, pos in zip(params, positional)]
    base = [plain(*k) if need else OMIT for k, need in zip(kinds, needed)]   # required keyword-only ones too
    out = []
    for i, (kind, items, t) in enumerate(kinds):
        values = EDGE_VALUES.get(kind, []) if kind else [tuple(v) if t == "tuple" else list(v) for v in EDGE_ITEMS[items]]
        for value in values:
            row = list(base)
            row[i] = value
            out.append((i, build(row)) if with_index else build(row))
    for i, (kind, _, _) in enumerate(kinds):   # after every single value, so a long signature cuts pairs first
        for j in range(i + 1, len(kinds)):
            if kind in EDGE_VALUES and kinds[j][0] == kind:
                for value in EDGE_VALUES[kind]:
                    row = list(base)
                    row[i] = row[j] = value
                    out.append((i, build(row)) if with_index else build(row))
    return out[:limit]


def doubtful(record):
    """Whether a difference rests on something real code may not share: a stand-in for missing code it looked at
    (reached), or attributes the new version looked for in vain on an object built from usage and replaced with a
    fallback of its own (soft_misses).  Such a difference is kept aside while the search looks for one without, and
    reported with a caveat if none turns up."""
    return bool(record["reached"]) or bool(soft_misses(record["old"], record["new"]))


def unreached_text(names):
    """'<cc:old>/m.py' and '<cc:new>/m.py' as 'm.py, old and new versions', for a report."""
    sides = {}
    for name in names:
        tag, _, path = str(name).partition(">/")
        sides.setdefault(path or str(name), set()).add("old" if tag == "<cc:old" else "new")
    return "; ".join(f"{path}, {' and '.join(s for s in ('old', 'new') if s in found)} version{'s' if len(found) > 1 else ''}"
                     for path, found in sorted(sides.items()))


LOOP_REFUSALS = ("cannot be called from a running event loop", "while another loop is running",
                 "This event loop is already running")


def loop_refused(outcome):
    """Whether a call could not start because building its arguments or instance ran an event loop of its own inside
    the running one (asyncio.run, run_until_complete), which Python refuses."""
    return outcome.kind == "invalid" and any(text in (outcome.error or "") for text in LOOP_REFUSALS)


def drained_effect(tier, kind, seen_tier, seen_kind):
    """(dependent, unchecked) from the run that gave the pending tasks time to finish (see Search.cancel_dependent).
    dependent: "went away" or "changed" when that run gave a definite outcome (the same, or a difference of another
    tier or class), False when it gave the same difference.  A run set aside (its control did not repeat it, a call
    ran past the time limit) says nothing either way: unchecked is then what letting the tasks finish did, said so
    in the counterexample's caveat, and the difference is not taken to depend on the tasks."""
    if tier == "excluded":
        return False, unchecked_reason(kind)
    if (tier, kind) == (seen_tier, seen_kind):
        return False, None
    return ("went away" if tier == "same" else "changed"), None


def unchecked_reason(kind):
    """What letting the pending tasks finish did to a run that was set aside for `kind` (see drained_effect; the engine
    words a repro script's run the same way, see engine.cancel_dependent_by_script)."""
    kind = str(kind)
    if kind == "nondeterministic":
        return "made the run vary"
    if "timeout" in kind:
        return "made a call run past the time limit"
    if "resource" in kind:   # (runtime.lacked: "resources/...", LIMITED, CONTROL_LIMITED)
        return "made a version run into a resource limit"
    if kind == "sandbox":
        return "made the code try something the sandbox refuses"
    return f"left no outcome to compare ({kind})"


class LoadTwin:
    """The old version's own copy of module-level statements that only the new version's slice runs (the job's "twin",
    see engine.load_twin), loaded once, when a load failure of the new version needs it.  Each version loads only its
    own slice, so a statement both versions' programs run when they are imported (an import at the top of both files)
    can run in the new version's slice alone, because only the new function needs what it binds; where it fails there
    as its module loads (a settings file the sandbox does not have), and the old version's copy of it fails in the same
    place with an error of the same type, both programs fail alike when imported: not a difference the change made.
    The repro script asks the same question with the same code (repro.TEMPLATE)."""

    def __init__(self, data, real_packages=()):
        self.data = data or {}
        self.lines = self.data.get("lines") or {}
        self.real_packages = real_packages
        self.world = None

    def counterpart(self, failure):
        """The old version's line of the statement that failed in the new version, or None when it has no copy."""
        return self.lines.get(failure.get("module"), {}).get(str(failure.get("line")))

    def load(self):
        """Load the copy the way the old version's program loads it: its entry module first, which imports the rest in
        the order its own statements do, then any module of the copy that is not loaded yet."""
        data = self.data["world"]
        self.world = World(data, "otwin", self.real_packages)
        names = [data["entry"]["module"]] + sorted(self.lines)
        for name in dict.fromkeys(names):
            if name not in data["modules"] or name in self.world.modules:
                continue
            try:
                with runtime.timeout(20.0):
                    self.world.load(name)
            except BaseException as error:
                if isinstance(error, KeyboardInterrupt):
                    raise

    def shares(self, failure):
        """Whether the old version's copy of the failed statement fails too, with an error of the same type."""
        line = self.counterpart(failure)
        if line is None or not failure.get("genuine"):
            return False
        if self.world is None:
            self.load()
        return any(f.get("genuine") and f["module"] == failure["module"] and f["line"] == line
                   and f.get("type") == failure.get("type") for f in self.world.failures)


def shared_load_reason(failures, entry):
    """The reason given when every load failure of the new version is one the old version's program shares."""
    first = failures[0]
    message = first["error"].partition(": ")[2]
    text = f"both versions fail when {first['module']} is loaded (line {first['line']}: {short(first['type'])}: {message[:160]})"
    text += "".join(f", and when {f['module']} is loaded (line {f['line']}: {short(f['type'])})" for f in failures[1:4])
    text += f", and {len(failures) - 4} more" if len(failures) > 4 else ""
    many = len(failures) > 1
    return (text + f": only the new version's slice ran the failing statement{'s' if many else ''}, but the old version's code "
            f"runs {'them' if many else 'it'} too when {entry} is imported, so "
            f"{'these failures are' if many else 'the failure is'} not a difference the change made")


class Search:
    def __init__(self, job):
        self.job = job
        self.budget = job.get("budget", {})
        from . import strategies
        strategies.PROBE_SPENT[0] = 0.0   # the time for trying patterns is per check (see strategies.pattern_strings)
        self.timeout = float(self.budget.get("call_timeout", 1.0))
        self.counts = {"examples": 0, "same": 0, "strong": 0, "subtle": 0, "weak": 0, "minor": 0, "excluded": 0, "old_returned": 0}
        self.excluded = {}
        self.refused_example = ""   # the first thing the sandbox refused in an input set aside for it
        self.missed = {}            # attribute -> inputs on which the new version looked for it on a stand-in in vain
        self.soft = {}              # the same, counting only inputs compared all the same (see soft_misses)
        self.refused = {}           # operation -> inputs set aside because a version used it on a stand-in (STAND_IN_PROTOCOL)
        self.weak = []
        self.minor = []
        self.subtle = []
        self.found = None
        self.fallback = None     # first strong difference kept aside as doubtful (see doubtful)
        self.subtle_hit = None   # first subtle difference (== holds; order, type or sharing differs)
        self.hangs = []          # inputs the new version ran past the time limit on, kept aside (see keep_hang)
        self.hang_keys = set()   # the inputs it did that on (see input_key), each counted once
        self.known_hangs = {}    # input_key -> the search's record of an input the new version hung on
        self.retired = []        # what the long-lived copies replaced after a timeout stubbed (see renew)
        self.phase = None        # the search phase running now
        self.repeatable = []     # inputs both versions returned on, for the repeated-call probe
        self.history = []        # the latest inputs the long-lived copies ran, for after_earlier
        self.backlog = []        # inputs the long-lived old copy ran without its control copy
        self.synced = False
        self.made = 0
        self.loop_refused = 0    # inputs on which both versions' arguments or instance failed to build for that (see loop_refused)

    def setup(self):
        job = self.job
        real = job.get("real_packages", [])
        self.old = World(job["old"], "old", real)
        self.new = World(job["new"], "new", real)
        self.control = World(job["old"], "ctl", real)
        self.long_lived()
        self.targets = {"old": job["target_old"], "new": job["target_new"]}
        # Line coverage first: it turns on the line events every copy gets as its modules load.
        tracked, free, sources = {}, {}, {}
        for tag, world in (("old", self.old), ("new", self.new)):
            path = self.targets[tag]["path"]
            filename = world.filename(path)
            tracked[filename] = set(job.get("changed_lines", {}).get(tag, []))
            free[filename] = set(job.get("signature_lines", {}).get(tag, []))
            text = world.lines(filename)
            if text is not None:
                sources[filename] = "\n".join(text) + "\n"
        self.coverage = Coverage({f: lines for f, lines in tracked.items() if lines}, free, sources)
        problems = []
        for tag, world in (("old", self.old), ("new", self.new)):
            target = self.targets[tag]
            try:
                with runtime.timeout(20.0):
                    value = world.resolve(target["module"], target["qualname"])
                if runtime.is_stub(value):
                    problems.append(f"{tag}: {target['qualname']} could not be defined ({value._stub_name if hasattr(value, '_stub_name') else 'unavailable'})")
            except BaseException as error:
                if isinstance(error, KeyboardInterrupt):
                    raise
                problems.append(f"{tag}: could not load {target['qualname']}: {describe(error)}")
        return problems

    def load_difference(self):
        """A statement of the new version that fails when its module is loaded where the old
        version's statements all load: importing the new code raises (a decorator misused, an
        enum.unique on aliased members, a class body that raises).  Failures the checker
        causes (stand-ins for missing packages, names outside the slice) do not count, nor do
        failures the old version's own program shares (LoadTwin): when every failure is one of
        those, {"shared": [...]} instead of a counterexample."""
        seen = {(f["module"], f.get("type")) for f in self.old.failures if f.get("genuine")}
        fresh = [f for f in self.new.failures if f.get("genuine") and (f["module"], f.get("type")) not in seen]
        if not fresh:
            return None
        again = World(self.job["new"], "nload", self.job.get("real_packages", []))
        try:
            with runtime.timeout(20.0):
                again.resolve(self.targets["new"]["module"], self.targets["new"]["qualname"])
        except BaseException as error:
            if isinstance(error, KeyboardInterrupt):
                raise
        # The old version's copy loads after the stability check's copy, so that nothing its code does can change that
        # check; and only when the first failure has a copy, as one without is a difference all the same.
        twin = LoadTwin(self.job.get("twin"), self.job.get("real_packages", []))
        failure = next((f for f in fresh if not twin.shares(f)), None)
        if failure is None:
            return {"shared": fresh}
        stable = any(f.get("genuine") and f.get("type") == failure.get("type") and f["line"] == failure["line"] for f in again.failures)
        message = failure["error"].partition(": ")[2]
        return {
            "call": f"import {failure['module']}  # the module of {self.targets['new']['qualname']}",
            "class": f"the new version fails when its module is loaded (line {failure['line']}: {short(failure['type'])})",
            "difference": "strong", "repeat": False, "load": True,
            "old": {"kind": "return", "value": "the module loads"},
            "new": {"kind": "raise", "error": failure["type"], "message": message[:200], "line": failure["line"]},
            "stable": stable, "phase": "loading", "reached_missing_code": [], "input_notes": [], "input_kinds": [],
            "input": {"args": [], "kwargs": {}, "self": None},
        }

    def raised_here(self, outcome):
        """Whether an outcome is an exception the changed function's own code raised on purpose (a raise statement in
        its body, or in a function defined inside it, or its call of sys.exit), at the call or, for a returned
        iterator, while it was read; not one a function it calls raised or Python's own operations:
        engine.rejection_caveat grades a difference from such a check of the old version's as one from an input it
        handled."""
        where = (getattr(outcome, "raised_in", None) if outcome.kind == "raise" else
                 getattr(outcome, "read_raised_in", None) if outcome.kind == "return" else None)
        if not where:
            return False
        target = self.targets["old"]
        path, qualname = where
        return path == target["path"] and (qualname == target["qualname"]
                                           or qualname.startswith(target["qualname"] + ".<locals>."))

    def input_kinds(self, call_input, before=None, phase=None):
        """input_kinds of a counterexample's input and of the call before it, if any (a call-site input's values are
        constants taken from elsewhere in the code)."""
        params, self_spec, call_site = self.job.get("params", []), self.job.get("self"), phase == "explicit"
        notes = input_kinds(call_input, params, self_spec, call_site)
        if before is not None:
            seen = {n["text"] for n in notes}
            notes += [n for n in input_kinds(before, params, self_spec, call_site) if n["text"] not in seen]
        return notes[:6]

    def refused_while_loading(self):
        """What the sandbox refused while one version's modules were loaded but not the other's (a module
        that opens a database or a socket when imported, and catches the refusal or fails): that version
        may not be in the state it would be in outside the sandbox."""
        key = lambda r: (r["module"], tuple(r["refused"]))
        old, new = {key(r) for r in self.old.refused}, {key(r) for r in self.new.refused}
        out = [f"{tag} version, {r['module']} line {r['line']}: {r['refused'][0]}"
               for tag, world, other in (("new", self.new, old), ("old", self.old, new))
               for r in world.refused if key(r) not in other]
        return out[:3]

    def long_lived(self):
        """The long-lived copies run input after input; an async function's calls share each copy's event loop (see
        runtime._Chain.run)."""
        for world in (self.old, self.new, self.control):
            world.keeps_loop = True

    def fresh(self, version):
        """A new copy of one version (for probes, which change the objects they look at)."""
        self.made += 1
        return World(self.job[version], f"{version[0]}x{self.made}", self.job.get("real_packages", []))

    MAX_PROBES = 4

    def probe_factory(self):
        """fresh() while the search may still run consequence probes (each loads both versions again)."""
        return self.fresh if PROBE_RUNS[0] < self.MAX_PROBES else None

    def sync_control(self):
        """Replay into the long-lived control copy the inputs its old copy ran without it, so that
        both have the same history when the control is asked to repeat the old result: stateful
        code (a registry, a counter) would otherwise disagree with itself and every input after
        the first difference would be set aside as nondeterministic."""
        for item in self.backlog:
            call(self.control, self.targets["old"], item, self.timeout).keep = None
        self.backlog.clear()
        self.synced = True

    def renew(self):
        """Fresh long-lived copies of both versions (and the control), after a call that ran past the time
        limit.  The interrupted call stopped partway and may have left its copy half-changed (a guard flag
        set, a cache half-filled), in a state no caller can reach: the next input must not run there.  The
        history stays: it is where after_earlier looks for an earlier call, which it runs in copies of its
        own, so an input the retired copies ran is as good a candidate as any."""
        real = self.job.get("real_packages", [])
        for world in (self.old, self.new):
            self.retired.extend(world.stubbed)
        for world in (self.old, self.new, self.control):
            runtime.close_event_loop(world)
        self.old = World(self.job["old"], "old", real)
        self.new = World(self.job["new"], "new", real)
        self.control = World(self.job["old"], "ctl", real)
        self.long_lived()
        for tag, world in (("old", self.old), ("new", self.new)):
            target = self.targets[tag]
            try:
                with runtime.timeout(20.0):
                    world.resolve(target["module"], target["qualname"])
            except BaseException as error:
                if isinstance(error, KeyboardInterrupt):
                    raise
        self.backlog.clear()

    # A hang (see ran_past_limit) is kept aside and the search goes on: it can be reported only with the
    # time-limit caveat (tier B), so a plain difference on another input is worth more.  Run confirms the
    # kept hangs, in turn, after the phases that look for a plain difference.  Each input the new version
    # hangs on costs the whole time limit, so after HANG_STOP of them the search stops looking.
    MAX_HANGS = 3
    HANG_STOP = 4

    def keep_hang(self, call_input, record, twice, earlier=()):
        """Keep a hang aside: (input, record, phase, twice, earlier, key), where earlier is the inputs the
        copies it ran in had run before it (for after_earlier), and twice whether it was a repeated call."""
        self.hang_keys.add(input_key(call_input))
        key = (input_key(call_input), twice, bool(record.get("new_instance")))
        if len(self.hangs) < self.MAX_HANGS and all(h[5] != key for h in self.hangs):
            self.hangs.append((call_input, dict(record, tier="strong"), self.phase, twice, list(earlier), key))

    def hung_enough(self):
        """Whether the new version has hung on HANG_STOP different inputs: the search stops looking for a
        plain difference."""
        return len(self.hang_keys) >= self.HANG_STOP

    def aside(self, call_input, record):
        """A candidate kept for a later phase, with the inputs the copies had run before it (for
        after_earlier): the copies may be replaced, and the history move on, before it is settled."""
        return call_input, dict(record, earlier=list(self.history))

    def slow_limit(self):
        """How many inputs that run past the time limit a fixed phase (call-site inputs, the boundary sweep)
        tries before it stops: as many as fit in the budget's seconds, since each costs the whole limit."""
        return max(1, int(float(self.budget.get("seconds", 10)) / self.timeout))

    def run_one(self, call_input):
        known = self.known_hangs.get(input_key(call_input))
        if known is not None:   # the new version hung on this input already: kept aside, not run again
            return dict(known, known=True)
        self.counts["examples"] += 1
        self.coverage.start()
        self.synced = False
        interrupted = runtime.TIMED_OUT[0]
        old, new, tier, kind = judge(self.old, self.new, self.control, self.targets, call_input, self.timeout,
                                     fresh=self.probe_factory(), sync=self.sync_control)
        if not self.synced:   # the control did not run this input: it owes it
            self.backlog.append(call_input)
        hits, ran = self.coverage.stop()
        hang = tier == "strong" and ran_past_limit(old, new)
        if hang:   # kept aside (see keep_hang); counted as set aside meanwhile
            tier, kind = "excluded", f"{old.kind}/{new.kind}"
        self.counts[tier] += 1
        self.coverage.keep(ran, compared=tier != "excluded")
        if tier == "excluded":
            self.excluded[kind] = self.excluded.get(kind, 0) + 1
            if kind == "sandbox" and not self.refused_example:
                self.refused_example = (old.blocked or new.blocked or [""])[0]
            if kind in STAND_IN_KINDS:
                attributes, operations = stand_in_names(old, new)
                for name in attributes[:3]:
                    self.missed[name] = self.missed.get(name, 0) + 1
                for name in operations[:3]:
                    self.refused[name] = self.refused.get(name, 0) + 1
        elif new_misses(old, new):   # compared, though the new version looked for attributes in vain (see soft_misses)
            for name in new_misses(old, new)[:3]:
                self.missed[name] = self.missed.get(name, 0) + 1
                self.soft[name] = self.soft.get(name, 0) + 1
        if old.kind == "return":
            self.counts["old_returned"] += 1
        if loop_refused(old) and loop_refused(new):
            self.loop_refused += 1
        record = {"tier": tier, "class": kind, "old": old, "new": new, "hits": hits,
                  "reached": sorted(set(old.reached + new.reached))[:5]}
        if hang:
            self.keep_hang(call_input, dict(record, **{"class": HANG}), False, self.history)
            self.known_hangs[input_key(call_input)] = record
        if runtime.TIMED_OUT[0] != interrupted:   # a call of this input (any copy) was interrupted
            self.renew()
        else:
            self.history.append(call_input)
            if len(self.history) > 400:
                del self.history[:200]
        if tier == "weak" and len(self.weak) < 3:
            self.weak.append(self.describe(call_input, record))
        if tier == "minor" and len(self.minor) < 3:
            self.minor.append(self.describe(call_input, record))
        if tier == "subtle":
            if len(self.subtle) < 3:
                self.subtle.append(self.describe(call_input, record))
            if self.subtle_hit is None and not doubtful(record):
                self.subtle_hit = self.aside(call_input, record)
        if tier in ("same", "minor", "subtle") and old.kind == "return" and len(self.repeatable) < 40:
            self.repeatable.append((hits, len(self.repeatable), call_input))
        return record

    def access(self):
        """How the target is called: "property", "setter", "deleter", "await" (an async function) or None (a
        plain call)."""
        target = self.targets["old"]
        if target.get("accessor"):
            return target["accessor"]
        if target.get("coroutine"):
            return "await"
        if target.get("kind") == "method":
            try:
                cls = self.old.resolve(target["module"], target["class"])
                if isinstance(inspect.getattr_static(cls, target["name"]), (property, functools.cached_property)):
                    return "property"
            except Exception:
                pass
        return None

    def outcomes(self, record):
        """The two outcomes for a report, with where their states differ when that is the difference."""
        old, new = record["old"].summary(), record["new"].summary()
        if str(record.get("class", "")).startswith(("mutation", "module state")):
            found = state_difference(record["old"].state, record["new"].state)
            if found is not None:
                where, before, after = found
                old["state"], new["state"] = f"{where} = {before}", f"{where} = {after}"
        return old, new

    def describe(self, call_input, record):
        name = self.targets["old"]["qualname"]
        old, new = self.outcomes(record)
        return {"call": call_src(name, call_input, self.old, self.access()), "class": record["class"], "old": old, "new": new}

    # The fixed phases (call-site inputs, the boundary sweep, the repeated calls, the fixed edge inputs) give their
    # strong differences one at a time.  When fresh copies do not repeat one (a difference that needs the state the
    # long-lived copies had built up, or an outcome the time limit cut short on one copy), run goes on with the
    # same phase from the next input, at most FIXED_RETRIES more times and while the search has used less than the
    # budget's seconds: an input later in the list may differ in a way fresh copies do repeat.  The boundary
    # sweep and the fixed edge inputs also stop after the budget's seconds of their own running (see PhaseClock).
    FIXED_RETRIES = 2

    def explicit(self):
        """The call-site inputs; the first strong difference, if any (see explicit_candidates)."""
        return next(self.explicit_candidates(), None)

    def explicit_candidates(self):
        """The call-site inputs (at most 20, see infer.call_sites): each strong difference in turn.  It stops
        early after slow_limit inputs that ran past the time limit, or once the new version has hung enough;
        not on a clock, since each input is one the code itself passes."""
        slow = 0
        for spec in self.job.get("explicit", []):
            if self.hung_enough() or slow >= self.slow_limit():
                break
            try:
                call_input = literal_input(spec)
            except (ValueError, SyntaxError):
                continue
            record = self.run_one(call_input)
            slow += timed_out(record)
            if record["tier"] == "strong":
                if not doubtful(record):
                    yield call_input, record
                elif self.fallback is None:
                    self.fallback = self.aside(call_input, record)

    def sweep(self):
        """The fixed boundary inputs; the first strong difference, if any (see sweep_candidates)."""
        return next(self.sweep_candidates(), None)

    def sweep_candidates(self):
        """The fixed boundary inputs (see sweep_inputs): each strong difference in turn.  It stops early after
        slow_limit inputs that ran past the time limit, once the new version has hung enough, or after the
        budget's seconds of its own running (see PhaseClock), which code slow on every input (but within the
        time limit) would otherwise spend on the whole list once run goes on with it (see FIXED_RETRIES)."""
        if self.job.get("self"):
            return
        slow, clock = 0, PhaseClock(float(self.budget.get("seconds", 10)))
        for call_input in sweep_inputs(self.job["params"], self.job.get("seeds", {})):
            if clock.over() or self.hung_enough() or slow >= self.slow_limit():
                break
            record = self.run_one(call_input)
            slow += timed_out(record)
            self.counts["sweep_examples"] = self.counts.get("sweep_examples", 0) + 1
            if record["tier"] == "strong":
                if not doubtful(record):
                    clock.pause()
                    yield call_input, record
                    clock.resume()
                elif self.fallback is None:
                    self.fallback = self.aside(call_input, record)

    def edge_sweep(self):
        """The fixed edge cases; the first strong difference, if any (see edge_candidates)."""
        return next(self.edge_candidates(), None)

    def edge_candidates(self):
        """The fixed edge cases (see edge_sweep_inputs): each strong difference in turn.  A parameter whose
        edge value runs into the time limit (2**63 as a loop bound, say) is not swept further, and the sweep
        stops after the budget's seconds of its own running (not counting the confirmation of what it gave),
        so it cannot crowd out the rest."""
        if self.job.get("self"):
            return
        slow, clock = set(), PhaseClock(float(self.budget.get("seconds", 10)))
        for index, call_input in edge_sweep_inputs(self.job["params"], with_index=True):
            if index in slow:
                continue
            if clock.over() or self.hung_enough():
                break
            record = self.run_one(call_input)
            self.counts["edge_examples"] = self.counts.get("edge_examples", 0) + 1
            if timed_out(record):
                slow.add(index)
            if record["tier"] == "strong":
                if not doubtful(record):
                    clock.pause()
                    yield call_input, record
                    clock.resume()
                elif self.fallback is None:
                    self.fallback = self.aside(call_input, record)

    def hypothesis(self, edge=False, subtle=False):
        """Search for a strong difference.  Ordinary inputs first; edge cases (NaN, lone
        surrogates, control characters, huge integers) only in the second, smaller phase.
        In the first phase a difference that looked at a stand-in for missing code is
        kept aside and the search goes on for one that did not."""
        from hypothesis import HealthCheck, Phase, Verbosity, given, reject, settings, target
        from hypothesis import seed as fixed_seed
        from hypothesis.errors import Flaky, HypothesisException, Unsatisfiable
        from .strategies import input_strategy

        class Diverged(Exception):
            pass

        if self.hung_enough():
            return None, None
        start = time.monotonic()   # (building the strategy tries the patterns strings must match: its time counts)
        strategy = input_strategy(self.job["params"], self.job.get("self"), self.job.get("seeds", {}), edge=edge)
        found = []
        seconds = float(self.budget.get("seconds", 10))
        examples = int(self.budget.get("max_examples", 200))
        if edge:
            seconds *= 0.35
            examples = max(30, examples // 3)
        if subtle:   # a second, shorter pass that shrinks a subtle difference already seen
            seconds *= 0.3

        # Every input is aimed at running more of the changed lines, also once all of them have run and the score
        # is the same on almost every input.  Hypothesis's targeting phase then walks that flat score ((0, 1),
        # (0, 3), (0, 6) ...), and the walk reaches inputs fresh draws rarely give: an int 0 for a float parameter,
        # a padded ' 0', a negative year.  With ordinary inputs aimed only while some line had not run (revision
        # 15), one of the validation's planted changes and one hunt pair went unfound, and two planted changes
        # were found only on edge cases.  In the edge phase the walk's growing steps take a number far from where
        # it was drawn (a perfect square past 2**53, where a float square root is off by one).

        def prop(call_input):
            if time.monotonic() - start > seconds or self.hung_enough():
                reject()
            record = self.run_one(call_input)
            if edge:
                self.counts["edge_examples"] = self.counts.get("edge_examples", 0) + 1
            target(float(record["hits"]), label="changed lines reached")
            if record["tier"] == "strong" or (subtle and record["tier"] == "subtle" and not doubtful(record)):
                if doubtful(record) and not edge:
                    if self.fallback is None:
                        self.fallback = self.aside(call_input, record)
                    return
                found.append((call_input, record))
                raise Diverged(record["class"])

        test = fixed_seed(SEARCH_SEED)(settings(max_examples=examples, deadline=None, database=None,
                        derandomize=True, suppress_health_check=list(HealthCheck), verbosity=Verbosity.quiet,
                        phases=[Phase.explicit, Phase.generate, Phase.target, Phase.shrink],
                        report_multiple_bugs=False, print_blob=False)(given(strategy)(prop)))
        note = None
        try:
            test()
        except Diverged:
            pass
        except Flaky:
            note = "flaky: a difference did not repeat"
        except Unsatisfiable:
            note = "no input could be generated"
        except HypothesisException as error:
            note = f"search stopped: {describe(error)}"
        return (found[-1] if found else None), note

    def confirm(self, call_input, repeat=False, new_instance=False, before=None):
        """Re-run on fresh copies of both versions, three times: (stable, runs), with the (old, new, tier,
        kind) of each run.  The report is built from the first, so that it shows what a fresh start repeats
        rather than what the long-lived copies did after the search's earlier calls."""
        real = self.job.get("real_packages", [])
        outcomes, runs = [], []
        for attempt in range(3):
            old_world = World(self.job["old"], f"o{attempt}", real)
            new_world = World(self.job["new"], f"n{attempt}", real)
            control = World(self.job["old"], f"c{attempt}", real)
            old, new, tier, kind = judge(old_world, new_world, control, self.targets, call_input, self.timeout,
                                         fresh=self.fresh, repeat=repeat, new_instance=new_instance, before=before)
            outcomes.append(((tier, kind), (old.kind, repr(old.value), old.error), (new.kind, repr(new.value), new.error)))
            runs.append((old, new, tier, kind))
        stable = all(o == outcomes[0] for o in outcomes) and outcomes[0][0][0] in ("strong", "subtle")
        return stable, runs

    def settle(self, candidate, twice, history=None):
        """(candidate, confirmed, notes): confirm a candidate on fresh copies, and build its record from the
        first fresh run.  A difference the long-lived copies showed that a fresh start does not, or shows
        only in a weaker form, sends the search for the earlier call that brings it back: state kept between
        calls.  Not for a hang that the new version showed on some fresh copies and not others: that is
        chance or the machine's load, not an earlier call.  notes: "earlier", how many earlier inputs were
        tried, and for a hang that did not confirm, "reason", what the fresh copies did."""
        new_instance = bool(candidate[1].get("new_instance"))
        ok, runs = self.confirm(candidate[0], repeat=twice, new_instance=new_instance)
        first = runs[0]
        notes = {"earlier": 0}
        look = not twice and (not ok or (candidate[1]["tier"] == "strong" and first[2] != "strong"))
        if not ok and ran_past_limit(candidate[1]["old"], candidate[1]["new"]):
            notes["reason"] = hang_reason(runs)
            hung = sum(1 for _, new, _, _ in runs if new.kind == "timeout")
            if 0 < hung < len(runs):
                look = False
        if look:
            earlier, notes["earlier"] = self.after_earlier(candidate[0], accept=("strong",) if ok else ("strong", "subtle"),
                                                           history=history)
            if earlier is not None:
                return earlier, True, notes
        if ok:
            old, new, tier, kind = first
            return (candidate[0], dict(candidate[1], tier=tier, **{"class": kind}, old=old, new=new,
                                       reached=sorted(set(old.reached + new.reached))[:5])), True, notes
        return candidate, False, notes

    DEPTH_SHIFT = runtime.DEPTH_SHIFT   # frames less headroom, to see whether an outcome depends on how deep the stack lets code go

    def depth_dependent(self, call_input, repeat, record, before=None):
        """(depth, order): whether either version's outcome changes on fresh copies when the call has DEPTH_SHIFT
        frames less recursion headroom.  depth: it then depends on how deep the stack lets the code go (code that
        recurses until RecursionError and reports how far it got), which the checker's own frames can change too.
        order: an outcome changed only in the order of the items of its result or of what it left behind (see
        differs_only_in_order), which is not recursion: the fresh copies lay memory out another way, and a set of
        objects hashed by their identity (asyncio.wait's sets of tasks) is iterated in another order."""
        if {"timeout", "resources"} & {record["old"].kind, record["new"].kind}:
            return False, False
        real = self.job.get("real_packages", [])
        runtime.HEADROOM_SHIFT[0] = self.DEPTH_SHIFT
        try:
            old, new, _, _ = judge(World(self.job["old"], "od", real), World(self.job["new"], "nd", real),
                                   World(self.job["old"], "cd", real), self.targets, call_input, self.timeout, fresh=self.fresh,
                                   repeat=repeat, new_instance=bool(record.get("new_instance")), before=before)
        finally:
            runtime.HEADROOM_SHIFT[0] = 0
        depth = order = False
        for seen, shifted in ((record["old"], old), (record["new"], new)):
            if changed_with_depth(seen, shifted):
                if differs_only_in_order(seen, shifted):
                    order = True
                else:
                    depth = True
        return depth, order

    def cancel_dependent(self, call_input, repeat, record, before=None):
        """For an async function: (dependent, unchecked), whether the difference comes from the tasks still pending
        when the calls ended being cancelled, as asyncio.run cancels them (a task the old version started one await
        short of the line that differs).  When either version's run cancelled tasks, fresh copies run the input again
        with those tasks given time to finish first (see runtime.DRAIN), and drained_effect reads what that run
        gave."""
        if not self.targets["old"].get("coroutine") or not (record["old"].pending or record["new"].pending):
            return False, None
        real = self.job.get("real_packages", [])
        runtime.DRAIN[0] = True
        try:
            _, _, tier, kind = judge(World(self.job["old"], "oq", real), World(self.job["new"], "nq", real),
                                     World(self.job["old"], "cq", real), self.targets, call_input, self.timeout,
                                     fresh=self.fresh, repeat=repeat, new_instance=bool(record.get("new_instance")),
                                     before=before)
        finally:
            runtime.DRAIN[0] = False
        return drained_effect(tier, kind, record["tier"], record["class"])

    MAX_EARLIER = 24

    def after_earlier(self, call_input, accept=("strong",), history=None):
        """A difference the long-lived copies showed that fresh copies do not: look for one earlier
        input of the search after which the call differs in fresh copies (state kept on a class or
        in a module, such as a cache moved from the instance to the class).  history is the inputs
        those copies had run before it (default: the search's).  (found or None, how many earlier
        inputs it tried).  It gives up after two tries in which a call ran past the time limit: each
        costs the whole limit."""
        history = self.history if history is None else history

        def shared(item):   # how many argument values an earlier input has in common with this one
            pairs = list(zip(item.get("args", []), call_input.get("args", [])))
            pairs += [(v, call_input.get("kwargs", {}).get(k)) for k, v in item.get("kwargs", {}).items()]
            pairs.append((item.get("self"), call_input.get("self")))
            return sum(1 for a, b in pairs if a is not None and repr(a) == repr(b))
        # Earlier inputs that share argument values with this one first (a registry differs when one
        # name is registered twice), the most recent first among equals.
        order = sorted(range(len(history)), key=lambda i: (-shared(history[i]), -i))
        seen, tried, slow = set(), 0, 0
        for before in (history[i] for i in order):
            if before is call_input:
                continue
            key = repr(before)
            if key in seen:
                continue
            seen.add(key)
            tried += 1
            if tried > self.MAX_EARLIER:
                break
            interrupted = runtime.TIMED_OUT[0]
            old_world, new_world, control = self.fresh("old"), self.fresh("new"), self.fresh("old")
            _, _, tier, _ = judge(old_world, new_world, control, self.targets, call_input, self.timeout, before=before)
            if tier in accept:
                ok, runs = self.confirm(call_input, before=before)
                old, new, tier, kind = runs[0]
                if ok and tier in accept:
                    return (call_input, {"tier": tier, "class": kind, "old": old, "new": new, "hits": 0,
                                         "reached": sorted(set(old.reached + new.reached))[:5], "before": before}), tried
            if runtime.TIMED_OUT[0] != interrupted:
                slow += 1
                if slow >= 2:
                    break
        return None, min(tried, self.MAX_EARLIER)

    def repeated_calls(self):
        """The repeated calls; the first strong difference, if any (see repeated_candidates)."""
        return next(self.repeated_candidates(), None)

    def repeated_candidates(self):
        """Call each version twice on a few inputs that returned, changing the first result
        in between: a cache or a mutable default argument that hands every caller the
        same object makes the second call differ.  Each strong difference in turn."""
        chosen = sorted(self.repeatable, key=lambda item: (-item[0], item[1]))[:4]
        variants = (False, True) if self.job.get("self") else (False,)
        for _, _, call_input in chosen:
            for new_instance in variants:
                if self.hung_enough():
                    return
                old_world, new_world, control = self.fresh("old"), self.fresh("new"), self.fresh("old")
                old, new, tier, kind = judge(old_world, new_world, control, self.targets, call_input, self.timeout,
                                             repeat=True, new_instance=new_instance)
                self.counts["repeat_examples"] = self.counts.get("repeat_examples", 0) + 1
                if tier == "strong":
                    record = {"tier": tier, "class": kind, "old": old, "new": new, "hits": 0,
                              "reached": sorted(set(old.reached + new.reached))[:5], "new_instance": new_instance}
                    if doubtful(record):
                        continue
                    if ran_past_limit(old, new):   # the second call hung: kept aside, as in run_one
                        self.keep_hang(call_input, record, True)
                        continue
                    yield call_input, record

    def run(self):
        started = time.monotonic()
        problems = self.setup()
        self.load_seconds = round(time.monotonic() - started, 3)   # loading both versions' modules (bookkeeping only)
        result = {"load": {tag: {"failed": w.failures[:20], "stripped_decorators": w.stripped[:20], "stubbed": sorted(set(w.stubbed))[:30]}
                           for tag, w in (("old", self.old), ("new", self.new))}}
        load = self.load_difference()
        if load is not None and "shared" in load:
            # Both versions' programs fail alike when they are imported (LoadTwin): unknown, as for other load failures.
            reasons = [shared_load_reason(load["shared"], self.job["target_old"]["module"])] + problems
            result.update(status="unknown", reason="; ".join(reasons), shared_load_failures=load["shared"][:5])
            return self.finish(result, started)
        if load is not None:
            result["counterexample"] = load
            result["status"] = "counterexample" if load["stable"] else "unknown"
            if not load["stable"]:
                result["reason"] = "the new version failed to load once but not again (nondeterministic)"
            return self.finish(result, started)
        if problems:
            result.update(status="unknown", reason="; ".join(problems))
            return self.finish(result, started)
        notes = []
        unconfirmed = None
        hit, phase, repeat, stable = None, None, False, False

        def subtle_pass():
            if self.subtle_hit is None:
                return None
            shrunk, _ = self.hypothesis(subtle=True)
            if shrunk is not None and shrunk[1]["tier"] == "subtle" and shrunk[1]["class"] == self.subtle_hit[1]["class"]:
                return shrunk
            return self.subtle_hit

        def ordinary():
            found, note = self.hypothesis()
            notes.append(note)
            return found

        def edge():
            found, note = self.hypothesis(edge=True)
            notes.append(note)
            return found

        settled = set()

        def hangs(last):   # last: every kept hang not yet tried, those that looked at a stand-in included
            return [h for h in self.hangs if h[5] not in settled and (last or not doubtful(h[1]))]

        def fixed(candidates):   # a fixed phase: each call goes on from the input after the one it last gave
            return lambda: next(candidates, None)

        # Hangs the earlier phases kept aside (see keep_hang) come after every phase that looks for a plain
        # difference, and before the weaker ones: a difference only in type, order or sharing, or one that
        # looked at a stand-in; a hang that looked at a stand-in comes last.  Each is confirmed the way it
        # was found, in turn (twice=None marks a list of kept hangs).  The last field is how many more times
        # the phase goes on after a difference fresh copies did not repeat (see FIXED_RETRIES).
        retries = self.FIXED_RETRIES
        phases = [("explicit", fixed(self.explicit_candidates()), False, retries),
                  ("boundary sweep", fixed(self.sweep_candidates()), False, retries),
                  ("ordinary inputs", ordinary, False, 0),
                  ("repeated call", fixed(self.repeated_candidates()), True, retries),
                  ("edge inputs (fixed)", fixed(self.edge_candidates()), False, retries),
                  ("edge inputs", edge, False, 0),
                  ("ran past the time limit", lambda: hangs(last=False), None, 0),
                  ("ordinary inputs (== holds)", subtle_pass, False, 0),
                  ("ordinary inputs (looked at missing code or attributes)", lambda: self.fallback, False, 0),
                  ("ran past the time limit (looked at missing code or attributes)", lambda: hangs(last=True), None, 0)]
        unconfirmed_notes = {}
        seconds = float(self.budget.get("seconds", 10))
        for name, search, twice, more in phases:
            self.phase = name
            while True:
                found = search()
                if not found:
                    break
                if twice is None:
                    settled.update(h[5] for h in found)
                    entries = [((h[0], h[1]), h[2], h[3], h[4]) for h in found]
                else:
                    entries = [(found, name, twice, None)]
                for candidate, where, again, history in entries:
                    if history is None:
                        history = candidate[1].get("earlier")
                    candidate, ok, settle_notes = self.settle(candidate, again, history)
                    if ok:
                        hit, phase, repeat, stable = candidate, where, again, True
                        break
                    if unconfirmed is None:
                        unconfirmed, unconfirmed_notes = (candidate, where, again), settle_notes
                if stable or more <= 0 or time.monotonic() - started > seconds:
                    break
                more -= 1
            if stable:
                break
        if hit is None and unconfirmed is not None:
            (hit, phase, repeat), stable = unconfirmed, False
        note = next((n for n in notes if n), None)
        if note:
            result["note"] = note
        if hit is not None:
            result["counterexample"] = self.counterexample(hit[0], hit[1], phase, repeat, stable)
            if stable:
                self.ordinary_input(result, hit, phase, repeat, started)
            result["status"] = "counterexample" if stable else "unknown"
            if not stable:
                after = unconfirmed_notes.get("earlier", 0)
                where = (f"on fresh copies, alone or after one earlier call (of {after} tried)" if after else "on fresh copies")
                reason = unconfirmed_notes.get("reason")
                if reason and after:
                    reason += f" (one earlier call first, of {after} tried, did not change that)"
                result["reason"] = reason or (f"a difference was found but did not repeat {where} (it may depend on chance "
                                              "or on a longer history)")
        elif self.counts["same"] + self.counts["weak"] + self.counts["minor"] + self.counts["subtle"] == 0:
            result["status"] = "unknown"
            reasons = ", ".join(f"{k}: {v}" for k, v in sorted(self.excluded.items(), key=lambda kv: -kv[1])[:4])
            result["reason"] = f"no input ran to completion in both versions ({reasons or 'no inputs'})"
            if self.loop_refused and self.loop_refused == self.excluded.get("invalid/invalid", 0) == sum(self.excluded.values()):
                result["reason"] = (
                    "the call's arguments or instance could not be built on any input: a constructor runs an event "
                    "loop of its own (asyncio.run or run_until_complete), which Python refuses inside a running loop, "
                    "and an async function's arguments and instance are built inside the loop its call runs in, as a "
                    f"program builds them inside asyncio.run(main()) ({reasons})")
            elif self.excluded and set(self.excluded) <= set(STAND_IN_KINDS):
                result["reason"] = stand_in_reason(self.excluded, self.missed, self.refused)
            if self.refused_example:
                result["reason"] += f"; the sandbox refused {self.refused_example}"
            refused = [f"{tag} version, {r['module']} line {r['line']}: {r['refused'][0]}"
                       for tag, world in (("old", self.old), ("new", self.new)) for r in world.refused]
            if refused:
                result["reason"] += "; the sandbox refused something while loading the code (" + "; ".join(refused[:2]) + ")"
        elif self.counts["old_returned"] == 0:
            result["status"] = "unknown"
            result["reason"] = "the old version raised on every input, so the inputs may not be what the code expects"
        else:
            unreached = self.coverage.unreached_versions() if self.coverage.enabled else []
            if unreached:
                result["status"] = "unknown"
                aside = [f for f in unreached if self.coverage.aside[f] & self.coverage.countable(f)]
                if aside:
                    result["reason"] = (f"no compared input ran any changed line ({unreached_text(unreached)}); only inputs "
                                        f"set aside did ({unreached_text(aside)}), so the change was not exercised")
                else:
                    result["reason"] = f"no input ran any changed line ({unreached_text(unreached)}); the change was not exercised"
            else:
                result["status"] = "no_difference"
                if not self.coverage.enabled:
                    result["note"] = "line coverage unavailable on this Python; changed lines may not have run"
        return self.finish(result, started)

    def counterexample(self, call_input, record, phase, repeat, stable):
        """The counterexample a result reports for one input and its record (from the first fresh run, see settle):
        the call as a reader would write it, both outcomes, and what the grade reads (see engine.grade)."""
        name = self.targets["old"]["qualname"]
        call_text = call_src(name, call_input, self.old, self.access())
        if repeat:
            call_text = repeat_call_src(name, call_input, self.old, record["new"].between, self.access() == "await")
        before = record.get("before")
        if before is not None:
            call_text = f"{call_src(name, before, self.old, self.access())}; {call_text}  # the second call differs"
        old_summary, new_summary = self.outcomes(record)
        hang = ran_past_limit(record["old"], record["new"])
        deep, reordered = self.depth_dependent(call_input, repeat, record, before) if stable and not hang else (False, False)
        cancelled, cancel_unchecked = (self.cancel_dependent(call_input, repeat, record, before)
                                       if stable and not hang else (False, None))
        found = {
            "call": call_text,
            "class": record["class"],
            "difference": record["tier"],
            "hang": hang,
            "repeat": repeat,
            "new_instance": bool(record.get("new_instance")),
            "old": old_summary,
            "new": new_summary,
            "stable": stable,
            "phase": phase,
            "depth_dependent": deep,
            "order_unstable": reordered,
            "cancel_dependent": cancelled,
            "cancel_unchecked": cancel_unchecked,
            "reached_missing_code": record["reached"],
            "soft_missed": soft_misses(record["old"], record["new"])[:3],
            "cut_short": sorted({c for o in (record["old"], record["new"]) for c in getattr(o, "cut", ())})[:3],
            "raised_in_package": sorted({o.package for o in (record["old"], record["new"]) if getattr(o, "package", None)}),
            "refused_while_loading": self.refused_while_loading(),
            "input_notes": sorted(set(input_notes(call_input, self.job.get("params", []))
                                      + (input_notes(before, self.job.get("params", [])) if before is not None else []))),
            "input_kinds": self.input_kinds(call_input, before, phase),
            "old_raised_here": self.raised_here(record["old"]),
            "input": {"args": [to_src(a, self.old) for a in call_input["args"] if a is not OMIT],
                      "kwargs": {k: to_src(v, self.old) for k, v in call_input["kwargs"].items() if v is not OMIT},
                      "self": to_src(call_input["self"], self.old) if call_input.get("self") is not None else None},
        }
        if before is not None:
            found["before"] = {
                "args": [to_src(a, self.old) for a in before["args"] if a is not OMIT],
                "kwargs": {k: to_src(v, self.old) for k, v in before["kwargs"].items() if v is not OMIT},
                "self": to_src(before["self"], self.old) if before.get("self") is not None else None}
        return found

    # What a more ordinary input must share with the smallest one for the engine to show it (see ordinary_input): the
    # difference's class and tier, and everything a caveat of the grade reads from the counterexample.
    SAME_AS_SMALLEST = ("class", "difference", "hang", "repeat", "new_instance", "reached_missing_code", "soft_missed",
                        "cut_short", "raised_in_package", "input_notes", "depth_dependent", "order_unstable",
                        "cancel_dependent", "cancel_unchecked", "refused_while_loading", "input_kinds",
                        "old_raised_here")

    def ordinary_skip(self, counterexample, record, phase, started):
        """Why ordinary_input does not look for a more ordinary input, or None."""
        from . import ordinary
        if phase == "explicit":
            return "not tried: the input is one the code passes at a call site"
        if counterexample.get("hang"):
            return "not tried: the new version ran past the time limit"
        if record.get("before") is not None:
            return "not tried: the difference needs an earlier call"
        if time.monotonic() - started > self.process_limit() - ordinary.RESERVE:
            return "not tried: too little of the search process's time limit was left"
        return None

    def process_limit(self):
        """The time limit of the search's process, in seconds (engine.check_change gives it the sandbox as
        job["process_seconds"]): a process that runs past it is killed, and its result is lost."""
        return float(self.job.get("process_seconds") or float(self.budget.get("seconds", 10)) * 3 + 40)

    def ordinary_input(self, result, hit, phase, repeat, started):
        """After a difference is confirmed on fresh copies: look for a more ordinary input that shows it (see
        ordinary.py), so that a reader is not shown the emptiest input ('', {}, 0) where any input would do.  Each
        argument in turn takes the substitutes ordinary.substitutes makes for it, then all of them together (each
        argument's most ordinary kept substitute, and each argument's first, second and third), at most
        ordinary.MAX_CANDIDATES inputs and ordinary.SECONDS seconds in all.  Each runs on fresh copies of both
        versions and the control, as the search's inputs do (judge), and is kept when it gives the same tier and
        exactly the same class of difference, looks at the same stand-ins and keeps the same edge notes.  The kept
        inputs more ordinary than the smallest one (ordinary.score, ties broken by the order they were tried in, the
        smallest input winning a tie) are confirmed in that order, at most ordinary.CONFIRM of them, on three fresh
        copies (confirm), until one gives a counterexample that differs from the smallest one's in nothing the grade
        reads (SAME_AS_SMALLEST): result["ordinary_candidate"].  The engine confirms it with a repro script and shows
        it only if it then reproduces with the same tier, caveats and provenance (engine.show_ordinary).  What was
        tried is in result["ordinary_input"]."""
        from . import ordinary
        call_input, record = hit
        began = time.monotonic()
        stats = {"tried": 0, "kept": 0}
        result["ordinary_input"] = stats
        smallest = result["counterexample"]
        why = self.ordinary_skip(smallest, record, phase, started)
        params = self.job.get("params", [])
        every = ordinary.slots(call_input, params, self.job.get("self"))
        slots = [s for s in every if not ordinary.ordinary(s[1])]
        if why is None and not slots:
            why = "not tried: the call has no arguments" if not every else "not tried: the input is already ordinary"
        if why is not None:
            stats["outcome"] = why
            return
        base, notes = ordinary.score(call_input), input_notes(call_input, params)
        new_instance = bool(record.get("new_instance"))
        wanted = (record["tier"], record["class"], record["reached"], soft_misses(record["old"], record["new"])[:3])
        kept, done = [], {input_key(call_input): None}   # done: input key -> its kept entry, or None
        slowest = [0.0]   # the longest one input took to judge: confirming one takes about five times as long

        def attempt(changes, limit=ordinary.MAX_CANDIDATES):
            """(score, order, input) when the input with these changes is kept, else None."""
            candidate = ordinary.replace(call_input, changes)
            key = input_key(candidate)
            if key in done:
                return done[key]
            if stats["tried"] >= limit or time.monotonic() - began > ordinary.SECONDS:
                return None
            done[key] = None
            if input_notes(candidate, params) != notes:
                return None
            stats["tried"] += 1
            clock = time.monotonic()
            old, new, tier, kind = judge(self.fresh("old"), self.fresh("new"), self.fresh("old"), self.targets, candidate,
                                         self.timeout, fresh=self.fresh, repeat=repeat, new_instance=new_instance)
            slowest[0] = max(slowest[0], time.monotonic() - clock)
            got = (tier, kind, sorted(set(old.reached + new.reached))[:5], soft_misses(old, new)[:3])
            if got != wanted or ran_past_limit(old, new):
                return None
            done[key] = entry = (ordinary.score(candidate), stats["tried"], candidate)
            kept.append(entry)
            return entry

        best, options = {}, {}
        for key, value, spec in slots:   # one argument at a time
            options[key] = ordinary.substitutes(value, spec)
            for substitute in options[key]:
                entry = attempt({key: substitute}, ordinary.MAX_CANDIDATES - ordinary.TOGETHER)
                if entry is not None and (key not in best or entry[:2] < best[key][:2]):
                    best[key] = (entry[0], entry[1], substitute)
                if entry is not None and ordinary.ordinary(substitute):   # (no later one for it can be more ordinary)
                    break
        combined = None
        if len(best) >= 2:   # then all together: each argument's most ordinary kept substitute,
            combined = attempt({key: found[2] for key, found in best.items()})
        for k in range(3):   # and each argument's first, second and third substitute
            changes = {key: subs[k] for key, subs in options.items() if len(subs) > k}
            if len(changes) >= 2:
                attempt(changes)
        if len(best) >= 3 and combined is None:   # the best ones added one argument at a time, while they keep it
            gathered = {}
            for key, _, _ in slots:
                if key in best:
                    trial = dict(gathered)
                    trial[key] = best[key][2]
                    if attempt(trial) is not None:
                        gathered = trial
        stats["kept"] = len(kept)
        better = sorted((entry for entry in kept if entry[0] < base), key=lambda entry: entry[:2])
        if not stats["tried"]:
            stats["outcome"] = "no more ordinary input of the same kinds to try"
        elif not kept:
            stats["outcome"] = "no other input tried showed the same difference"
        elif not better:
            stats["outcome"] = "no input tried that showed the same difference was more ordinary"
        else:
            stats["outcome"] = "no more ordinary input was confirmed on fresh copies"
        deadline = started + self.process_limit() - ordinary.RESERVE / 3   # (what is left: finish and the result)
        for score, _, candidate in better[:ordinary.CONFIRM]:
            if time.monotonic() + 6 * slowest[0] > deadline:   # (three fresh runs, the depth and cancel checks)
                stats["outcome"] = "no more ordinary input was confirmed: too little of the search process's time limit was left"
                break
            ok, runs = self.confirm(candidate, repeat=repeat, new_instance=new_instance)
            old, new, tier, kind = runs[0]
            if not ok or (tier, kind) != (record["tier"], record["class"]):
                continue
            found = self.counterexample(candidate, dict(record, tier=tier, **{"class": kind}, old=old, new=new,
                                                        reached=sorted(set(old.reached + new.reached))[:5]),
                                        phase, repeat, True)
            if any(found.get(field) != smallest.get(field) for field in self.SAME_AS_SMALLEST):
                continue
            result["ordinary_candidate"] = found
            stats.update(outcome="found", score={"smallest": list(base), "found": list(score)})
            break
        stats["seconds"] = round(time.monotonic() - began, 3)

    def finish(self, result, started):
        result["load_seconds"] = getattr(self, "load_seconds", None)
        if runtime.PACKAGES["installed"]:
            # At the end, not after loading: a function may import a package only when it is called.
            worlds = [w for w in (getattr(self, "old", None), getattr(self, "new", None)) if w is not None]
            result["packages"] = runtime.package_report([name for w in worlds for name in w.stubbed] + self.retired)
        result["counts"] = self.counts
        result["excluded"] = self.excluded
        if self.missed:
            result["missed_attributes"] = sorted(self.missed, key=lambda name: (-self.missed[name], name))[:5]
        if self.refused:
            result["stand_in_operations"] = sorted(self.refused, key=lambda name: (-self.refused[name], name))[:5]
        if self.soft and result.get("status") == "no_difference":
            names = ", ".join(sorted(self.soft, key=lambda name: (-self.soft[name], name))[:3])
            result.setdefault("notes", []).append(
                f"on {max(self.soft.values())} of the compared inputs the new version looked for attributes the generated "
                f"objects lack ({names}) and used its own fallback; real objects may have them")
        result["weak"] = self.weak
        result["minor"] = self.minor
        result["subtle"] = self.subtle
        result["coverage"] = self.coverage.report() if hasattr(self, "coverage") else {}
        result["monitored"] = runtime.MONITOR[0]   # the repro script monitors its runs the same way
        result["seconds"] = round(time.monotonic() - started, 3)
        return result


# The random seed of the generated-input phases.  Under derandomize alone, Hypothesis derives it from the
# source text of the property function (prop, in Search.hypothesis): any change to that function's code
# (comments and blank lines aside) changed the seed, and with it the inputs the search tried after the
# first, simplest one.  This is the seed it derived from that function before the seed was fixed (the
# same on Python 3.12 and 3.13), so the search tries the inputs the published validation runs used.
SEARCH_SEED = int("ac0dc20a31ec71ff0b53887498bba39f60f0e561fbf782fd372f1df21e1327fc"
                  "d6b676c9797c02a5e76c82b4c2bf8fbe", 16)
RECURSION_LIMIT = 4000   # the checker's own; each call under test sets its own (see runtime.CALL_HEADROOM)
STACK_BYTES = 64 << 20   # the main thread's stack (see raise_stack); the repro script asks for the same
THREAD_STACK = 32 << 20   # bytes, for threads the code under test starts: room for the call's recursion headroom through C code


def raise_stack():
    """Let the main thread's stack grow to STACK_BYTES (or the hard limit, if lower), so that the recursion
    limit comes first even in recursion through C code with large frames (list.sort calling a Python __lt__
    takes about 3 KB a level, more than the usual 8 MB holds for 4000 frames): a RecursionError, where the
    process would otherwise crash.  Raised after start-up, not before the process starts: Linux checks the
    limit as the stack grows, while the C library sizes the stacks of new threads from the limit it saw at
    start-up, so the threads C extensions start (one per core, in some numeric libraries) keep their usual
    size within the process's memory limit."""
    try:
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_STACK)
        stack = STACK_BYTES if hard == resource.RLIM_INFINITY else min(STACK_BYTES, hard)
        if soft != resource.RLIM_INFINITY and soft < stack:
            resource.setrlimit(resource.RLIMIT_STACK, (stack, hard))
    except (ImportError, ValueError, OSError):
        pass


def no_local_constants():
    """Keep the search a function of the job alone.  Hypothesis (6.131 and later) also draws literal
    constants it finds in the source of every module loaded in the process that is outside
    site-packages and the standard library.  Here those are the checker's own modules when it runs
    from a checkout, so the inputs tried would change with any edit to the checker, and differ between
    a checkout and an installed copy.  The code under test's own constants reach the search through
    the job's seeds."""
    try:
        from hypothesis.internal.conjecture import providers
    except Exception:   # a private module: absent or changed in another Hypothesis version
        return
    if callable(getattr(providers, "_get_local_constants", None)) and hasattr(providers, "Constants"):
        empty = providers.Constants()
        providers._get_local_constants = lambda: empty


def no_gc_timing():
    """Keep Hypothesis's garbage-collector timing out of the calls under test.  Hypothesis times collections
    with a callback it adds to gc.callbacks when first asked; that callback then runs inside the calls, a
    frame below the code's deepest one, and a time limit could interrupt it there, where Python cannot raise
    the interruption (see runtime.quiet_unraisable).  The checker sets no deadline, so the timing is not
    needed, and a repro script, which does not load Hypothesis, has no such callback either."""
    try:
        from hypothesis.internal.conjecture import junkdrawer
    except Exception:   # a private module: absent or changed in another Hypothesis version
        return
    if hasattr(junkdrawer, "_gc_initialized") and not junkdrawer._gc_initialized:
        junkdrawer._gc_initialized = True


def guessed_imports(job, result):
    """Record in `result` which packages installed on a guess the job's modules came from, at its end, after both
    versions and the control copies ran: "guessed_imports", {project: [modules]} (guessed.attribute, with the table
    the job carries), or, if the snapshot failed, "guessed_imports_error"."""
    from . import guessed
    try:
        files = runtime.module_files([*guessed.folders(job["guessed"]), *(job.get("sys_path") or ())])
        result["guessed_imports"] = guessed.attribute(files, job["guessed"])
    except Exception as error:   # the result must still be written; the engine treats this as unknown
        result.pop("guessed_imports", None)
        result["guessed_imports_error"] = describe(error)[:200]


def main():
    job = json.loads(sys.stdin.read())
    runtime.configure_packages(job)
    if job.get("guessed"):
        from . import guessed  # noqa: F401  (loaded now, before the audit hook and the code under test)
    results = os.fdopen(os.dup(1), "w")
    null = os.open(os.devnull, os.O_WRONLY)
    os.dup2(null, 1)
    os.dup2(null, 2)
    sys.stdout = open(os.devnull, "w")
    sys.stderr = sys.stdout
    sys.setrecursionlimit(RECURSION_LIMIT)
    threading.stack_size(THREAD_STACK)
    raise_stack()   # before the audit hook, which refuses resource.setrlimit to the code under test
    runtime.guard_signals()   # the time limits keep SIGALRM and the real-time timer to themselves
    runtime.pad_threads()   # a thread the code starts has the call's recursion headroom
    runtime.watch_thread_starts()   # and one a resource limit keeps from starting sets the call aside (runtime.lacked)
    if hasattr(sys, "set_int_max_str_digits"):
        sys.set_int_max_str_digits(0)   # results may be huge integers; printing them must not fail
    # Hypothesis is imported before the audit hook is installed, and after stdout is redirected:
    # a plugin that prints when it is imported must not reach the results pipe.
    import hypothesis  # noqa: F401
    no_local_constants()
    no_gc_timing()
    from . import strategies  # noqa: F401
    if job["target_old"].get("coroutine"):
        import asyncio  # noqa: F401  (the event loops of the calls, see runtime.CoroutineRun: loaded once, here)
    runtime.freeze_checker()   # the checker's own objects, before any module of the code under test loads
    if job.get("sandbox", True):
        if PRIVATE:
            # The temporary folder, found now: code that only asks for it (tempfile.gettempdir()) then gets it, rather
            # than a refusal of the test file Python writes there to find it.  The repro script does the same.
            tempfile.gettempdir()
        sys.addaudithook(audit)
    try:
        result = Search(job).run()
    except BaseException as error:  # the harness itself failed
        result = {"status": "unknown", "reason": f"checker error: {describe(error)}"}
    if job.get("guessed"):
        guessed_imports(job, result)
    results.write(json.dumps(result, default=repr))
    results.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
