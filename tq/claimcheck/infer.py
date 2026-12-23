"""Parameter specs for input generation, from type hints, defaults, usage and names.

The order of evidence: a type hint, then the default value, then how the body
uses the parameter (methods called on it, indexing, arithmetic, isinstance
checks), then the parameter's name.  Each spec says where it came from, so the
report can tell hint-typed inputs from guessed ones.

Usage also adds to a declared type, without replacing it:

* keys: a parameter hinted as a plain dict or Mapping (str or unknown keys, no
  keys of its own) is also given the keys the body reads (x["k"], x.get("k"),
  "k" in x), as optional keys (strategies.build), as unhinted dicts are;
* patterns: a str parameter that the body matches against a literal regular
  expression (re.match, re.fullmatch, re.search, or the match, fullmatch and
  search methods of re.compile(...), the pattern written in the call or held
  by a module- or function-level name; the parameter itself, or its strip(),
  lower() and similar) is also offered strings the pattern matches in full;
* paths: a str parameter (or one of unknown type) with a path-like name
  (PATH_NAMES), or a str alongside a Path in a union, is also offered the
  checker's fixture folder of sample files and the files in it (see fixture.py);
  a Path hint always is.

A parameter passed unchanged to a function of the same module (or to a method
of the same class through self or cls) also takes that function's usage of the
matching parameter: the attributes and keys it reads, the methods it calls, and
the patterns it matches it against (see Usage.merge); one level, never further
(see collect_usage).
"""
import ast
import copy
import re

STR_METHODS = {"lower", "upper", "strip", "lstrip", "rstrip", "split", "rsplit", "splitlines", "startswith", "endswith",
               "replace", "format", "encode", "isdigit", "isalpha", "isalnum", "isspace", "islower", "isupper", "title",
               "capitalize", "casefold", "partition", "rpartition", "zfill", "ljust", "rjust", "center", "expandtabs",
               "removeprefix", "removesuffix", "isidentifier", "isnumeric", "isdecimal", "swapcase", "translate", "rfind"}
LIST_METHODS = {"append", "extend", "insert", "sort", "reverse"}
DICT_METHODS = {"items", "keys", "values", "get", "setdefault", "update", "popitem"}
SET_METHODS = {"add", "discard", "union", "intersection", "difference", "issubset", "issuperset", "symmetric_difference"}
ITERATING = {"sorted", "sum", "enumerate", "zip", "list", "set", "tuple", "any", "all", "max", "min", "reversed", "frozenset", "map", "filter"}
SIMPLE = {"int": "int", "float": "float", "str": "str", "bytes": "bytes", "bool": "bool", "None": "none", "NoneType": "none",
          "object": "any", "Any": "any", "bytearray": "bytes", "complex": "float", "Decimal": "decimal", "date": "date",
          "datetime": "datetime", "Path": "path", "PurePath": "path", "PosixPath": "path", "PathLike": "path",
          "Text": "str", "AnyStr": "str", "Number": "float", "SupportsInt": "int", "SupportsFloat": "float",
          "Random": "rng"}
LISTS = {"list", "List", "Sequence", "MutableSequence", "Iterable", "Collection", "Iterator", "Generator", "Reversible", "Deque", "deque"}
# Declared types that let callers pass more than a list (the strategies then pass tuples and iterators too).
ABSTRACT = {"Iterable", "Iterator", "Generator", "Sequence", "Collection", "Reversible", "deque", "Deque"}
SPECIFIC = {"Counter", "OrderedDict", "defaultdict", "DefaultDict"}   # mapping types whose behaviour differs from dict
DICTS = {"dict", "Dict", "Mapping", "MutableMapping", "DefaultDict", "defaultdict", "OrderedDict", "Counter", "ChainMap"}
SETS = {"set", "Set", "MutableSet", "AbstractSet", "KeysView"}
WRAPPERS = {"Annotated", "Final", "ClassVar", "Required", "NotRequired", "ReadOnly"}
INT_NAMES = re.compile(r"^(n|k|i|j|m|count|num|number|size|limit|index|idx|offset|depth|level|length|width|height|start|stop|end|step|"
                       r"retries|attempts|times|port|year|month|day|hour|minute|second|seconds|timeout|max_\w+|min_\w+|\w+_count|n_\w+|num_\w+|\w+_size|\w+_index|\w+_id|id)$")
STR_NAMES = re.compile(r"^(s|name|text|string|path|prefix|suffix|key|msg|message|url|uri|title|label|fmt|pattern|sep|line|word|query|"
                       r"value_str|filename|file_name|dirname|host|email|token|code|lang|locale|char|ch|content|body|header|tag|slug|"
                       r"\w+_name|\w+_str|\w+_text|\w+_path|\w+_url|\w+_key|\w+_type|\w+_prefix|\w+_suffix)$")
LIST_NAMES = re.compile(r"^(items|values|lst|xs|ys|elements|rows|records|entries|lines|words|names|keys|args|parts|tokens|nums|numbers|"
                        r"\w+s_list|\w+_list|\w+_items|\w+_ids)$")
DICT_NAMES = re.compile(r"^(data|config|cfg|mapping|params|options|opts|kwargs|d|dct|headers|context|ctx|settings|meta|metadata|"
                        r"payload|attrs|\w+_dict|\w+_map|\w+_mapping|\w+_config)$")
BOOL_NAMES = re.compile(r"^(flag|verbose|debug|force|strict|recursive|reverse|quiet|dry_run|is_\w+|has_\w+|use_\w+|enable\w*|allow_\w+|"
                        r"should_\w+|include_\w+|skip_\w+|with_\w+)$")
FLOAT_NAMES = re.compile(r"^(ratio|rate|prob|probability|alpha|beta|gamma|weight|threshold|scale|factor|temperature|temp|lr|eps|"
                         r"epsilon|tolerance|tol|fraction|percent|pct|score|x|y|z|lat|lon|lng)$")
# Names of parameters that hold a path: offered the fixture folder and the files in it (see mark_paths).  Kept
# small on purpose: a few whole names, and the suffixes _path, _dir, _directory, _folder, _file and _filename.
PATH_NAMES = re.compile(r"^(path|filepath|filename|file_name|file|dir|dirname|directory|folder|root|"
                        r"\w+_path|\w+_dir|\w+_directory|\w+_folder|\w+_file|\w+_filename)$")
ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}
# Bases that leave a class's constructor as object's (no arguments) unless the repository defines a class of
# that name: abc.ABC and typing.Generic[...].  A class that still has abstract methods fails to instantiate, and
# the inputs are set aside as invalid, as for any constructor that raises.
NEUTRAL_BASES = {"ABC", "Generic"}
# Methods of str that normalize a string a pattern is then matched against (s.strip(), s.lower()).
NORMALIZERS = {"strip", "lstrip", "rstrip", "lower", "upper", "casefold"}
REGEX_CALLS = {"match", "fullmatch", "search"}
MAX_PATTERNS = 4


def literal(node):
    try:
        return ast.literal_eval(node)
    except Exception:
        return None


