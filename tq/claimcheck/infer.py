"""Parameter specs for input generation, from type hints, defaults, usage and names.

The order of evidence: a type hint, then the default value, then how the body
uses the parameter (methods called on it, indexing, arithmetic, isinstance
checks), then the parameter's name.  Each spec says where it came from, so the
report can tell hint-typed inputs from guessed ones.
"""
import ast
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
ENUM_BASES = {"Enum", "IntEnum", "StrEnum", "Flag", "IntFlag"}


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


def is_dataclass(node):
    for decorator in node.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        name = target.id if isinstance(target, ast.Name) else getattr(target, "attr", "")
        if name in ("dataclass", "define", "attrs", "frozen", "mutable"):
            return True
    return False


def hint_spec(node, context, depth=0):
    """Spec for a type hint, or None if the hint names something the checker cannot build."""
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
            inner = hint_spec(args[0], context, depth + 1) or {"t": "any"}
            return dict({"t": "list", "of": inner}, **({"abc": head} if head in ABSTRACT else {}))
        if head in SETS:
            return {"t": "set", "of": hint_spec(args[0], context, depth + 1) or {"t": "int"}}
        if head in ("frozenset", "FrozenSet"):
            return {"t": "frozenset", "of": hint_spec(args[0], context, depth + 1) or {"t": "int"}}
        if head in DICTS:
            key = hint_spec(args[0], context, depth + 1) or {"t": "str"} if len(args) > 1 else {"t": "str"}
            value = hint_spec(args[1], context, depth + 1) if len(args) > 1 else hint_spec(args[0], context, depth + 1)
            return dict({"t": "dict", "k": key, "v": value or {"t": "any"}}, **({"abc": head} if head in SPECIFIC else {}))
        if head in ("tuple", "Tuple"):
            if len(args) == 2 and isinstance(args[1], ast.Constant) and args[1].value is Ellipsis:
                return {"t": "tuple", "of": hint_spec(args[0], context, depth + 1) or {"t": "any"}, "variadic": True}
            parts = [hint_spec(a, context, depth + 1) or {"t": "any"} for a in args]
            return {"t": "tuple", "of": parts}
        if head == "Callable":
            return {"t": "callable"}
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
    if "TypedDict" in bases:
        keys = [s.target.id for s in node.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)]
        return {"t": "dict", "k": {"t": "str"}, "v": {"t": "any"}, "keys": keys}
    params = constructor_params(node, context, depth)
    if params is None:
        return None
    return {"t": "class", "module": module, "qualname": node.name, "params": params}


def module_base(node, context):
    """The class node of a base class this module (or a repository module it imports) defines, when
    it is the only base other than object; else None."""
    names = [b for b in base_names(node) if b != "object"]
    if len(names) != 1 or context is None:
        return None
    found = context.find_class(names[0])
    return found[1] if found is not None and found[1] is not node else None


def dataclass_fields(node, context, depth):
    """A dataclass's fields in constructor order: those of dataclass bases first, then its own."""
    params = []
    base = module_base(node, context)
    if base is not None and is_dataclass(base) and depth < 6:
        params = dataclass_fields(base, context, depth + 1)
    for statement in node.body:
        if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
            annotation = ast.unparse(statement.annotation)
            if annotation.startswith(("ClassVar", "typing.ClassVar")):
                continue
            if statement.value is not None and isinstance(statement.value, ast.Call) and "init=False" in ast.unparse(statement.value):
                continue
            spec = hint_spec(statement.annotation, context, depth + 1) or {"t": "any"}
            params = [p for p in params if p["name"] != statement.target.id]
            params.append({"name": statement.target.id, "kind": "pos_or_kw", "spec": spec,
                           "default": statement.value is not None, "source": "hint"})
    return params


def constructor_params(node, context, depth=0):
    """Parameters of a class's constructor: its __init__, its dataclass / NamedTuple fields (those of
    dataclass bases included), or the constructor it inherits from a class the repository defines."""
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
                spec = hint_spec(statement.annotation, context, depth + 1) or {"t": "any"}
                default = statement.value is not None
                if default and isinstance(statement.value, ast.Call) and "init=False" in ast.unparse(statement.value):
                    continue
                params.append({"name": statement.target.id, "kind": "pos_or_kw", "spec": spec, "default": default, "source": "hint"})
        return params
    base = module_base(node, context)
    if base is not None and depth < 6:
        return constructor_params(base, context, depth + 1)
    if bases - {"object"}:
        return None  # inherits a constructor the checker would have to find elsewhere
    return []


