"""Hypothesis strategies built from the parameter specs that infer.py writes.

Spec forms: {"t": "int"|"float"|"str"|"bytes"|"bool"|"none"|"any"|"callable"},
{"t": "list"|"set"|"frozenset", "of": spec}, {"t": "tuple", "of": [spec, ...]},
{"t": "tuple", "of": spec, "variadic": true}, {"t": "dict", "k": spec, "v": spec, "keys": [...]},
{"t": "dict", ..., "fields": {key: spec}, "required": [key, ...]} (a TypedDict: exactly its keys, each of its type),
{"t": "union", "of": [spec, ...]}, {"t": "literal", "values": [...]},
{"t": "obj", "attrs": {name: spec}}, {"t": "class", "module": m, "qualname": q, "params": [...]},
{"t": "enum", "module": m, "qualname": q}, {"t": "date"|"datetime"|"decimal"|"path"},
{"t": "scalar"} (text or a simple scalar first, any value in the edge phase: see scalars).

A str spec may also carry "regex": [[pattern, flags], ...] (strings each pattern matches in full are
offered next to the usual text, see pattern_strings) and "pathlike": true; a spec of unknown type may carry
"pathlike" too.  When the job offers the checker's fixture folder (seeds["paths"], see fixture.py), a
path-like spec is also offered the folder and the files in it as str, and a "path" spec as pathlib.Path.
"path" specs are concrete pathlib.Path values, as code hinted Path gets them in real use.
"""
import collections
import datetime
import decimal
import pathlib
import re
import string
import threading
import time
import types

from hypothesis import strategies as st

from .runtime import CallTimeout, Construct, EnumPick, OMIT, OneShot, Seeded, timeout

try:
    from re import _parser as _regex_parser   # Python 3.11 and later
except ImportError:   # pragma: no cover
    import sre_parse as _regex_parser

PRINTABLE = string.ascii_letters + string.digits + " _-.,:/@#"
SMALL_INT = st.integers(-3, 12)
INT64 = (-(2 ** 63), 2 ** 63 - 1)
# Ordinary text: any assigned, printable character (no control characters, lone
# surrogates or private-use code points; tab, newline and carriage return come in
# through TRICKY).  Edge-case text is generated only in the second search phase.
ORDINARY_CHARACTERS = st.characters(exclude_categories=("Cc", "Cs", "Co", "Cn"))
EDGE_TEXT = ["\x00", "a\x00b", "\ud800", "\udfff", "\u200b", "\ufeff", "\r\n", "\x1b[0m", "\x7f", "\u2028", "\U0010ffff"]
# Ordinary characters that string methods treat specially: digits that are not
# decimal (superscripts, fractions, CJK and Roman numerals), decimal digits of
# other scripts, Unicode spaces and line separators, letters whose case mapping
# changes length or meaning, ligatures and combining marks.
UNICODE_SPECIAL = ["\u00b2", "\u00b3", "\u00bd", "\u0663", "\u4e00", "\u216b", "\u00a0", "\u00df", "\u0130", "\ufb01", "\u03a3",
                   "\u03c2", "\u01c5", "e\u0301", "\u2028", "\u3000", "1\u00b2", "a\u00a0b", "\u00c5", "\u212b"]
UNICODE_MIX = list("\u00b2\u00b3\u00bd\u0663\u06f5\u4e00\u216b\u00a0\u2009\u3000\u2028\u00df\u0130\ufb01\u00e9\u03a3\u03c2\u01c5\u0301") + list("aA1 -")


def sizes(seeds):
    """Collection lengths next to the integers the code mentions (len(x) > 10 needs 9, 10 and 11 items)."""
    return sorted({n for v in seeds.get("ints", []) for n in (v - 1, v, v + 1) if isinstance(n, int) and 7 <= n <= 64})


def sized_lists(element, seeds, max_size=6):
    base = st.lists(element, max_size=max_size)
    lengths = sizes(seeds)
    if not lengths:
        return base
    return st.one_of(base, st.sampled_from(lengths).flatmap(lambda n: st.lists(element, min_size=n, max_size=n)))


