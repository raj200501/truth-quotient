"""Loading slices and calling functions inside the sandbox process.

Each version of the code (old, new) gets its own World: its own module objects,
built statement by statement from the slice, with a private import function.
Nothing is shared between the two versions except the standard library and, with packages
"installed", the installed packages imported for real.
"""
import ast
import builtins
import collections
import contextlib
import contextvars
import copy
import dataclasses
import datetime
import decimal
import dis
import enum
import errno
import fractions
import functools
import gc
import hashlib
import heapq
import importlib
import importlib.machinery
import importlib.util
import inspect
import io
import itertools
import logging
import math
import operator
import os
import pathlib
import random
import re
import signal
import sys
import threading
import time
import types
import uuid
import warnings
import weakref

from . import astutil
from .stubs import REACHED, Stub, StubBase, StubMeta, StubTouched, TOUCHED, exception_types, is_stub, stub_name

FUTURE_ANNOTATIONS = 0x1000000  # __future__.annotations.compiler_flag
SANDBOX_BLOCKS = []
TIMED_OUT = [0]   # calls the time limit (or a resource limit) interrupted, so far: a copy one ran in may be left half-changed
LACKED = [0]      # errors of a resource limit so far, wherever the code caught them (see lacked and note_lack)
LACK = [None]     # what the last of them lacked

# Installed packages.  By default every package outside the standard library is a stand-in.  With
# packages "installed", one this interpreter can find is imported for real, once per process, and the
# versions in that process share it as they share the standard library.  One that cannot be imported
# inside the sandbox (it writes outside the private temporary folders, opens a socket, needs more memory)
# gets a stand-in instead.  The repository's own top-level names are never imported for real: its modules
# always come from the version under test, never from a copy installed in site-packages.
PACKAGES = {"installed": False, "repo": frozenset()}
PACKAGE_USED = set()      # top-level names imported for real
PACKAGE_FAILED = {}       # top-level name -> why importing it for real failed
_PACKAGE_FOUND = {}       # top-level name -> whether this interpreter can find it
IMPORT_SECONDS = 60.0     # the first import of a package has its own time limit, outside the call's


class _ImportTimeout(BaseException):
    pass


def _first_import(name):
    """Import `name` (a package, or a module of one) for the first time, as the checker's doing rather
    than the code's.  The call's own timer is paused meanwhile (a package that takes seconds to import
    is not a slow function) and the import has its own limit.  What it prints goes nowhere: a warning
    printed only by whichever version happened to import the package first would look like a
    difference between the versions.  And it runs in a context of its own, so that a package which
    sets the decimal context (or another context variable) when imported cannot change one version's
    arithmetic and not the other's."""
    sink = io.StringIO()

    def load():
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            builtins.__import__(name, None, None, (), 0)

    if threading.current_thread() is not threading.main_thread():
        contextvars.Context().run(load)
        return

    def fire(signum, frame):
        raise _ImportTimeout(f"importing it took longer than {IMPORT_SECONDS:.0f}s")

    began = time.monotonic()
    paused = _setitimer(signal.ITIMER_REAL, 0)
    handler = _set_handler(signal.SIGALRM, fire)
    _setitimer(signal.ITIMER_REAL, IMPORT_SECONDS)
    try:
        contextvars.Context().run(load)
    finally:
        _setitimer(signal.ITIMER_REAL, 0)
        _set_handler(signal.SIGALRM, handler)
        if _LIMITS and _LIMITS[-1].deadline != math.inf:   # the call's time stood still meanwhile
            _LIMITS[-1].deadline += time.monotonic() - began
        if paused[0] > 0:
            _setitimer(signal.ITIMER_REAL, *paused)


def _failed(name):
    """Whether `name`, or a package it is part of, could not be imported in the sandbox."""
    parts = name.split(".")
    return any(".".join(parts[:i]) in PACKAGE_FAILED for i in range(1, len(parts) + 1))


def _import_first(name):
    """Import `name` for the first time (see _first_import); True when it imported.  When it cannot be
    imported in the sandbox (it writes outside the private temporary folders, opens a socket, needs
    settings, takes too long), the first part of it that failed is recorded in PACKAGE_FAILED, so that
    the code gets a stand-in for it, and the result is False.  A module of an installed package that
    does not exist at all raises ModuleNotFoundError, as it would anywhere: that is the code's own business."""
    blocks = len(SANDBOX_BLOCKS)
    try:
        _first_import(name)
        return True
    except (Exception, _ImportTimeout) as error:
        parts = name.split(".")
        prefixes = [".".join(parts[:i]) for i in range(1, len(parts) + 1)]
        failed = next((p for p in prefixes if p not in sys.modules), name)
        if isinstance(error, ModuleNotFoundError) and error.name == failed and "." in failed:
            raise
        PACKAGE_FAILED[failed] = f"{type(error).__name__}: {error}"[:200]
        for module in [n for n in sys.modules if n == failed or n.startswith(failed + ".")]:
            del sys.modules[module]
        return False
    finally:
        # The import was the checker's doing, not the code's: what the sandbox refused during it
        # (a cache file the package then did without) says nothing about the code under test.
        del SANDBOX_BLOCKS[blocks:]


def configure_packages(settings):
    """Apply a job's package settings: {"packages": "installed", "repo_tops": [...], "sys_path": [...]}."""
    PACKAGES["installed"] = settings.get("packages") == "installed"
    PACKAGES["repo"] = frozenset(settings.get("repo_tops") or ())
    for entry in settings.get("sys_path") or ():
        if entry and entry not in sys.path:
            sys.path.append(entry)


def package_report(stubbed=()):
    """What ran for real and what failed to import; and the project's own top-level names that got a
    stand-in (`stubbed`: a module of the project the checker could not find among its files, such as
    a compiled extension or a generated file), so that a report does not call them uninstalled."""
    report = {"used": sorted(PACKAGE_USED), "failed": dict(sorted(PACKAGE_FAILED.items()))}
    own = sorted({name for name in stubbed if name.split(".")[0] in PACKAGES["repo"]})
    if own:
        report["project"] = own
    return report


_MODULE_NAMESPACE = types.ModuleType.__dict__["__dict__"]   # a module's own namespace, whatever its class defines


def _stand_in_kind(kind):
    """Whether objects of class `kind` are stand-ins (StandIn, a stub, a class made from an unavailable base).  By
    issubclass on the class alone, which reads the classes' own C-level order and asks no object anything."""
    return issubclass(kind, (Stub, StubBase, StandIn))


def _module_file(module):
    """The file a module was loaded from, or None: its __file__, else its spec's origin when that is a path.  Read
    without running any code of the object's or of its class: from a module's own namespace (through ModuleType's own
    __dict__, so that neither a module __getattr__ nor a module class's __getattribute__, as a module that
    importlib.util.LazyLoader has not loaded yet defines, is asked), or with inspect.getattr_static for an object in
    sys.modules that is no module.  What the object is, is told by type() and issubclass, never isinstance, which asks
    an object that is not of the class for its __class__ (a StandIn answers with a method of its own).  A stand-in, or
    a class made from one, is no package's module: None, without a look at it."""
    kind = type(module)
    if _stand_in_kind(kind) or (issubclass(kind, type) and _stand_in_kind(module)):
        return None
    if issubclass(kind, types.ModuleType):
        namespace = _MODULE_NAMESPACE.__get__(module)
        file, spec = dict.get(namespace, "__file__"), dict.get(namespace, "__spec__")
    else:
        file, spec = inspect.getattr_static(module, "__file__", None), None
    if type(file) is not str and type(spec) is importlib.machinery.ModuleSpec:
        file = dict.get(vars(spec), "origin")
    return file if type(file) is str and os.path.isabs(file) else None


def module_files(folders):
    """{module name: the real path of its file} for each module in sys.modules whose file (see _module_file) is
    inside one of `folders` (package folders).  A namespace package has no file; its loaded submodules count with
    theirs.  The snapshot taken at the end of a search (child.main) and of each run of a repro script (repro.py),
    from which guessed.attribute tells whether the run imported a package installed on a guess.  No code of a module,
    or of an object put in sys.modules, runs (see _module_file): a stand-in is never counted, nor asked anything."""
    roots = set()
    for folder in folders or ():
        if type(folder) is str and os.path.isabs(folder):
            roots.update((os.path.normpath(folder) + os.sep, os.path.realpath(folder) + os.sep))
    out = {}
    if not roots:
        return out
    roots = tuple(sorted(roots))
    for name, module in sys.modules.copy().items():
        if type(name) is not str:   # (a key of another class could run code of its own when hashed again)
            continue
        try:
            file = _module_file(module)
        except Exception:   # an object in sys.modules that cannot be read without running its code
            continue
        if file is None:
            continue
        normal = os.path.normpath(file)
        if normal.startswith(roots):
            out[name] = os.path.realpath(normal)
    return out


class CallTimeout(BaseException):
    pass


class Construct:
    """An instance of a class of the code under test, built separately in each version."""

    def __init__(self, module, qualname, args=(), kwargs=None):
        self.module = module
        self.qualname = qualname
        self.args = tuple(args)
        self.kwargs = dict(kwargs or {})

    def __repr__(self):
        return f"Construct({self.qualname}, {self.args!r}, {self.kwargs!r})"


class EnumPick:
    """A member of an enumeration of the code under test, picked by position."""

    def __init__(self, module, qualname, index):
        self.module = module
        self.qualname = qualname
        self.index = index

    def __repr__(self):
        return f"EnumPick({self.qualname}, {self.index})"


class Seeded:
    """A random.Random seeded with `seed` (an input for parameters typed random.Random)."""

    def __init__(self, seed):
        self.seed = seed

    def __repr__(self):
        return f"random.Random({self.seed})"


class OneShot:
    """An iterator argument: a generator over these items, made afresh in each version."""

    def __init__(self, items):
        self.items = list(items)

    def __repr__(self):
        return f"OneShot({self.items!r})"


def _one_shot(items):
    yield from items


# What the code under test did with the objects built from usage (StandIn), in the current call (see _run_call).
MISSES = []   # attributes it looked for on one, or on its class, and did not find (each name once)
USES = []     # operations only an object's class defines that it used on one (len(), str(), ==: see StandIn)
RECORDING = [0]   # above 0 while code under test runs: the checker's own looks at a StandIn are not noted
REFUSALS = collections.deque(maxlen=32)   # (exception, operation): what a StandIn's operations raised lately
ESCAPED = []   # stand_in_error of the errors of a StandIn's doing that the code did not handle (see note_escape)


def recorded(function, /, *args, **kwargs):
    """function(*args, **kwargs) run as code under test: what it looks for in vain on a StandIn, and the operations
    it uses on one, are noted (see StandIn)."""
    RECORDING[0] += 1
    try:
        return function(*args, **kwargs)
    finally:
        RECORDING[0] -= 1


def _missed(name):
    if RECORDING[0] and name not in MISSES:
        MISSES.append(name)


def _used(operation):
    if RECORDING[0] and operation not in USES:
        USES.append(operation)


def _with(obj):
    with obj:
        pass


def _refusal(action):
    """(class, args) of the exception a types.SimpleNamespace raises for an operation (a TypeError, but for `with`
    before Python 3.12, an AttributeError): a StandIn raises the same."""
    try:
        action(types.SimpleNamespace())
    except Exception as error:
        return type(error), error.args
    return TypeError, ("unsupported operation",)


_REFUSED = {operation: _refusal(action) for operation, action in (
    ("len()", len), ("iter()", iter), ("reversed()", reversed), ("in", lambda o: operator.contains(o, 0)),
    ("[]", lambda o: operator.getitem(o, 0)), ("[] =", lambda o: operator.setitem(o, 0, 0)),
    ("del []", lambda o: operator.delitem(o, 0)), ("hash()", hash), ("unary -", operator.neg), ("unary +", operator.pos),
    ("~", operator.invert), ("abs()", abs), ("int()", int), ("float()", float), ("complex()", complex),
    ("an integer (__index__)", operator.index), ("round()", round), ("math.trunc()", math.trunc),
    ("math.floor()", math.floor), ("math.ceil()", math.ceil), ("bytes()", bytes),
    ("format()", lambda o: format(o, "x")), ("with", _with))}


def _refuse(operation):
    """Raise what a types.SimpleNamespace raises for `operation`, noting it as used, and the exception as the
    StandIn's (see stand_in_error)."""
    _used(operation)
    kind, args = _REFUSED[operation]
    error = kind(*args)
    if RECORDING[0]:
        REFUSALS.append((error, operation))
    raise error


def _operator(symbol, reflected=False):
    """A binary operator's method: noted, then NotImplemented, as a types.SimpleNamespace has none (Python then
    tries the other operand, and raises a TypeError that names the StandIn's class, 'SimpleNamespace')."""
    def method(self, other, *modulo):
        _used(symbol)
        return NotImplemented
    method.__name__ = f"__{'r' if reflected else ''}{symbol}__"
    return method


class _StandInClass(type):
    """The class of StandIn: an attribute looked for on the class itself (getattr(type(obj), "area", None)) and not
    found is noted, as one looked for on the object is.  Its __mro__, as Python code reads it, is a
    types.SimpleNamespace's: an abstract base class asks whether a class's own methods make it iterable, sized or
    hashable by looking through it (collections.abc), and the methods StandIn has only to see those operations
    must not answer yes (Python itself goes by the real one)."""

    def __getattr__(cls, name):   # only after the usual lookup has failed
        _missed(name)
        raise AttributeError(f"type object 'types.SimpleNamespace' has no attribute {name!r}", name=name, obj=cls)

    __mro__ = property(lambda cls: types.SimpleNamespace.__mro__)


# StandIn: an object built from what the old version reads of a parameter (see infer.usage_spec), a
# types.SimpleNamespace that holds only those attributes.  Real objects of that kind may have more attributes, and a
# class of their own that defines what len(), str(), ==, iteration, isinstance and the operators do with them, so
# while code under test runs (see recorded) it notes each attribute looked for and not found (an AttributeError,
# hasattr, getattr with a default, on it or on its class) in MISSES, and each such operation used on it in USES,
# then behaves exactly as a types.SimpleNamespace: the same text, truthiness and equality, the same exception where
# a types.SimpleNamespace raises one, and the same answer to hasattr for the methods it has only to see these
# operations.  A difference that may rest on what it lacks is set aside, or graded with a caveat (see
# child.compare).  Not seen: what Python finds without asking the object (type(obj) and what its class says of
# itself, inspect.getattr_static, which runtime_checkable protocols use for their members on Python 3.12 and
# later, an abstract base class's look at the class's methods), and a weak reference or a call, which Python
# refuses before any method of it runs; an error of those is still known by its message, which names the class
# as 'SimpleNamespace' where a real one is 'types.SimpleNamespace' (see stand_in_error).  It prints and pickles as
# a types.SimpleNamespace, and the inputs and repro scripts write it as one: World.materialize makes every
# types.SimpleNamespace input a StandIn in its copy.
class StandIn(types.SimpleNamespace, metaclass=_StandInClass):
    __slots__ = ()   # (no weak references, as a types.SimpleNamespace)

    def __getattribute__(self, name):
        if name in _HIDDEN:   # a method only here to see an operation: looked for as an attribute, it is not there
            if name == "__hash__":   # (a types.SimpleNamespace has __hash__ = None)
                _used("hash()")
                return None
            raise AttributeError(name)   # (Python then asks __getattr__, which notes it)
        return object.__getattribute__(self, name)

    def __getattr__(self, name):   # only after the usual lookup has failed
        _missed(name)
        raise AttributeError(f"'types.SimpleNamespace' object has no attribute {name!r}", name=name, obj=self)

    def __delattr__(self, name):
        try:
            super().__delattr__(name)
        except AttributeError:
            _missed(name)
            raise AttributeError(f"'types.SimpleNamespace' object has no attribute {name!r}", name=name, obj=self) from None

    def __repr__(self):
        _used("repr()")
        return _stand_in_text(self)

    def __str__(self):
        _used("str()")
        return _stand_in_text(self)

    def __format__(self, spec):
        if spec:
            _refuse("format()")
        _used("format()")
        return _stand_in_text(self)

    def __bool__(self):
        _used("bool()")
        return True

    def __eq__(self, other):
        _used("==")
        return types.SimpleNamespace.__eq__(self, other)

    def __ne__(self, other):
        _used("!=")
        return types.SimpleNamespace.__ne__(self, other)

    def __lt__(self, other):
        return _ordered(self, other, "<", types.SimpleNamespace.__lt__)

    def __le__(self, other):
        return _ordered(self, other, "<=", types.SimpleNamespace.__le__)

    def __gt__(self, other):
        return _ordered(self, other, ">", types.SimpleNamespace.__gt__)

    def __ge__(self, other):
        return _ordered(self, other, ">=", types.SimpleNamespace.__ge__)

    def __hash__(self):
        _refuse("hash()")

    def __len__(self):
        _refuse("len()")

    def __iter__(self):
        _refuse("iter()")

    def __reversed__(self):
        _refuse("reversed()")

    def __contains__(self, item):
        _refuse("in")

    def __getitem__(self, key):
        _refuse("[]")

    def __setitem__(self, key, value):
        _refuse("[] =")

    def __delitem__(self, key):
        _refuse("del []")

    def __neg__(self):
        _refuse("unary -")

    def __pos__(self):
        _refuse("unary +")

    def __invert__(self):
        _refuse("~")

    def __abs__(self):
        _refuse("abs()")

    def __int__(self):
        _refuse("int()")

    def __float__(self):
        _refuse("float()")

    def __complex__(self):
        _refuse("complex()")

    def __index__(self):
        _refuse("an integer (__index__)")

    def __round__(self, digits=None):
        _refuse("round()")

    def __trunc__(self):
        _refuse("math.trunc()")

    def __floor__(self):
        _refuse("math.floor()")

    def __ceil__(self):
        _refuse("math.ceil()")

    def __bytes__(self):
        _refuse("bytes()")

    def __enter__(self):
        _refuse("with")

    def __exit__(self, *exception):
        _refuse("with")

    def __dir__(self):   # a types.SimpleNamespace's: its own attributes and its class's
        _used("dir()")
        return sorted(set(object.__getattribute__(self, "__dict__")) | set(dir(types.SimpleNamespace)))

    # isinstance looks the class up here when the object's own type is not the one asked about (an abstract base
    # class, a protocol, a class of the code under test), and so does code that reads obj.__class__.
    __class__ = property(lambda self: _stand_in_class(self), lambda self, cls: _OBJECT_CLASS.__set__(self, cls))

    # Copies are stand-ins too, made without looking up attributes the object lacks (copy and pickle look for
    # __deepcopy__ and __setstate__ on the object itself, which would count as misses).
    def __copy__(self):
        return _stand_in(dict(vars(self)))

    def __deepcopy__(self, memo):
        clone = StandIn()
        memo[id(self)] = clone
        for key, value in list(vars(self).items()):
            vars(clone)[key] = copy.deepcopy(value, memo)
        return clone

    def __reduce__(self):
        return _stand_in, (dict(vars(self)),)


_OBJECT_CLASS = object.__dict__["__class__"]


def _ordered(left, right, symbol, compare):
    """An ordering of a StandIn, noted: a types.SimpleNamespace's (two of them compare their attribute dicts,
    which raises a TypeError, the StandIn's doing; anything else is NotImplemented)."""
    _used(symbol)
    try:
        return compare(left, right)
    except TypeError as error:
        if RECORDING[0]:
            REFUSALS.append((error, symbol))
        raise


def _stand_in_class(stand_in):
    _used("isinstance() or __class__")
    return type(stand_in)


def _stand_in_text(stand_in):
    """What a types.SimpleNamespace's repr gives: namespace(width=2, height=3)."""
    if id(stand_in) in _IN_REPR:
        return "namespace(...)"
    _IN_REPR.add(id(stand_in))
    try:
        return "namespace(" + ", ".join(f"{k}={v!r}" for k, v in vars(stand_in).items()) + ")"
    finally:
        _IN_REPR.discard(id(stand_in))


for _symbol, _name in (("+", "add"), ("-", "sub"), ("*", "mul"), ("@", "matmul"), ("/", "truediv"), ("//", "floordiv"),
                       ("%", "mod"), ("divmod()", "divmod"), ("**", "pow"), ("<<", "lshift"), (">>", "rshift"),
                       ("&", "and"), ("^", "xor"), ("|", "or")):
    setattr(StandIn, f"__{_name}__", _operator(_symbol))
    setattr(StandIn, f"__r{_name}__", _operator(_symbol, reflected=True))
if hasattr(types.SimpleNamespace, "__replace__"):   # copy.replace (Python 3.13): what a SimpleNamespace does, noted
    def _replace(self, **changes):
        _used("copy.replace()")
        return types.SimpleNamespace.__replace__(self, **changes)
    StandIn.__replace__ = _replace
StandIn.__module__, StandIn.__qualname__, StandIn.__name__ = "types", "SimpleNamespace", "SimpleNamespace"
StandIn.__doc__ = types.SimpleNamespace.__doc__
# The methods a types.SimpleNamespace does not have, which StandIn has only to see the operations (copies aside:
# copy.deepcopy looks for __deepcopy__ on the object): hasattr says they are not there (see __getattribute__).
_PLAIN = types.SimpleNamespace()
_HIDDEN = frozenset(name for name in vars(StandIn) if not hasattr(_PLAIN, name)) - {"__copy__", "__deepcopy__"} | {"__hash__"}
_IN_REPR = set()   # ids of the stand-ins whose repr is being written (a stand-in that holds itself prints namespace(...))
# A message Python wrote for a StandIn: it names the class 'SimpleNamespace' (a real one's says 'types.SimpleNamespace').
_PYTHON_REFUSED = re.compile(r"'SimpleNamespace'|\bnot SimpleNamespace\b")


def stand_in_error(error):
    """(kind, what) when an exception is a StandIn's doing, else None: ("attribute", name) for an attribute it, or
    its class, lacks; ("operation", name) for an operation it refused as a types.SimpleNamespace does, or one
    Python refused it before any of its methods ran (a call, a weak reference, an operator neither operand
    defines), known by the message, which names its class as 'SimpleNamespace' (looked for only in a process that
    has made a StandIn)."""
    if isinstance(error, AttributeError):
        holder = getattr(error, "obj", None)
        if holder is StandIn or type(holder) is StandIn:
            return "attribute", getattr(error, "name", None) or "?"
    for refused, operation in REFUSALS:
        if refused is error:
            return "operation", operation
    if type(error) is TypeError and _MADE[0]:
        try:
            text = str(error)
        except Exception:
            return None
        if _PYTHON_REFUSED.search(text):
            return "operation", ("a call" if "not callable" in text else "a weak reference" if "weak reference" in text
                                 else "an operator" if "operand" in text or "not supported between" in text else "an operation")
    return None


def note_escape(error):
    """An error the checker caught while it read a call's result (a getter, a returned iterator, a returned
    function, a context manager), or one Python could not raise in the code under test and reported instead (a
    finalizer, a weak reference's callback: see _unraisable): when it is a StandIn's doing, the result rests on what
    the StandIn lacks."""
    found = stand_in_error(error)
    if found is not None:
        ESCAPED.append(found)


_MADE = [0]   # StandIns made from inputs in this process (see stand_in_error)


def _stand_in(attributes):
    _MADE[0] += 1
    return StandIn(**attributes)


class Omitted:
    """A parameter left at its default."""

    def __repr__(self):
        return "<default>"


OMIT = Omitted()


ACTIVE = []   # the worlds whose code is running now, innermost last (for the importlib functions below)
# the checker's own, whatever the code does to os
_FCHDIR, _OPEN, _CLOSE, _FSTAT = getattr(os, "fchdir", None), os.open, os.close, os.fstat


def _working_folder():
    """The working folder, held open (it may be renamed meanwhile), or None when it cannot be.  O_PATH where
    there is one: a folder the user may enter but not list is held too."""
    try:
        return _OPEN(".", getattr(os, "O_PATH", os.O_RDONLY) | getattr(os, "O_DIRECTORY", 0))
    except (OSError, TypeError):
        return None


def _back_to(folder):
    """Make `folder` (from _working_folder) the working folder again, and let go of it."""
    if folder is None:
        return
    try:
        if _FCHDIR is not None:
            _FCHDIR(folder)
    except OSError:
        pass
    finally:
        try:
            _CLOSE(folder)
        except OSError:
            pass


# Each copy's own working folder (see World.enter), held open: one handle per folder, shared by the copies in it
# (copies are only freed by the garbage collector, and the sandbox allows a process few open files), keyed by
# the folder's device and inode, which the open handle keeps from being reused.  key -> [handle, copies in it]
_HELD = {}
# The copies' places: id of a weak reference to a World -> (the reference, its place, a one-item list holding its
# folder's key).  When a World is gone its reference's callback, list.append, puts it in _GONE, and the next
# _hold lets go of its folder (_let_go_of_gone): the callback runs no Python code, since the garbage collector can
# call it anywhere, deep in a recursion with no room left for a Python frame.
_PLACES = {}
_GONE = []


def _hold():
    """The key of the working folder, held for one more copy (see _HELD), or None when it cannot be held."""
    _let_go_of_gone()
    folder = _working_folder()
    if folder is None:
        return None
    try:
        status = _FSTAT(folder)
    except OSError:
        _CLOSE(folder)
        return None
    key = (status.st_dev, status.st_ino)
    entry = _HELD.get(key)
    if entry is None:
        _HELD[key] = [folder, 1]
    else:
        entry[1] += 1
        _CLOSE(folder)
    return key


def _release(key):
    """One copy fewer in a folder from _hold; the last one lets go of it."""
    entry = _HELD.get(key)
    if entry is None:
        return
    entry[1] -= 1
    if entry[1] <= 0:
        del _HELD[key]
        try:
            _CLOSE(entry[0])
        except OSError:
            pass


def _release_place(place):
    if place[0] is not None:
        _release(place[0])
        place[0] = None


def _keep_place(world, place):
    """Note `place` as the World's, to be let go of once the World is gone (see _PLACES)."""
    reference = weakref.ref(world, _GONE.append)
    _PLACES[id(reference)] = (reference, place)


def _let_go_of_gone():
    """Let go of the folders of the Worlds that are gone (see _PLACES)."""
    while _GONE:
        entry = _PLACES.pop(id(_GONE.pop()), None)
        if entry is not None:
            _release_place(entry[1])


def _go_to(key):
    """Make the held folder `key` the working folder (as far as the system lets)."""
    entry = _HELD.get(key)
    if entry is not None and _FCHDIR is not None:
        try:
            _FCHDIR(entry[0])
        except OSError:
            pass


