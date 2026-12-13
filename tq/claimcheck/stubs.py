"""Stand-ins for code the checker does not have.

A stub can be imported, stored, passed around and used as a base class or a
dictionary key.  Anything that would need its real behaviour (calling it,
iterating it, comparing it, doing arithmetic with it, converting it to text)
records the touch and raises StubTouched.  An input whose run touches a stub is
left out of the comparison: the checker never guesses what missing code does.
"""

TOUCHED = []
REACHED = []   # stubs that were looked at without being used (attribute access, hashing, isinstance)


class StubTouched(BaseException):
    """Raised when code needs the behaviour of something the checker does not have.

    It derives from BaseException so that ``except Exception`` in the code under
    test does not swallow it.  TOUCHED is recorded as well, for code that catches
    everything.
    """

    def __init__(self, name, how):
        super().__init__(f"{how} on unavailable {name}")
        self.name = name
        self.how = how


def _name(stub):
    return object.__getattribute__(stub, "_stub_name")


def touch(stub, how):
    name = _name(stub)
    TOUCHED.append(f"{name} ({how})")
    raise StubTouched(name, how)


class StubMeta(type):
    """Class attributes a class inherits from an unavailable base are unknown too."""

    def __getattr__(cls, attribute):
        if attribute.startswith("__") and attribute.endswith("__"):
            raise AttributeError(attribute)
        name = f"{cls.__dict__.get('_stub_base_name', cls.__name__)}.{attribute}"
        TOUCHED.append(f"{name} (inherited class attribute)")
        raise StubTouched(name, "inherited class attribute")


class StubBase(metaclass=StubMeta):
    """What a class gets in place of an unavailable base class."""

    _stub_base_name = "unavailable base"

    def __init__(self, *args, **kwargs):
        name = type(self).__dict__.get("_stub_base_name") or self._stub_base_name
        TOUCHED.append(f"{name} (base __init__)")
        raise StubTouched(name, "base __init__")

    def __getattr__(self, attribute):
        if attribute.startswith("__") and attribute.endswith("__"):
            raise AttributeError(attribute)
        name = f"{self._stub_base_name}.{attribute}"
        TOUCHED.append(f"{name} (inherited attribute)")
        raise StubTouched(name, "inherited attribute")


def reach(stub, how):
    if len(REACHED) < 50:
        REACHED.append(f"{_name(stub)} ({how})")


def _raiser(how):
    def method(self, *args, **kwargs):
        touch(self, how)
    method.__name__ = how
    return method


class UnavailableValue:
    """A stand-in for a name from a package the checker does not have.

    The class name is distinctive on purpose: a TypeError raised by C code that
    was handed one ("... not UnavailableValue") is recognised as caused by the
    missing package, not by the code under test.
    """

    __slots__ = ("_stub_name", "_stub_children", "_stub_base")

    def __init__(self, name):
        object.__setattr__(self, "_stub_name", name)
        object.__setattr__(self, "_stub_children", {})
        object.__setattr__(self, "_stub_base", None)

    def __getattr__(self, attribute):
        if attribute.startswith("__") and attribute.endswith("__"):
            reach(self, f"probe {attribute}")
            raise AttributeError(f"{attribute} of unavailable {_name(self)}")
        reach(self, f"attribute {attribute}")
        children = object.__getattribute__(self, "_stub_children")
        if attribute not in children:
            children[attribute] = UnavailableValue(f"{_name(self)}.{attribute}")
        return children[attribute]

    def __setattr__(self, attribute, value):
        touch(self, f"set attribute {attribute}")

    def __delattr__(self, attribute):
        touch(self, f"delete attribute {attribute}")

    def __repr__(self):
        TOUCHED.append(f"{_name(self)} (repr)")
        return f"<unavailable {_name(self)}>"

    def __hash__(self):
        reach(self, "hash")
        return id(self)

    def __eq__(self, other):
        if other is self:
            return True
        touch(self, "==")

    def __ne__(self, other):
        if other is self:
            return False
        touch(self, "!=")

    def __mro_entries__(self, bases):
        base = object.__getattribute__(self, "_stub_base")
        if base is None:
            base = StubMeta(f"Unavailable[{_name(self)}]", (StubBase,), {"_stub_base_name": _name(self)})
            object.__setattr__(self, "_stub_base", base)
        return (base,)

    def __instancecheck__(self, instance):
        reach(self, "isinstance")
        base = object.__getattribute__(self, "_stub_base")
        return base is not None and isinstance(instance, base)

    def __subclasscheck__(self, subclass):
        reach(self, "issubclass")
        base = object.__getattribute__(self, "_stub_base")
        return base is not None and isinstance(subclass, type) and issubclass(subclass, base)

    def __getitem__(self, item):
        # Subscripting a stub is how typing generics are written (Model[int]); the
        # result is another stub, and only using it touches it.
        reach(self, "subscript")
        return UnavailableValue(f"{_name(self)}[...]")

    def __or__(self, other):
        # `Session | None` in an annotation, evaluated when the function is defined: the
        # result is another stub, and only using it touches it (as for subscripts).
        reach(self, "| in an annotation")
        return UnavailableValue(f"{_name(self)} | ...")

    def __ror__(self, other):
        reach(self, "| in an annotation")
        return UnavailableValue(f"... | {_name(self)}")


Stub = UnavailableValue

for _how in (
    "__call__", "__iter__", "__next__", "__len__", "__bool__", "__contains__",
    "__setitem__", "__delitem__", "__lt__", "__le__", "__gt__", "__ge__",
    "__add__", "__radd__", "__sub__", "__rsub__", "__mul__", "__rmul__",
    "__matmul__", "__rmatmul__", "__truediv__", "__rtruediv__", "__floordiv__",
    "__rfloordiv__", "__mod__", "__rmod__", "__pow__", "__rpow__", "__divmod__",
    "__rdivmod__", "__lshift__", "__rlshift__", "__rshift__", "__rrshift__",
    "__and__", "__rand__", "__xor__", "__rxor__",
    "__neg__", "__pos__", "__abs__", "__invert__", "__int__", "__float__",
    "__complex__", "__index__", "__round__", "__trunc__", "__floor__", "__ceil__",
    "__str__", "__format__", "__bytes__", "__enter__", "__exit__",
    "__aenter__", "__aexit__", "__await__", "__aiter__", "__anext__",
    "__reversed__", "__fspath__", "__iadd__", "__isub__", "__imul__", "__ior__",
    "__iand__",
):
    setattr(Stub, _how, _raiser(_how))
del _how


def is_stub(value):
    return isinstance(value, Stub) or (isinstance(value, type) and issubclass(value, StubBase))


def stub_name(value):
    if isinstance(value, Stub):
        return _name(value)
    return getattr(value, "_stub_base_name", None) or getattr(value, "__name__", "unavailable class")


def exception_types(value):
    """What an `except` clause of the code under test can catch.

    Classes from packages the checker does not have are dropped from the clause:
    no exception raised during a run can be an instance of a class whose code
    never ran, so they could not have matched.  (Without this, Python raises
    TypeError for a clause naming a stand-in, and that TypeError would replace
    the exception the code really raised.)
    """
    items = value if isinstance(value, tuple) else (value,)
    if not any(is_stub(item) for item in items):
        return value
    kept = []
    for item in items:
        if is_stub(item):
            if len(REACHED) < 50:
                REACHED.append(f"{stub_name(item)} (except clause)")
        else:
            kept.append(item)
    return tuple(kept)