def ints(seeds, edge=False):
    options = [st.integers(-1000, 1000), SMALL_INT, st.integers(*INT64)]
    values = sorted({v for s in seeds.get("ints", []) for v in (s - 1, s, s + 1) if isinstance(v, int) and abs(v) < 2 ** 63})
    if values:
        options.insert(0, st.sampled_from(values))
    if edge:   # edge cases first: this phase runs only after ordinary inputs found nothing
        squares = st.tuples(st.integers(2 ** 20, 2 ** 40), st.sampled_from([-1, 0, 1])).map(lambda t: t[0] * t[0] + t[1])
        options = [st.sampled_from([2 ** 63, -(2 ** 63) - 1, 2 ** 64, 10 ** 30]), squares, st.integers(), st.booleans()] + options
    return st.one_of(*options)


def floats(seeds, edge=False):
    """Ordinary floats are finite, normal and within 2**53 (where integers stop being exact);
    NaN, infinities, subnormals and huge magnitudes come in the edge phase."""
    options = [st.floats(-1e6, 1e6, allow_nan=False, allow_infinity=False, allow_subnormal=False),
               st.floats(-2.0, 2.0, allow_nan=False, allow_subnormal=False), st.integers(-10, 10).map(float),
               st.sampled_from([0.0, -0.0, 0.5, -0.5, 0.1, 1e-9]), st.integers(-1000, 1000),   # an int is a valid float argument
               st.floats(-2.0 ** 53, 2.0 ** 53, allow_nan=False, allow_infinity=False, allow_subnormal=False)]
    values = sorted({float(v) for v in seeds.get("floats", []) + seeds.get("ints", []) if isinstance(v, (int, float)) and abs(v) < 1e300})
    if values:
        options.insert(0, st.sampled_from(values))
    if edge:
        options = [st.sampled_from([float("nan"), float("inf"), float("-inf"), 5e-324, 1.7976931348623157e308]), st.floats()] + options
    return st.one_of(*options)


TRICKY = ["", " ", "  ", "\t", "\n", "a b", "A", "a", "0", "-1", "+1", " 1", "1 ", "1.5", "1e3", "1_000", "0x1f", "-0", "e\u0301",
          "\u00b2", "\u00bd", "\u0663", "\u4e00", "a\u00a0b", "\u00a01", "1\u2009000",
          "None", "true", "False", "null", "ß", "İ", "é", "Σ", "١٢", "a\nb", "a,b", "a;b", "a=b", "/", "a/b", ".", "..", "x.y",
          "http://a.b/c?d=1", "user@example.com", "2024-01-31", "12:30", "{}", "[]", "%s", "{0}", "\\", "'", '"', "a-b_c"]


def numeric_texts():
    return st.one_of(st.integers(-10 ** 6, 10 ** 6).map(str), st.floats(-1e4, 1e4, allow_nan=False).map(repr),
                     st.integers(10 ** 15, 10 ** 30).map(str),
                     st.tuples(st.sampled_from(["", " ", "+", "-", "  "]), st.integers(0, 999), st.sampled_from(["", " ", "\n", ".0"])).map(lambda p: f"{p[0]}{p[1]}{p[2]}"))


def texts(seeds, edge=False):
    options = [st.text(alphabet=PRINTABLE, max_size=12), st.sampled_from(TRICKY), numeric_texts(),
               st.text(alphabet=ORDINARY_CHARACTERS, max_size=6), st.text(alphabet=st.sampled_from(UNICODE_MIX), min_size=1, max_size=4),
               st.sampled_from(UNICODE_SPECIAL)]
    lengths = sizes(seeds)
    if lengths:
        options.append(st.sampled_from(lengths).flatmap(lambda n: st.text(alphabet=PRINTABLE, min_size=n, max_size=n)))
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