class Context:
    """What the inference needs to know about the module: its classes, and classes it imports."""

    def __init__(self, module_name, tree, slicer=None):
        self.module_name = module_name
        self.tree = tree
        self.slicer = slicer
        self.classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
        # The module's own functions, and for each method the class it is defined in (for usage through helpers).
        self.functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.owners = {}
        self.places = None   # where each of the module's definitions is (see own_node)
        stack = [n for n in tree.body if isinstance(n, ast.ClassDef)]
        while stack:
            cls = stack.pop()
            for member in cls.body:
                if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.owners[id(member)] = cls
                elif isinstance(member, ast.ClassDef):
                    stack.append(member)
        self._patterns = None
        # Results kept per function node (see remembered): the parse trees they are keyed by stay alive with the
        # context (its own tree, and the slicer's modules).
        self.memo = {}
        self.inferring = set()   # the function_params calls under way (see function_params)
        self.imported = {}
        for node in tree.body:
            if isinstance(node, ast.ImportFrom) and slicer is not None:
                from .slicer import absolute_module
                module = slicer.modules.get(module_name)
                source = absolute_module(module_name, module.is_package if module else False, node) if module else node.module
                for alias in node.names:
                    self.imported[alias.asname or alias.name] = (source, alias.name)

    def find_class(self, name, depth=0):
        """(module name, class node) for a class name used in a hint, if the repository defines it."""
        if name in self.classes:
            return self.module_name, self.classes[name]
        if name in self.imported and self.slicer is not None and depth < 3:
            source, original = self.imported[name]
            module = self.slicer.module(source) if source else None
            if module is not None:
                for node in module.statements:
                    if isinstance(node, ast.ClassDef) and node.name == original:
                        return source, node
        return None

    def owner(self, function):
        """The class a method is defined in, or None."""
        return self.owners.get(id(function))

    def own_node(self, function):
        """This module's own node for a function of it that comes from another parse of the same source (the
        engine's list of changes), so that its class and its helpers are found; else the function itself."""
        if self.places is None:
            self.places = {}
            for node in ast.walk(self.tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.places.setdefault(place(node), node)
        return self.places.get(place(function), function)

    def module_patterns(self):
        """Module-level names bound to a literal regular expression (see regex_names)."""
        if self._patterns is None:
            self._patterns = regex_names(self.tree.body, top=True)
        return self._patterns


def remembered(context, kind, node, compute, *key):
    """compute(), kept in the context per (kind, node, key) for a function node of a parse tree the context keeps
    alive (none is kept without a context, or for a list of statements).  The value is shared: callers only read
    it."""
    if context is None or not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return compute()
    entry = (kind, id(node)) + key
    if entry not in context.memo:
        context.memo[entry] = (node, compute())   # (the node too: its id stays its own while it is kept)
    return context.memo[entry][1]


def place(function):
    """Where a definition is in its module: the same for the same function in two parses of one source."""
    return (getattr(function, "name", None), getattr(function, "lineno", None), getattr(function, "col_offset", None))


def base_names(node):
    out = set()
    for base in node.bases:
        if isinstance(base, ast.Name):
            out.add(base.id)
        elif isinstance(base, ast.Attribute):
            out.add(base.attr)
        elif isinstance(base, ast.Subscript):
            value = base.value
            out.add(value.id if isinstance(value, ast.Name) else getattr(value, "attr", ""))
    return out


DATACLASS_DECORATORS = ("dataclass", "define", "attrs", "frozen", "mutable")


def is_dataclass(node):
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.id if isinstance(target, ast.Name) else getattr(target, "attr", "")
        if name in DATACLASS_DECORATORS:
            return True
    return False


def hint_text(node, limit=60):
    """A type hint as written (shortened), for the caveat that names a hint the checker could not use."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        text = node.value.strip()   # a hint in quotes: what it names
    else:
        try:
            text = ast.unparse(node)
        except Exception:
            return "?"
    return text if len(text) <= limit else text[:limit - 3] + "..."


def unbuilt(node, t="any"):
    """The spec that stands for a part of a type hint the checker cannot build (a class it does not find, np.ndarray):
    values of kind `t`, marked with the hint's text.  A counterexample on such a value is graded with the caveat that
    the hint was not used (see child.input_kinds)."""
    return {"t": t, "unusable": hint_text(node)}


def hint_spec(node, context, depth=0):
    """Spec for a type hint, or None if the hint names something the checker cannot build.  A part of the hint it
    cannot build inside one it can (the items of list[np.ndarray]) is a spec marked "unusable" (see unbuilt); a
    Callable with a signature is marked "signature", since the stand-in functions passed for it (strategies.CALLABLES)
    are not checked against that signature."""
    if node is None or depth > 5:
        return None
    if isinstance(node, ast.Constant):
        if node.value is None:
            return {"t": "none"}
        if isinstance(node.value, str):
            try:
                return hint_spec(ast.parse(node.value, mode="eval").body, context, depth + 1)
            except SyntaxError:
                return None
        return None
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left, right = hint_spec(node.left, context, depth + 1), hint_spec(node.right, context, depth + 1)
        if left is None or right is None:
            return None
        return {"t": "union", "of": [left, right]}
    if isinstance(node, (ast.Name, ast.Attribute)):
        name = node.id if isinstance(node, ast.Name) else node.attr
        if name in SIMPLE:
            return {"t": SIMPLE[name]}
        if name in LISTS:
            return dict({"t": "list", "of": {"t": "any"}}, **({"abc": name} if name in ABSTRACT else {}))
        if name in DICTS:
            return dict({"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}}, **({"abc": name} if name in SPECIFIC else {}))
        if name in SETS:
            return {"t": "set", "of": {"t": "int"}}
        if name in ("tuple", "Tuple"):
            return {"t": "tuple", "of": {"t": "any"}, "variadic": True}
        if name in ("frozenset", "FrozenSet"):
            return {"t": "frozenset", "of": {"t": "int"}}
        if name in ("Callable",):
            return {"t": "callable"}
        if isinstance(node, ast.Name):
            return class_spec(name, context, depth)
        return None
    if isinstance(node, ast.Subscript):
        head = node.value.id if isinstance(node.value, ast.Name) else getattr(node.value, "attr", None)
        args = node.slice.elts if isinstance(node.slice, ast.Tuple) else [node.slice]
        if head in WRAPPERS:
            return hint_spec(args[0], context, depth + 1)
        if head == "Optional":
            inner = hint_spec(args[0], context, depth + 1)
            return {"t": "union", "of": [{"t": "none"}, inner]} if inner else None
        if head == "Union":
            parts = [hint_spec(a, context, depth + 1) for a in args]
            return {"t": "union", "of": parts} if all(parts) else None
        if head == "Literal":
            values = [literal(a) for a in args]
            return {"t": "literal", "values": [v for v in values if isinstance(v, (int, str, bool, float, bytes)) or v is None]}
        if head in LISTS:
            inner = hint_spec(args[0], context, depth + 1) or unbuilt(args[0])
            return dict({"t": "list", "of": inner}, **({"abc": head} if head in ABSTRACT else {}))
        if head in SETS:
            return {"t": "set", "of": hint_spec(args[0], context, depth + 1) or unbuilt(args[0], "int")}
        if head in ("frozenset", "FrozenSet"):
            return {"t": "frozenset", "of": hint_spec(args[0], context, depth + 1) or unbuilt(args[0], "int")}
        if head in DICTS:
            key = (hint_spec(args[0], context, depth + 1) or unbuilt(args[0], "str")) if len(args) > 1 else {"t": "str"}
            value = hint_spec(args[1], context, depth + 1) if len(args) > 1 else hint_spec(args[0], context, depth + 1)
            value = value or unbuilt(args[1] if len(args) > 1 else args[0])
            return dict({"t": "dict", "k": key, "v": value}, **({"abc": head} if head in SPECIFIC else {}))
        if head in ("tuple", "Tuple"):
            if len(args) == 2 and isinstance(args[1], ast.Constant) and args[1].value is Ellipsis:
                return {"t": "tuple", "of": hint_spec(args[0], context, depth + 1) or unbuilt(args[0]), "variadic": True}
            parts = [hint_spec(a, context, depth + 1) or unbuilt(a) for a in args]
            return {"t": "tuple", "of": parts}
        if head == "Callable":
            ellipsis = isinstance(args[0], ast.Constant) and args[0].value is Ellipsis
            anything = len(args) < 2 or (isinstance(args[1], (ast.Name, ast.Attribute)) and
                                         (args[1].id if isinstance(args[1], ast.Name) else args[1].attr) in ("Any", "object"))
            return {"t": "callable"} if ellipsis and anything else {"t": "callable", "signature": hint_text(node)}
        if head == "PathLike":   # os.PathLike[str]
            return {"t": "path"}
        if head == "Type":
            return None
        return None
    return None


def class_spec(name, context, depth=0):
    found = context.find_class(name) if context else None
    if found is None:
        return None
    module, node = found
    bases = base_names(node)
    if bases & ENUM_BASES:
        return {"t": "enum", "module": module, "qualname": node.name}
    fields = typeddict_fields(node, context, depth)
    if fields is not None:
        specs = {name: spec for name, (spec, _) in fields.items()}
        return {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}, "keys": list(fields), "fields": specs,
                "required": [name for name, (_, required) in fields.items() if required]}
    params = constructor_params(node, context, depth)
    if params is None:
        return None
    return {"t": "class", "module": module, "qualname": node.name, "params": params}


def typeddict_fields(node, context, depth=0, seen=()):
    """{field: (spec, required)} for a TypedDict class (one that names TypedDict among its bases, or a TypedDict
    class of the module among them), in the order a type checker reads them, its bases' fields first; None for
    any other class.  Each field is built from its declared type ("any" when the checker cannot build that
    type); it is required unless the class says total=False, and Required[] or NotRequired[] around its type
    says otherwise for that field."""
    if depth > 5 or node.name in seen:
        return None
    fields, typed = {}, "TypedDict" in base_names(node)
    for base in node.bases:
        found = context.find_class(base.id) if context and isinstance(base, ast.Name) and base.id != "TypedDict" else None
        inherited = typeddict_fields(found[1], context, depth + 1, seen + (node.name,)) if found else None
        if inherited is not None:
            fields.update(inherited)
            typed = True
    if not typed:
        return None
    total = next((k.value.value for k in node.keywords if k.arg == "total" and isinstance(k.value, ast.Constant)), True)
    for statement in node.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            marked = required_mark(statement.annotation)
            spec = hint_spec(statement.annotation, context, depth + 1) or unbuilt(statement.annotation)
            fields[statement.target.id] = (spec, bool(total) if marked is None else marked)
    return fields


def required_mark(node, depth=0):
    """True for a TypedDict field's type wrapped in Required[], False for NotRequired[] (through Annotated[] and
    ReadOnly[], and in a string), else None."""
    if depth > 5:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        try:
            return required_mark(ast.parse(node.value, mode="eval").body, depth + 1)
        except SyntaxError:
            return None
    if not isinstance(node, ast.Subscript):
        return None
    head = node.value.id if isinstance(node.value, ast.Name) else getattr(node.value, "attr", None)
    if head in ("Required", "NotRequired"):
        return head == "Required"
    if head in ("Annotated", "ReadOnly"):
        inner = node.slice.elts[0] if isinstance(node.slice, ast.Tuple) and node.slice.elts else node.slice
        return required_mark(inner, depth + 1)
    return None


def neutral_bases(node, context):
    """The bases of a class that leave its constructor as object's (NEUTRAL_BASES), unless the repository
    defines a class of that name."""
    return {b for b in base_names(node) & NEUTRAL_BASES if context is None or context.find_class(b) is None}


def module_base(node, context):
    """The class node of a base class this module (or a repository module it imports) defines, when
    it is the only base other than object, abc.ABC and typing.Generic; else None."""
    names = [b for b in base_names(node) if b != "object" and b not in neutral_bases(node, context)]
    if len(names) != 1 or context is None:
        return None
    found = context.find_class(names[0])
    return found[1] if found is not None and found[1] is not node else None


def keyword_flag(call, name):
    """True or False when a call sets the keyword `name` to that literal, else None."""
    if isinstance(call, ast.Call):
        for keyword in call.keywords:
            if keyword.arg == name and isinstance(keyword.value, ast.Constant) and isinstance(keyword.value.value, bool):
                return keyword.value.value
    return None


def kw_only_class(node):
    """Whether a dataclass decorator makes every field of the class keyword-only (@dataclass(kw_only=True),
    @attrs.define(kw_only=True))."""
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.id if isinstance(target, ast.Name) else getattr(target, "attr", "")
        if name in DATACLASS_DECORATORS and keyword_flag(decorator, "kw_only"):
            return True
    return False


def field_has_default(value):
    """Whether a field's value gives it a default: any value but a field(...), attr.ib(...) or attrs.field(...)
    call without default=, default_factory= or factory= (attr.ib may also take the default first)."""
    if value is None:
        return False
    if isinstance(value, ast.Call):
        name = value.func.id if isinstance(value.func, ast.Name) else getattr(value.func, "attr", "")
        if name in ("field", "ib", "attrib"):
            return any(k.arg in ("default", "default_factory", "factory") for k in value.keywords) or \
                (name in ("ib", "attrib") and bool(value.args))
    return True


def is_kw_only_marker(statement):
    """`_: KW_ONLY` (dataclasses.KW_ONLY): the fields after it are keyword-only, and it is no field itself."""
    annotation = statement.annotation
    return (isinstance(annotation, ast.Name) and annotation.id == "KW_ONLY") or \
        (isinstance(annotation, ast.Attribute) and annotation.attr == "KW_ONLY")


def dataclass_fields(node, context, depth):
    """A dataclass's fields in constructor order: those of dataclass bases first, then its own.  A field is
    keyword-only (kind "kw", passed by name) when the decorator says kw_only=True, when it comes after a
    `_: KW_ONLY` marker, or when its field(...) says kw_only=True (field(kw_only=False) overrides the others)."""
    params = []
    base = module_base(node, context)
    if base is not None and is_dataclass(base) and depth < 6:
        params = dataclass_fields(base, context, depth + 1)
    every, after_marker = kw_only_class(node), False
    for statement in node.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            if is_kw_only_marker(statement):
                after_marker = True
                continue
            annotation = ast.unparse(statement.annotation)
            if annotation.startswith(("ClassVar", "typing.ClassVar")):
                continue
            if statement.value is not None and isinstance(statement.value, ast.Call) and "init=False" in ast.unparse(statement.value):
                continue
            spec = mark_paths(statement.target.id, hint_spec(statement.annotation, context, depth + 1) or unbuilt(statement.annotation))
            explicit = keyword_flag(statement.value, "kw_only")
            keyword_only = explicit if explicit is not None else (every or after_marker)
            params = [p for p in params if p["name"] != statement.target.id]
            # A keyword-only field(...) without a default must be passed (it can follow fields with defaults).
            default = field_has_default(statement.value) if keyword_only else statement.value is not None
            params.append({"name": statement.target.id, "kind": "kw" if keyword_only else "pos_or_kw", "spec": spec,
                           "default": default, "source": "hint"})
    return params


def constructor_params(node, context, depth=0):
    """Parameters of a class's constructor: its __init__, its dataclass / NamedTuple fields (those of
    dataclass bases included), or the constructor it inherits from a class the repository defines.
    abc.ABC and typing.Generic[...] bases count as object (see NEUTRAL_BASES)."""
    for member in node.body:
        if isinstance(member, ast.FunctionDef) and member.name == "__init__":
            return function_params(member, context, method=True, depth=depth + 1)
    bases = base_names(node)
    if is_dataclass(node) and depth < 6:
        return dataclass_fields(node, context, depth)
    if "NamedTuple" in bases:
        params = []
        for statement in node.body:
            if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
                annotation = ast.unparse(statement.annotation)
                if annotation.startswith(("ClassVar", "typing.ClassVar")):
                    continue
                spec = mark_paths(statement.target.id, hint_spec(statement.annotation, context, depth + 1) or unbuilt(statement.annotation))
                default = statement.value is not None
                if default and isinstance(statement.value, ast.Call) and "init=False" in ast.unparse(statement.value):
                    continue
                params.append({"name": statement.target.id, "kind": "pos_or_kw", "spec": spec, "default": default, "source": "hint"})
        return params
    base = module_base(node, context)
    if base is not None and depth < 6:
        return constructor_params(base, context, depth + 1)
    if bases - {"object"} - neutral_bases(node, context):
        return None  # inherits a constructor the checker would have to find elsewhere
    return []


REGEX_FLAGS = {"I", "IGNORECASE", "M", "MULTILINE", "S", "DOTALL", "X", "VERBOSE", "A", "ASCII", "U", "UNICODE"}
MAX_PATTERN = 200


def regex_flags(node):
    """The value of a flags argument written as re.I, re.IGNORECASE | re.MULTILINE, ...; 0 for none; None when
    it is anything else."""
    if node is None:
        return 0
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "re" and node.attr in REGEX_FLAGS:
        return int(getattr(re, node.attr))
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Attribute) and node.value.attr == "RegexFlag" \
            and node.attr in REGEX_FLAGS:
        return int(getattr(re, node.attr))
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr):
        left, right = regex_flags(node.left), regex_flags(node.right)
        return None if left is None or right is None else left | right
    if isinstance(node, ast.Constant) and node.value == 0 and not isinstance(node.value, bool):
        return 0
    return None


def usable_pattern(pattern, flags):
    """(pattern, flags) when it is a str pattern Python compiles, of a modest length; else None."""
    if not isinstance(pattern, str) or flags is None or len(pattern) > MAX_PATTERN:
        return None
    try:
        re.compile(pattern, flags)
    except (re.error, ValueError, TypeError, OverflowError, RecursionError):
        return None
    return pattern, flags


def is_re_call(node, names):
    """Whether `node` calls re.<one of names>."""
    return isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in names \
        and isinstance(node.func.value, ast.Name) and node.func.value.id == "re"


def argument(call, index, keyword):
    """A call's argument by position or by keyword, or None."""
    if len(call.args) > index and not any(isinstance(a, ast.Starred) for a in call.args[:index + 1]):
        return call.args[index]
    for item in call.keywords:
        if item.arg == keyword:
            return item.value
    return None


