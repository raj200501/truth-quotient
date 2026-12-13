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


def ints(seeds):
    options = [st.integers(-1000, 1000), SMALL_INT, st.integers()]
    values = sorted({v for s in seeds.get("ints", []) for v in (s - 1, s, s + 1) if isinstance(v, int) and abs(v) < 2 ** 63})
    if values:
        options.insert(0, st.sampled_from(values))
    return st.one_of(*options)


def floats(seeds):
    options = [st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False), st.floats(-2.0, 2.0, allow_nan=False),
               st.integers(-10, 10).map(float)]
    values = sorted({float(v) for v in seeds.get("floats", []) + seeds.get("ints", []) if isinstance(v, (int, float)) and abs(v) < 1e300})
    if values:
        options.insert(0, st.sampled_from(values))
    return st.one_of(*options)


TRICKY = ["", " ", "  ", "\t", "\n", "a b", "A", "a", "0", "-1", "+1", " 1", "1 ", "1.5", "1e3", "1_000", "0x1f", "-0",
          "None", "true", "False", "null", "ß", "İ", "é", "Σ", "١٢", "a\nb", "a,b", "a;b", "a=b", "/", "a/b", ".", "..", "x.y",
          "http://a.b/c?d=1", "user@example.com", "2024-01-31", "12:30", "{}", "[]", "%s", "{0}", "\\", "'", '"', "a-b_c"]


def numeric_texts():
    return st.one_of(st.integers(-10 ** 6, 10 ** 6).map(str), st.floats(-1e4, 1e4, allow_nan=False).map(repr),
                     st.tuples(st.sampled_from(["", " ", "+", "-", "  "]), st.integers(0, 999), st.sampled_from(["", " ", "\n", ".0"])).map(lambda p: f"{p[0]}{p[1]}{p[2]}"))


def texts(seeds):
    options = [st.text(alphabet=PRINTABLE, max_size=12), st.sampled_from(TRICKY), numeric_texts(), st.text(max_size=6)]
    values = sorted({s for s in seeds.get("strs", []) if isinstance(s, str) and len(s) <= 200})
    if values:
        literal = st.sampled_from(values)
        options.insert(0, literal)
        options.insert(1, st.tuples(st.text(alphabet=PRINTABLE, max_size=4), literal, st.text(alphabet=PRINTABLE, max_size=4)).map("".join))
    return st.one_of(*options)


def anything(seeds):
    return st.one_of(st.none(), st.booleans(), SMALL_INT, texts(seeds), st.lists(SMALL_INT, max_size=4),
                     st.dictionaries(st.text(alphabet=PRINTABLE, max_size=3), SMALL_INT, max_size=3),
                     st.floats(-10, 10, allow_nan=False))


CALLABLES = [len, str, abs, bool, repr, (lambda *a, **k: None), (lambda x: x)]


def build(spec, seeds, depth=0):
    t = spec.get("t", "any")
    if depth > 4:
        return st.none()
    if t == "int":
        return ints(seeds)
    if t == "float":
        return floats(seeds)
    if t == "str":
        return texts(seeds)
    if t == "bytes":
        return st.one_of(st.binary(max_size=12), texts(seeds).map(lambda s: s.encode("utf-8")))
    if t == "bool":
        return st.booleans()
    if t == "none":
        return st.none()
    if t == "list":
        return st.lists(build(spec.get("of", {"t": "any"}), seeds, depth + 1), max_size=6)
    if t == "set":
        return st.sets(build(spec.get("of", {"t": "int"}), seeds, depth + 1), max_size=6)
    if t == "frozenset":
        return st.frozensets(build(spec.get("of", {"t": "int"}), seeds, depth + 1), max_size=6)
    if t == "tuple":
        if spec.get("variadic"):
            return st.lists(build(spec.get("of", {"t": "any"}), seeds, depth + 1), max_size=5).map(tuple)
        return st.tuples(*[build(s, seeds, depth + 1) for s in spec.get("of", [])])
    if t == "dict":
        keys = spec.get("keys") or []
        key = build(spec.get("k", {"t": "str"}), seeds, depth + 1)
        value = build(spec.get("v", {"t": "any"}), seeds, depth + 1)
        if keys:
            fixed = st.fixed_dictionaries({}, optional={k: value for k in keys})
            return st.one_of(fixed, st.tuples(fixed, st.dictionaries(key, value, max_size=3)).map(lambda p: {**p[1], **p[0]}))
        return st.dictionaries(key, value, max_size=5)
    if t == "union":
        return st.one_of(*[build(s, seeds, depth + 1) for s in spec.get("of", [])] or [st.none()])
    if t == "literal":
        return st.sampled_from(spec["values"]) if spec.get("values") else st.none()
    if t == "obj":
        attrs = spec.get("attrs", {})
        return st.fixed_dictionaries({k: build(v, seeds, depth + 1) for k, v in attrs.items()}).map(lambda d: types.SimpleNamespace(**d))
    if t == "class":
        args, kwargs = signature_strategies(spec.get("params", []), seeds, depth + 1)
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
        return st.decimals(min_value=-10 ** 6, max_value=10 ** 6, allow_nan=False, allow_infinity=False, places=4)
    if t == "path":
        return texts(seeds).map(lambda s: pathlib.PurePosixPath(s or "x"))
    return anything(seeds)


def signature_strategies(params, seeds, depth=0):
    """(args strategy, kwargs strategy) for a parameter list.

    Required positional parameters are passed by position; parameters with
    defaults and keyword-only parameters are passed by name or left out.
    """
    positional = []
    keywords = {}
    for p in params:
        kind = p.get("kind", "pos_or_kw")
        value = build(p.get("spec", {"t": "any"}), seeds, depth)
        if kind == "var_pos":
            continue
        if kind == "var_kw":
            continue
        if kind == "pos" or (kind == "pos_or_kw" and not p.get("default")):
            positional.append(value)
        else:
            keywords[p["name"]] = st.one_of(st.just(OMIT), value) if p.get("default") else value
    return st.tuples(*positional).map(list), st.fixed_dictionaries(keywords)


def input_strategy(params, self_spec, seeds):
    args, kwargs = signature_strategies(params, seeds)
    self_strategy = build(self_spec, seeds) if self_spec else st.none()
    return st.fixed_dictionaries({"args": args, "kwargs": kwargs, "self": self_strategy})