class World:
    def __init__(self, data, tag, real_packages=()):
        self.data = data
        self.tag = tag
        self.prefix = f"_cc_{tag}_"
        self.real_packages = set(real_packages)
        self.modules = {}
        self.failures = []
        self.stripped = []
        self.stubbed = []
        self.refused = []         # module statements during which the sandbox refused something (see _run_statement)
        self.constructed = None   # (args, kwargs) the last instance of a class under test was built with
        self._root = types.ModuleType(self.prefix)
        self._root.__path__ = []
        sys.modules[self.prefix] = self._root
        self.builtins = dict(builtins.__dict__)
        self.builtins["__import__"] = self._import
        self.builtins["__cc_pass__"] = pass_interruption
        self.builtins["__cc_fired__"] = _FIRED
        self.builtins.update(EXCEPT_NAMES)
        self.optional = {name: set(m.get("optional_imports", [])) for name, m in data["modules"].items()}
        # Each version runs in its own context, with its own decimal context: a
        # module-level `getcontext().prec = 50` in one version must not change
        # the arithmetic of the other.
        self.context = contextvars.copy_context()
        self.context.run(decimal.setcontext, decimal.Context())
        # The copy's own working folder, as a process of its own has one (see enter): it starts where the checker
        # is (the sandbox runs it from /, and so does a repro script), and the code's os.chdir moves only it.
        self._place = [_hold()]
        _keep_place(self, self._place)
        self._active = False
        self.recursion_limit = None   # one the code set (see _code_set_recursion_limit)
        self.calls = [0]   # the calls run in this copy (see _run_call): when a slow getter is read again (_SLOW_KEPT)
        self.cut = []      # the getters the checker cut short in this copy, at most three (see read_attribute)
        self.keeps_loop = False   # whether its calls share one event loop (a long-lived copy, see _Chain.run)
        self.event_loop = None    # that loop's CoroutineRun, once a call made it
        # The copy's own sys.unraisablehook, in force while its code runs (see enter): a hook one version's
        # module installs does not stay in place for the other, as it would not in a run of its own.
        self.unraisablehook = getattr(sys, "__unraisablehook__", _unraisable)

    def enter(self, function, *args, **kwargs):
        """Run `function` inside this version's context (re-entrant), with its own unraisable-exception hook, in
        the copy's own working folder: the code starts where the copy's earlier code left it (a module that
        changes folder as it loads, a call that does), as in a process of its own, and the checker goes back to
        its own folder afterwards, so a copy's os.chdir never moves another copy."""
        if self._active:
            return function(*args, **kwargs)
        self._active = True
        ACTIVE.append(self)
        outer = getattr(sys, "unraisablehook", _NO_HOOK)
        _set_unraisablehook(self.unraisablehook)
        folder = _working_folder()
        if self._place[0] is not None:
            _go_to(self._place[0])
        try:
            return self.context.run(function, *args, **kwargs)
        finally:
            now = _hold()   # where the copy's next code starts
            if now is not None:
                _release_place(self._place)
                self._place[0] = now
            _back_to(folder)
            hook = getattr(sys, "unraisablehook", _NO_HOOK)   # as the code left it, even deleted
            if isinstance(hook, _Filter):   # the checker's, after a limit passed (see _filter_unraisable)
                hook = _FILTER[-1][1] if _FILTER and _FILTER[-1][0] is hook else hook.behind
            self.unraisablehook = hook
            _set_unraisablehook(outer)
            ACTIVE.pop()
            self._active = False

    # -- imports --------------------------------------------------------------
    def real_name(self, name):
        return name[len(self.prefix) + 1:] if name and name.startswith(self.prefix + ".") else name

    def _import(self, name, globals=None, locals=None, fromlist=(), level=0):
        package = None
        caller = None
        if globals:
            caller = self.real_name(globals.get("__name__"))
            package = self.real_name(globals.get("__package__"))
        if level:
            if caller not in self.data["modules"] or package is None:
                return builtins.__import__(name, globals, locals, fromlist, level)
            parts = package.split(".") if package else []
            if level - 1 > len(parts):
                raise ImportError("attempted relative import beyond top-level package")
            base = parts[:len(parts) - (level - 1)]
            absolute = ".".join(base + ([name] if name else []))
        else:
            absolute = name
        if self.is_repo(absolute):
            module = self.load(absolute)
            if fromlist:
                for item in fromlist:
                    child = f"{absolute}.{item}"
                    if item != "*" and self.is_repo(child) and not hasattr(module, item):
                        setattr(module, item, self.load(child))
                return module
            if level:
                return module
            return self.load(absolute.split(".")[0])
        top = absolute.split(".")[0]
        if top in sys.stdlib_module_names:
            return builtins.__import__(absolute, None, None, fromlist, 0)
        if self.is_real(top):
            module = self.import_real(absolute, fromlist)
            if module is not None:
                return module
        frame = sys._getframe(1)
        if caller in self.optional and frame.f_lineno in self.optional[caller]:
            raise ModuleNotFoundError(f"No module named {absolute!r} (not available to the checker)")
        self.stubbed.append(absolute)
        stub = self._stand_in(absolute if fromlist else top)
        return stub

    def _stand_in(self, name):
        """A stand-in for something this copy could not import or define."""
        return Stub(name)

    def is_real(self, top):
        """Whether the package `top` is imported for real rather than given a stand-in."""
        if top in PACKAGE_FAILED:
            return False
        if top in self.real_packages:
            return True
        if not PACKAGES["installed"] or top in PACKAGES["repo"]:
            return False
        found = _PACKAGE_FOUND.get(top)
        if found is None:
            try:
                found = _real_find_spec(top) is not None
            except (ImportError, ValueError, AttributeError):
                found = False
            _PACKAGE_FOUND[top] = found
        return found

    def import_real(self, absolute, fromlist=()):
        """Import an installed package, or a module of one, for real; None when it cannot be imported in
        the sandbox (the code then gets a stand-in).  Every first import, of the package or of any module
        of it (`import a.b.c`, `from a.b import c`), is the checker's doing (see _import_first).  Modules
        named in a from-import are looked up in the module's own namespace first, so that a package
        which imports its modules lazily (a module __getattr__) does not import one unprotected."""
        top = absolute.split(".")[0]
        if _failed(absolute):
            return None
        if absolute not in sys.modules and not _import_first(absolute):
            return None
        module = sys.modules.get(absolute)
        if module is not None and hasattr(module, "__path__"):
            items = list(fromlist or ())
            if "*" in items:   # from a import *: the modules its __all__ names are imported too
                items += [n for n in getattr(module, "__all__", ()) if isinstance(n, str)]
            for item in items:
                child = f"{absolute}.{item}"
                if item == "*" or child in sys.modules or item in getattr(module, "__dict__", {}):
                    continue
                if _failed(child):
                    return None
                try:
                    if not _import_first(child):
                        return None
                except ModuleNotFoundError:
                    pass   # not a module of the package: the from-import looks for an attribute, as usual
        PACKAGE_USED.add(top)
        return builtins.__import__(absolute, None, None, fromlist, 0)

    def is_repo(self, name):
        if name in self.data["modules"]:
            return True
        prefix = name + "."
        return any(m.startswith(prefix) for m in self.data["modules"])

    def load(self, name):
        if name in self.modules:
            return self.modules[name]
        return self.enter(self._load, name)

    def _load(self, name):
        if name in self.modules:
            return self.modules[name]
        info = self.data["modules"].get(name, {"path": name.replace(".", "/"), "package": name, "is_package": True, "source": "", "unbound": []})
        module = types.ModuleType(f"{self.prefix}.{name}")
        module.__file__ = info["path"]
        module.__package__ = f"{self.prefix}.{info['package']}" if info["package"] else self.prefix
        if info["is_package"]:
            module.__path__ = []
        module.__builtins__ = self.builtins
        self.modules[name] = module
        sys.modules[module.__name__] = module
        parent, _, leaf = name.rpartition(".")
        if parent:
            setattr(self.load(parent), leaf, module)
        else:
            setattr(self._root, leaf, module)
        marks = len(TOUCHED), len(REACHED), len(SANDBOX_BLOCKS)
        try:
            self._execute(name, module, info)
        finally:
            # What the module's statements touched, or the sandbox refused them, is the module's (failures and
            # refused keep it), not a call's: a fresh copy loads its modules inside its first call, where a
            # stand-in the module set up (an error tracker initialised) or a log file it could not open would
            # count against that call, as it does not in a long-lived copy, loaded before its calls.  A stand-in
            # the call itself uses still counts, when it uses it.
            del TOUCHED[marks[0]:], REACHED[marks[1]:], SANDBOX_BLOCKS[marks[2]:]
        watch_module(module)
        return module

    def filename(self, path):
        return f"<cc:{self.tag}>/{path}"   # see clean: the tag is left out of what the code prints

    def lines(self, filename):
        """Source lines of one of this version's files, by the file name its code runs under."""
        if not hasattr(self, "_lines"):
            self._lines = {self.filename(m["path"]): m.get("source", "").splitlines() for m in self.data["modules"].values()}
        return self._lines.get(filename)

    def _execute(self, name, module, info):
        source = info["source"]
        if not source.strip():
            return
        flags = FUTURE_ANNOTATIONS if info.get("future_annotations") else 0
        tree = ExceptClauses().visit(ast.parse(source))
        ast.fix_missing_locations(tree)
        namespace = module.__dict__
        for statement in tree.body:
            self._run_statement(name, info, statement, namespace, flags)
        undefined = set(info.get("undefined", ()))   # its only binding was removed: NameError, as in plain Python
        for unbound in info.get("unbound", []):
            if unbound not in namespace and unbound not in undefined and not hasattr(builtins, unbound):
                namespace[unbound] = self._stand_in(f"{name}.{unbound} (not found)")

    def _run_statement(self, name, info, statement, namespace, flags):
        def run(node):
            filename = self.filename(info["path"])
            code = own_code(compile(ast.Module(body=[node], type_ignores=[]), filename, "exec", flags=flags, dont_inherit=True),
                            filename)
            if CALL_BASE:   # a module the code imports during a call: it loads within the call's headroom
                exec(code, namespace)
            else:
                at_load_depth(exec, code, namespace)

        blocks = len(SANDBOX_BLOCKS)
        try:
            with timeout(5.0):
                run(statement)
            if len(SANDBOX_BLOCKS) > blocks:   # it caught what the sandbox refused, and went on without it
                self.refused.append({"module": name, "line": statement.lineno, "refused": SANDBOX_BLOCKS[blocks:blocks + 3]})
            return
        except (Exception, StubTouched, CallTimeout, SystemExit) as error:
            first_error = error
        refused = SANDBOX_BLOCKS[blocks:blocks + 3]
        if refused:
            self.refused.append({"module": name, "line": statement.lineno, "refused": refused, "failed": True})
        # A statement that fails inside an installed package (settings it needs, a file it reads) fails
        # because of what the sandbox lacks, as far as the checker can tell, not because of the code; so
        # does one during which the sandbox refused something (a socket, a file written, a database opened).
        genuine = genuine_failure(first_error) and not package_origin(self, first_error) and not refused
        decorated = isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and statement.decorator_list
        if decorated and not genuine:
            bare = copy.deepcopy(statement)
            dropped = [ast.unparse(d) for d in bare.decorator_list]
            bare.decorator_list = []
            try:
                with timeout(5.0):
                    run(bare)
                self.stripped.append({"module": name, "line": statement.lineno, "name": statement.name, "decorators": dropped,
                                      "error": describe(first_error)})
                return
            except (Exception, StubTouched, CallTimeout, SystemExit):
                pass
        self.failures.append({"module": name, "line": statement.lineno, "error": describe(first_error), "genuine": genuine,
                              "type": type_name(first_error) if genuine else None})
        why = f"failed: the sandbox refused {refused[0]}" if refused else "failed"
        for bound in astutil.binds(statement):
            if bound != "*" and bound not in namespace:
                namespace[bound] = self._stand_in(f"{name}.{bound} (statement at line {statement.lineno} {why})")

    # -- resolving the function under test -------------------------------------
    def resolve(self, module_name, qualname):
        module = self.load(module_name)
        value = module
        for part in qualname.split("."):
            value = getattr(value, part)
        return value

    def place(self, module_name, qualname):
        """Where this version builds an input class from: where the old version has it, unless the new version
        moved it to a module its entry module now imports it from (the job's "classes", see engine.keep_classes)."""
        moved = self.data.get("classes", {}).get(f"{module_name}:{qualname}")
        return (moved[0], moved[1]) if moved else (module_name, qualname)

    def materialize(self, value):
        if isinstance(value, Seeded):
            return random.Random(value.seed)
        if isinstance(value, OneShot):
            return _one_shot([self.materialize(v) for v in value.items])
        if isinstance(value, EnumPick):
            members = list(self.resolve(*self.place(value.module, value.qualname)))
            return members[value.index % len(members)]
        if isinstance(value, Construct):
            cls = self.resolve(*self.place(value.module, value.qualname))
            args = [self.materialize(a) for a in value.args if a is not OMIT]
            kwargs = {k: self.materialize(v) for k, v in value.kwargs.items() if v is not OMIT}
            RECORDING[0] += 1   # (code under test: see StandIn)
            try:
                instance = cls(*args, **kwargs)
            finally:
                RECORDING[0] -= 1
            self.constructed = (args, kwargs)
            return instance
        if isinstance(value, list):
            return [self.materialize(v) for v in value]
        if isinstance(value, tuple):
            return tuple(self.materialize(v) for v in value)
        if isinstance(value, collections.defaultdict):
            return collections.defaultdict(value.default_factory, {self.materialize(k): self.materialize(v) for k, v in value.items()})
        if isinstance(value, (collections.Counter, collections.OrderedDict)):
            return type(value)({self.materialize(k): self.materialize(v) for k, v in value.items()})
        if isinstance(value, dict):
            return {self.materialize(k): self.materialize(v) for k, v in value.items()}
        if isinstance(value, collections.deque):
            return collections.deque([self.materialize(v) for v in value], value.maxlen)
        if isinstance(value, set):
            return {self.materialize(v) for v in value}
        if isinstance(value, frozenset):
            return frozenset(self.materialize(v) for v in value)
        if isinstance(value, types.SimpleNamespace):   # an object built from the old version's usage: see StandIn
            return _stand_in({k: self.materialize(v) for k, v in vars(value).items()})
        if isinstance(value, bytearray):
            return bytearray(value)
        return value


def own_code(code, mark):
    """`code`, and every code object in it, with one more constant, (mark,), which nothing loads.  Code objects
    that differ only in their file name are equal, and so is the same function in two copies (or in both
    versions, where the change left it alone); the line monitor's cache would keep them as one key, and the
    lines one copy ran would count as the other's (see _Lines).  A tuple, so that it can never be taken for a
    docstring."""
    consts = tuple(own_code(c, mark) if isinstance(c, types.CodeType) else c for c in code.co_consts)
    return code.replace(co_consts=consts + ((mark,),))


# -- resource limits ---------------------------------------------------------------

# Where a process or a thread is started from: an EAGAIN raised in one of these modules' code (or in code that calls
# one of these functions, which are written in C) is the limit on tasks, not a non-blocking read with nothing to read.
_STARTING_MODULES = ("subprocess", "multiprocessing", "concurrent", "pty", "asyncio", "threading", "os", "posix")
_STARTING_CALLS = frozenset(("fork", "forkpty", "vfork", "posix_spawn", "posix_spawnp", "fork_exec", "start_new_thread",
                             "start_new", "start_joinable_thread"))

def lacked(error):
    """What `error`, or an error it was raised from or while handling, says the process lacked, when that is a
    resource limit's doing and not the code's: "a thread" (RuntimeError: can't start new thread, whatever the
    reason), "a process" (fork and the like refused with EAGAIN), "memory" (MemoryError, ENOMEM) or "open files"
    (EMFILE, ENFILE); else None.  A limit the host sets (the sandbox's tasks, address space and open files, what
    other runs or programs hold at the time) can stop either version on any input, so where one is met, the input
    is set aside: what a version did there is never a difference."""
    groups = getattr(builtins, "BaseExceptionGroup", ())
    pending, seen = [error], 0
    while pending and seen < 16:
        error = pending.pop()
        seen += 1
        if not isinstance(error, BaseException):
            continue
        if isinstance(error, MemoryError):
            return "memory"
        if type(error) is RuntimeError:
            args = BaseException.args.__get__(error)
            if args and args[0] == "can't start new thread":
                return "a thread"
        if isinstance(error, OSError):
            number = OSError.errno.__get__(error)
            if number in (errno.EMFILE, errno.ENFILE):
                return "open files"
            if number == errno.ENOMEM:
                return "memory"
            if number == errno.EAGAIN and _starting(error):
                return "a process"
        if groups and isinstance(error, groups):
            pending.extend(list(groups.exceptions.__get__(error))[:8])
        for link in (BaseException.__context__, BaseException.__cause__):
            linked = link.__get__(error)
            if linked is not None:
                pending.append(linked)
    return None


def _starting(error):
    """Whether an EAGAIN was raised where a process or a thread is started (see _STARTING_MODULES)."""
    trace = BaseException.__traceback__.__get__(error)
    if trace is None:
        return False
    while trace.tb_next is not None:
        trace = trace.tb_next
    frame = trace.tb_frame
    module = frame.f_globals.get("__name__")
    if isinstance(module, str) and module.partition(".")[0] in _STARTING_MODULES:
        return True
    return not _STARTING_CALLS.isdisjoint(frame.f_code.co_names)


def note_lack(error):
    """Count `error` if it is a resource limit's (see lacked), where the code under test, or the checker reading
    what it returned, catches it: the call it happened in is then set aside (see call)."""
    why = lacked(error)
    if why:
        LACKED[0] += 1
        LACK[0] = why
    return why


def watch_thread_starts():
    """Count every start of a thread that a resource limit refuses (see note_lack), wherever the error is caught:
    threading's own start, which every thread pool goes through, and _thread's.  Once per process."""
    import _thread
    for module, names in ((threading, ("_start_new_thread", "_start_joinable_thread")),
                          (_thread, ("start_new_thread", "start_new", "start_joinable_thread"))):
        for name in names:
            original = getattr(module, name, None)
            if original is not None and not getattr(original, "_cc_watched", False):
                setattr(module, name, _watched_start(original))


def _watched_start(original):
    @functools.wraps(original)
    def start(*args, **kwargs):
        try:
            return original(*args, **kwargs)
        except RuntimeError as error:
            note_lack(error)
            raise
    start._cc_watched = True
    return start


def genuine_failure(error):
    """Whether a statement's failure is the code's own doing (it would fail on import in any
    checkout), not the checker's: a stand-in for a missing package, a name the slice left
    out, an import of something unavailable, a timeout, or a resource limit (see lacked)."""
    if isinstance(error, (StubTouched, CallTimeout, NameError, ImportError, RecursionError, MemoryError)):
        return False
    if note_lack(error):
        return False
    if isinstance(error, (KeyboardInterrupt,)):
        return False
    try:
        if stand_in_cause(error):
            return False
    except Exception:
        return False
    text = str(error)
    return "Unavailable" not in text and "unavailable" not in text and "stand-in" not in text


_real_import_module = importlib.import_module
_real_find_spec = importlib.util.find_spec


def _absolute(world, name, package):
    if name.startswith("."):
        return importlib.util.resolve_name(name, world.real_name(package) if package else None)
    return name


def _import_module(name, package=None):
    """importlib.import_module inside the code under test: the version's own modules come
    from its world, like `import`; packages the checker does not have are absent."""
    world = ACTIVE[-1] if ACTIVE else None
    if world is None:
        return _real_import_module(name, package)
    absolute = _absolute(world, name, package)
    if world.is_repo(absolute):
        world._import(absolute, None, None, ("__name__",), 0)
        return world.load(absolute)
    top = absolute.split(".")[0]
    if top in sys.stdlib_module_names:
        return _real_import_module(absolute)
    if world.is_real(top) and world.import_real(absolute) is not None:
        return sys.modules.get(absolute) or _real_import_module(absolute)
    raise ModuleNotFoundError(f"No module named {absolute!r} (not available to the checker)", name=absolute)


def _find_spec(name, package=None):
    world = ACTIVE[-1] if ACTIVE else None
    if world is None:
        return _real_find_spec(name, package)
    absolute = _absolute(world, name, package)
    if world.is_repo(absolute):
        return importlib.machinery.ModuleSpec(absolute, None)
    top = absolute.split(".")[0]
    if top in sys.stdlib_module_names:
        return _real_find_spec(absolute)
    # A package that cannot be imported in the sandbox is absent here too, as it is to `import`.  Like
    # importlib's own find_spec, this imports the parent package (protected, as every first import is).
    if world.is_real(top) and world.import_real(absolute.rpartition(".")[0] or top) is not None:
        return _real_find_spec(absolute)
    return None


importlib.import_module = _import_module
importlib.util.find_spec = _find_spec


# What the `except` clauses ExceptClauses writes refer to, under names the code under test does not use: the
# classes of stand-ins (an object, a class), tuple, and stubs.exception_types for a clause that names a stand-in.
EXCEPT_NAMES = {"__cc_exc__": exception_types, "__cc_stub__": Stub, "__cc_stub_class__": StubMeta, "__cc_tuple__": tuple}


class ExceptClauses(ast.NodeTransformer):
    """The code under test cannot hold on to a call once its time is up, and costs nothing extra (no call,
    no frame: at the deepest point of a recursion a call would raise RecursionError) until then:

    every `except` clause starts with `if __cc_fired__: __cc_pass__()`, and so does every way out of a
    `finally` block that would drop the exception in flight (return, break, continue), and every return
    from an `__exit__` or `__aexit__` method (one that returns True swallows the exception).  __cc_fired__
    is non-empty only once a time limit has passed (see _FIRED); then pass_interruption raises it again.

    A clause naming a stand-in (a class from a package the checker does not have) must not match, rather than
    make Python raise TypeError: `except X:` becomes

        except [__cc_exc__(x) if <x is or holds a stand-in> else x for x in (X,)][0]:

    which evaluates X once, as Python does, and calls nothing unless X names a stand-in: the test compares
    classes by identity (x.__class__ is __cc_stub__, and the same for each item of a tuple, in a nested
    list comprehension), and Python 3.12 and later run list comprehensions in the function's own frame.
    No call means no frame and no C recursion either: Python's own matching of a clause uses neither, so a
    narrowed, a bare or a differently written clause reaches the same depth, under the interpreter's limit
    and under the C recursion limit alike.  Only a clause that does name a stand-in calls
    stubs.exception_types (see EXCEPT_NAMES).  A clause holding an assignment expression is left as written:
    Python allows none in a comprehension's iterable."""

    def visit_ExceptHandler(self, node):
        self.generic_visit(node)
        if node.type is not None and not any(isinstance(part, ast.NamedExpr) for part in ast.walk(node.type)):
            node.type = self._at(self._clause(node.type), node.type)
        node.body.insert(0, self._check(node))   # on the `except` line, which runs whenever the clause is tried
        return node

    @staticmethod
    def _clause(expression):
        def name(identifier):
            return ast.Name(id=identifier, ctx=ast.Load())

        def class_is(identifier, kind):   # identifier.__class__ is kind (an attribute read and an identity test)
            return ast.Compare(left=ast.Attribute(value=name(identifier), attr="__class__", ctx=ast.Load()),
                               ops=[ast.Is()], comparators=[name(kind)])

        def stand_in(identifier):
            return ast.BoolOp(op=ast.Or(), values=[class_is(identifier, "__cc_stub__"),
                                                   class_is(identifier, "__cc_stub_class__")])
        item, part = "__cc_x__", "__cc_e__"
        stand_ins_held = ast.ListComp(elt=name(part), generators=[ast.comprehension(
            target=ast.Name(id=part, ctx=ast.Store()), iter=name(item), ifs=[stand_in(part)], is_async=0)])
        holds_stand_in = ast.BoolOp(op=ast.Or(), values=[
            stand_in(item), ast.BoolOp(op=ast.And(), values=[class_is(item, "__cc_tuple__"), stand_ins_held])])
        choose = ast.IfExp(test=holds_stand_in, body=ast.Call(func=name("__cc_exc__"), args=[name(item)], keywords=[]),
                           orelse=name(item))
        each = ast.ListComp(elt=choose, generators=[ast.comprehension(
            target=ast.Name(id=item, ctx=ast.Store()), iter=ast.Tuple(elts=[expression], ctx=ast.Load()),
            ifs=[], is_async=0)])
        return ast.Subscript(value=each, slice=ast.Constant(value=0), ctx=ast.Load())

    def visit_Try(self, node):
        self.generic_visit(node)
        node.finalbody = _Exits(self._check, loops=True).body(node.finalbody)
        return node

    visit_TryStar = visit_Try

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        if node.name in self.EXITS:
            node.body = _Exits(self._check, loops=False).body(node.body)
        return node

    visit_AsyncFunctionDef = visit_FunctionDef

    def visit_Assign(self, node):
        """`__exit__ = lambda self, *exc: True` (in a class body, or set on a class): the lambda checks before it
        returns, as an `__exit__` method does."""
        self.generic_visit(node)
        targets = node.targets if isinstance(node, ast.Assign) else [node.target]
        if isinstance(node.value, ast.Lambda) and any(
                isinstance(t, ast.Name) and t.id in self.EXITS or isinstance(t, ast.Attribute) and t.attr in self.EXITS
                for t in targets):
            body = node.value.body
            check = ast.IfExp(test=ast.Name(id="__cc_fired__", ctx=ast.Load()),
                              body=ast.Call(func=ast.Name(id="__cc_pass__", ctx=ast.Load()), args=[], keywords=[]),
                              orelse=body)
            node.value.body = self._at(check, body)
        return node

    visit_AnnAssign = visit_Assign
    EXITS = ("__exit__", "__aexit__")

    @staticmethod
    def _check(at):
        call = ast.Call(func=ast.Name(id="__cc_pass__", ctx=ast.Load()), args=[], keywords=[])
        check = ast.If(test=ast.Name(id="__cc_fired__", ctx=ast.Load()), body=[ast.Expr(value=call)], orelse=[])
        for part in ast.walk(check):
            part.lineno = part.end_lineno = at.lineno
            part.col_offset, part.end_col_offset = at.col_offset, at.col_offset + 6
        return check

    @staticmethod
    def _at(node, where):
        for part in ast.walk(node):
            if not hasattr(part, "lineno") or part is node:
                ast.copy_location(part, where)
        return ast.copy_location(node, where)