def regex_names(statements, top=False):
    """Names bound to a literal regular expression: {name: (pattern, flags, compiled)} for `NAME = "..."` and
    `NAME = re.compile("...", flags)`.  `top`: only the given statements (a module's own level); else every
    assignment in them, nested blocks included.  A name bound more than once to different values is left out."""
    found, dropped = {}, set()
    nodes = statements if top else [n for s in statements for n in ast.walk(s)]
    for node in nodes:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            target, value = node.targets[0].id, node.value
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            target, value = node.target.id, node.value
        else:
            continue
        entry = None
        if isinstance(value, ast.Constant) and isinstance(value.value, str):
            entry = (value.value, 0, False)
        elif is_re_call(value, {"compile"}):
            source = argument(value, 0, "pattern")
            if isinstance(source, ast.Constant) and isinstance(source.value, str):
                found_pattern = usable_pattern(source.value, regex_flags(argument(value, 1, "flags")))
                entry = found_pattern + (True,) if found_pattern else None
        if entry is None or (target in found and found[target] != entry):
            dropped.add(target)
            continue
        found[target] = entry
    return {k: v for k, v in found.items() if k not in dropped}


def short_literal(value, limit=20):
    """A literal as the code writes it, shortened, for the uses Usage records in words."""
    text = repr(value)
    return text if len(text) <= limit else text[:limit - 3] + "..."


