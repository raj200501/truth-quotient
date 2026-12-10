"""Trusted, deliberately small Python-AST to Lean-list-IR translator.

Only isolated, pure positional function calls are modeled. Repository modules
are parsed, never imported. The CPython/compiler and this translator are trust
assumptions; Lean does not prove a general Python-language semantics theorem.
"""
from __future__ import annotations

import ast
import __future__
import copy
from dataclasses import asdict, dataclass, field
import hashlib
from pathlib import Path, PurePosixPath
import stat
import subprocess

from .merkle import Snapshot, _leaf


class Unsupported(ValueError):
    pass


@dataclass(frozen=True)
class Expr:
    op: str
    child: Expr | None = None

    def to_dict(self):
        return asdict(self)

    def lean(self):
        return ".input" if self.op == "input" else f".{self.op} ({self.child.lean()})"

    def display(self):
        return "posts" if self.op == "input" else (
            f"sort({self.child.display()})" if self.op == "sort" else f"take({self.child.display()}, k)")


INPUT = Expr("input")
REFERENCE = Expr("take", Expr("sort", INPUT))
PREFIX = Expr("take", INPUT)
SORT_PREFIX = Expr("sort", PREFIX)


def ast_digest(node):
    return hashlib.sha256(ast.dump(node, include_attributes=False).encode()).hexdigest()


class SourceView:
    """Read only bytes belonging to an already collected Git/Merkle snapshot."""
    def __init__(self, root: Path, snapshot: Snapshot, commit: str | None = None):
        self.root, self.snapshot, self.commit = root.resolve(), snapshot, commit
        self.raw = {}
        self.modules = {}
        self.used = set()

    def read(self, name):
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or name in self.snapshot.unknown:
            raise Unsupported(f"Source is outside the known file scope: {name}")
        if name not in self.snapshot.files:
            raise Unsupported(f"Source unavailable in this snapshot: {name}")
        self.used.add(name)
        if name in self.raw:
            return self.raw[name]
        if self.commit:
            process = subprocess.run(["git","-C",str(self.root),"cat-file","blob",f"{self.commit}:{name}"],
                                     capture_output=True,check=True)
            raw = process.stdout
        else:
            path = self.root / name
            mode = path.lstat().st_mode
            if not stat.S_ISREG(mode):
                raise Unsupported(f"Source must be a regular file: {name}")
            raw = path.read_bytes()
            git_mode = "100755" if mode & 0o111 else "100644"
            if _leaf(raw,git_mode) != self.snapshot.files[name]:
                raise Unsupported(f"Source changed after the Merkle snapshot: {name}")
        self.raw[name] = raw
        return raw

    def module(self, name):
        if name not in self.modules:
            try:
                self.modules[name] = ast.parse(self.read(name),filename=name)
            except (SyntaxError,ValueError) as exc:
                raise Unsupported(f"Cannot parse {name}: {exc}") from exc
        self.used.add(name)
        return self.modules[name]

    def bindings(self, name):
        """Reject module-level behavior that can rebind the modeled functions."""
        result = {}
        for node in self.module(name).body:
            if isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str):
                continue
            if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
                if node.decorator_list or node.args.defaults or any(v is not None for v in node.args.kw_defaults):
                    raise Unsupported(f"Decorators/default argument evaluation are outside the subset: {name}:{node.lineno}")
                if node.name in result or node.name in {"sorted","__builtins__"}:
                    raise Unsupported(f"Rebound function or sorting builtin: {name}:{node.name}")
                result[node.name] = node
            elif isinstance(node,ast.ImportFrom):
                if node.module == "__future__" and node.level == 0 and all(n.name == "annotations" for n in node.names):
                    continue
                for alias in node.names:
                    local = alias.asname or alias.name
                    if alias.name == "*" or local in {"sorted","__builtins__"} or local in result:
                        raise Unsupported(f"Wildcard or rebound import: {name}:{node.lineno}")
                    result[local] = (node,alias.name)
            else:
                raise Unsupported(f"Module-level {type(node).__name__} is outside the pure subset: {name}:{node.lineno}")
        return result

    def imported_module(self, origin, node):
        if node.level:
            parts = list(PurePosixPath(origin).parent.parts)
            remove = node.level - 1
            if remove > len(parts):
                raise Unsupported("Relative import leaves the repository")
            if remove:
                parts = parts[:-remove]
        else:
            parts = []
        if node.module:
            parts += node.module.split(".")
        if not parts:
            raise Unsupported("Import must name a local module")
        stem = "/".join(parts)
        choices = [p for p in [stem+".py",stem+"/__init__.py"] if p in self.snapshot.files]
        if len(choices) != 1:
            raise Unsupported(f"Missing or ambiguous repository-local import: {stem}")
        selected = choices[0]
        # Import initialization is not executed. Bind and reject effectful
        # package initializers so they cannot silently shadow a pure helper.
        for i in range(1,len(parts)):
            initializer = "/".join(parts[:i])+"/__init__.py"
            if initializer in self.snapshot.files:
                bindings = self.bindings(initializer)
                if bindings:
                    raise Unsupported(f"Nonempty package initializer is outside import modeling: {initializer}")
        self.bindings(selected)
        return selected