def scalars(seeds, edge=False):
    """The values of the keys a body reads from a dict whose hint gives its values no type (infer.added): text half
    the time, else None, a bool, an int or a float, the way such records usually hold them; in the edge phase any
    value at all (lists, dicts), which `dict` allows."""
    if edge:
        return anything(seeds, edge)
    return either(texts(seeds), st.one_of(st.none(), st.booleans(), SMALL_INT, ints(seeds), st.floats(-10, 10, allow_nan=False)))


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
FACTORIES = {"list": list, "int": int, "set": set, "dict": dict, "str": str, "float": float}


def build(spec, seeds, depth=0, edge=False):
    t = spec.get("t", "any")
    if depth > 4:
        return st.none()
    if t == "int":
        return ints(seeds, edge)
    if t == "float":
        return floats(seeds, edge)
    if t == "str":
        return extended(texts(seeds, edge), spec, seeds)
    if t == "bytes":
        return st.one_of(st.binary(max_size=12), texts(seeds, edge).map(lambda s: s.encode("utf-8", "surrogatepass")))
    if t == "bool":
        return st.booleans()
    if t == "none":
        return st.none()
    if t == "scalar":
        return scalars(seeds, edge)
    if t == "list":
        items = sized_lists(build(spec.get("of", {"t": "any"}), seeds, depth + 1, edge), seeds)
        if spec.get("of", {}).get("t") == "float":
            # the same numbers far from zero: where one-pass sums of squares lose everything to cancellation
            shifted = st.tuples(items, st.sampled_from([1e6, 1e9, 1e12])).map(
                lambda t: [x + t[1] if isinstance(x, float) else x for x in t[0]])
            items = st.one_of(items, shifted)
        if spec.get("sorted"):
            # the code bisects this list, which assumes it is sorted: ordinary inputs keep that promise,
            # edge inputs may break it (and a difference found that way is reported with a caveat)
            items = st.one_of(items.map(in_order), items) if edge else items.map(in_order)
        abc = spec.get("abc")
        if abc in ("Iterator", "Generator"):
            return items.map(OneShot)
        if abc == "Iterable":
            return st.one_of(items, items.map(tuple), items.map(OneShot))
        if abc in ("Sequence", "Collection", "Reversible"):
            return st.one_of(items, items.map(tuple))
        if abc in ("deque", "Deque"):
            return items.map(collections.deque)
        return items
    if t == "set":
        return st.sets(hashable(spec.get("of", {"t": "int"}), seeds, depth + 1, edge), max_size=6)
    if t == "frozenset":
        return st.frozensets(hashable(spec.get("of", {"t": "int"}), seeds, depth + 1, edge), max_size=6)
    if t == "tuple":
        if spec.get("variadic"):
            return sized_lists(build(spec.get("of", {"t": "any"}), seeds, depth + 1, edge), seeds, max_size=5).map(tuple)
        return st.tuples(*[build(s, seeds, depth + 1, edge) for s in spec.get("of", [])])
    if t == "dict" and spec.get("fields") is not None:   # a TypedDict (infer.typeddict_fields)
        fields, required = spec["fields"], set(spec.get("required") or ())
        values = {name: build(field, seeds, depth + 1, edge) for name, field in fields.items()}
        typed = st.fixed_dictionaries({name: v for name, v in values.items() if name in required},
                                      optional={name: v for name, v in values.items() if name not in required})
        return typed.map(lambda d: {name: d[name] for name in fields if name in d})   # in the declared order
    if t == "dict":
        keys = spec.get("keys") or []
        key = hashable(spec.get("k", {"t": "str"}), seeds, depth + 1, edge)
        value = build(spec.get("v", {"t": "any"}), seeds, depth + 1, edge)
        abc = spec.get("abc")
        if abc == "Counter":
            return st.dictionaries(key, st.integers(0, 5), max_size=5).map(collections.Counter)
        if keys:
            fixed = st.fixed_dictionaries({}, optional={k: value for k in keys})
            plain = st.one_of(fixed, st.tuples(fixed, st.dictionaries(key, value, max_size=3)).map(lambda p: {**p[1], **p[0]}))
        else:
            plain = st.dictionaries(key, value, max_size=5)
        if abc == "OrderedDict":
            return plain.map(collections.OrderedDict)
        if abc in ("defaultdict", "DefaultDict"):
            factory = FACTORIES.get(spec.get("v", {}).get("t"))
            return plain.map(lambda d: collections.defaultdict(factory, d))
        return plain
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
        generated = texts(seeds, edge).map(lambda s: pathlib.Path(s or "x"))
        offered = fixture_strategy(seeds)
        return either(generated, offered.map(pathlib.Path)) if offered is not None else generated
    if t == "rng":
        return st.integers(0, 2 ** 32 - 1).map(Seeded)
    if spec.get("pathlike") and fixture_strategy(seeds) is not None:
        return either(anything(seeds, edge), fixture_strategy(seeds))
    return anything(seeds, edge)


