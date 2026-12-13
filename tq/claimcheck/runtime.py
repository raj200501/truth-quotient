"""Loading slices and calling functions inside the sandbox process.

Each version of the code (old, new) gets its own World: its own module objects,
built statement by statement from the slice, with a private import function.
Nothing is shared between the two versions except the standard library.
"""
import ast
import builtins
import contextvars
import copy
import dataclasses
import datetime
import decimal
import enum
import fractions
import inspect
import math
import pathlib
import re
import signal
import sys
import types
import uuid

from . import astutil
from .stubs import REACHED, Stub, StubBase, StubTouched, TOUCHED, exception_types, is_stub, stub_name

FUTURE_ANNOTATIONS = 0x1000000  # __future__.annotations.compiler_flag
SANDBOX_BLOCKS = []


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


class Omitted:
    """A parameter left at its default."""

    def __repr__(self):
        return "<default>"


OMIT = Omitted()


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
        self._root = types.ModuleType(self.prefix)
        self._root.__path__ = []
        sys.modules[self.prefix] = self._root
        self.builtins = dict(builtins.__dict__)
        self.builtins["__import__"] = self._import
        self.builtins["__cc_exc__"] = exception_types
        self.optional = {name: set(m.get("optional_imports", [])) for name, m in data["modules"].items()}
        # Each version runs in its own context, with its own decimal context: a
        # module-level `getcontext().prec = 50` in one version must not change
        # the arithmetic of the other.
        self.context = contextvars.copy_context()
        self.context.run(decimal.setcontext, decimal.Context())
        self._active = False

    def enter(self, function, *args, **kwargs):
        """Run `function` inside this version's context (re-entrant)."""
        if self._active:
            return function(*args, **kwargs)
        self._active = True
        try:
            return self.context.run(function, *args, **kwargs)
        finally:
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
        if top in sys.stdlib_module_names or top in self.real_packages:
            return builtins.__import__(absolute, None, None, fromlist, 0)
        frame = sys._getframe(1)
        if caller in self.optional and frame.f_lineno in self.optional[caller]:
            raise ModuleNotFoundError(f"No module named {absolute!r} (not available to the checker)")
        self.stubbed.append(absolute)
        stub = Stub(absolute if fromlist else top)
        return stub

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
        self._execute(name, module, info)
        return module

    def filename(self, path):
        return f"<{self.tag}>/{path}"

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
        for unbound in info.get("unbound", []):
            if unbound not in namespace and not hasattr(builtins, unbound):
                namespace[unbound] = Stub(f"{name}.{unbound} (not found)")

    def _run_statement(self, name, info, statement, namespace, flags):
        def run(node):
            code = compile(ast.Module(body=[node], type_ignores=[]), self.filename(info["path"]), "exec", flags=flags, dont_inherit=True)
            exec(code, namespace)

        try:
            with timeout(5.0):
                run(statement)
            return
        except (Exception, StubTouched, CallTimeout, SystemExit) as error:
            first_error = error
        decorated = isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and statement.decorator_list
        if decorated:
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
        self.failures.append({"module": name, "line": statement.lineno, "error": describe(first_error)})
        for bound in astutil.binds(statement):
            if bound != "*" and bound not in namespace:
                namespace[bound] = Stub(f"{name}.{bound} (statement at line {statement.lineno} failed)")

    # -- resolving the function under test -------------------------------------
    def resolve(self, module_name, qualname):
        module = self.load(module_name)
        value = module
        for part in qualname.split("."):
            value = getattr(value, part)
        return value

    def materialize(self, value):
        if isinstance(value, EnumPick):
            members = list(self.resolve(value.module, value.qualname))
            return members[value.index % len(members)]
        if isinstance(value, Construct):
            cls = self.resolve(value.module, value.qualname)
            return cls(*[self.materialize(a) for a in value.args], **{k: self.materialize(v) for k, v in value.kwargs.items()})
        if isinstance(value, list):
            return [self.materialize(v) for v in value]
        if isinstance(value, tuple):
            return tuple(self.materialize(v) for v in value)
        if isinstance(value, dict):
            return {self.materialize(k): self.materialize(v) for k, v in value.items()}
        if isinstance(value, set):
            return {self.materialize(v) for v in value}
        if isinstance(value, frozenset):
            return frozenset(self.materialize(v) for v in value)
        if isinstance(value, types.SimpleNamespace):
            return types.SimpleNamespace(**{k: self.materialize(v) for k, v in vars(value).items()})
        if isinstance(value, bytearray):
            return bytearray(value)
        return value