class Usage(ast.NodeVisitor):
    """How a function body uses one parameter."""

    def __init__(self, name, consts=None):
        self.name = name
        self.consts = consts or {}
        self.loops = []
        self.votes = {}
        self.attrs = {}
        self.keys = set()
        self.isinstance = set()
        self.nullable = False
        self.ints, self.strs = set(), set()

    def vote(self, kind, weight=1):
        self.votes[kind] = self.votes.get(kind, 0) + weight

    def is_me(self, node):
        return isinstance(node, ast.Name) and node.id == self.name

    def visit_Call(self, node):
        func = node.func
        if isinstance(func, ast.Attribute) and self.is_me(func.value):
            method = func.attr
            if method in STR_METHODS:
                self.vote("str", 3)
            elif method in LIST_METHODS:
                self.vote("list", 3)
            elif method in DICT_METHODS:
                self.vote("dict", 3)
                if method == "get" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                    self.keys.add(node.args[0].value)
            elif method in SET_METHODS:
                self.vote("set", 3)
            elif method in ("pop", "index", "count", "copy", "remove", "clear"):
                self.vote("list", 1)
            elif method == "join":
                self.vote("str", 2)
            else:
                self.attrs.setdefault(method, {"t": "callable"})
        if isinstance(func, ast.Attribute) and func.attr == "join" and node.args and self.is_me(node.args[0]):
            self.vote("list_str", 3)
        if isinstance(func, ast.Name):
            if func.id in ITERATING and node.args and self.is_me(node.args[0]):
                self.vote("list", 2)
            if func.id == "len" and node.args and self.is_me(node.args[0]):
                self.vote("sized", 2)
            if func.id == "range" and any(self.is_me(a) for a in node.args):
                self.vote("int", 3)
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
                self.vote("callable", 3)
        if isinstance(func, ast.Attribute) and func.attr in ("join", "exists", "isfile", "isdir", "basename", "dirname", "splitext",
                                                             "loads", "match", "search", "fullmatch", "findall", "sub", "quote", "unquote",
                                                             "urlparse", "fromisoformat", "strptime") and any(self.is_me(a) for a in node.args):
            self.vote("str", 2)
        self.generic_visit(node)

    def visit_Attribute(self, node):
        if self.is_me(node.value) and isinstance(node.ctx, ast.Load):
            self.attrs.setdefault(node.attr, {"t": "any"})
        self.generic_visit(node)

    def visit_Subscript(self, node):
        if self.is_me(node.value):
            index = node.slice
            if isinstance(index, ast.Constant) and isinstance(index.value, str):
                self.vote("dict", 3)
                self.keys.add(index.value)
            elif isinstance(index, ast.Slice):
                self.vote("sized", 2)
            elif isinstance(index, ast.Constant) and isinstance(index.value, int):
                self.vote("list", 2)
            else:
                self.vote("indexable", 1)
        self.generic_visit(node)

    def visit_For(self, node):
        if self.is_me(node.iter):
            self.vote("list", 2)
            if isinstance(node.target, ast.Name):
                self.loops.append((node.target.id, node.body))
        self.generic_visit(node)

    def _comprehension(self, node, parts):
        for generator in node.generators:
            if self.is_me(generator.iter):
                self.vote("list", 2)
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
            self.vote(self.consts[node.target.id], 2)
        if self.is_me(node.target) and isinstance(node.value, ast.Constant) and not isinstance(node.value.value, bool):
            if isinstance(node.value.value, (int, float, str)):
                self.vote({int: "int", float: "float", str: "str"}[type(node.value.value)], 2)
        self.generic_visit(node)

    def visit_BinOp(self, node):
        for side, other in ((node.left, node.right), (node.right, node.left)):
            if self.is_me(side):
                if isinstance(other, ast.Name) and other.id in self.consts:
                    self.vote(self.consts[other.id], 2)
                if isinstance(other, ast.Constant) and isinstance(other.value, str):
                    self.vote("str", 2)
                elif isinstance(other, ast.Constant) and isinstance(other.value, float):
                    self.vote("float", 2)
                elif isinstance(other, ast.Constant) and isinstance(other.value, int) and not isinstance(node.op, ast.Mod):
                    self.vote("int", 2)
                elif isinstance(node.op, (ast.Sub, ast.Div, ast.FloorDiv, ast.Pow)):
                    self.vote("number", 1)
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
                        self.vote("str", 2)
                        self.strs.add(other.value)
                    elif isinstance(other.value, (int, float)):
                        self.vote("float" if isinstance(other.value, float) else "int", 2)
                        if isinstance(other.value, int):
                            self.ints.add(other.value)
                elif isinstance(other, (ast.Tuple, ast.List, ast.Set)) and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
                    values = [literal(e) for e in other.elts]
                    if values and all(isinstance(v, str) for v in values):
                        self.vote("str", 2)
                        self.strs.update(values)
                    elif values and all(isinstance(v, int) for v in values):
                        self.vote("int", 2)
                        self.ints.update(values)
            if isinstance(node.ops[0], (ast.In, ast.NotIn)) and len(node.comparators) == 1 and self.is_me(node.comparators[0]):
                self.vote("container", 2)
        self.generic_visit(node)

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