class Usage(ast.NodeVisitor):
    """How a function body uses one parameter."""

    def __init__(self, name, consts=None, regexes=None):
        self.name = name
        self.consts = consts or {}
        self.regexes = regexes or {}
        self.loops = []
        self.votes = {}
        self.calls = {}            # the votes from calls and string-key reads (see vote)
        self.attrs = {}
        self.keys = set()
        self.member_keys = set()   # from "k" in x: added to parameters hinted as a plain dict only (see added)
        self.patterns = []         # (pattern, flags) of literal regular expressions the parameter is matched against
        self.isinstance = set()
        self.nullable = False
        self.ints, self.strs = set(), set()
        self.how = {}              # kind -> the uses that voted for it, in words ("passing it to len()"), for caveats
        self.call_how = {}         # the same for the votes from calls (see merge)
        self.compared = set()      # kinds voted for by comparing the parameter with a literal of that kind

    def vote(self, kind, weight=1, call=False, how=None):
        """One piece of evidence for a kind of value.  `call`: from calling the parameter, calling one of its
        methods, or reading it with a string key: the evidence a helper's usage passes on (see merge).  `how`: the
        use, in words, for the caveat of a counterexample whose input has a kind inferred this way (see
        usage_basis)."""
        self.votes[kind] = self.votes.get(kind, 0) + weight
        if how:
            uses = self.how.setdefault(kind, [])
            if how not in uses:
                uses.append(how)
        if call:
            self.calls[kind] = self.calls.get(kind, 0) + weight
            if how:
                uses = self.call_how.setdefault(kind, [])
                if how not in uses:
                    uses.append(how)

    def is_me(self, node):
        return isinstance(node, ast.Name) and node.id == self.name

    def matched(self, node):
        """Whether `node` is the parameter, or the parameter normalized: x.strip(), x.lower() (NORMALIZERS)."""
        if self.is_me(node):
            return True
        return isinstance(node, ast.Call) and not node.args and not node.keywords and isinstance(node.func, ast.Attribute) \
            and node.func.attr in NORMALIZERS and self.is_me(node.func.value)

    def literal_regex(self, node, flags_node=None):
        """(pattern, flags) for a pattern argument: a str literal, re.compile(<literal>), or a name bound to either."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return usable_pattern(node.value, regex_flags(flags_node))
        if isinstance(node, ast.Name) and node.id in self.regexes:
            pattern, flags, compiled = self.regexes[node.id]
            if compiled:
                return (pattern, flags) if flags_node is None else None
            return usable_pattern(pattern, regex_flags(flags_node))
        if is_re_call(node, {"compile"}) and flags_node is None:
            return self.compiled_regex(node)
        return None

    def compiled_regex(self, node):
        """(pattern, flags) for a compiled pattern: re.compile(<literal>[, flags]) or a name bound to one."""
        if is_re_call(node, {"compile"}):
            source = argument(node, 0, "pattern")
            if isinstance(source, ast.Name) and source.id in self.regexes and not self.regexes[source.id][2]:
                return usable_pattern(self.regexes[source.id][0], regex_flags(argument(node, 1, "flags")))
            if isinstance(source, ast.Constant) and isinstance(source.value, str):
                return usable_pattern(source.value, regex_flags(argument(node, 1, "flags")))
            return None
        if isinstance(node, ast.Name) and node.id in self.regexes and self.regexes[node.id][2]:
            return self.regexes[node.id][:2]
        return None

    def add_pattern(self, found):
        if found is not None and found not in self.patterns and len(self.patterns) < MAX_PATTERNS:
            self.patterns.append(found)

    def regex_use(self, node):
        """re.match(P, x), re.fullmatch(P, x), re.search(P, x) and re.compile(P).match(x) (or a compiled pattern
        bound to a name), with x the parameter or the parameter normalized: P's pattern is recorded."""
        func = node.func
        if not (isinstance(func, ast.Attribute) and func.attr in REGEX_CALLS):
            return
        if isinstance(func.value, ast.Name) and func.value.id == "re":
            subject = argument(node, 1, "string")
            if subject is not None and self.matched(subject):
                self.add_pattern(self.literal_regex(argument(node, 0, "pattern"), argument(node, 2, "flags")))
            return
        subject = argument(node, 0, "string")
        if subject is not None and self.matched(subject):
            self.add_pattern(self.compiled_regex(func.value))

    def merge(self, other, via=None):
        """Add the usage a helper makes of the parameter (see collect_usage): the attributes it reads, the keys,
        the methods it calls and whether it calls it (with their votes), and the patterns it matches it against.
        Weaker evidence (indexing, iteration, arithmetic, comparisons), isinstance checks and None checks stay
        the caller's own: a helper's x[0] says less about the caller's x than the caller's own name for it.
        `via`: the helper's name, which the uses it passes on are said to be in."""
        for kind, weight in other.calls.items():
            uses = other.call_how.get(kind) or [None]
            self.vote(kind, weight, call=True, how=f"{uses[0]} in {via}()" if uses[0] and via else uses[0])
            for use in uses[1:]:
                self.vote(kind, 0, call=True, how=f"{use} in {via}()" if via else use)
        for attr, spec in other.attrs.items():
            self.attrs.setdefault(attr, spec)
        self.keys |= other.keys
        self.member_keys |= other.member_keys
        for found in other.patterns:
            self.add_pattern(found)

    def visit_Call(self, node):
        self.regex_use(node)
        func = node.func
        if isinstance(func, ast.Attribute) and self.is_me(func.value):
            method = func.attr
            use = f"calling its method {method}()"
            if method in STR_METHODS:
                self.vote("str", 3, call=True, how=use)
            elif method in LIST_METHODS:
                self.vote("list", 3, call=True, how=use)
            elif method in DICT_METHODS:
                self.vote("dict", 3, call=True, how=use)
                if method == "get" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    self.keys.add(node.args[0].value)
            elif method in SET_METHODS:
                self.vote("set", 3, call=True, how=use)
            elif method in ("pop", "index", "count", "copy", "remove", "clear"):
                self.vote("list", 1, call=True, how=use)
            elif method == "join":
                self.vote("str", 2, call=True, how=use)
            else:
                self.attrs.setdefault(method, {"t": "callable"})
        if isinstance(func, ast.Attribute) and func.attr == "join" and node.args and self.is_me(node.args[0]):
            self.vote("list_str", 3, how="joining its items with str.join()")
        if isinstance(func, ast.Name):
            if func.id in ITERATING and node.args and self.is_me(node.args[0]):
                self.vote("list", 2, how=f"passing it to {func.id}()")
            if func.id == "len" and node.args and self.is_me(node.args[0]):
                self.vote("sized", 2, how="passing it to len()")
            if func.id == "range" and any(self.is_me(a) for a in node.args):
                self.vote("int", 3, how="passing it to range()")
            if func.id == "isinstance" and len(node.args) == 2 and self.is_me(node.args[0]):
                types_ = node.args[1].elts if isinstance(node.args[1], ast.Tuple) else [node.args[1]]
                for t in types_:
                    name = t.id if isinstance(t, ast.Name) else getattr(t, "attr", None)
                    if name in SIMPLE or name in LISTS or name in DICTS or name in SETS or name in ("tuple",):
                        self.isinstance.add(name)
                    elif isinstance(t, ast.Name):
                        # A class name; usage_spec keeps it only if the repository defines that class.
                        self.isinstance.add(name)
            if self.is_me(func):
                self.vote("callable", 3, call=True, how="calling it")
        if isinstance(func, ast.Attribute) and func.attr in ("join", "exists", "isfile", "isdir", "basename", "dirname", "splitext",
                                                             "loads", "match", "search", "fullmatch", "findall", "sub", "quote", "unquote",
                                                             "urlparse", "fromisoformat", "strptime") and any(self.is_me(a) for a in node.args):
            self.vote("str", 2, how=f"passing it to {func.attr}()")
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if self.is_me(node.value) and isinstance(node.ctx, ast.Load):
            self.attrs.setdefault(node.attr, {"t": "any"})
        self.generic_visit(node)

    def visit_Subscript(self, node):
        if self.is_me(node.value):
            index = node.slice
            if isinstance(index, ast.Constant) and isinstance(index.value, str):
                self.vote("dict", 3, call=True, how="reading it with a string key")
                self.keys.add(index.value)
            elif isinstance(index, ast.Slice):
                self.vote("sized", 2, how="slicing it")
            elif isinstance(index, ast.Constant) and isinstance(index.value, int):
                self.vote("list", 2, how="indexing it with a number")
            else:
                self.vote("indexable", 1, how="indexing it")
        self.generic_visit(node)

    def visit_For(self, node):
        if self.is_me(node.iter):
            self.vote("list", 2, how="iterating over it")
            if isinstance(node.target, ast.Name):
                self.loops.append((node.target.id, node.body))
        self.generic_visit(node)

    def _comprehension(self, node, parts):
        for generator in node.generators:
            if self.is_me(generator.iter):
                self.vote("list", 2, how="iterating over it")
                if isinstance(generator.target, ast.Name):
                    self.loops.append((generator.target.id, parts + list(generator.ifs)))
        self.generic_visit(node)

    def visit_ListComp(self, node):
        self._comprehension(node, [node.elt])

    visit_SetComp = visit_ListComp
    visit_GeneratorExp = visit_ListComp

    def visit_DictComp(self, node):
        self._comprehension(node, [node.key, node.value])

    def visit_AugAssign(self, node):
        if self.is_me(node.value) and isinstance(node.target, ast.Name) and node.target.id in self.consts:
            self.vote(self.consts[node.target.id], 2,
                      how=f"the constant the code assigns to {node.target.id}, which it is combined with")
        if self.is_me(node.target) and isinstance(node.value, ast.Constant) and not isinstance(node.value.value, bool):
            if isinstance(node.value.value, (int, float, str)):
                self.vote({int: "int", float: "float", str: "str"}[type(node.value.value)], 2,
                          how=f"arithmetic with the literal {short_literal(node.value.value)}")
        self.generic_visit(node)

    def visit_BinOp(self, node):
        for side, other in ((node.left, node.right), (node.right, node.left)):
            if self.is_me(side):
                if isinstance(other, ast.Name) and other.id in self.consts:
                    self.vote(self.consts[other.id], 2, how=f"the constant the code assigns to {other.id}, which it is combined with")
                if isinstance(other, ast.Constant) and isinstance(other.value, str):
                    self.vote("str", 2, how=f"arithmetic with the literal {short_literal(other.value)}")
                elif isinstance(other, ast.Constant) and isinstance(other.value, float):
                    self.vote("float", 2, how=f"arithmetic with the literal {short_literal(other.value)}")
                elif isinstance(other, ast.Constant) and isinstance(other.value, int) and not isinstance(node.op, ast.Mod):
                    self.vote("int", 2, how=f"arithmetic with the literal {short_literal(other.value)}")
                elif isinstance(node.op, (ast.Sub, ast.Div, ast.FloorDiv, ast.Pow)):
                    self.vote("number", 1, how="arithmetic")
        self.generic_visit(node)

    def visit_Compare(self, node):
        items = [node.left] + node.comparators
        if any(self.is_me(x) for x in items):
            for op, right in zip(node.ops, node.comparators):
                if isinstance(op, (ast.Is, ast.IsNot)) and isinstance(right, ast.Constant) and right.value is None:
                    self.nullable = True
            for other in items:
                if isinstance(other, ast.Constant):
                    if isinstance(other.value, bool):
                        continue
                    if isinstance(other.value, str):
                        self.compare_vote("str")
                        self.strs.add(other.value)
                    elif isinstance(other.value, (int, float)):
                        self.compare_vote("float" if isinstance(other.value, float) else "int")
                        if isinstance(other.value, int):
                            self.ints.add(other.value)
                elif isinstance(other, (ast.Tuple, ast.List, ast.Set)) and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
                    values = [literal(e) for e in other.elts]
                    if values and all(isinstance(v, str) for v in values):
                        self.compare_vote("str")
                        self.strs.update(values)
                    elif values and all(isinstance(v, int) for v in values):
                        self.compare_vote("int")
                        self.ints.update(values)
            if isinstance(node.ops[0], (ast.In, ast.NotIn)) and len(node.comparators) == 1 and self.is_me(node.comparators[0]):
                self.vote("container", 2, how="testing membership in it")
                if isinstance(node.left, ast.Constant) and isinstance(node.left.value, str):
                    self.member_keys.add(node.left.value)
        self.generic_visit(node)

    def compare_vote(self, kind):
        """A comparison of the parameter with a literal of this kind (x == "a", x > 0, x in ("a", "b")): the code
        declares the kind it takes, as a type hint would (see usage_basis)."""
        self.vote(kind, 2, how="comparing it with a literal")
        self.compared.add(kind)

    def visit_JoinedStr(self, node):
        self.generic_visit(node)