def either(usual, extra):
    """`usual` or `extra`, each half the time, shrinking towards `usual`.  (st.one_of would spread the chance
    evenly over the branches inside both, and `usual` here has many.)"""
    return st.booleans().flatmap(lambda pick: extra if pick else usual)


def fixture_strategy(seeds):
    """The fixture folder (half the time) or any path in it, as str, when the job offers them (seeds "paths",
    the folder first; see fixture.py); else None."""
    paths = [p for p in seeds.get("paths") or [] if isinstance(p, str)]
    if not paths:
        return None
    return st.one_of(st.just(paths[0]), st.sampled_from(paths))


PROBED = {}
PROBE_SECONDS = 0.5        # the try of one pattern (see pattern_strings)
SPEC_PROBE_SECONDS = 1.0   # the tries of all the patterns of one parameter (see extended)
CHECK_PROBE_SECONDS = 3.0  # the tries of all the patterns in one check (PROBE_SPENT, which child.Search resets)
WARM_SECONDS = 3.0         # Hypothesis's preparation for patterns, once per process (see warm_up)
PROBE_SPENT = [0.0]
WARMED = [None]            # whether warm_up finished in this process (None: not tried yet)
MAX_REPEAT = 100           # a pattern that must repeat a part more times than this is not used (see too_long)
MAX_WIDTH = 256            # nor one whose shortest match is longer than this
MAX_CLASS_WIDTH = 0x10000  # nor one whose character classes name more characters than this in all (see too_wide)
REPEATS = ("MAX_REPEAT", "MIN_REPEAT", "POSSESSIVE_REPEAT")   # the parser's names for a repeated part
RANGES = ("RANGE", "RANGE_UNI_IGNORE")


def _parts(parsed):
    """Every (opcode, argument) pair in a parsed pattern, nested ones included (and a few other pairs, such as a
    range's (low, high), which match no opcode name)."""
    stack = [parsed]
    while stack:
        item = stack.pop()
        if isinstance(item, (list, tuple)) or hasattr(item, "data"):
            for part in (item.data if hasattr(item, "data") else item):
                if isinstance(part, tuple) and len(part) == 2:
                    yield part
                if isinstance(part, (list, tuple)) or hasattr(part, "data"):
                    stack.append(part)


def too_long(pattern, flags):
    """Whether every string a pattern matches is long by force: a part it must repeat more than MAX_REPEAT times,
    or no match shorter than MAX_WIDTH characters (\\d{300}).  Making such strings, and shrinking an input that
    holds one, takes seconds each, which the search's time cannot spare."""
    try:
        parsed = _regex_parser.parse(pattern, flags)
        if parsed.getwidth()[0] > MAX_WIDTH:
            return True
    except Exception:
        return False   # (compiling it fails as well, in pattern_strings)
    return any(str(op) in REPEATS and isinstance(arg, tuple) and arg[0] > MAX_REPEAT for op, arg in _parts(parsed))