class _Exits:
    """Puts a check (see ExceptClauses) before each statement that leaves a block: every return, and with
    loops=True (a `finally` block) every break or continue that is not inside a loop of the block's own.
    Functions and classes defined in the block are left alone."""

    def __init__(self, check, loops):
        self.check = check
        self.loops = loops

    def body(self, statements, in_loop=False):
        out = []
        for statement in statements:
            leaves = isinstance(statement, ast.Return) or (
                self.loops and not in_loop and isinstance(statement, (ast.Break, ast.Continue)))
            if leaves:
                out.append(self.check(statement))
            elif not isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                looping = in_loop or isinstance(statement, (ast.For, ast.AsyncFor, ast.While))
                for field in ("body", "orelse", "finalbody"):
                    inner = getattr(statement, field, None)
                    if isinstance(inner, list) and inner and isinstance(inner[0], ast.stmt):
                        # a loop's `else` runs after the loop: break and continue there leave the block
                        setattr(statement, field, self.body(inner, looping and field == "body" or in_loop))
                for handler in getattr(statement, "handlers", ()):
                    handler.body = self.body(handler.body, in_loop)
                for case in getattr(statement, "cases", ()):
                    case.body = self.body(case.body, in_loop)
            out.append(statement)
        return out


def describe(error):
    text = str(error)
    if len(text) > 160:
        text = text[:157] + "..."
    return f"{type(error).__name__}: {text}"


REPEAT = 0.05   # seconds between interruptions once a time limit has passed
_LIMITS = []    # the time limits in force, innermost last: only the innermost one's clock runs
_FIRED = []     # the limits in force whose time has passed: while there is one, the code under test goes no further
_PREVIOUS = [signal.SIG_DFL]   # the SIGALRM handler there was before the outermost limit began
_PENDING = []   # the limit whose interruption was put off to the next instruction (see _alarm)
_BUSY = [False]
_PREVIOUS_HOOK = [sys.__unraisablehook__]   # the hook _unraisable hands on to (see quiet_unraisable)
INTERRUPT_TOOL = 3   # the sys.monitoring tool that raises an interruption put off to the next instruction
# The signal functions as the checker found them (see guard_signals): the time limits use these.
_SIGNAL_FUNCTIONS = {name: getattr(signal, name) for name in
                     ("signal", "setitimer", "alarm", "pthread_sigmask", "siginterrupt", "raise_signal")
                     if hasattr(signal, name)}
_setitimer = _SIGNAL_FUNCTIONS["setitimer"]
_set_handler = _SIGNAL_FUNCTIONS["signal"]


def _unraisable(unraisable):
    """The unraisable-exception hook of the checker's own process (see quiet_unraisable).  The interruption
    can come while Python runs code whose exceptions it cannot raise (a __del__ method, a weakref callback,
    a garbage-collector callback); Python then prints "Exception ignored in ..." to the standard error,
    which the call's printed output takes in, on some runs and not others.  That interruption is dropped
    without a word: the limit interrupts again REPEAT later, and a block that ends past its time raises at
    its end.  Anything else goes to the hook Python had, so it is reported as Python reports it; an error of a
    StandIn's doing met while the code under test runs (an attribute a finalizer looked for in vain, in a call or
    in the collection that ends an async run) is one the code did not handle, as if the call had raised it (see
    note_escape).  A hook the code installed itself handles what reaches it, as code that catches the error does."""
    if isinstance(unraisable.exc_value, CallTimeout):
        return
    if RECORDING[0]:
        note_escape(unraisable.exc_value)
    _PREVIOUS_HOOK[0](unraisable)


_NO_HOOK = object()   # sys.unraisablehook deleted (Python then reports as its default hook does)


def _set_unraisablehook(hook):
    if hook is not _NO_HOOK:
        sys.unraisablehook = hook
    elif hasattr(sys, "unraisablehook"):
        del sys.unraisablehook


class _Filter:
    """The hook the checker puts in front of the one in force once a limit's time has passed (see
    _filter_unraisable): it drops the interruption and hands anything else on."""
    __slots__ = ("behind",)

    def __init__(self, behind):
        self.behind = behind

    def __call__(self, unraisable):
        if isinstance(unraisable.exc_value, CallTimeout):
            return
        self.behind(unraisable)


_FILTER = []   # (the _Filter in place, the hook it stands in front of), while a limit whose time has passed is in force


def _filter_unraisable():
    """Once a limit's time has passed, its interruption can come where Python cannot raise it (a __del__ method,
    a weakref or garbage-collector callback), and Python hands it to the hook in force, which may be one the
    code installed (a module hook that prints what it gets).  Until no such limit is left, a filter in front of
    that hook drops the interruption and hands anything else on to it.  Not before: code that installs, reads
    back or chains a hook (when its module loads, under a limit that has not passed) sees what a real run shows."""
    current = getattr(sys, "unraisablehook", _NO_HOOK)
    if isinstance(current, _Filter):
        return
    _FILTER[:] = [(_Filter(current if current is not _NO_HOOK else _unraisable), current)]
    sys.unraisablehook = _FILTER[0][0]


def _unfilter_unraisable():
    """Put back the hook _filter_unraisable stood in front of, once no limit whose time has passed is left (a
    hook the code installed meanwhile stays)."""
    if not _FILTER or _FIRED:
        return
    installed, current = _FILTER.pop()
    if getattr(sys, "unraisablehook", None) is installed:
        _set_unraisablehook(current)


def quiet_unraisable():
    """Make _unraisable the process's unraisable-exception hook, once, before any code under test loads, and
    let it stand in for the default hook (as sys.__unraisablehook__ too): code that installs a hook of its
    own only in place of the default, keeps the hook it found and hands reports on to it, or puts the
    default back, then does what it would in a real run, and the hook never changes under it."""
    if sys.unraisablehook is not _unraisable:
        _PREVIOUS_HOOK[0] = sys.unraisablehook
    sys.unraisablehook = sys.__unraisablehook__ = _unraisable


def _alarm(signum, frame):
    """The time limit in force has passed: interrupt the code running (see timeout)."""
    if not _LIMITS or _BUSY[0]:
        return
    limit = _LIMITS[-1]
    if time.monotonic() < limit.deadline - 0.001:
        return   # left over from a limit that has just ended, or from an enclosing one, now paused
    _BUSY[0] = True   # an alarm while this one is handled is ignored; the next one comes REPEAT later
    try:
        if frame is not None and not _running(limit, frame):
            _drop_stale(frame)
            return
        limit.fired = True
        if limit not in _FIRED:
            _FIRED.append(limit)
        _filter_unraisable()
        if frame is not None and frame.f_code in _QUIET:
            return   # a limit is starting or ending; timeout.__exit__ raises if this one passed
        if frame is not None and _PENDING[-1:] != [limit] and _unprotected(frame) and _put_off(frame, limit):
            return
    finally:
        _BUSY[0] = False
    raise CallTimeout(f"no result within {limit.seconds}s")


def _running(limit, frame):
    """Whether the frame whose block set `limit` is still running.  A limit whose block was left without
    ending it (an exit that the interpreter skipped) must not interrupt whatever code runs next."""
    while frame is not None:
        if frame is limit.frame:
            return True
        frame = frame.f_back
    return False


def _drop_stale(frame):
    """Drop the limits whose blocks were left without ending them (see _running), and let the innermost
    one still in force run on, or put back the handler there was before the outermost one."""
    running = set()
    while frame is not None:
        running.add(id(frame))
        frame = frame.f_back
    _LIMITS[:] = [limit for limit in _LIMITS if id(limit.frame) in running]
    _FIRED[:] = [limit for limit in _FIRED if limit in _LIMITS]
    _unfilter_unraisable()
    del _PENDING[:]
    if _LIMITS:
        limit = _LIMITS[-1]
        if limit.deadline == math.inf:   # it was paused by one of the limits just dropped
            limit.deadline = time.monotonic() + limit.left
        _setitimer(signal.ITIMER_REAL, max(limit.deadline - time.monotonic(), 1e-6), REPEAT)
    else:
        _setitimer(signal.ITIMER_REAL, 0)
        _set_handler(signal.SIGALRM, _PREVIOUS[0])


_BACK_EDGES = {}   # code object -> offsets of its loops' back edges that its exception table leaves out


def _unprotected(frame):
    """Whether an exception raised now would leave `frame` without running its own handlers.  CPython 3.13
    checks for signals at the back edge of a `while <condition>:` loop, before jumping, and that jump
    is an instruction the code's exception table leaves out: an interruption raised there skips the
    frame's `finally` clauses and context-manager exits (a lock never released, a limit never ended)."""
    code = frame.f_code
    edges = _BACK_EDGES.get(code)
    if edges is None:
        try:
            entries = dis.Bytecode(code).exception_entries

            def covered(offset):
                return any(entry.start <= offset < entry.end for entry in entries)

            edges = frozenset(instruction.offset for instruction in dis.get_instructions(code)
                              if instruction.opname.startswith("JUMP_BACKWARD") and not covered(instruction.offset)
                              and covered(instruction.argval))
        except Exception:
            edges = frozenset()
        _BACK_EDGES[code] = edges
    return frame.f_lasti in edges


def _put_off(frame, limit):
    """Raise the interruption at the frame's next instruction (the loop's first, which its handlers
    cover) instead of at the back edge; False if this Python cannot."""
    monitoring = getattr(sys, "monitoring", None)
    if monitoring is None:
        return False
    try:
        if monitoring.get_tool(INTERRUPT_TOOL) != "claimcheck interrupt":
            if monitoring.get_tool(INTERRUPT_TOOL) is not None:
                monitoring.free_tool_id(INTERRUPT_TOOL)
            monitoring.use_tool_id(INTERRUPT_TOOL, "claimcheck interrupt")
        monitoring.register_callback(INTERRUPT_TOOL, monitoring.events.INSTRUCTION, _next_instruction)
        _PENDING[:] = [limit]
        monitoring.set_local_events(INTERRUPT_TOOL, frame.f_code, monitoring.events.INSTRUCTION)
    except Exception:
        del _PENDING[:]
        return False
    return True


def _next_instruction(code, offset):
    """The instruction after an interruption that was put off (see _put_off): raise it here, if the limit
    is still the one in force.  Events belong to the code, not to a thread: another thread running the
    same code goes on undisturbed, and the main thread raises at its next instruction."""
    if threading.get_ident() != threading.main_thread().ident:
        return None
    sys.monitoring.set_local_events(INTERRUPT_TOOL, code, 0)
    if _PENDING:
        limit = _PENDING.pop()
        if _LIMITS and _LIMITS[-1] is limit:
            raise CallTimeout(f"no result within {limit.seconds}s")


class timeout:
    """Raise CallTimeout in the main thread once `seconds` of wall time have passed in the block, and again
    every REPEAT seconds until it ends: code that catches the interruption (a retry loop with a catch-all)
    is interrupted again.  If the block ends some other way after its time passed (something caught every
    interruption and returned, or raised something else instead), it raises CallTimeout at its end: what
    the code did after its time was up is not a result.  An inner limit pauses the enclosing one, whose
    time left runs on when the inner block ends: loading a module during a call (each statement has its
    own limit) does not count against the call, and the call's limit still holds afterwards.  An
    interruption is never raised where the interpreter would skip the running frame's own handlers (see
    _unprotected), and a limit whose block was left without ending it never interrupts anything again
    (see _running).  A limit that a coroutine enters (see _Chain) is pinned to the frame that runs the
    event loop (frame=): the coroutine's own frame is off the stack while it waits at an await, and other
    tasks, or the loop itself, run in its time."""

    def __init__(self, seconds, frame=None):
        self.seconds = seconds
        self.fired = False
        self.deadline = math.inf
        self.left = 0.0
        self.frame = None
        self.pin = frame   # the frame whose running keeps the limit in force (see _running), if not the one entering it

    def __enter__(self):
        left = _setitimer(signal.ITIMER_REAL, 0)[0]
        if _LIMITS:   # pause the enclosing limit
            _LIMITS[-1].left, _LIMITS[-1].deadline = left, math.inf
        else:
            _PREVIOUS[0] = _set_handler(signal.SIGALRM, _alarm)
        self.frame = self.pin if self.pin is not None else sys._getframe(1)
        self.fired = False
        self.deadline = time.monotonic() + self.seconds
        _LIMITS.append(self)
        _setitimer(signal.ITIMER_REAL, self.seconds, REPEAT)
        return self

    def __exit__(self, kind, error, traceback):
        _setitimer(signal.ITIMER_REAL, 0)
        # Past its time, even if no interruption came (the timer stopped by something): no result.
        late = self.fired or time.monotonic() > self.deadline
        self.fired = late
        for index in range(len(_LIMITS) - 1, -1, -1):   # this limit, and any left above it by blocks never ended
            if _LIMITS[index] is self:
                del _LIMITS[index:]
                break
        _FIRED[:] = [limit for limit in _FIRED if limit in _LIMITS]
        _unfilter_unraisable()
        del _PENDING[:]
        self.frame = None
        if _LIMITS:   # the enclosing limit runs on with the time it had left
            outer = _LIMITS[-1]
            outer.deadline = time.monotonic() + outer.left
            _setitimer(signal.ITIMER_REAL, max(outer.left, 1e-6), REPEAT)
        else:
            _set_handler(signal.SIGALRM, _PREVIOUS[0])
        if late and not isinstance(error, CallTimeout):
            raise CallTimeout(f"no result within {self.seconds}s (the interruption was caught)")
        return False


# Code during which an interruption waits for the next repeat: a limit starting or ending, the hook switching.
_QUIET = (timeout.__enter__.__code__, timeout.__exit__.__code__, _unfilter_unraisable.__code__,
          _set_unraisablehook.__code__, _Filter.__call__.__code__, _unraisable.__code__)


def _refuse_alarm(what):
    SANDBOX_BLOCKS.append(what)
    raise PermissionError(f"blocked by the checker's sandbox: {what} (the checker's time limit uses SIGALRM)")


def _guarded_signal(signalnum, handler):
    if signalnum == signal.SIGALRM:
        _refuse_alarm("signal.signal(SIGALRM)")
    return _set_handler(signalnum, handler)


def _guarded_setitimer(which, seconds, interval=0.0):
    if which == signal.ITIMER_REAL:
        _refuse_alarm("signal.setitimer(ITIMER_REAL)")
    return _setitimer(which, seconds, interval)


def _guarded_alarm(seconds):
    _refuse_alarm("signal.alarm")


def _guarded_pthread_sigmask(how, mask):
    mask = set(mask)
    if how != signal.SIG_UNBLOCK and signal.SIGALRM in mask:
        _refuse_alarm("signal.pthread_sigmask(SIGALRM)")
    return _SIGNAL_FUNCTIONS["pthread_sigmask"](how, mask)


def _guarded_siginterrupt(signalnum, flag):
    if signalnum == signal.SIGALRM:
        _refuse_alarm("signal.siginterrupt(SIGALRM)")
    return _SIGNAL_FUNCTIONS["siginterrupt"](signalnum, flag)


def _guarded_raise_signal(signalnum):
    if signalnum == signal.SIGALRM:
        _refuse_alarm("signal.raise_signal(SIGALRM)")
    return _SIGNAL_FUNCTIONS["raise_signal"](signalnum)


_GUARDS = {"signal": _guarded_signal, "setitimer": _guarded_setitimer, "alarm": _guarded_alarm,
           "pthread_sigmask": _guarded_pthread_sigmask, "siginterrupt": _guarded_siginterrupt,
           "raise_signal": _guarded_raise_signal}


def guard_signals():
    """In the checker's own process (the search, a repro script): the code under test cannot take the alarm
    signal or the real-time interval timer away from the time limits.  Setting SIGALRM's handler, blocking
    or raising it, or setting that timer, is refused the way the sandbox refuses writing a file (the run is
    set aside); other signals and timers are the code's own.  The checker keeps the functions themselves.
    A recursion limit the code sets is kept for its copy's calls (see _code_set_recursion_limit), and the
    time limit's interruption, where Python cannot raise it, prints nothing (see quiet_unraisable)."""
    for name, guard in _GUARDS.items():
        if name in _SIGNAL_FUNCTIONS:
            setattr(signal, name, guard)
    sys.setrecursionlimit = _code_set_recursion_limit
    sys.getrecursionlimit = _code_get_recursion_limit
    quiet_unraisable()   # an interruption where Python cannot raise it prints nothing


def pass_interruption():
    """Called by the code under test once a time limit has passed (see ExceptClauses): at the start of an
    `except` clause, before a `finally` block or an `__exit__` method leaves with return, break or continue.
    The time is up, so the call goes no further: the interruption goes on through whatever the clause
    catches, whatever the block or the method does with it, whatever it was turned into on the way (an
    `__exit__` that raises another exception from it)."""
    error = sys.exc_info()[1]
    if isinstance(error, CallTimeout):
        raise error
    if isinstance(error, _GROUPS):   # an `except*` clause: the interruption it was handed, unwrapped
        for part in error.exceptions:
            if isinstance(part, CallTimeout):
                raise part
    raise CallTimeout("no result within the time limit (the code went on after it)")


_GROUPS = getattr(builtins, "BaseExceptionGroup", ())   # Python 3.11 and later


# -- canonical forms of results ---------------------------------------------------

_ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")
_WORLD_FILE = re.compile(r"<cc:[a-z0-9]+>/")   # the file names World copies give their code (see World.filename)
_COPY_TAG = re.compile(r"<cc:[a-z0-9]+>/?")
# A line number after a copy's file: <cc:old>/m.py:12 (a warning, a logged path), File "<cc:old>/m.py", line 12 (a
# traceback), file '<cc:old>/m.py', line 12 (the repr of a frame or a code object).
_COPY_LINE = re.compile(r"""(<cc:[a-z0-9]+>/[^\n"']*?\.py)(?::\d+|(["']), line \d+)""")


def _no_line(match):
    return match.group(1) + (f"{match.group(2)}, line ?" if match.group(2) else ":?")


# The name asyncio gives a task the code did not name, in the task's repr (<Task finished name='Task-12' ...>, as in
# the message logged for a task whose exception no one retrieved): a count of the tasks the process made, which no
# two runs agree on.
_TASK_NAME = re.compile(r"""(name=['"])Task-\d+(['"])""")
_PREFIX = re.compile(r"_cc_[a-z0-9]+_\.")
SIMPLE = (datetime.date, datetime.time, datetime.timedelta, datetime.timezone, decimal.Decimal, fractions.Fraction,
          uuid.UUID, pathlib.PurePath, range, slice)
DICT_VIEWS = {type({}.keys()): "keys", type({}.items()): "items", type({}.values()): "values"}


class Probe:
    """The marker a consequence probe puts into a result (result.append(<probe>))."""

    def __repr__(self):
        return "<probe>"


PROBE = Probe()

SHOWN = 4000   # characters of each stream an outcome keeps as text (for the report and the repro script's expectation)


def set_output(outcome, out, err):
    """What the call printed, on each stream (see clean): outcome.output keeps the first SHOWN characters, and
    outcome.whole, for a longer text, its length and a SHA-256 digest of all of it, so that a difference past the
    part kept still counts (see child.output_grade); all the text was captured, within the sandbox's output and
    memory limits."""
    shown, whole = [], []
    for buffer in (out, err):
        text = clean(buffer.getvalue())
        shown.append(text[:SHOWN])
        whole.append(None if len(text) <= SHOWN else (len(text), hashlib.sha256(text.encode("utf-8")).hexdigest()))
    outcome.output, outcome.whole = tuple(shown), tuple(whole)


def clean(text):
    # A traceback the code prints names its file under its copy's tag (<cc:old>/m.py, <cc:n0>/m.py): as m.py,
    # the same in every copy, as a real run names one file; and so does a path the code builds from it (the
    # directory of inspect.getfile(...) joined with "rates.csv"), or the directory alone.  The tags are the
    # checker's own, so other text is never taken for one: a path such as <new>/job-0 is the program's.  The line
    # number after one of the code's files is left out too (m.py:?): an edit above a line moves it, so a rewrite
    # that changes nothing else would print a warning at m.py:197 in one version and m.py:195 in the other.
    if "<cc:" in text:
        text = _COPY_TAG.sub("", _COPY_LINE.sub(_no_line, text))
    if "Task-" in text:
        text = _TASK_NAME.sub(r"\1Task-?\2", text)
    text = _PREFIX.sub("", _ADDRESS.sub("", text))
    # A lone surrogate (an input such as '\ud800' echoed in a message) cannot be written as UTF-8,
    # so a report that printed it would fail: keep it as the escape repr() shows.
    return text.encode("utf-8", "backslashreplace").decode("utf-8")


def class_label(cls):
    """module.Qualname for a class; just the qualname for a class of the code under test, so
    that moving a class to another module (and re-exporting it) is not a difference."""
    module = str(getattr(cls, "__module__", None) or "")
    qualname = str(getattr(cls, "__qualname__", None) or getattr(cls, "__name__", None) or repr(cls))
    if module.startswith("_cc_"):
        return clean(qualname)
    return clean(f"{module}.{qualname}" if module else qualname)


def type_name(value):
    return class_label(type(value))


def under_test(cls):
    """Whether a class (or function) is defined by the code under test."""
    return str(getattr(cls, "__module__", None) or "").startswith("_cc_")


def short(name):
    return name.rsplit(".", 1)[-1]


# A class name as class_label writes it: dotted identifiers (a qualname can hold "<locals>").
_DOTTED = re.compile(r"(?:[^\W\d]\w*|<\w+>)(?:\.(?:[^\W\d]\w*|<\w+>))*")


def exception_name(name):
    """An exception class's own name, for the text of a difference (engine.error_name reads names the same way).
    The code under test can name a class anything, as type("A.\\n::x", ...) does: a name that is not dotted
    identifiers is shown whole as a repr, so that neither a line break nor the part after its last dot is taken
    for the name."""
    name = str(name)
    if not name or _DOTTED.fullmatch(name):
        return short(name)
    return repr(name if len(name) <= 80 else name[:77] + "...")


def mapping_traits(value):
    """What, beyond its items, a mapping's type changes for callers: an order that == checks
    (OrderedDict), what a missing key does (Counter, defaultdict), and read-only views."""
    traits = []
    if isinstance(value, collections.OrderedDict):
        traits.append("ordered")
    if isinstance(value, types.MappingProxyType):
        traits.append("readonly")
    missing = None
    for cls in type(value).__mro__:
        if cls is dict or cls is object:
            break
        if "__missing__" in vars(cls):
            missing = cls
            break
    if missing is not None:
        if isinstance(value, collections.defaultdict):
            factory = value.default_factory
            label = clean(getattr(factory, "__qualname__", None) or repr(factory)) if factory is not None else "None"
            traits.append(f"missing=defaultdict({label})")
        else:
            traits.append(f"missing={short(clean(missing.__qualname__))}")
    return tuple(traits)


class Unreadable:
    """An attribute whose getter raised while the checker read it."""

    def __init__(self, error):
        self.error = error


def mask_slow(a, b):
    """The two forms with every part that either could not read in time (see read_attribute) made the
    same in both: a getter that waits, or is slow in one version, is not a difference."""
    if a == SLOW_FORM or b == SLOW_FORM:
        return SLOW_FORM, SLOW_FORM
    if type(a) is tuple and type(b) is tuple and len(a) == len(b) and a != b:
        pairs = [mask_slow(x, y) for x, y in zip(a, b)]
        return tuple(p[0] for p in pairs), tuple(p[1] for p in pairs)
    return a, b


class Large:
    """A module-level collection too big to copy on every call: its type and size (how many items it holds
    in all, see items_over) stand for it."""

    def __init__(self, label, size):
        self.label = label
        self.size = size


READ_SECONDS = [1.0]   # a getter's time limit while the checker reads state: the call's (see _run_call)
_SLOW_GETTERS = set()  # (class, name) of the getters that ran out of time during this call: not read again in it
# (class, name) of the getters left out while the module's data was read during this call (one that ran out of
# time, or a kept one not due to be tried): the class's other module objects are not read again in the call's
# readings of the module's data (before and after it), which bounds what a class of slow module objects costs,
# but the call's result, arguments and instance are read as ever, so that a fresh copy, which tries a kept getter
# at its first calls, reads them as a long-lived one does.  Leaving a part out only ever hides a difference.
_SLOW_MODULE_GETTERS = set()
# The getters of module-level objects that ran out of time, by (id, name): [object, the call count of its copy,
# the call at which it is tried again, the gap before the next try, the tries in a row it was still slow].  A
# module object's slow getter would otherwise cost a time limit before and after every call.  It is tried
# again, given KEPT_SECONDS, at each of the next KEPT_TRIES calls, then at gaps that double (the 6th, 10th,
# 18th... call after it was kept), so one that stays slow costs a few tries, not one per call; between tries it
# is left out, and so is the getter on the class's other module objects for the rest of the call's readings of
# the module's data (_SLOW_MODULE_GETTERS), never on the call's result.  Once it finishes in that time (a cache
# it waited for has been filled) it is read as any getter is.  The count is its copy's own: the two versions run
# the same calls, so they try it at the same calls.  The objects are kept, so that their ids stay theirs.
_SLOW_KEPT = {}
KEPT_SECONDS = 0.05
KEPT_TRIES = 4
CALLS = [None]   # the call count of the copy whose call is running (see _run_call and World.calls)
CUT = [None]     # the getters cut short in the copy whose call is running (see _run_call and World.cut)
READING_MODULE = [False]   # whether the module's data is being read (see module_snapshot and canon_left)
SLOW_FORM = ("unreadable", "timed out")
SLOW_READS = [0]       # getters found too slow (or known to be), so far


def read_attribute(value, name):
    """A property's value as a caller would read it, or Unreadable: what its getter raised, the recursion
    limit included (a getter that calls itself is the getter's fault, not the call's), or that it ran out
    of time (a getter that waits for something), which is never a difference (see mask_slow)."""
    key = (type(value), name)
    if key in _SLOW_GETTERS or (READING_MODULE[0] and key in _SLOW_MODULE_GETTERS):
        SLOW_READS[0] += 1
        return Unreadable("timed out")
    kept = _SLOW_KEPT.get((id(value), name))
    if kept is not None and kept[1][0] < kept[2]:   # not due to be tried: as at its last try
        if READING_MODULE[0]:
            _SLOW_MODULE_GETTERS.add(key)
        SLOW_READS[0] += 1
        return Unreadable("timed out")
    mark = len(TOUCHED)
    limit = timeout(min(KEPT_SECONDS, READ_SECONDS[0]) if kept is not None else READ_SECONDS[0])
    try:
        with limit:
            RECORDING[0] += 1   # (the getter is code under test: see StandIn)
            try:
                got = getattr(value, name)
            finally:
                RECORDING[0] -= 1
    except CallTimeout:
        if not limit.fired:
            raise
        del TOUCHED[mark:]
        # The getter stopped where the interruption found it, which no caller would see: one that took a lock
        # and releases it after its wait (not in a finally clause) keeps it, and what is read or run in this
        # copy afterwards (the result's own getter, a later call) may differ for that alone.  A difference
        # found in this copy is reported with that caveat (see the counterexample's cut_short).
        label = f"{class_label(type(value))}.{name}"
        if CUT[0] is not None and label not in CUT[0] and len(CUT[0]) < 3:
            CUT[0].append(label)
        (_SLOW_MODULE_GETTERS if READING_MODULE[0] else _SLOW_GETTERS).add(key)
        if kept is not None:   # still slow: tried at the next call, or, after KEPT_TRIES tries, after twice the gap
            kept[4] += 1
            if kept[4] >= KEPT_TRIES:
                kept[3] *= 2
            kept[2] = kept[1][0] + kept[3]
        elif READING_MODULE[0] and CALLS[0] is not None:
            _SLOW_KEPT[(id(value), name)] = [value, CALLS[0], CALLS[0][0] + 1, 1, 0]
        SLOW_READS[0] += 1
        return Unreadable("timed out")
    except MemoryError:
        raise
    except StubTouched:
        got = Unreadable("unavailable")
        del TOUCHED[mark:]
    except Exception as error:   # RecursionError among them
        note_lack(error)
        got = Unreadable(type_name(error))
        del TOUCHED[mark:]
        note_escape(error)
    if kept is not None:   # it finished in time: read as any getter is from now on
        del _SLOW_KEPT[(id(value), name)]
    return got


