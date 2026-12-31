"""More ordinary inputs for a counterexample the search found (see child.Search.ordinary_input).

The search shrinks a difference towards the smallest input that shows it: the empty string, an empty dict or
list, 0, a lone comma.  A reader takes such an input for an edge case even where the difference shows on any
input at all.  So once a difference is confirmed on fresh copies, the search process tries, in the same sandbox,
a bounded set of more ordinary inputs of the same kinds: for each argument in turn, then for all of them together,
substitutes made here (substitutes).  It keeps those on which every copy runs as the search requires (the control
copy repeats the old result) and the difference is of exactly the same class, and the most ordinary of them by a
fixed score (score) is confirmed on fresh copies; the engine then confirms it with a repro script as it confirms
any counterexample, and shows it only if it reproduces with the same tier, caveats and provenance as the smallest
input, which the result keeps as minimal_input.

A substitute never changes a value's kind: a str gets other strs, an int other ints, a float other floats, bytes
other bytes, a list, tuple, set, frozenset or dict one of the same type with typical items (an empty one gets one
to three of the kind its parameter's spec names; a dict the keys the code reads, where the checker knows them), an
instance of a class of the code the same class built from more ordinary arguments, an iterator argument an iterator
over typical items.  bools, None, enum members, members of a Literal, paths, decimals, dates, callables and the
collections module's types stay as they are.
"""
import string
import types

from .child import unusual
from .runtime import Construct, OMIT, OneShot

MAX_CANDIDATES = 64   # inputs tried for one counterexample, at most
TOGETHER = 8          # of them kept for inputs that change several arguments at once
SECONDS = 3.0         # the time they may take (checked before each input)
RESERVE = 30.0        # seconds of the search process's time limit that must be left for the step to start
CONFIRM = 3           # candidates confirmed on fresh copies, best first, until one confirms

# Typical values, in the order they are tried; among equally ordinary inputs the one tried first is shown.
# An argument that is a str: a word, a name, a sentence, a file name, a comma-separated list (and one with a trailing
# comma, an item left empty as people type it), digits.
TEXT = ("hello", "Alice", "the quick brown fox", "report.txt", "red, green, blue", "red, green,", "42")
WORDS = ("red", "green", "blue", "yellow", "purple", "orange")   # strs inside a container, one per distinct value
KEYS = ("name", "value", "color", "size")   # str keys of a dict whose keys the checker does not know
INTS = (2, 1, 3, 10)
FLOATS = (1.5, 2.5, 0.5, 10.0)
BYTES = (b"hello", b"data")

PLAIN = frozenset(string.ascii_letters + string.digits + " .,;:-_/'!?()")
TEXT_SIZE = (2, 24)   # characters of an ordinary str (or bytes)
ITEMS_SIZE = 3        # items of an ordinary container, at most
ZERO = (0, 0, 0, 0, 0)
NOTHING = object()    # no value of that kind can be made
CONTAINERS = (list, tuple, set, frozenset)


def plain(text):
    """Whether a non-empty str reads as ordinary text: ASCII letters, digits, spaces and common punctuation, at
    least one letter or digit, and no space at either end."""
    return bool(text) and all(c in PLAIN for c in text) and any(c.isalnum() for c in text) and text == text.strip()