def too_wide(pattern, flags):
    """Whether a pattern's character classes name more than MAX_CLASS_WIDTH characters in all, counting each range
    ([\\U00010000-\\U0010ffff], the usual test for a character outside the Basic Multilingual Plane, names over
    a million): Hypothesis goes through every one of them to build the strings, some four seconds a million
    (ranges of the Basic Multilingual Plane, 65,536 characters at most, take a fifth of a second).  Classes
    without such ranges (\\w, ., [^/]) cost nothing of the kind."""
    try:
        parsed = _regex_parser.parse(pattern, flags)
    except Exception:
        return False   # (compiling it fails as well, in pattern_strings)
    named = 0
    for op, arg in _parts(parsed):
        if str(op) in RANGES and isinstance(arg, tuple) and len(arg) == 2:
            named += arg[1] - arg[0] + 1
            if named > MAX_CLASS_WIDTH:
                return True
    return False


def warm_up(seconds=WARM_SECONDS):
    """Prepare Hypothesis's regular expression support once per process, within `seconds`: the first pattern it
    builds strings for makes it work out which characters it can encode, a second or more where it cannot keep
    the answer on disk (the sandbox, whose user has no home folder), and every later pattern reuses it.  It is
    not one pattern's cost, so it has a limit of its own; like the tries, it runs while the search builds its
    inputs, on the check's time.  If it does not finish in time, no pattern is tried in this process.  Whether it
    finished: WARMED."""
    if WARMED[0] is None:
        WARMED[0] = False
        try:
            build = lambda: st.from_regex(re.compile("[a-z]"), fullmatch=True).validate()
            if threading.current_thread() is threading.main_thread():
                with timeout(seconds):
                    build()
            else:
                build()
            WARMED[0] = True
        except (Exception, CallTimeout):
            pass
    return bool(WARMED[0])


def pattern_strings(pattern, flags, seconds=PROBE_SECONDS):
    """Strings the pattern matches in full, or None when Python cannot compile it, Hypothesis refuses it, its
    strings are long by force (too_long), its character classes are very wide (too_wide), or a short
    deterministic try does not find a string it can generate within `seconds` (a pattern no string matches in
    full, such as a look-behind at its start).  All of the try is within those seconds: reading the pattern,
    compiling it, Hypothesis building and checking the strategy, generating; and every try counts against the
    check's CHECK_PROBE_SECONDS, once they are spent no further pattern is tried.  Results are kept per pattern."""
    key = (pattern, flags)
    if key not in PROBED:
        PROBED[key] = None
        seconds = min(seconds, CHECK_PROBE_SECONDS - PROBE_SPENT[0])
        if seconds <= 0 or not warm_up():
            return None
        from hypothesis import HealthCheck, Phase, Verbosity, find, settings
        began = time.monotonic()

        def try_once():
            if too_long(pattern, flags) or too_wide(pattern, flags):
                return None
            strategy = st.from_regex(re.compile(pattern, flags), fullmatch=True)
            strategy.validate()
            # Generating only: one string found is enough, and shrinking it (to no use) takes the time.
            find(strategy, lambda text: True, settings=settings(
                max_examples=25, database=None, derandomize=True, deadline=None, phases=[Phase.generate],
                suppress_health_check=list(HealthCheck), verbosity=Verbosity.quiet))
            return line_ends(strategy, pattern, flags)
        try:
            if threading.current_thread() is threading.main_thread():
                with timeout(seconds):   # (the time limit needs the main thread's signals)
                    PROBED[key] = try_once()
            else:
                PROBED[key] = try_once()
        except (Exception, CallTimeout):
            PROBED[key] = None
        finally:
            PROBE_SPENT[0] += time.monotonic() - began
    return PROBED[key]


def line_ends(strategy, pattern, flags):
    r"""The strings a pattern matches in full, and, where a line end changes what it matches, those strings at a line
    end too.  `$` matches before a newline that ends the string as well as at its end (re.match(r"\d$", "1\n")
    matches, re.fullmatch(r"\d", "1\n") and re.search(r"\d\Z", "1\n") do not), so for a pattern with `$` the
    match with a newline appended is drawn too; with re.MULTILINE, `^` and `$` match at every line, so for such a
    pattern the match is drawn as the last line of a short text too ("x\n1": re.search(r"^\d+$", ..., re.M)
    finds it, the same search without re.M does not)."""
    options = [strategy]
    if "$" in pattern:
        options.append(strategy.map(lambda text: text + "\n"))
    multiline = flags & re.MULTILINE or re.match(r"\(\?[aiLmsux]*m", pattern)
    if multiline and ("^" in pattern or "$" in pattern):
        options.append(st.tuples(st.text(max_size=3), strategy).map(lambda pair: pair[0] + "\n" + pair[1]))
    return st.one_of(*options) if len(options) > 1 else strategy