METHOD_LIKE = (types.FunctionType, types.BuiltinFunctionType, types.MethodType, staticmethod, classmethod, type,
               types.MethodDescriptorType, types.WrapperDescriptorType, types.ClassMethodDescriptorType,
               types.GetSetDescriptorType, types.MemberDescriptorType)


def object_state(value):
    """(stored, getters): what a caller reads from an object.  stored: the attributes it stores (its __dict__
    and slots) and, for classes of the code under test, the public class-level data it shows through the
    instance; getters: the names of the properties it shows, read afterwards (see Canon.attributes).  An
    attribute turned into a property, a class-level default moved into __init__, or a plain class turned
    into a dataclass therefore reads the same."""
    state, getters = {}, []
    try:
        state.update(vars(value))
    except TypeError:
        pass
    for cls in type(value).__mro__:
        for slot in getattr(cls, "__slots__", ()) or ():
            if not isinstance(slot, str) or slot in ("__dict__", "__weakref__"):
                continue
            name = f"_{cls.__name__.lstrip('_')}{slot}" if slot.startswith("__") and not slot.endswith("__") else slot
            if name not in state:
                try:
                    state[name] = getattr(value, name)
                except AttributeError:
                    pass
    for cls in type(value).__mro__:
        if not under_test(cls):
            continue
        for name, member in list(vars(cls).items()):
            if name.startswith("_") or name in state or name in getters:   # (a subclass's member hides its bases')
                continue
            if isinstance(member, (property, functools.cached_property)):
                getters.append(name)
            elif isinstance(member, METHOD_LIKE) or callable(member) or hasattr(type(member), "__get__"):
                continue
            else:
                state[name] = member
    return state, getters


# -- returned functions: compared by what they do when called ----------------------

PROBE_VALUES = (0, 1, -1, 2, 10, 0.5, "", "a", "Ab c", None, (1, 2, 3), [0, 1])
GETTERS = (operator.itemgetter, operator.attrgetter, operator.methodcaller)
CALLABLE_TYPES = (types.FunctionType, types.BuiltinFunctionType, types.MethodType, functools.partial,
                  types.MethodDescriptorType, types.WrapperDescriptorType, types.MethodWrapperType,
                  types.ClassMethodDescriptorType) + GETTERS
MAX_PROBED = 2   # returned functions probed per call (others are compared by name)


def callable_kind(value):
    if isinstance(value, types.FunctionType):
        return "function"
    if isinstance(value, types.MethodType):
        return "method"
    if isinstance(value, functools.partial):
        return "partial"
    if isinstance(value, GETTERS):
        return "getter"
    return "builtin"


def callable_label(value):
    if isinstance(value, functools.partial):
        return f"partial({callable_label(value.func)})"
    if isinstance(value, GETTERS):
        return clean(repr(value))
    target = value.__func__ if isinstance(value, types.MethodType) else value
    module = getattr(target, "__module__", None)
    if module is None and getattr(target, "__objclass__", None) is not None:
        module = target.__objclass__.__module__
    qualname = getattr(target, "__qualname__", None) or getattr(target, "__name__", None) or type(target).__qualname__
    if under_test(target):
        return clean(str(qualname))
    return clean(f"{module}.{qualname}" if module else str(qualname))


def arity(fn):
    """(positional arguments to pass, optional parameters that can be passed by keyword), or
    None when the callable needs keyword-only arguments the probes cannot guess."""
    try:
        signature = inspect.signature(fn, follow_wrapped=False)
    except (TypeError, ValueError):
        return 1, ()
    required, optional, variadic = 0, [], False
    for p in signature.parameters.values():
        if p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD):
            if p.default is p.empty:
                required += 1
            elif p.kind is p.POSITIONAL_OR_KEYWORD:
                optional.append(p.name)
        elif p.kind is p.VAR_POSITIONAL:
            variadic = True
        elif p.kind is p.KEYWORD_ONLY and p.default is p.empty:
            return None
    if required == 0 and variadic:
        required = 1
    return min(required, 3), tuple(optional)


def probe_pool(seeds):
    pool, seen = [], set()

    def add(v):
        key = (type(v).__name__, repr(v))
        if key not in seen:
            seen.add(key)
            pool.append(v)

    for s in seeds:
        if isinstance(s, int) and not isinstance(s, bool):
            for v in (s - 1, s, s + 1):
                add(v)
        elif isinstance(s, (bool, float, str, bytes)):
            add(s)
    for v in PROBE_VALUES:
        add(v)
    return pool[:14]


def probe_calls(fn, seeds):
    shape = arity(fn)
    if shape is None:
        return []
    n, optional = shape
    pool = probe_pool(seeds)
    if n == 0:
        calls = [((), {})]
    elif n == 1:
        calls = [((v,), {}) for v in pool]
    elif n == 2:
        calls = [((a, b), {}) for a in pool[:5] for b in pool[:5]]
    else:
        calls = [(tuple(pool[(i + j) % len(pool)] for j in range(n)), {}) for i in range(8)]
    if optional and calls:
        calls.append((calls[min(1, len(calls) - 1)][0], {optional[0]: pool[0]}))
    return calls


def seeds_of(values, out=None, depth=0):
    """Plain values (numbers, strings) in a call's arguments, to build probe inputs from."""
    out = [] if out is None else out
    for v in values:
        if len(out) >= 8:
            break
        if isinstance(v, (bool, int, float, str, bytes)) and not isinstance(v, enum.Enum):
            out.append(v)
        elif depth < 1 and isinstance(v, (list, tuple, set, frozenset)):
            seeds_of(list(v)[:4], out, depth + 1)
        elif depth < 1 and isinstance(v, dict):
            seeds_of(list(v.values())[:4], out, depth + 1)
    return out


def run_probes(fn, seeds):
    """Call a returned function the way a caller would, on a few inputs built from the call's
    own arguments and plain values: ("ret", form) or ("raise", exception type) for each."""
    out = []
    for args, kwargs in probe_calls(fn, seeds):
        mark = len(TOUCHED)
        try:
            args, kwargs = copy.deepcopy(args), copy.deepcopy(kwargs)
            result = recorded(fn, *args, **kwargs)
            try:
                probe = Canon(probing=False)
                out.append(("ret", probe.placed(probe(result, ("probe",)))[0]))
            finally:
                # A returned async function's coroutine is compared by its name, never run.  Closed here, while nothing
                # else holds it, it does not report that it was never awaited when it is freed, which Python prints
                # on standard error only the first time (so in one version's output and not the other's).
                if inspect.iscoroutine(result) and inspect.getcoroutinestate(result) == "CORO_CREATED" \
                        and sys.getrefcount(result) <= 2:
                    result.close()
        except (CallTimeout, RecursionError, MemoryError):
            raise
        except StubTouched:
            del TOUCHED[mark:]
            out.append(("unavailable",))
        except Exception as error:
            note_lack(error)
            del TOUCHED[mark:]
            out.append(("raise", type_name(error)))
            note_escape(error)
    return tuple(out)


def fill(form, results):
    """The form with each pending function's probe results put in."""
    if not isinstance(form, tuple) or not form:
        return form
    if form[0] == "callable" and len(form) == 4 and isinstance(form[3], tuple) and form[3][:1] == ("pending",):
        return form[:3] + (results[form[3][1]],)
    return tuple(fill(x, results) if isinstance(x, tuple) else x for x in form)


# -- returned context managers: compared by what a with-statement does ----------------

class ProbeError(Exception):
    """Raised inside a with-block by the checker, to see how a context manager handles an error."""


def is_context_manager(value):
    t = type(value)
    if not (hasattr(t, "__enter__") and hasattr(t, "__exit__")) or isinstance(value, type):
        return False
    return under_test(t) or t.__module__ == "contextlib"


SEVERE = (CallTimeout, StubTouched, RecursionError, MemoryError)


def raised_protocol(again):
    """A second call's context manager with an exception raised inside its with-block: whether
    it suppressed the error, and the arguments and instance afterwards (a missing finally
    shows here)."""
    try:
        result, args, kwargs, instance = again()
    except SEVERE:
        raise
    except Exception as error:
        note_lack(error)
        note_escape(error)
        return ("call raised", type_name(error))
    if not is_context_manager(result):
        return ("not a context manager",)
    try:
        recorded(result.__enter__)
    except SEVERE:
        raise
    except Exception as error:
        note_lack(error)
        note_escape(error)
        return ("enter raised", type_name(error))
    error = ProbeError("raised inside the with-block")
    try:
        outcome = "suppressed" if recorded(result.__exit__, ProbeError, error, None) else "propagated"
    except ProbeError:
        outcome = "propagated"
    except SEVERE:
        raise
    except Exception as exc:
        note_lack(exc)
        note_escape(exc)
        outcome = "exit raised " + type_name(exc)
    after = Canon(consume=False)
    return (outcome,) + after.placed(after(list(args), ("args",)), after(dict(kwargs), ("kwargs",)), after(instance, ("self",)))


LOCKS = (type(threading.Lock()), type(threading.RLock()), threading.Event, threading.Condition, threading.Semaphore)
DATA_TYPES = (type(None), bool, int, float, complex, str, bytes, tuple, frozenset, list, dict, set, bytearray,
              collections.deque, re.Pattern, enum.Enum, random.Random) + SIMPLE


MODULE_ITEMS = 10_000   # items in all, nested ones included, above which a module-level value is not copied


def module_data(module):
    """The data a module holds at module level (what one call can change for the next)."""
    out = {}
    for name, value in list(vars(module).items()):
        if name.startswith("__") or is_stub(value) or isinstance(value, StubBase):
            continue
        if isinstance(value, DATA_TYPES) or (under_test(type(value)) and not isinstance(value, type) and not callable(value)):
            size = items_over(value, MODULE_ITEMS)
            if size is not None:
                value = Large(type_name(value), size)
            out[name] = value
    return out


_CONTAINERS = ((list, list.__iter__, list.__len__), (tuple, tuple.__iter__, tuple.__len__),
               (dict, dict.values, dict.__len__), (set, set.__iter__, set.__len__),
               (frozenset, frozenset.__iter__, frozenset.__len__), (collections.deque, collections.deque.__iter__,
                                                                   collections.deque.__len__))


LARGE_CAP = 20 * MODULE_ITEMS   # items counted at most for the size of a value too big to copy (see items_over)
_SCALARS = frozenset({int, float, complex, str, bytes, bool, type(None)})
_IMMUTABLE = frozenset({tuple, frozenset})   # (exact types: a flat table of these is counted in C)
_LEAVES = (enum.Enum, BaseException, int, float, str, bytes)   # objects the forms show as one value (see Canon.form)


def _counted_as_object(kind, cache):
    """Whether items_over counts an instance of this class by the names it shows, as Canon reads an object of
    the code under test: not an enum member, an exception, a subclass of int, float, str or bytes, or an
    iterator (read unread, see Canon.container), which the forms show as one value."""
    if kind not in cache:
        def defines(name):
            return any(name in vars(k) for k in kind.__mro__)
        cache[kind] = under_test(kind) and not issubclass(kind, _LEAVES) and not (defines("__next__") and defines("__iter__"))
    return cache[kind]


def _names_shown(attributes, getters, data):
    """How many names an object shows a caller, as the grading compares them: its public ones (what it stores,
    its properties, its class-level data), each once.  A private name is left out, as the grading leaves an
    attribute added or removed out (an attribute turned into a property that reads a private one counts the
    same); what a private attribute holds is still counted, through its value."""
    public = {k for k in attributes if not (type(k) is str and k.startswith("_"))}
    return len(public | getters | data.keys())


def _shown_by_class(cls, cache):
    """(names of the properties, {name: value} of the class-level data) that a class of the code under test
    shows through its instances, as object_state reads them (the first class in the MRO that has a name wins)."""
    if cls not in cache:
        getters, data = set(), {}
        for klass in cls.__mro__:
            if not under_test(klass):
                continue
            for name, member in list(vars(klass).items()):
                if name.startswith("_") or name in data or name in getters:
                    continue
                if isinstance(member, (property, functools.cached_property)):
                    getters.add(name)
                elif not (isinstance(member, METHOD_LIKE) or callable(member) or hasattr(type(member), "__get__")):
                    data[name] = member
        cache[cls] = (getters, data)
    return cache[cls]


def items_over(value, budget, cap=LARGE_CAP):
    """How many items the value holds in all, if more than `budget`; else None.  Items are counted through
    nested lists, tuples, dicts (their values), sets, deques, bytearrays (64 bytes as one item) and objects
    of the code under test, without running any of the program's own code.  The count follows the rules the
    checker's forms follow (see Canon), so that what they read as the same counts the same:

    - an object counts the public names a caller reads from it (object_state): what it stores, the
      class-level data it shows and its properties, each once (a property's value is not read: its getter is
      code), and everything it stores is counted through; so an attribute turned into a property (one that
      reads a private attribute), or a class-level default moved into __init__, counts the same;
    - what the forms show as one value (an enum member, an exception, an unread iterator) counts as one;
    - a mutable container or object met twice (shared, or in a cycle) counts once, as the forms show it
      once; a tuple or frozenset counts each time it is met, as the forms show it each time, so a tuple
      shared rather than built again counts the same.

    The count goes on to the end, so that it does not depend on the order things were put in (an object's
    attributes, a dict's keys), up to `cap` items; past that, the size is "more than" the cap, with the
    number of items at the top level, so that a call that adds or removes one there still changes it."""
    stack, count, seen, classes, objects = [value], 0, set(), {}, {}
    while stack:
        item = stack.pop()
        kind = type(item)
        if kind in _SCALARS:
            continue
        if kind not in _IMMUTABLE:
            if id(item) in seen:
                continue
            seen.add(id(item))
        if kind is bytearray:
            count += len(item) // 64
        elif not isinstance(item, type) and _counted_as_object(kind, objects):
            try:
                attributes = object.__getattribute__(item, "__dict__")
            except Exception:
                continue
            if type(attributes) is dict:
                getters, data = _shown_by_class(kind, classes)
                count += _names_shown(attributes, getters, data)
                stack.extend(dict.values(attributes))
                stack.extend(v for k, v in data.items() if k not in attributes)
        else:
            for base, iterate, length in _CONTAINERS:
                if isinstance(item, base):
                    count += length(item)
                    kinds = set(map(type, iterate(item)))   # (in C: a flat table costs no Python loop)
                    if kinds <= _SCALARS:
                        break
                    if kinds <= _IMMUTABLE and set(map(type, itertools.chain.from_iterable(iterate(item)))) <= _SCALARS:
                        count += sum(map(len, iterate(item)))   # rows of plain values, in C too
                        break
                    stack.extend(iterate(item))
                    break
        if count > cap:
            return f"more than {cap} items in all ({top_level(value, classes)} at the top level)"
    return count if count > budget else None


def top_level(value, classes):
    """How many items a value holds at its top level, counted as items_over counts them."""
    if not isinstance(value, type) and _counted_as_object(type(value), {}):
        try:
            attributes = object.__getattribute__(value, "__dict__")
            getters, data = _shown_by_class(type(value), classes)
            return _names_shown(attributes, getters, data)
        except Exception:
            return 0
    for base, _, length in _CONTAINERS:
        if isinstance(value, base):
            return length(value)
    return len(value) // 64 if isinstance(value, bytearray) else 0


def place(registry, sites, forms):
    """The forms with each shared object's full form at the first place a walk of the finished forms meets it
    (in their order, each part in its own order: attributes and module data by name, lists by index), and a
    reference ("ref", path, form) at every other place, wherever the reading happened to meet it first.  The
    reading cannot always go in that order (what an object stores is read before its getters run, see
    Canon.attributes), and an object met first through a getter in one version and through a stored
    attribute in the other must not look shared in another way.  An object's form is the one read when it
    was first met; only where it sits, and the paths inside it, change."""
    if "reorder" not in sites:   # the reading went in the forms' order (see Canon.out_of_order): nothing moves
        return forms
    full = {id(entry[1]): oid for oid, entry in registry.items() if entry[1] is not None}
    home, emitted = {}, {}

    def moved(path, formed, final):
        return final + path[len(formed):] if path[:len(formed)] == formed else path

    def occurrence(oid, path):
        if oid not in home:   # first met here: the full form goes here
            home[oid] = path
            emitted[oid] = None
            formed, form = registry[oid][0], registry[oid][1]
            emitted[oid] = parts(form, formed, path)
            return emitted[oid]
        target = emitted[oid]
        return ("ref", home[oid], target if target is not None else ("cycle",))

    def walk(node, formed, final):   # formed -> final: where the object around this part was read, and goes
        if type(node) is not tuple or not node:
            return node
        site = sites.get(id(node))
        if site is not None and site[2] is node:
            return occurrence(site[0], moved(site[1], formed, final))
        oid = full.get(id(node))
        if oid is not None and registry[oid][1] is node:
            return occurrence(oid, moved(registry[oid][0], formed, final))
        return parts(node, formed, final)

    def parts(node, formed, final):
        out = tuple(walk(x, formed, final) for x in node)
        return node if all(a is b for a, b in zip(out, node)) else out

    return tuple(walk(form, (), ()) for form in forms)


class Canon:
    """Plain-data forms of values that can be compared across the two versions.

    Mutable objects (lists, dicts, sets, objects with attributes) are numbered by
    where they are first met; meeting one again gives ("ref", path, form), so two
    places that hold the same object differ from two places holding equal copies.
    The value and the arguments' state share one registry: a result that is an
    argument shows up as a reference in the state.  consume=False leaves iterators
    in the arguments unread (reading them would change the state being recorded), and
    leaves context managers unentered.  Returned functions are recorded as pending and
    called afterwards (see run_probes), so their calls do not show in the state.
    """

    def __init__(self, consume=True, registry=None, probing=True, seeds=(), sites=None):
        self.consume = consume
        self.registry = {} if registry is None else registry
        self.sites = {} if sites is None else sites   # the references made, for place (shared with the registry)
        self.getting = []   # (path of an object, name of its getter) whose value is being read, innermost last
        self.alive = []
        self.probing = probing and consume
        self.pending = []
        self.seeds = list(seeds)
        self.top_cm = False
        self.read_errors = []     # exceptions iterators raised while this form read them, in order
        self.opened = []          # generators this form read (see close_generators)

    def __call__(self, value, path):
        return self.form(value, 0, path)

    def placed(self, *forms):
        """The forms (made with this registry, in this order) with shared objects placed as place does."""
        return place(self.registry, self.sites, forms)

    def out_of_order(self, path, target):
        """Whether a reference made at `path` to an object read first at `target` may sit before it in the
        finished forms.  The reading goes in their order (module data in name order too, see canon_left)
        everywhere but an object's getters, read after what it stores though a getter's name may come first,
        and a set's elements, put in order once read; place has nothing to move unless this held once."""
        if ("e",) in path or ("e",) in target:
            return True
        for where, name in self.getting:
            n = len(where)
            if len(target) > n and target[:n] == where and target[n][0] == "a" and str(target[n][1]) > str(name):
                return True
        return False

    def form(self, value, depth, path):
        if depth > 12:
            return ("depth",)
        if is_stub(value) or isinstance(value, StubBase):
            TOUCHED.append("result holds an unavailable value")
            raise StubTouched("result", "returned")
        if value is PROBE:
            return ("probe",)
        t = type(value)
        if value is None or t in (bool, int, str, bytes):
            return (t.__name__, value)
        if t is float:
            if value != value:
                return ("float", "nan")
            if value == 0.0 and math.copysign(1.0, value) < 0:
                return ("float", "-0.0")
            return ("float", value)
        if t is complex:
            return ("complex", self.form(value.real, depth + 1, path), self.form(value.imag, depth + 1, path))
        if isinstance(value, Unreadable):
            return ("unreadable", value.error)
        if isinstance(value, Large):
            return ("large", value.label, value.size)
        if isinstance(value, enum.Enum):
            base = next((b for b in (int, str, float, bytes) if isinstance(value, b)), None)
            if base is not None:   # IntEnum, StrEnum, (str, Enum): the member is also a plain value (== compares it)
                plain = str.__str__(value) if base is str else base(value)
                return ("enum", type_name(value), value.name, self.form(plain, depth + 1, path))
            return ("enum", type_name(value), value.name)
        if isinstance(value, memoryview):
            try:
                return ("memoryview", value.tobytes(), value.format, tuple(value.shape or ()))
            except (ValueError, TypeError):
                return ("memoryview", "released")
        if isinstance(value, (io.StringIO, io.BytesIO)):
            try:
                return ("stream", type_name(value), value.getvalue(), value.tell())
            except ValueError:
                return ("stream", type_name(value), "closed")
        if isinstance(value, SIMPLE):
            return ("value", type_name(value), clean(repr(value)))
        if isinstance(value, random.Random):
            return ("rng", type_name(value), hash(value.getstate()) & 0xFFFFFFFF)
        if isinstance(value, logging.Logger):
            return ("value", "logging.Logger", clean(value.name))
        if isinstance(value, LOCKS):
            return ("value", type_name(value), "")
        if isinstance(value, (int, str, bytes, float)):
            base = int if isinstance(value, int) else str if isinstance(value, str) else bytes if isinstance(value, bytes) else float
            return ("sub", type_name(value), self.form(base(value), depth + 1, path))
        if issubclass(t, loop_types()):
            return LOOP_FORM
        tracked = self.tracked(value)
        if tracked:
            entry = self.registry.get(id(value))
            if entry is not None:
                ref = ("ref", entry[0], entry[1] if entry[1] is not None else ("cycle",))
                self.sites[id(ref)] = (id(value), path, ref)
                if "reorder" not in self.sites and self.out_of_order(path, entry[0]):
                    self.sites["reorder"] = True
                return ref
            entry = [path, None]
            self.registry[id(value)] = entry
            self.alive.append(value)
        form = self.container(value, t, depth, path)
        if tracked:
            # An object of its own (place tells a full form by its identity): a container's form can be a
            # constant shared by others, as an unread iterator's is.
            form = tuple(list(form))
            entry[1] = form
        return form

    @staticmethod
    def tracked(value):
        if isinstance(value, (list, dict, set, bytearray, collections.deque)):
            return True
        if isinstance(value, (tuple, frozenset, BaseException, type, re.Pattern, types.FunctionType, types.BuiltinFunctionType,
                              types.MethodType, types.ModuleType, types.GeneratorType)):
            return False
        return hasattr(value, "__dict__") or dataclasses.is_dataclass(value)

    def attributes(self, value, depth, path):
        """The object's attributes: the stored ones first, then its properties, each in name order.  A getter can
        change what the object stores (a cache it fills), and one that runs out of time stops partway (see
        read_attribute), so what the object stores is read before any getter runs; and in name order, not in
        the order the attributes were set, which two versions may do differently."""
        stored, getters = object_state(value)
        forms = [(k, self.form(v, depth + 1, path + (("a", k),))) for k, v in sorted(stored.items(), key=lambda kv: str(kv[0]))]
        for k in sorted(getters):
            self.getting.append((path, k))
            try:
                forms.append((k, self.form(read_attribute(value, k), depth + 1, path + (("a", k),))))
            finally:
                self.getting.pop()
        return tuple(sorted(forms, key=lambda kv: str(kv[0])))

    def future(self, value, depth, path):
        """An asyncio task or future, by its outcome: its state, and its result or its exception.  Not by its repr,
        which holds the number asyncio gives each new task ("Task-12": no two runs agree on it), the code's file and
        line, and the name of the function the coroutine runs, which a caller cannot see (see child.relax); nor by the
        task's name, which is there for debugging."""
        state = {"PENDING": "pending", "CANCELLED": "cancelled", "FINISHED": "done"}.get(value._state, str(value._state))
        attrs = [("state", ("str", state))]
        if state == "done":
            error = value._exception   # (value.exception() would also stop the task reporting it was never retrieved)
            if error is not None:
                attrs.append(("exception", self.form(error, depth + 1, path + (("a", "exception"),))))
            else:
                attrs.append(("result", self.form(value._result, depth + 1, path + (("a", "result"),))))
        return ("object", type_name(value), tuple(sorted(attrs, key=lambda kv: kv[0])))

    def primitive(self, value, base, kind, depth, path):
        """An asyncio lock, event, condition, semaphore, barrier, queue, timeout or callback handle, by what a caller
        can see of it: whether it is locked or set, the count a semaphore has left, the items a queue holds (in the
        order they come out) and the tasks it still waits for, what a handle will call and with what, and whether it
        was cancelled.  Not by what it keeps to do its work: the futures waiting on it and the event loop it is bound
        to (see LOOP_FORM), whose selector holds file descriptors no two copies share, nor a timer's clock reading,
        which no two runs share either.  Attributes that a subclass adds are compared as an object's are."""
        public = []
        if kind in ("lock", "condition", "semaphore"):
            public.append(("locked()", value.locked))
        if kind == "event":
            public.append(("is_set()", value.is_set))
        if kind == "semaphore":
            public.append(("<value>", lambda: value._value))
            if hasattr(value, "_bound_value"):
                public.append(("<bound>", lambda: value._bound_value))
        if kind == "barrier":
            public += [("parties", lambda: value.parties), ("n_waiting", lambda: value.n_waiting),
                       ("broken", lambda: value.broken)]
        if kind == "queue":
            public += [("maxsize", lambda: value.maxsize), ("<items>", lambda: queued(value)),
                       ("<unfinished tasks>", lambda: value._unfinished_tasks)]
            if hasattr(value, "_is_shutdown"):   # Python 3.13 and later
                public.append(("<shut down>", lambda: value._is_shutdown))
        if kind == "timeout":
            public.append(("expired()", value.expired))
        if kind == "handle":
            public += [("cancelled()", value.cancelled), ("<callback>", lambda: value._callback),
                       ("<args>", lambda: value._args)]
        stored, getters = {}, []
        if type(value) is not base:   # a subclass: what it adds
            stored, getters = object_state(value)
            inner = base_names(base)
            stored = {k: v for k, v in stored.items() if (k not in inner if inner is not None else not str(k).startswith("_"))}
        forms = []
        for name, read in sorted(public + [(k, (lambda v=v: v)) for k, v in stored.items()], key=lambda part: str(part[0])):
            try:
                got = read()
            except SEVERE:
                raise
            except Exception as error:
                got = Unreadable(type_name(error))
            where = path + (("a", name),)
            if name == "<callback>" and isinstance(got, CALLABLE_TYPES):   # named, not probed: a handle is not a result
                forms.append((name, ("callable", callable_label(got), callable_kind(got), ())))
            else:
                forms.append((name, self.form(got, depth + 1, where)))
        for k in sorted(getters):
            self.getting.append((path, k))
            try:
                forms.append((k, self.form(read_attribute(value, k), depth + 1, path + (("a", k),))))
            finally:
                self.getting.pop()
        return ("object", type_name(value), tuple(sorted(forms, key=lambda kv: str(kv[0]))))

    def context_manager(self, value, depth, path):
        """What a with-statement does with it: the value the block gets (a snapshot taken inside
        the block) and how it exits.  Kept apart from the registry of shared objects: what the
        manager holds on to is its own business."""
        label = type_name(value)
        own = Canon(probing=False)
        attrs = own.placed(own.attributes(value, depth, path))[0] if under_test(type(value)) else ()
        try:
            entered = recorded(value.__enter__)
        except SEVERE:
            raise
        except Exception as error:
            note_lack(error)
            note_escape(error)
            return ("cm", label, ("enter raised", type_name(error)), None, attrs)
        inner = Canon(probing=False)
        inside = inner.placed(inner.form(entered, depth + 1, path + (("a", "<with>"),)))[0]
        try:
            exit_form = ("exit", bool(recorded(value.__exit__, None, None, None)))
        except SEVERE:
            raise
        except Exception as error:
            note_lack(error)
            note_escape(error)
            exit_form = ("exit raised", type_name(error))
        if depth == 0:
            self.top_cm = True
        return ("cm", label, (inside, exit_form), None, attrs)

    def container(self, value, t, depth, path):
        form = self.form
        if isinstance(value, (list, tuple)):
            items = tuple(form(v, depth + 1, path + (("i", i),)) for i, v in enumerate(value))
            if t in (list, tuple):
                return (t.__name__, items)
            fields = getattr(value, "_fields", None)
            base = "list" if isinstance(value, list) else "tuple"
            return ("seq", type_name(value), base, items, tuple(fields) if fields else None)
        if isinstance(value, bytearray):
            return ("bytearray", bytes(value))
        if isinstance(value, collections.deque):
            items = tuple(form(v, depth + 1, path + (("i", i),)) for i, v in enumerate(list(value)))
            return ("deque", type_name(value), items, value.maxlen)
        if isinstance(value, (dict, types.MappingProxyType)):
            items = []
            for k, v in list(value.items()):
                key = form(k, depth + 1, path + (("key",),))
                items.append((key, form(v, depth + 1, path + (("k", key),))))
            if t is dict:
                return ("dict", tuple(items))
            return ("mapping", type_name(value), tuple(items), mapping_traits(value))
        if t in DICT_VIEWS:
            kind = DICT_VIEWS[t]
            if kind == "items":
                return ("items", tuple((form(k, depth + 1, path + (("key",),)), form(v, depth + 1, path + (("e",),))) for k, v in value))
            return (kind, tuple(form(v, depth + 1, path + (("e",),)) for v in value))
        if isinstance(value, (set, frozenset)):
            items = tuple(sorted((form(v, depth + 1, path + (("e",),)) for v in value), key=repr))
            if t in (set, frozenset):
                return (t.__name__, items)
            return ("sset", type_name(value), "set" if isinstance(value, set) else "frozenset", items)
        if isinstance(value, BaseException):
            return ("exception", type_name(value), form(value.args, depth + 1, path + (("a", "args"),)))
        if isinstance(value, type):
            return ("callable", class_label(value), "class", ())
        if isinstance(value, CALLABLE_TYPES):
            label, kind = callable_label(value), callable_kind(value)
            if self.probing and len(self.pending) < MAX_PROBED:
                self.pending.append(value)
                return ("callable", label, kind, ("pending", len(self.pending) - 1))
            return ("callable", label, kind, ())
        if isinstance(value, types.GeneratorType) or (not isinstance(value, StandIn) and hasattr(value, "__next__") and hasattr(value, "__iter__")):
            if not self.consume:
                return ("iterator", ("unread",))
            if isinstance(value, types.GeneratorType):
                self.opened.append(value)
            items = []
            RECORDING[0] += 1   # (the iterator's code is code under test, see StandIn; the checker's reading is not)
            try:
                for item in value:
                    RECORDING[0] -= 1
                    try:
                        items.append(form(item, depth + 1, path + (("it", len(items)),)))
                    finally:
                        RECORDING[0] += 1
                    if len(items) >= 1000:
                        items.append(("truncated",))
                        break
            except (StubTouched, CallTimeout, RecursionError, MemoryError):
                raise
            except Exception as error:   # the iterator raised while it was read
                note_lack(error)
                items.append(("raised", type_name(error), clean(str(error))[:200]))
                self.read_errors.append(error)
                note_escape(error)
            finally:
                RECORDING[0] -= 1
            return ("iterator", tuple(items))
        if isinstance(value, re.Pattern):
            return ("pattern", value.pattern, value.flags)
        for base, kind in asyncio_primitives():
            if issubclass(t, base):
                return self.primitive(value, base, kind, depth, path)
        if type(value) in asyncio_futures():
            return self.future(value, depth, path)
        if self.consume and is_context_manager(value):
            return self.context_manager(value, depth, path)
        attrs = self.attributes(value, depth, path)
        if attrs or hasattr(value, "__dict__"):
            return ("object", type_name(value), attrs)
        return ("repr", type_name(value), clean(repr(value)))