def penalties(value, out, depth=0):
    """Add what makes `value` less ordinary to out = [edge, empty, zero, odd, size] (see score)."""
    if depth > 8 or value is OMIT:
        return out
    if value is None:
        out[2] += 1
        return out
    kind = type(value)
    if kind is bool:
        return out
    if kind in (int, float, str, bytes):
        if unusual(value):
            out[0] += 1
            if kind is float:
                return out
    if kind is int:
        out[2] += value <= 0
        out[4] += max(0, len(str(abs(value))) - 4)
    elif kind is float:
        if value <= 0:
            out[2] += 1
        elif not 1e-3 <= value <= 1e6:
            out[4] += 1
    elif kind in (str, bytes):
        text = value if kind is str else value.decode("latin-1")
        if not text:
            out[1] += 1
        else:
            out[3] += not plain(text)
            low, high = TEXT_SIZE
            out[4] += max(0, low - len(text)) + (-(-(len(text) - high) // high) if len(text) > high else 0)
    elif kind in CONTAINERS or kind is dict or isinstance(value, OneShot):
        items = value.items if isinstance(value, OneShot) else list(value)
        if not items:
            out[1] += 1
        out[4] += max(0, len(items) - ITEMS_SIZE)
        for item in items[:100]:
            penalties(item, out, depth + 1)
            if kind is dict:
                penalties(value[item], out, depth + 1)
    elif isinstance(value, Construct):
        for item in list(value.args) + list(value.kwargs.values()):
            penalties(item, out, depth + 1)
    elif isinstance(value, types.SimpleNamespace):
        for item in vars(value).values():
            penalties(item, out, depth + 1)
    return out


def score(call_input):
    """How far an input is from ordinary, lower being more ordinary, compared in this order: values with an edge
    note (NaN, a lone surrogate, an integer beyond 64 bits: see child.unusual); empty strs, bytes and containers;
    None, zero and negative numbers; non-empty strs (and bytes) that are not plain text (see plain); and the
    distance from typical sizes, summed: a str shorter than 2 or longer than 24 characters (one per character
    short, one per 24 characters over), a container of more than 3 items (one per item over), an int of more
    than four digits (one per digit over), a positive float outside 0.001 to 1,000,000 (one).  Each counts once
    per value, at every depth (the items of a list, the keys and values of a dict, the arguments an instance is
    built from)."""
    out = [0, 0, 0, 0, 0]
    for value in list(call_input.get("args") or []) + list((call_input.get("kwargs") or {}).values()):
        penalties(value, out)
    if call_input.get("self") is not None:
        penalties(call_input["self"], out)
    return tuple(out)


def ordinary(value):
    """Whether nothing in the value makes it less ordinary (its score is zero)."""
    return tuple(penalties(value, [0, 0, 0, 0, 0])) == ZERO


def positional(params):
    """The parameters the search passes by position, in order (see strategies.signature_strategies)."""
    return [p for p in params or [] if p.get("kind", "pos_or_kw") == "pos"
            or (p.get("kind", "pos_or_kw") == "pos_or_kw" and not p.get("default"))]


def slots(call_input, params, self_spec):
    """(key, value, spec) for each argument of a call input: ("args", i), ("kwargs", name) and ("self",)."""
    by_position = positional(params)
    by_name = {p.get("name"): p for p in params or []}
    out = []
    for i, value in enumerate(call_input.get("args") or []):
        out.append((("args", i), value, by_position[i].get("spec") if i < len(by_position) else None))
    for name, value in (call_input.get("kwargs") or {}).items():
        if value is not OMIT:
            out.append((("kwargs", name), value, (by_name.get(name) or {}).get("spec")))
    if call_input.get("self") is not None:
        out.append((("self",), call_input["self"], self_spec))
    return out


def replace(call_input, changes):
    """A copy of the call input with the arguments named in `changes` ({key: value}, keys as slots gives them)."""
    new = {"args": list(call_input.get("args") or []), "kwargs": dict(call_input.get("kwargs") or {}),
           "self": call_input.get("self")}
    for key, value in changes.items():
        if key[0] == "args":
            new["args"][key[1]] = value
        elif key[0] == "kwargs":
            new["kwargs"][key[1]] = value
        else:
            new["self"] = value
    return new


def members(spec):
    """The members of a union spec (nested unions too), or [spec]; [] for no spec."""
    if not isinstance(spec, dict):
        return []
    if spec.get("t") == "union":
        return [m for part in spec.get("of") or [] for m in members(part)]
    return [spec]


KIND = {str: "str", int: "int", float: "float", bytes: "bytes", bool: "bool", list: "list", tuple: "tuple",
        set: "set", frozenset: "frozenset", dict: "dict"}


def member(spec, value):
    """The member of a (union) spec that `value` is a value of, or None when none says so."""
    options = members(spec)
    if isinstance(value, Construct):
        found = [m for m in options if m.get("t") == "class" and m.get("qualname") == value.qualname]
    elif isinstance(value, OneShot):
        found = [m for m in options if m.get("t") == "list"]
    elif isinstance(value, types.SimpleNamespace):
        found = [m for m in options if m.get("t") == "obj"]
    else:
        kind = KIND.get(type(value))
        found = [m for m in options if m.get("t") == kind] + ([m for m in options if m.get("t") == "list"] if kind == "tuple" else [])
    if found:
        return found[0]
    for m in options:
        try:
            if m.get("t") == "literal" and value in (m.get("values") or []):
                return m
        except Exception:   # (a value that cannot be compared)
            pass
    return None


def literal(spec, value):
    """Whether the value is a member of a Literal its spec names (it then stays as it is)."""
    found = member(spec, value)
    return bool(found) and found.get("t") == "literal"


def element_spec(spec, index):
    """The spec of item `index` of a container value whose (member) spec is `spec`."""
    if not spec:
        return None
    t, of = spec.get("t"), spec.get("of")
    if t == "tuple" and not spec.get("variadic"):
        return of[index] if isinstance(of, list) and index < len(of) else None
    if t in ("list", "set", "frozenset", "tuple"):
        return of if isinstance(of, dict) else None
    return None


def word(position):
    return WORDS[position] if position < len(WORDS) else f"item{position + 1}"


def leaf(kind, position):
    """A typical str, int, float or bytes inside a container or an instance's arguments, one per position."""
    if kind is str:
        return word(position)
    if kind is int:
        return position + 1
    if kind is float:
        return position + 1.5
    return word(position).encode()


def typical(spec, position=0, depth=0):
    """A typical value of a spec, for a container that had none: text where the spec says nothing more."""
    if depth > 3:
        return NOTHING
    t = spec.get("t", "any") if isinstance(spec, dict) else "any"
    if t in ("any", "scalar", "str"):
        return word(position)
    if t in ("int", "float", "bytes"):
        return leaf({"int": int, "float": float, "bytes": bytes}[t], position)
    if t == "bool":
        return position % 2 == 0
    if t == "union":
        for option in spec.get("of") or []:
            if option.get("t") != "none":
                value = typical(option, position, depth + 1)
                if value is not NOTHING:
                    return value
        return NOTHING
    if t == "literal":
        values = [v for v in spec.get("values") or [] if v is not None]
        return values[position % len(values)] if values else NOTHING
    if t in ("list", "set", "frozenset") or (t == "tuple" and spec.get("variadic")):
        made = items(spec, {"list": list, "set": set, "frozenset": frozenset, "tuple": tuple}[t], 2, depth + 1)
        return NOTHING if made is NOTHING else {"list": list, "set": set, "frozenset": frozenset, "tuple": tuple}[t](made)
    if t == "tuple":
        made = [typical(part, position, depth + 1) for part in spec.get("of") or []]
        return NOTHING if any(v is NOTHING for v in made) else tuple(made)
    if t == "dict" and not spec.get("abc"):
        return typical_dict(spec, 2, depth + 1, position)
    return NOTHING


def items(spec, kind, size, depth=0):
    """`size` typical items for an empty container of type `kind` whose (member) spec is `spec`, or NOTHING."""
    if kind is tuple and spec and spec.get("t") == "tuple" and not spec.get("variadic"):
        return NOTHING   # (a tuple of a fixed length: an empty one has no items to give)
    made = [typical(element_spec(spec, i) if spec else None, i, depth) for i in range(size)]
    if any(v is NOTHING for v in made):
        return NOTHING
    if kind in (set, frozenset):
        try:
            if len(set(made)) != len(made):
                return NOTHING
        except TypeError:   # (unhashable items)
            return NOTHING
    if spec and spec.get("sorted"):
        try:
            made = sorted(made)
        except TypeError:
            return NOTHING
    return made


def known_keys(spec):
    """The keys of a dict the checker knows of (a TypedDict's, required ones first, or the keys the code reads)."""
    spec = spec or {}
    fields = spec.get("fields") or {}
    required = [k for k in spec.get("required") or [] if k in fields]
    return required, required + [k for k in (list(fields) if fields else list(spec.get("keys") or [])) if k not in required]


def typical_key(spec, position, taken=()):
    t = spec.get("t", "any") if isinstance(spec, dict) else "any"
    if t in ("any", "scalar", "str"):
        names = [k for k in KEYS if k not in taken] + [f"key{i}" for i in range(1, 9)]
        return [k for k in names if k not in taken][position]
    if t == "int":
        numbers = [n for n in range(1, 20) if n not in taken]
        return numbers[position]
    return NOTHING


def typical_dict(spec, size, depth=0, position=0):
    """A dict of `size` entries (all the required keys of a TypedDict, if more) with typical values: the keys the
    checker knows of where it knows some, else typical keys of the key type.  `position` starts the values further
    along, so that the dicts of one list differ."""
    spec = spec or {}
    fields = spec.get("fields") or {}
    required, known = known_keys(spec)
    if known:
        keys = known[:max(size, len(required))]
    else:
        keys = [typical_key(spec.get("k"), j) for j in range(size)]
        if any(k is NOTHING for k in keys):
            return NOTHING
    out = {}
    for j, key in enumerate(keys):
        value = typical(fields.get(key) if fields else spec.get("v"), position + j, depth + 1)
        if value is NOTHING:
            return NOTHING
        out[key] = value
    return out


def fill(value, spec, everything, position=0, size=2, depth=0):
    """`value` made typical: the parts that are not ordinary replaced (with everything: every str, int, float and
    bytes in it), each with a typical value of its own kind; equal values in one container stay equal, and
    distinct ones distinct.  An empty container gets `size` typical items of the kind its spec names.  A value
    of another kind, or a member of a Literal, stays as it is; NOTHING when no such value can be made."""
    if depth > 6 or value is OMIT or literal(spec, value):
        return value
    spec = member(spec, value)
    kind = type(value)
    if kind in (str, int, float, bytes):
        if unusual(value) or (not everything and ordinary(value)):   # (an edge value is the point of its note)
            return value
        return leaf(kind, position)
    if kind in CONTAINERS or isinstance(value, OneShot):
        old = list(value.items) if isinstance(value, OneShot) else list(value)
        build = OneShot if isinstance(value, OneShot) else kind
        if not old:
            made = items(spec, kind if kind in CONTAINERS else list, size, depth)
            return NOTHING if made is NOTHING else build(made)
        first, new = {}, []
        for i, item in enumerate(old):
            spot = first.setdefault(repr(item), len(first))
            changed = fill(item, element_spec(spec, i), everything, spot, depth=depth + 1)
            new.append(item if changed is NOTHING else changed)
        if kind in (set, frozenset):
            try:
                if len(set(new)) != len(old):
                    return NOTHING
            except TypeError:
                return NOTHING
        return build(new)
    if kind is dict:
        if not value:
            return typical_dict(spec, size, depth)
        fields = (spec or {}).get("fields") or {}
        _, known = known_keys(spec)
        out, taken = {}, set(value)
        for j, (key, item) in enumerate(value.items()):
            new_key = key   # (keys the checker knows of, and ordinary ones, stay: the code may read them)
            if key not in known and type(key) in (str, int) and not unusual(key) and not ordinary(key):
                new_key = typical_key({"t": "str" if type(key) is str else "int"}, 0, taken | set(out))
                taken.add(new_key)
            item_spec = fields.get(key) if fields else (spec or {}).get("v")
            changed = fill(item, item_spec, everything, j, depth=depth + 1)
            if new_key in out:
                return NOTHING
            out[new_key] = item if changed is NOTHING else changed
        return out
    if isinstance(value, Construct):
        params = (spec or {}).get("params") if (spec or {}).get("t") == "class" else None
        by_position = positional(params)
        by_name = {p.get("name"): p for p in params or []}
        args = []
        for i, item in enumerate(value.args):
            changed = fill(item, by_position[i].get("spec") if i < len(by_position) else None, everything, i, depth=depth + 1)
            args.append(item if changed is NOTHING else changed)
        kwargs = {}
        for j, (name, item) in enumerate(value.kwargs.items()):
            changed = fill(item, (by_name.get(name) or {}).get("spec"), everything, len(args) + j, depth=depth + 1)
            kwargs[name] = item if changed is NOTHING else changed
        return Construct(value.module, value.qualname, args, kwargs)
    if isinstance(value, types.SimpleNamespace):
        attrs = (spec or {}).get("attrs") or {}
        changed = {}
        for j, (name, item) in enumerate(vars(value).items()):
            made = fill(item, attrs.get(name), everything, j, depth=depth + 1)
            changed[name] = item if made is NOTHING else made
        return types.SimpleNamespace(**changed)
    return value


def derived(text):
    """For a short str of punctuation or spaces (',', ' ', '\\n'): the same characters next to a word, where the
    difference may need them (a comma-separated list with an empty item)."""
    if not text or len(text) > 3 or not text.isascii() or text.isalnum():
        return []
    return ["red" + text, text + " blue"]


def identity(value):
    return type(value).__name__, repr(value)


def substitutes(value, spec):
    """More ordinary values of the same kind for one argument, in the order they are tried (see the module's
    docstring): for a str the TEXT words (a file name first for a path-like parameter) and, for a short str of
    punctuation, the same characters next to a word; for an int, float or bytes the typical ones; for a
    container, a dict, an instance or an object built from usage, the value with its parts that are not ordinary
    made typical, then with every part made typical, and for an empty one also one and three items."""
    kind = type(value)
    if value is OMIT or literal(spec, value) or (kind in (str, int, float, bytes) and unusual(value)):
        return []
    if kind is str:
        found = list(TEXT)
        if any(m.get("pathlike") for m in members(spec)):
            found.remove("report.txt")
            found.insert(0, "report.txt")
        found += derived(value)
    elif kind is int:
        found = list(INTS)
    elif kind is float:
        found = list(FLOATS)
    elif kind is bytes:
        found = list(BYTES)
    elif kind in CONTAINERS or kind is dict or isinstance(value, (OneShot, Construct, types.SimpleNamespace)):
        found = [fill(value, spec, False), fill(value, spec, True)]
        empty = (kind in CONTAINERS or kind is dict) and not value or isinstance(value, OneShot) and not value.items
        if empty:
            found += [fill(value, spec, False, size=1), fill(value, spec, False, size=3)]
    else:
        return []
    out, seen = [], {identity(value)}
    for item in found:
        if item is NOTHING or type(item) is not kind:
            continue
        key = identity(item)
        if key not in seen:
            seen.add(key)
            out.append(item)
    return out
