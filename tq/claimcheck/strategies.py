"""Hypothesis strategies built from the parameter specs that infer.py writes.

Spec forms: {"t": "int"|"float"|"str"|"bytes"|"bool"|"none"|"any"|"callable"},
{"t": "list"|"set"|"frozenset", "of": spec}, {"t": "tuple", "of": [spec, ...]},
{"t": "tuple", "of": spec, "variadic": true}, {"t": "dict", "k": spec, "v": spec, "keys": [...]},
{"t": "union", "of": [spec, ...]}, {"t": "literal", "values": [...]},
{"t": "obj", "attrs": {name: spec}}, {"t": "class", "module": m, "qualname": q, "params": [...]},
{"t": "enum", "module": m, "qualname": q}, {"t": "date"|"datetime"|"decimal"|"path"}.
"""
import datetime
import decimal
import pathlib
import string
import types

from hypothesis import strategies as st

from .runtime import Construct, EnumPick, OMIT

PRINTABLE = string.ascii_letters + string.digits + " _-.,:/@#"
SMALL_INT = st.integers(-3, 12)
INT64 = (-(2 ** 63), 2 ** 63 - 1)
# Ordinary text: any assigned, printable character (no control characters, lone
# surrogates or private-use code points; tab, newline and carriage return come in
# through TRICKY).  Edge-case text is generated only in the second search phase.
ORDINARY_CHARACTERS = st.characters(exclude_categories=("Cc", "Cs", "Co", "Cn"))
EDGE_TEXT = ["\x00", "a\x00b", "\ud800", "\udfff", "\u200b", "\ufeff", "\r\n", "\x1b[0m", "\x7f", "\u2028", "\U0010ffff"]


def ints(seeds, edge=False):
    options = [st.integers(-1000, 1000), SMALL_INT, st.integers(*INT64)]
    values = sorted({v for s in seeds.get("ints", []) for v in (s - 1, s, s + 1) if isinstance(v, int) and abs(v) < 2 ** 63})
    if values:
        options.insert(0, st.sampled_from(values))
    if edge:   # edge cases first: this phase runs only after ordinary inputs found nothing
        options = [st.sampled_from([2 ** 63, -(2 ** 63) - 1, 2 ** 64, 10 ** 30]), st.integers()] + options
    return st.one_of(*options)


def floats(seeds, edge=False):
    options = [st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False), st.floats(-2.0, 2.0, allow_nan=False),
               st.integers(-10, 10).map(float)]
    values = sorted({float(v) for v in seeds.get("floats", []) + seeds.get("ints", []) if isinstance(v, (int, float)) and abs(v) < 1e300})
    if values:
        options.insert(0, st.sampled_from(values))
    if edge:
        options = [st.sampled_from([float("nan"), float("inf"), float("-inf"), 5e-324, 1.7976931348623157e308]), st.floats()] + options
    return st.one_of(*options)


TRICKY = ["", " ", "  ", "\t", "\n", "a b", "A", "a", "0", "-1", "+1", " 1", "1 ", "1.5", "1e3", "1_000", "0x1f", "-0",
          "None", "true", "False", "null", "ß", "İ", "é", "Σ", "١٢", "a\nb", "a,b", "a;b", "a=b", "/", "a/b", ".", "..", "x.y",
          "http://a.b/c?d=1", "user@example.com", "2024-01-31", "12:30", "{}", "[]", "%s", "{0}", "\\", "'", '"', "a-b_c"]


def numeric_texts():
    return st.one_of(st.integers(-10 ** 6, 10 ** 6).map(str), st.floats(-1e4, 1e4, allow_nan=False).map(repr),
                     st.tuples(st.sampled_from(["", " ", "+", "-", "  "]), st.integers(0, 999), st.sampled_from(["", " ", "\n", ".0"])).map(lambda p: f"{p[0]}{p[1]}{p[2]}"))


def texts(seeds, edge=False):
    options = [st.text(alphabet=PRINTABLE, max_size=12), st.sampled_from(TRICKY), numeric_texts(),
               st.text(alphabet=ORDINARY_CHARACTERS, max_size=6)]
    if edge:
        options = [st.sampled_from(EDGE_TEXT), st.text(max_size=8),
                   st.text(alphabet=st.characters(min_codepoint=0, max_codepoint=0x1F), min_size=1, max_size=3)] + options
    values = sorted({s for s in seeds.get("strs", []) if isinstance(s, str) and len(s) <= 200})
    if values:
        literal = st.sampled_from(values)
        options.insert(0, literal)
        options.insert(1, st.tuples(st.text(alphabet=PRINTABLE, max_size=4), literal, st.text(alphabet=PRINTABLE, max_size=4)).map("".join))
    return st.one_of(*options)


def anything(seeds, edge=False):
    options = [st.none(), st.booleans(), SMALL_INT, texts(seeds, edge), st.lists(SMALL_INT, max_size=4),
               st.dictionaries(st.text(alphabet=PRINTABLE, max_size=3), SMALL_INT, max_size=3),
               st.floats(-10, 10, allow_nan=False)]
    if edge:
        options.insert(0, floats(seeds, edge))
    return st.one_of(*options)


def hashable_anything(seeds, edge=False):
    return st.one_of(st.none(), st.booleans(), SMALL_INT, texts(seeds, edge), st.floats(-10, 10, allow_nan=False),
                     st.tuples(SMALL_INT, SMALL_INT))