def asyncio_futures():
    """asyncio's task and future classes, once asyncio is loaded (see Canon.future)."""
    asyncio = sys.modules.get("asyncio")
    return (asyncio.Future, asyncio.Task) if asyncio is not None and hasattr(asyncio, "Task") else ()


# An event loop, or a selector, wherever a result or a state holds one (an asyncio lock or a task keeps the loop it is
# bound to, an object may keep the running loop): one mark, the same in every copy.  Each copy's calls run in loops of
# their own (see CoroutineRun), whose selectors hold the file descriptors of their sockets, which no two copies share,
# and what a loop holds besides (its ready callbacks, its timers, its executor) is reachable only through it.
LOOP_FORM = ("value", "<event loop>", "")
_LOOP_TYPES = []    # (asyncio.AbstractEventLoop, selectors.BaseSelector), once asyncio is loaded
_PRIMITIVES = []    # (class, kind) for Canon.primitive, most specific first, once asyncio is loaded
_BASE_NAMES = {}    # class -> the attributes one of its instances stores (see base_names)


def loop_types():
    """The classes compared as LOOP_FORM, once asyncio is loaded (a check of plain functions need not load it)."""
    if not _LOOP_TYPES:
        asyncio = sys.modules.get("asyncio")
        if asyncio is None or not hasattr(asyncio, "AbstractEventLoop"):
            return ()
        import selectors
        _LOOP_TYPES.append((asyncio.AbstractEventLoop, selectors.BaseSelector))
    return _LOOP_TYPES[0]


def asyncio_primitives():
    """asyncio's synchronization primitives, queues, timeouts and callback handles (a timer handle is a handle), most
    specific first, with the kind Canon.primitive reads them as, once asyncio is loaded."""
    if not _PRIMITIVES:
        asyncio = sys.modules.get("asyncio")
        if asyncio is None or not hasattr(asyncio, "Task"):
            return ()
        kinds = [(asyncio.Lock, "lock"), (asyncio.Event, "event"), (asyncio.Condition, "condition"),
                 (asyncio.BoundedSemaphore, "semaphore"), (asyncio.Semaphore, "semaphore"),
                 (asyncio.PriorityQueue, "queue"), (asyncio.LifoQueue, "queue"), (asyncio.Queue, "queue"),
                 (asyncio.Handle, "handle")]
        if hasattr(asyncio, "Barrier"):   # Python 3.11 and later
            kinds.append((asyncio.Barrier, "barrier"))
        if hasattr(asyncio, "Timeout"):
            kinds.append((asyncio.Timeout, "timeout"))
        _PRIMITIVES.extend(kinds)
    return _PRIMITIVES


def base_names(base):
    """The attributes an instance of one of asyncio's classes stores for its own work (see Canon.primitive), from one
    made for the purpose, and the loop it binds itself to on first use; None if none can be made (a handle needs a
    loop)."""
    if base not in _BASE_NAMES:
        try:
            made = base(1) if base.__name__ == "Barrier" else base()
            _BASE_NAMES[base] = set(vars(made)) | {"_loop"}
        except Exception:
            _BASE_NAMES[base] = None
    return _BASE_NAMES[base]


def queued(queue):
    """The items an asyncio queue holds, in the order get() hands them out: a priority queue's heap in the order it
    pops (two versions that put the same items in another order hold another heap, and hand them out alike)."""
    items = list(queue._queue)
    if isinstance(queue, sys.modules["asyncio"].PriorityQueue):
        heap = list(items)
        try:
            return [heapq.heappop(heap) for _ in range(len(heap))]
        except SEVERE:
            raise
        except Exception:   # items that do not compare: as they lie
            return items
    return items


def canon(value):
    """The form of one value on its own (no shared registry)."""
    one = Canon()
    return one.placed(one(value, ("result",)))[0]


def module_snapshot(module):
    """Forms of a module's data before a call (compared with afterwards to see what the call changed)."""
    if module is None:
        return None
    snapshot = Canon(consume=False, probing=False)
    READING_MODULE[0] = True
    try:
        return {k: snapshot(v, ("module", ("a", k))) for k, v in module_data(module).items()}
    finally:
        READING_MODULE[0] = False


READ_ERROR = [None]


def canon_call(result, args, kwargs, instance, again=None, ctor=None, module=None, before=None, opened=None):
    """(value, state) forms of one call: its result, then what the call left behind: the
    arguments, the instance (and the arguments it was built from) and the module's data.
    opened, a list, gets the generators the result's form read.  _run_call reads the three parts
    (canon_value, canon_left, canon_finish) on clocks of their own."""
    reading, value = canon_value(result, args, kwargs, opened)
    state = canon_left(reading, args, kwargs, instance, ctor, module, before)
    return canon_finish(reading, value, state, again)


def canon_value(result, args, kwargs, opened=None):
    """(reading, value form) of a call's result.  Reading a returned iterator runs it: that is the call's work."""
    canon_ = Canon(seeds=seeds_of(list(args) + list(kwargs.values())))
    if opened is not None:
        canon_.opened = opened
    value = canon_(result, ("result",))
    # The error a returned iterator raised while it was read is the last one the reading met (an inner
    # iterator's error comes before it), kept so that _call can tell whether a raise statement raised it.
    READ_ERROR[0] = canon_.read_errors[-1] if canon_.read_errors else None
    return canon_, value


def canon_left(reading, args, kwargs, instance, ctor=None, module=None, before=None):
    """The state form: what the call left behind (read before any returned function is called)."""
    state_canon = Canon(consume=False, registry=reading.registry, sites=reading.sites)
    entries = [(("str", "args"), state_canon(list(args), ("args",))),
               (("str", "kwargs"), state_canon(dict(kwargs), ("kwargs",))),
               (("str", "self"), state_canon(instance, ("self",)))]
    if ctor is not None:
        entries.append((("str", "ctor"), state_canon(list(ctor[0]) + [dict(ctor[1])], ("ctor",))))
    if module is not None:   # (name, form before the call or None, form after) for each piece of module data
        data = module_data(module)
        before = before or {}
        READING_MODULE[0] = True
        try:
            rows = [(k, before.get(k), state_canon(v, ("module", ("a", k)))) for k, v in sorted(data.items(), key=lambda kv: kv[0])]
        finally:
            READING_MODULE[0] = False
        rows += [(k, form, ("deleted",)) for k, form in before.items() if k not in data]
        entries.append((("str", "module"), ("module-data", tuple(sorted(rows, key=lambda row: row[0])))))
    return ("dict", tuple(entries))


def canon_finish(reading, value, state, again=None):
    """(value, state) with shared objects placed (see place), and what the result's returned functions do when
    called, and how a returned context manager treats an exception, put in."""
    value, state = reading.placed(value, state)
    if reading.pending:
        results = [run_probes(fn, reading.seeds) for fn in reading.pending]
        value, state = fill(value, results), fill(state, results)
    if reading.top_cm and again is not None and isinstance(value, tuple) and value[:1] == ("cm",) and len(value) == 5:
        value = value[:3] + (raised_protocol(again),) + value[4:]
    return value, state


# -- reading forms -----------------------------------------------------------------

def path_text(path):
    """result[0], args[1], self.items, ... for a path the canonical form recorded."""
    if not path:
        return "result"
    out = path[0]
    if out == "args" and len(path) > 1 and path[1][0] == "i":
        out, path = f"argument {path[1][1] + 1}", path[1:]
    elif out == "kwargs" and len(path) > 1 and path[1][0] == "k":
        key = path[1][1]
        out, path = f"argument {key[1] if isinstance(key, tuple) and len(key) == 2 else key}", path[1:]
    elif out == "ctor" and len(path) > 1 and path[1][0] == "i":
        out, path = f"constructor argument {path[1][1] + 1}", path[1:]
    elif out == "module" and len(path) > 1 and path[1][0] == "a":
        out, path = f"module-level {path[1][1]}", path[1:]
    for step in path[1:]:
        if step[0] == "i":
            out += f"[{step[1]}]"
        elif step[0] == "k":
            out += f"[{pretty(step[1])}]"
        elif step[0] == "a":
            out += f".{step[1]}"
        elif step[0] == "it":
            out += f" (item {step[1]})"
        else:
            out += "[...]"
    return out


def deref(form):
    """The form with references to shared objects replaced by the objects' forms."""
    if not isinstance(form, tuple) or not form:
        return form
    if form[0] == "ref" and len(form) == 3:
        return deref(form[2])
    return tuple(deref(x) if isinstance(x, tuple) else x for x in form)


def refs(form, out=None):
    """(path of a reference, path it points to) for every reference in the form."""
    out = [] if out is None else out
    if isinstance(form, tuple) and form:
        if form[0] == "ref" and len(form) == 3:
            out.append(form[1])
            return out
        for x in form:
            if isinstance(x, tuple):
                refs(x, out)
    return out


def _sorted_items(items):
    return tuple(sorted(items, key=lambda kv: repr(kv[0]) if isinstance(kv, tuple) and len(kv) == 2 else repr(kv)))


def unordered(form):
    """The form with the order removed where Python's == ignores it.

    dict items, keys and items views, and plain mappings compare without order;
    OrderedDicts compare with it (OrderedDict == OrderedDict checks order), as do
    lists, tuples, iterators and dict.values() views.  Items are sorted rather than
    put in a set so that floating-point rounding can still be allowed afterwards.
    """
    if isinstance(form, tuple) and form:
        head = form[0]
        if head == "dict" and len(form) == 2:
            return (head, _sorted_items((unordered(k), unordered(v)) for k, v in form[1]))
        if head == "mapping" and len(form) == 4 and "ordered" not in form[3]:
            return (head, form[1], _sorted_items((unordered(k), unordered(v)) for k, v in form[2]), form[3])
        if head in ("keys", "items") and len(form) == 2:
            return (head, tuple(sorted((unordered(x) for x in form[1]), key=repr)))
        if head == "object" and len(form) == 3:
            return (head, form[1], tuple((name, unordered(x)) for name, x in form[2]))
        return tuple(unordered(x) if isinstance(x, tuple) else x for x in form)
    return form


def private_names(form, out=None):
    out = set() if out is None else out
    if isinstance(form, tuple) and form:
        if form[0] == "object" and len(form) == 3:
            out.update(str(k) for k, _ in form[2] if str(k).startswith("_"))
        for x in form:
            if isinstance(x, tuple):
                private_names(x, out)
    return out


ALL_PRIVATE = None


def strip_private(form, names=ALL_PRIVATE):
    """The form without private attributes (all of them, or those named)."""
    if not isinstance(form, tuple) or not form:
        return form
    if form[0] == "object" and len(form) == 3:
        if names is ALL_PRIVATE and form[1] != "<module>" and not any(not str(k).startswith("_") for k, _ in form[2]):
            # An object whose whole state is private (a stack keeping self._items): that state is what it holds.
            return ("object", form[1], tuple((k, strip_private(v, names)) for k, v in form[2]))
        keep = tuple((k, strip_private(v, names)) for k, v in form[2]
                     if not (str(k).startswith("_") and (names is ALL_PRIVATE or str(k) in names)))
        return ("object", form[1], keep)
    return tuple(strip_private(x, names) if isinstance(x, tuple) else x for x in form)


def widen(form):
    """The form with subtypes that keep their base type's behaviour turned into the base:
    a NamedTuple into a tuple, an OrderedDict into a dict, a str subclass into str.
    Not mappings whose missing keys behave differently, nor read-only views."""
    if not isinstance(form, tuple) or not form:
        return form
    head = form[0]
    if head == "seq" and len(form) == 5:
        return (form[2], tuple(widen(x) for x in form[3]))
    if head == "mapping" and len(form) == 4 and not any(t.startswith("missing") or t == "readonly" for t in form[3]):
        return ("dict", tuple((widen(k), widen(v)) for k, v in form[2]))
    if head == "sub" and len(form) == 3:
        return widen(form[2])
    if head == "enum" and len(form) == 4:
        return widen(form[3])
    if head == "sset" and len(form) == 4:
        return (form[2], tuple(widen(x) for x in form[3]))
    return tuple(widen(x) if isinstance(x, tuple) else x for x in form)


def _number(form):
    head = form[0]
    if head in ("int", "bool") and len(form) == 2:
        return int(form[1])
    if head == "float" and len(form) == 2:
        return 0.0 if form[1] == "-0.0" else float("nan") if form[1] == "nan" else form[1]
    if head == "complex" and len(form) == 3:
        real, imag = _number(form[1]), _number(form[2])
        if real is None or imag is None:
            return None
        return real if imag == 0 else complex(real, imag)
    if head == "sub" and len(form) == 3 and isinstance(form[2], tuple) and form[2][0] in ("int", "float"):
        return _number(form[2])
    return None


def _numbers_equal(x, y, rel, abs_):
    if isinstance(x, float) and isinstance(y, float) and x != x and y != y:
        return True
    if x == y:
        return True
    try:
        if abs(x) == math.inf or abs(y) == math.inf:   # an infinity equals only itself (the tolerance would be infinite)
            return False
        return abs(x - y) <= max(rel * max(abs(x), abs(y)), abs_)
    except (TypeError, OverflowError):
        return False


def _sequence(form):
    head = form[0]
    if head in ("list", "tuple") and len(form) == 2:
        return head, form[1]
    if head == "seq" and len(form) == 5:
        return form[2], form[3]
    return None


def _mapping(form):
    """(items, ordered, missing trait, read-only) for mapping forms."""
    head = form[0]
    if head == "dict" and len(form) == 2:
        return form[1], False, None
    if head == "mapping" and len(form) == 4:
        missing = next((t for t in form[3] if t.startswith("missing")), None)
        return form[2], "ordered" in form[3], missing
    return None


def _collection(form):
    head = form[0]
    if head in ("set", "frozenset", "keys") and len(form) == 2:
        return form[1]
    if head == "items" and len(form) == 2:
        return tuple(("tuple", pair) for pair in form[1])
    if head == "sset" and len(form) == 4:
        return form[3]
    return None


def py_equal(a, b, missing=True, rel=1e-9, abs_=1e-12):
    """Whether Python's == would hold between the objects two forms describe, allowing
    floating-point rounding.  1 == 1.0 == True, {1} == frozenset({1}), (1, 2) equals a
    NamedTuple of 1 and 2, a dict equals an OrderedDict with the same items in any order
    (two OrderedDicts must agree on order), and dict keys views compare as sets.  With
    missing=True, mappings whose missing keys behave differently (Counter, defaultdict,
    dict) are not equal: looking up an absent key no longer does the same thing."""
    if a == b:
        return True
    if not (isinstance(a, tuple) and isinstance(b, tuple) and a and b):
        return False
    if a[0] == "ref" and len(a) == 3:
        return py_equal(a[2], b, missing, rel, abs_)
    if b[0] == "ref" and len(b) == 3:
        return py_equal(a, b[2], missing, rel, abs_)
    if a[0] == "enum" and len(a) == 4 and not (b[0] == "enum" and b[1] == a[1]):
        return py_equal(a[3], b, missing, rel, abs_)
    if b[0] == "enum" and len(b) == 4 and not (a[0] == "enum" and a[1] == b[1]):
        return py_equal(a, b[3], missing, rel, abs_)
    x, y = _number(a), _number(b)
    if x is not None and y is not None:
        return _numbers_equal(x, y, rel, abs_)
    sa, sb = _sequence(a), _sequence(b)
    if sa and sb:
        return sa[0] == sb[0] and len(sa[1]) == len(sb[1]) and all(py_equal(p, q, missing, rel, abs_) for p, q in zip(sa[1], sb[1]))
    ma, mb = _mapping(a), _mapping(b)
    if ma and mb:
        if missing and ma[2] != mb[2]:
            return False
        if len(ma[0]) != len(mb[0]):
            return False
        if ma[1] and mb[1]:
            return all(py_equal(k1, k2, missing, rel, abs_) and py_equal(v1, v2, missing, rel, abs_)
                       for (k1, v1), (k2, v2) in zip(ma[0], mb[0]))
        return _match((("tuple", (k, v)) for k, v in ma[0]), [("tuple", (k, v)) for k, v in mb[0]], missing, rel, abs_)
    ca, cb = _collection(a), _collection(b)
    if ca is not None and cb is not None:
        return len(ca) == len(cb) and _match(ca, list(cb), missing, rel, abs_)
    if len(a) != len(b):
        return False
    if not (isinstance(a[0], tuple) and isinstance(b[0], tuple)) and a[0] != b[0]:
        return False   # another kind of form (a tuple of forms has no kind: its first is compared like the rest)
    if a[0] == "object" and len(a) == 3:
        # By name, so that an attribute called "items" or "int" is not read as a form of that kind.
        return a[1] == b[1] and len(a[2]) == len(b[2]) and all(
            p == q and py_equal(x, y, missing, rel, abs_) for (p, x), (q, y) in zip(a[2], b[2]))
    return all(py_equal(p, q, missing, rel, abs_) if isinstance(p, tuple) else p == q for p, q in zip(a, b))


def _match(left, right, missing, rel, abs_):
    """Every form on the left pairs with a distinct, equal form on the right."""
    pool = list(right)
    exact = {}
    for i, form in enumerate(pool):
        exact.setdefault(form, []).append(i)
    used = set()
    for form in left:
        hit = next((i for i in exact.get(form, []) if i not in used), None)
        if hit is None:
            hit = next((i for i, other in enumerate(pool) if i not in used and py_equal(form, other, missing, rel, abs_)), None)
        if hit is None:
            return False
        used.add(hit)
    return True


def _label(form):
    """A short type label for describing what changed."""
    if not isinstance(form, tuple) or not form:
        return type(form).__name__
    head = form[0]
    if head == "float" and form[1] == "-0.0":
        return "float -0.0"
    if head in ("int", "bool", "float", "str", "bytes", "NoneType", "list", "tuple", "set", "frozenset", "dict", "complex"):
        return head
    if head in ("keys", "items", "values"):
        return f"dict_{head}"
    if head in ("seq", "sub", "sset", "object", "value", "enum", "repr", "exception"):
        return short(form[1])
    if head == "mapping":
        return short(form[1]) + ("" if not any(t.startswith("missing=defaultdict") for t in form[3]) else
                                 "(" + next(t for t in form[3] if t.startswith("missing=defaultdict"))[len("missing=defaultdict("):-1] + ")")
    return head


def _children(a, b):
    """Pairs of sub-forms to compare when two forms have the same type."""
    sa, sb = _sequence(a), _sequence(b)
    if sa and sb:
        return list(zip(sa[1], sb[1]))
    ma, mb = _mapping(a), _mapping(b)
    if ma and mb:
        right = {}
        for k, v in mb[0]:
            right.setdefault(k, v)
        pairs = [(v, right[k]) for k, v in ma[0] if k in right]
        return pairs + [(k1, k2) for (k1, _), (k2, _) in zip(ma[0], mb[0])]
    ca, cb = _collection(a), _collection(b)
    if ca is not None and cb is not None:
        return list(zip(ca, cb))
    if a[0] == b[0] == "object" and len(a) == len(b) == 3:
        right = dict(b[2])
        return [(v, right[k]) for k, v in a[2] if k in right]
    if a[0] == b[0] and a[0] in ("iterator", "values") and len(a) == len(b) == 2:
        return list(zip(a[1], b[1]))
    if a[0] == b[0] == "callable" and len(a) == len(b) == 4:
        return list(zip(a[3], b[3]))   # what its probe calls gave
    if a[0] == b[0] and len(a) == len(b):
        return [(x, y) for x, y in zip(a[1:], b[1:]) if isinstance(x, tuple) and isinstance(y, tuple) and x and isinstance(x[0], str)]
    return []


def type_change(a, b, depth=0):
    """(old label, new label) for the first place two forms differ in type, or None."""
    if depth > 12 or not (isinstance(a, tuple) and isinstance(b, tuple) and a and b and isinstance(a[0], str) and isinstance(b[0], str)):
        return None
    a, b = deref(a), deref(b)
    la, lb = _label(a), _label(b)
    if la != lb:
        if {la, lb} == {"float -0.0", "float"}:
            return ("-0.0", "0.0") if la != "float" else ("0.0", "-0.0")
        return la, lb
    for x, y in _children(a, b):
        found = type_change(x, y, depth + 1)
        if found:
            return found
    return None


def _missing_kinds(form, out, depth=0):
    if depth > 12 or not isinstance(form, tuple) or not form:
        return out
    form = deref(form)
    if isinstance(form[0], str):
        m = _mapping(form)
        if m is not None:
            out.append((m[2] or "KeyError", _label(form)))
    for x in form:
        if isinstance(x, tuple):
            _missing_kinds(x, out, depth + 1)
    return out


def missing_change(a, b):
    """(old type, new type) for the first pair of mappings whose missing keys behave differently."""
    for (p, label_p), (q, label_q) in zip(_missing_kinds(a, []), _missing_kinds(b, [])):
        if p != q:
            return label_p, label_q
    return None