class ExceptClauses(ast.NodeTransformer):
    """`except X:` becomes `except __cc_exc__(X):` (see stubs.exception_types)."""

    def visit_ExceptHandler(self, node):
        self.generic_visit(node)
        if node.type is not None:
            wrapped = ast.Call(func=ast.Name(id="__cc_exc__", ctx=ast.Load()), args=[node.type], keywords=[])
            node.type = ast.copy_location(wrapped, node.type)
        return node


def describe(error):
    text = str(error)
    if len(text) > 160:
        text = text[:157] + "..."
    return f"{type(error).__name__}: {text}"


class timeout:
    """Raise CallTimeout in the main thread after `seconds` of wall time."""

    def __init__(self, seconds):
        self.seconds = seconds

    def __enter__(self):
        self.previous = signal.signal(signal.SIGALRM, self._fire)
        signal.setitimer(signal.ITIMER_REAL, self.seconds)

    def _fire(self, signum, frame):
        raise CallTimeout(f"no result within {self.seconds}s")

    def __exit__(self, *exc):
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, self.previous)
        return False


# -- canonical forms of results ---------------------------------------------------

_ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")
_WORLD_FILE = re.compile(r"<[a-z0-9]+>/")
_PREFIX = re.compile(r"_cc_[a-z0-9]+_\.")
SIMPLE = (datetime.date, datetime.time, datetime.timedelta, datetime.timezone, decimal.Decimal, fractions.Fraction,
          uuid.UUID, pathlib.PurePath, complex, range, slice)


def clean(text):
    return _PREFIX.sub("", _ADDRESS.sub("", text))


def type_name(value):
    t = type(value)
    return clean(f"{t.__module__}.{t.__qualname__}")