def extended(strategy, spec, seeds):
    """A str strategy with the further options its spec asks for: strings its patterns match in full ("regex")
    and the fixture's paths ("pathlike").  Those come half the time, the usual text the other half, and
    shrinking prefers the usual text; a spec that asks for nothing gets `strategy` itself.  Its patterns are
    tried for SPEC_PROBE_SECONDS at most, together (Hypothesis's preparation for them, once per process, aside:
    see warm_up)."""
    options = []
    spent = 0.0
    if spec.get("regex") and PROBE_SPENT[0] < CHECK_PROBE_SECONDS:
        warm_up()
    for pattern, flags in spec.get("regex") or []:
        if spent >= SPEC_PROBE_SECONDS:
            break
        began = time.monotonic()
        matching = pattern_strings(pattern, flags, min(PROBE_SECONDS, SPEC_PROBE_SECONDS - spent))
        spent += time.monotonic() - began
        if matching is not None:
            options.append(matching)
    if spec.get("pathlike") and fixture_strategy(seeds) is not None:
        options.append(fixture_strategy(seeds))
    return either(strategy, st.one_of(*options)) if options else strategy


def in_order(items):
    """The list sorted, or as drawn when its items do not compare."""
    try:
        return sorted(items)
    except Exception:
        return items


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
    args = st.tuples(*positional).map(list)
    if len(positional) >= 2:
        root = next((p for p in seeds.get("paths") or [] if isinstance(p, str)), None)
        args = args.flatmap(lambda values: correlated(values, root))
    return args, st.fixed_dictionaries(keywords)


TRANSFORMS = {
    str: [str.upper, str.lower, str.casefold, str.swapcase, lambda s: s + " ", lambda s: " " + s, str.strip, lambda s: s[:-1],
          lambda s: s],
    int: [lambda n: n, lambda n: n + 1, lambda n: n - 1, lambda n: -n],
    float: [lambda x: x, lambda x: -x, lambda x: x + 1.0],
}


def correlated(values, root=None):
    """The arguments as drawn (half the time), or with a later argument derived from an earlier one of
    the same type: equal, one apart, upper- or lower-cased, padded.  Comparisons between parameters
    (lo < hi against lo <= hi, a.lower() == b.lower() against a.casefold() == b.casefold())
    only differ on such pairs, which independent draws almost never produce; arithmetic between them
    (a // b against int(a / b)) differs on pairs no transform gives, so the draws stay half of all.
    A string that names the fixture folder (its root `root`, see fixture.py) is only ever copied as it is: a
    repro script run elsewhere moves the fixture's paths by plain text replacement, which an upper-cased or
    cut copy would escape."""
    variants = [values]
    for i, first in enumerate(values):
        for j in range(i + 1, len(values)):
            if type(first) is type(values[j]) and type(first) in TRANSFORMS:
                if root and type(first) is str and root in first:
                    variant = list(values)
                    variant[j] = first
                    variants.append(variant)
                    continue
                for transform in TRANSFORMS[type(first)]:
                    try:
                        variant = list(values)
                        variant[j] = transform(first)
                        variants.append(variant)
                    except Exception:
                        pass
    return st.one_of(st.just(values), st.sampled_from(variants[1:])) if len(variants) > 1 else st.just(values)


def input_strategy(params, self_spec, seeds, edge=False):
    args, kwargs = signature_strategies(params, seeds, edge=edge)
    self_strategy = build(self_spec, seeds, edge=edge) if self_spec else st.none()
    return st.fixed_dictionaries({"args": args, "kwargs": kwargs, "self": self_strategy})