def constant_locals(nodes):
    """Locals first bound to a literal: `total = 0` makes `total` an int."""
    out = {}
    for root in nodes:
        for node in ast.walk(root):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                value = node.value
                if isinstance(value, ast.Constant) and not isinstance(value.value, bool) and isinstance(value.value, (int, float, str)):
                    out.setdefault(node.targets[0].id, {int: "int", float: "float", str: "str"}[type(value.value)])
                elif isinstance(value, (ast.List, ast.ListComp)):
                    out.setdefault(node.targets[0].id, "list")
    return out


def own_nodes(function):
    """The nodes of a function's body, without those of functions, lambdas and classes defined in it."""
    stack = list(reversed(function.body))
    while stack:
        node = stack.pop()
        yield node
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(reversed(list(ast.iter_child_nodes(node))))


def rebound(function, name, context=None):
    """Whether a function's body binds or deletes the name (so a call may pass something other than the
    parameter); nested functions and comprehensions with a variable of that name count too."""
    return name in remembered(context, "rebound", function, lambda: rebound_names(function))


def rebound_names(function):
    """Every name rebound() is true of, in one walk of the function."""
    names = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.add(node.id)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            names |= set(node.names)
        if node is not function and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = node.args
            names |= {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}
            names |= {a.arg for a in (args.vararg, args.kwarg) if a is not None}
    return names