def canon(value, depth=0, seen=None):
    """A plain-data form of a value that can be compared across the two versions."""
    if seen is None:
        seen = set()
    if depth > 12:
        return ("depth",)
    if is_stub(value) or isinstance(value, StubBase):
        TOUCHED.append("result holds an unavailable value")
        raise StubTouched("result", "returned")
    t = type(value)
    if value is None or t in (bool, int, str, bytes):
        return (t.__name__, value)
    if t is float:
        return ("float", "nan") if value != value else ("float", value)
    if isinstance(value, enum.Enum):
        return ("enum", type_name(value), value.name)
    if isinstance(value, SIMPLE):
        return ("value", type_name(value), clean(repr(value)))
    if isinstance(value, (int, str, bytes, float)):
        base = int if isinstance(value, int) else str if isinstance(value, str) else bytes if isinstance(value, bytes) else float
        return ("sub", type_name(value), canon(base(value), depth + 1, seen))
    key = id(value)
    if key in seen:
        return ("cycle",)
    seen = seen | {key}
    if isinstance(value, (list, tuple)):
        items = tuple(canon(v, depth + 1, seen) for v in value)
        if t in (list, tuple):
            return (t.__name__, items)
        fields = getattr(value, "_fields", None)
        return ("seq", type_name(value), items, tuple(fields) if fields else None)
    if isinstance(value, bytearray):
        return ("bytearray", bytes(value))
    if isinstance(value, (dict, types.MappingProxyType)):
        items = tuple((canon(k, depth + 1, seen), canon(v, depth + 1, seen)) for k, v in value.items())
        return ("dict", items) if t is dict else ("mapping", type_name(value), items)
    if isinstance(value, (set, frozenset)):
        items = [canon(v, depth + 1, seen) for v in value]
        return ("set" if t in (set, frozenset) else type_name(value), tuple(sorted(items, key=repr)))
    if isinstance(value, BaseException):
        return ("exception", type_name(value), canon(value.args, depth + 1, seen))
    if isinstance(value, types.GeneratorType) or (hasattr(value, "__next__") and hasattr(value, "__iter__") and not isinstance(value, type)):
        items = []
        for item in value:
            items.append(canon(item, depth + 1, seen))
            if len(items) >= 1000:
                items.append(("truncated",))
                break
        return ("iterator", tuple(items))
    if isinstance(value, re.Pattern):
        return ("pattern", value.pattern, value.flags)
    if isinstance(value, (types.FunctionType, types.BuiltinFunctionType, types.MethodType, type, functools_partial())):
        return ("callable", clean(getattr(value, "__module__", "") or ""), clean(getattr(value, "__qualname__", repr(value))))
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return ("object", type_name(value), tuple((f.name, canon(getattr(value, f.name, None), depth + 1, seen)) for f in dataclasses.fields(value)))
    state = {}
    if hasattr(value, "__dict__"):
        state.update(vars(value))
    for cls in type(value).__mro__:
        for slot in getattr(cls, "__slots__", ()) or ():
            if isinstance(slot, str) and slot not in ("__dict__", "__weakref__") and hasattr(value, slot):
                state[slot] = getattr(value, slot)
    if state or hasattr(value, "__dict__"):
        return ("object", type_name(value), tuple(sorted(((k, canon(v, depth + 1, seen)) for k, v in state.items()), key=lambda kv: kv[0])))
    return ("repr", type_name(value), clean(repr(value)))


def functools_partial():
    import functools
    return functools.partial


def unordered(form):
    """The canonical form with dictionary order removed.

    Python's own == ignores the order of dict items, so a difference only in that
    order is minor.  Lists, tuples and iterators keep their order: [1, 2] != [2, 1].
    """
    if isinstance(form, tuple) and form:
        head = form[0]
        if head == "dict" and len(form) == 2:
            return (head, frozenset((unordered(k), unordered(v)) for k, v in form[1]))
        if head == "mapping" and len(form) == 3:
            return (head, form[1], frozenset((unordered(k), unordered(v)) for k, v in form[2]))
        return tuple(unordered(x) if isinstance(x, tuple) else x for x in form)
    return form


def loose(form, private=True, mappings=True):
    """The canonical form without what callers cannot rely on.

    private:  attributes whose names start with an underscore (a cache a refactor
              adds as self._area is not behaviour).
    mappings: the type of a mapping whose items are equal (dict and OrderedDict
              compare equal with ==), and the order of its items.
    """
    if not isinstance(form, tuple) or not form:
        return form
    head = form[0]
    if head == "object" and len(form) == 3 and private:
        return ("object", form[1], tuple((k, loose(v, private, mappings)) for k, v in form[2] if not str(k).startswith("_")))
    if mappings and head == "dict" and len(form) == 2:
        return ("mapping*", frozenset((loose(k, private, mappings), loose(v, private, mappings)) for k, v in form[1]))
    if mappings and head == "mapping" and len(form) == 3:
        return ("mapping*", frozenset((loose(k, private, mappings), loose(v, private, mappings)) for k, v in form[2]))
    return tuple(loose(x, private, mappings) if isinstance(x, tuple) else x for x in form)


def same_items(a, b):
    """Same elements in a different order (for labelling list-order differences)."""
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == 2 and len(b) == 2 and a[0] == b[0] and a[0] in ("list", "tuple", "iterator"):
        return sorted(map(repr, a[1])) == sorted(map(repr, b[1])) and a[1] != b[1]
    return False