def positional_args(node, count):
    args = node.args
    if (isinstance(node,ast.AsyncFunctionDef) or len(args.posonlyargs+args.args) != count or args.vararg
            or args.kwarg or args.kwonlyargs or args.defaults or node.decorator_list):
        raise Unsupported(f"Expected a synchronous pure function with {count} positional arguments")
    return [arg.arg for arg in args.posonlyargs+args.args]


def body_without_docstring(node):
    body = node.body
    if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):
        body = body[1:]
    return body


def key_shape(expression, argument):
    if not isinstance(expression,ast.Tuple) or len(expression.elts) != 2:
        raise Unsupported("Sort key must be (-post['score'], post['id']) with the fixed ID tie-breaker")
    score,uid = expression.elts
    if not isinstance(score,ast.UnaryOp) or not isinstance(score.op,ast.USub):
        raise Unsupported("Descending score is required")
    def index(node):
        if (not isinstance(node,ast.Subscript) or not isinstance(node.value,ast.Name)
                or node.value.id != argument or not isinstance(node.slice,ast.Constant)):
            raise Unsupported("Rank keys may only read the score and ID fields")
        return node.slice.value
    fields = index(score.operand),index(uid)
    if fields == ("score","id"):
        return "mapping"
    if fields == (0,1) and all(type(value) is int for value in fields):
        return "tuple"
    raise Unsupported("Unsupported score/ID fields or changed tie-breaker")


@dataclass
class Extracted:
    path: str
    name: str
    arguments: list[str]
    expression: Expr
    representation: str | None
    ast_sha256: str
    source_sha256: str
    dependencies: list[str]
    executable_source: str
    cost_faithful: bool
    function: object = field(repr=False)

    def manifest(self):
        return {key:value for key,value in asdict(self).items() if key != "function"}