def same_items(a, b):
    """Same elements in a different order (for labelling list-order differences)."""
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == 2 and len(b) == 2 and a[0] == b[0] and a[0] in ("list", "tuple", "iterator"):
        return sorted(map(repr, a[1])) == sorted(map(repr, b[1])) and a[1] != b[1]
    return False


def close(a, b, rel=1e-9, abs_=1e-12):
    """Equal up to floating-point rounding (same shape and types otherwise)."""
    if isinstance(a, tuple) and isinstance(b, tuple):
        if len(a) != len(b):
            return False
        if len(a) == 2 and a[0] == "float" and b[0] == "float" and isinstance(a[1], float) and isinstance(b[1], float):
            return math.isclose(a[1], b[1], rel_tol=rel, abs_tol=abs_)
        return all(close(x, y, rel, abs_) for x, y in zip(a, b))
    return a == b


# -- calling ----------------------------------------------------------------------

class Outcome:
    __slots__ = ("kind", "value", "error", "message", "state", "touched", "blocked", "lines", "reached", "keep", "after", "mro",
                 "raised_by", "package", "output", "exit_code", "exit_status", "between", "read_raised_by", "elapsed", "limit",
                 "own_classes", "slow_read", "cut", "pending", "garbage", "missed", "uses", "stand_in", "raised_in", "read_raised_in",
                 "whole")

    def __init__(self, kind, value=None, error=None, message=None, state=None, touched=(), blocked=(), lines=(), reached=()):
        self.kind = kind          # return | raise | unavailable | timeout | resources | invalid
        self.value = value
        self.error = error
        self.message = message
        self.state = state
        self.touched = list(touched)
        self.blocked = list(blocked)
        self.lines = lines
        self.reached = list(reached)   # stand-ins looked at during the run (see stubs.REACHED)
        self.keep = None               # the run's objects, held so that no later run reuses their addresses
        self.after = None              # what a consequence probe saw afterwards (text), if one ran
        self.mro = ()                  # for a raise: the exception's classes, most specific first
        self.own_classes = ()          # for a raise: those of them the code under test defines
        self.raised_by = None          # "raise statement" when the code under test raised it explicitly
        self.raised_in = None          # then: (path, qualname) of the function whose raise statement it was; for a
                                       # SystemExit, of the function that called sys.exit (see exit_code_of)
        self.package = None            # for a raise: the installed package it came from (see package_origin)
        self.output = ("", "")          # what the call printed: (stdout, stderr), the first SHOWN characters of each
        self.whole = (None, None)       # for a stream longer than that: (its length, a digest of all of it), see set_output
        self.exit_code = None          # for SystemExit: repr of its code
        self.exit_status = None        # for SystemExit: the status the process would exit with (see exit_status)
        self.between = None            # for a second call: (change to the first result, change to the instance)
        self.read_raised_by = None     # for a returned iterator that raised while it was read: as raised_by, for that error
        self.read_raised_in = None     # and as raised_in
        self.elapsed = None            # seconds the call took, for a return or a raise
        self.limit = None              # for a timeout during the call: the time limit it ran past
        self.slow_read = ""            # where a getter (or the whole reading) ran out of time: "value", "state", both
        self.cut = []                  # the getters cut short in the copy so far (see read_attribute and call)
        self.pending = 0               # for an async call: the tasks still pending when its run ended, which it cancelled
        self.garbage = ((), ())        # the lines the call (an async call: its run) printed while garbage was collected
                                       # (stdout, stderr), each sorted (see _Garbage)
        self.missed = ()               # attributes looked for on an input's StandIn and not found, in this call
        self.uses = ()                 # operations only an object's class defines, used on an input's StandIn
        self.stand_in = None           # when the outcome is an error of a StandIn's doing: see stand_in_error

    def summary(self):
        out = {"kind": self.kind}
        if self.kind == "return":
            out["value"] = shorten(self.value)
        if self.kind == "resources":
            out["lacked"] = self.error   # what a resource limit refused it (see lacked)
        if self.kind == "raise":
            out["error"] = self.error
            out["message"] = (self.message or "")[:200]
            if self.raised_by:
                out["raised_by"] = self.raised_by
            if self.package:
                out["raised_in_package"] = self.package
        if self.touched:
            out["touched"] = self.touched[:3]
        if self.blocked:
            out["blocked"] = self.blocked[:3]
        if self.reached:
            out["reached"] = self.reached[:3]
        if self.after is not None:
            out["after_probe"] = self.after
        if self.output and self.output[0]:
            out["printed"] = self.output[0][:200]
        if self.output and self.output[1]:
            out["stderr"] = self.output[1][:200]
        for key, whole in zip(("printed_chars", "stderr_chars"), self.whole or (None, None)):
            if whole:
                out[key] = whole[0]
        for key, lines in zip(("printed_while_collecting", "stderr_while_collecting"), self.garbage or ((), ())):
            if lines:
                out[key] = "\n".join(lines)[:200]
        if self.exit_code is not None:
            out["exit_code"] = self.exit_code
        return out


def _signed_part(form):
    """A part of a complex number as a float, for printing.  _number, written for comparing, reads a negative
    zero as 0.0 and so would print (1-0j) as (1+0j), the same text as a result that differs from it only there."""
    if isinstance(form, tuple) and len(form) == 2 and form[0] == "float":
        return -0.0 if form[1] == "-0.0" else float(form[1])
    return None


def pretty(form, depth=0):
    """Python-like text for a canonical form, for people to read."""
    if not isinstance(form, tuple) or not form or depth > 8:
        return repr(form)
    head = form[0]
    items = lambda xs: ", ".join(pretty(x, depth + 1) for x in xs)
    pairs = lambda xs: ", ".join(f"{pretty(k, depth + 1)}: {pretty(v, depth + 1)}" for k, v in xs)
    if head in ("int", "str", "bytes", "bool", "NoneType") and len(form) == 2:
        return repr(form[1])
    if head == "float":
        return form[1] if isinstance(form[1], str) else repr(form[1])
    if head == "complex" and len(form) == 3:
        parts = [_signed_part(x) for x in form[1:]]
        return repr(complex(*parts)) if None not in parts else f"complex({pretty(form[1])}, {pretty(form[2])})"
    if head == "list":
        return "[" + items(form[1]) + "]"
    if head == "tuple":
        return f"({items(form[1])},)" if len(form[1]) == 1 else f"({items(form[1])})"
    if head == "set":
        return "{" + items(form[1]) + "}" if form[1] else "set()"
    if head == "frozenset":
        return "frozenset({" + items(form[1]) + "})" if form[1] else "frozenset()"
    if head == "sset" and len(form) == 4:
        return f"{short(form[1])}({{{items(form[3])}}})"
    if head == "dict":
        return "{" + pairs(form[1]) + "}"
    if head == "mapping" and len(form) == 4:
        name = short(form[1])
        factory = next((t[len("missing=defaultdict("):-1] for t in form[3] if t.startswith("missing=defaultdict(")), None)
        if factory is not None:
            return f"{name}({factory}, {{{pairs(form[2])}}})"
        return f"{name}({{{pairs(form[2])}}})" if form[2] else f"{name}()"
    if head in ("keys", "values") and len(form) == 2:
        return f"dict_{head}([{items(form[1])}])"
    if head == "items" and len(form) == 2:
        return "dict_items([" + ", ".join(f"({pretty(k, depth + 1)}, {pretty(v, depth + 1)})" for k, v in form[1]) + "])"
    if head == "iterator":
        if form[1] == ("unread",):
            return "<iterator>"
        return "iter([" + items(form[1]) + "])"
    if head == "raised" and len(form) == 3:
        return f"<raises {short(form[1])}: {form[2][:80]}>"
    if head == "ref" and len(form) == 3:
        if form[2] == ("cycle",):
            return f"<{path_text(form[1])}>"
        return f"{pretty(form[2], depth + 1)} (the same object as {path_text(form[1])})"
    if head == "probe":
        return "<probe>"
    if head == "deque" and len(form) == 4:
        inner = f"[{items(form[2])}]" + (f", maxlen={form[3]}" if form[3] is not None else "")
        return f"{short(form[1])}({inner})"
    if head == "memoryview":
        return f"memoryview({form[1]!r})"
    if head == "stream" and len(form) == 4:
        return f"{short(form[1])}({form[2]!r}) at position {form[3]}"
    if head in ("value", "repr"):
        return form[2]
    if head == "enum":
        return f"{short(form[1])}.{form[2]}"
    if head == "sub":
        return f"{short(form[1])}({pretty(form[2], depth + 1)})"
    if head == "seq" and len(form) == 5:
        if form[4]:
            return f"{short(form[1])}(" + ", ".join(f"{name}={pretty(x, depth + 1)}" for name, x in zip(form[4], form[3])) + ")"
        return f"{short(form[1])}({items(form[3])})"
    if head == "object":
        return f"{short(form[1])}(" + ", ".join(f"{k}={pretty(v, depth + 1)}" for k, v in form[2]) + ")"
    if head == "exception":
        return f"{short(form[1])}{pretty(form[2], depth + 1)}"
    if head == "callable" and len(form) == 4:
        return f"<class {form[1]}>" if form[2] == "class" else f"<function {form[1]}>"
    if head == "cm" and len(form) == 5:
        normal = form[2]
        inside = pretty(normal[0], depth + 1) if isinstance(normal, tuple) and len(normal) == 2 and isinstance(normal[0], tuple) else None
        return f"<context manager {short(form[1])}" + (f"; with-block gets {inside}" if inside is not None else "") + ">"
    if head == "unreadable":
        return f"<attribute raised {short(form[1])}>"
    if head == "large":
        return f"<{short(form[1])} holding {form[2]}{'' if isinstance(form[2], str) else ' items in all'}>"
    if head == "rng":
        return f"{short(form[1])}(<state {form[2]:08x}>)"
    if head == "pattern":
        return f"re.compile({form[1]!r})"
    if head == "cycle":
        return "..."
    if head == "bytearray":
        return f"bytearray({form[1]!r})"
    return repr(form)


def shorten(form, limit=400):
    text = pretty(form)
    return text if len(text) <= limit else text[:limit - 3] + "..."


# Python frames a call under test may use below the call.  The recursion limit is a limit on the depth of
# the whole stack, and the checker calls code from different depths: from a sweep, from inside a Hypothesis
# test (about 20 frames deeper, where Hypothesis also lowers the limit), from a confirmation run, from the
# repro script.  So every call starts at the same depth, CALL_DEPTH (see at_call_depth), with the limit
# this many frames below it: a recursion depth a version reaches in one place it reaches in all (the depth
# a call from the sweeps reached under the checker's limit of 4000).  Threads the code under test starts
# during a call begin their work at about the same depth, under the limit the call set (see pad_threads):
# the same headroom, within a frame or two.
CALL_HEADROOM = 3992
CALL_DEPTH = 160   # deeper than the checker's own stack at any call (a Hypothesis test is about 60 frames)


def stack_depth():
    """How many Python frames the caller's stack holds, the caller's own included."""
    frame, depth = sys._getframe(1), 0
    while frame is not None:
        depth += 1
        frame = frame.f_back
    return depth


def at_call_depth(function, *args):
    """function(*args), started CALL_DEPTH frames deep, with the recursion limit CALL_HEADROOM frames
    below that, wherever it is called from (see CALL_HEADROOM).  Calls under test and the probes that
    change their results run this way.  Each starts with the line events of the code under test enabled
    again (see enable_monitoring), as every run does."""
    depth = stack_depth()
    if depth < CALL_DEPTH:
        return _pad(CALL_DEPTH - depth, function, args)
    return _at_depth(function, args)


def _pad(frames, function, args):
    if frames > 1:
        return _pad(frames - 1, function, args)
    return _at_depth(function, args)


def _deepen(frames, function, args):
    if frames > 1:
        return _deepen(frames - 1, function, args)
    return function(*args)


def pad_threads():
    """In the checker's own process: a thread the code under test starts runs its work about CALL_DEPTH frames
    deep, as a call does (see at_call_depth), so that it has the call's recursion headroom, not more.  (Each
    thread has its own depth; the limit is the interpreter's, which the call set.)"""
    bootstrap = threading.Thread._bootstrap_inner
    if getattr(bootstrap, "_cc_padded", False):
        return

    def _bootstrap_inner(self):
        return _deepen(max(CALL_DEPTH - 1 - stack_depth(), 1), bootstrap, (self,))

    _bootstrap_inner._cc_padded = True
    threading.Thread._bootstrap_inner = _bootstrap_inner


HEADROOM_SHIFT = [0]   # frames less headroom for the calls made meanwhile (see child.Search.depth_dependent)
DEPTH_SHIFT = 40       # the frames less a depth check gives (repro.DEPTH_SHIFT is the same)
CALL_BASE = []         # the depth each call in progress starts at, innermost last
_set_recursion_limit = sys.setrecursionlimit   # the checker's own (see guard_signals)
_get_recursion_limit = sys.getrecursionlimit


def _at_depth(function, args):
    limit = _get_recursion_limit()
    depth = stack_depth()
    own = ACTIVE[-1].recursion_limit if ACTIVE else None   # a limit the code set, at load or in a call
    _set_recursion_limit(depth + max((own or CALL_HEADROOM) - HEADROOM_SHIFT[0], 1))
    if MONITOR[0]:
        sys.monitoring.restart_events()
    CALL_BASE.append(depth)
    try:
        return function(*args)
    finally:
        CALL_BASE.pop()
        _set_recursion_limit(limit)


def at_load_depth(function, *args):
    """function(*args) for a statement of a module that loads outside any call: with the copy's own recursion
    limit (one the code set, or CALL_HEADROOM) as its headroom from here, so that a limit a module sets holds
    for the rest of its loading, as in a program (see _code_set_recursion_limit)."""
    limit = _get_recursion_limit()
    depth = stack_depth()
    own = ACTIVE[-1].recursion_limit if ACTIVE else None
    _set_recursion_limit(depth + (own or CALL_HEADROOM))
    CALL_BASE.append(depth)
    try:
        return function(*args)
    finally:
        CALL_BASE.pop()
        _set_recursion_limit(limit)


def _code_set_recursion_limit(limit):
    """sys.setrecursionlimit as the code under test gets it (see guard_signals): the copy keeps the limit
    for its later calls, as a program keeps the one its module set when it was imported, and a call (or a
    module loading) has it as its headroom from where it starts (a call starts CALL_DEPTH frames deep, where
    a program starts near the top of the stack).  A limit below the depth the code has reached is refused
    (RecursionError), as sys.setrecursionlimit refuses it, and then nothing changes."""
    if not ACTIVE:   # the checker's own code, or Hypothesis
        return _set_recursion_limit(limit)
    limit = operator.index(limit)
    if limit < 1:
        raise ValueError("recursion limit must be greater or equal than 1")
    if CALL_BASE:
        _set_recursion_limit(CALL_BASE[-1] + max(limit - HEADROOM_SHIFT[0], 1))
    ACTIVE[-1].recursion_limit = limit


def _code_get_recursion_limit():
    """sys.getrecursionlimit as the code under test gets it: the headroom a call has, the limit the code
    set or CALL_HEADROOM, so that code which saves the limit and restores it afterwards changes nothing."""
    if not ACTIVE:
        return _get_recursion_limit()
    return ACTIVE[-1].recursion_limit or CALL_HEADROOM


# Line events on the code under test: the search's line coverage (which changed lines an input ran).  The
# callback runs no Python code (see _Lines), so it takes no frame where it runs: a line run for the first
# time at the deepest point of a recursion (a base case, an `except RecursionError` clause) runs there as it
# would unwatched.  Every run monitors the same way all the same (the long-lived copies, the control, the
# fresh copies of the confirmation runs and the probes, the repro script).  Every copy's code is watched once
# its module has loaded (see watch_module), and every call starts with the events of all of it enabled again
# (see at_call_depth).
MONITOR_TOOL = 4
MONITOR = [False]
_DISABLE = {}   # every watched code object -> sys.monitoring.DISABLE


class _Lines:
    """(file name, line) of the code under test that ran with monitoring on, since last cleared.

    The line callback is functools' cache, written in C, around _DISABLE.get (C too): called with (code,
    line), it returns DISABLE, which turns the event off at that line until the next restart_events, and
    keeps (code, line) as a key of its cache, read back from there.  Where functools' cache is not the C
    one, a Python callback stands in (it takes a frame where it runs)."""

    def __init__(self):
        self.found = set()
        self.callback = self._python
        self._cache = None
        wrapper = getattr(functools, "_lru_cache_wrapper", None)
        if isinstance(wrapper, type):
            callback = wrapper(_DISABLE.get, None, False, functools._CacheInfo)
            caches = [r for r in gc.get_referents(callback) if type(r) is dict]
            if len(caches) == 1:
                self.callback, self._cache = callback, caches[0]

    def _python(self, code, line):
        self.found.add((code.co_filename, line))
        return sys.monitoring.DISABLE

    def clear(self):
        self.found.clear()
        if self._cache is not None:
            self.callback.cache_clear()

    def __iter__(self):
        pairs = set(self.found)
        for key in list(self._cache or ()):
            if type(key) is tuple and len(key) == 2 and isinstance(key[0], types.CodeType):
                pairs.add((key[0].co_filename, key[1]))
        return iter(pairs)


LINES = _Lines()


def enable_monitoring():
    """Turn on line events for the code under test, for every copy made from now on; False if this Python
    has no sys.monitoring (before 3.12)."""
    monitoring = getattr(sys, "monitoring", None)
    if monitoring is None:
        return False
    try:
        monitoring.use_tool_id(MONITOR_TOOL, "claimcheck")
    except ValueError:
        monitoring.free_tool_id(MONITOR_TOOL)
        monitoring.use_tool_id(MONITOR_TOOL, "claimcheck")
    monitoring.register_callback(MONITOR_TOOL, monitoring.events.LINE, LINES.callback)
    MONITOR[0] = True
    return True


def watch_module(module):
    """Line events on the code of a module of the code under test that has just loaded (see MONITOR).  It
    can run during a call (a module imported inside a function), so it runs no code of the module's own
    (a proxy's __class__, a __getattr__) and leaves no trace in what the call touched or reached."""
    if not MONITOR[0]:
        return
    marks = len(TOUCHED), len(REACHED)
    seen = set()
    try:
        for value in list(vars(module).values()):
            for code in codes(value, seen):
                if _WORLD_FILE.match(code.co_filename):
                    _DISABLE[code] = sys.monitoring.DISABLE
                    sys.monitoring.set_local_events(MONITOR_TOOL, code, sys.monitoring.events.LINE)
    except Exception:
        pass
    del TOUCHED[marks[0]:], REACHED[marks[1]:]


def codes(value, seen, depth=0):
    """The code objects of a function, a class's members or a property, nested functions included.  Types
    are looked at with issubclass on type(value), not isinstance, which can run an object's own code."""
    if depth > 3 or id(value) in seen:
        return
    seen.add(id(value))
    kind = type(value)
    if issubclass(kind, Stub) or (issubclass(kind, type) and issubclass(value, StubBase)):
        return
    if issubclass(kind, (staticmethod, classmethod)):
        value = value.__func__
        kind = type(value)
    if issubclass(kind, property):
        for part in (value.fget, value.fset, value.fdel):
            if part is not None:
                yield from codes(part, seen, depth + 1)
        return
    if issubclass(kind, (functools.cached_property, functools.partialmethod)):   # the getter, the method
        yield from codes(value.func, seen, depth + 1)
        return
    if not issubclass(kind, type):
        wrapped = inspect.getattr_static(value, "__wrapped__", None)
        if wrapped is not None:
            yield from codes(wrapped, seen, depth + 1)
    if issubclass(kind, types.FunctionType):
        stack = [value.__code__]
        while stack:
            code = stack.pop()
            yield code
            stack.extend(c for c in code.co_consts if isinstance(c, types.CodeType))
    elif issubclass(kind, type):
        for member in list(vars(value).values()):
            yield from codes(member, seen, depth + 1)


def call(world, target, call_input, seconds, reuse=None):
    """Run the function under test in one version on one input.  reuse=(instance, constructor
    arguments) calls a method on an instance from an earlier call instead of a new one.  The call
    starts at the same depth wherever it is made from (see at_call_depth).  A call during which a resource
    limit refused something (see lacked), even where the code caught the error and went on, comes back as
    "resources": what it returned or raised then is the limit's doing as much as the code's.  An event loop the
    call left behind (sync code whose own asyncio.run a time limit cut short) is put away here, after the limit.
    An async function's call runs as a chain of one call (see call_chain, which treats resource limits alike)."""
    if target.get("coroutine"):
        return call_chain(world, target, _one_call(call_input, reuse), seconds)[-1]
    lacking = LACKED[0]
    outcome = world.enter(at_call_depth, _run_call, world, target, call_input, seconds, reuse)
    if LACKED[0] != lacking and outcome.kind in ("return", "raise"):
        TIMED_OUT[0] += 1
        outcome = Outcome("resources", error=LACK[0])
    if _RUNS or loop_state_changed():
        world.enter(put_away_runs)
    outcome.cut = list(world.cut)   # in this call or an earlier one of the copy
    outcome.missed, outcome.uses = tuple(MISSES), tuple(USES)   # (_run_call starts the lists afresh)
    if outcome.stand_in is None and ESCAPED:   # an error of a StandIn's doing the code did not handle
        outcome.stand_in = ESCAPED[0]
    return outcome


# -- coroutine functions ---------------------------------------------------------------------------
#
# A call of an `async def` function (a method, a static or a class method included) runs as a program runs
# `asyncio.run(main())` where main awaits it: a coroutine of the checker's, the driver, is the one task of an event
# loop of the run's own; it builds the call's arguments and instance and awaits the call, and once the call has
# finished the run ends as asyncio.run ends one (the tasks still pending cancelled, async generators closed, the loop
# closed).  The call and the end of the run are inside the call's time limit, with its printed output captured and its
# state and line coverage watched as for any call, and its outcome is what it returns or raises (see _Chain).  Every run gets a new
# loop of one class (asyncio's selector loop, whatever event loop policy a version set), with debugging off, so both
# versions run under the same loop and the same scheduling.  The loop wakes itself through a pair of AF_UNIX sockets,
# which the audit hook allows (see child.local_socket).  Calls the checker makes one after the other in one copy (an
# earlier call, a second call) are one program: the driver awaits them in turn, with no turn of the loop between
# them, as `await f(a); await f(b)` does (see call_chain).  The calls of a long-lived copy, which runs input after
# input, share the copy's loop (see _Chain.run).  The garbage collector runs as in any program, and what the code
# prints while it runs is compared once for the whole run (see _Garbage); a coroutine never awaited is reported the
# same way whichever frame freed it (see _quiet_warnings).

_RUNS = []     # runs that did not end as planned (a time limit cut them short): see put_away_runs
_ASYNCGEN_HOOKS = tuple(sys.get_asyncgen_hooks())   # as the process started, before any event loop ran
DRAIN = [False]   # set: a run gives the tasks still pending when its calls have ended time to finish before it cancels
                  # them (see CoroutineRun.finish and child.Search.cancel_dependent)


class CoroutineRun:
    """An event loop of its own, for one run's calls (see _Chain), or for one coroutine (see run_coroutine)."""

    def __init__(self):
        import asyncio   # here, not at the top: a check of ordinary functions does not load it
        self.asyncio = asyncio
        self.loop = asyncio.SelectorEventLoop()
        self.loop.set_debug(False)
        self.cancelled = 0   # the tasks the last finish found still pending, and cancelled

    def run(self, coroutine, end="close"):
        """What the coroutine returns or raises, and then, within the time limit in force, how the run ends (see
        finish).  The coroutine runs as a task in a copy of the calling context (a task always runs in a context of
        its own), and the context variables it set are set in the calling context afterwards, as a plain call (or
        an `await` of the coroutine in the caller's task) would have left them.  A run that a time limit (or memory)
        cuts short is left as it is, for put_away_runs."""
        _RUNS.append(self)   # until it ends as planned
        context = contextvars.copy_context()
        try:
            task = self.loop.create_task(coroutine, context=context)
        except TypeError:   # Python 3.10: a task takes no context
            task, context = self.loop.create_task(coroutine), None
        try:
            result = self.loop.run_until_complete(task)
        except BaseException as error:
            if task.done() and not task.cancelled():
                task.exception()   # read here, so the task does not report it again when it is freed
            if not isinstance(error, (CallTimeout, MemoryError, KeyboardInterrupt)):
                carry_back(context)
                self.finish(end)
                _RUNS.remove(self)
            raise
        carry_back(context)
        self.finish(end)
        _RUNS.remove(self)
        return result

    def finish(self, end, drain=0.0):
        """End a run as asyncio.run ends one once its coroutine has finished (end="close"): the tasks still pending
        are cancelled and waited for, async generators closed, the loop's default executor shut down and the loop
        closed.  end="tasks" (a long-lived copy's call) cancels the tasks and keeps the loop for the copy's next
        call.  While DRAIN is set, the tasks still pending first get up to `drain` seconds to finish (see drain)."""
        loop, asyncio = self.loop, self.asyncio
        if DRAIN[0] and drain > 0:
            self.drain(drain)
        left = asyncio.all_tasks(loop)
        self.cancelled = len(left)
        if left:
            for task in left:
                task.cancel()
            loop.run_until_complete(asyncio.gather(*left, return_exceptions=True))
            for task in left:
                if not task.cancelled() and task.exception() is not None:
                    loop.call_exception_handler({"message": "unhandled exception during asyncio.run() shutdown",
                                                 "exception": task.exception(), "task": task})
        if end == "close":
            loop.run_until_complete(loop.shutdown_asyncgens())
            loop.run_until_complete(loop.shutdown_default_executor())
            loop.close()

    def drain(self, seconds):
        """Let the tasks still pending go on until none is left (the tasks they start included) or `seconds` have
        passed (see DRAIN)."""
        loop, asyncio = self.loop, self.asyncio
        deadline = time.monotonic() + seconds
        while True:
            left, remaining = asyncio.all_tasks(loop), deadline - time.monotonic()
            if not left or remaining <= 0:
                return
            loop.run_until_complete(asyncio.wait(left, timeout=remaining))

    def put_away(self):
        """Close the loop of a run that did not end as planned, outside any call: the tasks still pending are closed,
        within a time limit of its own and with what they print going nowhere (freed later, at a time no one
        controls, perhaps during another call, they would run their `finally` blocks and report that they were never
        finished), then the loop.  What a loop sets for the thread while it runs is put back by clear_loop_state."""
        loop = self.loop
        if loop.is_running():   # run_forever clears its thread on the way out; one cut short may not have
            loop._thread_id = None
        sink = io.StringIO()
        try:
            with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink), timeout(1.0):
                for task in self.asyncio.all_tasks(loop):
                    task._log_destroy_pending = False
                    try:
                        task.get_coro().close()
                    except (CallTimeout, KeyboardInterrupt):
                        raise
                    except BaseException:
                        pass
                loop.close()
        except KeyboardInterrupt:
            raise
        except BaseException:
            pass
        if not loop.is_closed():   # the time limit cut the closing short: the loop's files are closed all the same
            try:
                loop.close()
            except Exception:
                pass