def local_names(function):
    """(names the function binds in its body: assignments, deletions, imports, nested definitions and their
    parameters, global and nonlocal declarations; the function's own parameters).  Either shadows a module-level
    function of the same name."""
    args = function.args
    own = [a for a in args.posonlyargs + args.args + args.kwonlyargs] + [a for a in (args.vararg, args.kwarg) if a is not None]
    own_ids = {id(a) for a in own}
    bound = set()
    for node in ast.walk(function):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound.add(node.id)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            bound |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node is not function:
            bound.add(node.name)
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            bound |= set(node.names)
        elif isinstance(node, ast.arg) and id(node) not in own_ids:
            bound.add(node.arg)       # a parameter of a lambda or nested function
    return bound, [a.arg for a in own]


def helper_calls(function, name, context):
    """(helper, its parameter name) for each call in the function's own body that passes the parameter `name`
    unchanged to a function of the same module (called by a name the function does not bind itself) or to a
    method of the same class (called through the method's own first parameter, self or cls, never rebound).
    None of them is the function itself."""
    if context is None or not hasattr(function, "args") or rebound(function, name, context):
        return []
    bound, params = remembered(context, "locals", function, lambda: local_names(function))
    owner = context.owner(function)
    methods = {m.name: m for m in owner.body if isinstance(m, ast.FunctionDef)} if owner is not None else {}
    receiver = params[0] if owner is not None and params and params[0] in ("self", "cls") and not is_static(function) \
        and not rebound(function, params[0], context) else None
    out, seen = [], set()
    calls = remembered(context, "calls", function, lambda: [n for n in own_nodes(function) if isinstance(n, ast.Call)])
    for node in calls:
        func, target, offset = node.func, None, 0
        if isinstance(func, ast.Name) and func.id in context.functions and func.id not in bound and func.id not in params:
            target = context.functions[func.id]
        elif isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and receiver is not None \
                and func.value.id == receiver and func.attr in methods:
            target = methods[func.attr]
            offset = 0 if is_static(target) else 1
        if target is None or target is function:
            continue
        positional = target.args.posonlyargs + target.args.args
        names = [a.arg for a in target.args.posonlyargs + target.args.args + target.args.kwonlyargs]
        for index, value in enumerate(node.args):
            if isinstance(value, ast.Starred):
                break
            if isinstance(value, ast.Name) and value.id == name and index + offset < len(positional):
                found = positional[index + offset].arg
                if (id(target), found) not in seen:
                    seen.add((id(target), found))
                    out.append((target, found))
        for item in node.keywords:
            if item.arg in names and isinstance(item.value, ast.Name) and item.value.id == name \
                    and item.arg not in [a.arg for a in target.args.posonlyargs]:
                if (id(target), item.arg) not in seen:
                    seen.add((id(target), item.arg))
                    out.append((target, item.arg))
    return out