def usage_spec(function, name, depth=0, consts=None, context=None):
    body = function.body if hasattr(function, "body") and isinstance(function.body, list) else list(function)
    consts = dict(consts or {}, **constant_locals(body))
    usage = Usage(name, consts)
    for statement in body:
        usage.visit(statement)
    if usage.isinstance:
        options = []
        for t in sorted(usage.isinstance):
            spec = hint_spec(ast.Name(id=t), context, depth + 1)
            if spec:
                options.append(spec)
        if usage.nullable:
            options.append({"t": "none"})
        if options:
            return ({"t": "union", "of": options} if len(options) > 1 else options[0]), usage
    votes = dict(usage.votes)
    if not votes and usage.attrs:
        spec = {"t": "obj", "attrs": {k: v for k, v in list(usage.attrs.items())[:8]}}
        return nullable(spec, usage), usage
    if not votes:
        return None, usage
    best = max(votes, key=lambda k: (votes[k], k))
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
    return nullable(spec, usage), usage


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
    """Specs for a function's parameters (the first one skipped for methods)."""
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


def param_spec(function, arg, default, kind, context, depth=0):
    has_default = default is not None
    if arg.annotation is not None:
        spec = hint_spec(arg.annotation, context, depth)
        if spec is not None and spec.get("t") == "any":
            # `other: object` / `Any`: what the code checks it for (isinstance(other, Point)) says more
            usage, _ = usage_spec(function, arg.arg, context=context)
            if usage is not None and usage.get("t") != "any":
                spec = {"t": "union", "of": [usage, spec]}
        if spec is not None:
            return {"name": arg.arg, "kind": kind, "spec": spec, "default": has_default, "source": "hint"}
    usage, use = usage_spec(function, arg.arg, context=context)
    dspec = default_spec(default)
    if dspec is not None and dspec.get("t") != "none":
        return {"name": arg.arg, "kind": kind, "spec": dspec, "default": has_default, "source": "default"}
    if usage is not None:
        spec = usage
        if dspec is not None and dspec.get("t") == "none":
            spec = {"t": "union", "of": [{"t": "none"}, usage]}
        return {"name": arg.arg, "kind": kind, "spec": spec, "default": has_default, "source": "usage"}
    named = name_spec(arg.arg)
    if named is not None:
        if dspec is not None:
            named = {"t": "union", "of": [{"t": "none"}, named]}
        return {"name": arg.arg, "kind": kind, "spec": named, "default": has_default, "source": "name"}
    if dspec is not None:
        return {"name": arg.arg, "kind": kind, "spec": {"t": "union", "of": [{"t": "none"}, {"t": "any"}]}, "default": has_default, "source": "default"}
    return {"name": arg.arg, "kind": kind, "spec": {"t": "any"}, "default": has_default, "source": "none"}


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
        except SyntaxError:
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