_UNSET = object()


def carry_back(context):
    """Set in the current context each context variable whose value differs in `context` (see CoroutineRun.run)."""
    if context is None:
        return
    for variable, value in context.items():
        if variable.get(_UNSET) is not value:
            variable.set(value)


def loop_state_changed():
    """Whether a call left an event loop's settings for the thread behind: a running loop, or async generator hooks
    other than those the process started with.  A loop cut short as it stopped (the code's own asyncio.run, which a
    time limit interrupted) can leave them, and the next run would fail ("Cannot run the event loop while another
    loop is running") where it would not in a fresh process."""
    events = sys.modules.get("asyncio.events")
    return (events is not None and events._get_running_loop() is not None) \
        or tuple(sys.get_asyncgen_hooks()) != _ASYNCGEN_HOOKS


def clear_loop_state():
    """Put back what loop_state_changed looks at, as the process started, and mark a loop left running as stopped,
    as the last lines of its run_forever would have (it may be one the code keeps, such as the event loop policy's)."""
    events = sys.modules.get("asyncio.events")
    if events is not None:
        loop = events._get_running_loop()
        if loop is not None:
            events._set_running_loop(None)
            if getattr(loop, "_thread_id", None) is not None:
                loop._thread_id = None
                loop._stopping = False
    if tuple(sys.get_asyncgen_hooks()) != _ASYNCGEN_HOOKS:
        sys.set_asyncgen_hooks(*_ASYNCGEN_HOOKS)


def put_away_runs():
    """After a call: put away the event loops it left behind (see CoroutineRun.put_away) and the settings a loop
    cut short left for the thread (see clear_loop_state).  What that touches or is refused is not the call's."""
    marks = len(TOUCHED), len(REACHED), len(SANDBOX_BLOCKS)
    try:
        while _RUNS:
            _RUNS.pop().put_away()
    finally:
        clear_loop_state()
        del TOUCHED[marks[0]:], REACHED[marks[1]:], SANDBOX_BLOCKS[marks[2]:]


def run_coroutine(world, coroutine):
    """A coroutine's outcome, from a run of its own in an event loop of its own, ended as asyncio.run ends one; in a
    long-lived copy (world.keeps_loop), in the loop the copy keeps (see _Chain.run), whose pending tasks it cancels.
    For a second call the checker makes while it reads a call's result (see raised_protocol).  Every run starts with
    no loop's settings for the thread (see clear_loop_state)."""
    run, end = None, "close"
    if world is not None and world.keeps_loop:
        run, end = world.event_loop, "tasks"
        if run is not None and run.loop.is_closed():   # (a time limit cut its last run short: put away)
            run = None
    clear_loop_state()
    if run is None:
        try:
            run = CoroutineRun()
        except Exception as error:   # no event loop (no files left to open, say): the call is not run
            coroutine.close()
            note_lack(error)   # (a resource limit's: the call it is read in is set aside, see call)
            raise _NoLoop(describe(error))
        if end == "tasks":
            world.event_loop = run
    return run.run(coroutine, end)


def close_event_loop(world):
    """Put away the event loop a long-lived copy kept (see _Chain.run), when the copy is retired."""
    run, world.event_loop = world.event_loop, None
    if run is not None and not run.loop.is_closed():
        _RUNS.append(run)
        world.enter(put_away_runs)


class _NoLoop(BaseException):
    """No event loop could be made for a call's coroutine: the call is not run (an invalid outcome).  A BaseException,
    so that no handler between it and the call's own takes it for the code's error."""


def call_chain(world, target, steps, seconds):
    """The outcomes of the calls of an async function that `steps` asks for, made one after the other in one copy as
    one program makes them, `await f(a); await f(b)` run by asyncio.run (see _Chain).  steps is a generator: it yields
    (call input, reuse, last) for each call (reuse as for call; last: no call follows) and is sent each call's outcome;
    what it does between two calls (a change to the first result, or to the instance) runs then, between the two
    awaits.  A chain stops at a call that did not run to its end (the time limit or memory cut it short, it could not
    be prepared) or when steps stops; a run that did not end as planned is put away here, after the limits.  Every
    call starts at the same depth (see at_call_depth)."""
    try:
        outcomes = world.enter(at_call_depth, _run_chain, world, target, steps, seconds)
    finally:
        if _RUNS or loop_state_changed():
            world.enter(put_away_runs)
    for outcome in outcomes:
        outcome.cut = list(world.cut)
    return outcomes


def _one_call(call_input, reuse):
    yield call_input, reuse, True


def _run_chain(world, target, steps, seconds):
    """The chain's outcomes (see call_chain).  The collector runs as in any program, and what the code prints while it
    runs is set apart, for the whole run (see _Garbage); the garbage there is before the run is collected first,
    printing nothing (see settle_garbage), and the warnings are held still (see _quiet_warnings)."""
    chain = _Chain(world, target, steps, seconds)
    try:
        warnings_were = _quiet_warnings()
        try:
            chain.load()
            settle_garbage()
            with _Garbage() as chain.garbage:
                chain.run()
        finally:
            _restore_warnings(warnings_were)
    finally:
        steps.close()
    return chain.outcomes


# -- what the code prints while the garbage collector runs ----------------------------------------------------------
#
# An async call runs with the collector exactly as a program has it: automatic collection on, nothing frozen, the
# objects its modules made when they loaded as collectable as any.  A collection starts when allocations pass a
# threshold, so it comes at another point in a version that allocates more (an equivalent computation), and what the
# garbage it frees prints then (asyncio's "Task exception was never retrieved" for a failed task held in a reference
# cycle, a __del__ method, a ResourceWarning, a message logged by a finalizer) is printed in another call, or in none
# of them.  So what is written while a collection runs, to the run's printed output on either stream (by print, a
# logging handler, a warning, the event loop's exception handler), is set apart from the calls' own output and
# compared once for the whole run: the lines each version's run printed while garbage was collected, the collection
# that ends the run included (see _Chain.complete), in any order (see child.garbage_grade).  The run's window opens
# once the garbage that earlier runs, other copies and the checker left has been collected, printing nothing (see
# settle_garbage), and its output stops counting once the run's last collection is over: what reading the result
# leaves is not the run's.  gc.callbacks tells when a collection runs: a C method there (OrderedDict.move_to_end)
# moves the phase it is told of ("start", "stop") to the end, so the callback takes no frame (one that did would hit
# the recursion limit, and print that, when a collection starts in the code's deepest frame) and no time limit can
# interrupt it.  A plain (sync) call is a run of its own in the same way (see _run_call): its garbage collected
# before it, its collector output set apart, one more collection at its end.

_GC_PHASES = collections.OrderedDict.fromkeys(("start", "stop"))   # the phase the collector last began, last
_GC_WATCH = _GC_PHASES.move_to_end   # the gc.callbacks entry, while a run lasts
_GARBAGE = [None]   # the _Garbage of the run in progress


def collecting():
    """Whether a garbage collection is running now (see _GC_WATCH)."""
    return next(reversed(_GC_PHASES)) == "start"


def freeze_checker():
    """For every check, once, before any module of the code under test loads (child.main; the repro script does the
    same): one collection, then gc.freeze(), which puts the objects the process holds then (the checker's own,
    Hypothesis's above all, and the standard library's) out of the collector's way.  The two full collections each
    run takes (an async run, or a plain call: settle_garbage, _Garbage.collect) then go through what was made since: the
    code's modules and objects, the runs, the inputs.  None of the code's objects is frozen.  What a program could see
    of it: gc.get_freeze_count() is not 0, and gc.unfreeze() in the code unfreezes the checker's objects (the
    collections then take longer), which changes nothing for the code's own; what the code freezes itself is unfrozen
    when its run ends (see _Garbage), and the checker's objects with it."""
    gc.collect()
    gc.freeze()


def settle_garbage(canary=None):
    """Collect the garbage there is now, before a run starts (an async run, or a plain call), with what its finalizers
    print going nowhere:
    what earlier runs, other copies (a result released once its verdict was made, a copy put away) and the checker
    left is not this run's to print, and a collection would free it at a point that depends on everything allocated
    since.  A program can have a collection at that point too.  The warnings it raises are ignored, and so not
    remembered either (the filters are swapped in place, so no module forgets what it printed before); an error in a
    finalizer goes to the checker's own unraisable-exception hook, not to one the code installed; within a time limit
    of its own; what it touches, reaches or is refused is not the run's.

    With canary, the weak reference to the canary of a run that has just ended (see _Garbage), it looks for a freeze
    instead: the young generations are collected, the whole heap only if they did not hold the canary, and if that
    does not free it either, the code froze objects, which are unfrozen and collected the same way."""
    marks = len(TOUCHED), len(REACHED), len(SANDBOX_BLOCKS)
    sink = io.StringIO()
    filters = warnings.filters[:]
    warnings.filters[:] = [("ignore", None, Warning, None, 0)]
    hook = getattr(sys, "unraisablehook", _NO_HOOK)
    sys.unraisablehook = _unraisable
    try:
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink), timeout(1.0):
            if canary is None:
                gc.collect()
            else:
                gc.collect(1)
                if canary() is not None:
                    gc.collect()
    except KeyboardInterrupt:
        raise
    except BaseException:
        pass
    finally:
        _set_unraisablehook(hook)
        warnings.filters[:] = filters
        del TOUCHED[marks[0]:], REACHED[marks[1]:], SANDBOX_BLOCKS[marks[2]:]
    if canary is not None and canary() is not None:   # out of a full collection's reach: frozen
        gc.unfreeze()
        settle_garbage()


class _Garbage:
    """What a run's code (an async run, or a plain call: see _run_call) printed while the garbage collector ran (see the
    comment above), on each stream, while the run lasts: the window opens here, with the collector on (as a program starts) and sys.stdout and sys.stderr
    routed (see _Routed); a call's own output is routed too (see _Captured).  When the window closes, the collector's
    settings are put back as they were if the code changed them (gc.disable, gc.freeze), and so are the streams.

    Whether the code froze objects is told by a canary, an object only the window holds, in a reference cycle of its
    own: once let go of, a collection frees it, unless gc.freeze() put it out of reach with everything else.  (Asking
    gc.get_freeze_count() goes through every frozen object, the checker's own among them (see freeze_checker): it took
    as long as a full collection, twice a run.)  The run's canary is looked at by the run's last collection (see
    collect).  A second one, made then, is looked at when the window closes, which tells a freeze while the result was
    read (see _Chain.read); so is the run's own canary if the run was cut short before its last collection.  There the
    young generations are collected first, and the whole heap only if they did not hold the canary (see
    settle_garbage); those collections print nothing."""

    def __init__(self):
        self.out, self.err = io.StringIO(), io.StringIO()
        self.sink = io.StringIO()   # what is written while a collection runs once the run's last one is over
        self.open = True
        self.last = {"out": (None, "\n"), "err": (None, "\n")}   # per stream: the collection that wrote last, its last character
        self.nested = False
        self.saved = None
        self.older = None   # how many collections of the older generations had run when the window opened
        self.canary = self.canary_ref = None   # the canary, and a weak reference to it
        self.froze = None   # once the run's last collection is over: whether the code froze objects

    def __enter__(self):
        if _GARBAGE[0] is not None:   # (a run inside a run: the outer one's window holds)
            self.nested, self.open = True, False
            return self
        self.enabled = gc.isenabled()
        gc.enable()
        self.canary = _canary()
        self.canary_ref = weakref.ref(self.canary)
        _GC_PHASES.move_to_end("stop")
        if _GC_WATCH not in gc.callbacks:
            gc.callbacks.append(_GC_WATCH)
        self.saved = (sys.stdout, sys.stderr)
        sys.stdout = _Routed(sys.stdout, "out") if sys.stdout is not None else None
        sys.stderr = _Routed(sys.stderr, "err") if sys.stderr is not None else None
        _GARBAGE[0] = self
        self.older = _older_collections()
        return self

    def __exit__(self, kind, error, traceback):
        if self.nested:
            return False
        _GARBAGE[0] = None
        self.open = False
        try:
            if _GC_WATCH in gc.callbacks:
                gc.callbacks.remove(_GC_WATCH)
        except ValueError:
            pass
        _GC_PHASES.move_to_end("stop")
        for name, saved in zip(("stdout", "stderr"), self.saved):
            current = getattr(sys, name)
            if isinstance(current, _Routed) and current.stream is saved:   # (a stream the code put there stays)
                setattr(sys, name, saved)
        if gc.isenabled() != self.enabled:   # as it was, whatever the code did to it
            gc.enable() if self.enabled else gc.disable()
        canary, self.canary = self.canary_ref, None
        if self.froze:   # the code froze objects during the run (other copies' too): they are collectable again
            gc.unfreeze()
        else:   # or since (as the result was read), or in a run cut short before its last collection
            settle_garbage(canary)
        return False

    def write(self, stream, text):
        """Take what was written to one stream while a collection ran.  Pieces from different collections are kept on
        lines of their own (two finalizers that print without a newline, in either order, give the same lines)."""
        buffer = self.out if stream == "out" else self.err
        if not self.open:
            return self.sink.write(text)
        count = sum(stats["collections"] for stats in gc.get_stats())   # the same for every piece of one collection
        seen, end = self.last[stream]
        if seen is not None and seen != count and end != "\n" and isinstance(text, str):
            buffer.write("\n")
        written = buffer.write(text)   # (a TypeError for anything but text, as a StringIO raises)
        if text:
            self.last[stream] = (count, text[-1])
        return written

    def collect(self, young=False):
        """The collection that ends the run (see _Chain.complete): what the garbage left in it prints is the run's.
        Then the window's output stops counting.  The run's canary, let go of first, is freed by it unless the code
        froze objects during the run; another one is made for what runs after (see _Garbage).  young (a plain call's
        run, see _run_call): only the young generations are collected if no collection of an older one ran since the
        window opened, so that nothing the run made has reached the oldest generation; that is all the run's garbage,
        and the canary too, at a small part of the cost of a full collection."""
        self.canary = None
        try:
            if young and _older_collections() == self.older and sys.version_info < (3, 14):
                gc.collect(1)
            else:
                gc.collect()
        finally:
            self.open = False
            if not self.nested:
                self.froze = self.canary_ref() is not None
                self.canary = _canary()
                self.canary_ref = weakref.ref(self.canary)

    def lines(self):
        """(stdout lines, stderr lines) printed while garbage was collected, each sorted, so that the order of the
        collections does not count; as printed text is compared (see clean), at most 200 lines of 300 characters."""
        if self.nested:
            return (), ()
        return tuple(tuple(sorted(line[:300] for line in clean(buffer.getvalue()).splitlines())[:200])
                     for buffer in (self.out, self.err))


def _older_collections():
    """How many collections of the middle and the oldest generation have run (see _Garbage.collect)."""
    stats = gc.get_stats()
    return tuple(generation["collections"] for generation in stats[1:])


class _Canary:
    """See _Garbage."""
    __slots__ = ("me", "__weakref__")


def _canary():
    """A canary (see _Garbage): an object in a reference cycle of its own, so that only a collection frees it."""
    canary = _Canary()
    canary.me = canary
    return canary


class _Routed:
    """sys.stdout or sys.stderr while a run lasts, outside its calls' own output (while the checker builds a
    call's arguments, between two calls): what is written while a collection runs is the run's collector output (see
    _Garbage); anything else goes to the stream it stands for, as before, and so does everything else asked of it."""
    __slots__ = ("stream", "kind")

    def __init__(self, stream, kind):
        self.stream, self.kind = stream, kind

    def write(self, text):
        garbage = _GARBAGE[0]
        if garbage is not None and next(reversed(_GC_PHASES)) == "start":
            return garbage.write(self.kind, text)
        return self.stream.write(text)

    def __getattr__(self, name):
        return getattr(self.stream, name)


class _Captured(io.StringIO):
    """What a call prints on one stream (see _Call.open, _run_plain_call): what is written while a collection runs goes to the
    run's collector output instead (see _Garbage), as it does if a logging handler holds this stream."""

    def __init__(self, kind):
        super().__init__()
        self.kind = kind

    def write(self, text):
        garbage = _GARBAGE[0]
        if garbage is not None and next(reversed(_GC_PHASES)) == "start":
            return garbage.write(self.kind, text)
        return io.StringIO.write(self, text)


_UNAWAITED = [None]   # the run's registry of warnings about coroutines never awaited (see _warn_unawaited)


def _quiet_warnings():
    """At the start of a run: every copy prints the same warnings.  Python remembers, per module, the warnings it has
    printed, and prints one from a given line once; a warning attributed to a module both versions share would print
    in the first copy to run and not in the next ones (asyncio's own frames free a coroutine never awaited when the
    callback that held it ends).  The filters' version is moved on (warnings._filters_mutated), which makes every
    module forget, as in a fresh process.  And a coroutine never awaited is reported from one place, "sys:1" (as
    Python reports one freed while no frame runs), whichever frame freed it (see _warn_unawaited).  Returns what to put
    back."""
    mutated = getattr(warnings, "_filters_mutated", None)
    if mutated is not None:
        mutated()
    _UNAWAITED[0] = {}
    previous = getattr(warnings, "_warn_unawaited_coroutine", _UNSET)
    warnings._warn_unawaited_coroutine = _warn_unawaited
    return previous


def _restore_warnings(previous):
    if getattr(warnings, "_warn_unawaited_coroutine", None) is _warn_unawaited:   # (unless the code replaced it)
        if previous is _UNSET:
            del warnings._warn_unawaited_coroutine
        else:
            warnings._warn_unawaited_coroutine = previous
    _UNAWAITED[0] = None


def _warn_unawaited(coro):
    """warnings._warn_unawaited_coroutine (Python calls it when a coroutine never awaited is freed) while a run lasts:
    the same message, attributed to "sys:1" instead of the frame that freed the coroutine.  Which frame that is
    depends on where the last reference went (the code's own line, or asyncio's, when a callback holding it ended):
    the file and line, and the source line printed under them, would differ between two versions that both leave the
    coroutine unawaited.  Printed once per run for a given coroutine name (the run's own registry)."""
    lines = [f"coroutine '{coro.__qualname__}' was never awaited\n"]
    if coro.cr_origin is not None:   # origin tracking on (sys.set_coroutine_origin_tracking_depth)
        import linecache
        import traceback
        lines.append("Coroutine created at (most recent call last)\n")
        lines += traceback.format_list([(filename, lineno, name, linecache.getline(filename, lineno))
                                        for filename, lineno, name in reversed(coro.cr_origin)])
    registry = _UNAWAITED[0] if _UNAWAITED[0] is not None else {}
    warnings.warn_explicit("".join(lines).rstrip("\n"), RuntimeWarning, "sys", 1, module="sys", registry=registry,
                           source=coro)


class _Call:
    """One call of a chain (see _Chain): what _run_call keeps in its frame for a plain call, kept here across the
    driver's awaits."""
    __slots__ = ("input", "last", "outcome", "function", "args", "kwargs", "instance", "ctor", "module", "before",
                 "slow_reads", "slow_before", "out", "err", "limit", "saved", "began", "coroutine", "result", "error",
                 "pending", "lacking")

    def __init__(self, call_input, last):
        self.input = call_input
        self.last = last
        self.outcome = None   # once the call has ended (or could not start)
        self.args = self.kwargs = self.instance = self.ctor = self.module = self.before = None
        self.saved = None     # sys.stdout and sys.stderr as they were, while the call's output is captured
        self.coroutine = self.result = self.error = None
        self.began = time.monotonic()
        self.pending = 0      # the tasks still pending when the run ended, which it cancelled
        self.lacking = LACKED[0]   # the resource-limit errors before the call began (see _Chain.ended)

    def open(self, seconds, pin):
        """Capture the call's output and start its time limit, as _run_call's with-statement does (the limit
        innermost), pinned to the frame that runs the loop (see timeout).  What is written while a collection runs is
        the run's, not the call's (see _Captured)."""
        self.out, self.err = _Captured("out"), _Captured("err")
        self.limit = timeout(seconds, frame=pin)
        self.saved = (sys.stdout, sys.stderr)
        sys.stdout, sys.stderr = self.out, self.err
        self.limit.__enter__()

    def close(self, error=None):
        """End the call's time limit (CallTimeout if it passed, unless `error` already is one) and put the output back."""
        if self.saved is None:
            return
        saved, self.saved = self.saved, None
        try:
            self.limit.__exit__(type(error) if error is not None else None, error, None)
        finally:
            sys.stdout, sys.stderr = saved


UNREAD = ("value", "<not read>", "")   # the result of a call that another call followed (see _Chain.end)