def scope_regexes(function, context):
    """Names that hold a literal regular expression where the function runs: its own (see regex_names), then
    the module's, less those the function binds to something else."""
    module = context.module_patterns() if context is not None else {}
    if not hasattr(function, "args"):
        return dict(module)
    args = function.args
    local = {n.id for n in ast.walk(function) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    local |= {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs}
    local |= {a.arg for a in (args.vararg, args.kwarg) if a is not None}
    out = {k: v for k, v in module.items() if k not in local}
    out.update(regex_names(function.body))
    return out


def collect_usage(function, name, consts=None, context=None, follow=True):
    """How a function (or a list of statements) uses the parameter `name` (a Usage).  With `follow`, the
    usage of each helper the parameter is passed to unchanged (helper_calls) is merged in: one level, so the
    helpers' own helpers are not followed and recursion cannot loop.  Kept per function, parameter and
    `follow` (remembered): the class a parameter is hinted with is often met again, for each function that
    takes it, and its constructor's parameters are inferred each time."""
    if consts:
        return _collect_usage(function, name, consts, context, follow)
    return remembered(context, "usage", function, lambda: _collect_usage(function, name, None, context, follow), name, follow)


def _collect_usage(function, name, consts, context, follow):
    body = function.body if hasattr(function, "body") and isinstance(function.body, list) else list(function)
    consts = dict(consts or {}, **remembered(context, "constants", function, lambda: constant_locals(body)))
    usage = Usage(name, consts, remembered(context, "regexes", function, lambda: scope_regexes(function, context)))
    for statement in body:
        usage.visit(statement)
    if follow:
        for helper, helper_name in helper_calls(function, name, context):
            usage.merge(collect_usage(helper, helper_name, context=context, follow=False), via=getattr(helper, "name", None))
    return usage


def usage_spec(function, name, depth=0, consts=None, context=None):
    """(spec, usage): the spec how the function uses the parameter gives (None: nothing telling), and the Usage."""
    spec, usage, _ = usage_spec_basis(function, name, depth, consts, context)
    return spec, usage


def usage_spec_basis(function, name, depth=0, consts=None, context=None):
    """usage_spec, and how its spec was decided (the parameter's "declared_by" or "inferred_from", see
    param_spec): {"declared_by": "isinstance"} when an isinstance check names the kinds; {"declared_by":
    "comparison"} when the kind is one the code compares the parameter with a literal of (x == "a", x > 0);
    else {"inferred_from": [uses in words]}: the uses that voted for the kind (calling a method of it, passing it
    to len(), iterating over it, a constant it is combined with), or the attributes it reads (an object built from
    them).  A kind declared this way is what the code itself says the parameter is, as a type hint would; a kind
    inferred from other uses is a guess a value of another kind may also fit (len() takes a list as well as a str)."""
    usage = collect_usage(function, name, consts, context)
    consts = usage.consts
    if usage.isinstance:
        options = []
        for t in sorted(usage.isinstance):
            spec = hint_spec(ast.Name(id=t), context, depth + 1)
            if spec:
                options.append(spec)
        if usage.nullable:
            options.append({"t": "none"})
        if options:
            return ({"t": "union", "of": options} if len(options) > 1 else options[0]), usage, {"declared_by": "isinstance"}
    votes = dict(usage.votes)
    if not votes and usage.attrs:
        spec = {"t": "obj", "attrs": {k: v for k, v in list(usage.attrs.items())[:8]}}
        attrs = ", ".join(f".{k}" for k in list(usage.attrs)[:4]) + (", ..." if len(usage.attrs) > 4 else "")
        return nullable(spec, usage), usage, {"inferred_from": [f"the attributes it reads ({attrs})"]}
    if not votes:
        return None, usage, None
    best = max(votes, key=lambda k: (votes[k], k))
    basis = {"declared_by": "comparison"} if best in usage.compared else {"inferred_from": (usage.how.get(best) or ["how the code uses it"])[:3]}
    spec = {
        "str": {"t": "str"}, "int": {"t": "int"}, "float": {"t": "float"}, "number": {"t": "float"},
        "list": {"t": "list", "of": {"t": "any"}}, "dict": {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}, "keys": sorted(usage.keys)[:12]},
        "set": {"t": "set", "of": {"t": "int"}}, "callable": {"t": "callable"},
        "list_str": {"t": "list", "of": {"t": "str"}},
        "sized": {"t": "union", "of": [{"t": "str"}, {"t": "list", "of": {"t": "any"}}]},
        "indexable": {"t": "union", "of": [{"t": "list", "of": {"t": "any"}}, {"t": "dict", "k": {"t": "any"}, "v": {"t": "any"}}]},
        "container": {"t": "union", "of": [{"t": "list", "of": {"t": "any"}}, {"t": "str"}, {"t": "dict", "k": {"t": "any"}, "v": {"t": "any"}}]},
    }.get(best)
    if best == "list" and usage.loops and depth < 2:
        for variable, nodes in usage.loops:
            element, _ = usage_spec(nodes, variable, depth + 1, consts)
            if element is not None:
                spec = {"t": "list", "of": element}
                break
    return nullable(spec, usage), usage, basis


def nullable(spec, usage):
    if spec and usage.nullable:
        return {"t": "union", "of": [{"t": "none"}, spec]}
    return spec


def name_spec(name):
    if BOOL_NAMES.match(name):
        return {"t": "bool"}
    if INT_NAMES.match(name):
        return {"t": "int"}
    if FLOAT_NAMES.match(name):
        return {"t": "float"}
    if STR_NAMES.match(name):
        return {"t": "str"}
    if LIST_NAMES.match(name):
        return {"t": "list", "of": {"t": "any"}}
    if DICT_NAMES.match(name):
        return {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}}
    return None


def default_spec(node):
    value = literal(node) if node is not None else None
    if node is None:
        return None
    if isinstance(node, ast.Constant) and node.value is None:
        return {"t": "none"}
    if isinstance(value, bool):
        return {"t": "bool"}
    if isinstance(value, int):
        return {"t": "int"}
    if isinstance(value, float):
        return {"t": "float"}
    if isinstance(value, str):
        return {"t": "str"}
    if isinstance(value, bytes):
        return {"t": "bytes"}
    if isinstance(value, (list, tuple)):
        inner = default_spec(ast.parse(repr(value[0]), mode="eval").body) if value else {"t": "any"}
        return {"t": "list" if isinstance(value, list) else "tuple", "of": inner or {"t": "any"}, "variadic": True}
    if isinstance(value, dict):
        return {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}}
    return None


def function_params(function, context, method=False, depth=0):
    """Specs for a function's parameters (the first one skipped for methods).  Kept per function, `method` and
    `depth` in the context (remembered), and given out as copies; the classes a parameter is hinted with lead to
    their constructors' parameters (constructor_params), so the same constructor is met again and again.  Met
    again while its own inference is under way, with the same arguments, it would recurse without end (a class
    whose constructor checks isinstance against a class whose constructor checks it back): RecursionError, which
    is where that recursion ends too, only later."""
    if context is None:
        return _function_params(function, context, method, depth)
    key = ("params", id(function), method, depth)
    if key in context.inferring:
        raise RecursionError("inferring the parameters of a constructor leads back to it")
    if key not in context.memo:
        context.inferring.add(key)
        try:
            context.memo[key] = (function, _function_params(function, context, method, depth))
        finally:
            context.inferring.discard(key)
    return copy.deepcopy(context.memo[key][1])


def _function_params(function, context, method, depth):
    args = function.args
    positional = args.posonlyargs + args.args
    defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    entries = []
    for i, (arg, default) in enumerate(zip(positional, defaults)):
        kind = "pos" if i < len(args.posonlyargs) else "pos_or_kw"
        entries.append((arg, default, kind))
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        entries.append((arg, default, "kw"))
    if method and entries and not is_static(function):
        entries = entries[1:]
    out = []
    for arg, default, kind in entries:
        out.append(param_spec(function, arg, default, kind, context, depth))
    if args.vararg:
        out.append({"name": args.vararg.arg, "kind": "var_pos", "spec": {"t": "any"}, "default": True, "source": "vararg"})
    if args.kwarg:
        out.append({"name": args.kwarg.arg, "kind": "var_kw", "spec": {"t": "any"}, "default": True, "source": "kwarg"})
    return out


def is_static(function):
    return any((isinstance(d, ast.Name) and d.id == "staticmethod") for d in function.decorator_list)


def mark_paths(name, spec):
    """`spec` with its str members (and, for a path-like name, members of unknown type) marked "pathlike" when
    the parameter's name is path-like (PATH_NAMES) or a union also allows a Path.  Marked members are offered the
    fixture folder and the files in it, as str, next to their generated values (strategies.build); a Path spec
    always is, as Path values."""
    if not isinstance(spec, dict):
        return spec
    by_name = bool(PATH_NAMES.match(name or ""))
    if not by_name and not any(m.get("t") == "path" for m in union_members(spec)):
        return spec

    def mark(member):
        if member.get("t") == "str" or (by_name and member.get("t") == "any"):
            return dict(member, pathlike=True)
        return member
    return each_member(spec, mark)