def close(a, b, rel=1e-9, abs_=1e-12):
    """Equal up to floating-point rounding."""
    if isinstance(a, tuple) and isinstance(b, tuple):
        if len(a) != len(b):
            return False
        if len(a) == 2 and a[0] == "float" and b[0] == "float" and isinstance(a[1], float) and isinstance(b[1], float):
            return math.isclose(a[1], b[1], rel_tol=rel, abs_tol=abs_)
        return all(close(x, y, rel, abs_) for x, y in zip(a, b))
    return a == b


# -- calling ----------------------------------------------------------------------

class Outcome:
    __slots__ = ("kind", "value", "error", "message", "state", "touched", "blocked", "lines", "reached", "keep")

    def __init__(self, kind, value=None, error=None, message=None, state=None, touched=(), blocked=(), lines=(), reached=()):
        self.kind = kind          # return | raise | unavailable | timeout | invalid
        self.value = value
        self.error = error
        self.message = message
        self.state = state
        self.touched = list(touched)
        self.blocked = list(blocked)
        self.lines = lines
        self.reached = list(reached)   # stand-ins looked at during the run (see stubs.REACHED)
        self.keep = None               # the run's objects, held so that no later run reuses their addresses

    def summary(self):
        out = {"kind": self.kind}
        if self.kind == "return":
            out["value"] = shorten(self.value)
        if self.kind == "raise":
            out["error"] = self.error
            out["message"] = (self.message or "")[:200]
        if self.touched:
            out["touched"] = self.touched[:3]
        if self.blocked:
            out["blocked"] = self.blocked[:3]
        if self.reached:
            out["reached"] = self.reached[:3]
        return out


def pretty(form, depth=0):
    """Python-like text for a canonical form, for people to read."""
    if not isinstance(form, tuple) or not form or depth > 8:
        return repr(form)
    head = form[0]
    if head in ("int", "str", "bytes", "bool", "NoneType") and len(form) == 2:
        return repr(form[1])
    if head == "float":
        return "nan" if form[1] == "nan" else repr(form[1])
    if head == "list":
        return "[" + ", ".join(pretty(x, depth + 1) for x in form[1]) + "]"
    if head == "tuple":
        inner = ", ".join(pretty(x, depth + 1) for x in form[1])
        return f"({inner},)" if len(form[1]) == 1 else f"({inner})"
    if head == "set":
        return "{" + ", ".join(pretty(x, depth + 1) for x in form[1]) + "}" if form[1] else "set()"
    if head == "dict":
        return "{" + ", ".join(f"{pretty(k, depth + 1)}: {pretty(v, depth + 1)}" for k, v in form[1]) + "}"
    if head == "mapping" and len(form) == 3:
        inner = ", ".join(f"{pretty(k, depth + 1)}: {pretty(v, depth + 1)}" for k, v in form[2])
        return f"{form[1].rsplit('.', 1)[-1]}({{{inner}}})" if inner else f"{form[1].rsplit('.', 1)[-1]}()"
    if head == "iterator":
        return "iter([" + ", ".join(pretty(x, depth + 1) for x in form[1]) + "])"
    if head in ("value", "repr"):
        return form[2]
    if head == "enum":
        return f"{form[1].rsplit('.', 1)[-1]}.{form[2]}"
    if head == "sub":
        return f"{form[1].rsplit('.', 1)[-1]}({pretty(form[2], depth + 1)})"
    if head == "seq":
        return f"{form[1].rsplit('.', 1)[-1]}(" + ", ".join(pretty(x, depth + 1) for x in form[2]) + ")"
    if head == "object":
        return f"{form[1].rsplit('.', 1)[-1]}(" + ", ".join(f"{k}={pretty(v, depth + 1)}" for k, v in form[2]) + ")"
    if head == "exception":
        return f"{form[1].rsplit('.', 1)[-1]}{pretty(form[2], depth + 1)}"
    if head == "callable":
        return f"<function {form[2]}>"
    if head == "pattern":
        return f"re.compile({form[1]!r})"
    if head == "cycle":
        return "..."
    if head == "bytearray":
        return f"bytearray({form[1]!r})"
    if len(form) == 2 and isinstance(form[1], tuple):
        return f"{head.rsplit('.', 1)[-1]}(" + ", ".join(f"{pretty(k, depth + 1)}: {pretty(v, depth + 1)}" if isinstance(k, tuple) else pretty(k, depth + 1)
                                                for k, v in (p if isinstance(p, tuple) and len(p) == 2 else (p, None) for p in form[1])) + ")"
    return repr(form)