class _Chain:
    """The calls of one copy that run as one program (see call_chain).  A coroutine of the checker's, the driver, is
    the one task of the run's event loop: it prepares each call in turn and awaits it, so nothing runs between one
    call's end and the next call's start, as nothing does between the two awaits of `await f(a); await f(b)`.  Each
    call has its own time limit and its own printed output, as a plain call has (see _run_call), from when its
    function is called to when its coroutine has finished; the last call keeps both until the run has ended as
    asyncio.run ends one (what the end runs, prints or takes is the last call's), and its result is read then (see
    read).  The limits are pinned to the frame that runs the loop (see timeout): the driver's own frame is off the
    stack while it waits at an await.  A limit of the chain's own covers what runs outside the calls' (the loop's last
    turns once the driver has returned early).  A run that a limit (or memory) cuts short is left for put_away_runs."""

    def __init__(self, world, target, steps, seconds):
        self.world, self.target, self.steps, self.seconds = world, target, steps, seconds
        self.outcomes = []
        self.current = None    # the call begun last
        self.stopped = False   # the run ended before the driver did: what reaches the driver now is not a call's
        self.failure = None    # an error of the checker's own, in steps
        self.pin = None
        self.garbage = None    # what the run printed while garbage was collected (see _Garbage)
        self.recording = False   # what the code does with an input's StandIn is being noted (see record)

    def load(self):
        """Load the target's module before any loop runs, as a program imports it before asyncio.run: its module-level
        code (an asyncio.get_event_loop(), an asyncio.run) would otherwise run inside a running loop.  Under the call's
        time limit, as _prepare loads it for a plain call; a failure shows again when the call is prepared."""
        target = self.target
        name = target["qualname"] if target["kind"] == "function" else target["class"]
        try:
            with timeout(self.seconds):
                self.world.resolve(target["module"], name)
        except (Exception, CallTimeout, StubTouched):
            pass

    def next(self, outcome):
        """The next call steps asks for, given the outcome of the call before (None: the first), or None."""
        try:
            return next(self.steps) if outcome is None else self.steps.send(outcome)
        except StopIteration:
            return None

    def record(self, on):
        """Note, or stop noting, what the code under test does with an input's StandIn (see StandIn): from when a
        call's function is called until its run has ended, all of which runs the code (its coroutine, the tasks it
        left, the end of the run and the collection after it), and not while the checker prepares a call, works
        between two calls or reads a result (where read_attribute and the rest note the code they run, as for a
        plain call)."""
        if on != self.recording:
            self.recording = on
            RECORDING[0] += 1 if on else -1

    def ended(self, call, outcome):
        """Record a call's outcome.  As for a plain call (see call), a call during which a resource limit refused
        something (see lacked), even where the code caught the error and went on, comes back as "resources"; and the
        outcome takes what the call did with an input's StandIn (begin starts the lists afresh)."""
        if LACKED[0] != call.lacking and outcome.kind in ("return", "raise"):
            TIMED_OUT[0] += 1
            outcome = Outcome("resources", error=LACK[0])
        outcome.missed, outcome.uses = tuple(MISSES), tuple(USES)
        if outcome.stand_in is None and ESCAPED:   # an error of a StandIn's doing the code did not handle
            outcome.stand_in = ESCAPED[0]
        call.outcome = outcome
        self.outcomes.append(outcome)
        return call

    def begin(self, request):
        """Prepare the next call as _run_call prepares a plain call, capture its output, start its time limit and call
        its function: the call, holding the coroutine to await (or what the function returned or raised, if it gave
        no coroutine), or its outcome if it could not start."""
        call_input, reuse, last = request
        call = self.current = _Call(call_input, last)
        world, target, seconds = self.world, self.target, self.seconds
        del TOUCHED[:]
        del REACHED[:]
        del SANDBOX_BLOCKS[:]
        del MISSES[:], USES[:], ESCAPED[:]
        REFUSALS.clear()
        _SLOW_GETTERS.clear()
        _SLOW_MODULE_GETTERS.clear()
        READ_SECONDS[0] = seconds
        world.calls[0] += 1
        CALLS[0] = world.calls
        CUT[0] = world.cut
        call.slow_reads = SLOW_READS[0]
        try:
            with timeout(seconds):
                call.function, call.args, call.kwargs, call.instance, call.ctor = _prepare(world, target, call_input, reuse)
        except _Invalid as error:
            return self.ended(call, Outcome("invalid", error=str(error), touched=list(TOUCHED)))
        except StubTouched:
            return self.ended(call, Outcome("unavailable", touched=list(TOUCHED)))
        except CallTimeout:
            TIMED_OUT[0] += 1
            return self.ended(call, Outcome("timeout"))
        except KeyboardInterrupt:
            raise
        except BaseException as error:   # (a SystemExit too: inside a task, asyncio would raise it on, out of the loop)
            why = lacked(error)
            if why:   # as _run_call's preparation: the host's limit, not the input
                TIMED_OUT[0] += 1
                return self.ended(call, Outcome("resources", error=why))
            return self.ended(call, Outcome("invalid", error=describe(error), touched=list(TOUCHED)))
        call.module = world.modules.get(target["module"])
        try:
            with timeout(seconds):
                call.before = module_snapshot(call.module)
        except KeyboardInterrupt:
            raise
        except BaseException:
            call.before = None
        call.slow_before = SLOW_READS[0]
        del REACHED[:]
        call.open(seconds, self.pin)
        call.began = time.monotonic()
        self.record(True)   # (until the call ends: see end, cut and complete)
        try:
            result = call.function(*call.args, **call.kwargs)
        except (CallTimeout, MemoryError, KeyboardInterrupt):
            raise   # the run is cut short (see run)
        except BaseException as error:
            call.error = error
            return call
        if inspect.iscoroutine(result):
            call.coroutine = result
        else:   # a function that gave no coroutine: what it returned is the call's result
            call.result = result
        return call

    async def drive(self):
        """The run's one task (see _Chain): each call prepared and awaited in turn, with what steps does between two
        of them run between the two awaits.  It returns once the last call's coroutine has finished, or a call could
        not start, or steps stops."""
        try:
            request = self.next(None)
        except BaseException as error:
            self.failure = error
            return
        call = None if request is None else self.begin(request)
        while call is not None:
            if call.coroutine is not None:
                coroutine, call.coroutine = call.coroutine, None
                try:
                    call.result = await coroutine
                except (CallTimeout, MemoryError, KeyboardInterrupt, GeneratorExit):
                    raise   # the run is cut short (see run), or put away
                except BaseException as error:
                    if self.stopped:
                        raise
                    call.error = error
            if call.outcome is not None or call.last:   # it could not start, or the run ends with it (see run)
                return
            outcome = self.end(call)
            try:
                request = self.next(outcome)
            except BaseException as error:
                self.failure = error
                return
            call = None if request is None else self.begin(request)

    def end(self, call):
        """End a call another call follows: end its time limit and output, and make its outcome, what it returned or
        raised; its result is not read (the next call goes on with the objects as the call left them, as a program's
        next line does)."""
        self.record(False)
        call.close()   # CallTimeout if its limit passed: the run is cut short
        if TOUCHED:
            return self.ended(call, Outcome("unavailable", touched=list(TOUCHED))).outcome
        if call.error is not None:
            outcome, complete = _async_failure(self.world, call.error, call.began, self.seconds)
        else:
            outcome, complete = Outcome("return", value=UNREAD, state=UNREAD, blocked=list(SANDBOX_BLOCKS),
                                        reached=list(REACHED)), True
            outcome.elapsed = time.monotonic() - call.began
        if complete:
            set_output(outcome, call.out, call.err)
            outcome.keep = (call.args, call.kwargs, call.instance, call.result, call.ctor)
        return self.ended(call, outcome).outcome

    def cut(self, error):
        """A time limit (or memory) cut the run short: the call in progress ends with a timeout (its limit ended, its
        output put back), or with "resources" for memory, no further call is made, and the run is left as it is, for
        put_away_runs."""
        self.stopped = True
        self.record(False)
        call = self.current
        if call is None and not self.outcomes:   # before the first call began: that call's outcome
            call = self.current = _Call(None, False)
        if call is None or call.outcome is not None:
            return
        TIMED_OUT[0] += 1
        try:
            call.close(error)
        except CallTimeout:
            pass
        if isinstance(error, MemoryError):   # a resource limit, as in _run_call (see lacked)
            outcome = Outcome("resources", error="memory")
        else:
            outcome = Outcome("timeout", blocked=list(SANDBOX_BLOCKS))
            outcome.limit = self.seconds
        self.ended(call, outcome)

    def run(self):
        """Run the chain in an event loop of its own (or in the one a long-lived copy keeps, whose pending tasks the
        end of the run cancels), end the run as asyncio.run ends one, inside the last call's output and time limit,
        and read the last call's result."""
        world = self.world
        keeps = world.keeps_loop
        run = world.event_loop if keeps else None
        if run is not None and run.loop.is_closed():   # (a time limit cut its last run short: put away)
            run = None
        clear_loop_state()
        if run is None:
            try:
                run = CoroutineRun()
            except Exception as error:   # no event loop (no files left to open, say): the calls are not run
                if self.next(None) is not None:
                    why = lacked(error)
                    if why:   # a resource limit's doing (see lacked): set aside as such
                        TIMED_OUT[0] += 1
                        self.outcomes.append(Outcome("resources", error=why))
                    else:
                        self.outcomes.append(Outcome("invalid", error=f"no event loop to run the coroutine in ({describe(error)})"))
                return
            if keeps:
                world.event_loop = run
        self.pin = sys._getframe()
        _RUNS.append(run)   # until it ends as planned
        context = contextvars.copy_context()
        try:
            task = run.loop.create_task(self.drive(), context=context)
        except TypeError:   # Python 3.10: a task takes no context
            task, context = run.loop.create_task(self.drive()), None
        try:
            with timeout(self.seconds):   # what runs outside the calls' own limits
                self.complete(run, task, context, "tasks" if keeps else "close")
        except CallTimeout as error:   # it passed while no call's limit was in force
            self.cut(error)
        finally:
            self.record(False)
            call = self.current
            if call is not None and call.saved is not None:   # (an interruption: the output is put back all the same)
                sys.stdout, sys.stderr = call.saved
                call.saved = None
        if self.failure is not None:
            raise self.failure

    def complete(self, run, task, context, end):
        """Run the loop until the driver returns, then end the run and read the last call's result (see run)."""
        try:
            run.loop.run_until_complete(task)
        except BaseException as error:
            if task.done() and not task.cancelled():
                task.exception()   # read, so the task does not report it when it is freed
            if isinstance(error, KeyboardInterrupt):
                raise
            if isinstance(error, (CallTimeout, MemoryError)):
                return self.cut(error)
            # The loop's own: SystemExit from a task, which asyncio raises on.  The run ends there, as asyncio.run's.
            self.stopped = True
            call = self.current
            if call is None or call.outcome is not None:
                return
            call.error = error   # the call in progress raised it, as asyncio.run would; no call follows
        call = self.current
        if self.failure is not None or call is None or call.outcome is not None:
            return   # no call to end the run with (it stopped early): left for put_away_runs
        carry_back(context)
        driving = not task.done()   # (the driver itself, when the loop stopped it: cancelled with the tasks)
        try:
            run.finish(end, drain=max(call.limit.deadline - time.monotonic(), 0.0) / 2)
            _RUNS.remove(run)
        except (CallTimeout, MemoryError) as error:
            return self.cut(error)
        except BaseException as error:   # left for put_away_runs
            if isinstance(error, KeyboardInterrupt):
                raise
            call.error = error
        call.pending = max(run.cancelled - driving, 0)
        # The run's last collection, as a program's would be when it exits: inside the last call's time limit and
        # output, so that what a finalizer changes is settled before what the call left behind is read; what the
        # collection prints is the run's collector output (see _Garbage).  Its time is not the call's: a full
        # collection goes through every object the checker holds (Hypothesis's above all), which takes a good part of
        # the tenth of the limit an old version may take for a hang of the new one to count (see child.ran_past_limit).
        started = time.monotonic()
        try:
            self.garbage.collect()
        finally:
            call.began += time.monotonic() - started
        self.record(False)   # (the checker reads the result now, see read)
        self.read(call)

    def read(self, call):
        """The last call's outcome, read as _run_call reads a plain call's: its result's form inside the call's time
        limit, still in force (a returned iterator is read as part of the call), then what it left behind, on a clock
        of its own, then the result's own behaviour."""
        world, target, seconds = self.world, self.target, self.seconds
        out, err, began, result = call.out, call.err, call.began, call.result
        args, kwargs, instance, ctor = call.args, call.kwargs, call.instance, call.ctor
        slow_reads, slow_before = call.slow_reads, call.slow_before
        opened = []

        def again():
            f2, a2, k2, i2, _ = _prepare(world, target, call.input)
            RECORDING[0] += 1   # (code under test: see StandIn)
            try:
                value = f2(*a2, **k2)
                if inspect.iscoroutine(value):
                    value = run_coroutine(world, value)
            finally:
                RECORDING[0] -= 1
            return value, a2, k2, i2

        try:
            try:
                if call.error is not None:
                    raise call.error
                READ_ERROR[0] = None
                reading, value = canon_value(result, args, kwargs, opened)
                read_error, READ_ERROR[0] = READ_ERROR[0], None
                elapsed = time.monotonic() - began   # the end of the run and the reading of the result included
            except BaseException as error:
                if isinstance(error, KeyboardInterrupt):
                    raise
                call.close(error)   # CallTimeout instead, if the limit passed (as a with-statement's end)
                raise
            call.close()
            slow_value = SLOW_READS[0]
            reading_left = timeout(seconds)
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), reading_left:
                    state = canon_left(reading, args, kwargs, instance, ctor, call.module, call.before)
            except CallTimeout:
                if not reading_left.fired:
                    raise
                state = SLOW_FORM   # as for a plain call (see _run_call)
                SLOW_READS[0] += 1
            slow_state = SLOW_READS[0]
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), timeout(seconds):
                value, state = canon_finish(reading, value, state, again)
                close_generators(opened)
            if TOUCHED:
                return self.ended(call, Outcome("unavailable", touched=list(TOUCHED)))
            outcome = Outcome("return", value=value, state=state, blocked=list(SANDBOX_BLOCKS), reached=list(REACHED))
            outcome.elapsed = elapsed
            outcome.slow_read = "+".join(where for where, slow in (
                ("value", slow_value > slow_before or SLOW_READS[0] > slow_state),
                ("state", slow_before > slow_reads or slow_state > slow_value)) if slow)
            if read_error is not None and isinstance(value, tuple) and value[:1] == ("iterator",):
                code = raise_code(world, read_error)
                outcome.read_raised_by = "raise statement" if code is not None else None
                outcome.read_raised_in = code_place(code)
        except BaseException as error:
            if isinstance(error, KeyboardInterrupt):
                raise
            outcome, complete = _async_failure(world, error, began, seconds)
            if not complete:
                return self.ended(call, outcome)
        set_output(outcome, out, err)
        outcome.garbage = self.garbage.lines()
        outcome.keep = (args, kwargs, instance, result, ctor)
        outcome.pending = call.pending
        return self.ended(call, outcome)


def _async_failure(world, error, began, seconds):
    """(outcome, complete) for an async call that raised `error` (its coroutine, or the reading of its result), as
    _run_call's handlers make a plain call's; complete: the outcome takes the call's output and objects too."""
    if isinstance(error, StubTouched):
        return Outcome("unavailable", touched=list(TOUCHED)), False
    if isinstance(error, CallTimeout):
        TIMED_OUT[0] += 1
        outcome = Outcome("timeout", blocked=list(SANDBOX_BLOCKS))
        outcome.limit = seconds
        return outcome, False
    if isinstance(error, MemoryError):   # (see lacked)
        TIMED_OUT[0] += 1
        return Outcome("resources", error="memory"), False
    if isinstance(error, _NoLoop):
        return Outcome("invalid", error=f"no event loop to run the coroutine in ({error})"), False
    if type(error) is RecursionError and not raised_by_statement(world, error):
        outcome = Outcome("raise", error="builtins.RecursionError", message=clean(str(error))[:300],
                          touched=list(TOUCHED), reached=list(REACHED))
        outcome.mro = tuple(class_label(c) for c in RecursionError.__mro__)
        return outcome, False
    why = lacked(error)
    if why:   # a thread it could not start, open files it ran out of: the host's limit, not the code (as in _run_call)
        TIMED_OUT[0] += 1
        return Outcome("resources", error=why), False
    outcome = _raised(world, error, began)
    return outcome, outcome.kind == "raise"


class _Invalid(Exception):
    pass


def _prepare(world, target, call_input, reuse=None):
    """(function, args, kwargs, instance, constructor arguments) for one call, built afresh."""
    args = world.materialize(call_input["args"])
    kwargs = world.materialize(call_input["kwargs"])
    args = [a for a in args if a is not OMIT]
    kwargs = {k: v for k, v in kwargs.items() if v is not OMIT}
    instance, ctor = None, None
    if target["kind"] == "function":
        function = world.resolve(target["module"], target["qualname"])
    else:
        cls = world.resolve(target["module"], target["class"])
        member = inspect.getattr_static(cls, target["name"])
        if isinstance(member, (staticmethod, classmethod)):
            function = getattr(cls, target["name"])
        else:
            if reuse is not None:
                instance, ctor = reuse
            else:
                world.constructed = None
                try:
                    instance = world.materialize(call_input["self"])
                except (Exception, CallTimeout) as error:
                    raise _Invalid(describe(error))
                ctor = world.constructed
            if isinstance(member, property) and target.get("accessor") in ("setter", "deleter"):
                accessor = member.fset if target["accessor"] == "setter" else member.fdel
                if accessor is None:   # what `obj.name = value` raises when the property has no setter
                    def function(*args, _name=target["name"], _kind=target["accessor"], **kwargs):
                        raise AttributeError(f"property {_name!r} has no {_kind}")
                else:
                    function = functools.partial(accessor, instance)
            elif isinstance(member, (property, functools.cached_property)):
                function = (lambda: getattr(instance, target["name"]))
            else:
                function = getattr(instance, target["name"])
    return function, args, kwargs, instance, ctor


def _run_call(world, target, call_input, seconds, reuse=None):
    """A plain (sync) call's outcome, with the garbage collector treated as in an async run (see _Garbage): the
    garbage there is before the call (an earlier call's, another copy's, the checker's) is collected first, printing
    nothing (see settle_garbage); what is written while a collection runs during the call is set apart from its
    printed output; and the call ends with one more collection, before what it left behind is read (see
    _run_plain_call), so that each version's call gives the lines its own garbage printed, compared in any order (see
    child.garbage_grade).  A version that only allocates more starts a collection inside its call, and what a
    finalizer of a reference cycle prints then is not the call's own output.  A finalizer that runs at once (an
    object freed by reference counting) prints in the call, as before."""
    settle_garbage()
    with _Garbage() as garbage:
        outcome = _run_plain_call(world, target, call_input, seconds, reuse, garbage)
        if outcome.kind == "raise" and garbage.open:   # (a call that returned had its last collection already)
            try:
                with timeout(seconds):
                    garbage.collect(young=True)
            except (Exception, CallTimeout):
                pass
    if outcome.kind in ("return", "raise"):
        outcome.garbage = garbage.lines()
    return outcome


def _run_plain_call(world, target, call_input, seconds, reuse, garbage):
    del TOUCHED[:]
    del REACHED[:]
    del SANDBOX_BLOCKS[:]
    del MISSES[:], USES[:], ESCAPED[:]
    REFUSALS.clear()
    _SLOW_GETTERS.clear()   # a getter slow on one input (one that waits for a sample) may not be on the next
    _SLOW_MODULE_GETTERS.clear()
    READ_SECONDS[0] = seconds
    world.calls[0] += 1
    CALLS[0] = world.calls
    CUT[0] = world.cut
    slow_reads = SLOW_READS[0]   # (counted again after each reading, to tell where a getter ran out of time)
    instance = None
    try:
        with timeout(seconds):
            function, args, kwargs, instance, ctor = _prepare(world, target, call_input, reuse)
    except _Invalid as error:
        return Outcome("invalid", error=str(error), touched=list(TOUCHED))
    except StubTouched:
        return Outcome("unavailable", touched=list(TOUCHED))
    except CallTimeout:
        TIMED_OUT[0] += 1
        return Outcome("timeout")
    except Exception as error:
        if lacked(error):
            TIMED_OUT[0] += 1
            return Outcome("resources", error=lacked(error))
        return Outcome("invalid", error=describe(error), touched=list(TOUCHED))
    module = world.modules.get(target["module"])
    try:
        with timeout(seconds):
            before = module_snapshot(module)
    except (Exception, CallTimeout, StubTouched):
        before = None
    slow_before = SLOW_READS[0]
    del REACHED[:]
    result = None
    out, err = _Captured("out"), _Captured("err")   # (what a collection prints goes to the call's collector output)

    def again():
        f2, a2, k2, i2, _ = _prepare(world, target, call_input)
        RECORDING[0] += 1   # (code under test: see StandIn)
        try:
            return f2(*a2, **k2), a2, k2, i2
        finally:
            RECORDING[0] -= 1

    began = time.monotonic()
    opened = []
    try:
        # The time limit innermost: it has ended (and raised, if it passed) before the output is restored.
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), timeout(seconds):
            began = time.monotonic()
            RECORDING[0] += 1   # (code under test: what it does with a StandIn is noted)
            try:
                result = function(*args, **kwargs)
            finally:
                RECORDING[0] -= 1
            if inspect.iscoroutine(result):   # (an async function's call runs in a chain, see call_chain)
                result.close()
                return Outcome("invalid", error="returned a coroutine, but is not an async function (not run)")
            READ_ERROR[0] = None
            reading, value = canon_value(result, args, kwargs, opened)
            read_error, READ_ERROR[0] = READ_ERROR[0], None
            elapsed = time.monotonic() - began   # reading a returned iterator included: that is where a generator works
            # The call's last collection (see _run_call), inside its time limit and output but not its time, so
            # that what a finalizer changes is settled before what the call left behind is read: of the young
            # generations, unless an older one's collection ran during the call (see _Garbage.collect).
            garbage.collect(young=True)
        slow_value = SLOW_READS[0]
        # What the call left behind (its arguments, its instance, the module's data) is read on a clock of its
        # own, which is not the call's: a big table, or a getter that waits, is not a slow call.
        reading_left = timeout(seconds)
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), reading_left:
                state = canon_left(reading, args, kwargs, instance, ctor, module, before)
        except CallTimeout:
            if not reading_left.fired:
                raise
            # The call returned; only what it left behind is not known, so that is left out of the comparison
            # (see child.compare), as a getter that ran out of time is: the result still counts.
            state = SLOW_FORM
            SLOW_READS[0] += 1
        slow_state = SLOW_READS[0]
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), timeout(seconds):
            value, state = canon_finish(reading, value, state, again)   # the result's own behaviour: the call's
            close_generators(opened)
        if TOUCHED:
            return Outcome("unavailable", touched=list(TOUCHED))
        outcome = Outcome("return", value=value, state=state, blocked=list(SANDBOX_BLOCKS), reached=list(REACHED))
        outcome.elapsed = elapsed
        # "value": while the result was read (or its returned functions probed); "state": while what the call left
        # behind was, before the call or after it.
        outcome.slow_read = "+".join(where for where, slow in (
            ("value", slow_value > slow_before or SLOW_READS[0] > slow_state),
            ("state", slow_before > slow_reads or slow_state > slow_value)) if slow)
        if read_error is not None and isinstance(value, tuple) and value[:1] == ("iterator",):
            code = raise_code(world, read_error)
            outcome.read_raised_by = "raise statement" if code is not None else None
            outcome.read_raised_in = code_place(code)
    except StubTouched:
        return Outcome("unavailable", touched=list(TOUCHED))
    except CallTimeout:
        TIMED_OUT[0] += 1
        outcome = Outcome("timeout", blocked=list(SANDBOX_BLOCKS))
        outcome.limit = seconds
        return outcome
    except RecursionError as error:
        if type(error) is RecursionError and not raised_by_statement(world, error):
            # The interpreter's recursion limit (or a library refusing deep input): a crash for the code
            # under test.  Only the innermost frame is looked at: raise_site would walk thousands of them.
            outcome = Outcome("raise", error="builtins.RecursionError", message=clean(str(error))[:300],
                              touched=list(TOUCHED), reached=list(REACHED))
            outcome.mro = tuple(class_label(c) for c in RecursionError.__mro__)
            return outcome
        outcome = _raised(world, error, began)   # `raise RecursionError("nested too deeply")`: a rejection on purpose
        if outcome.kind != "raise":
            return outcome
    except MemoryError:
        TIMED_OUT[0] += 1
        return Outcome("resources", error="memory")
    except BaseException as error:
        if isinstance(error, KeyboardInterrupt):
            raise
        why = lacked(error)
        if why:   # a thread it could not start, open files it ran out of: the host's limit, not the code
            TIMED_OUT[0] += 1
            return Outcome("resources", error=why)
        outcome = _raised(world, error, began)
        if outcome.kind != "raise":
            return outcome
    set_output(outcome, out, err)
    outcome.keep = (args, kwargs, instance, result, ctor)
    return outcome


def close_generators_quietly(generators):
    """close_generators, within a time limit of its own, for an outcome already decided."""
    try:
        with timeout(1.0):
            close_generators(generators)
    except (Exception, CallTimeout):
        pass


def close_generators(generators):
    """Close the generators a result's form read, within the call's time limit: one left suspended (its
    reading stopped at 1000 items) runs its `finally` blocks when it is released, after the call, where
    no limit would stop it.  What closing raises, touches, reaches or is refused is not part of the call."""
    marks = len(TOUCHED), len(REACHED), len(SANDBOX_BLOCKS)
    for generator in generators:
        try:
            generator.close()
        except (CallTimeout, KeyboardInterrupt):
            raise
        except BaseException:
            pass
    del TOUCHED[marks[0]:], REACHED[marks[1]:], SANDBOX_BLOCKS[marks[2]:]


def _raised(world, error, began):
    """The outcome of a call that raised `error`."""
    if TOUCHED:
        return Outcome("unavailable", touched=list(TOUCHED))
    cause = stand_in_cause(error)
    if cause:
        return Outcome("unavailable", touched=[cause])
    outcome = Outcome("raise", error=type_name(error), message=clean(str(error))[:300], blocked=list(SANDBOX_BLOCKS),
                      reached=list(REACHED))
    outcome.mro = tuple(class_label(c) for c in type(error).__mro__)
    outcome.own_classes = tuple(class_label(c) for c in type(error).__mro__ if under_test(c))
    code = raise_code(world, error)
    outcome.raised_by = "raise statement" if code is not None else None
    if code is None and isinstance(error, SystemExit):
        code = exit_code_of(error)
    outcome.raised_in = code_place(code)
    outcome.package = package_origin(world, error, outcome.raised_by)
    outcome.elapsed = time.monotonic() - began
    outcome.stand_in = stand_in_error(error)
    if isinstance(error, SystemExit):
        outcome.exit_code = repr(error.code)
        outcome.exit_status = exit_status(error.code)
    return outcome


def exit_status(code):
    """The status a process exits with when SystemExit(code) reaches the top: None is 0, an integer (a
    bool included) is itself, and anything else is printed on stderr and gives 1."""
    if code is None:
        return 0
    if isinstance(code, int):
        return int(code)
    return 1


RAISE_LINE = re.compile(r"raise\b")
RECURSION_LIMIT = ("maximum recursion depth exceeded", "Stack overflow")


def raised_by_statement(world, error):
    """For a RecursionError: whether a raise statement of the code under test raised it (a parser that
    refuses input nested too deeply), not the interpreter's limit.  The limit's own message rules it out,
    and only the innermost frame is looked at, so a deep stack costs one walk down the traceback."""
    if str(error).startswith(RECURSION_LIMIT):
        return False
    tb = error.__traceback__
    if tb is None:
        return False
    while tb.tb_next is not None:
        tb = tb.tb_next
    filename = tb.tb_frame.f_code.co_filename
    if not _WORLD_FILE.match(filename):
        return False
    lines = world.lines(filename)
    return bool(lines) and 0 < tb.tb_lineno <= len(lines) and RAISE_LINE.match(lines[tb.tb_lineno - 1].lstrip()) is not None


def raise_site(world, error):
    """'raise statement' when the code under test raised the error on purpose: the innermost frame
    is a raise statement, or a frame of the code under test caught the error and raised it again.
    A bare `raise` (or `raise e`) in a handler leaves the original line in the traceback, but the
    frame itself stopped on the raise statement."""
    return "raise statement" if raise_code(world, error) is not None else None


def code_place(code):
    """(path, qualname) of a code object of the code under test, without its copy's tag, or None."""
    return None if code is None else (_COPY_TAG.sub("", code.co_filename, count=1), code.co_qualname)


def exit_code_of(error):
    """For a SystemExit that no raise statement raised: the code object of the frame of the code under test that
    called sys.exit (the innermost frame of the traceback, since sys.exit has none of its own), or None when the
    innermost frame is a library's (argparse exiting on a bad argument)."""
    tb = error.__traceback__
    if tb is None:
        return None
    while tb.tb_next is not None:
        tb = tb.tb_next
    return tb.tb_frame.f_code if _WORLD_FILE.match(tb.tb_frame.f_code.co_filename) else None


def raise_code(world, error):
    """The code object of the frame whose raise statement raised the error (see raise_site), or None:
    Outcome.raised_in names its function, so that the grade can tell a check the changed function
    makes itself from one a function it calls makes."""
    entries = []
    tb = error.__traceback__
    while tb is not None:
        entries.append(tb)
        tb = tb.tb_next
    for index, entry in enumerate(entries):
        filename = entry.tb_frame.f_code.co_filename
        if not _WORLD_FILE.match(filename):
            continue
        lines = world.lines(filename)
        if not lines:
            continue

        def is_raise(number):   # `raise ...`, not a line that starts with a name such as `raised = ...`
            return isinstance(number, int) and 0 < number <= len(lines) and RAISE_LINE.match(lines[number - 1].lstrip()) is not None

        stopped = entry.tb_frame.f_lineno
        if (index == len(entries) - 1 and is_raise(entry.tb_lineno)) or (stopped != entry.tb_lineno and is_raise(stopped)):
            return entry.tb_frame.f_code
    return None


def package_origin(world, error, raised_by=None):
    """The installed package an exception came from, or None.  It came from one when a frame between
    the raise and the code under test belongs to a package imported for real, or when the code under
    test called the package's own C code (the exception is a class the package defines, and no raise
    statement of the code under test raised it).  Such an exception may say more about what the sandbox
    lacks (settings, environment variables, a network, files) than about the code under test."""
    real = PACKAGE_USED | world.real_packages
    if not real:
        return None
    frames = []
    tb = error.__traceback__
    while tb is not None:
        frames.append(tb.tb_frame)
        tb = tb.tb_next
    for frame in reversed(frames):
        if _WORLD_FILE.match(frame.f_code.co_filename):
            break
        top = str(frame.f_globals.get("__name__") or "").split(".")[0]
        if top in real:
            return top
    if (raised_by or raise_site(world, error)) == "raise statement":
        return None
    top = str(getattr(type(error), "__module__", None) or "").split(".")[0]
    return top if top in real else None


def _holds_stub(value, depth=0):
    if is_stub(value):
        return True
    if depth < 2 and isinstance(value, (list, tuple, set, frozenset)):
        return any(_holds_stub(v, depth + 1) for v in list(value)[:50])
    if depth < 2 and isinstance(value, dict):
        return any(_holds_stub(v, depth + 1) or _holds_stub(k, depth + 1) for k, v in list(value.items())[:50])
    return False


def stand_in_cause(error):
    """A note when an exception was caused by a stand-in for missing code, else None.

    C functions reject a stand-in with a TypeError that never touches it
    (re.compile(stand_in)); attribute probes on one raise AttributeError.  Such an
    error says nothing about the code under test.
    """
    if not isinstance(error, (TypeError, AttributeError)):
        return None
    text = str(error)
    if "UnavailableValue" in text or "Unavailable[" in text or "of unavailable " in text:
        return f"{type(error).__name__} from a stand-in: {text[:120]}"
    if not isinstance(error, TypeError):
        return None
    tb = error.__traceback__
    frame = None
    while tb is not None:
        if _WORLD_FILE.match(tb.tb_frame.f_code.co_filename):
            frame = tb.tb_frame
        tb = tb.tb_next
    if frame is None:
        return None
    names = [v for v in list(frame.f_locals.values())[:100]]
    names += [frame.f_globals.get(n) for n in frame.f_code.co_names[:200] if n in frame.f_globals]
    if any(_holds_stub(v) for v in names):
        return f"TypeError next to a stand-in for missing code: {text[:120]}"
    return None