def extract(view: SourceView, path: str, name: str) -> Extracted:
    view.used = set()
    bindings = view.bindings(path)
    node = bindings.get(name)
    if not isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef)):
        raise Unsupported(f"No matching top-level function: {path}:{name}")
    arguments = positional_args(node,2)
    environment = {arguments[0]:INPUT}
    helpers = {}
    representation = None
    executed_operations = 0

    def read_key(key_node, module, local_environment):
        nonlocal representation
        if isinstance(key_node,ast.Lambda):
            args = key_node.args
            if len(args.args) != 1 or args.posonlyargs or args.kwonlyargs or args.defaults or args.vararg or args.kwarg:
                raise Unsupported("Rank lambda must have one plain argument")
            shape = key_shape(key_node.body,args.args[0].arg)
        elif isinstance(key_node,ast.Name):
            if key_node.id in local_environment:
                raise Unsupported("Rank helper is shadowed by a local variable")
            original = key_node.id
            target_module,target_name = module,original
            visited = set()
            while True:
                identity = target_module,target_name
                if identity in visited:
                    raise Unsupported("Cyclic rank helper import")
                visited.add(identity)
                target = view.bindings(target_module).get(target_name)
                if isinstance(target,tuple):
                    import_node,target_name = target
                    target_module = view.imported_module(target_module,import_node)
                    continue
                if not isinstance(target,(ast.FunctionDef,ast.AsyncFunctionDef)):
                    raise Unsupported(f"Unknown rank helper {target_module}:{target_name}")
                arg = positional_args(target,1)[0]
                body = body_without_docstring(target)
                if len(body) != 1 or not isinstance(body[0],ast.Return):
                    raise Unsupported("Rank helper must return its key directly")
                shape = key_shape(body[0].value,arg)
                helper = copy.deepcopy(target)
                helper.name = original
                helpers[original] = helper
                break
        else:
            raise Unsupported("Rank key must be a whitelisted lambda or local helper")
        if representation is not None and representation != shape:
            raise Unsupported("Mixed post representations")
        representation = shape

    def lower(expression):
        nonlocal executed_operations
        if isinstance(expression,ast.Name) and expression.id in environment:
            return environment[expression.id]
        if isinstance(expression,ast.Subscript) and isinstance(expression.slice,ast.Slice):
            section = expression.slice
            if (section.lower is None and section.step is None and isinstance(section.upper,ast.Name)
                    and section.upper.id == arguments[1]):
                executed_operations += 1
                return Expr("take",lower(expression.value))
            raise Unsupported("Only [:k] with nonnegative k is modeled")
        if isinstance(expression,ast.Call) and isinstance(expression.func,ast.Name) and expression.func.id == "sorted":
            if "sorted" in environment or len(expression.args) != 1 or len(expression.keywords) != 1 or expression.keywords[0].arg != "key":
                raise Unsupported("Only the builtin sorted(values, key=rank_key) form is modeled")
            read_key(expression.keywords[0].value,path,environment)
            executed_operations += 1
            return Expr("sort",lower(expression.args[0]))
        raise Unsupported(f"Unsupported expression: {type(expression).__name__}")

    body = body_without_docstring(node)
    result = None
    for i,statement in enumerate(body):
        if isinstance(statement,ast.Assign) and len(statement.targets) == 1 and isinstance(statement.targets[0],ast.Name):
            target = statement.targets[0].id
            if target in arguments or target == "sorted" or target in bindings:
                raise Unsupported("Assignment shadows a parameter, builtin, or helper")
            environment[target] = lower(statement.value)
        elif isinstance(statement,ast.Return) and i == len(body)-1:
            result = lower(statement.value)
        else:
            raise Unsupported(f"Unsupported statement: {type(statement).__name__}")
    if result is None:
        raise Unsupported("A final return expression is required")
    # Value lowering can discard unused pure assignments. A cost claim cannot:
    # every executed sort/slice must occur on the returned unary expression.
    def operation_count(expression):
        return 0 if expression.op == "input" else 1 + operation_count(expression.child)
    cost_faithful = executed_operations == operation_count(result)
    # Compile only validated function bodies, with inert annotation strings.
    # No import, initializer, decorator, default, or other repository code runs.
    cloned = copy.deepcopy(node)
    module = ast.Module(body=[*helpers.values(),cloned],type_ignores=[])
    ast.fix_missing_locations(module)
    namespace = {"__builtins__":{"sorted":sorted}}
    exec(compile(module,f"<tq-extracted:{path}:{name}>","exec",
                 flags=__future__.annotations.compiler_flag,dont_inherit=True),namespace)
    dependencies = sorted(view.used | {path})
    # A cached module may already have been read for a different entrypoint;
    # helper paths visited again are included by SourceView.module/bindings.
    return Extracted(path,name,arguments,result,representation,ast_digest(node),
                     hashlib.sha256(view.read(path)).hexdigest(),dependencies,
                     "from __future__ import annotations\n"+ast.unparse(module)+"\n",cost_faithful,namespace[name])