def union_members(spec):
    """The members of a union (of nested unions too), or [spec]."""
    if isinstance(spec, dict) and spec.get("t") == "union":
        return [m for member in spec.get("of", []) for m in union_members(member)]
    return [spec]


def each_member(spec, change):
    """`spec` with change(member) for each member of a union (nested unions included), or change(spec); the same
    object when nothing changed."""
    if isinstance(spec, dict) and spec.get("t") == "union":
        parts = [each_member(m, change) for m in spec.get("of", [])]
        return dict(spec, of=parts) if any(a is not b for a, b in zip(parts, spec.get("of", []))) else spec
    return change(spec) if isinstance(spec, dict) else spec


def added(spec, usage, name, hinted):
    """A parameter's spec with what its usage adds to a declared type: the keys the body reads, for a dict hinted
    with str or unknown keys and no keys of its own (x["k"], x.get("k") and "k" in x; optional keys, so dicts
    without them are still generated), whose values keep the hint's value type, or when it gives none are text or
    simple scalars first (the "scalar" spec, see strategies.scalars); the patterns a str is matched against
    (Usage.regex_use); and the fixture folder for path-like parameters (mark_paths).  Members of a union are
    treated alike; a spec this changes nothing in is returned as it was."""
    if not isinstance(spec, dict):
        return spec
    keys = sorted(usage.keys | usage.member_keys)[:12] if usage is not None else []
    patterns = [list(p) for p in usage.patterns] if usage is not None else []

    def add(member):
        t = member.get("t")
        if t == "dict" and hinted and keys and "keys" not in member and "abc" not in member \
                and member.get("k", {}).get("t") in ("str", "any"):
            value = member.get("v", {"t": "any"})
            if value.get("t", "any") == "any":   # no value type: text or a scalar first
                return dict(member, keys=keys, v=dict({"t": "scalar"}, **{k: value[k] for k in ("unusable",) if k in value}))
            return dict(member, keys=keys)
        if t == "str" and patterns and "regex" not in member:
            return dict(member, regex=patterns)
        return member
    return mark_paths(name, each_member(spec, add))


def param_spec(function, arg, default, kind, context, depth=0):
    """A parameter's entry: its name, kind, spec, whether it has a default, and where the spec came from ("source":
    hint, default, usage, name or none).  Where the kind of a value of it comes from is also kept, for the grade of a
    counterexample (see child.input_kinds): "hint", the type hint as written, also one the checker could not use
    (the source is then not "hint"); "none_default" when the default is None; and for a spec from usage, how it was
    decided ("declared_by" or "inferred_from", see usage_spec_basis)."""
    has_default = default is not None
    extra = {}
    if arg.annotation is not None:
        extra["hint"] = hint_text(arg.annotation)
    if isinstance(default, ast.Constant) and default.value is None:
        extra["none_default"] = True
    if arg.annotation is not None:
        spec = hint_spec(arg.annotation, context, depth)
        use = None
        if spec is not None and spec.get("t") == "any":
            # `other: object` / `Any`: what the code checks it for (isinstance(other, Point)) says more
            usage, use = usage_spec(function, arg.arg, context=context)
            if usage is not None and usage.get("t") != "any":
                spec = {"t": "union", "of": [usage, spec]}
        if spec is not None:
            # Usage is collected without building specs from it (no isinstance classes are resolved here).
            use = use if use is not None else collect_usage(function, arg.arg, context=context)
            return {"name": arg.arg, "kind": kind, "spec": added(spec, use, arg.arg, hinted=True), "default": has_default,
                    "source": "hint", **extra}
    usage, use, basis = usage_spec_basis(function, arg.arg, context=context)
    dspec = default_spec(default)
    if dspec is not None and dspec.get("t") != "none":
        return {"name": arg.arg, "kind": kind, "spec": added(dspec, use, arg.arg, hinted=False), "default": has_default,
                "source": "default", **extra}
    if usage is not None:
        spec = usage
        if dspec is not None and dspec.get("t") == "none":
            spec = {"t": "union", "of": [{"t": "none"}, usage]}
        return {"name": arg.arg, "kind": kind, "spec": added(spec, use, arg.arg, hinted=False), "default": has_default,
                "source": "usage", **extra, **(basis or {})}
    named = name_spec(arg.arg)
    if named is not None:
        if dspec is not None:
            named = {"t": "union", "of": [{"t": "none"}, named]}
        return {"name": arg.arg, "kind": kind, "spec": added(named, use, arg.arg, hinted=False), "default": has_default,
                "source": "name", **extra}
    if dspec is not None:
        return {"name": arg.arg, "kind": kind, "spec": added({"t": "union", "of": [{"t": "none"}, {"t": "any"}]}, use, arg.arg,
                                                               hinted=False), "default": has_default, "source": "default", **extra}
    return {"name": arg.arg, "kind": kind, "spec": added({"t": "any"}, use, arg.arg, hinted=False), "default": has_default,
            "source": "none", **extra}


def seeds(*functions):
    """Constants in the bodies of both versions, for boundary values and matching strings."""
    ints, floats, strs = set(), set(), set()
    for function in functions:
        if function is None:
            continue
        docstrings = {id(n.body[0].value) for n in ast.walk(function)
                      if isinstance(getattr(n, "body", None), list) and n.body and isinstance(n.body[0], ast.Expr)
                      and isinstance(n.body[0].value, ast.Constant) and isinstance(n.body[0].value.value, str)}
        for node in ast.walk(function):
            if isinstance(node, ast.Constant) and id(node) in docstrings:
                continue
            if isinstance(node, ast.Constant):
                value = node.value
                if isinstance(value, bool):
                    continue
                if isinstance(value, int) and abs(value) < 10 ** 12:
                    ints.add(value)
                elif isinstance(value, float):
                    floats.add(value)
                elif isinstance(value, str) and 0 < len(value) <= 40 and "\n" not in value:
                    strs.add(value)
            elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
                if isinstance(node.operand.value, (int, float)) and not isinstance(node.operand.value, bool):
                    (ints if isinstance(node.operand.value, int) else floats).add(-node.operand.value)
    for value in list(strs):
        try:
            number = float(value)
        except ValueError:
            continue
        if number == number and abs(number) < 1e12:
            floats.add(number)
            if number == int(number):
                ints.add(int(number))
    return {"ints": sorted(ints)[:60], "floats": sorted(floats)[:30], "strs": sorted(strs)[:80]}


def call_sites(sources, name, limit=20):
    """Literal-argument calls of `name` in the given sources: real inputs the code base uses."""
    out = []
    short = name.split(".")[-1]
    for source in sources:
        try:
            tree = ast.parse(source or "")
        except (SyntaxError, RecursionError, MemoryError):   # (a file Python cannot parse has no calls to read)
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            called = func.id if isinstance(func, ast.Name) else func.attr if isinstance(func, ast.Attribute) else None
            if called != short:
                continue
            if any(isinstance(a, ast.Starred) for a in node.args) or any(k.arg is None for k in node.keywords):
                continue
            try:
                args = [ast.unparse(a) for a in node.args if literal(a) is not None or (isinstance(a, ast.Constant) and a.value is None)]
                kwargs = {k.arg: ast.unparse(k.value) for k in node.keywords if literal(k.value) is not None or (isinstance(k.value, ast.Constant) and k.value.value is None)}
            except Exception:
                continue
            if len(args) != len(node.args) or len(kwargs) != len(node.keywords):
                continue
            entry = {"args": args, "kwargs": kwargs}
            if entry not in out:
                out.append(entry)
            if len(out) >= limit:
                return out
    return out