def shorten(form, limit=400):
    text = pretty(form)
    return text if len(text) <= limit else text[:limit - 3] + "..."


def call(world, target, call_input, seconds):
    """Run the function under test in one version on one input."""
    return world.enter(_call, world, target, call_input, seconds)


def _call(world, target, call_input, seconds):
    del TOUCHED[:]
    del REACHED[:]
    del SANDBOX_BLOCKS[:]
    instance = None
    try:
        with timeout(seconds):
            args = world.materialize(call_input["args"])
            kwargs = world.materialize(call_input["kwargs"])
            args = [a for a in args if a is not OMIT]
            kwargs = {k: v for k, v in kwargs.items() if v is not OMIT}
            if target["kind"] == "function":
                function = world.resolve(target["module"], target["qualname"])
            else:
                cls = world.resolve(target["module"], target["class"])
                member = inspect.getattr_static(cls, target["name"])
                if isinstance(member, (staticmethod, classmethod)):
                    function = getattr(cls, target["name"])
                else:
                    try:
                        instance = world.materialize(call_input["self"])
                    except (Exception, CallTimeout) as error:
                        return Outcome("invalid", error=describe(error), touched=list(TOUCHED))
                    if isinstance(member, property):
                        function = (lambda: getattr(instance, target["name"]))
                    else:
                        function = getattr(instance, target["name"])
    except StubTouched:
        return Outcome("unavailable", touched=list(TOUCHED))
    except CallTimeout:
        return Outcome("timeout")
    except Exception as error:
        return Outcome("invalid", error=describe(error), touched=list(TOUCHED))
    del REACHED[:]
    result = None
    try:
        with timeout(seconds):
            result = function(*args, **kwargs)
            if inspect.iscoroutine(result):
                result.close()
                return Outcome("invalid", error="coroutine (async functions are not run)")
            value = canon(result)
            state = canon({"args": args, "kwargs": kwargs, "self": instance})
        if TOUCHED:
            return Outcome("unavailable", touched=list(TOUCHED))
        outcome = Outcome("return", value=value, state=state, blocked=list(SANDBOX_BLOCKS), reached=list(REACHED))
    except StubTouched:
        return Outcome("unavailable", touched=list(TOUCHED))
    except CallTimeout:
        return Outcome("timeout")
    except RecursionError:
        return Outcome("raise", error="RecursionError", message="maximum recursion depth exceeded", touched=list(TOUCHED),
                       reached=list(REACHED))
    except MemoryError:
        return Outcome("timeout", error="MemoryError")
    except BaseException as error:
        if isinstance(error, (KeyboardInterrupt, SystemExit)) and not isinstance(error, SystemExit):
            raise
        if TOUCHED:
            return Outcome("unavailable", touched=list(TOUCHED))
        cause = stand_in_cause(error)
        if cause:
            return Outcome("unavailable", touched=[cause])
        outcome = Outcome("raise", error=type_name(error), message=clean(str(error))[:300], blocked=list(SANDBOX_BLOCKS),
                          reached=list(REACHED))
    outcome.keep = (args, kwargs, instance, result)
    return outcome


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