def is_hashable(value):
    try:
        hash(value)
        return True
    except Exception:
        return False


def hashable(spec, seeds, depth, edge):
    """A strategy for dictionary keys and set elements: values of the spec that can be hashed."""
    t = spec.get("t", "any")
    if t == "list":
        return build(spec, seeds, depth, edge).map(tuple).filter(is_hashable)
    if t == "set":
        return build(spec, seeds, depth, edge).map(frozenset).filter(is_hashable)
    if t in ("any", "dict", "obj"):
        return hashable_anything(seeds, edge)
    return build(spec, seeds, depth, edge).filter(is_hashable)


CALLABLES = [len, str, abs, bool, repr, (lambda *a, **k: None), (lambda x: x)]


def build(spec, seeds, depth=0, edge=False):
    t = spec.get("t", "any")
    if depth > 4:
        return st.none()
    if t == "int":
        return ints(seeds, edge)
    if t == "float":
        return floats(seeds, edge)
    if t == "str":
        return texts(seeds, edge)
    if t == "bytes":
        return st.one_of(st.binary(max_size=12), texts(seeds, edge).map(lambda s: s.encode("utf-8", "surrogatepass")))
    if t == "bool":
        return st.booleans()
    if t == "none":
        return st.none()
    if t == "list":
        return st.lists(build(spec.get("of", {"t": "any"}), seeds, depth + 1, edge), max_size=6)
    if t == "set":
        return st.sets(hashable(spec.get("of", {"t": "int"}), seeds, depth + 1, edge), max_size=6)
    if t == "frozenset":
        return st.frozensets(hashable(spec.get("of", {"t": "int"}), seeds, depth + 1, edge), max_size=6)
    if t == "tuple":
        if spec.get("variadic"):
            return st.lists(build(spec.get("of", {"t": "any"}), seeds, depth + 1, edge), max_size=5).map(tuple)
        return st.tuples(*[build(s, seeds, depth + 1, edge) for s in spec.get("of", [])])
    if t == "dict":
        keys = spec.get("keys") or []
        key = hashable(spec.get("k", {"t": "str"}), seeds, depth + 1, edge)
        value = build(spec.get("v", {"t": "any"}), seeds, depth + 1, edge)
        if keys:
            fixed = st.fixed_dictionaries({}, optional={k: value for k in keys})
            return st.one_of(fixed, st.tuples(fixed, st.dictionaries(key, value, max_size=3)).map(lambda p: {**p[1], **p[0]}))
        return st.dictionaries(key, value, max_size=5)
    if t == "union":
        return st.one_of(*[build(s, seeds, depth + 1, edge) for s in spec.get("of", [])] or [st.none()])
    if t == "literal":
        return st.sampled_from(spec["values"]) if spec.get("values") else st.none()
    if t == "obj":
        attrs = spec.get("attrs", {})
        return st.fixed_dictionaries({k: build(v, seeds, depth + 1, edge) for k, v in attrs.items()}).map(lambda d: types.SimpleNamespace(**d))
    if t == "class":
        args, kwargs = signature_strategies(spec.get("params", []), seeds, depth + 1, edge)
        return st.builds(Construct, st.just(spec["module"]), st.just(spec["qualname"]), args, kwargs)
    if t == "enum":
        return st.builds(EnumPick, st.just(spec["module"]), st.just(spec["qualname"]), st.integers(0, 63))
    if t == "callable":
        return st.sampled_from(CALLABLES)
    if t == "date":
        return st.dates(min_value=datetime.date(1970, 1, 1), max_value=datetime.date(2100, 1, 1))
    if t == "datetime":
        return st.datetimes(min_value=datetime.datetime(1970, 1, 1), max_value=datetime.datetime(2100, 1, 1))
    if t == "decimal":
        ordinary = st.decimals(min_value=-10 ** 6, max_value=10 ** 6, allow_nan=False, allow_infinity=False, places=4)
        return st.one_of(ordinary, st.decimals()) if edge else ordinary
    if t == "path":
        return texts(seeds, edge).map(lambda s: pathlib.PurePosixPath(s or "x"))
    return anything(seeds, edge)


def signature_strategies(params, seeds, depth=0, edge=False):
    """(args strategy, kwargs strategy) for a parameter list.

    Required positional parameters are passed by position; parameters with
    defaults and keyword-only parameters are passed by name or left out.
    """
    positional = []
    keywords = {}
    for p in params:
        kind = p.get("kind", "pos_or_kw")
        value = build(p.get("spec", {"t": "any"}), seeds, depth, edge)
        if kind == "var_pos":
            continue
        if kind == "var_kw":
            continue
        if kind == "pos" or (kind == "pos_or_kw" and not p.get("default")):
            positional.append(value)
        else:
            keywords[p["name"]] = st.one_of(st.just(OMIT), value) if p.get("default") else value
    return st.tuples(*positional).map(list), st.fixed_dictionaries(keywords)


def input_strategy(params, self_spec, seeds, edge=False):
    args, kwargs = signature_strategies(params, seeds, edge=edge)
    self_strategy = build(self_spec, seeds, edge=edge) if self_spec else st.none()
    return st.fixed_dictionaries({"args": args, "kwargs": kwargs, "self": self_strategy})
